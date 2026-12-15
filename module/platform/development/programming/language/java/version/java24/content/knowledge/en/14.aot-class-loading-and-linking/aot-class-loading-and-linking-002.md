# Relationship Between AOT Cache, CDS, JIT, and Startup

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** AOT Class Loading and Linking.
>
> **Goal:** explain how JEP 483's AOT cache builds on Class Data Sharing (CDS), what work remains for the JVM/JIT at runtime, how to create and verify a cache on JDK 24, and how to choose the newer workflow on JDK 25–27 without relying on outdated instructions.

**Version information (2026-11-29):** **JEP 483 — Ahead-of-Time Class Loading & Linking** is an official HotSpot feature introduced in **JDK 24**. JEP 483's AOT cache stores information about **loaded and linked classes**, along with certain **pre-cacheable heap objects**, helping reduce work at startup. **It is not Native Image and does not replace the JIT compiler.** JDK 25 adds **JEP 514** (simpler cache-creation command) and **JEP 515** (storing method profiles so JIT can optimize earlier). JDK 26 adds **JEP 516**, extending AOT object caching to all garbage collectors, including ZGC. These core points remain applicable when using current JDK releases.

## 1. Four Activities Often Loosely Called "AOT"

| Concept | When is it performed? | Main output | What not to infer |
| --- | --- | --- | --- |
| **Normal class loading and linking** | While the JVM is running | Reads bytecode, creates metadata, verifies/prepares/resolves as appropriate | Not every class is loaded before `main` |
| **CDS — Class Data Sharing** | Creates an archive beforehand, then reuses it at JVM runtime | Shares preprocessed class information in an archive; reduces loading cost and some memory overhead | Does not mean all application dependencies are pre-linked |
| **JEP 483 AOT cache** | Training → cache creation → running with cache | Builds on CDS and adds **loaded/linked class state** from the training run | Not fully compiled native machine code |
| **JIT — Just-in-Time compiler** | While the JVM runs and gathers execution data | Compiles/optimizes methods into machine code tailored to the active workload | Does not disappear just because an AOT cache exists |
| **Native-image AOT compiler** | Separate build into a native executable (different tool) | Machine-code executable with its own runtime model | Not HotSpot JDK 24's `-XX:AOTCache` mechanism |

**Anchor point:** in JDK 24 HotSpot, "AOT" in JEP 483 means **moving some class startup work ahead of deployment**; it does not mean compiling Java source into a JVM-less binary.

A simplified timeline pipeline:

```text
Before production                          In production
────────────────────────────────────────    ─────────────────────────────────────
Build .class/.jar                            Start java process
       │                                             │
       ├─ Training run: load and run app             │
       │          │                                  │
       │          └─ create AOT configuration        │
       │                                             │
       ├─ Assembly: create .aot file                 │
       │          │                                  │
       └───────── .aot ─────────────── deploy ──────┤
                                                     │
                                    JVM reads compatible AOT cache
                                                     │
                                      Class metadata already available
                                                     │
                                       Needed initialization, main
                                                     │
                                  Execute bytecode / run JIT
                                                     │
                                     Handle requests and warm up
```

The diagram does not guarantee that **every class** or **every operation** is loaded from the cache. The cache only contains what was observed and eligible for reuse; the JVM still loads, links, and optimizes the rest normally.

## 2. Distinguishing "Loading", "Linking", "Initialization", and "Compilation"

A Java class does not go from a `.class` file to "ready" in a single step:

1. **Loading:** locating bytecode and creating the `Class` representation in the JVM for the corresponding class loader.
2. **Linking:** includes **verification** (checking format and safety), **preparation** (setting up initial static state), and **resolution** of symbolic references as appropriate; some resolution may be deferred until actually needed.
3. **Initialization:** executing class initialization logic, such as static field initializers and `static { ... }`, according to the language's initialization rules.
4. **Execution / JIT compilation:** the JVM runs bytecode or JIT-compiled machine code and continues optimizing based on runtime behavior.

JEP 483's AOT cache focuses on reducing **loading and linking** work that repeats across startups with the same configuration. It **does not arbitrarily pre-execute static initializers with side effects** and skip those side effects in production.

```java
class Config {
    static final String VALUE = loadFromEnvironment();

    static String loadFromEnvironment() {
        // Behavior depends on the environment of the running process.
        return System.getenv().getOrDefault("MODE", "default");
    }
}
```

Do not assume `Config.VALUE` will be "frozen" to the training run's environment variables inside the cache. What the JVM can safely archive depends on its mechanisms and compatibility rules; **always test class initialization and configuration in a real runtime**. The AOT cache is a startup optimization, not a mechanism for packaging configuration or snapshotting every heap object of an application.

### 2.1. Distinguishing Loaded/Linked Classes from "Already Ran `main`"

`-XX:AOTMode=record` is a **real application run** to observe which classes and code paths are touched. `-XX:AOTMode=create` in JDK 24 **only assembles the cache**, without running the application's `main` again. When production starts with the cache, the application **still runs normally** from `main` and executes the business logic of that run.

This avoids two major misconceptions:

- "Once trained, production no longer runs constructors or static logic": **false**.
- "Just put the JAR into the cache without running the startup paths to optimize": **insufficient**, because training is observational.

## 3. CDS Is the Technical Foundation of the AOT Cache

**Class Data Sharing (CDS)** existed before JDK 24: HotSpot could use an archive containing preprocessed class information, reducing repeated class parsing/structuring and allowing some memory pages to be shared across JVM processes. **Application CDS (AppCDS)** extended this idea to application classes.

JEP 483 **builds on top of the CDS infrastructure**, adding **linking** results and other startup optimizations into the **AOT cache**. That is why JDK 24 logs and guides often mention "CDS", "shared archive", "archived heap objects", and "AOT cache" together. They are related, but should not be treated as exact synonyms.

| Item | Traditional CDS | JDK 24 AOT cache (JEP 483) |
| --- | --- | --- |
| Core idea | Store and share preprocessed metadata | Raise the level of pre-processing: load/link observed application classes |
| Input | Archive and class sets via CDS methods | **Training run** of the same application, followed by cache assembly |
| Common files | `.jsa` | Configuration `.aotconfig`, cache `.aot` |
| Usage | Flags like `-Xshare`, `SharedArchiveFile`... | `-XX:AOTMode`, `-XX:AOTConfiguration`, `-XX:AOTCache` |
| Does the app still run JIT? | Yes | Yes |
| Does optimization always speed up? | No | No; depends on workload, cache hits, and overhead |
| Using a cache mismatched in app/JDK/OS? | Constrained by archive contract | **Must be regenerated** under AOT constraints |

**Current recommendation:** on JDK 24+, when the goal is Leyden's AOT class loading/linking, start with the **official AOT cache workflow**. There is no need to write a new workflow around legacy CDS flags like `-XX:DumpLoadedClassList`, `-Xshare:dump`, or `-XX:ArchiveClassesAtExit` to emulate JEP 483. CDS flags still have their own scope, but **they do not fully replace AOT class linking**.

## 4. JIT Continues Working After Using the AOT Cache

Within a single production run:

```text
     JVM startup
        │
        ├── AOT cache: reduces loading/linking for recorded classes
        │
        ├── Interpreter / JVM executes requested code
        │
        ├── JIT observes execution data and decides to optimize methods
        │
        └── Warmup → throughput/latency stabilize
```

The JIT compiler (such as C1/C2 in HotSpot) also decides how to optimize based on **runtime profiles and real load conditions**: frequently taken branches, common object types, inlining opportunities, and so on. AOT class loading/linking **does not supply optimized machine code for all methods** and does not eliminate the need for warmup.

Differences by JDK:

| JDK | Main AOT capability | Relationship with JIT |
| --- | --- | --- |
| **24 — JEP 483** | Class loading/linking and certain cached heap objects | JIT continues collecting profiles and compiling at runtime |
| **25 — JEP 514** | More convenient one-step cache-creation command | Does not turn the AOT cache into a native image |
| **25 — JEP 515** | **Method-execution profiles** stored in the cache from training | JIT can begin optimizing earlier using collected profiles |
| **26 — JEP 516** | Cached objects work with **any GC**, including ZGC | Expands cache applicability; JIT still exists |
| **27** | Inherits current AOT mechanisms; check JDK 27 commands | Still must measure startup/warmup separately; do not assume all methods are AOT-compiled |

**Avoid confusing "AOT method profiling" with "AOT native code compilation."** JEP 515 uses profiles **so JIT can compile earlier**; it does not mean every method is stored as machine code in the cache starting in JDK 25. Proposals to store native compiled methods belong to separate stages of development and must be verified against **released versions**, not misattributed to JEP 483.

## 5. Standard **JDK 24** Workflow: Training → Assembly → Production

To avoid framework dependencies, use the self-contained program `StartupDemo.java`:

```java
public class StartupDemo {
    static final class Parser {
        static int parse(String input) {
            return Integer.parseInt(input);
        }
    }

    static final class Reporter {
        static String report(int n) {
            return "Result = " + (n * 2);
        }
    }

    public static void main(String[] args) {
        System.out.println(Reporter.report(Parser.parse("21")));
    }
}
```

Create this Java file in a chosen practice directory. **The following commands run on JDK 24**, with the working directory containing `StartupDemo.class`:

```bash
java --version
javac --release 24 StartupDemo.java
```

### 5.1. Phase 1 — `record`: Running the Application to Record Classes

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=demo.aotconfig \
     -cp . StartupDemo
```

In this phase:

- The application **actually runs** and prints `Result = 42`.
- The JVM records observed class/startup-path data into `demo.aotconfig`.
- The `.aotconfig` file is an **input to the assembly step**, not a cache ready for production use.
- Classes used only in branches not traversed during training **may not be included in the cache**. This usually reduces the benefit rather than preventing that code from working when production needs it.

For an infinitely running server, design a **terminable training path**: start up, exercise important requests/routes, and then shut down cleanly. If the app does not exit, configuration generation has not completed properly. Do not run "training on production traffic" without controlling sensitive data, permissions, and side effects.

### 5.2. Phase 2 — `create`: Assembling the `.aot` File

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=demo.aotconfig \
     -XX:AOTCache=demo.aot \
     -cp . StartupDemo
```

The `create` phase uses the generated configuration to build `demo.aot`; **it does not execute the program as a normal `main` run**. Keep the matching classpath, main class, module settings, and corresponding JVM configuration to assemble a valid cache.

Once created successfully, `demo.aot` is a **deployable artifact** alongside the matching application. Do not assume the intermediate `.aotconfig` file must be packaged into the production image.

### 5.3. Phase 3 — Running Production with the Cache

```bash
java -XX:AOTCache=demo.aot -cp . StartupDemo
```

The JVM attempts to read `demo.aot` to reuse pre-prepared startup information. The program still prints:

```text
Result = 42
```

To see archive/cache information on **JDK 24**, enable Unified Logging for CDS:

```bash
java -Xlog:cds -XX:AOTCache=demo.aot -cp . StartupDemo
```

`-Xlog:cds` helps verify whether the runtime actually used the AOT/CDS archive or had to fall back. **An output of `Result = 42` does not prove the cache was loaded**, because the application also runs without a cache.

### 5.4. `auto` and `on` Have Different Meanings

**Per the JDK 24 `java` documentation:**

- When only `-XX:AOTCache=demo.aot` is set, the default mode is **`auto`**.
- `auto`: if the cache cannot be used due to a missing file, version mismatch, mismatched options, etc., the JVM continues running **without the cache**. This is a friendly default for many production environments.
- `on`: requires a valid cache; if it cannot be loaded, the JVM reports an error and **stops startup**, useful for "fail fast" testing.
- `off`: disables AOT cache usage; used as a control baseline when measuring.

```bash
# Strictly verify a valid cache in a JDK 24 test environment.
java -XX:AOTMode=on -XX:AOTCache=demo.aot -cp . StartupDemo

# Control run without cache.
java -XX:AOTMode=off -cp . StartupDemo
```

Do not enable strict required cache loading in production without designing a fallback plan: a monitoring flag, Java agent, JDK update, or classpath change can cause startup to fail. **`AOTMode` names and values may change in later JDKs**; on the target JDK, check `java -XX:+PrintFlagsFinal` or the corresponding `java` documentation instead of imposing JDK 24 phrasing onto every later release.

## 6. From **JDK 25**: A More Convenient Cache-Creation Command

**JEP 514 — Ahead-of-Time Command-Line Ergonomics** introduces `-XX:AOTCacheOutput=...`. With JDK 25+, you can create the cache with **a single command** instead of driving `record` and then `create` directly:

```bash
# Use JDK 25 or newer that supports this option.
java -XX:AOTCacheOutput=demo.aot -cp . StartupDemo

# In the production run:
java -XX:AOTCache=demo.aot -cp . StartupDemo
```

**Do not run `-XX:AOTCacheOutput` on JDK 24**; this option was added **starting in JDK 25**, so if practicing specifically on Java 24, keep using the three-phase workflow in Section 5.

The single-step command **does not eliminate technical requirements**. Internally, the JVM/launcher still performs recording and artifact creation, and training must still traverse representative application paths. JDK 24's two-command creation approach **remains supported in JDK 25**, useful when an environment needs separate control over the training workload, checkpoints, shutdown, or build pipeline.

### 6.1. Benefits of AOT Profiles in JDK 25

With **JEP 515**, the training run can record **method execution profiles** into the cache. On subsequent startups, JIT already has useful hints and can compile hot methods earlier rather than waiting to collect profiles entirely from scratch.

Distinguish two metrics:

- **Startup:** time from process start until the service can accept requests / reach first output; often heavily influenced by class loading and linking.
- **Warmup:** time after startup for throughput or p95/p99 latency to reach steady state; influenced by JIT, CPU caches, connection pools, GC, and workload.

JEP 483 mainly reduces class loading/linking during startup; JEP 515 further helps warmup with profile data. Neither **guarantees a fixed percentage improvement** for every application.

## 7. JDK 26: Changes to Cached Heap Objects and Garbage Collectors

**JEP 516 — Ahead-of-Time Object Caching with Any GC** in JDK 26 addresses a limitation where earlier cached-object optimizations were not fully compatible with **ZGC** due to in-memory object representation and archive mapping mechanisms.

Starting in JDK 26, object storage/restoration is extended to work with **any garbage collector**, enabling applications running ZGC to benefit more fully from AOT object caching. This change is an **improvement in how objects are stored/restored**; it does not turn the AOT class cache into a new GC mechanism.

| Case | Meaning when choosing a JDK |
| --- | --- |
| Using JDK 24, default GC or compatible GC | Try JEP 483 and measure gains under realistic configuration |
| Using JDK 24/25 with ZGC | Do not assume all cached-object optimizations work fully; check release-specific docs |
| Using **JDK 26+** and ZGC | JEP 516 expands cached-object support; re-benchmark |
| Upgrading GC or changing heap parameters | Cross-check training/cache configuration and re-test loading, startup, and memory footprint |

Do not take an `.aot` artifact created on JDK 24 and use it directly on JDK 26 expecting JEP 516 benefits. **The cache is bound to its JDK release and corresponding environment; it must be regenerated.**

## 8. Cache Validity Conditions: Same Application, JDK, and Platform

An AOT cache **is not a universal file shared across releases**. The `java` documentation states that the cache is specific to the combination of:

- Application: `-classpath`, `-jar`, `--module-path`, and the resources/classes actually used.
- **JDK release** in use, including related VM constraints.
- **Operating system and CPU architecture**.

In a safe deployment workflow, treat `.aot` as a **build artifact to be regenerated for each application version and chosen runtime image**. Changes to JVM vendor/build, dependencies, flags, or runtime instrumentation can also invalidate the cache or reduce its benefit.

| Change | Preferred action |
| --- | --- |
| Changing JAR, classpath, or dependency version | **Regenerate the cache** |
| Upgrading JDK 24 → 25/26/27 | **Regenerate the cache**; use options matching the target JDK |
| Changing OS or CPU architecture (e.g., x86_64 → aarch64) | **Regenerate the cache** |
| Changing module path, `--add-modules`, `--patch-module` | Check compatibility; usually requires regenerating or the cache may be invalidated |
| Enabling a Java agent or JVMTI class-file transform/redefinition | Verify; may prevent using the cache or restrict AOT linking |
| Changing significant GC/heap options | Check compatibility on that release; re-measure results |
| Training did not traverse a new route | Cache may lack classes for that route; consider expanding training and regenerating |

### 8.1. Why Does `AOTClassLinking` Matter?

`-XX:+AOTClassLinking` enables deeper pre-linking optimizations, such as resolving certain `invokedynamic` instructions, but imposes **stricter compatibility constraints**. Per JDK 24 documentation, when `-XX:AOTMode` is explicitly used, `AOTClassLinking` is enabled by default. It can be disabled with `-XX:-AOTClassLinking` when integration constraints require doing so, at the cost of reduced optimization benefits.

```bash
# Example only to illustrate a flag adjusting advanced linking.
# Disabling AOTClassLinking does not replace compatibility testing.
java -XX:AOTMode=record -XX:-AOTClassLinking \
     -XX:AOTConfiguration=demo-basic.aotconfig -cp . StartupDemo
```

**Do not** treat this as a flag to add to every production command. Before changing it, read the `java` manual for the target JDK and verify the impact on the cache during assembly/deployment. Do not use the flag to "force compatibility" with a dependency whose code changed at runtime without testing.

### 8.2. Custom Class Loaders and Late-Generated Code Paths

Frameworks often generate or load classes dynamically via reflection, bytecode generation, proxies, `ServiceLoader`, or custom class loaders. Classes that appear **only after the system receives real requests** will not necessarily be present in a cache created from a training run that only called `main`.

In such cases:

1. The application **can still run correctly** by loading/linking uncached classes via the normal path.
2. Startup gains may be small if training skipped the heaviest initialization work.
3. Java agents and class transformers can sometimes affect **usability** of the AOT cache, not just cache hit rates.
4. Design training to be **representative yet controlled**, without trying to force every possible class/plugin to load at all costs.

## 9. Training Workloads: Representative, Consistent, and Without Data Leaks

A high-quality `record` run should simulate startup and common requests; it does not need to run for hours. The goal is to capture **valuable classes and profiles** for subsequent production runs, not to generate maximum traffic volume.

**Server application workflow:**

1. Use the same image/application JAR that will be deployed; lock dependencies and JVM launch args.
2. Run training in an isolated environment with matching configuration and permissions, without using production credentials.
3. Start the server and hit routes needing optimization, such as health/readiness, test-mode authentication, mocked connections, or staging backends.
4. Shut down the server cleanly so training produces a complete configuration.
5. Assemble the cache and test it on a runtime with the same JDK/OS/CPU, confirming via logs that the cache is actually loaded.

**Why avoid production secrets?** Training is a **real application run**: it can send requests, read DBs, write files, call external APIs, emit logs, and cause side effects. Sensitive data can also end up in artifacts/logs if the application or tooling is misconfigured. Practice data minimization and manage cache access permissions according to organizational security policies.

Another strategy is **training in CI on sample data**, then using the resulting `.aot` in integration tests against the final application image before deployment. Record metadata about JDK vendor/build, OS/arch, JAR checksum, git revision, VM flags, and creation timestamp for traceability when a cache becomes incompatible.

## 10. Why Can the JVM Ignore the Cache While the Program Still Runs?

In JDK 24, `AOTMode=auto` **allows fallback** when the archive cannot be loaded: e.g., missing file, insufficient permissions, different OS/CPU/JDK, or incompatible flags. The program can start successfully **without receiving AOT benefits**.

To distinguish:

```bash
# Baseline
java -XX:AOTMode=off -cp . StartupDemo

# Attempt load; with CDS logging for JDK 24
java -Xlog:cds -XX:AOTCache=demo.aot -cp . StartupDemo

# Fail-fast diagnostics on JDK 24
java -XX:AOTMode=on -XX:AOTCache=demo.aot -cp . StartupDemo
```

On **newer JDKs**, consult the manual for that exact release; for example, the JDK 27 documentation describes AOT logging with `-Xlog:aot`:

```bash
# For newer JDKs with the corresponding AOT log tag; check java -Xlog:help.
java -Xlog:aot -XX:AOTCache=demo.aot -cp . StartupDemo
```

**Do not claim `-Xlog:aot` is the right log tag for every Java 24 build**; `-Xlog:cds` comes directly from the JDK 24 `java` documentation. Avoid taking log tags/flags from JDK 27 without checking them on the JDK 24 JVM.

If the cache cannot be used:

- Verify file existence, read permissions, and that the version matches `java --version`.
- Check `-cp`/module path, JARs, and launch options against training/assembly.
- Check Java agents, JVMTI instrumentation, module flags, and runtime image traits.
- Regenerate the cache in an environment **matching production**, rather than copying an old archive.
- Keep `auto` mode so the application is not blocked from starting if policy allows; use separate tests to catch cache misses.

## 11. Measuring Startup and Warmup Properly

**Do not run `time java ...` once and claim "AOT is X% faster."** Variance from the filesystem page cache, JIT, GC, antivirus, CPU boost, container pressure, kernel scheduler, and I/O can exceed the actual gain.

Metric definitions:

| Metric | Explanation | What to collect |
| --- | --- | --- |
| **Process start → ready** | From JVM launch until the readiness endpoint can serve | Startup latency p50/p95 across multiple runs |
| **Time to first useful response** | First task/request completes correctly | Cold path latency |
| **Warmup throughput** | Requests/sec during the first minutes after startup | Throughput curve over time |
| **p95/p99 latency** | Tail latency, especially in the initial phase | Compare under meaningful load |
| **CPU and GC** | CPU time/cycles and GC activity during startup | Compare resource cost |
| **RSS / memory footprint** | Physical memory and mapped archive regions | Check footprint impact and page sharing |
| **AOT archive size & logs** | `.aot` file size and load confirmation | Do not use file size as a speed metric |

A benchmark design:

1. Choose **the exact same JDK build, JAR, and CPU/OS** for baseline and AOT.
2. Use `-XX:AOTMode=off` for the JDK 24 baseline; run the AOT variant with the matching cache.
3. Run enough iterations and interleave order to reduce environmental drift.
4. Control warm/cold filesystem cache deliberately and document measurement conditions; avoid unintentionally comparing cold to warm.
5. Measure **startup and warmup phases** separately. A startup improvement does not prove steady-state throughput will increase.
6. Inspect `-Xlog:cds` on JDK 24 or `-Xlog:aot` on supported JDKs to ensure you are not benchmarking a **silent fallback**.
7. On JDK 25+, remember that method profiling can warm up JIT earlier, so results do not reflect class linking alone.
8. Repeat measurements after upgrading the JDK or changing the GC; regenerate the cache accordingly.

For a service that stays up for weeks, shaving 100–300 ms off startup may matter less than steady throughput or latency. Conversely, short-lived CLIs, serverless functions, and scale-to-zero systems are sensitive to cold start. **Choose optimizations based on the application's real time costs.**

## 12. CI/CD and Packaging the AOT Cache

An auditable pipeline:

```text
Build JAR
   │
   ├─ Normal tests, without cache
   │
   ├─ Training with exact JDK + simulated workload
   │
   ├─ Create .aot (JDK 24) or AOTCacheOutput (JDK 25+)
   │
   ├─ Smoke test with cache and confirm load logs
   │
   ├─ Performance regression test
   │
   └─ Package app.jar + app.aot + matching JDK runtime
                   │
                   └─ Deploy & monitor cache hits / startup
```

**Record in an internal manifest** at least the exact JDK version, application checksum, OS/architecture, build image, training method, and cache checksum. Do not reuse an AOT cache created from a different build merely because the filename is identical.

In containers, build the cache in an environment compatible with the target runtime image. If the pipeline builds on x86_64 but deploys to aarch64, do not carry `.aot` across; produce separate artifacts for each target. For multi-arch container images, build and test the cache per architecture.

**Rollback rule:** even when the cache accelerates startup, keep the non-cached path working and measured; a corrupted optimization artifact should never mean the service cannot be deployed at all.

## 13. Common Misconceptions

| Claim | Why it is incorrect | Correct understanding |
| --- | --- | --- |
| "JEP 483 means Java pre-compiles every method into native code." | JDK 24 AOT cache mainly holds class/heap state | JIT still compiles/optimizes code at runtime |
| "CDS and AOT cache are unrelated technologies." | AOT cache builds on the CDS foundation | CDS is the base; AOT adds pre-linking and other data |
| "With a cache, every class is already pre-linked." | Training only observes a subset of classes/code paths | Unseen classes still load/link normally |
| "`record` and `create` both run the application." | JDK 24's assembly phase does not run `main` | Training runs the app; assembly builds the artifact |
| "Use `-XX:AOTCacheOutput` on JDK 24." | Flag was added in JDK 25 | JDK 24 uses `record` + `create` |
| "JIT becomes useless once you have an AOT cache." | JIT keeps optimizing methods based on runtime profiles | From JDK 25, AOT method profiles also assist JIT |
| "`.aot` runs on every JDK and CPU." | The cache is specific to app/JDK/OS/CPU | Regenerate the cache when the environment changes |
| "The program running successfully proves the cache was used." | `auto` can silently fall back | Check CDS/AOT logs and test fail-fast |
| "Enabling `ReentrantLock`/virtual threads changes AOT class-linking effectiveness." | Those are different mechanisms (synchronization/scheduling) | Measure each optimization separately in the target system |
| "JDK 26 replaces JIT with ZGC-AOT." | JEP 516 only extends object caching to all GCs | GC and JIT keep their distinct roles |
| "Because the cache cuts startup, it surely cuts p99 on every request." | Gains depend on warmup, CPU, I/O, and load | Measure p95/p99 and throughput on real workloads |

## 14. Hands-On Exercises

**Exercise 1 — Separate the phases.** Trace the path from `.class` to `main`, marking JVM loading/linking, class initialization, CDS/AOT cache, interpreter, and JIT. Explain why the JDK 24 AOT cache is not a native executable.

**Exercise 2 — Run the three phases on JDK 24.** With `StartupDemo.java`, run `record`, `create`, and `-XX:AOTCache`; check which phase produces `.aotconfig` and `.aot`. Use `-Xlog:cds` to observe cache loading.

**Exercise 3 — Compare valid vs. mismatched cache.** After creating the cache, alter the classpath or rebuild a class with different behavior. Test in a lab environment with `auto` and then `on`, identifying when the JVM falls back and when it refuses to run.

**Exercise 4 — Training limits.** Add a method invoked only when an `extra` argument is passed. Omit that branch during training, then invoke it in production. Predict whether the program still runs correctly, which classes may be uncached, and how to improve training.

**Exercise 5 — Upgrade from 24 to 25.** Rewrite the pipeline using `-XX:AOTCacheOutput` instead of the two `record/create` commands. Explain why an `.aot` file created on JDK 24 **must not** be deployed as-is to JDK 25.

**Exercise 6 — Evaluate JIT.** Run a compute-loop workload on JDK 25 with and without a properly trained cache. Observe startup, warmup, and steady-state; state why stored profiles must not be treated as AOT-compiled machine code.

**Exercise 7 — Multiple GCs.** On JDK 26+, test an application using ZGC with and without a matching cache. Confirm benefits/costs via logs and benchmarks; explain JEP 516's role.

**Exercise 8 — Design a production strategy.** A team deploys two container architectures (x86_64 and arm64), two JDK vendor builds, and three workload profiles. Propose how to generate/cache artifacts, version them, test compatibility, and roll back when an AOT cache is invalid.

## 15. Self-Check Questions

1. How does CDS help startup? What does JDK 24's AOT class loading/linking add beyond traditional CDS?
2. How do `AOTMode=record` and `AOTMode=create` differ regarding whether they actually run the application?
3. Why might `-XX:AOTCache=app.aot` provide no speedup even though the application still starts?
4. Why must the cache be regenerated when changing JDK release, OS/CPU architecture, or JARs?
5. What does the JIT compiler still do after class metadata is loaded from the AOT cache?
6. What two **different** things do JEP 514 and JEP 515 add in JDK 25?
7. What limitation regarding ZGC does JEP 516 in JDK 26 resolve?
8. When benchmarking, why must startup and warmup be measured separately while also checking cache-hit logs?
9. When should the AOT cache not be treated as mandatory for deployment?
10. Why is running training against full production data risky even when the goal is solely startup optimization?

## 16. Official Sources and Lookup on Newer JDKs

1. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): goals for AOT class loading/linking, CDS relationship, training, and consistency limits.
2. [Oracle JDK 24 — `java` command, Ahead-of-Time Cache section](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): definitions of `AOTCache`, `AOTConfiguration`, `record/create/auto/on/off` modes, and `-XX:+AOTClassLinking`.
3. [Oracle JDK 24 — `java` command, Application Class Data Sharing section](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#application-class-data-sharing): CDS/AppCDS and shared archives.
4. [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): adds `-XX:AOTCacheOutput` in JDK 25.
5. [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles assisting JIT/warmup starting in JDK 25.
6. [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): explanation of JEP 514 and JEP 515 startup/warmup improvements.
7. [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) and [Oracle JDK 26 Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): compatibility updates across all GCs.
8. [Oracle JDK 27 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): check current flags, limits, and cache logging before using JDK 27.
9. [Oracle JDK 26 — JDK Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): consolidated timeline of AOT class linking, method profiling, and GC changes per release.

**Key takeaway:** **CDS** is the class-sharing foundation; **JDK 24's AOT cache** raises pre-processing to class loading/linking; **JIT** continues compiling and optimizing methods while the JVM runs; **JDK 25** adds profiles for earlier JIT warmup and a shorter cache-creation command; **JDK 26** extends cached objects to all GCs. A cache is valid only for the **exact application, JDK, and environment**. Verify that the cache is actually loaded and measure impact on real workloads before deploying to production.
