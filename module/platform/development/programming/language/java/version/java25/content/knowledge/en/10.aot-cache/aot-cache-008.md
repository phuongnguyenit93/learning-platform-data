# Impact of classpath, module path, class loaders, and dynamically generated classes

> **Chapter:** AOT cache  
> **Module scope:** `JAVA_VERSION_JAVA25` — exploring Java 25 capabilities still valuable in modern Java development, including compact source files, module imports, `ScopedValue`, the Key Derivation Function API, AOT cache, JFR, and JDK upgrade evaluation.  
> **Goal:** Understand why the AOT cache depends on **how the application is launched**, **classpath/module path**, **class loaders**, and **classes generated at runtime**; know how to organize training, build caches, deploy, and check reuse coverage.
>
> **Version milestone:** This lesson uses the AOT cache workflow finalized in JDK 25 via JEP 514 and JEP 515. APIs/flags are documented per JDK 25; the end notes differences introduced in JDK 27 so older flags are not copied blindly onto newer runtimes. Focus exclusively on the current AOT cache rather than using legacy manual AppCDS workflows as the main guide.

HotSpot's AOT cache reduces repeated work at startup and warmup by recording loaded/linked classes, certain shareable heap objects, and method profile information from a training run. On subsequent launches with a matching cache, the JVM can use the prepared data instead of repeating every step from scratch.

However, the cache **is not a complete copy of the application**. It is bound to a specific packaging/launch configuration and covers only components fitting JVM constraints. Changing JARs, the module graph, JDK, operating system, CPU, or class loaders can prevent the cache from being used. Dynamically generated runtime classes also require separate consideration.

## 1. What does the AOT cache store and not store?

Three JEPs form the modern AOT workflow:

| JEP | Release | Role |
|---|---:|---|
| **483 — Ahead-of-Time Class Loading and Linking** | JDK 24 | Establishes caching of loaded and linked classes, along with shareable application data |
| **514 — Ahead-of-Time Command-Line Ergonomics** | JDK 25 | Simplifies cache creation, supporting common flows with a single `-XX:AOTCacheOutput` command |
| **515 — Ahead-of-Time Method Profiling** | JDK 25 | Records method execution profiles during training so the JIT has data earlier when the app starts |

In JDK 25, the AOT cache combines two benefit groups:

- **Class loading/linking:** eligible classes are prepared beforehand, reducing re-loading, verification, and re-linking work at JVM startup.
- **Method profiling:** execution data from training tells the JIT early which methods are hot so it can start optimizing sooner, instead of waiting to collect enough profiles during the production run.

`JEP 515` **does not turn the application into a native executable** and does not mean all JIT machine code is saved verbatim for subsequent runs. The JVM still performs JIT compilation at runtime; the improvement is providing profiles earlier.

### Three deployment phases

```mermaid
flowchart LR
    A[Training run<br/>representative workload] --> B[AOT configuration<br/>.aotconfig]
    B --> C[Assembly<br/>build cache]
    C --> D[AOT cache<br/>.aot]
    D --> E[Production run<br/>matching JDK]
    E --> F[Earlier class loading/linking<br/>and JIT warmup]
```

| Phase | Activity | What to control |
|---|---|---|
| **Training** | Run the app with a representative workload, collecting used classes and execution profiles | Exact artifact, classpath/module path, JVM flags, and business flows |
| **Assembly** | Use training configuration to create the cache file | Same JDK release, OS/CPU, and compatible parameters |
| **Production** | Run the app with the AOT cache | Preserve matching launch method; monitor logs confirming cache load |

**Training does not mean starting the app and exiting immediately.** If production regularly calls reporting APIs, connects to databases, loads plugins, or processes key requests yet training never exercises those branches, the cache will lack useful data. The app can still run normally and load classes the usual way when needed, though AOT gains will be lower.

### How does AOT cache differ from Native Image and JIT?

| Mechanism | When prepared | Output | JVM/JIT at runtime |
|---|---|---|---|
| **AOT cache (Project Leyden)** | Training/assembly before production run | Cache of classes, shareable heap data, and method profiles | Still the JVM; JIT continues optimizing |
| **Standard JIT** | While the application runs | Native code for hot methods based on runtime profiles | Collects profiles and compiles on its own |
| **Native Image** | Build time | Native executable per GraalVM Native Image model | Does not run HotSpot JIT like a standard JVM app |

The AOT cache fits when you want startup/warmup improvements while keeping the JVM execution model. It does not automatically convert a project to native image and does not remove runtime testing needs.

## 2. The cache is bound to how the application is launched

According to JDK 25 `java` documentation, an AOT cache depends on the combination of:

1. **Application**, represented via `-classpath`, `-jar`, or `--module-path`.
2. **JDK release** used to create the cache.
3. **Operating system and CPU architecture**.

If any of these foundational elements change, rebuild the cache. Thus, `app.aot` is not a shared artifact for every build, every JDK, and every deployment environment.

### Three corresponding launch modes

| Launch mode | Example | What forms application identity |
|---|---|---|
| **Classpath** | `java -cp "app.jar:lib/a.jar:lib/b.jar" com.acme.Main` | Classpath list and class resolution order |
| **Executable JAR** | `java -jar app.jar` | Specified JAR; manifest sets entry point and other classpath settings are ignored per `-jar` rules |
| **Named module** | `java --module-path mods -m com.acme.app/com.acme.Main` | Module path, module graph, and module/main-class selection |

Training and production must use the same launch model. If training runs via `-cp` while production switches to `-jar` or `--module-path`, do not assume the old cache remains valid merely because the source code is identical.

## 3. Classpath: how do JAR order and dependency contents affect the cache?

The classpath is not just a list of libraries. It determines which class is found first when multiple JARs contain the same binary name, so changing the classpath can alter the actual class the JVM loads and links.

### 3.1. Keep JAR list and order stable

Suppose an application has the layout:

```text
deployment/
  app.jar
  lib/
    core.jar
    json.jar
    jdbc.jar
```

Training on Linux/macOS:

```bash
java -XX:AOTCacheOutput=app.aot \
  -cp "app.jar:lib/core.jar:lib/json.jar:lib/jdbc.jar" \
  com.acme.Main
```

Production using the exact same classpath order:

```bash
java -XX:AOTCache=app.aot \
  -cp "app.jar:lib/core.jar:lib/json.jar:lib/jdbc.jar" \
  com.acme.Main
```

On Windows, the classpath separator is `;` instead of `:`. The commands above are standard classpath examples, not mandatory packaging syntax for every framework.

**Why does order matter?**

- If two JARs share a class name, classpath order determines which version loads.
- Upgrading a dependency version can change bytecode, method signatures, constant pools, or linking.
- Adding/removing JARs can alter class resolution and which classes load during training.
- Wildcards like `lib/*` leave JAR expansion order unguaranteed; when caches need reproducibility, use a deterministic dependency list generated by your build tool.

JDK documentation ties the cache to the application/launch path. Spring Framework's AOT cache guide recommends matching the training classpath, preferring explicit JAR lists, and avoiding empty/class directories or wildcards in Spring scenarios needing stable caches. When deploying a framework, also consult that framework's packaging guide.

### 3.2. Small changes that can invalidate the cache

| Change | Potential impact | How to handle |
|---|---|---|
| Upgrading `json.jar` to another version | Class bytes and dependency graph change | Build a new cache matching dependency lock/build |
| Swapping order of `core.jar` and `json.jar` | May change resolved class on name collisions | Keep training order; rebuild if changed |
| Adding monitoring library to classpath | Can alter class loading and agent behavior | Rebuild cache and check agent compatibility |
| Switching `-cp app.jar:lib/*` to `-jar app.jar` | Launch model and class loading may change | Retrain with the exact production command |
| Using class directory in dev vs. JAR in production | Artifact layout no longer matches | Train on the released artifact |
| Rebuilding JAR at same path with new contents | Path matches yet class bytes changed | Build a new cache; do not rely on filenames |

**Safe practice:** tie the AOT cache to a specific build artifact. In CI/CD, build the cache after the JAR is packaged with a fixed checksum/version; when dependencies or artifacts change, regenerate the cache.

## 4. Module path: the module graph is also part of the cache environment

JPMS applications can be launched via `--module-path`:

```text
modular-app/
  mods/
    com.acme.app.jar
    com.acme.persistence.jar
    com.acme.reporting.jar
```

Training:

```bash
java -XX:AOTCacheOutput=modular-app.aot \
  --module-path mods \
  --module com.acme.app/com.acme.Main
```

Production:

```bash
java -XX:AOTCache=modular-app.aot \
  --module-path mods \
  --module com.acme.app/com.acme.Main
```

In this example, `com.acme.app` reads module dependencies declared in `module-info.java`. The cache must be created with a module path and module configuration matching production.

### 4.1. Module changes requiring re-evaluation

- Adding/removing a modular JAR on the module path.
- Changing a module JAR's version or contents.
- Editing `module-info.java`, such as `requires`, `requires transitive`, `exports`, or `opens`.
- Changing root modules with `--add-modules`.
- Changing how the main module/class is selected.
- Changing module upgrade/patch options.

Module resolution determines which types can be found and linked. For CDS/AOT class linking, JDK documentation also warns that module flags like `--add-modules` must remain consistent between archive creation and usage; options such as `--patch-module`, `--upgrade-module-path`, or `--limit-modules` can prevent CDS from being used. Since AOT caches build on CDS/AOT linking mechanisms, check logs rather than assuming the cache still applies.

### 4.2. Do not confuse module path with classpath

| Property | Classpath | Module path |
|---|---|---|
| Search unit | Directory, JAR, ZIP | Named module (modular JAR or appropriate module directory) |
| Dependency structure | Driven mostly by classpath order and class loaders | Module readability, exports, and module resolution |
| Entry point | Main class or `-jar` | `-m/--module` and main class |
| AOT impact | Determines classes and resolution order | Determines module graph and readable classes/modules |

Do not switch a project from classpath to module path after training while keeping the same cache. Retrain with the actual module launch command.

## 5. Class loaders determine which classes can be cached

A Java class is not identified by its binary name alone. A class's runtime identity is tied to its **binary name and defining class loader**. Two classes with the same name defined by two different loaders can be two distinct types in the JVM.

Conceptual example:

```java
Class<?> first = loaderA.loadClass("com.acme.Plugin");
Class<?> second = loaderB.loadClass("com.acme.Plugin");

System.out.println(first.getName().equals(second.getName()));
System.out.println(first == second);
```

If both loaders independently define two classes, the output can be:

```text
true
false
```

This matters for the AOT cache because JEP 483 focuses on classes loaded from the classpath/module path/JDK by **the JDK's built-in class loaders**. The JEP's scope does not include caching every class defined by **user-defined class loaders**.

### 5.1. Architectures most noticeably affected

| Architecture | How classes load | Expected impact |
|---|---|---|
| Standard classpath/JAR app | System/application class loader | Fits AOT cache scope well |
| JPMS app on module path | Built-in loaders per module resolution | Can benefit if module path and graph are stable |
| Plugin framework creating a class loader per plugin | User-defined class loaders | Plugin classes fall outside JEP 483 cache scope |
| Application server isolating deployments with separate loaders | Per-application loaders | Cache may only aid JDK/parent-loader parts, not classes defined by per-app loaders |
| Script engine/compiler loading classes from dynamic bytecode | Custom loaders or `defineClass` mechanisms | Do not assume generated classes will be cached |
| IDE/build tool creating loaders per project/compiler | Multiple loaders and changing classpaths per project | Benefits may be confined to core built-in-loader classes |

Example with a plugin architecture:

```mermaid
flowchart TD
    A[System / Application ClassLoader] --> B[Core application classes]
    A --> C[Plugin manager]
    C --> D[Custom ClassLoader A]
    C --> E[Custom ClassLoader B]
    D --> F[Plugin A classes]
    E --> G[Plugin B classes]
    B --> H[AOT cache can store eligible classes]
    F --> I[Custom-loader classes outside cache scope]
    G --> I
```

If an application spends most of its startup on core classes, the AOT cache can still help there. But if the heaviest part is loading hundreds of plugins via custom loaders, do not expect the AOT cache to eliminate that cost.

### 5.2. Why can't we just compare class names?

A class loader can:

- Fetch classes from varied sources (JARs, directories, network, or generated bytecode).
- Apply custom delegation policies.
- Define the same binary name in distinct runtime namespaces.
- Transform bytecode before calling `defineClass`.
- Manage separate lifetimes and class unloading for class groups.

The AOT cache must ensure a class used in production matches the class recorded in training. A class with the same name but a different defining loader or bytecode cannot be treated as the same class identity.

## 6. Dynamically generated classes: proxies, lambdas, hidden classes, and runtime bytecode

Many frameworks create classes while the application runs:

- JDK dynamic proxies for interfaces.
- CGLIB/Byte Buddy proxies for classes or methods.
- ORMs generating proxy/lazy-loading types.
- Dependency injection/AOP creating subclasses or interceptors.
- Script engines/compilers generating classes from user code.
- Plugin frameworks generating classes or loading bytecode from external sources.
- Lambdas/metafactories creating implementation classes via runtime mechanisms.

Do not lump everything into a blanket claim that “the AOT cache cannot cache dynamically generated classes.” Distinguish **which class loader defines the class**, **when the class is created**, and **whether that execution path ran during training**.

### 6.1. Three questions to classify them

| Question | If the answer is… | Consequence |
|---|---|---|
| Is the class defined by a built-in loader or custom loader? | Custom loader | Outside JEP 483's class-caching target |
| Does the class exist / get created during training? | Created only in production | No training class data available to store in cache |
| Can the exact same class/proxy be recreated deterministically with the same loader, interfaces, and config? | Not deterministic | Do not rely on cache for that class; check compatibility |

### 6.2. Proxy example

Suppose a framework creates a proxy for `PaymentService` at startup:

```java
interface PaymentService {
    Receipt pay(long amount);
}

// Framework creates proxy/interceptor when application context starts.
PaymentService service = proxyFactory.create(PaymentService.class);
```

If the proxy is created and defined by a custom class loader, the proxy class lies outside JEP 483's cache scope. Core interfaces and library classes loaded by built-in loaders can still benefit; the proxy is recreated at runtime.

If a framework creates a proxy via a JDK-supported mechanism with a built-in loader during training, certain proxy paths may be prepared beforehand depending on specific JDK capabilities. Even so, do not generalize this into a guarantee for every proxy, generated class, or framework. Verify via logs and benchmarks on your real application.

### 6.3. Lambdas and `invokedynamic`

Lambdas are commonly implemented via `invokedynamic` and `LambdaMetafactory`. AOT class linking can pre-resolve certain `invokedynamic` linkages when creating the cache. This can reduce linking work at runtime, though it does not mean every lambda/hidden class is stored identically to a regular class.

For lambdas or proxies created only on a branch never executed in training, corresponding linking data may remain unprepared. The JIT/JVM still handles them via normal runtime paths.

### 6.4. Bytecode instrumentation and agents

Some Java agents use JVMTI or instrumentation to modify class bytes as classes load. If production bytecode differs from training bytecode, the cache may become incompatible. JDK documentation explicitly notes that certain JVM options/agents intervening in class loading can prevent the cache from loading.

Do not remove monitoring/security agents solely to force a cache to work. Test the real configuration; if an agent renders the cache incompatible, run production in `auto` mode so the app continues operating without the cache.

## 7. Training must reflect production execution paths

JEP 515 adds method profiling, so training quality affects both class caching and warmup gains.

A good training run should represent:

- Realistic startup paths: dependency injection, configuration, serializers, logging, and infrastructure connections.
- Common post-startup flows: popular APIs, batches/jobs, queries, and data processing.
- Hot methods valuable during warmup.
- Modules and libraries actually deployed.

Avoid training with test workloads unlike production. If training accidentally loads JUnit, devtools, mock frameworks, or diagnostic agents, the cache may bloat without aiding real execution paths.

### Comparing two different training runs

| Training A | Training B |
|---|---|
| Only runs health check and exits | Startup, health check, order API calls, simulated payments, report queries |
| Many production classes remain unloaded | Commonly used classes loaded during training |
| Few valuable method profiles | Profiles closer to real workload |
| Smaller cache but low coverage | Potentially larger cache, yet much closer to production behavior |

You do not need to touch every class in the application. The goal is a representative workload, not packing the entire classpath into the cache.

## 8. Creating and using an AOT cache with JDK 25 syntax

JEP 514 simplifies the common workflow. In JDK 25, a single `-XX:AOTCacheOutput` command can run training and trigger assembly after the training process exits.

### 8.1. Training with classpath

Suppose the application is packaged into JARs:

```bash
java -XX:AOTCacheOutput=app.aot \
  -cp "app.jar:lib/core.jar:lib/json.jar" \
  com.acme.Main
```

In this run:

1. The JVM runs the application and collects training data.
2. Trigger representative flows before the process exits.
3. Once training finishes, the JVM launches a second JVM process to assemble the cache.
4. Verify that `app.aot` was created.

`AOTCacheOutput` specifies cache output, not a config filename. If you want to specify a separate configuration file, use `-XX:AOTConfiguration` in the two-stage workflow.

### 8.2. Production with the same classpath

```bash
java -XX:AOTCache=app.aot \
  -cp "app.jar:lib/core.jar:lib/json.jar" \
  com.acme.Main
```

Keep JDK, OS/CPU, and classpath list consistent with training. Default `AOTMode=auto` uses the cache if compatible; otherwise, the JVM continues running without the cache.

### 8.3. Training with named modules

```bash
java -XX:AOTCacheOutput=app-module.aot \
  --module-path mods \
  --module com.acme.app/com.acme.Main
```

Production:

```bash
java -XX:AOTCache=app-module.aot \
  --module-path mods \
  --module com.acme.app/com.acme.Main
```

Keep the exact same module artifacts, module path, and module-resolution flags. If descriptors, module versions, root modules, or launch commands change, retrain and re-verify the module graph.

### 8.4. Using an executable JAR

You can build a cache with the `-jar` launch style:

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
```

Production:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

With `-jar`, the specified JAR is the source of application classes; other classpath settings are ignored per launcher rules. If a framework uses nested JARs and custom class loaders, read that framework's AOT packaging guide. For Spring Boot, Spring Framework documentation recommends using executable JAR unpacking support where needed to meet AOT cache/CDS class-loading requirements.

### 8.5. Training long-running servers

For server applications that do not exit on their own after handling a workload, you can use the explicit workflow:

1. Start training with `-XX:AOTMode=record` and `-XX:AOTConfiguration`.
2. Send representative traffic/workloads.
3. Stop recording via appropriate JDK tools, such as `jcmd` with `AOT.end_recording` on supported runtimes.
4. Run assembly using `-XX:AOTMode=create` with the recorded config file and output cache path.
5. Start production with `-XX:AOTCache`.

Illustrative two-stage example (process name, ports, and stop command depend on server implementation):

```bash
java -XX:AOTMode=record \
  -XX:AOTConfiguration=app.aotconfig \
  -cp "app.jar:lib/core.jar" \
  com.acme.Server
```

Once the training workload finishes and recording has ended, build the cache:

```bash
java -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCache=app.aot \
  -cp "app.jar:lib/core.jar"
```

In `create` mode, the application is not re-executed; the JVM reads the configuration file and assembles the cache. This helps when training servers must stay up long enough to receive traffic before building the cache.

## 9. Verifying cache usage

An existing `.aot` file does not prove production used it. Check JVM logs and measured performance.

### 9.1. Enable AOT logging

```bash
java -XX:AOTCache=app.aot \
  -Xlog:aot \
  -cp "app.jar:lib/core.jar:lib/json.jar" \
  com.acme.Main
```

`-Xlog:aot` shows whether the cache loaded or was skipped, along with compatibility reasons. This is the first diagnostic step when startup looks identical to uncached runs.

### 9.2. Fail-fast during testing

In JDK 25, use `-XX:AOTMode=on` to require the JVM to load the cache and exit if incompatible:

```bash
java -XX:AOTMode=on \
  -XX:AOTCache=app.aot \
  -Xlog:aot \
  -cp "app.jar:lib/core.jar:lib/json.jar" \
  com.acme.Main
```

Fail-fast mode fits CI or deployment testing to catch stale caches. In production, `auto` is usually safer: if the cache is unusable, the JVM keeps running along the normal path.

**JDK 27 update:** `-XX:AOTMode=required` was added as an alias for `on`; JDK 27 release notes recommend `required` and indicate `on` will be deprecated/removed in the future. When upgrading to JDK 27, update fail-fast scripts per release notes. Never copy flags across JDKs without checking `java -XX:+PrintFlagsFinal`/`java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal` or the exact version's launcher documentation.

### 9.3. Inspecting class loaders

If you suspect the application creates too many loaders or loads classes outside the cache, use diagnostic commands:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

These commands show the class-loader hierarchy and class statistics. Cross-reference with your plugin/framework architecture to see what is managed by built-in loaders vs. defined by custom loaders.

Do not use loaded class counts alone to conclude the cache is effective. Combine `-Xlog:aot`, startup time, warmup latency, CPU profiles, and real requests.

## 10. Changes requiring a new cache

| Change | Why it matters | Action |
|---|---|---|
| Upgrading JDK 25 to JDK 27 | AOT cache is tied to JDK release | Rebuild cache with target JDK |
| Moving Linux x64 to Linux ARM64 | Different CPU architecture | Build separate cache per platform |
| Moving Linux to Windows | Different OS | Build separate cache |
| Updating JAR or module artifact | Class bytes/module graph may change | Retrain and reassemble |
| Changing classpath/module path or launch mode | Alters application identity and class resolution | Train with exact production command |
| Adding agent transforming class bytes | Cache and runtime classes may mismatch | Verify agent compatibility; often requires retraining or running uncached |
| Changing class-loader topology | Alters class identity and cacheability | Check custom loaders; do not expect custom-loader classes to be cached |
| Adding plugins loaded only after server startup | Classes may not appear in training | Accept runtime loading or redesign training/loaders if appropriate |

Treat the cache as a build/runtime-dependent artifact. Never share a single `app.aot` file across all environments without separating by JDK, OS, and CPU.

## 11. Optimizing packaging when an application uses custom class loaders

Some frameworks favor custom class loaders for nested JARs, plugins, hot reload, or module isolation. That is valid architectural design, though it can narrow AOT cache coverage.

### Handling guidelines

1. **Keep built-in class loaders for core code where suitable:** put commonly used classes on the standard JAR/module path.
2. **Keep plugin boundaries clear:** custom-loader plugins can keep loading at runtime; do not force every plugin into the AOT cache.
3. **Train on the exact deployment layout:** do not train on a dev classpath and deploy with a different production layout.
4. **Avoid unnecessary bytecode transformation:** agents/transformers can break cache compatibility; assess the impact of profilers, APM agents, and instrumentation.
5. **Measure layer by layer:** core classes, framework classes, plugin classes, generated proxies; pinpoint where startup cost sits.
6. **Use supported packaging formats:** if your framework offers unpacking or AOT-specific packaging modes, follow official framework documentation.

### Example with Spring Framework

Spring Framework supports JVM AOT caches from Java 24+. With Java 25+, the cache can also store method profiling information; therefore, Spring docs recommend training through part of a near-production workflow rather than just initializing the context and exiting via `-Dspring.context.exit=onRefresh`. Spring Boot executable JAR unpacking support is recommended where needed to satisfy AOT cache/CDS class-loading requirements.

These are Spring recommendations for Spring packaging. For other frameworks, inspect their own class-loader and packaging models instead of mechanically copying Spring configurations.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Action |
|---|---|---|
| Production runs fine yet shows no AOT benefit | `auto` mode fell back due to incompatible cache | Enable `-Xlog:aot` to see why |
| Training builds an unexpectedly small cache | Workload did not load needed classes | Add commonly used production flows |
| Unusually large cache | Training loaded test/dev/tooling or unneeded classes | Separate training workload from tests and dev tools |
| Changed JAR yet cache behaves unexpectedly | Cache identity/artifact no longer matches | Rebuild cache and confirm via logs |
| Plugin classes still load slowly | Defined by custom class loaders | Accept constraint or revisit packaging/loader design |
| Runtime proxies still generated every startup | Proxies generated after training or via custom loader | Check defining loader and proxy creation timing |
| Module graph differs from training | Module path/descriptor/flags changed | Retrain matching production module graph |
| Cache rejected when Java agent present | Incompatible JVMTI/class-file transformation agent | Check logs, agent vendor, and auto fallback |
| Using JDK 25 cache on JDK 27 | Different JDK release | Rebuild cache with JDK 27 |
| Fail-fast on JDK 27 warns `on` shouldn't be used | JDK 27 added `required` alias and recommends switching | Use `-XX:AOTMode=required` on JDK 27 |
| Better startup yet unchanged warmup | Training lacked representative method profiles or benchmark flaws | Train hot paths and re-measure |
| Faster startup yet first request remains slow | Class/profile cache doesn't replace all lazy init, I/O, network, DB, and JIT work | Profile the request path, not just startup |

## 13. Measuring effectiveness properly

Do not declare AOT cache success merely because the JVM prints a “cache loaded” line. Compare against a cache-free baseline.

| Metric | How to measure | Meaning |
|---|---|---|
| Startup to ready | From process start until health/readiness is ready | Measures startup cost |
| First-request latency | p50/p95 of initial requests after readiness | Measures remaining work on first-request path |
| Warmup time | Time to reach steady throughput/latency | Measures impact of method profiles and JIT |
| CPU during startup | Process CPU time during startup | Quantifies how much work the cache saved |
| AOT cache size | `.aot` file size | Tracks storage cost and coverage shifts |
| Cache load/fallback | `-Xlog:aot` | Verifies the cache was actually used |
| Plugin/custom loader cost | JFR/class-loader statistics | Isolates uncached portions |

**Benchmark design:**

- Use identical JDK build, host/CPU, OS, heap config, and JVM options.
- Compare uncached vs. cached runs on the same artifact.
- Separate cold starts from repeated runs; avoid mixing background machine load.
- Use production-like workloads; run multiple iterations and report medians/p95.
- Account for training/assembly time and cache distribution costs too.
- Do not extrapolate speedup ratios from toy benchmarks to large systems.

AOT caches are generally more helpful for apps with heavy class/framework initialization at startup or frequent process launches. For services running for days, startup cost may be small relative to uptime; weigh build, operational, and rebuild effort.

## 14. JDK upgrade and cache regeneration workflow

When upgrading from JDK 25 to JDK 27:

1. **Stabilize application artifact:** lock classpath/module path and released JARs.
2. **Install target JDK:** training must run on the exact production JDK release and platform.
3. **Review launch flags:** check `AOTMode`, `AOTClassLinking`, module options, agents, and JVM flags.
4. **Retrain:** do not treat a JDK 25 cache as a JDK 27 production artifact.
5. **Run assembly:** build a new cache file and save alongside build/runtime metadata.
6. **Verify cache load:** enable `-Xlog:aot`, use fail-fast in CI.
7. **Benchmark:** compare startup, first request, and warmup before/after.
8. **Release together:** application artifact and AOT cache must share versions; rollbacks need caches matching the rollback artifact/JDK.

### Compatibility matrix to store

| Field | Example value | Used for |
|---|---|---|
| JDK vendor/build | Specific Oracle JDK 25 build | Identifying training runtime |
| JDK release | 25 | Avoiding cross-release cache reuse |
| OS | Linux | Platform classification |
| CPU architecture | x86_64 | Architecture classification |
| Launch mode | `-cp` or `-jar` or `--module-path` | Defining application identity |
| Classpath/module path | Ordered list of artifacts | Checking dependencies |
| Module options | `--add-modules`, `--module`, etc. | Checking module resolution |
| Agent/JVM options | Production agents and flags | Checking compatibility |
| Training workload version | Commit/test scenario | Evaluating profile coverage |

## 15. Hands-on exercises

### Exercise A — Comparing classpath and module path

1. Create a small app with two modules or a classpath JAR with two dependencies.
2. Train via classpath and create `classpath.aot`.
3. Convert the project to named modules and train `module.aot`.
4. Run each cache with its matching launch command.
5. Swap a dependency JAR or module descriptor, enable `-Xlog:aot`, and observe whether the cache is still used.
6. Explain why identical source code does not imply identical AOT cache identity.

### Exercise B — Changing JAR order

1. Create two JARs containing the same binary name in a test package.
2. Train with JAR order A then B.
3. Re-run with B then A.
4. Check which class resolves and inspect AOT logs.
5. Explain why classpath order is part of reproducibility.

### Exercise C — Custom class loader

1. Create a subclass of `ClassLoader` to load a plugin class from a JAR.
2. Run a training workload.
3. Inspect `jcmd VM.classloaders` and `VM.classloader_stats`.
4. Compare startup with core classes loaded by built-in loaders.
5. Explain why classes defined by user-defined loaders lie outside JEP 483's caching scope.

### Exercise D — Generated classes

1. Use a framework to create a JDK dynamic proxy or subclass proxy at startup.
2. Train with that proxy-creation flow.
3. Inspect AOT logs and the proxy's defining class loader.
4. Repeat with a proxy generated post-startup or via a custom class loader.
5. Distinguish class-caching outcomes from runtime proxy-generation costs.

### Exercise E — Method profiles and JEP 515

1. Create a workload calling several hot methods repeatedly.
2. Train with a representative workload and build an AOT cache.
3. Run production with the cache and measure warmup.
4. Shift the production workload to a completely different branch.
5. Explain why training profiles may not help the new branch and why the JIT still collects runtime info.

**Completion criteria:** explain cache identity by launch path/JDK/OS/CPU; distinguish classes defined by built-in vs. custom loaders; explain why classes generated after training are not automatically cached; know how to verify using `-Xlog:aot`.

## 16. Pre-release AOT cache review checklist

- [ ] Cache built with the exact JDK release and production CPU/OS platform.
- [ ] Training uses the exact launch mode: classpath, executable JAR, or module path.
- [ ] JAR/module list and module options match production.
- [ ] Training traversed startup paths and representative workflows.
- [ ] Unnecessary test/dev tooling excluded from production-targeted training.
- [ ] Custom class loaders and their caching limits identified.
- [ ] Proxies/generated classes verified rather than assuming everything is cached.
- [ ] Java agents and bytecode transformations reviewed.
- [ ] `-Xlog:aot` included in verification steps.
- [ ] CI enforces fail-fast mode per target JDK.
- [ ] Cache versioned alongside application artifact.
- [ ] Baseline benchmarks exist for startup, first request, and warmup.
- [ ] Plan exists to rebuild caches on JDK, dependency, or platform upgrades.
- [ ] Production has sensible fallback if the cache is incompatible.

## 17. Official references

1. [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): cache scope, training consistency, built-in class loaders, and limits with user-defined class loaders.
2. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplified cache creation workflow via `-XX:AOTCacheOutput`.
3. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): capturing method execution profiles to improve warmup.
4. [Java SE 25 — The `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCacheOutput`, `AOTCache`, `AOTConfiguration`, `AOTMode`, `AOTClassLinking`, and `-Xlog:aot`.
5. [Java SE 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording` command and class-loader diagnostics.
6. [Java SE 25 — `ClassLoader` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): class-loading responsibilities and model.
7. [Java SE 25 — JLS, Loading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html): class-loader consistency and class identity.
8. [Java SE 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): updates to `AOTMode`, `required`, and compatibility on JDK upgrades.
9. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): `-XX:AOTMode=required` added as an alias for `on` and recommended for fail-fast.
10. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): guide on classpath, training workloads, and packaging for Spring.

**Key takeaway:** An AOT cache helps only when training and production share the same application organization and launch model. Classpath, module path, and module options determine which classes resolve; the defining class loader determines whether a class falls under JEP 483's cache scope; dynamically generated classes benefit only when meeting loader rules and appearing during training. Build caches per exact build/runtime, verify with `-Xlog:aot`, and measure startup/warmup on real workloads.
