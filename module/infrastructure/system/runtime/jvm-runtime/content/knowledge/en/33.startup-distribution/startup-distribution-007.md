# Distinguishing HotSpot JIT from GraalVM Native Image

Both HotSpot JIT and GraalVM Native Image can turn Java bytecode into machine code, yet they operate at two different times and under two distinct deployment models. HotSpot runs the program on a full JVM: code typically starts in the interpreter, gets profiled by the runtime, and is compiled once sufficiently hot. Native Image analyzes reachable code at build time and produces a native executable prior to deployment.

A common point of confusion is that GraalVM encompasses both the Graal JIT compiler and Native Image. Graal JIT can run inside HotSpot via the JVM Compiler Interface (JVMCI); in that setup, the application remains a JVM application with class loading, runtime profiling, JIT warm-up, and deoptimization. GraalVM Native Image is a separate AOT technology: the standard executable does not boot HotSpot and does not rely on HotSpot's tiered JIT at runtime.

This lesson compares the build/run lifecycle, startup, steady-state performance, memory, dynamic features, diagnostics, and operations. The goal is to select the right model for the workload, measure fairly, and recognize the changes required when migrating a JVM application to a native executable.

## 1. Clarifying Four Concepts

### 1.1 HotSpot JVM

HotSpot is an implementation of the Java Virtual Machine. It loads classes, verifies and links bytecode, initializes classes, manages threads, heap, garbage collection, runtime services, and executes bytecode.

HotSpot includes an interpreter and optimizing compilers. In common configurations, tiered compilation coordinates the C1 and C2 compilers:

- The interpreter starts executing bytecode and collects some runtime information.
- C1 compiles quickly and can emit code with varying profiling levels.
- C2 performs deeper optimizations on hot code based on collected profiles.
- On-Stack Replacement (OSR) can transition a running loop to compiled code.
- Deoptimization falls back to a less optimized form when a speculative assumption ceases to hold.

The fact that a method has been compiled does not prevent it from being recompiled or deoptimized. The runtime continuously adapts to actual application behavior.

### 1.2 JIT Compilation

Just-In-Time compilation compiles code while the program is running. The JIT can leverage profiles of receiver types, conditional branches, call frequencies, loops, and runtime behavior to optimize code for the active workload.

JIT has costs:

- Profile collection and compilation queue management.
- CPU consumption while compilers run.
- Code cache usage to store compiled machine code.
- Potential latency fluctuations during warm-up or recompilation.

In return, JIT can adapt to actual data types, branch behavior, and call patterns unknown to a build-time compiler.

### 1.3 GraalVM and Graal JIT

GraalVM is a suite of technologies/runtimes for Java and other languages. In JVM mode, the Graal compiler can serve as the optimizing JIT compiler in place of C2 on supported configurations. Graal JIT integrates with HotSpot through JVMCI.

When using Graal JIT on HotSpot:

- There is still a JVM process and a Java heap.
- Class loading and dynamic class loading still follow the JVM model.
- Runtime profiling and warm-up still occur.
- Compilation, code cache, and deoptimization remain present.
- JVM management APIs such as `jcmd`, JFR, and thread dumps still follow the JVM operational model, depending on version/configuration.

Therefore, “Graal JIT” is not synonymous with “Native Image.” Graal JIT replaces the compiler inside a JVM; Native Image replaces how the application is packaged and executed.

### 1.4 GraalVM Native Image

Native Image analyzes the application at build time, determines reachable code and metadata from entry points, and compiles required parts into a native executable. The executable carries Native Image's runtime support, commonly known as SubstrateVM.

In the standard AOT model:

- A full HotSpot JVM is not launched.
- There is no HotSpot tiered JIT warm-up when the application starts running.
- Reachable code is pre-compiled before deployment.
- Classes, reflection, resources, proxies, and JNI must be sufficiently specified in build metadata or supported mechanisms.
- It can achieve fast startup and smaller footprints in some workloads, though steady-state throughput may differ from JVM JIT.

Native Image is still a runtime for Java applications: it must still manage objects, threads, synchronization, exceptions, and garbage collection. “Native” does not mean the application automatically becomes pure C/C++ or lacks a runtime.

## 2. Two Different Pipelines

### 2.1 HotSpot JIT Pipeline

```mermaid
flowchart TD
    A[Java source] --> B[javac: .class bytecode]
    B --> C[Deploy JAR / modules]
    C --> D[HotSpot startup]
    D --> E[Class loading, verification, initialization]
    E --> F[Interpreter + runtime profiling]
    F --> G{Code hot enough?}
    G -- Not yet --> F
    G -- Yes --> H[C1 / C2 or Graal JIT]
    H --> I[Compiled machine code in code cache]
    I --> J[Steady-state execution]
    J --> K{Assumptions still hold?}
    K -- Yes --> J
    K -- No --> L[Deoptimization / recompilation]
    L --> F
```

The compiler operates at runtime and can exploit profiles gathered after the application begins receiving workload.

### 2.2 Native Image AOT Pipeline

```mermaid
flowchart TD
    A[Java source + dependencies] --> B[javac / build tool]
    B --> C[Bytecode + resources + metadata]
    C --> D[Native Image analysis]
    D --> E[Reachability analysis / closed-world model]
    E --> F[Graal AOT compiler]
    F --> G[Native executable + runtime support]
    G --> H[Deploy executable]
    H --> I[Process startup]
    I --> J[Runtime initialization + application]
    J --> K[Native Image runtime GC / threads / services]
```

Native Image shifts substantial work to build time. This makes builds more complex and demands accurate metadata, yet the executable can start running without waiting for HotSpot profiling and JIT compilation of hot code.

### 2.3 Quick Comparison Table

| Aspect | HotSpot JIT | GraalVM Native Image AOT |
|---|---|---|
| Compilation time | At runtime | Primarily at build time |
| Deployment artifact | JAR/modules + compatible JDK/JRE | OS/architecture-specific native executable |
| Startup | Includes JVM init, class loading, and runtime services | Often faster for short processes, app-dependent |
| Warm-up | May be needed to reach peak performance | No HotSpot JIT warm-up; cache/runtime effects still exist |
| Runtime profile optimization | Yes, via profiling and recompilation | No live JIT recompilation from runtime profiles in standard AOT; build-time PGO available |
| Dynamic class loading | Powerful and flexible | Constrained by closed-world analysis and code included in the image |
| Reflection/resources | Runtime discovery generally works per JVM model | Requires reachability metadata or tracing/config |
| Runtime | HotSpot JVM | Native Image runtime/SubstrateVM |
| GC | HotSpot collectors | Native Image collectors/runtime support, version and config dependent |
| Debugging/monitoring | Mature JVM ecosystem | Native/OS tools; certain JVM tools/events have version-dependent limited support |
| Build | Usually simpler and faster | Can consume substantial CPU, RAM, and build time |
| Portability | Bytecode runs across compatible JVMs | Binary depends on OS, CPU architecture, and native libraries |

## 3. How Does HotSpot Optimize at Runtime?

### 3.1 Interpreter and Profiling

When classes load and methods are invoked, HotSpot can begin executing bytecode with the interpreter. The runtime gathers info such as invocation counts, loop back-edges, receiver object types at call sites, and commonly taken branches.

This profile does more than decide which methods to compile. It enables the compiler to assume common patterns to emit faster machine code.

### 3.2 Tiered Compilation

In standard HotSpot, tiered compilation coordinates compilation levels to balance compile speed and code quality. C1 compiles quickly to cut interpreter overhead; C2 (or Graal JIT when configured) optimizes hot methods more deeply.

For example, a method handling an interface call may initially observe predominantly one implementation type. The JIT can inline that concrete method and eliminate dispatch overhead. If additional implementations appear later in the workload, the initial assumption may break and the runtime must deoptimize or recompile.

### 3.3 Common Optimizations

- **Inlining:** inserts the callee method body into the caller, unlocking further optimizations.
- **Escape analysis:** determines whether an object escapes thread/method scope; in some cases allows eliminating allocation or scalar replacement.
- **Dead-code elimination:** removes computations yielding no observable effect.
- **Constant folding:** pre-computes expressions with constant operands.
- **Loop optimizations:** hoists invariants, unrolls, or vectorizes where applicable.
- **Speculative optimization:** optimizes for dominant profile patterns and deoptimizes if assumptions break.

These optimizations depend on JDK, compiler, flags, CPU, and profiles. Do not assume a method will always be inlined or an allocation always eliminated.

### 3.4 Warm-Up and Peak Performance

Long-running server applications pass through several stages: class loading, interpreter, C1, higher-tier compilation, and steady state. Benchmarks measuring only the first few requests measure startup/warm-up, not peak throughput.

Conversely, if users care about a command-line tool running 100 ms and exiting, warm-up time can dominate total execution time. For that workload, cutting startup can matter more than peak throughput several minutes later.

### 3.5 Deoptimization and Code Cache

Compiled code relies on profile-based assumptions. When class hierarchies change, new receiver types appear, or a speculative assumption fails, the JVM can deoptimize running frames back to the interpreter or another compiled tier. The compiler may later emit a revised version.

Machine code resides in the code cache. If the code cache fills up or compilation pressure is excessive, compiling new methods can suffer. This is a runtime issue requiring compiler/code-cache diagnostics, not just a heap histogram.

## 4. How Does Native Image Work?

### 4.1 Reachability Analysis and Closed-World Assumption

Native Image must know which classes, methods, fields, and resources may be used. The build starts from entry points like `main`, framework entry points, or declared components, then traces static references to identify reachable code.

Unreachable code can be omitted from the executable. That is one reason a native executable can be smaller than a full runtime plus the entire classpath.

The closed-world assumption means the build must see the scope of code that will run. If the app loads a class name from a database, loads a new plugin JAR after the executable was built, or looks up resources by names appearing only in runtime config, static analysis may not know to preserve them.

### 4.2 Reflection and Metadata

Reflection allows looking up classes/methods/constructors by name or runtime metadata. Because names and members can be constructed dynamically, Native Image cannot always infer every reflection access from static bytecode.

Cases requiring attention:

- `Class.forName(name)` with `name` read from config or database.
- `getDeclaredMethods()` or `getDeclaredConstructors()` on dynamically resolved types.
- Frameworks using annotation scanning or reflection to build dependency injection graphs.
- Serialization/deserialization requiring constructor/field metadata.
- Dynamic proxies or service providers discovered at runtime.

When needed, declare reachability metadata so Native Image preserves the right types/members. An illustrative reflection metadata snippet:

```json
{
  "reflection": [
    {
      "type": "com.example.PluginConfig",
      "allDeclaredConstructors": true,
      "allDeclaredMethods": true
    }
  ]
}
```

This is a conceptual example; schema, metadata location, and support vary by GraalVM/Native Image version. Prefer official metadata supplied by libraries or a version-appropriate reachability metadata repository.

### 4.3 Resources, Proxies, JNI, and Serialization

Native Image needs to know which resources to bundle, which proxy interfaces to generate, and which native methods to bind. Dependencies may require declarations for:

- Classpath files such as properties, XML, templates, or certificate bundles.
- Dynamic proxies created from interface lists.
- JNI/native libraries and method bindings.
- Reflection-based serializers/deserializers.
- `ServiceLoader` providers and framework plugin registries.

If a resource is omitted from the image, code loading it may succeed on the JVM yet fail in the native executable. If reflection metadata is incomplete, failures may surface only when rare code paths execute.

### 4.4 Tracing Agent

Native Image provides a tracing agent in supported GraalVM builds. The agent observes the application running on the JVM and records dynamic accesses such as reflection, resources, proxies, or JNI to generate suggested metadata for the native build.

The agent records only code paths executed during observation. If tests miss a plugin, locale, serializer, or config branch, metadata can be incomplete. The tracing agent does not replace thorough testing and metadata review.

### 4.5 Build-Time Initialization vs. Runtime Initialization

Native Image can initialize certain classes at build time and persist suitable state into the image heap. Other classes initialize when the executable runs.

Build-time initialization can cut startup time, yet static state created at build time may capture values unsuitable for the deployment environment:

- Timestamps or values tied to build time.
- Random seeds or generator state initialized early.
- Build machine paths, locales, timezones, or environment variables.
- Sockets, threads, executors, or resources unusable after process start.
- Secrets or credentials accidentally read and baked into the image.

If a class must initialize according to the runtime environment, configure runtime initialization using syntax supported by your Native Image version. Never force all classes to build-time initialization merely to shorten startup.

### 4.6 Runtime Support and Garbage Collection

A Native Image executable still includes a runtime managing the heap, threads, exceptions, synchronization, safepoints, or equivalent implementation mechanisms. However, collectors, metrics, memory layout, and tuning flags do not necessarily match HotSpot.

Check documentation for the exact GraalVM distribution, edition, version, and target platform before applying GC flags. Never copy a HotSpot G1 configuration into Native Image assuming equivalent meaning and behavior.

## 5. Graal JIT and Native Image Are Not a Simple Compiler Choice

The Graal compiler can appear in two different models:

| Question | Graal JIT on HotSpot | GraalVM Native Image |
|---|---|---|
| When does the Graal compiler run? | While the JVM runs and methods qualify for compilation. | During the native-image build process. |
| Is HotSpot present? | Yes. | No in standard AOT executables. |
| Are runtime profiles used to recompile? | Yes. | Not in the HotSpot JIT model; builds can use previously captured PGO profiles. |
| Is there HotSpot-style deoptimization? | Possibly, per runtime compiler/JVM behavior. | Lacks the same HotSpot tiered JIT deoptimization model. |
| Can arbitrary new classpath plugins load? | Typically yes, subject to app permissions and class loaders. | Restricted by code/metadata baked into the image and specific support. |
| Build output | Bytecode/JAR and runtime compiler. | Native executable. |

Some GraalVM editions offer additional modes or optimization features by version. In this lesson, “Native Image” refers to the standard AOT executable; always consult version-specific documentation before generalizing to newer modes.

## 6. Example Running the Same Application on Both Models

### 6.1 Java Source

Create `src/com/example/HelloService.java`:

```java
package com.example;

public final class HelloService {
    public static void main(String[] args) {
        int rounds = args.length == 0 ? 5_000_000 : Integer.parseInt(args[0]);
        long checksum = 0;
        long started = System.nanoTime();

        for (int i = 0; i < rounds; i++) {
            checksum += transform(i);
        }

        long elapsed = System.nanoTime() - started;
        System.out.printf("checksum=%d elapsedMs=%.3f%n",
                checksum, elapsed / 1_000_000.0);
    }

    private static int transform(int value) {
        int mixed = value * 31 + 17;
        return Integer.rotateLeft(mixed, 7) ^ (mixed >>> 3);
    }
}
```

This is a simple computation example demonstrating the same source running on the JVM or compiled into a native executable. It is not a reliable performance benchmark: a single loop does not represent real applications, and results depend on JIT, CPU, process state, and measurement methodology.

### 6.2 Compile Bytecode and Run on HotSpot

```bash
mkdir -p out
javac -d out src/com/example/HelloService.java
jar --create --file hello.jar --main-class com.example.HelloService -C out .
java -jar hello.jar
```

HotSpot loads classes from the JAR, executes bytecode, and can compile hot methods at runtime. To observe compilation on HotSpot, you can use:

```bash
java -XX:+PrintCompilation -jar hello.jar
```

Flags and output depend on the JDK; with Unified Logging, use compilation tags supported by the runtime. Check `java -Xlog:help` to select exact tags.

### 6.3 Build Native Image

On GraalVM with Native Image installed:

```bash
native-image -jar hello.jar
```

This command builds an executable named after the app/JAR on the current OS. On Linux/macOS it is usually invoked as `./hello`; on Windows it produces a `.exe` file.

Building a Native Image is a separate step that can take significantly more time and RAM than `javac`. The executable targets the OS/architecture and native libraries of the build environment; do not assume one binary runs on every OS.

### 6.4 What Changes?

Java source and business logic can remain unchanged, yet:

- JVM mode requires a compatible JDK/JRE in the deployment environment.
- Native mode requires a platform-matched executable and complete metadata.
- HotSpot has runtime JIT warm-up; Native Image AOT has no such phase.
- Native Image builds can fail if reachability or initialization assumptions are unclear.
- Diagnostics, GC behavior, and memory profiles must be re-measured on the actual runtime.

## 7. Profile-Guided Optimization for Native Image

Native Image AOT lacks live runtime profiling to recompile methods like standard HotSpot JIT. However, some Native Image editions support Profile-Guided Optimization (PGO): running an instrumented executable on a representative workload to capture profiles, then feeding those profiles into a subsequent AOT build.

Conceptual workflow:

1. Build an instrumented native executable.
2. Run a representative workload on that executable.
3. Collect the profile output.
4. Rebuild the native executable with the profile.
5. Re-measure under the same workload.

CLI example on editions supporting PGO:

```bash
native-image --pgo-instrument -jar hello.jar
./hello 5000000
native-image --pgo=default.iprof -jar hello.jar
```

Profile filenames, output executables, and flags vary by version/build workflow. Check `native-image --help` and documentation for your version. PGO uses profiles at build time; it does not turn the executable into a HotSpot JVM with continuous adaptive runtime JIT.

PGO helps only if the profiling workload is representative. Profiles from a rare request or overly simple data can skew optimization away from production reality.

## 8. Comparing Startup, Throughput, and Memory Properly

### 8.1 Startup Latency

HotSpot startup includes process launch, JVM initialization, class loading, framework initialization, and early requests. Native Image often cuts part of runtime/class loading startup cost, though framework initialization and business I/O remain.

Measure separately:

- Process start until ready to accept requests.
- First-request latency.
- Processing time for subsequent requests.
- Shutdown duration if it is a short-lived CLI/job.

Do not collapse everything into one number if you need to know which part actually improved.

### 8.2 Throughput and Latency After Warm-Up

HotSpot may take time to reach peak performance; once profiles and JIT stabilize, throughput can be very high. Native Image avoids JIT warm-up, yet AOT code lacks the same runtime-profile adaptability. Outcomes can be faster or slower depending on workload, compiler, CPU, and build options.

For services running hours, measure steady-state throughput and p95/p99 after warm-up. For serverless or short CLIs, measure both cold start and total time to complete an invocation.

### 8.3 Memory Footprint

Native Image is often chosen to reduce footprint or startup on some workloads, though lower RSS is not guaranteed. Comparisons should include:

- Whole-process RSS/PSS.
- Java heap or Native Image managed heap.
- Metaspace/code cache in HotSpot.
- Native runtime, code pages, stacks, direct buffers, and shared libraries.
- Memory at idle and under steady-state load.

HotSpot may retain committed heap/code cache for reuse; Native Image has its own code and runtime data. Never compare a single `heap used` metric against another process's RSS.

### 8.4 GC and Allocation

Native Image still has GC, though collectors and runtime integration can differ from HotSpot. Object allocation rate, live set, pause behavior, and GC tuning must be re-measured. An application allocating excessively or retaining unneeded objects can still suffer memory pressure in Native Image.

### 8.5 Build Cost and Artifacts

Native Image builds can consume substantial CPU/RAM and time, especially with large frameworks or complex metadata. CI needs sensible dependency caching, a target OS/architecture build matrix, and binary testing in production-like environments.

## 9. Compatibility and Constraints to Evaluate

### 9.1 Dynamic Class Loading and Plugins

JVM applications can add JARs to the classpath or use custom class loaders to load classes at runtime. Native Image's closed-world model must know what code belongs in the executable. Plugins developed and deployed independently after the binary is built are harder and may not fit the standard AOT model.

If a product requires dynamic plugins:

- Keep plugins in a separate JVM process.
- Move plugins into standalone services/processes communicating via APIs.
- Or pre-package a known plugin set into the image and toggle included features.

Do not assume dropping a JAR next to the executable allows Native Image to load it like a JVM.

### 9.2 Reflection and Frameworks

Frameworks relying on reflection, annotation scanning, proxies, or serialization can run fine on HotSpot yet require metadata in Native Image. Check your framework's Native Image guidance and version; many modern frameworks provide build plugins or maintained metadata.

### 9.3 JNI and Native Libraries

Native Image can link with native code, yet JNI configuration, ABI, library availability, and target platform must be checked. A JNI library working on the JVM does not guarantee a native executable will automatically locate the right library in every environment.

### 9.4 Build-Time Initialization

Static initializers running at build time may read files/configs on the build machine or initialize state unsuitable for sharing at runtime. Audit any class with side effects, random state, clocks, locales, timezones, threads, or resource acquisition in static initializers.

### 9.5 Platform Dependency

Native executables depend on OS, architecture, `libc`/runtime libraries, and native dependencies. Building on Linux x86-64 does not produce a Windows ARM64 binary. Build or cross-compile for supported targets and test binaries inside real target containers/hosts.

## 10. Observability and Diagnostics

### 10.1 HotSpot JIT

With HotSpot, combine:

- `-XX:+PrintCompilation` or Unified Logging compilation tags supported by the JDK.
- `jcmd <pid> Compiler.queue` to inspect the compilation queue where available.
- `jcmd <pid> Compiler.codecache` or equivalent diagnostics to inspect code cache.
- JFR compilation/deoptimization events when recording profiles and supported by the JDK.
- CPU profilers to pinpoint hot methods and see what consumes CPU.

Example:

```bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jfr summary recording.jfr
```

Diagnostic commands and JFR events depend on JDK/vendor. Check `jcmd <pid> help` and `jfr metadata` on the exact runtime.

### 10.2 Native Image

In Native Image, some issues surface at build time rather than runtime:

- Missing reachability metadata.
- Class initialization running at the wrong phase.
- Missing or incompatible JNI/native libraries.
- Unpackaged resources.
- Build target mismatching deployment target.

Use `native-image --verbose` and version-supported build diagnostics to inspect analysis/compilation. At runtime, combine OS tools, native profilers, and GC/runtime logging provided by that Native Image release. JFR or monitoring support may need to be enabled at build time, and not every HotSpot event/command exists.

### 10.3 Reading Failures by Phase

| Phase | Symptoms | Investigation path |
|---|---|---|
| Native build | Unreachable class/method or missing reflection access | Metadata, tracing agent, framework config |
| Image initialization | Build-time initializer has side effects | Switch class to runtime initialization or fix initializer |
| Native startup | Missing resource/library/config | Resource metadata, library path, environment |
| Native runtime | GC, allocation, or native memory pressure | Runtime metrics, OS profilers, supported heap/GC diagnostics |
| HotSpot warm-up | Slow first requests, compilation visible | JIT compilation, class loading, initialization, workload warm-up |
| HotSpot steady state | Hot CPU methods or deoptimization | JFR, compiler logs, profiles, and code cache |

## 11. Choosing a Model by Workload

### 11.1 When HotSpot JIT Usually Fits

- Long-running services with steady workloads requiring peak throughput.
- Applications relying on dynamic class loading or plugin ecosystems.
- Frameworks/dependencies using deep reflection and runtime discovery.
- Need for the full JVM monitoring, debugging, and operational tooling ecosystem.
- Workloads shifting over time that benefit from profile-guided runtime optimization.

HotSpot can still be packaged into compact container images and optimized at startup using CDS, class data sharing, framework AOT processing, or other techniques; Native Image is not the only way to improve startup.

### 11.2 When Native Image Is Worth Considering

- Short-lived CLI tools or jobs needing fast process startup.
- Cold-start-sensitive serverless/function workloads.
- Microservices targeting small footprints with compatible dependencies.
- Applications with relatively static classpaths and determinable entry points and resources.
- Build pipelines capable of managing per-target-platform native binaries.

Native Image fits best when startup/footprint gains are measured and build/metadata/compatibility costs are acceptable.

### 11.3 When to Keep a Hybrid Architecture

A system can use HotSpot for long-lived host/plugin runtimes while using Native Image for CLIs, sidecars, or short-lived workers. Not every component must share the same execution model.

If plugins are untrusted or require independent lifecycles, separating processes/services can establish stronger boundaries than either compiler choice. Architectural decisions must factor in security, operations, and resource isolation.

## 12. Evaluation Workflow Before Migrating to Native Image

1. **State the business question:** cold start, memory footprint, throughput, cost/instance, or deployment simplicity?
2. **Establish a HotSpot baseline:** JDK/vendor, flags, CPU/memory limits, startup, first request, steady-state throughput, and p99 latency.
3. **Inventory dynamic features:** reflection, resources, proxies, serialization, JNI, `ServiceLoader`, custom class loaders, and plugins.
4. **Check framework support:** use official plugins/build integrations and metadata for the deployed version.
5. **Run a trial Native Image build:** record build time, peak build RAM, binary size, and required metadata additions.
6. **Run functional tests:** including error paths, locales, configs, serialization, dynamic access, and critical plugins/resources.
7. **Measure cold start:** from process launch to readiness, plus first request.
8. **Measure steady state:** under identical workload, concurrency, payload, CPU quota, and memory limits.
9. **Measure memory:** RSS/PSS, heap/runtime memory, native allocations, and post-warmup/steady-state memory.
10. **Verify operations:** logging, metrics, JFR/profiling support, crash diagnostics, shutdown, and container compatibility.
11. **Try PGO if appropriate:** use a representative workload, rebuild, and measure gains against non-PGO binaries.
12. **Decide against SLOs:** migrate only when gains outweigh build, compatibility, and operational costs.

## 13. Fair Benchmarking

Do not compare one run of a native executable against one run of HotSpot and draw conclusions. Define the target workload and run multiple iterations under equivalent conditions.

### 13.1 Separating Cold and Warm

| Measurement | HotSpot | Native Image |
|---|---|---|
| Cold process start | JVM initialization + class loading + application init | Native process/runtime init + application init |
| First request | May incur interpreter/JIT/class loading | No HotSpot JIT warm-up, yet init/cache/I/O still occur |
| Steady state | Measured after JIT/profiles stabilize | Measured after runtime/caches/workload stabilize |
| Short-lived total time | Startup and warm-up can dominate | Low startup can be advantageous |

### 13.2 Controlling Variables

- Identical CPU architecture, core allocation, and power policy.
- Identical container CPU/memory limits.
- Recorded JDK/GraalVM versions and dependency versions.
- Identical inputs, request mix, concurrency, and duration.
- Do not run one binary on an idle host while the other faces CPU contention.
- Measure multiple times, reporting medians and appropriate tails/variance.
- Store raw results, build flags, and artifact hashes.

### 13.3 Do Not Ignore Build Cost

If a native executable takes minutes to build and requires manual metadata, cold-start gains may not outweigh CI/developer iteration costs for a rapidly changing tool. Conversely, across thousands of short invocations, building once can drastically cut total runtime and compute consumption.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| GraalVM always means Native Image. | GraalVM can run JVM apps with Graal JIT; Native Image is a separate AOT model. |
| Graal JIT does not use HotSpot. | Graal JIT on the JVM uses HotSpot and integrates via JVMCI in supported configs. |
| Native Image is just a JAR bundled into one file. | It performs reachability analysis and compiles into a native executable with its own runtime support. |
| Native Image has no GC. | Native Image still manages heap/objects and includes a GC runtime. |
| Native Image is always faster. | It often has a startup advantage in many cases; steady-state performance depends on workload. |
| Native Image always uses less RAM. | Measure RSS/PSS and runtime memory on real workloads. |
| Reflection metadata is unnecessary for any framework. | Reflection/dynamic access requires metadata or supporting framework integration. |
| The tracing agent guarantees complete metadata. | The agent observes only code paths executed during observation. |
| Building a binary makes dynamic plugins work automatically. | Native Image's closed-world model restricts arbitrary post-build code loading. |
| PGO turns Native Image into a JIT. | PGO feeds profiles into an AOT build; it is not continuous adaptive runtime JIT. |
| A native binary runs on any OS/CPU. | Artifacts depend on target OS, architecture, and native libraries. |
| HotSpot `-Xmx`/GC flags apply identically to Native Image. | Runtimes and collector support differ; check flags for the exact Native Image version. |

## 15. Decision and Deployment Checklist

### Choosing a Model

- [ ] Does the workload prioritize cold start or steady-state throughput?
- [ ] Do processes live seconds, minutes, or days?
- [ ] Is there dynamic plugin/class loading?
- [ ] Does the framework have supported reflection/resource metadata?
- [ ] Are there JNI or native dependencies?
- [ ] Which JFR/`jcmd`/debugger behaviors are required?

### Building Native Image

- [ ] Target OS/architecture/`libc` confirmed.
- [ ] Reflection, resource, proxy, JNI, and serialization metadata checked.
- [ ] Build-time class initialization and static state audited.
- [ ] Tracing agent run across a sufficiently representative workload if needed.
- [ ] Build time, peak RAM, and executable size measured.
- [ ] Error paths and rare features tested.

### Measuring and Operating

- [ ] HotSpot and Native Image baselines collected with identical workloads.
- [ ] Cold start, first request, and steady state measured separately.
- [ ] RSS/PSS and GC/runtime memory measured.
- [ ] Logging, metrics, profiling, and crash diagnostics verified.
- [ ] Tested on production-like containers/hosts.
- [ ] Benefits, trade-offs, and rollback path documented.

## 16. Key Points to Remember

- HotSpot JIT compiles code at runtime after collecting profiles; warm-up and deoptimization are part of the execution model.
- Graal JIT can replace C2 inside HotSpot via JVMCI; the application remains a JVM application.
- GraalVM Native Image AOT analyzes reachability and builds a native executable at build time; standard executables do not run HotSpot tiered JIT.
- Native Image still includes runtime support, managed heap, threads, and garbage collection.
- Closed-world analysis requires sufficiently specifying code, reflection, resources, proxies, serialization, and JNI accesses.
- The tracing agent observes only executed code paths; metadata must be tested and reviewed.
- Build-time initialization can bake build-machine static state into the image; environment-dependent classes must initialize at runtime.
- PGO can guide the AOT compiler using pre-collected profiles; it is not runtime JIT.
- Native Image is often worth considering for CLIs, short jobs, or cold-start-sensitive workloads; HotSpot JIT usually fits long-lived services, dynamic code, and peak throughput.
- Comparisons must separate cold start, first request, steady state, RSS/PSS, and build cost under identical conditions.
- Native binaries depend on target platforms; diagnostics and GC flags must be verified against the exact GraalVM version.

Start from the workload and SLO rather than picking a technology by name. If you need a runtime that adapts to profiles and loads code dynamically, HotSpot JIT—potentially with Graal JIT—is usually the natural choice. If you need fast-starting executables, a relatively static classpath, and can manage per-target metadata/builds, Native Image is worth testing. The final decision must rest on cold/warm benchmarks, actual footprint, compatibility tests, and operational cost.

## 17. References

- [GraalVM Native Image — Reference Manual](https://www.graalvm.org/latest/reference-manual/native-image/) — build model, reachability, and runtime.
- [GraalVM Native Image — Reachability Metadata](https://www.graalvm.org/latest/reference-manual/native-image/metadata/) — reflection, resources, proxies, and JNI metadata.
- [GraalVM Native Image — Tracing Agent](https://www.graalvm.org/latest/reference-manual/native-image/metadata/AutomaticMetadataCollection/) — collecting metadata from observed code paths.
- [JEP 243: Java-Level JVM Compiler Interface](https://openjdk.org/jeps/243) — interface integrating compilers like Graal with the JVM.
- [JDK Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recording and event data in the JVM.
