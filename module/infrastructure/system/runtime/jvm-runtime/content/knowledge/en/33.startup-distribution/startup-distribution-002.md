# Class Data Sharing and the Purpose of Sharing Pre-Prepared Metadata

## 1. What Problem Does Class Data Sharing Solve?

When a JVM starts up, it must load many JDK foundational classes and application classes. For each class, the JVM reads bytecode, creates runtime structures, performs required verification/linking steps, and prepares metadata so code can use that class.

The same sets of classes are often used across multiple Java processes on the same machine. If each process has to process and hold its own copy of the metadata, startup can take longer and processes can consume duplicated memory.

**Class Data Sharing (CDS)** allows the JVM to create an archive containing pre-prepared class data. At startup, the JVM can map the archive into the process address space and use shareable data regions. The operating system can share the corresponding physical memory pages across multiple processes, reducing repeated loading and storage.

CDS targets two primary benefits:

- **Reduced startup time:** part of class data processing is performed when creating the archive.
- **Reduced memory footprint across multiple JVMs:** archive regions can be mapped and shared via OS page cache/page mapping instead of each process keeping a full private copy.

AppCDS extends this mechanism to share application and dependency classes as well. Dynamic CDS archives further allow recording classes loaded during one run for reuse in subsequent runs.

CDS does not make all startup activities disappear. The application must still perform initialization, create runtime objects, open connections, load configuration, and execute required business work.

## 2. What Is Class Metadata?

When the JVM loads a class, it must represent various runtime information, such as:

- Class name, superclass, and interfaces.
- Fields, methods, access flags, and descriptors.
- Runtime constant pool and symbolic references.
- Information for verification and linking.
- Annotations, generic signatures, and related metadata.
- Internal structures for the JVM to execute bytecode, reflection, and method dispatch.

In HotSpot, most class metadata is managed in Metaspace. Specific internal layouts are implementation details and may vary by JDK.

A CDS archive stores a prepared representation of eligible classes. When the JVM uses the archive, it can map this data instead of rebuilding all class metadata from class files in every process.

### 2.1. Metadata Differs from Business Objects on the Heap

CDS should not be misunderstood as a snapshot of the entire application heap.

| Component | Example | How does CDS handle it? |
|---|---|---|
| Class metadata | Methods, fields, constant pool, class structure | Primary focus of CDS |
| Class loader information | Defining relationships and class sharing eligibility | Must match archive and runtime rules |
| Business objects | `Order`, `Customer`, cache entries | Not bulk-shared simply by enabling CDS |
| Static mutable state | Maps, counters, or singletons with mutable state | Does not become shared mutable state across JVMs |
| Certain archived heap objects | Special objects such as interned strings or class mirrors in supported configs | May be stored in a separate archive region; does not mean sharing all objects |

Some HotSpot versions support archived Java heap objects for specific data. This is a bounded capability and runtime-dependent; one must not infer that arbitrary business objects are automatically included in the archive.

### 2.2. Prepared Metadata Does Not Mean a Class Is Initialized

CDS can reduce the work needed to load and prepare class data. However, class initialization state must still follow JVM rules in the current process.

Static initializers with side effects must still execute when the class requires initialization in that process. For example, CDS cannot replace:

- Reading instance-specific configuration.
- Creating connection pools.
- Reading secrets or runtime data.
- Calling databases or remote services.
- Initializing per-tenant mutable caches.

This is why CDS can reduce class-loading work without automatically fixing slow application initialization.

## 3. How Is an Archive Used?

A CDS archive is a pre-built file read by the JVM at startup. In HotSpot, the archive typically contains data regions that can be mapped into the process address space. Suitable read-only regions can have multiple processes share the same physical pages.

~~~mermaid
flowchart TD
    A[JDK and application class files] --> B[Archive generation]
    B --> C[CDS archive]
    C --> D[JVM process A maps archive]
    C --> E[JVM process B maps archive]
    D --> F[Shared read-only pages]
    E --> F
    D --> G[Private runtime state of A]
    E --> H[Private runtime state of B]
~~~

This diagram illustrates the sharing principle. JVM processes A and B maintain private runtime states, yet can share certain memory pages of the archive. Data that must change per process is not turned into a shared mutable state region.

### 3.1. Memory Mapping and Copy-on-Write

When an archive is mapped, the OS manages mapping the file into the process address space. Shareable regions are mapped in a way that allows multiple processes to reference the same physical pages.

Some archive regions are read-only; regions requiring writes or relocation may be handled under different rules. If a page must change per process, memory mapping/copy-on-write can create a private copy instead of modifying shared content.

Consequently, memory-sharing benefits depend on:

- Whether the archive is mapped successfully.
- Which regions are shareable.
- Whether processes use the same compatible archive.
- How the OS and runtime support that mapping mechanism.
- How many processes concurrently use the archive.

Do not sum the RSS of multiple JVMs and conclude the entire archive was multiplied by the process count. RSS can count shared pages in each process; PSS or shared/private page analysis tools can offer a more accurate breakdown.

## 4. Built-in CDS and AppCDS

### 4.1. CDS for Foundational Classes

A JDK may provide a default archive containing data for commonly used foundational classes. On many modern HotSpot distributions, CDS is enabled automatically in an appropriate mode.

This lets Java applications share foundational class data without manually building an application archive.

### 4.2. AppCDS for Application Classes

Application Class-Data Sharing (AppCDS) extends the archive mechanism to classes from the application classpath/module path and certain supported class loaders.

AppCDS is useful when multiple instances launch the same application or the same dependency set. For example:

- Multiple replicas of a service in Kubernetes.
- Multiple worker JVMs running the same batch application.
- Multiple processes running the same framework library set.
- Frequent restarts in autoscaling environments.

If each instance has a different classpath or loads classes from different dynamic sources, archive reuse may be lower.

### 4.3. Static Archive and Dynamic Archive

There are two common ways to create an archive:

- **Static CDS/AppCDS archive:** pre-built via a dump process based on a class list and classpath/module path configuration.
- **Dynamic CDS archive:** generated from classes loaded during an application run, typically saved when the process exits normally.

Dynamic archives are commonly used alongside the JDK's base archive. Creation procedures and compatibility conditions depend on the JDK version.

## 5. Creating a Dynamic AppCDS Archive

On JDKs supporting dynamic archiving, you can instruct the JVM to save eligible classes upon application exit:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -jar app.jar
~~~

Run the application through a representative startup path, wait for important classes to load, and then terminate the process cleanly so the archive is written.

On subsequent runs, use the archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

This is a conceptual example. Check documentation for the JDK in use regarding dynamic archives, base archives, archive paths, and archive creation conditions. Some versions or packaging formats require additional flags or explicit classpaths.

### 5.1. Choosing the Archive Creation Run

The archive can only contain classes loaded and eligible for sharing during the archive creation run. Therefore:

- Run a startup path representative of production.
- Trigger commonly used features and modules if you want their classes recorded.
- Avoid running workloads with sensitive data or unintended side effects solely to generate an archive.
- Record the JDK build, classpath, module path, and flags used during creation.
- Verify the archive was created and used successfully on the next run.

If the training run exercises only a small branch, classes used on other branches may be absent from the archive. The application can still load those classes normally.

### 5.2. Archive Generation Is Not a Benchmark

The run used to generate the archive may incur overhead and does not represent production performance. Startup measurement must compare separate runs:

1. Baseline without AppCDS.
2. Run with the archive.
3. Same JDK, artifact, classpath, container limits, and workload.
4. Multiple repetitions to reduce cold filesystem cache effects or system noise.

## 6. Creating a Static AppCDS Archive with a Class List

A general workflow on JDKs supporting the class-list workflow:

### Step 1: Record the List of Loaded Classes

~~~bash
java -Xshare:off \
     -XX:DumpLoadedClassList=app.classlist \
     -jar app.jar
~~~

Run a representative startup path. The JVM writes the list of loaded classes to the class list file.

### Step 2: Create the Archive

~~~bash
java -Xshare:dump \
     -XX:SharedClassListFile=app.classlist \
     -XX:SharedArchiveFile=app-cds.jsa \
     -cp app.jar
~~~

### Step 3: Run the Application with the Archive

~~~bash
java -Xshare:on \
     -XX:SharedArchiveFile=app-cds.jsa \
     -cp app.jar \
     com.example.Main
~~~

The commands above illustrate the workflow pattern. Exact syntax, classpath, and how base and app archives combine can differ across JDKs/vendors. Check `java -X`, `java -XX:+PrintFlagsFinal`, or version-specific documentation before adding to a build pipeline.

### 6.1. Class Lists Have Limitations

A class list reflects classes loaded during the recording run. It does not automatically discover every code path that could execute in production. If class loaders or classpaths differ between archive creation and usage, some classes may not be shared.

An archive missing classes does not necessarily prevent the application from running; the JVM can usually load classes through the normal path if the classpath/runtime remains valid. However, CDS benefits will be lower than expected.

## 7. Archive Compatibility Conditions

A CDS archive is tied to the runtime and archive creation conditions. Do not copy archives arbitrarily across different environments.

Key factors:

- JDK vendor, version, build, and architecture.
- Base archive and dynamic archive created from compatible runtimes.
- Classpath/module path and entry order.
- Class loader identity and class loader type.
- JVM flags affecting archive or class layout.
- OS, CPU architecture, and specific runtime characteristics.

### 7.1. Different JDK Updates or Vendors

An archive created by one JDK build may not work with another build. Even within the same major version, a different update/vendor/build can render the archive incompatible.

The build pipeline should create the archive using the exact runtime image that will run the application. When upgrading the JDK, regenerate the archive and verify startup.

### 7.2. Classpath Changes

If dependencies are added, removed, changed in version, or reordered, sharing conditions may change. The JVM may reject the archive, use it only partially, or load remaining classes normally depending on the situation.

Do not use an old archive after changing the artifact without verification. An archive is a versioned build artifact and must be managed alongside the application image.

### 7.3. Custom Class Loaders

AppCDS can support some class loaders beyond the application loader under specific conditions, but not every custom loader is automatically compatible. The loader must comply with sharing mechanisms and the runtime must recognize valid class-loading conditions.

Frameworks/plugins using child-first loaders, loading classes over the network, or generating dynamic bytecode may limit shareability. Check CDS logs and JDK documentation for the class loader in use.

## 8. Choosing the CDS Mode at Startup

Common options in HotSpot:

| Flag | Meaning |
|---|---|
| `-Xshare:auto` | JVM automatically uses the archive if present and compatible; otherwise, it may proceed in unshared mode |
| `-Xshare:on` | Requires using CDS; JVM fails with an error if unable to enable under runtime conditions |
| `-Xshare:off` | Disables CDS |
| `-XX:SharedArchiveFile=path` | Specifies the archive file in supported configurations |
| `-XX:ArchiveClassesAtExit=path` | Requests writing a dynamic archive on normal application exit, on supported JDKs |

The `auto` mode is usually appropriate when the archive is an optional optimization and the application can still run if the archive cannot be used.

The `on` mode is suitable when you want to detect archive incompatibility early rather than silently running without CDS. Use it in testing/release validation before rollout.

## 9. Verifying Whether the JVM Uses CDS

Merely seeing an archive file does not prove the JVM used it. Verification from the runtime is required.

### 9.1. Enabling Unified Logging for CDS

On HotSpot supporting unified logging:

~~~bash
java -Xlog:cds=info -Xlog:class+path=info \
     -XX:SharedArchiveFile=app-cds.jsa \
     -jar app.jar
~~~

CDS logs can indicate how the archive was opened, mapped, verified, and used. Exact output depends on the JDK. If the archive is rejected, logs may provide reasons or compatibility clues.

For deeper investigation, you can raise the log level if the tag supports it:

~~~bash
java -Xlog:cds=debug -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

Do not leave trace/debug logging enabled permanently if unnecessary, as log volume can be large.

### 9.2. Inspecting Flags and VM Info

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

These commands help record the JDK build, command line, flags, and runtime details. Not every version prints the same level of CDS detail in `VM.info`.

### 9.3. Comparing Class Loading and Startup Markers

Combine:

- Startup markers for process, main, readiness, and first request.
- Class load logging or JFR class-loading events.
- CDS logs confirming whether the archive was mapped/used.
- Process memory and PSS/RSS.
- Multiple cold-start and warm-start benchmarks.

Compare only when workload, JDK, artifact, and environment are equivalent.

## 10. Startup Time Benefits

CDS can reduce part of class loading and linking/metadata preparation work for shared classes. The degree of improvement depends on the application.

Cases likely to benefit:

- Applications with many foundational classes and repeated dependencies.
- Multiple JVM processes using the same set of classes.
- Services that scale out or restart frequently.
- Startup significantly dominated by class loading.

Cases where benefits may be small:

- Startup mainly waits on databases or remote services.
- Application initialization and static initializers dominate total time.
- Classpath changes frequently or class loaders are incompatible.
- Small applications where class-loading time is already negligible.

CDS does not guarantee a fixed speedup percentage. Measure on the specific workload and JDK.

## 11. Memory Footprint Benefits

When multiple JVMs use the same archive, shareable regions help reduce duplicated metadata. Benefits are typically clearer when multiple processes run on one host using the same JDK/archive.

### 11.1. RSS, PSS, and Shared Pages

RSS (Resident Set Size) is the resident memory mapped into a process; its accounting may include shared pages in each process. If you sum the RSS of multiple JVMs, shared pages may be double-counted.

PSS (Proportional Set Size) allocates a share of each shared page to each process based on the number of sharing processes. PSS is usually more useful when estimating the total memory cost of multiple processes sharing an archive.

Use appropriate OS tools such as `smaps`/`smaps_rollup` on Linux or equivalent memory mapping tools to distinguish shared vs. private pages. Do not evaluate CDS using heap used alone.

### 11.2. CDS Does Not Automatically Shrink Application Heap

CDS primarily affects class metadata and related archive regions. Heap objects created by the application still need heap space; direct buffers, thread stacks, and native library memory still need separate budgets.

If the application has a memory leak in a static map or cache, CDS does not fix the reference chain retaining objects.

## 12. Components Not Eliminated by CDS

CDS does not automatically eliminate:

- Application object allocation.
- Static initializers and class initialization side effects.
- Database connections, HTTP clients, or TLS handshakes.
- Non-archived component scanning and dependency injection work.
- Runtime-generated proxies/bytecode absent from the archive.
- JIT compilation of hot methods.
- GC work caused by heap allocation and live set.
- Native memory from JNI/FFM or third-party libraries.

Archived classes can help reduce loading costs, but work requiring runtime data or process-specific state must still execute.

## 13. Why Archives May Go Unused or Yield Low Benefits

| Symptom | Possible cause | How to check |
|---|---|---|
| JVM reports archive incompatible | Different JDK build, base archive, OS/architecture, or flags | CDS log, `VM.version`, command line |
| Some classes are not shared | Different classpath, unsupported loader, or ineligible class | Class loading log, CDS log, class loader |
| Startup barely changes | Bottleneck is I/O, framework initialization, or remote dependency | Startup markers, JFR, class load timeline |
| RSS remains high | Heap, native memory, stacks, mappings, or page cache dominate | PSS/RSS, NMT, heap metrics, OS mappings |
| Archive is not created | Process did not exit cleanly, unwritable path, or JDK lacks flag support | Exit status, file permissions, JVM error/log |
| Archive works locally but not in container | Different image/runtime, different path/classpath, or permissions | Container JDK, command line, filesystem, and CDS log |

If `-Xshare:auto` is used, the JVM can continue running without the archive when conditions do not match. This preserves compatibility but can silently forfeit benefits without failing the app. In test pipelines, use strict CDS-required modes to catch issues early.

## 14. CDS in Build and Deploy Pipelines

Archives must be managed as build artifacts tied to the JDK and application build.

Suggested workflow:

1. Select the exact JDK vendor/version/build used in the runtime image.
2. Build the application artifact and lock the final classpath/module path.
3. Generate the class list or dynamic archive using a representative workload.
4. Store the archive alongside the application version and compatible runtime image.
5. Test startup with CDS confirmation enabled.
6. Verify CDS logs, class loading, and startup markers.
7. Benchmark startup, first request, steady state, and memory footprint.
8. When upgrading the JDK or changing dependencies, regenerate and verify the archive.
9. If the archive cannot be used, either fall back intentionally or fail the build per policy.

Do not generate an archive once and reuse it indefinitely across JDK/dependency upgrades. Archives must be regenerated and validated as part of the release.

### 14.1. Docker Image Example

Suppose a build pipeline generates an archive within the same JDK runtime image:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS cds-build
WORKDIR /app
COPY app.jar /app/app.jar
RUN java -XX:ArchiveClassesAtExit=/app/app-cds.jsa \
    -jar /app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=cds-build /app/app.jar /app/app.jar
COPY --from=cds-build /app/app-cds.jsa /app/app-cds.jsa
ENTRYPOINT ["java", "-XX:SharedArchiveFile=/app/app-cds.jsa", "-jar", "/app/app.jar"]
~~~

This illustrates the concept, not a verbatim Dockerfile for every app. The build command must run a safe startup path, may need an exit condition for clean termination, and base/dynamic archives must be compatible with the final runtime image. Never let a build step accidentally call production dependencies or create real side effects.

## 15. Measuring CDS Benefits Fairly

A minimal benchmark should measure:

| Metric | Meaning |
|---|---|
| Process start to readiness | Time until the instance can receive traffic |
| JVM/main startup | Time before and inside `main` |
| Class loading duration/count | Amount of class loading work |
| First request latency | Lazy init/JIT/cold cache cost after readiness |
| Startup CPU time | CPU capacity consumed during startup |
| RSS/PSS | Process footprint and memory sharing portion |
| Number of concurrent JVMs | Sharing benefit when multiple processes run concurrently |

Run multiple iterations:

1. Baseline with CDS disabled or recorded default configuration.
2. JDK base CDS archive.
3. AppCDS static or dynamic archive.
4. Identical workload, CPU/memory limits, and JDK.
5. Compare median and high percentiles of startup duration.
6. Check first request and steady state to detect relocated costs.

Distinguish cold filesystem cache from warm filesystem cache. The archive may already reside in page cache on subsequent runs; without controlling conditions, page cache gains can be mistaken for CDS gains.

## 16. Security and Archive Operations

A CDS archive contains prepared class data. It is not meant to store runtime secrets by design, yet it remains an internal artifact that can reveal information about application classes/dependencies.

Apply these principles:

- Generate archives only from trusted artifacts.
- Store archives in registries/artifact stores with appropriate access controls.
- Never use archives generated from untrusted class sources.
- Keep archive versions synchronized with JDK and application artifacts.
- Do not modify archives with unsupported tools.
- Verify read permissions and integrity during distribution.

If a dynamic archive is generated from a production run, evaluate representativeness and loaded class sources. Controlled build pipelines are generally easier to reproduce and audit.

## 17. Investigation Workflow When CDS Does Not Improve Startup

1. Confirm whether the goal is startup, memory footprint, or both.
2. Verify via CDS logging whether the JVM actually opens and uses the archive.
3. Check JDK build, archive version, classpath, and class loaders.
4. Compare counts of shared classes vs. normally loaded classes.
5. Use class load logs/JFR to determine if class loading is on the critical path.
6. Correlate application startup markers to find I/O, dependency initialization, and static initializers.
7. Measure RSS/PSS and shared/private mappings if memory is the goal.
8. Run benchmarks multiple times under identical container/host conditions.
9. Regenerate the archive after JDK or dependency changes.
10. Keep CDS only when measured benefits meet operational goals.

## 18. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| CDS shares the entire heap between JVMs | CDS mainly shares class data/metadata and certain special archived objects; business heaps remain private |
| Archived means classes are already initialized | Archives prepare class data; initialization and static side effects remain per-process |
| Enabling CDS makes every app start fast | Benefits depend on class loading's share of the critical path |
| AppCDS automatically contains every app class | Archives contain only eligible classes recorded under archive creation conditions |
| Dynamic archives do not require JDK compatibility | Archives depend on runtime/build and classpath/loader conditions |
| Two JVMs using an archive cut total RSS exactly in half | RSS may count shared pages multiple times; check PSS/shared mappings |
| CDS fixes heap leaks | CDS does not fix object graphs retained by static references, caches, or ThreadLocals |
| CDS eliminates JIT compilation | Hot methods may still require JIT compilation at runtime |
| No visible gain means CDS is broken | The bottleneck may lie in I/O, frameworks, connection pools, or remote dependencies |
| Archives built locally always work in containers | JDK, classpath, architecture, flags, and filesystem may differ |

## 19. Self-Check Questions

1. What is CDS and which two primary costs does it address?
2. How does class metadata differ from application objects on the heap?
3. Why does archived metadata not imply classes have been initialized?
4. How does memory mapping enable multiple JVMs to share physical pages?
5. How do RSS and PSS differ when evaluating CDS?
6. How does built-in CDS differ from AppCDS in scope of shared classes?
7. Distinguish static archives from dynamic archives.
8. Through what workflow is a dynamic AppCDS archive created and reused?
9. Why does a class list require a representative workload?
10. Which conditions can render an archive incompatible?
11. Which unified logging flags verify CDS?
12. Why does CDS not eliminate application initialization, JIT, and native memory?
13. How do you design a pipeline to build archives alongside the JDK/runtime image?
14. Design a benchmark distinguishing startup benefits from memory-sharing benefits.

## 20. Key Takeaways

Class Data Sharing stores pre-prepared class data in an archive so the JVM can map and reuse it, reducing part of class loading cost and sharing certain memory pages across processes. AppCDS extends the scope to application classes; static and dynamic archives have distinct creation workflows. Archives depend on JDK build, classpath/module path, class loaders, and runtime environment, so they must be regenerated when upgrading the JDK or changing dependencies. CDS does not share the entire heap, does not eliminate static initializers, and does not remove JIT or application initialization. Verify archives via CDS logging, correlate class loading and startup markers, and measure startup, first request, and RSS/PSS under comparable conditions before deciding to ship archives in your deployment pipeline.
