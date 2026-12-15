# Designing a Build Matrix, Regression Testing, and Performance Benchmarking Before Switching Over

> **Scope:** Java 27 — **Java 27 Upgrade and Compatibility** chapter. This lesson guides designing a **reproducible test matrix**, evaluating source/binary/behavioral compatibility, executing functional regression tests, and comparing performance before switching runtimes or toolchains to JDK 27. The core principle is **maintaining a baseline running on the current JDK, varying one factor in a controlled manner, applying quantitative pass/fail criteria, and preparing rollback**. All presented tools and APIs remain current; Java 27-specific changes are cross-checked against the **Oracle JDK Migration Guide 27**, release notes, and official tool documentation.

## 1. Why Not Just Change `JAVA_HOME` and Run Once?

A service may start up cleanly on JDK 27 yet still suffer from:

- A library invoking a removed API or exhibiting altered behavior.
- Test fixtures and build plugins unable to parse Java 27's class-file version.
- Code using deep reflection, JNI/FFM, or dynamic class loading behaving differently.
- Changes in date/time formatting, locales, timezones, TLS/certificates, or database queries.
- JSON, SQL, arithmetic, sorting, encoding, or HTTP rules diverging from baseline.
- p99 latency, GC pauses, or memory RSS shifting under high load.
- A package running on a developer laptop yet failing inside the production container.
- Monitoring, agents, profilers, or logging plugins failing while primary requests still return success.

Specifically, **three distinct compatibility dimensions** must be evaluated independently:

| Layer | Question | Example Failure |
| --- | --- | --- |
| **Source compatibility** | Does existing source compile under JDK 27's compiler and APIs? | Compile errors, type inference, or removed APIs |
| **Binary compatibility** | Do precompiled classes/JARs load and link on the JDK 27 runtime? | `NoSuchMethodError`, `NoClassDefFoundError`, `UnsupportedClassVersionError` |
| **Behavioral compatibility** | Under the same workload, does the system deliver contract-compliant outputs and performance? | Locale/HTTP path-matching changes, security defaults, timing/GC |

**Rule:** a green build **does not prove** runtime correctness; successful runtime startup **does not prove** business correctness; passing functional regressions **does not prove** latency/memory SLOs hold.

### 1.1. The Deliverable Must Be an Evidence-Backed Decision

After the evaluation campaign, the team needs:

1. A `JDK × build tool × OS/arch × dependency set × test suite` matrix showing actually executed cells.
2. An inventory of warnings, breakages, incompatible dependencies, and owners.
3. Unit, integration, contract, end-to-end, and security test reports.
4. Baseline vs. candidate performance metrics on identical workloads and infrastructure.
5. **Release gates** and stop/rollback thresholds agreed **prior to measurement**.
6. Archived artifacts, flags, locked dependency versions, and measurement outputs sufficient for reproduction.
7. Decision: **GO**, **NO-GO**, or **GO WITH CONDITIONS** with documented risks.

Never use "it works on my machine" as an upgrade sign-off record.

## 2. Scope the Changes Before Building the Matrix

A single "Java upgrade" can change several components at once. Distinguish:

~~~text
                  CURRENT STATE
  Source code ─── Dependency graph ─── Build plugins
       │                  │                   │
       ▼                  ▼                   ▼
  javac release       Framework/ORM       Maven/Gradle
       │                  │                   │
       └───────── Build artifact ─────────────┘
                              │
                              ▼
                 Runtime JDK + VM flags
                              │
                              ▼
                    OS/CPU/container
                              │
                              ▼
                DB, network, TLS, external APIs
                              │
                              ▼
                  Observed behavior/metrics
~~~

Every additional concurrent change makes attributing a regression harder. Therefore, **separate phases over time**:

- **R0 / Baseline:** currently running artifact, current JDK, current dependencies, and current flags.
- **R1 / Runtime-only:** **the exact bytecode/JAR of R0** running on JDK 27. Do not upgrade major framework versions simultaneously unless forced.
- **R2 / Rebuild-only:** recompile with the JDK 27 compiler/toolchain, keeping comparable source logic and dependency sets, running on JDK 27.
- **R3 / Compatibility fixes:** apply necessary library/build/flag updates with an isolated changelog; re-run full test and performance suites.
- **R4 / Adoption (optional):** adopt new Java 27 language/library features. This is a separate project and **not required** to complete runtime migration.

**Oracle JDK Migration Guide 27 recommends running the application on the new JDK before recompiling**, then updating libraries, compiling, and analyzing dependencies iteratively. This isolates binary/runtime compatibility issues from compile-time issues.

### 2.1. Do Not Assume the Previous Java Version Is Java 21

Examples here use **JDK 21 as a baseline** because it is a common milestone, though you may substitute JDK 17, 25, or 26 matching your real system. The matrix must record **exact patch level, vendor, and runtime options**, not simply "21" or "27."

JDK 27 is a 6-month cadence release, **not** a new LTS release across all vendors. Support lifecycles and security-patch windows vary by vendor and distribution. Before production cutover, verify your organization's vendor support policy and subsequent upgrade roadmap.

## 3. Capture an Inventory Before Measuring

### 3.1. Mandatory Data to Record per Service

| Category | Required Data |
| --- | --- |
| Runtime | `java -version`, vendor/build, `JAVA_HOME`, GC, JVM flags, security properties |
| Build | Maven/Gradle/Wrapper version, compiler/toolchains, plugin versions, annotation processors |
| Artifact | Commit SHA, artifact coordinates, hash, `--release`/major version, packaging |
| Dependencies | Direct/transitive JAR versions, JNI/native libs, agents, frameworks, JDBC drivers |
| Platform | OS, architecture, CPU model/quota, RAM/cgroup limits, container base image |
| Traffic | Arrival rate, concurrency, peak/steady workload, request/response sizes |
| Storage/IO | DB topology, connection pools, filesystem, TLS, DNS, downstream timeouts |
| Tests | Unit, integration, end-to-end, contract, concurrency, localization, security |
| Observability | Metric names, JFR/GC logs, tracing sampling, latency histograms |
| Rollback | Path back to old runtime, database schema compatibility, deployment strategy |

This data forms the **input to the comparison**. If baseline and candidate run under different CPU quotas or database datasets, a 5% latency difference is rarely trustworthy.

### 3.2. Commands to Confirm JDK and Environment

On the exact target host or container under test:

~~~bash
java -version
javac -version
jcmd -l
~~~

Inspect **the live process** while the server is running:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

Caution: `VM.command_line`/`VM.system_properties` may expose internal URLs, tokens, or secret system properties. Do not publish raw output to public issues or CI artifacts; apply masking and access controls.

If `jcmd` is absent in a minimal runtime image or container, use an appropriately authorized JDK diagnostic tool, a startup JFR recording, or existing metrics. **Never** infer the live runtime from a `java` binary on a developer's `PATH`.

### 3.3. Hold Inputs, Datasets, and Workloads Constant

The baseline record should store:

- Git commit/tag and artifact checksums.
- Dependency lockfile / effective dependency tree.
- Random generator seeds and test dataset generation instructions.
- API fixtures, serialized payloads, DB schema/migrations.
- Traffic replay distribution (methods, sizes, hot/cold keys, think time).
- A **justified** JVM flags table — never copy obsolete flags across releases.
- Measurement location and timestamp, patch versions, OS/kernel/container cgroup quotas.

Never embed credentials or unauthorized production user data into benchmark suites. Generate synthetic data or properly sanitized copies.

## 4. Designing a Minimum Compatibility Matrix

A good matrix is **deliberate**. You do not need every theoretical combination, but you must cover variations capable of affecting deployment.

### 4.1. Phased Progression Matrix

| Cell ID | Compiler/toolchain | Build artifact | Runtime | Goal |
| --- | --- | --- | --- | --- |
| **M0** | Current JDK, e.g., 21 | Old artifact A | JDK 21 | **Baseline**: establish current behavior and metrics |
| **M1** | **No rebuild** | **Exact artifact A** | **JDK 27** | Verify binary + runtime/behavioral compatibility |
| **M2** | JDK 27, `--release 21` if source/API allows | Artifact B | JDK 21 | Verify **backward compatibility** if old runtime remains supported |
| **M3** | JDK 27, `--release 21` | Artifact B | JDK 27 | Isolate new-compiler effects from old target |
| **M4** | JDK 27, `--release 27` | Artifact C | JDK 27 | Target state after rebuild |
| **M5** | JDK 27 + upgraded dependencies/plugins | Artifact D | JDK 27 | Validate required compatibility fixes |

Letters `A/B/C/D` are **matrix artifact labels**, not an assumption that artifacts differ if compilers emit identical bytecode. Each artifact must track its checksum and commit/dependency set.

**Note:** if releases must still run on JDK 21, `--release 27` emits class files at major **71**, which **cannot** run on a Java 21 JVM (major **65**). Cell `M2` matters whenever both runtimes remain supported, whereas `M4` is valid only once deployment permits a Java 27 runtime.

### 4.2. OS and Architecture Matrix

| Platform | Minimum Cells to Pick | Reason |
| --- | --- | --- |
| Production-like Linux x86-64 container | M0/M1/M4/M5 | Base image, cgroups, native libs, TLS |
| Linux AArch64 if used in production | M1/M4/M5 | Native artifacts, CPU architecture, and JIT |
| Windows desktop/server if deployed | M1/M4 | Filesystem, process behavior, timezone, paths |
| macOS if a supported product platform | M1/M4 | Signing, native libraries, and runtime |
| Ephemeral CI runner | M0/M1/M4 | Reproducibility, toolchain resolution, reports |
| Custom `jlink` image | M4/M5 on **the linked image** | Runtime lacks modules/services compared to a full JDK |

Do not add unsupported OSes needlessly; conversely, **never omit** a production platform simply because Linux unit tests passed.

### 4.3. Prioritizing to Avoid Combinatorial Explosion

Instead of taking the Cartesian product of every dependency version × JDK × OS × GC × workload:

1. **Gate 1:** run M0 and M1 on the primary platform.
2. **Gate 2:** run M2/M3 if backward compatibility is required.
3. **Gate 3:** run M4 and M5 on the primary platform, then expand to remaining production OS/arch targets.
4. **Gate 4:** expand to GC options, JVM flags, and high-risk external systems.
5. **Gate 5:** only then run canary trials with live traffic.

**Pairwise coverage** helps for secondary combinations, yet **cannot replace** high-risk critical-path cells (JDBC/native/crypto/runtime images).

## 5. Encoding the Matrix as Actionable Data

The matrix should live in documentation or CI configuration with clear cell names and expected outputs. **Illustrative** YAML example (not literal syntax for GitHub Actions/GitLab CI):

~~~yaml
migration:
  targetJdk: "27"
  referenceRuntime: "21"
  platform: "linux-amd64"
  codeRevision: "REPLACE_WITH_COMMIT_SHA"
  workloadProfile: "replay-v1"
  cells:
    - id: M0
      compiler: "21"
      release: "21"
      runtime: "21"
      artifact: "baseline-A.jar"
      suites: [unit, integration, contract, smoke]
    - id: M1
      compiler: "21"
      release: "21"
      runtime: "27"
      artifact: "baseline-A.jar"
      suites: [unit, integration, contract, smoke, performance]
    - id: M4
      compiler: "27"
      release: "27"
      runtime: "27"
      artifact: "candidate-C.jar"
      suites: [unit, integration, contract, smoke, security, performance]
  gates:
    functionalRegressions: 0
    unresolvedCriticalVulnerabilities: 0
    p95LatencyRelativeMax: 1.05
    p99LatencyRelativeMax: 1.10
    throughputRelativeMin: 0.97
~~~

Values `1.05`, `1.10`, and `0.97` are **illustrative thresholds**, not universal Java 27 SLOs. Agree upon concrete limits with service owners based on baseline variance, risk tolerance, and business requirements before running benchmarks.

Also record **PASS/FAIL/SKIP**, test report URIs, environments, SHAs, compiler/daemon/toolchain versions, approvers, and reasons for any SKIP. Never mark a cell "PASS" when **it has not run**.

### 5.1. Skipped Cells Must Never Be Treated as Passing

If a CI runner cannot supply JDK 27 or a driver lacks support:

~~~text
M4 / linux-arm64 / integration-db = BLOCKED
Reason: JDBC native library for ARM64 unavailable
Owner: data-platform
Decision: NO-GO for ARM64 deployment
~~~

**BLOCKED** differs from both **FAILED** and **PASS**. Unverified risk does not vanish just because another platform's build turned green.

## 6. Verifying Build Tools and Compilers Before Running the Matrix

Swapping the runtime JDK and swapping the compiler are distinct actions; record both.

### 6.1. Maven: Compiler `--release` vs. JVM Running Maven

In `pom.xml`, a typical Java 27 compilation configuration:

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Requires a maintained Maven Compiler Plugin version verified compatible with JDK 27. **Setting `release=27` does not download JDK 27 automatically.** Run `mvn -version` to verify which Java version runs the Maven process; if your organization uses Maven Toolchains, verify which JDK the compiler plugin actually resolves.

Verification commands:

~~~bash
mvn -version
mvn --batch-mode --no-transfer-progress verify
~~~

`verify` executes **configured** checks/plugins; it does not prove the project actually contains integration or performance suites.

If the artifact must stay Java-21 compatible, set:

~~~xml
<maven.compiler.release>21</maven.compiler.release>
~~~

and compile with a compiler recent enough to support `--release 21`, while running tests on **both** JDK 21 and JDK 27 runtimes. Never change `release` and skip backward-compatibility testing.

### 6.2. Gradle: Confirming the Java 27 Compatibility Matrix

Per the **Gradle Compatibility Matrix (9.9.2)**, **Gradle 9.8.0 and above** support Java 27 for both **toolchains** and **running Gradle**. Gradle 9.8.0 was released on 24/09/2026; prefer the current team-approved patch release rather than defaulting to the very first release.

In `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
}
~~~

If Java 21 API/class-file targets remain required, keep toolchain 27 while changing `options.release = 21` and testing on runtime 21. **Gradle toolchain 27** selects the compiler; **`options.release`** controls source/API/classfile targets. They are not the same setting.

Verify with:

~~~bash
./gradlew --version
./gradlew --no-daemon clean build
~~~

On Windows PowerShell, use `.\gradlew.bat`. If the JDK toolchain is not installed or provisioned, builds can fail before compilation starts. If the project uses annotation processors, Kotlin/Groovy/Scala plugins, or bytecode instrumentation, verify **every plugin** supports Java 27; Gradle core compatibility **does not guarantee** third-party plugin compatibility.

### 6.3. Avoid Changing Multiple Factors Simultaneously

| Step | JDK | Build tool | Framework/dependencies | Goal |
| --- | --- | --- | --- | --- |
| Baseline | Current | Current | Current | Confirm current state |
| Runtime-only | **27** | No rebuild | **Unchanged** | Observe runtime compatibility |
| Build tool upgrade | 27 | Compatible version | Upgrade only as needed | Isolate build engine failures |
| Library fixes | 27 | Stabilized | Target upgrades | Observe ABI/behavior |
| Optimization | 27 | Stabilized | Stabilized | Measure performance post-correctness |

Sometimes a framework must be upgraded first just for the app to boot on Java 27. In that case, log the **dependency change set**, keep intermediate sub-baselines, and avoid blaming every delta on the JDK.

## 7. Verifying Artifacts, Dependency Graphs, and Class-File Versions

Before running the regression suite, know **which exact artifact** and **which dependency set** enter each matrix cell.

### 7.1. Inspecting Exact Class Files

~~~bash
jar --list --file app.jar
javap -verbose path/to/Main.class
~~~

In `javap -verbose` output, locate `major version`:

| Java target | Class-file major |
| --- | ---: |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |
| 26 | 70 |
| **27** | **71** |

A class file at major **71** will not run on JVM 21 merely because the source uses no Java 27 language features. **`--release 21`** is the proper compilation mechanism for source/classfile/API compatibility when supporting runtime 21. For multi-module artifacts or multi-release JARs, inspect **each variant** actually selected by the runtime.

### 7.2. Analyzing JDK Internal APIs

~~~bash
jdeps --jdk-internals --multi-release 27 app.jar
~~~

If the app has third-party dependencies:

~~~bash
jdeps --multi-release 27 --class-path "lib/*" --jdk-internals app.jar
~~~

Example command for Unix shells (quoting classpath prevents premature shell expansion). On Windows, `"lib/*"` also works to match all JARs in that folder. `jdeps` detects **static** references to internal JDK APIs; it **cannot find all reflection**, native invocations, or class names supplied solely via config files.

Do not treat `--add-opens`/`--add-exports` as permanent fixes for continued use of unsupported internal APIs. If a legacy framework requires temporary flags, record owner, rationale, and removal date; prioritize upgrading to a library version using supported APIs.

### 7.3. Scanning Deprecated and For-Removal APIs

~~~bash
jdeprscan --for-removal --class-path "lib/*" app.jar
~~~

`jdeprscan` scans Java SE APIs marked deprecated for removal. It **does not** scan deprecations in third-party libraries outside the JDK and **cannot** detect all indirect invocations. Supplement it with static analysis and vulnerability checks from your current toolchain.

If the scan reports missing classes:

- Recheck `--class-path`, modular dependencies, and JAR versions.
- Do not mark results "clean" when the scanner lacked complete inputs.
- For modular apps, use module-path options per `jdeprscan --help` in JDK 27.

### 7.4. Dependency Resolution Is Test Data

With Maven:

~~~bash
mvn -version
mvn dependency:tree
mvn help:effective-pom
~~~

With Gradle:

~~~bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency slf4j-api
~~~

Upgrading a plugin or framework can shift transitive dependencies, security providers, or JDBC drivers. If the JDK stays fixed while the dependency graph changes, **differences cannot be attributed solely to the JDK**.

When archiving a baseline, save `group:artifact:version`, checksums, repository provenance, and the runtime dependency graph. If bytecode generators or coverage instrumentation plugins are active, record their versions too to separate plugin bugs from Java 27 bytecode issues.

## 8. Java 27 Changes to Add to Your Regression Checklist

Not every application is affected by all of these changes. Pick tests matching APIs, frameworks, and flags **actually used**, rather than mechanically adding every check to every system.

### 8.1. Specific JDK 27 Changes

| Change per Java 27 Release Notes | Recommended Test Group | Remediation |
| --- | --- | --- |
| Removal of `-noverify`, `-Xverify:none`, `-verifyremote`, and `-noclassgc` | **Startup smoke** and full JVM argument audit | Remove unsupported flags; do not bypass verification |
| Removal of experimental **JVMCI** and associated modules/flags | Startup/agent/JIT-plugin compatibility | Upgrade or remove integrations tied to internal JVMCI |
| `java.locale.useOldISOCodes` has no effect | Locale/language-tag tests | Use current standard codes (`he`, `yi`, `id`) |
| JDK `HttpServer` changes path matching from **string-prefix** to **path-prefix** | Routing/authz boundary tests | Verify `/foo` differs from `/foobar`; do not rely on old behavior |
| Updated CLDR/locale data and timezone database | Date, currency, locale, DST formatting/parsing | Match contract expectations and record tzdb version |
| **Compact Object Headers enabled by default** in HotSpot (JEP 534) | Heap/RSS/GC, tool/agent compatibility | Compare memory and profiler/agent behavior |
| G1 changed default `MinHeapFreeRatio`/`MaxHeapFreeRatio` | Heap resizing/GC regressions | Record GC options and measure under workload |
| Warnings on deep reflection mutating `final` fields | Serialization/ORM/DI/reflection tests | Fix library/code; avoid blanket warning suppression |

These examples are verified against the **Oracle JDK 27 Migration Guide and Release Notes (September 2026)**. Patch updates may introduce additional fixes or changes; therefore, record the **full runtime version** in your matrix, not just feature version `27`.

### 8.2. Startup Smoke Tests with Existing Flags

First step after switching JDKs:

~~~bash
java -version
java -XshowSettings:properties -version
java -jar app.jar
~~~

`java -jar app.jar` is an **example for an executable JAR with a `Main-Class` and appropriate runtime dependencies**. For modular launches, use `java --module-path ... --module module/main`; for containers or framework launchers, run the exact real entrypoint.

When the JVM fails to start:

- Check for `Unrecognized VM option` before debugging Java source.
- Inspect service managers, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and container environment variables.
- Avoid changing GC, heap, agents, and runtime simultaneously just to silence warnings.
- Remove deleted flags rather than hunting for another flag to "disable verification."

### 8.3. HTTP Path Contract Example

If using the **JDK built-in `com.sun.net.httpserver.HttpServer`**, test paths with similar prefixes:

| Declared Context | Request Path | Routing Result to Verify on JDK 27 |
| --- | --- | --- |
| `/api` | `/api` | Matches corresponding context |
| `/api` | `/api/orders` | Matches corresponding context |
| `/api` | `/apix` | Does **not** match merely by string prefix |
| `/admin` | `/administrator` | Does **not** match merely by string prefix |

These rows illustrate the **path-prefix matching** change. If your app uses Netty, a Servlet container, or another routing framework, **do not mechanically apply** JDK `HttpServer` changes to them. Regardless of framework, authorization tests should always verify overlapping paths to avoid security bugs.

### 8.4. `final` Fields and Reflection

If an ORM/serializer/DI framework uses deep reflection to mutate `final` fields, Java 27 may warn to prepare for stricter future enforcement. Do the following:

1. Run integration tests on a **currently supported framework release**.
2. Capture warning stacks and involved APIs.
3. Prefer constructors, records, and supported instantiation hooks instead of mutating `final` fields.
4. Use scoped exemption flags under **JEP 500** only when a library genuinely requires them and the organization accepts the risk.
5. Never treat `--add-opens` as a permanent promise that all `final`-field mutations will remain permitted.

### 8.5. Do Not Mix Preview Features into Mandatory Migration

Java 27 has its own **preview** features. They are never required to run existing artifacts on JDK 27. If the team wishes to test preview features:

- Isolate a separate branch/matrix.
- Compile and run with `--enable-preview` matching the target release.
- Never ship preview class files into default production apps without a lifecycle management policy.
- Never assume Java 27 preview bytecode behaves identically on JDK 26 or JDK 28.

The goal of this lesson is a **safe transition**, not forcing source onto non-final features.

## 9. Building a Multi-Layered Regression Testing Strategy

A trustworthy test suite checks everything from isolated logic up to full-system behavior.

| Test Layer | What It Catches | Examples |
| --- | --- | --- |
| Compile/API checks | Source/API/annotation-processor incompatibilities | `javac --release`, build plugins |
| Unit tests | Deterministic logic, edge cases | Parsing, arithmetic, mapping, validation |
| Component tests | Multi-class/module interactions with test doubles | JSON serializers, cache logic |
| Contract tests | Request/response/event schema compatibility | HTTP DTOs, Kafka/AMQP schemas, Protobuf |
| Integration tests | Library ↔ DB/broker/TLS/filesystem | JDBC transactions, connection pools, TLS handshakes |
| End-to-end tests | Real user flows across services | Login → create order → retrieve |
| Concurrency tests | Locking, ordering, races/deadlocks, cancellation | Executors/virtual threads, transactional retries |
| Migration-specific tests | JDK 27 changes actually impacting the app | Locale, built-in `HttpServer`, JVM flags, reflection |
| Security tests | TLS, certificates, authz, crypto providers | HTTPS, token verification, path traversal |
| Performance tests | Throughput, latency, memory, GC, CPU | Replay workload at representative load |
| Resilience tests | Timeouts/retries/partial failures/rollback | DB outages, downstream errors, restarts |

**Define pass criteria before running:** test assertions must encode business-expected outcomes, rather than capturing arbitrary snapshots from the current runtime.

### 9.1. Prioritize by Risk Level

High-priority areas for backend services typically include:

- Monetary values, taxes, rounding, and `BigDecimal`.
- Date/time parsing, DST, timezone conversions, and UTC storage.
- Serialization, reflection, dependency injection, polymorphic DTOs.
- TLS, certificate chains, truststores, and authentication.
- SQL transactions, JDBC drivers, isolation, unique constraints.
- HTTP request paths, proxy headers, and authorization.
- Background jobs, schedulers, retries, virtual threads, and interruption.
- Native libraries/FFM/JNI, instrumentation agents.
- Custom `jlink` runtime images and service providers.

For a pure CLI app with no DB/network, skipping DB tests makes sense — yet you must still verify file encoding/paths, runtime packaging, and I/O behavior.

## 10. Writing Assertions That Stay Stable Across Runtimes

A good regression test relies on **contractual guarantees** rather than unspecified details.

### 10.1. Unit Test Example with JUnit Jupiter

Assuming the module declares `org.junit.jupiter:junit-jupiter` and a compatible test engine/plugin in Maven/Gradle; this example **does not manage dependencies**. File `src/test/java/com/example/MoneyContractTest.java`:

~~~java
package com.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.math.RoundingMode;
import org.junit.jupiter.api.Test;

final class MoneyContractTest {
    static BigDecimal roundCurrency(BigDecimal value) {
        if (value == null) {
            throw new IllegalArgumentException("value");
        }
        return value.setScale(2, RoundingMode.HALF_EVEN);
    }

    @Test
    void roundsUsingExplicitPolicy() {
        assertEquals(new BigDecimal("2.34"),
                roundCurrency(new BigDecimal("2.345")));
        assertEquals(new BigDecimal("2.36"),
                roundCurrency(new BigDecimal("2.355")));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> roundCurrency(null));
    }
}
~~~

Why this works well:

- Uses `BigDecimal`'s string constructor rather than binary `double` for exact expected currency values.
- Specifies an explicit `RoundingMode`.
- `assertEquals` compares both value **and scale** on `BigDecimal`, so the example enforces scale `2`.
- Running the same test on baseline and candidate yields a comparison independent of OS scheduling.

### 10.2. Do Not Assert Directly on Inherently Variable Outputs

Never use these as exact snapshots unless mandated by contract:

- Iteration order of `HashMap`/`HashSet`.
- `Object.toString()` containing identity hashes; memory addresses.
- Thread names/IDs or scheduler execution timing.
- Unmocked `System.currentTimeMillis()` or `Instant.now()` values.
- JVM stack traces across line numbers or different printing methods.
- Unpinned default locales/timezones.
- JSON object key ordering when the schema leaves key order unspecified.

**Normalize** only aspects outside the contract: compare JSON objects structurally, sort set-like collections, inject a `Clock` in time logic, and pass explicit `Locale`/`ZoneId` when business rules require them.

However, **never normalize away a real regression**. If the contract mandates an exact `createdAt` field or specific sort order, assert them strictly per contract.

### 10.3. Regressions Around Time and Timezones

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class TimeContract {
    public static ZonedDateTime displayInVietnam(Instant instant) {
        return instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
    }
}
~~~

For fixed-timezone business logic, feed deterministic `Instant` inputs and assert expected calendar fields. For locale-sensitive formatting, pass explicit `DateTimeFormatter.withLocale(...)` and `withZone(...)`.

**Distinguish two types of change:**

1. Unexpected formatting/parsing behavior shift → regression to fix.
2. Legitimate timezone/CLDR update reflecting new laws or standards → possibly an **intended** change; review contracts and golden fixtures before declaring failure.

## 11. Creating Golden Tests and Contract Fixtures

A **golden test** stores inputs and expected outputs approved by business owners, for example:

~~~text
fixtures/
  requests/
    create-order-valid.json
    create-order-invalid.json
  expected/
    create-order-success.json
    create-order-validation-error.json
  events/
    order-created-v2.json
~~~

This fixture layout is illustrative; Workers must not create extra files at those paths.

### 11.1. Comparison Strategy

- Replay identical inputs against both baseline and candidate.
- Compare response status codes, critical headers, body schemas, and error codes.
- On event streams, check schema/version/key/ordering contracts.
- For DB writes, inspect final database state and side effects, not just HTTP `200`.
- When formats permit arbitrary key ordering, use structural JSON comparison.
- When responses include non-deterministic timestamps/UUIDs, inject deterministic clocks/ID generators in tests.
- Cover **positive cases**, **negative cases**, and **security boundary cases**.

### 11.2. Migration Must Not Silently Alter Contracts

An application that merely upgrades the JDK yet changes an endpoint response from `200` to `201`, alters an error JSON schema, or changes rounding policy has introduced a behavioral regression, unless explicitly requested and approved separately.

Acceptance rule:

~~~text
Identical input + data + configuration
           │
           ▼
Baseline JDK → expected contract
Candidate JDK → observed contract
           │
           ▼
If different:
  ├─ Bug regression → BLOCK
  ├─ Intentional change + approved versioning → ACCEPT separately
  └─ Environment/test artifact issue → FIX TEST/INFRA
~~~

Never make tests pass by overwriting expected outputs with unreviewed candidate outputs.

## 12. Integration Tests: DB, TLS, Services, and Native Libraries

### 12.1. Database/JDBC

The matrix must test **the exact JDBC driver and database version** used in production:

- Connection pool acquisition, validation, and release on errors.
- Prepared statements, batch operations, transaction commits/rollbacks.
- Isolation/locking, deadlock retries, idempotent writes.
- Query timeouts and cancellation behavior.
- Driver class loading, service provider discovery, and native dependencies if any.
- Concurrent requests/virtual threads contending on a bounded pool.
- Schema migration forward/backward compatibility during canary/rollback.

Changing the JDK **does not automatically upgrade the DB schema**, though it may force upgrading the ORM or JDBC driver — in which case add a matrix cell isolating dependency changes.

### 12.2. TLS, Truststores, and Security

Verify:

- HTTPS mutual TLS / one-way TLS, CA chains, hostname validation.
- Algorithms, providers, keystores/truststores, and expired-certificate behavior.
- Client ↔ downstream protocol negotiation.
- Token signing/verification and cipher modes.
- `java.security` and `jdk.tls.disabledAlgorithms` settings if relied upon.
- FIPS/native security providers when used by the organization.

Never disable certificate validation or weaken crypto policies just to turn regression tests green. If JDK 27 blocks a weak algorithm, treat it as security compatibility work rather than a false alarm.

### 12.3. Native/JNI/FFM and Agents

This is a high-risk area because it depends heavily on implementation and platform:

- JNI/native/JNA/FFM library versions and ABIs.
- Profilers, bytecode agents, and instrumentation.
- Bytecode generation by ORM/proxy/mocking frameworks.
- Reflection/module `opens` per contract.
- Runtime image modules and service providers.
- Container base OS, architecture, `libc`, and native dependencies.

An older agent might boot yet corrupt profiling/coverage results or add significant overhead. Record agent versions alongside the JDK and measure with **agents enabled just like production**, not on a bare JVM.

## 13. Concurrency, Lifecycle, and Stability Testing

A Java upgrade can shift thread scheduling, JIT, or GC timing without violating semantics. Tests built around arbitrary sleeps or assumed interleavings are inherently flaky.

### 13.1. Test Conditions Rather Than Fixed Sleeps

Avoid:

~~~java
// Flaky test pattern:
// startWorker();
// Thread.sleep(200);
// assertEquals(1, sharedCounter.get());
~~~

Instead, use `Future.get()`, `CountDownLatch`, test clocks, or synchronization primitives to await contractual completion.

Java SE example without JUnit:

~~~java
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrencySmoke {
    public static void main(String[] args) throws Exception {
        var count = new AtomicInteger();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var tasks = new ArrayList<Future<?>>();

            for (int i = 0; i < 1_000; i++) {
                tasks.add(executor.submit(() -> {
                    count.incrementAndGet();
                    return null;
                }));
            }

            for (Future<?> task : tasks) {
                task.get(); // surface exceptions thrown inside tasks
            }
        }

        if (count.get() != 1_000) {
            throw new AssertionError(count.get());
        }
        System.out.println("PASS");
    }
}
~~~

This snippet uses virtual threads introduced in Java 21; if the baseline JDK is **older than Java 21**, the identical sample cannot run on baseline and needs an equivalent test using a suitable executor. Its purpose is **verifying task lifecycle and synchronization**, not benchmarking throughput.

### 13.2. What to Stress Under Load

- Lock contention, deadlocks, and repeated retries.
- Thread interruption, task cancellation, timeout propagation.
- Executor shutdown and graceful service shutdown.
- Connection pool exhaustion and memory pressure under high task concurrency.
- `ServiceLoader`, context propagation, and `ThreadLocal` assumptions.
- Background scheduled tasks, batch jobs, and retries.
- Virtual-thread pinning around native/foreign calls (inspect JFR on JDK 27).

In Java 27, **do not assume `synchronized` pins virtual threads** as warned in JDK 21–23 advice: JEP 491 eliminated typical intrinsic-monitor pinning in JDK 24. Still, contention, native blocking, and concurrency coordination bugs can still occur.

## 14. Performance: Measure System Capacity, Not Just a Single Function

A program can be functionally accurate on JDK 27 yet consume more CPU/RAM or show worse tail latency. Separate **performance** into tiers:

| Measurement Tier | Example Metrics | What It Answers |
| --- | --- | --- |
| Microbenchmark | Nanoseconds/op, operations/sec for one calculation | Did a specific algorithm/library change speed? |
| Component benchmark | JSON/JDBC/serialization throughput, allocation/op | Did a critical path or dependency regress? |
| Service load test | Requests/sec, p50/p95/p99, errors, queue depth | Does the service meet SLOs under representative traffic? |
| Soak/stability test | RSS, heap usage, GC, thread counts over hours | Are there leaks, fragmentation, or long-term GC pressure? |
| Startup/cold-start | Time-to-first-request, peak boot memory | Are CLIs, serverless functions, or rollouts slowed? |
| Resource efficiency | CPU-seconds/request, memory/request, DB connections | Does identical throughput cost more or fewer resources? |

**Never cite a JMH microbenchmark of one method to conclude an entire HTTP service is faster.** Nor use a macro HTTP benchmark alone to explain why an internal method slowed down — use profiling/JFR to isolate meaningful paths.

### 14.1. Define a Performance Budget Before Running

**Illustrative** example, not a universal recommendation:

| Metric | Example Target Threshold |
| --- | --- |
| Correctness/error rate | Zero functional regressions; error rate within SLO |
| Throughput at steady saturation | No more than 3% below baseline |
| p95 latency at **identical offered load** | No more than 5% increase |
| p99 latency at **identical offered load** | No more than 10% increase |
| Steady live heap size post-GC | Within approved budget |
| Peak RSS inside container | Within hard memory limit/headroom |
| GC pause p99 | Within allocated latency SLO |
| Startup time | Within startup readiness budget |

Examine **noise/variance** in your baseline before picking 3–5–10%. If baseline p99 fluctuates ±20% across runs while the gate demands 2%, false alarms will fire constantly. Conversely, in low-latency financial systems, 10% may already be far too loose.

### 14.2. Mandatory Load Scenarios

- **Cold start:** fresh process, cold caches, warm-up connections unestablished.
- **Warm steady state:** stable load after JVM/JIT/GC warmup.
- **Ramp-up:** controlled traffic climb from low to target load.
- **Peak/burst:** short high-load spikes verifying queues and backpressure.
- **Saturation:** finding max throughput and where errors/latency spike.
- **Soak:** extended duration revealing leaks, GC drift, or connection churn.
- **Failure injection:** slow DB, retry storms, downstream timeouts, restarts.
- **Mixed workload:** representative read/write ratios, payload sizes, and concurrent tenants.

If a service is bottlenecked by the DB or a downstream service, swapping the JDK alone may **not** raise throughput; JIT/GC improvements or regressions can be masked. Monitor backend latency and resource state alongside the app.

## 15. Designing Fair Performance Experiments

Measurements are meaningful only when differences between baseline and candidate come from **the variable under test**.

### 15.1. Hold Conditions Constant

| Variable | Control Action |
| --- | --- |
| Source code | Exact same commit or explained diff |
| Dependencies | Identical versions when comparing runtime-only |
| JDK | Record vendor, feature/patch/build; this is the variable changed |
| OS/CPU | Identical machine class, CPU architecture, quotas/cgroups, compatible kernel |
| CPU frequency/noisy neighbors | Dedicated benchmark runners or variance controls |
| Heap/GC options | Run **two experiment modes**: matching valid flags, and JDK-supported defaults |
| Dataset/DB | Identical DB snapshot and schema; never test against uncontrolled live prod |
| Traffic profile | Identical arrival distribution, request mix, payload sizes |
| Warmup | Identical procedure and warmup exit criteria |
| Agents/monitoring | Identical logging/tracing/JFR setup or explicitly accounted overhead |
| Concurrency | Identical offered load for latency comparison; separate saturation tests |

Specifically, **do not force all legacy flags onto JDK 27**. Some flags were removed or changed semantics. Two experiment modes are valid:

1. **Default-to-default:** baseline uses current JDK defaults; candidate uses JDK 27 defaults. Evaluates the **real-world runtime upgrade experience**.
2. **Controlled knobs:** fix parameters that remain **supported and equivalent** (such as heap limits or GC choice) to isolate VM effects. Document the reason for each flag.

Some **default changes are intentional improvements in JDK 27** (e.g., compact object headers). Do not disable every new default just to force numbers to look identical unless running a targeted diagnostic experiment.

### 15.2. Run Ordering and Repetition

A minimal schedule:

~~~text
Run baseline (A) → candidate (B) → B → A
     or
B → A → A → B (blocked order)
~~~

Multiple interleaved rounds under identical conditions reduce bias from infrastructure drift, CPU thermals, caches, and backend variance. When feasible, randomize A/B ordering across rounds and log timestamps.

**Never run A once in the morning and B once in the afternoon and claim B is 4% slower.** Time-of-day variance or shared infrastructure noise often exceeds JDK deltas.

### 15.3. Open-Loop vs. Closed-Loop Load Differ

- **Open-loop / fixed arrival rate:** continues sending requests at the configured rate even when responses slow down. Essential for observing queueing and tail latency under overload.
- **Closed-loop / fixed concurrent users:** each client sends a new request only after the previous finishes. Easy to bound concurrent users, yet offered load **drops when the system slows down**, hiding tail-latency spikes if you only look at averages.

Both have value, but never compare p99 across the two load models as if equivalent. If your load generator applies **coordinated omission** correction, understand how it adjusts statistics and ensure baseline and candidate use the exact same policy.

### 15.4. Warmup and Steady State

The JVM exhibits tiered compilation, class loading, caches, and GC behavior that evolve during startup. Base warmup duration on observable signals:

- Request throughput/latency stabilizing over multiple windows.
- Compiler CPU activity and cache hit rates stabilizing.
- DB pools and external connections warmed and ready.
- Absence of anomalous startup initialization or background migrations.

Avoid hardcoding one arbitrary warmup duration across all systems. Conversely, for **cold-start benchmarks**, **do not pre-warm**; measuring the real startup trajectory is the objective.

## 16. JVM Diagnostics and JFR: Explaining Why Performance Changed

### 16.1. Enable Unified GC Logging During Performance Runs

Example on HotSpot JDKs supporting unified logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

`gc.log` artifacts are **files learners generate during practice**, not files Workers should commit to this repository.

Collect:

- GC frequency, pause durations, pause p95/p99.
- Allocation rate, heap occupancy before/after collections.
- Heap expansion/shrink behavior, remembered-set pressure where relevant.
- Object promotion and old-generation behavior per collector.
- GC CPU cost, not merely collection counts.
- RSS and native memory if heap is small while process footprint grows.

**`-Xlog:gc*` can generate large logs.** In production, configure log rotation, retention, permissions, and overhead tests. If the app uses a collector other than G1, analyze events under that collector's model rather than applying G1 heuristics to ZGC.

### 16.2. Record JFR Under Representative Load

At startup:

~~~bash
java -XX:StartFlightRecording:filename=migration.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Or attach to a running JVM:

~~~bash
jcmd <pid> JFR.start name=Migration settings=profile duration=120s filename=migration.jfr
jcmd <pid> JFR.check
~~~

Analyze:

~~~bash
jfr summary migration.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection,jdk.JavaMonitorEnter,jdk.SocketRead migration.jfr
~~~

**Depending on JFR profile/settings**, certain events may be disabled, thresholded, or rate-limited. Never conclude an event never occurred from an empty recording without checking event configuration, recording window, and actual workload.

JFR helps pinpoint hot methods, allocations, GC pauses, monitor contention, I/O stalls, and more. When suspecting virtual-thread pinning, inspect `jdk.VirtualThreadPinned`; on JDK 27, **ordinary `synchronized` blocks no longer cause JDK 21–23-style pinning** thanks to JEP 491.

### 16.3. Deeper Diagnostic Options

| Question | Tool / Source |
| --- | --- |
| Which JDK and flags are actually running? | `jcmd VM.version`, `VM.flags` |
| JVM CPU/GC allocations? | JFR + unified GC logging |
| Thread contention/deadlocks? | JFR monitor events, thread dumps |
| Heap object graph/leaks? | Heap dumps + profilers (guard sensitive data) |
| Native memory pressure? | RSS/cgroups metrics, JDK Native Memory Tracking when enabled |
| Compiled vs. interpreted hot paths? | JFR profile/JIT diagnostics and controlled profiling |
| Network/DB stalls? | Tracing, JDBC pool metrics, socket JFR events |
| Container CPU throttling? | Host/cgroup metrics and quotas |
| Runtime image missing services? | Module list, service provider checks, integration tests |

**Never blame GC for every p99 spike** simply because a GC event occurred nearby. Correlate timelines, measure, and rule out network, DB, scheduler, or lock bottlenecks.

### 16.4. Cross-Checking Default HotSpot Changes in Java 27

Per Release Notes, Java 27:

- Enables **Compact Object Headers** by default in HotSpot (JEP 534). This can reduce object header footprint; overall heap impact depends on object mix, compressed references, alignment, and runtime behavior.
- Changes default G1 heap-resizing flags `MinHeapFreeRatio`/`MaxHeapFreeRatio`. This can alter heap expansion/shrinking compared to baseline when `System.gc()` is called or load fluctuates.
- Includes other compiler/runtime/GC updates; read patch-specific release notes for **your exact build**.

**Never copy an internet benchmark claiming "JDK 27 is X% faster" as your project's expected outcome.** Real results depend on small/large object ratios, compiler warmup, concurrency, CPU caches, heap sizes, and workloads.

## 17. Using JMH Properly for Microbenchmarks

**JMH (Java Microbenchmark Harness)** is an OpenJDK Code Tools project suited for measuring small functions or tight computational paths. It is **not** a standard JDK API present in every Java project; declare its dependency and annotation processor per JMH instructions.

JMH matters because the JVM performs:

- Dead-code elimination (removing unobserved computations).
- Constant folding/inlining.
- Warmup and tiered compilation.
- Escape analysis/scalar replacement.
- Speculative optimizations and deoptimization.
- Optimizations sensitive to benchmark state/scope.

A hand-written `System.nanoTime()` loop around a few method calls **is insufficient** to evaluate Java 21 vs. 27 performance.

### 17.1. JMH Microbenchmark Example

Create a benchmark in a project **already configured with JMH**:

~~~java
package com.example.bench;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class NumberParsingBenchmark {
    @Param({"12345", "98765"})
    public String numberText;

    @Benchmark
    public int parseInteger() {
        return Integer.parseInt(numberText);
    }
}
~~~

Key practices:

- `@State(Scope.Thread)` provides per-worker-thread state.
- `@Param` exercises multiple inputs, preventing a single compile-time literal inside the method body.
- Returning the value lets JMH consume it via its harness, reducing unintended dead-code elimination.
- Warmup/forks/measurement are declared explicitly, though **3/5/1-second settings are merely example defaults** to tune for stability.
- **JMH annotation processing**/harness must be configured properly; copying this class into a plain Java project without JMH dependencies **will not compile**.

### 17.2. Running JMH Across Two Runtimes

Per OpenJDK JMH guidance, the common pattern is a **dedicated benchmark project** with appropriate build/annotation-processor settings. Once built into an executable benchmark artifact, run **the exact same artifact** on both JVMs:

~~~bash
/path/to/jdk21/bin/java -jar target/benchmarks.jar NumberParsingBenchmark
/path/to/jdk27/bin/java -jar target/benchmarks.jar NumberParsingBenchmark
~~~

`target/benchmarks.jar` is a **common convention of the JMH Maven archetype**, not a file automatically present in every project. Verify your actual JMH harness and classpath.

When comparing:

- Use the exact same build artifact, benchmark parameters, forks, warmup, and heap/CPU policy.
- Alternate baseline and candidate across multiple rounds.
- Inspect confidence intervals/variance, not just means.
- For allocation-sensitive code, add GC profiling (`-prof gc`) when compatible.
- If a microbenchmark speeds up while service throughput stays flat, that path is not the bottleneck.
- If performance-critical paths involve HTTP+DB, add macro load tests.

## 18. Reading Metrics and Concluding Regressions

### 18.1. Compare Ratios, Not Only Absolute Numbers

For measurements using identical units and workloads:

`LatencyRatio = p95_candidate / p95_baseline`

`ThroughputRatio = throughput_candidate / throughput_baseline`

**Illustrative** example:

| Metric | Baseline (M0) | Candidate (M4) | Interpretation |
| --- | ---: | ---: | --- |
| p95 (ms) | 100 | 104 | Ratio 1.04 → +4% |
| p99 (ms) | 220 | 245 | Ratio ≈1.114 → ~+11.4% |
| Throughput (req/s) at saturation | 1,000 | 975 | Ratio 0.975 → -2.5% |
| Peak RSS (MiB) | 800 | 735 | ~-8.1% |
| Error rate | 0.10% | 0.10% | Unchanged in example |

If gates are `p95 ≤ 1.05`, `p99 ≤ 1.10`, and `throughput ≥ 0.97`, this example **FAILS on p99**, even though p95, throughput, and RSS pass.

**Note:** measure saturation throughput under identical deterministic conditions, and measure p95/p99 at **identical offered load**. Never compute ratios from p99s measured at two different load levels.

### 18.2. Meaningful Differences Require Examining Variance

When deltas across runs are small:

- Inspect individual A/B rounds, not just pooled averages.
- Estimate variability/confidence intervals suited to the distribution and autocorrelation.
- For tail latency, collect sufficient requests: p99 across 100 requests has poor statistical reliability.
- Samples within one load test **are not necessarily independent**; avoid reporting artificially narrow confidence intervals that treat every request as an independent trial.
- Watch for database, network, and shared-runner drift.
- When conclusions remain uncertain, classify **INCONCLUSIVE** and re-measure under cleaner conditions.

A 1% "improvement" inside ±5% noise is no proof the new JDK is faster. Conversely, business bugs or security-boundary failures must never be waived because latency looks good.

### 18.3. Use Two Categories of Gates

**Hard gates** (failure halts progression):

- Real unit/integration/contract/security regressions.
- Failure to boot or missing critical dependencies.
- Unresolved critical security vulnerabilities lacking approved risk acceptance.
- Data corruption, transaction inconsistency, broken authentication/authorization.
- Lack of a working rollback path within required windows.

**Soft/review gates** (require owner sign-off):

- Small performance regressions near the noise floor.
- Higher memory consumption still within resource budgets.
- Slower startup in non-critical contexts.
- Non-business-impacting warning logs needing remediation before a deadline.
- Higher GC pause metrics without noticeable p99 request impact.

Do not reduce every metric to context-free `if/else` rules. Every exception requires an approver, rationale, deadline, and remediation plan.

## 19. Integrating the Matrix into CI Without Creating False Green Builds

CI must distinguish **each cell's status**, not just the exit status of a single `mvn verify` run.

### 19.1. Recommended Pipeline

~~~text
                   Checkout + inventory
                            │
                            ▼
                   Freeze baseline A
                            │
                 ┌──────────┴─────────┐
                 ▼                    ▼
           Current JDK             JDK 27
            M0 (old A)            M1 (old A)
                 │                    │
                 ├──────────┬─────────┤
                 │          │         │
                 ▼          ▼         ▼
             Unit tests  Contracts   Runtime smoke
                 │          │         │
                 └──────────┴─────────┘
                            │
                            ▼
                     Build M3/M4
                            │
                            ▼
                 Tests + security scan
                            │
                            ▼
                   Performance A/B
                            │
                            ▼
                 Compare release gates
                            │
                   ┌────────┴─────────┐
                   ▼                  ▼
                  GO                NO-GO
                   │                  │
                   ▼                  ▼
                 Canary            Fix/retest
                   │
                   ▼
              Production rollout
~~~

This depicts **workflow logic**, not YAML syntax for a specific CI provider. It can be implemented in GitHub Actions, GitLab CI, Jenkins, or others, provided job M1 runs **the exact artifact A** verified by M0.

### 19.2. Pseudocode CI Matrix

**Algorithmic** YAML example, not a drop-in config file for a CI provider:

~~~yaml
jobs:
  - name: baseline
    id: M0
    runtime: "21"
    compiler: "21"
    artifact: "baseline-A.jar"
    steps: [smoke, unit, integration, contract]

  - name: candidate-runtime-only
    id: M1
    runtime: "27"
    compiler: "21"
    artifact: "baseline-A.jar"
    steps: [smoke, unit, integration, contract, performance]

  - name: candidate-rebuild
    id: M4
    runtime: "27"
    compiler: "27"
    release: "27"
    artifact: "candidate-C.jar"
    steps: [compile, unit, integration, contract, security, performance]

  - name: gate-and-report
    dependsOn: [baseline, candidate-runtime-only, candidate-rebuild]
    steps: [collect-results, compare-to-baseline, decide-go-no-go]
~~~

For suites requiring compiled test classes, `mvn test` may **recompile test sources**, ceasing to be a pure runtime-only check. To verify M1 cleanly:

1. Build baseline and archive immutable app **plus test artifacts**.
2. Jobs M0/M1 run **those exact archived artifacts** on both runtimes.
3. Job M4 recompiles and tests on JDK 27.
4. Aggregation jobs tag every report with its exact cell ID.

### 19.3. Every Job Must Emit Metadata

Illustrative JSON example:

~~~json
{
  "cell": "M1",
  "gitRevision": "REPLACE_WITH_SHA",
  "artifactSha256": "REPLACE_WITH_HASH",
  "runtime": {
    "feature": 27,
    "vendor": "REPLACE_WITH_VENDOR",
    "fullVersion": "REPLACE_WITH_RUNTIME_VERSION"
  },
  "platform": "linux-amd64",
  "suite": "contract",
  "result": "PASS",
  "tests": {
    "passed": 1250,
    "failed": 0,
    "skipped": 0
  },
  "reportId": "REPLACE_WITH_REPORT_REFERENCE"
}
~~~

A cell containing **SKIPPED** tests requires a rationale and coverage-impact assessment. Never force `skipped=0` by deleting tests that fail on JDK 27. Archive failures, warnings, and tool versions.

### 19.4. CI Variables to Control

- JDK distribution/version, build-tool wrappers, and plugins.
- Source revision and dependency graph/lock state.
- OS/container base images, CPU/memory quotas.
- Database/test-service versions and schema fixtures.
- Secret access policies (keep secrets out of reports).
- Test feature flags, clocks, locales, and timezones per contract.
- JFR/GC logging options and log retention.
- Suite execution order, test reports, and artifact hashes.

Never use floating `latest` tags for benchmarks without recording actual digests/versions. When JDK patch updates differ between two runs, document that difference explicitly.

## 20. Canary Rollout, Rollback, and Stateful Data

A clean CI matrix proves only the tested scenarios. Before full rollout, run a **canary** or phased rollout tailored to the service.

### 20.1. Conditional Rollout Example

~~~text
0% production       Staging / shadow traffic
     │
     ▼
1–5% canary         Monitor errors, p95/p99, DB, GC, RSS
     │
     ├─ Gate fail → rollback / stop
     │
     ▼
10–25% traffic      Verify higher concurrency
     │
     ├─ Gate fail → rollback / stop
     │
     ▼
50% → 100%          Progressive rollout + observation
     │
     ▼
Post-release soak   Memory leaks, jobs, periodic loads
~~~

**Percentages are illustrative only.** Financial systems or sensitive data migrations may require shadow reads, blue/green swaps, or safeguards preventing duplicated side effects.

### 20.2. Avoid Duplicating Transactions with Shadow Traffic

Replaying read-only GETs may be straightforward; replaying order-creating POSTs, emails, or payments **can trigger duplicate real transactions**.

Ensure you:

- Isolate state/databases or block writes during shadowing.
- Enforce idempotency keys where business contracts support them.
- Redact/minimize personal data in replayed traffic.
- Prevent background jobs from running twice on the same inputs.
- Never share production secrets with unprivileged shadow environments.

### 20.3. Rolling Back the JDK May Not Roll Back the Whole System

If the Java 27 instance has already:

- Executed **non-backward-compatible** database migrations.
- Emitted new message/event schemas.
- Persisted serialized data in a new format.
- Altered cache keys or encryption behaviors.
- Enabled feature flags unknown to the previous version.

...then simply reverting the container/JDK may **fail** to restore functionality. For safe rollback:

1. Use **expand-and-contract** database migrations whenever possible.
2. Maintain backward-compatible message/schema evolution.
3. Verify the old version can read data written by the candidate.
4. Document the exact rollback order for app, flags, traffic, and DB.
5. Rehearse rollback on staging using post-migration data.
6. Disable compatibility mode only after the rollback window closes.

### 20.4. Comparing Canaries Fairly

Canaries often take a traffic slice vulnerable to **traffic selection bias**. If baseline handles heavy requests while the canary gets light ones, direct p95 comparisons mislead.

- Stratify by endpoint, tenant, payload size, and request class.
- Use identical metric definitions and histogram bucket boundaries.
- Compare across equivalent workloads.
- Do not judge p99 when the canary has minimal request volume.
- Watch error budgets, GC/RSS, connection pools, and throttling.
- Separate post-rollout cold-start from steady state.

**Release gates must reflect user impact**, not just "better JVM numbers."

## 21. When to Halt the Switch?

A **NO-GO** decision is warranted when:

- Critical code paths diverge from contracts without approval.
- Unresolved `LinkageError`/`NoClassDefFoundError` occurs.
- Agents, frameworks, or drivers lack Java 27 compatibility on the production platform.
- Essential security or integration suites cannot run.
- Risks of data loss, double writes, authorization bypass, or broken TLS validation exist.
- The exact production runtime build is unknown.
- Candidate breaches resource, latency, or error SLOs beyond limits.
- Rollback/forward data compatibility has not been tested.
- The JDK vendor lacks support/patching lifecycles matching production policy.

**GO WITH CONDITIONS** applies only when remaining issues are non-critical, with clear owners, deadlines, monitoring, and rollback. Never use it to waive correctness or security failures.

### 21.1. GO/NO-GO Sign-Off Template

~~~text
Service: orders-api
Current runtime: JDK 21 (vendor/build...)
Candidate runtime: JDK 27 (vendor/build...)
Commit + artifact hash: ...
Build tool/dependencies: ...
Platforms checked: linux-amd64, linux-arm64
Cells completed: M0, M1, M3, M4, M5
Functional tests: PASS (report...)
Security compatibility: PASS (report...)
Performance: p95 PASS / p99 REVIEW / RSS PASS
GC/JFR investigation: ...
Canary plan: ...
Rollback rehearsal: PASS (timestamp...)
Outstanding issues: ...
Decision: NO-GO / GO / GO WITH CONDITIONS
Owners + approvals: ...
~~~

This is a template, **not a real measurement report**. Never fill in PASS without matching executed results.

## 22. Regression Diagnostic Table When Testing JDK 27

| Symptom | Likely Cause | Evidence to Inspect |
| --- | --- | --- |
| `UnsupportedClassVersionError` on old runtime | Artifact targeted `--release 27` (major 71) | `javap -verbose`, runtime version |
| Build plugin/annotation processor fails | Tool/plugin cannot parse 27 bytecode/APIs | Plugin versions, errors, changelogs |
| Gradle daemon fails on Java 27 | Gradle too old | Compatibility Matrix (9.8.0+), Wrapper |
| JVM prints `Unrecognized VM option` | Removed flags | Java 27 removed options, startup logs |
| `NoSuchMethodError`/`NoClassDefFoundError` | Binary mismatch/missing JAR | Runtime classpath/module graph |
| `InaccessibleObjectException` | Reflection blocked by JPMS encapsulation | Stack trace, framework version |
| Warning about `final`-field mutation | Deep reflection by ORM/serializer/agent | Warning stacks, JEP 500 |
| HTTP context routing differs | Built-in JDK `HttpServer` path-prefix matching | Route contract tests |
| Locale/timezone formatting differs | CLDR/tzdb/locale defaults | Explicit `Locale`/`ZoneId`, fixtures |
| TLS handshake fails | Provider/cert/cipher policies | SSL logs and truststores |
| p99 rises without CPU increase | DB, network, lock contention, or queueing | Traces, JDBC pools, and JFR |
| RSS rises while heap stays flat | Native memory/metaspace/stacks | cgroup/RSS, NMT if enabled |
| GC pauses change | GC defaults, heap configs, or workload drift | GC logs/JFR |
| Virtual-thread throughput drops | Native blocking, downstream saturation, pinning | JFR `jdk.VirtualThreadPinned` |
| Canary passes, prod fails days later | Missing soak tests, periodic jobs/leaks | Memory trends and schedules |
| Golden tests differ while business logic is sound | Tests relied on non-deterministic ordering/time | Contracts and snapshot semantics |
| Regression only on ARM64 | Native libs/JIT/architecture | OS/arch artifacts, platform tests |
| `jlink` image missing APIs | Missing runtime modules/providers | `image/bin/java --list-modules` |

### 22.1. Inferring Root Cause from Matrix Cells

~~~text
M0 PASS, M1 FAIL
    → Suspect JDK 27 runtime, flags, agents, behavior,
      VM/platform/driver compatibility.

M1 PASS, M3 FAIL
    → Suspect compiler 27 with old target, build tool/plugins,
      or differing artifact/dependency graph.

M3 PASS, M4 FAIL
    → Suspect target-27 APIs/classfiles, packaging, or
      target-specific differences.

M4 PASS, M5 FAIL
    → Suspect library/framework/plugin upgrades.

Both M0 and M1 FAIL
    → Likely a fixture/CI/baseline problem;
      do not automatically blame JDK 27.
~~~

These are **heuristics**, not formal proofs. When multiple factors shift, narrow them down using controlled artifacts and environments.
## 23. Illustrative Case Study: Migrating a Backend API from Java 21 to Java 27

Suppose a service has:

- Baseline JDK 21, Maven build, PostgreSQL JDBC driver, and a JSON library.
- Linux AMD64 containers with JVM metrics and distributed tracing.
- Order create/read APIs, background notifications, and HTTPS clients.
- Goal: switch to the Java 27 runtime **without yet adopting new Java 27 features**.

This is a **hypothetical scenario for learning the methodology**, not a measured or deployed production system.

### 23.1. Running M0/M1

1. Archive `orders-api-A.jar` from a QA-approved baseline, along with hashes and test artifacts.
2. Run that exact artifact on JDK 21 → baseline functional/performance metrics.
3. Run **the exact same JAR** on JDK 27 → binary/runtime compatibility.
4. Verify JVM flags, agents, HTTPS, JDBC, JSON, jobs, authorization, and routes.
5. Tag logs, JFR, GC, and test outputs with cell IDs M0/M1.

If M1 fails because an old agent relies on **JVMCI** (removed in JDK 27), do not blame application business logic. Classify as **agent/runtime compatibility**, swap to the vendor's supported agent, and rerun M1 with the dependency change explicitly logged.

### 23.2. Running M3/M4

1. Use the JDK 27 compiler while keeping `--release 21` in M3.
2. Test the M3 artifact on both 21 and 27 runtimes if supporting both remains required.
3. Switch to `--release 27` in M4 only once all deployments run Java 27.
4. Run `javap -verbose` to verify class-file major 71.
5. If library/framework upgrades are mandatory, isolate the change set and run M5.

### 23.3. A/B Measurement

Keep a workload with **illustrative** characteristics:

~~~text
HTTP traffic mix: 70% GET, 25% POST, 5% DELETE
Database snapshot: same anonymized fixture
CPU allocation: same 4 vCPU quota
Memory limit: same 2 GiB
Offered load: same controlled arrival profile
GC logs: enabled and retained
JFR: same profile, same recording window
~~~

Ratios and resource numbers are **illustrative assumptions**. Actual evidence requires:

- M0 and M1/M4 at identical offered loads.
- Per-endpoint and service-wide latency histograms.
- GC/RSS/CPU/DB pool acquisition metrics.
- Error/timeout/retry counts.
- Multiple interleaved A/B runs to quantify noise.

If M4 p99 breaches threshold while DB connection wait rises proportionally, inspect **DB/pool/workload variability** before blaming the JDK 27 JVM. Re-run against an isolated DB snapshot to rule out external interference.

### 23.4. Rollout

Start canary only after:

- Hard gates pass.
- No critical compatibility blockers remain.
- Rollback rehearsal passes and data is backward-compatible.
- Monitoring segments metrics by runtime version.
- An owner is empowered to halt or roll back.

Once canary passes, ramp traffic gradually. If p99 or DB errors breach SLOs, roll back or halt per policy. **Do not delete baseline runtime artifacts** immediately upon reaching 100% if the rollback window remains open.

## 24. Common Mistakes

| Mistake | Why Dangerous | Remediation |
| --- | --- | --- |
| Running only `java -version` before switching prod | Leaves app and dependencies unverified | Execute M0/M1 and full test suites |
| Upgrading JDK, framework, and DB driver together | Cannot isolate root cause of regressions | Separate into stages |
| Recompiling immediately from the start | Loses the runtime-only check | Run the old artifact on JDK 27 first |
| Setting `--release 27` while still deploying to Java 21 | JVM 21 cannot read major 71 | Keep target 21 while backward support remains |
| Assuming Gradle core support covers all plugins | Plugins have independent ASM/classfile constraints | Verify every plugin and processor |
| Skipping integration tests because unit tests passed | Misses TLS/DB/OS/native issues | Full risk-based coverage |
| Overwriting expected golden outputs from candidate runs | Masks behavioral regressions | Review deltas against contracts |
| Comparing p99 across different load levels | Statistically invalid comparison | Match offered load; run separate saturation tests |
| Concluding production is faster from JMH alone | Microbenchmarks are not service load tests | Add macro load tests |
| Trusting a single benchmark run | JIT/GC/cache/CPU noise | Warmup, repetitions, and A/B blocks |
| Monitoring heap while ignoring RSS/native memory | Containers can still OOM | Measure both JVM and OS/cgroups |
| Copying all legacy flags to JDK 27 | Flags may have been removed | Audit release notes and test new defaults |
| Testing on full JDK but deploying minimal `jlink` image | Image may omit modules/providers | Test the exact deployable image |
| Counting skipped tests as PASS | Unaddressed coverage gaps | Report BLOCKED/SKIPPED transparently |
| Ignoring DB schema rollback | App rollback can corrupt or reject data | Expand-and-contract and rehearsal |
| Disabling TLS validation to fix upgrade errors | Introduces security vulnerabilities | Fix certificates/providers |
| Blaming root cause from a single JFR event | Correlation is not proof | Correlate stacks, timelines, metrics, and reruns |
| Evaluating canary with tiny traffic volume | Insufficient samples for tail latency | Wait for representative sample size |
| Not archiving artifacts/checksums/toolchains | Cannot reproduce results | Immutable artifacts + metadata |
| Mixing migration with preview feature adoption | Adds unnecessary risk | Decouple migration from feature adoption |

## 25. Pre-Approval Checklist for Java 27

### 25.1. Build and Compatibility

- [ ] Recorded JDK vendor/build/patch for both baseline and candidate.
- [ ] Verified Maven/Gradle/Wrapper/plugins support Java 27.
- [ ] If using Gradle, selected version meets the JDK 27 support milestone along with plugins.
- [ ] Compiler toolchain/`--release` matches runtime support policy.
- [ ] M0 artifact archived immutably; M1 runs that exact artifact on Java 27.
- [ ] Scanned with `jdeps --jdk-internals` and `jdeprscan --for-removal` as appropriate.
- [ ] Removed JVM options unsupported in Java 27.
- [ ] Audited class-file major versions, dependency graphs, JNI/native libs, and agents.
- [ ] Separated runtime-only, compile, and framework-upgrade changes.

### 25.2. Functionality, Security, and Regressions

- [ ] Unit/component/contract/integration suites pass on relevant cells.
- [ ] Tested DB transactions, JDBC driver, TLS, HTTP routing, and serialization.
- [ ] Tested locale/date/timezone/number formatting if used by the application.
- [ ] Checked JDK 27's built-in `HttpServer` change if applicable.
- [ ] Final-field reflection warnings have owners and remediation plans.
- [ ] Concurrency/virtual-thread tests avoid arbitrary sleeps.
- [ ] Canary/shadow traffic does not duplicate side effects.
- [ ] Zero regressions in data correctness, authentication, or authorization.
- [ ] BLOCKED/SKIPPED cells list reasons and owners, never counted as PASS.

### 25.3. Performance, Operations, and Release

- [ ] Benchmarks use comparable artifacts, infrastructure, and workloads.
- [ ] Included cold-start and warm steady-state runs where relevant.
- [ ] Collected p50/p95/p99, throughput, errors, CPU, RSS, and GC.
- [ ] Collected JFR/tracing/pool metrics to explain regressions.
- [ ] Repeated measurements or analyzed confidence for small deltas.
- [ ] Agreed upon performance gates **before** measuring.
- [ ] Tested custom runtime images/containers with exact modules and providers.
- [ ] Prepared canary plan and monitoring segmented by runtime version.
- [ ] Verified database schema and event payloads stay compatible across the rollback window.
- [ ] Rehearsed rollback successfully with old artifacts still accessible.
- [ ] Confirmed JDK update/support lifecycle fits organizational policy.
- [ ] Recorded GO/NO-GO decision with attached reports and approvers.

## 26. Official Documentation and References

### Java 27 Upgrade Guidance

- [Oracle JDK Migration Guide — Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — JDK upgrade process, removed APIs/tools, and compatibility work.
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — running apps before recompiling; updating libraries and using `jdeps`.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — Compact Object Headers, final-field warnings, and changes to measure.
- [Oracle JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — removed flags, APIs, and tooling.
- [Oracle JDK 27 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — API/VM/security/locale/behavioral changes and per-release bug fixes.

### Build Tools, Analysis, and Testing

- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — JDK 27 support milestone (9.8.0 and above).
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — compiler/runtime toolchains.
- [Apache Maven — Compiler Plugin, --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — source/API/class-file targets.
- [Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`.
- [Java SE 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — internal API/dependency scanning.
- [Java SE 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — deprecated Java SE APIs.
- [Java SE 27 — javap](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — major version/method descriptors.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — explains virtual-thread pinning changes since JDK 24.

### Performance Benchmarking and Release

- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh) — microbenchmark harness and measurement notes.
- [Java SE 27 — JFR API module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/module-summary.html) — official JFR APIs.
- [Java SE 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — VM flags/version, JFR, and runtime diagnostics.
- [Java SE 27 — jfr](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — reading JFR recordings.
- [Java SE 27 — java](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — startup flags, unified logging, runtime.

**Conclusion:** Moving safely to Java 27 is an **evidence-based process**, not a `JAVA_HOME` swap. **Run old artifacts on the new runtime first**, build a traceable build/runtime/OS matrix, execute contract-driven regression tests, and measure performance under equivalent workloads using JFR and JMH appropriately. Proceed to canary rollout only once hard gates pass, JDK 27 compatibility changes are accounted for, and rollback has been rehearsed. Every GO/NO-GO decision must be tied to **specific artifacts, versions, measurements, and accountable owners**.
