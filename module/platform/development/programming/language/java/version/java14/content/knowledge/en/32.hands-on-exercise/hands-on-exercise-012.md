# Hands-On Evaluation of G1 NUMA or NVM Mapping When Suitable Environments Are Available

## 1. Objectives, Scope, and Prerequisites

Java 14 introduced two enhancements related to **physical memory placement**, solving **two independent problems**:

1. **JEP 345 — NUMA-Aware Memory Allocation for G1:** helps the **G1** garbage collector exploit memory locality on machines with **Non-Uniform Memory Access (NUMA)** to reduce remote memory accesses in suitable workloads.
2. **JEP 352 — Non-Volatile Mapped Byte Buffers:** provides two JDK-specific file-mapping modes via module **`jdk.nio.mapmode`** for working with files backed by **non-volatile memory (NVM/persistent memory)** when the OS and filesystem support them.

**Practice prompt:** evaluate **G1 NUMA or NVM mapping** when a suitable machine is available. Having **both hardware types** is not mandatory. This is a conditional performance evaluation, not an exercise claiming "Java 14 is always faster".

**Keep only current knowledge:** These features remain documented and supported in modern JDKs. The Java examples use **`javac --release 17`**, avoiding preview APIs or obsolete GC logging flags. JEP 345 landed in JDK 14, and `ExtendedMapMode` has existed since JDK 14 and remains present in JDK 17/21/25.

### Expected learning outcomes

After completing this exercise, you will be able to:

- Determine whether a system has **two or more usable NUMA nodes**.
- Compare **G1 with `UseNUMA` disabled vs. enabled** on the same JDK, workload, and CPU/heap policy.
- Collect **throughput, latency, GC pauses, and NUMA locality** rather than inspecting a single elapsed timestamp.
- Verify whether a filesystem genuinely supports **NVM/DAX/`MAP_SYNC`**.
- Exercise `FileChannel.MapMode.READ_WRITE` and `ExtendedMapMode.READ_WRITE_SYNC`, call `MappedByteBuffer.force()`, and verify read-back data.
- Know when to report **SKIP/UNSUPPORTED** instead of reporting PASS for an unmeasured performance claim.
- Write a report documenting **baseline, methodology, iteration counts, controlled variables, and conclusion limits**.

## 2. NUMA and NVM Are Not the Same Thing

| Aspect | NUMA / G1 | NVM / mapped buffer |
| --- | --- | --- |
| Primary problem | RAM access cost varies by CPU/node | Data persistence across power loss via suitable persistent memory |
| Java components | HotSpot G1 GC | `FileChannel`, `MappedByteBuffer`, `ExtendedMapMode` |
| Configuration | JVM flags `-XX:+UseG1GC` and `-XX:+UseNUMA` | JPMS module `jdk.nio.mapmode` and map mode `READ_WRITE_SYNC` |
| Platform requirement to measure properly | Host/VM with multiple NUMA nodes and JVM support | OS, filesystem, and device supporting SYNC NVM mapping |
| Priority metrics | Throughput, p50/p95/p99, GC pauses, local/remote allocation | ns/force, throughput, durability, error rate, read-back |
| What is **not** promised | Every app runs faster | Every file on an SSD is persistent-memory mapped |
| When prerequisites are missing | Run smoke test, mark **NOT_APPLICABLE** for NUMA benchmark | Test standard mapping, mark **UNSUPPORTED** for SYNC if rejected |

**NUMA** is a memory organization architecture: CPUs usually access RAM local to their node faster than RAM on a remote node. That RAM may still be **volatile DRAM**. **NVM** is a **non-volatile persistence** property; a persistent-memory system may or may not span multiple NUMA nodes.

An SSD using the **NVMe** protocol is not automatically equivalent to **byte-addressable NVM mapped via DAX**. Never assume `READ_WRITE_SYNC` support merely because a device path contains "nvme".

## 3. System Inventory Before Running

### 3.1. Checking Java/JDK

In a terminal:

```bash
java -version
javac -version
java -Xlog:help
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version
java --list-modules
```

Questions to answer:

- Are you running **HotSpot or another JVM**? The `-XX` flags and G1 NUMA mechanisms in this lesson target **supporting HotSpot builds**.
- What are the JDK version, vendor, and CPU architecture?
- Is the active GC actually G1?
- Does the JVM accept `-XX:+UseNUMA` and **actually activate it**? Do not assume from the command line alone.
- Does the runtime include `jdk.nio.mapmode`? **Having the module does not mean NVM exists.**

In custom/`jlink` runtimes, `jdk.nio.mapmode` or `jdk.compiler` may have been excluded. Never treat class availability as a hardware capability test.

### 3.2. Prerequisites for G1 NUMA on Linux

A suitable test machine is typically a multi-socket/multi-NUMA-node Linux host with sufficient RAM and topology visibility. Reference commands:

```bash
lscpu
lscpu -e=CPU,NODE
numactl --hardware
cat /sys/devices/system/node/online
```

`numactl` is an OS utility that may require installing a distro package. If a container or cgroup restricts the process to **one node** despite multiple host nodes, the test no longer represents a multi-NUMA-node scenario.

**Minimum criteria for a valid comparison:** multiple memory nodes usable by the same JVM, balanced CPU allocation, adequate RAM, confirmed active NUMA policy in the JDK/collector, and matched run environments.

On a single-node host, or on Windows where HotSpot has **NUMA support disabled**, you can still run the workload to verify code and GC logs, but **you cannot draw conclusions about G1 NUMA effectiveness**.

### 3.3. Prerequisites for NVM/DAX

On Linux, verify whether **the specific file path** resides on a filesystem supporting **DAX/`MAP_SYNC`** and appropriate hardware. Commands to gather environment info:

```bash
uname -a
findmnt -T /mnt/dax
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
java --describe-module jdk.nio.mapmode
```

**`/mnt/dax` is only an example path**: on real machines, substitute a mount confirmed by an administrator to support **fs-DAX**. A file on `/tmp`, a standard SSD, `tmpfs`, or a non-DAX filesystem may not support `MAP_SYNC`.

Never reformat or remount NVM devices or alter host filesystems just to run a lesson. The instructions below **create only temporary files inside permitted directories**, never touching production data.

## 4. G1 NUMA: What Changed in Java 14 and Where Are the Limits?

JEP 345 added **NUMA-aware memory allocation** to G1, aiming to improve affinity between worker threads and frequently accessed heap regions. It focuses particularly on G1's **young generation** (such as Eden/Survivor), where many short-lived objects are allocated and copied.

**Do not misunderstand:** "NUMA-aware" does not guarantee **every object always resides on its allocating thread's node**, zero remote accesses occur, or all old-generation regions are managed identically. G1 still balances heap pressure, GC pauses, relocations, capacity, OS scheduling, and system configuration.

Effectiveness depends on:

- HotSpot/JVM build and how `UseNUMA` is supported in that version.
- The number of **memory nodes actually accessible** to the process.
- Kernel policies, process affinity, and cpuset/mempolicy settings.
- Heap size, allocation rate, and thread distribution.
- Task memory access patterns (locality) and working-set size.

When a workload fits comfortably inside a single node's memory, you may **see no improvement**. When significant remote memory accesses occur and allocations span nodes, the optimization has room to help.

### `-XX:+UseNUMA` must be verified after startup

Two configurations to compare:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -version
java -XX:+UseG1GC -XX:+UseNUMA -version
```

Accepting the option ≠ runtime activation. On hosts lacking NUMA support, HotSpot may **accept the flag and then disable it** after inspecting OS topology. Inspect **`-Xlog:gc+init=info`**, lines reporting `NUMA Support`, and `-XX:+PrintFlagsFinal` under actual runtime settings.

Dedicated check command:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:gc+init=info -version
```

A line reading `NUMA Support: Disabled` means the "NUMA enabled" test **is not actually running in the intended mode**, even though `-XX:+UseNUMA` was passed. Mark such results **INVALID_COMPARISON/NOT_APPLICABLE**, never "enabling NUMA gave no speedup".

**Note on defaults:** JVM versions and collectors may vary their default for `UseNUMA`. Never assume "off by default" or "on by default"; in benchmarks, **explicitly pass both `-XX:-UseNUMA` and `-XX:+UseNUMA`** and verify what the JVM actually enabled.

## 5. Building a Measurable Multithreaded Workload

This lesson uses a Java 17+ program allocating `byte[]` arrays, retaining a rolling window of live objects per thread, and computing a checksum. Goals:

1. Generate **allocation pressure on G1's young generation**.
2. Parameterize **thread count**, **allocations per thread**, and **object size**.
3. Prevent dead-code elimination by computing a checksum from array contents.
4. Keep core parameters identical across NUMA-off and NUMA-on runs.

**This is a synthetic workload, not a business application.** It illustrates how to run a controlled benchmark, without guaranteeing representative results for every Java service.

### 5.1. Complete `G1NumaLoad.java`

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class G1NumaLoad {
    private static volatile long observed;

    static long phase(int threads, int allocationsPerThread, int arrayKiB)
            throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<Long>> tasks = new ArrayList<>();
            for (int thread = 0; thread < threads; thread++) {
                final int worker = thread;
                tasks.add(executor.submit(() -> {
                    ArrayDeque<byte[]> recent = new ArrayDeque<>();
                    long sum = 0;
                    start.await();
                    for (int i = 0; i < allocationsPerThread; i++) {
                        byte[] bytes = new byte[arrayKiB * 1024];
                        bytes[0] = (byte) (worker + i);
                        bytes[bytes.length - 1] = (byte) (i >>> 8);
                        sum += (bytes[0] & 255) + (bytes[bytes.length - 1] & 255);
                        recent.addLast(bytes);
                        if (recent.size() > 64) recent.removeFirst();
                    }
                    return sum + recent.size();
                }));
            }
            start.countDown();
            long result = 0;
            for (Future<Long> future : tasks) result += future.get();
            observed = result;
            return result;
        } finally {
            executor.shutdown();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: G1NumaLoad <threads> <allocationsPerThread> <arrayKiB>");
        }
        int threads = Integer.parseInt(args[0]);
        int count = Integer.parseInt(args[1]);
        int arrayKiB = Integer.parseInt(args[2]);
        if (threads < 1 || threads > 32 || count < 100 || count > 100_000
                || arrayKiB < 1 || arrayKiB > 64) {
            throw new IllegalArgumentException(
                    "Use threads=1..32, count=100..100000, arrayKiB=1..64");
        }
        phase(threads, Math.min(2_000, count), arrayKiB);
        long begin = System.nanoTime();
        long checksum = phase(threads, count, arrayKiB);
        long elapsedNs = System.nanoTime() - begin;
        System.out.println("threads=" + threads);
        System.out.println("allocations=" + ((long) threads * count));
        System.out.println("checksum=" + checksum);
        System.out.println("checksumValid=" + (checksum != 0 && observed == checksum));
        System.out.println("elapsedMs=" + (elapsedNs / 1_000_000.0));
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 G1NumaLoad.java
```

Run a light smoke test on any JDK with G1:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms128m -Xmx128m G1NumaLoad 2 2000 4
```

Example **observed output on Windows/OpenJDK 24.0.2** (timing varies by host):

```text
threads=2
allocations=4000
checksum=514016
checksumValid=true
elapsedMs=2.1433
```

**Do not use `elapsedMs=2.1433` to judge NUMA faster or slower.** That was a tiny smoke run on an environment **without NUMA support enabled**, proving only that the example compiles, runs, and produces a valid checksum.

### 5.2. Workload details and limitations

- `ExecutorService.newFixedThreadPool(threads)` creates worker threads; `CountDownLatch` starts their allocation loops nearly simultaneously.
- Each worker allocates `byte[]` of configured size, writes the first and last bytes, and accumulates a checksum.
- `ArrayDeque` retains up to **64 live arrays** per worker, creating interaction between allocation, short-term retention, and GC. Once evicted from the deque, arrays become eligible for collection.
- `observed` is a `volatile` field storing the final checksum as an observable side effect; checksum is also printed.
- There is a **warm-up** phase before the timed phase, though this is not equivalent to a JMH harness with extended warmup, JIT control, and tight thread setup.
- `elapsedMs` measures **wall time of the phase** with `System.nanoTime()`, including thread pool startup/shutdown inside `phase`.

Every successful run with identical parameters must yield the **matching checksum** and `checksumValid=true`. Elapsed time and GC counts are **non-deterministic**.

**Safe parameter bounds:** `threads` 1..32, `count` 100..100,000, `arrayKiB` 1..64. Even within these bounds, multiplying all three can generate massive total allocation volume. Choose parameters suited to your RAM and test host; never run heavy loads on production machines.

## 6. Controlled G1 NUMA Experiment on Multi-Node Linux

This section **provides valid NUMA comparisons only** when Linux and the JVM have multiple active NUMA nodes permitting allocations across them. Never run this performance comparison on a host where `NUMA Support: Disabled` was observed.

### 6.1. Hold variables constant

Keep identical:
- JDK binary/version/vendor.
- OS/kernel, BIOS, filesystem, cgroup/cpuset, and NUMA topology.
- CPU affinity, thread count, allocation count, and array size.
- Heap sizing (`-Xms` = `-Xmx`) and G1 collector.
- `AlwaysPreTouch` setting if used; never enable it on one side only.
- Reasonable baseline machine load and thermal/power state.
- Logging level, metric collection method, and iteration count.

**Primary independent variable:** **`-XX:-UseNUMA` control vs. `-XX:+UseNUMA` experiment**.

Before each measurement, run:

```bash
numactl --hardware
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:gc+init=info -version
```

If HotSpot reports NUMA disabled or only one node exists, **stop the NUMA benefit comparison and fall back to reporting a smoke test**.

### 6.2. Baseline and NUMA commands

From the directory containing `G1NumaLoad.class`, on a Linux test host with enough RAM:

```bash
mkdir -p logs

java -XX:+UseG1GC -XX:-UseNUMA -Xms2g -Xmx2g \
  -XX:+AlwaysPreTouch \
  '-Xlog:gc*,gc+heap+numa=debug:file=logs/numa-off.log:uptime,level,tags' \
  G1NumaLoad 8 30000 16

java -XX:+UseG1GC -XX:+UseNUMA -Xms2g -Xmx2g \
  -XX:+AlwaysPreTouch \
  '-Xlog:gc*,gc+heap+numa=debug:file=logs/numa-on.log:uptime,level,tags' \
  G1NumaLoad 8 30000 16
```

These are **conditional benchmark commands for multi-node Linux**, **not commands executed on Linux** while authoring this lesson. Parameter meanings:

| Flag | Effect |
| --- | --- |
| `-XX:+UseG1GC` | Explicitly selects G1 |
| `-XX:-UseNUMA` / `-XX:+UseNUMA` | Disables/enables NUMA optimizations for comparison |
| `-Xms2g -Xmx2g` | Fixes initial and maximum heap at 2 GiB |
| `-XX:+AlwaysPreTouch` | Pre-touches heap pages to reduce first-touch variance during runs |
| `-Xlog:gc*,gc+heap+numa=debug` | Captures GC logs and debug-level NUMA heap tags |
| `file=logs/numa-*.log` | Separate log files |
| `8 30000 16` | 8 workers × 30,000 arrays/thread × 16 KiB/array |

One timed phase allocates **3,840,000 KiB ≈ 3.66 GiB total**, plus warmup and metadata; **that is total bytes allocated, not peak retained heap**. With a 2 GiB heap, short-lived objects generate GC pressure. Actual costs depend on GC/JIT and hardware.

**Do not blindly pass `numactl --membind=0` to "standardize" both runs**: pinning all memory to one node defeats the very condition allowing G1 to allocate locally across multiple nodes. If CPU/memory affinity is required by the test plan, document it and apply it **identically** across only the target nodes.

### 6.3. Measuring additional OS metrics and JVM state

While the process is running (needs a sufficiently long workload to sample):

```bash
numastat -p <PID>
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

`<PID>` is a **placeholder for the real process ID**, not a standalone runnable command. `numastat` and `jcmd` might not be installed or permitted inside containers; consult OS/JDK docs.

Run `numastat -p` only while the JVM is alive. If a workload finishes too fast, add synchronization or run a **controlled** longer benchmark; never fabricate metrics if you missed sampling the PID.

Cross-check with GC logs:

- `gc+init`: collector, heap, GC workers, and **NUMA Support**.
- `gc+heap+numa`: region allocation and NUMA details if the JDK build emits those logs.
- `gc=info` / `gc*`: GC times, GC types, pause counts, heap before/after.
- OS tools: local/remote node pages, CPU locality, page faults, memory policy where available.

**Logging version note:** Tag availability and log levels can vary across JDK builds; check `java -Xlog:help`. **Never use legacy flags like `-XX:+PrintGCDetails` or `-XX:+PrintGCDateStamps`** as primary guidance for Java 17+; use Unified Logging `-Xlog`.

### 6.4. Unbiased result analysis

At minimum, compare:

| Metric | Baseline NUMA off | NUMA on | How to interpret |
| --- | --- | --- | --- |
| Total operations | Same value | Same value | If different, **INVALID** |
| Checksum | Same value | Same value | If different, **correctness FAIL** |
| Median `elapsedMs` | Multiple runs | Multiple runs | Lower may indicate improved workload latency |
| Throughput ops/s | `ops / elapsedSeconds` | Same as baseline | Higher may indicate improved throughput |
| GC pause p95/p99 | Parsed across runs | Parsed across runs | Requires right metric and sufficient samples |
| GC count | From logs | From logs | Supporting signal only |
| Local/remote memory | Via `numastat` if applicable | Via `numastat` | Confirms placement/locality shift |
| NUMA Support activated | Valid OFF | ON **must be enabled** | Not enabled => invalid NUMA comparison |
| OS/heap/flags | Recorded | Identical except `UseNUMA` | If mismatched, **INVALID** |

Throughput percentage improvement formula:

```text
improvement_percent =
    (throughput_on / throughput_off - 1) * 100
```

Elapsed time reduction formula (smaller is better):

```text
time_reduction_percent =
    (elapsed_off - elapsed_on) / elapsed_off * 100
```

**Do not confuse the two percentages**: a 25% throughput increase does not equal a 25% elapsed time reduction (for fixed work, it equals a 20% time reduction).

Run warmup and **multiple independent iterations**, e.g., 7–15 runs per configuration, alternating on/off order to counter thermal/background drift over time. Report medians and spread (IQR or range), never cherry-picking the "fastest run" for the favored configuration. When differences fall within noise, conclude **insufficient evidence of improvement**, rather than claiming a speedup.

### 6.5. Signs a G1 NUMA test is invalid

- The JVM disabled NUMA policy despite passing `-XX:+UseNUMA`.
- The host has only one node or the process is pinned to one node.
- Comparing Windows against multi-node Linux and attributing gains to `UseNUMA`.
- Comparing different JDK versions, vendors, or garbage collectors.
- Mismatched heap sizes, CPU affinities, GC logging, or workloads.
- Taking one run lasting a few milliseconds as proof of multi-node NUMA performance.
- Differing checksums or operation counts between configurations.
- Measuring nothing locally and reporting "NUMA improved X%" from someone else's article.

## 7. NVM: `FileChannel.map` and the Two Extended Modes

For NVM, JEP 352 introduced `jdk.nio.mapmode.ExtendedMapMode`:

```java
import jdk.nio.mapmode.ExtendedMapMode;
```

Two modes of type **`FileChannel.MapMode`**:

| Mode | Purpose |
| --- | --- |
| `ExtendedMapMode.READ_ONLY_SYNC` | Read-only mapping of a file backed by non-volatile RAM |
| `ExtendedMapMode.READ_WRITE_SYNC` | Read/write mapping of a file backed by non-volatile RAM |
| `FileChannel.MapMode.READ_WRITE` | Standard read/write file mapping baseline; does not require NVM-specific `MAP_SYNC` |

**Exact API:** `FileChannel.map(mode, position, size)` returns `MappedByteBuffer`. There is no standard `NvmFileChannel` class or `mapNvm()` method.

`READ_WRITE_SYNC` aims to support NVM mappings with proper synchronization semantics. Javadoc notes that on Linux the implementation uses `MAP_SHARED_VALIDATE` and `MAP_SYNC`; for buffers mapped with `READ_WRITE_SYNC`, `force()` uses **cache-line writeback** rather than traditional file-device page-cache flushing.

**Myth:** merely importing `ExtendedMapMode` means any file works. `map(...)` may throw `UnsupportedOperationException` when unsupported by the implementation, or `IOException` due to OS/filesystem/path/permission issues. Diagnose the environment rather than blindly turning every I/O error into "NVM unavailable".

### `force()` and durability

`MappedByteBuffer.force()`/`force(index, length)` requests writing buffer changes out to storage per the API contract. With SYNC mappings on supporting platforms, cache-line writeback matters for NVM.

**However**:
- `force` does not turn multiple `put` calls into an **atomic transaction**.
- Reading data back immediately inside the same OS **does not prove** survival across power loss.
- Ordering critical metadata writes, checksums, commit markers, and recovery remain the application's responsibility.
- Actual durability depends on CPU architecture, hardware devices, kernel, filesystem, and storage stack.
- For sensitive files, manage permissions, retention, and encryption as real persistent storage.

**`READ_ONLY_SYNC` forbids writes.** In write-performance tests, use `READ_WRITE_SYNC`; use `READ_ONLY_SYNC` only for read-only analysis.

## 8. Java 17+ Program Probing Actual NVM Capabilities

The program runs two tests using the **exact same write pattern**:

- `standard`: uses `FileChannel.MapMode.READ_WRITE`.
- `sync`: uses `ExtendedMapMode.READ_WRITE_SYNC`.

In both modes, the program creates a **new temp file** inside a user-specified directory, maps 4096 bytes, loops writing **2 integers (8 bytes)** and calling `force(0, 8)` each iteration, and then reads the final values back.

**Never run against an existing production file path**; the example creates temp files only inside an approved directory and deletes only the temp file it created. Never reformat, mount, or overwrite existing data.

### 8.1. Complete `NvmMappedProbe.java`

```java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class NvmMappedProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: NvmMappedProbe <standard|sync> <directory> <iterations>");
        }
        boolean sync = switch (args[0]) {
            case "standard" -> false;
            case "sync" -> true;
            default -> throw new IllegalArgumentException(
                    "Mode must be standard or sync");
        };
        Path dir = Path.of(args[1]);
        int iterations = Integer.parseInt(args[2]);
        if (!Files.isDirectory(dir) || iterations < 1 || iterations > 100_000) {
            throw new IllegalArgumentException(
                    "Provide an existing directory and iterations 1..100000");
        }
        FileChannel.MapMode mode = sync
                ? ExtendedMapMode.READ_WRITE_SYNC
                : FileChannel.MapMode.READ_WRITE;
        Path file = Files.createTempFile(dir, "nvm-eval-", ".bin");
        try {
            long durationNs;
            try (FileChannel channel = FileChannel.open(file,
                    StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                MappedByteBuffer mapped = channel.map(mode, 0, 4096);
                long start = System.nanoTime();
                for (int i = 1; i <= iterations; i++) {
                    mapped.putInt(0, i);
                    mapped.putInt(4, ~i);
                    mapped.force(0, 8);
                }
                durationNs = System.nanoTime() - start;
            } catch (UnsupportedOperationException ex) {
                System.out.println("requestedMode=" + mode);
                System.out.println("status=UNSUPPORTED");
                return;
            } catch (IOException ex) {
                System.out.println("requestedMode=" + mode);
                System.out.println("status=IO_ERROR");
                System.out.println("errorClass=" + ex.getClass().getSimpleName());
                return;
            }

            int stored;
            int complement;
            try (FileChannel reader = FileChannel.open(
                    file, StandardOpenOption.READ)) {
                var bytes = java.nio.ByteBuffer.allocate(8);
                while (bytes.hasRemaining() && reader.read(bytes) != -1) { }
                bytes.flip();
                stored = bytes.getInt();
                complement = bytes.getInt();
            }

            System.out.println("requestedMode=" + mode);
            System.out.println("status=OK");
            System.out.println("iterations=" + iterations);
            System.out.println("readBackValid=" +
                    (stored == iterations && complement == ~stored));
            System.out.println("nsPerForce=" +
                    (durationNs / (double) iterations));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

**Safety design points in the program:**

1. Accepts only `standard` or `sync`; never silently falls back to standard mode if SYNC is rejected.
2. Requires an **existing target directory**, avoiding creating uncontrolled paths.
3. `Files.createTempFile` creates a uniquely named file; `finally` deletes only that file.
4. `FileChannel.map` maps offset 0, length 4096; the file is opened READ/WRITE.
5. `putInt(0, i)` and `putInt(4, ~i)` write two verifiable control values.
6. `force(0, 8)` runs after every write to model per-record persistence.
7. `IOException` and `UnsupportedOperationException` are reported explicitly, **never turned silently into OK**.
8. After closing the channel, the program reopens the file to read back the two integers and verify the invariant. `readBackValid` is a functional check only, **not a power-failure test**.

**Resource limitation:** `MappedByteBuffer` has an unmapping lifecycle separate from `FileChannel`; closing the channel **does not always unmap immediately**. On some OSes/filesystems, deleting a still-mapped file can fail, throwing an error at `Files.deleteIfExists`. This is a known limitation of standard Java 17 mapping, not to be bypassed in this lesson using internal `sun.misc.Unsafe` APIs to force unmapping.

### 8.2. Compiling and running anywhere

`ExtendedMapMode` belongs to JDK module **`jdk.nio.mapmode`**. For classpath/unnamed-module runs, add it explicitly:

```bash
javac --release 17 --add-modules jdk.nio.mapmode NvmMappedProbe.java
java --add-modules jdk.nio.mapmode NvmMappedProbe standard . 50
java --add-modules jdk.nio.mapmode NvmMappedProbe sync . 50
```

These commands use the current directory `.` for **temporary test files**. Run only in a writable test directory, never in a production directory. Testing on Windows/OpenJDK 24.0.2 produced:

**Standard mode:**

```text
requestedMode=READ_WRITE
status=OK
iterations=50
readBackValid=true
nsPerForce=178208.0
```

**SYNC mode:**

```text
requestedMode=READ_WRITE_SYNC
status=UNSUPPORTED
```

Here, **`UNSUPPORTED` is a valid outcome** when NVM/DAX support is absent. `nsPerForce=178208.0` is **one observation from 50 forces on a Windows test host**, **not** a general benchmark or NVM drive comparison.

On a supporting Linux host, `sync` may print `status=OK`; however, this lesson **did not measure a successful `READ_WRITE_SYNC` on physical DAX hardware**. If `IO_ERROR` appears, inspect the error and check filesystem, permissions, kernel, and mount settings rather than assuming every `IOException` just means "missing hardware".

### 8.3. Comparing NVM on a real DAX mount

Only on an environment confirmed to have fs-DAX:

```bash
java --add-modules jdk.nio.mapmode NvmMappedProbe standard /mnt/dax 5000
java --add-modules jdk.nio.mapmode NvmMappedProbe sync /mnt/dax 5000
```

**Methodological requirements:**

- Both run on **the same mount/filesystem/device**, differing only in `MapMode`.
- Same 4096-byte region, 8-byte payload, iteration count, and `force(0, 8)`.
- Read-back verifies `readBackValid=true` for both.
- Run multiple iterations with warmup and alternating mode order. The demo program **does not include a full warmup/benchmark harness**.
- Collect **latency per force** (median/p95 if instrumented per call), record throughput, and CPU/I/O metrics.
- Measure mapping setup cost separately from `force` cost if your real workload pattern differs.
- Never equate read/write throughput with crash-consistency durability.

**A single smaller `nsPerForce` does not prove NVM is better.** Modes flush via different mechanisms, and JDK/filesystem behavior varies; statistical rigor and recovery testing are required to draw conclusions.

### 8.4. Measuring true durability: advanced testing

Functional `readBackValid=true` only confirms **written values are visible when reopened within the same OS**. It **does not** prove:

- Data survives power loss.
- Multi-field records are written atomically.
- Torn writes cannot happen during a crash mid-write.
- Metadata/payload commit ordering is safe.
- Recovery works if headers/checksums corrupt.

If a system needs real durability, build a **record design** with versions, checksums, and transaction/commit markers or logs, then test **controlled crash/restart** on authorized test hardware with backups. **Never pull power arbitrarily** on a live system serving users.

## 9. G1 NUMA and NVM: Can They Be Combined?

Both can exist on one machine, yet they are **not the same mechanism**:

- **G1 NUMA** governs how **HotSpot allocates heap objects** across memory nodes.
- **NVM mapped files** expose **file-backed byte regions** via `FileChannel`.
- `MappedByteBuffer` is **direct/mapped memory** outside the normal Java object heap; G1 does not turn mapped files into heap regions.
- **`-XX:AllocateHeapAt=path`** (where supported by JDK/OS) is a separate HotSpot option placing the Java heap on an alternate memory device. It **is not equivalent** to `ExtendedMapMode.READ_WRITE_SYNC`, does not replace `FileChannel.map`, and has its own evaluation criteria.
- Enabling `UseNUMA` does not grant `MAP_SYNC`, and having NVM does not make G1 place heap objects NUMA-awarely.

**An evaluation should vary one primary variable at a time.** Changing collector, filesystem, and heap device simultaneously makes it impossible to attribute throughput or latency shifts.

## 10. Test Matrix by Environment Type

| Environment | G1 smoke | NUMA effect benchmark | Standard mapping | NVM SYNC benchmark |
| --- | --- | --- | --- | --- |
| Standard Windows, JVM NUMA disabled | Yes | **NOT_APPLICABLE** | Yes | **UNSUPPORTED** if mode rejected |
| Single-node Linux, standard filesystem | Yes | **NOT_APPLICABLE** | Yes | Usually unavailable; must probe |
| Multi-node Linux, no DAX | Yes | Yes, **if JVM reports NUMA enabled** | Yes | **UNSUPPORTED/SKIP** without DAX |
| Single-node Linux with fs-DAX | Yes | **NOT_APPLICABLE** | Yes | SYNC benchmark possible if map succeeds |
| Multi-node Linux with fs-DAX | Yes | Yes | Yes | Yes, measure **each feature independently** |
| VM/container with unknown topology | Yes | Insufficient info | Yes | Insufficient info |

**Note:** These indicate **what is eligible to test**, not pre-measured outcomes. Even on multi-node Linux, you must verify the kernel/JVM/container truly activates NUMA; even on a mount labeled "DAX", you must still run the actual `map` probe.

### QA status tags to use

| Status | Condition |
| --- | --- |
| **PASS_FUNCTIONAL** | Example ran and assertions/read-back passed |
| **PASS_BENCHMARK** | Hardware prerequisites met, valid baseline/variant, repeated runs, statistics recorded |
| **UNSUPPORTED** | JVM/OS/FS rejected mode or feature absent |
| **NOT_APPLICABLE** | Environment lacks multiple NUMA nodes or NVM |
| **INVALID_COMPARISON** | Mismatched JDK/heap/workload, NUMA inactive, or missing data |
| **FAIL** | Bad checksum, wrong read-back data, unhandled I/O error, or unmet requirements |
| **INCONCLUSIVE** | High variance/too few samples, insufficient evidence for better/worse |

**Never report `PASS_BENCHMARK` merely because `javac`/`java` ran.** On our Windows test host, the results are **PASS_FUNCTIONAL** for standard mapping and the G1 workload, **UNSUPPORTED** for SYNC, and **NOT_APPLICABLE** for G1 NUMA comparison.

## 11. Writing a Reproducible Benchmark Report

A sound report must document:

1. **Goal:** targeting higher throughput, lower GC pauses, or lower latency per `force`?
2. **System:** OS/kernel, JDK vendor/build, CPU/NUMA topology, RAM, storage, and filesystem.
3. **Support evidence:** `NUMA Support enabled` in GC logs, or successful `READ_WRITE_SYNC map` on a DAX mount.
4. **Configuration:** `-XX` flags, `-Xms`/`-Xmx`, thread count, object size, iterations, affinity.
5. **Baseline:** G1 NUMA off or `READ_WRITE`, explaining why it is a valid baseline.
6. **Variant:** G1 NUMA on or `READ_WRITE_SYNC`, holding all other variables fixed.
7. **Methodology:** warmup, iteration count, alternating order, timing method, script/code version.
8. **Correctness:** checksum, read-back, error behavior, invariants/transactions.
9. **Statistical results:** median, spread, p95/p99 where applicable, GC pause/counts, throughput/latency.
10. **Limitations:** test environment, sample count, lack of power-loss testing or production parity.
11. **Conditional conclusion:** keep/disable decision, need for further data, regression risks.

Example of an **insufficiently supported result line**:

```text
G1: 4000 allocations, elapsedMs=2.1433, NUMA disabled
NVM: standard=OK, sync=UNSUPPORTED
Conclusion: code execution verified; no valid NUMA/NVM benchmark yet.
```

This is an **interpreted summary from our Windows test run**, not NVM hardware performance.

A production-grade report requires multiple runs and raw log artifacts. Never invent numbers for the "on" column just to fill out a table.

## 12. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Equating NUMA with NVM | Different architectures and goals | Benchmark each feature separately |
| Seeing `UseNUMA` on CLI and assuming it's active | JVM may disable it per OS/node count | Check `gc+init`, final flags, and OS topology |
| Comparing Windows GC to multi-node Linux | Different OS/JDK/schedulers | Compare on the exact same host and environment |
| Measuring one run and claiming X% faster | JIT/GC/thermal noise | Warmup, repeat runs, use median/IQR |
| Picking a workload that triggers no GC | Cannot measure GC impact | Check GC logs, tune allocation pressure |
| Measuring wall time while ignoring GC logs | Cannot explain root causes | Collect pauses, counts, heap, locality |
| Pinning `--membind=0` to one node when testing multi-node | Defeats multi-node NUMA mechanisms | Choose proper affinity/mempolicy, keep consistent |
| Enabling NUMA while changing heap/JDK | Fails to isolate variable | Hold all config identical except `UseNUMA` |
| Calling an NVMe SSD "NVM DAX" | `MAP_SYNC` may be unsupported | Verify filesystem and device |
| Importing `ExtendedMapMode` and assuming support | API presence ≠ hardware support | Run actual `FileChannel.map` probe |
| Catching `IOException` and silently falling back to standard map | Masks file/permission bugs | Report `IO_ERROR` and diagnose |
| Skipping `MappedByteBuffer.force()` | Cannot evaluate contract flushing | Call `force` over measured range |
| Treating `force` as an atomic transaction | Crash can tear multi-field records | Use checksums/commits/recovery |
| Running benchmarks on critical data directories | Risk to user data | Use dedicated test dirs and temp files |
| Comparing `standard` on SSD vs. `sync` on another device | No longer a single independent variable | Use the same mount/device whenever possible |
| Measuring `nsPerForce` once on Windows and calling it NVM results | SYNC mode was inactive | Report smoke/`UNSUPPORTED` accurately |
| Skipping checksum/read-back validation | Unknown if code computed correctly | Include assertions and explicit `FAIL` states |
| Confusing `-XX:AllocateHeapAt` with `FileChannel` NVM | Different memory management layers | Evaluate independently before using |
| Using `PrintGCDetails`/legacy GC logging | Outdated guidance for modern Java | Use Unified Logging `-Xlog` |
| Omitting OS permission/access limitations | Conclusions overreach data | Report `NOT_APPLICABLE`/`INCONCLUSIVE` |

## 13. Review Questions with Answers

**Question 1.** Which Java 14 feature relates to G1 NUMA?  
**Answer:** **JEP 345**, supporting NUMA-aware allocation for G1 on suitable systems.

**Question 2.** What are the minimum prerequisites to benchmark G1 NUMA?  
**Answer:** A JVM supporting and **activating NUMA**, a host with multiple usable memory nodes, identical JDK/workload/heap/affinity, and observable metrics.

**Question 3.** Why isn't the JVM accepting `-XX:+UseNUMA` sufficient?  
**Answer:** The JVM may disable it after inspecting OS/topology, so verify `NUMA Support` in startup logs and process node allocation.

**Question 4.** Is NVM in JEP 352 the same as an NVMe SSD?  
**Answer:** No. JEP 352 targets persistent-memory mapped files with OS/filesystem support (notably `MAP_SYNC`/DAX), not ordinary NVMe SSDs.

**Question 5.** Which mode in `jdk.nio.mapmode` supports writes?  
**Answer:** `ExtendedMapMode.READ_WRITE_SYNC`. `READ_ONLY_SYNC` is read-only.

**Question 6.** Why is `MappedByteBuffer.force()` called?  
**Answer:** To flush mapped changes to storage per the API contract; SYNC mode uses cache-line writeback where supported.

**Question 7.** If a host does not support SYNC mapping, what should the test result be?  
**Answer:** `UNSUPPORTED` or `NOT_APPLICABLE`, never reporting "NVM improved X%".

**Question 8.** Does `readBackValid=true` after `force` prove data survives power loss?  
**Answer:** No. Controlled crash/restart/power-loss recovery tests with invariant and checksum checks are required.

**Question 9.** Why must the same DAX directory be used for `standard` and `sync` performance comparisons?  
**Answer:** To prevent differences in hardware devices, filesystems, caching, and I/O paths from confounding results.

**Question 10.** How do medians and repeated runs help?  
**Answer:** They reduce the skew of noisy, JIT-compilation, or thermal outliers, giving a stabler view than a single run.

**Question 11.** If G1 NUMA shows no gain on a small workload, should we conclude the feature is useless?  
**Answer:** No. The working set may fit within one node or lack sufficient remote memory accesses; inspect workload and topology.

**Question 12.** How do you detect when a benchmark broke functional correctness?  
**Answer:** Compare operation counts/checksums, exception paths, read-back data, and invariants before comparing speed.

**Question 13.** Does `-XX:AllocateHeapAt=path` invoke `READ_WRITE_SYNC`?  
**Answer:** No. That is an optional HotSpot mechanism placing the heap on another storage/memory device, not an application SYNC file-mapping API.

**Question 14.** Should benchmarks be allowed to delete existing files on a real mount?  
**Answer:** Delete **only dedicated temporary files owned by the test**; never delete, format, or remount production resources.

**Question 15.** When should `INCONCLUSIVE` be used?  
**Answer:** When measurements show high variance, too few samples, or missing metrics preventing a valid better/worse conclusion, even though the program ran cleanly.

## 14. Summary and Current Official References

**Decision workflow:**

```text
Start
  |
  +-- Multi-NUMA-node host with active HotSpot G1 NUMA support?
  |       |
  |       +-- Yes -> Compare UseNUMA off/on with identical workload,
  |       |          collect GC logs + OS locality + repeated stats
  |       |
  |       +-- No  -> G1 smoke test, report NOT_APPLICABLE
  |
  +-- NVM device with filesystem supporting DAX/MAP_SYNC?
          |
          +-- Yes -> Compare READ_WRITE and READ_WRITE_SYNC
          |          on the same mount, force + read-back,
          |          test durability if required
          |
          +-- No  -> Standard mapping smoke test,
                     SYNC=UNSUPPORTED/NOT_APPLICABLE
```

**Conclusion:** Evaluating G1 NUMA or NVM mapping is meaningful only when you confirm **the feature is truly active** and the hardware/OS environment **meets the prerequisites**. On machines lacking those prerequisites, compiling/running the examples and accurately reporting `UNSUPPORTED`/`NOT_APPLICABLE` remains a **valid and educational test outcome**. Never extrapolate benchmarks merely from a program running successfully.

**Official documentation aligned with modern Java:**

- [OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): scope and goals of NUMA support in G1 since Java 14.
- [Oracle JDK 25 — Significant Changes in JDK 14](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-14.html): records G1 NUMA and NVM mapping in Java 14.
- [Oracle Java SE 25 — java command / `UseNUMA` / Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): GC configuration, NUMA, and `-Xlog` in modern JVMs.
- [Oracle Java SE 25 — HotSpot Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/): GC ergonomics and workload-driven tuning workflow.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): NVM mapping modes via `FileChannel` since Java 14.
- [Oracle Java SE 25 — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_ONLY_SYNC`, `READ_WRITE_SYNC`, `MAP_SYNC`, and platform limitations.
- [Oracle Java SE 25 — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): `force()`, `force(index,length)`, scope, and durability.
- [Oracle Java SE 17 — `FileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): file mapping, permissions, and buffer behavior.
- [Oracle Java SE 17 — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time within the same process.