# Relationship between CDS, linked classes, and archived objects

**Class Data Sharing (CDS)** is the foundation for storing and reusing class data across JVM runs. Project Leyden extends that foundation into the **Ahead-of-Time (AOT) cache**: instead of storing only parsed class data, the cache can also store pre-loaded and pre-linked classes, along with selected Java heap objects that the JVM determines can be archived and reused.

In Java 26, JEP 516 completes object caching so the AOT cache works with any garbage collector, including ZGC. With the GC-agnostic format, the JVM loads and materializes objects from the cache into the heap in a way compatible with the running collector, rather than depending on the object/reference layout of a specific GC. The goal is to reduce startup and warm-up work, not to snapshot the entire application heap or create a native executable.

**Status:** AOT cache, CDS, and the optimizations of JEP 483/JEP 516 are HotSpot runtime features shipped in JDK 24 and JDK 26; they are not preview features or incubator APIs. Java 26 uses the three-phase workflow of Training, Assembly, and Production. [JEP 483](https://openjdk.org/jeps/483) · [JEP 516](https://openjdk.org/jeps/516) · [JDK 26 Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html).

## 1. Three conceptual layers to distinguish

CDS, AOT class loading/linking, and AOT object caching are related, but each stores a different kind of data and reduces a different group of tasks.

| Component | Stored data | Work reduced at JVM startup |
|---|---|---|
| **CDS** | Pre-processed class data and class metadata; may include certain archivable heap objects. | Re-reading and re-parsing class files, rebuilding part of the metadata; shared archives can be memory-mapped across multiple JVMs. |
| **AOT class loading & linking** (JEP 483) | Classes observed by the JVM during Training, in loaded and linked state; may include module graph data and pre-resolved references. | Reloading and relinking those classes on every run; reduces parsing, verification, preparation, and reference resolution work. |
| **AOT heap object caching** (JEP 483, extended by JEP 516) | Selected Java heap objects and references between them, such as `Class` objects along with the `String`s or byte arrays they reference. | Recreating reusable runtime objects and rebuilding part of the object graph during startup. |

You can visualize the relationship as follows:

```text
CDS archive
  └─ Processed class data and metadata
       |
       v
AOT cache (JDK 24+, built on CDS)
  ├─ Loaded and linked classes (JEP 483)
  └─ Eligible archived heap objects
       ├─ Class objects / class mirrors
       ├─ Strings, byte arrays, and referenced objects
       └─ Selected internal JDK object graphs
              |
              v
      Load into new JVM and link with runtime heap
              |
              v
       JEP 516: GC-agnostic object format
       for use with G1, Parallel, Serial, ZGC...
```

CDS is the mechanism for storing and sharing class data. AOT cache uses that foundation to additionally store loaded/linked state and heap objects. JEP 516 handles the object-layout problem when recreating archived objects under different garbage collectors.

## 2. What does CDS store and why is it useful?

When a JVM starts, it needs to locate class files, read bytecode, parse class structures, and create internal structures in Metaspace. Foundational classes such as `java.lang.String`, `java.lang.Object`, collection classes, and many others appear in nearly every application.

CDS allows data for shared classes to be prepared ahead of time. When a new JVM starts, the archive can be memory-mapped to reuse the prepared data. This reduces class reading/parsing work and can reduce footprint when multiple JVM processes share the archive.

In most JDK distributions, a default CDS archive is bundled and enabled by default unless the application disables it with `-Xshare:off`. Applications can also create a dynamic CDS archive containing application classes loaded during a run. Modern CDS also supports archiving certain static heap objects, such as module graph data; therefore, CDS should not be understood as containing only raw bytecode.

Example of creating a dynamic CDS archive for an application:

```bash
# Run the application and create an archive from classes loaded during the run
java -XX:ArchiveClassesAtExit=app-cds.jsa -cp app.jar com.example.Main

# Use the archive on subsequent runs
java -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
```

This is the traditional CDS flow, still supported in JDK 26. It is useful when the goal is sharing class data and reducing class-loading cost. When you need both linked classes and AOT heap objects under the Leyden workflow, use the AOT cache.

## 3. What do AOT class loading and linking add?

JEP 483 shifts additional class-processing steps ahead of production time. During Training, the JVM runs the application and records which classes are loaded. In the Assembly phase, the JDK creates an AOT cache containing eligible classes in a loaded and linked state. When the production JVM starts, it can restore that state instead of repeating all the work.

In the JVM, linking includes verification, preparation, and reference resolution. For instance, a class file has symbolic references to other classes, fields, or methods. When a reference is resolved, the JVM determines the target entity and stores the necessary information so future uses do not repeat the same work. With AOT class linking, the JDK can perform some work in advance, such as resolving `invokedynamic` instructions.

`-XX:+AOTClassLinking` is the option associated with this optimization. In JDK 26, when `-XX:AOTMode` is used, AOT class linking is enabled automatically. If `AOTMode` is not used, AOT class linking is disabled by default to preserve compatibility with traditional CDS flows such as `-Xshare:dump`.

### Linking does not mean class initialization

Loading and linking classes does not mean the JVM runs every application static initializer during the Assembly phase. Class initialization (`<clinit>`) is a separate phase in the class lifecycle. The AOT cache stores states that the JVM permits to be archived; when production starts, classes or states not in the cache are still handled via normal runtime mechanisms.

If a class was not loaded during Training, the JVM may need to load and link that class when the application actually needs it. Therefore, the Training workload needs to represent the business flows the application commonly uses.

## 4. What are the archived objects?

The Java 26 AOT cache currently stores Java classes and heap objects. Archived objects are runtime objects that the JVM can safely recreate from recorded state. Common examples are `java.lang.Class` objects (class mirrors) and the `String`s, byte arrays, or objects they reference.

When a class is loaded, the JVM creates a `Class` object representing that class. This object is associated with the class's metadata in the JVM. It may also reference other objects such as the class name, constant strings, byte data, or internal structures. The AOT cache can store eligible object graphs as well, so the new JVM does not have to recreate every object from scratch.

```text
Archived class metadata
          |
          v
   java.lang.Class object
          |
          +------> String: class name
          |
          +------> byte[]: related data
          |
          +------> referenced runtime objects
```

Important point: this is not a snapshot of the entire Java heap. AOT cache does not automatically save user sessions, in-flight requests, transactions, mutable business cache data, or every instance of application classes. Only eligible objects and object graphs selected by the JVM's archiving mechanism are stored. The application still initializes business state in the usual way.

Whether an object can be archived depends on archiving rules and how the JVM reconstructs the object graph; do not use AOT cache as a persistence mechanism for business data or to restore application state across runs.

## 5. JEP 516: storing objects independently of the garbage collector

Before JEP 516, heap objects in an AOT cache were stored in a garbage-collector-dependent format. The JVM could memory-map archive contents directly into the heap when object and reference layouts were compatible. This is very fast when cache data is already in the filesystem page cache, but imposes constraints on how each GC represents objects and references.

ZGC has a different object/reference layout from collectors that used the older archive format. Consequently, AOT optimizations requiring archived heap objects could not be fully used with ZGC before JDK 26. JEP 516 adds a **GC-agnostic** object format to decouple archive contents from a collector's specific heap layout.

| Format | Loading mechanism | Advantages | Trade-offs |
|---|---|---|---|
| **GC-specific / mappable** | Memory-maps object data directly into the heap when the format is GC-compatible. | Very fast when the archive is already in the filesystem cache; little object materialization work. | Depends on GC object/reference layout and heap configuration. |
| **GC-agnostic / streamable** | Reads archive data as a stream and materializes objects into the heap in the layout required by the current GC. Work can run in the background concurrently with startup. | Works across different GCs, including ZGC; can hide archive read latency on cold starts. | Requires CPU and object/reference creation work during startup. |

In the streamable format, the archive cannot simply place raw object bytes into the heap via memory mapping. The JVM reads the data, creates objects according to the active collector's rules, and restores reference links between objects. This allows G1, Parallel, Serial, and ZGC to manage the objects once they are materialized in the appropriate heap format.

JDK 26 can choose the appropriate format based on configuration and the Training run. `-XX:+AOTStreamableObjects` is an advanced diagnostic option to request the streamable format when creating the cache; diagnostic options must be unlocked before use:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+AOTStreamableObjects \
     -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCacheOutput=app-streamable.aot \
     -cp app.jar com.example.Main
```

This option affects the format written during the Assembly phase, not a flag to enable GC-agnostic mode on every production run. Only consider tuning it after measuring on the actual JDK/GC and deployment environment. For typical configurations, let the JVM choose the format rather than assuming streamable is always faster than memory mapping.

### Why can streamable be faster even though it has to create objects?

Memory mapping is advantageous when the cache is already warm in the filesystem cache. However, if the cache must be read from slow storage, startup may stall waiting for pages to fault into memory. With the streamable format, the JVM can read and materialize objects on background threads while the application begins running. This work uses extra CPU, but can hide part of the I/O time and improve cold start.

Evaluating the two formats requires separating at least two scenarios: warm start (archive already in the page cache) and cold start (archive must be read from storage). The same format is not necessarily optimal for both.

## 6. Workflow to create and use an AOT cache in Java 26

The AOT cache workflow consists of three phases:

1. **Training:** Run the application with a representative workload. The JVM writes information to an AOT Configuration file (`.aotconfig`).
2. **Assembly:** Use the configuration file to create the AOT cache (`.aot`). In this phase the application does not execute; the JVM reads the history/statistics and produces the optimized artifact.
3. **Production:** Launch the application with the AOT cache to reduce startup and warm-up.

Assume the application is packaged in `app.jar`, with main class `com.example.Main`.

### Step 1: Training

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.Main
```

Exercise representative business flows during this run: initialize dependencies, open needed connections, perform common tasks, and load relevant modules/classes. After the workload completes, terminate the process so `app.aotconfig` is written completely.

Training that is too short or only runs startup may miss lazily loaded classes. Training with unrepresentative test data can cause the cache to include unnecessary classes or miss important ones. Do not put secrets or sensitive production data into the Training workflow unless necessary.

### Step 2: Assembly

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.Main
```

The JVM reads `app.aotconfig` and writes `app.aot`. The application does not run `main()` during the Assembly phase. The `.aot` file is the AOT cache used by the production JVM.

### Step 3: Production

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
```

`auto` is the default mode in Java 26. If the cache is compatible, the JVM uses the cache. If the cache cannot be loaded, the JVM continues running without using the cache; the application still works, though without AOT benefits. This is the appropriate mode for production when you cannot fully control every JVM argument injected by the deployment environment.

When fail-fast verification is needed, you can use `-XX:AOTMode=on`. If the cache cannot be loaded, the JVM reports an error and exits. Do not choose `on` as the default in environments where the command line can be modified unexpectedly by agents or the deployment platform.

### Options to remember

| Option | Meaning |
|---|---|
| `-XX:AOTMode=auto` | Default mode; automatically selects record/on/off depending on whether an output cache is specified or a cache can be loaded. |
| `-XX:AOTMode=record` | Runs the application for Training and writes `.aotconfig`. |
| `-XX:AOTMode=create` | Assembles the cache from `.aotconfig`; does not run the application. |
| `-XX:AOTMode=on` | Production and requires loading the cache; JVM exits if it cannot load. |
| `-XX:AOTMode=off` | Does not use AOT cache. |
| `-XX:AOTConfiguration=file.aotconfig` | Training/Assembly configuration file. |
| `-XX:AOTCacheOutput=file.aot` | Path of the AOT cache created during Assembly. |
| `-XX:AOTCache=file.aot` | Path of the cache loaded in Production. |
| `-Xlog:aot` | Logs diagnostics on AOT cache usage and why a cache was not used. |

`-XX:AOTCache` and `-XX:AOTCacheOutput` must not be used simultaneously in the same invocation. If `-XX:AOTCacheOutput` is set in `auto` mode, the JVM switches to Training and performs Assembly using a second JVM to create the cache.

## 7. Relationship between AOT class linking and the archived object graph

Loaded/linked classes and heap objects reference each other. A `Class` object represents a loaded class; runtime objects may hold references to the class mirror or associated metadata. If only class metadata were archived without handling dependent object graphs, the JVM would still need to recreate part of the objects and relink references during startup.

The AOT cache can store both parts: class metadata in a processed state and eligible heap objects. When the production JVM loads the cache, classes are restored along with their associated objects. With the GC-specific format, object data can be memory-mapped when layouts match. With JEP 516's GC-agnostic format, the JVM materializes objects and restores references so the active collector can manage them.

In JDK 26, the documented contents of the AOT cache are Java classes and heap objects. The `.aotconfig` file holds Training data to decide what content should go into the cache; that does not mean the production cache already contains machine code for every method. The JIT still compiles and optimizes hot methods at runtime.

Thus, the three parts complement each other:

- CDS reduces parsing work and shares class data.
- AOT class loading/linking reduces loading, verification, preparation, and class resolution work.
- AOT object caching reduces recreating eligible heap objects and re-establishing associated object references.

None of these completely replaces runtime steps. Classes not observed during Training, objects ineligible for archiving, or business state arising after startup are still created and processed in the normal production process.

## 8. Cache compatibility conditions

An AOT cache is tied to the application and the environment that created it. According to Java 26 documentation, the cache must be regenerated when any of the following key components change:

- The application identified by `-classpath`, `-jar`, or `--module-path`.
- The JDK release used to create the cache.
- The operating system or CPU architecture.
- JAR/class path contents or module/JVM options that alter the loading and linking environment.

Several CDS rules also apply to AOT cache:

- The class path at archive creation must be compatible with the class path at runtime; JARs in the class path or module path must not be modified after the archive is created.
- Module options such as `--module-path`, `--module`, `--add-modules`, and `--enable-native-access`, if used when creating the cache, must have matching values when production uses the cache.
- If AOT class linking was enabled when creating the archive, the archive requires a compatible archived full module graph. If the full module graph is not used, the JVM may reject the archive with the message `CDS archive has aot-linked classes. It cannot be used when archived full module graph is not used`.
- Options `--upgrade-module-path`, `--patch-module`, and `--limit-modules` disable CDS in JDK 26.
- Certain JVM options or JVMTI agents can make the cache incompatible. You cannot assume every combination of agents, instrumentation, and class transformation works with AOT cache.

When `-XX:AOTMode` is used, AOT class linking is enabled automatically. If you explicitly disable it with `-XX:-AOTClassLinking`, understand that the cache will lack the corresponding class-linking optimizations. Do not arbitrarily add or remove these flags between Training, Assembly, and Production.

## 9. Diagnosing when the AOT cache is not used

If the JVM starts normally but shows no AOT benefit, check the logs:

```bash
java -Xlog:aot \
     -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
```

`-Xlog:aot` lets you observe cache loading, mismatches between dump-time and runtime module options, or why the archive could not be used. To confirm whether the cache strictly loads, run staging with `-XX:AOTMode=on` so the JVM fails fast rather than silently falling back.

| Symptom | Possible cause | Resolution |
|---|---|---|
| JVM runs normally but startup does not improve | `AOTMode=auto` fell back because the cache is incompatible or missing. | Enable `-Xlog:aot`, check the path and why the cache was skipped. |
| Cache fails to load after JDK upgrade | Cache was created with a different JDK release. | Re-run Training and Assembly with the production JDK release. |
| Cache fails to load after changing container/base image | Different OS or CPU architecture; different JDK build; changed JAR files. | Build the cache in an environment matching production. |
| Archived full module graph error | AOT-linked classes were created with a different module graph than runtime. | Keep module options consistent and regenerate the cache. |
| CDS is disabled | `--patch-module`, `--upgrade-module-path`, or `--limit-modules` is present. | Re-evaluate module configuration; remove unneeded options or accept no cache. |
| Business classes are still loaded at runtime | Classes were not loaded during Training. | Re-run Training with a representative workload that exercises that business flow. |
| Cold startup is not as fast as expected | Reading cache from slow storage, object materialization, or unsuitable workload. | Measure cold/warm start separately, check cache type and CPU/I/O resources. |

## 10. Measuring effectiveness properly

AOT cache primarily reduces startup and warm-up. It does not guarantee long-term throughput gains for every application. After startup, the JIT continues optimizing hot methods based on runtime behavior. If a workload runs continuously for many hours, startup cost may matter less than throughput, GC pauses, or request latency.

When benchmarking, measure separately:

1. **Cold start:** Run when the cache file is not yet in the filesystem page cache.
2. **Warm start:** Run when the cache is already in the page cache.
3. **Time to readiness:** Time from JVM start until the application is truly ready to serve traffic.
4. **Warm-up:** Time for latency/throughput to stabilize after receiving workload.
5. **Resources:** CPU, RSS, heap, I/O, and GC time while materializing archived objects.

Compare the same JDK build, same container/CPU, same classpath/module path, and same workload. Run multiple iterations and separate cold/warm starts; do not draw conclusions from a single measurement. If the application has agents, profiling, or instrumentation in production, verify cache compatibility in that exact configuration.

### When should it be used?

- Services that start frequently, autoscale, or scale-to-zero and need reduced readiness time.
- CLIs or workers instantiated many times over short periods.
- Applications with many foundational/library classes loaded repeatedly across runs.
- Services wanting to use ZGC while still benefiting from AOT object caching in JDK 26.

### When may the benefit be small?

- Long-running applications where startup is not on a critical latency path.
- Unrepresentative Training workloads or classes used primarily on rare paths.
- Deployment environments that change constantly, forcing frequent cache regeneration.
- Most startup time is spent on network connections, reading external configuration, database migrations, or unarchivable business work.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| CDS and AOT cache are two names for the same cache file. | CDS is the foundation for sharing class data; AOT cache extends that foundation to contain linked class state and heap objects. |
| AOT cache saves the entire heap of the Training run. | Only archivable objects selected by the JVM; not a snapshot of sessions/requests or full business state. |
| AOT class linking means the JVM ran static initializers of every class. | Linking and class initialization are distinct phases. Do not assume `<clinit>` ran just because a class was archived in the linked state. |
| JEP 516 makes every object GC-independent inside the heap. | JEP 516 adds a GC-agnostic archive format; objects are still materialized into the heap under the running collector's rules. |
| AOT cache is a native image or has compiled every method to machine code. | The JDK 26 AOT cache holds class data and heap objects; the JIT still optimizes hot methods at runtime. |
| Using ZGC means you cannot use AOT cache. | JEP 516 enables AOT object caching with any GC, including ZGC, via the GC-agnostic format. |
| `AOTMode=on` is the safest mode for every production setup. | `on` fails fast if the cache cannot load; `auto` falls back and is recommended for production when the command line may vary. |
| You only need to build the cache once for all machines and JDKs. | The cache depends on the application, JDK release, OS/CPU, and related class-loading options; environment changes require regeneration. |

## 12. Deployment checklist

- [ ] Distinguished CDS, AOT class loading/linking, and AOT heap object caching.
- [ ] Set the goal to reducing startup/warm-up, not expecting AOT cache to replace the JIT or native image.
- [ ] Selected a Training workload representative of required classes and business flows.
- [ ] Completed Training (`.aotconfig`), Assembly (`.aot`), and Production fully.
- [ ] Kept JDK release, OS, CPU architecture, and application classpath/module path compatible.
- [ ] Kept module options consistent and verified the archived full module graph requirement when AOT class linking is enabled.
- [ ] Checked agents, JVMTI, class transformation, and JVM options that could make the cache incompatible.
- [ ] Used `-XX:AOTMode=auto` for production if safe fallback is needed.
- [ ] Used `-Xlog:aot` to verify the cache is actually loaded.
- [ ] Measured cold start, warm start, time-to-readiness, warm-up, and CPU/I/O resources.
- [ ] If using ZGC, verified the AOT object cache loads using the GC-agnostic format on the deployed JDK 26 build.
- [ ] Established a step to regenerate the cache when the JDK, JARs, OS, CPU, or module configuration changes.

## Official references

- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [Java SE 26 — The `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java SE 26 — Application Class Data Sharing](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#application-class-data-sharing)
- [Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Consolidated JDK 26 Release Notes — JEP 516](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
- [Performance Improvements in JDK 26 — Inside.java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)

*Content updated: 27-11-2026. JEP 516 is an enhancement integrated into JDK 26, enabling AOT object caching with any GC, including ZGC. Always regenerate the cache for the actual JDK release and deployment environment.*
