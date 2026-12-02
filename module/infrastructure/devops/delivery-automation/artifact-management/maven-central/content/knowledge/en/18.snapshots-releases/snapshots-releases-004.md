# Configuring Where to Publish and Where to Download SNAPSHOTs in Maven or Gradle

During JVM library development, teams often need to publish builds that are not yet the final release so other applications can integrate and test. Maven calls these versions **SNAPSHOTs**, typically with the `-SNAPSHOT` suffix. A SNAPSHOT can be updated multiple times under the same version, so where it is published and where consumers download it must be configured separately with appropriate metadata/cache refresh policies.

With Maven Central, one specific nuance must be noted: Central Portal supports SNAPSHOTs through a dedicated snapshot repository, yet the publishing mechanism differs from official releases. The namespace must have the SNAPSHOT feature enabled; snapshots do not undergo validation like releases and are cleaned up after a period of time. For fixed releases, the project continues using the corresponding Central Publishing Portal workflow.

This lesson belongs to the **SNAPSHOT and release** chapter in the Maven Central artifact management module. The module guides JVM library consumption and publishing workflows from GAV, namespace, POM, and artifact signing to Maven, Gradle, and CI/CD integration for distributing libraries with clear provenance.

After this lesson, you can:

- Distinguish SNAPSHOT versions from fixed releases and understand why SNAPSHOTs can change.
- Distinguish where artifacts are published from the repository consumers use to download dependencies.
- Configure publishing SNAPSHOTs to Central Portal or an internal repository using Maven.
- Configure publishing and consuming SNAPSHOTs using Gradle.
- Set update policies and cache refreshes to receive new SNAPSHOT builds.
- Recognize validation limits, retention periods, and risks when using SNAPSHOTs in pipelines.

## 1. What Is a SNAPSHOT and When Should It Be Used?

A version ending in `-SNAPSHOT` represents a changing development build. Example:

```text
com.acme.platform:date-utils:1.4.0-SNAPSHOT
```

The team can republish this version multiple times while modifying code. Consumers still declare the same `1.4.0-SNAPSHOT` coordinates, yet the repository may return new contents once metadata is updated and caches are refreshed.

When deploying to a Maven repository supporting unique snapshots, the server typically stores physical artifacts with a timestamp and build number, e.g.:

```text
1.4.0-20261130.071530-4
```

The `maven-metadata.xml` file links base version `1.4.0-SNAPSHOT` to the latest timestamped build. Consumers declare the base version; Maven/Gradle reads metadata to locate the corresponding artifact. Do not manually write timestamped versions into dependency declarations.

| Version Type | Can Overwrite Same Version? | Purpose |
|---|---|---|
`1.4.0-SNAPSHOT` | Yes, per snapshot repository policy | Integration and testing during development |
`1.4.0-rc.1` or `1.4.0-beta.1` | Per repository policy; not automatically equivalent to SNAPSHOT | Pre-release build with a distinct version |
`1.4.0` | Contents should not change after release | Stable release for consumers |

Do not use SNAPSHOTs as fixed dependencies in production applications if reproducible builds are required. The same SNAPSHOT GAV can point to different bytecode at different points in time.

## 2. Distinguishing Where to Publish from Where to Consume

Publishers and consumers have different configurations, even when both point to a snapshot repository:

| Tool | Where to Configure Publish | Where to Configure Consume |
|---|---|---|
Maven | `<distributionManagement><snapshotRepository>` in POM; credentials in `settings.xml` | `<repositories><repository>` in POM or profile |
Gradle | `publishing.repositories` in build script; credentials from Gradle properties/secret store | `repositories` at project or settings level |

Two common configuration mistakes:

- Adding the repository only in the consume section and running deploy, leaving Maven/Gradle unaware of where to upload the SNAPSHOT.
- Configuring the snapshot repository only on the publish side, leaving consumers unable to find the dependency because no download location is declared.

With Central Portal, the public snapshot repository currently uses the URL:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

This URL is for SNAPSHOTs. It is not Central Portal's fixed release publishing endpoint. Releases must go through the Central Publishing Portal and corresponding publishing tools.

## 3. Enabling SNAPSHOT Permissions for a Namespace on Central Portal

Before publishing SNAPSHOTs to Central Portal, the namespace must be registered and have the SNAPSHOT feature enabled:

1. Sign in to Central Portal with an account authorized to manage the namespace.
2. Open the **Namespaces** page.
3. Find the namespace to use and open its actions menu.
4. Select **Enable SNAPSHOTs**.
5. Confirm the action and verify the namespace displays SNAPSHOT enabled status.

Enabling SNAPSHOT applies to the selected namespace. Do not assume another namespace in the same account is also enabled.

### Characteristics of Central Portal SNAPSHOT

- SNAPSHOTs are served in a dedicated snapshot repository, not Maven Central's regular release repository.
- There is no component validation step like the fixed release workflow.
- SNAPSHOTs can be overwritten and lack the immutability guarantees of official releases.
- SNAPSHOTs are currently cleaned up after **90 days**.
- If you need to test a release that passed validation before making it public, use the Portal's validated deployment testing mechanism; do not confuse that mechanism with the SNAPSHOT repository.

Because there is no validation, teams must check the POM, artifacts, signatures, and consumability themselves before sharing SNAPSHOTs with other teams.

## 4. Publishing SNAPSHOTs with Maven

There are two common approaches when publishing to Central Portal:

1. Use Central Publishing Maven Plugin version **0.7.0 or newer**. The plugin supports SNAPSHOTs directly and automatically routes versions with the `-SNAPSHOT` suffix to the appropriate location.
2. Use a deploy-protocol-compatible Maven Deploy Plugin to send directly to the Central Portal snapshot repository.

Do not confuse these two flows with publishing a fixed release. Central Publishing Maven Plugin handles releases through the Portal flow; the separate snapshot endpoint still supports the Maven-compatible deploy protocol to maximize tool compatibility.

### Method A: Central Publishing Maven Plugin

In `pom.xml`, configure the plugin:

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
            </configuration>
        </plugin>
    </plugins>
</build>
```

Version `0.12.0` is an example; pin a version tested by the project and ensure it is no lower than `0.7.0` for SNAPSHOT support. When the project version ends in `-SNAPSHOT`, the plugin automatically uploads to the Central Portal snapshot repository.

Portal credentials live in user settings, with ID matching `publishingServerId`:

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

The values above are placeholders. Use a user token generated in Central Portal, stored in a secret store or user settings not committed to Git. Do not use your Portal login password instead of a token if the workflow requires a user token.

Run:

```sh
mvn clean deploy
```

The plugin recognizes the SNAPSHOT version and routes automatically. If the project wants to store SNAPSHOTs in an organization self-hosted repository, the plugin also respects Maven's `distributionManagement` configuration; declare `snapshotRepository` or a repository with snapshot policy enabled.

### Method B: Maven Deploy Plugin Directly to Central Snapshots

If using the default Maven Deploy Plugin, declare the snapshot destination in `distributionManagement`:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

In `settings.xml`, create a server with matching ID:

```xml
<settings>
    <servers>
        <server>
            <id>central-snapshots</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Run from a project with a SNAPSHOT version:

```sh
mvn clean deploy
```

Maven picks `snapshotRepository` because the version ends in `-SNAPSHOT`. Credentials are retrieved from `settings.xml` by ID `central-snapshots`. If the IDs do not match, Maven may fail to find credentials or receive authentication errors.

Do not use the configuration above to publish fixed releases to Central. The snapshot URL is solely for SNAPSHOTs; releases require the Central Publishing Portal workflow.

## 5. Consuming SNAPSHOTs with Maven

Consumers must declare the snapshot repository in the `<repositories>` section. Example:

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

`<releases><enabled>false</enabled></releases>` prevents Maven from looking for releases in the snapshot repository. `<snapshots><enabled>true</enabled></snapshots>` enables SNAPSHOT lookups. `updatePolicy` determines how often Maven checks for new metadata.

Common policies:

| Value | Behavior |
|---|---|
`always` | Check metadata on every resolution |
`daily` | Check at most once per day; this is a common default |
`interval:10` | Re-check every 10 minutes |
`never` | Do not automatically check for new metadata |

For projects under active development, `always` or a short interval helps fetch new builds faster yet increases network requests. For stable builds, pick an appropriate policy and prefer fixed release versions.

The dependency declares the base version:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils</artifactId>
        <version>1.4.0-SNAPSHOT</version>
    </dependency>
</dependencies>
```

There is no need to declare a timestamped version. Maven reads `maven-metadata.xml` to identify the latest snapshot build.

### Forcing Maven to Check for New SNAPSHOTs

Maven usually caches repository information per update policy. When you need to check for a new build immediately, you can use:

```sh
mvn -U clean verify
```

`-U` instructs Maven to check for updated snapshots and missing releases. This is a single-run refresh; it does not replace long-term update policies in POM/settings.

## 6. Publishing SNAPSHOTs with Gradle

Gradle has the `maven-publish` plugin to create a Maven publication and send it to a Maven-compatible repository. The Central Portal snapshot repository supports this flow. That does not mean generic `maven-publish` can publish fixed releases to Central Portal; releases still require tools supporting the Central Publisher API.

Kotlin DSL example for a Java library:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.4.0-SNAPSHOT"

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
                username = providers.gradleProperty("centralSnapshotsUsername").get()
                password = providers.gradleProperty("centralSnapshotsPassword").get()
            }
        }
    }
}
```

`group`, `version`, and the publication determine artifact coordinates. When the version ends in `-SNAPSHOT`, Gradle uploads to the declared snapshot endpoint.

Keep credentials outside the build script, e.g. in the `gradle.properties` file inside Gradle User Home:

```properties
centralSnapshotsUsername=PORTAL_TOKEN_USERNAME
centralSnapshotsPassword=PORTAL_TOKEN_PASSWORD
```

In CI, pass the two properties via a secret manager using environment variables:

```text
ORG_GRADLE_PROJECT_centralSnapshotsUsername
ORG_GRADLE_PROJECT_centralSnapshotsPassword
```

The names above are variable names; values must be configured in CI's secret manager. Grant tokens only to protected publish jobs. Do not commit files containing tokens, and do not print environment variables or credentials to logs.

Run:

```sh
./gradlew publish
```

The specific task may be `publishMavenJavaPublicationToCentralSnapshotsRepository` depending on publication and repository names. You can list tasks with:

```sh
./gradlew tasks --all
```

If a build has both releases and snapshots, configure the URL based on version or deliberately separate repositories/tasks. Do not let a release command accidentally upload a fixed version to the snapshot repository.

## 7. Consuming SNAPSHOTs with Gradle

In the consumer's build script, add the snapshot repository alongside Maven Central:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.acme.platform", "date-utils")
        }
    }

    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:date-utils:1.4.0-SNAPSHOT")
}
```

The `includeModule` filter restricts the snapshot repository to the exact module needed. This avoids querying the snapshot repository for every other dependency. `mavenCentral()` continues serving regular release dependencies.

Central Portal's snapshot repository is public for downloading; consumers do not need a publishing token. Tokens are only required for publishers with upload permissions.

### Gradle Caching and Refreshing SNAPSHOTs

Gradle automatically treats dependencies with the `-SNAPSHOT` suffix as changing dependencies. By default, metadata and artifacts of changing dependencies are cached for 24 hours. Therefore, a publisher may have uploaded a new build while consumers still use the old cached build during the TTL window.

To check for a new build immediately:

```sh
./gradlew --refresh-dependencies build
```

If you want to reduce the TTL in a development environment:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
```

A short TTL causes Gradle to query the repository more frequently and can increase build times. Do not set TTL to 0 for every production build without a clear need. For stable releases, use fixed versions and avoid depending on SNAPSHOTs.

## 8. Publishing and Consuming SNAPSHOTs on Internal Repositories

Not every team wants to put SNAPSHOT builds on Central Portal. Internal repository managers like Nexus Repository or Artifactory can store private snapshots to restrict access and control retention.

### Maven with an Internal Repository

Publisher POM:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Maven Snapshots</name>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
    <repository>
        <id>company-releases</id>
        <name>Company Maven Releases</name>
        <url>https://repo.example.org/maven-releases/</url>
    </repository>
</distributionManagement>
```

In `settings.xml`, configure credentials per ID:

```xml
<settings>
    <servers>
        <server>
            <id>company-snapshots</id>
            <username>SNAPSHOT_USER</username>
            <password>SNAPSHOT_PASSWORD</password>
        </server>
        <server>
            <id>company-releases</id>
            <username>RELEASE_USER</username>
            <password>RELEASE_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Consumers declare the internal URL in `<repositories>` and enable snapshot policies similarly to the Central Portal example. With a repository manager, teams can use a virtual/group repository to unify release and snapshot endpoints for consumers, yet must ensure snapshot/release policies are properly configured on the server.

### Gradle with an Internal Repository

Publishers can select URLs by version:

```kotlin
publishing {
    repositories {
        maven {
            name = "companySnapshots"
            url = uri("https://repo.example.org/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("companySnapshotsUsername").get()
                password = providers.gradleProperty("companySnapshotsPassword").get()
            }
        }
    }
}
```

Consumers add the internal repository under `repositories` and restrict content by group/module if needed. Publish credentials and consume credentials can differ; do not grant upload permissions to applications that only need to read dependencies.

## 9. Distinguishing SNAPSHOTs from Releases and Validated Deployments

| Criterion | SNAPSHOT Repository | Fixed Release on Maven Central | Validated Yet Unpublished Deployment |
|---|---|---|---|
Version | Ends with `-SNAPSHOT` | Fixed version such as `1.4.0` | Intended release version |
Can modify contents for same version | Yes | No | Deployment not yet public; inspect via Portal |
Central Validation | Does not run SNAPSHOT validation | Validated per release workflow | Already passed validation |
Purpose | Development integration | Stable distribution | Pre-public release testing |
Retention period | Central SNAPSHOTs currently cleaned up after 90 days | Per release component retention policy | Depends on deployment/Portal |
Consumer endpoint | Separate snapshot repository | Maven Central release repository | Validated deployment reference mechanism |

Do not use the snapshot repository to test release validation workflows. If you need to verify a release build that passed validation before publishing, use the Portal mechanism supporting validated deployment references.

## 10. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
Central Portal rejects SNAPSHOT publish | Namespace has not enabled SNAPSHOT | Enable SNAPSHOT for the exact namespace in Portal |
Maven does not deploy to snapshot endpoint | Missing `snapshotRepository`, wrong URL, or version lacks `-SNAPSHOT` suffix | Check GAV, `distributionManagement`, and repository ID |
Maven reports authentication error | Server ID mismatch or wrong/expired token | Match ID in settings, verify user token and namespace permissions |
Gradle publish task cannot find repository | Wrong repository/task name or `maven-publish` not applied | Check plugins DSL, publication/repository names, and `tasks --all` |
Consumer cannot find SNAPSHOT | Snapshot repository not declared or snapshot policy disabled | Add repository with right URL and enable snapshots |
Consumer still downloads old build | Maven/Gradle cache not refreshed or metadata not updated | Use Maven `-U`, Gradle `--refresh-dependencies`, check TTL |
Maven Central release lacks SNAPSHOT | Only declared `mavenCentral()` | Add separate Central Portal snapshots URL |
Release version uploaded to snapshot repository | URL/task config does not distinguish versions | Separate endpoints and block publish when version does not end in `-SNAPSHOT` |
SNAPSHOT disappears after some time | Portal cleans up snapshots after 90 days | Republish while still developing or use an internal repository with suitable retention |
Production build not reproducible | Dependency points to a changing SNAPSHOT | Move to a fixed release version and pin dependencies appropriately |

## 11. Checklist Before Publishing and Consuming

### Publisher

- [ ] Version ends with `-SNAPSHOT`.
- [ ] Central Portal namespace has SNAPSHOT enabled if publishing to Central.
- [ ] Appropriate Central Publishing Maven Plugin or deploy-compatible snapshot endpoint selected.
- [ ] Maven `snapshotRepository` or Gradle `publishing.repositories` points to the right URL.
- [ ] Server ID/Gradle properties match credentials loaded from secret store.
- [ ] Credentials belong to an account with namespace publish permissions.
- [ ] Required POM, JAR, sources/Javadoc, and signatures/checksums verified.
- [ ] Pipeline does not use the snapshot repository for fixed release versions.

### Consumer

- [ ] Correct snapshot repository declared in Maven `repositories` or Gradle `repositories`.
- [ ] Maven enables `snapshots` and disables `releases` for the snapshot endpoint.
- [ ] Gradle content filter restricts modules to fetch where possible.
- [ ] Update policy/TTL matches desired update frequency.
- [ ] Know how to refresh caches when verifying new builds.
- [ ] Not using SNAPSHOTs for production dependencies requiring reproducibility.

## 12. Self-Check Exercises

**Exercise 1.** The publisher ran `mvn deploy` successfully with version `1.4.0-SNAPSHOT`, yet the consumer cannot find the dependency. What should be checked first?

**Answer:** Check whether the consumer declared the Central Portal snapshots URL in `<repositories>` and enabled `<snapshots><enabled>true</enabled></snapshots>`. Publish configuration does not automatically add the snapshot repository to the consumer's build.

**Exercise 2.** The namespace has not enabled SNAPSHOTs yet the publish token is valid. Will the upload succeed?

**Answer:** You cannot rely solely on the token. The namespace must have the SNAPSHOT feature enabled in Central Portal before publishing this version type.

**Exercise 3.** Gradle still uses an old SNAPSHOT even though the publisher just uploaded a new build. What is the one-time refresh method?

**Answer:** Run `./gradlew --refresh-dependencies build` so Gradle re-checks metadata and artifacts of changing dependencies.

**Exercise 4.** Can `mavenCentral()` be used to download SNAPSHOTs from Central Portal?

**Answer:** No. You must separately declare `https://central.sonatype.com/repository/maven-snapshots/`. `mavenCentral()` serves regular releases.

**Exercise 5.** Why should `1.4.0-SNAPSHOT` not be placed into a production application?

**Answer:** The same GAV can be republished with different contents, caches can return different builds, and Central Portal cleans up SNAPSHOTs after 90 days. Using fixed releases keeps dependencies stable and builds reproducible.

## 13. Recommended Operating Workflow

1. **Choose the purpose.** Use SNAPSHOTs for integration testing; use fixed releases for consumers needing stability.
2. **Enable the namespace.** Verify the namespace and enable SNAPSHOTs in Central Portal if using Central's snapshot repository.
3. **Configure the publisher.** Maven uses Central Publishing Maven Plugin with SNAPSHOT support or Deploy Plugin with `snapshotRepository`; Gradle uses `maven-publish` to the snapshot endpoint.
4. **Protect credentials.** Use repository user tokens/credentials in Maven settings or Gradle properties/CI secrets.
5. **Publish.** Build, inspect artifacts, and upload the `-SNAPSHOT` version.
6. **Configure the consumer.** Add the separate snapshot repository, enable snapshot policy, and restrict needed modules.
7. **Refresh caches.** Use Maven `-U` or Gradle `--refresh-dependencies` when needing to fetch new builds.
8. **Transition to release.** Once stable, publish a fixed version through the Central Publishing Portal workflow and verify it as an official release.

## References

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/)
- [Sonatype — Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Apache Maven — POM Reference: Distribution Management](https://maven.apache.org/pom.html#distribution-management)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)

Configure where to publish and where to consume separately, enable the right snapshot policies, and understand that SNAPSHOTs can change. With Central Portal, enable the feature for the namespace first, use the separate snapshot endpoint, and transition to fixed releases when a version is ready for public distribution.
