# Enabling SNAPSHOT Publishing for a Namespace per Service Requirements

During JVM library development, teams often need to share a build that is not yet the final release so other applications can test it. Maven represents this version type with the `-SNAPSHOT` suffix, e.g. `1.4.0-SNAPSHOT`. Central Publisher Portal supports storing and distributing SNAPSHOTs through a separate repository, yet the namespace must have SNAPSHOT publishing permissions enabled before sending artifacts.

Enabling the feature is done in the Central Portal at the **namespace** level. After enabling, the team still must configure Maven or Gradle to send SNAPSHOTs to the right endpoint. These are two separate tasks: namespace permissions authorize using the service, while build configuration determines where to upload.

## 1. How Does SNAPSHOT Differ from Release?

Releases and SNAPSHOTs serve two different purposes:

| Attribute | Release | SNAPSHOT |
| --- | --- | --- |
| Version example | `1.4.0` | `1.5.0-SNAPSHOT` |
| Purpose | Stable release for applications to depend on long-term | Pre-release development build for other teams to test |
| Content for same version | Immutable after publishing | Can be updated/overwritten per deploy |
| Repository | Maven Central release repository | Central Portal Snapshots repository |
| Release validation | Goes through Central Portal validation process | Does not run component validation like releases |
| Retention period | Per Central's release retention policy | SNAPSHOTs are currently cleaned up after 90 days |
| Suitability | Production dependencies needing stable coordinates | CI, continuous integration, testing across teams |

Do not publish versions ending in `-SNAPSHOT` through the regular release flow. If a SNAPSHOT is placed into a release deployment, validation may return the error `version cannot be a SNAPSHOT`. Configure a separate SNAPSHOT publishing path.

## 2. Prerequisites Before Enabling SNAPSHOT for a Namespace

Before enabling, confirm:

1. The organization/individual already has a Central Portal account.
2. The target namespace is registered and visible on the Namespaces page.
3. That namespace belongs to the publisher entity and the module's `groupId` lies within the verified namespace scope.
4. The operator has permissions to manage the namespace in the Portal.
5. The team has clearly decided which modules will publish SNAPSHOTs and who is allowed to run the pipeline.

If the namespace is not yet registered, complete namespace registration and verification first. Do not pick a namespace merely because the name suits the project; you must have permission to use that namespace.

The SNAPSHOT feature is enabled per namespace. Enabling it for one namespace does not automatically enable it for all other namespaces in the same account or organization. When a project uses multiple namespaces, check each namespace that will publish SNAPSHOTs.

## 3. Enabling SNAPSHOT in the Central Portal

According to current Sonatype documentation, this is a self-service operation on the Namespaces page:

1. Sign in at `https://central.sonatype.com` using an account with permission to manage the namespace.
2. Open the **Namespaces** page.
3. Find the exact namespace that will publish SNAPSHOTs.
4. Open the three-dots menu on that namespace row.
5. Select **Enable SNAPSHOTs**.
6. Read the confirmation dialog and select **Confirm**.
7. Check that the namespace row displays a badge indicating SNAPSHOT publishing is enabled.

Illustrative before-and-after status example:

~~~text
Before:
com.acme.platform       Verified

After Enable SNAPSHOTs and Confirm:
com.acme.platform       Verified    SNAPSHOTs enabled
~~~

The badge label may be presented slightly differently depending on the Portal UI, yet you must verify the enabled status on the exact namespace.

### Do You Need to Submit a Request to Central Support?

Normally no. If the namespace is registered and the account has permissions, a manager can enable it directly via the **Enable SNAPSHOTs** menu. Only contact Central Support when:

- The namespace needed does not appear in the list.
- The operator lacks permission to manage the namespace or permissions display incorrectly.
- The Enable SNAPSHOTs menu is missing even though the namespace is registered.
- The Portal reports an error upon confirmation or the enabled status does not appear.

When contacting support, provide the namespace, associated account/organization, timestamp of the action, and error message. Do not send user tokens, passwords, or signing keys in support requests.

## 4. Enabling SNAPSHOT Does Not Automatically Configure Pipelines

After enabling the namespace, the Portal allows publishing SNAPSHOTs within that scope. This action **does not**:

- Automatically update versions in POMs or Gradle builds.
- Automatically switch pipeline repository URLs.
- Generate user tokens or grant publish permissions to unauthorized users.
- Automatically build artifact JARs, source JARs, Javadocs, or signatures.
- Run validation like release deployments.
- Turn a SNAPSHOT into an immutable release.

Therefore, both namespace status and publishing configuration must be checked. If the namespace is enabled yet the build still sends a SNAPSHOT version to the release endpoint, publishing will still fail.

## 5. Publishing SNAPSHOTs with Central Publishing Maven Plugin

Central Publishing Maven Plugin supports publishing SNAPSHOT versions directly. According to Sonatype documentation, plugin version **0.7.0 or newer** is required. When the plugin encounters a version ending in `-SNAPSHOT`, it automatically sends the component to the appropriate SNAPSHOT location.

Example plugin configuration in `pom.xml`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Replace `YOUR_VERIFIED_PLUGIN_VERSION` with a specific version verified and pinned by the project, ensuring it is 0.7.0 or newer. Do not leave placeholders in an actual POM.

Credentials use a Central Portal user token in `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Both values are user tokens issued by Central Portal, not the UI login password. Do not commit settings files containing real values to Git; in CI, load them from a secret store.

Set the version in the POM:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>runtime-api</artifactId>
<version>2.2.0-SNAPSHOT</version>
~~~

Run:

~~~bash
./mvnw clean deploy
~~~

On Windows use `mvnw.cmd clean deploy`. For SNAPSHOT versions, a supporting plugin sends artifacts to Central Portal Snapshots. Do not use `mvn deploy` to conclude a release passed validation: SNAPSHOTs do not go through the validation/deployment lifecycle like releases.

### When Needing a Team-Managed SNAPSHOT Repository

The plugin respects Maven's `distributionManagement` configuration. If you want to send SNAPSHOTs to a private repository, you can declare `snapshotRepository` or a `repository` with snapshots enabled:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is an example of an internal repository. If configuring a private repository, verify the URL and credentials per your organization's system. Do not accidentally route SNAPSHOTs away from Central Portal when the goal is to share builds via Central's service.

## 6. Publishing with the Default Maven Deploy Plugin

If not yet using a SNAPSHOT-supporting Central Publishing Maven Plugin, you can use the default Maven Deploy Plugin with `distributionManagement` pointing to the Portal's snapshots endpoint:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

In `settings.xml`, the server ID must match `snapshotRepository/id`:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-portal-snapshots</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Then run:

~~~bash
./mvnw clean deploy
~~~

Maven Deploy Plugin sends SNAPSHOT artifacts to the declared URL. Verify that the version actually ends in `-SNAPSHOT` and the server ID matches. If using Central Publishing Maven Plugin, prefer following that plugin's configuration; do not configure two different upload paths for the same release unless you clearly understand their ordering and destination.

## 7. Publishing SNAPSHOTs with Gradle

Gradle can use the `maven-publish` plugin and declare a separate SNAPSHOT repository. Kotlin DSL example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "2.2.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "runtime-api"
        }
    }

    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

This example uses the Java component; for Kotlin, Android, or Kotlin Multiplatform, select the publication/component matching your project plugin.

Gradle properties must be supplied from user-level `gradle.properties` or CI's secret store. Do not write real tokens into `gradle.properties` inside the repository, `build.gradle.kts`, or pipeline logs.

Run the corresponding publish task, e.g.:

~~~bash
./gradlew publish
~~~

With multiple publications or repositories, you can invoke a specific task generated by Gradle to restrict the module and publish destination. After running, verify coordinates and versions were sent to Central Portal Snapshots.

## 8. How to Consume SNAPSHOTs with Maven

Consuming applications must declare the SNAPSHOT repository. Example in `pom.xml`:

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
~~~

Dependency:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>runtime-api</artifactId>
    <version>2.2.0-SNAPSHOT</version>
</dependency>
~~~

Declare the repository with SNAPSHOT enabled and releases disabled so Maven does not mistakenly look for releases in this source. Release dependencies can still be fetched from default Maven Central.

## 9. How to Consume SNAPSHOTs with Gradle

In the application's `build.gradle.kts`:

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.acme.platform", "runtime-api")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:runtime-api:2.2.0-SNAPSHOT")
}
~~~

The content filter restricts the SNAPSHOT repository to the exact module, preventing Gradle from querying this repository for every dependency. Put `mavenCentral()` separately for regular release dependencies.

### Why Is a Separate Repository Needed?

Central Portal Snapshots and the Maven Central release repository serve two different version types. Declaring the SNAPSHOT repository explicitly lets readers of the build file know which dependencies are test builds, while also reducing the risk of resolving the wrong artifact.

## 10. Maven Metadata and Updated SNAPSHOT Builds

A version like `2.2.0-SNAPSHOT` is the logical version name declared by consumers. Repositories can store each deploy using a timestamped name and build number, along with metadata mapping the logical version to the actual build.

Illustrative example:

~~~text
com/acme/platform/runtime-api/2.2.0-SNAPSHOT/
├── maven-metadata.xml
├── runtime-api-2.2.0-20261130.063000-1.pom
├── runtime-api-2.2.0-20261130.063000-1.jar
├── runtime-api-2.2.0-20261130.063000-2.pom
└── runtime-api-2.2.0-20261130.063000-2.jar
~~~

The timestamp/build number names above only illustrate how Maven represents unique snapshots. Do not rename files or edit metadata manually. Build tools and repositories manage the mapping between the SNAPSHOT version and specific timestamped builds.

If a developer does not receive the latest SNAPSHOT build, it may be due to caching on the consumer machine. With Maven, you can use:

~~~bash
./mvnw -U clean verify
~~~

`-U` instructs Maven to check for updates to SNAPSHOTs and related metadata. With Gradle, you can refresh the dependency cache using:

~~~bash
./gradlew --refresh-dependencies build
~~~

Do not run refresh continuously in every build as it increases network requests and build time. Use it when confirming a new SNAPSHOT build has been published.

## 11. Limitations and Governance of SNAPSHOTs

SNAPSHOTs are designed for development and testing, so there are limitations to understand:

- **Mutable:** the same SNAPSHOT coordinates can point to new contents on the next deploy.
- **No release validation:** the Portal does not perform component validation like the release flow; the team must verify bundle quality themselves.
- **Cleaned up after 90 days:** SNAPSHOTs are currently purged after this duration. Do not use this repository as permanent storage.
- **Does not replace releases:** when stable dependencies are needed for production, release a version without the SNAPSHOT suffix via the release workflow.
- **Must enable namespace first:** if the feature is not enabled for the namespace, publishing may be rejected even with a valid build configuration.
- **Use a separate endpoint:** do not send SNAPSHOTs to the release endpoint or use the release validation flow expecting release-like status.

### Do Not Use SNAPSHOTs as Proof of a Verified Release

Because SNAPSHOTs do not run validation, a successful upload only shows the service received the artifact. If you want to test a bundle that passed validation without making the release public yet, you can use the feature to download a `VALIDATED` deployment for pre-publish testing. That is a release deployment testing flow, different from the SNAPSHOT repository.

## 12. Integrating SNAPSHOTs into CI/CD

A SNAPSHOT pipeline can run on commits to a development branch or on a schedule:

~~~text
Commit to develop branch
          |
          v
Build + unit/integration test
          |
          v
Create POM and artifact
          |
          v
Publish -SNAPSHOT version
          |
          v
Central Portal Snapshots repository
          |
          v
Integration app downloads new build for testing
~~~

Operational principles:

1. Publish only from branches or tags authorized by the organization; do not grant tokens to code from untrusted pull requests.
2. Use a version with the SNAPSHOT suffix and the separate endpoint.
3. Use a Central Portal user token from a secret store; restrict which jobs can read the token.
4. Run tests before publishing because the Portal does not validate components.
5. Record the commit SHA, build time, and version to know which source a SNAPSHOT came from.
6. Notify consuming teams when a new test build is available.
7. Do not let production applications depend on SNAPSHOTs long-term.
8. Once release quality is achieved, create a stable version and use the separate release process.

### Distinguishing SNAPSHOT Pipelines from Release Pipelines

| Step | SNAPSHOT Pipeline | Release Pipeline |
| --- | --- | --- |
| Version | Ends with `-SNAPSHOT` | Stable version, no `-SNAPSHOT` |
| Namespace | Must have SNAPSHOT publishing enabled | Namespace verified and has publish permissions |
| Target repository | Central Portal Snapshots URL | Central Publisher Portal/Maven Central release |
| Portal Validation | No | Yes |
| Can re-write same version | Can update SNAPSHOT | Cannot overwrite published GAV |
| Purpose | Testing, continuous integration | Official distribution |

Keeping the two pipelines separate prevents a development branch from accidentally releasing a SNAPSHOT as a release or a release from being sent into a test repository.

## 13. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Enable SNAPSHOTs not visible | Namespace not registered, lacks management permissions, or viewing wrong namespace | Check Namespaces page and account permissions; contact Central Support if permissions display incorrectly |
| Clicked Confirm yet badge not visible | Action incomplete or Portal UI not yet updated | Reload page, verify right namespace and check status; save any error message |
| SNAPSHOT publish rejected | Namespace not enabled or token lacks permissions | Check enabled badge, Portal user token, and publish permissions |
| Release validation reports `version cannot be a SNAPSHOT` | Sending SNAPSHOT through release deployment workflow | Switch to snapshot repository endpoint and deploy-compatible workflow |
| Maven sends SNAPSHOT to internal repository | `distributionManagement` points to another `snapshotRepository` | Check URL and ID in POM/`settings.xml` |
| Gradle publish does not reach Central Portal Snapshots | Wrong repository URL or credentials | Check URL, user token, and specific publish task |
| HTTP 401 | Wrong token, used Portal password, or secret not provided | Generate/check Portal user token and secret mapping |
| HTTP 403 | Namespace lacks SNAPSHOT enabled or account lacks sufficient permissions | Check namespace status and entity permissions |
| Consumer does not see new build | SNAPSHOT/metadata cache in Maven or Gradle | Deliberately refresh dependencies with `-U` or `--refresh-dependencies` |
| Old SNAPSHOT disappeared | Repository cleaned up data after 90 days | Republish needed build or move to a stable release if ready |
| Team expects validation results yet sees none | SNAPSHOT does not run validation like releases | Run tests/checks in the team's CI; use a `VALIDATED` deployment to test releases if needed |

When investigating, record the namespace, GAV, repository URL, tool/plugin version, and error message. Do not put user tokens or signing keys in logs or tickets.

## 14. Practical Exercises

### Exercise 1: Enabling SNAPSHOT for a Namespace

The team verified namespace `com.acme.platform` yet has never published a SNAPSHOT.

**Question:** What actions must the namespace manager perform?

**Answer:** Sign in to Central Portal, open Namespaces, find `com.acme.platform`, open the three-dots menu, select Enable SNAPSHOTs, and confirm. Then verify the SNAPSHOT enabled badge on that exact namespace.

### Exercise 2: Do You Need to Submit a Ticket to Enable?

The namespace already appears in the Portal and the operator has namespace management permissions. The team wants to enable SNAPSHOTs.

**Question:** Do you need to open a Central Support ticket first?

**Answer:** Not in the normal flow. The feature can be enabled directly from the namespace menu. Only contact Support when the namespace or option is missing, permissions are wrong, or the action encounters an error.

### Exercise 3: Choosing the Right Endpoint

The POM has version `2.3.0-SNAPSHOT` yet `distributionManagement` points to the release endpoint.

**Question:** What needs to be fixed?

**Answer:** Configure the SNAPSHOT publishing path to `https://central.sonatype.com/repository/maven-snapshots/` using a SNAPSHOT-supporting plugin or Maven Deploy Plugin. Do not send SNAPSHOT versions through the release deployment workflow.

### Exercise 4: Maven Plugin Too Old

The project uses `central-publishing-maven-plugin` version 0.6.0 and wants to publish SNAPSHOTs directly.

**Question:** What needs to be checked?

**Answer:** Sonatype documentation requires plugin support for SNAPSHOTs starting in version 0.7.0 and above. Upgrade to a specific version verified by the project, pin the version, and test in a CI environment.

### Exercise 5: Consumer Does Not Receive New Build

The publisher deployed `2.3.0-SNAPSHOT` a second time, yet the Maven consumer still uses the old contents.

**Question:** How can this be checked?

**Answer:** Check repository metadata and run `mvn -U clean verify` to ask Maven to check for SNAPSHOT updates. With Gradle, you can run `--refresh-dependencies`. Only refresh when needed to avoid unnecessary network requests.

### Exercise 6: Using SNAPSHOTs in Production

A production application depends on `2.3.0-SNAPSHOT` because the team wants to always receive the latest build.

**Question:** What are the risks and how should it transition?

**Answer:** SNAPSHOT contents can change, skip release validation, and can be cleaned up after 90 days. Once the API is stable, release a version without the SNAPSHOT suffix, verify signatures/metadata, and update the production dependency to an immutable GAV.

### Exercise 7: Upload Succeeds Yet No Validation Results

The pipeline reports SNAPSHOT publish succeeded yet the team sees no deployment validation on the Deployments tab.

**Question:** Is this necessarily an error?

**Answer:** No. SNAPSHOTs are sent via a deploy-compatible repository and do not run component validation like releases, so there are no Validation Results under the regular deployment workflow. Inspect the artifacts in the snapshot repository and CI test results.

SNAPSHOT publishing should only be enabled for namespaces with clear management ownership and a need to share test builds. After enabling in Central Portal, configuring the right endpoint, credentials, and version lets Maven/Gradle send artifacts to the separate repository; pipelines must run tests themselves and record source revision details because SNAPSHOTs lack the validation and immutability guarantees of releases.

## Official References

- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — enabling SNAPSHOT for namespaces, publishing and consuming with Maven/Gradle.
- [Sonatype: Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/) — distinguishing SNAPSHOTs from the release deployment workflow.
- [Sonatype: Register a Namespace](https://central.sonatype.org/register/namespace/) — registering and verifying namespaces.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — configuring Central Publishing Maven Plugin and user tokens.

This document was cross-checked against current Sonatype guidance on November 30, 2026. Check official documentation before upgrading plugins or changing processes because endpoints, Portal UI, and service limits may be updated.
