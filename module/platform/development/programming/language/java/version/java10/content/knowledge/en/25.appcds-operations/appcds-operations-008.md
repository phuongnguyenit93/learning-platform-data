# CDS Logs for Verifying Classes Are Loaded from a Shared Archive

## 1. Operational Question to Answer

When enabling **Class Data Sharing (CDS)** or **Application Class-Data Sharing (AppCDS)** in the HotSpot JVM, the key question is not merely "does the archive file exist?" but:

**"In this launch, was a specific application class actually loaded from the shared class data archive, or was it still loaded from the JAR?"**

AppCDS was introduced in **Java 10** via **JEP 310**. It stores pre-prepared class metadata in an archive so compatible JVMs can memory-map and reuse it. CDS/AppCDS remains in active use in modern JDKs alongside newer **AOT cache** capabilities. This lesson belongs to **AppCDS Operations**, focusing on **CDS logs to verify classes load from the shared archive**, rather than only explaining archive theory.

Commonly confused facts:

- An `app.jsa` file **existing** does not ensure runtime **used it**.
- The JVM **opening/memory-mapping an archive successfully** does not prove **every application class** loaded from that archive.
- Core JDK classes may use the **default CDS archive** while application classes **still load from the JAR**.
- The **archive creation** run and **archive usage** run may differ in JDK, JAR, classpath, flags, or workload.
- The application producing correct stdout **does not prove** the archive was used; CDS is an optimization and must never change business output.
- One faster run **is not sufficient proof** that AppCDS works: filesystem cache, CPU, network, frameworks, and JIT also affect timing.

To draw reliable conclusions, combine two sources:

1. **`-Xlog:cds`**: information on which archive the JVM opens, checks, and maps, and why it can or cannot be used.
2. **`-Xlog:class+load`**: information on **each loaded class** and that class's **source**. This is direct evidence for checking "did class X come from the shared archive?".

On HotSpot/JDKs supporting **AOT cache**, `-Xlog:aot` also tracks AOT cache usage. Do not equate AOT logs with AppCDS per-class logs; verify according to the exact mechanism and JDK version in use.

### Learning Objectives

After this lesson, you can:

- Distinguish **JDK CDS** from **application AppCDS** when reading logs.
- Interpret `source: shared objects file`, `source: shared objects file (top)`, and `source: file:/.../app.jar`.
- Enable Unified Logging properly with `-Xlog:cds=info` and `-Xlog:class+load=info`.
- Build a JAR, create a dynamic archive, replay with logging, and compare against `-Xshare:off` using a **runnable Java 17+ example**.
- Know what to conclude when a class name **appears or is absent** in logs.
- Distinguish verifying **archive opened**, **archive mapped**, **specific class loaded from archive**, and **performance improved**.
- Diagnose discrepancies caused by classpath, JDK build, archive, flags, modules, and containers.
- Reduce noise/configure log rotation, protect internal path details, and write properly scoped technical reports.
- Understand the role of AOT cache from JDK 24+ and modern logging on JDK 25+.

## 2. Ladder of Evidence: From File on Disk to Shared Class

The following levels of evidence are **not equivalent**:

~~~text
demo.jsa file exists
         |
         v
JVM attempts to open demo.jsa
         |
         v
JVM opens and maps eligible archive regions
         |
         v
Application class X is loaded from shared archive
         |
         v
Application achieves measured startup/RAM savings
~~~

| Evidence | Only Allows Concluding |
| --- | --- |
| `demo.jsa` exists | An archive file was present at check time. |
| `cds` log says `Opened archive ...demo.jsa` | The JVM succeeded in opening that archive file. |
| `cds` log says archive regions were mapped | Certain archive regions mapped successfully. |
| `class+load` log for **class X** says `source: shared objects file (top)` | Class X in this run loaded from the **top/dynamic archive** per that HotSpot log format. |
| `class+load` log for **class X** says `source: shared objects file` | Class X loaded from a shared archive; identify whether it is base/static in that configuration. |
| `class+load` log for **class X** says `source: file:/.../app.jar` | Class X came from the JAR via normal loading in that run. |
| One faster run | **Insufficient** to confirm per-class loading source or a stable improvement rate. |

**Core rule:** When asked to **"verify class X used the shared archive,"** take the **loading event for class X** in `class+load` as primary evidence. `cds` logs provide supporting evidence on archive status, not a substitute for per-class events.

### 2.1. Why Can Logs for `java.*` Classes Be Misleading?

Modern JDKs usually include a default CDS archive. Output like:

~~~text
[info][class,load] java.lang.Object source: shared objects file
[info][class,load] java.lang.String source: shared objects file
~~~

only confirms certain **JDK classes** came from the shared archive. It **does not confirm** application classes like `com.company.*` or `demo.*` used AppCDS.

If at the same time you see:

~~~text
[info][class,load] com.example.Main source: file:/.../app.jar
~~~

then `com.example.Main` **was loaded from the JAR**, even though JDK classes used CDS successfully.

## 3. Unified Logging: Active Flags to Use

HotSpot uses **JVM Unified Logging** with general syntax:

~~~text
-Xlog:<tag-selector>=<level>:<output>:<decorators>:<output-options>
~~~

Main components:

| Component | Purpose | Example |
| --- | --- | --- |
| `tag-selector` | Selects message categories. | `cds`, `class+load`, `aot`. |
| `level` | Log verbosity level. | `info`, `debug`, `trace`. |
| `output` | Console or file. | `stdout`, `stderr`, `file=cds.log`. |
| `decorators` | Timestamp, level, tags, etc. | `uptime,level,tags`. |
| `output-options` | File limits and rotation. | `filecount=5,filesize=10M`. |

Basic commands:

~~~bash
java -Xlog:cds=info -cp demo.jar CdsLogProof
java -Xlog:class+load=info -cp demo.jar CdsLogProof
~~~

Single command capturing both logs into separate files:

~~~bash
java -XX:SharedArchiveFile=demo.jsa -Xlog:cds=info:file=cds-use.log -Xlog:class+load=info:file=class-use.log -cp demo.jar CdsLogProof
~~~

Notes:

- `cds` is the tag for Class Data Sharing activity.
- `class+load` is a **combination of two tags** `class` and `load`; the plus sign is significant in selectors.
- Level `info` is suitable for verifying class loading sources in demos.
- `debug` provides more detail, at the cost of larger logs.
- Do not leave `-Xlog:all=trace` enabled long-term just to find one class.
- These commands apply to **HotSpot/OpenJDK** with its unified logging framework, not a guarantee that every other vendor's JVM supports identical syntax.

### 3.1. Querying Which Tags/Levels Your JVM Supports

~~~bash
java -Xlog:help
~~~

Lists tags, levels, decorators, and output options **actually supported by that JVM binary**. Use it when deploying to a JDK/VM different from your dev machine.

### 3.2. Do Not Use Legacy Replaced Logging Flags

In modern HotSpot, `-Xlog:class+load=info` is the right choice for tracing class loads. Legacy logging flags replaced by Unified Logging may no longer be accepted. This lesson **does not** use removed flags as operational solutions.

### 3.3. Understanding a Log Line's Format

A line observed on JDK 24:

~~~text
[0.036s][info][class,load] CdsLogProof source: shared objects file (top)
~~~

Meaning:

- `0.036s`: elapsed time since JVM startup; varies across runs.
- `info`: log level.
- `class,load`: tag set.
- `CdsLogProof`: loaded class name.
- `source: shared objects file (top)`: class source is the **dynamic/top shared archive** in the experiment.

**Do not assert timestamps, exact ordering of all lines, memory addresses, or absolute paths** in cross-platform tests. Class name + loading source + exact run context provide far stronger proof.

## 4. Interpreting the Three Important `source` Types

### 4.1. `source: shared objects file`

Example:

~~~text
java.lang.Object source: shared objects file
~~~

Indicates the class came from a CDS archive. In a HotSpot **base + top** setup, the label **without `(top)`** typically refers to the base/static archive.

**Do not write a rule saying:** "every class with `source: shared objects file` is only a JDK class." A **static archive built for an application** can also hold application classes; inspect the archive topology/configuration to know the source. The label alone proves **shared archive**.

### 4.2. `source: shared objects file (top)`

Example:

~~~text
CdsLogProof source: shared objects file (top)
CdsLogProof$Worker source: shared objects file (top)
~~~

This is the characteristic indicator of the **dynamic/top archive** on the verified JDK 24 runtime. If that class belongs to the demo JAR, this is **direct AppCDS proof for that specific class**.

However, do not generalize "every JDK and every archive type must print `(top)`." A static archive holding application classes can report a different source format.

### 4.3. `source: file:/.../demo.jar`

Example:

~~~text
CdsLogProof source: file:/.../demo.jar
~~~

Means the class loaded normally from the file/JAR in that run. **Not a functional error**; the JVM still executes correctly. If your goal is AppCDS optimization for that class, investigate why it was not loaded from the archive.

Classes from the module image or custom class loaders may show other sources; do not hardcode log parsers to treat any source outside these three labels as an error.

### 4.4. Lambda/Generated Classes Can Make Tests Brittle

If a program uses Stream lambdas, logs may contain names like:

~~~text
CdsLogProof$$Lambda/... source: shared objects file (top)
~~~

Names, indices, address suffixes, and loading sources **can vary** across JDKs, VM flags, and optimizations. For more stable verification, pick **explicitly defined application classes**, such as `CdsLogProof` or `CdsLogProof$Worker`.

## 5. Java 17+ Lab: Source, JAR, Archive, Logs, and Control Run

This is a standalone program, **compiled and run on HotSpot JDK 24**. The exercise builds a dynamic archive, uses the archive, and runs a control check with CDS disabled. Beyond the JDK, no extra libraries are needed.

### 5.1. Create `CdsLogProof.java`

~~~java
import java.util.List;

public class CdsLogProof {
    static final class Worker {
        static String label() {
            return "ready";
        }
    }

    public static void main(String[] args) {
        var ids = List.of(2, 3, 5);
        int total = ids.stream()
                .mapToInt(Integer::intValue)
                .sum();

        System.out.println("status=" + Worker.label());
        System.out.println("total=" + total);
    }
}
~~~

Expected stdout when run properly:

~~~text
status=ready
total=10
~~~

These two lines reflect **application logic**, not CDS evidence. Class sharing proof resides in the JVM log files in subsequent steps.

### 5.2. Compile and Package into a JAR

Linux/macOS:

~~~bash
mkdir -p classes
javac -encoding UTF-8 -d classes CdsLogProof.java
jar --create --file demo.jar -C classes .
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory classes -Force | Out-Null
javac -encoding UTF-8 -d classes CdsLogProof.java
jar --create --file demo.jar -C classes .
~~~

`javac` emits the main class and nested class inside `classes`. `jar` packages them into `demo.jar`.

**Why use a JAR instead of `-cp classes`?** Current CDS documentation specifies restrictions on classpaths/module paths during archive creation, including **non-empty directories**. Using an immutable JAR keeps the demo simple and avoids relying on class loading paths unsupported in specific archive scenarios.

Inspect entries:

~~~bash
jar --list --file demo.jar
~~~

You will see the class files, including `CdsLogProof.class` and `CdsLogProof$Worker.class`.

### 5.3. Normal Run

~~~bash
java -cp demo.jar CdsLogProof
~~~

Stdout:

~~~text
status=ready
total=10
~~~

Modern JDKs may **already use the default CDS archive** for JDK classes at this step; "normal run" does not imply "CDS is completely off."

### 5.4. Create Dynamic AppCDS Archive

~~~bash
java -XX:ArchiveClassesAtExit=demo.jsa -cp demo.jar CdsLogProof
~~~

On supported JDKs, the JVM writes a **dynamic archive** when the application exits normally. Using the default base archive, the top archive only needs to record eligible classes missing from the base.

Verified result on JDK 24:

- Exit code `0`.
- `demo.jsa` file created.
- Stdout remains `status=ready`, `total=10`.

**Limitation:** Successful file creation does not prove every class in the JAR was archived. Only classes triggered and eligible have a chance to be written.

### 5.5. Run with Archive and Both Log Streams Enabled

~~~bash
java -XX:SharedArchiveFile=demo.jsa -Xlog:cds=info:file=cds-use.log -Xlog:class+load=info:file=class-use.log -cp demo.jar CdsLogProof
~~~

The program continues printing:

~~~text
status=ready
total=10
~~~

The two files play distinct roles:

- `cds-use.log`: confirms archive open/mapping status.
- `class-use.log`: inspects the source of each loaded class.

**Do not re-run `-XX:ArchiveClassesAtExit` in the verification step and treat training logs as production logs.** This is a **separate runtime run** using `-XX:SharedArchiveFile`.

### 5.6. Filtering Logs on Linux/macOS

~~~bash
grep 'CdsLogProof' class-use.log
grep 'java.lang.Object' class-use.log
grep -E 'Opened archive|Mapped' cds-use.log
~~~

Windows PowerShell:

~~~powershell
Select-String -Path class-use.log -Pattern 'CdsLogProof'
Select-String -Path class-use.log -Pattern 'java.lang.Object'
Select-String -Path cds-use.log -Pattern 'Opened archive|Mapped'
~~~

**Actual log excerpt verified on JDK 24**, with timestamps and machine paths elided:

~~~text
[info][class,load] CdsLogProof source: shared objects file (top)
[info][class,load] CdsLogProof$Worker source: shared objects file (top)
[info][class,load] java.lang.Object source: shared objects file
[info][cds] Opened archive .../classes.jsa.
[info][cds] Opened archive .../demo.jsa.
~~~

The `Opened archive` lines come from `cds-use.log`, while `source` lines come from `class-use.log`. They need not appear in the exact order shown above in the original files.

Correct conclusion: **CdsLogProof and Worker loaded from the dynamic/top shared archive in the test run**, while `java.lang.Object` came from the base shared archive. The mapping logs confirm the JVM opened the relevant archives.

### 5.7. Control Run with `-Xshare:off`

~~~bash
java -Xshare:off -Xlog:class+load=info:file=class-off.log -cp demo.jar CdsLogProof
~~~

Stdout remains:

~~~text
status=ready
total=10
~~~

However, in `class-off.log`, observed sources for application classes switch to:

~~~text
[info][class,load] CdsLogProof source: file:/.../demo.jar
[info][class,load] CdsLogProof$Worker source: file:/.../demo.jar
~~~

This is a **meaningful control comparison**: identical JAR and code produce identical output, while the class loading source changes. Without `-Xshare:off`, an app running successfully is insufficient to conclude the archive worked.

### 5.8. Verification Summary Table

| Activity | Tested JDK 24 Outcome |
| --- | --- |
| Compile with `javac` | Succeeded. |
| Package `demo.jar` | Succeeded. |
| Create `demo.jsa` via `ArchiveClassesAtExit` | Exit code 0, file exists. |
| Replay with `SharedArchiveFile` | Exit code 0, stdout matches. |
| `cds-use.log` | Shows `Opened archive` for base archive and `demo.jsa`. |
| `class-use.log` | Main and nested classes show `source: shared objects file (top)`. |
| `class-use.log` | `java.lang.Object` shows `source: shared objects file`. |
| `class-off.log` | Application classes show `source: file:/.../demo.jar`. |
| Stdout across train/use/off | Consistently two lines `status=ready` and `total=10`. |

In this test, all steps were automatically verified with **exit code 0**. On another JVM/JDK/OS, **timestamps, log ordering, base archive filenames, virtual addresses, and paths** may differ; read actual logs rather than copying the test machine's output.

## 6. Reading `cds` Logs: Opening a File Does Not Mean Class X Used It

Some lines in `cds-use.log` may look like:

~~~text
[info][cds] trying to map .../classes.jsa
[info][cds] Opened archive .../classes.jsa.
[info][cds] trying to map .../demo.jsa
[info][cds] Opened archive .../demo.jsa.
[info][cds] Mapped static region #1 ... (ReadOnly)
~~~

This proves the JVM **attempted to open and map the archives**. Even so, you must still inspect **`class+load`** for target classes.

Responsibility matrix:

| Question You Are Asking | Log Source to Check |
| --- | --- |
| Did the JVM open the right `demo.jsa`? | `-Xlog:cds=info`. |
| Did the JVM map the archive regions? | `-Xlog:cds=info`, escalate to `debug` if needed. |
| Did class X load from JAR or shared archive? | `-Xlog:class+load=info`. |
| Did X come from the dynamic top archive? | `class+load`, look for X with `source: shared objects file (top)`. |
| Is the JDK only using the base archive? | `cds` to check topology, `class+load` to inspect app classes. |
| Is the new AOT cache on JDK 25+ usable? | `-Xlog:aot` and AOT docs for that JDK. |
| Did startup improve significantly? | Dedicated benchmark, not inferred from class source logs. |

**An accurate conclusion must specify:** which class, which JVM instance, which launch command, which JDK build, and which loading source appeared in the log.

### 6.1. Do Not Equate "Loaded from Shared Archive" with "Metadata Shared in Physical RAM"

CDS stores prepared class data in an archive and the runtime can memory-map it. Class loading logs confirm the **class source**; they do not measure how many **physical pages** are shared with another JVM.

With multiple processes, use metrics such as RSS/PSS/private mappings via OS tools when analyzing memory footprint. Never translate a single log line into "saved exactly X MiB."

## 7. What If the Application Class Is Missing from the Log?

Suppose:

~~~bash
grep 'com.example.ReportService' class-use.log
~~~

returns no lines. That means **no evidence yet**, not necessarily "ReportService wasn't archived."

Possibilities:

1. The workload did not execute code using this class, so the class **has not loaded yet**.
2. You are inspecting logs from a **different JVM** or different time window.
3. Logging was enabled at the wrong level/tag, or attached after the class loaded.
4. The log file is at another path, rotated out, or truncated by a log collector.
5. Incorrect class name: nested classes use `$`, lambdas have generated names.
6. Another classloader/framework layer generated a class name you didn't anticipate.

**Procedure:** trigger a workload guaranteed to use the class, observe a class-load event for it, and only then examine `source`. With no event at all, there is insufficient evidence to conclude **from archive** vs. **from JAR**.

### 7.1. What If the App Class Event Exists, but Source Is JAR?

Then you can accurately state: "In the observed run, this class loaded from the JAR." However, root causes vary:

- The app archive **lacks the class** because the training run never triggered it.
- The archive was skipped due to JDK/JAR/classpath changes.
- Classloader/agent/custom loading was ineligible to use the archived copy.
- Startup flags did not actually pass the app archive.
- The class was transformed or hit another HotSpot constraint.

At this point, read **`cds` logs** to investigate why. Do not assume a single cause like "corrupted archive."

### 7.2. What If Only `java.lang.Object` Appears from the Shared Archive?

You can state **base CDS is active for this class**; there is not yet evidence that application AppCDS is active. Filter additionally for application class names and check whether the top archive opened.

### 7.3. What If the App Runs Fine Even Though the Archive Wasn't Used?

Many JVM configurations allow **fallback** to normal loading. This can be intentional behavior to keep the application running when a cache is incompatible. Distinguish **availability** goals from **startup optimization** goals.

## 8. Logs from **Training** Runs and **Usage** Runs Differ

| Phase | Example Command | What to Verify |
| --- | --- | --- |
| Create archive | `-XX:ArchiveClassesAtExit=demo.jsa` | Archive is written after a workload; a valid file exists to test. |
| Use archive | `-XX:SharedArchiveFile=demo.jsa` | Did the JVM open/map the right archive, and do individual classes show archive sources? |
| Control | `-Xshare:off` | App still runs properly with normal sources; used for benchmark comparisons. |

Common mistake: inspecting `class+load` logs of the **training run** and reporting "production loaded class X from the archive." Those are two separate processes in two separate phases.

Nor can you infer "a class loaded during training is guaranteed to be archived" — inclusion in the archive still depends on HotSpot eligibility rules and environment.

### 8.1. Keep Logs from Each Phase in Separate Files

If training logs are needed:

~~~bash
java -Xlog:cds=info:file=cds-train.log -XX:ArchiveClassesAtExit=demo.jsa -cp demo.jar CdsLogProof
~~~

When using:

~~~bash
java -XX:SharedArchiveFile=demo.jsa -Xlog:cds=info:file=cds-use.log -Xlog:class+load=info:file=class-use.log -cp demo.jar CdsLogProof
~~~

Do not reuse the same log file across runs if doing so makes it hard to tell which command or timestamp produced which messages.

## 9. Conditions That Invalidate an Archive

AppCDS archives are tightly bound to the **JDK build and application contents**. Check these when logs show no shared source:

| Factor | Risk | How to Verify |
| --- | --- | --- |
| **JDK build** | A different build may not accept the old archive. | Check actual JDK and CDS logs; regenerate on JDK change. |
| **JAR** | Content changes break metadata match. | Keep JAR immutable after dump; check digest/version. |
| **Classpath** | Wrong order/entries or unsupported path layout. | Inspect actual startup command and JDK restrictions. |
| **Module path/options** | Inconsistent module graph/options. | Compare options between train and use. |
| **OS/CPU** | Archive depends on platform/runtime. | Build/test in an environment matching deployment. |
| **Classloader/agent** | Transformed or custom-loaded classes may skip archive. | Check class source events and loader/agent logs. |
| **Archive permissions/path** | Unreadable file or missing container mount. | Read errors in `cds` log; check permissions. |
| **VM flags** | Some flags disable CDS or narrow scope. | Check compatibility logs and Java launcher docs. |

These are **categories to investigate**, not a claim that every change in the table fails on every JDK.

### 9.1. `-Xshare:auto`, `-Xshare:on`, and `-Xshare:off`

| Flag | Behavior | Suitability |
| --- | --- | --- |
| `-Xshare:auto` | Uses archive if suitable, proceeds normally if unusable. | Usually appropriate for production; modern JDKs enable CDS automatically. |
| `-Xshare:on` | Forces CDS usage; exits JVM if unusable. | QA/fail-fast diagnostics, **not a production default**. |
| `-Xshare:off` | Disables CDS. | Benchmark baselines and class-loading investigations. |

Oracle documentation warns `-Xshare:on` can cause startup failures when archives or VM options are incompatible. Do not put production at risk of failing to start just to force an optimization.

### 9.2. Static Archive vs. Dynamic/Top Archive

A **base/static** archive can store both JDK classes and application classes depending on how it was built. A **dynamic/top** archive adds classes observed during a training run on top of a base. When using a top archive, you can often pass only:

~~~bash
java -XX:SharedArchiveFile=demo.jsa -cp demo.jar CdsLogProof
~~~

because the dynamic archive records corresponding base metadata per JDK documentation. When specifying two archives explicitly, the parameter takes `base.jsa:top.jsa` on Unix or `base.jsa;top.jsa` on Windows.

**Do not mistake** the `(top)` suffix in logs as a required string when using a **static archive** containing application classes.

## 10. When More Detailed Logs Are Needed and How to Control Noise

Start with `info` logging:

~~~bash
java -Xlog:cds=info -Xlog:class+load=info -cp demo.jar CdsLogProof
~~~

For puzzling mapping/compatibility errors, `-Xlog:cds=debug` can be used during a controlled reproduction. For large applications, logging all classes is voluminous, so write to a separate file with rotation.

### 10.1. Log Rotation Example

~~~bash
java -Xlog:class+load=info:file=classload.log:uptime,level,tags:filecount=5,filesize=10M -cp demo.jar CdsLogProof
~~~

Under Unified Logging, the last parameters **keep a bounded set of rotated log files**; verify syntax and support on your deployed JDK.

Note that `filecount=5` does not mean total logs never exceed 50 MiB under all conditions; the active file, rotation policy, and filesystem also play a part. The goal is preventing unbounded log growth.

### 10.2. Filter for Target Classes Without Losing Context

If you only need target classes:

~~~bash
grep 'CdsLogProof' class-use.log
~~~

When investigating why an archive went unused, **keep `cds-use.log` as well** to see warnings/errors logged prior to class loading.

Do not extract only the `source` line and immediately discard original logs without recording **JDK build, JVM flags, paths, timestamp, workload, and instance**. Archive diagnostics need a consistent body of evidence.

### 10.3. Log Security

Class-load logs can expose internal package names, JAR paths, installation directories, or usernames in paths. Restrict read access, limit retention, and **redact sensitive paths before sharing logs externally**. Archive checksums like CRC do not replace artifact provenance protection or access control.

## 11. Operating in CI/CD, Containers, and Multi-JVM Environments

In CI/CD, a container image can include both JAR and archive, yet verification must occur in the **final runtime image**:

1. Build an immutable JAR.
2. Create the archive with a compatible JDK/build.
3. Place the archive into the image with appropriate paths/permissions.
4. Run with the exact application flags used in the real environment.
5. Capture `cds` and `class+load` logs from the **exact process**.
6. Find target application classes and their `source`, and record the result.
7. Benchmark startup/footprint under fair comparison conditions.

Common container mistakes:

- Training in an image with a different JDK or architecture.
- `demo.jsa` located at a different path when the container runs.
- Entrypoint failing to forward JVM flags.
- Read-only filesystem preventing `cds-use.log` creation.
- Logs written inside the container while observability only scrapes stdout.
- Multiple pods and processes causing operators to inspect the wrong log.

**Do not use logs from a build machine as proof for production pods.** Verify the JVM running inside the actual deployment environment.

### 11.1. AppCDS and Multiple JVMs

Memory-mapped class metadata can share file-backed pages across **JVMs on the same host**. However, class source logs **do not measure** how many physical pages are shared.

Each process's RSS may count shared pages; summing RSS risks double-counting. On supported OSes, PSS/shared/private mappings assist analysis. Two containers on **two different hosts** never share physical RAM even when running the exact same JAR and archive.

### 11.2. Separating Startup Savings from Loading Evidence

Even after seeing:

~~~text
CdsLogProof source: shared objects file (top)
~~~

you only know **this class loaded from the top archive**. You cannot yet claim startup is 20% faster or RAM dropped by 100 MiB. Performance claims require repeated measurements with consistent CPU, memory, JDK, JAR, workload, cold/warm cache state, and a clear "application ready" milestone.

## 12. Modern JDKs: AOT Cache and `-Xlog:aot`

Java 10 CDS/AppCDS remains valuable knowledge, yet **`.jsa` dynamic archives** are not the whole startup optimization toolkit of modern JDKs.

- **JDK 24, JEP 483**: Ahead-of-Time Class Loading & Linking expands pre-prepared class loading/linking work.
- **JDK 25, JEP 514**: simplifies AOT cache creation with new command-line ergonomics.
- **AOT cache** covers a broader set of artifacts than traditional AppCDS; flags, cache files, and logs must match the **exact JDK release**.

Example commands **for JDK 25+ only**, not part of what was verified on JDK 24:

~~~bash
java -XX:AOTCacheOutput=app.aot -cp demo.jar CdsLogProof
java -XX:AOTCache=app.aot -Xlog:aot -Xlog:class+load=info -cp demo.jar CdsLogProof
~~~

Distinctions:

| Tool/Flag | Meaning |
| --- | --- |
| `-XX:ArchiveClassesAtExit=demo.jsa` | Creates a dynamic CDS archive via CDS workflow. |
| `-XX:SharedArchiveFile=demo.jsa` | Runs using a created CDS archive. |
| `-Xlog:cds` | Diagnoses CDS archives. |
| `-Xlog:class+load` | Inspects which source loaded each class. |
| `-XX:AOTCacheOutput=app.aot` | Creates an AOT cache via newer JDK workflow. |
| `-XX:AOTCache=app.aot` | Requests using an AOT cache. |
| `-Xlog:aot` | Diagnoses AOT cache usage status on supported JVMs. |

Do not claim every `aot` log line means a class came from `shared objects file (top)`. **An AOT cache is not a new name for the same `.jsa` file**, and how logs describe class loading can evolve as JDK optimizations deepen.

Modern Java launcher docs encourage configuring AOT in a fallback-capable mode suitable for production and using fail-fast mode when checking misconfigurations. Consult exact JDK/framework documentation before adopting this feature.

## 13. Sample Report Verifying Classes Loaded from an Archive

A solid operational report should have explicit scope:

~~~text
Runtime: HotSpot JDK 24.x (test environment)
Application JAR: demo.jar, unchanged between train/use
Archive: demo.jsa (dynamic/top)
Command: java -XX:SharedArchiveFile=demo.jsa ...
CDS log: opened base and demo.jsa
Classload evidence:
  CdsLogProof source: shared objects file (top)
  CdsLogProof$Worker source: shared objects file (top)
Baseline -Xshare:off:
  CdsLogProof source: file:/.../demo.jar
Functional stdout: identical across both runs
Conclusion: Two application classes loaded from the dynamic archive in the test run.
Not concluded: Does not claim all classes were archived or X% RAM was saved.
~~~

The report details reflect the demo actually run; for another application, substitute evidence from **that application's actual JDK, logs, classes, and workload**.

### 13.1. Reasonable "PASS" Criteria

For **per-class AppCDS verification**, a test suite may require:

- Archive creation completes and the file exists.
- The archived run exits cleanly.
- `cds` log confirms the expected archive opened/mapped.
- `class+load` log shows the **exact loaded application classes** with the matching shared archive source.
- The `-Xshare:off` control run still produces the same functional output.

**Do not** assert timestamps, hex addresses, temporary paths, or exact total class counts; those details are not stable contracts across HotSpot/JDK builds.

## 14. Common Mistakes to Avoid

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Seeing `demo.jsa` and concluding "CDS was used." | Runtime may never have opened the file. | Check `cds` logs at runtime. |
| Seeing `Opened archive` and concluding class X came from archive. | Opening an archive is not per-class evidence. | Check `class+load` for X. |
| Seeing only `java.lang.Object` from shared archive and reporting AppCDS succeeded. | That can be just the JDK's default CDS. | Check app classes, not just JDK classes. |
| Requiring every AppCDS log to contain `(top)`. | A static archive with app classes may not be a top layer. | Check archive topology. |
| Treating different app output with CDS on/off as normal. | CDS must never alter business semantics. | Investigate inputs, runtime state, or app bugs. |
| Using training run logs to report runtime state. | Two distinct processes. | Collect logs from the archive-using run. |
| Class missing from log means class fell back. | The class may never have loaded. | Trigger the workload and verify logging. |
| Treating `source: file:...jar` as a Java error. | That is the normal loading path. | Simply mark per-class AppCDS as unapplied. |
| Abusing `-Xshare:on` in production. | Incompatible archive can abort JVM startup. | Use auto; reserve fail-fast for QA as needed. |
| Leaving `-Xlog:all=trace` enabled long-term. | Huge logs, overhead, and info exposure. | Pick specific tags/levels and rotation. |
| Pinning lambda names and log timestamps. | JVM varies generated names/addresses/order. | Pick stable application class names. |
| Changing JDK/JAR after dump while keeping old archive. | Compatibility not guaranteed. | Rebuild archive and read fresh logs. |
| Treating CDS logs as a RAM savings measurement. | Shows neither shared physical pages nor heap. | Use benchmarks and OS memory metrics. |
| Using `-Xlog:cds` to verify all AOT optimizations. | AOT cache has a different scope. | Inspect `-Xlog:aot` on newer JDKs. |
| Sharing logs with internal paths publicly. | May expose app layout and account names. | Scrub paths and manage permissions/retention. |

## 15. Practice Exercises and Answers

### Exercise 1 — Only JDK Classes Shared

~~~text
java.lang.Object source: shared objects file
com.example.App source: file:/opt/app/app.jar
~~~

**Answer:** There is base CDS evidence for `Object`; `App` loaded from the JAR. **No** AppCDS evidence exists yet for `App`.

### Exercise 2 — Top Archive

~~~text
CdsLogProof source: shared objects file (top)
~~~

**Answer:** On the HotSpot runtime used in this lesson, `CdsLogProof` loaded from the dynamic/top shared archive **during the logged run**.

### Exercise 3 — Archive File Exists

You see `demo.jsa` on disk but have no runtime logs. Is that enough to conclude?

**Answer:** No. You must run with `-XX:SharedArchiveFile` and inspect `cds`/`class+load` logs.

### Exercise 4 — `Opened archive` Log

`cds-use.log` prints `Opened archive demo.jsa`, yet app classes show `source: file:/.../demo.jar`.

**Answer:** The JVM opened the archive, but those app classes **did not load from the archive** in that run; investigate app/classloader/classpath conditions if you want them optimized.

### Exercise 5 — Class Not Found

`grep ReportService class-use.log` returns nothing.

**Answer:** Insufficient information. Determine whether the class was actually loaded, whether logging was enabled on the right JVM/file, and whether the class name spelling is exact.

### Exercise 6 — Choosing the Log

To know where a specific class came from, choose `-Xlog:cds` or `-Xlog:class+load`?

**Answer:** `class+load` for **per-class source**. `cds` shows how the archive was validated/mapped. Combine both.

### Exercise 7 — Control Run

Running `-Xshare:off` produces the exact same stdout as running with the shared archive. What does that prove?

**Answer:** Functional behavior is identical with CDS off and on, as expected. To prove class loading sources differed, inspect the logs of each run.

### Exercise 8 — Fail-Fast

Should `-Xshare:on` be put on every production container?

**Answer:** Not by default. The JVM can fail startup when an archive mismatches; use auto/fallback policy in production and `on` for deliberate tests.

### Exercise 9 — Top or Static?

A static archive contains `com.example.Main`, and the log says `source: shared objects file` without `(top)`. Does that mean the class wasn't shared?

**Answer:** No. Output without `(top)` can still come from a shared static archive; check archive configuration/topology.

### Exercise 10 — Modifying JAR After Training

You rebuild the JAR while keeping the old `demo.jsa`.

**Answer:** Do not trust the archive to remain usable. Rebuild the archive with the matching JAR/JDK, then verify via runtime logs.

### Exercise 11 — Performance

A class log shows `source: shared objects file (top)`; can you state the application sped up by 25%?

**Answer:** No. The log only proves that class's loading source. Performance requires benchmarks with baselines and multiple runs.

### Exercise 12 — JDK 25+ AOT Cache

An application uses `app.aot`. Can every `aot` line be treated as per-class CDS evidence?

**Answer:** No. Read `-Xlog:aot` for cache status, check documentation for that specific JDK, and examine logged class sources appropriately; do not equate `.aot` with a `.jsa` top archive.

### Exercise 13 — Lambda

Logs show `CdsLogProof$$Lambda/0x...`. Should you assert that full name?

**Answer:** No. Generated class names and suffixes can change; pick stable application class names instead.

### Exercise 14 — Multiple Containers

Two containers on two hosts both log app classes coming from a shared archive. Does that mean they share the same physical RAM pages?

**Answer:** No. Only processes on the same host can share file-backed physical pages; each host has its own RAM. Logs prove class sources per JVM, not cross-host RAM sharing.

## 16. Final QA Checklist

- [ ] I am certain these logs come from the **runtime run using the archive**, not merely the training run.
- [ ] I recorded JDK build, JAR, archive path, VM flags, workload, and JVM instance.
- [ ] I picked **real application classes** as targets, not just a `java.*` class.
- [ ] I used `-Xlog:class+load=info` to verify the **source** of those classes.
- [ ] I used `-Xlog:cds=info` for archive status, without treating `Opened` as sufficient proof.
- [ ] I understand `source: shared objects file` and `source: shared objects file (top)` relative to topology.
- [ ] I understand `source: file:/...jar` means the class used the JAR source on that run.
- [ ] I do not conclude a class fell back without knowing whether it even loaded.
- [ ] I kept full original logs when investigating compatibility/errors.
- [ ] I tested `-Xshare:off` as a control and verified logic stayed unchanged.
- [ ] I avoided enabling `-Xshare:on` casually in production.
- [ ] I did not infer concrete performance gains solely from class source logs.
- [ ] I understand archives can depend on JDK/JAR/classpath/modules.
- [ ] I did not hardcode timestamps, absolute paths, or generated lambda names.
- [ ] I wrote logs to separate files with appropriate rotation and access permissions.
- [ ] I avoided leaking internal path info in logs unnecessarily.
- [ ] I verified inside the exact container/runtime image where the application runs.
- [ ] On newer JDKs, I distinguished AppCDS `.jsa` from AOT cache `.aot`.
- [ ] I stated precise conclusions: **class X came from archive Y in run Z**, without overstating scope.

## 17. Supported Official References

1. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): AppCDS added in Java 10.
2. [Oracle Java SE 25 — The java Command: Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing): static/dynamic archive guide and **direct verification with `-Xlog:class+load`**.
3. [Oracle Java SE 25 — The java Command: Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): `-Xlog` syntax, levels, tags, file output, decorators, rotation.
4. [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): archive mapping mechanism, `-Xshare:auto/on/off` flags, production cautions.
5. [Oracle Java SE 25 — The java Command: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): AOT cache flags, `-Xlog:aot`, and fallback behavior.
6. [OpenJDK JEP 341 — Default CDS Archives](https://openjdk.org/jeps/341): default archive included in JDK distribution builds.
7. [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): creating dynamic archives on top of a base archive.
8. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT capabilities in JDK 24.
9. [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): more ergonomic cache workflow in JDK 25.
10. [Oracle Java SE 25 — CDS classpath restrictions](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#restrictions-on-class-path-and-module-path): constraints when creating/reading archives.

**Conclusion:** In AppCDS operations, **an archive file existing** or an `Opened archive` log does not prove application classes were reused. To verify a **specific class**, inspect `-Xlog:class+load=info` during the **archive-using run** and look for `source: shared objects file` or `source: shared objects file (top)` matching the archive type. Use `-Xlog:cds=info` to see how archives open/map, `-Xshare:off` as a control, and `-Xlog:aot` for AOT cache on newer JDKs. Conclusions must be scoped to the exact class, JDK, JVM instance, and workload; performance requires an independent benchmark.
