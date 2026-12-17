# Comparing Interpreted, JIT, and Ahead-of-Time Execution

## Lesson Objectives

After this lesson, you can:

- Describe how the JVM interprets bytecode and how the JIT converts hot code segments into machine code.
- Explain why HotSpot typically combines an interpreter with multiple compilation tiers rather than picking a single mode.
- Understand profiling, warm-up, OSR, speculative optimization, and deoptimization in the JIT process.
- Distinguish compiling Java source code into bytecode from ahead-of-time (AOT) compilation into machine code.
- Explain the AOT model of GraalVM Native Image and limitations imposed by reachability analysis.
- Compare interpreter, JIT, and AOT across startup time, throughput, latency, memory, and flexibility.
- Design fair measurements for cold start, warm-up, and steady-state performance.
- Use JFR, compilation logs, and benchmarks to justify an appropriate runtime choice.

## 1. From Java source code to CPU instructions

A CPU executes instructions for a specific machine architecture. Java source code is not executed directly by the CPU. In the common Java workflow, `javac` compiles source code into bytecode inside `.class` files; the JVM or a runtime tool then executes that bytecode appropriately.

Three execution approaches must be distinguished:

- **Interpretation:** the interpreter reads bytecode and executes the semantics of each instruction using JVM runtime code.
- **Just-In-Time (JIT) compilation:** the JVM selects frequently executed methods or code regions, compiles them into machine code while the application runs, and executes that machine code.
- **Ahead-Of-Time (AOT) compilation:** a tool compiles code before the application runs, typically producing machine code or an executable for the target platform.

In a standard HotSpot JVM, an application starts with bytecode; the interpreter handles uncompiled code while the JIT gradually compiles hot portions. With AOT such as GraalVM Native Image, a build tool analyzes the application and builds a native executable prior to deployment.

```mermaid
flowchart TD
    A[Java source] --> B[javac]
    B --> C[Bytecode .class]
    C --> D[HotSpot JVM]
    D --> E[Interpreter]
    E --> F[Runtime profiling]
    F --> G{Code hot enough?}
    G -->|No| E
    G -->|Yes| H[JIT compiler]
    H --> I[Native machine code]
    I --> J[CPU executes]
    C --> K[AOT build tool]
    K --> L[Native executable]
    L --> M[Native image runtime]
    M --> J
```

The diagram depicts two common deployment paths. AOT does not necessarily eliminate all runtime work such as class initialization, object allocation, GC, thread scheduling, or cache initialization. It moves part or most of compilation work to build time.

## 2. Compiling Java to bytecode is not AOT native compilation

A common misconception is treating `javac` as an AOT compiler. `javac` primarily translates source code into JVM bytecode; it does not directly generate instructions for a specific CPU.

Example:

```bash
javac -d out src/com/acme/Main.java
```

This command creates class files in the `out` directory. Then:

```bash
java -cp out com.acme.Main
```

The JVM loads and executes the bytecode. Depending on the runtime, code can be interpreted, JIT-compiled, or both.

Several other tools are also frequently confused with AOT:

| Tool/mechanism | Main function | Produces native machine code for whole app? |
|---|---|---|
| `javac` | Java source to `.class` bytecode | No |
| HotSpot interpreter | Executes bytecode inside the JVM | Does not compile methods into separate native code |
| JIT compiler | Compiles hot code at runtime | Yes, on demand at runtime |
| GraalVM Native Image | Builds a Java app into a native executable | Yes |
| `jlink` | Builds a custom runtime image containing required modules | No; not a Java-to-native-code compiler |
| CDS/AppCDS | Shares or caches class metadata/data to aid startup and footprint | Not AOT compilation of all methods |

Bytecode remains an important intermediate format. It lets Java retain portability across platforms with compatible JVMs, while JIT or AOT can translate bytecode into a form tailored to the target platform.

## 3. Interpreted execution: what does the interpreter do?

The interpreter executes bytecode via a runtime control loop. Conceptually, it fetches the instruction at the current position, determines the operation required, executes it on the frame/operand stack, and advances to the next instruction.

Bytecode operations may include:

- Reading a local variable.
- Pushing a constant onto the operand stack.
- Performing addition or comparison.
- Calling another method.
- Accessing a field or array.
- Branching conditionally or returning from a method.

The interpreter does not wait for a method to be compiled into machine code before running. Thus, code can start executing as soon as classes are loaded, verified, and sufficiently linked.

### 3.1. Advantages of interpretation

- **Fast startup for rarely run code:** avoids paying native-code compilation costs for every method before use.
- **Portability/flexibility:** bytecode executes without generating separate executables per CPU architecture.
- **Profile collection:** the runtime can observe method invocation counts, loops, and appearing data types.
- **Practical for cold code:** methods called only a few times rarely warrant JIT compilation.

### 3.2. Costs of interpretation

The interpreter must decode and process bytecode at runtime. A single bytecode instruction may require multiple internal steps, type checks, runtime metadata lookups, or handler dispatch. For highly repetitive workloads, this cost is typically higher than running CPU-optimized native code.

The interpreter may also perform runtime checks more frequently than optimized machine code. However, one cannot assume every interpreted method is slower by a fixed ratio; results depend on workload, JVM, and code path.

### 3.3. The interpreter stays useful after the JIT is active

Even in a long-running application with many compiled methods, the interpreter can still handle:

- Rarely called methods.
- New code appearing long after startup.
- Code that was deoptimized and must resume from interpreter state.
- Code segments that do not meet compilation thresholds or are unsuitable for compilation.

Therefore, JIT does not mean the application's entire bytecode is converted into machine code.

## 4. JIT: compiling hot code at runtime

The JIT compiler observes runtime behavior and selects code worth compiling. Rather than compiling every method upfront, the JVM typically focuses on frequently invoked methods or loops executing many iterations.

A conceptual sequence:

1. The JVM loads classes and starts executing bytecode with the interpreter or pre-existing compiled code if present.
2. The runtime updates invocation counters, loop/back-edge counters, and profiles on data types or branches.
3. When code meets compilation criteria, the JVM submits a request to the compiler queue.
4. The JIT compiler analyzes bytecode and profiles, then emits machine code.
5. The JVM switches eligible invocations or loops to compiled machine code.
6. If optimization assumptions cease to hold, the JVM can deoptimize back to the interpreter or another code tier.

Threshold selection is not a simple constant. HotSpot adjusts decisions based on profiling level, call count, loops, compiler queue state, and runtime policy.

### 4.1. Hot code

A frequently called method can become a hot method. An inner loop can also become hot even if the enclosing method is invoked only a few times. The runtime tracks both method invocations and loop backward branches.

Example:

```java
static long checksum(int[] values) {
    long sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
```

If this method is invoked repeatedly on large arrays, the loop can become a hot spot. The JIT gets opportunities to optimize array accesses, bounds checks, additions, and control flow using runtime information.

### 4.2. Profiling during execution

Runtime profiles can record:

- Which methods are called frequently.
- Actual receiver types at call sites.
- Which branches are taken most often.
- Whether loops iterate many times.
- Certain characteristics of data and execution paths.

This information enables the JIT to optimize for the real workload. For instance, if a call site almost always receives receivers of one class, the JIT can devirtualize the call and inline the target method, guarded by an assumption check.

Profiles reflect what the JVM has observed. If production traffic shifts noticeably from warm-up or profile training, optimization assumptions may stop fitting.

## 5. Tiered compilation in HotSpot

HotSpot commonly combines the interpreter with multiple compilation tiers. Tiered compilation distributes work between a fast compiler and a more deeply optimizing compiler.

The commonly described tier model:

| Level | Execution mode | High-level role |
|---:|---|---|
| 0 | Interpreter | Begins bytecode execution and gathers partial profiles |
| 1 | C1, little or no profiling | Compiles fast to eliminate interpreter overhead |
| 2 | C1 with limited profiling | Collects profiles at moderate overhead |
| 3 | C1 with fuller profiling | Supplies profiles for subsequent optimization decisions |
| 4 | C2 optimizing compiler | Deeply optimizes hot and stable code |

This is the common HotSpot tiered compilation model; exact states and tier transitions depend on JDK, flags, and compiler policies.

### 5.1. C1 and C2

- **C1 (client compiler):** prioritizes fast compilation, generating better machine code than the interpreter at low compile cost. It also has varying profiling levels in tiered mode.
- **C2 (server optimizing compiler):** invests greater effort optimizing hot code, leveraging runtime profiles and applying deeper transformations.

Tiered compilation balances startup time, compilation cost, and steady-state performance. Code can compile at a lower tier first for early gains, then recompile at a more optimized tier once profiles are trustworthy.

### 5.2. Compiler threads and compilation queues

The JIT typically runs compiler threads concurrently with application threads. When a method becomes hot enough, the JVM enqueues a compilation request. Compiler threads analyze the method and emit machine code; application threads keep running existing code while compilation proceeds whenever possible.

If the compilation queue backs up or compilers consume heavy CPU, JIT activity can affect startup, throughput, or tail latency. The JIT also consumes memory for compiler data structures and the code cache.

### 5.3. Code cache

Machine code produced by the JIT is stored in the JVM's code cache. The code cache has bounded size managed by runtime policies. If the code cache fills or approaches capacity, the JVM may throttle or stop compiling additional methods, causing performance to fall below expectations.

When suspecting code cache pressure, inspect compilation logs, JFR/compiler data, and JVM-provided code cache metrics. Do not enlarge the code cache solely because one compile was slow; confirm the code cache is actually full or exhibiting related warnings.

## 6. Common JIT optimizations

The JIT can optimize using bytecode, type information, profiles, and guarded assumptions.

### 6.1. Method inlining

Inlining replaces a method call with the callee's body at the call site. It eliminates call/return overhead and unlocks inter-procedural optimizations.

```java
static int twice(int value) {
    return value * 2;
}

static int calculate(int value) {
    return twice(value) + 1;
}
```

If `twice()` is small and suitable, the JIT can inline it into `calculate()`. The calculation can then be simplified into an equivalent expression.

Not every method is inlined. Size, call frequency, complexity, profiles, and compiler budgets all affect the decision.

### 6.2. Devirtualization and speculative optimization

Virtual or interface calls normally resolve implementations based on the receiver's runtime class. If a profile indicates a call site usually sees only one class, the JIT can emit a direct call path guarded by a receiver check.

If the guard fails because another class appears, the JVM falls back to a general path or deoptimizes compiled code. This is speculative optimization: the runtime optimizes for the common case while preserving correct handling for other cases.

### 6.3. Escape analysis and scalar replacement

The JIT analyzes whether an object escapes its usage scope. If an object does not need to exist as an observable heap object, the compiler can replace its fields with individual scalar values and eliminate the allocation.

```java
record Pair(int left, int right) {}

static int sum(int a, int b) {
    Pair pair = new Pair(a, b);
    return pair.left() + pair.right();
}
```

Where appropriate, the JIT can scalar-replace `Pair`. This depends on the compiler, profiles, and analysis reach; do not assume every local object allocation is eliminated.

### 6.4. Lock elimination and loop optimizations

If the JIT proves a monitor is unnecessary in a given context, it can elide or optimize locking. The JIT can also perform loop unrolling, range-check elimination, constant folding, common subexpression elimination, and other transformations.

All optimizations must preserve observable Java semantics, including the Java Memory Model and exception semantics.

## 7. OSR: transitioning a running loop to compiled code

On-Stack Replacement (OSR) lets the JVM move an active frame—commonly a hot loop running in the interpreter—into a compiled code version without waiting for the method to be called again from the start.

For example, a method with a very long loop may start in the interpreter. Once back-edge counters show the loop is hot enough, the JVM requests OSR compilation. When native code is ready, the runtime transfers current execution state to the OSR version at the matching point in the loop.

OSR matters for workloads where a method is called once yet loops millions of times. Tracking only method invocation counts would miss this kind of hotness.

OSR does not mean every loop compiles instantly; it still depends on profiling, thresholds, and compiler policy.

## 8. Deoptimization: when optimized code no longer fits

The JIT can rely on assumptions such as:

- A call site predominantly receives one class.
- A branch rarely executes.
- A class hierarchy has no new subclasses altering dispatch.
- An object does not escape the method.

If an assumption ceases to hold, the JVM must preserve correctness. It can deoptimize compiled code, restore state suitable for the interpreter or another code tier, and resume execution.

This process can involve:

1. Detecting that a guard or assumption is no longer valid.
2. Stopping at a safe point and resolving frame state.
3. Restoring local variables, operand stack, and needed logical state.
4. Transitioning to the interpreter or another code version.
5. Potentially collecting updated profiles and recompiling with better assumptions.

Deoptimization ensures speculative optimizations never yield wrong results. Some deoptimizations are normal behavior in an adaptive runtime; deep investigation is needed only when they happen frequently and degrade performance.

## 9. Warm-up and performance over time

JVM applications can exhibit different performance across cold start, warm-up, and steady state.

| Phase | Typical characteristics | Metrics to monitor |
|---|---|---|
| Cold start | JVM starts, loads classes, initializes, interpreter runs initial code | Time-to-first-request, startup time, RSS |
| Warm-up | Profiles accumulate, methods compile across tiers, app caches warm up | Compilation activity, latency over time, CPU |
| Steady state | Workload stabilizes, many hot methods are optimized | Throughput, p95/p99, allocations, GC, CPU |
| After workload shift | Old profiles may cease representing traffic; code may deoptimize or recompile | Compilation/deoptimization, latency, CPU |

### 9.1. Warm-up is not solely JIT

Initial latency can also stem from:

- Class loading and class initialization.
- DNS, database connections, or HTTP clients.
- Creating thread pools and internal caches.
- Reading configuration, resources, or schemas.
- JIT compilation and code cache initialization.
- GC and object allocations during startup.

Thus, a slow-starting app is not automatically caused by the JIT. Measure each component separately.

### 9.2. Warm-up benchmarks need realistic workloads

If a benchmark warms up with data differing from production, profiles may steer the JIT toward optimizing the wrong paths compared to real traffic. Keep input sizes, runtime type distributions, branch ratios, cache hit/miss rates, and concurrency close to the scenario being evaluated.

For server applications, separate first-request latency, warm-up request latency, and post-stabilization latency. A whole-run average can conceal high initial tail latency.

## 10. AOT: compiling before the application runs

AOT translates code to machine code during the build phase. When the application launches, the runtime does not need the JIT to compile all methods as HotSpot normally does.

A well-known example in the Java ecosystem is GraalVM Native Image. The tool analyzes the application and its dependencies, identifies code reachable from entry points, and generates a native executable for the target platform.

### 10.1. High-level Native Image pipeline

1. The build tool gathers class files and dependencies.
2. Native Image performs reachability analysis to determine classes, methods, fields, and resources that may be needed.
3. The tool performs optimizations and compiles into machine code for the target OS/architecture.
4. The executable is packaged with required runtime components.
5. At runtime, the process initializes the native image runtime and executes compiled code.

This model differs from HotSpot JIT. Native Image does not wait for a method to get hot at runtime to compile it as tiered JIT normally does.

### 10.2. Building a native executable

With a configured project and `native-image` tool available:

```bash
native-image -cp out com.acme.Main app
```

The illustrative command builds an executable named `app` from classpath `out` and main class `com.acme.Main`. Exact syntax, build flags, and dependency requirements vary by GraalVM version and project structure.

Run the executable on the corresponding OS:

```bash
./app
```

Native executables typically depend on the build platform's OS, CPU architecture, ABI, and native libraries. You cannot take a Linux x64 binary and run it directly on Windows or ARM.

### 10.3. Closed-world assumption and reachability

Native Image generally relies on a closed-world assumption: the tool needs to know most code the application may use at build time. It traces entry points and reference paths to decide what to include in the image.

This creates challenges for dynamic features such as:

- Reflection using class/method names derived from runtime input.
- Dynamic class loading.
- Proxies or bytecode generation.
- Resources accessed by dynamic names.
- JNI or service loading not fully inferable from a static call graph.

These features can still be supported by supplying reachability metadata or configuration suitable for your Native Image version. Without metadata, a class or resource may be omitted from the image even though runtime code intends to access it.

Therefore, migrating an application from JVM mode to Native Image requires checking reflection, resources, serialization, proxies, JNI, and service providers. Do not assume every framework works identically when compiled into a native executable.

### 10.4. Class initialization at build time versus runtime

Native Image can execute certain class initializers during build time or defer them to runtime depending on tool configuration and policies. This affects static state, timestamps, random seeds, environment variables, sockets, and environment-dependent resources.

If an initializer runs at build time, generated values are baked into the image and carried into deployment environments. Environment-specific data such as credentials, hostnames, current timestamps, or system connections must not be accidentally frozen into the image.

Explicitly verify which classes should initialize at build time versus runtime according to Native Image documentation. Test the executable in an actual deployment environment rather than checking only that the build succeeded.

## 11. Profile-Guided Optimization for AOT

The JIT has the advantage of observing profiles in real runtime execution. Traditional AOT must commit to optimization decisions before observing full production workloads.

Profile-Guided Optimization (PGO) helps bridge this gap:

1. Produce an instrumented build capable of collecting profiles.
2. Run the application with a representative workload.
3. Save profiles of execution paths, branches, and usage frequencies.
4. Use those profiles when creating the optimized AOT build.

PGO shows the compiler which code is important in the observed workload. However, if training profiles differ from production, results may fall short of expectations. Nor does PGO enable the binary to self-adapt to workload shifts after building.

## 12. Comparing interpreter, JIT, and AOT

| Criterion | Interpreter | JIT | AOT native image |
|---|---|---|---|
| When bytecode is processed | At runtime | At runtime, on demand | Before the application runs |
| Native machine code | Interpreter is JVM machine code executing bytecode; no per-method native code | Yes, for compiled methods/code segments | Yes, pre-generated inside executable |
| Startup for rarely run code | Can be fast since methods need no compilation | May incur initial profiling/compilation cost | Often has startup advantage depending on app and runtime initialization |
| Warm-up | No warm-up needed to compile methods | Typically has warm-up due to profiling and JIT | No standard tiered JIT warm-up; caches and initialization can still warm up |
| Steady-state throughput | Typically lower than optimized JIT code on hot workloads | Can be very high thanks to runtime profiles | Depends on compiler, PGO, and workload; not automatically faster or slower |
| Workload adaptation | Interpreter runs bytecode via general paths | Can profile, recompile, and deoptimize | More limited post-build; PGO requires rebuilding to update profiles |
| Reflection/dynamic loading | Per JVM and class loader capabilities | Per JVM and class loader capabilities | Requires reachability metadata/configuration for many dynamic cases |
| Runtime resources | Uses JVM runtime | Uses JVM, compiler threads, and code cache | Uses native image runtime; no standard HotSpot tiered JIT |
| Portability | Bytecode runs on compatible JVMs | Bytecode and platform-adaptive JIT | Binary tied to target OS/architecture/ABI |
| Build cost | Mainly compiling source to bytecode | JIT cost occurs at runtime | Native build can consume substantially more CPU and time |

No single approach wins in every situation. The choice depends on cold-start requirements, steady-state throughput, tail latency, application dynamism, memory footprint, deployment environment, and operational capabilities.

## 13. JIT and AOT can coexist in an ecosystem

The terms JIT and AOT describe compilation timing, not necessarily a single product name.

- HotSpot JVM typically uses an interpreter and tiered JIT compilation.
- The Graal compiler can operate as a JIT compiler inside an appropriate JVM runtime.
- GraalVM Native Image uses an AOT toolchain to generate native executables.
- Some runtimes or platforms combine precompiled code with an interpreter/JIT for other code portions.

Do not confuse the Graal JIT compiler with GraalVM Native Image. One is a compiler operating inside a JVM runtime; the other is a native-executable build tool.

## 14. Measuring and comparing performance fairly

A meaningful comparison must specify whether cold start, warm-up, or steady state is being compared. Never compare an already warmed-up JVM run against the first launch of a native executable to judge overall performance.

### 14.1. Metrics to collect

| Metric | Meaning |
|---|---|
| Startup time | Time from launch until application readiness |
| Time to first response | Time until first useful response |
| Warm-up duration | Time for performance to stabilize |
| Throughput | Operations/requests completed per second |
| p50/p95/p99 latency | Latency distribution, especially tail latency |
| CPU utilization | CPU cost of application and compilation/runtime |
| RSS/peak memory | Resident memory of the process over time |
| Heap/GC | Heap occupancy, allocation rate, GC frequency, and pauses |
| Binary/image size | Size of deployment artifact |
| Build time | Cost of producing the AOT artifact |

### 14.2. Separating cold start from steady state

To measure startup:

1. Launch a fresh process for each measurement.
2. Use the exact same readiness definition and startup workload.
3. Record process start, readiness, and first-response timestamps.
4. Repeat multiple times, reporting median and distribution instead of picking only the best run.

To measure steady state:

1. Run the workload long enough for the JVM to complete warm-up and the app to stabilize.
2. Measure in a separate window without mixing startup into steady-state figures.
3. Keep inputs, concurrency, data, network, and dependencies identical.
4. Repeat across multiple processes/forks to avoid drawing conclusions from a single run.

### 14.3. JMH for JVM microbenchmarks

JMH fits comparing small methods or operations on the JVM. Use representative warm-up, measurement, forks, and parameters; avoid custom benchmarks using only `System.nanoTime()`.

A JMH benchmark on the JVM does not automatically represent Native Image application performance. When comparing native executables, use a harness or load test running the native process with the same data and measurement method. If using JMH in Native Image, check how building and the harness operate in that toolchain version.

### 14.4. Avoiding common biases

- Do not run the JVM with a heavy profiler on one run and native image without a profiler on another.
- Do not compare two binaries built with different compiler flags or libraries without documenting differences.
- Do not extrapolate production throughput from an overly tiny workload.
- Do not ignore build-time CPU and memory if CI/build servers are constrained.
- Do not report a single fastest startup as representative.
- Do not compare binaries across different hardware or OSes and attribute all differences to JIT/AOT.

## 15. Observing JIT in HotSpot

### 15.1. Compilation logs

HotSpot can print compilation details via:

```bash
java -XX:+PrintCompilation -jar application.jar
```

Depending on JDK, unified logging can also provide compilation logs:

```bash
java -Xlog:jit+compilation=debug -jar application.jar
```

Available tags and log levels depend on JVM version; run `java -Xlog:help` to check. Compilation logs reveal which methods compiled, levels, or related info, though detailed output varies by version.

To inspect inlining decisions in HotSpot, use diagnostic options:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -XX:+PrintCompilation -jar application.jar
```

These options help investigate compilers but can generate huge logs and affect measurements. Do not leave them continuously enabled in production without evaluating overhead.

### 15.2. Java Flight Recorder

JFR can record events related to compilation, threads, CPU, allocations, and GC. Example:

```bash
jcmd <pid> JFR.start name=jit-diagnosis settings=profile duration=60s filename=jit-diagnosis.jfr
```

After recording, view summary:

```bash
jfr summary jit-diagnosis.jfr
```

Open the recording in Java Mission Control to inspect compiler activity, compilation timing, threads, and CPU around warm-up. Event names and detail levels vary by JDK, recording template, and event configuration.

JFR is valuable for correlating compilation with workloads, though it does not replace controlled benchmarks. Recordings show what the JVM did; benchmarks show how fast and resource-efficient two approaches complete the workload.

### 15.3. Checking compilers and code cache

When suspecting the JIT is falling behind the workload, check:

- Is the compilation queue growing or are compiler threads busy for extended periods?
- Is the code cache reaching its limit?
- Are hot methods compiling at expected tiers?
- Are deoptimizations or recompilations happening densely?
- Is significant CPU consumed by compiler threads during startup?

Supported `jcmd` commands depend on the JDK. Run `jcmd <pid> help` to see commands exposed by the running JVM, then select appropriate compiler/code cache commands rather than assuming all JDKs share identical commands.

## 16. When to prefer each approach

### 16.1. When the interpreter plays a major role

The interpreter is the foundational component for starting bytecode execution and handling rarely run code. It also benefits runtimes needing flexible execution and initial profile collection.

In HotSpot applications, "interpreter only" is rarely needed in production. Interpreted-only mode fits testing, research, or special scenarios; it does not normally represent default performance configuration.

### 16.2. When JIT fits well

JIT typically fits:

- Long-running services with repetitive workloads and clear hot paths.
- Applications needing adaptation to actual runtime data and types.
- Systems using reflection, dynamic class loading, or frameworks heavily reliant on the JVM runtime.
- High-throughput workloads where warm-up cost amortizes over the process lifetime.

In return, you accept warm-up duration, compiler CPU, code cache, and performance fluctuations when profiles change.

### 16.3. When AOT/Native Image fits well

AOT native image is worth considering when:

- Startup and time-to-first-response are critical requirements.
- The app runs as short jobs, command-line tools, functions, or scale-to-zero services.
- Dependencies and code paths can be fully analyzed/declared.
- Deployment environments control OS, architecture, and native dependencies.
- Build/test effort can be invested to configure reflection, resources, and dynamic features.

In return, builds can be slower and more resource-intensive; binaries are platform-bound; dynamic loading is constrained by reachability; and steady-state throughput and memory footprint must be measured rather than assumed.

### 16.4. Workload-driven decision guide

| Context | Initial evaluation direction |
|---|---|
| Service running continuously for hours/days | Measure HotSpot JIT steady state and tail latency |
| CLI running a few seconds per invocation | Measure startup and consider native image |
| Scale-to-zero function needing fast first response | Compare time-to-first-response of JVM vs. AOT |
| Framework heavily using reflection/dynamic proxies | Verify reachability metadata before choosing Native Image |
| Workload shifting types and data continuously | JIT holds runtime-profile advantage; still benchmark |
| App needing small binary for minimal container image | Measure real native image size and runtime footprint |
| Build pipeline with strict CPU/time caps | Account for AOT build cost and artifact caching |

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| `javac` produces native machine code | `javac` produces JVM bytecode; AOT native compilation is a separate step |
| The JVM either only interprets or only uses JIT | HotSpot typically combines an interpreter and tiered JIT |
| The JIT compiles every method | The JIT prioritizes hot code; cold code can continue being interpreted |
| JIT is always faster from the very first request | Profiling and compilation cost time; warm-up can make initial latency higher |
| A method gets hot only from many invocations | Hot loops can also trigger OSR even if the method is called rarely |
| Deoptimization is a JVM bug | It is a valid mechanism preserving semantics when optimization assumptions change |
| AOT has no runtime initialization or GC | Native images still have a runtime, object allocation, GC, and required initialization |
| AOT is always faster than JIT | Results depend on workload, PGO, compiler, and measurement goals |
| Native Image is HotSpot minus the interpreter | Native Image has its own runtime and build model, not standard HotSpot tiered JIT |
| `jlink` is an AOT compiler | `jlink` builds a custom runtime image; it does not compile all Java code to native code |
| CDS/AppCDS is JIT or AOT | CDS caches/shares class metadata; it does not replace method compilation |
| Fast startup means high throughput | Startup, warm-up, steady-state throughput, and tail latency are distinct metrics |

## 18. Post-lesson self-check

1. What type of artifact does `javac` produce and why is it not AOT native compilation?
2. How does the interpreter execute bytecode and why is it useful for cold code?
3. What types of runtime information does the JIT use to identify hot code?
4. How does tiered compilation balance C1 and C2 costs?
5. What scenario does OSR solve that invocation counters alone might miss?
6. Why might the JIT deoptimize an already-compiled method?
7. Why do JVM benchmarks require warm-up and multiple forks?
8. What does Native Image use reachability analysis to decide for the executable?
9. Why might reflection or dynamic resource loading need metadata when building a Native Image?
10. Distinguish JIT, the Graal JIT compiler, and GraalVM Native Image.
11. When comparing JVM and native executables, why measure cold start and steady state separately?
12. A service running for days has high throughput but slow startup; which metrics would you measure before choosing JIT or AOT?

## Key takeaways

The interpreter executes bytecode immediately without compiling each method to dedicated machine code. The JIT observes workloads, profiles hot code, and compiles it at runtime; HotSpot typically uses tiered compilation, OSR, and deoptimization to balance startup with long-term performance. AOT converts code into a native executable before execution; GraalVM Native Image is one example and requires reachability analysis for dynamic features. `javac` produces only bytecode, while `jlink` and CDS are not AOT native compilers. Compare approaches according to exact goals: cold start, time-to-first-response, warm-up, throughput, p95/p99, CPU, memory, GC, binary size, and build cost. Choose only after measuring the same workload and environment, while checking reflection, dynamic loading, and operational constraints of the application.
