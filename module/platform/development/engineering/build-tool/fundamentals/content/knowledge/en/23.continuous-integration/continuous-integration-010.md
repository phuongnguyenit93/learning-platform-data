# Java Version Matrices, Failure Conditions, and Verification Scope

A Java project often needs to run across multiple JDK versions. A library may declare support for multiple Java releases; a service may deploy on one specific JDK yet need validation ahead of runtime upgrades; a build plugin may need to work across multiple Gradle or Maven versions. Running CI on only a single JDK risks missing compatibility bugs that surface only on other versions.

A **Java version matrix** is how CI spawns multiple build or test runs from the same change, each using a different JDK or environment combination. Matrices verify the committed compatibility contract. However, teams must clearly decide:

- Which Java versions are officially supported?
- Should each version run compilation, unit tests, integration tests, or only selected steps?
- Does a failure on one version fail the entire pipeline?
- Are experimental versions allowed to fail without blocking merges?
- Which runs are required checks and which are purely informational?
- Which artifact is published and from which build run?

A well-designed matrix clarifies the product's support contract while keeping CI duration and resource usage under control. Too small a matrix misses bugs; too large a matrix slows pipelines, wastes runners, and yields results that are hard to interpret.

## 1. What Is a CI Matrix?

In CI, a matrix job takes sets of values for one or more axes and expands them into multiple independent jobs. Each job receives a specific combination of values.

Example of a library supporting Java 17 and Java 21:

~~~text
Matrix:
  java = [17, 21]

Jobs:
  build-java-17
  build-java-21
~~~

Both jobs can run concurrently on separate runners. Each job checks out the same commit, sets up its corresponding JDK, and executes the defined build/test steps.

Matrices can span multiple dimensions:

~~~text
java = [17, 21]
os   = [linux, windows]

Combinations:
  Java 17 + Linux
  Java 17 + Windows
  Java 21 + Linux
  Java 21 + Windows
~~~

With two Java versions and two operating systems, CI creates four combinations. Adding architectures, databases, or framework versions multiplies job counts rapidly across the Cartesian product of axes.

### 1.1. Matrix Jobs vs. One Job Running Multiple Commands

A single job could sequentially install multiple JDKs and run multiple commands, yet that is not equivalent to an independent matrix:

- Steps share a workspace and state.
- One step can mutate dependencies or outputs of a later step.
- An early error can prevent subsequent versions from running.
- Logs and test reports are harder to tie to a specific JDK.
- Runners cannot parallelize across individual versions.

Matrices typically spawn separate jobs per combination, making logs, outcomes, timeouts, and statuses clearer. If the goal is merely checking a few sequential configurations on one runner, a single job may fit better; choose based on isolation and reporting needs.

## 2. Define the Java Support Contract Before Creating a Matrix

Do not pick JDK versions simply because they happen to be pre-installed on runners. First, define which versions the product commits to supporting.

| Version Group | Meaning | Handling in CI |
|---|---|---|
| Minimum supported JDK | Lowest version the product commits to supporting | Required build and tests |
| Current supported JDKs | Officially supported versions | Required checks per policy |
| Preferred/recommended JDK | Version recommended by the team for deployment | Can be full verification and release build |
| Next/early-access JDK | Upcoming or experimental release | Informational or allow-failure |
| Unsupported JDK | Outside the support contract | Need not be in PR matrices |

For instance, a library declares support for Java 17 and Java 21, while Java 25 is under evaluation. Java 17 and 21 belong in the required matrix; Java 25 can run nightly or in an allow-failure experimental leg. When the team officially adopts Java 25, promote it to a required check and update support documentation.

Version numbers in examples illustrate structure only. Real matrices must reflect the project's actual support policy and toolchains.

### 2.1. Minimum Version vs. Latest Tested Version

These two facts are not identical:

- **Minimum supported version:** lowest version whose syntax and APIs code is permitted to use.
- **Latest tested version:** newest version verified by the pipeline.

If a library declares minimum Java 17 yet tests only on Java 21, the team lacks direct evidence that the binary runs on Java 17. Conversely, building with JDK 17 without testing on newer JDKs risks missing runtime changes or new compatibility warnings.

Verify both compile targets and actual runtimes to prove the support contract.

### 2.2. Distinguishing the Build JDK from Target Java Version

A pipeline can run the compiler on JDK 21 while generating Java 17–compatible bytecode/APIs using the release option. That does not prove the application ran on a Java 17 runtime.

These are three separate questions:

1. Which JDK runs Maven/Gradle and the compiler?
2. Which Java version's APIs/bytecode is the compiler allowed to use?
3. Which Java runtime executes tests and the application?

Matrices must accurately reflect which question each job verifies. Setting a JDK matrix without controlling toolchains or runtimes can leave jobs appearing distinct while actually compiling and testing with the exact same JDK.

## 3. What Does a Java Version Matrix Verify?

A matrix entry can perform multiple verification levels. Explicitly define each leg's scope.

| Scope | Contents | What It Proves |
|---|---|---|
| Compile | Compile sources with a specific compiler/JDK | Code and APIs match compiler configuration |
| Unit test | Run tests inside a specific JVM version | Unit-level behavior on that runtime |
| Integration test | Run with services/databases/containers on a specific runtime | Interaction with dependencies and platform |
| Packaging | Create JAR/WAR/distribution | Packaging succeeds on that combination |
| Smoke test | Launch artifact and hit basic flows | Artifact can start in that environment |
| Compatibility test | Run built binary across different runtimes | Single artifact works across runtimes |

A compile-only job does not prove tests pass. A test job running solely on JDK 21 does not prove the app runs on JDK 17, even if the compiler targeted release 17.

### 3.1. Building Separately on Each JDK

Each matrix job can run `clean verify`/`build` with its respective JDK. Depending on how toolchains are configured, this checks compiler, test runtime, and plugin behavior on every JDK.

Advantages:

- Each version gets isolated logs and results.
- Catches compiler/plugin bugs specific to one JDK.
- Easy to link test reports to runtimes.
- No dependency on outputs from another job.

The cost is repeating compilation and tests across every runner.

### 3.2. Compile Once, Test the Same Binary Across Multiple Runtimes

For libraries or applications distributing one binary across multiple JDKs, you can build the artifact once with the appropriate compiler release and execute that exact artifact on each runtime.

~~~text
Source commit
    |
    v
Compile/package once with target release
    |
    v
Immutable artifact
    |
    +----> Test runtime Java 17
    |
    +----> Test runtime Java 21
    |
    +----> Test runtime Java 25
~~~

This checks runtime compatibility of the exact same binary while avoiding separate artifacts per job. However, it does not test compiling with every JDK. If compiler compatibility is also required, add a separate compile matrix leg.

### 3.3. Combining Both Approaches

A pipeline can:

- Compile on the lowest JDK with the target release.
- Compile/test across every supported JDK.
- Build a single release artifact.
- Run smoke tests on that artifact across each runtime.
- Publish only after all required checks complete.

Document verification scope explicitly so nobody mistakes a runtime matrix for full compiler/toolchain coverage.

## 4. Choosing Matrix Dimensions

Matrices are not limited to Java versions. You can add OS, architecture, database, framework, or build tool versions.

| Dimension | Example Values | When Needed |
|---|---|---|
| Java/JDK | 17, 21, 25 | Runtime/compiler support contract |
| OS | Linux, Windows, macOS | Platform-specific scripts, paths, filesystems, or native behavior |
| Architecture | x86_64, ARM64 | Native libraries or architecture-specific images |
| Database | PostgreSQL, MySQL | Distinct SQL dialects or drivers |
| Build tool | Gradle versions, Maven versions | Product is a plugin or build extension |
| Framework | Spring/framework release lines | Need compatibility across framework versions |
| Test profile | unit, integration, compatibility | Different verification tiers |

Every axis must answer a concrete compatibility requirement. Never add every OS, database, and framework version simply because CI supports matrices.

### 4.1. Avoiding Exploding Cartesian Products

With 3 JDKs, 3 OSes, 2 databases, and 2 build tool versions, a full matrix spawns:

~~~text
3 x 3 x 2 x 2 = 36 jobs
~~~

If each job takes 10 minutes under limited concurrency, runner costs and total wall-clock time grow substantially.

Strategies include:

- Run all JDKs on Linux.
- Run minimum and recommended JDKs on Windows/macOS.
- Run database integration tests on one primary JDK.
- Run compatibility smoke tests across all runtimes.
- Run the full cross-product nightly rather than on every pull request.

The goal is covering meaningful risks, not maximizing combination counts.

### 4.2. Using Include and Exclude

Matrices typically allow dropping invalid combinations or attaching extra metadata to specific entries.

Example:

~~~yaml
strategy:
  matrix:
    java: [17, 21]
    os: [ubuntu-latest, windows-latest]
    exclude:
      - java: 17
        os: windows-latest
    include:
      - java: 25
        os: ubuntu-latest
        experimental: true
~~~

This example creates the base combinations, drops an unnecessary combination, and adds an experimental entry. Exact syntax varies by CI provider. Check how your provider merges `include`/`exclude` and custom fields.

## 5. Failure Conditions and Fail-Fast

A matrix needs explicit rules for how one matrix job failure affects sibling jobs.

### 5.1. Fail-Fast

`fail-fast` decides whether CI cancels running or queued matrix jobs when one entry fails.

| Setting | Behavior | Appropriate When |
|---|---|---|
| `fail-fast: true` | One failing entry can cancel other entries | Want to stop early and save runners once failure is conclusive |
| `fail-fast: false` | Remaining entries keep running to gather full results | Need to see every affected version/OS |

For Java compatibility matrices, `fail-fast: false` is usually helpful on pull requests or nightlies so the team sees which specific JDKs broke. Still, if a matrix is huge and a common error renders remaining legs pointless, `fail-fast: true` saves resources.

`fail-fast` is not an allow-failure setting. It only controls cancelling sibling jobs after one job fails.

### 5.2. Does One Matrix Job Failure Fail the Entire Workflow?

Normally, if a mandatory matrix entry fails, the matrix job fails and the workflow fails. This behavior is essential so required checks faithfully enforce the support contract.

If an entry is experimental or outside official support, apply a separate allow-failure policy. Never accidentally allow all supported JDKs to fail while still permitting merges.

### 5.3. continue-on-error

`continue-on-error` allows a job or step to fail without marking the workflow as failed in the usual way. This is useful for experimental versions, nightly compatibility checks, or non-blocking telemetry steps.

GitHub Actions example:

~~~yaml
continue-on-error: ${{ matrix.experimental || false }}
~~~

Only entries marked `experimental: true` are allowed to fail. Officially supported versions must still pass.

Never set `continue-on-error` across the entire matrix merely to keep pipelines green. Doing so lets failures on the minimum supported JDK slip into merges.

### 5.4. Fail-Fast and Continue-on-Error Are Two Separate Decisions

- `fail-fast` decides whether to cancel sibling entries when one fails.
- `continue-on-error` decides whether an entry/step failure marks the job/workflow as failed.

You can set `fail-fast: false` to collect all results while keeping every supported version required. You can also allow one experimental entry to fail while official entries continue enforcing checks.

## 6. Job and Step Execution Conditions

CI can vary matrix execution by event, branch, changed file paths, or upstream job status.

Common conditions:

- Run only on pull requests or pushes to the main branch.
- Run the full matrix when Java sources or build configuration change.
- Run smoke checks when only documentation changes.
- Run integration tests when required services/containers are available.
- Run release jobs after all required checks pass.
- Skip publishing on pull requests from forks.
- Run expanded nightly matrices on a schedule.

### 6.1. Job-Level Conditions

Job-level conditions control whether a job is created or run. If a job is skipped, required checks and workflow dependency graphs may report a status different from a passing job.

Ensure conditions never accidentally skip mandatory pull request checks. If a job is a required check, configure branch protection to match the exact statuses reported by your CI provider.

### 6.2. Step-Level Conditions

Step-level conditions can skip or force auxiliary steps, such as uploading reports if report files exist. When tests fail, report uploads should generally still run to preserve evidence.

GitHub Actions example:

~~~yaml
- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-reports-${{ matrix.java }}
    path: |
      **/target/surefire-reports/**
      **/build/test-results/**
    if-no-files-found: ignore
~~~

`always()` ensures report collection runs even if the test step fails or gets skipped in certain states. Verify provider syntax and semantics when using similar conditions.

### 6.3. Publishing Conditions

Publishing requires stricter conditions than testing:

- Run only on authorized release branches/tags.
- Run only after required matrix checks pass.
- Never publish from untrusted pull requests.
- Publish only once per version.
- Never pick an arbitrary matrix entry as the final artifact source.

Never place publishing inside each matrix entry if all entries build and upload identical coordinates/versions. Doing so causes races, duplicate publishes, or artifact overwrites.

## 7. GitHub Actions Example: Basic Java Matrix

The workflow below illustrates a library supporting Java 17 and 21. Each entry runs on Ubuntu, installs its corresponding JDK, and runs Maven `verify`.

~~~yaml
name: Java compatibility

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify:
    name: Verify on Java ${{ matrix.java }}
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        java: [17, 21]

    steps:
      - uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven

      - name: Verify
        run: ./mvnw -B verify
~~~

Each matrix entry gets its own runner. `fail-fast: false` lets remaining versions finish after one entry fails, giving the team complete visibility.

In real workflows, pick action versions, JDK distributions, and runners per repository policy. The Wrapper must live in source control and commands must match the runner's OS.

### 7.1. Adding an Experimental Allow-Failure Version

~~~yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    continue-on-error: ${{ matrix.experimental || false }}
    strategy:
      fail-fast: false
      matrix:
        java: [17, 21]
        include:
          - java: 25
            experimental: true
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven
      - run: ./mvnw -B verify
~~~

Java 17 and 21 remain officially supported and must pass. Java 25 runs for early issue detection while marked `experimental`. When Java 25 becomes officially supported, remove `experimental` or promote the entry into the required list.

Do not rely on job names alone to distinguish required vs. informational checks. Verify how your provider evaluates `continue-on-error` and how branch protection binds required status checks.

### 7.2. Adding an Operating System Axis

~~~yaml
strategy:
  fail-fast: false
  matrix:
    java: [17, 21]
    os: [ubuntu-latest, windows-latest]
    exclude:
      - java: 17
        os: windows-latest
~~~

This matrix runs the retained combinations. If shell scripts work only on Linux or path handling differs on Windows, an OS matrix catches platform bugs. You do not need to run all integration tests on every OS if risk does not justify the cost.

## 8. GitHub Actions Example: Compile Once, Test Artifact Across Runtimes

When the goal is testing the exact same JAR on multiple runtimes, split the build job from the runtime matrix:

~~~yaml
jobs:
  package:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: 21
          cache: maven
      - run: ./mvnw -B clean package -DskipTests
      - uses: actions/upload-artifact@v4
        with:
          name: application-package
          path: target/application.jar

  runtime-test:
    needs: package
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        java: [17, 21, 25]
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: application-package
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - name: Smoke test
        run: java -jar application.jar --smoke-test
~~~

This illustrates the pattern; not every application supports `--smoke-test`. The artifact must be compiled with an appropriate target bytecode release and include all runtime dependencies. If the JAR needs a database or service, runtime jobs must provision matching test environments.

Crucially, the runtime jobs download the exact same artifact from the `package` job. They do not rebuild source into different JARs.

### 8.1. Do Not Skip Required Tests When Packaging

The example above uses `skipTests` strictly to illustrate separating packaging from runtime smoke tests. Real pipelines still need full test execution before publishing. You can package alongside tests in the build job and upload the artifact after tests pass, or build the artifact and test that exact artifact prior to promotion.

Never publish an artifact solely because `package` succeeded if mandatory tests have not run.

## 9. Gradle: Selecting the JDK per Matrix Entry

The Gradle Wrapper pins the Gradle version, while the runner's JDK can be installed via a CI action. Java toolchains in the build script govern the compiler/test launcher per configuration.

Example Gradle CI job:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    java: [17, 21]
steps:
  - uses: actions/checkout@v4
  - uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: ${{ matrix.java }}
  - uses: gradle/actions/setup-gradle@v4
  - run: ./gradlew clean check
~~~

If the build specifies a hardcoded toolchain:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

every matrix entry may still select JDK 21 as its compiler/test toolchain, even though the runner JDK differs. To make each entry genuinely compile/test on its matrix JDK, drive the toolchain version from the matrix or configure the build accordingly.

One way to pass the value into Gradle:

~~~kotlin
val ciJavaVersion = providers.gradleProperty("ciJavaVersion")
    .map(String::toInt)
    .orElse(21)

java {
    toolchain {
        languageVersion = ciJavaVersion.map(JavaLanguageVersion::of)
    }
}
~~~

CI command:

~~~bash
./gradlew clean check -PciJavaVersion=17
~~~

This illustrates wiring matrix values to toolchains. Ensure matching JDKs are installed or a toolchain resolver is configured to provision them.

### 9.1. Runner JDK vs. Toolchain JDK

The Gradle daemon runs on one JVM. Compiler and test tasks can use another toolchain JVM. Therefore, logs should record:

- JDK running the Gradle daemon;
- JDK used by the compiler;
- JDK used by test workers;
- Bytecode target release.

If all matrix entries use a pinned toolchain, varying the runner JDK will not produce the intended coverage.

## 10. Maven: Toolchains and Compiler Release

Maven can run on the runner's JDK and select compiler toolchains via configuration. Distinguish the JDK running Maven from the JDK used by Maven Compiler Plugin.

### 10.1. Configuring Compiler Release

In POM:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Compiler release restricts Java APIs and target bytecode to the selected version. Running on JDK 21 with release 17 checks code against Java 17 APIs/bytecode, yet test processes still execute on JDK 21.

### 10.2. Selecting a Compiler Toolchain

Maven Toolchains Plugin lets the build request a JDK toolchain configured on the machine. Developer/CI toolchains files map version/vendor to JDK install paths.

Example toolchain requirement in POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.2.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>17</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
~~~

The build machine must declare a matching toolchain in its Maven toolchains config. Adding the plugin to the POM alone does not install JDKs. CI must provision JDKs and toolchain mappings matching each matrix entry.

### 10.3. Test Runtimes Also Need the Right JDK

Compiler toolchain and test JVM are separate choices. If Java 17 runtime verification is required, Surefire/Failsafe must fork using Java 17. Setting compiler release 17 while running tests on JDK 21 does not prove a Java 17 runtime.

When running one matrix job per JDK, the simplest setup matches runner/`JAVA_HOME` to the matrix entry and lets test plugins use that JDK, unless the project configures a separate test toolchain.

## 11. --release, sourceCompatibility, and targetCompatibility

These settings are often confused with a runtime matrix.

| Setting | Purpose |
|---|---|
| JDK/Java toolchain | Selects which compiler or JVM is used |
| `sourceCompatibility` | Restricts source language syntax level |
| `targetCompatibility` | Selects generated bytecode version |
| `javac --release` | Selects language level, target bytecode, and matching platform APIs |
| Runtime matrix | Runs application/tests on each actual JDK |

In modern Java, `--release` is usually the proper way to compile for an older Java target from a newer JDK because it also restricts platform APIs. Setting target bytecode alone without restricting APIs can yield classes that compile yet fail on older runtimes.

Example:

~~~bash
javac --release 17 -d out src/main/java/example/Main.java
~~~

This generates Java 17 bytecode and checks Java 17 APIs. To prove the binary executes on Java 17, you still must run tests or smoke tests on a Java 17 runtime.

## 12. Designing Matrices by Product Type

The right matrix depends on project type.

### 12.1. Java Libraries

Primary goals:

- Never use APIs newer than the minimum supported version;
- Compile with the proper target;
- Test the binary across supported runtimes;
- Verify public APIs and dependency compatibility.

Common strategy:

| Job | JDK | Scope |
|---|---|---|
| Compile compatibility | Minimum supported | Compile with lowest release |
| Test matrix | Every supported JDK | Unit tests |
| API/packaging | Recommended JDK | JAR, sources, Javadoc, and metadata |
| Early access | Upcoming JDK | Informational/nightly |

### 12.2. Service Applications

If a service deploys solely on one official JDK, you can:

- Build and test thoroughly on the deployment JDK;
- Run smoke/compatibility tests on the upcoming upgrade JDK;
- Run a leg on the minimum runtime if multiple runtimes remain supported;
- Validate container images and matching base images.

There is no need to recompile and repackage on every JDK if the goal is running the exact same artifact across runtimes.

### 12.3. Build Plugins or Build Tool Integration Libraries

Plugins may need a two-dimensional matrix:

- JDK running Gradle/Maven;
- Supported Gradle/Maven versions.

For example, a Gradle plugin may need testing across multiple Gradle release lines paired with the JDKs each Gradle version supports. That is a build-tool compatibility matrix, not merely Java runtime compatibility.

Use `include`/`exclude` to omit combinations where a Gradle/Maven version cannot run on a given JDK. The build tool's official compatibility documentation determines valid pairs.

### 12.4. Native or JNI Applications

With native libraries, matrices must consider OS and architecture beyond the JDK. A JDK matrix on Linux x86_64 does not prove native code works on Windows ARM64.

Run smoke tests on exact target platforms and verify native libraries are packaged/resolved correctly.

## 13. Verification Scope by CI Event Type

Not every event needs the exact same matrix.

| Event | Typical Appropriate Scope | Goal |
|---|---|---|
| Pull request | Supported JDK matrix, unit tests, compile, and fast checks | Fast pre-merge feedback |
| Push to `main` | Full required matrix, selected integration tests | Confirm main branch health |
| Nightly | Expanded matrix, OS/framework/early-access, stress or compatibility | Catch issues without blocking every PR |
| Release candidate | Full verification, packaging, smoke tests, and provenance checks | Validate impending release |
| Tag/release | Publish exact artifact after required checks | Controlled release |

PR matrices should catch breaks to the support contract without necessarily running every OS/database/early-access permutation. Nightlies can expand coverage to keep PR feedback fast.

### 13.1. Never Let PRs Skip the Minimum Supported JDK

If Java 17 is the minimum supported version, the Java 17 job should be a required check on PRs. Do not run only the newest JDK and assume backward compatibility.

### 13.2. Nightlies Do Not Replace Required Checks

Nightlies can cover experimental versions or expensive permutations. However, if a version sits inside the support contract, essential verification should run pre-merge or pre-release per team policy.

### 13.3. Releases Must Use the Defined Scope

Release jobs should depend on required verifications. If a release uses a different JDK or rebuilds with different parameters, run corresponding verification and record the new artifact.

## 14. Required Checks and Branch Protection

CI matrices can spawn dynamically named jobs per JDK/OS. Branch protection must require the right check statuses.

Example names:

~~~text
Verify (Java 17)
Verify (Java 21)
Verify (Java 25 experimental)
~~~

The first two can be required; the Java 25 job informational. Check whether your provider can enforce required statuses per matrix entry as intended. Some systems need stable check names or an aggregate gate job.

### 14.1. Aggregate Gate

You can create an aggregator job depending on matrix jobs:

~~~yaml
jobs:
  verify:
    strategy:
      fail-fast: false
      matrix:
        java: [17, 21]
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B verify

  required-gate:
    if: always()
    needs: verify
    runs-on: ubuntu-latest
    steps:
      - name: Require supported matrix
        run: |
          test "$${{ needs.verify.result }}" = "success"
~~~

This example illustrates aggregating status for a single matrix job. For complex workflows with multiple required jobs, the aggregate gate must verify results of all mandatory dependencies and distinguish failures from skipped/cancelled states. Never use `always()` and check only one status when other dependencies exist.

### 14.2. Skipped Differs from Success

A job skipped due to a condition does not mean verification passed. If a required check gets skipped due to a faulty branch/path filter, branch protection may block merges—or, depending on provider settings, aggregate status might misreport health.

Verify actual workflow behavior when:

- A PR edits non-source files;
- A PR comes from a fork;
- A matrix job is cancelled;
- An experimental entry fails;
- A dependency job is skipped;
- A workflow is triggered manually.

## 15. Failure Conditions Within Each Matrix Leg

A matrix entry should produce clear, interpretable outcomes:

- **Pass:** every mandatory step within the entry's scope succeeded.
- **Fail:** compilation/tests/packaging or required checks failed.
- **Skipped:** conditions prevented execution; reason must be clear.
- **Cancelled:** stopped by `fail-fast`, timeout, or user cancellation.
- **Allowed failure:** failure accepted by policy, typically for experimental versions.
- **Neutral/informational:** reports findings without blocking merges, depending on provider.

Never lump these states together as "green" without understanding their meanings. A skipped leg is not evidence of compatibility.

### 15.1. Classifying Failures

When a JDK matrix entry fails, distinguish:

1. **Product failure:** code or tests genuinely lack compatibility.
2. **Toolchain failure:** JDK was misinstalled or Maven/Gradle failed to launch.
3. **Infrastructure failure:** runner, network, repository, or service failed.
4. **Test flakiness:** unstable outcomes caused by races, timing, or shared state.
5. **Policy/configuration error:** entry should not have run or was misconfigured.

Only product failures directly prove the product fails its Java contract. Other failures require remediation without jumping to false compatibility conclusions.

### 15.2. Controlled Retries

Retries can handle transient infrastructure errors, yet never auto-retry every test failure and treat a subsequent pass as clean without logging it. Retain initial outcomes, retry counts, and reasons.

If an error occurs only on one JDK, reproduce it on that exact runtime and inspect stack traces, compiler/runtime versions, and dependencies.

## 16. Test Scope per JDK

Running all tests on every JDK can be expensive. Partition tests into groups by risk.

| Test Group | On Every Supported JDK? | Reason |
|---|---|---|
| Source/API compile compatibility | Yes, or dedicated release-compile job | Catches incompatible APIs/bytecode |
| Core unit tests | Usually yes | Confirms runtime behavior |
| Serialization/reflection/class loading | Recommended if heavily used | Behavior can change across runtimes |
| Heavy integration tests | Primary JDK and high-risk versions | High service cost |
| Database/container integration | Can limit combinations | Avoids needless cost multiplication |
| UI/native/platform tests | Relevant OS/architecture | Platform-dependent |
| Artifact smoke tests | Recommended across all supported runtimes | Verifies the actual binary |
| Performance benchmarks | Separate run, stable environment | Should not gate PRs if noisy |

No single matrix fits every project. Size scope based on risk, CI budget, and compatibility commitments.

## 17. Matrices and Artifacts: Avoid Duplicate Publishing

If every matrix entry runs packaging, all may generate identically named artifacts with differing bytecode or metadata. If every entry publishes identical coordinates/versions to a repository, they can overwrite or collide.

A safe release pipeline usually:

1. Runs matrix jobs for verification;
2. Designates a single package/release job as the artifact source;
3. Builds the artifact once with the defined toolchain and release target;
4. Runs smoke/compatibility tests on that artifact if needed;
5. Publishes exactly once after required checks pass;
6. Records checksum, commit, and build metadata.

### 17.1. Naming Artifacts per Matrix Leg

If outputs from individual entries must be saved for diagnostics, names must include matrix values:

~~~text
test-report-java-17-linux
test-report-java-21-linux
package-java-17
package-java-21
~~~

Never upload differing files under identical artifact names if your CI provider treats artifact names as unique.

### 17.2. Selecting the Release Artifact

If a release requires a single binary, specify explicitly which job produces it. Never grab an arbitrary artifact from the first or last entry to upload.

For a library targeting Java 17, you can build the release JAR once from a build configured with release 17, then run that exact JAR across all supported runtimes. Other matrix jobs primarily supply compatibility evidence.

## 18. Caching in a Java Version Matrix

Caching saves matrix jobs from downloading dependencies from scratch, yet cache keys must reflect factors that alter outputs.

### 18.1. Dependency Caches

Maven local repositories or Gradle dependency caches can be shared across cache actions keyed by wrapper files and build files. Sharing dependency caches across JDKs is often fine when dependency artifacts are identical; however, account for native classifiers, toolchain-specific artifacts, or differing metadata.

### 18.2. Build Output Caches

If bytecode or generated outputs depend on the JDK, cache keys/task inputs must include the toolchain/compiler version. Gradle tracks toolchains and task inputs in cache keys under its task model, though custom tasks must declare all inputs explicitly.

### 18.3. Should Cache Keys Include the Java Version?

If a cache stores solely JDK-independent dependency downloads, separating completely by Java version may be unnecessary. If a cache stores compiled outputs, annotation processing outputs, or JDK/OS/architecture-dependent native artifacts, ensure cache keys distinguish those inputs.

Do not mechanically add Java version to every cache key; neither should you share compiled outputs across differing toolchains when outputs can diverge.

## 19. OS and Java Matrices: Platform-Specific Pitfalls

Certain bugs appear only on a specific OS:

- Path formats and separators;
- Filename case sensitivity;
- Script executable permissions;
- Symlinks;
- Line endings;
- Windows-reserved filenames;
- Native libraries and architectures;
- Different shells.

For example, a resource named `config/Database.properties` behaves differently on case-sensitive filesystems. Tests run solely on Windows can miss casing bugs caught on Linux.

Pick OS matrices according to actual risk. If a product deploys strictly on Linux, run the full suite on Linux and a Windows smoke check for developer scripts. If distributing cross-platform desktop software, broaden the OS matrix.

## 20. Build Tool Version Matrices

For products like Gradle plugins, Maven plugins, or build extensions, a Java matrix alone is insufficient. Account for:

- JDK running the build tool;
- Supported Gradle/Maven versions;
- JDK toolchain used to compile projects;
- Test runtime;
- API/plugin versions integrated by the extension.

Gradle plugin example:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    gradle: ["8.x", "9.x"]
    java: [17, 21]
~~~

This is strictly illustrative. Not every combination is valid; exclude combinations where a Gradle version does not support a JDK or the plugin does not commit to supporting it.

Compatibility matrices can use `include` to pick representative pairs rather than running the full Cartesian product.

## 21. Reporting Matrix Results

A matrix delivers value when readers see which entries ran and which scope was verified.

Reports should show:

- Commit or source revision;
- JDK vendor/version;
- Target Java release;
- Build tool and plugin versions;
- OS/architecture;
- Executed tasks/phases;
- Test counts, pass/fail/skipped;
- Artifact digest if applicable;
- Duration and job status;
- Whether retries or `continue-on-error` occurred.

### 21.1. Separating Reports by Entry

Each job should upload reports under a unique name. Even when multiple jobs write to identical paths on separate runners, artifact uploads still need distinct names to avoid collisions when merged.

### 21.2. Aggregating After the Matrix

An aggregator job can collect reports from matrix entries and build a summary table:

| JDK | Compile | Unit Test | Integration | Smoke | Required |
|---|---|---|---|---|---|
| 17 | Pass | Pass | Pass | Pass | Yes |
| 21 | Pass | Pass | Pass | Pass | Yes |
| 25 | Pass | Pass | Skipped | Pass | Informational |

This table is illustrative. Skips need explicit explanations, such as integration services not being provisioned in an early-access job. Never interpret skipped as passing.

## 22. Troubleshooting Java Matrices

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Only lowest JDK fails compilation | Uses API or syntax newer than minimum version | Check release/toolchain and dependency bytecode |
| Compile passes yet older runtime fails | Binary or dependency uses newer APIs | Run artifact on older runtime, inspect dependencies and class versions |
| All entries fail at setup step | Action, network, wrapper, or CI config | Inspect setup logs before concluding product failure |
| One JDK fails while others pass | Runtime/compiler behavior or dependency compatibility | Log `java -version`, stack trace, and dependency tree |
| Matrix jobs cancelled after first error | `fail-fast` is enabled | Disable `fail-fast` when full results are needed |
| Experimental failure turns PR red | Misconfigured `continue-on-error` or required checks | Review job policy and branch protection |
| Job green despite skipped supported JDK | Faulty condition or aggregate gate | Inspect job result and required statuses |
| Multiple artifacts uploaded with same version | Publish sits inside each matrix entry | Separate a single release job |
| Matrix runs too slowly | Too many combinations or integration tests multiplied per JDK | Scope by risk, shard, or move to nightly |
| Test reports overwritten | Artifact/report name omits matrix value | Name uniquely by JDK/OS/shard |
| Every entry uses the same JDK despite matrix | Hardcoded toolchain ignores matrix value | Check runner JDK and compiler/test toolchains |
| Build cache serves output from another JDK | Cache key/task input omits toolchain dimension | Check task inputs and cache keys |

### 22.1. Checking Actual JDK Inside Jobs

Add a version-logging step:

~~~bash
java -version
javac -version
./mvnw -version
./gradlew --version
~~~

These commands reveal the JDK visible to processes and the build tool in use. If the project configures separate toolchains, add logging confirming actual compiler/test launchers.

### 22.2. Checking Class File Versions

When suspecting runtime incompatibility, use `javap`:

~~~bash
javap -verbose -classpath target/classes com.example.Main
~~~

The major version indicates the class file target. Class version is only part of the picture; dependencies can also ship classes compiled for newer Java versions.

### 22.3. Checking Dependencies

Maven:

~~~bash
./mvnw dependency:tree
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect transitive dependencies too. A primary library may support Java 17 while a newer transitive dependency requires Java 21.

## 23. Recommended Failure Policy

A clear policy can be divided into three tiers:

| Tier | Examples | Outcome on Failure |
|---|---|---|
| Required compatibility | Minimum and all supported JDKs | Block merge/release |
| Extended verification | Expanded OS/database/framework matrix | Block release or require handling per policy |
| Experimental compatibility | Early-access JDKs or unsupported combinations | Report only, do not block merges during evaluation |

Policies must be documented in repository docs alongside matching CI configuration. When promoting a version from experimental to supported, update the matrix, required checks, and support docs together in one deliberate change.

### 23.1. Criteria for Promoting a JDK to Supported

Teams might require:

- Clean compilation with the target API level;
- Unit tests passing on that runtime;
- Representative integration/smoke tests passing;
- Confirmed dependency/framework compatibility;
- CI check marked required;
- Updated installation and support docs;
- Release artifact smoke-tested on that runtime.

Do not add a JDK number to the matrix and claim support without test and dependency coverage.

### 23.2. Dropping Support for a JDK

When retiring support:

- Update minimum/maximum support policy;
- Remove the JDK from the required matrix;
- Keep or drop nightly coverage as needed;
- Update compiler release/toolchains;
- Announce in release notes;
- Identify the final version still supporting that JDK.

Removing a JDK from CI without updating docs misleads users into believing the product still supports it.

## 24. Step-by-Step Matrix Design Process

1. **Write the support contract:** define minimum, supported, and experimental JDKs.
2. **Choose questions to verify:** compile, unit tests, integration, smoke, or build plugin compatibility.
3. **Separate runner JDK, toolchain, and target release:** never let one setting accidentally proxy for another.
4. **Pick matrix axes:** Java, OS, architecture, database, or build tool where justified.
5. **Validate combinations:** exclude combinations unsupported by build tools/frameworks.
6. **Set failure policies:** required, `fail-fast`, allow-failure, and conditions.
7. **Scope by event:** PR, main, nightly, and release.
8. **Bound concurrency:** consider runner quotas, databases, memory, and duration.
9. **Name reports/artifacts uniquely:** include Java/OS/shard to prevent overwrites.
10. **Separate publishing:** one job publishes artifacts after required checks pass.
11. **Verify branch protection:** ensure required checks cannot be accidentally skipped or allowed to fail.
12. **Record results:** actual JDK, target release, test scope, and artifact digest.
13. **Update when support policy changes:** matrices and docs evolve together.

## 25. Practical Matrix Example for a Java Library

Suppose a library commits to supporting Java 17 and 21 while tracking Java 25. A design could look like:

| Job | JDK | Work | Policy |
|---|---|---|---|
| `compile-minimum` | 17 | Compile with release 17 | Required |
| `test-java-17` | 17 | Unit tests and compatibility tests | Required |
| `test-java-21` | 21 | Unit tests and compatibility tests | Required |
| `runtime-java-25` | 25 | Smoke tests or representative unit tests | Experimental |
| `os-windows` | 21 | Windows path/script tests | Required or extended |
| `nightly-full` | 17, 21, 25 | Integration and expanded matrix | Nightly policy |
| `release-package` | Selected JDK | Package one immutable artifact | Only after required checks |

In this model, Java 17/21 represent the support contract; Java 25 provides early signal. The release job builds a single artifact per the release target and verifies it on necessary runtimes prior to publishing.

## 26. Practice Exercises

### Exercise 1 — Create a Two-Version Java Matrix

Create a CI workflow with two supported JDKs. Each entry checks out the same commit, sets up the JDK, runs Maven `verify` or Gradle `check`, and includes the Java version in its job name. Confirm both entries retain distinct logs and reports.

### Exercise 2 — Separate Compiler and Runtime

Compile using a newer JDK with a lower release target. Then run that exact artifact on the lowest runtime and the newer runtime. Document what each step proves.

### Exercise 3 — Add an Experimental JDK

Add an early-access/next JDK entry, set `fail-fast: false`, and allow failure solely for that entry. Confirm failures on supported JDKs still fail required checks.

### Exercise 4 — Observe Fail-Fast

Create a matrix test where one entry intentionally fails. Run with `fail-fast: true` then `false`. Observe whether sibling entries get cancelled or continue, and contrast with `continue-on-error`.

### Exercise 5 — Expand the OS Matrix

Add Windows to the matrix. Pick a file/path or script test with platform differences. Verify reports pinpoint the exact OS/JDK combination.

### Exercise 6 — Compile Once, Test Multiple Runtimes

Build one artifact with an appropriate Java target, upload it from the package job, and download it in a runtime matrix. Confirm all runtime jobs operate on identical checksums.

### Exercise 7 — Required Checks and Skipped Jobs

Create a job gated by file path conditions. Open a PR changing files outside that condition and observe job/aggregate gate statuses. Adjust so required checks are never unintentionally bypassed.

### Exercise 8 — Decouple Publishing from the Matrix

Design a workflow where the matrix solely verifies. A single release job waits for all required checks, builds or fetches the tested artifact, and publishes once. Name artifacts with version and digest.

### Exercise 9 — Estimate Matrix Cost

Calculate job counts when adding Java, OS, database, and build tool axes. Pick combinations for PR, nightly, and release; explain which risks each tier covers.

## 27. Self-Check Questions

1. What is a CI matrix and what does a matrix entry represent?
2. Why do job counts scale as the product of axes?
3. How does minimum supported JDK differ from latest tested JDK?
4. Where do build JDK, compiler toolchain, target release, and test runtime differ?
5. Does a compile matrix prove runtime compatibility?
6. When should you compile once and run the same artifact across multiple runtimes?
7. How does `fail-fast` differ from `continue-on-error`?
8. Why should all supported JDKs not be allowed to fail?
9. How do `include` and `exclude` control combinations?
10. When should the full matrix run on PRs vs. moving parts to nightly?
11. What must branch protection ensure for required matrix checks?
12. Why is `skipped` not equivalent to `pass`?
13. Why should publishing not live inside every matrix entry?
14. When should cache keys reflect the Java version?
15. How do you distinguish product failures from runner/toolchain failures?
16. What verifications does a Java library need before claiming support for a new JDK?
17. When dropping support for a JDK, which items need updating?

A Java version matrix turns compatibility commitments into observable CI checks. Explicitly define supported versions, distinguish compilers from runtimes, set failure policies matching commitment tiers, and scope tests by risk. When artifacts are built and published once after required checks pass, pipelines accurately report which versions were verified and which exact binary was released.
