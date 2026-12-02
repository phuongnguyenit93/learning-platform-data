# Distinguishing Release Verification from SNAPSHOT Workflows Without the Same Validation Level

## 1. Two Version Types Serve Two Different Goals

During JVM library development, teams often need to distribute an unfinished build for early integration with applications or for another team to test. Maven and Gradle support versions with the `-SNAPSHOT` suffix for this purpose. When the library is ready to release, the publisher creates a stable release version, e.g. `1.4.0`.

The two version types have different distribution methods and assurance levels:

- **SNAPSHOT** is an in-development build. The same coordinates such as `com.example:report-core:1.5.0-SNAPSHOT` can be republished multiple times with new contents.
- **Release** is a finalized version. Coordinates such as `com.example:report-core:1.4.0` represent a specific artifact set and cannot be overwritten after being published on Maven Central.

SNAPSHOTs enable fast feedback during integration; releases require complete evidence of source code, artifacts, metadata, signatures, dependencies, and consumability from the consumer's perspective.

One point to understand accurately about the current Central Publisher Portal: Sonatype provides a separate repository for `-SNAPSHOT`, yet SNAPSHOT deployments **do not run validation** like release deployments and are cleaned up after a period of time (current docs state 90 days). Regular releases go through validation before publishing to Maven Central. The two flows do not carry the same level of assurance. [Sonatype describes this difference in the Portal Snapshots guide.](https://central.sonatype.org/publish/publish-portal-snapshots/)

After this lesson, learners can:

1. Distinguish SNAPSHOT versions from release versions.
2. Explain timestamps/build numbers in Maven snapshot metadata.
3. Configure repositories to publish and consume SNAPSHOTs with Maven/Gradle.
4. Understand how caches and update policies affect receiving new builds.
5. Design CI with appropriate quality gates for snapshots and releases.
6. Distinguish Portal Snapshots from validated release deployments.
7. Identify the evidence required before marking a release as verified.

## 2. Comparing SNAPSHOT and Release

| Criterion | SNAPSHOT | Release |
| --- | --- | --- |
| Version example | `1.5.0-SNAPSHOT` | `1.4.0` |
| Goal | Early integration, testing, and continuous feedback | Distribute stable versions to consumers |
| Content at same coordinates | Can change after each deploy | Immutable after publishing to Maven Central |
| Repository metadata | Uses `maven-metadata.xml` to point to current snapshot build | Version path points to a concrete release artifact set |
| Physical filename | Typically has timestamp and build number | Uses release version in filename |
| Cache | Needs more frequent refreshing because artifacts can change | Can be cached longer because contents do not change |
| Validation at Central Portal | Portal Snapshots flow does not run component validation | Release deployments go through validation before publishing |
| Retention on Portal Snapshots | Currently cleaned up after 90 days | Releases are retained per repository policy |
| Appropriate usage | CI integration, downstream testing, pre-release review | Production dependencies and stable public distribution |

SNAPSHOT does not mean a build needs no tests. Teams should still run compilation, unit tests, static analysis, and smoke tests before publishing snapshots. The difference lies in goal and verification depth: snapshots prioritize feedback speed; releases must complete all quality, security, metadata, and distribution checks committed by the project.

## 3. How Does Maven SNAPSHOT Work?

### 3.1. Logical Version and Physical Version

In the POM, developers declare a logical version with the SNAPSHOT suffix:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.5.0-SNAPSHOT</version>
<packaging>jar</packaging>
```

When deploying to a Maven repository supporting unique snapshots, the repository manager stores builds with a timestamp and build number. Example:

```text
Logical version:
1.5.0-SNAPSHOT

Timestamped version:
1.5.0-20261130.133500-7

Artifact:
report-core-1.5.0-20261130.133500-7.jar
```

The date/time and build number values above are only examples. Snapshot timestamps are expressed in UTC; build numbers increment per deploy managed by the repository.

Consumers still declare the dependency as `1.5.0-SNAPSHOT`. Maven reads the repository's metadata to find the current timestamped build. Developers do not need to manually edit dependencies to a specific timestamp every time a new build arrives.

### 3.2. Role of maven-metadata.xml

In the SNAPSHOT version directory, the repository stores `maven-metadata.xml`. Metadata can contain timestamps, build numbers, and a list of snapshot versions by extension/classifier.

Condensed example:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.5.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.133500</timestamp>
      <buildNumber>7</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.5.0-20261130.133500-7</value>
        <updated>20261130133500</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>1.5.0-20261130.133500-7</value>
        <updated>20261130133500</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

This is an illustrative example of metadata structure, not the complete contents of a specific repository. The Maven Repository Metadata Model defines `timestamp`, `buildNumber`, `classifier`, `extension`, and `snapshotVersion` value fields. [Refer to the official Apache Maven metadata model.](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html)

When a new build is deployed, the repository updates metadata so consumers resolve the latest snapshot timestamp. Consequently, the same dependency GAV can return different contents across two resolutions.

### 3.3. Why Should SNAPSHOTs Not Be Used to Pin Production Dependencies?

Suppose service A declares:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.5.0-SNAPSHOT</version>
</dependency>
```

Today the dependency might resolve build 7; tomorrow the same coordinates might resolve build 8 with different code. Service A's build outcome therefore depends on resolution time and repository state.

This makes build reproduction, regression investigation, dependency change control, and consistent CI/local results difficult. For production, pin verified release versions. If you need to test an unreleased change, use SNAPSHOTs in a controlled integration/test environment and record build provenance.

## 4. Configuring SNAPSHOT Publishing with Maven

### 4.1. Separating snapshotRepository and repository

Maven supports declaring two deploy targets in `distributionManagement`:

```xml
<distributionManagement>
  <repository>
    <id>internal-releases</id>
    <name>Internal Releases</name>
    <url>https://repo.example.com/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>internal-snapshots</id>
    <name>Internal Snapshots</name>
    <url>https://repo.example.com/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

This is an example for an internal repository. Maven selects `snapshotRepository` when the project version ends in `-SNAPSHOT`; release versions use `repository`.

Corresponding credentials are placed in `settings.xml` with `id` matching the repository ID:

```xml
<settings>
  <servers>
    <server>
      <id>internal-snapshots</id>
      <username>SNAPSHOT_REPOSITORY_USER</username>
      <password>SNAPSHOT_REPOSITORY_PASSWORD</password>
    </server>
    <server>
      <id>internal-releases</id>
      <username>RELEASE_REPOSITORY_USER</username>
      <password>RELEASE_REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The strings above are placeholders. In CI, inject credentials from a secret manager or generate a temporary settings file. Do not commit passwords/tokens into POMs or repositories.

### 4.2. Deploying SNAPSHOTs

When the POM has version `1.5.0-SNAPSHOT`, run:

```bash
mvn clean deploy
```

Maven builds the project, runs required phases, and deploys artifacts to the snapshot repository. The repository manager updates snapshot metadata so consumers can resolve the new build.

If you only want to force Maven to re-check snapshot dependencies from remote, use:

```bash
mvn -U clean verify
```

Depending on repository configuration, Maven's update policy can be `always`, `daily` (default), `interval:X`, or `never`. You can declare a separate policy for snapshots:

```xml
<repositories>
  <repository>
    <id>internal-snapshots</id>
    <url>https://repo.example.com/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

`-U` instructs Maven to re-check remote repositories for matching snapshots and metadata; it does not replace verifying the right repository URL, credentials, and version. [UpdatePolicy options are described in the Maven Settings Reference.](https://maven.apache.org/settings.html)

### 4.3. SNAPSHOTs on Central Publisher Portal

Central Publisher Portal has a dedicated repository for SNAPSHOTs at:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Publishers must enable SNAPSHOT permissions for the namespace on the Central Portal's Namespaces page. Then you can use one of the Sonatype-supported methods:

- Use `central-publishing-maven-plugin` version `0.7.0` or newer; the plugin detects SNAPSHOT versions and uploads to the right location automatically.
- Use Maven Deploy Plugin with `distributionManagement/snapshotRepository` pointing to the Portal Snapshots URL.
- If using a separate hosting repository, configure `snapshotRepository` or a repository with snapshots enabled per that repository's policy.

Example Portal Snapshots configuration with Maven Deploy Plugin:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Credentials must be configured per the Portal's current authentication guidelines and stored securely in settings/secret manager. Do not send SNAPSHOT versions through the standard release bundle validation flow expecting them to be accepted as releases; release flow validation may report `version cannot be a SNAPSHOT`.

### 4.4. Consuming SNAPSHOTs with Maven

In the consumer POM, declare the Portal Snapshots repository and enable snapshots:

```xml
<repositories>
  <repository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.5.0-SNAPSHOT</version>
  </dependency>
</dependencies>
```

Put this repository in consumers only when needing snapshots of the corresponding module. In shared environments, consider mirrors or an internal repository manager to manage dependency sources and centralized caching.

## 5. Configuring SNAPSHOT Publishing with Gradle

### 5.1. Declaring Version and Repository

Example with Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.5.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }

    repositories {
        maven {
            name = "snapshots"
            url = uri("https://repo.example.com/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("snapshotRepoUser").orNull
                password = providers.gradleProperty("snapshotRepoPassword").orNull
            }
        }
    }
}
```

This is an internal repository example. Declare URLs and credentials per your organization's repository system. Store credential values in Gradle user properties or CI secret injection; do not commit them in build scripts.

Gradle creates publish tasks based on publication and repository names. List tasks:

```bash
./gradlew tasks --all
```

Publish:

```bash
./gradlew publishMavenJavaPublicationToSnapshotsRepository
```

Or run the aggregate publish task when the project has multiple publications/repositories:

```bash
./gradlew publish
```

Task names depend on publication and repository names. On Windows, use `.\gradlew.bat`.

### 5.2. Publishing to Central Portal Snapshots

With the Gradle Maven Publish Plugin, declare a Maven repository with the URL:

```kotlin
publishing {
    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
```

Use a user token per Sonatype's current authentication guidelines; credential configs must be kept in a secret store. Ensure the namespace has SNAPSHOT publishing enabled before deploying.

Central Portal Snapshots is a testing/pre-release repository. It does not replace the Maven Central release repository and does not run the same validation as release deployments.

### 5.3. Consuming SNAPSHOTs with Gradle

In the consumer project, add the snapshot repository and restrict content so the repository only serves the intended module:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example", "report-core")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.5.0-SNAPSHOT")
}
```

Restricting content avoids querying the snapshot repository for every other dependency. Repository order and dependency sources should remain consistent between local and CI.

## 6. Caches and How to Receive New SNAPSHOT Builds

### 6.1. Maven Update Policy

Maven stores metadata locally and checks remote according to the repository's update policy. The default is `daily`; therefore, developers may not immediately receive a new snapshot build right after the publisher deploys.

Remedies:

- Use `mvn -U ...` to force checking remote snapshots.
- Configure `<updatePolicy>always</updatePolicy>` for snapshot repositories in environments needing frequent updates.
- Do not set `always` policy for all repositories unnecessarily, as it increases network requests and repository load.
- Inspect `maven-metadata.xml` on the repository if you suspect metadata has not updated.

### 6.2. Gradle Changing Module Cache

Gradle treats SNAPSHOTs as changing dependencies. Per current Gradle documentation, changing modules are cached for 24 hours by default; after that duration, Gradle re-resolves unless configured otherwise. You can reduce the TTL for integration environments:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(5, "minutes")
}
```

Or force Gradle to refresh dependencies when running:

```bash
./gradlew --refresh-dependencies test
```

You do not need to set TTL to 0 for every build. A short TTL fetches new snapshots faster yet increases remote lookups and resolution time. Pick a TTL suited to update speed, repository load, and pipeline goals.

Gradle also supports offline mode; if running with `--offline`, the build uses existing caches and does not download new snapshots. When checking a newly published snapshot, confirm the build is not in offline mode and uses an appropriate cache policy. [Gradle explains changing dependency caching and the 24-hour default duration in the Dependency Caching docs.](https://docs.gradle.org/current/userguide/dependency_caching.html)

### 6.3. Why Might Two Machines See Two Different Contents?

Suppose build 7 was deployed at 10:00 and build 8 was deployed at 11:00:

| Consumer | Cache State | Likely Outcome |
| --- | --- | --- |
| Machine A resolved at 10:05 | Cache still valid | Build 7 |
| Machine B resolves for the first time at 11:05 | No cache yet | Build 8 |
| Machine A resolves again at 11:10 | Changing module cache TTL not yet expired | May still use build 7 |
| Machine A runs refresh dependencies | Bypasses old cache and checks remote | Can receive build 8 |

This is not necessarily a repository bug. It is a consequence of mutable SNAPSHOT versions and consumer cache policies. When reporting integration issues, record resolution time, repository URL, chosen timestamped snapshot, and cache state.

## 7. Appropriate Verification Level for SNAPSHOTs

SNAPSHOTs are used to check project progress. Although they do not need the full release process, you should not publish a completely untested build.

A practical snapshot quality gate may include:

1. Successful compilation with the target JDK/toolchain.
2. Unit tests and critical tests pass.
3. Basic static analysis or lint passes.
4. JAR contains required classes/resources and no unintended secrets/test outputs.
5. POM/Gradle metadata has accurate GAV and basic dependencies.
6. Sources/Javadoc artifacts generated if the team wants consumers to test APIs/docs.
7. A downstream consumer tests resolving, compiling, or running smoke tests.
8. Record commit SHA, CI build ID, and publish timestamp.

The exact gate depth depends on risk and desired feedback speed. For example, each commit on a feature branch might run unit tests before publishing a snapshot for internal teams; builds on `main` might additionally run integration tests and downstream smoke tests.

What must not be inferred: **a successful SNAPSHOT publish does not mean the component passed metadata validation, signatures, checksums, or release requirements.** For Central Portal Snapshots, Sonatype explicitly states it does not run validation on SNAPSHOT components.

## 8. Mandatory Verification Level for Releases

Releases aim for stable distribution to consumers. Before publishing to Maven Central, the pipeline should complete the following steps:

1. Freeze the source commit/tag and release version without the SNAPSHOT suffix.
2. Build from reviewed source, using controlled JDK/toolchain and dependencies.
3. Run unit tests, integration tests, compatibility tests, and static analysis per project policy.
4. Check GAV, namespace, POM, license, SCM, developer metadata, and dependency scopes.
5. Generate the main JAR, Sources JAR, and Javadoc JAR per applicable requirements.
6. Sign required payload files using the private signing key; verify fingerprint and signatures.
7. Generate/verify checksums and inventory the bundle.
8. Upload via Central Publisher Portal release flow and wait for validation.
9. Resolve validation errors; publish only when the deployment is accurate and approved.
10. Post-publish, verify artifacts from Maven Central and run independent consumer tests.

The core difference lies in evidence. With releases, teams must know exactly which commit produced which artifact, which coordinates were published, which fingerprint signed the files, and whether consumers can resolve the public file set.

## 9. Using Validated Deployments to Test Before Publishing a Release

You do not always need to publish a SNAPSHOT just to test a release candidate. Central Publisher Portal has a mechanism allowing build tools to reference files from a deployment that passed validation for manual testing prior to publishing.

This flow differs from Portal Snapshots:

| Portal Snapshots | Validated Deployment Manual Testing |
| --- | --- |
| Version ends with `-SNAPSHOT` | Uses a release candidate uploaded via release flow |
| Does not run component validation | Used only after bundle reaches `VALIDATED` state |
| Meant for pre-release integration | Meant for verifying the exact file set validated by Portal before publishing |
| Can be updated at same coordinates | Points to a specific deployment or a `VALIDATED` deployment |

Publishers can configure the Portal's repository download endpoint in Maven/Gradle, then resolve dependencies from the validated deployment. After testing finishes, publish that exact deployment if all conditions pass. This tests the exact validated release artifact set rather than relying on a separate SNAPSHOT build.

Refer to [Manually Testing a Deployment Bundle in Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle).

## 10. Recommended CI Workflows

### 10.1. Feature Branches and Pull Requests

```mermaid
flowchart TD
    A["Feature / Pull Request"] --> B["Compile + unit test"]
    B --> C{"Pass?"}
    C -- "No" --> D["Fix bugs"]
    C -- "Yes" --> E["Review / merge"]
```

Do not grant signing keys or publishing tokens to untrusted pull requests. If artifacts need to be built for testing, use temporary pipelines or test repositories with restricted permissions.

### 10.2. SNAPSHOT-Publishing Integration Branch

```mermaid
flowchart TD
    A["Merge to main"] --> B["Build + test + static analysis"]
    B --> C{"Quality gate pass?"}
    C -- "No" --> D["Stop pipeline"]
    C -- "Yes" --> E["Publish -SNAPSHOT version"]
    E --> F["Consumer integration / smoke test"]
    F --> G["Record commit + build ID + snapshot metadata"]
```

The snapshot repository can be an internal repository or Central Portal Snapshots once the namespace has permissions enabled. Do not treat publish success as proof a release passed Portal validation.

### 10.3. Release Tag

```mermaid
flowchart TD
    A["Release tag / fixed version"] --> B["Clean build + full test"]
    B --> C["POM + JAR + Sources + Javadoc"]
    C --> D["Sign + checksum + inventory"]
    D --> E["Central Portal release upload"]
    E --> F["Portal validation"]
    F --> G{"VALIDATED?"}
    G -- "No" --> H["Fix bugs / create new candidate"]
    G -- "Yes" --> I["Manual consumer verification"]
    I --> J["Publish deployment"]
    J --> K["Verify Maven Central"]
```

The release flow uses a fixed version and a validated deployment. Post-publish, do not overwrite the same GAV; if a bug is found, create a new version per versioning policy and notify consumers.

## 11. Rules for Transitioning from SNAPSHOT to Release

When the project is ready to release, do not manually rename a SNAPSHOT file to pass it off as a release. Execute an explicit versioning and release build process:

1. Identify the reviewed commit and choose the release version, e.g. from `1.5.0-SNAPSHOT` to `1.5.0`.
2. Update the version in the POM or Gradle project configuration.
3. Verify dependencies no longer contain unintended SNAPSHOT references.
4. Run a clean build and full validation on the release source.
5. Generate release artifacts and metadata, sign, and verify checksums.
6. Upload into the release flow, resolve validation, and publish.
7. Record provenance linking the release version to commit, build ID, and fingerprint.
8. Bump the next development version, e.g. `1.6.0-SNAPSHOT`.

If the workflow needs to guarantee the tested binary is the exact published binary, retain the release candidate bundle and use the validated deployment manual testing mechanism. Do not rebuild with different source or dependencies after checking a candidate without re-running validation.

## 12. Common Incidents

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Consumer does not receive new SNAPSHOT | Maven update policy or Gradle changing cache TTL not expired | Use Maven `-U` or Gradle `--refresh-dependencies`; check metadata |
| Maven downloads wrong timestamped build | Snapshot metadata not updated or stale cache | Check `maven-metadata.xml` and repository manager |
| Gradle still uses old binary | Changing module cache still valid or offline build | Check TTL, disable offline, and refresh dependencies |
| SNAPSHOT publish rejected | Namespace lacks SNAPSHOT enabled or wrong endpoint/credentials | Enable SNAPSHOT in Portal and check repository URL/token |
| Sent SNAPSHOT to release validation | Used wrong release bundle flow | Use Portal Snapshots route or appropriate snapshot repository |
| Portal validation reports `version cannot be a SNAPSHOT` | Sent SNAPSHOT through standard release validation flow | Use a supported snapshot publishing endpoint/plugin |
| Release has SNAPSHOT dependency | POM or Gradle metadata pulls in unstable build | Replace with verified release dependency before publishing |
| Release candidate differs from tested binary | Rebuilt after verification or dependency/toolchain changed | Keep candidate artifact, verify provenance, and rerun validation if binary changed |
| SNAPSHOT disappeared | Snapshot repository cleaned up old data per retention policy | Publish a new build or use a release version if stable |
| Production consumer depends on SNAPSHOT | Mutable dependency and caches make results non-reproducible | Switch to a verified release version |

## 13. Checklist Before Publishing SNAPSHOTs

- [ ] Version has `-SNAPSHOT` suffix fitting its purpose.
- [ ] Appropriate snapshot repository chosen and permissions enabled if using Central Portal.
- [ ] Compile, unit tests, and basic quality gates pass.
- [ ] POM/Gradle metadata has accurate GAV and dependencies.
- [ ] Artifact contains required classes/resources and no secrets.
- [ ] Test consumer resolves from the right repository.
- [ ] Maven/Gradle cache policy matches update cadence.
- [ ] Commit SHA, build ID, timestamp, and repository URL recorded.
- [ ] Consumers understand this is a mutable test build with a retention limit.

## 14. Checklist Before Publishing Releases

- [ ] Fixed release version, no `-SNAPSHOT` suffix.
- [ ] Source commit/tag reviewed and frozen.
- [ ] No unintended SNAPSHOT dependencies remain.
- [ ] Full tests, static analysis, and compatibility checks passed.
- [ ] POM and metadata have accurate GAV, license, SCM, developer, and dependencies.
- [ ] Main JAR, Sources JAR, and Javadoc JAR have proper contents.
- [ ] Signatures and checksums valid; fingerprint verified.
- [ ] Bundle accepted by Portal validation.
- [ ] Release candidate verified with a consumer if required by workflow.
- [ ] Correct deployment published.
- [ ] Maven/Gradle consumer resolves from public repository.
- [ ] Provenance, deployment ID, and release notes saved.

## 15. Exercises and Self-Assessment Questions

### Exercise 1 — Analyzing Maven Snapshot Metadata

Given dependency `com.example:report-core:1.5.0-SNAPSHOT` and two deploys. Read a hypothetical `maven-metadata.xml` containing a new timestamp/build number. Identify the physical filename Maven will resolve and explain why consumers still declare the base SNAPSHOT version.

### Exercise 2 — Configuring Maven and Gradle

Create a test library project. Configure Maven `snapshotRepository` and Gradle Maven Publish repository pointing to a snapshot repository. Publish twice under the same base version. Inspect timestamp metadata and confirm a consumer receives the new build after refreshing.

### Exercise 3 — Investigating Caches

One developer machine sees build 7 while another sees build 8 for the same SNAPSHOT GAV. Identify Maven `updatePolicy`, Gradle changing module TTL, offline mode, and repository metadata that need checking. Propose how to make CI fetch new snapshots without forcing every developer to re-download dependencies on every build.

### Exercise 4 — Designing Release Gates

Sketch a CI pipeline with two paths: publishing SNAPSHOTs for the integration branch and publishing releases for tags. Specify the tests, metadata, signing, checksums, Portal validation, consumer verification, and provenance evidence to record on each path.

### Exercise 5 — Using Validated Deployment to Test a Release

A release bundle reached `VALIDATED` state yet is not published. Describe how to configure a Maven or Gradle consumer to download artifacts from the Portal manual testing endpoint, run smoke tests, and then publish that exact tested deployment.

### Self-Assessment Questions

1. Why can the same SNAPSHOT GAV point to different contents?
2. What roles do timestamp and build number play in Maven snapshot metadata?
3. How do Maven `updatePolicy` and Gradle changing module caching affect consumers?
4. Why does a successful SNAPSHOT publish not equal passing release validation?
5. Which namespace prerequisite does Central Portal Snapshots require before publishing?
6. How do release versions differ from SNAPSHOTs in immutability and reproducibility?
7. Why should SNAPSHOTs not be used as production dependencies?
8. How does validated deployment manual testing differ from Portal Snapshots?
9. What must be checked before transitioning from SNAPSHOT to release?
10. If a binary changes after verifying a release candidate, what must be done before publishing?

SNAPSHOTs help development teams integrate quickly and receive continuous feedback. Releases require fixed versions, artifacts with clear provenance, accurate metadata, verified signatures, and thorough validation. Designing two separate flows with appropriate quality gates accelerates development while preserving the trustworthiness of libraries distributed via Maven Central.

## 16. Official References

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): enabling namespace SNAPSHOTs, publishing with Maven/Gradle, snapshot endpoints, and consumption.
- [Sonatype — Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/): distinguishing Portal Snapshots from release validation and manual testing.
- [Sonatype — Manually Testing a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle): using a `VALIDATED` bundle in Maven/Gradle before publishing.
- [Apache Maven — Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): timestamp, build number, and `snapshotVersions` metadata.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `updatePolicy` and `checksumPolicy` for repositories.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependencies, cache TTL, and refreshing dependencies.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): configuring publications and Maven repositories.

Portal policies, retention durations, and plugin versions are subject to change. Before an actual release, cross-check current Sonatype and Gradle documentation; do not treat SNAPSHOT results as a substitute for release validation.
