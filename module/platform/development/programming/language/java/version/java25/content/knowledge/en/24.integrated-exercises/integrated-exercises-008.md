# Completing an Upgrade Dossier with Compatibility Evidence, Measurements, and Deployment Criteria

> **Chapter:** Integrated Exercises  
> **Module:** `JAVA_VERSION_JAVA25` — evaluating Java 25 capabilities applicable in modern development, from language and APIs to security, observability, AOT cache, build, and deployment.  
> **Objective:** Complete an upgrade dossier that reviewers, SREs, and the security team can audit: define scope, prove compatibility, measure baseline and candidate, assess risks, recommend go/no-go, and plan rollout and rollback.

> **Version context:** JDK milestones, JEPs, and API statuses in this lesson are referenced as of **27-11-2026**. Java 25 is an LTS release; examples target JDK 25. Preview or incubator APIs are marked explicitly and must not be assumed stable for production by default. Actual patch/vendor versions must be recorded in your project's dossier.

## 1. Integrated Problem: Upgrading a Running Service to Java 25

You are the technical lead for **Commerce API**, a Spring Boot service handling orders and payments. The service currently runs on JDK 21, deployed in containers on Linux x86-64, with these main flows:

- HTTP APIs for creating orders, querying orders, and calculating pricing.
- Parallel calls to inventory, customer profile, and shipping providers.
- Background order event processing.
- Uses JDBC, an HTTP client, JSON serialization, and several annotation processors.
- Has startup tasks that take noticeable time for class loading, metadata creation, and JIT warm-up.
- Monitored via metrics, logs, and Java Flight Recorder (JFR) during incident investigations.

The project team wants to upgrade to Java 25 to receive platform updates, use finalized APIs, and evaluate runtime benefits. The team also wants to evaluate AOT cache, JFR Method Timing & Tracing, and Compact Object Headers.

Your task is to complete a dossier answering five questions:

1. Are the build, tests, dependencies, annotation processors, and runtime truly compatible with JDK 25?
2. Which Java 25 features are permitted in this upgrade, and which require separate experimentation?
3. Does the candidate improve startup, warm-up, throughput, latency, or memory under the same workload?
4. What risks could affect security, operations, rollback, or compatibility?
5. Based on what evidence do we decide to deploy, defer, or reject a change?

The dossier must contain traceable evidence, measured numbers, acceptance criteria, and named owners. A claim like "tested locally and looked fine" is not sufficient grounds for deployment.

### 1.1. Limiting Upgrade Scope

This upgrade changes the JDK and required build/runtime components. Do not simultaneously alter database schemas, public API protocols, or service architecture unless covered by a separate approved change.

Keeping scope narrow helps the team isolate root causes if a regression appears. For example, if a single release changes the JDK, ORM, connection pool, and data structures together, it becomes very hard to determine which change caused a p99 latency increase.

### 1.2. Lab Assumptions

| Item | Assumed value |
|---|---|
| Service | Commerce API |
| Baseline runtime | JDK 21 LTS |
| Candidate runtime | JDK 25 LTS, specific chosen vendor/build |
| Operating system | Linux x86-64 |
| Container | OCI image running on Kubernetes |
| Build | Maven or Gradle Wrapper |
| Database | PostgreSQL |
| Load profile | HTTP requests, event consumers, and scheduled jobs |
| Goal | Do not break APIs, security, or current SLOs; improve startup/warm-up or resource efficiency if measurable |

This is a hypothetical scenario for practice. Example figures later in the lesson are explicitly marked as illustrative data; in a real dossier, replace them with measurements from your project environment.

## 2. Required Outputs of the Upgrade Dossier

The dossier is considered complete when it contains all of the following evidence groups:

| ID | Dossier component | Minimum evidence | Reviewer |
|---|---|---|---|
| E01 | Scope and baseline | Current versions, goals, architecture, SLOs, and workload | Tech lead |
| E02 | Build compatibility | Build tool, JDK, compiler release, plugins, and wrapper | Build owner |
| E03 | Dependency compatibility | Dependency tree, native libraries, agents, and processors | Module owner |
| E04 | Functional verification | Unit, integration, contract, security, and regression tests | QA |
| E05 | Runtime compatibility | Startup logs, flags, module/native checks, container smoke test | SRE |
| E06 | Performance baseline | JMH if applicable, load test, and JFR recording | Performance owner |
| E07 | Candidate measurement | Same workload and conditions as baseline | Performance owner |
| E08 | AOT/GC/memory evaluation | Cache build, cache load, heap, RSS, GC, and startup data | JVM owner |
| E09 | Security review | KDF usage, TLS/providers, dependency scan, secret handling | Security |
| E10 | Rollout and rollback | Canary, dashboards, alerts, rollback triggers, and old artifact | Release owner |
| E11 | Decision record | Go/no-go, exceptions, residual risks, and sign-off | Engineering lead |

Every piece of evidence should include creation timestamp, commit SHA, JDK vendor/version/build, OS/CPU, JVM configuration, workload version, and artifact path. Do not rely on standalone screenshots as sole evidence when logs, machine-readable reports, or recording files can be archived.

### 2.1. Suggested Directory Structure

```text
upgrade-evidence/
├── 00-scope/
│   ├── upgrade-scope.md
│   └── baseline-architecture.md
├── 01-compatibility/
│   ├── java-runtime.txt
│   ├── build-tool-versions.txt
│   ├── dependency-tree.txt
│   ├── annotation-processors.md
│   └── native-agents.md
├── 02-tests/
│   ├── unit-test-report/
│   ├── integration-test-report/
│   ├── contract-test-report/
│   └── security-test-report/
├── 03-performance/
│   ├── baseline/
│   ├── java25/
│   ├── jfr/
│   ├── jmh/
│   └── comparison.md
├── 04-runtime/
│   ├── container-smoke-test.md
│   ├── startup-logs/
│   └── gc-logs/
├── 05-security/
│   ├── crypto-review.md
│   └── dependency-scan/
├── 06-release/
│   ├── rollout-plan.md
│   ├── rollback-plan.md
│   └── go-no-go.md
└── manifest.sha256
```

You do not have to match these exact folder names. What matters is that every conclusion in the dossier points to concrete, verifiable evidence.

## 3. Freezing the Baseline Before Upgrading

You cannot evaluate a candidate without knowing how the baseline behaves. Before switching JDKs, freeze a representative run and record its configuration.

### 3.1. Technical Baseline

Collect:

- JDK vendor, version, build number, and patch level.
- Build tool and Wrapper version.
- Compiler release, toolchain, and test JVM.
- JVM options, GC, heap min/max, container memory/CPU limits.
- Dependency tree and versions of agents/native libraries.
- Container base image and digest.
- Commit SHA, artifact checksum, and deployment configuration.
- OS, kernel, CPU model, architecture, and power profile.

Basic inspection commands:

```bash
java -version
java -XshowSettings:properties -version
javac -version
```

For Maven:

```bash
./mvnw --version
./mvnw help:effective-pom
./mvnw dependency:tree
```

For Gradle:

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew dependencies
```

Run these commands in the same CI environment or build container used to produce artifacts. Output from a developer laptop does not substitute for CI evidence.

### 3.2. Functional and Operational Baseline

Select a window with representative workload, then record:

| Group | Metrics |
|---|---|
| Request | Throughput, error rate, p50/p95/p99 latency |
| JVM | Startup time, time-to-ready, heap used/committed, allocation rate |
| GC | Collection count, pause p50/p95/max, concurrent cycle duration |
| Process | RSS, CPU usage, thread count, file descriptor count |
| Dependency | Database connection wait, HTTP connection pool, downstream latency |
| Reliability | Restarts, OOMKills, timeouts, retries, and circuit-breaker counts |
| Business | Orders succeeded, payment failures, event lag |

Define each metric precisely. For example, startup time might measure process start to app-reported readiness; time-to-first-successful-request is a separate metric. Do not collapse them into a single ambiguous "startup" figure.

### 3.3. Recording SLOs and Resource Limits

Example targets for Commerce API:

| Metric | Current SLO (illustrative) |
|---|---:|
| HTTP availability | ≥ 99,9% |
| p95 latency | ≤ 250 ms |
| p99 latency | ≤ 500 ms |
| Error rate | ≤ 0,1% |
| Pod memory | ≤ 1,5 GiB |
| Startup to ready | ≤ 25 seconds |
| Event consumer lag | ≤ 10 seconds |

These thresholds must come from the service's actual SLOs. Never invent easy targets just to justify an upgrade.

## 4. Classifying Java 25 Features Before Production Adoption

Java 25 includes features at different maturity levels. The dossier must clearly separate final, preview, incubator, and product-option features. Never lump everything under a single "Java 25 feature" label.

### 4.1. Features Eligible for Production Evaluation

| Feature | JEP | Status in JDK 25 | Problem it can solve | Required evidence |
|---|---:|---|---|---|
| Module Import Declarations | 511 | Final | Reduce import boilerplate in suitable sources | Compile, module readability, and ambiguity tests |
| Compact Source Files and Instance Main Methods | 512 | Final | Scripts, internal tools, and small examples | Build/launch tests; no need to convert all app classes |
| Flexible Constructor Bodies | 513 | Final | Validate/prepare data safely before `super(...)`/`this(...)` | Constructor tests, inheritance tests |
| Scoped Values | 506 | Final | Propagate immutable request context in dynamic scope | Context isolation and concurrency tests |
| Key Derivation Function API | 510 | Final | Derive subkeys from input key material using standard algorithms | Crypto interoperability, key lifecycle, and security review |
| Compact Object Headers | 519 | Product feature, off by default in JDK 25 | Reduce object header footprint on object-dense workloads | A/B memory, GC, throughput, and latency |
| AOT Command-Line Ergonomics | 514 | Final | Simplify AOT cache training and creation | Cache generation/loading and startup/warm-up comparison |
| AOT Method Profiling | 515 | Final | Reuse method profiles from training runs to improve warm-up | Training representativeness and warm-up measurement |
| JFR Method Timing & Tracing | 520 | Final | Time/trace selected methods to locate bottlenecks | Recordings, filters, overhead, and method evidence |

Not every final feature needs to be adopted into the codebase. If a service has no matching need, mark it "not applicable" with rationale. Upgrading the JDK is not a reason to mechanically rewrite source code.

### 4.2. Features That Must Be Flagged as Preview or Incubator

| Feature | JDK 25 status | Handling in dossier |
|---|---|---|
| Structured Concurrency (JEP 505) | Fifth Preview | Test only in experimental branches if organization permits preview; never enable preview across production by default |
| Stable Values (JEP 502) | First Preview in JDK 25 | Do not adopt old `StableValue` API as a new direction; renamed to Lazy Constants in JDK 26 and remains preview in later JDKs |
| Vector API (JEP 508) | Tenth Incubator | Isolate `jdk.incubator.vector`, maintain scalar fallback, and benchmark per architecture |
| Primitive Types in Patterns, `instanceof`, and `switch` (JEP 507) | Third Preview | Use only when compile/test/runtime include `--enable-preview` on matching JDK 25 |

As of 27-11-2026, JDK 27 is the latest GA release. Structured Concurrency in JDK 27 is in Seventh Preview; JEP 543 finalized the API in JDK 28 Early Access, though JDK 28 is not yet GA. Lazy Constants continues in Fourth Preview via JEP 547; Vector API JEP 548 is only Proposed to Target for Thirteenth Incubator and must not be treated as a released API. Verify the release notes and JEPs of your exact build before deciding.

### 4.3. Feature Selections for Commerce API

For example, the team might choose:

- Use `ScopedValue` to propagate `requestId`, `tenantId`, and trace context along necessary call chains.
- Use the KDF API if the service genuinely needs subkey derivation from keying material; never replace password hashing or key management with HKDF.
- Evaluate AOT cache for startup/warm-up if pods restart or scale out frequently.
- Evaluate Compact Object Headers if heap histograms show small objects make up a substantial share of the heap.
- Use JFR Method Timing/Tracing in short profiling windows to investigate specific methods.
- Keep Structured Concurrency and Vector API in experimental scope until preview/incubator policies and measurements justify them.

Each feature decision must receive one status: `ADOPT`, `EXPERIMENT`, `DEFER`, or `NOT_APPLICABLE`. Every choice requires rationale, an owner, and evidence.

## 5. Build and Runtime Compatibility Matrix

Produce an actual compatibility matrix instead of simply writing "Maven/Gradle supports Java 25."

### 5.1. Four Environments to Verify Separately

| Environment | Version to record | Verification |
|---|---|---|
| Build JVM | JDK running Maven/Gradle daemon | Does the build tool run on that JDK? |
| Compiler toolchain | JDK running `javac` | Does it compile source 25 and target the right API? |
| Test JVM | JDK running Surefire/Failsafe or Gradle Test | Are test engine, agents, processors, and preview flags compatible? |
| Production runtime | JDK inside release container | Can it execute class files, modules, native dependencies, and JVM options? |

With Gradle, the daemon JDK and Java toolchain can differ. With Maven, the compiler can use either the Maven process's JDK or Maven Toolchains. Always record which JDK the compiler actually selected.

### 5.2. Illustrative Compatibility Table

| Component | Example version/milestone | Evidence to archive |
|---|---|---|
| JDK target | JDK 25 LTS, specific vendor/build | `java -version`, checksum, and image digest |
| Maven | Maintained GA line, e.g. 3.10.x | `./mvnw --version`, wrapper properties |
| Maven Compiler Plugin | 3.16.0 | Effective POM, `release=25` |
| Surefire/Failsafe | 3.6.1 | Test reports and forked JVM command line |
| Gradle | 9.1+ for JDK 25; 9.9.2 is the current doc milestone in this snapshot | Wrapper, `./gradlew --version`, toolchain report |
| Lombok | 1.18.40 added JDK 25 support; check project's current release | Changelog, annotation processing logs |
| MapStruct | 1.6.3 in config example | Processor path and generated sources |
| Bytecode/coverage | ASM, JaCoCo, Byte Buddy, and corresponding plugins | Compatibility notes, test/coverage reports |
| Native agents | Specific agent per OS/architecture | Smoke test on deployment image and architecture |

In the 27-11-2026 snapshot, Oracle Consolidated JDK 25 Release Notes list JDK 25.0.5.1.1 released on 24-11-2026. That is an Oracle JDK milestone; other vendors have their own PSU/CPU schedules and build numbering. The dossier must pin the latest organization-vetted patch for the exact vendor, rather than extrapolating one vendor's version to another.

These are examples of milestones to pin, not substitutes for checking the latest releases when preparing a real dossier. Do not upgrade a dependency solely because a newer version exists; require a compatibility, security, or feature rationale.

For Maven, prefer a GA release in a maintained line; Maven 4.0.0-rc-7 is still a release candidate in this snapshot, not a production default. Commit the Maven Wrapper / Gradle Wrapper in the repository so CI and developers never inadvertently use different build tools.

### 5.3. Compiler Configuration Must Lock Release

Maven:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <release>${maven.compiler.release}</release>
    </configuration>
</plugin>
```

Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

`--release 25` locks the language level, class file target, and platform APIs. Setting only `sourceCompatibility`/`targetCompatibility` does not provide the same API guarantee.

Class files produced by Java 25 have major version **69**. Inspect compiled artifacts after building:

```bash
javap -verbose -classpath target/classes com.example.orders.OrderService
```

In the output, confirm `major version: 69`. If class files come from dependencies or generated sources, check them the same way; an outdated bytecode reader or coverage plugin can fail even when `javac` compiles sources cleanly.

### 5.4. Annotation Processors Must Be Declared Explicitly

Starting in JDK 23, do not rely on `javac` scanning the classpath automatically to run annotation processors. Declare `annotationProcessorPaths` in Maven or `annotationProcessor` in Gradle; verify Lombok, MapStruct, internal processors, and bytecode readers individually.

Gradle example:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")

    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

These versions only illustrate separating processors from the runtime classpath. When compiling the dossier, record actual versions, JDK compiler support changelogs, and generated sources. Do not place processors on the runtime classpath unless the application needs them at runtime.

### 5.5. Checking Modules, Preview, and Incubator Flags

- Finalized Java 25 features require no `--enable-preview`.
- Preview features require matching compiler and JVM runtime releases along with `--enable-preview`.
- The Vector API is an incubator module requiring `--add-modules jdk.incubator.vector`; do not confuse it with preview flags.
- `StructuredTaskScope` is preview in JDK 25; do not use it just because `ScopedValue` is final.
- `LazyConstant` is an API of post-Java 25 JDKs; do not use it when targeting release 25.

Run a clean build via the pinned wrapper and archive the output as evidence:

```bash
./mvnw -B -ntp clean verify
./gradlew clean check
./gradlew javaToolchains
```

Run only the commands matching your project's build tool. If using Maven Toolchains or Gradle daemon JVM criteria, save logs proving which JDK was actually selected for compilation and testing.

A green build is only part of E02. Also verify tests run on the target JDK, generated sources, module resolution, runtime image, and native dependencies.

## 6. Designing Candidate Measurements: Same Conditions, One Variable at a Time

After builds and tests pass, produce a candidate from the same source revision running on JDK 25. Keep service config, workload, dataset, database, CPU quotas, memory limits, and topology unchanged.

To evaluate a specific feature such as Compact Object Headers or AOT cache, vary only one variable between two runs. Never change JDK, GC, heap, container base image, and code simultaneously and attribute results to a single flag.

### 6.1. Experiment Matrix

| Run | JDK | AOT cache | Compact headers | Purpose |
|---|---|---|---|---|
| B0 | Baseline JDK 21 | No | N/A | Current control baseline |
| C0 | JDK 25 | No | Off by default | Isolate JDK upgrade impact |
| C1 | JDK 25 | Yes | Off by default | Measure added AOT cache impact |
| C2 | JDK 25 | No | On | Isolate compact headers impact |
| C3 | JDK 25 | Yes | On | Measure combined effect after each factor is understood |

You do not need to run every combination if a feature is irrelevant to the workload. However, every comparison needs a proper control. For instance, compare C0 vs. C1 on JDK 25 to assess AOT; compare C0 vs. C2 to assess compact headers.

### 6.2. Measurement Conditions

- Use identical container CPU/memory limits and identical machine types.
- Pin JDK vendor, patch build, GC, heap flags, and application artifact.
- Warm up using the same procedure; separate startup, warm-up, and steady state.
- Run multiple iterations, alternating baseline and candidate order to reduce bias.
- Use identical data, request mix, concurrency, and duration.
- Measure error rates and downstream latency so you do not misread a bottleneck shifting to the database.
- Archive raw outputs, recordings, command lines, and environment manifests.
- Never attach a heavy profiler to one variant and omit it from the other.

If the production workload has distinct phases (startup burst, steady traffic, batch window), measure each separately. A single load test does not necessarily represent all conditions.

### 6.3. Choosing Metrics by Hypothesis

| Hypothesis | Primary metrics | Cross-check metrics |
|---|---|---|
| JDK 25 reduces startup | Process start → ready, first successful request | Class loading, AOT cache load, CPU |
| AOT cache reduces warm-up | Time-to-throughput target, JIT compilation activity | p95 during first 1–5 minutes |
| Compact headers reduce memory | Live heap, allocation bytes, heap occupancy | RSS, GC pauses, throughput |
| JFR helps find slow methods | Method timing/trace and stack context | CPU samples, locks, I/O wait |
| Concurrency API improves fan-out | Request p95/p99, timeout rate | Thread count, cancellation, downstream saturation |
| KDF API replaces custom crypto code | Interoperability, key correctness, security review | Latency, provider support, key lifecycle |

Never cite lower CPU usage alone as proof that an application improved. Lower CPU can result from blocked requests or lower throughput. Read every metric alongside throughput and error rate.

## 7. Using JFR as Evidence for Bottlenecks and Method-Level Behavior

JFR collects JVM and application events using configurations suitable for continuous or short-duration recording. In Java 25, JEP 520 adds `jdk.MethodTiming` and `jdk.MethodTrace` to time or trace invocations of selected methods.

JFR supports E06/E07 evidence by answering:

- Which methods are called frequently or exhibit significant execution duration?
- Which methods appear regularly along slow request paths?
- Is method time tied to CPU, locks, I/O, or downstream waits?
- Did a code or JDK change alter the method profile?

### 7.1. Starting a Short Recording with a Method Filter

Example enabling Method Timing on a business method:

```bash
java \
  -XX:StartFlightRecording:filename=order-methods.jfr,duration=60s,jdk.MethodTiming#filter=com.example.orders.OrderService::calculate \
  -jar commerce-api.jar
```

To trace specific invocations, use `jdk.MethodTrace`:

```bash
java \
  -XX:StartFlightRecording:filename=order-trace.jfr,duration=30s,jdk.MethodTrace#filter=com.example.orders.OrderService::calculate \
  -jar commerce-api.jar
```

Filters can target a class, class-method, method, or annotation. Restrict scope to the package/method under investigation; broad tracing across the entire application can produce massive event volumes and unacceptable overhead for long-term production use.

### 7.2. Reading the Recording

```bash
jfr summary order-methods.jfr
jfr view jdk.MethodTiming order-methods.jfr
jfr print --events jdk.MethodTiming order-methods.jfr
```

For Method Trace:

```bash
jfr view jdk.MethodTrace order-trace.jfr
jfr print --events jdk.MethodTrace order-trace.jfr
```

JDK Mission Control (JMC) helps filter by thread, time range, and stack trace to correlate events with requests or JVM activity. Never read a single method timing in isolation and label that method the bottleneck; cross-check CPU samples, monitor contention, socket/file I/O, and downstream spans.

### 7.3. Comparing Recordings With and Without Instrumentation

JFR `default.jfc` is designed for continuous recording with low overhead; `profile.jfc` captures more data and fits short recordings better. Method Timing/Trace uses targeted instrumentation and filters, so you must measure overhead under your own service's workload.

Run at least three passes:

1. No JFR or baseline recording per operational setup.
2. JFR `default.jfc` enabled.
3. Filtered Method Timing/Trace events enabled for a short duration.

Record throughput, p95/p99, CPU, and event volume for each pass. If recording noticeably impacts SLOs, run it in staging or a controlled canary and shorten the duration. Never commit `.jfr` files containing sensitive data into public artifacts; inspect and scrub before sharing.

### 7.4. Do Not Confuse Method Timing with CPU Profiling

Method Timing/Trace provides invocation counts and elapsed timings for instrumented methods. CPU sampling shows where threads spend CPU according to stack samples. A method with long elapsed duration might mostly be waiting on I/O; only high CPU samples suggest CPU consumption.

JDK 25's JFR CPU-Time Profiling is an experimental feature on supported platforms; do not treat it as a mandatory production requirement. Use stable events/recordings and cross-check against system metrics.

## 8. Evaluating AOT Cache: Training Must Represent Production

JDK 25 includes JEP 514 to simplify AOT cache creation and JEP 515 to include method execution profiles from training runs. The cache can improve startup and warm-up by reusing pre-collected class/heap artifacts and profiles.

An AOT cache does not turn the application into a native executable and does not replace the JIT. The JVM continues optimizing according to actual runtime behavior. The cache is valuable only if the training run reflects the production workload well enough.

### 8.1. Training and Creating the Cache in One Command

For an application packaged as a JAR:

```bash
# Training run; after the application exits, the JVM builds the AOT cache.
java -XX:AOTCacheOutput=commerce.aot -jar commerce-api.jar
```

During the training run, replay representative requests: login, catalog reads, order creation, price calculation, inventory queries, and key background flows. Once the workload completes, shut down the application gracefully so the JVM finishes writing the cache.

JDK 25 automatically handles training and assembly in common cases when `-XX:AOTCacheOutput` is specified. For advanced setups, `-XX:AOTConfiguration` and `-XX:AOTMode=record/create` can be used separately; follow the `java` command documentation for your exact JDK build.

### 8.2. Using the Cache in a Production-Like Run

```bash
java -XX:AOTCache=commerce.aot -jar commerce-api.jar
```

In default `auto` mode, the JVM uses the cache if compatible and loadable; otherwise, it falls back to running without the cache. When diagnosing cache issues, `-XX:AOTMode=on` is useful to fail fast if the cache cannot be loaded, though it should not be the default in production if fallback is desired.

### 8.3. Cache Validity Is Bound to Application, JDK, OS, and CPU

An AOT cache is tied to:

- The application as defined by classpath, `-jar`, or module path.
- The JDK release that created it.
- The operating system.
- The CPU architecture.

Whenever the JDK release, application artifact/classpath, OS, or architecture changes, generate a new cache. Never build a cache on Linux x86-64 and copy it to Linux ARM64; never retain an old cache after changing artifacts without verifying compatibility.

For multi-architecture pipelines, generate separate caches per image/JDK/architecture combination. Version caches by commit or artifact digest and purge them from pipelines once incompatible.

### 8.4. Designing AOT Measurements

Compare:

| Variant | JVM option | Question |
|---|---|---|
| No cache | No AOT cache | Startup/warm-up baseline on JDK 25 |
| With cache | `-XX:AOTCache=commerce.aot` | How much does the cache improve? |
| Incompatible cache | Cache intentionally generated from another combo in staging | Does the JVM fall back or fail per mode? Are logs diagnostic enough? |

Measure at least:

- Process start → application ready.
- Time-to-first-successful-request.
- Throughput during the first 1–5 minutes.
- JIT compilation activity and CPU during warm-up.
- Cache file size and training/assembly duration.
- Impact on build/release pipeline duration.

Do not compare a cached startup on a warm host against an uncached startup on a freshly rebooted host. Alternate multiple runs and report median/p95. An AOT cache is an optimization; if it fails to improve key goals or its training/deployment cost is too high, skip deploying it.

## 9. Evaluating Compact Object Headers with an A/B Test

In JDK 25, Compact Object Headers is a product option via JEP 519, off by default. On 64-bit HotSpot, the compact layout shrinks object headers to 64 bits. Its impact is most noticeable on workloads holding many small objects.

### 9.1. Two Variants on the Same JDK 25

JDK 25 baseline:

```bash
java -Xms2g -Xmx2g -jar commerce-api.jar
```

Candidate with compact headers enabled:

```bash
java -Xms2g -Xmx2g \
     -XX:+UseCompactObjectHeaders \
     -jar commerce-api.jar
```

`-XX:+UnlockExperimentalVMOptions` is not needed on JDK 25 because this is a product option. Verify the flag is active with `-XX:+PrintFlagsFinal` or `jcmd <pid> VM.flags -all`.

### 9.2. Data to Measure

- Live heap after GC.
- Allocation rate and object count.
- Heap occupancy and GC pauses.
- RSS/container memory.
- Throughput, p95/p99, and CPU.
- Monitor contention if the workload synchronizes heavily.
- Whether agents/native tooling inspect internal object layouts.

Do not use average per-object savings as a direct RSS forecast. Object alignment, field layout, arrays, direct buffers, metaspace, and native memory all affect total memory usage.

### 9.3. Note When Running on Newer JDKs

JDK 27 enables Compact Object Headers by default via JEP 534. Therefore, when comparing JDK 25 with JDK 27, state the flag status explicitly; if you need the traditional layout as a control on JDK 27, `-XX:-UseCompactObjectHeaders` may be used in short-term tests per that release's documentation. Do not assume keeping it disabled will be supported indefinitely, as the flag may be deprecated or removed in the future.

## 10. Evaluating Finalized Java 25 APIs in Service Context

The dossier does not need to rewrite the entire codebase to new syntax. Pick a use case, write tests, prove behavior, and compare maintenance costs.

### 10.1. ScopedValue for Request Context

`ScopedValue` is final in Java 25, well suited to sharing immutable context within a dynamic scope without passing it through every intermediate method.

```java
import java.lang.ScopedValue;

record RequestContext(String requestId, String tenantId) {}

final class RequestContextHolder {
    static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    static void handle(RequestContext context, Runnable operation) {
        ScopedValue.where(CURRENT, context).run(operation);
    }

    static String currentTenant() {
        return CURRENT.get().tenantId();
    }
}
```

Tests must verify that two concurrent requests do not read each other's tenant/request IDs, nested bindings restore properly, and context holds no shared unsynchronized mutable objects.

Do not confuse `ScopedValue` with propagation over HTTP or message brokers. Distributed tracing still requires trace context propagation through protocols and frameworks. Do not use JDK 25's preview `StructuredTaskScope` as though it were final just because `ScopedValue` is final.

### 10.2. Key Derivation Function API

The KDF API is final in JDK 25 under JEP 510, with HKDF implementations. Illustrative example deriving a 256-bit AES key from high-entropy input keying material:

```java
import java.security.spec.AlgorithmParameterSpec;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

byte[] ikm = loadSecretKeyMaterial();
byte[] salt = loadUniqueSalt();
byte[] info = "commerce/payment-encryption/v1"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

KDF hkdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec params = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey derivedKey = hkdf.deriveKey("AES", params);
```

`info` domain-separates keys by purpose. Salt need not be secret but must be managed properly per algorithm and protocol. In real applications, input keying material comes from a suitable KMS/HSM/secret manager; never hardcode keys, salts, or derived keys in source or logs.

HKDF is for keying material with suitable entropy, not a password hashing algorithm. For user passwords, use dedicated password hashing schemes such as Argon2 or PBKDF2 per security policy. Never invent custom key derivation algorithms; a security reviewer must confirm provider, algorithm availability, key length, rotation, storage, and interoperability.

### 10.3. Module Imports, Compact Source, and Flexible Constructors

These final features can make new code cleaner, but apply them only where they fit:

- `import module ...` reduces import boilerplate; it does not add module dependencies to `module-info.java` and can cause ambiguity when multiple modules export the same simple name.
- Compact source files and instance main methods are useful for small tools/scripts; they are not a reason to convert large application classes to implicit form.
- Flexible constructor bodies enable safe validation/computation before `super(...)` or `this(...)`; the prologue still cannot reference the object under construction per language rules.

Document which files/classes changed, why the change helps, and which tests prove behavior. If a change only hurts readability, keeping the existing style is also a valid conclusion.

## 11. Consolidating Results: From Measurements to Verifiable Findings

After running baseline and candidate, consolidate raw data into one table. Never substitute expected numbers or numbers from a different machine for real measurements.

### 11.1. Illustrative Results Table

The table below contains **synthetic data to illustrate how to read a report**, not published benchmarks of JDK 25 or Commerce API:

| Metric | JDK 21 baseline | JDK 25 no cache | JDK 25 + AOT | JDK 25 + AOT + compact headers |
|---|---:|---:|---:|---:|
| Startup to ready (p50) | 18,6 s | 17,9 s | 13,8 s | 13,7 s |
| Time-to-90% throughput | 95 s | 91 s | 62 s | 61 s |
| Steady throughput | 10.100 req/s | 10.400 req/s | 10.400 req/s | 10.500 req/s |
| p95 latency | 210 ms | 205 ms | 205 ms | 204 ms |
| p99 latency | 420 ms | 416 ms | 415 ms | 414 ms |
| Live heap after GC | 1,15 GiB | 1,11 GiB | 1,11 GiB | 1,02 GiB |
| RSS | 1,48 GiB | 1,45 GiB | 1,45 GiB | 1,36 GiB |
| GC pause p99 | 35 ms | 33 ms | 32 ms | 32 ms |
| Error rate | 0,04% | 0,04% | 0,04% | 0,04% |

In this example:

- Uncached JDK 25 improved slightly over baseline, though multiple runs are needed to confirm this is not noise.
- AOT cache improved startup and time-to-warm-up; steady throughput remained nearly unchanged.
- Compact headers reduced live heap/RSS in an object-dense workload; benefits must be confirmed with memory profiles and tests at real container limits.
- p95/p99 and error rates show no regression in the illustrative table; check confidence intervals and raw data distributions before concluding.

Do not conclude that every application will see similar gains. Results depend on code, dependencies, JIT, collector, CPU, memory bandwidth, startup paths, and workload.

### 11.2. Delta and Decision Table

| Change | Results to inspect | Example conclusion |
|---|---|---|
| JDK 21 → JDK 25 | Functional correctness, security, latency, GC, memory | Can upgrade if tests pass and no SLOs are violated |
| JDK 25 + AOT | Startup, warm-up, cache build time, cache validity | Keep only if startup/warm-up is a goal and cache is operationally viable |
| JDK 25 + compact headers | Live heap, RSS, GC, lock contention | Enable only if memory savings are substantial and no regressions appear |
| JDK 25 + JFR method events | Diagnostic quality vs. overhead | Use as an investigative tool with filters and bounded duration |
| KDF API | Algorithm correctness, interoperability, key lifecycle | Use when key derivation is needed and security review approves |
| Preview/incubator APIs | Experimental value vs. migration risk | Keep out of production without an approved exception policy |

### 11.3. Do Not Collapse Results into a Single "Performance Score"

A composite score can hide critical regressions. For example, a 3% throughput gain does not offset p99 latency breaching SLO or RSS hitting the memory limit. Reports should keep metrics separate and specify which metrics are hard gates.

If numbers fluctuate widely, increase iterations and check for CPU throttling, GC noise, cache state, and downstream variance. Report medians, p95/p99, and appropriate dispersion rather than cherry-picking the best run.

## 12. Functional, Compatibility, and Security Testing Before Go/No-Go

Passing performance checks does not prove correctness. The candidate must pass a test suite matching the runtime and source changes.

### 12.1. Functional Regression

- Unit tests for business rules, rounding, date/time, serialization, and validation.
- Integration tests with databases, message brokers, caches, and HTTP dependencies.
- Contract tests for APIs and event schemas.
- Regression tests for idempotency, retries, timeouts, and transaction boundaries.
- Tests for large payloads, Unicode, timezones, locales, and edge cases.
- Tests for startup/shutdown, graceful termination, and readiness/liveness probes.

Compare baseline and candidate outputs on the same fixtures. For floating-point arithmetic or algorithms whose evaluation order changed, define business tolerances instead of demanding unnecessary bit-for-bit equality.

### 12.2. Concurrency and Lifecycle

If using `ScopedValue`:

- Concurrent requests must keep contexts isolated.
- Nested bindings must restore prior values accurately.
- Never store unsynchronized mutable context.
- Never assume executors or HTTP calls inherit context automatically.
- Cross-process trace context must still propagate via protocol/framework mechanisms.

If experimenting with preview Structured Concurrency, create dedicated tests for cancellation, timeouts, interruption, and subtask failures. Do not enable preview across all of production just to try one branch.

### 12.3. Crypto/Security

For the KDF API:

- Verify the algorithm and provider exist on the target runtime.
- Verify test vectors and interoperability with partner systems.
- Verify output lengths, salt, info, and key-purpose separation.
- Manage input keying material via KMS/HSM/secret manager.
- Never log secrets, raw keys, derived keys, or sensitive parameters.
- Define key rotation, revocation, and versioning.
- Never use HKDF instead of password hashing.
- Obtain security reviewer sign-off prior to production.

If there is no key derivation use case, mark the KDF API as `NOT_APPLICABLE`; do not add crypto code merely to prove a new feature was used.

### 12.4. Dependencies, Agents, and Native Code

Check:

- Dependency vulnerability scans and license policies.
- Bytecode readers, coverage agents, profilers, and APM agents.
- JNI/JNA, compression, and database drivers containing native components.
- Container image CPU architecture.
- Certificate stores, TLS providers, trust anchors, and crypto providers.
- Reflection, serialization, module access, and internal JVM flags.

Do not fix every error by adding blanket `--add-opens` or `--add-exports`. Identify which component relies on internal APIs, then upgrade or replace it if needed.

## 13. Risks, Mitigations, and Owners

Every risk must have likelihood, impact, an owner, and closure criteria. The table below is a template for the team to populate for the project.

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Annotation processor fails to run on JDK 25 | Compile misses generated sources | Declare processor paths explicitly; upgrade processors; clean build | Build owner |
| Agent/ASM cannot read class file version 69 | Tests/coverage/observability fail | Check compatibility, upgrade agents and bytecode readers | QA/SRE |
| Runtime container differs from build JDK | `UnsupportedClassVersionError` or missing APIs | Pin image digest, smoke test exact release image | Release owner |
| Preview API changes between JDKs | Build or runtime breaks on next upgrade | Isolate preview, feature flag, keep out of public APIs | Tech lead |
| Incompatible AOT cache | Startup skips cache or fails fast | Build cache per app/JDK/OS/CPU; production `auto` fallback; log load status | JVM owner |
| Unrepresentative training workload | Suboptimal warm-up profiles | Train with production-like request mix, regenerate periodically | Performance owner |
| Compact headers affect internal tooling | Agents/Unsafe offsets misread layout | Test with flag enabled, upgrade agents, remove hardcoded object offsets | JVM owner |
| High JFR method tracing overhead | Latency or event volume increases | Filter classes/methods, limit duration, measure overhead | SRE |
| KDF misused in key lifecycle | Key exposure or decryption failure | Security design review, KMS, key versioning, and interoperability tests | Security |
| Canary does not reflect peak traffic | Regressions surface only under heavy load | Test peak/burst, maintain capacity headroom, ramp rollout gradually | SRE |

Do not mark a risk "closed" merely because documentation exists. Require evidence that the mitigation was executed and tests passed.

## 14. Go/No-Go Criteria and Rollout Plan

Go/no-go must rely on thresholds agreed upon before reviewing results. The illustrative thresholds below must be tailored to the service's actual SLOs.

### 14.1. Technical Gates

| Gate | Illustrative GO condition | NO-GO condition |
|---|---|---|
| Build | Reproducible clean build on CI with pinned toolchain | Build depends on local JDK or unstable processors |
| Tests | Unit/integration/contract/security tests pass | Unexplained P0/P1 failures or functional regressions |
| Runtime | Smoke test passes on exact image and architecture | Container missing modules/native deps or startup fails |
| Security | No unresolved critical/high findings or unapproved exceptions | Unclear crypto/key lifecycle or blocking vulnerabilities |
| Latency | p95/p99 within SLO; regression vs. baseline within approved limit | Breaches SLO or unexplained regression |
| Throughput | Meets peak load demand with headroom | Misses capacity or shows increased CPU throttling |
| Memory | RSS/heap below limit with operational headroom | OOMKills, GC pressure, or memory limit approached |
| AOT | Cache valid, fallback works, measurable startup benefit if enabled | Cache incompatible or provides no meaningful benefit |
| Rollback | Rehearsed rollback to previous artifact/JDK | Cannot roll back within allowed time window |

For example, an organization might allow up to a 5% regression in p95/p99 if still within SLO. That is only an illustrative threshold; if SLO margins are tight, any regression may be a NO-GO.

### 14.2. Phased Rollout

```mermaid
flowchart TD
    A["Build candidate and sign artifact"] --> B["Test in staging on JDK25"]
    B --> C["Canary 5% traffic"]
    C --> D{"Metrics and error budget stable?"}
    D -->|No| R["Rollback to baseline image/JDK"]
    D -->|Yes| E["Increase to 25%"]
    E --> F{"SLOs, GC, memory, and downstream stable?"}
    F -->|No| R
    F -->|Yes| G["Increase to 50% then 100%"]
    G --> H["Monitor post-rollout and archive evidence"]
    R --> I["Open incident/change record, analyze root cause"]
```

Each phase needs an observation window long enough to cover startup, steady-state, batch, and peak windows if those flows exist. Do not ramp traffic just because a canary survived a few minutes.

### 14.3. Rollback Must Be Actionable

The rollback plan must specify:

- Previous image/JAR, digest, and previous JDK runtime.
- Previous JVM flag configuration.
- Which AOT caches to discard or regenerate.
- Whether database/event schemas are backward-compatible.
- How to drain traffic and restore replicas.
- Dashboards/alerts that trigger rollback.
- Who holds rollback authority and the maximum rollback duration.

If the change does not touch schemas or protocols, rollback is usually simpler. If data migrations are involved, design expand/contract and backward compatibility before rolling out the JDK.

## 15. Go/No-Go Decision Record Template to Complete

Use the following template as the conclusion of the dossier. Leave no placeholders when submitting for approval.

```text
UPGRADE DECISION RECORD

Service:
Owner:
Change ID:
Source commit:
Baseline JDK/vendor/build:
Candidate JDK/vendor/build:
Build tool + wrapper:
Target release:
Container image digest:
Target OS/CPU:

COMPATIBILITY
- Build:
- Compiler/toolchain:
- Annotation processors:
- Plugins/agents:
- Native dependencies:
- Runtime image:
- Preview/incubator APIs:

TEST RESULTS
- Unit:
- Integration:
- Contract:
- Security:
- Runtime smoke:
- Load/soak:
- Architecture matrix:

PERFORMANCE
- Startup p50/p95:
- Time-to-warmup:
- Throughput:
- p95/p99 latency:
- Error rate:
- Live heap/RSS:
- Allocation rate:
- GC pause:
- JFR findings:
- AOT cache result:
- Compact header result:

SECURITY
- KDF use case / N/A:
- Provider and algorithm:
- Key source and lifecycle:
- Vulnerability scan:
- Security reviewer:

ROLLOUT
- Canary percentage and duration:
- Alert/dashboard:
- Rollback artifact:
- Rollback command/runbook:
- Rollback owner:
- Known risks:

DECISION: GO / NO-GO / GO WITH CONDITIONS
Rationale:
Open issues:
Accepted exceptions:
Approvers:
Decision timestamp:
```

Attach a checksum manifest for the JAR, container image, AOT cache, and key evidence files. If sharing JFR recordings, check for sensitive data and scrub before placing them in shared storage.

## 16. Integrated Practice Exercises

### Exercise 1 — Establish the Baseline

For Commerce API running on JDK 21, create a manifest containing JDK, build tool, plugins, annotation processors, dependency tree, JVM flags, container digest, CPU/memory limits, and SLOs. Identify which evidence can be collected automatically from CI.

### Exercise 2 — Prove Compatibility

Upgrade the compiler/toolchain to JDK 25 and set `--release 25`. Verify clean build, generated sources, test engine, coverage agents, native libraries, and runtime container. Record every component requiring an upgrade.

### Exercise 3 — Classify Features

Create an `ADOPT`, `EXPERIMENT`, `DEFER`, `NOT_APPLICABLE` table for:

- Module Import Declarations.
- Flexible Constructor Bodies.
- Scoped Values.
- KDF API.
- Compact Object Headers.
- AOT cache.
- JFR Method Timing & Tracing.
- Structured Concurrency.
- Vector API.
- Stable Values/Lazy Constants.

Explain each feature's final, preview, or incubator status and your rationale.

### Exercise 4 — Investigate with JFR

Pick a hot method on the order creation path. Record `jdk.MethodTiming` and `jdk.MethodTrace` with a filter; open the recording in JMC; cross-check findings with CPU, monitor contention, database wait, and HTTP downstream latency. Measure recording overhead.

### Exercise 5 — Create an AOT Cache

Run a representative training workload, generate `commerce.aot`, then run a production-like workload with the cache. Compare startup, time-to-warm-up, early-session throughput, and training cost. Build separate caches for each JDK/OS/CPU target.

### Exercise 6 — Compact Object Headers

Run two identical JDK 25 candidates, one with `-XX:+UseCompactObjectHeaders` enabled and one at default. Compare live heap, RSS, GC, throughput, and p99. Check agents/tooling and record the decision to enable or leave disabled.

### Exercise 7 — KDF API

If the service has a subkey derivation use case, implement HKDF with `javax.crypto.KDF` along with test vectors and interoperability tests. Complete the threat model, key source, salt/info, output key length, rotation, and security review. If there is no use case, explicitly record `NOT_APPLICABLE`.

### Exercise 8 — Canary and Rollback

Produce a release candidate, run a 5% canary, and define dashboards and rollback triggers. Rehearse rolling back to the old image/JDK and record elapsed time, operator, affected data, and verification results.

### Completion Criteria

You complete this lesson when you can:

1. Clearly define baseline, target, and change scope.
2. Build a compatibility matrix across build JVM, compiler, test JVM, plugins, processors, and runtime.
3. Distinguish final, product-option, preview, and incubator features in JDK 25.
4. Select Java 25 features based on use cases rather than chasing a feature checklist.
5. Design controlled measurements with identical workloads and hardware conditions.
6. Use JFR Method Timing/Tracing to investigate methods and measure overhead.
7. Generate, load, and manage AOT caches matching application/JDK/OS/CPU.
8. Evaluate Compact Object Headers using heap, RSS, GC, and latency data.
9. Use the KDF API for its intended purpose with security review.
10. Deliver an evidence-backed go/no-go decision with owners, rollout gates, and a rollback plan.
11. Archive artifacts, logs, recordings, checksums, and configurations so others can reproduce the results.

## 17. References

1. [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): list of changes, final, preview, incubator, and runtime features.
2. [Oracle — Consolidated JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JDK 25 updates and patch releases.
3. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): `ScopedValue` final in JDK 25.
4. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status in JDK 25.
5. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): KDF API final in JDK 25.
6. [Java SE 25 API — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, and HKDF.
7. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simpler AOT cache creation workflow.
8. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles from training runs and warm-up.
9. [Oracle JDK 25 — `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): AOT cache modes, `AOTCacheOutput`, `AOTCache`, cache compatibility.
10. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): product option in JDK 25.
11. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): Compact Object Headers enabled by default in JDK 27.
12. [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalized API integrated in the JDK 28 Early Access branch.
13. [JEP 547 — Lazy Constants (Fourth Preview)](https://openjdk.org/jeps/547): subsequent preview status of Stable Values/Lazy Constants.
14. [JEP 548 — Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548): proposed for JDK 28; do not treat as a released API while only Proposed to Target.
15. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): method timing and invocation tracing.
16. [Oracle JDK 25 — JFR API package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings, thresholds, filters, and throttling.
17. [Oracle JDK 25 — `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): summary, view, print, scrub, and recording operations.
18. [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): AOT and runtime performance context.
19. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): JDKs for running Gradle and toolchains.
20. [Maven Compiler Plugin — `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): target language, bytecode, and APIs.
21. [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): annotation processing change requiring explicit configuration.
22. [JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/): changes to review when migrating applications to JDK 25.

> **Currency note:** Java 25 is an LTS release and is the target of this lab. ScopedValue, KDF API, module imports, compact source/instance main, flexible constructors, AOT ergonomics/profiling, and JFR Method Timing/Tracing are finalized in JDK 25. Structured Concurrency and Stable Values are preview; the Vector API is incubator. JDK 25's Stable Values was renamed to Lazy Constants starting in JDK 26, so do not use the old `StableValue` API as a new development direction. Compact Object Headers is a product option disabled by default in JDK 25 yet enabled by default in JDK 27. All deployment conclusions must rest on measurements from your exact vendor/build, architecture, container, and workload; a completed dossier does not imply production release approval.
