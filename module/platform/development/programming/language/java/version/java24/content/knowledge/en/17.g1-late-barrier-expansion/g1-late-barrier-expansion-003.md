# Barrier Expansion Timing in the C2 Pipeline Before and After the Change

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Optimizing G1 Barriers.
>
> **Objectives:** pinpoint exactly where C2 expands GC barriers before JDK 24 and from JDK 24 onward; explain why deferring expansion until *code emission* lowers compilation cost while preserving G1 semantics; distinguish compiler optimizations from GC pause time and application performance; and learn how to measure, test, and operate on modern JDKs.

**Feature status (November 29, 2026):** **JEP 475 — Late Barrier Expansion for G1** was integrated into **JDK 24** as a **HotSpot/C2 implementation change**, not a preview API, incubator feature, or new Java syntax. This mechanism remains relevant on JDK 25–27. Normal applications **do not need source changes, `--enable-preview`, or any flag to “enable JEP 475.”** Discussions of *early expansion* are included only to understand the **pre-change** pipeline, not as instructions for reconfiguring modern JVMs.

**Key takeaway:** “Barrier expansion” here means **turning an abstract GC barrier operation into the machine instructions that implement the barrier**; it does not mean “expanding the heap,” it is not `synchronized`, and it is not a **GC pause**. JEP 475 shifts work inside the **C2 JIT compiler optimization pipeline**; it does not remove G1 write barriers or alter Java memory synchronization.

## 1. Why Does G1 Need Barriers?

The HotSpot **G1 (Garbage-First Garbage Collector)** manages the heap in **regions** and performs marking/collection concurrently with the running program. To track critical reference updates made by the application, the collector must cooperate with running code (*mutators*). **GC barriers** are extra code sequences around certain memory reads/writes that maintain metadata required by the GC.

A completely ordinary Java example:

```java
class Node {
    Node next;
}

static void link(Node head, Node tail) {
    head.next = tail;
}
```

The statement `head.next = tail` is a **reference store**: updating a reference in an object field. Under G1, the machine code executing this store may need extra logic to update marking state or remembered sets. **Not every store executes full barrier code**, as the JVM uses fast paths and exclusion conditions.

### 1.1. G1 Pre-Barriers and Post-Barriers

| Component | Logical position | Primary purpose | Notes |
| --- | --- | --- | --- |
| **Pre-write barrier** (SATB) | Before the old reference value is overwritten | Supports *Snapshot-At-The-Beginning* during concurrent marking: preserves necessary information about the old reference | Only does required work when relevant marking is active; has a fast path |
| **Post-write barrier** | After writing the new reference | Updates cross-region / remembered-set tracking via card marking and related metadata | Can be omitted/simplified when the value is known null, no cross-region tracking is needed, etc. |

Conceptual semantic model, **not actual assembly or the complete G1 algorithm**:

```text
oldReference = object.field
       │
       ├── [G1 pre-barrier if needed]
       │       └── record old reference info for concurrent marking
       │
object.field = newReference       ← Java reference store
       │
       └── [G1 post-barrier if needed]
               └── card / remembered-set information for G1
```

**Barriers must never be removed simply to reduce runtime.** G1 relies on metadata invariants for marking and reference tracking. Any compiler optimization permitted to *elide a genuinely unnecessary barrier* or *select a fast path* must prove semantic equivalence; that is HotSpot's responsibility, not a trick for application code.

### 1.2. Distinguishing GC Barriers from Other “Barriers”

- **GC barrier**: maintains collector metadata around heap accesses.
- **Memory fence / memory-order barrier**: enforces memory ordering or visibility constraints per CPU architecture and the Java Memory Model.
- **Synchronization barrier / `synchronized`**: locking and coordination between threads.
- **Safepoint**: a point where the JVM can perform operations requiring thread coordination.

These can interact in machine code, but they are **not the same concept**. JEP 475 concerns **G1 GC barriers in C2**, not the removal of Java memory fences or monitor locks.

## 2. Role of the C2 Compiler in HotSpot

At runtime, a Java method may be executed by the **interpreter**, compiled at an initial JIT tier such as **C1**, and then compiled/optimized by **C2** when appropriate. **C2** is HotSpot's optimizing JIT compiler; it does not run on every method, and not every bytecode execution goes through C2.

Simplified model of the C2 pipeline:

```text
Java bytecode
      │
      ▼
Parse bytecode → IR (Intermediate Representation, graph form)
      │
      ▼
Platform-independent analyses + optimizations
(inlining, type reasoning, loop transforms, escape analysis, ...)
      │
      ▼
Instruction selection / architecture matching
      │
      ▼
Instruction scheduling and register allocation
      │
      ▼
Code emission: generate machine code (x64, AArch64, ...)
      │
      ▼
JIT-compiled method executed by the JVM
```

This is a **conceptual diagram**, not an exhaustive list of every C2 phase or every scheduling and safepoint detail. The purpose is to pinpoint **where barrier information becomes a concrete instruction sequence**.

### 2.1. Graph-Based IR and the Cost of Early Expansion

C2 uses a **sea-of-nodes** IR: a graph representing data and control dependencies, enabling joint optimization across operations. This works well for application logic, but at a cost: **more IR nodes mean more work for analysis, transformation, scheduling, and register allocation**.

Under the old design, a single reference store could add a large amount of IR for G1 barriers. Findings from pre-implementation research by the JEP authors show that **a single G1 write barrier can expand into over 100 IR operations and result in roughly 50 x64 instructions**. This is an example of barrier complexity, **not a fixed quota for every store or every platform**.

## 3. **Before JDK 24:** Early Barrier Expansion When Building C2 IR

In the old design, as soon as bytecode was parsed and IR was constructed for heap accesses, C2 **expanded G1 barriers into concrete control/data nodes** inside the IR graph. Both application logic and barrier details traveled together through most of the C2 pipeline.

```text
                    EARLY EXPANSION — before JDK 24
Java bytecode
      │
      ▼
Parse / build IR
      ├── application load/store nodes
      └── G1 barrier expansion RIGHT HERE
                  │
                  └── pre/post barriers become many IR nodes
      │
      ▼
Large IR: app nodes + expanded barrier nodes
      │
      ▼
C2 platform-independent optimizations
      │
      ▼
Instruction selection / scheduling / register allocation
      │
      ▼
Code emission → machine code for app + G1 barrier
```

**Theoretical benefits of early expansion:**

1. The compiler sees barrier details just like other IR operations, giving general optimizers a chance to simplify them.
2. A platform-independent barrier representation can share much of the optimization pipeline.

**Practical issues for G1:**

- The IR suffers **bloat** from branches, memory operations, and card/SATB update logic.
- C2 must optimize, track dependencies, schedule, and allocate registers for many barrier nodes even though many barrier paths rarely execute.
- GC logic is tightly coupled to C2 internals, making barrier algorithm changes harder to maintain and verify.
- Preserving exact **relative ordering among memory accesses, safepoints, and barriers** is complex when the compiler freely transforms and schedules nodes.

**Note:** early expansion does not necessarily produce slow machine code; seeing detailed IR can even eliminate redundant operations. For G1, however, the additional optimization payoff **did not outweigh** the added complexity and compilation cost.

### 3.1. The Cost Is Not Just in the Final Machine Code

If parsing turns one barrier into a hundred IR nodes, every downstream phase must carry a larger graph even if the final output resembles hand-written assembly. That is a **JIT compile-time cost**, consuming compilation-thread CPU and memory and potentially affecting application startup/warm-up.

**Do not confuse “slower compilation” with “longer GC pauses.”** A GC pause is time spent collecting and managing the heap; compile-time overhead is resources consumed by the **C2 compiler**. Both can affect the same application, but they must be measured separately.

## 4. **From JDK 24 Onward:** Keep Barriers Abstract and Expand Only at Code Emission

**JEP 475** shifts G1 barrier expansion to the **final machine-code generation stage**. C2 no longer has to materialize all barrier details as large clusters of IR nodes during parsing.

```text
                   LATE EXPANSION — JDK 24+
Java bytecode
      │
      ▼
Parse / build IR
      ├── application memory-access nodes
      └── attach required BARRIER METADATA to access node
          (full pre/post barrier nodes not yet generated)
      │
      ▼
More compact IR → platform-independent analysis / optimization
      │
      ▼
Instruction selection
      └── memory access with appropriate GC/platform hints;
          prepare temp register info/needs for barrier
      │
      ▼
Instruction scheduling / register allocation
      │
      ▼
Code emission
      ├── emit memory instruction
      └── expand G1 pre/post barrier into machine code here
          (reusing platform-specific assembler/stubs as needed)
      │
      ▼
JIT-compiled method with GC semantics equivalent to the old design
```

> **Important timing nuance:** “late” does not simply mean “after the code runs” or “just slightly after the optimizer.” In JEP 475's design, **code emission** is the point where metadata-bearing memory operations are turned into machine instructions together with G1 barriers; instruction selection and register reservation are already prepared earlier. Never say the compiler “forgets about barriers until after register allocation”; it **knows what the barrier will need**, while deferring emission of the detailed instruction sequence.

### 4.1. Three Technical Steps per JEP 475

1. **Parse bytecode and attach metadata.** Memory accesses carry enough metadata to determine which barriers must be emitted later. Those details are **not exposed** as a large graph to general optimizers.
2. **Instruction selection.** Memory accesses become platform/collector-appropriate instructions; barriers remain largely **implicit**, though the compiler can attach auxiliary hints or reserve temporary registers so the register allocator preserves required scratch resources.
3. **Code emission.** The generator emits the memory instruction and **the actual barrier code** based on metadata. HotSpot reuses assembler-level barrier implementations already used by the interpreter, along with **assembler stubs** for runtime calls when needed.

This design cleanly separates responsibilities:

| Component | Primary concern |
| --- | --- |
| C2 optimizer | Program logic, dependencies, and high-value optimizations |
| Metadata on memory access | Which barrier is needed / which conditions have already been proven |
| Instruction selection & register allocation | Selecting instructions and reserving registers needed for barriers |
| GC-specific assembler / code emission | Implementing barriers accurately for G1 and the target CPU/OS |

This does not mean every CPU architecture emits the same assembly sequence. Platform specifics are handled at the code-emission layer, where HotSpot already has extensive interpreter support.

### 4.2. What Does Not Change After JEP 475

- G1 **still requires** pre/post write barriers to maintain required tracking data.
- Java code `holder.ref = value` keeps the exact same semantics; **there is no new syntax**.
- C2 can still eliminate stores/barriers **when proven safe**.
- The interpreter and C1 retain their own barrier mechanisms; JEP 475 primarily changes **C2 G1 barrier generation**.
- Not every workload runs hot through C2 or performs enough reference stores to show dramatic gains.
- Ordering constraints among stores, barriers, and safepoints **must be preserved**.

## 5. Direct Comparison of the Two Expansion Points

| Criterion | Before JDK 24: early expansion | From JDK 24: late expansion |
| --- | --- | --- |
| **Point of full expansion** | When parsing bytecode into C2 IR | **At code emission** |
| **Intermediate representation** | IR contains app nodes plus many barrier nodes | Memory accesses carry metadata; barriers stay abstract |
| **What does the general optimizer see?** | Can analyze barrier nodes in detail | Optimizes mainly the app graph without a huge barrier graph |
| **Instruction selection** | Selects instructions for the entire expanded barrier graph | Selects appropriate memory instructions and prepares barrier resources |
| **Register allocation** | Bears the cost of many barrier nodes/branches | Reserves required registers; does not carry the full barrier graph |
| **Final code generation** | Encodes the graph already containing barriers | Expands barrier assembly **in the final step** |
| **Compile-time / IR-size burden** | Higher when many reference stores exist | Typically lower thanks to a leaner graph |
| **Generic barrier IR optimization** | Higher in theory | Reduced; relies on metadata and targeted optimizations |
| **Barrier ordering control** | More complex across transformations/scheduling | Easier to uphold invariants at code emission |
| **Architecture dependence** | Intermediate IR logic relatively portable | Barrier assembly is partly platform-specific, reusing existing code |
| **Requires Java code changes?** | No | **No** |
| **G1 correctness** | Mandatory | **Still mandatory and equivalent** |

### 5.1. *Possible* Expansion Points That JEP 475 Did Not Choose

In compiler design, expansion could hypothetically be placed:

- After **platform-independent optimizations** but before instruction matching.
- After **instruction scheduling** but before **register allocation**.
- After **register allocation** but before **code emission**.
- Directly at **code emission**.

JEP 475 chose **code emission** to minimize C2 overhead and reduce how deeply G1 maintainers must touch C2 internals. Never describe any of the intermediate positions above as “how JDK 24 does it” merely because they are also broadly called “late.”

## 6. How Does C2 Still Generate Good Code Without Early IR Expansion?

Lowering compile cost can trade off against **the optimizer not seeing every barrier instruction**. Thus, the new design needs cheaper ways to exploit facts. JEP 475 identifies several **optimization opportunities**; these are conditional design and implementation techniques, **not an invariant promise that every pattern at runtime optimizes identically across all JDKs**.

### 6.1. Stores to Newly Allocated Objects

```java
static Node makeNode(Node next) {
    Node n = new Node();
    n.next = next;
    return n;
}
```

If C2 proves a store targets a newly allocated object and **no intervening safepoint violates the optimization conditions**, some barrier work may be unnecessary. Previously, barrier elision could happen via specific IR optimizations; in the late-expansion model, the compiler can record that proof in **metadata** so code emission omits the unnecessary barrier logic.

**Do not assume every store in a constructor or to a new object skips barriers.** If there is a safepoint, escape, a different store pattern, or an unproven path, the JVM must preserve safety checks.

### 6.2. Leveraging `null` and Type Information

```java
static void clear(Node node) {
    node.next = null;
}
```

When the new value is **provably null**, certain post-barrier checks simplify. Similarly, if C2 proves the new value is **provably non-null**, the generator can skip certain checks. Metadata carries these proven facts without exploding full barrier nodes for the optimizer to re-analyze.

**Note:** a post-barrier may be simplified when writing `null`, but the **SATB pre-barrier may still matter** under concurrent marking because an old reference is being overwritten. Never conclude from `node.next = null` that **all barriers vanish**.

### 6.3. Compressed Object References

In JVM configurations using **compressed object pointers**, how a reference is represented in the heap and what representation a barrier needs can differ. Early expansion allowed the compiler to jointly optimize **compress/decompress** operations. Late expansion must carry information indicating that the store already compressed the reference, avoiding emitting a redundant decompression.

This is a **compiler/runtime optimization**, not a reason for applications to alter Java reference types. Flags for object-pointer compression also vary by JDK and heap size; do not instruct users to toggle internal flags merely to “test JEP 475.”

### 6.4. Hot Path and Slow Path

Many heap accesses only need a quick check showing the barrier has no extra work to do. Cases requiring GC notification or complex structure updates can branch to a **slow path / stub** outside the hot path, keeping the common path compact.

Reusing existing HotSpot assembler stubs and barrier helpers is key: late expansion **avoids rewriting all barriers from scratch** in C2 IR for every CPU.

## 7. Ordering of Memory Accesses, Safepoints, and Barriers Is a Mandatory Invariant

Suppose the JVM must record the **old** reference before a reference store updates a field. If the optimizer moved the pre-barrier **after** the store, or broke its relationship to a safepoint, concurrent marking could record wrong data. Likewise, the post-barrier must reflect the **new** reference properly for remembered sets.

```text
Required logical order (illustrative):
     read/record old ref for pre-barrier if needed
                         │
                 reference store
                         │
     new ref info for post-barrier if needed
```

With early expansion, numerous nodes and control-flow edges had to maintain ordering constraints through optimization and scheduling passes. Under late expansion, code emission emits the barrier sequence **around the memory instruction** according to the GC and platform contract, reducing a whole class of fragile maintenance issues.

This is a **HotSpot correctness goal**, not permission for developers to drop `volatile`, locks, or happens-before synchronization in Java code. **G1 barriers do not replace the Java Memory Model.**

## 8. Performance Gains: Understanding the Right Denominator

JEP 475 cites pre-implementation experiments: **early barrier expansion added roughly 10–20% to C2 execution cost depending on the workload**; research illustrations noted that barrier IR could represent a substantial share of compilation time. An Inside Java analysis of JDK 24 reported **notable reductions in C2 compilation time and memory overhead**, aiding startup and warm-up.

**Do not misinterpret this as “Java 24 runs applications 10–20% faster”** or “GC pauses drop by 20%.” The denominator here is **C2 compilation work**, not total process CPU, server throughput, or wall-clock request latency.

| Metric | Can JEP 475 affect it? | Interpretation |
| --- | --- | --- |
| **C2 compilation CPU time** | **Yes**, primary goal | Fewer nodes / less barrier optimization work |
| **C2 compilation memory** | **Yes** | IR / scratch allocations can drop |
| **Application startup / warm-up** | **Potentially** | Compilation consumes fewer resources during warm-up |
| **Peak throughput** | Can vary with final machine-code quality | No guarantee it always increases |
| **GC pause p95/p99** | Governed by many other factors | This JEP is not defined as a pause-time tuner |
| **Young/old GC frequency** | Depends on allocation / heap / config | Cannot be inferred directly from expansion timing |
| **Compiled code size** | May change | Goal is preserving quality; must be measured |
| **G1 performance in non-C2 code** | Not a direct core target | Interpreter and C1 have separate barrier paths |

### 8.1. When Is an Effect More Likely to Be Visible?

Compile-time impact is easier to observe when:

- Many hot methods contain **reference stores** and are optimized by C2.
- Workloads involve **frequent restarts, short-lived build/test JVMs**, or large codebases requiring extensive JIT warm-up.
- C2 compiler threads compete for CPU with application threads in small containers.
- Code performs many object updates, reference-array writes, or graph mutations.

Impact may be **negligible** when the application mostly waits on network/databases, hot paths are already long warmed up, little C2 compilation occurs, or the JIT compiles only a small set of methods. All conclusions must rely on **testing the same workload and JDK builds**.

## 9. Practice: A Java Workload with Reference Stores

The following example **uses no preview APIs** and does not try to “control barriers” from Java. Its purpose is to perform observable reference stores in a program so you can inspect **compilation/GC** across different JDKs.

```java
public class BarrierPipelineDemo {
    static final int SIZE = 8_192;

    static final class Box {
        Object value;
    }

    // Retain a reference in a static volatile field so arrays do not stay purely local.
    static volatile Box[] retained;

    static long exercise(int rounds) {
        Box[] boxes = new Box[SIZE];
        Object[] pool = new Object[SIZE];

        for (int i = 0; i < SIZE; i++) {
            boxes[i] = new Box();
            pool[i] = new Object();
        }

        for (int r = 0; r < rounds; r++) {
            for (int i = 0; i < SIZE; i++) {
                // Include both non-null and null reference stores to exercise multiple paths.
                Object next = (((r + i) & 7) == 0)
                        ? null
                        : pool[(r + i) & (SIZE - 1)];
                boxes[i].value = next;
            }
        }

        retained = boxes;
        long notNull = 0;
        for (Box box : boxes) {
            if (box.value != null) {
                notNull++;
            }
        }
        return notNull;
    }

    public static void main(String[] args) {
        int rounds = args.length == 0
                ? 500
                : Integer.parseInt(args[0]);
        System.out.println("notNull=" + exercise(rounds));
    }
}
```

If `rounds` is positive and `SIZE` is divisible by 8, the `non-null` count after the final round is **7/8 × 8192 = 7168**. This checks **output correctness**, not proof of which barriers were emitted. Whether C2 optimizes out a particular store or which compiler tier runs a method is decided by HotSpot at runtime.

### 9.1. Compile to a Stable Target to Run Across Multiple JDKs

```bash
# Use JDK compiler 24 or newer, targeting Java 21 for runtime comparisons.
javac --release 21 BarrierPipelineDemo.java
```

The exact same `BarrierPipelineDemo.class` (class file version 65.0) can run on compatible JDK 21, 23, 24, 25, or 27 builds. For comparisons, run **the exact same Java class file** and hold heap, CPU limits, and workload constant so source/API differences do not introduce noise.

### 9.2. Running on JDK 24+ Explicitly with G1

```bash
# Assuming PATH points to JDK 24 or newer.
java --version
java -XX:+UseG1GC -Xms512m -Xmx512m -XX:+CITime \
     BarrierPipelineDemo 500
```

`-XX:+CITime` is a HotSpot diagnostic flag for viewing total compilation time. It **does not** count pre/post barriers individually, and a single run cannot establish a valid comparison. `-XX:+UseG1GC` ensures G1 is tested rather than relying on defaults that may vary across releases or environments.

Add GC logging if needed:

```bash
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     BarrierPipelineDemo 500
```

**GC logs do not report “barrier expanded early/late,”** and GC count does not tell you C2 time. Use GC logs to verify whether GC activity skews the benchmark, and check compiler metrics separately.

### 9.3. Observing Compilation with JFR

Another approach is recording with **Java Flight Recorder** (JFR):

```bash
java -XX:+UseG1GC \
     -XX:StartFlightRecording=filename=compiler.jfr,settings=profile,dumponexit=true \
     BarrierPipelineDemo 500

jfr print --events jdk.Compilation compiler.jfr
```

Whether events appear and how detailed they are depends on configuration, JDK build, and workload duration. You may need to lengthen the run or tune JFR settings. Never interpret **an absence of events** as “C2 did not run” or “JEP 475 is inactive.”

### 9.4. Deep Analysis for HotSpot Developers

Verifying exact **machine-code placement** of barriers requires appropriate diagnostic tools and privileges:

- `-XX:+PrintCompilation` shows which methods the JVM compiles, **not** individual GC barriers.
- `-XX:+UnlockDiagnosticVMOptions -XX:+PrintAssembly` requires an appropriate disassembler (`hsdis` on many builds); output can be huge and depends on CPU/JDK.
- Compiler IR dumps, IGV, assembly dumps, or **OpenJDK debug builds** can help study metadata, register usage, and stub calls. These are JVM development/internal tools, not requirements for production applications.

**There is no standard Java API** to tell C2 to “expand barriers during bytecode parsing” on JDK 24+ to recreate the old design. JEP 475 intentionally does not keep **early expansion as a legacy execution mode**.

## 10. Requirements for a Fair JDK 23 vs. JDK 24 Comparison

Separate comparisons into two distinct categories:

**A. Pipeline structure comparison (JVM architecture / academic)**

- JDK 23 predates JEP 475; JDK 24 includes JEP 475.
- Use compatible OpenJDK/HotSpot builds for the OS/CPU, enable G1, and inspect compilation/assembly where tools are available.
- Expect **where code expansion happens** to differ; do not expect identical assembly instructions or identical total code size.
- Do not reuse old internal G1 code snippets as a developer “API.”

**B. Performance comparison (production / engineering)**

- Keep the same request/data set, warm-up iterations, heap size, CPU quota, iteration count, I/O load, and compatible JDK vendor/architecture.
- Measure **C2 compile CPU/time and memory**, **startup-to-ready**, **warm-up throughput**, **p95/p99 request latency**, **GC pauses**, and **total CPU** separately.
- JDK 24 contains many changes beyond JEP 475 (AOT class loading/linking, virtual-thread improvements, String intrinsics, GC/runtime), so **never attribute the entire difference to one JEP**.
- Causal isolation requires controlled HotSpot builds or controlled compiler baselines; do not infer from “JDK 24 beat JDK 23” that 100% of the difference came from barrier expansion.

### 10.1. Common Invalid Performance Claims

```text
WRONG: "C2 had 20% overhead before, so throughput increases 20% after JEP 475."
WRONG: "GC logs show fewer pauses, proving late barrier expansion made G1 scan faster."
WRONG: "PrintCompilation didn't list a method, so the JVM skipped GC barriers."
WRONG: "G1 is default, so I don't need to verify the collector when benchmarking."
```

Replace them with qualified statements: “On this specific workload and JVM build, **C2 compilation** changed by X% and startup-to-ready changed by Y%, while peak throughput/GC pauses changed by Z; further isolated analysis is needed to determine JEP 475's contribution.”

## 11. Status in Newer JDKs: Avoiding Outdated Reasoning

| JDK release | Direct relevance to this lesson | Recommendation |
| --- | --- | --- |
| **JDK 21–23** | Predates JEP 475; C2/G1 expanded barriers earlier | Use only as a **historical baseline**, not as a default target for new code merely to keep early expansion |
| **JDK 24** | **JEP 475 delivered**; late expansion at code emission | Built into HotSpot; no preview or separate config needed |
| **JDK 25–26** | Inherits the C2/G1 change; adds other runtime/GC improvements | Measure against the exact target JDK and its documentation |
| **JDK 27** | **JEP 523: G1 is the default in all HotSpot environments**, including constrained environments that previously selected Serial GC | Verify the active collector explicitly; JEP 523 is **distinct from** JEP 475, not an “activation” of late barrier expansion |

When selecting a JDK for deployment, prioritize supported releases with security patches matching organizational policy. **JDK 24 is a non-LTS release** and may no longer be maintained by your vendor; this lesson explains an improvement **carried forward into newer JDKs**, not a reason to stay on JDK 24 just for this feature.

When running across releases with different default collector rules, select G1 **explicitly** with `-XX:+UseG1GC` in benchmarks and record the exact JVM build. Never assume every Java runtime uses C2 (for example, minimal builds or non-HotSpot JVMs have different pipelines).

## 12. Technical Checklist Before Concluding an Optimization Helps

1. **Right scope?** Are you analyzing **G1 + C2 JIT** rather than the interpreter, C1, ZGC, or Java memory fences?
2. **Right expansion point?** Early = bytecode parsing into IR; late = **code emission**, after C2 preserves metadata, matches instructions, and reserves registers.
3. **GC invariants intact?** Pre/post barriers, ordering, safepoints, and card/remembered-set updates are not assumed “removed.”
4. **Right denominator?** The early study's 10–20% refers to **C2 overhead**, not the entire system.
5. **Enough C2 activity?** Are methods actually hot with reference stores, or is the workload mostly waiting on I/O?
6. **Comparable JDKs?** Are Java version/vendor, OS/arch, heap, CPU quota, flags, GC, and JIT settings recorded?
7. **Functional correctness verified?** Concurrent workloads, object-graph mutations, null/new objects, and long-running stress tests pass cleanly?
8. **Compiler cost measured separately?** Using `CITime`, JFR compilation events, or an appropriate profiler rather than GC logs alone.
9. **Application quality measured too?** Startup, warm-up, latency, throughput, code-cache usage, and memory footprint.
10. **Enough runs and valid baseline?** Eliminating bias from warm-up, compilation tiers, filesystem caches, GC layout, and unrelated JDK changes.

## 13. Exercises and Self-Check Questions

### Exercise 1 — Locate Both Expansion Points

Draw two pipelines on paper: one **before JDK 24** and one **from JDK 24**, marking where barrier logic becomes detailed IR and where it becomes machine instructions. Identify which parts pass through platform-independent optimizations and register allocation.

### Exercise 2 — Explain Compiler IR Bloat

Why can a single reference store cause the C2 graph to grow dramatically under early expansion? Distinguish **100+ IR nodes in a research example** from **the actual CPU instructions executed per reference store**.

### Exercise 3 — GC Semantic Correctness

For `node.next = null`, explain why the post-barrier can be simplified while the pre-barrier may still need to record the old value under relevant concurrent marking conditions. Why can't all barriers be removed just because the new value is `null`?

### Exercise 4 — Instruction Ordering Risks

Give one bug that can occur if a pre-barrier is moved **after the store** or a safepoint is misplaced relative to a barrier. Explain why late code emission makes maintaining these invariants easier for the JVM.

### Exercise 5 — Experiment with `BarrierPipelineDemo`

Compile with `--release 21` and run on at least one JDK 23 and one JDK 24+ build using `-XX:+UseG1GC`. Record `CITime`, GC logs, and the `notNull=7168` output (for positive rounds). Do not claim this proves an exact count of elided barriers.

### Exercise 6 — Interpret Metrics

A benchmark shows **C2 compilation CPU time** dropped 15% while **throughput** stayed nearly flat. Does this contradict JEP 475? Why might a long-running application see modest steady-state impact?

### Exercise 7 — JDK 27 Changes

A small container service previously set no GC flag and sometimes selected Serial GC. When upgraded to JDK 27 it defaults to G1 under JEP 523. What must change in the benchmark for a fair comparison with the previous release? Why does this **not** change the late-expansion point described by JEP 475?

### Exercise 8 — Operational Decision

If a service is mostly waiting on a database and shows no C2 compilation bottleneck, should you rewrite Java code to “leverage late barrier expansion”? List more valuable measurements to take before optimizing.

## 14. Official Sources and Further Reading

- [OpenJDK JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475): design, goals/non-goals, expansion-point comparison, the three execution steps across IR/matching/code emission, optimization opportunities, and testing.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): JEP 475 is a standard runtime/HotSpot enhancement in Java 24, not a preview API.
- [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): records JEP 475 in the JDK 24 release.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): impact on C2 compilation time and memory, distinct from other GC/runtime enhancements.
- [Roberto Castañeda Lozano — When should a compiler expand garbage collection barriers?](https://robcasloz.github.io/blog/2024/02/14/when-should-a-compiler-expand-garbage-collection-barriers.html): explains IR bloat and late-expansion benefits/trade-offs; written by a JEP co-author.
- [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `UseG1GC`, `CITime`, `PrintCompilation`, `PrintAssembly`, and compilation logging flags.
- [Oracle JDK 24 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector.html): G1 principles, regions, concurrent marking, and what to measure.
- [OpenJDK JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) and [Inside Java — JDK 27 Performance Improvements](https://inside.java/2026/09/28/performance-update-jdk27/): G1 default update in JDK 27, **independent** of JEP 475.

**Conclusion:** prior to JDK 24, C2 **expanded G1 barriers immediately when parsing bytecode**, sending many barrier IR nodes through the entire pipeline. From JDK 24 onward, C2 **keeps barrier information as metadata** through optimization and matching, reserves needed resources, and **emits barrier machine code only at code emission**. This is an improvement in **C2 cost and maintainability**, while preserving G1 correctness. Use a maintained runtime, run controlled benchmarks, and distinguish compiler-time savings from GC pauses and real application throughput.
