# Understanding Metadata and Timestamped SNAPSHOT Builds

## 1. Why Do SNAPSHOTs Need Metadata?

During JVM library development, teams often need to share a new build with testing applications before publishing a stable version. If the version had to change on every build, consumers would have to edit dependencies constantly. Maven solves this need with versions bearing the `-SNAPSHOT` suffix, e.g. `1.4-SNAPSHOT`.

A SNAPSHOT is a development version that can be updated multiple times. When a publisher redeploys the same base version, repositories typically store files using an actual version containing a timestamp and build number, such as `1.4-20261130.093015-4`. Consumers still declare the dependency as `1.4-SNAPSHOT`; Maven reads metadata in the repository to locate the corresponding actual file.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, understanding metadata and timestamped SNAPSHOT builds helps publishers and consumers distinguish the human-declared version from concrete filenames in the repository. This lesson focuses on `maven-metadata.xml`, timestamps, build numbers, classifiers, cache rules, and how to publish/consume SNAPSHOTs via Central Portal.

After this lesson, you can:

- Distinguish a base `-SNAPSHOT` version from a resolved timestamped version.
- Read metadata at the group, artifact, and version levels.
- Explain the roles of `snapshot`, `snapshotVersions`, `timestamp`, `buildNumber`, `updated`, and `lastUpdated`.
- Cross-check POM/JAR filenames with metadata for the right classifier and extension.
- Configure separate publishing repositories for snapshots and releases.
- Tune metadata/cache update policies when consuming SNAPSHOTs.
- Understand how Central Portal supports SNAPSHOTs and how they differ from public releases on Maven Central.

## 2. How Do SNAPSHOT and Release Differ?

### 2.1. Base Version Is the Dependency Name Declared by Developers

A SNAPSHOT dependency typically has the `-SNAPSHOT` suffix:

```xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4-SNAPSHOT</version>
</dependency>
```

`1.4-SNAPSHOT` is the **base version**. It represents an actively changing development branch. The same GAV coordinates can be deployed multiple times with different contents; therefore, looking solely at the base version is insufficient to identify the exact bytes of a build.

In contrast, a release like `1.4.0` is a published version. Under Maven Central's repository model, the contents of a release cannot be replaced once published. Consumers can rely on a release GAV to receive the exact same artifact across builds.

| Attribute | SNAPSHOT | Release |
| --- | --- | --- |
| Version example | `1.4-SNAPSHOT` | `1.4.0` |
| Purpose | Integration and testing during development | Distribute stable versions |
| Content at same base GAV | Can change across deploys | Immutable after publishing |
| Timestamp metadata | Used to locate a specific deploy | Does not use snapshot timestamp mechanism |
| Repository | Snapshot repository | Release repository / Maven Central |
| Cache | Needs appropriate update policy | Can be cached long-term |

Do not use SNAPSHOTs as dependencies for a release build requiring reproducibility. A build today may receive different bytes than a build tomorrow even when the consumer POM is unchanged. When ready to release, freeze a release version and use those exact coordinates in dependent applications.

### 2.2. Timestamped Version Is the Identifier of a Single Deploy

Suppose the publisher deploys `com.example.platform:report-core:1.4-SNAPSHOT` three times. The repository may generate actual versions:

```text
1.4-20261130.084500-1
1.4-20261130.091210-2
1.4-20261130.093015-3
```

In this example:

- `20261130` is the UTC date: year, month, day.
- `093015` is the UTC time: hour, minute, second.
- `3` is the build number of the corresponding deploy.

Filenames may be:

```text
report-core-1.4-20261130.093015-3.pom
report-core-1.4-20261130.093015-3.jar
report-core-1.4-20261130.093015-3-sources.jar
```

The version directory in Maven Repository Layout still uses the base version:

```text
com/example/platform/report-core/1.4-SNAPSHOT/
```

This is crucial: **the directory is `1.4-SNAPSHOT`, whereas filenames may carry a timestamp and build number**. Maven uses metadata to bridge these two representations. Do not manually create a `1.4-20261130.093015-3/` directory in place of the base version directory.

## 3. What Is `maven-metadata.xml`?

Maven repositories contain a metadata file named `maven-metadata.xml`. This is an XML file serving version discovery and SNAPSHOT resolution. Metadata is not an artifact users declare directly as a dependency; Maven automatically reads and processes it during resolution. Repositories typically manage metadata alongside its checksums.

Apache Maven distinguishes three metadata types by directory location:

| Type | Location | Primary Purpose |
| --- | --- | --- |
| **G-level** | Directory corresponding to `groupId` | Maps plugin prefixes to `artifactId` for Maven plugins |
| **A-level** | Directory corresponding to `groupId/artifactId` | Discovers the list of versions for an artifact |
| **V-level** | Directory corresponding to `groupId/artifactId/baseVersion` | Maps a SNAPSHOT base version to timestamped artifacts |

For this lesson, V-level metadata is the most important part. It resides inside the `1.4-SNAPSHOT` directory and helps Maven find the right POM/JAR by extension and classifier. A-level metadata in the artifact directory serves general version discovery; G-level metadata primarily serves Maven plugin prefix lookup.

## 4. Reading Metadata of a SNAPSHOT

A version-level `maven-metadata.xml` file may look like:

```xml
<metadata>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261130.093015</timestamp>
            <buildNumber>3</buildNumber>
        </snapshot>
        <lastUpdated>20261130093015</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <classifier>sources</classifier>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <classifier>javadoc</classifier>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
```

Date/time and build number values in this example are illustrative. When reading real metadata, use the exact values returned by the repository, do not infer them from the build machine's clock.

### 4.1. `snapshot`

The `snapshot` element describes the timestamp/build number details of the current snapshot:

- `timestamp`: deploy time, UTC format `yyyyMMdd.HHmmss`.
- `buildNumber`: incrementing sequence number of the deploy.
- `localCopy`: flag indicating whether to use a local build without a timestamp in its name; defaults to `false`.

Example:

```xml
<snapshot>
    <timestamp>20261130.093015</timestamp>
    <buildNumber>3</buildNumber>
    <localCopy>false</localCopy>
</snapshot>
```

The resolved version name is formed by replacing the `-SNAPSHOT` suffix in the base version with `-<timestamp>-<buildNumber>`. For `1.4-SNAPSHOT`, the result is `1.4-20261130.093015-3`.

In the Maven model, `uniqueVersion` of a snapshot deployment repository defaults to `true`: the repository assigns a timestamp and build number to create a unique version for each deploy. Some legacy repositories may support non-unique mode, yet when you need to distinguish deploys and retain file history, use the default timestamped snapshot mechanism instead of disabling unique versions.

### 4.2. `snapshotVersions`

`snapshotVersions` maps each extension/classifier pair to the resolved version of the corresponding artifact. Common fields:

| Field | Meaning |
| --- | --- |
| `classifier` | Classifier such as `sources`, `javadoc`, `tests`; may be absent for the main artifact |
| `extension` | Extension such as `jar`, `pom`, `zip` |
| `value` | Timestamped version used to construct the actual filename |
| `updated` | Time the metadata for the extension/classifier pair was updated, UTC `yyyyMMddHHmmss` |

A snapshot may consist of multiple artifacts:

| Extension | Classifier | Resolved File |
| --- | --- | --- |
| `pom` | None | `report-core-1.4-20261130.093015-3.pom` |
| `jar` | None | `report-core-1.4-20261130.093015-3.jar` |
| `jar` | `sources` | `report-core-1.4-20261130.093015-3-sources.jar` |
| `jar` | `javadoc` | `report-core-1.4-20261130.093015-3-javadoc.jar` |

Maven metadata records mappings per extension/classifier. Do not assume supplemental artifacts always share the exact same update time as the main JAR. When inspecting a sources JAR or Javadoc JAR, find the exact `snapshotVersion` with the matching classifier and extension.

The `snapshotVersions` list represents the latest mapping for each extension/classifier pair of that base version. It is not a full log of all previous deploys; older timestamped files may remain in the repository, yet current metadata points to the latest build for each artifact type.

### 4.3. `lastUpdated` and `updated` Do Not Share the Same Format

Metadata uses two time formats:

- `timestamp` inside `snapshot`: `yyyyMMdd.HHmmss`, with a dot between date and time.
- `lastUpdated` and `snapshotVersion/updated`: `yyyyMMddHHmmss`, without a dot.

These fields use UTC. Do not convert them to local time and splice them into filenames; timestamped version names must match repository metadata verbatim.

## 5. Paths and Filenames in the Repository

For GAV `com.example.platform:report-core:1.4-SNAPSHOT`, V-level metadata lives at:

```text
com/example/platform/report-core/1.4-SNAPSHOT/maven-metadata.xml
```

After reading metadata, Maven can resolve files:

```text
com/example/platform/report-core/1.4-SNAPSHOT/
├── maven-metadata.xml
├── maven-metadata.xml.sha1
├── report-core-1.4-20261130.093015-3.pom
├── report-core-1.4-20261130.093015-3.jar
├── report-core-1.4-20261130.093015-3-sources.jar
└── report-core-1.4-20261130.093015-3-javadoc.jar
```

The repository may store additional checksums and signatures for each file per its policy. The directory tree above focuses only on metadata and main payloads.

When a consumer declares:

```xml
<version>1.4-SNAPSHOT</version>
```

Maven locates metadata in the base version directory, reads the matching mapping, and downloads the timestamped file. Typical consumers do not manually write timestamps into POMs.

## 6. How Do A-level Metadata and V-level Metadata Differ?

A `maven-metadata.xml` in the artifact directory can contain version discovery information:

```xml
<metadata>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <versioning>
        <latest>1.5-SNAPSHOT</latest>
        <release>1.4.0</release>
        <versions>
            <version>1.3.0</version>
            <version>1.4.0</version>
            <version>1.5-SNAPSHOT</version>
        </versions>
        <lastUpdated>20261130094500</lastUpdated>
    </versioning>
</metadata>
```

This is an example of A-level metadata. It answers the question "which versions does this artifact have?". It is not where the `sources` classifier of `1.5-SNAPSHOT` is mapped to a timestamped filename.

V-level metadata lives in the `1.5-SNAPSHOT` directory and answers the question "which concrete file corresponds to this base version?". Both metadata types can exist in the same repository, yet they serve different resolution steps.

G-level metadata is primarily used by Maven to look up plugin prefixes. For instance, when a user invokes a plugin by prefix, Maven can query metadata in the corresponding group to find the plugin's `artifactId`.

## 7. Configuring SNAPSHOT Repositories in Maven

### 7.1. Separating Publish Repositories from Consume Repositories

Maven has two distinct configuration blocks:

- `distributionManagement`: where the project **deploys** its own artifacts.
- `repositories`: where the project **downloads** dependencies.

Do not mistakenly use an upload URL as a consume URL if the repository server provides separate endpoints. With a hypothetical internal repository:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/maven/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/maven/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

When the version ends in `-SNAPSHOT`, Maven deploys to `snapshotRepository`; release versions deploy to `repository`. IDs in configuration must match server IDs in `settings.xml` so Maven retrieves the right credentials.

### 7.2. Declaring the Snapshot Repository for Consumers

In the consuming application's POM:

```xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <name>Company Snapshot Repository</name>
        <url>https://repo.example.org/maven/snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>interval:5</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </snapshots>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>report-core</artifactId>
        <version>1.4-SNAPSHOT</version>
    </dependency>
</dependencies>
```

In this example:

- `snapshots.enabled=true` allows the repository to be used for resolving SNAPSHOTs.
- `releases.enabled=false` prevents Maven from looking for releases in this repository.
- `updatePolicy=interval:5` checks snapshot metadata on a 5-minute interval.
- `checksumPolicy=fail` fails the build if checksum verification fails.

### 7.3. Metadata Update Policies

Maven supports these `updatePolicy` values:

| Value | Meaning |
| --- | --- |
| `always` | Check for updates on every resolution |
| `daily` | Check once per day; this is the default |
| `interval:XXX` | Check according to the specified number of minutes |
| `never` | Download only if not yet present in the local repository |

If a developer just deployed a new SNAPSHOT yet Maven still uses the old build, the cause may be that metadata is cached under `updatePolicy`. When an immediate check is needed, run:

```bash
mvn -U clean verify
```

`-U` forces Maven to check for updated SNAPSHOTs and remote metadata. Do not arbitrarily set `always` for every repository in large builds; this increases network requests and can slow down builds. Choose an interval matching your update cadence and team needs.

### 7.4. Configuring Credentials

If a snapshot repository requires authentication, place login details in `settings.xml`; do not write passwords into the POM:

```xml
<settings>
    <servers>
        <server>
            <id>company-snapshots</id>
            <username>REPLACE_WITH_REPOSITORY_USERNAME</username>
            <password>REPLACE_WITH_REPOSITORY_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`server.id` must match `snapshotRepository.id` when deploying or `repository.id` when consuming through corresponding config. In CI, supply environment variables from a secret store and do not print values to logs.

## 8. Configuring SNAPSHOTs in Gradle

### 8.1. Publishing to Different Repositories by Version

Gradle Maven Publish Plugin lets you choose the URL based on version:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.platform"
version = "1.5-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }

    repositories {
        maven {
            name = "projectRepository"
            val releasesRepoUrl = uri("https://repo.example.org/maven/releases/")
            val snapshotsRepoUrl = uri("https://repo.example.org/maven/snapshots/")
            url = if (version.toString().endsWith("-SNAPSHOT")) {
                snapshotsRepoUrl
            } else {
                releasesRepoUrl
            }
        }
    }
}
```

This is an example for an organization's Maven repository. Gradle publish uses base version `1.5-SNAPSHOT`; the repository is responsible for managing metadata and timestamped filenames per Maven Repository Layout. Do not manually append timestamps to the project's `version` to simulate snapshot resolution.

### 8.2. Consuming SNAPSHOTs in Gradle

In the consumer's `build.gradle.kts`:

```kotlin
repositories {
    maven {
        name = "companySnapshots"
        url = uri("https://repo.example.org/maven/snapshots/")
        mavenContent {
            snapshotsOnly()
        }
        content {
            includeModule("com.example.platform", "report-core")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:report-core:1.5-SNAPSHOT")
}
```

Restricting repository content with `includeModule` makes Gradle look only for the specific module in the snapshot repository. `snapshotsOnly()` restricts this repository to snapshot versions. Release repositories such as Maven Central remain configured separately.

Gradle automatically treats versions with the `-SNAPSHOT` suffix as changing dependencies. By default, Gradle caches metadata and artifacts of changing dependencies for 24 hours. You can adjust the cache duration:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
```

Or instruct Gradle to refresh dependencies for a single run:

```bash
./gradlew --refresh-dependencies test
```

`--refresh-dependencies` tells Gradle to re-check metadata and artifacts; Gradle still compares checksums to avoid re-downloading unchanged data. For builds needing reproducibility, do not rely on mutable SNAPSHOTs; publish and consume release versions.

## 9. SNAPSHOTs on Central Publisher Portal

### 9.1. SNAPSHOTs Are Not Stored in the Public Release Repository

The Maven Central Repository serves stable release artifacts. Central Publisher Portal has a separate SNAPSHOT service at:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

This is a dedicated repository for distributing pre-release builds. SNAPSHOTs can be overwritten and lack the immutability guarantees of releases on Maven Central. Per current Sonatype documentation, snapshots are cleaned up after roughly 90 days and do not run the validation process like releases. If you need to test a bundle that passed validation before making it public, use the manual testing mechanism of a `VALIDATED` deployment; do not confuse that mechanism with the SNAPSHOT repository.

### 9.2. Enabling SNAPSHOT Permissions for a Namespace

Before publishing, the namespace must have SNAPSHOT permissions enabled in Central Publisher Portal:

1. Sign in to Portal and open the namespace list.
2. Open the menu of the namespace to use.
3. Select **Enable SNAPSHOTs**.
4. Confirm the action and verify the enabled status.

This permission is enabled per namespace. A namespace may be registered yet not permitted to publish SNAPSHOTs; in that case, uploads to the snapshot endpoint may fail even if release publishing already works.

### 9.3. Publishing with Maven

`central-publishing-maven-plugin` supports SNAPSHOTs directly from version `0.7.0` and above. When a project has a version ending in `-SNAPSHOT`, the plugin sends the component to the appropriate snapshot location. If publishing to a private repository, you can configure `snapshotRepository` in `distributionManagement`.

If using Maven Deploy Plugin directly, Sonatype instructs using the snapshot endpoint:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

Place the User Token or credentials per Portal guidance in `settings.xml`, with server ID `central-portal-snapshots`. Do not use your Portal login password instead of a User Token if the workflow requires a token.

### 9.4. Publishing with Gradle

Gradle Maven Publish Plugin can publish to the snapshot endpoint:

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

This is an illustrative repository configuration. Supply credentials via Gradle User Home or CI's secret store; do not commit them into the build script. Sonatype also notes that third-party plugins may take time to support the new SNAPSHOT flow; if a plugin does not support it, you can use standard Maven or Gradle SNAPSHOT deploy capabilities to the endpoint listed above.

### 9.5. Consuming SNAPSHOTs from Central Portal

For Maven consumers, declare the repository:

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
        </snapshots>
    </repository>
</repositories>
```

Then declare the dependency using the base version, e.g. `1.4-SNAPSHOT`. With Gradle:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example.platform", "report-core")
        }
    }
    mavenCentral()
}
```

Only include modules that genuinely need snapshots in this repository. Configure `mavenCentral()` separately to resolve release dependencies.

## 10. SNAPSHOT Does Not Mean Manual Testing Deployment

Central Publisher Portal has two mechanisms with different purposes:

| Mechanism | Purpose | Validation | Mutability |
| --- | --- | --- | --- |
| Portal SNAPSHOT repository | Share development builds for frequent consumer testing | Does not run validation like releases | Can be overwritten; cleaned up per retention policy |
| Manual testing deployment | Test a bundle uploaded and passing validation before publishing | Has `VALIDATED` status | Deployment tested before Publish action; post-publish release follows immutability policy |
| Maven Central release | Distribute official builds | Passes Portal validation | Cannot modify or replace contents of same GAV after publishing |

If you need to quickly share a changing build, use the SNAPSHOT repository. If you need to confirm the exact bundle being prepared for release passed validation and works in consumers, use manual testing deployment. If you need official distribution, publish a release version after review and testing.

## 11. Workflow for Transitioning from SNAPSHOT to Release

Suppose the development team is working on `1.5-SNAPSHOT`. When the feature is complete:

1. Freeze the source commit/tag and run tests.
2. Update the version to a release per the project's versioning rules, e.g. `1.5.0`.
3. Build artifacts, POM, sources, Javadoc, checksums, and signatures.
4. Upload the release via Central Publisher Portal and wait for validation.
5. Test the validated deployment if required by workflow.
6. Publish the release and verify artifacts on Maven Central.
7. Bump the next development version, e.g. `1.6-SNAPSHOT`.

Diagram:

```mermaid
flowchart TD
    A["1.5-SNAPSHOT"] --> B["Deploy snapshot multiple times"]
    B --> C["Consumer integrates and tests"]
    C --> D{"Feature ready for release?"}
    D -->|"Not yet"| B
    D -->|"Ready"| E["Freeze version 1.5.0"]
    E --> F["Build + sign + validation"]
    F --> G["Manual test if needed"]
    G --> H["Publish release"]
    H --> I["Bump development version 1.6-SNAPSHOT"]
```

Do not redeploy different contents into the same release GAV after publishing. If a bug is found in `1.5.0`, release a new version such as `1.5.1` per project policy. SNAPSHOTs allow continuous updates during development; releases must be kept stable so consumers can reproduce builds.

## 12. Common Errors and Remedies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Consumer declares `1.4-SNAPSHOT` yet cannot resolve | Repository lacks snapshots enabled or lacks metadata | Check `<snapshots><enabled>true</enabled>` and `maven-metadata.xml` |
| Maven keeps using old build | Metadata cached per `updatePolicy` | Use `-U`, check `updatePolicy` and local repository |
| Gradle keeps using old SNAPSHOT | Changing dependency still within cache TTL | Use `--refresh-dependencies` or adjust `cacheChangingModulesFor` |
| JAR file exists yet does not resolve | `snapshotVersions` missing mapping for right extension/classifier | Inspect metadata in base version directory |
| Sources/Javadoc downloads wrong build | Stale classifier mapping or supplemental artifact not deployed in sync | Check `snapshotVersion` per classifier/extension |
| Timestamp in filename mismatches metadata | File was renamed or metadata out of sync | Do not rename manually; redeploy with a supporting repository tool |
| `maven-metadata.xml` conflicted | Multiple publishers deploying concurrently or repository does not handle metadata safely | Use a repository manager supporting snapshot deployment and coordinate publishers |
| Portal reports SNAPSHOT not allowed | Namespace has not enabled SNAPSHOT permissions | Turn on Enable SNAPSHOTs in Portal |
| Snapshot deployed to release repository | Wrong `distributionManagement` or Gradle URL selected | Separate `repository` and `snapshotRepository`, check version suffix |
| Mistakenly thought SNAPSHOT passed validation | Confused snapshot publishing with manual testing deployment | Use `USER_MANAGED`/`VALIDATED` deployment to test validated bundles |
| Snapshot no longer downloadable after some time | Repository purged old builds per retention | Redeploy needed snapshot or move to a release version |

## 13. Self-Check Exercises

1. Why do consumers declare `1.4-SNAPSHOT` instead of `1.4-20261130.093015-3`?
2. Does the SNAPSHOT version directory use the base version or the timestamped version?
3. What role do `timestamp` and `buildNumber` inside `snapshot` play?
4. Why does `snapshotVersions` need separate mappings for POM, JAR, sources, and Javadoc?
5. In what purpose does A-level metadata differ from V-level metadata?
6. Which timestamp format do `lastUpdated` and `snapshotVersion/updated` use?
7. When Maven uses a stale SNAPSHOT, which `updatePolicy` and command-line flag do you check and use?
8. How long does Gradle cache changing dependencies by default and how can it be refreshed?
9. Do Central Portal SNAPSHOTs run validation and share the same immutability policy as releases?
10. When needing to test a bundle that passed validation before making it public, should you use the SNAPSHOT repository or manual testing deployment?

**Suggested Answers:** (1) The base version lets Maven read metadata to find the current deploy; the timestamped version is the actual filename. (2) The directory uses the base version ending in `-SNAPSHOT`. (3) They form the unique resolved version for that deploy. (4) Each extension/classifier can be updated at different times. (5) A-level helps discover the list of versions; V-level maps the base SNAPSHOT to timestamped files. (6) Both use UTC `yyyyMMddHHmmss`; the `snapshot/timestamp` field uses `yyyyMMdd.HHmmss`. (7) Check `updatePolicy`, use `mvn -U`. (8) Default 24 hours; use `--refresh-dependencies` or `cacheChangingModulesFor`. (9) Portal SNAPSHOTs do not run validation and can be overwritten/purged after expiration; releases on Central are immutable. (10) Manual testing deployment in the `VALIDATED` state.

## 14. Official References

- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): G-level, A-level, and V-level metadata.
- [Apache Maven — Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): structure of `snapshot`, `snapshotVersions`, `timestamp`, `buildNumber`, `updated`, and `lastUpdated`.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): base versions, timestamped SNAPSHOTs, and how artifact paths are constructed.
- [Apache Maven — Maven Model](https://maven.apache.org/ref/3-LATEST/maven-model/maven.html): `distributionManagement`, `snapshotRepository`, `uniqueVersion`, `updatePolicy`, and `checksumPolicy`.
- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/): purpose and behavior of SNAPSHOTs versus releases.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): separating snapshot/release repositories in publish configuration.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependencies, cache TTL, and `--refresh-dependencies`.
- [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): enabling namespace permissions, publishing and consuming SNAPSHOTs via Central Portal.
- [Sonatype Central — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): distinguishing snapshot publishing from releases and manual testing deployments.

When working with SNAPSHOTs, remember three layers of information: the base version is the coordinate consumers declare; V-level metadata maps extensions/classifiers to timestamped versions; repository policy determines when metadata is refreshed. Separate snapshot repositories from release repositories and move to a release version once contents are finalized so consumers can build stable, reproducible software.
