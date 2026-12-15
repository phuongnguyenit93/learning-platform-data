# Reading G1 Logs When Resource Limits Change — A Java 10 and Modern HotSpot Hands-on Lab

**Parent topic:** Comprehensive Hands-on Project.  
**Focus:** Reading **Unified GC Logging** for the **Garbage-First Garbage Collector (G1)**, correlating log lines with CPU/GC worker counts, heap used/committed/max heap, and memory/CPU limits when Java runs in a container. Learn how to compare two JVM launches under different resource configurations, as well as how to observe a running JVM while container limits change **without falsely inferring that every G1 parameter adjusts automatically**.

**Java 10 context:** G1 has been the default collector in common HotSpot configurations since **JDK 9**, not introduced in Java 10. **JDK 10** improved HotSpot's recognition of **Linux container CPU/memory limits**; the **`-Xlog`** mechanism for Unified JVM Logging has existed since JDK 9. These concepts **still apply on modern JDKs**, though detailed log formatting, G1 algorithms, and container detection continue to evolve. This lesson uses commands and options still supported in **Oracle JDK 25** documentation, avoiding legacy GC logging flags superseded by `-Xlog`.

**Scope of evidence and testing:** The four Java programs in this lesson were compiled with **`javac --release 10`** and run on **Zulu/OpenJDK HotSpot 24.0.2**. The CPU count checks using `-XX:ActiveProcessorCount=1`/`4`, Java heap limits using `-Xmx96m`, G1 GC log observations, and fixture log parsing **were all executed**. The Docker/cgroups/Kubernetes commands demonstrate **real Linux resource limits** and updating limits on a running container; those scenarios **were not executed directly in the Windows environment of this verification run**. Do not treat JVM-flag simulations as proof of cgroup CPU quota throttling or a cgroup OOM kill.

**Learning outcomes:** After this lesson, you will be able to accurately read `GC(n)`, `Pause Young`/`Mixed`/`Full`, `before->after(committed)`, `User/Sys/Real`, and `Parallel Workers`, explain why **a single large GC pause is not sufficient to conclude a leak**, and design a controlled experiment when resource limits change.

---

## 1. Four Kinds of "Limits" Must Be Distinguished

A G1 log is produced inside a **JVM process**, whereas CPU/memory limits are usually enforced by the **kernel/OS** or **container runtime**. Before analyzing a GC line, distinguish:

| Concept | Who decides/enforces it? | Direct effect? |
| --- | --- | --- |
| **Maximum Java heap `-Xmx`** | HotSpot/JVM | Caps the Java heap; does not cap all native memory |
| **CPUs visible to the JVM** | OS/affinity/cgroup, HotSpot container support, or `ActiveProcessorCount` | Ergonomic decisions, including G1 worker configuration |
| **Cgroup CPU quota/period** | Linux kernel and container runtime | Granted CPU time; can **throttle** even if the JVM tries to use many workers |
| **Cgroup memory hard limit** | Linux kernel and container runtime | Total memory charged to the cgroup; can **OOM-kill** the process without a Java `OutOfMemoryError` |

**Not identical:** `-XX:ActiveProcessorCount=1` does **not** make the kernel cap cgroup CPU quota to 1 CPU; it only instructs the JVM to use that number for self-configuration. Likewise, `-Xmx96m` does **not** create a 96 MiB container memory limit. G1 logs report the state of the **Java heap**, not directly total RSS, direct memory, or file cache charged to the cgroup.

### When an Operator Says "Changed the Limits"

You must ask which one changed:

- **Changed Kubernetes/Docker CPU limit:** kernel quota changes; `availableProcessors()` may reflect the new environment according to JVM/OS rules, but **already-initialized pools are not guaranteed to resize immediately**.
- **Changed container memory limit:** changes the **cgroup hard cap**; does not automatically shrink or grow an explicit `-Xmx`.
- **Changed `-Xmx` or `-XX:ActiveProcessorCount` in deployment:** usually means **launching a new JVM** with different JVM flags, not mutating old JVM options through a YAML edit.
- **Changed allocation rate / live set in the app:** workload changes can make G1 exhibit different GC patterns/pauses even when kernel resource limits are unchanged.

**A valid test must record all four parameters**, otherwise it is easy to blame CPU/memory limit changes for a GC shift actually caused by workload changes.

## 2. How Does Modern G1 Collect Memory?

**G1** divides the Java heap into roughly equal-sized **regions** chosen by JVM ergonomics. Some regions are used as **Eden**, **Survivor**, **Old**, and **Humongous**; their roles can change across GC cycles.

Key concepts to read in the logs:

1. **Young collection:** collects Eden/Survivor regions, moving live objects to survivor or old regions as appropriate. Typically a **stop-the-world pause**, though G1 performs substantial concurrent work outside pauses.
2. **Concurrent marking:** determines liveness across the heap while the Java application can keep running. Includes short pauses such as Concurrent Start/Remark/Cleanup per cycle alongside concurrent phases.
3. **Mixed collection:** after marking, collects **young regions plus a selected set of old regions**. Does not mean "collecting the entire old generation".
4. **Full GC:** a **stop-the-world full-heap compaction** fallback when required, usually expensive; seeing repeated Full GCs is an important signal to investigate, **not always caused by too small `-Xmx`**.
5. **Evacuation failure:** G1 fails to move some objects out of a region due to insufficient target space or pinned objects; current JDK docs show examples like `Evacuation Failure: Allocation/Pinned`.
6. **Humongous object:** an object sized at **half a G1 region or larger**; typically occupies regions in the old generation and is handled differently from normal objects.

~~~text
                          G1 heap
      +---------------------------------------------+
      | Eden | Survivor | Old | Old | Humongous ...  |
      +---------------------------------------------+
             |           |
       Young pause       +--- Concurrent mark
             |                  |
       Promote/move             +-- Remark / Cleanup
             |                  |
             +------ Mixed young+old regions
                                |
                            if out of regions/
                            other conditions
                                |
                              Full GC
                         (not every cycle)
~~~

**Do not hard-wire** a fixed Eden/Survivor/Old ratio for G1. G1 dynamically resizes the young generation and collection set to try to meet its **pause target**, balancing throughput and footprint.

### `-XX:MaxGCPauseMillis` Is a Soft Target

Example:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

This flag sets a **soft target** for pause duration, **not a guarantee that every GC is under 200ms**. With a small heap, too many live objects, or CPU time throttled by cgroups, G1 can still exceed the goal. Setting the target too aggressively low can also increase GC frequency and runtime overhead. Oracle JDK 25 recommends **starting with defaults** and adjusting heap/pause goals only with measurement data.

## 3. Enabling Unified GC Logging with Still-Supported Options

To read basic pause types:

~~~bash
java -XX:+UseG1GC -Xlog:gc -jar app.jar
~~~

To read additional details on phases, heap regions, workers, and CPU time:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=info -jar app.jar
~~~

To view higher detail **only when diagnostics require it**:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=debug -jar app.jar
~~~

A practical file-logging command with **rotation limits**:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=info:file=gc.log:time,uptime,level,tags:filecount=3,filesize=2M -jar app.jar
~~~

Explanation:

- **`gc*`**: selects all tag sets containing tag `gc`, such as `gc`, `gc,heap`, `gc,cpu`, `gc,init`. Without `*`, far less detail is printed.
- **`=info`/`=debug`**: log level; `debug` prints many more lines and has notable overhead.
- **`file=gc.log`**: writes to a file.
- **`time,uptime,level,tags`**: prints wall-clock timestamp, time since JVM startup, log level, and tags.
- **`filecount=3,filesize=2M`**: Java Unified Logging rotation; actual files may have suffixes, so read the full set of rotated logs when analyzing longer time spans.
- The log path must have write permissions and sufficient disk space. In a container, if the file is on ephemeral storage, plan log retention/volume mounts.
- Each `GC(n)` can span **multiple lines**, including `gc,start`, `gc,phases`, `gc,heap`, `gc,cpu`, and **one final summary line**. Do not count every line containing `GC(n)` as a separate GC event.

**Avoid outdated logging advice:** Do not configure legacy `PrintGCDetails`/`PrintGCTimeStamps` flags as your primary solution on modern JDKs. The `-Xlog` options are the command-line API currently documented by Oracle; several legacy aliases have been deprecated or handled differently across releases.

### Inspect Available Tags Before Choosing

~~~bash
java -Xlog:help
~~~

On the HotSpot JDK 24 build used in our experiments, the tags `gc`, `heap`, `cpu`, and `container` are present. Exact syntax should still be checked against `java -Xlog:help` and the `java` man page of the target JDK.

## 4. How to Read a G1 `Pause Young` Line

An **actually observed line** from the JVM test with `-Xmx96m`, `-Xms32m`, `ActiveProcessorCount=1`:

~~~text
[0.029s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 7M->2M(34M) 0.881ms
~~~

One line carries several meaningful fields:

| Field | Correct Interpretation |
| --- | --- |
| `[0.029s]` | **Uptime** since JVM start (because the log selects the `uptime` decorator) |
| `[info][gc]` | Log level and tag, not incident severity |
| `GC(0)` | **GC event ID**, used to correlate detail lines sharing `GC(0)` |
| `Pause Young` | Pause collecting a set of young regions, possibly accompanied by stage-specific markers |
| `(Normal)` | Kind of young pause in this cycle; others include `Concurrent Start`, `Prepare Mixed`, `Mixed` |
| `(G1 Evacuation Pause)` | Reason/type explaining that G1 is evacuating the collection set |
| `7M->2M` | **Java heap used** before/after collection in this log entry |
| `(34M)` | **Committed Java heap** reported at the event, **not necessarily `-Xmx`** |
| `0.881ms` | Pause duration per JVM logging for that event |

**A critical trap:** Even though the JVM ran with **`-Xmx96m`**, the log line shows **`(34M)`**, because G1 started around `-Xms32m` and can expand the Java heap over time. **Do not read `(34M)` and conclude that the container memory limit or `-Xmx` is 34 MiB.**

Similarly, `7M->2M` is the **heap used** at those two instants, not total bytes allocated over the program's lifetime, and it does not mean "5 MiB of memory was immediately returned to the OS". Committed heap and cgroup RSS work differently.

### Do Not Mistake a GC ID for the Number of Pauses

One GC event can print:

~~~text
[0.028s][info][gc,start] GC(0) Pause Young (Normal) (G1 Evacuation Pause)
[0.029s][info][gc]       GC(0) Pause Young (Normal) (G1 Evacuation Pause) 7M->2M(34M) 0.881ms
[0.029s][info][gc,cpu]   GC(0) User=0.00s Sys=0.00s Real=0.00s
~~~

All three lines share **`GC(0)`** and belong to one pause. Additional lines can carry phase details. **Count only the `gc` summary lines containing `before->after(capacity) duration`, or use a structured parser**, rather than counting occurrences of the string `GC(0)`.

The `gc,cpu` line is usually printed only to hundredths of a second, so a sub-millisecond or ~1 ms pause can print `0.00s` for User/Sys/Real. **Do not conclude the pause duration was 0** when seeing `Real=0.00s`; read the millisecond duration on the summary line.

## 5. Reading `gc,init` and GC Worker Counts

Right at JVM startup, `-Xlog:gc*=info` can print:

~~~text
[0.006s][info][gc]      Using G1
[0.007s][info][gc,init] CPUs: 28 total, 1 available
[0.007s][info][gc,init] Heap Region Size: 1M
[0.007s][info][gc,init] Parallel Workers: 1
[0.007s][info][gc,init] Concurrent Workers: 1
~~~

This is an **excerpt observed during the experiment run**. Meaning:

- **`28 total`**: total logical CPUs HotSpot/OS sees on the test machine, **not the container CPU quota**.
- **`1 available`**: HotSpot was told to see **1 active processor** via `-XX:ActiveProcessorCount=1` on this launch.
- **`Parallel Workers: 1`**: G1 selected that **maximum/ergonomic parallel worker count**; it does not mean every GC always uses the same fixed worker count across every phase.
- **`Concurrent Workers: 1`**: number of concurrent marking workers chosen by the JVM. **Does not have to scale proportionally with Parallel Workers.**
- **`Heap Region Size: 1M`**: region size for this heap configuration and JDK. With a different JDK/heap, G1 may select another region size.

When testing `ActiveProcessorCount=4` on the **same machine/JDK and workload**, the log showed:

~~~text
[0.007s][info][gc,init] CPUs: 28 total, 4 available
[0.007s][info][gc,init] Parallel Workers: 4
[0.007s][info][gc,init] Concurrent Workers: 1
~~~

**Key observation:** Changing CPU count 1→4 changed G1 `Parallel Workers` from 1→4 in this test, while **`Concurrent Workers` remained 1**. **Do not apply a blanket rule "all GC thread counts = availableProcessors".** Even when max workers is 4, a given collection may log **Using N workers of 4**, depending on the phase/ergonomics and system state.

**Relationship to container resources:** In a properly recognized Linux container, HotSpot can consider CPU quota and cpuset when deciding active processors. Since **JDK 19**, HotSpot **by default no longer uses `cpu.shares` to compute active processor count** as some older JDKs did. Do not treat a Kubernetes CPU request/weight as "guaranteed CPUs seen by the JVM" without a matching hard quota or CPU affinity.

## 6. `gc,heap` — Reading Eden, Survivor, Old, and Humongous

With `-Xlog:gc*=info`, a collection can show lines like:

~~~text
[...][info][gc,heap] GC(7) Eden regions: 14->0(12)
[...][info][gc,heap] GC(7) Survivor regions: 2->3(3)
[...][info][gc,heap] GC(7) Old regions: 5->7
[...][info][gc,heap] GC(7) Humongous regions: 0->0
~~~

**The four lines above are illustrative examples**, not exact output from the lab run; region values vary with workload. How to read them:

- **Eden `14->0(12)`**: 14 Eden regions before, 0 after; the number in parentheses is the **next target sizing** G1 sets for young regions (not `-Xmx`).
- **Survivor `2->3(3)`**: survivor regions in this collection grew from 2 to 3, with G1 adjusting the target.
- **Old `5->7`**: can reflect live objects promoted into old; a single increase in old does not prove a leak.
- **Humongous `0->0`**: no humongous regions reported in this example. If this grows significantly, inspect object sizes and region size.

**Note on region size:** With `Heap Region Size: 1M`, objects **512 KiB or larger** can be treated as humongous by G1. That explains why the lab allocates **128 KiB** arrays, smaller than half the test region size, to focus on young allocation. If you edit the program to allocate multi-MiB arrays, behavior changes due to humongous allocation — that becomes a **new experiment** and must not be compared directly to the baseline without noting the difference.

### Does Growing Old Regions Prove a Memory Leak?

No. Old can grow because objects live longer, get promoted, and marking cycles have not yet reclaimed them. Concluding a leak requires looking at **live-set growth after full GC cycles, heap dumps, object retention paths, and workload over time**. A short chart showing Old regions increasing over a few seconds is insufficient.

## 7. `gc,cpu` — Distinguishing CPU Time from Wall-Clock Time

Example log format:

~~~text
[...][info][gc,cpu] GC(17) User=0.19s Sys=0.00s Real=0.04s
~~~

This is an **explanatory example**, not a measurement from the experiment. Per G1 tuning documentation:

- **User**: total CPU time spent by threads in JVM user-mode code for GC.
- **Sys**: CPU time spent in kernel-mode.
- **Real**: **wall-clock elapsed time**, not a CPU usage percentage.

When multiple GC workers run in parallel, **User can exceed Real** because User sums CPU time across threads. When **Real is noticeably larger than User+Sys**, check whether threads are starved of CPU/scheduling or slowed by external conditions, especially on an overloaded host or a throttled cgroup.

However, **do not conclude "`Real>User+Sys` definitely means CPU throttling"**: lock waits, OS scheduling, page faults, system load, log I/O, and other factors can also cause it. To prove throttling, correlate with **cgroup CPU counters**/container metrics over the same interval.

### Why Does `Real=0.00s` Appear Even When the Pause Is >0?

The JDK can round displayed CPU times to two decimal places of seconds. A `1.232ms` pause can still print `Real=0.00s`. **Use the millisecond duration on the `Pause ...` line to measure pauses**, not the rounded Real field treated as 0ms.

## 8. Java Lab 1 — Generating Controlled Young Allocation

Create standalone file **`G1ResourceLogLab.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class G1ResourceLogLab {
    static volatile long observed;

    public static void main(String[] args) {
        int rounds = args.length > 0
                ? Integer.parseInt(args[0]) : 240;
        int chunksPerRound = args.length > 1
                ? Integer.parseInt(args[1]) : 12;
        int chunkKiB = args.length > 2
                ? Integer.parseInt(args[2]) : 128;

        if (rounds < 1 || chunksPerRound < 1
                || chunkKiB < 1 || chunkKiB > 256) {
            throw new IllegalArgumentException(
                    "Positive rounds/chunks; chunkKiB 1..256");
        }

        byte[][] retained = new byte[48][];
        int next = 0;
        long sum = 0;
        int blocks = 0;

        for (int round = 0; round < rounds; round++) {
            for (int j = 0; j < chunksPerRound; j++) {
                byte[] data = new byte[chunkKiB * 1024];
                data[0] = 1;
                sum += data[0];
                blocks++;

                if ((round + j) % 6 == 0) {
                    retained[next++ % retained.length] = data;
                }
            }
        }

        observed = sum;
        boolean g1 = false;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (gc.getName().startsWith("G1 ")) g1 = true;
        }

        System.out.println("g1-mxbean-visible=" + g1);
        System.out.println("available-processors=" +
                Runtime.getRuntime().availableProcessors());
        System.out.println("max-heap-mib=" +
                Runtime.getRuntime().maxMemory() / (1024 * 1024));
        System.out.println("allocated-chunks=" + blocks);
        System.out.println("allocated-mib=" +
                ((long) blocks * chunkKiB / 1024));
        System.out.println("checksum-correct=" +
                (observed == blocks));
    }
}
~~~

**Workload explanation:**

- Defaults to **240 rounds**, allocating **12 arrays × 128 KiB** per round.
- Total arrays **`240 × 12 = 2,880`** and total requested allocation across the run's lifetime is about **360 MiB** (not 360 MiB simultaneously live).
- `retained` keeps only a sliding portion in a 48-slot ring so older arrays become eligible for GC. This generates enough allocation/lifetime churn to observe young collections under test settings.
- `volatile observed` and the sum ensure the program uses the loop's results along an observable execution path; do not call `System.gc()` to force a Full GC and claim it was out-of-memory.
- `g1-mxbean-visible` checks the names of collector management beans; it does **not** replace the `Using G1` startup log line for confirming collector configuration.

Compile:

~~~bash
javac --release 10 G1ResourceLogLab.java
~~~

### Run A: 1 CPU from the JVM's Perspective

~~~bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=1 -Xms32m -Xmx96m -Xlog:gc*=info:file=g1-cpu1.log:uptime,level,tags:filecount=2,filesize=2M G1ResourceLogLab 240 12 128
~~~

**Verified program stdout:**

~~~text
g1-mxbean-visible=true
available-processors=1
max-heap-mib=96
allocated-chunks=2880
allocated-mib=360
checksum-correct=true
~~~

### Run B: 4 CPUs from the JVM's Perspective

~~~bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=4 -Xms32m -Xmx96m -Xlog:gc*=info:file=g1-cpu4.log:uptime,level,tags:filecount=2,filesize=2M G1ResourceLogLab 240 12 128
~~~

**Verified program stdout:**

~~~text
g1-mxbean-visible=true
available-processors=4
max-heap-mib=96
allocated-chunks=2880
allocated-mib=360
checksum-correct=true
~~~

Both commands keep **the same max heap, initial heap, and workload**, changing only the CPU count visible to the JVM. That cleanly isolates **ergonomics/parallel workers**. **Do not infer that they ran under two different Linux CPU quotas**; this is a **JVM override** test, not a kernel scheduler change.

### What Is in the Actual Logs?

On an isolated run with **OpenJDK 24.0.2**, Run A:

~~~text
[0.006s][info][gc]      Using G1
[0.007s][info][gc,init] CPUs: 28 total, 1 available
[0.007s][info][gc,init] Heap Region Size: 1M
[0.007s][info][gc,init] Parallel Workers: 1
[0.007s][info][gc,init] Concurrent Workers: 1
~~~

Run B:

~~~text
[0.006s][info][gc]      Using G1
[0.007s][info][gc,init] CPUs: 28 total, 4 available
[0.007s][info][gc,init] Parallel Workers: 4
[0.007s][info][gc,init] Concurrent Workers: 1
~~~

**Event counts and pause durations are not invariant outputs.** In **one test run** with the exact same source/flags, file A had **19** Young summary lines and file B had **20**, with zero Full GCs in both; max Young pause was around **1.232ms** and **1.376ms** respectively. These values are **observations from that single run only** — never conclude from them that 4 CPUs make GC slower or faster. Timing and GC frequency distributions depend on startup, heap sizing, scheduling, JIT, allocations, and run-to-run variance.

**More reliable invariants to verify:** Both runs must complete the workload, print the expected chunks/allocated MiB/checksum, produce G1 logs, and under the tested conditions show `Parallel Workers` differing between 1 and 4.

## 9. Java Lab 2 — A Parser for G1 Summary Lines

Rather than inspecting logs solely by eye, a Java program can count **Young/Full pause summary lines** and compute the maximum pause duration in a small file.

Create **`G1LogInspector.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class G1LogInspector {
    static final Pattern PAUSE = Pattern.compile(
            "GC\\(\\d+\\) Pause (Young|Full) .*? " +
            "([0-9]+[KMG])->([0-9]+[KMG])" +
            "\\(([0-9]+[KMG])\\) " +
            "([0-9]+(?:\\.[0-9]+)?)ms");

    static final class Stats {
        int young;
        int full;
        double maxPauseMs;
        int matched;
    }

    static Stats summarize(List<String> lines) {
        Stats s = new Stats();
        for (String line : lines) {
            Matcher m = PAUSE.matcher(line);
            if (!m.find()) continue;

            s.matched++;
            if ("Young".equals(m.group(1))) s.young++;
            if ("Full".equals(m.group(1))) s.full++;
            s.maxPauseMs = Math.max(s.maxPauseMs,
                    Double.parseDouble(m.group(5)));
        }
        return s;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass one GC log file");
        }
        Stats s = summarize(Files.readAllLines(
                Paths.get(args[0]), StandardCharsets.UTF_8));

        System.out.println("parsed-pause-lines=" + s.matched);
        System.out.println("young-pause-lines=" + s.young);
        System.out.println("full-pause-lines=" + s.full);
        System.out.println("max-pause-ms=" + s.maxPauseMs);
    }
}
~~~

**Note on the code:** The regex matches `Pause Young`/`Pause Full` lines shaped like **`123M->45M(256M) 4.500ms`** from the tested HotSpot format. It is **not a general-purpose production GC log parser**: it does not support every tag set, every JDK unit/format variation, concurrent activities, rotated logs, or localized formatting. `Files.readAllLines` also loads the whole file into memory; use it only for small lab files. For large production logs, use a streaming parser and/or proper telemetry tooling.

Compile:

~~~bash
javac --release 10 G1LogInspector.java
~~~

Parse the two generated files:

~~~bash
java G1LogInspector g1-cpu1.log
java G1LogInspector g1-cpu4.log
~~~

**One actual run** produced:

~~~text
parsed-pause-lines=19
young-pause-lines=19
full-pause-lines=0
max-pause-ms=1.232
~~~

and:

~~~text
parsed-pause-lines=20
young-pause-lines=20
full-pause-lines=0
max-pause-ms=1.376
~~~

**Do not treat the two blocks above as fixed expected outputs.** Those numbers vary per run and environment. The proper verification criteria are that the parser recognizes the summary structure without miscounting `gc,start`/`gc,cpu` lines while the application output remains valid.

### Why Does the Parser Not Count `Concurrent Mark Cycle`?

Lines like `GC(8) Concurrent Mark Cycle` represent events/phases that **do not follow the `Pause Young/Full` format with before/after heap + ms**. This parser intentionally **leaves them unclassified**. To analyze concurrent work, write separate tag/phase handling or use a full G1-aware tool; **do not treat a parser count of 0 as proof that no concurrent work occurred**.

## 10. Java Lab 3 — Testing the Parser with a Fixed Fixture

For a parser reading performance logs, test with inputs that have **deterministic expected outputs**. Create **`G1LogParserFixture.java`**:

~~~java
import java.util.Arrays;

public class G1LogParserFixture {
    public static void main(String[] args) {
        G1LogInspector.Stats s = G1LogInspector.summarize(
                Arrays.asList(
                "[0.123s][info][gc] GC(7) Pause Young (Normal) (G1 Evacuation Pause) 32M->8M(96M) 2.500ms",
                "[0.456s][info][gc] GC(8) Concurrent Mark Cycle",
                "[0.789s][info][gc] GC(9) Pause Young (Mixed) (G1 Evacuation Pause) 44M->19M(96M) 3.750ms",
                "[1.234s][info][gc] GC(10) Pause Full (G1 Compaction Pause) 92M->31M(96M) 12.000ms"));

        if (s.matched != 3 || s.young != 2
                || s.full != 1 || s.maxPauseMs != 12.0) {
            throw new AssertionError("wrong parser result");
        }

        System.out.println("fixtures-parsed=" + s.matched);
        System.out.println("fixture-young=" + s.young);
        System.out.println("fixture-full=" + s.full);
        System.out.println("fixture-max-pause-ms=" + s.maxPauseMs);
        System.out.println("parser-qa=PASS");
    }
}
~~~

Compile both classes together (if `G1LogInspector` has not been compiled yet):

~~~bash
javac --release 10 G1LogInspector.java G1LogParserFixture.java
java G1LogParserFixture
~~~

**Exact verified stdout:**

~~~text
fixtures-parsed=3
fixture-young=2
fixture-full=1
fixture-max-pause-ms=12.0
parser-qa=PASS
~~~

**This is intentionally synthetic log data for testing the parser**, not a report that the lab application had a 12ms Full GC. The fixture contains **2 Young**, **1 Full**, and one **Concurrent Mark** line ignored by parser design. If the parser miscounts the concurrent line, the test fails.

### Sound Testing Methodology

- **Fixed fixtures** to verify regex/summary logic with exact expected outputs and assertions.
- **Real logs** to verify Java flags emit the intended logs and GC events, treating event counts and durations as **variable observations**.
- **Benchmarks** to assess performance, requiring multiple runs, identical workloads/container runtimes, and off-JVM metrics.

Do not cite synthetic test data as evidence that HotSpot experienced those exact GC types at runtime.

## 11. Heap Limits and `MaxRAMPercentage`: Do Not Rely on Mechanical Multiplication

When the JVM **does not set an explicit `-Xmx`**, HotSpot can derive max heap from detected RAM via **ergonomic flags** such as:

- `-XX:MaxRAMPercentage`: percentage of memory used for **maximum Java heap** under documented conditions.
- `-XX:MinRAMPercentage`: used in heap-sizing policy for **small-memory** environments.
- `-XX:InitialRAMPercentage`: initial heap-sizing factor.
- `-XX:MaxRAM`: sets an assumed RAM ceiling for heap ergonomics during configuration/testing.

**`MaxRAMPercentage` is not a hard limit for total process/container memory**, nor is `heap=X%×container_limit` an exact formula across very small configurations.

To **simulate RAM input to JVM heap ergonomics without creating a real container**, you can try on OpenJDK HotSpot:

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:MaxRAMPercentage=25 -XshowSettings:vm -version
java -XX:+UseG1GC -XX:MaxRAM=1g -XX:MaxRAMPercentage=50 -XshowSettings:vm -version
~~~

**Verified observations on JDK 24.0.2:**

~~~text
MaxRAM=1g, MaxRAMPercentage=25 => Max. Heap Size (Estimated): 256.00M
MaxRAM=1g, MaxRAMPercentage=50 => Max. Heap Size (Estimated): 512.00M
~~~

**The two lines above are a test summary record, not verbatim stdout printed as `"MaxRAM=..."`.** They illustrate how percentages behaved in this environment.

### Counterexample: Very Small RAM

Same JDK, but with **`-XX:MaxRAM=256m`**:

~~~bash
java -XX:+UseG1GC -XX:MaxRAM=256m -XX:MaxRAMPercentage=25 -XshowSettings:vm -version
java -XX:+UseG1GC -XX:MaxRAM=256m -XX:MaxRAMPercentage=50 -XshowSettings:vm -version
~~~

**Observed results:**

~~~text
MaxRAM=256m, MaxRAMPercentage=25 => Max. Heap Size (Estimated): 126.00M
MaxRAM=256m, MaxRAMPercentage=50 => Max. Heap Size (Estimated): 128.00M
~~~

Even though arithmetically `25% × 256MiB` = 64MiB, HotSpot in this example chose around **126MiB** because **small-heap policy / `MinRAMPercentage` and ergonomics** take effect. That is why **you must measure the actual JVM**, rather than using percentage multiplication as a rigid expected value for all containers.

**Key takeaway:** With an explicit `-Xmx96m`, the JVM already has a 96MiB heap ceiling; changing `MaxRAMPercentage` will not override `-Xmx`. When a container memory limit drops abruptly below actual usage, the kernel can **OOM-kill** the process even before the Java heap throws `OutOfMemoryError`.

## 12. How Do CPU Limit Changes Affect G1 Logs?

An A/B test should separate three values:

1. **`Runtime.availableProcessors()`**: CPUs visible to the JVM at the time of the call.
2. **G1 `Parallel Workers`/`Concurrent Workers`**: chosen by JVM configuration; can depend on CPUs and other flags/structures.
3. **Actual cgroup CPU quota**: enforced by the kernel via CPU time and throttling.

Example from our experiment with **identical workload and heap**:

| Startup Configuration | JVM Active CPUs | G1 Parallel Workers | G1 Concurrent Workers |
| --- | ---: | ---: | ---: |
| `-XX:ActiveProcessorCount=1` | 1 | 1 | 1 |
| `-XX:ActiveProcessorCount=4` | 4 | 4 | 1 |

This is an **observation on one JDK/platform**, not an invariant rule for calculating GC threads. Concurrent marking workers did not quadruple merely because active processors grew from 1 to 4.

### When CPU Quota Is Throttled

If a container has a restricted CPU time quota, GC threads may have to wait for the scheduler. When that happens:

- G1 pause **Real time** can rise, especially under workloads near the quota.
- `User`/`Sys` do not necessarily rise in proportion, since waiting for the scheduler is not executing CPU time.
- `Parallel Workers` in `gc,init` may still display the count selected at startup.
- GC count may shift because application throughput/allocation timing changes.
- **Throttling cannot be confirmed from GC logs alone.** You must inspect **`cpu.stat`** and container runtime metrics over the same window.

With cgroups v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

`cpu.max` holds the quota and period (or `max` if there is no hard quota). `cpu.stat` exposes CPU usage/throttling counters such as `nr_throttled` and `throttled_usec` when supported by the kernel. **Verify the actual cgroup mount**, as paths and files can differ between cgroups v1/v2 or container runtimes.

**Release difference warning:** HotSpot JDK 10 enhanced Linux container awareness; cgroups v2 support was added in later JDKs and backported to some lines. Use an up-to-date JDK suitable for the Linux host. Since JDK 19, deriving active CPUs from old shares/weight is **no longer the default**. Do not carry old `UseContainerCpuShares` guidance into modern operations.

## 13. Memory Limit Changes: Read Heap, Native Memory, and Kernel Events Separately

Suppose a container has a `512Mi` hard memory limit and the JVM sets `-Xmx384m`. **512−384=128 MiB is only a theoretical headroom** for non-heap components:

- Metaspace / class metadata;
- JIT / code cache;
- Thread stacks and native JVM allocations;
- Direct buffers, JNI/native libraries;
- Memory mappings and other allocations accounted to the cgroup;
- Page cache and any other processes sharing the same memory cgroup.

**Do not say "heap in the GC log is 300M so the container must be using 300M".** G1 logs measure the **Java heap**, whereas the memory controller tracks much more.

On Linux cgroups v2, inspect:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

**Platform note:** files such as `memory.peak` depend on kernel version; mount paths may differ; cgroups v1 uses different filenames. Do not conclude "no memory limit" simply because a sample path does not exist.

### Java `OutOfMemoryError` vs. OOMKill

- **Java heap OOME** may produce `java.lang.OutOfMemoryError: Java heap space` and GC logs showing heap exhaustion or repeated Full GC attempts; depending on JVM policy, a heap dump may be generated.
- **Kernel/cgroup OOMKill** sends `SIGKILL` from outside the JVM. There may be **no Full GC or Java OOME in the logs** before the process dies; shutdown hooks and dump-on-Java-OOME cannot run on signal 9.
- Kubernetes `reason: OOMKilled` is crucial runtime evidence; **exit code 137 alone only indicates SIGKILL**, which does not by itself prove a memory OOM.
- When a container limit is shrunk at runtime, do not assume max heap or GC workers shrink to match. **If explicit `-Xmx` remains above actually usable memory, the risk of being killed rises.**

This lab **does not intentionally trigger a kernel OOM**. Learning to read G1 logs does not require allocating until the host/service is killed; out-of-limit experiments can disrupt co-located workloads.

## 14. Java Lab 4 — Observing a Running JVM

To distinguish "what the JVM currently observes" from "how many GC collections occurred", create **`G1LiveLimitObserver.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class G1LiveLimitObserver {
    static volatile long touched;

    public static void main(String[] args) throws Exception {
        int samples = args.length > 0
                ? Integer.parseInt(args[0]) : 6;
        long delayMs = args.length > 1
                ? Long.parseLong(args[1]) : 50;

        if (samples < 1 || delayMs < 0) {
            throw new IllegalArgumentException(
                    "invalid samples/delay");
        }

        byte[][] keep = new byte[32][];
        for (int sample = 0; sample < samples; sample++) {
            for (int j = 0; j < 32; j++) {
                byte[] block = new byte[128 * 1024];
                block[0] = 1;
                touched += block[0];
                keep[j] = block;
            }

            long gcCount = 0;
            for (GarbageCollectorMXBean bean :
                    ManagementFactory.getGarbageCollectorMXBeans()) {
                long count = bean.getCollectionCount();
                if (count >= 0) gcCount += count;
            }

            System.out.println("sample=" + sample
                    + " cpus=" +
                    Runtime.getRuntime().availableProcessors()
                    + " heap-max-mib=" +
                    Runtime.getRuntime().maxMemory() / (1024 * 1024)
                    + " gc-count=" + gcCount);
            Thread.sleep(delayMs);
        }

        System.out.println("work-done=" +
                (touched == (long) samples * 32));
    }
}
~~~

Compile and run on Java 10+ to verify the code:

~~~bash
javac --release 10 G1LiveLimitObserver.java
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -Xmx64m G1LiveLimitObserver 3 10
~~~

**Stdout observed on OpenJDK 24.0.2 in one run:**

~~~text
sample=0 cpus=2 heap-max-mib=64 gc-count=0
sample=1 cpus=2 heap-max-mib=64 gc-count=0
sample=2 cpus=2 heap-max-mib=64 gc-count=1
work-done=true
~~~

**Do not hard-code `gc-count=0,0,1` as expected output across all JVMs.** GC depends on memory pressure and scheduling; collection counts can vary. Stable expectations under these flags are `cpus=2`, `heap-max-mib=64` on a comparable runtime, and `work-done=true`.

### What the Observer Tells You

- `availableProcessors()` **at the moment of the sample**, not CPU time executed.
- `Runtime.maxMemory()` is **maximum heap**, not container memory limit.
- `GarbageCollectorMXBean.getCollectionCount()` is the collector-provided count, which can return `-1` if unsupported; the code skips negative values.
- The summed count is an aggregated management metric, **not the number of `GC(n)` lines** in every log format. Do not compare 1:1 across differing beans or collection types.
- An increase in collection count does not indicate the pause type; you need `-Xlog:gc*` for details.

For a **long-running test**, launch `G1LiveLimitObserver 120 1000` in a container and read stdout alongside G1 logs before and after updating limits. **Do not assume CPU count or GC worker pools automatically update right after `docker update`.** That is something to **observe and measure**, not a contract promised by the API.

## 15. Linux Docker Lab: Changing Limits Between Launches

**This section is a suggested exercise for a dedicated Linux container environment and was not executed in this article's Windows verification run.** Run it only on an isolated machine/CI container, never on a node hosting production services.

Step 1 — compile with a JDK supporting `--release 10`:

~~~bash
javac --release 10 G1ResourceLogLab.java G1LiveLimitObserver.java
~~~

Step 2 — create a **`Dockerfile`** in the same directory:

~~~dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY G1ResourceLogLab.class /app/
COPY G1LiveLimitObserver.class /app/
~~~

Step 3 — build the image:

~~~bash
docker build -t g1-resource-lab .
~~~

Step 4 — launch **two ephemeral containers, two separate JVMs** with the same heap/workload but different CPU quotas:

~~~bash
docker run --rm --cpus=1 --memory=512m g1-resource-lab java -XX:+UseG1GC -Xms32m -Xmx96m -Xlog:gc*=info:stdout:uptime,level,tags -cp /app G1ResourceLogLab 240 12 128

docker run --rm --cpus=2 --memory=512m g1-resource-lab java -XX:+UseG1GC -Xms32m -Xmx96m -Xlog:gc*=info:stdout:uptime,level,tags -cp /app G1ResourceLogLab 240 12 128
~~~

**Inspect stdout + logs** without expecting fixed `GC(n)` counts or durations. Compare:

- `available-processors` reported by the JVM in the container;
- `gc,init CPUs: ... available`;
- `Parallel Workers` and `Concurrent Workers`;
- `Pause Young` count/duration and `gc,cpu` User/Sys/Real;
- Kubernetes/Docker CPU metrics if available, to check whether actual **throttling** occurred.

Keep `-Xmx96m` fixed so CPU-only comparisons are not confounded by heap sizing. `-XX:ActiveProcessorCount` **is omitted** in both commands so **HotSpot Linux JDK 25** performs its native container detection where supported by the environment.

### Step 5 — Memory Limit Changes While Max Heap Stays Fixed

~~~bash
docker run --rm --cpus=2 --memory=384m g1-resource-lab java -XX:+UseG1GC -Xms32m -Xmx96m -Xlog:gc*=info:stdout:uptime,level,tags -cp /app G1ResourceLogLab 240 12 128

docker run --rm --cpus=2 --memory=768m g1-resource-lab java -XX:+UseG1GC -Xms32m -Xmx96m -Xlog:gc*=info:stdout:uptime,level,tags -cp /app G1ResourceLogLab 240 12 128
~~~

**Reasonable prediction:** because **`-Xmx96m` is explicit in both**, `max-heap-mib` stays around **96**, while the **384/768 MiB** hard memory limits apply at the Linux level. Even though the container memory limit changed, the max Java heap does not recalculate a new percentage. As long as workload and native memory stay clear of the limit, the GC logs may look very similar. **Observing no difference is a meaningful result**, not a failed experiment.

### Step 6 — Observing Heap Ergonomics When `-Xmx` Is Omitted

~~~bash
docker run --rm --memory=512m g1-resource-lab java -XX:+UseG1GC -XX:MaxRAMPercentage=50 -XshowSettings:vm -version

docker run --rm --memory=1g g1-resource-lab java -XX:+UseG1GC -XX:MaxRAMPercentage=50 -XshowSettings:vm -version
~~~

Here `-Xmx` is omitted, so the JVM uses detected memory and heap ergonomics to choose max heap. **Read the actual output** rather than applying generic arithmetic, as small-heap behavior, `MinRAMPercentage`, alignment, and other factors can shift the result away from an exact 50%.

### Limitations of the Docker Demo

- The Docker commands above require a **Linux Docker Engine/container runtime** and appropriate permissions.
- `eclipse-temurin:25-jre` is a **JRE container image** without `javac`; hence class files are compiled externally beforehand.
- Containers may use **cgroups v1 or v2**, or run inside a Linux VM when the host uses Docker Desktop. Observe the runtime inside the container rather than assuming development-machine CPUs equal container CPUs.
- `--cpus=2` sets a **CPU quota**, not necessarily pinning the process to two physical cores.
- Docker `--memory=...` sets a kernel-enforced hard limit, not `-Xmx`.
- Startup/GC benchmarks should compare identical JDK image digests and host conditions.
- These commands do not try to OOM-kill the container. Learning to read G1 logs **does not require inducing a cgroup OOMKill**.

## 16. Running Docker Lab: Changing Limits Over Time

Depending on the Docker Engine, Linux kernel, and permissions, `docker update` may modify CPU and memory settings on a running container. **This requires checking the actual outcome; there is no guarantee every environment supports hot updates or that the JVM will resize already-initialized components.**

Start a longer workload:

~~~bash
docker run -d --name g1-live-demo --cpus=2 --memory=768m g1-resource-lab java -XX:+UseG1GC -Xms64m -Xmx160m -Xlog:gc*=info:stdout:time,uptime,level,tags -cp /app G1LiveLimitObserver 120 1000
~~~

In another terminal, follow the logs:

~~~bash
docker logs -f g1-live-demo
~~~

While the container is still running, from a management terminal (only against your test container), update limits:

~~~bash
docker update --cpus=1 --memory=640m g1-live-demo
~~~

Then confirm the engine configuration and cgroup state (assuming standard cgroup v2 mount paths):

~~~bash
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}' g1-live-demo

docker exec g1-live-demo sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.max'
~~~

If you no longer need the container, remove it when done:

~~~bash
docker rm -f g1-live-demo
~~~

**Important when interpreting results:**

- `docker update` may reject a change if the new limit is invalid or below what the process is currently using. **Never force a memory limit below current usage to trigger OOM on a shared environment.**
- `Runtime.availableProcessors()` **can change within a single invocation per the Java API**, though whether changes appear at sampling points depends on JVM/version/cgroup/OS.
- **G1 `Parallel Workers` logged in `gc,init` reflects startup configuration**; there is no promise that initialized GC pools automatically resize the moment CPU quota changes.
- `-Xmx160m` is an explicit max heap. **Do not expect `heap-max-mib` to drop with the new Docker memory limit**, because the JVM does not re-read `-Xmx` as a live flag update.
- `gc-count` rising normally reflects workload allocation, not a fault.
- Changes in `cpu.stat` indicate cgroup CPU usage/throttling; do not rely solely on G1's `Real` line to conclude throttling.
- Changing limits **between JVM launches** and **while a JVM is running** are **two distinct experiments**. State clearly which one you ran in your report.

**Note on `docker rm -f`:** this command forcefully terminates a running container; use it only on the **test container name you just created**, never copy-paste it against production containers.

## 17. A Kubernetes Scenario to Investigate

A YAML snippet belonging to a **single container spec**, not a complete Deployment file:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "1500m"
    memory: "768Mi"
~~~

Kubernetes distinguishes these semantics:

- **CPU request** influences scheduling and resource allocation; it is not a hard 500m quota.
- **CPU limit `1500m`** is typically enforced via Linux cgroup quota as **1.5 CPUs worth of CPU time**, which can be throttled.
- **Memory request `256Mi`** is not a hard cap.
- **Memory limit `768Mi`** is a kernel-managed hard limit; if memory is exhausted and reclaim falls short, an **OOM kill** can occur.
- On modern HotSpot, deriving active processors from a fractional quota can involve **rounding to an integer**. `availableProcessors()` returns `int`, not the decimal 1.5.
- **CPU shares/weight are no longer converted by default into active processor count since JDK 19.** Never read a `500m` request and conclude the JVM will definitely see 1 CPU.

### When a Pod Becomes Slow or Restarts Abruptly

Inspect status and logs:

~~~bash
kubectl describe pod my-pod -n my-namespace
kubectl logs my-pod -n my-namespace -c app --previous
kubectl top pod my-pod -n my-namespace --containers
~~~

The commands above use **illustrative pod/namespace/container names**; substitute resources you are authorized to inspect. Never alter resource limits on a production workload just to observe G1 differences.

When `reason: OOMKilled` appears, inspect memory limit/current/peak/events, native memory, direct buffers, metaspace, thread stacks, and file cache. **Do not assume `-Xmx` or G1 is the sole cause**, and **do not assume a Java heap OOME or Full GC will be present in the logs**.

When latency spikes while the pod stays alive, inspect CPU throttling counters/metrics, G1 `gc,cpu`, application allocation rate, and concurrent request count. `MaxGCPauseMillis=200` does not guarantee service tail latency <=200ms, since I/O, scheduling, and other waits remain.

## 18. Distinguishing Young, Mixed, Concurrent, and Full in Logs

| G1 Log Signal | Meaning | Next Question to Ask |
| --- | --- | --- |
| `Pause Young (Normal)` | Young-only evacuation pause | Allocation rate, survivors, promotion, pause duration |
| `Pause Young (Concurrent Start)` | Young pause initiating a concurrent marking cycle | Why mark now? Occupancy/IHOP/humongous? |
| `Concurrent Mark Cycle` | Concurrent cycle with associated steps and pauses | Does it finish before old-heap pressure builds? |
| `Pause Remark` | Pause belonging to the marking cycle | Duration and work for remark/refs/class unloading |
| `Pause Cleanup` | Completes/cleans up marking state | Are there effective mixed candidates? |
| `Pause Young (Prepare Mixed)` | Transitions to the phase that collects old candidates | How many old candidates and what estimated cost? |
| `Pause Young (Mixed)` | Collects young **and selected old regions** | Are mixed pauses too long or failing to reclaim enough old? |
| `Pause Full (G1 Compaction Pause)` | Stop-the-world full-heap collection | Heap occupancy, allocation failure, marking falling behind, explicit GC? |
| `Evacuation Failure: Allocation/Pinned` | Some objects could not move due to allocation/pinning | Lack of to-space or JNI critical/pinned objects? |
| `Humongous regions: X->Y` | Region count used for large objects | Oversized arrays/strings/buffers or region fragmentation? |

**Do not expect these types to appear in one rigid sequence.** Our lab workload allocating 128KiB arrays primarily produces Young pauses. A run with zero Mixed or Full GCs is completely normal and does not mean G1 is disabled.

### Humongous Allocation Is Not the Same as a Leak

When an object is at least **half a G1 region**, it can go into humongous regions and create ongoing region pressure; having many humongous objects raises fragmentation or Full GC risk in some scenarios. The primary optimization is **identifying and reducing unnecessary large allocations**, considering region size/heap changes only after gathering evidence. Do not assume raising `-XX:G1HeapRegionSize` always improves throughput; it changes overhead/fragmentation trade-offs.

### Evacuation Failure Is Not Always a Java OOME

An evacuation failure means G1 could not copy some objects. G1 has fallback handling, so seeing one failure line **does not mean the process died**. If accompanied by consecutive Full GCs and near-full post-GC heap, check live set, mark progress, promotion pressure, humongous objects, and the failure reason. On newer JDKs, you may see reason `Pinned` alongside `Allocation`; do not rely on legacy JDK 8 log lists to interpret modern logs.

## 19. Comparison Table Template to Fill After Running

| Metric | Run A | Run B | Source of Evidence |
| --- | --- | --- | --- |
| JDK vendor/build | record exact | record exact | `java -version`, container image digest |
| Workload name/args | record exact | record exact | command line, app stdout |
| Kernel CPU quota | record exact | record exact | `cpu.max`/Docker inspect |
| JVM active CPUs | record exact | record exact | app stdout, `gc,init` |
| G1 Parallel Workers | record exact | record exact | `gc,init` |
| G1 Concurrent Workers | record exact | record exact | `gc,init` |
| CPU throttling time | record exact | record exact | `cpu.stat`/metrics |
| Memory hard limit | record exact | record exact | `memory.max`/Docker inspect |
| `-Xmx` or RAM% | record exact | record exact | JVM args |
| Max heap seen by JVM | record exact | record exact | `Runtime.maxMemory()` |
| Committed heap in log | record exact | record exact | `before->after(committed)` |
| Young/Mixed/Full pause counts | record exact | record exact | Log parser/GC events |
| Pause p95/p99 | compute over enough samples | compute over enough samples | Log analysis |
| GC total time / throughput | record exact | record exact | GC metrics + workload |
| Service p95/p99 latency | record exact | record exact | Application monitoring |
| Cgroup OOM/kill events | record exact | record exact | `memory.events`/Kubernetes status |

This is a **report template**, not pre-populated results from unrun Docker experiments. When comparing:

- **Hold workload, JDK, and heap flags steady** to isolate CPU impact.
- **Hold CPU and workload steady** to isolate heap impact.
- If using `MaxRAMPercentage`, record the exact RAM detected by the JVM instead of assuming it equals `--memory`.
- Do not compare a fresh-startup/cold-JIT run against a warmed-up run as if they were equivalent.
- With few GCs, **p99 pause lacks statistical significance**; do not claim reliable percentiles from 19–20 pauses.
- Perform repeated runs on real Linux runtimes before making scaling or production decisions.

## 20. Method for Investigating a Real GC Incident

1. **Confirm the collector.** Look for `Using G1`. If G1 is not in use, do not interpret logs using G1 regions or young/mixed concepts.
2. **Confirm JVM flags/heap.** `-Xmx`, `-Xms`, `MaxRAMPercentage`, `ActiveProcessorCount`, `MaxGCPauseMillis`, and GC/JDK version.
3. **Confirm container resource limits.** CPU quota/cpuset, `memory.max`, cgroups version; read from the exact JVM container.
4. **Align timestamps.** Correlate log `uptime` with application time, deployment/resizing events, and Kubernetes events.
5. **Classify pauses.** Young Normal/Concurrent Start/Mixed/Full; do not lump every line into one generic "GC" bucket.
6. **Read before/after/committed.** `used before/after` vs. committed heap in parentheses vs. JVM max heap.
7. **Read region counts.** Eden/Survivor/Old/Humongous to inspect promotions and region pressure.
8. **Read `Parallel Workers`/`Concurrent Workers` and per-event workers.** Do not assume all threads run in every event.
9. **Read `User/Sys/Real`.** If wall time spikes while CPU time does not, check scheduling, throttling, and OS/I/O.
10. **Check cgroup metrics.** CPU `nr_throttled`/`throttled_usec`, memory current/peak/`oom_kill`, and node pressure.
11. **Distinguish Java heap OOME from OOMKilled.** A kernel kill may leave no Java exception or heap dump.
12. **Review the resource-change timeline.** Changing limits across two JVM starts differs from mutating live limits on a running process.
13. **Check old live set and mark progress.** Repeated Full GCs usually warrant investigating allocation/retention before raising flags.
14. **Check humongous and evacuation failures.** These can point to to-space pressure, fragmentation, or pinned objects.
15. **Evaluate real workload impact.** G1 pauses affect latency, but they are not the entirety of HTTP/database/network latency.
16. **Change only one variable group when tuning.** Start with app allocation, heap budget, and pause goal; avoid toggling many G1 flags at once.
17. **Save raw logs/metrics, versions, and test args.** Never base an entire conclusion on a screenshot of a single log line.
18. **QA conclusions against evidence:** Distinguish "observed", "possibly caused by", and "unverified".

### Example of a Sound Argument

"Across two **separate JVM launches**, `ActiveProcessorCount` changed 1→4; G1 `Parallel Workers` at init changed 1→4. Each run accurately processed the 360MiB total allocated workload with no Full GC in the test sample. Young pause counts and durations differed slightly, which is insufficient evidence to claim a performance benefit. **This is not a test of changing kernel quotas inside a running JVM.**"

### Example of a Flawed Conclusion

"The run with 4 GC workers had a slightly higher max pause, so G1 performs worse with more CPUs; we should simply set `ParallelGCThreads=1` in production."

This conclusion is flawed because it relies on a single run, ignores cgroup throttling and workload noise, does not measure throughput or tail latency, and overrides G1 ergonomics without controlled experiments.

## 21. Common Mistakes When Reading G1 Logs

| Mistake | Why Is It Wrong? | Correct Reading |
| --- | --- | --- |
| "G1 arrived in Java 10" | G1 existed earlier and became default in common HotSpot builds in JDK 9 | Java 10 improved container awareness |
| "`GC(7)` means seven collections on this line" | It is an event ID | Correlate all lines sharing that ID |
| "A `gc,start` line and a `gc` line are two separate GCs" | One event prints multiple lines | Count summary lines or distinct GC events |
| "`7M->2M(34M)` means `-Xmx34m`" | 34M is committed heap in that log | Check `-Xmx` separately |
| "GC freed 5M so OS RSS must drop 5M" | Heap used differs from committed heap and cgroup RSS | Inspect container memory metrics |
| "`Real=0.00s` means a 0ms pause" | CPU time lines are rounded | Use the ms duration on the pause summary line |
| "4 active CPUs means 4 workers run in every GC" | G1 selects workers per phase/ergonomics | Inspect `gc,task`/`gc,init` |
| "`Concurrent Workers` always equals `Parallel Workers`" | Two distinct policies | Observe each value |
| "`MaxGCPauseMillis=200` is a 200ms SLA" | Only a soft goal | Measure the pause distribution |
| "No Full GC = no memory issue" | Kernel OOMKill / native memory leaks can still happen | Inspect memory cgroup metrics |
| "Exit 137 = Java OOME" | 137 usually reflects SIGKILL | Check Kubernetes reason/events |
| "`OOMKilled` definitely leaves a heap dump" | Kernel kill bypasses Java OOME hooks | Diagnose with cgroups/kernel logs |
| "Changing container memory limit updates `-Xmx`" | Explicit heap max is not updated from YAML | Separate VM flags from kernel caps |
| "`ActiveProcessorCount` changes actual CPU quota" | Flag only affects the JVM's processor count | Check `cpu.max` |
| "Memory request = hard memory limit" | Request guides scheduling | Read limits/cgroups |
| "CPU request 500m ensures the JVM sees 1 CPU" | Shares/weight are not hard quotas; JDK 19 changed defaults | Measure JVM and real quota |
| "Growing Old regions means a leak" | Could be promotions or uncollected marking cycles | Check post-GC live set and heap dump |
| "Humongous = any large object" | Threshold is **region size/2** | Check region size and object allocation |
| "Evacuation failure always kills the JVM" | Fallback/retry paths exist | Check subsequent events and heap pressure |
| "20 log events suffice for production p99" | Sample size is far too small | Collect many samples under real workloads |
| "One regex parser works across every JDK" | Log formats evolve | Maintain version-tested parsers and fixtures |
| "Legacy JDK 8 logging flags are still best" | Unified logging `-Xlog` is current | Use `java -Xlog:help` |
| "Shrinking young gen with `-Xmn` always lowers pauses" | G1 needs freedom to size the young set | Prefer defaults, heap budget, and pause goal |
| "Every Full GC is caused by exhausting `-Xmx`" | Can stem from explicit GC, late marking, humongous, policy | Inspect cause and context |
| "Changing live limits guarantees immediate G1 pool resize" | No general guarantee exists | Observe on the actual JDK/container |

## 22. QA Checklist and Recommended Checks

- [ ] Read **`java -version`** accurately and observed **`Using G1`** in the log.
- [ ] Checked `-Xlog:help` as needed for tags/levels/decorators.
- [ ] Ran `G1ResourceLogLab` compiled with **`javac --release 10`**.
- [ ] Both CPU1/CPU4 runs completed all 2880 chunks, 360MiB total allocations, and checksum verification.
- [ ] Both **separate** runs kept `-Xms32m` and `-Xmx96m` constant.
- [ ] Init logs showed `available CPUs` and `Parallel Workers` without assuming all GC threads scale identically.
- [ ] Understood `7M->2M(34M)`: before/after used and committed heap, not max heap.
- [ ] Inspected `gc,heap` for Eden/Survivor/Old/Humongous.
- [ ] Distinguished `Pause Young` from `Pause Full` and concurrent events.
- [ ] Understood `User/Sys/Real` and did not immediately attribute high Real time to CPU throttling.
- [ ] Compiled `G1LogInspector` and parsed both generated log files.
- [ ] Ran `G1LogParserFixture` with **2 Young / 1 Full**, confirming parser test PASS.
- [ ] Distinguished synthetic fixtures from real logs with variable pause counts.
- [ ] Compiled `G1LiveLimitObserver`; did not hard-code a specific `gc-count` expectation.
- [ ] Checked `MaxRAMPercentage` and **small-heap ergonomics** before computing ratios.
- [ ] If using a Linux container, read cgroup `cpu.max`/`cpu.stat`/`memory.max`/`memory.events`.
- [ ] If testing live limit updates, recorded `docker inspect` before/after and isolated the test container.
- [ ] Did not mistake `-XX:ActiveProcessorCount` for changing kernel CPU quota.
- [ ] Did not mistake `-Xmx` for total container memory limit.
- [ ] Did not deliberately induce OOMKill on a shared host or cluster for this lab.
- [ ] Did not use legacy `PrintGCDetails`/`PrintGCTimeStamps` in place of `-Xlog` on modern JDKs.
- [ ] Did not claim Docker/Linux verification using only Java-flag evidence on Windows.
- [ ] Aligned flags and documentation with the currently operated JDK rather than treating historical Java 10 defaults as permanent.
- [ ] Drew performance conclusions only after collecting multiple measurements, workload metrics, and synchronized cgroup telemetry.

## 23. Self-Check Questions

1. Was G1 introduced in Java 10 or earlier?
2. How does `-Xlog:gc*=info` differ from `-Xlog:gc`?
3. Is `GC(9)` in the log an event ID or the GC thread count?
4. What four values must be understood in `7M->2M(34M) 0.881ms`?
5. Does `(34M)` prove `-Xmx` is 34MiB?
6. Does `Parallel Workers: 4` mean every collection always uses 4 workers?
7. Does `Concurrent Workers` always equal `Parallel Workers`?
8. When can `User` exceed `Real`?
9. Does `Real=0.00s` in `gc,cpu` prove a 0ms pause?
10. When the container memory hard limit drops sharply, does explicit `-Xmx` automatically shrink?
11. Does `-XX:ActiveProcessorCount=2` alter cgroup `cpu.max`?
12. Does a `1.5` CPU quota allow `Runtime.availableProcessors()` to return 1.5?
13. Does `Pause Young (Mixed)` mean collecting the entire Old generation?
14. When can G1 execute a Full GC?
15. What is the threshold for a humongous object relative to a G1 region?
16. Is `-XX:MaxGCPauseMillis=200` a hard guarantee?
17. Does `-XX:MaxRAMPercentage=25` with `MaxRAM=256m` guarantee a 64MiB heap?
18. Why is observing rising `Old regions` alone insufficient to diagnose a leak?
19. Why does `G1LogInspector` not count `Concurrent Mark Cycle`?
20. Why does `G1LogParserFixture` have a Full GC while the live lab run might not?
21. Is exit code 137 alone proof that a container was `OOMKilled`?
22. Does a successful `docker update` mean JVM GC worker pools automatically resize?
23. Why can two JVMs with `-Xmx96m` under 384MiB and 768MiB memory limits produce very similar G1 logs?
24. When comparing G1 performance, why do you need both cgroup throttling metrics and application latency?

**Answers:**

1. G1 existed earlier and became the default collector in common HotSpot builds in **Java 9**; Java 10 improved container awareness.
2. `gc*` selects all tag sets containing `gc` such as `gc,heap`/`gc,init`/`gc,cpu`, giving much more detail.
3. **Event ID**.
4. Heap used before, heap used after, committed heap, and pause duration.
5. No; `-Xmx` is the JVM's separate maximum heap setting.
6. No; event-level worker counts can vary.
7. No. In the CPU1/CPU4 test, `Concurrent Workers` remained 1 in both.
8. Multiple GC threads consume CPU in parallel, so total user CPU time can exceed wall-clock elapsed time.
9. No; CPU time logs are rounded — read the pause summary in ms.
10. Not guaranteed; when `-Xmx` is explicit, kernel cap and JVM heap limit are separate controls.
11. No; it overrides the processor count the JVM uses for ergonomics.
12. No; the Java API returns an **`int`**.
13. No; Mixed selects some candidate old regions alongside young regions.
14. When G1 needs a fallback, such as allocation/evacuation pressure or an explicit GC trigger.
15. **Size greater than or equal to half a region**.
16. No, only a soft target.
17. No; small-heap ergonomics/`MinRAMPercentage` can alter the result.
18. Old can grow from normal promotions/unfinished marking cycles without proving permanent live-set growth.
19. The narrow-purpose parser only matches Pause Young/Full summary lines.
20. The fixture is **synthetic test data for the parser**, not a real runtime event log.
21. No; 137 usually indicates SIGKILL — check Kubernetes reason/events.
22. No; this behavior must be measured on the target runtime/container version.
23. Both share the same explicit max heap; as long as the container has enough memory headroom, G1 behavior may stay nearly unchanged.
24. GC logs do not directly measure kernel CPU throttling or full end-to-end latency/throughput.

## 24. Current Official Sources

- **Oracle JDK 25 — Garbage-First (G1) Garbage Collector: internals, pauses, mixed, humongous, evacuation failures:** https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html
- **Oracle JDK 25 — Garbage-First Garbage Collector Tuning: general recommendations, Full GC, and User/Sys/Real:** https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html
- **Oracle JDK 25 — Garbage Collector Implementation: G1 log lines and phase distinctions:** https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html
- **Oracle JDK 25 — `java` command, `-Xlog`, `ActiveProcessorCount`, `MaxRAMPercentage`, `MinRAMPercentage`, and container support:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **OpenJDK JEP 248 — Make G1 the Default Garbage Collector (Java 9):** https://openjdk.org/jeps/248
- **OpenJDK — JDK-8146115, Linux container CPU/memory awareness in Java 10:** https://bugs.openjdk.org/browse/JDK-8146115
- **OpenJDK — JDK-8230305, cgroups v2 support in newer JDKs:** https://bugs.openjdk.org/browse/JDK-8230305
- **Oracle JDK 19 Release Notes — CPU shares removed from active CPU calculation by default (JDK-8281181):** https://www.oracle.com/java/technologies/javase/19-relnote-issues.html
- **Linux kernel — Control Group v2: `cpu.max`, `cpu.stat`, `memory.max`, `memory.events`:** https://docs.kernel.org/admin-guide/cgroup-v2.html
- **Kubernetes — Resource Management for Pods and Containers, CPU throttling, and reactive memory OOM kills:** https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- **Oracle Java SE 25 — `Runtime` and `availableProcessors()`/`maxMemory()`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html
- **Oracle Java SE 25 — `GarbageCollectorMXBean` and `getCollectionCount()`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html

**Conclusion:** When resources change, read **G1 logs alongside JVM flags, cgroup CPU/memory metrics, and the application workload**. `GC(n)` links lines belonging to the same event; `Pause Young/Mixed/Full` indicates activity type; `7M->2M(34M)` reports **Java heap used before/after and currently committed**, not memory limit or `-Xmx`; `gc,init` shows worker setup at startup; `User/Sys/Real` helps spot CPU scheduling issues but does not prove throttling by itself. Changing **JVM CPU/heap flags across two launches** and **changing cgroup limits while a JVM is running** must be evaluated separately. Never conclude good/bad G1 performance or a leak from a single lab run; rely on **repeated measurements, application metrics, and official docs for your current JDK**.