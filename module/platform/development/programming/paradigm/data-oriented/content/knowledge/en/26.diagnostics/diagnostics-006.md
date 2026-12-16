# Observing Cache Misses, Branches, and Bandwidth When Tools Support It

In the **Diagnostics** chapter of the **DATA_ORIENTED_PROGRAMMING** module, improving data representation should not stop at hand-waving claims like "contiguous arrays are faster than objects" or "removing `if` avoids branch misses." Data-Oriented Programming (DOP) emphasizes clear data contracts, separating processing from storage models, and reducing hard-to-control mutable state. Data-Oriented Design (DOD) adds focus on **memory layout, locality, ECS, batch processing, and SIMD**. Yet to know what actually limits performance, you must **measure** those phenomena on the target workload.

A kernel scanning one million entities might run slow due to scattered memory reads, poor branch prediction, inter-worker contention, or simply too many arithmetic instructions. Switching AoS to SoA can cut runtime even when reported cache misses do not fall; turning an `if` branch into a mask multiplication can lower branch misses while increasing bytes read. No single counter determines the cause.

This lesson explains how to **observe cache misses, branch behavior, and memory bandwidth when hardware, OS, permissions, and tools permit**. On machines lacking hardware performance counters (PMU) or access to them, you can still test hypotheses via runtime measurements, working-set sweeps, controlled experiments, and software profilers — while **explicitly stating inference limits** rather than presenting estimates as measured hardware counters.

**Goals:** understand what counters show and do not show; design comparable workloads and baselines; use Linux `perf` cautiously; know tool options across JVM/Windows/macOS; write a Java 17 experiment for AoS–SoA and branchy/branch-reduced masks; analyze cache misses, IPC, branch-miss rate, MPKI, and bandwidth; separate compute bottlenecks from data-movement bottlenecks; and avoid false conclusions from microbenchmarks.

## 1. Three Diagnostic Question Groups

| Group | Practical question | Inspectable signals | What not to infer immediately |
|---|---|---|---|
| **Cache & memory access** | Is the CPU stalling for data? | Cache hits/misses by level, stalls, latency, working set | "High misses" definitely caused the slowdown |
| **Branches & control flow** | Is the CPU mispredicting execution paths often? | Branch instructions, branch-misses, mask distribution | Having `if` means high misprediction |
| **Bandwidth** | Are we hitting byte-transfer ceilings? | Memory-controller read/write traffic, stream benchmarks, throughput | Logical bytes/s equals actual DRAM traffic |

These phenomena interact:

```text
           Algorithm + data + layout
                         |
            +------------+------------+
            |            |            |
     Instruction    Branch path   Access address
         count           |            |
            |            v            v
            v      Branch predictor Cache/TLB
      CPU pipeline       |            |
            |            +------------+
            +------------+
                         |
                   Load/store, DRAM
                         |
                         v
               Time and throughput
```

Therefore, **measure end-to-end performance first**, then use counters to test diagnostic hypotheses. Never start with "I want to reduce LLC misses" without knowing whether cutting that counter helps the business goal.

## 2. How the CPU Sees Data Across Layers

A modern CPU typically has multiple memory tiers differing in latency, capacity, and sharing scope:

```mermaid
flowchart TD
    C["Core executing instructions"] --> L1["L1 instruction/data cache"]
    L1 --> L2["L2 cache"]
    L2 --> L3["Last-level cache (LLC) if architecture has one"]
    L3 --> M["Memory controller and DRAM"]
    C --> T["TLB: virtual-to-physical translation"]
    T --> W["Page walk on translation miss"]
```

- **L1/L2/LLC** hold data or instructions for potential reuse. Names, inclusivity, sizes, hierarchy depth, and sharing vary by CPU.
- A **cache line** is the common transfer/tracking unit; many mainstream CPUs use 64 bytes, yet **never hardcode 64 bytes as a universal rule** when calculating traffic.
- **Prefetching** can bring a cache line ahead of demand loads. One counted cache miss does not equal a full core stall for DRAM latency.
- **Out-of-order execution and memory-level parallelism** can overlap multiple misses; 100 misses do not mean waiting 100× DRAM latency linearly.
- A **TLB miss** is an address-translation cost distinct from a data-cache miss, yet it can also slow memory accesses.
- Caches can be shared across cores and affected by other threads even when threads never touch the same variables.

In DOP/DOD, contiguous arrays, hot/cold field splitting, and contiguous chunk scans can shape access patterns. Still, optimization priorities must come from **which fields are actually read/written** and runtime measurements.

## 3. Cache Misses Are Not One Single Event Type

A read operation may:

1. Hit L1: data sits closest to the core.
2. Miss L1 but hit L2: no trip to LLC/DRAM needed.
3. Miss L2 but hit LLC: data remains in shared cache.
4. Miss LLC: may fetch from DRAM or another cache in a coherence/NUMA system; not every miss triggers an independent DRAM access.

Beyond loads, there are write-allocates, read-for-ownership, stores, prefetches, evictions, writebacks, and coherence traffic. Different hardware events may count:

- **requests** to a cache level;
- **requests unserviced** at that level;
- retired loads;
- refills or replacements;
- demand loads vs. prefetches;
- accesses from one core, a full socket, or an uncore controller.

Consequently, the generic `cache-misses` counter mapped by a tool to hardware events **does not default to "RAM accesses,"** and `cache-references` does not necessarily mean "every load/store the program executes."

### Document full event names

When reporting numbers, include:

```text
Insufficient:
  cache miss rate = 8%

Better:
  CPU/architecture: <CPU and PMU model>
  Event: <exact tool event name>
  Scope: task/process/core/socket
  Unit: events
  Normalization: events / million retired instructions
  Measurement: event available? multiplexed? sampling?
  Workload: <dataset and iteration count>
```

A ratio is meaningful only when **numerator and denominator truly match** in cache level, access type, scope, multiplexing, and measurement window.

## 4. Workflow From Timing to PMU

A pragmatic diagnostic sequence:

1. **Verify correctness** of baseline and candidate on identical inputs.
2. **Measure end-to-end:** throughput, p50/p95/p99, error counts, and peak memory under workload.
3. **Profile CPU/time:** identify which functions actually dominate time and whether I/O/lock/GC waiting exists.
4. **State a hardware hypothesis:** e.g., pointer chasing causes LLC misses; random masks cause branch mispredictions; heavy byte scans saturate DRAM bandwidth.
5. **Verify tool event support** and appropriate measurement scope.
6. **Measure a small counter group under controlled conditions**, repeated across runs.
7. **Change one key variable**, comparing latency/throughput **alongside** normalized counters.
8. **Re-run end-to-end**, never accepting an optimization merely because one counter dropped.

```mermaid
flowchart TD
    A["Correctness + end-to-end baseline"] --> B["Profile where time goes"]
    B --> C{"Matching PMU events available?"}
    C -->|"Yes"| D["Measure events + time + units"]
    C -->|"No"| E["Working-set / branch-pattern sweep"]
    D --> F["Controlled single-hypothesis test"]
    E --> F
    F --> G["Check output and re-measure end-to-end"]
    G --> H{"Sustained net benefit?"}
    H -->|"No"| B
    H -->|"Yes"| I["Document results and regression checks"]
```

"When tools support it" is an essential qualifier: if PMUs are locked down, hidden by a VM, or lack the needed event, **never invent cache-miss counts**. Choose weaker indirect evidence and label it clearly as **indirect inference**.

## 5. Counter Metrics: IPC, Miss Rate, and MPKI

Common formulas, **valid only when events share scope and compatibility**:

\[
\mathrm{IPC}
=\frac{\mathrm{retired\ instructions}}{\mathrm{CPU\ cycles}}.
\]

\[
\mathrm{BranchMissRate}
=\frac{\mathrm{branch\ misses}}{\mathrm{branch\ instructions}}.
\]

\[
\mathrm{MPKI}_{X}
=1000\cdot\frac{\mathrm{misses}_{X}}
{\mathrm{retired\ instructions}}.
\]

Here `X` must be named explicitly, e.g., L1D load misses or LLC demand load misses. **MPKI** stands for *misses per thousand retired instructions*, useful for comparing workloads with different instruction counts; yet it still never replaces runtime.

### Illustrative arithmetic example, not measured on a real machine

A task records:

- 2 billion retired instructions;
- 1 billion CPU cycles;
- 40 million branch instructions;
- 2 million branch mispredictions;
- 8 million LLC load misses.

Then:

\[
\mathrm{IPC}=\frac{2}{1}=2,
\quad
\mathrm{BranchMissRate}=\frac{2}{40}=5\%,
\]

\[
\mathrm{LLC\ MPKI}=1000\frac{8\,000\,000}{2\,000\,000\,000}=4.
\]

**Cautious interpretation:** IPC=2 does not prove code is "optimal" or free of memory bounds; IPC depends on microarchitecture, instruction mix, clock rate, vectorization, front-end, stalls, and active cores. A 5% branch miss rate is not automatically the bottleneck: some mispredictions cost far more than others, and absolute branch counts vary widely across algorithms.

## 6. Why Can Miss Rates Drop Yet the Program Run Slower?

Consider two hypothetical variants:

| Metric | A | B |
|---|---:|---:|
| Total retired instructions | 1.0 billion | 2.5 billion |
| LLC load misses | 10 million | 8 million |
| LLC MPKI | 10 | 3.2 |
| Wall time | 200 ms | 260 ms |

B cuts LLC misses and MPKI, yet executes far more instructions, increasing compute, contention, or other memory accesses. **Total runtime is the bottom line**; counters help explain why.

Conversely, a vectorized algorithm may increase bytes read or cache-line transactions while drastically reducing instruction count and runtime. Therefore:

- Compare **absolute event counts** and **events per work unit** alongside ratios.
- When changing algorithms, compare `misses/record`, `instructions/record`, and `time/record`.
- Ensure identical input/output semantics, lest counts drop merely because work was skipped.
- Separate cold start, warm steady-state, and end-to-end to avoid misinterpretation.
- Never compare raw event counts between a run with 10× input and one with 100× input.

## 7. Branches: Predicted Correctly Can Be Almost Free; Mispredicted Can Be Very Costly

Modern branch predictors guess condition outcomes before evaluation completes. Correct guesses keep pipelines flowing; mispredictions force flushing speculative work and restarting down the right path. Penalty depends on architecture, pipeline depth, branch body contents, and latency hiding.

Compare two masks:

```text
Almost always active:
  1 1 1 1 1 1 1 1 1 1 1 1 ...

Strictly alternating:
  1 0 1 0 1 0 1 0 1 0 1 0 ...

Seeded random:
  1 0 0 1 1 0 1 0 0 0 1 1 ...
```

A 50%-true branch **does not necessarily** suffer high misprediction if its pattern is regular and learnable; a 50% random pattern is typically much harder to predict. Reporting only **active density** is insufficient; describe **distribution and sequential correlation**.

### Branchy vs. masked have different costs

Branchy version:

```java
if (active[i] == 1) {
    sum += values[i];
}
```

Version reducing conditional branching in source:

```java
sum += (long) values[i] * active[i];
```

Here `active[i]` holds only 0 or 1 and `values[i]` is a bounded integer; the mathematical result matches. However:

- The masked version **always reads `values[i]`** even when inactive, potentially raising memory traffic.
- It adds a multiplication and type conversion.
- It may vectorize better, yet **does not guarantee** the compiler emits branchless machine code.
- If inactive entries hold NaN, sentinels, or uninitialized data in other types, reading them can violate contracts.
- For floats, multiplying by zero behaves differently for NaN, infinity, and `-0` than skipping via condition; check separately.

**Never eliminate branches solely because "branches are slow."** Measure across predictable, unpredictable, sparse, and dense masks under identical semantic contracts.

## 8. Never Separate `branch-misses` from Actual Executed Code

Branch counters can cover several branch classes depending on PMU: conditional/unconditional, direct/indirect, taken/not taken, retired/speculative. Generic `branches` and `branch-misses` names mapped by a tool may not isolate the "conditional branch mispredictions" you think you are studying.

On the JVM:

- The JIT can turn `if` into conditional moves, predication, or other transforms.
- Inlining and vectorization alter dynamic branch counts.
- Warm-up, GC, runtime safepoints, and tiered compilation affect process-wide counters.
- Inside VMs/containers, events may be unexposed or carry virtualization distortion.

**To blame a specific code block**, combine event counts with stack-sampled profiles and, when feasible, inspect **generated assembly/machine code**. One `if` statement in Java/TypeScript **does not map one-to-one** to one CPU branch instruction.

## 9. Bandwidth: Logical Bytes/s Differ from DRAM Bytes/s

"Memory bandwidth" can refer to several distinct quantities:

1. **Logical payload throughput:** meaningful bytes processed by the algorithm per second.
2. **Cache-level traffic:** bytes/cache lines exchanged between cache levels.
3. **DRAM read/write bandwidth:** real traffic crossing the memory controller to/from DRAM.
4. **Inter-socket/NUMA traffic:** data traversing interconnects between sockets/NUMA nodes.
5. **Network/storage throughput:** bytes on I/O paths, not DRAM bandwidth.

For a kernel scanning two 8-byte arrays sequentially across `N` elements in time `t`:

\[
B_{\mathrm{logical-read}}
=16N\;\text{bytes},
\qquad
BW_{\mathrm{effective}}
=\frac{16N}{t}.
\]

This is a **logical throughput estimate** assuming each element is read once. The CPU may also read metadata, reread cache lines, prefetch, write-allocate, or serve hits from cache. `BW_effective` can **exceed actual DRAM bandwidth** when data resides in cache.

Measuring **actual DRAM bandwidth** requires memory-controller/uncore counters or tools with clearly documented metric sources. Events and scaling formulas vary by CPU, socket, channel, duration, and access type; never treat `cache-misses × 64 bytes / second` as DRAM bandwidth.

### Questions to attach to any bandwidth figure

| Question | What must be specified |
|---|---|
| Which bytes are measured? | Payload, L1/L2/LLC traffic, or DRAM? |
| Scope? | Core, process, socket, or whole machine? |
| Direction? | Read, write, or both? |
| Time? | Wall-clock or counter-enabled duration? |
| Conversion? | `Events × bytes/event` per which PMU spec? |
| Support? | Does tool/CPU expose uncore events, and are admin/root rights available? |

**High bandwidth is not inherently bad**: if the goal is scanning huge data quickly, high sustained bandwidth is desirable. The point is knowing whether byte movement limits the pipeline, not minimizing every counter blindly.

## 10. Roofline Thinking and Arithmetic Intensity

A common guiding model is the **Roofline**:

\[
\mathrm{Performance}
\le\min\left(
\mathrm{PeakCompute},
\mathrm{PeakBandwidth}\times
\mathrm{ArithmeticIntensity}
\right).
\]

Where:

- **Performance:** kernel operation throughput in defined units (e.g., FLOP/s).
- **PeakCompute:** hardware compute ceiling for the operations used.
- **PeakBandwidth:** measured/estimated bandwidth at a **specific memory tier**.
- **ArithmeticIntensity:** useful operations per byte **transferred at that same memory tier**.

For example, a kernel reading 16 bytes and executing two add/multiply ops per element has modeled intensity `2 / 16 = 0.125 op/byte`; both operations and bytes must match **the tier under analysis**.

If the working set fits in L1, using peak DRAM bandwidth to diagnose bottlenecks uses the wrong scope. If a kernel has heavy branching, pointer chasing, or loop-carried dependencies, basic Roofline may miss real limits. **It is a hypothesis-generation model**, not a runtime guarantee.

In DOD, dropping unused fields, swapping AoS/SoA, or batching elements can shrink useful bytes moved. Yet if layout changes also add conversion math, re-measure both sides.

## 11. Experiment Design Must Isolate Variables

Identify independent axes:

| Axis | Values to test | Why |
|---|---|---|
| Layout | AoS, SoA | Test locality and object/reference cost |
| Scan rule | Branchy, masked | Test control flow and load volume |
| Active density | 0%, 1%, 25%, 50%, 99%, 100% | Separate sparse vs. dense execution |
| Pattern | All, alternating, clustered, seeded random | Separate branch predictability |
| Working set | Below/near/above L1/L2/LLC | Detect cache-residency transitions |
| Elements | N=0, 1, thousands, millions | Boundary correctness and scaling |
| Reuse | Rescan same buffer vs. rotate buffers | Hot-cache vs. streaming |
| Thread count | 1, 2, 4, ... as needed | Memory bandwidth / contended resources |
| Runtime | JDK/JVM flags/JIT/GC | Machine code and memory profile shifts |

**Never switch AoS→SoA while also switching a random mask to all-active and then credit layout for fewer branch misses.** Hold meaningful data constant or design a deliberate factorial matrix to observe interactions.

### Two-phase design

**Phase A — correctness and microbenchmark:** single-threaded, single-process, fixed input, timing plus a few key counters. **Phase B — system workload:** multiple workers, queueing, data conversion, allocation, GC, and end-to-end latency. Phase A explains mechanisms; Phase B decides whether an optimization is worth deploying.

## 12. Java 17 Example: Identical Data and Results Across AoS/SoA

To avoid external benchmark library dependencies while studying mechanisms, we write a standalone Java 17 program. Each run builds **only one layout** (AoS or SoA) so memory footprint comparisons are not distorted by holding both representations at once. It also includes a masked path to test branch predictability.

### Experiment contract

- Each record has `id`, `value`, two auxiliary fields, and an `active` flag.
- `value` is a small non-negative integer without overflow in test configurations.
- Only active records contribute to the sum; output is a `long` total.
- Auxiliary fields exist in both layouts yet are **unread** by the kernel.
- IDs are logical IDs; input order and active patterns match across modes.
- `mode=aos` scans objects; `mode=soa` scans two columns with an `if`; `mode=masked` scans two columns multiplying by 0/1.
- Timings are **in-process references** and do not replace JMH or independent load tests.

```java
import java.util.Locale;

public final class LocalityProbe {
    private static volatile long sink;

    static final class Reading {
        final int id;
        final int value;
        final int auxA;
        final int auxB;
        final boolean active;

        Reading(int id, int value, boolean active) {
            this.id = id;
            this.value = value;
            this.auxA = id ^ 0x1234;
            this.auxB = value * 3;
            this.active = active;
        }
    }

    static final class Data {
        Reading[] rows;
        int[] ids;
        int[] values;
        int[] auxA;
        int[] auxB;
        byte[] active;
        long expectedSum;
    }

    static int mixed(int x) {
        x ^= x >>> 16;
        x *= 0x7feb352d;
        x ^= x >>> 15;
        x *= 0x846ca68b;
        x ^= x >>> 16;
        return x;
    }

    static boolean activeAt(int i, String pattern) {
        return switch (pattern) {
            case "all" -> true;
            case "none" -> false;
            case "alternating" -> (i & 1) == 0;
            case "clustered" -> (i % 128) < 64;
            case "random" -> (mixed(i + 12345) & 1) == 1;
            default -> throw new IllegalArgumentException("pattern");
        };
    }

    static Data build(int n, String mode, String pattern) {
        Data d = new Data();
        boolean aos = mode.equals("aos");
        if (aos) {
            d.rows = new Reading[n];
        } else {
            d.ids = new int[n];
            d.values = new int[n];
            d.auxA = new int[n];
            d.auxB = new int[n];
            d.active = new byte[n];
        }

        for (int i = 0; i < n; i++) {
            int value = (i % 101) + 1;
            boolean active = activeAt(i, pattern);
            if (active) d.expectedSum += value;

            if (aos) {
                d.rows[i] = new Reading(i, value, active);
            } else {
                d.ids[i] = i;
                d.values[i] = value;
                d.auxA[i] = i ^ 0x1234;
                d.auxB[i] = value * 3;
                d.active[i] = (byte) (active ? 1 : 0);
            }
        }
        return d;
    }

    static long scanAoS(Data d) {
        long sum = 0L;
        for (Reading r : d.rows) {
            if (r.active) sum += r.value;
        }
        return sum;
    }

    static long scanSoA(Data d) {
        long sum = 0L;
        for (int i = 0; i < d.values.length; i++) {
            if (d.active[i] == 1) sum += d.values[i];
        }
        return sum;
    }

    static long scanMasked(Data d) {
        long sum = 0L;
        for (int i = 0; i < d.values.length; i++) {
            sum += (long) d.values[i] * d.active[i];
        }
        return sum;
    }

    public static void main(String[] args) {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "Usage: <aos|soa|masked> <N> <rounds> " +
                "<all|none|alternating|clustered|random>"
            );
        }
        String mode = args[0];
        int n = Integer.parseInt(args[1]);
        int rounds = Integer.parseInt(args[2]);
        String pattern = args[3];
        if (!(mode.equals("aos") || mode.equals("soa") ||
              mode.equals("masked")) ||
            n < 0 || n > 2_000_000 ||
            rounds <= 0 || rounds > 100_000) {
            throw new IllegalArgumentException("Out of range");
        }

        Data d = build(n, mode, pattern);
        java.util.function.LongSupplier scan = switch (mode) {
            case "aos" -> () -> scanAoS(d);
            case "soa" -> () -> scanSoA(d);
            default -> () -> scanMasked(d);
        };

        long first = scan.getAsLong();
        if (first != d.expectedSum) {
            throw new AssertionError("Incorrect result");
        }

        for (int i = 0; i < 50; i++) sink = scan.getAsLong();

        long start = System.nanoTime();
        long answer = 0L;
        for (int i = 0; i < rounds; i++) {
            answer += scan.getAsLong();
        }
        long elapsedNs = System.nanoTime() - start;
        sink = answer; // Result observed via volatile write.

        if (answer != first * (long) rounds) {
            throw new AssertionError("Incorrect repeated result");
        }
        double nsPerScan = (double) elapsedNs / rounds;
        double elementsPerSecond = elapsedNs == 0
            ? Double.NaN
            : (double) n * rounds * 1e9 / elapsedNs;

        System.out.printf(Locale.ROOT,
            "mode=%s pattern=%s n=%d rounds=%d sum=%d " +
            "ns/scan=%.1f elements/s=%.0f%n",
            mode, pattern, n, rounds, first,
            nsPerScan, elementsPerSecond);
    }
}
```

### Why does the demo use only integers?

Small integers ensure `scanSoA` and `scanMasked` produce **exact identical results** free of `NaN`, `-0`, infinity, or floating-point reassociation issues. On real floating-point data, converting a filter to mask multiplication can **change semantics**; check contracts before using branchless benchmarks. `long` sums also have finite range; the demo bounds `n` and `rounds` to avoid `answer` overflow in test runs.

### An important limitation not to hide

The JIT can emit machine code very different from Java source, and the process still includes JVM startup, allocation/GC during setup, warm-up, and reporting. **Hardware events collected across the whole process are not identical to hardware events of the scan loop alone.** To isolate precisely, use profiling/sampling, JMH/perf integration, or post-warm-up interval measurement when supported.

## 13. Verify Correctness First: N=0, Singleton, and Multiple Patterns

Compile on JDK 17+ (in the directory holding `LocalityProbe.java`):

```bash
javac LocalityProbe.java

java LocalityProbe aos 0 100 random
java LocalityProbe soa 0 100 random
java LocalityProbe masked 0 100 random

java LocalityProbe aos 1 100 all
java LocalityProbe soa 1 100 all
java LocalityProbe masked 1 100 all

java LocalityProbe aos 1 100 none
java LocalityProbe soa 1 100 none
java LocalityProbe masked 1 100 none
```

Also test `n = 31, 32, 33`, patterns `alternating`, `clustered`, `random`, and `none`/`all`. Because `build` computes `expectedSum` from the same logic, the check catches some bugs yet **is not a completely independent oracle** for mask generation. Stronger test suites add hand-calculated golden cases or an independent implementation.

Example expected sums at `N = 1`:

- `all`: single element `value = 1`, sum = 1.
- `none`: sum = 0.
- `alternating`: index 0 is active, sum = 1.

**Unit accuracy matters:** `elements/s` printed by this program is **slots scanned per second**, not active records/s or requests/s. To report active records processed per second, also emit the active count and state the denominator explicitly.

## 14. Running Initial Benchmarks Without Hardware Counters

Example keeping capacity, warm-up, and one varying factor consistent:

```bash
java -Xms512m -Xmx512m LocalityProbe aos    200000 300 random
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 random
java -Xms512m -Xmx512m LocalityProbe masked 200000 300 random

java -Xms512m -Xmx512m LocalityProbe soa    200000 300 all
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 clustered
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 random
```

**These are example commands, not executed results.** Repeat each variant across multiple processes/forks, alternate A/B order, and record JDK/CPU/OS. `-Xms512m -Xmx512m` only sets JVM heap sizing, **not total process RSS**; adjust `n` and `rounds` for machine memory budgets, as these values are illustrative rather than universally optimal.

Questions from this run:

1. Do AoS and SoA return the **exact same sum**?
2. At larger working sets, how does throughput shift per variant?
3. On `random`, does `masked` improve over branchy?
4. On predictable `all` or `clustered`, does `masked` still help?
5. As `N` grows, does the difference hold steadily or dissolve into noise?
6. If the app starts with AoS, does converting to SoA cost more than each scan saves?

To measure a **real application path**, include parsing, validation, layout conversion, computation, and serialization. This experiment isolates only one hardware hypothesis.

## 15. Linux `perf`: Inspect Supported Events Before Using

On Linux, `perf` can read CPU PMUs to count/sample events **when hardware, kernel, and permissions permit**. Before running:

```bash
perf --version
perf list
perf list | grep -E 'cycles|instructions|branches|cache|LLC'
```

`perf list` shows events recognized by the environment, yet **being listed does not guarantee permission to measure or reliable data quality**. Many events are architecture-specific and absent on some CPUs.

### Step 1: measure a small general event set

```bash
perf stat -r 5 \
  -e cycles,instructions,branches,branch-misses \
  -- java -Xms512m -Xmx512m \
       LocalityProbe soa 200000 300 random
```

`-r 5` runs multiple repetitions (each a new process), exposing run-to-run variance. Still, JVM startup/warm-up and input construction are inside the **full-process** counters. If startup is significant relative to the loop, lengthen steady-state runtime or use a harness that starts measuring **after warm-up**; never interpret whole-process counters as kernel-only counters.

### Step 2: add common cache events

```bash
perf stat -r 5 \
  -e cycles,instructions,cache-references,cache-misses \
  -- java -Xms512m -Xmx512m \
       LocalityProbe soa 200000 300 random
```

This event set may not work inside containers/VMs. On some CPUs, `cache-references` and `cache-misses` are generic kernel-mapped PMU events; **you do not know exactly which cache level they count** without verifying the system's event definition. When unsupported or reported as `not supported`/`not counted`, record **missing data**, never substitute 0.

**Do not try to measure every event in one invocation.** PMUs have a finite number of physical counters; requesting too many simultaneously causes multiplexing, scaling, and error. Measure small hypothesis-driven groups and check stability.

## 16. Turning `perf` Output Into Meaningful Comparisons

Suppose the tool prints:

```text
cycles              <measured>
instructions        <measured>
branches            <measured>
branch-misses       <measured>
cache-references    <measured>
cache-misses        <measured>
elapsed time        <measured>
```

Compute:

- `IPC = instructions / cycles`, over the same scope.
- `BranchMissRate = branch-misses / branches`, if `branches > 0`.
- `Branch MPKI = 1000 × branch-misses / instructions`.
- `GenericCacheMissRate = cache-misses / cache-references` **only if events are compatible and denominator > 0**.
- `TimePerRecord = elapsed / meaningful records processed`.
- `MissesPerRecord = cache-misses / meaningful records processed`.

### Illustrative example, not a real `perf` log

| Metric | AoS | SoA |
|---|---:|---:|
| Total elements scanned | 60 million | 60 million |
| Steady-state time | 240 ms | 150 ms |
| Generic cache misses | 12 million | 5 million |
| Retired instructions | 1.2 billion | 0.9 billion |
| Branch misses | 3 million | 3 million |

SoA shows **fewer cache misses** and faster time in this hypothetical table, consistent with a locality hypothesis. Still, this **does not prove causation** if runtime, core count, JIT, or inputs also changed. Confirming cache contribution requires controlling variables and checking scaling alongside working-set size, memory stalls/traffic, and profiles.

Reports must list **supported events**, run count, spread/variance, and collection method — never just a screenshot of one `cache-misses` line.

## 17. Measuring L1D, LLC, and Architecture-Specific Events

When hardware supports it, collect level-specific events rather than relying on generic `cache-misses`:

```bash
perf list | grep -E 'L1-dcache|LLC|dTLB'

# Only use event names confirmed present and supported on the host.
perf stat -e \
  L1-dcache-loads,L1-dcache-load-misses,LLC-loads,LLC-load-misses \
  -- java LocalityProbe soa 200000 300 random
```

**Not guaranteed to work on every machine.** `L1-dcache-load-misses`, `LLC-load-misses`, or `dTLB-load-misses` may not be exposed by the kernel/PMU, may be partially supported, or may have definitions differing from "retired demand loads." For specialized events, **read the CPU PMU documentation** to distinguish refills/replacements/requests, retired vs. speculative, and demand vs. prefetch.

### Conditional analysis example

Suppose you accurately measure **demand L1D load requests** and **L1D demand load misses** on a CPU:

\[
\mathrm{L1D\ MissRate}
=\frac{\mathrm{L1D\ demand\ load\ misses}}
{\mathrm{L1D\ demand\ load\ requests}}.
\]

This is the miss rate for L1D demand loads. It is **not** the rate across all memory accesses, nor LLC miss rate, nor DRAM miss rate.

If an event counts `L1D_REPLACEMENT`, it reflects replacement policy and multiple causes of line eviction; do not pair it directly as numerator over `L1D load requests`. **Similar names do not guarantee compatible formulas.**

### Why not use `LLC misses × cacheLineBytes` as exact DRAM traffic?

- Some misses are serviced by peer caches or coherence protocols.
- Store misses and read-for-ownership generate distinct traffic.
- Hardware prefetchers add traffic not counted identically as demand misses.
- Dirty evictions/writebacks push bytes outward.
- Cache-line size and event scope must be verified for the architecture.
- Memory controllers see traffic across all cores/processes sharing a socket.

That product can serve as a **coarse back-of-the-envelope estimate** under stated limits, **not directly measured DRAM bandwidth**.

## 18. Sampling Slow Locations with `perf record`

`perf stat` gives **event totals over the measured window**. `perf record` takes a different approach: **sampling** to correlate code/call stacks with events or CPU cycles, if the tool can record samples and unwind stacks.

Linux example:

```bash
# Profile CPU cycles; requires appropriate permissions.
perf record -g -- \
  java -XX:+PreserveFramePointer \
       LocalityProbe soa 200000 300 random

# Inspect report in the recording environment.
perf report
```

On some Linux/JVM setups, `-XX:+PreserveFramePointer` helps stack unwinding, yet **does not guarantee** all JIT/inlined Java frames resolve cleanly. Analyzing JIT code may require symbolization agents/perf maps/async-profiler configured for the active JDK.

### Sampling can miss details

- `perf record` samples **periodically or on event overflow**, not every single miss.
- Short kernels may produce too few samples for reliable attribution.
- Stack unwinding can drop frames; JIT inlining breaks 1:1 source mapping.
- Excessive sampling rates add overhead and alter cache/CPU behavior.
- The top hotspot in samples is not automatically where **changing layout helps most**.

If cache-miss events support sampling, you can sample by specific event after verifying `perf list` and permissions. **Never treat sample counts as total event counts** or as exact latency percentages without a proper conversion basis.

## 19. DRAM Bandwidth: Requires Suitable Memory-Controller Events

Counters like `cycles`, `instructions`, and `cache-misses` are measured at the core. Measuring **real DRAM traffic** usually requires **uncore / integrated memory controller (IMC)** counters, which can have different permissions and scopes.

Suggested Linux check:

```bash
# Check whether the tool/architecture exposes controller events.
perf list | grep -Ei 'uncore|imc|dram|memory'

# No single "universal -e flag" exists across all CPUs.
# Choose the actual read/write events exposed by your CPU's PMU,
# verify exact counting units and scope before computing bytes/s.
```

If the tool reports **CAS read/write** events or **byte counts**, verify conversion factors in CPU/tool documentation. Some events count transactions, some count bytes directly, and some sum across channels. **Never assume every event equals 64 bytes**, and never sum channels/sockets whose scopes overlap.

### Formulas when reliable counters are available

Suppose a PMU provides **true** DRAM bytes read/written per socket:

\[
BW_{\mathrm{DRAM,read}}
=\frac{\mathrm{DRAMReadBytes}}{\Delta t},
\]

\[
BW_{\mathrm{DRAM,total}}
=\frac{\mathrm{DRAMReadBytes}+\mathrm{DRAMWriteBytes}}{\Delta t}.
\]

Report in `bytes/s` or divide by `10^9` for **decimal GB/s**. If dividing by `2^{30}`, label **GiB/s**; the two units have different numerical values.

### Attribution and noise

Memory-controller counters are typically **socket/channel-wide**, capturing OS activity, sibling cores, and background processes. To isolate a workload's traffic:

1. Run in an isolated environment or control background load.
2. Record scope: socket, NUMA node, channels, and window.
3. Measure idle/baseline under identical setup, without assuming simple subtraction is exact when workloads interact.
4. Compare across multiple runs and load levels.
5. On multi-socket hosts, control memory allocation placement and CPU affinity.

**A socket-level DRAM GB/s number is not automatically the GB/s of one Java method.** Per-request attribution requires additional instrumentation and explicit error bounds.

## 20. Comparing Observed Bandwidth Against Machine Limits

Distinguish at least three reference points:

- **Theoretical peak** DRAM spec from bus width, channels, and transfer rate.
- **Sustained bandwidth measured by a STREAM-like benchmark** on that specific machine configuration.
- **Observed workload bandwidth** during measurement.

STREAM-style benchmarks estimate **sustained memory bandwidth** for linear read/write kernels on large arrays; results vary with thread count, NUMA, compiler, memory placement, and dataset size. It **is not an absolute ceiling for every access pattern**.

### Example interpretation

Suppose a verified measurement shows the memory controller hitting 55 GB/s during a kernel run, while STREAM on the same configuration reaches 60 GB/s. That **may** suggest the kernel nears the configuration's memory-bandwidth ceiling. Still check:

- Do both numbers cover the same socket/channel scope and units?
- Did workloads match in thread count, memory placement, and read/write mix?
- Does 55 GB/s include background traffic?
- Is the kernel stalling on arithmetic or branches?
- Is end-to-end time still bounded by I/O or queues?

This is a **hypothetical numeric example**. Never declare "92% memory-bound" solely from `55 / 60`; treat it as an indicator to test changing bytes/op or access patterns.

### When DRAM counters are unavailable

You can:

1. Estimate **logical bytes accessed** from schema and algorithm.
2. Compute `effective payload GB/s` from logical bytes and kernel time.
3. Check scaling across working-set sizes, thread counts, and a suitable stream benchmark.
4. Report clearly as **"effective logical throughput,"** never **"measured DRAM bandwidth."**

Precise naming prevents readers from mistaking a model for a hardware observation.

## 21. When PMUs Are Unsupported: Indirect Experimental Diagnostics

Lack of PMU access does not halt diagnostics. Build controlled tests:

| Hypothesis | PMU-free test | Data to collect | Limitations |
|---|---|---|---|
| Working set exceeds cache | Sweep multiple sizes `N`, same kernel | Time/element vs. `N` | Affected by GC/JIT/prefetch |
| Pointer chasing adds latency | Compare linked traversal vs. contiguous array | Latency/lookup | Different data structures and branches |
| Unpredictable mask | Compare `all`/`alternating`/`clustered`/`random` at equal density | Time/record, outputs | Does not measure branch misses directly |
| Memory bandwidth saturated | Scale thread count, vary bytes/item | Throughput and saturation curve | May hit scheduler/NUMA/lock limits |
| Excessive copying | Toggle copy step with identical output | Time/copy, allocation profile | Changes cache warmth |
| Sparse layout too costly | Compare dense+mask vs. compacted `K` elements | End-to-end time, memory | Compaction/conversion adds cost |

### Working-set sweep

```bash
java -Xms512m -Xmx512m LocalityProbe soa 1024    1000 all
java -Xms512m -Xmx512m LocalityProbe soa 16384   1000 all
java -Xms512m -Xmx512m LocalityProbe soa 131072   500 all
java -Xms512m -Xmx512m LocalityProbe soa 1000000  200 all
```

**Never compare raw wall times across different `N`** to claim cache misses. Normalize per element, log round counts, keep runs long enough to suppress timer noise, and consider GC and setup costs. When time/element jumps past a working-set threshold, it **suggests** a memory-hierarchy transition rather than proving a specific hardware cache size.

**Crucial distinction:** rescanning **the same buffer** creates cache-hot conditions unlike streaming fresh buffers continuously. If production truly reuses chunks across many ticks, cache-hot tests match; if production streams fresh data, looping over 1,024 elements is overly optimistic.

## 22. Observing Branch Behavior Across Mask Distributions

A straightforward experiment:

```bash
java LocalityProbe soa    300000 300 all
java LocalityProbe soa    300000 300 none
java LocalityProbe soa    300000 300 alternating
java LocalityProbe soa    300000 300 clustered
java LocalityProbe soa    300000 300 random

java LocalityProbe masked 300000 300 all
java LocalityProbe masked 300000 300 none
java LocalityProbe masked 300000 300 alternating
java LocalityProbe masked 300000 300 clustered
java LocalityProbe masked 300000 300 random
```

**This test does not change only branch predictability.** Between `all` and `none`, different numbers of elements are summed. Under `masked`, every value is loaded. To isolate the branch predictor, compare **patterns with identical active counts** and matching locality, operations, and outputs. In the sample code, `alternating`, `clustered`, and `random` are all roughly 50% active, though not guaranteed strictly equal at every `N`; compute exact counts and adjust patterns to match if needed.

If PMUs permit:

```bash
perf stat -r 5 -e branches,branch-misses \
  -- java LocalityProbe soa 300000 300 random

perf stat -r 5 -e branches,branch-misses \
  -- java LocalityProbe soa 300000 300 alternating
```

Compare **branch misses per scan**, **branch misses per million elements**, and **time/element** after equal warm-up. If the random mask runs slower while branch-miss counters rise, that is **evidence consistent with the hypothesis**; not yet proof of a single cause, because instruction mix, layout, caches, and compiler codegen may also differ.

## 23. AoS vs. SoA: Measuring Locality While Preserving the Data Contract

AoS stores multi-field records; SoA splits each field into its own array. For a kernel reading only `value` and `active`:

```text
AoS:
  [id,value,auxA,auxB,active]
  [id,value,auxA,auxB,active]
  [id,value,auxA,auxB,active]
  (objects may sit scattered on the heap)

SoA:
  ids:    [id,id,id,...]
  values: [v,v,v,...]        ← contiguous scan
  auxA:   [a,a,a,...]
  auxB:   [b,b,b,...]
  active: [0,1,1,...]        ← contiguous scan
```

### What can change

| Aspect | AoS | SoA |
|---|---|---|
| Accessing needed fields | Via object/reference, may pull cold fields | Scans hot columns |
| Object overhead | Many objects, references, headers | Few objects, primitive arrays |
| Locality | Depends on object placement and fields read together | Spatial locality across contiguous same-field reads |
| Whole-record operations | Convenient when most fields are needed | Must index across multiple columns |
| Structural mutation | Easy to update individual objects | Must keep all columns synchronized |
| Conversion | None if input is already AoS | Needed if input must convert to SoA |
| JVM GC | Many objects may raise footprint/live set | Large backing arrays, different GC profile |

**Do not infer from this table that SoA is always faster.** AoS can win when algorithms need most fields of each record and objects pack well; SoA can lose if import/export repeats on every request. Measure both **single scan** and **full pipeline** before trading off.

### Designing a grounded comparison

1. Build AoS and SoA from the **same generator/seed**; assert equal outputs.
2. Run each layout in a separate process so footprints do not add together.
3. Measure kernel-only; record `N`, rounds, branch pattern, and exact fields touched.
4. Also measure allocation/import/export if the pipeline converts data.
5. If PMUs exist, collect `instructions/record`, `misses/record`, and `branches/record` alongside time.
6. Sweep `N` across working-set thresholds, testing both cache-hot and streaming.
7. Report multiple runs, never a single trial.

**Note on the Java sample program:** `ids`/`auxA`/`auxB` arrays are untouched by the kernel. When reporting logical bytes of the **hot scan**, count only read fields, not the whole dataset; when reporting memory footprint, include all retained arrays in `Data`.

## 24. System Pitfalls That Distort Hardware Counters

### CPU frequency, turbo, and thermal throttling

Two runs with different cycle counts need not have proportional wall times: CPU frequency changes. Record elapsed time, cycles, and power/thermal state when relevant. Never assume `cycles / nominal GHz` equals real elapsed time.

### Scheduler and core migration

If a thread migrates across cores, private caches must reload; warm-up on core A does not warm core B. **CPU affinity** can reduce noise when permitted, yet bad pinning can create contention or unrepresentative workloads.

### NUMA

On multi-NUMA-node machines, accessing memory on a remote node raises latency and cuts bandwidth seen by a core. Identical loops can differ when thread or page placement shifts.

A NUMA experiment must control:

- Core/socket running workers;
- Node where pages were allocated/first-touched;
- Active thread count and memory controllers;
- Background traffic;
- OS tooling for pinning CPUs and binding memory.

If placement is uncontrolled, report **NUMA confounding** instead of attributing differences to object locality.

### SMT/hyperthreading and background load

Logical threads can share core execution units or caches. When scaling threads, distinguish **physical cores vs. logical CPUs**. Socket-wide counters pick up background jobs; shared containers without exclusive CPUs add noise.

### Virtualization and containers

Hypervisors may not expose PMUs; kernels may block `perf_event_open` by security policy. Certain events require elevated privileges. When blocked by permissions, coordinate with environment admins or use approved tools. **Never ask to relax system-wide PMU security globally** just to run a benchmark.

### PMU multiplexing/scaling

Requesting more events than available hardware counters triggers **time-multiplexing** and scaled estimates. Check `time enabled / time running` and tool warnings; low active percentages yield noisy scaled counts, especially on short or phase-varying workloads. Measure small event groups across control runs.

### User/kernel scope

Events can count user space, kernel space, hypervisor, or combined scopes depending on flags and privileges. When comparing implementations with different syscalls/I/O, user-only instruction counts miss system overhead. **Document scopes and privilege filters** in reports.

## 25. JIT, GC, and Stack Visibility on the JVM

Measuring Java differs from ahead-of-time compiled native code:

1. **JIT tiering:** bytecode moves through compilation tiers over time.
2. **Inlining/escape analysis:** source statements do not map 1:1 to CPU instructions.
3. **GC/safepoints:** time, CPU, and memory activity outside the kernel.
4. **Class loading:** startup distorts process-level counters.
5. **Allocation:** AoS object creation can trigger GC during input setup.
6. **Code cache/JIT code:** memory footprint exceeds Java heap used.

Combining tools effectively:

| Tool | Role | Does not automatically provide |
|---|---|---|
| **JMH** | Warm-up, forks, microbenchmarks, scores | Exact cache-miss proof without a PMU profiler |
| **JFR** | Supported CPU/GC/allocation/lock/latency events | Universal L1/LLC misses on every CPU |
| **async-profiler** | CPU/wall/alloc/lock or hardware events **when supported** | PMU permissions or non-existent events |
| **Linux perf** | PMU stats/sampling, stacks when configured | Exact attribution for every Java method automatically |
| **Disassembler / JIT tools** | Machine code emitted by the JIT | Performance conclusions without timing |

If a profiler supports hardware PMU events, **check exact documentation for that version** before passing CLI flags; never assume every mode works on every OS/JDK. On the JVM, JMH `-prof gc` shows allocations per operation; that output **is not DRAM traffic**.

### Two regimes to compare side by side

- **Kernel-only after warm-up:** isolates loop branching and locality.
- **End-to-end request/tick:** includes setup, conversion, workers, GC, memory retention, serialization, and I/O.

If AoS→SoA lowers `L1D misses` in the kernel yet raises allocations and p99 during per-request import, the optimization **may hurt at the product level**.

## 26. Tools Outside Linux: Windows, macOS, and CPU Vendor Tools

PMU availability depends on **CPU, OS, drivers, tool versions, permissions, and org policies**. Options to consider:

| Environment | Tooling options | Notes |
|---|---|---|
| Linux | `perf`, PMU event docs, `perf record/stat` | `perf_event_paranoid`, VM/container, architecture-specific events |
| Windows | Windows Performance Recorder/Analyzer (WPR/WPA), CPU profilers | ETW CPU sampling is not synonymous with hardware cache-miss counters |
| Intel CPU | Intel VTune Profiler and compatible hardware tools | Available counters and scopes vary by CPU/version |
| AMD CPU | AMD uProf and supported counters | Event names/semantics differ from Intel |
| Some Linux/HPC hosts | LIKWID, PAPI, or `perf` wrappers | Depends on PMU, privileges, and event mappings |
| macOS / Apple Silicon | Instruments and OS-supported profiling tools | Do not assume direct access to every PMU event |

**Listed tools are not guaranteed available or able to capture every requested counter.** Before planning metrics, check docs for your exact version and test a single small event. If only CPU time, sampled call stacks, or allocations are available, use them to narrow hypotheses alongside working-set/branch-pattern sweeps, and explicitly state that cache/DRAM metrics **were not directly observed**.

### Cross-platform comparison

Never compare an Intel `cache-misses` count directly against a "similarly named" AMD or Apple Silicon event as identical quantities. PMUs differ in:

- cache level measured;
- demand vs. prefetch;
- retired vs. speculative;
- load-only vs. load/store;
- local vs. remote memory;
- counter count and multiplexing;
- privilege domain and attribution.

Compare **wall time and verified correctness** first, using each platform's hardware events to explain behavior internally. Cross-architecture counters belong side-by-side only when definitions are normalized and verified.

## 27. Counter Helper: Never Treat Missing Events as Zero

Benchmark reports sometimes compute ratios from `perf stat` results. Keep **raw event names, counts, units, scope, and multiplexing notes** in input records before deriving metrics. The TypeScript example below **does not parse or assume `perf` text format**; it calculates ratios from already-verified counts.

```ts
type PmuCounters = Readonly<{
  cycles?: bigint;
  retiredInstructions?: bigint;
  branches?: bigint;
  branchMisses?: bigint;
  llcLoadMisses?: bigint;
}>;

type DerivedCounters = Readonly<{
  ipc: number | null;
  branchMissRate: number | null;
  branchMissesPerKInstructions: number | null;
  llcLoadMpki: number | null;
}>;

function ratio(
  numerator: bigint | undefined,
  denominator: bigint | undefined
): number | null {
  if (numerator === undefined || denominator === undefined ||
      numerator < 0n || denominator <= 0n) {
    return null;
  }
  // Converting large bigints to number can round;
  // floating ratios are estimates, not exact counts.
  return Number(numerator) / Number(denominator);
}

function derivedCounters(c: PmuCounters): DerivedCounters {
  const branchRate = ratio(c.branchMisses, c.branches);
  const branchMissPerIns = ratio(
    c.branchMisses, c.retiredInstructions
  );
  const llcMissPerIns = ratio(
    c.llcLoadMisses, c.retiredInstructions
  );
  return {
    ipc: ratio(c.retiredInstructions, c.cycles),
    branchMissRate: branchRate,
    branchMissesPerKInstructions:
      branchMissPerIns === null ? null : 1000 * branchMissPerIns,
    llcLoadMpki:
      llcMissPerIns === null ? null : 1000 * llcMissPerIns
  };
}

import assert from "node:assert/strict";

assert.deepStrictEqual(derivedCounters({}), {
  ipc: null,
  branchMissRate: null,
  branchMissesPerKInstructions: null,
  llcLoadMpki: null
});

const example = derivedCounters({
  cycles: 1_000_000_000n,
  retiredInstructions: 2_000_000_000n,
  branches: 40_000_000n,
  branchMisses: 2_000_000n,
  llcLoadMisses: 8_000_000n
});

assert.equal(example.ipc, 2);
assert.equal(example.branchMissRate, 0.05);
assert.equal(example.branchMissesPerKInstructions, 1);
assert.equal(example.llcLoadMpki, 4);
```

**Note:** this helper assumes events share the same measurement window and scope, have verified compatibility, and have trustworthy raw/scaled counts. It **does not** check `time enabled`, `time running`, event mapping, sampling bias, or counter overflow; verify those **before** entering counts. Keep missing events `undefined` to yield `null` — **never substitute 0**. If events come from different PMUs, arithmetic still runs yet conclusions are invalid.

## 28. Branchless and SIMD: Avoid Trading One Bottleneck for Another

SoA, batching, and SIMD are often paired because contiguous data gives compilers vectorization opportunities. However:

- **Having SoA does not guarantee the compiler uses SIMD.**
- **Using SIMD does not mean every load is a cache hit.**
- **Branchless is not guaranteed faster than branchy.**
- **SIMD loops still have tails** when `N` is not a multiple of vector width.
- **Gather/scatter** to scattered addresses can cost more than sequential reads/writes.
- **Masking/predication** can still execute unnecessary loads and arithmetic.

### Test correctness before inspecting speed

When moving a kernel from scalar to vectorized execution, test:

| Element count | Bugs exposed |
|---|---|
| 0 | Out-of-bounds vector access on empty input |
| 1 | Missing scalar tail handling |
| `W-1` | Tail just below one full vector |
| `W` | Exactly one vector |
| `W+1` | One vector + one trailing element |
| `2W-1` | Tail on the second iteration |
| Sparse data, mask=0 | Must not touch/leak inactive values outside contract |

`W` is the vector element width of the actual code, **not assumed to be 4, 8, or 16** for every type/CPU. With vector APIs or auto-vectorization, width depends on compiler, runtime, and ISA.

### Questions when measuring SIMD

1. Does a CPU profiler or disassembly confirm vector instructions in the hot loop?
2. Did IPC shift due to instruction mix or reduced stalls?
3. Did logical bytes/element and PMU cache misses change?
4. Does runtime drop at **large N**, or only at cache-hot sizes?
5. Were extra copy/alignment/conversion steps introduced?
6. Does the kernel produce **identical results** to the scalar reference?

Java's `scanMasked` in Section 12 may allow compiler optimizations, yet **do not call it an "SIMD benchmark"** without machine-code proof of SIMD execution.

## 29. Memory Beyond Caches: TLB, NUMA, and False Sharing

Three phenomena can slow code even when cache-miss counters do not tell the whole story.

### 29.1. TLB and page walks

CPUs translate virtual addresses to physical addresses; the **Translation Lookaside Buffer (TLB)** caches translations. If data spans many pages, TLB misses/page walks increase. Pointer chasing or wide-stride sparse scans touch more pages than sequential scans.

If the PMU supports `dTLB-load-misses` or page-walk events, interpret them per exact CPU semantics. A `dTLB-load-misses` event **does not directly equal** disk page reads: storage page faults are a separate layer.

**Testable hypothesis:** hold total logical bytes nearly constant while increasing address stride to touch more pages. Measure time/access and TLB events if available; if only time is measurable, report it as a **possibility** rather than claiming measured TLB misses.

### 29.2. NUMA

On multi-node systems, memory on a remote node has higher latency and lower bandwidth from a core's perspective. Two scans over identical layouts can diverge if thread or memory placement shifts.

A NUMA experiment must track:

- Which core/socket workers run on;
- Which node allocated/first-touched pages;
- Thread counts and monitored memory controllers;
- Background traffic;
- OS tooling/support for CPU pinning and memory binding.

If placement is uncontrolled, record **NUMA confounding** instead of attributing differences to object locality.

### 29.3. False sharing

Two workers updating **two distinct variables** sharing a cache line force cache coherence to bounce line ownership back and forth. This is *false sharing*; it is not "two threads writing the same variable," yet still degrades performance.

```text
Cache line L:
  [counterThreadA | counterThreadB | padding ...]

Core A writes counterThreadA.
Core B writes counterThreadB.
Two distinct fields can share line L
→ cache-line ownership ping-pongs.
```

**Control test:** give each worker a separate cache-aligned region or padding by design, then compare time/op and coherence PMU events if supported. Do not assume generic `cache-misses` suffices to detect false sharing; use coherence-specific metrics or targeted profiling.

### Connection to ECS and chunk scheduling

In ECS, two systems writing different component columns avoid touching the same field, yet may still contend on:

- shared chunk header/metadata cache lines;
- shared allocators or free lists;
- shared memory controllers or LLC;
- structural-change barriers;
- higher memory footprint from double buffering.

**Correctness and ownership remain prerequisites.** Padding to prevent false sharing cannot fix a genuine data race where two workers write the same entity/component.

## 30. From Counters to Causal Hypotheses

These patterns are **indicators only**, not laws:

| Observation | Hypothesis to test | Control experiment |
|---|---|---|
| Time/element rises past an `N` threshold | Working set outgrew a cache level | Sweep `N`, keep algorithm fixed, inspect per-level misses if available |
| AoS slower, higher misses/record | Object/reference indirection hurts locality | Match fields, data, warm-up; exclude conversion |
| Random mask slow, branch misses rise | Predictor struggles with pattern | Compare equal-density predictable patterns |
| Branchless has fewer misses yet runs slower | Added loads, multiplies, or memory bandwidth | Measure instructions/element, bytes/element, time |
| Adding workers stops scaling throughput | Bandwidth/lock/CPU/NUMA saturated | Measure queues, controller BW, lock/CPU utilization |
| Low IPC without rising cache misses | Front-end, instruction dependencies, or other stalls | Top-down PMU analysis if supported |
| RSS rises while time/element drops | Caches/pools/batches retain lots of memory | Compare end-to-end latency, peak/idle memory, GC |
| Low CPU time yet high wall time | Waiting on I/O, queues, locks, or scheduler | Trace queues/services, lock/wait profiling |

**Rule:** every hypothesis must lead to a **falsifiable experiment**. "Cache misses are high because the code is slow" merely restates the observation; "if locality dominates, sweeping `N` across working-set sizes and changing access order will shift time/element and cache events predictably" is testable.

### Top-down microarchitecture analysis

Some CPUs and tools support the **Top-down Microarchitecture Analysis Method** or similar metrics breaking execution slots into front-end bound, bad speculation, back-end bound (further split into memory bound vs. core bound), and retiring. Those shares **depend on architecture, tools, and slot definitions**; not every CPU exposes the same events.

When specialized tools exist, follow current CPU documentation to guide analysis. When unavailable, **do not declare** a kernel "80% memory-bound" from `LLC MPKI` alone. A kernel with few misses sitting on a serial dependency chain can crawl; a kernel with many well-overlapped misses can still fly.

## 31. One Complete Diagnostic Case (Hypothetical Figures)

A simulation scans 400,000 entities every tick. The kernel needs only an active flag and position; the AoS model carries dozens of rarely used fields. Hypothesis: **moving hot fields to SoA lowers cache pressure and tick duration**.

### 31.1. Experiment design

| Decision | Implementation |
|---|---|
| Input | 400,000 entities, 50% active, identical IDs/values and seed |
| Function | Identical updates/snapshots, tests verifying outputs per entity ID |
| Comparison | AoS baseline vs. SoA candidate |
| Kernel path | Scan hot fields, excluding import/export |
| End-to-end path | Parse → convert layout → kernel → serialize output |
| Timing | Fixed warm-up, multiple independent forks |
| Counters | Instructions, cycles, cache events **if supported** |
| Guardrails | Tick p99 must not regress; memory stays within budget |

### 31.2. Illustrative results, not a real benchmark

| Metric | AoS | SoA |
|---|---:|---:|
| Kernel time/tick | 8.0 ms | 4.6 ms |
| LLC load misses / tick | 1.0 million | 0.35 million |
| Retired instructions / tick | 100 million | 82 million |
| Import + export / request | 0 ms | 5.0 ms |
| End-to-end time for 1 tick/request | 8.0 ms | 9.6 ms |
| End-to-end time for 10 ticks/request | 80 ms | 51 ms |
| Peak RSS | 420 MiB | 490 MiB |

**Interpretation:** these hypothetical figures fit the hypothesis that SoA improves kernel locality, yet **when a request runs just one tick**, conversion overhead makes SoA slower overall. When data is reused across 10 ticks, conversion amortizes and may pay off — **provided** peak RSS fits budget and p99/GC remain stable.

### 31.3. Checks before finalizing

1. Are results verified per **entity ID**, not only aggregate sums?
2. Which fields moved vs. stayed, and was memory temporarily doubled?
3. Were LLC counters of the right load type/scope and measured post-warm-up?
4. Does the gain repeat across multiple processes?
5. If data mutates continuously, would conversion re-run every tick?
6. At 1%/99% active density and different mask patterns, do gains hold?
7. Did timings shift in `CollisionSystem`, barriers, or serialization?
8. Do gains survive more workers or working sets exceeding LLC?

**Sound takeaway from this case:** SoA is a strong candidate for **hot data reused across multiple passes**, not a mandate to force SoA onto every request and system. Hardware counters explain time shifts, while correctness, end-to-end performance, and memory budgets govern deployment.

## 32. Common Misconceptions When Reading Hardware Counters

**"Fewer cache misses always means a faster program."** No. Instruction count, branch stalls, CPU frequency, synchronization, and other overhead can still dominate.

**"`cache-misses` equals DRAM reads."** No. Generic events map to architecture-specific cache tiers/accesses; coherence and prefetching complicate DRAM correlation.

**"`cache-misses × 64 bytes` equals DRAM bandwidth."** No. Verify event definitions, line size, prefetching, writebacks, RFOs, and controller traffic; it is not a direct measurement.

**"An L1 miss means waiting on DRAM."** No. Data may hit L2/LLC or another core's cache.

**"Many cache misses prove the CPU is totally memory-bound."** No. Misses may overlap; check stalls, throughput, latency, and other limits.

**"Low MPKI means a fast kernel."** No. An algorithm executing far more instructions can have lower MPKI yet run slower.

**"High IPC means no bottleneck remains."** No. IPC depends on ISA and instruction mix; a kernel can saturate units without meeting target throughput.

**"Having `if` in code means branch mispredictions."** No. Compilers eliminate/transform branches, and predictors can predict nearly 100% accurately.

**"A 50% active mask is always hard to predict."** No. Alternating/periodic patterns differ from random masks and are easily learned.

**"Branchless code is always faster than branchy code."** No. It can load inactive elements and add math/bandwidth.

**"SoA or SIMD guarantees fewer cache misses."** No. Access patterns and workloads decide; gather/scatter and conversions can raise costs.

**"L1D miss rate, LLC miss rate, and TLB miss rate measure the same thing."** No. They measure distinct tiers and mechanisms.

**"100 GB/s logical throughput proves DRAM ran at 100 GB/s."** No. Data may reside in cache; separate logical throughput from controller traffic.

**"High DRAM bandwidth is always a bug."** No. A streaming kernel using bandwidth efficiently can be performing well.

**"If `perf list` shows an event, `perf` can definitely count it."** No. Permissions, virtualization, CPU models, and PMU constraints can block measurement.

**"`not supported` means the event count is 0."** No. It is **missing data**, never zero.

**"You can collect all events at once without affecting results."** No. Finite PMUs force multiplexing/scaling, and instrumentation adds distortion.

**"Whole-JVM counters belong solely to the hot method."** No. Class loading, JIT, GC, dataset setup, and other threads are included.

**"A sampled stack gives exact counts of every miss."** No. Sampling estimates locations and distributions.

**"Identically named counters on Intel/AMD/Apple measure the same thing."** Never assume so. Verify definitions, units, and scopes.

**"Without PMUs you cannot study locality."** No. Use working-set sweeps, input patterns, and time/element, labeled clearly as indirect evidence.

**"Optimizing the kernel guarantees end-to-end speedup."** No. Conversion, queues, GC, memory retention, scheduling, and I/O can wipe out kernel gains.

**"One clean benchmark run is enough."** No. Run multiple trials/forks, control the environment, warm up, and report variance.

**"Cutting branch misses by skipping validation is an optimization."** No. Changing safety contracts alters the problem; compare equivalent correctness.

## 33. Practice Exercises and Applied Scenarios

### Scenario A — LLC misses drop yet latency rises

Variant B has 30% fewer LLC load misses than A, yet kernel time rose 15%. A colleague claims the counter is "broken" because fewer misses must run faster.

> **Hint:** The counter may be right while missing the full picture: check retired instructions, branch misses, memory stalls, bandwidth, GC/JIT, and operation count. Compare equal work units and keep time/element primary.

### Scenario B — Random vs. alternating masks

Two masks both have roughly 50% active elements. Mask A alternates `1010...`, while Mask B is seeded random. Why might branchy runtime differ?

> **Hint:** Predictors easily learn alternating patterns yet struggle with uncorrelated random ones. Keep input size, active count, values, and compiled code comparable; measure branch misses **if** supported.

### Scenario C — Turning `if` into mask multiplication

A masked kernel beats branchy on random masks yet loses on all-inactive masks. Why?

> **Hint:** Branchy skips reading `values` when inactive and predicts uniformly; masked still reads and multiplies every element. Compare instructions/element, logical bytes, time, and available counters.

### Scenario D — SoA has fewer misses yet import is too costly

An SoA kernel cuts scan time from 5 ms to 2 ms; each request takes 6 ms to convert AoS→SoA and scans only once.

> **Hint:** Compare 8 ms total against 5 ms before concluding; include export if any. When data is reused across multiple ticks, compute the breakeven point and measure end-to-end.

### Scenario E — Working set fits in cache

A benchmark repeatedly scans 1,024 elements and predicts a 10-million-element streaming pipeline will achieve the same throughput/element.

> **Hint:** Invalid workload scope. Sweep `N` across cache boundaries, rotate buffers, test both cache-hot and streaming, and note PMU availability.

### Scenario F — Unsupported `perf` event

A container reports `not supported` for `LLC-load-misses`. A report writes "0 LLC misses" to fill every column.

> **Hint:** Record `N/A (unsupported)`, never 0. Check `perf list`, permissions, and host PMU support; rely on indirect experiments and timing when counters are absent.

### Scenario G — Socket-wide counter noise

A memory-controller counter reports 80 GB/s while a single-threaded job scans just 100 MB alongside heavy background jobs.

> **Hint:** Controller counters span the socket, not one job. Document scope, measure controlled baselines, isolate workloads, check bytes/op, and retest on a quiet host.

### Scenario H — MPKI across two algorithms

Variant A executes 1B instructions with 10M misses; B executes 2.5B instructions with 8M misses. Compute MPKI for both and explain why B is not guaranteed faster.

> **Hint:** A: 10 MPKI. B: 3.2 MPKI. B has fewer misses yet runs far more instructions; measure wall time and remaining bottlenecks.

### Scenario I — Heavy multiplexing warnings

An engineer puts 20 events into one `perf stat` command; the tool warns events ran only part-time and were scaled.

> **Hint:** Run smaller event groups per invocation across multiple runs and inspect `time running/enabled`. On non-uniform workload phases, scaled counts distort; prioritize hypothesis-critical events.

### Scenario J — TLB misses mistaken for page faults

A colleague sees `dTLB-load-misses` rise and insists the app is reading more from disk.

> **Hint:** TLB misses trigger in-memory page-table walks, not necessarily disk I/O. Check memory mappings, strides, OS page faults, and storage counters separately.

### Scenario K — False sharing across workers

16 workers update 16 distinct counters, yet throughput falls as cores scale. Because each counter has a single writer, the team insists no sharing issue can exist.

> **Hint:** Counters may sit in the same cache line, bouncing line ownership. Test per-thread padded storage and measure coherence/CPU stalls if available, while still checking contention and scheduling.

### Scenario L — Many LLC misses yet running fast

A streaming kernel shows high LLC misses while hitting throughput close to the host's STREAM benchmark ceiling. Should you try eliminating every miss via cache preloading?

> **Hint:** Misses are natural for single-pass streaming data. Prefetching/streaming may already be saturating bandwidth well. Measure end-to-end and preloading overhead rather than optimizing a counter that is not the problem.

### Scenario M — JVM startup skews `perf stat`

A Java program runs a scan lasting a few microseconds; `perf stat` captures full JVM startup, class loading, compilation, and shutdown. Can instruction counts be attributed to the scan?

> **Hint:** No. Use JMH with warm-up/multiple forks and appropriate profilers, lengthen kernel execution, or measure post-warm-up intervals where supported. State scope clearly.

### Scenario N — SIMD tail bug

A vectorized kernel handles `N` divisible by vector width cleanly yet drops trailing elements at `N = W + 1`, making benchmarks look faster.

> **Hint:** That is a bug. Test `N = 0, 1, W-1, W, W+1, 2W-1` against a reference oracle before timing. Never drop results to cut instructions.

### Scenario O — Cross-CPU comparison

A report plots Intel cache misses alongside a similarly named AMD counter on one MPKI comparison chart.

> **Hint:** Verify event semantics, scope, and architecture first. If non-equivalent, report platforms separately and compare user-facing performance on matching workloads; avoid meaningless cross-PMU merges.

### Scenario P — Cache-friendly yet over memory budget

A variant pre-retains many buffers to raise hit rates, cutting kernel time 20% while lifting peak RSS from 600 MiB to 1,200 MiB inside a 1 GiB container.

> **Hint:** Unacceptable for deployment; OOM risk. Reduce retention, chunk data, or cap cache budgets, then re-measure throughput, p99, and memory with identical correctness. Hit rates never override hard system limits.

## 34. Cache, Branch, and Bandwidth Diagnostic Checklist

1. **Define functionality and invariants:** verify correct outputs before timing.
2. **Record workload:** `N`, rounds, active density, mask pattern, and data generation.
3. **Define work unit:** record, entity, chunk, request, or tick.
4. **Measure end-to-end:** throughput, latency, errors, and peak memory as baseline.
5. **Profile time first:** verify hot paths are CPU rather than queues, GC, I/O, or locks.
6. **Write a falsifiable hypothesis** about cache locality, branches, or bandwidth.
7. **Check supported events:** `perf list` / CPU / tool docs.
8. **Never treat unavailable/unpermitted events** as zero counts.
9. **Record CPU/JDK/OS/tool versions**, PMU, environment, and workload.
10. **Record exact event names, units, and scopes** (user/kernel, core/socket/uncore).
11. **Bound measurement intervals**, avoiding mixing startup/JIT/setup into kernel counts unknowingly.
12. **Check PMU multiplexing/scaling** and event active percentages.
13. **Measure small event groups** tailored to one hypothesis.
14. **Compare absolute counts and per-work metrics**, not ratios alone.
15. **Compute IPC with matching cycle/instruction counters** and scopes.
16. **Compute `branch-misses / branches`** only when denominators and semantics align.
17. **Compute MPKI for named events**, never calling every miss an LLC miss.
18. **Never equate `cache-misses` with DRAM accesses** or measured DRAM bytes.
19. **Distinguish logical, cache-level, DRAM, and I/O bandwidths**.
20. **When using IMC counters**, verify bytes/event, channels, sockets, and background noise.
21. **Compare against workload bandwidth references** over matching scopes when needed.
22. **Sweep `N` across working-set sizes**, not just one cache-hot buffer.
23. **Test predictable vs. unpredictable patterns** at comparable active counts.
24. **Compare AoS/SoA on identical fields and data**, testing outputs by ID.
25. **Measure conversion/import/export**, not just one `for` loop.
26. **Test `N = 0, 1` and vector-width tails**, confirming SIMD/scalar equivalence.
27. **Never assume source `if` equals a machine branch**; inspect JIT/disassembly when needed.
28. **Check TLB/NUMA/false sharing** when symptoms fit.
29. **Control CPU frequency, affinity, background load**, and thread counts.
30. **Run warm-up and multiple runs/forks**; report variance rather than cherry-picking the best run.
31. **Without PMUs, run indirect experiments** and label inferences explicitly.
32. **Never add counters with overlapping scopes** or compare cross-architecture events as identical.
33. **Re-verify correctness and the full pipeline** after every layout change.
34. **Assess RAM/GC/tail-latency limits** alongside kernel speedups.
35. **Archive measurement evidence:** commands, seeds, raw counts, histograms, flags, and conclusions.
36. **Add regression checks** on key workloads and machines after rollout.

### Experiment report template to keep

```text
Experiment ID: diag-locality-branch-v1
Goal: verify whether SoA reduces cache stalls in the hot scan.

Platform:
  CPU/model/PMU: <...>
  OS/kernel/JDK: <...>
  Tool/version: <perf/VTune/uProf/...>
  Permissions/counter support: <available events>
  Isolation/NUMA/CPU affinity: <...>

Workload:
  N=<...>, active density=<...>, pattern=<...>
  Data seed=<...>, hot/cold buffers=<...>
  Mode=AOS/SOA/MASKED, rounds=<...>
  Correctness=PASS per expected sum and golden tests

Measurement scope:
  kernel-only / end-to-end / full process
  warm-up=<...>, run count=<...>
  event names=<...>, time enabled/running=<...>

Results:
  throughput=<...> elements/s
  mean/p95/p99=<...> with sample count
  instructions, cycles, IPC=<...>
  branch misses/rate=<... or N/A>
  L1D/LLC misses/MPKI=<... or N/A>
  DRAM bandwidth=<... or N/A, scope/event mapping>
  peak memory/GC=<...>

Decision:
  <ACCEPT/REJECT/INVESTIGATE>
  Evidence: <raw logs, profiles, commit, dataset version>
  Caveats: <multiplex, VM, JIT, sampling, background traffic>
```

The template intentionally allows **N/A**. An experiment with **accurately scoped yet incomplete numbers** is far more useful than a full table padded with guessed counters. If `perf stat` ran over the whole Java process, label it honestly rather than relabeling it `kernel-only PMU` even when Java timers wrap only the kernel.

## Conclusion

**Observing cache misses, branches, and bandwidth when tools support it** turns intuition about locality and memory layout into testable hypotheses. Cache misses show accesses unserviced at a measured tier; branch misses reflect mispredicted control flow as defined by the PMU; bandwidth means nothing until you specify **which bytes, at which layer, in which scope and window**. IPC, miss rates, and MPKI normalize data, yet **never replace wall time, throughput, tail latency, or correctness**.

In DOP, keep **data contracts and processing explicit**, comparing AoS/SoA, sparse/dense layouts, or branchy/branchless kernels over identical input domains. In DOD, test working sets, sequential access, ECS chunks, batching, and SIMD opportunities with real measurements while accounting for conversion, synchronization, and retained memory. **When PMUs are unavailable, never fabricate hardware counters**; use controlled experiments, profiling, and end-to-end measurements with clear inference limits. A sound optimization is not the one with the fewest cache misses, but the one that **preserves outputs, meets system goals, and provides repeatable evidence of real-world benefit**.
