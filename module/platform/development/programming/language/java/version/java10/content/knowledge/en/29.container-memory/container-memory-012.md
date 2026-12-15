# Java 10 – Container Memory: Testing Memory Limits Under Realistic Load and Thread Counts

> **Context:** Java 10 → **Container Memory** → **Testing memory limits under realistic load and thread counts**. Java 10 marked the HotSpot improvement for Docker/Linux container CPU/RAM detection (JDK-8146115). This lesson uses knowledge **still applicable on JDK 17+ and modern JDKs**: inspecting cgroup memory, concurrent load, real platform thread counts, heap/off-heap/native memory, Native Memory Tracking (NMT), Kubernetes `OOMKilled`, and peak monitoring. Java examples are compiled with `javac --release 17` and verified on OpenJDK 21. Java 10 is a historical milestone, **not a recommended JDK for new production**.

## 1. Objectives and Principles

You will learn how to:

1. Distinguish **container memory limit**, Java heap `-Xmx`, and total memory actually accounted by the kernel.
2. Measure **memory peak** under varying load levels and **live worker thread counts**.
3. Separate **Kubernetes memory request** from **memory limit**.
4. Read Linux cgroup v2: `memory.max`, `memory.current`, `memory.peak`, `memory.high`, `memory.events`, `memory.stat`, `memory.swap.max`.
5. Read cgroup v1: `memory.limit_in_bytes`, `memory.usage_in_bytes`, `memory.max_usage_in_bytes`, `memory.failcnt`.
6. Use `-XshowSettings:system` and `-Xlog:os+container=trace` to verify how HotSpot detected resource limits on supported Linux.
7. Distinguish **heap used/committed/reserved**, **NMT native committed/reserved**, **RSS/PSS**, and **cgroup `memory.current`**.
8. Understand the impact of **platform thread stacks**, `-Xss`, direct buffers, JNI, metaspace, GC/JIT memory, and page cache.
9. Enable `-XX:NativeMemoryTracking=summary` and capture `jcmd PID VM.native_memory summary` or `summary.diff`.
10. Distinguish Java `OutOfMemoryError` from kernel `OOMKilled` and why exit 137 is insufficient to conclude.
11. Explain why configured thread pool size differs from **live platform threads**, and why Java 21+ virtual threads do not have a 1:1 dedicated OS stack.
12. Build a two-load-level experiment in Java 17+, review verified stdout, and examine NMT observations.
13. Design a safe load test matrix measuring peak, concurrency, GC, latency, and OOM events before/after.

**Conclusion:** `-Xmx128m` **does not** cap a Java process at 128 MiB of total RAM. Conversely, an NMT report may list **gigabytes "reserved"** while only a small fraction is **committed/resident**. Measure at **both the JVM and Linux cgroup**, at the **exact moment workload and threads are alive**.

## 2. Why Is Java 10 Relevant?

HotSpot previously could infer resource ergonomics from **host** RAM/CPU, even when the Java process ran inside Docker under a smaller limit. Java 10 introduced **JDK-8146115 – Improve docker container detection and resource configuration usage**, so the JVM detects container limits from Linux cgroups when supported.

In HotSpot/Linux, `UseContainerSupport` is enabled by default in appropriate builds. Subsequent JDKs further improved support, especially **cgroups v2** and CPU/heap calculations. You cannot assume JDK 10's behavior is identical to JDK 17, 21, or 25.

**Still-applicable knowledge:** the JVM needs resource limits; heap does not account for all process memory; the kernel can OOM-kill before the JVM hits `-Xmx`; real thread counts and load peaks must be considered.

**Do not apply outdated tricks:** do not recommend `-XX:+UseCGroupMemoryLimitForHeap` for modern deployments; do not disable `UseContainerSupport` just to let the JVM see more host RAM. Use a currently supported JDK and verify the actual version/update.

Sources: [Oracle JDK 10 Release Notes](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html), [Oracle JDK 25 Java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).

## 3. What Types of Memory Does a Java Process Use?

~~~text
Container/cgroup memory accounting
├── Java heap: objects, arrays, active requests, caches
├── JVM native/off-heap
│   ├── Metaspace and class metadata
│   ├── Code cache, JIT compiler, GC structures
│   ├── Platform thread stacks and runtime thread data
│   ├── Direct ByteBuffer / buffers / JNI native allocations
│   └── Native libraries, TLS, memory mappings
├── File-backed pages/page cache/tmpfs charged per kernel rules
├── Kernel accounting and related charges
└── Other processes in the same cgroup (if any)
~~~

This map only clarifies the groups: **never** take reported numbers from tools with different scopes and add them raw, because cgroup accounting, RSS, virtual memory, and NMT count and define things differently.

| Metric | What does it measure? | Must not infer |
| --- | --- | --- |
| `-Xmx` | Configured Java heap ceiling in JVM | Limit of the whole container |
| `Runtime.maxMemory()` | Heap max value from Java API | Total native/RSS |
| Heap used | Heap object space currently in use | Heap reserved, container current |
| Heap committed | Heap region VM has committed to back | All bytes are resident |
| NMT reserved | Virtual address space reserved by JVM | Physical RAM actually used |
| NMT committed | JVM-tracked native memory committed | Total process RSS/cgroup |
| RSS | Resident pages in the process | Unique physical RAM when shared pages exist |
| PSS | Resident shared pages apportioned to the process | Cgroup total when page cache/kernel exist |
| `memory.current` | Memory currently charged to cgroup/descendants | Java heap used |
| `memory.peak` | Peak cgroup memory tracked by kernel | Current value |
| `memory.events` | Cgroup pressure/limits/OOM counters | Java exception count |

### 3.1. Why Is Setting `-Xmx` Equal to the Limit Usually Dangerous?

If the container limit is 512 MiB and the JVM is given `-Xmx512m`, **no clear reserve remains** for metaspace, code cache, GC, thread stacks, direct memory, and other memory charges. The container can be kernel-killed before the Java heap hits max.

A trial value like `-Xmx256m` may leave headroom, yet **does not prove sufficiency by itself**: measure memory peak with the real framework/workload. A web server with 1,000 platform threads, heavy direct buffers, or JNI native allocations differs drastically from a tiny JVM running only `main`.

## 4. Kubernetes Request and Limit Differ

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-lab
spec:
  containers:
    - name: app
      image: eclipse-temurin:21-jdk
      resources:
        requests:
          memory: 256Mi
          cpu: 500m
        limits:
          memory: 512Mi
          cpu: "2"
      command: ["java", "-Xms64m", "-Xmx128m", "-version"]
~~~

This is an **illustrative structural manifest**, not a recommended production model or a real load-test command. When deploying, pin the image/digest and configure per policy.

- **Memory request 256Mi:** resource used for scheduler/resource policy; not a hard memory cap.
- **Memory limit 512Mi:** memory limit enforced by the container runtime and kernel, typically leading to **OOM kill** if memory cannot be reclaimed under pressure.
- **CPU limit:** affects GC/application execution speed and how long in-flight requests retain memory, yet does not replace the memory limit.
- **512Mi** is 512 × 1,048,576 bytes; distinguish `Mi` (base 2) from `M` (base 10).

Kubernetes states that memory limits are enforced via **reactive memory pressure**, rather than always throwing a Java exception the moment one byte crosses the threshold. A cgroup can briefly exceed the hard limit under kernel-permitted conditions; when reclaim fails, the OOM killer is invoked.

### 4.1. Reading Resources from the Right Place

~~~bash
kubectl get pod memory-lab -n java-lab -o yaml
kubectl describe pod memory-lab -n java-lab
~~~

Run only when that Pod/namespace exists and permissions allow. Kubernetes admission/`LimitRange` can inject default requests/limits, so inspect the **actual Pod spec after admission**. In multi-container Pods, do not mistake a sidecar or host limit for the Java container's limit.

## 5. Cgroup v2: Measuring Hard Limit, Current, and Peak

With unified cgroup v2, inside a Linux container with an appropriate mount you can read:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
~~~

The `/sys/fs/cgroup` path is a common example, **not guaranteed** across every mount namespace/nested cgroup. If missing or suspected wrong, locate the cgroup path of the **exact Java PID** via `/proc/self/cgroup`, `/proc/PID/cgroup`, and `mountinfo` where permitted.

### 5.1. `memory.max` Is the Hard Cap

Example output:

~~~text
536870912
~~~

Equivalent to **512 MiB**. If it reads:

~~~text
max
~~~

it means the cgroup **has no hard memory limit at that level**, not that the system has infinite RAM: ancestor constraints, host memory, and node competition can still restrict it.

### 5.2. `memory.current` Is the Cgroup Memory Charge

It can include memory of processes in the cgroup/descendants, anonymous pages, file cache/`tmpfs`, and certain kernel charges. It does not equal Java `Runtime.totalMemory()`, is not synonymous with `-Xmx`, and **is not solely JVM heap used**.

If `memory.current` rises while heap used stays flat, investigate **direct/native memory, mmap/file cache, sidecars, `tmpfs`** before concluding a heap leak.

### 5.3. `memory.peak` Shows Load Peaks

`memory.peak` (when supported by the kernel) tracks peak usage per kernel semantics, helping catch bursts that a 30–60 second scraper might miss. If the file is absent, use monitoring peak metrics or the cgroup v1 equivalent. Do not treat a missing file as `peak=0`.

### 5.4. `memory.high` Is Not `memory.max`

`memory.high` is the threshold triggering reclaim/throttling when exceeded; `memory.max` is the ultimate protective hard memory limit. High pressure can raise **latency** before the kernel ever OOM-kills. Never merge the two files into a single "memory limit".

### 5.5. `memory.events` and OOM

~~~text
low 0
high 3
max 2
oom 1
oom_kill 1
oom_group_kill 0
~~~

This is **illustrative format output**, not real numbers from a learner's Pod.

- `high`: number of times the cgroup experienced high-boundary reclaim/throttling per kernel.
- `max`: events where memory usage neared/crossed the max boundary and required reclaim attempts.
- `oom`: OOM conditions per kernel definition, not a Java exception counter.
- `oom_kill`: number of cgroup processes killed by the OOM killer per kernel accounting.
- `oom_group_kill`: group kills when supported by kernel/policy.

`memory.events` is **hierarchical**, while `memory.events.local` reflects the current cgroup when exposed by the interface. Event counters are **cumulative**, so sample before and after a load run and take deltas rather than attributing an old number to a new incident.

### 5.6. `memory.stat` Helps Explain Components

~~~bash
grep -E '^(anon|file|kernel|shmem|slab|sock) ' \
  /sys/fs/cgroup/memory.stat
~~~

- `anon`: anonymous mappings, potentially including Java heap and native anonymous memory.
- `file`: filesystem page cache, `tmpfs`/shared memory per accounting.
- `kernel` and subfields like `slab`/`sock`: kernel-charged memory.
- Fields can represent **overlapping totals/subcategories**; do not sum unconditionally.

### 5.7. Swap Is a Separate Rule

~~~bash
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
~~~

`memory.swap.max` restricts swap usage, not an automatic mechanism adding extra RAM to `memory.max`. Swap/page faults can degrade latency; do not use swap to hide a memory leak.

Source: [Linux Kernel – cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

## 6. Cgroup v1 Has Different Filenames and Accounting

With cgroup v1, you may encounter:

~~~text
memory.limit_in_bytes
memory.usage_in_bytes
memory.max_usage_in_bytes
memory.failcnt
memory.stat
memory.oom_control
~~~

Example paths on an older Linux mount style:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.max_usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

Not every host mounts controllers at this path. `memory.limit_in_bytes` sometimes uses a **very large sentinel value** when unlimited; do not mistake it for real RAM. `memory.usage_in_bytes` may be updated approximately by the kernel via batching; `memory.failcnt` is not the OOM-kill count. V1 `memory.stat` has different fields/semantics from V2; do not reuse a single parser and draw wrong conclusions.

Cgroups v2 support in HotSpot was added after Java 10 with backports depending on JDK updates. Verify the exact **JDK version/vendor/update + cgroup provider** rather than assuming Java 10 and Java 21 always share the same capability.

## 7. How Does the JVM See the Memory Limit?

On supported HotSpot/Linux:

~~~bash
java -version
java -XshowSettings:system -version
java -XshowSettings:vm -version
java -Xlog:os+container=trace -version
java -XX:+PrintFlagsFinal -version
~~~

- `-XshowSettings:system`: OS/cgroup metrics when supported by the JVM.
- `-XshowSettings:vm`: VM info and heap estimates.
- `-Xlog:os+container=trace`: detailed Linux container detection logs; this tag may not exist on Windows.
- `-XX:+PrintFlagsFinal`: effective flags such as `MaxHeapSize`, `MaxRAMPercentage`, and `UseContainerSupport` if exposed by the runtime.
- `-Xmx`: explicit heap max; `-XX:MaxRAMPercentage`: heap sizing as a percentage of the RAM the JVM uses as its ergonomics basis.

### 7.1. `UseContainerSupport=true` Does Not Prove the Limit Was Read Correctly

The flag merely permits detection. If the JVM runs on the host, the Linux cgroup has no limit, Windows lacks matching container metrics, or the JDK does not support the active cgroups v2 version, output may differ.

Disabling `-XX:-UseContainerSupport` in production just to enlarge the heap is not recommended: the JVM may adopt host limits unsuitable for the Pod.

### 7.2. `MaxRAMPercentage` Does Not Limit RSS

~~~bash
java -XX:MaxRAMPercentage=50.0 -jar app.jar
~~~

May lead the JVM to pick a Java heap max as a percentage of the RAM/limit it detects. Yet it **does not** cap code cache, native allocations, thread stacks, mmap, JNI, or page cache. When `-Xmx` is explicitly set, inspect final `MaxHeapSize` instead of assuming the ratio still controls it as expected.

**Sensible workflow:** read cgroup limit → inspect JVM-chosen max heap → measure heap/native/cgroup under peak load → adjust heap/thread/buffer limits from evidence.

## 8. Why Is Platform Thread Count So Important?

A **platform thread** typically maps to a native OS thread in HotSpot, with a thread stack and native bookkeeping. Spawning many workers can increase **stack virtual reservations**, some **committed/resident** memory, and per-request objects.

Example:

~~~bash
java -Xss512k -jar app.jar
~~~

`-Xss512k` controls stack size per VM/OS rules. **Never conclude** "100 threads × 512 KiB = exactly 50 MiB RSS immediately at creation". Stack **reserved**, **committed**, and **resident** differ; the JVM also has GC/JIT/service threads and guard pages. Lowering `-Xss` too far can cause `StackOverflowError`.

### 8.1. Configured Max Is Not Live Thread Count

A `max=100` thread pool may currently have spawned only 12 threads; conversely, the app may also have HTTP workers, schedulers, database pools, GC threads, and JIT/compiler threads. Measure:

- Configured max workers.
- **Current/peak live platform threads**.
- Active and queued requests/tasks.
- Thread stack config `-Xss` and native committed.
- Per-request Java heap data, direct buffers, and `ThreadLocal` context.

### 8.2. Java 21+ Virtual Threads Differ from Platform Threads

Virtual threads (JEP 444) do not hold a dedicated kernel thread/OS stack for their entire lifetime; carrier platform threads run virtual tasks. Therefore, do not multiply `virtualThreadCount × Xss` like native stacks. Still, **request state, byte arrays, continuation state, and buffers still occupy heap/native memory**. You cannot open unlimited concurrency simply by using virtual threads.

`ThreadMXBean.getThreadCount()` counts only **platform threads**, not all virtual threads. For Java 21+ workloads, add metrics for active virtual tasks/in-flight operations and application buffers.

## 9. Off-Heap Memory Sources That Commonly Trigger OOM

| Source | When it grows | Observation |
| --- | --- | --- |
| Metaspace | Class loading, proxies/generated classes, classloader leaks | NMT `Class`, JFR/classloading |
| JIT/code cache | Hot methods, compiler data | NMT `Code`, VM flags |
| GC structures | Heap size/collector, remembered sets, marking | NMT `GC`, GC logs |
| Native thread stacks | Increasing live platform threads, call depths | NMT `Thread` + OS |
| Direct `ByteBuffer` | Network I/O, pools, binary processing | `BufferPoolMXBean`, applicable NMT |
| JNI/native libs | Native drivers/codecs/TLS, allocator arenas | OS RSS/maps; NMT does not cover all |
| File-backed/CDS pages | Mapped files/class-data sharing | PSS, cgroup file accounting |
| `tmpfs`/page cache | Disk I/O, shared memory, temporary files | `memory.stat` `file`/`shmem` |
| Sidecar/agent | Other processes within the memory accounting scope | cgroup/process tree |

### 9.1. `MaxDirectMemorySize`

~~~bash
-XX:MaxDirectMemorySize=16m
~~~

Bounds the **NIO direct-buffer memory** group per JVM implementation, not every native allocation. An app can hit `OutOfMemoryError` on direct buffers while the Java heap still has free space.

### 9.2. Platform Thread Count Does Not Predict All Native Memory

More threads raise stack reservations and bookkeeping, yet each worker may also hold Java arrays, request bodies, tracing context, and connection buffers. If you raise thread count and request payload simultaneously, **isolate variables** before blaming "native stacks".

## 10. A Sound Testing Matrix

| Test | Live workers | Heap payload | Direct payload | Objective |
| --- | ---: | ---: | ---: | --- |
| A – Baseline | 4 | 8 MiB | 4 MiB | JVM, thread + native baseline |
| B – Add workers only | 12 | 8 MiB | 4 MiB | Thread count impact |
| C – Raise heap only | 4 | 16 MiB | 4 MiB | Heap live set/GC |
| D – Raise direct only | 4 | 8 MiB | 8 MiB | Off-heap/direct |
| E – Combined load | 12 | 16 MiB | 8 MiB | Simultaneous load increase |
| F – Realistic service | Per SLO | Real request live data | Real buffer pools | Verify peak under real traffic |
| G – Sustained/recovery | Per production | Sustain then drop | Sustain then drop | Leaks/pool retention and cooldown |

This is an **experimental matrix**, not a production benchmark. A real workload must also track **CPU, request latency, GC, active/queued tasks, memory peak, and OOM events**. Jumping from 4 workers/8 MiB/4 MiB to 12/16/8 changes **three variables at once**; that cannot isolate stack impact alone.

### 10.1. What Must Stay Fixed When Comparing

Keep JDK build, JVM/GC flags, container limit, cgroup version, CPU budget, JAR/version, test duration, input distribution, node class, sampling interval, warm-up, and metric definitions constant. Enabling NMT on only one run adds asymmetric overhead that skews comparisons.

### 10.2. Why Test Both Peak and Sustained Load?

A Pod might average 200Mi yet spike to 490Mi during a brief burst near a 512Mi limit. Afterward, native pools or file cache may retain memory. Tests measuring only idle state or sampling once a minute can miss both spikes and long-term leaks.

## 11. Verified Java 17+ Program

The demo holds **heap byte arrays**, a **direct `ByteBuffer`**, and multiple **platform threads** waiting on a latch. It accepts three numbers: `workers`, `heapMiB`, `directMiB`, plus an optional `--observe` flag to hold state for 5 seconds so `jcmd` can inspect it. The program bounds arguments to prevent accidentally huge allocations.

Save file **`ContainerMemoryLoadDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ContainerMemoryLoadDemo {
    private static final int MiB = 1024 * 1024;
    private static final int LOCAL_BYTES = 256 * 1024;

    public static void main(String[] args) throws Exception {
        int workerCount = args.length > 0 ? Integer.parseInt(args[0]) : 4;
        int heapMiB = args.length > 1 ? Integer.parseInt(args[1]) : 8;
        int directMiB = args.length > 2 ? Integer.parseInt(args[2]) : 4;
        boolean observe = args.length > 3 && "--observe".equals(args[3]);
        if (args.length > 4 || workerCount < 1 || workerCount > 24
                || heapMiB < 1 || heapMiB > 32
                || directMiB < 1 || directMiB > 16
                || (args.length > 3 && !observe)) {
            throw new IllegalArgumentException(
                    "Allowed: workers 1..24, heapMiB 1..32, directMiB 1..16, [--observe]");
        }
        List<byte[]> heapBlocks = new ArrayList<>();
        for (int i = 1; i <= heapMiB; i++) {
            byte[] block = new byte[MiB];
            block[0] = (byte) i;
            heapBlocks.add(block);
        }
        ByteBuffer direct = ByteBuffer.allocateDirect(directMiB * MiB);
        direct.put(0, (byte) 42);
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch release = new CountDownLatch(1);
        List<Thread> threads = new ArrayList<>();
        AtomicInteger workerResultBytes = new AtomicInteger();
        for (int i = 0; i < workerCount; i++) {
            Thread worker = new Thread(() -> {
                byte[] local = new byte[LOCAL_BYTES];
                local[0] = 7;
                ready.countDown();
                try {
                    release.await(20, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    workerResultBytes.addAndGet(local.length);
                }
            }, "memory-worker-" + i);
            threads.add(worker);
            worker.start();
        }
        try {
            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not become ready");
            }
            long bytes = 0;
            int firstBytesSum = 0;
            for (byte[] block : heapBlocks) {
                bytes += block.length;
                firstBytesSum += block[0];
            }
            long aliveWorkers =
                    threads.stream().filter(Thread::isAlive).count();
            long maxHeap = Runtime.getRuntime().maxMemory();
            System.out.println("workers-configured=" + workerCount);
            System.out.println("workers-alive=" + aliveWorkers);
            System.out.println("heap-payload-bytes=" + bytes);
            System.out.println("heap-first-byte-sum=" + firstBytesSum);
            System.out.println("direct-buffer-bytes=" + direct.capacity());
            System.out.println("direct-first-byte=" + direct.get(0));
            System.out.println("worker-local-bytes=" + LOCAL_BYTES);
            System.out.println("worker-local-total-bytes=" +
                    (workerCount * LOCAL_BYTES));
            System.out.println("max-heap-positive=" + (maxHeap > 0));
            System.out.println("max-heap-at-most-128MiB=" +
                    (maxHeap <= 128L * MiB));
            System.out.println("jvm-thread-count-at-least-workers=" +
                    (ManagementFactory.getThreadMXBean().getThreadCount()
                            >= workerCount));
            if (observe) {
                TimeUnit.SECONDS.sleep(5);
            }
        } finally {
            release.countDown();
            for (Thread worker : threads) {
                worker.join(5000);
            }
        }
        System.out.println("workers-joined=" +
                threads.stream().noneMatch(Thread::isAlive));
        System.out.println("worker-result-bytes=" + workerResultBytes.get());
    }
}
~~~

**Important note:** `worker-local-total-bytes` is each worker's **Java heap `byte[]` payload**, **not** total native stacks. And the code simulates **memory pressure/concurrent live data**, without sending real HTTP requests or simulating network/database latency; production tests must use the real service.

### 11.1. Compile and Run Case A

~~~bash
javac --release 17 -encoding UTF-8 ContainerMemoryLoadDemo.java
java -Xms64m -Xmx128m -Xss512k \
  -XX:MaxDirectMemorySize=16m \
  -XX:NativeMemoryTracking=summary \
  ContainerMemoryLoadDemo 4 8 4
~~~

On PowerShell, put the `java` command on one line or use PowerShell's line continuation syntax (POSIX `\` does not work that way).

**Exact stdout verified on OpenJDK 21/Linux:**

~~~text
workers-configured=4
workers-alive=4
heap-payload-bytes=8388608
heap-first-byte-sum=36
direct-buffer-bytes=4194304
direct-first-byte=42
worker-local-bytes=262144
worker-local-total-bytes=1048576
max-heap-positive=true
max-heap-at-most-128MiB=true
jvm-thread-count-at-least-workers=true
workers-joined=true
worker-result-bytes=1048576
~~~

### 11.2. Run Case E (Higher Load, Still Bounded)

~~~bash
java -Xms64m -Xmx128m -Xss512k \
  -XX:MaxDirectMemorySize=16m \
  -XX:NativeMemoryTracking=summary \
  ContainerMemoryLoadDemo 12 16 8
~~~

**Exact stdout verified on OpenJDK 21/Linux:**

~~~text
workers-configured=12
workers-alive=12
heap-payload-bytes=16777216
heap-first-byte-sum=136
direct-buffer-bytes=8388608
direct-first-byte=42
worker-local-bytes=262144
worker-local-total-bytes=3145728
max-heap-positive=true
max-heap-at-most-128MiB=true
jvm-thread-count-at-least-workers=true
workers-joined=true
worker-result-bytes=3145728
~~~

### 11.3. Explaining the Output

- `workers-alive`: only worker objects created by the program, checked right after `ready`; not total OS threads.
- `heap-payload-bytes`: 8 MiB or 16 MiB held by `main`.
- `heap-first-byte-sum`: 1+...+8 = 36 or 1+...+16 = 136, proving every block was written and read.
- `direct-buffer-bytes`: 4 MiB or 8 MiB capacity in the direct `ByteBuffer`, excluded from heap payload.
- `worker-local-bytes`: 256 KiB Java `byte[]` per worker.
- `worker-local-total-bytes`: 4×256 KiB = 1 MiB or 12×256 KiB = 3 MiB.
- `max-heap-at-most-128MiB`: `Runtime.maxMemory()` does not exceed `-Xmx128m`.
- `jvm-thread-count-at-least-workers`: the Bean counts at least the platform threads created here; it may also count other threads.
- `workers-joined` and `worker-result-bytes`: confirms workers finished and sums the data they held.

**Do not infer:** the same `-Xmx128m` gives both processes identical RSS/cgroup memory. In the runs, heap/direct/thread payloads **differed**.

## 12. Native Memory Tracking While Threads Are Alive

Enable NMT at startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Run the demo holding data/threads for 5 seconds:

~~~bash
java -Xms64m -Xmx128m -Xss512k \
  -XX:MaxDirectMemorySize=16m \
  -XX:NativeMemoryTracking=summary \
  ContainerMemoryLoadDemo 4 8 4 --observe &
PID=$!
sleep 1
jcmd "$PID" VM.native_memory summary scale=MB
jcmd "$PID" Thread.print
wait "$PID"
~~~

These are **POSIX shell commands**, not PowerShell. `jcmd` requires JDK tooling plus matching user/namespace/attach permissions. Do not assume `jcmd` exists in distroless images or that attach is always permitted.

### 12.1. NMT Measured in the OpenJDK 21/Linux Test

One run with **4 workers, 8 MiB main heap payload, 4 MiB direct**:

~~~text
Total: reserved=1540MB, committed=137MB
- Java Heap (reserved=128MB, committed=66MB)
- Class     (reserved=1024MB, committed=0MB)
- Thread    (reserved=16MB, committed=1MB)
- Code      (reserved=242MB, committed=7MB)
- GC        (reserved=43MB, committed=42MB)
- Other     (reserved=4MB, committed=4MB)
~~~

One run with **12 workers, 16 MiB main heap payload, 8 MiB direct**:

~~~text
Total: reserved=1549MB, committed=142MB
- Java Heap (reserved=128MB, committed=66MB)
- Class     (reserved=1024MB, committed=0MB)
- Thread    (reserved=21MB, committed=2MB)
- Code      (reserved=242MB, committed=7MB)
- GC        (reserved=43MB, committed=42MB)
- Other     (reserved=8MB, committed=8MB)
~~~

**These are excerpts from two specific measurements**, rounded by `scale=MB`, not demo stdout or expected NMT values on every JVM. Other categories were omitted to focus on the lesson.

Analysis:

1. Heap **reserved stayed 128MB** because `-Xmx` stayed unchanged.
2. Thread reserved rose **16→21MB** and committed rose **1→2MB** with more workers; this includes JVM system threads, not just workers spawned by `main`.
3. NMT `Other` rose **4→8MB** in the workload with larger direct buffer. That is an **observation**, not a rule that every native allocation/direct buffer sits in `Other` on every VM.
4. `Class reserved=1024MB` is virtual address space set aside for class metadata on the test runtime, **not 1 GiB of resident RAM**.
5. Total reserved **1540MB/1549MB** far exceeds the heap limit yet **does not mean the process used 1.5 GiB of physical RAM**.

### 12.2. NMT Is Not the Sole Source

Oracle states NMT tracks **HotSpot VM internal** allocations, not completely covering third-party native code, certain JDK class libraries, and CDS archives. `NMT committed` does not equal `RSS` or `memory.current`. NMT must be enabled at JVM startup; prior history cannot be reconstructed retroactively via `jcmd` alone.

Use diff to analyze a load phase in the same process:

~~~bash
jcmd "$PID" VM.native_memory baseline
# After a controlled load interval
jcmd "$PID" VM.native_memory summary.diff scale=MB
~~~

Enabling NMT adds overhead (Oracle notes potentially 5–10% performance depending on workload); in A/B tests, keep NMT settings identical and weigh permissions/debug data risks.

Source: [Oracle JDK 25 – Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html).

## 13. Measuring Heap/Threads/Buffers via APIs and Tools

### 13.1. `jcmd`

~~~bash
jcmd PID VM.info
jcmd PID VM.flags
jcmd PID GC.heap_info
jcmd PID VM.native_memory summary scale=MB
jcmd PID Thread.print
~~~

Replace `PID` with the real PID. `VM.info` can display cgroup fields on supported HotSpot/Linux; `GC.heap_info` inspects the heap; `Thread.print` prints platform thread states/stacks, which may contain sensitive data. Check `jcmd PID help` because available commands vary by JDK.

### 13.2. Java Heap Metrics

~~~java
var mx = java.lang.management.ManagementFactory.getMemoryMXBean();
var usage = mx.getHeapMemoryUsage();
long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();
~~~

The snippet above is **inside a method**, not a standalone Java file. These variables belong to heap accounting, not the whole container. `MemoryUsage.getMax()` can be `-1` when no limit is defined per contract.

### 13.3. Platform Thread Count

~~~java
int live = java.lang.management.ManagementFactory
        .getThreadMXBean().getThreadCount();
int peak = java.lang.management.ManagementFactory
        .getThreadMXBean().getPeakThreadCount();
~~~

In modern JDKs, this API **excludes virtual threads**. You need metrics for active business operations in addition to live platform threads.

### 13.4. Direct/Mapped Buffers

~~~java
var pools = java.lang.management.ManagementFactory
        .getPlatformMXBeans(java.lang.management.BufferPoolMXBean.class);
for (var pool : pools) {
    System.out.println(pool.getName() + ": " +
            pool.getCount() + ", bytes=" + pool.getMemoryUsed());
}
~~~

`BufferPoolMXBean` lets you inspect NIO buffer pools exposed by the JVM, yet **does not** cover all JNI/native allocations.

### 13.5. Linux RSS/PSS

~~~bash
cat /proc/PID/status
cat /proc/PID/smaps_rollup
~~~

`VmRSS`/`Rss`/`Pss`/`Private_Dirty` are process-level metrics; `memory.current` is cgroup-level. Shared page accounting can cause summing RSS across multiple JVMs to double-count shared pages, so PSS helps assess footprints distributed across processes.

## 14. Testing Memory Directly in Docker/Linux

Try with a JDK image that has runtime support:

~~~bash
docker run --rm --memory=512m \
  eclipse-temurin:21-jdk \
  java -XshowSettings:system -version
~~~

This is an **illustrative command**, not a Docker command run inside this lesson; it requires Docker, the image, and appropriate permissions. Image tags should be digest-pinned in CI. Read the actual `memory.max` to see what quota Docker/kernel applied and avoid confusing Docker's `m` suffix with Kubernetes `Mi`.

Inspect container detection deeply:

~~~bash
docker run --rm --memory=512m \
  eclipse-temurin:21-jdk \
  java -Xlog:os+container=trace -version
~~~

If the runtime lacks the `os+container` tag, do not claim the limit is 0: check OS/JDK, cgroup mounts, and `java -Xlog:help`. Windows HotSpot may not support Linux-specific tags.

### 14.1. Running the Demo in a Container via JAR

On a dev machine where the demo is compiled:

~~~bash
javac --release 17 -encoding UTF-8 ContainerMemoryLoadDemo.java
jar --create --file memory-demo.jar ContainerMemoryLoadDemo.class
~~~

In the directory containing the JAR (POSIX shell):

~~~bash
docker run --rm --memory=512m \
  -v "$PWD/memory-demo.jar:/app/memory-demo.jar:ro" \
  eclipse-temurin:21-jdk \
  java -Xms64m -Xmx128m -Xss512k \
  -XX:MaxDirectMemorySize=16m \
  -cp /app/memory-demo.jar ContainerMemoryLoadDemo 4 8 4
~~~

This is a practical example that **does not** intentionally hit OOM. File mount permissions and paths depend on Docker Desktop/OS and may need environment-specific adjustments. Measure while running by reading `memory.current`/`peak` from **the exact cgroup**, not another cgroup on the host.

### 14.2. Should You Intentionally Force an OOM?

**Not in production.** If failure/restart behavior must be tested, use staging/isolated nodes with memory quotas, bounded loads, alerting, and policy-compliant cleanup. Never run unbounded stress or drive a node out of RAM just to produce `OOMKilled`. This lesson is about **observing limits under controlled load**, not breaking systems.

## 15. Comparing Four Real Memory Sources

| Source | Example | What it proves |
| --- | --- | --- |
| Pod spec | `limits.memory=512Mi` | Kubernetes requests a hard cap at this level |
| Cgroup v2 `memory.max` | `536870912` | Kernel limit at the measured cgroup level |
| Java `Runtime.maxMemory()` | `128MiB` with `-Xmx128m` | Java heap limit, **not cgroup limit** |
| NMT `Thread` | reserved 16MB, committed 1MB | HotSpot thread-related tracking at a point in time |
| Cgroup `memory.current` | 150MiB (hypothetical) | Total current charged memory |
| Cgroup `memory.peak` | 220MiB (hypothetical) | Peak over the observation window |
| `memory.events oom_kill` delta | `0` (hypothetical) | No kill event recorded in this scope/period |
| App metric | 12 active workers | Real app concurrency, not total JVM threads |

The **150MiB/220MiB/delta 0** figures in the table are illustrative examples, **not measurements from the same Docker container**. NMT numbers are sample observations from the OpenJDK 21 test process, not attributed to the illustrative Pod.

### 15.1. Do Not Compare Metrics from Different Timestamps

If `memory.peak` comes from cgroup A, NMT from process B, or `kubectl top` is captured after load ends, you cannot identify the cause of a memory spike. Record **PID, container ID/cgroup, JDK build, timestamps, metric definitions**, and load scenario alongside results.

## 16. Java OOME Differs from Kernel `OOMKilled`

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Heap insufficient for allocation/live set | Heap max/used, GC logs, allocation profile |
| `OutOfMemoryError: Cannot reserve ... direct buffer memory` | Direct-buffer limit/native allocation | Direct pool metrics, `MaxDirectMemorySize` |
| `OutOfMemoryError: unable to create native thread` | OS thread/pids/native stack/resources | Live threads, `pids.max`, `ulimit`s, OS |
| Kubernetes `reason: OOMKilled` | Kernel OOM killer due to memory pressure/limit | Pod `lastState`, cgroup events, kernel logs |
| Exit code 137 | Usually `SIGKILL`, could be OOM or another cause | Termination reason, event provenance |
| RSS/cgroup grows yet heap used stays flat | Native buffers, file cache, sidecars, JNI | NMT, `memory.stat`, process OS metrics |

**Key takeaway:** the kernel OOM killer can kill the JVM **before a Java exception or heap dump can be written**. `-XX:+HeapDumpOnOutOfMemoryError` helps with Java-level OOME, yet **is not guaranteed** to run before `SIGKILL`; heap dumps are also large and risk containing sensitive data.

### 16.1. Error 137 Alone Is Insufficient to Conclude OOM

~~~text
lastState:
  terminated:
    reason: OOMKilled
    exitCode: 137
~~~

This is a common pattern, yet **exit code 137 alone** can also result from `SIGKILL` from another source. Use `reason`, `memory.events`, kernel/node logs (when permitted), and memory peaks to confirm root cause.

## 17. Memory Budgeting and Headroom

With a finite cgroup hard limit:

~~~text
headroom_now = memory.max - memory.current
headroom_peak = memory.max - measured_peak_memory
~~~

These expressions are **simple accounting subtractions**, not surefire OOM predictors: file cache can be reclaimed, memory charges and allocator peaks shift, and `memory.max=max` cannot be plugged into the subtraction.

Example 512 MiB memory limit with `-Xmx256m`:

~~~text
Java heap max:                   256 MiB
Direct buffers peak:             must measure
JVM metaspace/code/GC/native:    must measure
Platform thread stacks:          must measure reserved + committed
Other process/file cache/kernel: must measure
Remaining headroom:              cannot conclude from Xmx alone
~~~

**Do not calculate:** `512−256=256 MiB, so native definitely has 256 MiB of safe room`. Headroom is the aggregate considering **real workload peaks**, GC/native overhead, concurrent task counts, pod replica counts, and node memory constraints.

## 18. Kubernetes Incident Workflow

When a Java container restarts or experiences abnormal memory peaks:

1. Verify the exact **container/pod/process**; pull `kubectl describe` and `lastState.terminated`.
2. Record JDK version/vendor, image/JAR, JVM flags, GC, and memory request/limit.
3. Identify **cgroup v1/v2** and the memory path of that exact process.
4. Read `memory.max`, `memory.current`/`peak`, and `memory.events` deltas.
5. Check `memory.stat` `anon`/`file`, `tmpfs`, page cache, and swap memory.
6. Check Java heap used/committed/max, metaspace, and GC.
7. Check live/peak platform threads, worker pools, and active/queued requests.
8. Check direct buffers, JNI/native pools, and NMT category deltas.
9. Classify Java OOME vs. kernel `OOMKilled`/`SIGKILL`; do not infer from exit code alone.
10. When tuning, change **only one variable** and re-run the load test under identical conditions.
11. Evaluate **application p95/p99 latency** and memory peak, not just total bytes.
12. Record results, config decision, and rollback plan.

### 18.1. When Heap Is Flat Yet Cgroup Still Grows

Causes can include **direct/native buffer leaks, JNI allocators, `ThreadLocal`/thread growth, file cache/`tmpfs`, other processes, or native memory retention**. Do not label all of them "heap leak". NMT tracks only HotSpot internal memory, so combine OS/process/cgroup data to pinpoint off-NMT portions.

### 18.2. When Rising Concurrency Raises Memory

Monitor **active requests/task queues**. If requests stall on I/O or CPU throttling, the same RPS creates more in-flight operations; per-request data lives longer and pushes peak memory up. Solutions may be **bounded concurrency, backpressure, streaming, bounded buffer pooling, and request size caps**, not necessarily raising the heap.

## 19. CI/Staging Matrix Checklist

A meaningful test must:

1. Run on the **exact supported JDK** and production-equivalent image.
2. Confirm cgroups v1/v2 and real memory limits.
3. Use **bounded ramp-up load**, avoiding production OOMs.
4. Measure baseline idle, moderate, peak, burst, sustained, and cooldown.
5. Measure worker count, heap payload, and direct payload effects separately.
6. Report configured max **and** actual live platform threads.
7. Report active requests and queued tasks.
8. Hold GC/heap/CPU/quota/other settings constant during comparisons.
9. Enable NMT on runs comparing native memory with identical overhead.
10. Record process RSS/PSS and cgroup `memory.current`/`peak` where appropriate.
11. Capture `memory.events` deltas, OOM counters, and restart reasons.
12. Never treat a one-off `kubectl top` as full peak.
13. Record GC pauses and request latency/throughput alongside memory.
14. Check swap/`tmpfs`/page cache if applicable.
15. Test rollouts/restarts when co-locating multiple replicas on a node.
16. When using virtual threads, measure in-flight tasks, not just `ThreadMXBean`.
17. Never raise `-Xmx` near the limit without measuring native headroom.
18. Record process/cgroup identities and timestamps for reproducibility.
19. Secure heap/thread dumps and diagnostic logs.
20. Establish alert thresholds and rollback criteria before altering production settings.

## 20. Misconceptions to Eliminate

| Wrong claim | Accurate fact |
| --- | --- |
| "`-Xmx128m` means the process uses at most 128 MiB" | JVM also has off-heap/native/stacks/cache |
| "Memory request is a hard limit" | Request is for scheduling/resource policy; limit is separate |
| "`memory.current` is Java heap used" | Cgroup charge includes multiple memory types |
| "NMT reserved 1.5 GB is 1.5 GB RSS" | Reserved is virtual address space |
| "NMT committed equals total container usage" | NMT excludes external native/JNI/file cache/processes |
| "`ThreadMXBean` counts all virtual threads" | Only platform threads per current contract |
| "100 threads × `Xss` equals exact thread RSS" | Stack reserved/committed/resident differ |
| "`MaxDirectMemorySize` limits all native memory" | Only the corresponding NIO direct buffer group |
| "`OOMKilled` always prints `OutOfMemoryError`" | Kernel can `SIGKILL` immediately |
| "Exit 137 is always OOM" | Needs termination reason/events/kernel evidence |
| "`memory.max=max` means infinite RAM" | Can still be constrained by host/ancestors |
| "`memory.high` is the hard OOM limit" | `high` is a reclaim/throttle threshold |
| "`memory.events oom_kill` counts Java OOMEs" | It is a kernel kill counter |
| "One `kubectl top` value is the peak of the past hour" | Sampling can miss transient spikes |
| "Adding threads does not affect memory if `Xmx` stays fixed" | Stacks/request-local/native memory can increase |
| "NMT alone suffices for native memory" | NMT does not track all third-party/native allocations |
| "Lowering `Xss` is always good" | Risks `StackOverflowError` and OS/platform constraints |
| "Virtual threads make every request cost zero RAM" | Continuation/request data still exists |
| "Java 10 cgroup v2 matches modern JDKs" | Support evolved/backported across releases |
| "A combined 4→12 benchmark isolates stack cost" | Heap/direct/workers all changed; must isolate variables |
| "Force container OOM in production to test" | Requires isolated staging and safe limits |

## 21. Exercises with Answers

**1.** What did Java 10 improve for Docker? — **Answer:** HotSpot container CPU/memory awareness (JDK-8146115), laying the groundwork for container-aware ergonomics.

**2.** Does a 512 MiB limit with `-Xmx512m` guarantee no `OOMKilled`? — **No**, native/off-heap/threads/page cache also consume memory.

**3.** Is `Runtime.maxMemory()` the cgroup limit? — **No**, it is the Java heap max published by the JVM.

**4.** How much is `memory.max=536870912`? — **512 MiB**.

**5.** What does `memory.max=max` mean? — No hard limit at that cgroup; host/ancestor limitations still apply.

**6.** Does `memory.current` include only the Java heap? — No, it includes cgroup charges per kernel accounting.

**7.** How do `memory.high` and `memory.max` differ? — `high` triggers reclaim/throttling; `max` is the hard limit.

**8.** Does `oom_kill=1` equal one Java OOME exception? — No, it is a kernel OOM kill counter.

**9.** Does NMT `Class reserved=1024MB` definitely occupy 1 GiB of RAM? — No, reserved virtual ≠ resident.

**10.** How does increasing 4→12 workers affect memory? — Can raise native stack reservation/commitment, per-worker Java data, and runtime overhead.

**11.** Each worker holds 256 KiB; how much heap payload do 12 workers hold? — **3 MiB = 3,145,728 bytes**.

**12.** Is the 8 MiB direct buffer inside `heap-payload-bytes`? — No, that is an off-heap payload.

**13.** Is NMT `Other` rising 4→8 MB a universal rule for every `ByteBuffer`? — No, merely an observation on this JVM/workload.

**14.** Does `ThreadMXBean` include Java 21 virtual threads? — No.

**15.** Is "Unable to create native thread" always caused by cgroup `memory.max`? — No, it can stem from `pids`/`ulimit`s/native resource exhaustion.

**16.** Is exit code 137 enough to prove `OOMKilled`? — No; termination reason and cgroup/kernel evidence are required.

**17.** Can NMT be turned on via `jcmd` after the JVM starts if previously off? — No, tracking must be enabled at startup.

**18.** Why capture `memory.events` before and after a test? — Counters are cumulative; only the delta corresponds to the test window.

**19.** Heap used is flat yet cgroup grows: what should you check? — Native/direct/threads/cache/JNI/other processes before blaming the heap.

**20.** Does `Xss512k` mean 512 KiB RSS/thread immediately at start? — No, stack reservation/commitment/residency differ.

**21.** Does a combined 4→12 worker test raising heap/direct at the same time measure thread cost alone? — No, run a matrix changing one variable at a time.

**22.** Does a kernel OOMKill always trigger a heap dump? — No, the JVM may be unable to run the dump hook before `SIGKILL`.

**23.** Do virtual threads cure all memory pressure from concurrency? — No, per-request objects/buffers still exist.

**24.** When can a container memory config be called safe? — Once **peak cgroup/current/events, JVM heap/native, threads, workload, and latency** have been verified across realistic load levels.

## 22. Still-Applicable Official Documentation

1. [Oracle JDK 10 Release Notes – Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): Java 10 milestone and JDK-8146115.
2. [OpenJDK JDK-8146115](https://bugs.openjdk.org/browse/JDK-8146115): container resource awareness.
3. [Oracle Java SE 17 java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-Xmx`, `-Xss`, NMT/DirectMemory flags, and unified logging.
4. [Oracle Java SE 25 java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): container-aware options and current JVM flags.
5. [Oracle Java SE 25 Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): NMT capabilities, reservations vs. committed, limitations, and `jcmd`.
6. [Oracle Java SE 17 jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `VM.native_memory`/`Thread.print`/`GC.heap_info`.
7. [Linux Kernel – Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.max`/`current`/`peak`/`high`/`events`/`stat`, swap, and accounting.
8. [Kubernetes – Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, OOM kills, and resource enforcement.
9. [Kubernetes – Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): memory requests/limits, events, and OOM.
10. [Java SE 17 Runtime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html): `maxMemory()`/`totalMemory()`.
11. [Java SE 17 MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/nonheap metrics.
12. [Java SE 25 ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform thread counts and virtual thread caveat.
13. [Java SE 17 BufferPoolMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): NIO buffer metrics.
14. [OpenJDK JEP 444 Virtual Threads](https://openjdk.org/jeps/444): Java 21 virtual/platform thread model.
15. [Linux procfs `smaps`/PSS](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html): resident/shared/private pages.

**Final summary:** HotSpot's container-aware memory support originated in Java 10, yet must be verified on a currently supported JDK. **Container memory limits** are enforced by the kernel/cgroups; **Java heap max** is a separate constraint and does not account for all native/threads/direct buffers. Increasing requests and platform threads can push peak memory up even when `-Xmx` stays fixed. To test properly, apply **controlled load**, keep workers alive while measuring NMT, read **`memory.current`/`peak`/`events`**, distinguish reserved/committed/RSS, and monitor `OOMKilled` alongside request latency. Heap/thread/buffer sizing decisions must rely on **real peak workloads and safety headroom**, never on a single default percentage.