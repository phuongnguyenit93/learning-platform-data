# Distinguishing `OutOfMemoryError` from OS Termination of a Java Process Due to Out-of-Memory

**Topic:** Container Memory — Java 10 and later.

In a Java service running inside Docker or Kubernetes, the phrase "the app ran out of memory (OOM)" can refer to **two completely different mechanisms**:

1. **`java.lang.OutOfMemoryError` (Java OOME):** The JVM or a library throws a **Java `Error`** when a resource allocation request cannot be fulfilled. Usually a stack trace and message such as `Java heap space`, `Metaspace`, `Direct buffer memory`, or `unable to create native thread` may appear. Depending on the situation, code might catch the Error; the JVM may continue or exit per its own policy.
2. **Process terminated by the operating system (kernel/cgroup OOM kill):** The Linux kernel selects the process as a victim when out of memory under system or cgroup policy. The kernel sends **`SIGKILL`**, destroying the process **outside Java's exception mechanism**. The JVM has no chance to catch `OutOfMemoryError`, run `finally`/shutdown hooks, or automatically produce a Java heap dump from that `SIGKILL` event itself.

**Key identification point:** In Kubernetes, a container with termination status `reason: OOMKilled` is the OS/runtime signal that it was OOM-killed. **Exit code 137** is typically `128 + 9` (signal 9 = `SIGKILL`), yet **137 alone does not prove `OOMKilled`**: an operator or another tool could also send `SIGKILL`. Conversely, a Java `OutOfMemoryError` is **not required** to be accompanied by `OOMKilled` status or exit code 137.

This lesson explains the mechanisms, diagnostic signals, effects of `-Xmx`/native memory/cgroups, collecting evidence in Kubernetes, still-supported JVM flags, and building safe budgets. Six sample Java programs were compiled with `javac --release 10` and run in a dedicated test environment on **OpenJDK 21**. The external `SIGKILL` experiment demonstrates only **signal 9 behavior**, **not an actual cgroup OOM kill**; Linux/Kubernetes documentation is used for the kernel side.

## 1. Placing the Two Causes Side by Side

| Question | Java/JVM `OutOfMemoryError` | Kernel/cgroup OOM kill |
| --- | --- | --- |
| Who detects and decides? | JVM/Java runtime or library during allocation | **Linux kernel**, based on memory pressure/cgroup and OOM policy |
| Nature | A `java.lang.OutOfMemoryError` in the `Throwable` hierarchy | **`SIGKILL` signal** terminating the process |
| Java stack trace present? | **Possible**, depending on Error source, JVM/logging | **No Java OOME stack trace produced by `SIGKILL` itself** |
| Does Java `catch (OutOfMemoryError)` run? | Possible, if execution thread and VM have not been forced to exit | **No**; the kernel does not throw a Java exception |
| `finally` and shutdown hooks | Can run per control flow and exit policy | **Do not run on `SIGKILL`** |
| `-XX:+HeapDumpOnOutOfMemoryError` | Can create `.hprof` for **eligible Java heap OOMEs** | **Not automatically triggered solely by `SIGKILL`** |
| Typical exit code | Depends on app, uncaught Error, JVM policy; e.g., 1/3 in test environment | Usually **137** if process received `SIGKILL` per shell/container convention |
| Kubernetes `reason` | Not necessarily `OOMKilled` | May record **`OOMKilled`** when container is kernel OOM-killed |
| Investigation direction | Heap, direct buffers, metaspace, thread/native allocations, GC, heap dump/logs | Cgroup memory usage/events, `OOMKilled` status, RSS/native/page cache, kernel logs |
| Can both happen together? | **Yes** | **Yes** — the same workload can trigger a Java OOME and then get killed |

**Do not use a single field to classify.** A sound conclusion rests on multiple pieces of evidence ordered by time: container status, exit code, pre-death logs, cgroup data, and memory/GC diagnostics.

## 2. What Is a Java `OutOfMemoryError`?

According to Oracle Javadoc, `java.lang.OutOfMemoryError` extends `VirtualMachineError` and is thrown when the JVM cannot allocate an object because it is out of memory and the garbage collector cannot free enough space. Runtimes can also emit `OutOfMemoryError` messages relating to resources/native allocations outside the Java heap.

~~~text
java.lang.Object
  -> java.lang.Throwable
     -> java.lang.Error
        -> java.lang.VirtualMachineError
           -> java.lang.OutOfMemoryError
~~~

Important characteristics:

- **`OutOfMemoryError` is not a checked exception**. Java does not require programmers to declare or catch it.
- The JVM may create an `OutOfMemoryError` without a recorded stack trace or with suppression disabled to reduce allocation needs under memory exhaustion; **do not assume a full stack trace is always present**.
- `catch (OutOfMemoryError e)` is **valid Java syntax**, yet not a safe recovery strategy for every application. The VM may lack resources to log or process business logic consistently.
- An OOME does not automatically mean **a memory leak exists**. It could simply be an undersized heap, an oversized batch, native buffers exceeding limits, too many threads, or capacity planning errors.
- A Java OOME can occur **even when the container still has memory headroom**. For example, `-Xmx32m` with a 128 MiB allocation request on a host with abundant RAM.

### OOME Messages to Distinguish

| Message or situation type | Usually involved scope | How to investigate |
| --- | --- | --- |
| `Java heap space` | Cannot allocate Java object/array within heap limit | Heap usage, `-Xmx`, allocation rate, retention, heap dump |
| `GC overhead limit exceeded` | Excessive GC effort reclaiming very little memory, in supporting collectors | GC logs and live heap, leaks/heap sizing; **do not assume every GC emits this exact message** |
| `Metaspace` | Class metadata / native metaspace | Class/class loader counts, loader leaks, `MaxMetaspaceSize` if set |
| Direct buffer memory, or `Cannot reserve ... direct buffer memory` | Direct buffer / off-heap `ByteBuffer` limit | `MaxDirectMemorySize`, buffer count/lifetime, native memory |
| `unable to create native thread` / similar message | OS thread creation, native stacks, process/thread limits, or OS resources | Thread count, thread stack, cgroup pids, `ulimit`, native memory |
| `Requested array size exceeds VM limit` | Exceeds size limit of a single Java array | Reduce data chunk size; not synonymous with container memory limit |

**Do not infer every OOME belongs to the Java heap.** Native thread errors may require checking `pids.max`/OS thread limits, not just `-Xmx`. With direct memory, an application can still have Java heap available and yet hit `OutOfMemoryError`.

## 3. Linux/Cgroup OOM Kill Mechanism Is Completely Different

Linux manages memory across processes, anonymous pages, file-backed pages, page cache, and kernel resources. Inside a container, a **memory cgroup** can enforce a cap on the total memory of a process group, whereas the Java heap is only **one part** of the JVM's usage.

With **cgroups v2**, typical files:

| File | Meaning | Key point |
| --- | --- | --- |
| `memory.max` | Hard memory limit (or `max` if unlimited) | When reached and reclaim cannot reduce usage, the **OOM killer may be triggered** |
| `memory.current` | Memory currently charged to the cgroup | Not just the Java heap |
| `memory.peak` | Peak memory usage recorded, if supported by kernel | Useful for catching spikes missed by metric sampling |
| `memory.events` | Event counters, hierarchical | `oom` and `oom_kill` have different meanings |
| `memory.events.local` | Event counters for the current cgroup | Useful when avoiding summing the entire subtree |
| `memory.stat` | Breakdown of anon/file/kernel... | Helps distinguish consumption sources |
| `memory.swap.max` | Swap limit for the cgroup on supporting systems | Not identical to the RAM hard limit |

**`memory.events` is not a boolean**. For instance, `oom_kill 2` is the **number of times processes in the cgroup were terminated by the OOM killer**; it does not mean the currently live pod was just killed twice, nor does it point directly to a Java allocation. Counters may be hierarchical; also check `memory.events.local` when investigating a specific cgroup.

**`oom` differs from `oom_kill`:** the `oom` counter records allocation conditions hitting the limit/potential failure; `oom_kill` records processes actually killed by the OOM killer. Do not treat the two counters as synonymous.

~~~text
Linux cgroup with memory.max = 512 MiB
                      |
JVM heap + non-heap + direct buffers + native memory
 + thread stacks + file cache charged to cgroup
                      |
               Exceeds limit?
                  /       \
                No        Yes
                 |         |
          Keep running   Kernel attempts reclaim
                           |
                    Insufficient to reduce usage
                           |
                    OOM killer selects victim
                           |
                       SIGKILL (9)
                           |
               Process vanishes, no Java
               catch/finally to handle it
~~~

This is a **general mechanism model**, not a claim that Linux kills the exact microsecond a single write crosses `memory.max`. Per Kubernetes documentation, memory limits are enforced **reactively** under memory pressure; the kernel can reclaim before killing, and brief temporary excursions can occur.

### Node-Wide OOM and Cgroup OOM

- **Cgroup OOM:** a cgroup under a hard memory limit can trigger the OOM killer; victims belong to the cgroup scope per kernel rules.
- **System-wide OOM:** the entire node runs out of memory; the kernel selects processes based on factors such as consumption and `oom_score_adj`.
- **Kubernetes Evicted:** `kubelet` can also evict pods due to node memory pressure, distinct from a container reported `OOMKilled` due to a kernel kill.

**Do not lump every disappearing pod into "exceeded container memory limit".** Read the actual `reason` and events; `OOMKilled` alone does not tell you the whole root cause (container quota vs. node pressure, memory source, spike timing).

## 4. Why Is `-Xmx` Not the Container's Memory Limit?

A JVM uses memory outside the Java heap:

~~~text
Container memory limit: 512 MiB
    |
    +-- Java heap (bounded separately by -Xmx)
    +-- Metaspace/class metadata
    +-- Code cache/JIT compiler
    +-- Thread stacks and native runtime
    +-- Direct ByteBuffer / off-heap allocations
    +-- JVM native allocations / JNI libraries
    +-- Memory mappings / charged kernel/file cache resources
    +-- Sidecar processes if sharing the memory cgroup
~~~

**`-Xmx384m` does not mean "the process always uses at most 384 MiB".** It controls the **maximum Java heap limit**. The JVM still needs other memory; the container can be kernel-killed before the Java heap reaches `-Xmx` if non-heap/native/cache push total memory past the hard limit.

Conversely, setting `-Xmx32m` low can cause a Java object allocation to throw `OutOfMemoryError` **even when the container limit is 512 MiB and the cgroup still has room**.

### A Budget Example

| Item | Hypothetical value |
| --- | ---: |
| Container hard memory limit | 512 MiB |
| `-Xmx` | 384 MiB |
| Difference on paper | 128 MiB |
| Metaspace, code cache, thread stacks, direct/native, page cache... | **Must measure** |
| "128 MiB is definitely enough for every app" | **Cannot conclude** |

The difference `512 - 384 = 128 MiB` is **theoretical remaining budget before other components**, not memory headroom guaranteed by the kernel at all times. An application using many native threads or direct buffers may need substantially more. Measure **peak** alongside GC/native/container metrics and size margins based on workload.

### `Runtime.maxMemory()` Does Not Measure Container Limit

The `Runtime` APIs:

- `Runtime.getRuntime().maxMemory()`: maximum memory the JVM will attempt to allocate for the **Java heap**.
- `Runtime.getRuntime().totalMemory()`: total heap memory currently allocated/committed by the JVM per API contract.
- `Runtime.getRuntime().freeMemory()`: free space inside already-allocated/committed heap.
- They are **not** ways to read `memory.max` or total RSS/container working set.

When heap/non-heap details are needed, use `MemoryMXBean`, GC metrics, JFR, and Native Memory Tracking as appropriate; when diagnosing kernel OOMKill, read **cgroup/container status**.

## 5. Runnable Program 1 — Java Heap OOME Can Still Be Caught

Create file **`HeapOomeCaughtDemo.java`**:

~~~java
public class HeapOomeCaughtDemo {
    public static void main(String[] args) {
        System.out.println("main-started=true");
        try {
            byte[] bytes = new byte[128 * 1024 * 1024];
            System.out.println("allocated=" + bytes.length);
        } catch (OutOfMemoryError error) {
            System.out.println("caught-java-error=true");
            System.out.println("heap-space-message=" +
                    "Java heap space".equals(error.getMessage()));
        }
        System.out.println("after-catch=true");
    }
}
~~~

**Compile with Java 10 API:**

~~~bash
javac --release 10 HeapOomeCaughtDemo.java
~~~

**Run in a test JVM process with a 32 MiB heap:**

~~~bash
java -Xmx32m HeapOomeCaughtDemo
~~~

**Stdout verified on OpenJDK 21:**

~~~text
main-started=true
caught-java-error=true
heap-space-message=true
after-catch=true
~~~

**Explanation:**

1. The program attempts to allocate a **128 MiB** array in a Java heap capped at **32 MiB**.
2. The JVM throws `OutOfMemoryError` with `Java heap space`.
3. The `catch` block catches the Java `Error`; code after `catch` continues running because this example sets no forced-exit JVM policy.
4. **There is no evidence of kernel OOM killer** from this experiment. This is a **JVM heap** limit, not a Docker/Kubernetes memory limit test.
5. Catching successfully **does not mean a production application always recovers safely** from any OOME. This is an isolated-process demo with a predictable allocation error.

**Important:** Do not put a 128 MiB array allocation into a real service to "test OOM"; run only in a controlled test environment with a small heap.

### Distinguishing Java OOME and Exit Code

In the example above, because the error is caught and `main` finishes normally, the JVM can return **exit code 0**. An uncaught OOME usually fails the main thread and the process may exit non-zero, though final behavior depends on non-daemon threads or JVM policies. **Do not use exit code 0 alone to claim an `OutOfMemoryError` never occurred.**

## 6. Runnable Program 2 — Direct Memory OOME Even While Heap Has Space

An **off-heap direct buffer** allocation failure can trigger its own OOME without the heap being exhausted. Create file **`DirectMemoryOomeDemo.java`**:

~~~java
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public class DirectMemoryOomeDemo {
    public static void main(String[] args) {
        List<ByteBuffer> keepAlive = new ArrayList<>();
        boolean caught = false;

        try {
            for (int i = 0; i < 3; i++) {
                keepAlive.add(
                        ByteBuffer.allocateDirect(8 * 1024 * 1024));
            }
        } catch (OutOfMemoryError error) {
            caught = true;
            System.out.println("direct-error-type=" +
                    error.getClass().getSimpleName());
        }

        System.out.println("direct-oom-caught=" + caught);
        System.out.println("buffers-kept=" + keepAlive.size());
        System.out.println("heap-still-allocatable=" +
                (new byte[1024]).length);
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 DirectMemoryOomeDemo.java
java -Xmx64m -XX:MaxDirectMemorySize=16m DirectMemoryOomeDemo
~~~

**Stdout verified with OpenJDK 21:**

~~~text
direct-error-type=OutOfMemoryError
direct-oom-caught=true
buffers-kept=2
heap-still-allocatable=1024
~~~

Three 8 MiB buffer requests exceed the 16 MiB direct-buffer memory limit because the first two buffers remain held in the `List`. On the tested runtime, the JVM threw `OutOfMemoryError` on the third allocation; code caught the error and still allocated a 1 KiB Java array.

**Two key lessons:**

- **Sufficient Java heap** does not prove all native/direct memory regions are sufficient.
- The `MaxDirectMemorySize` limit **differs from** `-Xmx` and **differs from** the cgroup hard memory limit. Directly adjusting one limit can shift the error mode without solving total memory pressure.

Do not intentionally set an ultra-low `MaxDirectMemorySize` in production just to "prevent OOMKilled" without understanding your libraries' direct I/O needs. Networking frameworks can require substantial direct buffers and have their own pool policies.

## 7. Runnable Program 3 — Reading `Runtime` in the Right Scope

Save **`MemoryScopeDemo.java`**:

~~~java
public class MemoryScopeDemo {
    static final long MIB = 1024L * 1024L;

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long max = runtime.maxMemory();
        long committed = runtime.totalMemory();
        long free = runtime.freeMemory();

        System.out.println("heap-max-mib=" + max / MIB);
        System.out.println("heap-committed-not-above-max=" +
                (committed <= max));
        System.out.println("heap-free-not-above-committed=" +
                (free <= committed));
        System.out.println("heap-used-not-negative=" +
                (committed - free >= 0));
        System.out.println("this-is-container-limit=false");
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 MemoryScopeDemo.java
java -Xmx64m MemoryScopeDemo
~~~

**Stdout on OpenJDK 21 in the experiment:**

~~~text
heap-max-mib=64
heap-committed-not-above-max=true
heap-free-not-above-committed=true
heap-used-not-negative=true
this-is-container-limit=false
~~~

The output illustrates the **JVM heap limit** with `-Xmx64m` and the relationships among heap values. `heap-max-mib` can undergo runtime alignment/ergonomics; in the test it equaled 64. **The `this-is-container-limit=false` line is an explicit program message**, not cgroup auto-detection. It reminds you that `Runtime.maxMemory()` is not the Linux cgroup hard limit.

To inspect container limits on Linux, read **cgroups** or container orchestration tools; do not use `Runtime.maxMemory()` and mistake it for `memory.max`.

## 8. OOME Can Make the JVM Exit Voluntarily via Configuration Flags

A normal Java `OutOfMemoryError` is still an `Error` in Java control flow, yet the JVM provides **optional policies**.

### `-XX:+ExitOnOutOfMemoryError`

~~~bash
java -Xmx32m -XX:+ExitOnOutOfMemoryError HeapOomeCaughtDemo
~~~

When HotSpot hits an OOME covered by this flag, the JVM **voluntarily exits**; the program does not proceed to `after-catch=true` as it did with `-Xmx32m` alone. In the OpenJDK 21 test, the command exited with **exit code 3**, printing:

~~~text
main-started=true
Terminating due to java.lang.OutOfMemoryError: Java heap space
~~~

and **without `after-catch=true`**.

Do not treat exit code 3 as a portable rule across all JDKs; it is simply the number observed in one specific test. **A JVM exiting on OOME via this flag is not kernel `SIGKILL`**.

### `-XX:+HeapDumpOnOutOfMemoryError`

~~~bash
java -Xmx32m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=./dumps HeapOomeCaughtDemo
~~~

When triggered by a **supported Java heap exhaustion**, HotSpot writes an `.hprof` heap dump to the configured path. In a test without `ExitOnOutOfMemoryError`, the heap dump can be generated as soon as the OOME occurs, **even if code subsequently catches the Error**.

In an OpenJDK 21 test with a program producing an uncaught Java heap OOME, the `.hprof` file was created successfully (about 3.5 MB on a tiny workload). **Do not promise every `OutOfMemoryError` creates a heap dump**: per Oracle `java` documentation, `HeapDumpOnOutOfMemoryError` applies to **JVM-generated Java heap exhaustion**, not every native-thread error or an OOME manually thrown by Java code.

**Do not rely on `HeapDumpOnOutOfMemoryError` as the sole tool to catch `OOMKilled`.** When the kernel sends `SIGKILL`, the JVM is not notified with a Java OOME and **cannot run heap-dump hooks just from that signal**.

### `-XX:+CrashOnOutOfMemoryError` and `-XX:OnOutOfMemoryError`

These options belong to the group handling JVM-detected OOMEs, each with **specific effects and limitations**. `OnOutOfMemoryError` can execute a command on **JVM-generated Java heap OOME**; it does not automatically apply to all native/thread resource exhaustion. `CrashOnOutOfMemoryError` turns certain situations into a VM fatal error and can produce crash diagnostics.

**Do not enable crash or arbitrary command flags in production merely hoping to avoid `OOMKilled`**, without evaluating requirements, execution permissions, security risks, and recovery time impact.

## 9. Runnable Program 4 — Reading Evidence Instead of Guessing from Exit Code

A small utility can model classification **based on multiple pieces of evidence**, without automatically equating exit 137 to OOMKill.

Create **`OomEvidenceDemo.java`**:

~~~java
public class OomEvidenceDemo {
    static String diagnose(String reason, int exitCode,
                           boolean javaOomeSeen) {
        if ("OOMKilled".equals(reason)) {
            return "container-reported-oomkill";
        }
        if (javaOomeSeen) {
            return "java-oome-observed";
        }
        if (exitCode == 137) {
            return "sigkill-like-not-proof-of-oom";
        }
        return "insufficient-evidence";
    }

    public static void main(String[] args) {
        System.out.println("k8s-oom=" +
                diagnose("OOMKilled", 137, false));
        System.out.println("only-137=" +
                diagnose("Error", 137, false));
        System.out.println("java-stacktrace=" +
                diagnose("Error", 1, true));
        System.out.println("only-exit-one=" +
                diagnose("", 1, false));
    }
}
~~~

Commands:

~~~bash
javac --release 10 OomEvidenceDemo.java
java OomEvidenceDemo
~~~

**Verified stdout:**

~~~text
k8s-oom=container-reported-oomkill
only-137=sigkill-like-not-proof-of-oom
java-stacktrace=java-oome-observed
only-exit-one=insufficient-evidence
~~~

The `diagnose` method is only an **explanatory model** over supplied evidence; it does not query Kubernetes and **is insufficient as a complete incident response algorithm**.

Specifically:

- `reason="OOMKilled"` is the orchestrator signal reporting the container was OOM-killed; check the exact container name, restart instance, and timestamp.
- `exitCode==137` without a reason/host event only says this is a **code commonly associated with `SIGKILL`**, insufficient to confirm memory as the cause.
- `javaOomeSeen=true` confirms a **Java OOME was observed in logs**; it does not rule out a subsequent external kill.
- `exitCode==1` alone could be an uncaught exception, validation failure, or many other errors, not exclusively OOME.

### Do Not Merge Events Out of Order

A process might record:

~~~text
12:00:01 java.lang.OutOfMemoryError: Java heap space
12:00:02 app handler logs or container keeps running
12:00:05 container memory usage continues climbing
12:00:06 Kubernetes reports OOMKilled, exit 137
~~~

This is a **hypothetical timeline**, not a test log. Here **both events could have occurred**, and reading only the last line or only the first line leads to an incomplete conclusion.

## 10. Runnable Program 5 — Non-Heap Budgeting Is Not "Set `Xmx` Equal to Limit"

File **`MemoryBudgetDemo.java`**:

~~~java
public class MemoryBudgetDemo {
    static long mib(long n) {
        return n * 1024 * 1024;
    }

    static long headroomMiB(long containerMiB, long xmxMiB) {
        if (containerMiB <= 0 || xmxMiB <= 0
                || xmxMiB > containerMiB) {
            throw new IllegalArgumentException();
        }
        return containerMiB - xmxMiB;
    }

    public static void main(String[] args) {
        System.out.println("container-mib=512");
        System.out.println("xmx-mib=384");
        System.out.println("nonheap-budget-mib=" +
                headroomMiB(512, 384));
        System.out.println("buffer-risk-if-no-headroom=" +
                (headroomMiB(512, 500) < 64));
        System.out.println("mib-512-bytes=" + mib(512));
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 MemoryBudgetDemo.java
java MemoryBudgetDemo
~~~

**Verified stdout:**

~~~text
container-mib=512
xmx-mib=384
nonheap-budget-mib=128
buffer-risk-if-no-headroom=true
mib-512-bytes=536870912
~~~

This is a **hypothetical arithmetic calculation**, not memory measured by the kernel. It shows that `-Xmx500m` in a `512MiB` container leaves only **12 MiB** on paper for everything else, a very risky configuration. Do not automatically conclude "`-Xmx384m` is always safe" just because 128 MiB remain; Java memory overhead must be measured.

Note that **MiB** (`1 MiB = 1,048,576 bytes`) differs from decimal **MB**. Kubernetes resource syntax normally uses `Mi`, `Gi`; keep units distinct when budgeting.

## 11. Runnable Program 6 — `SIGKILL` Does Not Run Java `finally`

This experiment shows **external process termination outside the JVM** differs from Java `OutOfMemoryError`, yet **creates no kernel/cgroup memory pressure** and **does not simulate the cause of an OOMKill**.

Create file **`SigkillWitnessDemo.java`**:

~~~java
public class SigkillWitnessDemo {
    public static void main(String[] args) throws Exception {
        System.out.println("started=true");
        System.out.flush();

        try {
            Thread.sleep(30000);
        } finally {
            System.out.println("finally-ran=true");
        }
    }
}
~~~

Compile:

~~~bash
javac --release 10 SigkillWitnessDemo.java
~~~

Only in a **Linux terminal with GNU coreutils `timeout`**, run on a **dedicated test process**:

~~~bash
timeout -s KILL 1s java SigkillWitnessDemo
echo $?
~~~

**Tested on Linux with OpenJDK 21:** the process printed `started=true`, then received `SIGKILL`; `finally-ran=true` did not appear. The shell reported **exit code 137** per the `128 + SIGKILL(9)` convention. Shells may also print `Killed`, with formatting varying by shell.

**Scope warnings:**

- This command **intentionally kills a test process** after one second; never run it against a real service PID.
- It **causes no memory shortage**, does not increment `memory.events: oom_kill`, and **does not prove a pod was OOMKilled**.
- It only demonstrates that **`SIGKILL`** prevents the JVM from executing `finally` or normal shutdown logic.
- `timeout -s KILL` is an external utility outside Java, not a Java 10 API and not available with the same syntax on Windows.
- Do not test kernel OOM by allocating memory up to the limit on shared hosts/containers; doing so can disrupt other workloads.

**Takeaway:** `exit 137` fits a process killed by `SIGKILL`, yet the cause could be kernel OOM, `kill -9`, a timeout utility, or another controller. To establish **OOM**, independent evidence is required.

## 12. Gathering Evidence in Kubernetes

When a pod restarts unexpectedly, investigate the **specific container** and the **specific termination**.

### Step 1 — Read Pod/Container Status

~~~bash
kubectl describe pod my-pod -n my-namespace
~~~

Look for the **Containers** section, `Last State`, `Reason`, `Exit Code`, `Restart Count`, and events.

Illustrative example:

~~~text
Last State:
  Terminated:
    Reason: OOMKilled
    Exit Code: 137
Restart Count: 3
~~~

This is a **status structure example**, not output from an accessed cluster. If `Reason: OOMKilled` appears, the orchestrator reports a container was OOM-killed; **do not look at `RestartCount` alone and assume all three restarts shared the same cause**.

You can query fields via JSONPath (while the pod and `containerStatuses` remain in the API):

~~~bash
kubectl get pod my-pod -n my-namespace -o jsonpath='{range .status.containerStatuses[*]}{.name}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" restarts="}{.restartCount}{"\n"}{end}'
~~~

**Note:** `lastState.terminated` may be absent if the container has never restarted; values depend on the pod retained by Kubernetes. If the pod was deleted and recreated with a new name, check historical events/logs in monitoring tools.

### Step 2 — Read Container Logs **Before Restart**

~~~bash
kubectl logs my-pod -n my-namespace -c my-container --previous
~~~

If a Java `OutOfMemoryError` stack trace appears, that is evidence a Java Error was logged; if logs stop abruptly and the container was `OOMKilled`, that matches an external kill. However:

- **Absence of `OutOfMemoryError` in logs does not prove the heap was never exhausted**. Logs may not have flushed before `SIGKILL`.
- **Absence of a heap dump does not prove there was no memory pressure**. Kernel `SIGKILL` is not a Java heap OOME hook.
- `--previous` usually reads logs of the **previous container instance** before restart; across multiple restarts, complete history is not guaranteed.
- Read the right container name; in a multi-container pod, only a **sidecar** may have been killed rather than the main JVM.

### Step 3 — Observe Actual Memory Limits/Requests

~~~bash
kubectl describe pod my-pod -n my-namespace
kubectl top pod my-pod -n my-namespace --containers
~~~

Kubernetes **memory request** serves resource scheduling; **memory limit** is the hard limit enforced by Linux cgroups. `kubectl top` reports sampled metrics; **it does not substitute for memory peak** when a brief spike triggers a kill.

**An `OOMKilled` pod can show a low-looking average memory graph** if a spike happened between two metric samples. Use `memory.peak`, high-resolution telemetry, and container runtime/kernel events when available.

### Step 4 — Distinguish `Evicted`

In `kubectl describe pod`, a pod `Evicted` due to node memory pressure is **removed by `kubelet`**; that differs from a container with `Last State: OOMKilled` where the kernel killed a process. Both disrupt service, yet root cause, QoS, and resource policies differ.

**Never write a runbook saying "if exit 137, increase `-Xmx`".** If the issue is a kernel memory limit, increasing heap can make things **worse**.

## 13. Gathering Evidence in Linux cgroups v2

In a **Linux container with cgroups v2 mounted** at the typical `/sys/fs/cgroup` path, you can read:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.events.local
cat /sys/fs/cgroup/memory.stat
~~~

**Not every file exists** on every kernel/cgroup mount; in particular, `memory.peak` depends on kernel version. Mount paths may differ across container runtimes; verify via the current mount/cgroup namespace before concluding a missing file means no limit.

For example, `memory.max` may be:

~~~text
536870912
~~~

Meaning a limit around **512 MiB**. If the file contains:

~~~text
max
~~~

then **no `memory.max` hard limit is enforced at the inspected cgroup level**; parent cgroup limits or host memory scarcity can still apply. Do not assume `max` means zero constraints anywhere.

For example, `memory.events` may contain:

~~~text
low 0
high 10
max 4
oom 2
oom_kill 1
oom_group_kill 0
~~~

**This is hypothetical data.** `oom_kill 1` is evidence that an OOM kill was recorded by the kernel within the cgroup scope (per hierarchical/local rules), yet **does not by itself identify which process** or exact time without time-series metrics. Compare counters **before/after the incident** or use monitoring telemetry.

### Cgroups v1

Older systems may use cgroups v1 with files such as:

~~~text
memory.limit_in_bytes
memory.usage_in_bytes
memory.failcnt
memory.oom_control
~~~

Full paths and mount layouts depend on the environment. `memory.failcnt` counts limit events, **not the number of OOMKilled processes**. When running cgroups v1, do not expect v2 `memory.events` and conclude the container lacks OOM telemetry.

**Still-important historical milestone:** Java 10 HotSpot improved Linux container resource awareness; cgroups v2 support arrived in later JDKs and was backported into certain update lines. For current apps, check **JDK build and cgroup mode**, rather than assuming early Java 10 reads cgroups v2 properly.

## 14. JVM Tools Still Useful Today

| Tool / flag | When to use? | Cannot conclude |
| --- | --- | --- |
| `-Xmx<size>` | Sets maximum **Java heap** | Does not set total process/container memory |
| `-XX:MaxRAMPercentage=<percent>` | Configures ergonomic heap from JVM-detected memory | Does not limit total native memory |
| `-XX:+UseContainerSupport` | Container awareness in **Linux HotSpot** | Not a flag behaving identically across all OSes |
| `-XshowSettings:system` | View host/container limits on supporting Linux JVMs | Not evidence of heap OOME or kernel kill by itself |
| `-Xlog:os+container=info` / `trace` | Debug cgroup/limit detection | Trace adds overhead and output varies by JDK |
| `-XX:+HeapDumpOnOutOfMemoryError` | Eligible Java **heap** OOMEs | Does not produce heap dump on kernel `SIGKILL` |
| `-XX:HeapDumpPath=<path>` | Controls dump file location | Does not guarantee dump succeeds without disk/space |
| `-XX:+ExitOnOutOfMemoryError` | JVM policy to exit on OOME | Not identical to `OOMKilled`/`SIGKILL` |
| `-XX:NativeMemoryTracking=summary` | Tracks native allocation groups managed by HotSpot NMT | Does not cover all native memory of every library |
| `jcmd <pid> VM.native_memory summary` | Inspect NMT on live process when NMT is enabled | Cannot attach to a process already killed by `SIGKILL` |
| `-Xlog:gc*` | Analyze GC/heap pressure when logging is enabled | Does not explain all native/cgroup kills |
| `jcmd <pid> GC.heap_dump <file>` | Proactively capture heap dump if VM is alive and permitted | Incurs overhead and requires space; unusable post-kill |
| Container `memory.current`/`peak`/`events` | Observe cgroup memory and OOM activity | Does not replace Java heap analysis |
| Kubernetes `lastState.terminated.reason` | Determine runtime-reported container termination reason | Does not identify the object/library causing memory growth |

### An Appropriate Way to Set Heap

Hypothetical example with resource limit `512Mi` and heap budget policy `60%`:

~~~bash
java -XX:MaxRAMPercentage=60 -jar app.jar
~~~

HotSpot JVM on Linux, when detecting the container limit, will tend to calculate max heap at that percentage, subject to JVM ergonomics/small-heap rules. **Do not assume max heap equals exactly 307.2 MiB on every JDK**; verify via flags/runtime. Or set explicitly:

~~~bash
java -Xmx384m -jar app.jar
~~~

In either case, **off-heap memory must still be budgeted** and can vary greatly by service.

### Native Memory Tracking

NMT can be enabled (weighing overhead):

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

While the process is alive, an operator with attach permissions can run:

~~~bash
jcmd 12345 VM.native_memory summary
~~~

This example uses PID **12345**, which must be replaced with the real PID. NMT helps locate memory groups tracked by HotSpot; it **is not an exact ledger of all memory charged to the cgroup by the kernel**, and cannot be collected from a JVM already terminated by `SIGKILL`. When heap looks small while container memory is high, NMT and `memory.stat` are **complementary**, not interchangeable.

## 15. Why Might a Heap Dump Be Missing When Kubernetes Reports `OOMKilled`?

Flow:

~~~text
JVM launched with -XX:+HeapDumpOnOutOfMemoryError
                  |
           Java heap OOME?
              /       \
            Yes        No
             |          |
      HotSpot may       |
      write .hprof per  |
      support rules     |
             |          |
             +----------+
                  |
       Kernel cgroup OOM killer sends SIGKILL?
                  |
                 Yes
                  |
         Process halts immediately
         Java heap-dump hook does NOT run
         just because SIGKILL occurred
~~~

Point to emphasize: **a missing heap dump after `OOMKilled` is completely normal**, because the fatal event came from the kernel rather than a JVM OOME. If a **Java heap OOME** happened prior to `SIGKILL`, a dump **may** already have been written; thus never claim "`OOMKilled` never produces a heap dump". Both mechanisms can occur in the same event sequence.

### The Dump Directory Can Be Part of the Problem

Heap dumps can be huge and contain sensitive data. Inside a container:

- **Write permissions** are required at `HeapDumpPath`.
- If the dump path sits on a filesystem/`tmpfs` charged to the memory cgroup, writing a dump can **increase memory pressure**.
- If dumping to ephemeral disk, check **ephemeral storage quota** so dumps do not fill the node.
- Enforce retention limits and access controls. `.hprof` files can contain strings, secrets, or customer data from the heap.
- If post-mortem analysis is needed, **export the heap dump out of the container** or use controlled persistent storage before the pod is replaced.

Do not enable unbounded heap dumps in production without a security and capacity plan.

## 16. Decision Tree When a Java Pod Restarts Unexpectedly

~~~text
Pod/container restarted or process vanished
                     |
                     v
      Check lastState.terminated.reason
                    |
       +------------+---------------+
       |                            |
    OOMKilled                     Other / unclear
       |                            |
       v                            v
  Investigate kernel:          Check exit code,
  cgroup memory.max,           events, and logs.
  memory.events oom_kill,      Java OOME present?
  node logs, native/RSS             |
       |                        +---+---+
       |                        |       |
       |                       Yes      No
       |                        |       |
       v                        v       v
  Analyze total           Heap/direct/  SIGKILL or
  cgroup memory.          meta/thread   eviction/
  Do not raise Xmx        diagnostics.  shutdown?
  reflexively.                          Need more evidence.
~~~

**If `reason=OOMKilled`:** check container memory limit, memory usage/peak, memory events, JVM native components, direct buffers, and page cache. Java heap OOME logs may be completely absent.

**If logs show `OutOfMemoryError: Java heap space` without `OOMKilled`:** check `-Xmx`, heap dump, GC logs, retention/leak, batch size. Raising the container limit **does not automatically raise an explicitly set `-Xmx`**; also review JVM container-aware defaults.

**If exit 137 with empty/other reason:** check for `kill -9`, operator timeout, orchestration commands, host OOM, cgroup events, and node logs. Do not label "OOMKilled" solely from 137.

**If `reason=Evicted`:** investigate pod/node eviction pressure, QoS/requests, and `kubelet` events; this is not the same state as `OOMKilled`.

**If multiple signals appear together:** build an accurate timeline to see which happened first. A Java OOME **could** have happened before the kernel kill; do not force choosing one when evidence supports both.

## 17. Common Misguided Fixes

| Situation | Grounded handling | Mistake to avoid |
| --- | --- | --- |
| Java heap OOME, container still has headroom | Analyze heap dump/GC, retention, sizing, batch/queue | Raising container limit while forgetting `-Xmx` |
| Direct buffer OOME | Analyze `MaxDirectMemorySize`, buffer pools, lifecycle, off-heap | Raising `-Xmx` reflexively |
| Metaspace OOME | Analyze class loader count, class metadata, leaks; proper flags | Analyzing only the Java object heap |
| Native thread OOME | Thread counts, stack size, pids/`ulimit`, native memory | Treating every thread failure as a Java heap leak |
| Kubernetes `OOMKilled`, heap not full | Investigate total cgroup memory, native/direct/threads, cache | Claiming JVM reported wrong because heap hadn't hit max |
| `OOMKilled`, `-Xmx` near limit | Lower heap ratio or raise limit with evidence; measure native overhead | Setting `-Xmx` to 100% of limit |
| Exit 137 without `OOMKilled` | Find `SIGKILL` source, node/kube events | Calling it a guaranteed OOM kill |
| Logs show OOME then process exits 137 | Read timeline/logs and kernel events | Assuming only one cause |
| `HeapDumpOnOutOfMemoryError` enabled but no dump | Check OOME scope vs. `SIGKILL`, permissions/path/disk | Claiming there was no memory pressure |
| Heapdump/GC logs look normal before kill | Check direct/native, page cache, cgroup accounting, and peak | Concluding "no memory issue" |
| Continuous CPU/memory autoscaling | Track resource limits and sizing, build reliable baselines | Using sparse metric sampling as sole proof |
| Pod `Evicted` | Investigate `kubelet` memory pressure and QoS | Mislabeling as `OOMKilled` |
| Multi-process container | Identify which process the kernel killed, PID1/supervisor behavior | Assuming every OOM event comes from the JVM |
| OOME caught and logged while app keeps running | Review fail-fast/restart policy and state consistency | Treating caught OOME as reliable recovery |

### If You Need to Raise `-Xmx`, Check Both Limits

Suppose container memory limit is 512 MiB and `-Xmx384m`. Raising `-Xmx` to 480 MiB might reduce one form of Java heap OOME yet leave too little space for non-heap and raise **cgroup `OOMKilled`** risk. Conversely, lowering `-Xmx` too far can increase GC pressure and Java heap OOME even when the container is not full.

**Good practice:** identify the cause, measure peak heap/nonheap/native/container, test multiple configurations on an equivalent workload, then select heap and hard limits with clear margins. No `-Xmx / containerLimit` ratio fits every Java service.

## 18. Checking Logging and JVM Startup Policies

An **illustrative** configuration for a service wanting GC logs and heap dumps on Java heap OOME:

~~~bash
java -Xmx384m -Xlog:gc*:file=gc.log:time,level,tags -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=./dumps -jar app.jar
~~~

**Do not copy verbatim into production without checking path, rotation/retention, storage space, and security.** GC logging helps identify heap exhaustion/GC pressure, while container metrics identify total memory seen by the kernel. Both are needed to tell the two error sources apart.

When automatic dumps are needed, remember:

- `-XX:+HeapDumpOnOutOfMemoryError` **does not guarantee a dump on `SIGKILL`**.
- Not every OOME is caused by heap exhaustion; native thread/direct memory in particular require different tools.
- Logs may fail to flush before a kill. Use reliable log streaming/collectors.
- On a kernel kill, shutdown hooks **do not run**. Never put mandatory actions such as data commits in a shutdown hook expecting them to execute on an OOM kill.
- With `-XX:+ExitOnOutOfMemoryError`, the JVM exits voluntarily due to OOME and logs/exit codes may differ from normal; separate this from container `OOMKilled` during analysis.

### Related Information Worth Reading

~~~bash
java -XX:+PrintFlagsFinal -version
java -XshowSettings:vm -version
~~~

These commands print JVM details, yet **do not assume the entire flag list is identical across JDKs**. When suspecting the JVM sees the wrong container memory limit on Linux, run `java -XshowSettings:system -version` and `-Xlog:os+container=info` if supported by the runtime. Container detection flags in Linux HotSpot are not necessarily valid on Windows HotSpot.

## 19. QA Checklist for Container Memory Incidents

1. **Identify the exact container** in the pod; do not confuse a sidecar with the main Java process.
2. Record **timestamps and the matching restart instance**; avoid mixing events from different times.
3. Retrieve `lastState.terminated.reason` and `exitCode`; if `OOMKilled`, note that it is the orchestrator's determination.
4. **Do not default exit 137 to `OOMKilled`**; verify the `SIGKILL` source.
5. Retrieve `--previous` logs if available; avoid over-concluding when logs are absent.
6. Search for `java.lang.OutOfMemoryError`, message type, and stack trace if present.
7. Check JVM `-Xmx`, `MaxRAMPercentage`, and `Runtime.maxMemory()`.
8. Check `MaxDirectMemorySize`, metaspace, code cache, threads, and native memory.
9. Check `memory.max`, `memory.current`, `memory.peak`, and `memory.events` for the exact cgroup.
10. Distinguish `oom`, `oom_kill`, and `oom_group_kill` counters.
11. Inspect `memory.stat` for anon/file/kernel; page cache can be charged to the cgroup.
12. Is there a hard limit or only a memory request? Request **is not a hard cap**.
13. Was there node eviction or other pressure? Do not conflate `Evicted` with `OOMKilled`.
14. Check whether a Java heap dump was created and **belongs to the exact OOME instance**.
15. If no dump exists, do not rule out `SIGKILL` or native memory pressure.
16. Check GC logs and NMT (if enabled); NMT does not cover all native allocations.
17. Compute total memory budget with **headroom for non-heap**, never setting `-Xmx` equal to container limit.
18. Check peak memory and p95/p99, avoiding relying solely on coarse metric sampling.
19. If changing `-Xmx` or container limits, re-run controlled workloads rather than trusting a single error-free run.
20. Save JDK build, Linux kernel/cgroup version, and container runtime info for reproducibility.
21. Do not intentionally trigger kernel OOM on production nodes to test runbooks; use isolated environments with safety limits.
22. Once enough evidence is gathered, explicitly record "Java OOME", "kernel/cgroup OOM kill", "other external `SIGKILL`", or "insufficient evidence" instead of a vague "OOM" label.

## 20. Self-Check Questions

1. Is `OutOfMemoryError` a Java `Throwable` or a kernel signal?
2. Can an `OutOfMemoryError: Java heap space` occur before the container touches its memory limit?
3. If a process receives `SIGKILL`, can `catch (OutOfMemoryError)` and `finally` handle it?
4. Is `exitCode=137` enough to prove Kubernetes `OOMKilled`?
5. Does `reason=OOMKilled` differ from `reason=Evicted`?
6. Does `-Xmx` limit the process's total native memory?
7. Can a direct `ByteBuffer` cause `OutOfMemoryError` even when the Java heap has free space?
8. Is `Runtime.maxMemory()` the Java heap max or the cgroup's `memory.max`?
9. Why might `-XX:+HeapDumpOnOutOfMemoryError` fail to produce a file when the process is kernel-killed?
10. Does every `OutOfMemoryError` produce a heap dump when the flag is enabled?
11. Does `-XX:+ExitOnOutOfMemoryError` mean the JVM received Linux `SIGKILL`?
12. What does `memory.events oom_kill` measure, and is it synonymous with `oom`?
13. In cgroups v2, does `memory.max=max` mean there are no memory limits whatsoever?
14. Why is a `512Mi` container with `-Xmx500m` risky?
15. If heap dumps are small and healthy yet the pod is `OOMKilled`, where else should you look?
16. If the JVM logs a heap OOME and then the container exits with `137`, could both events have occurred?
17. Is `kubectl top pod` sufficient to rule out a very brief memory spike?
18. Why does catching OOME in a small test program not mean production recovers safely?
19. Do cgroups v1 and v2 share identical memory event filenames?
20. What does `timeout -s KILL` prove and what does it **not** prove?

**Answers:**

1. `OutOfMemoryError` is a Java `Error`, not a signal.
2. Yes, if the Java heap limit or specific JVM resource is smaller than the container's remaining memory.
3. No; `SIGKILL` terminates the process outside Java control flow and runs no Java cleanup hooks.
4. Not yet. 137 usually indicates `SIGKILL`, which has multiple causes besides OOM.
5. Yes; `OOMKilled` is typically a kernel OOM kill, while `Evicted` is `kubelet` eviction under resource pressure.
6. No. `-Xmx` limits only the Java heap.
7. Yes. Direct memory limits/native allocations are separate from the Java heap.
8. The Java heap limit, not cgroup `memory.max`.
9. A kernel kill does not raise a Java heap OOME to trigger the JVM hook; the JVM loses execution immediately.
10. No. Oracle scopes the mechanism to supported Java heap exhaustion.
11. No. That is a JVM policy to exit on OOME, distinct from kernel `SIGKILL`.
12. `oom_kill` counts processes killed by the OOM killer, while `oom` counts pressure/potential allocation failure events; not synonymous.
13. No. Parent cgroups and node-wide memory pressure can still impose limits.
14. Only 12 MiB theoretically remains for all non-heap/native/file cache, making a cgroup OOM kill likely.
15. Native/direct/metaspace/thread memory, file cache, cgroup stats, kernel logs, and resource limits.
16. Yes. You need a timeline rather than forcing a single choice.
17. No; metric sampling can miss brief peaks.
18. Resources may be severely depleted and service state inconsistent; use fail/restart policies and fix the root cause.
19. No. Interface files differ; identify which cgroups version is active.
20. It proves **external `SIGKILL`** skips `finally` and normally yields exit 137; it does not prove a **memory limit was exceeded** or that the kernel OOM killer fired.

## 21. Still-Applicable Official Sources

- **Oracle Java SE 25 `OutOfMemoryError` — class contract and `VirtualMachineError` relationship:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/OutOfMemoryError.html
- **Oracle Java SE 26 `OutOfMemoryError` — confirmation of current API:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/OutOfMemoryError.html
- **Oracle Java SE 25 `Runtime.maxMemory()/totalMemory()/freeMemory()`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html
- **Oracle JDK 25 `java` command — `-Xmx`, `MaxRAMPercentage`, `HeapDumpOnOutOfMemoryError`, `HeapDumpPath`, `ExitOnOutOfMemoryError`, `NativeMemoryTracking`:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle Java SE 25 Troubleshooting Guide — `OutOfMemoryError`, native memory, heap dumps:** https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshooting-guide.pdf
- **Linux kernel documentation — Control Group v2: `memory.max`, `memory.events`, `oom_kill`, `memory.stat`:** https://docs.kernel.org/admin-guide/cgroup-v2.html
- **Kubernetes documentation — Resource Management for Pods and Containers: requests, limits, and reactive OOM killing:** https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- **Kubernetes documentation — Debug Running Pods:** https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- **Kubernetes documentation — Pod Quality of Service Classes and OOM eviction:** https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/
- **OpenJDK — Container resource detection, Java 10 Linux container support improvements:** https://bugs.openjdk.org/browse/JDK-8146115
- **OpenJDK — Native Memory Tracking (NMT) guide:** https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html

**Remember:** **Java `OutOfMemoryError`** is a **JVM/Java** resource allocation event that can emit a Java stack trace and (for eligible heap OOMEs) a heap dump. **Kernel/cgroup OOM kill** is an **external `SIGKILL`** on the process that runs no Java `catch`/`finally`/shutdown hooks and does not automatically generate a heap dump. In Kubernetes, **`OOMKilled` is stronger evidence than exit 137**; 137 alone is insufficient to identify the cause. **`-Xmx` limits only the Java heap, not total container memory**. Accurate diagnosis requires comparing **Java logs, container reason/exit code, cgroup memory events/peak, JVM heap/non-heap, and timeline**; then adjust the memory budget rather than raising `-Xmx` reflexively.