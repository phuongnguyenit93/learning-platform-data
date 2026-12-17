# Decomposing JVM Startup Time, Class Loading, and Application Initialization

## 1. JVM Startup Is Not a Single Operation

When a Java service starts running, there are multiple sequential and sometimes overlapping phases: the OS creates the process, the launcher parses arguments, the JVM initializes the runtime, class loaders load classes, the linker verifies and links classes, class initialization runs static initializers, and then the application initializes frameworks, pools, caches, and dependencies before reporting readiness to receive traffic.

If you only measure from running the Java command until seeing the “Started” log, you have a total number without knowing where the time is spent. To improve startup, you need to break it down into meaningful milestones and identify the exact type of work consuming time.

This lesson focuses on three parts:

1. **JVM startup:** from process launch until the VM is ready to execute Java code.
2. **Class loading and initialization:** class loading, linking, resolution, and initialization.
3. **Application initialization:** frameworks, dependencies, connections, caches, background tasks, and readiness.

These phases directly impact deploy/scale-out time, incident recovery capability, rollout duration, and first-request latency. The `RUNTIME_JVM_RUNTIME` module also requires knowing how to read JFR, GC logs, thread dumps, and heap dumps; those tools help identify which runtime parts are consuming time during startup.

## 2. Distinguishing Time Milestones

Before optimizing, agree on the definitions of the milestones:

| Milestone | Meaning |
|---|---|
| T0 – process start | OS/container starts creating the process |
| T1 – JVM ready | The VM has initialized enough to run the Java application entry point |
| T2 – main entered | The main thread begins executing the `main` method |
| T3 – application initialized | Essential application components have initialized |
| T4 – readiness true | The application can receive traffic according to readiness criteria |
| T5 – first request complete | The first request completes |
| T6 – steady state | The workload reaches stable operating state after warm-up, if any |

Commonly tracked intervals:

- JVM startup: T1 − T0.
- Time before main: T2 − T0 or T2 − T1 depending on measurement definition.
- Application initialization: T4 − T2.
- First-request latency: T5 − start time of the first request.
- Time to steady state: T6 − T0.

Not every application can directly measure every milestone. Record timestamps at appropriate lifecycle callbacks or log markers, using a monotonic clock such as `System.nanoTime()` to compute durations within the same process. Wall-clock timestamps are useful for correlating across systems, but may be adjusted by time synchronization.

### 2.1. Do Not Mechanically Sum Durations of Parallel Activities

Some class loading, JIT compilation, thread startup, and dependency initialization can occur concurrently. The sum of individual activity durations may exceed wall-clock startup. Therefore, do not add up all event durations and treat that as startup time.

Distinguish between:

- **Wall-clock duration:** actual elapsed time from start milestone to end milestone.
- **CPU time:** total CPU time consumed by a thread or process.
- **Wait/block duration:** time spent waiting on I/O, locks, scheduler, dependencies, or resources.
- **Critical path:** the chain of work that, if delayed, also delays readiness.

Optimizing the critical path usually yields clearer startup improvements than merely reducing the total number of loaded classes.

## 3. Phases from Process Launch to Application Readiness

~~~mermaid
flowchart TD
    A[OS/container creates process] --> B[Java launcher reads arguments and locates runtime]
    B --> C[JVM initializes native runtime]
    C --> D[Bootstrap and system class loading]
    D --> E[Load main class and run required static initialization]
    E --> F[Main method and application bootstrap]
    F --> G[Framework scan and build dependency graph]
    G --> H[Initialize resources and background components]
    H --> I[Readiness true]
    I --> J[First request]
    J --> K[Warm-up and steady state]
~~~

The diagram illustrates a general flow. Actual details depend on the launcher, JDK, framework, module system, eager/lazy configuration, and how the application reports readiness.

### 3.1. OS and Container Process Creation

Before the JVM runs, the OS/container runtime must:

- Create the process and set up PID/namespaces.
- Prepare environment variables, working directory, and file descriptors.
- Apply cgroup limits, mounts, network namespace, and security policies.
- Locate the appropriate executable or runtime image.
- Load the executable and required native libraries.

Time spent in this phase does not belong to Java class loading. If a container takes a long time to pull an image, mount volumes, or initialize networking, optimizing the classpath will not solve that bottleneck.

### 3.2. Java Launcher and VM Creation

The launcher receives arguments such as classpath/module path, system properties, JVM flags, and main class/JAR. It then initializes the JVM via the appropriate runtime library.

Influencing factors:

- Number and size of native libraries to load.
- Heap, GC, JIT, stack, and logging configurations.
- Number of configured agents or instrumentation.
- Whether a CDS archive is used and compatible.
- CPU architecture, OS, and runtime image.

Heavy flags or agent instrumentation can increase startup time. Do not add profiling flags in production startup without measuring overhead.

### 3.3. Runtime Initialization and Bootstrap Class Loaders

The JVM prepares runtime structures, initializes internal threads, and loads required foundational classes. The bootstrap class loader provides core classes; the platform class loader and application class loader handle subsequent scopes via delegation.

Not every class in the JDK or application is loaded immediately when the VM starts. Many classes are only loaded when referenced by code or required by a framework.

## 4. Class Loading, Linking, and Initialization Are Three Different Things

This is an important distinction when reading startup logs and analyzing timing.

| Phase | What happens | Example issues |
|---|---|---|
| Loading | Locate bytecode and create Class representation in the JVM | Slow JAR scanning, class loader taking long to find resources |
| Linking | Verification, preparation, and on-demand resolution | Invalid bytecode, missing dependencies, symbolic references needing resolution |
| Initialization | Execute static field initializers and class static initializers | Static block calling DB, reading files, or creating large objects |

### 4.1. Loading

The class loader locates the binary representation of a class, reads the class file or obtains bytecode from another source, and asks the JVM to create the class metadata and corresponding `Class` object.

Bytecode sources can be:

- Directories on the classpath/module path.
- JAR or ZIP archives.
- Modules in the runtime image.
- Custom class loaders loading from network, plugins, or generated bytecode.

Class loading can be slow due to many JARs, large archives, slow filesystems, nested JARs, classpath scanning, or custom class loaders performing unnecessary I/O.

### 4.2. Delegation and Class Loader Identity

The standard JDK class loader model includes:

- **Bootstrap class loader:** loads core foundational classes.
- **Platform class loader:** loads platform/module classes provided by the JDK.
- **Application class loader:** loads classes from the application classpath or module path as configured.
- **Custom class loader:** frameworks/plugins/containers may use their own loaders.

Delegation is usually parent-first in standard loaders, though custom loaders may use child-first or other policies.

A class identity in the JVM is not just its fully qualified name. It is the pair **binary class name + defining class loader**. Two classes with the same name defined by two different loaders are two distinct types.

Therefore, the number of class loaders, plugins, and application contexts can affect how many classes must be loaded and how much metadata is retained.

### 4.3. Linking

Linking consists of three activities:

1. **Verification:** checks whether the structure and bytecode are valid according to JVM rules.
2. **Preparation:** allocates storage for static fields and sets initial default values.
3. **Resolution:** converts symbolic references in the constant pool into concrete runtime references.

Resolution can be performed lazily when a reference is used, rather than all at once when the class is loaded. Thus, linking errors may appear at startup or only along a code path invoked later.

Example errors:

- `NoClassDefFoundError` when the JVM needs a class that the runtime cannot find or define.
- `UnsupportedClassVersionError` when a class file was compiled with an incompatible version.
- `NoSuchMethodError` or `NoSuchFieldError` when a runtime dependency does not match the compile-time API.

### 4.4. Initialization

Initialization executes the class's static field initializers and static blocks. The JVM ensures a class is initialized under synchronization rules before being used at points requiring initialization.

Example:

~~~java
public final class PricingRules {
    static final Map<String, BigDecimal> RULES;

    static {
        RULES = loadRulesFromDisk();
    }

    private static Map<String, BigDecimal> loadRulesFromDisk() {
        // May read a file, parse data, or create objects.
        return Map.of("STANDARD", new BigDecimal("1.00"));
    }
}
~~~

If a static initializer reads a large file, calls a remote service, or waits on a lock, class initialization time can stretch out. If the initializer fails, the JVM may throw `ExceptionInInitializerError`; subsequent uses may encounter `NoClassDefFoundError` because class initialization failed.

Avoid placing network calls, database connections, or unbounded work inside static initializers if the application needs control over timeouts, retries, readiness, and shutdown.

## 5. Why Can Class Loading Slow Down Startup?

### 5.1. Too Many Classes or a Large Classpath

Frameworks may scan packages, annotations, service providers, reflection metadata, and resources across many JARs. A large dependency graph increases the number of loaded classes, generated metadata, and checks.

A classpath containing duplicate libraries or large archives can also make resource lookup time-consuming.

### 5.2. Component Scanning and Reflection

Dependency injection frameworks often:

- Scan classpaths/packages.
- Read annotations and generic metadata.
- Build bean/component definitions.
- Resolve constructors and dependency graphs.
- Generate proxies or synthetic classes.
- Perform post-processing and callbacks.

These steps can both load classes and instantiate objects. When seeing slow startup, distinguish metadata scanning time from instance creation or initializer execution time.

### 5.3. ServiceLoader and Provider Discovery

Service provider discovery can read descriptors from multiple JARs and load implementations. If a library has many providers or a custom provider performs heavy initialization, startup time can increase.

Register only genuinely needed providers and avoid heavy side effects in provider static initializers.

### 5.4. Custom Class Loaders and Plugins

Plugin architectures can create multiple class loaders, each with its own class scope. If plugins scan broadly or load modules remotely, startup time grows. Measure per plugin and check caching/resource reuse.

When a plugin is unloaded/reloaded, the old class loader must become unreachable so its metadata can be freed. This also relates to Metaspace and memory leaks.

## 6. Why Can Application Initialization Be Slow?

After `main` begins, an application may perform many tasks before reporting readiness:

- Loading configuration and secrets.
- Initializing the dependency injection container.
- Opening database connection pools.
- Creating HTTP clients and TLS contexts.
- Reading schemas, migrations, or metadata.
- Preloading initial caches.
- Initializing schedulers, executors, and consumers.
- Registering listeners, routes, and endpoints.
- Running warm-up queries or compiling templates.
- Checking connectivity to dependencies.

A task might be reasonable but placed in the wrong lifecycle phase. For example, preloading the entire cache before readiness prolongs startup; moving it to background warm-up can reduce time-to-ready, provided requests are prevented from reading unready data.

### 6.1. Eager Initialization

Eager initialization creates objects or connections immediately during startup.

Advantages:

- Detects configuration/dependency errors before receiving traffic.
- First request incurs less initialization cost.
- Critical resources are ready when readiness turns true.

Disadvantages:

- Increases startup time.
- May create many resources even if the workload does not use them.
- One slow dependency can block overall readiness.

### 6.2. Lazy Initialization

Lazy initialization defers initialization until first use.

Advantages:

- Reduces work on the startup critical path.
- Avoids creating resources for unused features.
- Can reduce scale-out time in some workloads.

Disadvantages:

- First request may be slow.
- Configuration/dependency errors may surface late once traffic arrives.
- Multiple concurrent requests may contend to initialize the same component.

Lazy initialization does not eliminate cost; it shifts cost to another point in time. Measure both startup time and first-use latency.

## 7. Readiness Does Not Mean the JVM Has Entered Main

In a service environment, a live process does not mean the application is ready to receive traffic.

Readiness criteria may require:

- The HTTP server has bound its port.
- Critical routes and middleware are registered.
- Required configuration and secrets are loaded.
- Connection pools have created the minimum number of connections.
- Mandatory dependencies have been checked.
- Required caches or metadata are ready.

Do not wait for all non-essential background tasks to finish before enabling readiness. Conversely, do not enable readiness too early if requests could hit uninitialized components.

Distinguish:

- **Liveness:** is the process/application still alive and should it be kept or restarted?
- **Readiness:** can the instance receive traffic right now?
- **Startup probe:** allows the application an extended startup window before liveness/readiness are evaluated per configuration.

In Kubernetes, probes are configured at the container/pod level; endpoint design must accurately reflect application state and avoid making probes overly dependent on non-essential downstreams.

## 8. Measuring Startup with In-Application Milestones

You can record milestones using a simple helper backed by a monotonic clock:

~~~java
public final class StartupClock {
    private static final long START = System.nanoTime();

    private StartupClock() {}

    public static void mark(String name) {
        long elapsedNanos = System.nanoTime() - START;
        System.out.printf("startup.%s elapsedMs=%.3f%n",
                name, elapsedNanos / 1_000_000.0);
    }
}
~~~

Invoke at milestones:

~~~java
public static void main(String[] args) {
    StartupClock.mark("main-entered");
    loadConfiguration();
    StartupClock.mark("configuration-loaded");
    initializeDependencies();
    StartupClock.mark("dependencies-ready");
    startHttpServer();
    StartupClock.mark("server-started");
    StartupClock.mark("readiness-enabled");
}
~~~

This is an illustrative example; in real applications, use structured logging or metrics and attach instance/deployment identity. Never log secrets or sensitive data in markers.

### 8.1. Use Spans/Timelines Instead of Only Total Logs

If tracing or startup instrumentation is available, create spans for major steps:

- Load configuration.
- Scan components.
- Initialize database pool.
- Warm cache.
- Start listener.
- Publish readiness.

Each span should include duration and outcome, but avoid creating thousands of tiny spans if they add overhead or hurt readability.

### 8.2. Record Consistent Timestamps

To compare across processes and platforms:

- Record wall-clock timestamps with timezone for log correlation.
- Use a monotonic clock to measure durations within the same process.
- Record deployment/version, container ID, and JVM PID.
- Do not mix timestamps from different machines without accounting for clock skew.

## 9. Using Unified Logging to Observe Class Loading

HotSpot supports unified logging with class tags. Example:

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -jar app.jar
~~~

This log records class loading alongside time/uptime and tag details. It helps:

- Identify which classes are loaded.
- Find the associated source or class loader per the log format.
- Compare class loading between two application versions.
- Spot packages/libraries loaded heavily during startup.

You can increase verbosity if needed, but overly detailed logging can generate large volumes of data and affect startup. Enable it only during investigation windows.

### 9.1. Observing Class Initialization

On HotSpot supporting unified logging, you can enable the initialization tag:

~~~bash
java -Xlog:class+init=info -jar app.jar
~~~

Logs help reveal when class initialization occurs. Not every detail of application bootstrap is represented in class init logs; static initializers are only one part of startup.

### 9.2. Analyzing Class Load Logs

When comparing two startups:

1. Use the same JDK, flags, and environment.
2. Record process start and readiness times.
3. Filter loaded classes by package or class loader.
4. Identify class groups appearing in high volume or loaded late.
5. Correlate with component scanning, ServiceLoader, reflection, and plugin startup.
6. Optimize only groups tied to the critical path.

A high class-load count alone does not prove poor startup. Certain classes must be loaded; what matters is their cost and ordering.

## 10. Using Java Flight Recorder During Startup

JFR records runtime events along a timeline. A short recording from startup can show class loading, compilation, thread activity, allocation, file I/O, and other JVM activities.

Example:

~~~bash
java -XX:StartFlightRecording=name=startup,settings=profile,filename=startup.jfr,dumponexit=true -jar app.jar
~~~

Or against a running JVM:

~~~bash
jcmd 18420 JFR.start name=startup settings=profile duration=120s filename=startup.jfr
~~~

When analyzing:

- Check when the recording started relative to process launch.
- Inspect `ClassLoad`/`ClassDefine` events and class loader statistics if present.
- Inspect JIT Compilation and execution samples.
- Check file I/O or socket events with long durations.
- Check which threads are running, parked, or waiting on locks.
- Correlate GC events and allocations during the startup phase.
- Align events with application startup markers.

JFR started via a JVM option does not necessarily capture every activity before the VM completes its necessary initialization. If you need to measure prior to VM creation completing, combine process supervisor timestamps, OS metrics, and application markers.

### 10.1. JFR Does Not Replace Class Load Logging

JFR provides a timeline and rich runtime events; unified logging can provide detailed class load/init records by tag. Use both sources complementarily:

- Class logs to see which classes are loaded/initialized.
- JFR to see runtime activity, CPU samples, I/O, and compilation in the same window.
- Application markers to identify which component is initializing.

## 11. JIT Compilation and Startup Warm-Up

The JVM typically uses an interpreter and tiered compilation to balance startup time against steady-state performance. Hot methods can be compiled through higher optimization tiers after the runtime collects profiles.

Consequences:

- Fast startup does not necessarily mean immediate peak throughput.
- The first request may incur class loading, lazy initialization, and JIT compilation costs.
- Warm-up traffic can cause latency to fluctuate before stabilizing.
- Some applications proactively warm up critical endpoints or methods before readiness.

### 11.1. Targeted Warm-Up

Warm-up should:

- Represent critical code paths.
- Use safe data without causing business side effects.
- Have bounded time and invocation counts.
- Avoid generating load exceeding CPU quotas.
- Measure impact on readiness and resources.

Do not send a huge flood of synthetic requests in production to force JIT compilation without evaluating the impact on databases, caches, downstreams, and CPU.

### 11.2. Do Not Tune JIT Arbitrarily via Flags

Flags altering compilation tiers or compiler policies may improve startup for one workload while degrading steady-state throughput/latency. Before changing anything:

1. Record startup and steady-state baselines.
2. Identify relevant compilation events or methods.
3. Change one flag at a time.
4. Benchmark under the same workload and CPU/memory limits.
5. Compare startup, first-request, and steady-state metrics.

## 12. Class Data Sharing (CDS) and AppCDS

CDS allows the JVM to use an archive containing preprocessed class data to reduce part of class loading cost and footprint. AppCDS extends this mechanism to application classes in supported configurations.

### 12.1. Default CDS

Many JDK distributions provide a CDS archive for foundational classes. HotSpot can use this archive according to default runtime configuration.

Common options:

| Flag | Meaning |
|---|---|
| `-Xshare:auto` | JVM automatically decides to use the archive if suitable |
| `-Xshare:on` | Requires using a CDS archive; fails if it cannot be used under runtime conditions |
| `-Xshare:off` | Disables CDS |
| `-XX:SharedArchiveFile` | Specifies the archive file as supported by the JDK |

Not every archive is compatible with every JDK build, OS, architecture, or packaging format. Generate and use archives with a compatible runtime.

### 12.2. AppCDS and Application Archives

A general workflow runs the application in a training/class-list recording pass, generates the archive, and then uses that archive on subsequent startups. Exact syntax depends on the JDK; common mechanisms include class lists, `-Xshare:dump`, and `-XX:ArchiveClassesAtExit`.

Illustrative example on a JDK supporting dynamic archives:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -cp app.jar com.example.Main
~~~

Subsequent runs can use the archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

This is a conceptual example; check documentation and syntax for your specific JDK. Archives depend on classpath/module path, runtime build, and creation conditions. If application dependencies change frequently, include archive regeneration in the build/release pipeline.

### 12.3. CDS Does Not Solve Application Initialization

CDS can reduce part of class data loading/initialization cost, but it does not automatically:

- Open database connections.
- Build the dependency injection container's object graph.
- Populate business caches.
- Run static initializers with side effects.
- Wait on remote services.
- Warm up business methods.

Therefore, CDS is helpful when class loading is a significant part of startup; it does not replace optimizing application bootstrap.

## 13. Optimizing Startup According to the Actual Bottleneck

### 13.1. If OS/Container Startup Is Slow

- Inspect image pull, image size, volume mounts, and init containers.
- Reduce unnecessary layers and avoid downloading artifacts over the network at process start.
- Set appropriate resource requests/limits.
- Check secret/config injection and startup commands.

### 13.2. If JVM Initialization Is Slow

- Check the number of agents and instrumentation.
- Review JVM flags, CDS archives, and runtime image.
- Measure native library loading.
- Compare JDK builds and architectures.
- Avoid leaving verbose profiling/logging enabled permanently if overhead is unnecessary.

### 13.3. If Class Loading/Linking Is Slow

- Remove unused dependencies and duplicate JARs.
- Narrow package scanning.
- Limit unnecessary reflection/service discovery.
- Optimize custom class loaders and plugin scanning.
- Consider CDS/AppCDS after measuring class loading as a bottleneck.

### 13.4. If Class Initialization Is Slow

- Move I/O or remote calls out of static initializers.
- Avoid building large object graphs simply upon first class use.
- Check for lock contention during initialization.
- Clarify dependencies between initializers.
- Move deferrable work into a lifecycle stage with explicit timeout and readiness policies.

### 13.5. If Application Initialization Is Slow

- Break startup into components and measure per-component duration.
- Parallelize initialization only when dependencies are independent and thread-safe.
- Move non-essential tasks to background after readiness.
- Bound dependency timeouts/retries.
- Avoid preloading entire datasets if only a subset is needed to serve traffic.
- Use controlled lazy initialization and measure first-use latency.

### 13.6. If First Request Is Slow

- Inspect lazy class loading and lazy bean creation.
- Measure JIT compilation and allocation during the first request.
- Warm up a small representative set of endpoints if benefits outweigh costs.
- Distinguish cold cache from JVM startup.
- Do not enable readiness before critical endpoints can serve properly.

## 14. Startup and Artifact Distribution

Startup time is also affected by how the application is packaged and distributed:

- **Classpath JAR:** the application and dependencies are distributed as JARs, loaded by the launcher via classpath.
- **Executable/fat JAR:** many dependencies are packaged alongside the application; convenient for deployment, though nested archive handling by the loader must be examined.
- **jlink runtime image:** creates a runtime image containing only required JDK modules, trimming unused runtime parts and potentially yielding a smaller image.
- **jpackage:** creates platform-specific application installers; suitable for certain desktop/server distribution formats.
- **Container image:** packages runtime and application artifacts; layers/caching affect pull and deploy times.

Example creating a runtime image with `jlink`:

~~~bash
jlink --add-modules java.base,java.logging,java.sql \
      --output runtime-image
~~~

The module list must match actual dependencies. `jdeps` can help analyze module dependencies, though reflection or service loading can make automatic inference incomplete.

A smaller runtime image does not guarantee faster startup in every case. Measure image pull, process launch, class loading, and application initialization separately.

## 15. Workflow for Investigating Slow Startup

1. **Define the target:** process start, JVM ready, readiness, first request, or steady state.
2. **Identify the environment:** JDK vendor/version, flags, OS/container, CPU/memory limits, and artifact version.
3. **Record baselines:** multiple startups under comparable conditions; separate cold start and warm start.
4. **Place startup markers:** process, main, configuration, framework, pool, cache, server, and readiness.
5. **Enable class load/init logging:** only within a controlled measurement window.
6. **Capture JFR:** inspect class loading, compilation, execution samples, threads, I/O, GC, and allocation.
7. **Find the critical path:** identify components or dependencies blocking readiness.
8. **Classify root cause:** OS/image, JVM, class loading, class initialization, application initialization, or warm-up.
9. **Choose one change:** reduce scanning, move static I/O, lazy init, parallelize independent dependencies, or use CDS.
10. **Re-measure:** same JDK, artifact, workload, container limits, and run count.
11. **Check first request and steady state:** avoid improving startup simply by shifting all cost onto the first request.
12. **Monitor production:** startup duration, readiness duration, restart count, and initialization errors.

~~~mermaid
flowchart TD
    A[Slow startup] --> B[Fix milestones: process, JVM, readiness, first request]
    B --> C[Collect markers, class logs, and JFR]
    C --> D{Where is the bottleneck?}
    D -->|OS/container| E[Image, mount, config, resources]
    D -->|JVM/class| F[VM init, load, link, init, CDS]
    D -->|Application| G[Scan, dependencies, pool, cache, I/O]
    D -->|First request| H[Lazy init, JIT, cold cache]
    E --> I[Change one factor]
    F --> I
    G --> I
    H --> I
    I --> J[Re-measure startup, first request, and steady state]
~~~

## 16. Example Analysis of a Slow Startup

Suppose a service takes 18 seconds from process start to readiness. Markers show:

| Phase | Duration |
|---|---:|
| Process start to main | 1.2 s |
| Configuration and framework scan | 3.8 s |
| Dependency graph creation and static initialization | 4.5 s |
| Database pool and remote dependency checks | 6.0 s |
| HTTP server bind and readiness | 2.5 s |
| **Total wall-clock** | **18.0 s** |

In this example, the largest bottleneck is the database pool and remote checks. Reducing the number of loaded classes will not address this 6-second portion.

Review questions:

- How many connections is the connection pool creating synchronously?
- Can minimum connections be opened before readiness and expanded gradually afterward?
- Are remote check timeouts/retries overly long?
- Which dependencies are truly mandatory before readiness?
- Can independent checks run in parallel without overloading dependencies?

After changes, re-measure both readiness and the first request. If readiness becomes faster but the first request has to initialize the pool itself or wait on dependencies, the cost was only relocated.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| JVM startup and application startup are the same | The JVM can be ready before frameworks and dependencies finish |
| Class loading means class initialization | Loading, linking, and initialization are distinct phases |
| All classes are loaded immediately when the VM starts | Many classes are loaded lazily when referenced |
| Resolution always happens right after loading | Some symbolic references are resolved lazily |
| Static initializers only assign constants | They can perform I/O or create objects, slowing class initialization |
| Many loaded classes means class loading is definitely the bottleneck | Measure duration and the critical path, not just class counts |
| Lazy initialization eliminates cost | It shifts cost to first use |
| Readiness true only requires the process to be alive | Readiness must reflect the ability to serve requests per chosen criteria |
| Startup-option JFR captures everything before VM init | Recording only starts once JFR/runtime is active; use OS/process timestamps for earlier stages |
| CDS makes every application start fast | CDS reduces part of class data loading; it does not skip framework, I/O, or business initialization |
| Optimizing startup does not require measuring steady state | First-request latency and steady-state throughput must be verified after changes |
| Smaller runtime image always starts faster | Image pull, class loading, and application initialization are separate factors |

## 18. Self-Check Questions

1. Distinguish process start, JVM ready, main entered, application ready, and first request.
2. Why can't durations of parallel events be mechanically summed?
3. Distinguish class loading, linking, and initialization.
4. What roles do bootstrap, platform, application, and custom class loaders play?
5. Why are two classes with the same name defined by different defining class loaders treated as two distinct types?
6. How can static initializers cause slow startup or initialization failures?
7. How do component scanning, reflection, and ServiceLoader affect startup?
8. How do eager and lazy initialization shift costs between startup and the first request?
9. How do readiness, liveness, and startup probes differ?
10. How do you use unified logging to observe class loading/initialization?
11. How does JFR help correlate class loading, JIT, I/O, and thread activity?
12. What does CDS/AppCDS help with, and which parts of application initialization does it not solve?
13. When should initialization work be moved to the background?
14. Design a workflow to measure and optimize startup without degrading first-request latency.

## 19. Key Takeaways

Startup consists of multiple layers: OS/container process creation, launcher VM creation, JVM runtime initialization, class loader loading/linking/initialization, and then application dependency setup and readiness reporting. Measure process start, main, component ready, readiness, first request, and steady state with consistent timestamps. Class loading differs from linking and class initialization; static initializers, framework scanning, reflection, ServiceLoader, plugins, and I/O can lengthen the critical path. Use unified logging to observe class load/init, JFR to inspect the runtime timeline, and application markers to identify components. CDS/AppCDS reduces part of class data cost but does not replace optimizing application bootstrap. Every change must be re-measured in the same environment while checking first-request latency and steady-state behavior.
