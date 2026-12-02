# Distinguishing Maven Central Release Repository from Central Portal Snapshots Service

When releasing JVM libraries, development teams often need two types of versions: a stable build for applications to depend on long-term, and an in-development build for other teams to test features or verify bug fixes. Maven calls the second type **SNAPSHOT**. However, a `-SNAPSHOT` version is not published through Maven Central's regular release flow. Central Publisher Portal provides a separate repository service for snapshots at `https://central.sonatype.com/repository/maven-snapshots/`.

The Maven Central release repository and Central Portal Snapshots belong to the same Maven ecosystem yet serve two purposes and carry different guarantees. Releases are checked through the Portal's publish process and are immutable once public. Snapshots serve pre-release testing, can be updated under the same version, do not undergo Portal validation, and are cleaned up after a period of time (currently 90 days).

This lesson belongs to the **SNAPSHOT and release** chapter of the JVM library management and publishing to Maven Central curriculum. The focus is on distinguishing the release repository from the Central Portal Snapshots service, enabling snapshot permissions for a namespace, configuring publish and consume with Maven/Gradle, and choosing the right version type for each development stage.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the purpose of release versions and snapshot versions in Maven.
2. Distinguish the Maven Central release repository from the Central Portal Snapshots repository.
3. Explain why versions ending in `-SNAPSHOT` cannot be sent through the release validation flow.
4. Enable SNAPSHOT publish permissions for a namespace in the Central Publisher Portal.
5. Configure Maven to deploy snapshots to the separate endpoint and releases via the Portal.
6. Configure Gradle Maven Publish to publish and resolve snapshots.
7. Explain snapshot timestamped versions, metadata, and update behavior.
8. Assess risks from snapshots being mutable and cleaned up after 90 days.
9. Choose a snapshot, release candidate, or release version suited to the testing objective.

## 2. Releases and SNAPSHOTs Differ in Guarantees

Maven uses the `-SNAPSHOT` suffix to denote an in-development version. For example, `1.4.0-SNAPSHOT` is the development version prior to releasing `1.4.0`.

| Attribute | Release on Maven Central | Central Portal Snapshots |
| --- | --- | --- |
| Version example | `1.4.0`, `2.1.3` | `1.4.0-SNAPSHOT` |
| Purpose | Distribute published stable builds | Share development builds for testing |
| Repository | Maven Central release repository | Dedicated Central Portal Snapshots repository |
| Consumption URL | `https://repo.maven.apache.org/maven2/` (typically used via `mavenCentral()`) | `https://central.sonatype.com/repository/maven-snapshots/` |
| Publish flow | Bundle, validation, then publish via Central Publisher Portal | Maven-compatible deploy to snapshot endpoint |
| Portal Validation | Yes | No |
| Can update same version | No; public releases are immutable | Yes; snapshots are designed to be overwritten |
| Retention period | Per Maven Central policy | Currently cleaned up after 90 days |
| Suitability | Production dependencies and official releases | Integration testing, testing bug fixes, or in-development features |

The release repository only holds released versions. Maven Central guarantees that public release components do not have their contents altered under the same coordinates. The snapshot repository is a separate service and does not carry that same stability guarantee. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) and [Apache Maven — Central Repository Upload Guide](https://maven.apache.org/repository/guide-central-repository-upload.html).

### 2.1. Example of the Same Library Across Two Stages

Suppose the telemetry library has coordinates:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
```

During development, the team publishes:

```text
com.acme.platform:telemetry-core:1.4.0-SNAPSHOT
```

Consumers test new features without changing versions after every build. Once code is stable and reviewed by the team, release:

```text
com.acme.platform:telemetry-core:1.4.0
```

The two versions are two different coordinates. Release `1.4.0` does not automatically become a snapshot or vice versa. A snapshot is only a test input; to release officially, you must create a release version, rebuild, run validation, and publish via the Central Publisher Portal.

### 2.2. Do Not Send SNAPSHOTs into the Release Validation Flow

If a POM contains version `1.4.0-SNAPSHOT` yet is sent as a Central release bundle, the Portal will reject it with an error similar to `version cannot be a SNAPSHOT`. This indicates the wrong publishing path was chosen. Renaming the JAR file or editing the deployment name does not solve it; you must send the snapshot to the separate snapshot repository or switch to a release version if ready to release. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 3. Central Portal Snapshots Is a Separate Repository

Endpoint for publishing and consuming snapshots:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

This is a Maven-compatible repository provided by the Central Publisher Portal for `-SNAPSHOT` versions. The endpoint is not the release repository address `https://repo.maven.apache.org/maven2/` and is not an artifact search page. Consumers must declare the snapshot repository in Maven or Gradle configuration to resolve these versions.

Central Portal Snapshots has key properties:

- Dedicated solely to snapshot versions per Maven rules.
- Snapshots can be republished under the same version coordinates.
- Does not perform component validation like release deployments.
- Snapshots are cleaned up after a period of time, currently 90 days.
- Does not carry the immutability guarantee of public releases on Maven Central.

Because it does not go through validation, a snapshot does not replace release verification steps. Publishers are responsible for build quality, coordinates, signatures, and testing before sharing.

## 4. Enabling SNAPSHOT Permissions for a Namespace

Before publishing, the namespace must be registered and verified on the Central Publisher Portal. Then:

1. Sign in to the Central Publisher Portal.
2. Open the **Namespaces** page.
3. Find the namespace the project will use, e.g. `com.acme.platform`.
4. Open the namespace's three-dots menu.
5. Select **Enable SNAPSHOTs**.
6. Confirm the action.
7. Verify the badge indicating SNAPSHOT publishing is enabled.

This permission is enabled per namespace. If the namespace is not yet verified or snapshot publishing is not yet enabled, deploy requests may be rejected. Do not assume every namespace already permits snapshots; check status in the Portal before configuring pipelines. [Sonatype — Enable SNAPSHOT Releases For Your Namespace](https://central.sonatype.org/publish/publish-portal-snapshots/).

### 4.1. Namespace and GAV Must Still Be Consistent

Snapshots still use GAVs just like release components. If a publisher has permissions for namespace `com.acme.platform`, the snapshot's `groupId` must fall within the permitted scope. A version with the `-SNAPSHOT` suffix does not expand publish permissions and does not substitute for namespace verification.

Example:

```text
com.acme.platform:telemetry-core:1.4.0-SNAPSHOT
com.acme.platform:telemetry-json:1.4.0-SNAPSHOT
```

If a pipeline uses a `groupId` outside the granted namespace, enabling SNAPSHOTs will not fix authorization errors. Check the account, namespace permissions, and coordinates before submitting.

## 5. How Maven Stores Snapshot Versions

In the POM, consumers declare a human-readable version:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0-SNAPSHOT</version>
</dependency>
```

Maven repositories typically store snapshot deploys using timestamped filenames to distinguish each build. Illustrative example:

```text
telemetry-core-1.4.0-20261130.083015-4.jar
telemetry-core-1.4.0-20261130.141230-5.jar
maven-metadata.xml
```

`maven-metadata.xml` maps version `1.4.0-SNAPSHOT` to the latest snapshot timestamp/build number. Consumers still declare `1.4.0-SNAPSHOT`; Maven reads metadata to select the appropriate timestamped artifact.

This explains why the same dependency version can return different bytes after a new publish. A build today may resolve a newer timestamp than a build yesterday. Snapshots are unsuitable if the system requires immutable dependencies and strictly reproducible builds.

## 6. Publishing Snapshots with Maven

There are two main ways described by Sonatype:

- Use `central-publishing-maven-plugin` version `0.7.0` or newer; the plugin recognizes `-SNAPSHOT` versions and sends them to the right snapshot endpoint automatically.
- Use a compatible Maven Deploy Plugin with `distributionManagement` specifying `snapshotRepository` as the Central Portal Snapshots endpoint.

### 6.1. Configuring distributionManagement

In `pom.xml`:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Configure credentials in `settings.xml` with server ID matching `central-portal-snapshots`:

```xml
<settings>
  <servers>
    <server>
      <id>central-portal-snapshots</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Use a Portal user token generated from the Central Publisher Portal, not your account login password. Keep tokens in a secret manager or protected settings file; do not commit them to the repository. [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

When the project's version ends in `-SNAPSHOT`, run:

```bash
mvn -B clean deploy
```

Maven Deploy Plugin will deploy to `snapshotRepository` instead of the release repository. For release versions, Maven uses `repository` if configured accordingly; Central release publishing is currently done through the Central Publisher Portal flow.

### 6.2. Using Central Publishing Maven Plugin

Central Publishing Maven Plugin supports snapshots directly starting from version `0.7.0`. For snapshot versions, the plugin automatically uploads components to the right snapshot location. The plugin also supports `centralSnapshotsUrl` to specify a custom URL; if omitted, the plugin falls back to Maven's `distributionManagement` configuration.

Current plugin configuration example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <centralSnapshotsUrl>https://central.sonatype.com/repository/maven-snapshots/</centralSnapshotsUrl>
      </configuration>
    </plugin>
  </plugins>
</build>
```

In `settings.xml`, declare a server with ID matching `publishingServerId`:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

When both `centralSnapshotsUrl` and `publishingServerId` are configured, the plugin uses this URL for snapshots and reads credentials from the specified server ID. If `centralSnapshotsUrl` is omitted, the plugin uses the snapshot repository in the POM's `distributionManagement`. Therefore, ensure the server ID in `settings.xml` matches the configuration in use. Version `0.12.0` is the version published in Sonatype documentation at the time of writing; pin a version tested by your project. Do not put tokens directly in the POM.

The plugin supports both snapshots and releases, yet the two version types go to two different targets. Do not configure the snapshot endpoint as `centralBaseUrl` to replace the release Portal endpoint; use `centralSnapshotsUrl` for snapshots. [Sonatype — Maven Plugin Configuration](https://central.sonatype.org/publish/publish-portal-maven/).

### 6.3. Snapshots Do Not Run Release Validation

When deploying `-SNAPSHOT`, Central Portal does not create a release deployment waiting for `VALIDATED` and `PUBLISHED`. Snapshots go through a `mvn deploy`-compatible API and do not perform component validation. Therefore, do not use `autoPublish` or `waitUntil=published` as criteria confirming a snapshot passed release checks.

If you want to test a release bundle that passed validation before making it public, use the manual testing feature of a `VALIDATED` deployment. That is a different flow from the snapshot repository. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 7. Publishing Snapshots with Gradle

Sonatype currently provides a Maven repository-compatible snapshot endpoint. You can use the Gradle Maven Publish Plugin to deploy snapshots to that endpoint. Groovy DSL example:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = '1.4.0-SNAPSHOT'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'centralPortalSnapshots'
            url = uri('https://central.sonatype.com/repository/maven-snapshots/')

            credentials {
                username = System.getenv('CENTRAL_SNAPSHOT_USERNAME')
                password = System.getenv('CENTRAL_SNAPSHOT_PASSWORD')
            }
        }
    }
}
```

`CENTRAL_SNAPSHOT_USERNAME` and `CENTRAL_SNAPSHOT_PASSWORD` are Portal user token credentials loaded from CI's secret manager. Do not store real credentials in `build.gradle` or commit `gradle.properties` containing secrets.

Publish:

```bash
./gradlew publish
```

If the project has multiple publications or repositories, configure the specific task/repository to avoid sending the wrong artifacts. With Gradle Kotlin DSL, the equivalent structure is:

```kotlin
publishing {
    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.environmentVariable("CENTRAL_SNAPSHOT_USERNAME").orNull
                password = providers.environmentVariable("CENTRAL_SNAPSHOT_PASSWORD").orNull
            }
        }
    }
}
```

Sonatype does not yet provide an official Gradle plugin to publish releases directly through the Central Publisher Portal; the snapshot docs instruct using the Maven Publish Plugin for the snapshot endpoint. For releases, choose the Central Portal Maven plugin/API or a suitable community plugin and evaluate support yourself. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) and [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/).


## 8. Consuming Snapshots with Maven

In the consuming project, declare the separate repository:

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
```

`updatePolicy` makes Maven check snapshot metadata more frequently. For typical consuming projects, you can choose `daily` or a value matching publish frequency to balance freshness and repository load. `always` is useful when continuously testing new builds during development.

Declare the dependency:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0-SNAPSHOT</version>
</dependency>
```

You can force Maven to check for new snapshots using:

```bash
mvn -U test
```

Do not declare the snapshot repository for release dependencies unnecessarily. Disabling releases in the snapshot repository prevents Maven from looking for release versions in a snapshot-only source.

## 9. Consuming Snapshots with Gradle

Declare Central Portal Snapshots in `repositories` and restrict which modules are looked up in this repository:

```groovy
repositories {
    maven {
        name = 'CentralPortalSnapshots'
        url = uri('https://central.sonatype.com/repository/maven-snapshots/')

        content {
            includeModule('com.acme.platform', 'telemetry-core')
        }
    }

    mavenCentral()
}
```

Dependency:

```groovy
dependencies {
    implementation 'com.acme.platform:telemetry-core:1.4.0-SNAPSHOT'
}
```

`includeModule` restricts the snapshot repository to be queried only for that module; other dependencies continue resolving from Maven Central or configured repositories. When you need to refresh the dependency cache to fetch a new snapshot, run:

```bash
./gradlew --refresh-dependencies test
```

Snapshots can change over time, so resolution results may differ between two builds. For builds needing reproducibility, record the commit/tag and checksum of the artifact used, or move to a fixed release version once testing completes.

## 10. Controlling Caches and Reproducibility

Snapshots are designed to be updated. Therefore, consumers must understand three cache layers:

- **Repository metadata:** `maven-metadata.xml` points to the latest timestamped snapshot.
- **Local build tool cache:** Maven/Gradle may retain downloaded metadata or artifacts.
- **Repository proxy/cache:** Nexus, Artifactory, or other proxies may cache an old snapshot build under their own policies.

If a publisher already deployed a new snapshot yet consumers still receive an old build, check in order:

1. Confirm the new snapshot is present at the Central Portal Snapshots endpoint.
2. Check that `maven-metadata.xml` has the new timestamp/build number.
3. Run `mvn -U` or `gradle --refresh-dependencies`.
4. Check whether a repository manager caches snapshots with its own update policy.
5. Verify the dependency declares the exact `groupId`, `artifactId`, and `-SNAPSHOT` version.

Do not wipe caches immediately before knowing which source is returning stale metadata; first inspect the endpoint and metadata to distinguish an unsuccessful publish from an unrefreshed cache.

### 10.1. Snapshots Are Unsuitable for Production

Do not use `-SNAPSHOT` as a production dependency because:

- The same GAV can return different contents over time.
- A rebuild may resolve a new artifact without any POM change.
- Snapshots may be cleaned up after 90 days.
- Snapshots do not pass release flow validation.
- Auditing, rollback, and version traceability are harder than with immutable releases.

If production needs a bug fix, publish a new release version after completing testing and the publishing workflow.

## 11. Release Candidate, Snapshot, and Release

Not every non-public build has to use `-SNAPSHOT`. Distinguish:

| Version Type | Example | Purpose | Distribution Path |
| --- | --- | --- | --- |
| Snapshot | `1.4.0-SNAPSHOT` | Changing builds, continuous testing | Central Portal Snapshots or private snapshot repository |
| Release candidate | `1.4.0-rc1` | Freeze a release candidate for testing | Can be handled as a non-`-SNAPSHOT` version per release workflow; or use validated deployment manual testing |
| Release | `1.4.0` | Official release | Central Publisher Portal release flow |

The `-SNAPSHOT` suffix has special meaning in Maven. A version `1.4.0-rc1` does not end with this suffix, so it is not automatically treated as a snapshot. However, the team must still comply with Central's versioning policy, validation, and publishing requirements.

If you need to share a build already validated by the Portal without making it public yet, the manual testing feature of a validated deployment may fit better than the snapshot repository. This feature lets consumer builds reference files from a specific deployment or a `VALIDATED` deployment. It preserves the contents of the inspected bundle while the team verifies before publishing. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 12. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Release validation reports `version cannot be a SNAPSHOT` | Sent `-SNAPSHOT` into release bundle flow | Publish to snapshot endpoint or switch version to a release when ready |
| Snapshot publish gets 401/403 | Wrong/expired Portal token, namespace lacks SNAPSHOTs enabled, or wrong permissions | Check user token, namespace status, and publisher permissions |
| Snapshot not found by consumer | Not yet published, wrong endpoint, wrong GAV, or repository not declared | Check URL, metadata, and dependency coordinates |
| Maven still uses old snapshot | Metadata/local cache/proxy repository not updated | Run `mvn -U`, check `updatePolicy` and proxy cache |
| Gradle still uses old snapshot | Dependency cache not refreshed | Run `gradle --refresh-dependencies` and check repository order |
| Snapshot disappears after some time | Current snapshot cleanup policy is 90 days | Republish if still needed, or publish a fixed release |
| Consumer cannot find release via snapshot endpoint | Snapshot repository has releases disabled | Use Maven Central release repository for release versions |
| Snapshot sent via release API fails | Incompatible endpoint and publishing flow | Use the separate snapshot repository endpoint |

### 12.1. Distinguishing Snapshot Publish from Manual Testing Deployment

Both approaches serve testing goals yet differ:

- **Central Portal Snapshots:** publisher deploys a `-SNAPSHOT` version to the separate repository; no component validation and snapshots can be overwritten.
- **Manual testing deployment:** publisher builds a release bundle, Portal validation succeeds, and consumers temporarily resolve artifacts from the `VALIDATED` deployment prior to publication.

If you need to test a continuously changing build, use snapshots. If you need to test the exact release artifact that passed validation before clicking Publish, use a manual testing deployment.

## 13. Practical Exercise: Publishing and Consuming the Same Library

**Context:** Team Acme develops `com.acme.platform:telemetry-core`. The namespace is verified. The team wants to share development builds with the integration team, then publish an official release.

### Part A — Enable and Publish Snapshot

1. Open namespace `com.acme.platform` in the Central Publisher Portal.
2. Turn on **Enable SNAPSHOTs** and confirm the badge appears.
3. Set the project version to `1.4.0-SNAPSHOT`.
4. Configure Maven `snapshotRepository` to `https://central.sonatype.com/repository/maven-snapshots/`.
5. Load the Portal user token from the secret manager.
6. Run `mvn clean deploy`.
7. Inspect `maven-metadata.xml` and the timestamped snapshot at the endpoint.

### Part B — Consume Snapshot

1. Add the Central Portal Snapshots repository to the consumer's `pom.xml`.
2. Declare dependency `1.4.0-SNAPSHOT`.
3. Run `mvn -U test`.
4. Publish a new snapshot under the same version.
5. Re-run the consumer and verify metadata/artifacts refreshed.

### Part C — Transition to Release

1. Freeze source code and create a release tag.
2. Change version from `1.4.0-SNAPSHOT` to `1.4.0`.
3. Build sources/Javadoc, sign artifacts, and generate checksums.
4. Use Central Publishing Maven Plugin/Portal release flow.
5. Wait for validation, review, and publish.
6. Create a consumer test using release version `1.4.0` from the Maven Central release repository.
7. Record the release GAV and commit SHA for traceability.

### Review Questions

1. Why cannot `1.4.0-SNAPSHOT` be published using the release validation flow?
2. Why does a namespace need Enable SNAPSHOTs turned on?
3. Do the snapshot repository and release repository share the same URL?
4. Why can the same snapshot version return different artifacts at two different times?
5. Which metadata helps Maven select the latest timestamped snapshot?
6. Why does Central Portal Snapshots not replace release validation?
7. When a consumer receives a stale snapshot, which cache layers should be checked?
8. If you want to test an exact `VALIDATED` bundle before making it public, should you use the snapshot repository or a manual testing deployment?
9. Why should snapshots not be used as production dependencies?
10. After releasing `1.4.0`, can you replace the contents of that same GAV with a new snapshot?

**Suggested Answers:**

| Question | Answer |
| --- | --- |
| 1 | The Central release flow only accepts release versions; versions ending in `-SNAPSHOT` are dedicated to the snapshot repository. |
| 2 | A namespace must be explicitly permitted for snapshot publishing in the Portal before deploying. |
| 3 | No. Releases use Maven Central; snapshots use the `https://central.sonatype.com/repository/maven-snapshots/` endpoint. |
| 4 | Snapshots are designed to be overwritten; metadata can point to a newer timestamped build. |
| 5 | `maven-metadata.xml`. |
| 6 | Snapshots do not perform component validation and lack release immutability guarantees. |
| 7 | Repository metadata, local Maven/Gradle cache, and repository proxy cache. |
| 8 | Manual testing deployment for a `VALIDATED` bundle. |
| 9 | Because contents can change and snapshots are cleaned up per retention policy. |
| 10 | No. Public releases are immutable; fixing bugs requires a new release version. |

## 14. Checklist Before Choosing a Repository

**If publishing SNAPSHOT:**

- [ ] Namespace verified and Enable SNAPSHOTs turned on.
- [ ] Version ends with `-SNAPSHOT`.
- [ ] Publish URL is `https://central.sonatype.com/repository/maven-snapshots/`.
- [ ] Maven/Gradle uses proper credentials and secret manager.
- [ ] Consumers declared the separate snapshot repository.
- [ ] Team understands snapshots can be overwritten, skip validation, and are cleaned up after 90 days.
- [ ] Not using snapshot as a stable production version.

**If publishing release:**

- [ ] Version does not end with `-SNAPSHOT`.
- [ ] GAV is within a verified namespace and publisher has permissions.
- [ ] POM, sources/Javadoc, signatures, and checksums meet requirements.
- [ ] Uses Central Publisher Portal release flow.
- [ ] Validation reviewed and monitored until `PUBLISHED`.
- [ ] Consumers use the Maven Central release repository and fixed version.

## 15. Official References

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): enabling snapshots per namespace, publishing via Maven plugin or deploy plugin, consuming via Maven/Gradle, retention, and validation.
- [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): differences between snapshot publishing and release deployment; manual testing of validated deployments.
- [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, `centralSnapshotsUrl`, and snapshot support from version 0.7.0.
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): generating user tokens for publishing.
- [Sonatype — Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle publishing support status for releases.
- [Apache Maven — Central Repository Upload Guide](https://maven.apache.org/repository/guide-central-repository-upload.html): release requirements and immutability.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): configuring repositories and publishing Maven-compatible artifacts.

GAVs, tokens, timestamps, and namespace names in this lesson are examples. In real implementations, verify the namespace has SNAPSHOTs enabled, use a protected Portal user token, and cross-check Sonatype documentation alongside the plugin version pinned in the pipeline.
