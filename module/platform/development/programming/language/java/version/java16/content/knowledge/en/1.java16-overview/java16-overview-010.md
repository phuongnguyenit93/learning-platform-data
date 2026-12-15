# Defining Acceptance Criteria When Adopting Java 16 Features in an Application

> **Chapter:** Java 16 Overview  
> **Scope:** Turn finalized Java 16 features into verifiable pre-release acceptance criteria. Focuses on records, pattern matching for `instanceof`, the Stream API, application packaging, and platform changes that remain relevant on modern JDKs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Write acceptance criteria with explicit preconditions, actions, and observable outcomes.
2. Define specific criteria for records, pattern matching, and the Stream API.
3. Verify the Java baseline, source/binary/behavioral compatibility, and supported runtimes.
4. Evaluate packaging with `jpackage` and runtime images according to deployment needs.
5. Audit internal API access, security, performance, and operational readiness.
6. Establish CI release gates so releases proceed only when critical criteria pass.

## 1. What Does Feature Acceptance Mean?

A feature is successfully adopted when it solves the intended requirement, upholds the application's contracts, and operates safely in the target environment. Source code compiling cleanly is only an initial condition.

For any change relying on Java 16 features, answer:

- **Functional correctness:** do outputs and exceptions match business requirements?
- **Platform clarity:** are the JDK, language level, API baseline, and minimum runtime explicitly defined?
- **Compatibility:** do source code, pre-compiled libraries, and application behavior remain valid?
- **Packagability:** does the distributable artifact include the right app, runtime, and resources?
- **Security:** does it avoid internal APIs or unnecessary access-opening flags?
- **Operability:** are logging, health checks, updates, and rollback covered?

Acceptance criteria should be written so someone else can execute them and reach a clear PASS/FAIL verdict without guessing the author's intent.

### Criterion Template

A clear criterion has three parts:

1. **Condition (Given):** input state or data.
2. **Action (When):** action performed by a user or system.
3. **Observable outcome (Then):** return value, state, exception, or verification evidence.

Example:

```text
Given: An OrderLine with a valid sku, quantity = 2, and unitPrice = 10.00.
When: The application constructs the record and computes subtotal.
Then: sku is normalized, subtotal equals 20.00, and the data cannot be mutated unexpectedly.
```

Avoid vague criteria such as "record works well" or "Stream runs fast." Those statements lack data, behavior, or thresholds to evaluate.

## 2. Defining Scope and Baseline Before Adoption

Java 16 was a non-LTS feature release and is past its update lifecycle. Its finalized features remain useful on newer JDKs, though a Java 16 runtime should not be the default for new systems.

Before implementation:

1. Specify the LTS JDK and vendor supported by your organization.
2. Specify the language/API baseline and the minimum runtime the application genuinely needs to support.
3. If validating code against Java 16, use a modern JDK compiler with `--release 16`.
4. Verify that frameworks, libraries, agents, build tools, and deployment environments support the chosen JDK.
5. Do not enable preview or incubator APIs to sign off on features finalized in Java 16.

### Environment Specification Table

| Component | Information to Record | Evidence |
| --- | --- | --- |
| Build JDK | Vendor, major version, update level | `java --version`, `javac --version` |
| Compile baseline | Target Java release | Compiler log showing `--release` |
| Bytecode | Major version matching baseline | `javap -verbose` |
| Test runtime | JDK executing unit/integration tests | Test process JVM logs |
| Production runtime | Actual JDK on server/container/desktop | `java.home`, `java.version` at app startup |
| Dependencies | Versions and minimum JDK requirements | Dependency tree, release notes, support matrix |
| Packaging | Runtime image or installer package | Artifact verification on target environment |

Do not assume `--release 16` proves an application runs on every Java 16 runtime. That flag validates language, platform APIs, and class files of the compiled source; dependencies, native libraries, reflection, and JVM behavior must still be verified independently.

## 3. Acceptance Criteria for Records

Records fit value-oriented data types with defined components and no need for mutable identity over time. Records were finalized in Java 16.

### Design Criteria

- Record components accurately represent the data forming the object's value.
- Compact constructors validate invariants immediately upon construction.
- Required values are null-checked; strings are normalized per business rules.
- Records are not chosen for mutable-state entities needing lifecycle identity merely for concise syntax.
- If a component holds a mutable collection, make a defensive copy when the contract requires immutability.
- Do not assume a record automatically provides deep immutability for all referenced objects.

### Example

```java
import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

### Record Acceptance Criteria

| ID | PASS Criterion | Verification Method |
| --- | --- | --- |
| REC-01 | All components represent data belonging to the record's contract | Review names, types, and component docs |
| REC-02 | Null/invalid inputs are rejected per documented contract | Unit test constructor with valid, null, and boundary inputs |
| REC-03 | Values are normalized consistently | Test accessors after construction |
| REC-04 | Two records with matching components per domain rules compare equal | Test `equals` and `hashCode` |
| REC-05 | Input collections cannot be mutated by callers to alter record state | Test defensive copy and exposed collection |
| REC-06 | Public constructors/accessors are not inadvertently changed to break callers | Compile callers and check binary compatibility when record is public API |
| REC-07 | Numeric rules and monetary scale are explicitly defined | Test `BigDecimal` per scale/rounding policy |

### Compatibility Note

Adding, removing, or changing the order or type of record components affects constructors, accessors, equality, and pre-compiled callers. If a record is part of a public API or serialized across system boundaries, define explicit criteria for schemas, data versioning, and migration strategies. Do not treat adding a component as a harmless internal edit.

## 4. Acceptance Criteria for Pattern Matching with `instanceof`

Pattern matching for `instanceof` became finalized in Java 16. It combines type checking with declaring a pattern variable, reducing manual casts.

Example:

```java
public final class OrderFormatter {
    private OrderFormatter() {}

    public static String describe(Object value) {
        if (value instanceof OrderLine line) {
            return line.sku() + " x " + line.quantity();
        }
        return "Unknown value";
    }
}
```

### Acceptance Criteria

| ID | PASS Criterion | Verification Method |
| --- | --- | --- |
| PAT-01 | Matching branch uses the pattern variable and returns the right result | Unit test with target type instance |
| PAT-02 | Unrelated types enter the fallback branch | Test with `String` or other objects |
| PAT-03 | `null` is handled properly; `null instanceof Type` evaluates to `false` | Unit test with `null` |
| PAT-04 | Pattern variable is used only within valid flow scope | Compile with release 16 |
| PAT-05 | Compound conditions use clear parentheses and logical order | Code review and test each boolean branch |
| PAT-06 | No redundant manual casts remain after pattern matching | Static review or code inspection |
| PAT-07 | Subtype/interface behavior matches contract | Test concrete implementations |

When combining `&&`, `||`, or negation, carefully verify flow scoping and parenthesize compound conditions to avoid ambiguity. Pattern matching for `instanceof` is not pattern matching in `switch`; do not put Java 16's preview switch pattern syntax into stable acceptance criteria.

## 5. Acceptance Criteria for the Stream API

Java 16 added `Stream.toList()` and `Stream.mapMulti()`. The most important acceptance criteria govern result contracts, order, mutability, and boundary inputs.

### Criteria for `Stream.toList()`

- The resulting list contains the exact expected elements.
- If the source has encounter order, the result preserves that order.
- The result cannot be modified via add, remove, or replace operations.
- If business logic needs a mutable list, copy it explicitly, e.g., `new ArrayList<>(stream.toList())`.
- Tests do not assert on the internal list implementation class.

### Criteria for `Stream.mapMulti()`

- The callback emits exactly 0, 1, or many elements per input element.
- No element is emitted when filter conditions fail.
- Emission order conforms to business rules and ordered sources.
- Empty inputs, empty groups, and boundary data are tested.
- No side effects or shared mutable state are used to collect results.
- Choose `mapMulti()` vs. `flatMap()` for readability; claim performance gains only after controlled benchmarking.

### Pipeline Example

```java
import java.util.List;

public final class OrderQueries {
    private OrderQueries() {}

    public static List<OrderLine> positiveLines(List<?> values) {
        return values.stream()
                .<OrderLine>mapMulti((value, downstream) -> {
                    if (value instanceof OrderLine line && line.quantity() > 0) {
                        downstream.accept(line);
                    }
                })
                .toList();
    }
}
```

### Stream Acceptance Criteria

| ID | PASS Criterion | Verification Method |
| --- | --- | --- |
| STR-01 | Output elements are exact | Unit tests asserting contents |
| STR-02 | Ordered sources preserve encounter order | Test with ordered lists |
| STR-03 | Each input emits 0..n outputs accurately | Test zero, single, and multiple emissions |
| STR-04 | Empty streams return contract-compliant results | Test empty list and reductions |
| STR-05 | `toList()` results are unmodifiable | Test `UnsupportedOperationException` |
| STR-06 | No side effects corrupt parallel execution | Review pipeline and test if parallel is used |
| STR-07 | Performance meets defined thresholds on representative data | Benchmark with warmup, multiple runs, and recorded environment |

Do not assume every Stream is ordered. If the source or pipeline does not guarantee ordering, criteria should compare contents as sets/bags or define explicit sorting.

## 6. Acceptance Criteria for Application Packaging

Java 16 finalized `jpackage` as an official packaging tool (JEP 392). It builds platform-specific application images or native installers. `jlink` builds custom runtime images and has existed since Java 9; do not confuse the two as the same new Java 16 feature.

Before choosing a packaging format, determine whether the application needs to:

- Run on machines with a centrally managed JDK/JRE.
- Bundle its own runtime image to reduce reliance on system-installed Java.
- Install as a native OS desktop package.
- Distribute as a container image for server deployments.

### Criteria for `jpackage`

| ID | PASS Criterion | Verification Method |
| --- | --- | --- |
| PKG-01 | Package includes the intended app version and required resources | Install on a clean machine and launch the app |
| PKG-02 | Bundled runtime or runtime prerequisite is explicitly declared | Inspect image and run without global JDK when self-contained |
| PKG-03 | Package is built for the right OS and architecture | Build and test on each target platform |
| PKG-04 | Entry point, app name, version, icon, and metadata are accurate | Inspect generated installer/app image |
| PKG-05 | Install, launch, upgrade, and uninstall succeed | Test full lifecycle on a clean test machine |
| PKG-06 | Config files, logs, and user data reside in proper directories | Verify permissions and paths after install |
| PKG-07 | Package is signed per platform distribution policy when required | Verify signatures and OS prompts |
| PKG-08 | Runtime and app version can be identified during diagnostics | Log version info at startup |

### Distinguishing Application Images and Installers

- **Application image:** a directory containing a launcher and components needed to run; suitable for testing or organization-managed distribution.
- **Native installer:** an OS-native package format, such as the corresponding installer formats on Windows, macOS, or Linux.
- **Runtime image:** a set of runtime components built with `jlink` or passed to packaging tools; must contain all modules the application uses.

`jpackage` produces output for the target platform. Build on the corresponding OS/architecture and test the package on a matching clean environment; do not assume one native installer can be built once and run unmodified across every OS.

### Example Packaging Commands

Example creating an application image from a JAR:

```bash
jpackage \
  --type app-image \
  --name OrderDesk \
  --input target \
  --main-jar order-desk.jar \
  --main-class vn.example.orders.Main
```

Example building a minimal runtime image first:

```bash
jlink \
  --add-modules java.base,java.desktop \
  --output runtime-image
```

The module list here is only an example; determine actual modules from your application and dependencies. When using a custom runtime image, configure packaging to bundle that exact image and test the entire startup and feature flow. Do not add or omit modules solely by copying examples.

### Criteria for `jlink` / Runtime Images

- All modules required by the application and its dependencies are present in the image.
- Modules loaded dynamically, via service loading, or via reflection are not stripped out.
- Image size fits within budget while keeping full functionality.
- The application starts on a clean machine without relying on any external JDK.
- JDK/runtime image updates follow security patching procedures.

Do not make smallest image size the sole goal. Prioritize completeness, patchability, and diagnosability.

## 7. Acceptance Criteria for Platform Changes and Strong Encapsulation

Java 16 changed the default to strongly encapsulate internal JDK components under JEP 396; Java 17 tightened it further under JEP 403. Applications and libraries should rely on public, documented APIs instead of internal access.

### Criteria

| ID | PASS Criterion | Verification Method |
| --- | --- | --- |
| JVM-01 | No unintended dependencies on internal JDK APIs | Run `jdeps --jdk-internals` on artifacts |
| JVM-02 | Reflection into other modules occurs only with explicit contracts and permissions | Integration tests on target JDK checking for `InaccessibleObjectException` |
| JVM-03 | No global access-opening flags are needed to run the app | Review JVM arguments and module config |
| JVM-04 | Dependencies and agents support the target JDK | Support matrix and tests with agents enabled |
| JVM-05 | No reliance on obsolete or temporary access-opening flags | Audit launch scripts and deployment config |

Run:

```bash
jdeps --jdk-internals application.jar
```

`jdeps` detects static references to internal APIs. It cannot catch every reflective access, dynamically constructed class name, or native behavior. Combine static scans with integration tests and logs on the real runtime.

If a legacy library requires opening a package via module flags, specify the exact module and package, document the reason, scope it tightly, test on the target JDK, and schedule a library upgrade. Never treat piling on access-opening flags as passing acceptance criteria.

### Charsets and Data

JEP 400 standardized the default charset to UTF-8 starting in Java 18. Applications requiring stable data formats should specify charsets explicitly rather than depending on environment defaults.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String content = Files.readString(
        Path.of("orders.csv"),
        StandardCharsets.UTF_8
);
```

Acceptance criteria:

- File, protocol, and data encodings are documented explicitly in contracts.
- Tests include Vietnamese characters and non-ASCII text.
- Read/write operations produce identical results across Windows, Linux, and macOS where supported.
- Legacy data is not altered across JDK upgrades or deployment environment changes.

## 8. Security, Performance, and Operability Criteria

Language usage may be valid while the application still fails production standards if it introduces security, performance, or operational risks.

### Security

- Do not log sensitive data from records or `toString()` when a record contains personal data, tokens, or secrets.
- Validate inputs and invariants before passing data into Stream pipelines.
- Avoid uncontrolled side effects inside pipelines, especially when switching to parallel streams.
- Keep dependencies and the JDK runtime patched under support policies.
- Store, sign, and distribute installers and artifacts through your organization's trusted pipeline.
- Enforce least-privilege permissions on files, data directories, and processes.

### Performance

Set thresholds from realistic workloads rather than assuming newer syntax is automatically faster.

| Metric | Sample Criterion | Evidence |
| --- | --- | --- |
| Latency | P95/P99 stays within endpoint budget | Before/after benchmarks or load tests |
| Throughput | Meets target load with representative data | Load test with recorded configuration |
| Memory | Heap and allocation stay within budget | Profiling/JFR or suitable observability tools |
| Startup | Startup duration meets SLO | Measured repeatedly in a comparable environment |
| Package size | Runtime image fits distribution limits | Measured on final artifact, not just the JAR |

When benchmarking `mapMulti()` against `flatMap()`, use identical data, JDK, configuration, proper warmup, and multiple iterations. Never turn a single microbenchmark into a production performance guarantee.

### Operability

- Log application version, JDK vendor/version, and runtime location on startup.
- Provide health checks reflecting critical dependencies.
- Document runtime and application update procedures.
- Maintain artifact and configuration rollback procedures.
- Provide dashboards or logs sufficient to detect startup failures, linkage errors, and performance regressions.
- Ensure installers do not overwrite user data during upgrades or uninstalls.

## 9. Release Gates in CI

Automate critical criteria in your pipeline so sign-off is repeatable. Every gate needs a concrete command or report; never mark PASS simply because a build step exited zero.

### Proposed Gates

| Gate | Check | PASS Condition |
| --- | --- | --- |
| GATE-01 — Compile | Clean build with approved JDK/toolchain and target release | Zero compiler errors; release recorded in logs |
| GATE-02 — Unit tests | Tests for records, pattern matching, and Streams | All required tests pass; no unplanned skips |
| GATE-03 — Compatibility | API baseline, dependency bytecode, source/binary compatibility | No dependency exceeds min runtime; public API changes reviewed |
| GATE-04 — Static checks | `jdeps`, compiler warnings, dependency/security scans | Zero blocker violations or only approved, tracked exceptions |
| GATE-05 — Integration | Tests with real database, filesystem, network, reflection, and agents | Integration contracts pass on target JDK runtime |
| GATE-06 — Packaging | Build app image/installer/runtime image | Install, launch, upgrade, and uninstall succeed on supported platforms |
| GATE-07 — Security | Dependency scan, artifact signature, file permissions, runtime config | Zero blocker vulnerabilities; artifacts built from trusted source |
| GATE-08 — Performance | Benchmarks/load tests against SLOs | Latency, throughput, memory, and startup within budget |
| GATE-09 — Operations | Verify logs, health checks, rollback, and runtime updates | Diagnosable, deployable, and reversible per runbook |

### Pipeline Diagram

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Clean build with chosen JDK"]
    B --> C["Compile with --release"]
    C --> D["Unit tests"]
    D --> E["Dependency, API, and static checks"]
    E --> F["Integration tests on target runtime"]
    F --> G["Package app/runtime image"]
    G --> H["Install and launch tests"]
    H --> I["Security and performance gates"]
    I --> J{"Do all required gates pass?"}
    J -->|No| K["Block release and archive failure evidence"]
    J -->|Yes| L["Approve release per workflow"]
    L --> M["Deploy with observability and rollback"]
```

If a gate does not apply, record the rationale and who approved the risk acceptance. Never delete a gate merely because it is failing the pipeline.

### Example Maven Release Configuration

With a `maven-compiler-plugin` version supporting the `release` property:

```xml
<properties>
    <maven.compiler.release>16</maven.compiler.release>
</properties>
```

Build and verify:

```bash
mvn clean verify
javap -verbose -classpath target/classes vn.example.orders.OrderLine
jdeps --jdk-internals target/java16-application.jar
```

The final commands serve as follow-up checks after the corresponding artifacts are built. Replace the JAR and class names with your project's actual artifacts. If the JAR is not produced during the active lifecycle, run `package` before analyzing the artifact.

### Evidence to Archive for Each Sign-Off

- Commit/revision and build tool versions.
- Actual JDK vendor, version, and toolchain.
- Release target and class file major version.
- Unit and integration test reports.
- Dependency tree and internal API analysis output.
- Packaged artifacts, checksums/signatures, and build platform.
- Installation, smoke test, security scan, and performance test results.
- Exception approvers and remediation deadlines.

## 10. Consolidated Acceptance Matrix

Use this table as a review checklist for a Java 16 change. Adjust thresholds to match product requirements and actual runtimes.

| Area | Mandatory Criteria | Minimum Evidence |
| --- | --- | --- |
| Scope | Chosen features are finalized and fit requirements | JEP/API specification and change description |
| Baseline | Build JDK, release, and minimum runtime documented | Build logs and CI configuration |
| Record | Invariants, equality, collection semantics, and compatibility tested | Unit tests and API review |
| Pattern matching | Matching, mismatch, `null`, and flow scope verified | Unit tests and compilation |
| Stream | Contents, order, empty cases, zero-to-many, and mutability tested | Unit tests; benchmarks if performance-critical |
| Dependencies | Every dependency supports target JDK/runtime | Dependency tree and vendor compatibility matrix |
| JVM/module | No unsupported internal API dependencies | `jdeps`, integration tests, JVM args review |
| Charset/data | Encoding explicitly defined; data unchanged unintentionally | Multilingual data and regression tests |
| Packaging | Runtime/modules/resources complete; install lifecycle passes | App image/installer tested on clean machine |
| Security | Dependencies and artifacts meet security policy | Scans, signatures, file permissions, config |
| Performance | Meets defined SLOs | Reproducible benchmarks/load tests |
| Operations | Logging, health checks, updates, and rollback ready | Runbook and deployment drill |

## 11. GO / NO-GO Decision

### GO When

- All used features are finalized and do not rely on preview/incubator APIs.
- Builds use a currently supported JDK; baseline and runtimes are explicitly documented.
- Unit, integration, and regression tests pass.
- No dependency bytecode exceeds the minimum supported runtime.
- Public API changes have undergone compatibility review.
- Packaged apps run on the target environment with all needed runtime/modules/resources.
- Security, performance, and operations gates meet agreed thresholds.
- Artifacts, logs, and reports are sufficient to reproduce the sign-off decision.

### NO-GO When

- It builds only on a developer laptop while CI or target runtime remains unverified.
- Test failures, linkage errors, unmanaged internal API access, or unsupported dependencies exist.
- Installers omit runtime/modules/resources or have not been tested on a supported platform.
- Data encoding or format changes outside the contract.
- Performance or security violates blocking thresholds.
- No plan exists for runtime updates, post-release monitoring, or rollback.

Exceptions may be granted only with defined scope, rationale, owner, mitigation, and expiration date. An exception must never become a permanent default.

## 12. Practice Exercises

### Exercise 1 — Write Record Criteria

Pick a record in your application. Write at least five acceptance criteria covering validation, equality, defensive copying, boundary values, and constructor/accessor compatibility.

### Exercise 2 — Write Pattern Matching Criteria

Pick a method taking `Object`. Write tests for matching types, mismatched types, `null`, and conditional branches. State the expected outcome for each case.

### Exercise 3 — Write Stream Criteria

Build a pipeline using `mapMulti()` and `toList()`. Define cases emitting 0, 1, and many elements; test ordering, empty streams, and attempts to mutate the output list.

### Exercise 4 — Validate an Application Package

Create an application image with `jpackage`. Write a checklist covering clean machine, runtime, launcher, resources, signing, upgrades, and uninstallation. If the application is not a desktop app, explain why a different packaging approach fits better.

### Exercise 5 — Define CI Release Gates

Add build, unit tests, dependency scans, integration tests, and packaging tests to CI. Identify which gates block release and which reports must be archived.

### Exercise 6 — Make a Release Decision

A project compiles with `--release 16` and passes all unit tests, yet a dependency has Java 21 class files and the installer has not been tested on a clean machine. Make a GO/NO-GO decision and list the missing evidence.

## Official Documentation

- [JEP 395 — Records](https://openjdk.org/jeps/395) — records became a finalized language feature in Java 16.
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394) — pattern matching for `instanceof` became finalized in Java 16.
- [Java SE 16 — Stream API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) — contracts for `mapMulti()` and `toList()`.
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392) — `jpackage` became an official tool in Java 16.
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) and [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — internal API encapsulation changes.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) — UTF-8 default charset starting in Java 18.
- [The `jpackage` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) — application packaging options.
- [The `jlink` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html) — building custom runtime images.
- [The `jdeps` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — analyzing dependencies and internal APIs.
- [The `javac` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` and compiler options.

**Rule of thumb:** Grant sign-off only with evidence covering functionality, baseline, compatibility, packaging, security, performance, and operations. Use finalized Java 16 features on a currently supported JDK, and automate criteria in CI so verification is repeatable and release decisions rest on solid evidence.
