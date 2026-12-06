# Applying Content Filtering to Select the Right Dependency Source in Gradle and Nexus

## 1. Problem Statement: Right Dependency Name, Wrong Source

An organization uses **Sonatype Nexus Repository** to distribute internal libraries and cache external dependencies. A Java application built with Gradle requires two modules:

~~~text
com.example.platform:payment-client:2.4.0
org.apache.commons:commons-lang3:3.14.0
~~~

`payment-client` is published by the Platform team to the organization's Maven hosted repository; `commons-lang3` is a public dependency cached from Maven Central. If Gradle configures both internal Nexus and a public repository without partitioning rules, a coordinate may be queried from an unintended source. That setup can produce confusing 404 errors, increase query volume, hurt build reproducibility, or widen the **dependency confusion** attack surface if an internal package name gets published externally.

**Repository content filtering** is Gradle's capability to restrict **which groups or modules may be searched in which repository**. Paired with Nexus hosted/proxy/group layouts, filters express the routing policy clearly: internal packages follow a controlled path, while external dependencies flow through an approved proxy.

This lesson in the **Gradle** chapter of the Nexus Repository operations module focuses directly on **applying content filtering to route dependencies to the right sources**. Concepts around Maven hosted/proxy/group repositories, permissions, CI/CD, and troubleshooting are included to verify resolution rules.

After completing this lesson, you will be able to:

1. Explain why Gradle needs source-selection rules when multiple Maven repositories are configured.
2. Distinguish `content { include.../exclude... }` from `exclusiveContent { ... }`.
3. Write equivalent examples in **Groovy DSL** and **Kotlin DSL**.
4. Place filters inside `dependencyResolutionManagement.repositories` for project-wide consistency.
5. Use `mavenContent { releasesOnly()/snapshotsOnly() }` when Maven release and snapshot hosted repos are separated.
6. Verify which sources are actually queried, resolution outputs, auth errors, caching, and configuration impact.
7. Recognize the security limits of client-side filtering alongside Nexus RBAC, groups, proxies, and publishing governance.

> Hostnames, repository names, groupIds, and modules here are illustrative data. Gradle features vary by version; run using your project's Gradle Wrapper and verify syntax for that version. Content filtering alone does not validate artifact safety or guarantee a Nexus endpoint has proper permissions.

## 2. Nexus Maven Repositories and Dependency Identity

### 2.1. Hosted, Proxy, and Group Repositories

A Nexus architecture can split sources as follows:

| Nexus Repository | Format / Type | Role | Target Audience |
| --- | --- | --- | --- |
| `maven-releases` | maven2 / hosted | Internal Maven releases | CI publishers write; authorized consumers read |
| `maven-snapshots` | maven2 / hosted | Internal Maven SNAPSHOTs | Development CI and test consumers |
| `maven-central-proxy` | maven2 / proxy | Caches modules from Maven Central | Consumers fetching external dependencies |
| `maven-internal` | maven2 / group | Aggregates approved internal hosted repos | Gradle looking up company packages |
| `maven-external` | maven2 / group | Aggregates approved upstream proxies | Gradle looking up external dependencies |

This design **separates internal and external sources** to demonstrate content filters. Another organization might expose only a single `maven-public` group containing both hosted and proxy repos. With a single group, Gradle declares one URL; if policy requires **routing package groups to distinct sources**, you need separate endpoints that actually isolate content or appropriate constraints on the Nexus side.

Nexus Repository 3 Maven URLs typically follow:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

Under this illustrative design:

~~~text
Internal: https://nexus.example.internal/repository/maven-internal/
External: https://nexus.example.internal/repository/maven-external/
~~~

**Gradle uses groups or hosted repos to read**, whereas publishing pipelines target a specific hosted repo such as `maven-releases`. Never confuse `repositories` for resolution with `publishing.repositories` of the `maven-publish` plugin.

### 2.2. Filtering Based on Module Coordinates

Gradle identifies a Maven module primarily by:

~~~text
group:name:version
com.example.platform:payment-client:2.4.0
org.apache.commons:commons-lang3:3.14.0
~~~

Common repository content rules operate on **group** and **module (group + name)**. Filters do not express permissions by username or secret; they determine which repository Gradle should query when resolving dependency coordinates.

For example:

~~~text
com.example.platform:*             → Nexus internal
org.apache.commons:*               → Nexus external
com.example.platform:payment-client → Internal source only
~~~

`com.example.platform:*` above is illustrative notation, **not Gradle DSL syntax**. Actual DSL syntax appears in the following sections.

### 2.3. Resolution Flow with Filters

~~~mermaid
flowchart TD
  G["Gradle resolves group:name:version"] --> F{"Group/module belongs to internal domain?"}
  F -->|"Yes"| I["Nexus maven-internal"]
  F -->|"No"| E["Nexus maven-external"]
  I --> H["Maven hosted releases/snapshots"]
  E --> P["Maven upstream proxy"]
  P --> U["Maven Central or approved upstream"]
  H --> A["POM / Gradle metadata / JAR"]
  U --> A
  A --> B["Gradle build and tests"]
~~~

This diagram shows the **intended policy**. Confirming Gradle actually queries only one source requires checking the full configuration, repository order, other filters, and request logs. On the Nexus side, group members and upstreams must align with policy; client filters cannot fix a Nexus proxy or group configured with the wrong members.

## 3. Standard Content Filters vs. Exclusive Content Filters

Gradle offers two primary mechanisms:

| Mechanism | Declaration Syntax | Meaning | Key Caveat |
| --- | --- | --- | --- |
| **Repository content filter** | `maven { content { includeGroup(...); excludeGroup(...) } }` | Restricts which modules may be searched **in that repository** | Does not automatically forbid that module in other repositories |
| **Exclusive content filter** | `exclusiveContent { forRepository { ... }; filter { ... } }` | Binds a module set to the specified repository and excludes it from all other repositories in that scope | Use when source-routing rules must be enforced unambiguously in Gradle |
| **Maven content filter** | `mavenContent { releasesOnly(); snapshotsOnly() }` | Restricts which Maven version kinds a repository serves | Complements group/module filters; not an authorization control |

Suppose you configure only `includeGroup("com.example.platform")` on `maven-internal` while keeping an unfiltered `mavenCentral()`. Then `maven-internal` will not look up other groups, **yet nothing in that include filter stops Gradle from querying the public repository for your internal group**.

When policy states "internal packages must **only** be searched in Nexus internal," use `exclusiveContent` or declare matching exclude/include filters across **every** permitted repository and verify the final configuration.

## 4. Basic `content` Filtering with Groovy DSL

In a project using `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
}

repositories {
    maven {
        name = 'nexusInternal'
        url = uri('https://nexus.example.internal/repository/maven-internal/')
        content {
            includeGroup 'com.example.platform'
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}

dependencies {
    implementation 'com.example.platform:payment-client:2.4.0'
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

Explanation:

- `nexusInternal` is simply a **Gradle repository name** for diagnostics and does not need to match the Nexus repository name.
- `includeGroup 'com.example.platform'` lets Gradle query `nexusInternal` only for **that exact group**.
- `excludeGroup 'com.example.platform'` prevents Gradle from querying `nexusExternal` for that group.
- `commons-lang3` belongs to `org.apache.commons`, so it is skipped on internal and resolved from external.
- This setup only works as intended when **no third unguarded repository** permits the internal group.

If the organization uses sub-groups like `com.example.platform.auth` or `com.example.platform.api`, `includeGroup 'com.example.platform'` **does not automatically include sub-groups**. Every Maven group is an independent identifier string; use carefully crafted regexes or list each group explicitly.

### 4.1. Equivalent Kotlin DSL

In `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    maven {
        name = "nexusInternal"
        url = uri("https://nexus.example.internal/repository/maven-internal/")
        content {
            includeGroup("com.example.platform")
        }
    }

    maven {
        name = "nexusExternal"
        url = uri("https://nexus.example.internal/repository/maven-external/")
        content {
            excludeGroup("com.example.platform")
        }
    }
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Groovy DSL allows `includeGroup '...'`, whereas Kotlin DSL requires `includeGroup("...")`. Syntactically valid Kotlin still depends on the Nexus endpoint existing, having accurate group members, and granting read access.

### 4.2. When to Use `includeModule` and `excludeModule`?

When only a single library comes from a special repository, filter by module rather than opening an entire group:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-special/')
        content {
            includeModule 'org.example.tools', 'legacy-client'
        }
    }
    maven {
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeModule 'org.example.tools', 'legacy-client'
        }
    }
}
~~~

This works if `org.example.tools:legacy-client` resides in `maven-special`, while other modules in `org.example.tools` continue resolving from external. When many modules share the same rule, group filtering is easier to maintain than a huge list of `includeModule` calls.

## 5. Group Patterns and Regular Expressions

Common Gradle APIs:

| Method | Matches By | Example |
| --- | --- | --- |
| `includeGroup(...)` | Exact group | `com.example.platform` |
| `excludeGroup(...)` | Exact group | `org.legacy` |
| `includeGroupByRegex(...)` | Regex matching group | `com.example.platform` and sub-groups |
| `excludeGroupByRegex(...)` | Regex excluding groups | Exclude entire internal package namespace from external |
| `includeModule(group, name)` | Exact module | `com.example.platform:payment-client` |
| `excludeModule(group, name)` | Exact module | Do not look up a specific module in this source |

Gradle also supports module-level regex filters, though exact groups and modules suffice for most teams. Use regexes only when namespaces follow strict conventions, because an overly broad regex can block valid packages or accidentally classify third-party packages as internal.

### 5.1. Regex for Internal Groups and Sub-Groups

Suppose we want to include:

~~~text
com.example.platform
com.example.platform.auth
com.example.platform.api
~~~

and exclude:

~~~text
com.example.platformish
com.example.partner
org.example.platform
~~~

Using a **Kotlin raw string** (triple quotes):

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-internal/")
        content {
            includeGroupByRegex("""com\.example\.platform(\..*)?""")
        }
    }
}
~~~

In a **Groovy single-quoted string**, escape the regex backslashes:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-internal/')
        content {
            includeGroupByRegex 'com\\.example\\.platform(\\..*)?'
        }
    }
}
~~~

The pattern `com\.example\.platform(\..*)?` matches the three fixed segments optionally followed by a dot and suffix. When writing regex strings, distinguish **DSL string escaping** from **regex escaping**—an unescaped dot in regex matches any character.

### 5.2. Validating Filters with a Decision Table

| Group | Matches Internal Regex? | Expected Source |
| --- | --- | --- |
| `com.example.platform` | Yes | Internal |
| `com.example.platform.api` | Yes | Internal |
| `com.example.platform.auth` | Yes | Internal |
| `com.example.platformish` | No | External, if approved |
| `org.apache.commons` | No | External |
| `com.example.partner` | No | External or dedicated partner source per policy |

Never treat `com.example.*` as "all internal" solely due to a shared prefix. Ownership and trust boundaries can differ between internal company packages and partner namespaces.

### 5.3. Combining Include and Exclude

Sometimes a repository holds most of a group except one legacy module. Understand the semantics: include/exclude rules govern what content is allowed from that repository; if logic grows lengthy with many exceptions, simplify repository design or split repos/groups intentionally. Avoid stacking dozens of overlapping rules on intuition—build a **group/module test matrix** to verify every resolution path.

## 6. `exclusiveContent`: Binding Internal Modules to One Source

When policy requires "every module in namespace `com.example.platform` must only be queried from internal sources," `exclusiveContent` expresses the rule more cleanly than putting `includeGroup` on one repo alone.

### 6.1. Groovy DSL

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = 'nexusInternal'
                url = uri('https://nexus.example.internal/repository/maven-internal/')
            }
        }
        filter {
            includeGroup 'com.example.platform'
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
    }
}
~~~

With this configuration:

- `com.example.platform:payment-client` resolves from **Nexus internal**.
- External modules like `org.apache.commons:commons-lang3` resolve from **Nexus external**.
- The exclusive rule **excludes matching modules from all other repositories** in the configured scope, so a spoofed package appearing in external will never serve as a fallback for internal coordinates.

### 6.2. Kotlin DSL

~~~kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "nexusInternal"
                url = uri("https://nexus.example.internal/repository/maven-internal/")
            }
        }
        filter {
            includeGroup("com.example.platform")
        }
    }

    maven {
        name = "nexusExternal"
        url = uri("https://nexus.example.internal/repository/maven-external/")
    }
}
~~~

Replace `includeGroup` with `includeGroupByRegex` if the internal team owns sub-groups. When **multiple repositories** (such as hosted releases and snapshots) belong to an exclusive group, Gradle allows listing multiple repositories inside `exclusiveContent`; match your Gradle version's API and avoid ambiguous overlapping rules.

### 6.3. Why "Fail Closed" Is Sometimes the Right Behavior

Suppose `payment-client:2.4.0` has not been published to `maven-internal`, yet an artifact with identical coordinates exists on an upstream proxy.

- With an unguarded config, Gradle might locate the artifact from the public source depending on declared repos and resolution behavior.
- With `exclusiveContent`, Gradle **queries only the designated source**; if missing from internal, the build fails.

A failed build here is **intentional**, preventing silent source switching. Investigate CI publishing, permissions, hosted/group URLs, and metadata—never remove the exclusive filter just "to get the build green."

### 6.4. Exclusive Filters Do Not Guarantee Complete Security

Client-side filtering cannot stop:

- Another pipeline using different Gradle settings that ignore the policy.
- A misconfigured internal Nexus group that accidentally includes an untrusted upstream proxy.
- A compromised publisher account pushing bad artifacts into internal hosted repos.
- Silent byte tampering if redeploy policies or manual admin edits permit overwrites.
- Malicious dependencies inside an already-approved repository.

Combine Gradle filtering with **Nexus RBAC, upstream allowlists, group member audits, immutable releases, checksums/dependency verification, vulnerability scanning, and build provenance**. Controls at both layers narrow dependency paths to the right sources, and each layer must be verified independently.

## 7. `mavenContent`: Separating Releases and Snapshots

Gradle provides Maven-specific content filters, including:

~~~groovy
maven {
    url = uri('https://nexus.example.internal/repository/maven-releases/')
    mavenContent {
        releasesOnly()
    }
}
~~~

This restricts lookups in that repository to **release versions** only. For snapshots:

~~~groovy
maven {
    url = uri('https://nexus.example.internal/repository/maven-snapshots/')
    mavenContent {
        snapshotsOnly()
    }
}
~~~

This complements Nexus's **Maven Version policy**. Even if Nexus hosted `maven-releases` enforces `Release` and `Disable redeploy`, telling Gradle which version kind each endpoint serves avoids wasted requests in multi-repo configurations.

### 7.1. Combining with Group Filters

~~~groovy
repositories {
    maven {
        name = 'nexusInternalReleases'
        url = uri('https://nexus.example.internal/repository/maven-releases/')
        content {
            includeGroup 'com.example.platform'
        }
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        name = 'nexusInternalSnapshots'
        url = uri('https://nexus.example.internal/repository/maven-snapshots/')
        content {
            includeGroup 'com.example.platform'
        }
        mavenContent {
            snapshotsOnly()
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}
~~~

This applies when **the internal team uses exact groupId `com.example.platform`**. If sub-groups exist, widen the filter deliberately; if any additional repositories are declared outside this snippet, audit them too.

**Limitation:** `releasesOnly()` and `snapshotsOnly()` inspect **Maven metadata version classification**, not Git release branch rules. For example, `2.4.0-rc1` lacks the `-SNAPSHOT` suffix and is treated as a release under standard Maven rules even if your organization calls it a prerelease. Organizations banning prereleases must enforce version checks in CI/publishing.

### 7.2. Why Not Split Repositories Per Environment by Default?

When a build is validated on staging and deployed to production, you normally promote **the exact same immutable release artifact**. Splitting release hosted repos into `dev/staging/prod` solely to mirror environment names encourages copy/rebuild steps that risk byte drift. Separate repositories only when trust levels, permissions, lifecycles, upstreams, or governance boundaries genuinely require it.

## 8. Moving Rules into `settings.gradle` for Project-Wide Control

Multi-module projects should declare repositories **centrally** in Gradle settings instead of letting every module pick its own sources, using Gradle versions supporting `dependencyResolutionManagement` and `RepositoriesMode`.

### 8.1. Groovy DSL: `settings.gradle`

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'payments-service'

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'nexusInternal'
                    url = uri('https://nexus.example.internal/repository/maven-internal/')
                }
            }
            filter {
                includeGroup 'com.example.platform'
            }
        }

        maven {
            name = 'nexusExternal'
            url = uri('https://nexus.example.internal/repository/maven-external/')
        }
    }
}
~~~

When `FAIL_ON_PROJECT_REPOS` is active, Gradle forbids subprojects from adding repositories in `build.gradle`. This enforces infrastructure policies consistently across multi-project builds. For projects with plugins that dynamically inject repositories or custom init scripts, assess impact before enabling strict mode.

### 8.2. Kotlin DSL: `settings.gradle.kts`

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "payments-service"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroup("com.example.platform")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

Module `build.gradle.kts` files only need:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

To cover `com.example.platform.api` and sub-groups, replace `includeGroup("com.example.platform")` with a verified regex filter or explicit `includeGroup` entries.

### 8.3. When FAIL_ON_PROJECT_REPOS Cannot Be Enabled Immediately

Legacy projects often have `repositories { mavenCentral() }`, `mavenLocal()`, or plugins injecting repositories across modules. If turning on `FAIL_ON_PROJECT_REPOS` breaks configuration, inventory each declaration, standardize it, and migrate in waves. `PREFER_SETTINGS` can serve transitional targets, provided you understand its enforcement level and inspect logs: preferring settings repositories does not replace reviewing build logic or plugin sources.

**End goal:** dependency source configuration becomes a centrally governed contract inspectable in code review and CI, preventing a developer's local setup from silently pulling packages from an unapproved source.

## 9. Plugin Resolution, Buildscript, and Publishing Are Separate Scopes

A common mistake is writing filters for project dependencies and assuming **all** Gradle downloads are now constrained.

| Scope | Configuration Location | Contents |
| --- | --- | --- |
| **Project dependencies** | `dependencyResolutionManagement.repositories` or project `repositories` | Application JARs, POMs, and module dependencies |
| **Plugin DSL** | `pluginManagement.repositories` in settings | Plugin markers and implementation artifacts for `plugins { ... }` |
| **Legacy buildscript classpath** | `buildscript.repositories` | Dependencies of legacy buildscripts/plugins |
| **Publishing** | `publishing.repositories` with `maven-publish` | **Upload** destination, typically Nexus hosted |
| **Included builds / init scripts** | Settings of each included build or init script | Can introduce additional resolution paths depending on build structure |

A filter in `dependencyResolutionManagement` does not automatically govern the Plugin Portal or `buildscript` repositories. If company policy requires **every download path to traverse Nexus**, audit those scopes separately, define boundaries, and verify live requests.

### 9.1. Intentional `pluginManagement` Example

In `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusPluginMirror"
            url = uri("https://nexus.example.internal/repository/maven-gradle-plugins/")
        }
    }
}
~~~

`maven-gradle-plugins` is an **illustrative Maven group/proxy created by the organization** to serve plugin markers and implementation dependencies; it is not built into every Nexus install. Verify a real plugin resolves through it before removing Gradle Plugin Portal.

When applying `content` filters to a plugin repository, remember **the plugin marker's group may differ from the implementation artifact's group**. Overly narrow filters cause plugin-not-found errors even when the plugin JAR sits in Nexus.

### 9.2. Filters Do Not Replace Publish Policies

When an internal library publishes to `maven-releases`, CI uses a separate publishing block:

~~~kotlin
plugins {
    `maven-publish`
}

publishing {
    repositories {
        maven {
            name = "nexusReleasePublish"
            url = uri("https://nexus.example.internal/repository/maven-releases/")
        }
    }
}
~~~

This snippet **illustrates only the target URL**; working publishing also requires `publications`, secure credentials, and write privileges. `content` filters on resolution repositories do not redirect `publish`. Nexus hosted releases should block version overwrites, while snapshots follow a distinct lifecycle.

## 10. Credentials, RBAC, and Security Conditions

Filters route requests on the Gradle client, while **Nexus RBAC** decides who may read or write on the server.

When internal and external Nexus groups require authentication, Kotlin DSL example:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            name = "nexusInternal"
            url = uri("https://nexus.example.internal/repository/maven-internal/")
            content {
                includeGroup("com.example.platform")
            }
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}
~~~

Notes:

- `NEXUS_READ_USER` and `NEXUS_READ_PASSWORD` come from the CI secret manager or protected developer setup.
- Never store real tokens/passwords in Git, example snippets, pipeline logs, or debug output.
- If internal and external endpoints need distinct permissions, use **two separate identities/privileges** and document which secret maps to which endpoint.
- Consumers only need read access; publishing pipelines need write access solely on the right hosted repository, never a shared admin account.
- On HTTP `401`/`403`, inspect authentication/authorization rather than **removing filters** to fall back elsewhere.

A filter works with a Nexus URL only if that repository accepts legitimate requests. If a Nexus group includes members that should stay private or a misconfigured upstream, fix **group/proxy/RBAC in Nexus** rather than patching filters in a single Gradle project.

### 10.1. Dependency Confusion Scenario

Suppose an internal package exists:

~~~text
com.example.platform:payment-client:2.4.0
~~~

and an untrusted upstream answers for the same coordinates. Gradle's exclusive filter ensures Gradle queries only the **Nexus internal endpoint**. However, if `maven-internal` accidentally includes that upstream proxy as a member, client-side rules can still return the untrusted package. Always verify **group members exclude external sources** whenever enforcing a trust boundary.

Additional safeguards: namespace/publisher governance, immutable releases, dependency locking, hash/signature/SBOM checks as needed, least privilege, and monitoring repository configuration changes. Never claim a single regex secures an entire software supply chain.

## 11. Tests That Prove Content Filtering Works

### 11.1. Before Running Gradle

Prepare a lab Nexus accessible from your runner:

~~~text
maven-internal (group):
  - maven-releases (hosted)
  - maven-snapshots (hosted, if needed)

maven-external (group):
  - maven-central-proxy (proxy)
~~~

You need an **existing** internal package such as `com.example.platform:payment-client:2.4.0` and an external dependency like `org.apache.commons:commons-lang3:3.14.0`. If the internal module name is a placeholder never published, substitute a real module in your lab; otherwise tests fail because the package is absent, not because the filter is wrong.

Confirm the runner has HTTPS connectivity, trusted certificates, policy-compliant read privileges, and an appropriate Gradle Wrapper.

### 11.2. Run Dependency Reports

With the Java plugin:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

On Windows, use `gradlew.bat`. `dependencyInsight` shows the **selected module/version and resolution reason** in the dependency graph; it **does not necessarily prove which HTTP URL was queried**, especially when Gradle hits its local cache.

### 11.3. Observe Live Requests

In a test environment with an appropriate client cache state, run:

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
~~~

`--info` helps diagnose, though it is not guaranteed to log every URL across all Gradle versions. Cross-reference **Nexus access logs or reverse proxy logs** at the exact timestamp. Confirm:

| Module | Repository That Must Be Queried | Repository That Must Not Be Queried |
| --- | --- | --- |
| `com.example.platform:payment-client` | `maven-internal` | `maven-external` |
| `org.apache.commons:commons-lang3` | `maven-external` | `maven-internal` when include filter covers internal only |

If the Gradle cache already holds valid artifacts, zero new HTTP requests occur. Do not assume a filter failed just because Nexus logs are quiet; verify whether the **client cache** served the response.

### 11.4. Negative Test Proving "Strict Source Routing"

A controlled lab test:

1. Pick or create an internal module coordinate that does not exist in `maven-internal`.
2. Confirm Gradle applies the exclusive rule to that module's group.
3. Run resolution and verify it fails with **not found** on the internal source.
4. Inspect logs to confirm **zero queries for that module** went to `maven-external`.
5. Never add `mavenCentral()` just to make the negative test pass.

This provides stronger evidence than a single green build: routing rules must **block unintended fallbacks**.

### 11.5. Testing Regexes and Sub-Groups

Build a test table of expected coordinates:

| Input Group | Expected Outcome |
| --- | --- |
| `com.example.platform` | Internal |
| `com.example.platform.auth` | Internal when regex covers sub-groups |
| `com.example.platformish` | Not treated as internal |
| `org.apache.commons` | External |
| `com.example.partner` | Routed per partner rules, never defaulted to internal |

Dots must be escaped accurately in regexes. Whenever a new group is introduced, update the **policy and test matrix** before editing `includeGroupByRegex` or group lists.

## 12. Caching and Metadata: Common Causes of Misleading Tests

Gradle keeps a **client dependency cache**; Nexus proxies keep an **upstream server cache**. They operate independently.

~~~text
Gradle cache hit:
  Gradle uses cached artifacts, may not contact Nexus

Gradle cache miss + Nexus proxy hit:
  Gradle → Nexus maven-external → proxy cache → Gradle

Gradle cache miss + Nexus proxy miss:
  Gradle → Nexus maven-external → upstream → cache → Gradle
~~~

Three consequences follow:

- After changing filter rules, if Gradle reuses cached modules, a single passing build does not prove routing changed.
- `--refresh-dependencies` tells Gradle to re-verify metadata/artifacts against caches, **without guaranteeing every JAR re-downloads**.
- If Nexus proxy cached bad metadata or upstream is failing, client-side refreshes will not fix the server-side issue.

You may run:

~~~bash
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

in test environments when needed. Never wipe production Gradle caches or Nexus blob stores just to "reset" a test; use a clean runner or controlled test versions/artifacts.

### 12.1. Snapshots and Dynamic Versions

A `1.5.0-SNAPSHOT` dependency can change over time according to metadata and cache policies; dynamic versions like `1.+` can also resolve to newer releases over time. **Content filters select repositories**, they **do not pin versions** or guarantee immutable bytes.

For reproducible builds, pin explicit versions, adopt Gradle dependency locking/verification, and enforce immutable releases in Nexus. For snapshots, define retention policies and record CI runs/timestamped snapshots to track which build was tested.

## 13. Common Errors and Root-Cause Isolation

| Symptom | Priority Hypothesis | Diagnostic Steps |
| --- | --- | --- |
| Internal module not found | Include filter missing group/sub-group, or artifact missing in internal repo | Check coordinates, regex, Browse Nexus, and request logs |
| External module queried against internal | Overly broad filter or unfiltered extra repository | Check repository list and content rules |
| Internal module fetched from external | One-sided include filter only, or another repo/buildscript config | Use `exclusiveContent`, audit settings/plugins/buildscripts |
| Only sub-group `com.example.platform.api` fails | `includeGroup` matches exact group only | Update to approved `includeGroupByRegex` scope |
| Gradle reports 401 | Missing/wrong credentials or auth config | Check secrets, URL, Nexus auth realm |
| Gradle reports 403 | Missing read privilege | Check roles and group/member permissions |
| Gradle reports 404 | Artifact missing in permitted source or wrong URL | Check coordinates/version, hosted/proxy/group, and filters |
| Plugin fails while project dependencies succeed | Plugin resolution uses separate repositories | Inspect `pluginManagement.repositories` and plugin markers |
| Enabling `FAIL_ON_PROJECT_REPOS` breaks build | Module/plugin still adds project repositories | Standardize module/build-logic repositories |
| Passes on dev machine A, fails on CI runner | Different local cache, init scripts, credentials, or settings | Compare effective configs and test on a representative runner |
| Fails only on SNAPSHOTs | Repository/version filter, metadata cache, or hosted policy | Check `snapshotsOnly()`, metadata, and version |
| Build slows down after adding repos | Excessive queries, repo order, proxy misses, or latency | Count requests, measure TTFB, verify target routing |
| Same coordinates, different checksums | Source collision, redeploy, or mismatched source/cache | Halt release, inspect contents and provenance |

Never diagnose solely from an HTTP status code. A `404` after enabling an exclusive filter may mean **Gradle followed policy accurately yet the package has not been published internally**. In that case, publish the artifact through the proper pipeline rather than relaxing the filter.

### 13.1. Concrete Investigation Example

**Symptom:** `com.example.platform.auth:token-client:1.2.0` exists in `maven-internal`, yet Gradle cannot resolve it.

Follow this order:

1. Confirm the exact groupId is `com.example.platform.auth`, not `com.example.platform`.
2. Check whether the content filter uses `includeGroup("com.example.platform")` instead of a regex covering sub-groups.
3. Inspect Gradle settings and project build scripts so no other filter excludes it.
4. Confirm the Nexus internal group includes the hosted repo holding `token-client:1.2.0`.
5. Test with a read-only account from a runner and correlate 401/403/404 logs.
6. Update the filter intentionally, re-run resolution, and confirm zero requests hit external.

Switching `includeGroup` to a regex will not fix the build if the Nexus group lacks the module or CI lacks read privileges.

## 14. Integrating Content Filtering into Nexus Operations and CI/CD

Gradle filters should be treated as part of a **repository usage contract** alongside repository names, URLs, owners, and permissions.

### 14.1. What Should a Repository Catalog Record?

| Field | Example | Purpose |
| --- | --- | --- |
| Source role | Internal / External / Partner | Clarifies trust boundary |
| Nexus endpoint | `/repository/maven-internal/` | Exact URL Gradle must target |
| Format / type | `maven2/group` | Prevents pointing to npm/Docker by mistake |
| Allowed group/module | `com.example.platform` and approved sub-groups | Content filter policy |
| Group members | Hosted releases/snapshots | Documents actual Nexus backing sources |
| Upstream | Maven Central or partner registry | Governs proxy configuration |
| Producer owner | Platform Libraries | Responsible for package contents |
| Repository/operator owner | Platform Infrastructure | Configuration, RBAC, monitoring |
| Consumer permissions | CI/developer read role | Avoids excessive upload rights |
| Retention | Long-term releases, lifecycle-scoped snapshots | Prevents 404s from premature cleanup |
| Review / expiry | Review date and owner | Catches stale sources or outdated filters |

### 14.2. Rule Change Workflow

1. **Identify the need:** does the new group/module belong to internal, external, or partner sources?
2. **Approve ownership:** who publishes, who consumes, who governs policy, and which teams get read rights?
3. **Verify Nexus:** hosted/proxy/group format, members, upstream, and privileges.
4. **Update Gradle settings with review:** add appropriate group/module filters or exclusive rules.
5. **Positive test:** modules download cleanly from the intended source.
6. **Negative test:** internal modules never generate queries to external.
7. **Observe performance:** request counts, cache hit/miss ratios, errors, p95 resolution latency.
8. **Roll out via CI templates:** apply uniformly across teams and update the catalog.

Avoid using **one giant company-wide regex** if some namespaces belong to vendors or partner teams. Well-scoped filters accelerate troubleshooting and incident response.

### 14.3. Additional Defense-in-Depth Layers

- **Nexus hosted releases**: enforce version immutability and least-privilege CI publisher roles.
- **Nexus groups**: include only members matching the intended trust boundary.
- **Proxies**: point only to approved upstreams, monitor failures and cache health.
- **Gradle clients**: use the Gradle Wrapper and standardized settings; forbid ad-hoc repositories.
- **Provenance/integrity**: dependency locking/verification, checksums/signatures where applicable, test records, and build provenance.
- **Backup/restore**: recover metadata, blob stores, and read paths reliably without losing build-critical artifacts.
- **Logging**: log exact URLs/sources queried while keeping credentials out of logs.

Gradle content filtering provides **a source-routing control layer**; it does not replace Nexus security policies, retention rules, or backups.

## 15. Lab: Separating Internal and Public Package Sources

### 15.1. Context

Lab Nexus contains:

~~~text
maven-releases (hosted)
maven-snapshots (hosted)
maven-central-proxy (proxy)
maven-internal (group: releases + snapshots)
maven-external (group: central-proxy)
~~~

The Platform team published `com.example.platform:payment-client:2.4.0`. The Gradle project also depends on `org.apache.commons:commons-lang3:3.14.0`. The team wants every dependency routed **strictly to its intended source**, enforced consistently across all Java modules in the project.

### 15.2. Requirements

1. Configure `dependencyResolutionManagement` in `settings.gradle` or `settings.gradle.kts`.
2. Use `exclusiveContent` so `com.example.platform` resolves only from `maven-internal`.
3. Set `maven-external` for all other dependencies without adding `mavenCentral()` directly.
4. Adjust the policy to also cover `com.example.platform.auth` without accidentally matching `com.example.platformish`.
5. If pointing directly to separate release/snapshot hosted repos, demonstrate `mavenContent { releasesOnly()/snapshotsOnly() }` routing versions properly.
6. Run dependency reports and inspect Nexus/reverse proxy access logs to verify actual read paths.
7. Test an unpublished internal module: the build must fail against internal rather than falling back to external.
8. Explain why a build with a warm Gradle cache may generate zero requests to Nexus.
9. Describe the differences between project dependencies, plugin resolution, and publishing endpoints.
10. Write a concise policy record listing URLs, group patterns, owners, permissions, and the rule-change workflow.

### 15.3. Reference Solution in Kotlin DSL

In `settings.gradle.kts`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "nexus-filter-lab"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroupByRegex("""com\.example\.platform(\..*)?""")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

In `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

This is an **illustrative configuration**; running it requires the internal artifact to exist, a compatible Gradle version, read credentials if required, trusted TLS certificates, and a valid Java project layout.

### 15.4. Acceptance Evidence Matrix

| Check | Expected | Evidence |
| --- | --- | --- |
| Gradle settings load | No DSL configuration errors | Gradle Wrapper task run |
| Internal group | `payment-client` resolves via `maven-internal` | Nexus/access logs and dependency report |
| External group | `commons-lang3` resolves via `maven-external` | Nexus/access logs |
| Internal sub-group | `com.example.platform.auth` routes to internal | Valid test module or request logs |
| Negative group pattern | `com.example.platformish` not treated as internal | Filter behavior on test module |
| Exclusive fallback | Missing internal module not queried externally | Negative test and logs |
| Centralized repositories | Zero ad-hoc repos in `build.gradle` | `FAIL_ON_PROJECT_REPOS` and config review |
| Read credentials | Consumers hold no publish privileges | Roles/privileges and testing |
| Plugin source | Plugin resolution verified independently | `pluginManagement` and logs |
| Gradle/Nexus cache | Reasons why requests appear or don't are documented | Test environment and timestamps |
| Reproducibility | Versions pinned/locked per policy | Dependency graph, lock/verification data |

### 15.5. Self-Assessment Questions

1. Does `includeGroup("com.example.platform")` automatically match `com.example.platform.auth`?
2. What is the core difference between `content` and `exclusiveContent`?
3. If an unfiltered `mavenCentral()` is added, does `includeGroup` on internal alone stop internal packages from being queried externally?
4. Why should Nexus `maven-internal` include only trusted sources when backed by an exclusive rule?
5. When is `includeModule` preferable to `includeGroup`?
6. How does `mavenContent.releasesOnly()` differ from `content.includeGroup()`?
7. Why does `dependencyResolutionManagement` not replace `pluginManagement`?
8. When an internal module returns 404 from an exclusive source, should you remove the filter to try public repos?
9. Why does a green build with a warm Gradle cache fail to prove routing works?
10. Beyond Gradle client filters, which Nexus configurations govern dependency security and reliability?

**Completion criteria:** learners can write Gradle configs routing internal and external Maven modules through the right Nexus sources, distinguish standard filters from exclusive rules, verify both positive and negative fallback cases, and apply the model to CI/CD and shared repository operations.
