# HotSpot Container Awareness on Supported Platforms (Java 10+)

## 1. The Problem: Does the JVM See the Container's CPUs or the Entire Host?

A Linux machine may have dozens of physical or logical CPU cores, yet a container running a Java application is allocated only **a portion of those resources** according to Docker, containerd, or Kubernetes policies. If the JVM uses the **host's** CPU count and memory size instead of the container's effective limits, automatic decisions regarding thread counts, garbage collection, and heap size may not match the resources actually granted.

Starting in **JDK 10**, HotSpot improved **container awareness on Linux**: the JVM can use CPU/memory limit information from the container environment to make resource decisions instead of only looking at total host resources. This feature **remains supported and enabled by default** on HotSpot on eligible Linux platforms in modern JDK releases.

Conceptual illustration:

```text
Linux Host: 32 logical CPUs
        |
        +--- Container A: CPU quota equivalent to 2 CPUs
        |          |
        |          +--- HotSpot detects the limit and adjusts CPU ergonomics
        |
        +--- Container B: different cpuset limit
                   |
                   +--- HotSpot may see a different effective CPU set than Container A
```

**Core point:** the number returned by `Runtime.getRuntime().availableProcessors()` on HotSpot with container support is the **effective CPU count the JVM uses for many internal decisions**, not necessarily the host's total cores and not "the number of exclusively allocated physical cores." The Linux kernel remains the component that **enforces resource limits**; HotSpot only reads/interprets those limits to self-tune.

This article focuses on **container awareness on supported platforms**, rather than assuming every JVM or every operating system shares the same detection mechanism.

## 2. This Capability Belongs to HotSpot and the OS, Not the Java Language

Three layers must be distinguished:

1. **Java language:** syntax like `var`, `record`, `switch`... decided by the compiler.
2. **Java libraries:** APIs such as `Runtime.availableProcessors()` called by Java code to query resource information.
3. **HotSpot VM and Linux kernel:** how the JVM calculates CPU/memory from process affinity and cgroups.

**Container awareness is a VM/runtime capability**, not a Java 10 syntax feature. The following code has been valid for a long time:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println(processors);
```

What changed in HotSpot is **how the effective value is determined in a Linux container environment**. When the JVM supports it and can read the limits, the returned CPU count may differ from the host's CPU count.

### Historical and Current Scope

- **JDK 10:** Oracle noted improvements to HotSpot Docker/container detection for CPU and memory, along with the `-XX:-UseContainerSupport` option.
- **Current JDKs:** the feature continues to be supported on **Linux** per HotSpot launcher documentation; it can detect the cgroup types supported by that JDK version.
- **cgroup v2:** newer HotSpot/OpenJDK releases added support for the unified hierarchy, not just the older cgroup v1 style.
- **Branch updates:** features and bug fixes may be backported; do not judge accurately from the feature number alone without knowing the **update, vendor, and build**.

This information helps explain the feature's evolution; it **does not recommend running new applications on maintenance-obsolete JDK 10**. For production, choose a JDK release still receiving vendor updates and test on the exact runtime image being deployed.

## 3. What Does "Supported Platform" Specifically Mean?

Current Oracle Java SE launcher documentation describes `UseContainerSupport` as a **Linux only** feature. Therefore, you must consider **the operating system where the Java process actually runs**, not just the OS of the laptop used to run container tooling.

| Environment | Can HotSpot container detection apply as described? | Notes |
| --- | --- | --- |
| HotSpot running **inside a Linux container**, supported Linux kernel/cgroup | **Yes** | Primary use case; enabled by default |
| HotSpot running directly on a Linux host | Same HotSpot code running on Linux | May see host resources or process cgroup limits; do not infer "running in Docker" |
| Linux container running via Docker Desktop on Windows/macOS | **Possibly**, because the Java process actually runs inside a **Linux VM/container** | Must check the JDK and cgroups **inside the container**, not the host JVM |
| HotSpot running directly on Windows | **Do not apply this Linux-only flag** | Some builds do not recognize `-XX:-UseContainerSupport` |
| HotSpot running directly on macOS | **Do not expect Linux cgroup awareness** | macOS does not provide the same Linux cgroup API |
| Non-HotSpot JVM implementation | **Implementation-dependent** | Do not assume HotSpot flags/support are Java SE standards |

**Support conditions include OS + CPU architecture + JDK build/vendor + cgroup configuration.** Older descriptions might limit support to a specific architecture, whereas newer runtime releases support additional architectures. Do not apply an architecture list from old JDK docs to evaluate a new HotSpot; check the documentation **of the distribution and build actually running**.

On native Windows, for example, JDK 24 may report `Unrecognized VM option 'UseContainerSupport'` when passing the Linux-only disable flag. That is a **platform difference**, not proof that a Linux container would also go undetected.

**Do not use the `KUBERNETES_SERVICE_HOST` environment variable, the existence of `/.dockerenv`, or the hostname as a sole check** to conclude that CPU quota was read and applied by HotSpot. They do not replace effective cgroup information.

## 4. What Does HotSpot Read from Linux?

Linux uses **control groups (cgroups)** to allocate, limit, and account for resources for a group of processes. Container runtimes and Kubernetes typically express CPU/memory policies through these kernel mechanisms.

Relevant information:

| Information Source | What it can express | Relation to HotSpot |
| --- | --- | --- |
| **CPU quota + period** | Amount of CPU time allowed within a period | Helps HotSpot compute effective CPU for many ergonomics algorithms |
| **CPU set / processor affinity** | Logical CPUs the process is allowed to run on | Constrains the practical set of processors the process can use |
| **CPU weight / shares** | **Relative** priority during CPU contention | **Should not be treated as a hard CPU count**; modern HotSpot does not use shares as CPU count by default |
| **Memory limit** | Cgroup memory limit | Affects how the JVM automatically chooses some memory ergonomics values |
| **Kernel/cgroup accounting** | Resource usage parameters and effective limits | Can be viewed via logging/settings or system monitoring sources |

Depending on the Linux system, the cgroup structure may be:

- **cgroup v1:** CPU/memory/cpuset controllers are usually in separate hierarchies.
- **cgroup v2:** unified hierarchy, e.g., `cpu.max`, `cpuset.cpus.effective`, and `memory.max`.

With cgroup v2, `cpu.max` typically contains two values: **quota** and **period** (in microseconds), or the token `max` when there is no hard quota. For example:

```text
cpu.max: 200000 100000
```

In terms of quota, this ratio equals **2 CPUs** per 100,000-microsecond period. However, the actual `availableProcessors()` value may still be affected by cpuset/affinity and the HotSpot release's algorithm, rather than **always** being just the quotient of these two numbers.

**Do not manually edit files in `/sys/fs/cgroup` just to "force the JVM to see the desired CPU count."** In Docker/Kubernetes, configure resources via the container runtime/orchestrator and let the kernel manage them; use diagnostics to observe.

## 5. Direct Impact on `Runtime.availableProcessors()`

Java API:

```java
int n = Runtime.getRuntime().availableProcessors();
```

The Javadoc describes this as the number of processors available to the Java VM. On container-aware HotSpot, this value may be based on:

- The set of CPUs allowed via affinity/cpuset.
- CPU quota/period if present.
- Linux/cgroup environment information detected by HotSpot.
- An explicit override such as `-XX:ActiveProcessorCount`.

**This number is an integer; it is not a "millicore" count or a CPU utilization percentage at measurement time.** For example, a `1500m` limit in Kubernetes equals 1.5 CPUs of compute time, but `availableProcessors()` remains an integer and may be rounded/capped by HotSpot depending on the actual configuration.

Do not assert:

- `availableProcessors() == physical core count`.
- `availableProcessors() == host core count`.
- `availableProcessors() == requests.cpu`.
- `availableProcessors() == limits.cpu` in every case, especially with fractional CPUs, cpuset, or affinity.

You should observe the actual value inside a container running the same image and resource spec as production.

## 6. Current Control Flag: `UseContainerSupport`

On **Linux** HotSpot, the launcher documentation describes:

```bash
java -XX:+UseContainerSupport -version
java -XX:-UseContainerSupport -version
```

- `-XX:+UseContainerSupport`: enables reading container info so the JVM can determine effective CPU/memory.
- `-XX:-UseContainerSupport`: disables this mechanism, typically causing the JVM to compute resources from the host/OS view and other limits the OS still reports.
- On supported Linux, it is **enabled by default**; normally there is **no need** to add `-XX:+UseContainerSupport`.

**Disabling container support does not cancel limits enforced by the kernel.** A container subject to a CPU quota can still be throttled by the kernel, even if the JVM sizes worker threads based on host resources. What changes is **VM heuristics**, not OS-granted CPU entitlement.

Nor should you disable container support just to "increase throughput": if the JVM creates too many threads or sets an improper memory budget, the program may suffer contention, poor GC behavior, or stricter resource limits.

On **Windows/macOS hosts**, do not rely on the availability of this Linux-only flag. Use it only when documentation and a flag check on the target runtime confirm support.

## 7. `-XX:ActiveProcessorCount`: Intentional Override

HotSpot provides the option:

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar
```

For a Java process on supported HotSpot, this option specifies the effective number of CPUs the VM uses for **many CPU ergonomics calculations**, such as choosing GC worker counts or `ForkJoinPool`.

The launcher Javadoc also states: **`ActiveProcessorCount` is honored even when `UseContainerSupport` is disabled**.

Comparison on Linux:

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar

java -XX:-UseContainerSupport \
     -XX:ActiveProcessorCount=2 \
     -jar app.jar
```

With a simple Java application reading `Runtime.getRuntime().availableProcessors()`, both commands above can report `2` on current HotSpot.

**What does not change:**

- `ActiveProcessorCount` **does not** alter Linux `cpu.max` or cpuset.
- It **does not grant extra CPU** beyond the container quota.
- It does not mean an application's custom thread pool will resize if the pool is hardcoded.
- It does not guarantee the thread count in every subsystem equals the exact specified value.

Use this flag when there is a **valid operational reason**, such as when VM heuristics do not suit the workload or the system has explicit partitioning requirements. For most modern Linux container applications, **observe the default behavior first**; do not add the flag just because of an old optimization tip.

## 8. CPU Requests, Limits, and CPU Shares in Kubernetes

In Kubernetes, resource fields have distinct meanings:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "2"
    memory: "512Mi"
```

This is a **container configuration snippet** placed inside a valid Pod/Deployment manifest, not a complete YAML file.

- `requests.cpu = 500m` is the requested amount **for scheduling/resource-share management**; typically tied to CPU weight/shares, **not a hard limit of 0.5 CPU**.
- `limits.cpu = 2` may be represented by the container runtime as a Linux **CPU quota**.
- `limits.memory = 512Mi` is a memory limit; **not a guaranteed `-Xmx` value**.
- A pod may have additional limits from cpuset, CPU Manager, ancestor cgroups, or node policies.

**Important change that still applies:** modern HotSpot/OpenJDK **no longer uses CPU shares as the effective CPU count by default**. Oracle JDK 19 release notes and JDK 17 updates document this change because shares reflect **relative** weight rather than a hard CPU count.

Therefore, do not apply an outdated formula like:

```text
CPU count = requests.cpu / 1000
```

to predict `availableProcessors()`. It misinterprets requests and does not reflect modern HotSpot algorithms.

Instead of guessing from YAML, confirm the **effective CPU count** in the running JVM and cgroup. In Kubernetes, remember that requests and limits can also be modified by defaulting, admission policies, LimitRange, or other governance layers.

## 9. cgroup v1 and cgroup v2: Why Care About the JDK Build?

If the Linux runtime uses cgroup v2, a JDK/HotSpot that is too old and lacks support for it may **fail to detect container limits properly**. This is a practical compatibility difference when migrating nodes or upgrading the kernel/container runtime.

Current Kubernetes recommends using OpenJDK/HotSpot with full cgroup v2 support; for instance, JDK 17, 21, and newer releases include this support. Beyond the feature release, **sufficiently recent updates** are still required if you must maintain an older branch.

To understand what the Linux environment uses:

```bash
test -e /sys/fs/cgroup/cgroup.controllers \
  && echo cgroup-v2-present \
  || echo cgroup-v2-not-detected
```

This checks **one filesystem indicator** for cgroup v2; it is not an inventory of all mounts/controllers or proof that HotSpot has successfully applied limits.

On a readable cgroup v2 system:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
```

Values may be `max`, quota/period numbers, CPU lists, or memory limits. **Do not hardcode the output** of these commands: it depends on the kernel, cgroup hierarchy, and permissions inside the container.

More important than reading files is **comparing what the kernel enforces with what the JVM reports** via `-XshowSettings:system` and HotSpot container logs. One coincidentally matching number is not enough to prove all ergonomics code paths are set properly.

## 10. Diagnosing with `-XshowSettings:system`

On current HotSpot/Oracle Java for **Linux**, the following command asks the Java launcher to print OS/container info and continue:

```bash
java -XshowSettings:system -version
```

A **Linux container environment using cgroup v2** might report:

```text
Operating System Metrics:
    Provider: cgroupv2
    Effective CPU Count: 4
    CPU Period: 100000us
    CPU Quota: 400000us
    ...
    Memory Limit: 4.00G
```

This is a **sample output observed on OpenJDK 21 in a Linux container**, **not a fixed expected output** for every machine. Fields may change, be hidden, or report unlimited values when the system applies no quota.

**How to read it correctly:**

- `Provider: cgroupv2` indicates the metrics provider used in the example.
- `Effective CPU Count` is the effective CPU count computed by HotSpot.
- `CPU Quota` and `CPU Period` are kernel metrics; not instantaneous CPU usage.
- `Memory Limit` is the observed container limit; **not guaranteed by default to equal Java max heap**.

`-XshowSettings:system` is documented as **Linux only** in the launcher docs. Do not force a native Windows/macOS JVM to print the same data or accept the option identically to Linux.

## 11. Deep Diagnostics with Unified Logging

HotSpot provides unified logging with the `os+container` tag:

```bash
java -Xlog:os+container=trace -version
```

At the `trace` level, the JVM can print details of cgroup detection, CPU/memory limits, and reasons why data could not be read. For less verbose logs, you can use:

```bash
java -Xlog:os+container=debug -version
```

Example of a meaningful line:

```text
Detected cgroups v2 unified hierarchy
```

On OpenJDK 21, debug-level logs in a test environment show cgroup v2 being detected. **Do not assert exact log strings** in cross-version unit tests; wording, line counts, and tags can change across builds/vendors.

If the log lacks expected container information:

1. Confirm you are running **HotSpot on Linux**, not a Windows/macOS host launcher.
2. Confirm the version/vendor/build of `java` being used.
3. Check cgroup v1/v2 and mount permissions on Linux.
4. Check whether `UseContainerSupport` is disabled.
5. Check quota, cpuset, and ancestor cgroup limits.
6. Check whether the Java process is actually running **inside the container/pod being measured**.

Do not leave trace logging enabled continuously in production without controlling I/O cost and verbosity; use it in test environments or during an authorized diagnostic window.

## 12. Why Might the JVM CPU Count Differ from Expectations?

Suppose Kubernetes declares `limits.cpu: "2"`, yet the diagnostic command reports something other than `2`. Possibilities include:

- CPU quota is not actually applied to the process's cgroup as expected.
- CPU set/affinity or ancestor cgroup limits have a different effective value.
- An `-XX:ActiveProcessorCount` flag overrides the auto-detected result.
- Container support is disabled or the JDK build does not support the active cgroup type.
- Metrics were collected from the **node/host** instead of inside the container.
- The OS/container runtime changed limits, and the HotSpot version has its own caching/re-reading behavior.
- Rounding behavior for fractional quotas and minimum CPU counts differs from manual calculation.

**Do not immediately conclude "HotSpot has a bug" just because two numbers differ.** Inspect the **trio**: intended configuration, actual cgroup state, and what the JVM received.

Nor should you use the JVM's CPU count as a measure of **CPU utilization**. To know how much CPU a process is using or whether throttling is occurring, use OS/container metrics and appropriate observability systems.

## 13. Relating CPU Count to Thread Pools and GC

HotSpot uses the effective CPU count for many automatic decisions:

- Worker thread sizing for certain garbage collectors.
- Certain VM parallel/concurrent activity calculations.
- Defaults or heuristics of libraries/runtimes that depend on `availableProcessors()`.
- Some executors or frameworks that may use CPU count as a parallelism hint.

However, **not every thread pool automatically equals `availableProcessors()`**. For example, `ForkJoinPool.commonPool()` has its own parallelism policy; application thread pools may be configured to a fixed value via properties or deployment settings.

```java
int available = Runtime.getRuntime().availableProcessors();
int configuredWorkers = Math.min(available, 8);
```

This is **an application policy example**, not a default HotSpot algorithm or the optimal answer for every workload. Choosing worker counts must consider CPU-bound/I/O-bound characteristics, blocking, virtual threads, and latency requirements.

**If the quota is 2 CPUs but an application spawns 100 CPU-bound workers**, the kernel does not automatically grant more CPU. Work may suffer contention/throttling; container awareness helps provide better defaults, but does not replace profiling/load testing.

## 14. CPU Count Is Completely Different from Heap and Memory Limits

This article belongs to the CPU topic, but **container awareness** also involves memory. Do not conflate the two quantities:

```java
int cpuCount = Runtime.getRuntime().availableProcessors();

long heapMax = Runtime.getRuntime().maxMemory();
```

- `cpuCount`: effective CPU count according to the VM.
- `heapMax`: maximum heap limit the JVM can allocate under the current configuration.
- `heapMax` is **not** the container's RAM capacity, nor is it the process's total RSS.
- JVM memory is also used for metaspace, thread stacks, direct buffers, code cache, native/JNI, and many other areas.

In a Linux container, the memory limit can participate in **default heap size selection**, unless overridden by `-Xmx`/other flags. However, you should not infer from `Memory Limit: 512Mi` that `Runtime.maxMemory() == 512MiB`.

To manage production memory, combine the container memory limit with heap sizing and a native memory budget; do not assume merely enabling `UseContainerSupport` eliminates all OOMKill risks.

## 15. Complete Java 17+ Program: Verifying CPU Ergonomics on Linux HotSpot

The following program is designed to **avoid hardcoding host/container CPU counts**, while verifying a reproducible contract: `-XX:ActiveProcessorCount=2` makes the child JVM report `availableProcessors() == 2`; on Linux HotSpot, this option remains effective if `-XX:-UseContainerSupport` is enabled.

To run standalone, it uses `ProcessBuilder` to launch three child JVMs using the **same Java binary running the parent program**, avoiding accidentally picking another JDK from `PATH`.

Create file `ContainerCpuProbe.java`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class ContainerCpuProbe {

    record Result(int exitCode, int processors, boolean heapPositive) { }

    static Result child(String... vmOptions) throws Exception {
        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";

        String javaPath = Path.of(
                System.getProperty("java.home"), "bin", executable)
                .toString();

        List<String> command = new ArrayList<>();
        command.add(javaPath);
        command.addAll(Arrays.asList(vmOptions));
        command.add("-cp");
        command.add(System.getProperty("java.class.path"));
        command.add(ContainerCpuProbe.class.getName());
        command.add("--child");

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);

        int exit = process.waitFor();
        int cpus = -1;
        boolean heapPositive = false;

        for (String line : output.split("\\R")) {
            if (line.startsWith("processors=")) {
                cpus = Integer.parseInt(
                        line.substring("processors=".length()));
            } else if (line.startsWith("heapPositive=")) {
                heapPositive = Boolean.parseBoolean(
                        line.substring("heapPositive=".length()));
            }
        }

        return new Result(exit, cpus, heapPositive);
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("--child")) {
            System.out.println("processors="
                    + Runtime.getRuntime().availableProcessors());
            System.out.println("heapPositive="
                    + (Runtime.getRuntime().maxMemory() > 0));
            return;
        }

        if (!System.getProperty("os.name")
                .equalsIgnoreCase("Linux")) {
            System.out.println(
                    "platform=non-Linux; use Linux HotSpot to test cgroups");
            return;
        }

        Result automatic = child();
        Result forced = child("-XX:ActiveProcessorCount=2");
        Result disabled = child(
                "-XX:-UseContainerSupport",
                "-XX:ActiveProcessorCount=2");

        boolean automaticOkay = automatic.exitCode() == 0
                && automatic.processors() > 0
                && automatic.heapPositive();

        boolean forcedOkay = forced.exitCode() == 0
                && forced.processors() == 2
                && forced.heapPositive();

        boolean disabledOkay = disabled.exitCode() == 0
                && disabled.processors() == 2
                && disabled.heapPositive();

        System.out.println("auto.cpuAndHeapValid=" + automaticOkay);
        System.out.println("forced.cpuTwo=" + forcedOkay);
        System.out.println(
                "forced.withContainerDisabled=" + disabledOkay);

        if (!automaticOkay || !forcedOkay || !disabledOkay) {
            throw new AssertionError(
                    "HotSpot option verification failed");
        }

        System.out.println("tests=PASS");
    }
}
```

Compile and run on **Linux with HotSpot JDK 17+** that has permission to launch child JVMs:

```bash
javac --release 17 ContainerCpuProbe.java
java ContainerCpuProbe
```

Verified output on an **OpenJDK 21 Linux container**:

```text
auto.cpuAndHeapValid=true
forced.cpuTwo=true
forced.withContainerDisabled=true
tests=PASS
```

**What do the results prove?**

1. `auto.cpuAndHeapValid=true`: the default JVM starts cleanly and reports a positive CPU count and heap limit.
2. `forced.cpuTwo=true`: setting `ActiveProcessorCount=2` causes the child JVM to report `2`.
3. `forced.withContainerDisabled=true`: on Linux HotSpot, the CPU override flag **remains effective** when container awareness is disabled.
4. `tests=PASS` appears only if all three verification conditions pass.

**Limitations of this test:** it **does not verify the JVM is running in a container**, **does not measure CPU quota/cpuset**, and **does not prove** specific memory limits or CPU quotas were read accurately. To do that, use a Linux container environment with defined resource limits and cross-check `-XshowSettings:system`, `-Xlog:os+container`, and actual cgroups.

If run on a Windows/macOS host, the program **does not run the Linux-only flag test** and prints a platform notice; do not treat that as a test failure. If using a non-HotSpot JVM, check `-XX` option support first.

## 16. Direct Verification with Docker: CPU Limits on Linux

To verify real detection, run Java **inside a Linux container with explicit limits**.

Example on a system with Docker Engine or Docker Desktop using Linux containers:

```bash
docker run --rm --cpus=2 --memory=512m \
    eclipse-temurin:21-jdk \
    java -XshowSettings:system -version
```

This is an **illustrative command requiring Docker and image-pull permissions**; metrics depend on the host, Docker backend, cgroups, and runtime build. Do not treat the sample output below as verified results for any arbitrary Docker image:

```text
Operating System Metrics:
    Provider: cgroupv2
    Effective CPU Count: 2
    ...
    Memory Limit: 512.00M
```

**Reading the meaning correctly:**

- `--cpus=2` represents a processing-time CPU limit via Docker quota.
- `--memory=512m` sets the cgroup memory limit.
- `-XshowSettings:system` asks the JVM to print system/container metrics **seen from inside the container**.
- Actual output may show `cgroupv1`, `cgroupv2`, or another format; when CPU count is unexpected, inspect quota/cpuset/flags and HotSpot logs.
- If the kernel or runtime does not apply limits as expected, looking only at the outer Docker command is insufficient.

You can cross-check on the same image/host:

```bash
docker run --rm --cpus=2 --memory=512m \
    eclipse-temurin:21-jdk \
    java -Xlog:os+container=debug -XshowSettings:system -version
```

You do not need to add `-XX:+UseContainerSupport` on modern Linux HotSpot if the flag is already on by default.

## 17. Testing in Kubernetes: Avoid Confusing Request, Limit, and Real Environment

In a Java Pod, the proper verification procedure is:

1. Check the application container's `requests` and `limits`, including values after admission/defaulting.
2. Check the JDK build/vendor, Linux platform, and VM configuration running **inside the Pod itself**.
3. Use `Runtime.getRuntime().availableProcessors()` to see the VM's effective CPU count.
4. Use `java -XshowSettings:system -version` or `os+container` logs on the same image if conditions permit.
5. Cross-check with cgroup `cpu.max`/cpuset on the node/container; account for read permissions and namespaces.
6. Monitor CPU throttling, latency, GC threads, and performance, not just a core-count snapshot.

Example `kubectl exec` to run a diagnostic command assuming the container has `java` and cluster policy allows it:

```bash
kubectl exec deploy/java-service -- \
    java -XshowSettings:system -version
```

This is illustrative syntax for a Deployment named `java-service` in the current namespace; if names, namespaces, or containers differ, use the actual resources. In production, a debug pod/observability tooling may be preferable to launching an extra JVM inside a resource-constrained container.

**Do not infer effective CPU count by summing the CPU limits of a multi-container Pod**: limits may apply per cgroup/container, and the JVM reads the effective constraints on **the cgroup containing the Java process itself**.

If the application must run on cgroup v2, Kubernetes recommends choosing a JDK/HotSpot with full cgroup v2 support. For current maintained LTS releases, this is a mandatory check in runtime image selection.

## 18. Fallback and Detection Failures: Separate Environment Errors from JVM Errors

A JVM may:

- Fail to detect a container despite actually running inside a cgroup.
- Detect the cgroup but fail to read a specific controller or limit.
- Read the quota accurately yet have an explicit CPU count flag override it.
- Read the CPU accurately yet the application configures worker pools to a fixed number.
- Run fine yet perform differently than before due to a JDK upgrade or cgroup driver/runtime change.

**There is no single Java SE call that returns "container=true" with a contract across every JVM/platform.** `availableProcessors()` returns a CPU count, not a boolean confirming Docker/Kubernetes.

When the CPU count is read too high relative to the quota, it can lead to:

- Inappropriate GC worker/parallel worker counts being selected.
- Thread contention and CPU throttling.
- Unpredictable startup or latency under workload.

When the CPU count is read too low, it can lead to:

- The JVM selecting fewer workers than it could utilize.
- Application underutilization.
- Thread pools derived from `availableProcessors` potentially lacking parallelism.

However, **do not impose a one-size-fits-all fix**. First confirm kernel metrics, JDK version, how the system selects CPUs, and workload. `-XX:ActiveProcessorCount` is an **intentional operational override**, not a substitute for all performance measurements.

## 19. Common Errors and Misconceptions

| Misconception | Consequence | Correct approach |
| --- | --- | --- |
| "Java 10 automatically understands every container on every OS." | Overgeneralizing across platforms | HotSpot container support is **Linux-only** per launcher; check vendor/build |
| "Running Docker Desktop on Windows means Windows HotSpot uses Linux cgroups." | Confusing host and guest | Inspect the JVM **inside the Linux container/VM** |
| "`UseContainerSupport` is a Java language feature." | Choosing wrong testing tools | It is JVM/runtime ergonomics |
| "`Runtime.availableProcessors()` always equals host core count." | Easy to over-allocate threads | Observe the JVM's effective CPUs |
| "Kubernetes `requests.cpu=500m` guarantees the JVM gets 0.5 CPU." | Request is not a hard quota; CPU count is an integer | Distinguish requests from limits and quotas |
| "CPU shares must convert directly to core counts." | Does not fit modern HotSpot; underutilization | Inspect quota/cpuset and current JDK behavior |
| "`-XX:ActiveProcessorCount=2` grants 2 real CPUs." | Confusing override with kernel quota | It only affects JVM CPU heuristics |
| "Disabling `UseContainerSupport` eliminates CPU throttling." | Kernel still enforces cgroup quota | Manage limits at the orchestrator |
| "Every JVM accepts the `-XX:-UseContainerSupport` flag." | Unrecognized VM option error outside Linux/other builds | Pass flags per supported platform |
| "Seeing `Provider: cgroupv2` alone means all limits are accurate." | Some controllers/metrics may still mismatch | Cross-check quota, cpuset, memory, and logs |
| "Same YAML means identical CPU count across all JDK builds." | Differences in cgroup/JDK/affinity/rounding | Test on the real runtime image |
| "`heapMax` is the container's memory limit." | Confusing heap with total RAM/RSS | Check both JVM heap and cgroup memory |
| "A low CPU count proves the container is CPU-starved." | CPU count is a capacity hint, not utilization | Measure quota/throttling/CPU usage |
| "Seeing Docker env vars is enough to prove HotSpot is container-aware." | Env vars do not prove VM metrics | Use launcher settings and container logs |
| "You should put `ActiveProcessorCount` on every container." | Over-tuning, easily becomes stale when resource specs change | Observe defaults first, then adjust if needed |
| "If JDK feature >= 17, all updates/vendors behave identically." | Backports and implementations differ | Record vendor, build, update, and test |
| "You should use the deprecated CPU shares fallback flag to fix it." | Reverting to old behavior no longer recommended | Use clear resource policies and current flags |

## 20. Self-Check Exercises

### Exercise 1: Linux container 2 CPUs, host 32 CPUs

A Java process in a Linux container has a quota equivalent to 2 CPUs; the host has 32 logical CPUs. Would `availableProcessors() == 32` be the expected default?

**Answer:** No. Container-aware HotSpot can use quota/cpuset to compute effective CPUs. The result also depends on affinity configuration, override flags, JDK implementation, and other limits; measure inside the container.

### Exercise 2: Two flags with different effects

```bash
java -XX:-UseContainerSupport \
     -XX:ActiveProcessorCount=2 \
     -jar app.jar
```

**Question:** on Linux HotSpot, what happens to the CPU count calculation?

**Answer:** Container detection via `UseContainerSupport` is disabled, but `ActiveProcessorCount=2` **is still honored**. This does not change the container's kernel quota.

### Exercise 3: Pod with request but no CPU limit

A container declares `requests.cpu: "500m"`, sets no CPU limit, and has no special cpuset restriction. Can you conclude `Runtime.availableProcessors() == 1`?

**Answer:** No. Request relates to scheduling/CPU weight, not a hard CPU quota. Modern HotSpot does not use CPU shares as CPU count by default. You must check CPU affinity/cgroup quota and actual runtime behavior.

### Exercise 4: JVM on a Windows host

A Java application runs directly on a Windows development machine; another Linux container runs via Docker Desktop. Should you run `java -XX:-UseContainerSupport` on the Windows JVM by default to test Linux cgroups?

**Answer:** No. That flag belongs to HotSpot's Linux container support mechanism and may not be recognized by a Windows JVM. Run diagnostics **inside the Linux container** with the appropriate JDK.

### Exercise 5: Two different metrics sources

`java -XshowSettings:system -version` reports `Effective CPU Count: 4`, while `cpu.max` shows a 4-CPU quota and cpuset lists 5 processors. Is this necessarily a bug?

**Answer:** No. CPU quota can limit the CPU count down to 4 even though the cpuset allows running on 5 logical CPUs. You need to understand quota, affinity, and how HotSpot calculates effective CPUs.

### Exercise 6: cgroup v2 indicator

The machine has `/sys/fs/cgroup/cgroup.controllers`. Does that prove all limits are read accurately by HotSpot?

**Answer:** No. That is only one indicator of cgroup v2. You must confirm the JDK build supports it, files/controllers are mounted/readable properly, and cross-check logs with `-XshowSettings:system`.

### Exercise 7: Should you disable detection to optimize?

Someone suggests disabling `UseContainerSupport` because the application is slow with 2 CPUs. Will this grant additional CPU beyond the quota?

**Answer:** No. The kernel still enforces the quota. You should profile GC/thread pools and measure CPU throttling before considering adjusting resource limits or an appropriate override.

## 21. Checklist for Verifying Container Awareness on HotSpot

1. Confirm the **Java process actually runs on Linux** and the JVM is HotSpot/a supported implementation.
2. Record `java -version` along with the vendor, update, and build of the real runtime.
3. Identify the Linux cgroup v1/v2 applied to the process, including quota and cpuset.
4. Check whether `UseContainerSupport` is enabled (default on supported Linux).
5. Use `java -XshowSettings:system -version` to view effective CPU count and container metrics.
6. When deeper analysis is needed, use `-Xlog:os+container=debug` or `trace` in a diagnostic environment.
7. Do not treat `requests.cpu` or CPU weight/shares as a hard CPU count.
8. Check whether `-XX:ActiveProcessorCount` is overriding anything.
9. With fractional CPU configs, do not expect integer output to match raw millicores.
10. Measure CPU utilization and throttling using separate kernel/container metrics, not `availableProcessors()`.
11. Check whether the application/GC/executors actually use CPU count as a heuristic or have fixed settings.
12. Compare the same image and resource spec between staging/production; avoid comparing a Mac/Windows host JVM with a Linux Pod JVM.
13. If migrating nodes from cgroup v1 to v2, verify JDK build support and re-test.
14. For memory, do not equate `Runtime.maxMemory()` with the container memory limit.
15. Avoid adding container-support-disabling flags or deprecated flags from old tips; use observation and clear policies.
16. Check real readiness/latency and GC/throttling when changing the JDK or resource requests/limits.

## Conclusion

**HotSpot container awareness** enables the JVM on **supported Linux platforms** to use cgroup information (CPU quota, cpuset/affinity, memory limit...) to pick resource values better suited to the container. This improvement was introduced in **JDK 10** and **continues to operate in current JDKs**, with cgroup v2 support in sufficiently recent runtimes.

Three things to remember:

- `-XX:+UseContainerSupport` is typically **enabled by default on Linux HotSpot**; `-XX:-UseContainerSupport` disables reading container limits rather than **canceling kernel quotas**.
- `-XX:ActiveProcessorCount` is a **CPU ergonomics override**, honored even when container support is disabled; it does not grant extra physical cores.
- **Only draw conclusions on the real running platform**: use `Runtime.availableProcessors()`, `-XshowSettings:system`, and `-Xlog:os+container`, cross-referenced with cgroup CPU quota/cpuset and Pod resource configurations.

In particular, **do not interpret CPU shares/requests as a hard CPU count** on modern HotSpot and do not assume Windows/macOS host HotSpot shares the same Linux cgroups mechanism. That is the current understanding aligned with modern Java operational requirements.

## Official and Current References

- [Oracle Java SE 27 — `java` launcher: `UseContainerSupport`, `ActiveProcessorCount`, `-XshowSettings:system`, and `-Xlog:os+container`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): container support flag applies only on Linux, enabled by default, and diagnostic tools.
- [Oracle JDK 10 Release Notes — Java Improvements for Docker Containers (JDK-8146115)](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): milestone for container CPU/memory awareness starting in Java 10.
- [Oracle JDK 19 Release Notes — CPU Shares Ignored When Computing Active Processor Count (JDK-8281181)](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): current principle not treating CPU shares as CPU count by default.
- [Oracle JDK 17.0.4 Release Notes — CPU Shares Ignored](https://www.oracle.com/java/technologies/javase/17-0-4-relnotes.html): illustrates updated/backported behavior in the JDK 17 line.
- [Kubernetes — About cgroup v2](https://kubernetes.io/docs/concepts/architecture/cgroups/): cgroup v2 and supported Java runtime versions.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): differences between CPU requests and limits.
- [Java SE 27 API — `Runtime.availableProcessors()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processors available to the JVM; not CPU utilization.
