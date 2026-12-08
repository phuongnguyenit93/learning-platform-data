# Inputs to Pin to Explain a Build Result

When a build succeeds on a developer's machine but fails on CI, or two builds from the same commit produce different artifacts, the first question is usually: **which inputs contributed to this result?** Source code is only part of the answer. The outcome also depends on the build tool, JDK, compiler options, plugins, dependencies, repository metadata, environment variables, operating system, external data, and how tasks are executed.

To explain and reproduce a build result, you must identify the influential inputs, pin their versions or values where appropriate, and record enough information for traceability. Not every detail of a machine needs to be identical; you must distinguish factors that can alter the result from those that only affect speed or log formatting. The goal is to know which source, tools, dependencies, configuration, and environment produced the artifact.

## 1. Build Results Depend on Many Inputs

A build can be viewed as a function taking multiple inputs and producing one or more outputs:

```mermaid
flowchart TD
    A["Source revision and working tree"] --> H["Build process"]
    B["Build tool, plugins, and compiler"] --> H
    C["Dependencies and repository metadata"] --> H
    D["Build scripts and compiler options"] --> H
    E["Environment and system properties"] --> H
    F["OS, architecture, locale, and filesystem"] --> H
    G["External services, generated inputs, and time"] --> H
    H --> I["Build result"]
    I --> J["JAR / WAR / image / package"]
    I --> K["Test and analysis reports"]
    I --> L["Logs and provenance metadata"]
```

If one input changes, the result can change. For example, the same source with a different JDK can produce different bytecode; the same build script with a dynamic dependency resolved to a new version can change the classpath; the same dependencies with different environment variables can cause the application to package different endpoints.

### 1.1. Two Types of Results to Distinguish

When referring to a "build result", we may mean two things:

- **Execution result:** whether the build succeeded or failed, which tasks ran, which tests passed/failed, which warnings appeared, and runtime duration.
- **Product content:** bytecode, resources, JAR/WAR, container image, reports, or checksums produced.

An environment change can cause a build to fail before producing an artifact. Conversely, a build can succeed while producing a byte-for-byte different archive due to timestamps, entry order, or packaging metadata. When investigating, clarify whether you need to reproduce the pass/fail status, runtime logic, or exact artifact bytes.

### 1.2. Reproducible Build vs. Repeatable Build

Terminology sometimes varies across organizations, but we can distinguish them pragmatically:

- **Repeatable:** the same environment or process can be re-run and yield equivalent results.
- **Reproducible:** another party can use the same defined inputs to recreate the result, ideally producing a byte-for-byte identical artifact.

A build succeeding again on the same machine does not prove it is reproducible. That machine might be relying on cache, uncommitted files, a locally installed JDK, or environment variables not recorded in the repository. To improve reproducibility, eliminate implicit dependencies and record the required inputs.

## 2. Pinning Source Revision and Working Tree State

The source revision is the foundational input. Information to record includes:

- Full Git commit SHA.
- Relevant branch and tag, if any.
- Working tree state at build time.
- Uncommitted changes, untracked files, or additional patches applied.
- Submodule commits and Git LFS objects if used by the repository.
- Exact source archive or snapshot fed into the build.

### 2.1. A Commit SHA Is Not Always Enough

A commit SHA identifies committed content in the Git tree. However, if a build runs on a working tree with uncommitted changes, the artifact may contain code not present in that commit. Untracked files read by a script or leftover generated sources from a previous run can also affect the outcome.

Before building for release, verify the working tree is clean or record additional patches. Useful commands:

```bash
git rev-parse HEAD
git status --short
git diff --binary
git submodule status --recursive
```

`git status --short` shows modified, staged, or untracked files. `git diff --binary` saves a patch of uncommitted changes when reproduction is needed. For staged changes, also check `git diff --cached`.

### 2.2. Submodules and Git LFS

If the repository uses Git submodules, the parent commit only records the referenced commit; the exact submodule commit must be checked out. `git submodule update --init --recursive` is commonly used in pipelines to fetch the recorded state.

With Git LFS, the Git tree may contain pointer files while the actual content is downloaded from LFS storage. The build must fetch the correct LFS objects. A checkout missing LFS objects can cause the build to fail or accidentally process pointer files as real data.

### 2.3. Generated Source and Pre-Build Generated Files

Source generated from OpenAPI, Protocol Buffers, schemas, templates, or annotation processors is also an input/output of the process. Record:

- Source schema/specification file and its version.
- Generator/tool version.
- Generator options and templates.
- How output is added to source sets or compiler inputs.
- Whether generated files are committed or regenerated on every build.

Do not let the build depend on stale generated source left on the machine. If output is generated automatically, tasks must declare inputs/outputs so the build can determine when to re-run.

## 3. Pinning the Build Tool and Wrapper

Gradle or Maven orchestrates tasks/phases, resolves dependencies, and invokes compilers/plugins. The build tool version can change configuration behavior, resolution, task execution, or packaging.

### 3.1. Gradle Wrapper

Commit the Wrapper files and use the Wrapper instead of relying on a globally installed Gradle:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

In `gradle-wrapper.properties`, pin the distribution URL:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
```

When distribution verification is needed, declare `distributionSha256Sum` with the official checksum of that exact Gradle package. This detects distribution files that do not match expected contents.

Run:

```bash
./gradlew --version
./gradlew clean build
```

`--version` shows the Gradle version and the running JVM. Record both, because the Wrapper pins Gradle while the JDK launching Gradle remains a separate input.

### 3.2. Maven Wrapper

For Maven, commit `mvnw`, `mvnw.cmd`, and the `.mvn/wrapper/` directory containing the Wrapper configuration. Use:

```bash
./mvnw --version
./mvnw clean verify
```

Do not use global `mvn` as the standard command if the repository provides the Maven Wrapper. `mvn -version` or `./mvnw --version` reports the Maven version and the Java runtime Maven is using.

### 3.3. Plugins and Build Extensions Must Also Be Pinning-Controlled

The Wrapper only pins the Gradle/Maven version. Plugins and extensions can alter build results and must be managed separately:

- Gradle plugin versions in `plugins {}` or plugin management/convention plugins.
- Plugin markers and plugin artifact repositories.
- Maven build plugin versions in `<build><plugins>` or `pluginManagement`.
- Build extensions, compiler plugins, test plugins, packaging plugins, and code-generation plugins.
- Dependencies of the plugins or build logic themselves.

A POM without pinned plugin versions can pick up different plugins over time or depending on Maven configuration; Gradle plugin versions should not change unexpectedly. Manage plugin versions centrally and review upgrades as intentional build changes.

## 4. Pinning the JDK, Compiler, and Java Release

Java version can refer to several distinct things:

1. The JDK used to run Gradle/Maven.
2. The JDK toolchain selected for compile/test or other Java tasks.
3. The Java release targeted by the source code.
4. The Java runtime used to run the artifact in the target environment.

These values can differ. For example, Gradle runs on JDK 21, the compiler toolchain is JDK 21, while the source/bytecode/API target is Java 17.

### 4.1. Gradle Toolchain and Release

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}
```

The toolchain pins the required compiler JDK; `options.release` controls the target language, bytecode, and Java APIs. When reproducing a build, record both JDK vendor/version and release level.

### 4.2. Maven Compiler Release

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Maven can use Maven Toolchains to select a compiler JDK distinct from the JDK running Maven. If not using toolchains, record the actual `JAVA_HOME`/JDK in the runner and configure `release` explicitly.

### 4.3. Recording the Java Environment

Commands:

```bash
java -version
javac -version
./gradlew --version
# Or:
./mvnw --version
```

In CI, logging these versions at the start of the job helps explain differences when the compiler or plugins behave differently. Do not store only `java.version`; vendor, patch version, and toolchain can also matter.

## 5. Pinning the Dependency Graph

A dependency graph includes direct dependencies, transitive dependencies, constraints, variants, classifiers, and repository metadata. Recording only the direct dependency list is not enough to determine the exact final classpath.

### 5.1. Avoiding Dynamic Versions in Release Builds

Declarations such as `1.+`, `latest.release`, version ranges, or mutable snapshots allow resolution results to change over time. If a repository publishes a new version, the next build may fetch a different artifact even when source has not changed.

Prefer explicit versions for release builds. If dynamic versions are needed during development, control TTLs, record the actually resolved versions, and do not use unlocked results as inputs for critical releases.

### 5.2. Gradle Dependency Locking

Gradle dependency locking records the resolved versions for configurations with locking enabled. Example:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then generate or update the lock state:

```bash
./gradlew build --write-locks
```

Lockfiles ensure subsequent builds use the same locked versions. When upgrading dependencies, review lock state changes alongside source/tests. Locking does not by itself lock artifact content if a repository replaces a file at the same coordinates; combine it with dependency verification to verify checksums/signatures.

### 5.3. Gradle Dependency Verification

Gradle supports dependency verification via a metadata file, typically `gradle/verification-metadata.xml`. This file can contain checksums or signature information for dependencies/plugins to verify.

Example for initial metadata generation:

```bash
./gradlew --write-verification-metadata sha256 help
```

The command above illustrates generating checksum metadata for artifacts resolved during the run. Review the generated file and commit it; do not blindly accept new checksums if there are signs an artifact was tampered with.

Locking answers "which version was selected"; verification answers "does the artifact content match the trusted checksum/signature". The two mechanisms complement each other.

### 5.4. Maven Dependency Version Management

Maven does not have a built-in dependency locking mechanism like Gradle. To keep the dependency graph stable, you can:

- Declare explicit versions for direct dependencies.
- Use a parent POM and `dependencyManagement`.
- Import a version-managed BOM.
- Avoid snapshots/dynamic ranges in release builds.
- Use Maven Enforcer to check convergence and version rules.
- Save the dependency tree/effective POM or SBOM of the release build.

Example managing versions with a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>5.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The BOM must have an immutable, tested version. During release builds, saving the dependency tree for the exact configuration/scope helps explain which transitive artifacts were actually selected.

### 5.5. Recording Repositories and Metadata

Dependency versions can be identical while artifacts come from different repositories. Record the repository/mirror used, metadata source, and checksums of key artifacts. Repository managers can cache snapshots or metadata; builds need clear update/TTL policies and must not rely on an unrecorded cache state.

## 6. Pinning Build Configuration and Compiler Options

Build scripts are also source code and must live in the same revision as the application. The following changes can alter results:

- Gradle `build.gradle`, `build.gradle.kts`, `settings.gradle`, convention plugins, and `gradle.properties`.
- Maven `pom.xml`, parent POMs, profiles, `.mvn/maven.config`, `.mvn/jvm.config`, and relevant `settings.xml`.
- Compiler flags such as `--release`, `-encoding`, `-parameters`, `-g`, `-Xlint`, and `-Werror`.
- Annotation processors, generator options, test frameworks, and test runners.
- Resource filtering, archive manifests, file permissions, and packaging rules.
- Task inputs/outputs, environment variables, and system properties.

### 6.1. Do Not Keep Critical Configuration Only in the IDE

If the IDE sets a specific language level or compiler option that the build script does not declare, local builds can differ from CI. Configuration that affects artifacts or verification results should be expressed in shared build logic. The IDE should only enhance developer experience and stay synchronized with that configuration.

### 6.2. Profiles and Project Properties

Maven profiles and Gradle project properties can enable different configuration branches. Record the profiles/properties passed:

```bash
./mvnw -Pproduction-like verify
./gradlew -PbuildProfile=ci build
```

Profile/property names in the examples are illustrative. A useful build report records the names of influential profiles/flags without exposing secret values.

### 6.3. Custom Tasks Must Declare Inputs and Outputs

Gradle incremental builds and the build cache rely on declared task inputs/outputs. If a task reads a file, environment variable, or external data without declaring it, Gradle may treat the task as up-to-date even when inputs changed. The cached result is then unreliable.

Custom tasks should declare input files, properties, relevant environment inputs, and outputs. For reusable task types, use annotations such as `@Input`, `@InputFile`, `@InputDirectory`, `@OutputFile`, and `@OutputDirectory` appropriately. Do not declare fake outputs or omit inputs just to increase cache hits.

## 7. Pinning Environment Variables and System Properties

Environment variables and JVM system properties often affect build or application configuration.

Examples:

```bash
APP_PROFILE=staging ./gradlew build
./gradlew -Duser.timezone=UTC test
```

On PowerShell:

```powershell
$env:APP_PROFILE = 'staging'
.\gradlew.bat build
```

Variables to identify may include:

- Application/build profile.
- Endpoint or repository mirror.
- Feature flags affecting resources/packaging.
- Locale, timezone, and encoding.
- Paths to SDKs, native tools, or generators.
- Proxy configuration and certificate stores.
- Flags enabling/disabling tests, integration, or packaging.

### 7.1. Secrets Must Be Managed Without Exposure

Credentials can determine whether a build can access a repository or service. When explaining results, record the credential identity/permissions or the secret name used and rotation/version context if relevant, but never log tokens, passwords, or private keys in public logs or provenance.

If a secret is used to sign an artifact or decrypt content, the secret value can affect the output. In that case, record the key identifier, certificate fingerprint, or signing service identity—never store private keys in build reports.

### 7.2. Working Directory and Relative Paths

Relative paths are resolved according to shell, Gradle/Maven, or application rules. The same command run from two different directories may read different config files. Record the working directory or specify the project root explicitly when running builds in a monorepo.

For the Java runtime, `user.dir` typically reflects the JVM's working directory. For Gradle, project directory/root directory and shell CWD are distinct concepts. For Maven, the selected POM determines the project base directory. Do not assume all relative paths resolve from the repository root.

## 8. Pinning Operating System, Architecture, and Execution Environment

Not every build needs the exact same OS. However, if the result depends on OS or CPU architecture, record it and optionally pin the environment using container/runner images.

Commonly relevant factors:

- OS and version/kernel.
- CPU architecture, such as x86_64 or ARM64.
- JDK vendor/version and native libraries.
- Filesystem case sensitivity, symbolic links, and permissions.
- Line endings (`LF`/`CRLF`).
- Locale, timezone, and default charset.
- Shell and versions of system tools.
- Native compilers, Docker/BuildKit, or external SDKs.

### 8.1. Container Images Should Use Digests When Pinning Content

A tag like `eclipse-temurin:21` can be updated over time. If a build environment with fixed content is needed, use an image digest:

```text
eclipse-temurin:21-jdk@sha256:<image-digest>
```

Digests must come from a trusted registry and be updated intentionally. Pinning a digest identifies the exact image, though it does not automatically pin network inputs, mounted files, host kernel, or secrets.

### 8.2. GitHub Actions and CI Actions

Workflows may reference actions by a tag such as `@v4`. Tags can move according to maintainer policy. For pipelines with strict supply-chain requirements, pin actions by full commit SHA and update periodically under a review process.

Similarly, runner labels such as `ubuntu-latest` can shift to a newer Ubuntu release. If the OS image affects results, use a controlled runner/container image and log the actual version.

### 8.3. Filesystem and Filenames

A build may work on a case-insensitive filesystem but fail on Linux because an import or path does not match exact casing. Executable permissions, symbolic links, path length, and line endings can also affect scripts. Check these factors when local and CI run different OSes.

## 9. Pinning Time, Randomness, and External Data

Builds can read data that is not stored in Git:

- API schemas downloaded from a server.
- Database schemas or test data.
- Dependencies published while the build is running.
- Current time, random seeds, or generated UUIDs.
- HTTP responses, remote configs, or feature flags.
- Native tools, package managers, or container base images.

These inputs must be versioned, snapshotted, or recorded if they affect results.

### 9.1. Timestamps and Build Metadata

Many tools write file creation times into JARs/ZIPs, manifests, or generated sources. Two builds at different times can produce archives with different checksums even when class files are identical.

Maven supports the `project.build.outputTimestamp` property so supporting packaging plugins can produce archives with stable timestamps:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

The value in the example is illustrative. In practice, you can use a timestamp derived from the source revision or release rules. Verify that the packaging plugins in use support this property.

Gradle archive tasks provide options such as `preserveFileTimestamps` and `reproducibleFileOrder` to make archives more stable:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

These options help normalize timestamps and entry order in archives. They do not guarantee the entire build is reproducible if bytecode, resources, manifests, or plugins still embed time-varying data.

### 9.2. Randomness and Tests

Tests using random data, UUIDs, or non-deterministic collection order can pass/fail inconsistently. If randomness is required, log the seed and allow re-running with that seed. If a test depends on the current time, consider injecting a `Clock` so the test controls time.

Do not change the entire runner system time if only a single test needs simulated time. Controlling the clock at the application/test level makes results clearer.

### 9.3. External Services and Test Data

Integration tests may depend on databases, message brokers, APIs, or containers. To reproduce results, record:

- Image/service versions and digests where possible.
- Schema/migration versions.
- Datasets or fixtures loaded.
- Network, port, and timeout configurations.
- Mocked responses or external API versions.
- How state is reset before and after tests.

Tests calling a public API whose data changes over time cannot be reproduced from a source commit alone. Use fixtures, mock servers, or versioned snapshots when the goal is verifying stable logic.

## 10. Dependency Repositories, Cache, and Artifact Sources

To explain a classpath, you must know not only versions but also the artifact sources and metadata used.

### 10.1. Releases and Snapshots

Release artifacts should be immutable: one coordinate/version should represent one content payload. Snapshots or changing modules can alter content over time and thus require metadata/TTLs. If a build depends on a snapshot, record the timestamp/build number or checksum of the artifact actually resolved.

### 10.2. Cache Can Hide Unpinned Inputs

A machine with cached dependencies can build successfully even if a repository no longer serves the artifact. A fresh machine or empty CI cache will fail. Therefore, test builds from clean environments periodically and do not treat local cache as an official artifact source.

Gradle `--refresh-dependencies` and Maven `-U` request re-checking dependency state according to each tool's mechanism. They do not fix wrong versions, unpublished artifacts, or denied permissions.

### 10.3. Recording Checksums and Provenance

Checksums like SHA-256 confirm artifact content. Gradle dependency verification can check checksums/signatures. With Maven, checksums/SBOMs can be collected and appropriate verification tools used in the pipeline.

A build manifest can record:

- Dependency coordinates.
- Resolved version.
- Repository URL or repository ID.
- SHA-256 of the artifact file.
- Metadata/variant if needed.

This helps distinguish cases where the same coordinates had their file replaced in a repository in violation of policy.

## 11. Build Cache Does Not Equal a Reproducible Build

Build cache and incremental builds optimize time by reusing outputs when inputs are evaluated as unchanged. They are useful, but they do not replace pinning inputs.

### 11.1. Gradle Up-to-Date Checking

Gradle compares a task's inputs/outputs with the previous run. If a task is considered up-to-date, Gradle may skip its action. If the task reads an environment variable or file without declaring it as an input, changes to it may go undetected.

### 11.2. Gradle Build Cache

The build cache can restore task outputs from a local or remote cache. For caching to be safe, tasks must declare accurate inputs/outputs and behave deterministically. Tasks depending on time, randomness, network responses, or undeclared machine state risk receiving stale outputs.

### 11.3. Configuration Cache

The Gradle configuration cache stores build configuration results to reduce configuration time on subsequent runs. It does not lock dependency versions or guarantee identical artifacts. Configuration cache and build cache serve different purposes; enabling caching should not be taken as proof of a reproducible build.

### 11.4. Clean Build Is a Check, Not a Full Reproducibility Policy

`clean` deletes project outputs before building. It is useful for catching leftover stale outputs, but it does not clear all dependency caches, nor does it pin the JDK, plugins, repository metadata, or external services. A clean build can still yield different results if external inputs change.

## 12. How to Collect Information to Explain a Build

A build report should contain enough information for someone else to identify inputs without guessing from the runner's machine.

### 12.1. Source and Build Configuration

Record:

- Repository URL/identity and commit SHA.
- Branch/tag and working tree status.
- Submodule/LFS state if applicable.
- Build root/module path selected.
- Build script revision and enabled profiles/properties.
- Exact build command.

### 12.2. Toolchain

Record:

- Gradle/Maven Wrapper version.
- JDK vendor, version, and runtime running the build tool.
- Actual compiler/toolchain JDK.
- Java release/source/target.
- OS, version, architecture, and container image digest if applicable.
- Versions of key plugins, compilers, annotation processors, and generators.

### 12.3. Dependencies

Record:

- Resolved dependency graph for key configurations/scopes.
- Lockfiles or effective POM/BOM.
- Repository/mirror IDs and metadata policy.
- Checksums/signatures of key artifacts or SBOM.
- Snapshot timestamps or actual dynamic versions if still used.

### 12.4. Environment and External Inputs

Record:

- Profile names and influential environment variables, without secret values.
- Relevant system properties and JVM arguments.
- Working directory.
- Locale, timezone, encoding.
- External services, image digests, schema/data fixtures, and versions.
- Random seeds or build timestamps if they affect output.

### 12.5. Output and Provenance

Record:

- Build status and finishing task/phase.
- Test/static analysis reports.
- Artifact coordinates, filename, size, and SHA-256.
- Build start/end times.
- CI run ID or build number.
- Identity or service account that created the artifact.
- Relationship between the artifact and source commit.

## 13. Example Manifest Describing Build Inputs

A simple manifest can be stored alongside the artifact or in a build metadata system. Illustrative JSON example:

```json
{
  "source": {
    "repository": "https://example.com/org/shop-platform.git",
    "commit": "<full-commit-sha>",
    "workingTreeClean": true
  },
  "build": {
    "tool": "Gradle",
    "wrapperVersion": "8.10.2",
    "command": "./gradlew clean build",
    "javaRelease": 17
  },
  "runtime": {
    "jdkVendor": "Eclipse Temurin",
    "jdkVersion": "21",
    "os": "Linux",
    "architecture": "x86_64"
  },
  "dependencies": {
    "lockState": "gradle.lockfile",
    "verificationMetadata": "gradle/verification-metadata.xml"
  },
  "artifact": {
    "file": "shop-app-1.0.0.jar",
    "sha256": "<sha256-of-artifact>"
  }
}
```

Values in angle brackets are placeholders. Actual manifests should be generated automatically by the build/CI, not typed manually. Do not put secrets, tokens, private keys, or sensitive data into public manifests. If credential traceability is needed, record an identity or safe reference to a secret manager.

## 14. Process for Reproducing a Build Result

When you need to explain an old artifact or reproduce a CI failure, follow this sequence:

1. Obtain the commit SHA and determine whether the working tree had additional changes.
2. Check out the exact commit and fetch corresponding submodule/LFS objects.
3. Select the exact Gradle/Maven Wrapper from the repository.
4. Install/select the JDK and toolchain matching vendor/version/release.
5. Restore build scripts, profiles, project properties, and compiler options.
6. Resolve dependencies from the exact repository/mirror; use lockfiles/verification metadata if available.
7. Provide required environment variables and services securely.
8. Run the exact command, build root, module path, and working directory.
9. Save logs, test/analysis reports, and the dependency graph.
10. Compute the artifact checksum and compare it against the artifact being reproduced.

If results differ, compare each layer of inputs. Do not change the JDK, dependencies, plugins, and profiles simultaneously, as it will be difficult to identify which factor caused the difference.

## 15. Reproducible Artifacts and Checksum Verification

Two artifacts with the same name do not necessarily have the same content. Checksums identify the exact file:

```bash
sha256sum build/libs/shop-app-1.0.0.jar
```

On PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'build/libs/shop-app-1.0.0.jar'
```

If two builds produce identical checksums, the two files are identical under SHA-256 with extremely low collision probability. If checksums differ, compare archive contents, entry timestamps, manifests, class files, and resources to find the divergence.

### 15.1. Inspecting JAR Contents

```bash
jar tf build/libs/shop-app-1.0.0.jar
```

You can extract both archives and compare files after ignoring metadata known to vary. However, if the goal is byte-for-byte reproducibility, do not ignore timestamp or manifest differences; configure the build to produce stable output from the start.

### 15.2. SBOM and Provenance

A Software Bill of Materials (SBOM) lists the software components in a product, typically dependencies and versions. An SBOM shows which libraries an artifact contains and aids vulnerability analysis.

Provenance describes which source, process/tools, and environment produced an artifact. Good provenance links an artifact digest to a source revision, build definition, and the build system's identity. An SBOM answers "what components are inside"; provenance answers "how was this product created". Both types of metadata complement each other.

## 16. Example Setup for a Build with Controlled Inputs

Suppose a Gradle project wants to control its main inputs:

- Gradle Wrapper pins a specific version and has a distribution checksum.
- Java toolchain pins the compiler JDK.
- Java release and encoding are declared.
- Plugin versions are pinned.
- Dependency locking and verification metadata are committed.
- CI runs from a clean commit in a defined container image.
- Artifact checksums and build provenance are stored.

Part of the build script might look like:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencyLocking {
    lockAllConfigurations()
}
```

This is only part of the configuration. You still need to pin plugin versions where plugins are applied, enable dependency verification, configure repositories, and control custom tasks and external inputs. In CI, use the Wrapper, select JDK 21, check out the exact commit, and run the agreed build command.

With Maven, part of the configuration might be:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Combine this with the Maven Wrapper, pinned plugin versions, a managed parent/BOM, and explicit dependency versions. `outputTimestamp` only applies to supporting packaging plugins; the timestamp should be derived from project rules rather than an arbitrary value.

## 17. Inputs That Do Not Necessarily Need to Be Pinned

Not everything needs to be locked down absolutely. Some differences only affect performance or observability without altering the artifact or pass/fail outcome.

Examples that may not affect artifact content when properly configured:

- Worker count/parallelism, if tasks are independent and free of race conditions.
- Log level (`--info`, `--debug`) if it only changes printed verbosity.
- Cache directory, if the cache is valid and does not become an implicit data source.
- Execution time, if timestamps are not embedded in the output.
- JDK installation location, if toolchain version/vendor is selected and paths are not embedded in the artifact.

However, verify assumptions. Parallel execution can expose race conditions; caching can hide undeclared inputs; debug logs can expose sensitive information. When investigating an anomalous build, record these factors as well to rule out causes.

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| Having the commit SHA is enough to reproduce a build | You also need working tree state, submodules/LFS, toolchain, dependencies, and relevant environment |
| Using a Wrapper makes the build reproducible | The Wrapper pins the build tool, but JDK, plugins, dependencies, and external inputs can still change |
| Fixed dependency versions mean immutable artifacts | Repositories can allow overwrites; checksums/verification and release policies are needed |
| A lockfile guarantees every byte of the artifact is identical | Lockfiles primarily pin resolved versions; compiler, timestamps, environment, and plugins still affect output |
| Build cache automatically makes builds more reliable | Cache is only safe when inputs/outputs are declared properly |
| `clean build` removes all stale state | `clean` removes project outputs, not all caches or external state |
| Same major JDK is enough | Vendor, patch, toolchain, compiler options, and runtime targets can differ |
| Same source and dependencies guarantee identical archives | Timestamps, archive order, manifests, and generated metadata can differ |
| SBOM proves which commit created the artifact | SBOM lists components; provenance links the artifact to its source and creation process |
| All secrets must be logged in the report to reproduce | Only record identities/references and how secrets are supplied; never log sensitive values |

## 19. Input Checklist for a Traceable Build

When you need to explain why a build produced a specific result, collect these groups of information:

| Group | Information to Record |
|---|---|
| Source | Repository, commit SHA, working tree status, submodules/LFS, generated source |
| Build tool | Wrapper version, distribution checksum, build command, build root |
| Java toolchain | JDK vendor/version, compiler/toolchain, Java release, runtime baseline |
| Build logic | Build scripts, plugin/extension versions, compiler flags, profiles/properties |
| Dependencies | Dependency graph, lockfile/BOM, repository/mirror, checksums, snapshot/dynamic resolution |
| Environment | OS, architecture, container digest, environment variable names, system properties, working directory |
| Locale/data | Encoding, locale, timezone, random seeds, external fixture/schema/service versions |
| Execution | Tasks/phases, cache mode, parallelism if relevant, test/analysis results |
| Output | Artifact path, size, SHA-256, SBOM, provenance, CI run ID |

Not every project needs to store every field on every build. Choose the level of detail according to purpose: local development builds need less metadata than a production release artifact or a build supporting a security incident investigation.

A build result can only be fully explained when we know the source revision, build tool and plugins, JDK/compiler, dependency graph, configuration, environment, and external data involved. Wrappers, toolchains, lockfiles, dependency verification, stable timestamps, and provenance turn critical inputs into controllable, traceable information. When reproducing an artifact or investigating differences between local and CI, compare each layer of inputs and output checksums rather than looking only at source code or concluding that both machines "use Java 21".
