# Benchmarking a Single Fixed Target vs. Rotating Targets to Reflect Real Application Call Patterns

> **Chapter:** Reflection and Performance  
> **Module:** JAVA_VERSION_JAVA18 — study Java 18 changes still applicable on modern JDKs and verify Reflection and MethodHandle contracts empirically.  
> **Scope:** Measure method invocation performance directly, via `java.lang.reflect.Method`, and via `java.lang.invoke.MethodHandle` under two load shapes: the same target repeatedly, and multiple targets selected continuously. Do not use workarounds or deprecated APIs; all measurements must be run on the actual JDK and workload of your application.

## 1. Why can benchmarking a single method lead to wrong conclusions?

Suppose a framework dispatches handlers/plugins based on message type:

- **Application A:** every request invokes the same handler and the same `Method`; the JIT observes a single stable target.
- **Application B:** requests alternate across multiple plugins, each with its own implementation class and `Method`; the target at the same call site changes constantly.

A benchmark calling a single fixed `Method` over and over does not necessarily predict performance when the application picks an element from a `Method[]` table per request. In the second scenario, the JIT may struggle more to specialize/inline, and code also pays the cost of target selection.

**The right question is not merely "how many ns/op does reflection take?", but "what target distribution does the application call, and how is metadata cached?"**

## 2. Java 18 context: JEP 416 changed implementation, not the API contract

JEP 416 in Java 18 reimplemented Core Reflection on top of Method Handles. Familiar APIs like `Method.invoke`, `Constructor.newInstance`, and `Field.get/set` keep their public contracts, yet internal paths may be optimized by the JIT differently than in older JDKs.

JEP 416 notes a key condition for performance: `Method`, `Constructor`, or `Field` objects stored where the JIT can treat them as constants—such as `static final` fields—favor constant folding; conversely, metadata fetched from non-constant fields or array elements can be harder to optimize. This is an **observation about optimization potential**, not a promise that "`static final` is always X% faster" on every JDK.

Measure these two code patterns separately:

~~~java
// Fixed target; metadata has an opportunity to be seen as constant by the JIT.
private static final Method CONSTANT_METHOD = lookupOnce();

// Target selected dynamically per request; array slot varies.
Method chosen = cachedMethods[requestType];
chosen.invoke(receiver, argument);
~~~

Do not infer purely from the name "MethodHandle" that `invokeExact` will always beat `Method.invoke`. Cost depends on call-site shape, target stability, parameter types, boxing/unboxing, inlining depth, and adapters used.

## 3. Experimental design: two independent axes

### 3.1. Axis A — invocation style

| Invocation style | API | What to observe |
| --- | --- | --- |
| Direct | `receiver.compute(x)` | Baseline with standard Java dispatch. |
| Cached reflection | `method.invoke(receiver, x)` | Reflection cost after metadata has been looked up and cached. |
| Cached MethodHandle | `handle.invokeExact(receiver, x)` | Cost of a handle created and type-adapted before measurement. |

In this lesson, `MethodHandle` is created once via `MethodHandles.Lookup.unreflect` and adapted once via `asType` during setup to share a common signature. Handle type adaptation during setup is **excluded** from per-call measurements.

### 3.2. Axis B — target distribution

| Scenario | Targets at one call site | Real-world meaning |
| --- | --- | --- |
| Fixed | One instance, one `Method`, or one `MethodHandle` | One hot route, adapter, or repeated getter. |
| Dynamic-1 | Indexed through an array, yet only one target | Includes selection/indexing overhead even when the target set has size one. |
| Dynamic-2 | Alternates between two implementation classes | Simulates an application with two common handler types. |
| Dynamic-8 | Alternates across eight implementation classes | Simulates a registry/plugin system with many distinct targets. |
| Constant-field (control) | Metadata stored in `static final` | Tests separately the constant-folding-friendly condition mentioned by JEP 416. |

These selection distributions **do not match every production application**. If telemetry shows 95% of requests hit one handler, add a skewed 95/5 distribution to your benchmark instead of relying solely on uniform 1/2 or 1/8 rotation.

### 3.3. Variables that must remain consistent

- Identical JDK, JVM vendor, VM flags, host machine, background load, and thread count.
- Identical target method signature and identical business operation across all three invocation styles.
- Identical receiver list and target selection rule across dynamic measurements.
- `Method` and `MethodHandle` looked up **before** measurement in cached-call benchmarks.
- Each benchmark invokes a target method exactly once; never slip lookup or handle creation into only one branch.
- Return results from benchmarks or pass them to `Blackhole.consume` to prevent dead-code elimination.

## 4. Use JMH, not a `System.nanoTime()` loop

OpenJDK's JMH (Java Microbenchmark Harness) manages warmup, measurement iterations, JVM forks, result consumption, statistics, and many compiler optimization pitfalls. JMH **is not bundled with the JDK**; you must add JMH dependencies and its annotation processor in a separate benchmark project.

For example:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    method.invoke(receiver, 42);
}
long elapsed = System.nanoTime() - start;
~~~

This loop is insufficient to draw conclusions because it may lack warmup or suffer from constant folding, DCE, unexpected JIT inlining, GC interference, or loop optimizations. `System.nanoTime()` remains useful for measuring end-to-end duration of real business tasks, yet cannot replace JMH for microbenchmark comparisons.

Recommended starting configuration (illustrative test settings, not a rigid standard):

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
@Threads(1)
~~~

JMH reports scores and statistical uncertainty; avoid claiming "10% faster" when error intervals overlap heavily or fork/iteration counts are too small.

## 5. Complete benchmark: fixed, dynamic-1/2/8, and static-final

Create a separate JMH benchmark project following official instructions. Place the code below in `src/main/java/example/bench/DispatchBenchmark.java`, adjusting packages if your generated project differs.

The Java APIs are compatible with Java 18+; JMH dependencies are required to compile the annotations:

~~~java
package example.bench;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Threads;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
@Threads(1)
public class DispatchBenchmark {
    public interface Operation {
        int compute(int x);
    }

    // Eight distinct target classes with the same signature. The operation is
    // intentionally tiny to observe call overhead; this is not a realistic CPU workload.
    public static final class Op0 implements Operation {
        public int compute(int x) { return x + 1; }
    }
    public static final class Op1 implements Operation {
        public int compute(int x) { return x + 2; }
    }
    public static final class Op2 implements Operation {
        public int compute(int x) { return x + 3; }
    }
    public static final class Op3 implements Operation {
        public int compute(int x) { return x + 4; }
    }
    public static final class Op4 implements Operation {
        public int compute(int x) { return x + 5; }
    }
    public static final class Op5 implements Operation {
        public int compute(int x) { return x + 6; }
    }
    public static final class Op6 implements Operation {
        public int compute(int x) { return x + 7; }
    }
    public static final class Op7 implements Operation {
        public int compute(int x) { return x + 8; }
    }

    private static final Operation CONSTANT_RECEIVER = new Op0();
    private static final Method CONSTANT_METHOD;
    private static final MethodHandle CONSTANT_HANDLE;

    static {
        try {
            CONSTANT_METHOD = Op0.class.getMethod("compute", int.class);
            CONSTANT_HANDLE = MethodHandles.lookup()
                    .unreflect(CONSTANT_METHOD)
                    .asType(MethodType.methodType(
                            int.class, Operation.class, int.class));
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @State(Scope.Thread)
    public static class InvocationState {
        // Values change across invocations to avoid benchmarking a single
        // computation on a constant argument.
        public int input = 17;
        public int cursor;

        // Only use 1, 2, 8 so & (targetCount - 1) stays valid.
        @Param({"1", "2", "8"})
        public int targetCount;

        public Operation[] receivers;
        public Method[] methods;
        public MethodHandle[] handles;
        public Operation fixedReceiver;
        public Method fixedMethod;
        public MethodHandle fixedHandle;

        @Setup(Level.Trial)
        public void prepare() throws ReflectiveOperationException {
            receivers = new Operation[] {
                new Op0(), new Op1(), new Op2(), new Op3(),
                new Op4(), new Op5(), new Op6(), new Op7()
            };
            methods = new Method[receivers.length];
            handles = new MethodHandle[receivers.length];

            MethodHandles.Lookup lookup = MethodHandles.lookup();
            MethodType commonType = MethodType.methodType(
                    int.class, Operation.class, int.class);

            for (int i = 0; i < receivers.length; i++) {
                // Each Method represents the compute method on target class i.
                methods[i] = receivers[i].getClass()
                        .getMethod("compute", int.class);

                // Adapt once to (Operation, int) -> int;
                // never call asType inside @Benchmark methods.
                handles[i] = lookup.unreflect(methods[i])
                        .asType(commonType);
            }

            fixedReceiver = receivers[0];
            fixedMethod = methods[0];
            fixedHandle = handles[0];
        }

        public int nextIndex() {
            return cursor++ & (targetCount - 1);
        }
    }

    // Group 1: single fixed target. All read metadata/handles from State.
    @Benchmark
    public int directFixed(InvocationState s) {
        return s.fixedReceiver.compute(++s.input);
    }

    @Benchmark
    public int reflectionFixed(InvocationState s)
            throws ReflectiveOperationException {
        return (Integer) s.fixedMethod.invoke(
                s.fixedReceiver, ++s.input);
    }

    @Benchmark
    public int methodHandleFixed(InvocationState s) throws Throwable {
        return (int) s.fixedHandle.invokeExact(
                s.fixedReceiver, ++s.input);
    }

    // Group 2: same call site, targets fetched from arrays; target diversity
    // is controlled via @Param targetCount = 1/2/8.
    @Benchmark
    public int directDynamic(InvocationState s) {
        int i = s.nextIndex();
        return s.receivers[i].compute(++s.input);
    }

    @Benchmark
    public int reflectionDynamic(InvocationState s)
            throws ReflectiveOperationException {
        int i = s.nextIndex();
        return (Integer) s.methods[i].invoke(
                s.receivers[i], ++s.input);
    }

    @Benchmark
    public int methodHandleDynamic(InvocationState s) throws Throwable {
        int i = s.nextIndex();
        return (int) s.handles[i].invokeExact(
                s.receivers[i], ++s.input);
    }

    // Control group: metadata in static final.
    // Separately measures the JIT's ability to see Method/MethodHandle as a
    // constant; do not merge into the State-cached group.
    @Benchmark
    public int reflectionConstant(InvocationState s)
            throws ReflectiveOperationException {
        return (Integer) CONSTANT_METHOD.invoke(
                CONSTANT_RECEIVER, ++s.input);
    }

    @Benchmark
    public int methodHandleConstant(InvocationState s) throws Throwable {
        return (int) CONSTANT_HANDLE.invokeExact(
                CONSTANT_RECEIVER, ++s.input);
    }
}
~~~

### 5.1. Why this example is meaningful

1. All three invocation forms execute `compute(int)` with an input that varies across invocations.
2. `@State(Scope.Thread)` keeps `input` and `cursor` private to each JMH worker, avoiding counter contention in single-thread runs.
3. `@Setup(Level.Trial)` builds the `Method[]`/`MethodHandle[]` caches before measurement.
4. `@Param({"1","2","8"})` varies **the number of selectable targets** while keeping the `Dynamic` benchmark source identical.
5. Uses eight distinct classes rather than eight instances of one class: if every `Method` points to the same implementation, the benchmark does not exercise multiple code targets.
6. The two `Constant` benchmarks let you compare `static final` against `@State` caching; this is a separate control, not an equivalent variant of "multiple targets."
7. The `int` return value is consumed by JMH to curb dead-code elimination. Target output varies with both `input` and implementation class.

### 5.2. Limitations of the sample model

- `nextIndex()` uses uniform rotation and bitmasking: valid only for power-of-two target counts. To test 3 or 5 targets, replace it with suitable indexing logic.
- The `Fixed` group performs no index selection; the `Dynamic` group includes index selection, array loads, and rotating targets. That is an **intentional workload cost**, not purely reflection overhead.
- `Method.invoke` requires boxing the `int` argument and boxing the return value; `MethodHandle.invokeExact` passes `int` directly at this call site. Thus measurements reflect **the full cost of each invocation mechanism in the example**, not a single isolated JVM instruction.
- Because the target method merely adds a small constant, dispatch overhead dominates. When real work takes milliseconds, nanosecond invocation differences may be negligible.
- `@State` does not make `fixedMethod` a `static final` constant. Do not assume `reflectionFixed` optimizes identically to `reflectionConstant`.

## 6. Running JMH properly

OpenJDK recommends generating a benchmark project with the JMH Maven archetype so annotation processing and harness generation are configured properly. The commands below are **instructions**, not executed benchmark results:

~~~bash
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DgroupId=example.bench -DartifactId=reflection-bench -Dversion=1.0
cd reflection-bench
~~~

Copy `DispatchBenchmark.java` into the matching package directory; configure the Maven compiler plugin for `--release 18` or source/target matching your JDK. Use a stable JMH release managed by the Maven archetype or your project; JMH is not a core JDK API.

~~~bash
mvn -DskipTests package
java -jar target/benchmarks.jar '.*DispatchBenchmark.*' -wi 5 -i 5 -f 3 -t 1
~~~

One way to save machine-readable output:

~~~bash
java -jar target/benchmarks.jar '.*DispatchBenchmark.*' -rf json -rff results.json
~~~

Each `@Param` generates a separate benchmark case; across eight `@Benchmark` methods, JMH emits many result rows. Filter by method name and `targetCount`, and record JDK vendor/version, JVM args, OS, CPU, hardware specs, and exact command executed.

**Do not pre-fill hypothetical `ns/op` numbers.** Scores and error margins are meaningful only after running on a concrete target environment. Re-run multiple times and vary execution order if noise or resource contention is suspected.

## 7. Reading results through two distinct comparisons

### 7.1. Within the same target distribution, compare invocation styles

For example, with `targetCount = 8`:

| Group | Benchmark | What is compared |
| --- | --- | --- |
| Direct | `directDynamic` | Standard Java dispatch + target selection. |
| Reflection | `reflectionDynamic` | Cached `Method.invoke` + target selection and argument/return adaptation. |
| MethodHandle | `methodHandleDynamic` | Cached typed `invokeExact` + target selection. |

Comparing `reflectionFixed` against `directDynamic` changes **both the invocation mechanism and the target distribution**, making it invalid to attribute the difference to reflection.

### 7.2. Within the same invocation style, compare target distributions

For example, compare `reflectionDynamic` across `targetCount = 1`, `2`, and `8`. All three traverse the exact same benchmark method and indexing logic; only the cardinality of distinct classes/`Method`s increases.

Comparing `reflectionFixed` against `reflectionDynamic (targetCount = 1)` also highlights selection/array-indexing overhead even when only one target exists. Do not subtract the two scores and call the difference "the cost of one array read": the JIT can optimize the two code shapes differently.

### 7.3. Constant-foldable control

Compare `reflectionConstant` against `reflectionFixed`, and `methodHandleConstant` against `methodHandleFixed`, separately. This isolates **metadata storage placement**, which can influence constant folding per JEP 416. Never treat `static final` as a proxy for workloads that continually look up from a multi-method registry.

Leave report tables empty until real measurements exist:

| Scenario | Invocation style | JDK | Score (ns/op) | Error/CI | Notes |
| --- | --- | --- | --- | --- | --- |
| Fixed | Direct | … | … | … | State-cached receiver |
| Fixed | Reflection | … | … | … | State-cached Method |
| Fixed | MethodHandle | … | … | … | State-cached MH |
| Dynamic-1/2/8 | Direct | … | … | … | Target selected from array |
| Dynamic-1/2/8 | Reflection | … | … | … | Method[] |
| Dynamic-1/2/8 | MethodHandle | … | … | … | MethodHandle[] |
| Constant | Reflection/MH | … | … | … | static final |

## 8. Making benchmarks closer to real applications

The example above tests polymorphism across targets sharing one signature. To mirror a real application, examine:

| Real-world characteristic | Benchmark adjustment |
| --- | --- |
| 90–99% of requests hit one handler | Use a **skewed/hot** distribution (e.g., 95/5) instead of uniform 1/8 rotation. |
| Handler selected by key from a registry | Place map lookup in a separate **end-to-end** group; keep invoke-only separate for analysis. |
| Per-class `Method` cache experiences contention | Benchmark both single-thread and multi-thread runs against the real shared cache. |
| Signature takes Object/JSON rather than `int` | Use realistic parameter types to avoid artificial boxing or missing serialization costs. |
| Target has substantial execution time | Increase handler complexity and measure end-to-end throughput/latency as well. |
| Targets actually change over time | Update the registry at realistic frequencies in a separate benchmark rather than mutating `Method[]` every nanosecond if updates are rare. |
| Handlers throw exceptions at a notable rate | Add a dedicated exception scenario since stack-trace, catch, and wrapping costs differ from success paths. |

### 8.1. 95/5 hot distribution

A simple variant for eight targets:

~~~java
// In State, cursor advances across invocations.
// 972/1024 iterations (~94.9%) pick target 0; the remainder
// are spread across targets 1..7.
int n = s.cursor++ & 1023;
int i = n < 972 ? 0 : 1 + ((n - 972) % 7);
Operation receiver = s.receivers[i];
Method method = s.methods[i];
return (Integer) method.invoke(receiver, ++s.input);
~~~

This yields roughly 95% calls to target 0 and the remaining 5% roughly evenly split across the other targets over a 1,024-call cycle. Use the identical selection function for `direct`, `reflection`, and `methodHandle` to remain fair. In real systems, replace illustrative ratios with collected request telemetry.

### 8.2. Separating invoke-only from lookup + invoke

Two valid workloads answer different questions:

~~~java
// A. Metadata is cached for the app lifetime; measure dispatch/invoke only.
Method cached = methods[i];
Object result = cached.invoke(receiver, x);

// B. Production really looks up the method per request; measure the whole pipeline.
Method lookedUp = receiver.getClass().getMethod("compute", int.class);
Object resultWithLookup = lookedUp.invoke(receiver, x);
~~~

If your application caches metadata while your benchmark runs lookup on every iteration, you measure an extra cost absent from the real hot path. Conversely, if your application **has no cache**, reporting invoke-only numbers understates actual operational cost.

## 9. JMH traps that distort conclusions

| Trap | Why it is dangerous | Mitigation |
| --- | --- | --- |
| No warmup | Mixes interpreted execution, profiling, and JIT compilation | Use warmup iterations and forks; keep VM/JIT logs for deeper analysis. |
| Single JVM fork | Results depend heavily on one VM state and code cache | Use multiple forks, report score/error and measurement spread. |
| Unconsumed results | JIT can delete the computation | Return values from `@Benchmark` or use `Blackhole`. |
| Unchanging constant inputs | JIT can constant-fold results | Use reasonably varying `@State` data. |
| Lookup inside reflection branch only | Compares unequal work | Separate metadata lookup benchmarks from cached invocation benchmarks. |
| Calling `MethodHandle.asType` inside measurement loop | Measures adapter creation too | Adapt handles once in `@Setup` if production caches them too. |
| Using one class for all targets | Call site still sees a single implementation | Use distinct target classes with distinct code matching the workload. |
| Overlooking boxing in `Method.invoke` | Gap may stem from conversions/GC rather than dispatch alone | Report parameter types and allocation rates; add reference-type cases if needed. |
| Measuring dynamic-8 only and generalizing | Real target distributions may be heavily skewed | Measure fixed, 2, 8, and hot distributions from telemetry. |
| Multi-threaded run with unsynchronized shared state | Race conditions, cache contention, broken semantics | Use `Scope.Thread` for per-thread measurements; benchmark concurrency separately with proper state. |
| Trusting a single absolute number | Varies by JVM, OS, CPU, flags, GC, background load | Record full environment details and repeat measurements. |

The official JMH Samples include `DeadCode` and `ConstantFold`, illustrating why returning results and avoiding constant inputs matter. However, using JMH does not automatically turn an unrepresentative workload into a good benchmark.

## 10. When is optimizing reflection actually worth doing?

Assess how much method invocation contributes to total latency:

~~~text
Total request time
  = route/plugin selection
  + metadata lookup/cache
  + dispatch/invoke
  + business logic
  + network / database I/O
  + serialization / logging / GC ...
~~~

If a handler spends milliseconds querying a database, replacing `Method.invoke` with `MethodHandle` to save a few nanoseconds (even if measurable) will rarely move end-to-end latency noticeably. Conversely, across millions of tiny method calls in a serializer or rule engine, dispatch overhead can accumulate substantially.

Decision workflow:

1. Profile the real application to prove invocation accounts for a significant share of time.
2. Record target distribution, implementation count, cache hit rate, and parameter shapes.
3. Build fixed/multi/skewed JMH benchmarks matching the real operation.
4. Inspect scores, uncertainty, allocations, and behavior across target JDKs.
5. Choose the simplest design meeting requirements; re-verify end-to-end.

**Do not replace all reflection with `MethodHandle` just because a "fixed constant" benchmark looks fast.** JEP 416 already modernized Core Reflection's underlying implementation; the benefit of rewriting application code must be proven on real workloads.

## 11. Self-check questions

1. Why does benchmarking a single fixed `Method` fail to reliably predict the performance of a multi-target plugin registry?
2. What did JEP 416 change, and what did it not change, in the public reflection API?
3. Why is a separate `static final Method` scenario needed?
4. What is the difference between `reflectionFixed` and `reflectionDynamic(targetCount=1)`?
5. Why do `targetCount=2` and `targetCount=8` help observe call-site polymorphism?
6. What are the roles of `@State(Scope.Thread)`, `@Param`, and `@Setup(Level.Trial)`?
7. Why should `MethodHandle.asType` not be called inside a `@Benchmark` method?
8. Why can `Method.invoke` incur boxing while `invokeExact` with `int` does not?
9. If an application caches metadata, what is wrong with a benchmark calling `getMethod` on every iteration?
10. Why must benchmark results be consumed?
11. When is a 95/5 target distribution preferable to uniform rotation?
12. Why does a small difference in `ns/op` not automatically improve request latency?

**Practice task:** run `DispatchBenchmark` on at least two JDKs supported by your project (for instance JDK 18 and a modern LTS release). Compare `reflectionDynamic` across 1/2/8 targets; do the same for MethodHandle and direct calls. Next add the 95/5 scenario, record results, and propose plausible explanations without asserting unverified causes lacking profiler/JIT evidence. Finally measure lookup+invoke separately and inspect how much each portion contributes to a real request.

## Official references

- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 implementation impact and conditions under which metadata can constant-fold.
- [OpenJDK — JMH project/README](https://github.com/openjdk/jmh): standard benchmark project setup and microbenchmark limitations.
- [OpenJDK — JMH Samples: Dead Code](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java): consuming results to prevent DCE.
- [OpenJDK — JMH Samples: Constant Folding](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java): role of `@State` inputs and constant optimizations.
- [Oracle JDK 18 — `Method.invoke`](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/reflect/Method.html): reflection contract, parameters, boxing, and exceptions.
- [Oracle JDK 18 — `MethodHandle.invokeExact`](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandle.html): exact call-site typing and method handles.
- [Oracle JDK 26 — `MethodHandle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): contract still supported on modern JDKs.
