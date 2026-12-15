# Impact of Class Loaders, Agents, and JVM Options on the AOT Cache

## 1. Objectives and Java 24 Context

**Ahead-of-Time Class Loading and Linking** enables the HotSpot JVM to do part of **class loading, parsing, and linking** ahead of time to reduce application startup costs. Starting in **Java 24**, **JEP 483** provides the **AOT cache**: a file storing optimizations prepared from a *training run*.

Not every application can benefit equally from the entire cache. In particular:

- **Class loaders** determine which classes are loaded and eligible to be stored in the archive.
- **Java agents or JVMTI agents** can intercept class definitions, invalidating pre-linked results.
- **JVM options** affecting the classpath, module path, linking, GC, and AOT mode influence compatibility, cache contents, and actual cache utilization.
- **The training run** must cover the classes the application genuinely uses; a branch never run during training will typically not receive the same AOT optimizations as branches that were run.

This lesson belongs to the **AOT Class Loading and Linking** chapter of module `JAVA_VERSION_JAVA24`. In the Java 24 ecosystem, AOT is an official HotSpot feature (JEP 483), distinct from Java SE APIs such as Stream Gatherers or the Class-File API and distinct from preview/incubator features. Thus, `--enable-preview` cannot be treated as a mechanism to enable AOT.

> **Update as of November 2026:** JDK 24 is an older **non-LTS** release; for new systems requiring long-term support, prefer a supported JDK (such as JDK 25 LTS). Concepts around cache compatibility, class loaders, and agents **still apply**. However, cache creation became simpler in **JDK 25 (JEP 514)**; method profiles can be stored starting in JDK 25 (JEP 515), and **JDK 26 (JEP 516)** added AOT object caching support for all GCs including ZGC. Do not apply syntax from newer releases verbatim onto JDK 24.

## 2. What Is an AOT Cache and What Is It Not?

```text
       Application + same JDK + training workload
                        │
                        ▼
              Load actually used classes
                        │
                        ▼
            Save AOT training configuration
                   (.aotconfig)
                        │
                        ▼
                  Build AOT cache
                      (.aot)
                        │
                        ▼
                  Subsequent runs
       can reuse prepared class/link data
                        │
                        ▼
          Startup / warm-up may improve
```

| Concept | Role |
| --- | --- |
| **CDS (Class Data Sharing)** | Class-data sharing mechanism, the foundation of archive optimizations in HotSpot. |
| **AOT class loading** | Preparing class data/metadata prior to production runs. |
| **AOT class linking** | Preparing additional resolution/linking steps (e.g., `invokedynamic`) ahead of execution, reducing startup work. |
| **AOT cache** | File storing optimization results; in JDK 24 it can hold **class metadata and archived heap objects**. |
| **AOT training** | Running the real application with a representative workload so the JVM observes which classes to cache. |
| **AOT assembly** | Reading training data and building the cache file for production use. |

**Do not confuse with a native executable:** JEP 483's AOT cache **does not turn a Java application into a standalone binary** like GraalVM Native Image; a compatible JVM is still required to run. On **JDK 24**, JEP 483 focuses on class loading/linking data and certain object states, **not** storing all pre-compiled JIT machine code.

Nor is the AOT cache a **complete copy of every class on the classpath**. If a class never appeared during training or was loaded by a class loader unsupported for archiving, the application still runs and loads that class normally; optimization gains will simply be smaller.

## 3. Correct AOT Cache Creation Workflow on **JDK 24**

Per JDK 24's `java` launcher documentation, the workflow has **three phases**, with the first two started by separate commands:

| Phase | Mode | Result |
| --- | --- | --- |
| 1. **Training** | `-XX:AOTMode=record` | Runs the app with a representative workload, writes `.aotconfig`. |
| 2. **Assembly** | `-XX:AOTMode=create` | Reads `.aotconfig`, creates `.aot`; **does not invoke business `main`**. |
| 3. **Production** | `-XX:AOTCache=...` (defaults to `AOTMode=auto`) | Loads cache if compatible; otherwise continues running normally. |

### Self-Contained Java Example: One JAR with Branch-Loaded Classes

Create **`AotDemo.java`**:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class AotDemo {
    static class CheckoutService {
        static long total() {
            long sum = 0;
            for (int i = 0; i < 1000; i++) {
                sum += i;
            }
            return sum;
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("Main loader: " + AotDemo.class.getClassLoader());

        String command = args.length == 0 ? "basic" : args[0];
        switch (command) {
            case "warm" -> {
                System.out.println("Checkout = " + CheckoutService.total());
            }
            case "custom" -> {
                URL jar = Path.of("aot-demo.jar").toUri().toURL();
                try (URLClassLoader loader = new URLClassLoader(
                        new URL[]{jar},
                        ClassLoader.getPlatformClassLoader())) {
                    Class<?> plugin = Class.forName(
                            "PluginFeature", true, loader);
                    System.out.println("Plugin loader: "
                            + plugin.getClassLoader());
                }
            }
            default -> System.out.println("Basic startup");
        }
    }
}

// Auxiliary top-level class; packaged in the same aot-demo.jar.
class PluginFeature {
}
```

The program has three paths:

- `basic`: prints runtime info without calling `CheckoutService`.
- `warm`: calls `CheckoutService.total()`, causing this class to load during the training workload.
- `custom`: creates a separate `URLClassLoader` to load `PluginFeature` from the same JAR. Because its parent is the **platform class loader**, the new loader defines its own copy of the class instead of letting the application class loader handle it.

This example **contrasts loaders and coverage**, not throughput. Do not edit source or rebuild the JAR between phases, as that invalidates cache inputs.

### Step 1 – Packaging as a JAR

On **Bash/zsh** with JDK 24 active:

```bash
java -version
javac -version
mkdir -p classes
javac --release 24 -d classes AotDemo.java
jar --create --file aot-demo.jar -C classes .
```

On **Windows PowerShell**, replace the directory-creation line with:

```powershell
New-Item -ItemType Directory -Force classes | Out-Null
```

The remaining `javac` and `jar` commands work identically. **Keep `aot-demo.jar` in the current working directory** so the `custom` branch can resolve the JAR's URL properly.

**Why use a JAR instead of `-cp classes`?** For CDS/AOT class archiving in JDK 24, **classpaths and module paths must not contain non-empty directories** when preparing archives. A JAR gives the classpath a valid, stable structure. Avoid wildcards like `-cp "lib/*"` in verification labs where JAR order and app identity must be deterministic: spell out the actual classpath.

### Step 2 – Training on JDK 24

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp aot-demo.jar AotDemo warm
```

On **PowerShell**, run on a single line:

```powershell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp aot-demo.jar AotDemo warm
```

The application **actually runs**; the `warm` branch prints `Checkout = 499500`. The JVM writes observed data to `app.aotconfig`. The training run **does not produce the final production cache**. Running only classes already known ahead of time does not ensure every production path is optimized, so larger systems need a representative workload or a dedicated *application training* mode.

### Step 3 – Assembly on JDK 24

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo
```

The output is **`app.aot`**. In `create` mode, the JVM **does not execute `main`**. Do not expect to see `Checkout = 499500` in this phase. Assembly must run with the **exact same JDK version, application/JAR, and relevant JVM settings** as training.

### Step 4 – Using the Cache in Subsequent Runs

```bash
java -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo warm
```

In JDK 24, when `AOTCache` is given without `AOTMode`, the JVM uses **`auto`**: if the cache is valid, it loads it; if invalid, it **runs normally without cache benefits**. The business output remains `Checkout = 499500`.

When **fail-fast testing** is needed:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo warm
```

`-XX:AOTMode=on` in **JDK 24** requires the cache to be usable; if incompatible, the JVM reports an error and exits. **Do not make `on` the production default** in environments with agents or options outside your control.

## 4. Which Class Loaders Benefit from AOT Class Loading/Linking?

The JVM **does not treat classes with the same name as the same class** if they are defined by different *defining class loaders*. Type identity in the JVM depends on **(class name, defining class loader)**. That is why you cannot "just save class bytes and let every custom loader reuse the cache."

### Basic Class Loader Groups

| Class loader | What does it typically load? | Status with JDK 24 AOT |
| --- | --- | --- |
| **Bootstrap** | Most of `java.base` and core platform classes | Supported by JDK archiving mechanisms. |
| **Platform** | Module/platform classes managed by the platform loader | Can benefit when loaded/stored in a valid archive. |
| **Application/System** | Application classes on the classpath or module path loaded via the default path | Can be archived if eligible, covered in training inputs, and consistently configured. |
| **Custom loader** | Plugins, classes from dynamic dirs/JARs, frameworks defining their own `URLClassLoader` or calling `ClassLoader#defineClass` | **Important JEP 483 limit:** classes defined directly by custom loaders **do not receive AOT class loading/linking in the same way** on JDK 24; gains may come only from classes delegated to built-in parent loaders. |

**Note the word "defined":** If a custom loader **delegates** a request to the application/platform loader, the parent-defined class can still benefit. But if the custom loader calls `defineClass` to define **its own copy**, it cannot reuse archived metadata belonging to a same-named class defined by a built-in loader.

### Illustrating with the `custom` Branch

Once `app.aot` exists:

```bash
java -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo custom
```

`AotDemo` is loaded by the application loader, while `PluginFeature` is defined by the newly created `URLClassLoader`. This **does not mean the cache failed or all AOT is disabled**. The JVM can still use the cache for other classes, while the custom-loader plugin class is processed dynamically.

To verify where classes come from, combine:

```bash
java -XX:AOTCache=app.aot \
     -Xlog:class+load=info \
     -cp aot-demo.jar AotDemo custom
```

Look for loading logs for `AotDemo`, `AotDemo$CheckoutService`, and `PluginFeature`. For classes served from the archive, the source may appear as **`shared objects file`**; classes defined by a custom loader typically show normal JAR/loader sources. Exact log lines depend on the JDK and class type, so inspect the logs of your **specific run** rather than inferring solely from example output.

### Frameworks with Nested JARs or Custom Class Loaders

Some frameworks or *executable fat JARs* use their own loader to read classes from nested JARs. On JDK 24, this can prevent **application classes** from being eligible for archiving even while JDK classes use the cache. If the framework supports **unpacking/extracting the JAR** so classes load from JARs via the application loader, use the **framework's official mechanism** and rebuild the cache with that actual classpath. For example, Spring Boot / Spring Framework document **JVM AOT cache** setup and proper JAR layout requirements.

Never arbitrarily swap a production application's class loader just to chase startup gains without verifying resources, visibility, service loading, and framework correctness.

## 5. How Can Agents Invalidate the Cache?

**Java agents** (`-javaagent:...`) and **native/JVMTI agents** (`-agentlib:...` or `-agentpath:...`) can observe, instrument, or **transform bytecode** during class loading. When an agent alters class bytes or class identity, the JVM must not reuse a pre-linked result based on a **different** definition.

Key interception points include:

- `java.lang.instrument.ClassFileTransformer`: agents can register transformers to modify class contents before the JVM defines the class.
- JVMTI **`ClassFileLoadHook`**: used to inspect or transform class-file bytes during load or retransformation.
- JVMTI **`AddToBootstrapClassLoaderSearch`** and **`AddToSystemClassLoaderSearch`**: modify class lookup paths, potentially affecting archive configuration.
- **Redefine/retransform class** capabilities, debuggers, or profiling agents using special JVMTI options: these can invalidate prior pre-linking assumptions.

| Agent scenario | Risk to AOT cache | How to verify |
| --- | --- | --- |
| No agent | Fewer variables | Use as baseline to confirm cache loads cleanly. |
| Agent only collects metrics **without altering classes or loading search paths** | **Do not automatically assume incompatibility**; depends on actual hooks and JVM flags | Check cache logs and business results with the agent enabled. |
| Agent uses `ClassFileLoadHook` to modify classes | May be **incompatible** with an AOT-linked cache or cause the JVM to skip the cache | Use `AOTMode=on` for fail-fast testing; verify in logs and agent documentation. |
| Agent modifies bootstrap/system class-loader search | Risks mismatching stored classpath/JVM linking assumptions | Review agent launch flags, rebuild the cache, or adjust optimization settings. |
| Agent **added only in production**, absent during training | Class loading/linking inputs differ; cache may become invalid or less effective | Match the exact agent/config across training, assembly, and production when supported. |
| Agent dynamically attached to retransform classes at runtime | Can break AOT assumptions, causing version-specific issues to investigate | Test dynamic-attach scenarios separately with JFR, logs, and vendor diagnostics. |

**Do not say "all agents are forbidden with AOT."** An agent that merely logs differs from one that rewrites classes. Equally, **never assume an agent is compatible just because the app starts**: in `auto` mode, the JVM may silently skip the AOT cache and run as usual.

### Example Check with a Real Agent

Suppose you have a provided, tested agent JAR named `observability-agent.jar`. This is an **illustrative name**; this lesson does not create an agent JAR:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot \
     -javaagent:observability-agent.jar \
     -Xlog:cds=info \
     -cp aot-demo.jar AotDemo warm
```

If you do not have `observability-agent.jar`, **do not run this command**. With a real agent, compare logs with the **agent enabled** vs. **agent disabled**; check whether the agent registers transformers or hooks that alter classes. If the archive is rejected, `auto` mode may still succeed while **losing AOT benefits**.

**On security:** never disable security agents or drop mandatory instrumentation just to make a cache work. First check with the agent vendor for an AOT-compatible release, then pick a safe fallback policy or AOT configuration for the system.

## 6. JVM Options Directly Affecting AOT

### 6.1. Core JDK 24 Options

| Option | Exact function on **JDK 24** | Notes |
| --- | --- | --- |
| `-XX:AOTMode=off` | Does not use AOT cache | Useful as a measurement control. |
| `-XX:AOTMode=record` | Runs training, writes `AOTConfiguration` | Requires `-XX:AOTConfiguration=...`. |
| `-XX:AOTMode=create` | Builds archive from configuration file | Requires `AOTConfiguration` and `AOTCache` target; **does not invoke `main`**. |
| `-XX:AOTMode=auto` | Attempts to use valid archive; otherwise runs uncached | Suits production when availability matters. |
| `-XX:AOTMode=on` | Requires a valid archive; fails fast if unusable | Used for diagnostics; apply cautiously in deployment. |
| `-XX:AOTConfiguration=file.aotconfig` | Specifies training/assembly file | Intermediate file, not a production archive. |
| `-XX:AOTCache=file.aot` | Write target during `create` or read file during `auto/on` | **Do not** pair with a different JAR than was used to build it. |
| `-XX:+AOTClassLinking` | Enables ahead-of-time linking optimizations | Improves startup potential but tightens compatibility limits. |
| `-XX:-AOTClassLinking` | Disables advanced AOT linking | Does not automatically fix all JVMTI agent incompatibilities. |
| `-Xlog:cds` | Prints CDS/AOT archive diagnostics on JDK 24 | Combine with `-Xlog:class+load=info` to check which classes load from the archive. |

**Linking default:** in HotSpot JDK 24, if the command line specifies `-XX:AOTMode`, **`AOTClassLinking` is enabled automatically** unless `-XX:-AOTClassLinking` is explicitly given. When using traditional CDS options **without `AOTMode`**, HotSpot does not enable advanced linking by default to preserve CDS workflow compatibility.

In JDK 24, `-XX:AOTCacheOutput=file.aot` is **not yet standard syntax for this workflow**; do not copy it from JDK 25 examples into JDK 24. Use **record → create → run** as shown in Section 3.

### 6.2. JVM Flags That Alter Application Identity or Module Graph

| Option / factor | Why it has an impact | Handling |
| --- | --- | --- |
| `-cp`, `-classpath`, `-jar` | Defines app classes, JARs, and lookup order | Keep **exact JARs and classpath order** across training/assembly/production; rebuild cache on changes. |
| `--module-path`, `--module`, `--add-modules` | Alters the module graph and class/dependency set | Keep values consistent; rebuild cache on module changes. |
| `--patch-module`, `--upgrade-module-path`, `--limit-modules` | May conflict with module/CDS archiving rules | Consult JVM restrictions; do not assume AOT linking stays active. |
| `-Xbootclasspath/a`, extending system-loader search | Changes class lookup/definition paths | Avoid changes between phases and test with real agents. |
| `-javaagent`, `-agentlib`, `-agentpath` | Instrumentation can rewrite classes or alter startup | Match configs and test with `AOTMode=on` + logs. |
| `-D...` / environment variables | Can alter code paths, class loaders, or loaded classes/resources | Use representative values in training; do not force unrelated properties to match identically; verify. |
| GC and certain `-XX` flags | Affect archived heap objects/VM behavior and compatibility | Test actual GC settings; distinguish JDK 24 rules from JDK 26+. |

**Not every `-D` or `-Xmx` change breaks the cache.** Separate:

1. **Application identity/binaries** (JARs, JDK, OS/CPU) that **force cache rebuilds**.
2. **JVM options tied to class loading/linking** that can render an archive incompatible.
3. **Business values**, such as request IDs, which rarely invalidate archive binary checks directly but can make the **training workload unrepresentative**.

### 6.3. GC Flags and Version-Specific Limits

On JDK 24–25, some AOT **archived heap objects** optimizations did not work with **ZGC** because ZGC's object storage layout differs from G1 and other GCs. **JDK 26 (JEP 516)** improved AOT object caching to work with **any garbage collector, including ZGC**.

This is a **version-dependent change**: do not state broadly that "AOT cache doesn't work with ZGC" on JDK 26+, yet do not expect JDK 26 optimizations on JDK 24 either. When testing `-XX:+UseZGC`, check the JDK release, which optimizations apply, and logs rather than inferring solely from the app running.

## 7. Diagnostic Table When the Cache Is Rejected or Ineffective

| Symptom | Possible cause | How to verify / fix |
| --- | --- | --- |
| Cache exists, but startup does not improve | Training missed hot classes; custom loaders dominate the app; I/O or DB bottleneck | Check `-Xlog:class+load=info`, profile, broaden workload; measure startup and ready-time separately. |
| `AOTMode=on` errors and exits | Archive incompatible with JAR, JDK, OS/CPU, JVM flags, or file missing | Inspect `-Xlog:cds=info`; rebuild cache from exact matching artifacts and runtime. |
| `AOTMode=auto` runs, yet classes do not load from shared archive | JVM fell back without using the cache | Read logs; test `on` in staging to fail fast and identify the cause. |
| Adding `-javaagent` stops archive usage | Agent uses `ClassFileLoadHook` or modifies class definitions | Test with and without agent; identify transformer, reconfigure, or seek vendor support. |
| Plugin classes always load dynamically | Defined by a custom class loader | Inspect `class.getClassLoader()` and class-load source logs; not an error if other classes remain cached. |
| JAR changed; old cache stops working | Binary/classpath metadata no longer matches | Regenerate cache inside the build/deploy pipeline; never edit JARs after training. |
| Moving Java 24 → Java 25 | AOT cache depends on **JDK version** | Build a fresh cache on JDK 25; do not reuse Java 24 `.aot` files. |
| Using `-cp classes` or `--module-path` with exploded directories | Archiving/CDS restricts non-empty directories | Package classes as JARs/modular JARs with a fixed classpath. |
| Cache works with G1, poor benefit on ZGC in JDK 24 | Some archived heap optimizations are GC-constrained | Test separately and document versions; JDK 26+ added JEP 516. |
| Copied `-XX:AOTCacheOutput=...` onto JDK 24 and JVM rejects it | CLI ergonomics feature added in JDK 25 | On JDK 24, use the two `record` and `create` commands. |
| Class behaves wrongly when changing agent or class loader | Instrumentation/loader conflict or environment dependency | Prioritize correctness; temporarily disable AOT to isolate the cause; never "force" a broken cache. |

## 8. Designing an AOT Cache Test Matrix

Measure AOT by **isolating variables**, rather than comparing two completely different sets of JVM flags and attributing the whole delta to AOT.

| Scenario | JDK | Loader / agent | JVM mode | What to verify |
| --- | --- | --- | --- | --- |
| A. Baseline | 24 | System loader, no agent | `AOTMode=off` | Startup duration without AOT archive. |
| B. Standard cache | 24 | System loader, no agent | `auto + AOTCache` | Does the cache load, and which classes come from the shared archive? |
| C. Fail-fast | 24 | System loader, no agent | `on + AOTCache` | Confirm the cache is genuinely accepted. |
| D. Custom loader | 24 | `URLClassLoader` in `custom` branch | `auto + AOTCache` | Plugin class is not AOT-linked by default; app/JDK classes may still be cached. |
| E. Agent | 24 | Real instrumentation agent | `auto` or `on` test | Is the cache rejected or reduced in scope? Does the agent modify classes? |
| F. Changed JAR | 24 | JAR differing from training build | `on + old cache` | Expect incompatibility; rebuild. |
| G. JDK upgrade | 25 | Same source/JAR built for JDK 25 | **Newly created** cache on 25 | Test JEP 514 syntax and JEP 515 method profiles; do not reuse JDK 24 cache. |

### Verifying Cache Usage Instead of Only Timing

**A. Baseline run without cache** (on JDK 24):

```bash
java -XX:AOTMode=off \
     -cp aot-demo.jar AotDemo warm
```

**B. Cached run with logging**:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot \
     -Xlog:cds=info -Xlog:class+load=info \
     -cp aot-demo.jar AotDemo warm
```

**C. Enforced compatibility run**:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot \
     -Xlog:cds=info \
     -cp aot-demo.jar AotDemo warm
```

On PowerShell, combine each command onto **one line** as in Section 3. To write logs to a file, use `-Xlog:cds=info:file=cds.log` on HotSpot; avoid overwriting logs across trials so evidence is preserved.

When reading `class+load`, look for **`source: shared objects file`** on appropriate classes; exact JDK/HotSpot wording can vary across releases. Never assume every class in the JAR is cached. For quantitative results, also measure **cold start**, time to readiness, CPU and memory (RSS), and GC counts across repeated runs with identical JDK, JAR, OS/CPU, and system state.

**Do not fabricate performance numbers:** This lesson designs tests and verification signals rather than promising a fixed percentage speedup. On a tiny app like `AotDemo`, JVM startup overhead can mask differences.

## 9. Upgrading to JDK 25/26: Keep the Concepts, Update the Options

### JDK 25 – One-Command Cache Creation (JEP 514)

With **JDK 25**, instead of invoking `record` and `create` manually, you can run:

```bash
java -XX:AOTCacheOutput=app25.aot \
     -cp aot-demo.jar AotDemo warm
```

The JVM automatically performs the steps needed to build the cache. Afterward:

```bash
java -XX:AOTCache=app25.aot \
     -cp aot-demo.jar AotDemo warm
```

**JDK 25 must be used for both commands above.** `app25.aot` is **not** an upgraded version of `app.aot` created on Java 24; it must be freshly generated from JDK 25 with valid artifacts. JEP 514's shorter CLI **does not bypass** compatibility rules for agents, class loaders, and modules.

**JEP 515** in Java 25 adds storage of **method execution profiles**, giving JIT earlier information at startup. For Java 24, **never** claim the AOT cache already contains all profile or machine-code optimizations of later JDKs.

### JDK 26 – AOT Object Caching with Any GC (JEP 516)

JDK 26 alters how archived heap objects are built so that **all GCs, including ZGC**, are supported. For ZGC workloads, this can unlock additional AOT gains compared to JDK 24/25. However, constraints around application identity, training timing, class loaders, and instrumentation **still need verification**; switching GC does not eliminate other limits.

**Safe upgrade workflow:**

1. Choose a **supported JDK release** as the deployment target.
2. Use that exact JDK to run training and build the cache.
3. Keep JAR artifacts, classpath/module paths, and relevant flags consistent in production.
4. Test with real **agents, custom loaders, GC, JIT, and container images**.
5. Start production with **`AOTMode=auto`** when fallback is desired; use fail-fast only for deliberate verification or strict control.

## 10. Operational and Security Principles

- **The cache is a build/training output**, not a shared library portable across JDKs. Changing JDK release, CPU architecture, or OS requires rebuilding.
- **Never edit, "patch," or transplant caches across incompatible artifacts** to force JVM acceptance; if a cache is invalid, regenerate it through an auditable pipeline.
- **Never store training secrets in example configs.** Training runs must use synthetic data and controlled configurations. Assess the risk of caches holding archived object state; apply appropriate file permissions and artifact policies.
- **Never disable mandatory security or monitoring agents** just to make AOT work; test compatibility or choose to run without the cache.
- For plugin/framework **custom loaders**, identify which code is defined by custom loaders; never estimate cached-class coverage from the `.aot` file size.
- When evaluating performance, always verify **business correctness, request readiness, error rates, and resource limits** before examining startup speed.

## 11. Checklist and Self-Assessment Questions

- [ ] Distinguish **AOT class loading/linking**, **CDS**, **AOT cache**, and **native image**.
- [ ] Know JDK 24's three phases **record → create → run**; do not confuse them with JDK 25's `-XX:AOTCacheOutput`.
- [ ] Package inputs into stable **JARs**, keeping classpath/module order and runtime version consistent.
- [ ] Distinguish classes defined by **application/platform/bootstrap loaders** from classes defined directly by **custom loaders**.
- [ ] Test the real impact of `-javaagent`/JVMTI hooks rather than assuming all agents are compatible or all are forbidden.
- [ ] Know that `AOTMode=auto` provides fallback and `AOTMode=on` fails fast on **JDK 24**.
- [ ] Use `-Xlog:cds` and `-Xlog:class+load=info` to confirm cache effectiveness.
- [ ] Regenerate the cache when upgrading the JDK or changing OS/CPU, JARs, or class-loading configuration.
- [ ] Distinguish ZGC limitations in JDK 24/25 optimizations from the **JEP 516 improvement in JDK 26**.

**Question 1:** Why does a cache built from `AotDemo warm` not guarantee optimization for `PluginFeature` in `AotDemo custom`? **Because training never traversed that branch and the plugin class is defined by a custom `URLClassLoader`**, failing JDK 24's archiving assumptions for the application loader.

**Question 2:** When `-javaagent` is enabled and the program runs with correct output, can you conclude the cache was used? **No.** `auto` may have fallen back; check `-Xlog:cds` and class-load sources, and test `on` in a test environment.

**Question 3:** Why should `app.aot` not be shared between JDK 24 and JDK 25 images? **The cache is tightly bound to the JDK release**; it must be rebuilt on the target JDK.

**Question 4:** If a ZGC app on JDK 24 does not benefit well from archived heap objects, is Java 26 identical? **No**; Java 26 added **JEP 516** for any GC, though you must still measure and check which classes actually use the archive.

## Still-Applicable Official Documentation

1. [OpenJDK – JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): JDK 24 foundation, ahead-of-time linking, and consistency/class loader/agent limits.
2. [Oracle Java SE 24 – The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache`, and `AOTClassLinking`.
3. [Oracle Java SE 24 – Application Class Data Sharing](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#application-class-data-sharing): non-empty directory limits, classpath/module path, flags, and `-Xlog:cds` logging options.
4. [Oracle Java SE 24 – ClassLoader](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ClassLoader.html): built-in loaders, application loader, custom loaders, and class definition rules.
5. [Oracle Java SE 24 – JVM TI](https://docs.oracle.com/en/java/javase/24/docs/specs/jvmti.html) and [Java Instrumentation API](https://docs.oracle.com/en/java/javase/24/docs/api/java.instrument/java/lang/instrument/package-summary.html): `ClassFileLoadHook`, class-file transformers, and search path changes.
6. [OpenJDK – JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) and [Oracle Java SE 25 – The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): `AOTCacheOutput` starting in Java 25.
7. [OpenJDK – JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): expanding cache data types in Java 25.
8. [OpenJDK – JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) and [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): archived objects / ZGC improvements.
9. [Spring Framework – JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): JAR classpath requirements, framework compatibility, and version-specific AOT examples.
