# CDS and Class Data Loading Overhead at JVM Startup (Java 10+)

## 1. Lesson Objectives

When a Java application starts up, the JVM needs to locate, read, and process information for many **classes** before fully running business components. For applications with many libraries, the number of classes involved in startup can range from hundreds to thousands. Reading and parsing `.class` files, building metadata, and preparing classes can contribute significantly to **startup time** and memory overhead.

**Class Data Sharing (CDS)** is a HotSpot JVM mechanism that reduces part of that work: shareable class data is prepared in advance and stored in a **shared archive**. When another JVM needs the matching classes, it can memory-map the pre-prepared information from the archive instead of repeating all of certain class-file processing steps.

**Application Class-Data Sharing (AppCDS)** extends this benefit to **application and library classes** beyond the core JDK classes. AppCDS was introduced with **JDK 10 — JEP 310**, and the CDS/AppCDS mechanism continues to evolve in newer JDKs.

After this lesson, you will:
1. Understand **which class data loading costs** CDS/AppCDS can save.
2. Distinguish between **class loading**, **linking**, **initialization**, running **static initializers**, framework initialization, and **JIT compilation**.
3. Know **what CDS contains, how it shares**, and why it is not a cache for the entire heap or all startup work.
4. Distinguish **base CDS** of the JDK from **AppCDS** containing application classes.
5. Create and use a **dynamic CDS archive** with a workflow still available on **JDK 17+**, with a standalone runnable example.
6. Verify whether classes are loaded from the archive using **JVM Unified Logging**.
7. Measure startup and memory footprint fairly, without fabricating speedup percentages.
8. Grasp constraints on JDK versions, classpath, JARs, runtime options, and deployment safety.
9. Know the relationship between traditional AppCDS and the **AOT cache** introduced in modern JDKs.

**Special Note:** This lesson only presents knowledge that **still applies today**. Historical Java 10 procedures are placed in the context of technological evolution and are not treated as the only configuration method for modern JDKs. Exercises use **Java 17+**, with no preview features required.

## 2. Why Does Class Loading Have Overhead During Startup?

To run an application, the HotSpot JVM needs to process the classes the program uses. A high-level model:

~~~text
Start Java process
        │
        ▼
Initialize JVM, bootstrap runtime
        │
        ▼
Locate requested classes
(JDK modules, application JARs, dependencies)
        │
        ▼
Read class bytecode bytes and parse class-file
        │
        ▼
Build and process class metadata
        │
        ▼
Load, link, verify/resolve as needed
        │
        ▼
Initialize class when actively used
(execute required <clinit> parts)
        │
        ▼
Run application code, initialize framework,
JIT warmup, I/O, network, data queries...
~~~

This is a **conceptual diagram**, not a guarantee that the JVM always executes each step in a simple linear order: the JVM can load classes on demand (*lazy loading*), resolve certain things later, and optimize depending on the implementation.

Several different costs should be distinguished:

| Cost | Typical Activity | Can CDS/AppCDS Affect It? |
| --- | --- | --- |
| Locating classes | Determine class source from JDK image, JAR, module/classpath, class loader | Can reduce work for matching classes in the archive |
| Reading `.class` | Access file/JAR, read class byte data | Can avoid re-reading/re-decoding partially via the archive |
| Parsing class file | Convert class-file format into internal JVM structures | **This is one of the main benefits** |
| Creating metadata | Create structures describing class, method, field, symbol... | Can use data already stored in the archive |
| Verification, linking, resolution | Check, prepare, and connect references | Depends on stage, JDK, and cache type; not skipped entirely by default |
| Running `static { ... }` | Initialize class when Java requires it | **Not skipped by classic CDS just because the class is in the archive** |
| Creating business objects | `new`, dependency injection, bean initialization | Not automatically cached in full |
| Performing I/O, SQL, HTTP | Connect to resources, network, filesystem | Not directly solved by CDS |
| JIT compilation and warmup | Compile hot paths, profiling | Different from the primary goal of traditional CDS |

**Significance:** If startup time is primarily spent reading/parsing metadata for thousands of classes, CDS can help. If startup time is primarily spent waiting for a database, loading network resources, or executing expensive business logic, CDS will not automatically eliminate those costs.

## 3. What Does CDS Do With Class Data?

Conceptually, the mechanism operates at **two points in time**.

### 3.1. Archive creation time

The HotSpot JVM prepares a selected set of classes and writes shareable data into a **CDS archive** (commonly using the `.jsa` extension with traditional workflows). Information in the archive is already organized in a way the JVM can use faster than reading and re-parsing class files from scratch.

An archive can be created:
- When building/distributing the JDK for base classes;
- After a trial run of the application (*training run*) to record which classes were used;
- Through manual or automatic archive creation mechanisms supported by the JDK version.

### 3.2. Subsequent application run time

When a new JVM starts and the environment is **compatible with the archive**, it can **memory-map** the archive and reuse the stored class information.

~~~text
Not leveraging archive for a class
    JAR/class bytes → read → parse → metadata → continue loading

Valid archive containing the class
    shared archive → map pre-prepared metadata → continue loading
~~~

Using an archive can reduce:
- The amount of repeated class-file reading and parsing;
- Part of the metadata creation overhead;
- Part of the native memory region for duplicate metadata across JVMs.

**Memory mapping** allows multiple JVMs on the same machine to share **read-only** data pages of the archive via the operating system's memory management mechanism. The JVMs remain **independent processes** with their own class initialization, heap, and application state.

**The entire archive does not need to be copied into the Java heap**. Shared class data regions typically reside in VM and OS memory mechanisms, not in a `HashMap` inside the Java heap directly managed by the application.

### An archive is not a "snapshot of the entire running application"

A CDS archive is not a snapshot of:
- The entire heap with live business objects;
- Database/socket connections;
- File descriptors;
- Threads or HTTP results;
- Mutable `static` state private to each process;
- Every class that might appear in the future.

Using an archive **must not alter program correctness or required side effects**. In particular, a `static initializer` is not considered already executed in every process merely because the class metadata is in the CDS archive.

## 4. How Do Base CDS and AppCDS Differ?

| Aspect | Base CDS | AppCDS |
| --- | --- | --- |
| Target class set | Primarily core/JDK library classes | Extends to eligible application classes and dependencies |
| Data source | Archive provided by the JDK or generated by configuration | Archive tied to the application/classpath/modules and training workload |
| Goal | Reduce overhead for base classes commonly appearing across many apps | Further reduce startup overhead when apps use many custom classes |
| Deployment coupling | Tightly coupled to matching JDK/VM | Coupled to both the JDK and the application JAR/module set |
| Activation in modern JDKs | Usually available and enabled by default | Depends on version and the application's archive/AOT strategy |
| Suitable for multiple JVMs on the same host | Yes | Yes, especially when multiple JVMs share the same class set and valid archive |

**Key milestones to remember:**
- **CDS** existed prior to Java 10 and has been improved across multiple releases.
- **JDK 10 / JEP 310:** brought **Application Class-Data Sharing** into HotSpot, expanding scope from base classes to application classes on the classpath.
- **JDK 12:** Oracle JDK distributions included a **pre-packaged default CDS archive** and commonly use it by default. Other JDKs also have similar CDS mechanisms depending on the distribution.
- **JDK 13:** added creating a **dynamic archive** via `-XX:ArchiveClassesAtExit`, making learning and deploying AppCDS more convenient than the manual class list workflow.
- **JDK 24+:** introduced the **Ahead-of-Time (AOT) cache** supporting additional ahead-of-time class loading/linking capabilities, built upon the CDS foundation. Newer JDKs offer richer AOT tooling and require reading version-appropriate documentation.
- **JDK 25+:** the AOT cache creation workflow was simplified; traditional CDS/AppCDS still needs to be understood when reading logs and when systems use `.jsa` archives.

Do not treat a Java 10 document containing an option that once had to be enabled separately as if it were the sole optimization advice for JDK 25+. The exercise below chooses the **dynamic CDS workflow still current on JDK 17+** to illustrate the essence of AppCDS.

## 5. Which Startup Costs Does CDS Reduce?

Let us break startup into estimated parts:

~~~text
Total startup (conceptual)
  = JVM bootstrap
  + find/read/parse classes
  + link/initialize classes as needed
  + library/framework initialization
  + object creation + I/O + application tasks
  + other costs
~~~

CDS primarily targets **class data loading and preparation costs**; if this portion is small relative to total startup time, the overall improvement ratio can also be small.

### Illustrative calculation model, not actual measured numbers

Suppose a startup in a **hypothetical model** has:
- 120 ms processing class metadata that can be optimized by an archive;
- 280 ms initializing the application, network, config, and other work;
- Total 400 ms.

If sharing hypothetically saves **60 ms** of the class portion:
- New startup in the model: **340 ms**;
- End-to-end time reduction: **15%**.

This is an **arithmetic example for analyzing limits**, not a claim that any JDK or application achieves 15%. If a real application spends most of its time waiting on the network, the benefit may be lower; if dominated by class loading, the benefit may be clearer.

### Does CDS speed up every method invocation?

There is no such guarantee. Traditional CDS targets startup and metadata. In a long-running program, once the system has started up and the JIT has optimized hot code, **steady-state throughput** may remain nearly unchanged.

Do not conflate:
- **Startup time:** from process start to the "ready" milestone.
- **Warmup time:** time to reach steady performance as the JVM profiles/JITs.
- **Steady-state throughput:** capacity once the system has stabilized.
- **First request latency:** latency of the first request, which may include lazy initialization.
- **Footprint:** memory accounted for, not just the Java heap alone.

CDS helps certain parts of **startup** and **native footprint**; other metrics require benchmarking and may require separate optimizations.

## 6. Shared Metadata, Native Memory, and Differences From Java Heap

Why can CDS save memory when running multiple JVMs?

Without sharing, each JVM must maintain its own metadata structures to represent identical classes. When sharing an archive, compatible **read-only** pages can be **physically shared via OS page mapping**. Thus, multiple processes can avoid duplicating part of the metadata.

Distinguish between:

| Term | Related To | What Not to Misunderstand |
| --- | --- | --- |
| **Java heap** | Objects and arrays created by the program | CDS does not share the entire heap across processes |
| **Metaspace / VM metadata** | Class/method info and VM data | Part of eligible class data can be prepared/shared |
| **Shared archive** | File containing data mappable into processes | Not equivalent to a JAR, not an application database |
| **RSS (resident set size)** | Resident pages accounted to each process | Shared pages can appear in multiple processes' RSS; do not sum RSS and treat it as unique physical RAM |
| **PSS (proportional set size)** | Divides shared pages proportionally when accounting | More useful for viewing total footprint with multiple JVMs on supported platforms |
| **Heap committed/used** | Heap memory managed by GC | Not a measure of everything CDS saves |

If an OS tool reports that each JVM's RSS did not drop as expected, **do not rush to conclude CDS is useless**: memory-mapped shared pages, page cache, and memory accounting conventions can make numbers hard to interpret.

To evaluate multiple JVMs running in parallel, observe proper **private/shared memory** metrics and the system's total memory footprint.

## 7. Standalone Java 17+ Program to Demonstrate CDS/AppCDS

We will create a small program containing a nested class and a **static initializer with a side effect**. This shows that using an archive can help load class metadata, **but must not skip required class initialization behavior of the application**.

Create the file **CdsStartupDemo.java**:

~~~java
public class CdsStartupDemo {

    static final class PriceCalculator {
        static {
            System.out.println("PriceCalculator initialized");
        }

        static int total(int unitPrice, int quantity) {
            return Math.multiplyExact(unitPrice, quantity);
        }
    }

    public static void main(String[] args) {
        System.out.println("Application ready");
        int total = PriceCalculator.total(7, 3);
        System.out.println("total = " + total);
    }
}
~~~

This sample runs on **JDK 17+** and needs no external libraries.

### 7.1. Compile and package into a JAR

In a directory containing only the example's source file, run:

~~~bash
mkdir build
javac --release 17 -d build CdsStartupDemo.java
jar --create --file=demo.jar --main-class=CdsStartupDemo -C build .
~~~

Using `-d build` places class files in a temporary directory; the `jar` command packages them into **`demo.jar`** and declares `Main-Class` in the manifest.

**Why package a JAR?** With traditional CDS/AppCDS workflows, application classes selected for archiving generally require an appropriate JAR source, and **a classpath with a non-empty directory containing class files** can prevent those classes from using the archive. Prefer a JAR instead of running `-cp build` directly when doing this AppCDS lab.

The `mkdir build` command is used in a fresh directory to avoid colliding with an existing `build` directory of another project. In real projects, use your build tool's output path.

### 7.2. Normal run

~~~bash
java -jar demo.jar
~~~

**Exact program output:**

~~~text
Application ready
PriceCalculator initialized
total = 21
~~~

Explanation:
1. `main` prints `Application ready`.
2. The first call to `PriceCalculator.total` is an operation requiring initialization of class `PriceCalculator`.
3. `static { ... }` runs and prints `PriceCalculator initialized`.
4. `Math.multiplyExact(7,3)` returns `21`.

**Key point:** the line `PriceCalculator initialized` must appear **in every separate process run**. Having an archive contain `PriceCalculator` metadata does not turn `static` initialization into a result shared across processes.

## 8. Creating a Dynamic CDS Archive With `ArchiveClassesAtExit` (JDK 17+)

A simple workflow still available in modern JDKs:

~~~text
Step 1: Run a trial of the application using the JAR
        │
        ▼
JVM observes classes loaded during the run
        │
        ▼
On normal exit, write an eligible dynamic archive
        │
        ▼
Step 2: Re-run the same application with the archive
        │
        ▼
JVM can use class metadata from the archive
~~~

In the directory of `demo.jar`, create an archive named `demo.jsa`:

~~~bash
java -XX:ArchiveClassesAtExit=demo.jsa -jar demo.jar
~~~

This command **actually runs** the program and then instructs the JVM to write the dynamic archive at exit. Beyond the three application lines, the JVM may emit warnings/logs depending on version, environment, runtime flags, and archive status.

**Requirements:**
- Run on a HotSpot JVM supporting this flag (for example JDK 17, 21, or an appropriate modern JDK).
- Application class sources placed in an appropriate JAR.
- Do not pass `-Xshare:off` to the dynamic archive creation command — that option disables CDS.
- Execute with the same JAR set and launch configuration you intend to use on subsequent runs.
- The directory is writable for `demo.jsa`, and **do not reuse an incompatible old archive name** from a different build/JDK.

If the archive creation command fails, **do not assume the next step has a valid archive**. Inspect stderr/logs and environment conditions; do not silently ignore serious warnings.

### 8.1. Re-running with the archive

~~~bash
java -XX:SharedArchiveFile=demo.jsa -jar demo.jar
~~~

With a compatible archive and classpath, HotSpot can reuse the classes stored in the dynamic archive.

**Output from application code remains:**

~~~text
Application ready
PriceCalculator initialized
total = 21
~~~

There may be additional **JVM diagnostic messages** if logging flags are enabled or the runtime configuration produces warnings. Business output does not change; using CDS is not a mechanism that alters `main`'s results.

### 8.2. How to ensure the JAR has not changed

With this program, replacing `demo.jar` **after creating the archive** can render classes in the archive unusable. If recompiling or updating dependencies:
- Treat the old archive as an **artifact bound to the old application build**.
- Recreate the archive when changing the JAR or JDK as needed.
- Use a build/deploy pipeline that builds the JAR first, creates the archive second, and deploys the **compatible pair of artifacts**.
- Do not rely on identical filenames to assert that JAR contents have not changed.

In large applications, it may be necessary to train with representative code paths so that many important classes are loaded and get a chance to be archived.

## 9. Verifying Whether the Shared Archive Is Used

**A program running successfully does not mean AppCDS is definitely being used.** HotSpot may skip an incompatible archive or one that does not cover the classes you expect.

### 9.1. Unified Logging for CDS

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=demo.jsa -jar demo.jar
~~~

Used to observe archive validation, mapping, or CDS-related events. **Exact log lines depend on the JDK/VM**, so no fabricated stdout table is provided for this flag.

### 9.2. Tracking class loading sources

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=demo.jsa -jar demo.jar
~~~

In the class loading log, for classes actually loaded from the shared archive, you can see a source section formatted like:

~~~text
source: shared objects file
~~~

Some JDKs may append annotations such as **base/top** region or other details. Look for specific classes like `CdsStartupDemo` and `CdsStartupDemo$PriceCalculator`, rather than only seeing `java.lang.Object` and concluding **all application classes** were archived.

**Note:** JVM log lines **are not fixed stdout of the sample program**. The `-Xlog:class+load=info` flag can print a large number of lines, affecting measured startup time. Use logging for **diagnostics**, then turn off logging during performance benchmarks.

### 9.3. Distinguishing three states

| State | Meaning |
| --- | --- |
| Not using CDS | For example, running with `-Xshare:off` |
| Using default JDK CDS | Can use base classes, **not necessarily using application classes** |
| Using custom AppCDS archive | Has the opportunity to additionally use eligible archived application classes |

**Verify via class loading source logs**, not just by the statement "the JVM has CDS enabled".

## 10. Experimental Comparison of `-Xshare:off`, Default CDS, and AppCDS

To understand the difference, use **three configurations**:

~~~bash
# A. Disable CDS completely (technical control)
java -Xshare:off -jar demo.jar

# B. Use the JDK's default CDS mechanism
java -jar demo.jar

# C. Use the application's dynamic archive
java -XX:SharedArchiveFile=demo.jsa -jar demo.jar
~~~

**All three should produce the same business output:**

~~~text
Application ready
PriceCalculator initialized
total = 21
~~~

However, class loading costs **may differ**. The difference cannot be determined from stdout; independent measurement is needed.

### Why are three configurations needed?

If you only compare **all CDS off** against **AppCDS**, the observed improvement may come from:
- CDS for JDK base classes;
- AppCDS for application classes;
- The combination of both.

To evaluate the **specific benefit of AppCDS**, comparing **B (base CDS enabled)** against **C (base CDS + application archive)** is usually more valuable. A is useful as a system-wide control but **does not isolate the AppCDS contribution**.

### Do not use `-Xshare:on` as a production default

Important modes:

| Option | Meaning |
| --- | --- |
| `-Xshare:off` | Disables CDS, for comparison/diagnostics |
| `-Xshare:auto` | Uses CDS when possible; is the common default behavior of modern JDKs |
| `-Xshare:on` | Requires using the archive; **can cause the JVM to exit if the archive cannot be used** |

**Oracle recommends `-Xshare:on` for testing purposes**, not as a production default flag, because when an archive is invalid or incompatible, the VM may exit at startup. For production, use the default or `-Xshare:auto` per the specific JDK's guidance, monitor warnings, and maintain an archive regeneration process.

## 11. Measuring Startup Properly Instead of Guessing Benefits

### 11.1. Choosing meaningful time milestones

For **short CLIs**, you can measure total time from launcher invocation to process exit. For **web services**, you typically care about:
- Time from process creation until the application reports **ready**;
- Time to the **first successful request**;
- Readiness milestone in an orchestrator/container;
- Memory when multiple instances run concurrently.

CDS can help **startup-to-ready**, but does not automatically reduce network/database-dependent latency in every scenario.

### 11.2. Recommended benchmark procedure

1. Use the **same JDK build, same JAR, same classpath/module path** across comparison runs.
2. Create the archive **before** measuring; do not include training/dump time in every runtime startup (unless the deployment problem actually requires it).
3. Test **A/B/C** with identical environment variables, JVM options, GC, heap, and workload.
4. Run multiple iterations; record **median, percentiles, and variance** instead of picking a single best run.
5. Isolate the effects of **OS page cache**, CPU frequency scaling, background load, and container resource limits.
6. Do not enable verbose class logging in primary benchmark runs, as logging itself can slow down startup.
7. Measure **from outside the process** if you care about end-to-end startup; a clock started at the beginning of `main` misses substantial prior work.
8. For framework applications, training must traverse startup paths and representative features; classes only lazy-loaded on later requests may not enter the archive.
9. Verify from logs that the archive is used, but perform verification **separately from timing runs**.
10. When comparing multi-JVM memory footprint, measure **PSS/private pages or equivalent metrics**, not just summing RSS.

### Example timing using OS tools

With a shell that has `/usr/bin/time`:

~~~bash
/usr/bin/time -p java -jar demo.jar
/usr/bin/time -p java -XX:SharedArchiveFile=demo.jsa -jar demo.jar
~~~

The `real`, `user`, `sys` numbers are **measurements on the running machine**; there is no canonical performance stdout. On other operating systems, use an equivalent measurement tool (such as PowerShell `Measure-Command`) with the same procedure.

**Important:** the example program is so small that measurement noise can overwhelm the benefit. Do not extrapolate from 1–2 runs of the `PriceCalculator` class that every Spring Boot app, server, or CLI will achieve the same improvement ratio.

## 12. Class Loading, Linking, and Initialization: CDS Does Not Erase All Three Phases

Java defines the core concepts:
- **Loading:** finding and creating a representation of a class or interface from a data source.
- **Linking:** comprises verification, preparation, and resolution, with parts of processing able to occur on demand.
- **Initialization:** executing class initialization steps when conditions specified by Java occur; can include `static { ... }` and initializing non-compile-time-constant static fields.

Traditional CDS **can shorten** some loading/metadata operations, but **must not be used as a reason to bypass initialization semantics**.

Consider in the exercise:

~~~java
static final class PriceCalculator {
    static {
        System.out.println("PriceCalculator initialized");
    }

    static int total(int unitPrice, int quantity) {
        return unitPrice * quantity;
    }
}
~~~

This is an illustrative snippet, not a standalone file.

Even though `PriceCalculator` may be fetched from the archive at runtime, the first call to `PriceCalculator.total(...)` must still obey **class initialization semantics**. An archive is not a single `static initializer` execution on behalf of all subsequent runs.

### Distinguishing from AOT class loading/linking

Starting in **JDK 24 (JEP 483)**, the AOT cache allows storing **loaded and linked class states** at a deeper level than traditional CDS. This is a newer evolution, and Java 10 CDS should not be described as if it already possessed all later AOT optimizations.

Even modern AOT caches have **compatibility/training rules** and do not automatically permit skipping required business side effects of the program. When studying JDK 24/25/26+, consult version-specific AOT documentation rather than extrapolating from Java 10 flags.

## 13. Things AppCDS Does Not Solve Automatically

### 13.1. Does not skip dependency injection/framework initialization

Spring, Jakarta EE, logging, serialization, ORM, and other frameworks may still have to:
- Read configuration;
- Scan annotations and perform reflection;
- Build the bean/object graph;
- Open connection pools;
- Read database metadata;
- Initialize business caches.

AppCDS can reduce part of class loading overhead, but **does not automatically turn all framework initialization into pre-baked results from the archive**. A newer JDK with AOT cache or framework AOT may add other optimizations; distinguish them from basic AppCDS.

### 13.2. Does not automatically make JIT warmup disappear

The HotSpot JVM may still need to collect profiling data and compile hot code as the application runs. Traditional CDS is not a general cache for **all JIT-compiled machine code**.

Newer JDK enhancements may store additional AOT artifacts; evaluate **startup and warmup separately**.

### 13.3. Does not automatically share business objects in the heap

A Java object like `new Customer(...)` created in process A does not become the same usable object in process B because both share an archive. Primary sharing concerns eligible class/VM data, not sharing a mutable application heap.

### 13.4. Does not necessarily bring large gains to every application

A CLI using few classes may improve the JDK startup portion; a large service with many classes can leverage AppCDS better; however, actual gains **must be measured** against the workload.

### 13.5. Does not replace version-correct configuration or security

A CDS archive is built for a specific combination of JDK, JAR/classpath, and runtime conditions. Do not use an old archive as a way to "run new code with old class metadata." Compatibility checks must be enforced by the JVM, and the application needs a consistent build/deploy process.

## 14. Compatibility Conditions and Deployment Limits

A CDS/AppCDS archive **is not a universal Java artifact that runs on every JDK version**.

### 14.1. Tied to JDK build and environment

When changing:
- JDK distribution/build/patch;
- Architecture or VM conditions;
- VM flags affecting data structures;
- JAR artifacts, classpath, or module path;

the archive may become **unusable, partially invalidated, or require regeneration**. Do not design pipelines relying solely on "same feature number 17" to decide an archive is guaranteed compatible.

**Practice:** always create the archive in a **deployment-matching environment**, and have a mechanism to regenerate it when changing the application or JDK.

### 14.2. Consistent JARs and classpath

In traditional CDS/AppCDS workflows with classpath:
- The source of application classes to archive should be **JARs**, not unpacked class directories.
- Classpath used during archive creation must match runtime classpath per HotSpot's contract.
- Modifying a JAR after creating the archive can make classes in the archive **no longer usable**.
- Module path, VM options, and custom class loader models may impose additional conditions.

**This does not mean no custom class loader ever supports CDS**; support has expanded across JDK versions, but each class loader/class-loading path requires checking the exact runtime documentation.

### 14.3. Archives must be protected

A CDS archive contains internal data consumed by the JVM and is tightly coupled to the VM version. Only create, distribute, and load archives from **trusted sources**:
- Restrict write permissions on the archive in production;
- Do not let untrusted input arbitrarily choose a `.jsa` file for the JVM to load;
- Separate build artifacts from user-editable directories;
- Do not treat a checksum without strong authentication mechanisms as proof of secure provenance.

The `-XX:+VerifySharedSpaces` flag can be used to check a form of archive data integrity per JVM documentation, but **does not replace provenance verification or access-control policies**.

### 14.4. Training workload determines the stored class set

If you create an archive while the application only runs a "hello" branch, classes only loaded on rare requests may not be written to the archive. Therefore:
1. Choose a training workload representative of **startup paths and early tasks**.
2. Exercise all legitimate components needing optimization.
3. Do not run production operations with dangerous side effects in a real training environment.
4. Verify the archive contains important classes via logs or diagnostic tools.
5. Regenerate after changing code/dependencies.

The archive contains **archivable classes within VM limits**, not every class ever present across all execution paths.

## 15. Traditional AppCDS and AOT Cache on Modern JDKs

CDS and AppCDS remain **essential foundational knowledge**, but if a project's goal is **optimizing startup on JDK 24+**, you should know a newer mechanism: **Ahead-of-Time (AOT) cache**.

| Platform | Key Concept | Notes |
| --- | --- | --- |
| Java 10 | AppCDS (JEP 310) extends archive to application classes | Historical milestone to understand the fundamentals |
| Java 17/21 | Base CDS + dynamic AppCDS archives, options `ArchiveClassesAtExit`, `SharedArchiveFile` | Workflow in Section 8 applies |
| Java 24 | AOT class loading/linking (JEP 483) | Cache can store deeper loaded/linked states |
| Java 25+ | More convenient AOT cache creation workflow (JEP 514) and subsequent optimizations | Must consult version-specific documentation |

On **JDK 25+**, a documented AOT workflow is:

~~~bash
java -XX:AOTCacheOutput=demo.aot -jar demo.jar
java -XX:AOTCache=demo.aot -jar demo.jar
~~~

**This is an example for JDK 25+**, not syntax for JDK 17. Depending on newer JDKs, specific parameters and cache creation conditions may vary; consult the **`java` launcher manual** for the deployed version.

**Do not equate the two files:**
- `demo.jsa`: traditional CDS/AppCDS archive;
- `demo.aot`: **AOT cache** artifact under the newer JDK mechanism.

For projects running JDK 17 or 21, traditional dynamic AppCDS remains a practical and valid topic. For JDK 25+ projects, AOT cache may offer broader benefits, though it **still requires benchmarking** and compatibility verification.

## 16. Common Mistakes and Misconceptions

### Mistake 1 — "CDS stores all objects and application state too"

False. CDS primarily shares **eligible VM class data/metadata**. Business objects, sockets, threads, and mutable process state do not automatically become shared resources.

### Mistake 2 — "With CDS, Java no longer needs class loading"

False. The JVM must still uphold **loading/linking/initialization semantics** per Java. CDS reduces part of the **cost** for classes retrievable from the archive, without eliminating all operations entirely.

### Mistake 3 — "`static {}` already ran at archive creation time, so it is not needed on rerun"

False for traditional CDS. Class initialization still follows Java rules; the sample program shows `PriceCalculator initialized` must appear in every process.

### Mistake 4 — "Default CDS enabled means all application classes are in the archive"

False. Base JDK CDS and AppCDS for application classes have two different scopes. You need to create an appropriate archive and verify via class loading source logs.

### Mistake 5 — "`-Xshare:on` is always the best flag for production"

No. According to Oracle documentation, `-Xshare:on` can cause the JVM to **abort startup** if the archive is invalid; it is primarily for testing. Use a mode allowing appropriate fallback in production environments.

### Mistake 6 — "An archive created from any JDK and any JAR version can be reused"

False. An archive depends on the JVM environment and class set. When JDK/JAR/classpath changes, compatibility must be checked and regeneration is usually required.

### Mistake 7 — "Just running from a `build/classes` directory gives the same AppCDS as a JAR"

Cannot be assumed with traditional archive workflows. JDK AppCDS guides note restrictions on **non-empty directories** in the classpath/module path. The lab uses a **JAR** to avoid this pitfall.

### Mistake 8 — "Having a `.jsa` file means the JVM is using it"

False. An archive may be rejected or ignored. Inspect `-Xlog:cds`, `-Xlog:class+load`, and check specific classes.

### Mistake 9 — "A single measurement 10% faster proves AppCDS is always 10% faster"

False. You must measure multiple runs, control noise, and compare base CDS against AppCDS. The improvement ratio depends on the application, JDK, OS, and workload.

### Mistake 10 — "High RSS means CDS is not saving RAM"

Not necessarily. Shared memory-mapped pages can be counted in multiple processes' RSS. When running multiple JVMs, examine PSS/private/shared pages.

### Mistake 11 — "AppCDS increases throughput and eliminates JIT warmup like a native image"

No guarantee. Traditional CDS targets startup and metadata; AOT cache on newer JDKs has an expanded optimization scope. Neither is synonymous with full-application native compilation.

### Mistake 12 — "Timing inside `main` is enough for end-to-end startup"

No. By the time `main` starts, the JVM has already gone through substantial startup and class loading work. To measure process startup-to-ready, measure externally or via appropriate runtime instrumentation.

### Mistake 13 — "Longer training guarantees a better archive"

Not necessarily. The archive should only cover useful classes; an overly large irrelevant set can increase storage/deployment overhead. Measure and identify classes that actually impact startup.

### Mistake 14 — "CDS should be ignored because the JDK already has AOT cache"

No. CDS is the foundation of many improvements and remains present in the JDK ecosystem. On JDK 25+, AOT cache may be a better choice for some goals, but existing code/configs still require understanding CDS mechanisms.

### Mistake 15 — "CDS is a standard guaranteeing every JVM vendor supports every `-XX` flag"

No. Options like `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, and `-Xlog:cds` belong to the HotSpot ecosystem and must be checked against the specific JDK/runtime. Do not claim all Java SE implementations share identical flags.

## 17. Checklist for Applying AppCDS Properly

1. **Use an appropriate JDK:** check `java --version`, distribution, and supported flags.
2. **Have the application JAR:** package the classes/dependencies used for training.
3. **Define controls:** measure CDS off, base CDS, and AppCDS separately.
4. **Choose a representative training workload:** ensure important classes are actually loaded.
5. **Create the archive in a valid environment:** sufficient write permissions and no critical errors.
6. **Do not arbitrarily replace JAR/JDK after dumping:** the archive is a version-dependent artifact.
7. **Verify archive usage:** `class+load` and `cds` logs in a separate diagnostic run.
8. **Verify correctness:** stdout/business behavior must stay identical, including static initialization.
9. **Measure startup across multiple runs:** median/percentiles, readiness, and first request when relevant.
10. **Measure memory with the right metrics:** private/shared pages, PSS if multiple JVMs are present.
11. **Do not use `-Xshare:on` casually in production:** prepare a fallback/archive regeneration plan.
12. **Keep the archive secure:** only load from trusted sources, restrict file modification permissions.
13. **Regenerate when builds change:** integrate the archive into a properly versioned CI/CD pipeline.
14. **Consider AOT cache when using JDK 25+:** do not limit optimization thinking to Java 10-era flags.
15. **Do not report speedup numbers without measuring:** CDS is only one factor in total startup cost.

## 18. Self-Check Questions

**Question 1. What is CDS?**

**Answer:** *Class Data Sharing* is a HotSpot mechanism using a shared archive to store prepared class data, helping reduce part of class loading overhead and share read-only metadata across compatible JVMs.

**Question 2. How does AppCDS differ from base CDS?**

**Answer:** AppCDS extends the sharing scope to eligible application/dependency classes, not just core JDK classes.

**Question 3. Which JDK introduced AppCDS?**

**Answer:** **JDK 10**, via **JEP 310**. Archive creation methods and AOT have been expanded in subsequent JDKs.

**Question 4. Why can CDS improve startup?**

**Answer:** Because the JVM can use pre-prepared class data in the archive, avoiding repeating part of class file reading/parsing and metadata creation.

**Question 5. If a class is in the archive, does `static {}` run only once for all JVMs?**

**Answer:** No. Each process must still execute class initialization according to Java semantics.

**Question 6. Does AppCDS automatically share the entire heap between two JVMs?**

**Answer:** No. It primarily shares eligible metadata/read-only regions via OS memory mapping.

**Question 7. On JDK 17+, which flag can be used to create a dynamic CDS archive after a trial run?**

**Answer:** `-XX:ArchiveClassesAtExit=demo.jsa` when running an eligible JAR.

**Question 8. Which flag tells the JVM to use a previously created archive?**

**Answer:** `-XX:SharedArchiveFile=demo.jsa`, subject to HotSpot compatibility conditions.

**Question 9. How can you verify a class is loaded from the archive instead of read from a JAR?**

**Answer:** Inspect `-Xlog:class+load=info` logs, look for that class with a source containing `shared objects file`; you can also inspect `-Xlog:cds=info`.

**Question 10. Why should `-Xshare:on` not be used by default in production?**

**Answer:** When an archive cannot be used, this flag can cause the JVM to exit at startup; Oracle recommends it primarily for testing.

**Question 11. If you compare AppCDS against `-Xshare:off`, are you accurately evaluating AppCDS's specific benefit?**

**Answer:** Not necessarily. Because you simultaneously remove base CDS benefits. To isolate AppCDS's contribution, compare default CDS against CDS with the application archive.

**Question 12. Why should startup not be measured only from the beginning of `main`?**

**Answer:** Much JVM startup and class loading work happens **before** `main` runs. Measure from outside the process or from a true readiness milestone.

**Question 13. Why might an archive become unusable after updating the JDK or JAR?**

**Answer:** Archive data is generated for a specific combination of JDK, VM options, and class artifacts. Changes can break compatibility.

**Question 14. Does CDS guarantee a 20% startup reduction for every application?**

**Answer:** No. Benefit size depends on the proportion of class loading cost and actual conditions. Benchmark multiple runs; do not treat hypothetical percentages as measured conclusions.

**Question 15. What did JDK 24/25 add beyond traditional CDS?**

**Answer:** AOT cache, starting with **JEP 483** to store loaded and linked class state more deeply; JDK 25 improves the creation workflow and related optimizations. Options/limits must be checked against the exact version.

## 19. Key Takeaways

1. **CDS shares pre-prepared class data**, reducing part of startup and metadata overhead across compatible JVMs.
2. **AppCDS (Java 10, JEP 310)** extends the benefit to application/dependency classes, not just JDK core classes.
3. **Class data is not program state**: class initialization, object creation, framework startup, I/O, and JIT retain their own costs and semantics.
4. Starting in **JDK 12**, base CDS is commonly available; **JDK 13+** adds dynamic archives via `ArchiveClassesAtExit`, usable for **JDK 17+** exercises.
5. **Verify via logs**, do not guess simply because a `.jsa` exists or the program runs normally.
6. **Measure what you actually want to improve**: compare default CDS against AppCDS, control JAR/JDK, and benchmark multiple times.
7. **Do not treat individual RSS as duplicated RAM**, because of read-only shared pages; use appropriate shared/private/PSS metrics.
8. **Archives are tied to the JDK and artifacts**, so protect access permissions and regenerate when the environment changes.
9. **JDK 24/25+ expand optimization with AOT cache**; understand CDS as the foundation, and use the optimization workflow appropriate to the deployed JDK.

**Official references, still applicable:**
- [Oracle Java SE 17 — `java` command, Application Class Data Sharing, dynamic archive](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#application-class-data-sharing).
- [Oracle Java SE 25 — `java` command, AppCDS and AOT cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing).
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html).
- [OpenJDK — JEP 310: Application Class-Data Sharing](https://openjdk.org/jeps/310).
- [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483).
- [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514).
- [dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/cps-appcds/).
