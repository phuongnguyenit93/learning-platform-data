# System.LoggerFinder and Forwarding Services

Java 9 introduced the Platform Logging API and service in JEP 264. This API provides **System.Logger** so that classes in the Java platform and libraries can emit logs without depending directly on a specific logging framework. **System.LoggerFinder** is the SPI that allows an application to select a backend and forward those log messages to the framework the application is using.

The basic flow is: code calls `System.getLogger()`, the runtime delegates the request to `LoggerFinder`, `LoggerFinder` returns a `System.Logger`, and the logger forwards messages to the backend. A provider can connect this API to `java.util.logging`, SLF4J, Log4j 2, or another backend.

`System.LoggerFinder` is the integration point for the Platform Logging API. It does not replace the logging facade the application already uses, nor does it configure the backend itself. Applications can continue logging business events through their framework's facade; `LoggerFinder` routes logs from the JDK and libraries using `System.Logger` into the same logging system.

## 1. What Problem Does the Platform Logging API Solve?

Before Java 9, a library or JDK class that wanted to log typically had to choose a specific API, such as `java.util.logging`. If the application used a different framework, platform logs and application logs could go through two separate backends or configurations.

JEP 264 introduced a small, backend-independent API:

- **System.Logger** defines the minimal logging operations.
- **System.LoggerFinder** is the service that creates loggers per name and module.
- A **LoggerFinder provider** connects `System.Logger` to the backend chosen by the application.
- The backend is responsible for level filtering, output configuration, formatting, storage, and rotation.

For example, a library using `System.getLogger("com.example.http")` does not need to know whether the application uses JUL or Log4j. When the application installs a suitable provider, messages from the library can be routed to that backend.

The Platform Logging API targets the logging needs of the Java platform and libraries. It is not a full-featured framework replacing every logging facade. Applications typically still use their chosen backend's API for business logs, because those APIs can provide additional markers, structured logging, context, configuration, or specialized integrations.

## 2. Relationship Between System.getLogger(), LoggerFinder, and the Backend

Typical call flow:

~~~text
JDK class / library / application
              |
              v
       System.getLogger(name)
              |
              v
 System.LoggerFinder.getLogger(name, module)
              |
              v
        System.Logger
              |
              v
     Forwarding adapter
              |
              v
 JUL / SLF4J / Log4j 2 / other backend
~~~

`System.getLogger(name)` is the common entry point. The runtime determines the caller's module and asks `LoggerFinder` to create a logger for that name-and-module pair.

`LoggerFinder` returns a `System.Logger` object. The logger can be a thin adapter around a backend logger. When receiving a log call, the adapter forwards the level, message, parameters, `ResourceBundle`, and `Throwable` to the backend API.

You can call `System.LoggerFinder.getLoggerFinder()` directly to obtain the active finder. This call can trigger immediate loading and initialization of the logging system. In ordinary application code, obtain loggers via `System.getLogger()` and let the runtime manage the initialization lifecycle.

A single JVM has one system-wide `LoggerFinder`. All modules and libraries in the same runtime use that selected finder.

## 3. System.Logger and Log Levels

`System.Logger` provides seven levels in ascending order of severity:

| System.Logger.Level | Common meaning | Corresponding java.util.logging.Level |
|---|---|---|
| ALL | Allow all levels | ALL |
| TRACE | Detailed diagnostic information | FINER |
| DEBUG | Debug information | FINE |
| INFO | Operational information | INFO |
| WARNING | Situation requiring attention | WARNING |
| ERROR | Error requiring handling | SEVERE |
| OFF | Disable all levels | OFF |

This is the official JDK severity mapping when using `java.util.logging`. A provider forwarding to another backend must define an equivalent mapping, ensuring severities are not reordered and required levels are not lost.

Main operations of `System.Logger`:

- `getName()` returns the logger name.
- `isLoggable(level)` indicates whether the current level is loggable.
- `log(level, message)` logs a message.
- `log(level, format, parameters)` logs a parameterized message.
- `log(level, message, throwable)` attaches an exception to the log event.
- `log(level, supplier)` lazily constructs a message.
- Two overloads accepting `ResourceBundle` support localization.

The simpler overloads are default methods that ultimately delegate to the two `log` methods accepting `ResourceBundle`. A provider usually only needs to implement the two core `log` methods, `getName()`, and `isLoggable()`.

## 4. Messages, Parameters, Localization, and Supplier

The `System.Logger` overload accepting `format` and `parameters` uses **MessageFormat** rules, not `printf` syntax.

~~~java
System.Logger logger = System.getLogger("com.example.payment");

logger.log(System.Logger.Level.INFO,
        "Processed {0} payments for account {1}",
        new Object[] {12, "A-102"});
~~~

When forwarding to a backend, the adapter should preserve the `format` and `Object[]` parameters if the backend supports message formatting. Avoid eagerly concatenating or formatting strings if you want the backend to perform localization, formatting, or parameter handling according to its configuration.

If a `ResourceBundle` is present, the message is treated as a key in the bundle:

~~~java
logger.log(System.Logger.Level.INFO, bundle,
        "payment.completed", new Object[] {paymentId});
~~~

The provider must pass both the `ResourceBundle` and `parameters` to the backend. Dropping the bundle prevents the backend from translating the key by locale as expected.

`System.LoggerFinder.getLocalizedLogger(name, bundle, module)` by default calls `getLogger()` and wraps the logger so log calls without a bundle use the supplied bundle. A provider may override this method if the backend has its own localization mechanism. By default, a `Supplier` returning a pre-built `String` is not treated as a message key to translate.

`Supplier` avoids building messages when the level is disabled:

~~~java
logger.log(System.Logger.Level.DEBUG,
        () -> buildExpensiveDiagnosticMessage());
~~~

The default method calls the supplier only if `isLoggable(DEBUG)` returns `true`. Therefore, the adapter's `isLoggable()` must accurately reflect the backend's state. If the adapter erroneously returns `true`, message-building work can occur even though the backend will drop the message.

## 5. How Is a LoggerFinder Provider Loaded?

The Java Runtime maintains a single `LoggerFinder` per JVM run. When a finder is needed, the runtime looks for a custom provider using **ServiceLoader** with the **system class loader**. If no provider is found, the runtime uses the default implementation.

Default implementation:

- If the `java.logging` module is present, the backend is `java.util.logging`.
- If the `java.logging` module is absent, the runtime uses a simple logger that writes messages of `INFO` and above to `System.err`.

The returned logger is not the place to configure logging. Setting levels, handlers, file outputs, formatters, or destinations is the backend's responsibility. With JUL, configure via `java.util.logging`; with another framework, use that framework's API or configuration.

The provider must have a no-arg constructor. Keep the constructor lightweight, avoiding opening connections, reading large configuration files, or calling other loggers inside the constructor. The Javadoc warns that heavy initialization can cause deadlocks or class loading cycles while the service provider is being instantiated.

Do not call `System.getLogger()` from inside the provider itself for internal logging. That call cycles back into the `LoggerFinder` being initialized and can create recursive loops. The provider should use the target backend it forwards to directly.

## 6. Registering a Provider on the Class Path

For a provider packaged on the class path, `ServiceLoader` requires a provider-configuration file in `META-INF/services`.

The file path must use the **binary name** of the service type. Because `LoggerFinder` is a nested class of `System`, the file name contains a dollar sign:

~~~text
META-INF/services/java.lang.System$LoggerFinder
~~~

The file content is the fully qualified name of the provider, one provider per line. For the example in this article:

~~~text
demo.logging.LoggerFinderDemo$Finder
~~~

Place the file in the JAR's resources directory, for example:

~~~text
src/main/resources/META-INF/services/java.lang.System$LoggerFinder
~~~

The JAR containing the provider must be on the class path at JVM startup, and the provider must be visible to the system class loader. A provider loaded only by an application-private child class loader may not be discovered by this mechanism.

In a JVM, package a single, explicitly chosen `LoggerFinder` provider. Do not rely on unstable ordering if multiple JARs declare competing providers.

## 7. Registering a Provider in a Named Module

If the provider is packaged as a named module, declare the service in `module-info.java`:

~~~java
module demo.logging.provider {
    requires java.logging;

    provides java.lang.System.LoggerFinder
        with demo.logging.LoggerFinderDemo.Finder;
}
~~~

The service name in the module descriptor uses the Java source name with a dot between `System` and `LoggerFinder`. The provider name is the fully qualified name of the provider class; if the provider is a static nested class, use a dot in the module descriptor.

The module containing the provider must be resolved into the boot module layer so the system class loader can discover the provider. When deploying with the module path, ensure the provider module is in the module graph at JVM startup.

Classpath service descriptors and `module-info` `provides` are two different packaging approaches. Choose the one matching your application's deployment model.

## 8. Role of the Module Parameter

The SPI method has the signature:

~~~java
System.Logger getLogger(String name, Module module)
~~~

The `module` parameter is the module of the caller that requested the logger. This information is important because logs from the JDK or system modules may require different handling than logs from the application.

A provider can use `module` to:

- Separate backend namespaces by module.
- Attach the module name to log event metadata.
- Apply per-module configuration or routing.
- Distinguish platform logs from application logs if the backend supports it.
- Preserve source information for traceability.

The module name is only an identifying metadata attribute at runtime. Do not treat it as an independent credential or authorization boundary. If the backend needs to enforce configuration permissions or log access control, the backend itself must enforce that policy.

The example in this article prepends the module name to the backend logger name. When the caller belongs to an unnamed module, the name is prefixed with `ALL-UNNAMED`; when the caller is in a named module, the module name is used as the prefix.

## 9. Designing a Forwarding Service Properly

A forwarding provider should keep the adapter simple and pass complete log information to the backend.

**Level mapping:** Map each `System.Logger.Level` to the corresponding backend severity. The mapping table must preserve the ordering `ALL`, `TRACE`, `DEBUG`, `INFO`, `WARNING`, `ERROR`, `OFF`.

**isLoggable():** Query the backend to see whether the level is enabled. The default methods of `System.Logger` use this result to decide whether to invoke a `Supplier`.

**Parameters:** Preserve the message format and parameter array. With JUL, you can use `LogRecord.setParameters()` so the formatter handles them.

**ResourceBundle:** Pass the bundle to the backend instead of dropping it or translating with an incorrect locale.

**Throwable:** Attach the `Throwable` to the log event's exception field. Do not convert the exception into a string parameter because the backend may need the stack trace and cause chain.

**Module context:** Retain the module or include the module name in the backend logger or metadata. Do not inadvertently discard the module.

**Thread safety:** Logger adapters can be called concurrently from multiple threads. Keep the adapter immutable and use a backend with appropriate thread safety.

**Lazy initialization:** Keep the finder constructor lightweight. Initialize the backend at an appropriate time and avoid depending on logging already being ready during bootstrap.

**Avoid loops:** Inside the provider, call the target backend API directly. Do not call `System.getLogger()` or re-fetch `LoggerFinder` to forward messages.

**Source attribution:** `System.Logger` does not pass source class and method in its `log` overloads. A backend might infer the caller automatically and see the adapter as the caller. If accurate source attribution is required, the adapter must use a specialized backend API or deliberate caller-lookup mechanism, after weighing the cost.

## 10. Complete Example: LoggerFinder Forwarding to JUL

The following example implements a provider using `java.util.logging` as its backend. The provider uses the module name to build the backend namespace, maps levels, and preserves `ResourceBundle`, `parameters`, and `Throwable`.

Place the source at:

~~~text
src/main/java/demo/logging/LoggerFinderDemo.java
~~~

~~~java
package demo.logging;

import java.util.Objects;
import java.util.ResourceBundle;
import java.util.ListResourceBundle;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.Formatter;

public class LoggerFinderDemo {
    public static final class Finder extends System.LoggerFinder {
        @Override
        public System.Logger getLogger(String name, Module module) {
            Objects.requireNonNull(name);
            Objects.requireNonNull(module);
            String moduleName = module.isNamed()
                    ? module.getName() : "ALL-UNNAMED";
            return new JulSystemLogger(
                    name, Logger.getLogger(moduleName + "." + name));
        }
    }

    private static final class JulSystemLogger implements System.Logger {
        private final String name;
        private final Logger backend;

        JulSystemLogger(String name, Logger backend) {
            this.name = name;
            this.backend = backend;
        }

        @Override
        public String getName() {
            return name;
        }

        @Override
        public boolean isLoggable(System.Logger.Level level) {
            return backend.isLoggable(toJulLevel(level));
        }

        @Override
        public void log(System.Logger.Level level, ResourceBundle bundle,
                        String message, Throwable thrown) {
            if (!isLoggable(level)) {
                return;
            }
            LogRecord record = new LogRecord(toJulLevel(level), message);
            record.setLoggerName(backend.getName());
            record.setResourceBundle(bundle);
            record.setThrown(thrown);
            backend.log(record);
        }

        @Override
        public void log(System.Logger.Level level, ResourceBundle bundle,
                        String format, Object... parameters) {
            if (!isLoggable(level)) {
                return;
            }
            LogRecord record = new LogRecord(toJulLevel(level), format);
            record.setLoggerName(backend.getName());
            record.setResourceBundle(bundle);
            record.setParameters(parameters);
            backend.log(record);
        }

        private static java.util.logging.Level toJulLevel(
                System.Logger.Level level) {
            switch (level) {
                case ALL: return java.util.logging.Level.ALL;
                case TRACE: return java.util.logging.Level.FINER;
                case DEBUG: return java.util.logging.Level.FINE;
                case INFO: return java.util.logging.Level.INFO;
                case WARNING: return java.util.logging.Level.WARNING;
                case ERROR: return java.util.logging.Level.SEVERE;
                case OFF: return java.util.logging.Level.OFF;
                default: throw new AssertionError(level);
            }
        }
    }

    public static final class Messages extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"connected", "connected to {0}"}
            };
        }
    }

    public static void main(String[] args) {
        Logger root = Logger.getLogger("");
        root.setLevel(java.util.logging.Level.ALL);
        for (Handler handler : root.getHandlers()) {
            handler.setLevel(java.util.logging.Level.ALL);
            handler.setFormatter(new Formatter() {
                @Override
                public String format(LogRecord record) {
                    String text = formatMessage(record);
                    Throwable thrown = record.getThrown();
                    if (thrown != null) {
                        text += " (" + thrown.getClass().getSimpleName() + ")";
                    }
                    return record.getLevel().getName() + " "
                            + record.getLoggerName() + " "
                            + text + System.lineSeparator();
                }
            });
        }

        System.out.println("finder: " +
                System.LoggerFinder.getLoggerFinder().getClass().getName());

        System.Logger logger = System.getLogger("demo");
        logger.log(System.Logger.Level.INFO, "startup complete");
        logger.log(System.Logger.Level.DEBUG,
                "cache hit {0}", new Object[] {3});
        logger.log(System.Logger.Level.INFO, new Messages(),
                "connected", new Object[] {"database"});
        logger.log(System.Logger.Level.ERROR, "request failed",
                new IllegalStateException("offline"));

        AtomicInteger supplierCalls = new AtomicInteger();
        logger.log(System.Logger.Level.DEBUG, () -> {
            supplierCalls.incrementAndGet();
            return "lazy diagnostic";
        });
        System.out.println("supplier calls: " + supplierCalls.get());
    }
}
~~~

The `Finder` class is a `public static` nested class and has a default no-arg constructor. The `JulSystemLogger` class implements the two core `log` overloads along with `getName()` and `isLoggable()`; the remaining overloads are provided by `System.Logger` as default methods.

## 11. Compiling, Registering, and Running the Example

Compile the source targeting Java 9 APIs:

~~~bash
javac --release 9 -d out src/main/java/demo/logging/LoggerFinderDemo.java
~~~

Create the service descriptor:

~~~text
out/META-INF/services/java.lang.System$LoggerFinder
~~~

File content:

~~~text
demo.logging.LoggerFinderDemo$Finder
~~~

After the resource has been copied into the `out` directory, run:

~~~bash
java -cp out demo.logging.LoggerFinderDemo
~~~

`stdout` output:

~~~text
finder: demo.logging.LoggerFinderDemo$Finder
INFO ALL-UNNAMED.demo startup complete
FINE ALL-UNNAMED.demo cache hit 3
INFO ALL-UNNAMED.demo connected to database
SEVERE ALL-UNNAMED.demo request failed (IllegalStateException)
FINE ALL-UNNAMED.demo lazy diagnostic
supplier calls: 1
~~~

The output shows:

- The runtime loaded the custom `Finder` from the service descriptor.
- `INFO` was mapped to JUL `INFO`.
- `DEBUG` was mapped to JUL `FINE`.
- `ResourceBundle` was used to translate key `connected` to `connected to database`.
- `Throwable` was preserved on the `LogRecord`.
- `Supplier` was invoked because `DEBUG` was enabled.

If running the same provider inside a named module, the backend logger name is prefixed with the module name instead of `ALL-UNNAMED`. For example, module `demo.logging.provider` creates backend logger `demo.logging.provider.demo`.

## 12. Deploying with a Named Module

You can use the same source code while replacing the service descriptor with `module-info.java`:

~~~java
module demo.logging.provider {
    requires java.logging;

    provides java.lang.System.LoggerFinder
        with demo.logging.LoggerFinderDemo.Finder;
}
~~~

Compile the module:

~~~bash
javac --release 9 -d out \
    src/module-info.java \
    src/main/java/demo/logging/LoggerFinderDemo.java
~~~

Run the provider module:

~~~bash
java --module-path out \
    -m demo.logging.provider/demo.logging.LoggerFinderDemo
~~~

In the module descriptor, the provider is declared using the Java source name `demo.logging.LoggerFinderDemo.Finder`. If packaged as a JAR, the module descriptor must be at the root of the modular JAR and the provider module must be resolved at startup.

## 13. When Is a Custom Provider Needed?

If the application only needs JDK logs through `java.util.logging`, the default provider already performs that forwarding when the `java.logging` module is present. There is no need to write a new `LoggerFinder` just to repeat the same path.

A custom provider is useful when an application wants to:

- Route logs from `System.Logger` to SLF4J or Log4j 2.
- Consolidate logs from the JDK, libraries, and frameworks into a single backend.
- Apply naming conventions or per-module routing.
- Use the same level and destination configuration for platform logs and application logs.
- Add module metadata or runtime context to log events.

In real implementations, replace `JulSystemLogger` with an adapter for the target backend. Code calling `System.getLogger()` in libraries does not need to change.

If the backend has a JUL-to-SLF4J or SLF4J-to-JUL bridge, check the bridge direction to avoid loops. For example, a provider forwarding `System.Logger` to JUL while a JUL handler forwards back to a facade that calls `System.Logger` can create a logging loop. Establish a single, clear forwarding direction.

## 14. Common Pitfalls and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Wrong service descriptor filename | ServiceLoader cannot find the provider | Use exact `META-INF/services/java.lang.System$LoggerFinder` |
| Using a dot instead of a dollar sign in the service filename | Wrong binary name for the nested service type | Filename must use `java.lang.System$LoggerFinder` |
| Non-public provider or missing no-arg constructor | ServiceLoader cannot instantiate the provider | Make the class `public` with a no-arg constructor |
| Placing the provider only in a child class loader | System class loader cannot see the provider | Place the provider on the class path or module path at startup |
| Multiple competing providers | The selected backend may be unexpected | Package only one explicitly chosen provider |
| Heavy backend initialization in the constructor | Risk of deadlock or class loading cycle | Keep constructor lightweight and initialize backend lazily as needed |
| Calling System.getLogger() inside the provider | Can re-enter the same LoggerFinder and cause recursion | Call the backend's facade directly |
| Incorrect level mapping | DEBUG may be promoted to INFO or ERROR downgraded | Map by severity and test every level |
| isLoggable() disagrees with the backend | Supplier runs unnecessarily or logs are dropped | Query state from the backend and re-check when logging |
| Formatting messages with printf | Placeholders are not processed per MessageFormat | Use MessageFormat semantics or let the backend format |
| Dropping ResourceBundle or parameters | Loses localization and formatted data | Pass both bundle and parameters to the backend |
| Converting Throwable to a string | Loses exception object and stack trace | Put Throwable in the log event's exception field |
| Ignoring the module parameter | Loses ability to distinguish log sources by module | Keep module in logger namespace or metadata |
| Configuring via System.Logger | The API provides no general backend configuration | Configure through the backend's own API |
| Using LoggerFinder as the sole business facade | Missing framework-specific features | Use the backend facade for business logs, LoggerFinder for the Platform Logging API |

## 15. Key Takeaways

- `System.Logger` and `System.LoggerFinder` were introduced in Java 9 via JEP 264.
- `LoggerFinder` is the service provider that creates `System.Logger` instances and connects them to a backend.
- Each JVM has only one system-wide `LoggerFinder`.
- The runtime discovers providers via `ServiceLoader` and the system class loader; if none is found, it uses the default implementation.
- The default backend is `java.util.logging` if the `java.logging` module is present; otherwise, a simple logger writes `INFO` and above to `System.err`.
- Classpath providers use `META-INF/services/java.lang.System$LoggerFinder`; modular providers use `provides java.lang.System.LoggerFinder with ...`
- `getLogger(name, module)` receives the caller's module; providers should preserve this context.
- Map levels by severity, and preserve `ResourceBundle`, `parameters`, and `Throwable`.
- `isLoggable()` must reflect the backend so lazy `Supplier` works properly.
- Do not call `System.getLogger()` from inside the provider and avoid heavy initialization when the service is loaded.
- Logging configuration belongs to the backend; `System.LoggerFinder` is not a framework configuration API.
- Use `LoggerFinder` to forward the Platform Logging API; use the framework's facade for business logs.
- Verify bridge direction to avoid loops between JUL, SLF4J, and Log4j.

## References

- [JEP 264 — Platform Logging API and Service](https://openjdk.org/jeps/264)
- [System.LoggerFinder — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/System.LoggerFinder.html)
- [System.LoggerFinder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.LoggerFinder.html)
- [System.Logger — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/System.Logger.html)
- [System.Logger — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.html)
- [System.Logger.Level — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.Level.html)
- [System — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html)
- [ServiceLoader — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [java.util.logging — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/package-summary.html)