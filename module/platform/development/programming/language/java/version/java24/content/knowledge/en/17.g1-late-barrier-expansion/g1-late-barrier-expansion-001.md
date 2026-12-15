# JEP 475: Late Barrier Expansion for G1

> **Chapter: Optimizing G1 Barriers — Java 24.** **JEP 475 — Late Barrier Expansion for G1** was **officially released in JDK 24** (March 2025). This JEP changes how the **HotSpot C2 JIT compiler** implements G1's **garbage-collection barriers**: instead of expanding barriers into many intermediate representation (*IR*) nodes immediately when parsing bytecode, C2 retains the necessary information and emits the concrete barrier code **only at the machine-code emission stage**. The primary goals are to **reduce C2 compilation effort** and simplify HotSpot maintenance while preserving correctness and machine-code quality. This is a **VM implementation** enhancement, **not a preview or incubator feature**, and it does not require applications to change Java source code or enable `--enable-preview`. The underlying principles remain useful when developing on newer JDKs, though for production environments as of **November 29, 2026**, you should choose a maintained JDK release, such as **JDK 25 LTS**, instead of the non-LTS JDK 24 whose regular update cycle has ended.

## 1. The Big Picture: G1, Mutators, and Garbage-Collection Barriers

**G1 (Garbage-First)** is a region-based, generational garbage collector in HotSpot. It divides the Java heap into many regions and selects regions to collect in order to balance throughput, memory usage, and application pause times.

As the application runs and mutates references between objects, the collector needs to track certain relationships:

- References from **regions outside the collection set** to objects in **regions being collected**.
- During **concurrent marking**, the application may update a field and overwrite an old reference that the GC still needs to examine.
- Structures such as **remembered sets** and marking-state tracking mechanisms allow the GC to locate relevant references without scanning the entire heap after every write.

The term **mutator** refers to application threads that allocate, read, and write Java heap state.

A **GC barrier** is additional logic executed by the JVM around certain memory accesses to maintain collector invariants. Do not confuse a GC barrier with:

- A hardware synchronization instruction (*memory fence*) used for the Java Memory Model.
- The intrinsic monitor of `synchronized`.
- The `VarHandle` API, `volatile`, or a barrier that developers must invoke manually.

A completely ordinary Java example:

```java
final class Holder {
    Object reference;
}

static void replace(Holder holder, Object replacement) {
    holder.reference = replacement;
}
```

Writing an **object reference** into `holder.reference` may require G1 barrier steps. The JVM and JIT are responsible for inserting the necessary code; **application developers do not add barrier calls** to their programs.

## 2. Two Key G1 Write Barriers

JEP 475 focuses on how **C2 generates code for G1 write barriers**. Barriers execute only the necessary work when their corresponding conditions are met; this does not mean every reference write must run a full slow-path handler.

| Concept | Logical timing | Purpose |
| --- | --- | --- |
| **Pre-write barrier** | Before the old reference value is overwritten | Supports **SATB** (*Snapshot-At-The-Beginning*) concurrent marking; records the old reference under the required conditions |
| **Reference store** | The assignment `x.f = y` itself | Writes the new reference to the heap |
| **Post-write barrier** | After the reference write | Supports **card marking / remembered sets** and tracks cross-region reference relationships |
| **Slow path** | Only when fast checks indicate extra work is needed | For example, enqueuing into buffers, processing cards, or calling a runtime helper |

Conceptual diagram of an assignment:

```text
    oldRef = x.f
         |
    [pre-write barrier]   -- if marking is active and conditions apply
         |
        x.f = y
         |
    [post-write barrier]  -- if the write type / target region needs tracking
         |
    Program continues
```

**Correctness that must be preserved:** pre-barriers and post-barriers have **relative ordering** constraints with respect to the reference write, other memory operations, and **safepoints**. Deferring **when barriers are compiled into machine code** does not allow reordering these events at runtime.

### Pre-write Barrier and SATB

When G1 is performing concurrent marking, the **old** reference value before it is overwritten may be important for preserving the logical snapshot from the start of the marking cycle (*snapshot at the beginning*). The pre-barrier code records that value if needed.

```java
// Previously, holder.reference may have pointed to another object.
holder.reference = next;
```

Do not oversimplify this as meaning the pre-barrier always runs or always enqueues every `oldRef`. Behavior is conditioned on marking state, nullness, and other implementation checks.

### Post-write Barrier and Remembered Sets

When a reference store creates a relationship between relevant regions, G1 may need to mark the **card** containing the write so that remembered-set processing can find references from outside the collection set.

```java
longLivedHolder.reference = newlyAllocatedObject;
```

This is an intuitive pattern because a long-lived holder can point to a newly allocated object. However, **Java source code does not prove which generation or region an object resides in**, nor does it guarantee that every store causes a card update. You should measure on actual HotSpot runs rather than guessing from variable names alone.

### Not Every Write Needs the Same Barrier

| Java example | Does it necessarily generate the same G1 barrier? | Reason |
| --- | --- | --- |
| `holder.reference = obj;` | **May** require write barriers | Writes an object reference |
| `array[i] = obj;` for `Object[]` | **May** require write barriers | Writes a reference into an array |
| `holder.reference = null;` | Some steps can be simplified, though not all barriers are guaranteed to vanish | The old value may still matter for SATB |
| `counter += 1;` for `int` | Not a reference write barrier under this model | Primitive write; does not create an object reference relationship |
| `new Holder().reference = obj;` | C2 may elide barriers under **provably safe conditions** | Writing to a newly allocated, non-escaping object with no intervening relevant safepoint may not need full barriers |

**Important:** optimization decisions take place inside the JIT and depend on CPU architecture, class layout, escape analysis, safepoints, and heap state. Do not rely on Java syntax alone to claim that a barrier is always emitted or always elided.

## 3. What Is “Barrier Expansion”?

**Barrier expansion** is the process of turning a memory access that carries **GC obligations** into the sequence of checks, conditional branches, instructions, and helper calls required at the machine-code level.

C2 is HotSpot's optimizing compiler, typically used when a method becomes sufficiently “hot” under the JVM's tiered compilation policy. During compilation, C2 builds and optimizes an **IR**—an intermediate representation of the program as nodes and dependency edges.

Consider **three distinct layers**:

1. **Java source / bytecode**: `holder.reference = replacement`.
2. **C2 IR**: a model of memory accesses and auxiliary data needed by the GC.
3. **Machine instructions**: the actual store instruction, fast-path checks, and CPU-specific barrier code.

The design question of JEP 475 is: **at what point should GC obligations be turned into many IR nodes?**

## 4. The Old Approach: Early Barrier Expansion

In C2's **early expansion** mechanism prior to JDK 24, when bytecode was parsed into IR, code for G1 barriers was **expanded early** into a large number of IR operations:

```mermaid
flowchart TD
    A["Bytecode: reference write"] --> B["C2 parses bytecode"]
    B --> C["Early G1 barrier expansion into many IR nodes"]
    C --> D["IR optimizations, scheduling, register allocation"]
    D --> E["Emit machine code containing store and barrier"]
```

Theoretical advantages:

- C2 can see the entire barrier as ordinary IR operations.
- General C2 analyses and optimizations can attempt to simplify the barrier.
- An IR-level barrier implementation is mostly platform-independent across much of the pipeline.

**In return**, each barrier can **inflate the IR graph** with many branches, conditions, and memory dependencies. JEP 475 and HotSpot team studies note that a single G1 barrier can produce **over 100 IR operations** and translate to roughly **50 x64 instructions** in the studied case. That is an **illustration of complexity**, not a constant for every barrier or every CPU.

Consequences of IR bloat:

- C2 must analyze, optimize, and allocate data structures for far more nodes.
- Higher CPU and memory pressure during **JIT compilation**, especially during startup/warm-up when many methods become hot.
- GC developers must understand intricate C2 internals to optimize barriers.
- Preserving the **ordering of memory operations, safepoints, and barriers** across complex IR transformations can introduce subtle bugs.

**Baseline figure:** in pre-JEP experiments, the cost of early G1 barrier expansion was estimated at roughly **10–20% C2 compiler overhead**, depending on the workload. **This is not** 10–20% of total application CPU, nor is it a guarantee of a 10–20% throughput gain after upgrading the JDK.

## 5. The New Approach: Late Barrier Expansion in JDK 24

**JEP 475** defers generating detailed G1 barrier code **until machine-code emission**:

```mermaid
flowchart TD
    A["Bytecode: reference write"] --> B["C2 parses into memory access with GC metadata"]
    B --> C["Optimize IR using compact representation"]
    C --> D["Instruction selection, scheduling, register allocation"]
    D --> E["Code emission: expand actual G1 barrier"]
    E --> F["Store + barrier fast/slow path"]
```

Here **“late” refers to when C2 turns the barrier into machine code**, **not** a change to when the barrier executes in the Java thread. The Java Memory Model and G1 invariants must still hold.

### Three Technical Stages

1. **During bytecode parsing**, C2 attaches the information needed by the GC to the memory access. This information is **not expanded into full barrier IR nodes**, so main optimization passes do not have to carry large amounts of GC control flow.
2. **During instruction selection**, C2 selects platform/collector-specific instructions while keeping the barrier in an abstract/intended form. The JVM can prepare **temporary registers** and constraints that the register allocator needs to know about.
3. **During code emission**, instructions are emitted into actual machine code, **including** the memory access and its associated GC barrier code. Existing assembly barrier implementations from the bytecode interpreter and runtime stubs can be reused.

Comparison:

| Aspect | Early expansion before JDK 24 | Late expansion from JDK 24 |
| --- | --- | --- |
| Point of detailed barrier code generation | Early when C2 builds IR | Late at code emission |
| IR size / complexity | Easily bloated by many barrier nodes | Keeps barrier information compact |
| C2 CPU pressure | Higher due to processing barrier IR | Basis for reducing compile time / CPU |
| Optimization approach | Relies heavily on full C2 optimization passes | Combines C2 metadata with assembly-level optimizations |
| Memory / safepoint ordering risk | Must be preserved across many IR transformations | Cleaner boundary between C2 optimizations and barrier emission |
| Final machine code | Must satisfy G1 invariants | **Must still satisfy the same invariants** |
| Application Java API | Unchanged | Unchanged |
| Semantic GC behavior | Has G1 barriers | **Still has G1 barriers** |

### Do Not Confuse “Late” with “GC Works Later”

After JEP 475, if a store requires a pre-barrier, the JVM still must execute those operations in proper order **before** the store; if it requires a post-barrier, that logic still executes in proper order **after** the store. Moving expansion to the end of the C2 pipeline **does not defer GC recording to another GC cycle** and does not automatically eliminate write barriers.

## 6. Preserving Machine-Code Quality: Optimizations Still Matter

A reasonable concern is that **barrier code that does not go through full IR optimization passes** could end up slower. JEP 475 does not simply copy a long static instruction sequence for every write; the design still leverages information inferred by C2 and applies it during code generation.

### 6.1. Eliding Barriers for Certain Writes to New Objects

When C2 proves that a write to a newly allocated object **does not require a barrier**—for example, there is no relevant safepoint between allocation and the store—the code generator can omit the unnecessary barrier code.

```java
static Holder create(Object value) {
    Holder result = new Holder();
    result.reference = value;
    return result;
}
```

The snippet above is an optimization **opportunity**, not a guarantee of the exact final instructions. Inlining, escape analysis, and JVM conditions determine the outcome. Do not alter business logic to try to “trick” the JIT into eliding barriers.

### 6.2. Using Nullness When Emitting Post-Barriers

If the compiler knows the new reference is **definitely null** or **definitely non-null**, barrier checks can be simplified. For example:

```java
holder.reference = null;
```

With `null`, **a post-barrier recording a new cross-region reference is typically no longer needed**, but a **pre-barrier may still be required** if overwriting an old reference during concurrent marking. Therefore, saying “assigning null needs no barrier” is **false or incomplete**.

In some studied workloads, using nullness can eliminate or simplify a substantial share of post-barriers; this is a property of those tests and implementations, **not a fixed percentage applicable to every workload**.

### 6.3. Avoiding Redundant Oop Compression and Decompression

When HotSpot uses **compressed object pointers (compressed oops)**, the memory store and the barrier may require two different representations of the same reference.

If the code generator looks at each step independently, it risks emitting extra **compress/decompress** operations. The JEP describes combining instructions to reuse the compressed value or avoid redundant decompression, thereby limiting the overhead that late expansion might otherwise introduce.

This optimization depends on compressed pointer configuration and target architecture; it is not a Java language API.

### 6.4. Separating Fast Path and Slow Path

Many barrier operations begin with a **fast conditional check**. If no additional GC recording is needed, execution continues almost immediately; in uncommon cases, execution enters the **slow path** to call a runtime helper or perform extra work.

HotSpot can place slow paths in **assembly stubs** to limit their impact on **code locality and instruction cache** for the common path.

| Situation | Correct mental model |
| --- | --- |
| Barrier does not need to trigger | Fast path continues |
| Complex handling is needed | Slow path / stub performs the required work |
| Barrier can be safely omitted | Compiler / code generator may elide it |
| Cannot be proven safe | **Keep the required barrier**; correctness comes before performance |

The common thread: the goal is not to “delete G1 barriers,” but to **move barrier emission to a place that is easier to manage and imposes less cost on C2**, while maintaining good machine-code quality.

## 7. Scope of Impact: When Might Users Notice It?

JEP 475 targets **G1 + HotSpot C2**. Workloads that frequently warm up or compile many Java methods may experience more noticeable compilation overhead than applications that barely recompile after startup.

| Scenario | Reasonable expectation | What not to assume |
| --- | --- | --- |
| Application with many hot methods | Opportunity to reduce C2 compilation CPU / time | Every method compiles faster |
| Containers starting many replicas | May reduce compile CPU / memory pressure during warm-up | Startup is guaranteed faster by a fixed percentage |
| Long-lived JVM in steady state | May reduce total compilation overhead as hot code compiles | Throughput or GC pause times automatically improve dramatically |
| Heavy reference writes | G1 must still maintain full barrier logic | Barriers no longer exist |
| Workload dominated by primitive arithmetic | Little direct relation to G1 reference barriers | JEP 475 will speed up integer multiplication |
| JVM using ZGC / Parallel GC | This G1 JEP is not those collectors' corresponding optimization | Switching GC turns on the same feature |
| Interpreter / C1-only workload | Changes inside C2 are not the primary execution path | Same benefits as when C2 is active |

**JEP 475 is a delivered implementation change**. There is no public application flag like `-XX:+EnableJEP475` or `--enable-preview`. Likewise, you should not use developer flags, removed flags, or guessed flag names to “re-enable early expansion.”

### Do Not Assume the Collector

HotSpot chooses G1 by default in many server environments, but **never guess** which collector is actually running:

```sh
java -XX:+UseG1GC -version
```

`-XX:+UseG1GC` selects G1 explicitly for comparable runs. In production, continue evaluating pause-time SLOs, footprint, low-latency requirements, heap size, and collector suitability; JEP 475 is **not the sole reason** to choose G1 over ZGC or Parallel GC.

## 8. Java Example: Workload Writing Many Object References

The purpose of this example is to have **a deterministic Java application** performing many reference stores so you can measure CPU/JIT, GC, and throughput across JDKs. It **does not directly count barrier executions or prove that every store triggers card marking**.

Create `G1BarrierWorkload.java`:

```java
public final class G1BarrierWorkload {
    private static final int SLOT_COUNT = 1 << 14;

    private static final class Slot {
        Object value;
    }

    private record Payload(int id) {}

    private static final Slot[] SLOTS = new Slot[SLOT_COUNT];
    private static volatile long publishedChecksum;

    static {
        for (int i = 0; i < SLOTS.length; i++) {
            SLOTS[i] = new Slot();
        }
    }

    // Workload writes references into holders that survive across many iterations.
    // Does not guarantee they have been promoted to the old generation.
    private static long exercise(int operations) {
        long checksum = 0;

        for (int i = 0; i < operations; i++) {
            int index = (i * 31) & (SLOT_COUNT - 1);
            Slot slot = SLOTS[index];

            Object previous = slot.value;
            slot.value = new Payload(i); // Typical reference store.

            // Read occasionally so results are not merely dead stores.
            if ((i & 1023) == 0 && previous instanceof Payload old) {
                checksum += old.id();
            }
        }

        publishedChecksum = checksum;
        return checksum;
    }

    public static void main(String[] args) {
        int operations = args.length == 0
                ? 2_000_000
                : Integer.parseInt(args[0]);

        if (operations < 1) {
            throw new IllegalArgumentException("operations must be > 0");
        }

        // Preliminary warm-up, not a rigorous benchmark warm-up.
        exercise(Math.min(operations, 100_000));

        long start = System.nanoTime();
        long checksum = exercise(operations);
        double elapsedMs = (System.nanoTime() - start) / 1_000_000.0;

        System.out.printf(
                "operations=%d, checksum=%d, sink=%d, elapsedMs=%.3f%n",
                operations, checksum, publishedChecksum, elapsedMs);
    }
}
```

Compile **without preview features**:

```sh
javac --release 24 G1BarrierWorkload.java
java -XX:+UseG1GC G1BarrierWorkload 2000000
```

Or on JDK 25 and later:

```sh
javac --release 25 G1BarrierWorkload.java
java -XX:+UseG1GC G1BarrierWorkload 2000000
```

**Do not expect a fixed `elapsedMs` value.** The elapsed time of this program includes allocation, class initialization, loop execution, GC, compilation tiers, and machine load; it is only an exploratory measurement, **not a valid microbenchmark** for quantifying JEP 475 gains.

### Why You Must Not Draw Conclusions from a Single Run

- The first run includes **class loading and JIT warm-up**, not steady state.
- JDK releases contain **many changes besides JEP 475**.
- `System.nanoTime` does not separate compilation time from GC pause time.
- The OS scheduler, CPU frequency scaling, and container CPU quotas can cause variance.
- How many objects remain live and the resulting old-to-young relationships **depend on GC**; source code does not prove pre-/post-barrier frequency.
- The JIT may optimize code without violating semantics; never assume the number of source stores equals the number of machine instructions executed.

**Nature of this test:** an environment that overwrites references on existing objects; suitable for exploring behavior, but requiring JFR/GC logs and controlled baselines to draw compiler conclusions.

## 9. Measuring Compile Overhead with JFR Without Confusing It with GC Time

### Level 1: Confirm JDK, Collector, and Application

```sh
java --version
javac --version

java -XX:+UseG1GC -Xms512m -Xmx512m G1BarrierWorkload 2000000
```

When comparing two JDKs, keep workload inputs, heap sizing, CPU, OS, JDK vendor, and options affecting JIT/GC as identical as possible.

### Level 2: Collect GC Logs

```sh
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -Xlog:gc*:file=g1-workload.log:time,uptime,level,tags \
     G1BarrierWorkload 2000000
```

Inspect:

- Count and types of GC pauses.
- GC pause durations and heap used before/after.
- Phase/region details by increasing log level if needed.
- Presence or absence of anomalies such as Full GC, evacuation failure, or heap pressure.

**Limitation:** GC logs observe collector activity; they **do not directly measure** how many IR nodes C2 processed or how long barrier expansion took.

### Level 3: Measure JIT/Compiler Activity with Java Flight Recorder

```sh
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:StartFlightRecording=filename=g1-c2.jfr,settings=profile,dumponexit=true \
     G1BarrierWorkload 2000000

jfr summary g1-c2.jfr

jfr print --events jdk.Compilation,jdk.CompilerStatistics,jdk.CodeCacheStatistics \
    g1-c2.jfr
```

Useful JFR events:

| Event | Measurement meaning |
| --- | --- |
| `jdk.Compilation` | Details about compiled methods, duration, compiler, and compilation level |
| `jdk.CompilerStatistics` | Number of compiled methods, total compiler time, code size statistics, or compilation failures per runtime schema |
| `jdk.CodeCacheStatistics` | Code cache usage as the program runs |
| `jdk.GarbageCollection` | GC activity for correlating collection timing and pressure |

**Note:** `settings=profile` and event thresholds determine which events are recorded. Not every JDK or vendor keeps identical fields or frequencies, and a very short workload may not emit enough cycles. Always check with `jfr summary` and inspect the exact runtime's event schema.

### Level 4: Log Compiler Activity When Truly Needed

```sh
java -XX:+UseG1GC -XX:+PrintCompilation G1BarrierWorkload 2000000
```

`-XX:+PrintCompilation` displays methods compiled by HotSpot and their compilation tiers. **It does not directly measure total CPU cost per barrier**.

For deeper diagnostics:

```sh
java -XX:+UseG1GC \
     -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.log \
     G1BarrierWorkload 2000000
```

`LogCompilation` generates compiler logs that can be large and add overhead; use it **deliberately in test environments**, not unconditionally in production.

**Observation priority for JEP 475:** compiler/JFR stats → warm-up latency → application throughput/CPU → GC logs → code cache/assembly when needed. GC logs are supporting data, not the sole metric.

## 10. A Better Benchmark Design

If you want to compare JDK 23 and JDK 24 to look for JEP 475 signals:

1. **Use the exact same application and artifact** (for example, compile once on JDK 23 with `--release 23` and run the class files on both JDK 23 and JDK 24).
2. Use the **same vendor if possible**, same OS/arch/hardware, container limits, and OS version.
3. Force **G1** with `-XX:+UseG1GC` and keep heap flags and other JVM flags equivalent.
4. Run **multiple JVM forks**, separating **startup/warm-up** from **steady state**; do not mix cold runs with hot runs.
5. Collect **JFR compiler time**, compilation counts, p95/p99 latency, CPU/GC metrics, and throughput.
6. Use **JMH** for small kernels or a representative load harness if testing multi-threaded applications.
7. Compare variance and confidence intervals; do not claim a change based on a 1–2% difference buried in measurement noise.
8. **State attribution limits explicitly:** JDK 24 includes many other changes. A release-to-release A/B test shows the **combined effect of upgrading the JDK**, not proof that JEP 475 is the sole cause.
9. To isolate the JEP specifically, you need **two HotSpot builds from the same codebase with other changes controlled**, or dedicated compiler analysis from the HotSpot team.

### Metrics Commonly Conflated

| What is measured? | Suggested data | Meaning |
| --- | --- | --- |
| **C2 compiler time / CPU** | JFR CompilerStatistics, HotSpot profiling, compiler logs | Directly aligned with JEP 475's goal |
| **Total startup / warm-up latency** | End-to-end timing, time to ready | May benefit, but also includes class loading, AOT, I/O, init |
| **Steady-state throughput** | JMH / application load test | May rise or fall depending on final machine code and actual GC overhead |
| **GC pause time** | `-Xlog:gc*`, JFR GC events | Reflects G1 policy/allocation pressure; **not synonymous with JIT barrier expansion** |
| **Code cache / compiled size** | JFR CodeCacheStatistics | Verifies code-size preservation goal, though many factors contribute |
| **Compiler memory footprint** | RSS, JFR / Native Memory Tracking when configured | Useful for JVM builds in containers; measure under controlled conditions |

JEP 475 aims to **reduce C2 cost and preserve machine-code quality**. It is not a switch for **lower GC pause times** and should not be evaluated by max pause alone.

## 11. Numbers Cited in Literature: Understanding Sources and Units

| Mentioned figure | Source / context | Correct interpretation |
| --- | --- | --- |
| **10–20%** | Pre-JEP experiments on overhead of **early G1 barrier expansion in C2 compilation** | **Not** a 10–20% throughput gain or GC pause reduction |
| **Over 100 IR operations** | Prior analysis of a G1 barrier in C2 IR | Structural complexity illustration, not a fixed value for every barrier |
| **Around 50 x64 instructions** | Example machine-code assessment on x64 | Depends on case, fast/slow path, and target CPU |
| **Reduced JIT time and memory during startup/warm-up** | Inside Java — JDK 24 performance summary | Observed direction of benefit; **no universal percentage applies** to every system |

On a purely primitive-arithmetic CPU-bound system or an I/O-bound system, the impact of compiler barriers may be tiny. On an application where many Java methods are compiled by C2 during warm-up, the benefit may be easier to observe. **Never put JEP percentages into an application SLA without benchmarking.**

## 12. Memory-Access Ordering, Safepoints, and Correctness

Moving barrier expansion to code emission sounds simple, yet the GC must preserve critical invariants.

Example:

```java
static void update(Holder h, Object next) {
    Object before = h.reference;
    h.reference = next;
    audit(before);
}

static void audit(Object value) {
    // Hypothetical business method;
    // not a GC barrier.
}
```

An optimizing C2 compiler may inline, eliminate, or reorder instructions according to Java rules. However, **GC barriers must observe the right pre/post-write state**. If a pre-barrier were moved after the old reference was lost, concurrent marking could miss an object. If a post-barrier were lost or misplaced, remembered-set tracking could become incorrect.

Beyond memory operations, **safepoints** also matter: the JVM can pause threads to perform heap-management work. JEP 475 emphasizes **maintaining ordering** among memory operations, safepoints, and barriers.

**Therefore:**

- Late expansion **does not remove GC responsibilities**.
- Transformations prior to code emission must retain sufficient **GC metadata**.
- The code generator must emit the proper ordering and fast/slow path conditions.
- Correctness is required **across all supported tiers and architectures**, not just on one benchmark.
- Java developers do not need to—and must not—manage barrier ordering manually.

## 13. Differences Across C2, C1, Interpreter, and Collectors

| Component | Directly involved in JEP 475? | Notes |
| --- | --- | --- |
| **HotSpot C2** | **Yes — core of the JEP** | The JEP changes when C2 expands G1 barriers during code generation |
| **HotSpot C1** | Not the primary target of the JEP | C1 continues to use its own implementation/barrier path |
| **Bytecode interpreter** | Not where the C2 pipeline changes | G1 already had assembly-level barriers that are reused |
| **G1 collector** | Yes — the GC whose barriers are generated | Remembered-set and concurrent-marking correctness are preserved |
| **ZGC** | Not “switched to G1” by JEP 475 | ZGC already adopted its own late barrier expansion approach in earlier JDKs |
| **Parallel GC** | Not the G1 barrier model | Do not extrapolate JEP 475 improvements to Parallel GC |
| **Java language / `javac` compiler** | No syntax or bytecode requirement changes | Application source uses no new APIs |
| **AOT / CDS** | Different mechanism | May also affect startup, but is not JEP 475 |

**Do not confuse `barrier` with `synchronized`:** JEP 491 in JDK 24 addresses pinning when virtual threads block on Java monitors, which is completely different from JEP 475's G1 write barriers. Both JEPs can improve JVM behavior, but they address **two distinct execution paths**.

## 14. Insights and Caveats That Still Apply on Newer JDKs

As of JDK 25–27, JEP 475 is an already-delivered part of **HotSpot/G1 evolution**, not a preview feature to enable. Insights that remain valuable:

- When the Java heap sees many **reference stores**, the GC performs extra bookkeeping to protect collection correctness.
- **JIT overhead** is a separate component of JVM cost, beyond looking only at GC pauses.
- A compiler optimization can improve **warm-up time and compiler memory footprint** without visibly changing steady-state throughput.
- CPU architecture, compressed oops configuration, tiered compilation, and collector choice all matter.
- **Measuring the right metric group** prevents misattributing gains or regressions to a single JEP.
- When choosing a JDK release, **security patches and support SLAs** matter more than staying on JDK 24 trying to toggle an already-integrated optimization.

### Things Not to Do

- Do not try adding `-XX:+EnableLateG1BarrierExpansion` or undocumented flags—**no such product flag exists in this JEP**.
- Do not carry over `-XX:...` flags from old experimental/debug HotSpot builds as production guidance.
- Do not assume `-XX:+UseG1GC` automatically yields shorter GC pauses than every other collector.
- Do not compare JDK 23 and JDK 24 with a single run and claim JEP 475 made the application 20% faster.
- Do not use `-XX:+PrintAssembly` in beginner guides unless you actually have a compatible HotSpot/JIT build and disassembler, as it is low-level diagnostics.
- Do not treat `-Xlog:gc*` as a direct measurement of IR size or codegen overhead.

## 15. Verification Matrix After Upgrading HotSpot / JDK

| Test | Objective | Required outcome |
| --- | --- | --- |
| Service startup with G1 | Confirm runtime and collector | JVM starts on expected JDK vendor/patch without invalid legacy flags |
| Business smoke test | Functional parity | Reference writes, collection, and retrieval behave correctly |
| Reference-graph stress | Heavy reference linking/overwriting | No data loss, crashes, or hangs; outputs verified |
| GC under heap pressure | Allocation churn, controlled small heap | No unexpected OOME; GC logs contain diagnostic detail |
| JFR compiler statistics | Observe JIT effects | Compilation counts/time and code cache align with workload |
| Repeated startup / warm-up | Observe latency and footprint | Multiple iterations with reasonable variance |
| Long-running throughput | Validate optimized machine code | No throughput or p99 regression |
| Multiple architectures | x64, AArch64, target JVM builds | No reliance on single-CPU codegen behavior |
| Baseline comparison | JDK 23/24 if investigating | Same inputs/hardware, concurrent changes documented |
| Upgrade to JDK 25 LTS+ | Select a supported release | Rebuild/retest passes metrics and security requirements |

If a suspected GC/compiler crash occurs, collect **hs_err_pid***, GC logs, JFR recordings, JDK vendor/build, command line, and a minimal reproducer. **Never attempt to disable barriers** as a workaround; they exist to preserve GC correctness.

## 16. Comparing JEP 475 with Other Java 24 Capabilities

| Feature | Goal | Status in Java 24 | Relation to JEP 475 |
| --- | --- | --- | --- |
| **JEP 475** | Reduce G1 barrier overhead in C2 JIT via late expansion | **Final, VM implementation** | Topic of this guide |
| **JEP 483 — AOT Class Loading & Linking** | Reduce class loading/linking work at startup | Final, uses AOT cache mechanism | Different phase and overhead source |
| **JEP 450 — Compact Object Headers** | Reduce object header size | **Experimental** in Java 24 | Changes object layout, not late barrier expansion |
| **JEP 491 — Synchronize Virtual Threads without Pinning** | Reduce carrier pinning from monitors | Final | Distinct from GC barriers |
| **JEP 490 — Remove Non-Generational ZGC** | Simplify ZGC variants | Final | Different collector, not G1 |
| **JEP 485 — Stream Gatherers** | Add intermediate Stream operations | **Final in Java 24** | Library API, unrelated to G1 codegen |
| **JEP 484 — Class-File API** | Read/generate/transform class files | **Final in Java 24** | Operates on bytecode, not G1 barriers |
| **JEP 489 — Vector API** | Express SIMD computations | **Incubator** | Not this GC/compiler barrier improvement |
| **JEP 493 — Linking Runtime Images without JMODs** | Reduce JDK footprint needed for distribution | Build-time option | Distinct from C2 JIT in applications |

Key takeaway when reading release notes: **“Java 24 has performance improvements” does not mean every improvement is enabled or benchmarked the same way**. JEP 475 needs no preview/module flag; Vector API is incubator; AOT needs its own workflow/flags; Class-File API is final; compact headers in Java 24 are experimental.

## 17. Knowledge Check Questions

**Question 1.** Does JEP 475 remove G1 pre-write and post-write barriers?

**No.** It changes **when C2 expands barrier logic into machine code**, while the GC still must track references according to its rules.

**Question 2.** Why can the same reference assignment make C2 slower under early expansion?

Because a barrier can be represented as **many IR nodes** with conditions and branches, increasing work across C2 optimization passes. Late expansion keeps the representation compact longer.

**Question 3.** Which metric does the “10–20% overhead” figure in the JEP refer to?

It refers to **C2 compilation overhead** in exploratory experiments, **not** a guaranteed percentage reduction in GC pauses or throughput gain for every application.

**Question 4.** If `holder.reference = null`, can all barriers be omitted?

**You cannot claim that unconditionally.** The post-barrier can often be omitted when the new reference is null, but the SATB pre-barrier may still need to record the **old reference** during concurrent marking.

**Question 5.** Which metrics should you examine first to look for JEP 475 effects?

Examine **JFR compiler time/count and warm-up**, followed by throughput and GC logs as related metrics. Looking only at GC pauses is insufficient.

**Question 6.** Does running `java --enable-preview ...` enable JEP 475?

No. JEP 475 is a **HotSpot/C2 change built into Java 24+**, not a preview API.

## 18. Deployment and Observation Checklist

- [ ] Run on a HotSpot/JDK build that includes **JEP 475 from Java 24+**; choose a maintained vendor/patch.
- [ ] Confirm the active collector is actually **G1** in measurements.
- [ ] Do not add preview flags or nonexistent flags to enable late expansion.
- [ ] Distinguish **pre-write SATB**, **post-write card/remembered set**, and the reference store itself.
- [ ] Understand that **late compilation** differs from **deferred barrier execution**.
- [ ] Do not refer to GC barriers as monitors or memory fences.
- [ ] Test functional correctness under reference overwrites and heap stress.
- [ ] Collect **JFR compiler statistics**, not just GC pause logs.
- [ ] Compare identical workloads, Java artifacts, CPU/OS, heap, and JVM flags across multiple runs.
- [ ] Evaluate startup, warm-up, compiler CPU/memory, throughput, p95/p99, and code cache.
- [ ] Do not extrapolate an application speedup factor from the JEP's 10–20% C2 overhead figure.
- [ ] Retest after JDK upgrades, as additional JIT/GC improvements may be present.
- [ ] Apply JDK security patches according to upgrade procedures and maintain baseline benchmark data.

**Conclusion:** **JEP 475 optimizes the boundary between the G1 garbage collector and the HotSpot C2 compiler**. Moving G1 barrier expansion to **code emission** reduces IR creation and optimization pressure, making C2 simpler and easier to maintain while still preserving **GC invariants**. For Java developers, most of the benefit is **automatic**; what matters is **choosing a suitable JDK, measuring compile overhead and real performance**—without adding unnecessary configuration or confusing this JEP with a change in Java language semantics.

## References

- [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) — design rationale, goals, early/late expansion models, ordering constraints, and optimizations.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 475 as an official performance improvement in JDK 24.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/) — describes C2 compilation time and memory benefits during startup/warm-up.
- [Roberto Castañeda Lozano — When Should a Compiler Expand Garbage Collection Barriers?](https://robcasloz.github.io/blog/2024/02/14/when-should-a-compiler-expand-garbage-collection-barriers.html) — explains IR/barrier costs and early/late expansion trade-offs.
- [JDK-8322295 — JEP 475 tracking](https://bugs.openjdk.org/browse/JDK-8322295) — tracking issue for implementing the feature.
- [Oracle Java 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html) — region/remembered-set mechanisms and GC phases.
- [Oracle Java 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — G1 documentation reference on newer JDKs.
- [Oracle Java 25 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html) — GC metrics, pauses, and current diagnostic options.
- [Oracle JDK 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `-XX:+PrintCompilation`, `-XX:+LogCompilation`, and JFR options.
- [Oracle JDK 24 — `jfr` Tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — inspecting and printing JFR events.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — distinguishing AOT cache/startup from G1 C2 barrier expansion.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — comparing JDK lifecycles and security update schedules.
