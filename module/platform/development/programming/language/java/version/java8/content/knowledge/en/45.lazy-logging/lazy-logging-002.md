# Log Level and Supplier Execution Conditions in Java 8

## 1. Problem: Creating Logs Only When the Message Is Truly Needed

Java 8 added methods on `java.util.logging.Logger` accepting `Supplier<String>` to defer building log content. When a message's level is lower than the Logger's effective threshold, JUL (Java Util Logging) can skip the call **without executing the supplier body**.

Compare:

```java
// Illustrative snippet with java.util.logging.Logger logger:
logger.fine("result=" + expensiveCalculation());     // Eager.
logger.fine(() -> "result=" + expensiveCalculation()); // Lazy.
```

First case: Java calls `expensiveCalculation()` and concatenates the string **before** passing the result to `fine(String)`. Even when `FINE` is disabled, the expensive work still happens.

Second case: `() -> ...` creates a function object supplying the string, and the code inside the lambda only runs when the Logger actually needs to build the message based on the **effective log level** condition.

**Crucial distinction:** A message whose level is permitted by the Logger can still be discarded by a `Filter` or `Handler` **after the supplier has already executed**. Therefore, lazy logging **does not promise** that whenever no log line is emitted, the supplier definitely did not run.

This lesson explains log levels, supplier invocation conditions, inherited levels, differences between Logger and Handler, Filter paths, `isLoggable` optimization, overloads with exceptions or source methods, parameterized messages, side effects, and testing approaches.

This knowledge **still applies in modern Java**. JUL's supplier API has existed since Java 8; the standalone runnable programs in this lesson use Java 8+ syntax and have been tested on JDK 21. Do not confuse JUL with `System.Logger` added in Java 9.

## 2. Java Util Logging Levels

Levels are defined in `java.util.logging.Level`.

| Level | Standard priority | Common purpose |
| --- | ---: | --- |
| `SEVERE` | 1000 | Severe failure |
| `WARNING` | 900 | Potential error condition |
| `INFO` | 800 | Operational information |
| `CONFIG` | 700 | Configuration diagnostics |
| `FINE` | 500 | Debug details |
| `FINER` | 400 | More detailed debug |
| `FINEST` | 300 | Most detailed |
| `OFF` | `Integer.MAX_VALUE` | Disable logging |
| `ALL` | `Integer.MIN_VALUE` | Allow all levels |

**Threshold rule:** When a Logger has effective level `INFO`, `INFO`, `WARNING`, and `SEVERE` events pass the level check, whereas `CONFIG`, `FINE`, `FINER`, and `FINEST` are blocked.

There is no need to compute numbers like 800, 900, or 500 in code; use `Level.INFO`, `Level.WARNING`, and the standard constants. `OFF` and `ALL` are primarily used for **threshold configuration**, not business event labels.

`logger.setLevel(Level.INFO)` sets an explicit threshold. `logger.setLevel(null)` **does not disable logging**: null means inheriting the threshold from the parent Logger.

### 2.1. Effective Level Differs from Configured Level

A child Logger can have `getLevel()==null` and still accept `WARNING` if its parent is at `WARNING`. `isLoggable(Level.WARNING)` indicates whether that level is currently accepted by the Logger's threshold, whereas `getLevel()` only returns the Level set directly on it.

Configuring `setUseParentHandlers(false)` affects **forwarding records up to parent Handlers**, not inheritance of the **effective level**. These two mechanisms are independent.

## 3. Supplier<String> and Overloads Available Since Java 8

`Supplier<T>` in `java.util.function` is a functional interface with method `T get()`. In JUL, `Supplier<String>` provides the string when the logging implementation calls `get()`.

Typical overloads:

```java
// Illustrative API signatures, not a standalone class.
void log(Level level, Supplier<String> msgSupplier);

void log(
    Level level,
    Throwable thrown,
    Supplier<String> msgSupplier
);

void logp(
    Level level,
    String sourceClass,
    String sourceMethod,
    Supplier<String> msgSupplier
);

void info(Supplier<String> supplier);
void warning(Supplier<String> supplier);
void severe(Supplier<String> supplier);
void config(Supplier<String> supplier);
void fine(Supplier<String> supplier);
void finer(Supplier<String> supplier);
void finest(Supplier<String> supplier);
```

Common examples:

```java
// Illustration:
logger.log(
    Level.FINE,
    () -> "input-size=" + calculateInputSize()
);

logger.warning(
    () -> "retryCount=" + retryCount
);
```

**Do not construct the string before the lambda if you want to save string-building work:**

```java
// Wrong for the lazy goal:
String message = expensiveCalculation();
logger.fine(() -> message);

// Right for the lazy goal:
logger.fine(() -> expensiveCalculation());
```

For constant messages or very short strings, `logger.info("Started")` is completely valid. Supplier is most useful when building the message costs CPU, allocates heavily, or detail logs are usually turned off.

## 4. Logger Pipeline: Decision Point for Calling the Supplier

A standard JUL processing chain can be pictured as:

```text
logger.log(Level.FINE, () -> expensive())
    |
    v
Check Logger effective level
    |-- Fails --> Return, do not run supplier
    |
    v
Level permitted by Logger
    |
    v
Supplier.get() builds message
    |
    v
Create/forward LogRecord
    |
    v
Logger Filter (if present)
    |-- Rejects --> Do not publish
    |
    v
Handler(s), each Handler has:
    - its own level
    - its own Filter
    - its own Formatter/output
```

**Consequence:** The supplier is deferred according to the **Logger's level check**. It can run even if a downstream Handler does not want to record that level, or a Logger Filter / Handler Filter later returns false.

`Logger.isLoggable(Level)` checks the effective Logger level; it does not evaluate all Handler/Filter rules. Therefore `isLoggable(INFO)==true` does not mean **the record is emitted to console, file, or logging collector**.

### 4.1. Do Not Confuse Lazy with Asynchronous

Supplier-based logging in JUL is **conditional lazy evaluation**; it does not automatically turn a log call into a background task. How another framework/handler dispatches messages asynchronously is a separate concern and requires reading its contract.

### 4.2. Do Not Attach Mandatory Business Logic to the Supplier

If the system must send an email, write to a database, increment a business counter, or deduct funds, perform that work **outside** the supplier. The supplier may not run when the level is disabled; if it runs and a Handler later drops the record, side effects are not automatically rolled back.

## 5. Example 1 — Logger Level Decides Evaluation

Create file **LevelGateDemo.java**:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LevelGateDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger calls = new AtomicInteger();
        AtomicInteger published = new AtomicInteger();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                if (isLoggable(record)) {
                    published.incrementAndGet();
                }
            }
            @Override public void flush() {}
            @Override public void close() {}
        };
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.fine(
            () -> "FINE-" + calls.incrementAndGet()
        );
        logger.info(
            () -> "INFO-" + calls.incrementAndGet()
        );
        logger.warning(
            () -> "WARN-" + calls.incrementAndGet()
        );

        System.out.println(
            "callsAtINFO=" + calls.get()
        );
        System.out.println(
            "publishedAtINFO=" + published.get()
        );
        System.out.println(
            "fineEnabled=" +
            logger.isLoggable(Level.FINE)
        );
        System.out.println(
            "warningEnabled=" +
            logger.isLoggable(Level.WARNING)
        );

        logger.setLevel(Level.OFF);
        logger.severe(
            () -> "OFF-" + calls.incrementAndGet()
        );
        System.out.println(
            "callsAtOFF=" + calls.get()
        );

        logger.setLevel(Level.ALL);
        logger.finest(
            () -> "ALL-" + calls.incrementAndGet()
        );
        System.out.println(
            "callsAtALL=" + calls.get()
        );
        System.out.println(
            "publishedTotal=" + published.get()
        );
    }
}
```

```bash
javac LevelGateDemo.java
java LevelGateDemo
```

Verified stdout:

```text
callsAtINFO=2
publishedAtINFO=2
fineEnabled=false
warningEnabled=true
callsAtOFF=2
callsAtALL=3
publishedTotal=3
```

At threshold INFO, the supplier for FINE does not run, while INFO and WARNING run. With OFF, even SEVERE does not run. When ALL is enabled, FINEST executes.

`Logger.getAnonymousLogger()` is used to **isolate experiments**, not as a recommendation for production logger design. In applications, use a class/module name such as `Logger.getLogger(MyService.class.getName())` and configure handlers separately.

## 6. Example 2 — Eager and Lazy Produce Different Costs

**EagerVsLazyDemo.java**:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

public class EagerVsLazyDemo {
    private static final AtomicInteger work =
        new AtomicInteger();

    private static String expensive() {
        return "heavy-" + work.incrementAndGet();
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        logger.fine("eager=" + expensive());
        System.out.println(
            "afterEager=" + work.get()
        );

        logger.fine(
            () -> "lazy=" + expensive()
        );
        System.out.println(
            "afterDisabledLazy=" + work.get()
        );

        logger.info(
            () -> "enabled=" + expensive()
        );
        System.out.println(
            "afterEnabledLazy=" + work.get()
        );
    }
}
```

```bash
javac EagerVsLazyDemo.java
java EagerVsLazyDemo
```

Stdout:

```text
afterEager=1
afterDisabledLazy=1
afterEnabledLazy=2
```

The eager call increments the counter even though FINE is disabled. The FINE supplier call does not increment the counter. The INFO supplier is invoked when INFO is enabled.

**Another common mistake:**

```java
// Illustrative snippet:
String snapshot = expensive();
logger.fine(() -> snapshot);
```

Even with a lambda, `expensive()` already ran **before the Logger call**. The computation to defer must be placed **inside the body** of the lambda.

## 7. Example 3 — Logger Enables FINE, Handler Only Accepts WARNING

**HandlerThresholdDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class HandlerThresholdDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.FINE);

        AtomicInteger supplies =
            new AtomicInteger();
        List<String> messages = new ArrayList<>();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                if (isLoggable(record)) {
                    messages.add(record.getMessage());
                }
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.WARNING);
        logger.addHandler(handler);

        logger.fine(
            () -> "fine-" + supplies.incrementAndGet()
        );
        logger.warning(
            () -> "warning-" + supplies.incrementAndGet()
        );

        System.out.println(
            "loggerFINEenabled=" +
            logger.isLoggable(Level.FINE)
        );
        System.out.println(
            "supplierCalls=" + supplies.get()
        );
        System.out.println(
            "handlerMessages=" + messages
        );

        handler.setFilter(record -> false);
        logger.severe(
            () -> "severe-" + supplies.incrementAndGet()
        );

        System.out.println(
            "afterHandlerFilterCalls=" +
            supplies.get()
        );
        System.out.println(
            "afterHandlerFilterMessages=" + messages
        );
    }
}
```

```bash
javac HandlerThresholdDemo.java
java HandlerThresholdDemo
```

Stdout:

```text
loggerFINEenabled=true
supplierCalls=2
handlerMessages=[warning-2]
afterHandlerFilterCalls=3
afterHandlerFilterMessages=[warning-2]
```

Both FINE and WARNING messages pass the **Logger** check, so both suppliers run. The Handler only records WARNING. After the Handler Filter always returns false, the SEVERE supplier still runs, yet the message is not added to the list.

Therefore, **not seeing a log does not mean message-building cost was avoided**.

## 8. Example 4 — Logger Filter Can Drop a Message After Supplier Runs

**LoggerFilterDemo.java**:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggerFilterDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger calls = new AtomicInteger();
        AtomicInteger published =
            new AtomicInteger();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                published.incrementAndGet();
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.ALL);
        logger.addHandler(handler);
        logger.setFilter(record -> false);

        logger.info(
            () -> "computed-" + calls.incrementAndGet()
        );

        System.out.println(
            "isLoggableINFO=" +
            logger.isLoggable(Level.INFO)
        );
        System.out.println(
            "supplierCalls=" + calls.get()
        );
        System.out.println(
            "published=" + published.get()
        );
    }
}
```

```bash
javac LoggerFilterDemo.java
java LoggerFilterDemo
```

Stdout:

```text
isLoggableINFO=true
supplierCalls=1
published=0
```

Logger INFO is enabled, the supplier runs, yet `logger.setFilter(record -> false)` blocks the record. `isLoggable` reflects only the logger threshold, not the final prediction across all filters.

## 9. isLoggable and Explicit Guard Checks

For an expensive message, the usual approach is a direct supplier:

```java
// Illustrative snippet:
logger.fine(() -> "snapshot=" + buildSnapshot());
```

If you need to prepare multiple pieces of data and log several times from the same snapshot, an `isLoggable` guard can avoid preparing when unnecessary:

```java
// Illustrative snippet:
if (logger.isLoggable(Level.FINER)) {
    Report snapshot = buildDiagnosticReport();
    logger.finer(() -> "report=" + snapshot);
    logger.finer(
        () -> "size=" + snapshot.size()
    );
}
```

A guard is a **point-in-time check**; it does not guarantee the level configuration will not change between the check and the log call. Handlers/filters can still reject the record.

### Example 5 — ExplicitGuardDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

public class ExplicitGuardDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger expensive =
            new AtomicInteger();

        if (logger.isLoggable(Level.FINE)) {
            int snapshot = expensive.incrementAndGet();
            logger.fine(
                () -> "snapshot=" + snapshot
            );
        }

        System.out.println(
            "atINFO=" + expensive.get()
        );

        logger.setLevel(Level.FINE);

        if (logger.isLoggable(Level.FINE)) {
            int snapshot = expensive.incrementAndGet();
            logger.fine(
                () -> "snapshot=" + snapshot
            );
        }

        System.out.println(
            "atFINE=" + expensive.get()
        );
    }
}
```

```bash
javac ExplicitGuardDemo.java
java ExplicitGuardDemo
```

Stdout:

```text
atINFO=0
atFINE=1
```

Only use an explicit guard when there is a reason. For a single simple message, a direct supplier is easier to read and reduces the risk of redundant condition checks.

## 10. Level Inheritance from Parent Does Not Depend on Parent Handlers

### Example 6 — InheritanceDemo.java

```java
import java.util.logging.Level;
import java.util.logging.Logger;

public class InheritanceDemo {
    public static void main(String[] args) {
        Logger parent = Logger.getLogger(
            "lesson499.tests.parent"
        );
        Logger child = Logger.getLogger(
            "lesson499.tests.parent.child"
        );

        parent.setLevel(Level.WARNING);
        child.setLevel(null);
        child.setUseParentHandlers(false);

        System.out.println(
            "parentConnected=" +
            (child.getParent() == parent)
        );
        System.out.println(
            "declaredLevel=" + child.getLevel()
        );
        System.out.println(
            "inheritedINFO=" +
            child.isLoggable(Level.INFO)
        );
        System.out.println(
            "inheritedWARNING=" +
            child.isLoggable(Level.WARNING)
        );

        child.setLevel(Level.FINE);

        System.out.println(
            "overriddenINFO=" +
            child.isLoggable(Level.INFO)
        );
    }
}
```

```bash
javac InheritanceDemo.java
java InheritanceDemo
```

Stdout when run standalone:

```text
parentConnected=true
declaredLevel=null
inheritedINFO=false
inheritedWARNING=true
overriddenINFO=true
```

`getLevel()==null` means inheriting from parent. When child sets level FINE, INFO becomes permitted. `setUseParentHandlers(false)` does not block level inheritance; it only stops forwarding records to parent Handlers.

## 11. Logging Exceptions with a Supplier

When you want to log a `Throwable` alongside a lazily constructed message, use the overload:

```java
// Illustrative snippet:
logger.log(
    Level.WARNING,
    exception,
    () -> "Cannot process order " + orderId
);
```

The overload `log(Level,Throwable,Supplier<String>)` stores the Throwable in the `thrown` field of `LogRecord`, unlike merely concatenating `exception.toString()` into the message. Formatters can render the stack trace based on this property.

### Example 7 — ThrownSupplierDemo.java

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class ThrownSupplierDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.WARNING);

        AtomicInteger calls = new AtomicInteger();
        List<String> entries = new ArrayList<>();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                entries.add(
                    record.getMessage() + ":" +
                    record.getThrown()
                        .getClass().getSimpleName() + ":" +
                    record.getThrown().getMessage()
                );
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        Exception problem =
            new IllegalArgumentException("invalid");

        logger.log(
            Level.FINE, problem,
            () -> "fine-" + calls.incrementAndGet()
        );
        logger.log(
            Level.WARNING, problem,
            () -> "warn-" + calls.incrementAndGet()
        );

        System.out.println(
            "supplierCalls=" + calls.get()
        );
        System.out.println(
            "records=" + entries
        );
    }
}
```

```bash
javac ThrownSupplierDemo.java
java ThrownSupplierDemo
```

Stdout:

```text
supplierCalls=1
records=[warn-1:IllegalArgumentException:invalid]
```

In the demo both records pass a Throwable, so the handler reads `getThrown()` without a null check. A general-purpose Handler must check for null because many log records carry no exception.

## 12. logp with Supplier and Source Metadata

Another JUL overload from Java 8:

```java
// Illustrative snippet:
logger.logp(
    Level.FINE,
    "com.example.OrderService",
    "process",
    () -> "orderId=" + orderId
);
```

`logp` passes source class and source method explicitly. If the level is blocked by the Logger, the supplier still does not run. If the level permits, the message is built and the LogRecord carries the requested source metadata.

### Example 8 — LogpDemo.java

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LogpDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger calls = new AtomicInteger();
        List<String> entries = new ArrayList<>();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                entries.add(
                    record.getSourceClassName() + "#" +
                    record.getSourceMethodName() + ":" +
                    record.getMessage()
                );
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.logp(
            Level.FINE, "Lesson", "run",
            () -> "fine-" + calls.incrementAndGet()
        );
        logger.logp(
            Level.INFO, "Lesson", "run",
            () -> "info-" + calls.incrementAndGet()
        );

        System.out.println(
            "supplierCalls=" + calls.get()
        );
        System.out.println(
            "entries=" + entries
        );
    }
}
```

```bash
javac LogpDemo.java
java LogpDemo
```

Stdout:

```text
supplierCalls=1
entries=[Lesson#run:info-1]
```

Use `logp` when explicit source metadata is valuable. Calls like `logger.fine(Supplier)` are shorter, and JUL can infer source info with accuracy depending on the runtime.

## 13. Supplier Throwing an Exception When Level Is Enabled

The supplier body is Java code. If it throws a `RuntimeException`, the error can propagate out of the logging call and affect the caller. If the level is blocked, the supplier body does not run and errors from that body do not occur.

### Example 9 — SupplierFailureDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SupplierFailureDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger calls = new AtomicInteger();
        AtomicInteger publishes =
            new AtomicInteger();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                publishes.incrementAndGet();
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.fine(() -> {
            calls.incrementAndGet();
            throw new IllegalStateException("hidden");
        });

        System.out.println(
            "disabledCalls=" + calls.get()
        );

        try {
            logger.info(() -> {
                calls.incrementAndGet();
                throw new IllegalStateException("broken");
            });
        } catch (IllegalStateException ex) {
            System.out.println(
                "caught=" + ex.getMessage()
            );
        }

        System.out.println(
            "totalCalls=" + calls.get()
        );
        System.out.println(
            "published=" + publishes.get()
        );
    }
}
```

```bash
javac SupplierFailureDemo.java
java SupplierFailureDemo
```

Stdout:

```text
disabledCalls=0
caught=broken
totalCalls=1
published=0
```

This is an important lesson: **logging is not the right place for business code or unsafe message generation**. A DEBUG log statement might not fail in production when disabled, and then break requests when debug is turned on. Write suppliers that are short, side-effect-free, and handle invalid data safely.

## 14. Log Parameters Are Not the Same as a Supplier

JUL also has the form:

```java
// Illustration, using MessageFormat {0} syntax.
logger.log(
    Level.INFO, "items={0}", count
);
```

The Formatter can process the `{0}` pattern and parameters later. However, the **argument value** in the call is evaluated by Java before the Logger checks the level:

```java
// heavy() still runs even if FINE is disabled by Logger:
logger.log(
    Level.FINE, "items={0}", heavy()
);

// heavy() is deferred:
logger.log(
    Level.FINE, () -> "items=" + heavy()
);
```

### Example 10 — ParameterEvalDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

public class ParameterEvalDemo {
    private static final AtomicInteger calls =
        new AtomicInteger();

    private static int heavy() {
        return calls.incrementAndGet();
    }

    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        logger.log(
            Level.FINE, "value={0}", heavy()
        );

        logger.log(
            Level.FINE, () -> "value=" + heavy()
        );

        System.out.println(
            "afterTwoAttempts=" + calls.get()
        );

        logger.log(
            Level.INFO, "value={0}", heavy()
        );

        System.out.println(
            "afterEnabledParam=" + calls.get()
        );
    }
}
```

```bash
javac ParameterEvalDemo.java
java ParameterEvalDemo
```

Stdout:

```text
afterTwoAttempts=1
afterEnabledParam=2
```

The first call ran `heavy()` even though FINE was disabled; the FINE Supplier call did not run it. The parameterized INFO call ran the function again because that is normal argument evaluation.

### Example 11 — ParameterizedRecordDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class ParameterizedRecordDemo {
    public static void main(String[] args) {
        Logger logger = Logger.getAnonymousLogger();
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        AtomicInteger calls = new AtomicInteger();

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                System.out.println(
                    "rawPattern=" + record.getMessage()
                );
                System.out.println(
                    "param0=" + record.getParameters()[0]
                );
            }
            @Override public void flush() {}
            @Override public void close() {}
        };

        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        logger.log(
            Level.FINE,
            "value={0}",
            calls.incrementAndGet()
        );

        System.out.println(
            "afterSuppressedParam=" + calls.get()
        );

        logger.log(
            Level.INFO,
            "value={0}",
            calls.incrementAndGet()
        );

        System.out.println(
            "afterPublishedParam=" + calls.get()
        );
    }
}
```

```bash
javac ParameterizedRecordDemo.java
java ParameterizedRecordDemo
```

Stdout:

```text
afterSuppressedParam=1
rawPattern=value={0}
param0=2
afterPublishedParam=2
```

The Handler receives the pattern `value={0}` and a separate parameter. Do not confuse **deferrable formatting** with **deferrable argument computation**: only using a Supplier defers `heavy()` inside the lambda as well.

## 15. Side Effects in Supplier: Hard-to-Find Logic Bugs

Do not do this:

```java
// Counter-example: strictly forbidden to depend on logging.
logger.info(() -> {
    orderRepository.save(order); // Business side effect.
    return "saved";
});
```

If INFO is disabled, `save` does not run; if INFO is enabled but a Handler Filter rejects it, `save` ran without any log recorded. If the callback throws an exception, logging can also break the processing flow.

Correct way:

```java
// Illustrative snippet:
orderRepository.save(order);
logger.info(() -> "saved orderId=" + order.getId());
```

This only separates responsibilities; it **does not automatically create an exactly-once transaction** between the DB and the logging system. For audits requiring durability, an appropriate business/transaction/outbox mechanism must be used.

Side effects to avoid inside a supplier include:

- Calling DB, HTTP, sending email/SMS, publishing to a message queue.
- Mutating state used to make business decisions.
- Incrementing success counters or issuing IDs.
- Deleting files, releasing resources.
- Calling order-creation/payment APIs.
- Producing data that cannot be recovered when logs are dropped.

A counter inside a supplier is **only suitable as a testing tool** for invocation count, not as a business counter.

## 16. Handlers, Parents, and Real-World Configuration

A Logger can use multiple Handlers, each with its own `Level`, `Filter`, and `Formatter`. Parent handlers can also receive the same `LogRecord` and cause duplicate output if misconfigured.

Short configuration pattern:

```java
// Illustrative snippet:
Logger logger =
    Logger.getLogger("com.example.OrderService");

logger.setLevel(Level.FINE);

ConsoleHandler console = new ConsoleHandler();
console.setLevel(Level.FINE);

logger.addHandler(console);
logger.setUseParentHandlers(false);
```

If Logger is at FINE while `ConsoleHandler` remains INFO, FINE messages can be computed and then dropped by the handler. Before increasing application logging, check **both Logger and Handler**.

In unit tests, the programs above use custom Handlers to avoid depending on the machine's timestamps, locale, timezone, root logger, or `SimpleFormatter`. Using `Logger.getAnonymousLogger()` is only for test isolation, not a suggestion to convert every application logger to anonymous.

### 16.1. Dynamic Levels

`LogManager` or `Logger.setLevel` can update configuration while the program is running. A statement like `if (logger.isLoggable(Level.FINE))` only reads state at the time of the call; changes can occur before the actual log call. Therefore, do not base business invariants on consistency between two checks.

### 16.2. Sensitive Data and Large Payloads

Supplier does not hide secrets, tokens, passwords, or personal information. When FINE is enabled, data can still be built into strings and emitted through handlers. Control logged fields, redaction, payload size, and log retention according to system policy.

## 17. Performance: What Does Supplier Help With and What Doesn't It?

Supplier helps when:

1. Messages require expensive serialization/formatting.
2. `FINE`/`FINER`/`FINEST` levels are usually turned off.
3. Strings must be built across many fields/lists.
4. A debug branch is rarely enabled.
5. Logging levels are toggled per environment.

Supplier **does not automatically solve**:

- Cost of running the lambda when the Logger level is enabled.
- Downstream Handler/Formatter/I/O processing cost.
- Cost of preparing data computed **outside** the lambda.
- Handler/filter dropping records after the supplier runs.
- Exceptions from message-building code.
- Synchronization issues when reading mutable objects.
- Ensuring audit logs are persisted.

If you need to measure performance, compare the same workload with INFO/FINE and a realistic handler configuration. Do not conclude “seeing no logs means logging consumes no resources”.

## 18. Supplier Condition Test Matrix

| Logger level | Message level | Handler/Filter | Does Supplier run? | Does Handler emit? |
| --- | --- | --- | --- | --- |
| INFO | FINE | Handler ALL | No | No |
| INFO | WARNING | Handler ALL | Yes | Yes |
| OFF | SEVERE | Handler ALL | No | No |
| ALL | FINEST | Handler ALL | Yes | Yes |
| FINE | FINE | Handler WARNING | Yes | No |
| FINE | WARNING | Handler WARNING | Yes | Yes |
| FINE | SEVERE | Handler Filter false | Yes | No |
| INFO | INFO | Logger Filter false | Yes | No |

The rows in the table were tested on **standard JUL**, with custom Handlers as in the demos. They do not assert semantics for all other logging libraries.

**Check two independent counters:** how many times `Supplier.get()` is called and how many `LogRecord` instances the Handler receives. A test that only checks log output may miss wasted supplier evaluations.

## 19. Common Mistakes

1. **Calling `logger.fine("x="+heavy())` thinking heavy is deferred.** Java evaluates arguments first.
2. **Creating the string outside the lambda.** `String m=heavy(); logger.fine(()->m)` is still eager.
3. **Treating `isLoggable` as a guarantee of output.** Handlers/filters can still reject it.
4. **Logger FINE while Handler is INFO.** Supplier runs even though FINE is not recorded.
5. **Thinking Logger Filter returning false means Supplier does not run.** JUL can evaluate before Filter.
6. **Putting business operations in Supplier.** When level is disabled, the operation may not occur.
7. **Thinking Supplier is async logging.** Lazy message does not mean background processing.
8. **Using `log(Level,String,Object)` with an expensive computation thinking it is lazy.** Arguments are evaluated upfront.
9. **Confusing JUL `{0}` with `{}` from other frameworks.** Use the right formatter syntax.
10. **Concatenating `exception.toString()` without passing Throwable.** Loses the `LogRecord.thrown` property.
11. **Using `setLevel(null)` as a way to disable logs.** It enables level inheritance.
12. **Thinking `setUseParentHandlers(false)` blocks level inheritance.** It only blocks forwarding.
13. **Supplier can throw exceptions.** The log call may propagate the error to the caller.
14. **Logging too much payload at INFO.** When INFO is enabled, string building still happens.
15. **Logging secrets when debug is enabled.** Lazy does not ensure data safety.
16. **Using side effects in a message to count emitted records.** Supplier may run even when Handler drops it.
17. **Unit tests depending on root logger/`ConsoleHandler`.** Output can vary across environments.
18. **Attaching duplicate Handlers.** One record can be output in multiple places.
19. **Comparing results before and after reconfiguration as an atomic transaction.** Levels can change.
20. **Confusing JUL with `System.Logger` or other framework APIs.** `System.Logger` does not exist in Java 8.
21. **Using OFF and ALL as normal business log levels.** They are mainly configuration levels.
22. **Using logging as a durable audit system.** JUL does not replace transactions/outbox.

## 20. Code Review Checklist

1. Is `java.util.logging.Logger` being used, or another framework?
2. Does the Supplier API match the target Java version?
3. Is the message-building cost inside the lambda body?
4. Is an expensive function being called before capture?
5. What is the Logger's effective level?
6. Does the Logger inherit its level from a parent?
7. Is `getLevel()==null` properly understood as inheritance?
8. Does the Handler have its own level filtering messages?
9. Can a Logger Filter / Handler Filter reject after the Supplier runs?
10. Is `isLoggable` being misused as output confirmation?
11. Is a guard needed for preparation outside a single message?
12. Can the guard be affected by concurrent configuration changes?
13. Does the Supplier have business side effects?
14. Can the Supplier throw exceptions?
15. Does the Supplier read mutable objects unsafely?
16. Do FINE/FINER/FINEST match the intended detail level?
17. Is the Throwable passed separately into `LogRecord` when logging errors?
18. Does `logp` have accurate `sourceClass`/`sourceMethod`?
19. Does JUL parameterization use `{0}`/`{1}`?
20. Is it understood that Java evaluates arguments before the Logger call?
21. Can parent handlers produce duplicate logs?
22. Is sensitive information masked/redacted before logging?
23. Do tests measure supplier calls and handler publishes separately?
24. Do tests avoid depending on timestamps/locale/formatter?
25. Is a separate durable audit mechanism used if required?

## 21. Review Questions

**1.** Does `logger.fine("x="+expensive())` call `expensive` when FINE is disabled?

**Answer:** Yes. The argument is evaluated before the Logger checks the level.

**2.** Does `logger.fine(()->"x="+expensive())` call `expensive` when the Logger is at INFO?

**Answer:** No, because FINE is lower than INFO.

**3.** Does a Logger at INFO allow WARNING and SEVERE?

**Answer:** Yes.

**4.** Does a Logger at INFO allow FINER?

**Answer:** No.

**5.** What do OFF and ALL mean?

**Answer:** Disable logging and allow all levels.

**6.** Logger FINE, Handler WARNING: can the FINE supplier run?

**Answer:** Yes, though the Handler may drop the record.

**7.** Does a Logger Filter returning false guarantee the supplier does not run?

**Answer:** No. Standard JUL can invoke the supplier before the Filter evaluates the record.

**8.** Does `isLoggable(INFO)==true` prove the log line appeared on the console?

**Answer:** No.

**9.** Does `setLevel(null)` disable logging?

**Answer:** No, it enables inheriting the level from the parent.

**10.** Does `setUseParentHandlers(false)` block level inheritance?

**Answer:** No, it only blocks routing to parent handlers.

**11.** When logging with a Throwable, which overload should be used?

**Answer:** `log(Level,Throwable,Supplier<String>)` if you want a lazy message.

**12.** Why is merely concatenating a Throwable into a string insufficient?

**Answer:** It does not put the exception into the `thrown` property for the formatter to render the stack trace.

**13.** What information does `logp` add?

**Answer:** Source class and source method.

**14.** Can a Supplier throwing `RuntimeException` affect the caller?

**Answer:** Yes, when the Supplier is executed.

**15.** Can a Supplier be used to send a mandatory email?

**Answer:** No; the Supplier might not run when the log level is disabled.

**16.** Does `log(Level.FINE,"x={0}",heavy())` avoid calling `heavy`?

**Answer:** No, because Java evaluates arguments before the method call.

**17.** Does JUL use `{0}` or `{}` when logging parameterized messages?

**Answer:** `{0}`, `{1}` per `MessageFormat`.

**18.** Does Supplier automatically create a background thread?

**Answer:** No.

**19.** When is an `isLoggable` guard useful?

**Answer:** When there is very expensive preparation work or a shared snapshot is needed across multiple log lines.

**20.** Does a guard guarantee configuration will not change until the log call?

**Answer:** No.

**21.** Why should unit tests use a custom Handler?

**Answer:** To avoid depending on console config, timestamps, formatting, and parent handlers.

**22.** Why count both Supplier and Handler?

**Answer:** A Supplier can run even if the Handler does not publish the record.

**23.** Does `System.Logger` belong to Java 8?

**Answer:** No, it was added in Java 9; JUL Supplier has existed since Java 8.

**24.** Does lazy logging make a string containing a password safe?

**Answer:** No. When the level is enabled, the content can still be built and emitted.

## 22. Official References

- [Oracle Java SE 26 — java.util.logging.Logger](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html): lazy supplier, `isLoggable`, `logp`, `log(Level,Throwable,Supplier)`, level inheritance and routing.
- [Oracle Java SE 26 — Level](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Level.html): level ordering, OFF/ALL.
- [Oracle Java SE 26 — Handler](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Handler.html): `setLevel`, `setFilter`, `isLoggable(LogRecord)`.
- [Oracle Java SE 26 — Filter](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Filter.html): filtering `LogRecord`.
- [Oracle Java SE 26 — LogRecord](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html): message/parameters/source/thrown.
- [Oracle Java SE 26 — LogManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogManager.html): logging configuration.
- [Oracle Java SE 26 — Supplier](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html): `Supplier<T>` interface and `get()`.
- [Oracle Java SE 8 — Logger](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Logger.html): confirms Supplier overloads have existed since Java 8.
- [Oracle Java SE 26 — System.Logger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.html): separate logging API added in Java 9, not the main subject of this lesson.

**Key takeaway:** `Supplier<String>` helps avoid message creation when the **Logger's effective level** rejects the message. If the Logger permits the level, the Supplier can run even when a Filter/Handler later discards the record. Separate business actions from logging logic, do not equate `isLoggable` with log emission, and test **supplier execution count** independently from **records received by the Handler**.