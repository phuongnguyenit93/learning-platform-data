# cpuset, Quota, and the Number of Processors the JVM Can Use (Java 10+)

## 1. Why Does a Container with 1.5 CPUs Report 2 in Java?

A container may receive a **CPU quota** equivalent to 1.5 CPUs, yet the call:

```java
int n = Runtime.getRuntime().availableProcessors();
```

returns `2`. **This can be the correct result.** Linux manages CPU budgets as **CPU usage time per period**, whereas `Runtime.availableProcessors()` returns an **integer** used by the JVM and libraries for parallelism planning.

Example:

```text
Effective cpuset:     0-3             => 4 logical CPUs permitted
CPU quota / period:   150000 / 100000 => 1.5 CPUs over time
JVM processor count:                  => min(4, ceil(1.5)) = 2
```

Key point: **the 2 processors reported by the JVM do not guarantee the container has 2 dedicated physical cores**. Linux can still **throttle** when threads consume the 1.5 CPU quota within a period.

This article belongs to the parent topic **CPU in containers** of the Java 10 module, focusing on three easily confused mechanisms:

- **cpuset / CPU affinity:** which CPU IDs the process is permitted to run on.
- **CPU quota / period:** how much total CPU time the cgroup may consume.
- **active processor count:** the integer HotSpot uses to auto-tune GC, `ForkJoinPool`, and components relying on `availableProcessors()`.

**Learning objectives:** read cgroup v1/v2, understand the calculation and rounding, distinguish requests/limits/shares, inspect `UseContainerSupport` and `ActiveProcessorCount`, run a Java 17+ example, diagnose throttling, and avoid deprecated legacy JVM flags.

**Operational principle:** when dealing with a real container, inspect Linux data and the logs of **the actual running JVM**. The formulas in this article are a model explaining current HotSpot behavior, not a fixed guarantee for every JDK version, container runtime, or platform.

## 2. Java 10 and Container Limit Awareness

On Linux, HotSpot since **Java 10** has had a container-awareness mechanism to use cgroup resource limits instead of looking only at the entire host configuration. The option:

```text
-XX:+UseContainerSupport
```

is enabled by default on supported Linux HotSpot environments and remains in the **Java SE 27** documentation.

This helps the JVM size certain structures, thread pools, and GC worker counts based on resources the container process can use. However, certain conditions apply:

1. The JVM must have a version and implementation that support the active **cgroups** type.
2. Linux must provide controller and namespace/mount information readable by the JVM.
3. **Quota/cpuset/affinity** limits can combine in various ways.
4. User flags such as `-XX:ActiveProcessorCount` can **override** automatic inference.
5. A flag being enabled by default does not prove all limits are detected accurately; real verification is required.

### 2.1. Brief History and Special Note

- **Java 10:** HotSpot container detection enabled by default on Linux in supported environments.
- **Java 15:** **cgroups v2** support integrated into OpenJDK; several LTS lines received backports in appropriate update releases.
- **JDK 18.0.2 / JDK 19 and backports:** per **JDK-8281181**, CPU shares are no longer interpreted by default as a fixed CPU count, avoiding creating too few worker threads.
- **JDK 21 onward:** the legacy flag mechanism to restore the CPU shares calculation was removed and is no longer a recommended configuration approach.
- **JDK 25–27:** `UseContainerSupport`, `ActiveProcessorCount`, and `Runtime.availableProcessors()` remain essential mechanisms/concepts to understand.

**Do not recommend running old JDK 10 in production** simply because the lesson originates from Java 10. Use a current JDK with security patches and matching cgroup support, and check that distribution's release notes.

**Do not recommend obsolete flags** such as `-XX:+UseContainerCpuShares` or old experimental container options. If you want to explicitly set the processor count, use `-XX:ActiveProcessorCount=N` with justification and benchmarks.

## 3. Logical CPUs, Physical CPUs, and Affinity Sets

The CPU IDs listed by Linux are **logical processors**. Depending on whether the host has SMT/Hyper-Threading, two logical CPUs may share the resources of one physical core. Thus:

```text
cpuset = 0-3       => 4 logical CPUs
cpuset = 0-3,7     => 5 logical CPUs
cpuset = 1,3,5-6   => 4 logical CPUs
```

It **does not** prove the workload has received that number of physical cores or exclusive access.

### 3.1. Meaning of Cpuset

A cpuset is a set of logical CPUs on which tasks/cgroups can be scheduled. For example:

```text
Host CPUs: 0,1,2,3,4,5,6,7
cpuset:    0,1,2,3
```

The process cannot run on 4–7 under this cpuset. However, CPUs 0–3 may still run tasks belonging to other cgroups unless an administrator applies true isolation/partitioning policies.

**Do not equate "CPUs available to run on" with "exclusively reserved CPUs."**

### 3.2. Affinity Also Depends on the OS and Parent Cgroups

In addition to cgroup cpuset, Linux has task affinity from `sched_getaffinity`, `taskset`, or `numactl`. Parent cgroups also constrain child resources; CPUs can go online/offline.

With cgroup v2:

```text
cpuset.cpus            => requested CPU set, may be empty
cpuset.cpus.effective  => CPU set actually granted by the system
```

If `cpuset.cpus` is empty, it does **not** mean the process has 0 CPUs. Linux may inherit the cpuset from an ancestor. Read `cpuset.cpus.effective`.

Example:

```text
cpuset.cpus:
cpuset.cpus.effective: 0-3
```

An empty first line and `0-3` on the second line is completely valid.

### 3.3. Do Not Use Host `lscpu` as the Container CPU Count

`lscpu` on the host may report 32 logical CPUs while a container has a cpuset of only 0–3. Inspect **inside the container** and cross-reference with affinity/cgroups instead of inferring from total machine CPUs.

## 4. CPU Quota/Period: Limiting Total CPU Time

The Linux CPU bandwidth controller uses quota and period to define a CPU budget.

```text
CPU capacity = quota_us / period_us
```

Example:

```text
quota_us  = 150000
period_us = 100000
capacity  = 1.5 CPUs
```

This means threads in the cgroup have a total budget equivalent to 150 ms of CPU time per 100 ms of wall-clock period. Multiple threads can run simultaneously for a short burst and exhaust the budget, after which they are **throttled**.

Do not think of this as "one fixed core running at 100% and a fixed half core running at 50%" or "the container has exactly 1.5 hardware threads."

### 4.1. Examples with Fractional CPUs

| Quota (µs) | Period (µs) | CPU capacity |
| ---: | ---: | ---: |
| 25000 | 100000 | 0.25 |
| 50000 | 100000 | 0.5 |
| 100000 | 100000 | 1.0 |
| 150000 | 100000 | 1.5 |
| 200000 | 100000 | 2.0 |
| 350000 | 100000 | 3.5 |

Actual CPU time used also depends on the scheduler and workload. The table shows the **theoretical budget cap**, not guaranteed throughput.

### 4.2. Unlimited Quota and Parent Cgroups

In cgroups v1, `cpu.cfs_quota_us=-1` usually means there is no quota on that controller.

In cgroups v2:

```text
cpu.max = max 100000
```

indicates no quota is set on this cgroup. However, an **ancestor/parent cgroup** may still enforce a CPU bandwidth limit. Affinity/cpuset and CPU contention can also restrict work.

Therefore, never infer "`max` = cannot be CPU-limited by anything."

## 5. From Quota/Cpuset to `availableProcessors()`

`Runtime.getRuntime().availableProcessors()` returns `int`. Container-aware HotSpot on Linux in common configurations computes the processor count from quota and OS affinity. Simplified model:

```text
quotaCpuCount = ceil(quota_us / period_us)
activeCount   = min(effectiveAffinityCpuCount, quotaCpuCount)
```

If there is **no quota**, the system generally relies on effective affinity/online CPUs. If `ActiveProcessorCount=N` is set, the override is applied before these automatic calculations.

### 5.1. Rounding Behavior

HotSpot rounds fractional quotas up to return an integer CPU count, for example:

```text
ceil(0.25) = 1
ceil(1.0)  = 1
ceil(1.5)  = 2
ceil(2.1)  = 3
```

This rule helps the JVM size parallel work. It **does not change the CFS quota enforced by Linux**.

### 5.2. Combined Cases

| Effective CPUs | Quota/period | Capacity | Model count |
| --- | --- | ---: | ---: |
| `0-3` = 4 IDs | `150000/100000` | 1.5 | **2** |
| `0-1` = 2 IDs | `350000/100000` | 3.5 | **2** |
| `0-7` = 8 IDs | `25000/100000` | 0.25 | **1** |
| `0-7` = 8 IDs | `200000/100000` | 2.0 | **2** |
| `0-3` = 4 IDs | No quota | no separate limit | **4** |

**This is not a guaranteed output for every JVM**, as cgroup/HotSpot revisions, nested groups, OS affinity, unsupported controllers, and overrides can differ. The definitive verification is **running the exact JDK inside the exact container**.

### 5.3. When `Runtime.availableProcessors()` Differs from Your Calculation

Check:

- Is `-XX:ActiveProcessorCount` set?
- Is `UseContainerSupport` disabled?
- Does the system use cgroups v1 or v2?
- Does the JDK properly detect the current cgroup?
- Does effective cpuset differ from requested cpuset?
- Does `taskset`/process affinity impose further limits?
- Does a parent cgroup impose another constraint?
- Were CPU shares/weight mistaken for quota?
- Is the quota configuration actually applied to **the exact running container**?

**Do not fix the mismatch by taking max instead of min**: a higher quota does not grant permission to run on CPU IDs outside affinity.

## 6. cgroups v2: Files to Know

On Linux with cgroups v2 mounted in the common layout:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
```

Sample output:

```text
cpu.max:               150000 100000
cpuset.cpus:           0-3
cpuset.cpus.effective: 0-3
```

This is an **illustrative example**, not logs captured from the machine running the Java program below.

**`cpu.max`:** pair of values `quota period`, or `max PERIOD` if no quota is set on the cgroup. Time units are microseconds.

**`cpuset.cpus`:** requested CPU set. The file may be empty due to inheritance; do not read "empty" as "zero CPUs."

**`cpuset.cpus.effective`:** actually granted CPU set, after accounting for parent and online CPUs.

**`cpu.stat`:** provides CPU time counters, along with bandwidth throttling statistics if supported/enabled by the controller.

### 6.1. Detecting Throttling

An illustrative `cpu.stat`:

```text
usage_usec 128000000
user_usec 100000000
system_usec 28000000
nr_periods 20000
nr_throttled 4100
throttled_usec 710000000
```

The values above **are not measurements from the hands-on exercise**.

- `usage_usec`: accounted CPU time.
- `nr_periods`: number of bandwidth controller periods.
- `nr_throttled`: number of periods where throttling occurred.
- `throttled_usec`: cumulative throttling duration according to the kernel.

You must **measure the delta of counters between two timestamps**, not rely on a single cumulative value. Combine CPU quota, request latency, GC logs, and CPU utilization. Do not treat `throttled_usec` as the number of milliseconds a specific HTTP request was blocked.

### 6.2. Nested Cgroups and Mount Namespaces

Linux cgroups form a **hierarchy tree**: a child cgroup cannot exceed its parent's limits. A container runtime also has a cgroup namespace and can mount the cgroup FS in a dedicated location.

If files at `/sys/fs/cgroup` are missing or unreadable:

- inspect `/proc/self/cgroup` and `/proc/self/mountinfo`;
- check the node's cgroup version;
- query platform/cluster configuration;
- use `java -XshowSettings:system -version` and `-Xlog:os+container=trace` to observe what the JVM detects.

**Do not automatically conclude there is no CPU limit just because the default file path is unreadable.**

## 7. cgroups v1 and Path Differences

Cgroups v1 uses separate mounts for controllers. Common files:

```text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.stat
cpuset.cpus
cpu.shares
```

In v1, **do not** look for `cpu.max`; that is a v2 interface. Exact file paths may lie in different controller mounts, depending on `/proc/self/cgroup` and `mountinfo`.

Therefore, a guide that only writes:

```bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
```

may fit one v1 system but **is not a guaranteed path across all distros/containers**.

**Regarding Java 10:** because cgroups v2 support was added in newer JDKs, do not expect an ancient JDK 10 to understand `cpu.max` on a modern Linux node. The best option is to upgrade to a maintained JDK that supports the node's cgroup version.

## 8. CPU Shares and CPU Weight Are Not Hard Quotas

Linux also has a mechanism for sharing CPU based on **relative weight** across cgroups:

| Purpose | cgroups v1 | cgroups v2 |
| --- | --- | --- |
| Hard CPU bandwidth cap | `cpu.cfs_quota_us` and `cpu.cfs_period_us` | `cpu.max` |
| Allowed CPU IDs | `cpuset.cpus` | `cpuset.cpus.effective` |
| Relative CPU scheduling weight | `cpu.shares` | `cpu.weight` |

Shares/weight only matter relative to other cgroups **when resources are contended**. If the host has spare CPU, a cgroup with low relative weight can still use more CPU than "shares/1024" that someone mistakenly calculated as a quota.

### 8.1. Changes in Newer JDKs

Earlier JDKs used `cpu.shares` to infer processor count, causing the JVM to pick unnecessarily few workers at times. JDK-8281181 (announced in the Oracle JDK 19 Release Notes and appropriate updates/backports) adjusted this behavior: **by default, available CPU count is not derived from shares**.

The historical flag `-XX:+UseContainerCpuShares` existed to restore old behavior, but was deprecated and then removed in modern JDKs. **Not recommended for use**.

For workloads where JVM worker count should be explicitly capped and the platform only supplies shares/weight, use `-XX:ActiveProcessorCount=N` after testing, or configure application concurrency separately.

### 8.2. Docker Examples

Docker parameters:

```text
--cpus=1.5
--cpu-quota=150000 --cpu-period=100000
--cpuset-cpus=0-3
--cpu-shares=512
```

**Not equivalent options:**

- `--cpus=1.5` and the corresponding quota/period pair set a **CPU bandwidth cap**.
- `--cpuset-cpus=0-3` restricts CPU **IDs**.
- `--cpu-shares=512` sets a **relative weight**, not a 0.5 CPU hard limit.

Do not blindly enable all of them at once. Choose settings matching the workload and node resources.

## 9. `-XX:ActiveProcessorCount`: Intentional Override

The JVM option still documented in the JDK 27 launcher docs:

```text
-XX:ActiveProcessorCount=N
```

adjusts the number of CPUs HotSpot reports/uses in certain pool-sizing decisions. It also affects the result of `Runtime.getRuntime().availableProcessors()`.

```bash
java -XX:ActiveProcessorCount=2 ContainerCpuDemo
```

This is a useful way to **reproduce a processor-count test** or manage JVM parallelism in an environment with hard-to-infer resource weighting.

### 9.1. This Flag Does Not Change Cgroups

`ActiveProcessorCount` **does not**:

- modify `cpu.max`;
- modify `cpuset.cpus.effective`;
- attach extra physical cores to the JVM;
- increase the quota/CPU time enforced by the scheduler;
- prevent the container from being throttled;
- guarantee libraries use exactly N threads.

You can set `N=4` when the container only has a 1.5 CPU quota, and Java will report 4. Yet Linux still caps CPU time at 1.5 CPUs. If that causes the JVM to spawn too many workers, tail latency may even worsen.

### 9.2. Effective Even When Container Support Is Disabled

Per the Oracle JDK launcher guide, `ActiveProcessorCount` is still honored even if `UseContainerSupport` is off. That is why testing processor count on Windows in this article remains reliable, even though Windows lacks Linux cgroups.

However, **do not use `-XX:-UseContainerSupport` as a default tuning trick**: disabling detection can make heap/CPU ergonomics fail to reflect resource limits. If you need to override CPU count, only set `ActiveProcessorCount` and leave container detection functioning normally.

### 9.3. When to Consider It?

- Container only has CPU shares/weight without a CPU quota, and JVM sizing is too large for the intended budget.
- Project runs multiple JVMs on one node and needs to control each JVM's parallelism.
- CI needs to simulate a processor count of 2 or 4 reproducibly.
- There is a verified detection bug in a specific JDK version needing a workaround while upgrading the runtime.
- Benchmarks show default worker sizing causes overparallelism/CPU throttling.

**Do not hardcode a single value across all production pods** if requests/limits and workloads vary by deployment.

## 10. Why Does the CPU Count Seen by the JVM Affect Performance?

Many components use the available processor count to pick **defaults**:

- GC threads, e.g., worker count for certain G1/Parallel GC phases;
- `ForkJoinPool.commonPool()` and parallel tasks;
- certain JIT pools/heuristics;
- libraries or frameworks that automatically size thread pools from `Runtime.availableProcessors()`.

Typical examples:

```text
Runtime.availableProcessors = 2
ForkJoinPool.common parallelism = 1

Runtime.availableProcessors = 4
ForkJoinPool.common parallelism = 3
```

These two pairs were verified on **OpenJDK 24.0.2** with appropriate JVM flags. `ForkJoinPool` can be overridden by its own property or implementation changes; do not assume every library uses the same formula.

### 10.1. Not a Cap on Total Java Threads

A JVM reporting `availableProcessors=2` can still have hundreds or thousands of threads/tasks. Processor count **is not a max thread count**.

Distinguish:

- **CPU-bound tasks:** parallelism far exceeding the CPU budget can cause context switching/throttling.
- **I/O-bound tasks:** may need concurrency greater than CPU count, yet must still bound memory, sockets, and downstreams.
- **Virtual threads:** can have a large number of tasks waiting on I/O; that does not mean there are more CPU resources for computation.
- **GC workers:** computed from JVM ergonomics and flags, not necessarily equal to available processors.

### 10.2. Changing Limits While the JVM Is Running

Even if the JVM can observe changed cgroup state, some thread pools or GC settings were calculated at startup. There is no promise all of them resize immediately after updating a CPU limit in Kubernetes.

When adjusting resources, measure on a new pod with the proper configuration; if needed, restart/recreate components sized beforehand. Do not treat `Runtime.availableProcessors()` at a single point in time as proof that existing pools have changed.

## 11. Kubernetes CPU Requests and Limits

YAML example:

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1500m"
```

**Requests 500m** is used in scheduling and resource weighting; it **does not imply a hard quota of 0.5 CPU**.

**Limits 1500m** in common Linux Kubernetes environments is enforced via CPU quota, equivalent to about **1.5 CPUs**. This quota can typically make the JVM-reported CPU count equal 2 when cpuset/affinity allows.

### 11.1. Pod Without a CPU Limit

If only request/weight exists without a hard quota on the pod itself, a modern JVM may see many CPUs via affinity. **CPU weight no longer forces reported processors to match the request by default**.

Therefore, a pod requesting 500m yet having `availableProcessors=16` **can be valid** if affinity permits 16 CPUs and no tighter quota exists.

What to do:

1. Inspect actual `cpu.max`/cgroups.
2. Read reported CPUs with Java.
3. Observe CPU contention and throttling.
4. If different sizing is desired, consider limits or `ActiveProcessorCount` with concrete testing.

### 11.2. Static CPU Manager and Cpuset

Some clusters use a **CPU Manager static policy** to assign dedicated CPU IDs to eligible workloads, such as Guaranteed containers with appropriate integer CPU requests/limits.

This depends on policy, node configuration, CPU topology, and Kubernetes conditions. **Not every pod with a CPU limit gets pinned to exclusive CPUs**.

### 11.3. Why Doesn't Increasing the Limit Always Improve Latency?

Possible reasons: the application is bottlenecked on network/DB, pools were pinned at startup, the new CPU limit was not applied, a parent cgroup restricts it, the JVM has a fixed `ActiveProcessorCount`, or the workload lacks sufficient CPU-bound concurrency.

Do not treat differences in `availableProcessors()` as the sole evidence of performance. Benchmark the same workload, measuring p95/p99, CPU throttling, GC logs/JFR, and thread pool metrics.

## 12. Runnable Java 17+ Example: Illustrating Calculation and Override

The following program intentionally has **two separate parts**:

1. Simulating the arithmetic from code-supplied cpuset/quota.
2. Reading the real processor count reported by the **current JVM**, without pretending to have read Linux cgroups.

**Save the example code in `ContainerCpuDemo.java`:**

```java
import java.util.concurrent.ForkJoinPool;

public final class ContainerCpuDemo {
    static int countCpuSet(String ids) {
        int count = 0;
        for (String part : ids.split(",")) {
            String[] ends = part.split("-", -1);
            if (ends.length == 1) {
                Integer.parseInt(ends[0]);
                count++;
            } else if (ends.length == 2) {
                int first = Integer.parseInt(ends[0]);
                int last = Integer.parseInt(ends[1]);
                if (first < 0 || last < first) throw new IllegalArgumentException(part);
                count += last - first + 1;
            } else {
                throw new IllegalArgumentException(part);
            }
        }
        return count;
    }

    static int quotaCpuCeiling(long quota, long period) {
        if (quota == -1) return -1; // Unlimited quota.
        if (quota <= 0 || period <= 0) throw new IllegalArgumentException();
        return Math.toIntExact(1L + (quota - 1L) / period);
    }

    static int modeledCpuCount(int effectiveCpuSetSize, long quota, long period) {
        int quotaLimit = quotaCpuCeiling(quota, period);
        return quotaLimit == -1
                ? effectiveCpuSetSize
                : Math.min(effectiveCpuSetSize, quotaLimit);
    }

    public static void main(String[] args) {
        int cpusetCount = countCpuSet("0-3,7");
        int quotaCpus = quotaCpuCeiling(150_000, 100_000);

        System.out.println("cpusetCount=" + cpusetCount);
        System.out.println("quotaMilliCores=" + (150_000L * 1_000 / 100_000));
        System.out.println("quotaRoundedUp=" + quotaCpus);
        System.out.println("modeledCpuCount=" +
                modeledCpuCount(cpusetCount, 150_000, 100_000));
        System.out.println("fractionalQuarterRoundsUp=" +
                quotaCpuCeiling(25_000, 100_000));
        System.out.println("noQuotaModel=" +
                modeledCpuCount(cpusetCount, -1, 100_000));
        System.out.println("runtimeAvailableProcessors=" +
                Runtime.getRuntime().availableProcessors());
        System.out.println("commonPoolParallelism=" +
                ForkJoinPool.getCommonPoolParallelism());
        System.out.println("java17OrNewer=" +
                (Runtime.version().feature() >= 17));
    }
}
```

### 12.1. Compile and Run

```bash
javac --release 17 -encoding UTF-8 ContainerCpuDemo.java
java -XX:ActiveProcessorCount=2 ContainerCpuDemo
```

**Exact stdout verified on OpenJDK 24.0.2:**

```text
cpusetCount=5
quotaMilliCores=1500
quotaRoundedUp=2
modeledCpuCount=2
fractionalQuarterRoundsUp=1
noQuotaModel=5
runtimeAvailableProcessors=2
commonPoolParallelism=1
java17OrNewer=true
```

**Explanation:**

- `cpusetCount=5` because `0-3,7` are IDs `0,1,2,3,7`.
- `quotaMilliCores=1500` and `quotaRoundedUp=2` because `150000/100000=1.5`.
- `modeledCpuCount=2` because `min(5,ceil(1.5)) = 2`.
- `fractionalQuarterRoundsUp=1` because `ceil(0.25) = 1`.
- `noQuotaModel=5` because the model removes the quota constraint, leaving 5 effective CPUs.
- `runtimeAvailableProcessors=2` comes from **`ActiveProcessorCount=2`**, not an assumption of Linux cgroups.
- `commonPoolParallelism=1` is the observed default on the tested JDK.
- `java17OrNewer=true` confirms the runtime supports Java 17+ code.

`countCpuSet` is a **minimal exercise parser**: it assumes non-negative, non-overlapping CPU IDs with valid syntax. Do not use it as a full production cgroup config parser or Linux affinity verifier.

### 12.2. Change Override to 4

```bash
java -XX:ActiveProcessorCount=4 ContainerCpuDemo
```

**Two verified lines changed:**

```text
runtimeAvailableProcessors=4
commonPoolParallelism=3
```

The modeled lines `cpusetCount` and `quotaRoundedUp` **do not change** because the sample data in code did not change. Only the JVM's perception of processor count was overridden.

### 12.3. Remove the Override

```bash
java ContainerCpuDemo
```

The values of `runtimeAvailableProcessors` and `commonPoolParallelism` **depend on the running host/container/JDK**; there is no fixed stdout to copy into documentation.

In particular, running on Windows with `ActiveProcessorCount` only tests the **JVM flag**, not **Linux cgroup detection**. To test container detection, run in a real Linux image and compare cgroup files with `-Xlog:os+container=trace`.

## 13. Diagnostics with JVM and Linux Commands

In a Linux container, run:

```bash
java --version
java -XshowSettings:system -version
java -Xlog:os+container=trace -version
```

Notes:

- `-XshowSettings:system` is documented in the launcher for **Linux**; on Windows it cannot be used to view Linux cgroups.
- `-Xlog:os+container=trace` prints HotSpot container detection diagnostics. It can be quite verbose; do not leave trace level enabled indefinitely in production.
- `java --version` helps verify the exact JDK vendor/update running.

Check JVM flags:

```bash
java -XX:+PrintFlagsFinal -version |
    grep -E 'UseContainerSupport|ActiveProcessorCount'
```

For a running JVM, `jcmd <pid> VM.flags` can also help if permissions and PID namespace match. Check startup scripts, `JAVA_TOOL_OPTIONS`, and `JDK_JAVA_OPTIONS`, as they can override settings unexpectedly.

### 13.1. Check cgroups v2

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
```

Cross-check quota/period and effective cpuset with `availableProcessors()`. Do not forget parent cgroups, task affinity, and `ActiveProcessorCount`.

### 13.2. Monitor Throttling

Take two `cpu.stat` snapshots separated by a representative workload interval. Compare deltas of `nr_periods`, `nr_throttled`, `throttled_usec`, and `usage_usec`. Simultaneously collect:

- request latency histogram;
- CPU utilization;
- garbage collection logs or JFR;
- worker counts/pool parallelism;
- container CPU limits/requests.

An absolute `nr_throttled` value does not tell you specific request latency; you need a **timeline and rate**.

### 13.3. Cgroup Hierarchy and Read Permissions

If `cpu.max` returns `max` yet the pod shows signs of throttling, inspect **ancestor cgroups** and namespaces. Do not assume the fixed path `/sys/fs/cgroup` is always mounted/readable. Ask the platform administrator or use node-level metrics when the container cannot view the full hierarchy.

## 14. Real-World Scenarios

### Case A: `limits.cpu=1500m`, Java reports 2

**Can be correct.** The 1.5 CPU budget is rounded up when reporting processor count. Measure throttling before manually reducing parallelism.

### Case B: Only `requests.cpu=500m`, Java reports 16

**Can be correct.** Requests/weight are not a hard quota; if affinity allows 16 logical CPUs and no tighter quota exists, the reported count can be large.

### Case C: Cpuset 2 CPU IDs, quota 4

Cannot use CPU IDs outside the cpuset. The modeled active count gives 2. `ActiveProcessorCount=4` can change the JVM-reported value, but **cannot bypass Linux affinity**.

### Case D: Container has 1 CPU quota, `ActiveProcessorCount=8`

The JVM can still report 8 and schedule many workers; the kernel only grants a quota equivalent to 1 CPU. The result can be increased contention and throttling. This is an example of why you should not choose an override just by "host cores."

### Case E: CPU limit increases yet JVM thread pool stays small

The pool may have been sized at startup or pinned by application configuration. Check the real CPU limit, restart policy, and where the thread pool is initialized, then re-measure.

### Case F: Old JDK encounters cgroups v2

If the JDK cannot read the controller properly, `availableProcessors()` may differ from expectations. The sustainable path: **upgrade to a maintained JDK with cgroups v2 support**, rather than expecting an ancient Java 10 release to work on a new host.

## 15. QA Checklist Before Sizing Decisions

| Item | What to verify |
| --- | --- |
| JVM | JDK vendor/version/build inside the **real container** |
| OS | Linux/kernel and cgroups v1/v2 |
| Support | Whether `UseContainerSupport` is enabled and working |
| Cpuset | Actual `cpuset.cpus.effective`/affinity |
| CPU budget | `cpu.max` or v1 quota/period |
| Parent | Whether there is any inherited quota/cpuset |
| Shares | Whether `cpu.weight` is being confused with quota |
| Override | Whether `ActiveProcessorCount` is set |
| Count | Actual `Runtime.availableProcessors()` |
| Pools | GC, ForkJoin, framework thread pool settings |
| CPU pressure | `nr_throttled`/`throttled_usec` deltas |
| Performance | Throughput and p95/p99 latency by workload |
| Deployment | Kubernetes requests/limits and CPU Manager |
| Lifecycle | Whether the JDK has cgroup version support and security updates |

Testing workflow: **take baseline → change one variable → measure CPU/throttling/latency → check for regressions → record chosen configuration**. Do not use one small test to conclude a configuration will be optimal on every pod.

## 16. Common Errors

**Error 1: "cpuset `0-3` means 4 dedicated physical cores."**  
False: those are 4 logical CPU IDs, which do not prove exclusivity on their own.

**Error 2: "With a 1.5 CPU quota, Java must return 1.5."**  
False: `availableProcessors()` returns `int`, and HotSpot can round up to 2.

**Error 3: "Java reports 2 processors so the quota won't throttle."**  
False: Linux still enforces the 1.5 CPU time budget.

**Error 4: "`cpu.shares=512` = 0.5 CPU hard limit."**  
False: shares/weight are relative priority.

**Error 5: "CPU request is CPU limit."**  
False: Kubernetes requests and limits serve different roles.

**Error 6: "Empty `cpuset.cpus` means 0 CPUs."**  
False: check `cpuset.cpus.effective` and inheritance.

**Error 7: "`ActiveProcessorCount` grants extra CPUs to the container."**  
False: it only changes the JVM's perception.

**Error 8: "The processor count reported by the JVM is the maximum Java threads."**  
False: it does not limit `Thread` or `ExecutorService` that way.

**Error 9: "JDK 10 understands all cgroups v2 nodes."**  
False: cgroups v2 support was added in newer JDKs.

**Error 10: "Every thread pool resizes automatically when CPU limit increases."**  
Not guaranteed: many pools are sized at startup.

**Error 11: "Reading host `lscpu` is enough to diagnose a pod."**  
No: you must inspect the container's actual cgroup/affinity.

**Error 12: "The old CPU shares flag is the best option on new JDKs."**  
No: the old interpretation was deprecated/removed.

**Error 13: "`cpu.max=max` proves the entire system has no CPU constraints."**  
False: ancestor cgroups and affinity can still constrain it.

**Error 14: "Seeing thread count equal to CPU count guarantees zero contention."**  
False: CPU quota, co-located host workloads, and OS scheduling still have an impact.

## 17. Self-Check Exercises

**Question 1.** How many logical CPUs does cpuset `1,3,5-7` have?  
**Answer:** 5 IDs: 1,3,5,6,7.

**Question 2.** How many CPUs do quota 150000 and period 100000 equal?  
**Answer:** 1.5 CPU time capacity.

**Question 3.** With cpuset of 4 IDs and quota 1.5, what does the model count give?  
**Answer:** `min(4,ceil(1.5)) = 2`.

**Question 4.** Why can 2 reported CPUs still get throttled?  
**Answer:** The kernel enforces the 1.5 CPU quota, not the integer reported by the JVM.

**Question 5.** With cpuset of 2 IDs and quota equal to 4 CPUs, what is the modeled count?  
**Answer:** 2; affinity limits the runnable CPU set.

**Question 6.** What does `cpu.max=max 100000` mean?  
**Answer:** No quota at that cgroup, though ancestor/affinity may still restrict it.

**Question 7.** Is `cpu.shares` a hard CPU count?  
**Answer:** No, it is a relative scheduling weight.

**Question 8.** Does `ActiveProcessorCount=4` automatically modify `cpu.max`?  
**Answer:** No. It only overrides the JVM's processor count.

**Question 9.** Why can `Runtime.availableProcessors()` in a Linux container differ from host `lscpu`?  
**Answer:** Because of cpuset, affinity, quota, and container detection.

**Question 10.** A pod has only a 500m CPU request, no limit, and the JVM reports 8. Is this definitely a bug?  
**Answer:** No, a request is not a hard quota.

**Question 11.** Which file reflects the CPU IDs actually granted in cgroups v2?  
**Answer:** `cpuset.cpus.effective`.

**Question 12.** Which signal helps identify increasing throttling under workload?  
**Answer:** Deltas of `nr_throttled`/`throttled_usec` in `cpu.stat` combined with throughput and latency.

**Question 13.** If a very old JDK does not recognize cgroups v2, what should you do?  
**Answer:** Upgrade to a JDK with support and security updates; consider a tested override if needed temporarily.

**Question 14.** Can you guarantee the common pool always equals `availableProcessors-1`?  
**Answer:** Not in all environments, because there is a lower bound and explicit pool configuration.

## 18. Key Takeaways

1. **cpuset/affinity** determines allowed CPU IDs; **quota/period** determines the CPU time budget.
2. `Runtime.availableProcessors()` is an **integer for JVM sizing**, not exclusive physical cores or a hard cap on threads.
3. Fractional quotas can be rounded up: **1.5 CPU → 2 reported processors**, provided affinity does not cap it lower.
4. Linux **still throttles** per the real quota; `ActiveProcessorCount` grants no extra kernel resources.
5. **`cpu.shares` and `cpu.weight` are not hard quotas**. Modern JDKs do not use shares by default to derive CPU count.
6. `UseContainerSupport` is enabled by default on current Linux HotSpot; if detection fails, check JDK/cgroups/flags.
7. Cgroups v2 uses `cpu.max`, `cpuset.cpus.effective`, `cpu.stat`; you must account for **parent hierarchy and namespaces**.
8. Kubernetes **requests differ from limits**; static CPU Manager does not apply to every pod.
9. GC/ForkJoin/framework pools may rely on processor count, yet **do not necessarily equal that count**; resizing after a limit change is not guaranteed.
10. Optimizing CPU concurrency requires **measuring CPU throttling, throughput, latency, and GC/JFR on the real runtime**, not just comparing an integer.

## Official and Current References

- **Oracle Java SE 27 — The java Command**, `UseContainerSupport` (default true on Linux), `ActiveProcessorCount`, `-XshowSettings:system`, and `-Xlog:os+container=trace`: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Oracle Java 10 — java launcher options**, container awareness and `ActiveProcessorCount`: https://docs.oracle.com/javase/10/tools/java.htm
- **OpenJDK Linux HotSpot source**, implementation of active processor count, CPU quota, and affinity: https://github.com/openjdk/jdk/blob/master/src/hotspot/os/linux/os_linux.cpp
- **Oracle JDK 19 Release Notes (JDK-8281181)**, CPU shares removed from default processor count calculation: https://www.oracle.com/java/technologies/javase/19-relnote-issues.html
- **Linux Kernel — Control Group v2**, `cpu.max`, `cpu.weight`, `cpuset.cpus.effective`, `cpu.stat`: https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- **Docker — Resource constraints**: https://docs.docker.com/engine/containers/resource_constraints/
- **Kubernetes — Resource Management for Pods and Containers**: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- **Kubernetes — CPU Management Policies**: https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/
- **Kubernetes — cgroup v2**: https://kubernetes.io/docs/concepts/architecture/cgroups/
- **AWS Containers (2026) — JVM memory, CPU and classpath best practices for Java containers**: https://aws.amazon.com/blogs/containers/jvm-memory-cpu-and-classpath-best-practices-for-java-containers-on-aws/
- **Java SE 27 API — `Runtime`**: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html
- **Java SE 27 API — `ForkJoinPool`**: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
