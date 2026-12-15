# Sharing Read-Only Data Across Multiple JVM Processes With AppCDS

*Parent topic: AppCDS Foundations (Java 10). This Knowledge lesson explains the Class Data Sharing (CDS) and Application Class-Data Sharing (AppCDS) mechanisms that allow multiple JVM processes to map shareable class data pages in read-only mode, thereby potentially reducing memory cost and startup time. The focus is on **what is shared, what remains private to each process, how to set up/verify on modern JDKs, and practical limitations**. Complete examples are compatible with Java 17 and later.*

## 1. Core Summary

When you run two Java applications with two separate `java` commands, the operating system creates **two JVM processes**, each with its own virtual address space and Java heap. Normally, each JVM must handle loading and representing metadata for the many classes the application uses. If JVMs on the same host run a compatible set of classes, having every process keep its own private copy of all class data can cause duplication.

**CDS/AppCDS** addresses part of that duplication by storing pre-prepared class data in a **shared archive** (commonly a `.jsa` file). At startup, JVMs can **memory-map** the archive. Pages of the archive that can be mapped **read-only and shared** will be shared by the OS in RAM across processes, rather than creating a separate copy for each JVM.

Conceptual structure:

```text
                     ONE HOST / ONE OPERATING SYSTEM

       AppCDS archive: app.jsa (stored on filesystem)
                           |
                    memory mapping
                           |
            +--------------+--------------+
            |                             |
       JVM Process A                  JVM Process B
       +------------------+            +------------------+
       | Shared class     |            | Shared class     |
       | metadata pages   |<-- OS ---->| metadata pages   |
       | (RO), same       |            | (RO), same pages |
       | backing pages    |            |                  |
       +------------------+            +------------------+
       | Java heap A      |            | Java heap B      |
       | static state A   |            | static state B   |
       | threads, stack A |            | threads, stack B |
       | writable data A  |            | writable data B  |
       +------------------+            +------------------+
```

In the diagram, `RO` means *read-only*. This is a concept about **HotSpot memory pages and metadata**, not a feature allowing two applications to share arbitrary Java objects.

**Three key statements:**

1. **Shares read-only class data:** the OS can map the same archive pages into multiple JVMs on the same host.
2. **Does not share the application's Java heap:** mutable `static` variables, user session data, in-heap caches, threads, stacks, and processing state still belong to each process.
3. **Does not mean RAM drops by exactly archive size times process count:** only pages actually shared save corresponding physical memory; private portions, mapping overhead, and how the OS reports memory still affect totals.

## 2. Learning Objectives

After this lesson you can:

1. Explain the difference between CDS and AppCDS, including the JEP 310 context in Java 10.
2. Describe how a `.jsa` archive is memory-mapped and why multiple JVMs can share read-only pages.
3. Distinguish archived class metadata from the Java heap, `static` variables, objects, and per-process GC state.
4. Know why AppCDS can help applications start faster and reduce memory footprint when running multiple JVMs.
5. Create a dynamic AppCDS archive using `-XX:ArchiveClassesAtExit` on JDK 17+, then reuse it with `-XX:SharedArchiveFile`.
6. Verify application classes are actually loaded from the shared archive using `-Xlog:class+load=info` rather than just seeing the `.jsa` file exist.
7. Run multiple processes with the same archive and understand why each process's `static` variable outcome differs from shared metadata.
8. Know how to create a static CDS archive when needed, distinguishing the class-list/dump path from dynamic archives.
9. Identify limitations of JDK builds, classpath/JARs, modules, class loaders, JVM flags, and incompatible archives.
10. Read RSS/PSS/private memory metrics without falsely claiming every memory mapping is private RAM.
11. Organize read-only archive deployment, modification access controls, versioning, and fallback when upgrading applications.
12. Know when AppCDS **cannot** replace shared caches, IPC, or business data sharing.

## 3. How Do CDS and AppCDS Differ?

| Concept | Role | Typical Scope |
| --- | --- | --- |
| **CDS** — Class Data Sharing | Store and reuse prepared class data | Core runtime/JDK classes |
| **AppCDS** — Application Class-Data Sharing | Extends CDS to eligible application and library classes | Classes loaded from the application and dependency JARs |
| **Shared archive** | File containing a class representation the JVM can reuse when loading | Typically has `.jsa` extension |
| **Memory mapping** | OS maps a file region into the process's virtual address space | Read-only pages can be shared |
| **Dynamic CDS archive** | Supplementary archive creatable from classes loaded while the application runs | `ArchiveClassesAtExit` mechanism |
| **Static CDS archive** | Archive created by a separate dump step | `-Xshare:dump` with class-list when needed |

**Accurate historical milestones:**

- CDS for core classes existed before Java 10.
- **JEP 310 — Application Class-Data Sharing**, targeted to **Java 10**, extended sharing to application classes.
- **JDK 12** provided a pre-packaged default CDS archive in many distributions, making CDS usage for core classes largely automatic.
- **JEP 350 — Dynamic CDS Archives**, implemented since **JDK 13**, simplified building archives for application classes by saving them when the process exits.
- On JDK 17+ and many modern JDKs, both default CDS and AppCDS remain useful. There is no need to use commercial/configuration flags described in very old AppCDS guides.

**Do not say AppCDS only works properly on Java 10.** That was when JEP 310 launched the feature; creation methods, support scope, and optimizations continued to evolve in subsequent releases.

## 4. What Data Is Actually Shared?

### 4.1. Class metadata: the subject of sharing

When loading a class, HotSpot processes bytecode, the constant pool, class structure, class relationships, and related metadata. A CDS/AppCDS archive contains **certain class data in a form the JVM can reuse faster** than processing everything from JARs or the runtime image.

Eligible archived metadata pages can be mapped from the **same archive file** into the address space of multiple JVMs. Read-only pages do not need private copies when JVMs only *read* them.

For example, suppose two Java services use the same base libraries and a shared JAR. If both can use **the same compatible archive**, the operating system has the opportunity to keep the read-only metadata shared in RAM.

### 4.2. Not every byte of the archive is guaranteed to be shared

A JVM still has data it must write or construct privately at runtime. Some regions are mapped read-only, some metadata/state requiring processing or writing may reside in private regions, and on some systems there may be **copy-on-write** (COW).

Therefore, do not claim:

- "The entire `app.jsa` archive is a single block of RAM for all JVMs."
- "Every class appearing in the archive must be loaded from the archive at runtime."
- "Every mapped virtual memory page is already physically resident in RAM."
- "Having a 20 MB archive guarantees saving exactly 20 MB for each subsequent JVM."

Effectiveness depends on the set of classes actually used, how the JVM maps the archive, OS policies, classpath, overlap across processes, and actual profiles.

### 4.3. Application state is not shared

Even when **the same class metadata** is taken from the archive, each process still has:

- An independent Java heap;
- Its own mutable `static` values;
- Per-process class initialization and lifecycle;
- Separate Java threads, stacks, and synchronization mechanisms;
- Separate object graphs, request state, connection pools, and business caches;
- GC metadata and runtime resources not designed to be shared the AppCDS way.

**A `static Map`, `static AtomicInteger`, or `static List` does not become a shared-memory data structure because of AppCDS.** Each JVM has separate variables and data under Java semantics; having archived class metadata does not allow process B to see changes made inside process A.

For business data that needs to be shared, another mechanism must be used such as a database, out-of-process cache, synchronized file/IPC, or service. AppCDS does not replace Redis, message queues, or inter-process communication mechanisms.

### 4.4. Do not confuse special heap optimizations with sharing application heap

Some HotSpot/GC builds also have **archived heap objects** optimizations and CDS-related shared components. These have specific support conditions and **are not a mechanism turning the entire application Java heap into a shared heap across JVMs**.

The core of this topic is **shareable read-only class metadata pages**. Do not infer from the word "shared" that Java objects or references can be passed from one JVM to another.

## 5. Why Can the OS Share Read-Only Pages?

A shared archive is a file on the filesystem. When a process starts, the JVM asks the OS to map parts of that file into virtual address space.

Illustration:

```text
Archive file on disk: app.jsa
            |
            v
   File-backed pages in page cache / physical memory
            |
    +-------+-------+
    |               |
JVM A virtual    JVM B virtual
address space    address space
    |               |
    +-------+-------+
            |
      Same backing pages (when eligible)
```

Processes **do not need the same virtual address** for a page in order for the OS to share physical pages backed by the same file contents. The OS handles read-only protection, page cache management, and paging.

### 5.1. Why is read-only favorable for sharing?

When multiple processes only read the same page:

- No process needs to modify that page's contents for its own private operation.
- The OS can reference a single physical page for multiple address spaces.
- The JVM reusing pre-prepared data reduces class loading/conversion work.

If a region must be modified privately, the OS/JVM may need a private copy or COW, so savings like the read-only part are no longer guaranteed.

**Sharing benefits do not require the application to use the `MappedByteBuffer` API.** The JVM/HotSpot interacts with the archive at the runtime layer; developers configure the archive using `java` options.

### 5.2. "Same host" is an important condition

If JVM A runs on host 1 and JVM B runs on host 2, they **do not share the same physical RAM page** just because they reference the same archive on network storage. Each host has its own memory.

In container environments, two containers may sit on the same host and share page cache when mappings genuinely refer to the same backing file/object in the OS. However, image layers, mount methods, JDK builds, namespaces, and kernel policies can make actual sharing differ from expectations.

**Do not claim "Kubernetes pods share RAM via AppCDS" unconditionally**: it still depends on whether they are on the same node, whether the archive is compatible, whether they share an eligible backing file, and whether the OS can reuse those pages.

## 6. Two Main Benefits: Startup and Footprint

### 6.1. Startup

For eligible classes, part of the parsing/metadata setup work can be completed during the archive build step instead of repeating every time each JVM starts. When a JVM restarts with a valid archive, those classes can load faster from the shared archive.

This is often helpful when:

- a Java application starts many times;
- multiple Java processes share a common classpath/libraries;
- the application has a substantial number of classes to load;
- the system runs multiple concurrent instances of a Java service on the same host;
- startup time affects scale-out or CLI experience.

There is no guarantee every application speeds up identically. Startup time also includes dependency injection, database connections, network, class initialization, JIT, configuration, and business logic; AppCDS does not automatically eliminate that work.

### 6.2. Memory

Multiple JVMs sharing read-only pages in an archive can reduce **total duplicated physical memory**. AppCDS can further save footprint by avoiding creating all private class data representations from JARs.

However, **the two JVMs' heaps remain separate**. If a service holds a 500 MB Java cache in heap, AppCDS does not automatically merge the two processes' caches into one 500 MB cache.

### 6.3. When benefits may be very small

- Running only one Java process; cross-process sharing benefits do not appear, though startup may still improve.
- The application loads very few classes or spends most startup time waiting on external services.
- Processes use different JDKs/classpaths and cannot use a shared archive.
- The archive contains few classes actually loaded in critical scenarios.
- The main memory issue lies in the business data heap, not class metadata.

**Before-and-after benchmarks** are necessary. Do not state a fixed improvement percentage for all workloads.

## 7. Using AppCDS on JDK 17+ With a Simple Workflow

On modern JDKs, **dynamic CDS archive** is usually the easiest path to learn because it does not require manually creating a class list.

Workflow:

1. Compile a small application.
2. Package into a **JAR**, so application classes reside in an archivable source.
3. Run a trial of the application with `-XX:ArchiveClassesAtExit=app.jsa`.
4. The JVM writes the dynamic archive when the application exits cleanly per the dump workflow.
5. On subsequent runs, pass `-XX:SharedArchiveFile=app.jsa`.
6. Use class loading logs to confirm classes actually come from the shared archive.

Note: the archive is not Java source code or a new JAR. `app.jsa` is not added to `-cp` like a library; the JVM reads it via the **`SharedArchiveFile`** flag.

### 7.1. Complete example: `AppCdsDemo.java`

Create the file **`AppCdsDemo.java`**:

```java
public final class AppCdsDemo {
    // Each JVM process has its own mutable static value.
    private static int visits;

    static final class Helper {
        static String message() {
            return "application classes loaded";
        }
    }

    public static void main(String[] args) throws Exception {
        visits++;

        System.out.println("visits=" + visits);
        System.out.println("message=" + Helper.message());

        // Used when wanting to keep two JVMs alive together for observation.
        if (args.length > 0 && args[0].equals("hold")) {
            System.out.println(
                    "pid=" + ProcessHandle.current().pid());
            Thread.sleep(30_000);
        }
    }
}
```

When run without the `hold` argument, exact stdout:

```text
visits=1
message=application classes loaded
```

`ProcessHandle.current().pid()` is only printed when the `hold` argument is supplied. The PID is assigned by the OS and **has no fixed value**; `Thread.sleep(30_000)` merely keeps the process alive for 30 seconds so learners can observe two JVMs running simultaneously.

**Why have the `Helper` class?** The example uses an application class and a real nested class so that when checking CDS logs, `AppCdsDemo` and `AppCdsDemo$Helper` are clearly visible. A text string inside `Helper` is not proof of Java object sharing; AppCDS evidence comes from the JVM's class source logs.

### 7.2. Compile and package the JAR

In the demo directory containing only the lesson's source:

```bash
mkdir classes
javac --release 17 -d classes AppCdsDemo.java
jar --create --file app.jar --main-class AppCdsDemo -C classes .
```

Explanation:

- `javac --release 17` produces bytecode targeting Java 17; supported on JDK 17+.
- `-d classes` puts `.class` files into the build directory.
- `jar --create ... -C classes .` packages all classes, including the nested class.
- `--main-class AppCdsDemo` writes `Main-Class` into the manifest; here we still invoke the class explicitly for clarity.
- Application archives are built from classes loaded from a **JAR**; do not use a `classes/` directory as the demo classpath and assume every AppCDS operation supports archiving classes in non-empty directories just like JARs.

If using Windows PowerShell or Command Prompt, the `javac` and `jar` tools have corresponding options; ensure they come from the same JDK as the `java` command used in the example.

### 7.3. Create a dynamic archive after one run

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar AppCdsDemo
```

Stdout from the **application**:

```text
visits=1
message=application classes loaded
```

If the environment is eligible and the dump succeeds, `app.jsa` is created when the JVM exits. The archive stores information about eligible classes loaded during the trial run that were not already in the base archive.

**Do not use `-Xshare:off` in the dynamic archive creation step**: this archive type requires a loaded base CDS archive. On standard JDK 17, a default base archive is normally present and CDS is enabled when usable.

The command above has been verified on a modern JDK: it creates `app.jsa` and upon reuse, `AppCdsDemo` and `Helper` are reported as coming from the shared archive.

### 7.4. Re-run the application from the same archive

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo
```

Application stdout:

```text
visits=1
message=application classes loaded
```

Even though classes can load from the archive, `visits` still increments from the **new process's** private state. It does not remember the `static` variable value from the previous process.

### 7.5. Verify classes are actually loaded from the archive

Run:

```bash
java -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info -cp app.jar AppCdsDemo
```

The full log can be very long because the JVM loads many classes. Look for lines matching `AppCdsDemo`; on the tested JDK, the key information looks like:

```text
[...][info][class,load] AppCdsDemo source: shared objects file (top)
[...][info][class,load] AppCdsDemo$Helper source: shared objects file (top)
```

The `[...]` indicates omitted time/timestamps **to illustrate log format**, not fixed literal stdout; `shared objects file (top)` is the sign that the class came from the dynamic archive layer.

In some cases, logs may show `source: shared objects file` without `(top)`, especially with static/base archives. Do not try to match the entire line verbatim because timestamps and log formats can vary across JDK versions.

**The proper check is verifying the application class loading source from shared objects**, not merely seeing the archive file appear on disk or seeing the JVM start faster on one lucky run.

### 7.6. Why must you run the exact same JAR/classpath as when creating the archive?

The archive contains class data tied to how classes are loaded and environment compatibility. If you replace the JAR, change the classpath incompatibly, change the JDK build, or alter certain JVM options, the archive may not be reusable or those classes may not be shared.

When changing deployment artifacts, **rebuilding and verifying the archive** is the safe practice. Do not treat `app.jsa` as a generic content cache file transferable verbatim across any JDK/vendor/architecture.

## 8. Multiple JVMs Using the Same Archive: Visual Demonstration

After creating `app.jsa`, open **two terminal windows** on the same host, in the same demo directory, using the same `java`/`app.jar`/`app.jsa`.

**Terminal A:**

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo hold
```

**Terminal B** (launch while A is still active):

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo hold
```

Each process prints at least:

```text
visits=1
message=application classes loaded
pid=<PID of the process>
```

The `pid=...` line above is a **format description**, not a literal number; actual PIDs are assigned by the OS and differ across runs.

Observations:

- Both processes can use **the same archive** for class metadata.
- Both print `visits=1`. Static variables are initialized/incremented privately in each JVM; sharing class metadata does not share counters across processes.
- Two different PIDs prove these are two separate processes.
- To confirm both processes actually load classes from the archive, add `-Xlog:class+load=info` to both commands and look for class names with `source: shared objects file`.

**You cannot prove the number of shared physical pages solely from `visits=1` stdout or from two PIDs.** To measure real memory sharing, use OS tools like `smaps`/PSS on Linux or OS-appropriate memory mapping tools. This demo proves **Java state isolation** and the workflow of **two identically configured JVMs using one archive**; CDS logs verify actual class loading.

### 8.1. Why not use `static` variables as a communication channel?

`static` means each class has a single static state within the class-loading context of **one JVM**. It does not mean "a global variable shared across every JVM on the machine."

To increment a shared counter across two processes, you must use a synchronized backend/IPC with a clear concurrency contract. For instance, `AtomicInteger` is only safe for synchronizing threads accessing **the same object inside one process**; it does not give two different processes a shared counter.

### 8.2. Do not confuse class metadata with running bytecode

The archive can help reuse class data to load faster; it does not make two processes execute the same stack frames, the same threads, or the same JIT compilation state. Each JVM maintains its own execution environment, potentially having private JIT compilers, garbage collectors, and runtime structures.

**AppCDS aims to optimize class data, not build a shared heap or distributed runtime.**

## 9. Alternative Option: Creating a Static Archive From a Class List

Dynamic archives are usually convenient for JDK 17+, but **static CDS archives** remain supported and useful when you want build-workflow control.

From the `app.jar` built in Section 7, run three steps:

```bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar AppCdsDemo

java -Xshare:dump -XX:SharedArchiveFile=app-static.jsa -XX:SharedClassListFile=app.classlist -cp app.jar

java -XX:SharedArchiveFile=app-static.jsa -cp app.jar AppCdsDemo
```

Meaning:

1. Run a trial of the application and record loaded class names into `app.classlist`.
2. The JVM uses that list to generate `app-static.jsa` in a separate dump step.
3. Re-run the application with the static archive.

These commands have been tested successfully with a modern JDK; `-Xlog:class+load=info` logs subsequently report the example's classes as having `source: shared objects file`.

**Only use `-Xshare:off` for the class-list collection step in this workflow**, not for the **reading** step and not with dynamic `ArchiveClassesAtExit`.

### 9.1. How do static and dynamic differ?

| Criterion | Static Archive | Dynamic Archive |
| --- | --- | --- |
| Common creation method | `DumpLoadedClassList` then `-Xshare:dump` | `-XX:ArchiveClassesAtExit` during a trial run |
| Requires a separate dump step? | Yes | No, dumps at process exit |
| Has a base archive? | Static archive is typically its own base archive | Dynamic archive is built atop a base CDS archive |
| How is it reused? | `-XX:SharedArchiveFile=app-static.jsa` | `-XX:SharedArchiveFile=app.jsa` |
| Can multiple JVMs share it? | Yes, if compatible | Yes, if compatible |
| Key requirement | Accurate class-list and classpath/JAR | Representative run and compatible base archive |

The names "static/dynamic" describe **creation method and archive relationship**, not that a dynamic archive continuously updates itself while multiple processes use it. When running with `SharedArchiveFile`, the JVM uses pre-built archive data and does not write static variable values back into the archive.

## 10. Conditions for Multiple JVMs to Share the Same Archive

### 10.1. Compatible JDK version and implementation

An archive is data tailored for a specific JVM implementation/version. When changing JDK builds, applying security updates, switching vendors, or changing CPU architectures, do not assume a previous `.jsa` file remains usable.

A safe deployment practice:

1. Version the archive alongside artifacts and the runtime image.
2. Build the archive using the intended runtime.
3. Run smoke tests verifying class loading logs.
4. If upgrading the JDK or rebuilding the JAR, regenerate the archive.
5. Keep a fallback when the archive is no longer compatible.

Do not commit a single `.jsa` and promise it works forever across all Windows, Linux, and Java versions.

### 10.2. Classpath, module path, and class sources

Classes placed into an archive must meet the CDS implementation's eligibility rules. For classpath-packaged applications, **JARs** are the proper unit; CDS rules on classpath/module-path are stricter than normal class loading.

In JDK 17 documentation, notable restrictions:

- Classpath and module path used for archiving must not contain **non-empty directories** in the documented CDS contexts.
- For matching archives, runtime classpath must match creation-time classpath; documentation specifies prefix rules for static archives.
- If a JAR used during archive creation is modified, the archive may be rejected or classes unusable from the archive.
- Certain module options like `--patch-module`, `--upgrade-module-path`, `--limit-modules` can prevent CDS from being used.

**Do not assume from a working sample JAR that every custom class loader, exploded module, or hot-reload mechanism is automatically archivable.** Class loader support expanded in AppCDS, but eligible classes and mapping constraints depend on the actual runtime.

### 10.3. Archive file must be accessible

Multiple processes need read access to the same archive; OS permissions, paths, filesystem mounts, and file ownership must be appropriate. If the archive resides on unavailable storage, or is deleted, corrupted, or modified, the JVM may fail to use it.

Release the archive as an **immutable artifact**, set restrictive write permissions, and do not let the runtime application randomly modify it while processes are running. If a new archive is needed, build and test separately, then switch deployments to the properly versioned new file.

### 10.4. No sharing guarantee across two hosts

The same path `/opt/app/app.jsa` is not proof that two processes are on the same host or share the same backing file. In clusters/containers, each node may have different image layers, OS pages, and distinct files.

A goal of reducing total RAM on *one node* should be measured on that node. A cluster-wide RAM reduction target must aggregate actual measurements, not multiply an expected saving percentage by pod count.

## 11. How to Prove AppCDS Is Actually Being Used?

### 11.1. Verification at three levels

| Level | Observed Data | Valid Conclusion |
| --- | --- | --- |
| A: archive exists | `app.jsa` present on filesystem | Only proves an archive file exists |
| B: JVM loaded archive | `-Xlog:cds=info` log | JVM attempted/loaded archive regions, depending on specific log |
| C: application class loaded from archive | `-Xlog:class+load=info` logs `AppCdsDemo source: shared objects file` | Corresponding class genuinely used class data from the archive |

**Level C is stronger evidence** when the goal is optimizing application classes. A default archive may be loaded for JDK classes, while the application classes you care about still load from JARs if the AppCDS archive is absent or incompatible.

### 11.2. Two helpful logging options

```bash
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo

java -Xlog:class+load=info -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo
```

Log lines and timestamps are not a stable API across all JDKs; use them as diagnostic tools. In production, you do not necessarily keep `class+load=info` continuously enabled because log volume can be large; enable during testing, rollouts, or debugging per system observability policies.

### 11.3. If `shared objects file` does not appear for application classes

Check:

1. Was the archive created successfully?
2. Is the application run from an appropriate JAR?
3. Was `-XX:SharedArchiveFile` passed correctly?
4. Do the JDK build and archive share a compatible runtime?
5. Did the classpath/runtime image change from creation time?
6. Was the JAR rebuilt or updated?
7. Are any JVM/module options blocking CDS?
8. Were the classes actually loaded during profiling/dump and the verification run?
9. Is there an ineligible custom class loader/class loading behavior?
10. Does the `cds` log warn about archive issues or fallback?

Do not conclude "AppCDS works" simply because `java` threw no exception or startup seemed 30 ms faster in a single run.

## 12. Meaning of Common JVM Options

| Option | Role | Notes |
| --- | --- | --- |
| `-Xshare:off` | Disables CDS archives | Used for comparison/diagnostics, not for leveraging sharing |
| `-Xshare:auto` | Uses archive when possible | Flexible mode, suitable for fallback in many cases |
| `-Xshare:on` | Requires CDS to work; errors if impossible | Per Oracle, primarily **for testing**, not recommended for production |
| `-XX:ArchiveClassesAtExit=app.jsa` | Creates dynamic archive on application exit | Needs base archive; only eligible classes are saved |
| `-XX:SharedArchiveFile=app.jsa` | Specifies archive to use at runtime | Can be a static or dynamic archive |
| `-XX:DumpLoadedClassList=app.classlist` | Captures class-list while application runs | Profiling step for static archives |
| `-XX:SharedClassListFile=app.classlist` | Specifies class-list for dumping | Used with `-Xshare:dump` |
| `-Xshare:dump` | Creates static archive in a separate step | Not a normal business app run command |
| `-Xlog:cds=info` | Logs CDS mapping/initialization | Helpful for debugging |
| `-Xlog:class+load=info` | Logs class loading sources | Look for `shared objects file` for application classes |

**Do not make `-Xshare:on` a production default** just to enforce "AppCDS must always be active." On a machine with a different JDK or a bad archive rollout, the JVM might fail to start. Unless a specific hard-fail requirement exists, fallback plus monitoring is safer.

### 12.1. Dynamic archive has a base archive

A dynamic archive supplements classes relative to a base archive (usually the JDK's default CDS archive). When creating with `ArchiveClassesAtExit`, the JVM requires the base archive to be loaded.

If the source/JDK lacks a base archive or config flags have disabled CDS, dynamic archive creation can fail. Read JVM messages and use a workflow suited to the runtime, rather than trying to fix it with `-Xshare:off`.

When passing a dynamic archive to `SharedArchiveFile`, the JVM can locate the base archive from the dynamic archive's metadata; a compatible base is still needed. If specifying both static and dynamic archives explicitly, guides may show **platform-dependent separators** (such as `:` on Linux/macOS and `;` on Windows). The basic example above only needs one `app.jsa`, avoiding this complexity.

## 13. How to Measure Shared RAM Properly?

### 13.1. RSS alone does not report unique physical RAM

**RSS (Resident Set Size)** is the number of resident pages accounted to a process; it usually includes shared pages that the process maps.

Suppose two JVMs map the same 20 MiB group of shared pages:

```text
JVM A RSS: may count 20 MiB of shared pages
JVM B RSS: may count 20 MiB of shared pages
Sum of both processes' RSS: may double-count those same shared pages
Actual physical RAM for that page group: not necessarily 40 MiB
```

These numbers **illustrate the counting principle**, not actual AppCDS measurement results.

If you simply add the RSS of multiple JVMs, you may overestimate total physical footprint because shared file-backed pages are counted repeatedly.

### 13.2. PSS and separating shared/private

On Linux, `/proc/<pid>/smaps` and `/proc/<pid>/smaps_rollup` can provide values such as:

- **PSS (Proportional Set Size):** shared page sizes divided proportionally among active processes, generally useful when comparing total footprint.
- **Shared_Clean:** clean shared pages, typically including file-backed read-only pages.
- **Private_Clean/Private_Dirty:** pages tied to a private process, depending on OS classification.
- **RSS:** total resident size as reported per process.

You can run:

```bash
cat /proc/<pid>/smaps_rollup
```

The command is a Linux example; `<pid>` is an actual PID. You cannot run literal `<...>` brackets as if it were an existing path. You can also use `pmap`, `smem`, or other profilers/OS tools depending on your system.

**To compare multiple JVMs**, measure concurrent processes loading the same workload, compare a CDS-off baseline with AppCDS-on, and examine total PSS/private footprint of the process group rather than looking at a single RSS number.

### 13.3. Not every tool reports identically

Windows, Linux, and macOS report working set, committed memory, mapped files, and resident pages differently. A Windows tool might report mapped address space increasing even though actual physical RAM used by multiple JVMs decreases. Thus, define your **primary metric** before drawing conclusions.

Variables to hold constant in benchmarks:

- same JDK build, OS, GC, heap flags;
- same JAR and classpath;
- same workload and measurement point;
- same number of concurrent processes;
- same filesystem cache conditions to the extent controllable;
- same wait strategy for application stabilization;
- same footprint definition (PSS, private dirty, working set, etc.).

Do not claim "AppCDS reduces RAM by 50%" if the measurement was only summed RSS, or if two scenarios ran with different process counts.

## 14. A Meaningful Benchmark

To evaluate the feature in a project:

1. Select an application with many classes and multiple similarly deployed processes.
2. Create the archive with the intended JDK/JAR.
3. Confirm application classes load from the archive via `-Xlog:class+load=info`.
4. Define a baseline by running without the archive, optionally using `-Xshare:off` for diagnostic comparison.
5. Run N processes on the same workload with a compatible archive, keeping processes alive during measurement.
6. Measure **startup time** and **footprint** with OS-appropriate tools.
7. Compare medians or distributions across multiple runs; do not take a single hot/cold run.
8. Document JDK vendor/build, flags, filesystem, classpath, and process count.
9. If results fall short of expectations, inspect archived class coverage and real bottlenecks before switching mechanisms.
10. In production environments, monitor startup errors and fallback behavior when updating the runtime.

**Do not use `Thread.sleep` from the demo as a way to benchmark startup.** It only holds processes long enough for learners to open OS tools. Startup timing must sit at meaningful measurement boundaries, not adding or subtracting an arbitrary 30-second sleep.

## 15. What Does Read-Only Mean for Safety and Security?

The archive is read by the JVM as an artifact containing pre-prepared class data. Mapping pages **read-only** prevents processes from modifying those shared pages via OS memory protection. However, read-only mapping **does not automatically prevent others from modifying the archive file on disk**.

Operational principles:

- Ensure `.jsa` is built from **trusted JDK, JAR, and build sources**.
- Set file permissions/ownership so application processes can **read** but not arbitrarily **overwrite** the shared artifact.
- When rolling out a new version, build a new archive and update the path per release, avoiding modifying old archives still in use.
- Do not allow untrusted users to change `-XX:SharedArchiveFile` or the contents of the archive file that production JVMs will load.
- Control image/container origins and release chains just like other runtime files.
- Do not confuse "read-only metadata" with security isolation between processes, nor turn the archive into a way to pass secrets across processes.

Some JVMs provide `-XX:+VerifySharedSpaces` for checksum/CRC checks to detect **unintentional corruption** when reading the archive. This checksum **is not a cryptographic signature** and must not be presented as protection against deliberate tampering. Artifact security requires file permissions and a trusted build/deploy pipeline.

### 15.1. Immutable archives make rollouts easier to control

A naming pattern:

```text
releases/
  version-A/
    app.jar
    app.jsa
  version-B/
    app.jar
    app.jsa
```

Each `app.jar`/`app.jsa` pair is released and tested together with an appropriate runtime image. When rolling back, revert the corresponding JAR/runtime/archive together. Do not replace only the JAR and try to reuse the archive created for the previous JAR.

This is **one deployment organization pattern**, not a mandatory Java directory structure.

## 16. Container Applications and Multiple JVM Replicas

In containerized or container-orchestrated systems:

- Integrate the archive creation step into the build/deploy pipeline when appropriate.
- Tie the archive to the corresponding runtime image/version and JAR.
- Verify the archive is readable by the container execution user.
- Do not concurrently recreate the archive when multiple replicas read one path while another process writes to that exact file.
- Keep in mind multiple JVMs may sit on different nodes: do not assume cross-node physical RAM sharing.
- Check each container's actual runtime environment rather than inferring from image name or hostname.
- Measure memory footprint per process/node under OS and container runtime memory accounting rules.
- If the application or JDK changes, the archive must be regenerated/re-verified.

**Benefits are not limited to multi-process setups:** a single process can still load classes quickly from an archive. However, **read-only sharing across multiple JVMs** only creates compounding footprint benefits if processes **can share backing pages on the same host**.

### 16.1. "Same file path" is not proof of sharing the same page

Two containers may both see `/app/app.jsa`, yet the file sits in two different filesystem layers. Identical paths **do not prove** they share the same OS backing file. Similarly, two JARs with the same name but different bytes or incompatible JDKs can cause the archive to be rejected.

To measure real sharing, inspect mappings, backing file identity, and host memory statistics rather than just looking at filenames.

## 17. Common Errors and How to Handle Them

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| No `app.jsa` after profiling | Dump failed, missing base archive, unwritable path, abnormal process exit | Read stderr/exit code, check archive creation conditions |
| JVM reports archive does not match JDK | File built with a different runtime/build | Regenerate archive using the deployment JDK |
| JVM reports JAR was modified | JAR no longer matches archived version | Rebuild archive tied to the new JAR |
| `AppCdsDemo` lacks `source: shared objects file` | Class not archived/ineligible, classpath changed | Read cds/class+load logs and check workflow |
| Used `-Xshare:off` when trying to read archive | CDS disabled by that exact flag | Remove flag or enable `-Xshare:auto` as appropriate |
| Using `-Xshare:on` causes production startup failure | Flag requires archive to be usable | Use proper fallback and monitoring |
| Running app from class directory yields no archived classes | Classpath/CDS restriction on the JDK used | Package JAR, use compatible classpath |
| Startup not noticeably faster | Bottleneck outside class loading or archiving profile missed classes | Benchmark/trace class loads and workflow |
| Total RSS did not drop as expected | RSS may double-count shared pages or heap dominates | Measure PSS/private memory, define metric |
| Two JVMs still have separate `static` values | This is by design: process-private state | Use cache/IPC/backend if shared data is needed |
| Archive reports permission error | Process cannot read file or directory | Fix permissions and deployment ownership |
| Archive shared on network filesystem | Does not mean RAM is shared across different machines | Observe on the actual host/node |
| Running processes while archive is overwritten | Non-immutable artifact workflow | Roll out new versioned archive separately |
| Class load log too large | Continuous verbose diagnostics enabled | Enable only when needed and filter logs selectively |

### 17.1. Things not to do to "fix" AppCDS

- Do not edit binary `.jsa` contents with an editor.
- Do not copy random archives from other JDKs and enable `-Xshare:on` in production.
- Do not use `static synchronized` thinking two JVMs synchronize with each other.
- Do not confuse `java -Xshare:dump` with running the business application or initializing a database.
- Do not put `app.jsa` onto the classpath like a JAR.
- Do not assume a class present in the archive is guaranteed to be used on every request.
- Do not "optimize" by turning every object into `static`; that is a different problem and can increase heap.
- Do not use read-only memory mapping as a business data access-control mechanism between tenants.
- Do not change the JDK/JAR while expecting the old archive to remain fully compatible.

## 18. Comparing AppCDS With Other Sharing Mechanisms

| Mechanism | Shared Data | Process Boundary | Used For |
| --- | --- | --- | --- |
| **AppCDS** | Certain read-only class metadata/archived class data | Can map same backing pages across JVMs | Startup, reducing footprint from class metadata |
| **`static` field** | Class state inside one JVM | Does not cross processes | Shared cache/variables across instances in **one JVM** when designed appropriately |
| **Application-managed `SharedMemory`/mmap** | Application-managed formatted data | Can cross processes on the same host | IPC, shared buffers if safe synchronization/format exists |
| **Database/Redis** | Business data or remote cache | Crosses processes and usually hosts | Shared state, service coordination |
| **Message queue** | Messages/events | Crosses processes/hosts | Asynchronous communication |
| **Java heap / GC** | Process's object graph | Private per JVM | Application runtime memory |

There is no standard Java API named `SharedMemory` in the table implying a mandatory class to use; it is a **conceptual label** for shared-memory solutions, not a `new SharedMemory()` statement to compile. If using `FileChannel.map`/`MappedByteBuffer`, the application must define file format, consistency, locking, synchronization, and lifetime itself; that is **completely different** from HotSpot's internal archive mapping.

## 19. Self-Check Exercises With Answers

### Exercise 1 — What is shared?

Two JVMs run the same `app.jar`, using one compatible AppCDS archive. What can they share?

**Answer:** they can share OS-mapped **read-only metadata pages** belonging to the archive. Both Java heaps and mutable runtime states remain separate. There is no guarantee every byte in the archive is physically shared.

### Exercise 2 — `static` variables

`AppCdsDemo` in both processes prints `visits=1`. Why doesn't it print `1` and then `2`?

**Answer:** each JVM has its own static class state instance under separate semantics, even though class metadata can be read from a shared archive. `static` does not cross process boundaries.

### Exercise 3 — Archive exists, no effect?

You see `app.jsa` exists. Is that enough to prove `AppCdsDemo` was loaded from the archive?

**Answer:** not yet. You need `-Xlog:class+load=info` logs for `AppCdsDemo`, looking for `source: shared objects file` or equivalent info, and checking CDS errors/fallbacks.

### Exercise 4 — JAR changed

The archive was created from `app.jar` version A. You replace it with JAR version B without recreating the archive. Can you trust sharing still works?

**Answer:** no. Classpath/JAR is a compatibility factor; the JVM may reject the archive or ignore mismatched classes. Rebuild the archive with the matching JDK and new JAR.

### Exercise 5 — How to create a dynamic archive

On JDK 17+, you have `app.jar` and the application loads enough classes in one run. What is the command to create the archive?

**Answer:**

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar AppCdsDemo
```

The archive is created when the JVM exits under eligible dump conditions. A valid base archive is needed; do not add `-Xshare:off`.

### Exercise 6 — How to reuse

**Answer:**

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsDemo
```

Runtime/JAR compatibility determines whether the archive can be used.

### Exercise 7 — JVMs on different hosts

Two processes on two different machines both read `app.jsa` on network storage. Can they share **the exact same physical RAM page**?

**Answer:** no, because the two hosts have separate physical RAM. Each host can apply intra-host sharing among processes on that same host.

### Exercise 8 — Looking only at total RSS

You sum the RSS of 10 JVMs and get 5 GB. Are they guaranteed to occupy 5 GB of unique physical RAM?

**Answer:** no. RSS can count the same shared read-only pages multiple times. Use PSS/private memory or appropriate OS-specific metrics to analyze.

### Exercise 9 — `-Xshare:on`

If the archive is incompatible, how will `-Xshare:on` behave?

**Answer:** The JVM may report an error and exit because the flag requires CDS to succeed. Oracle notes this flag is for testing/diagnostics and should not be considered a production default.

### Exercise 10 — `-Xshare:off`

Does passing `-Xshare:off` when running `AppCdsDemo` help utilize the archive?

**Answer:** no, the flag disables CDS. It can be used to establish a comparison baseline or collect a class-list for the static workflow, but must not be used to prove classes are sharing.

### Exercise 11 — Can Java caches be shared?

Two worker JVMs want to share one `static Map<String, Object>`. Can AppCDS replace a shared backend cache?

**Answer:** no. A `static Map` resides in each JVM's privately managed memory. Shared state requires IPC/database/cache service or an application-designed shared-memory solution.

### Exercise 12 — Containers

Two containers see the path `/app/app.jsa`. Is physical RAM sharing for the archive guaranteed?

**Answer:** not yet. You must verify same host/node, backing file, JDK compatibility, actual mapping, and OS memory metrics. Identical paths are insufficient.

### Exercise 13 — Static archive

Why does the static workflow have `DumpLoadedClassList` and `-Xshare:dump`?

**Answer:** the first step collects the class set used by the application; the next step builds the archive with that class list. Dynamic `ArchiveClassesAtExit` combines writing the archive into the exit of a single run, which is simpler for many apps.

### Exercise 14 — Archive and Java version

`AppCDS` launched in Java 10. On JDK 17, do you need to go back to Java 10 or use old commercial deployment flags to create an archive?

**Answer:** no. Use current JDK CDS/AppCDS options as demonstrated. Java 10 is the JEP 310 milestone, not the sole limit of the feature.

### Exercise 15 — Optimization priorities

An application holds 8 GB of business data in its heap; AppCDS reduced significant class metadata, yet total footprint remains large. Is there a contradiction?

**Answer:** no. AppCDS optimizes class data and startup, without automatically optimizing the entire object graph. Measure and optimize heap/cache/objects based on actual bottlenecks.

### Exercise 16 — Read-only and security

Does mapping an archive read-only prevent others from modifying the `.jsa` file on disk?

**Answer:** not yet. Read-only memory mapping is only a page access attribute inside the process; separate file permissions, build provenance, and deployment policies are needed to protect the archive on storage.

### Exercise 17 — Benefit with only one process

Only one JVM uses the archive. Is AppCDS completely useless?

**Answer:** no. It can still reduce startup time thanks to pre-prepared class data. Only the additional savings from **multiple JVMs sharing backing pages** do not appear in the single-process case.

### Exercise 18 — Key log line

What does `AppCdsDemo source: shared objects file (top)` indicate?

**Answer:** when the JVM loaded class `AppCdsDemo`, it obtained class data from the upper-layer (dynamic/top) shared archive in the tested runtime; this is stronger evidence than the archive file merely existing.

## 20. Pre-Deployment Checklist for AppCDS

1. Understood that AppCDS targets **class metadata/startup**, not a shared Java heap?
2. Are multiple JVMs running on the same host sharing many common classes?
3. Do those JVMs use a **compatible archive** from a closely aligned JDK/JAR build?
4. Is the application packaged as a **JAR** suitable for the archive workflow?
5. Were enough classes loaded during the training/dump run?
6. Used `ArchiveClassesAtExit` on modern JDKs when appropriate?
7. Is there a valid base archive when creating a dynamic archive?
8. Avoided `-Xshare:off` in runs intended to utilize CDS?
9. Used `SharedArchiveFile` and checked for startup errors?
10. Confirmed application classes actually show `source: shared objects file`?
11. Understood `-Xshare:on` should not be applied by default in production?
12. Rebuilding the archive when updating JDK/JAR/classpath?
13. Controlling JDK vendor/build and runtime architecture?
14. Distinguished static vs dynamic archive and the base/top relationship?
15. Ensured `.jsa` is read from a trusted source with restricted write permissions?
16. Avoided modifying an archive file currently used by multiple processes?
17. Understood `static` and heap remain separate across JVMs?
18. If shared data is needed, selected a database/IPC/out-of-process cache?
19. Measured startup multiple times with the same workload instead of once?
20. Measured footprint via PSS/private/shared instead of total RSS alone?
21. Distinguished **same-host** sharing from multi-node/container setups?
22. Avoided claiming "a 20 MB archive file => 20 MB saved per process"?
23. Used CDS logging appropriately without overloading production logs?
24. Prepared fallback and monitoring if the archive is incompatible?
25. Tested rollout/rollback of JAR, JDK, and archive as one unit?
26. Documented provider/classloader/module path limitations for the real application?
27. Tested both the normal path and the archive-load-failure path?
28. Avoided quoting fixed improvement figures without benchmarking on the target host?

## 21. Summary

**AppCDS extends CDS to application class data and can help multiple JVM processes on the same host share read-only metadata pages mapped from a shared archive.** The OS manages this page-backed sharing; each JVM retains its own heap, static state, threads, and runtime resources.

Java 10 introduced AppCDS via JEP 310. On modern JDKs, dynamic archives can be created with `-XX:ArchiveClassesAtExit` and reused with `-XX:SharedArchiveFile`; static archives remain supported via class-list and `-Xshare:dump`. To verify application classes genuinely use the archive, inspect `-Xlog:class+load=info` logs for `source: shared objects file`.

Benefits include **faster startup and reduced metadata duplication across compatible JVMs**. Actual savings depend on same-host placement, backing pages, JDK/JAR, workload, and measurement methods. AppCDS **does not** turn the Java heap into shared memory or replace inter-process data exchange mechanisms. Create archives from trusted artifacts, deploy immutably by version, verify with logs, measure shared/private RAM accurately, and always have an operational plan for when the archive cannot be used.

### Official References

- [JEP 310: Application Class-Data Sharing](https://openjdk.org/jeps/310)
- [JEP 350: Dynamic CDS Archives](https://openjdk.org/jeps/350)
- [Oracle Java SE 17 — Class Data Sharing](https://docs.oracle.com/en/java/javase/17/vm/class-data-sharing.html)
- [Oracle Java SE 17 — The java Command / Application Class Data Sharing](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html)
- [Oracle Java SE 25 — java Command / CDS and AOT](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)