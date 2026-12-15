# Java 26 enables the AOT object cache with any GC

Java applications typically spend time in two distinct phases: **startup**, when the JVM loads and links classes and creates foundational objects; and **warmup**, when the application runs long enough for the JVM to collect profiles and then optimize hot code paths. Project Leyden moves preparation steps that can be performed ahead of the production run into an **Ahead-of-Time (AOT) cache** to reduce part of the repeated work.

JDK 24 began introducing the AOT cache into HotSpot with JEP 483 (*Ahead-of-Time Class Loading & Linking*). JDK 26 adds JEP 516 (*Ahead-of-Time Object Caching with Any GC*): in addition to caching class information, the JVM can store Java object state in a garbage-collector-neutral format. As a result, AOT object caching can be used with HotSpot GCs, including ZGC, without having to choose between an AOT cache and a low-latency collector.

JEP 516 is a HotSpot runtime improvement integrated into JDK 26. It is not a Java API, not a preview/incubator feature, and does not require `--enable-preview` or adding modules. AOT options are JVM options; applications do not have to modify source code to benefit.

## 1. Why does the AOT cache need to support multiple garbage collectors?

An AOT cache can contain information about loaded/linked classes and Java heap objects created during preparation. When the JVM starts next time, it can reuse this data instead of repeating all the work.

Before JDK 26, objects in the cache were stored in a GC-dependent heap layout. The implementation could memory-map object data from the file directly into the heap. That approach is fast, but requires the object/reference format in the cache to be compatible with how the collector organizes the heap. ZGC manages addresses and references differently from the simple layout assumed by the older mechanism, so AOT optimizations requiring archived heap objects were unavailable with ZGC.

JEP 516 adds a **GC-agnostic** object format, also known as *streamable objects*. Instead of mapping the exact heap layout written in the file as-is, the JVM reads a neutral representation and materializes objects into the heap during execution. The active GC manages the created objects using its own layout.

```mermaid
flowchart TD
    A[Pre-created AOT cache] --> B{Object format in cache}
    B --> C[Mappable: GC-dependent layout]
    B --> D[Streamable: GC-neutral representation]
    C --> E[Memory-map into a compatible heap]
    D --> F[Read sequentially and materialize objects]
    F --> G[Current GC manages objects in its layout]
    E --> H[Application runs]
    G --> H
```

In this way, a streamable object cache contains no raw pointers hardcoded to a single collector. The JVM can reconstruct the object graph in a layout suited to G1, ZGC, or another collector supported in the active HotSpot build.

## 2. Mappable and streamable: two ways to store objects

JDK 26 has two ways of representing heap objects in an AOT cache. Each has different performance characteristics and compatibility capabilities:

| Format | Loading mechanism | Advantages | Costs/limitations |
|---|---|---|---|
| **Mappable (GC-specific)** | Memory-maps cache contents into a heap region with a compatible layout | Can start very fast when the file is already in the filesystem page cache; little materialization work | Tied to a specific GC/heap layout; not the right choice when wanting to switch collectors such as ZGC |
| **Streamable (GC-agnostic)** | Reads a neutral representation, creates objects, and links references in the heap | Works across different GCs, including ZGC; can read/materialize concurrently during startup | Costs extra CPU and object-creation work; on low-CPU machines it may be harder to hide file-read latency |

With a mappable cache, the filesystem can serve pages already in the page cache without the JVM rebuilding each object. Therefore, warm starts can be very fast. With a streamable cache, the JVM must read the data and materialize objects, though it can do that work concurrently with application startup to hide part of the I/O latency.

There is no single best format for every environment. Mappable may fit systems with fixed heap/GC configurations that need to minimize work at startup. Streamable fits when collectors need to change, especially when using ZGC, or when a cache less dependent on heap layout is needed. Measure cold start and warm start on the real deployment environment.

## 3. How does the JVM choose the object format?

JDK 26 can choose the cache format based on the environment and options of the **training run**. The JVM examines the GC, compressed ordinary object pointers (*compressed oops*), and heap size to decide whether to use the streamable format. For example, training with ZGC or a heap configuration without compressed oops typically leads to choosing streamable. If training and production have different configurations, do not rely on heuristics without checking the actual cache.

You can explicitly force the streamable format when creating the cache with a diagnostic option:

```bash
-XX:+UnlockDiagnosticVMOptions -XX:+AOTStreamableObjects
```

This option controls the object format written during cache creation/assembly. It is useful when you want to build a GC-neutral cache to deploy across multiple collector configurations, or when benchmarking both formats. This is a HotSpot diagnostic option, not a Java API and not a preview flag. You do not need to enable it just to run an already-created streamable cache; the JVM reads the format from the cache.

Train with a GC and heap configuration close to production. If production needs ZGC, use ZGC during training and generate a streamable cache. If you want one cache shareable across multiple machine groups using different collectors, verify and explicitly create the streamable format rather than assuming a mappable cache works everywhere.

## 4. AOT cache works across three phases

HotSpot's AOT cache has a three-phase deployment workflow: **training**, **assembly**, and **production**. Training runs the application with a representative workload to record eligible classes and objects; assembly uses that data to build the cache file; production runs the application and loads the cache.

### 4.1. Training: running a representative workload

Training must actually execute critical business flows. The JVM collects data about class loading/linking and state to save into the AOT configuration file (`.aotconfig`). For example:

```bash
java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:+UseZGC \
  -Xms4g -Xmx4g \
  -jar app.jar
```

Start the training application and execute representative operations such as login, queries, report generation, calling key endpoints, and necessary background processing flows. End training after going through the target workload. GC, heap, and classpath/module path options should reflect production because they affect cache usability and object format selection.

Training is not just running `java -version` or starting the application and stopping immediately. If the workload does not exercise a module or feature, the cache cannot know the state to prepare for that part.

### 4.2. Assembly: creating the cache file

Use the recorded `.aotconfig` file to create the `.aot` cache:

```bash
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCacheOutput=app.aot \
  -XX:+UseZGC \
  -Xms4g -Xmx4g \
  -jar app.jar
```

The `create` phase reads training data and writes optimization artifacts to the cache. The application itself does not run business workloads during this phase. For a streamable cache, you can add the diagnostic flag to the assembly command:

```bash
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:+AOTStreamableObjects \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCacheOutput=app-streamable.aot \
  -XX:+UseZGC \
  -Xms4g -Xmx4g \
  -jar app.jar
```

Here `app-streamable.aot` is created with the GC-neutral object format. When deployed, this cache can be used with another collector in a compatible JDK 26 runtime. If you do not force a format, the JVM applies the default choice based on the training configuration and environment.

### 4.3. Production: running with the cache

At deployment, specify the created cache:

```bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=app-streamable.aot \
  -XX:+UseZGC \
  -Xms4g -Xmx4g \
  -jar app.jar
```

`AOTMode=auto` is the default mode. The JVM attempts to load the cache if present and compatible; if the cache cannot be used, the application continues running without an AOT cache. This is the right choice for production because the cache is a performance optimization, not a condition for program correctness.

To test compatibility in a fail-fast manner in a test environment, you can use:

```bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=app-streamable.aot \
  -Xlog:aot \
  -XX:+UseZGC \
  -jar app.jar
```

`AOTMode=on` requires the JVM to load the cache; otherwise, the JVM reports an error and exits. Use this only for testing or diagnostics. In normal production, prefer `auto` so the application still starts when the cache is incompatible or unavailable.

## 5. Cache is tied to the application and deployment environment

An AOT cache is not an arbitrary shared file for all applications. According to the JDK 26 launcher documentation, a cache depends at least on:

- **Application:** identified via `-classpath`, `-jar`, or `--module-path`.
- **JDK release:** the cache must be compatible with the JDK version that created it.
- **Operating system and CPU architecture:** the cache is not a portable artifact across different OS/architectures.

If any of the above factors change, you must regenerate the cache. In addition, JARs in the classpath/module path, module options, and certain JVM options can affect cache usability. For example, changing a dependency after creating the cache can invalidate it. Do not copy a cache from a Linux x64 build machine to Windows ARM64 or use a JDK 26 cache on JDK 27 just because the application JAR did not change.

In the deployment pipeline, tie the cache to the exact application version, JDK runtime image, OS, and architecture. Create the cache after dependencies are locked; release the cache alongside the application version. When upgrading the JDK, changing dependencies, changing module paths, or modifying JVM options affecting AOT, create and verify a new cache.

If the JVM fails to load the cache, enable `-Xlog:aot` to find the cause. Common scenarios include:

- The cache file does not exist, is unreadable, or is corrupted.
- The application/classpath/module path differs from when the cache was created.
- The JDK release, OS, or CPU architecture is incompatible.
- Certain JVM options or JVMTI agents alter class loading/linking compared to training.

The JDK 26 documentation recommends `AOTMode=auto` for production, especially when launch scripts may receive additional options from the environment. If the cache cannot be used, the JVM still runs the application via the normal path.

## 6. How do AOT cache, CDS, JIT, and Native Image differ?

| Technology | Role | What it does not do |
|---|---|---|
| CDS (*Class Data Sharing*) | Shares pre-processed class data to reduce class loading work | Does not by itself turn the application into a native executable |
| AOT cache (Leyden/HotSpot) | Stores pre-prepared artifacts, including classes and heap objects, for the JVM to reuse at startup | Does not guarantee every method has been compiled to optimized machine code |
| JIT compiler | Compiles methods while the application runs based on actual profiles | Does not replace the class/object preparation step in AOT cache |
| GraalVM Native Image | Compiles the application and dependencies into a native executable before deployment | Does not share the same format or workflow as HotSpot AOT cache |

AOT cache builds on CDS and Project Leyden's AOT optimizations. It helps the JVM avoid part of repeated initialization work; the JIT still plays its role in optimizing code at runtime. Do not refer to AOT cache as "compiling the entire application to native code."

JDK 25 also adds other AOT improvements, such as command-line ergonomics and AOT method profiling. JEP 516 focuses on storing and loading heap objects in a GC-independent format. Do not conflate these three items into a single feature or assume that enabling JEP 516 alone caches all method profiles/native code.

## 7. Measuring effectiveness before broad rollout

AOT cache targets startup and warmup, but the degree of improvement depends on the application, training workload, cache format, storage speed, and CPU available for materialization. Measure at least:

- Time from process start until the application is ready to accept requests.
- Response time of initial requests and time to reach steady-state throughput.
- CPU usage during startup, especially when using a streamable cache.
- Cache size, cache creation time, and artifact deployment time.
- RSS/native memory and post-startup heap.
- Cold start when the cache is not yet in the filesystem page cache and warm start when the cache is already cached by the OS.

Compare a no-cache baseline, mappable cache, and streamable cache on the same workload. Use multiple runs and compare medians/percentiles rather than looking at a single startup. In CPU-constrained container environments, background materialization can compete with the application for CPU; test startup under production CPU quotas.

The cache is only useful if the training workload is sufficiently representative. If the application has many plugins or modules loaded dynamically per tenant configuration, one training run cannot cover every path. Train with a set of critical business flows and verify the application still behaves correctly when a class or object is absent from the cache.

## 8. Practical configuration and operational notes

- **Keep caches out of source code.** A cache is an artifact generated for a specific build/runtime; store it in an artifact repository or pipeline output, and do not commit binary files to the source repository unless project processes explicitly require it.
- **Regenerate when upgrading the JDK or dependencies.** Old caches are not a compatibility contract across JDK releases.
- **Train close to production.** Keep GC, heap, classpath/module path, and related options consistent.
- **Use streamable when GC independence is needed.** If deploying on ZGC or multiple collectors, verify the cache format; a mappable cache remains tied to a GC layout.
- **Use `auto` in production.** Do not let the application fail to start just because a cache optimization fails to load.
- **Do not confuse the cache with a backup.** The cache can be deleted and regenerated; it holds no unique application business state.
- **Do not assume every startup is faster.** Streamable format needs CPU to materialize objects; tiny or one-off workloads may not see meaningful benefits.
- **Do not enable diagnostic flags without a reason.** Measure the default heuristics first, and only force `AOTStreamableObjects` to compare or meet deployment requirements.

## 9. Is this a preview or incubator feature?

JEP 516 is integrated as an official HotSpot feature of JDK 26. No `--enable-preview`, no `--add-modules`, and no new Java packages to import are needed. `-XX:AOTMode`, `-XX:AOTConfiguration`, `-XX:AOTCacheOutput`, and `-XX:AOTCache` control the AOT workflow; `-XX:+AOTStreamableObjects` is a diagnostic option to choose the object format when creating the cache.

This is a HotSpot feature, not a Java SE guarantee that every JVM vendor must provide the same AOT cache mechanism or the same `-XX` flags. When using a runtime other than Oracle HotSpot/OpenJDK HotSpot, check that vendor's documentation and support. Do not copy HotSpot JVM flags to an unsupported runtime.

## References

- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [Oracle JDK 26 Release Notes: Ahead-of-Time Object Caching with Any GC](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
- [Java SE 26 `java` Launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Inside Java: Performance Improvements in JDK 26 – JEP 516](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
