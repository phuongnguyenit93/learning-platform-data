# Distinguishing Mutable Test Builds from Immutable Releases

During JVM library development, a team often needs to publish a build for other applications to test before an official release. Maven uses the **-SNAPSHOT** suffix to denote this type of development version. Subsequent publishes can replace the contents of the same SNAPSHOT version, allowing consumers to keep using stable coordinates while the source code changes. Conversely, a release such as **1.6.0** is a published version and must preserve its exact contents after publication.

With Maven Central, these two types also follow two different paths: SNAPSHOTs are distributed through the Central Portal's snapshot repository, whereas releases go through the regular validation and publication workflow. Teams need to understand the differences in versions, metadata, retention, verification, and how consumers refresh caches to avoid mistakenly using a test artifact as a stable release.

This lesson belongs to the **SNAPSHOT and release** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module and focuses on how to select versions, publish, and consume the right type of artifact.

## 1. SNAPSHOT and Release Solve Two Different Needs

| Characteristic | SNAPSHOT | Release |
| --- | --- | --- |
| Purpose | Share an in-development build for integration and testing. | Distribute an approved version to users. |
| Versioning convention | Ends with the **-SNAPSHOT** suffix, e.g. `1.6.0-SNAPSHOT`. | Fixed version, does not end with **-SNAPSHOT**, e.g. `1.6.0`. |
| Contents | Can be republished and updated over time. | Cannot be modified/overwritten after being published to Maven Central. |
| Storage mechanism | Repository metadata points to the latest timestamped/build-numbered snapshot. | Each version is a fixed release coordinate. |
| Validation on Central Portal | The SNAPSHOT flow does not run component validation. | Release bundles go through validation before publishing. |
| Retention period | Snapshots on Central Portal are currently cleaned up after 90 days. | Published releases are retained per repository policy; there is no automatic cleanup lifecycle like SNAPSHOTs. |
| Consumers | Developers, CI, and integration teams testing changes. | Production applications or users requiring a stable version. |
| Reliability level | Can change between two resolutions; specific build must be recorded when investigating. | Version coordinates uniquely identify the same published contents. |

For example, the same library can progress through these versions:

~~~text
1.6.0-SNAPSHOT    In-development build, can be published multiple times
1.6.0             Official release
1.7.0-SNAPSHOT    Next development branch
1.7.0             Next release
~~~

Maven treats SNAPSHOT as a pre-release development version. When release `1.6.0` is created, teams typically transition the project version from `1.6.0-SNAPSHOT` to `1.6.0`, then bump the development version to `1.7.0-SNAPSHOT`.

Do not use SNAPSHOTs for production dependencies if the application needs stable and reproducible behavior. A build today and a build next week both declaring `1.6.0-SNAPSHOT` may download two different contents.

## 2. Why Are Releases Immutable While SNAPSHOTs Can Change?

A release is a commitment to consumers: the same GAV must represent the same artifact. If a team overwrote the JAR at coordinate `1.6.0`, users could receive different contents depending on download time or caching. This breaks build reproducibility, incident investigation, and checksum/signature verification.

Therefore, Maven Central does not allow modifying or overwriting a published component. If a bug is discovered in release `1.6.0`, the remedy is to fix the source, test, and release a new version such as `1.6.1`. Do not upload a different JAR under the same GAV `1.6.0`.

SNAPSHOTs serve a different purpose. Consumers want to pull the latest build of a development branch without editing dependency versions after every build. The repository updates metadata to point to the new snapshot build. This is convenient for continuous integration, yet also means:

- Two resolutions of the same SNAPSHOT version may download two different binaries.
- Build caches or local repositories may retain an older build.
- A test passing today does not guarantee the same dependency produces identical results tomorrow.
- If a bug needs to be reproduced, you must record the actual snapshot's timestamp/build number or checksum.

**Do not use the same SNAPSHOT version as a release milestone.** Once a binary is chosen as a release candidate, create a dedicated release version, rerun verification checks, and publish via the release flow.

## 3. How Maven Represents Timestamped Snapshots

In a project's POM, developers typically declare the base version:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>retry-client</artifactId>
<version>1.6.0-SNAPSHOT</version>
~~~

When deploying to a snapshot repository, Maven typically creates a version with a timestamp and build number. Illustrative example:

~~~text
Base version:       1.6.0-SNAPSHOT
Timestamp:          20261130.091530
Build number:       4
Resolved version:   1.6.0-20261130.091530-4
~~~

Files in the repository may be named:

~~~text
retry-client-1.6.0-20261130.091530-4.jar
retry-client-1.6.0-20261130.091530-4.pom
~~~

The directory path still uses the base version:

~~~text
com/acme/platform/retry-client/1.6.0-SNAPSHOT/
~~~

Inside that directory, repository metadata describes the timestamp/build number and the mapping between each classifier/extension and the actual version. The key metadata file is **maven-metadata.xml**.

Condensed example:

~~~xml
<metadata>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261130.091530</timestamp>
            <buildNumber>4</buildNumber>
        </snapshot>
        <snapshotVersions>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.6.0-20261130.091530-4</value>
                <updated>20261130091530</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.6.0-20261130.091530-4</value>
                <updated>20261130091530</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
~~~

This is an illustrative example of metadata structure; actual values are generated by the repository and may include separate entries for sources, Javadoc, or other classifiers.

When a consumer declares `1.6.0-SNAPSHOT`, Maven reads the metadata to find the current timestamped artifact. Developers normally do not write timestamps/build numbers manually into consumer POMs. The metadata mechanism keeps the base version stable in configuration files while the actual binary is updated on each deploy.

## 4. Enabling SNAPSHOT Publish Permissions for a Namespace on Central Portal

Before publishing SNAPSHOTs to Central Portal, the namespace must have SNAPSHOT permissions enabled separately. A Verified namespace does not mean SNAPSHOT publishing is already enabled.

Steps:

1. Sign in to the Central Publisher Portal with an account that has permission to manage the namespace.
2. Open the Namespaces page.
3. Find the namespace you want to use to publish SNAPSHOTs.
4. Open the namespace's actions menu.
5. Select **Enable SNAPSHOTs**.
6. Confirm the action in the dialog.
7. Verify the badge indicating SNAPSHOT publishing is enabled.

Namespace example:

~~~text
Namespace: com.acme
GroupId:   com.acme.platform
Version:   1.6.0-SNAPSHOT
~~~

The `GroupId` must belong to a verified namespace and the publishing account must have appropriate permissions. If the Enable SNAPSHOTs menu does not appear, check the account, namespace ownership, and organization/namespace permissions before requesting support.

Enabling SNAPSHOTs is a per-namespace setting. There is no need to create a separate namespace for each SNAPSHOT version, and you should not use a `groupId` outside your granted scope just to bypass this setting.

## 5. Publishing SNAPSHOTs with central-publishing-maven-plugin

Central Publishing Maven Plugin supports publishing versions ending in `-SNAPSHOT` directly to the right snapshot location. This feature is available from plugin **0.7.0** and above; use a current version compatible with your project's Maven/JDK and check release notes before upgrading.

Configuration example:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This configuration illustrates the plugin and server ID. Portal credentials are placed in Maven settings, not stored in the POM:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username><!-- Central Portal token username --></username>
            <password><!-- Central Portal token password --></password>
        </server>
    </servers>
</settings>
~~~

The project POM has a SNAPSHOT version:

~~~xml
<version>1.6.0-SNAPSHOT</version>
~~~

Run:

~~~bash
mvn clean deploy
~~~

The plugin detects the SNAPSHOT version and automatically sends the component to the appropriate snapshot location. This is the snapshot publishing flow; it does not create a release deployment bundle for validation the way fixed versions do. Plugin documentation also includes the **centralSnapshotsUrl** option to specify a custom snapshot URL; if not declared, the plugin can fall back to Maven's `distributionManagement` configuration.

If an organization wants to store SNAPSHOTs in a private repository, configure `snapshotRepository` or a repository with snapshots enabled in `distributionManagement`. Do not mistakenly configure a snapshot URL as a release repository.

## 6. Publishing SNAPSHOTs with Maven Deploy Plugin

You can use the standard Maven Deploy Plugin with a snapshot repository in `distributionManagement`. This approach is useful when keeping standard Maven deploy configuration or using a separate repository manager.

POM example:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

The server ID must match a server in Maven settings. Publishing credentials must come from a Portal user token per Central Portal guidelines:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-snapshots</id>
            <username><!-- Central Portal token username --></username>
            <password><!-- Central Portal token password --></password>
        </server>
    </servers>
</settings>
~~~

Once the project version ends in `-SNAPSHOT`, run:

~~~bash
mvn clean deploy
~~~

Maven selects `snapshotRepository` from `distributionManagement`. If the POM has both `repository` and `snapshotRepository`, Maven uses the version suffix to select the corresponding target.

Do not use a public artifact download repository URL such as `repo.maven.apache.org/maven2` as a deploy target. Central Portal's SNAPSHOT destination is:

~~~text
https://central.sonatype.com/repository/maven-snapshots/
~~~

If publishing to a private Nexus/Artifactory instance, use that repository manager's own snapshot repository URL and corresponding credentials; do not use a Portal token for another server unless that server's policy requires it.

## 7. Publishing SNAPSHOTs with Gradle maven-publish

Gradle can publish SNAPSHOTs via the `maven-publish` plugin to Central Portal's snapshot repository.

Kotlin DSL example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.6.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "centralSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")

            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Put the token username/password into Gradle user properties or CI's secret store. Example keys in user-level `gradle.properties`:

~~~properties
centralTokenUsername=TOKEN_USERNAME_FROM_PORTAL
centralTokenPassword=TOKEN_PASSWORD_FROM_PORTAL
~~~

Do not commit real values into the repository's `gradle.properties`. In CI, inject them from protected secrets and do not enable debug modes that could print credentials.

Publish with the task:

~~~bash
./gradlew publish
~~~

The `publish` task sends publications to the declared SNAPSHOT repository. If the project has multiple publications or multiple repositories, check the exact task being executed to avoid publishing the wrong component.

Gradle `maven-publish` uses the Maven repository protocol. This is the right method for a snapshot repository that supports Maven-style publishing; do not confuse it with the Central Publisher API bundle upload used for the release workflow.

## 8. Consuming SNAPSHOTs with Maven

Consumers must declare the snapshot repository and enable snapshots. Releases can be disabled in this repository to avoid using it as a release source.

Consumer POM example:

~~~xml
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
        </snapshots>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-client</artifactId>
        <version>1.6.0-SNAPSHOT</version>
    </dependency>
</dependencies>
~~~

Maven reads snapshot metadata to resolve the timestamped artifact. When a team publishes a new SNAPSHOT build, consumers can pull the new build when checking the repository according to update policy.

To force Maven to re-check SNAPSHOTs instead of using cached builds, run:

~~~bash
mvn -U clean verify
~~~

The `-U` option forces Maven to check for updated snapshots and missing releases. If repository policies or local caches are configured separately, inspect transfer logs to see whether Maven downloaded new metadata or kept using the old artifact.

Do not enable the snapshot repository globally if only one dependency needs a test build. You can use a separate Maven profile to enable the repository for test/integration teams, preventing production builds from accidentally resolving snapshots.

## 9. Consuming SNAPSHOTs with Gradle

Gradle needs a separate snapshot repository declaration. You can restrict the repository to serve only the exact module under test:

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.acme.platform", "retry-client")
        }
    }

    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:retry-client:1.6.0-SNAPSHOT")
}
~~~

The content filter makes Gradle look only for the `retry-client` module in the snapshot repository; other dependencies can still resolve from Maven Central. This limits accidentally pulling an unrelated component from the snapshot source.

When you need to force Gradle to re-check dependencies:

~~~bash
./gradlew clean test --refresh-dependencies
~~~

Depending on cache settings, Gradle may keep resolved metadata/artifacts. If a SNAPSHOT was just updated yet the build still uses the old binary, check the dependency report, repository order, content filters, and cache refresh.

Do not enable `--refresh-dependencies` in every production build unnecessarily; continuous re-downloading increases traffic and makes build results depend on repository state at runtime.

## 10. Inspecting Snapshot Metadata and Identifying the Exact Binary Used

When a test passes or fails with a SNAPSHOT, the actual binary must be identified. You can download metadata from the base version path:

~~~text
https://central.sonatype.com/repository/maven-snapshots/com/acme/platform/retry-client/1.6.0-SNAPSHOT/maven-metadata.xml
~~~

Inspect these fields:

- **timestamp**: time the snapshot was published.
- **buildNumber**: sequence number of the snapshot within the base version.
- **snapshotVersions**: mapping by extension and classifier.
- **value**: timestamped version used for each file type.
- **updated**: time the entry's metadata was updated.

You can download metadata with:

~~~bash
curl --fail --location --show-error   https://central.sonatype.com/repository/maven-snapshots/com/acme/platform/retry-client/1.6.0-SNAPSHOT/maven-metadata.xml
~~~

When writing bug reports or release evidence, do not write only "tested 1.6.0-SNAPSHOT". Record:

| Information | Example |
| --- | --- |
| Base version | `1.6.0-SNAPSHOT` |
| Timestamped version | `1.6.0-20261130.091530-4` |
| Build/CI run | pipeline 8421 |
| Commit | commit hash that built it |
| SHA-256 | digest of the actual JAR |
| Resolution time | timestamp and timezone |
| Consumer | Maven/Gradle version, JDK, and environment |

Maven metadata lets clients automatically resolve the latest build, yet during incident investigation you need to know the exact binary downloaded. Recording checksums and timestamps helps reproduce or compare results.

## 11. SNAPSHOTs on Central Portal Do Not Undergo Release Validation

An important difference: Central Portal does not run component validation on SNAPSHOTs. Therefore, successfully publishing a SNAPSHOT does not prove the bundle satisfies all validation requirements of a release.

Specifically:

- SNAPSHOTs are uploaded to the snapshot repository via a Maven deploy-compatible flow.
- There is no deployment validation workflow like release bundles.
- Consumers can use SNAPSHOTs for integration and testing.
- Snapshots can be updated again and cleaned up after 90 days.
- When releasing a fixed version, the team must still build a complete release bundle and go through validation.

If you need to test a candidate that has passed validation without publishing publicly yet, the Central Publisher API has a feature for manually testing a deployment bundle. Once a bundle reaches `VALIDATED`, consumer builds can configure repository downloads to fetch files from a specific deployment or from any matching validated deployment. This is suitable when verifying an exact release candidate before clicking Publish; it differs from publishing a SNAPSHOT to the snapshot repository.

Do not use SNAPSHOT test results in place of release validation. A SNAPSHOT may contain the latest binary, yet does not prove POM metadata, signatures, and release bundle requirements have passed.

## 12. Transitioning from SNAPSHOT to Release

The version transition process typically follows this cycle:

~~~mermaid
flowchart TD
    A[Develop on 1.6.0-SNAPSHOT] --> B[Publish SNAPSHOT]
    B --> C[Consumer integration test]
    C --> D{Features and API pass?}
    D -- Not yet --> E[Fix source and publish new SNAPSHOT]
    E --> B
    D -- Pass --> F[Freeze source commit and release notes]
    F --> G[Change version to 1.6.0]
    G --> H[Clean build, test, and check POM]
    H --> I[Generate Sources/Javadoc and sign artifacts]
    I --> J[Create release bundle and upload to Portal]
    J --> K[Validation]
    K --> L{Validation passes?}
    L -- No --> M[Fix source/bundle and handle version per policy]
    M --> H
    L -- Yes --> N[Publish release]
    N --> O[Consumer verification]
    O --> P[Set next development version 1.7.0-SNAPSHOT]
~~~

Steps to pay attention to:

1. Freeze the source commit and test results used for the candidate.
2. Update the version from `1.6.0-SNAPSHOT` to `1.6.0`.
3. Verify the POM contains no placeholders or unintended SNAPSHOT dependencies.
4. Perform a clean build in the release environment, generating JAR, Sources/Javadoc, and required signatures.
5. Upload the bundle via Central Publisher Portal, wait for validation, and publish.
6. After `PUBLISHED`, verify the public artifact and run consumer tests.
7. Only after the release is recorded, update the development branch to `1.7.0-SNAPSHOT`.

Do not copy a SNAPSHOT JAR and rename it to a release JAR. A release must be built from the frozen source revision with the release version, verified metadata, and properly signed final files. If a candidate was tested via SNAPSHOT, ensure source commits and input dependencies did not change between candidate and release.

## 13. Avoiding SNAPSHOTs in Production Dependencies

A public release POM with a dependency pointing to a SNAPSHOT can cause production consumers to rely on an artifact that changes or gets cleaned up after 90 days.

Example dependency to audit:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-core</artifactId>
    <version>1.7.0-SNAPSHOT</version>
</dependency>
~~~

Before releasing, check:

- The published POM contains no unintended SNAPSHOT dependencies.
- Dependency management/BOM does not pin a SNAPSHOT version.
- Plugins, extensions, or internal build tools do not automatically inject snapshot dependencies into the POM.
- Transitive dependencies do not pull SNAPSHOTs from a private repository.
- Production consumers do not enable snapshot repositories or test profiles.

You can inspect the dependency tree:

~~~bash
mvn dependency:tree
~~~

In Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

If a SNAPSHOT is found, determine whether the dependency comes from a direct declaration, dependency management, or a transitive dependency. Only release when every required runtime dependency has a stable version resolvable from the repositories consumers are expected to use.

## 14. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| SNAPSHOT publish rejected | Namespace has not enabled SNAPSHOT or account lacks permissions. | Enable SNAPSHOTs in the namespace and check publisher permissions. |
| Maven reports invalid SNAPSHOT version when uploading release bundle | Sent `-SNAPSHOT` version into release validation flow. | Use the snapshot repository or switch to a fixed release version for official release. |
| Consumer still downloads old SNAPSHOT | Local cache or repository metadata not refreshed. | Maven use `-U`; Gradle use `--refresh-dependencies`; check `maven-metadata.xml`. |
| Cannot resolve SNAPSHOT | Consumer did not declare snapshot repository or snapshots are disabled. | Add repository with correct URL and enable snapshots. |
| Snapshot disappears after some time | Old snapshot cleaned up under the 90-day policy. | Republish needed build or move to a release version; do not rely on SNAPSHOTs as long-term storage. |
| Two builds produce different results | Same base version was republished with a different binary. | Record timestamped version, checksum, and commit; use fixed releases when reproducibility is needed. |
| Release rejected due to SNAPSHOT dependency | Release POM references an unstable dependency. | Publish the dependency as a release first or use an existing release version. |
| Used snapshot URL as release repository | Confused publishing flows. | Use release publishing through Portal validation; only use snapshot URL for `-SNAPSHOT` versions. |
| Used Central Search to verify SNAPSHOT | SNAPSHOT repository is not the regular public release/index flow. | Inspect the snapshot repository directly and metadata by GAV. |
| SNAPSHOT test passes yet release validation fails | SNAPSHOT does not undergo component validation. | Check release bundle, POM metadata, signatures, checksums, and artifact layout. |

## 15. Practical Exercise: Choosing the Right Version and Repository

Team Acme is developing the library:

~~~text
com.acme.platform:retry-client
~~~

Scenario:

- The `main` branch is at version `1.6.0-SNAPSHOT`.
- CI publishes a SNAPSHOT whenever a commit is merged.
- The integration team always needs to test the latest build without changing dependency versions.
- When releasing officially, the team wants stable coordinates for long-term production use.
- A developer reports Maven still uses an old JAR even though CI just published a new SNAPSHOT.
- One month later, the team needs to re-investigate a bug encountered with an old SNAPSHOT.

**Questions:**

1. Why is `1.6.0-SNAPSHOT` suitable for the development branch?
2. Which repository must consumers configure and which policy must be enabled?
3. Why might Maven keep using the old JAR?
4. What data needs to be saved to reproduce an issue with an old snapshot?
5. When releasing, which version must the team create and which workflow must it go through?
6. If the old snapshot was cleaned up after 90 days, can the team rely on the Central Portal snapshot repository to re-download it?

**Solution Guide:**

1. SNAPSHOT allows republishing the same base version and having consumers resolve the new build through metadata.
2. Declare the Central Portal Snapshots URL and enable snapshots; disable releases on this repository. You can scope the repository by module.
3. Maven's local repository or repository metadata may not have refreshed per update policy. Use `-U`, check metadata, and check download logs to confirm the actual binary.
4. Record timestamped version, build number, checksum, commit, CI run, resolution time, and consumer environment.
5. Change version to `1.6.0`, clean build/test, inspect POM, generate supplemental artifacts/signatures, upload release bundle, wait for validation, and publish. Then update the development branch to `1.7.0-SNAPSHOT`.
6. Do not expect to. SNAPSHOTs on the Portal are cleaned up after 90 days. For long-term retention, release a fixed version or store artifacts/build evidence in a suitable internal storage system.

## 16. SNAPSHOT and Release Acceptance Checklist

| Item | SNAPSHOT | Release |
| --- | --- | --- |
| Version | Ends with `-SNAPSHOT`. | Fixed version, no `-SNAPSHOT` suffix. |
| Namespace | Verified and SNAPSHOT publishing enabled. | Verified and account has publish permissions. |
| Repository | Central Portal Snapshots or configured snapshot repository. | Central Publisher Portal release workflow. |
| Validation | No component validation on snapshot flow. | Bundle must pass validation. |
| Content mutability | Can republish the same base version. | Cannot overwrite an already published version. |
| Metadata | Snapshot metadata maps base version to timestamp/build number. | Fixed release GAV. |
| Consumer | Enable snapshot repository with proper refresh policy. | Use Maven Central release repository and fixed GAV. |
| Cache | Requires managing update policy/local cache. | Cache can be used stably due to immutable versions. |
| Retention | Snapshots on Central Portal are currently cleaned up after 90 days. | Releases follow Central's retention policy. |
| Evidence | Save commit, timestamped version, checksum, and CI run. | Save GAV, deployment ID, checksums, signatures, validation, and consumer tests. |

SNAPSHOT is a tool for sharing in-development builds; a release is a commitment to distribute a fixed version. Maven metadata helps consumers automatically find new timestamped snapshots, while release versions preserve their contents after publishing. By keeping the two flows clearly separated, teams can integrate continuously while still protecting reproducibility, provenance, and stability of released libraries.

## Official Documents

- [Sonatype – Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — enabling SNAPSHOT per namespace, publishing/consuming with Maven and Gradle, 90-day cleanup, and validation limits.
- [Sonatype – Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — SNAPSHOT support, `centralSnapshotsUrl` configuration, and `distributionManagement`.
- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — how to reference a `VALIDATED` deployment for testing prior to release publishing.
- [Apache Maven – Getting Started](https://maven.apache.org/guides/getting-started/) — meaning of SNAPSHOT and process for transitioning versions to release.
- [Apache Maven – Remote Repositories](https://maven.apache.org/repositories/remote.html) — timestamped snapshots and how consumers resolve metadata.
- [Apache Maven – Repository Metadata](https://maven.apache.org/repositories/metadata.html) — version-level metadata and `snapshotVersions`.
