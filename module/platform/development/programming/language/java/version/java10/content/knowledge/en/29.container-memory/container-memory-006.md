# Interaction Between Percentage Settings and `-Xms` / `-Xmx` in Java Container Memory (Java 10+)

## 1. Goal and Core Answer

Inside a Java container, HotSpot has two groups of options for sizing the **Java heap**:

- **By explicit byte size:** `-Xms` sets initial/minimum heap; `-Xmx` sets maximum heap.
- **By percentage of the JVM's memory basis:** `-XX:InitialRAMPercentage` sets initial heap when initial size is unspecified; `-XX:MaxRAMPercentage` sizes maximum heap when maximum size is unspecified; `-XX:MinRAMPercentage` sizes **maximum heap under very low memory**.

**Precedence rule:** if `-Xms` is already present, that initial/minimum value **is not recalculated** from `InitialRAMPercentage`. If `-Xmx` is already present, maximum heap **is not recalculated** from `MaxRAMPercentage`. Both ends are decided **independently**, so you can combine `-Xms256m` with `MaxRAMPercentage=70`, or `InitialRAMPercentage=10` with `-Xmx768m`.

For example, if the JVM uses 1 GiB as its calculation basis, running:

~~~bash
java -Xms256m -XX:MaxRAMPercentage=70 -jar app.jar
~~~

gives an initial heap of **256 MiB** and a target maximum heap around **716.8 MiB** (subject to rounding and ergonomic constraints). Adding `-Xmx640m` makes the maximum **640 MiB**, not 716.8 MiB.

**Important warning for current Java:** In **JDK 26**, Oracle/HotSpot changed the **default value of `InitialRAMPercentage` from 1.5625 to 0**. When initial heap is unconfigured, the JVM uses sizing based on `MinHeapSize` and ergonomics rather than defaulting to 1/64 of the memory basis. Guides for Java 17/21/24 stating that **the default is always 1.5625%** no longer hold for JDK 26.

Additionally, **heap does not equal total container memory**. The JVM also consumes metaspace, thread stacks, JIT code cache, off-heap/direct buffers, JNI, and GC/native memory. Never set max heap to 100% of the cgroup limit and assume the application cannot be OOMKilled.

## 2. Memory Basis: Percentage of What Memory?

HotSpot has supported container resource awareness since **Java 10**. When running on supported Linux/cgroups with `-XX:+UseContainerSupport` active (usually enabled by default), the JVM can use the **cgroup memory limit** as the basis for heap sizing decisions, instead of assuming all node RAM belongs to the container.

Example:

~~~text
Node physical RAM:            32 GiB
Container memory limit:        1 GiB
Memory basis JVM detects:      1 GiB
MaxRAMPercentage=70
Target heap max:               ~716.8 MiB
~~~

This is an **illustrative example**, not a measurement from a specific Pod. The actual memory basis can be affected by physical RAM, parent cgroup limits, cgroup version, flags like `-XX:MaxRAM`, and the HotSpot build's container detection capabilities.

### Requests and Limits in Kubernetes

~~~yaml
resources:
  requests:
    memory: "512Mi"
  limits:
    memory: "1Gi"
~~~

- **Memory request 512 MiB** participates in scheduling/QoS; it is **not** a hard upper limit for the JVM heap.
- **Memory limit 1 GiB** is the limit enforced by the container runtime/kernel via cgroups on Linux; it generally determines the sizing basis when HotSpot detects the limit properly.
- If there is **no memory limit**, the JVM may fall back to other available/physical memory, rather than automatically using `requests.memory` as a ceiling.
- A Pod may contain multiple containers; individual container limits must not be confused with total node RAM.

**Do not multiply `MaxRAMPercentage × requests.memory`** to predict the heap without inspecting cgroups and what the JVM actually sees.

### Cgroups v2

In a Linux container using cgroups v2, you can read:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

`memory.max` is the hard memory limit, or `max` when that cgroup sets no limit. `memory.current` is the usage accounted to the cgroup by the kernel. `memory.events` helps track memory pressure/OOM events via **counter deltas**.

These paths apply only inside compatible Linux containers/namespaces. If `memory.max=max`, other limits may still exist from a **parent cgroup**, node contention, or Kubernetes policy. Do not infer the JVM can use infinite RAM.

## 3. What Do `-Xms` and `-Xmx` Actually Set?

### `-Xms<size>`

~~~bash
java -Xms256m -jar app.jar
~~~

In HotSpot, `-Xms` sets the **initial and minimum Java heap size**. It does not mean all 256 MiB hold live Java objects at startup. Reservation, commit, touching physical pages, and RSS measurements can vary by collector, platform, and flags.

### `-Xmx<size>`

~~~bash
java -Xmx768m -jar app.jar
~~~

`-Xmx` sets the **maximum heap size** (equivalent to `-XX:MaxHeapSize` in HotSpot). This is **not** an upper bound on total RSS or cgroup memory usage.

Both endpoints can be set together:

~~~bash
java -Xms256m -Xmx768m -jar app.jar
~~~

With this configuration, the heap can expand with workload and GC between minimum/initial and max. Setting `-Xms768m -Xmx768m` makes the JVM start with initial equal to maximum, which can avoid heap expansion but increases startup work/footprint.

**There is no rule that "every container service must use `-Xms=-Xmx`".** It depends on workload, memory pressure, and startup requirements.

### Invalid Min/Max Relationship

~~~bash
java -Xms768m -Xmx512m -jar app.jar
~~~

Initial exceeds maximum, so the configuration is invalid. Percentage options must also be evaluated so effective initial is **not greater than** effective maximum.

## 4. Two Main Percentages: `InitialRAMPercentage` and `MaxRAMPercentage`

### `-XX:InitialRAMPercentage=P`

When initial heap is not set via `-Xms` or `-XX:InitialHeapSize`, this flag proposes initial heap based on **P% of the memory basis**, before HotSpot adjustments.

~~~bash
java -XX:InitialRAMPercentage=10 -jar app.jar
~~~

With a 1 GiB memory basis, the draft number is **102.4 MiB**. The effective result may differ due to minimum heap, GC region/page alignment, and JVM ergonomics.

**Initial is not maximum**: `InitialRAMPercentage=10` does not stop the heap from growing up to `-Xmx` or the max chosen by `MaxRAMPercentage`.

### `-XX:MaxRAMPercentage=P`

When max is not set via `-Xmx`/`MaxHeapSize`, this flag uses P% of the memory basis to size maximum heap.

~~~bash
java -XX:MaxRAMPercentage=70 -jar app.jar
~~~

With a 1 GiB memory basis, target maximum is roughly **716.8 MiB** before VM sizing details. It does not guarantee consuming all 716.8 MiB, does not pre-allocate all RAM, and does not directly set a cgroup memory limit.

### Configuring Both Simultaneously

~~~bash
java -XX:InitialRAMPercentage=15 -XX:MaxRAMPercentage=70 -jar app.jar
~~~

Meaning: initial around 15%, max around 70% of the memory basis if no explicit sizing intervenes. Actual values must be read back from the JVM. You can set **one percentage** without setting the other.

## 5. Precedence Table and Key Interactions

Suppose HotSpot determines a **1024 MiB** memory basis, and the following sizes are **targets** before rounding when not explicitly overridden:

| Configuration | Initial heap | Maximum heap |
| --- | --- | --- |
| `InitialRAMPercentage=10 MaxRAMPercentage=70` | ~102.4 MiB | ~716.8 MiB |
| `-Xms256m MaxRAMPercentage=70` | **256 MiB** | ~716.8 MiB |
| `InitialRAMPercentage=10 -Xmx768m` | ~102.4 MiB | **768 MiB** |
| `-Xms256m -Xmx768m` | **256 MiB** | **768 MiB** |
| `InitialRAMPercentage=50 MaxRAMPercentage=90 -Xms256m -Xmx768m` | **256 MiB** | **768 MiB** |
| `-Xms192m MaxRAMPercentage=50 InitialRAMPercentage=50` | **192 MiB** | ~512 MiB |
| `-Xmx384m InitialRAMPercentage=12.5 MaxRAMPercentage=75` | ~128 MiB | **384 MiB** |

**There is no general rule like "take the larger of the two flags".** Explicit flags on the initial side decide initial; explicit flags on the maximum side decide max. A percentage flag may still appear in `PrintFlagsFinal` yet **not determine the effective heap size** on an end that has an explicit byte size.

If both `-Xmx` and `-XX:MaxHeapSize` are passed with different numbers, treat that as a confusing operational configuration to eliminate. Two ways of setting the same max heap are not two independent sources that add together. Similarly, `-Xms` and `-XX:InitialHeapSize` have an appearance-order relationship as described in Java launcher docs; it is best to specify **one clear configuration source** for each end.

### Still Must Check `initial ≤ max`

~~~bash
java -XX:InitialRAMPercentage=80 -Xmx256m -jar app.jar
~~~

With a 1 GiB memory basis, draft initial is 819.2 MiB, exceeding `-Xmx` 256 MiB. Do not rely on the VM silently fixing every bad combination. Inspect flags and startup output; this configuration is **not a sensible setup**.

## 6. `MinRAMPercentage`: Not `-Xms`

The name `MinRAMPercentage` is easily mistaken for "minimum RAM granted to the heap". **According to the Oracle Java launcher, `MinRAMPercentage` adjusts *maximum heap sizing* in low-memory environments**, typically around **125 MB** per HotSpot ergonomics thresholds.

Example:

~~~bash
java -XX:MinRAMPercentage=50 -XX:MaxRAMPercentage=25 -jar app.jar
~~~

If the memory basis is very small, maximum heap may be sized at **50%** instead of 25%. Therefore, multiplying memory limit × `MaxRAMPercentage` does not always yield max heap on small configurations.

**Comparing the three percentages:**

| Flag | Heap part the flag relates to | Notes |
| --- | --- | --- |
| `InitialRAMPercentage` | **Initial heap** | Used when initial is not explicit |
| `MaxRAMPercentage` | **Maximum heap** | Used for normal sizing when max is not explicit |
| `MinRAMPercentage` | **Maximum heap for small-memory environments** | **Not** minimum heap; usually applies in low-RAM regions |

### Defaults and JDK 26 Change

| Flag | JDK 24/25 (HotSpot) | JDK 26 (HotSpot) |
| --- | --- | --- |
| `MaxRAMPercentage` | 25% | 25% |
| `MinRAMPercentage` | 50% for small heaps | 50% for small heaps |
| `InitialRAMPercentage` | 1.5625% | **0**, no longer defaults to 1.5625% |

**Oracle JDK 26 release notes, JDK-8371986:** when the user does not specify initial heap via `-Xms` or `-XX:InitialHeapSize`, HotSpot **no longer defaults to 1/64 of system memory**. Default initial moves to `MinHeapSize` as determined by JVM ergonomics, reducing heap initialization work and startup time on machines with lots of RAM.

You can still **explicitly pass `-XX:InitialRAMPercentage=1.5625`** if you want to reproduce that percentage behavior, or set `-Xms` if you need an exact byte count. **Do not use JDK 24 defaults to explain JDK 26 defaults.**

## 7. Verifying Five Scenarios on JDK 24

To proactively test the rules on a dev machine without containers, the lab uses:

~~~text
-XX:MaxRAM=1024m
~~~

This flag changes the **JVM's memory sizing basis**; it **does not create a 1 GiB cgroup** and sets no hard RAM limit in the Linux kernel.

**Actually tested on OpenJDK 24.0.2, HotSpot G1:** the scenarios below produced:

| Lab | Flags | Observed initial | Observed maximum |
| --- | --- | --- | --- |
| A | `MaxRAM=1024m InitialRAMPercentage=12.5 MaxRAMPercentage=50` | 128 MiB | 512 MiB |
| B | `MaxRAM=1024m InitialRAMPercentage=50 MaxRAMPercentage=75 -Xms192m -Xmx384m` | **192 MiB** | **384 MiB** |
| C | `MaxRAM=1024m InitialRAMPercentage=50 MaxRAMPercentage=50 -Xms192m` | **192 MiB** | 512 MiB |
| D | `MaxRAM=1024m InitialRAMPercentage=12.5 MaxRAMPercentage=75 -Xmx384m` | 128 MiB | **384 MiB** |
| E | `MaxRAM=64m MinRAMPercentage=50 MaxRAMPercentage=25` | 8 MiB | **32 MiB** |

In **B**, although 50/75 percentages might suggest 512/768 MiB, the explicit pair `-Xms192m -Xmx384m` still determines **192/384 MiB**.

In **C**, only initial is overridden by `-Xms`; max remains 50% of 1024 MiB.

In **D**, only maximum is overridden by `-Xmx`; initial remains 12.5% of 1024 MiB.

In **E**, the small memory basis causes `MinRAMPercentage` to be considered for maximum sizing. **The 8 MiB initial is merely a result of JDK 24/G1 in this test**, not guaranteed for JDK 26 defaults.

**Do not treat these lab numbers as a mandatory table across all JDKs/collectors/OSes**; VM-specific rounding/minimums apply.

## 8. Complete Java Program to Print Effective Sizes

Save file **`HeapPrecedenceDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapPrecedenceDemo {

    private static long mib(long bytes) {
        return bytes / (1024L * 1024L);
    }

    public static void main(String[] args) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();

        Runtime runtime = Runtime.getRuntime();

        System.out.println("heapInitMiB="
                + mib(heap.getInit()));
        System.out.println("heapMaxMiB="
                + mib(heap.getMax()));
        System.out.println("runtimeMaxMiB="
                + mib(runtime.maxMemory()));
        System.out.println("initNotAboveMax="
                + (heap.getInit() <= heap.getMax()));
    }
}
~~~

This is a **complete runnable program on JDK 17+**, using only Java APIs that existed prior to Java 10.

Compile:

~~~bash
javac HeapPrecedenceDemo.java
~~~

### Lab A — Percentages Only

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=1024m -XX:InitialRAMPercentage=12.5 -XX:MaxRAMPercentage=50 HeapPrecedenceDemo
~~~

**Actual JDK 24.0.2 `stdout`:**

~~~text
heapInitMiB=128
heapMaxMiB=512
runtimeMaxMiB=512
initNotAboveMax=true
~~~

### Lab B — `-Xms` and `-Xmx` Pair Wins

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=1024m -XX:InitialRAMPercentage=50 -XX:MaxRAMPercentage=75 -Xms192m -Xmx384m HeapPrecedenceDemo
~~~

**`stdout`:**

~~~text
heapInitMiB=192
heapMaxMiB=384
runtimeMaxMiB=384
initNotAboveMax=true
~~~

### Lab C — Explicit Initial, Percentage Maximum

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=1024m -XX:InitialRAMPercentage=50 -XX:MaxRAMPercentage=50 -Xms192m HeapPrecedenceDemo
~~~

**`stdout`:**

~~~text
heapInitMiB=192
heapMaxMiB=512
runtimeMaxMiB=512
initNotAboveMax=true
~~~

### Lab D — Percentage Initial, Explicit Maximum

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=1024m -XX:InitialRAMPercentage=12.5 -XX:MaxRAMPercentage=75 -Xmx384m HeapPrecedenceDemo
~~~

**`stdout`:**

~~~text
heapInitMiB=128
heapMaxMiB=384
runtimeMaxMiB=384
initNotAboveMax=true
~~~

### Lab E — Very Low Memory

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=64m -XX:MinRAMPercentage=50 -XX:MaxRAMPercentage=25 HeapPrecedenceDemo
~~~

**`stdout`:**

~~~text
heapInitMiB=8
heapMaxMiB=32
runtimeMaxMiB=32
initNotAboveMax=true
~~~

**Output explanation:**

- `heapInitMiB` reads from `MemoryMXBean.getHeapMemoryUsage().getInit()`: initial heap reported by the JVM.
- `heapMaxMiB` reads `getMax()`: managed maximum heap.
- `runtimeMaxMiB` uses `Runtime.maxMemory()`: heap limit observable by the application.
- `initNotAboveMax=true`: the initial ≤ max relation holds in the test scenarios.

**Pitfall to avoid:** these numbers are **memory sizing** results, not real Linux cgroup measurements. To test `OOMKilled` behavior, you must run inside a real memory-limited Linux container and observe kernel/cgroup metrics. The percentages in the lab are inputs, **not direct measurements of %RAM on the test machine**.

## 9. Checking Effective JVM Flags Instead of Only Reading Manifests

### `-XX:+PrintFlagsFinal`

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

To view the relevant flags after setting them:

~~~bash
java -Xms192m -Xmx384m -XX:InitialRAMPercentage=50 -XX:MaxRAMPercentage=75 -XX:+PrintFlagsFinal -version
~~~

Look for:

- `InitialHeapSize`.
- `MinHeapSize`.
- `MaxHeapSize`.
- `InitialRAMPercentage`.
- `MaxRAMPercentage`.
- `MinRAMPercentage`.

In the lab, with the explicit pair, HotSpot prints **`InitialHeapSize=201326592`** and **`MaxHeapSize=402653184`** (bytes), i.e. **192 MiB** and **384 MiB**. The percentage flags still display 50 and 75 yet **do not determine the heap values at the two explicitly set endpoints**.

On Linux/macOS:

~~~bash
java -XX:+PrintFlagsFinal -version | grep -E 'InitialHeapSize|MinHeapSize|MaxHeapSize|InitialRAMPercentage|MaxRAMPercentage|MinRAMPercentage'
~~~

On Windows PowerShell:

~~~text
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String "InitialHeapSize|MinHeapSize|MaxHeapSize|InitialRAMPercentage|MaxRAMPercentage|MinRAMPercentage"
~~~

**Be careful:** `java -version` normally writes to stderr; that does not mean the JVM failed. When using PowerShell with strict stderr handling, check the process exit code rather than treating every launcher stderr line as a Java exception.

### `-XshowSettings` and Container Logs

~~~bash
java -XshowSettings:vm -version
~~~

Displays useful VM settings. Inside a Linux container:

~~~bash
java -XshowSettings:system -version
java '-Xlog:os+container=trace' -version
~~~

`-XshowSettings:system` shows host/container info on **Linux**, while the `os+container` tag lets you analyze HotSpot's container detection process. Do not take the output of a program run on Windows and call it the Pod's Linux cgroup limit.

## 10. Heap Init, Max, Committed, Used, and RSS Are Different Numbers

Inspectable via `MemoryUsage`:

- **init**: initial size reported by the JVM.
- **max**: heap limit reported by the VM.
- **committed**: heap memory committed by the JVM under JVM semantics.
- **used**: space occupied by heap objects per JVM measurement.
- **RSS/cgroup `memory.current`**: OS/kernel memory accounted for the process/cgroup, including regions **beyond just the Java heap**.

Example:

~~~java
MemoryUsage usage =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.println(usage.getInit());
System.out.println(usage.getUsed());
System.out.println(usage.getCommitted());
System.out.println(usage.getMax());
~~~

This is an **illustrative code snippet inside a method**. There is no fixed stdout because heap usage depends on runtime, allocation, and GC.

**Do not confuse:**

- `Runtime.totalMemory()`: memory currently allocated by the JVM for heap capacity per runtime; does not necessarily equal max.
- `Runtime.freeMemory()`: free bytes inside current heap capacity; **not** free RAM in the cgroup.
- `Runtime.maxMemory()`: heap max; **not** cgroup `memory.max`.
- NMT `reserved`: virtual address space reservation; **not** committed RAM pages or RSS.

## 11. Why Can `MaxRAMPercentage=100` Cause `OOMKilled`?

A Java process uses multiple types of memory:

~~~text
Container memory limit
    |
    +-- Java heap (bounded by Xmx)
    +-- Metaspace + class metadata
    +-- JIT compiled code cache
    +-- Thread stacks, thread structures
    +-- DirectByteBuffer / mapped buffers
    +-- GC bookkeeping, JNI/native allocations
    +-- Other charges per cgroup mechanism
~~~

If max heap is near 100% of the memory limit, the remainder is **insufficient** for native overhead when the application peaks. Therefore, the container can be killed by the kernel without a clear Java heap `OutOfMemoryError`.

Rough example:

~~~text
Container limit           : 1,024 MiB
-Xmx                      :   900 MiB
Heap used                 :   740 MiB
Off-heap items            :   350 MiB
Illustrative total        : 1,090 MiB
~~~

This is a **hypothetical model**, not an exact RSS sum; however, it shows why **even with heap below `Xmx`, a container can still be OOMKilled**.

### Choosing Heap Percentage Based on a Budget

A provisioning formula:

\[
\text{heap budget} \le \text{container limit} -
\text{nonheap peak} - \text{safety margin}
\]

For example, memory limit **1024 MiB**, expected nonheap **256 MiB**, safety margin **64 MiB**:

~~~text
Heap budget = 1024 - 256 - 64 = 704 MiB
704 / 1024 ≈ 68.75%
~~~

You can test a `MaxRAMPercentage` near 68% in this situation, then **measure**. This is **not a fixed 68% recommendation for every application**; the right level depends on thread count, direct buffers, metaspace, collector, and workload.

Do not treat "75%" as an unchecked standard. Some services need 50% or lower; others may suit a higher percentage if off-heap memory groups are controlled and thoroughly measured.

## 12. Large `-Xms`, `-Xms=-Xmx`, and `AlwaysPreTouch`

**Large `-Xms`** can reduce heap expansions as workload grows, yet can cause the JVM to prepare/commit large amounts of heap memory early.

If configured:

~~~bash
java -Xms768m -Xmx768m -XX:+AlwaysPreTouch -jar app.jar
~~~

then `AlwaysPreTouch` causes the JVM to pre-touch committed heap pages per HotSpot behavior, which can make startup costly and resident memory appear earlier. For Pods with tight memory limits, this can raise memory pressure risk right at startup.

**Do not claim `-Xms768m` automatically equals RSS=768 MiB right at the start.** Virtual reservation, commit, physical page touching, and GC differ.

### When Is `-Xms=-Xmx` Helpful?

It may fit if:

- The application is long-lived with a large, stable working set.
- You have verified enough RAM exists for both heap and native memory.
- You want to limit heap expansion operations and have measured startup/GC.

It may be unsuitable if:

- The application is short-lived/serverless.
- The memory limit is small.
- Load fluctuates widely and footprint should stay small when idle.
- JDK 26's smaller default initial heap already gives good startup with no reason to force a large heap.

**Decide only after measuring**, not from a generic rule in an old article.

## 13. `MaxRAM` Is Not a Cgroup Limit

The lab uses:

~~~bash
java -XX:MaxRAM=1024m -XX:MaxRAMPercentage=50 HeapPrecedenceDemo
~~~

`MaxRAM` is the **maximum basis used by the JVM to size the heap**. It is not:

- A Docker command setting a memory limit.
- A cgroup file.
- A kernel mechanism enforcing a hard cap.
- An RSS level of the Java process.

To test container OOM, you must set a **real memory limit** through the container runtime/Kubernetes and inspect `memory.max`, `memory.current`, and `memory.events`.

If the Pod limit is 1 GiB while the JVM is forced to `MaxRAM=4g` or given `-Xmx3g`, the Java heap can be sized far beyond the kernel limit. `OOMKilled` risk remains even when the percentage is computed accurately against the **wrong memory basis**.

## 14. Avoiding Duplicate Flags in Dockerfile, Helm, and Environment Variables

Options can come from many places:

- Dockerfile `ENTRYPOINT`/`CMD`.
- Startup shell scripts.
- Helm chart values.
- Kubernetes Deployment YAML.
- `JAVA_TOOL_OPTIONS` environment variable.
- `JDK_JAVA_OPTIONS` environment variable.
- Framework/build tool configurations.

Example of a confusing setup:

~~~text
Kubernetes memory limit   : 1Gi
Helm value                : MaxRAMPercentage=70
Dockerfile ENTRYPOINT     : -Xmx2g
~~~

Someone reading the Helm chart might think maximum heap is ~716.8 MiB; however, `-Xmx2g` sets an explicit byte size and **is not reduced by the 70% percentage**. This is a common cause of mismatch between manifests and the JVM runtime.

**Safe approach:** pick **one source of truth for each JVM sizing option**, keep it aligned with deployment resources, and verify `MaxHeapSize`/`InitialHeapSize` on the actual process after startup. If explicit `-Xmx` is present, do not also pass a percentage "just in case" and treat them as two layers of limits.

## 15. Changing the Memory Limit While the JVM Is Running

When a deployment changes its memory limit from 1 GiB to 2 GiB:

- A **newly started JVM** with `MaxRAMPercentage` can calculate max heap based on the new limit if container awareness detects it properly.
- A **newly started JVM** with `-Xmx768m` still uses 768 MiB max heap unless the flag is updated.
- An **already running JVM** has no universal guarantee that every live cgroup change will cause the JVM to recalculate `-Xmx` or `MaxHeapSize`.

Therefore, after changing memory tiers or upgrading the JDK, perform a **controlled rollout/restart** and verify effective flags. Do not assume editing a manifest automatically updates memory sizing inside all running JVMs.

## 16. Java Heap OOM Differs from Container `OOMKilled`

### Java Heap OOM

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

The JVM can throw this when an object cannot be allocated within the heap. If the process can still execute, Java exceptions/logs/heap dumps may be produced according to settings.

### Container OOMKilled

The Linux kernel can kill the process when the cgroup hits its memory limit and cannot reclaim enough. Kubernetes may report `reason: OOMKilled`, typically with exit code `137`.

**Do not conclude from exit code 137 alone**: `SIGKILL` under other circumstances can yield the same code. Check termination reason, Pod events, cgroup `memory.events`, and timeline.

| Metric | Purpose |
| --- | --- |
| `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Heap object usage |
| `getMax()` / `Runtime.maxMemory()` | Maximum Java heap |
| `MemoryMXBean.getNonHeapMemoryUsage()` | Part of nonheap JVM pools, not all native allocations |
| `memory.current` | Memory charge per cgroup |
| `memory.max` | Cgroup hard limit |
| `memory.events` | Pressure/OOM-related events |
| Process RSS | Resident memory per OS/process |
| `jcmd VM.native_memory` | Certain HotSpot native memory groups when NMT is enabled |

**Low heap used does not mean the process cannot be OOMKilled.**

## 17. Native Memory Tracking to Find Off-Heap Overhead

In HotSpot, enable **Native Memory Tracking (NMT)** at startup if investigation is needed:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then run `jcmd` against an accessible JVM:

~~~bash
jcmd PID VM.native_memory summary
jcmd PID VM.native_memory baseline
jcmd PID VM.native_memory summary.diff
~~~

Replace `PID` with the real process ID. NMT can summarize HotSpot VM internal memory regions such as Class, Thread, Code, GC, and Java Heap virtual/committed reservations.

**Limitations:** NMT does not measure all third-party native library allocations, JNI, or memory charged by the kernel to the cgroup. It incurs overhead and must be enabled at JVM startup; you cannot assume `jcmd` can query full data from a process started without NMT.

**Do not sum NMT `reserved` and call it RSS.** `reserved` is address-space reservation; `committed` and physical resident pages have different definitions.

## 18. Operational Scenarios

### A. One Application in Both 512 MiB and 2 GiB Pods

If `-Xmx512m` is used in every Pod, the 512 MiB container has almost no room left for native memory, while the 2 GiB container may underutilize needed heap.

One option once measurements exist:

~~~bash
java -XX:MaxRAMPercentage=60 -jar app.jar
~~~

A JVM restarted with a different limit can size its heap for the new tier, though **60% still does not guarantee every workload fits native headroom**. Measure the smallest Pod case as well.

### B. Stable Workload Wanting an Explicit Memory Budget

~~~bash
java -Xms256m -Xmx768m -jar app.jar
~~~

With a 1 GiB Pod, you still must prove nonheap peak and safety margin fit within the remaining space. Do not look only at GC performance.

### C. Fast Startup on JDK 26

On JDK 26, default initial heap dropped to `MinHeapSize` per JVM ergonomics when initial sizing is omitted. Do not automatically set `-Xms768m` just because an older-JDK guide said initial heap must be large. Measure startup, RSS, and GC to decide.

### D. Applications with Many Platform Threads or Direct Buffers

Thread stacks, code cache, Metaspace, and direct/off-heap buffers can consume large amounts of memory. Such applications need a **lower `MaxRAMPercentage` or higher memory limit** than applications with mostly heap objects and few threads.

Virtual threads (Java 21+) help with certain I/O-bound workloads, yet do not eliminate all native/off-heap memory and do not create extra RAM budget.

### E. Post-Rollout Incident

If `OOMKilled` occurs after changing JDK/manifest, collect in order:

1. JVM version/build.
2. Memory limits and cgroup files.
3. JVM effective `InitialHeapSize`/`MaxHeapSize`.
4. Heap used/committed/max.
5. Process RSS/cgroup `memory.current`.
6. Thread count, metaspace, direct buffers, NMT if available.
7. GC/OOM events and timing of startup/load spikes.

From that data, decide whether to lower `Xmx`, adjust percentage, reduce native memory, increase container limit, or fix a memory leak.

## 19. Common Misunderstandings

| Misconception | Correction |
| --- | --- |
| "`MaxRAMPercentage` is the Pod's total RAM limit." | It sizes **Java heap max**, not the kernel hard memory cap. |
| "`-Xmx` and `MaxRAMPercentage` add together." | Max heap has one effective value; explicit `Xmx` wins over percentage sizing. |
| "`InitialRAMPercentage` overrides any `-Xms`." | Explicit `-Xms` sets initial/minimum. |
| "Setting only `-Xms` automatically resets `-Xmx`." | The two endpoints are independent; max follows other options. |
| "`MinRAMPercentage` is `-Xms` as a percentage." | It applies to **maximum heap sizing under low memory**. |
| "Default initial is always 1.5625%." | No longer true in **JDK 26**. |
| "`MaxRAMPercentage=100` cannot OOM." | Native/off-heap memory can get the container OOMKilled. |
| "`Xmx=768m` means RSS ≤ 768 MiB." | Heap max does not cap process RSS. |
| "`Runtime.freeMemory` gives the Pod's remaining RAM." | It gives free space within the current Java heap. |
| "`MaxRAM` creates an OS quota." | It sets the JVM's memory sizing basis. |
| "Memory request is the limit used to calculate heap." | Request is not a hard memory limit. |
| "If heap used hasn't hit `Xmx`, OOMKilled cannot happen." | Native memory is still accounted by the cgroup. |
| "Changing Pod limit makes a running JVM automatically raise `Xmx`." | No general guarantee; verify after rollout. |
| "Seeing `InitialRAMPercentage=50` in flags guarantees initial is 50%." | It may have been overridden by explicit `-Xms`. |
| "NMT shows all native allocations from every library." | NMT mainly tracks HotSpot VM internal allocations, with limitations. |
| "`-Xms=-Xmx` always improves startup." | Can increase startup work/footprint; must measure. |

## 20. Self-Check Exercises

### Question 1 — Heap Calculation Basis

Node has 32 GiB RAM, Pod limit is 1 GiB, JVM detects the limit accurately. What target max heap does `MaxRAMPercentage=70` yield?

**Answer:** Around 716.8 MiB before JVM rounding/ergonomics, **not** 70% of 32 GiB.

### Question 2 — Explicit Initial

`-Xms256m -XX:MaxRAMPercentage=70` with a 1 GiB memory basis. Initial and maximum?

**Answer:** Initial 256 MiB, target maximum ~716.8 MiB.

### Question 3 — Explicit Max

`InitialRAMPercentage=10 -Xmx768m` with a 1 GiB basis. Initial/max?

**Answer:** Target initial 102.4 MiB, max 768 MiB.

### Question 4 — Co-occurring Flags

`-Xms192m -Xmx384m -XX:InitialRAMPercentage=50 -XX:MaxRAMPercentage=75`. Effective values per the JDK 24 lab?

**Answer:** Initial 192 MiB, maximum 384 MiB. Explicit sizes are used even though percentage flags still hold values.

### Question 5 — Small-Memory

Does `MinRAMPercentage=50` force initial heap to 50% of RAM?

**Answer:** No. This is a maximum heap sizing flag for low-RAM environments.

### Question 6 — JDK 26 Default

Why can you not claim initial defaults to 1.5625% on Java 26?

**Answer:** JDK-8371986 removed that default value; initial follows `MinHeapSize`/JVM ergonomics if not explicit.

### Question 7 — `MaxRAM`

Does passing `-XX:MaxRAM=1024m` create a 1 GiB Linux memory limit?

**Answer:** No. It changes the JVM's calculation basis, not cgroup configuration.

### Question 8 — `Xms` Larger Than `Xmx`

Is `-Xms768m -Xmx512m` a valid configuration?

**Answer:** No, because initial/minimum > maximum.

### Question 9 — OOMKilled

Heap used is only 540 MiB, `Xmx=768 MiB`, container limit=1GiB, yet it still gets OOMKilled. Why?

**Answer:** Native/off-heap allocations, thread stacks, metaspace, direct buffers, GC memory, and other memory charges can exceed the container limit.

### Question 10 — Practical Inspection

Which API should be read to check the initial and max heap reported by the JVM?

**Answer:** `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage()` then `getInit()` and `getMax()`; `Runtime.maxMemory()` can also be used for max.

### Question 11 — Memory Requests

Kubernetes memory request 512 MiB, limit 1 GiB. Is request a hard max that the JVM is forced to use?

**Answer:** No. Effective limit/cgroup memory is the key constraint when the JVM supports detection.

### Question 12 — `InitialRAMPercentage` and `Xms`

JVM flags print `InitialRAMPercentage=50` yet `InitialHeapSize=201326592`, and the command line has `-Xms192m`. Is there a contradiction?

**Answer:** No. The percentage value does not decide effective initial because explicit `-Xms` is present.

### Question 13 — Changing Memory Limit

Pod changes from 1 GiB to 2 GiB; an old JVM is running `-Xmx768m`. Will it automatically raise max heap to 1.5 GiB?

**Answer:** No. Explicit `Xmx` does not change automatically. A new JVM only changes if flags are updated.

### Question 14 — Why Headroom Is Needed

Should `MaxRAMPercentage=100` be set by default to maximize Pod memory usage?

**Answer:** No. You must leave room for nonheap/native memory and a safety margin, then load test.

### Question 15 — Verification Flow

If max heap differs from the percentage calculation, what should you check?

**Answer:** Whether explicit `-Xmx`/`MaxHeapSize` exists, `MinRAMPercentage` and small-memory heuristics, whether the JVM detected the container limit accurately, overlapping/overriding flags, JDK/GC alignment, and finally read effective `MaxHeapSize`.

## 21. Deployment Checklist

- [ ] Identified JVM vendor/build/version, especially the JDK 26 default change.
- [ ] Identified actual memory limit and Pod memory request.
- [ ] Checked memory cgroup/parent constraints.
- [ ] Decided on one sizing source for initial heap, one for max heap.
- [ ] Avoided mixing `-Xms` with unnecessary initial flags and `-Xmx` with unnecessary max percentages.
- [ ] Ensured initial does not exceed maximum.
- [ ] Reserved headroom for metaspace, threads, JIT, direct/native allocations.
- [ ] Ran JVM checks `-XX:+PrintFlagsFinal` and `-XshowSettings`.
- [ ] Used `MemoryMXBean` to measure actual init/max/committed/used.
- [ ] Measured container `memory.current`, `memory.max`, `memory.events` on Linux.
- [ ] Tested startup, steady-state, and peak load.
- [ ] Distinguished Java heap OOM from container OOMKilled.
- [ ] Used NMT selectively when native memory investigation is needed.
- [ ] After changing container limits or upgrading JDK, rolled out and verified effective values.
- [ ] Did not present output from a `-XX:MaxRAM` lab as proof of a container hard limit.

## 22. Summary and Official References

**Conclusion:** `-Xms` and `-Xmx` are **byte-based heap sizing**, taking precedence at their respective ends. `InitialRAMPercentage` and `MaxRAMPercentage` provide **memory-basis sizing**, fitting when deploying one application across multiple container memory tiers. `MinRAMPercentage` is for **max heap in low-RAM environments**, not a replacement for `-Xms`.

JDK 26 **changed the initial heap default**; all calculations and advice must state the release clearly. Regardless of sizing method, **Java heap max does not represent total container RAM**; monitor nonheap/native and cgroups to avoid OOMKilled.

### Still-Applicable Sources

1. [Oracle Java SE 26 — `java` launcher](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-Xms`, `-Xmx`, `MaxRAM`, `InitialRAMPercentage`, `MaxRAMPercentage`, `MinRAMPercentage`, `-XshowSettings`.
2. [Oracle — JDK 26 Release Notes, JDK-8371986](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): change to default `InitialRAMPercentage`/`MinHeapSize`.
3. [Inside Java — Java 26 for DevOps](https://inside.java/2026/03/02/jdk-26-rn-ops/): Java team's explanation of the initial heap change.
4. [Oracle Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): comparing the 1.5625% default prior to JDK 26.
5. [Linux Kernel — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.max`/`current`/`events`, memory limits.
6. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory requests, limits, OOM kill enforcement.
7. [Oracle Java SE 26 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/java-virtual-machine-guide.pdf): NMT and its limitations.
8. [Oracle Java SE 26 — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap init, max, committed, used.