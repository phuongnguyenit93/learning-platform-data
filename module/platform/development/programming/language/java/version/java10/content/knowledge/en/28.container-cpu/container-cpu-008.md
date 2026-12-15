# Distinguishing JVM-Detected CPU Count from OS-Enforced Limits in Containers

> **Java 10 — CPU in containers.** Since **JDK 10**, HotSpot on Linux has been able to detect certain container resource limits, including CPU, thanks to enhancement JDK-8146115 and the `-XX:+UseContainerSupport` option. However, **`Runtime.getRuntime().availableProcessors()` returns an integer describing the number of processors the JVM is told are available**; it is **not** a measure of idle CPUs, **not** an exclusive physical core count, and **not** a modification to the limits enforced by the Linux kernel. The kernel still decides which CPUs may run, the cgroup CPU budget, and when the process is throttled. This guide properly interprets those limit layers on modern JDKs, avoiding inferences based on legacy behavior from older Java releases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **host logical CPUs**, **permitted CPU IDs** per affinity/cpuset, **CPU-equivalents per quota**, **JVM-visible CPU count**, and **actual CPU used over an interval**.
2. Understand the container-awareness improvement of **JDK 10** and the current meaning of `-XX:+UseContainerSupport` on Linux HotSpot.
3. Understand that `Runtime.availableProcessors()` returns an **`int` of at least 1** for the JVM and application to make resource decisions, without promising that many exclusive physical cores.
4. Distinguish cgroup v2 `cpu.max` (CPU budget), `cpu.weight` (contention weight), `cpuset.cpus.effective` (permitted CPU set), and `cpu.stat` (statistics).
5. Read cgroup v1 configs `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.shares`, and `cpuset.cpus` in environments still using that version, without imposing legacy CPU shares calculation policies onto modern JDKs.
6. Calculate **CPU-equivalent = quota / period**, understanding why 1.5 CPU-equivalent cannot be directly represented by `availableProcessors()`, which returns an integer.
7. Know that `-XX:ActiveProcessorCount=N` changes the **CPU count HotSpot uses for internal decisions**, yet **does not relax** quota, cpuset, affinity, or Kubernetes CPU quotas.
8. Explain why a JVM seeing 8 CPUs can still be throttled under a quota equivalent to 1.5 CPUs.
9. Diagnose using `-XshowSettings:system`, `-Xlog:os+container=trace`, `Runtime.availableProcessors()`, cgroup files, and appropriate monitoring metrics.
10. Distinguish Kubernetes `resources.requests.cpu` from `resources.limits.cpu` and how CPU requests/weights affect scheduling under contention.
11. Design qualified benchmarks so as not to draw false conclusions about throughput/latency from a JVM-reported processor count.
12. Run a standalone Java 17+ program producing **21 exact stdout lines**, using **explicitly simulated** data to separate JVM planning hints from OS-controlled limits.
13. Explain runtime cgroup change scenarios, thread pool counts, GC/JIT, and multi-container hosts.
14. Apply checklists and exercises to correct common operational misconceptions.

## 2. Five Different CPU Concepts — Do Not Collapse into One Number

| Quantity | Question it answers | Source | Does not mean |
| --- | --- | --- | --- |
| **Host logical CPUs** | How many logical processing units does the host have, including SMT/hyper-threading if any? | OS/hardware info, e.g., `lscpu` | Number of CPUs the container is allowed to use |
| **Affinity / effective cpuset** | On **which CPU IDs** can the kernel schedule threads/processes? | Linux affinity mask, cgroup cpuset hierarchy | Continuously guaranteed CPU time |
| **Quota / period (CPU-equivalents)** | Within each scheduling period, what is the cgroup's maximum CPU-time budget? | cgroup `cpu.max` or v1 `cpu.cfs_quota_us`/`cpu.cfs_period_us` | Dedicated physical cores or number of threads that can be created |
| **JVM active processor count** | What integer CPU count are HotSpot and `availableProcessors()` using as input for ergonomics? | JVM container detection/OS + `-XX:ActiveProcessorCount` options | An effective kernel hard limit |
| **Actual CPU consumption / throttling** | How much CPU-time does the workload use, how long is it throttled, what is latency? | `cpu.stat`, CPU metrics, APM, profiler | Derivable solely from `availableProcessors()` |

### 2.1. "Visible" CPUs and "Runnable" CPUs Are Not Synonymous

Suppose a host has **32 logical CPUs**, and a container has:
- effective cpuset containing CPU IDs `0-3,8-9`: permitted to run on **6 logical CPUs**;
- cgroup v2 `cpu.max` set to `150000 100000`: average budget equivalent to **1.5 CPUs** per period;
- JVM started with `-XX:ActiveProcessorCount=8`: JVM uses **8** as a hint for decisions involving active processor count.

The three values **6, 1.5, and 8** are three different things:
- **6** limits **where execution can occur** given effective cpuset and no other constraints.
- **1.5** limits **total CPU time** per bandwidth quota, scheduled by the kernel for all tasks in the cgroup.
- **8** is a **number HotSpot is configured to recognize/size thread pools with**. It grants no extra CPU-time to the container.

There may be 8, 80, or 8,000 Java threads, yet the kernel still controls CPU scheduling; most threads may have to wait. The number of existing threads does not equal the number of cores executing concurrently.

### 2.2. SMT, Physical Cores, and Logical CPUs

`availableProcessors()` typically reflects the **usable logical processor** concept per the VM/OS, not physical core count. A host with 8 physical cores and 2x SMT may report 16 logical CPUs; a cgroup may allow a subset.

Do not equate "1 reported processor" with "one physical core running at 100% continuously." A CPU-equivalent is a **processing-time budget unit** in a quota scenario; actual performance is also affected by workload, CPU frequency, SMT, NUMA, memory bandwidth, contention, and resource throttling.

### 2.3. Minimal Formula to Remember

\[
\text{CPU-equivalents}=\frac{\text{CPU quota (time)}}{\text{CPU period (time)}}
\]

If `cpu.max = 150000 100000` (microseconds):

\[
\text{CPU-equivalents}=\frac{150000}{100000}=1.5
\]

This is the **cgroup's average CPU-time limit** per quota, not a command to run only one and a half threads or a "1.5-core" CPU ID cap.

**Note:** when quota and period yield a non-integer value, some JVM sizing mechanisms may choose a **rounded integer**. However, application documentation should not assume every JDK/vendor always computes `ceil(quota/period)` in all environments regardless of cpusets/affinity/overrides. Observe the actual CPU count on the target JDK.

## 3. History from Java 10 and What Still Applies

### 3.1. JDK 10: Container-Aware VM

**Oracle JDK 10 Release Notes** recorded change `JDK-8146115`:
- HotSpot on **Linux** detects Docker container configurations.
- The VM retrieves resources allocated to the container instead of looking only at the host, including CPU count and memory.
- Container awareness enabled by default via `UseContainerSupport`.
- `-XX:-UseContainerSupport` provided to disable container awareness in the VM.
- `-XX:ActiveProcessorCount=count` provided for operators to specify the count the VM uses for internal calculations, rather than relying solely on auto-detection.

This was a **JDK 10 enhancement**; it does not mean `java.lang.Runtime` or `availableProcessors()` first appeared in Java 10. `availableProcessors()` has existed since Java 1.4; the change lay in how a JVM implementation determines an appropriate value given container resources.

### 3.2. CPU Shares Behavior Changed in Modern JDKs

**Do not mechanically apply every JDK 10 description of `cpu.shares` to JDK 21/25.** Oracle JDK 19 Release Notes (JDK-8281181) explicitly state: starting in JDK 19, the VM **no longer uses CPU shares by default** to determine active processor count, because CPU shares are a **relative weight**, not a hard CPU-time limit. This change was also backported into certain updates of earlier JDK lines, depending on distribution/build.

Consequently:
- `cpu.shares=512` or cgroup v2 `cpu.weight` **must not be interpreted simply as "only 0.5 CPU."**
- Do not guess the HotSpot-detected processor count solely from requests/CPU shares.
- When observing a JVM yielding a different value than older docs, check the specific JDK build, backports, and flags.
- Do not recommend re-enabling the old `-XX:+UseContainerCpuShares` flag as a default solution: JDK 19 marked it deprecated and it may be removed.

**Knowledge that still applies:** CPU quota, cpuset, CPU affinity, `ActiveProcessorCount`, and Linux scheduling still must be distinguished; as for the algorithm combining each source, consult the exact JDK and verify with actual logs.

### 3.3. cgroup v1 and cgroup v2 Do Not Share the Same Filenames

Linux containers may use cgroup **v1** or **v2**, depending on kernel, runtime, and node configuration. Modern JDKs support cgroup v2 detection in supported environments; JDK/version/vendor still need confirmation.

| Concept | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| CPU bandwidth quota | `cpu.cfs_quota_us` | `cpu.max`, first field |
| CPU period | `cpu.cfs_period_us` | `cpu.max`, second field |
| No hard CPU bandwidth cap set | v1 quota usually `-1` | `max` in `cpu.max` |
| CPU weight under contention | `cpu.shares` | `cpu.weight` |
| Permitted CPUs | `cpuset.cpus` and effective per hierarchy | `cpuset.cpus.effective` |
| Measuring CPU throttling | `cpu.stat` with version-specific fields | `cpu.stat`, may contain `nr_throttled`, `throttled_usec` |

Do not assume every container has the simple host path `/sys/fs/cgroup/cpu.max`. Cgroup v1 has separate controller mounts and hierarchy trees; in cgroup v2, the effective path depends on the process's **mountpoint, cgroup namespace, and cgroup path**.

## 4. cgroup v2: Three Limits to Read Properly

### 4.1. `cpu.max` Is a CPU-Time Quota, Not CPU Affinity

The Linux kernel describes `cpu.max` in the form:

```text
$MAX $PERIOD
```

Numbers are in **microseconds**. Examples:

| `cpu.max` | Approximate CPU-equivalent | Meaning |
| --- | ---: | --- |
| `100000 100000` | 1.0 | Cgroup uses up to ~1 CPU-period of CPU time per 100 ms period |
| `50000 100000` | 0.5 | In each 100 ms period, up to 50 ms total CPU-time |
| `150000 100000` | 1.5 | In each 100 ms period, up to 150 ms total CPU-time across tasks in the cgroup |
| `250000 100000` | 2.5 | Limit equivalent to 2.5 CPU-time |
| `max 100000` | No cap set on this cgroup | May still be limited by ancestors, cpuset, affinity, and host resources |

With **1.5 CPU-equivalent**, you can imagine two threads running in parallel for about 75 ms within a 100 ms period before the cgroup exhausts its quota (only an illustrative model; actual scheduling differs). The kernel can **throttle** tasks until the budget is replenished.

Quota does not mean:
- a dedicated physical CPU core;
- fixed to having only 1 or 2 Java threads;
- using only CPU 0 and CPU 1;
- guaranteed to run 1.5 CPUs every second regardless of node contention;
- automatically changing along with `Runtime.availableProcessors`.

**Cgroup quota** applies to the entire group of tasks in the cgroup, including JVM worker threads, GC/JIT threads, and other processes in the same hierarchy. Caps may also exist at ancestors, so a local file saying "max" **is insufficient to conclude** there is no effective CPU-time limit.

### 4.2. `cpu.weight` Is a Weight, Not a Hard Limit

Cgroup v2's `cpu.weight` typically ranges from 1–10000 (default 100). It is a **CPU-sharing weight when cgroups contend**, not a CPU-equivalent value.

Example:
- Cgroup A has weight 100.
- Cgroup B has weight 200.
- When both contend for CPU under a scheduler applying this mechanism, B may receive a higher CPU share than A per relative weight.
- When B is idle, A can utilize larger available resources; weight does not fix a ceiling like "A only gets 1/3 CPU."

Do not write formulas like `CPU count = cpu.weight / 100` or `cpu.shares / 1024` and call them quotas. In modern JDKs, CPU shares are generally **not used** to compute default active processor count.

### 4.3. `cpuset.cpus.effective` Is the List of Truly Usable CPU IDs

Example:

```text
cpuset.cpus.effective = 0-3,8-9
```

Counting the IDs:
- `0-3` includes 4 CPUs.
- `8-9` includes 2 CPUs.
- Total **6 logical CPU IDs permitted**.

This is a **CPU placement constraint**. If the quota is 1.5 CPU-equivalent, the cgroup can still be throttled despite having 6 eligible CPU IDs. If the quota is unlimited yet effective cpuset has only 2 CPUs, a CPU-bound workload cannot utilize 6 CPU IDs outside the permitted set.

The Linux kernel also distinguishes `cpuset.cpus` (requested, may be empty to inherit) from `cpuset.cpus.effective` (effective granted CPU set after accounting for parent/hotplug). When diagnosing, prefer the effective cpuset or the process's actual affinity.

### 4.4. CPU Affinity Is Another Layer of Restriction

A process may have an affinity mask allowing only a subset of CPU IDs, e.g., via `taskset`/`sched_setaffinity` or system constraints.

If a cgroup permits `0-3` yet a Java process is given affinity `0-1`, that process **will not automatically use CPUs 2 and 3** just because the cgroup cpuset has four CPUs. Effective resources are a combination of mechanisms, not a single file value.

On Linux, process affinity can be observed with:

```bash
taskset -pc "$PID"
grep '^Cpus_allowed_list:' /proc/"$PID"/status
```

**Replace `PID` with the real PID** and run only when tools/`/proc` paths are accessible. Do not infer the target JVM's affinity from host `lscpu` or `nproc` of another process without verifying.

### 4.5. `cpu.stat` Helps Detect Kernel Throttling

Cgroup v2 has a `cpu.stat` file, usually containing fields such as:

```text
usage_usec       <value>
user_usec        <value>
system_usec      <value>
nr_periods       <value>
nr_throttled     <value>
throttled_usec   <value>
```

The counters are **cumulative**, not current percentages. To observe an interval:
1. Read sample A at time `t0`.
2. Read sample B after a loaded interval.
3. Compute **delta = B - A** for each field.
4. Record the time interval, workload, and quota/cpuset configuration.
5. Analyze alongside CPU utilization, p95/p99 latency, and throughput.

Rising `nr_throttled` indicates the cgroup encountered throttling events during the measurement window; `throttled_usec` records duration as defined by the kernel controller. **Do not naively take `throttled_usec / wall_time` as "% CPU lost"** because of multiple threads, scheduling configurations, and parent limits. Kernel docs also distinguish non-hierarchical statistics of certain fields from throttling inherited from ancestors.

**Absence of `nr_throttled` does not necessarily mean "the VM is never slowed down by CPU"**: there are also run queue contention, affinity, host steal time, ancestor quotas, and other scheduler/metrics factors.

## 5. `Runtime.availableProcessors()`: Java API Contract and Its Limits

### 5.1. Exact API

```java
int active = Runtime.getRuntime().availableProcessors();
```

According to Java SE 25 Javadoc:
- Returns the number of processors **available to the JVM** as an **`int`**.
- The value is **never smaller than 1**.
- It may **change during a particular invocation of the JVM**; applications sensitive to processor count may need to re-check and adjust configurations as appropriate.

It **does not** return:
- a list of CPU IDs;
- a floating-point CPU-equivalent like `1.5`;
- current CPU usage percentage;
- the number of physical cores exclusively owned by the container;
- throughput or throttled time measurements;
- a hard quota installed into the OS.

### 5.2. JVM-Reported Count Can Influence Internal JVM Decisions

HotSpot can use the active processor count for **ergonomics**:
- sizing certain GC worker threads;
- computing thread counts for certain JIT/runtime tasks;
- thread pool sizes in certain libraries and default configurations;
- `ForkJoinPool.commonPool()` and parallelism of certain frameworks depending on implementation/config.

**Not every library is guaranteed to use `Runtime.availableProcessors()` directly.** An executor created with `Executors.newFixedThreadPool(64)` can still create 64 worker threads even if the VM reports 2 CPUs. An HTTP server may have its own thread pool config; `ForkJoinPool` has its own policies and parameters.

If the JVM reports 2 while the kernel gives 1.5 CPU-equivalent, the application must weigh throughput/latency against the real quota, rather than expecting thread pools to auto-optimize perfectly.

### 5.3. Do Not Equate with CPU Utilization

A JVM with `availableProcessors()==8` can still:
- be nearly idle, using very little CPU;
- consume total CPU-time equivalent to 1.5 cores due to quota;
- have 100 runnable threads contending for CPU and getting throttled;
- run at varying speeds on heterogeneous host CPUs.

Measuring CPU utilization requires sampling over time and understanding denominator normalization (host logical CPUs, quota, cpuset, or process CPU-time). Do not take 8 as proof that "the JVM used 8 CPUs."

### 5.4. CPU Count Can Change When Cgroups Change

Kubernetes may alter limits via deployment/orchestration mechanisms, workloads may migrate, or CPU affinity/cpuset may change. Javadoc states the available processor count **may change** during a JVM's lifetime.

Nevertheless:
- The JVM and libraries may read the value at **startup** and cache a pool configuration.
- Changing quota while running is not guaranteed to automatically resize every executor or GC worker.
- Do not design logic relying on all JDKs updating `availableProcessors()` at the exact same moment when container limits change.
- For major resource changes, check behavior on the running JDK version and consider restarting/reconfiguring via supported deployment mechanisms.

## 6. Two Important HotSpot Flags and Their Boundaries

### 6.1. `-XX:+UseContainerSupport`

On **modern Linux HotSpot JDKs**, container support is **enabled by default** under supported conditions. The Oracle JDK 25 manpage documents:

```text
-XX:-UseContainerSupport
```

to **disable** the VM's use of container info during self-configuration. The purpose is usually **diagnostics**, not "expanding CPU entitlement." Even if you disable VM container-awareness:
- The Linux kernel still **enforces** quota/cpuset/affinity.
- The JVM may size pools based on other info and create more threads.
- Real quota remains the kernel quota.

**Warning:** do not use `-XX:-UseContainerSupport` as a production trick to solve throttling; it easily causes the VM to misestimate CPU/memory relative to the container environment.

### 6.2. `-XX:ActiveProcessorCount=N`

Per the Oracle JDK 25 `java` launcher:

```text
-XX:ActiveProcessorCount=2
```

creates an override for **the number of processors the VM uses to size thread pools**, such as GC and `ForkJoinPool`. The documentation also states the flag is honored **even when** `UseContainerSupport` is disabled.

Comparison example (assuming execution on a HotSpot JDK supporting the flag):

```bash
java -XX:ActiveProcessorCount=2 CpuRuntimeProbe
java -XX:ActiveProcessorCount=8 CpuRuntimeProbe
```

With the probe code in section 8, HotSpot can report `availableProcessors()` as **2** and **8** respectively. **However**, if both commands run in a cgroup with `cpu.max=150000 100000`, the OS CPU-time quota **remains equivalent to 1.5 CPUs**. The flag does not edit `cpu.max`, nor expand effective cpuset or OS affinity.

If you want to change the **hard resource limit**, modify the container/orchestrator/cgroup configuration with appropriate privileges, not `ActiveProcessorCount`.

### 6.3. An Override Flag Does Not Force Java to Create Exactly N Threads

`ActiveProcessorCount=8` does not mean the JVM always creates exactly 8 threads for every pool, or that only 8 threads are permitted to exist. Each GC/JIT/ForkJoin or application component has its own formulas and limits.

For example:
- A GC may have multiple worker types and separate control variables.
- An application-configured 32-thread executor pool may remain unchanged.
- Virtual threads have different scheduling semantics from platform worker threads; concurrent task count does not equal CPU core count.
- Libraries may configure parallelism based on memory, connection pools, or I/O instead of CPU count.

Therefore, to evaluate changing `ActiveProcessorCount`:
1. Record the JVM-reported value.
2. Record related GC flags and pool settings.
3. Measure actual CPU-time usage, throttling, RPS, p95/p99 latency, and GC pauses.
4. Repeat A/B tests on the same cgroup and workload.
5. Decide based on product goals, rather than treating 2 or 8 as a performance conclusion.

### 6.4. Do Not Re-Enable CPU Shares as a Way to Allocate "Hard CPU"

Older Java versions used CPU shares to calculate active processor count, causing the JVM to report too few CPUs even when the cgroup could utilize idle resources. In JDK 19 and releases with the backported fix, the default changed. Check the **actual JDK build** and prioritize true quota/cpuset; do not base exercises on recommendations to restore legacy shares calculation.

## 7. Docker and Kubernetes: CPU Request Differs from CPU Limit

### 7.1. Docker Quota and Cpuset

A Docker example (only when the machine has Docker and a matching JDK image):

```bash
docker run --rm --cpus=1.5 eclipse-temurin:25-jdk \
  java -XshowSettings:system -version
```

`--cpus=1.5` is typically translated into the container's CPU bandwidth quota on Linux; it **does not** mean only 1.5 threads can be created or 1.5 cores are exclusively locked.

Another example, if the host has CPU IDs 0–3:

```bash
docker run --rm --cpuset-cpus=0-3 eclipse-temurin:25-jdk \
  java -XshowSettings:system -version
```

`--cpuset-cpus=0-3` restricts container CPU placement; it does not automatically set total CPU-time quota to 4 CPU-equivalents. A container with a 4-ID cpuset can still face a 1.5 CPU quota or contention.

**Commands using `\` line continuations are for Bash/sh.** If using Windows PowerShell, put the entire command on **one line** or use PowerShell's line continuation syntax; in Docker Desktop, the JVM still runs inside a **Linux VM/container** and limits should be observed there. How flags operate in practice depends on the container runtime and OS.

### 7.2. Kubernetes CPU Request

In Kubernetes, `resources.requests.cpu` is typically used by the scheduler to determine the **resource reservation when placing a Pod**, while also influencing **CPU shares weight** under contention per runtime config. It is **not** by default a hard CPU-time cap.

Example request:

```yaml
resources:
  requests:
    cpu: "500m"
```

`500m` denotes **0.5 CPU in Kubernetes units** for scheduling/request. On a node with spare CPU, the workload can use **more than 0.5 CPU** if no other hard limit applies and the scheduler allows it.

**Do not** write "`requests.cpu=500m` → HotSpot definitely sees `availableProcessors()==1`" for all JDKs, because shares/weight are no longer a CPU-count limit by default on updated JDKs.

### 7.3. Kubernetes CPU Limit

Example with a hard CPU bandwidth cap equivalent to 1.5 CPUs:

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1500m"
```

In common Kubernetes Linux CPU CFS quota enforcement environments:
- `request=500m`: participates in scheduling/relative sharing.
- `limit=1500m`: can translate into a CPU bandwidth quota equivalent to **1.5 CPUs**.
- `availableProcessors()`: **integer reported by the VM**, which may reflect quota/cpuset depending on JDK and flags; not the number 1.5.

**Limits depend on cluster configuration:** CPU Manager, cgroup driver, quota enforcement settings, and CPU burst features can make actual behavior differ. Do not infer from YAML alone while ignoring runtime/cgroup configs and kernel statistics.

### 7.4. Do Not Confuse CPU Millicores with Percent CPU

`1000m=1 CPU` in Kubernetes notation. `500m=0.5 CPU`, `1500m=1.5 CPU`. However, **CPU usage %** on dashboards can use different denominators:
- 1 CPU;
- CPU limit;
- CPU request;
- total host CPUs;
- total permitted CPUs.

"150% CPU" on a chart might just mean the workload uses about 1.5 cores in that CPU-percentage unit, not necessarily exceeding a hard limit. Always check the denominator and metric source.

## 8. Measuring What HotSpot Actually Reports

### 8.1. Small Java Program `CpuRuntimeProbe.java`

Save the following file:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

public class CpuRuntimeProbe {
    public static void main(String[] args) {
        int runtime = Runtime.getRuntime().availableProcessors();
        OperatingSystemMXBean os =
                ManagementFactory.getOperatingSystemMXBean();

        System.out.println("Runtime.availableProcessors: " + runtime);
        System.out.println("MXBean.availableProcessors: "
                + os.getAvailableProcessors());
        System.out.println("OS name: "
                + System.getProperty("os.name"));
        System.out.println("Java feature: "
                + Runtime.version().feature());
        System.out.println("Java vendor: "
                + System.getProperty("java.vendor"));
    }
}
```

Compile and run:

```bash
javac CpuRuntimeProbe.java
java CpuRuntimeProbe
```

**There is no fixed stdout number for this probe.** Actual CPU count, OS, feature version, and vendor depend on machine and container. The `java.lang.management.OperatingSystemMXBean.getAvailableProcessors()` API is a corresponding source of VM environment info; do not use it as a tool to measure CPU utilization or hard quota.

### 8.2. Comparing with `ActiveProcessorCount`

On HotSpot supporting the flag:

```bash
java -XX:ActiveProcessorCount=2 CpuRuntimeProbe
java -XX:ActiveProcessorCount=8 CpuRuntimeProbe
```

**Expected VM reporting** when the flag is honored:
- First command reports 2 JVM active processors.
- Second command reports 8 JVM active processors.
- This is **not** proof the OS raised quota or changed cpuset.

To compare accurately, run both **inside the same container** with the same cgroup quota, then read OS-level CPU from `cpu.max`/`cpu.stat` in that same container.

### 8.3. Diagnostics Without Writing a Program

On Linux HotSpot JDK 25, documented commands include:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=trace -version
java -XX:+PrintFlagsFinal -version
```

- `-XshowSettings:system`: displays host/container configuration detected by Java on **Linux**.
- `-Xlog:os+container=trace`: logs details of container detection; useful when seeing unexpected processor counts.
- `-XX:+PrintFlagsFinal`: inspects HotSpot flag values; you can search for `ActiveProcessorCount` and `UseContainerSupport` using shell-appropriate methods.
- `-version`: prints version and exits; diagnostics may be written to `stderr` so they do not mix with application output.

**Do not enable verbose trace logs during throughput/latency benchmarks** unless enabled equally in the baseline; overhead/log I/O can skew results. Use a separate diagnosis phase.

### 8.4. Reading Cgroups in the Right Scope

In Linux/containers with cgroup v2 properly mounted at `/sys/fs/cgroup` and the process at the root of that namespace, you can observe:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
```

**These are common path examples, not guaranteed to exist at those exact paths on every host/container.** You can locate cgroup membership and mounts via `/proc/self/cgroup` and `/proc/self/mountinfo`; also inspect ancestor hierarchies when looking for inherited quotas. Do not modify kernel files just to run a lesson on production systems.

If the environment uses cgroup v1, read controller-specific paths and the corresponding `cpu.cfs_quota_us`/`cpu.cfs_period_us`/`cpu.shares`/`cpuset.cpus` files.

### 8.5. An Operational Comparison Table You Should Have

| Source | Example value | Direct conclusion |
| --- | --- | --- |
| `Runtime.availableProcessors()` | `2` | HotSpot/reporting sees 2 processors |
| `cpu.max` | `150000 100000` | CPU-time cap around 1.5 CPU-equivalent |
| `cpuset.cpus.effective` | `0-3,8-9` | 6 logical CPU IDs eligible |
| `cpu.weight` | `100` | Relative weight, sets no hard CPU cap |
| `cpu.stat.nr_throttled` | Positive delta | Throttling events occurred during the interval |
| `java -XX:+PrintFlagsFinal` | `ActiveProcessorCount=0` | VM has no positive explicit override (check other flags/sources) |
| `top`/`pidstat`/APM | Varies over time | Actual CPU usage; must understand the denominator |

You cannot substitute one row of the table for another, nor automatically conclude "JVM reports 2 so it isn't throttled" or "cpuset is 6 so the 1.5 quota no longer applies."

## 9. Complete Java Lab: CPU-Equivalent Differs from JVM Planning Hint

### 9.1. Purpose

The program below is a **numeric modeler**:
- `cpu.max = 150000 100000` → 1.5 CPU-equivalents.
- `cpuset.cpus.effective = 0-3,8-9` → 6 allowed IDs.
- Illustrative host has 32 logical processors.
- An **illustrative planning hint** rounds quota up to 2 (this is **not** a promise every JVM always does so).
- Illustrative `ActiveProcessorCount` equals **8**, while quota remains **1.5**.
- Validations only check hypothetical input; it **does not modify cgroups**.
- Program checks several invalid cases, `availableProcessors()>=1`, and `ForkJoinPool.commonPool().getParallelism()>=1`.

### 9.2. Source Code `ContainerCpuLimitsLab.java`

Save the file with the exact name:

```java
import java.util.BitSet;
import java.util.Locale;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.concurrent.ForkJoinPool;

public class ContainerCpuLimitsLab {
    static OptionalDouble quotaCpus(String cpuMax) {
        Objects.requireNonNull(cpuMax, "cpuMax");

        String[] parts = cpuMax.strip().split("\\s+");
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected MAX PERIOD");
        }

        long period = Long.parseLong(parts[1]);
        if (period <= 0) {
            throw new IllegalArgumentException("period must be positive");
        }

        if (parts[0].equals("max")) {
            return OptionalDouble.empty();
        }

        long quota = Long.parseLong(parts[0]);
        if (quota <= 0) {
            throw new IllegalArgumentException("quota must be positive");
        }

        return OptionalDouble.of((double) quota / period);
    }

    // ILLUSTRATIVE parser for small CPU ID lists in this lesson.
    // Not a production cpuset parser; does not handle all kernel formats.
    static int cpusetCount(String spec) {
        Objects.requireNonNull(spec, "cpuset");

        if (!spec.matches(
                "[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*")) {
            throw new IllegalArgumentException("invalid cpuset");
        }

        BitSet ids = new BitSet();

        for (String token : spec.split(",")) {
            String[] range = token.split("-", -1);
            int lo = Integer.parseInt(range[0]);
            int hi = range.length == 2
                    ? Integer.parseInt(range[1]) : lo;

            if (hi < lo || hi > 8191) {
                throw new IllegalArgumentException(
                        "out of demo range");
            }

            for (int id = lo; id <= hi; id++) {
                if (ids.get(id)) {
                    throw new IllegalArgumentException("overlap");
                }
                ids.set(id);
            }
        }

        return ids.cardinality();
    }

    static void expectRejected(String label, Runnable runnable) {
        try {
            runnable.run();
            System.out.println(label + ": false");
        } catch (IllegalArgumentException ex) {
            System.out.println(label + ": true");
        }
    }

    public static void main(String[] args) {
        double quota =
                quotaCpus("150000 100000").orElseThrow();
        int cpus =
                cpusetCount("0-3,8-9");
        int hostLogical = 32;

        // Only an illustrative planning hint, not a general
        // VM algorithm or a change to OS hard limits.
        int roundedPlanningHint =
                (int) Math.ceil(quota);
        int selectedPlanningHint =
                Math.min(cpus, roundedPlanningHint);
        int overriddenJvmHint = 8;

        System.out.printf(Locale.ROOT,
                "quota cpu equivalents: %.2f%n", quota);
        System.out.println("quota rounded planning hint: "
                + roundedPlanningHint);
        System.out.println("quota absent: "
                + quotaCpus("max 100000").isEmpty());
        System.out.println("cpuset logical IDs: " + cpus);
        System.out.println(
                "host logical processors example: " + hostLogical);
        System.out.println(
                "illustrative planning hint: " + selectedPlanningHint);
        System.out.println(
                "JVM override example: " + overriddenJvmHint);
        System.out.printf(Locale.ROOT,
                "OS quota after override: %.2f%n", quota);
        System.out.println(
                "OS limit unchanged: " + (quota == 1.5));
        System.out.println(
                "override greater than quota equivalent: "
                        + (overriddenJvmHint > quota));

        // The next two lines describe OS semantics in the example,
        // not a measurement of a running scheduler.
        System.out.println("quota shared across tasks: true");
        System.out.println(
                "CPU weight is not a hard quota: true");

        System.out.println(
                "one CPU equivalent: "
                        + quotaCpus("100000 100000").orElseThrow());
        System.out.println(
                "two effective cpuset CPUs: "
                        + cpusetCount("2-3"));

        expectRejected("zero quota rejected",
                () -> quotaCpus("0 100000"));
        expectRejected("zero period rejected",
                () -> quotaCpus("100000 0"));
        expectRejected("duplicate cpuset rejected",
                () -> cpusetCount("0-2,2"));
        expectRejected("blank cpuset rejected",
                () -> cpusetCount(""));

        System.out.println(
                "JVM availableProcessors positive: "
                        + (Runtime.getRuntime()
                            .availableProcessors() >= 1));
        System.out.println(
                "common pool parallelism positive: "
                        + (ForkJoinPool.commonPool()
                            .getParallelism() >= 1));
        System.out.println(
                "samples modeled, not host measurements: true");
    }
}
```

### 9.3. Compile and Run

Use a **supported JDK 17+ receiving security updates**, such as JDK 21/25 per organizational policy:

```bash
javac ContainerCpuLimitsLab.java
java ContainerCpuLimitsLab
```

No Docker, Kubernetes, Linux, or root privileges are required for this pure-model program. Does the code use `record`? **No**: it uses `OptionalDouble`, `BitSet`, `Locale.ROOT`, `ForkJoinPool`, and current Java SE APIs, so any full JDK 17+ is suitable.

### 9.4. Exact Stdout — 21 Lines

```text
quota cpu equivalents: 1.50
quota rounded planning hint: 2
quota absent: true
cpuset logical IDs: 6
host logical processors example: 32
illustrative planning hint: 2
JVM override example: 8
OS quota after override: 1.50
OS limit unchanged: true
override greater than quota equivalent: true
quota shared across tasks: true
CPU weight is not a hard quota: true
one CPU equivalent: 1.0
two effective cpuset CPUs: 2
zero quota rejected: true
zero period rejected: true
duplicate cpuset rejected: true
blank cpuset rejected: true
JVM availableProcessors positive: true
common pool parallelism positive: true
samples modeled, not host measurements: true
```

**21 lines tested** from constant inputs and positive API conditions on a modern JDK. They do not depend on the host machine having 1, 4, or 64 CPUs; the final two checks only require the JVM-reported count and parallelism to be greater than or equal to 1.

### 9.5. Explanation of Each Output Group

**Lines 1–3: `cpu.max`**. `150000/100000=1.5` CPU-equivalent; the model function uses `ceil(1.5)=2` as an illustrative integer CPU-counting hint. `max 100000` means **no quota is set on the described cgroup**, not claiming all ancestors are unlimited.

**Lines 4–6: cpuset and host.** `0-3,8-9` has 6 CPU IDs; hypothetical host has 32. `Math.min(6,ceil(1.5))=2` is a **planning illustration**, not a mandatory formula of every JDK. Do not use it as a validator for an installed HotSpot build.

**Lines 7–10: CPU override and OS limit.** A VM hint of 8 does not turn a 1.5 kernel quota into 8. `OS limit unchanged: true` illustrates the separation between JVM config and cgroup enforcement.

**Lines 11–12:** the program **prints directly** two true statements about the CPU controller model: quota applies to total tasks in the cgroup and CPU weight is a soft weight. These are **not kernel measurement results**; stating them explicitly helps learners avoid misunderstandings.

**Lines 13–14:** quota `100000/100000=1.0` CPU-equivalent and cpuset `2-3` has 2 eligible CPU IDs. These remain two distinct dimensions.

**Lines 15–18:** validation helpers reject 0 quota, 0 period, duplicate CPU IDs in cpuset, and blank cpuset strings. These rules are **the demo parser's** policy, not claiming it is a complete cgroup parser library or an actual VM error.

**Lines 19–20:** `availableProcessors()` returns at least 1 per Javadoc, and `ForkJoinPool`'s common pool parallelism is at least 1 per contract. By not printing actual CPU/pool counts, stdout remains deterministic.

**Line 21:** confirms the dataset is simulated. To measure the real OS/container, run the probe in section 8 and collect cgroup snapshots.

## 10. CPU Throttling: Why Is Reporting "2 CPUs" Still Slow?

### 10.1. Example of 1.5 CPU Quota with Many Runnable Threads

Suppose a container has `cpu.max=150000 100000` and effective cpuset has 6 CPUs. The app spawns 8 worker threads that are all CPU-bound.

In a 100 ms period, the total CPU-time budget is **150 ms**. If kernel scheduling lets 3 threads run on 3 CPUs simultaneously for 50 ms, the 150 ms budget can be exhausted before the period ends, after which threads are throttled/wait per controller rules. This is only a **CPU budget division example**; actual scheduling depends on the kernel/`cpu.max.burst`/ancestors/competing workloads.

A JVM may report `availableProcessors()==2` for a 1.5 quota under its chosen sizing policy, yet the kernel still **does not guarantee** two CPU-bound threads can run continuously for 100 ms each period (equivalent to 200 ms CPU-time). This is the core takeaway of the article.

### 10.2. CPU Burst and Observation Time

Some environments support burst behavior; cgroup v2 kernel documentation includes `cpu.max.burst`. This can alter how CPU-time is distributed over short intervals, so an interval may show instantaneous capacity higher than the average quota-equivalent, while still being constrained over the long term.

**Do not** use a CPU utilization spike exceeding "1.5" as proof the quota was broken by the JVM. Check the right controller flags, kernel data, measurement interval, and dashboard visualization type.

### 10.3. Throttling Increases Latency Even Though the JVM Thinks CPUs Remain

When the JVM has more runnable tasks than the permitted CPU budget:
- Requests in queues may wait.
- GC/JIT workers and application workers contend for CPU-time.
- The container may be throttled before completing work within the period.
- Tail latency, timeouts, or backpressure may increase.
- Throughput does not scale linearly with worker thread count.

Increasing `-XX:ActiveProcessorCount` can make some thread pools larger, creating more concurrency yet **not increasing the hard quota**. It can help or hurt depending on the workload; run A/B measurements instead of assuming "a larger CPU count is always faster."

### 10.4. I/O-Bound and CPU-Bound Differ

**CPU-bound:** many tasks need CPU-time simultaneously; quota/throttling is often the primary limit. Raising CPU threads too high can increase context switching and queueing.

**I/O-bound:** many tasks wait on network/disk/DB; concurrency can exceed CPU-equivalent count and remain efficient. However, runnable threads still draw from the CPU budget, and external services have their own limits.

**Virtual threads** let blocking I/O code handle large numbers of concurrent tasks without requiring a platform thread per task; they **do not make the container's CPU quota disappear**. When executing CPU-intensive code on virtual threads, the kernel still caps CPU-time used by carriers/JVM.

## 11. Monitoring: Which Numbers Measure Reality, Which Are Just Config Parameters?

### 11.1. Configuration Group

| Metric/tool | Nature | Observation frequency |
| --- | --- | --- |
| `Runtime.availableProcessors` | JVM-reported/ergonomic CPU count, integer | At startup and when config changes |
| `ActiveProcessorCount` | HotSpot override if set | Recorded in deployment/flags |
| `cpu.max` or v1 quota | Cgroup CPU bandwidth hard cap | At deploy/resource changes |
| `cpu.weight` or v1 shares | Relative scheduling weight | At deploy/request/weight changes |
| `cpuset.cpus.effective` / affinity | CPUs tasks are permitted to run on | When cgroup/CPU hotplug/affinity changes |
| `lscpu` | Host/hardware topology observed by tool | Does not change cgroup limits |
| `/proc/self/cgroup`, `/proc/self/mountinfo` | Cgroup membership and mounts | To identify exact paths |

### 11.2. Actual Usage Group

| Metric | Interpretation |
| --- | --- |
| `usage_usec` | Cumulative cgroup CPU-time used, compute delta |
| `nr_periods` | Number of controller-recorded periods, if present |
| `nr_throttled` | Number of throttling events/periods per controller and version, compute delta |
| `throttled_usec` | Cumulative throttled duration per kernel semantics, compute delta |
| Process CPU-time | Total CPU-time consumed by JVM; not elapsed wall-clock |
| CPU load / process load | A ratio computed by the implementation over a sampling window |
| RPS/QPS | Successful requests processed within the interval |
| p50/p95/p99 | Latency distribution; must hold request mix and offered load steady |
| Run queue/pressure | Runnable tasks waiting for CPU; check dashboard and PSI `cpu.pressure` if applicable |

**Do not** use `availableProcessors` as the sole source for an autoscaling dashboard, or read cumulative `usage_usec` once and call it current CPU%.

### 11.3. Computing CPU Consumption from Delta

If over 5 seconds, `cpu.stat.usage_usec` increases by 7,500,000 microseconds, then **average consumed CPU-equivalent** is approximately:

\[
\frac{7{,}500{,}000\,\mu s}{5{,}000{,}000\,\mu s}
=1.5
\]

That is measured cgroup **CPU-time consumed / wall-time**; it differs from the configured hard cap. If the cgroup contains multiple processes, total CPU-time reflects all those processes. If the host or quota causes tasks to wait, consumption below the cap is normal.

When converting to `%`, state the denominator clearly: **100% of 1 CPU**, **100% of a 1.5 CPU quota**, or **100% of a 32-CPU host** are three different numbers.

### 11.4. Interpreting Throttling Alongside Latency

A cgroup with rising `nr_throttled` under a CPU-bound workload and degraded p99 latency provides **evidence worth investigating** for a CPU bandwidth cap. However, check:
- whether offered load is sufficient;
- whether GC pauses/JIT contention changed;
- whether DB/network resources are constrained;
- whether throttling is at the child or an ancestor;
- whether CPU requests/weights are contending with other workloads;
- what the cgroup burst/CPU Manager configuration is.

Do not prove direct causality from one counter rising over a short window. Combine tracing, profiling, and controlled A/B changes to quota/CPU pool sizes.

## 12. A/B Benchmarking: Testing JVM Count and OS Limit Independently

### 12.1. Building a One-Variable-at-a-Time Matrix

A sensible matrix on the same **JDK, application, kernel, CPU affinity, memory, GC, and workload**:

| Trial | cgroup quota | JVM ActiveProcessorCount | Question |
| --- | --- | --- | --- |
| A | 1.5 CPU-equivalent | Auto default | How does HotSpot auto-sizing behave? |
| B | 1.5 CPU-equivalent | 2 | Does override 2 differ from auto? |
| C | 1.5 CPU-equivalent | 8 | Does extra VM parallelism help or hurt under the same quota? |
| D | 3 CPU-equivalent | Auto default | Impact of raising **real OS quota** with other variables fixed? |
| E | 3 CPU-equivalent | 2 | Does VM hint 2 limit self-chosen pools even when OS gives more time? |

Trials are meaningful only if cgroup files and VM flags actually reflect what you configured. A test changing JDK and request mix simultaneously cannot isolate the cause.

### 12.2. Collecting and Reporting Metrics

For each trial:
1. Record `Runtime.availableProcessors()` and JVM flags.
2. Record `cpu.max`, effective cpuset, and ancestor limits if any.
3. Run warmup per the declared rule.
4. Run consistent load, recording successful RPS, error rate, and p95/p99 latency.
5. Capture `cpu.stat` at interval start/end, computing usage/throttling deltas.
6. Record CPU quota, memory limit, CPU Manager, OS, and JDK build/vendor.
7. Repeat multiple times and alternate trial order to reduce bias.
8. Draw conclusions **within the experimental conditions**, without overgeneralizing.

**Do not look only at the thread pool count created by `ForkJoinPool` and infer the OS CPU limit changed.** Pool size is JVM/application behavior; quota enforcement lives in the kernel.

### 12.3. Possible Observations

- **B and C have equal throughput, C has worse p99:** more workers may cause higher contention/throttling; profile to confirm.
- **B and C differ very little:** workload may not utilize extra pools or quota is the bottleneck.
- **D raises RPS when OS quota increases:** evidence it was previously CPU-constrained, assuming other conditions match.
- **D does not raise RPS:** bottleneck may be DB, network, locks, algorithm, or request generator.
- **JVM reports 8 while quota is 1.5:** this is a valid configuration as far as the flag goes; the kernel does not raise the cap because of it.

There is no universal formula `throughput = availableProcessors × constant`; thread pools, tasks, scheduler, throttling, and latency make the relationship nonlinear.

## 13. Common Errors and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| "`availableProcessors()==8` means the container has 8 dedicated CPUs" | API describes VM-visible count, not dedicated cores | Read cgroup/affinity and usage |
| "A 1.5 quota means the kernel can only create one thread" | Quota is a time budget, not a thread-count cap | Separate concurrency from CPU-equivalent |
| "`cpu.max=150000 100000` means 150000 CPUs" | The two numbers are microseconds quota/period | Divide `150000/100000=1.5` |
| "`cpuset.cpus.effective=0-3` guarantees 4 continuous CPUs" | Placement is not CPU bandwidth | Check quota, weight, contention |
| "`cpu.weight=50` is a hard 0.5 CPU" | Weight is relative scheduling priority | Do not convert weight into a hard cap |
| "JDK 10 CPU shares behavior matches JDK 25" | JDK 19 and backports changed shares handling | Rely on JDK version/build and logs |
| "`ActiveProcessorCount=8` expands Linux quota" | Only overrides VM ergonomic count | Change resource limit in orchestrator if needed |
| "Disabling `UseContainerSupport` gives the container more CPU" | Kernel still applies cgroups | Do not use as a resource-limit workaround |
| "Docker `--cpus=1.5` means exactly 1.5 CPUs returned by the JVM" | Java API returns an integer | Observe JVM count; quota is a real number |
| "No limit in child `cpu.max` means no limit" | Parent cgroup may restrict it | Inspect the hierarchy |
| "JVM runs in a container so reading `/sys/fs/cgroup/cpu.max` is always right" | Mount/cgroup namespace may differ | Rely on membership/mountinfo |
| "`cpu.stat` is instantaneous CPU%" | They are cumulative counters | Compute delta/time |
| "JVM sees more CPUs so GC is always faster" | Adding workers can hit quota and increase contention | Benchmark GC pauses/`cpu.stat` |
| "Thread pool size equals hard CPU cap" | Pool is concurrency config, OS is scheduler | Separate the two info sources |
| "Request 500m in Kubernetes is a hard 0.5 CPU" | Requests are mainly scheduling/share weight | Distinguish limits |
| "Limit 1500m guarantees 1.5 CPUs at all times" | It is an upper bound, not guaranteed under contention | Measure usage and node pressure |
| "Host `lscpu` 64 means JVM has 64 CPUs in container" | Container/affinity can constrain it | Read VM/OS limits |
| "One rising `throttled_usec` sample proves a JVM bug" | Can result from valid workload and config | Take deltas, inspect quota/latency |
| "Raise thread count to 100 to use all 1.5 CPUs" | Can increase queueing/context switches | Choose by workload and measure |
| "Virtual threads eliminate CPU quota" | Carriers still run under kernel scheduler | Use to optimize blocking I/O, not break hard caps |
| "The processor count the JVM detects never changes" | Javadoc allows changes | Account for reconfiguration and check at runtime |
| "Every JDK uses the same quota rounding algorithm" | Implementations, versions, and overrides differ | Use logs and actual `availableProcessors()` |

## 14. Exercises with Answers

### Exercise 1 — Calculating a 1.5 CPU Quota

**Problem:** Linux cgroup v2 has `cpu.max = 150000 100000`. What is the CPU-equivalent?

**Answer:** `150000/100000 = 1.5` CPU-equivalents. This is the cgroup CPU-time budget per period, not 1.5 threads or a CPU ID.

### Exercise 2 — JVM CPU Count 2 Yet Quota 1.5

**Problem:** The JVM in the cgroup above reports `availableProcessors()==2`. Is there a contradiction?

**Answer:** No. The API returns an **integer**; the VM may use a rounding sizing rule or other data sources. The kernel still caps CPU-time at 1.5 equivalent.

### Exercise 3 — Override 8

**Problem:** In the same 1.5 CPU cgroup, run `java -XX:ActiveProcessorCount=8 ...`. Does the hard CPU quota turn into 8?

**Answer:** No. The override changes the number the VM uses to size pools; the OS still enforces quota/cpuset/affinity.

### Exercise 4 — Host vs. Cpuset

**Problem:** Host has 32 logical CPUs; effective cpuset `0-3,8-9`. Which CPU IDs can the cgroup use?

**Answer:** IDs 0,1,2,3,8,9 — **6 logical CPUs**. It will not automatically use the remaining 26 IDs when constrained by cpuset/affinity.

### Exercise 5 — Placement Is Not Bandwidth

**Problem:** Cpuset has 6 IDs, quota equals 1 CPU. Can it run CPU-bound continuously across 6 CPUs without being affected by the quota?

**Answer:** No. It can be scheduled on CPUs within the allowed set, yet the cgroup's total CPU-time must still obey the quota.

### Exercise 6 — CPU Weight

**Problem:** Cgroup v2 has `cpu.weight=100`. Can you infer a hard CPU limit of 1 CPU?

**Answer:** No. `cpu.weight` is a CPU-sharing weight under contention. Hard CPU bandwidth caps live in `cpu.max` or corresponding ancestors.

### Exercise 7 — Cgroup Has No Cap at Child

**Problem:** The current cgroup's `cpu.max` is `max 100000`. Is the workload guaranteed unlimited CPU-time?

**Answer:** No. It only states this cgroup imposes no direct cap. Parent quota, cpuset, affinity, scheduler, and host resources can still limit it.

### Exercise 8 — Kubernetes Requests and Limits

**Problem:** Pod request `500m`, limit `1500m`. What do the two numbers mean?

**Answer:** Request 0.5 CPU is used for scheduling/relative shares; limit 1.5 CPU is the CPU bandwidth cap when enforced. JVM processor count is a separate integer, not these two values.

### Exercise 9 — Shares and JDK 25

**Problem:** Old docs say `cpu.shares=512` makes the JVM report fewer processors. Should this be applied directly to JDK 25?

**Answer:** No. Since JDK 19, the JDK no longer uses CPU shares by default to determine active count; backports vary by build. Observe the runtime and read version-specific docs.

### Exercise 10 — CFS Throttling

**Problem:** `nr_throttled` rises by 200 in one window. Can you conclude `availableProcessors()` is wrong?

**Answer:** No. The counter shows quota throttling occurred, not a JVM detection bug. Inspect quota, load, scheduler, affinity, GC/JIT, and latency over the same interval.

### Exercise 11 — Consumed CPU-Time

**Problem:** Over 5 seconds, `cpu.stat.usage_usec` rises by 7,500,000. Roughly how many cores is the average CPU-time consumption?

**Answer:** `7,500,000 / 5,000,000 = 1.5` CPU-equivalents on average. It does not prove the hard quota is 1.5; it may simply be usage.

### Exercise 12 — Thread Pool Tuning

**Problem:** JVM reports 2 processors yet the app creates a fixed thread pool of 64 threads. Does the JDK force the pool to have only 2 threads?

**Answer:** No. The application requested 64 threads; the kernel will schedule them under CPU constraints. Pool size should be based on workload and benchmarks, not just one number.

### Exercise 13 — Runtime Changes

**Problem:** The orchestrator increases CPU quota while the JVM is running. Are all executors guaranteed to resize immediately?

**Answer:** No. Javadoc allows CPU count to change, yet libraries/pools may keep the config read at creation; test the specific JDK/framework, reconfigure, or restart if needed.

### Exercise 14 — Interpreting Model Output

**Problem:** The lab prints `quota cpu equivalents: 1.50`, `illustrative planning hint: 2`, and `JVM override example: 8`. Which number is the kernel budget?

**Answer:** `1.50` is the CPU-equivalent quota declared in the hypothetical data. The numbers `2` and `8` are illustrative hints/overrides, not actual available physical CPUs or kernel-changed limits.

### Exercise 15 — Measuring on a Windows Host Using Docker Desktop

**Problem:** Host runs Windows, Docker Desktop runs a Linux container. Should you read `cpu.max` in host PowerShell or inside the Linux container?

**Answer:** Read **inside the Linux environment**/cgroup mount matching the container scope, and also check `-XshowSettings:system`/JVM flags on that Java process. The Windows host does not directly share the same cgroup namespace.

### Exercise 16 — Does Changing Active Processor Count Guarantee Higher Throughput?

**Problem:** Under the same 1.5 CPU quota, change `ActiveProcessorCount=2` to `8`. Can you conclude RPS increases 4x?

**Answer:** No. Raising the VM hint does not raise the quota. Depending on workload, pools/JIT/GC, and throttling, throughput may rise, drop, or stay nearly unchanged. Benchmark and measure real latency/CPU-time.

## 15. Pre-Production Checklist

- [ ] Record **JDK distribution/build**, host OS, kernel, container runtime, and cgroup version.
- [ ] Know that Linux HotSpot has container awareness since Java 10, rather than assuming `availableProcessors` first appeared in JDK 10.
- [ ] Read `Runtime.availableProcessors` as a JVM-detected integer, not CPU utilization or dedicated cores.
- [ ] Distinguish host logical CPUs, affinity/effective cpuset, and quota/period.
- [ ] Know `cpu.max` is bandwidth quota; `cpu.weight` is weight.
- [ ] Know a 1.5 CPU-equivalent quota does not make the JVM report the float 1.5.
- [ ] Do not use CPU shares/weight as a hard limit and do not re-apply legacy algorithms to JDK 25.
- [ ] Read cgroup v1/v2 documentation for the exact kernel version; do not assume uniform names/paths across all containers.
- [ ] Check ancestor limits and affinity if results defy expectations.
- [ ] Understand `-XX:ActiveProcessorCount` does not modify OS quota/cpuset.
- [ ] Do not use `-XX:-UseContainerSupport` as a "get more CPU" solution.
- [ ] When debugging, use `-XshowSettings:system` and `-Xlog:os+container=trace` on supported Linux HotSpot.
- [ ] Do not enable heavy VM trace logs on only one side of a benchmark.
- [ ] Distinguish Kubernetes CPU `requests` and `limits`, and verify actual cgroup enforcement.
- [ ] Compute `cpu.stat`/CPU-time deltas over the same interval; do not call cumulative values usage%.
- [ ] Explicitly state which denominator a dashboard CPU% uses.
- [ ] Measure process CPU, throttling, RPS, p95/p99 latency, and GC when optimizing.
- [ ] Do not assume all libraries/thread pools update automatically when quota changes.
- [ ] Do not assume increasing concurrency or virtual threads can bypass kernel CPU bandwidth caps.
- [ ] Run `CpuRuntimeProbe.java` to observe real CPU/JVM counts; do not hardcode stdout.
- [ ] Run `ContainerCpuLimitsLab.java` and verify the exact **21 lines of simulated stdout**.
- [ ] Make decisions based on measured results on real workloads, compared under identical JDK and limits.

## 16. Summary

**The CPU count detected by the JVM is a resource-management/ergonomics metric inside the VM, whereas CPU execution limits are governed by the Linux kernel, cgroups, and affinity.** Starting in Java 10, HotSpot became more aware of CPUs in Linux containers to pick appropriate configs, yet `Runtime.availableProcessors()` must not be equated with quota or physical core counts.

A container with **32 host logical CPUs, an effective cpuset of 6 CPU IDs, and a 1.5 CPU-equivalent quota** can still have **JVM active count = 2** or be overridden to **8**. The kernel **grants no extra CPU-time** upon override. Therefore, when an application is slow, inspect actual **cgroup CPU quota, cpuset, CPU weights, CPU usage/throttling, and real RPS/latency**, rather than printing a single number from the JVM.

This knowledge **still applies on modern JDKs**; specifically, how the VM handles CPU shares changed in JDK 19/backports, so avoid legacy recommendations relying on shares. When optimizing, tune OS resource limits and VM/thread-pool configurations along **two independent axes**, run controlled tests, and evaluate against business metrics.

## 17. Official References

- [Oracle JDK 10 — Release Notes, Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): JDK-8146115, Linux container CPU/memory detection since JDK 10; `UseContainerSupport` and `ActiveProcessorCount`.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:ActiveProcessorCount`, `-XX:-UseContainerSupport`, `-XshowSettings:system`, and `-Xlog:os+container=trace`.
- [Oracle Java SE 25 — java.lang.Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): JVM CPU count contract, always at least one and may change.
- [Oracle JDK 19 — Release Notes, CPU Shares Ignored When Computing Active Processor Count](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): JDK-8281181, why CPU shares should not be treated as a hard processor count.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.weight`, `cpu.stat`, `cpuset.cpus.effective`, and hierarchical behavior.
- [Linux Kernel — The /proc Filesystem](https://docs.kernel.org/filesystems/proc.html): `/proc/PID/status`, affinity, and process information.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU and memory `requests`/`limits`, resource scheduling/quota behavior.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): `--cpus`, `--cpu-quota`, `--cpu-period`, `--cpu-shares`, and `--cpuset-cpus`.
- [Oracle Java SE 25 — java.lang.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): `getAvailableProcessors` and JVM-managed OS information.
- [Oracle Java SE 25 — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool parallelism, separating pool behavior from hard CPU limits.