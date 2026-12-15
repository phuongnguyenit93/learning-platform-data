# Measuring the Cost of Defining, Linking, and Invoking Code After Warm-Up (Java 15+)

## Objectives

When generating a **hidden class** at runtime via **MethodHandles.Lookup.defineHiddenClass(...)**, an application pays several distinct costs: preparing bytecode, **defining and linking the class**, initializing it, looking up methods or creating handles, executing the first call, and finally **invoking warmed-up code (warm-up)**. This lesson explains how to **separate the phases properly, measure the right quantities, and interpret the numbers** without equating a cold first call with steady-state speed after JIT optimization.

By the end of this lesson, you should be able to:

- Draw clear boundaries between **define + link**, **initialize**, **find MethodHandle**, **first invocation**, and **steady-state invocation**.
- Explain why **linking cost cannot be isolated accurately merely by wrapping `defineHiddenClass` in `System.nanoTime`**.
- Write a Java 17+ program that creates hidden classes, separates measurement phases, warms up, and verifies results.
- Recognize the effects of **JIT, class loading, resolution, GC, memory allocation, code optimization, CPU, and sampling methodology**.
- Design more reliable benchmarks with **JMH** when comparing performance to make architectural decisions.

Hidden classes were introduced in **Java 15** (JEP 371), and the API remains actively used in current Java releases. The tools used here — **System.nanoTime()**, **MethodHandles.Lookup**, **MethodHandle.invokeExact()**, **Class.isHidden()**, **Lookup.ensureInitialized()**, and **JMH** — do not rely on legacy APIs.

## 1. Understanding the Lifecycle Before Measuring

Consider a framework holding the bytecode of a template class and wanting to define a hidden class and invoke a static method:

~~~java
MethodHandles.Lookup hiddenLookup =
        ownerLookup.defineHiddenClass(classBytes, false);
Class<?> generated = hiddenLookup.lookupClass();

hiddenLookup.ensureInitialized(generated);

MethodHandle handler = hiddenLookup.findStatic(
        generated, "compute",
        MethodType.methodType(long.class, long.class));

long answer = (long) handler.invokeExact(3L);
~~~

This is an **illustrative snippet inside a method**: `ownerLookup` must have privilege to define a hidden class, `classBytes` must be valid class-file bytes in the same package, and exceptions/errors must be handled. The full program is in Section 6.

The phases in this example are not equivalent:

| Phase | Representative activity | Costs that may be included |
| --- | --- | --- |
| Input preparation | Reading/generating **`byte[] classBytes`** | Reading files, parsing templates, generating bytecode, allocating `byte[]` |
| **Define + link** | **`defineHiddenClass(bytes, false)`** | Defining the new class, metadata, verification, preparation, and whatever linking the JVM performs |
| **Initialization** | **`ensureInitialized(generated)`** | Class initialization, executing **`<clinit>`**, and related consequences |
| **Lookup call target** | **`findStatic(...)`** | Access checks, member lookup, creating the `MethodHandle`, and some resolution work |
| **First invocation** | First **`invokeExact(...)`** | Cold path, deferred initialization or resolution if not done earlier, call-site linkage setup |
| **Post-warm-up invocation** | Repeated **`invokeExact(...)`** | Code has executed enough for the JVM to JIT-compile, inline, and optimize |

**Critical boundary:** according to the **`defineHiddenClass`** documentation, the newly created class is **linked** by the JVM before the method returns. Setting **`initialize=false`** only avoids requesting **immediate initialization**; it does not turn `defineHiddenClass` into a “store bytecode unlinked” operation.

### Linked Does Not Mean Every Reference Has Been Resolved

According to the *Java Virtual Machine Specification (JVMS)*, **linking** consists of **verification**, **preparation**, and **resolution**. However, the JVM is allowed to choose when to resolve many symbolic references, provided JVM rules are met; some resolution work can be **deferred until use**.

Therefore:

- The duration of **`defineHiddenClass(...)`** is the **cost of definition plus whatever linking occurs right then**.
- You cannot conclude that all method, class, or field resolutions are finished immediately after definition.
- If a first invocation is slower than subsequent invocations, **do not automatically attribute the entire difference to JIT**: it may involve resolution, call-site setup, compiler activity, and many other factors.
- Observing finer internal details requires **JFR, logging/profiling, or specialized JVM tools**, rather than arbitrarily subtracting two `nanoTime` readings.

## 2. Distinguishing Definition, Initialization, and Invocation

### 2.1. Define + Link Differs from Instantiation

**`defineHiddenClass(...)`** returns a **`Lookup` on the newly defined hidden class**. It **does not require constructing an object via a constructor**. If code creates an instance afterward, **`new`/constructor** cost is a separate phase and should be measured separately.

With **`ClassOption.NESTMATE`**, **`ClassOption.STRONG`**, differing class-file sizes, constant pools, and method counts, costs can vary. For a fair comparison, record the **exact configuration** and **exact bytecode**.

Every successful call to **`defineHiddenClass`** defines a **new runtime class**, even when reusing the same `byte[]`. Thus, a class-definition benchmark measures **new class creation throughput**, not looking up an existing cached class.

### 2.2. Initialization Is a Separate Phase When `initialize=false`

The calls:

~~~java
MethodHandles.Lookup hidden = owner.defineHiddenClass(bytes, false);
hidden.ensureInitialized(hidden.lookupClass());
~~~

allow measuring the **define + link phase** and the **initialization phase** across two separate intervals. **`ensureInitialized`** ensures the class is initialized upon normal return; if the class is already initialized, the operation does not run **`<clinit>`** again.

If changed to **`defineHiddenClass(bytes, true)`**, the measured duration of this method can include **class initialization as well**. Do not report the `true` case's time as “definition only” and then add another initialization cost as if the phases were independent.

**`<clinit>` cost can vary dramatically:** if initialization builds caches, reads configuration, or performs heavy work, that logic itself can dominate runtime. Measuring an empty template class therefore does not represent real generated classes in an application.

### 2.3. Finding a `MethodHandle` Is Not a Per-Call Cost

~~~java
MethodHandle mh = hidden.findStatic(
        hidden.lookupClass(),
        "compute",
        MethodType.methodType(long.class, long.class));
~~~

The cost of member lookup, access checking, and constructing the **`MethodHandle`** occurs when finding the handle. On hot paths, **create and reuse the handle**; do not call `findStatic` on every iteration and claim that overhead is `invokeExact` cost.

If using **reflection**, **interface dispatch**, **lambdas**, or **`MethodHandle`** in another configuration, measure them on **your application's actual call path**. These are distinct invocation strategies and do not necessarily perform identically.

### 2.4. First Call vs. Warmed-Up Calls

The first call traverses cold paths, potentially resolving references or initializing invocation machinery. Subsequent calls let the JVM **gather execution profiles** and **JIT-compile**. After sufficient warm-up, a call path may be inlined, so the `ns/call` figure reflects **optimized machine code**, not simply “how many cycles each call costs”.

Nor is there a universal rule that **10,000** or **200,000** invocations always constitute sufficient warm-up. The required count depends on the method, execution branches, JIT compiler, JVM version, runtime flags, and system load.

## 3. Clearly Defining What Needs to Be Measured

Before writing a benchmark, answer three questions:

1. **How many new classes does the application generate?** One per request, per expression, per tenant, or per startup? If generated frequently, **define + link**, initialization, metadata, and class GC can become dominant costs.
2. **How many times is each class invoked?** If a class runs only once, startup/first-call cost can dwarf useful work. If a class is called millions of times, **post-warm-up throughput and latency** matter more.
3. **Are you optimizing time or memory?** Generating many hidden classes can increase metadata/metaspace usage and GC cost, even when steady-state invocation is fast.

Metrics should be split into:

| Measurement group | Recommended metric | Misleading conclusion to avoid |
| --- | --- | --- |
| Class generation | **ns/class** or **classes/s**, across many new classes | Do not re-measure the same `Class` and call it class definition |
| Initialization | **ns/initialization** on fresh classes with `initialize=false` | Do not measure a second `ensureInitialized` on the same class |
| Handle lookup | **ns/lookup** given the class | Do not include `findStatic` in every invoke if your system caches handles |
| Cold invocation | **First-call duration** on a new class | Do not equate with steady state |
| Warm invocation | **ns/op**, **ops/s** | Do not extrapolate from a single call |
| System impact | **Metaspace/heap, allocation, GC, class unloading, p95/p99** | Do not look only at a low average latency |

**There is no universal `ns/op` number** for hidden classes or `MethodHandle`. Numbers depend on the JVM, CPU, generated code, call mechanism, and workload. Benchmarks must measure **the actual workload you are optimizing**.

## 4. Phased Measurement Sequence

A sensible practice sequence for exploratory measurement:

1. **Prepare bytes before starting the definition timer.** Read class files or generate bytecode in a separate phase; mixing them obscures where time is spent.
2. **Warm up the measurement paths:** exercise class definition, initialization, and invocation on trial classes without counting them in the main results. When comparing approaches, keep warm-up procedures equivalent.
3. **Define a new hidden class** via **`defineHiddenClass(bytes, false)`**; time the call. Label it **define + link**, not pure linking.
4. **Initialize the newly defined class** via **`ensureInitialized`**; measure separately if the real application performs this step.
5. **Look up the `MethodHandle`** using the lookup returned from `defineHiddenClass`; measure the lookup separately.
6. **Measure the first invocation** of this handle. The result is a single cold sample, prone to noise.
7. **Warm up that handle** with many calls over varying data, retaining an observable result so the compiler does not eliminate the computation.
8. **Time a batch of invocations** and divide total time by invocation count. If the operation is very short, use enough iterations so clock-reading overhead does not dominate.
9. **Repeat across multiple rounds and multiple JVM forks**, capturing sample distributions; test varied datasets, class sizes, and load conditions reflecting deployment.

In the instructional code in Section 6, these steps are performed to **illustrate the boundaries**, not to serve as a production-grade microbenchmark.

## 5. Why `nanoTime` Requires Caution

**`System.nanoTime()`** is suitable for measuring **relative elapsed intervals** within the same JVM. It **is not** a wall-clock timestamp for calendar time, and nanosecond differences **do not guarantee single-nanosecond precision**.

Common sources of noise:

- **JIT warm-up:** the JVM may interpret, compile at a lower tier, and later apply stronger optimizations; timings shift across measurement rounds.
- **Dead-code elimination and constant folding:** if results go unused, the compiler may simplify or eliminate the computation; use appropriate checksums/Blackholes.
- **Inlining:** after warm-up, a `MethodHandle` or target method may be inlined into the caller; at that point “standalone call overhead” may no longer be a meaningful concept.
- **GC and class unloading:** defining many new classes pressures metadata; GC pauses occurring mid-sample create outliers.
- **CPU scheduling, frequency scaling, background load:** when CPU clocks shift or threads are preempted, short measurements can skew sharply.
- **Allocation and I/O:** opening files, allocating `byte[]`, or printing to the console inside timed regions pollutes results with those operations.
- **JVM version/flag differences:** Java 17, 21, 25, and JVM updates optimize differently. Never compare numbers from two machines without documenting the environment.

If a method has multiple branches or input-dependent paths, use representative sample inputs. Warming up on one value and measuring on completely different values can cause the compiler to recompile or switch optimization paths.

## 6. Complete Java 17+ Example

The following program has a template class **`Template`** with static method **`compute(long)`**. It reads the compiled class file, defines a hidden class from the bytes, separates timings for **define+link**, **initialize**, **find MethodHandle**, and **first `invokeExact`**, then warms up that `MethodHandle` and measures **one million invocations**.

All class-file reads occur **before** the definition measurement interval. A **`volatile`** variable retains checksum results to discourage dead-code elimination. However, the compiler can still **inline and optimize** the hot loop; this illustrates timing a piece of work, **not measuring pure `invokeExact` overhead**.

Save the complete code below as **`HiddenClassTimingDemo.java`**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenClassTimingDemo {
    public static class Template {
        private static long factor = 7;

        public static long compute(long x) {
            return x * 31 + factor;
        }
    }

    private static volatile long resultSink;

    private static byte[] readBytes() throws IOException {
        try (InputStream in = HiddenClassTimingDemo.class
                .getResourceAsStream("HiddenClassTimingDemo$Template.class")) {
            if (in == null) {
                throw new IOException("Template.class not found");
            }
            return in.readAllBytes();
        }
    }

    private static MethodHandle findCompute(MethodHandles.Lookup lookup)
            throws ReflectiveOperationException {
        return lookup.findStatic(lookup.lookupClass(),
                "compute", MethodType.methodType(long.class, long.class));
    }

    private static long invokeMany(MethodHandle mh, int count) throws Throwable {
        long sum = 0;
        for (int i = 0; i < count; i++) {
            sum += (long) mh.invokeExact((long) i);
        }
        return sum;
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes = readBytes();
        MethodHandles.Lookup owner = MethodHandles.lookup();

        // Warm up define, initialize, and invocation paths without counting them.
        for (int i = 0; i < 100; i++) {
            MethodHandles.Lookup warm = owner.defineHiddenClass(bytes, false);
            warm.ensureInitialized(warm.lookupClass());
            MethodHandle warmHandle = findCompute(warm);
            resultSink ^= (long) warmHandle.invokeExact((long) i);
        }

        long start = System.nanoTime();
        MethodHandles.Lookup hidden = owner.defineHiddenClass(bytes, false);
        long defineAndLinkNs = System.nanoTime() - start;

        start = System.nanoTime();
        hidden.ensureInitialized(hidden.lookupClass());
        long initNs = System.nanoTime() - start;

        start = System.nanoTime();
        MethodHandle mh = findCompute(hidden);
        long findNs = System.nanoTime() - start;

        start = System.nanoTime();
        long first = (long) mh.invokeExact(3L);
        long firstCallNs = System.nanoTime() - start;

        resultSink ^= invokeMany(mh, 200_000); // Warm up this invocation path.
        start = System.nanoTime();
        long checksum = invokeMany(mh, 1_000_000);
        long steadyNs = System.nanoTime() - start;
        resultSink ^= checksum;

        System.out.println("isHidden: " + hidden.lookupClass().isHidden());
        System.out.println("First value: " + first);
        System.out.println("Checksum: " + checksum);
        System.out.println("All measured phases have nanosecond results >= 0: "
                + (defineAndLinkNs >= 0 && initNs >= 0 && findNs >= 0
                && firstCallNs >= 0 && steadyNs >= 0));
        System.out.printf("Define + link (ns): %d%n", defineAndLinkNs);
        System.out.printf("Initialize (ns): %d%n", initNs);
        System.out.printf("Find MethodHandle (ns): %d%n", findNs);
        System.out.printf("First call (ns): %d%n", firstCallNs);
        System.out.printf("After warm-up, %d calls (ns): %d%n",
                1_000_000, steadyNs);
        System.out.printf("Average measured ns/call: %.3f%n",
                steadyNs / 1_000_000.0);
    }
}
~~~

Compile and run with **JDK 17 or newer**, in the directory containing **`HiddenClassTimingDemo.java`**:

~~~bash
javac --release 17 -encoding UTF-8 HiddenClassTimingDemo.java
java HiddenClassTimingDemo
~~~

**An actual run on JDK 24** after compiling with `--release 17` produced stdout:

~~~text
isHidden: true
First value: 100
Checksum: 15499991500000
All measured phases have nanosecond results >= 0: true
Define + link (ns): 27300
Initialize (ns): 1700
Find MethodHandle (ns): 10300
First call (ns): 1000
After warm-up, 1000000 calls (ns): 1930600
Average measured ns/call: 1.931
~~~

**Mandatory note when reading the output:** The first four lines verify logic in this run; **the nanosecond timings and `ns/call` on the subsequent lines vary by machine, JVM, run, and environment**. Those numbers are **real illustrations from a single run**, never a benchmark standard for hidden classes or a guarantee that another run will produce the same values.

### Result Analysis

- **`isHidden: true`:** The API defined a hidden class rather than calling the ordinary `Template` class again.
- **`First value: 100`:** `compute(3)` returns **3 × 31 + 7 = 100**.
- **`Checksum: 15499991500000`:** sum of **`compute(i)`** for `i` from `0` to `999,999`; confirms the computation actually executed.
- **Define + link:** the timer wraps a single `defineHiddenClass` call on **pre-read bytes**, without requesting initialization.
- **Initialize:** duration around **`ensureInitialized`** of the newly created class. It does not measure reading bytes or linking work that already occurred.
- **Find MethodHandle:** measures looking up the static method of type **`(long)long`** on the hidden class.
- **First call:** measures the first `invokeExact` of the handle separately, while the call path is not yet warmed up for that handle.
- **After warm-up:** measures 1,000,000 `invokeExact` calls after 200,000 warm-up calls on **the same handle**. The measurement includes loop overhead, arithmetic inside `compute`, and any JIT optimizations.
- **Average measured `ns/call`:** simply **`steadyNs / iteration count`** in this demo. **Do not interpret it as “the fixed inherent overhead of `MethodHandle.invokeExact()`”** or a timing completely isolated from the target code.

**`HiddenClassTimingDemo$Template.class`** is emitted by `javac` from the named nested class. `getResourceAsStream` locates that resource in the same package as the host class; because both share a package, `defineHiddenClass` preconditions are satisfied. No preview features or external libraries are used.

## 7. Turning the Demo into a Reliable Benchmark

Exploratory code using `nanoTime` is a tool for **learning phase separation**. When comparing designs, use **OpenJDK JMH (Java Microbenchmark Harness)**, because JMH supports warm-up, measurement iterations, forks, statistical reporting, and mechanisms to mitigate common measurement pitfalls.

### Designing Two Separate Benchmark Groups

**Group A — New class creation cost:**

- Prepare **`byte[]`**, **`Lookup`**, and configuration in setup; do not read files from disk inside a measured invocation.
- Each benchmark invocation calls **`defineHiddenClass(bytes, false)`** to create a **new `Class`**.
- Consume the result so the benchmark is not dead-code eliminated, while managing generated class counts and resources within each run.
- Measure **throughput/latency** of new definitions under the exact `NESTMATE`/`STRONG`/initialization policy used by your application.
- Monitor **GC, class unloading, metaspace, and OOME**; generated classes are not free metadata.
- If the application generates bytecode at runtime, benchmark **byte generation** separately or label an end-to-end benchmark explicitly.

**Group B — Invocation cost on an already created class:**

- Define the class, initialize it, and look up the **`MethodHandle`** in setup, not on every operation.
- The benchmark only **invokes the method** on a stored handle, with varied inputs and results consumed via **JMH `Blackhole`** or return values.
- Test **direct calls**, **interface dispatch**, **`MethodHandle`**, or other realistic invocation modes if comparing architectural alternatives.
- Use **JMH warm-up iterations**, **measurement iterations**, and **multiple JVM forks**; never rely on a single run inside an IDE.
- Add a separate **cold** invocation benchmark if your real workload is “each generated class is invoked only once”.

**Never place `defineHiddenClass` inside the same `@Benchmark` as invocation** and then divide total average time to claim warm per-call cost. If the business workload truly generates and calls once, an end-to-end benchmark is also valuable, provided it is **named and interpreted as end-to-end**.

### Choosing a JMH Benchmark Mode

- **`AverageTime`**: average time per operation, suited to comparing single units of work.
- **`Throughput`**: operations per unit of time.
- **`SampleTime`**: latency distribution across samples, useful when tail latency matters.
- **`SingleShotTime`**: useful for investigating a large operation or a cold scenario, though setup and forks must be chosen carefully to avoid misinterpreting steady state.

For **class definition**, benchmarks must account for how many new classes are created and whether they remain referenced or can unload. For **hot code invocation**, JIT can optimize aggressively; use realistic workloads so results remain applicable.

JMH does not automatically substitute for good experimental design. Scope **`@State`** properly, put **`@Setup`** at the right level, keep inputs valid, and avoid feeding static inputs so constant that the compiler folds away work unexpectedly. Follow official OpenJDK JMH samples rather than writing a homegrown “nanosecond benchmark” around a tight loop.

## 8. Observing the JVM Beyond the Stopwatch

When large differences appear, do not jump straight to “optimizing” code; find out where time actually goes:

- **Java Flight Recorder (JFR)**: captures JVM execution, GC, and compilation/class-loading events where environment and recording configuration permit. Use JFR to cross-check anomalies rather than staring at total nanoseconds alone.
- **JVM unified logging**: observe class load/unload and JVM activity with appropriate flags, such as **`-Xlog:class+load=info,class+unload=info`** on HotSpot. Enabling logging adds overhead; logged runs and unlogged runs are different conditions.
- **GC/metaspace metrics**: generated class counts, heap, metaspace, GC counts, and class unloading. These metrics are mandatory whenever a system creates many hidden classes.
- **Profilers or JVM-level tools**: inspect JIT compilation, CPU hotspots, or allocations; you cannot extract a trustworthy “pure linking” number simply by subtracting `defineNs` from `firstCallNs`.

A program can exhibit very low **`ns/call`** yet still perform poorly overall if it generates too many classes, consumes excessive metadata memory, or triggers constant GC. Compare results only under **identical workload definitions**, identical runtime/versions, and identical correctness requirements.

## 9. Architectural Decision Principles

Suppose a framework has two options:

- **Option 1:** generate a new hidden class per expression and invoke it once.
- **Option 2:** cache generated classes/`MethodHandle`s by a business key, reusing them for identical expressions.

If each class runs only a few times, definition and initialization overhead can dominate; caching can cut startup cost. However, strong caches holding `Class`/`MethodHandle`/instances **can also extend hidden class lifetimes** and raise memory cost. Measure **hit rate, latency, p95/p99, cache size, class unloading, and total load** before deciding.

If each class runs very many times, steady-state invocation and JIT optimization effectiveness can outweigh initial definition cost. Nonetheless, optimization only counts when **generated code performs the exact same work** and produces correct results across all edge cases.

**There is no pre-existing guarantee** that hidden classes are always faster than regular classes, anonymous classes, lambdas, or reflection. Hidden classes are a **runtime class-definition mechanism**, not an automatic performance promise.

## 10. Common Mistakes

1. **Calling `defineHiddenClass(..., false)` “unlinked”.** False. The class is already linked; `false` only avoids requesting immediate initialization.
2. **Calling `defineHiddenClass` time the standalone linking cost.** False. That interval covers definition plus whatever linking occurred during the call.
3. **Timing `initialize=true` and then adding `<clinit>` cost on top** as if it had not run. This double-counts initialization.
4. **Measuring one `invokeExact` and calling it warmed-up `ns/op`.** False. The first call incurs cold costs and high noise.
5. **Leaving `readAllBytes()` or bytecode generation inside the timed `define` block without labeling it.** The measurement then includes data preparation.
6. **Calling `findStatic` inside every loop iteration and reporting it as `invokeExact` cost.** That measures repeated handle lookup and access checks.
7. **Reusing the same `Class` object to benchmark “defining many classes”.** No new class definition happens when reusing an existing `Class`.
8. **Assuming 200,000 warm-up iterations are always enough.** An example number is not a guaranteed JVM threshold; verify stability with your real workload.
9. **Failing to consume computation results.** JIT can simplify or eliminate dead work, making results unrepresentative.
10. **Seeing 1–2 ns/call and asserting that as fixed VM overhead.** Code may be inlined/optimized; the number includes loop/workload effects and measurement bias.
11. **Ignoring GC/metaspace when generating millions of classes.** Hidden classes have metadata costs, not just CPU costs.
12. **Comparing two measurements across different JVMs, CPUs, warm-ups, or workloads.** Conclusions drawn across mismatched setups are unreliable.
13. **Holding `STRONG` or unbounded caches without tracking lifecycle.** Hidden classes can unload independently by default, yet strong references and `STRONG` keep them alive longer.
14. **Swallowing linkage errors and continuing the benchmark as if nothing happened.** If bytes are invalid or access fails, the benchmark is no longer measuring the intended work.
15. **Printing to the console inside the timed loop.** I/O dominates runtime and distorts invocation latency.

## 11. Self-Check Questions

**Question 1.** When `defineHiddenClass(bytes, false)` returns, is the hidden class already linked?  
**Answer:** Already linked per the API contract. It has not been requested to initialize yet, and some further resolution may happen upon later use.

**Question 2.** To measure initialization cost separately after `defineHiddenClass(bytes, false)`, which API do you use?  
**Answer:** **`Lookup.ensureInitialized(Class<?>)`** on the newly created hidden class, using a `Lookup` with appropriate access rights.

**Question 3.** Does the duration of one million `invokeExact` calls after warm-up represent “pure `MethodHandle` overhead”?  
**Answer:** No. It includes the target code, loop overhead, and JIT optimization effects; the call may have been inlined.

**Question 4.** A framework generates 10,000 hidden classes, each invoked only once. What should it focus on measuring?  
**Answer:** **define+link, initialization, first-call, allocations, GC/metaspace, and end-to-end latency**; steady-state `ns/call` alone does not reflect the load.

**Question 5.** Which tool provided by OpenJDK helps design microbenchmarks with warm-up, forks, and statistics?  
**Answer:** **JMH (Java Microbenchmark Harness)**.

## 12. Key Takeaways

**Separate phases before optimizing.** `defineHiddenClass` is **define + link**; **`initialize=false`** lets you measure initialization separately. Looking up `MethodHandle`s, the first call, and post-warm-up calls must also be measured or reported distinctly. **`System.nanoTime` helps with basic observation**, yet is insufficient to prove micro-level performance conclusions. For engineering decisions, use **JMH**, measure across multiple iterations and forks, inspect **GC/metaspace** metrics, and document exact configurations and realistic workloads.

## Official References

- Oracle, **MethodHandles.Lookup.defineHiddenClass / ensureInitialized**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle, **JVMS §5.4 Linking, §5.5 Initialization**, Java SE 25: https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html
- OpenJDK, **JEP 371 – Hidden Classes**: https://openjdk.org/jeps/371
- OpenJDK, **Java Microbenchmark Harness (JMH)**: https://github.com/openjdk/jmh