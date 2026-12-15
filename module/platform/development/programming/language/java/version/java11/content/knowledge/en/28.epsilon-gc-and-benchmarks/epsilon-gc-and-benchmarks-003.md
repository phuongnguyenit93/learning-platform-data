# Short-Lived Programs or Predictable Allocation Volume (Epsilon and Measurement — Java 11)

**Epsilon GC** is a **no-op** garbage collector introduced in **Java 11** under **JEP 318**. Unlike G1 or Serial GC, Epsilon **allocates on the Java heap but performs no collection to reclaim regions occupied by dead objects**. Even when an object is no longer reachable, the heap space used to allocate it is not reused by Epsilon via GC. When insufficient heap space remains for an allocation, the JVM hits `OutOfMemoryError`; some HotSpot builds will terminate the process immediately.

This sounds disadvantageous, yet there are two situations worth considering:

1. **Very short-lived programs**: running a task with bounded input size, completing, and **exiting the process** before the heap runs out.
2. **Workloads with predictable/measurable total allocation**: using Epsilon to **verify a lifetime allocation budget** or establish a control baseline in profiling when you want to exclude garbage collection activity.

**Key point:** with Epsilon, you must care about **total heap bytes allocated since JVM startup**, not merely the amount of objects currently alive (*live heap*) at a given moment.

For example, a program that creates a total of 100 MiB of temporary arrays without keeping references can run on G1 with `-Xmx32m` thanks to GC memory reclamation, yet **cannot** automatically run on Epsilon with the same heap. Epsilon does not reuse allocated memory regions, even if the live set at the end is only a few KiB.

**Current status:** Epsilon is an **experimental** HotSpot/OpenJDK feature, not a recommended default GC for long-running applications. Examples in this lesson were compiled with `javac --release 11` and run on a modern JDK where Epsilon flags remain supported. Do not use legacy Java mechanisms or deprecated VM options.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the Epsilon no-op collector, its allocation mechanism, and why there is no memory reclamation.
2. Distinguish **total/lifetime allocations**, **live set**, **heap used**, **heap committed**, and process RSS.
3. Identify workloads truly suitable for Epsilon: short-lived CLIs/batches/jobs with bounded inputs and lifetimes.
4. Explain why "short-lived" does not guarantee "low allocation".
5. Enable Epsilon using `-XX:+UnlockExperimentalVMOptions` and `-XX:+UseEpsilonGC`.
6. Use `-Xms`, `-Xmx`, and `-Xlog:gc` to control and verify the execution configuration.
7. Estimate an allocation budget covering payload, object overhead, startup/framework allocations, TLAB slack, and safety margin.
8. Compile and run Java 11 demos that complete under Epsilon and compare against G1.
9. Write a budget guard using `long` and `Math.multiplyExact`, understanding why it is only an **estimate**.
10. Test intentional OOME in an isolated subprocess without harming real workloads.
11. Distinguish using Epsilon for **GC measurement/control** from using a profiler to locate allocation sites/retained objects.
12. Recognize limits: startup, page touching, concurrency, `Cleaner`, resource cleanup, container memory, and JVM/vendor differences.

## 2. How Epsilon Works

```text
Java program
    |
    v
new byte[] / new Object / framework allocations
    |
    v
Epsilon allocates from the Java heap
    |
    +--> Object stays reachable -> occupies allocated heap region
    |
    +--> Object becomes unreachable -> still NOT reclaimed
    |
    v
Subsequent allocations consume remaining unused heap
    |
    +--> Space available -> continues running
    |
    +--> Out of space -> OutOfMemoryError / JVM may exit
```

Epsilon has no mark/copy/compact cycles like reclaiming collectors. It is **not an "ultra-low-pause collector that still reclaims"**; it omits reclamation altogether.

| Question | Epsilon GC | Reclaiming Collector Such as G1 |
| --- | --- | --- |
| Allocates objects? | Yes | Yes |
| Reclaims unreachable objects? | **No** | **Yes** |
| GC pauses due to collection? | Performs no normal collection | May occur |
| Temporary objects losing references | Used heap is still not reused | Can be reclaimed by GC |
| Total allocations exceed heap limit | Prone to OOME | Can keep running if enough objects die in time |
| Memory budgeting basis | **Lifetime allocation** plus overhead/margin | Peak live set, allocation rate, and collector policy |
| Best suited for | Short/bounded jobs, profiling/testing | Most services, long-running applications |
| Status | Experimental | G1 is a widely supported general collector |

Do not interpret "no GC pauses" as "zero latency". The JVM still incurs startup, JIT, class loading, thread scheduling, page faults, TLAB effects, safepoints for other reasons, and I/O. Removing collection can help a measurement isolate **GC work**, but does not prove Epsilon is the best choice for every workload.

## 3. Why Can Short-Lived Programs Fit?

A **short-lived job** has a clear lifecycle:

```text
Process start -> create bounded data -> process -> save results -> exit
```

Examples:
- A CLI transforming a single small file with a size limit.
- A utility generating a report over at most a few thousand records.
- A job/command running one finite batch and then exiting.
- A test fixture or utility that runs once and exits.
- A processing task isolated into its own process with a clear heap limit and a watchdog.

If **total allocation from startup to exit** is smaller than the heap budget with margin to spare, skipping collection over a very brief duration may be acceptable. **Process memory is reclaimed by the operating system when the process exits**; it is not Epsilon running GC at the end.

### "Short" Does Not Mean "Low Allocation"

A program that runs for only 2 seconds yet creates gigabytes of temporary buffers can fill a 64 MiB Epsilon heap immediately. Conversely, a CLI running for 10 seconds that creates a total of 12 MiB of Java objects can fit inside a 64 MiB heap, provided startup/runtime overhead is small enough.

**The decisive factor is not merely duration in seconds, but allocation rate multiplied by process lifetime plus all overhead**.

### What Must a Bounded Workload Constrain?

- Maximum input/file/request size.
- Maximum number of records/items.
- Maximum size per object/buffer.
- Maximum threads/concurrency.
- Number of batches **one JVM** is allowed to process.
- Error/retry branches that can generate additional allocations.
- Framework initialization, dependency graph, and background caches.
- JVM flags, JDK vendor/version, architecture, and container memory limit.

If a program accepts arbitrary inputs without bounding allocations, **do not** choose Epsilon simply because everyday data "is usually small".

## 4. Distinguishing Total Allocation, Live Heap, and RSS

| Metric | Meaning | Under Epsilon |
| --- | --- | --- |
| **Logical payload bytes** | Sum of `array.length` or bytes by app logic | Only one portion of heap footprint |
| **Actual Java allocations** | Java heap bytes used for arrays/objects, including headers/alignment | Not reclaimed when objects die |
| **Live heap / live set** | Objects still reachable from GC roots | Can be tiny even when Epsilon's heap is nearly full |
| **Heap used** | Heap memory the JVM reports as in use | Generally grows with cumulative allocation, with stepping/accounting granularity |
| **Heap committed** | Heap capacity committed with the OS | Does not equal live heap |
| **`-Xmx`** | Maximum Java heap | Not the entire process memory limit |
| **RSS** | Physical memory of the process/container | Also includes native memory, stacks, metaspace, code cache, direct buffers |

Do not take `Runtime.totalMemory() - Runtime.freeMemory()` and treat it as **live objects**. Under Epsilon, used heap still includes regions of objects that are already unreachable yet cannot be reclaimed. `System.gc()` **does not make Epsilon start reclaiming them**.

### Budget Calculation

```text
Total lifetime heap allocation
  ~= startup Java allocations
    + sum(application allocations in all stages)
    + framework/library Java allocations
    + allocations on all worker threads
    + object headers and alignment
    + allocator/TLAB slack and measurement overhead

Required usable heap
  > worst-case observed/predicted total lifetime consumption
    + safety reserve
```

This is a **mental model**, not a byte-exact JVM guarantee. An array with `length=8192` bytes typically consumes **more than 8192 bytes** on the heap due to header and alignment. Exact figures depend on compressed references, JVM, object alignment, TLAB behavior, and JIT.

### Why Does the Heap Not "Reset" After Each Batch?

Suppose an Epsilon process handles 10 batches, each creating 8 MiB of temporary objects and dropping all references before the next batch. Logically, the live set may be small, yet lifetime allocations still total about **80 MiB plus overhead**. **Clearing a `List`, setting variables to `null`, or returning from a method does not make Epsilon reclaim the heap**.

If you want each batch to start with a fresh heap region tied to process lifetime, you must design **each batch in a new process** (weighing startup/IPC overhead), or use a normal reclaiming GC for a multi-batch process. Do not blindly assume restarting processes is optimal: measure it.

## 5. Enabling Epsilon on HotSpot/OpenJDK

Epsilon remains **experimental**. Command to select the collector:

```sh
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xmx64m -cp . Main
```

`Main` here is an **illustrative compiled class name**, with no `Main.java` source file included in this lesson. `UnlockExperimentalVMOptions` must precede `UseEpsilonGC`.

You can verify which collector the JVM uses via logging:

```sh
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc -cp . Main
```

A log line may look like:

```text
[0.007s][info][gc] Using Epsilon
```

The timestamp is **illustrative**; logs on other JVMs may include additional warnings or heap occupancy lines. When running G1 as a control:

```sh
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc -cp . Main
```

The log will indicate G1 as the collector if the runtime accepts the flag. Do not enable Epsilon and G1 simultaneously in the same JVM.

### Flags to Understand

| Flag | Role | Notes |
| --- | --- | --- |
| `-XX:+UnlockExperimentalVMOptions` | Unlocks experimental VM options | Required for Epsilon |
| `-XX:+UseEpsilonGC` | Selects the no-op GC | Not the default |
| `-Xmx64m` | Maximum Java heap around **64 MiB** | Does not cap RSS |
| `-Xms64m` | Initial heap around 64 MiB | Matching `-Xmx` can avoid heap resizing |
| `-Xlog:gc` | Logs collector name and GC-related messages | Not an allocation profiler |
| `-XX:+AlwaysPreTouch` | Touches heap pages at startup | Can avoid later page faults but **increases startup time** |

For a **very short** program, `AlwaysPreTouch` can cost more time than it saves. Epsilon in some HotSpot builds may suggest trying that option, yet **do not apply it mechanically**. Evaluate total startup-to-exit time, memory footprint, and container constraints.

**Runtime distinction:** GraalVM **Native Image** also has a no-op Epsilon GC selected differently, typically at build time via `--gc=epsilon`. In this lesson we discuss the **HotSpot Java VM running bytecode**, not Native Image.

## 6. Example 1 — Short Job Completing Successfully Under Epsilon

The program below creates **1,500 arrays of 8 KiB each**, touches one byte, and does not intentionally retain the arrays after the loop. A `volatile` field creates an observable reference assignment to reduce the likelihood of JIT eliminating allocations entirely in the example.

Create **`EpsilonShortJob.java`**:

```java
public final class EpsilonShortJob {
    private static final int ITEMS = 1_500;
    private static final int BLOCK = 8 * 1024;
    private static volatile byte[] last;

    public static void main(String[] args) {
        long payload = 0L;
        long check = 0L;
        for (int i = 0; i < ITEMS; i++) {
            byte[] bytes = new byte[BLOCK];
            bytes[0] = (byte) i;
            last = bytes; // Observable escape discourages allocation elimination.
            payload += bytes.length;
            check += bytes[0] & 255;
        }
        last = null;

        System.out.println("Items processed: " + ITEMS);
        System.out.println("Array payload bytes: " + payload);
        System.out.println("Checksum: " + check);
        System.out.println("Kept array references: 0");
        System.out.println("Completed: true");
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 EpsilonShortJob.java
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc -cp . EpsilonShortJob
```

**Program stdout (excluding JVM log lines):**

```text
Items processed: 1500
Array payload bytes: 12288000
Checksum: 187290
Kept array references: 0
Completed: true
```

This is **verified output** using `javac --release 11` and a HotSpot-compatible JDK 24 build with Epsilon. Log lines such as `Using Epsilon` and `Heap: ... used` may differ in timestamps, heap numbers, and wording.

### Meaning of the Output

- `ITEMS × BLOCK = 1500 × 8192 = 12,288,000` bytes of **logical payload**, excluding object headers.
- `Checksum: 187290` is a deterministic calculation from the written bytes.
- `last = null` drops the field reference; "Kept array references: 0" **does not mean the allocations were reclaimed by Epsilon**.
- The program completes because **total lifetime allocation fits within the 64 MiB heap** in the test environment.
- The JVM still has startup/runtime heap overhead beyond the 12,288,000 bytes of arrays.

Run a G1 control:

```sh
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc -cp . EpsilonShortJob
```

**The five lines printed by Java code are identical** on the tested JVM. G1 can reclaim unreachable objects if needed; Epsilon does not reclaim. Do not draw speed conclusions merely because both runs finished.

## 7. Example 2 — Budget Guard Before Running a Bounded Batch

A finite batch allows precomputing the **payload portion**. This lesson uses an illustrative assumption of **64 bytes overhead per array** and a **16 MiB reserve**. This is only an **illustrative estimate**, not a universal HotSpot/Java upper bound. In production, measure the worst case and include all framework allocations in the budget.

Create **`EpsilonBudgetJob.java`**:

```java
public final class EpsilonBudgetJob {
    private static volatile byte[] last;

    public static void main(String[] args) {
        final long count = 1_200L;
        final long blockSize = 4_096L;
        final long assumedOverheadPerArray = 64L;
        final long reserve = 16L * 1024 * 1024;
        long payload = Math.multiplyExact(count, blockSize);
        long estimate = Math.addExact(
                Math.multiplyExact(count, blockSize + assumedOverheadPerArray),
                reserve);
        long maxHeap = Runtime.getRuntime().maxMemory();
        boolean allowed = estimate < maxHeap;

        System.out.println("Planned payload bytes: " + payload);
        System.out.println("Estimated with reserve bytes: " + estimate);
        System.out.println("Estimate below max heap: " + allowed);
        if (!allowed) {
            throw new IllegalStateException("Budget exceeded; lower workload");
        }
        for (int i = 0; i < count; i++) {
            byte[] buffer = new byte[(int) blockSize];
            buffer[0] = (byte) i;
            last = buffer;
        }
        last = null;
        System.out.println("Batch completed: true");
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 EpsilonBudgetJob.java
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -cp . EpsilonBudgetJob
```

**Verified stdout:**

```text
Planned payload bytes: 4915200
Estimated with reserve bytes: 21769216
Estimate below max heap: true
Batch completed: true
```

Calculation:
- `1200 × 4096 = 4,915,200` payload bytes.
- `1200 × (4096 + 64) = 4,992,000` bytes with assumed overhead.
- `16 × 1,048,576 = 16,777,216` reserve bytes.
- Total estimate is **21,769,216 bytes**, below `-Xmx64m` in the tested environment.

**Why `Math.multiplyExact`?** With large inputs, `int` multiplication easily overflows and corrupts the check. `long` and `Math.multiplyExact` detect arithmetic overflow instead of silently wrapping. For apps accepting user parameters, you must still validate `count > 0`, `blockSize > 0`, max count, and ranges before allocating.

### This Guard Does Not Guarantee No OOME

`Runtime.getRuntime().maxMemory()` reports maximum heap capacity, not "current free capacity". The `estimate` variable does not know all:
- Startup allocations already consumed.
- Objects additionally created by libraries/frameworks inside the loop.
- Parallel worker threads.
- TLAB slack, object alignment, and JIT behavior.
- Error paths, string formatting, logging.
- Mid-batch class loading or cache initialization.

Therefore, **the guard is a preliminary gate**, while true safety must be proven with **worst-case runtime tests and a safety margin**. If total lifetime allocations cannot be bounded, a reclaiming collector is usually a better choice than Epsilon.

## 8. Example 3 — Same Source, Yet Epsilon OOMEs While G1 Completes

This example is strictly for **an intentional lab/process test**. It creates 4,096 `byte[65536]` arrays in a loop. In each iteration, `observer` is reassigned, so older arrays do not need to be kept permanently. Nonetheless, total payload generated is **256 MiB**, exceeding the `-Xmx64m` heap.

Create **`EpsilonExhaustionDemo.java`**:

```java
public final class EpsilonExhaustionDemo {
    private static volatile byte[] observer;

    public static void main(String[] args) {
        System.out.println("Pressure test started");
        for (int i = 0; i < 4_096; i++) {
            byte[] bytes = new byte[64 * 1024];
            bytes[0] = (byte) i;
            observer = bytes;
        }
        observer = null;
        System.out.println("Pressure test completed");
    }
}
```

### 8.1. G1 Completes in the Test

```sh
javac --release 11 -encoding UTF-8 EpsilonExhaustionDemo.java
java -Xms64m -Xmx64m -XX:+UseG1GC -cp . EpsilonExhaustionDemo
```

**Verified stdout in the G1 test:**

```text
Pressure test started
Pressure test completed
```

G1 can reclaim older arrays once unreferenced, continuing allocation inside the 64 MiB heap even though **cumulative payload** exceeds 64 MiB.

### 8.2. Epsilon Terminates Due to Heap Exhaustion

```sh
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -cp . EpsilonExhaustionDemo
```

**Program stdout before failure in the test:**

```text
Pressure test started
```

An observed JVM message:

```text
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

The process exits with a **non-zero exit code** and **does not** print `Pressure test completed`.

**Do not treat exact wording/count as an invariant:** OOME messages, termination points, JVM exit policies, and overhead depend on version/vendor/options. Some HotSpot Epsilon builds default to **exiting on OOME**; do not design recovery assuming `catch (OutOfMemoryError)` will always execute.

### What This Test Proves

- Both runs use **the exact same Java code**.
- G1 has a GC mechanism to reclaim temporary arrays, so it completed in the experiment.
- Epsilon does not reclaim, so it exhausted the heap before processing all 4,096 arrays.
- **Epsilon OOME is not proof of a memory leak** — the program does not intentionally retain all arrays, yet cumulative allocation is high.
- **Users must not run this test inside a production service**. Test in a subprocess with bounded `-Xmx`, monitor the exit code, and do not attach it to critical data.

## 9. How to Measure Properly with Epsilon

### What Epsilon Helps Verify

1. **How high is total heap allocation pressure?** Across phases under Epsilon, heap consumption generally rises with cumulative allocations.
2. **Does the job finish within the current heap budget?** Exit status/OOME acts as a stress-test signal.
3. **Does GC work account for a significant share of the workload?** Use a controlled comparison against G1/another collector.
4. **Does a short task benefit without collection?** Measure total startup-to-exit time across multiple runs, not just the loop section.
5. **Do startup/heap reservation costs matter?** Compare `-Xms`, `-Xmx`, and `AlwaysPreTouch` on one fixed machine.

### What Does Epsilon Not Provide by Itself?

- Full **allocation call stacks** for every object: requires JFR/JMC or an appropriate profiler.
- **Retained size/GC root paths** of long-lived objects: requires heap dumps/MAT and an appropriate collector/measurement policy.
- **Exact byte count of Java objects** if merely summing `array.length`: misses headers, alignment, and other allocations.
- **Execution speed unaffected by JIT:** warmup/compilation/safepoints still occur.
- **Total process RSS limit:** `-Xmx` bounds only the Java heap, leaving native memory outside.
- **Guarantee of zero pauses of any kind:** Epsilon runs no GC collection, yet the process still has pauses for other reasons.

### Low-Bias Benchmark Plan

| Factor | Practice |
| --- | --- |
| JDK | Use identical vendor/version and appropriate flags |
| Input | Identical data, item counts, concurrency |
| Heap | Record `-Xms`/`-Xmx`, container memory limit |
| Startup vs steady state | Measure separately or record end-to-end clearly |
| JIT | Warmup/multiple runs; never rely on a single run |
| GC logs | Confirm `Using Epsilon` or `Using G1` |
| Epsilon budget | Must be large enough to finish when measuring performance |
| OOME tests | Isolate separately, expect non-zero exit |
| Results | Report median, variance, RSS/heap, and throughput/latency |
| Analysis | Do not extrapolate results from a few `Heap ... used` lines |

**Do not compare one "GC-free" Epsilon run with one G1 run that "happened to GC" and claim X% improvement.** For microbenchmarks, use **JMH** with proper setup, combining JFR/profilers when needed. For short CLIs, measure startup-to-exit time because startup may dominate total duration.

## 10. Lifecycle, `Cleaner`, and Off-Heap Resources

With Epsilon, there is no collection to trigger certain GC/reachability-dependent cleanup mechanisms. Therefore:
- Do not rely on finalization or `Cleaner` running "promptly" to free files/sockets/native memory.
- Do not expect `System.gc()` to lower heap usage.
- Do not treat `WeakReference` or soft caches as an automatic "RAM-flushing" mechanism handled by Epsilon.
- Do not use reference clearing as a way to reset the heap within the same process.
- Use `try-with-resources`, `close()`, and explicit lifecycle management.

Valid snippet inside a method that already has `java.nio.file.Path path` and handles `IOException`:

```java
try (java.io.InputStream in = java.nio.file.Files.newInputStream(path)) {
    // Bounded data processing; after the block, the stream is closed.
}
```

This is not a standalone runnable Java file. Closing resources properly does not depend on any collector. When the process exits, the OS reclaims process memory, yet flushing/closing I/O and preserving business transactions remain the application's responsibility.

## 11. Common Mistakes

1. **"Epsilon collects very fast."** False: it **does not collect**.
2. **"Short jobs will definitely run."** False if total allocations exceed the heap.
3. **"Only a small peak live set is needed."** False: you must account for cumulative lifetime allocation.
4. **"Unreferenced objects are reclaimed by Epsilon."** False.
5. **"`System.gc()` resets Epsilon's heap."** False.
6. **"Clearing a `List` between batches lowers used heap."** There is no GC reclamation.
7. **"`-Xmx` equals the entire process limit."** False: native memory, stacks, and metaspace are separate.
8. **"`array.length` is the object's heap size."** Excludes header/alignment.
9. **"The 16 MiB reserve in the demo is a universal standard for all JVMs."** False: illustrative only.
10. **"Epsilon is enabled automatically in Java 11."** False: requires experimental flags.
11. **"Epsilon suits a 24/7 API server."** Generally no: lifetime allocation is unbounded.
12. **"Epsilon OOME proves a memory leak."** False: temporary allocations also exhaust the heap.
13. **"OOM can always be caught to keep running."** No: Epsilon may terminate the JVM.
14. **"Enabling `AlwaysPreTouch` definitely makes short jobs faster."** No: startup overhead can be large.
15. **"One benchmark run suffices to prove Epsilon is faster."** False: repetition and controls are needed.
16. **"Rely on GC to close files/sockets instead of `close()`."** False: manage resources explicitly.
17. **"Take G1 memory results and assume Epsilon needs the same."** False: G1 reclaims while Epsilon does not.
18. **"Knowing the batch count is always enough to size memory."** Object graphs, frameworks, parallel threads, and error paths also allocate.
19. **"It can run indefinitely because temporary objects are tiny."** Total allocated bytes will still eventually exceed the limit.
20. **"HotSpot `-XX:+UseEpsilonGC` is the same as GraalVM Native Image `--gc=epsilon`."** They are two different environments.

## 12. Practice Exercises

### Exercise 1 — Choosing Suitable Workloads

For each case, decide whether Epsilon is worth testing and state the conditions: a CLI processing a 20 MB file and exiting; a 1,000-row batch; a service handling HTTP requests all day; an unbounded stream worker; a job running 2 seconds while creating 5 GB of arrays.

### Exercise 2 — Short Allocations

Run `EpsilonShortJob.java` under Epsilon and G1. Why do both print `Kept array references: 0` yet Epsilon still keeps allocated heap occupied? If `ITEMS` is increased 10x, how might the situation change?

### Exercise 3 — Calculating a Budget

A batch has 2,000 `byte[4096]` arrays. Calculate the payload. Add an assumed 64 bytes/array overhead and a reserve of your choice; list at least five unaccounted allocation sources and how to measure them on a real runtime.

### Exercise 4 — Budget Guard

Run `EpsilonBudgetJob.java` with `-Xmx64m`, and try a lower budget in a test environment. When does the program reject before running? Why does the guard still not guarantee avoiding OOM?

### Exercise 5 — OOM Control Comparison

Run `EpsilonExhaustionDemo.java` in isolated subprocesses with G1 and Epsilon. Observe exit codes and console output. Do not assert exact OOME wording; record JDK vendor, version, heap flags, and outcomes.

### Exercise 6 — Batches Without Reset

Suppose the same Epsilon process runs 10 batches, each creating 8 MiB of temporary arrays without retaining references. Roughly how much total payload was created? Why can you not use a small live set to claim `-Xmx32m` is enough?

### Exercise 7 — Startup Testing

Measure a short program with and without `-XX:+AlwaysPreTouch`, `-Xms = -Xmx`; record CPU, RSS, and total startup-to-exit latency across multiple runs. When does pre-touch help and when does it hurt?

### Exercise 8 — Does Epsilon Replace a Profiler?

If Epsilon OOMEs with a 64 MiB heap, how do you find which methods create too many objects? When do you use a JFR allocation flame graph versus a heap dump/GC-root analysis?

### Checklist

- [ ] Understand **JEP 318**, Epsilon no-op GC since Java 11.
- [ ] Know Epsilon is **experimental** and only enabled intentionally.
- [ ] Distinguish cumulative allocation from live set.
- [ ] Budget heap for the **entire lifetime** of the JVM, not solely on peak live set.
- [ ] Use `-Xmx`, `-Xms`, `-Xlog:gc`, and the two experimental flags.
- [ ] Successfully run the three Java 11 demos and understand every stdout line and OOM path.
- [ ] Avoid treating payload length as actual heap allocation.
- [ ] Bound inputs, concurrency, and batch counts; test worst-case and add a margin.
- [ ] Never use Epsilon by default for long-running services.
- [ ] Never rely on `System.gc()` or `Cleaner` to automatically clean up resources.
- [ ] Benchmark with multiple runs and within proper scope.

## 13. Official and Still-Applicable Documentation

1. [JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): goals, mechanism, and designed use cases since Java 11.
2. [Oracle Java 11 Release Notes](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): confirms Epsilon as an experimental no-op GC introduced in JDK 11.
3. [Oracle Java 11 GC Tuning Guide](https://docs.oracle.com/en/java/javase/11/gctuning/): context on collector selection by throughput, latency, and footprint.
4. [Oracle Java 11 java command](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xmx`, `-Xms`, `-Xlog`, and VM options.
5. [Oracle Java 25 java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): reference for JVM memory options on modern JDKs.
6. [OpenJDK — HotSpot Epsilon GC source](https://github.com/openjdk/jdk/tree/master/src/hotspot/share/gc/epsilon): implementation and tuning options that may vary across JDKs.
7. [Java SE 11 — Runtime](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Runtime.html): `maxMemory`, `totalMemory`, `freeMemory`; note they do not measure retained heap.
8. [OpenJDK JMH](https://github.com/openjdk/jmh): proper benchmarking methodology when evaluating GC cost/throughput.

**Conclusion:** Epsilon is a deliberate choice for **short-lived programs or reliably bounded total allocations**, and a **measurement/control tool for GC activity**. Because there is no reclamation, even unreferenced objects consume Java heap until process exit. Size `-Xmx` based on **total lifetime allocations plus overhead and safety margin**, bound workloads, test worst-case scenarios, and do not use Epsilon as a GC replacement for long-running servers.