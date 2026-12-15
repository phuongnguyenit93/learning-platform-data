# Reading Invocation Counts, Durations, and Stack Traces in Recording Context

## 1. Objectives and Scope

This lesson belongs to the **JFR Method Timing and Tracing** chapter of the **JAVA_VERSION_JAVA25** module. Java 25 provides key observability capabilities for modern Java applications: Flight Recorder (JFR), method timing and method tracing, CPU sampling, custom events, and recording analysis tools. They help answer questions such as:

- Which method is invoked most frequently in a business flow?
- How long does a method take in wall-clock time, including I/O or lock waits?
- Which invocation causes latency, and which classes does the call stack traverse?
- Which lock contention, socket wait, or exception events occurred within the same request/order?
- Are the results representative enough to draw conclusions, or are events, filters, or stack traces missing?

**JEP 520 — JFR Method Timing & Tracing** is a standard feature in JDK 25. This JEP adds two events:

- `jdk.MethodTiming`: aggregates invocation counts and approximate execution times of selected methods.
- `jdk.MethodTrace`: records individual invocations of selected methods, including timestamp, duration, thread, and stack trace.

These two events complement existing JFR sampling events. They do not require `--enable-preview`, do not require installing a Java agent to instrument the entire application, and can be configured via the command line, `jcmd`, or the JFR API.

This lesson also uses `@Contextual`—a JFR annotation introduced in Java 25—to attach request/transaction details to events emitted on the same thread within the context event's active timespan. This lets you read a recording in its business context rather than looking only at isolated events.

After this lesson, you can:

1. Distinguish method timing, method trace, and method sampling.
2. Select the right event for a performance or troubleshooting question.
3. Filter methods by class, method name, constructor, static initializer, or annotation.
4. Start a recording at launch or attach to a running JVM with `jcmd`.
5. Read invocation counts, minimum, average, maximum, and stack traces.
6. Understand how wall-clock duration differs from CPU time.
7. Use `jfr view`, `jfr print`, `jfr summary`, and JDK Mission Control to analyze recordings.
8. Attach trace IDs/order IDs with `@Contextual`, then correlate them with lock, I/O, and other events.
9. Reduce overhead and avoid false conclusions caused by filters, sampling, thresholds, or unrepresentative workloads.

**Version Scope:** command examples and APIs in this lesson target HotSpot JDK 25 and later. Do not rely on legacy profiling guides such as `-Xprof`, HPROF, or assume an external bytecode agent must be installed to measure method timing. For these new JDK 25 JFR features, do not enable preview flags.

## 2. What Does JFR Store in a Recording?

### 2.1. A Recording Is a Collection of Timestamped Events

JFR collects data as events. An event typically contains:

- Event name and metadata.
- Timestamp specifying when it occurred.
- Duration if the event has start and end times.
- Thread that emitted the event.
- Payload such as method, byte count, lock type, socket address, or business metadata.
- Stack trace if the event is configured to record stack traces.

Recordings are stored in binary `.jfr` files. Use the `jfr` tool to summarize, filter, inspect details, or export JSON/XML; use JDK Mission Control (JMC) to explore timelines, call stacks, and dedicated analysis pages.

A recording only contains events that were enabled and satisfied filter/threshold/throttle conditions. Therefore, **not seeing an event does not prove an occurrence did not happen**. The event may have been disabled, the filter may not have matched, the threshold may have been too high, the recording may not have covered the right time window, or data may have been capped.

### 2.2. Distinguishing Three Perspectives on Methods

| Mechanism | Primary Data | Question Answered | Limitation |
| --- | --- | --- | --- |
| `jdk.MethodTiming` | Invocation count, approximate min/average/max elapsed time | How many times was each method called and what is its overall duration profile? | Aggregated data; no separate stack trace per call |
| `jdk.MethodTrace` | One event per selected invocation, duration, thread, stack trace | When did a specific call occur and along which call stack? | Can generate many events; requires narrow filters and short recordings |
| `jdk.ExecutionSample` | Stack samples at JVM sampling points | In which methods is the CPU executing most frequently? | Sampling is statistical; does not count every invocation accurately |

JFR provides additional events to locate causes of wait time:

- `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`: monitor waits or contention.
- `jdk.ThreadPark`, `jdk.ThreadSleep`: thread parking or sleeping.
- `jdk.SocketRead`, `jdk.SocketWrite`: network I/O wait time.
- `jdk.FileRead`, `jdk.FileWrite`: file I/O.
- `jdk.GarbageCollection` and related GC events: garbage collection activity.

Do not use method timing to conclude CPU hotspots. `jdk.MethodTiming` measures approximate wall-clock execution time, including wait intervals while the method is running. If a method takes 200 ms waiting on a database, it can still show nearly 200 ms duration even though CPU work was only a small fraction of that time.

### 2.3. JEP 520 in Java 25

JEP 520 adds the `jdk.MethodTiming` and `jdk.MethodTrace` events along with method-filtering options. You can target a method, a class, a group of methods, or annotated methods without writing your own profiler agent.

| Event | Typical Data | Convenient Way to Read |
| --- | --- | --- |
| `jdk.MethodTiming` | Method, invocations, minimum, average, maximum | `jfr view method-timing recording.jfr` |
| `jdk.MethodTrace` | Start time, duration, event thread, stack trace, method | `jfr view jdk.MethodTrace recording.jfr` |

`jdk.MethodTiming` records statistics per filtered method; `jdk.MethodTrace` records individual invocations. Start with timing to identify suspect methods, then use trace to inspect specific calls. Tracing every application method over a long period can rapidly inflate recording size and processing overhead.

## 3. Filtering Methods to Time or Trace

### 3.1. Filter Forms in JDK 25

JFR lets you specify targets in several forms:

| Form | Example | Meaning |
| --- | --- | --- |
| Class name | `com.acme.orders.OrderService` | Methods of the class |
| Class and method | `com.acme.orders.OrderService::placeOrder` | Specific method of the class |
| Method name | `::close` | Methods with the same name in matching classes |
| Constructor | `com.acme.orders.OrderService::<init>` | Class constructors |
| Static initializer | `com.acme.orders.OrderService::<clinit>` | Static initialization block |
| Annotation | `@jakarta.ws.rs.GET` | Methods marked with the annotation |
| Multiple targets | `A::save;B::load` | Filters separated by semicolons |

Filters work for both `jdk.MethodTiming` and `jdk.MethodTrace`. Class and method names must match the actual running bytecode, including the full package name.

For example, given:

~~~java
package com.acme.orders;

public class OrderService {
    public Order placeOrder(Command command) { /* ... */ }
    public void cancelOrder(long id) { /* ... */ }
}
~~~

Filter selecting only `placeOrder`:

~~~text
com.acme.orders.OrderService::placeOrder
~~~

Filter selecting both methods:

~~~text
com.acme.orders.OrderService::placeOrder;com.acme.orders.OrderService::cancelOrder
~~~

The `;` character is normally a command separator in shells. When passing a multi-target filter, wrap the entire value in quotes appropriate for your shell.

### 3.2. Filtering by Annotation

If a framework marks endpoints with annotations, you can select by annotation instead of listing every method:

~~~text
@jakarta.ws.rs.GET
~~~

This example fits endpoint methods annotated with `@GET`. Only use annotations actually present on methods in your application. For other framework class-level or method-level annotations, verify filter behavior on JDK 25 in a test recording before adopting it in production workflows.

The benefit is that adding a new endpoint with the same annotation automatically includes it without updating the method list. Conversely, the number of measured methods may grow as the application expands.

### 3.3. Why Start with Narrow Filters?

Suppose an application has thousands of methods. Filtering the entire classpath makes interpretation difficult:

- Many unrelated framework and library methods appear in results.
- `jdk.MethodTrace` can produce massive event volume.
- Recording size and analysis cost increase.
- High-invocation methods with tiny durations can dilute the results you need to examine.

Practical workflow:

1. Use application metrics or JFR profiling to pinpoint a suspect endpoint or flow.
2. Run `jdk.MethodTiming` on a single class or method.
3. Pick a few methods with notable average/max or invocation counts.
4. Run `jdk.MethodTrace` on those methods for a short interval.
5. Open stack traces to identify call layers, framework proxies, callbacks, or dependencies.
6. Correlate with I/O, lock, GC, and CPU sampling events.

## 4. Measuring Call Counts and Durations with Method Timing

### 4.1. Running the Application with a Recording

Method timing can be enabled directly at JVM startup:

~~~bash
java '-XX:StartFlightRecording:method-timing=com.acme.orders.OrderService::placeOrder,filename=order-timing.jfr,dumponexit=true' -jar app.jar
~~~

This command:

- Starts a JFR recording at JVM launch.
- Filters `jdk.MethodTiming` to `OrderService.placeOrder`.
- Writes output to `order-timing.jfr` on JVM exit.
- Keeps the event filter narrow so results focus on the measured method.

For methods with multiple overloads, filtering by name can include multiple overloads in the results. When reading the report, check full method signatures so distinct execution paths are not conflated.

### 4.2. Using report-on-exit for Short Runs

When you only need a summary table at process termination, JDK 25 supports `report-on-exit`:

~~~bash
java '-XX:StartFlightRecording:method-timing=::<clinit>,report-on-exit=method-timing' -jar app.jar
~~~

This example measures static initializers (`<clinit>`) and prints the method timing report upon JVM exit. It is useful when investigating startup and class initialization times.

The report has the form:

~~~text
Method Timing

Timed Method                              Invocations  Minimum Time  Average Time  Maximum Time
------------------------------------------------------------------------------------------------
com.acme.Config.<clinit>()                         1       4.2 ms        4.2 ms        4.2 ms
com.acme.Cache.initialize()                        1       8.1 ms        8.1 ms        8.1 ms
com.acme.orders.OrderService.placeOrder(...)      12       1.1 ms        7.8 ms       24.0 ms
~~~

These numbers illustrate table formatting only, not actual measurements.

### 4.3. Reading Invocation Count

`Invocations` is the number of recorded calls matching the filter within the recording scope. Interpret it alongside duration and workload:

- High call count, low average duration: the method may be a small operation invoked frequently.
- Low call count, high average duration: likely an infrequent yet slow operation.
- High call count, maximum much larger than average: a subset of invocations may be abnormally slow.
- Zero calls or empty results: verify filter, event enablement, recording window, and whether the workload actually invoked the method.

Do not equate invocation count with total HTTP requests if the filter targets a method called multiple times per request. An endpoint may call a repository repeatedly, retry, or route through a proxy; method call count does not necessarily equal request count.

### 4.4. Reading Minimum, Average, and Maximum

| Column | How to Understand It | Follow-Up Question |
| --- | --- | --- |
| Minimum Time | Estimated shortest duration among aggregated invocations | Is the fast path truly representative? |
| Average Time | Estimated mean duration | Does it meet latency targets? |
| Maximum Time | Estimated longest duration | Which invocation caused the latency tail? |

These are approximate values. JFR may leave minimum or average undefined when clock resolution is insufficient; those values may appear blank. Do not treat duration figures with many decimal places as absolute precision.

**Average does not replace percentiles.** A method with a 5 ms average yet a 400 ms maximum can cause tail latency problems. `jdk.MethodTiming` gives min/average/max, not a full per-invocation percentile distribution. If you need p95/p99, use appropriate metrics/histograms or selectively analyze trace events.

### 4.5. Viewing Reports from a JFR File

After the recording finishes:

~~~bash
jfr summary order-timing.jfr
jfr view method-timing order-timing.jfr
~~~

`jfr summary` shows event counts and general file information. `jfr view method-timing` displays the aggregated timing table.

You can export events as text/JSON for further analysis:

~~~bash
jfr print --events jdk.MethodTiming --exact order-timing.jfr
jfr print --json --events jdk.MethodTiming order-timing.jfr
~~~

Use `--exact` when you need full timestamp/timespan precision in printed output. The `.jfr` file remains the binary source of truth; text printouts do not replace recordings.

## 5. Tracing Individual Invocations with Method Trace

### 5.1. When Is Tracing Needed?

Method timing reveals which methods have notable call counts or durations. It does not show when each individual call started or its stack trace.

Use `jdk.MethodTrace` when you need to answer:

- Was the method invoked by a controller, listener, scheduler, or callback?
- On which thread did the call occur?
- When did a specific invocation start and how long did it last?
- Did the call stack traverse a Spring proxy, reflection, transaction interceptor, or library?
- Was a method invoked repeatedly due to retries or a loop in the caller?

### 5.2. Enabling Method Trace at Launch

~~~bash
java '-XX:StartFlightRecording:jdk.MethodTrace#filter=com.acme.orders.OrderService::placeOrder,filename=order-trace.jfr,dumponexit=true' -jar app.jar
~~~

This command selects `placeOrder` for `jdk.MethodTrace`. To record multiple methods, separate them with semicolons and quote the whole filter value.

Example:

~~~bash
java '-XX:StartFlightRecording:jdk.MethodTrace#filter=com.acme.orders.OrderService::placeOrder;com.acme.orders.PaymentService::authorize,filename=order-trace.jfr,dumponexit=true' -jar app.jar
~~~

Do not trace every method in a large application without a specific question. A method may run tens of thousands of times; each invocation adds an event and stack trace.

### 5.3. Reading Method Trace

Use the built-in view:

~~~bash
jfr view jdk.MethodTrace order-trace.jfr
~~~

Or print detailed events:

~~~bash
jfr print --events jdk.MethodTrace --stack-depth 20 order-trace.jfr
~~~

An event has this general structure:

~~~text
jdk.MethodTrace {
  startTime = 14:21:10.125
  duration = 43.3 ms
  eventThread = "http-nio-8080-exec-1"
  stackTrace = [
    com.acme.orders.OrderService.placeOrder(...)
    com.acme.orders.OrderController.create(...)
    ...
  ]
  method = com.acme.orders.OrderService.placeOrder(...)
}
~~~

This is illustrative data. Real recordings may also show frames for lambdas, reflection, proxies, or frameworks.

**How to read a stack trace:**

1. Start at the frame closest to the traced method.
2. Walk up callers to identify the entry point.
3. Recognize framework frames such as interceptors, proxies, or reflection.
4. Locate the first application-code frame to identify the business layer.
5. Compare multiple invocations to see whether they share one call path or diverge across paths.

A stack trace is a snapshot of the call stack attached to the event. It does not by itself explain why the method was slow; correlate duration with I/O/lock wait events and business context.

### 5.4. Limitations of Method Trace

- Tracing includes only methods matching the filter.
- Not tracing a method does not prove that the method did not run.
- Stack depth may be truncated on print; raise `--stack-depth` if deeper frames are needed.
- High event counts inflate file size and read/write costs.
- Invocation duration is elapsed time, which can include blocking or scheduling.
- A single stack trace does not represent the entire request if the request crosses threads or async boundaries.

Run traces over a short time window while reproducing the workload under investigation. Once you identify the call path, disable tracing or narrow the filter.

## 6. Attaching to a Running JVM with jcmd

Restarting a production process just to add `-XX:StartFlightRecording` is not always possible. JDK 25 supports controlling JFR at runtime via `jcmd`.

### 6.1. Finding the PID and Checking Recordings

~~~bash
jcmd -l
jcmd <pid> JFR.check
jcmd <pid> JFR.check verbose=true
~~~

Replace `<pid>` with the actual process ID. `jcmd` must run on the same host as the JVM under an appropriate effective user/group. Use `JFR.check verbose=true` to inspect event settings of active recordings.

### 6.2. Starting a 60-Second Method Timing Recording

~~~bash
jcmd <pid> JFR.start name=order-timing settings=profile duration=60s filename=order-timing.jfr jdk.MethodTiming#filter=com.acme.orders.OrderService::placeOrder
~~~

`settings=profile` uses the profiling configuration shipped with the JDK. The trailing event setting specifies the filter for `jdk.MethodTiming`. Once 60 seconds elapse, the recording is written to the file.

### 6.3. Starting a Short Method Trace

~~~bash
jcmd <pid> JFR.start name=order-trace settings=profile duration=20s filename=order-trace.jfr jdk.MethodTrace#filter=com.acme.orders.OrderService::placeOrder
~~~

A short trace captures a sample of invocations with stack traces. If the method is called infrequently, extend the window to match real workload, never leaving tracing open indefinitely.

### 6.4. Stopping or Dumping a Recording

Check recordings:

~~~bash
jcmd <pid> JFR.check verbose=true
~~~

Stop and write the file:

~~~bash
jcmd <pid> JFR.stop name=order-trace filename=order-trace.jfr
~~~

Dump data while keeping the recording active:

~~~bash
jcmd <pid> JFR.dump name=order-timing filename=order-timing-partial.jfr
~~~

Then inspect the file:

~~~bash
jfr summary order-trace.jfr
jfr view jdk.MethodTrace order-trace.jfr
~~~

The recording name must match the name passed at start. When `duration` is set, the JVM ends the recording automatically upon expiration; during manual investigations, `JFR.stop` lets you cleanly close the window and write the file under control.

### 6.5. If a Command Is Not Supported

Diagnostic commands and event settings depend on the running JDK. Check:

~~~bash
jcmd <pid> help
jcmd <pid> help JFR.start
jcmd <pid> JFR.check verbose=true
jfr --help view
~~~

If the JVM lacks an expected event or option, check `java -version`, make sure `jcmd` matches the process's JDK, and inspect event metadata:

~~~bash
jfr metadata --events jdk.MethodTiming,jdk.MethodTrace
~~~

Avoid using `jcmd` from an older JDK to control a JDK 25 JVM whenever possible; use the toolset shipped with the matching JDK.

## 7. Reading Recordings in Business Context

### 7.1. Why Isolated Stack Traces Are Not Enough

A single request typically emits multiple events:

~~~text
POST /orders
  ├── OrderController.create
  ├── OrderService.placeOrder
  ├── PricingService.calculate
  ├── InventoryRepository.reserve
  ├── PaymentClient.authorize
  └── AuditService.publish
~~~

A `jdk.MethodTrace` shows the call stack for one invocation. Yet when inspecting `jdk.JavaMonitorWait` or `jdk.SocketRead`, you may want to know which request and which order that event belonged to.

JDK 25 adds the `@Contextual` annotation in `jdk.jfr`. Fields marked as context apply to events occurring on the **same thread** from the time the context event starts until it ends. When reading a recording, tools can display the trace ID or order ID alongside related events.

### 7.2. Creating a Request Context Event

JDK 25 example:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Contextual;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.acme.Trace")
@Label("Request Trace")
@Category({"Application", "Tracing"})
class RequestTraceEvent extends Event {

    @Label("Trace ID")
    @Contextual
    String traceId;

    @Label("Operation")
    @Contextual
    String operation;
}
~~~

Duration event wrapping an operation:

~~~java
static void traceRequest(String traceId, String operation, Runnable action) {
    RequestTraceEvent event = new RequestTraceEvent();

    if (!event.isEnabled()) {
        action.run();
        return;
    }

    event.traceId = traceId;
    event.operation = operation;
    event.begin();

    try {
        action.run();
    } finally {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
~~~

The `traceId` and `operation` fields are populated before `begin()`. While the event is open, events on the same thread can carry this context. `shouldCommit()` checks whether the event should be recorded under current settings, avoiding unnecessary work when recording is disabled or the event misses thresholds.

### 7.3. Attaching an Order ID to Related Events

~~~java
@Name("com.acme.OrderContext")
@Label("Order Context")
@Category({"Application", "Orders"})
class OrderContextEvent extends Event {

    @Label("Order ID")
    @Contextual
    long orderId;

    @Label("Payment Method")
    String paymentMethod;
}
~~~

In the order-processing flow, open the context event while executing the work:

~~~java
static void processOrder(long orderId, String paymentMethod, Runnable action) {
    OrderContextEvent event = new OrderContextEvent();

    if (!event.isEnabled()) {
        action.run();
        return;
    }

    event.orderId = orderId;
    event.paymentMethod = paymentMethod;
    event.begin();

    try {
        action.run();
    } finally {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
~~~

`orderId` is annotated with `@Contextual`, so it can appear alongside other events on the same thread and timespan. `paymentMethod` is not marked contextual; it is solely a payload field on `OrderContextEvent`.

When inspecting a lock contention event:

~~~bash
jfr print --events jdk.JavaMonitorEnter recording.jfr
~~~

The printout can display a `Context` section with the trace ID/order ID followed by wait duration, thread, and stack trace. This links runtime telemetry back to the business operation being processed.

### 7.4. Limitations of @Contextual

- Context applies only on the same thread and while the context event remains open.
- It does not automatically propagate across executors, thread pools, `CompletableFuture`, or reactive schedulers.
- It does not replace distributed tracing across processes or services.
- Avoid marking too many fields contextual because parsers must track context state across the recording.
- Do not place tokens, passwords, personal data, or sensitive payloads in context unless strictly necessary.

If a request switches threads, emit an appropriate context event on the executing thread or use framework-specific context propagation. `@Contextual` does not bridge threads automatically.

## 8. Combining Method Timing with Other Events

### 8.1. Slow Methods Due to I/O

If `OrderService.placeOrder` has a high average, inspect `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, and `jdk.FileWrite` in the same time window. JFR Java Application events often have default thresholds; I/O operations shorter than the threshold may not appear.

Example:

~~~bash
jfr print --events jdk.SocketRead,jdk.SocketWrite recording.jfr
jfr print --events jdk.FileRead,jdk.FileWrite recording.jfr
~~~

If method timing is high and socket reads are long on the same thread, the method is likely waiting on an external service. Do not optimize Java loops before verifying where time is actually spent.

### 8.2. Slow Methods Due to Lock Contention

Inspect:

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait recording.jfr
~~~

These events can identify the contested monitor, which thread held the lock, and the waiting thread's stack trace. If context events were created with `@Contextual`, trace IDs/order IDs help link lock waits back to business requests.

### 8.3. Slow Methods Due to CPU

Method timing measures elapsed time, not CPU alone. When a method takes substantial time without matching I/O or lock wait events, inspect CPU sampling:

~~~bash
jfr view hot-methods recording.jfr
jfr print --events jdk.ExecutionSample recording.jfr
~~~

`jdk.ExecutionSample` samples stacks when threads execute Java code. It helps identify where the CPU spends time, though it does not count every method call.

JDK 25 also includes JEP 509 — JFR CPU-Time Profiling, with the `jdk.CPUTimeSample` event for sampling CPU time (including native execution time). This feature is **experimental** and only supported on Linux in JDK 25; do not treat it as a stable API or assume it is enabled by default across all platforms. If you need it, check documentation for your exact JDK build and note its experimental status in findings.

### 8.4. Distinguishing Method Duration from CPU Time

| Observation | Possible Interpretation | Further Checks Needed |
| --- | --- | --- |
| High MethodTiming, CPU samples concentrated in method | Method may genuinely be CPU-bound | Algorithms, allocation, JIT, call paths |
| High MethodTiming, many SocketRead events | Waiting on network/external service | Remote latency, timeouts, connection pool |
| High MethodTiming, many JavaMonitorWait events | Lock contention | Lock owner, critical section, contention |
| High MethodTiming, many ThreadPark events | Thread waiting on synchronization/tasks | Executor queues, future/join, scheduler |
| High MethodTiming, GC pauses overlapping timestamp | Requests may be impacted by GC | GC pauses, allocation rate, heap |
| Low MethodTiming yet slow requests | Bottleneck outside measured method or across async boundary | Full request timeline, downstream services |

## 9. Configuring Recordings and Managing Overhead

### 9.1. Choosing default.jfc vs. profile.jfc

The JDK ships two common JFR configurations:

- `default.jfc`: collects data with low overhead, suitable for continuous recording.
- `profile.jfc`: collects more data, suitable for short-term investigations needing greater detail.

You can specify a configuration at startup:

~~~bash
java '-XX:StartFlightRecording:settings=profile,filename=profile.jfr,dumponexit=true' -jar app.jar
~~~

When method-specific events are needed, add the corresponding filters. Do not enable all events with zero thresholds for extended periods by default.

### 9.2. Thresholds and Stack Traces

JFR events expose settings such as:

- `enabled`: turn event on or off.
- `threshold`: record duration events only when exceeding the threshold.
- `stackTrace`: whether to record stack traces.
- `period`: interval for periodic events.
- `throttle`: cap events per unit of time.
- `filter`: select methods for `jdk.MethodTiming` and `jdk.MethodTrace`.

Example lowering the threshold on lock events for a short recording:

~~~bash
java '-XX:StartFlightRecording:jdk.JavaMonitorEnter#threshold=2ms,filename=locks.jfr,dumponexit=true' -jar app.jar
~~~

Lower thresholds capture more events and can raise overhead and file size. Pick thresholds based on the investigative question rather than lowering every threshold just to “collect as much as possible”.

### 9.3. Evaluating Overhead

JFR profiling recordings under default settings typically incur low overhead; however, actual overhead depends on events, filters, stack traces, call frequency, and the application. Per-invocation method tracing can generate far more data than aggregate method timing.

Operational rules:

1. Start with short recordings and narrow filters.
2. Monitor CPU, heap, file size, and latency while recording.
3. Compare against an unrecorded baseline when measuring performance accurately.
4. Expand method lists or lower thresholds incrementally.
5. Stop the recording once enough data is gathered to answer the question.

Do not run a recording with many events enabled, broad method tracing, and huge stack depths while assuming overhead is negligible.

## 10. Essential jfr Commands in JDK 25

| Command | Purpose |
| --- | --- |
| `jfr summary file.jfr` | Summarize event counts and file information |
| `jfr view method-timing file.jfr` | View the method timing table |
| `jfr view jdk.MethodTrace file.jfr` | View method traces |
| `jfr view hot-methods file.jfr` | View prominent methods from CPU sampling |
| `jfr print --events jdk.MethodTiming file.jfr` | Print method timing events |
| `jfr print --events jdk.MethodTrace --stack-depth 20 file.jfr` | Print method traces with deeper stacks |
| `jfr metadata --events jdk.MethodTrace file.jfr` | View event metadata |
| `jfr print --json file.jfr` | Export events in JSON format |
| `jfr print --exact file.jfr` | Print timestamps/timespans at full precision |
| `jfr scrub input.jfr output.jfr` | Remove sensitive data using event/category/thread filters |

Example filtering a recording before sharing:

~~~bash
jfr scrub --exclude-events jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable input.jfr sanitized.jfr
~~~

Recordings can contain system properties, file paths, network addresses, thread names, trace IDs, or business data depending on enabled events. Before sending a recording to others, check for sensitive data and run `jfr scrub` with appropriate filters. Never assume a `.jfr` file is benign simply because it is a diagnostic artifact.

## 11. Investigation Workflow from Symptom to Root Cause

### Step 1 — Define the Question

Example: the `POST /orders` API is slower than target. Clarify what you need to learn:

- Which methods are called frequently?
- Which methods have high elapsed time?
- Which layers do slow-invocation stack traces traverse?
- Is time spent in CPU, locks, network, or GC?

### Step 2 — Capture a Baseline Recording

~~~bash
jcmd <pid> JFR.start name=orders-baseline settings=profile duration=60s filename=orders-baseline.jfr
~~~

Reproduce a representative workload. Do not change multiple JVM flags simultaneously.

### Step 3 — Inspect the Overview

~~~bash
jfr summary orders-baseline.jfr
jfr view hot-methods orders-baseline.jfr
~~~

Check CPU hotspots, event counts, recording duration, and whether expected events are missing.

### Step 4 — Measure Method Timing

~~~bash
jcmd <pid> JFR.start name=orders-timing settings=profile duration=60s filename=orders-timing.jfr jdk.MethodTiming#filter=com.acme.orders.OrderService::placeOrder
~~~

Inspect:

~~~bash
jfr view method-timing orders-timing.jfr
~~~

Pick methods with notable invocation counts, averages, or maximums.

### Step 5 — Trace a Specific Method

~~~bash
jcmd <pid> JFR.start name=orders-trace settings=profile duration=20s filename=orders-trace.jfr jdk.MethodTrace#filter=com.acme.orders.OrderService::placeOrder
~~~

Inspect stack traces:

~~~bash
jfr view jdk.MethodTrace orders-trace.jfr
~~~

Focus on the first application-code caller, the thread, and the invocation's time span.

### Step 6 — Correlate with Wait Events

~~~bash
jfr print --events jdk.SocketRead,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark orders-baseline.jfr
~~~

For better correlation, add `@Contextual` for trace IDs/order IDs in application context events.

### Step 7 — Verify the Hypothesis

After changing code or configuration:

1. Re-run the exact same workload.
2. Use the same filter and recording duration.
3. Compare invocation counts and min/average/max.
4. Compare CPU sampling, locks, I/O, and GC.
5. Verify actual request latency.
6. Store both recordings along with metadata on JDK, JVM flags, and workload.

Do not conclude solely from one method timing table. Verify against real request latency and workload.

## 12. Practice Lab: Investigating an Ordering API

**Scenario:** The `POST /orders` API has rising p95 latency. You want to know whether `OrderService.placeOrder` is slow due to CPU, locks, or database/network waits.

### Part A — Starting the Recording

1. Launch the application with JDK 25.
2. Use `jcmd -l` to find the PID.
3. Start a `profile` recording for 60 seconds.
4. Send a workload with production-like request rates.
5. Stop the recording or wait for duration expiration.

**Pass** when you have a `.jfr` file, valid summary, and captured workload.

### Part B — Measuring Call Counts and Durations

1. Create a new recording filtering `OrderService::placeOrder`.
2. Run `jfr view method-timing`.
3. Record invocation count, minimum, average, and maximum.
4. Repeat with `PricingService::calculate`.
5. Explain why invocation count does not necessarily equal HTTP request count.

**Pass** when you clearly distinguish per-method aggregate statistics from individual invocations.

### Part C — Tracing Call Stacks

1. Enable `jdk.MethodTrace` on `OrderService::placeOrder` for 20 seconds.
2. Inspect via `jfr view jdk.MethodTrace`.
3. Identify the caller/controller, proxy/interceptor, and business method.
4. Compare several high-duration and low-duration invocations.
5. Explain why tracing the entire application for long periods is unsuitable.

**Pass** when you accurately read stack traces and associate the right threads/methods.

### Part D — Adding Business Context

1. Create `RequestTraceEvent` with `traceId` and `operation` marked `@Contextual`.
2. Wrap request handling with the duration event.
3. Create `OrderContextEvent` with a contextual `orderId`.
4. Capture a recording containing `jdk.JavaMonitorEnter`.
5. Inspect lock events and check whether context appears alongside the event.
6. Explain context limitations when a request hops to another thread.

**Pass** when correlation works on the same thread within the event's active timespan.

### Part E — Classifying the Bottleneck

1. Inspect `jdk.SocketRead` and `jdk.SocketWrite`.
2. Inspect `jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait`.
3. Inspect `jdk.ThreadPark`.
4. Inspect `jdk.ExecutionSample` or JMC hot methods.
5. Determine whether time is spent in CPU, I/O, locks, or GC.
6. Write a conclusion grounded in multiple events and request latency.

**Pass** when you do not confuse method elapsed time with CPU time.

## 13. Common Recording Reading Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `method-timing` has no rows | Wrong class/method name filter or method did not run during recording | Verify full names, overloads, and workload |
| Invocation count lower than request count | Method not called once per request or requests fell outside recording window | Check routing, retries, batching, and capture timespan |
| Low average yet high request p99 | Some invocations have large tails or bottleneck is outside selected method | Inspect maximum, traces, I/O, locks, and GC |
| Method trace has too many events | Filter too broad or method invoked very frequently | Narrow filter and shorten duration |
| Stack traces missing frames | `--stack-depth` or recording settings capped stack depth | Increase print stack depth or adjust recording config |
| Missing socket/lock events | Event not enabled, threshold too high, or wait shorter than threshold | Check event settings and tune thresholds in a short recording |
| High method duration yet low CPU samples | Method mostly waiting on I/O, locks, or scheduler | Inspect thread-stalling events |
| Context missing from events | Context event did not enclose target event or event ran on another thread | Verify event timespan, thread, and `@Contextual` |
| `.jfr` file too large | High event rate, broad trace, or long recording | Reduce filter scope, duration, stack traces, or throttle |
| JMC cannot open file | Incomplete file, tool version mismatch, or corrupted file | Check `jfr summary`, copy complete file, use compatible JMC |

## 14. Checklist for Method Timing and Tracing

### Before Recording

- [ ] Record JDK vendor/version/build and JVM flags.
- [ ] Define the exact question: invocation count, elapsed time, stack trace, or CPU.
- [ ] Choose a narrow method/class/annotation filter.
- [ ] Select `default.jfc` or `profile.jfc` as needed.
- [ ] Specify recording duration and file destination.
- [ ] Prepare a reproducible workload.

### During Analysis

- [ ] Run `jfr summary` to confirm the recording contains data.
- [ ] Use `jfr view method-timing` for statistics.
- [ ] Use `jfr view jdk.MethodTrace` for invocations/stack traces.
- [ ] Distinguish elapsed time from CPU time.
- [ ] Check I/O, lock, park, and GC events.
- [ ] Check thread, timestamp, and business context.
- [ ] Do not assume an absent event means no bottleneck exists.

### Before Sharing the File

- [ ] Review system properties, environment variables, paths, network addresses, and payloads.
- [ ] Run `jfr scrub` if sensitive data must be stripped.
- [ ] Verify the file was completely written.
- [ ] Include JDK version, JVM flags, workload, and recording timeframe.
- [ ] Do not share sensitive trace IDs or order IDs outside authorized scope.

## 15. Self-Assessment Questions

1. Which JEP adds Method Timing and Method Trace in Java 25?
2. Which metrics does `jdk.MethodTiming` record?
3. How does `jdk.MethodTrace` differ from Method Timing?
4. Why does elapsed time not equal CPU time?
5. Must invocation count always equal HTTP request count?
6. What syntaxes can filters use to select methods?
7. When should you filter by annotation?
8. Why should you start with method timing before method trace?
9. What do `jfr view method-timing` and `jfr view jdk.MethodTrace` display?
10. When do you need `jfr print --stack-depth`?
11. How do you attach a recording to a running JVM with `jcmd`?
12. How is `JFR.check verbose=true` helpful?
13. What does `@Contextual` do in Java 25?
14. Why does `@Contextual` not automatically propagate across executors or other threads?
15. How can you associate lock contention with a request ID/order ID?
16. Why should you avoid tracing every method of a large application over a long period?
17. Which events help confirm a method is slow due to network or file I/O?
18. How does `jdk.ExecutionSample` differ from `jdk.MethodTiming`?
19. What is the status of JEP 509 CPU-Time Profiling in JDK 25?
20. What details must be recorded when comparing two recordings before and after optimization?

## 16. References

- [OpenJDK JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): design of method timing and tracing in JDK 25.
- [Inside Java — What's New for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/): JFR changes, JEP 518/509/520, `report-on-exit`, and `@Contextual`.
- [Inside Java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): command examples for method timing, method trace, and output.
- [Java SE 25 API — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): filter grammar, event settings, threshold, period, stackTrace, and throttle.
- [Java SE 25 API — `jdk.jfr.Contextual`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Contextual.html): same-thread context semantics over an event's timespan.
- [Oracle JDK 25 — The `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `print`, `view`, `summary`, `metadata`, `scrub`, and export options.
- [Oracle JDK 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and event settings.
- [Oracle JDK 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): how to analyze CPU, I/O, synchronization, GC, and recording overhead.
- [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JFR changes and default events in JDK 25.
