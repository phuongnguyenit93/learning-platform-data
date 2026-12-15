# Out-of-Memory Behavior and Scenario Limits with Epsilon GC (Java 11+)

## 1. Objectives

**Epsilon GC** is a *no-op* garbage collector available in **OpenJDK/HotSpot since Java 11** (JEP 318). It **still services Java object allocations** yet **performs no memory reclamation**: once an object loses all references and becomes garbage, the heap region allocated to it is not reused during the process lifetime.

Therefore, with Epsilon, the question is not merely *"how many live objects remain right now?"* but *"how much total allocation space has been consumed since JVM startup?"*. Even if an application continuously drops references to old arrays, it can still exhaust the heap.

**Key topics of this lesson:**

- How Epsilon allocates and exhausts memory differently from G1/Serial/Parallel.
- Meaning of `-Xms`, `-Xmx`, heap `used/committed/max`, and why payload size cannot serve as an exact OOM threshold.
- Consequences of heap exhaustion: `OutOfMemoryError`, JVM termination and `ExitOnOutOfMemoryError`, plus limits of `catch`/shutdown hooks.
- A complete Java 11 example with **3 modes** — `bounded`, `churn`, `retained` — demonstrating what happens under Epsilon and a normal GC.
- Scenarios where Epsilon **adds value** (memory budget tests, short-lived jobs, controlled benchmarks) and scenarios where it is **unsuitable** (long-lived backends, stream processors, pure leak detection).
- How to run tests in a child JVM, check exit codes/GC flags, and distinguish heap OOM from native memory or container OOM.

**Special Note:** Use only knowledge **still applicable today**. Epsilon remains an **experimental/specialized** option in HotSpot, not a default production collector; examples use only Java 11 public APIs and JVM flags currently supported on compatible HotSpot builds.

## 2. Epsilon Is a No-Op GC, Not a "Very Fast GC"

### 2.1. What Does It Do?

Epsilon manages a heap region for JVM objects, backing the allocator for `new Object()`, `new byte[]`, and allocations required during execution. Allocation still requires available free space.

Core difference: Epsilon **has no mark/sweep, copy, evacuate, or compact phase to reclaim regions occupied by dead objects**. An unreachable object may hold no logical value to the program, yet its space remains consumed inside Epsilon's allocation area.

```text
Java application
    |
    v
request new byte[1 MiB]
    |
    +--- Java heap has space ---> allocation succeeds
    |
    +--- Java heap is full ----> Epsilon does not reclaim
                                   |
                                   v
                             Java heap exhaustion
                             OOME / JVM termination
```

A collector like G1 can attempt to collect garbage, update free heap space, and keep allocating. Epsilon **cannot** perform that step. `System.gc()` does not convert Epsilon into a reclaiming collector and does not allow dead objects' space to be reused.

### 2.2. Three Concepts to Distinguish

| Concept | Meaning | Under Epsilon |
| --- | --- | --- |
| **Allocated bytes / cumulative allocation** | Allocation requests occurring over time, with overhead/alignment | Consumes heap space, no reclamation |
| **Reachable/live objects** | Objects still referenced from GC roots | May be a small fraction of objects created |
| **Heap used** | Heap amount reported in use by the JVM at a snapshot | Tends to grow with allocation; never reduced by GC reclamation |

Do not equate an **unreachable** object with memory **available for reuse** when using Epsilon. They are two distinct concepts.

### 2.3. Churn: Holding Only One Array Yet Still OOMing

Java example:

```java
static volatile byte[] last;

for (int i = 0; i < 100; i++) {
    byte[] buffer = new byte[1024 * 1024];
    buffer[0] = (byte) i;
    last = buffer;
}
```

`last` is overwritten continuously, so previous arrays are no longer referenced by it. Logically, the program retains **roughly one user array at a time**.

- **G1:** can collect older arrays and keep allocating within a small heap.
- **Epsilon:** does not reclaim, so the heap fills up with *all the unreferenced arrays as well*.

```text
-Xmx32m; illustrates the mechanism, not exact heap layout.

After iter 1:  [live A][      free .................. ]
After iter 2:  [dead A][live B][free ............... ]
After iter 3:  [dead A][dead B][live C][free ....... ]
After many iters:
               [dead arrays ...........][live][small free]

When a subsequent allocation lacks space:
               Epsilon OOMs, with no collection to reuse space.
```

**Key takeaway:** OOM under Epsilon **does not by itself prove a memory leak**. A workload generating only **temporary garbage** will still exhaust the heap if cumulative allocation is large enough.

## 3. What Happens When the Heap Runs Out of Space?

### 3.1. Java Heap Exhaustion

If Epsilon cannot allocate an array/object, the JVM may report:

```text
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

This is a **message observed on a HotSpot runtime in testing**, not guaranteed identical wording across every JDK/vendor. The JVM may print a stack trace, a simple termination notice, or other diagnostics depending on flags.

Once the Java heap is exhausted, the application **has no Epsilon reclamation mechanism to recover**. Treat it as a fatal process failure. On many HotSpot Epsilon builds, the process **terminates immediately** instead of letting an OOME pass through a normal handler.

### 3.2. Role of `ExitOnOutOfMemoryError`

HotSpot provides the option:

```text
-XX:+ExitOnOutOfMemoryError
```

When enabled, the VM exits upon encountering `OutOfMemoryError`. With Epsilon, HotSpot typically enables this flag **by default when Epsilon is selected unless explicitly overridden**, because the collector has no way to reclaim consumed space.

Inspect flags on your actual JVM:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -XX:+PrintFlagsFinal -version
```

In a test run, the observed values were:

```text
ExitOnOutOfMemoryError = true
UseEpsilonGC           = true
```

Do not assume HotSpot's handling applies identically to all JVM implementations. Different vendors or releases may show different flag defaults or exit behaviors.

### 3.3. Can You `catch (OutOfMemoryError)` and Continue?

Do not design around that. Even if another configuration lets the exception reach a Java handler, **Epsilon still has no GC reclamation**. Logging, building strings, opening sockets, flushing data, or invoking cleanup callbacks can all require allocation and fail again.

```java
try {
    // An operation that can fill the heap.
} catch (OutOfMemoryError error) {
    // DO NOT assume enough memory remains to log and continue.
}
```

This is an **illustrative anti-pattern**, not reliable recovery code.

Prepare externally to the process instead:

- Child JVM in a separate process with timeouts and resource caps.
- Supervisors/orchestrators detecting non-zero exits.
- Critical tasks equipped with checkpoints, idempotent retries, and transaction boundaries.
- Important metrics/logs flushed **before** the heap nears exhaustion.
- Do not treat JVM shutdown hooks or `HeapDumpOnOutOfMemoryError` as guaranteed to finish after Epsilon OOM.

### 3.4. Exit Codes Are Not Uniform Across JVMs

In an actual run, Epsilon OOM returned **exit code 3**; another G1 heap OOM case returned **exit code 1**. Neither value is **a Java SE contract**.

For automation: verify a **non-zero** exit and confirm the cause from logs/runtime rather than hard-coding a single number as the sole indicator. A non-zero exit caused by `Unrecognized VM option` or a bad classpath **must not be misclassified as an Epsilon OOM test PASS**.

### 3.5. Distinguishing Java Heap OOM from Container OOM Kill

`-Xmx` bounds the **Java heap**, not the Java process's total memory. Beyond the heap are:

- Metaspace / class metadata.
- Thread stacks.
- Code cache / JIT.
- Direct `ByteBuffer` and native allocations.
- JNI, native libraries, runtime bookkeeping.

A container with a tight cgroup limit can have the **OS OOM killer** kill the process before the JVM reports `OutOfMemoryError: Java heap space`. That is a different failure mode requiring inspection of container events, host logs, RSS memory, and exit status.

| Symptom | Data to Inspect |
| --- | --- |
| `Java heap space` under Epsilon | `-Xmx`, heap used, cumulative allocations |
| G1 Java heap OOME | Live set, GC logs, retention, `-Xmx` |
| Direct/native memory issue | RSS, direct buffers, native tracking |
| Container OOMKilled | Cgroup/OS/container event logs |
| Metaspace OOME | Class loading, metaspace limits |

## 4. `-Xms`, `-Xmx`, and Allocation Thresholds

### 4.1. Setting Small Limits for Tests

```text
-Xms32m    # Request ~32 MiB initial heap
-Xmx32m    # Set ~32 MiB maximum limit
```

Setting them equal makes tests easier to compare by removing heap-expansion variance. However, it **does not mean you can allocate exactly 32 arrays of 1 MiB** before hitting OOME.

Java arrays carry object headers and alignment; class loading, runtime helper structures, and TLAB management also consume heap. Thus, the program can run out of room **before reaching 32 MiB of raw payload**.

### 4.2. Heap Metrics via `MemoryMXBean`

Java 11 Public API:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage usage = ManagementFactory
        .getMemoryMXBean()
        .getHeapMemoryUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();
```

This is a **snippet** that belongs inside a class/method. `used` reflects heap usage at read time; `committed` is committed memory; `max` is the heap limit (if available from runtime). **Heap committed does not equal heap used**, and neither equals RSS.

### 4.3. Why Not Assert "Heap Used Increases by Exact MiBs"?

- `byte[1 MiB]` includes header and alignment.
- Other allocations come from libraries, JVM, and logging.
- TLAB waste and allocator policies affect usage.
- JIT/escape analysis may alter actual allocations in certain patterns.
- Metrics read a snapshot rather than a per-line exact byte counter.

In the test, we verify that heap used **increased** when keeping 4 arrays, without asserting an exact increase of `4 * 1024 * 1024`.

## 5. In Which Scenarios Is Epsilon Valuable?

### 5.1. Allocation Budget Testing

For a finite task like parsing/transforming/generating a short report:

1. Run the workload with Epsilon and the planned `-Xmx`.
2. If it finishes, that proves a **specific** workload did not exhaust the heap under that configuration.
3. If it OOMs, cumulative allocations may exceed the budget, even with a small live set.
4. Inspect allocation sources; reduce string conversions, boxing, duplicate buffers, or total work.
5. Re-test with extreme inputs, varied payload sizes, and concurrency.

**Limits:** a passing Epsilon test does not prove "no memory leaks", guarantee safety for every production workload, or prove process RSS ≤ `-Xmx`.

### 5.2. Comparing GC Cost in Benchmarks

Epsilon provides a **baseline without running reclamation cycles** to compare against a GC-enabled collector. Only compare when **both processes complete the exact same amount of work** and Epsilon has sufficient heap.

Do not mechanically assume:

```text
time(G1) - time(Epsilon) = exact GC CPU time
```

Differences can stem from allocators, TLAB, barriers, memory layout, JIT optimizations, heap pressure, or cache behavior. Drawing conclusions requires long enough runs, repeated trials, variance analysis, GC logs, CPU, RSS, throughput, and latency.

### 5.3. Short-Lived Jobs with a Known Budget

A very short job creating a **finite** object volume and exiting right after completion may not need reclamation. Epsilon can reduce overhead in this special case, provided you:

- Measure the **actual** cumulative allocation budget.
- Bound inputs, duration, retries, and concurrency.
- Keep margin for warm-up/class loading/JIT/libraries.
- Have process isolation and recovery on OOM.
- Compare against a normal collector, choosing Epsilon only if benefits are clear.

**Never select Epsilon for a web server, stream processor, or continuous consumer**, as ongoing allocations will exhaust the heap over time even without any retention leak.

### 5.4. Scenario Table

| Scenario | Epsilon Suitable? | Reason |
| --- | --- | --- |
| Unit/integration memory-budget test | Yes, if process-isolated | OOME signals budget exhaustion |
| Micro/short-task benchmark with ample heap | Possibly | Compare performance against collectors |
| Very short batch, bounded input | Possibly, after testing | Total allocations can fit within budget |
| 24/7 HTTP API server | Usually no | Each request keeps allocating |
| Stream pipeline with retries/backpressure | Usually no | Total objects grow over runtime |
| Memory leak profiling / live set | Does not replace normal GC | Epsilon does not reclaim, produces no post-GC heap |
| App needing to stay alive after OOME | No | No reclamation path, typically exits |
| Tightly RAM-limited container without RSS control | High risk | Native + heap can breach the limit |

## 6. Complete Java 11 Program: Three Modes Demonstrating the Mechanics

The example aims for **zero dependencies on the Internet or external libraries**. It requires only a JDK with HotSpot Epsilon GC and a dedicated test directory.

- `bounded`: holds 4 arrays of 1 MiB using Epsilon with a 32 MiB heap and prints array/GC counters.
- `churn`: creates 100 arrays of 1 MiB, with `last` as the sole reference to the workload's newest array. With G1, older arrays can be reclaimed; with Epsilon, total allocation drives toward OOME.
- `retained`: stores all arrays in `HELD`; with a 32 MiB heap, even a normal collector cannot hold 100 MiB of reachable payload.

**Each mode must run in a fresh JVM process.** Do not trigger intentional OOM inside a service JVM or inside the test runner's own process.

### 6.1. File `EpsilonExhaustionLab.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.ArrayList;
import java.util.List;

public class EpsilonExhaustionLab {
    private static final int MIB = 1024 * 1024;
    private static final List<byte[]> HELD = new ArrayList<>();
    private static volatile byte[] last;

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("mode: bounded, churn, or retained");
        }
        String mode = args[0];
        switch (mode) {
            case "bounded":
                runBounded();
                break;
            case "churn":
                runChurn();
                break;
            case "retained":
                runRetained();
                break;
            default:
                throw new IllegalArgumentException(mode);
        }
    }

    private static void runBounded() {
        MemoryMXBean heap = ManagementFactory.getMemoryMXBean();
        long usedBefore = heap.getHeapMemoryUsage().getUsed();

        for (int i = 0; i < 4; i++) {
            byte[] buffer = new byte[MIB];
            buffer[0] = (byte) (i + 1);
            HELD.add(buffer);
        }

        System.out.println("mode: bounded");
        System.out.println("retained arrays: " + HELD.size());
        System.out.println("retained payload MiB: " + HELD.size());
        System.out.println("heap used increased: " +
                (heap.getHeapMemoryUsage().getUsed() > usedBefore));
        long count = 0;
        boolean counterKnown = true;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (gc.getCollectionCount() < 0) {
                counterKnown = false;
            } else {
                count += gc.getCollectionCount();
            }
        }
        System.out.println("GC counter available: " + counterKnown);
        System.out.println("observed GC count: " + count);
    }

    private static void runChurn() {
        System.out.println("mode: churn");
        System.out.println("live user arrays at once: ~1");
        for (int i = 0; i < 100; i++) {
            byte[] b = new byte[MIB];
            b[0] = (byte) i;
            last = b;
        }
        System.out.println("finished allocations: 100");
    }

    private static void runRetained() {
        System.out.println("mode: retained");
        for (int i = 0; i < 100; i++) {
            byte[] b = new byte[MIB];
            b[0] = (byte) i;
            HELD.add(b);
        }
        System.out.println("finished retained allocations: 100");
    }
}
```

### 6.2. Compilation

```bash
javac --release 11 -encoding UTF-8 EpsilonExhaustionLab.java
```

`--release 11` enforces Java 11 source/API compatibility even when compiling with a newer JDK. Epsilon is a JVM-specific GC: not every JVM implementation includes `-XX:+UseEpsilonGC`.

### 6.3. Running `bounded` with Epsilon: Expected Success

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms32m -Xmx32m EpsilonExhaustionLab bounded
```

**Exact stdout in the executed test (6 lines):**

```text
mode: bounded
retained arrays: 4
retained payload MiB: 4
heap used increased: true
GC counter available: true
observed GC count: 0
```

Exit code on the test machine: **0**. The two `GC counter` lines depend on Management MXBean support and the JVM runtime; if a counter is undefined, a different value may appear. Epsilon's invariant remains **no reclamation**.

### 6.4. Running `churn` with G1: Reclaiming Control

```bash
java -XX:+UseG1GC -Xms32m -Xmx32m EpsilonExhaustionLab churn
```

**Verified stdout:**

```text
mode: churn
live user arrays at once: ~1
finished allocations: 100
```

Exit code **0** in that run. Total payload across 100 iterations is 100 MiB, yet only roughly one array is retained in `last`; G1 reclaims older arrays so it fits within a 32 MiB heap.

This is a test result on a specific HotSpot runtime. Do not treat it as a guarantee across different GC flags, heap sizing, CPU pressure, JDK vendors, or workloads.

### 6.5. Running `churn` with Epsilon: Negative Case

**Execute only in a lab/CI environment with process isolation.**

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms32m -Xmx32m EpsilonExhaustionLab churn
```

**Observed output:**

```text
mode: churn
live user arrays at once: ~1
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

Exit code of that run: **3** (non-zero). Expect **failure due to heap exhaustion**; do not hard-code exit=3 across all JDKs. Messages may appear on stderr and take a different form.

Contrast with G1: **retaining roughly one array yet Epsilon still exhausts the heap**. This is visual proof that Epsilon does not reclaim garbage.

### 6.6. Running `retained` with G1: Live Set Over-Budget Control

```bash
java -XX:+UseG1GC -Xms32m -Xmx32m EpsilonExhaustionLab retained
```

In testing, G1 also OOMed with exit code **1**, because the program holds 100 arrays × 1 MiB in `HELD`, exceeding the 32 MiB heap. This is a case of **the actual live set exceeding the budget**, unlike churn. Do not try to assert an exact count of arrays held at failure, as overhead and JVM specifics vary.

| Mode | Collector | Tested Result |
| --- | --- | --- |
| `bounded` | Epsilon | Succeeded, 4 retained arrays, exit 0 |
| `churn` | G1 | Succeeded 100 allocations, exit 0 |
| `churn` | Epsilon | Exhausted heap, non-zero exit |
| `retained` | G1 | Exhausted heap, non-zero exit |

**Key takeaway:** G1 can reclaim churn garbage, yet cannot reclaim arrays kept reachable in `retained`. Epsilon reclaims neither; exhausting the heap under churn **is insufficient** to claim the application has a leak.

## 7. Safe Test Procedure in PowerShell or CI

Run the four Java commands above in **four child processes**. To check exit statuses automatically on Windows PowerShell:

```powershell
java '-XX:+UnlockExperimentalVMOptions' '-XX:+UseEpsilonGC' '-Xms32m' '-Xmx32m' EpsilonExhaustionLab bounded
if ($LASTEXITCODE -ne 0) { throw 'bounded expected success' }

java '-XX:+UseG1GC' '-Xms32m' '-Xmx32m' EpsilonExhaustionLab churn
if ($LASTEXITCODE -ne 0) { throw 'G1 churn expected success' }

java '-XX:+UnlockExperimentalVMOptions' '-XX:+UseEpsilonGC' '-Xms32m' '-Xmx32m' EpsilonExhaustionLab churn
if ($LASTEXITCODE -eq 0) { throw 'Epsilon churn expected failure' }

java '-XX:+UseG1GC' '-Xms32m' '-Xmx32m' EpsilonExhaustionLab retained
if ($LASTEXITCODE -eq 0) { throw 'G1 retained expected failure' }

Write-Output 'Epsilon experiment assertions passed'
```

This is an **illustrative script based on the tested Java commands**, not a substitute for verifying the cause of OOME. In real CI, you should:

1. Run `bounded` first to confirm Epsilon flags are accepted by the runtime; if `bounded` fails to launch, never treat the OOME case as PASS.
2. Confirm negative cases **fail due to heap exhaustion**, not bad classpath/flag syntax/permissions.
3. Enforce timeouts and resource limits.
4. Protect logs, use synthetic inputs, and avoid production secrets.
5. Clean up leftover artifacts/processes upon completion.

In bash with `set -e`, an intentional non-zero OOM command can abort the script. Wrap the command in an `if` check or handle the exit code properly. **Do not swallow every non-zero exit** by unconditionally turning failures into success.

## 8. Inspecting the Collector and Memory with Current JDK Tools

### 8.1. Confirming Epsilon Is Enabled

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms32m -Xmx32m -Xlog:gc -version
```

A tested HotSpot runtime outputs a line resembling:

```text
[...][info][gc] Using Epsilon
```

Timestamps, heap size metrics, and other log lines depend on the runtime. `-Xlog:gc` belongs to unified JVM logging supported since Java 9 and still applicable today.

### 8.2. Confirming OOME Flags

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -XX:+PrintFlagsFinal -version
```

Inspect `UseEpsilonGC`, `ExitOnOutOfMemoryError`, `MaxHeapSize`, and related flags. Epsilon flags are experimental on HotSpot, requiring `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseEpsilonGC`.

### 8.3. Gathering Additional Metrics

You can collect:

- Heap used/committed/max via `MemoryMXBean` or supported JVM diagnostic tools.
- GC events/allocations via JFR on workloads **not intentionally forced to OOM**.
- Process RSS and cgroup usage to understand combined native/heap consumption.
- Elapsed time, throughput, p95/p99 latency, and completed operation counts.
- Startup flags logs and JDK version/vendor so runs can be compared.

**JFR can help observe allocations while Epsilon runs**, yet does not produce a post-GC heap trend like G1. Do not use an Epsilon recording to conclude an object retention leak without an independent method.

## 9. Limits of Epsilon for Measurement and Benchmarking

### 9.1. A Memory Budget Test Is Not a Leak Test

A workload with a **20 MiB peak live heap** that temporarily allocates hundreds of MiB over the process lifetime may run fine with G1 and `-Xmx64m`, yet OOM with Epsilon `-Xmx64m`.

Thus:

- Epsilon verifies the **cumulative allocation budget** of a single run.
- Reclaiming collectors address **live object sets and heap reclamation**.
- When suspecting a leak, inspect GC roots, strong references, cache/queue growth, and post-GC heap trends.
- An Epsilon OOM error message alone does not distinguish dead objects from live ones.

### 9.2. Benchmarks Require Identical Completed Work

When an Epsilon process halts after 30 requests while G1 handles 10,000 requests, never take the elapsed times of the two runs and compare throughput/latency as if they were the same test.

The right approach:

1. Fix inputs, operations, concurrency, and payloads.
2. Size the heap large enough for Epsilon to **complete the entire workload**.
3. Run each GC in a fresh JVM with controlled warm-up/measurement.
4. Collect allocations, CPU, RSS, timing, p95/p99, and GC logs.
5. Repeat across multiple runs and check variance/confidence.
6. Exclude negative OOM runs from normal performance figures.

**Never claim `time(G1) - time(Epsilon)` equals exact GC CPU cost**: collectors affect allocators/heap barriers/cache locality/JIT. Epsilon merely provides a test baseline under different conditions.

### 9.3. Do Not Try to "Fix" It by Raising the Heap Forever

If an application allocates continuously and total work cannot be bounded, increasing `-Xmx` **only delays** Epsilon OOM. The fix for long-running services is a **reclaiming** collector, or splitting batches into bounded, sufficiently budgeted JVM processes with controlled lifecycles/restarts.

## 10. Common Mistakes

| False Claim | Why False | Fix |
| --- | --- | --- |
| "Epsilon is very fast so it still reclaims GC." | It does not reclaim | Understand no-op collector semantics |
| "Unreachable objects are automatically freed." | Epsilon never reuses that space | Track cumulative allocations |
| "`System.gc()` will save Epsilon." | Has no collection mechanism | Pick a reclaiming collector |
| "Epsilon OOM definitely means a leak." | Churn also OOMs without retaining old arrays | Contrast retained vs temporary objects |
| "`-Xmx32m` = 32 arrays of 1MiB." | Heap overhead, alignment, runtime allocations | Treat `-Xmx` strictly as a heap capacity limit |
| "No GC pauses means zero pauses." | Scheduling, I/O, JIT, safepoints remain | Measure end-to-end latency |
| "You can catch OOME and keep running." | VM may exit; no reclamation | Fail fast, supervisor/checkpoint |
| "Epsilon OOM exit code must be 3." | Not guaranteed across VMs/versions | Check non-zero + root cause |
| "`-Xmx` bounds total process memory." | Native/RSS sit outside heap | Monitor container/process memory |
| "Bounded Epsilon pass = production safe." | Inputs/retries can exceed budget | Stress test and test extreme inputs |
| "An OOMing Epsilon run still benchmarks against G1." | Work completed is not equivalent | Compare only completed workloads |
| "`HeapDumpOnOOME` always writes a dump." | VM termination, permissions, disk, native failure can block it | Do not depend on a final hook |
| "Switch GC mid-run with `System.gc()`." | Collector is chosen at JVM startup | Run separate JVM processes |
| "Normal GC always saves the retained case." | Live set can exceed heap max | Reduce retention / size capacity properly |
| "Native Image `--gc=epsilon` is a HotSpot command." | Different toolchain syntax | For HotSpot, use `UseEpsilonGC` properly |

## 11. Exercises

**Exercise 1 — Churn and retention.** Why does `churn` succeed with G1 yet exhaust the heap under Epsilon?  
*Answer:* G1 can reclaim older arrays, while Epsilon cannot.

**Exercise 2 — Live set.** Why does `retained` cause G1 to OOM at 32 MiB as well?  
*Answer:* `HELD` retains 100 arrays totaling roughly 100 MiB of payload, which cannot be reclaimed.

**Exercise 3 — Exit behavior.** If a script sees exit=3, can it conclude with certainty that Epsilon OOM occurred?  
*Answer:* No. You must verify flags, runtime, output, and the specific error.

**Exercise 4 — Heap vs RSS.** Why can a process use more RAM than `-Xmx`?  
*Answer:* Metaspace, threads, native allocations, direct buffers, and code cache reside outside the heap.

**Exercise 5 — Recovery.** What is better than catching OOME inside the process?  
*Answer:* Child processes/supervisors, idempotent retries, checkpoints, and pre-failure memory-budget control.

**Exercise 6 — Measurement.** Can an Epsilon OOM be used as proof that there is no cache leak?  
*Answer:* No. You need retained references and post-GC heap trends under a reclaiming collector.

**Exercise 7 — Benchmarking.** When can Epsilon and G1 be compared?  
*Answer:* Same inputs, same total completed work, heap large enough for Epsilon to finish, JDK/version/flags recorded, and multiple repeated measurements.

**Exercise 8 — Real load.** Why is a continuous service unsuitable for Epsilon even when request objects live only a few ms?  
*Answer:* Every request keeps allocating with no reclamation, so the cumulative budget will run out.

## 12. Checklist Before Choosing Epsilon

- [ ] Goal is a test, benchmark, or very short job, not an indefinitely running backend.
- [ ] Runtime genuinely supports Epsilon (`UseEpsilonGC` is an experimental HotSpot flag).
- [ ] Flags `-XX:+UnlockExperimentalVMOptions`, `-XX:+UseEpsilonGC`, and `-Xmx` are configured correctly.
- [ ] Checked `ExitOnOutOfMemoryError` on the target runtime.
- [ ] Have a **total allocation** budget plus margin for runtime overhead.
- [ ] Bounded inputs, concurrency, retries, and job lifetime.
- [ ] Negative OOM tests run in isolated child processes.
- [ ] Process exit handling is in place instead of relying on catching/final hooks.
- [ ] Distinguish Java heap OOME from native/container OOM.
- [ ] Do not treat Epsilon OOM as proof of a memory leak.
- [ ] Benchmarks compare equal amounts of completed work.
- [ ] GC/heap/CPU/RSS metrics and JDK version are recorded.
- [ ] No secrets/PII are included in OOM tests or diagnostic dumps.

## 13. Takeaways and Official Documentation

**Epsilon allocates without reclaiming**; thus it can exhaust the heap even when the application retains only a single live object at a time. **When the heap runs out, the JVM may report OOME and terminate**, and Epsilon has no reclamation step to recover. This is useful for testing memory budgets, yet represents a fundamental limit for long runs.

The four cases of `EpsilonExhaustionLab` were run with `javac --release 11` and a 32 MiB heap: Epsilon `bounded` succeeded, G1 `churn` succeeded, Epsilon `churn` exhausted the heap, and G1 `retained` exhausted the heap. They clarify that **cumulative allocation differs from retained live set**.

**Official references still applicable:**

1. [OpenJDK JEP 318 — Epsilon, A No-Op Garbage Collector](https://openjdk.org/jeps/318).
2. [Oracle JDK 11 Release Notes — JEP 318 Epsilon](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html).
3. [Oracle Java 11 — Java launcher options](https://docs.oracle.com/en/java/javase/11/tools/java.html).
4. [OpenJDK source — UseEpsilonGC remains present in GC flags](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/gc_globals.hpp).
5. [OpenJDK Epsilon implementation — ExitOnOutOfMemoryError](https://cr.openjdk.org/~shade/8232051/webrev.01/src/hotspot/share/gc/epsilon/epsilonArguments.cpp.html).
6. [Oracle Java 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html).
7. [Oracle Java 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html).
8. [Oracle JDK 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html).

**Command scope:** HotSpot Epsilon uses `-XX:+UseEpsilonGC`. Do not substitute **GraalVM Native Image** `--gc=epsilon` instructions directly into a `java` command, as that belongs to a different deployment tool and format.