# Evaluating Latency, Bandwidth, and Stability Before Adopting a Java Heap on a Memory Device

> **Java 10 — Heap on memory devices.** **JEP 316 — Heap Allocation on Alternative Memory Devices** allows HotSpot to place the **Java object heap** on a suitable alternative memory device to DRAM, via the `-XX:AllocateHeapAt=<path>` option and memory mapping. This feature **is still described in Oracle JDK 25 documentation**. However, "being able to place the heap on a device" **does not mean the application runs faster, is more stable, or automatically recovers Java data after a crash**. Before deploying, verify hardware/OS/DAX compatibility, measure **latency (especially tail latency)**, **read/write bandwidth and business throughput**, **GC**, **page faults**, **NUMA distribution**, and **reliability across long runs and restarts**, then make a controlled decision. Use only knowledge still applicable to modern JDKs; do not treat discontinued hardware products as default procurement choices.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain the goal and boundaries of **JEP 316** in Java 10: placing the **object heap** in alternative memory when it satisfies DRAM-compatible semantics, including atomic operations.
2. Understand that `-XX:AllocateHeapAt` is documented in **Oracle Java SE 25** yet depends on **HotSpot, OS, and device**, rather than being a portable Java SE API for every JVM.
3. Distinguish **DRAM**, memory devices accessed like RAM, **DAX/fs-DAX**, and an **ordinary SSD/filesystem**; never mistake arbitrary file-backed mappings for persistent-memory direct access.
4. Understand that a heap on non-DRAM **remains a GC-managed heap**, not a persistent database or snapshot reopenable after a JVM crash.
5. Measure **memory-access latency**, **request/service latency p50/p95/p99/p99.9**, **bandwidth (GiB/s)**, **successful operations/second**, **GC pauses**, and **startup** separately using layer-appropriate tools.
6. Distinguish measuring **random dependent load latency** from **sequential access bandwidth**, reads vs. writes, cache hits vs. cache-exceeding working sets, and local vs. remote NUMA.
7. Design a DRAM baseline and an alternative-memory candidate on the **same JDK/GC/heap/CPU/workload**; verify the heap actually maps to the intended tier.
8. Know how to use **JMH** for controlled memory-access microbenchmarks alongside **end-to-end load tests** to evaluate business SLOs.
9. Avoid traps: JIT dead-code elimination, too few samples for p99, coordinated omission, missing warmup, cache-masked benchmarks, and single-run testing.
10. Establish acceptance gates accounting for **tail latency, bandwidth, throughput, data errors, restart stability, and capacity/cost benefits**.
11. Run a standalone **Java 17+** lab using **synthetic** data with **29 exact lines of stdout**, illustrating how "pilot-eligible" differs from "production-deployable".
12. Build a verification matrix for **long-running/soak tests, device errors, GC under pressure, restarts, permissions, file-backed memory security, and rollback capability**.
13. Recognize the limits of data from **JFR, GC logs, Linux DAX, NUMA, perf, and OS counters**, without substituting them for business metrics.
14. Avoid recommending legacy **EOL** hardware or obsolete flags/tools when JDKs/OSes change.

## 2. Starting point: what can JEP 316 do and what can it NOT do?

### 2.1. Goal of Heap Allocation on Alternative Memory Devices

In JEP 316 (JDK 10), HotSpot gained support for placing the **Java object heap** on an operator-specified memory region rather than always relying on OS allocation via regular DRAM. A historical practical example was an **NV-DIMM** region exposed by the OS as a filesystem supporting suitable memory mapping.

The Oracle JDK 25 `java` manpage still describes `-XX:AllocateHeapAt=<path>`:
- The JVM accepts a **filesystem path**.
- The VM uses **memory mapping** to place the **object heap** on an alternative memory device.
- The device must have **DRAM-compatible semantics**, including required **atomic operations**.
- **Code heap, metaspace, and thread stacks** continue residing in **DRAM** under this mechanism's description.
- Heap and GC options like `-Xms` and `-Xmx` continue working under their contracts.

**Do not assume** the flag moves **every byte of process memory** onto the device. The JVM still has stacks, metaspace, JIT code cache, native buffers, GC/OS data structures, and mapped libraries; the overall memory profile still comprises separate components.

### 2.2. What is DAX?

Linux **Direct Access (DAX)** enables supporting filesystems and devices to provide **direct, memory-mapped access** to suitable memory regions **without going through the conventional page cache copy**. The kernel requires hardware/driver support for memory addressability as well as technical conditions on page sizes, file/inode DAX, and mmap operations.

Conceptual diagram:

```text
Java object access
   |
   v
HotSpot-managed Java heap
   |
   +-- baseline: conventional heap backing / DRAM
   |
   +-- candidate: -XX:AllocateHeapAt=<compatible path>
            |
            v
        mmap-backed heap area
            |
            v
        supported memory-like device
        (appropriate filesystem/OS mapping semantics)
```

**A path is a necessary condition, not sufficient proof.** Files on regular ext4/XFS can be page-cache-backed; `tmpfs` uses RAM; a network filesystem does not turn into media with DRAM load/store atomic semantics; regular SSD block I/O **is not** a memory-addressable heap region merely because the device is called "non-volatile".

### 2.3. No guarantee that Java objects become persistent

Even if a device carries the word "persistent":
- The Java object graph is GC-managed, with references, headers, and metadata.
- The JVM may move objects, compact, update references, and use GC/barriers per its design.
- Other runtime structures and metadata sit outside the device, with state valid only inside the running process.
- JEP 316 **provides no API to recover the object graph after a JVM crash/restart**.
- You cannot reopen an old mapped heap file like a consistent database transaction log.
- Some bytes may remain on the device after a crash; that is a **security risk**, not a persistence contract.

If the system requires durable data or crash consistency, use a **database, log, filesystem, transactional storage, or persistence API** with separately designed and tested guarantees. Do not use `AllocateHeapAt` as a substitute for durable storage.

### 2.4. Today's hardware ecosystem differs from 2018

JEP 316 was designed when non-DRAM memory such as NV-DIMM saw strong interest. However, **Intel discontinued the Optane product line**, and many Optane Persistent Memory products have reached EOL/EOIS per Intel announcements. Therefore:

- You can study NV-DIMM as a **historical architectural example** to understand the JEP.
- **Do not** treat legacy Optane as default hardware to procure new.
- For modern memory-tier platforms (such as certain CXL-based systems), check **how the OS exposes the device**, which NUMA/tiering mechanisms are supported, and whether **the JVM flag above is actually compatible**.
- **Do not equate CXL expansion memory with a DAX filesystem**: some CXL devices appear as system RAM/NUMA nodes, while other setups differ completely; `AllocateHeapAt` does not automatically place the heap on every form of CXL.
- Hardware, firmware, kernel, Java distribution, and operational policy support must be evaluated for the **actual deployment year**, rather than unconditionally inherited from JDK 10 examples.

**Still-applicable takeaway:** quantify latency, bandwidth, tail SLOs, GC stability, and device lifecycle before changing memory placement.

## 3. Latency: measure across multiple layers and distribution tails

### 3.1. Memory-access latency at the hardware layer

Latency when a load depends on the address just read is often measured in **nanoseconds per access** or **CPU cycles per access**. When data sits in L1/L2/L3 cache, it can be served from cache without reaching the memory device.

Therefore, a measurement comparing **DRAM and a memory-like device** needs:
- a working set large enough to exceed the caches being evaluated;
- a **data-dependent** access chain (dependent pointer chasing) to limit memory-level parallelism;
- warmed-up page mappings and controlled page faults when measuring steady latency;
- distinction between local and remote NUMA;
- reporting of working-set size (MiB/GiB), chain length, and topology.

**Do not time reading a single Java variable in a loop and call it "NVDIMM memory latency".** The JIT can hold values in registers, eliminate instructions, or keep data in cache.

### 3.2. Application request latency is the real SLO target

A request/service call passes through many stages:

```text
client -> load balancer -> network -> queue -> Java app
                                           |
                                           +-> CPU/heap object accesses
                                           +-> DB/cache/external services
                                           +-> locks/GC pauses
                                           +-> allocation/JIT
                                           |
                             response <- result
```

Changing the heap's memory tier can affect CPU stalls and GC, **yet does not dictate total latency**. If most requests wait on DB/network, memory-device latency differences may barely show up end-to-end. Conversely, workloads performing heavy random access on a large heap exceeding LLC can be noticeably sensitive.

Measure:
- `p50`: typical experience;
- `p95` and `p99`: critical tail for services;
- `p99.9` or maximum: rarer events, depending on sample size and targets;
- error/timeout rates, queueing, and retries;
- latency broken down by **request type**, not just service-wide averages.

**Do not use mean latency as the sole acceptance gate.** Mean latency can stay flat while p99 degrades sharply.

### 3.3. P99 is a percentile, not "worst case"

Given `N` observations, the 99th percentile via the nearest-rank method typically picks the observation at index `ceil(0.99 * N)` after sorting ascending. Systems may also use interpolation or streaming approximations; report the algorithm/tolerance.

With exactly 100 samples, nearest-rank `p99` is the 99th sample, while the 100th sample could be extremely slow. With 10 samples, nearest-rank `p99` is usually the maximum itself. Both cases are **insufficient** to claim incidents are rare at the 0.01% level.

Evaluating p99.9 meaningfully requires **very large sample counts** across multiple trials and ensuring the generator/harness does not hide queued/timed-out requests.

### 3.4. Coordinated omission: a load-generator trap

If a client waits for the prior request to complete before sending the next, long server pauses reduce how many new requests are generated. The collected dataset misses the very **wait time** real users actually experience during spikes.

For SLO-bound services:
- use a generator with a clear **arrival rate** policy;
- record queue waits, timeouts, and failed responses;
- where appropriate, use an open-loop workload or proper coordinated-omission correction;
- do not strip 5xx/timeouts from the distribution and report a pretty p99;
- document how latency is recorded for timed-out requests.

**A candidate with 0 5xx responses and 20 ms p99** cannot be compared against one with 3% timeouts using only successful-request p99.

### 3.5. Read vs. write, sequential vs. random

| Access pattern | Characteristics | Measurement design |
| --- | --- | --- |
| Random dependent read | Sensitive to memory latency, hard to hide via prefetch | Pointer chasing over a large working set |
| Sequential read | Prefetch-friendly, measures sustained bandwidth rather than single-load latency | Scan sufficiently large buffer/array, count bytes/time |
| Sequential write | Sensitive to write bandwidth, cache eviction, dirty pages | Write fresh data and verify results |
| Random write | Can be sensitive to write combining, atomicity, locality | Representative address distribution and concurrency |
| Mixed read/write | Closer to service workloads | Read/write ratio per telemetry |
| Object graph traversal | Cache misses, pointer chasing, real object layouts | Business benchmark or JMH simulating real data |
| GC object copy/scan | Heap reads/writes across GC phases | JFR/GC logs, heap footprint, and pauses |
| Initialization/cold mapping | Page faults, map/populate, first-touch | Measure startup/cold access separately from steady state |

Do not measure only **high sequential bandwidth** and conclude an application using maps/trees/graphs with many random reads will also be fast.

## 4. Bandwidth: distinct from latency and business throughput

### 4.1. Definitions and units

Memory bandwidth is expressed as:

\[
\mathrm{Bandwidth}=\frac{\mathrm{bytes\ read/written}}{\mathrm{elapsed\ seconds}}
\]

Usually **GiB/s** ($2^{30}$ bytes/s) or **GB/s** ($10^9$ bytes/s) is used and must be stated explicitly. For example, 26 **GiB/s** does not equal 26 **GB/s**.

Application throughput is:

\[
\mathrm{Application\ throughput}=
\frac{\mathrm{successful\ operations}}{\mathrm{seconds}}
\]

The two metrics are not identical:
- Memory bandwidth can rise from doing **more memory work** while the app processes fewer requests.
- CPU-bound workloads may gain nothing from higher bandwidth.
- A service may achieve good requests/second while needing little bandwidth and mostly waiting on I/O.
- GC can consume memory bandwidth without producing additional successful business operations.

### 4.2. "Peak" vs. "sustained under load" bandwidth

A device rated at 50 GiB/s theoretical bandwidth does not mean the application receives 50 GiB/s:
- NUMA placement and interconnects impose limits.
- Read/write mixes differ.
- CPU/cache coherence contends for bandwidth.
- GC threads, JIT, and application threads access memory concurrently.
- Thermal/power throttling and firmware error handling occur.
- Memory-device wear/health, OS/kernel scheduling, and shared resources affect results.

Report:
- read GiB/s and write GiB/s separately if isolatable;
- bandwidth at 1 thread, multiple threads, and saturation;
- sustained bandwidth over a sufficiently long window;
- throughput/p99 as bandwidth approaches saturation;
- thermal/power/error counters from reliable sources if available.

### 4.3. Avoid caches masking device characteristics

If a benchmark loops over an `int[1024]`, everything can fit in cache. Running on DRAM vs. alternative memory may look nearly identical because accesses **rarely touch the memory tier**.

Test multiple working-set sizes, such as:
- smaller than L3;
- roughly equal to L3;
- significantly larger than L3;
- close to production live-set footprint.

Vary memory pressure and concurrency to reveal where the device starts mattering. **Do not force oversized arrays inside production containers just to stress-test**, and do not run destructive device loads outside authorized test environments.

### 4.4. Cross-layer comparison units

| Question | Appropriate metric | Do not substitute with |
| --- | --- | --- |
| How long does each random dependent load take? | ns/access, cycles/access | Datasheet peak GB/s |
| How fast are large buffers copied/scanned? | Sustained GiB/s | p99 HTTP latency |
| How much work does hot-path code complete? | successful ops/s, CPU utilization | One read-bandwidth point |
| Are users experiencing sudden slowdowns? | p95/p99/p99.9 + timeouts | Mean ns/access |
| Is the heap hitting page faults/cold misses? | major/minor faults, mapping stats | Synthetic bandwidth |
| Is GC performing well on the device? | pause p99, cycles, allocation/stall rates | A single random read test |

## 5. Checking baseline conditions before benchmarking

### 5.1. Four compatibility layers

A "heap on memory device" configuration is only valid once verified across:

1. **Hardware/firmware:** device is memory-like with CPU-addressable load/store semantics and JVM-required atomic operations; sufficient capacity, ECC/error handling, support lifecycle, and maintainability.
2. **OS/kernel/filesystem:** correct drivers and memory-mapping/DAX mechanisms; filesystem and inode support, rather than merely mounting an arbitrary folder and setting a flag.
3. **JVM:** the HotSpot/JDK distribution genuinely supports `AllocateHeapAt` on the active OS/platform/GC, with no ignored/fallback warnings.
4. **Application/workload:** heap size, live-set, classloading/native memory, GC, security, latency SLOs, and fallbacks are satisfied.

If any layer fails, **stop before performance benchmarking**, as measurements may inadvertently measure DRAM/page cache or an unsupported JVM configuration.

### 5.2. DAX must be genuinely verified

On Linux:
- Identify the exact device, namespace, mountpoint, and filesystem with OS tools like `findmnt` and `lsblk` (in authorized environments).
- Check driver DAX support; `ndctl`/`daxctl` or corresponding platform tools may be needed **when the device specifically requires them**—do not assume every memory tier uses them.
- For file-based DAX, verify the file/inode's **S_DAX/STATX_ATTR_DAX** state per Linux kernel docs, not merely directory names.
- Use OS mapping/NUMA diagnostics to confirm pages actually land on the target memory tier.
- Ensure sufficient capacity, proper read/write permissions, ulimit/process resources, and cleanup policies.

**Mounting XFS/ext4 does not automatically enable DAX.** Kernel DAX depends on filesystem, driver, inode, and mount options. A regular NVMe SSD does not automatically provide byte-addressable CPU loads/stores through DAX heap mapping.

### 5.3. Launch scenario with clear preconditions

**Template only for use after hardware/OS/JDK are verified**, assuming an application `service.jar` and a suitable DAX mount `/mnt/memory-tier`:

```bash
# Baseline on the runtime's default heap:
java -Xms2g -Xmx2g -jar service.jar

# Candidate: same JDK, GC, heap, workload; change ONLY heap backing:
java -Xms2g -Xmx2g \
     -XX:AllocateHeapAt=/mnt/memory-tier \
     -jar service.jar
```

This is **POSIX shell** syntax; backslash `\` line continuation does not work like Bash in Windows PowerShell. These commands **do not run standalone**, as they require a real `service.jar`, suitable device resources, and OS/JVM support.

Do not use a real `/mnt/memory-tier` path if it points to a folder on an ordinary SSD/file cache and treat results as a non-DRAM heap. Verify the mapping.

### 5.4. Checking the flag and actual JVM

On a supporting HotSpot JDK:

```bash
java -version
java -XX:+PrintFlagsFinal -version
java -Xlog:help
```

Check `AllocateHeapAt` along with related heap/GC flags in `PrintFlagsFinal` or the equivalent command on the active JDK. Official JDK 25 syntax includes `-XX:AllocateHeapAt=<path>`, yet **the Java SE specification does not require every JVM vendor to support it**.

Additionally, inspect startup logs of the **candidate with the real path** to confirm:
- the VM does not warn that the flag is unsupported/ignored;
- mapping succeeds;
- there is no silent fallback to DRAM;
- GC is compatible;
- the process starts and operates properly.

**Do not treat the JVM exiting with code 0** as proof that the heap actually resides on the device; verify process mappings/device tiers with OS diagnostics, because the benchmark's goal is **real memory placement**.

### 5.5. Do not ignore the remaining DRAM regions

The official description of `AllocateHeapAt` notes that **code heap, metaspace, and thread stacks** remain in DRAM. Applications also have:
- direct buffers/native allocations;
- other mapped files;
- kernel/page cache;
- GC/compiler working memory;
- thread-local buffers and runtime structures.

If an alternative device has larger capacity yet host DRAM is too small for the rest, the JVM can still fail or suffer poor latency. Evaluate **total memory footprint** and do not treat "the heap was moved" as an automatic cure for every OOM.

## 6. Baseline/candidate: change one variable, hold the rest constant

### 6.1. Minimum experiment matrix

| Run | Heap backing | Remaining conditions | Objective |
| --- | --- | --- | --- |
| A | DRAM/default heap | Fixed JDK/GC/Xms/Xmx/CPU/workload | Baseline |
| B | Verified alternative memory device | **Same as A**, only adding `AllocateHeapAt` | Effect of memory placement |
| C | Alternative with different NUMA placement (if valid) | Document topology change | Investigate locality; **do not merge into main A/B** |
| D | Alternative device with different GC | Only when studying separate tuning | Do not attribute all differences to the device |

**One rule must be strictly aligned:** if the candidate holds twice the live-set of the baseline because extra capacity is available, you changed the **dataset size too**. That comparison can be useful for business value, yet does not isolate device performance impact. Run two rounds:
1. **Same-footprint comparison:** identical dataset, heap size, and request mix.
2. **Capacity-benefit comparison:** allow the candidate to run a larger workload (noting baseline cannot fit that scale) and measure overall value/cost/SLO.

### 6.2. Variables that must be locked

- JDK distribution, update/build, architecture, JVM flags, GC.
- `-Xms`/`-Xmx` and heap region sizing if explicitly configured.
- Startup/classpath/application artifact, library versions.
- CPU cores/quota/affinity, NUMA locality, and thermal conditions.
- OS/kernel, drivers, firmware, filesystem flags.
- Workload inputs, dataset size, hot/cold proportions.
- Load generator, arrival rate, concurrency, and retry policy.
- Page cache/page fault/warmup policies.
- Number of runs, duration per run, and sampling windows.
- Definitions of successful operations/timeouts/latency.

If B runs on JDK 25 while A runs on JDK 17, results cannot isolate the memory device's effect. If A uses G1 and B uses ZGC, the memory tier is not isolated either.

### 6.3. Randomize/alternate order and run multiple trials

Running A then B just once introduces **ordering bias**:
- page cache/file mappings for the second run are already warm;
- GC/JIT warmed in different states;
- host CPU contention shifts;
- device thermal/power state changes;
- NUMA placement for the second run happens to be luckier.

Repeat in an interleaved/randomized order like `A-B-B-A` across multiple trials, with a documented reset/warmup policy. Report **median, p95, or confidence intervals** for each relevant metric, plus sample/trial counts and failure counts.

**Do not** treat "candidate was 1.5% faster in one run" as solid proof when noise is ±5%.

### 6.4. Workloads must genuinely touch the heap

Important workloads:
- large object graph traversal, pointer-heavy structures;
- in-memory indices, search, maps/trees/graphs;
- write-intensive mutation and queues;
- GC-intensive allocation/copying;
- mixed read/write with production concurrency;
- startup loading large datasets;
- scans/batches with working sets larger than cache;
- end-to-end services including DB/network to assess real benefit.

**Avoid benchmarking only integer addition in a loop**, as it does not force the VM to touch the memory tier. Likewise, SSD file throughput via `fio` **cannot** substitute for heap memory-access latency; that is a different storage benchmark.

## 7. JMH microbenchmarks: understanding strengths and limits

### 7.1. Why not use an ad-hoc `nanoTime` loop?

Java microbenchmarks easily go wrong because:
- JIT eliminates dead code.
- Loop invariants get hoisted out of the loop.
- Data sits in CPU caches.
- Escape analysis eliminates heap allocations.
- Insufficient warmup measures interpreter/JIT compilation.
- GC pauses or safepoints mix into samples.
- Timer overhead dominates when each operation takes only a few ns.
- Missing process forks and unstable CPU/NUMA state.

**JMH (Java Microbenchmark Harness)** is OpenJDK's toolkit managing forks, warmup, measurement modes, threading, result consumption, and statistics. **Use a separately built JMH project** rather than pasting a benchmark into production `main`.

### 7.2. JMH example: dependent array reads

This is a **JMH class** requiring JMH dependencies and annotation processing (e.g., Maven archetype per official README); it **cannot** be run with just `javac HeapPointerChase.java` on a bare JDK.

```java
package bench;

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
@Warmup(iterations = 5, time = 2)
@Measurement(iterations = 8, time = 2)
@Fork(3)
public class HeapPointerChase {
    // 4 MiB or 128 MiB for int[]; 128 MiB may exceed LLC
    // but actual machine cache must be checked.
    @Param({"1048576", "33554432"})
    public int elements;

    private int[] next;
    private int cursor;

    @Setup(Level.Trial)
    public void init() {
        next = new int[elements];
        int mask = elements - 1;
        for (int i = 0; i < elements; i++) {
            next[i] = (i + 8191) & mask;
        }
        cursor = 0;
    }

    @Benchmark
    public int dependentReads() {
        int x = cursor;
        for (int i = 0; i < 4096; i++) {
            x = next[x]; // Each index depends on prior load.
        }
        cursor = x;
        return x;        // Consume result to inhibit elimination.
    }
}
```

**Correct interpretation:**
- Each benchmark invocation executes **4096 dependent array loads**, not one load.
- JMH `ns/op` here is **per invocation**, not automatically `ns/load`. To estimate `ns/load`, divide `ns/op` by 4096, noting it as an **estimate** without subtracting loop/benchmark overhead.
- 4 MiB of data may fit in cache, while 128 MiB may exceed LLC; actual cache sizes must be checked on the host.
- Stride 8191 over a power-of-two array cycles through many elements and avoids repeatedly reading a single fixed element. However, working-set access/memory-tier coverage must still be verified with a profiler.
- `@Fork(3)` means **three JVM forks** using the benchmark configuration's JVM flags. When running the candidate, pass `AllocateHeapAt` to JMH's **JVM forks**, not only to the parent launcher.
- This benchmark does not measure write bandwidth or service SLOs; separate tests are needed for those.

To set up the environment properly, follow the **OpenJDK JMH README** (Maven archetype) and build the benchmark jar; pass VM flags via `jvmArgs`/CLI mechanisms supported by your JMH version. **Do not record fixed expected numbers**, as values depend completely on CPU, memory tier, GC, and data.

### 7.3. Bandwidth benchmarks require a separate design

A sound JMH bandwidth benchmark typically:
- uses arrays/buffers much larger than the target cache;
- runs sequential read, sequential write, and mixed copy separately;
- counts **bytes genuinely read/written**, without double-counting when JVM caching/write-combining takes effect;
- uses state/objects to avoid dead-code elimination and verifies outputs;
- tests multiple thread counts to observe saturation;
- reports `GiB/s` at identical sizes/iterations;
- tracks GC allocations/timing so the benchmark does not turn into an object-creation test when memory bandwidth is the goal.

**Do not** claim `System.arraycopy`, a single Java statement, or `fio` accurately measures bandwidth across **all** memory-like devices. Native/OS profilers or hardware counters help validate conclusions at the physical layer.

## 8. End-to-end load test: the acceptance gate sits at application SLOs

### 8.1. SLOs must be defined beforehand

For example, a service has:
- `p99 request latency <= 10 ms` at target load;
- throughput **at least 90%** of DRAM baseline;
- error rate within project threshold;
- p99 GC pause within limit;
- zero crashes, data corruption, or restart failures during soak tests;
- capacity/cost gains large enough to offset operational overhead.

These thresholds are **illustrative policy examples**, not Java standards or universal SLAs for every application.

### 8.2. Measure across multiple load levels

Do not test only a low load. Measure:
1. Low load to observe baseline overhead.
2. Production-representative load.
3. Load near saturation.
4. Burst/peak load to observe queueing and GC.
5. Soak workload with full working set, concurrency, and realistic read/write mix.

If every request waits on an external DB during the test, memory-tier differences may be masked. End-to-end tests are still essential because SLOs reflect user experience. Combine microbenchmarks and service-level metrics to understand root causes.

### 8.3. Latency and throughput must be paired with error rates

Suppose a candidate returns 39,000 successful ops/s yet drops 5% of requests to errors: **offered** requests/s may look high while service quality drops. Report:
- offered requests/s;
- successful completed requests/s;
- non-2xx/error/timeout counts;
- latency distributions for both successful and failed requests per convention;
- queue wait and concurrency;
- retry storms/backpressure.

Do not strip failed requests from samples to make the candidate look "faster".

### 8.4. GC is a critical heap access path

GC can **read/write/scan/move objects** in patterns different from business code. Thus a candidate memory tier can affect:
- pause durations (p95/p99/p99.9);
- concurrent marking/scanning overhead;
- heap evacuation/copy bandwidth;
- allocation stalls or GC cycle duration;
- CPU utilization and memory bandwidth consumed by GC;
- process footprint and native memory.

**Keep GC/heap/flags identical** in the first A/B round. Using a different GC is a second tuning experiment, reported separately. Do not apply a DRAM-tuned GC blindly to another device and conclude all collectors perform equally poorly; nor arbitrarily swap GC on the candidate while claiming to measure "device impact".

### 8.5. JFR and GC logs: use within their proper scope

On HotSpot JDK 25, Java Flight Recorder and unified logging can inspect JVM behavior:

```bash
# Startup template with GC logging, requires a real service.jar:
java -Xms2g -Xmx2g \
     -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags \
     -jar service.jar

# Diagnose a running JVM (valid PID/attach permissions):
jcmd <PID> JFR.start name=memorytest settings=profile duration=60s filename=memorytest.jfr
jcmd <PID> GC.heap_info
```

These are **templates for environments with a compatible JVM**, not standalone commands; `<PID>` must be replaced with the actual PID. Do not run workload-disrupting commands while measuring production. JFR reveals GC, allocations, CPU, and thread stalls; **it does not by itself prove which memory tier holds each heap page**. Combine with OS/NUMA/DAX mapping.

At microsecond/nanosecond latencies, heavy logging/profiling adds overhead too. Use two phases:
- **Primary benchmark:** identical instrumentation levels, as balanced as possible.
- **Diagnostic run:** detailed JFR/profiler/logs to explain findings, never mixing numbers into the primary A/B if instrumentation overhead differs.

The Oracle JDK 25 troubleshooting guide notes that enabling **JFR Heap Statistics** can trigger old collections and affect pauses. Do not enable that feature during primary runs if evaluating tail GC latency.

## 9. Page faults, NUMA, and device placement: verify you are testing the right thing

### 9.1. First-touch and faults can skew early timing

An `mmap` does not guarantee all pages immediately have physical backing and residency. First access can trigger page faults/mapping work. If you measure only a very short burst, the candidate may look bad due to **cold faulting** rather than steady-state memory latency.

Report **two sets of results**:
- **Cold start/first-touch:** from launch or mapping until the working set has been touched.
- **Warm steady access:** after warmup and appropriate memory residency.

Do not swap them for one another. For scale-to-zero services or short batches, cold behavior is a key KPI; for multi-day services, steady behavior matters too.

### 9.2. Major vs. minor faults

Linux/OSes report major/minor page faults, though classification depends on mapping/file/device and kernel. A **minor fault** still carries page-table/mapping cost; a **major fault** may wait on I/O. DAX has distinct semantics, so do not infer from one counter alone that "the heap is completely in DRAM" or "DAX is inactive".

Check `/proc/<PID>/stat` or authorized OS tools alongside:
- actual file/device mappings;
- DAX inode/mount state;
- tier/NUMA page placement metrics if available;
- OS fault/latency counters;
- JVM logs and application performance.

### 9.3. Local vs. remote NUMA

A heap mapped on a NUMA node distant from the CPU can be slower due to **interconnect latency**, even for DRAM-like memory. Conversely, differing CPU affinity can mask a slower device.

A/B runs must record:
- CPU affinity/cpuset;
- NUMA topology;
- memory tier/node placement;
- thread pinning if used;
- OS automatic NUMA balancing/tiering/migration policy;
- CPU frequency/power and node contention.

Linux tools such as `numactl --hardware`, `numastat -p <PID>`, and `/proc/<PID>/numa_maps` can help, though **not every DAX/device type is accounted by these tools identically to DRAM**. Do not enforce a rule like "`numastat` shows X => heap is definitely on tier Y" without cross-checking mappings/drivers.

### 9.4. Device health and thermal state

A 30-second experiment can miss:
- thermal throttling after several minutes;
- effects when the device nears full;
- corrected/uncorrectable media errors;
- degraded modes after error counts rise;
- capacity/firmware wear and recoverability;
- maintenance downtime;
- host memory pressure/hotplug events.

If a device achieves good p99 only when idle/cool, yet degrades under sustained load, run **controlled soak and stress tests** before production deployment.

## 10. Stability: test like infrastructure, not just a benchmark

### 10.1. Risk categories and test scenarios

| Category | Scenario to test | Observation criteria |
| --- | --- | --- |
| Startup/mount | Missing device path, wrong permissions, non-DAX filesystem | JVM fails clearly; does not silently run on wrong backing |
| Capacity | Insufficient memory region for `-Xmx` and allocations | Clear error/limit; does not harm other processes |
| Long-running | 24h/72h or SLO duration, realistic workload | No crashes, memory leaks, error spikes, or latency drift |
| High occupancy | Large live set near operational capacity | Tail latency and GC still meet SLO |
| Concurrency | Many threads, multiple JVMs/containers sharing tier | Bandwidth contention, fairness, throttling |
| Restart | Repeated automated service start/stop | Every restart succeeds; cleanup and permissions intact |
| Failure injection | Device loss or I/O errors **in dedicated staging** | Error/failover behavior matches design; no business data loss |
| Security | Residual bytes, ownership, access control, key management | No secret leaks; artifacts cleaned per policy |
| Observability | JVM logs, OS metrics, device health counters | Failures detectable and attributable quickly |
| Rollback | Restart on DRAM baseline when feature flag disabled | Service recovers and durable data sources stay intact |

**Do not yank devices, format filesystems, simulate power faults, or inject faults in production** to prove stability. Use staging, test hosts, and infrastructure-approved fault-injection tools.

### 10.2. Soak tests must define duration and sampling

A 72-hour job reporting only "no errors seen" provides **incomplete information**. Report:
- start/end timestamps;
- successful operations, errors, timeouts;
- p99/p99.9 **per time window**, not only one aggregate percentile;
- throughput, GC pauses, page fault rates, CPU stalls;
- device temperature/health/firmware errors;
- attempted restarts and failures;
- data/working-set size and read/write mix;
- workload drift and OS state.

**Zero errors in 100,000 requests does not prove the true error probability is 0.** It is a sample observation with statistical uncertainty; very low failure-rate requirements demand larger sample sizes and/or stronger testing depending on risk.

### 10.3. Origins/cleanup of a mapped heap

A filesystem-backed heap on a persistent device can leave **residual data** or temporary runtime files after a process crashes depending on implementation/OS. This is a **security, compliance, and disk hygiene** concern.

Ensure:
- proper mountpoint/device permissions;
- least-privilege filesystem ownership and access policies;
- untrusted users cannot read/modify mapped contents;
- encryption/secure erase or lifecycle cleanup per security policy, **without promising that killing the JVM physically wipes all bytes**;
- inventory of where data may remain, key rotation, and post-crash inspection when appropriate;
- business durability separated into a managed database/log rather than relying on the memory image.

**Note:** this is not guidance to treat heap files as a recoverable storage format; that is precisely what JEP 316 **does not guarantee**.

### 10.4. Availability and fallback

If a production service depends on a mountpoint/device and it is unavailable, the application may fail to start. Design:
- device health checks before deploy;
- proper readiness/health failures when the JVM is not using the intended memory tier;
- rollback configuration to DRAM and a runbook;
- autoscaling/capacity planning if the cluster runs short of device-equipped nodes;
- avoid silent fallback that starves DRAM or masks device failures;
- record error source, device path, JDK build, and mapping status for investigation.

One valid choice is **fail-fast** when the memory tier fails compliance/performance requirements; another is **explicit fallback to DRAM** when headroom and policy allow. Do **not** assume the JVM falls back automatically the same way across every JDK release.

## 11. Decision gates before pilot

### 11.1. Separate mandatory conditions from economic goals

Set two verification tiers:

**Tier A — Minimum conditions to run a pilot:**
- Hardware/driver/DAX/JDK flags verified.
- GC/heap workload runs properly with zero data corruption.
- p99 request latency within threshold.
- Business throughput does not drop below permitted floor.
- Memory bandwidth satisfies hot-path requirements.
- Error/restart/soak tests pass predefined criteria.
- Observability, security policies, and DRAM rollback in place.

**Tier B — Benefits justifying investment:**
- higher capacity or lower TCO/GiB at equivalent SLO;
- meaningful increase in per-node/replica capacity or in-memory live set;
- measured power/DRAM footprint savings after accounting for device/OS costs;
- lower cloud/infrastructure spend without unacceptable operational risk.

**Do not use large capacity as an excuse to ignore data errors or SLO-violating tail latency.**

### 11.2. Illustrative hypothetical policy template

Suppose we have a DRAM baseline and two test candidates with **simulated** data:

| Metric | DRAM baseline | Device A | Device B |
| --- | ---: | ---: | ---: |
| p99 service latency | 4.0 ms | 4.8 ms | 8.5 ms |
| Sustained bandwidth | 30 GiB/s | 26 GiB/s | 21 GiB/s |
| Successful throughput | 42,000 ops/s | 39,000 ops/s | 32,000 ops/s |
| Errors / 100,000 requests | 0 | 0 | 5 |
| Successful restarts / 100 | 100 | 100 | 96 |
| Capacity | 256 GiB | 512 GiB | 1,024 GiB |

**Illustrative policy**:
- Candidate p99 ≤ baseline × **1.25** (≤ 5.0 ms).
- Candidate bandwidth ≥ baseline × **0.80** (≥ 24.0 GiB/s).
- Candidate successful throughput ≥ baseline × **0.90** (≥ 37,800 ops/s).
- Candidate errors ≤ 1 in at least 100,000 requests.
- At least 100 restarts and **all** succeed.
- Capacity ≥ 2 × baseline.
- Hardware/DAX/JVM validation, cost, security, and rollback must be **verified separately** before production.

Conclusions from the **simulated** dataset:
- **Device A passes** the quantitative gates above → **eligible for controlled pilot consideration**.
- **Device B fails** p99, bandwidth, throughput, reliability, and restarts despite 4x capacity → **fails the pilot gate**.
- **Neither is "production approved"** solely from an unmeasured table of numbers.

Thresholds like `25% p99 increase`, `20% bandwidth drop`, or `10% throughput drop` were chosen **strictly to practice policy design**. Services with strict SLOs may tolerate zero degradation, while batch systems may value capacity over request p99.

### 11.3. Do not wait until after benchmarking to pick thresholds

If thresholds are chosen **after seeing results**, evaluation is easily biased: you may relax SLOs just to let the candidate pass. Instead:
1. Agree on SLOs/guardrails with system owners.
2. Define metrics/measurement windows.
3. Define sample counts/trials/soak duration and failure policies.
4. Lock baseline and test setup.
5. Execute and collect data.
6. Apply policy via code/automation.
7. Hold a review on security/cost/fallback prior to rollout.

## 12. Complete Java 17+ lab: applying decision gates with simulated data

### 12.1. Purpose

`MemoryDeviceDecisionLab` **does not** measure real DRAM or DAX bandwidth, **does not** launch with `AllocateHeapAt`, reads no devices, and does not prove a real-world candidate meets SLOs. It takes **three synthetic records** matching the table above and deterministically computes pass/fail gates.

This is useful to:
- distinguish **p99 threshold** from **mean latency**;
- see why both bandwidth and throughput matter;
- enforce reliability, restart, and capacity checks;
- avoid pushing a candidate into production solely for large capacity.

The program runs on **Java 17+**, requires no libraries, and produces **29 exact lines of stdout**.

### 12.2. Code `MemoryDeviceDecisionLab.java`

```java
import java.util.Locale;

public class MemoryDeviceDecisionLab {
    // SIMULATED reporting data: not hardware measurements.
    record Metrics(
            String name,
            double p99Ms,
            double bandwidthGiBs,
            long successfulOpsPerSec,
            int errors,
            int requests,
            int restartSuccess,
            int restartAttempts,
            int capacityGiB) {

        Metrics {
            if (p99Ms <= 0 || bandwidthGiBs <= 0
                    || successfulOpsPerSec < 0
                    || errors < 0 || requests <= 0
                    || errors > requests
                    || restartSuccess < 0
                    || restartAttempts <= 0
                    || restartSuccess > restartAttempts
                    || capacityGiB <= 0) {
                throw new IllegalArgumentException(
                        "invalid metrics");
            }
        }
    }

    static boolean latencyOk(Metrics base, Metrics c) {
        return c.p99Ms() <= base.p99Ms() * 1.25;
    }

    static boolean bandwidthOk(Metrics base, Metrics c) {
        return c.bandwidthGiBs()
                >= base.bandwidthGiBs() * 0.80;
    }

    static boolean throughputOk(Metrics base, Metrics c) {
        return c.successfulOpsPerSec()
                >= base.successfulOpsPerSec() * 0.90;
    }

    static boolean reliabilityOk(Metrics c) {
        return c.errors() <= 1 && c.requests() >= 100_000;
    }

    static boolean restartsOk(Metrics c) {
        return c.restartAttempts() >= 100
                && c.restartSuccess() == c.restartAttempts();
    }

    static boolean capacityOk(Metrics base, Metrics c) {
        return (long) c.capacityGiB()
                >= 2L * base.capacityGiB();
    }

    static boolean eligible(Metrics base, Metrics c) {
        return latencyOk(base, c)
                && bandwidthOk(base, c)
                && throughputOk(base, c)
                && reliabilityOk(c)
                && restartsOk(c)
                && capacityOk(base, c);
    }

    public static void main(String[] args) {
        Metrics base = new Metrics(
                "DRAM", 4.0, 30.0, 42_000,
                0, 100_000, 100, 100, 256);
        Metrics a = new Metrics(
                "A", 4.8, 26.0, 39_000,
                0, 100_000, 100, 100, 512);
        Metrics b = new Metrics(
                "B", 8.5, 21.0, 32_000,
                5, 100_000, 96, 100, 1024);

        System.out.printf(Locale.ROOT,
                "baseline p99 ms: %.1f%n", base.p99Ms());
        System.out.printf(Locale.ROOT,
                "policy max p99 ms: %.1f%n",
                base.p99Ms() * 1.25);
        System.out.printf(Locale.ROOT,
                "policy min bandwidth GiB/s: %.1f%n",
                base.bandwidthGiBs() * 0.80);
        System.out.printf(Locale.ROOT,
                "policy min successful ops/s: %.0f%n",
                base.successfulOpsPerSec() * 0.90);

        System.out.printf(Locale.ROOT,
                "candidate A p99 ms: %.1f%n", a.p99Ms());
        System.out.printf(Locale.ROOT,
                "candidate A bandwidth GiB/s: %.1f%n",
                a.bandwidthGiBs());
        System.out.println("candidate A successful ops/s: "
                + a.successfulOpsPerSec());
        System.out.printf(Locale.ROOT,
                "candidate A capacity ratio: %.1f%n",
                (double) a.capacityGiB()
                    / base.capacityGiB());

        System.out.println("candidate A p99 gate: "
                + latencyOk(base, a));
        System.out.println("candidate A bandwidth gate: "
                + bandwidthOk(base, a));
        System.out.println("candidate A throughput gate: "
                + throughputOk(base, a));
        System.out.println("candidate A errors gate: "
                + reliabilityOk(a));
        System.out.println("candidate A restart gate: "
                + restartsOk(a));
        System.out.println("candidate A pilot eligible: "
                + eligible(base, a));

        System.out.println("candidate B p99 gate: "
                + latencyOk(base, b));
        System.out.println("candidate B bandwidth gate: "
                + bandwidthOk(base, b));
        System.out.println("candidate B throughput gate: "
                + throughputOk(base, b));
        System.out.println("candidate B errors gate: "
                + reliabilityOk(b));
        System.out.println("candidate B restart gate: "
                + restartsOk(b));
        System.out.println("candidate B pilot eligible: "
                + eligible(base, b));
        System.out.println(
                "candidate B larger capacity alone enough: "
                        + eligible(base, b));

        System.out.printf(Locale.ROOT,
                "latency ratio A: %.2f%n",
                a.p99Ms() / base.p99Ms());
        System.out.printf(Locale.ROOT,
                "bandwidth relative A percent: %.1f%n",
                a.bandwidthGiBs() * 100.0
                    / base.bandwidthGiBs());
        System.out.printf(Locale.ROOT,
                "throughput relative A percent: %.1f%n",
                a.successfulOpsPerSec() * 100.0
                    / base.successfulOpsPerSec());

        System.out.println("candidate A incidents: "
                + a.errors() + "/" + a.requests());
        System.out.println("candidate B incidents: "
                + b.errors() + "/" + b.requests());
        System.out.println("candidate A restarts: "
                + a.restartSuccess()
                + "/" + a.restartAttempts());
        System.out.println("candidate B restarts: "
                + b.restartSuccess()
                + "/" + b.restartAttempts());
        System.out.println(
                "synthetic inputs, not benchmarks: true");
    }
}
```

### 12.3. Compile and run

Use a currently supported JDK 17+:

```bash
javac MemoryDeviceDecisionLab.java
java MemoryDeviceDecisionLab
```

The lab needs no special device, does not set `-XX:AllocateHeapAt`, and does not stress memory. It can run on Windows/Linux/macOS under the Java 17+ contract.

### 12.4. Exact stdout — 29 lines

```text
baseline p99 ms: 4.0
policy max p99 ms: 5.0
policy min bandwidth GiB/s: 24.0
policy min successful ops/s: 37800
candidate A p99 ms: 4.8
candidate A bandwidth GiB/s: 26.0
candidate A successful ops/s: 39000
candidate A capacity ratio: 2.0
candidate A p99 gate: true
candidate A bandwidth gate: true
candidate A throughput gate: true
candidate A errors gate: true
candidate A restart gate: true
candidate A pilot eligible: true
candidate B p99 gate: false
candidate B bandwidth gate: false
candidate B throughput gate: false
candidate B errors gate: false
candidate B restart gate: false
candidate B pilot eligible: false
candidate B larger capacity alone enough: false
latency ratio A: 1.20
bandwidth relative A percent: 86.7
throughput relative A percent: 92.9
candidate A incidents: 0/100000
candidate B incidents: 5/100000
candidate A restarts: 100/100
candidate B restarts: 96/100
synthetic inputs, not benchmarks: true
```

Verified on a **modern JDK** with the fixtures above. `Locale.ROOT` keeps decimal points consistent when formatting numbers. The result `pilot eligible: true` means **only that it passed the synthetic thresholds defined by the lab**—it is **not** a real operational decision or statement about any specific memory device's performance.

### 12.5. Result analysis

**Device A — p99:** `4.8 / 4.0 = 1.20`, a 20% increase, still under the 25% threshold. However, if an application had `p99 <= 4.5 ms`, candidate A would be rejected. SLOs must be chosen upfront.

**Device A — bandwidth:** `26 / 30 × 100 ≈ 86.7%` of baseline, above the 80% threshold. Device A is not "faster than DRAM"; it can be **slower** in bandwidth yet qualify for a capacity/cost trade-off.

**Device A — throughput:** `39000 / 42000 × 100 ≈ 92.9%`, meeting the ≥ 90% threshold in the example.

**Device A — reliability:** 0 errors in 100,000 requests and 100/100 successful restarts per fixture. That is a **simulated observation**; even real data with 0 errors **does not prove risk is 0**. Soak, fault-recovery, health, backup, and monitoring must still follow.

**Device A — capacity:** 512 GiB vs. 256 GiB baseline, ratio 2.0. True economic benefit still requires checking pricing, maintenance, power, procurement, availability, and DRAM still used for non-heap regions.

**Device B:** 1,024 GiB capacity is 4x larger, yet p99, bandwidth, throughput, errors, and restarts all fail → fails the pilot under that policy. This is how you avoid trading away **data correctness/availability** merely for more memory.

**This result does not compare all real devices.** It is a lesson on multi-guardrail decision-making, not a ranking of DRAM/NVDIMM/CXL.

## 13. What structure should an experiment report have?

### 13.1. Report template

| Item | What to record |
| --- | --- |
| Objective | Lower cost/GiB or increase capacity without breaking SLO |
| JDK/runtime | Distribution, major/update/build, HotSpot flags, GC |
| Device | Device type, firmware, driver, DAX/NUMA mode, capacity, health |
| Mapping verification | Evidence the heap is genuinely on the intended memory tier |
| Platform | OS/kernel, CPU/NUMA topology, container/cgroup settings |
| Baseline | DRAM heap, identical `-Xms/-Xmx`, app artifact, and workload |
| Candidate | `-XX:AllocateHeapAt`, device path, identical setup |
| Workload | Dataset size, object graph, read/write ratio, concurrency |
| Measurement | JMH suite, service load test, GC logs/JFR, OS profiler |
| Latency | access ns/op, service p50/p95/p99/p99.9, timeouts |
| Bandwidth | sustained read/write GiB/s and thread count |
| Throughput | successful ops/s and error rate |
| Memory/GC | resident footprint, heap usage, GC pause/cycle metrics |
| Stability | soak hours, failed requests, device errors, restarts, rollback |
| Statistics | number of runs, sample counts, variance/CI, A/B ordering |
| Cost & supply | price/usable GiB, warranty/firmware lifecycle, operations |
| Decision | GO to pilot / HOLD / NO-GO, rationale, owner, next steps |

A report saying "heap on device is 10% faster than DRAM" without stating **which metric**, data, JDK/GC, sample size, or mapping verification is **insufficient** for decision-making.

### 13.2. Use proper time horizons

Startup metrics:
- launch → JVM ready;
- launch → application ready;
- first successful request.

Steady-state metrics:
- sufficient warmup for JIT/GC stabilization;
- measure continuous load for 5–30 minutes or an appropriate window;
- per-window latency/throughput/errors;
- multiple runs, excluding training/setup from per-request latency.

Stability metrics:
- 24/72-hour soak or as required;
- varying memory occupancy and device health;
- staging restart/loss-of-mount tests;
- failover and rollback.

These horizons **do not substitute for each other**. A candidate with slower startup but higher throughput must still be evaluated against real SLOs.

### 13.3. Data and integrity criteria

The memory tier used for the Java heap must preserve the **Java semantics** the application expects:
- accurate reads/writes and required atomicity;
- zero silent corruption;
- GC heap remains consistent;
- upon hardware errors, the service detects and responds per policy;
- durable business data stored in a system with a clear contract;
- no residual secret leaks in files/devices.

**Do not choose a device solely for a good bandwidth chart** if it fails atomic operations or error-handling criteria. A Java application passing unit tests for a few minutes does not verify reliability on new hardware/mappings.

## 14. Common errors/misconceptions

| False claim | Why it is wrong | Right approach |
| --- | --- | --- |
| "`-XX:AllocateHeapAt` makes the Java heap automatically persistent" | No object-graph recovery/persistence contract | Use database/logs for durable data |
| "Any SSD works as mapped non-DRAM Java heap" | SSD block I/O ≠ memory-like DAX load/store semantics | Check hardware, driver, inode DAX |
| "As long as the path exists, the heap uses the device" | May map to wrong tier/lack support | Verify startup logs, OS mappings, and placement |
| "CXL memory is always like filesystem DAX" | CXL has multiple memory topology modes | Rely on OS exposure and JDK support |
| "The JDK 10 flag was surely removed, no need to check modern JDKs" | `AllocateHeapAt` remains documented in Oracle JDK 25 | Check current runtimes |
| "Optane PMem is the default new purchase choice" | Product line was discontinued/EOL by Intel | Verify current hardware support/lifecycle |
| "Object heap on device means metaspace/stacks live there too" | JDK manpage notes those regions stay in DRAM | Measure total process RAM/NUMA |
| "High sequential GiB/s means good p99" | Bandwidth and random access latency differ | Measure both and end-to-end SLOs |
| "One `int[1024]` suffices to benchmark device latency" | Data may fit in CPU cache | Working set exceeding cache, dependent loads |
| "Java `nanoTime` around a loop is a standard benchmark" | JIT/warmup/GC/timer overhead | Use JMH + profiler + service load test |
| "JMH ns/op equals ns/array access" | One invocation can execute many loads | Count actual ops and document normalization |
| "Running B after A once is enough" | Cache, thermal, noise, and ordering bias | Multiple trials, reversed A/B |
| "You can skip measuring GC and declare the device safe" | GC scans/copies objects and causes tail pauses | JFR/GC logs/allocations |
| "Mean latency is unchanged so user experience is unchanged" | Tail p99/p99.9 may worsen | Measure latency distributions |
| "Dropping timeouts from latency makes reporting accurate" | Survival bias/coordinated omission | Report failures/timeouts and offered load |
| "Total iostat throughput is Java heap bandwidth" | Block/file I/O counters differ from heap loads/stores | Use memory benchmarks and device-specific counters |
| "One `numastat` output suffices to prove DAX placement" | DAX/accounting can differ from conventional pages | Use mapping/driver/inode evidence |
| "Higher capacity than DRAM means candidate is always better" | Tail latency, GC, errors, and operations matter | Predeclared gates and cost-benefit |
| "Zero errors in one hour means production-ready" | Rare events need samples/soak and fault tests | Measure sufficient reliability and rollback |
| "Kernel crash data remains so Java heap can be restored" | Memory image has no Java persistence contract | Do not use heap files like databases |
| "Changing GC/JDK simultaneously is fine" | Confounding variables | Isolate each experiment |
| "Putting a path in the JDK command means the flag is cross-platform" | Flag is HotSpot/platform-dependent | Check OS/JVM/GC support |

## 15. Exercises with answers

### Exercise 1 — Goal of JEP 316

**Prompt:** Was JEP 316 in Java 10 designed so all Java objects automatically persist across restarts?

**Answer:** No. JEP 316 enables **placing the object heap on an alternative memory device** with suitable load/store semantics. There is no contract to recover the object graph and JVM state across crashes.

### Exercise 2 — Filesystem suitability

**Prompt:** You have an NVMe SSD containing `/mnt/data`. Can you run `java -XX:AllocateHeapAt=/mnt/data` and claim you are measuring a non-DRAM memory-like device?

**Answer:** No. A directory path does not prove a memory-addressable/DAX device. You must verify hardware/driver/filesystem/inode DAX and VM mapping.

### Exercise 3 — Distinguishing latency and bandwidth

**Prompt:** A candidate has 30 GiB/s sequential bandwidth close to DRAM, yet double the random read latency. Is that a contradiction?

**Answer:** No. Bandwidth with multiple requests/prefetching can be high while single dependent-load latency remains high. Pointer-chasing workloads can take a heavy hit.

### Exercise 4 — Choosing working set

**Prompt:** Why can't a benchmark using a 4 KiB array characterize a 512 GiB memory device?

**Answer:** The array can fit completely in cache. Seeing the memory tier requires a sufficiently large working set and verifying actual memory accesses.

### Exercise 5 — Candidate A latency ratio

**Prompt:** DRAM p99 is 4.0 ms, candidate A is 4.8 ms. What is the percentage increase?

**Answer:** `(4.8 − 4.0) / 4.0 × 100 = 20%`. With a max 25% increase gate, candidate A passes the gate **in the hypothetical example**.

### Exercise 6 — Candidate A bandwidth ratio

**Prompt:** DRAM is 30 GiB/s, candidate A is 26 GiB/s. What percentage of baseline does the candidate retain?

**Answer:** `26 / 30 × 100 ≈ 86.7%`, exceeding the ≥ 80% gate, though **not faster than DRAM** on this metric.

### Exercise 7 — Application throughput

**Prompt:** Baseline 42,000 successful ops/s and candidate A 39,000. Remaining ratio?

**Answer:** `39000 / 42000 × 100 ≈ 92.9%`, passing the ≥ 90% gate. Do not call this figure memory bandwidth.

### Exercise 8 — Candidate B capacity

**Prompt:** Candidate B has 4x DRAM capacity, yet 8.5 ms p99, 32,000 ops/s throughput, 5 errors, and 4 failed restarts. Does it qualify for the pilot under the policy above?

**Answer:** No. It passes the capacity gate but fails latency/bandwidth/throughput/reliability/restarts. Never trade away data correctness or availability merely for capacity.

### Exercise 9 — JMH ns/op

**Prompt:** JMH runs 4096 dependent loads per invocation. If 20,480 ns/op is measured, can that be called 20,480 ns per load?

**Answer:** No. The estimate is `20480 / 4096 = 5 ns/load`, before subtracting overhead and cache/JIT effects; report actual load counts and normalization method.

### Exercise 10 — Measuring p99 with too few samples

**Prompt:** 10 samples include one 100 ms spike. Nearest-rank p99 computes to 100 ms. Is that enough to conclude this is the service's true p99?

**Answer:** No. Too few samples to estimate long-term tail behavior. Many observations, trials, peak workloads, and failure accounting are needed.

### Exercise 11 — GC effects

**Prompt:** Request p50 barely changes, yet GC pause p99 spikes. Can GC be ignored if throughput looks better?

**Answer:** No if the latency SLO is pause-sensitive. Monitor service p99/p99.9, GC logs/JFR, and load mix at peak.

### Exercise 12 — CPU/NUMA confounding

**Prompt:** Baseline ran on NUMA-local CPUs, while the candidate ran on NUMA-remote CPUs with a different CPU quota. Can differences be attributed to the memory device?

**Answer:** No. Control CPU affinity/NUMA/cgroup or isolate in separate experiments.

### Exercise 13 — 0 errors is not 0 error probability

**Prompt:** Zero errors appeared in 100,000 requests; can you declare 100% zero error risk forever?

**Answer:** No. That is one sample with statistical uncertainty. Rare faults require long-running tests, large samples, safe fault injection, and monitoring.

### Exercise 14 — Heap files and sensitive data

**Prompt:** The process exited; can you assume all sensitive bytes on a memory-like persistent device automatically disappeared?

**Answer:** No. The device can retain residual bytes; access controls, data lifecycle, and secure cleanup per policy are required, rather than relying on process exit.

### Exercise 15 — What remains in DRAM

**Prompt:** Does `-XX:AllocateHeapAt` move thread stacks, metaspace, and JIT code cache to the device?

**Answer:** Per Oracle JDK 25's flag description, **no**: those regions remain in DRAM. The heap is the component placed on the suitable memory device.

### Exercise 16 — When is it GO?

**Prompt:** Candidate A passed 6 simulated thresholds in the lab. Does that mean push straight to production?

**Answer:** No. It is only "eligible for pilot consideration". Before production, mapping verification, real benchmarks, soak tests, error recovery, security, TCO, supply chain, and rollback are still needed.

### Exercise 17 — Device failure

**Prompt:** To prove device recovery, should you pull memory power on a production node serving users?

**Answer:** No. Destructive or data-corrupting fault injection belongs only on authorized staging/test infrastructure with safe runbooks. Production needs failover/rollback strategies, not reckless actions.

### Exercise 18 — JFR data and placement

**Prompt:** JFR shows good CPU/GC p99. Is that enough to prove the Java heap is mapped to the right memory tier?

**Answer:** Not yet. JFR is JVM activity/latency evidence, not automatic placement confirmation. Verify DAX/file/device/NUMA mappings at the OS level.

## 16. Adoption decision checklist

- [ ] JDK/HotSpot distribution, update/build, OS, and GC verified to support `AllocateHeapAt`.
- [ ] Checked hardware load/store semantics, atomic operations, drivers, and firmware.
- [ ] Device still has active support/maintenance; not buying EOL hardware by default.
- [ ] DAX/file mapping verified **for real**; not taking directory existence as proof.
- [ ] Evidence that heap resides on the intended tier without DRAM/page-cache fallback.
- [ ] Proper DRAM baseline with identical JDK/GC/`-Xms`/`-Xmx`/CPU/dataset.
- [ ] Separated same-footprint and capacity-benefit workloads.
- [ ] Benchmarked random dependent latency, sequential read/write bandwidth, object traversal, and GC.
- [ ] Working set large enough not to measure only CPU caches.
- [ ] Used JMH with forks/warmup/measurement; disallowed dead-code elimination or meaningless loops.
- [ ] Properly accounted `ns/op` (per invocation) and bytes/s without conflating GiB/GB units.
- [ ] Measured end-to-end successful ops/s and p95/p99/p99.9 request latency across offered loads.
- [ ] Reported timeouts/5xx, queue waits, retries; avoided coordinated omission and survival bias.
- [ ] Collected GC pauses/cycles, allocations, CPU stalls, page faults, and NUMA placement.
- [ ] Separate cold-start/first-touch and warm steady-state results.
- [ ] Controlled CPU quotas, affinity, thermal/load, page cache, and NUMA.
- [ ] Multiple trials, randomized/alternating A/B, variance/confidence reported.
- [ ] Soak test long enough, reporting per-window errors and device health.
- [ ] Safe restart/failure-injection tests without causing outages in production.
- [ ] Security policy for mapped heap bytes and secret protection.
- [ ] Not using memory heap as persistent data with a crash-recovery contract.
- [ ] Clear rollback to DRAM and sufficient DRAM headroom if fallback is needed.
- [ ] Predeclared decision gates covering SLO + reliability + capacity/cost.
- [ ] Not promoting a candidate to production solely for larger capacity.
- [ ] Ran `MemoryDeviceDecisionLab.java` and checked the **29 synthetic stdout lines**, without treating it as a real benchmark.

## 17. Conclusion

**Evaluating a Java heap on a memory device must start from compatibility and SLO measurements, not merely from being able to pass a JVM flag.** JEP 316 from Java 10 and `-XX:AllocateHeapAt=<path>` remain documented in Oracle JDK 25, yet require a **memory-like device meeting DRAM semantics**, suitable OS/driver/DAX mapping, and verification of actual heap placement.

Before adopting:
1. **Measure memory-access latency and bandwidth across multiple access patterns**, avoiding cache/JIT masking the device.
2. **Measure tail latency, successful throughput, and GC of the real application** against an identical DRAM baseline.
3. **Test long runs, restart/failure recovery, security, and rollback**, never treating 0 errors in a single run as an absolute guarantee.
4. **Set GO/HOLD/NO-GO thresholds before running benchmarks** and weigh capacity/cost alongside service quality.
5. **Never confuse a persistent device with persistent Java objects**, and never rely on EOL hardware products as default recommendations.

A candidate may have lower bandwidth than DRAM yet still fit a workload needing large capacity **if** all SLO/reliability gates truly pass. A candidate with superior capacity that fails p99/GC/availability gates should not be deployed. This principle remains sound on modern JDKs as device types and memory-tiering mechanisms continue evolving.

## 18. Official references

- [OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): motivation and limits of the HotSpot mechanism from Java 10.
- [Oracle Java SE 25 — The java Command, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): heap allocation option to memory device, load/store semantics, and regions remaining in DRAM.
- [Linux Kernel — Direct Access for files (DAX)](https://docs.kernel.org/filesystems/dax.html): bypassing page cache, DAX filesystem/inode flags, and driver/hardware requirements.
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): setting up and running Java microbenchmarks with forks/warmup/measurement.
- [Oracle Java SE 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): latency, GC, CPU, contention, and event-recording overhead notes.
- [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, jcmd, and performance diagnostic techniques.
- [Oracle Java SE 25 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/): reading pause/throughput metrics and configuring GC on modern JDKs.
- [Linux Kernel — Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): CPU/memory limits and counters that can affect benchmarks.
- [Intel Support — Customer Support Options for Discontinued Optane Products](https://www.intel.com/content/www/us/en/support/articles/000024320/technologies/memory-and-storage.html): EOL/EOIS status of many Optane lines, avoiding outdated procurement recommendations.
- [Intel Support — Optane Business Update](https://www.intel.com/content/www/us/en/support/articles/000091826/memory-and-storage.html): discontinuation of Optane development and support policy for existing products.
