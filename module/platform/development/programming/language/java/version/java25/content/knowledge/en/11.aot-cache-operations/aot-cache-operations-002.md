# Creating a Cache in the Build Pipeline and Tying It to the Exact Application Version

> **Chapter:** AOT Operations  
> **Version:** JDK 25 / HotSpot.  
> **Objective:** Create an Ahead-of-Time (AOT) cache from a representative workload, package the cache with the exact application build, use the cache at production startup, and regenerate it when the compatible environment changes.

## 1. The Problem: A Good Cache Attached to the Wrong Application

A Java service running in a container has a long startup time because it must load many classes, parse class structures, and link components before handling requests. The operations team wants to leverage the AOT cache to reduce startup and warm-up times.

If the pipeline creates the cache from one build while production deploys a different build, the JVM may be unable to use the cache. Similar situations occur when:

- The cache is created with a different JDK build than the one running in production.
- The cache is created on Linux x86-64 but deployed to Linux ARM64.
- JARs or the classpath/module-path change after training.
- The runtime adds incompatible options or instrumentation tools.
- The training workload does not represent the real execution paths of the application.

The AOT cache is **an optimization tied to a specific application and environment**. It is not a generic cache file for all Java applications, does not replace the JAR, and does not allow bytecode to run without a JVM.

After this lesson, you will be able to:

1. Distinguish between training, assembly, and production.
2. Create a cache using the short flow with `-XX:AOTCacheOutput`.
3. Create `.aotconfig` and `.aot` separately in a multi-step pipeline.
4. Run a representative training workload.
5. Tie the cache to the exact artifact, JDK release, OS, and CPU architecture.
6. Choose `AOTMode=auto` in production to have a fallback path.
7. Use `-Xlog:aot` to verify whether the cache is loaded or ignored.
8. Measure before/after effectiveness using the same environment and workload.

## 2. What Is the AOT Cache and How Does It Help?

An AOT cache is a container holding optimization artifacts prepared before the application runs. In JDK 25, the launcher documentation describes the cache as currently containing **Java classes and heap objects**. The cache helps the JVM reduce part of the startup and warm-up work; it does not turn the application into a native executable.

The AOT cache was introduced in JDK 24 via JEP 483 (Ahead-of-Time Class Loading and Linking). Java 25 adds JEP 514 (Ahead-of-Time Command-Line Ergonomics), simplifying the commands to create and use the cache for common cases.

~~~mermaid
flowchart LR
    A["Application artifact\nJAR / classpath / module path"] --> B["Training\nrun representative workload"]
    B --> C["AOT configuration\n.aotconfig"]
    C --> D["Assembly\nJVM creates cache"]
    D --> E["AOT cache\n.aot"]
    E --> F["Production JVM\nloads compatible cache"]
    A --> F
~~~

Expected benefits:

- Reduced class loading and linking time in some applications.
- Reduced repetitive work during the startup phase.
- Improved warm-up by reusing pre-prepared optimizations.
- Potential reduction in startup latency in scale-out environments where many instances are launched simultaneously.

The AOT cache **does not guarantee** every application will be faster in every environment. Effectiveness depends on application structure, number of classes used, training workload, JVM options, hardware, and measurement methodology.

### Do not confuse with other concepts

| Concept | Role |
|---|---|
| HotSpot AOT cache | Caches optimization artifacts such as classes and heap objects for the JVM to use when running the application |
| CDS (Class Data Sharing) | Class data sharing mechanism; the AOT cache extends this optimization approach |
| JIT compilation | Dynamic compilation while the application runs, based on runtime behavior |
| GraalVM Native Image | Creates a native executable via a separate build process; not a HotSpot `.aot` file |
| JEP 515 — AOT Method Profiling | Improves startup by making method-execution profiles from a previous run available when the JVM starts; this is an AOT-related enhancement, though it should not be equated with the `.aot` packaging process in this lesson |

## 3. Three Phases in the Cache Lifecycle

| Phase | What does the JVM do? | Input | Output |
|---|---|---|---|
| **Training / Record** | Runs the application and collects optimization information from the workload | JAR/module/classpath and representative workload | `.aotconfig` or cache recording data |
| **Assembly / Create** | Reads training information and creates the AOT cache | `.aotconfig` and the corresponding application | `.aot` |
| **Production** | Runs the application and loads a compatible cache | JAR and matching `.aot` | Application running with AOT optimizations |

~~~mermaid
flowchart TD
    A["Build application"] --> B["Training on exact artifact"]
    B --> C{"Training data available?"}
    C -->|No| B
    C -->|Yes| D["Assembly creates .aot"]
    D --> E{"Cache compatible with production?"}
    E -->|Yes| F["Load cache and run"]
    E -->|No, auto| G["Skip cache, run normally"]
    E -->|No, on| H["Fail fast to investigate"]
~~~

**Training is not a random benchmark.** The JVM needs to see the real execution paths that the application typically performs: framework initialization, component registration, configuration loading, connecting required adapters, and processing representative requests. If you merely start the application and exit immediately, the cache may not reflect important classes and paths.

Training should not create real production data or send messages to external systems. Use a test/staging environment with synthetic, sandboxed, or sanitized data.

## 4. Compatibility Conditions: Which Specific Combination Does a Cache Belong To?

According to the JDK 25 `java` documentation, an AOT cache is tied to the combination of:

1. **Application:** identified through the launch mechanism such as `-classpath`, `-jar`, or `--module-path`.
2. **JDK release:** the cache must match the JDK version that created it.
3. **OS and CPU architecture:** for example, Linux x86-64, Linux AArch64, Windows x64.

If any of these factors change, the cache must be recreated. Additionally, certain JVM options can render a cache incompatible; JEP 483 documentation outlines cases related to changes in class loading and instrumentation.

### Rule for tying the cache to a build

Do not use generic cache filenames such as:

~~~text
app.aot
~~~

In multi-branch or multi-architecture pipelines, store the cache according to the build and environment fingerprint, for example:

~~~text
artifacts/
└── aot/
    └── order-service/
        └── 2.7.4/
            └── jdk-25.0.x-linux-x86_64/
                ├── app.aotconfig
                └── app.aot
~~~

The naming above is an organizational convention chosen by the team, not a mandatory JVM format. You can add the JAR hash, commit SHA, dependency lock, or build ID to avoid mixing up caches between two artifacts sharing the same version.

**Do not reuse a cache** simply because the JAR name or displayed version looks identical. If the JAR bytes, classpath/module-path, JDK release, OS, or architecture change, re-evaluate and typically re-run training/assembly.

## 5. Simple Approach: Creating a Cache with AOTCacheOutput

With JDK 25, the shortest approach is to run the application with `-XX:AOTCacheOutput`:

~~~bash
java -XX:AOTCacheOutput=build/aot/app.aot -jar build/libs/order-service.jar
~~~

When `AOTMode` is not specified, the JVM uses `auto` mode. If `AOTCacheOutput` is present, this mode automatically switches to `record` for training. Once training finishes, the JVM launches a second JVM to perform assembly and writes the cache to the specified file.

Simple workflow:

1. Build the exact JAR that will go to production.
2. Run the command above in the training environment.
3. Send a representative workload to the application.
4. Terminate the training process appropriately; for a long-running service, you can explicitly end recording using `jcmd` as shown in section 7.
5. Verify the `.aot` file is created.
6. Package the `.aot` file with the exact JAR and target runtime.

If the training process terminates naturally, the JVM can automatically complete recording and assembly. For a continuously running service, do not wait for it to exit on its own; use controlled recording termination.

### Creating a cache from a bounded-duration workload

Example for a short-lived application or a self-terminating training scenario:

~~~bash
mkdir -p build/aot

java -XX:AOTCacheOutput=build/aot/order-service.aot \
     -jar build/libs/order-service.jar \
     --spring.profiles.active=aot-training
~~~

`aot-training` is simply an example Spring Boot application profile name. This profile should be built by the team to exercise representative business flows, use sandboxed dependencies, and avoid sending side effects to production.

If the application is an HTTP server, a mechanism to drive the workload and clearly terminate training is needed. The next section presents separating `.aotconfig` and `.aot` for easier pipeline control.

## 6. Multi-Step Pipeline: record, create, production

Separating the three phases is appropriate when CI/CD needs to store training data and the cache separately, validate each step, or run training on a long-lived service.

Assume the built artifact is:

~~~text
build/libs/order-service.jar
~~~

Create the output directory:

~~~bash
mkdir -p build/aot
~~~

### 6.1. Training: creating the AOT configuration

Launch the JVM in `record` mode:

~~~bash
java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/aot/order-service.aotconfig \
  -jar build/libs/order-service.jar \
  --spring.profiles.active=aot-training
~~~

In this mode, the JVM collects training information and writes it to `.aotconfig`. The application actually runs, so send a representative workload while the process is active.

For a long-running service, obtain the PID via `jcmd -l`, then end the recording:

~~~bash
jcmd -l
jcmd <PID> AOT.end_recording
~~~

Replace `<PID>` with the actual process ID. The `AOT.end_recording` command stops the active AOT recording and writes the result to the file specified by `AOTConfiguration` and/or `AOTCacheOutput`. If not using `jcmd`, terminate the training process via a controlled shutdown procedure; the JVM also writes the data when the process exits.

### 6.2. Assembly: creating the .aot file

Use the exact application artifact and collected configuration:

~~~bash
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/aot/order-service.aotconfig \
  -XX:AOTCache=build/aot/order-service.aot \
  -jar build/libs/order-service.jar
~~~

In `create`, the JVM reads the training data and creates the cache. **The application is not executed during the assembly phase**; the command still needs the application information to determine which app the cache belongs to.

In JDK 25, `-XX:AOTCache` serves as the output path in `create` mode; in production, this same option specifies the cache path to load. Do not infer behavior solely from the option name while ignoring `AOTMode`.

### 6.3. Production: loading the cache

Run the exact JAR and generated cache:

~~~bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=build/aot/order-service.aot \
  -jar build/libs/order-service.jar
~~~

In `auto` mode, if the cache is compatible, the JVM uses the cache. If the cache cannot be loaded, the application continues running without the cache. This is the right choice for production when application availability is more important than strictly enforcing cache loading.

### 6.4. Strict check in CI

To verify whether the cache is truly compatible, use `on` mode in a validation step:

~~~bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=build/aot/order-service.aot \
  -jar build/libs/order-service.jar \
  --smoke-test
~~~

In JDK 25, `on` is the fail-fast mode: if the cache cannot be loaded, the JVM reports an error and exits. Use it in CI or compatibility testing environments; do not make a mutable cache the sole mandatory condition for production startup by default.

## 7. Choosing Between AOTCacheOutput and AOTConfiguration

| Creation approach | Primary flags | When suitable |
|---|---|---|
| Convenient single step | `-XX:AOTCacheOutput=app.aot` | Self-terminating training where you want the JVM to run assembly automatically |
| Separate record and create | `-XX:AOTConfiguration=app.aotconfig` then `AOTMode=create` | Long-lived services, CI needing to inspect and store each artifact separately |
| Record with both config and cache output | `-XX:AOTConfiguration=app.aotconfig -XX:AOTCacheOutput=app.aot` | Wanting to keep training data for auditing/recreation while automatically creating the cache when recording ends |

Option constraints:

- `-XX:AOTCache` and `-XX:AOTCacheOutput` cannot be used together in the same command.
- `-XX:AOTConfiguration` is the training configuration file; the standard extension is `.aotconfig`.
- `-XX:AOTCache` / `-XX:AOTCacheOutput` is the cache path; the standard extension is `.aot`.
- `AOTMode=record` requires at least one of `AOTConfiguration` or `AOTCacheOutput`.
- `AOTMode=create` requires `AOTConfiguration`; the cache output can be specified with `AOTCache`.
- If using `AOTMode=auto` with `AOTConfiguration`, `AOTCacheOutput` must be provided so the JVM knows where the cache will be created.

### JDK_AOT_VM_OPTIONS

When `record` with `AOTCacheOutput` automatically launches a second JVM for assembly, additional JVM options can be passed to that second process via the `JDK_AOT_VM_OPTIONS` environment variable. Its formatting syntax is the same as `JAVA_TOOL_OPTIONS`.

Only add options when genuinely needed to align the assembly process environment; before using it in a pipeline, check the launcher documentation for the exact JDK version and ensure training-specific options are not accidentally passed to assembly.

## 8. Designing a Representative Training Workload

A cache is only useful when the collected data reflects the application's critical execution paths. A good training workload should be designed as part of the pipeline, not an ad-hoc manual action.

### Example workload for a Spring Boot service

| Flow group | Training actions | Purpose |
|---|---|---|
| Startup | Context initialization, component scan, configuration, serializers | Load the application's foundational classes |
| Authentication | Simulated login, sandbox token validation | Cover security code and mappings |
| Read path | Listing reads, detail queries, pagination | Cover repositories, mappers, DTOs |
| Write path | Creating/updating simulated data | Cover validation, transactions, events |
| Integration | Calling stub/mock servers for external dependencies | Cover clients and adapters |
| Error path | Invalid input requests, simulated timeouts | Cover important error branches |

There is no need to run the entire test suite during training. Choose a stable workload with controlled duration and reproducibility. Write operations should use a test database, disposable schema, or rolled-back transactions in a testing system.

### Coverage matters more than request volume

Sending a million requests only to the health endpoint does not guarantee a good cache for payment business logic. Conversely, a short workload suite that traverses startup, read/write, and critical integration flows can be much more helpful.

Store the workload configuration alongside the application version so it can be reproduced when:

- New dependencies are added.
- Frameworks or serializers change.
- Business modules are added.
- Initialization paths are refactored.
- JVM options affecting compatibility change.

### Avoid leaking training state into production

Do not allow the training profile to be activated automatically in production. In particular, do not run operations such as creating real accounts, sending real emails, processing real payments, or publishing real messages just to warm up the cache.

Training is a purposeful environment; it is not a production replica in terms of data and access privileges.

## 9. Packaging the Cache with the Application Artifact

An `.aot` cache must be distributed alongside the exact application build from which it was created. A straightforward approach is storing the JAR and cache in the same release directory:

~~~text
release/
└── order-service/
    ├── app/
    │   └── order-service.jar
    ├── aot/
    │   ├── order-service.aotconfig
    │   └── order-service.aot
    └── manifest/
        └── aot-build-info.txt
~~~

Example manifest contents:

~~~text
application=order-service
application-version=2.7.4
artifact-sha256=<sha256-of-jar>
jdk-vendor=Eclipse Temurin
jdk-release=25.0.x
os=linux
architecture=x86_64
training-profile=aot-training
training-workload=checkout-readwrite-v3
cache-file=order-service.aot
~~~

This is metadata written by the pipeline itself, not a manifest format required by the JVM. The goal is to support traceability and cache regeneration decisions.

### Recommended pipeline

~~~mermaid
flowchart TD
    A["Compile / package JAR"] --> B["Compute fingerprint: artifact + JDK + OS/CPU"]
    B --> C["Run training workload"]
    C --> D["Create .aotconfig"]
    D --> E["Assembly creates .aot"]
    E --> F["Smoke test with AOTMode=on"]
    F --> G{"Cache loaded successfully?"}
    G -->|No| H["Mark build failed / investigate"]
    G -->|Yes| I["Package JAR + cache + manifest"]
    I --> J["Publish together with release"]
    J --> K["Production uses AOTMode=auto"]
~~~

A build should create a cache once per target combination. If deploying to multiple architectures, create separate caches for each respective architecture and environment.

## 10. Managing Compatibility When Upgrading the Application or JDK

The cache must be regenerated whenever any of the identifying components change.

| Change | Recreate cache? | Reason |
|---|---|---|
| Application JAR bytes change | Yes | Application artifact changed |
| Dependencies or classpath change | Yes | Class set and application structure changed |
| Module path changes | Yes | Module graph/application inputs changed |
| JDK patch/release changes | Yes | Cache is tied to a specific JDK release |
| Switching from Linux x86-64 to ARM64 | Yes | Different CPU architecture |
| Switching from Linux to Windows | Yes | Different OS |
| JVM options change | Must check compatibility; may need to recreate | Some options are incompatible with the cache |
| Only business environment variables change | Not necessarily | Provided they do not change application identity or compatibility options |
| Only runtime data changes | Not necessarily | The cache is not a snapshot of business data |

**Do not reuse a cache across a JDK upgrade just because both share major version 25.** JDK 25 documentation defines the cache as tied to the JDK release; recreate the cache when the production JDK runtime changes.

### Cache key rule in CI

An internal cache key can be constructed from:

~~~text
aot-cache-key =
  application-artifact-hash
  + jdk-vendor-and-release
  + operating-system
  + cpu-architecture
  + launch-configuration-version
~~~

Hashes of runtime options and dependency locks can be added to reduce the risk of picking the wrong cache. This is a pipeline management policy, not a mandatory HotSpot formula.

### Release rollback

When rolling back, restore **the JAR and cache pair from the same release**. Do not pair an old release's JAR with a new release's cache or vice versa.

If no cache is available, production can run using `AOTMode=auto` without a cache. This keeps the application able to start while the pipeline regenerates the version-matched cache.

## 11. Production Modes: auto, on, and off

| Mode | Behavior | When to use |
|---|---|---|
| `auto` | Decides automatically to use the cache if possible; otherwise continues running normally | Recommended for production |
| `on` | Requires the cache to load; JVM exits on failure | Compatibility checks / fail-fast |
| `off` | Does not use the AOT cache | Baseline comparison or disabling cache during investigation |
| `record` | Runs training and records data | Training pipeline |
| `create` | Assembly creates cache from config | Assembly pipeline |

### Recommended production command

~~~bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=/opt/order-service/aot/order-service.aot \
  -jar /opt/order-service/app/order-service.jar
~~~

In `auto`, if the cache does not exist, cannot be read, or is incompatible, the JVM continues running without the cache. This turns the cache into an optional optimization rather than a single point of failure for the application.

### When to use on?

~~~bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=/opt/order-service/aot/order-service.aot \
  -jar /opt/order-service/app/order-service.jar
~~~

Use `on` in CI or pre-release testing to verify the cache can be loaded. Do not use it unconditionally in production if the runtime can receive JVM options from agents, monitoring, or deployment platforms outside the pipeline's control.

### When to use off?

~~~bash
java -XX:AOTMode=off -jar order-service.jar
~~~

Use `off` to establish a non-AOT baseline or temporarily exclude the cache when diagnosing an issue. When comparing performance, keep other factors such as JDK, JVM options, CPU/memory resources, and workload identical.

## 12. Verifying Cache Usage and Diagnosing Errors

### 12.1. Enable AOT logging

Add unified logging:

~~~bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=build/aot/order-service.aot \
  -Xlog:aot \
  -jar build/libs/order-service.jar
~~~

`-Xlog:aot` helps observe the cache loading process and the reason a cache is ignored. Read logs from the exact production/test process; do not rely solely on whether the `.aot` file exists on the filesystem.

### 12.2. Check files and metadata

Before starting, verify:

~~~bash
ls -lh build/aot/order-service.aot
ls -lh build/aot/order-service.aotconfig
sha256sum build/libs/order-service.jar
java --version
~~~

On Windows PowerShell:

~~~powershell
Get-Item .\build\aot\order-service.aot
Get-FileHash -Algorithm SHA256 .\build\libs\order-service.jar
java --version
~~~

Cross-check the JAR checksum, JDK release, and OS/CPU against the training manifest. Do not treat a non-zero file size as proof of cache compatibility.

### 12.3. Using jcmd

JDK 25 provides the `AOT.end_recording` command:

~~~bash
jcmd -l
jcmd <PID> AOT.end_recording
~~~

This command ends an ongoing AOT training run and writes data to the files specified by `AOTConfiguration` and/or `AOTCacheOutput`. It is useful when the training process is a continuously running server and recording needs to stop without modifying application code.

### 12.4. Troubleshooting table

| Symptom | Possible cause | Resolution |
|---|---|---|
| `AOT cache file does not exist` | Wrong path or pipeline failed to upload cache | Check artifact path, read permissions, and publish step |
| Cache not loaded, yet app still runs | `AOTMode=auto` fallback or incompatible cache | Read `-Xlog:aot`, check manifest |
| `AOTMode=on` causes JVM exit | Cache cannot be loaded or incompatible JVM options | Use logs to identify the cause; recreate cache |
| Cache created, yet startup does not improve | Unrepresentative training workload or app is not class-loading bound | Re-measure startup/warm-up, improve workload |
| Cache works on build machine, not in production | Different JDK, OS/CPU, app artifact, or options | Create cache in the exact target environment |
| Cache stops working after changing dependencies | Classpath/application identity changed | Rebuild and retrain from the new artifact |
| Training server does not exit | Long-running service so recording has not ended | Use `jcmd <PID> AOT.end_recording` or a controlled shutdown procedure |
| Assembly fails due to missing config | Wrong path or incomplete recording | Check `.aotconfig` and training logs |
| Cache fails to load with agent/monitoring | JVMTI class-file load hook or diagnostic option may be incompatible | Test without agent to isolate; evaluate production options |
| Module graph differs between training and production | Different module options/classpath | Align `--module-path`, `--add-modules`, and launch options |

Some options such as `--upgrade-module-path`, `--patch-module`, or `--limit-modules` can disable CDS. When using these options, read the AOT/CDS logs rather than assuming the cache is always used.

## 13. Measuring Before and After Cache Usage

The AOT cache is a performance optimization, so the pipeline should gather metrics to decide whether to retain the cache.

### Metrics to track

| Metric | Meaning |
|---|---|
| Process startup time | Time from JVM launch until the application reaches ready state |
| Time to first request | Time until the first request completes successfully |
| Warm-up latency | Request latency during the initial phase |
| CPU during startup | CPU cost during loading, initialization, and linking |
| Memory footprint | Memory level after the application stabilizes |
| Cache load success rate | Percentage of runs that load the AOT cache |
| Cache generation duration | Training/assembly duration in the pipeline |

### Benchmarking procedure

1. Choose a fixed JAR and workload.
2. Run baseline with `-XX:AOTMode=off`.
3. Run with `-XX:AOTMode=auto` and a compatible cache.
4. Repeat an adequate number of times in the same environment.
5. Compare median and percentiles of startup/first-request while monitoring CPU/memory.
6. Ensure data, container state, JVM options, and measurement method are identical.
7. Only promote the cache to production when the practical benefit is significant and the cache load rate is stable.

Example results table for the team to populate:

| Test variant | AOT mode | Startup median | First request p95 | CPU startup | Cache load |
|---|---|---:|---:|---:|---|
| Baseline | `off` | — | — | — | No |
| Cached | `auto` | — | — | — | Success |
| Cached with test mismatch | `auto` | — | — | — | Fallback |

Do not compare a single run. A cache may help startup without improving throughput for CPU-bound workloads; nor does it replace optimizing databases, networking, or algorithms.

## 14. AOT Cache and AOT Method Profiling in Java 25

Java 25 has two related AOT enhancements that must be distinguished:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** simplifies the commands to record/create/use the AOT cache. This is the main subject of this lesson.
- **JEP 515 — Ahead-of-Time Method Profiling:** makes method-execution profiles from a previous run available when the HotSpot JVM starts, allowing the JIT to begin optimizing earlier rather than waiting to collect profiles during the current run.

JEP 515 is an enhancement regarding method profiles; one should not infer that all profile contents are written to `.aot` via the same mechanism or that the cache creation commands in this lesson control all aspects of method profiling.

JDK 25 launcher documentation describes the AOT cache as currently storing Java classes and heap objects. When managing caches, rely on the contract published in the JDK 25 documentation rather than assumptions about artifact types that may appear in future JDK releases.

## 15. Pipeline Acceptance Checklist

### Build and training

- [ ] Training JDK is the exact production target JDK release.
- [ ] JAR is built once and that same artifact is used in training, assembly, and production.
- [ ] Workload represents startup, read/write, and critical integration flows.
- [ ] Training runs in a sandboxed data environment without creating production side effects.
- [ ] `.aotconfig` is completely written before assembly.

### Assembly and verification

- [ ] `.aot` is created successfully.
- [ ] Assembly uses the exact JAR, classpath/module-path, JDK, and target OS/CPU.
- [ ] Smoke test with `AOTMode=on` loads the cache.
- [ ] AOT logs do not show the cache being unexpectedly ignored.
- [ ] `off` and `auto` benchmarks are executed under identical conditions.

### Packaging and production

- [ ] JAR, `.aot`, and manifest belong to the same release.
- [ ] Cache key reflects application artifact, JDK release, OS/CPU, and launch configuration.
- [ ] Cache is regenerated when an identifying component changes.
- [ ] Production uses `AOTMode=auto` for fallback capability.
- [ ] A synchronized JAR/cache rollback plan exists.
- [ ] Cache load rate and startup performance are monitored after deployment.

### Hands-on exercise

An `order-service` service has JAR 2.7.4, running JDK 25 on Linux x86-64. Design a pipeline to:

1. Create `order-service.aotconfig` using a training workload.
2. Use assembly to create `order-service.aot`.
3. Verify the cache with `AOTMode=on`.
4. Package the cache and JAR into the same release.
5. Configure production to run with `AOTMode=auto`.
6. Explain what must be done when upgrading a JDK patch, changing dependencies, or moving to ARM64.

**Self-check questions:**

1. Why should a cache created on a developer machine not be promoted to production by default?
2. When should `AOTCacheOutput` be used instead of separating `AOTConfiguration` and `AOTCache`?
3. Why does training require a representative workload?
4. How do `AOTMode=auto` and `AOTMode=on` differ when a cache is incompatible?
5. How does JEP 514 differ from JEP 515?
6. Why must a rollback restore the exact JAR and cache pair?

## 16. Official References

- [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): foundation of AOT cache, training, consistency, and compatibility limits.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifying the AOT cache creation and usage workflow in JDK 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): improving startup with method-execution profiles available from a previous run.
- [Oracle JDK 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): descriptions of `AOTMode`, `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, compatibility, and logging.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): the `AOT.end_recording` command to finish training.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): overview of AOT improvements in JDK 25.
- [Oracle JDK 25 — HotSpotAOTCacheMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): managing AOT recording termination via JMX.

> **Remember:** Create an AOT cache in three steps: **training → assembly → production**. Tie the cache to the exact JAR, JDK release, OS, and CPU; validate with `AOTMode=on` in CI, while production prefers `AOTMode=auto` so the application continues running if the cache is incompatible.
