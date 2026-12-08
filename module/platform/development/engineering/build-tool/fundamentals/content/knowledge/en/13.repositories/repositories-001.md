# Artifact Repositories and Their Role in Sharing Build Outputs

After building a Java project, we usually obtain one or more outputs such as a JAR, WAR, ZIP, metadata files, reports, or distribution packages. These files are collectively called **artifacts**. An artifact is only truly useful to a team when it can be identified, stored, retrieved, and reused consistently.

An **artifact repository** is a place that stores artifacts along with metadata so other projects, team members, or pipelines can find and use them. A repository can be a local repository on a machine, a remote repository managed by an organization, or a package hosting service. In the Java ecosystem, the Maven repository format is widely supported by both Maven and Gradle.

An artifact repository solves an important problem in the build workflow: how to share built outputs without manually sending JAR files or rebuilding from source in every consuming project. A module can be built once, published with metadata, and then used by many applications through clear coordinates and versions.

## 1. What is an Artifact?

An artifact is an output produced or distributed by a build process. For Java projects, common types include:

| Artifact | Content or Purpose |
|---|---|
| JAR | A Java library or application packaged as a Java Archive |
| WAR | A web application packaged for deployment to a servlet container or application server |
| ZIP/TAR | A distribution package containing the application, scripts, sample configurations, or resources |
| Sources JAR | Source code of a library, useful when reading or debugging dependencies |
| Javadoc JAR | API documentation generated from source code and comments |
| POM | Maven metadata describing coordinates, dependencies, and project information |
| Gradle Module Metadata | Metadata describing variants, capabilities, dependencies, and attributes of a Gradle component |
| Reports | Test results, coverage, code analysis, or security check outputs |

Not every generated file should be published to a shared repository. Identify which outputs need to be used by other projects or other pipelines. Temporary files, local logs, or intermediate outputs usually only need to be stored in the workspace or CI system with an appropriate retention period.

### 1.1. An Artifact is More Than Just a JAR File

When a project publishes a Java library, the repository typically stores both the binary artifact and metadata. For example, a library may be published as:

```text
com/example/catalog/catalog-core/1.4.0/
├── catalog-core-1.4.0.jar
├── catalog-core-1.4.0.pom
├── catalog-core-1.4.0-sources.jar
├── catalog-core-1.4.0-javadoc.jar
└── catalog-core-1.4.0.module
```

The exact files depend on the build tool and publishing configuration. The POM allows Maven and many other tools to understand basic dependencies. The `.module` file is Gradle metadata that can describe richer information, such as variants and their attributes. Sources and Javadoc JARs support library consumers during development.

If only a JAR file is shared without metadata, consumers may have to manually declare every transitive dependency or figure out compatible versions themselves. Metadata makes a repository a structured distribution point rather than just a folder of files.

## 2. Artifact Coordinates and Version Identification

In a Maven repository, a Java artifact is typically identified by its coordinates:

- `groupId`: the group or namespace of the organization/project;
- `artifactId`: the artifact name;
- `version`: the version;
- `packaging` or `type`: the output type, usually `jar`, `pom`, `war`;
- `classifier`: a suffix distinguishing variants such as `sources` or `javadoc`.

Example:

```text
groupId:    com.example
artifactId: catalog-core
version:    1.4.0
packaging:  jar
classifier: sources
```

Dependency coordinates are often written in shorthand:

```text
com.example:catalog-core:1.4.0
```

In Maven, coordinates can appear in the POM:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.4.0</version>
</dependency>
```

In Gradle:

```kotlin
dependencies {
    implementation("com.example:catalog-core:1.4.0")
}
```

Coordinates allow a consuming project to request the exact artifact without needing to know which machine holds the file or what the specific download URL is. The build tool uses the list of configured repositories to look up the artifact by coordinates.

### 2.1. Directory Structure in a Maven Repository

A Maven repository typically maps `groupId` to directories, followed by `artifactId` and `version`:

```text
repository-root/
└── com/
    └── example/
        └── catalog-core/
            └── 1.4.0/
                ├── catalog-core-1.4.0.pom
                ├── catalog-core-1.4.0.jar
                └── catalog-core-1.4.0-sources.jar
```

Dots in `groupId` are converted into subdirectories. This organization helps the repository serve lookups by coordinates and support version metadata.

### 2.2. Version as Part of the Contract

The version tells consumers which release they are requesting. When publishing a library, you should not change the contents of a release version that others are already using. For example, if `1.4.0` has been published and consumer projects have built against it, replacing the JAR file under the same coordinates will cause the same configuration to produce different results depending on when it was downloaded.

A safe convention is:

- release versions such as `1.4.0` are treated as immutable after publishing;
- content changes require creating a new version;
- snapshots or development versions are managed under separate policies;
- avoid dynamic versions in release environments when reproducible results are required.

## 3. Common Types of Artifact Repositories

### 3.1. Local Repository on a Developer Machine

Maven has a local repository, which defaults to:

```text
~/.m2/repository
```

This is a local cache and artifact storage area for the Maven user. When Maven downloads a dependency from a remote repository, it typically stores the downloaded copy here so subsequent builds can reuse it. When running `mvn install`, Maven installs the newly built artifact into the local repository.

Gradle also has its own dependency and metadata cache in the Gradle user home directory, typically `~/.gradle/caches`. This cache is not a local Maven repository that users can point to by default using `mavenLocal()`.

A local repository is useful for a single machine, but it is not a reliable sharing mechanism across team members. A dependency might exist on a developer's machine while being absent on CI or a teammate's machine. Therefore, you should not rely on locally installed artifacts as a mandatory input for a team workflow.

### 3.2. Remote Repository

A remote repository is a repository accessed over a network, usually via HTTPS. It can be operated by an organization or managed by a service provider.

Common types:

| Repository Type | Role | Usage Example |
|---|---|---|
| Hosted repository | Stores artifacts published by an organization or team | Internal libraries, product releases |
| Proxy repository | Proxies access to an external repository and caches artifacts | Caching Maven Central through a company repository manager |
| Group/virtual repository | Combines multiple repositories under a single URL | Providing one endpoint for dependency resolution |
| Public repository | Distributes artifacts publicly | Open-source libraries |
| Private repository | Accessible only to authorized users or systems | Internal artifacts or unpublished packages |

A repository manager such as Nexus Repository or Artifactory can provide the repository types above, manage access control, proxying, retention, and storage policies. GitHub Packages and similar services can also host packages according to organization/repository permissions.

### 3.3. Dependency Repositories vs. CI Artifact Storage

A CI server usually has a mechanism to store artifacts from a pipeline run, such as JARs, test reports, or logs attached to a build number. This is a way to share outputs from a single run or retain build evidence for a period of time.

Package repositories are generally more suitable for distributing components with stable coordinates and versions for consumption by multiple projects. CI artifact storage is suitable for downloading job outputs, inspecting results, or passing files between stages of the same pipeline.

Both systems can coexist:

- CI stores test reports and temporary artifacts for each build;
- release pipelines publish JARs/WARs along with metadata to a Maven repository;
- deployment pipelines fetch published artifacts for deployment.

Do not confuse a file attached to a CI job with a dependency that can be stably declared in a POM or Gradle build.

## 4. How Do Artifact Repositories Participate in the Build Process?

An artifact repository has two primary roles:

1. **Dependency resolution:** the build tool locates and downloads dependencies required by the project.
2. **Artifact publication:** the build tool uploads the project's outputs to a repository for other projects to use.

These two operations are related but have different configurations and access permissions. One URL may be configured for reading dependencies, while the publishing destination may be a separate hosted repository with separate credentials.

```mermaid
flowchart TD
    A[Source code] --> B[Build tool]
    C[Remote repositories] --> D[Resolve dependencies]
    D --> B
    B --> E[Compile, test and package]
    E --> F[Build artifacts]
    F --> G[Publish to hosted repository]
    G --> H[Another project resolves the artifact]
    H --> I[Build consumer application]
```

For example, the `catalog-core` project builds `catalog-core-1.4.0.jar` and publishes it to an internal repository. The `store-api` project declares `com.example:catalog-core:1.4.0`; when building, Maven or Gradle looks up these coordinates in the configured repositories and downloads the required artifact and metadata.

## 5. Maven: Declaring Repositories to Download Dependencies

Maven uses the `<repositories>` element in the POM to declare remote repositories that the project can use when resolving dependencies.

Example:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <name>Company Releases</name>
        <url>https://repo.example.com/repository/maven-releases/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

`id` identifies the repository and can be linked to credentials in `settings.xml`. The `releases` and `snapshots` settings control which types of versions are resolved from that repository.

In enterprise environments, repositories are often declared via `settings.xml`, mirrors, or shared configurations rather than repeating internal URLs in every POM. This allows teams to change endpoints centrally and control access to external repositories.

### 5.1. Mirrors and Repository Managers

Maven supports mirror configuration in `settings.xml`. A mirror can route repository requests to an internal repository manager:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.com/repository/maven-all/</url>
    </mirror>
</mirrors>
```

With appropriate configuration, Maven can access dependencies through a single internal endpoint. The repository manager proxies public repositories and serves hosted repositories according to organizational policy.

Do not blindly copy `mirrorOf` or URL values from examples without knowing your organization's network policy. A mirror can alter where Maven resolves all dependencies, so configuration must be managed consistently.

## 6. Maven: Publishing Artifacts to a Remote Repository

Declaring a repository for downloading dependencies does not mean the publishing destination is configured. Maven typically uses `<distributionManagement>` to describe the deployment destination for artifacts.

Example in a library's POM:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Company Releases</name>
        <url>https://repo.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Snapshots</name>
        <url>https://repo.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

When running:

```bash
./mvnw deploy
```

Maven goes through the default lifecycle and, in the `deploy` phase, uses the deployment configuration to publish the artifact and metadata to the corresponding repository. Release versions are sent to `repository`; snapshot versions are sent to `snapshotRepository` if both are configured.

### 6.1. Credentials in `settings.xml`

Do not put usernames, passwords, or tokens directly into a committed POM. Instead, configure servers in Maven `settings.xml` with an `id` matching the `id` in `distributionManagement`:

```xml
<servers>
    <server>
        <id>company-releases</id>
        <username>${env.REPO_USERNAME}</username>
        <password>${env.REPO_TOKEN}</password>
    </server>
    <server>
        <id>company-snapshots</id>
        <username>${env.REPO_USERNAME}</username>
        <password>${env.REPO_TOKEN}</password>
    </server>
</servers>
```

The environment variable names are examples only. CI should obtain tokens from a managed secret store, grant minimal required permissions, and avoid printing secret values to logs.

### 6.2. Distinguishing `install` and `deploy`

```bash
./mvnw install
```

`install` puts the artifact into the user's local Maven repository. It does not publish to a shared remote repository.

```bash
./mvnw deploy
```

`deploy` sends the artifact to the remote repository configured in `distributionManagement`. This is the step that shares build outputs with other machines or pipelines.

If a module only needs to be used by another project within the same Maven reactor, running `install` beforehand is not necessarily required. The Maven reactor can build related modules in the same run. `install` is useful when another project outside the reactor needs to consume a local artifact during development.

## 7. Gradle: Declaring Repositories to Download Dependencies

Gradle declares repositories used for dependency resolution in the `repositories` block:

```kotlin
repositories {
    mavenCentral()

    maven {
        name = "companyReleases"
        url = uri("https://repo.example.com/repository/maven-releases/")
    }
}
```

When Gradle resolves dependencies, it looks up artifacts by coordinates in the configured repositories. You can declare Maven, Ivy, or other repository types supported by Gradle.

For multi-module projects, repositories can be declared centrally in `settings.gradle.kts` using `dependencyResolutionManagement`, depending on the Gradle version and build structure:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            url = uri("https://repo.example.com/repository/maven-all/")
        }
    }
}
```

The `FAIL_ON_PROJECT_REPOS` mode forbids projects from adding their own repositories when configuration is centrally managed. This helps teams control dependency sources and reduces the risk of each module resolving from a different place.

## 8. Gradle: Publishing Artifacts with `maven-publish`

Gradle provides the `maven-publish` plugin to create publications and publish artifacts to Maven-compatible repositories.

Example for a Java library in `build.gradle.kts`:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "catalog-core"
        }
    }

    repositories {
        maven {
            name = "companyReleases"
            url = uri("https://repo.example.com/repository/maven-releases/")
            credentials {
                username = providers.environmentVariable("REPO_USERNAME").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}
```

`from(components["java"])` creates a publication from the Java component, including the appropriate artifacts and metadata. `group`, `artifactId`, and `version` determine the published coordinates.

Run the publish task generated by Gradle based on the publication and repository names, for example:

```bash
./gradlew publishMavenJavaPublicationToCompanyReleasesRepository
```

The task name is derived from the publication and repository names. You can view the generated tasks with:

```bash
./gradlew tasks --all
```

If you need to publish to the local Maven repository for testing:

```kotlin
publishing {
    repositories {
        mavenLocal()
    }
}
```

Then run the corresponding publish task. `mavenLocal()` writes to the local Maven repository, usually `~/.m2/repository`. This is a local testing approach, not a team-wide sharing mechanism.

### 8.1. Secure Credentials Configuration

Do not hardcode tokens in `build.gradle.kts`. The example above reads credentials from environment variables, and in CI you should ensure those variables are provided only to jobs authorized to publish. You can use the CI platform's secret store or a credential provider according to organizational policy.

Do not print credentials, include them in artifacts, or pass tokens as command-line arguments if the system may log process arguments. Publish tokens should have write access only to the required repository and be revocable when no longer used.

### 8.2. Publishing Sources and Javadoc

For Java libraries, you can generate sources JARs and Javadoc JARs so consumers can easily read and debug code:

```kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
```

When the publication is derived from `components["java"]`, additional artifacts configured for the Java component can be included in the publication as supported by Gradle. Inspect the publication and repository contents after publishing.

## 9. Gradle: Consuming Published Artifacts

A consuming project needs to declare the repository to resolve coordinates and dependencies:

```kotlin
repositories {
    maven {
        url = uri("https://repo.example.com/repository/maven-releases/")
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:catalog-core:1.4.0")
}
```

In Maven, the consuming project declares `<repositories>` and the corresponding dependency:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/repository/maven-releases/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>catalog-core</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

Once configured, the build tool can download the required JAR and metadata. If the repository requires authentication, the consumer needs read credentials in Maven `settings.xml` or Gradle credentials supplied via environment/secret store.

## 10. Releases, Snapshots, and Development Versions

An artifact repository typically distinguishes stable releases from versions under active development.

### 10.1. Release Versions

A release version such as `1.4.0` or `2.0.1` represents a specific release. Once published, its contents should remain immutable. If a bug is found, release a new version such as `1.4.1`.

The immutability rule ensures that:

- older builds can be reproduced;
- consumers know exactly which binary is being used;
- dependency caches behave predictably;
- CI and production do not silently receive different content under the same coordinates.

### 10.2. Maven SNAPSHOTs

Maven uses the `-SNAPSHOT` suffix for development versions, for example:

```xml
<version>1.5.0-SNAPSHOT</version>
```

A snapshot repository can store unique timestamped snapshot builds and metadata pointing to the latest snapshot. Thus, the same `1.5.0-SNAPSHOT` coordinates can be updated during development. This is intentional behavior, unlike immutable release versions.

Maven can be configured to download snapshots only from repositories that allow snapshots. Do not publish snapshots to a release repository if repository policy requires separating them.

### 10.3. Gradle and Changing/Dynamic Versions

Gradle can consume snapshot versions or dynamic versions, such as `1.+`. Dynamic versions are convenient during development, but they cause resolution results to potentially change over time. Gradle caches dependency resolution results for a period of time; cache settings and changing-module configuration affect when repositories are checked again.

For snapshot dependencies or modules whose contents change under the same coordinates, you can mark the dependency as changing when needed:

```kotlin
dependencies {
    implementation("com.example:catalog-core:1.5.0-SNAPSHOT") {
        isChanging = true
    }
}
```

The cache duration for changing modules can be adjusted in `resolutionStrategy`, but you should not set an overly short duration or use dynamic versions in release builds without a clear reason.

### 10.4. Locking Versions in Release Builds

For builds that need reproducibility, prefer specific versions and manage them centrally using Maven dependency management/BOMs or Gradle version catalogs/constraints. Avoid `latest.release`, `1.+`, or uncontrolled snapshots in release pipelines.

If snapshots are needed to integrate modules under active development, limit them to the corresponding development/CI environment and switch to release versions before shipping the product.

## 11. Repository Metadata and the Dependency Graph

Repositories do more than store JARs. Metadata helps build tools understand which dependencies an artifact needs and select the right variant.

### 11.1. POM Metadata

A POM can describe:

- artifact coordinates;
- packaging;
- direct dependencies;
- dependency management and parent/BOM information;
- project information and certain related configurations.

When Maven downloads a dependency, it typically downloads the POM to determine which transitive dependencies need to be resolved. If the POM is missing or incorrect, consumers may download the JAR but fail to resolve the libraries that the JAR requires.

### 11.2. Gradle Module Metadata

Gradle Module Metadata (`.module`) can describe variants, attributes, capabilities, and dependencies in a richer way than a Maven POM. For example, a library can publish variants dedicated to compile and runtime, or attribute-based compatibility information.

When publishing from Gradle with `maven-publish`, Gradle can publish Gradle metadata alongside the POM depending on configuration and plugin version. Gradle consumers can prefer Gradle metadata when the repository provides it and metadata is published. Maven consumers generally rely on the POM.

Therefore, when inspecting a publication, check the JAR, POM, and `.module` file if generated. Do not manually edit metadata without understanding its impact on consumers.

### 11.3. Classifiers and Variants

Classifiers distinguish artifacts with the same coordinates and version, such as `sources` or `javadoc`. Gradle variants describe different forms of using a component based on attributes and capabilities. They are related, but not synonymous.

Consumers typically declare the main dependency, and the build tool selects the appropriate artifact/variant. If metadata is declared incorrectly, consumers may receive the wrong artifact or miss dependencies.

## 12. Organizing Repositories for a Team

An organization may separate repositories by purpose:

```text
Repository Manager
├── maven-public (group/proxy)
│   ├── proxy-maven-central
│   └── proxy-other-public
├── maven-releases (hosted)
├── maven-snapshots (hosted)
└── maven-staging (hosted or staging area)
```

Some commonly useful conventions:

- `maven-public` is an aggregated read endpoint for dependencies, including proxies of public repositories and required internal repositories;
- `maven-releases` accepts only release versions, typically immutable;
- `maven-snapshots` accepts updatable development builds;
- a staging repository holds releases awaiting verification or approval before promotion to the release repository.

Actual names and structures depend on the repository manager. Some organizations use a single group repository for reading and separate hosted repositories for publishing. The key is that the team clearly understands which endpoint is used for resolution and which is used for deployment.

### 12.1. Read and Write Permissions

Not every developer needs permission to publish releases. A common permission model is:

- developers have read access to internal repositories;
- CI builds typically have read access to dependencies and permission to publish snapshots if allowed;
- release pipelines have permission to publish releases after passing approval steps;
- deployment services only need read access to the artifacts or packages to be deployed.

Separating read and write permissions reduces the risk of accidental publishes or overwriting artifacts. Use tightly scoped tokens with appropriate lifetimes.

### 12.2. Do Not Use a Repository as an Arbitrary Shared Folder

Artifact repositories are organized by coordinates and versions. Do not upload files with arbitrary names and ask others to guess URLs. Publish through build tools so that metadata, POMs, and checksums are generated in the proper format.

If you need to share a temporary file with another job, CI artifact storage may be more appropriate. If you need a versioned dependency with metadata, use a package repository.

## 13. Repositories in CI/CD

A pipeline typically interacts with repositories in two directions:

**Read:** download plugins, dependencies, and internal artifacts needed for the build.

**Write:** publish verified build outputs for consumption by other pipelines or applications.

An example workflow:

```mermaid
flowchart TD
    A[Checkout source] --> B[Resolve plugins and dependencies]
    B --> C[Compile and test]
    C --> D[Package artifact]
    D --> E[Verify artifact]
    E --> F{Release pipeline?}
    F -->|No| G[Store CI build artifact or publish snapshot]
    F -->|Yes| H[Publish immutable release]
    H --> I[Deploy by exact version]
```

CI should use the same repository policy as developer machines to avoid discrepancies in dependency sources. However, release pipelines must enforce stricter version and publishing permission controls than ordinary verification pipelines.

### 13.1. Sharing Artifacts Between Jobs

If job A builds a JAR and job B deploys that JAR, there are two common options:

- job A saves the JAR as a pipeline artifact; job B downloads that exact artifact from the same run;
- job A publishes the JAR to a repository with clear version/coordinates; job B resolves that version.

The first option works well when the artifact only needs to move within one pipeline or one run. The second option works well when multiple pipelines or projects need to consume the component over the long term.

Avoid having job B rebuild from source independently and assume the binary matches job A. If the goal is to deploy exactly what was tested, pass the tested artifact across stages.

### 13.2. Do Not Publish Every Commit as a Release

A CI pipeline can build every commit, but not every build is a release. You can:

- keep test reports and temporary binaries in CI;
- publish snapshots for development branches when the team needs early sharing;
- publish release versions only when release tags/versions and verification criteria are met.

This rule keeps the release repository from accumulating experimental builds and clarifies which artifacts are approved for production use.

## 14. Artifact Security and Integrity

Artifacts can contain code that runs in production applications, so provenance and integrity are critical.

### 14.1. Use HTTPS and Proper Credentials

Repository connections should use HTTPS. Credentials should be supplied via a secret store, credential manager, or user configuration files with restricted permissions. Do not commit tokens, passwords, or private keys to source repositories.

Do not share a single administrative account across all developers and pipelines. Separate read/write permissions, restrict repository scope, and rotate tokens according to organizational policy.

### 14.2. Checksums and Signatures

Checksums help detect downloaded files that do not match expected values. Repository managers and build tools can verify checksums according to metadata or configuration.

Digital signatures help verify that an artifact was signed by a trusted release key. For environments requiring a strict software supply chain, you can add signatures, provenance, SBOMs, and attestations to artifacts.

Checksums alone do not prove the publisher is trustworthy; they primarily confirm the content matches the provided checksum value. Signatures are only effective when public keys and verification policies are properly managed.

### 14.3. Do Not Overwrite Release Versions

If a release repository allows replacing files under the same coordinates/version, two resolutions of the same version may receive different binaries. Configure the repository to prevent release redeployment where policy supports it, and handle bad releases with a new version or a clear revocation process.

### 14.4. Controlling External Dependencies

A repository manager can proxy and cache public repositories. Teams can enforce allowlists, license checks, vulnerability scanning, checksum verification, or require approval for new dependencies. This provides visibility into where dependencies come from and reduces direct reliance on many external endpoints.

## 15. Dependency Caches vs. Repositories

A common mistake is treating a dependency cache and a repository as the same thing.

| Component | Role | Scope |
|---|---|---|
| Remote artifact repository | Source storing and distributing artifacts with coordinates/versions | Shared over the network |
| Maven local repository | Stores downloaded or locally installed artifacts | Per user/machine as configured |
| Gradle dependency cache | Caches resolved artifacts and metadata | Gradle user home of the machine or environment |
| CI artifact store | Stores job/pipeline outputs for download or cross-stage transfer | Within a CI system and retention policy |
| Build cache | Stores reusable task outputs based on inputs/outputs | Local or shared depending on configuration |

A repository stores outputs by coordinates and versions for distribution. A dependency cache retains downloads and metadata to avoid repeated network access. A build cache retains results of reusable build work. A CI artifact store retains files generated by a pipeline run.

### 15.1. Why You Should Not Depend on `mavenLocal()` in CI

`mavenLocal()` points to the local Maven repository on the machine. If a dependency exists only in a developer's local repository, a fresh CI runner will not find it. Conversely, a runner reusing a workspace/cache might accidentally resolve a stale artifact that was never officially published.

Publish internal artifacts to a shared repository if multiple machines or pipelines need to consume them. Use `mavenLocal()` primarily for testing publications locally, and never make it a mandatory source in release builds.

### 15.2. Caches Do Not Replace Exact Versions

Caching speeds up downloads, but it does not make dynamic versions immutable. If a build uses `1.+` or mutable snapshots, resolution results may change once the cache expires or is refreshed. Release builds should lock versions and use dependency verification/lockfiles where appropriate.

## 16. Common Errors When Working with Repositories

| Symptom | Possible Cause | Resolution Approach |
|---|---|---|
| Cannot resolve artifact | Wrong coordinates/version, wrong repository URL, or artifact not published | Check coordinates, URL, and repository contents |
| HTTP 401 | Missing or invalid credentials | Check token, server ID/credentials, and read permissions |
| HTTP 403 | Authenticated, but insufficient permissions | Request appropriate permissions; do not substitute an admin account |
| HTTP 404 | Artifact absent from repository or incorrect path | Check groupId/artifactId/version and accessed repository |
| Developer machine builds, CI fails | Dependency exists only in local cache/repository or CI lacks permissions | Publish to remote repository and configure CI credentials |
| JAR downloads, but transitive dependencies are missing | Incorrect or missing POM/metadata | Inspect POM/Gradle metadata published with the artifact |
| Consumer receives an old version | Cached snapshot/dynamic version or unchanged coordinates | Check metadata, cache policy, and resolved version |
| Two builds with the same version yield different results | Release artifact overwritten or dynamic dependencies | Do not redeploy releases; lock versions and inspect provenance |
| Publish succeeds, but consumer cannot see artifact | Published to wrong repository or consumer reads a different endpoint | Compare publication URL with repository resolution URL |
| Cannot publish snapshot | Snapshot repository denies writes or version lacks snapshot suffix per policy | Check version, snapshot repository, and write permissions |

### 16.1. Maven Diagnostics

Inspect the dependency tree:

```bash
./mvnw dependency:tree
```

Inspect the effective POM configuration:

```bash
./mvnw help:effective-pom
```

Run Maven with more verbose logging when you need to identify which repository is accessed:

```bash
./mvnw -X dependency:resolve
```

Debug logs may contain paths, configuration details, or environment data. Do not share unreviewed logs if they might contain secrets or internal information.

### 16.2. Gradle Diagnostics

Inspect the dependency report:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check why a specific version was selected:

```bash
./gradlew dependencyInsight \
    --dependency catalog-core \
    --configuration runtimeClasspath
```

Run with info logging:

```bash
./gradlew build --info
```

If you need to refresh the dependency cache for diagnostics, Gradle provides an option:

```bash
./gradlew build --refresh-dependencies
```

Do not use `--refresh-dependencies` as a default fix for every error. First identify which repository, coordinates, and metadata are causing the issue.

## 17. Controlled Artifact Publishing Workflow

An internal library publishing workflow may consist of the following steps:

1. **Determine coordinates:** group, artifact, and version following organizational conventions.
2. **Build:** compile source code and produce artifacts.
3. **Test:** run unit tests, integration tests, and required checks.
4. **Verify contents:** confirm JAR/WAR, POM, metadata, and dependencies are accurate.
5. **Verify version:** ensure the release version has not been used; ensure snapshots go to the proper repository.
6. **Verify publish permissions:** CI uses a token with write permissions for the right repository.
7. **Publish:** run `mvn deploy` or the corresponding Gradle publication task.
8. **Readback:** resolve the artifact from the consumer endpoint or re-download it to confirm the publication is usable.
9. **Record provenance:** save the commit, build number, version, and necessary provenance information.

A successful build alone does not prove the artifact was published properly. Confirm the coordinates, target repository, and metadata that consumers will use.

## 18. Choosing Where to Share Artifacts Based on Need

| Need | Appropriate Storage | Reason |
|---|---|---|
| A single developer testing a newly built JAR | Maven local repository or local build directory | Fast and intended only for local machine testing |
| Modules within the same Maven/Gradle multi-project build | Reactor or project dependency | The build tool manages internal dependencies within the same build |
| Multiple projects in an organization sharing a library | Hosted Maven repository or package registry | Provides coordinates, versions, metadata, and access control |
| Sharing outputs between stages of a single pipeline | CI artifact store | Tied to the run and easy to pass files between jobs |
| Distributing an open-source library | Public package repository | External users can resolve by coordinates |
| Storing container images | Container registry | Images have distinct identifiers and manifests suited for container workflows |
| Storing reports or logs from a build | CI artifact store or reporting system | Allows retention management per pipeline |

Do not dump every output into the same place. Choose the system based on how recipients need to locate, verify, and consume the artifact.

## 19. Checklists for Consuming and Publishing Projects

### Dependency-Consuming Project

- Does the repository URL point to the right read endpoint?
- Are the dependency coordinates and version accurate?
- Does the repository require credentials?
- Are credentials provided through a secure mechanism?
- Do the POM or Gradle metadata describe transitive dependencies accurately?
- Does the build use dynamic versions or snapshots that require a dedicated cache policy?
- Can CI resolve dependencies in a clean environment?

### Artifact-Publishing Project

- Do the group, artifact, and version follow conventions?
- Was the binary artifact built from the intended source/commit?
- Do the POM and metadata list the right dependencies and variants?
- Is the release version immutable and unpublished previously?
- Are snapshots sent to the snapshot repository?
- Do credentials follow least privilege and stay out of source control?
- Does the pipeline store necessary build/provenance information?

## 20. Hands-on Exercises

### Exercise 1 — Distinguish Local and Remote Repositories

Create a small Java library. Run Maven `install` or publish to `mavenLocal()` with Gradle. Locate where the JAR and POM files are stored. Then create another project that consumes that dependency from the local repository.

Document why the second project can run on your machine but might fail on a fresh CI runner.

### Exercise 2 — Publish to a Test Repository

If a test repository manager is available, configure separate hosted repositories for snapshots and releases. Publish a snapshot version, then create a consumer project that resolves that snapshot.

Do not use production repositories or broadly scoped write tokens for exercises.

### Exercise 3 — Maven `deploy`

Add `distributionManagement` to a POM, place server credentials in `settings.xml`, and run `mvn deploy` with a version compliant with repository policy. Verify that the artifact, POM, and metadata appear in the target repository.

### Exercise 4 — Gradle `maven-publish`

Apply the `maven-publish` plugin, create a publication from the Java component, configure a repository, and publish a test version. Inspect the JAR, POM, sources JAR, and Gradle Module Metadata if generated.

### Exercise 5 — Verify Consumer Dependency Resolution

Create another Maven or Gradle project declaring a dependency using the published coordinates. View the dependency tree or dependency report and confirm the correct version, transitive dependencies, and repository are used.

### Exercise 6 — Simulate Repository Errors

Test scenarios against a test repository: wrong version, wrong URL, missing read permission, or using a snapshot version with a release-only repository. Record the HTTP codes/logs and classify the root causes.

## 21. Self-Check Questions

1. What is an artifact? Why do Java artifacts usually require accompanying metadata?
2. What do `groupId`, `artifactId`, `version`, and `classifier` identify?
3. How does a local Maven repository differ from a remote repository in scope and purpose?
4. How can a repository manager provide hosted, proxy, and group repositories?
5. How does dependency resolution differ from artifact publication?
6. What are the roles of Maven `<repositories>` and `<distributionManagement>`?
7. How does `mvn install` differ from `mvn deploy`?
8. What two purposes do Gradle `repositories` and `publishing.repositories` serve?
9. What information does `maven-publish` generate from a publication and component?
10. Why should credentials not be placed directly inside a POM or build script?
11. How does a release version differ from a snapshot version?
12. Why should an already published release version not be overwritten?
13. How do POM and Gradle Module Metadata help consumers resolve dependencies?
14. How does a CI artifact store differ from a package repository in intended use?
15. Why should `mavenLocal()` not be a mandatory dependency source in CI?
16. When a developer build succeeds locally but CI fails to resolve an artifact, what should you check?
17. Why is it important to verify that an artifact can be resolved by consumers after publishing?

Once you understand the role of an artifact repository, you can trace the complete lifecycle of a build output: created from source, assigned coordinates and a version, published with metadata, and then resolved and consumed by other projects. An artifact repository is therefore part of the shared contract between teams and pipelines, enabling build outputs to be traced, governed, and reused consistently.
