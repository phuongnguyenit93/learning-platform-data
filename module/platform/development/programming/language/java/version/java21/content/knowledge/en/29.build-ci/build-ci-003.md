# Running a CI Matrix Across Supported Runtimes

A Java library or application may commit to running on multiple JDK versions. In that case, CI must test the code on every runtime the project actually supports. A successful build on JDK 21 does not prove the application works properly on a newer JDK; conversely, running tests on the latest JDK does not prove the artifact still runs on the minimum runtime committed by the product.

A good CI matrix starts from the project's runtime support policy. Distinguish between the JDK used to build, the Java release that sources/APIs are allowed to use, and the JDK running tests. Then choose the appropriate testing approach: build/test on each JDK, or build one fixed artifact and run that exact artifact across all supported runtimes. The second approach is especially useful for verifying the compatibility of a single binary.

## Learning Objectives

After this lesson, you will be able to:

- Define the minimum runtime and set of JDKs the product commits to supporting.
- Distinguish build JDK, `--release`, test runtime, and production runtime.
- Design a CI matrix to test all required runtimes.
- Distinguish a per-JDK build/test matrix from a build-once, test-many-runtimes model.
- Configure Maven, Gradle, and CI pipelines for Java 21.
- Avoid accidentally compiling against APIs newer than the minimum runtime.
- Manage caches, artifacts, test reports, and failures in a matrix.
- Choose pull request, nightly, and release testing appropriate for CI cost.
- Expand or retire runtimes in the matrix under a controlled support policy.

## 1. Defining the Supported Runtime Scope

Before writing a CI matrix, determine which runtimes the product supports. The matrix reflects the project's compatibility commitment, not a list of every JDK ever released.

The policy may specify:

- The minimum runtime on which the application or library must run.
- Certified LTS releases.
- Other JDK releases if required by customers or deployment environments.
- Specific JDK vendors/builds if the project depends on native libraries, providers, or vendor-specific behavior.
- Start and end dates of support for each runtime.

For example, an application using Java 21 syntax and APIs may declare Java 21 as its minimum runtime. If current policy requires certifying both JDK 21 and 25, the runtime matrix might be `[21, 25]`. This is only an example; use the exact set of versions verified as supported by the project and its dependencies.

Do not add a JDK to the matrix simply because it exists. An unsupported version, one no longer supported by major dependencies, or one outside product commitments increases CI cost without improving current compatibility guarantees.

### 1.1. Minimum runtime and latest certified runtime

For libraries, the minimum runtime is usually part of the public contract. Users need to know from which Java version the artifact can run. For internal applications, the minimum runtime may be dictated by the platform or production environment.

For code using Java 21 features:

- Pattern matching for `switch`, record patterns, and virtual threads require Java 21 or later.
- Java 21 class files have major version 65.
- Runtimes older than Java 21 cannot run class file version 65.
- When compiling with a newer JDK, `--release 21` constrains source/API and bytecode to Java 21.

Therefore, if the product has chosen Java 21 as its source baseline, do not add JDK 17 to the runtime matrix expecting the same artifact to run. To support an older runtime, you must keep sources/APIs within the older release or maintain a separate source set/artifact strategy.

### 1.2. A runtime matrix is not a vendor matrix

One matrix dimension is usually the JDK version. Vendor is a separate dimension and should only be added when the project commits to supporting multiple distributions or has a specific testing reason.

Example:

| Testing dimension | Example | When to add |
|---|---|---|
| JDK version | 21, 25 | The product supports these runtimes |
| JDK vendor | Temurin, Oracle JDK, other OpenJDK distributions | There is a commitment or provider/native difference to verify |
| OS/architecture | Linux x64, Linux ARM64, Windows | There are artifact/native dependencies or matching deployment environments |
| Database/service | Supported versions | Integration contracts need compatibility verification |

Do not multiply all dimensions into a huge Cartesian product without need. Pick representative combinations and clearly state which combinations are mandatory.

## 2. Distinguishing Build JDK, Compile Release, and Test Runtime

Keep these three concepts separate in your configuration:

| Concept | Role | Example |
|---|---|---|
| Build JDK | JDK running Maven/Gradle, compiler, and plugins | JDK 21 |
| Compile release | Source level, bytecode, and allowed Java SE APIs | `--release 21` |
| Test runtime | JDK executing unit/integration tests or the application | JDK 21 and JDK 25 |
| Production runtime | JDK running the deployed artifact | A runtime certified under the policy |

The build JDK can differ from the test runtime. For example, build one artifact on JDK 21 with `--release 21`, then run the same artifact on JDK 21 and JDK 25. This verifies that the Java 21 binary works on both the minimum runtime and newer runtimes.

If compiling on JDK 25 without `--release`, the compiler may allow APIs that only exist in Java 25. That artifact will fail on Java 21 even if CI has a JDK 21 job in another step. Always constrain the compile release to the minimum runtime the artifact must support.

## 3. Two Primary CI Matrix Patterns

### 3.1. Build and test separately on each JDK

Each job selects one JDK and runs build and tests on that same runtime:

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Matrix JDK 21]
    A --> C[Matrix JDK 25]
    B --> D[Compile with release 21]
    C --> E[Compile with release 21]
    D --> F[Unit + integration tests on JDK 21]
    E --> G[Unit + integration tests on JDK 25]
    F --> H[Required checks]
    G --> H
```

Advantages:

- Verifies the build tool and plugins on each JDK.
- Detects compiler/runtime differences that affect tests.
- Easy to configure with a standard CI matrix.

Limitations: each job may produce a different artifact due to compiler, plugin, or generated-source differences. This approach confirms each JDK can build and test the project, but does not prove that a single binary behaves identically across all runtimes.

### 3.2. Build once, test the same artifact on multiple runtimes

One build job creates an artifact with a fixed bytecode/API target. Subsequent jobs download that exact artifact and run on each JDK:

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Build on JDK 21]
    B --> C[Compile with --release 21]
    C --> D[Publish immutable artifact]
    D --> E[Test artifact on JDK 21]
    D --> F[Test artifact on JDK 25]
    E --> G[Required checks]
    F --> G
```

Advantages:

- Every runtime is tested on the exact same binary.
- Easy to prove the released artifact is the one that passed the runtime matrix.
- Reduces variance caused by each job rebuilding sources.

Limitations: building on only one JDK does not test the build tool/plugins on the remaining JDKs. You can add a separate build compatibility job on another runtime if the project commits to it.

### 3.3. Combining both patterns

Many projects use build-once/test-many as the mandatory compatibility path, then run a supplemental build matrix nightly or before release to verify build tools on supported JDKs.

You do not need to run every heavy test on every combination. Define the goal of each job clearly and keep supported runtimes as required checks.

## 4. Configuring Compilation for Java 21

If Java 21 is the minimum runtime, configure compiler release 21 whether the compiler runs on JDK 21 or a newer JDK.

### 4.1. `javac`

```bash
javac --release 21 -d build/classes src/main/java/com/example/Main.java
```

`--release 21` restricts:

- Allowed Java language syntax.
- Generated class file version.
- Java SE APIs that may be referenced during compilation.

Do not confuse `--release` with selecting the runtime for tests. It controls the compile contract; CI still needs to run the artifact on supported runtimes.

### 4.2. Maven

In `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Run the build:

```bash
./mvnw -B -ntp clean verify
```

Ensure Maven Wrapper, Maven Compiler Plugin, Surefire, and Failsafe have versions supporting the JDKs in the matrix. If using Maven Toolchains, configure the compiler JDK explicitly; do not assume the Maven process's `JAVA_HOME` is also the selected compiler JDK when toolchains are enabled.

When a job runs Maven on each JDK, check all three:

- The JDK running Maven.
- The compiler JDK selected by Toolchains (if any).
- The JDK used by Surefire/Failsafe to fork test processes.

These values can differ. Print `mvn -version`, toolchain info, and `java -version` in CI to catch unintended configurations.

### 4.3. Gradle

Set the compile release explicitly:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

The configuration above fixes the compile toolchain at JDK 21. The Gradle Java plugin also normally uses that toolchain for the test launcher; therefore, to run tests on a different JDK, configure `Test.javaLauncher` separately or use a per-job toolchain configuration.

Example selecting the test runtime via a Gradle property while still compiling with release 21:

```kotlin
val testRuntime = providers.gradleProperty("testRuntime")
    .map { JavaLanguageVersion.of(it.toInt()) }
    .orElse(JavaLanguageVersion.of(21))

tasks.withType<Test>().configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = testRuntime.get()
    }
}
```

A JDK 25 job can invoke:

```bash
./gradlew clean test -PtestRuntime=25
```

In this example, the compiler still uses toolchain 21 while the test JVM uses the selected launcher. Ensure required JDKs are installed or CI has appropriate toolchain downloads configured. If the project wants to build and test completely on each JDK, you can select the toolchain via a job property while still keeping `options.release = 21`.

## 5. CI Runtime Matrix Examples

The YAML pseudocode below illustrates a matrix structure for JDK 21 and 25; it is not a workflow runnable verbatim. Checkout and JDK setup steps are written abstractly and must be replaced with the actions/tasks appropriate for your CI platform and maintained action versions.

```yaml
jobs:
  build-and-test:
    strategy:
      fail-fast: false
      matrix:
        java: [21, 25]

    steps:
      - checkout source
      - setup JDK: ${{ matrix.java }}
      - run: java -version
      - run: ./mvnw -B -ntp clean verify
```

`fail-fast: false` allows remaining jobs to continue so results for all runtimes are collected when one job fails. For mandatory runtimes, a failing test must fail the CI check.

### 5.1. Build-once/test-many matrix

Abstract workflow example:

```yaml
jobs:
  build:
    runs-on: linux
    steps:
      - checkout source
      - setup JDK: 21
      - run: ./mvnw -B -ntp clean verify
      - upload artifact: application.jar

  runtime-test:
    needs: build
    strategy:
      fail-fast: false
      matrix:
        java: [21, 25]
    steps:
      - download artifact: application.jar
      - setup JDK: ${{ matrix.java }}
      - run: java -version
      - run: ./ci/smoke-test.sh application.jar
```

`smoke-test.sh` is a project-owned script: start the artifact, wait for readiness, exercise check flows, and stop the process cleanly. This is an example of a runtime smoke test. If you need to run the unit/integration suite on every runtime while keeping the build-once model, the build job can package test classes/test harness as well; runtime jobs run that exact test bundle against the built artifact. With Maven, configure Surefire/Failsafe to fork the test JVM per the runtime matrix while keeping the compiler/toolchain and `--release` fixed. The key point is not recompiling application sources in runtime jobs.

If the artifact is a container image, build the image once, push it to the CI registry, and pass the immutable digest to runtime jobs. Do not use a mutable tag like `latest` as proof that jobs tested the exact same image.

### 5.2. Mandatory runtimes vs. experimental runtimes

Runtimes in the support policy must be required checks. A new JDK under evaluation can be placed in a separate experimental job:

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - java: 21
        required: true
      - java: 25
        required: true
      - java: 26
        required: false
```

The example above only illustrates how to express this. The `required` field is workflow metadata, not natively understood by CI; map it to job conditions or the platform's required-check policy. Only add an experimental runtime with clear rationale and after checking release/JDK support; do not let an allowed-to-fail experimental job hide signals from mandatory runtimes. For experimental versions, you can intentionally use `continue-on-error` and track it separately, but never apply that to runtimes you have committed to supporting.

## 6. Choosing Appropriate Tests per Runtime

Not every job needs to run the entire heavy suite. Split by objective:

| Test type | Goal | Recommended matrix |
|---|---|---|
| Compile/API compatibility | Sources only use target release APIs | Build job with fixed `--release` |
| Unit tests | Logic behavior on the runtime | Every mandatory runtime or build-once/test-many |
| Integration tests | Drivers, TLS, databases, brokers, and frameworks | Every certified runtime; representative subset on PRs |
| Artifact smoke test | Binary/container starts and handles main flows | Same artifact on every runtime |
| Performance tests | Throughput, latency, GC, and resources | Nightly/release on target runtime, same workload |
| Security tests | TLS, providers, serialization, and agents | Actual deployed runtimes/vendors |
| Native compatibility | JNI/JNA and native dependencies | Per supported OS/architecture/vendor |

Tests must actually run on the runtime listed in the matrix. Changing `JAVA_HOME` while the test runner, daemon, or child container still uses a different JDK renders the matrix meaningless.

## 7. Managing Build Caches and Artifacts

Caching reduces CI time but can mask bugs if cache keys do not reflect the environment or dependency changes.

### 7.1. Cache dependencies, do not substitute cache for the artifact contract

Maven/Gradle dependency caches can be shared across jobs if tools and dependencies are compatible. Cache keys should consider factors such as:

- OS and architecture when the cache contains platform-dependent data.
- JDK or toolchain if the cache contains compiler/runtime-dependent outputs.
- Maven/Gradle wrapper and build configuration.
- Lockfiles, dependency constraints, or dependency declaration files.
- Compiler/plugin versions and build options.

Do not blindly cache `build/`, `target/`, or compile outputs across different JDKs. If caching outputs, ensure the key includes every input affecting bytecode and generated sources.

### 7.2. Keeping artifacts immutable

With build-once/test-many:

- Upload the artifact once after the build.
- Use the exact same file or image digest across all runtime jobs.
- Record the checksum/digest for comparison when needed.
- Do not re-download dependencies and rebuild inside runtime test jobs.
- Store test reports tagged with the JDK that ran them.

With a per-JDK build matrix, record the JDK/compiler and artifact checksum of each job. Do not assume artifacts from two compiler jobs are the same binary.

### 7.3. Stable dependency resolution

Keep dependency versions reproducible with lockfiles or corresponding dependency management mechanisms. If dependencies change between two jobs, matrix results no longer compare the same inputs. With Gradle, use dependency locking/verification where appropriate; with Maven, maintain consistent version management and repository policies.

## 8. Managing Failures and Required Checks

A matrix can run many jobs in parallel. Distinguish real failures on mandatory runtimes from infrastructure errors or experimental jobs.

- Mandatory runtime: test failures must fail the pull request.
- Runtime under evaluation: results are reported separately and do not automatically replace mandatory runtimes.
- Runner/registry/network errors: classify as infrastructure failures, retry per CI policy, and retain logs.
- Flaky tests: investigate and fix the root cause; do not use unlimited retries to turn red tests green.
- Single runtime failure: `fail-fast: false` lets the remaining runtimes still produce useful results.

Name jobs with both the goal and runtime, such as `unit-tests-jdk21`, `unit-tests-jdk25`, `artifact-smoke-jdk21`. This helps reviewers and branch protection rules understand which checks are mandatory.

Do not set `continue-on-error` on the entire matrix if the runtimes in it are committed support targets. Doing so can let CI pass even when part of the contract is broken.

## 9. Optimizing CI Cost Without Missing Runtimes

Running the full matrix on every pull request can be time-consuming. You can tier it:

### Pull request

- Compile with the minimum supported release.
- Unit tests on the minimum runtime and latest certified runtime.
- Artifact smoke tests on mandatory runtimes.
- Key integration tests against a representative set of services.

### Nightly

- Full integration/contract suite on all mandatory runtimes.
- Additional vendor/OS/architecture matrix if supported by the project.
- Dependency update checks and build reproducibility checks.
- Long-running stress/soak tests.

### Pre-release

- Full matrix on the exact artifact intended for release.
- Security, performance, and native compatibility tests.
- Archive checksums, test reports, and runtime metadata.
- Confirm all required runtimes pass.

Do not drop the minimum runtime from PRs just because a job is slow if changes can affect binary compatibility. You can optimize via caching, test selection, or moving heavy integration suites to nightly, while keeping required smoke/unit checks for each committed runtime.

## 10. Measuring and Recording the Actual Runtime in Jobs

Each job should print runtime information so logs are auditable:

```bash
java -version
./mvnw -version
```

With Gradle:

```bash
./gradlew --version
./gradlew -q javaToolchains
```

`java -version` confirms Java on `PATH`. `mvn -version`/`gradle --version` identifies the JVM running the build tool. If using a separate toolchain or test fork, also log the actual compiler/test launcher in the task or build log.

You can record metadata in test reports:

- `java.version` and `java.vendor`.
- `os.name`, `os.arch`.
- Compile release and compiler version.
- Test launcher JDK.
- Build ID, commit SHA, and artifact digest.

Avoid recording only a generic `JDK 21` label without vendor/build details. Security updates or vendor patches can create significant differences in production.

## 11. Verifying API and Bytecode Compatibility

### 11.1. Using `--release` for the right target

If Java 21 is the minimum runtime:

```bash
javac --release 21 ...
```

If compiled with JDK 25 without `--release 21`, the compiler may allow newer APIs and produce an artifact that no longer runs on JDK 21. A JDK 21 test job may catch linkage/runtime errors, but an explicit compile contract is an earlier line of defense.

### 11.2. Dependencies must also support the minimum runtime

`--release` only constrains Java SE APIs when compiling the project's own sources. It does not guarantee every downloaded dependency has bytecode/APIs compatible with the minimum runtime. Check:

- Class file version of dependencies.
- JDK APIs called by dependencies.
- Multi-release JARs and runtime-based class selection.
- Native libraries by OS/architecture.
- Reflection/JDK internals and module access.
- Agents or plugins requiring a specific runtime JDK.

Running integration tests on the minimum runtime is a critical way to catch `UnsupportedClassVersionError`, `NoSuchMethodError`, `NoClassDefFoundError`, `IllegalAccessError`, and provider/native failures.

### 11.3. Multi-release JARs

Libraries may ship multi-release JARs with different implementations per Java version. If the project uses this kind of artifact, run tests on each runtime to verify the right class variant is selected. Do not inspect only the bytecode of classes in the root directory.

## 12. Matrices for Applications vs. Libraries Have Different Goals

| Project type | What to prove |
|---|---|
| Single-runtime deployed application | Certified production runtime and next planned upgrade runtime if any |
| Multi-runtime supported application | Same artifact or per-contract artifacts run on every published runtime |
| Java library | Bytecode/API compatible with minimum runtime and tested across supported runtimes |
| Plugin/agent | Can be loaded and operate on every supported JVM/vendor |
| Native/JNI application | JDK, OS, architecture, and native binaries match |

Libraries typically require special attention to `--release` and minimum runtime because users may integrate them into applications on different JDKs. Internal applications can focus on the production runtime and the next upgrade runtime.

## 13. Expanding and Shrinking the Matrix Over the Support Lifecycle

The support matrix should be maintained as part of release policy:

1. Identify a newly proposed runtime to support and check dependencies/tooling.
2. Add an experimental job to gather failures without changing the contract yet.
3. Run the full suite and performance tests on the new runtime.
4. Update support policy docs and deployment images.
5. Promote the job to a required check once support is officially committed.
6. When retiring an old runtime, announce in advance, update release notes, and remove the job after the policy effective date.

Do not remove a runtime from the matrix merely because a job fails frequently. Determine whether the cause is a product bug, dependency issue, environment issue, or a runtime that has officially reached end-of-support under policy.

## 14. CI Matrix Design Checklist

- Publish the minimum runtime and list of supported JDKs.
- Include only runtimes still within the support policy in the matrix.
- Distinguish build JDK, compile release, test runtime, and production runtime.
- Use `--release` matching the minimum runtime committed by sources/APIs.
- Choose per-JDK build/test or build-once/test-many based on explicit goals.
- If build-once/test-many, use the exact same artifact/image digest across all jobs.
- Ensure test processes actually run on the JDK listed in the matrix.
- Verify Maven/Gradle wrapper, compiler, Surefire/Failsafe, and plugins support the matrix JDKs.
- Use `fail-fast: false` when results from all runtimes are needed; keep mandatory runtimes as required checks.
- Only use `continue-on-error` intentionally for experimental runtimes.
- Cache dependencies with appropriate keys; do not reuse compile outputs from the wrong runtime.
- Log JDK vendor/build, OS/architecture, commit SHA, and artifact digest.
- Run unit/smoke tests on pull requests; full integration/performance tests on schedule and pre-release.
- Inspect dependency bytecode, JDK APIs, multi-release JARs, and native libraries.
- Update the matrix when support policy changes and clearly announce runtime retirement dates.

## 15. Design Principles

- The CI matrix must reflect the runtimes the product actually commits to supporting.
- Java release controls API/bytecode; the test matrix verifies runtime behavior.
- With Java 21 as baseline, compile with `--release 21` and test on certified JDKs from 21 onward.
- Per-JDK build/test checks the toolchain; build-once/test-many checks the exact same binary.
- Do not let experimental jobs obscure failures on mandatory runtimes.
- Do not let caching cause jobs to accidentally use mismatched compile outputs or artifacts.
- Keep the matrix small, intentional, and updated along the support lifecycle.
- Retain actual runtime info, test reports, and digests so CI results are verifiable.

A CI matrix is not the longest list of JDKs you can run. It is how you verify your published compatibility contract. By separating compiler release from runtime testing, using the right artifact, and setting required checks per support policy, teams can upgrade JDKs and ship Java 21 with trustworthy evidence across every supported environment.

## References

- [Oracle — Java SE 21 `javac` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): `--release`, source level, and bytecode target.
- [Oracle — Java SE 21 Migration Guide](https://docs.oracle.com/en/java/javase/21/migrate/): changes to check when moving runtime to Java 21.
- [Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring release for Maven compilation.
- [Maven Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html): selecting a JDK toolchain for Maven builds.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): configuring JDKs for compile and test tasks.
- [Gradle — Testing in Java Projects](https://docs.gradle.org/current/userguide/java_testing.html): configuring test tasks and Java launchers.
- [GitHub Actions — Running Variations of Jobs in a Workflow](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs): matrix strategy, include/exclude, and fail-fast.
- [JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): modern Java version string conventions.
