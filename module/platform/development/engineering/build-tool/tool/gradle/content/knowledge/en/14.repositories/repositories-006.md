# Filtering Repository Content with `content` Filters and `exclusiveContent` in Gradle

## 1. Problem to Solve

A JVM application may use public libraries from Maven Central, internal libraries from a corporate Maven repository, snapshots from a staging repository, and Gradle plugins from the Plugin Portal. Simply writing multiple `maven { url = ... }` lines grants Gradle permission to look up **many dependency coordinates across many repositories** according to resolution rules. This leads to three problems:

- **Performance:** querying repositories that definitely do not contain the target module.
- **Reliability:** repositories A and B hold the same `group:name:version` with differing metadata/artifacts, or a trusted repository is temporarily unavailable.
- **Supply-chain security:** internal library names get sent to public repositories; if a package with the same name is published in an untrusted place, selecting the wrong source becomes dependency confusion.

Gradle provides two key mechanisms:

1. `content { ... }`: filters **which coordinates an individual repository is allowed to supply**. You must configure filters on all relevant repositories yourself.
2. `exclusiveContent { forRepository { ... }; filter { ... } }`: asserts that **coordinates matching the filter may only be searched in the designated repository**, and other repositories are automatically excluded from supplying them.

**Core message:** `content` is a local constraint on each individual repository; `exclusiveContent` is an exclusive binding between **module coordinates** and **one or a group of repositories**. Both mechanisms affect **where Gradle is allowed to search for dependencies**; they do not verify artifact signatures, replace HTTPS/credentials, or dictate where to publish.

After this lesson, you will:
- Write `includeGroup`, `excludeGroup`, `includeModule`, `includeGroupByRegex`, and related variants.
- Distinguish exact groups from groups with subgroups.
- Predict which repository gets queried when multiple filters and repository orders interact.
- Write `exclusiveContent` configurations in proper Groovy DSL.
- Choose between declaring in `build.gradle` versus `settings.gradle`, keeping project dependencies separate from plugin resolution.
- Understand repository stickiness, transitive dependencies, and snapshot/release repository filtering.
- Design verifiable offline/online examples, diagnose missing-module errors, and understand security boundaries.

**Environment:** Gradle **Groovy DSL** (`build.gradle` and `settings.gradle`). Illustrative Java examples use Java 17+. On Linux/macOS run `./gradlew`; on Windows PowerShell use `.\gradlew.bat`. The `includeGroupAndSubgroups` API requires a Gradle version supporting this feature (introduced in Gradle 8.1); on older versions use exact includes or appropriate regexes.

## 2. Repository Resolution Differs from Dependency Declaration

A typical Maven dependency has the form:

~~~text
group : name : version
org.apache.commons : commons-lang3 : 3.17.0
com.acme.platform : auth-client : 1.4.0
~~~

When you declare:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

you only state **which module is needed**. Repositories determine **where Gradle can search for that module**. For example:

~~~groovy
repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.company.example/maven/releases')
    }
}
~~~

With multiple repositories configured, declaration order matters: Gradle looks up metadata/modules across permitted repositories and, once a source is determined for a module, typically tries to download that module's artifacts from **the same chosen source** (repository stickiness). Do not assume Gradle will unconditionally fetch a JAR from repo B just because repo A has metadata without the artifact.

**The `repo.company.example` URL above is a formal placeholder**; without replacing it with a real repository, the build cannot download internal dependencies. The runnable lab in Section 7 uses Maven Central and a public module.

### 2.1. Filters Act on *Coordinates*, Not on Files Being Downloaded

| Question | Responsible Component |
| --- | --- |
| Which module is requested? | `dependencies { ... }`, constraints, platforms, plugins |
| Which repo is allowed to hold the module? | `repositories { ... content { ... } }` and `exclusiveContent` |
| Which version is selected? | Dependency resolution, constraints, conflict resolution, locking, etc. |
| Is the artifact from a trusted source/clean content? | Repository trust, HTTPS, dependency verification, checksums/signatures when configured |
| Where are artifacts published to? | `publishing { repositories { ... } }`, separate from dependency resolution filters |

Do not think of `includeGroup` as a mechanism to **copy/upload** artifacts to a repository. It only guides **dependency reading/lookup**.

## 3. `content { }`: Allowing and Denying on Each Repository

Repository content filtering uses a `content` block inside a repository definition:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven/releases')
        content {
            includeGroup 'com.acme.platform'
        }
    }
    mavenCentral {
        content {
            excludeGroup 'com.acme.platform'
        }
    }
}
~~~

Interpretation:
- The internal repository is **only** queried for the `com.acme.platform` group.
- Maven Central is queried for all groups **except** `com.acme.platform`.
- The exclude rule on Maven Central is a **separate** decision you declare; it does not arise automatically from `includeGroup` on the internal repository.
- Thus, you can protect internal groups from being sent to Maven Central **if you declare complete filters across all other repositories**. However, manual maintenance becomes error-prone as the number of repositories grows.

### 3.1. Include/Exclude Semantics

By default, a repository without a content filter accepts any coordinates it can support:

1. If **only includes** are present, the repo is allowed to provide only what matches an include; everything else is implicitly excluded.
2. If **only excludes** are present, the repo can provide anything except what is excluded.
3. If **both includes and excludes** are present, a module must **match at least one include** and **not match any exclude**.

Example:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven')
        content {
            includeGroupByRegex 'com\\.acme\\..*'
            excludeModule 'com.acme.legacy', 'old-api'
        }
    }
}
~~~

The repo is allowed to serve groups matching `com\.acme\..*`, except module `com.acme.legacy:old-api` is excluded. Filtering operates on **dependency group/module**, not JAR filenames. Note that Groovy regex strings must be escaped properly: in single-quoted Groovy source, `'com\\.acme\\..*'` passes the required backslashes to the regex engine.

**Do not infer** that a repository with `includeGroup 'com.acme.platform'` will automatically be queried when Gradle resolves `com.acme.platform.auth:client`. `includeGroup` matches the **exact** group name; use `includeGroupAndSubgroups` (on supported Gradle versions) or a tested regex if multiple subgroups are needed.

### 3.2. Common Filtering APIs

| Groovy DSL API | Meaning | Example |
| --- | --- | --- |
| `includeGroup 'g'` | Specifies **one exact group** | `includeGroup 'org.apache.commons'` |
| `excludeGroup 'g'` | Excludes one exact group | `excludeGroup 'com.acme.internal'` |
| `includeGroupByRegex 'regex'` | Includes groups matching a regular expression | `includeGroupByRegex 'com\\.acme\\..*'` |
| `excludeGroupByRegex 'regex'` | Excludes groups by regex | `excludeGroupByRegex 'com\\.acme.*'` |
| `includeGroupAndSubgroups 'g'` | Includes the group and groups prefixed by `g.` | `includeGroupAndSubgroups 'com.acme'` |
| `excludeGroupAndSubgroups 'g'` | Excludes the group and its subgroups | `excludeGroupAndSubgroups 'com.acme'` |
| `includeModule 'g', 'name'` | Specifies a `group:name` module | `includeModule 'org.slf4j', 'slf4j-api'` |
| `excludeModule 'g', 'name'` | Excludes a specific `group:name` module | `excludeModule 'com.acme', 'legacy'` |

Gradle also supports finer-grained filters (version, configuration, attributes) on the `RepositoryContentDescriptor` API. Avoid inventing custom metadata filtering outside the API contract or writing overly broad regexes when coordinates can be listed explicitly.

**Regarding subgroups:** `includeGroupAndSubgroups 'com.acme'` matches `com.acme` and `com.acme.foo`, while not matching `com.acmefoo`. When supporting older Gradle versions lacking this method, a semantically equivalent regex is typically `com\\.acme(\\..*)?`; verify regex/Groovy escaping and your running Gradle version separately.

### 3.3. Filtering by Module Instead of Whole Group

Suppose group `org.acme` hosts mostly public libraries, except `org.acme:billing-core` must come from an internal repository:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven')
        content {
            includeModule 'org.acme', 'billing-core'
        }
    }
    mavenCentral()
}
~~~

This snippet is **not sufficient to guarantee exclusivity** because Maven Central has not excluded that module. To strictly restrict the source for one module, use `exclusiveContent` as shown in Section 4.

### 3.4. Version Filtering Can Be Useful, but Understand Its Semantics

Gradle supports granular version filtering on repository content descriptors, including version or version pattern methods depending on API and version support. Do not confuse **repository filtering by version** with **version selection** or dependency constraints. If an organization separates releases and snapshots into two Maven repositories, prefer the dedicated `mavenContent` API (`releasesOnly`, `snapshotsOnly`) rather than writing regexes for every `-SNAPSHOT` string.

## 4. `exclusiveContent { }`: Binding an Exclusive Source

This is the key difference between the two tools.

### 4.1. Why Are Ordinary Content Filters Not Enough?

Example:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven')
        content {
            includeGroup 'com.acme.internal'
        }
    }
    mavenCentral()
}
~~~

The internal repo is permitted to serve `com.acme.internal`, **but Maven Central is not forbidden** from searching that group. If you must guarantee `com.acme.internal:secret-api` is looked up only from the internal source, you must exclude the group on every other repository; adding a new repository later could break the rule.

`exclusiveContent` expresses the policy in **one place**: that group may only be searched in the designated repository; Gradle automatically sets up corresponding exclusions on all other repositories.

### 4.2. Recommended Groovy DSL Syntax

~~~groovy
repositories {
    mavenCentral()

    exclusiveContent {
        forRepository {
            maven {
                name = 'companyInternal'
                url = uri('https://repo.company.example/maven')
            }
        }
        filter {
            includeGroupAndSubgroups 'com.acme'
        }
    }
}
~~~

Exact explanation:
- `forRepository { maven { ... } }` declares the exclusive repository (or repository factory) for the specified coordinates.
- `filter { includeGroupAndSubgroups 'com.acme' }` states that `com.acme` and all `com.acme.*` subgroups are searched **only** in that repository.
- Maven Central placed first above **will still not be queried** for coordinates matching `com.acme`, because `exclusiveContent` overrides repository order.
- The internal repository **is not** queried for modules outside that exclusive set, unless you configure another appropriate structure.
- If a module `com.acme.foo:bar:1.0` **does not exist** in the permitted repository, Gradle **does not fall back** to Maven Central to search for it. That is the intended behavior of an exclusive policy, not a bug to "fix" by removing the filter.

The URL above is hypothetical, meant for **systems with a real repository**. Do not run this snippet verbatim expecting successful access to `repo.company.example`.

### 4.3. API Rules Inside `exclusiveContent`

- `exclusiveContent`'s `filter` accepts only **inclusive filters** such as `includeGroup`, `includeGroupAndSubgroups`, `includeModule`, and their regex counterparts. Do not put `excludeGroup` inside `exclusiveContent`'s `filter`.
- `forRepository` is for a single repository; the API also provides `forRepositories` when multiple trusted repositories are permitted to hold the coordinate set.
- **Exclusive does not mean only one repository for the entire build.** A set of modules marked exclusive can have one or more designated repositories; modules outside that set are still served by other eligible repositories.
- **Do not treat exclusion as artifact metadata.** It is a resolution policy of the running build.

### 4.4. Exclusivity for a Single Module

If only `com.acme:license-client` must route through an internal repository:

~~~groovy
repositories {
    mavenCentral()
    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://repo.company.example/maven/licenses')
            }
        }
        filter {
            includeModule 'com.acme', 'license-client'
        }
    }
}
~~~

In that case, other modules in `com.acme` **do not automatically become exclusive**. If the goal is to protect an entire internal package family, filter by group/subgroups instead of a single module.

### 4.5. Multiple Permitted Repositories for One Module Set

When an organization **genuinely has two repositories** treated together as the exclusive source, you can assign repository objects and pass them to `forRepositories`:

~~~groovy
repositories {
    def internalReleaseRepo = maven {
        name = 'internalReleases'
        url = uri('https://repo.company.example/maven/releases')
    }
    def internalSnapshotRepo = maven {
        name = 'internalSnapshots'
        url = uri('https://repo.company.example/maven/snapshots')
    }

    exclusiveContent {
        forRepositories internalReleaseRepo, internalSnapshotRepo
        filter {
            includeGroupAndSubgroups 'com.acme'
        }
    }

    mavenCentral()
}
~~~

Meaning: modules in the internal group are searched only in those **two** designated repositories, never on Maven Central. Within the two-repository set, order and per-repo availability still matter. **This is a reference configuration example** requiring real URLs/credentials; if release/snapshot separation is desired, add `mavenContent` as shown in Section 6.

## 5. Comparing `content` and `exclusiveContent`

| Scenario | `content {}` | `exclusiveContent {}` |
| --- | --- | --- |
| Restrict repo A to only be queried for an internal group | Yes | Yes |
| Automatically exclude that group from all other repositories | **No** | **Yes** |
| Allow fallback to repo B if B also accepts the group | Possible, per filters and resolution | **No**, if B is not among the designated exclusive repositories |
| Manage separate include/exclude sets per repository | Yes | `filter` holds only includes; exclusion from other repos is implicit |
| Reduce unnecessary queries | Yes | Yes |
| Reduce internal coordinate leakage to public repos | Only if exclusions are configured on every repo | Expresses this policy directly |
| Good for a repo holding only artifacts of a small group | Yes | Yes, especially if those artifacts must come solely from that repo |
| Suitable when a dependency may live in multiple sources depending on availability | Possible | No, unless every allowed source is listed in the exclusive set |
| Behavior when exclusive repo lacks the module | Other repos are not barred if filters allow | Not searched in repos outside exclusive set; resolution fails if absent from exclusive set |

**Decision guide:** Use `content` to describe the scope of an individual repository. Use `exclusiveContent` when the real requirement is "coordinates X must strictly resolve only from repository set Y". For internal libraries facing dependency confusion risks, prefer an exclusive policy on trusted sources.

## 6. Transitive Dependencies: Filters Do Not Propagate "Parent Drags Child"

A module can depend on several other modules:

~~~text
com.acme:internal-service:1.0
  ├── com.acme:internal-model:1.0
  ├── org.slf4j:slf4j-api:2.x
  └── org.apache.commons:commons-lang3:3.x
~~~

Suppose `com.acme` is restricted to the internal repository via `exclusiveContent`:

- `com.acme:internal-service` and `com.acme:internal-model` are searched **in the internal repository**, not Maven Central.
- `org.slf4j:slf4j-api` and `org.apache.commons:commons-lang3` have **different coordinates**, so they are looked up in repositories permitting them, such as Maven Central.
- **There is no rule** stating "transitive dependencies of an internal module must reside in the same internal repository".
- If the internal repository happens to hold a transitive dependency in another group while the repo only permits `com.acme`, Gradle will **not look up** that dependency there. You must declare appropriate sources for each group or define the exclusive set explicitly.

Model-unsafe example:

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://repo.company.example/maven')
            }
        }
        filter {
            includeGroupAndSubgroups 'com.acme'
        }
    }
    // Missing Maven Central or any repository for SLF4J/Commons!
}
~~~

If the internal module's POM requires `org.slf4j`, dependency resolution can fail even though the main module exists. Do not "fix" this by removing exclusivity for the internal group; **add an appropriate repository** for the other modules:

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://repo.company.example/maven')
            }
        }
        filter {
            includeGroupAndSubgroups 'com.acme'
        }
    }
    mavenCentral()
}
~~~

Depending on corporate policy, an organization may use an **internal mirror** for public dependencies too instead of hitting Maven Central directly. Determine your trust and routing model before writing scripts.

## 7. Runnable Lab: `exclusiveContent` with Maven Central

To verify behavior **without needing a hypothetical private repository**, this exercise uses a real public dependency from Maven Central. We place `mavenLocal()` first in the list, then assign the `org.apache.commons` group **exclusively to Maven Central**. Goal: observe the principle that "exclusive overrides repository order".

### 7.1. Prerequisites and Structure

- A Gradle Wrapper for a Gradle version supporting `exclusiveContent` (the API was introduced in Gradle 6.2; use a modern Wrapper compatible with Java 17).
- JDK 17 for the Java toolchain (or configured toolchain provisioning).
- Network access to download the dependency from Maven Central if not already cached.
- The lesson requires no corporate repository, tokens, or private artifacts.

~~~text
repository-filter-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/main/java/demo/Main.java
~~~

If there is no Wrapper yet, use an installed Gradle to run `gradle wrapper` once, then commit the Wrapper files to VCS.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'repository-filter-lab'
~~~

**`build.gradle` — full file:**

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    // Declared first to highlight that order does not override an exclusive rule.
    // In production, mavenLocal is usually avoided to improve reproducibility.
    mavenLocal()

    exclusiveContent {
        forRepository {
            mavenCentral()
        }
        filter {
            includeGroup 'org.apache.commons'
        }
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

application {
    mainClass = 'demo.Main'
}
~~~

**`src/main/java/demo/Main.java`:**

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String word = StringUtils.capitalize("gradle");
        System.out.println("Xin chào " + word);
    }
}
~~~

The Java snippet is a complete Java 17 program: package matches directory, public class matches filename, importing the library declared in `implementation`. The `commons-lang3:3.17.0` version here is a fixed example version, **not a claim of the latest release**.

### 7.2. Running and Viewing Results

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
./gradlew run --quiet
~~~

**Exact stdout of the Java program (excluding Gradle logs):**

~~~text
Xin chào Gradle
~~~

Why is this exercise meaningful?
1. `mavenLocal()` is declared before `mavenCentral()`.
2. Yet `exclusiveContent` states that the `org.apache.commons` group may only be searched in the repository created by `mavenCentral()` inside `forRepository`.
3. Thus, for `org.apache.commons:commons-lang3:3.17.0`, Gradle is not allowed to query `mavenLocal` for this module group.
4. Modules outside that group can still be handled by other eligible repositories in the configuration. This short example omits them to keep the rule easy to observe.
5. `dependencyInsight` shows the selected version and reason; it **is not** a detailed download source report in all Gradle versions. To verify requests, inspect `--info`/`--debug` logs in a test environment free of credentials.

**Do not use `mavenLocal()` as a production recommendation**: the local repository varies by machine and can break reproducibility. It serves solely as a **control** for the exclusive rule in this lesson.

### 7.3. Switching to Ordinary `content` for Comparison

In a **copy of the lab project**, replace only the `repositories` block with:

~~~groovy
repositories {
    mavenLocal()

    mavenCentral {
        content {
            includeGroup 'org.apache.commons'
        }
    }
}
~~~

In this case, Maven Central serves only `org.apache.commons`; **`mavenLocal` has not excluded** that group at all. Because `mavenLocal` is declared first, a local copy of `commons-lang3` with valid metadata can be considered under repository order rules, and you no longer have the "Maven Central is the sole source" policy. This snippet is **not equivalent** to the original `exclusiveContent` block.

For ordinary content filters to express a similar boundary, you must add an exclusion **on the local repository**:

~~~groovy
repositories {
    mavenLocal {
        content {
            excludeGroup 'org.apache.commons'
        }
    }
    mavenCentral {
        content {
            includeGroup 'org.apache.commons'
        }
    }
}
~~~

Now both repos are filtered manually. However, if a third repository is later added without that exclusion, the policy can break again. `exclusiveContent` expresses the constraint in a way that is harder to overlook.

### 7.4. An Additional Verification Check

Change the project's dependency to a group **not** permitted by `mavenCentral` in the second content-filter setup, such as a module in `com.google.guava`. Gradle will then be able to look it up only in other permitted repositories, or fail if none exist. This is not a module name bug: the **repository filter** determined which sources were queried.

With `exclusiveContent`, if you add a module outside the exclusive group, it is not automatically searched on Maven Central because Maven Central inside the `exclusiveContent` block is dedicated exclusively to that group; to allow other public modules, add an **appropriate repository** to the design (such as another public repository block or internal mirror), rather than deleting the filter just because "the build failed".

## 8. Placing Filters in `settings.gradle`: Centralized Management for Multi-Project Builds

In multi-project builds, if each `app/build.gradle` and `core/build.gradle` declares repositories independently, project A might have the right policy while project B forgets to exclude an internal group.

Gradle allows centralizing repository resolution in **`settings.gradle`**:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()

        exclusiveContent {
            forRepository {
                maven {
                    name = 'internal'
                    url = uri('https://repo.company.example/maven')
                }
            }
            filter {
                includeGroupAndSubgroups 'com.acme'
            }
        }
    }
}

rootProject.name = 'enterprise-build'
include 'core', 'app'
~~~

**This is a template configuration that must be updated with a real internal repository and proper credentials policy**, not a project that can download private artifacts from a hypothetical URL.

Explanation:
- `dependencyResolutionManagement` governs **project dependency repositories** for subprojects.
- `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` rejects attempts by projects to add their own repositories in `build.gradle`; thus centralized policy cannot be arbitrarily overridden.
- Maven Central supplies only modules outside the `com.acme` exclusive set; the internal group is looked up solely in the designated internal repository.
- If a subproject still declares `repositories { mavenCentral() }`, the build can fail because of `repositoriesMode`, not because Maven Central is missing.
- Centralizing repositories facilitates review/auditing, though it does not by itself guarantee artifacts are trusted. Combine with dependency verification, locking, and credential controls per security policy.

### 8.1. Distinguishing Scopes: Where Does `repositories` Live?

| Location | Purpose | Filter Affects |
| --- | --- | --- |
| `build.gradle -> repositories` | Find dependencies of this project | Modules resolved via project configurations |
| `settings.gradle -> dependencyResolutionManagement.repositories` | Project dependency repository policy for the whole build | Project dependency resolution per repositories mode |
| `settings.gradle -> pluginManagement.repositories` | Find Gradle plugins | Plugin marker/implementation modules in plugin resolution |
| `build.gradle -> buildscript.repositories` | Find dependencies for the **buildscript classpath** (legacy style) | Buildscript dependencies, not `implementation`/`testImplementation` |
| `publishing.repositories` | Upload destination for project-produced artifacts | **Publishing destination**, not the dependency download filters above |

You can configure two different repository sets both named `repositories`, but you cannot assume a filter in `dependencyResolutionManagement` filters `pluginManagement` or vice versa.

## 9. `pluginManagement` and Edge Cases with `exclusiveContent`

Plugin resolution is a separate problem because Gradle uses plugin IDs and plugin marker artifacts. A plugin:

~~~groovy
plugins {
    id 'com.acme.gradle.rules' version '1.2.0'
}
~~~

may require a plugin marker module and an implementation module from different groups. If `exclusiveContent` is used in plugin repositories and includes only the implementation group, the plugin marker might not be looked up in the intended source.

**Illustrative** configuration example in `settings.gradle`:

~~~groovy
pluginManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri('https://repo.company.example/gradle-plugins')
                }
            }
            filter {
                includeGroupAndSubgroups 'com.acme.gradle'
            }
        }
        gradlePluginPortal()
    }
}
~~~

Two things to check:
1. Whether the plugin ID, marker coordinates, and implementation artifact group actually fall inside the included set.
2. Whether the plugin implementation has transitive dependencies in other groups that need an eligible repository.

**Important official warning:** If `exclusiveContent` is configured inside `pluginManagement` in `settings.gradle`, Gradle enforces a restriction making adding repositories in a project's `buildscript.repositories` **invalid**, which can fail the build during configuration. Workarounds are managing all relevant repositories in settings, or using **non-exclusive** `content` filtering in `pluginManagement` when legacy buildscript architecture forces adding repositories.

Do not blindly apply `exclusiveContent` in `pluginManagement` on a project using legacy `buildscript` repositories without checking the impact. For project dependencies, centralizing policy via `dependencyResolutionManagement` is generally more straightforward.

## 10. Maven Releases/Snapshots: `mavenContent` Differs from `content`

Maven repositories often separate released and snapshot artifacts.

~~~groovy
repositories {
    maven {
        name = 'releaseRepo'
        url = uri('https://repo.company.example/maven/releases')
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        name = 'snapshotRepo'
        url = uri('https://repo.company.example/maven/snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }
}
~~~

- `releasesOnly()` restricts Gradle to looking only for Maven releases in that repo.
- `snapshotsOnly()` restricts to Maven snapshots.
- `mavenContent` relies on Maven snapshot/release semantics; **`content`** filters group/module/version coordinates and contexts via the API.
- A repository can combine appropriate filtering mechanisms when needed. Do not expect a Maven snapshot filter to automatically enforce "internal groups are exclusive".
- `mavenContent` does not replace `exclusiveContent` if the same internal coordinates could appear in an untrusted repository.

**Pitfall:** A snapshot can have unique timestamped metadata builds. When a module requires high reproducibility, consider fixed versions, dependency locking, and immutable artifact policies; merely separating release/snapshot by repository does not make snapshot contents immutable.

## 11. Security: Mitigates Dependency Confusion, Does Not "Prove Artifacts Safe"

### 11.1. What Filters Actually Help With

Suppose an organization owns the groups:
- `com.acme` — core modules;
- `com.acme.security` — sensitive internal libraries;
- `org.example.public` — public libraries.

Policy:

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://repo.company.example/maven')
            }
        }
        filter {
            includeGroupAndSubgroups 'com.acme'
        }
    }

    mavenCentral()
}
~~~

As a result, `com.acme.*` coordinates are never sent to Maven Central during resolution in this scope. This helps mitigate **name leakage** and **dependency confusion via wrong repository selection**.

### 11.2. What Filters Do Not Guarantee

- A compromised internal repository can still serve malicious artifacts; `exclusiveContent` only restricts where to search, without inspecting artifact cleanliness.
- HTTPS protects transport, not whether every package from that repo is safe.
- If you use `mavenLocal()`, `flatDir`, or other unfiltered repositories in the scope, they can still affect dependencies outside the exclusive set.
- Configuration patterns apply **only within the declared scope**. Plugin dependencies, buildscript dependencies, build-logic included builds, and publishing can have separate repository configs.
- Repository order, version ranges, dynamic versions, changing modules, metadata sources, and caches still affect reproducibility.
- If credentials sit in scripts and get committed or logged, using `exclusiveContent` does not prevent secret leaks.

**Additional actions to take:** use vetted repositories/HTTPS; manage authentication with Providers/Gradle credentials and CI secret stores; apply dependency verification/checksums or signatures where appropriate, plus dependency locking and version constraints; avoid dynamic/SNAPSHOT versions in stable releases; pin the Gradle Wrapper and review repository policy changes.

### 11.3. Never Embed Passwords in Repository DSL

**Do not do:**

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven')
        credentials {
            username = 'service-user'
            password = 'real-password-should-never-be-here'
        }
    }
}
~~~

This snippet **only illustrates an incorrect configuration**; never put real secrets in repositories, VCS, email, or documentation.

A safer approach is reading values from `providers.gradleProperty(...)`/`providers.environmentVariable(...)` or Gradle's credentials API; avoid `println`/`--debug` with secrets. For instance, a configuration named `internalRepo` with Gradle's `PasswordCredentials` can receive properties supplied by users/CI following the credentials API convention. Depending on infrastructure, header-based credentials, tokens, or mirror proxies may also exist; choose official APIs instead of storing credentials directly.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Could not find com.acme:client:1.0` after adding `exclusiveContent` | Module does not exist in the exclusive repo, even if present elsewhere | Verify coordinates/credentials/URL; fix repo data or policy, **do not** fall back to external repos |
| A public dependency fails to resolve after tightening filters | All eligible repos exclude that group | Add a permitted repository for public groups; check transitives |
| `includeGroup 'com.acme'` fails to match `com.acme.feature` | `includeGroup` matches exact groups | Use `includeGroupAndSubgroups` or an accurate regex |
| Maven Central still receives queries for internal group with `content` | Only included in internal repo, not excluded from Central | Exclude in **all** other repos, or switch to `exclusiveContent` |
| Regex filter too broad | Pattern `com.acme.*` can match unintended groups | Use `includeGroupAndSubgroups` or a regex with proper subgroup boundaries |
| Plugin config cannot find marker | `pluginManagement` filter omits plugin marker/implementation groups | Check marker coordinates and transitive dependencies |
| Config fails when adding `buildscript.repositories` | `pluginManagement` uses exclusive content | Centralize repos in settings or use non-exclusive plugin content filtering |
| `repositoriesMode FAIL_ON_PROJECT_REPOS` errors | `build.gradle` still adds repositories | Move repo declarations to settings, remove disallowed local repos |
| Release dependency searched in snapshot repo | Missing appropriate `mavenContent.releasesOnly`/`snapshotsOnly` | Add the proper filter to each Maven repo |
| Exclusive declared, yet artifact download fails | Module metadata exists in chosen repo, but artifact is missing; credential/HTTP error | Check chosen repo, POM/artifact integrity, authentication |
| Same version yields different contents across machines | Different repo order, changing metadata, `mavenLocal`, or mutable artifacts | Centralize repositories, lock versions, use verification and repo trust |
| Dependency resolution uses unexpected repo | Filter placed in wrong scope (plugins vs project deps) | Check `pluginManagement`, `dependencyResolutionManagement`, `buildscript`, and included builds |

### 12.1. Verification Commands

In a project with the Java plugin/application plugin:

~~~bash
./gradlew repositories --help
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew compileJava --info
./gradlew compileJava --refresh-dependencies --info
~~~

**Important note on the first command:** `repositories` is not a standard built-in task in every Gradle project. `./gradlew repositories --help` shown here is **not a required step**; if your build has no `repositories` task, that command will fail. To see where repositories are declared, read `settings.gradle`/`build.gradle` and the build's task/plugin model. In real scripts, rely on `dependencies`, `dependencyInsight`, `--info`, and network logs free of secrets to verify resolution.

Step-by-step diagnosis:
1. Identify the exact **dependency `group:name:version`** (and plugin marker if it is a plugin).
2. Identify the **repository scope**: project dependencies, buildscript, plugin management, or included build.
3. List eligible repositories after **content/exclusive** and **Maven release/snapshot** filters.
4. Verify URL, authentication, and whether the artifact/metadata actually exists in the chosen repository.
5. Check **transitive dependencies**: each module has its own group; it does not inherit the parent's repository automatically.
6. Use `dependencyInsight` to inspect version selection; check `--info` when resolution details are needed. Never post public logs containing tokens, sensitive private URLs, or headers.
7. Use `--refresh-dependencies` only when cached resolution metadata needs refreshing; **it does not bypass** repository filters and will not allow modules outside an exclusive set to be searched elsewhere.

**Never suggest `mavenLocal()` or adding Maven Central "to make the error go away" when the error is a missing internal module in an exclusive repository.** That defeats the protection the filter was built to enforce.

## 13. Exercises with Answers

### Exercise 1 — `include` Does Not Implicitly Exclude

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/maven')
        content {
            includeGroup 'com.acme'
        }
    }
    mavenCentral()
}
~~~

Question: Can `com.acme:auth:1.0` still be searched on Maven Central?

**Answer:** Yes; there is no matching exclusion on Maven Central. Putting `includeGroup` on the internal repo restricts **only the internal repo**. If this group must be exclusive, use `exclusiveContent`.

### Exercise 2 — Are Subgroups Matched?

Does `includeGroup 'com.acme'` include `com.acme.web`?

**Answer:** No. `includeGroup` matches the exact group. On supported Gradle versions, use `includeGroupAndSubgroups 'com.acme'`.

### Exercise 3 — Identifying Fallback

`exclusiveContent` is set for `com.acme` on repo A. Module `com.acme:billing:2.0` is missing from repo A but exists on Maven Central. Does Gradle fall back?

**Answer:** **No.** Other repositories outside the exclusive set are excluded from permitted sources.

### Exercise 4 — Transitive Dependencies

Module `com.acme:client:1.0` is exclusive to the internal repo and declares a transitive dependency `org.slf4j:slf4j-api:2.x`. Must the SLF4J module reside in the same internal repository?

**Answer:** No. Transitive modules are resolved by their **own coordinates**, requiring a suitable repository for `org.slf4j`.

### Exercise 5 — Plugin Markers

You place a filter inside `dependencyResolutionManagement.repositories`, yet Gradle cannot find a plugin ID from `plugins {}`. Why?

**Answer:** Plugin resolution uses the `pluginManagement.repositories`/plugin mechanism scope; filters for project dependencies do not transfer to the plugin scope.

### Exercise 6 — Include/Exclude Interaction

Repo A has `includeGroupByRegex 'com\\.acme\\..*'` and `excludeModule 'com.acme.legacy', 'old-api'`. Will `com.acme.payments:client` and `com.acme.legacy:old-api` be searched in A?

**Answer:** The first module is permitted; the second is excluded because it matches the exclusion even though its group was included.

### Exercise 7 — Why Does the Policy Fail?

`settings.gradle` has `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)`, while `app/build.gradle` still declares `repositories { mavenCentral() }`. What happens?

**Answer:** Gradle rejects adding repositories at the project level per policy. Remove/migrate the repository declaration into settings (or intentionally revise the policy).

### Exercise 8 — Release/Snapshot

Two Maven repositories both host the internal group: one holds releases, one holds snapshots. Is using `includeGroupAndSubgroups` alone enough for Gradle to distinguish snapshots/releases?

**Answer:** No. Also use `mavenContent { releasesOnly() }` and `mavenContent { snapshotsOnly() }` on the respective repositories, and decide which groups belong in each.

### Exercise 9 — The "Domain Filtering Is Enough" Trap

The internal repository uses HTTPS and a company domain. Does `exclusiveContent` guarantee the JAR contents are safe?

**Answer:** No. `exclusiveContent` only restricts **where dependencies are looked up**. You still need trust policies, credentials, artifact verification, and version/metadata management.

### Exercise 10 — Designing a New Configuration

A project has public library `org.apache.commons`, internal library `com.acme.*`, and an internal Gradle plugin. Requirements: internal project deps must never leak to public repos, project repos must be centralized, and plugin markers must resolve properly.

**Guided Answer:** configure `dependencyResolutionManagement.repositories` in settings, use `FAIL_ON_PROJECT_REPOS`, `exclusiveContent` for internal groups and a public repository for remaining modules; configure `pluginManagement.repositories` separately accounting for marker/implementation groups; check compatibility with any legacy buildscript repositories; add verification/locking for critical artifacts. Do not copy one filter verbatim into every scope assuming it will work.

**Completion criteria:** You can express "which repository is allowed to hold this group/module" using both filters and `exclusiveContent`, understand that `include` has no implicit effect on other repositories, predict missing-module and transitive behavior, prove it with a runnable Java 17 project, and never weaken security policies merely to make a build pass.

## 14. Checklist for Real Projects

- [ ] Inventoried all private groups, public groups, plugin marker coordinates, and required transitive groups.
- [ ] Chose `content` when restricting only a single repo, and `exclusiveContent` when a sole source is required.
- [ ] All relevant subgroups are matched (without confusing `includeGroup` with subgroups).
- [ ] No public repository outside the exclusive set is allowed to serve private coordinates.
- [ ] Public transitive modules have a valid repository to resolve from.
- [ ] `pluginManagement`, project repositories, and `buildscript.repositories` are clearly separated.
- [ ] If using `exclusiveContent` in `pluginManagement`, checked restrictions on adding `buildscript` repos.
- [ ] Maven releases/snapshots have proper `mavenContent` filters and are not mistaken for exclusivity guarantees.
- [ ] No hardcoded credentials and no verbose logs exposing secrets.
- [ ] Repository policies are centralized in multi-subproject builds and tested via the dependency graph.
- [ ] Never "fix errors" by adding untrusted repos, loosening filters, or using uncontrolled dynamic versions.
- [ ] Local builds, CI, and included builds are verified per their own scopes/sources.

## 15. Official References

- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): `content`, `exclusiveContent`, `mavenContent`, and Gradle's warnings.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): trust, preventing dependency confusion, including groups/subgroups.
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): repository order and project vs. plugin repositories.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and `RepositoriesMode`.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): recommendations for content/exclusive filtering.
- [Gradle — RepositoryContentDescriptor](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/repositories/RepositoryContentDescriptor.html): include/exclude API and filter conditions.
- [Gradle — ExclusiveContentRepository](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/repositories/ExclusiveContentRepository.html): `forRepository`, `forRepositories`, `filter`.
- [Gradle — Declaring Dependency Versions](https://docs.gradle.org/current/userguide/declaring_dependency_versions.html): version selection, constraints.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency checksums/signatures.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin repositories and marker/implementation modules.
