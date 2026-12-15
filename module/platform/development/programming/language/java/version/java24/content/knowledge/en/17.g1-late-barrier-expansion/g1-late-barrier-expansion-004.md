# Impact of G1 Late Barrier Expansion on Machine Code, Compile Time, and Optimizations

> **Chapter:** Optimizing G1 Barriers  
> **Module:** `JAVA_VERSION_JAVA24` — examining capabilities available since Java 24 when developing on modern JDKs, distinguishing standard features from JDK-version-dependent mechanics, and choosing appropriate testing and upgrade practices.  
> **Updated:** November 29, 2026. [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) was **Delivered in JDK 24** and is an **implementation change in HotSpot/C2**, not a preview, incubator, or Java API requiring `--enable-preview`. Late barrier expansion remains foundational for understanding G1 on modern JDKs; exact commands, generated machine code, and benchmark results must be verified on the target JVM.

## 1. Understanding JEP 475's Goals Accurately

JEP 475 shifts when HotSpot **expands** barriers for the **G1** garbage collector: instead of lowering them into a large volume of intermediate representation (*IR*) operations at the start of **C2 JIT** compilation, the compiler retains the needed barrier metadata and emits the detailed instructions **later, at machine-code emission**.

Three expected outcomes should be kept distinct:

1. **Less work for the C2 compiler:** fewer IR/barrier nodes to analyze, optimize, schedule, and manage.
2. **Preserved machine-code quality:** required barriers remain present, with appropriate fast/slow paths; G1 correctness is never sacrificed.
3. **Clearer path for JVM-level optimizations:** barrier code depends less on C2 internals, making collector and assembler optimizations easier to maintain and evolve.

**There is no promise** that application runtime drops in proportion to compile time, that machine-code byte count always decreases, or that G1 pause times automatically shrink. The JEP targets primarily **C2 overhead** and **preserving generated code quality**.

| Question | Short answer |
|---|---|
| Is this new Java 24 syntax or a new API? | **No.** Internal HotSpot mechanism; source code needs no changes. |
| Is this a new GC replacing G1? | **No.** Same G1 collector, changing how C2 implements GC barriers. |
| Do I need a flag like `-XX:+EnableLateBarrierExpansion`? | **No such public product flag is needed** under JEP 475. |
| Is this change only for Java 24? | Introduced in **JDK 24** and remains relevant on later JDKs. No preview flag required. |
| Are all collectors and compilers affected identically? | **No.** The focus is **G1 + HotSpot C2**, not the same transformation in C1/interpreter/ZGC. |
| Which version enables G1? | Can be explicitly requested via `-XX:+UseG1GC` on relevant JDKs; **JDK 27 makes G1 default in all environments** under JEP 523. |

## 2. What Is a GC Barrier and Why Do Reference Writes Need One?

Consider a Java assignment:

```java
final class Node {
    Node next;
}

void update(Node source, Node target) {
    source.next = target;
}
```

From the **Java Memory Model** perspective, this statement simply updates a reference field on `source`. From the **GC** perspective, the assignment can affect finding all live objects and tracking references across heap regions.

A **GC barrier** is auxiliary code inserted by the JVM around certain memory reads/writes to uphold collector invariants. In this reference-field write example, G1 maintains information for two conceptual purposes:

- **Pre-write barrier:** before overwriting the old reference, supports **SATB (Snapshot-At-The-Beginning)** during concurrent marking so the collector does not miss objects that should be considered live.
- **Post-write barrier:** after storing the new reference, supports updating card/remembered-set metadata so G1 knows where cross-region/cross-generation references may exist.

Not every assignment runs both parts in full: barriers include **conditional checks**, normally following a *fast path*, and execute extra work only when GC conditions require it. When C2 proves a write does not need a barrier component, it may elide or simplify that part under JVM rules.

### 2.1. Reference-Write Flow Diagram

```text
Java source:       owner.next = replacement;
                            │
                     C2 compiles method
                            │
            ┌───────────────┴────────────────┐
            │ machine code at runtime        │
            ▼                                ▼
 [pre-write: check if needed]     [read old reference if needed]
            │
 [write new reference to owner.next]
            │
 [post-write: check card/region]
            │
 [slow path / runtime stub if needed]
```

This diagram illustrates **logical relationships**, not an actual x86/AArch64 instruction listing; exact ordering and layout of branches, registers, and stubs depend on HotSpot version, CPU architecture, memory-access kind, and runtime GC state. On current JDKs, G1 write-barrier algorithms can also evolve independently of JEP 475.

### 2.2. Do Not Confuse GC Barriers with Java Memory Fences

| Concept | What does it serve? | Is it the same thing? |
|---|---|---|
| **GC pre/post-write barrier** | Maintains metadata for collector marking and reference tracking. | Subject of JEP 475. |
| **Java Memory Model / happens-before** | Visibility and ordering rules across Java threads. | **Not** modified by JEP 475. |
| **`volatile` / `VarHandle` memory ordering** | Java's concurrency memory-access contract. | May coexist with GC barriers in machine code, with a distinct meaning. |
| **CPU memory fence** | Architectural instruction enforcing memory ordering when needed. | Does not mean every GC barrier is a fence. |
| **Safepoint / poll** | Point where the JVM can coordinate runtime/GC work. | JEP 475 must preserve relative ordering among memory accesses, safepoints, and barriers. |

**Java correctness is unchanged**: moving barrier emission to the end of the compilation pipeline **does not** mean the JVM unsafely defers required work until after a write; it changes **when the compiler emits code**, not an arbitrary reordering of runtime events.

## 3. How Does C2 Go from Bytecode to Machine Code?

**C2** is HotSpot's optimizing JIT compiler. It parses bytecode, constructs a dependency-graph IR (*sea of nodes*), performs optimizations (such as certain store eliminations, escape analysis, and loop optimizations), selects instructions for the CPU architecture, schedules them, allocates registers, and emits machine code.

Simplified path:

```mermaid
flowchart LR
    B["Java bytecode"] --> P["C2: parse and build IR"]
    P --> O["IR optimizations"]
    O --> S["Select and schedule machine instructions"]
    S --> R["Register allocation"]
    R --> E["Code emission"]
    E --> M["Machine code x64/AArch64/..."]
```

Before JEP 475, G1 barriers could be **expanded early** into many IR nodes when compiling a reference write. After JEP 475, instead of inflating that code early, the IR carries **abstract barrier information** near the end; only at machine-code emission are the concrete instructions emitted.

### 3.1. Early Expansion: Optimization Opportunity vs. Excessive Cost

```mermaid
flowchart TD
    A["Bytecode with reference store"] --> B["Parse: expand G1 barrier into many IR nodes"]
    B --> C["C2 optimizes large IR, including Java logic and barriers"]
    C --> D["Instruction selection and scheduling"]
    D --> E["Register allocation"]
    E --> F["Machine code"]
```

Theoretical upside: when barriers become ordinary IR, the compiler can apply general analyses and optimizations across **both the method body and the barriers**—for example, exploiting `null` knowledge, newly allocated values, or relationships among writes.

Downsides documented by the implementation team:

- A very simple reference write can bloat IR by **over 100 operations** for the barrier, corresponding to roughly **50 x64 instructions** in the analyzed case. **This is a historical example figure, not the node/instruction count for every reference write on JDK 27.**
- C2 must traverse, schedule, manage dependencies for, and transform those nodes across many compilation passes.
- Barriers contain multiple conditional branches and memory-ordering constraints, so general-purpose optimization gains did not justify placing all those details in IR.
- Keeping G1 logic embedded in C2 IR made GC changes complex and prone to sequencing bugs among memory accesses, safepoints, and barriers.

### 3.2. Late Expansion: Carrying Barrier Semantics Without Inflating Code Early

```mermaid
flowchart TD
    A["Bytecode: reference store"] --> B["Parse: memory operation + barrier metadata"]
    B --> C["C2 optimizes leaner IR"]
    C --> D["Select G1/platform-specific memory instruction"]
    D --> E["Schedule + allocate registers, reserving needed temp registers"]
    E --> F["Code emission: emit load/store and barrier assembler"]
    F --> G["Fast path + slow path/stub in machine code"]
```

Key details described in the JEP:

1. **IR memory operations carry barrier metadata**; barrier branches and checks do not appear as hundreds of IR nodes for C2 to optimize.
2. **Instruction selection** picks platform/G1-specific memory operations so downstream phases know temporary register needs and operational constraints.
3. **Code emission** produces the memory access instruction and surrounding barrier code, using HotSpot's existing interpreter assembler/helpers plus stubs needed to call into the JVM.

“Late” does not mean the compiler **forgets** about GC until the end and patches code haphazardly: the compiler preserves metadata, maintains dependencies, and reserves registers so emission is valid. This is a **well-defined protocol** between GC and C2, not post-hoc assembly injection.

## 4. Impact on Machine Code: Beyond Counting Instructions

When compiling a reference write, the final machine code needs both the **store** and required barrier operations. JEP 475 aims to keep performance and code size roughly comparable to earlier C2 optimizations while sharply reducing the compiler's effort to build and transform barrier IR nodes.

| Generated code component | Early expansion model | Late expansion model |
|---|---|---|
| Program store | Lowered to IR and then to a machine instruction. | Remains the program's machine instruction. |
| Pre/post-barrier | Implemented mostly as many IR nodes during bytecode parsing. | Represented abstractly, then emitted as assembler code at pipeline end. |
| Fast path | C2 optimizes and places the common branch inline. | Code generator keeps short checks on the common path. |
| Slow path | Cold code placed separately where appropriate. | Can use **assembler stubs** to keep rarely run code out of the hot path. |
| Machine instruction count | No fixed formula: depends on collector, nullness, architecture, JDK. | **No guarantee of fewer instructions**; aims for equivalent speed and size. |
| Code-generation cost | C2 processes full barrier detail across many IR phases. | Most detail is emitted late, avoiding large batches of IR operations. |

### 4.1. Hot Path and Cold Path

A barrier usually runs a quick check—for instance, whether the collector is currently marking, or whether the write requires updating metadata. If **no extra work is needed**, the common branch proceeds directly to subsequent code. If needed, it jumps to heavier handling (*slow path / stub*).

The pseudocode below is **not runnable assembly** and intentionally omits collector specifics:

```text
; ILLUSTRATIVE logic, NOT machine code for any specific JDK
before_store:
    if (concurrent_marking && old_reference_matters):
        call pre_barrier_slow_path

    object.field = new_reference

after_store:
    if (new_reference_needs_tracking):
        call post_barrier_slow_path
```

Real code may use jumps, bit tests, card-table lookups, queue buffers, compressed oops, or CPU-specific instructions. Never deduce exact offsets, opcodes, branch counts, or conditions from pseudocode.

### 4.2. Why Code Size Does Not Automatically Shrink with IR Node Count

**IR size** is the number of internal compiler nodes held during optimization; **machine-code size** is actual bytes stored in the JVM **code cache**. A large IR does not imply proportionally large machine code: many nodes can be eliminated, folded, or transformed before emission.

Conversely, cutting many IR nodes can still emit a fast-path branch and a slow stub nearly matching the old size. Hence:

- Lower C2 **compile time** does not prove application throughput increases proportionally.
- Lower C2 **native memory** does not prove Java heap usage decreases; they are separate memory regions.
- Code cache size **does not necessarily decrease in step** with avoided IR nodes.
- To determine whether code runs faster or slower, measure **on the real CPU, GC mode, and workload**, rather than relying solely on IR theory.

## 5. Impact on C2 Compilation Time

Reference writes are dense in code manipulating collections, object graphs, caches, DTOs, or queues. Expanding each barrier into many IR nodes forced C2 to do extra work in already CPU- and memory-intensive phases. This is especially noticeable during **startup/warm-up**, when many methods are JIT-compiled for the first time.

According to JEP 475 and HotSpot engineering analyses, in **early experiments**:

- Early G1 barrier expansion could account for roughly **10–20% of C2 overhead** depending on benchmark and application.
- A DaCapo study on Linux/x64 and macOS/AArch64 estimated barrier IR work alone took about **20% of C2 time**.
- Late-expansion prototypes showed **lower CPU and memory usage for compilation**, with no significant regression observed in application performance across the tested scope.

**Read the right denominator:** 10–20% here is **not 10–20% of total process CPU**, **not a 10–20% GC pause reduction**, **not a 10–20% throughput boost**, and certainly not a mandated improvement on JDK 27. These figures reflect conditions/builds/benchmarks before or around JEP integration; G1 and compiler code paths continue to evolve.

### 5.1. Different Metrics Have Different Meanings

| Metric | Source / how to measure | Interpretation |
|---|---|---|
| **Total JIT compilation time** | `-XX:+CITime`; or `CompilationMXBean` if supported by the JVM. | Total compilation cost across compiler tiers; **does not isolate G1 barriers**. |
| **C2 compilation count / queue** | JIT logs, JFR, `jcmd ... Compiler.queue`. | Volume of methods/hot spots processed; keep workload, tiering, and thresholds comparable. |
| **Compiler native-memory footprint** | Compiler diagnostic tools; `jcmd ... Compiler.memory` if supported. | Native compiler memory, **distinct from Java heap**. |
| **Code cache size** | `jcmd ... Compiler.codecache`, JFR, and VM metrics. | Size of nmethods/code; not directly proportional to IR node count. |
| **Startup / readiness** | Process start to service ready / first useful response. | Can be affected by JIT, but also depends on class loading, I/O, GC, AOT, and frameworks. |
| **Warm-up throughput / latency** | Early phases with heavy JIT activity. | Useful for observing post-integration effects; measure variance. |
| **Steady-state throughput / p99** | Load test after sufficient warm-up. | If final machine code is equivalent, this metric may stay nearly flat. |
| **GC pauses and mutator utilization** | `-Xlog:gc*`, JFR, telemetry. | Separates mutator/GC overhead from compiler cost. |

### 5.2. `CompilationMXBean` Is Useful but Does Not Measure C2 Alone

Java provides a standard API:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

CompilationMXBean compiler = ManagementFactory.getCompilationMXBean();
if (compiler != null && compiler.isCompilationTimeMonitoringSupported()) {
    long millis = compiler.getTotalCompilationTime();
    System.out.println("Compiler time so far (ms): " + millis);
}
```

This is an **approximate cumulative time** reported by the JVM, potentially summing across multiple compiler threads. It is not defined as “time saved by JEP 475,” does not isolate individual barriers, and should not be used for absolute cross-JVM-implementation comparisons. For causal diagnostics, pair it with target HotSpot counters, traces, and benchmarks.

## 6. What Can C2 Still Optimize When Barriers Expand Late?

A natural worry is: “If C2 cannot see individual barrier instructions in IR, how can it still optimize?” JEP 475's design lets the compiler attach **high-level information** to memory operations and **simplify at emission**, instead of routing hundreds of barrier nodes through every optimization pass.

### 6.1. Writes to Newly Allocated Objects: Unnecessary Barriers Can Be Omitted

```java
final class Pair {
    Object left;
    Object right;

    Pair(Object a, Object b) {
        left = a;
        right = b;
    }
}
```

For certain writes to a **newly allocated** object, if the compiler proves the object remains in a safe state (for example, no problematic safepoint between allocation and write), some barriers can be omitted because the GC does not yet need extra tracking at that point.

JEP 475 describes **recording this condition in store metadata** and omitting barrier code at emission only if the proof holds. **Do not** assume “every assignment in a constructor skips barriers”: the object may have escaped, a safepoint may intervene, or JVM logic may require other work.

### 6.2. `null` and Non-Null Information from Type Analysis

```java
static void clear(Node node) {
    node.next = null;
}

static void set(Node node, Node value) {
    node.next = java.util.Objects.requireNonNull(value);
}
```

At the Java level, a store known to be `null` or proven non-null can allow the code generator to **omit unnecessary check branches or post-barrier parts**. C2 can determine nullness from constants, bytecode, or type analysis, and forward that fact to emission.

However, **never say** “writing null has no barrier” in every case: the **pre-barrier** may still need to record the **old reference** to support concurrent marking. This is a common mistake when distinguishing pre- and post-barriers.

### 6.3. Compressed References and Redundant Compression/Decompression

HotSpot supports compressed object references (*compressed oops*) on suitable configurations. Heap stores may use the compressed representation, whereas some GC/barrier logic needs another form.

A naive late-expansion model risks emitting an unnecessary **decompress** right after compressing and storing. JEP 475 outlines using pseudo-instructions/metadata to preserve both compressed and uncompressed forms appropriately during emission, avoiding pointless conversions. Implementation details depend on JDK release and platform.

**Do not pass `-XX:-UseCompressedOops` just to “try triggering barrier optimizations”**: it alters object layout and reference encoding, invalidating compile-cost comparisons.

### 6.4. Separating Cold Code from the Hot Path

Barriers usually run a very fast condition check and only occasionally need additional logic. Late expansion can place **cold code** into **assembler stubs**, keeping the hot path compact and friendly to instruction-cache locality.

There is no guarantee that code cache size always shrinks: stub placement, call-site counts, CPU architecture, and collector barrier algorithms continue to evolve. The JEP's goal is to **match the execution speed and code size of early expansion** while lowering compilation cost, not to minimize instruction counts at all costs.

### 6.5. The Compiler Still Performs Method-Level Optimizations

Do not mistake “hiding barriers from IR” for “C2 stops optimizing methods.” Optimizations such as:

- escape analysis and scalar replacement under suitable conditions;
- redundant store elimination;
- inlining, loop optimization, and null-check elimination;
- type and nullness analysis;
- instruction selection and register allocation;

all remain C2's job. What changes is that **G1 barrier implementation details** no longer bloat the IR graph early. A memory access legally eliminated during optimization generally no longer needs a barrier emitted for that eliminated write either.

## 7. Why Must Memory Accesses, Safepoints, and Barriers Be Ordered?

A reference write and its barriers cannot be arbitrarily separated. During concurrent marking, for example, the pre-barrier must preserve visibility of the old reference when required; the post-barrier must ensure collector metadata reflects the new write.

Under early expansion, barrier nodes could be **reordered** alongside other nodes during C2 optimization and scheduling; enforcing every constraint in IR was a major source of complexity. Under late expansion, the memory operation carries barrier metadata until emission, allowing the assembler to **emit an access + barrier bundle with controlled ordering**.

| Invariant | Why it matters |
|---|---|
| Do not lose references needed during concurrent marking | Prevents the GC from mistakenly reclaiming live objects. |
| Track references across relevant heap regions/generations | Prevents missing roots when evacuating/moving objects. |
| Coordinate accurately with safepoints and memory operations | Prevents the collector from observing inconsistent state due to unsafe instruction motion. |
| Stay compatible with JIT deoptimization / uncommon traps | The JVM must still reconstruct valid state when switching execution paths. |
| Match interpreter/C1 semantics when not in C2 | Compiled and interpreted code must uphold the same GC invariants. |

JEP 475 **does not** change requirements for `volatile`, monitors, or happens-before. It changes how HotSpot **emits GC-support code** to simplify maintenance and reduce ordering risks in the compiler.

## 8. Which Cases Are Directly Affected?

| Runtime component | Role regarding JEP 475 | Any Java code change needed? |
|---|---|---|
| **HotSpot + G1 + C2** | **Primary target:** C2 generates G1 barriers at code emission. | No. |
| **HotSpot Interpreter** | Already has platform-level barrier implementations, whose assembler logic is reused. | No. |
| **C1 JIT** | Uses a different compilation pipeline; do not assume identical overhead reduction as C2. | No. |
| **ZGC** | Adopted late barrier expansion in earlier JDKs, but with **different GC/barrier policies**. | No. |
| **Serial / Parallel GC** | Have their own GC barrier needs; do not infer identical gains from JEP 475. | No. |
| **Graal / Native Image / other JVM vendors** | Compiler, barrier, and artifact infrastructure can differ from HotSpot C2. | Do not cite JEP 475 numbers to claim benefits there. |
| **Application code writing field/array references** | May cause the compiler to emit GC barriers when conditions apply. | No barrier API calls needed. |
| **Code writing only primitive `int/long`** | Not a typical case needing G1 reference-store write barriers. | No change needed. |

Writing to `Object[] array` or `owner.next = target` is appropriate for study, whereas a loop adding `int` values barely reflects G1 write-barrier cost. Even so, the compiler may eliminate or defer stores if unobservable; benchmarks must ensure objects *escape* and results are checked.

## 9. Complete Java Example: Observing a Reference-Write Workload

The example below intentionally creates a set of objects surviving across rounds and **continuously updates references**. The aim is to create a field-reference-store workload for observing JIT/GC; this is **not** an isolated measurement of individual G1 barrier costs or proof of how many barriers ran.

File `G1BarrierCompileDemo.java`, standard Java API, compilable with `--release 24` or newer:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

public final class G1BarrierCompileDemo {
    private static final int SIZE = 1 << 13; // 8192, power of two

    static final class Holder {
        Object reference;
        Holder(Object initial) {
            this.reference = initial;
        }
    }

    // Keep the object graph alive across the measurement.
    static volatile Holder[] published;
    static volatile long resultSink;

    static long updateReferences(
            Holder[] holders, Object[] values, int operations) {
        final int mask = holders.length - 1;
        long nonNullReads = 0;

        for (int i = 0; i < operations; i++) {
            Holder holder = holders[(i * 17) & mask];
            Object previous = holder.reference; // read old reference
            holder.reference = values[(i * 31) & mask]; // write reference
            if (previous != null) {
                nonNullReads++;
            }
        }
        return nonNullReads;
    }

    private static long compilationMillis() {
        CompilationMXBean bean = ManagementFactory.getCompilationMXBean();
        return bean != null && bean.isCompilationTimeMonitoringSupported()
                ? bean.getTotalCompilationTime()
                : -1L;
    }

    public static void main(String[] args) {
        int operations = args.length == 0
                ? 2_000_000 : Integer.parseInt(args[0]);
        if (operations < 1) {
            throw new IllegalArgumentException("operations must be positive");
        }

        Holder[] holders = new Holder[SIZE];
        Object[] values = new Object[SIZE];
        for (int i = 0; i < SIZE; i++) {
            values[i] = new Object();
        }
        for (int i = 0; i < SIZE; i++) {
            holders[i] = new Holder(values[(i + 1) & (SIZE - 1)]);
        }
        published = holders;

        // Warm-up so the method has a chance to be JIT-compiled.
        for (int i = 0; i < 8; i++) {
            updateReferences(holders, values, operations / 8 + 1);
        }

        long compiledBefore = compilationMillis();
        long start = System.nanoTime();
        long total = 0;
        for (int i = 0; i < 5; i++) {
            total += updateReferences(holders, values, operations);
        }
        long elapsed = System.nanoTime() - start;
        long compiledAfter = compilationMillis();
        resultSink = total; // prevent result from being dead-code eliminated

        System.out.printf("stores=%d, nonNullReads=%d%n",
                5L * operations, total);
        System.out.printf("timedMs=%.3f%n", elapsed / 1_000_000.0);
        if (compiledBefore >= 0 && compiledAfter >= 0) {
            System.out.printf("compilerMillisDelta=%d%n",
                    compiledAfter - compiledBefore);
        } else {
            System.out.println("Compiler timing not supported by JVM");
        }
    }
}
```

**Explanation:**

1. `Holder.reference` is a **reference** field, making it suitable for illustrating where C2 may need G1 barriers.
2. The `holders` array is retained via `published`; the program does not merely create objects that can be completely eliminated as local computation.
3. `updateReferences` reads the old value, writes a new reference, and computes a checksum; the writes apply to live objects.
4. `System.nanoTime()` times the **loop section**, not barrier time independently.
5. `CompilationMXBean` reports cumulative JVM compiler time. If unsupported or if compilation already occurred during warm-up, the delta may be `0` or hard to correlate with the timed loop.

Because this is a pure-Java demo, no Maven/Gradle or external dependencies are required to study it. **It does not replace JMH**, and there is no single “correct” timing target: code motion, tiered compilation, GC, OS scheduling, and CPU conditions can vary timings substantially.

### 9.1. Compile and Run Commands on JDK 24+

```bash
java --version
javac --version
javac --release 24 G1BarrierCompileDemo.java

# Request G1 explicitly so you know for certain which collector is being measured.
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:+CITime -Xlog:gc*:file=g1-gc.log:uptime,level,tags \
     G1BarrierCompileDemo 2000000
```

This uses **POSIX shell** syntax (`\` line continuation). In PowerShell, put `java ... G1BarrierCompileDemo 2000000` on a single line or use PowerShell's line continuation syntax.

To ensure the intended JDK version, both `java` and `javac` must come from your chosen JDK. On JDK 27, you can compile with `javac --release 27` and still pass `-XX:+UseG1GC`; JDK 27 defaults to G1 under **JEP 523**, but the explicit flag keeps comparisons transparent and consistent.

`-XX:+CITime` is a compiler diagnostic flag that **JEP 475 used to measure compile time and code size** during evaluation. Use it only for technical measurements; do not treat it as a tuning flag to enable across production deployments.

### 9.2. Checking Whether C2 Actually Participated

When studying JIT behavior, note:

- `-Xint` runs bytecode mostly via the interpreter and **cannot measure C2 late expansion effects**. Never use `-Xint` as an “early expansion baseline.”
- `-Xcomp` forces testing-oriented compilation behavior that differs from natural execution and is not recommended for production.
- `-Xbatch` makes compilation more synchronous in **experiments** to reduce nondeterminism; it alters compilation scheduling and latency, so measure it separately from production settings.
- C2 does not necessarily compile every small method on every run: tiered compilation levels, profiles, workload duration, and JVM flags affect which compiler tier runs.
- For rigorous analysis, use JFR/compiler logs or HotSpot internal diagnostics to verify methods actually compiled at the expected tier.

## 10. Observing Compiler and Code Cache with JFR, `jcmd`, and Logs

### 10.1. Collecting Data Without Modifying Source Code

```bash
# Record JFR together with JVM compiler and GC statistics.
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:StartFlightRecording=filename=g1-jit.jfr,dumponexit=true,settings=profile \
     -XX:+CITime G1BarrierCompileDemo 2000000

# View event categories / recording summary:
jfr summary g1-jit.jfr
```

JFR includes events for compilation, compiler statistics, code cache, GC, and CPU. **By default some compilation events have thresholds**, so even `settings=profile` will not necessarily capture **every very fast method compilation**. For deep analysis, configure the recording settings for your specific JDK.

### 10.2. Inspecting a Running Process with `jcmd`

```bash
# Replace <pid> with the actual application PID, without literal < > brackets.
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codelist

# Dependent on JDK support; check first:
jcmd <pid> help Compiler.memory
jcmd <pid> Compiler.memory -H
```

Each command requires the target JVM to be running and proper attach/diagnostic permissions. `Compiler.codecache` shows code-cache layout and usage; `Compiler.queue` displays pending compilations; `Compiler.codelist` can produce large output. `Compiler.memory` is useful for inspecting compilation memory footprint if supported by your JVM; do not treat a raw number from it as “memory saved by the JEP.”

This is documentation syntax: in a **shell**, replace `<pid>` with a numeric PID such as `12345`. Do not run heavy unapproved diagnostic commands on heavily loaded production services.

### 10.3. GC Logging Differs from Compiler Logging

```bash
# GC information only:
java -XX:+UseG1GC -Xlog:gc* G1BarrierCompileDemo

# List supported tags when compiler logging is needed:
java -Xlog:help
```

GC logs report collections, pauses, heap/regions, phases, and causes—**they do not record how many pre/post-barriers C2 inserted**. If you need compiler traces, select log tags supported by `java -Xlog:help` on that JDK and limit verbosity so logging does not distort measurements.

Distinguish **JIT compile-time CPU** from **GC mutator overhead**: a JEP can make C2 faster while the application still spends runtime CPU executing required barriers. To separate the two effects, measure both compiler and application/GC profiles.

## 11. Evaluating Impact Scientifically

### 11.1. Avoiding Faulty JDK 23 vs. 24 Comparisons

An intuitive approach is running the application on **JDK 23** and **JDK 24**, then attributing every difference to JEP 475. **That is methodologically unsound:** two JDK releases differ across many compiler, GC, library, runtime, and code-generation changes.

Per JEP 475, the goal is to switch completely to late expansion; **early expansion is not retained as a public “legacy mode.”** Therefore, there is no supported product switch on JDK 27 to toggle JEP 475 on and off for a pure A/B test.

To establish causal proof at the VM implementation level, researchers must use controlled HotSpot builds isolating that change on identical CPU/OS setups and run thorough tests. For application engineering teams, better questions are:

- After **upgrading the JDK**, do p95/p99 latency, throughput, CPU, and memory meet SLAs?
- Did total **JIT compilation** time and memory increase or decrease abnormally?
- Do JFR/GC logs reveal any regressions?
- Are there interactions with GC, heap sizing, agents, AOT, compiler tiers, or native libraries?

### 11.2. Recommended Benchmark Matrix

| Phase | Workload | Key metrics | Variables to hold constant |
|---|---|---|---|
| **Cold start** | Process start through useful readiness. | Wall time, CPU, compile time, RSS. | Launcher, JDK vendor/flags, classpath, AOT/CDS, and host. |
| **Warm-up** | Early requests/iterations while many methods JIT-compile. | p50/p95/p99, compiler CPU, compilation count. | Traffic, thread count, rate, and cache state. |
| **Steady state** | Long enough run after warm-up completes. | Throughput, CPU/request, allocation rate, code cache. | GC, heap, CPU/NUMA, container limits. |
| **GC pressure** | Object graph with heavy reference updates, moderate heap. | GC pauses, mutator utilization, heap/RSS. | Live set, allocation rate, GC flags, and instrumentation. |
| **Correctness** | Tests covering reference stores, nulls, cross-region references, concurrent marking. | Correct results, no crashes/hangs/data corruption. | Test suite version and input data. |

Do not draw conclusions from a single run, an OS-cache-sensitive benchmark, or a couple of `-XX:+CITime` lines. Use multiple iterations, randomize condition order where appropriate, and report distributions and variance. Watch closely for container CPU throttling, where JIT compiler threads can contend with application threads.

### 11.3. Understanding C2 Compilation Memory Impact

C2 allocates IR/graph structures and native scratch memory during compilation. When barriers are not expanded early, fewer nodes typically reduce **temporary** compiler work and footprint. This can help the JVM handle load better during startup or while many hot methods compile concurrently.

However:

- **The Java heap** holds application objects; it does not shrink simply because C2 IR is smaller.
- **Metaspace** holds class metadata; distinct from compiler graphs.
- **Code cache** holds nmethods/stubs, which may change, though not proportionally to IR size.
- **Process RSS** sums many memory regions; compiler memory savings may be masked by other factors.

JEP 475 primarily targets **compilation** time and memory cost, not object-size reductions like **Compact Object Headers** or class-loading solutions like **AOT cache**.

## 12. Verifying G1 Barrier Correctness in Applications

Moving expansion later must preserve collector invariants. Even though application developers cannot verify every generated G1 instruction from source, they should maintain a solid regression suite when upgrading JDKs:

1. **Repeatedly overwriting old references** in a long-lived object graph: no required objects are lost.
2. **Assigning `null`, reassigning non-null, writing to arrays/reference fields**: exercising appropriate fast/slow paths.
3. **Objects spanning multiple generations/regions**: creating and retaining data across multiple GC cycles to verify remembered-set/root handling.
4. **Concurrent execution** across multiple threads with frequent reference updates; separate **application data races** from GC correctness.
5. **Testing multiple collector/heap options** when supported by the project; never assume G1 fits every SLA by default.
6. **Monitoring crash logs, deoptimizations, safepoints, and GC pauses** during canary rollouts.

**Avoid calling `System.gc()` in every benchmark iteration**: it distorts natural GC patterns and can completely alter compilation/collection rhythms. Use realistic workloads, sensible heaps, and observe the collector running naturally.

### 12.1. Inspecting Machine Code When Truly Needed

Runtime engineers can use suitable HotSpot builds, JITWatch, JMH `perfasm`, a disassembler such as `hsdis`, or CPU profilers to inspect generated assembly. Keep in mind:

- `javap -c` disassembles only **JVM bytecode** inside `.class` files; it **does not** show pre/post-barriers emitted by C2 **at runtime**.
- Machine-code disassembly typically requires tools outside the standard JDK, appropriate builds, and OS permissions.
- Opcodes, registers, and branch lengths depend on architecture and JDK; never write unit tests asserting a fixed machine-instruction sequence.
- Printing assembly or compiler traces adds heavy overhead and should not be enabled broadly in production.

One program can use **the exact same `.class` file** under G1 and ZGC yet produce **different machine code**, because barriers are a runtime/compiler decision. That is a fundamental distinction between Java bytecode and JIT-generated code.

## 13. Status on JDK 27 and Related Changes

**JEP 475 has been present since JDK 24.** Later JDK releases continue evolving the JVM on multiple fronts, so separate the source of each improvement:

| Capability | JEP / timing | Relationship to JEP 475 |
|---|---|---|
| **G1 Late Barrier Expansion** | JEP 475, JDK 24 | Optimizes **when C2 emits G1 barriers**, reducing IR/compilation overhead. |
| **Compact Object Headers** | JEP 450 experimental 24 → JEP 519 product 25 → JEP 534 default 27 | Reduces **object headers** on the heap; not the same JIT barrier mechanism. |
| **AOT Class Loading & Linking** | JEP 483, JDK 24 and later improvements | Uses caches to cut startup/class-loading/linking work; distinct from compiler barrier expansion. |
| **G1 default in all environments** | [JEP 523](https://openjdk.org/jeps/523), JDK 27 | JDK 27 **defaults to G1 even in small environments** that previously might have chosen Serial. Always verify active GC in benchmarks. |
| **Other G1 improvements** | Ongoing in newer JDKs | Can change card refinement, GC pauses, ergonomics, and barrier algorithms; do not attribute everything to JEP 475. |
| **Virtual threads and structured concurrency** | Virtual threads finalized in JDK 21; other APIs have their own statuses | Affect concurrency/workloads, not a toggle for late expansion. |

Because JDK 27 uses G1 by default across more environments, the set of applications benefiting from G1 optimizations may shift, yet **this introduces no new API** for developers to invoke barriers. In small containers, still measure heap, GC pauses, and CPU; G1 is not automatically the optimal collector for **every** workload.

### 13.1. Practical Configuration Guidelines

**Do:**

- Use a JDK supported by your project; verify the exact vendor/patch build.
- Pass `-XX:+UseG1GC` in benchmarks when you need to guarantee the same collector.
- Keep HotSpot defaults for late expansion; do not hunt for preview/legacy flags to “turn it on.”
- Measure JIT compiler cost using `CITime`, JFR, and controlled compiler diagnostics.
- Measure throughput/latency alongside GC logs; compare under equal CPU, heap, and workload.

**Do not:**

- Claim “JEP 475 makes applications 20% faster” simply because C2 overhead dropped 10–20% in early experiments.
- Switch to `-Xint` to try to prove compiler barriers are faster.
- Use `-XX:+UnlockExperimentalVMOptions` or `--enable-preview` to “enable JEP 475.”
- Disable G1 and measure ZGC/Serial as if it were the same Late Barrier Expansion experiment.
- Copy a JDK 24 assembly snippet and treat it as permanent truth for JDK 27.

## 14. Diagnosing Common False Conclusions

| Observation or claim | Accurate analysis | How to verify |
|---|---|---|
| “Fewer IR nodes means smaller bytecode.” | IR is internal to C2, **distinct from bytecode** in class files. | `javap -c` will not show barriers; inspect actual JIT/compiler output. |
| “Compiler is 20% faster so request latency is 20% faster.” | Compiler cost is only **part** of CPU/runtime, mainly during warm-up. | Measure startup, warm-up, steady-state, and p99 separately. |
| “Late expansion removes all G1 write barriers.” | Barriers **are still emitted** when the collector needs them; only expansion timing moved. | Review JEP 475, GC correctness, and platform assembly. |
| “Assigning null never has a barrier.” | The post-barrier may simplify, but the pre-barrier may still need the old reference. | Distinguish SATB/pre from card/post; test null assignments. |
| “JEP 475 shrinks the Java heap.” | Its primary goal is **C2 compilation cost**, not changing object layout directly. | Distinguish native compiler memory from Java heap and RSS. |
| “GC pauses dropped because C2 compiles faster.” | GC pauses depend on many other factors; these are separate metrics. | Compare JFR, GC phases, and compiler times independently. |
| “There is an official flag to toggle early/late for A/B testing.” | The JEP **does not keep early expansion** as a supported legacy mode. | Do not invent JVM flags; consult docs for your release. |
| “JDK 27 runs the same collector as JDK 24 in every container.” | JDK 27 uses **G1 by default everywhere** per JEP 523. | Verify `-XX:+UseG1GC` / GC logs on each run. |
| “JFR didn't record every compilation, so C2 didn't run.” | Event thresholds and profile settings can filter fast compilations. | Check JFR settings, `CITime`, and compiler diagnostics. |
| “A fast store loop proves barriers were elided.” | Stores may have been eliminated/deferred, cached in CPU, or GC barely triggered. | Ensure observable results, verify escape, and use real workloads/JMH. |
| “More assembly instructions on a newer JDK guarantees a regression.” | Consider hot vs. cold code and runtime CPU; instruction count is not the final metric. | Measure throughput, instruction/cache misses, and compiler memory. |
| “Does ZGC get the same 10–20% reduction?” | ZGC already used late expansion earlier; collector and compiler models differ. | Do not apply JEP 475 figures to ZGC. |
| “Compiling with `--release 24` enables late expansion.” | `--release` sets **language/API/bytecode targets**, while late expansion is **HotSpot runtime**. | Choose the actual JVM runtime, not just the `javac` target. |

## 15. Self-Assessment Exercises

### Exercise 1 — Distinguish Bytecode and Machine Code

Given `source.next = target`, why does `javap -c` not reveal G1 SATB/card barriers even though C2 later emits those instructions? Identify the three layers: Java source, JVM bytecode, and HotSpot C2 IR/machine code.

### Exercise 2 — Explain Compiler Cost

One reference write produces over 100 IR nodes under early barrier expansion. If a program has many writes, which C2 phases are affected? Distinguish total compilation cost from final machine-code byte count.

### Exercise 3 — Nullness and Pre/Post-Barriers

Given `node.next = null`, can you conclude all barriers disappear? Explain why the **pre-barrier** may still need to handle the old reference while parts of the post-barrier can be omitted.

### Exercise 4 — Benchmark with the Right Collector

Design a measurement table when upgrading an application from JDK 24 to 27: explicit G1, identical heap/CPU/workload, collecting `CITime`, JFR, GC logs, startup, and p99. Why can't “JDK 27 was faster” alone be used to credit JEP 475 for all gains?

### Exercise 5 — Interpreting `CompilationMXBean` Output

In `G1BarrierCompileDemo`, if `compilerMillisDelta=0` while the timed loop runs millions of iterations, what could be happening? Hint: key methods may already have compiled during warm-up, remaining compile time may be below timer resolution, or the JVM may not account for it as expected.

### Exercise 6 — Optimizing Code Placement

Explain why placing cold code in **stubs** can improve instruction-cache locality for the fast path, while also explaining why **total code cache** is not guaranteed to shrink.

### Exercise 7 — Verifying Correctness

Write a scenario updating a live object graph across multiple G1 collections, including null writes, non-null writes, and cross-region references. Which application invariants and JVM/GC signals should you verify?

### Exercise 8 — Operational Decision

A Java 27 service has good throughput but high startup CPU. Should you search for a flag to “enable JEP 475”? Hint: the mechanism is already in HotSpot; profile compilation, framework/AOT startup, class loading, GC, and I/O before changing JVM flags.

## 16. Conclusion: How to Apply This Knowledge

**JEP 475 is a HotSpot C2/G1 enhancement built in since JDK 24.** It keeps barriers abstract across most of the optimization pipeline and emits concrete code at code emission. By keeping full barrier logic out of early IR, C2 can reduce compilation time and memory while the code generator still enforces memory-ordering, safepoint, and GC-correctness constraints.

Optimization capability **is not lost**: facts like “newly allocated object,” nullness, compressed references, and fast/slow path separation can still be leveraged during code emission. However, **actual runtime impact** depends on methods, compiler behavior, GC, CPU architecture, and JDK build; never convert C2 savings percentages directly into application speedup claims.

On **JDK 27**, G1 is the default GC across all environments per JEP 523, and late expansion is a standard HotSpot implementation detail needing no preview or experimental switch. When upgrading, verify **the actual runtime**: `-XX:+UseG1GC` for explicit GC control, `-XX:+CITime`/JFR to observe compilation, compiler/code-cache diagnostics when needed, and load tests plus GC logs to protect SLAs. Keep JEP 475 distinct from independent changes such as AOT caching, Compact Object Headers, and subsequent barrier/GC optimizations.

## 17. Official Documentation and Further Reading

1. [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475) — goals, C2 pipeline, late-expansion design, optimizations, and evaluation approach.
2. [Oracle Java SE 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 475 integration in Java 24.
3. [Oracle JDK 24 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — JEP 475's place among JDK 24 runtime/GC improvements.
4. [Inside.java — When Should a Compiler Expand Garbage Collection Barriers?](https://inside.java/2024/02/16/when-should-a-compiler-expand-gc-barriers/) — C2 engineer analysis of IR bloat and the compile-time vs. code-quality trade-off.
5. [Inside.java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/) — discussion of observed JEP 475 compile-time and memory gains.
6. [OpenJDK — JDK-8322295](https://bugs.openjdk.org/browse/JDK-8322295) — JEP 475 implementation issue and technical change history.
7. [Oracle JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — current region, card, remembered-set model, and GC phases.
8. [Oracle JDK 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — operational/GC metrics to measure independently of the compiler.
9. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27 default GC change.
10. [Inside.java — Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/) — context on runtime improvements and benchmarks in JDK 27.
11. [Oracle JDK 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseG1GC`, `-Xlog:gc*`, `-Xint/-Xcomp` modes, and logging.
12. [Oracle JDK 27 — `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `Compiler.codecache`, `Compiler.queue`, `Compiler.memory`, and diagnostic commands.
13. [Java SE 27 — `CompilationMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/CompilationMXBean.html) — approximate compilation time and comparison caveats.
14. [Oracle JDK 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder.html) — observing compilation, CPU, GC, and JVM events.
15. [OpenJDK — JEP 304: Garbage Collector Interface](https://openjdk.org/jeps/304) — technical foundation for understanding the interface between GC barriers and compiler backends.

> **Verification scope:** All illustrative IR/instruction counts and overhead-reduction estimates come from JEP 475 design/evaluation documents and are **not immutable specs of HotSpot JDK 27**. The code snippets and commands teach how to inspect behavior; the STEP 4 authoring step did not include running benchmarks on learners' machines or a STEP 6 specialist Content QA pass.
