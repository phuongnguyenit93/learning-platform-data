# Distinguishing pluginManagement from dependencyResolutionManagement

> **Chapter:** Gradle
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Scope:** Using Sonatype Nexus Repository to provide hosted, proxy, and group repositories for Gradle; controlling plugin download paths, dependencies, read permissions, CI/CD integration, and troubleshooting.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the roles of `pluginManagement` and `dependencyResolutionManagement` in `settings.gradle` or `settings.gradle.kts`.
2. Explain why **plugins are discovered and downloaded via a separate mechanism**, whereas project libraries use the repositories configured for dependency resolution.
3. Configure Nexus **Maven proxy / hosted / group** repositories so Gradle can read plugin markers, plugin implementations, and application dependencies through the appropriate endpoints.
4. Use `repositoriesMode` to centralize repositories and understand the limits of each mode.
5. Know where plugin versions and version catalogs are declared, and why they do not alter the plugin download path.
6. Distinguish **read** configuration from `publishing.repositories` used to **push artifacts** to a Nexus hosted repository.
7. Diagnose issues using Gradle messages, Nexus logs, proxy status, caches, and clean CI runner checks.

**Example context:** The organization operates Nexus Repository 3 with Maven 2 hosted repositories, a Maven 2 proxy to Maven Central, a Maven 2 proxy to the Gradle Plugin Portal, and Maven groups for clients. Repository names, accounts, and hostnames used in this lesson are **illustrative placeholders** that must be created and verified before execution.

## 2. Two Configuration Blocks, Two Distinct Download Flows

Gradle downloads multiple categories of code during a build. The two most common are:

- **Gradle plugins**: extend Gradle, create tasks, and apply conventions—for example `org.springframework.boot`, `com.diffplug.spotless`, or an internal plugin `com.acme.quality`. Plugins can execute as early as the build configuration phase.
- **Project dependencies**: libraries attached to configurations such as `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath`, for example `com.fasterxml.jackson.core:jackson-databind:2.17.2` or `org.junit.jupiter:junit-jupiter:5.11.4`.

Both are Maven artifacts with POMs/JARs, yet **Gradle chooses which repository set to query based on the download purpose**.

| Aspect | `pluginManagement { }` | `dependencyResolutionManagement { }` |
| --- | --- | --- |
| **Purpose** | Selects repositories for **Gradle plugins** used in `plugins { }` and sets plugin rules/versions | Selects repositories for **project dependencies** and manages version catalogs |
| **Location** | `settings.gradle` or `settings.gradle.kts`; must be the first block | `settings.gradle` or `settings.gradle.kts` |
| **Primary repository block** | `repositories { }` inside `pluginManagement` | `repositories { }` inside `dependencyResolutionManagement` |
| **Consumers** | `plugins { id("...") version "..." }` in settings/project builds | `dependencies { implementation("group:name:version") }` and project configurations |
| **Version selection** | `plugins { }`, `resolutionStrategy`, or requested versions | `versionCatalogs { }`, constraints, and dependency metadata |
| **Project repo restriction** | No equivalent `repositoriesMode` | `PREFER_PROJECT`, `PREFER_SETTINGS`, `FAIL_ON_PROJECT_REPOS` |
| **Related default** | If unconfigured, Plugins DSL queries Gradle Plugin Portal for external plugins | No Maven Central enabled automatically; required repositories must be declared |
| **Appropriate Nexus endpoint** | Group containing plugin markers, implementations, and related dependencies | Maven group containing internal hosted repos and required dependency proxies |
| **Replaces publishing?** | No | No |

### Example of Misconfigured Behavior

Suppose a project only has:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
```

```kotlin
// build.gradle.kts
plugins {
    id("com.diffplug.spotless") version "6.25.0"
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

Jackson may go through Nexus, but **the Spotless plugin has not been routed through Nexus via `pluginManagement`**. Without other configuration, Gradle may reach out to the default Plugin Portal; if the runner has no Internet access, the build can fail before application dependencies are even resolved. This snippet also assumes an appropriate Java plugin is applied so `implementation` exists; fuller examples below include `java-library`.

### Why Must Plugins Be Resolved Early?

Gradle typically executes in three phases:

1. **Initialization**: evaluates settings, project hierarchy, and initial plugin resolution mechanisms.
2. **Configuration**: loads project build scripts, resolves `plugins { }`, creates tasks, dependency graphs, and configurations.
3. **Execution**: runs tasks such as `compileJava`, `test`, and `publish`.

Plugins create those very tasks and conventions, so they must be located before or during configuration. Application dependencies are resolved when a configuration requires them, subject to task usage and Gradle laziness. The two flows may converge on the **Nexus storage system**, but they do not automatically share repository declarations.

```mermaid
flowchart TD
    SETTINGS["settings.gradle(.kts)"] --> PM["pluginManagement.repositories"]
    SETTINGS --> DRM["dependencyResolutionManagement.repositories"]
    PM --> MARKER["Plugin marker: ID -> implementation"]
    MARKER --> IMPL["Plugin implementation + dependencies"]
    DRM --> DEPS["Project dependencies"]
    IMPL --> BUILD["Gradle build/tasks"]
    DEPS --> BUILD
    PM --> PG["Nexus plugin Maven group"]
    DRM --> DG["Nexus dependency Maven group"]
    PG --> HP["Internal hosted plugins"]
    PG --> GP["Gradle Plugin Portal proxy"]
    PG --> MC["Maven Central proxy"]
    DG --> HI["Internal Maven hosted"]
    DG --> MC
```

A single Nexus group can serve **both** flows if it contains all required sources, though organizations often separate `gradle-plugins` and `maven-public` for clearer auditing.

## 3. Plugin Marker Artifacts: Why Isn't a Plugin Just a Single JAR?

With `plugins { id("com.acme.quality") version "1.2.0" }`, Gradle needs to determine the plugin's **implementation artifact**. By default, it looks for a **plugin marker** at the Maven coordinates:

```text
groupId    = com.acme.quality
artifactId = com.acme.quality.gradle.plugin
version    = 1.2.0

=> com.acme.quality:com.acme.quality.gradle.plugin:1.2.0
```

The marker is usually a POM pointing to the implementation, for example:

```xml
<!-- Illustrative plugin marker POM -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.quality</groupId>
  <artifactId>com.acme.quality.gradle.plugin</artifactId>
  <version>1.2.0</version>
  <packaging>pom</packaging>
  <dependencies>
    <dependency>
      <groupId>com.acme.build</groupId>
      <artifactId>quality-gradle-plugin</artifactId>
      <version>1.2.0</version>
    </dependency>
  </dependencies>
</project>
```

**The marker and implementation can live at different coordinates**, and may even require different sources. Consequently:

- Nexus `gradle-plugins` must serve the marker `com.acme.quality:com.acme.quality.gradle.plugin:1.2.0`.
- Nexus must also serve `com.acme.build:quality-gradle-plugin:1.2.0` and all dependencies required by the implementation.
- Uploading only the implementation JAR to a hosted repository without a marker causes `plugins { }` requests to report **plugin not found** even though the JAR exists.
- When publishing custom internal plugins using `java-gradle-plugin` and `maven-publish` properly configured, Gradle generates and publishes marker publications alongside the plugin implementation.
- If you need to map a plugin ID directly to an implementation when no marker exists, use `pluginManagement.resolutionStrategy` intentionally (see Section 7).

**Core plugins** such as `java`, `java-library`, `application`, and `maven-publish` ship inside the Gradle distribution and do not require external markers in Nexus.

### Plugin Portal Through Nexus

The Gradle Plugin Portal exposes a Maven-compatible repository endpoint:

```text
https://plugins.gradle.org/m2/
```

To cache it with Nexus, create a **Maven 2 proxy** pointing to this endpoint, such as `gradle-plugin-portal-proxy`. The Plugin Portal may redirect artifact downloads to `https://plugins-artifacts.gradle.org/`; firewalls and outbound proxies must allow the actual required hostnames.

Some plugin implementations or their dependencies are published on **Maven Central**. Therefore, a Portal proxy **alone** may be insufficient. A practical setup is a plugin Maven group combining a Maven Central proxy, a Gradle Plugin Portal proxy, and an internal plugin hosted repository.

```text
Nexus Repository
├── gradle-plugin-portal-proxy (maven2/proxy)
│     remote: https://plugins.gradle.org/m2/
├── maven-central-proxy       (maven2/proxy)
│     remote: https://repo.maven.apache.org/maven2/
├── gradle-plugins-internal   (maven2/hosted)
│     private plugin markers + implementations
├── maven-releases            (maven2/hosted)
│     internal application libraries
├── gradle-plugins            (maven2/group)
│     includes internal plugin hosted + plugin portal + central proxy
└── maven-public              (maven2/group)
      includes internal application hosted + central proxy
```

These names are an **architectural pattern**. If the group omits a member holding the plugin marker or implementation, configuring the right URL in Gradle still will not resolve the plugin. Verify group member order, repository routing, release/snapshot policies, and read permissions for the Maven format.

## 4. Block Placement and Order in settings

By Gradle's rules, `pluginManagement { }` must be the **first block in `settings.gradle(.kts)`**. Do not place `rootProject.name`, `include`, `dependencyResolutionManagement`, or arbitrary variables before it.

Recommended structure:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        // Repositories used to resolve plugins
    }
    // plugins { } and resolutionStrategy { } if needed
}

dependencyResolutionManagement {
    repositories {
        // Repositories used to resolve project dependencies
    }
}

rootProject.name = "orders-service"
include(":app", ":core")
```

**This order matters for both syntax and lifecycle:** settings are evaluated early to determine how plugins are resolved throughout the build. If `plugins { }` applies a **settings plugin**, Gradle also needs plugin repositories during settings evaluation. Project dependency paths do not substitute for it.

### A Common Point of Confusion

In `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
```

governs plugins loaded by the Plugins DSL. Meanwhile, in `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}
```

primarily defines dependency sources for that project. A `repositories { }` block inside **buildscript** has a different scope:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("com.acme.build:legacy-plugin:1.0.0")
    }
}
```

The `buildscript.classpath` and `apply(plugin = "...")` pattern is the legacy way to load plugins; evaluate it separately when migrating legacy projects to Nexus policy. Configuring `pluginManagement.repositories` **does not automatically rewrite** repositories inside `buildscript { repositories { } }`, init scripts, or included builds that have their own settings.

## 5. Complete Kotlin DSL Configuration with Nexus

This example suits a multi-project Gradle build using separate Nexus groups for plugins and dependencies. Endpoints require read authentication; anonymous/public environments can omit `credentials`.

### 5.1. `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexus-gradle-plugins"
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
        // Do not declare gradlePluginPortal() here when all
        // external plugins must go through Nexus.
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexus-maven-public"
            url = uri(
                "https://nexus.example.internal/repository/maven-public/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}

rootProject.name = "orders-service"
include(":app")
```

Prerequisites to run:

- **Nexus `gradle-plugins`** must contain the required hosted/plugin portal/Maven Central members so Gradle can fetch markers and implementations.
- **Nexus `maven-public`** must contain project dependencies, such as the Maven Central proxy and internal Maven hosted repos.
- `NEXUS_READ_USER` and `NEXUS_READ_PASSWORD` are injected by CI/CD or a secret manager at runtime and are never committed.
- Runners must trust Nexus's TLS certificate. Never use `allowInsecureProtocol` or disable certificate validation as a "quick fix."
- `FAIL_ON_PROJECT_REPOS` intentionally fails builds if a project or plugin tries to add project repositories, enforcing centralization.

If using unauthenticated/anonymous proxy repositories, remove the `credentials` blocks to prevent Gradle from expecting unnecessary credentials.

### 5.2. `app/build.gradle.kts`

```kotlin
plugins {
    id("java-library")
    id("com.acme.quality") version "1.2.0"
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

In this example:

- `java-library` is a Gradle core plugin and requires no marker download from Nexus.
- `com.acme.quality` **is a placeholder plugin** that must actually exist in Nexus (marker + implementation) or use an alternative resolution strategy.
- Jackson and JUnit are **project dependencies** resolved via `dependencyResolutionManagement.repositories`.
- Gradle may also need plugins or dependencies used by the plugin itself; those follow the plugin resolution flow and do not automatically pull from `maven-public` unless the plugin group includes the required members.

If you only want to test the dependency flow before creating an internal plugin, temporarily remove `id("com.acme.quality") version "1.2.0"` in the lab. To test a public plugin, substitute a real ID/version whose marker and implementation have been verified through Nexus.

### 5.3. Equivalent Groovy DSL

```groovy
// settings.gradle
pluginManagement {
    repositories {
        maven {
            name = 'nexus-gradle-plugins'
            url = uri('https://nexus.example.internal/repository/gradle-plugins/')
            credentials {
                username = System.getenv('NEXUS_READ_USER')
                password = System.getenv('NEXUS_READ_PASSWORD')
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'nexus-maven-public'
            url = uri('https://nexus.example.internal/repository/maven-public/')
            credentials {
                username = System.getenv('NEXUS_READ_USER')
                password = System.getenv('NEXUS_READ_PASSWORD')
            }
        }
    }
}

rootProject.name = 'orders-service'
include 'app'
```

```groovy
// app/build.gradle
plugins {
    id 'java-library'
    id 'com.acme.quality' version '1.2.0'
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

test {
    useJUnitPlatform()
}
```

Both Kotlin and Groovy examples represent the same architecture. Never mix Groovy syntax into `.gradle.kts` or vice versa. In multi-project environments, centralizing repositories in settings prevents each module from pointing directly to the Internet.

## 6. Three repositoriesMode Options in dependencyResolutionManagement

`dependencyResolutionManagement.repositoriesMode` is a key governance control. It dictates how Gradle responds when `build.gradle(.kts)` or a plugin applied to a project declares additional repositories.

| Mode | Behavior | When to Choose |
| --- | --- | --- |
| `PREFER_PROJECT` (**default**) | When a project declares repositories, project repositories take precedence and can replace the settings list for that scope | Less centralized environments, mid-migration, teams needing per-project repos |
| `PREFER_SETTINGS` | Repositories in settings take precedence; project-added repositories are ignored with a warning | Transitional phase toward centralized governance |
| `FAIL_ON_PROJECT_REPOS` | Adding a project repository fails the build even if done by a plugin | Environments requiring only approved repositories |

### 6.1. Default Mode Can Leak External Sources

Example settings:

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
```

Yet a subproject has:

```kotlin
repositories {
    mavenCentral()
}
```

Under the default `PREFER_PROJECT`, the subproject can use its own source instead of the centralized repository. If policy requires routing all dependencies through Nexus, simply adding `dependencyResolutionManagement.repositories` is **not enough**; you must explicitly select and configure `repositoriesMode`.

### 6.2. FAIL_ON_PROJECT_REPOS and Plugins That Add Repositories

Some Gradle plugins programmatically register repositories on a project. With `FAIL_ON_PROJECT_REPOS`, builds fail with an error similar to:

```text
Build was configured to prefer settings repositories over project repositories
but repository 'MavenRepo' was added by build file / plugin ...
```

This is normally **intended policy enforcement**, not proof that Nexus is broken. How to respond:

1. Identify the exact plugin or file that added the repository.
2. Check whether the plugin offers an option to disable automatic repository injection.
3. Move the required repository into settings per policy and apply appropriate content filters.
4. If the plugin is genuinely incompatible, evaluate an exception or select a compatible version/plugin; do not disable strict mode just to push a quick production build through.

**The scope of `repositoriesMode` is project dependency repositories.** It is not an "absolute firewall" against every network call a build script or plugin could make; custom HTTP calls in scripts, legacy `buildscript`, init scripts, plugin management, and included builds must be governed separately.

### 6.3. pluginManagement Has No Equivalent repositoriesMode

Plugin repositories for `plugins { }` are defined in `pluginManagement` or their respective defaults. A subproject cannot add repositories for the Plugins DSL using `pluginManagement.repositories` inside `build.gradle`. Consequently, there is no `PREFER_PROJECT` / `FAIL_ON_PROJECT_REPOS` mode within this block.

However, **legacy plugins using `buildscript { }`**, convention plugin builds, or included builds can carry their own configurations. Build governance cannot rely on a single block alone.

## 7. pluginManagement Also Manages Versions and Resolution Strategy

### 7.1. Centralizing Plugin Versions in settings

`pluginManagement` can set default versions for plugins used across build scripts:

```kotlin
// settings.gradle.kts
pluginManagement {
    plugins {
        id("com.acme.quality") version "1.2.0"
    }
    repositories {
        maven {
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
        }
    }
}
```

```kotlin
// app/build.gradle.kts
plugins {
    id("com.acme.quality")
}
```

Version `1.2.0` is supplied from settings. This is **plugin version/resolution management**, not application library version management.

### 7.2. Mapping a Plugin ID to an Implementation Module When Markers Are Missing

If an internal plugin published its implementation `com.acme.build:quality-gradle-plugin:1.2.0` **without a marker**, you can add a resolution rule:

```kotlin
pluginManagement {
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.acme.quality") {
                useModule(
                    "com.acme.build:quality-gradle-plugin:" +
                        (requested.version ?: "1.2.0")
                )
            }
        }
    }
    repositories {
        maven {
            url = uri(
                "https://nexus.example.internal/repository/gradle-plugins/"
            )
        }
    }
}
```

This rule skips the default marker lookup for the matched plugin ID and fetches the implementation at the specified coordinates instead. **The implementation JAR must still be a valid Gradle plugin** containing the matching plugin descriptor/ID. If it is only a plain Java library, `useModule` does not turn it into a plugin.

This is a targeted workaround for self-managed plugins. Where full markers can be published, keeping the default mechanism reduces custom rules and integrates more smoothly with plugin portals.

## 8. dependencyResolutionManagement Manages Version Catalogs, Not Plugin Sources

`dependencyResolutionManagement` also supports **version catalogs** for centrally defining library and plugin versions and aliases.

Example using `gradle/libs.versions.toml`:

```toml
[versions]
junit = "5.11.4"
spotless = "6.25.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }
```

In `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    alias(libs.plugins.spotless)
}

dependencies {
    testImplementation(libs.junit.jupiter)
}

tasks.test {
    useJUnitPlatform()
}
```

**Subtle distinction:** the plugin alias is defined in the version catalog, yet **the plugin is still resolved via `pluginManagement.repositories`**. The JUnit dependency from that same catalog is resolved via `dependencyResolutionManagement.repositories`. The catalog defines **coordinates and versions**, while the repository blocks determine **download sources**.

A default catalog named `libs` is automatically loaded by Gradle from `gradle/libs.versions.toml`; if an organization uses custom catalogs or older Gradle builds, check version support and declaration rules. Inside settings' own `plugins` DSL, catalog aliases have different constraints than in project build scripts; avoid blindly moving `alias(libs.plugins...)` lines into `pluginManagement`.

## 9. Nexus Side: Designing Plugin and Dependency Endpoints

### 9.1. Combined Single Maven Group Design

Suitable for small teams or labs wanting minimal setup:

```text
maven-releases          hosted
maven-snapshots         hosted
maven-central-proxy     proxy (Maven Central)
gradle-portal-proxy     proxy (Gradle Plugin Portal Maven URL)
maven-all               group: aggregates all members above
```

`settings.gradle.kts` points **both** `pluginManagement.repositories` and `dependencyResolutionManagement.repositories` to `maven-all`. Review coordinate collision risks, member ordering, internal namespaces, and read policies. Every Maven group must contain repositories of the **Maven 2 format**; never mix npm or Docker repos into a Maven group.

### 9.2. Separating Plugin and Library Groups

Suitable for security- and audit-conscious environments wanting independent plugin governance:

```text
gradle-plugins          group: gradle-internal-hosted,
                              gradle-portal-proxy, maven-central-proxy
maven-public            group: maven-releases, maven-snapshots,
                              maven-central-proxy
```

Benefits: independent log analysis and plugin controls; ability to apply content selectors, routing rules, repository memberships, and read permissions per policy. Cost: you must ensure all transitive dependencies of **plugin implementations** are available in the plugin group.

### 9.3. Ordering and Download Source Security

Gradle has its own repository search and caching rules, and Nexus groups have member ordering. If public and internal sources share coordinates, **dependency confusion** risks arise. Best practices:

- Use dedicated internal namespaces for internal artifacts (e.g., `com.acme.*`) and organization-controlled plugin IDs.
- Govern repository membership, ordering, and upstream sources; never allow CI jobs to add arbitrary remote URLs.
- Pin versions whenever possible; avoid `latest.release` or `1.+` in release pipelines.
- Consider Gradle **content filters** or `exclusiveContent` to bind internal coordinates strictly to internal sources.
- Use checksums/digests, dependency verification, SCA/SBOM, and vetting workflows; storing or caching an artifact in Nexus does not inherently prove a plugin is safe.

Note: if Gradle only points to **a single shared Nexus group**, client-side Gradle content filters cannot distinguish between **members inside that Nexus group**. To isolate `com.acme` strictly from public packages, configure dedicated endpoints/groups or Nexus routing rules/content selectors and verify resolution with test artifacts.

## 10. Distinguishing Download from Publish

Both `pluginManagement.repositories` and `dependencyResolutionManagement.repositories` deal with **downloading content**. When using `maven-publish`, Gradle uploads artifacts through **`publishing.repositories`**.

Example:

```kotlin
// build.gradle.kts, for a module to publish
plugins {
    id("java-library")
    id("maven-publish") // Gradle core plugin
}

group = "com.acme.orders"
version = "1.7.3"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusReleases"
            url = uri(
                "https://nexus.example.internal/repository/maven-releases/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_PASSWORD").orNull
            }
        }
    }
}
```

Key clarifications:

- `id("maven-publish")` is a **core plugin**, requiring no public plugin marker download.
- `publishing.repositories` targets a **hosted repository with upload permissions**, not a proxy or read group.
- For `-SNAPSHOT` versions, workflows generally must target a Maven snapshots hosted repo (either choosing the URL dynamically by version or defining separate tasks/pipelines).
- Publish credentials should be separated from read credentials; CI should only hold write rights to required repositories.
- Registering a repository in `dependencyResolutionManagement` **does not tell Gradle to publish there**.
- Tasks like `publishMavenJavaPublicationToNexusReleasesRepository` or `publish` must run in the pipeline after testing and approval. Exact task names are generated by Gradle from publication and repository names—verify them with `./gradlew tasks`.

Retention of released versions, redeploy rules, cleanup, and backups are governed by Nexus hosted repository policies. To keep releases rollback-capable, pipelines should record version coordinates, checksums, and verification results rather than rebuilding in production.

## 11. Cache Layers: Gradle Local vs. Nexus Proxy

Both Gradle and Nexus cache artifacts, but in different places:

| Location | Contents | Impact When Stale or Missing |
| --- | --- | --- |
| **Gradle local cache** (`GRADLE_USER_HOME/caches`) | Metadata and artifacts previously resolved on the dev machine or runner | One runner finds an artifact/plugin while a clean runner fails; `--offline` relies on local cache |
| **Nexus Maven proxy cache** | Components, metadata, and negative caches from upstreams | Upstream already has a new artifact, yet Nexus may keep returning 404 or old metadata until TTL expires |
| **Gradle Plugin Portal & Maven Central** | Source of markers, implementations, and libraries | Outages, auth/rate limits, TLS issues, or partial fetches affect cache misses |
| **Nexus Maven hosted** | Organization-published artifacts | If markers or implementations are missing or deleted, internal plugins fail to resolve |

### 11.1. Frequently Misunderstood Gradle Flags

- `--refresh-dependencies` tells Gradle to re-verify dependency/metadata state from configured repositories; **it does not wipe the entire Gradle cache or Nexus cache**.
- `--offline` avoids remote repositories and uses only the **Gradle local cache**. It is not a valid test of whether Nexus can continue serving when upstream Internet is unavailable.
- `--info` increases log verbosity so repository/metadata/HTTP requests appear; `--debug` may expose sensitive data and should not be shared indiscriminately.
- Nexus **Invalidate Cache** clears cache on the selected proxy repository; it does not clear Gradle caches on runners.

### 11.2. Negative Cache and Marker POMs

Suppose a new plugin is published at 10:05, but at 10:00 Gradle queried Nexus for the not-yet-published marker. If the proxy has a negative-cache TTL, subsequent requests may continue getting `404` even after upstream publication. Before invalidating cache, verify:

1. The marker at the exact coordinates truly exists in Nexus hosted or the Plugin Portal.
2. The implementation POM/JAR and all transitive dependencies are reachable through the plugin group.
3. The plugin group contains the right proxy/hosted members, is online, and is not blocked by auth/TLS/firewalls.
4. Nexus negative cache and metadata TTL are actually the cause.
5. The runner's Gradle cache is not holding stale metadata.

Never wipe Nexus database/blob directories or delete Gradle user homes across an entire CI fleet just to fix one plugin.

## 12. Diagnosing Errors by Location

### 12.1. Common Messages

| Symptom | Likely Area | Priority Checks |
| --- | --- | --- |
| `Plugin [id: ..., version: ...] was not found` | Missing plugin marker, wrong plugin repos, wrong version, group missing member | `pluginManagement.repositories`, marker coordinates, Nexus group and logs |
| `Could not resolve plugin artifact ...` | Marker, implementation, or plugin dependency unreachable | Artifact coordinates in error, upstream proxy, permissions, TLS |
| `Could not resolve all files for configuration ':app:runtimeClasspath'` | Project dependency | `dependencyResolutionManagement.repositories`, version, policy, local/Nexus cache |
| `Build was configured to prefer settings repositories over project repositories ...` | `repositoriesMode` prevented plugin/project from adding repo | Find where repo is added; move needed source to settings per policy |
| `Could not GET ... 401 Unauthorized` | Client missing Nexus read credentials | Username/password token, read privilege, endpoint URL |
| `403 Forbidden` | Authenticated, but lacks privilege or blocked by policy/quarantine | Nexus role, content selector, security policy if enabled |
| `404 Not Found` fetching plugin marker | Group lacks marker; unpublished upstream, negative cache, wrong ID | Maven marker path and cache TTLs |
| `PKIX path building failed` | Gradle JVM does not trust Nexus CA, or Nexus does not trust upstream | Verify certificate chain in the direction of the failing connection |
| `Could not find group:artifact:version` only on CI | Different config/cache than laptop; project repo override | Compare settings, Gradle wrapper, env, and Nexus access logs |
| `Received status code 502/503` | Nexus, reverse proxy, or upstream unavailable | Proxy, DNS, TLS, logs, and blob/database health |
| Publish gets `403` while dependencies download | Publish credentials or hosted privilege | `publishing.repositories`, upload rights, version/redeploy policy |
| Core plugin `java-library` works while `com.acme.quality` fails | Core plugins need no external repo | Marker/implementation; do not infer Gradle plugin source works |

### 12.2. Isolation Workflow

1. **Capture build context:** `./gradlew --version`, settings/build scripts, commit, runner image, Java version, and error lines with coordinates.
2. **Classify the failure:** plugin, project dependency, legacy buildscript, publishing, TLS, or Nexus service.
3. **Check effective repository URLs:** `pluginManagement` / `dependencyResolutionManagement` / buildscript / publishing. Confirm which config actually took effect.
4. **Reproduce on a runner with an isolated cache:** avoid false positives from artifacts cached on a laptop.
5. **Inspect Nexus logs/access logs:** which group received the request, HTTP 401/403/404/5xx status, upstream proxy availability.
6. **Verify marker and implementation:** for plugin ID/version, inspect the marker POM, implementation, and transitive dependencies.
7. **Check policies:** `repositoriesMode`, group members, routing, snapshot/release, auth, TLS, content filters, and security gates.
8. **Fix at the right layer and verify:** minimize changes, re-run on the same runner/profile, and record results.

### 12.3. Read-Only / Diagnostic Commands

```bash
# Linux/macOS; on Windows use gradlew.bat.
./gradlew --version

# Run a lightweight task to verify configuration and plugin resolution.
./gradlew help --info --stacktrace

# Display dependency graph for an actual Java project configuration.
./gradlew :app:dependencies --configuration runtimeClasspath

# Trace how a dependency version was selected.
./gradlew :app:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath

# Re-check metadata/artifacts from configured repositories.
./gradlew help --refresh-dependencies --info
```

`dependencyInsight` inspects **project dependency configurations**, not Plugins DSL marker resolution. For plugins, examine marker/implementation errors in logs, plugin repository settings, and Nexus requests.

**Protect secrets:** `--info`/`--debug` output, build scans, CI logs, and HTTP traces can expose internal URLs and sensitive metadata. Redact credentials, tokens, and internal project details before sharing. Never put passwords directly in `settings.gradle` or committed `gradle.properties`.

## 13. Lab: Configuring Two Nexus Groups and Observing the Difference

### Prerequisites

- Lab Nexus Repository 3 instance with permissions to create Maven proxy/group/hosted repos.
- Demo project with Gradle Wrapper and a Java version compatible with the selected Gradle/plugin versions.
- Nexus has outbound connectivity to Maven Central and the Gradle Plugin Portal; clients connect to Nexus over HTTPS.
- Access to Nexus request/access logs, or at minimum corresponding Gradle logs.
- `nexus.example.internal` URLs are placeholders. Do not run labs that invalidate shared production caches.

### Part A — Prepare Repositories

Create or verify:

1. `maven-central-proxy` → remote `https://repo.maven.apache.org/maven2/`.
2. `gradle-portal-proxy` → remote `https://plugins.gradle.org/m2/`; ensure network access to redirect hostnames.
3. `gradle-internal-hosted` → holds internal plugin markers/implementations if used.
4. `gradle-plugins` group → members needed for markers, implementations, and transitive dependencies.
5. `maven-public` group → internal Maven hosted repos and Maven Central proxy.

Note member ordering, read permissions, quotas/caching, and snapshot/release policies. Test with real plugins/dependencies; if Repository Firewall or blocking policies are enabled, verify status per your product edition.

### Part B — Configure Two-Flow Gradle Setup

Create `settings.gradle.kts` following Section 5.1; if no internal plugin is available, use a valid public plugin whose marker exists for the chosen version. In `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    id("com.diffplug.spotless") version "6.25.0"
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Spotless is an external plugin example; confirm in your lab that the chosen version is compatible with your Gradle/JDK and resolvable through Nexus. You only need to run build/resolution verification without necessarily executing plugin-specific formatting tasks.

### Part C — Intentionally Omit One Block

1. Keep `dependencyResolutionManagement` pointing to `maven-public`, but remove `pluginManagement.repositories`.
2. Run with a dedicated local Gradle user home and `--info`; record where the plugin is searched. If the runner allows Internet access, the build may still succeed via the default Portal, **meaning requests went straight to the Internet**.
3. Restore `pluginManagement.repositories` pointing to `gradle-plugins`, re-run with a clean cache, and verify plugin requests pass through Nexus.
4. Add a Maven Central project dependency; verify it goes through `maven-public` unaffected by changes in `pluginManagement`.

To isolate the cache on Linux/macOS, point `GRADLE_USER_HOME` to a writable test directory without deleting your real user cache. For example:

```bash
GRADLE_USER_HOME=/tmp/gradle-nexus-lab ./gradlew help --info
```

Running `help` can trigger plugin resolution, though it may not resolve every `implementation` dependency. To verify project dependencies, run a suitable task such as `:app:compileJava` or `:app:dependencies --configuration runtimeClasspath`.

### Part D — Test repositoriesMode

Set `FAIL_ON_PROJECT_REPOS` in settings. Then temporarily add `repositories { mavenCentral() }` to the lab project's `build.gradle.kts`. The build must fail during configuration. Remove the invalid repo block, keep only Nexus in settings, and re-run. Document:

- `PREFER_PROJECT` lets a project use its own repositories.
- `PREFER_SETTINGS` ignores project repositories with a warning.
- `FAIL_ON_PROJECT_REPOS` rejects added project repositories.

### Part E — Inspect an Internal Plugin Marker

If the lab has plugin `com.acme.quality:1.2.0`:

- Locate marker `com.acme.quality:com.acme.quality.gradle.plugin:1.2.0` in hosted/group.
- Locate the implementation referenced by the marker.
- Test a missing marker scenario to observe `Plugin ... was not found`; use an isolated demo repo and **never delete markers from repositories serving other teams**.
- Add `resolutionStrategy.eachPlugin.useModule` on a test project if evaluating marker-less plugins.
- Record the difference between marker errors and application dependency errors.

### Verification Sheet

| Case | Actual Plugin Source | Actual Dependency Source | Result | Lesson |
| --- | --- | --- | --- | --- |
| Only `dependencyResolutionManagement` | Record from Gradle/Nexus logs | Record from logs | ... | Plugins use a separate flow |
| Both blocks pointing to Nexus | `gradle-plugins` | `maven-public` | ... | Both endpoints governed |
| `PREFER_PROJECT` + project `mavenCentral()` | `gradle-plugins` | Can use project repo | ... | Default mode allows overrides |
| `FAIL_ON_PROJECT_REPOS` + project `mavenCentral()` | ... | Fails at config | ... | Policy catches unapproved repos |
| Plugin missing marker in lab | Plugin group, no marker | Can still succeed | ... | Marker differs from implementation |
| Only `--offline` with clean cache | No Nexus access | No Nexus access | ... | Offline tests local cache only |

## 14. Common CI/CD Scenarios

### 14.1. Dependencies Succeed, Plugin Fails with `Plugin ... was not found`

**Context:** Jenkins uses Nexus `maven-public` in `dependencyResolutionManagement`. The pipeline tries to apply `com.acme.quality` and fails to find the marker, while a developer's laptop works.

**Analysis:** the developer may have the plugin cached or direct access to the Gradle Plugin Portal. On CI, `pluginManagement` is unconfigured or points to a group containing only Maven Central/hosted without markers. Inspect the marker, implementation, plugin group, and read token; do not edit `implementation("...")` to fix plugin resolution.

### 14.2. Plugin Resolves, Jackson Still Downloads Directly from Maven Central

**Context:** settings configures `pluginManagement` pointing to Nexus, while `build.gradle.kts` contains `repositories { mavenCentral() }`. The build passes, yet dependency traffic bypasses Nexus.

**Analysis:** plugin management only controls plugin repositories. Add `dependencyResolutionManagement.repositories` and enforce an appropriate `repositoriesMode`. With `FAIL_ON_PROJECT_REPOS`, Gradle catches the project adding Maven Central.

### 14.3. Nexus Group Has the Plugin JAR, Yet Reports Missing Marker

**Context:** the team uploaded `com.acme.build:quality-gradle-plugin:1.2.0` to a hosted repo. `plugins { id("com.acme.quality") version "1.2.0" }` fails to find it.

**Analysis:** the Plugins DSL typically expects a **plugin marker**. Publish the marker via proper plugin publishing configuration or use `resolutionStrategy.eachPlugin.useModule`. Also verify the JAR contains a valid plugin descriptor and that implementation dependencies are resolvable via the plugin group.

### 14.4. `FAIL_ON_PROJECT_REPOS` Causes a Third-Party Plugin to Break the Build

**Context:** the security team enabled strict mode. A code analysis plugin automatically injects a Maven repository into the project, failing the build even though Nexus is healthy.

**Analysis:** this is policy enforcement detecting an external repository as designed. Identify which plugin adds the repo, configure it not to do so, add required sources to settings, or consider an alternative. Never weaken organization-wide controls for a single incompatible plugin.

### 14.5. Publish Fails Despite Successful Downloads Through Nexus

**Context:** Gradle resolved plugins and dependencies through a Nexus group, yet `./gradlew publish` returns `401` on the hosted repository.

**Analysis:** uploads use `publishing.repositories` and separate publish credentials, which may lack permissions or hit version/redeploy policies. Check the hosted URL, role, and repository policy. Changing `pluginManagement.repositories` will not fix upload errors.

### 14.6. Gradle Cache Causes False Confidence in Testing

**Context:** a plugin was previously downloaded on a laptop, `--offline` passed, and the team concluded Nexus proxy will survive an Internet outage.

**Analysis:** `--offline` only reads Gradle's local cache. Test with a fresh runner against Nexus under controlled upstream outage conditions, comparing an artifact **already cached in Nexus** against an uncached artifact to verify Nexus proxy behavior accurately.

## 15. Pre-Production Checklist for Gradle + Nexus Pipelines

- [ ] The organization distinguishes **plugin repositories**, **project dependency repositories**, **legacy buildscript repositories**, and **publishing repositories**.
- [ ] `pluginManagement` is the first block in `settings.gradle(.kts)`, pointing to a Nexus group containing plugin markers and implementations.
- [ ] Nexus Maven proxy targets `https://plugins.gradle.org/m2/`, supports redirects/network access, and includes a Maven Central proxy if plugins need it.
- [ ] `dependencyResolutionManagement` points to a Nexus Maven group containing internal and application libraries.
- [ ] `repositoriesMode` is explicitly set; production policy prioritizes compatibility testing with `FAIL_ON_PROJECT_REPOS`.
- [ ] No unapproved public project repositories remain; legacy `buildscript` and included builds have been audited separately.
- [ ] Plugin aliases from version catalogs still resolve via `pluginManagement.repositories`.
- [ ] Internal plugins have valid marker POMs and implementations, or an intentional resolution rule.
- [ ] Core build/publishing plugins are understood; `publishing.repositories` points to hosted with least-privilege upload access.
- [ ] Read credentials and publish credentials are separated, sourced from a secret manager, and never hard-coded in Git.
- [ ] TLS, roles/privileges, remote proxies, and group member ordering are verified from CI runners.
- [ ] Necessary plugin/dependency versions are pinned, with source review and dependency verification/SCA where applicable.
- [ ] Tested against an isolated local Gradle cache, with Nexus logs confirming requests do not bypass policy directly to the Internet.
- [ ] Runbooks exist to inspect plugin markers, negative caches, Gradle caches, Nexus caches, and upstreams on 404s.
- [ ] Retention and backups are defined for hosted artifacts, and re-downloading released builds for rollback has been verified.

## 16. References

Cross-check against **your running Gradle and Nexus versions**, as repository handling, API names, and security policies may vary by version:

1. [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement`, plugin markers, plugin versions, resolution strategy, and custom repositories.
2. [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement`, `repositoriesMode`, and settings vs. project repository precedence.
3. [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): strict mode policies, repository filters, and `exclusiveContent`.
4. [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): separating plugin resolution from project dependency repositories.
5. [Gradle Plugin Portal — Mirroring the Plugin Portal](https://plugins.gradle.org/docs/mirroring): `https://plugins.gradle.org/m2/` endpoint, redirects, and Maven Central for plugin dependencies.
6. [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): managing library and plugin aliases/versions.
7. [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `publishing.repositories` and Maven publications.
8. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): creating Nexus Maven hosted, proxy, and group repos and connecting Maven-compatible build clients.

## 17. Key Takeaways

**`pluginManagement`** answers: *Where are plugins found, and how are plugin ID/version requests resolved?*

**`dependencyResolutionManagement`** answers: *Where are project dependencies downloaded from, and may projects declare their own repositories?*

Both may point to Nexus Maven groups, yet **they do not replace each other**. When Nexus backs CI/CD, you must govern plugin markers/implementations, application libraries, hosted publishing paths, and caching layers. Knowing exactly which phase resolves which artifact lets you fix configuration at the right layer and build pipelines with strong reproducibility, auditability, and rollback readiness.
