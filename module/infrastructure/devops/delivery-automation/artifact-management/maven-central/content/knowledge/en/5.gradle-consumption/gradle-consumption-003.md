# Centralizing repositories via `dependencyResolutionManagement` in Gradle

When a JVM project has multiple modules, having each `build.gradle(.kts)` declare `repositories { ... }` independently easily leads to discrepancies: module A fetches libraries from Maven Central, module B prioritizes an internal repository, and a plugin may add yet another repository. As a result, the same `groupId:artifactId:version` (GAV) coordinates can be looked up under different rules, making the build hard to reproduce and hard to audit for provenance.

In Gradle, `dependencyResolutionManagement` in the **settings script** lets you centrally manage repositories used for **project dependency resolution** and configure how Gradle behaves when a project declares repositories on its own. This belongs to the **Consuming with Gradle** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, aimed at consuming and publishing JVM libraries via Maven Central, understanding GAV, POM metadata, artifact provenance, and reliable CI/CD integration.

Goals after this lesson: configure repositories once for an entire multi-project build, understand the three `repositoriesMode` options, distinguish repository scopes, restrict which repositories may provide dependencies, handle credentials safely, and verify the actually resolved dependencies.

## 1. Why manage repositories at the settings level?

A Gradle multi-project build typically has the structure:

~~~text
jvm-application/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
├── app/
│   └── build.gradle.kts
└── core/
    └── build.gradle.kts
~~~

With the older configuration style, each module might contain:

~~~kotlin
// app/build.gradle.kts
repositories {
    mavenCentral()
}
~~~

If `core/build.gradle.kts` forgets to declare `mavenCentral()`, dependency resolution can fail. If one project adds an internal repository ahead of Maven Central, the actual download source may differ from what the build maintainers expect. As the number of modules grows, reviewing every file becomes tedious.

`dependencyResolutionManagement` solves this governance problem by placing a shared policy in `settings.gradle.kts` or `settings.gradle`, which Gradle reads when initializing the build.

Key benefits:

- All projects belonging to the same build use the same repository list for regular dependencies when the policy is applied.
- Engineering teams can clearly specify approved public repositories, mirrors, and internal repositories.
- Precedence rules and artifact group restrictions are visible in one place.
- CI and developer machines can compare configurations more easily; changes to distribution sources can be reviewed in a single file.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` can detect projects or plugins adding repositories outside the managed location.

**Scope limitation:** the policy in a settings script applies to the projects of **that build**. An included build in a composite build has its own settings, so you must not assume it automatically inherits the repository policy from the enclosing build.

## 2. Minimal configuration with Maven Central

### 2.1. Kotlin DSL: `settings.gradle.kts`

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}

rootProject.name = "jvm-application"
include(":app", ":core")
~~~

Meaning of each component:

| Configuration | Purpose |
| --- | --- |
| `pluginManagement.repositories` | Finds plugins requested via the Plugin DSL; this is a separate repository scope |
| `dependencyResolutionManagement.repositories` | Finds project dependencies such as Java/Kotlin libraries from Maven Central |
| `repositoriesMode.set(...)` | Decides how Gradle reacts if a project declares its own repositories |
| `rootProject.name`, `include(...)` | Identifies the root project and registers subprojects in the build |

`mavenCentral()` points to Maven Central over HTTPS according to Gradle's built-in configuration. The snippet above is only the repository configuration; to download a specific dependency, the project still has to declare its coordinates and corresponding configuration.

Example `app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("com.example.app.Main")
}
~~~

This is an **illustrative dependency version**, not a recommendation that `3.14.0` is always the right or latest version. In this example, the dependency will be searched from Maven Central according to the settings configuration, provided the network and repository are working. The project does not need to repeat `repositories { mavenCentral() }`.

If the example is only intended to test resolution and the class `com.example.app.Main` does not exist yet, you can use the `java-library` plugin instead of `application` and omit the `application { ... }` block to avoid requiring a non-existent application entrypoint.

### 2.2. Groovy DSL: `settings.gradle`

Both DSLs express the same intent; choose the format matching your existing project:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'jvm-application'
include 'app', 'core'
~~~

In `app/build.gradle`, a corresponding Groovy dependency declaration is:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

This pattern works with modern Gradle versions that support `dependencyResolutionManagement`. When using a very old Gradle version, verify support in the actual Wrapper version and plan an upgrade rather than copying syntax without testing.

## 3. The three `repositoriesMode` options: choosing governance rules

The `repositoriesMode` property answers the question: **If a project declares repositories on its own, what will Gradle do?**

| Mode | Main behavior | When to consider |
| --- | --- | --- |
| `RepositoriesMode.PREFER_PROJECT` | Project repositories take precedence; if a project declares repositories, the list from settings is not used for that project | Compatibility when migrating a legacy build with many project-level configurations |
| `RepositoriesMode.PREFER_SETTINGS` | Repositories from settings take precedence; repositories added by a project are ignored, usually with a warning | Transition period or keeping the build working before cleaning up all legacy configurations |
| `RepositoriesMode.FAIL_ON_PROJECT_REPOS` | Raises an error when a project or plugin attempts to add project-level repositories | Enforcing a strict centralized policy and catching drift early |

If not set, the default behavior is `PREFER_PROJECT`. Therefore, merely adding `repositories { mavenCentral() }` to settings **is not enough to forbid** a subproject from declaring another repository.

### 3.1. Example when encountering a duplicate declaration

Suppose settings already has:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
~~~

A subproject then declares:

~~~kotlin
repositories {
    mavenLocal()
}
~~~

The build will report an error because the project declared a repository, even though the added repository looks valid. The right fix under this rule is to **remove the `repositories` block from the project**, and declare any genuinely needed repositories in settings after approval. Switching the mode back to `PREFER_PROJECT` just to silence the error can render the centralized policy ineffective.

An error can also appear when a plugin applied to a project adds a repository indirectly. In that case, identify the plugin and why it adds the repository; depending on the plugin, you can configure it to stop adding repositories or adjust the build architecture. Do not blindly delete configuration that a plugin genuinely needs for another mechanism, such as a plugin or buildscript repository.

### 3.2. Choosing a mode during migration

A migration strategy can be:

1. Collect all repositories currently declared in build scripts and applied plugins.
2. Move needed repositories to settings; decide on ordering, artifact group scope, and credentials.
3. Temporarily use `PREFER_SETTINGS` if you want to surface remaining project repository declarations via warnings without blocking the entire pipeline immediately.
4. Remove duplicate project declarations, test CI, and build in a clean environment.
5. Switch to `FAIL_ON_PROJECT_REPOS` to lock down the policy.

For new projects or a build where all repositories are already controlled, `FAIL_ON_PROJECT_REPOS` usually catches unintended changes earliest.

## 4. Three repository scopes that are easily confused

Effective centralized management requires distinguishing **what a repository is used to find**.

| Declaration location | What gets resolved | Examples |
| --- | --- | --- |
| `pluginManagement { repositories { ... } }` in settings | Plugins applied via the Plugin DSL such as `plugins { id("...") }` | Gradle Plugin Portal, Maven repo containing plugin markers/artifacts |
| `dependencyResolutionManagement { repositories { ... } }` in settings | Project dependencies on configurations such as `implementation`, `api`, `runtimeOnly` | Maven Central, internal Maven repository |
| `buildscript { repositories { ... } }` | Dependencies used on the buildscript's own classpath via the `buildscript` mechanism | Repository containing plugins or libraries for legacy build logic |
| `publishing { repositories { ... } }` | **Artifact push destination** for publish tasks, not a library download source for the project | Staging repository or publish endpoint configured by the provider |

In particular:

- `dependencyResolutionManagement` does not automatically configure repositories for `pluginManagement`. If a plugin cannot be found, check the right place where Gradle looks up plugins.
- Adding Maven Central to dependency repositories does not configure a library **publishing destination**. Publishing to Maven Central requires publications, metadata, artifact signing, namespace permissions, and the endpoint/release method for the system in use.
- `buildscript.repositories` serves the buildscript classpath; it is not the `repositories` block for regular project dependencies.
- Plugins may have their own logic for locating compilers, toolchains, or external resources. Do not assume every network request in a build goes through `dependencyResolutionManagement`.

One way to remember: **`pluginManagement` finds build tools; `dependencyResolutionManagement` finds application/library dependencies; `publishing` sends build outputs to a release destination.**

## 5. Repository order, metadata, and artifact provenance

When multiple repositories are declared in settings, **declaration order matters**. Gradle searches for module metadata across matching repositories in the list, and once a module is selected from a repository, it tries to fetch that module's artifacts from the same identified repository. This prevents mixing metadata from one repository with a JAR from another, though it can also expose incomplete repositories.

Example:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://repo.example.org/public-proxy")
        }
        mavenCentral()
    }
}
~~~

If the preceding proxy repository has metadata for a module but is missing a file to download, Gradle will not necessarily fall back to downloading the missing file from Maven Central as a simple fallback. You must verify the completeness of mirrors/proxies and the recognized metadata source. The URL above is an **illustrative address**, not a real endpoint to use.

A Maven repository can provide POMs (`.pom`), Gradle Module Metadata (`.module`), and `.jar`, `.aar`, `.zip`, etc. artifacts. Gradle can use variant and dependency information from Gradle Module Metadata when present and appropriate. Changing the repository or metadata used can affect the dependency graph and selected variants. Therefore, keep in mind that “unchanged GAV” is not enough to assert that all resolution details are identical across repositories or environments.

Do not use unencrypted HTTP repositories for release pipeline artifacts. If an organization mandates routing through a mirror, confirm that the mirror has appropriate synchronization, access controls, integrity checks, and audit logs.

## 6. Restricting repositories by artifact group

Adding both `mavenCentral()` and an internal repository does not mean Gradle knows which group is **allowed** to appear in which repository. You must configure scopes to avoid package name collisions and reduce the risk of dependency confusion.

### 6.1. `content` filter: restricting what a repository serves

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            url = uri("https://repo.example.org/internal")
            content {
                includeGroup("com.acme.internal")
            }
        }
        mavenCentral()
    }
}
~~~

In the example, the internal repository is queried only for the group `com.acme.internal`. However, `content { includeGroup(...) }` **only restricts the repository where it is declared**; it does not automatically forbid Gradle from searching for that same group in the remaining repositories, such as Maven Central.

If the goal is to force internal coordinates to come only from the internal repository, use **exclusive content**.

### 6.2. `exclusiveContent`: binding a source to a group

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri("https://repo.example.org/internal")
                }
            }
            filter {
                includeGroup("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
~~~

With this configuration, Gradle binds the group `com.acme.internal` to the internal repository within the corresponding managed repository set, while excluding that group from other repositories in the configured set. This is useful when the same coordinates risk existing in both public and private repositories.

If an internal group needs multiple repositories allowed to provide artifacts, design `exclusiveContent` with the corresponding list of repositories and verify actual resolution behavior. Overly strict rules may cause the build to fail to find a valid dependency; that is better than automatically pulling a file with the same name from an unintended source.

**Note on groups:** `includeGroup("com.acme.internal")` matches the exact specified group. If the organization also has subgroups such as `com.acme.internal.tools`, choose an appropriate covering rule (such as `includeGroupByRegex` with a tested expression), and do not assume subgroups are always included.

## 7. Configuring authenticated repositories without leaking secrets

For Maven Central, downloading public libraries via `mavenCentral()` normally requires no credentials. Internal repositories may require a username/token. Never put passwords or tokens directly in `settings.gradle.kts` because this file is normally committed.

Example of reading credentials from CI environment variables (Kotlin DSL):

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            url = uri("https://repo.example.org/releases")
            credentials {
                username = providers.environmentVariable("MAVEN_REPO_USER").orNull
                password = providers.environmentVariable("MAVEN_REPO_TOKEN").orNull
            }
            content {
                includeGroup("com.acme.internal")
            }
        }
        mavenCentral()
    }
}
~~~

The URL, group, and environment variable names in the example are illustrative only. Environment variables are supplied by the CI secret manager or by a controlled local mechanism. If the repository requires a bearer token or another authentication scheme, configure it according to the authentication protocol the server actually supports; the example above assumes basic username/password credentials.

Principles to verify:

- Never commit credentials, access tokens, signing keys, or a `gradle.properties` containing secrets to the source repository.
- Never print secrets to logs, even when running Gradle at debug level.
- Use HTTPS and least-privilege access, separating read-only dependency accounts from artifact publishing accounts.
- In CI, consider cases where secrets are unavailable on pull requests from untrusted sources; design jobs so they never accidentally use publishing privileges when only testing is needed.
- For internal artifact groups, combine repository restrictions with authentication policies to reduce the chance of source confusion.

## 8. How do version catalogs relate to dependency management?

`dependencyResolutionManagement` can also contain **version catalogs** configuration. The names are similar, but two responsibilities must be distinguished:

- `repositories`: **where** will Gradle search for artifacts?
- `versionCatalogs`: **which coordinates and versions** do aliases in the build map to?

An illustrative Kotlin DSL configuration:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }

    versionCatalogs {
        create("dependenciesLibs") {
            library("commonsLang", "org.apache.commons", "commons-lang3")
                .version("3.14.0")
        }
    }
}
~~~

In `app/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(dependenciesLibs.commonsLang)
}
~~~

Catalog configuration helps multiple projects consistently use aliases and declared versions. However, **a catalog does not configure repositories by itself, does not lock the entire dependency graph, and does not guarantee that the final version always matches the alias**: resolution rules, constraints, platforms, and transitive dependencies can still affect the result.

Gradle also supports declaring a catalog from `gradle/libs.versions.toml` by default. Do not define a duplicate catalog with the same name if it is already imported automatically by Gradle. Choose one version catalog management structure suitable for the project and verify how the build loads it.

To increase reproducibility, also review **dependency locking** to control resolved versions and **dependency verification** to check artifact checksums or signatures when downloading. These are complementary mechanisms; `repositoriesMode` only governs project-level repository declarations.

## 9. How to verify configuration with Gradle

Assume module `:app` exists, the Gradle Wrapper can run, and `commons-lang3` is declared in dependencies. On Linux/macOS:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :app:compileJava
~~~

On Windows PowerShell, invoke `.\gradlew.bat` instead of `./gradlew` if the project has a `.bat` Wrapper.

| Command | Question answered |
| --- | --- |
| `dependencies --configuration runtimeClasspath` | How has Gradle resolved the runtime dependency graph? |
| `dependencyInsight --dependency commons-lang3` | Why was a `commons-lang3` version selected and by what path did it enter the graph? |
| `compileJava` | Can the dependencies be downloaded and the Java module compiled under the current configuration? |

Remember: these commands reflect the **graph and build result**, but by default they are not provenance attestation reports and do not always list the URL of every downloaded file. If you must investigate a specific repository, inspect resolution logs with `--info` or `--debug` carefully, considering cache and network connectivity; avoid sending sensitive logs externally.

Gradle has a dependency cache mechanism. A build succeeding offline or with a warm cache **does not prove** the current repository is still reachable. To evaluate resolution in CI, test from a clean environment with network access and the corresponding proxy/certificate configuration. Do not use `--refresh-dependencies` as a cure-all for every error; this flag makes Gradle recheck metadata/artifacts per cache rules but does not fix wrong coordinates, access permissions, or repository configuration.

### 9.1. Common errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `Build was configured to prefer settings repositories...` | A project/plugin adds a repository while `PREFER_SETTINGS` is in use | Find remaining `repositories` declarations in projects and plugins |
| Build fails immediately when a project adds a repo | `FAIL_ON_PROJECT_REPOS` detected a declaration outside settings | Move needed repositories to settings; remove project-level declarations |
| `Could not find group:artifact:version` | Incorrect GAV, missing repository, content filter excluded the group, unpublished version | Check GAV at the official source, repo order, `content`, and `exclusiveContent` |
| `401/403` errors on an internal repo | Missing, expired, or under-privileged credentials | Check CI secrets and artifact download permissions |
| Gradle finds the POM but fails downloading the JAR | Repository/mirror lacks the needed artifact or has inconsistent metadata | Check the exact file, packaging type, classifier, and mirror |
| Plugin fails to resolve despite `mavenCentral()` in `dependencyResolutionManagement` | Plugin DSL looks in `pluginManagement.repositories` | Configure the repository holding the plugin/marker in `pluginManagement` |
| Publishing does not work | Missing `publishing.repositories` or publication details | Specify destination and credentials for the separate publication |
| Machine A works, CI fails | Local cache, proxy, network access, secrets, Gradle Wrapper, or JDK differ | Compare environments, clean builds, and actual repo configuration |

### 9.2. Two diagnostic scenarios

**Scenario A: an internal library is mistakenly fetched from a public repository.** The engineering team declared Maven Central and an internal repository, but only added `content { includeGroup(...) }` to the internal repository. They assumed the group was locked to that repository. You need to use `exclusiveContent` or an equivalent source-binding policy and test resolution in an uncached environment to verify.

**Scenario B: CI fails after enabling strict mode.** A plugin in a subproject adds `repositories { maven(...) }` while the project is being configured. With `FAIL_ON_PROJECT_REPOS`, Gradle rejects that declaration. Identify the plugin and update the configuration so dependencies resolve through settings; also check whether the plugin actually needs a repository for the Plugin DSL, `buildscript`, or project dependencies, since the fix differs.

## 10. Practice exercise: standardizing a multi-project build

Requirement: a JVM project consisting of `:app` and `:core`, consuming public libraries from Maven Central and (depending on the environment) an internal group from the organization's repository. The goal is to establish a centralized repository policy and prove that projects cannot silently declare another source.

Steps:

1. In `settings.gradle.kts`, declare `dependencyResolutionManagement`, set `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)`, and add `mavenCentral()`.
2. Remove `repositories` blocks serving project dependencies from `app/build.gradle.kts` and `core/build.gradle.kts`.
3. Add a public dependency with confirmed coordinates and version in `:app`; run `:app:dependencies` and `:app:compileJava`.
4. Intentionally add `repositories { mavenLocal() }` to one project: confirm the build reports an error due to the centralized policy; then remove the test snippet.
5. If an internal repository is available, configure an HTTPS repository, pass credentials via secrets, apply `exclusiveContent` for the internal group, and test downloading from CI with read-only permissions.
6. Record the Gradle Wrapper, JDK, dependency graph, repository policy, and build result so others can reproduce them.

**Completion criteria:** both modules resolve dependencies through the repositories defined in settings; non-compliant project repository declarations are caught; GAVs and versions are verified; credentials do not appear in source code or logs; CI runs with the controlled configuration.

## 11. Self-check questions

**Question 1.** A project uses `repositoriesMode.set(RepositoriesMode.PREFER_PROJECT)`, and a subproject declares `repositories { mavenLocal() }`. Is `mavenCentral()` in settings guaranteed to be used for this subproject?

**Answer:** No. With `PREFER_PROJECT`, project repositories take precedence; if a project declares repositories, the list from settings is not used for that project. This is why you should not assume that writing `mavenCentral()` in settings controls every project.

**Question 2.** `mavenCentral()` is placed in `dependencyResolutionManagement`, yet Gradle reports a plugin cannot be found. What should be checked?

**Answer:** Check whether the plugin is applied via the Plugin DSL or the `buildscript` mechanism, then configure the repository in the proper scope: `pluginManagement.repositories` for the Plugin DSL or `buildscript.repositories` for the buildscript classpath.

**Question 3.** Is `content { includeGroup("com.acme.internal") }` on an internal repository enough to ensure that group is not downloaded from Maven Central?

**Answer:** No. This filter restricts which coordinates are queried in the repository that contains it. Use `exclusiveContent` if you want to bind a group to a specific repository or group of repositories.

**Question 4.** Even when Maven Central has the exact GAV, why might Gradle still fail to resolve it?

**Answer:** Possible reasons include proxy/mirror issues, network connectivity, authentication, repository mode, content filters, repository precedence order, inconsistent metadata, non-existent classifier/extension, or dependency constraints. Inspect the error message, graph, and actual repositories instead of assuming Central is broken.

**Question 5.** Do `versionCatalogs` and `dependencyResolutionManagement.repositories` replace each other?

**Answer:** No. Catalogs manage aliases/coordinates/declared versions; repositories determine where Gradle finds artifacts. Both support centralized management, but they solve two different problems.

---

When distributing JVM libraries with clear provenance, managing repositories in settings is part of dependency governance. **Place download sources in `dependencyResolutionManagement`, choose `repositoriesMode` intentionally, bind groups to the right repositories, and verify the actual graph in CI**; these steps complement verifying GAVs, POM metadata, signatures, and library selection before releasing a product.
