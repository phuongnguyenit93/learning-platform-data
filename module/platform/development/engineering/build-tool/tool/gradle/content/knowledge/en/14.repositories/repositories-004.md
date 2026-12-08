# Roles of Maven Central, Google Maven, Internal Repositories, and `mavenLocal` in Gradle

## 1. Why Does a Project Need Multiple Library Repositories?

A Java project rarely uses only code written by its own team. It may depend on logging, JSON, testing, HTTP, Spring, AndroidX libraries, or a company's private modules. Gradle must locate the exact **library coordinates**, fetch metadata to learn dependency relationships, download the corresponding artifacts, and place them onto the classpath of tasks that need them.

The places where Gradle looks for those components are called **repositories**. For libraries published in Maven format, four common sources are:

- **Maven Central:** the major public repository for Java/JVM libraries and related ecosystems.
- **Google Maven:** Google's Maven repository, especially important for Android/AndroidX and certain Google ecosystem components.
- **Internal Maven repository:** an organization-managed repository holding private libraries or acting as a policy-controlled proxy/cache.
- **`mavenLocal()`:** references the Maven repository on the developer's machine, usually under `~/.m2/repository`, useful when testing an artifact just built/published locally.

Do not think of a repository as a **dependency**. A repository is **where to look**, while a dependency is **what to look for**. For example, `org.apache.commons:commons-lang3:3.14.0` is a library's coordinates; `mavenCentral()` instructs Gradle about a source that may hold artifacts matching those coordinates.

Model:

```text
build.gradle / build.gradle.kts
   |
   +--> dependencies { implementation("group:name:version") }
   |
   v
Gradle dependency resolution
   |
   +--> Maven Central         (public libraries)
   +--> Google Maven          (Android/Google artifacts)
   +--> Internal Maven        (private modules or proxy)
   +--> Maven Local           (artifacts installed on this machine)
   |
   v
Metadata + artifact + dependency graph
   |
   v
compileClasspath / runtimeClasspath / testRuntimeClasspath ...
   |
   v
compileJava, test, run, jar, and tasks consuming dependencies
```

This lesson distinguishes the roles of the four repository types, how to configure them in Groovy/Kotlin DSL, lookup order, caching, authentication, build reproducibility, and a diagnostic workflow when a dependency fails to download.

## 2. What Does a Maven Repository Contain? Coordinates and Metadata

A Maven dependency is typically identified by three main components:

```text
group : artifact : version
```

For example:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

- `group`: identifier for the publisher or organization, e.g., `org.apache.commons`.
- `artifact`: module name, e.g., `commons-lang3`.
- `version`: specific version, e.g., `3.14.0`.

Maven repositories typically organize artifacts along a path derived from the coordinates:

```text
org/apache/commons/commons-lang3/3.14.0/
├── commons-lang3-3.14.0.pom
└── commons-lang3-3.14.0.jar
```

This diagram shows the typical layout; a version may also include documentation, source JARs, checksums, or other metadata. The `.pom` file contains project information and can declare accompanying dependencies. Gradle can also use Gradle Module Metadata (`.module`) when provided by the repository and module to express richer variants/attributes than a POM.

**Not every coordinate comes with a primary JAR.** A module may be a BOM, POM-only, or packaged in another format. Gradle resolves dependencies based on metadata, variant requests, and configuration, rather than merely assembling a URL to a `.jar`.

Example of a library with a transitive dependency:

```text
application
   |
   +--> library-A:1.0
          |
          +--> library-B:2.1
```

Gradle needs `library-A`'s metadata to learn it depends on `library-B`, and then locates the required artifact. Thus, a repository is not just a place to download binaries; it is also a **source of information about the dependency graph structure**.

### 2.1. Coordinates Do Not Specify Which Repository Is Used

`implementation("group:name:version")` does not itself contain the URL of Maven Central or an internal repository. Repository selection relies on the build's repository configuration and other policies.

Two modules with identical coordinate syntax can live in two different repositories: `commons-lang3` on Maven Central, while `com.example.internal:pricing-api:1.2.0` may exist only in a company repository. If you forget to declare the appropriate repository, Gradle cannot guess internal URLs on its own.

### 2.2. Maven Repositories Differ from Flat Directory or Ivy Repositories

Gradle also supports other repository types such as Ivy and flat-directory. This lesson focuses on **Maven-format repositories**. Do not equate the term "Gradle has a repository" with "every repository has POMs and the exact same Maven layout".

## 3. Maven Central: Common Source of Public Java/JVM Libraries

Typical declaration in `build.gradle` using Groovy DSL:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Maven Central is a sensible choice for many open-source Java, Kotlin/JVM, testing, and tooling libraries. Gradle can use it to download both direct modules and transitive dependencies declared in metadata.

**Common misconceptions to avoid:**

1. **The Java plugin does not automatically make Maven Central a dependency repository for every project.** A repository must be declared in the project or in settings-level repository policy, or supplied by another configuration.
2. Maven Central does not necessarily contain a company's internal libraries.
3. A library whose group name starts with `com.google` does not automatically mean it resides on Google Maven; verify where the publisher actually releases the artifact.
4. Simply adding `mavenCentral()` does not guarantee a dependency downloads successfully. The name/version might be wrong, network access might be down, or metadata might request an incompatible variant.
5. Maven Central is a **distribution source**, not a substitute for your organization's license review, security risk assessment, and library approval policies.

For general Java libraries, the minimal setup is usually `mavenCentral()` plus declaring dependencies with fixed coordinates. Once resolved successfully, Gradle stores info/artifacts in the local dependency cache so subsequent runs do not necessarily have to re-download every file.

## 4. Google Maven: An Important Source for the Android Ecosystem

Gradle provides a shorthand declaration:

```groovy
repositories {
    google()
    mavenCentral()
}
```

Or in Kotlin DSL:

```kotlin
repositories {
    google()
    mavenCentral()
}
```

`google()` adds the Maven repository hosted by Google. It is especially important for Android builds because many AndroidX artifacts and Android-related components are published there.

Example AndroidX dependency in **an Android module that has applied an appropriate Android plugin**:

```kotlin
dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
}
```

The snippet above is a **dependency illustration**, not a standalone `build.gradle.kts` runnable with the plain Java plugin. To compile an Android app, you need the Android Gradle Plugin (AGP), Android SDK, Android configuration, and a compatible environment. **Simply adding `google()` to a Java project does not turn it into an Android project.**

### 4.1. Google Maven and Maven Central Complement Each Other

In an Android build, you may need:

- AndroidX/Google components published on Google Maven.
- General Java/JVM libraries from Maven Central.
- Private company modules from an internal repository.

Therefore, many Android builds use both `google()` and `mavenCentral()`. Ordering and filtering policies should reflect which repositories actually host which module groups, rather than guessing solely from group names.

### 4.2. What About Android Plugins?

**The repository used to download plugins does not necessarily match the repository used to download application libraries.** The Android Gradle Plugin has its resolution mechanism in the plugin configuration area. For example, `settings.gradle.kts` in an Android build might declare:

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}
```

- `pluginManagement.repositories` serves looking up plugins requested via the `plugins` DSL.
- `dependencyResolutionManagement.repositories` serves regular project dependencies under settings policy.
- `gradlePluginPortal()` is the common repository for Gradle plugins released via the Plugin Portal; it is **not** an alias for `mavenCentral()`.
- Do not assume `mavenCentral()` in `dependencyResolutionManagement` will automatically resolve a Gradle plugin not found in plugin repositories.

For projects using only built-in core plugins such as `java` or `application`, Gradle does not need to download those core plugins as external plugins from Maven Central.

## 5. Internal Maven Repositories: Private Libraries and Organizational Control Points

An organization may maintain a Maven repository using artifact management systems such as Artifactory, Nexus, or a Maven-compatible repository service. Common roles:

1. **Distributing private libraries:** `com.example.internal:auth-client:2.4.0` or non-public modules.
2. **Upstream proxy/cache:** reduces direct hits to external sources, supports network regulations, and limits reliance on public service availability.
3. **Security and license governance:** enforces library approval policies, artifact provenance, and version restrictions.
4. **Environment separation:** snapshot repositories for test builds, release repositories for published artifacts.
5. **Centralized access control:** uses tokens, service accounts, or SSO depending on the system.

An internal repository may store only private artifacts, or store private artifacts while also proxying Maven Central. Hence **"internal repository" does not necessarily mean "no public libraries"**; that depends on how the repository system is configured.

### 5.1. Example of Declaring an Authenticated Maven Repository

This snippet is a **Groovy DSL configuration illustration**, using a hypothetical URL and group. Do not copy a fake URL into a real build without a corresponding repository:

```groovy
repositories {
    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.org/maven/releases')

        credentials {
            username = providers.environmentVariable('REPO_USER').orNull
            password = providers.environmentVariable('REPO_TOKEN').orNull
        }

        content {
            includeGroup 'com.example.internal'
        }
    }

    mavenCentral()
}
```

Meaning:

- `url` is the internal Maven repository URL provided by the operations team.
- `credentials` reads authentication info from environment variables instead of placing secret usernames/tokens directly inside the Git repository.
- `content { includeGroup ... }` tells Gradle to look up only the organization's private group in this repository.
- `mavenCentral()` continues to serve public modules.

If the repository requires authentication and `REPO_USER` or `REPO_TOKEN` is missing, resolution may fail with an authentication error. On real systems, environment variable names, HTTP authentication methods, and access rights must follow operational documentation. **Never print tokens to logs for diagnosis**.

Some repositories use header tokens instead of username/password, or require credentials keyed by repository name. Gradle has dedicated APIs for HTTP header credentials. Do not assume every internal repository uses Basic Authentication. Choose the mechanism supported by the server and permitted by your organization.

### 5.2. Snapshots and Releases

Internal Maven repositories often enforce different policies for two artifact types:

- **Release:** published stable version, e.g., `2.4.0`. The contents of published coordinates should remain immutable.
- **Snapshot:** in-development version, e.g., `2.5.0-SNAPSHOT`, which can be updated repeatedly and is therefore less reproducible than releases.

If using snapshots, understand metadata update policies and cache TTLs for changing modules. Do not build a product release system requiring strict reproducibility on top of artifacts whose contents silently change under the same version.

### 5.3. Content Filtering Does Not Replace Authentication

Group filtering tells Gradle which repository should be queried, but does not grant access if the server forbids it. Conversely, having a valid token does not mean Gradle should look up **every** group in the private repository. The two mechanisms serve two purposes:

- Authentication/authorization: who is allowed to read artifacts.
- Content filtering/routing: which group's artifacts should be looked up in which repository.

They should be designed together when a company manages both internal repositories and public sources.

## 6. `mavenLocal()`: Local Machine Maven Repository, Not Gradle's Cache

Example:

```groovy
repositories {
    mavenLocal()
    mavenCentral()
}
```

`mavenLocal()` allows Gradle to search for artifacts in the **user's local Maven repository**, typically at `~/.m2/repository`. This is where Maven installs artifacts via `mvn install` and where Gradle can also publish an artifact via `publishToMavenLocal` if the project uses the `maven-publish` plugin.

Do not confuse three locations:

| Location / Mechanism | Role |
| --- | --- |
| `~/.m2/repository` / `mavenLocal()` | Local Maven repository containing installed/published artifacts |
| `~/.gradle/caches` | Gradle's cache holding dependencies, metadata, and build data |
| `build/libs` | Artifacts produced by a project after tasks such as `jar` |

Simply having a JAR file inside `build/libs` **does not mean** the library is in `mavenLocal()`. For another project to resolve it by Maven coordinates via `mavenLocal()`, the artifact and its corresponding metadata/coordinates must be published/installed into the local Maven repository.

### 6.1. When Is `mavenLocal()` Useful?

Suppose you are developing two separate repositories:

- Project `library` is building `com.example.training:math-utils:1.0.0`.
- Project `application` needs to test this version immediately before the library is published to the internal repository.

A workflow might be:

1. Build `library` with Gradle.
2. Use `maven-publish` and `publishToMavenLocal` to install the artifact with Maven coordinates into the machine's local repo.
3. In `application`, enable `mavenLocal()` and declare `implementation 'com.example.training:math-utils:1.0.0'`.
4. Run the application build to test the new library.
5. Once finished, publish the library officially and remove reliance on the local repository so CI can build too.

`mavenLocal()` is a **convenient local development mechanism**, not a default repository that should appear in every build. Local artifacts can differ between machine A and machine B, causing "works on my machine, fails on CI" errors.

### 6.2. Build Reproducibility Risks

If a developer's machine has a modified `com.example.training:math-utils:1.0.0` artifact while CI fetches the version with the same coordinates from the internal repository, the two builds can end up using **different contents**. This is particularly hard to detect because both report the exact same `group:artifact:version`.

Therefore:

- Do not enable `mavenLocal()` unconditionally in builds meant for CI/releases.
- Enable it explicitly via a project property only when needed for local development.
- Restrict which groups Maven Local is allowed to serve.
- Use release versions and dependency verification/locking where appropriate.
- Do not treat "artifact found locally" as proof that the artifact is approved by the organization.

### 6.3. Configuring Maven Local on Demand

Example in `settings.gradle`:

```groovy
dependencyResolutionManagement {
    repositories {
        if (providers.gradleProperty('useMavenLocal').orNull == 'true') {
            mavenLocal {
                content {
                    includeGroup 'com.example.training'
                }
            }
        }

        mavenCentral()
    }
}
```

Normal run:

```bash
./gradlew build
```

Run when intentionally wanting to use local artifacts for the allowed group:

```bash
./gradlew build -PuseMavenLocal=true
```

`mavenLocal()` is placed before `mavenCentral()` in this example because the user **intentionally wants to test the local build first** for the filtered group. Do not accidentally place it first for all groups and all environments. When using centralized settings, avoid declaring a conflicting repository list in subprojects.

## 7. Repository Order: How Does Gradle Search the List?

When multiple Maven repositories are declared, **order and content filters matter**. Gradle does not arbitrarily stitch together files from all repositories to assemble a single complete module.

Simplified model:

```text
Request: com.example.internal:billing-client:2.0.0
        |
        v
Is Repo 1 allowed to serve this group?
        | No -> skip
        | Yes
        v
Look up metadata / module version
        | Not found -> try next repository if eligible
        | Found
        v
Use the matching repository that supplied metadata to fetch artifacts
        |
        v
Build dependency graph and classpath
```

A very important point is that **Gradle generally binds artifacts to the repository where it found the module's metadata**. If metadata is found in repo A but the required artifact is missing in repo A, do not assume Gradle will automatically fetch the missing piece from repo B as a seamless fallback.

Situations to watch out for:

- Two repositories publish **the same coordinates** with different contents.
- A proxy repository has stale metadata or partially synced artifacts.
- An internal repository returns `401 Unauthorized`/`403 Forbidden` rather than "module does not exist".
- A repository has an `includeGroup` filter so a group is never queried there.
- A private group name is also published on a public repository, creating a dependency confusion risk if routing is loose.

For internal modules, do not merely place the private repository first and trust that is enough protection. Use **exclusive content** or centralized repository policies so a group of coordinates is routed **only to the trusted source**.

### 7.1. Distinguishing `content` and `exclusiveContent`

`content { includeGroup(...) }` on a repository says: "This repository should only be queried for matching groups." However, that **does not automatically forbid** other repositories from serving the same group.

`exclusiveContent` expresses a stricter relationship: a set of modules may only be looked up in the designated repository. Groovy DSL example inside a valid `repositories` block:

```groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = 'trustedCompany'
                url = uri('https://repo.example.org/maven/releases')

                credentials {
                    username = providers.environmentVariable('REPO_USER').orNull
                    password = providers.environmentVariable('REPO_TOKEN').orNull
                }
            }
        }

        filter {
            includeGroup 'com.example.internal'
        }
    }

    mavenCentral()
}
```

This is an **illustrative** configuration: URL, credentials, and group must be replaced for your organization. With this policy, `com.example.internal` is routed exclusively to the company repository instead of falling back to Maven Central if the private repo misses it.

The trade-off is intentional: if the private repo is unavailable, builds using the internal group will fail rather than **silently switching to an untrusted repository**. In enterprise environments, that is usually the desired behavior.

### 7.2. "Order" Does Not Control All Versions

If multiple dependencies request different versions of the same module, Gradle must still apply version conflict resolution rules, variant matching, and constraints. Repository order determines where modules are looked up; it does not mean "whichever version sits in the first repository always overrides every dependency constraint".

For instance, when `library-A` requests `commons-lang3:3.12.0` and `library-B` requests `commons-lang3:3.14.0`, Gradle resolves the version across the dependency graph, rather than naively picking the first repository.

## 8. Where Should Repositories Be Declared in Gradle?

The three most commonly confused locations are:

| Configuration Block | What It Serves | Typical Location |
| --- | --- | --- |
| Project `repositories { ... }` | Project dependencies such as `implementation` and `testImplementation` | `build.gradle` or `build.gradle.kts` |
| `dependencyResolutionManagement { repositories { ... } }` | Centralized dependency repository policy for projects | `settings.gradle` or `settings.gradle.kts` |
| `pluginManagement { repositories { ... } }` | Repositories for resolving plugins declared via `plugins` | `settings.gradle` or `settings.gradle.kts` |

Another area is **`buildscript.repositories`**, meant for dependencies placed on the build script's classpath via the traditional `buildscript` mechanism. It differs from application code repositories. When using the modern `plugins` DSL, prefer configuring plugin resolution in `pluginManagement` rather than mixing repository types.

### 8.1. Centralizing Dependency Repositories in Settings

Example `settings.gradle` for a Java project:

```groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'repository-demo'

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` lets the project **reject separate dependency repository declarations in subprojects** when a centralized policy is active. This makes library ordering/sources more consistent and prevents plugins or subprojects from silently adding repositories outside the approved list.

Once this policy is chosen, **do not keep adding `repositories { mavenCentral() }` to project `build.gradle` files**. It can be treated as a policy violation and fail the build.

Other modes allow varying flexibility. For small projects, a single `repositories` block in `build.gradle` can suffice; for multi-project builds or organizations with security policies, centralizing in settings is usually easier to govern.

### 8.2. Plugin Repositories Do Not Automatically Apply to Runtime Dependencies

Example settings using external plugins:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        google()
        mavenCentral()
    }
}
```

It does **not** guarantee `implementation 'org.apache.commons:commons-lang3:3.14.0'` will be found. You still need regular dependency repositories in the project or `dependencyResolutionManagement`.

Conversely, having only `dependencyResolutionManagement { repositories { mavenCentral() } }` does not mean Gradle knows to look up all external plugins on Maven Central. Those are two separate resolution pipelines.

A plugin can create dependencies and tasks after being applied, but that still does not turn plugin repositories into repositories for all application dependencies.

## 9. Runnable Hands-On Lab: Java 17 Using a Library from Maven Central

This exercise uses **Gradle Groovy DSL**, Java 17, and `commons-lang3` from Maven Central. The goal is to observe repository resolution with a tiny application, without needing an Android SDK or an internal repository.

### 9.1. File Tree

```text
repository-demo/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

**`settings.gradle`:**

```groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'repository-demo'

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

**`build.gradle`:**

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

**`src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String input = "gradle repositories";
        System.out.println(StringUtils.capitalize(input));
    }
}
```

### 9.2. Running the Program

A compatible JDK 17 or configured toolchain provisioning is required. Gradle needs Internet access when `commons-lang3:3.14.0` is not yet cached and no suitable repository proxy is present.

If the project does not yet have a Gradle Wrapper, use an installed compatible Gradle version to generate the Wrapper once:

```bash
gradle wrapper
```

Then on Linux/macOS:

```bash
./gradlew -q run
```

On Windows PowerShell:

```powershell
.\gradlew.bat -q run
```

Stdout **printed by `Main.main`** when the dependency resolves and the build succeeds:

```text
Gradle repositories
```

`-q` reduces Gradle logs; environment notices, if any, are not application output. Note that `StringUtils.capitalize` only capitalizes the first character of the string rather than converting every word to Title Case; therefore `gradle repositories` becomes `Gradle repositories`.

Without `mavenCentral()` in the appropriate settings/project block and without the dependency supplied via another mechanism, compile or run tasks requiring this dependency will fail to resolve `commons-lang3`.

### 9.3. Inspecting the Dependency Graph

Run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

- `dependencies` displays the dependency graph for the selected configuration.
- `dependencyInsight` shows why the module was pulled into the configuration and any relevant version/variant selection.
- These commands **do not replace** running the application or checking compilation output.

To see details on how Gradle attempts to resolve dependencies:

```bash
./gradlew --info compileJava
```

`--info` logs can contain useful details about resolution, artifact downloads, or why tasks were skipped. Content and verbosity vary by Gradle version and cache state; do not assume logs always print a specific download URL.

### 9.4. Testing Cache and Offline Mode

After one successful resolution, try:

```bash
./gradlew --offline -q run
```

If all required dependencies and related Gradle data are already in the local cache, the command can run without contacting remote repositories. If required artifacts, metadata, or plugins are missing, `--offline` may fail.

**`--offline` does not mean Gradle switches to `mavenLocal()`.** It only instructs Gradle not to access network sources during dependency resolution. Whether Maven Local is checked still depends on the repository configuration.

If you suspect stale metadata, `--refresh-dependencies` asks Gradle to re-verify dependency status according to its mechanisms:

```bash
./gradlew --refresh-dependencies compileJava
```

This option **does not guarantee re-downloading every byte of every JAR** when Gradle can verify the cached artifact is still valid. It also cannot fix wrong URLs, authentication permissions, or incorrect dependency coordinates.

## 10. Equivalent Kotlin DSL Example for Centralized Repositories

A new project using Kotlin DSL can choose:

**`settings.gradle.kts`:**

```kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "repository-demo"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

**`build.gradle.kts`:**

```kotlin
plugins {
    application
}

application {
    mainClass.set("demo.Main")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The same `src/main/java/demo/Main.java` from Section 9 will run via `./gradlew -q run` and print `Gradle repositories`. Key differences:

- Groovy DSL uses `id 'application'` and `implementation 'group:name:version'`.
- Kotlin DSL uses `application` inside `plugins` (core plugin accessor) and `implementation("group:name:version")`.
- Kotlin DSL typically uses `.set(...)` for properties like `mainClass` and `languageVersion`.

Both share the exact same Gradle repository, dependency configuration, and task model. **Do not create both `settings.gradle` and `settings.gradle.kts` with conflicting configurations and expect Gradle to merge them.** Choose one consistent DSL per settings/build file across the project.

## 11. Testing Internal Repositories and Maven Local Without Breaking Standard Builds

The Java exercise in Section 9 uses only Maven Central, making it an appropriate baseline. When extending it to use private libraries, proceed in order:

1. Identify the library's `group:artifact:version` coordinates and official repository.
2. Verify the internal repository has the corresponding metadata/artifacts and that the build user has read access.
3. Add the internal repository in centralized settings policy, without putting secrets into source code.
4. Restrict the internal group using content filters or exclusive routing where needed.
5. Declare the dependency in the subproject.
6. Run `dependencyInsight` or `dependencies` and then run a real build.
7. Only when testing an unpublished artifact, enable `mavenLocal()` conditionally.
8. Before merging/CI/releasing, re-run with a configuration **without Maven Local**.

### 11.1. A Way to Publish an Artifact to Maven Local

In a **separate library project**, use the `maven-publish` plugin:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.training'
version = '1.0.0'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
```

This is an **illustrative build file for a separate library project**, not something to copy into the application project in Section 9. `MavenPublication` must be in scope in the plugin DSL; if your IDE/build script lacks the implicit import, add `import org.gradle.api.publish.maven.MavenPublication` at the top of the file.

Once the library project has Java code and complete configuration:

```bash
./gradlew publishToMavenLocal
```

Gradle creates the Maven publication (including required metadata) in the user's Maven Local repository. The default artifact name is usually derived from the project name and can be configured. For example, if the module name is set to `math-utils`, group `com.example.training`, and version `1.0.0`, the consuming coordinates are:

```text
com.example.training:math-utils:1.0.0
```

The application project must declare `mavenLocal()` and the corresponding dependency in the appropriate scope. If the artifact version/name differs from what was published, resolution will still fail even though the Maven Local directory contains some files.

**Do not confuse `publishToMavenLocal` with `publish` to a remote repository.** Publishing to an internal repository is a separate workflow requiring `publishing.repositories` and appropriate credentials.

## 12. Repositories for Consuming Dependencies Differ from Repositories for Publishing Artifacts

When a build needs to **download** libraries, configure repositories for dependency resolution:

```groovy
repositories {
    mavenCentral()
}
```

When a project needs to **publish** artifacts to a private repository, the `maven-publish` plugin uses a different configuration:

```groovy
publishing {
    repositories {
        maven {
            name = 'internalReleases'
            url = uri('https://repo.example.org/maven/releases')

            credentials {
                username = providers.environmentVariable('REPO_USER').orNull
                password = providers.environmentVariable('REPO_TOKEN').orNull
            }
        }
    }
}
```

This snippet illustrates the **publishing configuration** of a project that applies `maven-publish`; the URL and environment variables are examples and must be replaced with valid details. It does not mean the application is configured to **read** dependencies from that URL.

Four easily confused concepts:

| Purpose | Configuration / Command |
| --- | --- |
| Download dependencies for Java code | `repositories` or `dependencyResolutionManagement.repositories` |
| Download external plugins | `pluginManagement.repositories` |
| Publish artifacts to remote Maven | `publishing.repositories` + publish task |
| Publish artifacts to Maven Local | `publishToMavenLocal` from `maven-publish` |

If a team has a read-only "releases" repository, publishing to it will still be rejected; write and read permissions are two independent policies.

## 13. Security, Reliability, and Reproducibility

Using multiple repositories is not just a performance concern. It also affects **dependency provenance**, security, and the ability to rebuild the exact same artifacts.

### 13.1. Dependency Confusion

One risk is an attacker publishing a public module with the same group/artifact as an internal library or a name an organization assumed was private-only. If a build is allowed to search public repositories for internal groups, it may pick the unwanted source under certain conditions.

Countermeasures:

- Use tightly governed internal groups.
- Use `exclusiveContent` or equivalent routing policies for private modules.
- Do not treat repository order as the sole defense.
- Authenticate and authorize internal repositories properly.
- Use dependency verification, verify checksums/signatures where appropriate, and control published artifacts.

### 13.2. Never Expose Credentials

Avoid:

```groovy
// Insecure: illustrates behavior to avoid.
credentials {
    username = 'real-account'
    password = 'secret-in-git'
}
```

Instead, use environment variables, secure Gradle properties, or CI platform credential management. Never print secret values in logs, issues, or build reports. Also do not assume putting a token into the repository's committed `gradle.properties` is "safe" just because Gradle can read it.

For CI, tokens should have least-privilege scopes and an appropriate rotation lifecycle. If a command only needs to read dependencies, do not grant artifact publishing permissions.

### 13.3. Pinning Dependencies and Controlling Sources

- Prefer specific versions, e.g., `3.14.0`, when reproducibility is needed and the library has been vetted.
- For dynamic versions like `1.+` or changing modules/snapshots, understand TTLs and the impact of metadata changing over time.
- Use dependency locking when you want to control the exact versions selected for configurations.
- Use dependency verification/checksums if the organization needs to verify artifact integrity.
- Never overwrite the same release version with different contents: unchanged coordinates with different hashes cause caches and builds to diverge.
- Restrict which repository sets are allowed to supply content and govern repository list changes via code review.

**Version pinning is necessary but not sufficient.** If the same coordinates can be fetched from multiple sources with inconsistent contents, pinning versions alone still risks using different artifacts. Hence repository policies and origin verification are critical.

## 14. Caching, Offline Mode, and Differences Between Machines

Gradle has multiple caches:

| Mechanism | What It Holds | Does It Replace Repository Declarations? |
| --- | --- | --- |
| Dependency cache in `~/.gradle/caches` | Resolved metadata/artifacts, data needed to avoid re-downloading | Not the project's official source configuration |
| Build cache | Cacheable task outputs | Not a Maven repository |
| Configuration cache | Compatible configuration/graph state | Not a Maven repository |
| Maven Local `~/.m2/repository` | Locally installed/published artifacts in Maven layout | Only used when `mavenLocal()` is declared |
| Remote Maven repository | Artifacts/metadata published by the repository | Resolution source when configured and reachable |

A dependency already downloaded into Gradle's cache can be reused without hitting the network under appropriate conditions. This **does not prove the origin repository is currently operational**. When testing a clean build, CI or a cache-free environment provides different evidence than a laptop that has built the project many times.

`--refresh-dependencies` is not a command to "wipe all caches". `--offline` does not force Gradle to use Maven Local. `clean` generally deletes project outputs, **not the entire Gradle dependency cache**. Understand each mechanism before using an option for diagnosis.

### 14.1. Why Does a Build Work on a Laptop but Fail on CI?

Common causes:

1. The laptop has `mavenLocal()` with an unpublished artifact that CI lacks.
2. The laptop already cached the dependency; CI needs to access the remote repository but is blocked by the network.
3. Credentials exist only on the personal machine and have not been configured as CI secrets.
4. Internal URLs are reachable only over VPN or inside the corporate network.
5. The build script declares repositories in a subproject while CI settings use `FAIL_ON_PROJECT_REPOS`.
6. Snapshot/changing versions changed and the machines have different caches.
7. A repository or filter only permits certain groups, while the dependency requests a different group.

Do not rush to "fix" this by enabling `mavenLocal()` everywhere. Determine whether the fault lies in **coordinates, repository, permissions, network, metadata, cache, or Java/Gradle version**.

## 15. Systematic Dependency Resolution Troubleshooting

When Gradle reports `Could not resolve ...` or `Could not find ...`:

### Step 1 — Read the Coordinates Carefully

Verify `group:artifact:version` and the configuration using it. A typo in `commons-lang3` or an unpublished version will fail even when Maven Central is working.

### Step 2 — Locate Where Repositories Are Declared

Check whether the project uses:

- `settings.gradle` with `dependencyResolutionManagement`.
- `build.gradle` of the specific subproject, if policy allows.
- `pluginManagement` if the error actually involves a plugin.
- `publishing.repositories` only if the error occurs during publishing.

Do not edit `pluginManagement.repositories` to fix a `runtimeClasspath` error when the issue is in dependency repositories.

### Step 3 — Inspect Filters and Order

If a private group is filtered by `exclusiveContent`, it will not be queried on Maven Central. Ensure the internal repository has that module. If multiple repositories share similar modules, inspect routing policies and metadata.

### Step 4 — Distinguish Authentication Errors from Not-Found Errors

| Indicator | What to Inspect |
| --- | --- |
| `401 Unauthorized` | Missing, wrong, or expired credentials |
| `403 Forbidden` | Account lacks granted permissions, server policy |
| `404 Not Found` | URL, coordinates, or module/version missing at queried source |
| Timeout/DNS/TLS error | Network, proxy, certificates, or server |
| `Could not find group:module:version` | Missing/wrong repository, metadata, group/version, or filter |
| Missing artifact/POM | Incomplete repository publication or metadata pointing to missing file |
| Plugin not found | Check `pluginManagement.repositories` and plugin ID/version, not just dependency repositories |

HTTP codes are important signals, yet you must read the full message and actual URL. Not every 403 is fixed by changing a password; it could be repository permissions, a firewall, or server policy.

### Step 5 — Use Diagnostic Commands

In the `repository-demo` project from Section 9:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew --info compileJava
./gradlew --refresh-dependencies compileJava
```

`--info` often has useful data though it can be verbose; focus on the failing dependency/module. If a detailed error trace is needed, try `--stacktrace` after narrowing down the issue.

### Step 6 — Verify Without Relying on Maven Local

If a build only passes when `mavenLocal()` is added, check whether the library has been published to the repository used by CI/releases. Re-run with `mavenLocal()` disabled to avoid validating only the personal machine's environment.

## 16. Common Configuration Errors

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `implementation(...)` cannot find a Java library | Missing suitable repository or wrong coordinates | Check Maven Central/proper URL, group/artifact/version |
| AndroidX not found | Missing `google()` in the right dependency repository | Add Google Maven in settings/project per policy |
| AGP/external plugin fails to resolve | Plugin repository not properly configured | Check `pluginManagement.repositories` |
| Build reports project repositories are forbidden | Settings uses `FAIL_ON_PROJECT_REPOS` while project still declares `repositories` | Move repos to settings, remove duplicate declarations |
| `401` on private repository | Missing/wrong credential environment variables | Check secrets and access rights; do not print tokens |
| Internal group queried on public repository | Missing exclusive routing/filter | Use `exclusiveContent`/repository policy |
| Laptop resolves, CI fails | Using Maven Local or personal cache | Publish officially; disable Maven Local in CI |
| Snapshot dependency suddenly changes behavior | Same coordinates can swap artifacts per snapshot policy | Pin releases; control changing module/TTL |
| `--offline` fails | Required artifacts/metadata not yet cached | Build online first or supply approved sources |
| `clean` does not re-download dependencies | `clean` deletes project outputs, not the dependency cache | Understand caches; refresh only when justified |
| First repository has POM but lacks JAR | Incomplete repository contents | Fix publication/proxy; do not expect stitching JARs from another repo |
| `publishToMavenLocal` finished, yet app cannot see module | Missing `mavenLocal()`, wrong coordinates, or wrong publication | Check group/artifact/version and consumer config |
| Added Maven Central to `pluginManagement`, yet `implementation` still fails | Wrong repository type declared | Use dependency repositories |
| Placed a JAR under `build/libs`, yet dependency fails to resolve | Output JAR was not published under Maven coordinates | Publish/install or declare explicit file dependency if appropriate |
| Company repo returns 403 | Insufficient permissions, read access not granted | Request access per process; do not fix with hardcoded tokens |

## 17. Practice Exercises

**Exercise A — Distinguishing repository roles.** Given four hypothetical modules: a public Java logging library, AndroidX, `com.example.internal:auth-sdk`, and an unpublished locally built artifact, state which repository should be used for each. Explain why Maven Central and Google Maven often appear together in an Android build.

**Exercise B — Running an app using Maven Central.** Create the project from Section 9, run `./gradlew -q run`, and verify stdout `Gradle repositories`. Then run `dependencies --configuration runtimeClasspath` and locate the `commons-lang3` coordinates in the graph.

**Exercise C — Testing offline.** After a successful online build, run `./gradlew --offline -q run`. If it succeeds, explain the cache's role. If it fails, identify which dependency/plugin is missing. Do not infer that offline automatically uses Maven Local.

**Exercise D — Centralizing repositories.** Try adding `repositories { mavenCentral() }` to the example's `build.gradle` while `settings.gradle` uses `FAIL_ON_PROJECT_REPOS`. Observe the error message and fix it by removing the misplaced declaration.

**Exercise E — Preparing an internal repository.** Write a repository block with a fake URL, credentials from environment variables, and `content { includeGroup 'com.example.internal' }`. Explain why real tokens must never go into Git. Only run against real repositories you are authorized to use.

**Exercise F — Conditional Maven Local.** Create a `math-utils` library, publish it to Maven Local using `maven-publish`, and try consuming it via its coordinates. Run the app with and without `-PuseMavenLocal=true` to see the difference.

**Exercise G — Repository order and provenance.** Suppose repos A and B both publish `com.example.internal:core:1.0.0` with different contents. Why is simply changing repository order a weak safeguard? Propose exclusive routing and release version governance.

**Exercise H — Troubleshooting.** A build returns `401 Unauthorized` when downloading `com.example.internal:client:2.0.0`. Distinguish this issue from `Could not find` caused by an unpublished version; list checks you can perform without exposing tokens.

### Self-Check Questions

1. How do repositories and dependencies differ?
2. How does `group:artifact:version` help Gradle identify what to look up?
3. What kinds of libraries is Maven Central suited for? Is it automatically enabled by the Java plugin?
4. When is `google()` typically needed, and why is the Java plugin alone insufficient to build Android?
5. Can an internal repository act as a proxy for Maven Central?
6. What mechanism does `mavenLocal()` point to? Is it `~/.gradle/caches`?
7. How does `publishToMavenLocal` differ from the `jar` task?
8. If two repositories hold the same coordinates with different artifacts, why can builds become non-reproducible?
9. What does `exclusiveContent` add beyond `content { includeGroup ... }`?
10. Why should `pluginManagement.repositories` and `dependencyResolutionManagement.repositories` be kept separate?
11. How does `FAIL_ON_PROJECT_REPOS` help enforce policy?
12. How do `--offline`, `--refresh-dependencies`, and `clean` address three different problems?
13. How do you distinguish a 401/403 error from a non-existent version error?
14. Why should CI never depend on an artifact that only exists in a developer's Maven Local?
15. When should dependency locking and dependency verification be used?

**Key takeaway:** **Maven Central** serves most public Java/JVM libraries; **Google Maven** adds required Android/Google artifacts; **internal repositories** govern private libraries, proxies, and organizational policies; and **`mavenLocal()`** is mainly for testing locally installed artifacts. Always distinguish dependency download repositories, plugin download repositories, and artifact publishing repositories; tightly manage ordering and group filtering, keep credentials out of source, pin versions, and verify builds without relying on caches or personal Maven Local state.
