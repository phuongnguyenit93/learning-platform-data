# Java 10 – CPU in Containers: Observing Container Limits with Current JVM Logs

> **Lesson scope:** Java 10 → **CPU in containers** → **Observing container limits with current JVM logs**. Starting in Java 10, HotSpot gained Linux container resource limit detection (`UseContainerSupport`, related to JDK-8146115). This article focuses on diagnostic tools **that still apply on JDK 17+ and modern JDK releases**: `-Xlog:os+container=trace`, `-XshowSettings:system`, `-Xlog:gc+init=info`, `-XX:+PrintFlagsFinal`, `jcmd ... VM.info`, the `Runtime.availableProcessors()` API, and cgroup v1/v2 files. Replaced legacy container/GC options are not used. **Important point:** information reported by the JVM is **what the JVM detects or is configured to use**; to confirm which CPU quota a container actually has, you must also inspect **the actual cgroup/Kubernetes configuration**.

## 1. Objectives and Key Takeaways

After this lesson, you will be able to:

1. Understand why host CPUs can exceed the CPUs a container is permitted to use.
2. Describe the pipeline **Kubernetes/Docker → Linux cgroups → HotSpot container detection → JVM ergonomics → GC/concurrency**.
3. Properly read **CPU request**, **CPU limit/quota**, **CPU weight/shares**, **cpuset/affinity**, **CPU usage**, and **CPU throttling**.
4. Use `java -Xlog:os+container=trace -version` on **supported Linux/HotSpot** to inspect cgroup and limit detection.
5. Use `java -XshowSettings:system -version` to view the system/cgroup metrics table output by the JVM.
6. Use `-Xlog:gc+init=info` to verify `CPUs: ... total, ... available` and G1 worker counts.
7. Use `-XX:+PrintFlagsFinal` or `jcmd` to find `UseContainerSupport`, `ActiveProcessorCount`, and related flags.
8. Identify cgroup **v2** via `cpu.max`, `cpu.stat`, `cpu.weight`, `cpuset.cpus.effective`; understand differences from cgroup **v1**.
9. Know how to compute CPU-equivalent quota from **microseconds quota / microseconds period**, without confusing it with dedicated physical cores.
10. Understand what `Runtime.availableProcessors()`, `OperatingSystemMXBean`, and `-XX:ActiveProcessorCount=N` reflect and what they do not reflect.
11. Distinguish `UseContainerSupport=true` from **having detected a valid container**; the flag may not exist on other VMs/platforms.
12. Diagnose cases of `No metrics available for this platform`, missing `os+container` tag, or quota showing `-1`/`max`.
13. Relate the JVM-detected CPU count to default GC workers, `ForkJoinPool`, and thread pools, without treating `ActiveProcessorCount` as a cgroup limit.
14. Run a Java 17+ example with deterministic results via explicit flags, separating **JVM feature testing** from **testing inside a real Linux container**.
15. Build a log/metrics checklist for CPU throttling or poor performance incidents in Docker/Kubernetes.

**Conclusion:** To know **how a container's CPU is being limited**, inspect **orchestration configuration**, **effective cgroups**, **what the JVM sees**, and **actual throttling/usage**. A line showing `availableProcessors()=2` does not prove there are two dedicated physical cores; a line showing `UseContainerSupport=true` does not prove the VM successfully read a cgroup limit.

## 2. What Did Java 10 Add?

Before the JVM understood containers better, a Java process running inside Docker could detect the **host's** CPU/memory rather than the limits meant for the container. Consequently, defaults such as GC worker count, heap size, or concurrency pools could be too large for the actual resource budget.

**JDK-8146115 – Java Improvements for Docker Containers** brought container-aware resource detection into **JDK 10**. On **supported Linux HotSpot**, the `-XX:+UseContainerSupport` option is enabled by default and lets the JVM use cgroup information to estimate available processors/memory. The JVM also provides `-XX:ActiveProcessorCount=N` to override the CPU count used for heuristics.

Subsequent support continued to evolve:

- **Java 10:** an important milestone for Linux Docker/cgroups detection in HotSpot. This is **historical origin**, not a recommendation to use JDK 10 for new deployments.
- **JDK 15:** added cgroups **v2** support in OpenJDK; several JDK 8/11 lines received backports in appropriate update releases. **Exact update version** matters greatly.
- **JDK 17+ and modern JDKs:** diagnostic mechanisms `-Xlog:os+container=trace` and `-XshowSettings:system` remain useful in supported Linux environments; defaults and handling of CPU shares/weights changed across releases.
- **Different JDKs and OSes:** OpenJDK/HotSpot on Windows does not necessarily have the `os+container` tag or the `UseContainerSupport` VM option as on Linux. Do not copy Linux-only flags across all environments.

**Do not use `-XX:+UseCGroupMemoryLimitForHeap` or old workarounds as current guidance.** Check documentation for the exact Java distribution and release deployed, especially with cgroups v2.

Official sources: [Oracle Java 10 launcher](https://docs.oracle.com/javase/10/tools/java.htm), [Oracle Java 25 launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html), [Kubernetes – About cgroup v2](https://kubernetes.io/docs/concepts/architecture/cgroups/).

## 3. "CPU in Containers" Consists of Different Quantities

| Term | Meaning | Hard CPU limit? |
| --- | --- | --- |
| **Host logical CPUs** | Number of logical processors owned by the host / seen by OS | Cannot infer pod entitlement |
| **CPU affinity/cpuset** | Set of logical CPUs on which tasks are permitted to be scheduled | Limits **where** it runs, not CPU-time quota by itself |
| **CPU quota/period** | Total CPU time a cgroup may consume per period | Can be a **hard bandwidth limit** |
| **CPU request** (Kubernetes) | Resource amount considered by scheduler when placing pods; affects sharing per config | **Not a hard CPU cap by itself** |
| **CPU limit** (Kubernetes) | Container CPU time limit; usually enforced via CFS bandwidth/quota | Yes, depending on runtime/kernel policy |
| **CPU shares/weight** | Priority weight for dividing CPU under contention | Not a fixed core count |
| **CPU usage** | CPU time consumed over the measurement interval | Not allocated quota |
| **Throttling** | Time/frequency a workload is restricted by bandwidth quota | Runtime signal of being constrained |
| **JVM active processors** | Processor count HotSpot uses in heuristics; overridable | Not a guarantee of owning CPUs |
| **GC parallel workers** | Threads GC can use during application pauses | Not actual CPUs granted by scheduler |

An application may **see 8 CPUs in cpuset** yet have a **CPU quota equivalent to 2 CPUs**; that is, the scheduler can run it on any of the 8 allowed logical CPUs while total CPU time is capped by the quota. There is no contradiction: **cpuset and quota control two different things**.

### 3.1. The Number "2 CPUs" Must Be Tied to Its Source

Seeing the digit `2` in the following places does not mean the same thing:

- `resources.requests.cpu: "2"`: scheduling request.
- `resources.limits.cpu: "2"`: hard quota if enforced by runtime.
- `cpu.max: 200000 100000`: bandwidth quota equivalent to 2 CPUs in cgroup v2.
- `cpuset.cpus.effective: 0-1`: permitted to run on two logical CPU IDs.
- `Runtime.availableProcessors(): 2`: JVM reports two processors to the program.
- `-XX:ActiveProcessorCount=2`: operator instructs the JVM to **assume two CPUs** for ergonomics.
- `ParallelGCThreads=2`: configured GC workers.

All of these values can happen to be 2, yet a reliable experiment must check **each source**, rather than treating them as equivalent representations.

## 4. Flow of CPU Limit Information

~~~text
Deployed application: Pod / Container
  ├─ CPU request: amount used by scheduler
  ├─ CPU limit: quota if configured
  └─ cpuset / affinity / weights / node contention
                 │
                 ▼
Linux kernel / cgroups v1 or v2
  ├─ Quota + period
  ├─ Permitted cpuset
  ├─ Shares / weight
  └─ Usage / throttling counters
                 │
                 ▼
HotSpot Linux container support
  ├─ Detect cgroup path, provider, limits
  ├─ Compute active processor count (per VM release)
  └─ Select resource ergonomics
                 │
                 ▼
JVM/application
  ├─ Runtime.availableProcessors()
  ├─ OperatingSystemMXBean
  ├─ Default GC workers, ForkJoinPool, ...
  └─ Diagnose via -Xlog / -XshowSettings / jcmd
~~~

**Two easily misunderstood arrows:**

1. `UseContainerSupport` is a **cgroup detection/reference mechanism**, not where limits are **set**. The kernel/container runtime enforces the quota.
2. `ActiveProcessorCount` overrides the CPU count the JVM uses to compute certain defaults; **it does not overwrite `cpu.max`** and does not turn a CPU request into a hard limit.

## 5. First Inspection Command: `-XshowSettings:system`

Inside a **Linux container running supported HotSpot/OpenJDK**:

~~~bash
java -XshowSettings:system -version
~~~

This is a concise way to view JVM-detected metrics without editing source code. With cgroups v2, you might see an **illustrative** structure like:

~~~text
Operating System Metrics:
    Provider: cgroupv2
    Effective CPU Count: 2
    CPU Period: 100000us
    CPU Quota: 200000us
    List of Effective Processors, 4 total:
    0 1 2 3
~~~

**Important:** The block above models a **format** published in Red Hat/OpenJDK example docs, **not output measured from a Linux container in this article**. Field names, values, and formatting depend on JDK/OS/cgroups. Do not force unit tests to match the entire block verbatim.

How to read it:

- **Provider:** the metrics source type identified by the JVM, e.g., `cgroupv1` or `cgroupv2`.
- **Effective CPU Count:** the number of processors the JVM intends to use for relevant ergonomics.
- **CPU Quota / CPU Period:** bandwidth parameters provided by the cgroup, if any.
- **List of Effective Processors:** effective cpuset/affinity CPUs if available; this number can **differ from** Effective CPU Count.
- **Memory fields:** may appear, yet you must not infer CPU quota from memory limit.

### 5.1. Seeing No Metrics Does Not Mean There Is No Container

On Windows or VMs without Linux container metrics support, the command above may print:

~~~text
Operating System Metrics:
    No metrics available for this platform
~~~

This case was observed on this article's Windows JDK test machine. It **does not** prove the host isn't running a Windows container or that Java is broken; it only means **the metrics suite requested by the launcher is not provided on that platform/JDK**.

In a Linux container, if a similar message appears even though cgroups enforce limits, check **JDK version/update, cgroups v2 support, mount permissions/paths, VM distribution, and flags**. Do not simply raise heap or set `ActiveProcessorCount` without knowing the root cause.

### 5.2. Inspecting Startup Inside the Real Image

Docker example, replacing `IMAGE` with a valid image in your environment:

~~~bash
docker run --rm IMAGE java -XshowSettings:system -version
~~~

**Assumption:** the image contains a Java launcher and an entrypoint allowing commands like the above. An image with a custom `ENTRYPOINT` may require `--entrypoint java` or a different invocation. Verify the actual command executed inside the image. **Do not switch to a different image** just because a host check prints nice output.

With a running pod, you can use `kubectl exec` per access policies to run Java diagnostics **inside the exact container**. Any output run **on the host** can differ from output run inside the pod's cgroup.

## 6. Detailed Command: `-Xlog:os+container=trace`

Oracle Java launcher documentation for JDK 17/25 introduces:

~~~bash
java -Xlog:os+container=trace -version
~~~

**Applies only when the HotSpot runtime provides the `os+container` tag**, primarily in Linux support. `trace` is a high verbosity level, useful when the JVM needs to resolve cgroup hierarchy, quota, period, cpuset, shares, and paths. Exact log lines vary by version and are not a stable machine-to-machine structure.

### 6.1. Using Along with the Application

~~~bash
java -Xlog:os+container=trace -jar app.jar
~~~

Container details typically appear during **JVM initialization**, before the application prints business logs. Thus running `java -version` alone with the flag is a good way to inspect at the VM level without starting the service or connecting to a database.

### 6.2. Writing Logs to a File and Rotating When Needed

Example for a Linux image with a writable filesystem:

~~~bash
java \
  -Xlog:os+container=trace:file=container.log:uptime,level,tags:filecount=3,filesize=5M \
  -jar app.jar
~~~

This is POSIX shell syntax; trailing `\` is **not** Windows PowerShell line continuation.

- `os+container`: tag set, **not two independent tags joined by a comma**.
- `trace`: more detailed than `debug` or `info`.
- `file=container.log`: log file.
- `uptime,level,tags`: decorators.
- `filecount`/`filesize`: rotation/file limits; values set per need.
- Try `java -Xlog:help` to inspect tags/levels supported by **the running JDK version**.
- When collecting logs inside a pod, consider disk quota, log collection, retention, and sensitive environment info.

### 6.3. When the Tag Does Not Exist

On this article's **Windows** test environment, using `-Xlog:os+container=trace` emitted a warning like:

~~~text
No tag set matches selection: os+container
~~~

This warning **is not proof that container quota equals 0**. It indicates that JDK build/OS **does not register the tag**. Check `java -Xlog:help` and use `-Xlog:gc+init=info` along with portable APIs instead of attributing Linux meanings to Windows.

**Do not design a production health check requiring every JDK on every OS to print this tag.** If targeting Linux containers, enable it only in verified Linux images/VMs.

### 6.4. Properly Reading Information Groups in the Trace

Depending on HotSpot version, you may encounter info on:

- Detected cgroup subsystem: v1, v2, or unavailable.
- CPU quota and CPU period.
- CPU set/affinity/processor list.
- CPU shares or weight.
- Memory limit/swap limit related to resource detection.
- Errors opening/reading cgroup files, permissions, or unusual mounts/hierarchies.
- Calculated active processors / fallback paths.

**Do not assume every field is always printed, exact line names stay constant, or every JVM start scans the entire cgroup tree.** Logs can change as the VM improves container support. Important conclusions must be **cross-checked against kernel metrics and runtime values**.

## 7. Command to Inspect GC Ergonomics: `-Xlog:gc+init=info`

Even without `os+container` (for example on Windows), you can still ask the JVM **how many processors it is using for GC ergonomics**:

~~~bash
java -XX:+UseG1GC -Xlog:gc+init=info -version
~~~

When the application runs, HotSpot logs can print lines like:

~~~text
[info][gc,init] CPUs: 28 total, 2 available
[info][gc,init] Parallel Workers: 2
[info][gc,init] Concurrent Workers: 1
~~~

This is a **log excerpt tested in the available Windows environment with** `-XX:ActiveProcessorCount=2`, `-XX:ParallelGCThreads=2`, and `-XX:ConcGCThreads=1`. The number `28 total` comes from the test machine, **not** a Linux container parameter, nor a universal number.

How to interpret:

- **Total CPUs:** total CPUs logged by the VM per platform.
- **Available CPUs:** processor count the JVM is using per detection/override.
- **Parallel Workers:** size of the GC parallel worker group initialized for G1.
- **Concurrent Workers:** size of the GC concurrent worker group.

### 7.1. Why Can It Differ from Host Total?

Test configuration:

~~~bash
java -XX:+UseG1GC \
     -XX:ActiveProcessorCount=2 \
     -XX:ParallelGCThreads=2 \
     -XX:ConcGCThreads=1 \
     -Xlog:gc+init=info -version
~~~

With `ActiveProcessorCount=2`, the JVM reports **2 available** even when the host has more, because you **overrode the value the JVM uses**. This **does not prove** a cgroup limit set 2 CPUs.

If you want to **inspect how container support auto-detects**, **omit `ActiveProcessorCount` on the first measurement pass**, check actual startup flags, and cross-check `-XshowSettings:system`/cgroups. Only then test overrides with specific tuning goals.

### 7.2. Do Not Use GC Logs to Infer "Dedicated CPUs Granted"

GC init logs state how the JVM chose worker counts; they do not prove the OS will grant N concurrent cores, that the pod experiences no CPU throttling, or that 100% of CPU time belongs exclusively to the JVM. When requests/limits and contention exist, kernel/cgroup metrics are needed.

## 8. Cgroup v2: Reading the Linux Kernel's Data Source

Cgroups v2 uses a unified hierarchy. When inside the **right container/cgroup namespace** mounted in the common way, files may reside at:

~~~text
/sys/fs/cgroup/cgroup.controllers
/sys/fs/cgroup/cpu.max
/sys/fs/cgroup/cpu.stat
/sys/fs/cgroup/cpu.weight
/sys/fs/cgroup/cpuset.cpus
/sys/fs/cgroup/cpuset.cpus.effective
~~~

**Do not assume they reside directly at `/sys/fs/cgroup` on every host/pod.** Mount namespaces, nested cgroups, and delegation can alter the process's paths. When in doubt, inspect `/proc/self/cgroup` and `/proc/self/mountinfo` or system tools to identify the real cgroup.

### 8.1. `cpu.max`: Quota and Period

Example:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Hypothetical output:

~~~text
200000 100000
~~~

Interpretation:

- `quota = 200000 μs` of CPU time granted per `period = 100000 μs` for the cgroup.
- CPU bandwidth equivalent to **2 CPUs on average** over a period when enough work exists.
- This **does not** prove the cgroup has two dedicated physical cores.
- The cgroup can run across multiple logical CPUs simultaneously and exhaust quota before the period ends, getting throttled.

Formula for a finite quota:

~~~text
equivalent_cpu_budget = quota_microseconds / period_microseconds

200000 / 100000 = 2.0 CPU
150000 / 100000 = 1.5 CPU
50000  / 100000 = 0.5 CPU
~~~

If the output is:

~~~text
max 100000
~~~

then **there is no hard bandwidth quota cap at that level**. Do not interpret this as "the container was granted infinite CPU": ancestor limits (ancestor cgroups), cpuset, affinity, CPU contention, and runtime policies still apply.

### 8.2. `cpu.stat`: Checking Whether Throttling Occurs

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

A file may contain keys like:

~~~text
usage_usec 12345678
user_usec 11223344
system_usec 1122334
nr_periods 900
nr_throttled 45
throttled_usec 1100000
~~~

**Only a structural example, not output from a real container in this article.**

- `usage_usec`: total CPU time consumed by the cgroup, in microseconds.
- `user_usec` / `system_usec`: user/kernel CPU time breakdown when provided.
- `nr_periods`: number of accounting periods (when reported by the controller).
- `nr_throttled`: number of times/periods throttled by the bandwidth controller per kernel definition.
- `throttled_usec`: throttling time per cgroup accounting, not "exact latency added to every request."

**Important:** In modern cgroup v2, certain throttling counters have **non-hierarchical** semantics for the cgroup's own quota. Limits imposed by ancestors may require parent metrics or `cpu.stat.local` when supported by the kernel. Do not conclude "no throttling" just because a child cgroup counter is 0 if ancestor limits remain active.

You must measure **differences over time**, not a single snapshot:

~~~text
Δnr_throttled = value_after - value_before
Δthrottled_usec = value_after - value_before
elapsed_seconds = end_time - start_time
~~~

Results must be tied to **the measurement interval, workload, CPU limit, and the process's exact cgroup**. Some counters do not exist if a controller is disabled or kernels differ; handle missing data rather than defaulting to 0.

### 8.3. `cpuset.cpus.effective`: Actually Permitted CPU IDs

~~~bash
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Example:

~~~text
0-3
~~~

Means a set of **4 logical CPU IDs** effective per the cgroup's cpuset. It **does not** mean quota=4. A cgroup can have `cpuset 0-3` yet `cpu.max 200000 100000`, meaning it can run on four CPU IDs while total CPU time equals about 2 CPUs.

`cpuset.cpus` may be empty due to parent inheritance; prefer `cpuset.cpus.effective` when checking the effective CPU set.

### 8.4. `cpu.weight`: Relative Share, Not Quota

~~~bash
cat /sys/fs/cgroup/cpu.weight
~~~

`cpu.weight` affects **CPU sharing ratios among contending cgroups**, **not** dictating that a container "only gets 2 CPUs" as a direct equivalent count. When CPU is idle, a workload can utilize more than its nominal share (when no other hard cap exists).

Do not read `cpu.weight=100` and set `-XX:ActiveProcessorCount=100`. One is a relative scheduling weight; the other is an integer CPU count used by the JVM for ergonomics.

### 8.5. Authoritative Source

Consult [Linux Kernel – Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) for the exact format of `cpu.max`, `cpu.stat`, `cpu.weight`, and `cpuset.cpus.effective`. Do not learn cgroup file semantics from a single JVM log.

## 9. Cgroup v1: Different Paths and Fields

Cgroup v1 typically uses separate controller hierarchies. Key CPU files:

~~~text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.shares
cpu.stat
cpuset.cpus
~~~

Common mount location examples (illustrative only):

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
cat /sys/fs/cgroup/cpuset/cpuset.cpus
~~~

These paths **are not guaranteed to exist** in every Linux distribution/container; they may be `/sys/fs/cgroup/cpu,cpuacct` or nested paths. Always verify via mountinfo/cgroup membership.

### 9.1. Interpreting v1

- `cpu.cfs_quota_us`: CPU-time quota in microseconds; `-1` usually indicates no quota on that controller.
- `cpu.cfs_period_us`: period; e.g., `100000` microseconds.
- `cpu.shares`: relative weight, not absolute CPU count.
- `cpu.stat`: may contain `nr_periods`, `nr_throttled`, `throttled_time`; **the v1 `throttled_time` unit is usually nanoseconds**, unlike cgroup v2 `throttled_usec`.
- `cpuset.cpus`: permitted CPU IDs in the cpuset hierarchy.

Do not copy a v1 parser to read v2 or vice versa. Key names and units **differ**; in particular, confusing **ns vs. µs** can make throttling reports off by 1000x.

### 9.2. Does the JDK Version Read Cgroup v2?

Not every Java 10–14 or old Java 11 update has cgroups v2 support equivalent to modern releases. Per Kubernetes documentation, prefer a JDK version/update with full cgroups v2 support, such as **OpenJDK 15+**, or corresponding backports for 8/11. For new production environments, use a **currently vendor-supported JDK** instead of keeping an ancient runtime just to test container flags.

When `-XshowSettings:system` reports `No metrics available` on Linux cgroups v2, this is a primary hypothesis to check, not necessarily that the app is outside a container.

## 10. Kubernetes Requests and Limits: Differing When Reading Logs

A **condensed** Pod manifest example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: java-cpu-demo
spec:
  containers:
    - name: app
      image: your-registry/your-java-image:tag
      resources:
        requests:
          cpu: "500m"
        limits:
          cpu: "1500m"
~~~

This is an **illustrative structural manifest**, not a ready-made existing image name to copy/deploy. In real deployments, choose a supported JDK image and verify registry, security context, and application command.

Explanation:

- `500m` = **0.5 CPU** requested for scheduling/resource accounting.
- `1500m` = **1.5 CPU** maximum CPU bandwidth, typically translated by the runtime into a cgroup quota.
- Hard CPU caps are verified via the **container's cgroup**, not inferred from requests.
- The JVM may report an **integer** via `availableProcessors()`; with fractional quotas, conversion/rounding rules depend on JDK version, cgroup/cpuset, and flags.
- CPU requests may be reflected as shares/weights by the runtime, yet **are not hard caps on their own**.

### 10.1. Inspecting the Pod Spec After Admission Processing

Example with appropriate access permissions:

~~~bash
kubectl get pod java-cpu-demo -n YOUR_NAMESPACE -o yaml
kubectl describe pod java-cpu-demo -n YOUR_NAMESPACE
~~~

`YOUR_NAMESPACE` is a placeholder to replace with a real namespace; commands are shown as **syntax templates**, not run against a real cluster. Admission controllers, LimitRanges, or cluster policies may add/modify defaults compared to the original YAML. Therefore, inspect the **actual Pod spec** when explaining logs.

### 10.2. Entering the Exact Container to Read JVM and Cgroups

~~~bash
kubectl exec -n YOUR_NAMESPACE java-cpu-demo -c app -- \
  java -XshowSettings:system -version
~~~

This is a sample command for an image with a Java launcher on `PATH`. A distroless/JRE image may lack `sh`, `jcmd`, or tools; do not conclude a container lacks CPU limits simply because a shell is missing.

If a shell and cgroup v2 read permissions exist, you can use:

~~~bash
kubectl exec -n YOUR_NAMESPACE java-cpu-demo -c app -- \
  sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
~~~

**Verify the exact container**: a pod may have sidecars or init containers with different resources. Container/ancestor cgroup paths can affect the real budget. Do not run commands against a different container and extrapolate to the main JVM.

### 10.3. CPU Metrics After Startup

`kubectl top pod` or Prometheus/container metrics can provide usage/working set; to diagnose **CPU throttling**, you need corresponding time series (e.g., cAdvisor counters for quota/throttled time), not just an instantaneous CPU usage sample. CPU quotas can elevate tail latency even when average usage looks low.

## 11. `UseContainerSupport`: Understanding Its Meaning Properly

On HotSpot/Linux supporting container metrics:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseContainerSupport|ActiveProcessorCount'
~~~

Normally `UseContainerSupport` is enabled by default and can be disabled via `-XX:-UseContainerSupport`. However, the flag **being true** only proves **the detection feature is allowed to run**; it does not prove:

- The JVM is definitely in Docker/Kubernetes.
- The runtime has a cgroup CPU hard limit.
- The JVM accurately detected cgroups v2.
- The reported CPU count is the kernel's exact quota.
- Thread pools use each CPU-time slot accurately.

### 11.1. Do Not Disable Container Awareness Just to Fix a Number

~~~bash
java -XX:-UseContainerSupport -jar app.jar
~~~

The command above **disables container detection** on supported platforms, potentially causing the JVM to rely on host resources and pick heap/thread defaults ill-suited for the container. Do not treat it as a production "trick to give the app more CPU." If comparison is needed, test only in controlled benchmarks/diagnostics.

### 11.2. The Flag May Not Exist Outside Linux

On the **Windows HotSpot JDK** used to test this article, `HotSpotDiagnosticMXBean.getVMOption("UseContainerSupport")` threw an **option does not exist** error, even though `ActiveProcessorCount` and GC worker settings existed. Similarly, `-Xlog:os+container` was not registered on that VM build.

**Lesson:** Java code or startup scripts supporting multiple OSes must **check whether an option/tag exists before reading/enabling it**. Do not use a missing-flag error to infer container CPU quota. If it genuinely needs to run on Linux, test inside the exact Linux image.

### 11.3. How to View Flags on Windows

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String "ActiveProcessorCount|ParallelGCThreads|ConcGCThreads"
~~~

On Linux, add `UseContainerSupport` to the pattern where supported. Flag output shows **values inside the JVM**, not a full replacement for cgroup files.

## 12. `ActiveProcessorCount`: Override for Diagnostics, Not a CPU Limit

`-XX:ActiveProcessorCount=N` sets the number of processors HotSpot uses when sizing default thread pools (GC, `ForkJoinPool`, and certain other components). Oracle JDK 25 also states this flag **remains effective when container support is disabled**.

Example:

~~~bash
java -XX:ActiveProcessorCount=2 -XX:+UseG1GC -jar app.jar
~~~

This command can cause:

- `Runtime.availableProcessors()` to return `2`;
- G1 to pick default parallel/concurrent worker counts for that assumed CPU level (unless worker flags are overridden);
- Certain concurrency defaults to change.

It **does not**:

- Set `cpu.max` or change Kubernetes CPU limit.
- Grant 2 dedicated cores.
- Prevent OS throttling.
- Force every `Executor`/thread pool to have exactly 2 threads.
- Replace monitoring actual CPU requests/limits.

### 12.1. What If Both `ActiveProcessorCount` and GC Thread Flags Are Set?

~~~bash
java -XX:+UseG1GC \
  -XX:ActiveProcessorCount=2 \
  -XX:ParallelGCThreads=4 \
  -XX:ConcGCThreads=1 \
  -jar app.jar
~~~

Here the JVM uses **2 active processors** as input to certain ergonomics, yet **`ParallelGCThreads` was explicitly set to 4**. You cannot infer "active CPU=2 so every GC thread flag=2." And if the container only has a 1-CPU-equivalent quota, GC can still be throttled when many workers are active.

### 12.2. Why Not Use This Flag to "Fix" Every Case?

When the JVM reports the wrong value, temporarily setting `ActiveProcessorCount` can be an appropriate **ergonomics control measure** once evidence exists. Still, find the root cause: JDK missing cgroup v2 support, container lacking a limit, inherited cpuset, ancestor cgroup constraint, launcher passing old flags, or CPU request mistaken for quota.

Without verifying the source, overriding a number can mask a misconfiguration or create additional CPU contention.

## 13. Runnable Java 17+ Program: Observing JVM-Visible CPUs

This hands-on section provides **one standalone Java program**. It intentionally avoids reading `/sys/fs/cgroup` directly because those files are **Linux-specific**, whereas Java source needs to run cleanly on both Windows dev machines and Linux.

The program:

- Prints `Runtime.availableProcessors()`.
- Prints `OperatingSystemMXBean.getAvailableProcessors()` from the Java Management API.
- Reads HotSpot VM options `ActiveProcessorCount`, `ParallelGCThreads`, and `ConcGCThreads` via `HotSpotDiagnosticMXBean`.
- Checks `Runtime.maxMemory()` is positive and does not exceed the explicit `-Xmx128m` limit.
- **Does not print `UseContainerSupport`**, because that option may be absent on Windows/other VMs.
- Uses fixed flags so the example has **deterministic stdout**; confirming actual container CPU quota is done via **Linux logs/cgroups** in sections 5–12.

**Portability limit:** `com.sun.management.HotSpotDiagnosticMXBean` resides in module `jdk.management` and is present on matching HotSpot JDKs; other VMs may not provide identical flags. This is a diagnostic example suited to HotSpot, not a portable way to obtain cgroup CPU limits across every Java runtime.

Save the exact file **`ContainerCpuDiagnosticsDemo.java`**:

~~~java
import com.sun.management.HotSpotDiagnosticMXBean;
import java.lang.management.ManagementFactory;

public final class ContainerCpuDiagnosticsDemo {
    static String option(String name) {
        HotSpotDiagnosticMXBean bean = ManagementFactory.getPlatformMXBean(
                HotSpotDiagnosticMXBean.class);
        return bean.getVMOption(name).getValue();
    }

    public static void main(String[] args) {
        int visibleCpus = Runtime.getRuntime().availableProcessors();
        int osBeanCpus = ManagementFactory.getOperatingSystemMXBean()
                .getAvailableProcessors();
        long heapCap = Runtime.getRuntime().maxMemory();
        System.out.println("runtime-cpus=" + visibleCpus);
        System.out.println("os-mxbean-cpus=" + osBeanCpus);
        System.out.println("active-processor-count=" +
                option("ActiveProcessorCount"));
        System.out.println("parallel-gc-threads=" +
                option("ParallelGCThreads"));
        System.out.println("concurrent-gc-threads=" +
                option("ConcGCThreads"));
        System.out.println("max-heap-positive=" + (heapCap > 0));
        System.out.println("max-heap-at-most-128MiB=" +
                (heapCap <= 128L * 1024 * 1024));
    }
}
~~~

### 13.1. Compilation

~~~bash
javac --release 17 -encoding UTF-8 ContainerCpuDiagnosticsDemo.java
~~~

### 13.2. Run with Explicit Values

~~~bash
java -XX:+UseG1GC \
     -XX:ActiveProcessorCount=2 \
     -XX:ParallelGCThreads=2 \
     -XX:ConcGCThreads=1 \
     -Xms64m -Xmx128m \
     -Xlog:gc+init=info:file=gc-init.log \
     ContainerCpuDiagnosticsDemo
~~~

The syntax above is POSIX shell with `\` line continuation. On Windows PowerShell:

~~~powershell
javac --release 17 -encoding UTF-8 ContainerCpuDiagnosticsDemo.java
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -XX:ParallelGCThreads=2 -XX:ConcGCThreads=1 -Xms64m -Xmx128m "-Xlog:gc+init=info:file=gc-init.log" ContainerCpuDiagnosticsDemo
~~~

### 13.3. Verified Exact Stdout

~~~text
runtime-cpus=2
os-mxbean-cpus=2
active-processor-count=2
parallel-gc-threads=2
concurrent-gc-threads=1
max-heap-positive=true
max-heap-at-most-128MiB=true
~~~

The program compiled successfully with `javac --release 17 -encoding UTF-8` and ran on the available HotSpot JDK; the **seven lines** above match actual output.

### 13.4. Understand Clearly Why This Stdout Is Always 2

When running the command above, we **intentionally set** `ActiveProcessorCount=2` and GC worker flags. The seven lines prove only that the JVM **accepted the flags and APIs returned matching values**. They **do not prove** kernel cgroup CPU quota=2 or that the machine runs inside Docker.

To verify real container detection:

1. On a Linux container, run **a pass without** `ActiveProcessorCount`.
2. Check `-XshowSettings:system`.
3. Check `-Xlog:os+container=trace` on HotSpot supporting that tag.
4. Cross-check `cpu.max`/`cpu.stat`/`cpuset.cpus.effective` in the exact cgroup.
5. Only afterward consider overrides for benchmarking/tuning.

### 13.5. Verifying via the GC Init Log

After the demo:

~~~bash
grep -E 'CPUs:|Parallel Workers:|Concurrent Workers:' gc-init.log
~~~

In our Windows JDK test environment, the logfile contained:

~~~text
CPUs: 28 total, 2 available
Parallel Workers: 2
Concurrent Workers: 1
~~~

This excerpt **omits timestamp/tag prefixes** and is merely an environmental observation, **not a fixed expected output across all hosts**. It confirms GC init saw 2 available CPUs, 2 parallel workers, and 1 concurrent worker per the flags. **The host count 28** comes from the test machine, not a CPU count seen by every JVM.

## 14. How to Observe in Real Docker/Linux Without Overriding CPU Detection

### 14.1. Create a Quota-Limited CPU Control Run

With a valid Docker environment and appropriate permissions:

~~~bash
docker run --rm --cpus=1.5 \
  YOUR_JDK_IMAGE \
  java -XshowSettings:system -version
~~~

- `--cpus=1.5` tells the container engine to set a CPU bandwidth quota equivalent to about **1.5 CPUs**.
- `YOUR_JDK_IMAGE` must be a real image containing a Java launcher supporting the active architecture/platform.
- This example is purely a **procedure template**; this article did not run Linux Docker containers in the verification environment.
- `Effective CPU Count` is typically an **integer computed by the JVM**, not float output `1.5`; calculation depends on JVM/version.
- Add a run without `--cpus`, keeping everything else identical, to compare.

### 14.2. Inspect JVM Trace Under the Same Quota

~~~bash
docker run --rm --cpus=1.5 \
  YOUR_JDK_IMAGE \
  java -Xlog:os+container=trace -version
~~~

Use only with supported Linux/HotSpot images. If the output shows no quota, check what limit the real container was granted, cgroup v1/v2, and permissions/mounts.

### 14.3. Check Further from Cgroups

If the image has `sh` and cgroup v2 files at the expected location:

~~~bash
docker run --rm --cpus=1.5 \
  --entrypoint sh YOUR_JDK_IMAGE \
  -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
~~~

This example requires an image with `/bin/sh`. For distroless images, use a debug environment/metrics reader permitted by the platform; **do not modify immutable production runtime images** just to get shell access. Do not assume files sit at the cgroup root if runtime mounts differ.

### 14.4. Conditions for Fair Comparison

Do not compare:

- JDK 17 on host vs. JDK 25 inside container;
- a quota-limited container vs. a host control run lacking equivalent CPU affinity;
- `ActiveProcessorCount` flags enabled on one side and disabled on the other;
- different workloads or different image dependencies;

and then conclude the difference is due to container CPU detection. Pin **JDK build, image, flags, CPU quota, cgroup mode, and measurement window**.

## 15. When the Program Is Already Running: `jcmd` and VM Diagnostics

In a running JVM, when attach is permitted:

~~~bash
jcmd PID VM.info
jcmd PID VM.flags
jcmd PID VM.command_line
~~~

**Replace `PID` with the real process ID**. `jcmd` requires matching runtime/tools/permissions and usually must run from the same host or authorized context. In Kubernetes, `jcmd` may be missing in minimal runtime images; diagnostic tooling in a managed environment can be used instead of altering production images.

### 15.1. `VM.info`

On Linux/HotSpot with container awareness, `VM.info` may include a section equivalent to:

~~~text
container (cgroup) information:
    container_type: cgroupv2
    active_processor_count: 2
    cpu_quota: ...
    cpu_period: ...
~~~

This is an **illustrative format**, not an actual dump captured from a pod. Field names/fields depend on JDK. It helps inspect the runtime **after startup**, especially when a service entrypoint adds many flags/env vars differing from test commands.

### 15.2. `VM.flags`

Helps identify flag values the JVM is using, including supported overrides. If a script injects `ActiveProcessorCount` via `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`, runtime values may differ from initial expectations.

### 15.3. `VM.command_line`

Helps verify the actual JVM command line used, though it may contain **sensitive paths/tokens/parameters** depending on deployment. Collecting/logging command lines must obey security policies; never send raw output containing credentials to unauthorized channels.

### 15.4. Do Not Change Settings Mid-Incident Without Basis

The goal of this article is **observation**, not modifying a JVM while production is under load. `jcmd VM.log` can configure dynamic logging on supported JVMs, yet requires authorization and overhead checks. Prefer startup flags or bounded measurement campaigns rather than leaving verbose tracing on unconditionally.

## 16. Cross-Checking Four Diagnostic Sources

Build a table for **the exact process/container at the same timestamp**:

| Source | Example value | Permitted conclusion |
| --- | --- | --- |
| Kubernetes Pod spec | `limits.cpu=1500m` | Kubernetes intends to apply a 1.5 CPU limit |
| Linux cgroup v2 `cpu.max` | `150000 100000` | Kernel quota at that cgroup equals 1.5 CPUs |
| HotSpot `-XshowSettings:system` | `Effective CPU Count: 2` | JVM derived/is using count 2 for ergonomics |
| Java `availableProcessors()` | `2` | Application sees JVM CPU count 2 |
| `-Xlog:gc+init` | `Parallel Workers: 2` | G1 initializes this many parallel workers |
| `cpu.stat` over time | `Δnr_throttled > 0` | Throttling occurred during measurement interval at the relevant accounting level |

These are **logically consistent hypothetical values**, not direct observations of a single deployed container.

### 16.1. What If They Do Not Match?

Differences **do not automatically prove a bug**:

- Quota is 1.5 CPUs yet `availableProcessors` needs an integer; 2 may be used per a runtime's heuristic.
- Cpuset has 4 logical CPUs yet quota is only 1.5 CPUs.
- G1 may use fewer than active count due to heap or ergonomics.
- CPU request 0.5 differs from CPU limit 1.5.
- `ActiveProcessorCount` was overridden so `availableProcessors` does not reflect initial cgroup detection.
- Information was read from a **parent cgroup or a different container**.
- JDK update/version has a different algorithm for computing active CPUs.

Find the **exact source of discrepancy** before changing flags.

## 17. CPU Request/Weight Is Not Automatically a Hard CPU Count

Many older documents describe how the JVM used `cpu.shares`/`cpu.weight` to estimate active processor count. **This behavior changed across JDK releases and backports**, especially in modern JDKs where shares/weights are no longer interpreted as a hard CPU limit for active processor count in the old way.

Therefore:

- Do not assume `cpu.shares / 1024` always equals `availableProcessors`.
- Do not assume `cpu.weight / 100` is the CPU count.
- Do not assume Kubernetes CPU **requests** determine GC thread count via a fixed formula.
- Do not copy guides written for old Java 8 updates straight onto JDK 17/21/25.
- Do not use internal or removed compatibility flags to restore the old heuristic.

### 17.1. When a Container Has Only a CPU Request and No CPU Limit

A Pod may be configured with a request, e.g., `500m`, and **no hard quota**. In an environment with idle CPU, it can use more than 0.5 CPU. If the JVM relies on cpuset/host count, `availableProcessors()` can exceed 1.

That does not mean "the JVM is disrespecting the request." A request is a **scheduling/resource-sharing signal**, not a hard cap by default. If the business wants lower JVM concurrency even without a hard quota, consider `ActiveProcessorCount=N` with thorough performance testing, without pretending the kernel enforced a quota.

### 17.2. When an Old JDK Handles Shares Differently

Do not compare from memory. Record `java -version`, vendor, update/build, cgroup v1/v2, and startup flags, then consult documentation/issues for that exact release. Some changes were **backported**, so behavior cannot be inferred solely from the major Java version.

## 18. Analyzing CPU Throttling: JVM Logs Are Only Half the Story

### 18.1. Why Can't `availableProcessors()` Reveal Throttling?

`availableProcessors()` is a **number describing CPU capability/ergonomics at read time**. Throttling is a **time-based phenomenon**: the cgroup exhausted its CPU time quota during some window and got restricted.

A process can report `availableProcessors()=2` yet:

- Experience zero throttling because the workload is light.
- Experience continuous throttling because actual CPU quota is lower than workload demand.
- Be slow due to host CPU contention despite having no hard quota cap.
- Be slow due to database/network rather than CPU.
- Be constrained by cpuset/affinity differing from quota.
- Have more runnable threads than available CPUs.

### 18.2. Time Series Are Needed

Example reading cgroup v2 before/after a loaded workload:

~~~bash
cat /sys/fs/cgroup/cpu.stat
# Run observed workload over a controlled interval
cat /sys/fs/cgroup/cpu.stat
~~~

Compare `nr_throttled` and `throttled_usec` between the two samples. Do not use a cumulative value since container start to infer how much a specific request was delayed. When multiple processes share one cgroup, counters belong to the **cgroup**, not isolated to the Java process.

With Prometheus/container monitoring, cross-check:

- Total CPU seconds/usage rate.
- CFS periods and throttled periods.
- Throttled time rate per corresponding metrics.
- CPU quotas/limits/requests and node contention.
- Application p95/p99 latency.
- JVM GC pauses/thread pool queues.

### 18.3. High Throttling and GC

If `ParallelGCThreads` or thread pools are too large relative to CPU quota, many runnable threads contend for the same quota; GC stop-the-world pauses can lengthen in wall time. However, do not **immediately** lower GC threads or raise `ActiveProcessorCount`. Determine:

1. How many CPUs does the JVM see?
2. Is there an override?
3. How many workers does G1 actually use?
4. What are the quota/cpuset from cgroups?
5. Is throttling occurring per the counters?
6. Is heap pressure triggering frequent GCs?
7. Are application thread pools too large?

**CPU starvation** can slow down both the application and concurrent GC; the solution may lie in **CPU limits/requests, heap sizing, thread pools, GC tuning, or workload design**, depending on measurements.

## 19. Typical Failure Scenarios and How to Handle Them

### Scenario A – Host 32 CPUs, Pod Limit 2 CPUs, JVM Reports 32

**Possibilities:** HotSpot failed to read quota; cgroups v2 unsupported by old JDK; `UseContainerSupport` disabled; cgroup mount/path unrecognized; container lacks the expected quota; or output was captured from the host by mistake.

Investigate:

1. Verify `java -version` inside the exact pod.
2. Read the Pod spec after admission.
3. Read `cpu.max` or v1 quota/period from the exact cgroup.
4. Run `-XshowSettings:system` and `-Xlog:os+container=trace`.
5. Check `UseContainerSupport` and `ActiveProcessorCount`.
6. If the runtime lacks cgroups v2 support, upgrade the JDK to a supported version/suitable backport.
7. If temporary ergonomics control is needed, consider `ActiveProcessorCount=2` after verification, **without treating it as fixing cgroups**.

### Scenario B – JVM Reports 2 CPUs, Pod Still Gets Throttled

**Possibilities:** CPU load exceeds quota, too many runnable threads, GC/concurrent work contention, or ancestor/pod-level quota impacts. `availableProcessors()=2` does not guarantee the pod won't be throttled.

Resolution: measure `cpu.stat` time series, request latency, GC workers, thread pools, and node contention. If the real workload needs more CPU, optimize or allocate more CPU per policy; do not merely tweak log flags.

### Scenario C – Running on Windows: `No metrics available`

**Do not assume it's a bug.** `-XshowSettings:system`/`-Xlog:os+container` have OS/JDK support scopes; Windows tests showed no container metrics and a tag warning for `os+container`. Use GC init logs, Java APIs, and Windows/Windows Container metrics systems if applicable, instead of trying to read `/sys/fs/cgroup`.

### Scenario D – Cgroup v2 `cpu.max = max 100000`

Meaning: **no CPU bandwidth quota at that cgroup level**. Cpuset, node contention, CPU weights, ancestor constraints, and application-level throttling may still apply. Do not infer "infinite CPU." Check orchestration sources before manually overriding `ActiveProcessorCount`.

### Scenario E – CPU Request 500m, JVM Returns 8 CPUs

If the pod has no CPU limit, the JVM returning 8 can be valid under **current cpuset/host/VM heuristics**. A 500m CPU request is not a 0.5 CPU limit. If you want to cap default pool sizes to match a performance profile, that is a tuning decision **separate** from container quota.

### Scenario F – Seeing `cpu.weight=100`, Operator Concludes 100 CPUs

Wrong. Weight is a relative weight among contending cgroups. You need `cpu.max` or cpuset and real CPU metrics, not treating weight as core count.

### Scenario G – Pod's CPU Limit Was Raised, Yet `availableProcessors()` Didn't Change

Possibilities: the JVM computed the count at startup or caches/ergonomics do not auto-refresh upon cgroup changes; or explicit flags are overriding. **Do not assume every JVM immediately changes heap/worker counts upon hot cgroup quota updates.** Check the exact JDK version and test restart/rollout procedures if policy requires.

### Scenario H – Missing Diagnostics Because of a Distroless Image

An image lacking `bash`/`jcmd`/`cat` does not mean it lacks container support. Use startup logs, authorized orchestration/sidecar metrics, or policy-approved debug containers, yet **do not alter immutable runtime images** just to run a demo command.

## 20. CPU and Memory Detection Are Two Different Problems

A container-aware JVM can also use cgroup **memory limits** to set ergonomics/heap size. However:

- CPU quota/limit does not directly determine `-Xmx`.
- Cgroup v2's `memory.max` is a memory limit, not a CPU quota.
- `-Xmx` limits only Java heap; the JVM also has metaspace, native memory, thread stacks, code cache, and direct buffers.
- Setting `-Xmx` to 100% of the container memory limit can cause OOMKill due to native overhead.
- `UseContainerSupport` can affect both CPU and memory detection, so disabling it has broader impact than "tweaking CPU count."
- When investigating CPU only, do not alter heap flags without memory pressure data.

The example program in section 13 sets `-Xmx128m` solely to verify a **heap cap** under an explicit byte bound; it does not sample cgroup memory limits. Thus `max-heap-at-most-128MiB=true` **does not** prove a Linux container was allocated 128 MiB of RAM.

## 21. Building a Reproducible Verification Workflow in CI or Staging

A solid procedure to test JVM container awareness:

~~~text
1. Select the exact Linux JDK image and record version/vendor/build.
2. Record Docker/Kubernetes CPU request/limit, cpuset, and policy.
3. Launch the JVM without an ActiveProcessorCount override.
4. Capture -XshowSettings:system in startup diagnostics.
5. Capture -Xlog:os+container=trace short-term when deep analysis is needed.
6. Capture -Xlog:gc+init=info to see workers/CPU count used by the JVM.
7. Read cgroup v1/v2 CPU quota, cpuset, and cpu.stat for the exact process.
8. Run a loaded workload, measuring usage/throttling over time.
9. Compare JVM availableProcessors, CPU limit, and request latency.
10. If mismatched, diagnose JDK/cgroup/override before tuning.
11. Test ActiveProcessorCount only as an intentional independent variable.
12. Save results; do not log credentials or sensitive operational data.
~~~

### 21.1. Suggested Test Matrix

| Case | Cgroup condition | What to observe |
| --- | --- | --- |
| A – No hard quota | `cpu.max = max ...` or v1 quota `-1` | How the JVM relies on cpuset/OS/heuristics |
| B – 1 CPU quota | `100000 100000` | JVM effective count and GC worker defaults |
| C – 1.5 CPU quota | `150000 100000` | Rounding/active count rules of the specific JDK |
| D – Narrow cpuset | Perhaps only 2 logical CPU IDs | How JVM and OS reflect affinity |
| E – Different weight | Quota/cpuset unchanged, weight changed | Weight info does not mean hard limit |
| F – Manual override | `ActiveProcessorCount=2` | JVM APIs/GC flags change while kernel quota stays fixed |
| G – cgroup v1/v2 | Same nominal quota, different kernel/provider | Whether detection and log formats match |
| H – High CPU load | Cgroup with explicit quota | How throttling increases over the time interval |

**You do not need** to spin up real Pods in production for this lesson. Run in CI/staging with proper permissions; do not impose CPU stress onto shared nodes or customer workloads.

### 21.2. Why Re-Test After Upgrading the JDK?

Ergonomics and container support changed across JDK releases. When upgrading from JDK 17 → newer JDKs, things that can change include:

- How cgroups v1/v2 are read.
- Rules for computing active CPU count from quota/cpuset.
- How shares/weights and processor counts without quotas are handled.
- Default GC/thread pool sizing.
- Log lines/diagnostic fields.
- JVM option availability per OS.

Sustainable lessons do not hardcode "Java N always takes `requests.cpu` divided by 1000" or "every JDK prints an identical log template." Treat **commands + cgroup evidence + runtime metrics** as the source of truth.

## 22. Common Misconceptions to Eliminate

| Misconception | Why it is wrong | Proper check |
| --- | --- | --- |
| "`UseContainerSupport=true` means the JVM is in a container" | Flag only permits detection | Check provider/cgroup/Pod spec |
| "`-Xlog:os+container=trace` runs on all OSes" | Linux-specific tag/feature per VM build | Check `-Xlog:help`, run in Linux HotSpot |
| "`No metrics available` means no quota" | OS/JDK may not support metrics | Check kernel/runtime and exact JDK update |
| "`availableProcessors=2` means 2 dedicated cores" | Count JVM uses for heuristics | Cross-check quota/cpuset/scheduler |
| "`ActiveProcessorCount=2` sets cgroup CPU limit=2" | Flag only overrides JVM count | Inspect `cpu.max`/limits |
| "CPU request 500m is a 0.5 core hard cap" | Request differs from limit | Check Pod requests/limits |
| "`cpu.weight=100` is 100 CPUs" | Weight is relative priority | Check quota/cpuset |
| "`cpu.max = max 100000` means infinite hardware" | Only no quota at that cgroup | Check ancestors/cpuset/contending pods |
| "Cpuset 0-3 means a 4-CPU quota" | Cpuset is set of runnable CPUs | Also read `cpu.max` |
| "Quota 150000/100000 must print 1.5 processors" | JVM CPU count is integer | Inspect actual JDK heuristics |
| "GC parallel workers always equal available CPUs" | GC ergonomics/explicit flags differ | Check GC init flags and worker logs |
| "`ParallelGCThreads=8` means 8 real CPUs" | Runnable threads differ from CPU quota | Measure throttling/CPU time |
| "Seeing 28 host CPUs means the pod has 28 CPUs" | Host and container differ | Inspect inside container |
| "One `cpu.stat` read suffices for an incident" | Counters are cumulative | Measure delta over time |
| "v1 `throttled_time` and v2 `throttled_usec` share units" | One is typically ns, one is µs | Read cgroup version docs |
| "Just upgrading the JDK eliminates CPU throttling" | Quota/CPU contention still exists | Measure workloads and resources |
| "No `sh` in the image means no cgroups" | Minimal image lacks tools | Use orchestration diagnostics |
| "Disabling `UseContainerSupport` optimizes the JVM in pods" | May adopt overly large host ergonomics | Measure and keep suitable detection |
| "JDK 10 supports cgroup v2 fully like JDK 25" | Support was added/backported later | Check updates/releases |
| "GC log CPU available is the quota" | May be overridden by `ActiveProcessorCount` | Check flags and cgroups |
| "No throttling yet slow requests means CPU isn't involved" | CPU contention/affinity can still affect | Measure OS scheduler/CPU usage and app profiling |
| "Windows results prove Linux container behavior" | Windows lacks the same cgroup tags | Run Linux integration tests |
| "One CPU count suffices to verify container awareness" | Multiple sources of evidence required | Pod spec + cgroup + JVM + metrics |

## 23. Self-Check Questions with Answers

**Question 1.** Which Java version marked the `UseContainerSupport` container resource detection improvement in HotSpot?

**Answer:** **Java 10** (JDK-8146115) is the relevant milestone in this article; the mechanism continues to be updated in modern JDKs.

**Question 2.** Which command is suggested by Oracle for detailed container logs on HotSpot/Linux?

**Answer:** `java -Xlog:os+container=trace -version`.

**Question 3.** Can `-Xlog:os+container=trace` be required on a Windows JDK?

**Answer:** No. The tag may not exist; on the tested Windows JDK it emitted a warning that no tag set matched.

**Question 4.** Which command prints the JVM's Operating System Metrics table?

**Answer:** `java -XshowSettings:system -version`, when the VM/platform supports appropriate metrics.

**Question 5.** Does `No metrics available for this platform` prove the container has no CPU quota?

**Answer:** No. The JDK/OS/cgroups version might not support it, or mounts/permissions prevent reading; check other sources.

**Question 6.** How much CPU bandwidth does `cpu.max = 200000 100000` equal?

**Answer:** About **2 CPUs** (200000/100000), not two dedicated physical CPUs.

**Question 7.** What does `cpu.max = max 100000` mean?

**Answer:** No hard bandwidth quota at that cgroup level; other limits may still exist.

**Question 8.** With `cpu.max = 150000 100000`, must the JVM return `availableProcessors()=1.5`?

**Answer:** No. The API returns an integer; conversion rules belong to the specific JDK/runtime.

**Question 9.** Is `cpu.weight` an absolute CPU limit?

**Answer:** No. It is a relative weight dividing CPU under contention.

**Question 10.** Is Kubernetes `requests.cpu: 500m` a 500m limit?

**Answer:** No; it is only a request. Limits must be checked in `limits.cpu`/cgroups and admission policies.

**Question 11.** What does `cpuset.cpus.effective=0-3` say?

**Answer:** Tasks are allowed to run on four logical CPU IDs. It does not define CPU time quota.

**Question 12.** Can looking only at `Runtime.availableProcessors()=2` prove Docker limit=2?

**Answer:** No. It could be due to `ActiveProcessorCount`, affinity, or JVM heuristics.

**Question 13.** Does `-XX:ActiveProcessorCount=2` edit Linux `cpu.max`?

**Answer:** No; it is a JVM-only override for CPU count/ergonomics.

**Question 14.** Why did the Java demo output `parallel-gc-threads=2`?

**Answer:** Because the run command **explicitly set** `-XX:ParallelGCThreads=2`.

**Question 15.** Does `Runtime.maxMemory()` indicate CPU quota on its own?

**Answer:** No. That is Java heap information, unrelated directly to CPU quota.

**Question 16.** Which file does cgroup v2 use to monitor CPU throttling?

**Answer:** `cpu.stat`, checking `nr_throttled` and `throttled_usec` plus related fields when present.

**Question 17.** Why is reading `cpu.stat` twice better than once?

**Answer:** To compute deltas over a workload interval; counters are cumulative and do not describe a current request alone.

**Question 18.** Do cgroup v1 `throttled_time` and cgroup v2 `throttled_usec` use the same unit?

**Answer:** No. v1 usually reports nanoseconds; v2 reports microseconds.

**Question 19.** If Windows lacks the `UseContainerSupport` option, can `ActiveProcessorCount` still be used?

**Answer:** Potentially yes; in the tested Windows JDK, `ActiveProcessorCount` existed and the program received 2. Just do not infer Linux container support from it.

**Question 20.** When is `jcmd PID VM.info` useful?

**Answer:** When inspecting a running JVM, including its container section if supported by platform/JDK; use proper permissions and mind sensitive data.

**Question 21.** Why does a pod still suffer CPU throttling even though the JVM accurately reports 2 CPUs?

**Answer:** Workload/GC/concurrency may demand more than the quota, or ancestor constraints apply; an accurate CPU count does not guarantee sufficient CPU time.

**Question 22.** When only a CPU request exists without a limit, is a JVM reporting host/cpuset count automatically broken?

**Answer:** Not necessarily. Request is not a hard cap; consider policy/runtime/JDK algorithm.

**Question 23.** Can JDK 10 detect cgroups v2 identically to JDK 17+?

**Answer:** No. v2 support was added later and backported in specific update releases.

**Question 24.** Which sources are needed before concluding the JVM understood the CPU limit properly?

**Answer:** **Pod/container config**, **actual cgroup v1/v2**, **JVM diagnostics**, and **usage/throttling metrics over time**, plus JDK version/flags.

## 24. Concise Operational Checklist

Before reporting "the JVM detected the wrong container CPU," verify:

1. **Exact Java process/container/pod/namespace**?
2. **JDK vendor/version/update and OS**?
3. **Does the JVM support Linux container metrics/cgroup v2**?
4. **Is `UseContainerSupport` available/enabled on HotSpot/Linux**?
5. **Is `ActiveProcessorCount` overridden via args, env, or launcher**?
6. **What are the real CPU request and CPU limit after admission**?
7. **Cgroup v1 or v2**, and are paths/mounts resolved accurately?
8. **Is quota/period** finite or unlimited?
9. **What is the effective cpuset/affinity** for the process?
10. **Are shares/weight** relative priority or are you mistaking them for a hard limit?
11. **Does `-XshowSettings:system`** show valid provider and CPU fields?
12. **Does `-Xlog:os+container=trace`** have the supported tag and cgroup detection details?
13. **What do `-Xlog:gc+init=info`** report for available CPUs/GC workers?
14. **Does `Runtime.availableProcessors()`** match JVM flags?
15. **Is there `cpu.stat` delta/throttling data** during the slowdown window?
16. **Are there parent/pod-level cgroup limits** not shown in child files alone?
17. **Is node CPU contention** occurring?
18. **Are GC/JIT/ForkJoin/executor thread pools** exceeding the CPU budget?
19. **Have logging overhead/retention/security** been considered when enabling trace?
20. **Did you re-test with default JVM without overrides before tuning**?
21. **Did you compare the same JDK image, workload, quota, and environment**?
22. **Did you clearly distinguish executed output from illustrative examples**?
23. **Is there a plan to upgrade old JDKs to a supported release** instead of relying on obsolete flags?
24. **After config changes, did you verify JVM count, cgroup limit, throttling, and application latency**?

## 25. Official References That Still Apply

1. [Oracle Java SE 10 – java launcher](https://docs.oracle.com/javase/10/tools/java.htm): original docs on `UseContainerSupport` and `ActiveProcessorCount` at the Java 10 milestone.
2. [Oracle Java SE 17 – java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): related JVM options and unified logging.
3. [Oracle Java SE 25 – java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:-UseContainerSupport` Linux-only, `-Xlog:os+container=trace`, and `-XX:ActiveProcessorCount` still apply.
4. [OpenJDK – JDK-8146115](https://bugs.openjdk.org/browse/JDK-8146115): container detection/resource configuration and Java 10 origin.
5. [OpenJDK – JDK-8230305](https://bugs.openjdk.org/browse/JDK-8230305): cgroups v2 support added to HotSpot.
6. [OpenJDK – JDK-8281571](https://bugs.openjdk.org/browse/JDK-8281571): changes regarding how the JVM handles CPU shares/cgroups and active processor count.
7. [Kubernetes – Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU requests/limits and enforcement.
8. [Kubernetes – About cgroup v2](https://kubernetes.io/docs/concepts/architecture/cgroups/): notes on cgroups v2, compatible JDK versions, and kernel requirements.
9. [Linux Kernel – Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `cpu.weight`, `cpuset.cpus.effective`.
10. [Linux Kernel – CFS Bandwidth Control](https://docs.kernel.org/scheduler/sched-bwc.html): quota/period, bandwidth, and throttling principles in Linux.
11. [Red Hat – Java 17: What's new in OpenJDK's container awareness](https://developers.redhat.com/articles/2022/04/19/java-17-whats-new-openjdks-container-awareness): `-XshowSettings:system`/`VM.info` examples, cgroups v1/v2, and container-aware MXBeans.
12. [Red Hat – How to use Java container awareness in OpenShift 4](https://developers.redhat.com/articles/2024/03/14/how-use-java-container-awareness-openshift-4): comparing container-aware output with host outputs such as `lscpu`.
13. [Java SE 17 – Runtime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html): `availableProcessors()` and `maxMemory()`.
14. [Java SE 17 – OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): `getAvailableProcessors()`.
15. [Java SE 17 – HotSpotDiagnosticMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): how to read supported VM options.
16. [Oracle Java SE 17 – jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `VM.info`, `VM.flags`, `VM.command_line`.

**Final summary:** HotSpot's ability to understand Docker/Linux container CPU limits improved starting in Java 10 and continued evolving in modern JDKs. To **observe** rather than guess, use **`-XshowSettings:system`** and **`-Xlog:os+container=trace` on supported Linux/HotSpot**, then cross-check **`cpu.max`/`cpu.stat`/cpuset**, **`Runtime.availableProcessors()`**, **`-Xlog:gc+init=info`**, JDK flags, and **Kubernetes requests/limits**. Distinguish quota from weight, JVM-visible CPUs from CPUs actually granted by the scheduler, and CPU count from throttling over time. **`ActiveProcessorCount` only overrides JVM ergonomics; it does not set a container's hard CPU limit.**