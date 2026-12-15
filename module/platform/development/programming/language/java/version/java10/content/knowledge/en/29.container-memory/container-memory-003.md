# Java 10 — Container Memory: `-XX:InitialRAMPercentage` and Initial Heap Size

## 1. Lesson Objectives

When running Java in Docker, Kubernetes, or RAM-constrained environments, **initial Java heap** and **maximum Java heap** must be understood separately. The **`-XX:InitialRAMPercentage`** flag specifies the percentage of RAM **used as an input to compute the initial heap size**, **not the percentage of RAM the JVM will use at maximum**, and **not the total memory of the process**.

Java 10 is an important milestone because Oracle/OpenJDK introduced two sets of improvements:

1. **Container awareness** on Linux, under **JDK-8146115**, helping the JVM compute resources based on container CPU/RAM limits rather than defaulting to the entire host machine.
2. The **`-XX:InitialRAMPercentage`**, **`-XX:MaxRAMPercentage`**, and **`-XX:MinRAMPercentage`** flags, under **JDK-8186248**, allowing heap sizing to be controlled as percentages of effective RAM.

These mechanisms **remain relevant in modern Java**. The exercises and examples use JDK 17+ and are verified on OpenJDK 24.0.2, avoiding the old `Fraction`-based flags that have been deprecated/removed in newer JDKs.

**After this lesson, you will be able to:**

- Explain the exact purpose of `-XX:InitialRAMPercentage`.
- Distinguish initial size `InitialHeapSize`, minimum size `MinHeapSize`, maximum size `MaxHeapSize`, and used/committed regions.
- Understand the differences among `InitialRAMPercentage`, `MaxRAMPercentage`, and `MinRAMPercentage`.
- Know how `-Xms`, `-Xmx`, and `-XX:MaxRAM` interact with the percentage flags.
- Read Linux container memory limits accurately and explain why the result can differ from host RAM.
- Understand why a heap at 60% of the container does **not** guarantee the container uses only 60% of RAM.
- Inspect the values applied by HotSpot via `-XX:+PrintFlagsFinal`, `MemoryMXBean`, `HotSpotDiagnosticMXBean`, and Linux/container tools.
- Run two complete Java programs with four verified heap configurations.
- Make informed heap initialization choices, avoiding both excessive startup GC and over-allocation.

**Rule to remember:**

> `InitialRAMPercentage` helps the JVM **choose the Java heap size at startup** based on the amount of RAM **the JVM uses as its sizing basis**. It does not add physical RAM, does not set a hard limit on total RSS, and does not determine `-Xmx`.

## 2. Java Heap in a Container: Four Different Sizes

A Java application has at least four quantities to distinguish:

| Concept | Definition | How to observe |
|---|---|---|
| **Initial heap** | Initial heap size initialized by the VM after applying ergonomics rules | `InitialHeapSize`; `MemoryUsage.getInit()` |
| **Minimum heap** | Lowest level per VM sizing policy/flags; can be smaller than initial | `MinHeapSize` |
| **Maximum heap** | Upper limit of the Java heap chosen/applied by the JVM | `MaxHeapSize`; `-Xmx`; `MemoryUsage.getMax()` |
| **Current committed/used** | Heap memory currently committed by the JVM and the portion currently holding objects | `MemoryUsage.getCommitted()` and `getUsed()` |

### 2.1. "Initial" Is Not "Maximum"

Suppose a container has a **1 GiB** RAM limit. Without other explicit sizing flags:

- `-XX:InitialRAMPercentage=10`: suggests an **initial heap of around 10%** of the RAM basis;
- `-XX:MaxRAMPercentage=60`: suggests a **maximum heap of around 60%** of the RAM basis.

These are **two different parameters**. At startup, the heap may be around 100 MiB yet **can grow** to over 600 MiB, depending on the GC and chosen limits.

When the heap grows from initial to maximum, the JVM needs to commit additional memory and adjust heap regions, which can affect performance. When initial is too large, startup work and initial footprint can also increase.

### 2.2. "Committed" Is Not "Used"

**Used** reflects memory actually marked as in use within the heap. **Committed** reflects the heap region for which the JVM has secured backing from the system, though not all of it holds live objects.

Illustrative example:

```text
Maximum heap  = 616 MiB
    |
    +-- Reserved address space for heap expansion
    |
Committed now = 106 MiB
    |
Used now      =   2 MiB
```

This is **one observed case** on OpenJDK 24.0.2 with G1, not a result guaranteed to be identical on every machine. In particular, **initial heap size** and **committed heap at the moment `MXBean` is read** may differ due to VM/GC ergonomics.

### 2.3. "Heap Maximum" Is Not "Process Memory Limit"

A Java process also has:
- Metaspace for class metadata;
- Code cache for JIT-compiled code;
- Thread stacks and certain native thread structures;
- Direct byte buffers/NIO and native allocations;
- JNI/native libraries, GC bookkeeping;
- JVM runtime structures and `mmap` regions;
- Memory charged in the cgroup according to OS rules, which can include applicable cache pages.

**The container memory limit covers more consumption sources than just the Java heap.** Therefore, setting `-Xmx` equal to the entire limit can get the container OOM-killed even when the Java heap has not reached maximum.

## 3. How Does `-XX:InitialRAMPercentage` Work?

Syntax:

```bash
java -XX:InitialRAMPercentage=10 -jar app.jar
```

**`10` means 10%**, not 10 MiB, not 0.10%, and no `%` sign is needed in the argument.

According to Oracle's `java` command documentation, the parameter sets the **initial amount of memory used for Java heap before applying ergonomics heuristics**, as a percentage of the RAM sizing basis described under `-XX:MaxRAM`.

An intuitive expression:

```text
rawInitialHeap ≈ effectiveSizingRAM × InitialRAMPercentage / 100

actualInitialHeap = HotSpot ergonomics + alignment + heap policy
                   applied to rawInitialHeap
```

This is an **explanatory model**, not a byte-perfect algorithm guaranteed across all JDKs/GCs.

### 3.1. Default on Documented JDK Releases

In Oracle JDK 17, 21, and 25 docs, the **default `InitialRAMPercentage` is 1.5625%**.

Example without specifying it:
 
```bash
java -XX:MaxRAM=1g -XX:MaxRAMPercentage=60 -jar app.jar
```

When `-Xms` or `InitialHeapSize` is omitted and there are no other customizing factors, HotSpot uses the default percentage along with ergonomics to pick the initial heap.

**Do not assume the value will remain true forever** across all newer runtimes/vendors/JDKs: check `-XX:+PrintFlagsFinal` on the exact JVM you plan to deploy.

### 3.2. Does Not Automatically Pin Minimum Heap

An often-overlooked point: `InitialRAMPercentage` picks the **initial heap**, but does not necessarily raise **`MinHeapSize`** to the same level.

In a G1 test on OpenJDK 24.0.2 with `MaxRAM=1g` and `InitialRAMPercentage=10`:
- `InitialHeapSize = 104 MiB`;
- `MinHeapSize = 8 MiB`.

So do not write "`InitialRAMPercentage=10` forces the JVM to keep **at least** 10% of RAM as heap throughout its lifetime". That is **not the flag's contract**.

When you want to set an explicit **initial and floor level**, consider `-Xms` according to current GC/JDK documentation. However, a high floor carries a memory footprint cost and affects heap shrinking behavior.

## 4. Which RAM Is Used as the Percentage Basis?

A JVM can see:
- Physical RAM of the host;
- RAM constrained by container/cgroups;
- RAM overridden by a sizing flag such as `-XX:MaxRAM`.

On modern Linux HotSpot with container awareness enabled by default, the available RAM value used for sizing considers **environment constraints**, including the container memory limit when supported.

According to Oracle JDK 25 docs, `-XX:MaxRAM` describes the calculation basis as the smaller of **physical memory** and **environment constraints** (such as a container), subject to accompanying ergonomic limits. When you actively pass `-XX:MaxRAM=...`, you are **setting an assumed basis for heap calculation**, not creating a new OS hard memory limit.

### 4.1. Example: 1 GiB Container on a 64 GiB Host

```text
Host physical RAM:         64 GiB
Linux container hard limit: 1 GiB
JVM with container support:  effectiveSizingRAM ≈ 1 GiB

InitialRAMPercentage:      10
MaxRAMPercentage:          60

Raw initial sizing:       102.4 MiB
Raw max sizing:           614.4 MiB

Actual heap after ergonomics: depends on HotSpot, GC, alignment
```

It does not take 10% of **64 GiB** if the JVM is genuinely detecting the container's 1 GiB memory limit. Conversely, if the JDK version is too old or container/cgroups are not detected, the JVM may use host memory and size the heap too large.

### 4.2. From Java 10 to cgroups v2

Java 10 had container awareness improvements for Linux, but early builds primarily targeted Docker/cgroups environments of that era. **cgroups v2** is supported in modern OpenJDK lines (in newer JDKs and some backports).

For this reason, deploying original Java 10 as a production container runtime today is not recommended. For systems using cgroups v2, choose a maintained JDK and **verify the actual container limit**.

One way to check inside a Linux container:

```bash
java -XshowSettings:system -version
```

`-XshowSettings:system` is documented by Oracle for Linux, showing the container/host configuration perceived by the JVM.

To view cgroups detection details in HotSpot:

```bash
java -Xlog:os+container=trace -version
```

The log can be verbose; only enable `trace` when diagnosing. This syntax is **HotSpot Unified Logging**, not a portable Java API across all VMs.

### 4.3. Windows and Non-Linux Environments

`-XX:InitialRAMPercentage` can be used to test heap ergonomics on Windows HotSpot, but Linux cgroups auto-detection **does not apply identically**.

**The runnable Java results in this lesson were verified on Windows/OpenJDK 24.0.2** using `-XX:MaxRAM=1g` to create **a fixed sizing basis**. That is **not** evidence that a Linux Docker container was detected.

## 5. Distinguishing Flags Commonly Used Together

| JVM flag | Mechanism | When to use |
|---|---|---|
| `-XX:InitialRAMPercentage=N` | Input percentage to compute **initial heap** | Want to initialize heap proportional to effective RAM |
| `-XX:MaxRAMPercentage=N` | Input percentage to compute **max heap** | Want to cap heap proportional to effective RAM |
| `-XX:MinRAMPercentage=N` | Percentage to compute **max heap in low-RAM cases** | Analyzing small-memory ergonomics |
| `-XX:MaxRAM=SIZE` | Sets the **RAM basis for sizing calculations** | Sizing experiments or intentional configuration |
| `-XmsSIZE` | Explicitly sets **initial heap and minimum heap** | Want absolute initial/minimum, not percentage-based |
| `-XmxSIZE` | Explicitly sets **maximum heap** | Want an absolute heap cap |
| `-XX:InitialHeapSize=SIZE` | Explicitly sets initial heap | Specific tuning; must understand precedence |
| `-XX:MinHeapSize=SIZE` | Explicitly sets minimum heap | Specialized tuning |
| `-XX:+UseContainerSupport` | On supported Linux HotSpot: detects container limits, enabled by default | Usually keep default; use logs to verify |
| `-XX:+AlwaysPreTouch` | Instructs JVM to touch heap pages at startup | Can change footprint/startup latency |

### 5.1. The Name `MinRAMPercentage` Is Very Misleading

**`-XX:MinRAMPercentage` does not set "minimum heap equal to N% of RAM".**

According to Oracle docs, it affects calculating **maximum heap on machines with small RAM** (e.g. under roughly 125 MB per the documentation). It is not a synonym for `-Xms` or `-XX:MinHeapSize`.

Do not write:

```bash
# WRONG if the intent is to set initial/minimum heap to 50%:
java -XX:MinRAMPercentage=50 -jar app.jar
```

If the goal is 10% initial heap, you must use **`-XX:InitialRAMPercentage=10`**. If the goal is a fixed minimum heap, `-Xms` can be used per actual requirements.

### 5.2. `MaxRAMPercentage` Is Not `InitialRAMPercentage`

`-XX:MaxRAMPercentage=60` limits the **maximum** per ergonomics formulas. It does not require the JVM to allocate/commit 60% of RAM immediately at startup.

`-XX:InitialRAMPercentage=10` is **initial**, not a max limit. When one of the two is omitted, the JVM may use the default of the other or other constraints.

### 5.3. `MaxRAM` Is Not a Cgroup Cap

`-XX:MaxRAM=1g` is not equivalent to Docker `--memory=1g`.

- `-XX:MaxRAM` is a HotSpot **heap ergonomics input**;
- `docker run --memory=1g` creates an **environment/container-enforced limit**;
- Both can be used, but they are **not** synonymous;
- The Java process still has native memory and can exceed the overall budget if configured improperly.

## 6. Illustrative Calculation Formula and Alignment Issues

Suppose we use `MaxRAM = 1 GiB = 1,073,741,824 bytes`.

**Setting initial to 10%:**

```text
1,073,741,824 bytes × 0.10 = 107,374,182.4 bytes
≈ 102.4 MiB
```

**Setting maximum to 60%:**

```text
1,073,741,824 bytes × 0.60 = 644,245,094.4 bytes
≈ 614.4 MiB
```

However, HotSpot applies **ergonomics**, **heap alignment**, and **GC region/page sizing**. Thus, the final number may differ from the pure arithmetic calculation.

On **OpenJDK 24.0.2, G1, Windows x64**, running:

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 HeapSizingDemo
```

observed:

```text
InitialHeapSize = 109051904 bytes = 104 MiB
MaxHeapSize     = 645922816 bytes = 616 MiB
```

**This is not a calculation error.** The JVM applied sizing rules per collector/runtime. Do not treat `102.4` or `614.4` as golden outputs for an unspecified JVM.

### 6.1. MiB and MB

In calculations:
- `1 KiB = 1024 bytes`;
- `1 MiB = 1024 KiB = 1,048,576 bytes`;
- `1 GiB = 1024 MiB`.

The flag `-XX:MaxRAM=1g` uses the Java launcher's byte-size suffix; in the measured result it is **1 GiB**. Container/Kubernetes docs may use `Mi`/`Gi` notation, which differs from `MB`/`GB`. Be consistent with units when calculating budgets.

## 7. When Does `-Xms` Override Initial Percentage?

When you set an explicit initial heap:

```bash
java -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -Xms256m ...
```

HotSpot uses `-Xms256m` to establish **InitialHeapSize=256 MiB** and **MinHeapSize=256 MiB** in the verified configuration, even though the `InitialRAMPercentage` flag value may still display as `10.0` in diagnostic flags.

**Conclusion:** the presence of a flag value is **not enough** to conclude that flag actually determined the final size. You must check the **actual `InitialHeapSize`**.

### 7.1. Example Where a Value Remains Visible but No Longer Decides

```text
InitialRAMPercentage = 10.0
InitialHeapSize      = 268435456 bytes = 256 MiB
MinHeapSize          = 268435456 bytes = 256 MiB
```

When `-Xms` is present, the initial percentage is not enforced at all costs. This is one reason not to set both `-Xms` and `InitialRAMPercentage` without intention: it makes configurations harder to understand during review.

### 7.2. `-XX:InitialHeapSize` and Flag Order

Oracle Java launcher docs also describe an **appearance-order** relationship between `-Xms` and `-XX:InitialHeapSize`: when both are supplied, which value takes precedence can depend on command-line position.

Do not mix multiple flags **controlling the same target** in production. Choose one clear configuration source, avoiding `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Docker `ENTRYPOINT`, and startup scripts stacking conflicting flags.

## 8. `-Xmx` Overrides Maximum Percentage

Example:

```bash
java -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -Xmx320m HeapSizingDemo
```

The tested configuration produced:

```text
InitialHeapSize      = 104 MiB
MaxHeapSize          = 320 MiB
MaxRAMPercentage     = 60.0
```

`MaxRAMPercentage` still shows `60.0` in diagnostics, but `-Xmx320m` sets max heap to 320 MiB.

**Do not** interpret "MaxRAMPercentage 60" as "the JVM cannot have a max heap lower than 60% of RAM". Like `-Xms`, the **explicit** flag is decisive in this case.

### 8.1. Interaction When Initial Exceeds Maximum

A configuration with initial larger than maximum does not produce a valid heap. The JVM may report a startup error or adjust according to specific VM/flag rules.

Example to avoid:

```bash
java -Xms800m -Xmx640m -jar app.jar
```

This is an example of an **invalid sizing configuration**, not a recommendation to run. Ensure initial/minimum does not exceed max after the JVM applies other constraints.

## 9. Complete Program 1 — Inspecting Chosen Heap Sizes

Save file **`HeapSizingDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import com.sun.management.HotSpotDiagnosticMXBean;

public class HeapSizingDemo {
    private static final long MIB = 1024L * 1024L;

    private static long flagMiB(
            HotSpotDiagnosticMXBean bean,
            String name) {
        return Long.parseLong(
                bean.getVMOption(name).getValue()) / MIB;
    }

    public static void main(String[] args) {
        HotSpotDiagnosticMXBean bean =
                ManagementFactory.getPlatformMXBean(
                    HotSpotDiagnosticMXBean.class);

        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean()
                    .getHeapMemoryUsage();

        System.out.println("initialPct=" +
                bean.getVMOption(
                    "InitialRAMPercentage").getValue());

        System.out.println("maxPct=" +
                bean.getVMOption(
                    "MaxRAMPercentage").getValue());

        System.out.println("initialHeapMiB=" +
                flagMiB(bean, "InitialHeapSize"));

        System.out.println("minHeapMiB=" +
                flagMiB(bean, "MinHeapSize"));

        System.out.println("maxHeapMiB=" +
                flagMiB(bean, "MaxHeapSize"));

        System.out.println("jmxInitMiB=" +
                usage.getInit() / MIB);

        System.out.println("jmxMaxMiB=" +
                usage.getMax() / MIB);

        System.out.println("committedLeMax=" +
                (usage.getCommitted() <= usage.getMax()));

        System.out.println("usedLeCommitted=" +
                (usage.getUsed() <= usage.getCommitted()));
    }
}
```

Compile on JDK 17+:

```bash
javac --release 17 -encoding UTF-8 HeapSizingDemo.java
```

Uses `com.sun.management.HotSpotDiagnosticMXBean` to read internal **HotSpot** flags. This is a documented Java API, but the VM flag names and their presence are **VM-specific**; this program is for OpenJDK/HotSpot and compatible JDK builds, without claiming every JVM vendor exposes the same set of flags.

### 9.1. Experiment A: Initial 10%, Max 60%

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 HeapSizingDemo
```

**Exact stdout verified on OpenJDK 24.0.2, Windows x64:**

```text
initialPct=10.0
maxPct=60.0
initialHeapMiB=104
minHeapMiB=8
maxHeapMiB=616
jmxInitMiB=104
jmxMaxMiB=616
committedLeMax=true
usedLeCommitted=true
```

Points to observe:
- `InitialHeapSize` was chosen as 104 MiB by HotSpot;
- `MinHeapSize` is only 8 MiB, **not** equal to initial;
- `MaxHeapSize` was chosen as 616 MiB;
- `MemoryMXBean` confirmed initial and max in the run;
- Invariants `committed ≤ max` and `used ≤ committed` held at the time of reading.

### 9.2. Experiment B: Adding `-Xms256m`

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -Xms256m HeapSizingDemo
```

**Verified stdout:**

```text
initialPct=10.0
maxPct=60.0
initialHeapMiB=256
minHeapMiB=256
maxHeapMiB=616
jmxInitMiB=256
jmxMaxMiB=616
committedLeMax=true
usedLeCommitted=true
```

Even though `initialPct=10.0`, **`initialHeapMiB=256`** due to `-Xms256m`. This directly shows that **a declared percentage flag does not mean the percentage is controlling the effective initial heap**.

### 9.3. Experiment C: Adding `-Xmx320m`

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -Xmx320m HeapSizingDemo
```

**Verified stdout:**

```text
initialPct=10.0
maxPct=60.0
initialHeapMiB=104
minHeapMiB=8
maxHeapMiB=320
jmxInitMiB=104
jmxMaxMiB=320
committedLeMax=true
usedLeCommitted=true
```

Although `maxPct=60.0`, **`maxHeapMiB=320`** because `-Xmx` takes effect. Initial still follows the `InitialRAMPercentage` rule.

### 9.4. Experiment D: Default Initial Percentage Value

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:MaxRAMPercentage=60 HeapSizingDemo
```

**Verified stdout:**

```text
initialPct=1.5625
maxPct=60.0
initialHeapMiB=16
minHeapMiB=8
maxHeapMiB=616
jmxInitMiB=16
jmxMaxMiB=616
committedLeMax=true
usedLeCommitted=true
```

Key point: **default `InitialRAMPercentage=1.5625`** on the verified JDK yields an initial heap of **16 MiB** with a 1 GiB basis. Do not confuse it with the maximum heap, which is 616 MiB.

### 9.5. Why Are the Exact Numbers Not Portable?

Exact results depend on JDK build, garbage collector, heap alignment, platform/architecture, JVM options, and possibly workload/startup conditions.

The examples **use `-XX:MaxRAM=1g` to fix the sizing input**, without actually enforcing a cgroup memory limit. If running in Linux Docker or with another GC, **do not write tests asserting exact 104/616 MiB values**; use relational assertions and check effective flags on the real runtime.

## 10. Viewing Percentages, Flag Origins, and Effective Values

### 10.1. `-XX:+PrintFlagsFinal`

Without writing a Java program, HotSpot can print final VM options:

```bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -XX:+PrintFlagsFinal -version
```

The output is very long. You can filter on Linux/macOS:

```bash
java -XX:MaxRAM=1g -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'InitialRAMPercentage|MaxRAMPercentage|InitialHeapSize|MinHeapSize|MaxHeapSize'
```

In Windows PowerShell, `Select-String` can be used instead of `grep`.

Read the **`InitialHeapSize`** and **`MaxHeapSize`** lines, not just the lines containing the word percentage. `PrintFlagsFinal` usually prints value origins such as `{default}`, `{ergonomic}`, `{command line}`; exact formatting/names may vary by JDK.

### 10.2. `VMOption.Origin` from HotSpot MXBean

With `HotSpotDiagnosticMXBean`:

```java
var mx = ManagementFactory.getPlatformMXBean(
        HotSpotDiagnosticMXBean.class);

var option = mx.getVMOption("InitialHeapSize");
System.out.println(option.getValue());
System.out.println(option.getOrigin());
```

**Code snippet** — requires `ManagementFactory` and `HotSpotDiagnosticMXBean` imports as in the complete program above.

`getValue()` returns the effective flag value; `getOrigin()` indicates whether it came from default, ergonomics, VM creation, etc. per HotSpot. This is a useful way to see the **chosen size** and its decision source.

Do not write code depending on the **display order** of flags or unspecified **error message strings**.

### 10.3. `-XshowSettings:vm`

```bash
java -XX:InitialRAMPercentage=10 -XX:MaxRAMPercentage=60 -XshowSettings:vm -version
```

This tool gives an overview of VM settings, especially the estimated maximum heap. However, **not all initial/minimum numbers** are printed in the same structure. Use `-XX:+PrintFlagsFinal` or MXBean if specific comparisons are needed.

### 10.4. In a Linux Container: `-XshowSettings:system`

```bash
java -XshowSettings:system -version
```

The goal is to verify **what cgroups limits the JVM sees**, rather than blindly trusting a Kubernetes manifest or Docker CLI.

If the memory limit looks wrong, do not immediately change `InitialRAMPercentage` to "work around" the JVM not seeing the container. First check JDK container support/cgroups version and the real runtime configuration.

## 11. Linux Docker — Intentional RAM Limit Example

With Docker running on a Linux machine and an **Eclipse Temurin JDK 21** image, you can try:

```bash
docker run --rm --memory=1g eclipse-temurin:21-jdk \
  java -XshowSettings:system -version
```

Observe the **Provider / Memory Limit / cgroup** entries depending on Docker and the JDK. Then:

```bash
docker run --rm --memory=1g eclipse-temurin:21-jdk \
  java -XX:+UseG1GC \
  -XX:InitialRAMPercentage=10 \
  -XX:MaxRAMPercentage=60 \
  -XX:+PrintFlagsFinal -version
```

These two commands **are templates for practicing on Linux Docker**, **not commands executed during the Windows test in section 9**. Sizes, logs, and field names may vary on your runtime.

### 11.1. What Should Happen?

When Linux HotSpot detects a 1 GiB hard memory limit and no other sizing flags override it:
- Effective sizing RAM should reflect the container limit per VM policy;
- Initial and max heap are calculated from 10% and 60% **before ergonomics**;
- You must inspect the **final `InitialHeapSize`/`MaxHeapSize`**, rather than guessing exact byte values;
- The Java process still uses native memory outside the heap.

**If the container has no memory limit**, the JVM may size based on host/other limits. Docker CPU quota does not automatically create a RAM limit; `--cpus` and `--memory` are different kinds of limits.

### 11.2. Do Not Use `-XX:-UseContainerSupport` as a Default Solution

The flag disabling container detection can help diagnose differences between host-based and container-based views, but in deployments with small memory limits it can make the JVM size itself too large for available capacity.

Keep the default support on modern Linux HotSpot unless there is a documented, measured reason. When in doubt, use `-Xlog:os+container=trace` to inspect.

### 11.3. Cgroups v1/v2 and JDK Version

Modern Kubernetes environments typically use **cgroups v2**. Running overly old JDKs/container runtimes that do not accurately detect v2 memory limits is not recommended.

Since **OpenJDK 15**, cgroups v2 support is in mainline, with backports in some LTS branches. Choosing an updated JDK 17/21/25+ is generally safer for container detection. **Do not equate "Java 10 supports Docker" with "every current cgroups v2 environment works properly on original Java 10".**

## 12. Kubernetes — Request and Limit Are Not the Same

Example container configuration snippet:

```yaml
resources:
  requests:
    memory: "384Mi"
  limits:
    memory: "1Gi"
```

This is only a **YAML snippet**, not a complete Pod manifest.

- `requests.memory` is typically used for scheduling/resource accounting per Kubernetes policy;
- `limits.memory` is the hard limit enforced by the OS/container runtime;
- JVM container awareness generally looks at the **effective memory limit** for sizing, and must not be assumed to treat `requests.memory` as the heap limit;
- Advanced resource controls can affect specific behavior; check the actual cgroup when in doubt.

In the 1 GiB limit example, `InitialRAMPercentage=10` only refers to an **initial Java heap near 10% of the sizing basis**, **not** that the Pod consumes only 102.4 MiB right when it becomes ready.

### 12.1. Sample Configuration

An environment might set startup flags:

```bash
java -XX:+UseG1GC \
  -XX:InitialRAMPercentage=10 \
  -XX:MaxRAMPercentage=60 \
  -jar app.jar
```

This is an **illustrative configuration**, not the "best standard" for every microservice. The remaining 40% not given to the heap is **not a native memory reserve guaranteed by the JVM**; you must measure actual native allocations, page cache, and memory pressure.

### 12.2. OOMKilled Differs from `OutOfMemoryError`

**Java `OutOfMemoryError: Java heap space`:**
- Can occur because the Java heap lacks room for objects;
- The JVM typically logs the exception or crashes depending on handling;
- Can occur **before** the container hits its memory limit.

**Container OOMKilled:**
- Memory usage per cgroup/host exceeds kernel policy;
- The process may receive `SIGKILL` (commonly exit status 137, depending on the system);
- There is no guarantee Java has a chance to print `OutOfMemoryError` or a thread dump;
- Can occur even when heap used is smaller than `-Xmx` due to native memory and other sources.

Do not try to solve container OOMKilled by **increasing `InitialRAMPercentage`**. Doing so can make the startup footprint larger and **make things worse**.

## 13. Initial Heap and Startup Footprint

### 13.1. When Is a Large Initial Helpful?

A JVM with an overly small initial heap may have to:
- Expand the heap rapidly while the application starts up;
- Run frequent GCs due to framework allocations;
- Suffer latency while heap/GC heuristics resize space.

Increasing `InitialRAMPercentage` can help **reduce heap expansion and GC during warm-up**, especially when the post-startup live set is fairly large.

However, **do not automatically conclude startup will be faster**. Inspect GC logs and application time-to-ready.

### 13.2. When Is a Large Initial Harmful?

- The JVM may commit/touch more memory pages during startup;
- With `-XX:+AlwaysPreTouch`, startup cost and resident memory pressure can rise sharply;
- A small Pod/container can OOM early if the JVM lacks headroom for native memory;
- Multiple JVMs on the same node maintain higher memory footprints;
- Configuration becomes unsuitable if the container limit is lowered;
- Memory committed to the heap can starve the application of space for JNI/direct buffers.

**Proper practice:** choose initial heap based on **allocation profile + startup/warmup benchmark**, not just "the container has 1 GiB so set 50%".

### 13.3. Fixed `-Xms` vs. Percentage Scaling

When using:
- `-Xms256m`: initial/minimum heap is **256 MiB** whether the container has 1 GiB or 2 GiB (assuming the JVM can start);
- `-XX:InitialRAMPercentage=10`: initial sizing **scales** with the effective RAM perceived by the VM.

Percentages fit when the same application image runs across different memory tiers. `-Xms` fits when you want a predictable fixed floor. No single choice fits every workload.

## 14. Does `-XX:+AlwaysPreTouch` Change the Meaning of Initial Flags?

`-XX:+AlwaysPreTouch` instructs the JVM to **touch** committed heap pages at startup, rather than waiting for the application to touch them gradually via OS page faults.

Effects can include:
- Longer startup time;
- Memory becoming resident earlier;
- Fewer page-fault overheads after startup;
- More visible memory pressure right when the container starts.

It **does not change the definition** of `InitialRAMPercentage` into a "hard process memory cap". It is a flag about **page touching/initialization strategy**, not a replacement for `MaxRAMPercentage`.

If you have tight memory limits and startup bursts:
- Measure **startup RSS**, **time-to-ready**, and **GC**;
- Check whether `AlwaysPreTouch` is truly needed;
- Do not blindly copy configs from high-RAM on-prem servers.

## 15. Java Heap and Direct/Native Memory — Complete Program 2

Create **`HeapAndDirectDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;

public class HeapAndDirectDemo {
    public static void main(String[] args) {
        long maxBefore =
                ManagementFactory.getMemoryMXBean()
                    .getHeapMemoryUsage().getMax();

        byte[][] arrays = new byte[4][];
        for (int i = 0; i < arrays.length; i++) {
            arrays[i] = new byte[1024 * 1024];
            arrays[i][0] = (byte) i;
        }

        ByteBuffer direct =
                ByteBuffer.allocateDirect(4 * 1024 * 1024);
        direct.put(0, (byte) 77);

        System.out.println(
                "heapArraysMiB=" + arrays.length);
        System.out.println(
                "directBufferMiB=" +
                    direct.capacity() / (1024 * 1024));
        System.out.println(
                "isDirect=" + direct.isDirect());
        System.out.println(
                "firstHeapByte=" + arrays[0][0]);
        System.out.println(
                "firstDirectByte=" + direct.get(0));

        System.out.println(
                "heapMaximumSame=" +
                    (maxBefore ==
                     ManagementFactory.getMemoryMXBean()
                         .getHeapMemoryUsage().getMax()));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 HeapAndDirectDemo.java
java -Xms64m -Xmx128m HeapAndDirectDemo
```

**Exact stdout verified on OpenJDK 24.0.2:**

```text
heapArraysMiB=4
directBufferMiB=4
isDirect=true
firstHeapByte=0
firstDirectByte=77
heapMaximumSame=true
```

### 15.1. Reading the Result

- `byte[][] arrays` and the four `byte[]` arrays are **Java heap objects**;
- `ByteBuffer.allocateDirect(...)` allocates the direct buffer's data storage **outside the Java heap** (the Java wrapper/metadata object itself is still a Java object);
- Both consume resources of the same process;
- Max heap `-Xmx128m` is not altered merely by having a direct buffer;
- The output does not mean total RSS is only 8 MiB: the JVM has many other memory components.

### 15.2. Why You Cannot Use `MaxRAMPercentage=100` for a Container

If max heap is allowed near the entire container limit, off-heap regions can push the process past the limit. The situation can worsen in applications with:
- Many threads and thread stacks;
- Many classes/metaspace;
- NIO/direct buffers;
- Native libraries/JNI;
- JIT code cache;
- Mmap/cache/network frameworks.

Therefore, leave reasonable **headroom** based on measurements, not just heap arithmetic.

## 16. Observing Total Memory with NMT and Container Tools

### 16.1. Native Memory Tracking

HotSpot has **Native Memory Tracking (NMT)** for many native memory categories. Enable at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

In another JVM process or corresponding diagnostic shell, run:

```bash
jcmd PID VM.native_memory summary
```

Here `PID` is the **JVM process ID to inspect**, not a literal command that will succeed without substituting the PID number.

NMT reports categories such as Java Heap, Class/Metaspace, Thread, Code, GC, and Internal according to HotSpot. It **is not a perfect tracker for every `malloc` of every native library**; combine it with OS/cgroup metrics to assess RSS/memory pressure.

### 16.2. Container Metrics

In Linux containers/Kubernetes, inspect:
- Cgroup memory current/usage;
- Container working set/RSS per runtime and monitoring stack;
- Memory limit;
- OOM events;
- Java heap used/committed/max;
- NMT if needed;
- Thread count and direct-buffer usage where applicable.

**Do not simply compare "JVM heap used < container limit" and conclude there is enough RAM**. Account for committed/native/page-cache accounting appropriately and peak memory.

### 16.3. Heap Can Shrink After GC

With GCs/runtimes that allow heap shrinking, initial does not mean "this memory is pinned for the entire process lifetime". Conversely, certain flags/minimum constraints can make it difficult for the heap to shrink down.

When using `-Xms`, HotSpot usually sets the corresponding minimum heap, preventing the heap from shrinking below that level per policy. When using only `InitialRAMPercentage`, the minimum can be much lower, as seen in the experiments.

## 17. Optimizing Startup Properly: Change One Variable at a Time

A safe procedure:

1. Keep the application image, JDK image, and resource limits constant;
2. Measure **process start → readiness** time and GC count during startup;
3. Record actual `InitialHeapSize`, `MinHeapSize`, and `MaxHeapSize` values;
4. Check container memory current/peak and CPU quota;
5. Pick a few initial percentage levels to test (e.g. **5%**, **10%**, **20%** in a test environment);
6. Hold `MaxRAMPercentage` constant when isolating the impact of initial heap;
7. Measure across multiple runs and examine p50/p95 startup, GC counts, RSS, and OOM;
8. Only promote a configuration to production if it yields consistent gains while retaining sufficient native-memory headroom.

**No specific 5/10/20% is recommended for all products.** They are only **experimental levels**; the final decision must follow profiling of your application.

### 17.1. Why Not Change Too Many Flags at Once?

If you simultaneously change `InitialRAMPercentage`, `MaxRAMPercentage`, `MaxGCPauseMillis`, GC, CPU quota, thread count, and container memory limit, it becomes very hard to tell which change affected startup.

Isolate variables and log the exact configuration of each run.

### 17.2. The Goal Is Production Behavior, Not Just a Heap Number

A larger initial heap has no value if:
- Time-to-ready does not improve;
- OOMKilled increases;
- RSS peak exceeds budget;
- Steady-state GC worsens;
- Multiple Pod replicas on one node raise total memory overhead.

A tiny initial heap is also bad if startup suffers heavy GCs and heap expansions, slowing rollouts. Balance according to workload.

## 18. Common Configuration Mistakes

| Misconception | Correct understanding |
|---|---|
| "`InitialRAMPercentage=10` sets max heap to 10% of RAM." | **No**. It sets the percentage for calculating **initial heap**. |
| "`MaxRAMPercentage=60` means the JVM uses 60% of RAM right at start." | **No**. It relates to **maximum heap**. |
| "`MinRAMPercentage=50` sets minimum heap to 50% of RAM." | **No**. It relates to **maximum heap with small RAM**. |
| "10% of a 1 GiB container is guaranteed to be exactly 102.4 MiB initial." | Not guaranteed. HotSpot ergonomics/alignment can yield 104 MiB. |
| "Seeing `InitialRAMPercentage=10` means initial heap must be 10%." | `-Xms` can override the initial size; check `InitialHeapSize`. |
| "`-XX:MaxRAM=1g` creates a 1 GiB container limit." | No. It is a **sizing input** for the JVM. |
| "`-Xmx` is total process memory." | No. It is the cap for the Java heap. |
| "Low heap used means the container cannot OOM." | False. Native/direct/metaspace/stacks also consume RAM. |
| "`-Xms` only sets initial, unrelated to minimum." | On HotSpot, it sets both initial and minimum per documentation. |
| "Initial heap must equal committed heap at every millisecond." | No. GC ergonomics and measurement timing can make committed differ. |
| "If the Docker host has 64 GiB, a 1 GiB container still sizes off 64 GiB." | Modern JDKs with container support consider the container limit. |
| "Java 10 container support guarantees all modern cgroups v2." | No. Requires an updated JDK supporting cgroups v2. |
| "`-XshowSettings:vm` always shows all initial/min/max flags." | No. Use `PrintFlagsFinal` or MXBean. |
| "Setting a large initial guarantees faster startup." | No. Must benchmark; can cost RSS/pre-touch. |
| "`AlwaysPreTouch` increases maximum heap." | No. It changes how memory pages are touched. |
| "OOMKilled is the same as Java `OutOfMemoryError`." | Different mechanisms; cgroup `SIGKILL` can happen without a Java stack trace. |
| "Raising initial heap will fix OOMKilled." | Unfounded; can make things worse. |
| "Container memory request is the JVM memory limit." | Usually the JVM sizes by the cgroup-enforced **limit**, not the scheduling request. |
| "Using `InitialRAMFraction` flags on newer JDKs is better." | No. Legacy Fraction forms are deprecated/removed; use Percentage. |

## 19. Code Review and Deployment Checklist

- [ ] Confirmed the target is **initial heap**, not maximum?
- [ ] Is `InitialRAMPercentage` written properly as a percentage number without a `%` sign?
- [ ] Understood that the 1.5625% default is a documented JDK default, not a fixed value across all VMs?
- [ ] Read the actual `InitialHeapSize` value after ergonomics/alignment?
- [ ] Checked `MinHeapSize` to avoid confusing initial with minimum?
- [ ] Did `-Xms` or `InitialHeapSize` accidentally override the percentage?
- [ ] Did `-Xmx` override the max percentage policy?
- [ ] Distinguished `MinRAMPercentage` from minimum heap?
- [ ] If testing with `MaxRAM=1g`, clearly noted that it **is not a Docker limit**?
- [ ] Does the JDK on Linux detect the cgroup memory limit properly?
- [ ] Checked cgroups v1/v2 compatibility with the JDK version?
- [ ] Used the container memory **limit** rather than assuming from **request**?
- [ ] Left headroom for metaspace/direct buffers/thread stacks/JIT/GC/native?
- [ ] Distinguished `OutOfMemoryError` from cgroup OOMKilled?
- [ ] Logged startup GC, heap committed, heap max, and RSS peak?
- [ ] If using `AlwaysPreTouch`, measured time-to-ready and memory peak?
- [ ] Avoided forcing a single `InitialRAMPercentage` across all workloads?
- [ ] Benchmarked multiple runs and compared under the same JDK/CPU/memory limit?
- [ ] Verified production is not affected by multiple injected flags from different sources?
- [ ] Updated the JDK instead of keeping an old runtime just for legacy Fraction flags?

### 19.1. Example Review Comments

> "This configuration sets `InitialRAMPercentage=50` intending to cap the heap at 50% of RAM. That is a mistake: it only affects the **initial heap**. If you want to cap max heap relative to the container limit, look at `MaxRAMPercentage` or `-Xmx`, and still leave native-memory headroom."

Another comment:

> "The Pod already has `-Xms256m`, so `InitialRAMPercentage=10` does not determine the actual initial heap. Choose one clear mechanism and verify `InitialHeapSize` via HotSpot flags."

## 20. Self-Check Knowledge

**1.** What does `-XX:InitialRAMPercentage=10` mean?

**Answer:** Initial Java heap is chosen from **10% of effective sizing RAM before ergonomics**, not a hard limit on total process memory.

**2.** A container has a 1 GiB limit; what is the raw 10% initial?

**Answer:** **102.4 MiB** before alignment/ergonomics.

**3.** Why did the OpenJDK 24.0.2 demo produce 104 MiB?

**Answer:** Because HotSpot/G1 applies heap alignment and ergonomics; raw calculation is not final bytes.

**4.** Does `InitialRAMPercentage` set the minimum heap?

**Answer:** Not necessarily. In the demo, `InitialHeapSize=104MiB` while `MinHeapSize=8MiB`.

**5.** What does `MaxRAMPercentage` control?

**Answer:** Maximum heap sizing before ergonomics, not initial heap.

**6.** Does `MinRAMPercentage` set minimum heap?

**Answer:** No. It relates to maximum heap sizing in low-RAM environments.

**7.** With `-Xms256m` and `InitialRAMPercentage=10`, what is the actual initial heap in the demo?

**Answer:** **256 MiB**, due to `-Xms`.

**8.** With `-Xmx320m` and `MaxRAMPercentage=60`, what is the max heap in the demo?

**Answer:** **320 MiB**, due to `-Xmx`.

**9.** Does `MaxRAM=1g` limit container RAM?

**Answer:** No. It only sets the RAM basis used in JVM ergonomics.

**10.** Why not set max heap equal to the container's hard memory limit?

**Answer:** Because the Java process needs memory outside the heap (direct buffers, metaspace, thread stacks, code cache...), risking OOMKilled.

**11.** On which platform is `-XshowSettings:system` applicable?

**Answer:** **Linux**, to view host/container configuration per Java launcher docs.

**12.** Why does Java 10 container support not guarantee proper detection of modern cgroups v2?

**Answer:** Cgroups v2 was supported in later JDK releases and backports; an updated runtime is required.

**13.** Why does `HeapSizingDemo` use `HotSpotDiagnosticMXBean`?

**Answer:** To read **effective VM flags** such as `InitialHeapSize` and `MaxHeapSize` instead of merely guessing from percentages.

**14.** Where does a large `DirectByteBuffer` consume memory?

**Answer:** The direct buffer's data is allocated outside the Java heap, yet still counts toward the process/container memory under OS accounting.

**15.** How can `-XX:+AlwaysPreTouch` affect startup?

**Answer:** Touching heap pages early can increase startup time and memory residency; benchmark it.

**16.** Does "initial heap 10%" mean the application cannot use more than 10% heap at runtime?

**Answer:** No. The JVM can expand the heap up to the configured maximum.

**17.** When a Pod is OOMKilled, is raising initial percentage guaranteed to help?

**Answer:** No. It can make peak memory worse. Check cgroup memory usage, native memory, heap, allocations, and limits.

**18.** What should be measured before and after increasing initial percentage?

**Answer:** Actual `InitialHeapSize`, time-to-ready, GC during startup, memory peak, RSS/working set, and OOM error frequency.

## 21. Official References

- [Oracle JDK 10 Release Notes — Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): **JDK-8146115**, **JDK-8186248**, and the three Percentage flags introduced in Java 10.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `InitialRAMPercentage` default 1.5625, `MaxRAMPercentage` default 25, `MinRAMPercentage` default 50 for small heaps; relationships with `-Xms`, `-Xmx`, `MaxRAM`; `UseContainerSupport`, `-XshowSettings:system`, and logging.
- [Oracle Java SE 25 — Factors Affecting Garbage Collection Performance](https://docs.oracle.com/en/java/javase/25/gctuning/factors-affecting-garbage-collection-performance.html): reserved/committed heap, how heap can grow/shrink, and initial/max interactions.
- [Oracle JDK 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): confirms Percentage flags are supported on a modern LTS JDK.
- [Oracle Java SE 25 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): meaning of `init`, `used`, `committed`, `max`.
- [Oracle Java SE 25 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): API for monitoring Java heap and non-heap memory.
- [Oracle Java SE 25 — `HotSpotDiagnosticMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): reading HotSpot VM flags with `getVMOption`.
- [Oracle JDK 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): tracking native memory categories and `jcmd VM.native_memory`.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): distinguishing `requests.memory` and `limits.memory`, memory limit mechanisms.
- [Kubernetes — About cgroup v2](https://kubernetes.io/docs/concepts/architecture/cgroups/): cgroups v1/v2 and JDK container support requirements.
- [Red Hat Developers — Java 17 Container Awareness](https://developers.redhat.com/articles/2022/04/19/java-17-whats-new-openjdks-container-awareness): context for cgroups v2 support from OpenJDK 15 and LTS backports.

**Conclusion:** **`-XX:InitialRAMPercentage` determines the basis for calculating the initial Java heap size, not the maximum heap limit or total container RSS.** On Linux with container awareness, the RAM basis typically reflects the container's memory limit; HotSpot still applies ergonomics/alignment, and `-Xms` can replace the percentage-based decision. In operations, always read **effective `InitialHeapSize`/`MaxHeapSize`**, reserve budget for native memory, and measure real startup/GC/RSS.