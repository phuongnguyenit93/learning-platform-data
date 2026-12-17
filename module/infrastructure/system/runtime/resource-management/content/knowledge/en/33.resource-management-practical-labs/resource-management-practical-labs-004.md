# Reproducing a Heap Leak via Cache and Analyzing a Heap Dump

## 1. Lab Objectives

This lab creates an unbounded cache in an isolated JVM, observes the heap growing with entry count, captures heap dumps at multiple checkpoints, and uses Eclipse Memory Analyzer (MAT) to trace the reference chain retaining objects. Afterward, you replace the unbounded cache with a weight/TTL-bounded cache and rerun to verify that retained heap stabilizes.

After completing this lab, you will be able to:

- Distinguish temporarily high heap usage from unintended long-term object retention.
- Reproduce unbounded cache retention that can lead to `OutOfMemoryError: Java heap space`.
- Use `jcmd` to collect heap summaries, class histograms, and heap dumps.
- Read Histogram, Dominator Tree, and Path to GC Roots in MAT.
- Identify a static cache as the GC root path retaining the map, entries, and payloads.
- Bound a cache by entry count/weight, TTL, and eviction policy.
- Verify the fix using a load/soak test and cache metrics.

This lab intentionally generates memory pressure. Run it only in an isolated JVM/container with a bounded `-Xmx` and a volume with enough space for heap dumps. Do not run leaking code on production services or shared machines.

## 2. Understanding Heap Leaks via Cache

The Garbage Collector only reclaims objects that are no longer reachable from GC roots. If a cache holds strong references to entries and entries hold strong references to payloads, the entire object graph remains reachable even when the application no longer needs that data.

In this lab, the reference chain has the form:

```mermaid
flowchart TD
    A[GC root / classloader] --> B[Class CacheLeakLab]
    B --> C[static field CACHE]
    C --> D[ConcurrentHashMap]
    D --> E[Map Node]
    E --> F[CacheEntry]
    F --> G[byte[] payload 2 KiB]
```

A cache can be a valid structure that intentionally retains objects. The problem arises when there is no bound on size, TTL, invalidation, or appropriate lifecycle. Technically, the objects remain reachable; this is usually *unbounded retention* or a *cache leak*, not unreachable objects that the GC failed to collect.

Distinguish three cases:

| Case | Symptom | Action |
|---|---|---|
| Temporary allocation | Heap rises during bursts then drops after GC | Check allocation rate, GC, and workload |
| Valid cache growing within bounds | Cache reaches max size/weight then stabilizes; eviction runs | Check sizing, hit rate, and freshness |
| Unbounded cache retention | Entries/retained heap grow with key cardinality without plateauing | Add bounds, TTL, invalidation, and clear ownership |

A single heap dump shows what objects exist, which is insufficient to conclude a leak. You must compare multiple snapshots under the same workload or observe after traffic subsides and GC completes.

## 3. Preparing the Environment

Requirements:

- JDK 17 or newer to compile and run the examples.
- `jcmd` from the same major JDK or a version compatible with the target JVM.
- Eclipse Memory Analyzer (MAT) to open `.hprof` files.
- A dedicated working directory with enough disk space for multiple heap dumps.
- An isolated JVM running with a finite max heap.

Verify tools:

```powershell
java -version
javac -version
jcmd -h
```

Create the lab directories in PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path out, dumps
```

If running on Linux/macOS, create both directories with `mkdir -p out dumps`. Run in the same host/namespace so `jcmd` sees the target process; if the JVM runs inside a container, the dump paths must exist and be writable in the filesystem seen by the JVM.

## 4. Creating a Program with an Unbounded Cache

Create the file `CacheLeakLab.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class CacheLeakLab {
    private static final int PAYLOAD_BYTES = 2 * 1024;
    private static final Map<String, CacheEntry> CACHE = new ConcurrentHashMap<>();
    private static long nextId;

    private static final class CacheEntry {
        private final long id;
        private final long createdAtMillis;
        private final byte[] payload;

        private CacheEntry(long id, byte[] payload) {
            this.id = id;
            this.createdAtMillis = System.currentTimeMillis();
            this.payload = payload;
        }

        private int payloadBytes() {
            return payload.length;
        }
    }

    private static void growTo(long targetSize) {
        while (nextId < targetSize) {
            long id = ++nextId;
            byte[] payload = new byte[PAYLOAD_BYTES];
            Arrays.fill(payload, (byte) (id & 0x7f));
            CACHE.put("entry-" + id, new CacheEntry(id, payload));
        }
    }

    public static void main(String[] args) throws IOException, InterruptedException {
        long[] checkpoints = {10_000, 30_000, 60_000, 90_000};

        try (BufferedReader input = new BufferedReader(new InputStreamReader(System.in))) {
            for (long checkpoint : checkpoints) {
                growTo(checkpoint);
                double payloadMiB = CACHE.size() * (double) PAYLOAD_BYTES
                        / (1024.0 * 1024.0);

                System.out.printf(
                        "entries=%d, payload-only~=%.1f MiB%n",
                        CACHE.size(), payloadMiB);
                System.out.println(
                        "Capture a heap dump in another terminal, then press Enter.");
                input.readLine();
            }

            System.out.println("Continuing unbounded growth; stop after OOME or Ctrl+C.");
            while (true) {
                growTo(nextId + 1_000);
                Thread.sleep(100);
            }
        }
    }
}
```

`CACHE` is a static field with no eviction. Each entry holds a 2 KiB `byte[]` along with the key and object metadata. The program creates checkpoints at 10,000, 30,000, 60,000, and 90,000 entries and waits for Enter so you can capture a dump. After the final checkpoint, the program keeps growing the cache until stopped manually or heap is exhausted.

The `payload-only` figure counts only the byte array, not keys, `CacheEntry`, map nodes, table arrays, and object overhead. Actual heap usage is larger. The entry count at the moment of OOME depends on the JDK, object layout, and heap size; do not use that number as a benchmark.

## 5. Compiling and Running in a Bounded JVM

Compile:

```powershell
javac -d out CacheLeakLab.java
```

Run with a 384 MiB max heap and enable heap dump on Java heap OOME:

```powershell
java -Xms128m -Xmx384m `
  -XX:+HeapDumpOnOutOfMemoryError `
  -XX:HeapDumpPath=dumps/heap-on-oome.hprof `
  -cp out CacheLeakLab
```

Keep this window open. The program pauses at each checkpoint waiting for Enter. Open a second terminal on the same host/namespace to run `jcmd`. If using a container, create the `dumps` directory inside the container and mount a volume with sufficient space; host paths do not automatically exist inside the container.

`-Xmx384m` limits the Java heap, not the entire process RSS or container memory. Set the container memory limit high enough above max heap for the JVM to use metaspace, code cache, thread stacks, direct/native memory, and runtime overhead. Do not set max heap equal to the entire container limit.

Before running, verify the dump directory has enough disk/quota. Heap dumps can be nearly as large as used heap and contain sensitive data; use only dummy data in labs.

## 6. Finding the PID and Inspecting the JVM

In the second terminal:

```powershell
jcmd -l
```

Pick the PID of `CacheLeakLab`, then inspect:

```powershell
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> GC.heap_info
```

Replace `<pid>` with the actual PID without angle brackets. Confirm `-Xmx384m`, `HeapDumpOnOutOfMemoryError`, and the expected main class. `VM.command_line` may contain sensitive details in real applications; redact before sharing.

## 7. Capturing Heap Dumps at Multiple Checkpoints

When the program prints `entries=10000` and waits for Enter, take a snapshot:

```powershell
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram > dumps/histogram-10k.txt
jcmd <pid> GC.heap_dump dumps/heap-10k.hprof
```

Once the dump completes, return to the program's terminal and press Enter to advance to the next checkpoint. Repeat at 30k, 60k, and 90k, naming files after the checkpoint:

```powershell
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram > dumps/histogram-60k.txt
jcmd <pid> GC.heap_dump dumps/heap-60k.hprof
```

You do not have to capture every checkpoint if disk space is tight; at a minimum, keep an initial snapshot and a snapshot after the cache has clearly grown. Use the same command and policy across snapshots so they remain comparable.

Before running, check the target JVM's command help:

```powershell
jcmd <pid> help GC.heap_dump
jcmd <pid> help GC.class_histogram
```

On HotSpot, `GC.heap_dump` by default usually triggers a Full GC before writing the dump; the `-all` option changes this behavior and may include unreachable objects. Check help on the target JDK as options/semantics can vary. Full GC and heap traversal can cause long pauses, CPU load, and I/O; this is an isolated lab so it is acceptable to obtain clean snapshots of live objects for comparison.

`GC.class_histogram` may also require a safepoint/heap walk and incur overhead. Do not run histograms or heap dumps frequently on production without evaluating impact.

## 8. Letting the JVM Generate a Heap Dump on OOME

After the 90k checkpoint, press Enter one last time so the program continues growing the cache. When the heap runs out of space, the JVM typically throws `OutOfMemoryError: Java heap space`. If the JVM still has sufficient capacity and the path is writable, `-XX:+HeapDumpOnOutOfMemoryError` requests a dump at:

```text
dumps/heap-on-oome.hprof
```

Dump creation is not guaranteed: disk/quota may fill up, the process may be OS OOM-killed before the JVM handles OOME, or the error may belong to another native region. If the container receives `SIGKILL`, the JVM has no chance to run the heap dump handler. That is why this lab bounds heap separately and leaves container memory headroom.

After OOME, the program may exit or remain in an unstable state depending on how the error is handled. Do not keep using a faulted process as a normal service; record logs and dumps and end the lab.

## 9. Opening Heap Dumps in Eclipse MAT

Open MAT, choose **File → Open Heap Dump**, and open `heap-10k.hprof` first. Then open `heap-60k.hprof` or the OOME dump to compare. If MAT prompts to generate a Leak Suspects Report, you can generate it for initial hints; final conclusions must be based on the Histogram, Dominator Tree, and reference paths.

Analysis steps:

1. Open **Histogram** and group by class.
2. Locate `CacheLeakLab$CacheEntry`, `byte[]`, `String`, and `ConcurrentHashMap$Node`.
3. Sort by count and shallow heap to see classes growing across checkpoints.
4. Select the relevant `CacheEntry` or map objects and open **Dominator Tree**.
5. Look for objects with large retained heap; check whether the static map dominates/retains a subtree containing payloads.
6. Select the map/cache object and run **Path to GC Roots** to find strong reference paths.
7. Confirm the path starts at the static field `CacheLeakLab.CACHE`.
8. Compare object counts/retained heap between the 10k and 60k snapshots or the OOME dump.

Menu names may vary slightly by MAT version. Leak Suspects is a heuristic, not automatic proof; always verify root paths and ownership.

## 10. Reading the Histogram

In the lab's histogram, the notable classes are:

| Class | Reason for Growth |
|---|---|
| `byte[]` | Each cache entry holds a 2 KiB payload |
| `CacheLeakLab$CacheEntry` | Each key maps to one entry |
| `String` | Keys of the form `entry-N` and some metadata |
| `ConcurrentHashMap$Node` | Internal map nodes holding key/value references |
| `ConcurrentHashMap` / table array | Structure holding the cache's buckets and nodes |

Shallow heap is the direct size of an object/class instance; retained heap is the total memory that would be freed if that object were no longer present in the graph according to the dominator relationship. For `CacheEntry`, shallow heap is small, but it retains the `byte[]` payload; retained heap reveals the actual memory cost held by entries/the cache.

Do not merely look at `byte[]` at the top of the histogram and conclude `byte[]` is the root cause. Find which object/container holds references to them.

## 11. Reading the Dominator Tree and Path to GC Roots

In this lab, the expected object retention path is:

```text
GC root / classloader
  -> class CacheLeakLab
    -> static field CACHE
      -> ConcurrentHashMap
        -> table / map node
          -> CacheEntry
            -> byte[] payload
```

The Dominator Tree helps find objects holding large retained heap. Path to GC Roots shows why an object remains reachable. When MAT shows the static field `CACHE` pointing to the map, the map pointing to entries, and entries pointing to payloads, you have evidence that the cache is keeping objects alive.

The conclusion is not "the GC is broken." The GC is behaving correctly because strong references from the static cache still exist. The root cause is a cache lacking eviction/invalidation/TTL and unbounded in key count.

If Path to GC Roots passes through a thread local, listener, queue, or another static registry, the cause of retention is different. Always follow the actual root path in the dump rather than imposing the lab's diagram onto another application.

## 12. Comparing Multiple Heap Dumps

Create a table recording entry counts and retained heap across snapshots:

| Snapshot | Cache entries | `CacheEntry` count | `byte[]` count | Cache retained heap |
|---|---:|---:|---:|---:|
| 10k | ~10,000 | Record from MAT | Record from MAT | Record from MAT |
| 30k | ~30,000 | Record from MAT | Record from MAT | Record from MAT |
| 60k | ~60,000 | Record from MAT | Record from MAT | Record from MAT |
| 90k | ~90,000 | Record from MAT | Record from MAT | Record from MAT |

Do not fill estimated values into a report as experimental results. Use real MAT numbers from your lab machine. Expect `CacheEntry`/payload counts to grow roughly proportionally with key count; retained heap of the map grows with cache contents.

Default heap dumps may run a Full GC before writing, removing temporary objects that are no longer reachable. However, differences between two dumps can still come from JIT, class loading, map resizing, runtime metadata, and capture timing. Compare the object graph/cache dominator rather than just total heap file size.

## 13. Distinguishing Cache Growth from Other Memory Leaks

A cache can grow during warm-up and then stabilize at max weight. In that case:

- Cache size/weight reaches the ceiling and eviction begins.
- Cache retained heap fluctuates around the budget.
- After traffic drops, the cache may still retain data within TTL but does not grow unboundedly.
- Post-GC live set tends to plateau.

An unbounded cache typically exhibits:

- Key cardinality growing over time.
- Entry count and retained heap growing nearly linearly with inserted data.
- Missing or ineffective eviction/expiry/invalidation.
- Post-GC live set failing to drop proportionally when traffic stops because the cache keeps strong references.

If the cache is already bounded yet heap keeps growing, check objects retained outside the cache: in-flight requests, queues, `ThreadLocal`, listeners, incomplete futures, static registries, or tasks holding payloads. Heap dumps allow tracing each root path.

## 14. Fixing the Leak with a Bounded Cache

In real applications, use a cache with explicit policies rather than an unbounded `ConcurrentHashMap`. A common choice is Caffeine with maximum weight and expiration. Add the Caffeine dependency according to the version managed by your project's build.

Example:

Place the cache initialization in a class with access to the lab's nested `CacheEntry` class; the `payloadBytes()` method returns the payload size so the weigher does not need direct access to the private field.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

private static Cache<String, CacheEntry> createBoundedCache() {
    return Caffeine.<String, CacheEntry>newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, CacheEntry value) ->
                    value.payloadBytes() + key.length() * 2 + 128)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();
}
```

In this example:

- `maximumWeight` sets an estimated maximum total weight of 64 MiB.
- `weigher` computes a relative weight from payload, key, and estimated overhead.
- `expireAfterWrite` limits entry retention time since the last write.
- `recordStats` enables hit/miss/eviction statistics for observability.

Weight is not an exact retained-heap measurement. Account for key/object overhead, allocator behavior, and headroom; choose a maximum weight lower than the actual heap budget allocated to the cache. TTL also does not guarantee objects are freed at the exact instant of expiration; eviction/maintenance and references outside the cache still affect reclamation timing.

If TTL is unnecessary, maximum size/weight can be chosen per business requirements. If data changes via events, add explicit invalidation. Do not use TTL as a substitute for a size bound because high write rates can still accumulate a large number of entries within the TTL window.

## 15. Checking Ownership After Eviction

Eviction removes entries from the cache, but objects become eligible for GC only if no strong references remain elsewhere. For example:

- An active request using a value may keep holding a reference after eviction.
- A callback/listener may capture a cache value.
- An incomplete `CompletableFuture` may hold a payload.
- A queue or thread local may hold the same object.

Do not attempt to call `System.gc()` to force memory down in production. GC is a memory management mechanism, not an ownership fix. Verify that the application holds no references outside the cache and observe live heap across multiple GC cycles.

## 16. Rerunning the Workload After the Fix

After replacing the cache, rerun the same workload with the same heap limit:

1. Keep payload sizes and key generation identical for a fair comparison.
2. Increase key count several times beyond the cache maximum weight.
3. Record cache estimated size, hit/miss, eviction count, and load latency.
4. Capture heap dumps at similar milestones.
5. Compare the cache's retained heap in MAT.
6. Stop the workload, wait an appropriate TTL/maintenance period, and observe the live set.
7. Run a soak test long enough to confirm heap does not continue growing linearly.

Expected outcomes:

- Cache weight/size is evicted to stay around the configured limit per the library's semantics and maintenance.
- Eviction count rises once key cardinality exceeds capacity.
- `CacheEntry` and payload counts plateau rather than growing with total keys ever seen.
- Post-GC heap live set stabilizes within a reasonable fluctuation band.
- No other queue/request/thread holds payloads indefinitely.

Do not expect heap used to immediately drop back to the initial baseline. The JVM may keep committed heap for reuse; compare live set/retained heap and process/cgroup metrics rather than looking only at committed heap.

## 17. Adding Metrics to Detect Cache Retention Early

Monitor at minimum:

| Metric | Meaning |
|---|---|
| `cache_estimated_size` | Estimated number of cache entries |
| `cache_estimated_weight` | Total weight per weigher |
| `cache_hit_total` / `cache_miss_total` | Hit and miss counts |
| `cache_eviction_total` | Number of evicted entries |
| `cache_load_duration` | Value load duration |
| `cache_load_failure_total` | Errors when loading values |
| `cache_entry_age` | Entry age when read/evicted if measured by the application |
| `jvm_heap_used` | Heap used |
| `jvm_gc_pause` | GC pause duration |
| `jvm_allocation_rate` | Allocation rate |
| `process_rss` / `container_memory_current` | Process/container memory |

Configure alerts when cache weight grows persistently without evictions, hit ratio drops abnormally, post-GC heap live set grows across multiple cycles, or container memory approaches its limit. Metric labels should only use low-cardinality cache name/region values; do not attach cache keys, user IDs, or object IDs.

## 18. Additional Checks Beyond Heap Dumps

Heap dumps focus on the Java heap. If process memory grows while heap live set remains stable, inspect further:

- `jcmd <pid> VM.native_memory summary scale=MB` if NMT was enabled at startup.
- `BufferPoolMXBean` for direct/mapped buffers.
- `/proc/<pid>/smaps_rollup` and RSS/PSS on Linux.
- Cgroup `memory.current`, `memory.max`, and `memory.events`.
- Thread counts, executor queues, connection pools, and open FDs.

Do not conclude a cache heap leak simply because container RSS grows. Direct memory, native allocators, thread stacks, file mappings, or page cache can increase process/container memory without showing up in a heap dump.

## 19. Extension Exercises

1. Replace the static `ConcurrentHashMap` with a cache having a maximum weight; measure retained heap after 10k, 30k, 60k, and 90k keys.
2. Try a short TTL without a maximum weight; increase key rate to observe peak cache size within the TTL window.
3. Try a maximum size by entry count with variable payload sizes; explain why an entry-count bound is not equivalent to a byte budget.
4. Add a second static `List<CacheEntry>` that retains a subset of entries after eviction; use MAT to locate the additional root path.
5. Create a bounded queue and an unbounded queue; compare retained heap when the consumer is slow.
6. Run the same lab with different `-Xmx` values; distinguish the timing of OOME from the unchanged root cause.
7. Compare histograms before/after GC and explain temporary objects versus cache-retained objects.
8. Write a one-page report covering hypothesis, MAT evidence, root path, retained heap, fix, and soak-test results.

## 20. Common Mistakes

- **Calling any heap increase a leak:** heap can grow during warm-up or bursts. Compare post-GC live sets over time.
- **Looking only at shallow heap:** small objects can retain large payloads. Use retained heap and Dominator Tree.
- **Reading only Leak Suspects:** the report is heuristic. Verify Path to GC Roots.
- **Claiming the GC fails to collect cache-held objects:** objects remain reachable via strong references. Fix the retention policy.
- **Using TTL without a size/weight bound:** high write rates can create large peaks before expiry.
- **Using entry count as a byte budget:** payload sizes vary. Use estimated weight and headroom.
- **Assuming eviction immediately frees objects:** references outside the cache may still retain values.
- **Comparing heap dumps captured differently:** differences in Full GC, `-all`, JDK, and workload make dumps hard to compare.
- **Running heap dumps on production unprepared:** dumps cause pauses/I/O, can fill disks, and may contain sensitive data.
- **Assuming `-Xmx` is the container memory limit:** the process also uses native/off-heap/thread stacks and runtime overhead.
- **Checking only committed heap after a fix:** the JVM may keep committed memory for reuse. Track live set/retained heap.
- **Calling `System.gc()` to fix a leak:** it does not remove strong references and does not replace cache eviction.

## 21. Lab Completion Checklist

- [ ] Run the program in an isolated JVM with a finite `-Xmx`.
- [ ] Verify the right PID/JDK with `jcmd`.
- [ ] Capture at least two heap dumps at different checkpoints.
- [ ] Save histograms and heap summaries with timestamps/checkpoints.
- [ ] Locate `CacheEntry`, `byte[]`, keys, and map nodes in MAT.
- [ ] Inspect Dominator Tree and the cache's retained heap.
- [ ] Confirm Path to GC Roots through the static field `CACHE`.
- [ ] Distinguish unbounded cache retention from temporary allocations.
- [ ] Replace with a cache bounded by max size/weight and appropriate TTL/invalidation.
- [ ] Rerun the same workload and confirm cache weight/retained heap plateau.
- [ ] Check references outside the cache and eviction metrics.
- [ ] Protect/delete heap dumps per policy because files may contain sensitive data.

## 22. Conclusion

The lab reproduces an unbounded static cache holding strong references to tens of thousands of entries and payloads. Heap dumps show which objects consume memory; the Histogram locates growing classes, the Dominator Tree identifies retained heap, and Path to GC Roots explains why objects remain reachable. When the root path runs from the static cache through map nodes, entries, and payloads, the cause is cache retention without appropriate bounds.

Fix the issue with max size/weight, TTL, and invalidation matching business semantics; then rerun the workload and confirm that entry count/weight and retained heap plateau. Eviction only removes references from the cache, so you must still check whether other owners retain values. Concluding a leak must be based on multiple snapshots, root paths, and post-GC live set trends—not on a single heap usage sample or a Leak Suspects report.
