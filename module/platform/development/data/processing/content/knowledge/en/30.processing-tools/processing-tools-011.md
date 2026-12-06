# Verifying JDK, Framework, and Environment Compatibility Before Deployment

## 1. Why Must Compatibility Be Checked Before Release?

In the **DATA_PROCESSING** module, a Java pipeline may read data from files, databases, or message brokers; normalize, filter, transform, group, join, and aggregate results. A pipeline can pass on a developer's laptop yet fail in staging or production without a single line of source code changing. The root cause often lies in mismatches between the **JDK used to compile**, the **packaged frameworks/libraries**, and the **runtime environment**.

For example, a program using the Java Stream API to group orders runs fine on a developer's JDK 21 machine, while production only has Java 17. Or a batch job passes unit tests yet fails connecting to Kafka, JDBC, filesystems, or checkpoint stores due to connector version and environment differences. Therefore, version verification is a **pre-deployment release gate**, not a one-off `java -version` check.

After this lesson, learners will be able to:

- Inventory versions of the JDK, build tools, frameworks, libraries, and dependent services.
- Distinguish compile JDK, permitted Java language/API target level, and runtime JVM.
- Verify compatibility from bytecode down through libraries, connectors, OS, CPU architecture, and containers.
- Design a repeatable verification workflow for batch, streaming, and stateful data pipelines.
- Make **deploy / block deployment** decisions grounded in measured evidence.

## 2. Three Compatibility Layers to Reconcile

| Layer | Questions to Answer | Example Failure Cause |
| --- | --- | --- |
| **Build and Java language** | Which JDK runs the build? What bytecode version is emitted? What is the minimum Java API? | Compiled on Java 21 emitting Java 21 class files, while server runs Java 17. |
| **Frameworks and libraries** | Does the framework support the target Java? Are Spring, Gradle/Maven, JDBC drivers, Kafka clients, Spark/Flink, serializers, and transitive dependencies compatible? | Two libraries bring incompatible API versions, causing `NoSuchMethodError`. |
| **Runtime and data infrastructure** | What JVM runs inside the image/host? Do CPU, OS, memory, DNS, TLS, time zone, brokers, databases, and checkpoint stores align? | Batch works locally yet OOMs in a container or shifts dates due to time zone. |

These three layers depend sequentially on one another. Passing the build does not prove the framework boots; booting the framework does not prove the pipeline produces accurate data under load and state recovery.

```mermaid
flowchart LR
    A[Lock versions and config] --> B[Controlled build]
    B --> C[Check dependencies and bytecode]
    C --> D[Test on target runtime]
    D --> E[Test pipeline with real services]
    E --> F{Sufficient evidence?}
    F -- Yes --> G[Phased rollout and monitor]
    F -- No --> H[Block release, fix, and re-run]
    H --> B
```

## 3. Capture a Version Snapshot Before Changing Anything

Create a **compatibility inventory** for the exact commit and artifact slated for release. Record at least:

| Category | Information to Collect | Evidence Source |
| --- | --- | --- |
| Dev & CI Java | JDK vendor, feature version, patch level, `JAVA_HOME`, JVM used by build tool | `java -version`, `javac -version`, `./gradlew --version` or `mvn -version` |
| App Java level | Toolchain, `--release`/`maven.compiler.release`, class-file major version | Build config file, artifact inspection |
| Framework/build plugins | Framework version, BOM, Gradle wrapper/Maven, compiler plugins, annotation processors | Dependency tree, lockfile, build config, vendor support matrix |
| Data processing libraries | JDBC drivers, Kafka clients, serializers, Avro/Parquet, SDKs, Spark/Flink connectors if used | Dependency tree and per-version compatibility docs |
| Deployment runtime | Container/host Java, OS, CPU `amd64`/`arm64`, libc, CPU/RAM limits, env vars | Image details and commands executed **inside the deployment environment** |
| External services | Broker/DB versions; endpoints, TLS, permissions, schema formats | Deployment manifests and live connectivity tests |
| Data semantics | Time zone, locale, encoding, timestamp conventions, schema version, partitioning, ordering, checkpoints | Data contracts and canonical test datasets |

Example inspection commands (pick what matches your environment):

```bash
# Linux/macOS, run on dev machine, CI, and inside target image
java -version
javac -version                       # Only present in JDK, optional in JRE images
printf '%s\n' "$JAVA_HOME"
./gradlew --version                   # Gradle project
mvn -version                          # Maven project
uname -m                              # CPU architecture

# Run inside the built container to verify the actual JVM used
docker run --rm <image-name>:<tag> java -version
```

In Windows PowerShell, use `java -version`, `javac -version`, `$env:JAVA_HOME`, and `.\gradlew.bat --version`. Gradle/Maven commands only apply when those tools exist; JRE-only images typically lack `javac`. Never log passwords, tokens, connection strings, or full environment dumps into inspection logs.

**Note:** Running `java -version` on the build host does not represent the production container's JVM. A `Dockerfile` pointing to a different base image, an outdated Kubernetes manifest, or a server with multiple Java installations can cause runtime drift. Collect evidence directly from the artifact/image **that will actually be deployed**.

## 4. Distinguishing Build JDK, `--release`, and Runtime JVM

Java involves three distinct concepts:

1. **Build JDK:** the JDK executing the compiler and build tool, e.g., JDK 21 on CI.
2. **Target release/API:** the minimum Java version the application code is allowed to use, e.g., Java 17.
3. **Runtime JDK/JRE:** the JVM executing class files, e.g., Java 17 inside a container.

A newer JDK can usually compile for an older Java target via `javac --release N` within supported release ranges. This flag constrains syntax, bytecode, and standard library APIs simultaneously. Using only `-source N -target N` can still accidentally link APIs introduced in newer JDKs, failing on older runtimes.

The example below uses an API introduced in Java 21:

```java
public class ReleaseTrap {
    public static void main(String[] args) {
        Thread.ofVirtual().start(() -> System.out.println("Processing started"));
    }
}
```

When compiling on JDK 21, `javac --release 17 ReleaseTrap.java` fails because `Thread.ofVirtual()` is not part of the Java 17 API. This safeguard is essential when production runs Java 17, catching mismatches early in CI.

Common class-file major versions:

| Java | `.class` Major Version |
| --- | ---: |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |

If a Java 17 JVM loads a major version 65 class file, it fails and throws `UnsupportedClassVersionError`. The same error can come from **third-party dependency JARs** compiled for a newer Java version, even when application code used `--release 17`.

### Sample Configuration with Gradle

In `build.gradle` (Groovy DSL), when Java 17 is the minimum supported level:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

Gradle **toolchains** select the Java used for compilation; `options.release` enforces target API and bytecode. Also ensure the **Gradle wrapper and plugins** support the JVM launching Gradle itself; Gradle's runtime support matrix, toolchain support, and plugin compatibility are separate matrices. Check the official docs for your exact versions whenever changing JDK or Gradle.

### Sample Configuration with Maven

In `pom.xml`, when using a Maven Compiler Plugin supporting `release`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Pin verified versions of the Maven Compiler Plugin and build plugins, using Maven Toolchains or CI JDK selection when multiple JDKs exist. `mvn -version` reports **the Java running Maven**, which does not by itself prove which compiler/JDK a toolchain selects. Also verify the minimum Java required by frameworks and dependencies.

### Inspecting Actual Bytecode After Build

```bash
# Example when build outputs classes under build/classes/java/main
javap -verbose build/classes/java/main/com/example/processing/Job.class

# Look for line: major version: 61 (Java 17)
```

Adjust the class path to your actual artifact. Inspecting a single class is only a spot check: full confidence requires inspecting packaged/runtime dependency JARs, multi-release JARs, and dynamically loaded components. Never declare an entire artifact compatible based on the main class alone.

## 5. Reconciling Frameworks, Dependencies, and Connectors

Every framework publishes an **official support matrix** across framework versions, Java releases, libraries, and runtimes. Consult the exact docs for the version being released; never assume every version of Spring, Spark, Flink, Kafka clients, or JDBC supports every Java LTS release.

### Key Items to Reconcile

| Component | What to Verify | Common Risk |
| --- | --- | --- |
| Spring Boot / Spring Framework or other framework | Framework supports target Java; build plugins, auto-configuration, and starters align | Framework fails to boot, missing methods/classes, or namespace shifts. |
| Java Collections and Stream API | Java APIs used in `Stream`, `Collectors`, `CompletableFuture` exist in target release | Code compiles on newer JDK yet fails on older JVM. |
| JDBC / ORM | Driver supports JDK and target DB version; date/time types, transactions, connection pools | Connection failures, wrong type mapping, or transaction issues. |
| Kafka client / serializer | Client, broker, schema registry, and serializers align; configured security mechanisms supported | Unreadable messages, deserialization errors, continuous consumer rebalances. |
| Spark / Flink if used | Engine version, JDK, Scala binary version, connectors, and format libraries match | `ClassNotFoundException`, serialization errors, unrestorable checkpoints. |
| JSON / Avro / Parquet | Library and schema versions match stored/streamed data | Parse errors or silent semantic column shifts even though build PASSES. |
| Native libraries | OS, CPU, libc, and native binaries match runtime environment | `UnsatisfiedLinkError`, crashes, or corrupted compression/decompression. |

Execution process:

1. Identify the **actual** framework/runtime stack: plain Java, Spring Batch, Kafka Streams app, Spark/Flink job, or a combination.
2. Check official support docs for each component at its **exact version**, covering min/max Java, engine/broker/DB versions, and plugins.
3. Print the resolved dependency tree from the build tool to inspect actual versions resolved after BOMs and transitive dependencies.
4. Check for breaking changes: `javax.*` to `jakarta.*`, signature changes, serialization format shifts, JPMS reflective module access, SLF4J/logging bindings, and removed APIs.
5. Lock versions via dependency locking/lockfiles or equivalents; rebuild cleanly from the exact commit to verify.

```bash
# Pick commands matching your build tool
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency kafka-clients --configuration runtimeClasspath
mvn dependency:tree
```

Do not inspect only direct dependencies: transitive dependencies can pull an unexpected API version onto the classpath. Runtime `NoSuchMethodError` or `NoClassDefFoundError` indicates resolved dependencies, classpath/module path, and artifact contents must be audited.

**For distributed pipelines:** verify engine and connector versions on both client and cluster sides; inspect classloader isolation, state/checkpoint formats, and engine-documented upgrade paths. For connectors bundling native libraries, test directly on the worker nodes' exact OS/CPU.

## 6. Runtime Environment Directly Affects Data Results

Even when code and libraries align, a pipeline can produce wrong outputs or stall due to environment settings. Verify both **execution** and **data accuracy**.

| Environment Area | Pre-Deployment Checks | Pipeline Impact |
| --- | --- | --- |
| Container & CPU | Base image/JDK vendor, `amd64` vs. `arm64` architecture, libc; image digest and provenance | Native codecs/drivers fail to load; runtime differs from CI. |
| Memory & CPU | Container limits, heap, off-heap/direct memory, thread pools, GC, batch sizes | OOMs, GC pauses, slow batches, lagging streaming, or backpressure. |
| Network & TLS | DNS, routing, ports, CA certificates, TLS, IAM/credentials, cert rotation | Kafka/JDBC/storage connection or auth failures. |
| Time zone & locale | `user.timezone`, locale, charset, `Instant`/`OffsetDateTime` conventions, business time zone | Windowing shifts day boundaries, joins miss timestamps, number/date parse errors. |
| Files & storage | UTF-8 encoding, separators, paths, read/write permissions, disk capacity, retention | Lost intermediate files, unsaved checkpoints, CSV import errors. |
| Schema & data contract | Backward/forward compatibility, nullability, precision, column order, keys | Aggregation inaccuracies, deserialization failures, or dropped join rows. |
| State & recovery | Checkpoint paths, state formats, checkpoint intervals, idempotency, offset/commit strategy | Duplicates, dropped records, lost state on restart. |
| Load & throttling | Input rate, partition count, concurrency, timeouts, retries, backoff, queue sizes | Backpressure, queue overflow, retry storms against upstream sources. |

### Example: Time-Zone Bugs Without Crashing

Suppose a revenue report must group by **business day in Vietnam**. If development runs in `Asia/Ho_Chi_Minh` while the production container defaults to UTC, converting timestamps to `LocalDate` using the system default time zone assigns near-midnight transactions to the wrong day. Zero exceptions are thrown, yet daily revenue totals become inaccurate.

For timestamps, store absolute instants using `Instant` when appropriate, specify the business time zone in the data contract, and pass `ZoneId` explicitly:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public class BusinessDate {
    private static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    public static LocalDate fromEventTime(Instant eventTime) {
        return eventTime.atZone(BUSINESS_ZONE).toLocalDate();
    }
}
```

This snippet uses stable Java APIs and avoids relying on the host's default time zone. For streaming windows, also specify **event time vs. processing time**, watermarks, lateness, and late-data handling; identical JDKs across two environments do not guarantee identical window outputs if those settings differ.

### Example: Memory Limit Failures

A batch job reading an entire 5 GB file into a `List` before calling `stream().collect(...)` can exceed container RAM limits even though a developer workstation has plenty of memory. Audit heap, off-heap memory, worker counts, batch sizes, and intermediate structures. For large inputs, use chunked reading, streaming, storage-side aggregation pushdown, or a distributed engine. Run load tests under **actual container limits**, tracking peak RSS, heap, GC, throughput, latency, and backlog.

## 7. Designing a Verifiable Compatibility Matrix

You do not need to test every possible combination of versions; test the combinations **supported and slated for deployment**. Illustrative matrix for a pipeline reading JDBC, normalizing, and grouping with the Java Stream API:

| Configuration | Build JDK | Java Release | Runtime JVM | Framework / Driver | Preliminary Verdict |
| --- | --- | --- | --- | --- | --- |
| A — target environment | 17 | 17 | 17 | Per official matrix, versions locked | **Valid candidate**, must pass integration tests. |
| B — CI on newer JDK | 21 | 17 | 17 | All dependencies support Java 17 | **Potentially valid** if built with `--release 17` and all JARs run on Java 17. |
| C — bytecode too new | 21 | 21 | 17 | Any | **Block**: Java 17 cannot load Java 21 class files. |
| D — incompatible driver | 17 | 17 | 17 | Driver does not support target DB version | **Block** until compatible driver or DB is selected. |
| E — bad data config | 17 | 17 | 17 | Compatible | **Block** if time zone/schema breaks business accuracy. |

These rows are **hypothetical scenarios**, not an official support promise for any specific framework, JDBC driver, or database. Final decisions must rest on chosen versions, official documentation, and real test results.

Each verification entry should record: `component`, `expectedVersion`, `actualVersion`, `sourceOfTruth`, `testResult`, `owner`, and `timestamp`. Store the inventory alongside build ID, commit SHA, image digest, and test reports so operators can trace exactly what shipped.

## 8. Pre-Deployment Verification Workflow

### Step 1 — Lock the Baseline

Record minimum Java release, frameworks, Gradle/Maven wrapper, BOM, connector versions, engine/broker/DB versions, and base images. Review version deltas between the currently deployed release and the candidate release. If upgrading JDK, framework, and connectors together, structure tests so failures can be isolated.

### Step 2 — Clean Build and Inspect Artifacts

Build from the exact commit using the wrapper and controlled dependency resolution. Verify `--release`, class-file versions, manifests, bundled dependency JARs, and packaged resources. For apps using reflection, annotation processors, or native codecs, run smoke tests because major-version checks alone cannot catch those issues.

### Step 3 — Test on the Exact Target Runtime

Run the exact artifact/image slated for release using production-equivalent JDK, OS, CPU architecture, and resource limits. Verify startup, health/readiness, TLS handshakes, JDBC/Kafka/storage connectivity, DNS resolution, and configuration loading. You do not have to run directly in production to verify, but the test environment must faithfully represent behavior-affecting properties.

### Step 4 — Verify Pipeline Output Accuracy

Build a golden dataset with expected inputs and outputs, including:

- Valid, empty, duplicate-key, malformed-schema, bad-encoding, and unparseable records.
- Timestamps right before/after midnight, month rollovers, late events, and out-of-order records.
- Missing join keys, `null`s, high-volume groupings/aggregations, overflows, and rounding.
- Mid-run restarts; retries; source/sink faults; duplicates; checkpoint and offset recovery.
- Large batches or streaming load spikes to observe backlog, backpressure, and memory.

Compare outputs by **business values** (sums, counts, key sets, canonical checksums, allowed floating-point tolerances), not element iteration order when sources make no ordering guarantee. Also verify invariants such as `input = accepted + rejected` for fully classified pipelines, or equal monetary totals before/after normalization where business rules require it.

### Step 5 — Test Upgrades and Rollback

If the pipeline maintains state or alters schemas, test restoring a checkpoint from the prior release, reading older data, processing new events, and rolling back safely. Never assume checkpoints or state formats remain compatible across engine versions. For batches, establish safe rerun strategies, idempotency, and processing markers to prevent duplicate writes.

### Step 6 — Observable Rollout

Use phased/canary rollouts where suitable; monitor error rates, data-quality alerts, throughput, end-to-end latency, consumer lag, CPU/RAM, GC, retry counts, checkpoint success, and recovery duration. Pre-define halt thresholds, rollback steps, and handling for records produced during rollout. Data corruption issues may surface **after** the app reports healthy.

## 9. Common Failures and Isolation Guide

| Symptom | First Check | Typical Action |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Compare class/JAR major version with target JVM | Compile with appropriate `--release` or upgrade JVM per verified matrix. |
| `NoSuchMethodError`, `NoClassDefFoundError` | Dependency tree, BOM, runtime JARs, classpath | Resolve version conflicts, pin dependency tree, rebuild. |
| `InaccessibleObjectException` | Framework/library reflection on newer JDK; module access | Upgrade compatible library/framework; evaluate module opens only after assessment. |
| `SSLHandshakeException` | Truststore/CA, TLS protocol, hostname, cert expiry | Fix trust chain or TLS config for the environment. |
| `UnsatisfiedLinkError` | Native library, OS, libc, CPU architecture | Use matching binary/image and test directly on target runtime. |
| OOM or rising consumer lag | Heap + off-heap, container limits, batch size, concurrency, backpressure | Tune resources and processing strategy; re-run load tests. |
| Output drift without errors | Time zone, schema, ordering, nulls, precision, watermarks, retries | Run golden dataset; reconcile outputs against data contract. |
| Cannot restore checkpoint | Engine version, state format, serializer config, paths, permissions | Follow engine-supported state/checkpoint upgrade procedure; test rollback. |

**Investigation rule:** capture actual Java version, resolved dependencies, image digest, and active config before changing anything. Separate classloading errors, connectivity errors, resource errors, and data-logic bugs; each has distinct signatures and remedies.

## 10. Release Decision Checklist

Before promoting from *ready for test* to *ready for deployment*, verify each gate:

| Gate | PASS Condition | Minimum Evidence |
| --- | --- | --- |
| **JDK/bytecode** | Target JVM loads all bytecode and app APIs | Build logs, `--release` config, artifact check on target runtime. |
| **Framework/connector** | Vendor-supported combination; zero dependency conflicts | Official support matrix, BOM/lockfile, dependency report. |
| **Runtime** | Image/host has expected Java, CPU, memory limits, and OS | Image digest, actual `java -version`, resource manifests. |
| **Integration** | Connects to DB/broker/storage via TLS and proper permissions | Smoke/integration test results with secrets redacted. |
| **Data correctness** | Golden dataset, edge cases, and invariant checks PASS | Input/output reconciliation report and data-quality metrics. |
| **Load/recovery** | Meets load targets, error handling, retries, restarts, and checkpoints | Load test, failover/restore test, memory and lag telemetry. |
| **Rollout/rollback** | Monitoring thresholds, owners, and tested recovery plan exist | Release plan and rollback drill record. |

Only when every mandatory gate passes is the release eligible to deploy. If evidence is missing for any critical gate, its status is **unverified**, never assumed PASS.

## 11. Self-Check Exercise

**Scenario:** A team develops an order processing pipeline with the Java Stream API. CI runs JDK 21, the app sets `--release 17`, and production runs Java 17. After upgrading a serialization library, the app starts cleanly yet throws `UnsupportedClassVersionError` upon reading the first message; in another run, daily revenue totals drift without any exception.

Perform these steps:

1. Check the actual JVM version in the production image and the major version of the failing serialization JAR class.
2. Export the dependency tree to identify which JAR and dependency path pulled in the newer version.
3. Check the serialization library's Java 17 support matrix; pick a compatible version or propose upgrading the JVM after evaluating all frameworks.
4. Build a golden dataset with events near 00:00 `Asia/Ho_Chi_Minh`, clarify event time vs. processing time, and reconcile against expected totals.
5. Re-run integration tests inside the target image, test rollback/replay, and attach evidence to the release record.

**Analysis guide:** `--release 17` only protects code **compiled with that setting**; it does not rewrite bytecode inside third-party dependency JARs. `UnsupportedClassVersionError` when loading a library class indicates that dependency likely requires a newer JVM. Daily revenue discrepancies require checking time zones, timestamps, event-time windows, and data contracts — never conclude based on JDK version alone.

## 12. Key Takeaways

Compatibility verification for data processing systems must answer three questions together: **can the artifact run on the target JVM; do frameworks and connectors work with dependent services; are pipeline results accurate and recoverable under production settings?** A version table is only the starting point. Reliable release decisions require reproducible builds, verified support matrices, testing on representative environments, and concrete data-quality evidence.
