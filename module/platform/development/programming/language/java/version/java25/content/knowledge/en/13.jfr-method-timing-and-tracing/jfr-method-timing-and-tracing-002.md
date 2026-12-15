# Selecting Methods to Time or Trace Based on Specific Diagnostic Questions

## 1. Goal: Start from a Question, Not from a Method List

In **JAVA_VERSION_JAVA25**, Java Flight Recorder (JFR) is the tool for observing the JVM and applications through timestamped events. Java 25 adds **JEP 520 — JFR Method Timing & Tracing**, enabling targeted timing or per-call recording of specific methods via two new events:

- `jdk.MethodTiming`: aggregates invocation counts and minimum, average, and maximum times for each selected method.
- `jdk.MethodTrace`: records individual invocations, including timestamp, duration, thread, and stack trace.

This lesson guides you on choosing the right method or group of methods based on a diagnostic question. A JFR recording can hold a large amount of data; enabling instrumentation across an entire application without a hypothesis easily produces large recordings, raises overhead, and makes results hard to interpret.

**Version Scope:** JEP 520 is an official feature in JDK 25. The examples use HotSpot JDK 25 and do not require preview flags. When using a different JVM distribution or GraalVM Native Image, verify whether JFR method instrumentation is supported on that specific runtime.

After this lesson, you can:

1. Translate a performance question into a measurable method scope.
2. Distinguish method timing, method tracing, and CPU sampling.
3. Select classes, methods, constructors, class initializers, or annotations as filters.
4. Create short recordings with `jdk.MethodTiming` or `jdk.MethodTrace`.
5. Correctly read invocation counts, min/average/max, durations, and stack traces.
6. Control event volume, overhead, and sensitive data when investigating in staging or production.

## 2. Write the Diagnostic Question Before Selecting Methods

A good question describes the **symptom**, the **subject to examine**, and the **type of evidence required**.

| Real-World Question | What Needs to Be Known | How to Start |
|---|---|---|
| The order-creation endpoint is consistently slower than lookup endpoints | Execution time and call count of the order-creation handler method | `jdk.MethodTiming` on the suspect service method |
| The same method sometimes runs in 5 ms and sometimes in 2 s | Slow invocations and their call paths | `jdk.MethodTrace` with a narrow filter and appropriate threshold |
| Startup takes a long time before accepting requests | Which class initializers spend significant time | `jdk.MethodTiming` with `::<clinit>` |
| A specific object's constructor is called too frequently | Invocation count and constructor duration | `jdk.MethodTiming` with `::<init>` |
| Unclear which methods are consuming CPU | Stack sample distribution across threads running Java code | Start with `jdk.ExecutionSample` and JFR profile |
| A method has a long duration but low CPU usage | Time spent waiting on I/O, locks, or thread parking | Combine MethodTiming with socket/monitor/park events |
| Need to know which of several endpoints are being invoked | Methods annotated as endpoints | Filter by annotation, e.g., `@jakarta.ws.rs.GET` |
| Requests span multiple services or multiple JVMs | Cross-service trace relationships | Use distributed tracing; JFR method trace observes only one JVM |

Before running a recording, write down a statement like:

> Over 60 seconds of representative load, determine how many times `OrderService.createOrder` is called, its average/maximum duration, and which call paths invocations over 100 ms take.

This statement already specifies the method, measurement type, recording window, and trace condition. You do not need to enable method tracing for an entire package to answer such a narrow question.

## 3. JEP 520's Two New Events Do Two Different Jobs

### 3.1. `jdk.MethodTiming` — Per-Method Time Statistics

`jdk.MethodTiming` aggregates data across invocations of selected methods. Results include:

- **Method:** method matched by the filter.
- **Invocations:** number of times the method was called in the aggregation interval.
- **Minimum Time:** estimated minimum duration.
- **Average Time:** estimated average duration.
- **Maximum Time:** estimated maximum duration.

Events are emitted periodically per JFR chunk. It helps answer aggregate questions such as “how many times was this method called, and how long does it typically take?”.

This metric is **estimated wall-clock execution time**, including time spent waiting inside the method. It is not CPU time. For instance, a method calling a database that takes 300 ms waiting on a socket still shows a large wall-clock duration even if the CPU only worked for a small fraction of that time.

### 3.2. `jdk.MethodTrace` — Recording Individual Invocations

`jdk.MethodTrace` records each invocation of the selected methods. An event can provide:

- **Start Time:** when the invocation began.
- **Duration:** how long the invocation lasted.
- **Event Thread:** thread executing the method.
- **Method:** invoked method.
- **Stack Trace:** call path at the time of invocation.

This event helps locate outlier calls. For example, `createOrder` has 1,000 invocations, most of them fast, yet a few take over a second; MethodTrace reveals each slow invocation along with its call path.

### 3.3. Quick Comparison

| Criterion | `jdk.MethodTiming` | `jdk.MethodTrace` |
|---|---|---|
| Data granularity | Aggregated per method | Per invocation |
| Invocation count | Yes | Can count emitted events |
| Min/average/max | Yes | Individual event durations available for analysis |
| Per-invocation stack trace | No | Yes |
| Per-invocation thread | No | Yes |
| Best suited for | Finding methods with high average/max times, checking call counts | Locating slow invocations, distinguishing call paths, identifying threads |
| Recording size | Typically smaller due to aggregation | Can grow rapidly for frequently called methods |
| Typical question | “Which method takes the most time overall?” | “Along which path did this slow call happen?” |

`MethodTiming` does not store a separate event for every invocation; `MethodTrace` stores an event per invocation matching the filter. You can use timing first to identify suspect methods, then trace those methods in a short recording.

```mermaid
flowchart TD
    A["Diagnostic question"] --> B{"Suspect method already known?"}
    B -->|"No"| C["JFR profile / ExecutionSample<br/>find prominent code areas"]
    C --> D["Select specific class or method"]
    B -->|"Yes"| D
    D --> E["MethodTiming<br/>call count + min/avg/max"]
    E --> F{"Abnormal invocations?"}
    F -->|"No"| G["Evaluate workload and other bottlenecks"]
    F -->|"Yes"| H["MethodTrace<br/>duration + thread + stack trace"]
    H --> I["Correlate I/O, locks, call paths"]
```

## 4. Distinguishing Method Instrumentation from Sampling

Not every method-related question requires JEP 520.

### 4.1. Sampling: Finding Where CPU Is Running

`jdk.ExecutionSample` periodically captures stack samples of threads executing Java code. This is the right approach when you do not yet know where the bottleneck is:

- You can inspect Hot Methods and Call Tree in JDK Mission Control.
- Methods appearing frequently in samples are typically code areas consuming a large share of runtime.
- Sampling is statistical; an infrequently called method that is very slow per call may not appear often enough in samples.
- Threads waiting on I/O, sleeping, or waiting on locks are not counted as executing Java code in `ExecutionSample`.

### 4.2. Method Timing/Tracing: Measuring Selected Methods

JEP 520 uses instrumentation to time or trace methods matching a filter. It can observe rare or highly variable invocations that sampling easily misses, though you must choose methods carefully because instrumentation adds work to the execution path.

| Scenario | Recommended Choice |
|---|---|
| Unsure which code area causes high CPU | JFR sampling |
| Method known and want time statistics | MethodTiming |
| Method known and want per-call inspection | MethodTrace |
| Want to know where threads are blocked | JFR socket, monitor, park, and thread events |
| Want to measure a small algorithm under controlled conditions | JMH benchmark |
| Want to track requests across multiple services | Distributed tracing such as OpenTelemetry |

**Do not use MethodTiming to conclude a CPU hotspot.** A method can have high wall-clock time because it is waiting on a database, network, or lock. In that case, also inspect events like `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, and `jdk.ThreadPark`.

## 5. Selecting Methods with JEP 520 Filters

Both `jdk.MethodTiming` and `jdk.MethodTrace` support filters using the same grammar. A filter consists of one or more targets; multiple targets are separated by a semicolon `;`.

| Target Type | Syntax | Meaning |
|---|---|---|
| Class | `com.example.OrderService` | Selects methods belonging to that class |
| Method in class | `com.example.OrderService::createOrder` | Selects methods named `createOrder` in that class |
| Method name across classes | `::close` | Selects methods named `close` in matching classes |
| Constructor | `com.example.OrderService::<init>` | Selects the class's constructors |
| Static initializer | `com.example.OrderService::<clinit>` | Selects the class's static initializer |
| Annotation | `@jakarta.ws.rs.GET` | Selects methods carrying that annotation |

### 5.1. Selecting a Class When the Exact Method Is Unknown

Example:

```text
com.example.checkout.OrderService
```

A class filter is appropriate when you have narrowed down a suspect class but do not yet know which method inside it is slow. However, classes with many methods or high-frequency methods can make the recording large; use only over short intervals and monitor event counts.

### 5.2. Selecting a Specific Method

Example:

```text
com.example.checkout.OrderService::createOrder
```

This is a strong choice once the question identifies the suspect point. Method-name filters do not specify parameter signatures; if a class has multiple overloads with the same name, inspect which overloads appear in the results.

The JEP 520 filter grammar has no syntax for selecting overloads by parameter types. If a class has multiple `createOrder(...)` methods, `com.example.OrderService::createOrder` can match multiple overloads; check the Method field in the output to tell them apart. If you need to separate them by parameters, use distinct method names, dedicated annotations, or business events with suitable metadata.

### 5.3. Selecting Constructors and Static Initializers

Use `::<init>` to investigate object construction cost; use `::<clinit>` to find static initializers slowing down startup.

```text
com.example.cache.CacheEntry::<init>
com.example.cache.CacheRegistry::<clinit>
```

A class initializer runs only when the class is initialized under JVM rules, so run the recording during the exact startup phase you need to investigate.

### 5.4. Selecting by Annotation

For example, in a JAX-RS application where you want to observe GET handlers:

```text
@jakarta.ws.rs.GET
```

Annotation filters let you apply the same question across a group of framework-marked methods. Use the exact fully qualified annotation name matching your application's actual dependencies.

### 5.5. Combining Multiple Targets

Example:

```text
com.example.checkout.OrderService::createOrder;com.example.payment.PaymentService::authorize
```

The semicolon represents a union: methods matching any target are recorded. When placing a filter in a shell or command line, quote the entire argument so the shell does not treat the semicolon as a command terminator.

**Do not expand filters on a whim.** Start with one class or method. Only add targets when you have a specific hypothesis that a related execution path also needs comparison.

## 6. Using MethodTiming for Aggregate Duration

Suppose `com.example.checkout.OrderService::createOrder` is already suspected. Create a 60-second recording with Java 25:

```bash
java '-XX:StartFlightRecording=method-timing=com.example.checkout.OrderService::createOrder,filename=method-timing.jfr,duration=60s,dumponexit=true' -jar app.jar
```

After the recording finishes, view the report:

```bash
jfr view method-timing method-timing.jfr
```

The Method Timing report displays columns similar to:

```text
Timed Method                         Invocations  Minimum Time  Average Time  Maximum Time
------------------------------------------------------------------------------------------
OrderService.createOrder(...)        120          2.1 ms        18.4 ms       240.0 ms
```

The numbers above only illustrate how to read the output, not benchmarks of a real application.

How to interpret:

- **High Invocations:** the method is called frequently. Review call frequency, batching, and unnecessary repeated calls.
- **High Average Time:** most invocations carry significant cost; inspect internal logic and dependencies.
- **Maximum Time much higher than Average:** a subset of invocations are slow; use MethodTrace to find outliers.
- **Low Minimum but high Maximum:** duration varies with input data, cache hits/misses, contention, or external dependencies.
- **Low Average but very high call count:** the method's cumulative load can still be substantial; examine call frequency and accumulated cost.

MethodTiming provides min/average/max and invocation counts per method. If clock resolution is insufficient, some timing fields may be undefined; do not interpret missing values as zero time.

## 7. Using MethodTrace to Inspect Individual Invocations

Once MethodTiming shows that `createOrder` has a high maximum, trace that specific method:

```bash
java '-XX:StartFlightRecording:jdk.MethodTrace#filter=com.example.checkout.OrderService::createOrder,filename=method-trace.jfr,duration=60s' -jar app.jar
```

View the events:

```bash
jfr view --cell-height 30 --width 200 jdk.MethodTrace method-trace.jfr
```

Or print detailed events with longer stack traces:

```bash
jfr print --events jdk.MethodTrace --stack-depth 20 method-trace.jfr
```

An illustrative event:

```text
jdk.MethodTrace {
  startTime = 10:42:18.120
  duration = 240.0 ms
  eventThread = "http-nio-8080-exec-7"
  method = com.example.checkout.OrderService.createOrder(...)
  stackTrace = [
    com.example.checkout.OrderService.createOrder(...)
    com.example.checkout.CheckoutController.submit(...)
    ...
  ]
}
```

Compare multiple invocations:

- Which stack path do fast invocations typically follow?
- On which threads do slow invocations appear?
- Are integration calls, fallbacks, or transaction interceptors present only on slow calls?
- Does duration correlate with socket reads, monitor waits, or thread parks?

MethodTrace stack traces reveal the call path at invocation time. They do not automatically capture method arguments, return values, object state, or full request data. If you need business data, add appropriate application events and guard sensitive information.

## 8. Limiting Event Volume with Thresholds and Narrow Filters

`jdk.MethodTrace` can emit an event for every invocation matching the filter. If a method is invoked tens of thousands of times per second, the recording grows rapidly.

You can record only invocations with duration of 10 ms or longer:

```bash
java '-XX:StartFlightRecording:jdk.MethodTrace#filter=com.example.checkout.OrderService::createOrder,jdk.MethodTrace#threshold=10ms,filename=slow-create-order.jfr,duration=60s' -jar app.jar
```

Threshold is the minimum duration required for an event to be recorded. For example, 10 ms focuses on invocations exceeding the threshold, though this does not mean instrumentation runs only on slow invocations; still bound the target methods and recording duration.

### Creating a Reusable JFC Configuration

When you need to reuse a filter across multiple investigations, create a dedicated configuration:

```bash
jfr configure --input profile.jfc --output order-trace.jfc "jdk.MethodTrace#filter=com.example.checkout.OrderService::createOrder" "jdk.MethodTrace#threshold=10ms"
```

Then run:

```bash
java '-XX:StartFlightRecording=settings=order-trace.jfc,filename=order-trace.jfr,duration=60s' -jar app.jar
```

JFR allows configuring events via `.jfc` files or from the command line. Command-line parameters can override file settings. Store the configuration file alongside investigation notes so others can reproduce the results.

## 9. When Inspecting Startup Initializer Methods

A common concrete question is: “Why does the application take so long before it is ready to accept requests?”

Static initializers may load metadata, initialize registries, or populate caches. To aggregate static initializer timings:

```bash
java '-XX:StartFlightRecording=method-timing=::<clinit>,filename=startup-methods.jfr,dumponexit=true' -jar app.jar
```

Inspect the report:

```bash
jfr view method-timing startup-methods.jfr
```

If an initializer shows high duration, use a class-specific filter to inspect it further or examine class-loading events. Avoid tracing all JDK methods for an extended period just to find a single initializer; start with the aggregate report, then narrow the scope.

For constructors, use a filter such as `com.example.cache.CacheEntry::<init>`. If a constructor is called heavily, examine both invocation count and average time; overall cost may come from object volume rather than a single slow initialization.

## 10. Analyzing a Scenario: Order Creation Endpoint Occasionally Slow

Suppose a dashboard shows `POST /orders` has a high p95, while most requests are fast.

### Step 1 — Pick a Business-Layer Method

Start with `OrderService.createOrder`. Use MethodTiming during a representative load window to collect invocation count, average, and maximum.

### Step 2 — Check the Aggregate Numbers

If the average is 15 ms while the maximum reaches 900 ms, the issue may affect only a subset of requests. Do not immediately conclude that all order-creation logic is slow.

### Step 3 — Trace Invocations

Use MethodTrace with a 100 ms threshold in a short recording. Inspect stack traces of invocations exceeding the threshold.

### Step 4 — Compare Call Paths

Suppose slow invocations pass through `InventoryClient.reserve`, whereas fast invocations hit a cache. This is a hypothesis requiring further verification, not yet proof that the inventory service is definitively the root cause.

### Step 5 — Correlate with Wait Events

Inspect `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.JavaMonitorWait`, or `jdk.ThreadPark` events on the same thread and time window. If long socket waits coincide with slow invocations, shift the investigation toward the network or downstream service.

### Step 6 — Verify After the Change

After optimizing, re-run the same workload with the same recording scope. Compare:

- Invocation count.
- Average and maximum.
- Rate of invocations exceeding the threshold.
- Call paths of slow invocations.
- Request-level p95/p99 and overall throughput.

Do not compare a single maximum value in isolation; different workloads can produce vastly different maximums.

## 11. Understanding Wall-Clock Time, CPU Time, and Wait Time

`MethodTiming` measures wall-clock method execution time, including intervals where the method is waiting. Accordingly:

| Observation | May Indicate | Further Checks Needed |
|---|---|---|
| High method duration, high CPU | CPU-intensive computation or loops | ExecutionSample, CPU profile, algorithms |
| High method duration, low CPU | Waiting on network, database, locks, or scheduler | SocketRead/Write, MonitorWait, ThreadPark |
| Low average, very high maximum | Specific requests or contention | MethodTrace and anonymized input data |
| Many invocations, low duration per call | Repeated calls or chatty dependencies | Invocation count, batching, call frequency |
| Method trace shows differing stack paths | Multiple business branches or fallbacks | Branch conditions, business events, request correlation |

`jdk.ExecutionSample` samples stacks while threads are running Java code; it is not a wall-clock stopwatch for a method. If a method waits 500 ms on a socket, CPU sampling may not reflect those 500 ms. MethodTiming shows the longer elapsed duration, and wait events then help explain the cause.

If the question is “how much CPU time did this method consume?”, use CPU profiling appropriate to your runtime and platform. Do not treat MethodTiming wall-clock duration as CPU time.

## 12. Scope of JFR Method Tracing vs. Distributed Tracing

JEP 520 observes invocations within **a single JVM**. Events carry threads and stack traces, but do not automatically create spans across multiple services or processes.

| Need | Suitable Tool |
|---|---|
| Measure a method's time inside a JVM | `jdk.MethodTiming` |
| Inspect individual invocations and call stacks inside a JVM | `jdk.MethodTrace` |
| Find CPU hotspots across threads | JFR sampling |
| Follow a request across API gateway, services, queues, and databases | Distributed tracing such as OpenTelemetry |
| Attach business data to JFR events | Custom JFR Event with controlled fields |

If you need correlation with a request ID, trace ID, or order ID, use application-layer tracing. JFR can supplement this with custom events carrying permitted metadata; never assume MethodTrace automatically knows an invocation's request ID or tenant.

Do not record tokens, passwords, payment payloads, or personal data in custom events. Recordings can contain class names, methods, stack traces, and sensitive operational data; enforce access controls, retention limits, and proper scrubbing workflows.

## 13. Overhead and Limits to Know

JEP 520 uses bytecode instrumentation to time and trace methods. Instrumentation adds work to the selected execution paths, so results can be affected by the act of observation.

Guidelines:

- Filter only classes or methods relevant to your hypothesis.
- Prefer MethodTiming first for aggregate statistics.
- Enable MethodTrace only when investigating individual invocations.
- Set a threshold if you only care about invocations above a duration cutoff.
- Record for a window sufficient to capture a representative workload, then stop.
- Compare recordings against a baseline to understand the observer effect.
- Do not use JEP 520 in place of JMH for microbenchmarks or comparing algorithms at very fine resolution.

MethodTrace can generate far more events than MethodTiming. Tracing an extremely hot method with a threshold of 0 can make recording files grow quickly and degrade performance. JFR generally has low overhead under default settings, but you must not assume every method instrumentation configuration has the same overhead.

Additionally, JEP 520 does not record:

- Input parameter values.
- Return values.
- Object/field state inside methods.
- Distributed spans across processes.
- Business reasons behind an execution branch.

If you need those details, add custom JFR events or suitable tracing tools while protecting sensitive data.

## 14. Practice Lab: Selecting Methods for Three Different Questions

Create a sample application with these methods:

```java
package com.example;

public class CheckoutService {

    public String createOrder(String customerId) {
        validate(customerId);
        reserveInventory(customerId);
        return "created:" + customerId;
    }

    private void validate(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
    }

    private void reserveInventory(String customerId) {
        // Simulate a dependency call.
    }

    static {
        // Simulate metadata initialization.
    }
}
```

No source code changes are needed for JEP 520 to measure these methods. Compile and package the application with JDK 25; run the commands below in a test environment.

### Question A — How Many Times Is `createOrder` Called and How Long Does It Take?

```bash
java '-XX:StartFlightRecording=method-timing=com.example.CheckoutService::createOrder,filename=create-order-timing.jfr,duration=60s' -jar app.jar

jfr view method-timing create-order-timing.jfr
```

Record the invocation count, minimum, average, and maximum.

### Question B — Which Invocations Are Slower Than 100 ms?

```bash
java '-XX:StartFlightRecording:jdk.MethodTrace#filter=com.example.CheckoutService::createOrder,jdk.MethodTrace#threshold=100ms,filename=create-order-trace.jfr,duration=60s' -jar app.jar

jfr print --events jdk.MethodTrace --stack-depth 20 create-order-trace.jfr
```

Compare threads, durations, and stack traces across invocations.

### Question C — Which Static Initializers Slow Down Startup?

```bash
java '-XX:StartFlightRecording=method-timing=::<clinit>,filename=class-initializers.jfr,dumponexit=true' -jar app.jar

jfr view method-timing class-initializers.jfr
```

From the results, pick specific class initializers to investigate further.

### Result Sheet

| Question | Filter | Event | Evidence to Record |
|---|---|---|---|
| Aggregate method duration | `com.example.CheckoutService::createOrder` | `jdk.MethodTiming` | Invocations, min, average, max |
| Invocations over 100 ms | `com.example.CheckoutService::createOrder` | `jdk.MethodTrace` | Duration, event thread, stack trace |
| Slow static initializers | `::<clinit>` | `jdk.MethodTiming` | Class initializers with high duration |

**Passing Criteria:** able to explain why the three questions require three different filters and reading approaches; not confusing wall-clock duration with CPU time; and knowing when sampling or distributed tracing is required.

## 15. Pre-Recording Checklist

- [ ] Diagnostic question clearly written, identifying suspect methods or classes.
- [ ] Decided whether aggregate statistics or individual invocations are needed.
- [ ] Using `jdk.MethodTiming` for invocation count/min/average/max.
- [ ] Using `jdk.MethodTrace` when per-invocation duration, thread, and stack trace are needed.
- [ ] Filter specifies the proper fully qualified class, method, constructor, class initializer, or annotation.
- [ ] Not enabling instrumentation for the entire application without justification.
- [ ] Threshold configured when only slow invocations are of interest.
- [ ] Recording runs over a representative duration and workload.
- [ ] Events verified using `jfr view`, `jfr print`, or JDK Mission Control.
- [ ] Wall-clock time distinguished from CPU time.
- [ ] If the method waits on I/O or locks, correlated with socket, monitor, and thread events.
- [ ] If cross-service request correlation is required, appropriate distributed tracing is used.
- [ ] Recording is protected and sensitive data is scrubbed before sharing.
- [ ] Observer effect measured before drawing production performance conclusions.

### Official References

1. [JEP 520 — JFR Method Timing & Tracing (JDK 25)](https://openjdk.org/jeps/520)
2. [Oracle Inside.java — What's New in Java 25 in 2 Minutes: JEP 520 examples](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/)
3. [Oracle Java SE 25 API — jdk.jfr package: event settings and method filter grammar](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
4. [Oracle Java SE 25 — The java Command: StartFlightRecording](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
5. [Oracle Java SE 25 — The jfr Command: configure, view, print](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
6. [Oracle Java SE 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
7. [Oracle Java SE 25 API — jdk.jfr.Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html)
8. [Oracle — What's New for JFR in JDK 25, by JFR engineer Erik Gahlin](https://egahlin.github.io/2025/05/31/whats-new-in-jdk-25.html)
