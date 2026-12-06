# Centralizing Repository Declarations in settings.gradle

## Lesson Objectives

When an organization maintains dozens of Gradle projects across multiple teams, declaring `mavenCentral()`, `google()`, or custom repository URLs inside each `build.gradle` easily leads to inconsistent configurations: one pipeline downloads through Sonatype Nexus Repository, another accesses the public Internet directly, and a third stores tokens in the wrong place. Gradle supports **centralizing dependency source configuration in `settings.gradle` or `settings.gradle.kts`** to standardize artifact read paths and enforce approved repository policies.

This lesson belongs to the **Gradle** chapter of the Sonatype Nexus Repository operations module. It focuses on connecting Gradle to **Maven hosted/proxy/group repositories** for builds and CI/CD, while clarifying plugin resolution, access permissions, publishing, caching, and troubleshooting.

After completing this lesson, you will be able to:

1. Distinguish **plugin** download sources, **project dependency** download sources, and **artifact publishing** destinations.
2. Place `pluginManagement` and `dependencyResolutionManagement` in the proper positions in `settings.gradle(.kts)`.
3. Choose an appropriate `RepositoriesMode` to prevent subprojects from adding unapproved repositories.
4. Configure Gradle to use a Nexus Maven **group** for reads and a Maven **hosted** repository for publishing.
5. Manage credentials safely in CI, handle plugin markers, caching, authentication errors, and missing dependencies.
6. Verify configurations with the Gradle Wrapper and real connection details before rolling out organization-wide policies.

> **Reference baseline:** Content is based on Gradle 8/9 and Nexus Repository 3.x; syntax, features, and plugin requirements may differ in older versions. Example URLs such as `nexus.example.org` and package coordinates are placeholders. `SPECIAL_NOTE` for this lesson is empty, so there are no extra special requirements.

## 1. Why Move Repositories into settings.gradle?

In a multi-module project, if each subproject writes:

~~~groovy
// Example decentralized declaration that needs auditing
repositories {
    mavenCentral()
    maven { url = uri("https://packages.partner.example/repository") }
}
~~~

then the same dependency may be fetched from different places. When an enterprise already relies on Nexus Repository to proxy upstream registries, enforce access control, and cache Maven libraries, decentralized configuration makes package provenance audits difficult.

**Centralized configuration** places allowed sources in the root settings file, which Gradle evaluates during build initialization:

~~~mermaid
flowchart TD
    Git["Git: settings.gradle(.kts), build files"] --> Runner["Gradle Wrapper on CI/developer"]
    Runner --> Plugins["pluginManagement: Gradle plugins"]
    Runner --> Deps["dependencyResolutionManagement: project dependencies"]
    Plugins --> PG["Nexus Maven group for Gradle plugins"]
    Deps --> MG["Nexus Maven group for dependencies"]
    PG --> PP["Plugin Portal proxy / internal hosted"]
    MG --> HP["Internal Maven hosted + Maven Central proxy"]
    Runner --> Publish["maven-publish: publish repository"]
    Publish --> Releases["Nexus Maven hosted release/snapshot"]
~~~

The diagram separates the **read paths** from the **write path**:

- Gradle resolves plugins via `pluginManagement.repositories` when using the plugins DSL.
- Gradle resolves project libraries via `dependencyResolutionManagement.repositories`.
- Gradle publishes build outputs via `publishing.repositories` of the `maven-publish` plugin to the corresponding **hosted** repository; dependency source settings do not configure uploads automatically.
- A Nexus group provides a unified read endpoint, hosted stores internal artifacts, and proxy caches upstreams. A Nexus group does not automatically act as a publishing target for every package type.

**Operational goal:** all modules in a build use an audited list of sources, in the right order, with least-privilege access and verifiable paths in CI.

## 2. Three Repository Systems in Gradle

| Need | Primary Declaration Location | What Gradle Uses It For | Nexus Example |
|---|---|---|---|
| **Resolve plugin DSL** | `pluginManagement { repositories { ... } }` in settings | Fetching plugin markers and implementations declared via `plugins { id(...) version(...) }` | `gradle-plugins` (Maven group with appropriate proxies/hosted plugins) |
| **Resolve project dependencies** | `dependencyResolutionManagement { repositories { ... } }` in settings | Fetching `implementation`, `api`, `testImplementation`, etc. | `maven-public` (Maven group) |
| **Publish artifacts** | `publishing { repositories { ... } }` in modules applying `maven-publish` | Uploading POM, JAR/module metadata, and releases | `maven-releases` or `maven-snapshots` (Maven hosted) |

**Other paths to audit separately:** legacy `buildscript { repositories { ... } }`, included builds, `buildSrc`, init scripts, and plugins/configurations with custom resolution logic. `dependencyResolutionManagement` is not a machine-wide HTTP firewall: it governs **project dependency repositories** in the active build. When direct egress to public registries must be blocked, combine it with network egress policies, runner standards, and audits.

### Understanding Plugin Markers

With:

~~~kotlin
plugins {
    id("com.acme.quality") version "1.3.0"
}
~~~

Gradle typically looks for a **plugin marker** following the Maven convention:

~~~text
groupId    = com.acme.quality
artifactId = com.acme.quality.gradle.plugin
version    = 1.3.0
~~~

The marker points to the plugin's implementation artifact. Therefore, a Nexus group that only proxies Maven Central can download project JARs but **cannot fetch plugin markers from the Gradle Plugin Portal**. You need to proxy the Plugin Portal (`https://plugins.gradle.org/m2/`), any repositories required by the plugin, or publish internal plugins with proper markers. Built-in Gradle core plugins such as `java` and `java-library` normally do not require downloading markers from the Portal.

## 3. Standard Configuration with settings.gradle (Groovy DSL)

Consider a multi-module Gradle repository with the following layout:

~~~text
payments-platform/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradle/wrapper/gradle-wrapper.properties
├── app/build.gradle
└── billing-sdk/build.gradle
~~~

Suppose the Platform team created two Nexus read endpoints reachable from runners:

- `https://nexus.example.org/repository/gradle-plugins/`: Maven **group** serving plugin markers and implementations (members verified per plugin type).
- `https://nexus.example.org/repository/maven-public/`: Maven **group** serving internal libraries and proxying Maven Central upstream.

Contents of `settings.gradle` (Groovy DSL):

~~~groovy
// pluginManagement should be placed at the top of settings.gradle.
pluginManagement {
    repositories {
        maven {
            name = 'nexusGradlePlugins'
            url = uri('https://nexus.example.org/repository/gradle-plugins/')
        }
    }
}

dependencyResolutionManagement {
    // Disallow modules from adding repositories in build.gradle.
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'nexusMavenPublic'
            url = uri('https://nexus.example.org/repository/maven-public/')
        }
    }
}

rootProject.name = 'payments-platform'
include 'app', 'billing-sdk'
~~~

This example assumes **unauthenticated read access** to keep the structure clear. If Nexus requires tokens, see the credentials section below; do not leave public `mavenCentral()` or `gradlePluginPortal()` fallbacks if the policy requires all traffic to pass through Nexus.

Example `app/build.gradle`:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    implementation project(':billing-sdk')
}

// No repositories {} block needed in subprojects.
~~~

Key point: `settings.gradle` defines **where to download from**, while `build.gradle` specifies **what is depended on** and **how to build/test**. Library versions should be pinned or managed via version catalogs/lockfiles; Nexus does not automatically choose safe versions on a developer's behalf.

### Why Not Keep Maven Central as a Fallback?

~~~groovy
// Illustrates a configuration that weakens centralization policy:
dependencyResolutionManagement {
    repositories {
        maven { url = uri('https://nexus.example.org/repository/maven-public/') }
        mavenCentral() // Direct Internet route remains permitted.
    }
}
~~~

If the Nexus path fails and Gradle can reach Maven Central directly, builds may silently route through the unintended path. That undermines cache observability, policy enforcement, and auditing. If your enterprise requires full dependency governance, **bring upstream sources into a Nexus proxy**, fix upstream failures at the proxy layer, and control egress on runners.

## 4. Equivalent Configuration with settings.gradle.kts (Kotlin DSL)

If the project uses Kotlin DSL, the file is `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.org/repository/maven-public/")
        }
    }
}

rootProject.name = "payments-platform"
include(":app", ":billing-sdk")
~~~

Example `app/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    implementation(project(":billing-sdk"))
}

// Repositories are already managed in settings.gradle.kts.
~~~

Key syntax differences between the two DSLs:

| Topic | Groovy DSL | Kotlin DSL |
|---|---|---|
| Root file | `settings.gradle` | `settings.gradle.kts` |
| Strings | `'maven-public'` | `"maven-public"` |
| Setting repository mode | `repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS` | `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` |
| Declaring modules | `include 'app'` | `include(":app")` |
| Defining URL | `url = uri('https://...')` | `url = uri("https://...")` |

If both `settings.gradle` and `settings.gradle.kts` exist in the same directory, do not assume Gradle merges them. Standardize each project on **a single settings script** according to your Gradle version's rules.

### Effective Scope in Multi-Project Builds

When `:app`, `:billing-sdk`, and `:api` belong to one root build, a single `dependencyResolutionManagement` block in root settings provides shared repositories for them. However, **included builds** (in composite builds) and build logic treated as standalone builds (such as `buildSrc`) have their own lifecycles and configurations. Audit the `settings.gradle(.kts)` of each such build to prevent unapproved external sources from slipping through.

## 5. Choosing RepositoriesMode

By default, Gradle **does not enforce settings repositories as an exclusive constraint**. Three modes exist:

| Mode | When a project/plugin adds `repositories { ... }` to a project | Use Case |
|---|---|---|
| `PREFER_PROJECT` | Project repositories can **override/take precedence** over settings repositories; this is the default | Projects requiring local overrides, before centralization |
| `PREFER_SETTINGS` | Repositories in settings take precedence; Gradle warns on project declarations | Migration phase, discovering decentralized declarations |
| `FAIL_ON_PROJECT_REPOS` | **Fails configuration** when a project or plugin adds project-level repositories | Enterprise pipelines enforcing approved source lists |

Groovy example using warnings before switching to strict blocking:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.PREFER_SETTINGS
    repositories {
        maven {
            url = uri('https://nexus.example.org/repository/maven-public/')
        }
    }
}
~~~

Once teams remove project-level `repositories { }` blocks and fix plugins that inject sources, switch to:

~~~groovy
repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
~~~

*This line is valid only inside the `dependencyResolutionManagement` block.*

**Expected side effect:** a third-party plugin may programmatically add a repository to `project.repositories`; `FAIL_ON_PROJECT_REPOS` will fail the build even if the team's `build.gradle` contains no repository block. Treat this as a signal to reconfigure or replace the plugin rather than disabling the policy without investigation.

### Limitations of FAIL_ON_PROJECT_REPOS

This mode **does not govern every download path in the Gradle ecosystem**. Specifically:

- `pluginManagement.repositories` is a **separate** configuration set and must be designed explicitly.
- `buildscript.repositories` and init scripts can use separate resolution paths.
- `buildSrc`, included builds, toolchain downloads, or external tools invoked by Gradle tasks (npm, Docker, `curl`) must be inventoried independently.
- `publishing.repositories` is a **write target**, not a project dependency source.
- It does not replace DNS/firewall/egress controls if compliance forbids direct public downloads.

Therefore, acceptance testing should observe actual **network traffic and logs** during builds, not just grep for `mavenCentral()` in root settings.

## 6. Using Nexus Group, Proxy, and Hosted for the Right Purpose

A reference architecture:

~~~mermaid
flowchart LR
    subgraph Client["Gradle"]
      P["plugins DSL"]
      D["implementation, testImplementation"]
      U["maven-publish"]
    end
    subgraph Nexus["Nexus Repository"]
      GP["gradle-plugins : Maven group"]
      GD["maven-public : Maven group"]
      Host["maven-releases : Maven hosted"]
      Snap["maven-snapshots : Maven hosted"]
      PP["gradle-plugin-portal-proxy"]
      MC["maven-central-proxy"]
      Internal["maven-internal-releases"]
    end
    P --> GP
    D --> GD
    GP --> PP
    GP --> MC
    GD --> MC
    GD --> Internal
    U --> Host
    U --> Snap
~~~

**Customize the model:** `gradle-plugins` must include members supplying both markers and plugin implementations. You may also need internal plugin hosted repositories or organization-specific proxies. `maven-public` can include hosted repositories, a Maven Central proxy, and approved partner sources. Never mix Maven, npm, and Docker into **the same repository group**, because Nexus groups require matching formats.

### Member Ordering and Dependency Confusion

If the same `group:artifact:version` appears in an internal hosted repo and a public proxy, member ordering and metadata responses can influence what gets resolved. Do not rely solely on member order while ignoring the risk of **name-squatting / malicious public packages**.

Measures to consider:

1. Use `groupId` namespaces owned and controlled by the organization.
2. Design hosted/group repositories with clear ownership, member order, RBAC, and policies.
3. When teams have differing trust boundaries, use **separate repositories or groups** to enforce read isolation.
4. Use Gradle **content filters / exclusive content** to guarantee internal coordinates resolve only from internal sources.
5. Pin versions and verify checksums/provenance or dependency verification as required, rather than trusting package names alone.

Kotlin DSL example where one namespace is resolved exclusively from an internal Maven hosted repo while external dependencies come from another Nexus group:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://nexus.example.org/repository/maven-internal/")
                }
            }
            filter {
                // Example for an exact groupId; expand to match actual namespaces.
                includeGroup("org.acme.internal")
            }
        }
        maven {
            name = "approvedExternal"
            url = uri("https://nexus.example.org/repository/maven-external/")
        }
    }
}
~~~

In this example, coordinates matching **exactly** `org.acme.internal` are queried only from `acmeInternal`; sub-groups such as `org.acme.internal.tools` require additional filter rules if used. Do not point `approvedExternal` at a Nexus group that still includes internal hosted repos and assume physical isolation; verify the members of every group.

**Note:** `exclusiveContent` in `pluginManagement` has specific interactions with `buildscript.repositories`; test against your existing build logic and plugins before rolling out.

## 7. Safe Credentials When Using Nexus in CI

### 7.1. Keep Credentials Out of Git

Nexus often restricts internal package reads with service accounts or tokens. Do not hard-code usernames or passwords in settings:

~~~groovy
// Do not do this: secrets enter Git history and may leak in logs.
maven {
    url = uri('https://nexus.example.org/repository/maven-public/')
    credentials {
        username = 'ci-user'
        password = 'hard-coded-secret'
    }
}
~~~

Instead, use **Gradle properties** or environment variables supplied by the CI secret store. A safer example in `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.org/repository/maven-public/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}
~~~

In CI, inject secrets such as:

~~~text
ORG_GRADLE_PROJECT_nexusReadUser       = (CI secret)
ORG_GRADLE_PROJECT_nexusReadPassword   = (CI secret)
~~~

These are **variable names**, not literal assignments. Gradle maps `ORG_GRADLE_PROJECT_` environment variables into project properties, which `providers.gradleProperty(...)` reads in settings. On developer workstations, configure corresponding entries in **Gradle user home** (`~/.gradle/gradle.properties`, or `%USERPROFILE%\.gradle\gradle.properties` on Windows) with restricted file permissions and never commit them to Git.

If Nexus allows anonymous read access, omit `credentials` on read endpoints. If using tokens, username and password correspond to the account and token format supported by your Nexus instance—check repository auth requirements. When using Basic authentication, send credentials strictly over **HTTPS** and verify auth behavior against server configuration.

### 7.2. Separate Read and Write Identities

| Workload | Recommended Identity | Nexus Permissions |
|---|---|---|
| Developers and PR builds | `gradle-read` | Read on required groups/hosted repos |
| Integration test jobs | `gradle-ci-read` | Read; no publish permissions unless required by workflow |
| Snapshot jobs | `gradle-snapshot-publisher` | Write to the project's Maven snapshot hosted repo |
| Release jobs from protected tags | `gradle-release-publisher` | Write to approved Maven release hosted repo |
| Platform admins | Dedicated admin accounts | Repo configuration, roles, cleanup, backups per role |

Pull requests from forks or untrusted sources **must never receive publish secrets**. Do not use admin tokens to bypass `403` errors; fix the specific privileges or URLs according to policy.

## 8. Publishing Gradle Artifacts Is Still Configured Separately

To clear up a common misconception: `dependencyResolutionManagement` only configures **reading project dependencies**; it does not replace `maven-publish`. Example Kotlin DSL Java module publishing to a hosted repository:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.acme.payments"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://nexus.example.org/repository/maven-releases/")
            credentials {
                username = providers.gradleProperty("nexusPublishUser").orNull
                password = providers.gradleProperty("nexusPublishPassword").orNull
            }
        }
    }
}
~~~

In the release CI job, supply:

~~~text
ORG_GRADLE_PROJECT_nexusPublishUser     = (publish secret)
ORG_GRADLE_PROJECT_nexusPublishPassword = (publish secret)
~~~

Then run via the **Gradle Wrapper**:

~~~bash
./gradlew --no-daemon clean test publish
~~~

On Windows, use `gradlew.bat`. This example publishes a **release**. For snapshots, select the snapshot hosted URL based on version/release rules and policy; do not push `1.2.0-SNAPSHOT` to a release-only hosted repository. Gradle can publish POMs and Gradle Module Metadata (`.module`) when configured properly; Nexus must allow the format, path, permissions, and published artifact.

**Three layers of responsibility:** Gradle builds and uploads artifacts; CI gates release steps and credentials; Nexus authenticates, stores, and distributes them. If `build` passes yet no package appears in Nexus, check whether the pipeline actually ran the `publish` task.

### Build Once, Deploy Across Environments

Produce a release with a fixed version, checksum, and provenance, then promote that exact binary across staging and production. Never edit a JAR in the blob store or overwrite a production version to "tweak a config"; if application changes are needed, release a new version and update consumers.

## 9. Gradle Wrapper, Caching, and Version Management

### 9.1. Wrapper and Gradle Versions

`gradlew` (or `gradlew.bat`) runs the exact Gradle version pinned for the project. Using the Wrapper instead of a locally installed `gradle` keeps CI and developer builds consistent.

However, the **Gradle Wrapper distribution** is downloaded from the URL in `gradle/wrapper/gradle-wrapper.properties` and is **not controlled by `dependencyResolutionManagement.repositories`**. If company policy mandates downloading everything from internal infrastructure, manage `distributionUrl` / internal mirrors through formal processes and verify distribution checksums and access permissions. Do not assume changing Maven repositories in settings redirects Gradle distribution downloads.

### 9.2. Runner Cache vs. Nexus Cache

| Cache Location | What It Stores | Owner |
|---|---|---|
| Gradle user home | Module/artifact metadata, dependency files, and build caches | Developer / CI runner |
| Nexus proxy | Packages and metadata fetched from upstream registries | Nexus operations team |
| CI cache | Runner-persisted directories reused across jobs, often including Gradle user home | CI team |
| Nexus hosted | Artifacts published by the organization | Nexus team + release owners |

Because multiple cache layers exist, a single green build does not prove Nexus was contacted. Use a fresh runner or temporary Gradle user home to verify the read path; avoid deleting `~/.gradle` indiscriminately on shared or production build runners.

### 9.3. Gradle --refresh-dependencies and --offline

~~~bash
# Instruct Gradle to re-verify dependency state against repositories.
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath

# Use only cached dependencies without checking Nexus.
./gradlew --offline test
~~~

`--refresh-dependencies` tells Gradle to **re-check** cache/repository freshness, but does not guarantee every binary is re-downloaded if contents have not changed; inspect logs and server access logs to distinguish. `--offline` helps when disconnected, but **is unsuitable for proving Nexus works**.

Gradle applies cache policies to dynamic and changing modules; `1.+` or SNAPSHOT/changing dependencies can change build outcomes over time. For releases, pin versions, avoid dynamic versions, and consider dependency locking/verification as needed.

## 10. Verifying Configuration with Gradle and Nexus

After updating settings, test **configuration**, the **read path**, the **plugin path**, and the **publish path**.

### 10.1. Confirming Settings Are Applied

~~~bash
# Use the project's Wrapper
./gradlew --version

# Inspect dependencies for a specific module
./gradlew :app:dependencies --configuration runtimeClasspath

# Trace why a version was selected
./gradlew :app:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
~~~

On Windows, replace `./gradlew` with `gradlew.bat`. Tasks like `dependencies` or `dependencyInsight` may not download all binary artifacts; to verify actual artifact downloads, run compile/test tasks or a test build with controlled caching.

### 10.2. Testing with an Isolated Gradle User Home

A test runner can set `GRADLE_USER_HOME` to an empty temporary directory and run:

~~~bash
# Unix shell example, for test environments only.
GRADLE_USER_HOME="$(mktemp -d)" ./gradlew :app:test --info
~~~

This creates a clean cache, though it will also need to fetch the Gradle Wrapper distribution if not cached; ensure a valid Wrapper download path exists. Do not apply this pattern to production pipelines without evaluating runtime and network impact, and avoid printing secrets when `--info` is enabled.

For fully isolated testing, consider a dedicated runner/container with a pre-staged Gradle distribution while still monitoring dependency and plugin requests in Nexus access logs.

### 10.3. Observing Evidence

- In Gradle logs, verify the Nexus URLs used for plugin markers and Maven artifacts.
- In Nexus, verify repository groups, member order, proxy/upstream status, permissions, and HTTP access logs per policy.
- During publish tests, verify `group:artifact:version` coordinates, POM/JAR/module metadata in the target hosted repo, and checksums.
- Test with real CI credentials; never use an admin account to simulate a runner.
- If direct Internet access is prohibited, check network egress and proxy/firewall logs outside Gradle.

**Never conclude "all dependencies go through Nexus" solely because a Nexus URL appears in settings.** Only an observed successful build through Nexus proves that tested path uses the intended endpoint; other paths still require separate verification.

## 11. Common Errors and Root-Cause Analysis

| Symptom | What to Check First | Remediation |
|---|---|---|
| `Plugin [id: ..., version: ...] was not found` | `pluginManagement.repositories`, plugin marker, Gradle Plugin Portal proxy | Verify marker and implementation paths; add approved Nexus members/upstreams |
| `Could not resolve ...` for project libraries | `dependencyResolutionManagement.repositories`, GAV, Nexus group, upstream | Test POM/JAR URLs via read endpoint and check versions |
| `Build was configured to prefer settings repositories ...` | Module or plugin `repositories` declarations | Remove/migrate project declarations or adjust plugin configuration |
| `Build was configured to fail on project repositories...` | `FAIL_ON_PROJECT_REPOS` caught a project-level repository addition | Identify the plugin/script adding the repo and centralize in settings |
| HTTP `401` during resolution | Read account/token, Gradle properties, Nexus endpoint | Grant read access to the group and verify secret injection |
| HTTP `403` during publish | Hosted URL, write role, protected CI job, publish token | Confirm `publishing.repositories` and write privileges on target hosted |
| HTTP `404` on Maven group | Wrong GAV, missing group member, metadata, or upstream | Test exact URL in Nexus, check proxy/group status and caches |
| Build still picks up stale version | Local Gradle cache, dynamic/changing module, Nexus metadata cache | Try `--refresh-dependencies`, clean runner, check Nexus proxy |
| `publish` creates no artifacts | Missing `maven-publish`/publication, wrong task or URL | Verify publication configuration and task outputs |
| Plugin works on dev machine, fails in CI | Plugin cached locally on dev; CI lacks Portal/proxy/credentials | Use a clean runner to uncover missing plugin sources |
| Build succeeds yet policy fails to block public packages | `mavenCentral()`/Portal fallback, included builds, init scripts, or open egress | Audit all sources and enforce network egress as required |
| `--offline` passes while Nexus is down | Local cache holds all dependencies | Do not use offline mode to test Nexus availability |

### Scenario A — Plugin Fails to Download While Dependencies Succeed

A project has `plugins { id("com.acme.quality") version "1.3.0" }`. Project `dependencies` resolve cleanly from `maven-public`, yet Gradle reports the plugin cannot be found. Check `pluginManagement.repositories` and the plugin marker first; `gradle-plugins` may be missing a Gradle Plugin Portal proxy or the internal implementation artifact. Adding `mavenCentral()` to `dependencies` **does not directly fix** the plugin path while `pluginManagement` remains misconfigured.

### Scenario B — Subproject Adds a Repository and CI Fails

Root settings enforces `FAIL_ON_PROJECT_REPOS`. An older plugin automatically injects `mavenCentral()` into `project.repositories`, causing Gradle to halt during configuration. This is the policy working as intended. Locate the source adding the repository from the error/stacktrace, configure the plugin to use centralized sources, upgrade the plugin, or plan a migration—do not disable the mode organization-wide just to silence one module.

### Scenario C — Publish Returns 403 Even Though Tests Pass

`./gradlew test` downloads dependencies with the read token and succeeds. `./gradlew publish` fails with 403 because the release job reused the read token or pointed its publish URL at the Nexus group. Check `maven-publish.publishing.repositories` and write roles on the **hosted release** repository; CI must inject dedicated publish secrets only on protected tags. Passing tests do not verify write permissions.

### Scenario D — Same GAV in Multiple Sources

An internal package `org.acme.internal:security-core:2.3.0` exists in both an internal hosted repo and a public proxy. Without filter rules across multiple URLs, the resolver risks picking an unintended source. Design group naming and `exclusiveContent` for internal groupIds, verify artifact checksums/provenance, and restrict egress. Never assume a group named `trusted` guarantees packages were vetted.

## 12. Migration Workflow for Legacy Projects

Suppose an organization has 40 projects using `allprojects { repositories { mavenCentral() } }` and various modules adding custom endpoints. A phased migration plan:

1. **Inventory** every `settings.gradle(.kts)`, `build.gradle(.kts)`, plugin, `buildSrc`, included build, and CI script; catalog Maven Central, Plugin Portal, Google Maven, and partner/internal sources.
2. **Design Nexus**: create upstream proxies, internal hosted repos, a read Maven group for project dependencies, and a read group for plugin markers; verify member ordering and permissions.
3. **Pilot with standardized Gradle Wrapper**: configure `pluginManagement` and `dependencyResolutionManagement` in root settings on a sample project using `PREFER_SETTINGS` to surface legacy declarations.
4. **Clean up project-level repositories**: move `repositories { }` to settings, adjust plugins that add sources where possible, and wire read credentials through the CI secret store.
5. **Enable FAIL_ON_PROJECT_REPOS** after builds and tests pass on a clean runner; inspect logs and network traffic to confirm sources with no unapproved fallbacks.
6. **Separate publishing**: ensure `maven-publish` writes to hosted repositories matching version policy, with write tokens restricted to snapshot/release jobs.
7. **Failure testing**: simulate missing artifacts in the group, unavailable upstream proxies, expired tokens, missing plugin markers, and 403 publish errors; assign ownership for response.
8. **Maintain**: periodically audit source lists, Gradle Wrapper versions, tokens/roles, latency/caching, release metadata, and Nexus backup/retention policies.

Not every team has to share a single Nexus group if trust levels or permissions differ. The objective is **intentional centralized configuration per build**, platform-governed repositories, and clear dependency paths for each team.

## 13. Practical Exercises

### Exercise 1 — Fixing a Multi-Module Project

A project has the following `settings.gradle.kts`:

~~~kotlin
rootProject.name = "billing-suite"
include(":api", ":service")
~~~

`api/build.gradle.kts` contains `repositories { mavenCentral() }`, and `service/build.gradle.kts` contains `repositories { mavenLocal() }`. The organization requires all Maven dependencies to be fetched through `https://nexus.example.org/repository/maven-public/`.

**Tasks:**

1. Rewrite `settings.gradle.kts` using `dependencyResolutionManagement` and `FAIL_ON_PROJECT_REPOS`.
2. Remove repositories from both subprojects while preserving actual dependencies and tasks.
3. Explain why `mavenLocal()` can cause differing results between developer machines and CI.
4. Propose a verification method using the Gradle Wrapper and a runner with a clean cache.

**Reference solution:**

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://nexus.example.org/repository/maven-public/")
        }
    }
}
rootProject.name = "billing-suite"
include(":api", ":service")
~~~

If the project uses non-core plugins, add `pluginManagement` at the **top of the file** pointing to the Nexus Maven group for plugins. Follow authentication policy and use Gradle properties for credentials if the repository does not support anonymous reads.

### Exercise 2 — Distinguishing Three Access Paths

A pipeline uses:

- Plugin `com.acme.quality:1.3.0`.
- Dependency `org.apache.commons:commons-lang3:3.17.0`.
- Publish package `org.acme.billing:billing-client:1.2.0`.

Diagram and explain:

1. Which settings block resolves the plugin?
2. Which settings block resolves the dependency?
3. Where is the release upload configured? Does the Maven group need write permissions?
4. When the plugin marker is missing while the dependency downloads fine, where should you investigate?
5. How do the CI PR role and CI release role differ?

**Reference solution:** plugins resolve via `pluginManagement`; project dependencies via `dependencyResolutionManagement`; publishing via `maven-publish` into a Nexus **hosted** repo; read and write permissions are separate; investigate the plugin group and marker first when plugin resolution fails.

### Exercise 3 — Analyzing a fail-on-project-repos Error

After enabling `FAIL_ON_PROJECT_REPOS`, Gradle reports a plugin added a repository in a subproject. Explain whether this proves Nexus is broken, identify where the offending configuration originates, and propose two migration options that preserve centralized control.

**Reference solution:** the error is caused by Gradle's policy blocking project repository declarations; it does not indicate Nexus downtime. Upgrade or reconfigure the plugin or move the required source into settings, test with compatible plugin versions, and verify actual network behavior before enabling in CI.

### Exercise 4 — Hardening Security

Design a configuration using `nexusReadUser/nexusReadPassword` for plugins and dependencies, and `nexusPublishUser/nexusPublishPassword` solely for release jobs. Specify where secrets are stored, how Nexus privileges are scoped, how unauthorized public registry access is blocked, and how to roll back if a group member change causes Gradle to resolve the wrong package.

## 14. Acceptance Checklist

- [ ] Root build uses exactly one `settings.gradle` or `settings.gradle.kts`, with `pluginManagement` in a valid top position.
- [ ] `dependencyResolutionManagement.repositories` declares the proper Nexus Maven group and approved source order.
- [ ] `RepositoriesMode` is explicitly set; `FAIL_ON_PROJECT_REPOS` is enabled when enforcement is needed and plugin compatibility has been tested.
- [ ] Plugin markers and implementations resolve via Nexus `gradle-plugins` without relying on developer caches.
- [ ] Sources for `buildSrc`, included builds, init scripts, legacy buildscripts, and Wrapper distributions have been inventoried.
- [ ] Credentials come from Gradle properties or the CI secret store, with zero tokens in Git or logs.
- [ ] PR runners have read-only access; release runners have restricted publish rights to Maven hosted repositories on protected tags.
- [ ] Direct `mavenCentral()`/`gradlePluginPortal()` fallbacks outside policy are removed; network egress is verified when required.
- [ ] Gradle Wrapper, dependency/plugin versions, and build caches are managed consistently.
- [ ] Test builds on a clean runner download both plugins and libraries; Nexus logs confirm requests pass through the group/proxy.
- [ ] Publish tests produce POM/JAR/module metadata in the right hosted repository; readback tests pass with a read-only identity.
- [ ] Runbooks exist for missing plugins, `401/403/404`, stale caches, and plugins adding project repositories.

## References

- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and the three `RepositoriesMode` values.
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): differences between plugin sources and project dependency sources.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `FAIL_ON_PROJECT_REPOS`, content filters, and `exclusiveContent`.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement`, plugin markers, and plugin sources.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): preferring centralized configuration in settings.
- [Gradle — Publishing Maven Artifacts](https://docs.gradle.org/current/userguide/publishing_maven.html): `maven-publish`, publications, and publishing repositories.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle properties, environment variables, and credentials.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata/artifact caching and `--refresh-dependencies`.
- [Sonatype — Nexus Repository Documentation](https://help.sonatype.com/en/sonatype-nexus-repository.html): Maven hosted/proxy/group repositories, privileges, and operations.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): version policies, groups, and Nexus Maven configurations.
