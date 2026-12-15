# Obtaining a Logger via System.getLogger in Java

Java 9 introduced a standard logging API in the `java.base` module: `System.getLogger(String)` returns a `System.Logger` to log messages through a backend chosen by the runtime or application. This API provides a unified call site for libraries and platform code while allowing the application to route logs to an appropriate logging system.

The key point to remember is that `System.getLogger` is the factory for obtaining a logger, whereas `System.Logger` is the interface used to check levels and log messages. The returned logger is not always a `java.util.logging.Logger`; it is a facade provided by `System.LoggerFinder`.

## 1. System.getLogger and System.Logger

Obtain a logger by name:

~~~java
private static final System.Logger LOG =
    System.getLogger(OrderService.class.getName());
~~~

Or use an explicit package/class name:

~~~java
System.Logger logger = System.getLogger("com.example.orders");
~~~

Logger names are usually based on the class or package name to create a hierarchical namespace that is easy to configure. The API does not mandate a specific naming convention; what matters is keeping names stable and meaningful.

`System.getLogger(name)` returns a logger for the current caller. The runtime passes both the logger name and the caller's module to `System.LoggerFinder`, so the provider can route or apply policies per module.

Common operations:

- `getName()` returns the logger name.
- `isLoggable(level)` checks whether the current level is loggable.
- `log(level, message)` logs a message.
- `log(level, format, params...)` logs a parameterized message.
- `log(level, message, throwable)` attaches an exception to the log record.
- `log(level, supplier)` lazily constructs a message.
- `log(level, bundle, message, throwable)` and its corresponding overload support localization.

Unlike `java.util.logging.Logger`, `System.Logger` does not have separate convenience methods such as `info()`, `warning()`, or `severe()`. All operations use `log()` with a `System.Logger.Level` value.

## 2. Current Log Levels

`System.Logger.Level` has seven values in ascending order of severity:

| Level | Common purpose |
|---|---|
| ALL | Marker enabling all levels |
| TRACE | Very detailed diagnostic information |
| DEBUG | Details for debugging |
| INFO | Normal operational events |
| WARNING | Unusual situations requiring attention, though not necessarily failures |
| ERROR | Errors that need handling or investigation |
| OFF | Marker disabling all levels |

`ALL` and `OFF` are markers at the two ends of the severity range. When using a logger, choose the level according to the operational meaning of the event, not the length or subjective importance of the wording.

When the default backend is `java.util.logging`, `System.Logger.Level` is mapped by severity as follows:

| System.Logger.Level | java.util.logging.Level |
|---|---|
| ALL | ALL |
| TRACE | FINER |
| DEBUG | FINE |
| INFO | INFO |
| WARNING | WARNING |
| ERROR | SEVERE |
| OFF | OFF |

This table describes the mapping of the default `LoggerFinder` using JUL. A custom `LoggerFinder` can map levels according to its own backend.

## 3. Logging Basic Messages

Example:

~~~java
System.Logger logger = System.getLogger("com.example.orders");

logger.log(System.Logger.Level.INFO, "service started");
logger.log(System.Logger.Level.WARNING, "retrying request");
~~~

Logging an exception together with a message:

~~~java
try {
    processOrder(order);
} catch (IOException ex) {
    logger.log(
        System.Logger.Level.ERROR,
        "Could not process order",
        ex
    );
    throw ex;
}
~~~

The overload taking a `Throwable` stores the exception with the log record so the backend can display the stack trace or error details according to its formatter. Do not concatenate `ex.getMessage()` into the string and discard the exception object itself if stack trace investigation is needed.

### Parameterized Messages

~~~java
logger.log(
    System.Logger.Level.INFO,
    "Order {0} accepted for customer {1}",
    orderId,
    customerId
);
~~~

The format string uses `MessageFormat` rules, such as `{0}` and `{1}`. It does not use `printf` syntax such as `%s` or `%d`.

If you already have a complete string, use the overload accepting `String`. If multiple values need to be inserted into the message, the parameterized overload lets the backend perform appropriate formatting.

## 4. Using Supplier for Lazy Log Construction

Some messages require gathering data or performing expensive computations. If strings are concatenated before calling the logger, that cost is still incurred even when the log level is disabled:

~~~java
logger.log(
    System.Logger.Level.DEBUG,
    "state=" + buildExpensiveDiagnosticSnapshot()
);
~~~

Use `Supplier<String>` to construct the content only when the log level is enabled:

~~~java
logger.log(
    System.Logger.Level.DEBUG,
    () -> "state=" + buildExpensiveDiagnosticSnapshot()
);
~~~

By API contract, the supplier is invoked only when the corresponding level is currently enabled on the logger. If `DEBUG` is disabled, `buildExpensiveDiagnosticSnapshot()` does not run.

You can check beforehand when multiple independent computations are needed:

~~~java
if (logger.isLoggable(System.Logger.Level.DEBUG)) {
    String state = buildExpensiveDiagnosticSnapshot();
    String metrics = buildMetricsSnapshot();
    logger.log(System.Logger.Level.DEBUG, "state={0}, metrics={1}",
            state, metrics);
}
~~~

If only constructing a single string, the `Supplier` overload is usually more concise. Avoid calling `isLoggable()` and then calling an unnecessary overload; the supplier already supports lazy evaluation.

## 5. Localization with ResourceBundle

You can obtain a logger associated with a `ResourceBundle`:

~~~java
ResourceBundle bundle =
    ResourceBundle.getBundle("com.example.Messages");

System.Logger logger =
    System.getLogger("com.example.orders", bundle);

logger.log(
    System.Logger.Level.INFO,
    "order.accepted"
);
~~~

If the bundle contains the key `order.accepted`, the localizable logger can resolve the key to a message in the appropriate locale.

You can also pass the bundle directly to the `log` overload:

~~~java
logger.log(
    System.Logger.Level.WARNING,
    bundle,
    "order.retry",
    (Throwable) null
);
~~~

The overloads taking `ResourceBundle` allow the backend to handle localization. Under the default behavior of the localizable wrapper, a string produced by `Supplier<String>` is treated as an already-complete message and is not automatically translated as a bundle key.

The `System.getLogger(name, bundle)` overload may trigger immediate loading and initialization of `LoggerFinder`. The API documentation recommends using this overload after the runtime has fully initialized. For system code that needs to log very early, you can obtain the logger with `System.getLogger(name)` and then use the `log` overloads that accept a bundle.

## 6. LoggerFinder and Logging Backends

`System.LoggerFinder` is the service responsible for creating loggers and routing messages to a backend. A runtime maintains one system-wide `LoggerFinder`.

The selection process:

1. The runtime searches for a `System.LoggerFinder` provider using `ServiceLoader` with the system class loader.
2. If a custom provider is found, that provider is used.
3. If none is found, the runtime uses the default `LoggerFinder`.

Behavior of the default `LoggerFinder`:

- If the `java.logging` module is present, the backend is `java.util.logging` (JUL); messages are forwarded to `java.util.logging.Logger`.
- If the `java.logging` module is not present, the runtime uses a simple logger that writes messages of level `INFO` and above to `System.err`.

Therefore, do not assume logs always appear on the console, `stdout`, or a specific file. Destination and format depend on the backend and its configuration.

### Configuring at the Backend

A logger obtained via `System.getLogger()` does not expose APIs for the application to call `setLevel()` or add handlers directly. Configuration is the responsibility of the backend.

If the runtime uses JUL, configure it through the `java.util.logging` API or configuration. If the application uses an external logging framework, it can provide a compatible `LoggerFinder` to route `System.Logger` to that framework.

Libraries that only need to log should avoid configuring the backend themselves. If a library alters global configuration, it can affect other components in the same process.

### Providing a Custom LoggerFinder

An application or module can declare a service provider in `module-info.java`:

~~~java
module com.example.logging.provider {
    provides java.lang.System.LoggerFinder
        with com.example.logging.CustomLoggerFinder;
}
~~~

`CustomLoggerFinder` extends `System.LoggerFinder`, has a no-arg constructor, and implements:

~~~java
@Override
public System.Logger getLogger(String name, Module module) {
    // Return a System.Logger adapter to the application's backend.
}
~~~

This is a runtime-level integration point. Ordinary applications only need to use `System.getLogger()`; there is no need to implement `LoggerFinder` manually if the backend already provides a suitable adapter.

## 7. Runnable Java Example

This example uses `System.getLogger()` to log `INFO`, `WARNING`, and a lazy `DEBUG` message. It configures JUL solely so the demonstration output has a fixed format; the logger in application code is still obtained via `System.getLogger()`.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.ConsoleHandler;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogManager;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SystemGetLoggerExample {
    public static void main(String[] args) {
        Logger root = LogManager.getLogManager().getLogger("");
        for (Handler handler : root.getHandlers()) {
            root.removeHandler(handler);
        }

        ConsoleHandler console = new ConsoleHandler();
        console.setLevel(Level.ALL);
        console.setFormatter(new Formatter() {
            @Override
            public String format(LogRecord record) {
                return formatMessage(record) + System.lineSeparator();
            }
        });
        root.addHandler(console);
        root.setLevel(Level.INFO);

        System.Logger logger = System.getLogger("com.example.orders");
        AtomicBoolean debugSupplierCalled = new AtomicBoolean();

        logger.log(System.Logger.Level.INFO, "service started");
        logger.log(System.Logger.Level.INFO, "order {0} accepted", 42);
        logger.log(System.Logger.Level.DEBUG, () -> {
            debugSupplierCalled.set(true);
            return "diagnostic details";
        });
        logger.log(System.Logger.Level.WARNING, "retrying operation");

        System.out.println("debug supplier invoked="
                + debugSupplierCalled.get());
    }
}
~~~

Save as `SystemGetLoggerExample.java`, compile, and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all SystemGetLoggerExample.java
java SystemGetLoggerExample
~~~

In a default runtime with the `java.logging` module, exact `stdout` output:

~~~text
debug supplier invoked=false
~~~

Exact `stderr` output:

~~~text
service started
order 42 accepted
retrying operation
~~~

`DEBUG` is disabled by the backend's `INFO` level configuration, so the supplier is not invoked. The example configures `ConsoleHandler` for minimal log formatting; this configuration is for demonstration only and is not required when using `System.Logger`.

## 8. Choosing Logger Names and Organizing Logs

A per-class logger is typically declared once:

~~~java
private static final System.Logger LOG =
    System.getLogger(OrderService.class.getName());
~~~

Benefits:

- Stable names that can be filtered by package or class.
- Easy identification of the component emitting the message.
- Avoids creating a new logger name per request or per object.
- Allows reusing the logger across all methods in the class.

Log messages should provide useful context: which operation failed, which business entity is involved, and which request or correlation ID to look up. Do not log passwords, tokens, secret keys, or sensitive personal data.

Do not log the same exception multiple times at every layer without adding new information. Choose the layer with sufficient context to log the error, then propagate or handle the exception according to that layer's contract.

## 9. Common Pitfalls

- **Confusing System.Logger with java.util.logging.Logger:** `System.getLogger()` returns a `System.Logger` facade; do not call JUL configuration methods on this object.
- **Assuming the backend is always JUL:** A custom `LoggerFinder` can route to another backend.
- **Assuming logs always go to stdout:** The default simple logger uses `System.err`; other backends may write to files or elsewhere.
- **Using %s in format strings:** Parameterized overloads use `MessageFormat` rules, such as `{0}`.
- **Constructing expensive strings before calling log:** Use `Supplier` to avoid computation when the level is disabled.
- **Logging exceptions using only getMessage():** Use the overload taking `Throwable` if a stack trace is needed.
- **Configuring loggers from a library:** Backend configuration belongs to the application or runtime; libraries should only emit messages.
- **Using logger names that change per request:** Stable package/class names make filtering and configuration easier.
- **Assuming Supplier is always invoked:** The supplier is not called when the corresponding level is disabled.
- **Treating Supplier strings on a localizable logger as message keys:** By default, a supplier is treated as producing a complete string, not a key requiring localization.
- **Calling the ResourceBundle getLogger overload during early runtime startup:** This overload may load `LoggerFinder` immediately; consider obtaining the basic logger first and passing the bundle when logging.
- **Trying to use System.Logger to configure handlers or levels:** Configuration must be done through the backend's API.

## 10. Official References

- [System.getLogger — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html): obtaining a logger by name and by `ResourceBundle`; loggers associated with the caller's module.
- [System.Logger — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.html): `log` overloads, lazy `Supplier`, `Throwable`, `ResourceBundle`, and `isLoggable`.
- [System.Logger.Level — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.Level.html): severity levels and mapping to JUL.
- [System.LoggerFinder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.LoggerFinder.html): `ServiceLoader`, default backend, configuration, and custom providers.
- [java.util.logging — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/package-summary.html): the JUL backend and configuring handlers/levels.