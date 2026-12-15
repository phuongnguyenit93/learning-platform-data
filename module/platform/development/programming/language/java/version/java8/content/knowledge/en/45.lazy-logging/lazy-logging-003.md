# Avoiding Expensive Message Computation When Logging Is Disabled in Java

## 1. Problem: Logs Are Not Emitted, Yet the Application Still Burns CPU

Lazy logging is a way to construct messages or compute log data **only when the corresponding log level is actually enabled**. The issue typically arises in debug/trace calls with arguments requiring computation: serializing large objects, building JSON, creating stack traces, iterating collections, reading complex state, computing checksums, or calling a CPU-heavy function.

Example:

```java
logger.debug("Request snapshot: " + renderLargeRequest(request));
```

Even when DEBUG is disabled, Java still evaluates the argument expression **before calling** `debug`. Thus `renderLargeRequest(request)` still runs and the string is still created. The logging framework only decides to discard the record after receiving the call.

This cost can be significant on a hot path:

- Creating many temporary objects and increasing garbage collection pressure.
- Iterating collections or converting objects to JSON even when no one reads the output.
- Building long strings, calling `String.format`, or concatenating strings across multiple layers.
- Computing diagnostic information such as cache state, query plans, or payload summaries.
- Creating an exception solely to capture a stack trace, even when the log level is disabled.
- Calling helper code with I/O or side effects just to include the result in a log.

**Goal:** keep logs useful when enabled while doing no expensive work when logging is disabled.

## 2. Java Evaluates Arguments Before Calling a Method

This is a Java language rule, not specific to logging:

```java
logger.debug("value = {}", calculateExpensiveValue());
```

Conceptual order:

1. Java evaluates the receiver `logger`.
2. Java evaluates the arguments from left to right, including the call `calculateExpensiveValue()`.
3. Only after obtaining all arguments does Java call `debug(...)`.
4. The logging API/framework checks the level and filters, and decides whether to create/write the record.

Therefore, parameterized logging **does not automatically make argument evaluation lazy**. It typically defers message formatting, yet the passed values have already been computed.

This is the most important distinction in this topic:

| Work | Parameterized logging when level is disabled |
| --- | --- |
| Building the final formatted string | Usually deferred |
| Calling argument-producing functions | **Still runs immediately** |
| Creating objects passed as arguments | **Still runs immediately** |
| String concatenation before the call | **Still runs immediately** |
| Supplier with proper lazy API | Can be skipped |
| Code inside `if (isDebugEnabled())` | Does not run when condition is false |

Do not just look at `{}` syntax and conclude everything is lazy. Ask explicitly **when arguments are computed** and **when the message is formatted**.

## 3. Concatenation and Formatting Before the Call: Easy Ways to Waste Work

### 3.1. String Concatenation Always Builds the Result Before Calling Logger

```java
logger.debug("User=" + user.getId()
    + ", profile=" + expensiveProfileSummary(user));
```

The final string is built before `debug` is invoked. If DEBUG is disabled, the logger drops the message, yet CPU and allocation have already occurred.

Similarly:

```java
logger.debug(String.format(
    "User=%s, profile=%s",
    user.getId(),
    expensiveProfileSummary(user)));
```

`String.format` must execute before the logger call. Having the logger discard the record afterward does not refund the formatting cost.

### 3.2. Do Not Create Exceptions Just for Stack Traces on Disabled Logs

```java
logger.trace("Current call site: " + new Exception("trace"));
```

The `new Exception(...)` expression executes before the logger call; creating an exception can capture a stack trace and incur cost. If a diagnostic stack trace is needed at TRACE, create it only when TRACE is actually enabled or use an appropriate API accepting an existing exception.

### 3.3. An Expensive Helper Still Runs If Called in an Argument

```java
logger.debug("Cache state: {}", cache.dumpAllEntries());
```

Even if the framework defers `{}` formatting, `dumpAllEntries()` is still called. If the helper traverses the entire cache or builds a data copy, that is precisely the cost to avoid.

**Rule:** do not place expensive calls, side effects, or large object allocations directly in logging arguments unless the API has a documented Supplier overload.

## 4. Parameterized Logging: Good for Formatting, Insufficient for Computation

Popular libraries support message templates:

```java
logger.debug("Order {} changed to {}", orderId, newStatus);
```

This is usually better than concatenation because the framework can skip formatting when the level is disabled, avoiding creating the final string. It also helps the logging API separate templates from data and handle placeholders consistently.

However, if you write:

```java
logger.debug("Order {} snapshot {}", orderId,
    buildExpensiveSnapshot(order));
```

then `buildExpensiveSnapshot(order)` still runs before the call. Parameterized logging provides **lazy formatting**, not necessarily **lazy argument computation**.

### 4.1. When Arguments Are Cheap, Parameterized Logging Is a Good Choice

```java
logger.debug("Loaded {} records for tenant {}", count, tenantId);
```

If `count` and `tenantId` are already available, these primitives/Strings/references are usually cheap to pass. There is no need to wrap every log in `isDebugEnabled()`; redundant guards make code longer and add branch checks with no clear benefit.

### 4.2. When Arguments Are Expensive, a Guard or Supplier Is Needed

```java
if (logger.isDebugEnabled()) {
    logger.debug("Request snapshot: {}",
        buildExpensiveSnapshot(request));
}
```

The guard ensures the helper is only called when the logger reports DEBUG is enabled at check time. If the helper is expensive, this is a simple and clear pattern, especially with logging APIs that lack a Supplier overload.

**Note:** logger state can change between the check and the write. A guard is not a configuration lock; it is a decision at check time. In practice this is usually acceptable. If the log level is disabled right after the guard returns true, the computation may still happen.

## 5. Guards with isDebugEnabled / isTraceEnabled

Many logging facades provide level-checking methods:

- SLF4J: `isTraceEnabled()`, `isDebugEnabled()`, `isInfoEnabled()`, and corresponding levels.
- Log4j 2: methods `isTraceEnabled()`, `isDebugEnabled()`, etc.
- Java Util Logging (JUL): `logger.isLoggable(Level.FINE)` or `Level.FINER`/`FINEST`.

Pattern:

```java
if (logger.isDebugEnabled()) {
    String diagnostic = buildDiagnosticSnapshot(state);
    logger.debug("State: {}", diagnostic);
}
```

If DEBUG is disabled, neither `buildDiagnosticSnapshot` nor string construction runs.

### 5.1. Guard Only the Truly Expensive Part

Do not wrap all logging:

```java
logger.debug("Request id={}, status={}", requestId, status);

if (logger.isDebugEnabled()) {
    logger.debug("Full request={}", serializeEntireRequest(request));
}
```

The first two arguments are already available and cheap; only serializing the full request needs a guard. This keeps the code readable and avoids unnecessary repeated level checks.

### 5.2. Guards Do Not Replace Parameterized Logging

Inside a guard, still use placeholders:

```java
if (logger.isDebugEnabled()) {
    logger.debug("Payload: {}", expensivePayloadSummary(payload));
}
```

There is no need to concatenate strings after guarding. Parameterized logging still brings consistent formatting, Throwable handling per framework rules, and avoids eager formatting if a logger/handler drops the record due to another filter.

### 5.3. JUL Uses isLoggable(Level)

JUL does not name DEBUG/TRACE the same way SLF4J does. Commonly used levels:

| JUL level | General meaning |
| --- | --- |
| `SEVERE` | Severe error |
| `WARNING` | Warning |
| `INFO` | Informational |
| `CONFIG` | Configuration |
| `FINE` | Debug |
| `FINER` | More detailed |
| `FINEST` | Trace / deep detail |

Example:

```java
if (logger.isLoggable(Level.FINE)) {
    logger.fine("Snapshot: " + buildSnapshot(state));
}
```

JUL levels have severity ordering; logger/handler levels decide whether a record is processed. Do not assume `FINE` always maps identically to DEBUG across all frameworks; mapping must be configured in the application.

## 6. Java Util Logging Supplier API Since Java 8

Java 8 added overloads accepting `Supplier<String>` in `java.util.logging.Logger`, for example:

- `logger.log(Level level, Supplier<String> msgSupplier)`
- `logger.fine(Supplier<String> msgSupplier)`
- `logger.finer(Supplier<String> msgSupplier)`
- `logger.finest(Supplier<String> msgSupplier)`

The Supplier is only invoked when the logger determines the corresponding level is loggable. Thus, the message-building expression can be deferred without manually writing a guard.

```java
logger.log(Level.FINE, () ->
    "Request snapshot: " + buildExpensiveSnapshot(request));
```

When FINE is disabled, the logger does not need to call the Supplier so `buildExpensiveSnapshot` does not run. When FINE is enabled and the record is accepted by the logger, the Supplier is used to obtain the message content.

### 6.1. Supplier vs. Pre-Built String Example

```java
// Eager: function runs immediately before calling log.
logger.fine("snapshot=" + buildSnapshot(state));

// Lazy via JUL's Supplier API.
logger.fine(() -> "snapshot=" + buildSnapshot(state));
```

The difference lies in the overload invoked: the second line passes a lambda compatible with `Supplier<String>`, rather than passing an already created String.

### 6.2. Supplier Only Defers What Is Inside It

```java
String header = buildExpensiveHeader(request); // still runs immediately

logger.log(Level.FINE, () ->
    header + buildExpensiveBody(request));
```

If FINE is disabled, `buildExpensiveHeader` still ran. Put **all expensive work** inside the Supplier if you want to defer all of it:

```java
logger.log(Level.FINE, () ->
    buildExpensiveHeader(request) + buildExpensiveBody(request));
```

### 6.3. Supplier Does Not Make Logging Asynchronous

`Logger.log(Level, Supplier<String>)` defers message creation until the logger needs it; by itself it does not mean the message is computed on a background thread. The Supplier is usually invoked synchronously during logging. Do not put network I/O, DB queries, or long business work inside a Supplier.

### 6.4. JUL Checks Logger Level/Filter Before Supplier; Handler Can Have Its Own Filter

JUL decides `isLoggable(level)` on the logger before calling the Supplier. Afterward the record is passed to handlers. If the logger allows FINE but every handler is set to INFO, the Supplier can still run before handlers drop the record. To achieve expected savings, configure logger levels/filters consistently with handlers and understand the record pipeline.

This is an important operational detail: “no line in the log file” does not necessarily mean “the logger skipped the Supplier”.

## 7. SLF4J: Parameterized Logging and Supplier in Fluent API

### 7.1. Traditional Parameterized Logging

With SLF4J:

```java
logger.debug("User {} changed status to {}", userId, status);
```

This is a good way to avoid creating formatted strings when DEBUG is disabled. However:

```java
logger.debug("Snapshot for user {}: {}", userId,
    buildExpensiveSnapshot(userId));
```

`buildExpensiveSnapshot` is still called immediately. This is Java's argument evaluation rule, independent of SLF4J version.

With SLF4J 1.x, the portable way to avoid expensive computation is a guard:

```java
if (logger.isDebugEnabled()) {
    logger.debug("Snapshot for user {}: {}",
        userId, buildExpensiveSnapshot(userId));
}
```

No library upgrade is needed just to use a guard; this is a clear, long-supported pattern.

### 7.2. SLF4J 2.x Fluent API Accepting Supplier

SLF4J 2.x adds a fluent logging API that can pass a Supplier for messages/arguments:

```java
logger.atDebug()
    .addArgument(() -> buildExpensiveSnapshot(userId))
    .log("Snapshot for user {}: {}");
```

When DEBUG is disabled, the builder behaves as a no-op for normal logging and the Supplier argument does not need to be evaluated. When enabled, the backend obtains the Supplier's value to complete the event.

You can also defer the entire message:

```java
logger.atDebug()
    .setMessage(() -> buildExpensiveMessage(request))
    .log();
```

This is an **SLF4J 2.x** API; do not copy it into a project using SLF4J 1.7.x. Verify compatible `slf4j-api` and backend versions. If a project must run across multiple facades/backends or inconsistent versions, an `isDebugEnabled()` guard remains an easily portable choice.

### 7.3. Supplier Does Not Automatically Make Every Argument Lazy

```java
logger.atDebug()
    .addArgument(expensiveValue()) // Eager: evaluated before addArgument
    .log("Value {}");
```

This line still evaluates `expensiveValue()` immediately. You must pass a **lambda/Supplier**:

```java
logger.atDebug()
    .addArgument(() -> expensiveValue())
    .log("Value {}");
```

Do not confuse the overload accepting `Object` with the overload accepting `Supplier`. It is the same distinction between an already-computed value and a function that computes the value when requested.

## 8. Log4j 2: Supplier for Expensive Messages

Log4j 2 provides overloads accepting `Supplier`/`MessageSupplier` in current logging APIs. Conceptual example:

```java
logger.debug(() -> "Request snapshot: "
    + buildExpensiveSnapshot(request));
```

Supplier messages allow the framework to check the level before retrieving the message. With parameterized overloads, passing pre-computed values is still eager:

```java
logger.debug("Snapshot {}", buildExpensiveSnapshot(request));
```

Verify the exact signatures in the project's `log4j-api` version, especially when using `MessageSupplier`, `Supplier<?>`, or varargs overloads. Do not rely on an example for another version without running compilation tests.

### 8.1. Supplier Should Only Build Diagnostic Content

```java
logger.debug(() -> renderState(state));
```

A Supplier should do safe reading/formatting work. Avoid:

```java
logger.debug(() -> {
    database.updateSomething(); // Wrong: side effect in log
    return "updated";
});
```

If DEBUG is disabled, the side effect may not run; when DEBUG is enabled, it runs. Thus **toggling logging changes business behavior**. Suppliers must be side-effect-free and must not contain business decisions.

## 9. Which Approach to Choose? Decision Table

| Situation | Appropriate approach | Why |
| --- | --- | --- |
| Arguments already available, cheap | Parameterized logging | Defers formatting, concise code |
| Argument needs a CPU-heavy helper | `isDebugEnabled()` guard | Calls helper only when level is enabled |
| JUL Java 8+ and expensive message creation | `Logger.log(Level, Supplier<String>)` | Supplier is deferred |
| SLF4J 2.x | Fluent API `addArgument(Supplier)` / `setMessage(Supplier)` | Explicit Supplier |
| Log4j 2 with Supplier overload | Supplier message matching API version | Defers message creation |
| Project with multiple backends/versions | Guard + parameterized logging | Easy compatibility |
| Short, cheap string concatenation only | Can use parameterized logging | Avoids eager formatting |
| Building JSON/stack trace/large object graph | Guard or Supplier | Avoids CPU/allocation |
| Helper has side effects | Do not call helper from logging | Logging must not drive business logic |
| Log contains sensitive data | Redact before logging | Lazy does not replace security |

There is no reason to wrap every log statement in a guard. Focus on genuinely expensive computations and very frequently executed code paths.

## 10. Guard vs. Supplier: Trade-Offs

### 10.1. Guard Fits Complex Helpers or Multiple Expensive Arguments

```java
if (logger.isDebugEnabled()) {
    String json = objectMapper.writeValueAsString(request);
    String metrics = buildDetailedMetrics(request);
    logger.debug("request={}, metrics={}", json, metrics);
}
```

A guard groups all needed work into one block, is easy to read, and does not require a Supplier API. It is a good choice when multiple steps or multiple values are shared by a single log statement.

### 10.2. Supplier Fits an Independent Message Expression

```java
logger.log(Level.FINE, () -> describeState(state));
```

Concise syntax, directly expressing “build message when needed”. With JUL, this is standard Java 8 API; no need to write `if` manually.

### 10.3. Both Guard and Supplier Have Small Costs

A level check or creating a lambda has a cost. The JVM often optimizes non-capturing lambdas; capturing lambdas may allocate objects depending on runtime/JIT and context. Never assume Supplier is strictly free. Still, in most cases this cost is far smaller than serializing a large object or creating a stack trace. For ultra-sensitive hot paths, benchmark with JMH on realistic workloads.

### 10.4. Do Not Call isDebugEnabled Repeatedly Without Reason

```java
if (logger.isDebugEnabled()) {
    logger.debug("A={}", expensiveA());
    logger.debug("B={}", expensiveB());
    logger.debug("C={}", expensiveC());
}
```

One guard can enclose multiple expressions at the same level. No need to check three times without reason. However, avoid making a guard block too wide, mixing business code with logging.

## 11. Expensive Operations Often Hidden in Logs

### 11.1. Serializing Objects to JSON/XML

```java
logger.debug("payload={}", objectMapper.writeValueAsString(payload));
```

Serialization can deeply traverse an object graph, process annotations/custom serializers, allocate buffers, and format strings. Guard or use a Supplier API if needed.

### 11.2. Building Collection Snapshots

```java
logger.trace("cache={}", new HashMap<>(cache));
```

Copying a large map is not free; if the cache is concurrent, copying may also incur synchronization overhead or have specific snapshot semantics. Only do this when TRACE is enabled.

### 11.3. Building Strings from Streams/Collectors

```java
logger.debug("IDs={}", ids.stream()
    .map(String::valueOf)
    .collect(Collectors.joining(",")));
```

The entire pipeline and joining run before the logger receives the result. Use a guard or Supplier.

### 11.4. Computing Checksums, Hashes, Diffs

```java
logger.debug("Payload hash={}", calculateSha256(payload));
```

Hashing a large payload can consume significant CPU. If the hash is also used for real logic, compute it once in the business flow and reuse it; if it is only for logging, defer it with a guard/Supplier.

### 11.5. Calling Expensive or Side-Effecting toString

`logger.debug("object={}", object)` can cause the framework to call `toString()` when formatting the event. This is usually desirable because formatting can be deferred; however, if `toString()` queries a database, traverses a huge object graph, or has side effects, redesign `toString()` and create a separate diagnostic summary.

Do not write `logger.debug("object=" + object)` if you want to defer `toString()`; string concatenation invokes `toString()` before the logger.

### 11.6. Creating Exceptions for Logging

If an exception was already thrown, pass the exception into the appropriate logging API so the framework records the stack trace. Do not create a new exception solely to capture a stack trace at a log level that may be disabled:

```java
if (logger.isTraceEnabled()) {
    logger.trace("Call path", new Exception("diagnostic"));
}
```

Stack traces have a cost; collect them only when genuinely needed. Do not replace a business exception with a log-only exception.

## 12. Suppliers and Lambdas: Rules to Remember

### 12.1. A Lambda Does Not Execute When Created

```java
Supplier<String> message = () -> buildMessage(state);
```

This line creates a Supplier/lambda object (which may be optimized by the JVM), yet **does not call `buildMessage`**. The method runs only when someone calls `message.get()`.

### 12.2. Calling .get() Before the Logger Defeats Lazy Behavior

```java
Supplier<String> supplier = () -> buildMessage(state);
logger.log(Level.FINE, supplier.get()); // Eager: get() runs before log
```

You must pass the Supplier to the overload accepting a Supplier:

```java
logger.log(Level.FINE, supplier);
```

Do not convert the Supplier into a String before calling the logger.

### 12.3. Capturing Variables and Mutable Values

Java lambdas only capture `final` or effectively final local variables. If capturing a reference to a mutable object, the Supplier may read **the state at the time it is invoked**, not necessarily the state when the lambda was created.

```java
Supplier<String> message = () -> "state=" + state.getStatus();
logger.log(Level.FINE, message);
```

If the object changes between creating the Supplier and the logger evaluating it, the message may reflect the new state. With synchronous logging, this window is usually short; with async APIs or queued appenders, evaluation timing can depend on the framework. If you need a point-in-time snapshot, capture immutable/cheap data beforehand or create a snapshot inside a guard when the level is enabled.

### 12.4. Do Not Retain Large Requests in a Supplier Longer Than Necessary

A Supplier capturing a request, response, or large object graph can keep that reference alive longer if placed into an asynchronous queue. Using a Supplier does not release the object automatically; it is only released once the event is processed/discarded and references are no longer held.

With async logging, check the framework's contract on when Suppliers are evaluated and how events are copied. Do not assume every backend evaluates the Supplier immediately at the call site.

### 12.5. Suppliers Should Not Throw Business Exceptions

```java
logger.debug(() -> loadRemoteConfiguration());
```

If the helper throws a runtime exception, the logging call can cause the business flow to fail even though the intent was only to log. Do not let a Supplier call a service that can fail. Build summaries from already-available data, handle diagnostic errors intentionally inside the Supplier, or omit optional log details if they cannot be built safely.

## 13. Security and Correctness of Logs

Lazy logging is a performance optimization, not a security measure. The following rules are still required:

- **Redact sensitive data:** passwords, access tokens, session cookies, private keys, personal data, and confidential payloads.
- Do not serialize entire requests/responses if only a few safe fields are needed.
- Do not include raw SQL parameters or Authorization headers in DEBUG by default.
- Limit summary lengths to prevent log injection or log flooding.
- Do not perform side effects inside a Supplier.
- Do not let disabled logging change business results.
- Do not log full stack traces on every request if only an error code/correlation ID is needed.
- In multi-tenant services, ensure summaries never leak another tenant's data.

Example of a safer helper:

```java
if (logger.isDebugEnabled()) {
    logger.debug("Request id={}, bodyLength={}",
        requestId, request.getBodyLength());
}
```

Log only safe identifiers and payload length instead of payload content. If details are needed, build a redacted and size-bounded summary.

## 14. Standalone Java 8 Program: Measuring How Many Times Supplier/Argument Is Evaluated

The example below uses **Java Util Logging (JUL)** built into the JDK, requiring no external dependencies. A small handler simply counts received records, avoiding environment-dependent timestamps/formatting.

The program compares:

1. String concatenation when FINE is disabled.
2. Parameterized logging with an evaluated argument when FINE is disabled.
3. Supplier message when FINE is disabled.
4. `isLoggable` guard when FINE is disabled.
5. The same four approaches when FINE is enabled.

Create file **LazyLoggingDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LazyLoggingDemo {
    static final class CountingHandler extends Handler {
        private final List<String> messages = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                messages.add(record.getMessage());
            }
        }

        @Override
        public void flush() {
        }

        @Override
        public void close() {
        }

        int size() {
            return messages.size();
        }
    }

    private static String expensiveMessage(AtomicInteger calls) {
        int number = calls.incrementAndGet();
        return "computed-" + number;
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger("demo.lazy.logging");
        logger.setUseParentHandlers(false);
        logger.setFilter(null);

        for (Handler existing : logger.getHandlers()) {
            logger.removeHandler(existing);
        }

        CountingHandler handler = new CountingHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger calls = new AtomicInteger();
        try {
            logger.setLevel(Level.OFF);

            logger.fine("concat=" + expensiveMessage(calls));
            logger.log(Level.FINE, "parameter={0}",
                expensiveMessage(calls));
            logger.log(Level.FINE,
                () -> "supplier=" + expensiveMessage(calls));

            if (logger.isLoggable(Level.FINE)) {
                logger.fine("guard=" + expensiveMessage(calls));
            }

            System.out.println("Disabled level expensive computations: "
                + calls.get());
            System.out.println("Disabled level emitted records: "
                + handler.size());

            logger.setLevel(Level.FINE);

            logger.fine("concat=" + expensiveMessage(calls));
            logger.log(Level.FINE, "parameter={0}",
                expensiveMessage(calls));
            logger.log(Level.FINE,
                () -> "supplier=" + expensiveMessage(calls));

            if (logger.isLoggable(Level.FINE)) {
                logger.fine("guard=" + expensiveMessage(calls));
            }

            System.out.println("Enabled level expensive computations: "
                + calls.get());
            System.out.println("Enabled level emitted records: "
                + handler.size());
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
```

Compile and run with a JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 LazyLoggingDemo.java
java LazyLoggingDemo
```

On JDK 8, omit `--release 8` from the `javac` command; the program uses the Supplier overload available since Java 8.

**Exact stdout:**

```text
Disabled level expensive computations: 2
Disabled level emitted records: 0
Enabled level expensive computations: 6
Enabled level emitted records: 4
```

### 14.1. Why Were There Still Two Computations When FINE Was Disabled?

The first two calls:

```java
logger.fine("concat=" + expensiveMessage(calls));
logger.log(Level.FINE, "parameter={0}", expensiveMessage(calls));
```

- String concatenation calls `expensiveMessage` before the logger receives the String.
- The JUL parameterized overload accepts an Object argument; `expensiveMessage` is still evaluated before the call. The logger may skip formatting the record, yet the argument already exists.

The next two approaches:

```java
logger.log(Level.FINE,
    () -> "supplier=" + expensiveMessage(calls));

if (logger.isLoggable(Level.FINE)) {
    logger.fine("guard=" + expensiveMessage(calls));
}
```

- The Supplier is passed intact; when level FINE is disabled, the logger does not invoke the Supplier.
- The guard is false so the block body does not execute.

Therefore the counter is 2, while the handler receives 0 records.

### 14.2. When FINE Is Enabled, All Four Approaches Perform the Work

When the logger level changes to FINE, concatenation, parameterized argument, Supplier, and guard are all evaluated. The counter increases by 4 to 6, and the handler receives 4 records.

This test checks **how many times the helper executes**, not CPU time. It demonstrates the lazy/eager mechanism per API, not a performance benchmark.

### 14.3. Handler Only Counts Messages, Does Not Print Logs

`CountingHandler` stores `LogRecord.getMessage()` to demonstrate that records reached the handler. It does not invoke a formatter or print to the console; hence stdout is deterministic across Windows, Linux, and compatible JDKs. If a handler has a higher level than the logger, the logger can still evaluate the Supplier first and then the handler drops the record — see Section 6.4.

## 15. Testing and Benchmarking in Real Projects

### 15.1. Unit Tests Should Verify the Helper Is Not Called

You can use `AtomicInteger` or a mock:

```java
AtomicInteger calls = new AtomicInteger();

logger.setLevel(Level.OFF);
logger.log(Level.FINE, () -> {
    calls.incrementAndGet();
    return "expensive";
});

assertEquals(0, calls.get());
```

This is an illustrative test snippet; logger/handler configuration must be isolated to avoid affecting other tests. Do not change the level of a shared global logger without restoring configuration after the test.

### 15.2. Test the Enabled Log Path Too

A test that only verifies the Supplier does not run when disabled is insufficient. When the level is enabled, verify the Supplier is invoked and the log content is accurate. Also check filter/handler levels to understand the actual write path.

### 15.3. Benchmarks Must Compare Equivalent Outcomes and Configurations

If optimizing a hot path, benchmark these cases:

- String concatenation with level disabled.
- Parameterized logging with pre-computed argument.
- Guard around computation.
- Supplier API.
- Level enabled and handler actually writing output.
- Small object summary versus serializing a large payload.

Use JMH with appropriate warmup, measurement, and forks. Avoid measuring a single `System.nanoTime()` loop; JIT, dead-code elimination, GC, and filesystem I/O can skew numbers.

Do not enable console logging in a benchmark if the goal is measuring message-building cost. Likewise, do not benchmark a disabled logger using a fake method unrelated to the real API and draw conclusions for the production backend.

## 16. Common Mistakes and Fixes

1. **Thinking `{}` makes arguments lazy.** Wrong: usually only formatting is deferred; helpers in arguments still run. Use a guard or Supplier.
2. **Concatenating strings before the logger.** Wrong: the string is built immediately. Use a template or Supplier.
3. **Calling `String.format` before the logger.** Wrong: formatting runs immediately. Use a parameterized message.
4. **Generating JSON in an argument.** Wrong: the serializer still runs. Move the serializer into a guard/Supplier.
5. **Calling `supplier.get()` before logging.** Wrong: you trigger the Supplier yourself. Pass the Supplier to the Supplier overload.
6. **Passing a value instead of a lambda to a fluent API.** `addArgument(expensive())` is eager; use `addArgument(() -> expensive())`.
7. **Guarding every log statement.** Unnecessary when arguments are cheap and the framework already parameterizes. Guard only expensive work.
8. **Putting side effects in a Supplier.** Toggling logs alters behavior. Suppliers should only produce diagnostic data.
9. **Using a Supplier to make DB/HTTP calls.** Can stall logging paths and cause secondary failures. Compute business work where appropriate.
10. **Creating a new exception when TRACE is disabled.** The stack trace is still collected. Guard exception creation.
11. **Assuming JUL handler level is checked before Supplier.** The logger may evaluate the Supplier and then the handler drops the record. Configure levels consistently.
12. **Using SLF4J 2 fluent API on SLF4J 1.x.** Incompatible. Check API/backend versions or use a guard.
13. **Using the wrong Supplier overload.** Run compilation tests against the actual library version.
14. **Capturing a mutable object and expecting a snapshot from lambda creation time.** The Supplier may read newer state when invoked. Capture an immutable snapshot if needed.
15. **Holding a large request in an async Supplier.** References can live longer. Capture only needed data and verify backend semantics.
16. **Letting a Supplier throw business exceptions.** Auxiliary logging can fail the request. Call only safe diagnostic helpers.
17. **Logging entire objects via toString.** Can be expensive or leak data. Use bounded, redacted summaries.
18. **Believing disabled logging has zero cost.** Method dispatch, level checks, lambda/capture, and external argument evaluation can still occur. Optimize the truly expensive parts.
19. **Not measuring under realistic workloads.** Use JMH and profiling before adding guards everywhere.
20. **Using logging as control flow.** Logs are for observation only; never make business logic depend on log levels.

## 17. Logging Code Review Checklist

- [ ] Is string concatenation or `String.format` placed before a logger call?
- [ ] Is there a CPU-heavy/serialization/collection-dump helper in an argument?
- [ ] Is parameterized logging being mistaken for lazy arguments?
- [ ] Is there an `isDebugEnabled`/`isLoggable` guard for truly expensive work?
- [ ] If using a Supplier overload, does the project version support that exact API?
- [ ] Is the Supplier pure, side-effect-free, and free of long I/O?
- [ ] Do lambda captures retain large objects or read mutable state late?
- [ ] Are logger levels and handler/appender filters consistent?
- [ ] Are exceptions/stack traces being created just to log at a possibly disabled level?
- [ ] Are tokens, passwords, and PII redacted and payloads bounded?
- [ ] Are both disabled and enabled log paths tested?
- [ ] Do unit tests restore logger configuration after running?
- [ ] Are benchmarks performed when cost truly matters?
- [ ] Are message formats kept stable so log aggregation/search works?
- [ ] Can logging be turned off without changing business outcomes?

## 18. Self-Study Questions and Answers

**1. Why does `logger.debug("x=" + expensive())` still run `expensive()` when DEBUG is disabled?**  
Because Java evaluates arguments before calling the logger method.

**2. What does parameterized logging `{}` do?**  
Usually defers final string formatting and keeps templates consistent; it does not automatically defer argument computation.

**3. What is a simple way to skip an expensive helper when DEBUG is disabled?**  
Use `if (logger.isDebugEnabled())` and call the helper inside the block.

**4. Which method does JUL use to check FINE?**  
`logger.isLoggable(Level.FINE)`.

**5. Does JUL have Supplier logging since Java 8?**  
Yes, e.g., `logger.log(Level.FINE, () -> buildMessage())` and `logger.fine(() -> buildMessage())`.

**6. Does creating a Supplier mean the function inside runs immediately?**  
No. It runs when the consumer calls `get()`; JUL only queries the Supplier when the level is accepted by the logger.

**7. Is `logger.log(Level.FINE, supplier.get())` lazy?**  
No. `get()` runs before the logger is called.

**8. How does `logger.log(Level.FINE, () -> expensive())` differ from `logger.log(Level.FINE, expensive())`?**  
The first passes a Supplier; the second computes the String first and passes the generated value.

**9. Does SLF4J 1.x parameterized logging have lazy arguments?**  
No. Use a guard for expensive computations.

**10. How does the SLF4J 2.x fluent API defer an argument?**  
Use `addArgument(() -> expensive())`; do not use `addArgument(expensive())`.

**11. Can Log4j 2 accept Supplier messages?**  
Current APIs provide Supplier/MessageSupplier overloads; verify signatures for your `log4j-api` version.

**12. Does Supplier make logging asynchronous?**  
No. Supplier defers content creation; it does not automatically move work to a background thread.

**13. If a JUL logger level allows FINE but the handler only allows INFO, can the Supplier run?**  
Yes. The logger can evaluate the Supplier before the handler discards the record.

**14. Should every log statement be guarded even when arguments are just two available primitives?**  
Usually no. Parameterized logging suffices and keeps code simple.

**15. Should a database be queried from a Supplier just to log the result?**  
No. Logging should not contain long I/O or business side effects.

**16. If an object changes after creating a Supplier lambda, which state might the message see?**  
It may see the state at the moment the Supplier is invoked. Use an immutable snapshot if creation-time state is needed.

**17. Why can creating `new Exception()` just to log TRACE be expensive?**  
Because creating an exception can capture a stack trace before the logger decides to discard the message.

**18. Can a Supplier throw a runtime exception?**  
Yes. That exception can escape the logging call; use only safe diagnostic computations.

**19. How do you reliably test lazy behavior in a unit test?**  
Use a counter/mock to assert the helper is not called when the level is disabled and is called when enabled.

**20. How do you benchmark logging cost properly?**  
Use JMH, identical backend configurations, distinguish disabled vs. enabled, avoid unintended console I/O, and verify computation results.

## 19. Applicable API Documentation and Versions

- [Java SE 25 Logger API](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/Logger.html): `isLoggable`, `log(Level, Supplier<String>)`, `fine(Supplier<String>)`, and how the logger evaluates message suppliers.
- [Java 8 Logger API](https://docs.oracle.com/javase/8/docs/api/java/util/logging/Logger.html): reference for Supplier overloads available since Java 8.
- [SLF4J 2.x Manual — Fluent Logging API](https://www.slf4j.org/manual.html#fluent): `LoggingEventBuilder`, `addArgument(Supplier<?>)`, `setMessage(Supplier<String>)`, and no-op builders when level is disabled.
- [SLF4J FAQ — parameterized logging](https://www.slf4j.org/faq.html#logging_performance): benefits of parameterized messages and avoiding unnecessary formatting.
- [Log4j 2 API — Logger](https://logging.apache.org/log4j/2.x/javadoc/log4j-api/org/apache/logging/log4j/Logger.html): Supplier/MessageSupplier overloads and level checks.
- [JMH — OpenJDK Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): designing benchmarks with warmup, measurement, and forks.

JUL's Supplier API and the runnable examples here are compatible with Java 8. SLF4J fluent Supplier is a **2.x** API; do not apply it to SLF4J 1.x. With Log4j 2, match the exact artifact/version deployed in your application. Do not use Log4j 1.x or unmaintained APIs as guidance for new code.

**Final rule:** parameterized logging avoids eager formatting; only guards or Suppliers avoid **computing expensive arguments** when a level is disabled. Keep Suppliers pure, verify the exact logging API/version, and optimize only genuinely costly computations.