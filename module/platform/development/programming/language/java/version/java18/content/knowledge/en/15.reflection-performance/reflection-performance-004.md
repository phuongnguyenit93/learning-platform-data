# Separating Metadata Lookup, Access Checks, Adapter Creation, and Target Execution in Performance Evaluation

## 1. Why separate these cost categories?

In the **Reflection and Performance** chapter of module `JAVA_VERSION_JAVA18`, the goal is not merely knowing whether `Method.invoke()` is fast or slow. When a library uses the Reflection API or `MethodHandle` to invoke a method, total observed time can include several distinct operations:

- **Metadata lookup**: resolving the `Class`, `Method`, `Field`, or `Constructor` matching the required name and signature.
- **Access verification**: checking whether the caller can perform the operation, or attempting to enable deep access within JPMS rules.
- **Adapter preparation**: creating and adapting a `MethodHandle`, binding a receiver, converting parameter/return types, or creating intermediate invocation objects needed by the framework.
- **Target execution**: performing the actual call, including dispatch, boxing/unboxing, argument conversions, and the target method's own logic.

Putting everything into a single timing loop hides where the cost actually comes from. In particular, a method called millions of times via a reused adapter behaves completely differently from a method called once after full lookup and setup.

Java 18 introduced **JEP 416 — Reimplement Core Reflection with Method Handles**: the internal implementation of core reflection APIs is built on method handles. This change does not mean every reflection call and every method handle call cost the same, nor does it guarantee one approach always wins across all JDK versions. The `Method` object, `MethodHandle`, call site, reference storage, JIT optimizations, and target work still determine real outcomes.

> Scope of knowledge: the `java.lang.reflect`, `java.lang.invoke`, module access APIs, and benchmarking workflow below remain applicable on modern JDKs. Do not use internal APIs, replaced legacy reflection mechanisms, or benchmark numbers from older JDKs as conclusions for current versions.

## 2. Lifecycle diagram of a dynamic invocation

```text
          Once during initialization                Per request execution
┌──────────────────────────────────────┐    ┌──────────────────────────────────┐
│ 1. Metadata lookup                   │    │ 4. Target execution              │
│    getMethod / getField              │    │    Method.invoke()               │
│    signature resolution              │    │    MethodHandle.invokeExact()    │
├──────────────────────────────────────┤    │    required checks/conversions   │
│ 2. Access check / setup              │    │    application logic runs        │
│    canAccess                         │    └──────────────────────────────────┘
│    trySetAccessible (if needed)      │                     ▲
├──────────────────────────────────────┤                     │ reused
│ 3. Adapter creation / setup          │                     │
│    unreflect / findVirtual           │                     │
│    asType / bindTo                   │─────────────────────┘
└──────────────────────────────────────┘
```

A well-optimized pipeline typically prepares metadata once while configuring mappings, then **reuses** the checked `Method` or `MethodHandle`. However, not every system follows that lifecycle: a framework scanning classes at startup needs to measure **initialization time**, whereas a data-mapping pipeline processing millions of records needs to measure **repeated-execution throughput and latency**.

The four blocks in the diagram represent **work categories for designing measurements**, not four rigid internal operations that every JDK always executes in that exact order. For instance, `Method.invoke()` can perform access checks inside the invocation path itself; you cannot measure `canAccess()` externally and claim you isolated internal check time by subtraction.

## 3. Identifying each stage

| Stage | Example APIs | When it typically occurs | What to distinguish |
|---|---|---|---|
| Metadata lookup | `Class.getMethod()`, `getDeclaredMethod()`, `getDeclaredFields()` | Mapping initialization, or every call in an uncached design | Lookup by name/signature differs from bulk listing and filtering |
| Access check/config | `canAccess(receiver)`, `trySetAccessible()` | Initialization or at call site, depending on usage | Checking permission and **mutating access-override state** are two different actions |
| Adapter creation | `Lookup.unreflect()`, `findVirtual()`, `MethodHandle.asType()`, `bindTo()` | Initialization, or repeatedly if the adapter is not retained | Fresh creation, type adaptation, and receiver binding have distinct costs |
| Target call | `Method.invoke()`, `MethodHandle.invokeExact()`, normal Java code | Each operation | Timing includes call overhead **and** target execution |
| Data conversion | Boxing/unboxing, casts, spreading/collecting arguments | Potentially per call | Often mistakenly lumped into "reflection overhead" |

A cached `Method` may still enforce access rules when invoked. `setAccessible(true)` and `trySetAccessible()` are not universal speed tricks: they change accessibility state within limits imposed by the Java language and module system. Enabling deep access without permission can be rejected; choosing public APIs or appropriate module `opens` must be driven by design needs, not benchmark numbers alone.

### 3.1. Metadata lookup

An example of **lookup by exact signature**:

```java
Method method = Report.class.getMethod("score", long.class);
```

This differs from **scanning and filtering**:

```java
for (Method candidate : Report.class.getDeclaredMethods()) {
    if (candidate.getName().equals("score")) {
        // Still need to match parameter types and other criteria.
    }
}
```

Both achieve the same final selection with different processing work. When benchmarking, explicitly state whether you look up by name/signature, iterate over all metadata, read annotations, normalize names, or build mapping tables.

Do not assume `Class.getMethod(...)` always hits a "free" cache: internal caching behavior is not a constant-cost contract across JDK releases.

### 3.2. Access checks

```java
Method method = Report.class.getMethod("score", long.class);
boolean accessibleNow = method.canAccess(new Report());
```

`canAccess(...)` only answers **whether the current caller can access the member in its current state**. It does not invoke the target method and does not provide an exact proxy for every check inside `invoke(...)`.

```java
Method privateMethod = Report.class.getDeclaredMethod("internalScore");
boolean enabled = privateMethod.trySetAccessible();
if (!enabled) {
    // Use public API or valid module configuration.
}
```

With `trySetAccessible()`, the first call can behave differently from repeated calls after the flag is already enabled. A benchmark calling it repeatedly on the same `Method` may mainly measure **reading an already-enabled state**, not initial setup. Separate one-time lifecycle setup from repeated lookup/hot-path measurements.

### 3.3. Adapter creation

`MethodHandle` represents an invocation with an explicit method type. You can look up a handle via `MethodHandles.Lookup.findVirtual(...)`, or adapt an existing `Method` via `Lookup.unreflect(...)` within valid access permissions:

```java
Method method = Report.class.getMethod("score", long.class);

MethodHandle exact = MethodHandles.lookup().unreflect(method);
// MethodHandle type: (Report, long)long

MethodType genericType = MethodType.methodType(
        Object.class, Object.class, Object.class);

MethodHandle adapter = exact.asType(genericType);
// Adapter type: (Object, Object)Object
```

In `adapter`, each call may cast the receiver from `Object` to `Report`, unbox `Long` to `long`, and box the `long` return value into `Long`. These are distinct costs from metadata lookup. `asType(...)` may create or reuse adapters depending on the implementation; do not assume every call allocates a new object.

An adapter whose parameter types differ from the target signature can also alter JIT optimization paths. When comparing an `(Object,Object)Object` adapter against a direct `(Report,long)long` call, explicitly note boxing and casting differences rather than attributing the entire gap to "reflection."

### 3.4. Target execution

```java
long value = 42L;

// Normal Java call.
long a = report.score(value);

// Cached Method reflection.
long b = (Long) method.invoke(report, value);

// Exactly typed MethodHandle.
long c = (long) exact.invokeExact(report, value);

// Object -> Object adapter.
Object d = adapter.invokeExact(
        (Object) report, (Object) Long.valueOf(value));
```

`report`, `method`, `exact`, and `adapter` are initialized as in the snippet above. `Method.invoke(...)` accepts varargs `Object...`, which can involve boxing and argument arrays in certain cases; JIT optimizations can change actual runtime cost. `invokeExact(...)` requires the call-site types to match `MethodType` exactly; the expression's return type and explicit casts matter.

One invocation form in a benchmark can run faster or slower than another depending on the target, optimization tier, data types, and whether inlining occurs.

## 4. Self-contained example showing measurement boundaries

The code below illustrates **separating responsibilities** between initialization and invocation. It is not a statistical benchmark; the goal is to make visible which operations should be moved off the hot path.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;

public final class CachedInvocation {
    public static final class Report {
        public long score(long input) {
            return input * 31 + 7;
        }
    }

    private final Method reflected;
    private final MethodHandle exact;
    private final MethodHandle generic;

    public CachedInvocation() throws ReflectiveOperationException {
        // Stage 1: metadata lookup.
        reflected = Report.class.getMethod("score", long.class);

        // Stage 2: access condition at preparation time.
        if (!reflected.canAccess(new Report())) {
            throw new IllegalAccessException("score is not accessible");
        }

        // Stage 3: create and cache invocation forms.
        exact = MethodHandles.lookup().unreflect(reflected);
        generic = exact.asType(MethodType.methodType(
                Object.class, Object.class, Object.class));
    }

    // Stage 4: no repeated lookup or adapter creation.
    public long invokeByMethod(Report target, long input)
            throws ReflectiveOperationException {
        return (Long) reflected.invoke(target, input);
    }

    public long invokeByExactHandle(Report target, long input)
            throws Throwable {
        return (long) exact.invokeExact(target, input);
    }

    public Object invokeByGenericAdapter(Report target, long input)
            throws Throwable {
        return (Object) generic.invokeExact(
                (Object) target, (Object) Long.valueOf(input));
    }

    public static void main(String[] args) throws Throwable {
        CachedInvocation caller = new CachedInvocation();
        Report report = new Report();

        System.out.println(caller.invokeByMethod(report, 5L));
        System.out.println(caller.invokeByExactHandle(report, 5L));
        System.out.println(caller.invokeByGenericAdapter(report, 5L));
    }
}
```

Expected output:

```text
162
162
162
```

Here `canAccess(new Report())` succeeds because `score` is a public instance method on a public class in a compatible access environment. For non-public members or packages in named modules, preparation can fail due to access rules; do not assume `trySetAccessible()` always succeeds.

The example also shows that **reuse does not imply identical invocation overhead**. Although both `Method` and `MethodHandle` are cached, the argument shape of `Method.invoke(...)` differs from the exact signature of `invokeExact(...)`. Measure the invocation path matching how your product actually uses it.

## 5. Designing a phase-separated JMH benchmark

Serious measurements typically use **JMH (Java Microbenchmark Harness)** to handle warmup, forks, benchmark state, and result consumption. JMH is a standalone benchmarking library, **not a built-in JDK API**; your project must declare compatible `jmh-core` and `jmh-generator-annprocess` annotation-processor dependencies.

The benchmark example below uses modern Java APIs and assumes JMH dependencies are configured in a separate project. It is a *measurement design to run and tune for your real environment*, not pre-measured numbers.

```java
package demo;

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
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ReflectionPhasesBenchmark {

    public static final class Report {
        public long score(long x) {
            return x * 31L + 7L;
        }
    }

    @Param({"7", "1009"})
    public long input;

    private Report report;
    private Method cachedMethod;
    private MethodHandle cachedExact;
    private MethodHandle cachedGeneric;

    @Setup(Level.Trial)
    public void setup() throws ReflectiveOperationException {
        report = new Report();
        cachedMethod = Report.class.getMethod("score", long.class);
        cachedExact = MethodHandles.lookup().unreflect(cachedMethod);
        cachedGeneric = cachedExact.asType(MethodType.methodType(
                Object.class, Object.class, Object.class));
    }

    // 1. Metadata lookup: does not execute target.
    @Benchmark
    public Method lookupMetadata() throws NoSuchMethodException {
        return Report.class.getMethod("score", long.class);
    }

    // 2. Explicit access check, does not execute target.
    @Benchmark
    public boolean checkAccess() {
        return cachedMethod.canAccess(report);
    }

    // 3a. Prepare handle from an already-located Method.
    @Benchmark
    public MethodHandle unreflectCachedMethod()
            throws IllegalAccessException {
        return MethodHandles.lookup().unreflect(cachedMethod);
    }

    // 3b. Attempt to create / reuse an adapter for a generic type.
    @Benchmark
    public MethodHandle adaptCachedHandle() {
        MethodType type = MethodType.methodType(
                Object.class, Object.class, Object.class);
        return cachedExact.asType(type);
    }

    // 4a. Baseline with a normal Java call.
    @Benchmark
    public long directCall() {
        return report.score(input);
    }

    // 4b. Hot path using cached Method.
    @Benchmark
    public long cachedReflectionCall()
            throws ReflectiveOperationException {
        return (Long) cachedMethod.invoke(report, input);
    }

    // 4c. Hot path using exactly typed MethodHandle.
    @Benchmark
    public long cachedExactHandleCall() throws Throwable {
        return (long) cachedExact.invokeExact(report, input);
    }

    // 4d. Hot path using Object-based adapter.
    @Benchmark
    public Object cachedGenericHandleCall() throws Throwable {
        return (Object) cachedGeneric.invokeExact(
                (Object) report, (Object) Long.valueOf(input));
    }

    // Intentionally combines lookup + invocation to show the effect of
    // resolving metadata on every request.
    @Benchmark
    public long lookupAndCall() throws ReflectiveOperationException {
        Method method = Report.class.getMethod("score", long.class);
        return (Long) method.invoke(report, input);
    }
}
```

### Interpreting the benchmark methods

| Method | What is primarily measured | What not to conclude |
|---|---|---|
| `lookupMetadata` | Metadata lookup by name and signature | Not the full cost of framework annotation scanning at startup |
| `checkAccess` | `canAccess` call on a cached public member | Does not measure exact internal check time inside every `invoke` |
| `unreflectCachedMethod` | Converting an existing `Method` into a valid handle | Excludes initial metadata lookup |
| `adaptCachedHandle` | Calling `asType` for a specific target type | May not represent first-time adapter creation; runtime may cache results |
| `directCall` | Baseline normal invocation and target | JIT may inline the target |
| `cachedReflectionCall` | `Method.invoke` on cached metadata, including necessary boxing/checks | Not a target-independent "pure reflection overhead" |
| `cachedExactHandleCall` | `invokeExact` on a cached handle | Not guaranteed faster than reflection on every JDK |
| `cachedGenericHandleCall` | Adapter with `Object` conversions and boxing | Not type-comparable to `directCall` |
| `lookupAndCall` | Lookup + call design per operation | Not the hot-path cost of an application that caches `Method` |

**A single measurement does not necessarily represent a "pure cost."** For example, `cachedReflectionCall` includes the target method, argument passing, type handling, and invocation mechanism cost. Subtracting `directCall` yields only **an observation under the benchmark conditions**; it is not a universal "reflection overhead" constant applicable everywhere. Two call paths can be optimized differently by the JIT, including inlining, escape analysis, and allocation elimination.

`@State(Scope.Thread)` gives each benchmark thread its own state, preventing the benchmark from accidentally measuring cross-thread contention. If production uses a shared cache or concurrent processing, add `Scope.Benchmark` cases and appropriate multi-threaded benchmarks. Do not extrapolate multi-threaded scalability from single-threaded benchmarks.

### Access checks and adapters at startup: measure cold time separately

`checkAccess` in JMH only measures `canAccess` on an existing `Method`; `adaptCachedHandle` may hit adapters already created during warmup or internal caches. To measure **cold setup**, design a separate experiment:

1. Start a fresh JVM and record the time to prepare metadata, access checks, and adapters on **first creation**.
2. Measure across multiple independent JVM forks, keeping JDK, module path, classpath, and configuration consistent.
3. Do not mix class loading, initialization, or I/O under the label "metadata lookup only" unless measured separately.
4. Report total time to configure a realistic set of adapters, number of members processed, dispersion across runs, and JVM configuration.
5. For `trySetAccessible()`, distinguish the first attempt, cases returning `false`, and repeated calls after success; do not collapse them into one uniform "access check" number.

If using JMH for one-shot setup, configure an appropriate mode (such as `Mode.SingleShotTime` and fresh JVM forks) and record class loading/initialization boundaries. In many projects, measuring **full component initialization time** via application milestones/JFR alongside profiling sub-steps is more useful than trying to isolate a single adapter object to the nanosecond.

## 6. Interpreting setup cost versus repeated invocation cost

Suppose invocation paths A and B have:

- `S_A`, `S_B`: total time to prepare metadata, access, and adapters, **incurred once at initialization**.
- `C_A`, `C_B`: average cost per call (including target logic) once steady state is reached.
- `N`: number of calls using the same configuration.

A simple estimation model:

```text
T_A(N) ≈ S_A + N × C_A
T_B(N) ≈ S_B + N × C_B
```

If B has higher setup cost (`S_B > S_A`) but lower per-call cost (`C_B < C_A`), the number of calls needed to recover the extra setup cost under this linear model is:

```text
N > (S_B - S_A) / (C_A - C_B)
```

This is a **decision model**, not an exact CPU-time formula for every application. JIT warmup, GC, object allocations, per-request variance, and contention make real behavior non-linear. When selecting a solution, report startup time, throughput, latency (especially p95/p99), and allocation; an optimization improving throughput can slow startup.

### Hypothetical calculation example

Assume **illustrative numbers**, not measurements from a JDK:

| Approach | One-time setup | Steady-state per call |
|---|---:|---:|
| A: cached reflection | 5 µs | 100 ns |
| B: cached typed adapter | 25 µs | 60 ns |

Here the extra setup cost is 20 µs and per-call savings are 40 ns. Under the simple model, the break-even point is around **500 calls** (`20,000 / 40`). If an adapter is used only a few times, investing in adapter creation may not pay off; if called millions of times, hot-path performance becomes the priority. These hypothetical numbers must not be cited as real speeds for Reflection or MethodHandle.

## 7. Benchmark traps that distort conclusions

### 7.1. Measuring lookup and call together under the label "reflection invoke"

```java
// Mixes metadata lookup and execution:
Method m = Report.class.getMethod("score", long.class);
return (Long) m.invoke(report, input);
```

If production only resolves `Method` at startup, this benchmark measures too much work for the real call path. Conversely, if production resolves per request, a benchmark calling only `cachedMethod.invoke(...)` understates total cost.

**How to fix:** keep at least two separate cases: **lookup + call** and **cached call**; then measure lookup independently. Keep target logic, arguments, and access configuration identical.

### 7.2. Wrapping a single call with `System.nanoTime()` and drawing conclusions

Clock resolution, CPU scheduling noise, JIT warmup, and concurrent optimizations can exceed the difference between two invocation paths. A single reading such as "x ns" is insufficient to choose an architecture.

**How to fix:** use a harness with warmup/forks and report variance. For critical paths, also measure end-to-end scenarios and inspect real profiles.

### 7.3. Target too small or optimized away

A target returning a constant can be inlined, constant-folded, or eliminated by the JIT if the result is unobserved. Similarly, benchmarking `getMethod()` without consuming its return value can trigger unexpected compiler optimizations.

**How to fix:** feed controlled varying inputs into the target, return results from `@Benchmark` or pass them to `Blackhole`, and keep workloads representative of real work. Small targets can still be useful for studying specific forms of overhead—provided their scope is stated accurately.

### 7.4. Comparing invocation paths with different data types

`Method.invoke(...)` accepts `Object...` and returns `Object`; `MethodHandle.invokeExact(...)` can use exact primitive types; a generic `asType` adapter adds casts and boxing. Concluding "A is faster than B" may really mean "A boxes less than B."

**How to fix:** measure at least two groups:

- **Same types and same caching** to study the invocation mechanism.
- **Exact adapter types used by the application** to measure the architecture's real overhead.

Always report `MethodType`, argument passing style, and whether `Object[]` is involved.

### 7.5. Relying on a single JDK or a single handle-storage pattern

JEP 416 relates to Core Reflection's internal implementation and how the JIT observes reflection objects. The same program can behave differently when `Method`/`MethodHandle` references are held in a stable field, in a mutable collection, or looked up repeatedly. Internal optimizations also evolve across JDK versions.

**How to fix:** verify on the **actual target JDK**, execution mode, and configuration; do not extrapolate a permanent performance ranking from a JDK 18 benchmark to every newer JDK.

### 7.6. Ignoring access permissions and modules

A classpath benchmark with `public` members does not represent a framework running on the module path that needs `privateLookupIn(...)` or `trySetAccessible()` in an opened package. Succeeding at metadata lookup does not mean invocation is permitted.

**How to fix:** replicate the real `exports`/`opens` configuration, caller permissions, and member visibility. Never weaken access controls in production just to chase a benchmark number.

### 7.7. Reporting only a single average

Average operation time hides latency tails caused by class loading, lazy initialization, first-time adapter creation, GC, or contention. If a pipeline builds mappings at startup, a few hundred milliseconds of delay can directly affect service readiness even when the hot path is fast.

**How to fix:** separate microbenchmarks from application-level startup, allocation, concurrent load, and p95/p99 latency metrics.

## 8. A consistent measurement workflow on modern JDKs

A practical workflow:

1. **Choose a representative workload.** Specify member kind (method/constructor/field), public vs. private, member count, argument types, and call frequency.
2. **Map out the lifecycle.** Identify where `getDeclaredMethod`, `canAccess`/`trySetAccessible`, `unreflect`/`asType`, and `invoke` happen; note what is cached.
3. **Verify correctness.** All variants must return identical results and preserve exception contracts; never benchmark an adapter with wrong signatures or altered semantics.
4. **Measure setup separately.** Report metadata lookup, access verification, and adapter creation per JVM/initialization pass; check class loading.
5. **Measure the hot path separately.** Use JMH with warmup, independent JVM forks, non-constant inputs, and consumed outputs.
6. **Compare equivalent shapes.** Keep target, data, receiver objects, and caching equivalent; document any remaining boxing/conversions.
7. **Measure at the application level.** Check allocation, throughput, latency, and startup using tools such as JDK Flight Recorder when needed; local optimization does not guarantee overall improvement.
8. **Record run conditions.** JDK vendor/version, JVM flags, OS, CPU, thread count, heap, classpath/module path, JMH mode/forks, iteration counts, error/dispersion, and data sources.
9. **Decide in context.** If metadata is resolved once, caching is usually a clear design choice; switch the invocation path to `MethodHandle` or another adapter only when measurements prove worthwhile benefit.
10. **Re-verify after JDK upgrades.** JIT/Reflection optimizations can shift; guard API contracts with tests and performance with reproducible benchmarks rather than static assumptions.

### Result report template

| Experiment | What it measures | Appropriate unit | Conditions to record |
|---|---|---|---|
| Discovery only | `getMethod`/metadata scanning time | µs per mapping or ns per lookup | Member count, lookup kind, warm/cold |
| Access setup only | Permission check/configuration time | µs per mapping | Public/private, module `opens`, flag already enabled or not |
| Adapter setup only | `unreflect`/`asType`/`bindTo` time | µs per adapter | Handle type, reused/cached or not |
| Cached invocation | Repeated call time | ns/op, ops/s | Target, inputs, argument types, JDK/JIT |
| Full initialization | Time to prepare all mappings | ms per component | Class loading, mapping count, dependencies |
| Service load | Latency/throughput/allocation | p95/p99, req/s, B/op | Thread count, workload, GC, host hardware |

Do not fill "typical values" into the table without results from a defined measurement environment. Only actual measurements justify concluding which invocation path fits best.

## 9. Self-check questions

1. Why does combining `getMethod(...).invoke(...)` in one measurement fail to reflect the execution cost of a cached `Method`?
2. Do `canAccess(...)` and `trySetAccessible()` measure the same operation? Why can benchmarking `trySetAccessible` repeatedly on the same `Method` be misleading?
3. When a `MethodHandle` of type `(Report,long)long` is adapted via `asType` to `(Object,Object)Object`, what conversions can be added to the call path?
4. Why cannot `cachedReflectionCall - directCall` be treated as a universal reflection overhead constant across all workloads?
5. If adapter creation cost increases while per-call cost decreases, how does invocation frequency affect total time?
6. After upgrading the JDK, why should benchmarks be re-run rather than assuming the same performance ranking observed on JDK 18?

**Key takeaway:** To evaluate Reflection and MethodHandle accurately, first identify whether you are measuring **metadata lookup**, **access check/setup**, **adapter preparation**, or **target invocation**. Cache and measure setup separately where appropriate, measure the hot path under controlled conditions, and validate against real application startup and runtime behavior on your target JDK.
