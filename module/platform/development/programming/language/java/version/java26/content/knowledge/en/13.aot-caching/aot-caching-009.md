# Verifying cache usage with -Xlog:aot

The mere existence of a `.aot` file on disk does not prove the JVM has loaded and used it. In the default `AOTMode=auto` mode, the JVM can skip an incompatible cache and continue running the application normally. As a result, the application still starts successfully without receiving the startup/warmup benefits the team expects.

On JDK 26, unified logging with `-Xlog:aot` helps uncover why a cache was not used, especially mismatches between cache creation and production execution. When you need definite verification in staging or CI, combine logging with `-XX:AOTMode=on`: the JVM must load the cache and will stop if it cannot be used. After confirming the configuration, production typically returns to `auto` so the application still starts if the cache encounters an issue.

## 1. The role of -Xlog:aot

`-Xlog:aot` enables logging for the AOT component in HotSpot via unified logging. It is a runtime diagnostic option, not an option to enable AOT, and does not by itself cause the cache to be used.

Logs help answer questions such as:

- Did the JVM encounter any issues loading the AOT cache?
- Does the cache differ from runtime configuration in any module property or JVM option?
- Why could the archived module graph or part of an AOT optimization not be used?
- Does the cache need to be regenerated with the current JDK, application, or runtime configuration?

Example running the application with the cache and writing logs to a file:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot:file=aot.log:time,uptime,level,tags -jar app.jar
```

The `-Xlog` parts in the example:

| Component | Meaning |
|---|---|
| `aot` | Selects the AOT log tag at the default `info` level |
| `file=aot.log` | Writes logs to a file instead of only printing to the console |
| `time,uptime,level,tags` | Logs wall-clock time, JVM uptime, log level, and tags |

If you only want a quick view in the terminal, use:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot -jar app.jar
```

`-Xlog:help` displays the syntax, tags, and log levels available in the exact JDK you are running. When more detail is needed, check available tags before choosing `debug` or `trace` levels; overly verbose logging can generate large volumes of data and increase logging overhead.

## 2. Distinguishing AOT logs from AOTMode states

On JDK 26, `AOTMode` has the values `auto`, `off`, `record`, `create`, and `on`:

| Mode | Role | Is the cache read when running the application? |
|---|---|---|
| `auto` | Default mode; selects automatically based on cache and supplied arguments | Yes if the cache is valid; otherwise, the JVM switches to running without a cache |
| `on` | Production run requiring cache loading | Yes; if unable to load, the JVM reports an error and exits |
| `off` | Disables AOT cache | No |
| `record` | Runs training workload to write AOT configuration data | Not a production mode loading a cache for speedup |
| `create` | Uses the training configuration file to create the cache | Writes the cache; does not run the application workload in assembly |

In `auto`, if `-XX:AOTCache=app.aot` is specified and the cache cannot be loaded, the JVM can still start the application without using the cache. Therefore, having no obvious error in logs or a successful process exit is insufficient to prove the cache was used.

In `on`, the cache is required to load. This is the right fail-fast check for staging/CI. Always specify `-XX:AOTCache=app.aot` explicitly; if the cache path is omitted, JDK 26 may try using the default CDS archive in the JDK installation, so the check no longer targets the application's `.aot` file.

## 3. Practical cache verification workflow

### Step 1: verify the cache file and runtime

Before reading logs, confirm the JVM is using the right JDK and the right cache file:

```bash
java -version
```

In PowerShell, you can inspect the file:

```powershell
Test-Path .\app.aot
Get-Item .\app.aot | Select-Object FullName, Length, LastWriteTime
```

If the file does not exist, is unreadable, or has zero length, fix the path/access permissions or regenerate the cache first. `Test-Path` returning `True` only confirms the file is present, not that its contents are valid.

### Step 2: run with auto and enable AOT logging

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot:file=aot.log:time,uptime,level,tags -jar app.jar
```

After the application starts, read `aot.log`. If the log reports a mismatch or inability to map shared spaces, resolve the cause before concluding the cache is effective. If no error messages appear, proceed to detailed inspection and fail-fast testing; do not treat the application running successfully as the sole proof.

### Step 3: inspect additional class-path information

When you need to observe which classes are loaded from the cache or investigate class-path differences, add the `class+path` tag:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot,class+path=info:file=aot-detail.log:time,uptime,level,tags -jar app.jar
```

`-Xlog:aot,class+path=info` is a useful configuration for tracking class content related to the cache. Class logs help identify the classpath/module path and the source of loaded classes; they are not a counter of total restored objects and do not directly measure startup reduction.

### Step 4: require cache loading with on

Once the configuration is ready, run the same application and cache in fail-fast mode:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=on -Xlog:aot:file=aot-check.log:time,uptime,level,tags -jar app.jar
```

If the cache is invalid or the runtime is incompatible, the JVM reports an error and exits instead of silently continuing without a cache. This is the clearest verification in a deployment workflow. Run it on staging/CI or in an image-verification step; do not use `on` by default in production if an operations platform adding a JVM option could prevent the application from starting.

### Step 5: return to auto in production

After verifying the cache with `on`, use `auto` when running in production:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot:file=aot-production.log:time,uptime,level,tags -jar app.jar
```

`auto` allows the application to keep running if the cache is missing or incompatible. Keep AOT logging at an appropriate level to detect when the cache gets skipped after a JDK, dependency, or deployment configuration update.

## 4. Reading common mismatch messages

The Oracle Java SE 26 launcher guide gives an example of a module mismatch between archive creation and runtime. Logs may contain lines like:

```text
[error][aot] Mismatched values for property jdk.module.addmods
[error][aot] runtime jdk.incubator.vector dump time jdk.jconsole
[error][aot] subgraph jdk.internal.module.ArchivedBootLayer cannot be used because full module graph is disabled
```

Meaning:

- `jdk.module.addmods` records modules added via `--add-modules` or implicitly added by a runtime option.
- `runtime ... dump time ...` indicates the runtime value differs from the cache-creation (`dump time`) value.
- `ArchivedBootLayer` is part of the archived module graph. When the full module graph cannot be used, optimizations relying on it are disabled.

For example, the cache was created with `--add-modules jdk.jconsole`, yet production runs with `--add-modules jdk.incubator.vector`. Because the two configurations differ, the archived module graph cannot be used as at training time. Align the module list between the two runs or regenerate the cache with the exact modules needed.

Not all mismatches have the same severity. Some differences disable only part of module optimization; if the cache contains AOT-linked classes and the full module graph can no longer be used, mapping shared spaces can fail altogether. Read the full log surrounding the first message rather than spotting a single `Mismatched values` line and assuming the entire cache was rejected.

### 4.1. Runtime options that implicitly add modules

Some options can change the module set without appearing directly as `--add-modules` in a script. For example, enabling Flight Recorder with `-XX:StartFlightRecording` may add module `jdk.jfr`; using the Vector API may add `jdk.incubator.vector`.

If training lacked a module while production implicitly adds that module, logs may report a `jdk.module.addmods` mismatch. When a runtime option is needed in production, include that same option in training and assembly, then regenerate the cache. Do not strip out a security or observability option merely to silence log errors if the application genuinely needs it.

### 4.2. Unable to map shared spaces message

A log may contain:

```text
[error][aot] AOT cache has aot-linked classes. It cannot be used when archived full module graph is not used.
[error][aot] Unable to map shared spaces
```

This is a more serious sign than an isolated module mismatch: the cache holds AOT-linked classes requiring the archived full module graph, yet runtime cannot use that graph and cannot map shared spaces. With `AOTMode=auto`, the application can continue running without benefiting from the cache; with `AOTMode=on`, the JVM stops when unable to load the cache.

Check module differences and options that alter the module graph, then regenerate the cache with the same runtime configuration. Do not try to fix it by guessing and adding a bunch of modules; synchronize only the modules the application actually needs.

## 5. Categories of reasons a cache is not used

| Category | Signs to look for | Resolution |
|---|---|---|
| Missing file or permissions | File does not exist, unreadable, archive open error | Check absolute/relative path, read permissions, size, and file integrity |
| Different JDK release | Cache was created with a different JDK than runtime | Regenerate the cache using the exact JDK release to be deployed |
| Different OS or CPU architecture | Cache was created on a different OS/architecture | Create a separate cache for each deployment platform |
| Different application or classpath | JARs changed, dependencies added/removed, module path or app content changed | Create the cache after dependencies are locked; release the cache with the exact matching application artifact |
| Different module graph | `jdk.module.addmods` or module properties differ between dump time and runtime | Synchronize module options across training, assembly, and production |
| Incompatible JVM option | AOT log reports a mismatch or unusable cache | Review JVM options, JVMTI agents, and instrumentation tools; determine which options are genuinely needed |
| Stale or corrupted cache | Cache is unreadable or does not match current application state | Regenerate the cache from the current build; do not reuse old artifacts |

The Oracle launcher guide states three fundamental cache constraints: application, JDK release, and OS and CPU architecture. OpenJDK's AOT documentation also recommends keeping training and production consistent, including JARs, classpath, and representative workloads. A cache created prior to a dependency update should not be used for a new build.

Certain module options such as `--upgrade-module-path`, `--patch-module`, and `--limit-modules` disable CDS. If an AOT cache was created with AOT class linking, changes that make the archived module graph unavailable can prevent the cache from loading. Use `-Xlog:aot` to verify the exact behavior on the running JDK.

## 6. Log levels and controlled log storage

`-Xlog` uses the standard unified logging syntax:

```text
-Xlog:<tag-selection>:<output>:<decorators>:<output-options>
```

Example writing AOT logs and rotating files as the log grows:

```bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot:file=aot.log:time,uptime,level,tags:filecount=5,filesize=10M -jar app.jar
```

`filecount=5` retains up to five rotated log files; `filesize=10M` sets a rotation threshold of roughly 10 MB. Actual sizes are not guaranteed to be strictly exact. When running in containers, place log files on a volume or log-collection path writable by the process.

To verify tags and syntax on the actual runtime:

```bash
java -Xlog:help
```

Do not leave `debug` or `trace` logs enabled continuously in production without assessing log volume and I/O cost. Enable verbose levels during a diagnostic window, reproduce the startup under investigation, save the logs, and return configuration to an appropriate level.

## 7. Combining logs with startup measurements

Logs answer the question of cache loadability; benchmarks answer whether the cache makes the application faster. The two do not replace each other.

A measurement plan should include three runs on the same machine under identical conditions:

1. **Baseline:** run the application without specifying an AOT cache or using `-XX:AOTMode=off`.
2. **Required cache:** run with `-XX:AOTMode=on` to confirm the cache loads and measure startup when the cache is required.
3. **Production mode:** run with `-XX:AOTMode=auto` to verify the real operational configuration.

Measure the time until the application is genuinely ready to accept requests, not just when the process appears. Repeat multiple times, separate cold starts from warm starts of the filesystem page cache, and compare medians and percentiles. Keep CPU quota, memory limit, JDK patch, OS, classpath, and workload constant.

If logs confirm the cache loaded yet startup did not improve, review training workload coverage, the type of cached artifacts, object materialization time, and I/O costs. A valid cache does not mean the training workload covered the critical execution paths properly.

## 8. Recommended operational workflow

- **In CI:** after creating the cache, run the application with `AOTMode=on` and `-Xlog:aot`; the build passes only when the cache loads on the exact target runtime image.
- **In staging:** enable `-Xlog:aot,class+path=info`, run smoke tests, and inspect mismatch logs before release.
- **In production:** use `AOTMode=auto`; keep AOT logging at a level sufficient to detect skipped caches while collecting startup metrics.
- **When updating dependencies or the JDK:** build a new cache alongside the new artifact; do not reuse caches from previous builds.
- **When changing OS/CPU:** build a dedicated cache for the new platform and verify with `on` before deploying.
- **When enabling additional agents or modules:** include required options in training/assembly and regenerate the cache; use logs to confirm no module graph mismatch occurs.
- **When investigating incidents:** capture the exact command line, `java -version`, cache path, `aot.log`, and classpath/module path details for accurate reproduction.

## 9. Distinguishing usage status from a good cache state

| Observation | What can be concluded? | What cannot yet be concluded? |
|---|---|---|
| `.aot` file exists | The file is present on the filesystem | That the cache is valid or was loaded by the JVM |
| Application starts successfully in `auto` | The application runs | That the cache was used; the JVM may have fallen back |
| `-Xlog:aot` shows no errors | No AOT errors logged at enabled levels/tags | That all objects/classes in the cache were used |
| `-Xlog:aot,class+path=info` shows cache-related classes | Additional evidence about class loading and the cache | Number of restored objects or actual speedup |
| `AOTMode=on` runs successfully with specified cache | The JVM satisfied the cache-loading requirement in the test run | That the training workload adequately optimized business paths |
| Startup benchmark beats baseline | The cache is beneficial on the measured workload and environment | That every production environment will see the exact same gain |

`-Xlog:aot` is a compatibility diagnostic tool, not a performance dashboard. Use `AOTMode=on` to test loadability, class-path logs to further understand class loading, and benchmarks to measure actual benefit.

## 10. JDK version notes

The commands in this article target **JDK 26**. In JDK 26, the fail-fast mode is named `-XX:AOTMode=on`; `auto` is the default mode and can fall back if the cache fails to load. Options, log messages, and AOT behavior may change in later JDKs. Do not copy commands verbatim or infer behavior from documentation of a newer JDK without checking `java --help` and the launcher guide of the running release.

JEP 516 brings AOT object caching to a GC-agnostic format in JDK 26, allowing object cache optimizations to work with garbage collectors like ZGC. However, AOT cache compatibility remains tied to the application, JDK release, OS, and CPU architecture; "any GC" does not mean one cache file works for every application, every JDK, or every platform.

## References

- [Java SE 26 `java` Launcher: Ahead-of-Time Cache and `-Xlog:aot`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java SE 26 `java` Launcher: Unified Logging Framework](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [Inside Java: Run Into the New Year with Java's Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/)
- [Quarkus: Ahead-of-time (AOT) caching – diagnostics with `-Xlog:aot`](https://quarkus.io/guides/aot/)
