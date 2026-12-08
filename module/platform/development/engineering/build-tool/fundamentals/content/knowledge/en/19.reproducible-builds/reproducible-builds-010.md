# Balancing Reproducibility with Dependency Freshness

A Java project needs two seemingly opposing things. When re-running a build on another machine or weeks later, the team wants the exact same set of libraries and predictable results. Yet the team also needs to update libraries to receive security patches, bug fixes, and new improvements. If every dependency automatically moves to the latest version, builds can change even when source code has not. If everything stays locked too long, the project may keep using outdated or vulnerable versions.

This is the challenge of balancing **reproducibility** and **freshness**. The practical approach is separating version selection time from build execution time: within an accepted build, dependencies are pinned and verifiable; discovering new versions happens through an intentional, tested, and reviewed update workflow.

## 1. What Are Reproducibility and Freshness?

**Reproducibility** is the ability to re-run a build process with the same controlled inputs and obtain the same dependency graph, build behavior, and—under the stricter goal—byte-for-byte identical output artifacts.

**Freshness** is the ability to detect, evaluate, and adopt new versions of libraries, plugins, or build tools as they are released.

These two goals should be managed at two separate times:

```text
Time of discovering updates            Time of an accepted build
        |                                          |
        v                                          v
Check for new versions                     Use locked versions
        |                                          |
        v                                          v
Evaluate release notes, CVEs               Resolve exact dependency graph
        |                                          |
        v                                          v
Create dependency change                   Compile / test / package
        |                                          |
        v                                          v
Review and test                            Reproducible build
        |                                          |
        +----------> Update locks/policy <---------+
```

Routine builds should prioritize stable results. A separate update job can proactively check for new versions and open changes for the team to review.

## 2. Distinguishing Version Pinning, Version Alignment, and Dependency Locking

These three mechanisms are often used together but solve different problems.

| Mechanism | Purpose | Example |
|---|---|---|
| Version pinning | Specify an explicit version directly in a dependency declaration | `implementation 'org.example:library:2.4.1'` |
| Platform/BOM or constraints | Manage a group of compatible versions | Jackson BOM managing Jackson modules |
| Dependency locking | Record the actual resolved versions in configurations | Gradle `gradle.lockfile` |
| Dependency verification | Check downloaded artifacts match trusted checksums or signatures | Gradle `verification-metadata.xml` |

Pinning makes direct requirements explicit. Platforms/BOMs keep related libraries on a compatible version set. Locking records resolution outcomes, including transitive dependencies. Verification catches downloaded artifacts whose contents do not match approved payloads.

None of these should be viewed as a complete replacement for the others. A project can pin direct dependencies yet still receive different transitive versions when metadata changes. A lockfile can pin versions without proving downloaded JARs come from trustworthy contents. Checksums verify artifact payloads without deciding which versions are compatible.

## 3. Why Not Always Use the Latest Version?

Suppose a build script declares:

```groovy
dependencies {
    implementation 'com.example:payment-client:latest.release'
}
```

Today, the repository might resolve this dependency to `4.2.0`. Next week, the vendor releases `4.3.0`; the exact same build script can resolve to the new version without any change in the project's repository.

This can lead to:

- A build passing today and failing tomorrow.
- API changes breaking compilation.
- Runtime behavior changing even when the commit has not.
- Transitive dependencies upgrading alongside and causing conflicts.
- CI and developer machines resolving at different times.
- Difficulty identifying which artifact was used to build a release.

Flexible selectors like `1.+`, `latest.release`, or version ranges can be useful in an update-discovery workflow, but they make resolution depend on repository state and check timing. Do not let them freely choose dependencies in a release build without locking or equivalent controls.

## 4. Exact Versions and Version Ranges

### Exact Version

```groovy
dependencies {
    implementation 'com.example:payment-client:4.2.1'
}
```

This declaration requests a specific version. It is easy to read, easy to review, and does not automatically switch versions just because a repository gets a new release.

However, an exact version for a direct dependency does not necessarily fix the entire dependency graph. Transitive dependencies, platform-managed versions, plugins, and repository metadata still need attention.

### Dynamic Version

```groovy
dependencies {
    implementation 'com.example:payment-client:4.+'
}
```

Gradle may pick the latest matching version for `4.+` at resolution time. Results can change over time.

### Version Range

```groovy
dependencies {
    implementation 'com.example:payment-client:[4.1,5.0)'
}
```

A range expresses an acceptable version interval—here from `4.1` inclusive up to, excluding, `5.0`. Ranges still permit the build to pick different versions depending on repository state and resolution rules.

Version ranges are occasionally useful when authoring libraries or expressing compatibility bounds, while applications needing repeatable results should pin resolved versions via locking or equivalent policy.

### Do Not Assume Every Project Follows SemVer Strictly

Version numbers may look like `MAJOR.MINOR.PATCH`, yet not all publishers adhere to Semantic Versioning identically. Even when they do, a minor update can still alter behavior, runtime requirements, or transitive dependencies. Read release notes and test rather than relying solely on version numbers.

## 5. Snapshots and Release Artifacts

In the Maven ecosystem, the `SNAPSHOT` suffix denotes a development version rather than a fixed release:

```text
com.example:payment-client:4.3-SNAPSHOT
```

Repositories can update snapshot contents over time. Repository metadata can map the name `4.3-SNAPSHOT` to different snapshot artifacts with distinct timestamps/build numbers.

This means two resolutions of the same `4.3-SNAPSHOT` coordinates can receive different contents if the publisher deployed a new snapshot.

Release versions like `4.2.1` are typically treated as immutable under standard repository policies once published. Do not overwrite contents of a published release artifact. If a fix is needed, the publisher should release a new version.

### When to Use Snapshots?

Snapshots can fit when:

- Coordinating active development across modules or teams before a release is cut.
- Testing an upstream change prior to an official release.
- Running integration experiments in a development environment.

Snapshots are unsuitable as default dependencies for release builds because contents can change while the version string stays identical.

### Practical Rules

- Use release versions for release builds and builds needing reproducibility.
- Restrict snapshots to development branches or pipelines meant for testing.
- Record snapshot commit/build metadata if used in integration testing.
- Do not use snapshots as an uncontrolled foundation for production releases.

## 6. Gradle Cache and When New Versions Are Checked

Gradle caches downloaded metadata and artifacts to avoid hitting repositories on every build. For dynamic versions and changing modules, Gradle also caches check results for a time window.

Key terms:

- **Dynamic version:** a selector that can match multiple versions, e.g., `1.+`.
- **Changing module:** coordinates can stay identical while contents change, e.g., a Maven snapshot.
- **Dependency cache:** data Gradle has downloaded or resolved, used to speed up future builds.

By common default, Gradle caches dynamic version and changing module results for a duration (typically 24 hours). Therefore, even after a repository publishes a new version, Gradle does not necessarily re-check on the very next build.

### Refreshing Dependency Metadata

When you need to re-check repositories:

```bash
./gradlew build --refresh-dependencies
```

`--refresh-dependencies` tells Gradle to refresh dependency cache state and re-verify needed metadata/artifacts. Depending on checksums and cached content, Gradle may skip re-downloading JARs whose existing files still match; this flag does not mean re-downloading every dependency from scratch.

It is a diagnostic or intentional update tool and should not be added to every routine build command, as it increases network traffic and build duration.

### Configuring Cache Duration for Changing Modules

If a development project needs to pick up snapshots faster, Gradle allows configuring cache duration:

```groovy
configurations.configureEach {
    resolutionStrategy {
        cacheChangingModulesFor 10, 'minutes'
    }
}
```

For dynamic versions:

```groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 30, 'minutes'
    }
}
```

This example shortens the respective cache intervals. Setting TTLs too low causes builds to query repositories constantly, slowing pipelines and increasing network reliance. Adjust only with a real need and clear scope.

## 7. Dependency Locking in Gradle

Dependency locking records versions resolved by Gradle for configurations with locking enabled. Future builds can reuse approved versions instead of re-resolving against flexible selectors or newer metadata.

### Enabling Locking

In `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

In `build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

`lockAllConfigurations()` enables locking across the project's configurations. This configuration must be applied in every project whose lock state you want to manage; in multi-project builds, do not assume declaring it only in the root automatically covers all subprojects unless build logic applies it to them.

### Creating or Updating Lock State

Run a task that actually resolves the configurations with `--write-locks`:

```bash
./gradlew build --write-locks
```

Gradle writes resolved versions to lock state for configurations that have locking enabled and were resolved during that run. In modern Gradle, the default file is typically `gradle.lockfile` in the project directory. Older builds may have per-configuration lockfiles under `gradle/dependency-locks/`.

Commit lockfiles to version control so other machines and CI use the same reviewed result. If a configuration was not resolved during lock generation, its lock entries may be incomplete; run tasks covering all configurations you intend to lock.

### Intentional Lock State Updates

When upgrading dependencies:

1. Edit direct versions, platforms/BOMs, or constraints.
2. Run the corresponding resolve task with `--write-locks`.
3. Review the lockfile diff to see which versions changed.
4. Run compilation, unit tests, and appropriate integration tests.
5. Commit build script changes alongside the lockfile.

Do not delete the entire lockfile on every update. Keeping diffs small helps reviewers spot which dependencies changed and why.

### Locking Does Not Freeze Artifact Contents

Lockfiles primarily record resolved versions. If a repository allows overwriting a release artifact at the same coordinates, or a module alters content without changing version, a lockfile does not guarantee byte contents stay unchanged. Combine immutable repositories with dependency verification when strict supply-chain guarantees are required.

## 8. Dependency Verification in Gradle

Dependency verification checks whether downloaded artifacts match approved checksums or signatures. Gradle stores verification metadata in:

```text
gradle/verification-metadata.xml
```

Initial metadata can be generated with:

```bash
./gradlew --write-verification-metadata sha256 help
```

Gradle resolves dependencies required for the `help` task and records checksums for artifacts observed during that run. In practice, run the relevant tasks/configurations so metadata covers the build's dependencies, then review the generated file.

**Important:** generating checksums from freshly downloaded artifacts does not prove those artifacts are trustworthy. Cross-check checksums/signatures against trusted publisher sources, internal workflows, or verified data. Once metadata is reviewed and committed, Gradle checks artifacts resolved in subsequent builds.

Dependency verification complements locking:

- Locking answers: which version was selected?
- Verification answers: does the received artifact have the approved content?

## 9. Platforms/BOMs and Version Catalogs in Reproducible Workflows

Version catalogs centralize coordinates and version aliases:

```toml
[versions]
jackson = "2.17.2"

[libraries]
jackson-bom = { module = "com.fasterxml.jackson:jackson-bom", version.ref = "jackson" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind" }
jackson-jsr310 = { module = "com.fasterxml.jackson.datatype:jackson-datatype-jsr310" }
```

In the build script:

```groovy
dependencies {
    implementation platform(libs.jackson.bom)
    implementation libs.jackson.databind
    implementation libs.jackson.jsr310
}
```

The version catalog shows readers where versions are managed. The BOM supplies constraints keeping Jackson modules aligned. The lockfile records actual resolved results, including transitive dependencies.

When upgrading Jackson, the team updates the version in the catalog, verifies the new BOM, updates lock state, and runs tests. Individual artifact versions do not need manual edits if the BOM manages them.

## 10. Maven: Explicit Versions and `dependencyManagement`

Maven typically uses explicit versions in dependencies or centralized version management via a parent POM/BOM.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

A BOM manages versions for a group of artifacts. Dependencies still need to be declared in `<dependencies>` when the project uses them.

In Maven, exact release versions and BOMs make builds more predictable. However, Maven lacks a built-in lockfile following the same model as Gradle dependency locking in all projects. To reproduce resolution, manage direct versions, BOMs, repositories, and plugin versions explicitly; tools or plugins that record the dependency graph can be added if required by the organization.

## 11. Maven `SNAPSHOT`s and Repository Update Policies

Maven supports `SNAPSHOT` for consuming artifacts under active development:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>payment-client</artifactId>
    <version>4.3-SNAPSHOT</version>
</dependency>
```

Repositories can publish new snapshots and update metadata so Maven discovers new builds. How often Maven checks the repository is governed by `updatePolicy` in repository configuration—such as `always`, `daily`, `interval:X`, or `never` in Maven syntax.

Example:

```xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven-snapshots</url>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>interval:30</updatePolicy>
        </snapshots>
    </repository>
</repositories>
```

`interval:30` sets checking to every 30 minutes. Release and snapshot repositories should have separate policies; do not enable snapshots on every repository just so builds pick up new builds automatically.

### Forcing Maven to Check for Updates

```bash
mvn -U verify
```

`-U` tells Maven to check for updated snapshots and missing releases in the local repository. It is helpful when refreshing dependency state, though it should not be added to every release build if keeping the environment stable is the goal.

## 12. Maven Version Ranges and Dependency Convergence

Maven also supports version ranges, for example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>payment-client</artifactId>
    <version>[4.1,5.0)</version>
</dependency>
```

Ranges allow Maven to pick a matching version within the interval. Results can shift when new versions appear in the repository, so be cautious when builds must be reproducible.

The Maven Enforcer Plugin has rules to govern the dependency graph, such as `dependencyConvergence` to detect when the same dependency is requested at differing versions along different paths. This rule does not replace BOMs or version management, but it catches conflicts early.

Illustrative configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>enforce-dependency-convergence</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence />
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

When applying the rule, resolve version conflicts intentionally via dependency management, exclusions, or library upgrades. Do not add exclusions haphazardly just to make Enforcer pass.

## 13. Pinning Plugins and Build Tools Is as Important as Application Dependencies

A build can pin every application library yet still change if plugins or the build tool upgrade on their own.

Components to manage:

- Gradle Wrapper distribution version.
- Maven Wrapper distribution version.
- Gradle plugin versions in `plugins {}` or plugin management.
- Maven plugin versions in POM/parent POM.
- JDK/toolchain used for compilation and testing.
- Annotation processors and compiler plugins.
- Container image or CI environment if builds run in containers.

The Gradle Wrapper ensures the team uses the same Gradle version:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<verified-sha256>
```

`distributionSha256Sum` verifies the checksum of the downloaded distribution. The value must be obtained and verified from a trusted source; never use an example placeholder in a real file.

With Maven, use the Maven Wrapper and pin the Maven version in wrapper config. In the POM, specify versions for key plugins rather than letting Maven choose default versions that vary by environment.

## 14. Build Reproducibility Is More Than Locking Dependencies

A lockfile is important, yet insufficient by itself to guarantee identical artifacts across two builds.

Other factors that can affect results:

- JDK, compiler, and toolchain versions.
- Build tool and plugin versions.
- Operating system, CPU architecture, and filesystem.
- Locale, timezone, and encoding.
- Environment variables and out-of-repository configuration.
- Archive creation timestamps or JAR entry ordering.
- Network data fetched during the build.
- Scripts generating versions or metadata from timestamps.

For example, two builds using the exact same dependency graph yet creating JARs with different timestamps can yield two byte-different files. Some plugins support fixed timestamp or reproducible archive settings to eliminate this difference.

In Maven, the `project.build.outputTimestamp` property can be used by packaging plugins supporting reproducible archives:

```xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

The actual value should be managed per project conventions. Check whether your archive-producing plugins support this property.

In Gradle, inspect the documentation of packaging tasks/plugins to verify whether properties such as timestamps and archive entry order are normalized. Do not assume locking dependencies alone delivers byte-for-byte reproducibility.

## 15. Controlled Dependency Update Strategy

A healthy update workflow does not wait until a project is heavily outdated to upgrade everything at once. Instead, the team establishes a regular cadence with clear scope.

### Step 1: Detect New Versions

Use dependency update checking tools or periodic reviews to learn:

- Are there new releases?
- Are there security patches?
- Which dependencies have reached end of support?
- Are any versions incompatible with the current JDK or framework?

### Step 2: Triage Priority

Not all updates carry the same urgency.

| Update Type | Typical Prioritization |
|---|---|
| Critical security patch | Evaluate and handle promptly per security response process |
| Bug fix affecting active features | Prioritize by impact and reproducibility |
| Minor/feature release | Schedule update and test compatibility |
| Major release | Plan migration, read breaking changes, and test broadly |
| Plugin/build tool update | Check impact on task graph, compiler, cache, and CI |

### Step 3: Make Small, Reviewable Changes

Prefer updating one related group at a time. Upgrading the JDK, Gradle, Spring, Jackson, and test plugins together in one massive change makes root-causing build failures difficult.

### Step 4: Inspect the Dependency Graph

Confirm selected versions, transitive dependencies, and conflicts after updating. Do not inspect only directly declared versions.

### Step 5: Run Risk-Appropriate Tests

Run compilation, unit tests, integration tests, compatibility tests, or full builds depending on the dependency type. Serialization, database driver, security, or framework libraries generally need appropriate integration testing.

### Step 6: Update Lockfiles and Verification Metadata

If using Gradle locking, write the new lock state. If new artifacts require dependency verification, verify checksums/signatures and update metadata after review.

### Step 7: Review and Merge

Review release notes, changelogs, CI results, dependency graph diffs, and upgrade rationale. Once accepted, routine builds return to using locked versions.

## 16. Automating Update Detection

Tools like Renovate or Dependabot can periodically check dependencies and open version-update pull requests. They surface new versions regularly, though they do not replace review and testing.

A practical configuration can:

- Group low-risk patch updates.
- Separate major updates into individual pull requests.
- Open security pull requests promptly on relevant advisories.
- Limit concurrent open pull requests.
- Automatically run compile/tests and dependency convergence checks.
- Require review when changing BOMs, plugins, or toolchains.

Do not auto-merge every dependency update merely because a new version exists. Weigh library criticality, compatibility risk, and the project's test coverage.

## 17. Separating Daily Builds from Update Check Jobs

An easy-to-operate model uses two pipeline types:

```text
Pull request / commit build
    |
    +--> Use reviewed versions and lockfiles
    +--> Do not auto-upgrade dependencies
    +--> Compile, test, package
    +--> Produce repeatable results

Scheduled dependency update
    |
    +--> Check new versions and advisories
    +--> Generate dependency changes
    +--> Update lockfiles/verification metadata
    +--> Run tests and analyze graph
    +--> Open PR for review
```

As a result, builds of a commit do not silently change dependencies over time. Freshness is maintained through a proactive, evidenced, and accountable workflow.

## 18. Policies for Development, CI, and Release Environments

Not every environment requires the same level of flexibility.

| Environment | Appropriate Dependency Policy |
|---|---|
| Routine local development | Use committed versions and lockfiles to match CI |
| Upgrade testing | Can refresh metadata or test snapshots in a dedicated branch |
| Pull request CI | Use reviewed dependencies; do not resolve uncontrolled newer builds |
| Scheduled update job | Proactively discover new versions, update lock state, and open reviewable changes |
| Release build | Prefer immutable release artifacts, locked dependency graph, and configured verification |
| Security hotfix | Can update off-schedule, still checking graph and relevant tests |

If a team needs to test snapshots, isolate them to a dedicated development configuration or pipeline. Never let snapshots bleed accidentally into release builds.

## 19. Gradle Example: Pin, Lock, Verify, and Update

Suppose an application uses Jackson and an internal library.

`gradle/libs.versions.toml`:

```toml
[versions]
jackson = "2.17.2"
payment = "4.2.1"

[libraries]
jackson-bom = { module = "com.fasterxml.jackson:jackson-bom", version.ref = "jackson" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind" }
payment-client = { module = "com.example:payment-client", version.ref = "payment" }
```

`build.gradle`:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.example.com/releases')
    }
}

dependencies {
    implementation platform(libs.jackson.bom)
    implementation libs.jackson.databind
    implementation libs.payment.client
}

dependencyLocking {
    lockAllConfigurations()
}
```

Workflow:

```bash
# Resolve dependencies and write lock state
./gradlew build --write-locks

# Inspect dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Run tests with current configuration
./gradlew test

# When intentionally refreshing metadata from repositories
./gradlew build --refresh-dependencies
```

After refreshing, if resolved versions changed due to selectors or metadata, review the diff and update lock state with `--write-locks` once you decide to accept the change. Do not use `--refresh-dependencies` as a default step in every CI build.

## 20. Maven Example: Managing Releases and Snapshots Separately

A Maven project can use release dependencies in normal builds:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>payment-client</artifactId>
    <version>4.2.1</version>
</dependency>
```

In a separate development profile, snapshots can be used temporarily:

```xml
<profiles>
    <profile>
        <id>use-payment-snapshot</id>
        <activation>
            <property>
                <name>usePaymentSnapshot</name>
            </property>
        </activation>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>payment-client</artifactId>
                <version>4.3-SNAPSHOT</version>
            </dependency>
        </dependencies>
    </profile>
</profiles>
```

This example illustrates separating development configuration; in real POMs avoid confusing duplicate dependency declarations and use properties/profiles or separate modules to manage them clearly.

Activate the profile:

```bash
mvn -DusePaymentSnapshot=true -U verify
```

Release builds do not enable this profile and continue using the approved release version. Snapshot profiles should only be used in controlled testing environments.

## 21. Inspecting the Dependency Graph Before and After Updates

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To see why a specific version was chosen:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

`dependencies` shows the configuration's overall graph. `dependencyInsight` focuses on one module, version requests, and constraints influencing the result.

### Maven

```bash
mvn dependency:tree
```

To inspect configuration after inheriting parent POMs, profiles, and dependency management:

```bash
mvn help:effective-pom
```

When reviewing updates, save or compare the dependency tree before and after. This catches a transitive dependency unexpectedly upgrading or disappearing.

## 22. Handling Security Updates Without Breaking Reproducibility

Reproducibility should never become an excuse to delay security patches. Conversely, uncontrolled emergency updates can introduce fresh risk into production.

A response workflow:

1. Identify the affected dependency and versions from a trusted advisory.
2. Confirm whether the project actually uses that dependency, directly or transitively.
3. Find the patched version and check Java/API requirements.
4. Update the version or BOM/constraint where policy is managed.
5. Update lockfiles and verification metadata after verifying artifacts.
6. Run appropriate tests, especially flows touching the affected library.
7. Review the dependency graph and release via the hotfix workflow.
8. Record commit, build ID, and artifact for traceability.

If an advisory affects a transitive dependency, you may need to upgrade the parent library, update a platform, or apply an intentional constraint/exclusion. Do not simply add a version override without verifying compatibility.

## 23. Repositories and Artifact Immutability

Reproducibility depends on how repositories manage artifacts. A release version should be immutable: once published, the same coordinates must always point to the same content.

If a repository permits overwriting release artifacts, a build with pinned versions can still download different contents later. This undermines both lockfiles and traceability.

Repository management principles:

- Separate release and snapshot repositories.
- Forbid redeploying/overwriting release artifacts after publication.
- Control publish permissions and metadata modification rights.
- Retain audit logs or provenance details as needed.
- Use HTTPS and proper repository authentication.
- Enable checksum/signature verification when supply-chain assurances are required.
- Never put repository credentials into source code or logs.

An internal repository can proxy Maven Central and cache artifacts to reduce network dependency, provided synchronization, retention, and verification policies are clear.

## 24. Choices That Easily Break Reproducibility

| Choice | Risk | Control |
|---|---|---|
| `latest.release` or `1.+` in release builds | Versions can change over time | Pin versions and use lockfiles |
| Maven version ranges | Resolution can select newer builds when repositories change | Use exact versions/BOMs or control resolution results |
| `SNAPSHOT` in release builds | Content can change even though version string stays identical | Use immutable release artifacts |
| Not committing lockfiles | Other machines can resolve different graphs | Enable dependency locking and commit lock state |
| Skipping artifact verification | Artifact at same coordinates can be modified or swapped | Dependency verification and repository policies |
| Not pinning plugins/build tools | Task behavior can change after another resolve | Pin plugin versions and wrapper distribution |
| Not controlling JDK | Compiler/toolchain can differ between local and CI | Declare toolchain and standardize environment |
| Auto-refreshing every build | Daily builds depend on repositories and network | Refresh only in update/diagnostic workflows |
| Keeping snapshots too long | Hard to know exact content used | Use snapshots only for development, record build metadata |

## 25. Choices That Leave Dependencies Too Stale

Conversely, locking versions without an update process also creates risk:

- Missing security patches.
- Relying on deprecated or unsupported APIs.
- Difficulty upgrading the JDK because old libraries are incompatible.
- Accumulating many major updates, making migrations large and costly.
- Missing bug fixes for known defects.
- Old dependencies disappearing from repositories or losing vendor support.

Therefore, lockfiles should be updated on a schedule. Schedule weekly or monthly updates depending on ecosystem churn and security requirements. Critical dependencies or those with advisories should be monitored more frequently.

## 26. A Balanced Policy for Development Teams

A simple yet operable policy:

**In routine builds:**

- Use reviewed exact release versions or BOMs/platforms.
- Enable dependency locking for configurations needing reproducibility.
- Commit lockfiles and verification metadata if adopted by the project.
- Pin Gradle/Maven wrappers, plugins, and JDK/toolchain.
- Do not auto-refresh dependencies on every run.

**In the update workflow:**

- Check for new versions and security advisories on a schedule.
- Open separate PRs for patch/minor/major or related dependency groups.
- Review release notes, dependency graphs, and compatibility.
- Update lockfiles alongside version policy changes.
- Run tests and inspect artifacts.

**In releases:**

- Do not use snapshots or uncontrolled dynamic selectors.
- Use immutable release artifacts.
- Confirm lock state and verification succeed.
- Record commit, toolchain, build tool, and dependency metadata.

This policy keeps builds stable while preserving regular opportunities to update.

## 27. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| Pinning direct versions locks the whole graph | Transitive dependencies and metadata still need management; use locking to pin resolution results. |
| Lockfiles guarantee artifacts cannot be altered | Lockfiles record versions; immutable repositories and dependency verification protect artifact contents. |
| Version catalogs automatically lock dependencies | Catalogs centralize aliases/versions; locking is a separate mechanism. |
| BOMs automatically add every library to the classpath | BOMs manage versions; modules still declare the dependencies they use. |
| `--refresh-dependencies` always re-downloads every JAR | Gradle refreshes cache state and performs needed checks; artifacts matching checksums may be reused. |
| `SNAPSHOT` is a fixed release | Snapshots can be updated under the exact same version string. |
| A stable build means never upgrading dependencies | Lock within each accepted build and upgrade through a separate process. |
| Automated updates can merge without tests | Bots assist with detection/opening PRs; compatibility and tests still must be verified. |
| Same dependency versions mean byte-for-byte identical builds | JDK, plugins, OS, timestamps, locale, and configuration can still make artifacts differ. |

## 28. Checklist for a Dependency Change

Before accepting an update, determine:

1. Is the dependency direct or transitive?
2. Is it managed via direct version, version catalog, platform/BOM, or parent POM?
3. Does the new version alter JDK, API, or behavioral requirements?
4. Are there breaking changes or relevant security advisories?
5. Does the post-update dependency graph have version conflicts?
6. Was the lockfile updated and does the diff make sense?
7. Have new artifacts been verified by checksum/signature if required by the project?
8. Were plugins, wrapper, and toolchain changed unexpectedly?
9. Have appropriate unit, integration, and contract tests run?
10. Does the release build use immutable release artifacts and avoid snapshots?
11. Do CI and developer machines resolve the same dependency graph?
12. Is the change traceable to a commit and build metadata?

## 29. Checklist for Long-Term Reproducibility

- Direct dependency versions are managed explicitly.
- Transitive dependencies are controlled via platforms/BOMs, constraints, and/or locking.
- Lockfiles are committed and updated intentionally.
- Artifact repositories forbid overwriting release versions.
- Dependency verification is configured when artifact payload integrity is required.
- No uncontrolled dynamic versions or snapshots are used in releases.
- Gradle/Maven wrappers and plugin versions are pinned.
- JDK/toolchain is declared consistently.
- Builds do not depend on network data or current time outside declared inputs.
- Artifact archives are configured for reproducibility when required.
- A periodic dependency update and security response process exists.
- CI archives dependency graphs, lock state, and build metadata when traceability is needed.

## 30. Principles in Practice

Reproducibility and freshness do not have to exclude each other. Keep the dependencies of an accepted build deterministic via version policies, lockfiles, immutable repositories, and appropriate verification. At the same time, run a separate workflow to regularly detect new releases, assess risk, update dependencies, run tests, and review changes.

Gradle provides version catalogs, platforms, dependency constraints, dependency locking, dependency verification, and cache refresh to support different parts of the workflow. Maven uses exact versions, BOMs, `dependencyManagement`, repository update policies, and dependency inspection plugins to manage resolution. Whichever tool you use, the general principle is: **routine builds must be stable; updates must be intentional, verified, and traceable**.
