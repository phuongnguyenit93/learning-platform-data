# Java 10 – AppCDS Foundations: Limits and Storage Costs of the AppCDS Archive

> **Scope:** Java 10 → **AppCDS Foundations** → **Limits and storage costs of the AppCDS archive**. AppCDS (*Application Class-Data Sharing*) was introduced into OpenJDK via **JEP 310 (JDK 10)**, extending CDS to store application class data in a reusable archive. This lesson focuses on **technical limits, disk size, memory mapped/shared, archive creation/maintenance costs, and measuring real effectiveness**. Demo commands use **JDK 17+**, including dynamic CDS archives introduced in JDK 13; running JDK 10 itself or enabling obsolete commercial flags from older releases is not required.

## 1. Learning Outcomes and Key Conclusions

After this lesson, you can:

1. Distinguish **JAR/classfile**, **CDS/AppCDS archive (`.jsa`)**, **JDK default CDS archive**, **supplementary dynamic archive**, and **JVM process memory**.
2. Explain why an AppCDS archive uses extra **physical storage space**, even though its goal is reducing class loading overhead and potentially lowering shared memory across multiple JVMs.
3. Read Oracle's statement accurately: **class data stored in optimized archive format can be roughly 2–5 times larger than the class data in a JAR/JDK runtime image**. This is **not** a fixed multiplier applied to overall application size or a guaranteed ratio for every `.jsa` file.
4. Understand the role of **memory mapping**, **read-only shared pages**, and differences among **RSS**, **PSS**, **virtual memory**, **file-backed page cache**, and **heap**.
5. Identify when a shared archive reused across multiple processes pays off over storing multiple separate archives.
6. Recognize constraints on **JDK build**, **JAR/classpath/module-path**, runtime options, class loaders, and archive versions.
7. Distinguish **static archive** from **dynamic archive** and the **base + top** relationship, including the limit on how many archives a JVM uses.
8. Estimate archive creation cost, warm-up/test workload, CPU/I/O, CI time, container image size, and retention count for rollbacks.
9. Analyze cases where classes are **excluded from the archive**, the archive is skipped/unloaded, or no improvement appears.
10. Run a Java 17+ demo packaged as a JAR, create a dynamic archive, reuse the archive, measure bytes on disk, and verify logs proving classes loaded from the archive.
11. Design fair benchmarks, distinguish cold/warm filesystem caches, and avoid inferring effectiveness from a single startup run.
12. Decide whether to **keep AppCDS, narrow the class set, regenerate, or disable custom AppCDS** based on empirical data.

**Core principle:** AppCDS **trades preparation effort and file storage to reduce metadata loading/conversion at JVM startup**. The archive does not replace the JAR; nor is it a snapshot of the entire application heap. Optimization makes sense when archive creation/storage/maintenance costs are lower than measured startup and memory gains on real workloads.

## 2. What Do CDS and AppCDS Store?

A typical Java application has JARs containing `.class` files (bytecode and metadata in classfile format), resources, and dependencies. At startup, the JVM reads classes, verifies/links them, and builds execution structures. With **CDS**, the JVM can pre-save part of the processed class information in an archive formatted more conveniently for the JVM and **memory-map** the archive on matching runs.

**AppCDS** extends this mechanism from core classes to application/library classes when they satisfy the JVM's archiving/loading rules.

~~~text
Application / runtime files
┌──────────────────────┐     ┌──────────────────────────────┐
│ app.jar, lib/*.jar    │     │ JDK runtime image (modules)  │
│ classfiles, resources │     │ default classes.jsa (CDS)    │
└──────────┬───────────┘     └──────────────┬───────────────┘
           │                                │
           │ run representative workload    │ base archive
           v                                v
    Create AppCDS archive           ┌──────────────────┐
    (eligible classes)     ────────>│ app.jsa (top)    │
                                    └────────┬─────────┘
                                             │
                                    subsequent startups
                                             v
                             N JVMs map the same matching file
                             ↓             ↓             ↓
                           JVM A         JVM B         JVM C
~~~

This is a **conceptual** diagram. In specific environments, a JVM can use a static archive or a **static + dynamic** pair; on modern JDKs, a dynamic archive can reference the JDK's base archive. Do not delete the base arbitrarily if a top archive depends on it.

### 2.1. Archive contents are not identical to JAR contents

- A JAR is typically a ZIP file storing `.class` files and resources in compressed form.
- A CDS archive stores **class data optimized by the JVM for fast access/loading**, along with auxiliary metadata, mapping structures, and alignment.
- Contents may reflect certain JVM-archivable data, yet **are not an automatic snapshot of business objects**, connection pools, sessions, application caches, or arbitrary Java objects.
- A class loaded in a trial run **does not automatically guarantee** it will qualify to be saved and reloaded from the archive in every configuration.
- Archives are **auxiliary** artifacts for class loading; the application still needs JARs/modules and required resources at execution time.

### 2.2. Why is storage itself a dedicated topic?

Creating an archive means adding one or more new files on disk/container layers. If an application has multiple versions, multiple JDK builds, and multiple execution modes, cost scales with the number of **genuinely distinct artifacts retained**, not simply the JVM process count. Conversely, if multiple JVMs read **the same archive file** and the OS permits sharing file-backed pages, total physical RAM for read-only portions can drop compared to loading separate metadata copies.

## 3. Disk Storage Cost: The First Thing to Measure

Oracle's Java launcher documentation notes: **class data in a CDS archive is typically roughly 2–5 times larger than the corresponding class data in a JAR or JDK runtime image**, because the archive uses a representation optimized for loading rather than compression. That is why Oracle advises archiving **application classes actually used**, usually only a fraction of large libraries.

This **does not mean**:

- `archive_size = 2 × total_jar_size` always holds;
- having a 100 MiB JAR forces AppCDS to consume 200–500 MiB;
- all assets, images, configs, and static files in the JAR get multiplied by 2–5;
- a dynamic archive is always smaller than every static archive across all class sets and JDKs;
- the `.jsa` file size equals private RAM the JVM must allocate;
- any AppCDS archive larger than its JAR is malfunctioning.

### 3.1. Factors that increase `.jsa` file size

1. **Number of eligible archived classes:** more classes tend to yield more archive data.
2. **Metadata complexity:** class structures/constant pools/loader contexts can vary per-class cost.
3. **JVM-oriented representation:** not optimized for ZIP/JAR compression criteria.
4. **Alignment and bookkeeping:** archives include metadata for regions/offsets/relocation/validation, so for tiny examples, fixed overhead can be relatively large.
5. **Base vs top:** a typical dynamic archive contains only additions atop an existing base archive, avoiding re-storing base classes.
6. **JDK build and options:** identical code on different JDK versions/builds or different configs can yield different archive sizes.
7. **Warm-up scope:** exercising every feature may archive more classes than a workload actually needs at startup.
8. **Framework effects:** DI containers, proxies, reflection, and classloaders generate extra classes; some may not archive as expected.

### 3.2. Measure real files, do not guess from names

On Linux/macOS:

~~~bash
ls -lh app.jar app.jsa
du -h app.jar app.jsa
stat -c '%n %s bytes' app.jar app.jsa  # GNU stat; OS-dependent
~~~

On Windows PowerShell:

~~~powershell
Get-Item .\app.jar, .\app.jsa |
    Select-Object Name, Length
~~~

The `Length` column is the logical byte size of the file. `du` measures storage blocks allocated by the filesystem, which can differ from `Length` when filesystems use sparse files, compression, deduplication, or storage-layer specifics. If artifacts live inside container images, also check **image layer** sizes and per-node distribution.

An **archive of a few hundred KiB for a demo JAR of a few KiB** is common due to alignment and auxiliary class metadata, though this ratio does not predict real services. In one test run in this lesson on JDK 24, the example JAR was roughly **3,145 bytes** and the dynamic archive roughly **393,216 bytes**: **this is merely one observation for a tiny sample**, not fixed output or a universal rule.

## 4. Model for Calculating Storage Cost by Version Count

Separate the cost of **one artifact** from the cost of **distributing/retaining multiple versions**.

Notation:

- `S_base`: size of the base CDS archive bundled in a JDK image/build.
- `S_top(i,j)`: size of the AppCDS top archive for app version `i` running with JDK build `j`.
- `S_jar(i)`: JAR/resource data of app version `i`.
- `R`: number of rollback versions retained.
- `N`: number of nodes/container hosts that must store artifacts.
- `U`: portion of data shareable across instances/nodes, depending on storage/image-layer setup.

An **accounting framework**, not a universal physical-disk formula:

~~~text
Storing one version on one host:
  app.jar + dependency JARs + app.jsa + (JDK base if host must hold it separately)

Retaining R versions on the same JDK build:
  total ~= Σ(v=1..R) [JARs(v) + topArchive(v)]
           + sharedJdkImageAndBase + metadata/temporary files

N hosts without shared storage:
  fleet total ~= Σ(host) [artifact bytes actually stored on host]

With image-layer cache/dedup/shared volume:
  actual total depends on layer reuse, retention, inode/content sharing
~~~

**Do not multiply `N_processes × app.jsa_size`** when processes share a single immutable archive file on one host. However, if each pod creates its own file inside its writable layer or if each version has a separate archive, real copies accumulate. Conversely, shared base image layers can reduce duplicate bytes per host, yet **do not guarantee** the whole fleet keeps only one physical copy.

### 4.1. Illustrative storage budgeting example

Suppose each version's top archive occupies **40 MiB**, and the environment retains **5 versions** for rollback:

~~~text
5 × 40 MiB = 200 MiB
~~~

This is **200 MiB of logical top-archive bytes for one five-version retention set**, excluding JARs, base JDK, temp files, image layers, copies on other nodes, or filesystem compression. With 20 hosts each actually holding all 5 versions without shared storage, logical top-archive allocation can reach `20 × 200 MiB = 4,000 MiB`. This is solely a **hypothetical budgeting exercise**, not a Java benchmark.

In production, measure:

- Image bytes after build;
- Actual bytes in container registries and per node if possible;
- Rollout/rollback retention policies;
- Whether duplicate archives exist across JDK patches/vendors/architectures;
- Rebuild frequency and temporary file storage costs in CI.

## 5. Archive Size Does Not Equal Heap Consumption

AppCDS relies primarily on **memory mapping** class data, with read-only portions **shareable across multiple JVMs** when mapping the same underlying file under compatible configurations. This differs from each JVM loading class metadata from JARs via the normal path.

**Do not equate:**

| Metric | Meaning | Inferable From `.jsa` Size? |
| --- | --- | --- |
| File size/`Length` | Logical bytes stored on disk | **Yes**, measure file directly |
| Allocated disk blocks | Blocks actually consumed on filesystem | Must use filesystem tools |
| VIRT/VSZ | Reserved/mapped virtual address space | **Not** physical RAM |
| RSS | Resident pages mapped in the process | Can **double-count shared pages** across processes |
| PSS (Linux) | Divides shared pages proportionally by active processes | More useful than RSS when apportioning shared RAM |
| Private Dirty / USS | Private pages of the process | Reflects non-shareable portions |
| File-backed page cache | File pages brought into memory for reading | Can be shared across processes; not Java heap |
| Java heap | GC-managed object memory | Does not equal total native memory/metadata |
| Metaspace | Runtime class metadata memory | Can shrink partially via CDS, not vanish completely |

### 5.1. Why can RSS be misleading?

Suppose 4 JVMs map read-only pages of the same archive file. Each process can display those pages in its RSS. **Summing the four processes' RSS** can count the same shared pages multiple times. PSS on Linux apportions shared pages per process, better reflecting total footprint.

Conceptual example:

~~~text
A set of shared pages uses 12 MiB of physical RAM
4 processes map those pages together
Each process's RSS may count 12 MiB shared
Reported total shared RSS may appear as 48 MiB
Each process's PSS may receive ~3 MiB for the shared portion
Total PSS for that portion ~12 MiB
~~~

This is a **simplified arithmetic illustration**, not a real JVM measurement. In reality each process also has heap, stacks, JIT code cache, private metadata, native libraries, and other mapped regions. Some archive pages may become private via copy-on-write or go unused; do not claim 100% of the archive sits in RSS or is 100% shared.

### 5.2. `mmap` does not mean all of `.jsa` always sits in RAM

Mapping a large file does not immediately bring every page into physical RAM. The JVM/OS can fault in touched pages, cache/reclaim them under pressure, and options can influence mapping behavior. Therefore:

- A 100 MiB file does not mean each JVM immediately loses 100 MiB of heap.
- `VIRT` rising by 100 MiB is not proof RAM consumption rose by 100 MiB.
- Seeing each JVM's `RSS` increase is not proof AppCDS **failed to share** pages.
- Measure RSS/PSS/private resident, cgroup memory, page faults, startup, and workload together.
- Docker/Kubernetes memory metrics account for shared/file cache differently; define the exact metric and apply it consistently across options.

### 5.3. A single JVM can benefit on startup with little RAM-sharing benefit

If there is only **one** JVM with a very long lifetime, cross-process metadata sharing benefits may be minimal. Yet it can still reduce part of class loading and improve startup. If started once and kept running for months, build/archive/deploy costs must be weighed against **how critical startup is**; do not assume AppCDS always has positive ROI.

## 6. Multi-JVM Case: Conditional Sharing Benefits

Traits making AppCDS worthwhile:

- Multiple JVM processes with the **same JDK build** and identical compatible application artifacts.
- Frequent startups: scale out/in, serverless-like instances, jobs, test workers, rolling deployments.
- Many classes/frameworks loaded during startup.
- Processes map the **same underlying archive** and the OS supports sharing file-backed pages.
- Acceptable archive size and regeneration cost.

Cases where benefit is small or nullified:

- Each instance has a different classpath/embeds differently built JARs;
- Each process creates its own archive in ephemeral filesystem;
- Container images differ heavily without layer reuse;
- Archives are incompatible with newer JDK builds and routinely skipped;
- Application startup is mostly bound by databases/networks/remote services;
- Many classes are dynamically generated/loaded and unarchivable along needed paths;
- Service runs a single long-lived instance and startup is not a KPI.

**Trap:** "Having 100 pods" does not automatically mean "100 pods share every AppCDS page." Sharing operates at the **OS file-backed memory mapping and underlying storage** level, rather than coordinating RAM across distinct Kubernetes hosts.

## 7. Compatibility Limits With JDK Builds

A major practical limit of AppCDS: the archive is tightly bound to the JVM environment that created it. Oracle documentation emphasizes archive contents are **specific to each JDK build**. Changing JDK version, patch, vendor, or certain VM options can stop the archive from being used properly.

### 7.1. What must be verified when reusing an archive

1. Whether the **actual runtime JDK** and the dump-time JDK are compatible per that JVM's rules.
2. Whether **architecture/ABI/VM configuration** align.
3. Whether the program's **classpath** satisfies identical or prefix rules relative to archive creation time.
4. Whether any **JARs** in classpath/module path changed since dump time.
5. Whether **module-related options** match archive conditions.
6. Whether the **base archive** depended upon by the dynamic/top archive still exists and matches.
7. Whether file read permissions and archive integrity are intact.
8. Whether JVM logs confirm the archive was mapped and app classes loaded from it.

Failure mode example:

~~~text
Day A: JDK 17.0.x build, app.jar v1, app-v1.jsa
Day B: swap app.jar to v2 while still using app-v1.jsa
Day C: change image to a different JDK build without regenerating archive
~~~

In this situation, do not **assume** the archive remains valid. Depending on startup flags and mismatch type, the JVM may skip the archive or fail startup. Results must be verified via logs and tests; file existence alone is insufficient.

### 7.2. Do not use `-Xshare:on` as a production policy

Oracle documentation defines:

- `-Xshare:auto`: allows using shared archive when possible (common/default mode).
- `-Xshare:off`: disables CDS, useful as a test control.
- `-Xshare:on`: **forces** CDS usage; if archive is unusable, may cause VM error/exit at startup. Oracle explicitly states this is a **testing** flag, not recommended for production.

**Do not** configure `-Xshare:on` across all production environments solely to "enforce optimization." Reliable startup outweighs guaranteeing an archive is used in every scenario. Use logs/metrics to spot when the feature is skipped and set up proper artifact regeneration pipelines.

## 8. Classpath, Module Path, and Class Loader Limits

Per modern JDK `java` documentation, AppCDS carries key constraints:

- Classpath and module-path for archiving **should not contain non-empty directories** under documented constraints; the reliable demo approach is packaging into a **JAR**.
- With `--module-path`, documentation supports **modular JARs**; exploded modules are not a general archivable format in the documented workflows.
- Runtime classpath must **match or extend as a prefix** the archive-creation classpath (per rules documented for that archive type).
- JARs in classpath/module-path **must not be modified** after archive creation if expecting contract-compliant reuse.
- Certain module flags or module loading overrides can disable CDS, invalidate partial optimizations, or prevent archive usage.
- Custom class loaders may be supported by AppCDS **conditionally by implementation**, yet there is no guarantee all classes created/loaded by all loaders get archived. Dynamic proxies, generated classes, runtime transformations, and bytecode agents require empirical verification.

### 8.1. Why isn't `java -cp classes Main` a good AppCDS demo?

~~~bash
javac -d classes AppCdsStorageDemo.java
java -cp classes AppCdsStorageDemo
~~~

This is valid for **running normal Java**, yet is not the optimal workflow to measure AppCDS for application classes: the app sits inside a **non-empty directory**. To test archiving cleanly, package into a JAR:

~~~bash
jar --create --file app.jar -C classes .
java -cp app.jar AppCdsStorageDemo
~~~

**Do not conclude** "Java cannot run classes from directories when CDS is on": constraints apply to archiving and CDS coverage levels. Some JVMs may skip ineligible app classes while still using default CDS for JDK core classes.

### 8.2. How to tell application classes were actually archived?

Seeing logs like this is not enough:

~~~text
java.lang.Object source: shared objects file
~~~

Core JDK classes can come from the **default CDS archive** even when the app-specific archive is unused. To prove AppCDS, look for **application-defined classes**, e.g.:

~~~text
AppCdsStorageDemo$Report source: shared objects file (top)
~~~

This is an abridged log excerpt tested on a current JDK; exact output, `(top)` label, and timestamps can vary by JDK/version. If no application classes appear in the archive, investigate why rather than claiming all classes are optimized.

## 9. Static Archive vs Dynamic Archive: Cost Differences

### 9.1. Static workflow (Java 10 feature legacy, still supported)

A static AppCDS archive can be built from a **class list** using operations supported on modern JDKs:

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist \
     -cp app.jar AppCdsStorageDemo

java -Xshare:dump \
     -XX:SharedClassListFile=app.classlist \
     -XX:SharedArchiveFile=app-static.jsa \
     -cp app.jar
~~~

This is a **POSIX shell** example using `\` line continuations, assuming `app.jar` is packaged properly and using a HotSpot/JDK supporting the flags. On PowerShell, write each command on one line or use PowerShell line continuation rather than pasting POSIX `\` verbatim.

Costs:

1. Run workload to collect class list (usually creates an intermediate file).
2. Generate static archive and verify.
3. Store matching versions of archive and dependencies.
4. Regenerate when application/JDK/relevant conditions change.

A static dump may enable different optimizations than a dynamic dump, though cost and effectiveness must be measured on the real JDK. Do not assume static archives are always smaller or always faster than dynamic archives.

### 9.2. Dynamic archive, since Java 13, suited for modern demos

A common approach on JDK 17+:

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa \
     -cp app.jar AppCdsStorageDemo

java -XX:SharedArchiveFile=app.jsa \
     -cp app.jar AppCdsStorageDemo
~~~

The first run **executes the app and creates the archive at JVM exit**; the second run uses that archive. No manual class-list export step like the static workflow is needed. **This feature did not appear immediately in Java 10**: JEP 350 introduced Dynamic CDS Archives in Java 13. The lesson uses modern APIs connected to Java 10 AppCDS foundations, adhering to avoiding obsolete instructions.

Storage advantages of a dynamic top archive:

- Can reuse the **default base CDS archive** already bundled in the JDK.
- A dynamic archive usually supplements only classes absent from the base, avoiding re-storing the entire base.
- Oracle notes dynamic archives generally use **less disk** than an equivalent static archive in suitable cases, since they do not duplicate classes already in the static base.

Limitations:

- Dynamic archive depends on its base archive. Changing JDK build/base can make the top unusable.
- Writes the archive when the process **exits in a dump-permitting manner**; crash/kill/hard termination may skip creating the file.
- Warm-up traversing only part of the app captures a smaller class set.
- Never point multiple concurrent dump jobs at a single output path without coordination; can cause overwrites/races/corrupt files.
- If a container lacks a writable path when needing to dump, archive creation can fail.
- Dynamic top still occupies disk; it is not auto-deleted when consuming processes finish.

### 9.3. Base + top: common limit in modern JVMs

Per Oracle JDK 25, the JVM can use at most **two archives** in the documented CDS model:

~~~text
base static archive  +  top dynamic archive
        │                        │
  classes.jsa (JDK)          app.jsa (application)
~~~

When specifying a single **dynamic archive** via `-XX:SharedArchiveFile=app.jsa`, the JVM can use info stored in top to locate the matching base archive.

When specifying both explicitly in one option:

~~~text
-XX:SharedArchiveFile=base.jsa:app.jsa   (POSIX)
-XX:SharedArchiveFile=base.jsa;app.jsa   (Windows)
~~~

The path separator **differs by OS**. Do not join with `:` verbatim on Windows. The lesson's Java 17+ example passes **only one top archive path** to avoid this difference.

Do not conclude "two archives" means arbitrarily stacking an unlimited chain of top archives across multiple apps. For multiple apps, each app/version typically gets its own top archive paired with a matching base.

## 10. Creating Workload-Matched Archives: Selecting Classes to Avoid Wasting Disk

AppCDS delivers the most value when the application actually **loads and uses** archived classes at critical moments, especially startup. Thus, picking a representative workload matters more than trying to archive every class across all libraries.

### 10.1. Scope too narrow

If a trial run only runs `main` and exits immediately, many classes loaded when the framework initializes HTTP servers, ORM, security, or message consumers will be missing from the top archive. The result is a small archive with little real startup improvement.

### 10.2. Scope too broad

If a trial run activates every feature flag, rare job, admin endpoint, or integration path not executed during normal startup, the archive can hold substantial rarely used data. This increases:

- Disk bytes of archive and image;
- Build/warm-up duration;
- Sensitivity to JAR/module dependency changes;
- Distribution and retention costs across releases.

**Do not archive "every class from every JAR" just because you see libraries in the dependency tree.** A large library may hold thousands of classes while only a few dozen run at startup.

### 10.3. Workload should reflect the deployment cycle

A dump scenario might:

1. Start the app with non-business-mutating configuration;
2. Initialize commonly used modules and endpoints;
3. Issue a representative set of simulated requests if the goal includes optimizing loading those classes;
4. Ensure no real data is mutated or unauthorized external services called;
5. Exit cleanly so dynamic dump writes the archive;
6. Restart using the archive, inspect class logs, and benchmark.

Note: If your measurement target is **startup** while warm-up loads many classes appearing much later, archive cost rises for little startup gain. Choose class coverage based on the **measurement target**, not "bigger archive is better."

## 11. Java 17+ Program Tested on Current HotSpot JVM

The example below builds a small Java program with a record and two application classes. The program **does not depend on AppCDS APIs**; whether an archive is used is controlled by the **Java launcher**. This lets us compare outputs on identical workloads.

Save the file with exact name **`AppCdsStorageDemo.java`**:

~~~java
import java.util.List;
import java.util.stream.Collectors;

public final class AppCdsStorageDemo {
    record Event(String service, int cost) {}

    static final class Report {
        static int totalCost(List<Event> events) {
            return events.stream().mapToInt(Event::cost).sum();
        }
    }

    public static void main(String[] args) {
        var events = List.of(
                new Event("auth", 2),
                new Event("catalog", 5),
                new Event("search", 3));
        System.out.println("events=" + events.size());
        System.out.println("total-cost=" + Report.totalCost(events));
        System.out.println("services=" +
                events.stream().map(Event::service)
                        .collect(Collectors.joining(",")));
        System.out.println("first-service=" + events.get(0).service());
        System.out.println("same-result-with-cds=true");
    }
}
~~~

**Note on the final line:** `same-result-with-cds=true` here is a **fixed illustrative label** making outputs easy to compare, not Java inspecting CDS itself. Real archive proof must come from **CDS/class loading logs** and identical stdout across runs, not from this label.

Compile, package JAR, and run (POSIX shell):

~~~bash
mkdir -p classes
javac --release 17 -encoding UTF-8 -d classes AppCdsStorageDemo.java
jar --create --file app.jar -C classes .

# Control run without CDS:
java -Xshare:off -cp app.jar AppCdsStorageDemo

# Dynamic archive creation run; writes app.jsa on exit:
java -XX:ArchiveClassesAtExit=app.jsa \
     -cp app.jar AppCdsStorageDemo

# Run reusing app.jsa:
java -XX:SharedArchiveFile=app.jsa \
     -cp app.jar AppCdsStorageDemo
~~~

On Windows PowerShell (with JDK 17+ in PATH):

~~~powershell
New-Item -ItemType Directory -Force -Path .\classes | Out-Null
javac --release 17 -encoding UTF-8 -d .\classes .\AppCdsStorageDemo.java
jar --create --file app.jar -C .\classes .

java -Xshare:off -cp app.jar AppCdsStorageDemo
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar AppCdsStorageDemo
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsStorageDemo

Get-Item .\app.jar, .\app.jsa | Select-Object Name, Length
~~~

Run inside a **separate test directory**; do not write archive files into JDK installation directories or paths holding critical artifacts. Commands assume a single dump process and `app.jsa` created fresh; on reruns, manage versioned/cleaned files via a dedicated workflow rather than overwriting an actively served archive.

### 11.1. Program stdout

**The following stdout lines were verified without CDS, when creating the archive, and when re-running from the archive on a current JDK**:

~~~text
events=3
total-cost=10
services=auth,catalog,search
first-service=auth
same-result-with-cds=true
~~~

Business correctness must remain **unchanged** across runs. AppCDS optimizes the class-data loading path rather than altering program computation results.

### 11.2. Checking that the archive was created

After dumping, run:

~~~bash
ls -lh app.jar app.jsa
~~~

or PowerShell:

~~~powershell
Get-Item .\app.jar, .\app.jsa |
    Select-Object Name, Length
~~~

In a test run on JDK 24 in the verification environment, the JAR was roughly **3,145 bytes** and the dynamic archive **393,216 bytes**. **These numbers are not claimed as exact outputs for every compilation/JDK, nor should they be used to predict costs of other applications.** They only serve as empirical proof that a small archive can carry noticeable fixed size overhead.

### 11.3. Proving the archive was loaded via logs

~~~bash
java -Xlog:cds=info -Xlog:class+load=info \
     -XX:SharedArchiveFile=app.jsa \
     -cp app.jar AppCdsStorageDemo
~~~

In verified logs on a current JDK, entries equivalent to this appeared:

~~~text
[info][cds] Mapped dynamic region ...
[info][class,load] AppCdsStorageDemo$Report source: shared objects file (top)
~~~

These are **representative extracted lines, not full logs or verbatim timestamps**. Ordering, tags, mapped regions, and class-source phrasing can vary across JDK versions. `-Xlog:class+load=info` emits many lines; enable only during testing/diagnostics or filter logs appropriately.

To inspect on Linux:

~~~bash
java -Xlog:cds=info -Xlog:class+load=info \
     -XX:SharedArchiveFile=app.jsa \
     -cp app.jar AppCdsStorageDemo 2>&1 |
     grep -E 'Mapped dynamic|AppCdsStorageDemo.*shared objects'
~~~

Seeing only core class `java.lang.Object` loaded from the archive is not enough to prove **application classes** in the top archive were used. Look for `AppCdsStorageDemo`, `AppCdsStorageDemo$Report`, or other application classes.

### 11.4. Correct output does not let you guess performance

Three identical stdout prints **do not automatically prove**:

- How many milliseconds startup dropped.
- How many MiB RSS/PSS dropped.
- That the archive file is 100% mmapped and 100% shared.
- How many classes were saved or loaded successfully from the archive.
- Whether it remains compatible across JDK/JAR changes.

Those require **logs, measured metrics, runtime conditions, and controlled experiments**. The demo confirmed the archive was created and certain application classes loaded from the top archive; performance/footprint gains for a real project must be measured separately.

## 12. Costs Beyond File Size

To decide whether AppCDS is worth using, also factor in:

| Cost Type | When It Occurs | Consequence |
| --- | --- | --- |
| Build/dump CPU | Each time archive is built | Increases CI time/compute |
| I/O reading JAR and writing archive | During warm-up and dump | Consumes bandwidth/IOPS, takes time |
| Startup warm-up | Running workload to load classes | Must simulate environment safely |
| Disk for `.jsa` | After dumping | Increases artifact/image footprint |
| Disk for classlist | With static workflow if using separate file | Requires managing/cleaning intermediate files |
| Temporary workspace | CI builds, container layers | Easily forgotten/quota errors |
| Distribution/registry traffic | Every rollout/image pull | Can slow deployment startup |
| Retention/rollback | Retaining multiple releases/JDK builds | Increases long-term cost |
| Runtime memory map/page faults | Each time JVM uses archive | May improve overall, yet still incurs memory/IO per workload |
| Incompatibility management | JDK/JAR/config changes | Using old archive may fail or be skipped |
| Security/integrity | Artifact storage/access permissions | Archive must be trusted and protected |
| Observability | Logging, A/B benchmarks, metrics | Requires monitoring to spot regressions |

An archive saving 20 ms of startup while adding 200 MiB to an image may or may not be worthwhile depending on the system: for jobs spawning thousands of JVMs/day, 20 ms may matter; for a single long-lived JVM service, storage overhead may not pay off. Never set a single threshold for all projects.

### 12.1. Cost of regenerating on upgrades

Each JDK patch upgrade, vendor/distribution change, app JAR change, or major module flag change may require **regenerating and QA-ing** the archive. Dumping on every process start and discarding at exit can sometimes cost more overall than the startup benefit.

A sensible pipeline typically builds the archive **once per specific artifact/JDK pair**, packages or publishes it by version, and lets multiple JVM instances reuse it. When deploy versions are numerous or configs/classpaths change constantly, include invalidation and rebuild costs in the ROI calculation.

## 13. AppCDS in Containers and Kubernetes

### 13.1. Where does the archive live inside an image?

Common options:

- Archive baked into an **image layer** next to the application JAR, built with the exact JDK distribution.
- Archive placed on a **read-only volume/shared storage** where multiple processes access the exact underlying file.
- Archive built in a **build stage** and copied into the runtime image, avoiding keeping unneeded build tools in the runtime image.
- Archive created **at runtime** on a writable volume; requires quotas/permissions and avoiding redundant duplicate creation.

Do not assume a container's filesystem allows dumping. Minimal images/containers often use a read-only root filesystem; running `-XX:ArchiveClassesAtExit=...` to an unwritable path will fail archive creation.

### 13.2. Identical data is not guaranteed shared across hosts

Containers on the **same host** can leverage file-backed pages if sharing the exact underlying file/backing layer and permitted by the runtime. Pods on **different hosts** do not automatically share physical RAM; each host has its own page cache. Registry deduplication and image-layer reuse help storage/bandwidth but **do not mean cross-host RAM sharing**.

### 13.3. Store by version without overwriting in-use files

Illustrative layout:

~~~text
/runtime/jdk-build-A/
  apps/
    service-v17/app.jar
    service-v17/app-v17.jsa
    service-v18/app.jar
    service-v18/app-v18.jsa
~~~

Making archive paths immutable by **JDK build + app version + relevant configuration** helps:

- Roll back easily without mixing up archives;
- Avoid races when multiple processes dump;
- Avoid overwriting files already mmapped by JVMs;
- Clean up old versions cleanly once no process uses them;
- Audit artifact provenance easily.

If images are signed/scanned, manage the archive with the same provenance as the JAR/JDK; never let untrusted users swap `.jsa` files arbitrarily.

### 13.4. What should CI do?

Illustrative pipeline:

~~~text
1. Resolve & pin exact JDK build.
2. Build/test app JAR and dependencies.
3. Run representative workload to generate archive.
4. Verify archive file exists and is non-empty.
5. Run smoke test with archive + class load log.
6. Compare correctness, startup, PSS/CPU under identical conditions.
7. Publish JDK+JAR+archive under immutable version.
8. Roll out and monitor startup/memory; roll back on regression.
9. Clean up unused archives per retention policy.
~~~

Do not dump using a CI machine's JDK and then run a different JDK in the runtime image without compatibility verification. Some containerized workflows use the exact same base runtime image for build/dump and deploy to avoid mismatches.

## 14. Measuring Startup Properly and Avoiding Hasty Conclusions

Benchmarks should compare at least:

1. **Production baseline:** start the real JDK with default CDS as normal (no top AppCDS).
2. **AppCDS enabled:** same JDK/JAR/flags/workload, adding only the generated top archive.
3. **CDS disabled:** `-Xshare:off` as a **diagnostic control**, not as the sole baseline if normal production already uses default CDS.

Comparing only `-Xshare:off` against AppCDS conflates **default core CDS** and **application classes CDS**, easily exaggerating AppCDS's individual benefit.

### 14.1. Controlling variables

- Identical JDK build and runtime flags.
- Identical JVM heap/GC settings, CPU quota, memory limits.
- Identical versions of JAR/dependencies/classpath.
- Identical startup volume, readiness endpoints, and external service states.
- Clear warm-up/file cache conditions; hot and cold disk caches yield different numbers.
- Run **multiple times**, compare median/percentiles, never pick one "best" result.
- Separate JVM startup, framework boot, service readiness, network/database initialization.
- Measure footprint with **1 JVM** and with **N JVMs on the same host**, using PSS/private memory appropriately.
- Measure artifact/registry size and archive creation time.

### 14.2. Suggested metrics

| Metric | Why Needed |
| --- | --- |
| Startup-to-main or main-to-ready | Identify where startup improved |
| p50/p95 startup latency | Avoid single-run judgment |
| App classes loaded from top archive count | Verify the archive is actually working |
| Archive bytes, JAR/image bytes | Account for storage overhead |
| Warm-up/dump duration | Account for build cost |
| RSS and PSS (when available) | Distinguish resident/private/shared memory |
| CPU and page faults | Determine if workload has I/O/class loading bottlenecks |
| Number of JVMs / host | Estimate sharing opportunity |
| Count of archive invalidations | Measure operational cost |
| Startup failures caused by archive | Verify rollout resilience |

### 14.3. A relative cost-comparison formula

A **simplified** model can be sketched:

~~~text
Benefit value over a period
≈ (startup_time_saved × number_of_starts × cost_per_time)
  + (shared_memory_saved × duration × cost_per_memory_time)

Cost over the same period
≈ archive_build_cpu_io
  + extra_storage × retention × cost_per_byte_time
  + extra_distribution_bytes × network_cost
  + operational_testing_and_rebuild_cost

Use only if units, cost coefficients, and measured data are grounded.
~~~

The formula only aids **quantitative reasoning**; monetary costs cannot be computed without electricity, compute, storage, billing policies, and actual startup counts. Lower startup time may deliver SLO/UX value not fully captured in currency; base conclusions on product requirements.

## 15. Maintaining AppCDS: JDK Upgrades, JAR Edits, and Rolling Deploys

### 15.1. JDK upgrade

If switching JDK from build A to build B:

- **Do not carry over the old AppCDS archive assuming it will run.**
- Re-run the dump workflow on the target JDK build or use a clearly contracted regeneration mechanism.
- Check dynamic archive pairing with the matching base JDK.
- Run smoke tests, verifying app classes load from the archive.
- Version the archive with JDK and app artifacts.
- Keep the old copy for rollback if any workload still runs on JDK build A.

### 15.2. Updating dependencies

Even if changing just one JAR slightly:

- Classpath content/checksum or metadata changes can make the archive incompatible.
- Do not overwrite the JAR inside a running image expecting the old archive to update itself.
- Build app artifact + archive in the same release transaction, keeping immutable paths.
- Test reflection/service-loader class loading features.
- If a JAR file changes after archiving, Java launcher docs note the archive may **not be loaded**.

### 15.3. Config changes have varying effects

Business config like a feature flag does not necessarily change classpath files, yet if it dictates **which classes load during a trial run** or alters module graph/classloader behavior, archive contents/effectiveness can shift. Do not rebuild solely because any environment variable changed; identify **which factors actually affect archive validity and coverage**.

### 15.4. Coordinating dump / cleanup across multiple instances

Do not let hundreds of pods write `app.jsa` to the same path on a shared volume. The safe method is usually dumping once during **build/preparation**, then publishing read-only. If creating at runtime is unavoidable, use private files, proper locking/coordination, integrity checks, and atomic publication before consumers read it; do not invent an ad-hoc live-archive overwrite protocol.

## 16. When Should Custom AppCDS Not Be Enabled?

A system can still use the **JDK's default CDS** without needing a **custom top archive**.

### 16.1. Unsuitable by workload

- Rare startups, very long-running continuous services with no footprint pressure.
- Startup time dominated by network/database migrations rather than class loading.
- Very small applications; `.jsa`/CI overhead outweighs gains.
- Container image size/network pull costs exceed saved class loading time.
- Critical classes loaded by loaders/generators ineligible for archiving in the current workload.
- Frequent JDK/JAR upgrades without a reliable archive regeneration pipeline.
- Unable to guarantee writable dump paths or protected artifact publishing.
- Unable to measure/verify the archive actually loads.

### 16.2. When should you try it?

- Multiple JVMs on the same host sharing JDK/artifacts;
- Frequent starts/scaling, sensitive to startup latency;
- Large frameworks loading many classes before readiness;
- Archive size fits reasonable image/storage quotas;
- CI/CD builds with the exact JDK and reuses versioned artifacts;
- Logs/metrics and rollback exist if benefits are small.

There is no need to enable AppCDS just to "run Java 10 properly." It is a **performance/footprint optimization option**, not a requirement to run Java applications.

## 17. Security Risks and Archive Integrity

A CDS archive holds internal JVM data prepared for memory mapping; **do not** treat it as a text data file anyone may edit freely.

### 17.1. Provenance control

- Build archives from **trusted** JDK/distributions, application JARs, and dependencies.
- Apply read-only permissions on deployed files.
- Do not grant ordinary users write access to archives loaded by service JVMs.
- Sign/verify artifact hashes per supply-chain pipelines where appropriate.
- Reject archives downloaded from unknown sources instead of trying to force-load them.
- Maintain JDK build and app release provenance tied to the archive.

### 17.2. `-XX:+VerifySharedSpaces` does not replace authentication

The Java launcher has `-XX:+VerifySharedSpaces`, checking shared archive integrity via **CRC32** to detect accidental corruption. Oracle notes ensuring the archive cannot be modified by unauthorized parties remains the operator's responsibility. **CRC32 is not a cryptographic signature** and does not stop intentional attackers from tampering with artifacts.

### 17.3. Do not assume secrets/sessions are safely cached in archives

AppCDS is not a mechanism to freeze full **runtime business state**, secret vaults, or credentials. Even for JVM-archived data, never design applications by feeding sensitive info into a trial run assuming the archive is encrypted or secret. Always audit data inputs, artifact generation pipelines, and access permissions.

## 18. Common Troubleshooting

| Symptom | Causes to Investigate | Check Steps |
| --- | --- | --- |
| `app.jsa` missing after dump | Process did not exit cleanly, lacking write permissions/quota, or unsuitable workload/config | Exit code, stderr, path, disk, flags |
| `app.jsa` exists but app classes do not load from top | Classpath/JAR/loader changed or classes ineligible | `-Xlog:cds=info` and `-Xlog:class+load=info` |
| Default CDS loads, AppCDS does not | Base/core archive works, top skipped | Look for **app class** traces, not just Object |
| Archive skipped after JDK upgrade | Archive depends on different JDK build/base | Rebuild with exact runtime JDK |
| Rolling deployment loses AppCDS benefit | Each version/path differs without a new archive | Package top per release |
| `-Xshare:on` causes startup failure | Forces loading an unusable archive | Avoid in production, use auto |
| Image size grows significantly | Adding top + JAR/JDK + multiple layers/versions | Measure `Length`, image bytes, retention |
| Each JVM's RSS "increases" | RSS counts mapped shared pages in each process | Measure PSS/private and fleet total |
| Archive has more bytes than JAR | Uncompressed optimized representation, fixed overhead | Compare proper units, profile benefit |
| No startup reduction | Workload missed hot classes or bottleneck outside class loading | Loaded class logs, startup profile |
| No RAM drop with a single JVM | Multi-process sharing absent, private memory remains | Check PSS/USS with multiple JVMs |
| `-cp classes` yields no app class CDS | Non-empty directory may be ineligible | Package classes into a JAR |
| Dynamic archive unusable | Missing/changed base archive or different dump conditions | Check JDK, base, logs |
| File editable by other users | Supply-chain/integrity risk | Immutable artifact + filesystem permissions |
| One benchmark good, another poor | Different file cache/JIT/container/quota | Repeat measurements, hold variables fixed |

### 18.1. Effective investigation order

1. Verify the **exact same JDK build and JAR** were used at dump time.
2. Verify the `.jsa` file exists, has proper read permissions, and was not altered.
3. Check JVM options and module/class paths.
4. Enable `-Xlog:cds=info` for archive load/skip info.
5. Enable `-Xlog:class+load=info` when needing proof of app classes.
6. Check the ratio of required classes successfully archived.
7. Compare **default CDS vs top AppCDS** control runs.
8. Measure startup, PSS/private memory, and storage/CI overhead.
9. If the archive is unusable, **do not overwrite a live one**; regenerate a properly versioned artifact.

## 19. Misconceptions to Eliminate During Design Reviews

| False Statement | Accurate Correction |
| --- | --- |
| "AppCDS compresses JARs to save disk" | AppCDS creates an **extra archive**; archived class data is usually no smaller than compressed JARs |
| "A 100 MiB archive means each JVM loses 100 MiB of private heap" | The archive is memory-mapped; heap differs from resident/shared file pages |
| "20 JVMs means 20 copies of `.jsa` on disk" | If sharing the same backing file on a host, there can be just one copy |
| "Shared file means sharing RAM across all hosts" | Physical RAM is shared only within matching OS/host scope |
| "Summing RSS gives total physical RAM of shared CDS" | RSS can double-count; use PSS/private |
| "A `.jsa` file existing proves the app uses it" | Must check CDS logs and app class sources |
| "`java.lang.Object` coming from shared file is enough" | That may be default JDK CDS, not top AppCDS |
| "With an archive, the JAR is unnecessary" | The archive is auxiliary; JARs/resources/classpath remain essential |
| "Archive auto-updates when the JAR changes" | Must rebuild/verify per compatibility rules |
| "Same Java major version guarantees archive reuse" | JDK build and VM/configs also matter |
| "Dynamic archive came in Java 10" | AppCDS came in Java 10; dynamic dump came in **Java 13** |
| "Dynamic archive always replaces all of base CDS" | Top usually **depends on** the base archive |
| "Archiving all classes is always optimal" | Cold classes add useless storage overhead |
| "`-Xshare:on` is better in production" | Oracle advises using this flag only for **testing** |
| "`-Xshare:off` is a fair production baseline" | Production usually runs default CDS; compare both |
| "100% of archive size becomes resident RAM immediately" | `mmap` does not mean every page is resident |
| "Can overwrite a mmapped `.jsa` to update it" | Versioned/immutable archive paths are safer |
| "CRC32 is a security signature" | CRC32 detects unintentional corruption, does not authenticate |
| "An inactive archive means the app cannot run" | With `-Xshare:auto`, the JVM skips the archive and keeps running |
| "A small file has zero overhead" | Fixed metadata/alignment can look large for tiny demos |

## 20. Self-Check Questions With Answers

**Question 1.** Which JEP and JDK introduced AppCDS?

**Answer:** **JEP 310**, in **JDK 10**. It extended CDS to eligible application class data.

**Question 2.** Did dynamic dump via `-XX:ArchiveClassesAtExit` exist in Java 10?

**Answer:** No; it appeared in **JDK 13** (JEP 350), and remains an appropriate workflow on modern JDKs.

**Question 3.** Does AppCDS replace JAR files?

**Answer:** No. AppCDS is an auxiliary archive for class loading. JARs/dependencies/resources remain needed by the program and archive constraints.

**Question 4.** How does Oracle describe archive class data size relative to JAR class data?

**Answer:** Roughly **2–5 times larger** due to a format optimized for JVM loading. Do not apply that factor to the entire JAR/assets and treat it as exact.

**Question 5.** Does a 3 KiB `app.jar` and a few-hundred-KiB `app.jsa` prove the dump failed?

**Answer:** No. Fixed overhead, alignment, and auxiliary class/metadata can make archives much larger for tiny examples; inspect logs to verify usage.

**Question 6.** Does `RSS × JVM count` equal total physical RAM used for shared pages?

**Answer:** No. RSS can count the same file-backed shared pages across multiple processes; PSS/private metrics are more informative.

**Question 7.** Does a 50 MiB AppCDS archive force each JVM to grow its heap by 50 MiB?

**Answer:** No. The archive is memory-mapped, separate from heap. RSS and residency of mapped pages depend on workload/OS.

**Question 8.** Why can one archive be used by multiple JVMs while storing only one file on disk?

**Answer:** Because JVMs can open/map the same underlying archive file. However, different hosts do not automatically share physical RAM.

**Question 9.** After upgrading a JDK patch, can an old AppCDS archive be reused without checking?

**Answer:** Should not. The archive depends on JDK build/base and configuration; regenerate/verify with the runtime being deployed.

**Question 10.** Does seeing `java.lang.String source: shared objects file` prove top AppCDS is working?

**Answer:** Not yet. That may be the JDK's default CDS. Look for application classes loaded from the top archive.

**Question 11.** Why should applications be packaged into JARs when testing AppCDS?

**Answer:** Because CDS/AppCDS constraints on classpath/module-path favor JARs and do not archive classes from non-empty directories per current documented workflows.

**Question 12.** If you dump a workload that misses critical startup classes, what happens to effectiveness?

**Answer:** The archive lacks many target classes, so startup benefit may be low; use a representative workload.

**Question 13.** Why is archiving all libraries a poor idea?

**Answer:** Many classes go unused; it increases disk, dump time, and artifact churn for little startup gain.

**Question 14.** Should `-Xshare:on` be used in production to guarantee performance?

**Answer:** No. Oracle states `-Xshare:on` is for testing because an invalid archive can cause the JVM to exit at startup; use auto and proper monitoring.

**Question 15.** What baseline is fair when evaluating **AppCDS-specific** benefits?

**Answer:** Compare a production runtime using default CDS **without top AppCDS** against the identical runtime **with top AppCDS**; `-Xshare:off` is an additional control.

**Question 16.** Can a dynamic top archive be independent of the default base archive?

**Answer:** Typically no. Top can hold info/references to the base; a matching base/JDK build is needed.

**Question 17.** When JDK or JAR changes, what must a rollout do with the archive?

**Answer:** Build/verify a new archive per new version/conditions, smoke test, publish an immutable artifact, and clean up old archives once unused.

**Question 18.** Are image size and network cost relevant to AppCDS?

**Answer:** Yes. Adding `.jsa` to an image can enlarge the image/pull, even though JVM startup after pulling may become faster.

**Question 19.** Does `-XX:+VerifySharedSpaces` replace artifact signing?

**Answer:** No. CRC32 only helps detect accidental corruption, not cryptographic signatures or write-permission controls.

**Question 20.** Why might dumping on a laptop JDK and deploying the archive to another JDK image fail?

**Answer:** Because archives are specific to the JDK build and related VM/classpath conditions; use an environment matching the real runtime.

**Question 21.** Can you look at `app.jsa` size and conclude the exact same number of bytes of RAM are saved?

**Answer:** No. That is disk bytes; memory sharing and resident footprint must be measured separately by workload and JVM count.

**Question 22.** When is not using custom top AppCDS reasonable?

**Answer:** When startup is unimportant, measured gains are tiny, artifact/storage/CI costs are high, archives invalidate frequently, or classloader/JDK constraints cost more to manage than they return.

## 21. Checklist Before Enabling or Releasing an AppCDS Archive

1. **What KPI needs improvement?** Startup-to-ready, PSS, multi-JVM concurrency, or compute cost?
2. **Distinguished default CDS from custom AppCDS?** Does the control keep default CDS?
3. **Does the dump-time JDK build match the real runtime image?**
4. **Are classpath and JAR versions pinned?** Are there non-empty directories/exploded modules to address?
5. **Does dynamic top depend on a base archive?** Is the base bundled in the same image?
6. **Do runtime module/VM flags match dump time closely enough to use the archive?**
7. **Did warm-up load genuinely critical classes?** Did it trigger unwanted side effects?
8. **After dumping, is there a non-empty file and successful exit code?**
9. **Do logs show application classes coming from the top shared archive?**
10. **Measured bytes of JAR, `.jsa`, and total image artifacts?**
11. **Measured allocated disk blocks/registry transfers if they matter?**
12. **Accounted for archives per app version, JDK build, and rollback retention?**
13. **Avoided re-dumping inside every pod/process?**
14. **Have immutable naming, artifact integrity, and access control processes?**
15. **Measured startup multiple times under identical file cache/CPU/memory quotas?**
16. **Compared PSS/private memory with multiple JVMs on the same host?**
17. **Monitoring logs for skipped archives after rollouts/JDK upgrades?**
18. **Avoided `-Xshare:on` in production?**
19. **Have a cleanup policy for old top archives once no process uses them?**
20. **Have evidence total benefits exceed disk, CI, image-pull, and operational costs?**

## 22. Current Official Documentation and Verification Sources

1. [OpenJDK JEP 310 – Application Class-Data Sharing](https://openjdk.org/jeps/310): JDK 10 milestone and goal of extending class-data sharing to application classes.
2. [Oracle Java SE 17 – java launcher, Application Class Data Sharing](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): archived class data size vs JAR, static/dynamic archives, flags, and classpath constraints.
3. [Oracle Java SE 25 – java launcher, AppCDS](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): base/top model, static/dynamic archive creation, `jcmd VM.cds`, archive limits, JDK build compatibility, and verification options.
4. [Oracle Java SE 25 – Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): memory-mapped class metadata, cross-JVM sharing, `-Xshare:off/auto/on`, and recommendation against enabling `on` in production.
5. [OpenJDK JEP 350 – Dynamic CDS Archives](https://openjdk.org/jeps/350): dynamic CDS archives from JDK 13, clarifying it was not immediately in Java 10.
6. [OpenJDK JEP 341 – Default CDS Archives](https://openjdk.org/jeps/341): default archives since JDK 12, affecting performance comparison baselines.
7. [Oracle Java SE 17 – `jcmd`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): JVM diagnostic tool; `VM.cds` command depends on version/conditions.
8. [Oracle Java SE 17 – Unified JVM Logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): `-Xlog:cds=info` and `-Xlog:class+load=info` syntax.
9. [Red Hat – Speed up Java application startup time with AppCDS](https://developers.redhat.com/articles/2024/01/23/speed-java-application-startup-time-appcds): practical operational example and need to keep dump/runtime JDKs aligned.
10. [Linux procfs – `/proc/PID/smaps`](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html): how to inspect RSS/PSS/private/shared mappings on Linux to evaluate memory impact.

**Conclusion:** AppCDS can reduce class loading time and save **part of shared metadata memory across multiple JVMs** by reusing memory-mapped archive files. Yet the trade-off is the **`.jsa` file on disk**, warm-up/dump duration, packaging/distribution overhead, and compatibility maintenance across **JDK builds, JARs, classpaths, module flags, and base archives**. Do not judge from a single measurement. **Select truly important classes, package JARs, build archives matching the runtime JDK, check app class logs, measure startup alongside PSS/storage**, and decide by ROI. This is a conditional optimization, **not a promise that every app with AppCDS becomes smaller and faster**.