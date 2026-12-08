# Separating Plugin Repositories from Library Repositories

A Gradle build typically has to download two distinct groups of components: plugins that extend the build process itself, and libraries used by application or test code. Both groups may be hosted on the same Maven server, yet they belong to two different resolution scopes. Gradle provides separate repository configurations for plugins and project dependencies so teams can govern download sources, access permissions, and usage policies clearly.

Misdeclaring repositories can cause builds to find application libraries while failing to find plugins, or vice versa. Mixing all repositories into a single block also makes it hard to restrict plugin sources, apply dedicated credentials, and centrally manage dependencies in multi-project builds.

## 1. Distinguishing Plugin Repositories and Dependency Repositories

Plugins are components that extend Gradle. Examples include the Java Plugin, Kotlin JVM Plugin, Spring Boot Plugin, or an organization's internal plugin. Plugins can register tasks, configure extensions, alter the task graph, and add dependencies or build rules.

Libraries are dependencies that a project uses at compile, runtime, or test time. Examples include JUnit, Jackson, SLF4J, or internal business libraries. Libraries are typically declared in the `dependencies` block under configurations such as `implementation`, `api`, `runtimeOnly`, or `testImplementation`.

| Scope | Where Repositories Are Declared | Used to Resolve |
|---|---|---|
| Plugin DSL (`plugins {}`) | `pluginManagement.repositories` in settings script | Plugin markers and plugin implementation artifacts. |
| Legacy plugin classpath (`buildscript {}`) | `buildscript.repositories` in build script | Dependencies declared in `buildscript.dependencies { classpath(...) }`. |
| Project libraries | `dependencyResolutionManagement.repositories` in settings script or `repositories` in project build script | Dependencies of configurations such as `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`. |
| Separate build logic dependencies | Repositories of that build logic itself | Libraries needed by convention plugins or build logic to compile/run. |

The two primary scopes to keep separate in most projects are `pluginManagement.repositories` and `dependencyResolutionManagement.repositories`. Declaring `mavenCentral()` in one block does not automatically add it to the other.

## 2. Repositories Used for the Plugin DSL

With modern plugin syntax:

```kotlin
plugins {
    id("org.example.quality") version "1.2.0"
}
```

Gradle needs to locate the plugin by plugin ID and version. The repositories Gradle uses for this process are declared inside `pluginManagement` in `settings.gradle` or `settings.gradle.kts`.

Groovy DSL example in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = 'companyPluginRepository'
            url = uri('https://repo.example.com/gradle-plugins')
        }
    }
}

rootProject.name = 'sample-app'
```

Kotlin DSL example in `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "companyPluginRepository"
            url = uri("https://repo.example.com/gradle-plugins")
        }
    }
}

rootProject.name = "sample-app"
```

`gradlePluginPortal()` adds the Gradle Plugin Portal to the repository list for the plugin DSL. Additional Maven repositories can serve internal plugins or plugins distributed via an organization's private repository.

`pluginManagement {}` must be placed at the top of the settings script before other settings configurations so Gradle can apply this policy when processing plugins. Plugins declared in `plugins {}` of the settings script and project build scripts are resolved using the appropriate plugin management configuration.

### 2.1. Plugin IDs, Marker Artifacts, and Implementation Artifacts

The plugin DSL does not merely look up a JAR by plugin name. Using the plugin marker mechanism, Gradle typically looks up a marker artifact at coordinates derived from the plugin ID and version. This marker points to the module containing the plugin implementation.

For example, with plugin ID `org.example.quality` and version `1.2.0`, the marker module usually has coordinates of the form:

```text
org.example.quality:org.example.quality.gradle.plugin:1.2.0
```

After finding the marker, Gradle resolves the implementation artifact declared by the marker. Therefore, a plugin repository must hold both the marker artifact and the required implementation/dependency artifacts, or be configured to map the plugin ID to the implementation module.

If an internal repository holds only the implementation JAR without a marker, the plugin DSL may report the plugin as not found even though the JAR exists. You can use `resolutionStrategy` to map a plugin ID to a module:

```groovy
pluginManagement {
    repositories {
        maven {
            url = uri('https://repo.example.com/gradle-plugins')
        }
        gradlePluginPortal()
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == 'org.example.quality') {
                useModule("org.example.build:quality-gradle-plugin:${requested.version}")
            }
        }
    }
}
```

In this example, Gradle maps the plugin ID to the implementation module `org.example.build:quality-gradle-plugin`. The repository must contain that module and any dependencies required by the plugin. If a plugin ID can be distributed with a standard marker, using markers is generally more compatible with the plugin DSL and plugin management tools.

### 2.2. Managing Default Plugin Versions

`pluginManagement.plugins` can declare default versions for plugin IDs. Projects can then apply the plugin without repeating the version:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri('https://repo.example.com/gradle-plugins')
        }
    }

    plugins {
        id 'org.example.quality' version '1.2.0'
        id 'org.jetbrains.kotlin.jvm' version '2.0.21'
    }
}
```

In the project:

```groovy
plugins {
    id 'java'
    id 'org.example.quality'
    id 'org.jetbrains.kotlin.jvm'
}
```

This centralizes plugin versions in the settings script, which is especially useful when multiple subprojects share the same plugins. It manages plugin versions only; application library versions remain under dependency management.

## 3. Repositories Used for Project Libraries and Dependencies

Libraries used by a project are resolved from repositories declared in the dependency resolution scope. The traditional configuration is the `repositories` block in `build.gradle` or `build.gradle.kts`:

```groovy
repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.example.com/maven-releases')
    }
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
```

These repositories are used to resolve project dependencies. They do not automatically become repositories for the plugin DSL.

### 3.1. Centralized Repository Management in Settings

In multi-project builds, dependency repositories can be declared centrally using `dependencyResolutionManagement` in `settings.gradle`:

```groovy
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
        maven {
            name = 'companyLibraries'
            url = uri('https://repo.example.com/maven-releases')
        }
    }
}
```

When `FAIL_ON_PROJECT_REPOS` is used, Gradle fails if a project declares its own repositories in a build script. This ensures all subprojects follow the same repository policy managed from settings.

Common modes:

| Mode | Behavior |
|---|---|
| `PREFER_PROJECT` | Prefers project-declared repositories; repositories from settings do not override them. This is the default mode. |
| `PREFER_SETTINGS` | Prefers repositories declared in settings; repositories declared in projects are ignored. |
| `FAIL_ON_PROJECT_REPOS` | Fails the build if a project adds its own repositories, enforcing centralized repository policy. |

Kotlin DSL example:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            name = "companyLibraries"
            url = uri("https://repo.example.com/maven-releases")
        }
    }
}
```

`dependencyResolutionManagement` manages repositories used to resolve project dependencies in the build. It does not replace `pluginManagement.repositories`, because plugins must be resolved early during build configuration.

## 4. Legacy `buildscript` Repositories

Some older builds use `buildscript` to place plugins or helper libraries onto the build script's classpath:

```groovy
buildscript {
    repositories {
        mavenCentral()
        maven {
            url = uri('https://repo.example.com/legacy-build-tools')
        }
    }

    dependencies {
        classpath 'org.example:legacy-gradle-plugin:1.2.0'
    }
}

apply plugin: 'org.example.legacy'
```

In this case, `buildscript.repositories` is used to resolve dependencies declared inside `buildscript.dependencies`. It is likewise not the repository for application libraries declared in the outer `dependencies` block.

When reading an older build, distinguish among:

- `buildscript.repositories`: where plugins/build logic classpath dependencies declared in `buildscript` are searched.
- `repositories`: where project dependencies are searched.
- `pluginManagement.repositories`: where plugins using the plugin DSL are searched.

For new builds, prefer the plugin DSL and `pluginManagement` configuration for clean plugin management. `buildscript` may still be needed during migrations or for legacy plugins that do not yet support the plugin DSL.

## 5. Organizing Repositories by Role

A common policy uses private sources for internal plugins and internal libraries while using appropriate public repositories for external dependencies.

Example structure:

```text
Gradle build
├── pluginManagement.repositories
│   ├── Internal Gradle Plugins
│   └── Gradle Plugin Portal
│
└── dependencyResolutionManagement.repositories
    ├── Internal Maven Releases
    └── Maven Central
```

Plugin repositories may contain:

- Internal plugins shared across projects.
- Third-party plugins not fetched from the Plugin Portal.
- Plugin marker artifacts and implementation artifacts.
- Dependencies required by plugin implementations.

Library repositories may contain:

- Application Java/Kotlin libraries.
- Test and runtime libraries.
- Internal artifacts published by teams.
- BOMs/platforms and related dependency metadata.

A single Artifactory, Nexus, or internal repository manager server can serve both groups. The crucial point is that Gradle still configures two separate scopes, with filtered content and appropriate access permissions. Having the same URL appear in both scopes does not merge the two scopes into one.

## 6. Restricting Repositories with Content Filters

If a repository should only be permitted to serve a specific set of modules, declare a content filter. This prevents Gradle from searching for the same module in multiple unintended sources and clarifies artifact ownership.

Example in dependency repositories:

```groovy
dependencyResolutionManagement {
    repositories {
        maven {
            name = 'internalLibraries'
            url = uri('https://repo.example.com/maven-releases')
            content {
                includeGroupByRegex 'com\\.example(\\..*)?'
            }
        }

        mavenCentral()
    }
}
```

In this example, the internal repository is used only to look up the `com.example` group and its subgroups by regex; dependencies belonging to other groups are searched in the remaining repository.

You can filter by specific groups or modules:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.com/maven-releases')
        content {
            includeGroup('com.example.platform')
            includeModule('com.example.tools', 'build-support')
        }
    }
}
```

### 6.1. `exclusiveContent` for Modules Fetched from Only One Source

When a group must be fetched exclusively from an internal repository, use `exclusiveContent`:

```groovy
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internalOnly'
                    url = uri('https://repo.example.com/maven-releases')
                }
            }
            filter {
                includeGroupByRegex 'com\\.example(\\..*)?'
            }
        }

        mavenCentral()
    }
}
```

`exclusiveContent` both restricts the contents of the chosen repository and excludes matching modules from other repositories within the same repository handler. This prevents an internal module from accidentally being pulled from a public repository or a public dependency spoofing an internal group name.

The same idea can be applied inside `pluginManagement.repositories` to ensure internal plugins are resolved only from approved sources:

```groovy
pluginManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internalGradlePlugins'
                    url = uri('https://repo.example.com/gradle-plugins')
                }
            }
            filter {
                includeGroupByRegex 'com\\.example\\.gradle(\\..*)?'
            }
        }

        gradlePluginPortal()
    }
}
```

When using filters, make sure the group/module pattern matches the actual coordinates of both the marker and implementation artifacts. If the filter covers only the implementation group while the marker resides in another group, the plugin DSL may still report that the plugin was not found.

## 7. Repository Order and Artifact Source Consistency

Gradle evaluates repositories according to the list declared in the repository handler. However, do not rely solely on order to control which source owns an internal module. Once module metadata is found in a repository, Gradle binds that result to that repository and fetches the module's artifacts from the matching source; do not expect Gradle to combine metadata from one repository with a JAR of the same coordinates from another repository.

This has several consequences:

- If metadata exists in the first repository while the artifact is missing, resolution may fail instead of searching for the artifact with the same coordinates in the next repository.
- A module with the same coordinates published differently across multiple repositories creates reproducibility issues and supply chain risks.
- Repository content filters and `exclusiveContent` establish module ownership more clearly than simply reordering repositories.
- Avoid publishing the same coordinates with different content across multiple repositories.

For internal libraries, maintain a dedicated group namespace and configure it to be fetched only from the internal repository. For internal plugins, use a clear plugin ID/group namespace and a separate repository in plugin management.

## 8. Credentials and Repository Security

Internal repositories may require a username/password, token, or other authentication mechanism. Do not write secrets directly into build scripts or commit files containing credentials to the repository.

Groovy DSL example using values from Gradle properties or environment variables:

```groovy
dependencyResolutionManagement {
    repositories {
        maven {
            name = 'privateLibraries'
            url = uri('https://repo.example.com/maven-releases')
            credentials {
                username = providers.gradleProperty('repoUser')
                    .orElse(providers.environmentVariable('REPO_USER')).get()
                password = providers.gradleProperty('repoPassword')
                    .orElse(providers.environmentVariable('REPO_PASSWORD')).get()
            }
        }
    }
}
```

Personal values can be placed in `~/.gradle/gradle.properties` or supplied via environment variables in CI. `gradle.properties` files containing secrets must never be committed; the repository should only document property names and configuration instructions.

Example personal configuration file:

```properties
repoUser=build-reader
repoPassword=token-value-from-secret-store
```

In CI, obtain tokens from the CI platform's secret manager and pass them as environment variables. Use HTTPS for authenticated repositories; restrict permissions to read-only if builds only need to resolve dependencies. Repositories used for publishing artifacts require separate write credentials and permissions, rather than sharing a single broadly privileged token across every task.

If plugin repositories and dependency repositories use different accounts, configure credentials in the proper repository scope. Credentials on a library repository are not automatically reused for a plugin repository just because the URLs match.

## 9. Centralizing Repositories and Preventing Unintended Repositories

In multi-module builds, repositories scattered across individual `build.gradle` files let each project resolve dependencies from different sources. This makes artifact sources hard to govern and errors hard to reproduce.

A centralized configuration might look like:

```groovy
// settings.gradle
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri('https://repo.example.com/gradle-plugins')
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
        maven {
            url = uri('https://repo.example.com/maven-releases')
        }
    }
}

rootProject.name = 'sample-app'
include 'app', 'service', 'shared'
```

When `FAIL_ON_PROJECT_REPOS` is enabled, subprojects cannot add their own repositories. If a module genuinely needs a separate repository, review the overall policy or separate the module/build appropriately; avoid silently adding a new source inside a subproject.

Repository centralization does not mean every dependency must live on a single server. Multiple repositories can be declared in settings, while the approved set of sources is governed in one place.

### 9.1. `mavenLocal()` and Reproducible Builds

`mavenLocal()` lets Gradle pull artifacts from the user's local Maven repository. While useful when developing internal libraries on a personal machine, it can introduce differences across machines because local repository contents are not version-controlled and may contain stale artifacts.

Do not add `mavenLocal()` to the repository list of release or CI builds without a clear necessity. If used during development, keep its scope limited, avoid letting local artifacts shadow published artifacts, and ensure CI does not depend on local machine state.

## 10. Repositories for Convention Plugins and Included Builds

Many projects place convention plugins in an included build, commonly named `build-logic`:

```groovy
// settings.gradle
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'sample-app'
```

An included build has its own settings and build scripts. Dependencies needed by the build logic itself to compile plugins are resolved using the build logic's dependency repositories. Plugins used by the build logic are resolved using the build logic's plugin management. Therefore, configure repositories for both the main build and the included build if their needs differ.

Example structure:

```text
sample-app/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
└── build-logic/
    ├── settings.gradle
    └── build.gradle
```

In `build-logic/settings.gradle`, you can declare:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri('https://repo.example.com/gradle-plugins')
        }
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven {
            url = uri('https://repo.example.com/maven-releases')
        }
    }
}
```

If internal plugins are developed inside an included build, Gradle can consume those plugins directly from the source build instead of downloading published plugin artifacts. Even so, third-party dependencies of the build logic still require appropriate repositories.

## 11. Repository Resolution vs. Dependency Verification

Repository selection decides where Gradle looks for components. Dependency verification checks whether downloaded artifacts match configured checksums or signatures. The two mechanisms complement each other.

An approved internal repository can still contain unexpectedly altered artifacts. Conversely, a valid checksum does not by itself prove a repository aligns with organizational policy. For builds requiring supply chain controls, combine:

- Repository allowlists and content filters to restrict sources.
- HTTPS and least-privilege credentials.
- Dependency verification to validate checksums/signatures.
- Dependency locking to preserve resolved versions.
- Reviewing plugin and library changes during upgrades.

Gradle can generate verification metadata configuration via:

```bash
./gradlew --write-verification-metadata sha256 help
```

This command creates or updates checksum metadata for dependencies resolved during the run. Verification metadata files must be reviewed before committing; do not automatically accept new checksums without verifying artifact provenance.

## 12. Troubleshooting Missing Plugin or Library Errors

Error messages usually indicate which scope Gradle is resolving in. Identify the scope before adding repositories.

| Symptom | Scope to Inspect | Resolution Approach |
|---|---|---|
| `Plugin [id: ..., version: ...] was not found` | Plugin DSL | Check `pluginManagement.repositories`, plugin ID/version, marker artifact, and resolution strategy. |
| Cannot resolve `group:module:version` in `dependencies` | Project dependency | Check `dependencyResolutionManagement.repositories` or project `repositories`. |
| Error resolving `classpath` in buildscript | Legacy buildscript | Check `buildscript.repositories` and dependencies in `buildscript.dependencies`. |
| Plugin marker exists, yet implementation module not found | Plugin implementation | Check the repository hosting the implementation and the marker's metadata. |
| Only one subproject cannot find a library | Repository mode or project config | Check `repositoriesMode`, per-project repositories, and project path. |
| Personal machine resolves, CI fails | Credentials/network/proxy | Check secrets, access permissions, TLS, DNS, and mirrors. |
| Artifact found, yet JAR download fails | Repository artifact content | Verify the artifact actually exists in the same repository and read permissions allow it. |
| Internal plugin not found despite adding Maven repo | Plugin marker or filter | Check marker coordinates, implementation coordinates, and content filters. |

### 12.1. Inspecting Active Repositories and Dependencies

For project libraries:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

For legacy buildscript classpaths:

```bash
./gradlew buildEnvironment
```

For plugin DSL errors, increase logging while configuring a simple task:

```bash
./gradlew help --info
```

Verbose logs can reveal which repositories were contacted and why requests failed. A standard `dependencies` command is not always available to print the full plugin DSL graph; rely on plugin resolution messages and settings/plugin management logs.

### 12.2. Investigation Sequence

1. Identify whether the error refers to a plugin ID, buildscript classpath, or module dependency.
2. Open the exact settings/build script managing repositories for that scope.
3. Check repository URLs, names, content filters, and declaration order.
4. Check marker artifacts and implementation artifacts if the error is in the plugin DSL.
5. Check credentials, read permissions, proxy, TLS, and network connectivity.
6. Verify the repository holds both metadata and the corresponding artifact.
7. If using a repository manager/mirror, check cache and mirror sync status.
8. Re-run with `--info` or `--refresh-dependencies` when checking updated metadata.

`--refresh-dependencies` refreshes cached dependency info, yet cannot fix wrong URLs, credentials, or content filters. If a repository is not declared in the proper scope, refreshing the cache will not help Gradle find the artifact.

## 13. A Reference Configuration for Multi-Module Projects

The following example demonstrates separating plugin repositories and library repositories while centralizing dependency repositories:

```groovy
// settings.gradle
pluginManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internalGradlePlugins'
                    url = uri('https://repo.example.com/gradle-plugins')
                }
            }
            filter {
                includeGroupByRegex 'com\\.example\\.gradle(\\..*)?'
            }
        }
        gradlePluginPortal()
    }

    plugins {
        id 'com.example.gradle.conventions' version '1.4.0'
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internalLibraries'
                    url = uri('https://repo.example.com/maven-releases')
                }
            }
            filter {
                includeGroupByRegex 'com\\.example(\\..*)?'
            }
        }
        mavenCentral()
    }
}

rootProject.name = 'sample-app'
include 'app', 'service', 'shared'
```

In the project:

```groovy
// app/build.gradle
plugins {
    id 'java'
    id 'com.example.gradle.conventions'
}

dependencies {
    implementation 'com.example:domain-api:2.0.0'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
```

Meaning of this configuration:

- Internal plugins under the `com.example.gradle` namespace (including the `com.example.gradle.conventions` marker group and implementation group) are searched only in the internal plugin repository.
- Public plugins can be searched on the Gradle Plugin Portal.
- Internal dependencies under the `com.example` group are searched only in the internal library repository.
- Public dependencies are searched in Maven Central.
- `FAIL_ON_PROJECT_REPOS` prevents subprojects from adding repositories outside the centralized policy.
- Default plugin versions are centrally declared in `pluginManagement.plugins`.

The URLs, groups, plugin IDs, and versions in the example are illustrative values. When applying them, substitute your organization's real coordinates and endpoints, and ensure both marker and implementation artifacts are published to the right locations.

## 14. Repository Management Principles

- **Separate scopes:** declare plugin repositories in `pluginManagement`, and libraries in `dependencyResolutionManagement` or project `repositories`.
- **Manage centrally:** for multi-project builds, use settings repository management and select `repositoriesMode` per policy.
- **Use the plugin DSL:** prefer `plugins {}` and plugin management for new plugins; reserve `buildscript.repositories` for legacy build logic when necessary.
- **Understand marker artifacts:** the plugin DSL requires markers or an explicit mapping from plugin ID to implementation module.
- **Restrict content:** use `content` filters and `exclusiveContent` so internal modules come strictly from approved sources.
- **Do not rely on order to enforce source:** establish ownership via filters rather than expecting the first repository to always win.
- **Protect credentials:** source secrets from personal Gradle properties or CI secret stores; never commit tokens.
- **Limit local repositories:** use `mavenLocal()` only when genuinely needed for development, and never let release builds depend on personal machine state.
- **Govern the supply chain:** combine repository policies, dependency verification, locking, and upgrade reviews.
- **Troubleshoot by scope:** distinguish plugin DSL, buildscript classpath, and project dependencies before modifying configuration.

Separating repositories for plugins and libraries lets Gradle know where each component type is permitted to come from. `pluginManagement.repositories` serves the plugin DSL; `dependencyResolutionManagement.repositories` or project `repositories` serves libraries; `buildscript.repositories` serves legacy buildscript classpaths. By combining repository centralization, content filters, secure credentials, and verification metadata, projects gain tighter control over artifact provenance, fewer resolution errors, and consistent builds across developer machines, CI, and release environments.
