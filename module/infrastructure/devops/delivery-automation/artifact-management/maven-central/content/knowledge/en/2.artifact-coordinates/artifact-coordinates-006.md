# Versioning Conventions and Meaning of Release vs. SNAPSHOT

## 1. Version Is Part of Artifact Identity

In the JVM ecosystem, a library is identified by **GAV** coordinates (*groupId:artifactId:version*):

~~~text
groupId : artifactId : version
com.example : telemetry-core : 1.4.0
~~~

**groupId** indicates ownership scope, **artifactId** is the component name, and **version** identifies a specific version. For example:

- `com.example:telemetry-core:1.4.0-SNAPSHOT` is an in-development version.
- `com.example:telemetry-core:1.4.0` is a finalized release.
- `com.example:telemetry-core:1.5.0` is a newer version with its own GAV.

Two different version strings create two distinct artifact identities. In a Maven-compatible repository, the path also includes a version directory:

~~~text
com/example/telemetry-core/1.4.0/telemetry-core-1.4.0.jar
com/example/telemetry-core/1.4.0-SNAPSHOT/...
~~~

The `1.4.0-SNAPSHOT` directory can hold multiple timestamped builds. This organization matters when a development team wants to test new code before publishing the library to Maven Central.

This topic belongs to the **Artifact Identification** chapter: understanding version semantics helps pinpoint **the exact library, exact build, and exact point in time**, and helps design Maven, Gradle, and CI/CD release workflows with verifiable provenance.

### Learning Objectives

After this lesson, learners can:

1. Distinguish releases, SNAPSHOTs, and candidate versions like `-rc.1`.
2. Assign versions under a clear policy without confusing SemVer conventions with mandatory Maven rules.
3. Understand how metadata, repositories, and caches determine which content is downloaded for a SNAPSHOT dependency.
4. Design steps to transition from development builds to immutable releases on Maven Central.
5. Diagnose version, reproducibility, and artifact-overwrite errors.

## 2. How Does Release Differ From SNAPSHOT?

A **Release** is a version finalized by the publisher and distributed to users. A **SNAPSHOT** represents an in-development version; in a snapshot repository, new builds can appear under the exact same logical version declared by users.

| Criterion | Release `1.4.0` | SNAPSHOT `1.4.0-SNAPSHOT` |
| --- | --- | --- |
| Meaning | Version finalized for distribution | Development stream leading toward `1.4.0` |
| Content per GAV | Must remain stable; never overwrite published builds | Can be updated by newer builds |
| Appropriate repository | Release repository; Maven Central is a public release repository | Dedicated snapshot-enabled repository |
| Consumption mechanism | Same GAV points to the published build | Logical GAV can resolve to newer snapshot builds |
| Caching | Long-lived cacheable thanks to immutability | Depends on metadata and update-check policies |
| Primary use case | Official releases, builds needing stability | Early integration, testing new features |
| Publishing to Maven Central | Allowed when all requirements are met | Never publish `-SNAPSHOT` builds as releases on Central |

The term **release** primarily expresses a **commitment to identity and immutability**, not a guarantee that source code is bug-free. A SNAPSHOT can also pass all tests; the difference is that it has not been finalized into a fixed release.

### SNAPSHOT, Release Candidate, and Release

~~~text
1.4.0-SNAPSHOT   In development for 1.4.0; may have multiple builds
1.4.0-rc.1       Release candidate given its own distinct version
1.4.0            Finalized 1.4.0 release
~~~

`1.4.0-rc.1` is not a SNAPSHOT merely because it is not the final version. If an `-rc.1` build is published as a **release**, that GAV must also be immutable. Labels `rc` (*release candidate*), `beta`, or `alpha` indicate readiness per the team's policy; they do not grant permission to overwrite a published release.

## 3. Versioning Schemes and SemVer Conventions

Many library teams adopt **Semantic Versioning (SemVer)**:

~~~text
MAJOR.MINOR.PATCH

2.5.3
│ │ └─ PATCH: bug fixes, keeping public API compatibility
│ └─── MINOR: new capabilities added while preserving backward compatibility
└───── MAJOR: changes that may break compatibility
~~~

| Example change | Old version | Expected version | Explanation |
| --- | --- | --- | --- |
| Fix calculation bug without changing API | `1.4.0` | `1.4.1` | Increment PATCH |
| Add new API while old apps still run | `1.4.1` | `1.5.0` | Increment MINOR |
| Remove a public method currently in use | `1.5.0` | `2.0.0` | Increment MAJOR |
| Start implementing capabilities for 1.6.0 | `1.5.0` | `1.6.0-SNAPSHOT` | Open development cycle |

This is a **self-committed team convention**. Maven does not compare APIs before and after to determine MAJOR/MINOR/PATCH automatically. If a `1.5.0` build breaks APIs, Maven will still download it; the publishing team must check compatibility and take responsibility for versioning.

Details to remember:

- `1.4`, `1.4.0`, and `v1.4.0` are different declaration strings. Standardize on one format, usually `MAJOR.MINOR.PATCH`. The `v` prefix is common in Git tags (e.g., `v1.4.0`) and does not need to appear in the POM.
- `1.4.0-SNAPSHOT` and `1.4.0` are two distinct coordinates despite sharing the same three numbers.
- Suffixes `alpha`, `beta`, and `rc` require a consistent team policy accompanied by clear release notes.
- **Maven's qualifier comparison rules and SemVer's are not identical**. Do not deduce complex version ordering solely by plain string comparison.
- For `0.y.z` versions, SemVer defines specific conventions for developing APIs; teams should document stability expectations clearly.

Changing a version string in the POM **does not build or publish** a release: building, testing, generating metadata, signing artifacts, and executing the publishing workflow are still required.

## 4. Declaring Versions in a Maven Project

Minimal POM example during development:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.4.0-SNAPSHOT</version>
    <packaging>jar</packaging>
</project>
~~~

This POM illustrates identity and structure only; it **lacks sufficient metadata for publishing to Maven Central**. Real releases must include name, description, URL, licenses, developers, SCM, sources/Javadoc, signatures, and required files.

Local workflow example:

~~~bash
mvn clean verify
mvn install
~~~

- `verify` executes the build lifecycle and checks configured for the project.
- `install` places artifacts into the build machine's **local Maven repository**, typically `~/.m2/repository`.
- Neither command **automatically uploads artifacts to Maven Central**.

When the team finalizes the release, change the project version to:

~~~xml
<version>1.4.0</version>
~~~

From then on, builds produce artifacts with release coordinates `com.example:telemetry-core:1.4.0`. For others to download that version from Maven Central, the team must run the proper publish workflow.

### Project Version Differs From Dependency Version

An application at version `2.7.0` can use a library at version `1.4.0`:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
~~~

The `<version>` under `<project>` is the version of **the product being built**, whereas `<version>` inside `<dependency>` is the version of **the library to fetch**. These two values do not have to match.

## 5. Unique SNAPSHOT Mechanism: One Logical Identity, Multiple Builds

In a repository supporting **unique snapshots**, filenames of snapshot builds typically include a **timestamp** and **build number**. Illustrative example:

~~~text
com/example/telemetry-core/1.4.0-SNAPSHOT/
├── maven-metadata.xml
├── telemetry-core-1.4.0-20261130.053000-1.jar
├── telemetry-core-1.4.0-20261130.053000-1.pom
├── telemetry-core-1.4.0-20261130.081500-2.jar
├── telemetry-core-1.4.0-20261130.081500-2.pom
└── ... signatures, checksums, and related files
~~~

Dates, times, and sequence numbers are illustrative only. Timestamps in Maven snapshots usually follow `yyyyMMdd.HHmmss`. The `maven-metadata.xml` file enables Maven/Gradle and repositories to resolve the exact snapshot matching the logical version, artifact type, and classifier.

Application declaring the dependency:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.4.0-SNAPSHOT</version>
</dependency>
~~~

The exact same dependency above can resolve to build `...053000-1` initially and later to `...081500-2` when the repository updates and the tool checks fresh metadata. **Without changing the application POM, downloaded library contents can still change.**

This lets consuming teams test new features rapidly, yet reduces **build reproducibility**. Two machines with identical source code and the same SNAPSHOT version string can receive different artifacts. Repositories may also prune old snapshots under retention policies, making bugs harder to reproduce later.

For critical tests, record the library's source commit, CI build ID, snapshot timestamp/build number, and actual JAR checksum.

## 6. Repositories and Caches Decide Which SNAPSHOT Is Downloaded

Build tools use caches to avoid repeatedly downloading dependencies. For mutable artifacts, they need rules determining **when to re-check metadata and fetch a new snapshot**.

### Maven: Configuring Snapshot Repositories and Update Policy

Example repository config dedicated to snapshots:

~~~xml
<repositories>
    <repository>
        <id>team-snapshots</id>
        <url>https://repo.example.org/snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

The address `https://repo.example.org/snapshots` is a **placeholder** only; replace it with your organization's real repository. `updatePolicy` governs when Maven checks for metadata updates; common values are `always`, `daily`, `interval:N`, and `never`.

When forcing Maven to check snapshot updates on the current run:

~~~bash
mvn -U clean verify
~~~

`-U` triggers checking repository updates. It does **not guarantee** a new snapshot exists, does not fix missing permissions, and does not turn Maven Central into a snapshot repository.

### Gradle: Dedicated Repository and Changing Dependencies

Kotlin DSL example for a testing consumer team:

~~~kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/snapshots")
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation("com.example:telemetry-core:1.4.0-SNAPSHOT") {
        isChanging = true
    }
}

configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
~~~

The repository remains an example and must be replaced with a real URL. `isChanging = true` explicitly marks a dependency whose content can change; `cacheChangingModulesFor` sets cache TTL for changing modules. Setting cache windows too short on all CI builds can increase network load and reduce stability, so weigh the trade-offs.

Declaring only `mavenCentral()` is normally insufficient to fetch `-SNAPSHOT` versions absent from an appropriate snapshot repository. Where snapshots are **stored** and where snapshots are **consumed** must be configured to match.

## 7. Immutable Releases and Maven Central

Maven Central is a public repository for **releases**. The modern publishing workflow uses **Central Publisher Portal** to verify namespace ownership, receive artifacts, validate metadata/signatures, and publish.

Three crucial rules about versions:

1. **Never push `-SNAPSHOT` to Maven Central as a release.** Development builds belong in a dedicated snapshot repository.
2. **GAVs of published releases must be immutable.** Once `com.example:telemetry-core:1.4.0` is public, you cannot modify content and overwrite under the same GAV. Increment the version, such as `1.4.1`.
3. **Upload, validation, and publish are three distinct stages.** A deployment accepted by Portal has not necessarily passed checks; a deployment passing validation is not yet public if still awaiting Publish.

Example: the team released `1.4.0` yet found a bug handling negative numbers. Fix it, run tests, finalize `1.4.1`, sign, and release new artifacts. Never replace the `1.4.0` JAR directly on Maven Central. Users can deliberately upgrade to `1.4.1` in their applications.

### Is an RC Build a SNAPSHOT?

No. If a team uses `1.5.0-rc.1` as a release candidate, that version has its own distinct name. If published as a public release, it is likewise immutable. Not reaching final production quality describes **testing workflow readiness**, not permission to alter a published release.

## 8. Timeline of a Release Cycle

~~~mermaid
flowchart TD
    A["Source development"] --> B["1.4.0-SNAPSHOT"]
    B --> C["CI: build and test"]
    C --> D["Deploy to snapshot repository"]
    D --> E["Other projects integrate and test"]
    E --> F{"Ready to release?"}
    F -->|No| A
    F -->|Yes| G["Freeze commit / version 1.4.0"]
    G --> H["Release build, generate POM and companion JARs"]
    H --> I["Sign artifacts and upload to Central Publisher Portal"]
    I --> J{"Validation passed?"}
    J -->|No| K["Read errors, fix, and create new deployment"]
    K --> H
    J -->|Yes| L["Publish"]
    L --> M["Maven Central: immutable 1.4.0"]
    M --> N["Independent app tests resolving GAV"]
    N --> O["Open 1.4.1-SNAPSHOT or 1.5.0-SNAPSHOT cycle"]
~~~

This flow separates distributing test builds via snapshot repositories from publishing stable versions on Maven Central. Depending on policy, `alpha`, `beta`, or `rc` stages can be added. If published as releases, each version must remain preserved.

### Data to Archive for Release Traceability

| Data | Example | Benefit |
| --- | --- | --- |
| Official GAV | `com.example:telemetry-core:1.4.0` | Identifies public artifact |
| Git tag | `v1.4.0` | Marks frozen commit |
| Commit ID | Commit hash of the tag | Pinpoints exact source code |
| CI run | Job ID, test status | Identifies which pipeline built the artifact |
| Hash and signature | SHA-256 and PGP per workflow | Supports integrity/signature verification |
| Portal status | Validated, Published | Confirms completion of release workflow |
| Download check | Resolve GAV from independent app | Confirms artifact is genuinely available |

Git tags aid traceability yet **do not replace** building, signing, verifying namespaces, or publishing via Portal.

## 9. Dynamic Versions, SNAPSHOTs, and Reproducibility in CI/CD

Maven supports **version ranges**; for example:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>[1.4.0,2.0.0)</version>
</dependency>
~~~

Gradle also has dynamic versions like `1.+`. These expressions do not pin a single version forever. When a new release appears in a repository and caches refresh, the selected version can change **without changing application source code**.

For releases requiring reproducibility, you should:

- **Pin explicit GAVs** for dependencies in applications and libraries.
- Avoid direct dependencies on `-SNAPSHOT`, version ranges, or dynamic versions in production builds.
- Test when upgrading versions, even PATCH changes, rather than trusting version numbers blindly.
- Use dependency locking or equivalent mechanisms when transitive dependencies must be controlled.
- Store commit, CI, toolchain, checksum, and actual artifact records of published builds.
- Configure CI to block releases when dependencies remain in SNAPSHOT state unintentionally or metadata/signatures fail checks.

**Pinning versions is necessary yet insufficient for full build reproducibility**: JDK versions, build plugins, environment variables, repository settings, and other inputs can still affect outputs.

### Scenario: Two Teams Integrating a Library Before Release Day

Suppose Team A is preparing library `telemetry-core` version `1.5.0`, and Team B needs early testing:

1. Team A builds and deploys `1.5.0-SNAPSHOT` to the organization's snapshot repository.
2. Team B declares `com.example:telemetry-core:1.5.0-SNAPSHOT` and the corresponding repository.
3. When Team A redeploys, Team B refreshes metadata/caches to pull the newer build when needed.
4. If tests fail, Team B records the snapshot timestamp, JAR checksum, and Team A's CI run.
5. Team A freezes code, builds, and publishes `1.5.0` to Maven Central.
6. Team B switches the dependency to `com.example:telemetry-core:1.5.0`, runs regression checks, and uses the fixed version in its release.

Writing only "tested `1.5.0-SNAPSHOT`" without recording the specific build makes bugs hard to reproduce when that logical version is deployed repeatedly.

## 10. Diagnosing Common Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `mvn install` succeeds yet teammates cannot see version | Installed only to local repository | Check remote repository and deploy step |
| Cannot download `1.5.0-SNAPSHOT` when only `mavenCentral()` is configured | Maven Central is a release repository | Configure an appropriate snapshot repository |
| Two machines using `1.5.0-SNAPSHOT` behave differently | Resolved two different snapshots or cached different builds | Compare metadata, snapshot timestamps, and JAR hashes |
| CI does not pick up new snapshot | Client has not re-checked metadata | Check Maven update policy, `-U`, and Gradle cache |
| Release upload rejected because version already exists | GAV already published; cannot overwrite | Increment version and create a new deployment |
| Portal accepted bundle yet artifact not downloadable on Central | Not yet validated/published or not yet distributed | Check deployment status and test GAV resolution |
| New MINOR version breaks older app | Team violated compatibility commitments | Review SemVer, compatibility tests, and release notes |
| Same Git tag yet different JAR | Build inputs shifted or traceability missing | Compare commits, toolchains, checksums, and CI |

## 11. Common Misconceptions

**"A SNAPSHOT always has only one build."** False: one logical version can correspond to multiple timestamped builds.

**"A release guarantees software has zero bugs."** False: release is a commitment to freeze and distribute an identity; quality depends on testing and engineering rigor.

**"`1.4.0-rc.1` automatically turns into `1.4.0` when official release arrives."** False when users declare an explicit version; the two GAVs are separate.

**"Every CI run must bump the release version."** Not required: during development, many builds can share the same `-SNAPSHOT` version; release versions are frozen only when ready to publish.

**"Having a local JAR named `telemetry-core-1.4.0.jar` means it is on Maven Central."** False: a filename says nothing about upload, validation, or publish status.

**"The same release GAV can download different JARs across builds."** Contradicts the immutability commitment of Maven Central releases. Changing content requires publishing a new version.

## 12. Applied Exercises

**Exercise 1.** Library `com.example:telemetry-core:2.1.0` was published. The team discovers a minor bug with no API change. What should be done?

*Hint:* Fix, test, build, and publish `2.1.1`; never overwrite `2.1.0`.

**Exercise 2.** CI builds the exact same application commit using `2.2.0-SNAPSHOT` and produces different results across two days. Name three pieces of data to compare.

*Hint:* The exact resolved snapshot build, JAR checksum, and repository cache/metadata. Also check library commit and CI deploy logs.

**Exercise 3.** A publisher plans to upload `3.0.0-SNAPSHOT` via Central Publisher Portal as an official release. Is this plan valid?

*Hint:* No. SNAPSHOTs belong in snapshot-enabled repositories. To publish a release to Maven Central, freeze `3.0.0`, prepare POM/required files and signatures, validate, and publish.

**Exercise 4.** A library bumps from `1.8.2` to `1.9.0` yet removes an API callers use. Who is responsible for the convention?

*Hint:* The publisher must review SemVer policy and compatibility tests; Maven does not automatically block violations.

## 13. Official References

- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Maven Repository Metadata Model: https://maven.apache.org/ref/current/maven-repository-metadata/
- Apache Maven — Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Gradle — Dependency Caching: https://docs.gradle.org/current/userguide/dependency_caching.html
- Semantic Versioning 2.0.0: https://semver.org/spec/v2.0.0.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Conclusion:** Version is part of GAV identity. `-SNAPSHOT` supports exchanging in-development builds through snapshot repositories, whereas a release such as `1.4.0` is finalized and kept immutable on Maven Central. Consistent version-bumping conventions, cache management, and CI/CD output verification keep JVM libraries clearly sourced and traceable.
