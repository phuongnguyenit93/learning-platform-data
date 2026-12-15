# `-XX:MinRAMPercentage` in Maximum Heap Sizing for Low-Memory Environments (Current Java/HotSpot)

## 1. The Problem: How Much Java Heap Does a JVM in a Small Container Need?

Suppose a Java application is deployed in a Linux container with a **small memory limit**, such as tens to a few hundred MiB. When `-Xmx` is not set, HotSpot must decide the **maximum Java heap** size automatically from the memory source the JVM detects, ergonomics rules, and VM options.

A very common mistake is seeing the name:

```text
-XX:MinRAMPercentage=50
```

and concluding: "This flag guarantees the Java heap is **at least 50% of RAM**." That conclusion is **false**.

According to current HotSpot launcher documentation, **`-XX:MinRAMPercentage` adjusts the percentage of memory used to compute *maximum heap* in small-heap mode**, where a small heap is described as roughly **125 MB**. The default value published by Oracle is **50%**. This is **not** a flag to set minimum heap, is not `-Xms`, and does not force the JVM to consume half of the container's memory.

Meanwhile, `-XX:MaxRAMPercentage` is the flag normally used to compute maximum heap in situations **outside the small-heap branch**; its documented default in the launcher manual is **25%**.

**Key points to remember immediately:**

- `MinRAMPercentage`: percentage used for **computing max heap in low-memory/small-heap environments**; the word "Min" refers to the **low-memory branch**, not a minimum heap floor.
- `MaxRAMPercentage`: percentage usually applied to **max heap** when heap conditions are larger.
- `InitialRAMPercentage`: affects **initial heap**, not max heap.
- `-Xmx`: way to set **explicit max heap**, generally taking precedence when configured explicitly.
- **Container memory limit** differs from **max heap**; the JVM also uses native memory, metaspace, stacks, code cache, direct buffers, etc.

This knowledge remains applicable in HotSpot across modern JDK releases. Java SE 25 documentation and current OpenJDK launcher sources still describe `MinRAMPercentage` with this meaning; there is no need to use legacy ratio options for this task.

## 2. First, Separate Four Memory Quantities

A container may be capped at 128 MiB, but that does not mean the JVM has a maximum Java heap of exactly 128 MiB or that the heap is already using 128 MiB.

| Quantity | Meaning | Typical way to observe |
| --- | --- | --- |
| **Container memory limit** | Memory limit enforced by Linux cgroups/orchestrator | `memory.max` in cgroup v2, Pod/Docker limit, system metrics |
| **Available/MaxRAM for JVM ergonomics** | Basis the JVM uses to select certain memory values, considering host and cgroups | `-XshowSettings:system`, `-XX:MaxRAM`, diagnostic flags |
| **Max Java heap** | Maximum level the JVM intends for the Java heap region | `-XshowSettings:vm`, `Runtime.maxMemory()`, `-XX:MaxHeapSize` |
| **Used/committed Java heap** | Heap memory currently used or committed at a point in time | `MemoryMXBean`, GC/JFR/metrics |
| **RSS/native memory** | Actual memory the process uses outside and inside the heap | OS/container RSS, Native Memory Tracking, observability tools |

### Distinguishing `-Xmx` and Memory Limit

For example, a container with a 128 MiB memory limit and a JVM with max heap around 64 MiB:

```text
Container memory limit: 128 MiB
  |
  +-- Java heap: can grow up to the calculated max heap
  +-- Metaspace: class metadata
  +-- Thread stacks
  +-- JIT code cache
  +-- Direct/native buffers
  +-- GC/JVM runtime/native allocations
  +-- Other components
```

**Maximum heap is not the entire process memory limit.** Even when Java heap stays below `-Xmx`, the container can still be OOM-killed by the kernel because total memory consumption exceeds the limit. Conversely, `Runtime.getRuntime().maxMemory()` is the **maximum heap capacity reported by the JVM**, not instantaneous heap usage.

Therefore, raising `MinRAMPercentage` in a very small container can leave **less room for off-heap memory**, reducing stability even though Java data capacity is allowed to be larger.

## 3. Official Contract of `-XX:MinRAMPercentage`

Option form:

```bash
java -XX:MinRAMPercentage=75 -jar app.jar
```

Here `app.jar` is an illustrative JAR name that must actually exist to run. The flag is a **HotSpot VM option**, not part of Java syntax or an API in `java.lang`.

According to Java SE 25 documentation:

- `MinRAMPercentage` calculates the **maximum memory limit for the heap before certain ergonomics steps** based on a RAM percentage when the heap is small.
- A small heap is described as **approximately 125 MB**, which should not be treated as a precise user-configurable cutoff.
- The documented default value is **50%**.
- `MaxRAMPercentage` defaults to **25%** for maximum heap calculation in normal cases.
- `InitialRAMPercentage` defaults to **1.5625%** for initial heap per the same launcher documentation.

**Accurate phrasing:** `-XX:MinRAMPercentage=75` means **"allow choosing max heap at 75% when small-heap logic is selected"**, not "always reserve at least 75% of memory for the Java heap". The final result is still shaped by HotSpot sizing rules, minimum/maximum heap limits, and memory alignment.

**Do not assert an exact boundary at `memory.limit == 125 MB`.** The documentation says **"small heap approximately 125 MB"**, not a simple rule that all containers under 125 MB use `MinRAMPercentage` and all over 125 MB use `MaxRAMPercentage`. Real heuristics also involve thresholds, caps, and rounding.

## 4. Why Is the Name "MinRAMPercentage" Misleading?

Compare two sentences side by side:

**Wrong:**

> `-XX:MinRAMPercentage=50` makes the **minimum Java heap** equal to 50% of the memory limit.

**Right:**

> In the **small heap** sizing branch, `-XX:MinRAMPercentage=50` affects how the **max Java heap** is chosen from the memory amount the JVM uses as its basis.

Specifically:

- It **does not set `-Xms`**.
- It **does not guarantee** the heap always occupies that percentage.
- It **does not reserve** physical memory for the heap immediately at startup.
- It **is not a "remaining free memory" percentage** measured at runtime.
- It **does not solve** native memory limits or OOMKill.

**Contrast with the right flag for initial heap:**

```bash
java -Xms16m -Xmx64m -jar app.jar
```

The `-Xms` flag sets initial heap and `-Xmx` sets maximum heap; that is explicit fixed configuration, **different in purpose** from the default sizing percentages.

When you need a **minimum** in the semantic sense of a heap floor, consult documentation for `-Xms` and `-XX:MinHeapSize`. Do not use `MinRAMPercentage` as a substitute for them.

## 5. Conceptual Model of Maximum Heap Calculation

A useful mental model:

```text
RAM source HotSpot uses for ergonomics
  (may be determined from host/cgroup and -XX:MaxRAM)
                          |
                          v
             Is fixed -Xmx/MaxHeapSize set?
                 /                 \
               Yes                  No
                |                    |
                v                    v
         Use explicitly        Heap sizing ergonomics
         configured max heap     /                 \
                             small-heap          normal
                                |                   |
                                v                   v
                       MinRAMPercentage      MaxRAMPercentage
                                \                   /
                                 \                 /
                                   v             v
                                 Alignment / limits
                                        |
                                        v
                                  Max Java heap
```

This is an **explanatory model**, not executable source code or a complete algorithm for calculating every HotSpot outcome precisely. Small-heap branch selection, alignment, and other limits are controlled by the implementation.

Simple multiplication examples are **only rough preliminary predictions**:

```text
64 MiB × 50% = 32 MiB
64 MiB × 75% = 48 MiB
1 GiB × 25% = 256 MiB
```

In the specific HotSpot JDK 24 test below, these cases matched the reported max heap. However, **do not use that multiplication to guarantee exact max heap across every cgroup, size, GC, and JDK build**; other constraints can shift the result.

## 6. Safe JDK Experiment: Simulating "RAM for Ergonomics" with `MaxRAM`

You can verify the effect of percentages **without creating a real memory-limited container** by configuring `-XX:MaxRAM`.

Example:

```bash
java -XX:MaxRAM=64m -XshowSettings:vm -version
```

In launcher documentation, `MaxRAM` specifies the **maximum amount of memory the JVM uses as the basis to calculate Java heap before ergonomics**, not the actual Java heap bytes used.

Here, `MaxRAM=64m` is used to **simulate a small sizing basis**. This flag **does not modify cgroup `memory.max`**, **does not limit process RSS like Docker `--memory`**, and **is not equivalent to running inside an actual 64 MiB container**.

Test commands on HotSpot JDK 24:

```bash
# Small-memory base, default percentage
java -XX:MaxRAM=64m -XshowSettings:vm -version

# Change only MinRAMPercentage for small-heap
java -XX:MaxRAM=64m -XX:MinRAMPercentage=75.0 \
     -XshowSettings:vm -version

# Lower MinRAMPercentage for small-heap
java -XX:MaxRAM=64m -XX:MinRAMPercentage=25.0 \
     -XshowSettings:vm -version
```

The multi-line commands use `\` for line continuation in **Bash/sh** syntax. If running in PowerShell, write the options on **one line** or use PowerShell's line continuation.

On the tested **Azul Zulu OpenJDK 24.0.2/HotSpot**, the `Max. Heap Size (Estimated)` field in `-XshowSettings:vm` was respectively:

```text
-XX:MaxRAM=64m                              -> 32.00M
-XX:MaxRAM=64m -XX:MinRAMPercentage=75.0    -> 48.00M
-XX:MaxRAM=64m -XX:MinRAMPercentage=25.0    -> 16.00M
```

**How to read:**

- Without overrides, the JVM used the default `MinRAMPercentage` of **50%** in this case → about 32 MiB.
- Setting `75.0` → max heap increased to **48 MiB**.
- Setting `25.0` → max heap dropped to **16 MiB**.
- This is the **calculated max heap**, not 32/48/16 MiB of heap actually used.
- These illustrative figures were measured on a specific JDK, not a fixed measurement standard for all runtimes.

These test numbers do not change the machine's Docker/Kubernetes setup. They help isolate the effect of **sizing flags** from real cgroup effects.

## 7. Contrasting with `MaxRAMPercentage` When the Memory Basis Is Not Small

Same tested JDK:

```bash
java -XX:MaxRAM=64m \
     -XX:MaxRAMPercentage=70.0 \
     -XshowSettings:vm -version
```

Result on JDK 24 in the experiment:

```text
Max. Heap Size (Estimated): 32.00M
```

This is a **small-heap case**, so changing only `MaxRAMPercentage` to 70% **does not increase max heap** as a learner might expect from multiplying `64 × 70%`.

Try with a larger memory basis:

```bash
java -XX:MaxRAM=1g -XshowSettings:vm -version

java -XX:MaxRAM=1g \
     -XX:MinRAMPercentage=75.0 \
     -XshowSettings:vm -version

java -XX:MaxRAM=1g \
     -XX:MaxRAMPercentage=70.0 \
     -XshowSettings:vm -version
```

Observed on JDK 24:

```text
-XX:MaxRAM=1g                            -> 256.00M
-XX:MaxRAM=1g -XX:MinRAMPercentage=75.0  -> 256.00M
-XX:MaxRAM=1g -XX:MaxRAMPercentage=70.0  -> 718.00M
```

**Explanation:**

- The `1g` basis does not take the small-heap branch like the `64m` experiment.
- Raising `MinRAMPercentage` from 50 to 75% **does not increase the 1 GiB max heap** in this case.
- Raising `MaxRAMPercentage` to 70% **does affect** max heap.
- `718.00M` is the real observed value on JDK 24; it does not match decimal `1024 × 0.7 = 716.8` exactly because HotSpot also applies alignment/rounding logic.

This result proves a key lesson: **never add, multiply, or simultaneously apply both `MinRAMPercentage` and `MaxRAMPercentage` to the same heap**. The JVM picks the logic appropriate to the condition and applies other limits; they are not two additive ceilings.

## 8. The "Small Heap ~125 MB" Mark Is Not a 125 MB Docker Switch

Official documentation states **small heap approximately 125 MB**. Misreading it commonly leads to three wrong conclusions:

1. "Containers under 125 MiB use `MinRAMPercentage`, while over 125 MiB use `MaxRAMPercentage`."
2. "As soon as container RAM hits 126 MiB, every percentage flips immediately."
3. "A 125 MB max heap is a hard limit created by `MinRAMPercentage`."

**All three are over-interpretations.**

On a real HotSpot, thresholds are applied with sizing and alignment rules. When `MaxRAM` lies in the intermediate range, max heap may be held around 125 MiB across a band of inputs rather than equaling the raw percentage at every point. Therefore, in operations:

- Treat "~125 MB" as a **description of the applicability domain**, not a constant to assert against a single YAML line.
- Measure the **actual max heap** at startup on the runtime in use.
- If a product has a strict memory SLA, define `-Xmx` or an explicit budget instead of relying purely on threshold estimates.
- Test configurations close to real limits, especially when applications run at 128–256 MiB.

There is no need to write code imitating HotSpot's algorithm or hardcode a 125 MiB threshold into business logic; that is a JVM internal decision and can change across JDK versions.

## 9. Explicit `-Xmx`: Do Not Expect `MinRAMPercentage` to Override It

When `-Xmx` is specified, the intent is to **set an explicit maximum heap**:

```bash
java -XX:MaxRAM=64m \
     -XX:MinRAMPercentage=75.0 \
     -Xmx16m \
     -XshowSettings:vm -version
```

Result verified on Zulu HotSpot JDK 24:

```text
Max. Heap Size: 16.00M
```

Although `MaxRAM=64m` and `MinRAMPercentage=75.0` could produce a 48 MiB max heap without `-Xmx`, the configuration above **sets `-Xmx16m`**, so max heap is **16 MiB**.

**Note:**

- `-Xmx` is not "heap currently in use", but the **maximum level**.
- Setting `-Xmx` larger than the container limit **does not grant extra RAM**. The container can be OOM-killed before the heap hits the ceiling due to native costs.
- Setting `-Xmx` too low can cause `java.lang.OutOfMemoryError: Java heap space` when data volume grows.
- Do not omit `-Xmx` merely thinking `MinRAMPercentage` will always grant a desired minimum heap.

If you need a guaranteed maximum heap and clear native budget, design the overall memory budget; a percentage flag is only part of the equation.

## 10. `InitialRAMPercentage` and `-Xms` Are Not Substitutes for `MinRAMPercentage`

Three important concepts:

| Setting | Primary meaning | Documented launcher default when applicable |
| --- | --- | --- |
| `-XX:InitialRAMPercentage` | Percentage affecting **initial heap** before ergonomics | 1.5625% |
| `-XX:MinRAMPercentage` | Percentage affecting **maximum heap when small** | 50% |
| `-XX:MaxRAMPercentage` | Percentage affecting **maximum heap in normal cases** | 25% |
| `-Xms` | Explicitly configured initial heap size | Per application requirements |
| `-Xmx` | Explicit maximum heap | Per application requirements |

Example:

```bash
java -XX:InitialRAMPercentage=5.0 \
     -XX:MinRAMPercentage=75.0 \
     -jar app.jar
```

The first option can alter initial heap; the second relates to small-memory max heap. They are not two ways of setting the same limit.

Similarly:

```bash
java -Xms16m -Xmx48m -jar app.jar
```

This is an **explicit** initial and maximum heap configuration, with no need to infer from RAM percentages.

**A common warning:** raising `-Xms` close to `-Xmx` can cause the JVM to commit more heap right at startup. That may not suit very small containers and should not be used as an "always faster" trick. Decisions should rely on memory allocation profiles and profiling results.

## 11. Container Awareness Affects the Calculation Basis, Not Flag Semantics

On HotSpot running **Linux** with container support, the JVM can read cgroup memory limits to determine the heap-selection basis. According to Java launcher documentation, `UseContainerSupport` is **enabled by default** on supported Linux and can be disabled with:

```bash
java -XX:-UseContainerSupport -version
```

**Do not use this Linux-only flag on native Windows/macOS JVMs** without confirming runtime support. When using Docker Desktop on Windows/macOS, the Java process **inside the Linux container** runs on a Linux VM/kernel, unlike a native JVM on the host machine.

Docker example (requires Docker and the image to be pulled):

```bash
docker run --rm --memory=128m eclipse-temurin:21-jdk \
    java -XshowSettings:vm -version
```

How to read the measurement per documentation:

1. Docker limits the cgroup memory of the Java process.
2. Container-aware Linux HotSpot can use that limit when choosing heap size.
3. `-XshowSettings:vm` reports the **actual max heap chosen by the JVM**.
4. That number may **differ** from `-XX:MaxRAM=128m` examples due to cgroup hierarchy, JDK build, GC, overriding flags, and other constraints.

**Do not state a specific max heap output for a Docker command without running that exact image/resource spec.** This lesson tested `-XX:MaxRAM` cases to demonstrate the sizing flags, without pretending to have benchmarked every container image.

Also do not confuse:

- Kubernetes `requests.memory`: allocation hint for the scheduler, **not a hard limit**.
- `limits.memory`: limit enforced by the container runtime/kernel.
- `-XX:MaxRAM`: sizing basis at the HotSpot layer, **does not create a cgroup limit itself**.
- `-Xmx`: limit on **Java heap**, **not total process RSS**.

In particular, if a container has **no memory limit**, HotSpot may base sizing on a larger memory amount than expected. In production, understand the real resource spec and verify from the JVM.

## 12. Java 17+ Program to Inspect Actual Max Heap

Create file `HeapSizingProbe.java` with contents:

```java
public final class HeapSizingProbe {

    private static long toMiB(long bytes) {
        return bytes / (1024L * 1024L);
    }

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long maxHeap = runtime.maxMemory();

        System.out.println("maxHeapMiB=" + toMiB(maxHeap));
        System.out.println("maxHeapPositive=" + (maxHeap > 0));
    }
}
```

Compile:

```bash
javac --release 17 HeapSizingProbe.java
```

Run the 64 MiB baseline case:

```bash
java -XX:MaxRAM=64m HeapSizingProbe
```

Output verified on Azul Zulu OpenJDK 24.0.2/HotSpot via `Runtime.maxMemory()`:

```text
maxHeapMiB=32
maxHeapPositive=true
```

Try raising the small-memory percentage:

```bash
java -XX:MaxRAM=64m \
     -XX:MinRAMPercentage=75.0 \
     HeapSizingProbe
```

Output in the same environment:

```text
maxHeapMiB=48
maxHeapPositive=true
```

Other cases cross-checked with `Runtime.getRuntime().maxMemory()` and `-XshowSettings:vm` on JDK 24:

| JVM flags before class name | Observed `maxHeapMiB` | Takeaway |
| --- | ---: | --- |
| `-XX:MaxRAM=64m` | 32 | Default 50% in small-memory case |
| `-XX:MaxRAM=64m -XX:MinRAMPercentage=75.0` | 48 | Small-memory percentage alters max heap |
| `-XX:MaxRAM=64m -XX:MinRAMPercentage=25.0` | 16 | Lower percentage alters max heap |
| `-XX:MaxRAM=64m -XX:MaxRAMPercentage=70.0` | 32 | Changing only large-memory percentage does not affect this small case |
| `-XX:MaxRAM=1g` | 256 | Normal case follows default `MaxRAMPercentage` |
| `-XX:MaxRAM=1g -XX:MinRAMPercentage=75.0` | 256 | `MinRAMPercentage` has no effect in this larger case |
| `-XX:MaxRAM=1g -XX:MaxRAMPercentage=70.0` | 718 | `MaxRAMPercentage` takes effect in the larger case |
| `-XX:MaxRAM=64m -XX:MinRAMPercentage=75.0 -Xmx16m` | 16 | Explicit `-Xmx` beats automatic result |

**Why use MiB instead of MB?** The `64m` flag and dividing by `1024×1024` match how the JVM expresses binary units. State the unit clearly to avoid confusing "decimal 64 MB" with "64 MiB". `-XshowSettings:vm` output may use the `M` symbol; the table above reports in MiB from the program.

**Meaning of `Runtime.maxMemory()`:** this is the **maximum amount of memory the JVM will attempt to use for the heap**, distinct from `Runtime.totalMemory()` (heap currently allocated/committed) and `Runtime.freeMemory()` (free portion within currently allocated heap). Do not assume every container is actively using that entire number.

## 13. A Way to Automate QA Scenarios on a Development Machine

If you do not want to hardcode exact numeric results into a test script, you can compare cases **relationally**.

After compiling `HeapSizingProbe.java`, you can run:

```bash
java -XX:MaxRAM=64m HeapSizingProbe
java -XX:MaxRAM=64m -XX:MinRAMPercentage=75.0 HeapSizingProbe
java -XX:MaxRAM=1g HeapSizingProbe
java -XX:MaxRAM=1g -XX:MinRAMPercentage=75.0 HeapSizingProbe
```

**Relationships to verify on the HotSpot build in use:**

- At a 64 MiB basis, changing `MinRAMPercentage=50` to `75` can **increase** max heap; this is the small-memory branch.
- At a 1 GiB basis, changing `MinRAMPercentage` may **not change** max heap.
- If `-Xmx` is set, the max heap result reflects the explicit `-Xmx`.
- Numbers **do not necessarily share identical rounding** across every GC/JDK.

If running on Windows/PowerShell, each line above is a **single command** and runs normally. The multi-line examples using `\` in earlier sections use Bash syntax, not PowerShell.

In CI, avoid writing tests like "all future JVMs must return exactly 48 MiB" unless the product pins HotSpot version, GC, and configuration. Tests should combine **meaningful application conditions** (successful startup, proper budget, latency, and staying within memory limits) with a few assertions on supported flag configurations.

## 14. Diagnostics via `-XshowSettings:vm` and `PrintFlagsFinal`

Before changing production flags, measure the actual configuration:

```bash
java -XshowSettings:vm -version
```

The `VM settings` section may report:

```text
Max. Heap Size (Estimated): ...
```

If `-Xmx` is set, output may say `Max. Heap Size` without `Estimated`. Whether the word `Estimated` appears is not a stable API for production software to parse; this is a **human-readable diagnostic**.

You can inspect HotSpot flags:

```bash
java -XX:+PrintFlagsFinal -version
```

In the output, look for these names:

```text
MinRAMPercentage
MaxRAMPercentage
InitialRAMPercentage
MaxRAM
MaxHeapSize
InitialHeapSize
UseContainerSupport
```

**Note:** `UseContainerSupport` may not appear or be supported on non-Linux JVMs or incompatible implementations. `-XX:+PrintFlagsFinal` displays **flag values and origins** (default, command line, ergonomic…), not replacing runtime memory usage monitoring.

Inside a Linux container with a supported HotSpot:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=debug -version
```

These commands show the container memory limit, cgroup provider, and why the JVM did or did not detect limits. Cross-check them with `MaxRAM`, `-Xmx`, and `HeapSizingProbe` output.

**Do not rely solely on a one-off `docker stats` snapshot**: that is current usage, not a substitute for configured max heap. Nor rely solely on `Runtime.maxMemory()` to learn the cgroup limit.

## 15. Relationship with Kubernetes Memory Request/Limit

Example configuration for a Java container:

```yaml
resources:
  requests:
    memory: "128Mi"
    cpu: "250m"
  limits:
    memory: "256Mi"
    cpu: "1"
```

This is a **manifest snippet** to place inside an appropriate Pod/Deployment structure.

- `requests.memory = 128Mi`: used by the scheduler for Pod placement evaluation, **does not automatically become a 128 MiB memory cap**.
- `limits.memory = 256Mi`: container runtime/kernel can enforce a cgroup memory limit at that value.
- Container-aware Linux HotSpot can pick up the effective memory limit when sizing the heap automatically.
- `MinRAMPercentage` only applies when **small-heap** logic is selected; declaring a small request on a Pod does not mean the JVM will take that branch.
- `MaxRAMPercentage` may apply when the memory/heap basis is larger, yet you should not assign an arbitrarily high percentage of total container memory.

**Very common trap:** a Java app sets `-XX:MaxRAMPercentage=80` with a 256 MiB container limit thinking "the remaining 20% is always enough for native memory". There is no such guarantee; thread counts, direct buffers, metaspace, logging/JIT, and native/JNI vary across workloads.

In very small environments, native overhead can consume a high proportion. Thus, choosing `MinRAMPercentage=75` can be *helpful* if the application needs many Java objects and little native memory, or *harmful* if native overhead is large. Decisions must be grounded in actual measurements.

## 16. Java Heap OOME Differs from Cgroup OOMKill

Two failure modes to identify:

### A. `java.lang.OutOfMemoryError: Java heap space`

This usually means the JVM could not satisfy an allocation in the Java heap due to max heap/GC/workload, even if the container still has off-heap memory.

Investigation signals:

- `Runtime.maxMemory()`, heap usage, and GC pressure.
- Heap dump if appropriate and permissions/memory/disk allow.
- Allocation profile, retained objects, and data growth.
- Check `-Xmx` or `MinRAMPercentage` settings affecting the cap.

Do not merely increase heap to mask a memory leak.

### B. Container OOMKilled

The kernel/cgroup can terminate the process because **total memory charged to the cgroup** exceeded the limit. In Kubernetes, the container may receive status `OOMKilled`, with exit code commonly `137` due to `SIGKILL`.

Investigation:

- Memory limit, RSS/cgroup working set, and kernel events.
- Heap max and committed/used.
- Native memory, thread stacks, metaspace, code cache, direct memory.
- Presence of other processes in the same cgroup and limit changes.

**Increasing `MinRAMPercentage` can make OOMKill more likely** in a small container because the heap is allowed to grow while the native memory budget does not grow with it. Conversely, lowering `MinRAMPercentage` can reduce OOMKill risk while raising GC pressure or Java heap OOME. Therefore, a **workload balance** is required; there is no single optimal percentage for every microservice.

## 17. Native Memory Tracking, Metrics, and Off-Heap Headroom

On a supported JDK, **Native Memory Tracking** can be enabled at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then run `jcmd` against the appropriate PID:

```bash
jcmd <PID> VM.native_memory summary
```

Here `<PID>` is a placeholder to replace with the real PID, not literal Java syntax. This feature requires appropriate access permissions and carries observation overhead; use per operational policy.

**Do not look only at Java heap in dashboards.** NMT categorizes many native/VM allocation regions, yet is not a full replacement for OS RSS/cgroup memory accounting. Combine:

- Java heap used/committed/max.
- GC throughput/pauses and allocation rate.
- Metaspace and code cache.
- Direct memory and thread count/stacks.
- Process/container RSS and `memory.events`.
- Cgroup limit, OOMKill/throttling/events.
- JDK build and garbage collector used.

If you prefer not to use NMT, you can still obtain Java heap metrics via JMX/`MemoryMXBean`/JFR; just understand they **do not reflect total process memory**.

## 18. When Should You Adjust `MinRAMPercentage`?

Situations where adjusting **may be considered**:

- The container is very small and default max heap is too low for the Java objects that must be kept.
- Verified that the app hits `Java heap space` due to a small heap cap, not a memory leak.
- Measured **native memory budget** leaves enough room after raising max heap.
- GC/latency charts show a moderate heap increase reduces GC cost.
- Tested on the **exact JDK/vendor, GC, and cgroup** used in production.
- Monitoring is in place for OOMKill, restart count, startup latency, and footprint.

Situations where you **should not adjust** purely out of habit:

- Config/docs already use an appropriate `-Xmx`.
- The container has a large memory limit, so `MinRAMPercentage` is not the branch deciding max heap.
- The application has no heap size or GC issues.
- You do not know what the actual memory limit is.
- Relying only on a formula "heap = 75% memory limit" without budgeting native memory.
- Running a non-HotSpot JVM or a JDK not guaranteeing the same flags.
- The goal is controlling *minimum heap* or *initial heap* — this is the wrong flag.

**An alternative:** if production requires a clear, predictable max heap, set `-Xmx` from capacity planning rather than relying entirely on percentage heuristics. Still, `-Xmx` does not by itself protect the process from all native-memory OOMs.

## 19. Practical Scenarios: 64 MiB Service and 1 GiB Service

### Scenario A: Very Small Footprint

A minimal application running in an effective ~64 MiB container without `-Xmx`.

According to the **simulated sizing** experiment `-XX:MaxRAM=64m` on JDK 24:

```text
MinRAMPercentage=50 -> max heap 32 MiB
MinRAMPercentage=75 -> max heap 48 MiB
```

Raising the percentage to 75 allows the app to hold more Java objects before hitting the heap cap, yet the remaining memory on paper is only about 16 MiB **before** subtracting non-trivial native components. This may be an **unsuitable** configuration for a real Java application.

**Do not conclude** that `75%` is a default recommendation for 64 MiB containers; the test only illustrates **flag behavior**. Some JVM applications may not even start reliably within such a tight memory budget.

### Scenario B: 1 GiB Service

A service with roughly 1 GiB memory basis for heap calculation.

According to the `-XX:MaxRAM=1g` experiment:

```text
Default                   -> max heap 256 MiB
MinRAMPercentage=75.0     -> max heap 256 MiB
MaxRAMPercentage=70.0     -> max heap 718 MiB (aligned)
```

Here raising `MinRAMPercentage` has no effect on max heap. If you want to tune the percentage in this case, `MaxRAMPercentage` is the flag to consider. Even so, do not pick 70% just to have a larger heap; factor in native memory and application load.

### Scenario C: `-Xmx` Already Set

```text
MaxRAM=64m, MinRAMPercentage=75, -Xmx16m
  -> observed max heap: 16 MiB
```

What needs adjusting if you truly want to change max heap is **`-Xmx`**. Do not raise `MinRAMPercentage` expecting to override an explicitly configured max heap limit.

## 20. Caveats on Reproducibility Across JVMs

The observations 32/48/16/256/718 MiB belong to a specific test configuration on **HotSpot JDK 24.0.2**. Not every Java VM implementation uses HotSpot or supports the same `-XX` flag set.

Results can be affected by:

1. JDK version and build, including container awareness backports.
2. Garbage collector and minimum heap/alignment limits.
3. Operating system, CPU architecture, and page size.
4. Cgroup memory limit, ancestor cgroup, and host info visible to the VM.
5. `-Xms`, `-Xmx`, `MaxRAM`, `MaxHeapSize`, and other GC options.
6. Memory RAM used as basis differing from `docker stats` results.
7. Vendor builds or deployed runtime images that may be customized.

**Proper test design:** pin JDK/GC/flags when an exact expected number is needed; also run integration tests inside containers with real resource limits. When simply studying the mechanism, verify **relationships** across scenarios to avoid turning specific rounding numbers into a "Java SE contract".

## 21. Common Misconceptions

| Misconception | Reality | How to handle |
| --- | --- | --- |
| "`MinRAMPercentage` sets the minimum heap." | It affects **maximum heap for small heaps** | For initial heap, check `-Xms`/`InitialRAMPercentage` |
| "Setting `MinRAMPercentage=75` means the heap always occupies 75% of RAM." | Used in sizing; not usage or reservation | Check `Runtime.maxMemory` and committed/used separately |
| "In a 1 GiB container, `MinRAMPercentage=75` gives 768 MiB max heap." | The small-heap branch usually does not apply | Check `MaxRAMPercentage` or `-Xmx` |
| "Any container under exactly 125 MB uses `MinRAMPercentage`." | "~125 MB" describes small heap, not an exact cgroup switch | Measure actual max heap on the current JDK |
| "`MaxRAMPercentage=70` always gives 70% even in 64 MiB environments." | Small-heap branch may choose `MinRAMPercentage` | Test both flags in low-RAM cases |
| "`MinRAMPercentage` adds to `MaxRAMPercentage`." | Two ergonomics branches, percentages do not add | Verify flags and selected heap size |
| "`-Xmx` is small, so raising `MinRAMPercentage` will override `-Xmx`." | Explicit `-Xmx` configuration decides max heap | Change `-Xmx` if policy permits |
| "`-XX:MaxRAM=64m` is identical to Docker `memory=64m`." | `MaxRAM` is a VM sizing basis, not a cgroup limit | To test a real container, run Docker `--memory` |
| "`Runtime.maxMemory` is RAM currently used." | It reports max Java heap | Use heap used/committed and RSS metrics |
| "Container limit 128Mi, `-Xmx128m` is definitely safe." | Native/stack/metaspace still consume RAM | Reserve native overhead and test OOMKill |
| "`-Xms` equals `MinRAMPercentage`." | `-Xms` is initial heap, `MinRAMPercentage` affects small max heap | Distinguish initial/max/used |
| "Should raise `MinRAMPercentage` to 90% for every microservice." | Risks starving native memory and causing OOMKill | Capacity planning, measure GC/latency/RSS |
| "Kubernetes memory request is a hard memory limit." | Request aids scheduling; limit enforces kernel constraint | Read actual resource spec/cgroup |
| "Java 10 flags are obsolete, must use old ratio fractions." | Percentage flags are still used by current HotSpot docs | Use supported APIs/flags |
| "Seeing `Java heap space` means a kernel OOMKill definitely occurred." | These are two distinct failure mechanisms | Diagnose heap OOME vs. cgroup kill |
| "Changing one flag guarantees good JVM performance." | Performance depends on workload, GC, and native memory | Run benchmarks and check production metrics |
| "`PrintFlagsFinal` shows total process RSS." | It shows flags/config, not an RSS counter | Use OS/cgroup metrics/NMT |

## 22. Self-Check Exercises

### Exercise 1: Interpreting a Flag

```bash
java -XX:MinRAMPercentage=75 -jar app.jar
```

**Question:** Does this flag guarantee the JVM sets `-Xms` to 75% of RAM?

**Answer:** **No**. It participates in choosing **maximum heap for small-heap situations**, not setting initial heap or minimum heap. If you want to set initial heap explicitly, use `-Xms`.

### Exercise 2: Low-Memory Model

On a specific HotSpot, `-XX:MaxRAM=64m` with default `MinRAMPercentage` gives a max heap around 32 MiB. When using `-XX:MinRAMPercentage=75`, what is expected?

**Answer:** Max heap can increase to around **48 MiB** in the tested JDK 24 scenario. However, **do not** generalize that every JVM and 64 MiB container is safe with that configuration.

### Exercise 3: Larger-Memory Model

With `-XX:MaxRAM=1g`, does raising `MinRAMPercentage` from 50 to 75 on JDK 24 raise max heap from 256 to 768 MiB?

**Answer:** **No**. The measured result is **256 MiB** in both cases. In the normal branch, `MaxRAMPercentage` plays the primary role.

### Exercise 4: Case with `-Xmx` Already Set

```bash
java -XX:MaxRAM=64m \
     -XX:MinRAMPercentage=75 \
     -Xmx16m HeapSizingProbe
```

**Question:** What is the measured maximum heap?

**Answer:** **16 MiB** on the tested HotSpot, because `-Xmx16m` sets max heap explicitly. `MinRAMPercentage` must not be interpreted as a mandatory floor overriding `-Xmx`.

### Exercise 5: Container Memory Error

A pod has a 128 MiB limit. The application raises `MinRAMPercentage`, making maximum heap larger, and then gets `OOMKilled`. How can this be explained?

**Answer:** The heap is allowed to expand and take more of the budget while native memory, stacks, metaspace, and buffers still need RAM. When total memory exceeds the cgroup limit, the kernel can kill the process. Check heap used, native/RSS, memory events, and limits; do not look only at `-Xmx`.

### Exercise 6: Understanding `MaxRAM`

```bash
java -XX:MaxRAM=64m -XshowSettings:vm -version
```

**Question:** Does this command set a 64 MiB memory limit for the entire process like Docker `--memory=64m`?

**Answer:** **No**. It changes HotSpot's heap ergonomics calculation basis. A Docker memory limit is a kernel/cgroup limit applied to the process/container.

### Exercise 7: Comparing Two Different Numbers

An application reports `Runtime.maxMemory() = 48 MiB`, while the container dashboard reports 70 MiB RSS usage. Is this necessarily a bug?

**Answer:** **No**. Java heap max differs from total native+heap memory/RSS. RSS can exceed Java heap max because of metaspace, code, stacks, native buffers, and other regions.

## 23. Operational Checklist When Sizing Heap for Small Containers

1. Confirm the **runtime is actually HotSpot** and the JDK version is still updated, rather than relying on guides for old flags.
2. Record version/vendor/build, GC, and `-Xms`, `-Xmx`, `MaxRAM`, `MinRAMPercentage`, `MaxRAMPercentage` flags.
3. Confirm the **actual memory limit** of the container/cgroup, rather than inferring from Kubernetes request.
4. If `-Xmx` is absent, observe the max heap chosen by the JVM with `-XshowSettings:vm` and `Runtime.maxMemory()`.
5. If the memory basis is small, understand that `MinRAMPercentage` **affects max heap**, not minimum heap.
6. Do not treat "small heap ~125 MB" as an **exact 125 MB container RAM** switch.
7. Verify whether changing `MaxRAMPercentage` actually affects the case under consideration.
8. When `-Xmx` is set, do not expect raising a percentage to override that cap automatically.
9. Estimate native overhead: metaspace, code cache, threads, direct buffers, GC, and other components.
10. Distinguish `java.lang.OutOfMemoryError` from kernel/container `OOMKilled`.
11. Measure heap used/committed/max alongside RSS/cgroup usage, GC pressure, startup latency, and restarts.
12. Test several values on the **exact JDK image** and real cgroup runtime, not just on a laptop.
13. If changing Java version or collector, re-measure because sizing/rounding/providers may differ.
14. Do not pick a high percentage solely from multiplication: guarantee a memory budget for native memory.
15. Clarify the objective: **reducing Java heap OOME**, **reducing GC pressure**, **reducing RSS/OOMKill**, or **maintaining latency**, since they may need different solutions.
16. Prefer explainable, tested configurations over optimization tricks from old JDKs.

## Conclusion

`-XX:MinRAMPercentage` is a **still-current HotSpot option** used in **calculating *maximum Java heap* under low-memory/small-heap conditions**, not a percentage guaranteeing **minimum heap**. Java launcher documentation describes a small heap as roughly **125 MB** and defaults `MinRAMPercentage=50%`. In larger environments, `MaxRAMPercentage` (default 25%) typically governs max heap.

Practical testing with `-XX:MaxRAM=64m` on JDK 24 shows that changing `MinRAMPercentage` from 50 to 75 can move max heap from **32 MiB to 48 MiB**, whereas changing that flag with `MaxRAM=1g` leaves the **256 MiB** result unchanged. When `-Xmx` is set, that explicit limit still dictates the maximum heap size.

In small containers, **choosing heap size must account for off-heap memory and the cgroup limit**. The right practice is to inspect what RAM the JVM detects, measure actual max heap, monitor RSS/GC/OOMKill, and test on the exact deployment environment rather than guessing from the name `MinRAMPercentage` or a single percentage multiplication.

## Official and Current References

- [Oracle Java SE 25 — `java` launcher, `-XX:MinRAMPercentage`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): small heap contract ~125 MB, default 50%, affects **maximum heap** rather than minimum heap.
- [Oracle Java SE 25 — `MaxRAMPercentage`, `InitialRAMPercentage`, `-XX:MaxRAM`, `-Xmx`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): sizing scope, default percentages, and explicit heap configuration.
- [OpenJDK — `java` launcher manual (current source)](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): description of maintained HotSpot/launcher options.
- [Oracle Java SE 25 — `-XX:-UseContainerSupport` and `-Xlog:os+container`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): detecting memory/CPU limits in Linux containers.
- [Java SE 25 API — `Runtime.maxMemory()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#maxMemory()): distinguishing maximum heap memory from committed/free info.
- [Java SE 25 API — `MemoryUsage`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): init, used, committed, and max values.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): distinguishing memory request, limit, and container limit enforcement rules.
- [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): observing native memory outside the Java heap.