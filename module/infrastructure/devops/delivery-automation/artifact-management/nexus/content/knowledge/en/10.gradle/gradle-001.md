# Declaring a Nexus Maven Repository to Resolve Dependencies with Gradle

## 1. Scenario: Where Does Gradle Fetch Dependencies From?

Suppose a team develops a Java service using **Gradle**. The service requires the internal library `com.example.platform:billing-client:1.4.0` and the public library `org.apache.commons:commons-lang3:3.14.0`. If each project points to a different address, builds can become inconsistent: a developer's machine downloads from Maven Central, CI downloads from a different repository, and a new service cannot access internal packages.

**Sonatype Nexus Repository** can act as the central hub for Gradle to resolve dependencies over the Maven protocol. Instead of scattering multiple repository URLs across projects, the team exposes a **Maven group repository** containing internal hosted repositories and upstream proxies. Gradle uses the group URL to locate **POMs, Gradle Module Metadata if published, JARs, and related assets**.

This lesson belongs to the **Gradle** chapter in the artifact management module with Nexus Repository. The focus is on **properly declaring a Nexus Maven repository so Gradle can download dependencies**; concepts regarding publishing, permissions, caching, and CI/CD are included where they explain resolution or help verify results.

After completing this lesson, you will be able to:

1. Distinguish Nexus Maven **group**, **hosted**, and **proxy** URLs, and select the appropriate endpoint for resolution.
2. Declare `repositories { maven { ... } }` using **Groovy DSL** and **Kotlin DSL**.
3. Configure repositories centrally in `settings.gradle` or `settings.gradle.kts` for multi-module projects.
4. Provide credentials securely when a repository does not allow anonymous read access.
5. Understand the difference between standard dependency resolution, plugin resolution, and publishing.
6. Inspect the dependency graph, network/authentication errors, and caching effects in both Gradle and Nexus.

> The hostnames and repository names used here are examples only. Replace them with your actual Nexus endpoints, and verify repository formats, group members, permissions, and TLS configuration on your target system. Gradle DSL examples follow common modern Gradle usage; verify specific applicability against your project's Gradle Wrapper version.

## 2. Dependency Path Map

### 2.1. Three Types of Nexus Repositories

A typical Maven setup includes:

| Nexus Repository | Type | Role | Should it be used as the Gradle resolve URL? |
| --- | --- | --- | --- |
| `maven-releases` | **hosted** | Stores Maven releases published by the organization | Possible, though typically accessed through a group |
| `maven-snapshots` | **hosted** | Stores internal snapshots | Possible if the project is permitted to use snapshots |
| `maven-central` | **proxy** | Fetches and caches dependencies from Maven Central | Possible, though typically accessed through a group |
| `maven-public` | **group** | Aggregates the Maven repositories needed by consumers | **Recommended as the unified read endpoint** |

A **group** repository combines repositories of the same format. It is a read endpoint; Gradle does not publish internal artifacts into a group. Pipelines publishing new artifacts must target the appropriate **hosted** repository via the proper publishing mechanism.

~~~mermaid
flowchart LR
  G["Gradle build: resolve dependencies"] -->|"HTTPS"| GP["maven-public (group)"]
  GP --> R["maven-releases (hosted)"]
  GP --> S["maven-snapshots (hosted)"]
  GP --> P["maven-central (proxy)"]
  P --> MC["Maven Central upstream"]
  CI["CI producer"] -->|"Publish release"| R
  CI -->|"Publish snapshot"| S
~~~

If production builds are not permitted to use snapshots, the group serving production can **exclude** `maven-snapshots`. Whether development teams share one group or use separate groups by trust level depends on the organization's security and governance requirements.

### 2.2. The URL Gradle Needs to Declare

In a typical Nexus Repository 3 deployment, Maven repositories use the path:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

For example:

~~~text
Gradle resolve:
https://nexus.example.internal/repository/maven-public/

CI publish release:
https://nexus.example.internal/repository/maven-releases/

CI publish snapshot:
https://nexus.example.internal/repository/maven-snapshots/
~~~

In this URL, `maven-public` is the **actual repository name** configured in Nexus; it is not a special Gradle keyword. Nexus instances behind a reverse proxy typically expose HTTPS on port 443, even if the Nexus application listens on a different internal port.

### 2.3. Maven Coordinates Are Separate from the Repository URL

Coordinates of a library:

~~~text
group    = com.example.platform
name     = billing-client
version  = 1.4.0
~~~

Gradle uses this information to locate metadata and files according to the Maven layout. For example, the expected POM path:

~~~text
/repository/maven-public/com/example/platform/billing-client/1.4.0/billing-client-1.4.0.pom
~~~

The repository name `maven-public` is not added to the group or artifact ID. A library can be moved from one hosted repository to another in Nexus while preserving the exact same Maven coordinates, provided the group endpoint and contents are preserved properly according to the migration plan.

## 3. Simplest Approach: Declaring in build.gradle (Groovy DSL)

For a small Java project using Groovy DSL, open `build.gradle` and declare the Java plugin, dependencies, and repository:

~~~groovy
plugins {
    id 'java'
}

repositories {
    maven {
        name = 'nexusMavenPublic'
        url = uri('https://nexus.example.internal/repository/maven-public/')
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    implementation 'com.example.platform:billing-client:1.4.0'
}
~~~

Explanation:

- `plugins { id 'java' }` applies Gradle's **built-in Java plugin**, which provides dependency configurations such as `implementation`, `compileClasspath`, and `runtimeClasspath`. This example does not yet need to resolve an external plugin.
- `repositories` tells Gradle **where to look for dependencies**. This block does not define where to upload artifacts produced by the project.
- `maven` selects a repository following the Maven layout and protocol.
- `url = uri(...)` is the URL of the **group** on Nexus.
- `name` makes logs and error messages easier to read; it does not need to match the Nexus repository name.
- `implementation` declares a dependency in the `group:name:version` format.

When running tasks that require dependency resolution, Gradle queries the declared repository (unless a valid cached copy satisfies the request). For example:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

On Windows, run `gradlew.bat dependencies --configuration runtimeClasspath` in the project directory. Both assume the project has the **Gradle Wrapper**. If the project does not have the Java plugin or this configuration, use the actual configuration name.

**Key takeaway:** a `repositories` block containing the correct Nexus URL is sufficient to declare the **dependency resolution source**, provided the group contains the required dependencies and the endpoint grants read access to the account.

## 4. Equivalent Configuration in Kotlin DSL

If the project uses `build.gradle.kts`, the syntax differs slightly:

~~~kotlin
plugins {
    java
}

repositories {
    maven {
        name = "nexusMavenPublic"
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.example.platform:billing-client:1.4.0")
}
~~~

Both DSLs accomplish the same task; do not copy Groovy syntax verbatim into a Kotlin file or vice versa. Common mistakes:

| Mistake | Example | Consequence |
| --- | --- | --- |
| Putting Groovy syntax in Kotlin DSL | `implementation 'g:a:v'` | Script compilation error |
| Omitting `uri(...)` where a URI is required | Assigning a string incompatible with the API | Configuration error depending on API/version |
| Declaring `dependencies` without any repository | `implementation(...)` with no download source | Resolution fails unless configured elsewhere |
| Pointing URL to an npm/Docker group by mistake | `/repository/npm-group/` | Incompatible with Maven dependency layout |
| Pointing to `maven-releases` while expecting Maven Central | Internal hosted repo does not contain external packages | Public dependencies cannot be found |

A way to verify without guessing is to check the **actual accessed URLs in Gradle/Nexus logs** and see the dependency resolved to the expected version.

## 5. Centralizing Configuration in settings.gradle for Multi-Module Projects

In a multi-module project, letting each `build.gradle` maintain its own repository list makes governance difficult. Gradle provides **dependencyResolutionManagement** in settings to apply repository configuration centrally for project dependencies.

### 5.1. Groovy DSL: settings.gradle

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = 'nexusMavenPublic'
            url = uri('https://nexus.example.internal/repository/maven-public/')
        }
    }
}

rootProject.name = 'billing-service'
include 'app'
include 'shared'
~~~

When using `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, Gradle throws an error if a project or plugin attempts to add a repository to project repositories. Therefore, **do not include additional `repositories { ... }` blocks in module `build.gradle` files** unless the policy is changed.

Depending on requirements, another mode such as `PREFER_SETTINGS` can be used to prioritize repositories declared in settings. When the goal is to prevent projects from calling external registries arbitrarily, `FAIL_ON_PROJECT_REPOS` catches non-compliant declarations early; however, you must verify the plugins and build logic in use.

### 5.2. Kotlin DSL: settings.gradle.kts

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}

rootProject.name = "billing-service"
include("app", "shared")
~~~

Depending on the project, `include("app", "shared")` must match actual modules. For a single-project build, `include` can be omitted.

**Operational benefit:** a single settings file defines the Nexus address across modules, reducing discrepancies between developer machines and CI. When updating the URL, review and rollout are also simpler.

### 5.3. Distinguishing from pluginManagement and buildscript

Gradle has distinct resolution paths:

| Component | Where it is declared | What does it resolve? |
| --- | --- | --- |
| **Project dependencies** | Project `repositories` or `dependencyResolutionManagement.repositories` in settings | Java/Kotlin libraries, application dependencies |
| **Plugin DSL** | `pluginManagement.repositories` in settings | Plugins declared with `plugins { id(...) version ... }` |
| **Legacy buildscript classpath** | `buildscript { repositories { ... }; dependencies { ... } }` | Libraries/plugins used directly in legacy buildscripts |
| **Publishing** | `publishing.repositories` with the `maven-publish` plugin | Endpoint where artifacts are pushed **to** hosted |

Therefore, configuring `dependencyResolutionManagement` alone **does not automatically route all Gradle plugins** through Nexus. If the organization requires all artifacts and markers to go through Nexus, you must design and test plugin repositories separately.

## 6. Plugin Resolution: When Is Another Endpoint Needed?

Core plugins such as `java` are bundled with Gradle. External plugins, such as a plugin published to the Gradle Plugin Portal, may require Gradle to locate **plugin marker artifacts** and the plugin's dependencies.

Example in `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusGradlePlugins"
            url = uri("https://nexus.example.internal/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://nexus.example.internal/repository/maven-public/")
        }
    }
}
~~~

Here, `gradle-plugins` is **a Maven repository or group prepared by the Nexus administrator** and verified to serve plugin markers and related artifacts; it is not a repository pre-created in every Nexus instance. Gradle Plugin Portal and some plugin dependencies may require appropriate upstreams.

If the organization permits direct access to the Plugin Portal, `gradlePluginPortal()` can be configured in `pluginManagement.repositories`; this adds a download path outside Nexus. When network policy enforces routing through Nexus, configure appropriate upstreams/proxies in Nexus, test with an actual plugin, and avoid leaving external fallbacks that bypass policy.

**Pitfall to avoid:** assuming that declaring `maven-public` in `build.gradle` will resolve every plugin in `plugins { ... }`. Resolution happens in different phases, and plugin resolution can fail before project dependencies are evaluated.

## 7. Authenticating Against a Private Nexus Repository

### 7.1. Read Access Model

Nexus can allow anonymous reads or require an authorized account/group. If a repository is private, Gradle must send appropriate credentials over HTTPS.

In **Kotlin DSL**, credentials can be read from environment variables provided by CI:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")

        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
        }
    }
}
~~~

In **Groovy DSL**:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')

        credentials {
            username = providers.environmentVariable('NEXUS_READ_USER').orNull
            password = providers.environmentVariable('NEXUS_READ_PASSWORD').orNull
        }
    }
}
~~~

These examples use `providers.environmentVariable` and `orNull`, matching modern Gradle's Provider API. When variables are missing, the values can be null and requests to an authenticated repository will fail or require configuration handling; for pipelines enforcing private Nexus usage, check variables early and fail with a clear error.

**Never commit actual values** of `NEXUS_READ_PASSWORD` in `build.gradle[.kts]`, settings, repository-tracked `gradle.properties`, or CI scripts. Secrets should come from a CI secret manager or a protected developer environment. Avoid `println` on credentials and avoid exposing unfiltered Gradle `--debug` logs publicly.

### 7.2. When Are Other Authentication Mechanisms Needed?

The examples above use standard username/password configuration. Nexus may support other token/realm mechanisms depending on version and security policy. In those cases, configure according to what Gradle HTTP transport and Nexus support, and verify from an actual client.

For environments requiring preemptive HTTP Basic authentication on the first request, Gradle can also configure an appropriate authentication scheme. Do not switch authentication schemes blindly upon seeing a 401; first verify the URL, role, credentials, certificates, and server response.

### 7.3. Separating Read and Publish Permissions

A Gradle consumer account only needs **artifact read access** through the appropriate group/hosted repository. Do not use an admin account or CI publisher account for ordinary dependency downloads.

When Gradle needs to publish, the `maven-publish` plugin declares repositories under `publishing { repositories { ... } }` and writes to a **hosted** repository such as `maven-releases` or `maven-snapshots`. That is a separate concern from the read-only repository configuration in this lesson.

## 8. Designing Repository Ordering and Trust Boundaries

### 8.1. Avoiding Inconsistent Download Paths

A configuration that works on a laptop but fails in CI:

~~~groovy
repositories {
    mavenLocal()
    mavenCentral()
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
    }
}
~~~

Issues that can arise:

- `mavenLocal()` pulls packages previously published to the local Maven cache, making builds irreproducible on other machines.
- `mavenCentral()` allows direct downloads from upstream, bypassing Nexus centralized controls and caching.
- Multiple sources containing the same coordinates can cause metadata/artifact mismatches or dependency confusion risks.
- Repository ordering and Gradle's source selection rules affect where Gradle looks for a module; do not assume "if fetching an asset fails, it will always transparently fall back to the next repository."

For an organization that has standardized on a Nexus group, it is generally best to configure **a single primary group endpoint** and ensure the needed sources are included in that group. If a specialized repository is required, add it intentionally and restrict what may be fetched from it rather than adding repositories indiscriminately.

### 8.2. Filtering Sources by Package Group

Gradle supports **content filters** to define which repository serves which package groups. This is an advanced feature needed when multiple repositories are configured, and is unnecessary when using a single Nexus group.

Groovy DSL example: fetch modules in the internal group only from a dedicated hosted repository:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-releases/')
        content {
            includeGroup 'com.example.platform'
        }
    }
    maven {
        url = uri('https://nexus.example.internal/repository/maven-public/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}
~~~

This is an **example of intentional source separation**, not a default recommendation. It only works if the first hosted repository actually contains **all** internal modules under `com.example.platform` required by the build. If snapshots reside in a different hosted repo or internal packages are served through a shared group, the filter can cause Gradle to report missing packages. Test completeness and permissions before adopting it.

In many setups, enforcing package source boundaries via **Nexus group members, RBAC, and upstream proxies** is easier to maintain than duplicating lengthy filters across every project.

## 9. Verification Workflow: Does the Dependency Actually Come Through Nexus?

A syntactically valid configuration does not guarantee the build fetches packages from the right place. Verify on both the client and Nexus.

### Step 1 — Pick Real Dependencies

Example public package:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

and an internal package published by the organization:

~~~text
com.example.platform:billing-client:1.4.0
~~~

If the internal package has not been published yet, use an artifact known to exist in your lab Nexus. Do not conclude an endpoint is misconfigured just because an illustrative coordinate was never uploaded.

### Step 2 — Check the Group in Nexus

With an appropriately privileged account, verify:

- `maven-public` has format **maven2** and type **group**.
- The group contains the required hosted and proxy members for the target audience.
- The internal hosted repository actually contains the declared coordinates and version.
- The Maven Central upstream proxy is operational and can reach upstream on cache misses.
- Consumers have read permissions through the group path.

Consumers only need the published read URL; they do not need administrative privileges to alter group members.

### Step 3 — Run the Gradle Dependency Report

In a project with the Java plugin:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

This command displays the resolved dependency tree for `runtimeClasspath`. If a dependency cannot be found, Gradle typically lists the locations searched or related diagnostics; the exact output depends on caching and Gradle version.

To inspect why a specific module version was selected:

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

`dependencyInsight` is useful when multiple dependencies pull different versions or when conflict resolution rules apply. It does not necessarily show the exact HTTP URL used if the dependency was served from cache, so combine it with the next step.

### Step 4 — Inspect Requests and Caching

Run from an environment whose Gradle cache does not yet contain the target package, such as a clean test CI runner, to observe actual download activity. Combine with client logging at an appropriate level:

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
~~~

`--info` can help, though it is not guaranteed to print every request or URL in all Gradle versions. Cross-check **Nexus/reverse proxy access logs** for requests to `/repository/maven-public/` at the same timestamp. Avoid sharing logs containing tokens, usernames, or sensitive URLs.

If you re-run Gradle on a machine that already has the artifacts in its Gradle cache, **seeing no new requests to Nexus can be completely normal**. To distinguish client cache from Nexus proxy cache, record the state of both sides.

### Step 5 — Check a POM via the Endpoint

For a group allowing anonymous read access, an illustrative check:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}s\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

If the group requires authentication, `curl` without credentials will return 401 even when Gradle is properly configured with username/password and succeeds. For private endpoints, test using a tool or configuration that handles credentials securely; avoid passing passwords directly on the command line where they can leak into shell history.

Success means **Gradle resolves the expected version, access logs show the right source when actual requests occur, and downloaded contents match the expected artifact**.

## 10. How Gradle Cache Differs from Nexus Proxy Cache

The two caching layers serve different purposes:

| Cache Layer | Where does it live? | What does it help with? |
| --- | --- | --- |
| **Gradle dependency cache** | Developer workstation or Gradle runner | Avoids re-downloading metadata and artifacts already present if still valid |
| **Nexus proxy cache** | Nexus proxy repository and blob store | Avoids re-fetching content from upstream across multiple clients |
| **OS/network caches** | Operating system or intermediate network layers depending on deployment | Reduces I/O or connection overhead in certain scenarios |

Three scenarios to distinguish:

~~~text
Gradle client cache hit:
Gradle → local cache (may not call Nexus)

Client cache empty, Nexus proxy cached:
Gradle → Nexus group → proxy cache → Gradle

Client cache empty, Nexus proxy not cached:
Gradle → Nexus group → proxy → upstream → Nexus cache → Gradle
~~~

First run slow, subsequent runs fast can be caused by caching at **any layer**, not just Nexus. Never wipe all production caches just to test a hypothesis; use controlled test environments and data.

### 10.1. Using --refresh-dependencies Properly

When suspecting metadata has changed:

~~~bash
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

The `--refresh-dependencies` flag instructs Gradle to re-verify metadata/artifact freshness according to its caching mechanism; **it does not mean every JAR will be re-downloaded in full** if Gradle confirms existing content is unchanged. If the Nexus proxy holds stale metadata or faces upstream errors, refreshing on the client may not resolve the root cause.

Avoid deleting `~/.gradle/caches` or Nexus blob stores arbitrarily as a first troubleshooting step: losing cache increases load and can mask real issues.

### 10.2. SNAPSHOTs and Changing Dependencies

In Maven, version `1.5.0-SNAPSHOT` can be published multiple times with timestamped artifacts and updated metadata. Gradle has a **changing modules** mechanism and cache expiration windows for mutable metadata/artifacts. If a project depends on snapshots and needs frequent updates, understand your Gradle version's caching rules and how the repository serves metadata.

Groovy DSL example for **an intentional development configuration**:

~~~groovy
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor 5, 'minutes'
}
~~~

This sets the cache duration for changing modules to 5 minutes on the affected configurations. **Do not treat this as a universal optimal value**: short TTLs increase requests and load on Nexus; long TTLs can delay consumers seeing new snapshots. For production, use stable release versions instead of floating snapshot dependencies.

To ensure a specific dependency is treated as changing if needed, Gradle allows marking `changing` in the dependency declaration. Automatic Maven SNAPSHOT detection and caching behavior depend on version, client, and metadata; when investigating, verify with actual resolution outputs rather than a single build run.

### 10.3. Dynamic Versions and Build Reproducibility

Declaring:

~~~groovy
dependencies {
    implementation 'com.example.platform:billing-client:1.+'
}
~~~

allows the selected version to change whenever a newer release appears in the repository. This is risky when reproducible builds are required, especially when groups, proxies, caches, and lockfiles differ across environments.

In release pipelines, prefer **explicit pinned versions** or Gradle's **dependency locking / dependency verification** mechanisms. To verify integrity, record the version, checksums, and provenance of artifacts distributed through Nexus; do not treat successful resolution as proof that a package passed security checks.

## 11. Integrating Repository Configuration into CI/CD

A CI runner using Gradle requires three sets of conditions:

1. **Build logic**: Gradle Wrapper, `settings.gradle[.kts]`, `build.gradle[.kts]`, and dependency versions.
2. **Network + TLS**: runner resolves Nexus DNS, has HTTPS connectivity, and trusts the certificate.
3. **Credentials + permissions**: read-only account for the right repositories; secrets injected at runtime.

A typical pipeline:

~~~mermaid
flowchart TD
  A["Checkout commit and Gradle Wrapper"] --> B["Load Nexus config and secrets"]
  B --> C["Connect via HTTPS to Nexus group"]
  C --> D{"Dependency in Gradle cache?"}
  D -->|"Yes, still valid"| E["Use Gradle cache"]
  D -->|"Missing/needs check"| F["Resolve from Nexus"]
  F --> G["Hosted or proxy member"]
  G --> H["Download metadata and artifacts"]
  H --> I["Compile, test, package"]
  E --> I
  I --> J{"Checks passed?"}
  J -->|"No"| K["Fail and archive error logs"]
  J -->|"Yes"| L["Record version, dependency lock/report, and build output"]
~~~

Note that caching in the diagram is a logical model; Gradle may still check metadata even when artifacts exist locally, and Nexus may be contacted to validate cache state.

### 11.1. What Should Be Committed to Git?

| Item | Safe to commit? | Reason |
| --- | --- | --- |
| Public/internal Nexus URL and repository name | **Yes**, if not considered sensitive by company policy | Keeps builds consistent |
| `settings.gradle[.kts]` and `build.gradle[.kts]` | **Yes** | Build configuration must be reviewable |
| Gradle Wrapper scripts and wrapper properties | **Yes** | Pins the Gradle version used by the project |
| Dependency lockfiles / verification metadata | **Yes**, after verifying contents | Supports reproducible builds and detects unexpected changes |
| Actual username/password/token | **No** | Secrets must be protected, revocable, and rotated |
| Log output containing Authorization headers | **No** | Can expose read or publish access |
| Personal Gradle cache | **No** | Machine-local state, non-reproducible |

In CI, use **read-only** scoped credentials for the resolution step. Publishing pipelines require a separate account and endpoint with least-privilege write access on the target hosted repository.

### 11.2. Impact of Timeouts and Request Volume

A Gradle build can fetch many small POMs and JARs. If the Nexus proxy experiences cache misses or the blob store has high latency, build times grow even when total MiB transferred is small. When assessing performance, inspect:

- Number of dependencies and artifacts actually downloaded.
- State of Gradle local cache and Nexus proxy cache.
- p95/p99 latency/HTTP status, time to first byte, transfer throughput.
- Number of concurrent runners and backend load.
- Health of Maven Central upstream, DNS/TLS, and reverse proxy.

Do not blindly increase all timeouts or concurrency to mask 401/403/404 errors; those errors require fixing permissions, coordinates, or repository configuration first.

## 12. Troubleshooting Common Errors

| Symptom | Causes to check | How to verify |
| --- | --- | --- |
| `Could not resolve` internal module | Wrong coordinates, version not published, group missing hosted member | Browse/Search Nexus, compare group URL and dependency |
| Cannot resolve Maven Central libraries | Group missing proxy, proxy offline, upstream error | Check Maven Central proxy and Nexus logs |
| Gradle reports 401 | Missing/wrong credentials or auth scheme | Check environment variables/secrets, URL, realm |
| Gradle reports 403 | Account lacks repository read permissions | Check role/privileges on group/members as configured |
| Gradle reports 404 | Wrong repo name/path, group member, package, or metadata | Verify exact URL and POM path |
| TLS handshake/certificate error | Runner does not trust CA or hostname mismatch | Check certificate chain and runner truststore |
| Plugin resolution fails, regular dependencies resolve OK | `pluginManagement` unconfigured or missing plugin marker | Check plugin repo and resolution logs |
| Repo configured in settings, yet build calls another URL | `buildscript`, `pluginManagement`, init script, or project repositories | Audit every repository scope and centralization mode |
| Works on machine A, fails on clean runner | Machine A has local cache/`mavenLocal` or personal credentials | Test from representative runner; inspect sources/config |
| Stale snapshot continues to be used | Changing modules cache/metadata/update policy | Compare metadata timestamps, TTL, run controlled refresh |
| Build results vary day by day | Dynamic versions, changing modules, different sources | Pin versions, use locking/verification, diff dependency reports |
| HTTP 502/504 or mid-download drops | Reverse proxy/backend/upstream timeout or overload | Correlate proxy, Nexus, and storage metrics/logs |
| Public Gradle plugin still downloads directly | Plugin Portal configured separately | Inspect `pluginManagement.repositories` and plugin source |

Important reminder: **an HTTP status alone does not pinpoint the root cause**. Nexus, reverse proxies, Gradle, and upstreams can emit different messages. Correlate timestamps, request URLs, client identity, package state, and logs before concluding.

### 12.1. Scenario: Package Exists in Hosted, Yet Gradle Reports 404

Suppose `billing-client:1.4.0` exists in `maven-releases`, but Gradle queries `maven-public` and reports not found. Investigation order:

1. Confirm POM/JAR and coordinates **com.example.platform:billing-client:1.4.0** exist in the hosted repository.
2. Open the `maven-public` group configuration and verify `maven-releases` is a member.
3. Check the Gradle account's read privileges on the group/members according to your Nexus setup.
4. Confirm the Gradle build declares the **exact** `/repository/maven-public/` URL and has no repo filter blocking `com.example.platform`.
5. Check whether other repositories, `mavenLocal()`, init scripts, or a corrupted cache are interfering.
6. Test resolution from a fresh client with logs and permissions matching CI.

Do not re-publish the same release version or wipe blob stores to "fix" a 404 before confirming whether the package is actually missing.

### 12.2. Scenario: Gradle Reports Plugin Not Found

The project uses:

~~~kotlin
plugins {
    id("com.example.quality") version "1.2.0"
}
~~~

Even though `dependencyResolutionManagement` points to `maven-public`, the plugin can still fail because Gradle resolves plugins through `pluginManagement.repositories`. Check the plugin marker, implementation artifact, upstream proxy, and configured plugin repositories. Only add `gradlePluginPortal()` directly if allowed by network and security policy; if the organization requires routing through Nexus, prepare the corresponding group/proxy.

## 13. Lab: Migrating a Gradle Project to Nexus

### 13.1. Prerequisites

A Java project using the Gradle Wrapper and a lab Nexus instance containing:

~~~text
maven-releases  -> hosted, stores internal libraries
maven-central   -> proxy to Maven Central
maven-public    -> group containing maven-releases and maven-central
~~~

Public package available: `org.apache.commons:commons-lang3:3.14.0`. For the internal package `com.example.platform:billing-client:1.4.0`, the instructor should pre-publish a real artifact or substitute an existing coordinate in the lab.

### 13.2. Tasks

1. Write `build.gradle` **or** `build.gradle.kts` with the Java plugin, `repositories.maven` pointing to `maven-public`, and both dependencies.
2. Move repository configuration into `settings.gradle[.kts]` and set `FAIL_ON_PROJECT_REPOS` if supported by the Gradle Wrapper. Remove project-level repository declarations from modules.
3. If the group is private, read credentials from environment variables or the runner's secret store, ensuring committed files contain no tokens.
4. Run `dependencies --configuration runtimeClasspath` and `dependencyInsight` for `commons-lang3`.
5. Observe Nexus/access logs when the client actually needs to fetch dependencies to confirm requests go through `maven-public`.
6. Compare resolution from an empty client cache against a repeat run; record which caches were warm.
7. Run controlled fault injection in the lab (wrong repo URL or account without read privilege); record the errors and diagnostic steps.
8. If the project uses external plugins, declare a dedicated plugin repository in settings and verify a plugin actually resolves from the expected endpoint.

### 13.3. Final Configuration Example for Kotlin DSL

In `settings.gradle.kts`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "gradle-nexus-lab"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusMavenPublic"
            url = uri("https://nexus.example.internal/repository/maven-public/")

            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}
~~~

And in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.example.platform:billing-client:1.4.0")
}
~~~

**Note:** if Nexus allows anonymous reads, omit the `credentials` block entirely. If authentication is required, supply `NEXUS_READ_USER` and `NEXUS_READ_PASSWORD` from your secret manager before running the build.

Verification commands:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

The expected output is Gradle listing the exact modules/versions, the build successfully downloading artifacts from the group when needed, and no direct contact with external upstreams outside Nexus if network design requires centralization.

### 13.4. Sample Verification Sheet

| Check Item | Completion Evidence |
| --- | --- |
| Nexus group has correct format | `maven-public` is a maven2 group with required members |
| Valid DSL | Gradle Wrapper configures successfully |
| Public library resolves | `commons-lang3:3.14.0` appears in the dependency report |
| Internal library resolves | Real coordinates in Nexus download successfully via Gradle |
| No unintended repositories declared | Only approved endpoints appear in configuration and relevant logs |
| Safe credentials | No passwords/tokens in source or shared logs |
| Centralization works | Modules need no separate repository declarations; policy mode is enforced |
| Plugin resolution verified separately | External plugins resolve from the intended source when used |
| Caches distinguished | Both Gradle cache and Nexus proxy cache noted during testing |
| Errors diagnosed | 401/403/404/TLS/cache/plugin issues separated into evidence-backed hypotheses |

## 14. Self-Assessment Questions and Summary

1. Why should Gradle point to the `maven-public` group to resolve dependencies rather than pointing only to `maven-releases` hosted?
2. Is the `repositories` block in Gradle used to download dependencies or to publish artifacts?
3. What are the differences between `build.gradle` and `build.gradle.kts` when declaring a Maven repository?
4. Why are `dependencyResolutionManagement` and `FAIL_ON_PROJECT_REPOS` helpful for multi-module projects?
5. Why can a Gradle plugin fail to resolve even when Java libraries from a Nexus group download successfully?
6. When a group requires authentication, how should credentials be supplied without committing secrets to Git?
7. If Gradle runs again and the Nexus access log shows no new requests, does that mean the group is broken?
8. Does `--refresh-dependencies` guarantee re-downloading every JAR? If not, what else should be checked?
9. When using `1.5.0-SNAPSHOT` or `1.+`, what factors reduce build reproducibility?
10. If CI returns 404 for a package visible in Nexus Browse, what are the priority checks?

**Completion criteria:** learners can declare a Nexus Maven group URL in Gradle using Groovy or Kotlin DSL, centralize repositories across multiple modules, authenticate securely, explain clearly why plugins and publishing are separate flows, and prove dependencies resolve to the expected version using Gradle and Nexus evidence.
