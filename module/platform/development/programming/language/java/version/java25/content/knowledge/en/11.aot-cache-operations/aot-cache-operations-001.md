# Determining Cache Compatibility with the JDK, Application Code, and Runtime Configuration

## 1. Current Objective and Scope

In **JAVA_VERSION_JAVA25**, the AOT cache enables the JVM to reuse pre-prepared data to reduce startup and warm-up times. However, the cache is only useful when the **cache creation environment (training/assembly)** is compatible with the **cache usage environment (production)**. A successfully generated `.aot` file does not mean it can be safely used across any build, JDK, operating system, or runtime configuration.

This lesson guides you through identifying and verifying compatibility conditions across four groups:

1. **JDK and platform:** JDK release, JVM distribution, operating system, and CPU architecture.
2. **Application code:** artifact, classpath/module path, dependencies, JAR order, and JAR timestamps.
3. **Runtime configuration:** JVM options, agents, module options, class loading, and garbage collector.
4. **Training data:** whether the workload is representative of production, so the cache is not only valid but also effective.

**Documentation status as of November 27, 2026:**

- The AOT cache was introduced in JDK 24 via JEP 483.
- Java 25 includes JEP 514 for single-command cache creation and JEP 515 to add method profiles to the cache.
- JDK 25 does not yet fully support AOT object caching with ZGC.
- **JDK 26 includes JEP 516 — Ahead-of-Time Object Caching with Any GC**, extending AOT object cache support to all garbage collectors, including ZGC. The cache still depends on the JDK release, so when upgrading from JDK 25 to 26, the cache must be recreated.

The main examples in this lesson use JDK 25 HotSpot. When deploying with a newer JDK or a different JVM distribution, verify the documentation and options supported by that vendor.

## 2. Compatibility Model: A Cache Is Tied to a Specific Combination

According to Oracle's `java` command documentation, an AOT cache is created for a specific combination of:

- **A specific application**, identified via `-classpath`, `-jar`, or `--module-path`.
- **A specific JDK release.**
- **A specific operating system and CPU architecture.**

If any of these factors change, the cache must be recreated. In addition to these three primary identifying factors, incompatible JVM options can also prevent the cache from loading. Spring Framework also specifies practical requirements regarding the JVM, classpath, JAR order, and timestamps.

```mermaid
flowchart TD
    A["AOT cache created"] --> B["Application identity"]
    A --> C["JDK / JVM release"]
    A --> D["OS + CPU architecture"]
    A --> E["JVM options / agents"]
    A --> F["Training workload"]
    B --> G{"Is production compatible?"}
    C --> G
    D --> G
    E --> G
    F --> H["Evaluate profile effectiveness"]
    G -->|"Yes"| I["Attempt cache load and verify logs"]
    G -->|"No"| J["Create a new cache"]
    I --> H
```

Two questions must be distinguished:

- **Can the cache be loaded?** This is a question of compatibility.
- **Does the cache make the application faster?** This is a question of training suitability and optimization effectiveness.

A cache may be loadable yet contain few classes or unrepresentative method profiles, resulting in very low improvement. Conversely, a good training workload cannot rescue a cache created from an incompatible JDK or artifact.

## 3. Condition 1 — JDK Release and JVM Distribution Must Match

### 3.1. Use the same JDK release in training and production

A cache is tied to a **JDK release**. For example:

| Cache created with | Runtime used | Decision |
|---|---|---|
| JDK 25 | JDK 25 in the same compatible environment | Can be used after checking the remaining conditions |
| JDK 25 | JDK 26 | **Recreate cache** |
| JDK 26 | JDK 25 | **Recreate cache** |
| JDK 25.0.x | A different update of JDK 25 | Check per release/vendor; the safe procedure is to recreate the cache after a JDK update |
| One vendor build | A different vendor/JVM build | Do not assume cross-compatibility; verify and preferably recreate using the exact production runtime |

Oracle documentation describes the cache per specific JDK release. Spring Framework recommends using **the exact same JVM that created the cache** when rerunning. Therefore, in CI/CD, pin the JDK distribution and build so that training, assembly, and production remain consistent.

Do not check only the `java.version` string. Record the vendor, runtime version, VM name, build number, and actual `java` executable path. Machines with multiple JDKs installed may build with one JDK but launch with another.

### 3.2. Verify the actual JDK

Run on both the training machine and the production environment:

```bash
java -version
java -XshowSettings:properties -version
javac -version
```

Record at minimum:

- `java.version` and `java.runtime.version`.
- `java.vendor`, `java.vm.vendor`, `java.vm.name`.
- `java.home`.
- The JDK version of the container/VM actually running the process.

On Linux, you can additionally check:

```bash
which java
readlink -f "$(which java)"
```

On Windows PowerShell:

```powershell
where.exe java
$env:JAVA_HOME
java -version
```

**Note:** `javac -version` only reports the compiler that the shell is invoking. It does not prove that the production process uses the same runtime. Check inside the actual container/pod or service process.

### 3.3. Recreate the cache when upgrading the JDK

When upgrading from JDK 25.0.x to a newer update, from JDK 25 to JDK 26, or changing distributions:

1. Build/retrieve the exact application artifact.
2. Run training with the target JDK.
3. Create a new cache using that same JDK.
4. Test loading the cache on the exact production runtime.
5. Publish the cache tied to the new release along with the application manifest.

Do not reuse a cache from a previous JDK just because the application's major version has not changed. A JDK update can alter the runtime, format, or internal assumptions related to the cache.

## 4. Condition 2 — Operating System and CPU Architecture Must Match

An AOT cache is not a portable artifact like a JAR. JDK documentation defines the cache by **OS and CPU architecture**.

| Training | Production | Can the cache be reused? |
|---|---|---|
| Linux x86-64 | Linux x86-64 | Possibly, if other conditions match |
| Linux AArch64 | Linux x86-64 | No; create a separate cache |
| Windows x64 | Linux x64 | No; create a separate cache |
| macOS AArch64 | Linux AArch64 | No; create a separate cache |
| Linux x86-64 on VM | Linux x86-64 in container | Possibly if the platform/JDK and other conditions are compatible; must be verified in practice |

For multi-architecture containers, do not create a single cache and include it in an image manifest for both `linux/amd64` and `linux/arm64`. Create separate cache artifacts for each target platform.

In the pipeline, explicitly record the OS, base image version, CPU architecture (`amd64`, `arm64`/`aarch64`), JDK distribution/build, container image digest, and the corresponding cache artifact.

JDK documentation specifies OS and CPU architecture as the primary compatibility factors. Pinning the same base image helps reproduce the environment and reduce secondary discrepancies, though one should not claim that every minor difference between Linux distributions automatically invalidates a cache unless the vendor documentation states so.

## 5. Condition 3 — Application Artifact and Classpath Must Be Consistent

This is a very common group of causes for a cache not being used.

### 5.1. The cache is tied to how the application is launched

The JVM determines application identity based on the launch mechanism, such as:

```bash
# Classpath
java -cp app.jar com.example.Main

# Executable JAR
java -jar app.jar

# Named module
java --module-path mods -m com.example.app/com.example.Main
```

Do not create a cache using one launch mechanism and assume it can be used with another. For example, training with `-cp app.jar` while production uses `-jar app.jar` can change how the JVM identifies the classpath.

For applications using a module path, record the module path and module options in the manifest; do not store only the `.aot` filename.

### 5.2. The JAR list must be stable

Spring Framework specifies concrete requirements:

- The classpath should be provided as **a single JAR or a list of JARs**.
- Avoid directories, `*` wildcards, and nested JARs in the classpath used to create the cache.
- When using the cache, the classpath must **match the training classpath and preserve the same order**.
- Additional JARs or directories may be appended at the end of the production classpath under the conditions described by Spring; the appended portion is not in the cache.
- Preserve the timestamps of the JARs between training and production.

Example training classpath:

```bash
java -XX:AOTCacheOutput=app.aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

Production needs to preserve the order of the JARs used during training:

```bash
java -XX:AOTCache=app.aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

If an additional JAR not in the cache is needed, Spring Framework permits appending it at the end of the classpath per its guidelines:

```bash
java -XX:AOTCache=app.aot \
  -cp "app.jar:lib/core.jar:lib/db.jar:lib/optional-extension.jar" \
  com.example.Main
```

The appended JAR does not benefit from cached data. If a new dependency alters behavior, class loading, or application structure, recreate the cache rather than relying on the extended classpath exception.

On Windows, the classpath separator is `;` instead of `:`.

### 5.3. Do not use wildcards or directories in the training classpath

Example to avoid:

```bash
# Do not use as a training classpath for AOT cache.
java -XX:AOTCacheOutput=app.aot \
  -cp "app.jar:lib/*:classes/" \
  com.example.Main
```

Wildcards allow the set of JARs to change based on directory contents and resolution order. Directories can contain modified classes that are not tracked by a JAR digest.

Instead, generate an explicit JAR list with a stable order derived from the build manifest.

### 5.4. JAR timestamps must be preserved

Spring Framework requires preserving JAR timestamps. If training creates a cache from a set of JARs, and the pipeline subsequently repackages the same bytecode with modified timestamps, the cache may no longer satisfy usage conditions.

Therefore:

- Do not repackage JARs after training.
- Do not run copy/zip steps that alter timestamps before production.
- Use the same immutable artifacts across training, assembly, and production.
- Record the SHA-256 along with the timestamp of each JAR in the manifest.
- If rebuilding, changing dependencies, or modifying JAR contents, create a new cache.

**Simple operational rule:** each application build has one corresponding cache; do not use a cache from a previous build just because the JAR filenames have not changed.

## 6. Condition 4 — Source Code and Dependencies Must Match the Cache

The cache is created from a specific application state. The following changes require creating a new cache:

| Change | Action |
|---|---|
| Modifying source code and building new bytecode | Create a new cache |
| Adding or removing a dependency | Create a new cache |
| Upgrading a library version | Create a new cache |
| Replacing a JAR while keeping the same filename | Create a new cache |
| Changing a module descriptor or module path | Create a new cache and recheck module options |
| Changing classpath order | Restore the training order or create a new cache |
| Changing only an external service endpoint | May not make the cache incompatible; still evaluate impact on training profiles |
| Changing a Spring profile that alters the set of loaded beans/classes | Check and preferably retrain using the production profile |
| Changing the workload while keeping the same artifact | Cache may still load; retrain if profiles are no longer representative |

Do not look solely at `pom.xml` or `build.gradle`. Compare the **final runtime classpath**, because plugins, packaging, shading, dependency resolution, and container layers can cause the actual set of JARs to differ.

### 6.1. Verify artifacts using hashes

Example of generating SHA-256 hashes on Linux:

```bash
sha256sum app.jar lib/core.jar lib/db.jar
```

On PowerShell:

```powershell
Get-FileHash .\app.jar -Algorithm SHA256
Get-FileHash .\lib\core.jar -Algorithm SHA256
Get-FileHash .\lib\db.jar -Algorithm SHA256
```

Hashes help prove that the JARs in training and production are identical. Combine hashes with classpath order and timestamps; individual file hashes cannot prove runtime classpath order.

## 7. Condition 5 — JVM Options and Java Agents Must Be Compatible

A cache can have the right JDK, right JARs, and right OS/CPU and still fail to load due to JVM configuration.

Categories to review:

| Category | Example | Risk |
|---|---|---|
| **Bytecode-modifying JVMTI agent** | Agent using `ClassFileLoadHook` to alter classes | Production classes may differ from training classes |
| **Agent altering class loader search** | Calling `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch` | Changes the set of classes that can be loaded |
| **Instrumentation/redefinition** | Agent transforming or redefining classes | Linked classes may no longer correspond to the cache |
| **Module options** | `--patch-module`, `--upgrade-module-path`, `--limit-modules` | Changes the module graph or class visibility |
| **Class path/module path** | Adding, removing, or reordering JARs | Application identity is no longer compatible |
| **AOT class linking** | `-XX:+AOTClassLinking` or AOT modes enabling it automatically | Some production options are incompatible with linked classes |

Not every `-javaagent` will necessarily break the cache. The issue is whether an agent modifies classes, appends classes to loader searches, or changes module/class loading. Check the specific capabilities of the agent and the JVM logs.

### 7.1. Keep JVM configuration consistent

Record in full:

- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and related launcher environment variables.
- `-javaagent`, `-agentlib`, `-agentpath`.
- `--module-path`, `--add-modules`, `--patch-module`, `--upgrade-module-path`, `--limit-modules`.
- `-Xbootclasspath/a` and class loading options.
- `-XX:+AOTClassLinking` or related AOT options.
- Diagnostic/monitoring options automatically injected by the platform or cloud provider.

Do not diff only the launch script file. Some environments inject JVM options from environment variables, sidecars, service wrappers, or monitoring agents.

### 7.2. AOTClassLinking and the module graph

When `-XX:AOTMode` is specified, Java 25 HotSpot enables `AOTClassLinking` automatically; it can be disabled with `-XX:-AOTClassLinking`. AOT class linking can enable additional optimizations such as pre-resolving certain `invokedynamic` call sites, but a cache created this way is more restrictive when production modifies module/class loading.

Options such as `--patch-module`, `--upgrade-module-path`, or agents with a class-file load hook must be thoroughly tested. Some rules described in CDS documentation should not be automatically applied verbatim to every AOT cache scenario; inspect the `-Xlog:aot` messages of the exact JVM being run.

**Rule:** do not add an agent or module patch in production after creating a cache without retesting the cache with the exact production command line.

## 8. Condition 6 — Garbage Collector and Changes Between JDK 25 and JDK 26

This is a key version consideration when deploying today.

### 8.1. Limits of AOT object caching on Java 25

The JDK 24/25 AOT cache can store class data and heap objects. However, the object cache format prior to JEP 516 depends on how the garbage collector represents objects and references. Therefore, AOT optimizations related to cached heap objects **do not support ZGC on JDK 25**.

If the system uses JDK 25 and ZGC:

- Do not assume the AOT cache provides full object caching benefits.
- Check the logs and documentation of the exact JDK distribution.
- Measure in practice; do not equate the ability to load partial class data with using the entire AOT object cache.
- If ZGC is a strict requirement, evaluate upgrading to JDK 26 or a vendor-supported build.

### 8.2. JDK 26 with JEP 516

JEP 516 in JDK 26 changes how cached objects are stored and loaded to support all garbage collectors, including ZGC. The JVM can use a GC-agnostic object format instead of relying solely on a collector-specific layout.

This does **not** mean a Java 25 cache can be used with JDK 26. The cache remains tied to the JDK release, so:

1. Upgrade the JDK to 26.
2. Build/verify the application artifact with JDK 26.
3. Run training and create a new cache using JDK 26.
4. Test the cache with production GC and JVM options.
5. Publish the new cache only after verifying the logs and startup/warm-up results.

### 8.3. Should you change GC between training and production?

With JDK 25, avoid changing the GC or options affecting heap/layout between the two phases without verification. With JDK 26 and JEP 516, AOT object caching supports any GC, yet you still must test the exact JDK release, command line, and production workload. Do not treat expanded GC support as a reason to bypass other compatibility conditions.

## 9. Training Workload: Compatibility Does Not Equal Effectiveness

JDK 25 includes JEP 515, allowing method execution profiles from a training run to be included in the AOT cache. Consequently, the quality of the training workload affects warm-up capability.

### 9.1. Training must represent production

Consider an order application with three processing flows:

| Flow | Assumed production share | Method to be executed |
|---|---:|---|
| Order lookup | 60% | `OrderService.find()` |
| Order creation | 30% | `OrderService.create()` |
| Refund | 10% | `RefundService.process()` |

If training only hits the health endpoint, the cache may contain classes needed for startup but lack profiles for hot business methods. When production runs order creation or refunds, the JIT still has to observe and optimize those code paths.

### 9.2. Separating compatibility conditions from effectiveness conditions

| Change/scenario | Impact |
|---|---|
| Changing JDK release | Cache incompatible; must recreate |
| Changing OS/CPU architecture | Cache incompatible; must recreate |
| Changing application JAR/dependency | Cache incompatible; must recreate |
| Training misses hot business paths | Cache may load, but warm-up benefit is low |
| Training loads too many test frameworks/unnecessary classes | Cache bloats and contains unhelpful data |
| Production has a different request ratio than training | Cache may load, but method profiles are less representative |
| Adding a feature without changing classpath, altering call flows | Consider retraining to update profiles |

With JDK 25, to benefit from method profiling, execute a representative portion of production-like workflows instead of only initializing the `ApplicationContext` and exiting.

### 9.3. Use safe data

Training can open DB connections, send messages, write files, or call external services. Use synthetic data, sandbox databases, mocks, or controlled environments. Do not replay live production transactions just to generate profiles. Ensure training does not produce side effects that production would later have to handle.

## 10. Specific Configuration for Spring Boot Executable JARs

Spring Boot recommends using the **extracted application form** to satisfy AOT cache class loading requirements.

### 10.1. Extract the application

```bash
java -Djarmode=tools -jar my-app.jar \
  extract --destination application

cd application
```

### 10.2. Create the cache via training

```bash
java -XX:AOTCacheOutput=app.aot \
  -jar my-app.jar
```

With Java 25, if you want method profiles to reflect business logic, execute representative workflows before the process terminates and produces the cache. Simply using `-Dspring.context.exit=onRefresh` may be appropriate when the goal is startup/context initialization, but it will not generate complete profiles for business methods that never ran.

### 10.3. Run production with the cache

```bash
java -XX:AOTCache=app.aot \
  -jar my-app.jar
```

The cache is only effective with the **extracted form** per Spring Boot's guidelines. Reverting to running the original nested executable JAR may prevent the cache from being used.

### 10.4. When upgrading Spring Boot or dependencies

If you rebuild the executable JAR, change dependencies, packaging plugins, or the extracted classpath structure, you must recreate the cache. Do not copy a cache from an old image to a new image simply because the `app.aot` file has the same name.

## 11. Verifying Whether the Cache Is Actually Compatible

Do not merely check whether the `.aot` file exists. Verify that the JVM loads the cache.

### 11.1. Use AOT logs

```bash
java -XX:AOTCache=app.aot \
  -XX:AOTMode=auto \
  -Xlog:aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

`-Xlog:aot` provides information on the cache loading process and why a cache was not used.

### 11.2. Use class loading logs

```bash
java -XX:AOTCache=app.aot \
  -Xlog:aot,class+load=info \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

Class loading logs help identify which classes are loaded from the shared objects file and which still must be loaded via the normal path.

### 11.3. Use `AOTMode=on` in testing

Java 25 supports the modes `auto`, `off`, `record`, `create`, and `on`.

- `auto`: default; if the cache is incompatible, the JVM continues running without using the cache. This is the more suitable choice for production.
- `on`: requires the cache to load; otherwise, the JVM reports an error and exits. Used in CI/staging to catch mismatches.
- `off`: disables the AOT cache.
- `record`: training phase.
- `create`: assembly phase.

Fail-fast example in CI:

```bash
java -XX:AOTCache=app.aot \
  -XX:AOTMode=on \
  -Xlog:aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

If the command above fails, check the JDK, application identity, OS/CPU, classpath, timestamps, JVM options, and agents. Do not switch to `auto` and conclude the cache is compatible; `auto` may simply be running the application without the cache.

**Version note:** Java 25 uses mode `on` to fail fast; do not copy a `required` option from documentation or examples of another JDK version if it is not supported by the JDK in use.

## 12. Pre-Release Compatibility Matrix

Use the following matrix in your release pipeline:

| Item | Training | Production | Result |
|---|---|---|---|
| JDK vendor/build | Record specifically | Record specifically | Same JDK release; prefer same distribution/build |
| OS | Linux/Windows/macOS | ... | Must be the same compatible OS |
| CPU architecture | x86-64/ARM64 | ... | Must be the same architecture |
| Application artifact | SHA-256 | SHA-256 | Must match |
| JAR timestamps | Timestamp list | Timestamp list | Preserved |
| Classpath | Ordered list | Ordered list | Same order; production may append additions per Spring |
| Module path | Actual value | Actual value | Verify same module graph/options |
| JVM options | Full command line | Full command line | No incompatible options |
| Java agents | Agent + version + capabilities | Agent + version + capabilities | Do not alter classes/loading beyond cache assumptions |
| Garbage collector | Collector + options | Collector + options | Especially check JDK 25 and ZGC limitations |
| Training workload | Executed flows | Actual workload | Must be sufficiently representative of hot methods |
| Cache artifact | Hash + path | Hash + path | Exact cache for the build/platform/release |

### Decisions

- **PASS:** all hard conditions match, `AOTMode=on` loads the cache successfully in CI/staging, and logs confirm usage.
- **REBUILD:** application artifact, JDK release, OS, or CPU architecture changed; or classpath/JARs no longer match.
- **INVESTIGATE:** JVM options/agent/module settings differ, cache is only partially used, or logs do not clarify the reason.
- **RETRAIN:** cache remains compatible, but workload/profiles are unrepresentative of production or application behavior has changed significantly.

## 13. Manifest for Cache Traceability

Each cache should be accompanied by a manifest recording the conditions used to create it. Example:

```yaml
application:
  name: orders-api
  version: "2.8.0"
  artifactSha256: "<sha256-of-application-artifact>"
  classpath:
    - "app.jar"
    - "lib/core.jar"
    - "lib/db.jar"
  jarTimestamps:
    app.jar: "<timestamp>"
    lib/core.jar: "<timestamp>"
    lib/db.jar: "<timestamp>"

runtime:
  vendor: "<jdk-vendor>"
  runtimeVersion: "<exact-runtime-version>"
  javaRelease: "25"
  os: "linux"
  architecture: "amd64"
  garbageCollector: "G1"
  vmOptions:
    - "-XX:AOTMode=auto"

training:
  profile: "production-like-smoke"
  workflows:
    - "health-check"
    - "create-order"
    - "find-order"
  generatedAt: "<UTC-timestamp>"

cache:
  file: "app.aot"
  sha256: "<sha256-of-cache>"
```

This is a **metadata template**, not a default JVM configuration. Populate values from the actual pipeline/runtime. Do not record secrets, access tokens, or customer data in the manifest.

The manifest helps answer: which build created the cache, which JDK release/vendor, what classpath order, which OS/CPU the cache targets, which workflows training executed, and whether production is using the exact cache artifact.

## 14. Diagnosing Common Compatibility Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| JVM ignores cache, yet application still runs | `AOTMode=auto` fallback, wrong JDK, OS/CPU, or classpath | Enable `-Xlog:aot`, test `AOTMode=on` in staging |
| `AOTMode=on` reports inability to load cache | Cache does not exist, wrong file permissions, or incompatible conditions | Check path, permissions, JDK, platform, and command line |
| Some classes are not loaded from cache | Training did not load those classes or classpath differs | Use class loading logs and retrain |
| Cache is ineffective after a rebuild | JARs/dependencies/timestamps changed | Create a new cache from the exact build |
| Running Spring Boot, yet cache has no effect | Extracted application form not used | Extract executable JAR per guidelines |
| Cache works on amd64 but not on arm64 | Different CPU architecture | Create separate caches per platform |
| Cache stops working when adding a monitoring agent | Agent may modify classes or change loader search | Check capabilities and test without the agent to isolate |
| Cache loads, yet warm-up remains slow | Training did not cover hot methods | Add production-like workflows and recreate cache |
| JDK 25 with ZGC lacks full object-cache benefit | Limitation prior to JEP 516 | Evaluate G1/Parallel or upgrade to JDK 26 and recreate cache |
| After upgrading to JDK 26, JDK 25 cache cannot be used | Cache depends on JDK release | Recreate the cache using JDK 26 |

Do not treat every "cache ignored" message as an application failure. The AOT cache is a performance optimization; the application can run normally when the JVM falls back. However, the pipeline must detect fallbacks if the release target requires the cache to be used.

## 15. Hands-On Exercise: Creating a Compatibility Matrix for an Application

Assume the `orders-api` application consists of `app.jar`, `core.jar`, and `db.jar`, running in a Linux x86-64 container with JDK 25.

### Step 1 — Record the training environment

Collect the JDK vendor, runtime version, Java release, OS and CPU architecture, garbage collector, full JVM options and Java agents, SHA-256/timestamp of each JAR, and the exact classpath order.

### Step 2 — Create a cache from a fixed classpath

```bash
java -XX:AOTCacheOutput=app.aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

Training must execute the required workload. Do not use wildcards or directories in the classpath.

### Step 3 — Verify in a compatible environment

Use the same JDK release, OS/CPU, and application artifact:

```bash
java -XX:AOTCache=app.aot \
  -XX:AOTMode=on \
  -Xlog:aot \
  -cp "app.jar:lib/core.jar:lib/db.jar" \
  com.example.Main
```

Record whether the cache is loaded and whether classes are reused.

### Step 4 — Test controlled changes

Successively try replacing `app.jar` with a new build, swapping the order of `core.jar` and `db.jar`, inserting a JAR in the middle of the classpath, appending a JAR at the end of the classpath, switching from JDK 25 to 26, changing OS/CPU architecture, adding an agent capable of transforming classes, and changing the training workload while keeping the artifact unchanged.

For each case, clearly record whether it is a **hard incompatibility**, **needs investigation**, or simply a **training effectiveness change**. Do not rely solely on whether the process starts; use logs to confirm whether the cache is actually used.

### Step 5 — Check the difference between Java 25 and Java 26

If the Java 25 environment uses ZGC, note the AOT object caching limitation of that release. Then create a new cache with JDK 26 and re-verify according to JEP 516. Do not reuse the Java 25 cache file during the Java 26 test.

### Completion criteria

- A manifest exists containing complete application/JDK/platform/classpath/JVM options.
- Changes that mandate creating a new cache are identified.
- Incompatible caches are distinguished from loadable caches with poor training.
- Log evidence exists confirming when the cache is used.
- A procedure exists to recreate the cache after changing the JDK or application build.

## 16. Pre-Production Cache Checklist

- [ ] Cache was created with the exact JDK release of the production runtime.
- [ ] JDK vendor/build is recorded; prefer the same distribution and build in training and production.
- [ ] OS and CPU architecture match; caches are separated per target platform.
- [ ] Application identity (`-cp`, `-jar`, `--module-path`) is kept consistent.
- [ ] Classpath is an explicit list of JARs, with no wildcards or directories during training.
- [ ] Production classpath preserves training order; extensions are only appended under Spring conditions.
- [ ] JAR timestamps and hashes are preserved.
- [ ] Every new dependency or application build produces a new cache.
- [ ] JVM options and Java agents are reviewed; no unexpected class transformation or loader modification occurs.
- [ ] Module options and `AOTClassLinking` have been tested on the exact command line.
- [ ] Garbage collector is compatible with the JDK; JDK 25 ZGC limitations and JEP 516 changes in JDK 26 are accounted for.
- [ ] Training workload represents production execution paths and hot methods.
- [ ] Spring Boot executable JAR is extracted per guidelines prior to cache creation.
- [ ] `-Xlog:aot` confirms the cache is loaded; CI/staging uses `AOTMode=on` to fail fast.
- [ ] Production uses an appropriate fallback mode, avoiding halting the entire service solely due to an unexpected cache incompatibility.
- [ ] Manifest and cache artifact are tied to the application version, JDK, OS/CPU, and digest.
- [ ] Startup/warm-up benchmarks are conducted after each new cache creation.

### Official References

1. [Oracle Java 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
2. [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483)
3. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514)
4. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
5. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html)
6. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html)
7. [Inside.java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations (09/01/2026)](https://inside.java/2026/01/09/run-aot-cache/)
8. [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
9. [Oracle — JDK 26 Release Notes: Ahead-of-Time Object Caching with Any GC](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
10. [Oracle Java Virtual Machine Specification — Loading, Linking, and Initialization](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html)
