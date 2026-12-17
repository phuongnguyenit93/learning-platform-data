# AppCDS, Class Archiving, and Archive Compatibility Conditions

## 1. What Is AppCDS?

Application Class-Data Sharing (AppCDS) extends Class Data Sharing (CDS) so the JVM can store and reuse prepared data for application and dependency classes alongside JDK foundational classes.

At startup, the JVM normally must locate class files, read bytecode, verify structure, prepare metadata, and create runtime structures so classes can be used. If multiple Java processes run the same application, they often repeat part of this work.

AppCDS allows creating an archive of eligible classes. When another process starts with a compatible archive, the JVM can map the prepared class data into its address space and reuse shareable memory pages.

AppCDS targets two benefits:

- Reducing part of class loading and preparation cost during startup.
- Reducing duplicated metadata when multiple JVMs share one archive on the same host.

AppCDS is especially useful for services with multiple replicas, applications that frequently restart/scale out, or workloads where class loading accounts for a significant share of startup.

AppCDS does not store a snapshot of the entire application state. Business objects, connections, mutable caches, secrets, and static initializations with side effects must still be created or executed within each process's lifecycle.

## 2. What Does AppCDS Store?

When a class is loaded, the JVM needs information such as:

- Class name, superclass, interfaces, and access flags.
- Fields, methods, descriptors, and runtime constant pool.
- Metadata for verification, linking, and method dispatch.
- Annotation info, generic signatures, and related structures.
- Certain runtime structures created by the VM to represent the class.

In HotSpot, most class metadata is managed in Metaspace. AppCDS can store a prepared representation of eligible classes in an archive for the JVM to reuse.

### 2.1. An Archive Is Not a Heap Dump

| Component | Example | Is it shared via AppCDS? |
|---|---|---|
| Class metadata | Methods, fields, constant pool, class structure | Primary target |
| Application objects | `Order`, `Customer`, request DTOs | Not automatically shared |
| Mutable static state | Maps, counters, singletons changing per process | Does not become shared mutable state |
| Runtime configuration | Environment variables, secrets, endpoints | Still read per process |
| Certain archived heap objects | Special objects supported for archiving by the JDK | Bounded and version/configuration dependent |

Some HotSpot builds support archived Java heap objects for specific data. That does not mean AppCDS shares every object on the Java heap. When analyzing memory footprint, still measure heap, Metaspace, direct buffers, native memory, and the shared archive separately.

### 2.2. Archived Classes Are Not Automatically Initialized

An archive helps the JVM reuse class data, but class initialization state still obeys JVM rules in each process.

Example:

~~~java
public final class TenantRegistry {
    static final Map<String, Tenant> TENANTS = loadTenants();

    private static Map<String, Tenant> loadTenants() {
        // Reads configuration or runtime data for the current instance.
        return new ConcurrentHashMap<>();
    }
}
~~~

AppCDS does not store the result of calling `loadTenants()` to share a mutable map across multiple JVMs. The static initializer still executes according to the process's initialization rules.

## 3. Static Archives vs. Dynamic Archives

AppCDS is commonly implemented through two archive creation approaches:

| Archive type | How it is created | When appropriate |
|---|---|---|
| Static AppCDS archive | Record a class list, then run dump mode to build the archive | When you want an explicit, reproducible archive build step |
| Dynamic CDS archive | Run the application with an option to save eligible classes upon normal process exit | When you want to capture classes from a representative run without manually maintaining a class list |

Dynamic archives are typically built on top of a JDK base archive. Details of combining base and dynamic archives depend on the JDK. Use the exact runtime's syntax and store base archive metadata alongside the artifact.

## 4. Creating a Static AppCDS Archive Using a Class List

A common workflow involves three steps. The commands below illustrate HotSpot on an environment supporting the corresponding options.

### Step 1: Run the Application and Record the Class List

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar com.example.Main
~~~

The JVM runs the application and writes loaded class names into `app.classlist`. Run a representative startup path covering components the application typically uses.

### Step 2: Create the Archive from the Class List

~~~bash
java -Xshare:dump -XX:SharedClassListFile=app.classlist -XX:SharedArchiveFile=app-cds.jsa -cp app.jar
~~~

The JVM reads the class list and builds the archive. Classpath, JDK, and archive creation conditions must match the subsequent runtime environment.

### Step 3: Start the Application with the Archive

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

The `on` mode requires the JVM to use CDS. If the archive cannot be used under runtime conditions, startup can fail. This mode is useful in testing to detect incompatible archives.

Options, base archive chaining, and classpath handling can differ by JDK/vendor. Before putting commands into a pipeline, confirm syntax using documentation or help/flags of the exact Java executable.

### 4.1. Class Lists Reflect the Executed Workload

A class list records only classes loaded during the training run. If the run does not exercise a feature, classes used solely by that feature may be absent.

This does not necessarily break the application. If classes remain on the classpath/module path, the JVM can load them via the normal path when needed. However, those classes will not receive sharing benefits from the archive.

Therefore, the class list should be created using a representative workload:

- Initialize critical modules.
- Traverse common startup paths.
- Load expected providers or plugins.
- Avoid running tasks with unnecessary production side effects.

There is no need to force-load every possible class in the system if they are rarely used and complicate the archive.

## 5. Creating a Dynamic Archive

On JDKs supporting dynamic CDS archives, you can instruct the JVM to save eligible classes when the application exits normally:

~~~bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -jar app.jar
~~~

Run the application through a representative startup path, wait for required classes to load, then exit the process cleanly so the JVM writes the archive.

Subsequent runs can use the archive:

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -jar app.jar
~~~

Dynamic archives were introduced in JDK lines supporting JEP 350. Options and base archive referencing depend on the version. When using a custom JDK archive as the base, configure the proper order/path separator per OS and runtime instructions.

### 5.1. Dynamic Archives Require Clean Process Termination

`ArchiveClassesAtExit` requires the JVM to have the opportunity to write the archive upon exit. If the process is killed via SIGKILL, OOM killer, container runtime termination, or native crash, the archive may not be written.

Thus, dynamic archives should be built in a build/training environment with a controlled lifecycle rather than relying on an arbitrary production instance exiting cleanly.

### 5.2. Base Archive and Dynamic Archive

A dynamic archive usually depends on the base archive with which it was created. When deploying, ensure the runtime uses the matching base archive.

Do not simply copy a dynamic archive to a different JDK image and assume it will work. Record:

- JDK vendor/version/build.
- Base archive used.
- Application artifact and dependency versions.
- Classpath/module path.
- Flags and archive creation method.

## 6. Conditions for a Class to Be Shareable

Not every class can be placed into an archive. The JVM must ensure the class was loaded under compatible conditions and prepared data can be used safely.

Key factors:

1. The class was loaded during class-list recording or dynamic archive creation.
2. The class comes from a source and class loader compatible with the JDK's sharing mechanism.
3. Classpath/module path and dependency contents match when using the archive.
4. The archive is compatible with the JDK, base archive, and runtime environment.
5. The class does not depend on runtime conditions that invalidate sharing.

Some dynamically generated classes, runtime proxies, or classes from custom loaders may be ineligible. Do not assume every class loaded by a framework gets archived.

### 6.1. Application Class Loader

AppCDS supports sharing application classes loaded by the application class loader under conditions supported by the JDK.

Classes from JARs on the classpath are common candidates. However, successful archiving still depends on classpath, entry order, archive contents, and runtime.

### 6.2. Custom Class Loaders

Frameworks/plugins can create custom class loaders with parent-first or child-first policies, load bytecode from dynamic sources, or generate classes at runtime.

Some custom loaders can be supported under specific AppCDS mechanisms and conditions, but not every custom loader is automatically compatible. Check JDK documentation on custom loader sharing and CDS logs.

Factors to review:

- Class loader type and how classes are defined.
- Whether classes have stable bytecode sources or are runtime-generated.
- Whether loaders are constructed differently between training and production.
- Whether plugins have separate versions or classpaths.
- Whether classes are loaded over the network or from sources changing across runs.

If a loader is ineligible, the JVM can still load classes normally; AppCDS benefits for that class group will simply not apply.

### 6.3. Runtime-Generated Classes

Proxies, lambda implementations, bytecode enhancements, or framework-generated classes can depend on runtime state. Not all such classes can be archived or reused across runs.

Distinguish:

- Stable class files present in the artifact.
- Classes generated by annotation processing at build time.
- Classes dynamically generated during startup.
- Classes generated per request or per runtime data.

AppCDS is generally easier to apply to stable classes inside the artifact.

## 7. Archive Compatibility Conditions

An archive must be created and used within a compatible runtime context. Conditions to manage include:

| Factor | Why it matters |
|---|---|
| JDK vendor and build | Archive structure depends on implementation and runtime build |
| JDK update/version | Metadata layout or archive format may change |
| Base CDS archive | Dynamic archive may depend on a specific base archive |
| OS and CPU architecture | Archive may contain platform-dependent data |
| Classpath and entry order | Affects class origin and class identification checks |
| Module path | Affects module resolution and class loading |
| Class loader | Class identity includes the defining loader |
| JVM flags | Certain flags change layout or sharing conditions |
| Agent/instrumentation | May alter class loading, bytecode, or archive eligibility |

### 7.1. JDK Vendor/Build Must Be Controlled

An archive created with one JDK build may not work with another build. Sharing the same major version does not guarantee archive compatibility.

For instance, an archive created with JDK 21 vendor A should not be assumed usable as-is on JDK 21 vendor B or a different build. When upgrading the JDK, switching vendors, or changing the runtime image, regenerate and test the archive.

### 7.2. Classpath Must Match

With AppCDS, the classpath at archive creation and the classpath at runtime must satisfy JDK compatibility rules. Entry order, paths, JAR contents, and dependency versions can affect archive usage.

Changes likely to invalidate or degrade an archive:

- Adding or removing JARs.
- Changing dependency versions.
- Reordering classpath entries.
- Replacing a JAR while keeping the same filename.
- Changing artifact paths or packaging layout.
- Changing nested JAR loaders or launchers.

Do not reuse an old archive after changing dependencies without verifying via logs. In pipelines, archives should be versioned alongside the application artifact.

### 7.3. Module Path and Module Configuration

Applications using the module path must create and use archives with matching module configurations. Module resolution, module path, and runtime image must stay consistent.

If changing modules, adding modules, or replacing the runtime image with `jlink`, regenerate the archive within the exact runtime image to be deployed.

### 7.4. Agents and Instrumentation

Java agents can instrument classes at load time or transform bytecode. This can affect class sharing or cause classes to no longer match the archive.

When using APM agents, coverage agents, profiler agents, or framework instrumentation:

- Check agent startup order.
- Verify CDS logs with the agent enabled.
- Compare startup with and without the agent.
- Review compatibility guidance for the agent and JDK.
- Do not assume an archive built without an agent yields the same behavior when running in production with the agent.

## 8. Choosing the Archive Usage Mode

Common options in HotSpot:

| Option | Meaning |
|---|---|
| `-Xshare:auto` | Automatically uses the archive if available and compatible; may continue without it if unsuitable |
| `-Xshare:on` | Requires sharing enabled; useful for surfacing compatibility errors in testing |
| `-Xshare:off` | Disables class data sharing |
| `-XX:SharedArchiveFile=path` | Specifies the archive file per JDK syntax |
| `-XX:ArchiveClassesAtExit=path` | Creates a dynamic archive upon normal JVM exit, on supported JDKs |
| `-XX:DumpLoadedClassList=path` | Writes the list of loaded classes |
| `-XX:SharedClassListFile=path` | Uses a class list during archive dump |

In development/CI, using `on` mode makes archive errors explicit. In environments where CDS is only an optional optimization, `auto` may be preferred if falling back without the archive is acceptable.

If performance SLAs depend on AppCDS, do not silently accept fallbacks. Check logs and set release criteria confirming the archive was used.

## 9. Verifying That the Archive Is Used

Having the archive file on the filesystem is not enough proof that the JVM mapped and used it.

### 9.1. Unified Logging

On HotSpot supporting unified logging:

~~~bash
java -Xlog:cds=info,class+path=info -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Logs can show how the archive was opened, checked, mapped, and used. For deeper diagnostics:

~~~bash
java -Xlog:cds=debug -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Tag names and log details depend on the JDK. Do not leave debug/trace enabled long-term if log volume affects startup or produces excessive data.

### 9.2. Class Loading Logs

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Class loading logs help cross-check which classes are loaded from the archive versus the normal path based on info provided by the JDK.

### 9.3. Inspecting Runtime and Command Line

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Record the JDK build, flags, and command line of the target process. `VM.info` contents can vary across versions and vendors; CDS logs remain the more direct evidence of archive loading.

## 10. Managing Archives in Build and Deployment

An AppCDS archive should be treated as a build artifact tied to:

- The JDK runtime image.
- The application JAR or image digest.
- Dependency versions.
- Classpath/module path.
- Flags and archive creation procedure.

Suggested pipeline:

1. Select the final JDK runtime image.
2. Build the application and lock dependency versions.
3. Run a representative training workload or static class-list workflow.
4. Build the archive in the matching JDK/OS/architecture environment.
5. Run smoke tests with the archive in sharing-required mode.
6. Confirm CDS logs show the archive is used.
7. Benchmark startup and memory footprint.
8. Package the archive with the application artifact.
9. Regenerate the archive whenever the JDK or dependencies change.
10. Define explicit fallback behavior if the archive cannot be used.

### 10.1. Multi-Stage Docker Example

The example below illustrates creating a dynamic archive in a build stage:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS archive-build
WORKDIR /app
COPY app.jar /app/app.jar

# Run a training path designed to terminate normally.
RUN java -XX:ArchiveClassesAtExit=/app/app-cds.jsa -jar /app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=archive-build /app/app.jar /app/app.jar
COPY --from=archive-build /app/app-cds.jsa /app/app-cds.jsa
ENTRYPOINT ["java", "-Xshare:auto", "-XX:SharedArchiveFile=/app/app-cds.jsa", "-jar", "/app/app.jar"]
~~~

This is an illustrative structure, not a verbatim Dockerfile for every service. The build step requires a safe training mode that exits cleanly; if the app runs an infinite server, an appropriate entry point or profile is needed to train and exit. The archive must be compatible with the final JDK runtime image.

Never let the training step accidentally call production databases, send real emails, or create business data. Use mock dependencies or an isolated build environment when needed.

### 10.2. Layer Caching and Archives

If the archive is built during a Docker build, order dependency copy and application artifact steps sensibly to leverage build cache. However, when the classpath or JDK changes, the archive must be rebuilt.

Do not retain an old archive merely for higher cache hits if dependencies changed. Correctness and runtime compatibility outweigh reusing an invalid archive.

## 11. Measuring AppCDS Effectiveness

Evaluate AppCDS using both startup and memory footprint. Key metrics:

| Metric | Meaning |
|---|---|
| Process start to readiness | Time until the instance is ready to accept traffic |
| Class loading duration | Portion of time spent in class loading |
| Number of archived classes | Coverage achieved by the training workload |
| CDS hit/share information | Extent to which the archive is actually used per logs/runtime |
| RSS | Resident memory of each process; shared pages may be double-counted |
| PSS | Proportional allocation of shared pages across processes |
| Private dirty memory | Mutable private memory portion |
| First-request latency | Detects lazy initialization cost shifted to the first request |

### 11.1. RSS and PSS

RSS counts resident pages mapped into a process, including some shared pages. When summing the RSS of multiple JVMs, shared archive pages may be counted multiple times.

PSS apportions a fraction of each shared page to each process according to the sharing process count. On Linux, inspect `smaps` or `smaps_rollup` to analyze shared/private memory.

Do not conclude AppCDS brings no benefit solely because per-JVM RSS did not drop noticeably. Inspect PSS, shared clean pages, and total memory across the group of processes.

### 11.2. Controlled Benchmarks

Compare configurations:

1. JDK default CDS.
2. AppCDS static archive.
3. AppCDS dynamic archive.
4. With/without agents if production runs agents.

Keep constant:

- JDK vendor/build.
- Application artifact and dependencies.
- CPU/memory limits.
- Classpath/module path.
- Environment and startup profile.
- Cold/warm filesystem cache conditions.

Run multiple iterations and compare median alongside p95/p99 startup. Also measure first request and steady state to avoid merely shifting cost from startup to runtime.

## 12. Why Can an Archive Be Rejected?

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Archive incompatible | Different JDK build, architecture, or base archive | `VM.version`, CDS log, runtime image |
| Classpath mismatch | Added/removed/reordered JARs or changed dependency contents | Command line, classpath, and build manifest |
| Some classes not shared | Ineligible class, missed in training, or unsupported custom loader | CDS log, class loading log, loader behavior |
| Dynamic archive not written | Process did not exit cleanly, lacked write permissions, or disk full | Exit status, filesystem permissions, JVM log |
| Works locally, ignored in container | Different JDK image, wrong path, unreadable file, or different architecture | Container image, archive path, UID/GID, CDS log |
| AppCDS does not improve startup | Bottleneck is I/O, framework initialization, remote dependency, or JIT | Startup markers, JFR, class load timeline |
| RSS does not drop | Heap/native memory dominates or shared pages are double-counted | PSS, `smaps`, NMT, heap/direct buffer metrics |

In `auto` mode, the JVM can fall back to running without the archive. Thus, the app still starts, but optimization benefits vanish. CI should have a dedicated check confirming the archive is used when required for release.

## 13. Security and Archive Lifecycle

An archive contains prepared class data and application structural metadata. It should not be treated as a secret store, yet it remains an internal artifact capable of revealing classes/dependencies and application architecture.

Best practices:

- Build archives only from trusted artifacts and class loaders.
- Distribute archives via access-controlled artifact registries.
- Synchronize archive versions with JDK and application builds.
- Verify integrity and read permissions inside containers.
- Do not modify archive files with unsupported tools.
- Do not share archives across environments with different JDKs or dependencies without verification.
- Purge old archives per artifact retention policies.

## 14. Investigation Workflow When AppCDS Does Not Behave as Expected

1. Verify the target process, JDK vendor/version/build, and command line.
2. Confirm the archive file exists, is readable, and uses the right path.
3. Enable CDS logging to see whether the archive is opened, mapped, or rejected.
4. Compare the JDK/base archive between creation and runtime.
5. Check classpath/module path, JAR ordering, and dependency checksums.
6. Check agents, custom class loaders, and dynamically generated classes.
7. Confirm training classes were loaded during the representative workload.
8. Use class load logs/JFR to examine remaining class loading.
9. Measure PSS/shared pages if memory footprint is the target.
10. Regenerate the archive in the final runtime image and run smoke tests.
11. Benchmark multiple times under identical container limits.
12. Retain AppCDS configuration only when measurable gains and clear fallback exist.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| AppCDS saves the entire application heap | AppCDS primarily archives class data; business objects remain separate runtime state |
| Archived classes have already executed static initializers | Initialization still follows per-process rules |
| Every application class gets archived | Only eligible classes recorded under archive creation conditions |
| A class list contains every possible usable class | It reflects only classes loaded during the training run |
| An archive created on one JDK works on any JDK of the same major version | Archives depend on vendor/build, base archive, and environment |
| Keeping the same JAR filenames ensures classpath compatibility | Dependency contents, order, and paths can also matter |
| Custom class loaders are always supported by AppCDS | Specific loader/runtime conditions must be satisfied |
| Dynamic archives are still written on SIGKILL | The JVM needs the chance to run archive creation on normal exit |
| `-Xshare:auto` proves the archive was used | Auto can fall back; inspect CDS logs |
| Unchanged RSS means AppCDS is not sharing | Shared pages can be counted in each process's RSS; inspect PSS |
| AppCDS eliminates JIT and application initialization | JIT, object allocation, I/O, and business bootstrap still occur |

## 16. Self-Check Questions

1. In what way does AppCDS extend CDS?
2. Distinguish class metadata from application heap objects.
3. Why does archiving class data not mean classes are initialized?
4. How are static AppCDS archives and dynamic archives created differently?
5. What does a class list reflect, and what are its limitations?
6. Why do dynamic archives require clean process termination?
7. Which conditions determine whether a class is eligible for sharing?
8. How do classpath, module path, and class loaders affect archive compatibility?
9. Why must archives be regenerated when upgrading the JDK or changing dependencies?
10. How does `-Xshare:auto` differ from `-Xshare:on` in compatibility testing?
11. How do you use CDS logging to verify an archive?
12. Why do RSS and PSS yield different results when multiple JVMs share an archive?
13. How do you design a safe pipeline to build AppCDS archives in Docker?
14. Design a benchmark proving startup and memory footprint benefits.

## 17. Key Takeaways

AppCDS extends CDS to store and reuse class data of eligible application/dependency classes. Archives can be generated via a static class-list workflow or as a dynamic archive from a representative run. Sharing depends on JDK build, base archive, classpath/module path, class loaders, agents, and deployment environment. Class lists do not cover unloaded classes; dynamic archives require normal JVM exit. Archives do not share the full heap and do not replace class initialization, JIT, or application bootstrap. Manage archives alongside the JDK and application artifact, verify via CDS logs, validate compatibility in CI, measure startup with RSS/PSS, and regenerate archives after every significant runtime/dependency change.
