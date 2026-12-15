# Epsilon GC: Non-Reclaiming Behavior and Controlled Testing Purposes in Java 11

**Parent topic:** Epsilon and measurement  
**Prompt:** Non-reclaiming GC and controlled testing purposes  
**Scope:** JEP 318, HotSpot's no-op garbage collector mechanism, allocation and Java heap exhaustion, JVM launch flags in Java 11, distinguishing allocation rate from live set, allocation budget testing, measuring GC impact, handling OutOfMemoryError in a separate process, experimental limits, and comparison with reclaiming collectors. Present only **knowledge still applicable today**; do not recommend using deprecated flags/collectors or treating Epsilon as a default GC for production operation.

**Epsilon GC** (JEP 318, introduced in Java 11) is a **non-reclaiming garbage collector** (*no-op garbage collector*). It supports the JVM in **allocating objects on the Java heap**, but **does not mark/collect and reuse heap regions of objects that are no longer referenced**. Once the heap allocation budget is exhausted, the JVM can raise an `OutOfMemoryError` and **terminate the process**. Therefore, Epsilon is primarily a tool for **testing, measurement, runtime research, and verifying memory budgets under controlled conditions**, not a general GC choice for long-lived Java services.

Key point: **"No GC" does not mean "no memory usage"**. Epsilon still has an allocator, heap bookkeeping, thread-local allocation buffers, and normal JVM activity; it only omits the *reclamation* mechanism of the Java heap. This is precisely why Epsilon is useful for isolating part of the GC overhead in experiments, while remaining dangerous if run on workloads with continuous garbage generation.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences between **allocation**, **object reachability**, **heap reclamation**, and **process termination**.
2. Distinguish Epsilon from G1 and collectors that actually collect garbage.
3. Enable Epsilon with the correct syntax on **HotSpot Java 11**: `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`, and set `-Xms`/`-Xmx` intentionally.
4. Understand why `System.gc()` cannot turn Epsilon into a reclaiming collector and why dropping references does not free heap space for subsequent allocations.
5. Create tests **with bounded heap and iteration counts**; isolate intentional memory-exhaustion cases into a Java **child process**, without disrupting the main service or test runner.
6. Read collector and heap information via `ManagementFactory`/`MemoryMXBean`/`GarbageCollectorMXBean`, and inspect GC logs with `-Xlog:gc=info`.
7. Compare the same workload under G1 and Epsilon, without **extrapolating** that "Epsilon is always fastest".
8. Distinguish total allocations from **live set**, and allocation pressure detection from confirming an actual memory leak.
9. Design performance, footprint, and OOME tests with time/resource limits, including CI, subprocess exit codes, and cleanup.
10. Identify cases where **Epsilon should not be used**: long-running services, runtimes with unbounded lifetimes, jobs without an allocation budget, and workloads relying on GC-triggered cleanup.

## 2. What Does Epsilon "Not Reclaiming" Mean?

A reclaiming GC such as G1 can find objects that are no longer reachable from GC roots and reclaim their memory regions to allocate new objects. Epsilon **does not do that**.

For example, in the following program:

```java
byte[] previous = new byte[1024 * 1024];
previous = null;
byte[] next = new byte[1024 * 1024];
```

This is a snippet, not a runnable class. After `previous = null`, the first object may no longer be reachable, but **Epsilon does not reclaim the 1 MiB that was allocated**. The second object requires **additional** heap space. If repeated enough times, the application can run out of heap even though at any given point it only holds a reference to one small object.

This is fundamentally different from "the application has a memory leak": a program may **not retain old references** yet still exhaust the heap under Epsilon because that is the **intentional design of the collector**. You must not conclude "memory leak" merely from a rising heap graph when running Epsilon.

### 2.1 Memory Handling Flow

```text
Application: new Object()/new byte[]
               |
               v
         Epsilon allocator
               |
      Space left in heap?
          /               \
        Yes                No
         |                   |
  Return new object     Heap exhausted
         |                   |
  Reference lost             v
         |              OutOfMemoryError /
         v              process termination
  No reclamation             |
         |                   v
  Allocated space is    Run ends, heap is
  not reused within     returned to the OS
  the same JVM          when the process exits
```

Epsilon's heap still has a **finite capacity** determined by the JVM and `-Xmx`/ergonomics. Epsilon does not "move objects onto the stack" and does not allocate infinitely into native RAM without bound. The GC measurements in this lesson apply to the **Java heap**, not every source of JVM memory usage.

### 2.2 Comparison Table

| Property | Epsilon GC | Reclaiming Collector, e.g., G1 |
|---|---|---|
| Allocate objects on heap | Yes | Yes |
| Identify/reclaim unreachable objects | **No** | Yes |
| Heap allocation after dropping references | Continues increasing toward allocation budget | Can reuse reclaimed regions |
| Stop-the-world due to **garbage collection cycles** | No normal collection cycles | May have pauses/GC phases depending on collector |
| `System.gc()` to recover heap | **Does not reclaim** | Can request GC, with no absolute guarantee of behavior/timing |
| GC pressure in a long-lived app | Leads to heap exhaustion if allocation continues | GC attempts to reclaim collectible regions |
| Common use cases | Measurement/testing, very short jobs with a proven footprint | Services, long batches, general workloads |
| When heap is exhausted | Can terminate the JVM due to OOME | Can throw OOME if no room remains for live objects or heap is too small |
| "Faster" conclusion | Cannot conclude without measuring | Cannot conclude without measuring |

Epsilon removes **reclamation** cost, but does not guarantee the elimination of all safepoints, allocation, memory commit, synchronization, JIT, or other performance effects. Do not call it "the most efficient garbage collector for every application".

## 3. Origin and Support Status

**JEP 318 — Epsilon: A No-Op Garbage Collector** was integrated in **JDK 11** to provide a minimal GC mechanism that handles allocation without reclaiming memory. In HotSpot Java 11, Epsilon is marked **experimental**; experimental options must be explicitly unlocked to enable it. This is **not** a deprecated feature merely because it carries the experimental label: it remains useful in modern testing workflows and JVM research, though it is **not intended as a general production GC choice**.

On some modern JDK releases, Epsilon is still provided and still tied to experimental flags. However, collector availability, startup warnings, and flag behavior **depend on version/vendor/VM**; you must verify against the target JVM itself. Do not assume OpenJ9, HotSpot, and GraalVM/native runtimes interpret every flag identically.

### 3.1 Command to Enable Epsilon on HotSpot Java 11

```bash
javac --release 11 -encoding UTF-8 EpsilonNoReclaimDemo.java

java -Xms32m -Xmx32m \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseEpsilonGC \
  EpsilonNoReclaimDemo
```

The trailing `\` is **Bash-style shell** syntax; on Windows PowerShell, run the same command on **a single line**, or use PowerShell's backtick continuation appropriately. The four demos in this lesson use single-line commands for easy copying across environments.

Meaning:

- `-XX:+UnlockExperimentalVMOptions` unlocks HotSpot experimental options. **Place it before** `-XX:+UseEpsilonGC` so the JVM processes the flag properly.
- `-XX:+UseEpsilonGC` selects the no-op collector.
- `-Xms32m` sets the initial heap to 32 MiB.
- `-Xmx32m` caps the maximum heap at 32 MiB; use a small value for demos in a **separate test process**.
- Setting `-Xms` equal to `-Xmx` avoids variance from heap resizing and makes measurements easier to control; in return, initial commit/footprint may increase.
- `--release 11` only ensures **Java 11-compatible** APIs/classfiles when compiling; it does not turn the current runtime JDK into Java 11.

**Do not use this configuration for a service serving live users**: 32 MiB is only a technical example, and Epsilon will not collect objects even if you raise `-Xmx` to gigabytes.

### 3.2 Verifying the JVM Uses the Right Collector

You can enable GC logging:

```bash
java -Xms32m -Xmx32m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc=info -version
```

On a supporting HotSpot build, startup logs include information like **`Using Epsilon`**; output varies across JDKs/vendors and may print additional warnings/suggestions regarding memory pre-touch and heap sizing. In Java code, inspect `ManagementFactory.getGarbageCollectorMXBeans()` and the collector name; this is how demos 1 and 2 detect Epsilon during testing.

**Do not enable two conflicting collectors in the same command** (such as Epsilon and G1) and assume the JVM will create a hybrid mode. Run **two separate processes** with separate flags if you want to compare them.

### 3.3 Vendor-Specific Flag Names

On HotSpot, use `-XX:+UseEpsilonGC`. Some other VMs, such as Eclipse OpenJ9, have their own **no-GC** policy (`-Xgcpolicy:nogc` or compatible options published by the vendor). They may share a similar goal, but **flag names are not guaranteed to be portable across VMs**. This lesson verifies HotSpot with Epsilon; if a VM rejects the flag, confirm the VM vendor first rather than blindly copying a flag noted in a blog post for another environment.

## 4. Valid Use Cases Today

### 4.1 Performance Baseline Without the GC Reclamation Portion

To evaluate GC overhead, you can run an allocation-bounded workload under a standard GC and under Epsilon with:

- The same binary/app version/JDK build and hardware.
- The same input dataset, number of operations, and object size distribution.
- The same `-Xms`/`-Xmx` and other startup flags where appropriate.
- Controlled warm-up, JIT compilation, pinning/thermal conditions, and thread count.
- Measuring throughput/latency/CPU/allocations/heap/GC logs.
- Ensuring the Epsilon workload **does not hit heap exhaustion**, as that invalidates the comparison.

The goal is to find a **reference point without GC reclamation**, not to advertise "zero latency" for all JVM components. Epsilon can differ from G1 in allocators, barriers, and heuristics, so **the runtime difference cannot be interpreted purely as G1 pause time**. If you need reliable microbenchmarks, use a maintained framework like **JMH** with multiple forks/repetitions rather than relying on a single `System.nanoTime`.

### 4.2 Allocation Budget and Memory Pressure Testing

Epsilon helps turn a question from "Can GC keep up with cleanup?" into "How much allocation did this program request before completing?". For example, a batch job must finish within a controlled **allocation budget**. If a new code version unexpectedly creates too many temporary objects, it can exceed the configured threshold.

This tests **allocation pressure**, not exact live memory. If an application retains only 1 MiB of state yet allocates 100 MiB per iteration and discards it all, Epsilon still counts all of it against the heap budget, whereas a reclaiming GC can handle it by reusing memory.

Two scenarios can be run:

1. **Positive:** a job bounded to N operations with a sufficiently large heap must complete with exit code 0.
2. **Negative:** a job forced to allocate beyond the heap in a child process, expecting Epsilon to stop unsuccessfully; record this as an **intentionally designed** test, not an unexpected system failure.

### 4.3 Testing JVM/GC Integration Behavior

JEP 318 also serves the development and testing of JVM/GC interface components: allocators, heap initialization, allocation boundaries, logging/monitoring, and certain error paths. This is work for JVM/tooling engineers, not functionality to put into normal business code.

### 4.4 Very Short Jobs with a Proven Footprint

There may be batch/command-line jobs that run for only a few milliseconds or seconds, allocate little, whose **entire execution** has been measured to fit within the heap budget without needing reclamation before process exit. When the JVM terminates, the OS reclaims the process's memory. In such highly specific cases, Epsilon **may** be worth testing, provided you evaluate OOME/latency/host capacity risks and keep a fallback plan. **Do not** recommend enabling Epsilon by default for servers, request processors, continuous job workers, or applications with unbounded runtime.

## 5. Important Misconceptions

| Misconception | Reality |
|---|---|
| "No-op" means no heap is needed | Epsilon still manages allocations on the heap |
| Objects that lose references will be reused | **There is no reclamation** |
| `System.gc()` can rescue Epsilon | It does not make Epsilon collect garbage |
| Epsilon is a standard tool for detecting memory leaks | It records **total allocations**, without distinguishing garbage from live objects |
| Having only one live object prevents OOME | OOME can still occur due to all previously allocated objects |
| No GC pause means no pauses at all | JIT, safepoints, OS scheduling, and I/O still occur |
| Epsilon is always faster than G1 | Must benchmark the same workload; Epsilon also has allocator/commit costs |
| You can catch OOME and continue running normally | Unsafe; the JVM may **actively terminate** |
| `-Xmx` limits total process RAM | `-Xmx` primarily limits Java heap, not total RSS/native memory |
| Flags are identical across all JVMs | HotSpot/OpenJ9/vendors differ |
| Heap not full means no memory pressure | Native memory, thread stacks, direct buffers, and other limits still exist |
| Running Epsilon 24/7 is how to disable GC overhead | With unbounded allocation, heap exhaustion is inevitable |
| Without GC, references/cleanup work like other GCs | Many operations depending on reclamation/reference processing do not run on a normal schedule |

## 6. Demo 1 — Dropping References Without Heap Reclamation

This program uses Epsilon with a 32 MiB heap. It creates 160 arrays of 64 KiB each, totaling **10 MiB of allocations**. The static volatile variable `latest` keeps only the newest array so the JIT does not eliminate all allocations as dead code. Older arrays are no longer held by the program, yet Epsilon does not reclaim them. It then calls `System.gc()` and observes that heap used does not decrease.

The test **does not retain a list of 160 arrays**; therefore, heap growth is not caused by an application collection holding them. It directly demonstrates the difference between *unreachable* and *reclaimed*.

Save as **`EpsilonNoReclaimDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public class EpsilonNoReclaimDemo {
    static volatile byte[] latest;

    static long usedHeap() {
        return ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getUsed();
    }

    static boolean epsilonSelected() {
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        return collectors.stream().anyMatch(
                bean -> bean.getName().toLowerCase(
                        java.util.Locale.ROOT).contains("epsilon"));
    }

    public static void main(String[] args) {
        boolean epsilon = epsilonSelected();
        long before = usedHeap();
        for (int i = 0; i < 160; i++) {
            byte[] block = new byte[64 * 1024];
            block[0] = (byte) i;
            latest = block; // only the most recent block remains reachable
        }
        long afterAllocations = usedHeap();
        System.gc(); // cannot make Epsilon reclaim unreachable objects
        long afterExplicitRequest = usedHeap();

        System.out.println("epsilon-selected=" + epsilon);
        System.out.println("used-increased-over-8MiB="
                + (afterAllocations - before >= 8L * 1024 * 1024));
        System.out.println("explicit-request-did-not-reclaim="
                + (afterExplicitRequest >= afterAllocations));
        System.out.println("last-block-length=" + latest.length);

        if (epsilon && (afterAllocations - before < 8L * 1024 * 1024
                || afterExplicitRequest < afterAllocations)) {
            throw new AssertionError("Unexpected Epsilon heap behavior");
        }
    }
}
```

Compile/run:

```bash
javac --release 11 -encoding UTF-8 EpsilonNoReclaimDemo.java
java -Xms32m -Xmx32m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC EpsilonNoReclaimDemo
```

**Verified stdout on an OpenJDK build supporting Epsilon** (compiled Java 11-compatible):

```text
epsilon-selected=true
used-increased-over-8MiB=true
explicit-request-did-not-reclaim=true
last-block-length=65536
```

Explanation:

1. `epsilon-selected=true`: `GarbageCollectorMXBean` contains a collector named Epsilon. Results depend on VM/vendor; this demo targets HotSpot with Epsilon.
2. `used-increased-over-8MiB=true`: 160 allocations of 64 KiB arrays equal 10 MiB; measurement observes used heap increasing by more than 8 MiB, even though the app only holds the last array.
3. `explicit-request-did-not-reclaim=true`: after `System.gc()`, heap used does not decrease; this is the expected behavior of a no-op GC.
4. `last-block-length=65536` confirms the final array remains reachable, preventing the compiler from optimizing away all allocation results.

**Do not turn a single measurement into a byte-for-byte law:** `MemoryMXBean.getHeapMemoryUsage().getUsed()` is an observational metric; differences can arise from JVM overhead, allocator/TLAB, compiler modes, and JDK/vendor. Reliable tests should focus on direction of change and contracts, not asserting "used increased by exactly 10,485,760 bytes". Also do not assume normal GCs will immediately lower `getUsed` the instant `System.gc()` is called: many collectors have their own policies and timing.

## 7. Demo 2 — Stopping Before a Safety Budget Instead of Hitting OOME

In a bounded benchmark tool, a safer approach than pushing the JVM to heap exhaustion is **stopping early based on a high-water mark**. The demo uses:

- Maximum heap 32 MiB, initial 32 MiB.
- A loop of **at most 1,000** allocations of **256 KiB** arrays.
- A soft ceiling at 60% of `maxMemory()`.
- Before each allocation, check `used + BLOCK_BYTES + 4 MiB reserve >= soft ceiling`; stop if reached.
- Retain `latest` to confirm real objects are created, without keeping previous arrays.
- Do not attempt to catch OOME or actively restart within an already exhausted heap.

Save as **`EpsilonBudgetGuardDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

public class EpsilonBudgetGuardDemo {
    static volatile byte[] latest;
    private static final int BLOCK_BYTES = 256 * 1024;
    private static final long RESERVE_BYTES = 4L * 1024 * 1024;

    public static void main(String[] args) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        long maxHeap = Runtime.getRuntime().maxMemory();
        int completed = 0;
        boolean budgetStopped = false;

        for (int i = 0; i < 1000; i++) {
            long used = memory.getHeapMemoryUsage().getUsed();
            long softCeiling = (maxHeap * 60L) / 100L;
            if (used + BLOCK_BYTES + RESERVE_BYTES >= softCeiling) {
                budgetStopped = true;
                break;
            }
            byte[] block = new byte[BLOCK_BYTES];
            block[0] = (byte) i;
            latest = block; // intentionally discard the previous block
            completed++;
        }

        boolean epsilon = ManagementFactory.getGarbageCollectorMXBeans()
                .stream().anyMatch(bean -> bean.getName().toLowerCase(
                        java.util.Locale.ROOT).contains("epsilon"));
        long after = memory.getHeapMemoryUsage().getUsed();
        System.out.println("epsilon-selected=" + epsilon);
        System.out.println("budget-stopped=" + budgetStopped);
        System.out.println("processed-positive=" + (completed > 0));
        System.out.println("processed-under-1000=" + (completed < 1000));
        System.out.println("heap-under-max=" + (after < maxHeap));
        System.out.println("still-reachable=" + (latest != null));

        if (!epsilon || !budgetStopped || completed <= 0
                || completed >= 1000 || after >= maxHeap
                || latest == null) {
            throw new AssertionError("Expected bounded Epsilon allocation");
        }
    }
}
```

Compile/run:

```bash
javac --release 11 -encoding UTF-8 EpsilonBudgetGuardDemo.java
java -Xms32m -Xmx32m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC EpsilonBudgetGuardDemo
```

**Verified stdout:**

```text
epsilon-selected=true
budget-stopped=true
processed-positive=true
processed-under-1000=true
heap-under-max=true
still-reachable=true
```

Meaning: `budget-stopped=true` shows **a soft budget check** stops the job before 1,000 allocations. `heap-under-max=true` confirms that at the time of measurement, the heap had not been exhausted. This is **not** an absolute memory guard sufficient for every application: the JVM can allocate more between measurements, multiple threads can allocate concurrently, and metadata and runtime allocations still consume space. For production/CI, include a **substantial heap reserve, operation limits, watchdog timeouts, and isolation**, rather than trusting a single `MemoryMXBean` condition and assuming OOME is impossible.

The 60% threshold and 4 MiB reserve are deliberate test parameters, not a universal formula for all heaps and operating systems. For real batches, calculate **worst-case allocations + safety margin**, measure on the exact deployment JDK/JVM version, and keep a fallback plan.

## 8. Demo 3 — The Same Workload Completes with G1 While Epsilon Stops Due to Heap Exhaustion

This is the clearest illustration of **no reclamation**. The program keeps a reference to only **one final array**, yet over its lifetime it creates up to 1,024 arrays of 256 KiB—a theoretical total allocation demand of about **256 MiB**, exceeding `-Xmx32m` without reclamation.

- When run with **G1** and a 32 MiB heap, older arrays become unreachable and the collector can reclaim them to complete all 1,024 iterations. Actual test result: the program prints `probe-completed=true`, exit code 0.
- When run with **Epsilon** and a 32 MiB heap, cumulative allocations exhaust the heap, and the JVM terminates with `OutOfMemoryError: Java heap space`. Actual test result: the Epsilon process exits with a **non-zero exit code**.
- The exact number of allocations completed before failure, warning lines, specific exit code, and timing of OOME **can vary** across JVMs/versions/startups/flags. Do not assert an exact iteration N or an exact exit code 3.

Save as **`EpsilonExhaustionProbe.java`**:

```java
public class EpsilonExhaustionProbe {
    static volatile byte[] latest;

    public static void main(String[] args) {
        System.out.println("probe-started=true");
        for (int i = 0; i < 1024; i++) {
            byte[] block = new byte[256 * 1024];
            block[0] = (byte) i;
            latest = block;
        }
        System.out.println("probe-completed=true");
    }
}
```

Compile:

```bash
javac --release 11 -encoding UTF-8 EpsilonExhaustionProbe.java
```

**Run only inside an isolated child process/CI runner**, not in a service JVM. The commands below run two separate tests with a 32 MiB heap:

```powershell
# PowerShell: each java invocation starts a separate JVM, without reusing the heap.
java -Xms32m -Xmx32m -XX:+UseG1GC EpsilonExhaustionProbe
$g1Exit = $LASTEXITCODE

java -Xms32m -Xmx32m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC EpsilonExhaustionProbe
$epsilonExit = $LASTEXITCODE

Write-Output ("g1-exit-zero=" + ($g1Exit -eq 0))
Write-Output ("epsilon-exit-nonzero=" + ($epsilonExit -ne 0))
```

**Verified core output:**

```text
probe-started=true
probe-completed=true
probe-started=true
Terminating due to java.lang.OutOfMemoryError: Java heap space
g1-exit-zero=True
epsilon-exit-nonzero=True
```

The `Terminating due to...` lines are **stderr/console output from HotSpot** in the test environment, not printed by Java code; wording may vary. The last two boolean lines reflect the independent exit codes of the two JVMs. On Bash/Linux, use `$?` immediately after each `java` command to capture the corresponding exit status; PowerShell uses `$LASTEXITCODE`.

### 8.1 Why Not Try/Catch OOME in the Same Process?

HotSpot Epsilon may enable `ExitOnOutOfMemoryError` by default or terminate the JVM upon heap exhaustion. Thus a block like:

```java
try {
    // Unbounded allocation...
} catch (OutOfMemoryError error) {
    // Do not rely on this to recover and keep the service running.
}
```

is merely a **cautionary snippet**, not a solution. Even if the JVM throws an exception that Java code can catch, continuing in a nearly out-of-memory process carries risks (logging, exception handling, threads, and cleanup themselves require allocations). Place heap-exhaustion tests in a **separate process**, bound `-Xmx`/time/OS resources, and treat the **exit code** as the outcome. Do not use `-XX:+CrashOnOutOfMemoryError` for simple demos and avoid generating huge heap dumps unless truly needed.

### 8.2 Controlling Risks of Negative Tests

1. Do not run on a production host or inside the same JVM holding live data being processed.
2. Use a small bounded heap; avoid allocating native/direct buffers or spawning thousands of threads.
3. **Cap** the allocation count (1,024) rather than using an infinite loop.
4. Use a runner with timeouts/cancellation, resource quotas, and minimal file permissions.
5. Do not reuse OOME log results as proof of a memory leak bug.
6. Do not rely on exact error message text for automation; check exit status and appropriate Epsilon JVM markers.
7. Do not run too many heap-exhaustion child processes in parallel, as their combined footprint can still put RAM pressure on the host machine.

## 9. Demo 4 — Measuring the Same Workload Under Epsilon and G1

When the goal is to compare GC cost, you must ensure both collectors perform **the exact same work**. The demo creates 400 arrays to warm up the code path, then measures 1,000 allocations of 4 KiB arrays. Each array is assigned to the `volatile` variable `latest` so object creation has an observable effect; a checksum is accumulated as a sanity check. It reads completed collection count via `GarbageCollectorMXBean.getCollectionCount()` and elapsed time via `System.nanoTime()`.

**This is a harness demonstrating how to verify a workload**, **not a reliable production benchmark**: 400 allocations is not a proper JMH warm-up, and a single timing loop can be skewed by JIT, scheduler, power management, CPU cache, and JVM startup. Never publish performance ratios from a single run.

Save as **`EpsilonCompareWorkloadDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Locale;

public class EpsilonCompareWorkloadDemo {
    static volatile byte[] latest;

    static long allocate(int iterations) {
        long checksum = 0L;
        for (int i = 0; i < iterations; i++) {
            byte[] block = new byte[4096];
            block[0] = (byte) (i & 127);
            latest = block;
            checksum += block[0];
        }
        return checksum;
    }

    static long completedCollections() {
        long total = 0L;
        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getCollectionCount() >= 0) {
                total += bean.getCollectionCount();
            }
        }
        return total;
    }

    public static void main(String[] args) {
        boolean epsilon = ManagementFactory.getGarbageCollectorMXBeans()
                .stream().anyMatch(bean -> bean.getName()
                        .toLowerCase(Locale.ROOT).contains("epsilon"));

        allocate(400); // warm up this invocation path, not a calibrated JMH warmup
        long beforeGcCount = completedCollections();
        long start = System.nanoTime();
        long checksum = allocate(1000);
        long elapsedNanos = System.nanoTime() - start;
        long afterGcCount = completedCollections();

        System.out.println("epsilon-selected=" + epsilon);
        System.out.println("iterations=1000");
        System.out.println("checksum=" + checksum);
        System.out.println("elapsed-positive=" + (elapsedNanos > 0));
        System.out.println("gc-count-did-not-increase="
                + (afterGcCount == beforeGcCount));
        System.out.println("last-block-bytes=" + latest.length);

        if (checksum != 62252L || elapsedNanos <= 0
                || latest.length != 4096) {
            throw new AssertionError("Invalid workload result");
        }
        if (epsilon && afterGcCount != beforeGcCount) {
            throw new AssertionError("Epsilon unexpectedly collected");
        }
    }
}
```

Compile:

```bash
javac --release 11 -encoding UTF-8 EpsilonCompareWorkloadDemo.java
```

Run two separate JVMs:

```bash
java -Xms32m -Xmx32m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC EpsilonCompareWorkloadDemo
java -Xms32m -Xmx32m -XX:+UseG1GC EpsilonCompareWorkloadDemo
```

**Verified stdout, Epsilon first then G1:**

```text
epsilon-selected=true
iterations=1000
checksum=62252
elapsed-positive=true
gc-count-did-not-increase=true
last-block-bytes=4096
epsilon-selected=false
iterations=1000
checksum=62252
elapsed-positive=true
gc-count-did-not-increase=true
last-block-bytes=4096
```

This result illustrates a metric-reading trap: **G1 can also show `gc-count-did-not-increase=true`** for a small workload that does not trigger collection pressure. Thus, "neither recorded a GC cycle during the measured window" **does not** allow concluding that Epsilon has better latency. You must choose an appropriate workload/measurement and use multiple forks/trials.

`checksum=62252` ensures the calculation in the demo matches 1,000 iterations. The line `elapsed-positive=true` only confirms positive measured time—**do not treat fluctuating nanosecond timings as a fixed oracle**; real numbers must be collected using a proper measurement framework in the target environment.

## 10. Controlled Performance Measurement: What Should Be Recorded?

Before comparing, define the question: "latency due to GC pause?", "CPU spent in GC?", "heap allocation budget?", "slow file/serialization?", or "live heap memory leak?". Epsilon helps answer some of these questions, but **does not conflate them**.

### 10.1 Metrics to Keep Separate

| Metric | Recorded With | Limitation |
|---|---|---|
| Heap maximum | `Runtime.getRuntime().maxMemory()` | Not equal to RSS or machine RAM |
| Heap used at checkpoint | `MemoryMXBean.getHeapMemoryUsage().getUsed()` | A snapshot; includes overhead, not just live objects |
| GC collection count | `GarbageCollectorMXBean.getCollectionCount()` | May be -1 when unsupported; varies by collector |
| GC collection time | `getCollectionTime()` or GC logs | Does not replace total latency/performance |
| Total allocation rate | Appropriate JFR `jdk.ObjectAllocation*` or profiler | Event availability/sampling/overhead depend on JDK/config |
| Wall-clock time | `System.nanoTime()`/JMH | Affected by warm-up, JIT, and scheduling |
| Throughput | Requests/work items per second | Must ensure same input and correctness |
| Tail latency | p95/p99 across multiple samples | Cannot infer from a single-run average |
| CPU utilization | OS/process metrics | Does not isolate GC cost alone |
| RSS/native memory | OS/JVM native-memory tooling | Does not reflect Java heap alone |
| Peak allocation budget | Epsilon + dataset/boundary tests | Does not prove live-set size or leaks |
| Object lifetime | Profiling/reachability analysis | Epsilon does not reclaim, so it does not classify lifetimes |

**Heap maximum** `-Xmx` does not cap native direct buffer memory, metaspace, code cache, stack memory, JNI/native allocations, and other RSS contributors. An Epsilon program can hit native memory issues before Java heap runs out. In container environments, consider the **container memory limit** alongside heap flags.

### 10.2 Designing Repeatable Tests

1. Record exact `java -version`, `javac -version`, vendor, CPU, OS, core count, memory quota, commit/branch, and input dataset.
2. Use the same JVM build, heap bounds, hardware, and binary across comparisons; vary **one deliberate factor** such as GC.
3. Do not run competing benchmarks concurrently for CPU/RAM/IO if a fair comparison is required.
4. Separate JVM startup, class loading, JIT warm-up, and measured steady-state phases.
5. Run multiple forks/repetitions and report median/percentiles/variance, not a single snapshot.
6. Ensure **computation results** match; a checksum in a demo serves as a minimal check but does not replace business assertions.
7. Prevent dead-code elimination: if objects are created solely for measurement and never used, JIT may optimize the allocations away; use an observable sink/blackhole properly.
8. Track event counts/heap used/GC count and code paths on both sides; Epsilon has no reclaimed events, and G1 may not collect if the test is too small.
9. Set timeouts, heap/resource limits, and result validation logic; run OOME tests in subprocesses.
10. Keep reports of completed runs separate from partial/failed runs; never mix fast/slow timings from killed processes into successful benchmark results.

### 10.3 Pre-Touch and Heap Commit

Epsilon may suggest setting `-Xms` equal to `-Xmx` or `-XX:+AlwaysPreTouch` to avoid heap resize/commit hiccups during measurement, but **not every test needs these flags enabled**. Pre-touch can **increase startup time and committed RSS**; it changes the very thing being measured. If a benchmark includes startup, keep flags consistent and report them clearly. Do not run pre-touch with a massive `-Xmx` on a shared machine just to "optimize".

### 10.4 GC Logs and JFR

Use `-Xlog:gc=info` to confirm the collector and GC information. With a normal GC, collection cycles appear when workload pressure is sufficient; with Epsilon, you see collector startup but **no reclamation cycles**. Do not use the absence of GC log cycles as proof that the app is not allocating: allocations still occur, as shown in Demo 1.

JFR can help inspect allocation events and GC events for analysis, but requires proper event types and threshold/period settings; do not assume JFR event sets or sampling behave identically across vendors/JDKs. If a test requires exact allocated byte counts, use a verified profiler/measurement methodology; Epsilon is a supporting tool, not a perfect counter for every object.

## 11. Epsilon and Memory Leaks: Two Different Questions

A memory leak in Java is usually **unintended reference retention** causing the live set not to shrink even though GC could otherwise reclaim it. Epsilon, by contrast, **does not reclaim unreachable objects** even when the application is written properly. Therefore, under Epsilon:

```text
Memory used increase
  = cumulative allocations
    + allocator/JVM overhead
    - no recovered Java-heap memory
```

That is only an intuitive model, **not** an exact byte measurement formula. If you use Epsilon to test whether code creates many temporary objects, you are measuring **allocation behavior**, not proving all objects are live or retained.

How to distinguish them in practice:

- **Allocation pressure:** measure bytes/objects allocated per request or unit of work, allocation rate hotspots, and profiling; Epsilon can make heap pressure signals clearer.
- **Retained memory/leak:** run with a reclaiming collector, use heap dumps/dominator trees/object reference analysis, and measure live set after appropriate cycles.
- **Native leak:** use OS metrics/native memory tracking or corresponding tools; `-Xmx` and Epsilon do not detect this directly.
- **Resource leak:** file descriptors, sockets, threads, and direct buffers do not necessarily manifest as Java heap OOME along the same path; use resource tracking and explicit closing.

Never propose running Epsilon for days to "wait and see a leak"; a healthy application that allocates normally will still exhaust the heap. That is a **result with zero diagnostic information for classifying memory leaks**.

## 12. Impact on Reference Processing and Cleanup

With a reclaiming GC, certain operations involving `WeakReference`, `SoftReference`, `PhantomReference`, or cleanup tasks may be triggered when the collector determines appropriate reachability. **Epsilon has no regular collection cycles**, so do not assume GC-dependent cleanup routines will run on time or run before JVM exit.

Practical consequences:

- Do not base correctness logic on `System.gc()` or "object death" events under Epsilon.
- Close files/sockets/streams explicitly using `AutoCloseable`/`try-with-resources` rather than waiting for GC cleanup.
- For direct/native memory, follow lifecycle management contracts and close closeable resources; lacking GC can also put pressure on native memory not fully reflected in the Java heap.
- Do not use finalization as a primary mechanism—this design pattern is no longer recommended in modern Java.
- For short-lived jobs, do not assume all cleanup hooks/finalizers/cleaners have certainly executed before the OS reclaims the address space on process exit.

**You do not need to understand every detail of reference processing to use Epsilon in tests**, but you must know that library reliance on GC can make an experiment unrepresentative of a production GC.

## 13. When NOT to Use Epsilon

| Workload | Why Unsuitable |
|---|---|
| Continuous HTTP server | Each request typically creates temporary objects; heap only grows |
| Unbounded queue/consumer | No guaranteed lifetime/allocation budget |
| Multi-hour batch with variable input | Can exceed allocation estimates |
| Workload with large uncontrolled native memory | `-Xmx` does not manage total RSS |
| Service requiring self-recovery from OOME | Epsilon may terminate the process |
| Application relying on reference processing for resource cleanup | No GC reclamation as expected |
| Benchmark where Epsilon hits OOME | Results cannot be fairly compared against other GCs |
| Memory leak diagnosis based solely on heap growth | Heap growth under Epsilon is inevitable behavior |
| Production requiring high availability | No reclamation mechanism to handle sustained allocation |
| Multi-JVM host without quotas | Multiple runs can compound RAM and I/O pressure |

**Verified exceptions** are short jobs with an allocation upper bound and sufficient observability/rollback; even then, treat Epsilon as a workload-specific decision rather than a default best practice.

## 14. Safe Testing Matrix

| Test Case | What to Measure/Verify |
|---|---|
| JVM accepts Epsilon flags | Startup succeeds and selects the right collector |
| Wrong vendor/JVM without Epsilon | Fail clearly; do not silently drop flags and report a pass |
| Omit experimental unlock | JVM may reject the experimental flag |
| G1 baseline | Run separately with `-XX:+UseG1GC` |
| 160 × 64KiB allocations | Epsilon heap used increases significantly |
| Dropping old references | Does not cause Epsilon to reclaim |
| `System.gc()` | Does not help Epsilon recover heap |
| Soft budget guard | Stops before 60% + reserve in the fixture |
| Child job 1,024 × 256KiB with G1 | Completes on the test JVM |
| Same job with Epsilon 32m heap | Terminates unsuccessfully due to heap exhaustion |
| Checksum/workload logic | Both GCs produce identical results upon completion |
| GC MXBean | Epsilon selected and count does not increase in test |
| JIT dead-code elimination | Observable use keeps allocations alive |
| Warm-up/steady-state | Separate startup/JIT from workload |
| Input larger than budget | Report failure, do not mark as success |
| Run timeout | Kill/clean up child if time limit is exceeded |
| Parallel tests | Cap number of JVMs and total memory |
| Container environment | Heap + RSS + native memory within limits |
| Different vendor/JDK | Verify actual flag support/GC logs |
| Production safety | Do not enable Epsilon on normal services |

**Note:** The boolean outputs of the demos are actual results on a compatible OpenJDK build, not a guarantee that every HotSpot update produces the exact same warning strings or byte counts. Run both normal and OOME cases in CI with resource quotas; there is no need to generate huge heap dumps when only exit status is required.

## 15. Common Mistakes and Fixes

| Mistake | Why Wrong or Dangerous | Correct Approach |
|---|---|---|
| Using `-XX:+UseEpsilonGC` without unlocking experimental | JVM may reject the flag | Enable `UnlockExperimentalVMOptions` first |
| Combining Epsilon with another collector in one process | Invalid collector selection | Run benchmarks in two separate JVMs |
| Running Epsilon with a huge heap on a shared machine | Can consume large RAM before failing | Appropriate `-Xmx`/container quota |
| Assuming Epsilon has zero allocator overhead | Wrong mental model | Measure allocations/commit/JIT separately |
| Treating `System.gc()` as a reclamation fix | Epsilon does not reclaim | Use a reclaiming GC if needed |
| Using Epsilon to detect memory leaks via used-heap slope | Does not distinguish live from unreachable | Use a heap profiler/normal GC |
| Benchmarking when the workload OOMEs | Results are no longer comparable | Increase budget or shrink workload, document clearly |
| Catching OOME and continuing business logic | JVM may die or lack memory to recover | Run negative tests in a subprocess |
| Assuming `-Xmx` caps total RSS | Misses native/thread/code/meta memory | Use OS quotas and memory metrics |
| Allocating unused objects in a microbenchmark | JIT may optimize them away | Observable sink/benchmark harness |
| Running one iteration and declaring a winner | High noise | Repetition, warm-up, JMH |
| Believing 0 GC count proves zero allocation | GC count is not allocation count | Measure allocation/used-heap |
| Failing to record runtime version/vendor | Flags/performance vary | Save experimental metadata |
| Using a single `System.nanoTime` as a perf oracle | Affected by JIT/scheduler | Multiple runs and result distributions |
| Relying on GC-triggered cleanup | Does not run under no-op | Explicit close/lifecycle management |
| Using GC flags for another VM vendor | Not portable | Consult vendor runtime docs |
| Treating old GC log formats as a contract | Logging evolves | `-Xlog` + version check |
| No timeout/quota for OOME tests | Can impact host/test runner | Child process, small heap, capped iterations |
| Using Epsilon as the default choice for production | Exhausts heap even without leaks | Reclaiming collector and capacity planning |

## 16. Exercises with Answers

**Exercise 1 — Principles.** A program repeatedly executes `new byte[1_000_000]` and immediately drops the reference. With Epsilon, can it run indefinitely if the live set is only 1 MiB?  
**Answer:** No. The allocation budget accumulates and Epsilon does not reclaim, so with a finite heap it will eventually OOME.

**Exercise 2 — Launch flags.** Choose the minimum flags to enable Epsilon on HotSpot Java 11.  
**Answer:** `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`; add explicit `-Xms`/`-Xmx` for tests.

**Exercise 3 — Dropping references.** Does `list.clear()` or `obj=null` make Epsilon return that memory region to the JVM allocator?  
**Answer:** No. They may drop references; Epsilon performs no heap reclamation.

**Exercise 4 — System.gc.** Does calling `System.gc()` under Epsilon guarantee reducing used heap?  
**Answer:** No; Epsilon is a no-op collector.

**Exercise 5 — Distinguishing leaks.** After 10,000 requests, Epsilon's used heap rises. Is this definite proof that the service has a memory leak?  
**Answer:** No. It rises from total allocations even when objects are already unreachable; you must analyze the retained live set using another GC/profiler.

**Exercise 6 — Baseline.** A workload completes under G1 but exhausts the heap under Epsilon. Can you conclude G1 is faster?  
**Answer:** No. The failed Epsilon run has no completion data for speed comparison; adjust the budget or use a valid workload.

**Exercise 7 — OOME.** Why must tests that intentionally exhaust the heap run in a child JVM?  
**Answer:** Epsilon can terminate the process; you need isolation from the runner and business logic, along with control over exit status, timeout, and quota.

**Exercise 8 — RSS.** Does `-Xmx32m` mean the entire JVM uses only 32 MiB of RAM?  
**Answer:** No. Metaspace, stacks, native buffers, and runtime overhead sit outside the Java heap.

**Exercise 9 — Comparisons.** Is it fair to run Epsilon and G1 on two different JDKs/vendors and compare latency?  
**Answer:** Insufficient. You must fix JVM version/build, hardware, workload, heap, startup, and other variables.

**Exercise 10 — Unused results.** Why can `new byte[4096]` in a tight loop be problematic for a benchmark?  
**Answer:** JIT can optimize away objects without observable use; use a proper blackhole/sink and JMH.

**Exercise 11 — Timing.** Does `gc-count-did-not-increase=true` on G1 over 1,000 iterations mean G1 turned off reclamation?  
**Answer:** No. The workload may simply not have created enough pressure for G1 to run a GC cycle during the measured interval.

**Exercise 12 — Short jobs.** When can Epsilon be considered for a small job?  
**Answer:** When worst-case allocation footprint has been measured, the job exits quickly, and heap/reserve/quota/isolation plus a fallback to a normal GC are in place.

**Exercise 13 — Flags.** Is it okay to pass `-XX:+UseNoGC` from an OpenJ9 guide to HotSpot without checking?  
**Answer:** No. You must distinguish vendors and verify supported flags; on HotSpot, use `UseEpsilonGC`.

**Exercise 14 — Testing.** Why must `java -version` and GC logs be recorded in reports?  
**Answer:** Because flags, behavior, and performance depend on runtime/vendor; data lacking metadata is hard to reproduce.

**Exercise 15 — Cleanup.** Can you rely on finalizers/GC-triggered cleanup under Epsilon to close files?  
**Answer:** No. Use `AutoCloseable`/try-with-resources and direct lifecycle management.

**Exercise 16 — Budget control.** Why is a guard `used < maxHeap` alone insufficient to guarantee the app will not OOME?  
**Answer:** The check is not atomic with JVM/thread allocations, and there is overhead and buffering; you need reserves, quotas, work limits, watchdogs, and isolation.

## 17. Official Sources and Still-Applicable References

- [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): goals, non-reclaiming allocator design, use cases, and risks upon heap exhaustion.
- [Oracle JDK 11 Release Notes — JEP 318](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): confirms Epsilon as an experimental collector introduced in JDK 11.
- [Oracle Java SE 11 — java command and advanced GC options](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xms`, `-Xmx`, `-XX` flags, and `-Xlog`/unified logging.
- [Java SE 11 — ManagementFactory](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/ManagementFactory.html): accessing GC beans and memory beans.
- [Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection counts and GC time.
- [Java SE 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): Java heap usage snapshot and interpretation.
- [Java SE 11 — Runtime](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Runtime.html): `maxMemory`, total/free memory, and heap handling.
- [OpenJDK JDK 11 HotSpot source — Epsilon experimental flag](https://github.com/openjdk/jdk11u/blob/master/src/hotspot/share/gc/shared/gc_globals.hpp): `UseEpsilonGC` is a HotSpot experimental option.
- [Eclipse OpenJ9 — nogc policy](https://eclipse.dev/openj9/docs/xgcpolicy/): contrast VM/flag differences; do not confuse with HotSpot Epsilon.
- [OpenJDK JMH](https://github.com/openjdk/jmh): reliable Java benchmarking tool when measurements require warm-up, forks, and statistics.

**Conclusion:** Epsilon GC **allocates without reclaiming**. In Java 11, enable it with the two HotSpot experimental flags, and use it intentionally for benchmarks, allocation budget/memory-pressure tests, and select verified ultra-short jobs. It is **not a direct memory-leak detector, cannot be rescued by `System.gc()`, and is unsuitable for long-lived services**. To test safely, set a small bounded heap, generate a bounded workload, measure memory/GC/correctness, compare separate JVMs, and run OOME cases only in a child process with timeouts and quotas.