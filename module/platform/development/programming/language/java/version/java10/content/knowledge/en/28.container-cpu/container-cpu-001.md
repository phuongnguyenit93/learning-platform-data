# Distinguishing Host CPUs from Container-Allocated Resources in Java

## 1. The Problem: Seeing 32 CPUs Does Not Mean You Can Use 32 CPUs

A Linux host (or Kubernetes node) may provide **32 logical CPUs**, while a container running Java is only allocated a **CPU quota equivalent to 1.5 CPUs** or can only run on a subset of CPUs. The observed information may look contradictory:

~~~text
Host: 32 logical CPUs
CPU affinity/cpuset in container: CPUs 0-1 (2 logical CPUs)
Quota / period: 150000 / 100000 microseconds
CPU-equivalent budget: 1.5
Runtime.getRuntime().availableProcessors(): may be 2
~~~

They do not contradict each other because they measure **different concepts**:

- **Host CPU count:** the number of logical processors recognized by the host/VM operating system. Not necessarily equal to the number of physical cores; hyper-threading can create multiple logical CPUs on one physical core.
- **CPU affinity/cpuset:** the set of logical CPUs on which the process's threads are allowed to run. It controls *where they can be scheduled*.
- **CPU quota:** the total number of microseconds of CPU time a cgroup is allowed to consume within a period of a given length. It controls the *CPU time budget* and can be equivalent to **0.5, 1.5, or 2.25** CPUs.
- **CPU shares/weight:** **relative** CPU-sharing weight under contention; not a hard quota.
- **JVM active processor count:** the integer the JVM uses for decisions regarding parallelism, GC worker counts, thread pools, and related components.
- **Actual CPU usage:** the amount of CPU used by the process/container during a measurement interval; may be smaller than the budget or subject to CPU throttling.
- **CPU throttling:** the kernel restricts further execution when a cgroup exhausts its quota within a period.

**Conclusion first:** the host CPU count, the number of CPUs the container is allowed to run on, the CPU-equivalent quota, the JVM active processor count, and actual CPU utilization **are not five different ways of writing the same value**.

### Connection to Java 10

**JDK 10** integrated Docker/container resource detection improvements into HotSpot, per **JDK-8146115** in the Oracle JDK 10 Release Notes. The JVM can read CPU and memory configurations from cgroups instead of always relying on host hardware. The **`-XX:+UseContainerSupport`** flag is enabled by default on supported platforms, and **`-XX:ActiveProcessorCount=N`** lets you override the number of processors the VM uses for sizing.

This is an important foundation for running Java properly in containers. However, **CPU shares** handling has been fixed in newer JDKs; this article presents behavior that **still applies today**, rather than guiding operations with outdated tricks.

## 2. Physical CPUs, Logical CPUs, vCPUs, and Container Limits

### 2.1. The Host May Be a Virtual Machine

A physical machine with 16 CPU cores and two hardware threads per core may appear as **32 logical CPUs**. A cloud VM may expose 32 vCPUs with its own scheduler characteristics. A Linux container runs on the **same kernel** as the host, so CPU topology information sometimes still references host CPUs even when the container cannot use all of them.

**Do not infer:**

~~~text
lscpu reports 32 CPUs
=> Java application has 32 dedicated physical cores
~~~

That is wrong because `lscpu` may reflect the **host/node topology** rather than cgroup limits or the CPU time allocated to the application.

### 2.2. Different CPU Observation Tools Answer Different Questions

| Tool/Information | Usually indicates | Does not prove on its own |
| --- | --- | --- |
| `lscpu` | System-visible CPU topology/logical CPUs | Container has a quota equal to that number |
| `/proc/cpuinfo` | CPU information exposed by the kernel | Process has permission to use all of them |
| `nproc` | Processor count according to the tool's environment, often considering affinity | Fractional hard CPU quota |
| `taskset -pc <pid>` | CPU affinity of a process/thread on Linux | CPU time quota or exclusive ownership |
| `cpu.max` (cgroup v2) | Quota + period | Number of dedicated physical cores |
| `cpuset.cpus.effective` | Allowed CPU set in the cgroup | Those CPUs are always idle |
| `cpu.weight`/`cpu.shares` | Weight under contention | Hard cap |
| `Runtime.availableProcessors()` | Integer number of processors the JVM considers available | CPU utilization or exact quota |
| `cpu.stat` | Cgroup usage and throttling data | The sole cause of slow requests |

When a command and the JVM display different numbers, determine the **semantics of each source** before calling it a bug.

## 3. Cpuset/Affinity: Limiting the Set of CPUs Allowed to Run

A cgroup v2 may show:

~~~text
cpuset.cpus.effective = 0-1
~~~

This means **two logical CPUs** with IDs 0 and 1 are in the allowed set. Or:

~~~text
cpuset.cpus.effective = 0-3,8
~~~

then there are **five** allowed CPUs: 0, 1, 2, 3, 8.

**Key characteristics:**

1. Cpuset specifies **where** threads can run, not the total CPU time per period.
2. Linux CPU affinity at the process/thread level can also narrow the set of CPUs.
3. An allowed set of CPUs **does not mean** exclusively allocated CPUs; other processes can contend for the same CPUs.
4. A container with cpuset=2 CPUs can still have a quota of only **1.5 CPUs**.
5. With nested cgroups or CPU Manager policies, the *effective* CPU set may differ from the initially declared set.

**Distinguish space from budget:** cpuset is like a list of locations where execution is permitted; quota is like the amount of CPU time usable within a period.

## 4. CPU Quota/Period: Limiting the CPU Time Budget

### 4.1. Formula

In Linux cgroup v2, the `cpu.max` file typically has two fields:

~~~text
150000 100000
~~~

Meaning:

- `150000`: number of microseconds of CPU time granted in one period.
- `100000`: length of the period in microseconds of wall time.
- Ratio `150000 / 100000 = 1.5` CPU-equivalent.

Formula:

~~~text
CPU quota equivalent = quota_us / period_us

150000/100000 = 1.5
 50000/100000 = 0.5
300000/100000 = 3.0
~~~

This is a **CPU time** ratio, not the number of logical CPUs in the cpuset. A quota of 1.5 does not create a physical "half core" and does not determine exactly which core a thread will run on.

### 4.2. Why Can Quota Cause Throttling?

Suppose the cpuset allows two logical CPUs and the container always has two runnable threads:

~~~text
CPU A runs thread 1: 75 ms
CPU B runs thread 2: 75 ms
Total CPU time:      150 ms
Period quota:        150 ms / 100 ms wall time
~~~

If both threads run continuously and the scheduler executes them as in the example, the cgroup has exhausted its quota after about 75 ms of wall time. It may be **throttled** for the remainder of the period, even if the host still has idle CPUs elsewhere.

This is a **simplified model**. Actual throttling timing depends on the scheduler, runnable threads, burst configuration, parent cgroup CPU quota, and many kernel conditions.

### 4.3. "No Quota" Does Not Mean Unlimited CPU on the Host

If:

~~~text
cpu.max = max 100000
~~~

then there is no hard quota imposed by that value **at the cgroup being read**. However, the process may still be constrained by:

- Cpuset and affinity.
- Quota at a **parent cgroup**.
- Container runtime/Kubernetes policies.
- CPU contention with other containers.
- VM/hypervisor-level quotas.
- CPU scarcity due to host overload or low cgroup weight.

Therefore, "max" only means *no quota in this field*, not a guarantee that 32 host CPUs are always dedicated to the application.

### 4.4. Quota of Only 0.5 CPU

~~~text
cpu.max = 50000 100000
~~~

A cgroup is allowed a total of 50 ms of CPU time per 100 ms of wall time as declared. Java may still report `availableProcessors()` as the integer **1** or be affected by an override flag; that **does not** raise the quota to 1.0 CPU.

If a continuous task needs 100 ms of CPU time, even before accounting for other overhead, it will be constrained by the CPU time budget and struggle to finish within 100 ms of wall time. This is a **CPU throttling/scheduling** phenomenon, not evidence that the Java code itself has a lock.

## 5. CPU Shares/Weight: Not Equivalent to Quota

### 5.1. Shares Are Relative Weights

Cgroup v1 has `cpu.shares`; cgroup v2 has `cpu.weight`. Docker uses `--cpu-shares` to assign priority in the sharing mechanism.

If two cgroups need CPU at the same time, the weight affects how the kernel divides CPU time between them. If a cgroup faces no contention and has no other quota, it **can use additional CPU when idle resources are available**.

Do not convert `cpu.shares=256` into "the container has exactly 0.25 CPUs." Share values do not have a "CPU-equivalent hard limit" unit.

### 5.2. Important Adjustment in Newer JDKs

**Early JDK 10** read cpusets, CPU shares, and CPU quota to derive the number of active CPUs. However, treating CPU shares as a processor limit could cause the JVM to **underutilize** actual available capacity.

Oracle **JDK 19 Release Notes** and **JDK 17.0.4 Release Notes** state change **JDK-8281181: CPU Shares Ignored When Computing Active Processor Count**. In JDKs that received this change, CPU shares are **no longer considered by default** when deriving the active processor count.

**Current guidance:**

- Keep the correct semantics of shares/weight as **priority under contention**.
- Do not treat shares as a hard CPU limit in code or tuning procedures.
- Do not recommend re-enabling CPU count derivation from shares using deprecated/obsolete compatibility flags.
- If the platform only provides shares without a quota, **the JVM may see many host CPUs**. When that causes sizing issues, consider `-XX:ActiveProcessorCount` or configuring thread pools based on measured policy.

Therefore, you must check the **specific JDK update/build**, not just the Java 17 or Java 19 label.

## 6. Container Awareness in HotSpot Since Java 10

### 6.1. UseContainerSupport Is Enabled by Default on Supported Linux

The Oracle Java 17/25 Java launcher documentation still describes:

~~~text
-XX:+UseContainerSupport
-XX:-UseContainerSupport
~~~

`UseContainerSupport` is enabled by default on supported Linux HotSpot environments. The JVM reads cgroup information when choosing values that depend on available CPU/memory.

Do not disable it with `-XX:-UseContainerSupport` as a default optimization trick. When disabled, the JVM may rely on the host/OS view and ignore container limits, creating too many GC threads, compiler threads, or picking an inappropriate heap size. The Linux kernel **still** enforces the quota; disabling detection does not expand allocated resources.

### 6.2. ActiveProcessorCount Is a VM Override, Not a Quota

~~~bash
java -XX:ActiveProcessorCount=2 -version
~~~

This flag specifies the **number of CPUs HotSpot uses to size certain thread pools**, such as GC and `ForkJoinPool`. According to the Oracle Java launcher, the flag remains in effect even when container support is disabled.

However, it **does not**:

- Add two physical CPUs to the container.
- Pin threads to two specific logical CPUs.
- Override `cpu.max` or kernel CPU throttling.
- Prevent every library from creating more than two threads.
- Guarantee latency or throughput.
- Change Kubernetes CPU requests/limits.

To change hard quotas/cpusets, use the container runtime/orchestrator. To adjust the thread count of a specific library, check that library's own configuration.

### 6.3. Cgroups v1 and v2 Still Need to Be Distinguished

| Concept | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Quota | `cpu.cfs_quota_us` | First value of `cpu.max` |
| Period | `cpu.cfs_period_us` | Second value of `cpu.max` |
| CPU relative weight | `cpu.shares` | `cpu.weight` |
| Cpuset | `cpuset.cpus` / effective mask | `cpuset.cpus.effective` |
| Throttling statistics | `cpu.stat` under controller | `cpu.stat` |

OpenJDK added cgroup v2 detection in JDK 15; modern JDK LTS lines such as Java 17/21/25 have appropriate support. Very old patch releases may read cgroup v2 poorly and fall back to host CPU/memory. When upgrading the runtime, verify actual cgroup detection.

**Do not hardcode the path** `/sys/fs/cgroup/cpu.max` for every container. Mounts, cgroup namespaces, v1/v2, hierarchy, and orchestrator configurations can differ.

## 7. Runtime.availableProcessors(): What Does the JVM See?

### 7.1. The API Is Still Supported

~~~java
int count = Runtime.getRuntime().availableProcessors();
System.out.println(count);
~~~

According to the Oracle Java SE 17 Javadoc, the method returns the **number of processors available to the JVM**, at least 1, and **may change during a single invocation of the JVM**. This is not a measure of CPU usage or a floating-point quota.

For example, a 1.5 CPU quota may cause a modern JVM to pick an **integer hint** such as 2. However, **you must not assert** that every version will return exactly 2 in every environment: affinity, cpuset, JDK build, cgroup hierarchy, and overrides can alter the result.

### 7.2. Why Does the JVM Use an Integer?

Many components need an integer thread count:

- Garbage collection parallelization.
- Some compiler/JIT threads.
- `ForkJoinPool.commonPool()` and some parallel tasks.
- Framework thread pools and components initialized based on CPU count.
- Concurrency levels determined by heuristics.

One CPU can time-slice many Java threads. There is no rule saying "with 2 available processors, the JVM cannot create more than two threads."

### 7.3. Does OperatingSystemMXBean Return the Host Core Count?

~~~java
var bean = java.lang.management.ManagementFactory
        .getOperatingSystemMXBean();

System.out.println(bean.getAvailableProcessors());
~~~

This is still a **JVM/management API view**; it does not automatically become a way to query host physical cores independent of the container.

Do not use `Thread.activeCount()` to measure CPU quota or CPU usage. It reports the number of active threads in the relevant thread group, not the number of processors available to consume CPU time.

### 7.4. The Value Can Change, but Pools Might Not

`availableProcessors()` can change during a single invocation, but some frameworks or thread pools compute concurrency **once at startup**. Changing CPU limits/cpuset while a container is running does not guarantee that every pool is resized immediately.

You need to check the actual JDK and each pool's policy; when changing resource limits significantly, redeploy/restart may be part of the appropriate operational procedure.

## 8. How to Read CPU Numbers on a Linux Container

### 8.1. Identify the Real JDK

~~~bash
java --version
~~~

Record the vendor, feature/update/build, and platform. Knowing only "JDK 17" is insufficient because some container-awareness changes were backported through update releases.

### 8.2. Inspect What HotSpot Detected

On Linux HotSpot with JDK 17+:

~~~bash
java -XshowSettings:system -version
~~~

You may see lines like:

~~~text
Operating System Metrics:
    Provider: cgroupv2
    Effective CPU Count: 2
    CPU Period: 100000us
    CPU Quota: 150000us
~~~

This is an **illustrative example**, not fixed output. A JVM not running in an appropriate cgroup or a different JDK may display different information.

For deeper container detection diagnostics:

~~~bash
java -Xlog:os+container=trace -version
~~~

`-Xlog:os+container=trace` is documented in the modern Oracle Java launcher. Trace lines depend on the JDK build and environment; do not write tests expecting exact illustrative character strings.

### 8.3. Inspect cgroup v2 If the Expected Mount Exists

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.stat
~~~

Example **hypothetical** data:

~~~text
cpu.max               => 150000 100000
cpuset.cpus.effective => 0-1
cpu.weight            => 100
cpu.stat              => nr_periods 1000
                         nr_throttled 200
                         throttled_usec 1234567
~~~

If the files do not exist, determine the v1/v2 provider and actual paths via `/proc/self/cgroup`, `/proc/self/mountinfo`, or container management system info. Do not conclude that missing files mean there is no CPU limit.

### 8.4. Read Throttling Statistics by *Delta*

Cgroup v2 `cpu.stat` typically contains:

- `nr_periods`: number of quota periods.
- `nr_throttled`: number of periods with throttling events.
- `throttled_usec`: cumulative throttling duration according to kernel counters.

Suppose:

~~~text
t1: nr_periods=1000, nr_throttled=200
t2: nr_periods=1100, nr_throttled=260

Delta periods = 100
Delta throttled = 60
60/100 = 60% of periods experienced throttling in that window.
~~~

60% **does not mean** the application lost exactly 60% of its throughput or 60% of request time. You must also inspect CPU usage, throttled duration, actual load, and latency over the same period.

### 8.5. Why Must Host Metrics Also Be Inspected?

Container CPU quota may be configured properly while the host has *noisy neighbors*, the VM faces CPU contention, or the process has overly tight affinity. Investigating slowdowns requires both container metrics and host scheduling/CPU saturation if you have access to view them.

An application log reporting high elapsed time does not prove on its own that the JVM exhausted its quota; you must distinguish CPU-bound work, throttling, I/O, and lock contention.

## 9. Runnable Java 17+ Program with Deterministic Output

The purpose of this example is to clarify **host logical CPUs**, **CPU affinity**, **cpuset**, and **CPU time quota**, not to fully simulate HotSpot internals. The program uses **fixed** numerical scenarios and computes:

- CPU-equivalent `quotaUs / periodUs`.
- An **illustrative hint** = min of affinity count, cpuset count, and quota **rounded up**.
- For unlimited quota, only placement limits are considered in the model.
- Prints the real `Runtime.availableProcessors()` value **only when run with `--live`**, so default stdout does not depend on the environment.

**Note:** the hint formula is for learning only, **not a HotSpot algorithm specification**. JDK version, cgroup hierarchy, affinity, overrides, and scheduler policies can make the actual value differ from the prediction.

Save the file **`ContainerCpuBudgetDemo.java`**:

~~~java
import java.util.List;
import java.util.Locale;

public final class ContainerCpuBudgetDemo {

    private ContainerCpuBudgetDemo() {
    }

    record Scenario(
            String name,
            int hostLogical,
            int affinity,
            int cpuset,
            long quotaUs,
            long periodUs) {

        Scenario {
            if (name == null
                    || hostLogical <= 0
                    || affinity <= 0
                    || cpuset <= 0
                    || periodUs <= 0
                    || (quotaUs != -1 && quotaUs <= 0)) {
                throw new IllegalArgumentException(
                        "invalid CPU scenario");
            }
        }
    }

    static int ceilingQuotaCpus(Scenario s) {
        if (s.quotaUs() == -1) {
            return Integer.MAX_VALUE;
        }

        // ceil(quota/period), without pre-adding to avoid overflow.
        long ceiling = 1L + (s.quotaUs() - 1L) / s.periodUs();

        return ceiling > Integer.MAX_VALUE
                ? Integer.MAX_VALUE
                : (int) ceiling;
    }

    static int illustrativeHint(Scenario s) {
        int allowed = Math.min(s.affinity(), s.cpuset());

        return Math.max(1, Math.min(
                allowed,
                ceilingQuotaCpus(s)));
    }

    static String quotaDescription(Scenario s) {
        if (s.quotaUs() == -1) {
            return "unlimited";
        }

        return String.format(
                Locale.ROOT,
                "%.2f",
                (double) s.quotaUs() / s.periodUs());
    }

    static void show(Scenario s) {
        System.out.printf(
                Locale.ROOT,
                "%s: host=%d affinity=%d cpuset=%d"
                        + " quotaCores=%s hint=%d%n",
                s.name(),
                s.hostLogical(),
                s.affinity(),
                s.cpuset(),
                quotaDescription(s),
                illustrativeHint(s));
    }

    public static void main(String[] args) {
        var fraction = new Scenario(
                "fraction", 32, 8, 2, 150_000, 100_000);

        var half = new Scenario(
                "half", 32, 8, 8, 50_000, 100_000);

        var cpusetOnly = new Scenario(
                "cpusetOnly", 32, 32, 4, -1, 100_000);

        var quotaThree = new Scenario(
                "quotaThree", 32, 16, 16, 300_000, 100_000);

        var unconstrained = new Scenario(
                "unconstrained", 32, 32, 32, -1, 100_000);

        for (Scenario s : List.of(
                fraction,
                half,
                cpusetOnly,
                quotaThree,
                unconstrained)) {
            show(s);
        }

        System.out.println("fractionalQuota="
                + (fraction.quotaUs() % fraction.periodUs() != 0));
        System.out.println("halfQuotaHintAtLeastOne="
                + (illustrativeHint(half) >= 1));
        System.out.println("sharesAreNotHardCap=true");
        System.out.println("modelIsNotHotSpotSpecification=true");

        if (args.length == 1 && "--live".equals(args[0])) {
            System.out.println(
                    "liveJvmAvailableProcessors="
                    + Runtime.getRuntime().availableProcessors());
        }
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 -encoding UTF-8 ContainerCpuBudgetDemo.java
java ContainerCpuBudgetDemo
~~~

**Exact stdout without arguments:**

~~~text
fraction: host=32 affinity=8 cpuset=2 quotaCores=1.50 hint=2
half: host=32 affinity=8 cpuset=8 quotaCores=0.50 hint=1
cpusetOnly: host=32 affinity=32 cpuset=4 quotaCores=unlimited hint=4
quotaThree: host=32 affinity=16 cpuset=16 quotaCores=3.00 hint=3
unconstrained: host=32 affinity=32 cpuset=32 quotaCores=unlimited hint=32
fractionalQuota=true
halfQuotaHintAtLeastOne=true
sharesAreNotHardCap=true
modelIsNotHotSpotSpecification=true
~~~

To see **one additional line** with the real processor count of the JVM environment:

~~~bash
java ContainerCpuBudgetDemo --live
~~~

The JVM will then print a line starting with `liveJvmAvailableProcessors=` and a **specific integer depending on the machine/container**. Do not assume a fixed expected stdout for this line.

### Explaining the Program

**fraction:** the host has 32 logical CPUs; affinity allows 8, cpuset allows 2, quota equals 1.5. The model prints hint=2, yet there is only a 1.5 CPU-equivalent quota, not two dedicated cores.

**half:** affinity/cpuset allow 8 but quota is 0.5; the processor hint rounds to 1, while CPU bandwidth remains less than one full CPU.

**cpusetOnly:** no hard quota in this sample scenario; cpuset allows only four logical CPUs. Do not infer that four CPUs are always idle.

**quotaThree:** cpuset grants 16 logical CPUs, quota grants 3.0 CPU-equivalent. The quota can be consumed quickly by multiple runnable threads.

**unconstrained:** hypothetical scenario with no constraints in the model. It does not prove the real host has idle CPUs or that the orchestrator guarantees exclusive resources.

For invalid inputs such as `periodUs <= 0`, the record constructor throws `IllegalArgumentException`. Because the example does not read machine cgroup files, it can still run on Windows/macOS to **learn the model**, even though cgroup flags/paths outside the example only apply on Linux.

## 10. Hands-On with Docker: Quota, Cpuset, Shares

The commands below are for a **host with Docker Engine and permission to run containers**. The illustrative image is a standard JDK 17 image; output depends on image version, host, and actual cgroup. No `Effective CPU Count` number is promised to be identical across all hosts.

### 10.1. Quota of 1.5 CPUs

~~~bash
docker run --rm --cpus=1.5 eclipse-temurin:17-jdk java -XshowSettings:system -version
~~~

`--cpus=1.5` configures a quota equivalent to 1.5 CPUs in a supported container runtime. The JVM may display the corresponding quota/period/processor count. Do not interpret "1.5 CPUs" as one physical core plus half a core.

### 10.2. Quota with Cpuset

~~~bash
docker run --rm --cpus=1.5 --cpuset-cpus=0-1 eclipse-temurin:17-jdk java -XshowSettings:system -version
~~~

The command requests CPU IDs 0 and 1; it only runs if those logical CPUs are permitted by the host. If the environment has different IDs, choose a valid CPU set.

- Cpuset limits **where** execution happens to 2 logical CPUs.
- Quota 1.5 limits **CPU time**.
- The JVM active count may be an integer, often 2 when no other constraints apply, but **you must observe the actual output**.

### 10.3. Shares Are Only a Weight

~~~bash
docker run --rm --cpu-shares=256 eclipse-temurin:17-jdk java -XshowSettings:system -version
~~~

`256` is a relative sharing weight. It is **not** equivalent to `--cpus=0.25` and does not create a 0.25 CPU cgroup quota on its own. With JDKs that apply JDK-8281181, do not predict `availableProcessors()` will drop to 1 based on shares.

### 10.4. Overriding the JVM Processor Count

~~~bash
docker run --rm --cpus=1.5 eclipse-temurin:17-jdk java -XX:ActiveProcessorCount=1 -XshowSettings:system -version
~~~

The override flag can make the JVM use **1** for ergonomic sizing. However, the **kernel quota is still 1.5 CPUs**, and application threads are not pinned to one specific CPU. It is a tuning option, not a modification of container resource configuration.

### 10.5. Why Measure with the Exact Release Image?

An image tag can receive security updates/HotSpot fixes over time; JDK vendors also have different backports. Results on a laptop, CI, cloud containers, and Kubernetes production can differ. Record the **image digest/JDK build, cgroup version, and Docker flags** before comparing metrics.

## 11. Kubernetes: CPU Request Is Not CPU Limit

A typical Kubernetes configuration:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "1500m"
    memory: "512Mi"
~~~

Meaning:

- `requests.cpu=500m`: requests **0.5 CPU** for scheduling and platform resource-allocation weighting.
- `limits.cpu=1500m`: CPU limit of **1.5 CPU-equivalent**, typically implemented via CFS quota.
- `memory limit=512Mi`: container memory limit, **not synonymous** with JVM heap `-Xmx` always equaling 512 MiB.
- When no CPU limit is set, CPU request **does not automatically become** a hard CPU quota. The container can burst if CPU is idle, subject to weight/contention.

With a modern JVM, setting only a CPU request **does not guarantee** `Runtime.availableProcessors()` automatically decreases to match the request. If the platform has no hard quota, the JVM may see many host/affinity CPUs. When deciding thread pool sizes, you must look at **effective resources** and throughput requirements, not just read YAML.

### 11.1. What Happens with 500m Request and 1500m Limit?

The host may have 32 logical CPUs, the container cpuset may not be narrow, and the quota equals 1.5. The JVM may report **2 active processors** if the heuristic rounds the quota up. Thus:

~~~text
Host:             32 logical CPUs
CPU request:      0.5 CPU (scheduling)
CPU limit:        1.5 CPU (hard quota, if enforced)
JVM active:       an integer matching detection/override
Actual CPU usage: varies depending on workload and throttling
~~~

Do not call `requests.cpu=500m` "the container can only use 0.5 CPUs."

### 11.2. CPU Manager and Pinned CPUs

Some Kubernetes clusters have a CPU Manager policy that allows assigning a specific set of CPUs to eligible workloads. However, simply having CPU requests/limits **does not** grant exclusive pinned cores. Conditions may include QoS class, integer CPU count, CPU Manager policy, kubelet version, and node resources.

If a Pod has pinned CPUs, you should still verify the effective cpuset, quota, and host contention in the actual environment.

### 11.3. Observing JVM and Kubernetes Together

With appropriate administrative access, inspect:

- The container's actual request/limit manifest.
- Pod/container metrics (CPU usage over time).
- Cgroup quota, period, cpuset, and throttling.
- JVM `Runtime.availableProcessors()` and `-XshowSettings:system`.
- GC/JIT/thread pools if the application is slow.

A point-in-time `kubectl top` metric does not show past throttling spikes and does not replace inspecting limit configurations.

## 12. CPU Throttling and Its Impact on Java Latency

### 12.1. The JVM Sees Two CPUs but Still Gets Throttled

Suppose Java has multiple CPU-bound threads, the quota is 1.5 CPUs, and the cpuset allows two CPUs:

1. Threads run and consume CPU time on the allowed CPUs.
2. The cgroup exhausts 150 ms of CPU time before the 100 ms period ends.
3. The scheduler throttles the cgroup until the new period (per kernel policy).
4. Requests needing CPU continue to experience extended **wall-clock latency**.
5. During high load, p95/p99 latency can worsen even when Java has no lock contention or slow database calls.

This explains why a JVM with `availableProcessors()==2` has no guarantee of providing 2.0 CPU-equivalents continuously.

### 12.2. Garbage Collector and JIT Also Consume CPU Quota

Application threads are not the only consumers of CPU time. HotSpot can run GC/JIT threads; when CPU quota is too tight:

- Parallel GC phases may struggle to get scheduled enough CPU.
- A GC pause measured in **wall time** can lengthen because workers contend for CPU or get throttled.
- JIT compilation and other runtime tasks also compete for the budget.
- Many runnable threads can increase scheduler overhead and context switching.

Do not attribute every long GC pause to quota; inspect GC logs, heap pressure, CPU throttling, CPU usage, and host contention.

### 12.3. How to Identify Throttling

Read `cpu.stat` twice within the same high-latency window:

~~~text
t1: nr_periods=1000, nr_throttled=200
t2: nr_periods=1100, nr_throttled=260

Delta nr_periods    = 100
Delta nr_throttled  = 60
Ratio of throttled periods = 60%
~~~

This is only the **ratio of periods**. It does not prove by itself that 60% of wall time was throttled or 60% of request latency was lost. You must also compare delta `throttled_usec`, CPU usage, and the request timeline.

### 12.4. Distinguishing Causes with Similar Symptoms

| Observation | What could it be? | What to cross-check |
| --- | --- | --- |
| High latency and rising `nr_throttled` | Quota is being hit | CPU usage, period/quota, runnable threads |
| High latency but low CPU | I/O, locks, downstream | JFR, distributed tracing |
| CPU usage near quota without throttling | CPU-bound workload completing within quota | Throughput, scheduler, saturation |
| JVM sees too many host CPUs | Missing/unrecognized quota, override flag, shares-only | `-XshowSettings:system`, JDK build, cgroup |
| JVM sees very few processors | Overly small cpuset, low quota, or config | Effective cgroup, overrides |
| GC pauses increase right during throttling | GC workers may be starved of CPU | GC logs + `cpu.stat` + container metrics |
| Container has no quota but is slow | Host contention or I/O/locks | CPU queue, affinity, weight, JFR |

Causal reasoning requires multiple signals and repeated measurements; a single isolated number at one point in time is not enough.

## 13. How to Choose an Appropriate Configuration

### 13.1. Do Not Tune by Guesswork

A safe procedure:

1. Record the host logical CPUs, but do not treat them as an entitlement.
2. Determine the actual quota/period, cpuset/affinity, and relative weight.
3. Check `Runtime.availableProcessors()` of the running JVM.
4. Check the actual number of threads created by the application, GC, and thread pools.
5. Inspect throttling, CPU utilization, and latency/throughput on the same timeline.
6. If excessive concurrency is observed, adjust application thread pools or `ActiveProcessorCount` in a **test environment**.
7. If CPU demand exceeds budget, consider adjusting CPU limits/requests, workload, or load-distribution architecture.
8. Compare before/after with the same JDK, image, CPU quota, traffic, and host conditions.

### 13.2. When Is ActiveProcessorCount Useful?

If the environment only uses CPU shares/weight without a hard CPU quota, a modern JDK may see a large number of CPUs from the host/affinity. If the JVM and frameworks create more thread pools than intended for the service's expected resources, `-XX:ActiveProcessorCount=N` can be used to control sizing.

However, deciding `N` must be based on **benchmark results/operational conditions**, not simply taking `requests.cpu` and rounding without examining load characteristics.

### 13.3. Should You Disable UseContainerSupport?

Usually **no**. Disabling container support can cause the JVM to rely on the host/OS view and ignore Docker cgroup limits. If you want to test JVM behavior, you can compare with/without the flag in a diagnostic environment, but do not put `-XX:-UseContainerSupport` in as the default operational configuration.

### 13.4. Does Increasing Java Threads Create More CPU?

No. More platform threads or virtual threads can help an application handle I/O-waiting tasks concurrently, but they do not increase the total allocated CPU bandwidth. If the workload is **CPU-bound**, increasing runnable threads excessively can increase contention and throttling.

With virtual threads from JDK 21, the number of virtual threads is a concurrency concept, not a processor count or quota. Do not use virtual thread count as grounds to say a container has more CPU.

## 14. Common Misconceptions

| Misconception | Why is it wrong? | Correct approach |
| --- | --- | --- |
| Host has 32 CPUs so Java in container has 32 CPUs | Container may have quota/cpuset | Check cgroup and JVM |
| `lscpu` is the number of CPUs the cgroup may use | It usually displays host topology | Use cpuset/affinity + quota |
| 2 JVM active CPUs means 2 dedicated physical cores | Active count is a number the JVM uses for sizing | Verify effective quota/affinity |
| Quota 1.5 means there are 1.5 CPUs in cpuset | Cpuset lists integer CPU IDs | Separate execution location from CPU time |
| Shares 256 means 0.25 CPU quota | Shares are a relative weight | Use quota for hard cap |
| Cgroup v2 `cpu.max=max` means no limits at all | Cpuset or parent cgroup may still apply | Check effective hierarchy |
| Kubernetes CPU request equals CPU limit | Request guides scheduling, limit applies quota | Read both |
| Java 10 and modern JDKs compute shares the same way | JDK-8281181 changed the default | Check JDK update/build |
| ActiveProcessorCount grants extra CPUs | Flag does not change kernel cgroups | Change quota in orchestrator |
| Disabling UseContainerSupport gives more CPU | Kernel still enforces limits; JVM may size poorly | Keep default detection |
| availableProcessors is always fixed | Javadoc allows it to change | Check pools and runtime behavior |
| 100% CPU usage always means one physical core | Tools have different denominators | Read metric semantics |
| Increasing threads speeds things up | Can cause CPU contention | Benchmark under realistic load |
| 60% throttling means 60% throughput loss | Period ratio differs from impact level | Measure alongside request latency |
| Unlimited quota means no host CPU contention | Scheduler still manages shared resources | Inspect host contention |
| Many virtual threads means many CPUs | Virtual threads do not create CPU capacity | Separate concurrency from CPU bandwidth |

## 15. Deployment Checklist and Self-Check Questions

### Checklist for Application Developers

- [ ] Distinguished host logical CPUs, physical cores, and vCPUs?
- [ ] Distinguished CPU request, limit, cpuset/affinity, and shares/weight?
- [ ] Understood that quota/period can produce a **fractional** CPU-equivalent?
- [ ] Aware that `Runtime.availableProcessors()` returns an **integer**?
- [ ] Do not use processor count to infer CPU usage or reserved cores?
- [ ] Do not hardcode thread counts based on host CPU count when a quota exists?
- [ ] Aware that thread pools might not resize when resources change?
- [ ] Checked JVM vendor/build and cgroup v1/v2 support?
- [ ] Use `ActiveProcessorCount` only when there is a clear sizing goal?
- [ ] Evaluated GC/JIT/application worker overhead within the quota?

### Checklist for Operations

- [ ] Recorded effective CPU quota/period and cpuset in the container?
- [ ] Verified shares/weight are relative priority, not hard quota?
- [ ] Ran `java -XshowSettings:system -version` on the exact image?
- [ ] Used `-Xlog:os+container=trace` when diagnostics are needed?
- [ ] Measured `cpu.stat` deltas alongside the latency window?
- [ ] Compared CPU usage, runnable threads, p95/p99, and GC pauses?
- [ ] Checked whether the JDK version includes the JDK-8281181 change?
- [ ] Kept container support enabled by default instead of disabling it arbitrarily?
- [ ] Benchmarked before/after changing JVM active processor count?
- [ ] Verified that changing CPU resources does not automatically adjust every thread pool?

### Questions

**1. The host has 32 logical CPUs, the cpuset has 2 CPUs, and the quota is 1.5. Is the container guaranteed two physical cores?**

No. It can run on two logical CPUs within the allowed set, but CPU time is limited by the quota; exclusive CPU ownership depends on the scheduler/orchestrator.

**2. Why can Java return `availableProcessors()==2` even when the quota is only 1.5?**

Because the API returns an integer used for JVM ergonomics; the CPU-equivalent quota is a fractional value. Do not treat the integer value as guaranteed CPU bandwidth.

**3. Are CPU shares/weights a hard limit?**

No. They are relative weights under CPU contention; a hard CPU bandwidth limit uses quota/period.

**4. What does `cpu.max=150000 100000` mean?**

It permits consuming a total of 150000 microseconds of CPU time per 100000 microseconds of wall time, equivalent to 1.5 CPUs.

**5. Does `cpu.max=max 100000` prove the container can use all host CPUs?**

No. It only indicates there is no hard quota at the current field; affinity, parent cgroups, and contention still apply.

**6. Is a Kubernetes request of 500m always a 0.5 CPU quota?**

No. Request is primarily used for scheduling and priority; CPU limit is typically what is enforced via quota.

**7. Do JDK 10 and newer JDKs derive processor count from CPU shares the same way?**

No. Change JDK-8281181 removed CPU shares from the default active processor count calculation on updated JDKs.

**8. Does `-XX:ActiveProcessorCount=4` grant 4 real CPUs?**

No. It overrides the CPU count the JVM uses for certain sizing decisions without changing cgroup limits.

**9. Should you use `-XX:-UseContainerSupport` to "unlock" CPU?**

No. The kernel still limits CPU; the flag only affects how the JVM detects resources, and disabling it easily causes poor sizing.

**10. What does `nr_throttled` increasing from 200 to 260 over 100 periods indicate?**

There were 60 periods with throttling out of the 100 observed periods; do not directly infer a 60% throughput loss.

**11. How do you observe real active CPUs and quota?**

Read `Runtime.availableProcessors()`, `java -XshowSettings:system -version`, and the appropriate cgroup files directly inside the target environment.

**12. Does increasing threads or virtual threads change the CPU quota?**

No. Threads are a concurrency mechanism; CPU quota/bandwidth is managed by the kernel/container runtime.

## 16. Official Sources That Still Apply

- [Oracle JDK 10 Release Notes — Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): JDK-8146115, Docker CPU/memory detection since Java 10 and `UseContainerSupport`/`ActiveProcessorCount`.
- [Oracle Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:ActiveProcessorCount`, `-XX:-UseContainerSupport`, and `-Xlog:os+container=trace`.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): confirms container support and modern JVM options.
- [Oracle Java SE 17 — Runtime.availableProcessors()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): JVM processor count value, which may change during JVM lifetime.
- [Oracle JDK 19 Release Notes](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): JDK-8281181 on CPU shares being ignored when computing active processor count.
- [Oracle JDK 17.0.4 Release Notes](https://www.oracle.com/java/technologies/javase/17-0-4-relnotes.html): same JDK-8281181 change updated in the 17 line.
- [Docker Docs — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/): meaning of `--cpus`, `--cpu-quota`, `--cpu-period`, `--cpuset-cpus`, and `--cpu-shares`.
- [Linux Kernel Docs — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.weight`, `cpu.stat`, and cpuset.
- [Kubernetes Docs — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU requests and limits.
- [Red Hat Developer — Java 17 Container Awareness](https://developers.redhat.com/articles/2022/04/19/java-17-whats-new-openjdks-container-awareness): cgroup v2 support and `-XshowSettings:system`.
- [AWS Containers — JVM memory, CPU, and classpath best practices for Java containers](https://aws.amazon.com/blogs/containers/jvm-memory-cpu-and-classpath-best-practices-for-java-containers-on-aws/): current guidance on CPU shares-only, CFS quotas, and JVM behavior in containers.

**Summary:** **Host CPU count is not a container's CPU entitlement**. Cpuset/affinity limits execution location; CPU quota limits CPU time; shares/weight are only relative priority; `Runtime.availableProcessors()` is an integer the JVM uses for ergonomics. Java 10 improved container resource detection, but modern JDKs changed how CPU shares are handled by default. To explain performance, you must inspect **JDK build, cgroup quota/period, cpuset/affinity, active processor count, CPU usage, and actual throttling** together.