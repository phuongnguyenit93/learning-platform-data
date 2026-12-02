# Declaring mavenCentral in repositories

When a JVM project using Gradle needs to download a library published to Maven Central, declaring `repositories { mavenCentral() }` tells Gradle **where to look up POM metadata, Gradle Module Metadata (if present), and artifacts such as JARs**. Declaring a dependency with `groupId:artifactId:version` coordinates only answers **what to download**; declaring a repository answers **where to download from**. Both must work together for Gradle to resolve dependencies successfully.

This lesson belongs to the **Consuming with Gradle** chapter in the workflow of distributing and consuming JVM libraries via Maven Central. Starting from GAV identifiers and artifact provenance, learners practice using Gradle to download libraries, verify the results, and configure repositories consistently when integrating the project into CI/CD.

After this lesson, you will be able to:

- Declare Maven Central in `build.gradle.kts` (Kotlin DSL) and `build.gradle` (Groovy DSL).
- Centralize repository declarations in `settings.gradle(.kts)` and understand how this configuration interacts with project-level repositories.
- Distinguish repositories used for application dependencies, Gradle plugins, and artifact **publishing** destinations.
- Verify that libraries were downloaded from the appropriate repository and troubleshoot common dependency resolution errors.

## 1. Why must Maven Central be declared?

**Maven Central** is a public repository distributing many JVM libraries, storing artifacts by Maven coordinates. Example dependency:

```text
groupId    = org.slf4j
artifactId = slf4j-api
version    = 2.0.16

GAV = org.slf4j:slf4j-api:2.0.16
```

Typically, Gradle needs to perform the following sequence of steps:

```mermaid
flowchart TD
    A["Build script: dependencies { implementation(GAV) }"] --> B["Read configured repositories"]
    B --> C["Look up GAV metadata on Maven Central"]
    C --> D["Resolve direct and transitive dependencies"]
    D --> E["Download required artifacts into Gradle cache"]
    E --> F["Place dependency on compile/runtime classpath"]
```

If a project has `dependencies` without configuring a repository for external dependencies, Gradle does not know where to look up artifacts. **Gradle does not add Maven Central to every project by default**. The fact that a plugin or IDE successfully downloaded a library in another situation does not prove that the project currently has an appropriate repository configured.

Gradle provides the built-in `mavenCentral()` function to declare the Maven Central repository over HTTPS, corresponding to the standard endpoint `https://repo.maven.apache.org/maven2/`. For normal use cases, there is no need to enter this URL manually or add credentials to download public artifacts.

## 2. The simple approach: declaring in build.gradle.kts

For a Java or JVM project using **Kotlin DSL**, place the repository directly in the project-level `build.gradle.kts` file:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Reading from top to bottom:

1. `plugins { java }` enables the Java plugin, creating familiar configurations such as `implementation`, `compileClasspath`, and `runtimeClasspath`.
2. `repositories { mavenCentral() }` provides the location where Gradle looks up **external module dependencies**.
3. `implementation("org.slf4j:slf4j-api:2.0.16")` requests a specific dependency by GAV.
4. When a task requires `compileClasspath` or `runtimeClasspath`, Gradle uses the configured repository to resolve metadata and artifacts.

`mavenCentral()` is not a dependency and does not add any libraries on its own. Conversely, `implementation(...)` is not a repository address. The two declarations may reside in different parts of the build configuration, but they must be used together.

When using Java source code, the code can import APIs from the library after the dependency resolves successfully:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Example {
    private static final Logger log =
            LoggerFactory.getLogger(Example.class);

    public static void main(String[] args) {
        log.info("Dependency is present on the classpath");
    }
}
```

This example only demonstrates using the `slf4j-api` API. To have a logging system that works as expected at runtime, an application typically also needs an SLF4J provider compatible with the API version; the API JAR alone is not the entire logging configuration.

## 3. Equivalent syntax in build.gradle (Groovy DSL)

With **Groovy DSL**, the equivalent `build.gradle` file is:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
```

| Purpose | Kotlin DSL (`build.gradle.kts`) | Groovy DSL (`build.gradle`) |
| --- | --- | --- |
| Declare repository | `repositories { mavenCentral() }` | `repositories { mavenCentral() }` |
| Add dependency | `implementation("org.slf4j:slf4j-api:2.0.16")` | `implementation 'org.slf4j:slf4j-api:2.0.16'` |
| Add Java plugin | `plugins { java }` | `plugins { id 'java' }` |

In both DSLs, write `mavenCentral()` **inside the `repositories` block**; placing it directly inside the `dependencies` block or calling it like a dependency will cause Gradle to report a configuration error. You must also use the exact DSL syntax of the file being edited, especially parentheses and string quotes.

Some older guides use `jcenter()` or other repositories. For dependencies available on Maven Central, declare `mavenCentral()` according to Gradle documentation rather than copying repository lists from an outdated tutorial.

## 4. Multi-module projects: centralizing repositories in settings.gradle(.kts)

In a project with multiple modules such as `:app`, `:core`, and `:api`, having each module declare different repositories easily leads to hard-to-control dependency resolution results. Gradle supports centralized declarations in `settings.gradle.kts`:

```kotlin
// settings.gradle.kts
rootProject.name = "central-demo"
include(":app", ":core")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

**Groovy DSL** version:

```groovy
// settings.gradle
rootProject.name = 'central-demo'
include ':app', ':core'

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

This allows projects in the build to use repository declarations from settings according to Gradle rules. However, **the default is `RepositoriesMode.PREFER_PROJECT`**: if a project (or a plugin within a project) declares a repository in `build.gradle(.kts)`, the project-level repository may take precedence over the list in settings.

Therefore, for builds that require consistent control over dependency sources, an explicit repository mode is typically configured:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

In Groovy DSL, the corresponding syntax is:

```groovy
// settings.gradle
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
```

When using `FAIL_ON_PROJECT_REPOS`, each `build.gradle(.kts)` only needs to declare plugins, dependencies, and tasks; **do not add a `repositories` block for the project**. If a module or plugin attempts to register a project-level repository, Gradle proactively reports an error to expose the discrepancy in download sources.

### Comparing repository management modes

| Mode | How does Gradle handle repositories in projects? | When to use |
| --- | --- | --- |
| `PREFER_PROJECT` (default) | Repositories declared in a project take precedence over repositories in settings | Projects with specific needs in some modules that accept differing dependency sources |
| `PREFER_SETTINGS` | Repositories in settings take precedence; warns when a project declares repositories | Wanting centralized management without yet forcing every module to remove old configuration |
| `FAIL_ON_PROJECT_REPOS` | Any repository declaration in a project causes a configuration error | Wanting download sources to be controlled and reviewed uniformly |

Choose one management approach consistently within the same build: **project-level** for small examples or **settings-level** for centralized management. Avoid placing both and assuming Gradle will merge them as intended.

## 5. Distinguishing types of repositories in Gradle

The keyword `repositories` appears in several places, but these blocks serve different responsibilities:

| Location | Purpose | What does `mavenCentral()` resolve here? |
| --- | --- | --- |
| `repositories` in `build.gradle(.kts)` | Download project dependencies | JAR/POM of libraries used by the application |
| `dependencyResolutionManagement.repositories` in `settings.gradle(.kts)` | Centralize repository declarations for project dependencies | JAR/POM of projects according to repository mode rules |
| `pluginManagement.repositories` in `settings.gradle(.kts)` | Find plugins declared via `plugins { ... }` | Only helps **resolve plugins** from Maven Central if the plugin has matching metadata and artifacts there |
| `buildscript.repositories` | Find dependencies for the build script classpath under the legacy mechanism | Dependencies for the build script, not equivalent to application runtime dependencies |
| `publishing.repositories` | Specify where to **push artifacts** when running publish tasks | A separate publishing mechanism, not an `implementation` source or an automatic push to Central |

A clear configuration separating plugin repositories from library repositories:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        // Add another plugin repository if the project truly needs it.
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

The **Gradle Plugin Portal** is the common default source for resolving community plugins via the `plugins` DSL. The fact that a plugin can be retrieved from the Portal does not cause all application dependencies to be automatically retrieved from Maven Central. Similarly, if a plugin is hosted on Maven Central, you need to configure the corresponding repository for **plugin resolution**, not just add `mavenCentral()` to project dependencies.

In a learning module about Maven Central, it is also important to remember: **downloading libraries from Maven Central** and **publishing libraries to Maven Central** are two different workflows. `mavenCentral()` belongs to the consumption side. To publish, developers must also register/verify a namespace, prepare a POM, source/Javadoc JARs, signatures, credentials, and a publishing workflow compatible with the Sonatype Central Portal; merely writing `mavenCentral()` does not create an upload task.

## 6. Declaring multiple repositories and controlling download sources

A build may need public dependencies from Maven Central and private dependencies from an internal repository. Illustrative configuration example for an organization with an internal Maven mirror:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMirror"
            url = uri("https://repo.example.org/maven-public")
        }
        mavenCentral()
    }
}
```

The URL `repo.example.org` here is **hypothetical**; it must be replaced with the actual endpoint managed by your organization. Do not add unfamiliar repositories operated by unknown parties just because an artifact has not been found yet.

When multiple repositories are present:

- Gradle evaluates repositories in their declared order when searching for modules, but final behavior also depends on metadata and source-pinning mechanisms in the cache; do not treat reordering repositories as a guaranteed fix for every conflict.
- If the same GAV exists in both an internal repository and a public repository, clarify **which source is trusted**. An internal build spoofing a public GAV or vice versa can lead to unexpected build results.
- You can use `content { includeGroup(...) }`, `excludeGroup(...)`, or appropriate filters to restrict which coordinate groups each repository is allowed to provide.
- If an internal repository requires login, use appropriate credentials/properties/environment variable mechanisms; do not hardcode passwords or tokens directly in scripts and commit them to Git.

Example of a project with a private group `com.example.internal` that may only be downloaded from an internal repository:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.org/internal")
            content {
                includeGroup("com.example.internal")
            }
        }
        mavenCentral {
            content {
                excludeGroup("com.example.internal")
            }
        }
    }
}
```

The two `includeGroup`/`excludeGroup` rules above restrict only the exact **groupId** `com.example.internal`. If the organization also uses subgroups like `com.example.internal.tools`, corresponding rules must be added or a filter covering subgroups should be used when supported by the Gradle version. For strict source boundaries, refer to Gradle's `exclusiveContent`.

Gradle has a `mavenLocal()` mechanism for reading the Maven local repository, but **`mavenCentral()` does not enable `mavenLocal()` by default**. Add the local repository only when you genuinely need to use locally published artifacts; build results on a developer machine may differ from CI if they rely on artifacts that have not been published to a shared repository.

## 7. Verifying configuration with the Gradle Wrapper

You should use the **Gradle Wrapper** included in the repository so that teammates and CI use the Gradle version specified by the project. The commands below are run from the project root directory containing `gradlew`.

**Linux/macOS:**

```bash
./gradlew dependencies --configuration compileClasspath

./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency slf4j-api \
  --configuration runtimeClasspath
```

**Windows PowerShell:**

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

These commands serve the following purposes:

1. `dependencies` prints the dependency tree for a configuration. Java projects can use `compileClasspath` and `runtimeClasspath` to inspect different artifact sets.
2. `dependencyInsight` shows why a module and version were selected, including the related dependency branches.
3. `--configuration` specifies the scope to inspect. For Android, Kotlin Multiplatform, or other plugins, configuration names may differ; choose the actual configuration of your project.

For multi-module projects, specify the project path:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Abbreviated example illustrating the output you might see when an application declares `org.slf4j:slf4j-api:2.0.16` (this is **not actual command output**):

```text
runtimeClasspath - Runtime classpath of source set 'main'.
\--- org.slf4j:slf4j-api:2.0.16
```

The appearance of the dependency line proves that Gradle has **resolved** the module for the inspected configuration. If you want to prove that the program can actually use the API, you need to run `compileJava`, `test`, or a corresponding test application. A dependency report also **does not by itself prove** that a release is trustworthy or free of security vulnerabilities.

In CI, there should be a step that executes a task requiring dependency resolution, such as `./gradlew test`, and fails if dependencies cannot be downloaded. Record the Gradle Wrapper version, dependencies/lockfile (if used), and repository sources to make incident reproduction easier.

## 8. Troubleshooting common errors

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| `Cannot resolve external dependency ... because no repositories are defined` | No effective repository is declared for the project/configuration | Place `mavenCentral()` in the proper block in `build.gradle(.kts)` or `dependencyResolutionManagement` in settings |
| `Could not find group:artifact:version` | Incorrect GAV, non-existent version, repo does not contain the artifact, or repository filter excludes the module | Check GAV/POM on Maven Central, effective repositories, and `content` filters |
| `Build was configured to prefer settings repositories over project repositories` or error due to `FAIL_ON_PROJECT_REPOS` | A module/plugin adds a project-level repository violating settings rules | Move valid repositories to settings and remove the conflicting declaration |
| `Plugin ... was not found` | No repository configured for plugins or incorrect plugin ID/version | Check `pluginManagement.repositories`; project repositories may not resolve plugins |
| `Could not resolve ...` with SSL, DNS, proxy, timeout, or HTTP 403 errors | Connectivity issue or corporate network policy | Check HTTPS connectivity, proxy, certificates, mirror, firewall rules, and access permissions |
| JAR resolves but compilation fails with `package ... does not exist` | Dependency is in the wrong configuration, wrong artifact/version selected, or the class is not in the JAR | Check `compileClasspath`, JAR contents, Java package name, and the API of the version in use |
| Build succeeds on a local machine but fails on CI | Artifact only exists in local cache, `mavenLocal()`, different repository/credentials, or CI runs offline | Re-run in a clean environment, check actually declared repositories and the Gradle Wrapper |
| Selected version differs from expected version | Transitive dependencies, constraints, platform/BOM, resolution rules, or dynamic versions | Use `dependencyInsight` and inspect version-adjusting declarations |

A short diagnostic workflow:

1. **Check where declarations are made:** Open `settings.gradle(.kts)` and `build.gradle(.kts)` of the relevant project; determine which repository level Gradle is using and the `RepositoriesMode`.
2. **Check coordinates:** Cross-check `groupId`, `artifactId`, and `version` against the artifact existing in Maven Central; verify that the version is right and published under the expected packaging type.
3. **Read the root error:** Run the task requiring the dependency with `--info` or `--stacktrace` if needed to separate metadata, network access, repository, and resolution conflict errors.
4. **Verify resolution results:** Use `dependencies` and `dependencyInsight` on the right configuration.
5. **Refresh cache when justified:** `./gradlew --refresh-dependencies test` forces Gradle to recheck dependency status with repositories; it will not fix an incorrect GAV or missing access permissions.

Do not rush to delete the entire Gradle cache just because one artifact was not found. Cache helps with speed and reproducibility; first determine whether the error is caused by the repository, GAV, or network. Similarly, `--offline` only uses dependencies already in the cache and can cause previously undownloaded artifacts to be reported as missing, even while Maven Central is operating normally.

## 9. Practice exercise: from repository to resolved dependency

Use a small Java Gradle project to complete the following steps:

1. In `build.gradle.kts` or `build.gradle`, enable the Java plugin and declare `repositories { mavenCentral() }`. Declare `implementation` for `org.slf4j:slf4j-api:2.0.16`.
2. Run `dependencies --configuration compileClasspath` and `dependencies --configuration runtimeClasspath`. Note the `slf4j-api` version appearing in each configuration.
3. Run `dependencyInsight --dependency slf4j-api --configuration runtimeClasspath` to find out why that version was selected.
4. Try moving the `mavenCentral()` declaration from `build.gradle` up to `settings.gradle` inside `dependencyResolutionManagement` and enable `FAIL_ON_PROJECT_REPOS`. Confirm that no project-level repository declarations remain.
5. Intentionally add `repositories { mavenCentral() }` back into `build.gradle` and observe the error caused by `FAIL_ON_PROJECT_REPOS`, then remove this declaration again.
6. Run `compileJava` or `test` to verify that the application can actually use the library.

Answer three questions yourself:

- **If `implementation("org.slf4j:slf4j-api:2.0.16")` is already present, why can a “no repositories are defined” error still occur?** Because dependency coordinates and lookup locations are two separate declarations.
- **If `mavenCentral()` is added to `pluginManagement`, will the application automatically download `slf4j-api`?** No; `pluginManagement` is for plugin resolution. Application dependencies still need an effective repository for the project.
- **If a library has been downloaded, does `mavenCentral()` automatically publish your library to Central?** No; publishing has its own configuration along with namespace verification, metadata, and signature requirements.

## 10. Checklist before integrating into CI/CD

| Check | Expected outcome |
| --- | --- |
| Valid DSL syntax | `mavenCentral()` is placed inside a repository block with the proper syntax for `.gradle` or `.gradle.kts` |
| Consistent repository placement | Project-level or settings-level is clearly designed; repository mode is appropriate |
| Separated plugin repositories | Plugins use the sources specified in `pluginManagement` when needed |
| Dependencies have specific GAVs | Verified artifacts/versions are selected and dynamic versions are avoided when reproducibility is required |
| Resolution results verified | `dependencies` and `dependencyInsight` show the right modules/versions on the relevant configurations |
| Controlled artifact sources | Internal mirrors, content filters, and credentials are managed according to project policy |
| Reproducible CI | Uses the Gradle Wrapper, repositories have granted access permissions, and appropriate compile/test steps exist |
| Library quality verification | Cross-check POM, license, provenance, advisories, and release artifacts before use |

## References

- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): `repositories` and `mavenCentral()` syntax.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and `RepositoriesMode`.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): separating repositories, group filtering, and protecting download sources.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): using `dependencies`, `dependencyInsight`, and explaining version selection.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): scope of `pluginManagement.repositories`.
- [Sonatype Central — Search](https://central.sonatype.org/search/): searching and verifying artifact coordinates before adding a dependency.
