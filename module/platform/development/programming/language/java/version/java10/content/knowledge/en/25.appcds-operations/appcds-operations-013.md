# Distinguishing Java 10 AppCDS Foundations from Later Archiving Mechanisms

## 1. Lesson Objectives

**AppCDS (Application Class Data Sharing)** arrived in **JDK 10** via **JEP 310**: expanding **CDS (Class Data Sharing)** to allow sharing application and library class data, not just core JDK classes.

From that milestone, HotSpot continued evolving how **pre-prepared data is created, organized, and reused** to improve startup, shared memory, and warm-up. However, similar terminology easily causes confusion:

- **AppCDS in Java 10**: expanded *which classes can reside in a shared archive*.
- **Default CDS archive from JDK 12**: standard JDK distributions ship with a pre-built archive of platform classes.
- **Dynamic CDS archive from JDK 13**: collects loaded classes and writes a *top-layer archive* on application exit.
- **AOT cache from JDK 24**: expands pre-preparation to include **class loading/linking** and other optimization artifacts beyond class metadata.
- **JDK 25–26**: streamlines AOT cache creation steps, adds **method profiling**, and expands object caching across additional garbage collectors.

**Most importantly:** these are **related evolutionary stages**, not six interchangeable file formats or a single command that works across all JDK versions. AppCDS/CDS **remains supported** in modern JDKs; AOT cache offers a broader option on newer JDKs without turning every `.jsa` into a `.aot`.

This lesson uses only concepts and JVM APIs/flags **still valid today**. Historical commands applicable only to very old JDK releases are not recommended for modern production setups.

After studying this lesson, you can:

1. Distinguish **JDK 10/12/13/24/25/26** milestones accurately.
2. Identify what **static CDS archive**, **default archive**, **dynamic archive**, and **AOT cache** each store.
3. Choose **`-XX:SharedArchiveFile`**, **`-XX:ArchiveClassesAtExit`**, **`-XX:AOTCacheOutput`**, and **`-XX:AOTCache`** according to JDK version.
4. Run a Java 17+ application with identical functional output across multiple startup optimization modes.
5. Verify effectiveness via JVM logs and benchmarks without mistaking "file exists" for "cache used."
6. Manage compatibility across JDKs, JARs, classpaths, OS/CPU, containers, and release lifecycles.

## 2. First: How Does CDS Differ from AppCDS?

### 2.1. CDS — The Foundation

When the JVM normally loads a class, it reads the class file format and prepares runtime structures. **CDS** moves part of this work into an ahead-of-time step, saving processed class data in an **archive** so compatible startups can reuse it.

Potential benefits include:

- Lower startup time by avoiding redundant class processing.
- Sharing read-only/low-mutation memory pages across compatible JVM processes.
- Lower **actual** footprint in some multi-JVM deployments.

This does **not** mean every app class, the entire Java heap, or JIT-compiled native machine code is pre-saved inside a traditional CDS archive.

### 2.2. AppCDS — Extension from Java 10

**JEP 310** brought **application class-data sharing** into OpenJDK/HotSpot in JDK 10. The core addition was not a Java language change, but expanding **classes eligible for shared storage**, notably classes from application and library JARs.

Before later conveniences existed, the foundational AppCDS workflow was:

~~~text
Run application to collect class list
        |
        v
Build static shared archive (static dump)
        |
        v
Run compatible application and load archive
~~~

This **static archive** workflow still works on current JDKs. However, portraying Java 10 as already having **dynamic archives**, **`AOTCacheOutput`**, or **saved training method profiles** confuses version milestones.

### 2.3. `.jsa` Is Not `.jar`

- **JAR** contains bytecode and resources the application needs to execute.
- **CDS/AppCDS archive** commonly uses `.jsa`; it is shared data prepared by HotSpot in an internal format.
- `java -jar app.jar` runs the application; `java -jar app.jsa` is **not** how archives are used.
- The archive is an **optimization artifact**. It never replaces source JARs, is not a backup, and does not keep the application runnable if source code/JARs are deleted.

## 3. Timeline Table: Which Feature Appeared When?

| Milestone | Mechanism / JEP | What Was Added | Current Note |
| --- | --- | --- | --- |
| **JDK 10** | **JEP 310 — Application Class-Data Sharing** | Allows application/library classes in CDS archives | AppCDS foundation **remains valid** |
| **JDK 12** | **JEP 341 — Default CDS Archives** | Bundles default CDS archive for core classes on supported platforms | Modern JDKs use default archive automatically when allowed |
| **JDK 13** | **JEP 350 — Dynamic CDS Archives** | Creates top-layer archive from loaded classes on app exit | Eliminates manual class-list step |
| **Newer JDKs** | **Auto-create CDS, runtime dump via `jcmd VM.cds`** | Improves creating/maintaining traditional archives | Follow docs for the deployed JDK |
| **JDK 24** | **JEP 483 — Ahead-of-Time Class Loading & Linking** | Introduces **AOT cache** in HotSpot for pre-prepared artifacts (including class loading/linking and eligible objects) | Usually follows training → assembly → production |
| **JDK 25** | **JEP 514 — AOT Command-Line Ergonomics** | Enables cache creation via a single `-XX:AOTCacheOutput` command | Single user command, still performs JVM assembly step |
| **JDK 25** | **JEP 515 — AOT Method Profiling** | Saves method profile data from training to aid JIT warm-up | **Profiles**, not full AOT native machine compilation |
| **JDK 26** | **JEP 516 — AOT Object Caching with Any GC** | Extends object caching to work with any supported GC, including ZGC | Do not project pre-JDK 26 GC limits onto newer releases |

**JDK 27** continues documenting both **CDS/AppCDS and AOT cache**. Use only capabilities/flags supported by your **specific JDK**; never paste a JDK 25 AOT flag into JDK 17 expecting the JVM to recognize it.

## 4. Comparison by Nature of Stored Data

| Mechanism | Typical Artifact | Contents / Optimization Unit | Primary Goal |
| --- | --- | --- | --- |
| Traditional CDS | Static `.jsa` | Pre-processed, shareable class data | Startup and memory sharing |
| AppCDS since Java 10 | Static `.jsa` including app classes | Expanded set of archivable classes | Startup for apps with many classes/JARs |
| Default CDS JDK 12+ | Default `.jsa` inside JDK | Core classes pre-packaged by JDK | CDS benefits without custom app archiving |
| Dynamic CDS JDK 13+ | Dynamic top `.jsa` + base | Eligible classes loaded in prep run missing from base | Avoid manual class-list collection |
| AOT cache since JDK 24 | `.aot` | Class data plus **load/link** work and other AOT artifacts per JDK | Better startup **and** warm-up |
| AOT cache JDK 25+ | `.aot` | Adds training-recorded **method profiling** on top of AOT cache | Helps JIT optimize earlier |
| AOT cache JDK 26+ | `.aot` | Object caching usable with any supported GC | Broadens runtime compatibility for AOT optimizations |

This table is a **comparison framework**, not a claim every class or object is saved. Unloaded classes, ineligible classes, untriggered feature branches during training, or incompatible JVM options may not leverage the cache.

### Things That Are FALSE

1. "Java 10 AppCDS saved method-execution profiles for instant JVM warm-up" — **false**; that milestone belongs to newer AOT extensions.
2. "Dynamic CDS archives existed in JDK 10" — **false**; JEP 350 arrived in JDK 13.
3. "Default CDS archive means all application classes are pre-packaged" — **false**; default archives cover mainly JDK classes.
4. "AOT cache is just renaming `.jsa` to `.aot`" — **false**; optimization scope and workflows differ.
5. "JDK 25 AOT method profiling compiles the entire app into a native executable" — **false**; HotSpot still runs the JVM and performs runtime JIT compilation.
6. "Every JDK from 10 onward understands `-XX:AOTCacheOutput`" — **false**; use features only on supporting versions.

## 5. Java 17+ Example Illustrating All Modes

Save as **ArchiveLayersDemo.java**:

~~~java
import java.util.stream.IntStream;

public class ArchiveLayersDemo {
    static final class Stats {
        int sum() {
            return IntStream.rangeClosed(1, 5).sum();
        }
    }

    public static void main(String[] args) {
        int result = new Stats().sum();
        System.out.println("sum: " + result);
        System.out.println("valid: " + (result == 15));
    }
}
~~~

Compile and package into **app.jar**:

~~~bash
mkdir classes
javac -d classes ArchiveLayersDemo.java
jar --create --file app.jar -C classes .
java -cp app.jar ArchiveLayersDemo
~~~

Application output:

~~~text
sum: 15
valid: true
~~~

This output is **independent of CDS/AOT mode**, as long as the application runs successfully. It verifies program logic, **not** that an archive was loaded. JVM logging options may write additional lines to stderr/stdout depending on configuration, so separate the **two business output lines** from **JVM messages**.

Packaging produces a JAR containing `ArchiveLayersDemo.class` and `ArchiveLayersDemo$Stats.class`. Using consistent JARs keeps CDS classpath management straightforward.

**Scope note:** the Java code and packaging commands run on JDK 17+. `AOTMode`/AOT cache commands in later sections are **not for JDK 17**, even though the Java app itself can be reused.

## 6. Operating Static-Archive AppCDS on Modern JDKs

Java 10's AppCDS foundation uses static class list → static dump → archive load. On any **JDK 17+** supporting these options, run:

### 6.1. Collect Loaded Class List

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar ArchiveLayersDemo
~~~

Here the program executes so the JVM writes **app.classlist**. That file is a **class list**, not an optimized archive.

### 6.2. Dump Static CDS Archive

~~~bash
java -Xshare:dump -XX:SharedClassListFile=app.classlist -XX:SharedArchiveFile=app-static.jsa -cp app.jar
~~~

This is **dump mode**: the JVM creates `app-static.jsa` from eligible entries **without running the application's `main`**. Some listed classes may be ineligible; inspect logs for actual coverage.

### 6.3. Load Static Archive

~~~bash
java -XX:SharedArchiveFile=app-static.jsa -cp app.jar ArchiveLayersDemo
~~~

`-XX:SharedArchiveFile` here is the **runtime archive path**. It also serves as the **output path** during `-Xshare:dump` — same flag, different mode.

Verify via:

~~~bash
java -Xlog:cds=info -Xlog:class+load=info -XX:SharedArchiveFile=app-static.jsa -cp app.jar ArchiveLayersDemo
~~~

**You cannot infer class sharing merely because the command printed `sum: 15`.** Look for log lines confirming the archive opened/mapped and classes loaded from shared regions.

### When Is Static AppCDS Still Useful?

- Build pipelines want explicit control over class-list and archive generation.
- Artifacts need deterministic creation tied cleanly to a JDK/app release.
- Systems already have a proven AppCDS pipeline delivering measured gains.
- Comparing static archives against dynamic archives or AOT caches in controlled tests.

Do not assume static archives **automatically outperform newer solutions**, since gains depend on classpath, workload, JDK, and archive structure.

## 7. JDK 12 — Default CDS Archive Is Not Full Application AppCDS

**JEP 341** had JDKs bundle a **default CDS archive** at build time, letting compatible Java processes reuse JDK classes without running a manual dump first.

For instance, simply running:

~~~bash
java -cp app.jar ArchiveLayersDemo
~~~

allows the JVM to use the default CDS archive when JDK and runtime conditions permit. Explicitly disable to compare:

~~~bash
java -Xshare:off -cp app.jar ArchiveLayersDemo
~~~

Understand that:

- The default archive **does not pre-contain classes** from arbitrary applications.
- It serves as the **common base** for dynamic archive workflows.
- Presence of a default CDS archive depends on the JDK distribution and environment; avoid absolute claims that "every JVM always enables it."
- If the JVM skips CDS due to incompatible configuration, Java functional execution still succeeds.

This was an **archive distribution/startup improvement**, distinct from **expanding scope to application classes** in JDK 10.

## 8. JDK 13 — Dynamic CDS Archive: Creating an Archive from One Run

**JEP 350** added **dynamic archiving**: capturing classes loaded during a run and writing eligible ones into a **dynamic top archive** on process exit, removing manual class-list collection.

### 8.1. Create Dynamic Archive

~~~bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -cp app.jar ArchiveLayersDemo
~~~

When the program exits and dump conditions are met, the JVM writes `app-dynamic.jsa`, typically layered on the JDK's **base CDS archive**.

### 8.2. Load Dynamic Archive on Subsequent Runs

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveLayersDemo
~~~

Comparing with static:

| Property | Static Archive | Dynamic Archive |
| --- | --- | --- |
| Class collection | Class list, explicit separate dump | Classes loaded during training/dump run |
| Key flags | `DumpLoadedClassList`, `-Xshare:dump`, `SharedClassListFile` | `ArchiveClassesAtExit` |
| Output file | Static `.jsa` | Dynamic `.jsa` |
| Base relationship | Can serve as static/base layer | Usually a top layer built over a base |
| Usage flag | `SharedArchiveFile=static.jsa` | `SharedArchiveFile=dynamic.jsa` |
| Optimization scope | Varies by JDK and features | Per newer JDK docs, dynamic archives support **fewer optimizations than static** in certain aspects |

**Do not claim** every loaded class automatically enters the archive: the JVM stores only share-eligible classes. If training skips a code branch, classes loaded only on that branch are not guaranteed to enter the dynamic archive.

### 8.3. Two Layers: Base and Top

When specifying a custom base and dynamic top on **Linux/macOS**:

~~~bash
java -XX:SharedArchiveFile=base.jsa:app-dynamic.jsa -cp app.jar ArchiveLayersDemo
~~~

On **Windows**, use `;` between the two archives:

~~~powershell
java "-XX:SharedArchiveFile=base.jsa;app-dynamic.jsa" -cp app.jar ArchiveLayersDemo
~~~

`base.jsa` must be a **valid pre-created base archive**. You cannot take a top archive dumped against base A and pair it with a different base B. Custom base paths, JDK, and classpath must match.

For dynamic archives built on the default archive, users usually only pass the dynamic top path as in 8.2; the JVM locates the default base via archive metadata.

## 9. Later CDS Management Conveniences — Still in the `.jsa` Family

Alongside manual static/dynamic workflows, newer JDKs add conveniences that avoid editing startup scripts across separate steps.

### 9.1. `-XX:+AutoCreateSharedArchive`

Per **JDK 25/27** documentation:

~~~bash
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=app-auto.jsa -cp app.jar ArchiveLayersDemo
~~~

Key behavior under that JDK contract:

- If a valid archive exists for the matching JDK, the JVM can **load it**.
- If no archive exists yet, the JVM can create a **dynamic CDS archive on exit**.
- If an archive came from another JDK build, replacement follows archive version rules. JDK 25 docs note a restriction on archives built with **pre-JDK 19**: they are not automatically replaced like newer archives.
- Does not mean the very first run already "enjoys full AppCDS"; the archive written on exit benefits subsequent matching runs.

This feature **still produces a CDS archive**, not a JEP 483 AOT cache. Thus `app-auto.jsa` does not become `app.aot`.

### 9.2. `jcmd VM.cds`

On supporting JDKs, a running JVM can be instructed to dump an archive:

~~~bash
jcmd <pid> VM.cds static_dump app-static.jsa
~~~

Or dynamic dump:

~~~bash
jcmd <pid> VM.cds dynamic_dump app-dynamic.jsa
~~~

Per JDK 25 docs, **`dynamic_dump`** requires the target JVM to have started with `-XX:+RecordDynamicDumpInfo`. Replace `<pid>` with an actual PID before running.

The benefit is dumping from a live process without always modifying launch commands directly. However, `jcmd` support, process attach permissions, and dump eligibility depend on JDK, platform, and security/container constraints. Follow docs for your **exact JDK**.

**Section takeaway:** auto-create and `jcmd` are **simpler ways to manage CDS/AppCDS**, not proof that their contents match AOT class linking/profiling artifacts.

## 10. JDK 24 — AOT Cache: Moving from Class Archives to Broader Artifacts

**JEP 483 — Ahead-of-Time Class Loading & Linking** brought the **AOT cache** into JDK 24. Traditional CDS reduced **class parsing/preparation** work, yet much **loading, linking, and runtime object preparation** still repeated on every startup.

The AOT cache broadens what can be prepared **during a training run** and reused in production. Depending on the JDK, artifacts can include:

- Pre-prepared/loaded and linked classes per supported mechanisms.
- Metadata and dependency graphs enabling faster runtime initialization.
- Eligible cached Java objects as supported by the JDK.
- Method profiling info in newer versions (JDK 25+).

**Fundamental difference:** `-XX:AOTCache=app.aot` is not merely new syntax for `-XX:SharedArchiveFile=app.jsa`. Both belong to distinct workflows and optimization sets. An AOT cache still runs on the **HotSpot JVM**, not as a standalone native-image executable.

### 10.1. Three-Phase Workflow in JDK 24

JDK 24 documentation presents:

~~~text
Training (record) → AOT configuration
             ↓
Assembly (create) → AOT cache
             ↓
Production (load) → Run application using cache
~~~

Commands for the same `app.jar` example (running on **JDK 24**):

~~~bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp app.jar ArchiveLayersDemo
~~~

During training, the app **runs normally** so the JVM observes classes and behaviors useful for the cache. Next, assemble the cache:

~~~bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo
~~~

In **create** mode, the JVM performs assembly to write `app.aot`, **without running `ArchiveLayersDemo.main` as production does**.

Once the cache is built:

~~~bash
java -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo
~~~

With a matching JDK and valid cache, the JVM uses `app.aot` to accelerate startup. Functional outputs of `main` remain identical.

**Files are not interchangeable:**

| File | Role | Can Pass Directly to `SharedArchiveFile`? |
| --- | --- | --- |
| `app.aotconfig` | Configuration/recording output from training | No |
| `app.aot` | Final assembled AOT cache | No; use `-XX:AOTCache` |
| `app-dynamic.jsa` | CDS archive | Used in `-XX:SharedArchiveFile` |
| `app.jar` | Application bytecode and resources | No; use `-cp`/`-jar` |

### 10.2. Note on `AOTClassLinking`

JDK 24+ includes `-XX:+AOTClassLinking` for advanced class-linking optimizations. Within `-XX:AOTMode` workflows, the JDK may enable it by default. Stronger optimizations often demand tighter **consistency** between training and production (module graph, JVM options, class loading/agents).

Do not "force optimizations" when bytecode instrumentation, differing module options, or changing runtime dependencies occur without verifying compatibility. Inspect AOT logs and startup behavior.

## 11. JDK 25 — Fewer Cache Creation Commands and Saved Method Profiles

### 11.1. JEP 514 — AOT Command-Line Ergonomics

Starting in JDK 25, the common workflow can be written as a **single cache creation command**:

~~~bash
java -XX:AOTCacheOutput=app.aot -cp app.jar ArchiveLayersDemo
~~~

Per JDK 25 docs, passing `AOTCacheOutput` in automatic mode runs the app for **training** and then spawns **a second JVM process** to perform assembly. Users no longer have to invoke both record and create commands from JDK 24 manually.

To run with the created cache:

~~~bash
java -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo
~~~

**Important points:**

- `AOTCacheOutput` is the **cache write destination** during preparation.
- `AOTCache` is the **cache read path in subsequent runs** (and also played the output role in the older `create` mode).
- Do not pass both `-XX:AOTCacheOutput` and `-XX:AOTCache` in the same command expecting to write and read one file.
- "One command" does not skip logical phases: **training + assembly** still occur.

Use this syntax only on **JDK 25 or later with documented support**; never copy it straight to Java 10/17/21.

### 11.2. JEP 515 — AOT Method Profiling

Also in JDK 25, the JVM can persist **method-execution profiles** collected during training and apply them immediately at production startup. This gives the JIT compiler behavioral data early instead of waiting for production traffic to build profiles from scratch.

Distinguish clearly:

- **Method profile**: invocation counts/shape statistics guiding JIT optimization choices.
- **Compiled native method code**: machine code emitted by a compiler.
- **Native executable**: standalone binary running without the traditional JVM model.

JEP 515 focuses on **method profiles**. Never describe it as Java 25 pre-compiling **all method machine code** or producing a native executable. The JVM still JIT-compiles in production and adapts if live data diverges from training.

### 11.3. Why "Fast Startup" Differs from "Fast Warm-Up"

- **Startup** typically measures from JVM launch until the app is ready to serve.
- **Warm-up** covers the time/work needed for hot code paths to reach peak steady-state performance, including profiling and JIT.
- CDS/AppCDS primarily targets **class preparation**.
- AOT class loading/linking removes further pre-service work.
- Method profiling accelerates **warm-up** on trained paths.

No single speedup figure fits all apps. Benchmark realistic workloads, keeping **time-to-ready** distinct from **early-request latency**.

## 12. JDK 26 — Object Caching Across Multiple Garbage Collectors

**JEP 516 — Ahead-of-Time Object Caching with Any GC** in **JDK 26** improves how cached Java objects are stored and restored so AOT object caching optimizations work with any supported garbage collector, including **ZGC**.

Previously, object layout/mapping into the heap faced restrictions because collectors use different object/heap layouts. JEP 516 loads object state in a GC-agnostic way compatible with multiple collectors.

This does **not** mean:

- Every application object is cached.
- Objects holding runtime-bound state (sockets, DB connections, secrets, file descriptors) become safe cache material.
- Every GC and JVM flag becomes compatible with arbitrary older caches.
- A JDK 26 `app.aot` can run on JDK 17.

**Operational consequence:** when upgrading the JDK or changing GC strategies, rebuild and retest the AOT cache on the target runtime. JDK 26's broader GC support does not remove app/JDK/OS/CPU compatibility constraints.

## 13. Choosing the Right Mechanism by JDK Version

| Target Runtime | Appropriate Baseline Option | What Not to Use |
| --- | --- | --- |
| **JDK 10** (historical context) | Understand static AppCDS foundation | Do not attribute dynamic archives or AOT cache to JDK 10 |
| **JDK 17/21** | Default CDS, static AppCDS, or dynamic AppCDS | Do not use `AOTCacheOutput` |
| **JDK 24** | CDS/AppCDS still works; adds AOT cache with record/create | Do not assume JDK 25's one-step command works |
| **JDK 25** | Prefer evaluating AOT cache via `AOTCacheOutput`; method profiles aid warm-up | Do not confuse method profiles with native executables |
| **JDK 26+** | AOT cache expands further, including object caching with any GC | Do not reuse caches across JDKs/apps unverified |

If running **Java 17 or Java 21** with AppCDS working well, there is no need to abandon it solely because newer JDKs have AOT cache: **your deployed runtime defines the available feature set**. On JDK 25/26/27, benchmark AOT cache against AppCDS and decide based on **real application measurements**.

### Short Decision Tree

~~~text
Does your current JDK support AOT cache?
  ├─ No: use default CDS/AppCDS if workload benefits
  │    ├─ Need explicit class-list dump control? → static AppCDS
  │    └─ Want to capture classes loaded in a run? → dynamic AppCDS
  └─ Yes: check classpath, agent, JDK, and environment constraints
       ├─ Compatible, startup/warm-up matter? → try AOT cache
       ├─ Incompatible? → optimize with CDS/AppCDS or run normally
       └─ Always measure baseline and verify cache actually loaded
~~~

You do not need to deploy static `.jsa`, dynamic `.jsa`, and `.aot` simultaneously just because all three exist: extra artifacts add build time, compatibility checks, and maintenance overhead.

## 14. Compatibility: Why Can't Archives Be Copied Arbitrarily?

| Factor | Risk for AppCDS/`.jsa` | Risk for AOT/`.aot` |
| --- | --- | --- |
| JDK build | Archive may fail to load across builds | AOT cache binds to JDK release/build and optimizations |
| JAR/classpath | Modified JARs invalidate archived class data | Cache binds to app class set, paths, and training behavior |
| OS/CPU | CDS data depends on matching JVM/platform | AOT cache binds to exact OS/CPU |
| JVM/module flags | Certain options disable CDS | Certain options break linking/cached-object assumptions |
| Java agents, instrumentation | Transformed classes may be ineligible for sharing | AOT cache may conflict with altered class loading/instrumentation |
| Cache/path permissions | Cannot read archive or write dump | Cannot read cache or write training/assembly |
| Container images | Archive from old image/JDK mismatches new image | Must build cache in matching image/runtime |

**Production principles:**

1. Treat archives/caches as **artifacts of the (JDK + application) pair** (plus OS/CPU and launch flags).
2. Keep **classpath/module path and libraries** consistent across training, cache build, and production.
3. Rebuild caches when upgrading JDK, updating JARs, or changing class-loading options.
4. Set explicit paths and read-only runtime permissions; block untrusted writes to caches.
5. Build separate caches per image/architecture variant.
6. Never edit `.jsa`/`.aot` in a text editor or rename extensions to "convert formats."

Some restrictions in Java 17/25 docs apply to non-empty directories on classpath, module path, or flags like `--patch-module`. **Check docs for your exact JVM version** since support details evolve; never project old JDK limitations onto every future release unchanged.

## 15. Verifying via Logging: CDS and AOT Do Not Share the Same Signals

### 15.1. Checking CDS/AppCDS

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveLayersDemo
~~~

When tracing individual classes:

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveLayersDemo
~~~

Look for archive open/map messages and classes loading from **shared objects file**. Log messages vary across JDKs, so never hardcode exact full stdout.

### 15.2. Checking AOT Cache

On **JDK 25+**, once `app.aot` exists:

~~~bash
java -Xlog:aot -XX:AOTMode=auto -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo
~~~

`AOTMode=auto` fits many production setups: if the cache cannot be used, the JVM continues running without cache benefits per JDK contract.

For **strict QA verification**:

~~~bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo
~~~

On JDK 25, `AOTMode=on` requires a usable AOT cache; if incompatible, the JVM errors and exits. **Do not** treat it as a safe mandatory setting for production services where deploy-time agents or flags might change.

Similarly, for traditional CDS:

~~~bash
java -Xshare:off -cp app.jar ArchiveLayersDemo
~~~

gives a **CDS-disabled** baseline, while `-Xshare:on` belongs strictly to forced testing. **`-Xshare` is not an alias for `AOTMode`**; both option groups belong to separate mechanisms and workflows.

### 15.3. Proper Comparisons

- **CDS**: verify archive loaded and classes shared.
- **AOT**: verify cache accepted, AOT artifacts usable, and no mismatch warnings.
- **Functionality**: verify business output/APIs independently of optimizations.
- **Performance**: measure multiple iterations separating cold/warm file cache, startup, warm-up, RSS/PSS, and JVM process resources.

Never conclude "AOT beats AppCDS by 50% on every app" from a tiny demo. Gains depend on workload, class count, training profile, network/database I/O, and JVM version.

## 16. Fair Benchmarking Methodology

A comparison should separate:

| Group | Command | What to Observe |
| --- | --- | --- |
| No CDS | `java -Xshare:off -cp app.jar ArchiveLayersDemo` | Baseline without class sharing |
| Default CDS | `java -cp app.jar ArchiveLayersDemo` | JDK default archive effect |
| Custom AppCDS | `java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveLayersDemo` | Impact of app-class archive |
| Custom AOT | `java -XX:AOTCache=app.aot -cp app.jar ArchiveLayersDemo` | Impact of AOT cache if supported |

Keep **JDK**, **application**, **JVM settings**, and **CPU/memory environment** fixed within any single comparison. Comparing **JDK 17 AppCDS** against **JDK 25 AOT** changes many other subsystems (GC, JIT, class libraries), preventing you from attributing all gains to the cache.

Measurement recommendations:

1. **Startup time**: launch to genuine service readiness.
2. **Time to first request/useful work**: user-perceived initial response.
3. **Warm-up curve**: latency and throughput across initial requests until steady state.
4. **Memory**: RSS/PSS, replica count, shared pages—not heap used alone.
5. **Cache creation cost**: training time, assembly resources, and artifact disk footprint.
6. **Operational resilience**: startup behavior and latency when cache is missing/invalid.

Keep verbose logging disabled during primary benchmarks, as heavy log I/O skews startup timing.

## 17. Common Misconceptions

| Misconception | Why It Is Incorrect | How to Remember/Fix |
| --- | --- | --- |
| "AppCDS was added in Java 13." | JEP 310 was in **JDK 10**. | JDK 13 added **dynamic archives**, not initial AppCDS. |
| "Java 10 had `ArchiveClassesAtExit`." | Dynamic dumping arrived later in JDK 13. | Use dynamic commands only on supporting JDKs. |
| "Default CDS means AppCDS covers all JARs." | JDK default archive holds mainly platform classes. | App classes require proper archive preparation. |
| "`.jsa` and `.aot` differ only in file extension." | Contents, lifecycle, and flags differ. | CDS uses `SharedArchiveFile`; AOT uses `AOTCache`. |
| "JDK 24 AOT is just static AppCDS." | JEP 483 expands class loading/linking and cached artifacts. | Distinguish goals and training workflows. |
| "JDK 25 AOT-compiles every method." | JEP 515 stores **method profiles** for JIT. | Profiles do not equal native machine code. |
| "`AOTCacheOutput` exists in Java 17." | One-step ergonomics began in JDK 25. | Check JDK version before using flags. |
| "JDK 26 still caches objects only with G1." | JEP 516 extends support to other GCs, including ZGC. | Read JDK 26+ docs. |
| "An AOT cache works on any JVM or CPU." | Cache binds to JDK, app, and OS/CPU. | Build and run on matching runtimes. |
| "Correct app stdout proves CDS/AOT loaded." | App output ignores archive status. | Check `-Xlog:cds`/`-Xlog:aot`. |
| "`-Xshare:off` controls AOT." | It controls CDS. | Match flags and modes carefully. |
| "Always forcing cache usage makes production safer." | Strict mode can abort JVM startup. | Use auto/fallback + monitoring; reserve fail-fast for QA. |
| "One training run covers all features." | Untriggered branches/classes miss the cache. | Design representative training scenarios. |
| "Swapping a JAR while keeping the old archive is fine." | Classpath/artifact mismatches invalidate caches. | Rebuild inside the build pipeline. |
| "Caches safely share runtime secrets unconditionally." | Runtime objects/config carry security boundaries. | Use supported mechanisms and protect artifacts. |
| "Use the exact same dump steps across all modern JDKs." | Features and flags evolve across JDKs. | Match commands to supported versions. |

## 18. Self-Check Exercises

### Question 1 — What Did Java 10 Expand?

**Question:** Someone says "Java 10 AppCDS automatically writes a dynamic archive on application exit." True or false?

**Answer:** False. JEP 310 in **JDK 10** extended class-data sharing to application classes; **dynamic archiving via `ArchiveClassesAtExit`** came from JEP 350 in **JDK 13**.

### Question 2 — Default CDS Archive

**Question:** Since JDK 12 has a default CDS archive, must you still prepare an application archive?

**Answer:** Not mandatory to run the app, yet **the default archive does not contain application classes**. To optimize app classes, evaluate AppCDS or AOT cache depending on your JDK.

### Question 3 — Choosing Artifacts

**Question:** You have `app-dynamic.jsa` and `app.aot`. Should both be loaded using `-XX:SharedArchiveFile`?

**Answer:** No. CDS archives use `-XX:SharedArchiveFile`, while AOT caches use `-XX:AOTCache` on supporting JDKs. Never swap files across flags.

### Question 4 — How Many Steps in JDK 24?

**Question:** In JDK 24, which modes represent AOT cache training and assembly?

**Answer:** `-XX:AOTMode=record` with `-XX:AOTConfiguration` for training, then `-XX:AOTMode=create` combining configuration and cache output for assembly; production loads the cache with `-XX:AOTCache`.

### Question 5 — How Did JDK 25 Reduce Steps?

**Question:** Does `-XX:AOTCacheOutput=app.aot` eliminate training?

**Answer:** No. The JVM still runs **training** and then **assembly** (possibly via a second JVM). JEP 514 simply streamlines the command-line workflow.

### Question 6 — Method Profiles vs. Native Code

**Question:** Does JEP 515 mean all methods are compiled into machine code inside `.aot`?

**Answer:** No. It stores **method-execution profiles** so JIT can plan optimizations early; do not equate profiles with native compiled code or native executables.

### Question 7 — Upgrading JDK/GC

**Question:** When upgrading from JDK 25 to JDK 26 with ZGC, can you reuse the same `app.aot`?

**Answer:** Never assume so. JEP 516 expands object caching across more GCs, yet archives/caches remain bound to the JDK/runtime and app. Rebuild and retest for the target deployment.

### Question 8 — AOT Cache Fails to Load

**Question:** Using `-XX:AOTMode=auto` in production when the AOT cache is incompatible—what matters most?

**Answer:** Per JDK 25 docs, the JVM can continue running **without using the cache**; therefore **logs/metrics** are essential to detect lost performance. With `AOTMode=on` in QA, incompatibility stops the JVM to fail fast.

### Question 9 — Layered Archives

**Question:** With a custom static base and dynamic top, what is the Windows syntax?

**Answer:**

~~~powershell
java "-XX:SharedArchiveFile=base.jsa;top.jsa" -cp app.jar ArchiveLayersDemo
~~~

On Linux/macOS use `:` between the two archives, not `;`.

## 19. Practical Deployment Checklist

Before shipping an archive/cache to production:

- [ ] Verified actual **JDK version**, architecture, and JVM options.
- [ ] Selected **CDS/AppCDS** or **AOT cache** properly; never swapped `.jsa`/`.aot`.
- [ ] Recorded **JAR, classpath, and module path** versions and paths.
- [ ] Used representative training without dangerous side effects on production data.
- [ ] Built the archive/cache with the exact JDK and app artifact being deployed.
- [ ] Generated checksums/artifact versions for traceability and supply-chain security.
- [ ] Enforced read-only access at runtime, write access in build/training, preventing untrusted tampering.
- [ ] Inspected **`-Xlog:cds`** or **`-Xlog:aot`** accordingly.
- [ ] Verified the application runs cleanly **without a cache** if relying on fallback.
- [ ] Measured startup, time-to-first-response, warm-up, and memory against baseline.
- [ ] Automated cache rebuilds when JDK, app, classpath, or image changes.
- [ ] Documented cache error policies for both QA and production.

## 20. Summary and Official References

**Remember by milestone:**

- **JDK 10 — JEP 310:** AppCDS adds **application classes** to class data sharing.
- **JDK 12 — JEP 341:** JDK bundles a **default CDS archive** on supported builds.
- **JDK 13 — JEP 350:** **Dynamic CDS archive** created from loaded classes atop a base archive.
- **JDK 24 — JEP 483:** **AOT cache** expands pre-preparation to class loading/linking and further artifacts.
- **JDK 25 — JEP 514/515:** **Simpler cache creation** and **saved method profiles** for warm-up.
- **JDK 26 — JEP 516:** **Object caching** usable with more GCs, including ZGC.

**Remember by flag:**

| Mechanism | Primary Creation Flag | Primary Usage Flag |
| --- | --- | --- |
| Static CDS | `-Xshare:dump` + `SharedArchiveFile` | `-XX:SharedArchiveFile=...jsa` |
| Dynamic CDS | `-XX:ArchiveClassesAtExit=...jsa` | `-XX:SharedArchiveFile=...jsa` |
| Auto-create CDS (supported JDKs) | `-XX:+AutoCreateSharedArchive` + `SharedArchiveFile` | Same pair when reloading |
| AOT cache JDK 24 | `AOTMode=record` then `AOTMode=create` | `-XX:AOTCache=...aot` |
| AOT cache JDK 25+ | `-XX:AOTCacheOutput=...aot` | `-XX:AOTCache=...aot` |

**Standard references:**

1. [JEP 310 — Application Class-Data Sharing (JDK 10)](https://openjdk.org/jeps/310).
2. [JEP 341 — Default CDS Archives (JDK 12)](https://openjdk.org/jeps/341).
3. [JEP 350 — Dynamic CDS Archives (JDK 13)](https://openjdk.org/jeps/350).
4. [JEP 483 — Ahead-of-Time Class Loading & Linking (JDK 24)](https://openjdk.org/jeps/483).
5. [JEP 514 — Ahead-of-Time Command-Line Ergonomics (JDK 25)](https://openjdk.org/jeps/514).
6. [JEP 515 — Ahead-of-Time Method Profiling (JDK 25)](https://openjdk.org/jeps/515).
7. [JEP 516 — Ahead-of-Time Object Caching with Any GC (JDK 26)](https://openjdk.org/jeps/516).
8. [Oracle JDK 17 — `java` launcher / AppCDS](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#application-class-data-sharing).
9. [Oracle JDK 25 — CDS and Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
10. [Oracle JDK 26 — Performance/AOT Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html).
11. [Oracle JDK 27 — `java` launcher, current CDS/AOT options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).
12. [dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/cps-appcds/).

**Conclusion:** Java 10 AppCDS was the **step that expanded class data sharing scope**. Subsequent features addressed **pre-packaging default archives**, **creating archives dynamically**, and **caching broader pre-runtime optimization work** via AOT cache. Choose the mechanism matching your **actual JDK, supported artifacts, and startup/warm-up goals**, rather than judging by the word "archive" or file extensions alone.
