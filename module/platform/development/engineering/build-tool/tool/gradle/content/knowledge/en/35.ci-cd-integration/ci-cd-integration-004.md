# Distinguishing Acceleration Caches from Artifacts to Retain or Release in Gradle CI/CD

In CI/CD, the following two statements **do not share the same meaning**:

- "The build **cached** the compilation results so the next run is faster."
- "The build produced an **artifact that is retained and can be downloaded/released**."

A cache helps **avoid repeating expensive work** when matching data is available. An artifact serves **to deliver the output of a build, verification, deployment, or release**, with a name, provenance, retention period, and dedicated access controls. A cached task output *can* be used to produce an artifact, yet a cache entry **is not a substitute** for a pipeline artifact or an immutable release package.

This Knowledge lesson **"Distinguishing Acceleration Caches from Artifacts to Retain or Release"** belongs to the **CI/CD Integration** group of **Gradle Build Tool**. It distinguishes three tiers that can all hold JAR/ZIP files while serving completely different purposes:

1. **Gradle/CI cache:** data that can be lost and regenerated, primarily to speed up subsequent builds.
2. **CI workflow/job artifact:** the concrete output of **one job or workflow run**, retained for download, inspection, passing between jobs, or investigation, typically with finite retention.
3. **Release artifact / package registry / image registry:** a distributable with coordinates, version or digest, verifiable provenance, access control, and retention governed by release policy.

Contents cover Gradle build cache (local/remote), configuration/dependency caches, GitHub Actions/GitLab CI caching versus artifacts, the build-once–promote-many policy, a runnable Java 17 + Gradle 8.10.2 lab, pipelines with real upload/download, SHA-256, provenance, security checks, and how to handle expired artifacts while caches remain (or vice versa).

## 1. Comparison Table: Cache, CI Artifact, and Release Artifact

| Criterion | Acceleration Cache | CI Job/Workflow Artifact | Release Artifact |
| --- | --- | --- | --- |
| **Goal** | Avoid re-downloading/recompiling/re-running prior work | Retain or pass outputs of a pipeline run | Provide the exact software version to consumers/deployments |
| **Identifier** | Cache key/hash, OS/Gradle/input fingerprints | Workflow/pipeline run ID, job, artifact name | GAV, package version, image digest, release tag, and checksum |
| **Can be evicted early?** | **Yes**, eviction is normal behavior | **Yes**, typically per CI retention | Not arbitrarily; per release/registry policy |
| **Consumer** | Gradle tasks, package manager, later jobs | QA, security scan, downstream job, build viewer | Deployment, external systems, customers, prod environments |
| **Correctness condition** | Cache miss can still build from trusted sources | Real artifact exists, right job, right files, not expired | Tested, versioned, traceable, integrity and access-controlled |
| **Is source of truth?** | **No** | Evidence source of a run within retention window | Can serve as official distribution source for a version |
| **Interchangeable?** | Should not be | Does not replace a registry for long-term releases | Not used to store Gradle User Home cache |
| **Example** | Cached `JavaCompile` outputs / downloaded dependencies | ZIP, JAR, test report of run #125 | Maven `group:artifact:version`, OCI image `name@sha256`, GitHub Release asset |

A useful design rule: **if clearing the cache loses the "only copy" of an application so it cannot be released, the pipeline is broken.** Conversely, if you upload the entire `~/.gradle/caches` folder as a release artifact, you are storing internal technical data rather than a consumer-meaningful deliverable.

## 2. Distinguishing by Data Lifecycle

```mermaid
flowchart LR
    S["Source commit + build definition"] --> B["Gradle build"]
    C["Local / remote build cache"] <--> B
    D["Dependency cache"] --> B
    B --> O["Outputs under build/libs, build/distributions"]
    O --> V["Verify: compile, tests, security, checksum"]
    V --> U["Upload CI artifact (run ID + retention)"]
    U --> A["Download in another job, verify digest"]
    A --> R["Promote approved build to release / registry"]
    R --> DEP["Deploy by version/digest"]
```

Three critical boundaries exist here:

- **Build:** outputs are generated or restored from cache, yet the files must actually exist at the declared output paths.
- **CI artifact upload:** copies/stores the outputs of the **current run** in the artifact service—not "a cache key already exists".
- **Release promotion:** verifies and delivers **the exact bytes that were tested** to the release repository or target environment; never silently rebuild different bytes.

Caching can accelerate the `Build` arrow. It does not remove the requirements for `Verify`, `Upload`, or `Promote`.

## 3. "Artifact" Has Three Contexts

The term **artifact** is used broadly, so team discussions should always specify the kind:

1. **Gradle task output artifact:** JAR, ZIP, or class directory produced by a task under `build/`. It can be an input to another task and may be stored by Gradle's task output cache if the task is cacheable.
2. **CI job artifact:** file/directory retained by the GitHub Actions or GitLab CI uploader after a job. A name like `candidate-jar` is an object name in the artifact service, not a Maven coordinate.
3. **Published artifact:** a versioned/digested package in Maven/Nexus/Artifactory/GitHub Packages, an OCI registry, a release store, or a managed distribution repository.

For example, the same file `ci-artifacts-lab-1.0.0.jar` can simultaneously:

- Reside in `build/libs/` on the CI runner during the build job.
- Be uploaded as workflow artifact `candidate-jar` and downloaded in a verification job.
- Be published to a registry under a governed name/version; that location is the release channel.

**Having the same bytes does not turn three storage locations into one service.** Each has its own retention, ACL, provenance, and access mechanisms.

### "Released Build" Does Not Mean "A Build CI Once Ran"

A JAR produced in a PR run is not automatically a production release. Only after testing, approval, verification of commit/version/digest, and promotion into a release channel per policy does it become a release candidate or official release.

## 4. Gradle Build Cache: Data to Avoid Re-Executing Tasks

Gradle's build cache stores **task outputs** of cacheable tasks keyed by a cache key. The cache key reflects task implementation plus declared inputs/outputs, rather than a user-assigned label like `release-1.0.0`.

```bash
./gradlew build --build-cache
```

or in `gradle.properties`:

```properties
org.gradle.caching=true
```

If Gradle finds matching outputs in the cache, a task like `compileJava` may report:

```text
> Task :compileJava FROM-CACHE
```

**This is only an illustrative task outcome line**, not a complete Gradle log and not a guarantee that every run will show `FROM-CACHE`. The same task on a workspace without deleted outputs might report `UP-TO-DATE`; non-cacheable tasks may still execute.

### What a Cache Hit Does **Not** Prove

- Does not prove `jar`, `distZip`, or test reports were uploaded to the CI artifact service.
- Does not prove pipeline quality/security gates passed.
- Does not prove the build has an official version or was published.
- Does not prove the artifact contains no secrets or was signed.
- Does not prove task outputs exist in the registry needed for deployment.
- Does not guarantee 100% of the task graph hit cache: `jar`, `Copy`, and lifecycle tasks are typically not cacheable by default.
- Does not guarantee the cache entry will still exist next week; eviction/retention are part of the design.

### Cache Key Differs from Artifact Digest

A **cache key** answers "can this task reuse outputs from an equivalent prior execution?". An **artifact JAR's SHA-256 digest** answers "are these the exact bytes of the JAR file that was verified?". Both hashes have **different semantics and scopes**.

You cannot treat a build cache key as a substitute for a distribution's SHA-256 or as a Maven artifact coordinate.

## 5. Local, Remote, and CI Platform Caches: Three Scopes

| Layer | Typical Location | Why Useful? | Used as Release Storage? |
| --- | --- | --- | --- |
| Gradle local task output cache | `GRADLE_USER_HOME/caches/build-cache-1/` | Reuses task outputs on one machine, even after `clean` | No |
| Gradle remote build cache | Cache server with its own protocol and ACL | Multiple developers/CI agents reuse cacheable task outputs | No |
| CI platform cache | GitHub Actions/GitLab Runner cache storage | Restores dependency/Gradle User Home across jobs/runs | No |
| Dependency cache | `GRADLE_USER_HOME/caches/modules-2/` | Avoids repeated downloads of external dependencies | No |
| Configuration cache | `<root>/.gradle/configuration-cache/` | Skips configuration phase when valid | No |

**Gradle remote build cache** and **GitHub Actions cache** are not the same thing. Remote build cache speaks Gradle's task output protocol and cache keys; CI platform caches typically archive directories/files to restore in subsequent jobs. Both can be used with clear policies, without duplicating every cache type.

### Local Then Remote

When both local and remote Gradle build caches are enabled, Gradle generally checks local first, then remote on a local miss; results fetched from remote can be saved locally. A common policy: **trusted CI pushes to remote**, while developers or untrusted PRs are read-only, with appropriate access rights and server retention.

**Do not grant every forked PR write permission to a shared trusted cache.** If a task writes a bad cache entry or data is tampered with, consumer builds could use incorrect outputs. Trust boundaries, CI branch policies, and sometimes separate cache namespaces are necessary.

## 6. Gradle `clean` Neither "Preserves Artifacts" Nor "Wipes All Caches"

The `clean` task of the Base/Java/Application plugin deletes build outputs under the corresponding `layout.buildDirectory`. For example:

```bash
./gradlew clean
./gradlew build --build-cache
```

After `clean`:

- `build/libs/...jar` and `build/distributions/...zip` may be deleted from the workspace.
- Gradle User Home build cache and dependency cache typically **remain intact**.
- A subsequent build may restore some compile/test outputs from cache and then **recreate the packaged files**.
- Previously uploaded workflow artifacts remain retained per CI retention, independent of the local directory.
- Release artifacts in a registry are not deleted just because you ran `clean` on a machine.

**Do not use `clean` as a publishing mechanism.** It does not invoke `upload-artifact`, `publish`, or release tools. Conversely, do not use `--no-build-cache` as a way to "delete a released artifact"; it is just a flag for a Gradle invocation.

## 7. Artifact Retention Differs from Cache Eviction

A cache may be purged when unused for a while, low on space, when the cache key changes, or when the CI platform enforces eviction rules. This is **acceptable** behavior if dependencies can be re-downloaded or outputs rebuilt from pinned sources.

A **CI artifact** might have a retention of 7/14/30 days depending on job/repository settings. After that limit, downstream users cannot assume they can still download the JAR from an old run. Retention is not a long-term guarantee.

A **release registry** must have its own policy: versioning, ACLs, artifact immutability, number of versions to keep, yanking/revocation workflows, and auditing. Retention can be long, though not "forever" by default; that is an operational and contractual decision of the organization.

Examples:

| Data | Example Duration | Meaning |
| --- | --- | --- |
| GitHub/GitLab CI cache | Subject to quota/eviction, not a product availability SLA | For acceleration; can miss at any time |
| PR CI artifact | 14 days (illustrative policy) | Sufficient for review/debug/QA within a finite window |
| Approved candidate | Per release candidate lifecycle | Awaits scanning, signing, review |
| Released version 1.0.0 | Per registry/release policy | Reliably referenced by systems or users |

**Do not raise cache retention to 365 days just to store releases.** Caches do not provide package registry semantics; nor should you upload a binary to a registry on every run if it is merely a temporary compiler output.

## 8. Key Principle in CI/CD: An Artifact Is a *Contractual Output*

For a Java application, the contract might specify:

- **Artifact name:** `ci-artifacts-lab-1.0.0.jar` and `ci-artifacts-lab-1.0.0.zip`.
- **Build source:** commit SHA, branch/tag, workflow run, Gradle Wrapper version, Java toolchain.
- **Validation:** Java compilation, smoke checks, unit/integration tests, policy gates.
- **Integrity:** SHA-256 of the file bytes; signature/attestation if needed.
- **Provenance:** build workflow, runner/toolchain, managed dependencies.
- **Storage:** CI artifact service for the run; registry/release store for the version.
- **Retention:** 14 days for candidate artifacts; registry per release policy.
- **Consumption:** verify/QA jobs download the exact artifact name/run/digest; deployment does not accidentally rebuild.
- **Security:** only trusted CI pushes releases; PRs can build without release credentials.

Not every file under `build/` belongs to the contract. `build/tmp`, `build/classes`, and Gradle caches are internal. Only the JAR/ZIP/reports actually needed for handoff should be uploaded via an allowlist.

## 9. Java 17 Lab: Building JAR/ZIP, Verifying, and Retaining Exact Results

We build a Java application **with no external library dependencies** so Java commands run standalone and CI is easy to reproduce. Use **Gradle Wrapper 8.10.2** (or a compatible version) and Java 17.

Produce:

- A JAR with `Main-Class` runnable via `java -jar`.
- An application distribution ZIP containing the JAR and launch scripts.
- A `verifyApp` task checking behavior using a standalone Java main class under `src/test/java`.
- `check` depending on `verifyApp`, so `build` includes a smoke check even though the lab **does not use JUnit**.
- Archive options supporting reproducible entry order/timestamps.

**The goal is not to prove a task is always `FROM-CACHE`.** The goal is that **whether outputs are freshly executed or restored from cache, CI must still end up with real artifact files and upload those exact files**.

### 9.1. Complete File Tree

```text
ci-artifacts-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/java/demo/ci/Main.java
│   └── test/java/demo/ci/VerifyApp.java
└── .github/
    └── workflows/
        └── gradle-ci.yml
```

`gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties` must be generated and committed via the Gradle Wrapper task—**never** create a dummy empty JAR. The GitHub workflow will only run when sources live in a GitHub repository; local Gradle builds work without the workflow.

### 9.2. `settings.gradle`

```groovy
rootProject.name = 'ci-artifacts-lab'
```

This is a **single-project build**. No extra modules need `include`. The root name also becomes the default convention for the base name of the JAR and application distribution.

### 9.3. `gradle.properties`

```properties
# Optimize Gradle task outputs; does not upload releases.
org.gradle.caching=true
```

Enables task output build caching so during testing you may observe `UP-TO-DATE`/`FROM-CACHE` on supported tasks. Do not configure it as official artifact storage.

### 9.4. `build.gradle` (Groovy DSL)

```groovy
plugins {
    id 'application'
}

group = 'demo.ci'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'demo.ci.Main'
}

// Lab has no external runtime dependencies.
// Therefore the JAR can run directly with java -jar.
tasks.named('jar', Jar) {
    manifest {
        attributes('Main-Class': 'demo.ci.Main')
    }
}

// Explicit flags for Gradle 8.10.2.
// Gradle 9+ uses corresponding reproducible defaults.
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}

// JavaExec runs a custom smoke check without needing JUnit.
tasks.register('verifyApp', JavaExec) {
    group = 'verification'
    description = 'Verify the Java application behavior'
    dependsOn tasks.named('testClasses')
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.ci.VerifyApp'
}

// Build succeeds only after the smoke check passes.
tasks.named('check') {
    dependsOn tasks.named('verifyApp')
}
```

**Explanation of each decision:**

- `application` applies the Java plugin and Distribution plugin, creating `run`, `distZip`, and scripts.
- `version='1.0.0'` makes artifact names deterministic. Real projects can derive version from a release policy rather than hard-coding it forever.
- Java toolchain 17 and `options.release=17` define language/API/bytecode targets.
- `jar.manifest.Main-Class` only tells `java -jar` the main class; this is **not** a shadow/fat JAR bundling every dependency. The lab has no external dependencies so it runs directly.
- `preserveFileTimestamps=false` and `reproducibleFileOrder=true` avoid some sources of filesystem nondeterminism in archives; they **do not guarantee 100% byte-for-byte reproducibility** if inputs or toolchains differ.
- `verifyApp` is a `JavaExec` task depending on test source set classes, checking logic without downloading JUnit.
- `check.dependsOn(verifyApp)` makes the smoke check a quality gate of `build`. The default `test` task may report `NO-SOURCE` because the lab provides no JUnit test classes; **do not mistake that for having run a real JUnit suite**.

### 9.5. `src/main/java/demo/ci/Main.java`

```java
package demo.ci;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "CI artifact ready";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

The class has no network, clock, or randomness. With Java 17 and the same source, its stdout is deterministic.

### 9.6. `src/test/java/demo/ci/VerifyApp.java`

```java
package demo.ci;

public final class VerifyApp {
    private VerifyApp() {
    }

    public static void main(String[] args) {
        String actual = Main.message();
        if (!"CI artifact ready".equals(actual)) {
            throw new AssertionError(
                "Unexpected application message: " + actual
            );
        }
        System.out.println("SMOKE_OK");
    }
}
```

This is a **Java `main`-based smoke test**, not JUnit. If the assertion fails, the Java process returns a non-zero exit code and the Gradle `JavaExec` task fails, causing `check`/`build` to fail. In a real product, add thorough unit/integration tests and keep `verifyApp` as a supplemental step rather than replacing the full test suite.

### 9.7. Generating the Wrapper and Running

At the new project root, when a compatible Gradle is installed:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Then on Linux/macOS:

```bash
./gradlew --version
./gradlew clean build distZip --build-cache --console=plain
./gradlew -q verifyApp
java -jar build/libs/ci-artifacts-lab-1.0.0.jar
```

PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean build distZip --build-cache --console=plain
.\gradlew.bat -q verifyApp
java -jar build/libs/ci-artifacts-lab-1.0.0.jar
```

Stdout **printed by `VerifyApp.main`**:

```text
SMOKE_OK
```

Stdout **printed by `Main.main` when running the JAR**:

```text
CI artifact ready
```

These lines are not the complete console log of `gradlew build`, since Gradle prints task statuses, timing, and cache behavior depending on the environment.

### 9.8. Actual Artifacts After Build

Expected:

```text
build/
├── libs/
│   └── ci-artifacts-lab-1.0.0.jar
├── distributions/
│   ├── ci-artifacts-lab-1.0.0.zip
│   └── ci-artifacts-lab-1.0.0.tar
├── classes/
│   ├── java/main/demo/ci/Main.class
│   └── java/test/demo/ci/VerifyApp.class
└── ...
```

`build` can create distribution archives via the Application/Distribution plugins. In the lab, `distZip` is explicitly invoked so the ZIP target is visible. The JAR and ZIP are **the output files selected as CI artifacts**. The `classes` directory and temp files are mainly internal to Gradle and are not packages delivered to consumers.

A common point of confusion: both the JAR and ZIP are "artifacts", yet the **ZIP application distribution** contains launch scripts/runtime dependencies per Application plugin conventions; the **plain JAR** in the lab runs directly only because it has no external runtime dependencies. For apps with external dependencies, never assume `java -jar build/libs/app.jar` has all dependencies; you need an application distribution, proper classpath/launcher, or a dedicated fat JAR plugin.

### 9.9. Verifying Outputs Before Uploading

Linux/macOS:

```bash
test -s build/libs/ci-artifacts-lab-1.0.0.jar
test -s build/distributions/ci-artifacts-lab-1.0.0.zip
java -jar build/libs/ci-artifacts-lab-1.0.0.jar
sha256sum build/libs/ci-artifacts-lab-1.0.0.jar
sha256sum build/distributions/ci-artifacts-lab-1.0.0.zip
```

`test -s` checks that the file exists and is non-empty, **not** that it is a valid binary. `java -jar` verifies the entry point. SHA-256 gives a digest of the current bytes, without independently authenticating the source's trustworthiness.

PowerShell:

```powershell
Test-Path build/libs/ci-artifacts-lab-1.0.0.jar
Test-Path build/distributions/ci-artifacts-lab-1.0.0.zip
java -jar build/libs/ci-artifacts-lab-1.0.0.jar
Get-FileHash -Algorithm SHA256 build/libs/ci-artifacts-lab-1.0.0.jar
```

`Test-Path` only checks existence; if used in CI, check the result and explicitly fail when false. For releases, fuller security/compatibility gates and provenance are needed beyond a single `Main` run.

## 10. Running Java 17 Standalone with `javac`/`java`

Because the source code has no external dependencies, Java logic can be confirmed without Gradle:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes \
    src/main/java/demo/ci/Main.java \
    src/test/java/demo/ci/VerifyApp.java
java -cp manual-classes demo.ci.VerifyApp
java -cp manual-classes demo.ci.Main
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes src/main/java/demo/ci/Main.java src/test/java/demo/ci/VerifyApp.java
java -cp manual-classes demo.ci.VerifyApp
java -cp manual-classes demo.ci.Main
```

Output of the **two `java` commands in order**:

```text
SMOKE_OK
CI artifact ready
```

**Limitation:** `javac` only generates class files in `manual-classes`; it does not produce the Gradle JAR, application ZIP, Gradle cache entries, or CI artifacts. Correct Java execution does not mean the pipeline uploaded files or published a package. This is a key lesson about the boundary between build logic and the artifact lifecycle.

## 11. Equivalent Kotlin DSL (Without Rewriting Java)

If the team uses Kotlin DSL, replace `settings.gradle` with `settings.gradle.kts`:

```kotlin
rootProject.name = "ci-artifacts-lab"
```

And replace `build.gradle` with `build.gradle.kts`:

```kotlin
plugins {
    application
}

group = "demo.ci"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.ci.Main")
}

tasks.named<Jar>("jar") {
    manifest {
        attributes["Main-Class"] = "demo.ci.Main"
    }
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

val verifyApp by tasks.registering(JavaExec::class) {
    group = "verification"
    description = "Verify the Java application behavior"
    dependsOn(tasks.named("testClasses"))
    classpath = sourceSets["test"].runtimeClasspath
    mainClass.set("demo.ci.VerifyApp")
}

tasks.named("check") {
    dependsOn(verifyApp)
}
```

Java sources stay unchanged, and `gradle.properties` remains `org.gradle.caching=true`. Run with the same Wrapper, `java -jar`, and `javac`; stdout remains `SMOKE_OK` and `CI artifact ready`.

**This is a full build script replacement**, not keeping both `build.gradle`/`build.gradle.kts` controlling one project and expecting Gradle to merge them. Do not mix Groovy property assignment with Kotlin DSL `Property.set(...)` in the same file.

## 12. GitHub Actions: Cache for Speed, Artifact for Handoff

According to GitHub documentation, dependency caching and workflow artifacts address two different needs: **caching** speeds up across workflow runs; **artifacts** persist files after a workflow run and pass them from one job to another. The two mechanisms have separate APIs/retentions/permissions.

In the following example:

- `gradle/actions/setup-gradle` manages caching for parts of Gradle User Home; do not simultaneously use `actions/cache` and `setup-java cache: gradle` for the same home.
- `actions/upload-artifact` uploads the **JAR, checksum, and ZIP**, not all of `~/.gradle`.
- `actions/download-artifact` downloads the JAR built in the previous job; the consuming job **does not rebuild**.
- Action majors in the example reflect official documentation checked at the time (`checkout` v7, `setup-java` v6, `setup-gradle` v6, `upload-artifact` v7, `download-artifact` v8); in production, pin each action to a **reviewed full commit SHA** and verify runner/GHES compatibility before upgrading.

### 12.1. Complete Workflow `.github/workflows/gradle-ci.yml`

```yaml
name: Gradle CI - cache vs artifacts

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build-and-upload:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout source
        uses: actions/checkout@v7

      - name: Install Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Setup Gradle cache
        uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic

      - name: Compile, verify and package
        run: ./gradlew --no-daemon clean build distZip --build-cache

      - name: Verify JAR runtime
        run: java -jar build/libs/ci-artifacts-lab-1.0.0.jar

      - name: Generate checksum
        run: |
          cd build/libs
          sha256sum ci-artifacts-lab-1.0.0.jar > ci-artifacts-lab-1.0.0.jar.sha256

      - name: Save CI JAR artifact
        uses: actions/upload-artifact@v7
        with:
          name: candidate-jar
          path: |
            build/libs/ci-artifacts-lab-1.0.0.jar
            build/libs/ci-artifacts-lab-1.0.0.jar.sha256
          if-no-files-found: error
          retention-days: 14

      - name: Save application distribution
        uses: actions/upload-artifact@v7
        with:
          name: candidate-distribution
          path: build/distributions/ci-artifacts-lab-1.0.0.zip
          if-no-files-found: error
          retention-days: 14

  consume-same-binary:
    needs: build-and-upload
    runs-on: ubuntu-latest

    steps:
      - name: Install Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Download candidate JAR
        uses: actions/download-artifact@v8
        with:
          name: candidate-jar
          path: incoming

      - name: Verify checksum and execute downloaded JAR
        run: |
          cd incoming
          sha256sum --check ci-artifacts-lab-1.0.0.jar.sha256
          java -jar ci-artifacts-lab-1.0.0.jar
```

**Why are these two distinct functions?**

- `setup-gradle` may restore Gradle dependencies/scripts/outputs to make the build job faster. **No subsequent job may treat a cache entry as a verified release output.**
- `upload-artifact` checks **specific file paths** and stores them as workflow artifacts for 14 days per the example configuration.
- `consume-same-binary` has no `checkout` or `./gradlew build`. It downloads the exact JAR produced in `build-and-upload`, verifies its checksum, and runs it.
- CI caching has no bearing on the second job needing `download-artifact`: they are two different services.
- `if-no-files-found: error` forces the workflow to fail instead of "succeeding without uploading anything" if an artifact path is wrong.
- `needs` establishes a job dependency; the consume job does not run unless the build-and-upload job succeeds.
- The workflow has only **one build job** uploading artifacts per name; in a matrix where multiple jobs write the same name, a dedicated naming/aggregation strategy is needed to avoid immutable artifact conflicts.
- `retention-days: 14` is the **workflow artifact retention**, not the retention of the Gradle User Home cache or a registry release.

### 12.2. Explaining Action Version and Caching Policy

At the time of verifying the guide, `gradle/actions/setup-gradle@v6` provides caching providers. The sample picks `cache-provider: basic`, a familiar CI-cache-backed option; if an organization uses another provider, evaluate licensing/permissions/quotas accordingly.

Do not add:

```yaml
# Do not add concurrently for the same Gradle User Home.
# - uses: actions/setup-java@v6
#   with:
#     cache: gradle
# - uses: actions/cache@v4
#   with:
#     path: ~/.gradle
```

to the same workflow when `setup-gradle` already manages caching, because multiple mechanisms saving/restoring the same `GRADLE_USER_HOME` can race, overwrite state, or make cache misses hard to trace.

**When there is no cache:** a `setup-gradle` cache miss causes the job to compile/download what is needed and continue. **When there is no artifact:** `consume-same-binary` must not pick a random cache entry as a substitute for the uploaded JAR; the job must fail or require an upstream rerun.

### 12.3. Stdout of the Consume Job

The `sha256sum --check` step prints:

```text
ci-artifacts-lab-1.0.0.jar: OK
```

This line is the output of the checksum tool **when the file matches**. The next `java -jar` step prints:

```text
CI artifact ready
```

This is conditional output confirming the file is valid, not the entire job log. If the checksum fails, the shell in the workflow exits on that step (non-zero exit code), and the artifact must not be considered valid.

### 12.4. Why Does Caching Not Replace `upload-artifact`?

A Gradle cache entry:

- May only contain `compileJava` classes, without the final JAR/ZIP.
- May be evicted by quota, retention, or input/toolchain changes.
- Lacks a "candidate-jar of run N" contract and lacks an equivalent UI/distribution API.
- Could suffer cache poisoning if trust policy is weak.
- Does not serve approvals/traceability to a specific workflow run the way CI artifacts do.

Even if `jar`/`distZip` are built quickly from reused compile outputs, you still must **upload those concrete files**.

### 12.5. Downloading Artifacts Across Jobs and Workflows

Within the same workflow, `download-artifact` can fetch artifacts by name or ID uploaded earlier. Across **different workflow runs/repositories**, you need to specify run ID/repository and appropriate permissions/tokens per docs; do not assume the name `candidate-jar` is globally unique across the repository forever.

For promotions occurring days later, relying solely on short-retention workflow artifacts easily leads to "artifact not found". A more durable approach is promoting approved builds into an artifact registry or release store with appropriate versioning/retention and digests.

## 13. GitLab CI: `cache:` and `artifacts:` Are Two Different Keywords

GitLab docs distinguish: **cache** is normally for downloaded dependencies and regenerable data across pipelines; **job artifacts** pass results between stages and store pipeline-bound reports/binaries. When outputs require a stable URL/version and must outlive the pipeline, use a **package registry/release store**.

Example `.gitlab-ci.yml` for the same Groovy lab (separate config if using GitLab; do not run concurrently with the GitHub workflow on the same platform):

```yaml
image: eclipse-temurin:17-jdk

variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle-ci"

stages:
  - build
  - inspect

compile_candidate:
  stage: build

  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
        - build.gradle
    paths:
      - .gradle-ci/caches/
      - .gradle-ci/wrapper/

  script:
    - sh ./gradlew --no-daemon clean build distZip --build-cache
    - java -jar build/libs/ci-artifacts-lab-1.0.0.jar

  artifacts:
    when: on_success
    expire_in: 14 days
    paths:
      - build/libs/ci-artifacts-lab-1.0.0.jar
      - build/distributions/ci-artifacts-lab-1.0.0.zip

inspect_candidate:
  stage: inspect
  needs:
    - job: compile_candidate
      artifacts: true

  script:
    - java -jar build/libs/ci-artifacts-lab-1.0.0.jar
```

Key takeaways:

- `GRADLE_USER_HOME` is placed under the project directory so GitLab runner caching can pick up relative paths; this is a CI-specific choice, not required for local builds.
- `cache:key:files` derives the key from the listed configuration files; when versions/build definitions change, the cache namespace can change. This is an **acceleration**, and jobs must tolerate cache misses.
- `cache:paths` keeps part of Gradle User Home; **do not** treat it as a pipeline output.
- `artifacts:paths` retains the job's JAR and ZIP upon build success, with `expire_in: 14 days`.
- `inspect_candidate` receives artifacts from `compile_candidate` via `needs:artifacts`, independent of whether the GitLab cache was restored.
- The example intentionally **does not cache `build/` as an arbitrary directory**: Gradle task history, timestamps, and outputs can behave differently when restored verbatim; use Gradle-aware caching/remote build cache or a well-measured policy.
- Using `sh ./gradlew` inside containers avoids depending on the checkout executable bit; real repos should still commit trusted Wrapper JAR/properties. Adjust the shell if using a different image/runner.
- GitLab artifacts are also governed by instance/project retention policies; `expire_in` requests a duration, while settings keeping artifacts from the latest pipeline can affect actual retention.

If the project uses `build.gradle.kts`, update `cache:key:files` accordingly; the YAML example matches the lab's **Groovy build script**.

## 14. A CI Artifact Built from Cached Outputs Is Still Valid

A build might show the sequence:

```text
compileJava         FROM-CACHE
processResources    NO-SOURCE
classes             lifecycle
jar                 EXECUTED / UP-TO-DATE depending on run
distZip             EXECUTED / UP-TO-DATE depending on run
verifyApp           EXECUTED
upload-artifact     uploads JAR/ZIP files from build/
```

This is an **illustrative case**, not a fixed log. What matters is that the pipeline **verifies the actual output files** and passes quality gates before uploading/promoting.

Using cached compile outputs does not make a JAR "less trustworthy" if the cache is protected and task inputs/outputs are accurate. However:

- The cache server must have a proper trust policy.
- Build scripts/plugins/toolchains must be pinned and reviewed.
- Tests must run or have an explicit, policy-approved decision for skipping.
- Checksums/provenance should be computed on the **final artifact files**.
- Releases must never be approved merely because of a cache hit.

A common process flaw is using a cache key as a "pointer to the QA-passed build" and skipping CI artifact storage. A cache key does not carry QA approval metadata or policy.

## 15. Build Once, Promote the Same Bytes

The CD principle is often stated as: **build once, promote the exact same artifact across environments**.

Good example:

```text
Commit abc123 -> CI build -> JAR sha256=H1
                         -> unit/integration/security gates
                         -> Candidate artifact + H1
                         -> Staging downloads H1
                         -> Approval
                         -> Production downloads exact H1
```

Drift-prone example:

```text
Commit abc123 -> CI builds JAR sha256=H1 -> QA passes
              -> Deploy job re-runs ./gradlew build -> JAR sha256=H2
              -> Deploys H2 (not guaranteed identical to tested bytes)
```

Even though both build from the same commit, differences in timestamps, dynamic dependencies, generated code, environment, or tool versions can make **H2 differ from H1**. Rebuilding is not always wrong, but if the release contract demands deploying **the exact binary tested**, the workflow must download and promote the artifact rather than silently recompiling.

### Registry by Product Type

- **Java library**: Maven repository via `maven-publish`, coordinates `group:artifactId:version`.
- **Containerized application**: OCI registry with image tag and especially immutable `sha256` digest.
- **Standalone Java application**: ZIP/TAR distribution, package repository, object storage/release assets with version/ACL/retention.
- **Mobile/Desktop installers**: signing, release channels, and corresponding distribution stores.

Do not use a "Gradle cache server" as a Maven repository. Cache keys and Maven coordinates serve two different contracts.

## 16. Attaching Identity to Artifacts Instead of Relying on Simple Filenames

`ci-artifacts-lab-1.0.0.jar` only indicates the base name/version configured by the build script. Real CI/CD needs additional metadata:

| Field | Example Meaning |
| --- | --- |
| Source repository | URL/ID of source repo that built it |
| Commit SHA | Immutable commit checked out |
| Build run ID/attempt | CI run that produced the artifact |
| Gradle version | Committed Wrapper distribution |
| Java runtime/toolchain | JDK major/version/vendor policy |
| Artifact version | Semantic version or CI build version |
| SHA-256 | Digest of uploaded JAR/ZIP file |
| Quality results | Unit, integration, SAST, licensing, policy gates |
| Artifact provenance | Workflow identity, runner/build parameters |
| Release approval | Who/which rule authorized promotion |
| Retention | Retained until when and in which store |

If storing artifacts in a separate object store, you can store a sidecar JSON metadata file alongside the JAR/ZIP. If using a package registry, populate registry metadata and record commit/run provenance. **You do not need to cram every piece of metadata into the filename**, yet you must have a way to locate the exact build.

### Hash Does Not Equal Signature

`sha256sum` detects whether a file changed compared to a trusted checksum. If an attacker modifies **both the file and the checksum in the same place**, the checksum alone cannot verify who built it. Digital signatures and build provenance/attestations provide additional assurance when generated and verified against proper trust anchors.

## 17. Artifact Attestation and SBOM for Secure Releases

GitHub Actions supports **artifact attestations** to generate verifiable evidence of where/how an artifact was built. Example **advanced optional snippet**, not required to run the lab workflow:

```yaml
# Snippet requires appropriate permissions and GitHub plan support.
permissions:
  contents: read
  id-token: write
  attestations: write

steps:
  - name: Attest JAR provenance
    uses: actions/attest@v4
    with:
      subject-path: build/libs/ci-artifacts-lab-1.0.0.jar
```

This **is not a complete workflow**: it must be integrated into a workflow where the artifact was built earlier, ensuring GitHub plan/repository eligibility, permissions, and organizational policy. Use an action/CLI to verify the attestation at deploy or release gates.

An **SBOM** (Software Bill of Materials) describes dependencies/components. If policy requires an SBOM, generate it with an approved tool, bind it to the artifact digest/version, and store it as a companion release artifact. Never leave the SBOM solely in an ephemeral cache expecting downstream users to audit the supply chain months later.

### Separating Signing and Publishing from PR Builds

- PR builds can use a read-only cache and upload candidate artifacts for review.
- Release jobs run only from trusted refs/tags/branches, with approvals and scoped credentials.
- Never supply registry write tokens to untrusted fork PRs.
- Use OIDC and short-lived credentials when supported by the platform, avoiding hard-coded secrets.
- Production deploys should verify digest/provenance before running binaries.
- Release metadata must record artifact ID/digest, not just "workflow green".

## 18. Why Gradle Cache Is Not a Backup Store

A build cache is designed to support **eviction**. A server may delete entries by retention/quota, change cache formats, restart, or be reset. This is normal because task outputs can be regenerated from sources/inputs. A binary that exists only in a cache is **a predictable single point of data loss**.

With CI artifact services, data also expires; however, they have an **explicit contract**: artifact name/run, download APIs, and configured retention. If the organization needs artifacts for years, **promote them to an appropriate registry/release storage** rather than simply increasing workflow retention beyond quotas/policies.

### The Crucial Recovery Question

"Six months from now, can I download **the exact build deployed to production**?"

- If only in build cache: **not guaranteed**.
- If only in a 14-day CI artifact: **not guaranteed**.
- If in an immutable package/image/release artifact with proper retention, digest, and provenance: **there is a controlled basis for retrieval**, subject to actual storage policy and access controls.

That is the core difference between **acceleration** and **record of release**.

## 19. Reproducible Archives Are Related but Do Not Replace Artifact Storage

A technique for more stable binaries:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Gradle 9+ sets corresponding reproducible defaults; with Gradle 8.10.2, the lab configures the flags explicitly. This prevents timestamps and filesystem traversal order from affecting JAR/ZIP contents.

However, byte-identical artifacts still depend on:

- Different Java toolchains/vendors/versions affecting compiled bytecode.
- Dependencies/SNAPSHOTs/dynamic versions changing.
- Annotation processors/code generators reading the clock, hostname, or locale.
- Differences in ZIP/JAR manifests, file permissions, or generated metadata.
- Resource processing embedding absolute paths or timestamps.
- Same source commit yet different Gradle plugin versions and external tools.

For critical binary releases, test reproducibility via **two independent builds and compare digests**, not merely by glancing at two flags. And even when a rebuild yields the exact same SHA-256, **the registry/release artifact must still be stored** so consumers can reliably fetch the authorized build.

## 20. Cache Hit Rate Is Not Artifact Success Rate

A CI dashboard might show:

- Dependency cache hit 90%.
- Task output build cache hit 70%.
- P95 build time dropped from 12 minutes to 5 minutes.
- Artifact upload success 99%.
- Release publication success 100%.

These are **different categories of metrics**. A pipeline can build fast thanks to caching yet **upload the wrong path** and end up with no artifact; or artifact upload can succeed while a subsequent quality gate fails.

Measure separately:

| Goal | Appropriate Metric |
| --- | --- |
| Acceleration | Cache hit/miss, remote cache latency, time saved, CPU/network, eviction |
| Build quality | Test pass rate, code coverage, scan results, repeatability |
| CI output | Artifact exists, exact path/size/digest, upload/download success |
| Traceability | Proper retention, artifact run ID, and metadata |
| Release | Registry publication ID/version, digest, attestation, deploy verification |
| Security | Cache push ACL, artifact access control, credential scope, provenance verification |

**Do not use cache hit % as a release KPI**; do not use "upload OK" as a performance KPI.

## 21. Missing Cache vs Missing Artifact: Behavior Must Differ

### On Cache Miss

This must be a normal, recoverable condition:

1. Gradle downloads dependencies if needed.
2. Gradle recompiles/retests/repackages those tasks.
3. The pipeline continues if build logic and source inputs are sound.
4. Runtime increases, while the final artifact retains correctness.

If a cache miss breaks the build because an unversioned/unpublished JAR existed only in cache, that is a **hermeticity/dependency provenance bug**, not a cache service bug.

### On Artifact Upload Miss

This must be a **pipeline failure** when downstream needs the file:

1. Check `build/libs`, `build/distributions`.
2. Check version/name and invoked tasks.
3. Set `if-no-files-found: error` on the uploader.
4. Run downstream jobs only when upstream genuinely uploaded successfully.
5. Never let downstream rebuild "just to have an artifact" when **the exact tested candidate** is required.

### On Missing Release Artifact

Do not use Gradle cache as an automatic fallback. Verify version/digest, permissions, and registry status; if a released artifact is lost, follow an audited recovery/rebuild procedure rather than silently swapping in a new binary under the same version.

## 22. What Should Be Cached vs What Should Be Uploaded?

| File/Directory | Acceleration Cache? | CI Artifact? | Release Registry? |
| --- | --- | --- | --- |
| `~/.gradle/caches/modules-2` | Can be CI/Gradle cached | No | No |
| `~/.gradle/caches/build-cache-1` | Can be Gradle-aware CI cached | No | No |
| `.gradle/configuration-cache` | Depends on policy/secret encryption | No | No |
| `build/classes/java/main` | Managed by Gradle task cache when valid | Usually no | No |
| `build/libs/app.jar` | Do not use whole folder as default CI cache; producer task may cache output | **Yes** if deliverable | **Yes** if release artifact |
| `build/distributions/app.zip` | Similarly, producer may be optimized | **Yes** | **Yes** when distribution |
| `build/reports/tests` | Not a default acceleration cache | Maybe, for QA/debug | Only if release policy requires |
| JUnit XML/coverage report | Not a product artifact | Should be retained per QA policy | Infrequently, unless audit contract |
| Docker image | Build layers have their own cache | Possibly metadata/digest | OCI registry by tag/digest |
| SBOM and attestation | Do not leave solely in cache | Yes, if reviewed in run | Should accompany release per policy |
| `gradlew`/`gradle-wrapper.jar` | Committed source/bootstrap | No need to upload as deliverable | Do not use cache to replace Git |
| Secrets/credentials | **Do not store** as cache input/output | **Do not upload** | **Do not release** |

An artifact upload manifest should be an **allowlist** of paths. Avoid unselective `build/**` uploads that may include temp files, secret-bearing logs, test fixtures, caches, or unnecessary large data.

## 23. Artifact Identity in Multi-Project Gradle

Multi-project example:

```text
:
├── :core
├── :service
└── :cli
```

Each subproject can have its own `build/libs/` and `build/distributions/`. CI should use **explicit task paths and artifact paths**, never assuming all outputs sit at the root.

```bash
./gradlew :core:build :service:build :cli:distZip
```

Possible paths:

```text
core/build/libs/core-1.0.0.jar
service/build/libs/service-1.0.0.jar
cli/build/distributions/cli-1.0.0.zip
```

This **illustrates a conventional layout**, not an extra runnable file tree of the main lab. Actual names depend on root/module versions and archive settings. If a module remaps `projectDir`, physical outputs reside under the real directory. CI upload configurations should rely on **task output locations** rather than mechanically converting Gradle project path `:service` into a filesystem path in every case.

### Customizing `archiveBaseName`

If the team requires a package name different from the project name, use the archive/publication API:

```groovy
tasks.named('jar', Jar) {
    archiveBaseName = 'service-api'
}
```

This snippet is not part of the main lab. When changing archive names, update CI path selectors and artifact manifests. **Do not silently rename the file in a post-build shell step**, leaving task output metadata and publishing policy out of sync.

## 24. Maven `publish` Differs from `upload-artifact`

For a Java library, Gradle `maven-publish` creates publications and tasks to publish to a repository. That differs from GitHub/GitLab CI uploaders:

- `upload-artifact`: usually tied to a CI run with finite retention; consumers use workflow/job artifact APIs.
- `publish`: writes a package to a Maven repository with **Maven coordinates, metadata, version, and repository policy**.
- `gradle build cache`: stores cacheable task outputs, without Maven module metadata/version contracts.

An illustrative snippet for a **Java library**:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'demo.company'
version = '1.0.0'

publishing {
    publications {
        javaLibrary(MavenPublication) {
            from components.java
        }
    }
}
```

**This is a snippet for a different project type, not a standalone runnable file**: production requires a target repository, credentials, signing, and release checks. Do not convert the lab's `application` app into a Maven library without a real need.

For a Java application, a ZIP/TAR distribution or container image is usually more suitable. Registry selection depends on **artifact type and consumer**, not "both have `.jar` files so let's Maven publish".

## 25. Checksums, Signatures, and Provenance Are Three Layers

**Checksum:**

```bash
sha256sum build/libs/ci-artifacts-lab-1.0.0.jar
```

produces a deterministic digest of the current file. It detects byte changes when compared against a trusted digest.

**Signature:** enables verification of signing using a trusted key/certificate; private keys, key rotation, revocation, and verification policy must be managed. Never store signing keys inside the artifact bundle.

**Provenance/attestation:** links the artifact to the workflow, source repository, commit, and build environment in an authenticated way; requires verifying the signature, identity, and subject digest. An SBOM can be attached for supply-chain auditing.

Do not turn a checksum file bundled alongside an artifact into a claim of "absolute safety": if the same attacker alters both the file and the checksum, the verifier will not know it is no longer the QA-approved artifact. Release gates need proper trust anchors and policies.

## 26. Choosing Retention Based on Consumers and Operational Obligations

| Group | Illustrative Choice | Consequence |
| --- | --- | --- |
| PR candidate JAR | 7–14 days | Enough for review; afterward must rebuild or look up official release |
| Integration test logs/reports | 14–30 days | Aids failure analysis; may contain sensitive info needing filtering |
| Nightly snapshot | Per snapshot rules | Do not assume nightly is a permanent release |
| Release candidate | Until approved/rejected and audit requirements end | Provides traceability and digest |
| Official release 1.0.0 | Per registry/version retention policy | Consumers/deployments can reliably download supported builds |
| Gradle cache | Per usage/quota/eviction | Eviction must never lose deliverables |

These are policy examples for decision-making, **not defaults of GitHub/GitLab or Gradle**. Actual retention limits depend on platform/repository/plan settings. When choosing retention, consider storage cost, debugging windows, legal/audit needs, rollback obligations, sensitive data, and release lifecycle.

**Rollbacks must never depend on an expired CI workflow artifact.** If rollback is needed months later, versioned release binaries/digests must be stored in an appropriate repository.

## 27. Multiple OS/JDK Versions: Matrix Artifacts and Cache Keys

For CI matrices running Linux/Windows/macOS or Java 17/21:

- Cache keys should consider OS/architecture/Gradle/JDK/build definition when data is non-portable.
- Artifact filenames/names should indicate the target if binary/platform-dependent.
- Do not let two matrix jobs upload to **the same artifact name** when an immutable uploader does not support merging/updating as intended.
- You can have `app-linux-x64`, `app-windows-x64`, `app-macos-arm64` with separate digests.
- A pure Java app may share a JAR targeting bytecode 17, while launchers/distributions/scripts and native libraries can be platform-dependent.
- Release metadata must specify platform/architecture/JDK requirements.
- Never pick a Windows artifact for a Linux deployment just because the version string matches.

If matrix tests evaluate the same JAR, one way to avoid drift is building the JAR in **a single producer job**, uploading it, and having each test job download that artifact to run on its target platform. This exemplifies **build once + test same candidate**, unlike each matrix job compiling its own copy and calling all of them release candidates.

## 28. Release Does Not Equal Deployment

**Release** publishes a versioned artifact consumable per policy. **Deployment** places a specific artifact into an execution environment.

A system might:

- Publish `1.0.0` to a Maven/OCI registry.
- Deploy that digest to staging.
- Test staging and approve.
- Promote **that exact digest** to production.
- Roll back to the previous release's digest.

Deploy jobs should not rebuild code without verifying digests, especially if dependencies have dynamic/changing versions. For container images, deploying by immutable image digest is generally safer than relying on the mutable `latest` tag alone.

### "Published" Must Also Be Verified

Verify:

1. The registry received the right coordinates and version.
2. File bytes/digest match the tested candidate.
3. Signatures/attestations verify cleanly.
4. Consumer ACLs are correct.
5. Package metadata is complete.
6. Release notes/SBOM are attached per policy.
7. Artifacts can be downloaded by an actual consumer, not just CI admin.
8. Retention/immutability support rollback.

A publish command returning exit code 0 is necessary, yet for critical systems you should confirm the artifact is readable/verifiable at the destination.

## 29. CI Cache Security Differs from Artifact Access Security

### Cache

- Requires read/write separation; only trusted CI may push cache entries into shared namespaces.
- Never cache credentials or generated outputs containing secrets.
- Cache restores in untrusted PRs must never grant write access to release registries.
- Cache contents cannot be trusted blindly; task input modeling and trusted provenance remain critical.
- Never share a writable filesystem cache across isolated containers lacking proper locking/synchronization.

### CI Artifacts

- Anyone with read access to workflow artifacts can download uploaded files per platform permissions.
- Never upload entire workspace directories containing secrets, keystores, or private keys.
- In logs/test reports, filter tokens/personal data/sensitive payloads.
- Artifact name/run ID/digest should be used to avoid downloading the wrong build.
- Retention should align with data classification and audit needs.

### Release Storage

- Publisher permissions must be minimal; release only from protected refs/approvals.
- Never give untrusted PRs release tokens.
- Verify artifact signing/provenance at promotion/deploy time.
- Enforce version immutability; avoid silently overwriting `1.0.0` with new bytes.
- Maintain package revocation/withdrawal and incident response procedures.

Both caches and artifacts need security, yet their **threat models differ**: cache poisoning causes wrong reused outputs; artifact substitution/release tampering causes publishing/deploying the wrong binary.

## 30. Diagnosing Failures by Layer

| Symptom | Likely Failing Layer | How to Investigate |
| --- | --- | --- |
| CI slower despite unchanged source | Cache miss/eviction/network | Gradle task outcomes, CI cache summary, remote cache connectivity |
| `compileJava FROM-CACHE` yet no JAR | Packaging task didn't run/wrong path | Run `jar`/`build`, inspect `build/libs` |
| `upload-artifact` warns no files | Wrong CI artifact path/version | Use `if-no-files-found: error`; inspect output path |
| Artifact uploaded without checksum | Packaging manifest missed digest step | Hash the **final file**, upload checksum with JAR |
| Test job downloaded wrong build | Wrong artifact name/run selection | Use job `needs`, artifact ID/name, and digest |
| PR artifact expired | CI artifact retention | Rerun from source or fetch official release, do not pull from random cache |
| Cache miss causes pipeline failure | Build depends on data existing only in cache | Pin/configure repositories properly; cache must remain an optimization |
| Release 1.0.0 cannot be downloaded | Registry/permissions/retention | Check publication metadata and ACLs |
| Deployed digest differs from tested digest | Rebuild/tampering/misrouting | Block deploy; verify source/byte identity |
| JAR runs locally yet fails when downloaded | Missing runtime deps/manifest/corrupt artifact | Check application distribution and checksum |
| Test report disappears after workflow | Not uploaded or short retention | Upload reports separately with retention policy |
| `setup-gradle` and `setup-java cache: gradle` run together | Overlapping cache mechanisms | Choose a single Gradle User Home caching strategy |
| Remote cache contains malicious entry | Weak push policy/trust boundary | Lock down remote push, isolate namespaces, rebuild to verify |
| Matrix job artifact name conflict | Multiple uploads with same name | Unique names per matrix leg or aggregator job |
| Release file exists yet lacks provenance | Missing build/release metadata | Attestation, source SHA, audit trail, and signature policy |
| Changed version yet CI grabs old path | Hard-coded `1.0.0` in uploader | Sync version/pipeline contract, fail when missing |
| Need rollback yet release only kept 14 days | Wrong storage tier | Use registry/release retention appropriately |

### Safe Runbook Before "Clearing Cache"

1. Identify whether the failure is in **build**, **CI cache**, **CI artifact**, **registry**, or **deployment**.
2. Read task outcomes and artifact upload/download logs.
3. Inspect actual file paths and version/commit/digest.
4. If task cache is suspected wrong, compare with `--no-build-cache --rerun-tasks`.
5. If stale dependency metadata is suspected, use targeted `--refresh-dependencies`.
6. If the error is a missing artifact upload, **do not delete `~/.gradle`**; fix paths/task graph.
7. If missing from the release registry, check publication/permissions rather than treating cache as a backup.
8. Perform targeted cache cleanup only when there is real evidence of corruption/eviction policy involvement.

## 31. Decision Table for Pipeline Designers

| Question | Decision |
| --- | --- |
| Can the file be lost and regenerated from declared inputs? | Can go into **cache**, while still needing security/retention/quotas. |
| Must the next job use **the exact build created in the previous job**? | Use **CI artifacts** and verify identity/digest. |
| Do reviewers need to download logs/reports for a few weeks? | Upload workflow artifacts with appropriate retention. |
| Must the product be deployed/rolled back months later? | Use **versioned release/registry storage**, not workflow artifacts alone. |
| Only want faster compilation? | Gradle task output cache/CI dependency cache. |
| Only want to avoid downloading Maven modules? | Dependency cache; do not upload product JARs as a substitute. |
| Want to share task outputs between CI and developers? | Remote Gradle build cache with read/push ACLs. |
| Want to prove "the exact tested binary" was deployed? | Promote artifact by immutable digest; verify attestations/signatures. |
| Want to keep the JAR on CI after `clean`? | Upload before workspace cleanup, or let the artifact service store it. |
| Want to shrink artifact size? | Upload an allowlist, separate reports/binaries, set sensible retention; never mix in cache. |

A very effective test question: **"If the cache server were wiped right now, could I still retrieve every version currently supported in production?"** If not, release/artifact storage is missing its responsibilities.

## 32. Self-Check Exercises with Answers

**Q1.** Why does `compileJava FROM-CACHE` not mean the JAR has been released?

**Answer:** `FROM-CACHE` only shows task outputs were reused; releasing requires the final artifact file, quality gates, and uploading/publishing to the appropriate store.

**Q2.** Should a cache miss fail CI?

**Answer:** No, if sources/dependencies/toolchains are available and cache genuinely serves as acceleration. The build may be slower yet still succeed.

**Q3.** How does a workflow artifact differ from a Maven repository?

**Answer:** A workflow artifact is bound to a CI run and retention, whereas a Maven repository serves artifacts/metadata by versioned package coordinates to consumers.

**Q4.** Does `./gradlew clean` delete the remote build cache?

**Answer:** No. It deletes configured build outputs; local/remote caches have separate lifecycles.

**Q5.** Can the exact same JAR bytes live in `build/libs`, CI artifacts, and a registry?

**Answer:** Yes, those are three storage locations with different purposes and retention policies.

**Q6.** Why should `~/.gradle/caches` not be uploaded as a release?

**Answer:** It is internal Gradle data keyed by cache keys/retention, lacking artifact/package identity or an appropriate release contract.

**Q7.** In the lab, what does `Main.main` print?

**Answer:**

```text
CI artifact ready
```

**Q8.** What does `VerifyApp.main` print when passing?

**Answer:**

```text
SMOKE_OK
```

**Q9.** Why does `build` in the lab have a verify gate even without JUnit?

**Answer:** `check` is configured with `dependsOn verifyApp`; `verifyApp` is a `JavaExec` smoke task executing `VerifyApp`.

**Q10.** What is the main JAR output file of the lab?

**Answer:** `build/libs/ci-artifacts-lab-1.0.0.jar` per the configured root project name/version and `Jar` conventions.

**Q11.** What is the application ZIP named in the lab?

**Answer:** `build/distributions/ci-artifacts-lab-1.0.0.zip`.

**Q12.** Can a JAR of an app with external dependencies always run via `java -jar`?

**Answer:** No. A proper classpath, distribution, or fat JAR is needed, because a `Main-Class` manifest does not bundle dependencies automatically.

**Q13.** How does `actions/upload-artifact`'s role differ from `gradle/actions/setup-gradle`?

**Answer:** The uploader retains run output files for download/handoff; `setup-gradle` supports caching Gradle User Home for speed.

**Q14.** In the lab's GitHub workflow, does the second job re-run the Gradle build?

**Answer:** No. It downloads `candidate-jar`, verifies the checksum, and runs the exact uploaded JAR.

**Q15.** Does `retention-days: 14` set the retention of the Gradle local build cache?

**Answer:** No. It applies to the workflow artifact of `upload-artifact`.

**Q16.** Can GitLab `cache:paths` and `artifacts:paths` appear together?

**Answer:** Yes. They serve two different purposes with distinct lifecycles/semantics.

**Q17.** What does `cache:key:files` do on GitLab?

**Answer:** Derives the cache key from the contents of selected files; avoids reusing an overly broad cache namespace, without turning caches into artifacts.

**Q18.** Does a JAR's SHA-256 replace a trusted signature?

**Answer:** No. A digest verifies byte identity; signatures/attestations add verifiable provenance and trust.

**Q19.** Why does `build once, promote the same bytes` matter?

**Answer:** Prevents deploy-job rebuilds from producing a binary different from what QA tested; promoting by artifact digest supports traceability.

**Q20.** Is a CI artifact retained for 14 days enough for a rollback six months later?

**Answer:** Not guaranteed. You need a versioned registry/release artifact with appropriate retention.

**Q21.** Should cache entry eviction cause a released version to be lost?

**Answer:** Never, provided real releases are stored in dedicated registry/release storage.

**Q22.** Should remote cache push be enabled for untrusted fork PRs?

**Answer:** Not by default. Use read-only or isolated namespaces to reduce cache poisoning.

**Q23.** Why is `if-no-files-found: error` useful?

**Answer:** Fails the job explicitly when the CI artifact path contains no files, instead of reporting success despite a missing deliverable.

**Q24.** Is the same artifact name across two workflow runs enough to identify bytes?

**Answer:** No. You must specify the run/artifact ID, and better yet the digest/version/provenance.

**Q25.** What do `reproducibleFileOrder` and `preserveFileTimestamps` help with?

**Answer:** Reduce nondeterminism in archive entry ordering and timestamps, though they do not guarantee identical build bytes by themselves.

**Q26.** Why not upload all of `build/**`?

**Answer:** Easily sweeps in temp files, generated intermediates, sensitive data, and non-contract files; upload an allowlist instead.

**Q27.** Should a release record both the source SHA and the artifact digest?

**Answer:** Yes, because the source SHA states which commit, while the artifact digest states which binary bytes. Neither replaces the other.

**Q28.** When Gradle build cache hits 100% yet artifact upload fails, does the pipeline succeed?

**Answer:** No, if artifact upload is a required deliverable. Cache success does not compensate for artifact failure.

**Q29.** Is Maven `publish` equivalent to GitHub `upload-artifact`?

**Answer:** No. Maven publishing creates versioned module coordinates/metadata in a repository; workflow artifacts are tied to a run.

**Q30.** Short rule of thumb for choosing where to store outputs?

**Answer:** **Use caches for speed; CI artifacts to pass along and verify a run; registry/release stores to distribute traceable, versioned binaries.**

## 33. Official References

- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task cache key, `FROM-CACHE`, local/remote caches, correctness of declared inputs/outputs, and limits of cacheable tasks.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): fingerprinting, repeatable outputs, and cache hits.
- [Gradle — Build Cache Use Cases](https://docs.gradle.org/current/userguide/build_cache_use_cases.html): shared caches across developers/CI and trust policies when pushing to remote cache.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): Gradle User Home, cache directories, and project-local state.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): differences from task output cache.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `jar`/`distZip`, application distribution, and startup scripts.
- [Gradle — Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html): reproducible file order and timestamps.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning Gradle distribution locally and in CI.
- [GitHub Docs — Dependency Caching vs Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): two non-interchangeable features.
- [GitHub Docs — Workflow Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts): upload/download, artifacts of a workflow run.
- [GitHub — Gradle Setup Action](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md): Gradle User Home caching, cache providers, and avoiding overlapping caches.
- [GitHub — upload-artifact](https://github.com/actions/upload-artifact): upload behavior, `if-no-files-found`, `retention-days`, and version immutability.
- [GitHub — download-artifact](https://github.com/actions/download-artifact): downloading artifacts by name/ID and workflow.
- [GitHub Docs — Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): provenance, signing/verification, and plan eligibility.
- [GitLab Docs — Caching in CI/CD](https://docs.gitlab.com/ci/caching/): caching for dependencies and acceleration, distinct from job artifacts.
- [GitLab Docs — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): `artifacts:paths`, `expire_in`, downstream jobs, and registries for releases.

**Conclusion:** Gradle build cache, dependency cache, and CI caching are **disposable acceleration mechanisms**; they are not release storage. `build/libs/*.jar` and `build/distributions/*.zip` are the actual build outputs; for downstream QA to consume the exact right ones, **upload CI artifacts with explicit name/run/retention and verify files/digests**. For long-term distribution, **promote the exact tested bytes into a registry/release store** with version/digest, permissions, provenance, and retention policy. A sound pipeline always tolerates a **cache miss**, yet **must never accept missing mandatory artifacts**.