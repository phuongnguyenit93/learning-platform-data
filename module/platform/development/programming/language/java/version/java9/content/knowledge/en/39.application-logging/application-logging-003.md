# isLoggable and Messages via Supplier

## 1. Goal: Avoiding Unnecessary Log Message Construction

In Java applications, logging commonly occurs at multiple levels such as `SEVERE`, `WARNING`, `INFO`, `CONFIG`, `FINE`, `FINER`, and `FINEST`. Log levels allow applications to control the amount of information recorded based on the runtime environment.

A debug message may need to call CPU-intensive methods, traverse an object graph, serialize state, or concatenate multiple strings. If the `FINE` level is disabled, building the message before calling the logger still consumes resources even though no log record is emitted.

`java.util.logging.Logger` provides two complementary APIs:

- `isLoggable(Level)`: checks whether the logger enables the requested log level under its current effective level.
- `log(Level, Supplier<String>)`: constructs the message by invoking the `Supplier` only when the logger enables the corresponding level.

The `Supplier` overloads of `Logger`, including `log(Level, Supplier<String>)` and `fine(Supplier<String>)`, have been available since Java 8. They remain current APIs in Java 9 and later JDKs; they were not newly added specifically in Java 9.

## 2. Logger Level and isLoggable

Example:

~~~java
Logger logger = Logger.getLogger(OrderService.class.getName());

if (logger.isLoggable(Level.FINE)) {
    logger.fine("Preparing order diagnostics");
}
~~~

`isLoggable` returns `true` when the logger is currently enabled for the passed log level. The check is based on the logger's effective level; if the logger's own level is `null`, it inherits the level from the nearest parent logger that has a non-null level.

The standard levels ordered from highest to lowest severity:

| Level | Standard value | Common meaning |
|---|---:|---|
| `SEVERE` | 1000 | Serious error |
| `WARNING` | 900 | Warning condition |
| `INFO` | 800 | Operational event |
| `CONFIG` | 700 | Configuration information |
| `FINE` | 500 | Debug information |
| `FINER` | 400 | More detailed debug information |
| `FINEST` | 300 | Very detailed trace |
| `ALL` | `Integer.MIN_VALUE` | Enable all levels |
| `OFF` | `Integer.MAX_VALUE` | Disable logging |

A log level is accepted when its value is equal to or higher than the logger's effective level. For example, a logger with level `INFO` accepts `INFO`, `WARNING`, and `SEVERE`, while discarding `CONFIG`, `FINE`, `FINER`, and `FINEST`.

`isLoggable` is a state check at the moment of invocation. It is not a lock, does not synchronize threads, and does not guarantee that a handler will ultimately publish the record.

## 3. Supplier Defers Message Construction

`Supplier<String>` is a function taking no arguments and providing a string when called. You can pass a lambda directly:

~~~java
logger.log(Level.FINE, () ->
        "Current order state = " + buildExpensiveSnapshot(order));
~~~

If the logger does not enable `FINE`, the `Supplier` is not called. Consequently, neither `buildExpensiveSnapshot(order)` nor the string concatenation inside the lambda runs.

Compare the two approaches:

~~~java
// Builds the string eagerly, even when FINE is disabled.
logger.fine("state = " + buildExpensiveSnapshot(order));

// Builds the string only when FINE is enabled.
logger.fine(() -> "state = " + buildExpensiveSnapshot(order));
~~~

The second approach defers the computation inside the lambda as well. Putting only the string concatenation inside the `Supplier` is not enough if the expensive data was already computed beforehand:

~~~java
// Still eager: buildExpensiveSnapshot runs before calling log.
String snapshot = buildExpensiveSnapshot(order);
logger.fine(() -> "state = " + snapshot);
~~~

Place the work to be deferred inside the `Supplier` or guard it behind an appropriate `isLoggable` check.

## 4. Common Supplier Overloads

`Logger` has convenience methods for each level:

~~~java
logger.severe(() -> createMessage());
logger.warning(() -> createMessage());
logger.info(() -> createMessage());
logger.config(() -> createMessage());
logger.fine(() -> createMessage());
logger.finer(() -> createMessage());
logger.finest(() -> createMessage());
~~~

General form:

~~~java
logger.log(Level.FINE, () -> createMessage());
~~~

If you need to attach an exception to the `LogRecord`:

~~~java
try {
    processRequest();
} catch (IOException ex) {
    logger.log(Level.WARNING, ex,
            () -> "Cannot process request " + requestId);
}
~~~

In the overload with `Throwable`, the exception is stored in the `thrown` property of `LogRecord`. The formatter can handle the stack trace separately; the exception is not treated as a substitution parameter in a message pattern.

These APIs suit messages that require dynamic computation. For fixed messages, the overload taking `String` is simpler.

## 5. When to Use Supplier vs. isLoggable?

If you only need to construct a log string lazily, prefer `Supplier` directly:

~~~java
logger.fine(() -> "cache entries = " + cache.size());
~~~

There is no need to write:

~~~java
if (logger.isLoggable(Level.FINE)) {
    logger.fine(() -> "cache entries = " + cache.size());
}
~~~

`Supplier` already defers message creation when the level is not enabled. Repeating the check does not make logging safer and usually brings no benefit.

Use `isLoggable` when multiple expensive steps must run before a message can be constructed, or when the computed results are used across multiple statements:

~~~java
if (logger.isLoggable(Level.FINE)) {
    DiagnosticSnapshot snapshot = collectDiagnostics(order);
    String correlation = findCorrelationId(order);

    logger.log(Level.FINE, () ->
            formatDiagnostics(snapshot, correlation));
}
~~~

Here, `collectDiagnostics` and `findCorrelationId` run only when `FINE` is enabled. The `Supplier` further defers string formatting until the logger actually accepts the log level.

If only a single computation is needed to create the message, putting that computation inside a `Supplier` is shorter and less repetitive.

## 6. isLoggable Does Not Guarantee Handler Output

`Logger` and `Handler` have separate filtering layers:

1. `Logger` checks its own effective level.
2. If the log level is accepted, `Logger` creates a `LogRecord`; for `Supplier` overloads, the message is generated at this step.
3. The `LogRecord` is passed to the appropriate `Handler`s.
4. Each `Handler` can check its own level and `Filter` before publishing.

Therefore:

- `isLoggable(Level.FINE)` can return `true` yet no log line appears if all `Handler`s disable `FINE` or a filter rejects the record.
- The `Supplier` may still have been invoked because the logger accepted the log level before the `Handler` filtered it.
- `isLoggable` does not pre-check all `Handler` filters and does not guarantee logs are written to the console, file, or centralized system.

When diagnosing missing logs, check the `Logger`'s effective level, `Handler` levels, `Filter`s, `useParentHandlers`, `Formatter`, and `LogManager` configuration.

## 7. Message Parameterization and Its Limits

Java Util Logging supports message patterns and parameters:

~~~java
logger.log(Level.FINE, "Order {0} has status {1}",
        new Object[] { orderId, status });
~~~

This avoids manual string concatenation before calling the logger. The formatter can format the parameters when processing the `LogRecord`.

However, expressions used to produce arguments are still evaluated by Java before the method call:

~~~java
logger.log(Level.FINE, "Snapshot: {0}",
        buildExpensiveSnapshot(order));
~~~

`buildExpensiveSnapshot(order)` still runs even when `FINE` is disabled. If computing the argument itself is expensive, use `Supplier`:

~~~java
logger.log(Level.FINE, () ->
        "Snapshot: " + buildExpensiveSnapshot(order));
~~~

A practical rule:

- Fixed message: use `String`.
- Message with simple parameters: use a message pattern.
- Message or parameter requiring expensive computation: use `Supplier`.
- Multiple expensive diagnostic steps: use `isLoggable` to guard the whole block, then `Supplier` for formatting.

## 8. Suppliers Should Be Pure and Side-Effect Free

Do not use a `Supplier` to execute business logic:

~~~java
// Bad: log level determines whether state is updated.
logger.fine(() -> {
    metrics.incrementCounter();
    return "counter updated";
});
~~~

If `FINE` is off, the counter does not increment. When `FINE` is on, the counter increments solely because of logging configuration. This changes business behavior across environments.

A `Supplier` should only read state and build diagnostic content. Avoid:

- Writing data or updating business state.
- Sending network requests or performing unnecessary I/O.
- Consuming streams, iterators, or single-use resources.
- Calling methods with side effects.
- Reading sensitive data and putting it verbatim into logs.

A `Supplier` is invoked only when the logger enables the corresponding level. When the level is disabled, the `Supplier`'s body does not execute; therefore, never place required logic inside it.

If a `Supplier` throws an unchecked exception when invoked, the exception can propagate back to the caller of the logging method. Keep message builders stable enough so logging does not disrupt the main processing flow.

## 9. Level Configuration and Race Conditions

A common pattern:

~~~java
if (logger.isLoggable(Level.FINE)) {
    Snapshot snapshot = collectDiagnostics();
    logger.log(Level.FINE, () -> format(snapshot));
}
~~~

Logging configuration can change while the program is running. Between calling `isLoggable` and calling `log`, the level could be modified by a logging management thread:

- If the check returns `true`, but the level is disabled before calling `log`, `snapshot` was computed while the `Supplier` may not be invoked.
- If the check returns `false`, but the level is enabled immediately afterward, the block does not run and that log call is skipped.

This is not a `Logger` bug; `isLoggable` is a state snapshot, not an operation synchronized with the subsequent `log` call.

Do not use `isLoggable` to protect shared data or replace locks. If diagnostic data needs consistency across multiple fields, use synchronization or create an immutable snapshot according to the application's concurrency rules.

## 10. Complete Java Example: Proving Supplier Runs Only When FINE Is Enabled

The following program creates a dedicated `Logger`, disables parent handlers, and attaches a simple `Handler` for stable output. It counts how many times the `Supplier` is called in two states: `FINE` disabled and `FINE` enabled. The example also shows that an unchecked exception from a `Supplier` propagates back to the caller.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggerSupplierDemo {
    private static int expensiveCalculation() {
        return 42;
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger(
                "demo.supplier." + System.nanoTime());
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                if (isLoggable(record)) {
                    System.out.println(record.getLevel().getName()
                            + ": " + record.getMessage());
                }
            }

            @Override
            public void flush() { }

            @Override
            public void close() { }
        };
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger supplierCalls = new AtomicInteger();
        try {
            System.out.println("FINE enabled initially = "
                    + logger.isLoggable(Level.FINE));
            logger.log(Level.FINE, () -> {
                supplierCalls.incrementAndGet();
                return "expensive value=" + expensiveCalculation();
            });
            System.out.println("supplier calls while disabled = "
                    + supplierCalls.get());

            logger.setLevel(Level.FINE);
            System.out.println("FINE enabled after level change = "
                    + logger.isLoggable(Level.FINE));
            logger.log(Level.FINE, () -> {
                supplierCalls.incrementAndGet();
                return "expensive value=" + expensiveCalculation();
            });
            System.out.println("supplier calls after enabled = "
                    + supplierCalls.get());

            try {
                logger.log(Level.FINE, () -> {
                    throw new IllegalStateException("supplier failure");
                });
            } catch (IllegalStateException ex) {
                System.out.println("supplier exception = "
                        + ex.getClass().getSimpleName());
            }
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

Save the source as `LoggerSupplierDemo.java`, compile, and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all LoggerSupplierDemo.java
java LoggerSupplierDemo
~~~

Output:

~~~text
FINE enabled initially = false
supplier calls while disabled = 0
FINE enabled after level change = true
FINE: expensive value=42
supplier calls after enabled = 1
supplier exception = IllegalStateException
~~~

The source is compatible with Java 9; you can verify with:

~~~bash
javac --release 9 -Xlint:all LoggerSupplierDemo.java
java LoggerSupplierDemo
~~~

The example confirms that `Supplier` is not invoked when `FINE` is disabled and is invoked when `FINE` is enabled. The `Handler` is set to `ALL` so that `FINE` records accepted by the `Logger` can appear. The exception test runs only after `FINE` is enabled.

## 11. Modules and Application Configuration

In modular applications from Java 9 onward, if code uses `java.util.logging`, the module must declare the dependency:

~~~java
module com.example.app {
    requires java.logging;
}
~~~

If the application runs on the classpath, `module-info.java` is not required.

Levels can be configured in code, in a `LogManager` configuration file, or via the application's logging system. Avoid setting individual logger levels arbitrarily in shared libraries; the deployed application should decide log levels for each environment.

Do not log passwords, access tokens, session cookies, private keys, or unnecessary personal data in a `Supplier`. Lazy evaluation only saves message construction work when the level is disabled; it does not automatically sanitize sensitive data or restrict log file permissions.

## 12. Common Pitfalls

- **Concatenating strings before calling the logger:** The message is already built even when the level is disabled; move string concatenation into a `Supplier`.
- **Running expensive computations outside the lambda:** `Supplier` is lazy, but the data was already computed; move the computation inside the lambda or use `isLoggable`.
- **Always checking isLoggable before Supplier:** Usually a redundant check; invoke `Supplier` directly if you only need a lazy message.
- **Using isLoggable as synchronization:** Checking the level does not lock data and does not synchronize with subsequent log calls.
- **Assuming isLoggable guarantees output:** Handlers have their own levels and Filters and may discard the record.
- **Putting side effects in Supplier:** Business behavior will depend on logging configuration.
- **Using parameterized logging with expensive argument expressions:** Arguments are evaluated before calling log; use `Supplier` when computation needs to be deferred.
- **Assuming Supplier exceptions are always swallowed by the logger:** Unchecked exceptions can propagate to the caller; keep message builders stable.
- **Logging entire objects indiscriminately:** `toString()` may be expensive, throw exceptions, or expose sensitive data.
- **Continuously creating new loggers:** Loggers are managed in `LogManager`; use loggers named by subsystem/class and hold stable references.

## 13. Logging Review Checklist

1. Does the log level match its operational and debugging purpose?
2. Is the message built before checking the level?
3. Is expensive computation inside a `Supplier` or guarded by `isLoggable`?
4. Is there a redundant `isLoggable` check before a `Supplier`?
5. Are `Logger` levels confused with `Handler` levels or `Filter`s?
6. Does the `Supplier` have side effects, I/O, or business state updates?
7. Can the `Supplier` throw an exception that disrupts the processing flow?
8. Does the logged data contain secrets or unnecessary personal data?
9. If levels change at runtime, does code rely improperly on an earlier check result?
10. Is the logger configured at the right application layer, and does the module require `java.logging`?

## 14. References

- [Logger — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/logging/Logger.html)
- [Logger — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html)
- [Level — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Level.html)
- [Supplier — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html)
- [LogRecord — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html)