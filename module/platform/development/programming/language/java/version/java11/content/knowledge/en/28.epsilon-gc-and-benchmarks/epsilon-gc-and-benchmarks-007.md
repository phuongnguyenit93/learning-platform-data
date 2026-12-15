# Java 11 — Enabling Tools with Options Provided by the Current JDK

**Context:** Java 11 → **Epsilon and measurement**. This lesson explains how to **enable Epsilon GC and related observation/verification tools using options actually supported by your JDK distribution**. It focuses on HotSpot startup flags, self-verifying the active collector, configuring heap and Unified Logging, running a bounded experiment, interpreting allocated bytes accurately, and handling cases where a JVM lacks or rejects an option. This is not a recommendation to enable Epsilon as a default service GC.

**Special Note:** Use only knowledge **still applicable today**, avoiding obsolete or legacy Java flags. Introduced via JEP 318 in Java 11, Epsilon still appears in current OpenJDK HotSpot builds, yet remains an **experimental no-op collector**. Support depends on **vendor, JVM implementation, and build configuration**; never assume every JVM provides `UseEpsilonGC`. Java examples compile with `javac --release 11`; commands and stdout were verified on OpenJDK Zulu 24.0.2, while real JDK 11/JDK 27 environments require dedicated verification jobs when certifying runtime compatibility.

**Objectives:** After this lesson, you will know how to:
1. Distinguish **Epsilon's non-reclaiming heap** from a normal GC and know when to use it for measurement.
2. Apply `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC` in the proper **order**.
3. Bound `-Xms/-Xmx`, enable `-Xlog:gc`, and inspect flags via `-XX:+PrintFlagsFinal` and `HotSpotDiagnosticMXBean`.
4. Compare against G1 using a bounded workload without confusing heap-used delta with total allocated bytes.
5. Run two Java 11 programs: **EpsilonConfigCheck.java** and **EpsilonLaunchSmokeTest.java**.
6. Build safe experiments, explain `OutOfMemoryError` failures, and verify collector support on the installed JDK.
7. Recognize the distinctions between GC experiments, JFR, `ThreadMXBean`, JMH, and production load.

## 1. What Epsilon Is and Does Not Do

**Epsilon GC (JEP 318)** is a specialized HotSpot garbage collector, also called a *no-op collector*. It **allocates heap** yet **does not reclaim memory of dead objects**. Consequently, if a program continuously creates objects, total heap used tends to climb until hitting the limit.

~~~text
Normal collector (e.g., G1)                   Epsilon (no-op)
  allocate object A                           allocate object A
  allocate object B                           allocate object B
  A/B lose reachability                       A/B lose reachability
  [collector may reclaim A/B]                 [DOES NOT reclaim A/B]
  freed space can be reused                   allocated heap remains occupied
  continues allocating if possible            continues until heap is full
~~~

**Epsilon does not "turn off allocation"**. The program still creates arrays/objects; only GC heap reclamation is absent. It also **does not** remove all safepoints, disable JIT, make allocation free of cost, or turn Java code into a heap-free application.

Epsilon is useful when:
- Comparing behavior **without GC reclamation** to isolate certain GC costs, given ample headroom.
- Running a **short job** with an estimated total allocation that exits before running out of heap.
- Building an experiment checking **allocation budget limits**: does the program exceed a given total allocation before finishing?
- Analyzing overhead in a specific latency scenario, **without** extrapolating unverified claims into production.

Epsilon is **unsuitable by default** for long-running servers, workloads with heavy temporary objects, unpredictable request volumes, or systems unable to tolerate process termination upon heap exhaustion. Epsilon remains experimental; enabling it in production requires a very different threat model, budget, and operational discipline than normal GCs.

## 2. Why Ask "Does the Current JDK Have This Option?"

`-XX` options are **JVM implementation-specific flags**. The Java 11 language/API does not guarantee that every JDK distribution, build, or alternative JVM shares identical flags. For example:

| Component | What Must Be Checked |
| --- | --- |
| `java` on PATH | Which **JDK/JRE** executable, vendor, and version are actually running? |
| `javac --release 11` | Source/bytecode target 11; **does not** prove the runtime is JDK 11. |
| HotSpot `UseEpsilonGC` | Was it compiled into this build, and is it still experimental? |
| `UnlockExperimentalVMOptions` | Is it placed properly **before** the experimental flag? |
| `-Xms/-Xmx` | Are they sized properly for container/OS memory limits, overhead, and job duration? |
| JFR/management extensions | Are modules `jdk.jfr`, `jdk.management`, and required access available? |
| `jcmd`/`jfr` | These are JDK distribution tools; custom runtime images may omit them. |

At the time of writing (11/2026), **Java 27 is the current GA release**. The `UseEpsilonGC` selection mechanism still exists in main OpenJDK HotSpot sources as an experimental definition. However, **do not** assume it was tested/QA'd on Java 27 merely because JDK 24 has it; run an actual matrix on JDK 11, 17/21/25, and 27 if your product targets those releases.

### 2.1. Identifying the Active Executable

~~~bash
java -version
javac -version
java -XshowSettings:properties -version
~~~

The third command displays numerous properties; check `java.home`, `java.vm.name`, `java.vm.version`, and `java.vendor`. On machines with multiple JDKs, `JAVA_HOME` and the `java` executable on `PATH` **can point to two different versions**. Never measure on JDK A and report results as if from JDK B.

On PowerShell:

~~~powershell
Get-Command java
java -version
javac -version
~~~

On macOS/Linux:

~~~bash
command -v java
java -version
javac -version
~~~

**These are environment-inspection commands** that do not alter the project or system. If CI toolchains change, record the exact artifact/commit and runtime version alongside test results.

## 3. Exact Syntax to Enable Epsilon on Supporting HotSpot Builds

For HotSpot builds with experimental Epsilon GC:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms64m -Xmx64m -Xlog:gc=info -version
~~~

**Two key flags and their order:**

1. `-XX:+UnlockExperimentalVMOptions`: grants permission to use **experimental options**.
2. `-XX:+UseEpsilonGC`: selects **Epsilon GC**.

`UnlockExperimentalVMOptions` must appear **before** `UseEpsilonGC` in the command-line flags. This dependency is checked by the JVM at startup, **not** an arbitrary convention. You can place `-Xms/-Xmx` and `-Xlog` in other appropriate positions, provided unlock always precedes the experimental flag.

**Sample stdout/stderr verified on Zulu OpenJDK 24.0.2:**

~~~text
[...][info][gc] Using Epsilon
[...][info][gc] Consider enabling -XX:+AlwaysPreTouch to avoid memory commit hiccups
openjdk version "24.0.2" 2025-07-15
...
[...][info][gc] Heap: 65536K reserved, 65536K (100.00%) committed, ... used
~~~

`[...]` and `...` here **represent runtime-varying output**, **not fixed expected stdout**. Real output includes version strings, uptime, heap used, vendor, log settings, and JVM-specific warnings. What matters is seeing **`Using Epsilon`** or independent proof of `UseEpsilonGC=true`.

### 3.1. Which Command Is Rejected?

~~~bash
java -XX:+UseEpsilonGC -version
~~~

On the tested JDK 24 build, this command **exits non-zero** and prints:

~~~text
Error: VM option 'UseEpsilonGC' is experimental and must be enabled via -XX:+UnlockExperimentalVMOptions.
Error: The unlock option must precede 'UseEpsilonGC'.
...
~~~

This error is **by design**: the unlock step was omitted. **Do not** "fix" it by deleting `-XX:+UseEpsilonGC` and imagining you are still measuring Epsilon; the JVM would then pick another collector by policy.

### 3.2. Windows PowerShell and Bash

**PowerShell** can use a single line to avoid line-continuation issues:

~~~powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms64m -Xmx64m '-Xlog:gc=info' -version
~~~

**Bash**:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
     -Xms64m -Xmx64m '-Xlog:gc=info' -version
~~~

Both pass the exact same JVM flags, differing only in shell syntax. `-Xlog:gc=info` uses **Unified JVM Logging**, valid from Java 11 onward rather than legacy logging flags from older JDK generations.

## 4. Safe Heap Configuration for Tests

Illustrative commands set `-Xms64m -Xmx64m` so the heap stays within a finite, observable limit rather than expanding automatically to a massive `-Xmx`. When Epsilon runs, total **heap allocations** after startup occupy the heap without being reclaimed.

| Option | Role | Epsilon-Only? |
| --- | --- | --- |
| `-Xms64m` | Initial heap size 64 MiB; matches max in examples. | No, general HotSpot heap option. |
| `-Xmx64m` | Maximum Java heap limit 64 MiB. | No. |
| `-XX:+AlwaysPreTouch` | Proactively touches heap pages at init to reduce runtime commit/page-fault hiccups; increases startup cost. | No; **optional**, not mandatory. |
| `-Xlog:gc=info` | Prints selected GC events/status such as collector choice. | No. |
| `-Xlog:gc*:file=epsilon-gc.log:time,uptime,level,tags` | Writes detailed GC logs to a file. | No. |
| `-XX:+PrintFlagsFinal` | Prints final flag values after JVM startup option processing. | No. |

**Note:** `-Xmx` bounds only the **Java heap**, **not** total process/container memory. Metaspace, thread stacks, code cache, native memory, direct buffers, JVM runtime, and JFR buffers consume additional RAM. Never set `-Xmx` equal to total container memory and assume OS OOM is impossible.

Under Epsilon, total allocation **is counted from process start**, including class loading, logging, exception handling, instrumentation, and background tasks. Thus, a workload requesting 4 MiB of payload under `-Xmx64m` consumes more than 4 MiB of actual heap.

### 4.1. Is a Fixed Heap Mandatory?

**No.** Setting `-Xms=-Xmx` makes experiments easier to compare and avoids resize/commit hiccups; however, it commits heap earlier and affects startup/RSS depending on the OS. Startup-time tests may call for a different configuration. Never enable `AlwaysPreTouch` simply because a log suggests it and then compare against a baseline without it: you would be changing another variable.

### 4.2. Preventing Tests from Harming the Environment

- Run Epsilon only in a **dedicated test process**; never alter organization-wide startup flags.
- Set `-Xmx`, OS/container memory caps, run timeouts, and bounded allocation counts.
- Disable auto-restart on test jobs if they could enter a startup→OOM→restart loop.
- Never run under credentials with write access to production data or side-effecting services.
- Capture stdout/stderr and **exit codes**, not merely elapsed time.
- Do not arbitrarily raise heap limits endlessly to "make tests pass"; that defeats budget checks.
- Never intentionally trigger OOM in your primary IDE JVM, shared test runner, or live service.

## 5. Verifying Actual Flags via `PrintFlagsFinal`

An essential command for distinguishing "I passed the flag" from "the JVM actually enabled it":

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -XX:+PrintFlagsFinal -version
~~~

In the output, locate two meaningful lines:

~~~text
bool UnlockExperimentalVMOptions = true   {experimental} {command line}
bool UseEpsilonGC                = true   {experimental} {command line}
~~~

This is an **abbreviated column view** of actual output; spacing, flag origin, and attribute ordering can vary across JDK versions. Symbols such as `:=` or `=` in output tables are value display notation, not Java syntax to copy.

Filter with Bash:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseEpsilonGC|UnlockExperimentalVMOptions'
~~~

Filter with PowerShell:

~~~powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -XX:+PrintFlagsFinal -version 2>&1 | Select-String 'UseEpsilonGC|UnlockExperimentalVMOptions'
~~~

**Observed on JDK 24:** `UnlockExperimentalVMOptions=true` and `UseEpsilonGC=true`, both marked `experimental` with origin `command line`. This is stronger evidence than merely observing `GC collections reported = 0`, because a JVM running G1 on a very short workload might also never run a single GC.

### 5.1. What If the Option Is Missing?

Handling depends on the error:

| Message or Status | Likely Cause | Action |
| --- | --- | --- |
| `UseEpsilonGC is experimental` | Missing unlock or wrong order. | Add/move `UnlockExperimentalVMOptions` **before** it. |
| `Unrecognized VM option 'UseEpsilonGC'` | VM/build lacks the option or name is unsupported. | Check vendor/version/build; do not invent substitute options. |
| `Option -XX:+UseEpsilonGC not supported` | Build recognizes the flag name but **excludes the collector**. | Check runtime build/release; use a build with Epsilon for the test. |
| Different collector selected | Wrong or conflicting startup flags. | Check `Using ...` log, flags, and config/startup scripts. |
| VM fails to start due to tiny heap | Insufficient budget for metadata/runtime. | Pick a sensible test heap rather than defaulting to 8 MiB. |
| JVM 11 differs from JDK 24 | Target 11 bytecode does not guarantee identical flags/metrics. | Check target runtime and repeat the experiment. |

**Do not substitute `-XX:-UseG1GC` for Epsilon.** Disabling one collector does not select a "no-op collector"; the JVM may pick another collector or fail depending on flag combinations. Only `UseEpsilonGC` on supporting builds selects HotSpot Epsilon.

## 6. Controlled Comparison Commands: Epsilon vs. G1

To compare the same program, select **both collectors explicitly** while keeping remaining options identical:

~~~bash
# Epsilon branch
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms64m -Xmx64m EpsilonConfigCheck

# G1 control branch
java -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC \
  -Xms64m -Xmx64m EpsilonConfigCheck
~~~

Why does the G1 branch also include `UnlockExperimentalVMOptions`? So the sample program can **read the experimental `UseEpsilonGC` flag via MXBean** even when it is false. If you run a G1 JVM **without unlocking**, some HotSpot builds do not expose that flag via `HotSpotDiagnosticMXBean.getVMOption`; this lesson handles that situation explicitly rather than misreporting "the VM lacks Epsilon".

**Never infer from "Epsilon ran faster than G1" that "G1's overhead equals the difference".** Collectors differ in allocation paths, heap layout/commit policies, TLAB behavior, class loading, barriers, and concurrent work; conclusive latency/throughput comparisons require multiple forks, identical workloads, and a proper benchmark harness.

## 7. Complete Java 11 Program: `EpsilonConfigCheck.java`

The program inspects the HotSpot Epsilon flag, executes **128 allocations × 32 KiB = 4 MiB requested payload**, and prints:
- Whether Epsilon collector is `ENABLED`, `DISABLED`, or `FLAG_NOT_EXPOSED`.
- Correctness of the workload (checksum 8128).
- Total bytes requested for the arrays.
- Per-thread allocated heap bytes from `ThreadMXBean` if supported.
- Heap-used delta from `MemoryMXBean` (a snapshot, **not** total allocated bytes).
- Total GC collection count reported by management beans (not proof of collector selection).

**Standalone source, file `EpsilonConfigCheck.java`:**

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.GarbageCollectorMXBean;
import com.sun.management.HotSpotDiagnosticMXBean;
import com.sun.management.ThreadMXBean;

public final class EpsilonConfigCheck {
    private static volatile byte[] lastBlock;
    private static final int BLOCKS = 128;
    private static final int BYTES_PER_BLOCK = 32 * 1024;

    private EpsilonConfigCheck() {}

    static String epsilonStatus() {
        HotSpotDiagnosticMXBean hs =
            ManagementFactory.getPlatformMXBean(HotSpotDiagnosticMXBean.class);
        if (hs == null) return "VM_DIAGNOSTICS_UNAVAILABLE";
        try {
            return Boolean.parseBoolean(
                hs.getVMOption("UseEpsilonGC").getValue())
                ? "ENABLED" : "DISABLED";
        } catch (IllegalArgumentException hiddenOrAbsent) {
            return "FLAG_NOT_EXPOSED";
        }
    }

    public static void main(String[] args) {
        String epsilonStatus = epsilonStatus();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        java.lang.management.ThreadMXBean platform =
            ManagementFactory.getThreadMXBean();
        ThreadMXBean threadMeter =
            platform instanceof ThreadMXBean ? (ThreadMXBean) platform : null;
        boolean allocationMeter = threadMeter != null &&
            threadMeter.isThreadAllocatedMemorySupported();
        if (allocationMeter && !threadMeter.isThreadAllocatedMemoryEnabled()) {
            threadMeter.setThreadAllocatedMemoryEnabled(true);
        }
        long tid = Thread.currentThread().getId();
        long beforeAllocated = allocationMeter
            ? threadMeter.getThreadAllocatedBytes(tid) : -1;
        long beforeUsed = memory.getHeapMemoryUsage().getUsed();

        long checksum = 0;
        for (int i = 0; i < BLOCKS; i++) {
            byte[] b = new byte[BYTES_PER_BLOCK];
            b[0] = (byte) i;
            lastBlock = b;  // Forces the array to escape; earlier arrays become garbage.
            checksum += b[0] & 0xff;
        }
        if (checksum != 8128) {
            throw new AssertionError("Workload corrupted");
        }

        long afterUsed = memory.getHeapMemoryUsage().getUsed();
        long afterAllocated = allocationMeter
            ? threadMeter.getThreadAllocatedBytes(tid) : -1;
        boolean measurable = allocationMeter &&
            beforeAllocated >= 0 && afterAllocated >= beforeAllocated;
        long gcCount = 0;
        for (GarbageCollectorMXBean gc :
                 ManagementFactory.getGarbageCollectorMXBeans()) {
            long n = gc.getCollectionCount();
            if (n >= 0) gcCount += n;
        }

        System.out.println("epsilon.status=" + epsilonStatus);
        System.out.println("work.blocks=" + BLOCKS);
        System.out.println("work.block.bytes=" + BYTES_PER_BLOCK);
        System.out.println("work.requested.payload.bytes=" +
            (BLOCKS * BYTES_PER_BLOCK));
        System.out.println("work.checksum=" + checksum);
        System.out.println("thread.allocated.bytes.supported=" + measurable);
        if (measurable) {
            System.out.println("thread.allocated.bytes=" +
                (afterAllocated - beforeAllocated));
        }
        System.out.println("heap.used.delta.bytes=" +
            (afterUsed - beforeUsed));
        System.out.println("gc.collections.reported=" + gcCount);
        System.out.println("heap.used.is.not.total.allocation=true");
    }
}
~~~

**Compile once, run with both collectors:**

~~~bash
javac --release 11 -encoding UTF-8 EpsilonConfigCheck.java

java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms64m -Xmx64m EpsilonConfigCheck

java -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC \
  -Xms64m -Xmx64m EpsilonConfigCheck
~~~

**Epsilon results in an actual run on Zulu JDK 24.0.2:**

~~~text
epsilon.status=ENABLED
work.blocks=128
work.block.bytes=32768
work.requested.payload.bytes=4194304
work.checksum=8128
thread.allocated.bytes.supported=true
thread.allocated.bytes=4197256
heap.used.delta.bytes=4245104
gc.collections.reported=0
heap.used.is.not.total.allocation=true
~~~

**G1 results on the same JVM/heap/workload in that run:**

~~~text
epsilon.status=DISABLED
work.blocks=128
work.block.bytes=32768
work.requested.payload.bytes=4194304
work.checksum=8128
thread.allocated.bytes.supported=true
thread.allocated.bytes=4197256
heap.used.delta.bytes=3145728
gc.collections.reported=0
heap.used.is.not.total.allocation=true
~~~

**Correct stdout classification:**
- `epsilon.status=ENABLED` or `DISABLED` is fixed **when running those exact two commands on a supporting HotSpot build**.
- `work.blocks=128`, `work.block.bytes=32768`, `work.requested.payload.bytes=4194304`, and `work.checksum=8128` are deterministic source constants.
- `thread.allocated.bytes` and `heap.used.delta.bytes` are **variable measurements** across JDK/heap/layout/JIT/background allocations; never assert exact numbers from example output.
- `thread.allocated.bytes.supported` may be false if the VM lacks the feature; in that case, the allocated byte count is omitted.
- `gc.collections.reported=0` appeared for **both Epsilon and G1 in this short run**. Observing 0 GCs is **insufficient** to prove Epsilon was enabled.

### 7.1. Why Is `lastBlock` Volatile?

`lastBlock` keeps the last reference; each previous block becomes unreachable upon reassignment. Storing the array into a static `volatile` field forces clear object escape and reduces the chance of JIT eliminating allocations. It **does not** mean all arrays stay reachable; only the last block remains reachable via this reference.

With a normal collector, the JVM **can** reclaim older blocks if needed. With Epsilon, heap used by those blocks is not reclaimed. Using a finite 4 MiB test demonstrates this without intentionally exhausting the process heap.

### 7.2. `ThreadMXBean` and `MemoryMXBean` Differ

`getThreadAllocatedBytes(threadId)` reflects **heap bytes allocated by a single thread** over the measured interval (estimated); `getHeapMemoryUsage().getUsed()` is a **whole-JVM heap snapshot** at two instants. Although the program prints both, they are not the same metric.

**Observation in the test:** both collectors reported identical `thread.allocated.bytes=4197256` yet different `heap.used.delta.bytes`. That illustrates why you **should not use heap-used delta as allocation rate or B/op**, since heap-used depends on collector accounting and activity outside the measured thread. Do not infer from a single run that G1 reduces application allocations when checksum and source remain identical.

## 8. Reading Locked Options via MXBean

`HotSpotDiagnosticMXBean` resides in module `jdk.management`; `getVMOption("UseEpsilonGC")` returns a `VMOption` if the flag is exposed. However, **experimental flags may not be exposed without unlocking**. In testing:

~~~bash
java -Xms64m -Xmx64m EpsilonConfigCheck
~~~

Output begins with:

~~~text
epsilon.status=FLAG_NOT_EXPOSED
...
~~~

This is **a different case from `DISABLED`**. `FLAG_NOT_EXPOSED` means reading the diagnostic option failed (it may be locked or absent), **not** that Epsilon does not exist. To distinguish them, check the JVM command and `PrintFlagsFinal` with unlock on your specific JDK/VM.

When running on a JVM without `HotSpotDiagnosticMXBean`, the program returns `VM_DIAGNOSTICS_UNAVAILABLE`; do not interpret that as "Epsilon false" and proceed with experiments assuming the intended collector is active. `ThreadMXBean` is likewise an extension that may be unsupported; the code explicitly reports when it cannot measure.

## 9. Second Java 11 Program: Verifying Launch Commands with a Child JVM

A useful regression test for tooling is **spawning child processes** with JVM flags and checking exit codes and output. This catches situations where a JDK changes, a startup option is removed, a collector is absent from a build, or a script forgets to unlock.

**File `EpsilonLaunchSmokeTest.java`**, run in the same directory/classpath as `EpsilonConfigCheck.class`:

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class EpsilonLaunchSmokeTest {
    private EpsilonLaunchSmokeTest() {}

    static final class Run {
        final int exit;
        final String output;
        Run(int exit, String output) {
            this.exit = exit;
            this.output = output;
        }
    }

    static Run run(String... flags) throws Exception {
        String exe = System.getProperty("os.name").toLowerCase()
            .contains("win") ? "java.exe" : "java";
        String java = Paths.get(System.getProperty("java.home"),
            "bin", exe).toString();
        List<String> command = new ArrayList<>();
        command.add(java);
        command.addAll(Arrays.asList(flags));
        command.add("-cp");
        command.add(System.getProperty("java.class.path"));
        command.add("EpsilonConfigCheck");
        Process process = new ProcessBuilder(command)
            .redirectErrorStream(true)
            .start();
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        process.getInputStream().transferTo(output);
        int exit = process.waitFor();
        return new Run(exit, output.toString("UTF-8"));
    }

    public static void main(String[] args) throws Exception {
        Run epsilon = run(
            "-XX:+UnlockExperimentalVMOptions", "-XX:+UseEpsilonGC",
            "-Xms64m", "-Xmx64m");
        Run g1 = run(
            "-XX:+UnlockExperimentalVMOptions", "-XX:+UseG1GC",
            "-Xms64m", "-Xmx64m");
        Run missingUnlock = run(
            "-XX:+UseEpsilonGC", "-Xms64m", "-Xmx64m");

        boolean epsilonSelected = epsilon.exit == 0 &&
            epsilon.output.contains("epsilon.status=ENABLED");
        boolean g1Selected = g1.exit == 0 &&
            g1.output.contains("epsilon.status=DISABLED");
        boolean checksumCorrect =
            epsilon.output.contains("work.checksum=8128") &&
            g1.output.contains("work.checksum=8128");
        boolean rejected = missingUnlock.exit != 0;
        if (!epsilonSelected || !g1Selected ||
            !checksumCorrect || !rejected) {
            throw new AssertionError(
                "Incompatible JDK flags; inspect child JVM output");
        }

        System.out.println("epsilon.launch.exit=" + epsilon.exit);
        System.out.println("g1.launch.exit=" + g1.exit);
        System.out.println("missing.unlock.rejected=" + rejected);
        System.out.println("epsilon.flag.true=" + epsilonSelected);
        System.out.println("g1.flag.false=" + g1Selected);
        System.out.println("business.checksum.equal=" + checksumCorrect);
    }
}
~~~

**Compile and run the smoke test (no JUnit needed):**

~~~bash
javac --release 11 -encoding UTF-8 EpsilonConfigCheck.java EpsilonLaunchSmokeTest.java
java EpsilonLaunchSmokeTest
~~~

**Executed and verified stdout on Zulu OpenJDK 24.0.2:**

~~~text
epsilon.launch.exit=0
g1.launch.exit=0
missing.unlock.rejected=true
epsilon.flag.true=true
g1.flag.false=true
business.checksum.equal=true
~~~

This test has **environmental preconditions**: it applies when the active JVM is a HotSpot build supporting experimental Epsilon and G1. If run on OpenJ9, a custom VM image, or a future release that alters the flag contract, **the test must report fail/incompatible** rather than silently dropping Epsilon and marking a pass.

### 9.1. Why Use `ProcessBuilder`?

- Each startup flag is parsed by the JVM **before `main`**; you cannot safely switch collectors via `System.setProperty` after the JVM has started.
- With `ProcessBuilder`, each A/B branch launches a **fresh child JVM**, sharing no collector state.
- The test reads stderr via `redirectErrorStream(true)` so experimental/unsupported notices are captured.
- `java.home/bin/java` uses the executable of the exact test runtime rather than guessing from system `PATH`.
- Exit code **0** is necessary but insufficient; the test also checks `epsilon.status` and the checksum.
- The missing-unlock branch **must fail** on HotSpot where Epsilon is experimental; that is an intentional negative test.

**Caveat:** Subprocesses may fail to launch if the environment restricts process creation, `java.home` lacks the executable, RAM/CPU is constrained, or the JDK was stripped of modules. In those cases, report a test-environment failure rather than concluding Epsilon was removed.

## 10. Why Not Try Catching `OutOfMemoryError` in the Same Epsilon JVM?

Epsilon does not reclaim heap. When `-Xmx` fills up, HotSpot can **terminate the process immediately** instead of letting the application catch `OutOfMemoryError` and continue. On the tested JDK 24, a loop creating 1 MiB arrays in a child process with `-Xmx32m` produced output like:

~~~text
Terminating due to java.lang.OutOfMemoryError: Java heap space
~~~

with a **non-zero** exit code. Nothing guarantees an application's `catch (OutOfMemoryError ...)` block will execute or manage to write logs before the JVM terminates. Behavior can depend on JVM/flags, yet this clearly shows why pushing Epsilon to heap exhaustion inside a **service** is hazardous.

**Therefore, this lesson does NOT put an OOM loop inside the default demo program.** If termination policies must be verified, run inside a **separate process/container** with heap/CPU/time limits and collect **exit code + stderr** from the supervising process. Never run it inside a Gradle daemon, shared Maven reactor, or JVM handling critical data.

### 10.1. Budget Formula

If each item requires `b` payload bytes, there are `n` items, and process lifetime creates additional metadata/objects `H`, a practical constraint is:

\[
n \cdot b + H + \mathrm{safetyMargin} < Xmx
\]

This is only a **budget estimate**; object headers, array alignment, JIT, logging, class init, JFR instrumentation, native memory, and TLABs alter the real total. Because Epsilon does not reclaim, for a longer job you must sum **total allocations across the entire run**, not just live objects at a single instant.

For instance, the program in Section 7 requests 128 × 32,768 = **4,194,304 payload bytes**; `ThreadMXBean` in the test run reported roughly 4,197,256 bytes for the thread. Even though older blocks became unreachable, Epsilon never reclaimed their heap space.

### 10.2. Do Not Use `System.gc()` as a "Lifeline"

`System.gc()` cannot turn Epsilon into a collector with memory reclamation. Never insert `System.gc()` into an allocation loop expecting older blocks to be freed. Also do not pass `-XX:+DisableExplicitGC` as a way to select Epsilon: that option only affects explicit GC requests and **does not select a no-op collector**.

## 11. Measuring with Current Unified JVM Logging

Java 11 uses **Unified Logging**. Useful commands:

~~~bash
# Identify collector and info-level GC messages:
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms64m -Xmx64m '-Xlog:gc=info' EpsilonConfigCheck

# Write logs to a file in a writable test environment:
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms64m -Xmx64m \
  '-Xlog:gc*:file=epsilon-gc.log:time,uptime,level,tags' EpsilonConfigCheck

# G1 control branch with identical log settings:
java -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC \
  -Xms64m -Xmx64m \
  '-Xlog:gc*:file=g1-gc.log:time,uptime,level,tags' EpsilonConfigCheck
~~~

**The commands above use valid Java 11 HotSpot flags**, with log detail depending on the JVM. Files are created in the working directory and require write permission; to avoid writing files, log to the console.

**What to observe:**
- Collector selected at startup: `Using Epsilon` or `Using G1`.
- Heap reserved/committed/used and actual GC events.
- Exit status (0 for bounded workloads).
- Optional tuning warnings (such as `AlwaysPreTouch`) are not automatically errors.
- Do not treat "no GC pauses seen" as "no allocations occurred"; when Epsilon does not reclaim, allocation still happens.

**Do not use legacy flags** when authoring modern documentation, such as `-XX:+PrintGCDetails` or `-Xloggc`, if targeting Java 11 and modern JDKs. Use `-Xlog:gc...`.

## 12. Other JDK Diagnostic Tools and How to Enable Them Properly

Epsilon is only a **collector**, not a complete profiler. On JDK distributions providing the appropriate tools, you can supplement with:

| Tool / Technique | Purpose | Constraints |
| --- | --- | --- |
| `java -XX:+PrintFlagsFinal` | Inspect effective JVM flags, origin, and status. | Very long output; filter for specific flags. |
| `-Xlog:gc=info` | View selected collector and GC info. | Output varies by build/log level. |
| `-Xlog:gc*:file=...` | Save GC events to a file. | Do not equate GC event count with allocated bytes. |
| `jcmd PID VM.flags` | View flags of a running JVM. | JDK tool, attach permissions, live process, container/PID namespace. |
| `jcmd PID VM.command_line` | View JVM startup command line. | May contain secrets; sanitize before logging/sharing. |
| `jcmd PID GC.heap_info` | View current heap info if supported. | Command/format may differ by collector/version. |
| `-XX:StartFlightRecording=...` | Start Java Flight Recorder at JVM startup. | Adds overhead/memory; requires `jdk.jfr` module. |
| `jfr summary/print` | Summarize/read an existing JFR file. | File may contain sensitive data. |
| `ThreadMXBean` | Count per-thread allocated heap bytes if supported. | Does not automatically measure retained heap or whole process. |
| JMH | Benchmarking with forks/warm-up and profilers. | External library/harness, not bundled in the JDK. |

### 12.1. `jcmd`: Inspecting Live Processes

Given a JVM PID (per OS/container):

~~~bash
jcmd <PID> VM.flags
jcmd <PID> VM.command_line
jcmd <PID> GC.heap_info
~~~

These are **illustrative commands with a `<PID>` placeholder**; substitute the real PID. Do not run literally in a shell. `jcmd` requires JDK tooling and process-access permissions. If a JVM lacks a given command, do not treat an empty result as proof that heap does not exist. `VM.command_line` can expose tokens/secrets in arguments; never post raw production output to public tickets.

### 12.2. JFR in Complementary Mode

If the build includes `jdk.jfr`, a short recording can be captured while studying allocation/CPU:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms256m -Xmx256m \
  '-XX:StartFlightRecording=filename=epsilon-run.jfr,settings=profile,dumponexit=true' \
  EpsilonConfigCheck
~~~

**Optional command, outside the main QA stdout**: recording itself creates allocations and can cause a small-heap Epsilon test to OOM sooner; the example intentionally uses a roomier `256m`. Appropriate overhead and settings must be verified on the target runtime. `.jfr` files can be opened via `jfr summary epsilon-run.jfr` or JDK Mission Control, adhering to privacy and retention policies.

Do not call JFR event counts total object counts: `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` in Java 11 reflect specific allocation paths/sampling and **do not emit an event for every single object**. For well-defined B/op metrics, use a proper counter or harness.

## 13. Designing Tests Comparing Epsilon and Normal GCs

A fair experiment requires *at minimum*:

1. **Quantitative objective**: comparing per-thread allocated bytes, elapsed time, throughput, CPU, heap usage, or GC pauses?
2. **Bounded workload with a checksum**: prevents the JVM from optimizing away work and prevents heap exhaustion.
3. **Same JVM version/vendor and identical flags aside from collector**: never compare JDK 11 Epsilon against JDK 27 G1 and blame GC for the difference.
4. **Identical inputs, seeds, and outputs**: verify business equivalence before analyzing numbers.
5. **JIT warm-up**: avoid comparing interpreter/C1 against C2; verify compiled code reaches a steady warm state.
6. **Multiple trials and JVM forks**: never conclude from a single brief startup run.
7. **Bounded heap larger than Epsilon's total allocation**: if one branch OOMs, throughput comparisons are **unfair**.
8. **Record flags & logs**: capture `PrintFlagsFinal`, `-Xlog:gc`, runtime vendor/version, and commit/build.
9. **Guardrails**: p95/p99, error rate, CPU, RSS/native memory, and service safety limits.
10. **No production runs** without a short-term goal and clear stopping conditions.

### 13.1. Distinguishing GC Cost Comparisons from Throughput Comparisons

The same workload can show 0 GCs under both G1 and Epsilon if the heap is wide enough for a short job; timing can still differ due to allocation paths, bookkeeping, threads, JIT, and system noise. Concluding "Epsilon removes 100% of GC cost" from pause counts in an overly short sample is invalid because the baseline **never GC'd either**.

If you truly want to measure "the effect of GC reclamation":
- Pick a workload heavy enough to trigger GC on a normal collector while remaining **safe** for Epsilon via a large enough bounded budget.
- Or answer each question separately: GC pauses/throughput on G1 and allocation overhead with Epsilon, without forcing a single subtraction number.
- Never accept an Epsilon run that OOMed and compare its time-to-OOM against G1's full completion time as if they did the same work.

### 13.2. Quantitative Data to Record

| Metric | Epsilon Branch | Normal GC Branch | Interpretation Required |
| --- | --- | --- | --- |
| Collector selected | `UseEpsilonGC=true` | `UseEpsilonGC=false`, e.g., G1 | Confirm flag; do not infer from 0 GC. |
| Workload checksum | 8128 | 8128 | Identical 128-block sample. |
| Payload requested | 4,194,304 B | 4,194,304 B | Payload does not equal total heap allocation. |
| Per-thread allocated bytes | Measure | Measure | Covers allocations by the thread in the window, not live heap. |
| Heap-used delta | Measure snapshot | Measure snapshot | Influenced by GC, accounting, background allocations. |
| GC collection count | Per MXBeans | Per MXBeans | May be 0 on both. |
| Elapsed time/CPU | Measure multiple forks | Measure multiple forks | Do not conclude from a single startup. |
| Exit code/OOM | 0 for bounded test | 0 for bounded test | Both must finish for valid comparison. |
| RSS/process memory | Measure if relevant | Measure if relevant | `-Xmx` is not total process memory. |

## 14. Things Epsilon Does Not Measure Accurately

### 14.1. Not an Allocation-Site Heap Profiler

Epsilon enables running **without reclamation**, helping isolate GC factors in certain experiments. It **does not show which classes or call stacks create the most objects**. To locate hotspots, use JFR allocation events, Java Flight Recorder/JMC, a profiler, or JVMTI sampling depending on your goal.

### 14.2. Not a Live-Object Counter

Because Epsilon does not reclaim, `heap-used` rises even when many objects are no longer reachable. Hence, treating Epsilon's `used heap` as **retained/live heap** is wrong. To investigate memory leaks or retention, use appropriate GC/heap dump/dominator trees on a reclaiming collector and analyze reachability/GC roots.

### 14.3. Does Not Directly Yield Exact Allocation Rate

Epsilon's `heap-used.delta.bytes` may approximate total allocation over an interval due to no reclamation, yet remains a **whole-JVM heap snapshot** affected by accounting timing, TLABs, and background allocations. When a clearly defined B/op is required, use `ThreadMXBean` or JMH `gc.alloc.rate.norm` inside a harness, keeping denominators consistent.

### 14.4. Does Not Replace Production p95/p99 Verification

A no-GC run may reduce certain pauses yet fails to reflect long-lived, mixed workloads, classloading, memory leaks, spikes, container budgets, or failure handling. Epsilon measurements are valid only within **the specific experimental scope** and do not justify rolling out a no-op GC.

## 15. Measuring Allocation with `ThreadMXBean` While Epsilon Runs

`com.sun.management.ThreadMXBean` (Java 11, module `jdk.management`) can read `getThreadAllocatedBytes(threadId)`. Delta measurement:

~~~java
long threadId = Thread.currentThread().getId();
long before = meter.getThreadAllocatedBytes(threadId);
long checksum = workload();
long after = meter.getThreadAllocatedBytes(threadId);
long allocatedBytes = after - before;
~~~

This is an **illustrative snippet**; `meter` must be obtained from `ManagementFactory`, checked via `isThreadAllocatedMemorySupported`, enabled via `setThreadAllocatedMemoryEnabled(true)` if needed, and `-1` handled when unsupported. In the full code in Section 7, all capability checks are implemented.

**Important:**
- Byte counts belong to **`threadId`**, not the whole JVM or a request spanning multiple worker threads.
- `getThreadAllocatedBytes` may be approximate; never assert exact bytes across all JDKs.
- `Thread.currentThread().getId()` is Java 11-compatible; do not use `threadId()` from newer Java releases in target-11 source.
- If workloads use async tasks or thread pools, use a different attribution approach or JVM-wide profiling.
- In JMH, remember to divide `B/benchmark invocation` by item count per invocation to obtain B/item.

## 16. Epsilon with Modular Apps, Custom Runtime Images, and Other Vendors

Java 11 supports `jlink` custom images; if an app bundles minimal modules, it may omit `jdk.management`, `jdk.jfr`, or `jcmd/jfr` tools. In that case:
- The **main application** can still run if the modules it actually uses are packaged properly.
- `EpsilonConfigCheck` requires `jdk.management` and `java.management` to read diagnostic/allocated bytes.
- If you only need to check the Epsilon flag, `-Xlog:gc=info`/`PrintFlagsFinal` may be more suitable.
- `jcmd` is an external JDK tool and is absent from some runtime images.
- For GraalVM Native Image, OpenJ9, or other JVMs, never assume `UseEpsilonGC` is a valid collector name.

**Implementation distinction example:** Eclipse OpenJ9 provides a `nogc` policy with syntax `-Xgcpolicy:nogc` / `-XX:+UseNoGC` on supporting builds; that **is not HotSpot Epsilon with identical flags**. Do not mix both syntaxes into one command expecting portability. Always check vendor runtime documentation and real startup messages.

### 16.1. Do Not Detect or Switch GC via Reflection After JVM Startup

GC is chosen at JVM **startup**; you cannot enable Epsilon properly by calling a Java reflection setter after a business service has already started. Configure launch commands, scripts, Docker entrypoints, Kubernetes container args, or test harnesses **before starting the JVM**. After deployment, verify effective flags/logs.

Across multi-runtime deployments, never edit `JAVA_TOOL_OPTIONS` on a personal machine and assume all pods now use Epsilon. Each process/pod requires its own startup verification; be careful because `JAVA_TOOL_OPTIONS` applies to multiple Java processes and can inadvertently affect build tools or scheduled tasks.

## 17. Warnings About `-XX:+AlwaysPreTouch` and Non-Default "Tuning"

When Epsilon starts, HotSpot may suggest:

~~~text
Consider enabling -XX:+AlwaysPreTouch to avoid memory commit hiccups
~~~

This suggestion **is not an error**. `AlwaysPreTouch` moves page-fault/commit work to startup, which can help some steady-state measurements, yet increases startup time and early committed RAM. If your goal is measuring startup, never enable it on one side only and compare against the other.

Similarly, other Epsilon-specific flags may vary across JDK versions. **Do not copy tuning flag lists from old blog posts** as if guaranteed in JDK 27. Inspect via `PrintFlagsFinal` on the **actual JDK**, check release notes, and use only existing, supported options.

## 18. Troubleshooting: Wrong Collector Running or Unreliable Results

| Symptom | Causes to Check | How to Verify |
| --- | --- | --- |
| Command fails to start: experimental | Missing unlock or wrong order. | Place unlock before `UseEpsilonGC`. |
| Unrecognized/unsupported option | JVM/vendor/build lacks support. | `java -version`, release docs, `PrintFlagsFinal`. |
| Log reports `Using G1` instead of Epsilon | Flags dropped or not applied to the process. | Inspect process command line and effective flags. |
| `epsilon.status=FLAG_NOT_EXPOSED` | Experimental VM option not unlocked or absent. | Do not conclude false; test via CLI with unlock to distinguish. |
| `gc.collections.reported=0` for G1 | Workload short / heap ample. | Do not use this count to identify the collector. |
| Epsilon exhausts heap | Total allocations > budget, no reclamation. | Stop experiment, shrink workload, or size heap cleanly. |
| Test occasionally OOMs with JFR enabled | Instrumentation also allocates. | Increase headroom appropriately, log params, separate profiler runs. |
| B/item differs from JDK 24 | Object layout/JIT/accounting differ. | Record VM version/flags and re-measure on target runtime. |
| Epsilon allocates without GC log cycles | It is a no-op collector. | Use `ThreadMXBean`/JFR for allocation. |
| Heap-used delta exceeds payload | Array headers, TLAB, JVM allocations, and metadata. | Do not treat `heapUsed` as exact payload. |
| Heap-used delta smaller than per-thread allocated | Different scopes/accounting/reclamation and timing. | Do not compare the two metrics as the same quantity. |
| `jcmd` fails to attach | Missing JDK tools, permissions/PID namespace, container policy. | Check launcher logs/flags from startup. |
| Process dies and OOM catch does not run | Epsilon/VM termination policy. | Manage jobs via child process + exit status. |
| Legacy flags report unrecognized | Obsolete/removed options. | Use official flags of the running JDK. |

**Never automatically retry a test with another collector if the test specifically requires Epsilon.** If the VM rejects the option, that is a test-setup failure; report it clearly rather than reporting results from another collector under the Epsilon label.

## 19. Practice Exercises

**Exercise 1 — Reading commands:** Explain why `java -XX:+UseEpsilonGC -version` can fail and rewrite the command properly. **Answer:** requires `-XX:+UnlockExperimentalVMOptions` preceding it.

**Exercise 2 — Safe test run:** Create a separate directory, save `EpsilonConfigCheck.java`, compile with `--release 11`, and run under `-Xms64m -Xmx64m` with Epsilon. Check `epsilon.status=ENABLED` and checksum 8128; **do not require exact byte counts**.

**Exercise 3 — Control run:** Re-run with `-XX:+UseG1GC` + unlock; explain why `gc.collections.reported=0` can appear in both without implying the same collector.

**Exercise 4 — Hidden flag:** Run `java -Xms64m -Xmx64m EpsilonConfigCheck` without unlock. Why is `FLAG_NOT_EXPOSED` not the same as `DISABLED`?

**Exercise 5 — Measurement:** With Epsilon, 128 blocks × 32 KiB corresponds to 4,194,304 requested payload bytes. `ThreadMXBean` reports 4,197,256 bytes. Which factors explain the difference? Can you infer a fixed array header of 2,952 bytes? **No**.

**Exercise 6 — Exit codes:** Run `EpsilonLaunchSmokeTest.java`. When unlock is omitted, why must the test assert a non-zero child JVM exit instead of catching a Java exception from `main`?

**Exercise 7 — Heap budget:** If a job needs 80 MiB of total allocation and the container has only a 64 MiB heap budget, can it be expected to complete under Epsilon? **No**, even if most objects die immediately.

**Exercise 8 — No reclamation:** Why does calling `System.gc()` produce no actual reclamation in Epsilon? Contrast with G1 when many objects are unreachable.

**Exercise 9 — Unified Logging:** Add `-Xlog:gc=info` to both commands and locate the `Using Epsilon`/`Using G1` lines. Do not treat `AlwaysPreTouch` warnings as fatal errors.

**Exercise 10 — JFR:** Capture a short recording with ample heap headroom and open it in JMC; distinguish allocation events from total object count.

**Exercise 11 — Time/memory budgets:** When Epsilon OOMs, why does adding `try/catch (OutOfMemoryError)` not guarantee keeping the process alive? Design a parent/child process test with wall-time and memory limits.

**Exercise 12 — Vendor portability:** A JVM build lacks `UseEpsilonGC` yet offers a differently named no-op policy. Explain how to consult vendor/build docs and why you cannot swap flags and still call it the exact same HotSpot Epsilon experiment.

**Exercise 13 — Reporting:** Design a table recording JVM version/vendor, flags, workload, checksum, allocated bytes, heap delta, GC events, exit code, runtime, and extrapolation limits.

**Exercise 14 — Current JDKs:** When migrating from JDK 24 to JDK 27, what should you check before reusing benchmarks? **Hint:** flag support, current GC defaults, compilation/runtime version, VM options, output format, JFR/management modules.

## 20. Checklist for Enabling Tools by Current Options

- [ ] Identify exact `java -version`, vendor, VM, and JDK runtime.
- [ ] Confirm the goal is an Epsilon experiment, not a default production GC.
- [ ] Confirm `UseEpsilonGC` exists/is supported in this build; do not assume from Java 11 source.
- [ ] Place `UnlockExperimentalVMOptions` **before** `UseEpsilonGC`.
- [ ] Set finite `-Xms/-Xmx` heap and process/container memory limits.
- [ ] Verify startup log `Using Epsilon` or `UseEpsilonGC=true` flag confirmation.
- [ ] Never fall back silently to another GC when a test requires Epsilon.
- [ ] Keep workloads finite with a checksum; never intentionally trigger OOM in the main JVM.
- [ ] For OOM tests, use a separate process and monitor exit status and logs.
- [ ] Use current `-Xlog` for GC logs, never legacy logging flags.
- [ ] Distinguish heap-used delta, per-thread allocated bytes, live/retained heap, and RSS.
- [ ] Never use 0 GC collections as proof that Epsilon was selected.
- [ ] When enabling JFR/profiling, count instrumentation allocations in the budget.
- [ ] Record JDK/flags/heap/workload/seed, variable measurements, trials, and limitations.
- [ ] Run multiple benchmark forks before making throughput/latency claims.
- [ ] Test on a real Java 11 runtime if the product runs on Java 11, even if built with `--release 11`.
- [ ] Never modify `JAVA_TOOL_OPTIONS`/container flags of production systems outside the experiment scope.

## 21. Official Sources and Verification References

1. [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector (Experimental)](https://openjdk.org/jeps/318): goals, trade-offs, and experimental classification since Java 11.
2. [Oracle JDK 11 Release Notes — JEP 318 Epsilon](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): confirms no-op GC allocates only without reclaiming.
3. [Oracle Java SE 27 — java command specification](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `UnlockExperimentalVMOptions`, `-Xms/-Xmx`, and Unified Logging; for cross-checking the current release.
4. [OpenJDK HotSpot source — gc_globals.hpp](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/gc_globals.hpp): `UseEpsilonGC` remains defined as experimental in main source.
5. [OpenJDK HotSpot source — gcConfig.cpp](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/gcConfig.cpp): inclusion of the Epsilon collector depends on build configuration.
6. [Java SE 11 — HotSpotDiagnosticMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): reading diagnostic VM options.
7. [Java SE 11 — ThreadMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): per-thread allocated bytes and limitations.
8. [Java SE 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap used/committed snapshots.
9. [Java SE 11 — RuntimeMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/RuntimeMXBean.html): runtime input arguments.
10. [Java SE 11 — Flight Recorder](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/module-summary.html): recording/profiling API.
11. [OpenJDK JMH](https://github.com/openjdk/jmh): repeatable microbenchmarks and GC profiler.
12. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): updates to current flags/JDK components.

**Conclusion:** On a **HotSpot build supporting Epsilon**, the right way to enable it for Java 11 and modern JDK releases still supporting the flag is `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`, paired with `-Xms/-Xmx` to **cap heap exhaustion risks** inside a dedicated test process. Verify via **startup `Using Epsilon`** and `PrintFlagsFinal`/`HotSpotDiagnosticMXBean`; never rely on "0 GCs". Epsilon only allocates and **does not reclaim heap**, so workloads must be bounded; running out of heap can **terminate the JVM immediately**. Measure allocated bytes via counters/harnesses, use JFR/logs for diagnostics, document vendor/JDK, and never treat experimental JDK results as production performance guarantees.