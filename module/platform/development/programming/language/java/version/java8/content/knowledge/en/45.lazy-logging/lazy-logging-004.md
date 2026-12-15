# Keeping Suppliers Side-Effect-Free in Lazy Logging (Java 8+)

In lazy logging, an application passes a `Supplier<String>` so the logger builds the message content only when the log level is enabled. Java 8 added overloads accepting a Supplier to `java.util.logging.Logger`, allowing string concatenation or expensive diagnostic computation to be deferred.

The principle of this lesson: **a Supplier only builds the log message; it does not perform business work or mutate application state.** This is a design rule, not something automatically enforced by the compiler or the `Supplier` interface.

When a Supplier has no side effects, toggling FINE or DEBUG changes only logging cost and output content. It does not alter data, metrics, events, or request outcomes. This lesson focuses on currently supported Java APIs, using `java.util.logging` available since Java 8.

## 1. What Is a Supplier in Lazy Logging?

`Supplier<T>` is a functional interface in `java.util.function` with method `T get()`. For log messages, the common type is `Supplier<String>`: a function taking no parameters and returning a string when invoked.

~~~java
Supplier<String> message = () -> "request completed";
String text = message.get();
~~~

If a Supplier is passed to a logger, the logger can defer calling `get()` until the corresponding level is enabled:

~~~java
Logger logger = Logger.getLogger(OrderService.class.getName());

logger.fine(() -> "orderId=" + orderId + ", state=" + state);
~~~

Overloads accepting a Supplier in `java.util.logging.Logger` include `fine(Supplier<String>)`, `finer(...)`, `finest(...)`, `info(...)`, `warning(...)`, `severe(...)`, and `log(Level, Supplier<String>)`. They have existed since **Java 8**. There is also `log(Level, Throwable, Supplier<String>)` to attach an exception with a lazily created message.

If `FINE` is disabled, the logger does not need to build the message. If `FINE` is enabled, the logger invokes the Supplier to obtain the content. This reduces formatting cost for diagnostic-only messages.

## 2. Eager Logging vs. Lazy Logging

### Eager: Building the String Before the Logger Checks Level

~~~java
logger.fine("state=" + buildDiagnosticState());
~~~

Java evaluates the string concatenation expression before calling `fine(String)`. Even when `FINE` is disabled, `buildDiagnosticState()` still runs and the string is still created.

If the method traverses a large collection, computes heavily, or produces a long text structure, the application has already paid the cost even though the message is not logged.

### Lazy: Deferring Message Construction

~~~java
logger.fine(() -> "state=" + buildDiagnosticState());
~~~

The logger receives the Supplier and only requests the string when the level permits. This is appropriate if `buildDiagnosticState()` only produces diagnostic data, mutates no state, and can be safely skipped.

**A Supplier only defers the function call; it does not turn a side-effecting function into a safe one.** If `buildDiagnosticState()` writes to a database or updates state, placing it inside a lambda is still bad design.

Method references work as well:

~~~java
logger.log(Level.FINER, this::buildDiagnosticMessage);
~~~

The method `buildDiagnosticMessage()` must return `String` and take no arguments. The syntax is shorter, yet must still follow the same rules.

## 3. Why Must a Supplier Have No Side Effects?

Suppose the application needs to increment a processed counter:

~~~java
logger.fine(() -> {
    metrics.incrementProcessed();
    return "processed=" + metrics.processedCount();
});
~~~

This snippet is flawed by design. When `FINE` is disabled, the Supplier is not called and `incrementProcessed()` does not run either. Simply changing logging configuration alters the application's metrics and observable state.

Correct approach:

~~~java
metrics.incrementProcessed(); // Mandatory work, independent of logging.

long processedSnapshot = metrics.processedCount();
logger.fine(() -> "processed=" + processedSnapshot);
~~~

Metric updates occur in the business flow. The Supplier only formats an existing snapshot.

Do not place the following operations inside a Supplier:

- Updating objects, collections, or variables used for business logic.
- Incrementing/decrementing counters, metrics, or emitting mandatory events.
- Writing to databases, sending HTTP requests, publishing messages, or calling external services.
- Reading and deleting files, closing resources, releasing locks, or modifying configuration.
- Generating IDs/tokens that the business flow needs elsewhere.
- Calling methods that can mutate shared state or depend on execution order.

A Supplier may perform **pure computation to build a string**: concatenating immutable values, converting numbers to text, or formatting an existing snapshot. Do not use it as a place to run business logic.

### Side Effects Are Not Always Obvious

A method named `toString()` or `buildMessage()` can still access a database, update a cache, or mutate state if poorly implemented. When putting a method into a lambda, inspect its actual behavior, not just its name.

## 4. A Level Check Is Not a Business Condition

`java.util.logging.Logger` checks its effective level. If the request's level is lower than the enabled threshold, the logging call returns early. Therefore, a Supplier must not be treated as a place to execute required work.

~~~java
logger.setLevel(Level.INFO);

logger.fine(() -> buildDebugMessage()); // FINE disabled: Supplier does not run.
logger.info(() -> buildInfoMessage());  // INFO enabled: Supplier is called.
~~~

Levels can be configured or changed at runtime. If a business update occurs only inside a Supplier, application outcomes will depend on logging configuration — a design flaw very difficult to detect in production.

Do not write:

~~~java
logger.fine(() -> {
    if (shouldPersist()) {
        repository.save(result);
    }
    return "saved";
});
~~~

Perform the decision and persistence operation in the business flow, then log the determined outcome:

~~~java
if (shouldPersist) {
    repository.save(result);
}

logger.fine(() -> "persisted=" + persistedSnapshot);
~~~

Logging levels decide message creation, not whether business work occurs.

## 5. Filters Can Drop Logs After the Supplier Has Run

Do not conflate two separate events:

1. The Supplier was called to build the message.
2. The final log record was published to a Handler or sink.

Per the `Logger` contract, logging checks the level first, then builds the `LogRecord` and invokes `Filter` if present. Thus:

- Level disabled: Supplier is not called per the lazy mechanism.
- Level enabled but Filter rejects: Supplier may have already run, yet the record is not published.
- Level enabled and Filter accepts: record is forwarded to Handlers as configured.

Example:

~~~java
logger.setLevel(Level.FINE);
logger.setFilter(record -> false);

logger.fine(() -> buildDebugMessage());
~~~

Here `FINE` passed the level check. The Supplier is called to build the message; afterward the Filter rejects the record.

Therefore, never write a Supplier assuming “if the lambda ran, the log was definitely recorded”. A Supplier must remain side-effect-free even when a Filter can reject the record. The fact that a Supplier ran is not proof that a business operation completed or that a log reached a sink.

## 6. Capture Snapshots Instead of Reading Mutable Objects

A lambda can capture local variables or object references. Captured local variables must be final or effectively final, yet **the referenced object can still be mutable**.

Safe example:

~~~java
final String requestId = request.getId();
final String statusSnapshot = order.getStatus().name();

logger.fine(() ->
        "requestId=" + requestId + ", status=" + statusSnapshot);
~~~

The Supplier uses only the captured String values; it does not re-read a changing object.

Example requiring caution:

~~~java
logger.fine(() -> "order=" + mutableOrder);
~~~

If another thread modifies `mutableOrder` concurrently, the log content may reflect state at a different point in time. The object's `toString()` method might also be expensive, query data, or have side effects.

For shared state, take a snapshot using appropriate synchronization or immutability before logging. The Supplier should only format that snapshot.

### A Thread-Safe Logger Does Not Automatically Make Your Supplier Thread-Safe

Java documentation describes `Logger` methods as multi-thread safe. That protects the Logger's own logging operations; **it does not automatically make code inside your lambda thread-safe**. If the Supplier reads a mutable collection while another thread updates it, the application still needs snapshots or proper synchronization.

## 7. Do Not Use Suppliers to Perform I/O

Lazy logging is commonly used to avoid expensive string formatting. However, placing I/O inside a Supplier causes latency and system load to vary with log configuration:

~~~java
// Discouraged: when FINE is enabled, this operation may read the database.
logger.fine(() -> repository.loadFullOrder(orderId).toString());
~~~

If data from the database is needed, fetch it in the business flow when truly required; then pass a snapshot to the Supplier:

~~~java
OrderSnapshot snapshot = orderService.loadSnapshot(orderId);

logger.fine(() -> "order=" + snapshot);
~~~

This example assumes `OrderSnapshot` is an application-defined type with a safe string representation. If the snapshot is created solely for logging, weigh its cost before loading it.

A Supplier may perform relatively heavy CPU computation if it is diagnostic work safely skipped when the level is disabled, mutates no state, and causes no business errors. Still, bound data sizes and avoid holding resources for long.

## 8. Counters, Metrics, and Random Values

### Business Counters

~~~java
// Wrong: counter depends on log level.
logger.fine(() -> "processed=" + processedCounter.incrementAndGet());
~~~

Correct way:

~~~java
long current = processedCounter.incrementAndGet();
logger.fine(() -> "processed=" + current);
~~~

The counter increments in the business flow; the Supplier only reads the existing value.

### Observability Metrics

~~~java
metrics.increment("cache.miss");
logger.fine(() -> "cache miss; size=" + cacheSizeSnapshot);
~~~

If a metric counts how often code takes a branch, update it independently of logging. Do not use a Supplier as a metric collection mechanism.

### Random Values or IDs

~~~java
// Discouraged if this ID is also needed elsewhere.
logger.fine(() -> "traceId=" + UUID.randomUUID());
~~~

If an ID must be tied to a request, generate it once in the request flow and capture it. Do not let toggling logs decide whether an ID is generated.

## 9. The Supplier Contract and Limits of Relying on Call Count

`Supplier<T>` is an interface supplying results via `get()`. Its Javadoc explicitly states **there is no requirement that a new or distinct result be returned each time it is invoked**. This interface is not a synchronization tool, does not enforce purity, and does not guarantee application side effects execute an exact number of times.

With `java.util.logging.Logger`:

- Overloads accepting Supplier have existed since Java 8.
- Logger invokes the Supplier to build the message when the corresponding level is enabled.
- Levels can be configured or changed.
- Filters can reject records after the level is accepted.
- The Supplier interface does not require each `get()` call to return a fresh result.

Therefore, write Suppliers so that calling or not calling them never affects business state. Pure formatting can be called without impact; a data update command cannot.

Do not rely on how many times a Supplier is called as part of application logic. To verify lazy behavior in unit tests, a dedicated test counter may be used, but never turn that counter into a production metric.

## 10. Choosing the Right Overload in `java.util.logging`

Current overloads:

~~~java
Logger logger = Logger.getLogger(MyService.class.getName());

logger.fine(() -> buildFineMessage());
logger.finer(() -> buildFinerMessage());
logger.finest(() -> buildFinestMessage());

logger.log(Level.CONFIG, () -> buildConfigMessage());
logger.log(Level.INFO, () -> buildInfoMessage());
logger.log(Level.WARNING, () -> buildWarningMessage());
~~~

Choose the level by operational meaning. Do not use `SEVERE` just to force a Supplier to run.

When logging an exception alongside a lazy message, Java 8 provides the overload:

~~~java
logger.log(Level.WARNING, exception,
        () -> "failed to load orderId=" + orderIdSnapshot);
~~~

The Throwable is stored separately in `LogRecord` so Formatters can process the stack trace. There is no need to concatenate stack traces into a string inside the Supplier when the logger already has an overload storing the Throwable.

### Cheap Messages vs. Expensive Messages

For a constant string:

~~~java
logger.fine("cache lookup started");
~~~

No need to create a Supplier for every small message. Use a Supplier when message construction has notable cost and can be skipped if the level is disabled.

JUL also has message template overloads:

~~~java
logger.log(Level.FINE, "orderId={0}, status={1}",
        new Object[] {orderId, status});
~~~

JUL typically uses `MessageFormat`-style rules with `{0}`, `{1}` placeholders. Do not confuse `{}` syntax from some other logging frameworks with JUL placeholders.

## 11. `isLoggable` and Manual Checks

`Logger.isLoggable(Level)` indicates whether a level is permitted by the logger according to its effective configuration:

~~~java
if (logger.isLoggable(Level.FINE)) {
    String detail = buildDiagnosticMessage();
    logger.fine(detail);
}
~~~

This is helpful when complex preparation is reused across multiple log statements. If only one message needs to be built, the Supplier overload is usually shorter and clearer:

~~~java
logger.fine(() -> buildDiagnosticMessage());
~~~

Do not place side effects inside an `isLoggable` branch and treat the level check as business logic. If configuration changes between the check and the write, the message may have been built while the final record is still dropped. For pure computation, this is merely extra cost; for side effects, it is a design bug.

## 12. Exceptions Inside a Supplier

`Logger`'s Supplier returns `String` and declares no checked exceptions. Do not put I/O operations that can throw `IOException` inside a lambda and use it as business error handling.

~~~java
// Discouraged: a logging call becomes the trigger for reading a file.
logger.fine(() -> readDiagnosticFile(path));
~~~

Reading files requires its own error policy, timeouts, and resource closing. Perform it in the business flow if genuinely needed, then pass a safe result to the Supplier for formatting.

If the message builder can throw unchecked exceptions, ensure those are truly formatting errors the application accepts. Do not use a Supplier to swallow errors and return a fake string that makes logs lie.

## 13. Complete Java Program: Testing Lazy Evaluation and Filter

Create file **`LazyLoggingSupplierDemo.java`**. The program uses `java.util.logging` and an in-memory Handler to observe results without writing logs to the console. It demonstrates three scenarios:

1. Level `FINE` disabled: Supplier is not called.
2. Level `FINE` enabled but Filter rejects record: Supplier still ran, yet the record is not captured.
3. Level `INFO` enabled and Filter removed: Supplier runs, message is captured.

`AtomicInteger` inside the Supplier in this program is **test instrumentation only** to count invocations. This is not a production code pattern; Suppliers in applications should only format snapshots and not increment counters.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Filter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public final class LazyLoggingSupplierDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final class MemoryHandler extends Handler {
        private final List<String> messages = new ArrayList<>();

        @Override
        public synchronized void publish(LogRecord record) {
            if (isLoggable(record)) {
                messages.add(record.getLevel().getName() + ": " + record.getMessage());
            }
        }

        @Override public void flush() {}
        @Override public void close() {}

        synchronized List<String> messages() {
            return new ArrayList<>(messages);
        }
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger("demo.lazy.supplier");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        MemoryHandler handler = new MemoryHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger supplierCalls = new AtomicInteger();

        boolean fineDisabled = !logger.isLoggable(Level.FINE);
        System.out.println("FINE enabled: " + !fineDisabled);
        logger.fine(() -> {
            supplierCalls.incrementAndGet(); // Test instrumentation only.
            return "debug details";
        });
        System.out.println("supplier calls after disabled FINE: " + supplierCalls.get());
        check(fineDisabled && supplierCalls.get() == 0, "disabled level is lazy");

        logger.setLevel(Level.FINE);
        Filter rejectFine = record -> record.getLevel() != Level.FINE;
        logger.setFilter(rejectFine);
        boolean fineEnabledBeforeFilter = logger.isLoggable(Level.FINE);
        System.out.println("FINE enabled before filter: " + fineEnabledBeforeFilter);
        logger.fine(() -> {
            supplierCalls.incrementAndGet(); // Test instrumentation only.
            return "filtered debug details";
        });
        System.out.println("supplier calls after filtered FINE: " + supplierCalls.get());
        System.out.println("captured after filtered FINE: " + handler.messages());
        check(fineEnabledBeforeFilter, "FINE passes level gate");
        check(supplierCalls.get() == 1, "supplier runs before filter");
        check(handler.messages().isEmpty(), "filter rejects record");

        logger.setFilter(null);
        logger.setLevel(Level.INFO);
        final String requestId = "req-42";
        final String status = "READY";
        logger.info(() -> {
            supplierCalls.incrementAndGet(); // Test instrumentation only.
            return "requestId=" + requestId + ", status=" + status;
        });

        System.out.println("supplier calls after INFO: " + supplierCalls.get());
        System.out.println("captured records: " + handler.messages());
        check(supplierCalls.get() == 2, "enabled level invokes supplier");
        check(handler.messages().equals(Collections.singletonList(
                "INFO: requestId=req-42, status=READY")), "published message");

        logger.removeHandler(handler);
        handler.close();
        System.out.println("all checks passed");
    }
}
~~~

Compile and run on JDK 17:

~~~bash
javac --release 17 -encoding UTF-8 LazyLoggingSupplierDemo.java
java LazyLoggingSupplierDemo
~~~

**Full verified stdout:**

~~~text
FINE enabled: false
supplier calls after disabled FINE: 0
FINE enabled before filter: true
supplier calls after filtered FINE: 1
captured after filtered FINE: []
supplier calls after INFO: 2
captured records: [INFO: requestId=req-42, status=READY]
all checks passed
~~~

### Result Analysis

- When `FINE` is disabled, the logger skips the logging request and the test counter stays at 0.
- When `FINE` is enabled, the Supplier runs. The Filter then rejects the record so the captured list stays empty.
- When `INFO` is enabled and the Filter is removed, the Supplier runs and the Handler receives the `INFO` message.
- Six `check` assertions verify the level gate, Supplier execution before Filter, and the final message.
- The line `all checks passed` appears only when every check succeeds.

The program uses a side effect inside the Supplier **only to measure lazy behavior**. In real application code, remove this counter and use a pure Supplier such as `() -> "requestId=" + requestId`.

## 14. Common Mistakes

| Mistake | Why it is wrong | Correct practice |
| --- | --- | --- |
| Incrementing metrics inside a Supplier | Metrics disappear when log level is off | Increment metrics outside logging |
| Updating DB in a Supplier | Data changes with log configuration | Perform business work separately |
| Sending HTTP / publishing events from a Supplier | Logging causes I/O and side effects | Send events in the business flow |
| Generating request-required IDs in a Supplier | ID may not be generated when level is off | Generate ID once then capture it |
| Assuming Supplier always runs | Level can be disabled | Never depend on Supplier for business work |
| Assuming Supplier running means log definitely appeared | Filter can drop record after level check | Separate message creation from publishing |
| Putting an expensive function with side effects into a lambda | Lazy does not make it pure | Move side effects outside |
| Capturing a mutable object and calling toString | Can observe inconsistent state | Capture immutable snapshots |
| Using a shared counter in a Supplier | Race/side effect | Update counters independently |
| Thinking thread-safe Logger makes lambda thread-safe | Supplier code is application-controlled | Synchronize/snapshot state |
| Building strings eagerly before calling logger | Still burns CPU/RAM when level is off | Pass a Supplier |
| Using Supplier for every constant string | Unnecessary complexity | Use direct Strings for cheap messages |
| Using isLoggable as a business condition | Log config is not a business rule | Use explicit business conditions |
| Reading files/network in a Supplier | Latency and I/O errors depend on log level | Read in business flow, log snapshot |
| Swallowing exceptions in a Supplier | Logs may report false state | Handle errors per real policy |
| Relying on how many times Supplier is called | Not a business contract | Keep Supplier side-effect-free, ignore call count |
| Treating Filter and level gate as the same | Filter runs after level check | Understand logging pipeline order |
| Mixing placeholder syntax from other frameworks | JUL uses MessageFormat-style parameters | Use `{0}`, `{1}` with JUL |

## 15. Self-Study Exercises with Answers

### Exercise 1 — Level FINE Disabled

`logger.fine(() -> buildMessage())` is called when FINE is disabled. Does `buildMessage()` run?

**Answer:** No, per the lazy Supplier contract of `java.util.logging.Logger`. Therefore, do not put business work inside that method.

### Exercise 2 — Metric Inside Supplier

Is `logger.fine(() -> { counter.incrementAndGet(); return "count"; })` safe?

**Answer:** No. When FINE is disabled, the counter does not increment. Increment the counter independently and capture the value to build the message.

### Exercise 3 — Filter Rejection

Logger level FINE is enabled, yet Filter returns false. Might the Supplier have already run?

**Answer:** Yes. The Logger checks the level first, then creates the record and applies the Filter. The Supplier may have built the message before the Filter discarded the record.

### Exercise 4 — Capturing a Snapshot

An Order object can be updated by another thread. How do you log consistent state?

**Answer:** Extract the values to log into an immutable/synchronized snapshot beforehand, then have the Supplier format only that snapshot.

### Exercise 5 — Eager vs. Lazy

What is the difference between `logger.fine("state=" + buildState())` and `logger.fine(() -> "state=" + buildState())`?

**Answer:** The first calls `buildState()` before entering the logger; the second defers message creation until the level permits. Both should call only side-effect-free functions.

### Exercise 6 — Work That Must Happen Once

An application must record a mandatory audit event. Can `auditPublisher.publish(event)` be called inside an INFO Supplier?

**Answer:** No. Publish the event outside the Supplier; logging should only record the result or the event ID.

### Exercise 7 — Thread-Safe Logger

Logger is documented as multi-thread safe. Can you capture a mutable HashMap being updated inside a Supplier?

**Answer:** Not safely by default. Logger thread-safety does not cover application-captured data and code; use a snapshot, immutable map, or synchronization.

### Exercise 8 — Is a Supplier Needed for Every Log?

The message is just `"cache miss"`, with no significant computation. Is a lambda required?

**Answer:** No. `logger.fine("cache miss")` is clear and sufficient. Suppliers are useful when message construction has avoidable cost.

### Exercise 9 — Exception in Message Builder

A log-building method needs to read a file and can throw IOException. Should file reading go inside the Supplier?

**Answer:** No. Separate file reading, resource closing, and IOException handling into an explicit flow; the Supplier should only format the obtained result.

### Exercise 10 — Measuring Supplier Invocation Count

To verify lazy behavior in tests, can a counter be used inside a Supplier?

**Answer:** Test instrumentation can be used in an isolated test program like the demo; do not use that counter as a production business metric. Measure performance with proper benchmarks.

## 16. Code Review Checklist

- [ ] Does the Supplier only build the log string, without updating business state?
- [ ] Are there no DB writes, HTTP calls, event publishing, or file mutations inside the lambda?
- [ ] Are required counters and metrics updated independently of log levels?
- [ ] Are business IDs/tokens generated in the main flow, independent of the Supplier?
- [ ] Do expensive messages genuinely need lazy evaluation?
- [ ] Can cheap/constant messages use direct Strings?
- [ ] Does the lambda capture immutable values or consistent snapshots?
- [ ] Is logic free of dependencies on how many times the Supplier is invoked?
- [ ] Is it understood that level checks and Filters are two separate steps?
- [ ] Are you avoiding confusing “Supplier ran” with “log record was published”?
- [ ] Is Logger thread-safety not mistaken for captured-state thread-safety?
- [ ] Is the message builder free of side effects and unlikely to fail requests via auxiliary errors?
- [ ] Are Throwables passed via the proper overload instead of manually formatting stack traces?
- [ ] Are Java 8+ APIs used properly if the project targets Java 8?
- [ ] Have demos, stdout, and lazy behavior been tested?

**Conclusion:** Suppliers allow Java logging to defer message construction until the level permits, yet for that very reason a Supplier **must not own business work**. Keep lambdas pure and based on immutable snapshots so toggling logs affects only diagnostic cost and log content. Also remember that a Filter can drop a record after the Supplier has run; thus “the Supplier was called” does not mean “the log was recorded”.

### Currently Supported Official Documentation

- [`Logger` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html): Supplier overloads since Java 8, level checks, Filter, and logging methods.
- [`Logger` — Java SE 8](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Logger.html): confirms Supplier overloads were available in Java 8.
- [`Supplier<T>` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html): functional interface and `get()` contract.
- [`Filter` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Filter.html): filtering `LogRecord` before publishing.
- [`LogRecord` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html): record representation passed to Handler.