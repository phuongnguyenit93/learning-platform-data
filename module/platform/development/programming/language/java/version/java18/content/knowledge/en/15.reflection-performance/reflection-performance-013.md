# Practical Evaluation of Caching and Choosing Between Reflection and MethodHandle Using Evidence on Your Target JDK

## 1. Goal and scope

Frameworks handling diverse objects frequently locate and invoke methods from configuration: data mappers, plugin systems, serialization libraries, dependency injectors, or dispatchers. Looking up a method on every call can incur metadata discovery costs. Yet once cached, is `Method.invoke()` or `MethodHandle.invokeExact()` faster? **There is no single answer valid across every JDK, call site, and workload.**

This lesson belongs to the **Reflection and Performance** chapter of module `JAVA_VERSION_JAVA18`. The module examines Java 18 changes still relevant on modern JDKs while requiring empirical verification of Reflection and MethodHandle behavior on the JDK you actually run. The starting point is JEP 416 in JDK 18: Core Reflection was reimplemented on top of method handles. Hence performance claims from the legacy Reflection era should not be applied mechanically to modern JDKs.

After this lesson, you will be able to:

- Distinguish **method lookup cost**, **call preparation cost**, and **repeated invocation cost**.
- Design measurements for direct calls, cached `Method`, cached `MethodHandle`, and per-call lookups.
- Use JMH to curb distortions from JIT compilation, dead-code elimination, and insufficient warmup.
- Understand benefits and risks of caching with `static final`, instance caches, and dynamic class loaders.
- Account for signatures, boxing/unboxing, exceptions, and access permissions when comparing the two APIs.
- Record results with JDK/vendor/VM flags, units, fork counts, warmup, and variance.
- Make implementation decisions based on **evidence measured in your real environment**, not slogans.

**Limitation:** this lesson provides benchmark programs and measurement procedures, without fabricating `ns/op` numbers for unexecuted JDKs. Learners must execute them on target JVMs and hardware to populate results.

## 2. Understanding JEP 416 accurately before comparing

Starting in JDK 18, JEP 416 reimplemented `java.lang.reflect.Method`, `Constructor`, and `Field` using `java.lang.invoke`. This is primarily an internal JDK implementation change, not a public API change forcing applications to abandon Reflection.

Performance implications:

- You cannot assume current Core Reflection runs through a legacy native mechanism completely separate from MethodHandle.
- When a `Method` or `Field` object is stored where the JIT can treat it as constant—such as `static final` in some situations—optimization can differ markedly from metadata sitting in a mutable field.
- `MethodHandle` is a strongly typed callable reference; `invokeExact` can optimize cleanly with the JIT if the call site is stable, yet still depends on types, polymorphism, handle storage, and workload.
- There is no API guarantee that every cached `MethodHandle` call must run faster than every cached `Method` call.

JEP 416 is **not** a reason to toggle back to the old Reflection implementation. Historical workarounds for transitional JDK releases are not modern optimization foundations. Sound practice is re-measuring on the JDK you actually run.

### Cost flow diagram

~~~text
Real request
    |
    v
Determine declaring class, name, and signature
    |
    +-- Discovery: getMethod / getDeclaredMethod / Lookup.findVirtual
    |
    v
Check access and prepare invocation mechanism
    |
    +-- Cache Method or MethodHandle under a valid key
    |
    v
Repeatedly invoke the same method
    |
    +-- Method.invoke(...)
    +-- MethodHandle.invokeExact(...) or invoke(...)
    |
    v
Verify output, latency, allocation, exceptions, correctness
~~~

If a method is called **once**, preparation cost may dominate total time. If the same method is called **millions of times**, per-call cost and JIT optimization potential may matter more. Measure the actual breakdown of your application.

## 3. Categorizing costs before benchmarking

| Cost | Example | How to measure |
| --- | --- | --- |
| Metadata lookup | `clazz.getMethod("compute", long.class)` | Benchmark lookup path separately; do not mix with cached baselines to draw invoke conclusions. |
| MethodHandle creation | `lookup.findVirtual(...)` | Separate from steady-state invocation, or measure end-to-end if every request creates handles. |
| Actual invocation | `Method.invoke`, `MethodHandle.invokeExact` | Finish lookups ahead of measurement. |
| Value conversion | Boxing/unboxing when `Method.invoke` returns `Object`; `asType` when adapting MethodHandles | Record parameter and return types explicitly; match application paths. |
| Access checks | Access checks at handle creation and per Reflection contract | Use valid matching access levels; never measure JPMS bypass tricks. |
| Application plumbing | Key construction, map lookups, logging, dispatch, validation | Measure separately and end-to-end to see true cost proportions. |

A benchmark comparing only the `invoke` statement **does not** prove migrating an entire framework to MethodHandle makes it faster. Conversely, if every request calls `getDeclaredMethod`, caching metadata can make a huge difference regardless of which invocation API you pick.

## 4. Conditions to control for reliable results

The JVM optimizes aggressively once code runs frequently enough. Thus wrapping `System.nanoTime()` around a few iterations in `main` easily produces misleading results:

~~~java
// Do not use this pattern to draw performance conclusions.
long start = System.nanoTime();
for (int i = 0; i < 1_000; i++) {
    method.invoke(target, i);
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

Issues that can occur:

1. Insufficient warmup for HotSpot to compile hot code.
2. JIT may eliminate calls or computations if results go unused.
3. Measurement mixes initialization, lookup, JIT compilation, and GC.
4. CPU frequency scaling, OS scheduling, thermal throttling, and background activity add noise.
5. Overly tiny benchmarks can measure loop/harness overhead.
6. Repeated trials in the same JVM share profiles, code cache, and GC state.
7. Reading only a single average hides cross-run stability.

**Use JMH (Java Microbenchmark Harness)** to structure JVM benchmarks with explicit warmup, measurement, and forks. JMH controls many common errors, yet cannot replace thinking carefully about your workload.

## 5. Preparing the environment and recording configuration trail

Before running JMH, record the Java and JVM versions:

~~~sh
java -version
javac -version
java -XshowSettings:vm -version
~~~

Also save:

- JDK vendor, full version, patch/build, and CPU architecture.
- Operating system, core count, bare-metal vs. container environment, and CPU/memory limits.
- Actual VM flags used; whether `-Xms`, `-Xmx`, or non-default GC options are set.
- JMH version, fork count, warmup iterations, measurement iterations, and threads.
- Measurement goal: throughput vs. average time, `ns/op` vs. `ops/s`.
- Input data, method type, method complexity, and call-site shape.

When comparing two JDK releases, hold workload, hardware, and measurement methodology constant. If a framework runs across multiple threads or multiple class loaders, benchmark those factors too; single-threaded runs miss contention and polymorphism.

## 6. Creating a benchmark project with JMH

The simplest approach per official OpenJDK JMH guidance is generating a standalone Maven project using its archetype:

~~~sh
mvn archetype:generate -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DgroupId=org.sample \
  -DartifactId=reflection-cache-bench \
  -Dversion=1.0
~~~

This command uses Linux/macOS shell line continuation; on Windows PowerShell, enter it on one line or use PowerShell's line continuation character.

After creating the project, add `src/main/java/org/sample/ReflectionCacheBenchmark.java`. The archetype configures both JMH dependencies and its annotation processor to generate benchmark runners. **Adding `jmh-core` alone without configuring the annotation processor is insufficient** for a JMH project to work properly.

Build and run:

~~~sh
cd reflection-cache-bench
mvn clean verify
java -jar target/benchmarks.jar ReflectionCacheBenchmark
~~~

If Maven or a JDK is not yet installed locally, set them up following your project's workflow. Never swap out the target JDK just for prettier numbers: the goal is measuring **the actual deployment JVM**.

## 7. Benchmark: direct, cached reflection, and cached `MethodHandle`

This example deliberately uses a public method taking/returning `long`, with the same target and input values. It compares multiple invocation paths sharing identical business logic.

File `src/main/java/org/sample/ReflectionCacheBenchmark.java`:

~~~java
package org.sample;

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
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class ReflectionCacheBenchmark {

    public static final class Calculator {
        public long compute(long value) {
            return Long.rotateLeft(value * 31 + 17, 7);
        }
    }

    private static final Method STATIC_METHOD;
    private static final MethodHandle STATIC_HANDLE;

    static {
        try {
            STATIC_METHOD =
                    Calculator.class.getMethod("compute", long.class);
            STATIC_HANDLE = MethodHandles.lookup().findVirtual(
                    Calculator.class,
                    "compute",
                    MethodType.methodType(long.class, long.class));
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private final Calculator target = new Calculator();

    @Param({"13", "97"})
    public long input;

    private Method stateMethod;
    private MethodHandle stateHandle;

    @Setup(Level.Trial)
    public void prepare() {
        stateMethod = STATIC_METHOD;
        stateHandle = STATIC_HANDLE;
    }

    @Benchmark
    public long direct() {
        return target.compute(input);
    }

    @Benchmark
    public long reflectionCachedStaticFinal() throws Exception {
        return (long) STATIC_METHOD.invoke(target, input);
    }

    @Benchmark
    public long reflectionCachedInState() throws Exception {
        return (long) stateMethod.invoke(target, input);
    }

    @Benchmark
    public long reflectionLookupEachCall() throws Exception {
        Method method =
                Calculator.class.getMethod("compute", long.class);
        return (long) method.invoke(target, input);
    }

    @Benchmark
    public long handleCachedStaticFinal() throws Throwable {
        return (long) STATIC_HANDLE.invokeExact(target, input);
    }

    @Benchmark
    public long handleCachedInState() throws Throwable {
        return (long) stateHandle.invokeExact(target, input);
    }

    @Benchmark
    public long handleLookupEachCall() throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findVirtual(
                Calculator.class,
                "compute",
                MethodType.methodType(long.class, long.class));
        return (long) handle.invokeExact(target, input);
    }
}
~~~

### Design explanation

- `direct` is the baseline: a normal Java call. It is not always a feasible alternative if method names are known only at runtime.
- `reflectionCachedStaticFinal` caches a static `Method`, giving the JIT a stable metadata location.
- `reflectionCachedInState` reads `Method` from benchmark state, modeling metadata not held directly in a static constant field. It is **not** a complete model of a dynamic cache.
- `reflectionLookupEachCall` deliberately looks up metadata every time to reveal the potential cost of repeated lookup.
- `handleCachedStaticFinal` uses a pre-resolved `MethodHandle` with exact signature `(Calculator, long)long`.
- `handleCachedInState` invokes a handle read from benchmark state.
- `handleLookupEachCall` looks up/creates the handle on the hot path, illustrating a pattern usually avoided when the method is fixed.

Every benchmark returns `long` so JMH consumes results and curbs dead-code elimination. `@Param` varies inputs so the benchmark does not evaluate only a single fixed literal.

**Do not misinterpret:** even benchmarks named "lookupEachCall" can have their lookup partially optimized by the JIT when class and method name are constants. To measure genuinely dynamic metadata discovery in a framework, add scenarios with varying classes/names/signatures and realistic cache-miss rates.

### Why must `invokeExact` match types exactly?

`STATIC_HANDLE.type()` equals:

~~~text
(Calculator,long)long
~~~

The invocation:

~~~java
long answer = (long) STATIC_HANDLE.invokeExact(target, input);
~~~

must match receiver, parameter, and return types at the call site. Omitting the return cast or passing `Object` instead of `Calculator` throws `WrongMethodTypeException`. `MethodHandle.invoke` permits certain conversions via `asType` semantics, which can change timings. When an application actually uses `invoke` with conversions, benchmark that exact path rather than using `invokeExact` as a proxy.

## 8. Running the benchmark, collecting results, and validating

Example command running this benchmark and writing JSON output:

~~~sh
java -jar target/benchmarks.jar ReflectionCacheBenchmark \
  -rf json -rff target/reflection-cache-results.json
~~~

Warmup/measurement/fork annotations are picked up by JMH; CLI flags can override them when needed. Run `java -jar target/benchmarks.jar -h` to inspect options for your installed JMH version.

In `Mode.AverageTime`, lower `ns/op` is generally better for identical semantics and workloads. `Score Error` and cross-fork spread also matter; if two results overlap within error margins, **do not declare a winner**.

Blank result table template **for learners to populate after running**, not pre-measured data:

| Scenario | JDK / VM | ns/op | Score error | B/op (if GC profiler run) | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| Direct call | ... | ... | ... | ... | Optimal Java source baseline |
| Method cached static final | ... | ... | ... | ... | Constant metadata |
| Method cached in state | ... | ... | ... | ... | Metadata via state |
| Method lookup each call | ... | ... | ... | ... | Discovery and invocation |
| MethodHandle cached static final | ... | ... | ... | ... | Exact signature |
| MethodHandle cached in state | ... | ... | ... | ... | Handle via state |
| MethodHandle lookup each call | ... | ... | ... | ... | Lookup + invocation |

Measure allocations if needed:

~~~sh
java -jar target/benchmarks.jar ReflectionCacheBenchmark \
  -prof gc -rf json -rff target/reflection-cache-gc.json
~~~

`gc.alloc.rate.norm` is a key metric to check whether boxing or argument arrays create substantial allocation pressure. Never judge which API fits a high-load system from `ns/op` alone.

### Additional realistic scenarios to benchmark

The benchmark above reflects only a tiny `compute(long)` method on one class. For application decisions, add cases covering:

1. Methods with real logic (validation, data processing, I/O) to gauge overhead proportion.
2. Multiple receiver types, multiple methods, polymorphic call sites.
3. Parameters of type `Object`, primitives, arrays, varargs, or adapted types.
4. Realistic cache hit/miss distributions; cold start separated from steady state.
5. Concurrent threads accessing the cache with contention or simultaneous cache misses.
6. Multiple modules/class loaders, especially in plugin frameworks or modular apps.
7. Invocation errors/exceptions if failure paths occur frequently.
8. If tail latency matters, measure latency distributions with `Mode.SampleTime` or end-to-end load tools; `AverageTime` does not give request p99.

## 9. Caching the right thing, in the right place, for the right duration

There are at least three distinct cache layers:

| Cached artifact | Examples | Benefits | Risks |
| --- | --- | --- | --- |
| Reflection lookup | `Method`, `Constructor`, `Field` | Avoids repeating `getDeclaredMethod`/`getMethod` and metadata scans | Wrong keys, broken overloads; class loader leaks |
| Prepared MethodHandle | `MethodHandle` from `findVirtual` or `unreflect` | Avoids repeating lookup and handle creation/adaptation | Call-site `MethodType` mismatch; leaking access capabilities |
| Adapted dispatcher/invoker | `MethodHandle.asType`, `bindTo`, combinators | Avoids rebuilding combinator chains per request | Keys accidentally binding wrong receiver, state, permissions, or context |

### Cache keys must reflect method identity

Never cache solely by name `"compute"` if classes can have overloads. A key typically needs:

- `Class<?>` of the declaring or lookup class; the `Class` object already encodes class-loader identity.
- Method name and ordered runtime parameter type list.
- Return type if the tool identifies methods by JVM descriptor or distinguishes bridge methods.
- Operation kind: instance/static, constructor, field getter/setter.
- Access context and `MethodHandles.Lookup` when they affect handle creation.

Never use a concatenated string `className + "#" + methodName` as a unique key in multi-classloader environments. Two classes with the same name loaded by two different loaders are completely distinct types.

### Caching `Method` may differ from caching parsed metadata

Some frameworks scan annotations, resolve generics, build adapters, or validate schemas. Often the largest cost sits in **metadata parsing**, not `Method.invoke`. Caching parsed metadata (e.g. schema-to-accessor mappings) can beat caching raw `Method`s alone. Use profiling to find where time actually goes.

## 10. Caching with `ClassValue` example

When plugins or unloadable class loaders are used, a `static Map<Class<?>, Method>` in a long-lived class can hold strong references to `Class`, impeding class-loader reclamation.

If each class needs lookup of **one fixed signature**, `ClassValue` provides per-`Class` caching:

~~~java
import java.lang.reflect.Method;

public final class MethodCache {
    private MethodCache() {
    }

    private static final ClassValue<Method> COMPUTE = new ClassValue<>() {
        @Override
        protected Method computeValue(Class<?> type) {
            try {
                return type.getMethod("compute", long.class);
            } catch (NoSuchMethodException exception) {
                throw new IllegalArgumentException(
                        "Missing public compute(long) on " + type.getName(),
                        exception);
            }
        }
    };

    public static Method getComputeMethod(Class<?> type) {
        return COMPUTE.get(type);
    }
}
~~~

`ClassValue` associates values directly with each `Class`, fitting class-loader lifecycles better than a strong static map. This example handles only public `compute(long)`. It grants no special privileges for private methods, handles no other overloads, and does not verify return types automatically.

For dynamic sets of methods, store an accessor map inside `ClassValue` keyed appropriately by name/signature while guarding initialization races. Never cache a `Method` after calling `setAccessible(true)` and share it loosely with untrusted code: privileged metadata/handles can leak access capabilities.

### `ClassValue` does not solve every caching concern

Caches still need clear conventions for:

- Behavior when a method is missing (negative caching vs. throwing).
- Per-class map size when classes define many methods.
- Keys distinguishing constructors, methods, fields, and return types when needed.
- Concurrency behavior and duplicate initialization.
- Access permissions if module configurations vary at runtime.
- Memory retention via unrelated application references.

When class sets are fixed and application lifecycles are simple, `static final` caches can also be entirely appropriate. Match cache complexity to real load patterns and lifecycles.

## 11. When to choose Reflection?

`java.lang.reflect.Method` remains the right fit when:

- The application must inspect classes, methods, annotations, or parameters at runtime.
- Signatures are dynamic, overloads abound, and metadata inspection matters more than raw invoke speed.
- The call path is not ultra-hot or business logic dominates execution time.
- The codebase/framework already uses Reflection stably, maintainably, and diagnosably.
- Benchmarks show cached Reflection already meets latency/throughput goals.
- Switching to MethodHandle would force complex adapters, alter exception contracts, or complicate security.

Reflection's practical strength is convenience for metadata and dynamic calls: `Method.invoke(target, Object...)` accepts `Object` arguments and handles boxing/unboxing per the Reflection contract. In return, primitive return values are boxed into wrappers, and target exceptions are wrapped in `InvocationTargetException`.

Never switch to MethodHandle merely because the API sounds "closer to the JVM." When cached `Method` already satisfies workload requirements, keeping the simpler design with no rewrite is a sound engineering outcome.

## 12. When to choose `MethodHandle`?

`MethodHandle` is often worth testing when:

- A known set of methods, constructors, or fields is invoked very frequently.
- Call-site signatures are clear and stable.
- Looked-up/adapted handles can be cached outside hot loops.
- You need combinators like `bindTo`, `asType`, `filterArguments`, or others to build dispatchers.
- JMH and end-to-end benchmarks on your target JDK demonstrate benefits justifying the added complexity.

`MethodHandle` is not the same API as Reflection. `invokeExact` demands the call-site type match `MethodHandle.type()` **exactly**; mismatches throw `WrongMethodTypeException`. `invoke` allows limited adaptations, carrying its own conversion cost and semantics.

Target exceptions from `MethodHandle` generally propagate directly per `invoke` contract rather than being wrapped like `Method.invoke`. When changing invocation APIs, re-test framework exception mapping so client-visible exception types do not silently break.

### Access permissions reminder

`Lookup.findVirtual`, `findSpecial`, and `privateLookupIn` obey Java/JPMS access rules. `MethodHandle` checks access when creating the handle; Reflection enforces checks and `AccessibleObject` rules per its own contract.

Never assume `MethodHandle` bypasses `exports`/`opens` or strong encapsulation. For cross-module private lookup, the target package must be opened to the caller per module rules. A created handle acts as an invocation capability; never pass it to untrusted code if invoking it would exceed permissions that code should hold.

## 13. Do not turn benchmarks into semantic bugs

Both invocation paths must implement **identical behavior** before comparing performance:

| Difference | Risk of skewed comparison | Control |
| --- | --- | --- |
| `Method.invoke` returns `Object`; MH returns `long` | Boxing hits one side and not the other | If that reflects real APIs, keep it, measure allocations too, and state the context |
| `invokeExact` vs. `invoke` | One avoids conversions while the other adapts | Benchmark the exact mode the application uses |
| Cached MethodHandle vs. per-request Method lookup | Compares different caching strategies | Compare both cached-vs-cached and lookup-vs-lookup |
| Different target methods | Numbers are incomparable | Use identical class, method, and inputs |
| Metadata cached in `static final` vs. dynamic map | Different JIT optimization potential | Separate the cases and name them clearly |
| Public method vs. private reflection | Different access checks and JPMS constraints | Match production access configurations |
| Exceptions thrown vs. skipped | One benchmark measures error paths | Measure success paths and error paths separately |
| Single receiver vs. dozens of receivers | Different call-site polymorphism | Add polymorphic scenarios matching real workloads |

In the sample benchmark, direct calls have the advantage that the compiler knows the target at compile time. It serves as a reference baseline, not an option usable when methods are discovered solely at runtime.

## 14. Interpreting results and making conditional decisions

After running JMH, answer in order:

1. **Is it functionally right?** Both call paths must return identical outputs and preserve exception contracts.
2. **Where is the bottleneck?** Lookup, invoke, adapters, GC, cache contention, or target method logic?
3. **Is the evidence stable?** Do results repeat across forks with tight error intervals and consistent direction?
4. **Does the difference matter at the application level?** A few nanoseconds in a rarely called method rarely affect end-to-end metrics.
5. **Are maintenance costs justified?** Account for added code complexity, cache keys, class unloading, exception mapping, and security.
6. **Which JDK runs in production?** Re-measure on the exact vendor/version and VM flags; never apply one JDK's numbers blindly to another.

### Decision matrix

| Empirical observation | Justified choice |
| --- | --- |
| Per-call lookup is expensive; cached Method and cached MH both meet targets | Cache metadata first; keep Reflection if simpler and fast enough. |
| Cached MH is reliably faster with real benefit on hot workloads | Consider MH on stable-type hot paths; add correctness regression tests. |
| Cached Reflection matches or beats MH on your target JDK | Keep Reflection; avoid premature optimization based on bias. |
| Most time is spent inside target logic or I/O | Focus on business logic or I/O; swapping invoke APIs is unlikely to pay off. |
| Cache map causes contention or memory leaks | Fix lifecycle, keys, or memory design before swapping invoke APIs. |
| Performance shifts sharply across two JDKs | Pin deployment environment, refresh benchmark baselines, and investigate with JIT/profilers. |
| Difference is smaller than or within noise | Insufficient evidence to decide; re-measure or favor simpler code. |

Never publish "N times faster" without matched conditions, error bars, and reproducible methodology.

## 15. Observing optimizations with profilers and production scenarios

JMH isolates micro-costs, while profilers and production telemetry tell whether those costs matter in the real system.

Collect:

- CPU profiles and hotspots across `getMethod`, `Method.invoke`, lookups, and adapters.
- Allocation profiles: `Object[]`, primitive wrappers, metadata/cache objects.
- GC activity, tail latency, throughput, and stability under concurrency.
- Cache hit/miss rates and cache footprint per class loader.
- Distinct method signatures encountered and reuse ratios.
- JIT behavior across varying receiver types.

Plugin dispatch in production may encounter thousands of target types, whereas a sample benchmark tests one. Build realistic workloads, call distributions, and class counts before deciding. If optimizing throughput, benchmark with realistic thread counts; if optimizing request latency, add end-to-end benchmarks rather than relying solely on tiny-method `ns/op`.

## 16. Common mistakes when optimizing Reflection

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `System.nanoTime()` in a short loop | JIT/warmup distorts numbers | Use JMH with forks, warmup, and measurement |
| Discarding return values | JIT can eliminate the work | Return results or pass to JMH `Blackhole` |
| Comparing per-call Method lookup to cached MH | Unfair comparison | Benchmark both cached and uncached for each API |
| Caching only by method name | Breaks with overloads and class loaders | Key on declaring class, full signature, and context |
| Unbounded global class caches | Pins class loaders in memory | Use `ClassValue`, scoped lifecycles, and eviction policies |
| Calling MH with mismatched `MethodType` | `WrongMethodTypeException` | Verify `handle.type()` and call-site descriptor |
| Assuming JEP 416 guarantees MH is faster | Wrong decisions per JDK/workload | Benchmark on the target JDK |
| Comparing `Method.invoke` on different target code | Cannot isolate cause of differences | Use identical target method and inputs |
| Checking only `ns/op`, ignoring allocation | Misses GC pressure | Measure `-prof gc` and end-to-end impact |
| Ignoring JPMS when creating private handles | `IllegalAccessException` or lookup failure | Configure `exports`/`opens` properly |
| Ignoring error bars and fork counts | Concluding from noise | Repeat runs and check variance and stability |

## 17. Practice exercises

### Exercise 1: Run the baseline benchmark

Create a JMH project, copy `ReflectionCacheBenchmark`, and run it on your JDK. Record `java -version`, vendor, CPU, fork count, warmup, measurement, and `ns/op` for all seven paths. Do not predict the winner before running.

### Exercise 2: Where does caching help?

Compare `reflectionLookupEachCall` against `reflectionCachedStaticFinal`, then `handleLookupEachCall` against `handleCachedStaticFinal`. Explain which differences likely come from lookup versus JIT optimizations and boxing.

### Exercise 3: Fixed metadata vs. state-held metadata

Compare `reflectionCachedStaticFinal` against `reflectionCachedInState`, and do the same for MethodHandle. If scores differ, explain how metadata placement affects the JIT. If they match, record the observation rather than assuming the benchmark is broken.

### Exercise 4: Vary target complexity

Replace `Calculator.compute` with heavier computation without I/O. Re-run and compare how much call overhead contributes to total time. Then try a realistic business workload and explain why invocation overhead can become negligible.

### Exercise 5: Measure memory allocation

Run the benchmark with `-prof gc`. Record `gc.alloc.rate.norm` for every path. Try a method taking multiple primitive arguments and compare Reflection against exact MethodHandle. Distinguish allocations caused by the invocation from harness allocations.

### Exercise 6: Caching in a dynamic framework

Design a cache for a dispatcher serving multiple plugin `ClassLoader`s and overloaded methods. Specify keys, storage, hit/miss behavior, and lifecycle. Explain when `ClassValue` fits better than a static map.

### Exercise 7: Switch JDKs or VM flags

Keep workload and JMH settings fixed and measure across two target JDK versions if available. Never combine numbers from two different hosts and attribute the gap to the JDK. Document all run conditions.

### Exercise 8: Write an architectural decision record (ADR)

Draft a short ADR covering: context, `Method.invoke`/`MethodHandle` options, benchmark config, measurements and error bounds, migration risks, final decision, and re-benchmarking triggers on JDK upgrades. If data has not been collected yet, state **insufficient evidence** instead of declaring a winner.

## 18. Key Takeaways

- **JDK 18 (JEP 416) moved Core Reflection onto method handles.** Do not rely on the legacy Reflection implementation model to predict performance today.
- **Separate lookup cost from invocation cost.** Benchmark cached-vs-cached and lookup-vs-lookup before deciding.
- **JMH is the right tool for JVM microbenchmarks.** It manages warmup, measurement, forks, and result consumption; you still must design representative workloads.
- **`static final` and dynamic caches have different optimization properties.** Never treat a constant benchmark as representative of all dynamic frameworks.
- **Reflection and MethodHandle differ in semantics, not just speed.** Account for call-site typing, boxing, exceptions, and module access rules.
- **Caches have lifecycles.** Key properly on signature and class loader, and avoid retaining unneeded class loaders.
- **There is no default winner.** Base choices on reproducible evidence on your target JDK, maintainability, and real application impact.
- **Without running benchmarks, you have no performance evidence.** Measurement guides must never be presented as empirical results.

## Official references

- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Oracle — JDK 18 Release Notes, JEP 416](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html).
- [OpenJDK — JMH project and README benchmark guide](https://github.com/openjdk/jmh).
- [Java SE 27 — MethodHandle API, invokeExact/invoke/asType](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Java SE 27 — MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Java SE 27 — Method.invoke](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 27 — ClassValue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassValue.html).
