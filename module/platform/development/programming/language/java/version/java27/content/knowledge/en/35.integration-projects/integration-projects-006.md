# Upgrading to Java 27 with a Compatibility Report and Performance Metrics

Upgrading the JDK of a running application does not end when you swap `JAVA_HOME` and see the server start. A reliable upgrade must answer **two questions with evidence**: (1) do source code, libraries, configuration, and business behavior remain compatible; (2) do performance, latency, memory, and stability meet requirements in a realistic environment?

This integration lab guides you through migrating a Java service **from Java 21 to Java 27** (the two versions are chosen as an **illustrative scenario**, not a mandatory prerequisite for every project), organizing review steps, and producing a **compatibility report backed by verifiable performance metrics**. Java 27 reached general availability on **2026-09-15**; in real upgrades, select a **still-supported update/patch build** of JDK 27 and verify support lifecycles and security policies for your operating environment.

This lesson belongs to the **Integration Projects** chapter of module **JAVA_VERSION_JAVA27 – Java 27 and Related Topics**. Presented APIs and tools are grounded in Java SE/JDK 27 and current practices; it does not encourage bringing back Security Manager, depending on JDK internals, or enabling preview/incubator features as a default production upgrade path.

> **Scope:** This lesson models an engineering workflow; it is **not a measurement report from a real project**. All benchmark figures in illustrative tables are labeled *hypothetical*. The standalone Java example verifies correctness, while build, scan, and load-test commands must be applied to the learner's own artifacts and environment. Do not mistake simulated examples for executed or certified compatibility results.

## 1. Lab Deliverable: An Approvable Upgrade Package

The deliverable is more than a pull request bumping the JDK version. A complete evidence package includes:

| Deliverable Group | Required Contents | Why Needed? |
| --- | --- | --- |
| **Inventory** | Old/new JDK, vendor/build, OS/arch, frameworks/drivers/agents, dependency tree | Know exactly what changed |
| **Compatibility scan** | `jdeps`, `jdeprscan`, compiler warnings, missing classes reports | Spot risky APIs and dependency gaps early |
| **Remediation log** | Finding, severity, owner, replacement, commit, proof test | Track issues until closed |
| **Regression evidence** | Unit, integration, smoke, security, and migration tests | Verify app behavior, not just compilation |
| **Performance baseline** | Load, latency percentiles, throughput, errors, CPU, heap/RSS, GC | Establish a pre-upgrade reference |
| **Performance candidate** | Matching metrics on Java 27 in an equivalent environment | Observe the upgrade's impact |
| **Decision report** | Gate PASS/FAIL, open risks, accountable owner | Provide go/no-go rationale |
| **Rollout/rollback plan** | Canary, observation, stop thresholds, path back to old runtime | Reduce deployment risk |

**Success criteria for this lesson:** Learners can identify mandatory changes, explain differences in measured metrics, separate hypothetical figures from real measurements, and formulate a clear conditional deployment decision.

## 2. Hypothetical Context and Contracts to Protect

Suppose an **Order Quote Service** runs on Java 21 to accept orders, compute exact totals, and call databases/downstream services. The service runs in containers using a JDBC driver and JSON/HTTP libraries.

The project goal is adopting **Java 27** without altering payment calculations, error flows, or API contracts. Alongside functional checks, the team wants to see whether the new JVM improves performance or introduces regressions.

<escape>Example hypothetical technical requirements:</escape>

| Criterion | Illustrative Acceptance Target |
| --- | --- |
| Monetary calculation | Zero drift in amounts or rounding rules across the regression suite |
| API contract | No unapproved changes to schemas/HTTP statuses/error mappings |
| Compatibility | Zero compile errors, unresolved production dependencies, or unapproved JDK internal access |
| Error rate | Must not exceed agreed threshold under identical workload |
| p99 latency | No worse than **+10%** vs. baseline, while still meeting absolute SLO |
| Throughput | Drop no larger than **5%** at the same CPU/RAM budget and load |
| Memory | Stays within container memory limits; RSS and allocation reported |
| GC | No abnormal Full GC under target load |
| Rollback | Can revert runtime/artifact to a verified version without corrupting data |

Thresholds like **10%** and **5%** are purely examples illustrating decision gates. Real projects must choose thresholds based on SLA/SLO, natural measurement variance, and risk appetite.

### 2.1. Separate Mandatory Changes from Optimizations

Never upgrade the JDK, swap the ORM, alter the database schema, replace the HTTP framework, and rewrite the entire concurrency model **in a single batch** unless unavoidable. Every extra change makes root-causing bugs and performance shifts harder.

Priority order:

1. Upgrade the toolchain/runtime and minimal dependencies required for stable execution.
2. Fix incompatible APIs/flags while keeping business contracts intact.
3. Run pre- and post-upgrade verification checks.
4. **Only after achieving compatibility** test intentional optimizations separately to measure their isolated effects.

## 3. Environment Matrix: Keep Comparison Variables Under Control

A benchmark is untrustworthy if "Java 21" runs on 4 CPU / 4 GiB RAM while "Java 27" runs on 16 CPU / 16 GiB RAM, or if application versions differ.

| Component | Baseline A | Candidate B | Rule |
| --- | --- | --- | --- |
| JDK | Approved 21.x patch | Approved 27.x patch | **Record exact vendor + build** |
| Source revision | Commit A | Commit B with only required migration changes | Record Git SHA, diff scope |
| OS/architecture | e.g., Linux x86-64 | Same OS/architecture | Avoid changing kernel/ISA in the same comparison |
| CPU quota | 4 vCPU | 4 vCPU | Check for throttling |
| Container memory | 4 GiB | 4 GiB | Do not set heap equal to total memory |
| Heap | `-Xmx2g` | `-Xmx2g` | Fix identical initial policy |
| GC | G1 | G1 | Verify flags actually active |
| DB/API mocks/data | Fixed dataset and version | Identical to baseline | Control external latency |
| Traffic | Identical arrival rate/mix and concurrency | Identical to baseline | Do not alter load across runs |
| Observability | Identical logging/JFR/metrics policy | Identical to baseline | Avoid differing measurement overhead |

**Note:** Identical `-Xmx2g` **does not guarantee** two JVMs use identical RSS, young-gen sizing, or performance. HotSpot defaults and object layouts can change across versions; that is precisely what you need to observe.

### 3.1. Record the Exact Runtime, Not Just "Java 27"

Commands for build/runner hosts:

```shell
java --version
javac --version
jdeps --version
jdeprscan --version
java -XshowSettings:system -version
```

`-XshowSettings:system` exposes certain environment/cgroup details when supported by the runtime. Exact output varies by OS and JDK vendor. Never store secrets in command-line options, environment dumps, or startup logs.

For Oracle JDK, dedicated patch schedules are published in Release Notes. **Never hardcode one fixed patch version forever** in operational guides: pin a tested build per release wave and schedule subsequent security updates.

## 4. Establish a Baseline Before Touching Code

Before upgrading, record the current state:

1. Build the application artifact reproducibly on the old toolchain and record its checksum.
2. Run the existing test suite; record passed/failed/skipped tests and confirmed flaky tests.
3. Boot the application in a production-like staging environment.
4. Run a warm-up workload and **at least multiple measured runs** long enough for JIT/GC to stabilize.
5. Collect latency, throughput, error rate, CPU, RSS, heap, allocation, and GC metrics.
6. Archive workload configs, datasets, images, tool versions, and logs needed to explain results.

```text
Baseline A (Java 21, artifact A)
           |
  Source + dependencies + flags
           |
  Run fixed workload / warm-up
           |
    Repeat measured runs
           |
  Application + system + JVM metrics
           |
    Baseline evidence bundle
```

**Do not run a single very short load test and draw conclusions.** Cache warming, tiered compilation, JIT code cache, GC marking, request bursts, and network variance all distort short runs.

### 4.1. Measure Workloads Reflecting Real Usage

A workload suite should include:

- **Normal load:** typical traffic the app handles.
- **Peak load:** peak traffic near SLO limits.
- **Burst:** sudden spikes testing queues and headroom.
- **Soak test:** extended runs to uncover memory leaks, resource leaks, or GC degradation.
- **Failure modes:** database timeouts, downstream errors, slow endpoints, and cancellations.

Not all need to happen in one benchmark run; always **label the workload type** so results from distinct scenarios are never mixed.

## 5. Dependency and Operations Inventory

A JDK upgrade can be blocked by a single dependency even if application source uses only public APIs. Inventory everything:

| Category | Examples | What to Check |
| --- | --- | --- |
| Web/DI/serialization | HTTP framework, JSON mapper | Official JDK 27 support release? Deep reflection? |
| Database | JDBC driver, connection pool | TLS, class loading, queries/transactions, and timeouts |
| Observability | APM/JFR/bytecode agents, profilers | Does the agent support JVM 27 and its class file format? |
| Security | TLS provider, crypto library | Protocol/cipher/certificate defaults, truststore |
| Native | JNI/FFM, image codecs, compression | OS/arch, native access policy, and ABI |
| Build | Gradle/Maven plugins, compiler, annotation processors | Toolchain and source/target settings |
| Runtime image | Base image, container entrypoint, JVM flags | Module availability, OS libraries, memory limits |

**Do not assume bytecode compiled on Java 8/11 cannot run on Java 27.** Many libraries remain compatible; check release notes and exercise real code paths. Conversely, a newly built dependency that still touches JDK internals can still fail at runtime.

### 5.1. Dependency Inventory and SBOM

Save the dependency tree/lockfile or **Software Bill of Materials (SBOM)** from the build system to know every artifact shipped at runtime, its version, and provenance. `jdeps` does not replace an SBOM: it reports static bytecode dependency edges, not a complete catalog of licenses, CVEs, package provenance, or dependency resolution.

### 5.2. Categorizing Changes

| Change Type | Example | Verification |
| --- | --- | --- |
| **Mandatory** | Upgrading an agent incompatible with Java 27 class files | Smoke/integration tests |
| **Conditional** | Temporary `--add-opens` for a legacy framework | Track owner/expiry, test reflection |
| **Post-upgrade optimization** | Tuning GC pause goals after gathering metrics | Separate A/B test, do not bundle with migration |
| **Out of scope** | Preview language features just to experiment | Avoid enabling unnecessarily in production |

## 6. Source Compatibility, Binary Compatibility, and Behavioral Compatibility

These three dimensions can **yield different results**:

**Source compatibility:** existing source compiles with the new JDK compiler and target API. A removed method causes compile errors.

**Binary compatibility:** pre-compiled bytecode can be loaded and linked by the JVM/linker against required class/method signatures. A JAR compiled cleanly on an older JDK can still hit `NoSuchMethodError` or `NoClassDefFoundError` on a new runtime if dependencies are incompatible.

**Behavioral compatibility:** identical business actions yield equivalent results per contract. Still verify:

- Monetary amounts, rounding, dates/times, and timezones.
- JSON serialization, HTTP statuses, and message schemas.
- TLS/PKI and identity mapping.
- Transaction isolation, query semantics, and retry/idempotency.
- Concurrency, ThreadLocal, locking, and cancellation.

| Tool | Evidence Provided | Does Not Prove |
| --- | --- | --- |
| `javac` | Source/API/language target and warnings | Runtime business behavior |
| `jdeps` | Class/module dependencies and some JDK internals | Reflection/native/resource usage |
| `jdeprscan` | Deprecated Java SE API usage in bytecode | Third-party deprecations or already-removed APIs missing metadata |
| Tests | Behavior for the cases actually written | Untested cases |
| Load/JFR/GC | Timing, CPU, memory under measured workload | All environments and future traffic |

### 6.1. Be Careful with `--release`

If an artifact **only needs to run on Java 27**, compile with `javac --release 27`. If a library **must continue running on Java 21**, run the JDK 27 compiler with `--release 21` to enforce Java 21 language rules, public APIs, and class-file targets.

Do not use `-source 21 -target 21` instead of `--release 21` when you need to prevent accidental use of APIs introduced only in newer JDKs.

## 7. Scanning Dependencies with `jdeps`

`jdeps` analyzes **compiled classes/JARs**, not `.java` source files. Assuming a build produced `build/libs/order-quote.jar` with dependencies in `lib/`:

```shell
# Summarize static module/package dependencies.
jdeps -summary build/libs/order-quote.jar

# Find dependencies on JDK internal/unsupported APIs.
jdeps --jdk-internals \
  --class-path "lib/*" build/libs/order-quote.jar

# Check for unresolved classes.
jdeps --missing-deps \
  --class-path "lib/*" build/libs/order-quote.jar

# Inspect module dependencies (for inventory, not a substitute for runtime tests).
jdeps --print-module-deps \
  --class-path "lib/*" build/libs/order-quote.jar
```

`lib/*` assumes a **classpath wildcard** meaningful in the target JVM/tool environment. Resolving nested JARs inside an executable/fat JAR may behave differently: extract or provide individual artifact/library JARs in an input layout supported by `jdeps`.

**Triage findings:** normal public dependencies, JDK internals to eliminate/replace, unresolved classes to fix. If `jdeps` reports missing dependencies, **never mark the scan "PASS"** merely because the rest showed no internals.

### 7.1. Multi-Release JARs

When scanning a library containing multiple class-file versions per runtime:

```shell
jdeps --multi-release 27 --jdk-internals lib/legacy-library.jar
```

`--multi-release 27` selects the Java 27 view. A JAR can execute different code paths on Java 21 vs. 27; therefore, test and analyze against the actual target runtime version.

### 7.2. When `jdeps` Reports No Issues

Absence of static references does not prove the absence of `Class.forName`, `ServiceLoader`, JNI/FFM, reflection, or instrumentation. Dynamic loading paths still require integration tests, especially with serializers, ORMs, and bytecode agents.

## 8. Detecting Deprecated Java SE APIs with `jdeprscan`

`jdeprscan` scans bytecode for usage of **deprecated Java SE APIs**:

```shell
# Scan against Java SE 27 API status.
jdeprscan --release 27 \
  --class-path "lib/*" build/libs/order-quote.jar

# Only APIs deprecated for removal.
jdeprscan --release 27 --for-removal \
  --class-path "lib/*" build/libs/order-quote.jar
```

`jdeprscan` is **not a generic scanner for all `@Deprecated` annotations in third-party libraries**. It does not identify APIs already removed from Java SE, nor does it see dynamically loaded classes lacking bytecode references.

When the tool emits `cannot find class` or resolution errors, supply the full classpath and mark the scan **incomplete**. Never record "0 issues" before resolving input conditions.

### 8.1. Prioritizing Findings

| Finding Group | Suggested Priority | Action |
| --- | --- | --- |
| `forRemoval=true` in Java SE API | High | Replace API or upgrade dependency, with regression tests |
| Deprecated API without scheduled removal | Risk-based | Read Javadoc, plan replacement roadmap |
| Already-removed API (compile/linkage failure) | Blocker | Fix before deployment |
| Third-party deprecated API | Not fully covered by `jdeprscan` | Use compiler warnings/release notes/other scanners |

## 9. Enabling Compiler Warnings via `javac` and Build Tools

Compiling source:

```shell
# With the sample source file in the current directory.
javac --release 27 \
  -Xlint:deprecation,removal,unchecked,rawtypes \
  -d out UpgradeProbe.java
```

This is an **illustrative** command. If compiling a Java 21-compatible artifact, change `--release 27` to `--release 21` and use only Java 21-compatible APIs.

| Compiler Switch | Purpose |
| --- | --- |
| `--release N` | Configure source/API/class-file target for release N |
| `-Xlint:deprecation` | Warn on deprecated API usage |
| `-Xlint:removal` | Warn on APIs deprecated for removal |
| `-Xlint:unchecked` | Detect unchecked conversions/casts |
| `-Xlint:rawtypes` | Detect raw generic types |
| `-Werror:removal` | When the matching warning is enabled, turn removal warnings alone into compile errors |
| `-Werror` | Promote all emitted warnings to build errors |

In a codebase with legacy warnings, start with **report-only**, triage and fix, and only then enable `-Werror:removal` or `-Werror` on clean source sets. `@SuppressWarnings` merely silences targeted warnings; it does not replace fixing code or managing risk.

### 9.1. Maven/Gradle Integration

In Maven, `maven-compiler-plugin` configures `release` and `compilerArgs` so warnings surface in CI. With the Gradle Java plugin, configure Java **toolchains** and `tasks.withType<JavaCompile>()` accordingly. Ensure **build tools/plugins, annotation processors, and test frameworks** support the target JDK version; do not blame Java 27 for issues caused by outdated Gradle/Maven versions.

Record both commands and **exit codes**, yet **never rely solely on exit codes** from `jdeps`/`jdeprscan`: scanners can exit 0 while still printing findings. CI gates must parse and triage output intentionally.

## 10. JDK 27 Changes to Include in the Verification Plan

Not every feature introduced in Java 27 must be adopted during an upgrade. However, several **new defaults and runtime changes** can affect behavior or performance even with unchanged source code.

| Change in JDK 27 | Upgrade Significance | What to Test |
| --- | --- | --- |
| **G1 default across all environments** (JEP 523) | Low-CPU/memory environments might previously have selected another collector via ergonomics | Confirm collector, GC latency/CPU, and RSS |
| **Compact Object Headers enabled by default** (JEP 534, HotSpot) | Reduces header overhead for many Java objects on supported configs, potentially changing heap footprint | Compare heap occupancy, allocation/GC, throughput |
| **Warnings on mutating `final` fields via deep reflection** (related to JEP 500) | Older serializers/ORMs may emit runtime warnings, preparing for stricter future restrictions | Review reflection paths, upgrade dependencies, monitor warnings |
| **JFR In-Process Data Redaction** (JEP 536) | Alters handling of certain sensitive values in recordings | Verify observability, still protect JFR files |
| **TLS 1.3 hybrid post-quantum key exchange** (JEP 527) | Can affect handshake negotiation depending on servers and peers | Test TLS against real DBs/APIs/edges/proxies |
| **TZDB and security updates per patch release** | Date/time, validation, or trust behavior may shift | Regression tests for timezones, certificates, and integrations |
| **Preview/incubating features** | APIs/semantics less stable than standard features | Do not enable in production merely to "use Java 27" |

This list highlights **items to review**, not a claim that every application is impacted. Release notes and migration guides for your **exact JDK vendor/build** determine the review scope.

### 10.1. G1 and Compact Object Headers Can Shift the Baseline

For workloads with many small objects, compact headers can shrink live set size and indirectly ease GC pressure. However, **no universal throughput speedup is promised**: impact depends on object layout, allocation rate, memory bandwidth, JIT behavior, and measurement methodology.

When comparing Java 21 and 27, record the **actual active collector** and selected JVM flags. If isolating the impact of a single feature, design a **follow-up experiment after achieving compatibility**, rather than tweaking multiple GC flags during the primary comparison.

### 10.2. Warnings for Deep Reflection on `final` Fields

Some libraries use reflection to mutate `final` instance fields. JDK 27 emits warnings to prepare for tighter future restrictions. Do not silence warnings by opening every package or pasting arbitrary runtime options found online.

Proper remediation: identify the library/call site, check supported versions, adjust object construction or serialization, and apply documented, **owner- and expiry-tracked** workarounds only when strictly necessary. `jdeps` is not guaranteed to catch reflection constructed from `String` names.

### 10.3. Protect JFR Data Even with Runtime Redaction

JFR 27 improves redaction for command-line arguments and selected initial environment/system properties, yet recordings can still contain **class names, paths, endpoints, stack traces, custom events, or other sensitive details**. Protect read permissions, storage locations, retention periods, and artifact sharing.

### 10.4. Test TLS Against Realistic Environments

Do not test HTTP clients solely against a dummy certificate. When production uses mTLS, proxies, JDBC TLS, custom truststores, or older protocols, run real handshakes against trusted configurations. Never disable hostname verification or trust validation to bypass an upgrade failure.

## 11. Strategy for Fixing Compatibility Issues Without Breaking Business Logic

When a finding arises, handle it in order:

1. **Identify source:** application code, generated code, dependency, agent, or runtime config.
2. **Identify kind:** compile, linkage, deprecation, illegal reflection, protocol, native, or behavioral change.
3. **Read migration guides/Javadoc/release notes:** understand replacements and semantic differences.
4. **Write a regression test** covering the old behavior that must be preserved.
5. **Update source/upgrade dependencies**, rather than merely suppressing warnings.
6. **Rebuild and re-scan** the exact artifact destined for deployment.
7. **Test in a production-like runtime**, especially rare error paths.

### 11.1. Example: Replacing a Date/Time API with Explicit Semantics

Legacy code might contain:

```java
// Illustrative code to remove:
int oldYear = new java.util.Date(timestampMillis).getYear();
```

`Date.getYear()` is deprecated and returns **year minus 1900**, not the full calendar year. Replace according to contract:

```java
import java.time.Instant;
import java.time.ZoneId;

int calendarYear = Instant.ofEpochMilli(timestampMillis)
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .getYear();
```

`timestampMillis` is a placeholder variable. Use a `ZoneId` matching the data contract; **never** replace `Date.getYear()` with `LocalDate.now().getYear()` when you need the year of a historical timestamp. Also do not assume switching to a full four-digit year is backward-compatible if a public API previously returned the 1900-offset value: check contracts and tests.

### 11.2. Do Not Work Around Issues with Unsupported APIs

Never swap one JDK internal API for another `jdk.internal.*` API or blanket-add `--add-opens=ALL-UNNAMED` without review. Migrating to supported public APIs, upgrading dependencies, or scoping module declarations narrowly is the sustainable strategy.

## 12. Post-Migration Testing Matrix

Do not put only "JUnit tests pass" in the report:

| Test Group | Example Scenarios | Evidence |
| --- | --- | --- |
| Unit | Pricing, rounding, validation, date/time logic | Test counts, passed/failed/skipped |
| API contract | JSON fields/types, status codes, pagination | Contract/schema diffs and tests |
| Database | JDBC driver, pool, transactions, rollback, generated keys | Integration logs, DB test results |
| Security | TLS/mTLS, certificates, authentication/authorization | Handshake/negative tests |
| Reflection/modules | JSON binding, ORM proxies, annotation processors, dynamic loading | Startup + integration tests on JDK 27 |
| Serialization | Reading pre-migration records, writing new records | Golden files / binary compatibility |
| Time zone/locale | DST, date boundaries, customer formatting | Fixed clocks, zone-specific tests |
| Concurrency | Timeouts, cancellation, ThreadLocal, thread safety | Stress tests / race-sensitive tests |
| Operational | Startup/shutdown, health probes, signal handling, logging | Smoke report in real runtime image |
| Performance | Normal/peak/burst/soak workloads | Latency/throughput/CPU/memory/GC report |

**Skipped tests require a reason.** An integration test skipped due to a missing test database means there is no evidence for JDBC behavior; never count it toward "passed."

### 12.1. Golden Datasets to Catch Behavior Drift

Maintain an immutable input/output set covering edge cases:

- Decimal values at rounding ties.
- Empty, invalid, and very large inputs.
- Timestamps across timezones and date rollovers.
- Records serialized on the previous version that must still deserialize.
- Error mappings when external databases/APIs fail.

Checksummed JSON/CSV files work well, provided they **contain no real personal data or secrets**. Document schema versions and exact comparison policies.

## 13. Standalone Runnable Example: Behavioral Probe Across Java 21 and 27

Create **`UpgradeProbe.java`** below. The program uses only **standard, stable APIs available since Java 21** so it can run on both JDK 21 and 27, verifying that upgrading the runtime **does not alter the tested logic**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class UpgradeProbe {
    record OrderLine(String sku, BigDecimal unitPrice, int quantity) {
        OrderLine {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (sku.isBlank()
                    || unitPrice.signum() < 0
                    || quantity < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    static BigDecimal quote(List<OrderLine> lines, BigDecimal shipping) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(shipping, "shipping");
        if (shipping.signum() < 0) {
            throw new IllegalArgumentException("Invalid shipping fee");
        }

        BigDecimal subtotal = BigDecimal.ZERO;
        for (OrderLine line : lines) {
            subtotal = subtotal.add(
                    line.unitPrice().multiply(
                            BigDecimal.valueOf(line.quantity())));
        }
        return subtotal.add(shipping)
                .setScale(2, RoundingMode.HALF_EVEN);
    }

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
                new OrderLine("A", new BigDecimal("10.00"), 2),
                new OrderLine("B", new BigDecimal("0.335"), 3));

        BigDecimal total = quote(lines, new BigDecimal("2.50"));
        if (!new BigDecimal("23.50").equals(total)) {
            throw new AssertionError("Unexpected quote: " + total);
        }

        LocalDate date = LocalDate.ofInstant(
                Instant.parse("2026-11-27T00:00:00Z"),
                ZoneOffset.UTC);
        if (!LocalDate.of(2026, 11, 27).equals(date)) {
            throw new AssertionError("Unexpected calendar date");
        }

        boolean rejectedNegativeShipping = false;
        try {
            quote(lines, new BigDecimal("-1.00"));
        } catch (IllegalArgumentException expected) {
            rejectedNegativeShipping = true;
        }
        if (!rejectedNegativeShipping) {
            throw new AssertionError("Missing input validation");
        }

        System.out.println("QUOTE_TOTAL=" + total.toPlainString());
        System.out.println("DATE_UTC=" + date);
        System.out.println("INVALID_SHIPPING_REJECTED=true");
    }
}
```

**Data and formula:** `20.00 + (0.335 × 3) + 2.50 = 23.505`; rounded to two decimal places under `HALF_EVEN` yields `23.50`. The example deliberately tests a half-way rounding tie to catch accidental switches to `HALF_UP`.

### 13.1. Compiling with JDK 27 While Retaining a Java 21 Target

```shell
# Run with JDK 27 tools; emit class files targeting Java 21.
javac --release 21 -d out UpgradeProbe.java

# Run on Java 27.
java -cp out UpgradeProbe

# Run the exact same class files with java 21 from an installed JDK 21.
# Use the actual /path/to/jdk21/bin/java path.
/path/to/jdk21/bin/java -cp out UpgradeProbe
```

Expected output on both runtimes:

```text
QUOTE_TOTAL=23.50
DATE_UTC=2026-11-27
INVALID_SHIPPING_REJECTED=true
```

`--release 21` matters when the artifact must still support Java 21. Once a product decides to **drop Java 21 support**, build with `--release 27` and no longer run the artifact on JDK 21.

### 13.2. Why Is This Not a Performance Benchmark?

The program only checks **deterministic outputs**. It does not measure latency, throughput, GC, or memory; passing **does not prove** a large application is unaffected by JDK 27. It is a **smoke/golden test** bridging compatibility checks and methodical performance measurement.

### 13.3. Limitations of the Program

It contains no JDBC, TLS, third-party drivers, HTTP servers, framework reflection, or serialization. Those paths must be verified by **actual integration tests** of the Order Quote Service; never report "database/TLS PASS" merely because `UpgradeProbe` succeeded.

## 14. Practical Build, Scan, Test, and Packaging Pipeline

In real projects, commands are orchestrated via Maven/Gradle/CI. Example flow:

```text
Tagged commit
        |
        v
JDK 27 toolchain + dependency lock
        |
        v
Compile + lint + unit tests
        |
        v
Build deployable JAR/container
        |
        +----> jdeps / jdeprscan / findings report
        |
        +----> integration / API / security tests
        |
        +----> performance candidate run
        |
        v
Compatibility & performance evidence
        |
        v
Review and canary / rollback decision
```

Depending on the build tool, the exact "compile → test → package" order may vary; the invariant is that **every scan and performance test must tie to an identified artifact version**.

### 14.1. Record Each Gate's Status, Not Just Test Counts

| Gate | PASS Condition |
| --- | --- |
| Build | Compiler succeeds, target release matches contract |
| Dependency | Runtime graph resolves completely |
| Static scan | Zero blocker findings, remaining exceptions have owners |
| Regression | Mandatory suites executed; all failures triaged |
| Integration | DB, TLS, serialization, modules, and critical services evidenced |
| Performance | Identical workload/environment comparison; meets SLO thresholds |
| Security | No unapproved risky APIs or flags |
| Operations | Health checks, canary, alerting, and rollback verified |

A gate may be **NOT RUN** or **INCOMPLETE**. Never default them to PASS merely because no errors were printed.

## 15. Designing Performance Measurements: Compare Identical Workloads, Do Not Guess from Logs

To answer "is Java 27 faster?", distinguish **application performance testing** from **microbenchmarking**:

- **Application/load test:** realistic concurrent requests across HTTP/database/cache measuring end-to-end latency and throughput.
- **Microbenchmark:** measuring an isolated method/hot path using **JMH** (*Java Microbenchmark Harness*) with proper warm-up, forks, iterations, and result consumption. JMH is an OpenJDK tool **external to Java SE** and does not replace load testing.

Timing a small loop with `System.nanoTime()` or comparing two console prints is **insufficient** to claim JVM performance gains. JIT can eliminate dead code, warm-up may be incomplete, GC or CPU scaling can add noise, and real tail latency goes unobserved.

### 15.1. Fixing the Traffic Profile

Illustrative workload profile:

| Endpoint | Request Share | Characteristics |
| --- | ---: | --- |
| `POST /quotes` | 55% | Totals, validation, JSON serialization |
| `GET /quotes/{id}` | 30% | DB/cache reads |
| `POST /orders` | 10% | Transaction + partner call |
| `GET /health/ready` | 5% | Health/readiness check |

These shares are **not real production data**. In practice, use observed traffic distributions or a business-approved load profile.

### 15.2. Open-Loop and Closed-Loop Are Not Equivalent

If a load driver sends the next request **only after the previous request returns**, a slowing system **automatically throttles the offered request rate**. That hides tail latency under overload (*coordinated omission*).

To evaluate capacity at a **fixed arrival rate**, use a load generator that schedules request arrivals independently over time and tracks **dropped/scheduled requests** plus wait times. Closed-loop tests can complement this to simulate users with think time, provided the model is documented clearly.

### 15.3. Defining Warm-Up and Measurement Windows

Hypothetical protocol:

1. Start the service and wait for health/readiness to succeed.
2. Warm up for 5 minutes (excluded from primary metrics).
3. Measure 10 minutes at normal load.
4. Measure 10 minutes at peak load in a separate run.
5. Execute at least 5 repetitions or enough runs to estimate real variance.
6. Store raw histograms or request-level aggregates with accurate percentile math.

**5 minutes, 10 minutes, and 5 repetitions are all illustrative**; tune them to JIT/GC stabilization time, load scale, and required precision. Interleave baseline/candidate runs when feasible to reduce time-of-day and infrastructure drift bias.

## 16. Metrics to Collect Together

| Metric | Meaning | Common Misinterpretation |
| --- | --- | --- |
| **RPS/throughput** | Successful requests or operations per second | Higher throughput may stem from skipping errors/validation |
| **Latency p50/p95/p99** | Response time distribution | Cannot average per-minute p99s to get overall p99 |
| **Error/timeout rate** | Fraction of failed and timed-out outcomes | Must include rejected/dropped requests |
| **CPU utilization** | CPU usage and throttling | 100% of a 2-vCPU quota differs from 100% of 8 vCPUs |
| **RSS/container memory** | Total resident memory / deployment cap | `-Xmx` is only heap, not the whole process |
| **Heap used/committed/live set** | Java memory pressure | A low snapshot does not prove absence of leaks |
| **GC pause p99/max** | Stop-the-world GC tail latency | Not equal to total application p99 |
| **GC CPU/overhead** | GC work affecting throughput | GC also does concurrent work beyond pauses |
| **Allocation rate** | Object/byte creation rate over time | A burst differs from steady-state rate |
| **Startup/readiness time** | Boot cost, crucial for autoscaling | JIT/heap pre-touch involve trade-offs |
| **DB connection pool wait** | Time waiting on external resources | Can bottleneck even when GC is healthy |
| **Queue depth/rejections** | Backpressure at peak/burst | Measuring only successes masks overload |

### 16.1. Collect Within Synchronized Time Windows

Synchronize timestamps/timezones across the service, load generator, database, and telemetry. When request p99 spikes, check whether a **GC pause, CPU throttling, network error, or DB wait** occurred at the exact same instant.

### 16.2. Distinguish Request Latency from GC Pauses

A 40 ms GC pause does not automatically add 40 ms to **every request**; it may overlap multiple requests, OS scheduling, and other delays. Never estimate API latency by multiplying GC pauses by request counts. Verify via tracing and histograms.

## 17. Recording GC Logs and Verifying the Collector Before Comparing

HotSpot uses **Unified Logging** via `-Xlog`, rather than legacy GC logging flags.

Example startup in a test environment:

```shell
java \
  -Xms512m -Xmx2g \
  -Xlog:gc*:file=artifacts/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar order-quote.jar
```

`order-quote.jar` and the `artifacts/` directory must exist in a real project; this command **does not create** application files or paths. Heap sizes here are illustrative and must fit within the container memory budget.

### 17.1. Key Signals to Extract from GC Logs

| Signal | Interpretation |
| --- | --- |
| `Pause Young`, `Pause Mixed` | G1 collection types; inspect counts, p95/p99/max, and durations |
| `Pause Full` | Full-heap collection that can stall long; investigate if seen under normal load |
| `Humongous regions` | Regions for large objects; inspect trends and allocation patterns |
| `Evacuation Failure` | Unable to evacuate some objects; check headroom/pinning |
| `Concurrent Mark` | Marking duration/progress while app threads run |
| `User/Sys/Real` | Phase CPU time vs. elapsed time; not interchangeable metrics |

Candidate **GC pause p99** does not automatically mean "improved API p99"; inspect both alongside throughput, CPU, allocation, and RSS.

### 17.2. Do Not Keep Old GC Flags Simply Because They Have Existed Long

The first upgrade round should compare baseline/candidate under an **explainable heap/collector policy**. If an app carries a long list of GC flags copied from an ancient JDK, verify their validity and meaning against Java 27 documentation, remove obsolete flags, and evaluate each remaining flag.

To isolate the impact of new GC ergonomics, run a secondary experiment after establishing the main baseline, **without changing heap, collector, thread pools, and DB size simultaneously**.

## 18. Collecting JFR/JVM Diagnostics Purposefully

**Java Flight Recorder (JFR)** is the standard JDK tool for capturing and analyzing runtime events. On JDK 27, use `jcmd` to start a recording for a running Java process (assuming PID `12345`):

```shell
# Verify JVM process and active flags.
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info

# Start a 120-second JFR recording.
jcmd 12345 JFR.start \
  name=upgrade-review \
  settings=profile \
  duration=120s \
  filename=artifacts/upgrade-review.jfr

# Inspect summary once the file is written.
jfr summary artifacts/upgrade-review.jfr
```

These commands require JDK tools on the host, permission to attach to the target JVM, sufficient disk/permissions, and a pre-created `artifacts/` directory. In containers, run tools inside the appropriate namespace/runner; never grant `jcmd` blanket access to arbitrary host PIDs.

### 18.1. Useful JFR Data

- GC pauses and safepoint behavior.
- Allocation hot spots and object statistics depending on recording settings.
- CPU load, thread scheduling, and blocking.
- Socket/file I/O events depending on enabled event types.
- Correlation context alongside request traces/metrics.

Do not turn on every event at maximum detail in production without evaluating **overhead and data sensitivity**. Recordings can contain class names, stacks, paths, or custom event payloads.

### 18.2. Distinguishing JFR from a Heap Dump

JFR captures time-series events; it **does not replace** a heap dump when analyzing retained object graphs. Heap dumps can contain tokens, passwords, and personal data while consuming large amounts of disk and pausing the application. Never capture heap dumps automatically as part of routine benchmarks.

### 18.3. When RSS Rises While Heap Stays Flat

Enable **Native Memory Tracking (NMT)** when justified:

```shell
# Must be enabled at JVM startup.
java -XX:NativeMemoryTracking=summary -Xmx2g -jar order-quote.jar

# Query the target JVM process later.
jcmd 12345 VM.native_memory summary
```

NMT adds overhead and does not necessarily cover all native allocations from libraries outside the JVM. Pair it with container/OS memory metrics to investigate RSS, direct buffers, thread stacks, and native code.

## 19. Micro-Level Benchmarking with JMH When Diagnosing Causes

When load tests show lower candidate throughput and you need to pinpoint which hot path changed, create a dedicated **JMH benchmark** for that specific CPU-bound unit (serialization, hashing, parsing, mapping, etc.). Never wrap a loop with `System.nanoTime()` in `main` and declare which JVM is faster.

A skeleton usable after generating a **valid JMH project** via the official archetype:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class QuoteBenchmark {
    private final BigDecimal price = new BigDecimal("0.335");
    private final BigDecimal quantity = BigDecimal.valueOf(3);

    @Benchmark
    public BigDecimal calculate() {
        return price.multiply(quantity)
                .add(new BigDecimal("2.50"))
                .setScale(2, RoundingMode.HALF_EVEN);
    }
}
```

**Note:** This benchmark cannot build with the JDK alone. It requires JMH dependencies and **annotation processing/bytecode generation** per the official archetype/build config; JMH is a standalone OpenJDK Code Tools project.

### 19.1. Why JMH Is Needed

JMH handles many classic microbenchmarking pitfalls:

- Warm-up allowing JIT profile-guided compilation.
- Multiple forks reducing single-JVM process state bias.
- Proper measurement iterations, modes, and confidence intervals.
- Consuming return values to prevent dead-code elimination.
- State scoping and setup to isolate the exact work under study.

JMH does not automatically guarantee a bug-free benchmark: workloads, state design, parameter inputs, and result consumption still require careful review.

### 19.2. Microbenchmark Results Do Not Represent the Whole Service

A 12% faster `BigDecimal` calculation in JMH **does not promise** a 12% faster HTTP API. The service may be bounded by DB/network, JSON parsing, GC, or queuing. Use microbenchmarks strictly as **investigative evidence**; base release decisions on **end-to-end workloads/SLOs**.

## 20. Collecting Reproducible Data: A/B Design Over Cherry-Picking

Key principles:

1. **Identical data, images/environments, and load generators**; record exact versions/hashes.
2. **Avoid uncontrolled resource contention** between two services sharing CPU/RAM/DB if it adds noise.
3. **Full warm-up**, excluding startup from steady-state latency unless explicitly measuring startup.
4. Run **multiple repetitions**; report every run instead of keeping only the best one.
5. Avoid comparing B run in the morning against A run last week on different hardware; prefer `A → B → B → A` or other interleaving when the environment allows.
6. Record scheduled/sent/completed/failed/timed-out/dropped requests to spot an overloaded load driver.
7. Ensure **the client/load generator has headroom**; if it hits CPU/network limits, you are measuring the load generator rather than the service.
8. For percentiles, use raw histograms/request-level aggregation; **never average per-minute p99s** and call that the overall p99.

### 20.1. Variance Can Exceed the Measured Difference

If A yields p99s of 225, 245, 230 ms and B yields 224, 235, 233 ms, picking `245 → 224` to claim an 8.6% speedup is methodologically wrong.

Report the **distribution across runs**, sample counts, and median/IQR or confidence intervals where feasible. If the difference sits inside the noise band, the honest conclusion is **no reliable evidence of change yet**, not "Java 27 is definitely faster."

### 20.2. Both Absolute SLO and Baseline Comparison Must Pass

Suppose p99 drops from 600 to 500 ms, yet the SLO requires p99 under 250 ms. That is a **relative improvement** yet still a **FAIL** on the absolute target. Conversely, p99 rising from 100 to 108 ms stays under a 250 ms SLO yet may violate a "no >5% regression" policy. Publish both gates clearly.

## 21. Performance Report Formulas

**Successful request throughput**:

\[
\text{success RPS} = \frac{\text{successful requests}}{\text{measurement duration (seconds)}}
\]

**Error rate** (per a pre-declared definition, e.g., all failures/timeouts/rejections divided by all scheduled attempts):

\[
\text{error rate (\%)} =
\frac{\text{failed + timed out + rejected}}{\text{total scheduled attempts}} \times 100
\]

**Percentage change of a metric**:

\[
\Delta_{\%} = \frac{B-A}{A} \times 100
\]

Where `A` is the baseline and `B` is the Java 27 candidate. `A` must be non-zero. For **lower-is-better** metrics like latency/CPU/RSS: `Δ% < 0` is typically an improvement if no other goal regressed. For **higher-is-better** metrics like sustainable throughput: `Δ% > 0` is typically an improvement.

### 21.1. Separate Fixed-Load Throughput from Peak Capacity

When a load generator sends **3,000 requests/second** and both runtimes serve nearly all of them, A and B will show **nearly identical throughput**; you cannot conclude they have equal **peak capacity**. To compare headroom, run a dedicated **capacity test**, ramping arrival rates under control until hitting each runtime's SLO/error threshold.

"Capacity RPS" numbers are only meaningful when the **sustainable capacity** criterion is identical, such as "highest load sustained for 10 minutes while p99 and error rate remain within thresholds."

### 21.2. Rejected Work Must Not Vanish

If A receives 3,000 requests/second with 2,500 succeeding while B succeeds on 2,950, never compute latency solely over the 2,500/2,950 successes while ignoring timeouts/drops. Report **success latency, error rate, and completed vs. scheduled throughput** side by side to avoid the illusion of a faster app achieved by dropping work.

## 22. Illustrative Report Table: Hypothetical Data, Not an Executed Benchmark

The figures below are **constructed to demonstrate how to read a report**. Assume both runtimes receive a normal-load arrival rate of **3,000 req/s** with adequate warm-up/repetitions, alongside a separate capacity test:

| Illustrative Metric | Java 21 (A) | Java 27 (B) | Change |
| --- | ---: | ---: | ---: |
| Scheduled arrival rate | 3,000 req/s | 3,000 req/s | 0% |
| Successful throughput | 2,997 req/s | 2,997 req/s | 0% |
| Error/timeout/rejection | 0.10% | 0.10% | 0 pp |
| API p50 | 46 ms | 43 ms | -6.5% |
| API p95 | 145 ms | 138 ms | -4.8% |
| API p99 | 240 ms | 225 ms | -6.25% |
| Process CPU utilization | 72% | 68% | -4 pp |
| Peak container RSS | 1.78 GiB | 1.64 GiB | -7.9% |
| GC pause p99 | 43 ms | 35 ms | -18.6% |
| Max sustainable RPS (separate capacity test) | 3,900 | 4,050 | +3.85% |

Proper interpretation:

- At the **same normal arrival rate**, Java 27 shows lower p99, CPU, and RSS in this illustrative table.
- **Successful throughput at fixed load did not increase**, because both already served nearly the full offered load.
- The separate capacity test suggests max RPS at the same SLO could rise by 3.85%; **do not** fold that figure into the normal-load throughput row.
- A good normal-load result **does not prove** the candidate meets peak-load SLOs.

### 22.1. Example of a FAIL Gate Despite Normal-Load Improvement

A separate peak-load run with hypothetical numbers:

| Peak Scenario | Java 21 (A) | Java 27 (B) |
| --- | ---: | ---: |
| API p99 | 280 ms | 325 ms |
| Relative p99 increase | — | **+16.1%** |
| Max allowed regression policy | — | **+10%** |

If the acceptance gate mandates `p99 increase <= 10%`, the candidate **FAILs** at peak load despite improving at normal load. The sound decision is **NO-GO** until the source of the regression is identified and mandatory checks are rerun.

Values 280/325 ms are **hypothetical numbers** illustrating decision-making, not a claim that Java 27 is slower than Java 21 in reality.

### 22.2. Accounting for Uncertainty in Decisions

If a difference is 1–2% while run-to-run variance swings ±8%, record **INCONCLUSIVE**, extend measurement or stabilize infrastructure instead of declaring a "performance gain" PASS. Gate thresholds should come with pre-agreed policies on **sample size, confidence/variance, and outliers**.

## 23. Final Report Structure for Decision Makers

An **upgrade report** should pair machine-readable attachments (CSV/JSON/CI artifacts) with human-readable explanation:

```text
Upgrade Assessment
  1. Scope & owners
  2. Runtime/build/dependency inventory
  3. Compatibility findings & remediation
  4. Regression/integration/security test results
  5. Workload & measurement protocol
  6. Baseline vs candidate metrics
  7. Risks, exceptions & unknowns
  8. Go/No-go gates
  9. Rollout, rollback, monitoring
 10. Reproducibility appendix
```

### 23.1. Core Information Template

| Report Field | Example Entry (Hypothetical) |
| --- | --- |
| Target JDK | Java 27.x, vendor/build pinned in CI |
| Baseline JDK | Java 21.x, vendor/build pinned in CI |
| Application revision | Baseline/candidate artifact SHAs |
| Dependency scan | `jdeps` 0 blockers **after complete classpath** |
| Deprecated API scan | `jdeprscan` 2 findings, 2 fixed, 0 accepted |
| Compiler | No errors, 0 removal warnings |
| Regression | 612 passed, 0 failed, 3 skipped with reasons |
| DB/TLS/module integration | PASS for cases listed in test inventory |
| Normal-load | PASS per metrics in illustrative table |
| Peak-load | FAIL due to +16.1% p99 in example |
| Open risks | Investigate peak latency, owner/perf ticket |
| Decision | **NO-GO** until peak regression is resolved |

Counts like `612/3` and `2 findings` are strictly formatting examples, **not collected data**. In real reports, every row must link to a CI run, logs/reports, and artifact hashes.

### 23.2. Do Not Turn Reports "Green" by Dropping Tests or Fields

If a scan lacked full dependencies, mark **SCAN INCOMPLETE**. If database integration did not run, mark **NOT RUN**. If p99 breached a gate, mark **FAIL**. "Missing data" must never be conflated with "tested and passed."

## 24. Investigating Regressions Before Blaming Java 27

In the Section 22 peak-load example, p99 rose from 280 to 325 ms. That is a **signal to investigate**, not direct proof JDK 27 caused it. Trace step by step:

```text
Candidate peak p99 increases
           |
     CPU-bound / throttled?
       /        \
     yes         no
     |            |
  CPU/GC/JIT   DB/pool wait increased?
                  /        \
                yes         no
                |            |
          DB/query/locks   GC/safepoint?
                               /       \
                             yes       no
                             |           |
                     Allocation/GC    Network,
                     and JVM flags    queue, app
                               \       /
                                v     v
                      Isolate + reproduce
                                |
                         Test one change
                                |
                        Repeat A/B runs
```

### 24.1. Common Root Causes

| Symptom | Measurements to Inspect | What Not to Do Immediately |
| --- | --- | --- |
| High p99 coinciding with DB pool wait | Active connections, borrow wait, slow queries | Blindly increase JVM heap |
| CPU throttling on candidate | Cgroup quota, CPU time, run queue | Blame G1 simply because GC ran |
| GC pauses genuinely increased | `-Xlog:gc*`, JFR, live set, humongous regions | Tweak multiple GC flags at once |
| RSS grew while heap stayed flat | NMT, direct buffers, native threads | Increase `-Xmx` |
| Slower startup | Class loading, JIT warm-up, pre-touch, module resolution | Use steady-state benchmarks to judge startup |
| Anomaly isolated to TLS | Handshake traces, cipher/protocol/provider | Disable certificate validation |
| Reflection warnings | Framework/agent versions, deep access sites | Add indefinite global `--add-opens` |
| Latency rises with queued requests | Queue length, admission/backpressure, error counts | Measure only successful requests while ignoring drops |

### 24.2. Testing a Hypothesis

Form a specific hypothesis, e.g., "candidate has higher allocation because the JSON mapper dependency was upgraded alongside the JDK." Then:

1. Diff dependencies and app commits to confirm whether the JSON mapper actually changed.
2. Capture an allocation profile under the **exact same workload**.
3. Compare hot paths/JFR events and GC metrics with all else held equal.
4. Test reverting that dependency to a verified compatible version (if viable) or applying an isolated fix.
5. Rerun enough repetitions; if the gap disappears, document the causal link.

Never mistake a coincidental correlation for causation.

## 25. Canary Rollout and Conditional Rollback Process

Once **all mandatory gates PASS**, execute a staged rollout:

```text
Approved artifact + JDK 27 image
                |
           Staging smoke
                |
         Canary 1% traffic
                |
         Monitor agreed SLOs
                |
         Canary 5% -> 25%
                |
          Full rollout 100%
                |
       Post-deployment review

If any gate FAILs at any stage:
  -> Stop promotion
  -> Roll back runtime/artifact when safe
  -> Capture evidence
```

Percentages **1%, 5%, 25%, 100%** are illustrative. Real systems may roll out by instance, region, tenant, or traffic class. What matters is having **observability and stop conditions defined before starting**.

### 25.1. Canary Metrics to Watch

- Unusual HTTP 5xx/4xx rates, timeouts, and request rejections.
- p95/p99 latency by endpoint and traffic class compared against control.
- CPU throttling, RSS/container restarts, OOMKilled events.
- GC pause distribution and Full GC events.
- DB pool acquisition waits/timeouts, TLS/auth failures.
- New errors in logs: linkage, reflection, native agents.
- Startup/readiness, graceful shutdown, and rollback duration.

**An overly tiny canary** may not receive enough traffic to expose peak-load bugs or rare GC cycles. Pair canary rollouts with prior load testing and monitor over enough time/volume matching the risk.

### 25.2. What Makes a Rollback Safe?

"Switching the image back to Java 21" is only safe if the new version has **not** written backward-incompatible data, schemas, tokens, or messages. Verify:

1. Are database migrations compatible with both old and new versions during the rollback window?
2. Does JSON/binary serialization remain readable by the old version?
3. Were key/certificate/token formats altered?
4. Did new libraries persist storage state that old code cannot parse?
5. Are the old dependencies/runtime image still available and securely maintained during the transition?

If state changes are irreversible, **code rollback alone is insufficient**. Design expand/contract schemas, compatibility windows, or another approved recovery plan.

### 25.3. Separate Functional Rollbacks from Performance Rollbacks

If a regression miscalculates money or leaks data, it is a critical blocker. If a minor performance variance stays within approved policy bounds, a rollback may be unnecessary. Define **impact-based severity thresholds** instead of one blanket rule for every metric.

## 26. CI/CD Gates: Automate Checks, Let Engineers Explain Exceptions

A pipeline can be structured into stages:

```text
Stage 1. Build/test
  - Pin JDK 27 vendor/build
  - Compiler --release target + -Xlint
  - Unit tests + style/static quality

Stage 2. Artifact review
  - Dependency inventory/SBOM
  - jdeps internals & missing-deps
  - jdeprscan --release 27 and --for-removal
  - Known API/launch-option compatibility checks

Stage 3. Integration
  - Database, TLS, HTTP, serialization, agents
  - Staging startup/shutdown and health

Stage 4. Performance
  - Reuse identical workload configuration
  - Export raw/load + JVM metrics and reports
  - Evaluate SLO and confidence/variance

Stage 5. Decision
  - PASS/FAIL/INCOMPLETE evidence by gate
  - Review exceptions and owner signatures
  - Approve canary/rollback playbook
```

### 26.1. Rule Against Turning "Unknown" into "Pass"

| Scan/Test Outcome | Status | Releasable? |
| --- | --- | --- |
| Tests ran and assertions passed | **PASS** | Potentially, if other gates pass |
| Tests ran and failed | **FAIL** | No if mandatory gate |
| Tests skipped due to missing environment | **NOT RUN** | No if mandatory gate |
| Scanner lacked classes/dependencies to analyze | **INCOMPLETE** | Must supply inputs or approved exception |
| Finding accepted with owner/expiry | **ACCEPTED RISK** | Policy-dependent, not an automatic PASS |
| Performance variance too high | **INCONCLUSIVE** | Must re-measure if mandatory gate |

A "green" pipeline merely because a scan command returned exit code 0 **does not prove** compatibility. CI should inspect **scan completeness, finding severity, and exact artifact linkage**.

### 26.2. Do Not Automatically Suppress Every Warning

In your own application source, `javac -Werror:removal` prevents for-removal APIs from creeping back in. For binary libraries, rely on `jdeprscan` and vendor inventories. For reflection/native paths, use integration tests; suppressing warnings or broadly opening modules are risky workarounds.

## 27. Practice Scenarios with Grading Criteria

Apply these to a service or test artifact under your control. Never use real customer data; use an anonymized staging dataset.

**Exercise A — Compatibility inventory**

1. Choose a baseline JDK and Java 27 candidate; record vendor/build/OS/flags.
2. Build or choose an application artifact; record the dependency inventory.
3. Run `jdeps --jdk-internals` and `--missing-deps` with a complete classpath.
4. Run `jdeprscan --release 27` and `--for-removal`.
5. Enable `-Xlint:deprecation,removal,unchecked,rawtypes` in the build.
6. Produce a findings table listing source/artifact, severity, owner, action, and status.

**Completion criteria:** Never mark a scan PASS while resolution errors remain; identify at least one finding class matching actual tool output or state "none found within scanned scope"—never fabricate findings.

**Exercise B — Regression**

1. Compile `UpgradeProbe.java` with `--release 21` on JDK 27.
2. Execute those exact class files on Java 21 and Java 27.
3. Compare all output including totals, UTC date, and input validation.
4. Add at least three boundary test cases from your own application (rounding, date boundary, exception).

**Completion criteria:** Verify application output with assertions or snapshot comparisons rather than relying solely on exit code 0 without checking results.

**Exercise C — Performance report**

1. Select one normal workload and one peak workload.
2. Hold dataset, CPU/RAM, JVM flags, and load protocol equivalent.
3. Collect multiple runs of latency, throughput, errors, CPU, RSS, heap, and GC.
4. Compute `Δ%` in a table alongside variance.
5. Evaluate every acceptance gate and write **GO/NO-GO/INCONCLUSIVE**.

**Completion criteria:** Clearly state which figures are **measured** and which are **unmeasured/hypothetical**; include raw reports, run counts, artifact/JDK builds, and decision rationale.

## 28. Common Pitfalls in Benchmark-Backed Upgrade Projects

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Swapping only `JAVA_HOME` and declaring compatibility | Misses runtime/dependency issues | Run builds, scans, regression, and integration tests |
| Not pinning exact JDK vendor/build | Results cannot be reproduced | Pin and log toolchain versions |
| Running `jdeps` on source files | Wrong input (requires bytecode) | Build the artifact first |
| Using `jdeprscan` to declare all third-party APIs clean | Tool only checks Java SE deprecations | Check compiler warnings/vendor inventories |
| Ignoring `cannot find class` from scanners | Incomplete report | Fix classpath/module path |
| Using `--release 27` for a library still targeting Java 21 | Breaks backward compatibility | `--release 21`, test on both runtimes |
| Changing framework, DB, GC, and JDK simultaneously | Impossible to isolate regression cause | Narrow change scope or stage experiments |
| Timing a small loop in `main` | JIT/optimization/measurement bias | Use JMH for microbenchmarks and end-to-end load tests |
| Skipping JVM warm-up | Compares JIT/classloading instead of steady state | Separate startup from steady-state measurements |
| CPU-bound load generator | Measures client limits instead of server | Check generator headroom and dropped requests |
| Measuring only successful requests | Masks timeouts/rejections | Report full scheduled/completed/failed counts |
| Averaging per-minute p99s | Produces mathematically invalid overall p99 | Use raw histograms / proper aggregation |
| Setting `-Xmx` to 100% of container RAM | Risks OOMKilled due to native memory | Reserve headroom and measure RSS |
| Keeping only the best run | Cherry-picking | Run multiple repetitions and report variance |
| Ignoring peak-load FAIL because normal load improved | Ships a production regression | Enforce all mandatory gates |
| Treating JFR files as non-sensitive | Can leak runtime/context data | Restrict permissions and retention |
| Treating `-Werror` as an auto-fix | Only fails the build | Triage and remediate with assigned owners |
| Disabling TLS verification to pass integration | Critical security risk | Fix truststores/certificates properly |
| Forgetting schema/serialization rollback | Old version cannot read new state | Use expand/contract and test rollbacks |
| Presenting hypothetical numbers as real measurements | Misleading report, flawed decisions | Label illustrative data and cite real measurements |

## 29. Go/No-Go Checklist Before Deploying Java 27 to Production

1. **Is the new JDK on an approved version/patch?** Are support lifecycles and patch schedules verified?
2. **Is the exact source/dependency scope documented?** Are SHAs and artifact checksums recorded?
3. **Do build targets match the Java releases the product must support?**
4. **Is the dependency tree/SBOM complete, including agents and native libraries?**
5. **Did `jdeps` surface any unhandled internals, missing dependencies, or module errors?**
6. **Were `jdeprscan --release 27` and `--for-removal` run on the relevant artifacts?**
7. **Are necessary compiler warning categories enabled?** How many findings remain open?
8. **Do critical findings have owners, fix PRs, and verifying tests?**
9. **Were JDK 27 Release Notes reviewed for GC, compact headers, final-field reflection, and TLS?**
10. **Have frameworks/ORMs/JSON/JDBC/agents confirmed Java 27 support or been tested accordingly?**
11. **Does the regression suite cover money, dates/times, validation, and API contracts?**
12. **Did DB transactions/connection pools, TLS, and serialization integration tests PASS?**
13. **Do startup/readiness/shutdown pass on the exact new container image?**
14. **Does the load generator have sufficient headroom without silently dropping requests?**
15. **Are normal/peak/soak workloads, warm-up, and repetitions adequate?**
16. **Does the report include p50/p95/p99, RPS, errors, CPU, RSS, heap, GC, and sample counts?**
17. **Is fixed-load throughput separated from sustainable peak capacity?**
18. **Are JFR/GC logs and metrics aligned on the same time windows with proper access controls?**
19. **Is run-to-run variance low enough to support a conclusion?**
20. **Did all absolute and relative gates PASS?** Are any gates NOT RUN/INCOMPLETE?
21. **Is there a clear decision record: GO/NO-GO/INCONCLUSIVE with rationale?**
22. **Does the canary have stop thresholds, on-call owners, and dashboards ready?**
23. **Is rollback compatible with database schemas, serialized data, and credentials?**
24. **Is there proof of a tested rollback, not merely a paper plan?**
25. **Does every number in the report have a measurement source or an explicit hypothetical label?**

## 30. Summary

An upgrade project to **Java 27** is trustworthy only when **compatibility and performance are proven within a unified evidence package**. `jdeps`, `jdeprscan`, and compiler warnings uncover risks early; regression/integration tests verify preserved behavior; and load testing, JFR, and GC telemetry reveal actual effects on latency, throughput, CPU, and memory.

The goal is not making every number look "better than Java 21." The goal is **contract correctness, operational safety, meeting SLOs, and safe rollback**. An upgrade with better normal-load p99 that fails a peak-load gate remains **NO-GO** until resolved or until policy is formally amended with justification.

A sustainable workflow is **pin environments → baseline → inventory/scan → remediate → regression → repeated load tests → transparent PASS/FAIL/UNKNOWN reporting → canary/rollback**. That same methodology carries forward to subsequent JDK releases, replacing ad-hoc flag copying or gut impressions about the JVM.

## References

- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — changes, compatibility warnings, and features in JDK 27 GA.
- [Oracle — Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — patches and change notes across the JDK 27 family.
- [Oracle — Java SE 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — migration workflow, removed APIs, security, and runtime changes.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — G1 default, compact headers, JFR redaction, final-field warnings, and key changes.
- [Java SE 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — dependency graph analysis, JDK internals, and multi-release JARs.
- [Java SE 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — scanning deprecated APIs in Java SE bytecode.
- [Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, `-Xlint`, and `-Werror`.
- [Java SE 27 — java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — heap, runtime options, GC logs, and environment.
- [Java SE 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — JVM flags, heap info, and JFR commands.
- [Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, NMT, and runtime diagnostics.
- [Java SE 27 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — G1 pause/throughput tuning and diagnostics.
- [OpenJDK — JMH](https://github.com/openjdk/jmh) — authoring, running, and analyzing JVM microbenchmarks.
- [OpenJDK — JEP 523](https://openjdk.org/jeps/523), [JEP 534](https://openjdk.org/jeps/534), [JEP 536](https://openjdk.org/jeps/536) — default G1, compact object headers, and JFR redaction.
