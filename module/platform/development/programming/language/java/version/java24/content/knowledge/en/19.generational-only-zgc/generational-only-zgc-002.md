# Selecting ZGC with `-XX:+UseZGC` and Understanding the Remaining Mode in Java 24

> **Chapter: ZGC Is Now Generational-Only — Java 24.** **JEP 490 — ZGC: Remove the Non-Generational Mode** removes the **non-generational** ZGC mode starting in **JDK 24**. When selecting ZGC with `-XX:+UseZGC` on JDK 24+, the JVM runs **Generational ZGC** without **needing** `-XX:+ZGenerational`. This is an official HotSpot enhancement, **not a preview feature**, does not require `--enable-preview`, and remains true on JDK 25–27. As of 2026-11-29, non-LTS JDK 24 has passed its regular update cycle; production deployments should prefer a JDK release still receiving patches, such as JDK 25 LTS.

## 1. History: From Two Modes to Generational-Only

**ZGC** is a HotSpot garbage collector optimized for **low GC pause latency** by performing most collection work **concurrently** with Java threads.

| Java Release | JEP | ZGC at That Time | Corresponding Selection |
| --- | --- | --- | --- |
| Java 21 | **JEP 439** | Added Generational ZGC as an option alongside non-generational ZGC | Used `-XX:+UseZGC -XX:+ZGenerational` to enable generational |
| Java 23 | **JEP 474** | **Generational became the default within ZGC**; non-generational was deprecated for removal | `-XX:+UseZGC` selected generational; `-XX:-ZGenerational` could still select the old mode |
| **Java 24** | **JEP 490** | **Completely removed non-generational mode** | **Only `-XX:+UseZGC`** |
| Java 25 LTS, 26, 27 | Continues JEP 490 | ZGC has only the generational mechanism | **Only `-XX:+UseZGC`** |

Distinguish between **ZGC's internal default** and **the default garbage collector for the entire JVM**. In Java 24, once ZGC is selected there is no non-generational mode left; that **does not mean HotSpot automatically switches to ZGC** for every application. **G1** remains the common default GC across many server configurations. To use ZGC, specify `-XX:+UseZGC` explicitly.

### What Does "Non-Generational Removed" Mean?

- The non-generational implementation is **no longer provided** as a user-selectable mode.
- The `+ZGenerational` and `-ZGenerational` flags **no longer serve to control mode** as of JDK 24.
- There is no Java API, preview switch, or modern JVM flag to "restore" the removed implementation.
- **ZGC still exists and is supported**; what was removed is the **legacy mode**, not the ZGC collector itself.

Therefore, JEP 490 is a **structural change in HotSpot**, not a Java syntax change or an API that applications import.

## 2. How Does Generational ZGC Work?

### The Weak Generational Hypothesis (Most Objects Die Young)

In many Java services, objects such as request DTOs, parsing results, intermediate strings, and temporary computation structures typically **become unreferenced relatively quickly**. Only a small fraction persist in caches, sessions, configuration, or long-lived data structures.

Generational ZGC manages objects in two logical groups:

- **Young generation**: where new objects are typically allocated and processed in more frequent young collection cycles.
- **Old generation**: holds objects that have survived longer and were moved there through **promotion/tenuring** under the collector's adaptive policy.

```mermaid
flowchart LR
    A["Application allocates object"] --> Y["Young generation"]
    Y -->|No longer referenced| FREE["Reclaim memory"]
    Y -->|Survives eligible cycles| O["Old generation"]
    O -->|No longer referenced when collected| FREE
    Y --> MINOR["Young / minor collection"]
    O --> MAJOR["Major collection"]
```

This is a **logical model**, not a promise that the ZGC heap is split into two contiguous memory arrays or two fixed-ratio partitions.

**Why can it be more efficient?** If most objects die young, the collector can reclaim them by scanning the young generation without **re-tracing every long-lived object in every cycle**. This can reduce GC CPU overhead in many workloads, though results still depend on allocation rate, live set, CPU, and reference graph structure.

### Young and Major Cycles

Generational ZGC can perform **young/minor collections** and **major collections** according to JVM policy. The old generation is **not neglected**: if an application retains and later releases long-lived objects, old memory must also be reclaimed.

- Young collections process younger objects, typically more frequently.
- Major collections cover work involving the old generation and can have a broader scope.
- Generation sizes and promotion thresholds are **automatically tuned** by ZGC.
- Cycle counts, duration per cycle, and trigger timings are **not fixed**.
- Event names in GC logs/JMX may vary across JDK releases and vendors.

**Do not copy directly** the Eden/Survivor/Old formulas from Serial/Parallel/G1 onto ZGC; different collectors use different heap management mechanisms.

### Generational Is Different from "All GC Pauses Disappear"

ZGC still has short **stop-the-world** phases for specific tasks. "Low latency" describes a design that reduces GC-induced pauses; it **does not promise every request has a p99 under 1 ms**. Applications can still be slow due to allocation stalls, CPU throttling, network, database, synchronization locks, or JIT compilation.

## 3. Enabling ZGC Properly on Java 24 and Later

To verify the exact running JDK:

```sh
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

If the HotSpot build supports ZGC and the flags are valid, the GC initialization log confirms the collector. Printing only `java --version` **is not enough** to conclude which collector an application is using.

Running the application:

```sh
java -XX:+UseZGC -Xms256m -Xmx1g -jar service.jar
```

Meaning:

| Option | Role |
| --- | --- |
| `-XX:+UseZGC` | Instructs HotSpot to select **ZGC**, which from Java 24 is generational-only |
| `-Xms256m` | Initial/minimum Java heap |
| `-Xmx1g` | Upper limit of the Java heap |
| `-jar service.jar` | Runs a JAR with a valid entrypoint |

**No need** for `-XX:+ZGenerational`, `-XX:+UseGenerationalZGC`, or `--enable-preview` for JEP 490.

Comparison with G1:

```sh
java -XX:+UseG1GC -Xms256m -Xmx1g -jar service.jar
java -XX:+UseZGC -Xms256m -Xmx1g -jar service.jar
```

Collector choice should be based on **SLOs, throughput, CPU, and RAM capacity**, not on which algorithm name sounds newer.

## 4. Cleaning Up Obsolete `ZGenerational` Flags

This is a mandatory step when upgrading configurations from Java 21/23:

| Old Configuration Line | Historical Meaning | Java 24+ Configuration |
| --- | --- | --- |
| `-XX:+UseZGC -XX:+ZGenerational` | Selected generational mode when ZGC had two modes | **`-XX:+UseZGC`** |
| `-XX:+UseZGC -XX:-ZGenerational` | Selected non-generational while it existed | **`-XX:+UseZGC`** — old mode cannot be selected |
| `-XX:+UseZGC` | Selected ZGC; mode depended on older version | **Keep as is** |
| `--enable-preview` | Only for other preview features | **Unrelated** to ZGC |

### Does the JVM Warn or Reject?

Once the mode is removed, **do not rely on a single fixed JVM reaction** to the old flag:

- Some **HotSpot Java 24/25** builds still recognize the obsolete flag name and print a warning similar to `Ignoring option ZGenerational; support was removed in 24.0`, while **still running generational ZGC**.
- Newer JDKs can treat it as an **Unrecognized VM option**, preventing the JVM from starting.
- An "ignored" warning **does not prove** `-XX:-ZGenerational` can revert to non-generational mode.

Therefore, **remove both `+ZGenerational` and `-ZGenerational` variants** from startup scripts, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, container entrypoints, Helm/Kubernetes manifests, test commands, and operational docs.

**Do not mask invalid flags** by adding `-XX:+IgnoreUnrecognizedVMOptions` in production. That can also hide typos in other critical options.

## 5. ZGC Options That Remain Valid After Java 24

**Not every flag starting with the letter Z was removed**. Per Oracle Java 24 and Java 27 documentation, the following options remain meaningful.

| Option | Effect | Notes |
| --- | --- | --- |
| `-XX:+UseZGC` | Selects ZGC | When enabled on JDK 24+, it is generational-only |
| `-Xmx<size>` | Hard maximum of the Java heap | Usually the most important tuning knob |
| `-Xms<size>` | Minimum/initial Java heap size | Affects the ability to return memory to the OS |
| `-XX:SoftMaxHeapSize=<size>` | **Soft target** for the heap | Can exceed up to `-Xmx` to avoid allocation stalls |
| `-XX:+ZUncommit` | Allows returning committed but unused heap to the OS (typically enabled by default) | Can save RSS when workload drops |
| `-XX:-ZUncommit` | **Disables** uncommit | Consider for ultra-latency-sensitive applications |
| `-XX:ZUncommitDelay=<seconds>` | Idle time before memory becomes eligible for uncommit | Oracle docs list 300 seconds as default |
| `-XX:+AlwaysPreTouch` | Pre-touches memory pages, reducing some runtime page faults | Can increase startup time |
| `-XX:+UseLargePages` | Uses large pages on supporting OS configurations | Enable only after measuring and verifying OS permissions |

**Common mistake:** `-XX:-ZUncommit` **remains valid** on JDK 24–27; **`-XX:-ZGenerational` is the obsolete mode flag**. Do not delete `ZUncommit` based on outdated migration snippets that were not checked against current JDK documentation.

### Soft Max vs. Hard Max

```sh
java -XX:+UseZGC \
     -Xms256m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m \
     -jar service.jar
```

ZGC **tries** to keep the heap within the 1536 MiB soft target, but **is allowed to grow** up to 2 GiB to handle load and avoid waiting for GC to reclaim memory. Hence:

- `SoftMaxHeapSize` **is not** a hard cap.
- `-Xmx` is the Java heap limit, **not the total process memory limit**.
- The container memory limit must still leave room for metaspace, direct buffers, thread stacks, code cache, GC/JIT native metadata, and the OS.

## 6. Concurrent ZGC Requires Heap Headroom to Work

While ZGC is collecting, Java threads can still **allocate new objects**. Therefore, the live set plus free memory must be large enough for **both the program and the GC** to make progress.

If headroom is too small, the following can happen:

- **Allocation stalls:** the application must wait for the collector to free heap space.
- Higher p95/p99 request latency even when GC STW pauses are short.
- GC threads consuming heavy CPU as allocation rate increases.
- `OutOfMemoryError`, or the process getting **OOMKilled** by the container if it exceeds the memory cgroup.

With ZGC, **`-Xmx` is the primary tuning knob**. The collector adapts young/old sizes, tenuring thresholds, and GC thread counts; avoid forcing internal heuristics without measurement data.

### Two Illustrative Configurations

**Variable load, wanting to save memory when idle:**

```sh
java -XX:+UseZGC -Xms256m -Xmx2g -jar service.jar
```

With uncommit enabled, ZGC can return unused committed heap, **never dropping below `-Xms`**.

**Accepting fixed memory to reduce commit/uncommit overhead:**

```sh
java -XX:+UseZGC \
     -Xms2g -Xmx2g -XX:+AlwaysPreTouch \
     -jar service.jar
```

If `-Xms = -Xmx`, uncommit has no room to shrink the committed heap below the minimum. `AlwaysPreTouch` can reduce page-fault spikes but makes startup heavier; **it is optional and not suitable for every application**.

**Do not use the heap numbers above as production templates**. Measure live set, allocation rate, container RAM/CPU quotas, and total process memory before choosing.

## 7. Self-Contained Java Example to Observe ZGC

The following program allocates **short-lived** objects while retaining a few objects across iterations. Its purpose is to provide a **consistent workload** to compare ZGC and G1, not to prove that a specific object has been promoted to the old generation.

Create the file **`GenerationalZgcDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class GenerationalZgcDemo {
    private static volatile long publishedChecksum;

    private static long generateLoad(int iterations) {
        byte[][] retained = new byte[256][];
        long checksum = 0;

        for (int i = 0; i < iterations; i++) {
            // Most arrays have a short lifetime.
            byte[] shortLived = new byte[4096 + (i & 511)];
            shortLived[0] = (byte) (i & 127);
            shortLived[shortLived.length - 1] = (byte) ((i >>> 2) & 127);

            checksum += shortLived[0] + shortLived[shortLived.length - 1];

            // Some arrays are retained across many iterations.
            if ((i & 63) == 0) {
                int slot = (i >>> 6) & 255;
                retained[slot] = new byte[32 * 1024];
                retained[slot][0] = (byte) (i >>> 6);
            }
        }

        for (byte[] array : retained) {
            if (array != null) {
                checksum += array.length + array[0];
            }
        }

        publishedChecksum = checksum;
        return checksum;
    }

    public static void main(String[] args) {
        int iterations = args.length == 0
                ? 150_000
                : Integer.parseInt(args[0]);

        if (iterations <= 0) {
            throw new IllegalArgumentException("iterations must be > 0");
        }

        long start = System.nanoTime();
        long result = generateLoad(iterations);
        double milliseconds = (System.nanoTime() - start) / 1_000_000.0;

        System.out.println("iterations=" + iterations);
        System.out.println("checksum=" + result);
        System.out.println("published=" + publishedChecksum);
        System.out.printf("elapsedMs=%.3f%n", milliseconds);

        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean: " + bean.getName()
                    + ", count=" + bean.getCollectionCount());
        }
    }
}
```

**Compile with JDK 24** (uses only standard Java APIs):

```sh
javac --release 24 GenerationalZgcDemo.java
```

**Run and save GC logs with ZGC:**

```sh
java -XX:+UseZGC \
     -Xms128m -Xmx256m \
     -Xlog:gc*,safepoint:file=zgc-run.log:time,uptime,level,tags \
     GenerationalZgcDemo 150000
```

**Run comparison with G1:**

```sh
java -XX:+UseG1GC \
     -Xms128m -Xmx256m \
     -Xlog:gc*,safepoint:file=g1-run.log:time,uptime,level,tags \
     GenerationalZgcDemo 150000
```

On JDK 25, you can recompile with `javac --release 25` and run without preview flags. The iteration counts and heap sizes are for **controlled experimentation only**; avoid using them as a production baseline without checking real load and machine RAM.

### What to Look For in the Output

- The program prints `iterations`, `checksum`, and runtime **on the current machine**.
- The **GarbageCollectorMXBean** list shows GC counters exposed by the runtime. A Generational ZGC build may expose information via **minor/major cycle** beans, though exact names, counts, and presence are implementation-dependent.
- `zgc-run.log` and `g1-run.log` provide GC initialization, collection events, heap statistics, and safepoint events.
- Running under too small a load may trigger few GC cycles; **do not treat a fixed GC count as expected output**.

**Limitations:** allocating byte arrays in source code does not guarantee every allocation survives JIT optimizations, nor does it guarantee every object in `retained` is promoted to the old generation. Use JFR/GC logs to observe what actually happens. A single run with `System.nanoTime` is an exploratory result, **not a JMH benchmark**.

## 8. GC Logs: Distinguishing Collector, GC Pauses, and Allocation Stalls

For real services, add unified logging:

```sh
java -XX:+UseZGC -Xms256m -Xmx1g \
     -Xlog:gc*:file=zgc.log:time,uptime,level,tags \
     -jar service.jar
```

Key items to inspect:

| Log/Metric | Question to Answer |
| --- | --- |
| GC initialization | Did the JVM **actually select ZGC**, or is it running G1/another collector? |
| Young/minor collections | Does the frequency of young collection match the allocation rate? |
| Major collections | Is there pressure from long-lived objects, the old generation, and the live set? |
| Pauses | How short are the stop-the-world phases? |
| Concurrent phases | Are concurrent CPU usage and processing times large? |
| Allocation stalls | Did the application have to wait for GC due to lack of heap space? |
| Heap used/committed/reserved | Distinguish **live data**, committed memory, and reserved address space |
| Uncommit | Was memory returned to the OS, and are there subsequent re-commit bursts? |

**Do not rely on a single regex** across all JDKs and vendors. GC logs may use names like *Minor Collection* and *Major Collection*, but exact phrasing, tags, and formatting are not an immutable public Java API.

### Important: "Very Short GC Pauses" Can Still Have High p99

Suppose the GC pause chart looks great, yet endpoint p99 rises as traffic spikes. Several independent hypotheses must be checked:

1. **Allocation stalls** because the Java heap lacks headroom.
2. Concurrent GC threads competing for CPU with application threads.
3. Container CPU throttling or memory limits.
4. Page faults, swap, or native memory reads/writes.
5. Database/HTTP timeouts, lock contention, or thread pool queues.
6. Class loading, JIT warm-up, or non-GC application processing.

Do not blame every latency fluctuation on stop-the-world GC. **Collect application-level metrics too**: p50, p95, p99, p99.9 latency, throughput, error rate, memory RSS, and CPU.

## 9. Java Flight Recorder and Operational Tools

**Java Flight Recorder (JFR)** lets you observe GC alongside CPU and allocation activity.

```sh
java -XX:+UseZGC -Xms128m -Xmx256m \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
     GenerationalZgcDemo 150000
```

Reading the JFR file:

```sh
jfr summary zgc.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.GCPhasePause zgc.jfr
```

Which events actually appear depends on recording settings, thresholds, JDK version, and workload. **Do not conclude "no GC occurred"** simply because a recording lacks an event when the configuration disabled it or the program exited too quickly.

When an application is running, you can inspect it using JDK tools:

```sh
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

Replace `<PID>` with the Java process's PID. Inside containers, appropriate attach permissions are required, and the image may not bundle `jcmd`. For centralized analysis, combine JFR and service telemetry instead of relying on diagnostic commands that only work on a developer machine.

```mermaid
flowchart TD
    A["Startup: -XX:+UseZGC"] --> B["Check GC init log"]
    B --> C["Young/Major cycles and allocation stalls"]
    C --> D["JFR: GC, CPU, allocation"]
    D --> E["App metrics: p99, throughput, errors"]
    E --> F{"Meets SLO, CPU, and RAM budget?"}
    F -->|Yes| G["Save baseline and monitor"]
    F -->|No| H["Review headroom, load, JDK settings"]
    H --> C
```

## 10. ZGC or G1: Choose by SLO, Not Hype

ZGC and G1 **are both serious, generational garbage collectors**, but they employ different strategies.

| Criterion | Generational ZGC | G1 |
| --- | --- | --- |
| Design goal | **Very low GC pause latency**, extensive concurrent work | Balancing throughput, footprint, and pause targets |
| Selection | `-XX:+UseZGC` | `-XX:+UseG1GC` |
| Generation traits | ZGC self-tunes young/old | G1 manages generations via regions and its own policies |
| Concurrent work | Most GC work runs alongside mutators | Has concurrent phases and evacuation pauses |
| CPU/throughput trade-off | May spend more CPU to maintain low pauses | May perform better on throughput-oriented workloads |
| Sensitivity to memory headroom | **Critical** so GC runs concurrently with allocation | Still needs headroom, but under a different algorithm |
| Should you benchmark? | **Yes** | **Yes** |

**There is no single best collector for every workload.** If an application is mostly network-bound and p99 spikes come from the database, switching collectors will not fix the root cause. If many requests have strict SLOs and GC pauses contribute significantly to tail latency, ZGC can be worth testing.

### Metrics to Use in A/B Tests

- **Latency:** p50/p95/p99/p99.9, compared under identical load distributions.
- **Throughput:** requests/sec or operations/sec, including error and timeout counts.
- **CPU:** application CPU, concurrent GC CPU, and container throttling.
- **Heap:** live set, maximum committed, allocation rate, promotion pressure.
- **Total RSS:** heap + metaspace + native/direct buffers + JVM runtime.
- **GC:** minor/major cycles, pause distribution, allocation stalls.
- **Stability:** run multiple JVM forks and traffic bursts, not just a single test.
- **Reproducibility:** pin JDK vendor/patch, CPU/OS, RAM, JVM flags, and application artifact.

If using JMH to test allocation kernels, microbenchmark results **do not replace** real service load tests. JDK 24 includes many changes beyond JEP 490; comparing two JDK versions alone **does not prove** every difference comes solely from ZGC changes.

## 11. Migration Roadmap from Java 21/23 to Java 24+ Configurations

**Step 1 — Inventory where JVM flags are stored.** Search startup scripts, systemd services, Dockerfiles, Helm/Kubernetes manifests, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Maven/Gradle test JVM arguments, CI pipelines, and deployment templates.

**Step 2 — Remove historical ZGenerational flags.**

```sh
# Historical forms (DO NOT bring into JDK 24+):
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
java -XX:+UseZGC -XX:-ZGenerational -jar app.jar

# Current form on Java 24+:
java -XX:+UseZGC -jar app.jar
```

**Step 3 — Do not accidentally delete other options.** `Xms`, `Xmx`, `SoftMaxHeapSize`, `ZUncommit`, and `ZUncommitDelay` can still be valid choices. Review each option on the target JDK rather than stripping every flag prefixed with Z.

**Step 4 — Verify execution.**

```sh
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

**Step 5 — Re-run smoke/load tests.** Collect GC logs, JFR, p99, throughput, CPU, memory/RSS, allocation stalls, and burst-load behavior. Add a step confirming the container memory limit **exceeds total process memory needs**, rather than looking solely at the Java heap.

**Step 6 — Choose a maintained release.** Java 24 is non-LTS and no longer on the standard update stream. For new production applications, prefer a **JDK still receiving patches** (e.g., Java 25 LTS) along with a policy to rebuild runtime images if using `jlink`.

## 12. Correctness and Operational Test Matrix

| Case | Setup | What to Verify |
| --- | --- | --- |
| Enable ZGC | `-XX:+UseZGC` on JDK 24+ | JVM selects ZGC and starts |
| ZGC not enabled | No collector flag passed | Do not assume by default that the JVM is running ZGC |
| Old mode flags | `+ZGenerational`/`-ZGenerational`, test in test env only | Do not depend on warning/error; **remove from configuration** |
| Without preview | Run ZGC without `--enable-preview` | Continues operating normally |
| Short-lived allocation load | Many small objects dying quickly | Observe young/minor activity via GC logs |
| Long-lived objects | Retain data across many cycles | Old/major cycles and heap footprint |
| Insufficient heap headroom | Controlled RAM limit | Detect stalls/OOME; do not test on production |
| Rapid load spikes | Burst allocations with explicit CPU quota | Monitor p99, GC CPU, and recovery time |
| Soft max | `SoftMaxHeapSize < Xmx` | Can exceed soft max, never exceeds hard heap max |
| Uncommit | `Xms < Xmx`, load drops | Monitor committed memory/RSS and latency |
| Fixed heap | `Xms = Xmx` | Do not expect heap to uncommit below `Xms` |
| Compare G1/ZGC | Same JDK, artifact, inputs, CPU, and RAM | Measure p99, throughput, CPU, memory, and stalls |
| New JDK vendor/patch | Run on patched target JVM | GC flags, logs, and behavior match expectations |
| Container | Production-like cgroup quotas | No unexpected OOMKills or throttling |

## 13. Misconceptions to Avoid

| Misconception | Reality as of Java 24 |
| --- | --- |
| "`-XX:+UseZGC` still enables non-generational mode." | **False**: Java 24 has only generational ZGC |
| "`-XX:+ZGenerational` is required to enable young and old." | **False**: the flag is obsolete/removed |
| "`-XX:-ZGenerational` restores the old collector." | **False**: the implementation has been removed |
| "Because the JVM only warns, the old flag still takes effect." | **False**: the warning can explicitly state the flag is ignored |
| "Generational ZGC is the default collector on every JVM." | **False**: the default JVM may select G1 |
| "ZGC only collects young." | **False**: the old generation is still collected |
| "ZGC has zero GC pauses." | **False**: pauses are very short, not zero |
| "Short GC pauses guarantee low API p99." | **False**: stalls, CPU, network, DB, and locks still matter |
| "`SoftMaxHeapSize` is the container's hard memory limit." | **False**: it is a soft heap target, while native memory sits off-heap |
| "`-XX:-ZUncommit` was removed alongside `ZGenerational`." | **False**: it remains documented for Oracle JDK 24–27 |
| "You can pin the young generation with tuning identical to G1." | **Avoid**: ZGC self-tunes generations |
| "JEP 490 requires `--enable-preview`." | **False**: it is an official HotSpot enhancement |
| "Benchmarks in the JEP guarantee an app is faster by a fixed percentage." | **False**: you must measure your actual workload |

## 14. Deployment Checklist

- [ ] Identify **JDK vendor/patch, OS/CPU, container memory, and CPU quotas**.
- [ ] Select ZGC with **`-XX:+UseZGC`**.
- [ ] Remove both **`+ZGenerational` and `-ZGenerational`** from all scripts, CI, and deployments.
- [ ] Do not add preview flags just to use ZGC.
- [ ] Verify the collector from **GC initialization logs**.
- [ ] Set `-Xmx` with enough headroom for concurrent GC and the live set.
- [ ] Treat `SoftMaxHeapSize` as a soft target, **not** a replacement for hard max.
- [ ] Do not accidentally remove `ZUncommit` and `ZUncommitDelay` flags.
- [ ] Compare footprint with commit/uncommit behavior and startup cost.
- [ ] Collect **GC logs, JFR, allocation stalls**, and young/major activity.
- [ ] Monitor **application p95/p99**, throughput, error rate, GC CPU, and RSS.
- [ ] Test burst allocations, large live sets, and memory pressure.
- [ ] Compare against G1 or the previous collector in the actual target environment.
- [ ] Use a JDK release still receiving **security patches**; rebuild runtime images after updates if using `jlink`.

## 15. Self-Check Questions

**1. Does Java 24 still have two ZGC modes?**

No. JEP 490 removed non-generational ZGC; only Generational ZGC remains.

**2. Which command selects ZGC?**

Use **`java -XX:+UseZGC ...`**. No separate mode-selection flag is needed.

**3. If no GC flag is passed to the JVM, does it automatically choose ZGC?**

Do not assume so. On many platforms, G1 is the default; always check startup logs.

**4. What if Java 25 warns and still runs when `-XX:-ZGenerational` is present?**

That flag **no longer has any effect in selecting non-generational mode**. Remove it to avoid confusion and failures on later JDKs.

**5. Why does ZGC need heap headroom?**

Because the application keeps allocating while GC operates concurrently; if memory is exhausted, **allocation stalls** can occur.

**6. How does `SoftMaxHeapSize` differ from `Xmx`?**

One is a soft level that ZGC tries to adhere to; the other is the hard limit of the Java heap.

**7. Is `-XX:-ZUncommit` still valid?**

Yes. Oracle continues to document the option to disable returning unused memory to the OS on JDK 24–27.

**8. Are short GC pauses enough to prove a service meets its SLO?**

No. You must measure **application latency, allocation stalls, CPU, and resource budgets**.

## 16. Conclusion

**Java 24 did not add a new ZGC mode—it removed the non-generational mode**, completing the transition to generational that started in JDK 21 and became the default in JDK 23. Current selection is simple: **`-XX:+UseZGC`**.

When migrating to Java 24+, **remove the `ZGenerational` flag**, review still-valid tuning options, provision appropriate heap headroom, and measure GC/application latency under real load. For long-term operation, use a **supported JDK**, rather than staying on non-LTS Java 24 solely for a change already integrated into newer releases.

## Official References

- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode in Java 24.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439) — introduces generational ZGC in Java 21.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — ZGC's default mode in Java 23.
- [Oracle Java 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — generational-only, heap, soft max, uncommit, and large pages.
- [Oracle Java 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — confirms configuration practices remain applicable on newer JDKs.
- [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — documents JEP 490 in the release.
- [Oracle Java 23 — Available Collectors](https://docs.oracle.com/en/java/javase/23/gctuning/available-collectors.html) — **historical reference only** for the ZGC mode flag, not a Java 24+ guide.
- [Oracle Java 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseZGC` and current JVM options.
- [Inside Java — Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/) — design rationale and context-bounded research metrics.
- [Oracle Java 24 — jfr Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — how to inspect Java Flight Recorder recordings.
- [Oracle Java 24 — jcmd Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — reading flags and heap state at runtime.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — support and security policies for each JDK line.
