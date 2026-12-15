# Purpose of JFR Method Timing & Tracing in JDK 25

> **Chapter:** JFR Method Timing and Tracing  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 capabilities still relevant in modern Java development, including compact source files, module imports, flexible constructor bodies, ScopedValue, the KDF API, AOT cache, and runtime observability with JFR.  
> **Lesson Focus:** Understand JEP 520, distinguish `jdk.MethodTiming` from `jdk.MethodTrace`, know when per-method time statistics are needed versus per-invocation records with call stacks, and choose narrowly scoped configurations to find bottlenecks while keeping recording overhead under control.

## 1. From “The Application Is Slow” to “Which Method Is Slow?”

A Java service can experience elevated latency even when CPU usage is not consistently high. A single request travels through controllers, services, repositories, the JDBC driver, a connection pool, and shared libraries. Looking only at total HTTP duration tells you that the request is slow, but not which part of the code is spending the time.

Common questions include:

- Which methods are called frequently and have a large total execution time?
- How long does a specific method take on each invocation?
- Is the same method fast at times and slow at other times depending on the caller or thread?
- Is time being spent inside the method itself or in downstream calls?
- Which constructors or static initializers are lengthening startup?
- Does a method have many short invocations or a few unusually long ones?
- Which methods are only slow when invoked from a particular execution path?

JDK 25 adds **JFR Method Timing & Tracing (JEP 520)** to answer method-level questions with two new events:

- `jdk.MethodTiming`: aggregates execution time statistics per method.
- `jdk.MethodTrace`: records individual invocations of selected methods, including duration and stack trace.

Both are integrated into Java Flight Recorder (JFR), use bytecode instrumentation, and can be configured with filters. You do not need to modify the source code of the method being measured or attach an external Java agent just to enable this feature.

## 2. JEP 520 in Java 25: Official Feature and Scope

**JEP 520 — JFR Method Timing & Tracing** is part of JDK 25 and ships as a standard feature in Java 25. The two events belong to JFR, are not a preview API, and do not require `--enable-preview`.

JFR is the event collection framework built into the JDK. Each event has a timestamp and payload; duration events also have start and end times. JFR can be started with the JVM or enabled while the JVM is running, saving recordings to `.jfr` files for later analysis. [Oracle — What's New in JDK 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) · [Oracle — JDK 25 Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html)

JEP 520 focuses on **measuring and tracing invocations of selected methods**. It adds a diagnostic tool between two existing levels:

- Standard JFR sampling provides a broad view of JVM activity and frequently observed stacks.
- Method Timing/Tracing lets you target a specific class or a small set of methods, recording per-method timing and invocation details.

This scope fits well when you already have a relatively clear hypothesis—for example, suspecting `OrderRepository.findByTenant` or `PricingService.calculate`—and want to measure that method directly in a short recording.

### What This Feature Does Not Provide Out of the Box

`jdk.MethodTrace` performs **method tracing within a single JVM**. It does not automatically create distributed traces across multiple services, and it does not replace OpenTelemetry spans, trace context propagation, or service maps. Nor does it automatically record every parameter, return value, or local variable of a method. If you need business data, correlation IDs, or spans across HTTP/message boundaries, you must combine it with appropriate application instrumentation and observability.

## 3. Distinguishing Method Timing, Method Trace, and Sampling

| Mechanism | Observation Unit | Primary Data | Appropriate Questions |
|---|---|---|---|
| **`jdk.MethodTiming`** | Filtered methods, aggregated periodically | Invocation count, minimum, average, maximum time | Which methods have notable execution time? How is time distributed? |
| **`jdk.MethodTrace`** | Individual invocations of filtered methods | Timestamp, duration, thread, stack trace | Which specific invocation was slow, and where was it called from? |
| **JFR execution sampling** | Periodically sampled stacks | Methods/stacks appearing in samples | Where in the codebase is the CPU spending the most time? |
| **Custom JFR event** | Application-defined business boundaries | Application-chosen fields, timestamp/duration | What are the attributes and duration of a specific business operation or transaction? |

The two new events complement each other:

**Method Timing — aggregate:** counts invocations and aggregates timing per method over recording intervals, reporting minimum, average, and maximum.

**Method Trace — per invocation:** inspects individual invocations, the executing thread, and the stack trace leading to the method.

An effective workflow usually starts with `MethodTiming` to identify suspect methods, then enables `MethodTrace` for a few of those methods in a short recording. Enabling tracing on too many methods from the start can generate a huge number of events and increase overhead.

### 3.1. `jdk.MethodTiming` — Answering “Which Method Takes Time?”

`MethodTiming` provides per-method statistics, including:

- `invocations`: number of calls recorded during the aggregation interval.
- `minimum`: minimum duration.
- `average`: average duration.
- `maximum`: maximum duration.

The event is emitted on a configurable interval (`period`), so a recording may contain multiple snapshots of the same method across different intervals. This is aggregate data; you cannot deduce the exact request ID or arguments of an individual invocation from this event.

Illustrative example table:

| Method | Invocations | Minimum | Average | Maximum |
|---|---:|---:|---:|---:|
| `OrderService.create` | 42 | 2 ms | 18 ms | 95 ms |
| `PriceCalculator.calculate` | 42 | 0,3 ms | 4 ms | 27 ms |
| `OrderRepository.insert` | 42 | 1 ms | 12 ms | 80 ms |

These are hypothetical numbers to illustrate how to read the output. They show that `OrderRepository.insert` has a high maximum, but do not yet prove that the database is the root cause; you need to inspect traces, I/O events, lock waits, and request context.

### 3.2. `jdk.MethodTrace` — Answering “Which Call Was Slow and Where Did It Come From?”

`MethodTrace` records each invocation matching the filter. An event can provide:

- Instrumented method.
- Start time and duration.
- Executing thread.
- Stack trace along the method's call path.

Illustrative example:

```text
Method Trace
Start Time   Duration   Event Thread           Method
10:21:05     82 ms      http-worker-3           OrderRepository.insert
10:21:05     12 ms      http-worker-5           OrderRepository.insert
10:21:06     91 ms      http-worker-2           OrderRepository.insert
```

You can compare invocations and inspect stack traces to see whether a slow invocation originated from `OrderService.create`, a background job, or another caller. The stack trace shows the call path, but does not by itself explain input data or database state.

### 3.3. Do Not Confuse Elapsed Time with CPU Time

The time measured by `MethodTiming`/`MethodTrace` is execution time close to **elapsed/wall-clock time**, including wait intervals while the method is running, not just the CPU cycles consumed by the method. A method waiting on a database for 70 ms can report a 70 ms duration even though the CPU only worked for a small fraction of that time.

If the question is “how long did the method wait/run?”, method timing is useful. If the question is “how much CPU time was actually spent?”, you need CPU profiling/sampling and appropriate tools. JFR CPU-Time Profiling in JDK 25 is an **experimental** feature and is only supported on Linux in this release; do not treat it as a stable API replacement for Method Timing.

## 4. Choosing Measurement Targets: From Symptoms to Method Filters

Method measurement is most useful when you have a specific hypothesis. Before creating a recording, write down:

1. **Symptom:** Did p95 increase, is startup slow, does a single endpoint have high latency, or did throughput drop?
2. **Scope:** One class, one method, a group of methods, or a workflow?
3. **Measurement boundary:** Time during a request, within a transaction, during startup, or in a batch job?
4. **Workload:** Which request types, data sizes, and concurrency levels need to be representative?
5. **Recording duration:** Long enough to observe real invocations, but not unnecessarily long.
6. **Control conditions:** Same artifact, configuration, data, and load level when comparing before/after.

Example: p95 of `POST /orders` rises from 120 ms to 450 ms. Tracing the entire application would be too broad. Start with `OrderService.create`, `PricingService.calculate`, and `OrderRepository.insert`; once `MethodTiming` points to a method with an abnormal maximum/average, enable `MethodTrace` for that method alone.

### 4.1. Choosing Methods by Target

| Goal | Filter to Consider |
|---|---|
| Measure a single service method | `com.example.order.OrderService::create` |
| Track every method in a class | `com.example.order.OrderService` |
| Investigate constructors | `com.example.order.OrderService::<init>` |
| Investigate static initializers | `com.example.order.OrderService::<clinit>` |
| Track methods sharing an annotation | `@com.example.TraceTarget` |
| Select multiple points in a call chain | Targets separated by `;` |

The method filter is applied to the selected classes/methods. For overloads, filtering by method name does not specify parameter signatures; note that all overloads with the same name may match. Verify the event metadata and recording results to confirm the exact set of instrumented methods.

## 5. Method Filters and Key Settings to Understand

JDK 25 allows configuring filters for `jdk.MethodTrace` and `jdk.MethodTiming`. A filter can contain one or more targets:

- Fully qualified class name, e.g., `com.example.OrderService`.
- Class and method name, e.g., `com.example.OrderService::create`.
- Method name without a class, e.g., `::close`.
- Annotation, e.g., `@com.example.TraceTarget`.

Multiple targets are separated by a semicolon (`;`). For example:

```text
com.example.OrderService::create;com.example.PaymentService::authorize
```

Important settings:

| Setting | Meaning | Usage |
|---|---|---|
| `enabled` | Enable/disable the event | Enable only the events you need |
| `filter` | Select class/method/annotation | Restrict instrumentation to the code path being measured |
| `threshold` | Omit events shorter than threshold | Reduce event noise when focusing only on outliers |
| `period` | Interval for emitting aggregate events | Primarily used with `jdk.MethodTiming` |
| `stackTrace` | Whether to record stack traces | Enable for traces when callers need to be identified |
| `throttle` | Limit event rate | Curb event volume from very high-frequency methods |

Duration units can use `ns`, `us`, `ms`, `s`, and other time units supported by JFR. For example, `threshold=5 ms` records only invocations whose duration reaches the threshold. A value of `0` means no duration threshold.

**Do not set the threshold too high right away.** If the threshold is 50 ms, every 20 ms invocation is excluded from the recording; you could miss a high-frequency bottleneck where each call is only moderately slow. Start with a low threshold in a short recording, observe the event volume, and adjust to match your goal.

The JDK 25 API documentation defines the filter grammar, threshold, period, stack trace, and throttle in the `jdk.jfr` package. [Java SE 25 — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html)

## 6. Enabling Method Timing and Method Trace from the Command Line

These events can be enabled at JVM startup with `-XX:StartFlightRecording`. This approach works well when reproducing a bug from launch, or when measuring startup methods, constructors, or static initializers.

### 6.1. Timing Methods Only

Example tracking a specific method:

```bash
java -XX:StartFlightRecording=method-timing='com.example.OrderService::create',filename=method-timing.jfr,dumponexit=true \
     -jar orders-service.jar
```

`method-timing` accepts a filter target. JFR records timing statistics for the selected method; `method-timing.jfr` is written when the JVM exits.

If you need to track the whole class, change the filter to `com.example.OrderService`. If you need multiple methods, use the filter syntax supported by JFR.

### 6.2. Tracing Individual Invocations

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter=com.example.OrderService::create,filename=method-trace.jfr,dumponexit=true \
     -jar orders-service.jar
```

JFR records `jdk.MethodTrace` events for methods matching the filter. To trace multiple points in a call chain:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.OrderService::create;com.example.PaymentService::authorize',filename=method-trace.jfr,dumponexit=true \
     -jar orders-service.jar
```

When using a multi-target filter, wrap the filter in quotes appropriate for your shell so `;` is not interpreted as a command separator.

### 6.3. Combining Both Events in One Recording

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter=com.example.OrderService::create,method-timing='com.example.OrderService::create',filename=methods.jfr,dumponexit=true \
     -jar orders-service.jar
```

This lets you inspect both aggregate statistics and individual invocations over the same time window. If you only need to locate suspect methods first, start with Method Timing and then run a separate, shorter Method Trace recording to limit data volume.

**Note:** `-XX:StartFlightRecording` syntax separates multiple options with commas. If a filter name or value contains commas, spaces, or shell delimiters, quote it appropriately for the shell you are using. On Windows PowerShell, verify JVM argument quoting rather than copying Linux shell syntax verbatim.

## 7. Enabling JFR on a Running JVM with `jcmd`

When an application is already running, you do not need to restart it just to start a recording. `jcmd` sends diagnostic commands to a local JVM. The command must run on the same machine and typically as the same effective user/group that launched the process.

### 7.1. Finding the PID and Starting a Recording

```bash
jcmd -l
```

Suppose the application PID is `12345`:

```bash
jcmd 12345 JFR.start name=method-trace settings=profile filename=methods.jfr duration=60s \
  jdk.MethodTrace#enabled=true \
  jdk.MethodTrace#filter=com.example.OrderService::create \
  jdk.MethodTrace#threshold=2ms \
  jdk.MethodTrace#stackTrace=true \
  jdk.MethodTrace#throttle=100/s \
  jdk.MethodTiming#enabled=true \
  jdk.MethodTiming#filter=com.example.OrderService \
  jdk.MethodTiming#period=1s
```

In `JFR.start`, event settings are passed in the form `event-name#setting=value`. `settings=profile` supplies the baseline event set; the additional settings configure the two method events. The recording stops after 60 seconds as specified by `duration`.

To check recording status:

```bash
jcmd 12345 JFR.check name=method-trace
```

If `duration` is not specified, you can stop the recording manually:

```bash
jcmd 12345 JFR.stop name=method-trace filename=methods.jfr
```

### 7.2. When to Use `jcmd` vs. JMC?

- **`jcmd`:** quick CLI operation, well suited for runbooks or headless server environments.
- **JDK Mission Control (JMC):** choose recording templates, adjust event settings via UI, and inspect timelines, stack traces, and analysis tables.
- **Startup flags:** ideal when recording must start before application code executes, such as investigating startup or static initializers.

`jcmd` must be able to access the target JVM with appropriate OS permissions. In containers, PIDs and namespaces may differ from the host; run the tool inside the target container or use a platform-approved management mechanism.

## 8. Controlling Recordings via the JFR API

When you want a recording to wrap only a test workflow or a specific block of code, use `jdk.jfr.Recording`. This API suits test harnesses, benchmark harnesses, or internal tooling.

```java
import java.nio.file.Path;
import java.util.Map;

import jdk.jfr.Configuration;
import jdk.jfr.Recording;

public final class MethodRecordingExample {

    public static void recordOrderCreation() throws Exception {
        try (Recording recording =
                     new Recording(Configuration.getConfiguration("profile"))) {

            recording.setName("order-method-timing");
            recording.setSettings(Map.of(
                    "jdk.MethodTiming#enabled", "true",
                    "jdk.MethodTiming#filter",
                    "com.example.OrderService",
                    "jdk.MethodTiming#period", "1 s",
                    "jdk.MethodTiming#threshold", "0 ns",

                    "jdk.MethodTrace#enabled", "true",
                    "jdk.MethodTrace#filter",
                    "com.example.OrderService::create",
                    "jdk.MethodTrace#threshold", "2 ms",
                    "jdk.MethodTrace#stackTrace", "true",
                    "jdk.MethodTrace#throttle", "100/s"
            ));

            recording.setDestination(Path.of("methods.jfr"));
            recording.start();

            runRepresentativeOrderWorkload();

            recording.stop();
        }
    }

    private static void runRepresentativeOrderWorkload() {
        // Invoke the application workflow to be measured.
    }
}
```

The example above enables Method Timing for the entire `OrderService` class and Method Trace solely for `OrderService.create`. You can adjust filters and thresholds to match your goal. `Recording` closes automatically on exiting the `try` block; `stop()` completes the recording and writes the destination file.

If the application uses named modules and calls the JFR API directly, declare the module dependency:

```java
module com.example.orders {
    requires jdk.jfr;
}
```

### 8.1. Verifying Events Are Actually Enabled

Before running a long workload, verify:

- `jdk.MethodTiming#enabled` and `jdk.MethodTrace#enabled` are `true`.
- The filter matches the exact package/class/method names.
- The recording is in the running state before invoking the workload.
- The destination file is writable.
- The recording duration covers the invocations to be measured.

If the filter has a wrong class name or the method is never called during the recording, the file can still be valid yet lack the expected method events. Do not conclude the feature is broken merely from a small `.jfr` file.

## 9. Reading Results with `jfr` and JDK Mission Control

JDK 25 provides the `jfr` command to inspect, filter, summarize, and verify recordings.

### 9.1. Viewing the Recording Summary

```bash
jfr summary methods.jfr
```

This command reports event counts and data sizes. Verify whether `jdk.MethodTiming` and `jdk.MethodTrace` were recorded before diving deeper.

### 9.2. Viewing the Method Timing Table

```bash
jfr view method-timing methods.jfr
```

The `method-timing` view displays a per-method summary table, typically showing invocation count, minimum, average, and maximum. Use it to find methods with high maximums or high averages in the measured workload.

### 9.3. Viewing Individual Method Trace Invocations

```bash
jfr view jdk.MethodTrace methods.jfr
```

This view shows timestamps, durations, threads, stack traces, and methods. When you need to inspect raw events or filter in greater detail:

```bash
jfr print --events jdk.MethodTiming,jdk.MethodTrace --stack-depth 20 methods.jfr
```

`jfr print` prints event contents; `--stack-depth` controls how many stack trace frames are displayed. You can export JSON for automated processing:

```bash
jfr print --json --events jdk.MethodTrace methods.jfr
```

### 9.4. Analyzing with JDK Mission Control

Open the `.jfr` file in JMC to inspect the recording as tables, timelines, and stack traces. For Method Trace, start from the methods with large durations and follow caller stacks to find call sites. For Method Timing, compare count/min/avg/max and the intervals across snapshots.

JMC is a recording analysis tool; you do not need to install JMC on production servers if you only collect `.jfr` files via JVM/JFR and transfer them to a controlled analysis machine.

## 10. Investigation Workflow: From Aggregates to Specific Invocations

A controlled workflow can proceed as follows:

```mermaid
flowchart TD
    A["Identify slow endpoint / workflow"] --> B["Capture baseline JFR recording"]
    B --> C["Enable Method Timing for suspect class"]
    C --> D["Inspect min / avg / max / invocation count"]
    D --> E{"Any suspect methods?"}
    E -->|No| F["Inspect I/O, locks, GC, CPU sampling"]
    E -->|Yes| G["Enable Method Trace for 1-3 methods"]
    G --> H["Inspect duration and stack trace per call"]
    H --> I["Correlate caller, thread, and workload"]
    I --> J["Fix root cause and re-record same workload"]
    J --> K["Compare before / after"]
```

Example: `OrderRepository.insert` has a maximum of 90 ms while its average is only 8 ms. This indicates outliers, though it is not yet enough to conclude the method itself is faulty. Enable Method Trace for that method over a short window, then check:

- Do the slow invocations happen on the same thread?
- Does the stack trace pass through any transaction interceptor, retry, or proxy?
- Do slow invocations coincide with socket reads, monitor waits, or thread parks?
- Were the workload, payload size, or concurrency level different?
- Were multiple concurrent invocations waiting on the same resource?

After changing code or configuration, re-run the same workload and compare recordings. Only treat a change as an improvement when latency, throughput, and related metrics improve without increasing errors or causing excessive resource usage.

## 11. Measurement Cost and How to Limit Overhead

Method Timing/Tracing uses bytecode instrumentation on selected methods. Overhead therefore depends on the number of methods, call frequency, threshold, stack trace collection, and recording duration. While JFR in general can run with low overhead, you should not extrapolate default recording overhead figures to a recording that instruments many methods.

Factors that make a recording heavier:

- Overly broad filters, such as enabling tracing for an entire package containing many hot methods.
- Methods invoked tens of thousands or millions of times per second.
- `threshold=0 ns`, causing even very short invocations to be recorded.
- Enabling stack traces for a huge number of invocations.
- Not bounding recording duration, size, or event rate.
- Running tracing alongside multiple other agents/profilers that modify bytecode or measurement behavior.

### 11.1. Ways to Reduce Cost

1. Start with a single class or 1–3 specific methods.
2. Use `MethodTiming` first to identify suspect methods.
3. Enable `MethodTrace` in a short recording focused on those methods.
4. Set a threshold sufficient to filter out unneeded events.
5. Use `throttle` when a method has very high frequency and the goal is to sample a bounded number of invocations.
6. Enable stack traces only when you need to identify callers.
7. Capture a baseline without method tracing and compare it against the traced recording on the same workload.
8. Monitor throughput, p95/p99, CPU, allocation, and file size while measuring.

Example bounded configuration:

```text
jdk.MethodTrace#enabled=true
jdk.MethodTrace#filter=com.example.OrderService::create
jdk.MethodTrace#threshold=5ms
jdk.MethodTrace#stackTrace=true
jdk.MethodTrace#throttle=100/s

jdk.MethodTiming#enabled=true
jdk.MethodTiming#filter=com.example.OrderService
jdk.MethodTiming#period=1s
```

Threshold and throttle serve different purposes: threshold drops events based on duration; throttle limits the number of events emitted per unit of time. Neither replaces a narrow filter.

### 11.2. Do Not Enable Continuous Method Tracing on Every Method by Default

For continuous low-cost recordings, prefer an appropriate baseline JFR configuration. Method Trace should normally be enabled deliberately when investigating a specific method or workflow. If you intend to keep a long-running recording, test its overhead under realistic workload and enforce size/retention limits.

## 12. Interpreting Results Without Drawing False Conclusions

### 12.1. Duration Does Not Equal CPU Time

If `OrderRepository.insert` takes 80 ms, that time may include:

- Waiting to acquire a connection from the pool.
- Waiting for the database response.
- Waiting on a lock or thread scheduling.
- Executing Java code and processing data.
- Child methods invoked inside it.

JFR Method Timing/Trace gives elapsed duration. To find where time is blocked, correlate with events such as `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, `jdk.ThreadSleep`, GC events, and execution samples. Oracle recommends using I/O, monitor, and thread-stalling events to distinguish wait bottlenecks from code/CPU bottlenecks. [Oracle — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)

### 12.2. Do Not Sum Parent and Child Method Times as Independent Parts

Suppose:

```text
OrderService.create()       100 ms
  PricingService.calculate() 30 ms
  OrderRepository.insert()   60 ms
```

`OrderService.create()` typically includes the execution time of its child methods. Adding `100 + 30 + 60` double-counts the child time. Inspect the caller/callee relationship and distinguish **inclusive time** (including child methods) from **exclusive/self time** (remaining time spent in the parent method itself).

Method Trace provides invocation stacks and durations; when analyzing, treat nested invocations as a call tree rather than independent rows to be summed.

### 12.3. Method Timing Is Not a Per-Request Percentile

Method Timing's `minimum`, `average`, and `maximum` are per-method statistics over recording intervals. They do not automatically tell you endpoint p95/p99 latency, nor do they associate individual invocations with a request ID.

If you need request-level latency percentiles, use request-layer metrics/tracing or custom events designed around business boundaries. Use Method Timing to locate methods with unusual durations; use Method Trace to examine specific invocations and stacks.

### 12.4. Threshold Changes the Dataset

If you set `threshold=20ms`, invocations under 20 ms are excluded from events. The average/min/max in the recording then reflect **only invocations exceeding the threshold**, not all calls. Do not treat thresholded statistics as if they represent the full distribution.

### 12.5. Stack Traces Do Not Contain All Method Data

A stack trace shows the method call path at the time of the event. It does not automatically record method arguments, return values, SQL parameters, or local variables. If you need business context, add a custom JFR event or correlate with application tracing/metrics; avoid stuffing sensitive payloads into events.

## 13. Combining Method Events with Custom JFR Events

Method Timing/Trace works well for identifying which method is slow. If you want to tie timing to a business operation such as `order.checkout`, you can create a custom JFR event at the use-case boundary and attach permitted metadata.

Example:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.OrderCheckout")
@Label("Order Checkout")
@Category({"Application", "Orders"})
class OrderCheckoutEvent extends Event {
    @Label("Channel")
    String channel;
}
```

Using the event in code:

```java
void checkout(String channel) {
    OrderCheckoutEvent event = new OrderCheckoutEvent();

    if (!event.isEnabled()) {
        performCheckout(channel);
        return;
    }

    event.channel = channel;
    event.begin();
    try {
        performCheckout(channel);
    } finally {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
```

Custom events provide business boundaries and application-chosen fields. Method Trace can reveal that `PaymentService.authorize` took time during that operation; the custom event puts the invocation into the `OrderCheckout` context.

Never put passwords, access tokens, card numbers, session cookies, or personal payloads into JFR events. Use pseudonymous IDs or approved correlation IDs, and restrict read access to recording files.

## 14. Protecting `.jfr` Files and Observability Data

A recording can contain internal class/package names, methods, thread names, stack traces, file paths, I/O details, and custom fields written by the application. This data can reveal architecture or operational information.

When collecting recordings in staging/production:

- Store files in a directory readable only by the operations team.
- Transfer files over secure channels and limit retention time.
- Do not commit `.jfr` files to repositories or attach them publicly.
- Review custom event fields to eliminate secrets/PII.
- When sharing a processed recording, consider using `jfr scrub` to remove sensitive events/threads/categories.
- Keep metadata about JDK vendor/build, runtime options, artifact version, and workload so analysts understand the measurement conditions.

Example removing an event group that does not need to be shared:

```bash
jfr scrub --exclude-events jdk.InitialSystemProperty input.jfr output-scrubbed.jfr
```

`jfr scrub` supports filtering by event, category, and thread; scrubbing does not replace data classification policies. Inspect the output recording before sharing to ensure no sensitive fields remain.

## 15. Common Issues and Troubleshooting

| Symptom | Possible Cause | Investigation Step |
|---|---|---|
| Recording has no `jdk.MethodTiming` | Event not enabled, wrong filter, or method never called | Check event settings, filter, and workload |
| Recording has no `jdk.MethodTrace` | Wrong filter, threshold too high, or event not enabled | Enable `jdk.MethodTrace#enabled`, verify exact class/method |
| Method Timing present but no traces | Only timing enabled, or traces filtered by threshold/throttle | Check settings of both events separately |
| `.jfr` file grows very quickly | Filter too broad, very hot method, low threshold | Limit methods, duration, threshold, and throttle |
| Application noticeably slower during measurement | Instrumentation/stack traces adding overhead | Narrow filter, shorten duration, measure baseline, check settings |
| Method has high maximum without clear reason | Duration includes waits or child methods | Correlate I/O, lock, thread events, and Method Trace |
| Low Method Timing average but high endpoint p99 | Method aggregates do not represent per-request latency | Use request metrics/traces, inspect outliers with Method Trace |
| Stack trace not deep enough | Stack depth limited on print | Use a larger `jfr print --stack-depth`; avoid unnecessary increases |
| `jcmd` cannot connect to JVM | Different user, PID/container namespace, or remote JVM | Run in the same host/container with proper permissions |
| Cannot read `method-timing` view | Using `jfr` from an older JDK, or view/event absent in recording | Use JDK 25 `jfr`, check `jfr view types` and `jfr summary` |
| Recording file cannot be opened | File not stopped/dumped or incomplete write | Check recording state, use `JFR.stop`/`JFR.dump` properly |

### Quick Diagnostic Sequence

1. Confirm the JVM and `jfr`/`jcmd` belong to the appropriate JDK 25.
2. Confirm the recording is running and the right events are enabled.
3. Verify the filter matches actual classes/methods.
4. Check threshold, period, and throttle.
5. Run a workload that invokes the selected methods.
6. Use `jfr summary`, `jfr view`, and `jfr print` to verify events.
7. If data is present but does not yet explain latency, correlate with I/O, locks, GC, thread states, and request-level metrics.

## 16. Practice Exercises and Completion Criteria

### Exercise 1 — Choosing the Right Event

An endpoint has high p95, but it is unclear which method is responsible. Explain why you should start with `jdk.MethodTiming`, and then select one method to enable `jdk.MethodTrace`. State what data you expect from each event.

### Exercise 2 — Method Filters

Write filters to:

- Measure all of `com.example.order.OrderService`.
- Trace only `com.example.order.OrderService.create`.
- Trace `create` and `com.example.payment.PaymentService.authorize`.
- Track the constructor of `OrderService`.

Explain how multiple targets are separated and what `<init>` means.

### Exercise 3 — Reading Results

A recording shows `OrderService.create` average 20 ms, maximum 140 ms; `OrderRepository.insert` average 12 ms, maximum 130 ms. Propose next steps to determine whether the extra time is spent in the database, a lock, or Java code. Explain why you must not sum the two maximums to compute total latency.

### Exercise 4 — Measuring a Running Process

A production JVM has been running since morning. Write the `jcmd` command to start a 60-second recording with `jdk.MethodTrace` on `PaymentService.authorize`, a 5 ms threshold, and stack traces enabled; then describe how to check and stop the recording.

### Exercise 5 — Controlling Overhead

A method is called 50,000 times/second. The team enabled Method Trace with threshold 0 and stack traces for the entire class, causing large recording files and increased latency. Propose ways to cut overhead while retaining the ability to find slow invocations.

### Exercise 6 — Combining with Custom Events

A `checkout` workflow calls multiple services and needs total duration broken down by sales channel. Design a custom JFR event with a `channel` field, use Method Trace to locate slow child methods, and list what data should not be placed in the event.

### Passing Criteria

You have completed this lesson when you can:

1. Explain JEP 520 and the two events `jdk.MethodTiming` and `jdk.MethodTrace` in JDK 25.
2. Distinguish per-method aggregate statistics from per-invocation traces.
3. Distinguish elapsed duration from CPU time and recognize the role of sampling.
4. Write class/method/annotation filters and configure threshold, period, stack trace, and throttle.
5. Create recordings from the command line, `jcmd`, and the JFR `Recording` API.
6. Read recordings with `jfr summary`, `jfr view`, `jfr print`, and JMC.
7. Avoid double-counting parent/child method times, and avoid inferring p95/p99 from Method Timing aggregates.
8. Limit overhead with narrow filters, short recordings, and deliberate settings.
9. Protect `.jfr` files and avoid writing secrets/PII into custom events.

### References

1. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): goals and the two new events in JDK 25.
2. [Inside Java — What's New in Java 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): command-line examples for Method Trace, Method Timing, and `jfr view`.
3. [Java SE 25 — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings, filter grammar, threshold, period, stackTrace, and throttle.
4. [Java SE 25 — `Event`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): `begin`, `end`, `commit`, `isEnabled`, and `shouldCommit`.
5. [Oracle JDK 25 — The `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `print`, `view`, `configure`, `metadata`, `summary`, and `scrub`.
6. [Oracle JDK 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and event settings.
7. [Oracle JDK 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): overhead, I/O, monitor waits, thread stalls, and bottleneck analysis.
8. [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, JDK Mission Control, and recording templates.

> **Currentness Note:** Method Timing & Tracing is a JDK 25 feature via JEP 520 and requires no preview flag. JFR CPU-Time Profiling (JEP 509) remains experimental in JDK 25 and is only supported on Linux; do not use it as a default replacement for Method Timing. JMC is the recording analysis tool, while JFR/JDK tools handle data collection.
