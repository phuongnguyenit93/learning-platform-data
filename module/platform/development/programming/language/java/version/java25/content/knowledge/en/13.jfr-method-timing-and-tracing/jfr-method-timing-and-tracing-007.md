# Evaluating the Impact of Instrumentation on Latency and Measurement Results

> **Chapter:** JFR Method Timing and Tracing  
> **Module Scope:** `JAVA_VERSION_JAVA25` — using JDK Flight Recorder (JFR) to observe performance and runtime behavior in modern Java; learning how to selectively measure methods via bytecode instrumentation, combine sampling, and evaluate effects on latency, throughput, CPU, and result reliability.  
> **Objective:** Design experiments with a baseline; choose between `jdk.MethodTiming` and `jdk.MethodTrace`; restrict which methods are instrumented; read results accurately; and quantify the observer effect before applying configurations in staging/production.  
> **Version Milestone:** JEP 520 — JFR Method Timing & Tracing became final in JDK 25. Examples use JDK 25 commands and events; `--enable-preview` is not required. Through JDK 27, JFR continues to support these events; verify the actual JDK runtime before relying on specific filters or settings.

A profiler does not merely observe an application: the act of measuring can alter the application itself. This is the **observer effect**. With JFR sampling, the JVM periodically captures stack snapshots; with JEP 520, JFR **instruments the bytecode of selected methods** to record individual invocations or timing statistics. The latter delivers richer detail, yet can add entry/exit work, produce extra events, and alter JIT optimizations.

Therefore, the questions to answer are not only “which method spends the most time?” but also:

- Was the data captured via sampling or instrumentation?
- How many methods and how many invocations were instrumented?
- Was measured latency inflated by the measurement tool itself?
- Are the results representative of real workloads and repeatable?
- Is the overhead acceptable for diagnostic or operational goals?

## 1. JEP 520 Adds Two Distinct Event Types

JDK 25 introduces two JFR events via **JEP 520 — JFR Method Timing & Tracing**:

| Event | Mechanism | Primary Data | Appropriate Questions |
|---|---|---|---|
| `jdk.MethodTiming` | Bytecode instrumentation; aggregates filtered method results | Method, invocation count, approximate min/average/max times | How many times was the method called, and what are its average and range of execution times? |
| `jdk.MethodTrace` | Bytecode instrumentation; emits an event for each selected invocation | Method, start time, duration, thread, stack trace | Where did a specific invocation come from, how long did it take, and on which thread did it run? |

Both use filters to select methods. JFR instruments methods when classes load and inserts event bytecode at appropriate points; no edits to observed method source code or separate Java agents are needed solely to enable this feature.

### MethodTiming: Per-Method Statistics

`jdk.MethodTiming` does not emit a large event per invocation. It aggregates invocation counts and approximate method execution times over reporting intervals. Key fields:

- `method`: measured method.
- `invocations`: number of calls counted in the statistics interval.
- `minimum`, `average`, `maximum`: approximate method execution times.
- `startTime`: timestamp when the statistics event was created.

When you need to check whether a method is truly called too frequently or each call runs too long, this is usually a more sensible starting point than tracing every call.

### MethodTrace: Per-Invocation Detail

`jdk.MethodTrace` records each invocation of selected methods, including:

- `method`: traced method.
- `startTime` and `duration`: start timestamp and approximate execution duration.
- `eventThread`: executing thread.
- `stackTrace`: stack at the call site entering the traced method.

MethodTrace is suitable when you need a method's **specific caller**, want to identify which call path generates slow invocations, or want to inspect abnormal calls. If a method is invoked hundreds of thousands of times per second, tracing every call can produce massive event volumes.

### Not Every Method Can Be Instrumented

JEP 520 does not aim to measure methods without a bytecode body, such as abstract methods, native methods, or non-static, non-default interface methods. Do not assume a filter will make every invocation in the JVM appear. Before analyzing results, verify that target methods have executable bytecode and fall within instrumentation scope.

Nor does the JEP aim to instrument a very large number of methods simultaneously, as doing so can degrade performance significantly. JFR's general goal is low overhead, yet **there is no sub-1% overhead guarantee for Method Timing/Tracing**.

## 2. What Does Instrumentation Change During Execution?

For an ordinary method, the JVM executes the application bytecode. When a method is instrumented, its bytecode includes extra logic to record entry/exit timestamps, update statistics, or emit JFR events.

```mermaid
flowchart TD
    A[Original method bytecode] --> B{Selected by filter?}
    B -- No --> C[Run normal execution path]
    B -- Yes --> D[Instrument bytecode]
    D --> E[Method entry]
    E --> F[Execute business logic]
    F --> G[Method exit]
    G --> H[Timing aggregate or Trace event]
```

Potential costs introduced:

1. **Entry/exit work:** extra operations when entering and leaving the method.
2. **Timestamps/counters:** reading clocks, incrementing counters, or updating statistics.
3. **Event volume:** MethodTrace emits events per invocation; high call counts increase buffer usage, recording size, and processing work.
4. **Stack capture:** MethodTrace can capture stack traces; deeper stacks increase data size and cost.
5. **JIT effects:** instrumented bytecode can alter JIT optimization conditions, profiles, and inlining decisions.
6. **Cache/CPU effects:** extra code and data writes can alter instruction counts, memory traffic, and thread scheduling.

The degree of impact depends on the method, call frequency, thread count, JFR configuration, hardware, and application load. There is no universal overhead multiplier to apply across all results.

### Method Duration Does Not Equal CPU Time

JEP 520 describes method duration as **approximate elapsed time**, including time spent in nested calls and delays encountered while the method runs. For example:

```java
Receipt createOrder(Order order) {
    validate(order);          // CPU
    Inventory stock = load(); // may wait on I/O
    return calculate(order, stock);
}
```

If `createOrder` calls `load` and `load` waits on a database for 100 ms, `createOrder`'s duration can include that wait. You must not read MethodTiming and conclude all of that time was CPU. Use JFR CPU/Execution sampling, socket/file I/O events, thread states, and GC events to break down time sources.

### Nested Methods Can Double-Count Time

If you measure both `createOrder` and `load`, `load`'s duration lies inside `createOrder`'s duration. Adding the two figures together as independent costs **double-counts** the nested interval. Inspect caller/callee relationships and distinguish the exact semantics of each event.

## 3. Sampling and Instrumentation Answer Two Different Questions

| Criterion | JFR Execution Sampling | JFR MethodTiming | JFR MethodTrace |
|---|---|---|---|
| Data captured | Periodic stack snapshots | Aggregate for filtered methods | Event per filtered invocation |
| Instruments selected method bytecode? | Does not use JEP 520 method instrumentation | Yes | Yes |
| Invocation counting | Inaccurate from samples | Statistical invocation count | Can count recorded invocation events |
| Method timing | Estimated by sample proportion | Approximate min/average/max | Approximate per-invocation duration |
| Stack/caller | Statistical stack snapshots | Not the primary goal | Invocation's stack |
| Event volume | Driven by sampling period | Typically smaller than per-call tracing | Can be very large for high-frequency methods |
| Use first? | Yes, to locate broad hot code areas | Yes, after narrowing down | Only when investigating specific methods |

Practical workflows usually start with sampling because it shows where CPU is spent broadly. After identifying a suspect class/method, enable MethodTiming to measure call counts and durations, or MethodTrace to reveal individual call paths.

**Do not use MethodTrace in place of sampling for the whole application.** JEP 520 explicitly notes that instrumenting many methods at once can noticeably degrade performance; sampling is much better suited when hotspots are still unknown.

## 4. Choosing the Right Filter to Bound Instrumentation

JFR supports filters for `jdk.MethodTiming` and `jdk.MethodTrace`. Main forms:

| Filter Form | Meaning | Example |
|---|---|---|
| Class name | Selects methods inside the class | `com.acme.checkout.PricingService` |
| Class + method | Selects a specific method of the class | `com.acme.checkout.PricingService::calculateTotal` |
| Method name | Selects methods with the same name across classes | `::calculateTotal` |
| Annotation | Selects annotated methods/classes | `@com.acme.ObservedOperation` |
| Multiple targets | Combines multiple filters via semicolons | `com.acme.A::open;com.acme.B::close` |

Filters can specify `<init>` to target constructors or `<clinit>` to target static initializers. If a method is overloaded, filtering by method name matches all overloads with that name in the class; JFR filters do not require specifying full parameter types.

### Example Selecting Exactly One Method

```java
package com.acme.checkout;

public class PricingService {

    public long calculateTotal(Order order) {
        long subtotal = calculateSubtotal(order);
        long tax = taxFor(subtotal);
        return subtotal + tax;
    }

    private long calculateSubtotal(Order order) {
        return order.items().stream()
                .mapToLong(item -> item.price() * item.quantity())
                .sum();
    }

    private long taxFor(long subtotal) {
        return Math.round(subtotal * 0.08);
    }
}
```

To measure only `calculateTotal`, filter:

```text
com.acme.checkout.PricingService::calculateTotal
```

To trace all methods in the class, use a class filter:

```text
com.acme.checkout.PricingService
```

A class filter is handy for a small class, though if the class has many hot methods, instrumentation is broader and overhead can be higher. Prefer a class-method filter when the question targets a single method.

### Annotation Filters

You can mark operations to observe with a dedicated annotation:

```java
package com.acme.observability;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ObservedOperation {
}
```

Apply the annotation:

```java
@ObservedOperation
public Receipt createOrder(Order order) {
    // business logic
}
```

Filter:

```text
@com.acme.observability.ObservedOperation
```

Annotations select methods by business group without listing every class name manually. Apply annotations narrowly; annotating an entire package or class containing many high-frequency methods can sharply inflate the number of instrumented methods.

## 5. Enabling MethodTiming in JDK 25

JEP 520 adds a convenient option to `-XX:StartFlightRecording`. For example, running an executable JAR and measuring only `calculateTotal`:

```bash
java '-XX:StartFlightRecording:method-timing=com.acme.checkout.PricingService::calculateTotal,filename=method-timing.jfr' -jar checkout-service.jar
```

As the application runs, JFR instruments the selected method and records statistics. To bound the recording, add `duration`:

```bash
java '-XX:StartFlightRecording:method-timing=com.acme.checkout.PricingService::calculateTotal,duration=60s,filename=method-timing.jfr' -jar checkout-service.jar
```

The commands above use JDK 25 syntax. `--enable-preview` is not needed. The JAR path and class filter must match the actual application.

### Reading Results

```bash
jfr summary method-timing.jfr
jfr view method-timing method-timing.jfr
jfr print --events jdk.MethodTiming method-timing.jfr
```

- `jfr summary` reports event counts and recording size.
- `jfr view method-timing` displays the aggregate view if supported in the active JDK.
- `jfr print --events jdk.MethodTiming` prints events and fields in human-readable form.

Illustrative result example:

```text
Method Timing

Method                                      Invocations  Average Time
com.acme.checkout.PricingService.calculateTotal()  12000      2.40 ms
```

These numbers only illustrate format, not real benchmarks. Use invocation counts and approximate times to spot high-frequency methods or unusual average times; then correlate with request latency and workload.

## 6. Enabling MethodTrace for a Specific Method

When you need to know who called a method and how long an invocation took, enable MethodTrace for **a narrowed-down method**:

```bash
java '-XX:StartFlightRecording:method-trace=com.acme.checkout.PricingService::calculateTotal,duration=30s,filename=method-trace.jfr' -jar checkout-service.jar
```

Inspect events:

```bash
jfr print --events jdk.MethodTrace --stack-depth 20 method-trace.jfr
jfr view MethodTrace method-trace.jfr
```

Illustrative event example:

```text
jdk.MethodTrace {
  startTime = 12:00:01.123
  duration = 2.40 ms
  method = com.acme.checkout.PricingService.calculateTotal()
  eventThread = "http-nio-8080-exec-4"
  stackTrace = [
    com.acme.checkout.OrderService.create(...)
    com.acme.checkout.OrderController.post(...)
    ...
  ]
}
```

This example simulates event structure. Use the stack trace to find callers and see which thread ran the invocation. For high-frequency methods, trace recording time and file size can escalate quickly; start with short recordings and narrow filters.

### Multiple Methods in One Filter

JFR filters support multiple targets separated by semicolons:

```bash
java '-XX:StartFlightRecording:method-trace=com.acme.checkout.OrderService::create;com.acme.payment.PaymentService::charge,duration=20s,filename=selected-traces.jfr' -jar checkout-service.jar
```

Semicolons also have special meaning in some shells; quote the entire option so the shell does not split it into separate commands. On Windows PowerShell, also keep the entire JVM option as a single argument.

**Do not put every suspect method into one filter on the first try.** Start with a single method; if expansion is needed, add targets incrementally and measure overhead after each step.

## 7. Changing Configuration While the JVM Is Running

JEP 520 supports control via `jcmd`/JFR recordings, suited for situations where restarting the application just to enable tracing is not feasible.

Example starting MethodTiming for a selected method:

```bash
jcmd <pid> JFR.start name=method-timing method-timing=com.acme.checkout.PricingService::calculateTotal
```

Starting MethodTrace:

```bash
jcmd <pid> JFR.start name=method-trace method-trace=com.acme.checkout.PricingService::calculateTotal
```

`<pid>` is the target JVM's process ID. Obtain the PID from a process manager or operations tooling; only users with appropriate attach permissions can control the JVM.

Check active recordings:

```bash
jcmd <pid> JFR.check
```

Stop and save a recording by name:

```bash
jcmd <pid> JFR.stop name=method-trace filename=method-trace.jfr
```

The recording name must match the `name` passed to `JFR.start`; you can list names via `JFR.check`. In production, follow runtime attach/diagnostic policies and store recording files in access-restricted locations.

## 8. Designing an Experiment to Measure the Observer Effect

To evaluate instrumentation impact, never compare two runs with different workloads or different hardware configurations. Use a controlled experiment matrix.

### Three Configurations to Compare

| Run | Configuration | Purpose |
|---|---|---|
| **A — Baseline** | No recording or only an established baseline observation config | Measure baseline performance |
| **B — Sampling** | JFR `profile.jfc`/execution sampling, no method instrumentation | Evaluate overhead of general profiling |
| **C — MethodTiming** | Instrument one or a few methods with a narrow filter | Measure cost of timing instrumentation |
| **D — MethodTrace** | Trace one low/moderate-frequency method for a short window | Measure cost of recording per-call events and stacks |

You do not need to run all of B, C, and D in every investigation. The goal is isolating each mechanism's cost to tell whether measured changes come from the application or the profiler.

### Keep Experimental Variables Constant

- Same JDK vendor/build and same JVM flags.
- Same artifact, dependencies, heap, GC, and application settings.
- Same host or identical CPU/OS class; avoid varying background load.
- Same input data and request distribution.
- Warm up before measuring; separate startup from steady state.
- Run each configuration multiple times and compare median/p95/p99 instead of a single run.
- Document filter, recording duration, event settings, and corresponding JFR files.

### Metrics to Record

| Metric | Reason |
|---|---|
| Throughput (requests/s) | Did instrumentation reduce processing capacity? |
| p50/p95/p99 latency | Did central and tail latencies shift? |
| CPU utilization / process CPU time | Did extra bytecode/events increase CPU? |
| Allocation rate and GC pauses | Did recordings/stacks/events increase allocation or GC pressure? |
| JFR file size and event count | Did MethodTrace create excessive data? |
| MethodTiming invocation count | How many times was the method measured in the interval? |
| Error rate/timeouts | Did instrumentation trigger overload or timeouts? |

### Example Results Table

The figures below **only illustrate table formatting**, not actual JDK benchmark numbers:

| Configuration | Throughput | p95 latency | CPU | JFR size |
|---|---:|---:|---:|---:|
| Baseline | 10.000 req/s | 42 ms | 55% | 0 MB |
| Sampling | 9.950 req/s | 43 ms | 56% | 18 MB |
| Narrow MethodTiming | 9.700 req/s | 45 ms | 59% | 21 MB |
| Narrow MethodTrace | 8.900 req/s | 52 ms | 66% | 140 MB |

If MethodTrace raises p95 by 20%, that is a clear sign of significant observer effect. Never subtract 20% from event durations and claim you found the “true time”; instead, narrow the filter, shorten the duration, or use sampling if your goal is measuring overall trends.

## 9. Reading Measured Times Without Double-Counting

Suppose:

```text
OrderService.createOrder        30 ms
  PricingService.calculate      12 ms
  InventoryService.reserve      10 ms
  AuditService.write             5 ms
```

If MethodTiming measures both parent and children:

- `createOrder` may include the time of child methods.
- `calculate`, `reserve`, and `write` lie within `createOrder`'s execution window.
- Do not add 30 + 12 + 10 + 5 to compute total latency.
- Nor should you compute 30 - 12 - 10 - 5 and treat it as exact self-time, because methods may nest, overlap concurrently, or include other delays.

To understand independent costs, combine call trees/sampling with method timing, and verify the exact semantics of each event. JEP 520 does not automatically convert inclusive durations into exclusive self-times.

### Timing Is Approximate, Not a Microbenchmark

MethodTiming is useful for spotting slow methods in running applications, yet it does not replace JMH for microbenchmarking. When comparing two algorithms with high precision, control warmup/JIT/dead-code elimination and measure in a dedicated benchmark harness. JFR timing is a diagnostic tool inside application workloads where methods run alongside frameworks, I/O, and other activity.

## 10. Limitations of Bytecode Instrumentation

JEP 520 has deliberate design limitations to keep in mind:

1. **Does not record method arguments or instance fields.** This prevents method tracing from turning into a payload/secret extraction mechanism.
2. **Cannot instrument methods without a bytecode body**, such as abstract methods, native methods, or non-default interface methods.
3. **Does not target instrumenting huge numbers of methods simultaneously.** Sampling fits better for whole-application observation.
4. **Does not guarantee overhead as low as JFR sampling.** Impact depends on invocation counts and selected methods.
5. **Method duration includes child methods and delays.** Do not interpret it as pure CPU time.
6. **JIT compilation may be affected by instrumented bytecode.** Timed results may differ from uninstrumented runs.
7. **Stack traces and event volume can make recordings large.** Duration and filters must be bounded.

### Risk When Instrumenting Core JDK Methods

JEP 520 notes that selecting JDK methods used by instrumentation code itself can trigger unintended recursion. JFR attempts to avoid this, though the safeguard is not guaranteed in all cases. If you encounter recursion or abnormal behavior, narrow the filter away from the involved JDK methods and report the issue per your runtime/vendor process.

For application investigations, prefer instrumenting business methods within the application namespace first; select JDK methods only with a concrete reason and clear awareness of the risk.

## 11. Using Annotations to Define Targeted Measurement Zones

A team can define a custom annotation to mark methods for observation during investigations:

```java
package com.acme.observability;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface DiagnoseMethod {
}
```

Annotate selected methods:

```java
@DiagnoseMethod
public Receipt createOrder(Order order) {
    // ...
}
```

Filter:

```text
@com.acme.observability.DiagnoseMethod
```

Run MethodTiming on the annotated group:

```bash
java '-XX:StartFlightRecording:method-timing=@com.acme.observability.DiagnoseMethod,duration=60s,filename=annotated-timing.jfr' -jar checkout-service.jar
```

The annotation must have runtime retention (`RetentionPolicy.RUNTIME`). Check whether the annotation is placed on a class or a method, because filtering may select all methods of an annotated class. Using the annotation at class level can substantially increase the number of instrumented methods.

## 12. Protecting Data in Recordings

JEP 520 does not record method arguments or instance fields, yet a recording can still expose:

- Internal package/class/method names.
- Call path structure, thread names, and execution timestamps.
- Environment information via other JFR events.
- Tenant names or sensitive details if placed into custom events/labels/thread names.

Never write tokens, passwords, session data, or sensitive business payloads into custom JFR events. Restrict `.jfr` read permissions, retention periods, and sharing channels. When sharing is required, strip unneeded events first with `jfr scrub`, then verify the scrubbed file still retains the data needed for diagnosis.

JDK 27 adds in-process JFR redaction for command-line arguments and initial environment variable/system property values. That reduces leak risks for certain metadata, yet does not sanitize every custom event or stack trace. Never treat redaction as an excuse to pass secrets on the command line.

## 13. Recommended Investigation Workflow

```mermaid
flowchart TD
    A[Abnormal latency / throughput] --> B[Baseline and JFR sampling]
    B --> C{Suspect method identified?}
    C -- No --> D[Analyze hot methods, I/O, locks, GC]
    D --> B
    C -- Yes --> E[MethodTiming with narrow filter]
    E --> F{Need per-call callers?}
    F -- No --> G[Correlate timing with endpoint metrics]
    F -- Yes --> H[Short MethodTrace, few methods]
    H --> I[Inspect stacks and event volume]
    G --> J[A/B compare and evaluate observer effect]
    I --> J
    J --> K[Narrow scope / fix code / re-measure]
```

A concise workflow:

1. Capture baseline latency, throughput, CPU, and error rate.
2. Enable JFR sampling to locate hot areas.
3. Pick one specific method and enable MethodTiming for a bounded interval.
4. If caller/invocation stacks are needed, enable MethodTrace for one method in a short recording.
5. Inspect with `jfr summary`, `jfr view`, and `jfr print`; verify event count and file size.
6. Compare against baseline on the same workload to quantify overhead.
7. Disable instrumentation, archive the recording per policy, and re-measure after code fixes.

## 14. Common Pitfalls When Measuring Methods

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Method does not appear | Wrong class/method filter, method lacks bytecode body, or never called | Check filter, workload, and method eligibility |
| No `jdk.MethodTiming` | method-timing/filter not enabled or recording ended before aggregate data emitted | Check configuration and run duration |
| Huge MethodTrace file | Tracing high-frequency method or entire class | Narrow filter, reduce duration |
| p95 spikes when MethodTrace enabled | Instrumentation/event stacks adding overhead | Switch to MethodTiming or sampling, limit methods |
| Parent and child times do not add up | Nested/inclusive durations | Do not sum durations as independent costs |
| High MethodTiming yet low CPU | Method duration includes I/O/wait/delays | Correlate socket/file/lock/thread events |
| Results vary across runs | Different workload, warmup, JIT, background load, or data | Standardize experiment and repeat runs |
| Method lacks stack trace | Stack trace setting disabled or event does not store stacks per config | Check `stackTrace` setting and event type |
| Recursion error when instrumenting JDK methods | Filter selected methods used by instrumentation runtime | Exclude JDK methods from filter and report runtime bug |
| Instrumented result diverges sharply from baseline | Observer effect or altered JIT optimizations | Cross-check with sampling and narrow instrumentation |

## 15. Practice Labs

**Context:** The `POST /orders` API saw p95 latency increase after adding tax calculation rules. The team suspects `PricingService.calculateTotal` and `TaxCalculator.compute`.

### Lab A — Baseline

1. Run a fixed workload with representative data.
2. Collect p50/p95/p99, throughput, CPU, allocation, and error rate.
3. Record warmup duration and iteration count.
4. Save baseline results.

### Lab B — MethodTiming

1. Enable MethodTiming only for `PricingService::calculateTotal`.
2. Re-run the exact same workload.
3. Record invocation count and average/min/max.
4. Compare throughput, p95, and CPU with baseline.
5. Explain any change in invocation count or timing.

### Lab C — MethodTrace

1. Trace only `TaxCalculator::compute` in a 20–30 second recording.
2. Inspect event threads and stack traces.
3. Identify which caller invokes the method frequently.
4. Check event count and file size.
5. Disable tracing and confirm performance returns near baseline.

### Lab D — Annotation Filter

1. Mark several business methods with `@DiagnoseMethod`.
2. Use an annotation filter to enable MethodTiming.
3. Compare against a class-level filter.
4. Explain why placing the annotation on an entire class can instrument more methods than intended.

### Lab E — Evaluating the Observer Effect

Build an A/B/C comparison table covering baseline, MethodTiming, and MethodTrace. Conclude:

- Which configuration suffices to answer the question?
- Which configuration produces the highest overhead?
- Is tracing every method necessary?
- When should you fall back to sampling?
- To what extent can timed results predict production latency?

**Passing Criteria:** learners distinguish event sampling from instrumentation, choose narrow filters, explain inclusive time, quantify overhead, and do not treat instrumented measurements as unperturbed “true” times.

## 16. Pre-Instrumentation Review Checklist

- [ ] Baseline captured with identical workload and JDK/hardware.
- [ ] Sampling already used to narrow scope if hotspots were unknown.
- [ ] Filter includes only methods/classes under investigation.
- [ ] MethodTiming chosen for aggregates; MethodTrace for invocation stacks.
- [ ] Recording duration bounded and event volume monitored.
- [ ] Verified target methods have eligible bytecode bodies.
- [ ] Not instrumenting broadly or across the whole JDK without justification.
- [ ] Interpreting duration as approximate elapsed time, not CPU time.
- [ ] Not summing parent/child durations as independent components.
- [ ] Comparing p95/throughput/CPU/allocation against baseline.
- [ ] Checking JIT/warmup and background load before concluding.
- [ ] Recording files protected and shared per data policy.
- [ ] Instrumentation disabled once diagnosis finishes.
- [ ] Benchmark repeated with the same workload after code fixes.

## 17. Official References

1. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): bytecode instrumentation design, `jdk.MethodTiming`/`jdk.MethodTrace` events, filter grammar, limitations, and data fields.
2. [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JFR Method Timing & Tracing as a JDK 25 feature.
3. [Java SE 25 — `jdk.jfr` Package Summary](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings `enabled`, `filter`, `period`, `threshold`, `stackTrace`, and filter grammar.
4. [Java SE 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording` and JFR recording options.
5. [Java SE 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): starting, checking, and stopping recordings on a running JVM.
6. [Java SE 25 — The `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr print`, `jfr view`, `jfr summary`, `jfr configure`, and `jfr scrub`.
7. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JFR redaction changes and data protection notes when upgrading JDKs.

**Key Takeaway:** JEP 520 provides detailed timing/tracing by instrumenting bytecode of selected methods. In return, instrumentation can increase latency, CPU, and event volume while affecting JIT optimization. Use sampling to locate hot areas, MethodTiming to measure aggregates, and MethodTrace to investigate specific invocations, and always compare against a same-workload baseline before interpreting results or applying settings in production.
