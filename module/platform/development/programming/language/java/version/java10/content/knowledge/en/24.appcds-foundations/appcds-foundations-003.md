# Memory-Mapped Class Data Store: AppCDS Mechanics in Java 10 and Modern JDKs

## 1. What Problem Does This Lesson Solve?

When a Java program starts up, the JVM needs to find and load many classes: JDK classes, library classes, and application classes. Reading JARs, parsing bytecode, and creating internal data structures for classes can increase startup time. If the same application runs in multiple JVM processes, part of the data describing those classes tends to be identical.

**Class Data Sharing (CDS)** and **Application Class-Data Sharing (AppCDS)** allow HotSpot to pre-save **part of the processed class data** into an **archive file**. At startup, the JVM can **memory-map** eligible regions of the archive into the process's virtual address space. Mapped pages that are **read-only and shareable** have the opportunity to share physical pages across multiple JVMs on the same machine, instead of each process creating a separate metadata copy.

**AppCDS** extends CDS to store classes related to the **application**, not just core JDK classes. It was introduced in **Java 10 via JEP 310**. This mechanism remains valuable, while also having been expanded by the **AOT cache** on modern JDKs.

Core focus: **"Memory-mapped class data store"** under the topic **"AppCDS Foundations"**. We accurately explain the three layers:

1. **Disk:** the archive holds prepared class data for reuse.
2. **Each JVM's virtual memory:** the operating system maps archive regions into the process's address space.
3. **Physical memory:** eligible file-backed pages, typically read-only, can be shared across processes.

This is an implementation optimization of the **HotSpot JVM**, not a Java language specification feature requiring every JVM on every platform to support it with identical options.

### Learning objectives

- Distinguish CDS, AppCDS, default archive, application archive, and AOT cache.
- Understand how **memory-mapped class metadata** differs from heap objects, original JARs, and bytecode.
- Explain why mapping can reduce startup and memory footprint, yet **does not guarantee** all pages are shared or every application becomes faster.
- Practice using `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, and logs `-Xlog:cds`, `-Xlog:class+load`.
- Understand classpath/JAR/JDK builds, archive compatibility, and why regeneration is needed after environment changes.
- Distinguish `-Xshare:auto`, `-Xshare:on`, and `-Xshare:off`.
- Know that JDK 24+ has AOT cache, and JDK 25+ simplifies AOT cache creation; do not treat early AppCDS procedures as the only option.
- Measure, verify, and deploy safely, especially with containers and multiple JVMs.

## 2. How Does CDS Differ From AppCDS?

**CDS (Class Data Sharing)** is a class-data sharing mechanism that JVMs can reuse. Commonly used classes can be placed into a **default archive shipped with the JDK**. On modern HotSpot distributions, CDS is typically already enabled in automatic mode.

**AppCDS (Application Class-Data Sharing)** extends the ability to create and use archives to **application and library classes**, within the scope of supported classes and class loaders.

| Concept | Role | Key Point to Remember |
| --- | --- | --- |
| **CDS** | Archive and reuse metadata of supported classes, especially core JDK classes. | Can use the default archive without manually creating one. |
| **AppCDS** | Additionally includes eligible application and library classes. | JEP 310, Java 10; not a new programming language. |
| **Static/base archive** | Base archive, either provided by the JDK or created separately. | Serves as the foundation for shared data. |
| **Dynamic/top archive** | Archive supplementing classes recorded while the program runs. | Commonly created with `-XX:ArchiveClassesAtExit`. |
| **Memory mapping** | OS maps archive file regions into the JVM process's virtual address space. | Allows using file-backed pages and sharing read-only pages. |
| **AOT cache** | Newer ahead-of-time optimization container built on CDS ideas. | JDK 24+; may contain additional optimization artifacts beyond traditional CDS metadata. |

**Terminology:** In current JDK documentation, "CDS" is sometimes used as a general term encompassing application classes as well; not every document strictly distinguishes "CDS" and "AppCDS" as names of two completely separate products.

### 2.1. Version milestones to distinguish

- **Java 10:** JEP 310 added the ability to include application classes in an archive — AppCDS.
- **JDK 12:** Oracle JDK began shipping a pre-packaged default CDS archive with the distribution, allowing most programs to benefit without dumping manually.
- **Subsequent JDKs:** Application archive tooling and class/file source support expanded; creating dynamic archives with `-XX:ArchiveClassesAtExit` remains supported in modern JDK documentation.
- **JDK 24:** JEP 483 introduced AOT class loading & linking and the **AOT cache**, expanding class preparation before application execution.
- **JDK 25:** JEP 514 simplified the AOT cache creation workflow, with `-XX:AOTCacheOutput` for common scenarios.

**Special Note on current knowledge:** This lesson uses syntax and behavior currently found in modern Java SE/JDK documentation. Do not treat commands/flags from old Java 10 documentation as today's deployment defaults where more modern workflows exist.

## 3. What Does the Archive Actually Store?

An archive is not simply a verbatim copy of `.class` files compressed into another JAR. A JAR typically holds **class-file bytes** and application resources. When HotSpot uses CDS/AppCDS, eligible class data is prepared in a form optimized for JVM loading and usage.

Conceptually, the JVM typically performs:

~~~text
Without a matching archive:

application.jar / modules
          |
          v
 find and read class bytes
          |
          v
 verify + parse class format
          |
          v
 build internal metadata/structures
          |
          v
 execute program

With a matching archive:

       app.jsa / CDS archive
                 |
                 v
    OS maps eligible file regions
                 |
                 v
     JVM uses pre-prepared class metadata
                 |
                 v
          execute program
~~~

In practice, HotSpot still performs **necessary runtime checks and operations**; an archive does not permit bypassing all security mechanisms or all class loading steps. Classes not in the archive, no longer matching, or ineligible can still be loaded via the regular path.

### 3.1. An archive is not a "JAR replacement"

The original JAR remains essential:

- It defines classes/resources belonging to the application and is the input for the classpath/module path.
- The archive contains only **selected and optimized parts** for a specific configuration.
- Non-class resources, service files, and other application contents do not automatically become "memory-mapped class metadata" just because AppCDS is enabled.
- If the JAR changes after archive creation, consistency checks may cause the archive to be rejected or only partially used in documented cases.

**Do not** delete the application JAR after creating an archive under the assumption that `app.jsa` is a standalone executable.

### 3.2. Not every class gets archived

The scope of classes written/read depends on JDK, provider, classloader, module/class path, and support conditions. A training run only activates **a certain set of classes**; classes only used in rare code paths may not appear in the archive.

For example, testing only a health check endpoint may not trigger classes handling reporting, data connections, or serialization. When production invokes those branches, the JVM will need to load those additional classes normally.

Therefore, choosing a **representative training workload** is important. One cannot conclude "all application classes have been archived" simply because a `.jsa` file was generated.

## 4. What Does "Memory-Mapped" Mean?

**Memory mapping** is an operating system technique that allows mapping the contents of a file or file region into a process's **virtual address space**. Instead of an application calling `read` to copy the entire file into a `byte[]` held in the Java heap, the runtime can let the operating system manage mapping file pages into the process.

Diagram:

~~~text
                 DISK / FILESYSTEM
            +--------------------------+
            | shared / app CDS archive |
            |  metadata class A, B, C  |
            +-------------+------------+
                          |
                       file mapping
                          |
               +----------+-----------+
               |                      |
           JVM process 1          JVM process 2
        Virtual address space  Virtual address space
        +------------------+   +------------------+
        | read-only pages  |   | read-only pages  |
        | from archive     |   | from archive     |
        +--------+---------+   +--------+---------+
                 |                      |
                 +----------+-----------+
                            |
                    PHYSICAL MEMORY
            +-----------------------------+
            | File-backed pages           |
            | eligible to be shared       |
            +-----------------------------+

     Each JVM still has its own Java heap, threads, stacks, and state.
~~~

This is a **conceptual** diagram, not a guarantee that every archive region of every JVM points to the exact same physical page. Actual mapping mechanics, permissions, relocation, caching, and sharing depend on HotSpot/OS/JDK.

### 4.1. "Mapped" does not mean the entire file is loaded into RAM

A memory-mapped file may appear in a process's **virtual address space**, but that **does not prove** every page of the file is resident in RAM.

The operating system may:

1. Set up the mapped region in address space.
2. Load required pages when the JVM actually accesses them (page fault).
3. Reuse file-backed pages already present in cache.
4. Reclaim some clean pages under memory pressure and reload them as needed.

Therefore, **archive size on disk**, **mapped size in virtual memory**, **RSS**, and **unique physical memory used** are distinct quantities.

### 4.2. Why can read-only pages be shared?

Class data pages stored in read-only form that **do not need per-process modification** are strong candidates for sharing OS physical pages.

When two JVMs map the same compatible archive:

- Each JVM has its own **virtual address mapping table**.
- Virtual addresses may differ due to address space layout and security mechanisms.
- The OS can let multiple mappings reference **a single file-backed physical page**.
- By not duplicating all identical metadata into private copies, total physical footprint can decrease.

**Do not infer** that every page of an archive is guaranteed to be shareable. Certain regions needing patching, relocation, or runtime structures may be handled privately per process; actual results depend on the JVM build and OS.

### 4.3. Read-only, writable, and copy-on-write

Archive contents may include regions with different access permissions. CDS documentation emphasizes benefits from **read-only shared metadata**. If a page requires writable semantics private to each JVM, copy-on-write or private data regions may cause that page to **no longer be physically shared** in the manner of a read-only mapping.

Thus, the accurate statement is:

> AppCDS allows **eligible parts of metadata** to be memory-mapped and shared, rather than turning **the entire memory of JVMs** into a shared region.

Do not write "a 50 MiB file mapped into three JVMs uses only 50 MiB total RAM" as an absolute formula. Private heap, runtime state, and the fraction of pages actually shared still contribute.

## 5. AppCDS Does Not Share the Application's Java Heap

A crucial distinction: **sharing class metadata** is different from **sharing application objects**.

Consider:

~~~java
static final class Counter {
    static int total = 0;
}

public static void main(String[] args) {
    Counter.total++;
    System.out.println(Counter.total);
}
~~~

If run in **two independent JVMs**, each process still has its own state. Each JVM may print `1` on its first run; AppCDS does not turn `Counter.total` into a global variable shared between the two processes.

Even if metadata for class `Counter` qualifies to be stored in the archive:

- JVM A's Java heap **is not merged** with JVM B's heap.
- `static` fields do not automatically become shared memory for all processes.
- Class initialization retains **process/runtime-private semantics** per the JVM contract.
- Objects newly created with `new` are not automatically shared just because their class is in the archive.
- Threads, stacks, sockets, JDBC connections, and environment variables are runtime state requiring separate management.

**Warning:** Modern AOT optimizations can cache certain heap objects under specific rules. That **does not** turn traditional CDS/AppCDS into a **shared mutable Java heap** across JVMs.

### 5.1. What is class metadata then?

Metadata is the information the JVM needs to represent and process a class: type structure, inheritance relationships, methods, fields, links to runtime components, and structures implemented inside HotSpot.

HotSpot's exact storage layout can change across JDK releases. Do not tie a lesson to a fixed internal layout, fixed pointer addresses, or unguaranteed private field lists in Java SE.

What must be understood at the application level is: **CDS/AppCDS prepares class-level data to reduce startup work**, without changing the `Class<?>` interface or Java object contracts.

## 6. Process of Creating and Using an Archive

A typical lifecycle:

~~~text
[BUILD]
compile classes, package immutable JAR
           |
           v
[TRAIN / ARCHIVE CREATION]
launch application with representative workload
HotSpot records eligible classes
           |
           v
[ARCHIVE FILE]
       app.jsa
           |
           v
[DEPLOY / STARTUP]
HotSpot validates archive against JDK + application
           |
     +-----+------+
     |            |
  Matches     Mismatch
     |            |
  Map and use  Skip / reject
  archive      per mode/config
     |            |
     +-----+------+
           |
           v
 application has normal business behavior
~~~

These steps describe **dynamic AppCDS** at a high level. Today there are also forms like static archive creation, `jcmd VM.cds`, `-XX:+AutoCreateSharedArchive`, and AOT cache. Not every method requires the same command sequence.

### 6.1. Base archive and dynamic archive

A **base/static archive** can hold commonly used JDK classes. A **dynamic/top archive** supplements library/application classes observed at runtime, building upon a matching base archive.

A common command:

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar SharedMetadataDemo
~~~

In supported configurations, HotSpot creates a **dynamic archive** when the JVM exits normally. This archive records eligible classes **not already stored in the base archive**. If no separate base archive is specified, the JVM can use the JDK's default archive as the base.

On subsequent runs:

~~~bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar SharedMetadataDemo
~~~

With a dynamic archive, the JDK can know and automatically reference the corresponding base archive, so the example does not need to list two files. In environments specifying multiple archives explicitly, `base:top` syntax is documented by the JDK; **Windows uses `;` instead of `:`** when listing two archives.

### 6.2. Creating an archive does not alter program logic

Whether running the first time to train or running with the archive, the program must yield the same **business results** for identical inputs. The archive is an optimization, not a way to cache mutable application values and skip logic on later runs.

If application output changes solely because AppCDS was enabled, investigate:

- Is any benchmark relying on timing/thread scheduling?
- Is class loader information or internal behavior used as business logic?
- Do JAR versions, JVM flags, or inputs differ between the two runs?
- Are there bugs due to side effects, shared external services, or unstable data?

**Do not** design code requiring an archive to be used in order to compute correct results.

## 7. Complete Java 17+ Program, Verified on JDK 24

Goals of the demo:

1. Compile a small application with a main class and a nested class.
2. Package class files into a **JAR**.
3. Run normally.
4. Create a **dynamic AppCDS archive**.
5. Re-run with the archive and log class loading.
6. Confirm application classes can be loaded from the archive region.
7. Run with `-Xshare:off` to see **business output stays identical**.

### 7.1. Source code `SharedMetadataDemo.java`

~~~java
import java.util.List;

public class SharedMetadataDemo {
    static final class Greeting {
        static String text() {
            return "AppCDS";
        }
    }

    public static void main(String[] args) {
        List<Integer> values = List.of(2, 3, 5);
        int sum = values.stream().mapToInt(Integer::intValue).sum();

        System.out.println("message=" + Greeting.text());
        System.out.println("sum=" + sum);
        System.out.println("items=" + values.size());
    }
}
~~~

**Stdout of each successful run:**

~~~text
message=AppCDS
sum=10
items=3
~~~

Identical results in normal mode, when using the archive, and with CDS disabled. We only inspect **class loading logs** to distinguish internal loading paths, rather than using application stdout as proof classes were mapped.

### 7.2. Compile and create the JAR

On Linux/macOS, run in the directory containing the file:

~~~bash
mkdir -p classes
javac -encoding UTF-8 -d classes SharedMetadataDemo.java
jar --create --file app.jar -C classes .
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory classes -Force | Out-Null
javac -encoding UTF-8 -d classes SharedMetadataDemo.java
jar --create --file app.jar -C classes .
~~~

Use `-d classes` to write class files to the build directory, then `jar` packages those exact classes. **The AppCDS run loads classes from the JAR**, rather than using the `classes` directory path as the classpath.

### 7.3. Normal run

~~~bash
java -cp app.jar SharedMetadataDemo
~~~

Stdout:

~~~text
message=AppCDS
sum=10
items=3
~~~

At this step, a modern JDK may still use the **default CDS archive** for JDK classes. "Normal run" does not mean "CDS completely disabled."

### 7.4. Create the dynamic archive

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar SharedMetadataDemo
~~~

The program prints the same three lines. On normal exit, the JVM creates `app.jsa` in the working directory, if the environment/classpath/JDK supports it and no I/O error occurs. If an error message appears, read the log to see whether the archive was created and which classes qualified.

**Verified:** On JDK 24 with the JAR containing the demo classes, the command created the archive file and returned exit code 0.

### 7.5. Run with the archive and record class loading logs

~~~bash
java -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info:file=classload.log -cp app.jar SharedMetadataDemo
~~~

The application still prints:

~~~text
message=AppCDS
sum=10
items=3
~~~

To find application class logs on Linux/macOS:

~~~bash
grep SharedMetadataDemo classload.log
~~~

On Windows PowerShell:

~~~powershell
Select-String -Path classload.log -Pattern SharedMetadataDemo
~~~

**Observed log excerpt on JDK 24:**

~~~text
[class,load] SharedMetadataDemo source: shared objects file (top)
[class,load] SharedMetadataDemo$Greeting source: shared objects file (top)
~~~

The full log also contains timestamps, level, and many other classes. Timestamp formatting, line ordering, class set, and detailed content may vary across JDKs; the excerpt only shows **evidence that demo classes were loaded from the top shared archive**. Do not force ordinary unit tests to match those log lines verbatim.

### 7.6. Disable CDS to compare behavior

~~~bash
java -Xshare:off -cp app.jar SharedMetadataDemo
~~~

Stdout remains the familiar three lines. The `-Xshare:off` flag is only used **as a baseline/verification**, not a recommendation to disable CDS in production if an application benefits from it.

**Full verification results on JDK 24:**

| Step | Result |
| --- | --- |
| `javac` compile | Succeeded. |
| `jar` package | Succeeded. |
| Normal run | Exact three stdout lines. |
| `-XX:ArchiveClassesAtExit=app.jsa` | Exit code 0; archive exists. |
| Run `-XX:SharedArchiveFile=app.jsa` | Exact three stdout lines. |
| `-Xlog:class+load` | Main class and `Greeting` class report `source: shared objects file (top)`. |
| Run `-Xshare:off` | Exact three stdout lines. |

**Scope limit:** Commands and results were verified on **HotSpot JDK 24**. On other JDKs, options, log format, archive conditions, and AOT/CDS choices may differ. The example is written in Java 17+ and does not require programming against internal HotSpot APIs.

## 8. How Is an Archive Memory-Mapped at Startup?

Conceptual execution description:

1. The JVM receives the archive path (or uses the default archive).
2. HotSpot verifies **file and metadata compatibility** with the JDK configuration, application, classpath/module path, and relevant VM options.
3. HotSpot establishes suitable memory mapping regions in the JVM's **virtual address space**.
4. The OS manages access to file-backed pages; eligible read-only pages can be shared across multiple processes.
5. When a class archived and eligible for reuse is needed, HotSpot can use pre-prepared data instead of executing all normal loading work.
6. Unsaved, mismatched, or unsupported classes go through the normal loading mechanism.

**Do not** think of this as a `java.nio.MappedByteBuffer` workflow that application code must invoke itself. CDS memory mapping happens inside the **JVM/native runtime**; ordinary Java applications do not need to open `FileChannel.map` to activate CDS.

### 8.1. Limitation: the JVM may choose another path

Memory mapping may be unusable because:

- The archive does not exist, cannot be read, or was created with an incompatible JDK build.
- JARs/modules changed relative to archive creation time.
- Classpath/module path or VM options are inconsistent with archive creation time.
- OS/CPU architecture or runtime characteristics are incompatible.
- Classes are ineligible or exhibit classloading behavior different from recording time.
- Mapping at the expected address is infeasible; HotSpot may handle/relocate or fall back depending on the JDK.

In typical automatic mode, the JVM can **skip** an unsuitable archive and continue starting up via the non-archive path. In strict verification mode, it may exit if unusable; do not confuse these two policies.

### 8.2. ASLR and metadata sharing

Modern operating systems use **Address Space Layout Randomization (ASLR)**, and each process has an independent address space. Therefore, never assume a page in the archive will sit at the exact same **virtual address** in two JVMs.

HotSpot has mechanisms supporting relocation/address mapping in supported releases; however, overhead, shared regions, and effectiveness still depend on how the runtime handles address-referencing data. The accurate model is **sharing physical file-backed pages when possible**, not "two JVMs sharing the same Java pointer."

### 8.3. Memory mapping and OS caching

When multiple JVMs map an archive on one host, file-backed pages can reside in the **page cache**. A later-starting JVM can benefit when pages are already resident in RAM, though if pages are not yet resident, the OS still has to read from storage.

**Do not** claim memory mapping makes disk I/O vanish completely, or that all startups have identical speed. Cold start, warm start, available RAM, page cache, filesystem, and workload can yield different results.

## 9. Why Can AppCDS Make Startup Faster?

Startup time reductions can come from:

- Less reading/decoding/class metadata preparation work for eligible classes.
- Avoiding repeating part of class parsing already performed at archive creation time.
- Optimized metadata access from mapped regions instead of constructing everything from JAR/runtime image.
- Reusing class data pages already OS page-cached when multiple JVMs run the same application.

However, an application does more than class loading at startup. It may also:

- Connect to databases, DNS, network.
- Initialize dependency injection/containers.
- Read configuration and secrets.
- Initialize thread pools, TLS, native libraries.
- Perform JIT compilation and other warmup steps.

If startup time is primarily spent on network or dependency injection, AppCDS **cannot guarantee** a large speedup. Effectiveness must be **measured by benchmarking** on the real environment and workload.

### 9.1. Archive file on disk may be larger than class bytes

JDK launcher documentation notes that the archive holds class data in a VM-optimized form; **archive size can exceed the total class-file bytes in the JAR**. This is a trade-off: accepting a prepared artifact on disk to reduce startup work and gain opportunities to share runtime pages.

**Do not** expect "with AppCDS, app.jar shrinks" or "the archive file automatically reduces deployment size" — typically you must keep both the JAR and archive, increasing the number of artifacts to deploy.

### 9.2. Memory footprint shrinks depending on class set and process count

A single process may save time/private metadata memory via CDS. Page sharing benefits become even more relevant when **multiple similar JVMs run concurrently on one host** and can share a valid archive.

Do not extrapolate linear absolute savings from JVM count: some pages remain private; Java heap, native allocations, JIT code cache, and thread stacks belong to each process.

## 10. Why Are RAM Measurements Sometimes Misleading?

At least four quantities should be distinguished:

| Quantity | Meaning | Pitfall When Evaluating CDS |
| --- | --- | --- |
| **Archive file size** | Bytes of the `.jsa` file on disk. | Not the amount of RAM saved. |
| **Virtual memory / address space** | Mapped address region, which can be large. | Mapping does not mean all pages are loaded into RAM. |
| **RSS** | Resident pages visible to the process. | Shared pages can be counted in **each** process's RSS. |
| **PSS** | Proportional Set Size, allocates shared page weight per process (on supported OSes). | More useful for understanding sharing, though still OS- and tool-dependent. |
| **Private memory / heap** | Process's private RAM and Java heap. | CDS does not merge all private allocations. |
| **Startup latency** | Time until the application reaches ready state. | Depends on filesystem, classloading, and other I/O. |

Suppose two JVMs share a single resident 4 KiB page:

- In RSS reports, that page **may be counted for both JVMs** because both map it.
- In physical memory, the file-backed page **may actually exist as a single copy**.
- If you sum the RSS of two JVMs without considering shared pages, you may **double-count**.
- On Linux, each process's PSS generally reflects its share of that page better.

**Do not** take a lack of clear RSS drop as definitive proof CDS is not sharing pages; inspect appropriate metrics and run conditions.

### 10.1. How to measure properly

A valid experiment should:

1. Fix the **same JDK build**, same JAR, configuration, inputs, CPU/memory limits, and OS.
2. Include a baseline **without CDS** when needed: `-Xshare:off`.
3. Include a run **using the default archive**.
4. Include a run **using the application archive**.
5. Use classloading/CDS observation tools to confirm the archive is actually applied.
6. Run multiple iterations, separate cold/warm caches, compute median or percentiles.
7. Measure **startup time** to a defined ready state, not just JVM launch time.
8. If measuring multi-process footprint, examine shared/private mappings or appropriate OS metrics.
9. Separate results for **startup**, **warmup**, **throughput**, and **memory footprint**.

With containers, use semantically accurate container/cgroup-level resource metrics. Do not treat one JVM's memory usage as the exclusive physical consumption per container across all containers on the host when shared file pages exist.

### 10.2. Using logs to confirm archive usage

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar SharedMetadataDemo
~~~

The `cds` log helps verify archive validation and mapping; exact details vary across JDKs. To see where a specific class comes from:

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app.jsa -cp app.jar SharedMetadataDemo
~~~

Look for class load lines showing `source: shared objects file` or `source: shared objects file (top)` on supported HotSpot builds. **Do not** treat the existence of `app.jsa` as conclusive proof every class was loaded from the archive.

## 11. Compatibility Conditions: An Archive Is Not an Arbitrarily Portable Artifact

CDS archives are typically tightly coupled to the **JDK build**, application contents, and relevant VM/OS details. Do not copy an archive from arbitrary machines or JDKs to any environment and assume it is reusable.

Conditions that must be controlled:

| Factor | Why It Matters | Practice |
| --- | --- | --- |
| **JDK build/release** | Metadata layout and runtime structures may differ. | Regenerate archive when changing JDK builds per documentation. |
| **JAR/classpath** | Classes must match contents at archive creation time. | Keep artifacts immutable, create caches per release. |
| **Module path / module options** | May affect class set and module graph. | Use consistent options between training and run. |
| **OS/CPU architecture** | Native layout and mapping mechanics may differ. | Create the archive on a compatible deployment environment. |
| **VM flags / agents** | Certain flags/JVMTI agents alter how classes are loaded/transformed. | Verify compatibility; inspect logs/fallbacks. |
| **Class loaders** | Not every loader/loading behavior is eligible. | Observe class-load logs; do not infer from class name. |
| **File permissions** | JVM needs read access to the archive; write access depends on creation environment. | Set proper permissions, protect artifacts. |

**Note on classpath:** modern launcher documentation notes restrictions during archive creation, especially when classpath/module path contains **non-empty directories**. The practical example packages classes into a **JAR** to avoid relying on out-of-scope behavior. The classpath used during archive creation must be compatible with runtime, and relevant JARs must remain unchanged.

### 11.1. Why not overwrite an in-use archive arbitrarily?

Running processes may already have the archive file **memory-mapped**. A good deployment policy is to create a new archive from the new release/JDK and point **new JVMs** to that artifact, rather than arbitrarily modifying the bytes of an archive currently in use.

This protects consistency and reduces the risk of a file changing between validation and mapping. In operations, use explicit versioned artifact paths and controlled rollout/rollback strategies.

### 11.2. The archive must be a trusted artifact

An archive file contains internal data that the JVM reads or maps. **Do not download untrusted archives from the Internet and use them with production JVMs**.

Practices:

- Create within CI/CD or a controlled build environment.
- Set permissions so untrusted processes cannot modify the archive.
- Retain version/build provenance alongside corresponding JARs.
- Use the system's artifact integrity/signature workflow when provenance assurance is required.
- Treat the archive as part of the application **supply chain**, not a harmless cache file.

Some checksum flags can detect **unintentional data corruption**; checksums such as CRC32 **are not cryptographic signatures** and do not replace provenance verification or access controls.

## 12. `-Xshare:on`, `auto`, `off`, and Fallback

| Mode | General Behavior | When to Use |
| --- | --- | --- |
| `-Xshare:auto` | Allows using CDS when eligible, typically continues normally when inapplicable. | Typical production scenarios; many JDKs enable CDS by default. |
| `-Xshare:on` | Forces CDS; can cause JVM to exit if the archive cannot be used. | **Testing/diagnostics**, should not be a production default. |
| `-Xshare:off` | Does not use CDS archives. | Baseline benchmarks, root-cause investigation, comparison. |

Modern Oracle JDK warns that `-Xshare:on` can cause startup failure if the archive or VM options are incompatible; hence it is **not recommended for production**.

Key takeaway: CDS is an **optimization**. The application should still run correctly when the archive is not used, provided the JVM environment and program are generally valid.

If CI needs to verify specific classes used the archive, use logs or diagnostic mode in controlled tests. Do not enforce a "without the archive, the service refuses to run" policy across all environments just for a minor performance gain.

## 13. AppCDS in Modern Java: AOT Cache Does Not Make This Knowledge Obsolete

The memory-mapped class metadata mechanism of CDS remains relevant in modern HotSpot builds. However, if optimizing **new applications** on JDK 24/25/26, you should know the evolution of AOT.

### 13.1. JDK 24 — AOT class loading and linking

**JEP 483** introduced **Ahead-of-Time Class Loading & Linking**. An AOT cache can additionally contain **pre-loaded and pre-linked class states**, alongside the idea of storing class metadata. This aims to reduce **startup and warmup** costs that traditional AppCDS does not fully address.

An AOT cache also carries constraints on **JDK, application, OS/CPU, VM options, and consistency between training and run time**. Do not assume traditional CDS archives and AOT caches share the same format or usage.

### 13.2. JDK 25+ — easier AOT cache creation

Per **JEP 514**, there is a simpler way to create an AOT cache for common cases:

~~~bash
# Example syntax for HotSpot JDK 25+:
java -XX:AOTCacheOutput=app.aot -cp app.jar SharedMetadataDemo

# Subsequent runs using the cache:
java -XX:AOTCache=app.aot -cp app.jar SharedMetadataDemo
~~~

This is an **example for JDK 25+**, **not** a command verified on the JDK 24 machine used for Section 7's example. The cache file is `app.aot`, **which does not mean the same thing as `app.jsa`** produced by `-XX:ArchiveClassesAtExit`.

Real-world workloads (such as large Spring Boot applications) require **representative training runs** and may need packaging/startup option adjustments; consult framework documentation for proper usage.

### 13.3. What remains true when moving to AOT cache?

- Preparing class data before startup can still help reduce startup time.
- The OS/JVM still needs to **read, map, or restore** AOT artifacts in the appropriate format.
- JDK/application compatibility remains crucial.
- Mutable application runtime data still does not become a shared mutable Java heap across all JVMs.
- Do not infer everything is memory-mapped merely from the word "cache": some artifacts may be **restored/initialized differently** depending on the feature and JDK.
- Measure on real workloads; do not treat benchmarks from another JDK as guarantees.

Starting with JDK 25+, some frameworks recommend **AOT cache** over manual CDS workflows where supported. AppCDS and CDS syntax remain in modern launcher documentation, though the choice should depend on **runtime, framework, and operational goals**.

### 13.4. Do not lump class metadata and cached heap objects together

An AOT cache can contain other optimization components such as data related to class loading/linking, object state, or warmup information depending on the JDK version. Especially in newer JDKs, how certain cached heap objects are represented may differ from the read-only class metadata memory-mapping mechanism.

Therefore **do not claim** "every object stored by an AOT cache is mapped read-only and shared across multiple JVMs." Claims about artifact types and sharing mechanisms must be grounded in **version-accurate JEPs and Javadocs**.

## 14. AppCDS in Containers and Build/Deploy Pipelines

A common deployment pattern:

~~~text
Build image / CI
      |
      |-- compile + package application JAR
      |-- create archive matching image/runtime
      |-- keep archive/JAR with proper read permissions
      v
Immutable container image
      |
      +--> JVM process A (opens archive)
      |
      +--> JVM process B (opens same archive if same host/mount)
      |
      +--> JVM process C (opens same archive if same host/mount)
~~~

**Physical page sharing effectiveness** depends on whether the processes actually use the same file-backed data on the **same host** and on kernel/filesystem mechanics. Two containers on two different machines **cannot share physical RAM** even if they use the exact same image.

### 14.1. Archive and container images

- Create the archive with a **runtime JDK matching** the production image.
- If using multi-stage builds, be careful not to create the archive on a different JDK/OS/architecture than the final runtime.
- Keep the application JAR and archive on the same release lifecycle.
- Do not modify JARs or libraries after the archive creation step.
- Verify file paths/permissions and logs inside the actual image.
- When updating the JDK or JAR, regenerate the archive/cache.
- Do not assume shared memory will behave identically across every overlay filesystem/mount configuration.

### 14.2. Difference between multiple JVMs and one JVM with many threads

CDS/AppCDS has a particularly notable target when **multiple JVM processes** use identical classes. If an application runs 100 threads **inside one JVM**, those threads already share many runtime structures of that JVM itself; AppCDS is not the mechanism enabling them to share class metadata for the first time.

Do not confuse **multi-process** with **multi-thread**.

## 15. Common Misconceptions

| Misconception | Why It Is Incorrect | Correct Understanding |
| --- | --- | --- |
| "AppCDS is a second JAR file." | The archive stores VM-optimized class data. | Original JAR and archive serve different roles. |
| "The JVM reads the entire archive into the Java heap." | CDS uses memory mapping/native runtime; not a byte array in application heap. | Distinguish virtual mapping and Java heap. |
| "Memory mapping means all bytes are already in RAM." | Pages can be faulted in on demand. | Distinguish mapped address space from resident pages. |
| "Every archive page is shared across JVMs." | Some pages/regions are private or non-shareable. | State clearly that **eligible read-only parts** can be shared. |
| "AppCDS turns static fields into inter-process globals." | Each JVM retains its own state/class initialization. | Class metadata differs from mutable state. |
| "AppCDS shares all Java heap objects." | That is not the traditional CDS contract. | Heaps are separate; AOT object caching is a different mechanism. |
| "Simply seeing app.jsa means the program used the archive." | The archive may be incompatible and skipped. | Verify via `-Xlog:cds`/`class+load`. |
| "CDS always saves exactly archive size times JVM count." | RSS/PSS/shared mappings/private heap differ. | Measure with semantically accurate metrics. |
| "With AppCDS, the JAR is no longer needed." | Classpath/bytecode resources still belong to the application. | Deploy JAR and archive per contract. |
| "Create an archive with JVM A then use it with any JVM B." | Contents are tied to JDK build/application/platform. | Regenerate when changing environments. |
| "Training run hitting one endpoint archives all classes." | Only records triggered and eligible classes. | Use a representative training workload. |
| "Enabling `-Xshare:on` is recommended in production." | It can fail startup when the archive is unusable. | Use auto mode; `on` is for diagnostics only. |
| "`-Xshare:off` increases performance." | Disables an optimization; sometimes useful for baseline measurement. | Enable/disable based on empirical data. |
| "JDK 25 AOT cache is the same format as AppCDS .jsa." | Cache covers a broader optimization scope. | Use exact JDK flags and docs. |
| "JDK 24+ AOT cache is unrelated to CDS." | AOT evolved on top of class sharing optimizations, with expanded scope. | Distinguish inherited mechanics and new features. |
| "A shared page is counted exactly once in total RSS across processes." | Each RSS can count the same page. | Check PSS/shared/private metrics. |
| "An archive file from any source is safe." | Runtime reads internal data from that artifact. | Use only trusted archives and enforce integrity controls. |
| "If stdout is identical, classes were loaded from the archive." | Business results must match whether enabled or disabled. | Check class-load/CDS logs for loading paths. |

## 16. Exercises and Answers

### Question 1 — What is memory mapping?

A JVM "maps" an AppCDS archive into memory. Does that mean the entire archive is necessarily already resident in RAM?

**Answer:** No. Mapping establishes a **virtual address space** region; pages are loaded and managed by the OS. "Mapped" differs from "resident." Nor does it mean the entire archive sits in the **Java heap**.

### Question 2 — Two JVM processes

Two JVMs run the same application, using the same archive. What can be shared?

**Answer:** Eligible **file-backed read-only metadata pages** can be shared. Each JVM still has its own heap, stacks, threads, and mutable state. There is no single `static int` shared by both processes.

### Question 3 — Are classes in the archive raw JAR bytecode?

**Answer:** Not simply. A CDS archive stores class data in a format optimized for HotSpot. The JAR still holds application classes/resources and remains part of the runtime configuration.

### Question 4 — Performance evaluation

An app has a 200 ms startup, of which 180 ms waits on database connection. Is AppCDS guaranteed to reduce startup by over 50%?

**Answer:** No. CDS primarily optimizes the class loading/processing path; database connections do not vanish automatically. Benchmark under equivalent conditions to know actual effectiveness.

### Question 5 — `app.jsa` file exists

Is that enough to prove class `Greeting` was loaded from the archive?

**Answer:** No. You must run with the matching archive and inspect `-Xlog:class+load`; for example, JDK 24 in this lesson outputs `SharedMetadataDemo$Greeting source: shared objects file (top)`.

### Question 6 — `-Xshare:on` vs `auto`

Why is forcing `-Xshare:on` not recommended in production?

**Answer:** `on` can cause the JVM to exit if CDS is unavailable due to incompatible archive/options. `auto` prioritizes running the application correctly and uses CDS when possible.

### Question 7 — RSS of two JVMs

Two processes map the same read-only page. Why might summing RSS double-count RAM?

**Answer:** Each process's RSS can include **the exact same shared resident page**. To better analyze memory sharing, use tools and metrics like PSS on supported OSes.

### Question 8 — Modifying the JAR after training

You edit `app.jar` while keeping the old `app.jsa`. Should you assume the archive still works?

**Answer:** No. CDS checks class/classpath/JAR compatibility. You must regenerate the archive matching the new release and verify logs on deployment.

### Question 9 — Different hosts

Do two containers running the same image on two different hosts physically share the same archive RAM?

**Answer:** No. Each host has separate RAM/kernel. They can use archive files with identical content, but do not share physical pages across two machines.

### Question 10 — Dynamic archive

What is `-XX:ArchiveClassesAtExit=app.jsa` used for?

**Answer:** Creates a dynamic archive from eligible classes used during a run; the archive is written when the JVM exits normally. Subsequent runs can pass `-XX:SharedArchiveFile=app.jsa` with compatible configuration.

### Question 11 — Modern AOT cache

Should someone write a guide for JDK 25+ knowing only Java 10's AppCDS `.jsa` creation method?

**Answer:** No. CDS remains supported, but JDK 24 added AOT cache and JDK 25 simplified the workflow via `-XX:AOTCacheOutput`. Evaluate current documentation/runtime/framework and pick the appropriate solution.

### Question 12 — Mutable Java heap

AOT cache can store certain object artifacts; can we conclude all objects are shared across JVMs and every object write is shared?

**Answer:** No. Each process's Java heap model remains private, and how AOT artifacts are stored/restored depends on the JDK version. Do not confuse AOT object caching with cross-process mutable heap sharing.

### Question 13 — Untrusted archive

Why should you not download an archive from an unknown source and run it with a production JVM?

**Answer:** The archive contains internal VM data and is used by the runtime during startup. Create it from trusted JDK/JARs and protect write permissions, integrity, and provenance.

### Question 14 — Class not triggered during training

An endpoint only used in production did not appear in the training run; will the program suffer a "missing class" error just because the archive lacks that class?

**Answer:** Not due to absence from the archive itself. The JVM can still load the class from its normal source when needed, provided the classpath and program are valid. However, startup benefits for that class will not be realized.

## 17. AppCDS/AOT Operations Checklist

- [ ] I understand CDS/AppCDS is a **class data optimization**, not a shared heap.
- [ ] I know AppCDS was added in Java 10, JEP 310.
- [ ] I do not confuse a class archive with a JAR containing bytecode or app resources.
- [ ] I distinguish archive file bytes, virtual mapping, RSS, PSS, and physical sharing.
- [ ] I do not promise all archive pages are resident or all are shareable.
- [ ] I understand every JVM has private state/heap/static fields.
- [ ] I create the archive with the **JDK build, JAR, and environment** matching deployment.
- [ ] I use consistent JAR/classpath/module path between training and runtime.
- [ ] I do not assume an archive contains every class solely from file existence.
- [ ] I have checked `-Xlog:cds` and `-Xlog:class+load` to verify needed classes come from the archive.
- [ ] I do not use `-Xshare:on` as the default production mode.
- [ ] I keep business output identical with CDS enabled or disabled.
- [ ] I protect the archive as a trusted artifact with proper provenance and access permissions.
- [ ] I do not arbitrarily overwrite bytes of an in-use archive.
- [ ] I measure startup and footprint using a representative workload, multiple times, under identical conditions.
- [ ] I remember startup also depends on DB/network/framework/JIT, not just classloading.
- [ ] With containers, I distinguish **same-host** sharing from different hosts.
- [ ] I know JDK 24 has AOT cache and JDK 25 has `-XX:AOTCacheOutput` and the newer workflow.
- [ ] I verify AOT/CDS compatibility with the project's JDK, framework, and VM flags.
- [ ] I do not describe AOT cache as an exact replica of AppCDS `.jsa` or claim every AOT object is memory-mapped.
- [ ] When updating JDK/JAR, I regenerate needed caches and confirm via logs/benchmarks.

## 18. Official References Still Applicable

1. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): introduced AppCDS in Java 10, allowing application classes to be placed in the shared archive.
2. [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): memory-mapped read-only JVM metadata, cross-process sharing, startup/footprint reduction, and `-Xshare:on` warning.
3. [Oracle Java SE 25 — The java Command, Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): default archive, static/dynamic archives, `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, classpath restrictions, and options.
4. [Dev.java — Java Launcher: Dynamic CDS archive](https://dev.java/learn/jvm/tools/core/java/): how to create a dynamic archive on application exit and use it in subsequent runs.
5. [OpenJDK JEP 341 — Default CDS Archives](https://openjdk.org/jeps/341): history of transitioning to a pre-packaged default CDS archive since JDK 12.
6. [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): creating a dynamic archive based on loaded application classes.
7. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): evolution from CDS to AOT cache in JDK 24.
8. [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifying the AOT cache workflow in JDK 25.
9. [Inside Java — AOT Cache Optimizations (2026)](https://inside.java/2026/01/09/run-aot-cache/): step-by-step guide to creating and using caches on newer JDKs.
10. [Oracle Java SE 25 — Java Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `cds` and `class+load` tags for diagnosing class loading/archive application.

**Conclusion:** AppCDS (Java 10, JEP 310) allows storing part of application class data in an **archive** in pre-prepared form. When HotSpot starts, eligible regions are **memory-mapped** to reduce class loading work and can share **read-only metadata pages** across JVM processes on the same host. That **does not** make the Java heap or static fields shared, does not guarantee every page is resident, and does not automatically make every application faster. With modern Java, continue understanding CDS mechanics while also evaluating **JDK 24+ AOT cache and JDK 25+ workflows**, along with JDK/JAR/platform/security constraints before deployment.