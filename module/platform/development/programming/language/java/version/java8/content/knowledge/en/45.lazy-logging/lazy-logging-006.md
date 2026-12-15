# Testing Log Content and Message Creation Cost in Java 8

## 1. Why Test Both Log Content and Message Creation Cost?

Logging provides observability into an application: which requests were processed, how long an operation took, which business branch was chosen, which errors occurred, and where the cause might lie. A useful log line must meet two requirements: **correct content** and **reasonable cost**.

Example:

~~~java
logger.fine("Request state: " + buildExpensiveSnapshot());
~~~

Java evaluates the expression passed to the method before calling `fine`. Therefore `buildExpensiveSnapshot()` still runs even when level FINE is not recorded. If the snapshot must traverse large collections, call multiple getters, or serialize objects, the cost still occurs on the main processing path.

Java 8 provided overloads accepting `Supplier<String>` on `java.util.logging.Logger`:

~~~java
logger.fine(() -> "Request state: " + buildExpensiveSnapshot());
~~~

If the logger's effective level does not allow FINE, the supplier is not called and the message-building inside is skipped. This is the right approach for expensive debug messages in Java 8 and later.

The Knowledge lesson **“Testing Log Content and Message Creation Cost”** belongs to the **Lazy Logging** group, **Java 8** module. It focuses on `java.util.logging` (JUL), the API built into the JDK: inspecting `LogRecord`, using a Handler to capture logs in tests, formatting parameterized messages, preserving exceptions in records, controlling logger levels and handler levels, lazy logging with Supplier, comparing parameterized messages with concatenation, verifying object creation cost, and benchmarking practices. All APIs used exist in Java 8 and remain supported in modern Java.

**Goal:** test logs as part of the application contract, while proving via counters that expensive message creation is genuinely skipped when the level is disabled. Do not infer performance merely from a concise line of code; measure the right workload when making optimization decisions.

## 2. Components to Understand in java.util.logging

JUL divides the logging process into parts:

| Component | Role |
| --- | --- |
| **Logger** | Receives log requests, checks effective level and logger filter, creates/forwards LogRecord |
| **Level** | Importance level and log filtering threshold |
| **LogRecord** | Holds level, message, parameters, exception, logger name, and event metadata |
| **Handler** | Receives records, checks its own level/filter, then writes to console, file, stream, or other sink |
| **Formatter** | Converts LogRecord into output text; usually formats parameters and localization |
| **Filter** | Decides whether to accept a log request/record |
| **Supplier<String>** | Supplies the message when the logger allows the corresponding level |

A log request typically flows through:

~~~text
logger.info(...)
     |
     v
check effective Logger level
     |
     v
create LogRecord / get message from Supplier if using lazy overload
     |
     v
Logger Filter (if any)
     |
     v
registered Handlers
     |
     +--> Handler level / Handler Filter
     |
     v
Formatter builds text
     |
     v
console, file, socket, collector, or other sink
~~~

Two key points when writing tests:

- `Logger.isLoggable(level)` reflects the **effective level of the logger**, accounting for levels inherited from parent loggers. It does not prove a specific handler will write the record to a sink.
- A Handler has its own level and filter. A logger may allow FINE while a handler only accepts WARNING and above; FINE records still will not appear in that handler.

### Standard Levels

JUL has commonly used levels, from highest to lowest:

| Level | Common practical meaning |
| --- | --- |
| SEVERE | Serious failure preventing a feature from completing |
| WARNING | Abnormal situation requiring attention, can continue |
| INFO | Significant operational event |
| CONFIG | Configuration information |
| FINE | Basic debug details |
| FINER | Deeper debug details |
| FINEST | Most detailed trace |

There are also OFF to disable and ALL to permit all levels. When a logger sets threshold INFO, levels INFO, WARNING, and SEVERE are allowed; CONFIG, FINE, FINER, and FINEST are dropped at the level-check step.

**Do not use `getLevel() == Level.FINE` to decide whether logging is enabled.** `getLevel()` can return null when a logger inherits its level from a parent. Use `isLoggable(Level.FINE)` to check the effective level.

## 3. LogRecord Is the Object to Inspect in Unit Tests

If tests only read console strings produced by `SimpleFormatter`, output can vary by execution time and timezone, executing thread, source class/method, Formatter config, stack trace formatting, locale, resource bundle, handler, and test environment.

Most business tests only need to verify the **record**:

- Does `record.getLevel()` have the expected level?
- Does `record.getMessage()` have the expected message/template?
- Does `record.getParameters()` have the expected arguments?
- Does `record.getThrown()` hold the expected exception?
- Does `record.getLoggerName()` belong to the expected logger?
- If checking formatted strings is needed, does `Formatter.formatMessage(record)` produce the right content?

For parameterized messages, `getMessage()` usually returns the **raw template**, such as `"Processed {0} rows for {1}"`. Arguments reside in `getParameters()`. The Formatter handles localization and `MessageFormat`-style formatting.

### Capturing Logs with a Dedicated Handler

In tests, create an isolated logger, disable forwarding to parent loggers, and attach a handler that only stores records:

~~~java
static final class CaptureHandler extends Handler {
    final List<LogRecord> records = new ArrayList<LogRecord>();

    @Override
    public void publish(LogRecord record) {
        if (isLoggable(record)) {
            records.add(record);
        }
    }

    @Override public void flush() {}
    @Override public void close() {}
}
~~~

Configure the logger:

~~~java
Logger logger = Logger.getAnonymousLogger();
CaptureHandler handler = new CaptureHandler();

logger.setUseParentHandlers(false);
logger.setLevel(Level.ALL);
handler.setLevel(Level.ALL);
logger.addHandler(handler);
~~~

`Logger.getAnonymousLogger()` creates an isolated logger for tests, avoiding modifying named loggers that other production code might use. `setUseParentHandlers(false)` prevents duplicate output to the console or global handlers. Setting both logger and handler to ALL ensures the test does not accidentally filter out records.

Detach the handler after the test:

~~~java
try {
    // Perform and assert logging.
} finally {
    logger.removeHandler(handler);
    handler.close();
}
~~~

In multi-threaded tests, the record list should be a thread-safe collection or the handler should synchronize `publish()`. Examples here run single-threaded, so `ArrayList` suffices.

**Do not assert timestamps, thread IDs, or exact full console lines** if they are not part of the business contract. Test stable log data first, then have separate integration tests for sink/formatter configuration if needed.

## 4. Program 1 — Verifying the Supplier Only Builds Messages When Level Is Enabled

The file **SupplierLazinessDemo.java** uses `AtomicInteger` to count how many times the supplier is called. When the logger is set to INFO, calling `fine(Supplier)` does not run the supplier. After enabling FINE, the supplier runs exactly once.

~~~java
import java.util.*;
import java.util.logging.*;
import java.util.concurrent.atomic.AtomicInteger;

public class SupplierLazinessDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger builds = new AtomicInteger();

        try {
            logger.fine(() -> {
                builds.incrementAndGet();
                return "expensive snapshot";
            });

            int disabledBuilds = builds.get();
            int disabledRecords = handler.records.size();

            logger.setLevel(Level.FINE);
            logger.fine(() -> {
                builds.incrementAndGet();
                return "expensive snapshot";
            });

            check(disabledBuilds == 0, "supplier disabled");
            check(disabledRecords == 0, "no disabled record");
            check(builds.get() == 1, "supplier enabled");
            check(handler.records.size() == 1, "one record");
            check("expensive snapshot".equals(
                handler.records.get(0).getMessage()), "message");

            System.out.println(
                "supplierCallsWhenDisabled=" + disabledBuilds);
            System.out.println(
                "recordsWhenDisabled=" + disabledRecords);
            System.out.println(
                "supplierCallsAfterEnable=" + builds.get());
            System.out.println(
                "capturedMessage=" +
                handler.records.get(0).getMessage());
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

Compile and run with JDK 8:

~~~bash
javac -encoding UTF-8 SupplierLazinessDemo.java
java SupplierLazinessDemo
~~~

On newer JDKs, you can enforce Java 8 API compatibility:

~~~bash
javac --release 8 -encoding UTF-8 SupplierLazinessDemo.java
java SupplierLazinessDemo
~~~

**Verified stdout:**

~~~text
supplierCallsWhenDisabled=0
recordsWhenDisabled=0
supplierCallsAfterEnable=1
capturedMessage=expensive snapshot
PASS
~~~

The result proves the supplier body is not invoked when the effective logger level rejects FINE, and is invoked once when FINE is enabled.

### Supplier Does Not Mean All Logging Is Free

Lazy overloads only defer **message creation inside the supplier** until the logger permits the level. There is still method-call cost, level checking, and potential lambda object creation/capture; the JIT may optimize some cases, yet “zero allocation” must not be promised on every runtime.

Additionally, a supplier can be called when the logger level permits even if a Logger Filter or Handler level/filter later drops the record. Thus, supplier reduces cost when the level is off; it does not guarantee the message is written to a sink.

## 5. How Do Concatenation, Parameterized Messages, and Supplier Differ?

Three common approaches:

### Approach A — String Concatenation Before Calling Logger

~~~java
logger.fine("Request state: " + buildSnapshot());
~~~

`buildSnapshot()` and string creation occur **before** the logger checks the level. When FINE is off, the cost still happens.

### Approach B — Template with Parameters

~~~java
logger.log(Level.FINE,
    "Request {0} contains {1} items",
    new Object[] { requestId, itemCount });
~~~

JUL stores the template and parameters in `LogRecord`; the formatter usually formats them later. However, the expressions `requestId`, `itemCount`, and creating `Object[]` are still evaluated before calling `log(...)`. If constructing a parameter requires expensive computation, that work still happens even when the level is disabled.

Parameterized messages avoid manual concatenation and allow formatter localization/formatting; **they do not automatically make parameter expressions lazy**.

### Approach C — Supplier

~~~java
logger.fine(() ->
    "Request state: " + buildSnapshot());
~~~

The logger checks the effective level first; only when the level is permitted is the supplier called to build the message. This is the direct choice for expensive message building in JUL Java 8.

### Using isLoggable When Needing Compatibility with APIs Lacking Supplier

~~~java
if (logger.isLoggable(Level.FINE)) {
    logger.fine("Request state: " + buildSnapshot());
}
~~~

The guard avoids running `buildSnapshot()` when the logger does not enable FINE. In JUL Java 8, the `Supplier<String>` overload is usually more concise. Guards remain useful when the logging API in use has no equivalent lazy overload.

Do not inspect `logger.getLevel()` directly: the level can be inherited from a parent. `isLoggable()` checks the effective level under current configuration.

## 6. Program 2 — Template and Parameters Formatted by Formatter

The file **ParameterizedLogDemo.java** captures a `LogRecord`, inspects the raw template and parameters, and then uses `Formatter.formatMessage()` to verify the formatted content. This avoids depending on `SimpleFormatter` or timestamps.

~~~java
import java.util.*;
import java.util.logging.*;

public class ParameterizedLogDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        try {
            logger.log(Level.INFO,
                "Processed {0} rows for {1}",
                new Object[] {
                    Integer.valueOf(3), "orders"
                });

            LogRecord record = handler.records.get(0);
            Object[] parameters = record.getParameters();

            java.util.logging.Formatter formatter =
                new java.util.logging.Formatter() {
                    public String format(LogRecord r) {
                        return formatMessage(r);
                    }
                };

            String formatted = formatter.format(record);

            check("Processed {0} rows for {1}".equals(
                record.getMessage()), "raw template");
            check(parameters.length == 2, "parameter count");
            check("Processed 3 rows for orders".equals(
                formatted), "formatted message");

            System.out.println("rawMessage=" + record.getMessage());
            System.out.println("formattedMessage=" + formatted);
            System.out.println("parameterCount=" + parameters.length);
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 ParameterizedLogDemo.java
java ParameterizedLogDemo
~~~

**Verified stdout:**

~~~text
rawMessage=Processed {0} rows for {1}
formattedMessage=Processed 3 rows for orders
parameterCount=2
PASS
~~~

JUL uses `MessageFormat`-style parameter syntax (`{0}`, `{1}`), not the `{}` syntax of some external logging frameworks. Do not mix syntaxes across libraries; read the formatter API of the framework in use.

### A Note on Mutable Parameter Objects

`LogRecord` stores references to parameter objects. The Formatter may run later than the log call, especially with asynchronous handlers. If an object is mutated before the formatter calls `toString()`, the log may reflect the new state instead of the state when the event occurred.

When an exact snapshot is needed, pass immutable values or create a small, safe snapshot before logging the record. If the snapshot is expensive, combine with a Supplier so it is only created when the logger level permits.

## 7. Logger Level and Handler Level Are Two Separate Filtering Layers

A logger may permit FINE while a handler rejects anything below WARNING. Conversely, a handler set to ALL cannot recover a record already dropped by the logger at the effective-level step.

To test accurately, configure both thresholds:

- `logger.setLevel(Level.ALL)` lets the logger pass all levels to handlers.
- `handler.setLevel(Level.WARNING)` retains only records from WARNING upward.
- `logger.setUseParentHandlers(false)` stops records from propagating to the console/global handlers.
- A test Handler must call `isLoggable(record)` inside `publish()` to respect its own level/filter.

`Logger.isLoggable(Level.FINE)` can return true while the handler saves no FINE records. Never use `isLoggable()` as proof that a log was definitely written to disk.

## 8. Program 3 — Handler Drops FINE and INFO Even Though Logger Permits Them

The file **HandlerLevelDemo.java** sets logger to ALL, handler to WARNING, and sends three records. Only WARNING is saved by the handler.

~~~java
import java.util.*;
import java.util.logging.*;

public class HandlerLevelDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);
        handler.setLevel(Level.WARNING);
        logger.addHandler(handler);

        try {
            logger.fine("debug detail");
            logger.info("request accepted");
            logger.warning("retry scheduled");

            check(handler.records.size() == 1,
                "handler threshold");
            check(handler.records.get(0).getLevel()
                == Level.WARNING, "warning retained");
            check(logger.isLoggable(Level.FINE),
                "logger allows FINE");

            System.out.println("loggerAllowsFine="
                + logger.isLoggable(Level.FINE));
            System.out.println("handlerThreshold="
                + handler.getLevel().getName());
            System.out.println("capturedRecords="
                + handler.records.size());
            System.out.println("capturedLevel="
                + handler.records.get(0).getLevel().getName());
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 HandlerLevelDemo.java
java HandlerLevelDemo
~~~

**Verified stdout:**

~~~text
loggerAllowsFine=true
handlerThreshold=WARNING
capturedRecords=1
capturedLevel=WARNING
PASS
~~~

The example also explains why lazy-message tests should check the level condition on the logger when the goal is verifying the supplier does not run. If the logger enables FINE while the handler drops FINE, the supplier can still be called before the handler filters the record.

## 9. Testing Exceptions: Keeping Throwable in LogRecord

When logging errors, use an overload accepting `Throwable`:

~~~java
logger.log(Level.SEVERE, "Could not complete operation", exception);
~~~

Do not merely concatenate `exception.toString()` into a string. The Throwable overload stores the exception in `LogRecord.getThrown()` so formatters can emit the stack trace as configured. Tests should verify the **exact exception object** or at least its type/cause, rather than necessarily comparing the entire stack trace.

A common mistake:

~~~java
// Logs text only; record does not hold a separate Throwable.
logger.severe("Operation failed: " + exception);
~~~

The line above may display `exception.toString()`, yet it does not store the exception in the `thrown` field. When stack traces and causes are needed, use an overload accepting `Throwable`.

## 10. Program 4 — Verifying Level, Message, and Throwable

The file **ThrowableLogDemo.java** verifies the exception is stored in `LogRecord`, independent of how a formatter prints stack traces.

~~~java
import java.util.*;
import java.util.logging.*;

public class ThrowableLogDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        IllegalStateException failure =
            new IllegalStateException("invalid transition");

        try {
            logger.log(Level.SEVERE,
                "Could not complete operation", failure);

            LogRecord record = handler.records.get(0);

            check(record.getLevel() == Level.SEVERE, "level");
            check("Could not complete operation".equals(
                record.getMessage()), "message");
            check(record.getThrown() == failure, "throwable");

            System.out.println("level="
                + record.getLevel().getName());
            System.out.println("message=" + record.getMessage());
            System.out.println("throwableClass="
                + record.getThrown().getClass().getSimpleName());
            System.out.println("sameThrowable="
                + (record.getThrown() == failure));
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 ThrowableLogDemo.java
java ThrowableLogDemo
~~~

**Verified stdout:**

~~~text
level=SEVERE
message=Could not complete operation
throwableClass=IllegalStateException
sameThrowable=true
PASS
~~~

In production, log exceptions at the proper boundary responsible for handling or translating errors, avoiding logging the same exception repeatedly at every layer and producing duplicate logs. Never log passwords, access tokens, session secrets, or personal data in messages/parameters; exception messages from external libraries may also contain sensitive data, so control sinks and redaction policies.

## 11. The True Cost of Message Creation: Which Expressions Run When Logging Is Off?

Consider three expressions:

~~~java
// A. String concatenation: snapshot creation runs immediately.
logger.fine("state=" + buildSnapshot());

// B. Parameterized JUL: argument is still evaluated immediately.
logger.log(Level.FINE, "state={0}",
    new Object[] { buildSnapshot() });

// C. Supplier: body runs only if logger allows FINE.
logger.fine(() -> "state=" + buildSnapshot());
~~~

When FINE is disabled:

| Call style | Does `buildSnapshot()` run? | Notes |
| --- | --- | --- |
| Concatenation A | Yes | Argument expression evaluated before call |
| Parameterized B | Yes | Argument/array created before call; formatting may be deferred |
| Supplier C | No | Logger does not call supplier when effective level blocks FINE |
| Guard `if (isLoggable)` | No | Body does not run when logger disallows |

Two distinct costs must be separated:

1. **Argument creation:** calling functions, constructing objects, allocating arrays, reading snapshots.
2. **Formatting:** calling `toString()`, replacing `{0}`, building the final string, localization.

Parameterized JUL can defer formatting until the Formatter, yet it does not defer evaluating argument expressions. Supplier defers the entire message construction inside the supplier body until the logger permits the level.

### Are Lambdas Completely Free?

That should not be promised. A Supplier may require object creation/capture depending on usage and runtime; the JIT can optimize some call sites. The key API guarantee is that **the supplier body is not called when the level is not logged**. It is not a guarantee of zero allocation or zero CPU across the entire call site.

### Logger Filters and Handlers Can Filter After the Supplier Runs

JUL checks the logger's effective level first, then builds `LogRecord` from the supplier and proceeds through filters/handlers. Hence, if the logger allows FINE while a Logger Filter or Handler level/filter drops the record, the supplier can still have executed. Setting logger levels aligned with operational goals avoids building unnecessary messages.

## 12. Program 5 — Measuring Object Creations and toString Calls

The file **MessageCreationCostDemo.java** uses two counters to distinguish:

- argument objects created before a parameterized log call;
- the object's `toString()` potentially called later when a formatter formats the record;
- supplier creating no objects when the level is disabled;
- when the level is enabled, the supplier creating the object and concatenating inside the supplier.

This is an **execution count test**, not a nanosecond benchmark.

~~~java
import java.util.*;
import java.util.logging.*;
import java.util.concurrent.atomic.AtomicInteger;

public class MessageCreationCostDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class ExpensiveValue {
        final AtomicInteger toStringCalls;

        ExpensiveValue(AtomicInteger calls) {
            toStringCalls = calls;
        }

        public String toString() {
            toStringCalls.incrementAndGet();
            return "snapshot";
        }
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    static ExpensiveValue create(
            AtomicInteger creations,
            AtomicInteger toStringCalls) {
        creations.incrementAndGet();
        return new ExpensiveValue(toStringCalls);
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger creations = new AtomicInteger();
        AtomicInteger toStringCalls = new AtomicInteger();

        try {
            logger.log(Level.FINE, "value={0}",
                new Object[] {
                    create(creations, toStringCalls)
                });

            logger.fine(() -> "value="
                + create(creations, toStringCalls));

            if (logger.isLoggable(Level.FINE)) {
                logger.fine("guarded="
                    + create(creations, toStringCalls));
            }

            int createdWhileDisabled = creations.get();
            int disabledToStrings = toStringCalls.get();

            logger.setLevel(Level.FINE);
            logger.log(Level.FINE, "value={0}",
                new Object[] {
                    create(creations, toStringCalls)
                });

            int toStringsBeforeFormatting =
                toStringCalls.get();

            java.util.logging.Formatter formatter =
                new java.util.logging.Formatter() {
                    public String format(LogRecord record) {
                        return formatMessage(record);
                    }
                };

            String formatted =
                formatter.format(handler.records.get(0));

            logger.fine(() -> "value="
                + create(creations, toStringCalls));

            check(createdWhileDisabled == 1,
                "only eager parameter expression created");
            check(disabledToStrings == 0,
                "no disabled formatting");
            check(toStringsBeforeFormatting == 0,
                "parameter formatting deferred");
            check("value=snapshot".equals(formatted),
                "formatted parameter");
            check(creations.get() == 3,
                "enabled creation count");
            check(toStringCalls.get() == 2,
                "format and supplier");

            System.out.println("createdWhileDisabled="
                + createdWhileDisabled);
            System.out.println("toStringCallsWhileDisabled="
                + disabledToStrings);
            System.out.println("toStringCallsBeforeFormatter="
                + toStringsBeforeFormatting);
            System.out.println("formatted=" + formatted);
            System.out.println("totalCreations="
                + creations.get());
            System.out.println("totalToStringCalls="
                + toStringCalls.get());
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 MessageCreationCostDemo.java
java MessageCreationCostDemo
~~~

**Verified stdout:**

~~~text
createdWhileDisabled=1
toStringCallsWhileDisabled=0
toStringCallsBeforeFormatter=0
formatted=value=snapshot
totalCreations=3
totalToStringCalls=2
PASS
~~~

Reading the results:

1. When FINE is disabled, the parameterized call still creates one `ExpensiveValue`, so `createdWhileDisabled=1`.
2. Supplier and guard create no extra objects during the same phase.
3. `toString()` has not run when the record is captured; the formatter calls it, so `toStringCallsBeforeFormatter=0`.
4. When FINE is enabled, the parameterized message creates a second object.
5. The Formatter calls `toString()` once.
6. The Supplier runs on the next log call, creating a third object and concatenating, causing `toString()` to run a second time.

This explains why parameterized messages help formatting yet are insufficient when **the parameter-building expression itself is already expensive**. When the entire snapshot needs to be lazy, use a Supplier or a guard.

## 13. Testing a Service's Logging Contract

Do not test only a mock logger invoked directly in `main`. A useful unit test should verify the real service emits proper logs across key branches:

- successful operation emits INFO with business ID and quantity;
- FINE debug is created only when the logger enables it;
- errors emit a record at the right level and preserve `Throwable`;
- disabled level does not run expensive debug construction.

Assert stable, meaningful content such as order IDs and quantities; avoid asserting strings containing timestamps, hostnames, thread IDs, or absolute paths unless those belong to the service contract.

When testing a service that uses JUL, you can inject the `Logger` via the constructor so tests control levels and handlers. This avoids global logger configuration and reading real log files in unit tests.

## 14. Program 6 — Testing INFO Logs and Lazy Debug of OrderService

The file **LogContentContractDemo.java** simulates an order completion service. The test checks the template and parameters of INFO, then enables FINE and verifies the debug supplier runs only then.

~~~java
import java.util.*;
import java.util.logging.*;
import java.util.concurrent.atomic.AtomicInteger;

public class LogContentContractDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records =
            new ArrayList<LogRecord>();

        public void publish(LogRecord record) {
            if (isLoggable(record)) records.add(record);
        }
        public void flush() {}
        public void close() {}
    }

    static final class OrderService {
        final Logger logger;
        final AtomicInteger debugBuilds;

        OrderService(Logger logger, AtomicInteger builds) {
            this.logger = logger;
            debugBuilds = builds;
        }

        void complete(String orderId, int items) {
            logger.log(Level.INFO,
                "Order {0} completed with {1} items",
                new Object[] {
                    orderId, Integer.valueOf(items)
                });

            logger.fine(() -> {
                debugBuilds.incrementAndGet();
                return "debug order=" + orderId
                    + ", items=" + items;
            });
        }
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        CaptureHandler handler = new CaptureHandler();

        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger debugBuilds = new AtomicInteger();
        OrderService service =
            new OrderService(logger, debugBuilds);

        try {
            service.complete("O-17", 3);

            check(handler.records.size() == 1, "only INFO");

            LogRecord info = handler.records.get(0);
            check(info.getLevel() == Level.INFO, "INFO level");
            check("Order {0} completed with {1} items".equals(
                info.getMessage()), "template");
            check("O-17".equals(info.getParameters()[0]),
                "order");
            check(Integer.valueOf(3).equals(
                info.getParameters()[1]), "items");
            check(debugBuilds.get() == 0,
                "disabled supplier");

            logger.setLevel(Level.FINE);
            service.complete("O-18", 2);

            check(handler.records.size() == 3,
                "INFO and FINE records");

            LogRecord debug = handler.records.get(2);
            check(debug.getLevel() == Level.FINE, "FINE level");
            check("debug order=O-18, items=2".equals(
                debug.getMessage()), "debug message");
            check(debugBuilds.get() == 1, "built once");

            System.out.println("infoMessage=" + info.getMessage());
            System.out.println("infoOrder="
                + info.getParameters()[0]);
            System.out.println("infoItems="
                + info.getParameters()[1]);
            System.out.println("debugBuildsWhenInfoOnly=0");
            System.out.println("debugMessage="
                + debug.getMessage());
            System.out.println("totalRecords="
                + handler.records.size());
            System.out.println("PASS");
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 LogContentContractDemo.java
java LogContentContractDemo
~~~

**Verified stdout:**

~~~text
infoMessage=Order {0} completed with {1} items
infoOrder=O-17
infoItems=3
debugBuildsWhenInfoOnly=0
debugMessage=debug order=O-18, items=2
totalRecords=3
PASS
~~~

When only INFO is enabled, the service emits one INFO record with accurate parameters and does not build the debug message. When FINE is enabled, the second execution emits another INFO record and one FINE record; the supplier runs exactly once. This tests both content and lazy evaluation within the same business flow.

## 15. Testing Log Content: What Should and Should Not Be Checked?

A practical matrix:

| Target | Assertion to use |
| --- | --- |
| Log level | `record.getLevel()` |
| Unparameterized content | `record.getMessage()` |
| Message template | `record.getMessage()` equals expected template |
| Parameters | `record.getParameters()` by index |
| Formatted string | `Formatter.formatMessage(record)` |
| Exception | `record.getThrown()` or class/cause |
| Correct logger scope | `record.getLoggerName()` |
| Disabled level | Handler receives no record; supplier counter stays 0 |
| Enabled level | Supplier counter increments exact number of times |
| Handler threshold | Handler retains only records at or above threshold |
| No duplicate logs | Count records per event and logger |
| Test resource cleanup | Handler removed/closed in `finally` |

Do not assume assertions for:

- entire `SimpleFormatter` output as a single long string with timestamps;
- fixed thread IDs or record ordering across workers;
- identical stack traces across every JDK;
- every handler having been invoked simply because `Logger.isLoggable()` returned true;
- one test showing counter == 0 proving zero allocation for all logging;
- zero records in a handler meaning code never called the logger (handler/level/filter might have dropped it).

If end-to-end logging config needs testing, add separate tests with real handlers or deployment configurations. `LogRecord` unit tests should focus on the **content contract**.

## 16. Message Creation Cost Is Not the Entire Cost of Logging

Total logging cost can include:

~~~text
expression evaluation and parameter creation
       +
level/filter checking
       +
LogRecord creation
       +
formatting/localization/stack trace
       +
synchronization, queuing, and thread handoff
       +
console/file/network/collector I/O
~~~

`Supplier<String>` mainly reduces the **message creation** portion when the logger level is off. It does not make I/O faster when logging is on, does not change how handlers flush files, does not make stack traces free, and does not automatically cap log volume sent to central collectors.

Reasonable ways to reduce cost:

1. Enable FINE/FINER/FINEST only when diagnostics are needed.
2. Use Suppliers for expensive snapshots/serialization.
3. Use parameterized messages for simple values, avoiding manual concatenation.
4. Do not log entire large objects when only a few fields are needed.
5. Do not serialize the same object multiple times across layers.
6. Avoid logging one line per item in high-volume workloads if counter aggregation or sampling meets needs.
7. Control sinks, retention, and write rates.
8. Never log secrets or sensitive payloads for debugging convenience.

### When to Use a Guard vs. When to Use a Supplier?

| Situation | Choice |
| --- | --- |
| JUL Java 8, expensive debug string construction | `logger.fine(() -> ...)` |
| API lacking Supplier overload | `if (logger.isLoggable(level))` |
| Simple message, cheap parameters | Parameterized `logger.log(level, template, params)` |
| Need to preserve Throwable/stack trace | Overload accepting Throwable |
| Handler filters stricter than logger | Configure logger level properly to avoid building dropped messages |
| Message may contain sensitive data | Redact/whitelist before logging |

A supplier should be pure, short, and free of business side effects. Do not put important state updates, network requests, or database mutations inside a supplier: if the level is off, those actions will not run; if the level is on, they run as part of logging.

## 17. Measuring Performance: Counter Tests Differ from Benchmarks

`AtomicInteger` in the demos answers **whether the supplier was called**. It does not measure wall-clock time, allocation rate, or I/O throughput.

If logging optimization is an impactful decision, benchmarks should model real scenarios:

- Disabled level: direct string concatenation, parameterized log, Supplier, guard.
- Enabled level with a dropping handler or lightweight sink: measures record creation/formatting cost.
- Enabled level with a real sink: additionally measures formatter, locks, queues, and I/O.
- Cheap vs. expensive messages: distinguishes constant cost from snapshot serialization.
- Measure throughput, latency, and allocations where those metrics matter.

Use a benchmarking tool like **JMH** or an appropriate harness instead of a hand-rolled `System.nanoTime()` loop concluding from a single run. A reliable benchmark needs JVM warmup, multiple measurement iterations/forks, avoiding dead-code elimination, consuming results, and measuring with realistic workloads/levels/sinks. JMH is an external library/tool outside the JDK, not a Java 8 API.

**Do not use stdout console as the default sink for message-creation benchmarks.** Console I/O can dwarf string-building cost and distort the question being measured. If you want message cost alone, use a controlled sink; if you want operational cost, benchmark the production sink too.

## 18. Notes on Localization and Formatting

JUL supports `ResourceBundle` to use message keys instead of hardcoding sentences in one language. Formatters can look up translations and apply parameters via `MessageFormat`.

Template example:

~~~java
logger.log(Level.INFO,
    "order.completed",
    new Object[] { orderId, itemCount });
~~~

When the logger/record has a corresponding resource bundle and the formatter handles localization, the message key maps to the appropriate language pattern. In tests, configure a specific bundle/locale if multilingual text is part of the contract; otherwise, test only the template and parameters to avoid depending on the CI runner's locale.

Do not use `String.format()` manually for JUL messages and assume the logger will be lazy. `String.format(...)` creates the string immediately at the call site. If formatting is expensive, put the entire call inside the supplier:

~~~java
logger.fine(() -> String.format(
    "request=%s duration=%dms",
    requestId, durationMillis));
~~~

For simple messages, parameterized JUL is usually better. JUL's `MessageFormat` has its own rules; do not equate it with `String.format`'s `Formatter`.

## 19. Security and Log Content Quality

A technically accurate message can still pose risks if it contains data that should not be recorded. Before logging, consider:

- Passwords, API keys, access tokens, refresh tokens, private keys.
- Session IDs, cookies, authorization headers.
- Personal information or payment data.
- SQL containing sensitive input data.
- Large payloads that can cause log flooding or inflate storage costs.
- Input strings with newlines/control characters that can forge log lines or impair readability.
- Exception messages from external libraries that may contain URLs, paths, or sensitive details.

Log **approved internal identifiers**, statuses, event types, and necessary metrics; redact or omit sensitive fields before sending to handlers. Logging does not replace controlled audit trails, transaction histories, or event stores.

Do not build messages by concatenating arbitrary full objects (`"request=" + request`) if `toString()` can print credentials or payloads. Supplier solves *when* the message is built, **it does not automatically make the content safe**.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `logger.fine("state=" + expensive())` | `expensive()` runs even when FINE is off | Use Supplier or `isLoggable` guard |
| Thinking parameterized log makes arguments lazy | Arguments are still evaluated before call | Put expensive creation in Supplier |
| Thinking `isLoggable` guarantees handler writes | Handler level/filter can still drop | Test Handler and sink separately |
| Setting only logger level in tests | Handler may still filter records | Set both logger and handler levels |
| Not disabling parent handlers | Test logs can leak to console/duplicate | `setUseParentHandlers(false)` |
| Using a shared named logger | Tests affect other tests' configuration | Anonymous/unique logger and cleanup |
| Not removing the handler | Handler keeps retaining test state/references | Remove/close in `finally` |
| Comparing verbatim `SimpleFormatter` output | Tests depend on timestamp/locale/thread | Assert `LogRecord` fields |
| Checking message template as formatted string | Parameters have not been applied yet | Use `Formatter.formatMessage` |
| Logging exceptions via concatenation | Does not store Throwable in record | Use overload accepting Throwable |
| Logging entire objects | `toString()` is expensive or leaks data | Select safe fields, use snapshots |
| Supplier has business side effects | Behavior changes with log level | Supplier only builds messages |
| Thinking Supplier is zero-allocation | Lambda/capture may still have cost | Claim only lazy body; benchmark |
| Guarding with `getLevel()` | Misses level inherited from parent | `isLoggable(level)` |
| Using `{}` in JUL | JUL Formatter does not treat it like SLF4J | Use `{0}`, `{1}` |
| Using `String.format` outside Supplier | Formatting happens before logger check | Put format in Supplier if expensive |
| Single-run benchmark without warmup | Results skewed by JIT/GC | Use JMH/proper harness |
| Benchmarking console and blaming message cost | I/O dominates results | Separate message and sink benchmarks |
| Logging every item at very high volume | Consumes CPU, I/O, storage | Sample/aggregate as needed |
| Logging secrets for quick debugging | Leaks credentials/PII into sinks | Redact/whitelist |

## 21. Essential Test Matrix

| Scenario | Expectation |
| --- | --- |
| Logger INFO, call `fine(Supplier)` | Supplier does not run |
| Logger FINE, call `fine(Supplier)` | Supplier runs once |
| Logger INFO, concatenate before `fine()` | String-building function still runs |
| Logger INFO, parameterized log with factory as argument | Factory still runs |
| Parameterized record captured | Template and parameters remain intact |
| Formatter processes `{0}`/`{1}` | Formatted message is accurate |
| Handler WARNING, logger ALL | Only WARNING and above records saved |
| Logger INFO, handler ALL | FINE does not reach handler |
| Logger ALL, handler ALL | All tested levels can reach handler |
| `log(level,message,throwable)` | `getThrown()` holds exact Throwable |
| Logger Filter rejects record | Handler receives no record |
| Handler Filter rejects record | Handler saves no record |
| Parent handlers disabled | No output outside capture handler |
| Test finishes | Handler removed/closed |
| Mutable parameter object | Verify snapshot/format timing per design |
| Message contains newline from input | Sanitized per policy |
| Message contains token/PII | Sensitive data not emitted |
| Supplier has side effects | Tests ensure side effects are not business logic |
| Parallel logging | Capture handler thread-safe and order not assumed |
| Benchmark FINE off | Compare message creation costs |
| Benchmark FINE on | Measure format/sink separately |
| JDK 8 compatibility | Demos compile with `--release 8` on newer JDKs |

## 22. Practice Exercises with Answers

### Exercise 1 — Concatenation When Level Is Disabled

**Prompt:** Logger is set to INFO. Does `logger.fine("snapshot=" + buildSnapshot())` run `buildSnapshot()`?

**Answer:** Yes. Java evaluates arguments before calling `fine`. Use `logger.fine(() -> "snapshot=" + buildSnapshot())`.

### Exercise 2 — Supplier

**Prompt:** Logger is set to INFO. Does `logger.fine(() -> expensive())` call the supplier?

**Answer:** No, if the logger's effective level does not permit FINE. This is JUL's lazy message contract.

### Exercise 3 — Parameterized Logging

**Prompt:** Does `logger.log(Level.FINE, "state={0}", buildSnapshot())` make calling `buildSnapshot()` lazy?

**Answer:** No. The argument is evaluated before the call. Template formatting may occur later, yet the factory still runs.

### Exercise 4 — Handler Threshold

**Prompt:** Logger enables FINE, Handler is set to WARNING. Does `logger.isLoggable(FINE)` mean the handler will save FINE records?

**Answer:** No. Logger level and Handler level are two separate filtering layers.

### Exercise 5 — Checking Message Template

**Prompt:** A record has message `"Order {0}"`, parameter `"O-17"`. Is `record.getMessage()` equal to `"Order O-17"`?

**Answer:** No. `getMessage()` holds the template; use `Formatter.formatMessage(record)` to check the formatted string.

### Exercise 6 — Exceptions

**Prompt:** To test that a logger retains stack trace/cause, is asserting `record.getMessage()` alone enough?

**Answer:** No. Check `record.getThrown()` and the exception/cause; the message does not hold the Throwable field.

### Exercise 7 — Console Testing

**Prompt:** A unit test asserts an entire `SimpleFormatter` line including timestamp. Why is this flaky?

**Answer:** Timestamp, timezone, thread, source metadata, and formatter config can change. Capture `LogRecord` and assert stable fields.

### Exercise 8 — Supplier and Filter

**Prompt:** Logger level enables FINE, yet Logger Filter rejects FINE. Is the Supplier guaranteed not to run?

**Answer:** Do not assume so. The Supplier builds the message after the effective-level check; detailed filters can drop the record in a later step.

### Exercise 9 — Mutable Objects

**Prompt:** A parameterized log stores a mutable object, and the handler formats late. Which state might `toString()` see?

**Answer:** It may see the state when the formatter runs if the object was mutated. Pass an immutable snapshot when exact event-time state must be recorded.

### Exercise 10 — Benchmarks

**Prompt:** A single `nanoTime()` loop shows Supplier is faster. Is that enough to decide?

**Answer:** No. Warmup, multiple iterations/forks, checking JIT/dead-code elimination, measuring allocations, and realistic sinks are needed; use JMH or an appropriate harness.

### Exercise 11 — Supplier with Side Effects

**Prompt:** Is putting business variable updates inside a debug log Supplier safe?

**Answer:** No. When the level is disabled the supplier does not run, changing business behavior based on log config. Suppliers only build log content.

### Exercise 12 — Inherited Logger Level

**Prompt:** `logger.getLevel()` returns null. Can we conclude the logger logs nothing?

**Answer:** No. Null means inheriting the level from a parent logger. Use `logger.isLoggable(level)` to check the effective level.

### Exercise 13 — Global Handler

**Prompt:** A test attaches a handler to a shared logger and forgets to remove it. What is the risk?

**Answer:** Other tests may receive duplicate records, interleaved order, and retain references to test state. Use isolated loggers and remove/close in `finally`.

### Exercise 14 — Security

**Prompt:** A lazy Supplier builds `"token=" + accessToken`. Is this safe because the supplier might not run?

**Answer:** No. When the level is enabled, the token is still logged. Lazy evaluation is not redaction; never put secrets in messages.

## 23. Self-Assessment Questions

**1.** Which package is JUL in? — `java.util.logging`.

**2.** What does `Logger.isLoggable(level)` check? — Effective level of the logger, including inherited levels.

**3.** Does a Handler have its own level? — Yes.

**4.** Where does `LogRecord` store the message and parameters? — `getMessage()` and `getParameters()`.

**5.** What type does the lazy JUL overload accept? — `Supplier<String>`.

**6.** Which Java version introduced the Supplier overloads? — Java 8.

**7.** Is the Supplier called when the level is rejected by the logger? — No.

**8.** Does Supplier guarantee the handler will definitely write the record? — No; filters/handlers can still drop it.

**9.** Is string concatenation before `logger.fine()` lazy? — No.

**10.** Does parameterized logging make argument expressions lazy? — No.

**11.** Which placeholders do JUL parameterized messages use? — `{0}`, `{1}` per `MessageFormat`.

**12.** What should be used to test formatted messages? — `Formatter.formatMessage(record)`.

**13.** Which field should be used to inspect exceptions? — `LogRecord.getThrown()`.

**14.** Why disable parent handlers in unit tests? — To avoid output propagating to global/console handlers.

**15.** Why must Handlers be removed after tests? — To prevent handler leaks and affecting other tests.

**16.** Does `getLevel()==null` mean logging is disabled? — No, the logger may inherit its level.

**17.** Does Supplier guarantee zero allocation? — No.

**18.** What does a counter test prove? — How many times the supplier/factory runs, not nanosecond performance.

**19.** Which cases should logging benchmarks separate? — Level off, level on, formatting, handler, and sink.

**20.** Should tokens/passwords be logged? — No; redact and whitelist data.

## Official Documentation

- [Java SE 8 — Logger](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Logger.html) — levels, `isLoggable`, `Supplier<String>` overloads since Java 8, parameterized logs, and Throwable.
- [Java SE 26 — Logger](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html) — confirms lazy logging and level-check APIs remain current.
- [Java SE 8 — LogRecord](https://docs.oracle.com/javase/8/docs/api/java/util/logging/LogRecord.html) — message, parameters, thrown, and log event metadata.
- [Java SE 8 — Handler](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Handler.html) — publish, level, filter, flush, and close.
- [Java SE 8 — Formatter](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Formatter.html) — `formatMessage`, localization, and `MessageFormat`.
- [Java SE 8 — Level](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Level.html) — standard levels and ordering.
- [Java SE 8 — Supplier](https://docs.oracle.com/javase/8/docs/api/java/util/function/Supplier.html) — functional interface used for lazy messages.
- [Java SE 26 — Handler](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Handler.html) — current handler API.

**Key takeaway:** test logs using `LogRecord` to verify levels, templates, parameters, and Throwables; use a dedicated Handler, disable parent handlers, set levels explicitly, and clean up handlers after tests. String concatenation and creating parameterized arguments still happen before the logger call. In JUL Java 8, `Supplier<String>` defers **message construction** when the effective logger level is disabled; it does not guarantee zero allocation or that handlers will write the record. Verify cost with counters to prove lazy behavior, and use benchmarks with warmup/forks plus realistic sinks when measuring performance. Log content must be safe, containing no secrets or sensitive data.