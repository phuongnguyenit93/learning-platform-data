# Trade-Offs Between Runtime Size, Startup Cost, and Steady-State Performance

## 1. Why Do These Three Goals Often Conflict?

When packaging and operating a Java application, teams typically want a small runtime image, fast instance startup, and strong throughput/latency over long runs. These three goals are related, yet not synonymous.

- **Runtime/distribution size:** size of the JDK runtime, application artifact, dependencies, and container image to distribute.
- **Startup cost:** time and resources from process creation until the application is ready; image pull, JVM startup, application initialization, and first request must be separated.
- **Steady-state performance:** throughput, latency, CPU, and memory once the workload has run long enough for class loading, caches, and JIT warm-up to stabilize.

A small runtime image can shorten image download time without necessarily making Java code execute faster. Configurations that speed up JVM startup may lower JIT optimization levels or shift costs to the first request. Native executables can start quickly but require more complex build, reflection/resource configuration, and long-term performance depends on the workload.

There is no single packaging approach best for every application. Identify the primary goal, measure individual metrics, and make intentional trade-offs.

## 2. Separating Cost Layers

Before comparing solutions, break total time into intervals:

| Metric | Start/end | What is measured? |
|---|---|---|
| Image distribution | Pull start to image ready | Registry, network, layers, and cache |
| Process startup | OS creates process until process runs | Launcher, runtime loader, and environment |
| JVM startup | JVM starts until entering application entry point | VM initialization, initial class loading |
| Application readiness | Main/entry point to readiness | Framework, config, pools, caches, and dependencies |
| First-request latency | First request to response returned | Lazy initialization, JIT, cache misses, and cold paths |
| Steady-state performance | After warm-up under steady load | Long-term throughput, latency, CPU, and memory |

Do not lump everything into a single “startup time” number. For instance, a smaller image can speed up pulling, yet if the app waits 8 seconds for a database, process-to-ready remains nearly unchanged.

### 2.1. Wall-Clock, CPU Time, and Critical Path

Wall-clock duration is actual elapsed time. CPU time is total CPU time consumed. An application can start slowly due to waiting on I/O even with low CPU utilization; conversely, heavy class verification or JIT compilation can consume high CPU.

The critical path is the chain of activities that delays readiness if slowed. Prioritize locating the critical path instead of optimizing an activity with high total CPU time that does not block readiness.

## 3. Full JDK Runtime

### 3.1. Using a Full Runtime Image

A straightforward option is packaging the application with the vendor's full JDK/JRE runtime image. This runtime includes standard modules and tools, reducing the risk of missing modules when the app uses reflection, `ServiceLoader`, or dynamic dependencies.

Advantages:

- Broad compatibility with typical Java applications.
- Easy diagnostics thanks to included tools like `jcmd`, `jstack`, `jmap`, or corresponding JDK utilities.
- Minimal effort determining a minimal module set.
- Suitable for environments needing diagnostic attach or diverse workloads.

Trade-offs:

- Larger runtime image compared to custom runtimes.
- Image pulling and storage consume more space.
- Unused modules remain in the distribution.

A full JDK does not inherently make an application run slower. Distribution size and bytecode execution speed are two different properties.

### 3.2. JDK or Runtime Image?

A JDK typically includes the compiler and development tools. A runtime image built with `jlink` can include only modules needed to run the application. In modern JDKs, do not rely on the legacy pre-installed JRE packaging concept; custom runtime images can be built per application.

If production requires `jcmd` or other diagnostic tools, determine how to supply them. You can use a diagnostics image or compatible attach tools rather than assuming a minimal runtime image includes all utilities.

## 4. Creating a Small Runtime Image with jlink

`jlink` combines JDK modules into a custom runtime image. The goal is to package only modules required by the application.

Example:

~~~bash
jlink --add-modules java.base,java.logging,java.sql \
      --strip-debug \
      --no-man-pages \
      --no-header-files \
      --compress=2 \
      --output runtime-image
~~~

The module list in the example is illustrative. Real applications may need `java.naming`, `java.management`, `java.instrument`, `jdk.crypto.ec`, or others depending on libraries and TLS, logging, management, and JDBC configurations.

### 4.1. Identifying Required Modules

You can start with `jdeps`:

~~~bash
jdeps --print-module-deps --ignore-missing-deps app.jar
~~~

For modular applications, inspect `module-info.java` and the module path. For classpath applications, `jdeps` analyzes discoverable static dependencies, though it does not always catch every dynamically loaded dependency.

Commonly missed cases:

- Reflection using class names read from configuration.
- `ServiceLoader` and providers discovered at runtime.
- JDBC drivers or security providers discovered via service descriptors.
- JNI/FFM native libraries and related modules.
- Frameworks generating proxies or loading classes dynamically.
- Code paths executed only in production and absent from smoke tests.

Use `jdeps` as a starting point, then run tests on the minimal runtime image covering genuinely needed features.

### 4.2. jlink Options

| Option | Effect |
|---|---|
| `--add-modules` | Selects root modules to include in the image |
| `--bind-services` | Examines and binds required service provider/modules per service binding |
| `--strip-debug` | Strips debug information unnecessary for normal runtime |
| `--no-man-pages` | Excludes man pages |
| `--no-header-files` | Excludes header files |
| `--compress=2` | Compresses runtime image resources at supported levels |
| `--output` | Target directory for the generated runtime image |

`--bind-services` can expand the included module set to ensure providers are linked. Inspect the resulting module list and test behavior; do not enable or omit options out of habit.

### 4.3. A Smaller Runtime Image Does Not Proportionally Reduce RSS

Removing unused modules can shrink image size and certain runtime resources, yet it does not proportionally shrink application heap objects, caches, thread stacks, or direct buffers.

Measure separately:

- Runtime image size.
- Container image size.
- Image pull time.
- Process RSS/PSS.
- Heap and native memory.
- Startup/readiness.

## 5. Container Images and Distribution

Container image size depends on the runtime, application artifact, dependencies, OS base image, native libraries, and layer caching.

### 5.1. Multi-Stage Builds

A build stage can use a full JDK to compile, run `jdeps`, and create the runtime image. The final stage contains only the runtime image and application:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q package
RUN jdeps --print-module-deps --ignore-missing-deps target/app.jar > modules.txt
RUN jlink --add-modules "$(cat modules.txt)" \
    --strip-debug --no-man-pages --no-header-files \
    --output /opt/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /opt/runtime /opt/java
COPY --from=build /src/target/app.jar /app/app.jar
ENTRYPOINT ["/opt/java/bin/java", "-jar", "/app/app.jar"]
~~~

This is an illustrative structure. Shell substitution and command syntax must be adapted to the build environment; the module list generated by `jdeps` must be reviewed and augmented with dynamic dependencies. Required native libraries must also be copied into the final image, and a compatible OS base chosen.

### 5.2. Layers and Caching

Place infrequently changing steps like base runtime and dependencies before frequently changing steps like application classes to increase layer cache reuse.

However, caching must not let stale runtimes or incompatible archives slip into the image. When the JDK, module list, native libraries, or dependencies change, the build must regenerate dependent artifacts.

### 5.3. Distroless and Minimal Base Images

Minimal base images can reduce size and OS package surface. Still, verify:

- Native libraries required by the JVM and application.
- CA certificates and TLS trust store.
- Timezone database if needed by the application.
- Locales, fonts, or system libraries.
- User/permissions, temporary directory, and signal handling.
- Whether observability/diagnostic tools are present.

The smallest image is not always the best image to operate. Balance footprint, diagnosability, and compatibility.

## 6. CDS and AppCDS to Reduce Class Loading Cost

Class Data Sharing (CDS) and AppCDS allow the JVM to use an archive containing prepared class data. When multiple processes share a suitable archive, certain memory pages can be shared.

CDS/AppCDS can:

- Reduce part of class loading and preparation work.
- Reduce duplicated metadata across JVMs on the same host.
- Support services that frequently scale out or restart.

CDS does not:

- Eliminate static initializations with side effects.
- Create connection pools or preload business caches.
- Share all heap objects.
- Eliminate JIT compilation of hot methods.
- Fix slow I/O or slow remote dependencies.

### 6.1. Using Archives

On JDKs supporting dynamic archives:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -jar app.jar
~~~

After executing a representative startup path and normal JVM exit, subsequent runs can use the archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

Static archives can be built via a class list and `-Xshare:dump`. Detailed syntax depends on the JDK. Archives must be compatible with the JDK build, base archive, classpath/module path, class loaders, and runtime conditions.

### 6.2. Measuring Actual Benefits

Combine CDS logs, class load logs, startup markers, and JFR to verify whether the archive is used and whether class loading sits on the critical path.

When evaluating memory, check RSS/PSS and shared pages. Total RSS across processes can double-count shared pages; PSS is usually more useful for apportioning shared memory.

## 7. JIT Cost and Warm-Up

HotSpot typically starts executing methods with the interpreter and uses tiered compilation to progressively compile hot methods. The runtime collects profiles such as branch behavior, call frequency, and type information for compiler optimization.

### 7.1. Why Do Startup and Steady State Differ?

During the initial phase:

- Classes may still be loaded lazily.
- Frameworks may create proxies or components for the first time.
- Caches and connection pools may still be cold.
- Interpreter/C1 executes before hot methods optimize at higher tiers.
- The JIT compiler consumes CPU to compile and optimize methods.

After warm-up, hot methods can run faster thanks to optimized compiled code and stabilized profiles.

Consequently, a benchmark running only a few seconds may measure mostly startup/warm-up rather than steady state. Conversely, a benchmark measuring only after warm-up misses scale-out and restart costs.

### 7.2. Tiered Compilation

In HotSpot, tiered compilation combines the interpreter and compiler tiers. C1 produces code faster to reduce waiting on optimizations; C2 typically invests more effort optimizing hot methods.

Flags that can influence this process:

| Flag | General meaning |
|---|---|
| `-XX:+TieredCompilation` | Enables tiered compilation; typically default in HotSpot server configurations |
| `-XX:TieredStopAtLevel=1` | Stops at a lower compiler tier, potentially cutting early compilation cost while limiting deep optimization |
| `-Xint` | Runs in interpreter mode, typically degrading long-term execution performance substantially |

Do not apply these flags as universal speedup recipes. Behavior depends on JDK, workload, and collector/runtime configuration. Measure time-to-readiness, first-request latency, warm-up CPU, and steady-state throughput before deciding.

### 7.3. Targeted Warm-Up

If a service needs strong performance right after readiness, you can warm up a representative set of code paths:

- Critical endpoints or business paths.
- Frequently used serializers/parsers.
- Template or expression engines.
- Critical query paths and connection pools.

Warm-up must use safe data, avoid business side effects, be time-bounded, and avoid exceeding CPU quotas. Overly heavy warm-up can slow down rollouts or cause CPU contention on nodes.

## 8. Native Image and AOT Trade-Offs

GraalVM Native Image compiles a Java application and supported dependencies into a native executable ahead of runtime. Rather than relying on in-process JIT to optimize hot methods, most code is compiled upfront according to build configuration.

Potential benefits:

- Very short startup time.
- No traditional JVM JIT warm-up needed.
- Lower memory footprint for certain workloads.
- Suitable for certain CLIs, functions, or services needing fast scale-from-zero.

Trade-offs:

- Native builds can be slow and consume substantial CPU/RAM.
- Executables typically depend on OS/architecture and build environment.
- Reflection, dynamic proxies, resource loading, and serialization may require extra metadata/configuration.
- Certain JNI/agent libraries or dynamic class loading behaviors are not directly compatible.
- Peak throughput and long-term latency can differ from JVM JIT; benchmark real workloads.
- Debugging, profiling, and dependency updates follow different workflows.

Native Image is not a “smaller JVM.” It is a different build/runtime model with its own compatibility and operational constraints.

### 8.1. Closed-World Assumptions

Native Image needs to know most classes, methods, resources, and reflection metadata required at build time. If the application dynamically loads classes or resources unrecognized during the build, features can fail at runtime.

Areas to verify:

- Reflection and dynamic proxies.
- `ServiceLoader`/providers.
- Resource bundles, configs, and templates.
- JNI/FFM/native libraries.
- Serialization frameworks.
- Agents/instrumentation.
- Dynamic class generation and scripting engines.

Modern frameworks may supply reachability metadata or build-time integration to support Native Image. Check specific dependencies.

### 8.2. Peak Performance and Profiles

JIT can optimize based on actual runtime profiles after the app starts. AOT compilation must decide many things before runtime, so steady-state performance can differ.

Some Native Image toolchains support profile-guided optimization or other optimization mechanisms, yet they should not be assumed equivalent to HotSpot's adaptive profiling across every workload.

Evaluate via throughput, p95/p99 latency, CPU, memory, and build duration. Never choose Native Image based solely on startup time.

## 9. Comparing Packaging/Runtime Options

| Option | Distribution size | Startup | Steady-state | Effort/compatibility |
|---|---|---|---|---|
| Full JDK/runtime | Usually larger | App/JVM dependent; not inherently slower | Full HotSpot JIT | Broad compatibility, easy diagnostics |
| `jlink` runtime | Can be smaller | May shorten image pull; JVM/app startup still depends on workload | Nearly identical to HotSpot runtime given matching flags/modules | Requires identifying dynamic modules and native dependencies |
| CDS/AppCDS | Adds archive artifact | Can reduce class-loading work | Does not replace JIT; retains JVM model | Requires managing archive compatibility |
| HotSpot tuning/warm-up | Minor distribution change | Can improve readiness or first request | Some tuning may reduce long-term optimization | Workload/JDK dependent |
| GraalVM Native Image | Can produce compact executable or differently structured image | Usually very fast | Workload dependent; may differ from JVM JIT | Complex build, dynamic features require configuration |

Observations in the table are trends, not guarantees. A large application with heavy frameworks may see little startup reduction from `jlink` alone; a small application may not need AppCDS; Native Image can increase build time substantially.

## 10. Choosing an Option by Workload Type

### 10.1. Long-Running Backend Services

Prioritize steady-state throughput, tail latency, and observability. Full JDK or `jlink` runtime with HotSpot JIT is usually practical. Add CDS/AppCDS if class loading is substantial or multiple replicas share archives.

### 10.2. Scale-from-Zero Serverless/Functions

Startup and memory footprint may outweigh peak throughput. Compare:

- HotSpot with CDS/AppCDS and targeted warm-up.
- Native Image if dependencies and dynamic behaviors are compatible.
- Small runtime images to reduce pull/startup overhead.

Measure cold start and first-request processing time separately.

### 10.3. Short-Lived CLIs or Batches

If the process runs briefly, startup may dominate total time. Compact runtime images, CDS, or Native Image can help. Factor in build time, portability, diagnostics, and main work execution time as well.

### 10.4. Plugins, Reflection, and Dynamic Frameworks

If the application relies heavily on custom class loaders, reflection, bytecode generation, or runtime plugins, HotSpot can be simpler. `jlink` can still be used if modules are properly identified; AppCDS requires checking class loaders; Native Image requires broader metadata/configuration.

## 11. Fair Measurement

Do not compare two options if JDK, artifact, CPU limit, memory limit, or workload differ without stating so explicitly.

### 11.1. Minimal Metric Set

| Group | Metrics |
|---|---|
| Distribution | Runtime size, application image size, compressed transfer size, image pull time |
| Startup | Process start, JVM main, readiness, first request |
| Warm-up | Time to stable throughput, JIT compilation CPU |
| Steady-state | Throughput, p50/p95/p99 latency, error rate |
| CPU | CPU time, utilization, throttling, compilation overhead |
| Memory | RSS/PSS, heap used/committed/max, Metaspace, direct/native memory |
| Build | Build duration, memory peak, cache hit, artifact reproducibility |
| Operations | Crash diagnostics, profiling, patching, and JDK upgrade effort |

### 11.2. Benchmark Design

1. Choose a representative workload and data with production-like distribution.
2. Use the same host class, OS, JDK vendor/build, and container limits when comparing HotSpot configurations.
3. Separate cold start from warm start; record filesystem/page cache conditions.
4. Run long enough for steady state to stabilize.
5. Measure the first request before and after warm-up.
6. Repeat multiple times, reporting median and high percentiles.
7. Measure both throughput and latency; do not look at requests/second alone.
8. Record CPU, throttling, heap, RSS/PSS, and GC.
9. For Native Image, include build time and metadata configuration cost.
10. Verify behavior during restarts/scale-out and when dependencies are slow.

### 11.3. Using JFR and Unified Logging

With HotSpot, JFR helps inspect execution samples, class loading, JIT compilation, allocation, GC, threads, and I/O. Unified logging can record class loading, CDS, and relevant runtime activity.

Example:

~~~bash
java -XX:StartFlightRecording=name=profile,settings=profile,duration=180s,filename=app.jfr -jar app.jar
~~~

Read summary:

~~~bash
jfr summary app.jfr
~~~

Record class loading logs:

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -jar app.jar
~~~

JFR and unified logging introduce overhead depending on events/levels. Use identical settings across benchmark runs and enable only necessary detail.

Native Image requires profiling tools suited to native executables and its toolchain; do not assume all JFR/HotSpot events have the same semantics in a native executable.

## 12. Optimizing in Bottleneck Order

### 12.1. If Image Pull Dominates Time

- Trim unnecessary runtime/dependencies.
- Use multi-stage builds and sensible layer caching.
- Choose an appropriate base image.
- Avoid copying build tools and source into the final image unless needed.
- Inspect registry/network and compressed sizes.

### 12.2. If Class Loading Dominates Time

- Remove unused dependencies.
- Narrow component scanning/reflection.
- Consider CDS/AppCDS.
- Check classpath and custom loaders.
- Use `jlink` if module footprint is notable and can be fully determined.

### 12.3. If Application Initialization Dominates Time

- Measure individual component/lifecycle steps.
- Reduce unnecessary synchronous I/O.
- Set timeouts for remote dependencies.
- Move non-essential work to background after readiness.
- Consider lazy initialization, while measuring first-use latency.

### 12.4. If First Request Is Slow

- Identify lazy class/object initialization.
- Inspect JIT compilation and cold caches.
- Warm up a small, safe, representative set of code paths.
- Do not report readiness before critical endpoints operate properly.

### 12.5. If Steady State Is Slow

- Use JFR/profilers to find hot methods.
- Check allocation rate, GC, and lock contention.
- Benchmark algorithms and data structures.
- Check CPU quota/throttling.
- Do not keep startup-only tuning if throughput or tail latency degrades beyond targets.

## 13. An Example Trade-Off Decision

An API service running multiple replicas has hypothetical measurements:

| Metric | Full JDK | `jlink` + AppCDS |
|---|---:|---:|
| Container image | 410 MB | 235 MB |
| Image pull in test env | 4.2 s | 2.4 s |
| Process to readiness | 7.8 s | 6.9 s |
| First request p95 after readiness | 180 ms | 176 ms |
| Steady throughput | 12,000 req/s | 11,950 req/s |
| Steady p99 | 42 ms | 43 ms |

Numbers are illustrative. Here, `jlink` + AppCDS reduces image size and pull time, slightly improves readiness, and leaves steady state nearly unchanged. If operations need rich debug tools inside the container, decide how to provide diagnostic tooling before removing JDK tools.

If switching to Native Image, re-benchmark build time, first request, steady-state throughput, and framework compatibility. Results cannot be extrapolated from the HotSpot table.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Smaller runtime image always makes Java code faster | Distribution size mainly affects pull/storage; runtime execution must be measured separately |
| `jlink` safely removes all unnecessary dependencies | Reflection, `ServiceLoader`, JNI, and dynamic loading may need modules missed by static analysis |
| Full JDK slows down steady state | Extra modules do not inherently slow bytecode execution proportionally to image size |
| CDS eliminates application initialization | CDS only reduces part of class data loading/preparation |
| Fast startup means fast first request | Lazy init, JIT, and cold caches can shift cost onto the first request |
| Disabling JIT makes apps faster | `-Xint` usually degrades long-term execution performance |
| C1-only is always the best server setting | It can lower early compilation overhead while limiting steady-state optimization |
| Native Image is always smaller and faster than JVM | Outcomes depend on dependencies, metadata, workload, build, and platform |
| A few seconds of benchmarking suffices for steady state | Warm-up and sufficient run duration are required for stabilization |
| Comparing CPU utilization alone is enough | Throughput, latency, throttling, memory, and build/distribution cost are all needed |

## 15. Self-Check Questions

1. Distinguish runtime image size, image pull time, JVM startup, and application readiness.
2. How does `jlink` build a runtime image and what are `jdeps`'s limitations?
3. Why can reflection and `ServiceLoader` cause module analysis to miss dependencies?
4. Which costs do CDS/AppCDS reduce, and which parts do they not solve?
5. Why can startup and steady-state performance differ?
6. How does tiered compilation balance interpreter, C1, and C2?
7. When might `-XX:TieredStopAtLevel=1` be useful, and what risks must be measured?
8. How does Native Image differ from HotSpot JIT?
9. How do closed-world assumptions affect reflection and resource loading?
10. Based on what criteria do you choose a runtime for backend services, serverless, and CLIs?
11. How do you design a fair benchmark for startup, first request, and steady state?
12. Construct a trade-off decision based on image size, latency, throughput, memory, and build complexity.

## 16. Key Takeaways

Runtime size, startup, and steady state are three goals that must be measured separately. Full JDK is simple and broadly compatible; `jlink` trims module footprint but requires verifying dynamic dependencies; CDS/AppCDS reduces part of class-loading work; HotSpot JIT needs warm-up to optimize hot methods; Native Image trades runtime cost for build-time compilation and carries distinct compatibility requirements. Fast startup can shift cost onto the first request or harm steady state if mis-optimized. Measure image size/pull, process-to-readiness, first-request latency, warm-up, throughput, p95/p99, CPU, RSS/PSS, and build time under identical workloads/environments. Choose an approach only when measured gains meet operational goals and compatibility/diagnostic costs remain manageable.
