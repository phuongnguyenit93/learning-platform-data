# Public Repositories, Internal Repositories, and Repository Managers

A Java project rarely contains every library the application needs. During a build, Gradle must locate and download dependencies, plugins, or artifacts from storage locations outside the project. These locations are called **repositories**. A repository can be public on the Internet, operated privately by an organization on an internal network, or served through a repository manager to centralize storage, proxying, governance, and artifact distribution.

Understanding repository types helps configure builds to point to the right places, control dependency sources, protect credentials, and make builds more reliable. It is also important to distinguish repositories used to **read dependencies** from repositories used to **publish artifacts**: they may reside on the same server yet serve two distinct workflows.

## 1. What is a Repository in the Build Process?

A repository is a place storing artifacts alongside metadata so build tools can search for and download them by coordinates. In the Java ecosystem, the common format is the Maven repository layout. An artifact is typically identified by these components:

- `group`: the group or namespace of the artifact.
- `artifact`: the module name.
- `version`: the version.
- `classifier` (if present): a variant such as `sources`, `javadoc`, or another supplementary artifact type.
- `extension`: the file format such as `jar`, `pom`, `module`, or `zip`.

Example dependency coordinates:

```text
org.apache.commons:commons-lang3:3.14.0
```

This can be read as the artifact `commons-lang3`, belonging to group `org.apache.commons`, version `3.14.0`. In the Maven repository layout, paths are typically organized by group, artifact, and version:

```text
org/apache/commons/commons-lang3/3.14.0/
├── commons-lang3-3.14.0.pom
├── commons-lang3-3.14.0.jar
└── commons-lang3-3.14.0-sources.jar
```

Gradle reads metadata to determine which transitive dependencies an artifact has, which variant is suitable, and which files need to be downloaded. Metadata can be a Maven POM, Gradle Module Metadata, or other metadata supported by the repository.

A repository does not have to be a directory on disk. It can be an HTTP(S) endpoint, a cloud service, or an internal server. Gradle uses repository configuration to access and resolve dependencies.

## 2. Public Repositories

A public repository is a repository widely accessible over the Internet, usually requiring no account or only requiring an account for special operations. Familiar examples are Maven Central and the Gradle Plugin Portal.

A Java project can declare Maven Central in `build.gradle`:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

Or using Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Gradle searches for dependencies in declared repositories and downloads required metadata and artifacts. Public repositories are convenient because teams do not need to operate their own storage infrastructure for common libraries.

### Advantages

- Easy access and a vast artifact ecosystem.
- No need to self-host every third-party library.
- Generally backed by high availability and professional content delivery networks.
- Well-suited for common open-source dependencies.

### Limitations and Management Considerations

- Builds depend on Internet connectivity and external service availability.
- Some corporate networks block or restrict direct access.
- Teams struggle to enforce internal policies if every project accesses arbitrary public sources.
- Never assume every artifact on the Internet is trustworthy simply because it can be downloaded from a public repository.
- A dependency may disappear, have its metadata altered, or contain security issues; explicit versions and appropriate verification mechanisms are necessary.

Public repositories are a good source for third-party dependencies, though organizations with stricter governance requirements typically place an internal repository manager in front as a shared access point.

## 3. Internal (Private) Repositories

An internal repository is a repository controlled by an organization or project team. It may be accessible only on the corporate network, over VPN, or via accounts and tokens. This repository typically stores:

- Internal libraries developed by teams.
- Artifacts built and published from organizational pipelines.
- Cached copies of public dependencies.
- Private Gradle or Maven plugins used internally within the company.
- Experimental artifacts, snapshots, or unreleased builds.

Example configuration of an internal Maven repository in Gradle:

```kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.com/maven/releases")
    }
}

dependencies {
    implementation("com.example.platform:logging-api:2.4.0")
}
```

Here, the dependency `com.example.platform:logging-api:2.4.0` is fetched from the organization-managed repository if that repository holds the corresponding artifact and metadata.

### Benefits of an Internal Repository

- **Sharing private artifacts:** teams can consume internal libraries via standard coordinates.
- **Source governance:** administrators decide which sources are allowed to be accessed or proxied.
- **Speed:** frequently used dependencies can be cached close to the build environment.
- **Restricted network support:** build machines can reach the internal repository instead of connecting directly to the Internet.
- **Lifecycle management:** separation of releases, snapshots, experimental artifacts, and retention policies.
- **Access control:** granular read, publish, delete, or admin permissions per team.

### Operational Considerations

An internal repository requires operations: account management, permissions, backups, disk capacity, TLS certificates, retention policies, high availability, and monitoring. If the internal repository goes down, multiple pipelines may fail simultaneously.

You should also avoid letting each team spin up its own separate repository without unified versioning or access policies. An internal repository is valuable when the organization governs provenance, publishing practices, and artifact consumption.

## 4. Repository Managers

A repository manager is a service sitting between build tools and repositories. It does more than store files—it also provides governance, proxying, caching, permission control, and artifact distribution capabilities.

Common enterprise products include Sonatype Nexus Repository and JFrog Artifactory. Platforms such as GitHub Packages or GitLab Package Registry can also provide package registries/repositories for organizations, though their governance and proxy feature sets differ.

A repository manager typically provides three primary repository types:

| Repository Type | Role | Usage Example |
|---|---|---|
| Hosted/local | Stores artifacts published by the organization | `com.example:inventory-api:1.5.0` |
| Proxy/remote | Represents an external repository and caches downloaded artifacts | Proxying Maven Central |
| Group/virtual | Combines multiple repositories into a single client endpoint | One URL combining internal releases and public proxies |

Specific terminology varies by product. Nexus commonly uses hosted, proxy, and group repositories; Artifactory commonly uses local, remote, and virtual repositories. The shared idea is distinguishing where internal artifacts are stored, what represents external sources, and what provides a unified endpoint for clients.

```mermaid
flowchart TD
    A[Gradle builds] --> B[Internal repository manager]
    B --> C[Hosted repository\nCompany artifacts]
    B --> D[Proxy repository\nPublic repositories]
    B --> E[Group / virtual repository]
    D --> F[Maven Central / other public sources]
    C --> E
    D --> E
    E --> B
```

The diagram illustrates the conceptual flow: clients can target a single internal endpoint; the repository manager decides whether an artifact resides in a hosted repository or must be fetched through a proxy.

## 5. Hosted, Proxy, and Group/Virtual Repositories

### Hosted Repositories

A hosted repository stores artifacts controlled by the organization. A pipeline publishing an internal library to a release repository uploads artifacts here. Administrators configure who can publish and who can download.

Normally, release repositories should be separated from snapshot/development repositories. Releases are versions treated as immutable once published; snapshots can be updated during development depending on policy.

### Proxy Repositories

A proxy repository represents an external source. When a client requests an artifact, the repository manager can fetch it from the upstream source, cache metadata and files, and serve subsequent requests from cache.

For example, a company creates a proxy for Maven Central. Gradle only needs to reach the internal endpoint; the repository manager handles contacting Maven Central when needed.

Proxies help:

- Reduce repeated downloads from the Internet.
- Reduce direct dependence of every build machine on external services.
- Enforce allow or block policies on sources/artifacts.
- Centralize access logs and diagnostics.

A proxy does not automatically prove an artifact is safe. Organizations still need source verification, checksum/signature checks where available, quarantine policies, and vulnerability scanning if required.

### Group or Virtual Repositories

A group/virtual repository merges multiple repositories into one logical endpoint. For example, an endpoint `maven-public` might include internal releases, internal snapshots, and a Maven Central proxy.

Gradle declares a single URL:

```groovy
repositories {
    maven {
        name = 'companyMaven'
        url = uri('https://repo.example.com/repository/maven-public/')
    }
}
```

Clients do not need to know each underlying member repository. Administrators can adjust the members behind the endpoint with minimal changes to project build scripts.

However, group/virtual repositories must be configured carefully regarding search order, access permissions, snapshot/release policies, and preventing internal artifacts from being spoofed by a public source sharing the same coordinates.

## 6. Configuring Repositories in Gradle

Gradle has multiple repository configuration scopes. Choose the right scope based on the type of artifact to resolve.

### Dependency Repositories

In a project build script, the `repositories` block usually declares where to search for project dependencies:

```kotlin
repositories {
    mavenCentral()
    maven {
        name = "internal"
        url = uri("https://repo.example.com/repository/maven-public/")
    }
}
```

In multi-project builds, repositories can be centrally managed in `settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            name = "companyMirror"
            url = uri("https://repo.example.com/repository/maven-public/")
        }
    }
}
```

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` forbids projects from declaring their own repositories; if a project attempts to add a repository, Gradle throws an error. This helps organizations maintain a consistent dependency source policy. Other modes such as `PREFER_SETTINGS` and `PREFER_PROJECT` have different precedence behaviors; choose according to build policy.

### Plugin Repositories

Gradle plugins are resolved in the `pluginManagement` scope in settings, not just from project `repositories`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "companyGradlePlugins"
            url = uri("https://repo.example.com/repository/gradle-plugins/")
        }
    }
}
```

If an organization mirrors the plugin repository through an internal server, that endpoint must host or proxy both the plugin marker and implementation artifacts that Gradle requires. Simply adding Maven Central to dependency repositories does not ensure the plugin DSL can resolve plugins.

### Repositories Used for Publishing

The repository receiving artifacts published by a project is configured separately, typically via `publishing.repositories` of the Maven Publish Plugin. A URL appearing in `repositories` for reading dependencies does not mean Gradle will automatically publish artifacts there.

## 7. Repository Order and Artifact Provenance

When declaring multiple repositories, Gradle searches for metadata and artifacts across the configured repositories. Declaration order matters during search. When a module is found and selected from a repository, Gradle binds artifact resolution for that module to that repository; do not assume Gradle will take a POM from one repository and arbitrarily pull the JAR with the same coordinates from another.

Example:

```groovy
repositories {
    maven {
        name = 'internalFirst'
        url = uri('https://repo.example.com/repository/releases/')
    }
    mavenCentral()
}
```

If the same artifact coordinates exist in multiple sources, order and metadata can influence which source is used. For internal artifacts, prevent a public repository from serving the same coordinates as an internal artifact. Using dedicated namespaces/groups, content filters, and a repository manager helps reduce dependency confusion risks.

### Content Filters

You can restrict a repository to serve only certain groups or modules:

```kotlin
repositories {
    maven {
        name = "internalLibraries"
        url = uri("https://repo.example.com/repository/releases/")
        content {
            includeGroupByRegex("com\\.example(\\..*)?")
        }
    }

    mavenCentral {
        content {
            excludeGroupByRegex("com\\.example(\\..*)?")
        }
    }
}
```

This example reserves the `com.example` group for the internal repository and excludes that group from Maven Central. Ensure the regex matches actual namespaces and repositories are configured consistently.

For cases where a module must only be resolved from a specific repository, Gradle also supports `exclusiveContent`:

```kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "companyOnly"
                url = uri("https://repo.example.com/repository/releases/")
            }
        }
        filter {
            includeGroup("com.example.internal")
        }
    }

    mavenCentral()
}
```

`exclusiveContent` states that the filtered content may only be searched in the designated repository; Gradle enforces that exclusivity when evaluating repositories within that configuration scope. This mechanism helps protect internal namespaces from being resolved from other sources.

## 8. Authentication When Accessing Internal Repositories

Internal repositories often require authentication. Gradle supports configuring credentials for Maven repositories:

```kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.com/repository/maven-releases/")
        credentials {
            username = providers.gradleProperty("repoUser").orNull
            password = providers.gradleProperty("repoPassword").orNull
        }
    }
}
```

Project properties can be supplied via `~/.gradle/gradle.properties` on developer machines or via environment variables/secrets in CI. Example personal machine configuration:

```properties
repoUser=developer-account
repoPassword=replace-with-a-secret
```

Do not commit files containing passwords or tokens to the repository. Property names in the example are illustrative; organizations may use different naming conventions.

Credentials can be read from environment variables:

```kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.com/repository/maven-releases/")
        credentials {
            username = providers.environmentVariable("REPO_USER").orNull
            password = providers.environmentVariable("REPO_TOKEN").orNull
        }
    }
}
```

In CI, the platform secret store should supply these variables only to jobs with required permissions. Avoid printing values to logs, embedding them into artifacts, or sharing credentials with publish permissions across jobs that only need read access.

Some repositories support tokens, header authentication, or other authentication schemes. Use the credentials type matching the server and avoid building custom secret-passing mechanisms via URL query strings.

## 9. Reading Dependencies and Publishing Artifacts Are Two Different Flows

A project may both read dependencies from repositories and publish its own artifacts. These two configurations serve different purposes:

| Activity | Gradle Configuration | Goal |
|---|---|---|
| Resolve dependencies | `repositories {}` or `dependencyResolutionManagement` | Find and download artifacts needed by the build |
| Resolve plugins | `pluginManagement.repositories` | Find Gradle plugins and plugin markers |
| Publish artifacts | `publishing.repositories` | Upload artifacts produced by the project |

Example Maven publishing with the Maven Publish Plugin:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.internal"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.com/repository/maven-releases/")
            credentials {
                username = providers.gradleProperty("repoUser").orNull
                password = providers.gradleProperty("repoPassword").orNull
            }
        }
    }
}
```

Once configured, Gradle provides publish tasks matching the publication and repository, for example:

```bash
./gradlew publish
```

Specific task names depend on the publication and repository names. `publish` uploads the artifact to the configured repository; it does not mean the application has been deployed to a production server.

In practice, teams should separate read and publish permissions. Developers or CI test runs may only need read permissions. Only approved release pipelines need credentials with write permissions.

## 10. Release Repositories and Snapshot Repositories

Many repository managers separate release and snapshot artifacts into distinct repositories.

- **Release repository:** stores released versions such as `1.0.0`, `2.3.1`. Release artifacts are generally treated as immutable after publishing.
- **Snapshot repository:** stores development versions such as `1.1.0-SNAPSHOT`. Contents can be updated with new builds depending on ecosystem and server snapshot rules.

Do not overwrite a release version already used by consumers. If an artifact needs a fix, publish a new version so users can trace and reproduce builds. With snapshots, understand metadata and cache policies because the same snapshot coordinates can point to updated contents.

Example declaring two repositories:

```groovy
publishing {
    repositories {
        maven {
            name = 'releases'
            url = uri('https://repo.example.com/repository/maven-releases/')
        }
        maven {
            name = 'snapshots'
            url = uri('https://repo.example.com/repository/maven-snapshots/')
        }
    }
}
```

In real builds, repositories are usually selected based on version or publication target, avoiding publishing the same version to multiple locations without clear policy.

## 11. Gradle Dependency Cache vs. Repository Manager Cache

There are two caching layers that are easily confused:

1. **Gradle dependency cache:** resides on the build machine, storing resolved metadata and artifacts so subsequent builds do not re-download everything.
2. **Repository manager proxy cache:** resides on the internal server, storing copies of artifacts from external repositories so multiple build machines can share them.

```mermaid
flowchart LR
    A[Developer / CI] --> B[Gradle dependency cache]
    B --> C[Internal repository manager]
    C --> D[Proxy cache]
    D --> E[Public repository]
```

When a dependency is already in the Gradle cache and valid according to resolution state, Gradle may not send a request to the repository on the next build. When Gradle needs to download an artifact, the repository manager can serve it from its proxy cache without hitting the Internet.

These two caches address different scopes. Clearing the Gradle cache on one machine does not clear the repository manager's cache. Conversely, clearing the proxy cache on the server does not automatically delete artifacts cached on developer machines.

Caching can also delay noticing changes in a repository, especially with dynamic metadata or snapshots. Therefore, understand cache policies and how to refresh dependencies:

```bash
./gradlew build --refresh-dependencies
```

`--refresh-dependencies` tells Gradle to recheck dependency state instead of relying solely on the current cache. This command does not guarantee every file will be re-downloaded; Gradle can still inspect metadata and determine an artifact does not need re-downloading.

Do not use `--refresh-dependencies` as a default step for every build because it increases build time and unnecessary network traffic. Use it when diagnosing cache issues or updating dependencies per team policy.

## 12. Network Proxies, Mirrors, and TLS Certificates

In corporate networks, build machines may not have direct Internet access. An HTTP proxy at the Gradle/JVM level or a repository manager acting as a mirror may be required.

Example JVM proxy configuration in `gradle.properties`:

```properties
systemProp.https.proxyHost=proxy.example.com
systemProp.https.proxyPort=8080
systemProp.http.proxyHost=proxy.example.com
systemProp.http.proxyPort=8080
```

If the proxy requires authentication, credentials must be managed as secrets. Do not commit passwords to a shared `gradle.properties`.

Another approach is configuring Gradle to use only the internal endpoint of a repository manager. Build machines do not need to know URLs of individual public repositories; the internal server handles proxying and caching. This centralizes network policy and dependency sources.

Internal repositories should use HTTPS with valid certificates. Do not disable TLS checks or allow insecure HTTP connections merely to bypass certificate errors. If an organization uses an internal CA, install the proper trust chain into the JVM running Gradle or configure the environment according to system administrator guidance.

## 13. Controlling Artifact Sources and Trustworthiness

Downloading an artifact does not mean the artifact has been verified. For important builds, pay attention to:

- **Clear namespace/group:** reserve a dedicated internal namespace like `com.example.internal`.
- **Repository content filters:** restrict which groups/modules are allowed from each source.
- **Dependency verification:** verify artifact checksums or signatures against project-managed metadata.
- **TLS and certificates:** protect transport to repositories.
- **Restricted publish permissions:** only authorized pipelines or personnel have write access.
- **Artifact immutability:** never overwrite published release versions.
- **Security scanning:** check dependencies and artifacts per organizational policy.
- **Audit logs:** record who published or downloaded artifacts when supported by the system.

Gradle supports dependency verification. Initial verification metadata can be generated with:

```bash
./gradlew --write-verification-metadata sha256 help
```

This command can create or update `gradle/verification-metadata.xml` with checksums observed during resolution. The generated output must be reviewed and managed in version control. Do not treat automatically recording checksums the first time as proof that the original artifact source was trustworthy; verify sources and checksums according to organizational trust procedures.

Dependency verification helps detect unexpectedly altered artifacts or artifacts not matching trusted metadata. It complements repository access control, TLS, and dependency scanning rather than replacing all of them.

## 14. Diagnosing Repository Access Errors

When Gradle fails to download a dependency, first distinguish between network errors, authentication errors, missing artifacts, and metadata errors.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `Could not resolve` or timeout | DNS, firewall, proxy, server down | Check endpoint, connectivity, and server logs |
| HTTP `401 Unauthorized` | Missing or wrong credentials | Check secrets/properties supplied to the job |
| HTTP `403 Forbidden` | Account lacks read permissions or blocked by policy | Check repository permissions and content policies |
| HTTP `404 Not Found` | Wrong coordinates, version, repository URL, or artifact unpublished | Check group/artifact/version and Maven layout path |
| Plugin fails to resolve | Plugin repository missing plugin marker/implementation | Check `pluginManagement.repositories` |
| Local machine resolves, CI fails | Different secrets, proxy, truststore, or network | Compare environments and CI config without printing secrets |
| Old dependency still used | Gradle cache or proxy cache | Check metadata, cache policy, and consider `--refresh-dependencies` |
| Checksum verification fails | Artifact does not match trusted metadata | Verify source, checksum/signature, and repository changes |

Helpful Gradle diagnostic commands:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew build --info
./gradlew build --refresh-dependencies --info
```

Do not include tokens, passwords, authentication headers, or URLs containing secrets in logs when collecting diagnostic info. If logs need to be shared, scrub sensitive data first.

## 15. Choosing the Right Repository Model

Not every organization needs to self-host a large repository manager. Choose based on need:

| Need | Suitable Model |
|---|---|
| Personal project using common open-source libraries | Public repositories like Maven Central |
| Small team with a few internal libraries | Simple hosted repository or managed package registry |
| Enterprise with many projects needing public dependency caching | Repository manager with proxies and group/virtual repositories |
| Multiple teams publishing private libraries | Hosted release/snapshot repositories with separate publish permissions |
| Builds running in an air-gapped/restricted network | Internal mirror repository synced or proxied per policy |
| Need to govern Gradle plugins | Internal plugin repository or appropriate plugin source proxy |

When designing, consider project count, network stability, security requirements, storage capacity, backup capability, operational overhead, and audit needs. A unified internal endpoint reduces client-side complexity, while turning that server into critical infrastructure that requires monitoring and redundancy.

## 16. Sample Organizational Workflow

A typical workflow might unfold as follows:

1. A developer declares a dependency in `build.gradle` or a version catalog.
2. Gradle resolves the dependency via the centrally configured internal repository.
3. The repository manager checks permissions, enforces policies, and fetches the artifact from a hosted repository or proxy cache.
4. Gradle stores metadata/artifacts in the local dependency cache.
5. CI runs tests and builds the project's artifact.
6. The release pipeline uses write credentials to publish the artifact to the hosted release repository.
7. Other projects declare the internal artifact coordinates and download the exact published version.
8. Administrators monitor audit logs, storage, retention, and security policies.

```mermaid
flowchart TD
    A[Developer declares dependency] --> B[Gradle resolve]
    B --> C[Internal repository manager]
    C --> D{Artifact location?}
    D -->|Internal| E[Hosted repository]
    D -->|External| F[Proxy / public source]
    E --> G[Gradle cache]
    F --> G
    G --> H[Compile and test]
    H --> I[Build artifact]
    I --> J[Publish with write credentials]
    J --> K[Internal release repository]
```

In this workflow, dependency read permissions and publish permissions are separated. Published artifacts carry clear coordinates and versions, allowing consuming projects to upgrade intentionally.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A repository is just a local folder | A repository can be an HTTP(S) endpoint, a cloud service, or a local repository. |
| Maven Central and a repository manager are the same kind of thing | Maven Central is a public repository; a repository manager is a service that can host artifacts and proxy other sources. |
| A proxy repository owns the original artifact | A proxy represents an external source and typically caches copies; the original source remains upstream. |
| A group/virtual repository copies every artifact into one repository | It provides a logical aggregated endpoint; actual storage and caching depend on the product. |
| Declaring a repository for reading is enough to publish | Publishing requires separate configuration in `publishing.repositories`. |
| Dependency repositories also automatically resolve Gradle plugin DSL | Plugin DSL uses repositories in `pluginManagement`. |
| Gradle cache and proxy cache are identical | Gradle cache lives on the client; proxy cache lives on the repository manager. |
| Artifacts downloaded from public repositories are safe by default | You must govern sources, TLS, checksums/signatures, and dependency policies. |
| One shared admin account can be used for reading and publishing | Apply least privilege and separate read/write credentials. |

## 18. Key Principles to Remember

Public repositories supply third-party dependencies; internal repositories store private artifacts and can serve as controlled access points; repository managers organize hosted, proxy, and group/virtual repositories while managing permissions, caching, and policies. Gradle requires configuring the right scopes: `repositories` or `dependencyResolutionManagement` for dependencies, `pluginManagement.repositories` for plugins, and `publishing.repositories` for uploaded artifacts.

When designing a repository system, establish a clear internal namespace, restrict sources with content filters or `exclusiveContent`, manage credentials via secret stores, use HTTPS, separate releases from snapshots, and verify dependencies with metadata verification where appropriate. Gradle caches and proxy caches improve speed, yet do not replace provenance and version management. A well-structured repository system keeps builds reliable, protects internal artifacts, and lets teams share dependencies in a controlled way.
