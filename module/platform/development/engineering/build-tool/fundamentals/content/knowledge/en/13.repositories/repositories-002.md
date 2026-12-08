# Distinguishing Source Code Repositories from Artifact Repositories

In a Java project, teams typically work with at least two kinds of repositories. A **source code repository** stores source code, change history, and project configuration so team members can collaborate on development. An **artifact repository** stores built outputs—such as JARs, WARs, POMs, and metadata—so other projects or deployment environments can download and use them.

These two types of repositories are connected in the build workflow, yet they solve different problems. A Git repository manages source code changes. A Maven repository or Gradle-compatible artifact repository distributes dependencies and packaged outputs. Putting the wrong type of data in the wrong place makes development, releasing, and build reproducibility difficult.

## 1. Two Repository Types Solving Two Different Problems

| Criterion | Source Code Repository | Artifact Repository |
|---|---|---|
| Purpose | Manage source code and development history | Store and distribute generated or published packages/artifacts |
| Typical contents | `.java`, tests, build scripts, POM, README, CI workflows, project config | `.jar`, `.war`, `.pom`, metadata, checksums, source JARs, Javadoc JARs |
| Management unit | Repository, branch, commit, tag | Repository/package, coordinates, version, classifier, metadata |
| Primary operations | Clone, branch, commit, merge, tag, review | Resolve, download, install, publish, deploy, proxy/cache |
| Users | Developers, reviewers, CI | Build tools, CI, deployment systems, dependency-consuming projects |
| Examples | Git repository on GitHub, GitLab, Bitbucket, or internal Git server | Maven Central, Nexus Repository, JFrog Artifactory, or compatible package registries |
| History | Commit and branch history | Published artifact versions and their metadata |

For example, the Git repository of `order-service` contains `src/main/java`, `src/test/java`, and `pom.xml` or `build.gradle.kts`. When CI builds successfully, it produces `order-service-1.4.0.jar`. The corresponding JAR and POM can be published to an artifact repository so `billing-service` can declare it as a dependency.

The source code repository answers the question: "Which code and configuration produced this output?" The artifact repository answers the question: "Which built output can I download, with what version and metadata?"

## 2. What Does a Source Code Repository Store?

A source code repository is usually managed by a Version Control System (VCS), most commonly Git. A Git repository stores commits, branches, tags, and file contents corresponding to each state of the project.

A Java project might have a structure like this:

```text
order-service/
├── .git/
├── .gitignore
├── README.md
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── .github/                    # example CI configuration if using GitHub
    └── workflows/
```

Components commonly committed:

- Java source code and test source code.
- Build descriptor files such as `pom.xml`, `build.gradle`, or `build.gradle.kts`.
- Build wrappers and build tool version configuration.
- Shareable project configurations, such as formatters, static analysis, and CI workflows.
- Documentation on building, running, and contributing.
- Lock files or version catalogs if the project uses those mechanisms.

Output directories such as Maven's `target/` or Gradle's `build/` are usually not committed because they can be regenerated from source code and configuration. Local cache directories like `.gradle/` or data in `~/.m2/` are also not meant to be shared via Git.

### 2.1. Git Manages Changes, Not Maven Dependency Resolution

Git can store a JAR file if a user commits it, but Git does not natively provide dependency resolution by Maven coordinates, does not read POMs to find transitive dependencies, and does not manage Maven snapshot metadata.

A Git repository may hold a library's source code, but a Maven project generally cannot just declare a GAV and automatically download source from Git. Maven needs a published artifact in a compatible repository, or an explicitly configured separate build/source dependency mechanism.

Similarly, a Git tag `v1.4.0` marks a state of the source repository. It does not automatically publish `order-service-1.4.0.jar` to a Maven repository. CI or a release workflow must build and publish the artifact as a separate step.

## 3. What Does an Artifact Repository Hold?

An artifact repository is a service that stores and distributes generated or released packages. In Java, the common format is the Maven repository layout. An artifact repository can contain:

- JARs containing bytecode and resources.
- WARs used for web application deployment.
- POMs describing artifact coordinates and dependencies.
- Source JARs and Javadoc JARs published alongside.
- Metadata used to look up versions and snapshots.
- Checksums or signatures to support integrity/provenance verification.
- Other package types if supported by the repository manager, such as npm packages, container images, or packages from other ecosystems.

For example, a Maven repository may contain:

```text
repository-root/
└── vn/acme/order/order-service/1.4.0/
    ├── order-service-1.4.0.pom
    ├── order-service-1.4.0.jar
    ├── order-service-1.4.0-sources.jar
    ├── order-service-1.4.0-javadoc.jar
    ├── order-service-1.4.0.jar.sha1       # depends on repository
    └── order-service-1.4.0.pom.sha1       # depends on repository
```

This example illustrates the layout and possible files. Not every repository generates the same checksum types or requires source/Javadoc JARs.

An artifact repository is not just a shared folder. A repository manager can provide access control, authentication, release/snapshot policies, proxying to external repositories, caching, checksum verification, auditing, and cleanup of old versions.

## 4. What is a Maven Repository?

A Maven repository is where Maven locates and stores artifacts by coordinates, typically:

```text
groupId:artifactId:version
```

Example:

```text
vn.acme.order:order-service:1.4.0
```

Maven resolves coordinates into repository paths. For groupId `vn.acme.order`, artifactId `order-service`, and version `1.4.0`, the path is typically:

```text
vn/acme/order/order-service/1.4.0/
    order-service-1.4.0.pom
    order-service-1.4.0.jar
```

The POM tells Maven the artifact's metadata and related dependencies. The JAR contains the actual classes and resources. Maven may need both to resolve and use the dependency.

### 4.1. Local Repositories and Remote Repositories

Maven typically works with two groups of repositories:

- **Local repository**: located on the user's machine, defaulting to `~/.m2/repository`. Maven stores downloaded artifacts and artifacts installed locally via `mvn install`.
- **Remote repository**: a repository over a network, such as Maven Central or an organization's internal repository. Maven downloads dependencies from here and can publish artifacts to a remote repository with write permissions.

When a dependency is needed, Maven checks the local repository and uses remote repositories according to resolution/update policies. The local repository reduces network traffic, but it is not a place to share artifacts across an entire team.

An artifact installed solely via `mvn install` on machine A will appear in machine A's local repository. Machine B will not automatically have that artifact. To share across machines or CI, you must publish to a remote artifact repository or build the related modules together in the same reactor build.

### 4.2. Public Repositories and Internal Repositories

Some common repositories:

- Maven Central: a public repository used by many Java projects to download libraries.
- Nexus Repository: a repository manager that can host, proxy, or group multiple repositories.
- JFrog Artifactory: a repository manager supporting multiple package types and artifact distribution flows.
- GitHub Packages or GitLab Package Registry: package registries tied to source/CI management platforms that can store Maven packages.

An organization can use an internal repository manager as a unified access point. It can proxy Maven Central, store internal artifacts, and group repositories into a single endpoint to simplify developer/CI configuration.

## 5. How Do Source Repositories and Artifact Repositories Fit Into the Build Flow?

A typical Java development and distribution flow:

```text
Developer
   |
   v
Clone source repository (Git)
   |
   v
Edit source code / tests / build configuration
   |
   v
Commit and push / create Pull Request
   |
   v
CI checks out source at the selected commit
   |
   +------------------------------+
   |                              |
   v                              v
Resolve dependencies          Compile / test
from artifact repositories        |
   |                              v
   +--------------------------> Package JAR/WAR
                                  |
                                  v
                           Publish artifact
                                  |
                                  v
                         Artifact repository
                                  |
                                  v
                       Other projects / deployment
```

The source code repository is the input to the build. The artifact repository supplies input dependencies and receives output artifacts upon publishing. The same pipeline may read from multiple repositories and publish to another repository.

For example, `order-service` depends on `platform-security`. CI fetches `order-service` source from Git, downloads `platform-security:2.0.0` from a Maven repository, builds and tests it, and then publishes `order-service:1.4.0` to an internal repository. Another project can declare `order-service` as a dependency if that artifact is designed for reuse.

## 6. Configuring Maven to Read Dependencies from an Artifact Repository

In a POM, the `<repositories>` section declares where Maven can look for the project's dependencies. Example:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

`id` identifies the repository in Maven configuration and can be used to link to credentials in `settings.xml`. The URL points to the Maven repository endpoint, not the Git clone URL of the source repository.

Credentials are usually configured in user settings, for example:

```xml
<settings>
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.REPO_USER}</username>
            <password>${env.REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
```

The `<id>` inside `<server>` must match the repository or mirror id that Maven uses. In practice, how credentials are interpolated and secret policies work depend on Maven/CI configuration; do not commit real tokens into a source code repository.

### 6.1. Mirrors in `settings.xml`

Instead of declaring internal endpoints in every POM, an organization can configure a mirror in `settings.xml`:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>company-public-group</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.com/maven-public</url>
        </mirror>
    </mirrors>
</settings>
```

A mirror can route repository requests through the company's repository manager. The repository manager can proxy public repositories and host internal artifacts. This gives Maven a single unified access point while the organization manages network policy, authentication, and caching on the server side.

### 6.2. Distinguishing Where to Read Dependencies vs. Where to Publish Artifacts

Maven uses `<repositories>` to read dependencies. Publishing artifacts is typically configured via `<distributionManagement>` and credentials in `settings.xml`:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

`<repositories>` and `<distributionManagement>` serve different roles. An endpoint used to download dependencies is not necessarily an endpoint permitted for writes. CI usually has broader read permissions than publish permissions; only release jobs are granted write credentials to the release repository.

## 7. Configuring Gradle to Read Dependencies from an Artifact Repository

Gradle declares dependency repositories in `repositories`:

```kotlin
repositories {
    mavenCentral()

    maven {
        name = "companyPublic"
        url = uri("https://repo.example.com/maven-public")
    }
}

dependencies {
    implementation("vn.acme.platform:platform-security:2.0.0")
}
```

Gradle uses dependency coordinates to look up module metadata and artifacts. Depending on the repository, metadata can be a Maven POM, Gradle Module Metadata, or other metadata supported by Gradle.

If the repository requires authentication, credentials can be read from environment variables:

```kotlin
repositories {
    maven {
        url = uri("https://repo.example.com/maven-public")
        credentials {
            username = System.getenv("REPO_USER")
            password = System.getenv("REPO_TOKEN")
        }
    }
}
```

In real configurations, handle cases where environment variables are missing and avoid printing credentials to logs. Do not write real users/tokens directly into committed build scripts.

### 7.1. Plugin Repositories vs. Dependency Repositories

Gradle can use different repositories for plugins and dependencies:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri("https://repo.example.com/gradle-plugins")
        }
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven {
            url = uri("https://repo.example.com/maven-public")
        }
    }
}
```

`pluginManagement.repositories` is used to resolve Gradle plugins. `dependencyResolutionManagement.repositories` or `repositories` in build scripts is used to resolve project dependencies according to build policy. When plugins fail to download while application dependencies download normally, check the corresponding repository group.

## 8. Publishing Artifacts from a Java Project

After a successful build, artifacts can be published to a repository for other projects to consume. Publishing is a separate step from committing source code.

### 8.1. Maven: `install` and `deploy`

Two common commands:

```bash
./mvnw install
```

`install` builds and installs the artifact into the local repository of the machine running Maven, usually `~/.m2/repository`. It is useful when testing a module or consuming that artifact from another project on the same machine.

```bash
./mvnw deploy
```

`deploy` runs the necessary phases and publishes the artifact to the remote repository configured in `distributionManagement`, using the corresponding credentials in Maven settings or the environment's authentication mechanism.

Therefore, `install` does not mean publishing to a shared server. If colleagues cannot find an artifact after you run `mvn install`, that is normal behavior: the artifact only exists in your local repository.

### 8.2. Gradle: `maven-publish`

Gradle has the Maven Publish plugin to publish artifacts:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "vn.acme.platform"
version = "2.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "companyReleases"
            url = uri("https://repo.example.com/maven-releases")
            credentials {
                username = System.getenv("REPO_USER")
                password = System.getenv("REPO_TOKEN")
            }
        }
    }
}
```

With this configuration, the publication extracts information from the Java component and publishes under the project's `group`, `artifactId`, and `version` coordinates. Specific task names are generated by Gradle based on the publication and repository; you can inspect tasks with:

```bash
./gradlew tasks --all
```

After verifying the configuration, run the publish task matching the publication/repository name. Do not grant publish credentials to every regular build if only a release pipeline needs write access.

## 9. A Sources JAR is Not a Source Code Repository

Artifact repositories sometimes store `-sources.jar` and `-javadoc.jar` files. These files are easily confused with a source code repository.

- **Source code repository** stores development history, commits, branches, tags, build configuration, and usually the entire project codebase.
- **Sources JAR** is an artifact attached to a published version, typically containing the `.java` files corresponding to the binary so IDEs can display source when debugging or navigating.
- **Javadoc JAR** is an artifact containing generated API documentation.

A Sources JAR does not replace a Git repository: it typically does not contain commit history, branches, issues, pull requests, pipelines, or all project files. Conversely, a Git repository does not automatically provide released binary JARs for dependency resolution.

Some repository managers can store source archives or link to source control metadata. Even so, the functions and purposes of source repositories and artifact repositories must still be kept distinct.

## 10. Repository Managers: Hosted, Proxy, and Group Repositories

In an organization, a repository manager such as Nexus Repository or Artifactory often provides multiple logical repository types:

| Repository Type | Role |
|---|---|
| Hosted repository | Stores artifacts published by the organization itself |
| Proxy repository | Forwards requests to external repositories and caches downloaded artifacts |
| Group/virtual repository | Combines multiple repositories into a single endpoint for client access |

For example, an organization may configure:

```text
company-maven-public
├── hosted: company-releases
├── hosted: company-snapshots
└── proxy:  maven-central-cache
```

Developers configure a single `company-maven-public` endpoint to download dependencies. Release CI publishes to `company-releases` or `company-snapshots` depending on the version. The repository manager handles write permissions and separate policies for each type.

Proxy repositories reduce Internet downloads, speed up builds, and help organizations control dependency sources. However, caching does not replace version and artifact provenance management; proper update policies, security checks, and retention policies are still needed.

## 11. Versions and Artifact Immutability

Source code repositories and artifact repositories use different identification schemes. A Git commit is identified by a hash; an artifact is typically identified by coordinates and version.

Example:

```text
Git commit:  7f3a... (illustrative hash)
Git tag:     v1.4.0
Maven GAV:   vn.acme.order:order-service:1.4.0
```

A tag can point to the commit used to create a release. The release pipeline builds the source at that tag and publishes the artifact with the corresponding version. Mapping tags to artifact versions is a project release convention; Maven does not automatically know which Git tag produced a JAR without accompanying metadata or provenance.

### 11.1. Release Repositories and Snapshot Repositories

Typically, organizations separate:

- Release repository: stores stable versions like `1.4.0`, usually enforcing a no-overwrite policy.
- Snapshot repository: stores development versions like `1.5.0-SNAPSHOT`, which can be updated multiple times.

Maven can configure release and snapshot repositories in `distributionManagement`. Repository managers also usually enforce separate policies allowing/disallowing snapshots and releases.

Do not reuse a release version for different binary content. If the same release coordinates return different contents over time, two machines may produce different builds even though the POM did not change. Snapshots are allowed to change according to metadata, so they are unsuitable as immutable inputs for release workflows.

## 12. Security and Access Control

Both source code repositories and artifact repositories can hold sensitive data, though their risks and access permissions differ.

For source repositories:

- Control read/write permissions, branch protection, and reviews.
- Do not commit tokens, passwords, private keys, or configuration files containing credentials.
- Use the CI platform's secret store to provide credentials.
- Review files added to commits, including accidental build outputs or archives.

For artifact repositories:

- Grant dependency read permissions to developers/CI as needed.
- Grant separate publish permissions to release pipelines or teams.
- Separate snapshot and release publish permissions if required by policy.
- Use HTTPS and organizationally supported authentication mechanisms.
- Control version overwriting, retention, checksums, and signatures.
- Track provenance of dependencies and published artifacts.

Do not place repository credentials in POMs, build scripts, or committed files. Maven typically retrieves credentials from `settings.xml` in the user/CI environment; Gradle can read from environment variables or secret providers. Avoid printing secret values to logs.

## 13. Linking Source and Artifacts for Traceability

A published artifact should have a way to trace back to the source and process that produced it. Useful information includes:

- Git repository URL.
- Commit hash or release tag.
- Published GAV and version.
- Build number or pipeline run ID.
- JDK and build tool versions.
- Dependency list or SBOM if required by workflow.
- Checksums/signatures and provenance information if supported by the system.

This information can be stored in manifests, build metadata, artifact properties, release notes, or a dedicated provenance system. Not all artifact formats natively carry all of the fields above; the pipeline must decide which metadata must be emitted.

Example release convention:

```text
Git tag:        order-service-v1.4.0
Source commit:  <commit hash>
Maven GAV:      vn.acme.order:order-service:1.4.0
Artifact:       order-service-1.4.0.jar
Pipeline:       release-2026-0142
```

When an incident occurs in production, the team can use the GAV to locate the deployed binary, and then use the commit hash or tag to trace back to the exact source that built it.

## 14. Common Scenarios and Troubleshooting

| Scenario | Common Cause | Resolution |
|---|---|---|
| Code pushed to Git, but other projects cannot download the JAR | Artifact has not been published to the Maven repository | Run the publish/deploy pipeline or build and publish per team workflow |
| Ran `mvn install`, but teammates cannot see the dependency | Artifact exists only in the local repository of the current machine | Publish to a remote artifact repository |
| Maven downloads public dependencies, but fails on internal artifacts | Internal repository not declared, wrong mirror, or missing permissions | Check POM/settings, URL, server id, and credentials |
| CI cannot download an artifact that works locally | Artifact was only installed locally or CI uses different repositories/settings | Publish artifact to shared repository and configure CI accordingly |
| Cannot publish release | Credentials only have read access, wrong URL, or version already exists under immutability policy | Check `distributionManagement`, write permissions, and use a new version |
| Newly published dependency, yet build still uses old version | Local cache, snapshot metadata, or update policy | Verify version, metadata, and refresh dependencies per tool mechanism |
| Cannot find source code when debugging dependency | Sources JAR not published or IDE failed to download sources | Publish/attach sources and check IDE/source attachment |
| Git tag exists, but artifact does not exist | Tag only marks source; release publish step was not run | Check release pipeline and artifact repository |

## 15. Practice: Tracing a Library from Source to Consumer

Suppose a team has a library `platform-security` and an application `order-service`.

**Step 1 — Develop the library.** A developer clones the `platform-security` Git repository, edits Java sources, tests, and build files, then commits/pushes changes.

**Step 2 — Create a release.** The team creates tag `v2.0.0` after review and testing. CI checks out the corresponding commit, builds using the wrapper, runs tests, and produces the JAR/POM.

**Step 3 — Publish the artifact.** The pipeline publishes coordinates `vn.acme.platform:platform-security:2.0.0` to the release repository. The repository stores the JAR, POM, and related metadata.

**Step 4 — Consume the dependency.** `order-service` declares:

```xml
<dependency>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-security</artifactId>
    <version>2.0.0</version>
</dependency>
```

Maven downloads the artifact from the remote repository or uses a copy already present in the local repository. Building `order-service` does not require cloning `platform-security` source to use the published JAR.

**Step 5 — Trace back on failure.** The team identifies the GAV of the library used by the application, inspects the artifact in the repository, and then uses release metadata/tag/commit to locate the exact corresponding source.

This workflow shows how source repositories and artifact repositories collaborate: the source repository manages the creation process; the artifact repository distributes the created outputs.

## 16. When Should You Use Git Submodules or Multi-Module Builds?

Sometimes a team wants to use another project's source directly instead of fetching binary artifacts. You may encounter Git submodules, Git subtrees, Gradle composite builds, or Maven multi-module/reactor builds.

These mechanisms serve to combine source projects or modules during development/building. They do not turn Git into a Maven artifact repository.

- A Git submodule references another Git repository at a specific commit.
- Gradle multi-project/composite builds combine multiple projects in the same build or build logic.
- Maven multi-module groups multiple modules into a reactor build to build according to dependency relationships.
- An artifact repository provides published binaries/packages so consumers can resolve independently of source checkouts.

Which approach to choose depends on whether the team wants to co-develop sources simultaneously, share released binaries, or build multiple modules at once. For dependencies consumed by many independent projects, publishing versioned artifacts usually provides clearer distribution and release control.

## 17. Key Takeaways

- Source code repositories manage project files, commits, branches, tags, and change history; artifact repositories store built packages and metadata for distribution.
- A Git tag does not automatically publish a JAR/WAR; a separate pipeline or publish/deploy command is required.
- Maven's local repository (`~/.m2/repository`) serves only the current machine; `mvn install` does not publish for the entire team.
- Remote artifact repositories store dependencies and published artifacts; repository managers can host, proxy, and group multiple repositories.
- Maven `<repositories>` is used to read dependencies; `<distributionManagement>` specifies where to publish artifacts.
- Gradle separates plugin resolution repositories and dependency repositories; both Maven and Gradle have separate publishing mechanisms.
- `-sources.jar` is an attached artifact for IDE source viewing, not a replacement for a Git source repository.
- Release versions should be immutable; snapshots can change according to metadata and repository policy.
- Separate dependency read permissions from publish permissions, store credentials in secret stores, and link artifacts to source commits/tags for traceability.

When designing a Java build workflow, let the source code repository serve as the source of truth for code and configuration, and let the artifact repository serve as the distribution point for built and version-controlled packages. CI connects the two: fetching source, downloading dependencies, building/testing, and publishing artifacts with sufficient metadata for consumers to use and for the team to trace back to the commit that produced them.
