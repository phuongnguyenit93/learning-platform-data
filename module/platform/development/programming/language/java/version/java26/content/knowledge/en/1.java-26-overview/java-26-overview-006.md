# Relationship Between Garbage Collection, Startup, and AOT Caching

## Objectives

After this lesson, you can:

- Distinguish startup time from warmup time in a Java application.
- Explain why how a garbage collector (GC) represents objects on the heap affects reusing objects in an AOT cache.
- Describe the JDK 26 change in JEP 516 and the benefits of a GC-independent object cache format.
- Distinguish AOT cache from native image and from normal garbage collection activity.
- Create, use, inspect an AOT cache, and measure effectiveness in the exact deployment environment.

## 1. How Do Startup, Warmup, and Garbage Collection Relate?

When starting a Java application on HotSpot, the JVM must initialize the runtime environment, load and link classes, run static initializers, create required objects, and then invoke the application entry point. After the application starts accepting work, the JIT continues collecting execution profiles and compiling frequently called methods into more optimized machine code.

Two time intervals must be distinguished:

- **Startup** is the interval from when the JVM process begins until the application is ready to serve work. For a web service, the endpoint should be when the health check or readiness endpoint reports ready, not merely when the main method returns.
- **Warmup** is the interval after the application is already running while performance is still changing as the JIT gathers profiles, compiles, and optimizes hot execution paths.

GC is involved right from JVM startup because the JVM must set up the heap and object management structures. During execution, the application keeps allocating objects; the GC identifies live referenced objects, reclaims unneeded memory, and performs collector-specific work. These tasks can consume CPU and impact latency and throughput.

AOT cache targets part of the repetitive work across subsequent launches. It can help the JVM reuse loaded/linked class metadata, cached objects, and method profile data. Because the cache can contain heap objects, how the GC represents objects and references becomes a critical factor.

## 2. How Does AOT Cache Reduce Startup and Warmup?

AOT stands for Ahead-of-Time. In HotSpot, an AOT cache stores optimization artifacts prepared ahead of running the application. This is a JVM mechanism under Project Leyden; it does not turn the application into a standalone native executable, and the application still runs on the JVM.

Related development milestones:

| JDK | JEP | Role |
|---|---|---|
| JDK 24 | JEP 483 – Ahead-of-Time Class Loading & Linking | Laid the foundation of the AOT cache, enabling reuse of class loading and linking work. |
| JDK 25 | JEP 515 – Ahead-of-Time Method Profiling | Recorded method execution profiles during a training run so the JIT has optimization data earlier in subsequent runs. |
| JDK 26 | JEP 516 – Ahead-of-Time Object Caching with Any GC | Extended object caching to work with any HotSpot-supported GC, including ZGC. |

An AOT cache is created and used across three phases:

1. **Training:** run the application with a representative workload. The JVM records class, linking, and execution behavior data needed for optimization.
2. **Assembly:** the JVM reads the collected configuration and builds a cache file, commonly using the `.aot` extension.
3. **Production:** the JVM loads the cache when running the application to reduce repetitive work, thereby improving startup and warmup.

The cache can contain Java classes, pre-populated heap objects (such as Class objects and certain objects they reference), and profile data for the JIT. It should not be thought of as a full application heap snapshot or a place to store business state for restoration after restart.

JEP 515 gives the JIT method profiles from the training run so it can start optimizing compilation earlier. The JIT continues operating at runtime and can still update profiles based on actual behavior. Thus AOT cache assists startup and warmup; it does not eliminate the JIT.

## 3. Why Does the Garbage Collector Affect the Object Cache?

A Java object consists not only of its data fields, but also an object header, reference representation, and heap layout rules. Different GCs can use different reference representations, memory region layouts, and object management rules. For instance, compressed references usage, object placement across heap regions, and large object handling can vary across GC configurations.

This creates a challenge when the JVM wants to load objects saved in a cache file directly:

- If the format in the cache matches what the GC uses, the JVM can memory-map the data into the heap. This avoids reconstructing each object individually and is typically very fast when cache file pages are already in the filesystem page cache.
- If the object or reference format in the cache does not match the target GC, the stored bits cannot be used directly as valid objects in that heap.

Before JEP 516, AOT object caching was constrained by differences in heap formats. Some optimizations requiring the object cache could not be used with ZGC because ZGC's object layout was incompatible with the memory-mapped format used by other GCs.

Therefore, GC compatibility is not merely a choice of garbage collection algorithm. It also determines whether the JVM can reuse an object cache directly or must transform the object representation.

## 4. JDK 26 and JEP 516: GC-Independent Object Cache

JEP 516 introduces a GC-neutral object cache format, often called a streamable or GC-agnostic format. Rather than requiring the on-disk object layout to match the target GC's heap layout identically, the JVM reads data sequentially and constructs objects according to the rules of the selected GC.

In JDK 26, two ways of loading the object cache should be distinguished:

| Loading Mode | Mechanism | Strengths | Trade-offs |
|---|---|---|---|
| GC-specific / mappable | Directly maps cache data into the heap when the format is compatible with the GC. | Very fast on warm starts, especially when the cache file is already in the filesystem page cache. | Depends on compatible heap format and GC. |
| GC-agnostic / streamable | Reads objects sequentially, allocating and linking them in the running GC's format. | Works with every HotSpot-supported GC, including ZGC. | Requires additional CPU to process objects; in exchange, this work can run in the background and overlap with application startup. |

With the streamable format, the JVM can load objects in the background while the application continues starting up. Consequently, the cost of reading and reconstructing objects has the opportunity to be hidden behind other initialization tasks. On cold-start machines, sequential reads and parallel processing can also utilize CPU better than waiting for all data to be faulted in via memory-mapping. On warm-start machines, direct memory-mapping may still hold an advantage.

JDK 26 therefore allows applications to consider ZGC for low-latency goals while still benefiting from AOT object caching optimizations. There is no need to switch to G1 or Parallel GC just to use an AOT cache. The JVM can use the GC-neutral format to materialize objects in a manner suited to the active GC.

Some HotSpot JDK 26 builds provide an advanced flag **-XX:+AOTStreamableObjects** to request the streamable format. This is a HotSpot implementation option, not a Java SE API; verify whether your vendor's JDK supports the option and only force the format after measurement. Try the JVM's default behavior first.

### Workflow

~~~mermaid
flowchart TD
    A[Training run with representative workload] --> B[AOT configuration]
    B --> C[Assembly builds .aot file]
    C --> D[JVM starts in production]
    D --> E{Object cache format}
    E -->|GC-specific and compatible| F[Memory-map objects into heap]
    E -->|GC-agnostic| G[Stream objects and construct for target GC]
    F --> H[Application continues running]
    G --> H
    H --> I[JIT continues optimizing]
    H --> J[Selected GC manages heap at runtime]
~~~

AOT cache does not replace the GC. After the JVM loads cached objects and the application continues running, the selected GC still manages the heap at runtime. AOT cache also does not fix memory leaks, does not guarantee shorter pause times, and does not imply a smaller heap. Startup, warmup, heap usage, GC CPU time, and application latency must be measured separately.

## 5. Other GC Improvements in JDK 26

JEP 516 and JEP 522 both relate to performance, yet they address two distinct problems.

### JEP 522: G1 GC Synchronization Reduction to Improve Throughput

G1 tracks cross-region heap reference updates using a card table and write barriers. Before JEP 522, application threads and background card table refinement threads had many points requiring synchronization. When an application updates reference fields frequently, this overhead can degrade throughput.

JDK 26 adds a second card table. Application threads write to the active table while background threads process the other table. When needed, G1 atomically swaps the two tables. This design reduces synchronization between application threads and GC threads, lowering write barrier overhead and improving throughput, especially for reference-mutation-heavy workloads.

JEP 522 is an improvement specific to G1. It is not a mechanism for creating or loading an AOT cache and does not change object cache formats. Real-world results depend on the workload; do not treat any published benchmark figure as a guaranteed gain for every application.

### Default Initial Heap Size

JDK 26 also changes how the initial heap size is chosen when users do not set **-Xms** or **-XX:InitialHeapSize**. The JVM uses **MinHeapSize** as the initial heap instead of deriving a default from **InitialRAMPercentage** as before. This can reduce the heap space prepared at startup, especially on large-RAM machines; the heap can still grow when the application needs more memory.

This is a default heap configuration change, independent of AOT caching and JEP 522. When comparing startup across JDK versions, record whether **-Xms** was set to avoid misattributing improvements to AOT.

## 6. Creating and Using an AOT Cache in JDK 26

The examples below assume the application is packaged in `app.jar` and run with HotSpot JDK 26.

### Creating the Cache

~~~bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
~~~

In the default **AOTMode=auto** mode, specifying **AOTCacheOutput** causes the JVM to run training; afterward, the JVM launches a second process to assemble and write `app.aot`. During training, run a workload representative of how the application is actually used. For web services, exercise startup paths and key request flows rather than starting up and exiting immediately.

Run training in a test environment or an environment where side effects can be controlled. Do not let a training run inadvertently send emails, create transactions, write business data, or invoke external services unsafely.

### Using the Cache When Running the Application

~~~bash
java -XX:AOTCache=app.aot -jar app.jar
~~~

You can explicitly set the default mode and enable logging to verify whether the JVM uses the cache:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot -Xlog:gc*,safepoint -jar app.jar
~~~

In **auto** mode, if the cache is missing or incompatible, the JVM continues running the application without the cache. This is appropriate behavior for production because the cache is strictly an optimization. Use **-XX:AOTMode=on** when fail-fast verification is needed: the JVM will report an error and exit if it cannot load the cache. Do not enable this strict mode casually in production.

### Compatibility Conditions and Regenerating the Cache

An AOT cache is tied to key factors:

- The application and how classpath, JARs, or module path are declared.
- The JDK release used to create the cache.
- Operating system and CPU architecture.
- JVM options affecting compatibility, such as certain JVMTI agents or bytecode transformation mechanisms.

If any of these factors change, regenerate the cache. In particular, when changing JDK releases, updating application artifacts, or moving to a different OS/architecture, do not assume the old cache file still works. If a cache is incompatible, read the AOT logs to find the cause instead of assuming the JVM is utilizing the cache.

## 7. How to Evaluate Effectiveness Properly

A single faster launch is insufficient to conclude a configuration is better. Compare at least the following scenarios:

1. Without an AOT cache.
2. With the cache on a cold start, when the cache file is not yet in the filesystem page cache.
3. With the cache on a warm start, when the cache data is already held in memory by the OS.

Keep the same JDK build, artifact, JVM configuration, CPU/RAM limits, and workload. Measure time from process start until the application is genuinely ready to serve work; separately measure warmup duration and the point at which latency/throughput stabilize.

Monitor additionally:

- **AOT:** use **-Xlog:aot** to verify whether the cache was loaded or skipped and why.
- **GC and safepoints:** use **-Xlog:gc*,safepoint** or JFR to observe GC times, pauses, CPU, and allocation rate.
- **Application:** measure readiness, percentile latency, throughput, CPU, heap, and resident memory.
- **Representativeness:** the training workload must cover startup paths and critical methods. A cache trained on an unrepresentative workload may yield minimal benefits or fail to reflect production behavior.

When selecting a GC, base the choice on latency requirements, throughput, heap size, and workload characteristics. JEP 516 removes an object cache compatibility limitation that previously prevented ZGC from using some AOT optimizations; it does not make one GC the best choice for every application. With G1, you can gain additional benefit from JEP 522 if your workload suffers from reference-update overhead. Measure each change separately to understand where improvements come from.

## 8. Misconceptions to Avoid

- **An AOT cache is not a native image.** The application still requires the JVM and still executes on the HotSpot runtime.
- **An AOT cache does not replace GC.** The GC still manages the heap throughout runtime.
- **An AOT cache is not a full application state snapshot.** Do not use it to store user sessions, transactions, or business data.
- **GC-neutral does not mean zero overhead.** Streaming objects requires CPU and object construction work; benefits come from compatibility and overlapping work with startup.
- **AOT does not guarantee every application starts faster by the same percentage.** Results depend on the number of classes loaded, cached objects, training workload, filesystem page cache, CPU, I/O, and JVM flags.
- **JEP 516 and JEP 522 are features already included in JDK 26.** You do not need to enable preview with **--enable-preview** to use these two improvements. **-XX** flags are HotSpot-specific options, not Java SE compatibility guarantees across all JVMs.

## Conclusion

GC affects AOT object caching because each collector can require different object and reference layouts in the heap. JDK 26's JEP 516 adds a GC-independent format for saving and loading objects, allowing HotSpot to use AOT object caching even with ZGC. This mechanism reduces repetitive startup work and aids warmup; GC and JIT continue operating normally afterward. JEP 522 separately improves G1 throughput by reducing synchronization on the card table. To verify real-world benefits, generate the cache using a representative workload, inspect logs, and measure startup, warmup, GC, and resource usage in the exact deployment environment.

## References

- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [The java Command – JDK 26, Ahead-of-Time Cache section](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Performance Improvements in JDK 26 – Inside.java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
