# Separating Cold Start, Steady State, Allocation, and Latency Measurements Instead of Recording a Single Number

## 1. Why is "Reflection takes 80 ns" not a performance conclusion?

When evaluating `Method.invoke()`, `Constructor.newInstance()`, `Field.get()`, or `MethodHandle.invokeExact()`, a statement like "Reflection takes 80 ns per call" leaves out critical questions:

- Was that measured on the **first invocation** or after millions of JIT-optimized runs?
- Does it include `getMethod()`, `getDeclaredField()`, JPMS access checks, and lookup creation?
- Does it measure JVM startup, class loading, class initialization, or framework bootstrap?
- How many **bytes are allocated per operation**, and what GC pressure follows?
- Does it capture **p95/p99** latency when concurrent requests compete for CPU and GC?
- Which JDK, GC, CPU architecture, JVM flags, and concurrency level produced the number?

A sound evaluation separates at least four perspectives:

1. **Cold start / first-use:** cost when the process or code path has not been warmed up yet.
2. **Steady state:** throughput or average cost after the JVM has had a chance to optimize.
3. **Allocation:** bytes created and memory-management cost while performing the same work.
4. **Latency distribution:** how latency spreads, especially in the tail under load.

These metrics answer **different questions** and cannot be collapsed into a single score without losing meaning. One invocation strategy can run faster after warmup while slowing startup, or improve average time while allocating more objects and hurting p99 via GC.

This lesson belongs to the **Reflection and Performance** chapter of module `JAVA_VERSION_JAVA18`. JEP 416 in Java 18 implemented core reflection on top of method handles; this lesson focuses on verification on **modern JDKs**, avoiding tricks based on removed legacy Reflection implementations.

## 2. Four measurement categories and appropriate units

| Perspective | Core question | Measurement | Units to report |
| --- | --- | --- | --- |
| Cold process startup | From process launch until ready to serve? | External wall clock across multiple independent JVM processes | ms or s/startup; p50/p95 |
| First reflective use | How long does the first lookup + invoke take in a fresh JVM? | Single-shot across many un-warmed forks; setup isolated | µs or ms/first use |
| Steady state | How many operations/second can the hot code path sustain? | JMH throughput or average time with multiple warmups/measurements/forks | ops/s or ns/op, µs/op |
| Allocation | How much memory does each operation allocate? | JMH GC profiler and allocation profiling | B/op, MB/s; GC count/time |
| Latency distribution | How long does an actual operation wait, including the tail? | JMH sample time for micro-ops; load tests for end-to-end requests | p50, p90, p95, p99, max with units |
| System load | Under growing concurrency, does the system still meet SLAs? | Load test, CPU/GC/queue metrics | RPS, thread count, utilization, timeout rate |

**Note:** p99 in a microbenchmark and p99 of a production request **are not the same quantity**. A microbenchmark omits network, serialization, lock contention, and queueing, whereas a real request includes all of them.

For example, "50 ns/op" should only be read as **the mean per operation under a specific benchmark workload and mode**. Never infer directly that an entire web request will speed up by 50 ns.

### 2.1. Define measurement boundaries before choosing tools

For a Reflection-based framework, you can trace the execution path:

```mermaid
flowchart LR
    A["JVM startup"] --> B["Class loading / framework init"]
    B --> C["Resolve Method / Lookup"]
    C --> D["Access checks / cache build"]
    D --> E["Invoke Method.invoke / MethodHandle"]
    E --> F["Business logic"]
    F --> G["Serialization / IO / network"]
    G --> H["Request complete"]
```

To measure **repeated call cost**, benchmark only region E (along with realistic boxing/adapters). To measure **first-response time**, include whichever of steps B–H occur. When the goal is **startup readiness**, typically include A–D.

Each question leads to a different benchmark. Explicitly record the start point, end point, and included costs.

## 3. "Cold start" has multiple meanings—do not conflate them

The term "cold" can refer to distinct phenomena:

| Concept | Starts at | Typically includes |
| --- | --- | --- |
| JVM process startup | Before the OS spawns the Java process | Launcher/JVM boot, core class loading, running `main`, required setup |
| Framework cold initialization | Beginning of framework bootstrap | Classpath/module scanning, annotation reading, reflection lookups, proxy/cache creation |
| First reflective call | Right before the first lookup/invoke | Lookup, resolution, access check, and first dispatch |
| First request | When the first request arrives at the service | Queueing, lazy initialization, request processing, IO/serialization |
| Warm request / steady state | Once JVM and system have stabilized | Repeated workload with caches and JIT compilations active |

A `System.nanoTime()` call placed at the top of `main` **does not capture full JVM startup**, because the JVM is already running to invoke `main`. Conversely, a shell timer wrapping `java` until process exit includes startup, execution, and process/console overhead.

### 3.1. Example measuring first-use with an in-JVM clock

```java
import java.lang.reflect.Method;

public final class FirstReflectionUse {
    public static final class Target {
        public int addOne(int value) {
            return value + 1;
        }
    }

    public static void main(String[] args) throws Exception {
        long start = System.nanoTime();

        Method method = Target.class.getMethod(
                "addOne", int.class);
        Object result = method.invoke(new Target(), 41);

        long elapsed = System.nanoTime() - start;
        if (!Integer.valueOf(42).equals(result)) {
            throw new AssertionError(result);
        }

        System.out.println("first lookup + invoke ns = "
                + elapsed);
    }
}
```

Run `javac FirstReflectionUse.java` and `java FirstReflectionUse` in a fresh JVM for each measurement. This code illustrates how to bracket **lookup + invoke**, yet is only an **illustrative probe**, not a benchmark precise enough for nanosecond claims. Results experience noise from JIT, class loading, scheduling, timer granularity, and run-to-run variation; multiple independent processes and statistical reporting are required.

### 3.2. Measuring process creation through termination

PowerShell example:

```powershell
Measure-Command {
    & java FirstReflectionUse | Out-Null
}
```

This duration covers process startup, `main`, output, and shell/pipeline overhead. It is **not** solely Reflection, and any substantial work in `main` is included.

To measure server readiness, use an external orchestrator: launch the process, wait for a readiness signal (health endpoint or reliable readiness marker), and record wall-clock elapsed time. Repeat across multiple fresh processes; if testing truly cold OS caches, also control filesystem/page caches rather than assuming every fresh JVM starts with completely cold OS caches.

### 3.3. `SingleShotTime` does not measure JVM boot

OpenJDK JMH offers `Mode.SingleShotTime` to measure a single benchmark invocation instead of iterating continuously over a time window. It suits estimating first-use cost **inside an already-started harness JVM**.

Important caveats:

- JMH has already booted the JVM/harness before invoking the benchmark method.
- `@Setup` fixtures, harness class loading, and preparation steps may already have executed.
- `SingleShotTime` **does not equal** process startup time.
- To measure a truly cold code path, design state so that path has not executed during setup.
- Use multiple fresh forks for independent observations.

## 4. Steady state: what gets optimized?

HotSpot JIT compiles code using runtime execution profiles. After a path runs long enough, steady-state numbers can differ dramatically from the first call.

Influencing factors:

- Interpreter, tiered compilation, and JIT optimization level.
- Class loading, resolution, inlining, and devirtualization.
- Escape analysis and scalar replacement.
- Receiver and argument type profiles.
- Whether the compiler can treat `Method` or `MethodHandle` as a stable value.
- Class hierarchy, class loaders, access permissions, and `invoke` form.
- Branching, boxing/unboxing, varargs, and exception handling.

Starting in Java 18, **JEP 416** implements `java.lang.reflect.Method`, `Field`, and `Constructor` on top of `java.lang.invoke`. In some benchmarks, reflection objects stored in `static final` optimize better than those stored in mutable fields or arrays. That motivates **testing different caching patterns**, not assuming "all reflection is always fast."

### 4.1. Never compare "lookup + invoke" against "cached invoke" to judge `Method.invoke`

These two workloads are fundamentally different:

```java
// Lookup on every operation.
Object a = Target.class.getMethod("addOne", int.class)
        .invoke(target, 41);

// Lookup once, reuse Method.
Method cached = Target.class.getMethod("addOne", int.class);
Object b = cached.invoke(target, 41);
```

Measuring the first includes `getMethod` cost and associated compiler optimizations. When comparing invocation cost, resolve metadata ahead of measurement. If the real framework looks up on every request, measure "lookup + invoke" **separately** because that is the actual application path needing optimization.

### 4.2. Fair comparisons without assuming identical semantics

| Call path | Typically involved costs |
| --- | --- |
| Direct Java call | Standard dispatch; compiler may inline |
| `Method.invoke` with cached `Method` | Reflection dispatch, boxing/unboxing, varargs, access checks, JIT optimizations |
| `MethodHandle.invokeExact` with cached handle | Exact method type; JIT optimization depends on handle/call-site stability |
| `getMethod` then `Method.invoke` | Lookup + reflection dispatch |
| Framework using annotations/adapters/proxies | Lookup, caching, dispatch, type conversions, and framework logic |

Never state "MethodHandle is always faster than Reflection" from one scenario. Compare identical work, identical data, and the exact path production uses.

### 4.3. From JDK 22 onward, the legacy Reflection fallback flag no longer exists

The new core reflection implementation became the default in JDK 18. **JDK 22 removed the legacy implementation**; the transition flag `-Djdk.reflect.useDirectMethodHandle=false` became a **no-op**.

Therefore, on modern JDKs do not use that flag to claim a "legacy vs. new reflection implementation" comparison. To evaluate differences across JDK versions, run **the exact same workload** on two specified JDK distributions on equivalent hardware and settings, and interpret differences as a cross-release comparison.

## 5. Use JMH instead of ad-hoc `System.nanoTime()` loops

OpenJDK's **JMH (Java Microbenchmark Harness)** is designed to build and run small JVM benchmarks with warmup, multiple forks, measurement iterations, unit-tagged outputs, and multiple measurement modes.

Do not use code like this for performance claims:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    target.addOne(41);
}
long nanos = System.nanoTime() - start;
System.out.println(nanos / 1_000_000.0);
```

This ignores aggressive loop optimizations, unconsumed outputs, JIT warmup, and loop/timer overhead. A single run offers neither variance nor reproducibility evidence.

### 5.1. Creating a standalone JMH project

OpenJDK JMH recommends generating a separate benchmark project via its Maven archetype. In an experimental directory **outside lesson sources**, learners can run:

```bash
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DgroupId=org.example -DartifactId=reflection-bench -Dversion=1.0
```

After adding benchmark classes to the generated project, build and run:

```bash
mvn -f reflection-bench/pom.xml clean verify
java -jar reflection-bench/target/benchmarks.jar
```

JMH **is not part of Java SE**; it requires dependencies and annotation processors configured by a JMH project. You cannot paste a `@Benchmark` class into `jshell` and expect valid results. Running Maven/Gradle is not required while reading this lesson; the commands above are standalone practice instructions.

## 6. JMH example measuring steady state for the same task

Create `ReflectionSteadyBenchmark.java` in your JMH project's benchmark sources:

```java
package org.example;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class ReflectionSteadyBenchmark {

    public static class Target {
        private final int base;

        public Target(int base) {
            this.base = base;
        }

        public int compute(int value) {
            return base + value;
        }
    }

    private static final Method STATIC_FINAL_METHOD = lookup();

    private static Method lookup() {
        try {
            return Target.class.getMethod("compute", int.class);
        } catch (NoSuchMethodException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @Param({"1", "129"})
    public int operand;

    private Target target;
    private Method cachedMethod;
    private MethodHandle cachedHandle;

    @Setup(Level.Trial)
    public void setup() throws ReflectiveOperationException {
        target = new Target(7);
        cachedMethod = Target.class.getMethod("compute", int.class);
        cachedHandle = MethodHandles.lookup().findVirtual(
                Target.class, "compute",
                MethodType.methodType(int.class, int.class));
    }

    @Benchmark
    public int direct() {
        return target.compute(operand);
    }

    @Benchmark
    public int reflectedCached() throws ReflectiveOperationException {
        return (int) cachedMethod.invoke(target, operand);
    }

    @Benchmark
    public int reflectedStaticFinal() throws ReflectiveOperationException {
        return (int) STATIC_FINAL_METHOD.invoke(target, operand);
    }

    @Benchmark
    public int handleCached() throws Throwable {
        return (int) cachedHandle.invokeExact(target, operand);
    }

    @Benchmark
    public Method lookupOnly() throws NoSuchMethodException {
        return Target.class.getMethod("compute", int.class);
    }

    @Benchmark
    public int lookupAndInvoke() throws ReflectiveOperationException {
        Method method = Target.class.getMethod("compute", int.class);
        return (int) method.invoke(target, operand);
    }
}
```

### 6.1. What this benchmark deliberately isolates

| Benchmark method | What is timed |
| --- | --- |
| `direct()` | Direct Java method call with `@Param` input |
| `reflectedCached()` | `Method.invoke` via a `Method` in instance state |
| `reflectedStaticFinal()` | `Method.invoke` via metadata in `static final` |
| `handleCached()` | `MethodHandle.invokeExact` via instance state |
| `lookupOnly()` | `Class.getMethod`, without invoking |
| `lookupAndInvoke()` | Lookup plus reflective invocation in every operation |

`@Setup(Level.Trial)` runs before measurement iterations, so creating `Target` and resolving `cachedMethod`/`cachedHandle` are **excluded** from the cached invocation benchmarks. If your real application runs setup per request, write a matching end-to-end benchmark.

`@Param` varies inputs across trials; benchmark methods return values consumed by the harness, helping avoid dead-code elimination. Still, the JIT may optimize each invocation path differently. The goal is **controlled comparison**, not asserting identical semantics or cost across mechanisms.

### 6.2. Running a steady-state suite

After packaging the benchmark JAR:

```bash
java -jar target/benchmarks.jar ReflectionSteadyBenchmark -wi 5 -i 5 -w 1s -r 1s -f 3 -t 1 -prof gc
```

Flags:

- `-wi 5`: 5 warmup iterations.
- `-i 5`: 5 measurement iterations.
- `-w 1s` and `-r 1s`: duration of each warmup/measurement iteration.
- `-f 3`: 3 independent JVM forks.
- `-t 1`: 1 worker thread to start with low contention.
- `-prof gc`: collects supported allocation/GC metrics.

This is an **example configuration**, not an optimal warmup length for every host. Inspect per-iteration scores; if values keep drifting, extend warmup or check system noise.

### 6.3. Reading `ns/op` and `ops/s` properly

In `Mode.AverageTime`, results report mean time per operation, such as `ns/op`. In `Mode.Throughput`, results report operations per unit time, such as `ops/s`.

Never mechanically convert `ns/op` into p99; **a mean carries no distribution information**. Moreover, taking reciprocals between average time and throughput can be distorted by aggregation across threads, forks, and workloads; do not treat the two modes as unconditionally interchangeable.

If a benchmark method runs a batch of 100 reflective calls, one `op` in JMH output defaults to **one call of the benchmark method**, not automatically one reflective invocation. To report `ns/invocation`, account for the exact invocation count explicitly and use `@OperationsPerInvocation` where appropriate.

## 7. Measuring first-use with `Mode.SingleShotTime`

A separate benchmark can approximate "first reflective lookup + invoke":

```java
package org.example;

import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.SingleShotTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 0)
@Measurement(iterations = 1)
@Fork(10)
public class ReflectionFirstUseBenchmark {

    public static class ColdTarget {
        public int compute(int value) {
            return value + 1;
        }
    }

    @Benchmark
    public Object firstLookupAndInvoke() throws Exception {
        Method method = ColdTarget.class.getMethod(
                "compute", int.class);
        return method.invoke(new ColdTarget(), 41);
    }
}
```

With multiple forks and zero warmup, each fork provides one observation in a fresh JVM. However:

- JMH has already initialized the harness and may have loaded classes before calling the method.
- Parts of the runtime and background JIT are already active.
- Class literals mean you cannot assume every class-resolution step is completely uncached.
- Results measure the **benchmark method**, not full JVM startup time.
- Anything prepared in `@Setup` lies outside the timed method.

Accordingly, call this a **first-use microbenchmark inside a fresh JVM fork**, not "JVM cold startup," unless measured from outside the process.

### 7.1. Separating lookup from first invocation

To see how much first-use time comes from lookup versus first invocation, design separate experiments:

1. **Lookup only:** measure `getMethod` once the class is prepared under stated conditions.
2. **Cached first invoke:** resolve `Method` in setup and measure the very first invocation.
3. **Lookup + invoke:** measure both together when they happen in the same request.
4. **Whole first request:** measure from request entry to response completion.

Do not subtract two measurements taken under different JIT states and claim the difference equals exact lookup time. Such estimates depend heavily on runtime state and experimental setup.

## 8. Allocation: how much do bytes per operation matter?

Reflection can allocate temporary objects along different paths, e.g. via varargs, boxing, adapters, exceptions, or metadata/lookup. **Do not assume every `Method.invoke` inevitably allocates an object**, because JIT escape analysis can eliminate allocations in suitable cases.

Useful metrics:

| Metric | Unit | Interpretation |
| --- | --- | --- |
| JMH GC profiler `gc.alloc.rate.norm` | B/op | Estimated allocated bytes normalized per operation |
| `gc.alloc.rate` | MB/s | Allocation throughput during the benchmark |
| GC count/time | count, ms/s | Garbage collection pressure |
| Live heap set | bytes/MB/GB | Retained live memory, distinct from total allocated bytes |
| Stack-attributed allocation profile | events/samples/estimated bytes | Common allocation sites; often sampling-based |

Example re-running with the profiler enabled:

```bash
java -jar target/benchmarks.jar ReflectionSteadyBenchmark -wi 5 -i 5 -f 3 -prof gc
```

Inspect secondary results such as `gc.alloc.rate.norm` and GC counts. Two approaches can have similar `ns/op` yet very different `B/op`. In long-running or high-load systems, allocation differences can affect GC pauses and tail latency.

### 8.1. Do not confuse allocation with heap usage

- **Allocated bytes:** cumulative memory allocated over a time interval.
- **Live heap:** memory still reachable after GC.
- **RSS / process memory:** OS memory held by the process, including non-heap regions.

A `0 B/op` benchmark result does not prove zero objects exist anywhere; it reflects allocations **observed in that execution mode under runtime optimizations**. Do not conclude from `0 B/op` that the full application allocates nothing or avoids GC.

### 8.2. Measuring allocations in applications using JFR

Java Flight Recorder (JFR) helps observe allocation and GC in integrated workloads. Example launching a standalone application with profile recording:

```bash
java -XX:StartFlightRecording=filename=reflection-profile.jfr,settings=profile,duration=60s -jar app.jar
```

Once the recording finishes:

```bash
jfr summary reflection-profile.jfr
jfr print --events jdk.ObjectAllocationSample reflection-profile.jfr
```

Event availability and frequency depend on `.jfc` settings and JVM version. `ObjectAllocationSample` is **sampling-based**, not an exact replacement for normalized `B/op` in microbenchmarks. JFR excels at locating allocation/GC hotspots in real systems; the JMH GC profiler excels at normalized comparisons on narrow workloads.

For a running service, you can use `jcmd <pid> JFR.start settings=profile duration=60s filename=reflection-profile.jfr` per Java SE 24 guidance where process access is permitted. Profile only in authorized environments, since profiling adds overhead and recordings may contain sensitive data.

## 9. Latency: what do average, p50, p95, and p99 tell you?

Average time summarizes the center, yet never tells whether every operation stays fast. For request latency, you often need:

- **p50 (median):** roughly 50% of observations are at or below this value.
- **p95:** roughly 95% of observations are at or below this value.
- **p99:** roughly 99% of observations are at or below this value.
- **max:** worst observed sample; sensitive to outliers.
- **Error/timeout rate:** fraction of requests failing to complete in time—never exclude these to make p99 look cleaner.

**Illustrative interpretation example (not empirical data):** if p50 = 2 ms and p99 = 60 ms, most requests are fast while the slowest 1% have a much higher tail. Never substitute p50 or mean values for p99 when evaluating SLAs.

### 9.1. Using JMH `Mode.SampleTime` for microbenchmark distributions

JMH `Mode.SampleTime` samples execution times of benchmark invocations to estimate a latency distribution, outputting percentiles and confidence bounds per configuration.

Example `ReflectionLatencyBenchmark.java` in a JMH project:

```java
package org.example;

import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class ReflectionLatencyBenchmark {

    public static class Target {
        public int compute(int value) {
            return value + 3;
        }
    }

    private Target target;
    private Method method;

    @Setup(Level.Trial)
    public void setup() throws NoSuchMethodException {
        target = new Target();
        method = Target.class.getMethod("compute", int.class);
    }

    @Benchmark
    public int sampleReflectiveBatch() throws Exception {
        int sum = 0;

        for (int i = 0; i < 32; i++) {
            sum += (int) method.invoke(target, i);
        }

        return sum;
    }
}
```

Example command:

```bash
java -jar target/benchmarks.jar ReflectionLatencyBenchmark -f 3 -wi 5 -i 5 -t 1
```

Because one benchmark operation executes **32 invocations**, sampled latency here is the duration of the entire **batch**, not the percentile of a single `Method.invoke`. Never divide batch p99 by 32 and call it per-invoke p99: percentiles of sums do not scale linearly like that.

For nanosecond-scale operations, timer/sampling overhead and JIT optimization can overshadow the workload; batching makes a code path measurable, provided you report "µs/batch" and invocations per batch honestly.

### 9.2. JMH p99 is not production request p99

An HTTP request can span:

```text
queueing + network + parse + reflection + business logic + IO + serialization
```

JMH measures only the code inside the benchmark method; it does not simulate request arrivals, server thread pools, I/O, or queueing. To evaluate p95/p99 in production:

1. Stand up realistic endpoints and business behavior.
2. Apply controlled load with specified concurrency and request rate.
3. Measure client-side end-to-end latency, including errors and timeouts.
4. Observe CPU, GC, allocation, and queue depths.
5. Compare p50/p95/p99 under matching load and settings.
6. Check for coordinated omission if load generators pause sending during slow responses.

Never conclude a `Method.invoke` change improves production p99 solely from single-threaded, uncontended JMH `ns/op`.

## 10. Benchmark noise and traps to control

### 10.1. JVM/JDK and hardware

Record:

- JDK feature release and patch version, e.g. Java 24.0.x or deployed JDK.
- Vendor and JVM implementation.
- CPU architecture, core count, clock speed, power-management policy, and thermal state.
- OS, container quotas, and CPU pinning if applied.
- JVM flags, heap size, GC, and JIT mode.
- Thread count, fork count, iteration counts, and duration per iteration.
- Classpath/module path, build compiler, and JMH version.

Changing JDK, CPU, and JMH configs simultaneously makes it impossible to tell why numbers shifted.

### 10.2. Warmup must be sufficient and observed

Warmup lets the JIT optimize paths and stabilize caches, yet no universal warmup count exists. If scores steadily rise or fall across measurement iterations, the benchmark may not have stabilized.

A practical workflow:

1. Run JMH with adequate warmup and measurement iterations.
2. Inspect per-iteration and per-fork results instead of only summary scores.
3. Extend warmup if JIT behavior is still shifting.
4. Check for thermal throttling, GC activity, or background processes.
5. Repeat across multiple forks once configuration is locked.

### 10.3. Dead-code elimination and constant folding

The JIT can eliminate work whose outputs go unobserved, or precompute constant expressions when all inputs are known.

Reduce risk by:

- Returning results from `@Benchmark` or passing them to `Blackhole.consume(...)`.
- Using `@Param` or state representing varying data.
- Ensuring the benchmark performs the intended work.
- Avoiding unnecessary logging, printing, or synchronization in the timed region.

Even with JMH, benchmark code requires review. JMH catches many mechanical mistakes, yet cannot ensure a workload represents production.

### 10.4. Identical inputs must also respect semantics

For example, `Method.invoke` returns `Object` and boxes primitives, while `invokeExact` enforces exact method types. If production must return `Object` to a framework, comparing against a direct `int` call compares **two different designs**, not purely dispatch cost.

State the exact question clearly:

- "Which mechanism has lower dispatch cost?" — keep inputs and outputs as close as possible.
- "Which adapter has lower end-to-end cost?" — include all boxing, conversions, validation, and caching.
- "What is the framework cost per request?" — measure realistic request workflows.

All three questions are valid, yet their scores must never be mixed into one table without noting semantic differences.

### 10.5. Never measure in incomparable environments

IDE debuggers, console logging, build daemons, heavy profilers, or background CPU load distort benchmarks. Run JMH from the command line with separate forked processes on consistent hardware across runs.

JFR and JMH `-prof gc` add observation overhead; to quantify profiler overhead, run a baseline pass without profilers alongside it.

## 11. Separating allocation, steady state, and latency in an experimental plan

A clean experimental plan splits into four tracks:

| Track | Execution method | Primary outputs | Claims strictly forbidden |
| --- | --- | --- | --- |
| A — Cold process | Launch fresh JVMs repeatedly, measure until readiness | ms/startup, p50/p95 | Claiming `System.nanoTime` inside `main` covers JVM boot |
| B — First reflective use | JMH `SingleShotTime`, no warmup, multiple forks; document setup | µs/first-use operation | Claiming it equals process startup time |
| C — Steady state | JMH `AverageTime`/`Throughput`, warmup, multiple forks | ns/op, ops/s | Claiming mean `ns/op` proves production p99 |
| D — Allocation & tail | JMH GC profiler, JFR, load testing | B/op, GC, request p95/p99 | Claiming one profiler captures all metrics |

Reflection changes should be guided by **real workload profiles**. For a one-shot CLI, cold start may outweigh 10 ns in steady state. For an RPC server handling millions of requests, steady throughput, GC, and p99 outweigh a few extra milliseconds at startup. For batch ETL, `B/op` and memory bandwidth may dominate.

### 11.1. Baseline and candidate variants

A clear experiment defines two variants:

- **Baseline:** current implementation, e.g. `Method.invoke` with cached metadata.
- **Candidate:** proposed implementation, e.g. cached `MethodHandle` or a different adapter.

Hold inputs and workloads constant. Change **one primary variable at a time**, such as lookup frequency, caching strategy, or handle creation style. Run each variant across the relevant tracks.

Never adopt a candidate merely because one `ns/op` cell looks faster in one run. Verify stability across forks, machines, and JDKs, and check whether allocation, cold start, or tail latency regressed.

## 12. Report template to use instead of a single number

Example report layout for filling in **real measured data**; dashes indicate not yet measured, not zero:

| Metric | Baseline | Candidate | Collection method |
| --- | --- | --- | --- |
| Process startup p50/p95 (ms) | — / — | — / — | N fresh processes, measured to readiness |
| First-use cost (µs/op) | — | — | JMH `SingleShotTime`, no warmup |
| Steady average (ns/op) | — | — | JMH `AverageTime`; forks/iterations recorded |
| Throughput (ops/s) | — | — | JMH `Throughput` |
| Allocation (B/op) | — | — | JMH GC profiler |
| GC count/time | — | — | JFR or runtime metrics |
| Request p50/p95/p99 (ms) | — / — / — | — / — / — | Load test at equal concurrency/RPS |
| Error/timeout rate (%) | — | — | Load test |
| CPU, heap, GC, JDK/OS | — | — | Metadata and observations |

Every table should carry dedicated metadata:

```text
Experiment ID: REFLECT-2026-11
JDK: <vendor, java -version, JVM flags>
Hardware/OS: <CPU, memory, container quota, OS>
Build/Classpath: <git commit, dependencies, JMH version>
Workload: <type, method signature, argument mix, return type>
Setup included: <yes/no, what is outside measured method>
Warmup/Measurement/Forks/Threads: <n, duration>
Sampling/GC profiler: <mode, settings>
Failures/Timeouts: <counts>
Raw results: <path or internal artifact>
Conclusion: <under these conditions, which metrics changed>
```

Never turn numbers from an older JDK into a rule for newer JDKs. Benchmark results must always travel with **JDK version and execution context**; "Java Reflection is X times slower" lacks enough detail to inform architectural decisions.

## 13. Practical decision scenarios

### 13.1. Framework starts slowly yet runs smoothly afterward

Symptoms:

- Elevated process startup and first-request time.
- Good steady throughput and low allocations once caches are built.

Where to measure: classpath/module scanning, annotation scanning, lookups, proxy creation, and class initialization. Optimize hot `Method.invoke` only if profiling puts it on the critical path. Consider caching metadata, narrowing scans, or choosing lazy vs. eager initialization according to readiness goals.

### 13.2. Fast microbenchmark yet poor production p99

Symptoms:

- Low `ns/op` in JMH.
- p99 climbs under high concurrency with timeouts.

Where to measure: GC pauses, thread-pool saturation, queueing, synchronized blocks, downstream I/O, allocations, and payload sizes. Reflection may be only a tiny slice of request time. Never blindly add `--add-opens` or switch to `MethodHandle` before finding the real bottleneck.

### 13.3. Throughput unchanged while `B/op` rises

Symptoms:

- Similar mean throughput in benchmarks.
- Allocation rate and GC work increase noticeably in the candidate.

Where to measure: boxing/varargs, temporary arrays, lookup objects, metadata caches, and adapter wrappers. Estimate impact under expected load, for instance:

```text
allocationRate(B/s) ≈ allocationPerOperation(B/op) × throughput(ops/s)
```

This is a normalized scaling estimate for the same workload, not total process allocation. At high throughput, a few dozen extra bytes per op can generate heavy allocation pressure even when `ns/op` barely moves.

### 13.4. Cold start improves while steady state regresses

Eager metadata initialization can speed up the first request at the expense of startup. Lazy initialization improves startup while slowing the first request. Use product priorities (CLI latency, readiness, p99 SLO, throughput) to weigh trade-offs rather than optimizing a single metric blindly.

## 14. Pre-review checklist for measurement results

- [ ] Described the timed region and clarified which cold-start definition applies?
- [ ] Separated startup, first-use, steady state, and request latency?
- [ ] Stated explicitly whether `getMethod`/`getDeclaredMethod` is inside the benchmark?
- [ ] Returned values from benchmark methods or used `Blackhole` to avoid DCE?
- [ ] Included warmup, measurement iterations, and multiple forks?
- [ ] Compared identical workloads on identical JDK/hardware/JVM flags?
- [ ] Audited input data, overloads, boxing, and return types?
- [ ] Reported `B/op` or allocation profiles where GC matters?
- [ ] Measured real request p95/p99 and error rates when SLAs require them?
- [ ] Included raw results, metadata, variance, and fork counts?
- [ ] Noted limitations of JMH `SingleShotTime` for JVM startup?
- [ ] Avoided legacy reflection fallback flags that are no-ops on JDK 22+?

If many answers are "no," the numbers may **spark hypotheses**, yet are insufficient to prove an implementation performs better in production.

## 15. Self-check exercises

**Exercise 1.** A JMH benchmark measures `Method.invoke` after warmup and reports `25 ns/op`. Can we conclude the first Reflection call during CLI startup also takes 25 ns?

*Answer:* No. `25 ns/op` is the steady-state cost of a warmed benchmark; first use includes lookup, class loading, resolution, and other steps depending on measurement boundaries.

**Exercise 2.** Does `Mode.SingleShotTime` accurately measure the time from when the OS spawns the JVM until the program is ready?

*Answer:* No. JMH boots the harness before running the benchmark method. To measure process startup, use external timing until the readiness signal.

**Exercise 3.** Two implementations have identical `ns/op`, with A at `8 B/op` and B at `96 B/op`. Which should you pick?

*Answer:* You cannot decide on `ns/op` alone. Evaluate allocation rate at real load, GC pauses, heap, p99, stability, and requirements; `B/op` must be verified on a representative workload.

**Exercise 4.** Why cannot you divide the p99 of a benchmark method running 32 `Method.invoke` calls by 32 to get per-invocation p99?

*Answer:* Percentiles of sums of multiple calls do not scale linearly into single-element percentiles; measurements also include loop overhead, scheduling, and cross-call correlations.

**Exercise 5.** Why must you specify whether `Method` is stored in a `static final` field or a mutable field?

*Answer:* Whether the JIT can treat metadata as a stable value affects optimization, especially after JEP 416. The two storage choices can yield different results on the same JDK and workload.

**Exercise 6.** On JDK 24, is setting `-Djdk.reflect.useDirectMethodHandle=false` a valid way to benchmark the legacy core reflection implementation?

*Answer:* No. JDK 22 removed the legacy implementation; that property is a no-op. Benchmark the current JDK and workload directly.

**Exercise 7.** Are `JMH -prof gc` and JFR `ObjectAllocationSample` complete substitutes for each other?

*Answer:* No. The JMH GC profiler gives normalized microbenchmark metrics such as `B/op`; JFR sampling helps locate allocation/GC hotspots in larger workloads without providing exact `B/op` for every call.

**Exercise 8.** A team switches to `MethodHandle`, sees a 5% throughput gain in JMH, yet HTTP request p99 does not budge. Can they claim improved production latency?

*Answer:* Not yet. Check whether bottlenecks lie elsewhere, along with concurrency, GC, and queueing. They only have evidence of benchmark throughput improvement under measured conditions.

**Exercise 9.** Why do steady-state benchmarks typically need multiple forks?

*Answer:* Each fork has an independent JVM/JIT/GC state, revealing cross-process variance and reducing reliance on a single unusual run.

**Exercise 10.** A server processes `10,000 ops/s` and allocates `40 B/op` in the measured workload. What is the allocation rate of **just that workload portion**?

*Answer:* Roughly `400,000 B/s` via `10,000 × 40`, excluding allocations elsewhere in the process; this is a conditional estimation.

## 16. Key Takeaways

Do not use a single `ns/op` figure to summarize all Reflection performance. Separate **cold process startup** from **first reflective use**, separate **steady-state average/throughput** from **allocation `B/op`**, and measure **end-to-end p95/p99 latency** when application SLOs are the goal.

JMH enables controlled JVM microbenchmarking with warmup, forks, and measurements; `SingleShotTime` fits unrepeated operations, `AverageTime`/`Throughput` fit steady state, `SampleTime` fits method-level latency distributions, and `-prof gc` tracks allocations. JFR and load tests supply real runtime and request context.

JEP 416 changed Reflection's internal implementation starting in Java 18, not a promise of speedup across all scenarios. On JDK 22+, the legacy reflection mechanism has been removed. **A good benchmark has a clear question, clear boundaries, clear units, reproducible results, and explicit interpretive limits**—never a single isolated number.

### Official references

- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Oracle JDK 22 Release Notes — Old Core Reflection Implementation removed](https://www.oracle.com/java/technologies/javase/22all-relnotes.html).
- [OpenJDK — Java Microbenchmark Harness (JMH) project](https://github.com/openjdk/jmh).
- [OpenJDK JMH Sample 02 — Benchmark Modes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_02_BenchmarkModes.java).
- [OpenJDK JMH Sample 10 — Constant Folding](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java).
- [OpenJDK JMH Sample 35 — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java).
- [Oracle Java SE 24 — Method](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/Method.html).
- [Oracle Java SE 24 — MethodHandle](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Oracle Java SE 24 — Diagnostic Tools / Java Flight Recorder](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html).
- [Oracle Java SE 24 — jcmd Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html).
- [Oracle Java SE 24 — jfr Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html).
