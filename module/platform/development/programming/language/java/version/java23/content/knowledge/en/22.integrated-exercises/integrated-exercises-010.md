# Evaluating ZGC, Clean Builds, and Version-Matrix Acceptance

> Capstone updated 29-11-2026, using Oracle JDK 27 as the target JDK. JDK 27 is GA; record the exact vendor, version, and build of the JDK being run. G1 remains HotSpot's default garbage collector. To use ZGC, select it explicitly with **-XX:+UseZGC**. Since JDK 24, ZGC operates solely in generational mode; do not use the removed flag **-XX:+ZGenerational**.

This exercise simulates upgrading a Java application to JDK 27 and evaluating a switch from G1 to Generational ZGC. You will produce a clean build, verify API and class-file targets, check preview/incubator dependencies, confirm runtime flags, run a regression suite, measure latency/throughput, collect GC logs and JFR, and make an evidence-based go/no-go decision.

Never conclude an upgrade succeeded merely because the build is green or the JVM starts. The artifact must match the target release, the runtime must use the approved JDK and flags, the regression suite must pass, and representative workloads must meet SLOs within CPU and memory budgets.

## 1. Learning Outcomes

After this exercise, you will be able to:

- Verify that compiler, build tool, test runtime, and production runtime use the right JDK.
- Create a clean, reproducible build using the Maven Wrapper or Gradle Wrapper.
- Use **--release** to enforce source rules, permitted APIs, and class-file targets.
- Detect class files using preview features or depending on incubator modules.
- Check dependencies against JDK internal APIs and improperly packaged modules.
- Verify the active garbage collector using runtime flags and GC logs.
- Compare baseline, JDK 27 + G1, and JDK 27 + ZGC on the same workload.
- Collect JFR and diagnostic data without skewing primary benchmarks.
- Document provenance across source, build, artifact, JDK, and runtime.
- Apply go/no-go criteria, canary rollout, and executable rollback plans.

## 2. Scenario and Version Matrix

Suppose a service currently runs on an older JDK with G1 and needs to upgrade to JDK 27. After upgrading the JDK, operations wants to know whether Generational ZGC improves tail latency enough to justify any CPU or throughput trade-off.

Run three configurations to isolate the impact of the JDK upgrade from the collector change:

| Run | Artifact | Runtime | Collector | Purpose |
| --- | --- | --- | --- | --- |
| A — Baseline | Current production artifact | Current production JDK | Current collector | Capture pre-upgrade behavior |
| B — JDK candidate | Clean build on JDK 27 | JDK 27 | G1 | Measure JDK upgrade impact while keeping the collector |
| C — ZGC candidate | Same artifact as Run B | JDK 27 | Generational ZGC | Measure collector switch impact |

If Run A cannot be executed, document that limitation explicitly and use the latest production metrics as the baseline. Never compare two runs with different workloads, CPU quotas, memory limits, datasets, or application configs and attribute the entire difference to GC.

### Locking the Artifact's Target Release

In this example, the application must still support Java 23, so we build on JDK 27 with release target 23. If the product supports only JDK 27 and later, change the target to 27. Derive this value from your product's runtime support policy:

- JDK running the compiler/build tool: 27.
- Minimum release the artifact must run on: 23 in this example.
- Runtime JDK used to qualify the candidate: 27.

**--release 23** does not convert all dependencies into Java 23 bytecode. It constrains only the source/API and class files produced by that compilation step. Dependency JARs, generated classes, plugins, and agents must still be checked separately.

## 3. Verifying JDK and Build Tool Before Building

Open PowerShell at the repository root. Point JAVA_HOME to the approved JDK 27 installation; replace the example path with the actual installation location:

~~~powershell
$env:JAVA_HOME = 'C:\Java\jdk-27'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
where.exe java
where.exe javac
~~~

Expected results:

- **java -version** reports Java 27 and the expected vendor/build.
- **javac -version** reports the same major release 27.
- The first paths printed by **where.exe java** and **where.exe javac** reside under the chosen JAVA_HOME.

If the application uses the Maven Wrapper:

~~~powershell
.\mvnw.cmd -version
~~~

If using the Gradle Wrapper:

~~~powershell
.\gradlew.bat --version
~~~

The build tool's JVM output must confirm JDK 27. Having **java -version** look right while Maven or Gradle runs on a different JDK is still a configuration error. With Gradle, distinguish the JVM running the Gradle daemon, the Java toolchain used for compilation, and the Java launcher used for running tests.

Record the environment details:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.vendor|java.version|os.arch|file.encoding|user.timezone'
~~~

Save the vendor, full version/build, java.home, architecture, encoding, and timezone in the report. JDK 27 has multiple update builds; do not record only "Java 27".

## 4. Configuring Release/API Target and Running a Clean Build

### Maven

In a Maven project, declare the release target explicitly in properties:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

With JDK 27, run clean verify:

~~~powershell
.\mvnw.cmd -B -ntp clean verify
~~~

To test another target without editing the POM, pass the corresponding property:

~~~powershell
.\mvnw.cmd -B -ntp clean verify -Dmaven.compiler.release=27
~~~

Use target 27 only if the product's minimum supported runtime is genuinely JDK 27. Never raise the release target merely to make a build pass; doing so can prevent the artifact from running on older supported JDKs.

### Gradle

With Gradle, pin the toolchain for compiling/testing and release for bytecode:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
}
~~~

Then run:

~~~powershell
.\gradlew.bat clean check --no-build-cache
~~~

**clean** removes stale build outputs; **--no-build-cache** avoids reusing cached task results. Dependencies must still be version-pinned and managed via lockfiles or the project's dependency management mechanism.

### Meaning of --release

**javac --release N** combines three things:

1. Checks source against language rules of release N.
2. Restricts compiled code to public Java SE/JDK APIs exposed in release N.
3. Emits class files targeting release N.

Do not combine **--release** with **--source** or **--target**; these options are mutually exclusive. Setting **-source** and **-target** alone does not restrict calling newer APIs. On modern JDKs, **--release** is the right option for enforcing target APIs.

**Expected result:** clean build finishes, tests pass, and no source accidentally calls APIs newer than the target release. If compilation fails because an API does not exist in release 23, decide whether to raise the minimum runtime or replace the API; do not silence the error by removing **--release**.

## 5. Checking Preview Features and Incubator Modules

Preview and incubator features follow a different lifecycle from stable Java SE APIs. Before sign-off, inspect compiler settings, runtime flags, dependencies, and class files.

### Preview Features

Unless intentionally using preview features, builds and runtimes must not enable **--enable-preview**. Search build files for flags:

~~~powershell
rg -n --glob "*.xml" --glob "*.gradle" --glob "*.gradle.kts" --glob "*.properties" "enable-preview|jdk.incubator|--add-modules" .
~~~

If no matches are found, ripgrep exits with code 1; this is normal for a project that does not declare those options. If matches appear, identify which module/source set needs them and who approved them. JDK 27 preview features can only be compiled with **--enable-preview --release 27** and run on that exact JDK 27 with **--enable-preview**. You cannot use a JDK 27 preview feature and treat the artifact as a portable binary for JDK 23, 25, or 26.

Class files using preview features have minor version **65535**. On JDK 27, major version is **71**; a preview class file has version **71.65535**. For an artifact targeting Java 23, regular class files have major version **67** and minor version **0**.

Inspect the application's main class:

~~~powershell
javap -verbose -classpath target\classes com.example.Main |
    Select-String 'minor version|major version'
~~~

Replace **com.example.Main** with your actual class name. With Gradle, compiled classes usually reside under **build\classes\java\main**.

If the artifact is a JAR, extract it into a separate inspection directory and check key classes, especially classes generated by plugins, enhancers, proxy generators, or annotation processors. A single preview class buried inside a dependency can cause older runtimes to refuse loading it.

### Incubator Modules

On JDK 27, the Vector API remains an incubator API. If the application intentionally uses module **jdk.incubator.vector**, compilation and runtime must configure the corresponding module, e.g., **--add-modules jdk.incubator.vector**. Incubator APIs can change between JDKs; recompile and retest on the target JDK and do not treat them as stable Java SE contracts.

Check module dependencies:

~~~powershell
jdeps --print-module-deps target\app.jar
~~~

If the output contains a **jdk.incubator.*** module, document the module name, the JDK release providing it, and required runtime flags. If the product does not intend to use incubator APIs, any appearance of an incubator module must be investigated before approving go.

### Checking JDK Internal APIs and Missing Dependencies

~~~powershell
jdeps --jdk-internals --recursive target\app.jar
jdeps --missing-deps target\app.jar
~~~

Expected results:

- No unapproved dependencies on JDK internal APIs.
- No missing dependencies on the analyzed classpath/module path.
- Every incubator module is documented with an explicit decision.

**jdeps** performs static analysis; it does not detect every class loaded dynamically by string name, resource lookup, or plugin path. Integration tests are still required for reflection, service loading, and plugins.

## 6. Checking Class-File Targets and Artifacts

JDK 27 uses class-file major version **71**. Common milestones:

| Java release | Major version |
| --- | ---: |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

If the project sets **--release 23**, project-compiled classes must have major version 67. If it sets **--release 27**, major version must be 71. Also inspect classes in dependencies because **--release** does not downgrade third-party JARs.

List artifact contents:

~~~powershell
jar tf target\app.jar
~~~

For modular JARs, inspect the module descriptor:

~~~powershell
jar --describe-module --file target\app.jar
~~~

Record the artifact's hash:

~~~powershell
Get-FileHash target\app.jar -Algorithm SHA256
~~~

Hashes verify that the file promoted to staging/canary is the exact artifact tested. If the build produces multiple JARs, record the hash of each artifact and distinguish application JARs from dependency JARs.

## 7. Recording Build and Runtime Provenance

Before running benchmarks, create a minimal provenance record:

~~~powershell
git rev-parse HEAD
git status --short
java -version
javac -version
.\mvnw.cmd -version
Get-FileHash target\app.jar -Algorithm SHA256
~~~

If using Gradle, replace the Maven command with **.\gradlew.bat --version**. Record:

| Component | Evidence to record |
| --- | --- |
| Source | Git commit, branch/tag, working tree status |
| Build tool | Maven/Gradle Wrapper version and JVM running the build |
| Compiler | Vendor, full JDK version/build, and release target |
| Dependencies | Lockfile or dependency tree, plugin/agent versions |
| Artifact | Path, size, SHA-256, build timestamp |
| Runtime | JDK vendor/build, OS, CPU architecture, container image digest |
| JVM config | Full command line, heap flags, collector, module/preview flags |
| Test | Test reports, dataset/workload version, execution timestamp |

For containers, record the image digest rather than only a mutable tag. For live deployments, use **jcmd** to verify the running JVM instead of relying solely on Dockerfiles or manifests.

~~~powershell
jcmd -l
$javaPid = 12345 # Replace with the PID of the target application process.
jcmd $javaPid VM.version
jcmd $javaPid VM.flags
~~~

**jcmd** must run on the same machine and under the same effective user/group as the target JVM. **VM.flags** confirms the actual collector and effective flags after launchers, service wrappers, or environment variables assemble the configuration.

## 8. Preparing the Baseline and Workload

Before running G1/ZGC, keep constant:

- Same artifact and same commit for JDK 27 + G1 and JDK 27 + ZGC runs.
- Same dataset, seed, request mix, and warm-up duration.
- Same CPU quota, memory limit, instance count, and thread limits.
- Same dependent services, databases, brokers, and cache policies.
- Same JVM heap budget; document any Xms/Xmx differences.
- Same load-generation tool and instrumentation configuration.

Minimum test phases:

| Phase | How to run | Purpose |
| --- | --- | --- |
| Warm-up | Moderate load until JIT/caches stabilize | Exclude startup effects from measurement window |
| Ramp-up | Stepwise load increases, e.g., 25%, 50%, 75%, 100% | Identify degradation inflection point |
| Peak steady-state | Hold expected peak load for 30–60 minutes or service cycle | Measure ability to sustain SLOs |
| Spike | Rapidly burst to target peak then drop load | Test allocation bursts and recovery |
| Soak | Hold representative load for several hours | Detect upward trends in heap/CPU over time |
| Recovery | Return to normal load | Confirm queues, latency, and heap return to steady state |

These durations are planning guidelines, not ZGC mandates. Services with hourly batch jobs or long cache warm-ups need durations covering those cycles. Do not let the load generator or database become the bottleneck ahead of the JVM; otherwise the test will not measure the application's GC limits.

## 9. Launching G1 and Generational ZGC with GC Logging

Create the log directory first:

~~~powershell
New-Item -ItemType Directory -Force logs | Out-Null
~~~

### Run B — JDK 27 + G1

G1 is HotSpot JDK 27's default collector. In the capstone, specify it explicitly so the comparison matrix stays unambiguous:

~~~powershell
java -XX:+UseG1GC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/g1-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar target\app.jar
~~~

### Run C — JDK 27 + ZGC

~~~powershell
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/zgc-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar target\app.jar
~~~

A 2–6 GB heap is purely illustrative. Size Xms/Xmx based on live set, allocation rate, required headroom, and container memory limits. Total process RAM also includes metaspace, code cache, thread stacks, direct buffers, and native memory; never allocate the entire container memory limit to the Java heap.

ZGC is a concurrent collector. The heap must fit the live set plus enough headroom to satisfy allocations while GC runs concurrently. Required headroom depends heavily on allocation rate and live set. **-XX:SoftMaxHeapSize** acts as a soft limit for heuristics, not a hard cap; ZGC can still grow up to Xmx when needed to avoid stalling the application.

JDK 27 ZGC is already generational. Do not pass **-XX:+ZGenerational** or **-XX:-ZGenerational**; these flags were removed in JDK 24. G1 remains the default GC, so seeing JDK 27 in version output alone does not mean the application is running ZGC.

### Interpreting GC Logs

Inspect GC logs to verify:

- Which collector was initialized.
- Pause counts and pause-time distributions.
- GC cycle frequency and intervals between cycles.
- Heap occupancy before/after GC and live-set trends.
- Whether allocation stalls or GC cycles falling behind allocation occur.
- Whether safepoints or unusual pauses correlate with p99 latency spikes.

ZGC is designed for very low pauses; JDK 27 documentation describes maximum pause times under one millisecond. That is a design characteristic of the collector, not a guarantee that request p99 or end-to-end application latency stays under one millisecond. CPU, scheduling, locks, network, and databases still affect latency.

## 10. Collecting JFR and Diagnostic Data

JFR is the event-recording framework built into the JDK. The **default.jfc** template has low overhead but does not capture heap statistics or allocation profiling; **profile.jfc** records more data and can impact performance. Therefore:

- Run primary benchmark comparisons with identical instrumentation across G1 and ZGC.
- Run profiling separately in a short window when investigating allocations or bottlenecks.
- Never compare two runs directly where profiling was enabled on one and disabled on the other.

### Recording JFR at Startup

~~~powershell
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/zgc-jfr-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -XX:StartFlightRecording=filename=logs/zgc-profile.jfr,settings=profile,duration=15m -jar target\app.jar
~~~

### Recording JFR on a Running JVM

~~~powershell
$javaPid = 12345 # Replace with the PID of the target application process.
jcmd $javaPid JFR.start name=Capstone settings=profile duration=15m filename=logs/capstone.jfr
jcmd $javaPid JFR.check
~~~

After the recording completes:

~~~powershell
jfr summary logs\capstone.jfr
jfr print --categories GC logs\capstone.jfr
jfr print --events jdk.ObjectAllocationSample logs\capstone.jfr
~~~

If an event is absent from a recording, check the template and event settings before concluding the application did not perform that activity. Profile recordings can incur overhead; keep duration and templates consistent when comparing.

### Inspecting Runtime State During the Measurement Window

~~~powershell
$javaPid = 12345 # Use the PID of the process running the benchmark.
jcmd $javaPid VM.version
jcmd $javaPid VM.flags
jcmd $javaPid GC.heap_info
jcmd $javaPid JFR.check
~~~

**GC.heap_info** has Medium impact according to JDK 27 documentation; take snapshots only at needed checkpoints rather than polling continuously during measurement. Do not trigger heap dumps or class histograms during primary latency benchmarks without assessing their impact.

## 11. Measuring Latency, Throughput, and Resources

Record metrics over identical time windows and loads. Never report averages alone:

| Group | Metrics | Significance |
| --- | --- | --- |
| Latency | p50, p95, p99, maximum | Reveals tail latency and outliers |
| Throughput | Requests/second, messages/second, or transactions/second | Measures completed work rate |
| Correctness | Error rate, timeouts, retries, corrupted data | Ensures speed was not achieved by dropping work or failing |
| CPU | JVM CPU, host/container CPU, throttling | Evaluates concurrent GC cost and CPU headroom |
| Heap | Used, committed, estimated live set, Xmx | Evaluates heap headroom |
| Allocation | MB/s, bursts, object allocation hot spots | Evaluates allocation rate against reclamation capacity |
| GC | Pause distribution, cycle frequency, allocation stalls | Explains collector behavior |
| Process memory | RSS, native memory, container memory | Prevents OOM even when heap has not hit Xmx |

### Comparison Table

| Metric | A — Baseline | B — JDK 27 + G1 | C — JDK 27 + ZGC | SLO / Threshold |
| --- | --- | --- | --- | --- |
| Throughput | Record value | Record value | Record value | Meets required load |
| Latency p95 | Record value | Record value | Record value | Within SLO |
| Latency p99 | Record value | Record value | Record value | Within SLO |
| Errors / timeouts | Record value | Record value | Record value | Within error budget |
| GC pause p99 / max | Record value | Record value | Record value | Internal pause budget |
| CPU p95 / peak | Record value | Record value | Record value | Retains headroom |
| Allocation rate | Record value | Record value | Record value | Within reclamation capacity |
| Heap headroom | Record value | Record value | Record value | Sufficient at peak/spike |
| RSS / container memory | Record value | Record value | Record value | Below safe ceiling |

Relative deltas can be computed as:

~~~text
latency_delta_percent = (candidate - baseline) / baseline * 100
throughput_delta_percent = (candidate - baseline) / baseline * 100
~~~

For latency, negative values usually indicate improvement; for throughput, positive values usually indicate improvement. Always read alongside error rate and CPU: higher throughput accompanied by higher error rates is not a valid improvement.

ZGC can reduce pauses while consuming extra CPU and trading off some throughput. If CPU is throttled, GC may lack enough CPU time to keep pace with allocations. If the heap stays near Xmx, low pause times alone do not make the configuration safe. Evaluate all metrics across peak, spike, soak, and recovery phases.

## 12. Running the Regression Suite After Build

Run the project's full test suite on JDK 27:

- Unit tests for domain logic and edge cases.
- Integration tests for databases, brokers, HTTP clients, and file systems.
- Contract tests for APIs, serialization, and persisted data.
- Reflection/DI/ORM/proxy tests if frameworks access members or constructors reflectively.
- ServiceLoader/plugin tests on both classpath and module path matching real deployment.
- Locale, timezone, charset, and formatting tests if the application depends on environment settings.
- End-to-end tests for critical business flows.

With Maven, **clean verify** must execute the configured test lifecycle. With Gradle, **clean check** must include unit tests, integration tests, and verification tasks. Inspect actual test reports, not just the build exit code.

Expected results:

- All required tests pass on JDK 27.
- No **UnsupportedClassVersionError**, **NoSuchMethodError**, **NoSuchFieldError**, **IllegalAccessError**, **IncompatibleClassChangeError**, or **ServiceConfigurationError**.
- Historical data reads cleanly; if migrations exist, post-migration state matches expected business state.
- No new business-logic errors, lost messages, duplicate processing, or unintended transaction-boundary changes.
- Tests execute under the same module path/classpath and container config as deployment.

Never ignore failing tests merely because the application boots. Many linkage, reflection, service-loading, and serialization failures surface only when specific code paths execute.

## 13. Verifying Artifact and Runtime Provenance After Testing

Once the build and regression tests pass, assemble an evidence package containing:

1. Git commit and working tree status.
2. Version output of java, javac, and Maven/Gradle Wrapper.
3. Actual release target and compiler arguments.
4. Preview/incubator scan, class-file version checks, and jdeps output.
5. Dependency tree/lockfile and plugin/agent versions.
6. SHA-256 of the tested artifact.
7. Runtime **VM.version**, **VM.flags**, heap info, and full JVM launch configuration.
8. GC logs, JFR recordings, test reports, and benchmark results.
9. Container image digest, OS/CPU, memory/CPU quotas, and workload dataset version.

Before canary rollout, recompute the SHA-256 of the deployed artifact and compare it against the evidence package. If the hashes differ, the artifact is unqualified and checks must be re-run on the exact deployed file.

## 14. Go/No-Go and Rollback

Specific thresholds must come from the service's SLOs and error budgets. The table below is a qualification template; replace the threshold column with numbers approved by operations prior to testing.

| Gate | GO when | NO-GO when |
| --- | --- | --- |
| Clean build | Clean build on JDK 27 succeeds | Build passes only due to stale outputs or wrong toolchain |
| Release/API | Release target matches policy; APIs compile cleanly | Calls APIs newer than minimum runtime or unsupported by dependencies |
| Preview/incubator | None present, or approved exception tested on exact JDK | Unintended preview/incubator usage or missing deployment plan |
| Class file | Major/minor match runtime; no unintended preview markers | Class version exceeds runtime or unsupported preview minor version |
| Regression | All required tests pass | Business, linkage, serialization, or service-loading failures exist |
| Latency | p95/p99 meet SLO at peak and after spikes | Exceeds SLO beyond allowed stop window |
| Throughput | Meets target load and delta stays within budget | Fails peak load or degrades beyond budget |
| CPU | Headroom remains, no sustained throttling | CPU exhaustion or throttling degrades service |
| Heap | Live set and allocation bursts retain headroom below Xmx | Heap hugs Xmx, allocation stalls occur, or GC falls behind |
| Memory | RSS/container stays within memory budget | OOM kill or memory pressure exceeds threshold |
| Provenance | Artifact/hash/runtime/flags are traceable | Cannot verify which file or JDK was actually tested/deployed |

### Example Operational Thresholds

If no formal policy exists yet, the team can propose initial thresholds for SRE/product approval, for example:

- p99 stays within the published SLO and increases by no more than 10% over baseline at identical load.
- Throughput decreases by no more than 5% compared to baseline under identical load and resources.
- Error rate remains within error budget.
- CPU suffers no sustained throttling; headroom remains for traffic bursts.
- Heap does not linger near Xmx; no allocation stalls or OOMs appear.
- Zero regression test failures or correctness errors.

These are example thresholds for drafting policy, not mandatory JDK or ZGC standards. A latency-sensitive system may enforce stricter latency bounds; a batch service may prioritize throughput.

### Rollback Plan

1. Deploy the candidate via canary or a small instance group.
2. Keep the stable version's artifact, JDK image, and JVM flags ready.
3. If only ZGC underperforms, switch instances back to G1 on the same JDK 27 using **-XX:+UseG1GC** or by removing **-XX:+UseZGC**, then restart the JVM.
4. If JDK 27 or the new artifact fails, revert to the previously qualified artifact and JDK image.
5. Re-verify health checks, error rates, queue backlogs, retries, and data integrity after rollback.
6. Preserve the candidate's logs, JFR files, and metrics for investigation before the next attempt.

You cannot switch the active collector by editing command-line flags after the JVM has started; you must restart the process or replace instances. If rolling back to an older JDK, the artifact must have been built with the corresponding **--release** and all dependencies must also run on that runtime. Class files with major version 71 or JDK 27-only APIs will not run on an older JDK merely by swapping the container image.

## 15. Capstone Runbook and Expected Outputs

Execute in the following order and save evidence after each step:

| Step | Action | Evidence | Expected result |
| --- | --- | --- | --- |
| 1 | Verify JDK/build tool | Version outputs | Compiler and build JVM are JDK 27 |
| 2 | Clean build | Maven/Gradle logs, test reports | Clean build passes |
| 3 | Check release/API | Build config, javap | APIs and bytecode match target |
| 4 | Check preview/incubator | rg, javap, jdeps | No out-of-policy dependencies |
| 5 | Inspect artifact | jar listing, SHA-256 | Artifact uniquely identified |
| 6 | Run G1 baseline | GC log, JFR, metrics | Run B measurements collected |
| 7 | Run ZGC candidate | GC log, JFR, metrics | Run C measurements collected |
| 8 | Regression tests | Test reports | All required tests pass |
| 9 | Runtime provenance | jcmd VM.version/VM.flags | Runtime uses expected JDK and collector |
| 10 | Go/no-go | Qualification matrix | Decision and approver recorded |
| 11 | Canary/rollback rehearsal | Deployment log | Proven ability to revert to stable release |

### Acceptance Record Template

~~~text
SERVICE:
SOURCE_COMMIT:
BUILD_TOOL_VERSION:
JDK_VENDOR:
JDK_FULL_VERSION:
COMPILER_RELEASE_TARGET:
PREVIEW_FEATURES:
INCUBATOR_MODULES:
ARTIFACT_PATH:
ARTIFACT_SHA256:
RUNTIME_IMAGE_DIGEST:
RUNTIME_COLLECTOR:
JVM_FLAGS:
REGRESSION_RESULT:
BASELINE_P99:
TARGET_P99:
BASELINE_THROUGHPUT:
TARGET_THROUGHPUT:
CPU_PEAK:
HEAP_HEADROOM_AT_PEAK:
ERROR_RATE:
GC_LOG_PATH:
JFR_PATH:
GO_NO_GO:
ROLLBACK_ARTIFACT:
ROLLBACK_JDK_IMAGE:
APPROVER:
~~~

**GO** applies only when all mandatory gates pass, artifact and runtime provenance match, SLOs hold under representative load, and rollback is ready. If any critical gate lacks evidence, the status is **NO-GO/PENDING**; never infer a pass from other gates.

## 16. Limitations When Interpreting Results

- JDK 27 is the target JDK in this exercise; patch updates and vendors must be recorded because builds can differ.
- G1 is HotSpot JDK 27's default collector. Comparisons must confirm the actual active collector from logs/flags.
- Generational ZGC since JDK 24 does not need **ZGenerational**; that flag has been removed.
- GC pause time is not synonymous with request latency. Locks, scheduling, I/O, and dependencies can dominate p99.
- JFR profile has higher overhead than default; keep instrumentation consistent or separate profiling from primary benchmarks.
- **--release** constrains compilation of current sources; it does not downgrade bytecode or APIs inside dependency JARs.
- **jdeps** does not detect all dynamic class loading or reflection paths.
- A single benchmark run does not represent all production traffic; repeat runs and validate via canary.
- **Xmx - live set** is only an initial headroom estimate; allocation rate, reclamation duration, and bursts determine actual needs.

## 17. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Clean build on JDK 27 | Wrapper version and clean build log |
| Correct release/API | Compiler release configuration and javap output |
| Preview/incubator controlled | No unintended flags; any module dependencies approved |
| Artifact provenance established | Commit, dependency lock/tree, SHA-256 |
| Runtime verified | jcmd VM.version and VM.flags |
| GC verified | GC logs for G1 and ZGC |
| Complete diagnostics | JFR summary/print and heap snapshots |
| Regression passing | Test reports and integration evidence |
| Performance passing | Table of p95/p99, throughput, CPU, allocation, and heap headroom |
| Justified go/no-go | Gate matrix, approver, and rollback plan |

## References

- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — The G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle JDK 27 — The java Command and GC Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle JDK 27 — The javac Command and --release](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Oracle JDK 27 — Diagnostic Tools and Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 — jdk.incubator.vector Module Summary](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html)
- [Oracle JDK 27 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [JEP 474 — ZGC: Generational Mode (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [Java Virtual Machine Specification, Java SE 27 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
