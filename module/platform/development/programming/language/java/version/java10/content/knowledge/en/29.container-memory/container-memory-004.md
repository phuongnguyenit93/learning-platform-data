# `-XX:MaxRAMPercentage` and Heap Limits Based on Available Memory (Java 10+)

## 1. Introduction

Running Java applications in Docker or Kubernetes raises a critical issue: **the host machine's RAM is not the RAM the container is allowed to use**. For example, a host has 64 GiB RAM, while the container running the JVM is allowed at most 1 GiB. If the JVM sizes its heap based on 64 GiB without detecting the container limit, the application can be terminated by the operating system/container runtime upon exceeding its memory limit.

Starting in **JDK 10**, HotSpot enhanced its detection of container resource limits and added percentage options to calculate heap size flexibly, including **`-XX:MaxRAMPercentage`**.

Example command:

~~~bash
java -XX:MaxRAMPercentage=75.0 -jar app.jar
~~~

Meaning: the JVM uses **75% of the detected available RAM** to select the **maximum Java heap** per HotSpot's sizing policy. If the detected RAM is 1 GiB, the result **under the simple model** is around **768 MiB**, though the actual heap size is also influenced by JVM ergonomics, alignment, and other options.

This lesson belongs to the **Container Memory** group of the **Java 10** topic, focusing directly on `-XX:MaxRAMPercentage` and heap limits.

After this lesson, you will be able to:
1. Explain the `MaxRAMPercentage` flag and how the JVM uses the memory limit.
2. Distinguish host memory, container limit, Java heap, and total process memory.
3. Understand the precedence of `-Xmx` over percentage-based sizing.
4. Understand `InitialRAMPercentage` and `MinRAMPercentage` (especially the misleading flag name).
5. Distinguish Kubernetes requests and limits.
6. Inspect container awareness using modern HotSpot/JDK commands.
7. Use a Java 17+ program to illustrate calculations and observe the actual max heap.
8. Choose a heap size leaving headroom for Metaspace, stacks, direct buffers, GC/JIT, and native memory.
9. Handle cases of heap OOME, container OOM kill, and runtimes detecting the wrong cgroup limit.

**Version note:** This knowledge still applies in current JDKs such as JDK 17, 21, and Java SE 25. Reusing the old deprecated `...RAMFraction` flags is not recommended.

## 2. Java Heap Is Not the Entire RAM of a Process

A Java process uses multiple memory regions:

| Component | Purpose | Bounded by `-Xmx`? |
| --- | --- | --- |
| Java heap | Objects and arrays managed by GC | **Yes** |
| Metaspace | Class and class loader metadata | No |
| Platform thread stacks | Thread call stacks | No |
| JIT code cache | Machine code compiled by the JIT | No |
| Direct buffers | Native backing regions of direct byte buffers | No |
| Native/JNI allocations | Native libraries and JVM internals | No |
| GC/JVM structures | Tables, working areas, and VM metadata | No |
| Mapped/shared pages | Certain mapped files, libraries, CDS data | Not synonymous with Java heap |

Therefore, **maximum heap** is not the limit of the entire Java process.

~~~text
Node: 64 GiB RAM
  │
  └─ Java Container: memory limit = 1 GiB
       │
       ├─ Java heap: e.g., max around 768 MiB
       ├─ Metaspace
       ├─ Thread stacks
       ├─ Code cache
       ├─ Direct/native buffers
       └─ JVM/GC/JNI and other memory regions
~~~

When a 768 MiB heap is configured, that does **not** mean the JVM immediately uses exactly 768 MiB RAM at startup, nor does it mean the remaining 256 MiB is reserved exclusively by the JVM for native memory.

Distinguish:
- **Heap used:** object memory currently in use in the heap.
- **Heap committed:** number of committed heap bytes.
- **Heap max:** largest limit the JVM computes for the heap.
- **RSS:** resident pages accounted by the OS for the process.
- **Container memory usage:** pages and memory types accounted by the cgroup/container runtime; not just the heap.

If the total footprint exceeds the memory limit, the container can be **OOM-killed**, even when the Java heap has not hit its limit. Conversely, the program can hit **`OutOfMemoryError: Java heap space`** when max heap is exhausted even though the container still has off-heap RAM.

## 3. What Did JDK 10 Add?

Oracle JDK 10 Release Notes list the options:
- **`-XX:InitialRAMPercentage`**
- **`-XX:MaxRAMPercentage`**
- **`-XX:MinRAMPercentage`**

They support sizing the heap as a percentage of available memory, suitable for containers with varying memory limits, replacing old Fraction flags such as `-XX:MaxRAMFraction`.

Modern Linux HotSpot supports **`-XX:+UseContainerSupport`**, usually enabled by default. It helps the JVM read container CPU/memory limits when running in a supported environment.

However, the Linux cgroups ecosystem evolved from **cgroups v1** to **cgroups v2**. Do not assume an early JDK 10 build always reads cgroups v2 accurately. When deploying on Docker/Kubernetes today, prefer an updated runtime and **verify the limit the JVM actually sees**.

## 4. The `MaxRAMPercentage` Option: Meaning and Formula

Syntax:

~~~bash
-XX:MaxRAMPercentage=<percent>
~~~

Example:

~~~bash
java -XX:MaxRAMPercentage=70.0 -jar app.jar
~~~

Simple calculation model:

~~~text
Modeled maximum heap
  ≈ Detected available RAM × MaxRAMPercentage / 100
~~~

If the JVM detects 2 GiB available RAM:

~~~text
2 GiB = 2,048 MiB
2,048 × 70% = 1,433.6 MiB
~~~

**This is an estimate**, not a commitment to an exact byte count. HotSpot also applies adjustments for maximum heap ergonomics, alignment, small-memory heuristics, and other flags.

Per the Oracle Java SE 17/25 manual, the default for `MaxRAMPercentage` is **25%**. However, if the environment is very small or overrides are present, you cannot assert that the actual max heap is always exactly 25% of the RAM the operator sees.

### Illustrative Calculations

| Detected available RAM | Percentage | Modeled heap | Remaining on paper |
| --- | ---: | ---: | ---: |
| 512 MiB | 50% | 256 MiB | 256 MiB |
| 1 GiB | 50% | 512 MiB | 512 MiB |
| 1 GiB | 70% | 716.8 MiB | 307.2 MiB |
| 1 GiB | 75% | 768 MiB | 256 MiB |
| 2 GiB | 75% | 1,536 MiB | 512 MiB |
| 4 GiB | 60% | 2,457.6 MiB | 1,638.4 MiB |

**Do not treat the "Remaining on paper" column as guaranteed safe reserve RAM**: it is only the arithmetic subtraction between the limit and the modeled heap.

With a 1 GiB container set to 95%, the model gives **972.8 MiB** heap, leaving only about **51.2 MiB** on paper. That can be insufficient for JVM native memory, especially as platform threads/direct buffers or Metaspace grow.

**There is no single optimal percentage.** A small CLI, a multi-threaded API server, and an off-heap data-processing application have different requirements.

## 5. `-Xmx` vs. `MaxRAMPercentage`: Which Takes Precedence?

`-Xmx` sets an **explicit maximum heap**, so it takes precedence over percentage-based maximum heap calculation.

Example:

~~~bash
java -Xmx512m -XX:MaxRAMPercentage=80.0 -jar app.jar
~~~

Here `-Xmx512m` sets the maximum heap; it does not add 80% on top and does not automatically turn into 80% of container RAM.

A common operational mistake is setting `MaxRAMPercentage` in a manifest without realizing the image or startup wrapper already passes `-Xmx` via:
- Docker `ENTRYPOINT`;
- `JAVA_TOOL_OPTIONS`;
- `JDK_JAVA_OPTIONS`;
- Shell startup scripts;
- IDE or build-tool runtime settings.

**How to handle:** inspect the VM flags of the actual process, not just configuration on paper.

### What Is `-XX:MaxRAM`?

`-XX:MaxRAM` sets a **RAM basis allowed for heap sizing** in JVM ergonomics. It does not change the cgroup memory limit and does not directly cap all native allocations.

### What Is `-XX:InitialRAMPercentage`?

This flag participates in choosing the **initial heap size** proportionally when no explicit `-Xms` is set. It **differs** from `MaxRAMPercentage`, which relates to maximum heap. Explicit `-Xms` takes precedence for initial heap.

### What Is `-XX:MinRAMPercentage`?

Its name is very easy to misunderstand. According to HotSpot documentation, **`MinRAMPercentage` participates in computing *maximum heap* when available RAM is very small**. It does **not** specify "the heap must have at least n% RAM", nor is it a replacement for `-Xms`.

Therefore, in very small containers, the JVM may not calculate maximum heap simply from `MaxRAMPercentage`; inspect `MaxHeapSize` and the actual runtime value.

## 6. Kubernetes Memory Request Differs from Memory Limit

Example container configuration:

~~~yaml
resources:
  requests:
    memory: "512Mi"
  limits:
    memory: "1Gi"
~~~

- **Memory request**: relates to scheduling and resource management.
- **Memory limit**: memory cap the container must obey.
- Container-aware HotSpot generally uses the **effective limit reflected by the cgroup**, and does not automatically use the request as the maximum heap basis.

Thus, with request 512Mi, limit 1Gi, and `MaxRAMPercentage=75`, the modeled heap is **768 MiB**, not 384 MiB.

If no effective memory limit exists, the JVM may rely on host memory or other constraints. Do not assume request acts as a hard cap when the manifest has no limit.

**Note:** A Pod can have multiple containers; each Java process must evaluate the limits and metrics of the specific container in which it runs. If an admission controller or runtime altered resource settings, rely on the **active applied environment**, not just the intended YAML file.

## 7. How the JVM Sees the Container Memory Limit

On supported Linux HotSpot, `UseContainerSupport` lets the VM detect cgroup constraints. Depending on version/build:
- It can detect cgroup v1 or v2;
- Read RAM and CPU limits within VM capabilities;
- When no applicable limit exists, fall back to host RAM information;
- When container support is disabled, sizing results can differ significantly.

A dangerous example: 64 GiB host, 1 GiB container limit, JVM fails to detect the limit and uses 25% of host RAM: the modeled max heap can reach **16 GiB**. This far exceeds the container memory cap and risks OOM kill.

**Preferred fix:** identify the JVM version and cgroup type, and check container metrics. If an old runtime fails to detect the environment, upgrade to a supported JDK or temporarily set an explicit `-Xmx` matching the budget. **Do not just change 25% to 20%** when the RAM basis itself is off by orders of magnitude.

## 8. Checking JVM Version, Container Detection, and Max Heap

### Check the Invoked JDK

~~~bash
java --version
~~~

Note the feature/update/build and distribution. JDK 17/21/25 have different container support updates; in production, use a supported release.

### View the Maximum Heap Estimate

~~~bash
java -XX:MaxRAMPercentage=75.0 -XshowSettings:vm -version
~~~

On an appropriate HotSpot, `-XshowSettings:vm` displays JVM settings, usually including the maximum heap estimate. Output depends on the runtime and container; there is no fixed output.

### View Linux System/Container Settings

~~~bash
java -XshowSettings:system -version
~~~

On supported JDK/Linux, this setting displays OS/container information detected by the JVM. When not running in a container or when the metrics provider is unavailable, output may differ.

### View More Cgroup Details

~~~bash
java -Xlog:os+container=trace -version
~~~

`trace` can print many lines and should only be used during diagnostic runs. Check which cgroup the JVM detects, whether it sees the memory limit, and whether there are provider warnings.

### View Final Computed Flags

~~~bash
java -XX:MaxRAMPercentage=75.0 -XX:+PrintFlagsFinal -version
~~~

The output is quite long; look for **`MaxRAMPercentage`**, **`MaxHeapSize`**, **`MaxRAM`**, **`UseContainerSupport`**, and environment-dependent flags. **`MaxRAMPercentage=75`** alone does not prove actual max heap equals the exact multiplication; `MaxHeapSize` reflects the final decision more accurately.

These commands start a **new** JVM. When investigating a production service, inspect the flags used by that running process itself.

## 9. Docker Example with a 1 GiB Limit

If Docker and an appropriate JDK image are available:

~~~bash
docker run --rm --memory=1g eclipse-temurin:17-jdk java -XX:MaxRAMPercentage=75.0 -XshowSettings:vm -version
~~~

The command sets a 1 GiB container limit, selects 75 percent, and prints JVM settings to observe maximum heap.

Inspect system/container metrics:

~~~bash
docker run --rm --memory=1g eclipse-temurin:17-jdk java -XshowSettings:system -version
~~~

Compare with a fixed `-Xmx` configuration:

~~~bash
docker run --rm --memory=1g eclipse-temurin:17-jdk java -Xmx512m -XshowSettings:vm -version
~~~

**Prerequisites:** Requires a Docker daemon, execution permissions, and an image pullable from the registry. Image tags can be updated over time. When benchmarking, pin the image digest/JDK build and record resource limits. Do not present a specific max heap number as mandatory output across all machines.

## 10. Standalone Java 17+ Program

The following program has:
- A **default** section: uses three hypothetical RAM limits and fixed percentages. Deterministic stdout.
- A **`--runtime`** section: prints the maximum heap of the running JVM itself; values depend on the environment.

Create file **`ContainerHeapSizingDemo.java`**:

~~~java
import java.util.Locale;

public class ContainerHeapSizingDemo {

    static void estimate(long limitMiB, double percent) {
        double modeledHeapMiB = limitMiB * percent / 100.0;
        double remainderMiB = limitMiB - modeledHeapMiB;

        System.out.printf(Locale.ROOT,
                "limit=%d MiB; percent=%.1f%%; "
                        + "modeled heap=%.1f MiB; remainder=%.1f MiB%n",
                limitMiB, percent, modeledHeapMiB, remainderMiB);
    }

    static void showRuntime() {
        Runtime runtime = Runtime.getRuntime();
        double maxHeapMiB = runtime.maxMemory() / (1024.0 * 1024.0);

        System.out.println("=== runtime-dependent ===");
        System.out.printf(Locale.ROOT,
                "actual max heap=%.1f MiB%n", maxHeapMiB);
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("java.home="
                + System.getProperty("java.home"));
    }

    public static void main(String[] args) {
        estimate(1024, 75.0);
        estimate(2048, 70.0);
        estimate(4096, 60.0);

        if (args.length > 0 && "--runtime".equals(args[0])) {
            showRuntime();
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac --release 17 ContainerHeapSizingDemo.java
java ContainerHeapSizingDemo
~~~

**Exact stdout when invoked without arguments:**

~~~text
limit=1024 MiB; percent=75.0%; modeled heap=768.0 MiB; remainder=256.0 MiB
limit=2048 MiB; percent=70.0%; modeled heap=1433.6 MiB; remainder=614.4 MiB
limit=4096 MiB; percent=60.0%; modeled heap=2457.6 MiB; remainder=1638.4 MiB
~~~

Run with runtime information:

~~~bash
java -XX:MaxRAMPercentage=70.0 ContainerHeapSizingDemo --runtime
~~~

Output has the **same three mathematical lines above**, followed by:
- `=== runtime-dependent ===`;
- `actual max heap=...` with the real MiB number;
- `java.version=...`;
- `java.vm.name=...`;
- `java.home=...`.

The ellipses here **only represent environment-dependent data**, not fixed stdout.

### How to Interpret the Example

`modeled heap` is an arithmetic result, not the actual Java heap granted by the JVM. `Runtime.getRuntime().maxMemory()` only reports the **maximum heap** of the running process, not total container RAM. `remainder` also does not mean native memory is pre-reserved; it is simply the modeled remainder.

The program does not require Docker to run the arithmetic portion, so it works in a Java 17+ classroom environment.

## 11. Measure Off-Heap Memory Before Finalizing the Percentage

Part of container RAM must be reserved for regions outside the Java heap. Observe:
1. **Metaspace** and class loader behavior.
2. **Number of platform threads**, stack size, and peak concurrent threads.
3. **Direct/native buffers** and JNI allocations.
4. **JIT code cache** and GC native structures.
5. **Memory-mapped pages** and OS/cgroup accounting.
6. Total RSS/PSS or corresponding container memory metrics.

On HotSpot, **Native Memory Tracking** can be enabled at process startup:

~~~text
-XX:NativeMemoryTracking=summary
~~~

With appropriate tools and permissions:

~~~text
jcmd <pid> VM.native_memory summary
~~~

Replace `<pid>` with the real PID. Native Memory Tracking incurs overhead and **does not completely replace** tools for tracking all third-party native allocations. Enable only when appropriate for the environment.

**Principle:** If the application uses many direct buffers or thread stacks, a large heap percentage can be unsafe even if GC performance looks good at low load.

## 12. Choosing a Percentage via a Verifiable Process

### Step 1 — Confirm the Effective RAM Detected by the JVM

Use Kubernetes/Docker configuration **and** `-XshowSettings:system` or container logs. Do not tune based on `request` when the JVM sizes by `limit`.

### Step 2 — Record Overrides

Check `-Xmx`, `-Xms`, `MaxRAM`, startup scripts, and `JAVA_TOOL_OPTIONS`. If `-Xmx` is set, percentages may no longer determine maximum heap.

### Step 3 — Measure Native Footprint

Measure under near-realistic load, including peak concurrency and peak direct buffer/thread counts. Do not look only at RAM while idle.

### Step 4 — Pick a Trial Percentage

For instance, **60–70%** can be a starting point **purely for testing** on a service with a moderate native footprint. This is **not a percentage guaranteed safe** for every application. Some systems need lower; others fit a different ratio.

### Step 5 — Read the Actual Max Heap

Use `MaxHeapSize`, `-XshowSettings:vm`, or `Runtime.maxMemory()`. Do not just multiply the percentage on paper.

### Step 6 — Run Workload and Measure

Measure Java heap used/committed/max, GC pauses, p95/p99 latency, CPU, throughput, container memory, and OOM events.

### Step 7 — Test One Change with Rollback Ready

If the heap is too small and causes frequent GC while native memory remains low, try increasing the percentage. If the container OOM-kills while the heap is not full, consider lowering the percentage or optimizing native usage. Use staging/canary and maintain rollback readiness.

## 13. When to Use Fixed `-Xmx`?

**Percentage-based heap sizing** is useful when:
- One image runs across multiple memory limits;
- You want max heap recalculated from the environment on **each new JVM startup**;
- Native memory can be measured and container detection verified;
- There are no overlapping explicit max heap flags.

**Fixed `-Xmx`** can make sense when:
- The application has a precisely benchmarked heap budget;
- You need to reserve a large fixed amount of native RAM;
- An older runtime's cgroup detection is unreliable;
- You want to decouple heap size from deployment limit changes.

**There is no guarantee the JVM automatically changes maximum heap if the container memory limit is edited while the process is running.** Maximum heap is generally determined at JVM startup. If the limit changes in deployment, start a new process and re-verify.

## 14. Practical Mistakes and Root Causes

**Mistake 1 — `MaxRAMPercentage` limits total JVM RAM.**  
False. It adjusts maximum Java heap; it does not directly limit Metaspace, threads, or native memory.

**Mistake 2 — 75% means the JVM immediately claims 75% of RAM.**  
False. Maximum heap differs from used/committed and resident memory.

**Mistake 3 — `MinRAMPercentage` is the minimum heap.**  
False. It participates in maximum heap sizing for small-memory cases.

**Mistake 4 — Percentage always beats `-Xmx`.**  
False. Explicit `-Xmx` takes precedence for max heap.

**Mistake 5 — Kubernetes request is the container limit.**  
False. Request and limit serve different functions.

**Mistake 6 — When no limit is set, the JVM automatically uses the request.**  
Not guaranteed; the JVM may see host RAM.

**Mistake 7 — Early Java 10 supports every modern cgroups v2 setup.**  
Cannot be assumed. Check the build and upgrade to a supported JDK.

**Mistake 8 — Container OOM kill always produces a Java `OutOfMemoryError` stack trace.**  
False. The OS/container can kill the process without a Java exception.

**Mistake 9 — Low max heap means the container is guaranteed safe.**  
No. Direct/native memory can grow enough to exceed the memory limit.

**Mistake 10 — Choosing 95% to reduce GC is always good.**  
False. There may be no headroom left for native memory.

**Mistake 11 — Looking only at `Runtime.maxMemory()` tells you container RAM.**  
False. That is the process's Java heap max.

**Mistake 12 — Changing the container limit changes max heap immediately.**  
No guarantee; requires restart and re-verification.

**Mistake 13 — Using `MaxRAMFraction` in new configurations.**  
Avoid. `MaxRAMPercentage` is the modern replacement.

**Mistake 14 — Changing the percentage without re-measuring.**  
Poor methodology. Changing heap affects GC, throughput, and native headroom.

## 15. Application Checklist

1. Identify JDK vendor/version/build and container runtime.
2. Check the container **memory limit**; do not confuse with request.
3. Verify cgroups v1/v2 support and `UseContainerSupport`.
4. Read `-XshowSettings:system` on an appropriate JVM.
5. Inspect `-Xmx`, `-Xms`, `MaxRAM`, and RAMPercentage flags.
6. Confirm **actual max heap**, not just modeled heap.
7. Measure Metaspace, direct buffers, thread stacks, and native usage.
8. Reserve headroom for peak workload and memory accounting.
9. Distinguish heap OOME from container/OS OOM kill.
10. Measure GC pauses, p99 latency, throughput, and container memory.
11. Do not treat one fixed percentage as a universal solution.
12. When changing JDK or container limit, re-verify sizing results.
13. Use canary and rollback when changing memory budgets.
14. Only declare success when backed by before/after data.

## 16. Self-Check Knowledge

**1. Where was the `MaxRAMPercentage` flag introduced?**  
In the RAMPercentage options group of JDK 10.

**2. Container limit 1 GiB, percentage 75%; what is the modeled heap?**  
768 MiB; actual value must be checked on the JVM runtime.

**3. What does setting both `-Xmx512m` and `MaxRAMPercentage=80` mean?**  
`-Xmx512m` takes precedence for maximum heap.

**4. Does `MinRAMPercentage` set the minimum heap?**  
No. It participates in computing maximum heap in small-memory cases.

**5. How does Kubernetes request differ from limit?**  
Request is for scheduling; limit constrains memory usage.

**6. Why can 95% cause a container OOM kill?**  
Because components outside the heap also require RAM.

**7. How do you verify that the JVM detects the memory limit accurately?**  
Check `-XshowSettings:system` or `-Xlog:os+container` on an appropriate runtime.

**8. How do you find the actual max heap?**  
`-XshowSettings:vm`, `MaxHeapSize`, or `Runtime.maxMemory()`.

**9. Is Java heap OOME synonymous with container OOM kill?**  
No. They relate to different limits.

**10. Does a percentage config guarantee adjusting heap when the limit changes in a running process?**  
No. Max heap is generally chosen at JVM startup.

**11. Why not use `MaxRAMFraction` for new configurations?**  
The old Fraction flags were deprecated and replaced by Percentage forms.

**12. Is there one percentage suitable for every application?**  
No. It must be based on native footprint, workload, and benchmarks.

## 17. Summary

- **`-XX:MaxRAMPercentage` (JDK 10+)** helps size **maximum Java heap** as a percentage of memory perceived by the JVM.
- **Container memory limit** matters more than host RAM when the JVM is supported and detects cgroups accurately.
- **Kubernetes request is not limit**; do not treat request as a hard heap budget.
- **`-Xmx` takes precedence over** percentage when set explicitly.
- **`MinRAMPercentage` is not minimum heap**; it relates to maximum heap sizing on small memory.
- **Heap is not total process RAM**; leave headroom for Metaspace, threads, direct buffers, and JVM native allocations.
- Verify actual max heap with **`-XshowSettings:vm`**, **`MaxHeapSize`**, or **`Runtime.maxMemory()`**.
- Measure inside a real container, verify cgroups, and avoid overly high percentages when native footprint is large.
- Choose an appropriate level through **benchmarking, memory observation, and a rollback plan**, not just multiplying a percentage.

**Official and still-applicable documentation:**
- [Oracle JDK 10 Release Notes: Container Awareness, RAMPercentage options](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html).
- [Oracle Java SE 17: java launcher, MaxRAMPercentage, MinRAMPercentage, UseContainerSupport](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
- [Oracle Java SE 25: java launcher, heap sizing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [Red Hat Developer: Java 17 container awareness](https://developers.redhat.com/articles/2022/04/19/java-17-whats-new-openjdks-container-awareness).