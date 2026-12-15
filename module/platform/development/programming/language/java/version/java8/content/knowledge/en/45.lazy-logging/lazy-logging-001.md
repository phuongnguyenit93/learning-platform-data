# Logger with Supplier<String> — Lazy Logging in Java

## 1. Goal and Problem to Solve

Logging helps observe applications, identify errors, analyze performance, and trace operational events. However, a log message can incur work **even when that log level is disabled**, if the developer builds the string before calling the logger:

```java
logger.fine("Order details: " + expensiveDescription(order));
```

*This is an illustrative snippet; `logger`, `order`, and `expensiveDescription` are not defined.*

In this expression, Java must perform string concatenation and call `expensiveDescription(order)` **before** entering `logger.fine(...)`. If the production environment only enables `INFO` and above, the `FINE` message will not be emitted, yet the computation cost above has already occurred.

Since **Java 8**, `java.util.logging.Logger` has overloads accepting `Supplier<String>`. They defer **String creation** until the logger decides the message **is allowed to be logged according to the effective level**:

```java
logger.fine(() -> "Order details: "
        + expensiveDescription(order));
```

*Illustrative snippet, not a standalone program.*

If `FINE` is disabled on the Logger, the lambda body is not invoked. If `FINE` is enabled, the Logger asks the supplier to produce the message and then forwards the record to Handlers/Filters according to the JUL (*java.util.logging*) mechanism.

This lesson belongs to the **“Lazy Logging”** group and focuses on **“Logger with Supplier<String>”**. You will learn:

1. Why passing a pre-built `String` and passing a `Supplier<String>` result in different costs.
2. The overloads `log(Level,Supplier<String>)`; `fine`, `finer`, `finest`, `info`, `warning`, `severe`, `config`.
3. How to check `isLoggable(Level)` and understand the effective level and inheritance from a parent logger.
4. The difference between **Logger level**, **Logger Filter**, **Handler level**, and **Handler Filter**.
5. Why a supplier can still be evaluated even though a Handler does not output the record.
6. How to log exceptions using `log(Level,Throwable,Supplier<String>)` while keeping the `Throwable` in the `LogRecord`.
7. How to attach source class/method using `logp(Level,String,String,Supplier<String>)`.
8. When to use logging with `{0}` placeholders and when to use a supplier.
9. Errors caused by putting side effects, accessing mutable state, or including sensitive information inside a supplier.
10. Testing logging with a `Handler` that collects records, without depending on console logs, timestamps, or locale.
11. Configuring JUL properly across both Logger/Handler layers; distinguishing JUL from SLF4J or `System.Logger`.
12. Principles for measuring performance, reducing log noise, avoiding PII/secret leaks, and not using a logger as a transaction/audit ledger.

All runnable illustrative code uses **Java 17+**; the `Supplier<String>` API in `java.util.logging.Logger` has existed since **Java 8** and remains current in newer JDKs. Examples can be run with JDK 17, 21, 24, or 26.

## 2. Understanding `Supplier<String>` Correctly

`Supplier<T>` is in `java.util.function` and has a single abstract method `T get()`. With `Supplier<String>`, `get()` returns the **log message string**.

```java
Supplier<String> message = () -> "Status: OK";
String value = message.get();
```

*Snippet requires importing `java.util.function.Supplier`.*

The lambda `() -> ...` does not execute automatically when created; only when a caller invokes `get()` is the expression inside the lambda evaluated. Logger leverages this characteristic to avoid useless message construction when the log level is disabled.

It can also be written with a method reference:

```java
logger.fine(service::buildDiagnosticMessage);
```

*Illustrative snippet, assuming the method takes no parameters and returns `String`. Do not call `service.buildDiagnosticMessage()` outside `::`.*

### 2.1. What Is Deferred and What Is Not Deferred

| Expression | When is the message evaluated? | When `FINE` is disabled |
| --- | --- | --- |
| `logger.fine("x=" + calculate())` | Before calling `fine` | `calculate()` **still runs** |
| `logger.fine(String.format("%s", calculate()))` | Before calling `fine` | `calculate()` **still runs** |
| `logger.fine(() -> "x=" + calculate())` | Inside `Supplier.get()` | `calculate()` **does not run** due to the logger-level check |
| `logger.log(Level.FINE, () -> calculate())` | Inside the supplier | `calculate()` **does not run** when FINE is disabled |
| `String value = calculate(); logger.fine(() -> value)` | `calculate()` already ran beforehand | **Does not** save the upfront computation cost |
| `logger.fine(() -> cachedValue)` | Returns an already available value | Little savings if the message is already ready |

**Important point:** Java still has to **create/capture the lambda object** or reference at the API call site, although the JIT may optimize it. Supplier does **not** guarantee “zero allocation/zero overhead”; it primarily avoids **the work of constructing message content** when the Logger does not accept the log level.

Once logging is actually needed, the string-building function still runs. Supplier does not replace sound logging design, batching, log level configuration, or performance measurement.

## 3. Current Overloads of JUL Logger

`java.util.logging.Logger` has several methods accepting a supplier since Java 8:

| Method | Level / meaning |
| --- | --- |
| `logger.log(Level.FINE, supplier)` | Sets an arbitrary level from `Level` |
| `logger.finest(supplier)` | Most detailed diagnostics |
| `logger.finer(supplier)` | Detailed diagnostics |
| `logger.fine(supplier)` | Diagnostics |
| `logger.config(supplier)` | Configuration information |
| `logger.info(supplier)` | Normal events |
| `logger.warning(supplier)` | Warnings |
| `logger.severe(supplier)` | Severe errors |
| `logger.log(level, throwable, supplier)` | Attaches a throwable to the record |
| `logger.logp(level, className, methodName, supplier)` | Explicitly specifies source class/method |
| `logger.logp(level, className, methodName, throwable, supplier)` | Includes source and throwable |

The overloads above are **not the same** as the overloads taking `String`. Do not write `logger.log(Level.FINE, supplier.get())` if you want lazy behavior: you just called `get()` eagerly.

Some `logrb` methods taking a `String` bundle name have been marked deprecated in current JDKs; **do not use those legacy overloads** in new code. When localization is needed, prefer the still-supported `ResourceBundle` API or a well-designed i18n layer.

### 3.1. Common Calling Patterns

```java
private static final Logger LOGGER =
        Logger.getLogger(OrderService.class.getName());

LOGGER.fine(() -> "count=" + currentCount);
LOGGER.log(Level.FINER, () -> buildTraceText());
LOGGER.warning(() -> "Validation failed for request=" + safeId);
LOGGER.log(Level.WARNING, exception,
        () -> "Saving request failed, requestId=" + safeId);
```

*Snippet inside a hypothetical class/service with corresponding values and methods, requiring `java.util.logging.*` imports. Not a standalone runnable program.*

**Production convention:** typically create a logger named after the class/subsystem and store it in `private static final`. In the demo programs, we use `Logger.getAnonymousLogger()` to prevent demos with the same name from being affected by global configuration and creating uncontrolled console-writing Handlers.

## 4. Demo: When FINE Is Disabled, the Supplier Does Not Run

We create an isolated `Logger`, disable parent handlers, enable `INFO`, and attach a Handler to collect messages. The counter is used only in **tests** to measure how many times the supplier is called; do not put side effects inside production suppliers.

Save `LazyLoggerBasicsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LazyLoggerBasicsDemo {
    static class CollectingHandler extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                messages.add(record.getLevel().getName()
                        + ":" + record.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        CollectingHandler handler = new CollectingHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger calls = new AtomicInteger();

        logger.fine(() -> "debug#" +
                calls.incrementAndGet());
        System.out.println("afterFine = " + calls.get());

        logger.info(() -> "info#" +
                calls.incrementAndGet());

        System.out.println("afterInfo = " + calls.get());
        System.out.println("messages = " + handler.messages);

        logger.removeHandler(handler);
        handler.close();
    }
}
```

Run:

```bash
javac LazyLoggerBasicsDemo.java
java LazyLoggerBasicsDemo
```

Stdout:

```text
afterFine = 0
afterInfo = 1
messages = [INFO:info#1]
```

`FINE` (500) is lower than `INFO` (800), so `fine` does not invoke the supplier. For `info`, the supplier is invoked to create `"info#1"` and the Handler receives the record.

**This is not proof that the Logger consumed zero CPU**: level checking, creating/capturing the lambda, and calling the method still have a small cost; what is skipped is **computing the content** inside the supplier.

## 5. How Does Logger Level Work?

In JUL, the standard levels have the following priority levels (numeric values):

| Level | Numeric value | Example meaning |
| --- | ---: | --- |
| `OFF` | `Integer.MAX_VALUE` | Turn off logging |
| `SEVERE` | 1000 | Severe error |
| `WARNING` | 900 | Warning |
| `INFO` | 800 | Normal information |
| `CONFIG` | 700 | Configuration information |
| `FINE` | 500 | Diagnostics |
| `FINER` | 400 | Detailed diagnostics |
| `FINEST` | 300 | Very detailed diagnostics |
| `ALL` | `Integer.MIN_VALUE` | Allow all normal levels |

For example, a Logger with an effective level of `WARNING` only accepts `WARNING` and `SEVERE` among the standard levels. `Logger.isLoggable(level)` checks the **effective level of the Logger itself**.

Save `SupplierLevelsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SupplierLevelsDemo {
    static class Capture extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                messages.add(r.getLevel().getName()
                        + ":" + r.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);
        AtomicInteger evaluated = new AtomicInteger();

        logger.finest(() -> "finest#" +
                evaluated.incrementAndGet());
        logger.finer(() -> "finer#" +
                evaluated.incrementAndGet());
        logger.fine(() -> "fine#" +
                evaluated.incrementAndGet());
        logger.config(() -> "config#" +
                evaluated.incrementAndGet());
        logger.info(() -> "info#" +
                evaluated.incrementAndGet());
        logger.warning(() -> "warning#" +
                evaluated.incrementAndGet());
        logger.severe(() -> "severe#" +
                evaluated.incrementAndGet());

        System.out.println("evaluated = " +
                evaluated.get());
        System.out.println("messages = " + capture.messages);
        System.out.println("fineEnabled = " +
                logger.isLoggable(Level.FINE));
        System.out.println("warningEnabled = " +
                logger.isLoggable(Level.WARNING));

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac SupplierLevelsDemo.java
java SupplierLevelsDemo
```

```text
evaluated = 2
messages = [WARNING:warning#1, SEVERE:severe#2]
fineEnabled = false
warningEnabled = true
```

**Do not equate numeric levels with error counts:** they are hierarchical values for filtering. You can define a custom `Level`, but avoid mixing arbitrary new levels if operations already rely on the standard JUL level set.

### 5.1. Effective Level and Parent Logger

`logger.getLevel()` can return `null`, meaning the Logger inherits its level from an ancestor with a configured level. `getLevel()==null` **does not mean logging is disabled**.

Save `InheritedLoggerLevelDemo.java`:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

public class InheritedLoggerLevelDemo {
    public static void main(String[] args) {
        Logger parent = Logger.getAnonymousLogger();
        Logger child = Logger.getAnonymousLogger();
        parent.setUseParentHandlers(false);
        child.setUseParentHandlers(false);

        child.setParent(parent);
        parent.setLevel(Level.WARNING);
        child.setLevel(null);

        System.out.println("childDirectLevel = " +
                child.getLevel());
        System.out.println("fineBefore = " +
                child.isLoggable(Level.FINE));
        System.out.println("warningBefore = " +
                child.isLoggable(Level.WARNING));

        parent.setLevel(Level.FINE);

        System.out.println("fineAfter = " +
                child.isLoggable(Level.FINE));
    }
}
```

```bash
javac InheritedLoggerLevelDemo.java
java InheritedLoggerLevelDemo
```

```text
childDirectLevel = null
fineBefore = false
warningBefore = true
fineAfter = true
```

In real applications, loggers are usually organized by package/class name and inherit configuration from parent loggers. `setLevel(null)` restores the inheritance mechanism; it is not considered a “missing configuration error”.

## 6. Two Filtering Layers: Logger Accepts, Handler May Still Reject

`Supplier<String>` avoids building strings when the **logger-level check** fails. However, after the Logger permits it, the record can still be rejected by:

- **Logger Filter** rejecting it.
- **Handler level** rejecting it.
- **Handler Filter** rejecting it.
- Another mechanism in the Handler or formatter/output destination preventing writing.

**Do not claim:** “If a message does not appear in a file/console, the supplier definitely did not run”. Only when the **Logger level is disabled** is there a guarantee from the lazy overload that the message does not need to be constructed.

For example, the Logger allows `INFO` while the Handler only outputs `WARNING`:

Save `TwoStageLoggingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class TwoStageLoggingDemo {
    static class Capture extends Handler {
        final List<String> delivered = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                delivered.add(record.getLevel().getName()
                        + ":" + record.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture handler = new Capture();
        handler.setLevel(Level.WARNING);
        logger.addHandler(handler);

        AtomicInteger constructed = new AtomicInteger();

        logger.info(() -> "discarded#" +
                constructed.incrementAndGet());
        logger.warning(() -> "important#" +
                constructed.incrementAndGet());

        System.out.println("constructed = " +
                constructed.get());
        System.out.println("delivered = " +
                handler.delivered);

        logger.removeHandler(handler);
        handler.close();
    }
}
```

```bash
javac TwoStageLoggingDemo.java
java TwoStageLoggingDemo
```

```text
constructed = 2
delivered = [WARNING:important#2]
```

**Explanation:** `INFO` passed the logger check so the supplier built `"discarded#1"`; afterward the WARNING-level Handler did not output it. `WARNING` passed both the logger check and the Handler, so `"important#2"` was emitted.

**Optimization consequence:** If you spend tens of milliseconds building an `INFO` message while the Handler usually only accepts `WARNING`, consider reconfiguring the **Logger level** rather than expecting Handler rejection to save message-building cost.

### 6.1. Logger Filter Can Also Inspect After the Supplier Is Invoked

Because the Logger needs the record to apply the filter on `LogRecord`, **do not rely on a Logger Filter to guarantee skipping supplier evaluation**. When a filter relies on message content, the message itself may have to be created before the filter decides. Security/sensitive-data designs must not rely on “the Filter will block it so it is safe”.

Save `LoggerFilterDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggerFilterDemo {
    static class Capture extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                messages.add(r.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        logger.setFilter(record ->
                record.getMessage().startsWith("KEEP"));

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        AtomicInteger calls = new AtomicInteger();
        logger.info(() -> "DROP " +
                calls.incrementAndGet());
        logger.info(() -> "KEEP " +
                calls.incrementAndGet());

        System.out.println("supplierCalls = " +
                calls.get());
        System.out.println("delivered = " + capture.messages);

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac LoggerFilterDemo.java
java LoggerFilterDemo
```

```text
supplierCalls = 2
delivered = [KEEP 2]
```

This is an example of a record filter, not a recommendation to use `getMessage().startsWith(...)` for all logging systems. If you want to reject messages for security reasons, it is best **not to create or send sensitive messages in the first place**.

## 7. Eager String Construction Differs Completely from Passing a Supplier

Save `EagerVsLazyDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

public class EagerVsLazyDemo {
    private static final AtomicInteger calculations =
            new AtomicInteger();

    private static String describe() {
        return "detail#" + calculations.incrementAndGet();
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        logger.fine("eager " + describe());
        System.out.println("afterEager = " +
                calculations.get());

        logger.fine(() -> "lazy " + describe());
        System.out.println("afterLazyDisabled = " +
                calculations.get());

        logger.warning(() -> "enabled " + describe());
        System.out.println("afterLazyEnabled = " +
                calculations.get());
    }
}
```

```bash
javac EagerVsLazyDemo.java
java EagerVsLazyDemo
```

```text
afterEager = 1
afterLazyDisabled = 1
afterLazyEnabled = 2
```

On the first line, `describe()` runs before the logging method receives the `String`, so even though `FINE` is disabled, the counter still increments. The second line has a lambda that defers evaluation. The third line meets `WARNING`, so the supplier is invoked.

**Watch out when copying the pattern into real code:**

```java
String costly = buildExpensiveString();
logger.fine(() -> costly); // NOT lazy for the build part
```

To defer it, the entire expensive operation must **be inside the lambda**:

```java
logger.fine(() -> buildExpensiveString());
```

*Two illustrative snippets; `buildExpensiveString` is not defined.*

## 8. `{0}` Parameters and Supplier Are Two Different Techniques

JUL supports logging message templates with `Object` parameters:

```java
logger.log(Level.INFO,
        "order {0} amount {1}",
        new Object[]{orderId, amount});
```

*Illustrative snippet, assuming the values are already declared.*

In the JUL workflow, `LogRecord.getMessage()` can hold the **raw template**, while `LogRecord.getParameters()` holds the arguments. `Formatter.formatMessage` typically performs formatting according to **`java.text.MessageFormat`**, where placeholders are `{0}`, `{1}`, not `%s` (from `String.format`) or `{}` (from some other frameworks).

**Performance point:** arguments to a Java call are still evaluated **before** passing into the method. For example:

```java
logger.log(Level.FINE, "details {0}",
        expensiveObjectToCompute());
```

*Illustrative snippet, not standalone.*

`expensiveObjectToCompute()` still runs even if the logger does not accept FINE. However, if you already have the `orderId` and `amount` objects, the template-and-params overload may be appropriate; the formatter can defer formatting and localization per log destination. **Do not** claim that Supplier is always faster than parameterization; choose based on argument creation cost and the presentation/structured-logging capabilities of the pipeline.

Save `MessageParametersDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class MessageParametersDemo {
    static class Capture extends Handler {
        final List<LogRecord> records = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                records.add(r);
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture handler = new Capture();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.log(Level.INFO,
                "order {0} amount {1}",
                new Object[]{42, "19.75"});
        logger.info(() -> "ready=42");

        LogRecord first = handler.records.get(0);
        Formatter formatter = new Formatter() {
            @Override
            public String format(LogRecord record) {
                return formatMessage(record);
            }
        };

        System.out.println("raw = " + first.getMessage());
        System.out.println("formatted = " +
                formatter.format(first));
        System.out.println("params = " +
                first.getParameters().length);
        System.out.println("supplierMessage = " +
                handler.records.get(1).getMessage());

        logger.removeHandler(handler);
        handler.close();
    }
}
```

```bash
javac MessageParametersDemo.java
java MessageParametersDemo
```

```text
raw = order {0} amount {1}
formatted = order 42 amount 19.75
params = 2
supplierMessage = ready=42
```

**Distinction:**

- `log(Level,String,Object[])` keeps the template and params in the record; the formatter takes responsibility for rendering.
- `log(Level,Supplier<String>)` creates **a single String** when the Logger permits, without automatically turning the string into structured fields.
- If the application needs structured logs with separately queryable fields, design an appropriate Handler/formatter or logging framework; do not use concatenation as a schema system.

## 9. Logging Exceptions Properly While Keeping Messages Lazy

Simply calling:

```java
logger.warning(() -> "failed: " + ex);
```

*Illustrative snippet, assuming `ex` is an existing exception.*

will include the text of `ex.toString()` in the message, but **does not attach the `Throwable` to the `LogRecord`**. Formatters/handlers have difficulty accessing the intact stack trace/causes structurally.

JUL provides the overload:

```java
logger.log(Level.WARNING, ex,
        () -> "Saving request failed: requestId=" + safeId);
```

*Illustrative snippet, assuming `ex` and `safeId` are declared.*

The second parameter is `Throwable`, and the third is `Supplier<String>`. **Do not swap the order** to `log(level,supplier,ex)`; that is not the overload above.

Save `ThrowableSupplierDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class ThrowableSupplierDemo {
    static class Capture extends Handler {
        final List<LogRecord> records = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                records.add(r);
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        Capture handler = new Capture();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        IllegalArgumentException exception =
                new IllegalArgumentException("invalid input");
        AtomicInteger builds = new AtomicInteger();

        logger.log(Level.FINE, exception,
                () -> "not-created#" +
                        builds.incrementAndGet());
        logger.log(Level.WARNING, exception,
                () -> "request=42 builds=" +
                        builds.incrementAndGet());

        LogRecord record = handler.records.get(0);
        System.out.println("message = " +
                record.getMessage());
        System.out.println("throwableClass = " +
                record.getThrown().getClass().getSimpleName());
        System.out.println("sameThrowable = " +
                (record.getThrown() == exception));
        System.out.println("builds = " + builds.get());

        logger.removeHandler(handler);
        handler.close();
    }
}
```

```bash
javac ThrowableSupplierDemo.java
java ThrowableSupplierDemo
```

```text
message = request=42 builds=1
throwableClass = IllegalArgumentException
sameThrowable = true
builds = 1
```

**Security boundary:** Exceptions may contain sensitive information in their message/cause/stack context. Attaching a throwable properly does not exempt it from the log system's redaction, access control, or data retention rules.

## 10. Specifying Source Class/Method Explicitly with `logp`

Sometimes a program has a logging wrapper layer or needs to state a specific source. `Logger.logp` accepts source class and source method:

```java
logger.logp(Level.FINE,
        "OrderService", "save",
        () -> "validated=true");
```

*Illustrative snippet; requires `java.util.logging.Level`.*

Save `LogpSupplierDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LogpSupplierDemo {
    static class Capture extends Handler {
        final List<LogRecord> records = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                records.add(r);
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.FINE);

        Capture handler = new Capture();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.logp(Level.FINE,
                "OrderService", "save",
                () -> "validated=true");

        LogRecord record = handler.records.get(0);
        System.out.println("source = " +
                record.getSourceClassName() + "."
                + record.getSourceMethodName());
        System.out.println("level = " +
                record.getLevel().getName());
        System.out.println("message = " +
                record.getMessage());

        logger.removeHandler(handler);
        handler.close();
    }
}
```

```bash
javac LogpSupplierDemo.java
java LogpSupplierDemo
```

```text
source = OrderService.save
level = FINE
message = validated=true
```

`logp` is not required for every call; JUL can also infer the caller in some overloads, though source information depends on the stack/how wrappers behave. If stating the source explicitly matters for a framework wrapper, `logp` avoids relying on caller inference. Programmer-supplied source strings are not security-authenticated proof of origin.

## 11. Do Not Put Side Effects Inside a Supplier

When `FINE` logging is disabled, the lambda **does not run**. That means any side effect inside the lambda also disappears: updating business counters, writing to a database, sending messages, mutating state, or performing validation checks must not be placed inside a Supplier just for convenience.

**Wrong:**

```java
logger.fine(() -> {
    processedOrders++;
    return "processedOrders=" + processedOrders;
});
```

*Illustrative anti-pattern, not a standalone program.*

When `FINE` is disabled, `processedOrders++` does not run. When the log level changes at runtime, the processed count changes according to the log configuration — completely wrong in terms of business logic.

**Correct:** do business work **outside** the lambda; the supplier only produces observational text:

```java
processedOrders++;
int snapshot = processedOrders;
logger.fine(() -> "processedOrders=" + snapshot);
```

*Illustrative snippet in an appropriate synchronized context; `processedOrders` is not defined. If multiple threads update the counter concurrently, an appropriate thread-safe structure must be used.*

**Do not use whether a log is emitted as program control flow.** Logging is observation, not a transaction or state-synchronization mechanism.

### 11.1. What If the Supplier Throws an Exception?

The message-building function is real Java code. If it throws a `RuntimeException`, the logging call may throw that exception back up to the caller. Therefore, do not put complex serialization, error-prone I/O operations, or unguarded logic inside these lambdas on hot paths.

Save `SupplierExceptionDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

public class SupplierExceptionDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        AtomicInteger attempts = new AtomicInteger();

        logger.fine(() -> {
            attempts.incrementAndGet();
            throw new IllegalStateException("disabled");
        });

        boolean thrownWhenEnabled = false;
        try {
            logger.warning(() -> {
                attempts.incrementAndGet();
                throw new IllegalStateException("enabled");
            });
        } catch (IllegalStateException e) {
            thrownWhenEnabled = true;
        }

        System.out.println("disabledSkipped = " +
                (attempts.get() == 1));
        System.out.println("enabledThrows = " +
                thrownWhenEnabled);
        System.out.println("attempts = " +
                attempts.get());
    }
}
```

```bash
javac SupplierExceptionDemo.java
java SupplierExceptionDemo
```

```text
disabledSkipped = true
enabledThrows = true
attempts = 1
```

The counter in the example is instrumentation to verify lazy behavior. In real code, a message supplier should be simple, **side-effect-free**, and unlikely to throw exceptions.

If an error occurs in a formatter/handler, the ErrorManager/Handler mechanism has its own contract; do not confuse it with an exception occurring directly inside the Supplier.

## 12. Capturing State: Snapshot or Changing Value?

A lambda can reference a mutable object. When message creation depends on state that can change, log readers may find it confusing:

```java
logger.info(() -> "state=" + sharedState.get());
```

*Illustrative snippet; `sharedState` must be declared and thread-safe.*

The supplier reads state **when invoked**, not as a “snapshot at the moment the developer wrote the lambda”. In JUL, the Logger usually invokes the supplier when the log level permits; you should not rely on exact timing among multiple threads mutating state.

When you need to tie a log to an already-made decision, create a stable snapshot:

```java
String stateAtDecision = sharedState.get();
logger.info(() -> "state=" + stateAtDecision);
```

*Illustrative snippet; the local variable must be effectively final.*

Save `SupplierSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SupplierSnapshotDemo {
    static class Capture extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                messages.add(r.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        AtomicReference<String> shared =
                new AtomicReference<>("v1");
        String snapshot = shared.get();
        shared.set("v2");

        logger.info(() -> "snapshot=" + snapshot);
        logger.info(() -> "current=" + shared.get());

        System.out.println("messages = " + capture.messages);

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac SupplierSnapshotDemo.java
java SupplierSnapshotDemo
```

```text
messages = [snapshot=v1, current=v2]
```

**Proper understanding:** the snapshot was created **before** `logger.info`, so if snapshot creation is very expensive it will incur cost even when logging is disabled. That is a deliberate trade-off when business logic needs snapshot data. If the snapshot is only for debugging, consider creating it **inside** the supplier from a thread-safe source, accepting the value observed at the time the log is built.

### 12.1. Effectively-final and Mutable Containers

Local variables captured by a lambda must be `final` or **effectively final**. However, the object that a local variable references can still be mutable; a variable being effectively final does not make the object immutable.

A `StringBuilder` or `HashMap` shared across threads is not safe just because it appears inside a lambda. Do not log by iterating over a collection being modified without synchronization from another thread; it is better to create a safe snapshot or log controlled, processed fields.

## 13. Logging Can Be Configured at Runtime

`Logger.setLevel` can change at runtime. Therefore, do not build messages by assuming “FINE is always off” or caching the result of `isLoggable` indefinitely.

`logger.isLoggable(Level.FINE)` checks the state **at the time of the call**:

```java
if (logger.isLoggable(Level.FINE)) {
    String trace = buildVeryExpensiveTrace();
    logger.fine(trace);
}
```

*Illustrative snippet.*

This pattern makes sense when building the trace requires **multiple steps outside a single lambda** or you need to avoid creating intermediate objects. However, there is a window between `isLoggable` and `fine`: configuration can change. This is a **best-effort** optimization check, not an atomic transaction with configuration changes.

For a single simple message, usually prefer:

```java
logger.fine(() -> buildVeryExpensiveTrace());
```

*Illustrative snippet.*

Do not call `isLoggable` and still build the string **outside** the condition, or believe that the check guarantees a Handler will output the record.

Save `DynamicLevelDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class DynamicLevelDemo {
    static class Capture extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                messages.add(r.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        AtomicInteger calls = new AtomicInteger();

        logger.fine(() -> "trace#" +
                calls.incrementAndGet());

        logger.setLevel(Level.FINE);

        logger.fine(() -> "trace#" +
                calls.incrementAndGet());

        logger.setLevel(Level.WARNING);

        logger.fine(() -> "trace#" +
                calls.incrementAndGet());

        System.out.println("builds = " + calls.get());
        System.out.println("messages = " + capture.messages);
        System.out.println("currentFineEnabled = " +
                logger.isLoggable(Level.FINE));

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac DynamicLevelDemo.java
java DynamicLevelDemo
```

```text
builds = 1
messages = [trace#1]
currentFineEnabled = false
```

This is a sequential configuration change to produce deterministic output. If multiple threads change the level concurrently, do not rely on exact log counts for application correctness.

## 14. Handlers Are Responsible for Output/Formatting and May Have Their Own Costs

The JUL pipeline can be simplified as:

```text
logger.fine(() -> buildMessage())
       |
       v
Logger effective-level check
       | false --> return, do not invoke supplier
       v true
Supplier.get()  (build String)
       |
       v
LogRecord (+ Logger Filter)
       |
       +--> Handler A level/filter --> Formatter --> console
       |
       +--> Handler B level/filter --> Formatter --> file
       |
       +--> Handler C level/filter --> Formatter --> collector
```

*This is a conceptual diagram: detailed ordering may depend on the API implementation, and a handler may use asynchronous processing.*

`Formatter` can perform string formatting, localization, and parameter processing at **the time the record is emitted**. `Supplier` **only** defers creating **the message String based on the Logger-level check**; it does not automatically:

- Defer creating a `Throwable` that was already constructed beforehand.
- Guarantee the Handler will not have to format the message.
- Guarantee the record is successfully written to disk.
- Guarantee the output preserves all data such as JSON structured fields.
- Guarantee exactly-once delivery.
- Replace queue/backpressure control of an asynchronous handler.

When creating a custom Handler, you must care about thread-safety. The Handler Javadoc states that a handler may be invoked concurrently from multiple threads, so a production handler must not use an unsynchronized `ArrayList` like the single-threaded demos above. In the demos, `ArrayList` only has one thread; it is not a production pattern.

### 14.1. Thread-Safe Custom Handler to Observe LogRecord

Save `SafeCaptureHandlerDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SafeCaptureHandlerDemo {
    static class Capture extends Handler {
        final List<String> entries =
                new CopyOnWriteArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                entries.add(record.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        logger.info(() -> "first");
        logger.warning(() -> "second");

        System.out.println("count = " +
                capture.entries.size());
        System.out.println("messages = " + capture.entries);

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac SafeCaptureHandlerDemo.java
java SafeCaptureHandlerDemo
```

```text
count = 2
messages = [first, second]
```

**Limitation:** `CopyOnWriteArrayList` is convenient for demos/low-write scenarios and provides a thread-safe collection, but it is not necessarily suitable for a logger receiving **millions of events per second**. A production logging pipeline requires analyzing throughput, retention, backpressure, overflow policy, and per-handler costs.

## 15. Configuring Console and Logger in an Application

If you want to see `FINE` on the JUL console, **both the logger and `ConsoleHandler`** must accept FINE. Calling `logger.setLevel(Level.FINE)` alone may not be enough if the console handler is at INFO.

An example configuration in `logging.properties`:

```properties
handlers=java.util.logging.ConsoleHandler
.level=INFO
com.example.orders.level=FINE
java.util.logging.ConsoleHandler.level=FINE
java.util.logging.ConsoleHandler.formatter=java.util.logging.SimpleFormatter
```

This is a **configuration sample**, not runnable Java code. `com.example.orders` is an example logger/package name and must be replaced with the real namespace. Check the application's root/parent handler configuration to avoid duplicate log output.

Running a Java application with configuration:

```bash
java -Djava.util.logging.config.file=logging.properties com.example.Main
```

*Illustrative command assuming the config file and `com.example.Main` class exist on the classpath. That file is not present in the standalone example.*

If the application runs on a server/container/framework with its own logging management, JUL configuration may be bridged or forwarded to another backend. Determine which logging system is actually in use and avoid attaching multiple Handlers simultaneously that lead to duplicated logs.

### 15.1. Do Not Misunderstand `Logger.getLogger` and `Logger.getAnonymousLogger`

- `Logger.getLogger("com.example.orders.OrderService")` retrieves a named logger, convenient for hierarchy and production configuration.
- `Logger.getAnonymousLogger()` creates an anonymous logger, suitable for standalone demos/tests when you do not want name collisions.
- `logger.setUseParentHandlers(false)` in the examples ensures **no extra output from the root logger**.
- `logger.addHandler(handler)` attaches an output destination; lifecycle management is required when it is a real handler with I/O.
- `logger.setFilter(...)` is only one filtering layer, and does not by itself guarantee security or skipping supplier evaluation.

Avoid using the deprecated `Logger.global` field in modern JDKs. In new code, create a named logger per class or use the API appropriate for your framework.

## 16. Security: Log the Minimum Necessary Data

Supplier reduces cost when logging is disabled; it is **not a mechanism for protecting sensitive information**.

A lambda like:

```java
logger.fine(() -> "Authorization: " + bearerToken);
```

*Illustrative anti-pattern; never log real tokens.*

when FINE is enabled in production can output the token. Logger Filters or Handlers do not guarantee that sensitive data was not created/placed into the `LogRecord`. Do not log passwords, API keys, access tokens, session cookies, card numbers, personal secrets, unauthorized full request/response bodies, or PII without a policy.

**Do:**

- Log approved non-sensitive identifiers, result codes, event types, and processing durations.
- Use consistent redaction/masking and review log schemas.
- Enforce log read permissions, retention limits, and encryption at rest/in transit per infrastructure policy.
- Do not use free-form log messages as a mandatory audit store where data loss is unacceptable.

Save `SafeLoggingMessageDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SafeLoggingMessageDemo {
    static class Capture extends Handler {
        final List<String> entries = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                entries.add(record.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        String rawEmail = "alice@example.com";
        String safeRequestId = "req-42";

        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        logger.warning(() ->
                "request=" + safeRequestId + " validation_failed");

        System.out.println("count = " +
                capture.entries.size());
        System.out.println("messages = " + capture.entries);
        System.out.println("containsSensitive = " +
                capture.entries.stream()
                        .anyMatch(m -> m.contains(rawEmail)));

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac SafeLoggingMessageDemo.java
java SafeLoggingMessageDemo
```

```text
count = 1
messages = [request=req-42 validation_failed]
containsSensitive = false
```

This only **demonstrates keeping an email out of the message**. In real systems, even request IDs or business identifiers need security classification; do not automatically assume every identifier is public.

## 17. Should You Call `toString()` on Heavy Objects Inside a Supplier?

Supplier avoids calling `toString()` when the logger level is disabled if written as:

```java
logger.fine(() -> "payload=" + expensiveObject);
```

*Snippet assuming the object already exists and `toString()` can be costly.*

When FINE is enabled, string concatenation may invoke `toString()`. Be careful:

- `toString()` can traverse a very large object graph, expose sensitive data, or throw errors.
- `toString()` is not necessarily thread-safe if it reads a mutable object.
- Lazy logging does not prevent N+1 SQL queries if getters/ORM `toString` fetch data lazily.
- Avoid serializing entire JSON/requests in a hot loop if only a few diagnostic fields are needed.
- If structure/fields are needed, integrate a logger/formatter designed for structured logging.

Do not rely on a domain object's `toString()` as a stable log schema. If the implementation changes, log text can change, breaking search/alerts.

## 18. Comparison with SLF4J, Log4j, and System.Logger

**JUL** is `java.util.logging` in the JDK, with `Logger.log(Level,Supplier<String>)` available since Java 8. **SLF4J** is an external facade, and **Log4j** is a logging framework. They have different APIs, overloads, and parameterization/lazy-evaluation mechanisms.

**Do not copy-paste syntax verbatim:**

```java
java.util.logging.Logger jul =
        java.util.logging.Logger.getLogger("app");
jul.fine(() -> "costly=" + compute());
```

*Illustrative snippet; `compute()` is not defined.*

over to `org.slf4j.Logger` and assume it accepts the same Supplier in every version. Check the **exact API and version** of the framework used in your project.

Java 9 added `System.Logger` with overloads accepting `Supplier<String>`, but it is not the same type as `java.util.logging.Logger` and uses separate `System.Logger.Level` values. Do not mistakenly import or mix `java.util.logging.Level` with `System.Logger.Level`.

**Choosing the tool:** if the application already uses a uniformly configured logging facade/framework, generally follow that framework instead of creating separate JUL loggers that cause multiple pipelines. This lesson focuses on the **current JUL API** applicable to Java 8+.

## 19. Testing Logging Properly

Unit tests for lazy logging should distinguish:

1. **Logger-level disabled:** the supplier is not called.
2. **Logger-level enabled:** the supplier is called and creates the message.
3. **Handler-level blocked:** the supplier may have run, but the handler does not emit.
4. **Logger Filter blocked:** the supplier may have run before the filter rejects it.
5. **Throwable overload:** `LogRecord.getThrown()` retains the original exception.
6. **logp overload:** `getSourceClassName()` and `getSourceMethodName()` have the requested values.
7. **Template formatting:** raw `getMessage()` differs from `Formatter.formatMessage()` when parameters exist.
8. **Dynamic level:** toggling changes how many times the supplier runs.
9. **Side effects:** business logic runs **independently** of the level.
10. **Privacy:** messages do not contain secrets/PII beyond policy.
11. **Handler thread safety:** if testing concurrently, use a synchronized collection or `CopyOnWriteArrayList`.
12. **Do not depend on console output:** `SimpleFormatter` may include timestamp, thread, source, locale; use a capture handler to inspect fields in `LogRecord`.

A unit test should not try to assert exact millis/nanos log timestamps or ordering across unsynchronized threads. Do not capture default root logger output if you can control a dedicated Handler.

### 19.1. Quick Smoke Test Program for Lazy Behavior

Save `LoggerSmokeTestDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggerSmokeTestDemo {
    static class Capture extends Handler {
        final List<LogRecord> entries = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                entries.add(record);
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);
        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        AtomicInteger calls = new AtomicInteger();
        logger.fine(() -> "hidden" +
                calls.incrementAndGet());
        logger.info(() -> "visible" +
                calls.incrementAndGet());

        boolean ok = calls.get() == 1
                && capture.entries.size() == 1
                && "visible1".equals(
                        capture.entries.get(0).getMessage());

        System.out.println("testPassed = " + ok);
        System.out.println("message = " +
                capture.entries.get(0).getMessage());

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac LoggerSmokeTestDemo.java
java LoggerSmokeTestDemo
```

```text
testPassed = true
message = visible1
```

You do not need a JDBC connection, external service, or framework to test JUL behavior; `Logger` and `Handler` classes are built into the JDK.

## 20. Performance: When Is a Supplier Beneficial?

Supplier is very useful for debug messages that are usually turned off, especially when building the message is expensive:

- Building stack/diagnostic snapshots.
- Formatting a complex object graph.
- Reading multiple fields and constructing a string.
- Analyzing detailed processing results unnecessary in production.
- Creating long status reports for diagnostics.

However, there are limitations:

- Supplier/lambda still has method-call cost and possible allocation/capture.
- When the log level is enabled, all string-building work still happens.
- If the Logger level permits but the Handler does not write, the supplier may still have run.
- Handler/formatter, file I/O, network collectors, and backpressure may be the real bottleneck.
- `Logger.isLoggable` is effective as a check, but is not an atomic snapshot when configuration changes concurrently.
- Operations inside the lambda **must not have side effects** or break correctness if skipped.
- Using `System.nanoTime` once in `main` is easily skewed by JIT/GC and the scheduler.

Benchmarks can use **JMH** (OpenJDK Java Microbenchmark Harness) or measure on real workloads, varying between `FINE` on/off, logger vs. handler level, and log frequency. Measure **throughput, latency, allocations, GC, I/O** where relevant; do not claim “supplier is N times faster” without data.

### 20.1. Three Configurations to Compare

| Logger level | Handler level | Does the supplier for a FINE log run? | Does the FINE record reach the handler? |
| --- | --- | --- | --- |
| INFO | ALL | No | No |
| FINE | INFO | Yes | The INFO handler can reject it |
| FINE | FINE | Yes | Yes, if other filters/handlers allow |

The table assumes the logger has no rejecting filter, the Handler operates normally, and inputs are valid. With multiple handlers, destinations may have different policies.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `logger.fine("x=" + expensive())` | Computes message even when logging is disabled | `logger.fine(() -> "x=" + expensive())` |
| `logger.fine(supplier.get())` | Invokes supplier too early | Pass the supplier, do not call `get` |
| `String s=expensive(); logger.fine(()->s)` | Cost already paid before logging | Move computation inside the lambda if log-only |
| Putting business counter updates in supplier | Not executed when level is disabled | Move business logic outside |
| Logger enables INFO while Handler is WARNING, expecting lazy skip | INFO supplier can still run | Reconfigure the logger level |
| Logger Filter rejects record and assuming supplier did not run | Message may be built before filtering | Do not rely on Filter to skip/redact |
| Only concatenating `exception.toString` into message | Loses Throwable field in record | `log(level,ex, supplier)` |
| Using `log(level,supplier,ex)` | No such overload exists | Correct order: level, throwable, supplier |
| Using `String.format` on hot path before calling logger | Builds message eagerly | Put formatting inside supplier if needed |
| Confusing `{0}` with `%s` or `{}` | Formatter misprocesses template | JUL `MessageFormat` `{0}` |
| Accessing mutable `HashMap`/`StringBuilder` unsynchronized | Race/exception/inconsistent log | Snapshot or synchronization/ownership |
| Supplier can throw exceptions | Can affect the business caller | Keep supplier concise, defensive, no risky I/O |
| Logging password/token/PII hoping debug stays off | Level may be turned on during incident investigation | Do not put secrets into messages |
| Treating `isLoggable` as atomic with `setLevel` | Configuration race | Use as a best-effort optimization check |
| Testing against `ConsoleHandler` timestamps | Unstable across environments | Capture `LogRecord` |
| Handler using unsynchronized `ArrayList` in production | Race/record loss | Design thread-safe Handler |
| Confusing JUL `Logger` with SLF4J `Logger` | Incompatible overloads/APIs | Check the right interface/framework |
| Using deprecated `Logger.global` | Legacy API unsuitable for new code | Named Logger/`getLogger` |
| Treating lazy logging as accurate audit/guaranteed delivery | Logs can be filtered/lost/errored | Dedicated audit ledger/transaction |

## 22. Exercises and Solutions

**Exercise 1 — Basic Lazy.** Create a Logger at INFO level, call `fine(() -> expensive())`. Place a counter in `expensive()` to prove it is not called when FINE is disabled.

**Exercise 2 — Two Filtering Layers.** Logger INFO, Handler WARNING. Call `info(() -> "...")` and `warning(() -> "...")`. Predict the supplier call count and which message is recorded by the Handler.

**Exercise 3 — Runtime Toggle.** Change Logger from INFO → FINE → WARNING. Call `fine` at each state and count how many times the supplier runs.

**Exercise 4 — Template vs Supplier.** Write two ways to log `"order 42 amount 19.75"` using `log(Level.INFO,"order {0} amount {1}",new Object[]{...})` and `info(() -> ...)`. What is the difference between `LogRecord.getMessage` and `Formatter.formatMessage`?

**Exercise 5 — Exception.** When catching `SQLException`, log an anonymized request ID using `log(Level.WARNING,ex,()->...)`. Why is this better than just concatenating `ex.getMessage()`?

**Exercise 6 — Side Effect.** Demonstrate why putting `processed++` inside a supplier is wrong: when logging is disabled, business results can change. Move the increment outside.

**Exercise 7 — Security.** Write a validation-failed logging policy that excludes email/password/access tokens. Test that output strings contain no sensitive data.

**Exercise 8 — Other Platforms.** A project already has SLF4J 2.x integrated and routing to a backend. Should you instantiate new JUL loggers and use `fine(Supplier)` syntax in every class? Identify the integration and API issues.

### 22.1. Summary Program: Log Cost Occurs Only When Needed

Save `LazyLoggingPracticeDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LazyLoggingPracticeDemo {
    record Order(int id, String state) {
    }

    static class Capture extends Handler {
        final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord r) {
            if (isLoggable(r)) {
                messages.add(r.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    private static String describe(
            Order order, AtomicInteger builds) {
        builds.incrementAndGet();
        return "order=" + order.id() +
                " state=" + order.state();
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Capture capture = new Capture();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        Order order = new Order(7, "PAID");
        AtomicInteger builds = new AtomicInteger();

        logger.fine(() -> describe(order, builds));
        System.out.println("afterDisabled = " +
                builds.get());

        logger.setLevel(Level.FINE);
        logger.fine(() -> describe(order, builds));

        System.out.println("afterEnabled = " +
                builds.get());
        System.out.println("messages = " + capture.messages);

        logger.removeHandler(capture);
        capture.close();
    }
}
```

```bash
javac LazyLoggingPracticeDemo.java
java LazyLoggingPracticeDemo
```

```text
afterDisabled = 0
afterEnabled = 1
messages = [order=7 state=PAID]
```

Explanation: the first time, FINE is disabled so `describe` is not called. When FINE is enabled, `describe` runs once and returns the String to the Logger. The counter belongs to the demo to observe supplier invocation, not as a suggestion to put business updates inside a supplier.

## 23. Pre-Production Checklist

- Is the `Logger` in use `java.util.logging.Logger` or another framework/facade?
- Does the code only use current `Supplier<String>` overloads from Java 8+?
- Has any expensive message computation **already executed before** creating the lambda?
- Does the message builder have side effects or risky I/O?
- Are captured fields stable snapshots or reading unsynchronized mutable shared state?
- Is `log(Level,Throwable,Supplier)` used when stack trace/exception fields are needed?
- Does `isLoggable` check the Logger's effective level rather than confusing it with the Handler's level?
- Are you confusing “record not visible” with “supplier did not run”?
- Do handlers/filters/formatters have their own costs, error risks, or concurrency issues?
- Are JUL `{0}` placeholders used correctly with `MessageFormat` when choosing params overloads?
- Are Logger + Handler configurations consistent, avoiding overrides/duplication through the root logger?
- Do log messages contain tokens, passwords, emails, or PII outside policy?
- Are runtime log-level changes treated as operational concerns without affecting correctness?
- Is any custom Handler thread-safe if invoked from multiple threads?
- Have you tested with level disabled, level enabled, handler rejecting, and logger filter rejecting?
- Do benchmarks include warmup and multiple runs on realistic workloads instead of a spurious conclusion?
- If the system already uses an SLF4J/Log4j bridge, does the code follow the unified logging pipeline?
- Is logging strictly observational and not used in place of an audit transaction?

## 24. Current Official Documentation

- Oracle Java SE 26 — `java.util.logging.Logger`, `Supplier<String>` overloads and `logp`: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html
- Oracle Java SE 26 — `Level` and numeric severity: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Level.html
- Oracle Java SE 26 — `Handler`, filtering and thread safety: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Handler.html
- Oracle Java SE 26 — `LogRecord` and Throwable/parameters/source: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html
- Oracle Java SE 26 — `Formatter`, `formatMessage` and localization: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Formatter.html
- Oracle Java SE 26 — `LogManager` and `logging.properties`: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogManager.html
- Oracle Java SE 26 — `Supplier<T>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html
- Oracle Java SE 26 — `System.Logger`, distinguishing from JUL: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.html
- Oracle Java 8 API — `java.util.logging.Logger`, Supplier overloads available since 1.8: https://docs.oracle.com/javase/8/docs/api/java/util/logging/Logger.html
- OpenJDK JMH — proper Java benchmarking when evaluating logging overhead: https://github.com/openjdk/jmh

**Takeaway:** `Logger` accepts `Supplier<String>` to defer **message creation** until the **Logger effective level** permits logging. Use `logger.fine(() -> expensiveMessage())` instead of passing a pre-built String; however, do not assume every Handler/filter that drops a record avoids invoking the supplier. **Do not put side effects, business updates, secrets, or failure-prone processing inside the supplier**. Combine proper Logger/Handler levels, keep Throwables in `LogRecord`, configure logging consistently, and test with a capture Handler to achieve accurate, safe, and maintainable lazy logging.