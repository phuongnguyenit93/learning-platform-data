# Correlating Method Data with Slow Requests, Locks, I/O, and GC

## Lesson Objectives

A slow HTTP request does not by itself reveal which code path is responsible. It may spend most of its time inside a business method, waiting on a database socket, waiting on a monitor lock, waiting for a thread to be unparked, or being impacted by garbage collection (GC). **Java Flight Recorder (JFR)** collects JVM events along a shared timeline; starting in Java 25, **JEP 520 — JFR Method Timing & Tracing** also enables selective method instrumentation to record execution durations and call stack traces.

The lesson **Correlating Method Data with Slow Requests, Locks, I/O, and GC** belongs to the **JFR Method Timing and Tracing** chapter of the **JAVA_VERSION_JAVA25** module. It covers the two standard JDK 25 events:

- **`jdk.MethodTiming`:** aggregates invocation counts, minimum, average, and maximum times for selected methods.
- **`jdk.MethodTrace`:** records each selected invocation, including start time, duration, thread, and stack trace.

These two events supplement sampling rather than replacing sampling profilers, distributed tracing, or application metrics. They are especially helpful once suspect methods are narrowed down and finer-grained evidence is required.

After this lesson, you can:

1. Distinguish method timing, method tracing, and execution sampling.
2. Select methods using filters by class, method, constructor, or annotation.
3. Enable `jdk.MethodTiming` and `jdk.MethodTrace` via JVM options, `jcmd`, JFC, or the JFR API.
4. Read invocation count, min/average/max, duration, and stack trace data.
5. Correlate method events with lock contention, socket/file I/O, thread states, and GC events.
6. Analyze a slow request by timeline and thread, recognizing when wait time can be mistaken for CPU time.
7. Bound instrumentation to avoid materially altering system performance.
8. Understand request ID correlation limits and how to add application events when business correlation is needed.

> **Version:** JEP 520 is an official feature in JDK 25 and requires no preview flag. Examples use HotSpot JDK 25 and the JDK's bundled JFR tools. Method timing/tracing uses bytecode instrumentation and can incur substantial overhead; enable it only for a narrow set of methods over a controlled investigation window.

## 1. Starting from a Slow Request

Suppose the `POST /orders` endpoint's p95 jumps from 180 ms to 1.4 seconds. Metrics show that latency rose, but do not tell us why. A single request may flow through:

~~~mermaid
flowchart TD
    HTTP["HTTP request<br/>POST /orders"] --> CTRL["OrderController"]
    CTRL --> SVC["OrderService.placeOrder"]
    SVC --> INV["InventoryService.reserve"]
    SVC --> DB["OrderRepository.save"]
    DB --> JDBC["JDBC / Socket I/O"]
    INV --> LOCK["Shared inventory lock"]
    GC["GC pause / GC work"] -. "can impact elapsed time" .-> SVC
    LOCK -. "wait / contention" .-> INV
    JDBC -. "I/O duration" .-> DB
~~~

Common hypotheses include:

- `OrderService.placeOrder` performs excessive validation or data transformation.
- `InventoryService.reserve` waits on a monitor lock because multiple requests update the same SKU.
- `OrderRepository.save` waits on a database socket read.
- A GC pause occurs while the request is executing.
- An infrequently called method with very long execution times increases tail latency.

JFR can answer different questions by combining sources:

| Evidence Source | Question |
|---|---|
| MethodTiming | How often was each method called, and what are its min/average/max times? |
| MethodTrace | When did a specific call start, how long did it last, and from which stack was it invoked? |
| ExecutionSample | Which stacks appear frequently while threads run Java code? |
| JavaMonitorEnter / ThreadPark | Did threads wait on a lock or get parked? |
| SocketRead / SocketWrite / FileRead / FileWrite | Which I/O operations were long and on which threads? |
| GarbageCollection / GCPhasePause | Did any GC events or pauses overlap the slow-request window? |
| Custom application event | Which business request or operation was being measured? |

**Do not start by instrumenting the entire application.** First use metrics, traces, or JFR sampling to narrow down the suspect endpoint, module, and a handful of methods. Only then apply JEP 520 for selective timing or tracing.

## 2. JEP 520 in Java 25

JEP 520 adds two JFR events powered by bytecode instrumentation:

| Event | Contents | Appropriate When |
|---|---|---|
| `jdk.MethodTiming` | Invocation count and method timing stats per emission period | Aggregate numbers are needed for a selected group of methods |
| `jdk.MethodTrace` | Separate event per selected invocation with start time, duration, thread, and stack trace | Investigating a specific slow call or identifying callers |

JFR instruments bytecode of methods matching the filter to record entry/exit timestamps. The JVM performs this directly, requiring neither edits to measured method bodies nor an external Java agent.

### 2.1. MethodTiming: Aggregate Statistics

`jdk.MethodTiming` maintains statistics for each selected method. A summary event can contain:

- `method`: method name.
- `startTime`: timestamp when the summary was emitted.
- `invocations`: number of calls counted in the aggregation window.
- `minimum`: shortest duration.
- `average`: average duration.
- `maximum`: longest duration.

Events are emitted according to the `period` setting. You can adjust the aggregation period in JFR settings; verify the configured value rather than assuming all recordings share the same emission interval.

Illustrative aggregate output example:

~~~text
Timed Method                              Invocations  Minimum Time  Average Time  Maximum Time
----------------------------------------  -----------  ------------  ------------  ------------
OrderService.placeOrder                         1250       4.2 ms       18.7 ms      142.0 ms
InventoryService.reserve                        1250       0.1 ms        8.4 ms      118.0 ms
OrderRepository.save                            1250       2.0 ms       12.3 ms       90.0 ms
~~~

These figures only illustrate how to read the output. If `InventoryService.reserve` shows a high maximum alongside a low average, a small subset of requests may be hitting contention or I/O waits. Inspect MethodTrace and other events to pinpoint the cause.

**Limitation:** MethodTiming is per-method aggregate data, not individual records per request. You cannot take a method's average and infer the exact time of a single HTTP request.

### 2.2. MethodTrace: Per-Invocation Detail

`jdk.MethodTrace` writes one event per invocation of methods matching the filter. Events can contain:

- `startTime`: when the method was entered.
- `duration`: elapsed wall-clock time during the invocation.
- `method`: instrumented method.
- `eventThread`: thread executing the call.
- `stackTrace`: call stack leading to the method.

Example:

~~~text
jdk.MethodTrace {
  startTime = 14:23:01.125
  duration = 184.2 ms
  method = com.example.orders.InventoryService.reserve()
  eventThread = "http-nio-8080-exec-12"
  stackTrace = [
    com.example.orders.OrderService.placeOrder(...)
    com.example.orders.OrderController.create(...)
    ...
  ]
}
~~~

MethodTrace is useful when you need to know **which call** was slow and which caller led to it. However, because events are recorded per invocation with stack traces, it generally costs more than MethodTiming.

### 2.3. Differences from Sampling

| Criterion | Execution sampling | MethodTiming | MethodTrace |
|---|---|---|---|
| Collection | Stack samples at discrete points in time | Instruments selected methods, aggregates invocations | Instruments selected methods, logs each invocation |
| Call coverage | Statistical; can miss short/rare methods | Counts invocations matching filter | Records each invocation matching filter |
| Stack trace | Stack sample at sample time | Not intended to capture per-call stacks | Captures invocation's stack trace |
| Timing data | Sample ratio, not per-call duration | Aggregated min/average/max | Per-invocation duration |
| Overhead | Usually suitable for broad observation | Scales with method count and call frequency | Can be high due to per-call events and stacks |
| Usage scope | Find suspect regions | Targeted measurement | Deep investigation of selected calls |

**Effective strategy:** use sampling to locate hotspots, MethodTiming to compare suspect methods, and MethodTrace to investigate a few specific methods. Never run MethodTrace like a general-purpose continuous profiler across hundreds of hot methods.

## 3. Selecting Methods with Filters

JFR supports filtering by class, method, constructor, and annotation. Filters are not general regular expressions; follow the exact grammar published for JDK 25.

| Filter Form | Example | Meaning |
|---|---|---|
| Class name | `com.example.OrderService` | Selects instrumentable methods in the class |
| Class and method | `com.example.OrderService::placeOrder` | Selects a specific method |
| Method without class | `::close` | Selects methods with that name across matching classes |
| Constructor | `com.example.Connection::<init>` | Selects the class's constructors |
| Static initializer | `::<clinit>` | Selects static initializers |
| Annotation | `@com.example.Profiled` | Selects annotated classes/methods |
| Multiple targets | `A::method;B::method` | Combines multiple filters |

Example filter for a service method:

~~~text
com.example.orders.OrderService::placeOrder
~~~

Example tracking creation and closing of file descriptors:

~~~text
java.io.FileDescriptor::<init>;java.io.FileDescriptor::close
~~~

Filters are separated by semicolons. When passing them in a shell, quote the entire JVM option so semicolons are not interpreted as command terminators.

### 3.1. Class-Level Filtering

When specifying a class:

~~~text
com.example.orders.OrderService
~~~

JFR can instrument all eligible methods in that class. This is handy when you do not yet know which method in the class is spending time, though it can create heavy instrumentation if the class has many methods or is called frequently.

Start with a specific method. Expand to the entire class only after checking method counts and overhead in a test environment.

### 3.2. Annotation-Based Filtering

You can mark methods to observe with a runtime-retained annotation:

~~~java
package com.example.observability;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ProfiledOperation {
}
~~~

Apply it:

~~~java
package com.example.orders;

import com.example.observability.ProfiledOperation;

public class OrderService {

    @ProfiledOperation
    public void placeOrder(CreateOrder command) {
        // Order-creation logic.
    }
}
~~~

Then filter with:

~~~text
@com.example.observability.ProfiledOperation
~~~

The advantage is enabling instrumentation for developer-marked methods without embedding timing code inside every method. Annotations serve solely as method-selection metadata; they do not automatically start recordings or attach request IDs to events.

### 3.3. Filter Limitations

- No arbitrary wildcards like `com.example.*`.
- Overloads cannot be disambiguated by parameter type lists in the filter grammar.
- If a method name is overloaded, a name filter may select all matching overloads in the class.
- Methods without bytecode bodies to instrument, such as abstract or native methods, are outside this measurement scope.
- Do not apply overly broad filters to JDK packages or JFR internals.

When a filter does not match, check the exact class/method name, class loader, annotation retention, and event settings before assuming JFR is malfunctioning.

## 4. Enabling MethodTiming at JVM Launch

Java 25 supports the `method-timing` configuration option for JFR recordings. Example:

~~~bash
java '-XX:StartFlightRecording:method-timing=com.example.orders.OrderService::placeOrder,filename=method-timing.jfr,duration=2m' -jar app.jar
~~~

This instructs JFR to aggregate timing for the selected method over a two-minute recording. Once finished, inspect results:

~~~bash
jfr view method-timing method-timing.jfr
~~~

To measure multiple methods:

~~~bash
java '-XX:StartFlightRecording:method-timing=com.example.orders.OrderService::placeOrder;com.example.inventory.InventoryService::reserve,filename=service-timing.jfr,duration=2m' -jar app.jar
~~~

In Bash, PowerShell, and CI runners, quote the option to preserve semicolons inside the filter. When using a JFC file, configure the `jdk.MethodTiming` event with `enabled`, `filter`, and `period`.

### 4.1. Setting the Summary Emission Period

MethodTiming aggregates data and emits summaries on the `period` setting. Example direct configuration:

~~~bash
java '-XX:StartFlightRecording:method-timing=com.example.orders.OrderService::placeOrder,jdk.MethodTiming#period=10s,filename=method-timing.jfr,duration=2m' -jar app.jar
~~~

The `10s` value is the summary emission period, not a limit on how long a method may run. Too long a period merges multiple workload phases into one summary; too short a period emits extra summary events. Choose a period fitting your observation goal and verify settings in the recording.

### 4.2. Using an Annotation Filter

~~~bash
java '-XX:StartFlightRecording:method-timing=@com.example.observability.ProfiledOperation,filename=profiled-methods.jfr,duration=3m' -jar app.jar
~~~

JFR selects classes/methods marked with the matching annotation. Ensure the annotation has runtime retention and is loaded by the application.

## 5. Enabling MethodTrace to Inspect Individual Calls

To trace a method:

~~~bash
java '-XX:StartFlightRecording:method-trace=com.example.orders.OrderService::placeOrder,filename=method-trace.jfr,duration=60s' -jar app.jar
~~~

Inspect events:

~~~bash
jfr view jdk.MethodTrace method-trace.jfr
~~~

Or print events:

~~~bash
jfr print --events jdk.MethodTrace method-trace.jfr
~~~

MethodTrace emits an event for every matching invocation. If a method executes tens of thousands of times per second, the recording file can grow rapidly and overhead may skew measured results.

### 5.1. Recording Only Calls Above a Threshold

To reduce volume, configure a threshold on MethodTrace:

~~~bash
java '-XX:StartFlightRecording:settings=profile,jdk.MethodTrace#filter=com.example.orders.OrderService::placeOrder,jdk.MethodTrace#threshold=100ms,filename=slow-methods.jfr,duration=2m' -jar app.jar
~~~

Threshold filters by event duration. Here, only calls meeting or exceeding the threshold are recorded. This focuses on tail calls without storing every invocation in the file.

Base the threshold on actual latency. Setting it too high drops moderately slow calls; setting it too low can cause event counts to surge.

### 5.2. Choosing MethodTiming or MethodTrace?

| Investigation Question | Choose |
|---|---|
| How many times is this method called? | MethodTiming |
| What are the average and maximum times? | MethodTiming |
| When did a specific slow call begin? | MethodTrace |
| Who is calling that slow method? | MethodTrace |
| Are a few rare invocations causing errors? | MethodTrace with a narrow filter |
| Need statistics on several methods with lower overhead than tracing | MethodTiming |
| Need broad observation of the entire application | Start with sampling/metrics |

Do not enable both events on many methods just because you can. Pick the event matching the question you need to answer.

## 6. Controlling Recordings with jcmd on a Running JVM

You do not always need to restart a service to start an investigative recording. JFR can be controlled through `jcmd`:

~~~bash
jcmd -l
jcmd 12345 JFR.start name=OrderMethodTiming settings=profile method-timing=com.example.orders.OrderService::placeOrder duration=2m
~~~

Replace `12345` with the JVM's PID. Once the recording finishes, dump the data:

~~~bash
jcmd 12345 JFR.dump name=OrderMethodTiming filename=/tmp/order-method-timing.jfr
~~~

For MethodTrace:

~~~bash
jcmd 12345 JFR.start name=OrderMethodTrace settings=profile method-trace=com.example.orders.OrderService::placeOrder duration=60s
~~~

Then:

~~~bash
jcmd 12345 JFR.dump name=OrderMethodTrace filename=/tmp/order-method-trace.jfr
~~~

Check active recordings:

~~~bash
jcmd 12345 JFR.check verbose=true
~~~

`jcmd` must run on the same host or within the appropriate process namespace, under the proper user permissions. In containers/Kubernetes, access the target PID namespace and ensure the tool matches the process's JDK.

### 6.1. Notes on Multiple Concurrent Recordings

JFR can run multiple recordings concurrently. Active filters can be combined across simultaneously active recordings. That means a method may be instrumented by multiple recordings; total cost depends on the effective combined filter set.

Before starting a second recording, check active recordings:

~~~bash
jcmd 12345 JFR.check
~~~

Stop the recording once enough data has been collected:

~~~bash
jcmd 12345 JFR.stop name=OrderMethodTrace filename=/tmp/order-method-trace.jfr
~~~

Never leave an intensive trace recording running indefinitely after the incident is resolved.

## 7. Configuring via JFC Files

In systems requiring repeatable investigation workflows, store filters in JFC files for review and version control.

Example `orders-method-timing.jfc`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration version="2.0" label="Orders Method Timing">
  <event name="jdk.MethodTiming">
    <setting name="enabled">true</setting>
    <setting name="period">10 s</setting>
    <setting name="filter">
      com.example.orders.OrderService::placeOrder;
      com.example.inventory.InventoryService::reserve
    </setting>
  </event>
</configuration>
~~~

Run:

~~~bash
java '-XX:StartFlightRecording:settings=orders-method-timing.jfc,filename=orders-timing.jfr,duration=3m' -jar app.jar
~~~

Example `orders-method-trace.jfc`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration version="2.0" label="Orders Method Trace">
  <event name="jdk.MethodTrace">
    <setting name="enabled">true</setting>
    <setting name="threshold">100 ms</setting>
    <setting name="stackTrace">true</setting>
    <setting name="filter">
      com.example.orders.OrderService::placeOrder;
      com.example.inventory.InventoryService::reserve
    </setting>
  </event>
</configuration>
~~~

Do not overwrite `default.jfc` or `profile.jfc` shipped with the JDK. Create your own custom files, starting from an appropriate template when you also want lock, I/O, or GC events.

## 8. Programmatic Configuration via the JFR API

When an integration test or diagnostic utility needs to manage recordings, use `jdk.jfr.Recording`.

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;

public final class MethodRecordingExample {

    public static void main(String[] args) throws Exception {
        try (Recording recording = new Recording()) {
            recording.setName("OrdersMethodDiagnostics");
            recording.setToDisk(true);
            recording.setMaxAge(Duration.ofMinutes(5));
            recording.setMaxSize(256L * 1024 * 1024);

            recording.enable("jdk.MethodTiming")
                    .with("filter",
                            "com.example.orders.OrderService::placeOrder")
                    .withPeriod(Duration.ofSeconds(10));

            recording.enable("jdk.MethodTrace")
                    .with("filter",
                            "com.example.inventory.InventoryService::reserve")
                    .withThreshold(Duration.ofMillis(100))
                    .withStackTrace();

            recording.start();

            runRepresentativeWorkload();

            recording.stop();
            recording.dump(Path.of("orders-methods.jfr"));
        }
    }

    private static void runRepresentativeWorkload() {
        // Run the application workload in a test environment.
    }
}
~~~

This example demonstrates enabling both events in one recording:

- MethodTiming aggregates `OrderService.placeOrder` every 10 seconds.
- MethodTrace records `InventoryService.reserve` invocations exceeding the 100 ms threshold with stack traces.

If the project uses JPMS, the module containing the code must declare:

~~~java
module com.example.diagnostics {
    requires jdk.jfr;
}
~~~

Do not use the recording API to instrument every method on every application run. Keep filters narrow and bound recording duration and retention.

## 9. Correlating Method Events with Lock Contention

A 300 ms method duration does not mean the CPU executed for 300 ms. The method may have spent most of that time waiting on a monitor lock.

JFR's `jdk.JavaMonitorEnter` event records threads waiting on monitors. When suspecting contention:

1. Use MethodTiming to identify methods with high maximum/average times.
2. Run MethodTrace on suspect methods with an appropriate threshold.
3. Enable relevant lock events in the same recording.
4. Correlate timestamps, event threads, and stack traces.
5. Identify the monitor object and the code path holding the lock where event fields provide it.

Example recording:

~~~bash
java '-XX:StartFlightRecording:settings=profile,jdk.MethodTiming#filter=com.example.inventory.InventoryService::reserve,jdk.MethodTrace#filter=com.example.inventory.InventoryService::reserve,jdk.MethodTrace#threshold=50ms,filename=inventory-lock.jfr,duration=2m' -jar app.jar
~~~

If you need to enable the specific monitor event, verify the settings for your JDK and configure:

~~~text
jdk.JavaMonitorEnter#enabled=true
~~~

### 9.1. How to Interpret

Suppose MethodTrace records:

- `InventoryService.reserve`: 280 ms on thread `http-nio-8080-exec-12`.
- The same thread has a monitor enter event spanning most of that window.
- The stack shows the request arrived via `OrderService.placeOrder`.

This supports a contention hypothesis. Identify the lock owner, critical section, and number of contending threads before modifying code.

Do not conclude every long method is caused by locks. When no monitor events appear, the method may still be waiting on a socket, thread park, semaphore, or external service.

## 10. Correlating with Socket and File I/O

Database queries or remote calls typically appear as socket I/O on the executing thread. MethodTrace reveals which method wraps the operation; socket events reveal I/O durations.

Commonly used events:

- `jdk.SocketRead`
- `jdk.SocketWrite`
- `jdk.FileRead`
- `jdk.FileWrite`

Example configuring thresholds to focus on long I/O:

~~~bash
java '-XX:StartFlightRecording:settings=profile,jdk.SocketRead#threshold=20ms,jdk.SocketWrite#threshold=20ms,jdk.MethodTrace#filter=com.example.orders.OrderRepository::save,jdk.MethodTrace#threshold=50ms,filename=orders-io.jfr,duration=2m' -jar app.jar
~~~

Then inspect:

~~~bash
jfr view jdk.MethodTrace orders-io.jfr
jfr view jdk.SocketRead orders-io.jfr
jfr view jdk.SocketWrite orders-io.jfr
~~~

Available view names can be checked with:

~~~bash
jfr help view
jfr view all-views orders-io.jfr
~~~

### 10.1. Distinguishing Method Duration from Socket Duration

Suppose a repository method lasts 220 ms while a socket read lasts 190 ms on the same thread and timespan:

- Most of the method's time is likely spent waiting for the database response.
- Do not spend effort optimizing Java loops inside the method if they take only a few milliseconds.
- Check query plans, network, connection pools, database load, and timeouts.

Method duration is elapsed wall-clock time during the invocation, which can include I/O and lock wait time. It is not pure CPU time.

## 11. Correlating with Garbage Collection

GC can impact request response times, particularly during stop-the-world pauses. In the same recording, you can inspect:

- `jdk.GarbageCollection`
- `jdk.GCPhasePause` and corresponding phase events available for your JDK/GC.
- `jdk.GCHeapSummary`
- Allocation events and object-lifetime-related events.

Example:

~~~bash
java '-XX:StartFlightRecording:settings=profile,jdk.MethodTrace#filter=com.example.orders.OrderService::placeOrder,jdk.MethodTrace#threshold=100ms,filename=orders-gc.jfr,duration=3m' -jar app.jar
~~~

In JMC or `jfr view`, correlate the timeline:

1. When did the slow request's MethodTrace start and end?
2. Did any GC pause overlap that timespan?
3. Did allocation pressure spike prior to GC?
4. Was the pause long enough to explain most of the latency increase?
5. Were other concurrent requests affected during the same window?

A GC event occurring near a slow request is not enough to prove GC caused it. Compare time intervals, pause durations, threads, and multiple concurrent requests.

### 11.1. GC Pauses and Method Duration

MethodTrace measures real elapsed invocation time; if a thread is affected by a stop-the-world pause while the method is executing, the duration can include that pause. This explains why a method can report a large wall-clock duration even when its CPU work is small.

Use execution sampling, GC events, and allocation data to distinguish:

- CPU-bound: thread actively executes large amounts of Java code.
- Wait-bound: thread waits on locks or I/O.
- GC-affected: elapsed time impacted by pauses or GC pressure.

## 12. Assembling the Timeline of a Slow Request

A practical investigation can follow this sequence:

~~~mermaid
flowchart TD
    A["Metrics/APM detect p95 spike"] --> B["Pick time window and endpoint"]
    B --> C["JFR sampling locates suspect methods/stacks"]
    C --> D["MethodTiming aggregates selected methods"]
    D --> E["MethodTrace captures slow invocations"]
    E --> F["Correlate locks, socket/file I/O, GC"]
    F --> G["Form hypothesis and test with workload"]
    G --> H["Fix root cause, re-benchmark"]
~~~

### 12.1. Sample Scenario

A dashboard reports `POST /orders` has a p95 of 1.2 seconds. JFR records:

| Evidence | Hypothetical Observation | Indication |
|---|---|---|
| MethodTiming | `placeOrder` average 80 ms, max 950 ms | Unusual tail invocations present |
| MethodTiming | `reserve` average 12 ms, max 870 ms | Inventory method worth investigating |
| MethodTrace | One `reserve` call lasted 820 ms | Concrete slow invocation observed |
| JavaMonitorEnter | Request thread waited on monitor 760 ms | Likely contention |
| SocketRead | No matching long socket reads | Database not the primary hypothesis |
| GCPhasePause | No pause overlapping the window | GC does not explain most of the delay |

This is illustrative data. When events indicate a method waited on a monitor, the next step is checking critical sections, lock objects, contending thread counts, and lock hold durations.

### 12.2. Do Not Mistake Aggregates for a Single Request

MethodTiming aggregates many invocations by method and emission period. It does not store request IDs or expose individual invocations. One slow request can be masked by the average of thousands of fast requests.

Use MethodTiming to spot suspect methods, then use thresholded MethodTrace to inspect individual invocations. To identify a specific business request, correlate further with application traces/logs or a custom JFR event carrying a controlled correlation ID.

## 13. Correlating with Request IDs and Tracing

JFR MethodTrace provides event thread, start time, duration, and stack trace, but **does not automatically record HTTP request IDs, method arguments, or instance fields**. Never assume JFR automatically knows which system request an invocation belongs to.

Three approaches work here:

1. Use timestamps, thread names/IDs, and stack traces to narrow down synchronous requests handled on that thread.
2. Correlate with distributed traces or structured logs bearing request/correlation IDs.
3. Create an application-specific JFR event holding an approved correlation ID, then align its timeline with MethodTrace and JVM events.

### 13.1. Example Custom JFR Event for an Operation

~~~java
package com.example.observability;

import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.OrderOperation")
@Label("Order Operation")
@Category({"Application", "Orders"})
public final class OrderOperationEvent extends Event {

    @Label("Request ID")
    public String requestId;

    @Label("Operation")
    public String operation;
}
~~~

Wrap the operation with the event:

~~~java
OrderOperationEvent event = new OrderOperationEvent();

if (!event.shouldCommit()) {
    orderService.placeOrder(command);
    return;
}

event.requestId = safeOpaqueRequestId;
event.operation = "place-order";
event.begin();

try {
    orderService.placeOrder(command);
} finally {
    event.end();
    event.commit();
}
~~~

This is an application custom event, not a JEP 520 event automatically populated with correlation IDs. Under JPMS, the module defining the event requires `requires jdk.jfr;`.

Record only a controlled opaque ID; never put emails, tokens, access credentials, or sensitive payloads into recordings. JFR files must be protected and governed by retention policies like any diagnostic artifact.

### 13.2. Tracing Still Plays Its Own Role

OpenTelemetry/Micrometer Tracing manages traces/spans and propagation across HTTP, messaging, and service boundaries. JFR MethodTrace delivers method-level instrumentation inside one JVM. The two systems complement each other:

- Tracing shows which services a request traversed and latency per span.
- JFR shows how long specific methods inside a JVM took and their call stacks.
- Custom JFR events can add application correlation IDs to align timelines.
- JFR does not replace distributed trace context or W3C propagation.

## 14. Overhead and Instrumentation Limits

JEP 520 does not aim to keep method timing/tracing overhead below the target typically set for continuous JFR recordings. Bytecode instrumentation can have significant impact when instrumenting many methods or very hot methods.

| Configuration | Relative Cost | Recommendation |
|---|---|---|
| Broad sampling | Usually lower than method instrumentation | Start here to locate suspect areas |
| MethodTiming on a few methods | Lower than MethodTrace, scales with calls/methods | Use to aggregate a small group |
| MethodTrace on rare methods | Acceptable over short windows | Use when per-call stacks are needed |
| MethodTrace on a tight-loop method | Very high, huge event volume | Avoid |
| Instrumenting whole packages/JDK | High overhead and risk of instrumentation recursion | Do not use as default configuration |

JEP 520 explicitly notes that keeping overhead below JFR's usual 1% target is not a goal here. Measure actual cost under your workload; never assume MethodTrace is free simply because events are recorded via JFR.

### 14.1. Procedure to Reduce Overhead

1. Run sampling to find suspect methods.
2. Run MethodTiming on a small number of methods to confirm statistics.
3. Run MethodTrace only on a few methods for a short window.
4. Set thresholds to filter out calls that are not slow enough.
5. Limit recording duration and size.
6. Compare throughput, p95/p99, and CPU before and after instrumentation.
7. Turn off recording immediately once evidence is gathered.

### 14.2. Avoid Instrumenting JFR Internal Methods

JFR uses its own code to record and process events. If a filter covers methods invoked by instrumentation itself, unwanted recursion or abnormal behavior can occur. JFR has guards for some cases, yet the JEP notes this as a known risk.

Do not apply broad filters over `jdk.jfr`, `jdk.internal`, or the entire JDK. If library code must be measured, pick specific methods and test in staging first.

## 15. Limitations of JEP 520

| Limitation | Consequence |
|---|---|
| Does not record method arguments | Cannot use MethodTrace to inspect argument values |
| Does not record instance fields | Cannot reconstruct full object state from events |
| Abstract/native methods lack suitable bytecode | Cannot be instrumented like regular Java methods |
| Not all interface methods have bodies | Only methods with suitable bytecode can be selected |
| Filters do not select overloads by signature | Overloaded method names may match multiple overloads |
| No general wildcards | Must filter by class/method/annotation |
| MethodTrace records every invocation | Event volume and overhead can be large |
| MethodTiming is an aggregate | Does not replace per-request tracing |
| No built-in request ID | Needs tracing/logs/custom events for business correlation |

If your goal is seeing which arguments a method received, use tracing with suitable instrumentation, redacted application logging, or a custom JFR event with selective fields. Do not try to use JFR method tracing to capture full object state.

## 16. Analyzing Typical Scenarios

### 16.1. Slow Startup Due to Static Initializers

Use the `::<clinit>` filter to measure static initializers:

~~~bash
java '-XX:StartFlightRecording:method-timing=::<clinit>,filename=startup-methods.jfr,dumponexit=true' -jar app.jar
~~~

View results:

~~~bash
jfr view method-timing startup-methods.jfr
~~~

If a static initializer shows a large duration, check whether it performs classpath scanning, file I/O, or unnecessary client initialization. Consider lazy initialization where application semantics allow.

### 16.2. Finding Unbalanced Resource Open and Close Sites

Track constructors and close methods:

~~~bash
java '-XX:StartFlightRecording:method-trace=java.io.FileDescriptor::<init>;java.io.FileDescriptor::close,filename=file-descriptor.jfr,duration=3m' -jar app.jar
~~~

Compare creations and closures by timestamp, thread, and stack trace. This provides clues to code paths failing to release resources; do not rely solely on total event counts because some resources may legitimately remain open at dump time.

### 16.3. Endpoints with Uneven Latency

Use annotation or class/method filters for endpoint handlers. MethodTiming reveals which endpoints have high average/max; thresholded MethodTrace captures only long invocations. Then correlate with database sockets, locks, and GC.

If endpoints are invoked through proxies/frameworks, the instrumented method could be either the controller method or an underlying service method. Place the measurement target to match your question: controller for overall handler time; repository/service for a specific processing step.

## 17. Acceptance Test Matrix

| ID | Action | Expected Result |
|---|---|---|
| M1 | Enable MethodTiming for one method | Summary includes invocation count and min/average/max |
| M2 | Enable MethodTrace for one method | Each selected invocation has start time, duration, thread, and stack |
| M3 | Filter by class | Eligible methods in the class are instrumented |
| M4 | Filter by class::method | Only methods with the matching name are selected |
| M5 | Filter by runtime annotation | Appropriately annotated classes/methods are selected |
| M6 | Filter multiple targets with semicolons | Targets are combined |
| M7 | Use MethodTrace threshold | Invocations shorter than threshold are dropped per setting |
| M8 | Use MethodTiming period | Summaries are emitted on the configured period |
| M9 | Use jcmd JFR.start | Recording starts on a running JVM |
| M10 | Use jfr view method-timing | Method statistics table is readable |
| M11 | Use jfr view/print MethodTrace | Individual invocations and stacks are readable |
| M12 | Correlate JavaMonitorEnter | Lock wait times identified if present |
| M13 | Correlate SocketRead/Write | I/O overlapping the slow-method window identified |
| M14 | Correlate GC events | Pauses/GC pressure coinciding with request timespan detected |
| M15 | Run MethodTrace on a hot method | Overhead measured and event volume bounded |
| M16 | Use custom application events | Timeline linked to controlled request/correlation IDs |

## 18. Comprehensive Practice Lab

You have a Spring Boot service with a `POST /orders` endpoint. p95 latency spikes when many requests update inventory concurrently.

Perform:

1. Record baseline metrics and distributed traces for the endpoint.
2. Run JFR sampling to identify suspect stacks.
3. Enable MethodTiming on `OrderService.placeOrder` and `InventoryService.reserve`.
4. Compare invocation count, average, and maximum to locate the method with an anomalous tail.
5. Enable MethodTrace on `InventoryService.reserve` with a 100 ms threshold in a 60-second recording.
6. Correlate `jdk.JavaMonitorEnter` and `jdk.ThreadPark` within the same recording.
7. Check socket read/write and GC events to rule out I/O or GC where applicable.
8. Use request IDs from structured logs or a custom application event to isolate specific requests.
9. Modify lock logic or critical sections in a test environment.
10. Re-run the exact workload and compare latency, method duration, lock events, and instrumentation overhead.

**Acceptance Deliverables:** JFR start/dump/stop commands, filter/JFC configuration, two protected recording files, method timing table, sample MethodTrace records, lock/I/O/GC timeline, root-cause hypothesis, and before/after benchmarks. Clearly explain which data is aggregate, which is per-invocation, and the limits of request ID correlation.

## 19. Production Operations Checklist

- Start with metrics, traces, or sampling to narrow scope.
- Choose specific method filters; do not instrument entire packages by default.
- Use MethodTiming for aggregate statistics and MethodTrace for invocations under investigation.
- Use thresholds on MethodTrace when focusing only on slow calls.
- Limit recording duration and retention.
- Measure overhead using production-like workloads.
- Correlate timestamps/threads with lock, I/O, and GC events.
- Do not treat method duration as pure CPU time.
- Do not treat MethodTiming aggregates as the duration of an individual request.
- Do not expect JFR MethodTrace to automatically record request IDs or method arguments.
- Use custom JFR events or controlled tracing/logging when correlation is required.
- Do not instrument JFR internals or broad JDK methods.
- Protect JFR files, restricting access permissions and retention.
- Disable intensive recordings once enough evidence has been collected.

## Official References

- [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): design of the two events, bytecode instrumentation, filter grammar, goals, and limitations.
- [Inside.java — What's New in Java 25: JFR Method Timing & Tracing](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): official examples of `jdk.MethodTrace`, `method-timing`, and `jfr view`.
- [Oracle Java SE 25 — Package jdk.jfr](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): filter grammar and event settings.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording` and event configuration syntax.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [Oracle Java SE 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr view`, `jfr print`, `jfr summary`.
- [Oracle JDK 25 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JFR Method Timing and Tracing uses bytecode instrumentation in Java 25.
- [Oracle Java SE 25 — JFR Event API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, `begin`, `end`, `shouldCommit`, and `commit`.
