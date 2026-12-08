# Sharing a Version Catalog Across Projects and Builds in Gradle

## 1. Goals and Boundaries to Remember

A **version catalog** in Gradle gathers aliases for commonly used libraries, plugins, bundles, and versions. For example, instead of repeatedly writing `"org.apache.commons:commons-lang3:3.17.0"`, multiple modules can use `libs.commons.lang3` from a single `gradle/libs.versions.toml` file.

However, the word “sharing” carries two different meanings:

- **Across projects within the same Gradle build**: `:app`, `:lib`, `:api`... belong to the same `settings.gradle(.kts)`. They share the catalog registered by the **build's Settings**; the standard `gradle/libs.versions.toml` file is automatically imported by Gradle as `libs`.
- **Across different builds**: `buildSrc`, an included build such as `build-logic`, or two independent Git repositories. They have **their own Settings**, and therefore **do not automatically inherit** the main build's version catalog. You must import the same TOML file into each build's Settings, or publish the catalog as a Maven/Ivy artifact and import it by coordinate.
- **Across release systems**: an organization-wide catalog can have its own version such as `com.acme.build:company-catalog:1.0.0`. Each consumer build picks the catalog version and repository to fetch it; updating the upstream catalog does not automatically change the version pinned in consumers.

**In essence:** a catalog is **a place to describe requested versions and dependency coordinates**, not a mechanism to enforce the final resolved version. Dependency constraints, BOMs/platforms, locking, conflict resolution, repositories, and the Gradle Wrapper each retain their own roles.

This lesson moves from a runnable multi-project build with Java 17 to `buildSrc`, included builds, distributing catalogs via Maven, plugin aliases, TOML limitations, and a QA checklist.

## 2. Structure and Usage of a Catalog

A typical TOML catalog has four sections:

| Section | Purpose | Reference in Gradle |
| --- | --- | --- |
| `[versions]` | Names a version. | `libs.versions.commonsLang3` |
| `[libraries]` | Alias mapping to module `group:name:version`. | `libs.commons.lang3` |
| `[bundles]` | Groups multiple library aliases. | `libs.bundles.text` |
| `[plugins]` | Plugin ID and requested plugin version. | `libs.plugins.versionsReport` |

**Valid TOML file — `gradle/libs.versions.toml`:**

```toml
[versions]
commonsLang3 = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }

[bundles]
text = ["commons-lang3"]
```

The TOML inline table at `commons-lang3 = { ... }` is written **on a single line**, obeying TOML syntax rules. The split group/name form is also valid if replacing a single entry:

```toml
[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version = "3.17.0" }
```

These two snippets are **alternatives** for the same alias; do not place both in one file. Gradle converts alias `commons-lang3` into an accessor typically shaped like `libs.commons.lang3`. With a camelCase alias like `commonsLang3`, the accessor is typically `libs.commonsLang3`.

In a Kotlin DSL build script, a project with a Java plugin can write:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

In Groovy DSL:

```groovy
dependencies {
    implementation libs.commons.lang3
}
```

Both issue a dependency request for Commons Lang3. **A catalog does not automatically add `implementation` to every module**: whichever project needs a dependency must declare it. And **a catalog does not automatically create a repository**: `mavenCentral()` or an appropriate repository is required in the build itself to resolve external modules.

## 3. First Scope: One Multi-Project Build, One Catalog

Suppose the project is:

```text
shared-catalog-lab/
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/lib/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
```

The `gradle/libs.versions.toml` file sits in the **root build**, without separate copies in `app` or `lib`. It uses the content from section 2.

### 3.1. Settings Defines the Projects

**`settings.gradle.kts`:**

```kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "shared-catalog-lab"
include(":lib", ":app")
```

Do not declare `create("libs") { from(files("gradle/libs.versions.toml")) }`. Gradle **automatically recognizes** the root build's `gradle/libs.versions.toml` file as catalog `libs`. Manually re-importing `libs` in the same Settings can cause a name collision.

**Maven Central here serves module dependencies**, not external plugins. Since the example only applies core Java/Application plugins, no external Gradle plugin needs to be downloaded.

### 3.2. Library Project Uses an Alias From the Catalog

**`lib/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(libs.commons.lang3)
}
```

The `java-library` plugin creates `implementation` and tells Gradle which artifacts/variants the library exposes. Code in `:lib` uses Commons Lang3 internally in its implementation; its public API in this example only returns `String`, so there is no need to expose Commons Lang3 via `api`.

**`lib/src/main/java/demo/lib/Greeting.java`:**

```java
package demo.lib;

import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return StringUtils.capitalize("shared") + " catalog";
    }
}
```

### 3.3. Application Project Uses a Project Dependency

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

dependencies {
    implementation(project(":lib"))
}
```

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.lib.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
```

`implementation(project(":lib"))` is a **project dependency**, not a GAV pulled from the catalog. It connects app to lib's variants/artifacts within the same build. Commons Lang3 is a runtime dependency of lib, so it participates in app's runtime graph via appropriate metadata.

If app also directly uses `StringUtils` in its own code, you can add `implementation(libs.commons.lang3)` in app. That is still the same shared alias, yet the dependency is only added to app when app explicitly declares it.

### 3.4. Running and Exact Output

From root with a Gradle Wrapper and a Gradle/JDK environment compatible with Java 17:

```bash
./gradlew projects
./gradlew :lib:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:compileJava
./gradlew -q :app:run
```

**Stdout of the Java program at `:app:run`:**

```text
Shared catalog
```

`StringUtils.capitalize("shared")` returns `"Shared"`. If the Gradle Wrapper is missing but Gradle is already installed on the machine, you can generate it with `gradle wrapper` and then use the Wrapper; on Windows replace `./gradlew` with `gradlew.bat`.

The first run requires internet access to fetch Commons Lang3 from Maven Central or the artifact must already be in the Gradle cache; `./gradlew -q` reduces logs without changing the Java code.

### 3.5. Kotlin DSL and Groovy DSL Can Share the Same TOML

Replace settings with **`settings.gradle`**:

```groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
rootProject.name = 'shared-catalog-lab'
include 'lib', 'app'
```

**`lib/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
dependencies {
    implementation libs.commons.lang3
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
}
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
application {
    mainClass = 'demo.app.Main'
}
dependencies {
    implementation project(':lib')
}
```

The TOML and the two Java files **remain unchanged**. When practicing, pick only one build script flavor per location; do not mix Groovy syntax into Kotlin DSL.

### 3.6. What “Sharing” Really Means in a Multi-Project Build

When changing the Commons Lang3 version in the catalog:

- Modules **using the matching alias** will request the new version when Gradle reconfigures.
- Modules declaring literal GAV strings or a different catalog **do not change automatically**.
- The catalog does not add the library to projects that lack `implementation(libs.x)`.
- The selected version may differ from the requested version due to transitive dependencies/constraints in the graph.
- All projects belonging to **the same build** share visibility of the catalog's aliases imported by Settings.

## 4. Second Scope: buildSrc Does Not Automatically Inherit the Catalog

`buildSrc` is a special build containing build logic that Gradle automatically compiles and puts on the main build's buildscript classpath. It sits under root on disk, yet **has its own Settings/configuration**.

Directory tree:

```text
shared-catalog-lab/
├── gradle/libs.versions.toml
├── settings.gradle.kts
└── buildSrc/
    ├── settings.gradle.kts
    └── build.gradle.kts
```

Without an import, `libs.commons.lang3` in `buildSrc/build.gradle.kts` will be an unresolved reference: the main build's catalog **does not appear automatically** in buildSrc.

### 4.1. Importing TOML Into buildSrc's Settings

**`buildSrc/settings.gradle.kts`:**

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }

    repositories {
        mavenCentral()
    }
}
```

The reference `../gradle/libs.versions.toml` is resolved relative to **buildSrc's Settings**, so it steps up one directory from `buildSrc` and into the main build's `gradle` directory. `create("libs")` is valid here because it is **a separate build**, not a duplicate declaration in main Settings.

**`buildSrc/build.gradle.kts` — standalone illustration:**

```kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation(libs.commons.lang3)
}
```

This setup demonstrates that the catalog is present inside `buildSrc` after importing. In real projects, `buildSrc` commonly uses `kotlin-dsl`, `groovy-gradle-plugin`, or convention plugin code; that is a separate build-logic topic. If `buildSrc` needs to download external Gradle plugins, it also needs plugin repositories for **`buildSrc` itself**.

**Groovy equivalent — `buildSrc/settings.gradle`:**

```groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('libs') {
            from(files('../gradle/libs.versions.toml'))
        }
    }
    repositories {
        mavenCentral()
    }
}
```

**`buildSrc/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}
dependencies {
    implementation libs.commons.lang3
}
```

### 4.2. Precompiled Script Plugins Have Specific Limitations

A precompiled script plugin in `buildSrc/src/main/kotlin/my-convention.gradle.kts` cannot use `plugins { alias(libs.plugins.somePlugin) }` like a normal project build script. That plugin must have its implementation on the build-logic classpath and be applied by an appropriate plugin ID inside the `plugins` block.

Inside build logic bodies, you can access the catalog via the target Project's `VersionCatalogsExtension` when needed:

```kotlin
// Illustrative snippet placed inside a Kotlin convention plugin body;
// not a standalone project build script.
import org.gradle.api.artifacts.VersionCatalogsExtension

val catalog = extensions.getByType(VersionCatalogsExtension::class.java)
    .named("libs")

dependencies {
    add("implementation", catalog.findLibrary("commons-lang3").get())
}
```

`findLibrary("commons-lang3")` is the alias lookup API; `.get()` here unwraps the Provider from the catalog's `Optional`. The target project must have the `implementation` configuration (for example, `java` or `java-library` already applied); it cannot be applied arbitrarily to any project.

**Important:** “`buildSrc` has imported the catalog” and “a precompiled script plugin is allowed to use aliases in its `plugins` block” are **two different things**.

## 5. Third Scope: Included Build / Composite Build

An included build declared via `includeBuild("build-logic")` has Settings, repositories, and version catalogs **independent** of the main build. Even if the main build has `gradle/libs.versions.toml`, the included build does not inherit it automatically.

Example:

```text
shared-catalog-lab/
├── settings.gradle.kts
├── gradle/libs.versions.toml
└── build-logic/
    ├── settings.gradle.kts
    └── build.gradle.kts
```

In **main settings.gradle.kts**, alongside the primary configuration, add:

```kotlin
includeBuild("build-logic")
```

**`build-logic/settings.gradle.kts`:**

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
    repositories {
        mavenCentral()
    }
}

rootProject.name = "build-logic"
```

**`build-logic/build.gradle.kts` — standalone demo:**

```kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation(libs.commons.lang3)
}
```

This is just a small Java library build to verify the import, **not yet a plugin build**. If you want `build-logic` to provide convention plugins, you need to configure plugin development/registrations accordingly.

Groovy Settings for the included build:

```groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('libs') {
            from(files('../gradle/libs.versions.toml'))
        }
    }
    repositories {
        mavenCentral()
    }
}
rootProject.name = 'build-logic'
```

Included builds **do not automatically share** catalogs, `pluginManagement`, repositories, or dependency versions with the main build. `includeBuild` composes builds so Gradle can coordinate dependency substitution/plugins/task relationships; it **does not** merge their Settings.

When the actual layout places `build-logic` in a different directory, adjust the relative path so it points accurately to the TOML. Avoid hardcoding personal absolute paths.

## 6. Two Ways to Share Across Independent Repositories

### 6.1. Sharing Files Through Source Control

In a monorepo containing multiple builds, you can place a single TOML in a stable location and have each build call `from(files("relative/path"))` in its own Settings. With independent Git repositories, files can be synced via Git workflows/submodules or controlled CI.

The advantage is simplicity with no artifact registry needed; the drawback is that **updating the file in repository A does not automatically update repository B**. Paths like `../shared-catalog` only work when the environment/CI genuinely guarantees that checkout layout.

### 6.2. Publishing a Catalog as a Maven/Ivy Artifact

Across many independent repositories, a more common pattern is a dedicated build managing the version catalog, publishing a `.toml` artifact with a stable GAV, and consumers importing it in Settings. Each consumer pins a catalog version to upgrade on its own testing and release cadence.

This is **a way to distribute a catalog**, not a replacement for repositories holding Java libraries: the catalog artifact needs its own download location, while each module still needs repositories to fetch actual dependencies.

## 7. Creating and Publishing a Catalog With the version-catalog Plugin

A dedicated catalog repository has the structure:

```text
company-catalog/
├── settings.gradle.kts
├── build.gradle.kts
└── gradle/
    └── libs.versions.toml
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "company-catalog"
```

**`gradle/libs.versions.toml`:**

```toml
[versions]
commonsLang3 = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }

[bundles]
text = ["commons-lang3"]
```

### 7.1. Producer Kotlin DSL

**`build.gradle.kts`:**

```kotlin
plugins {
    id("version-catalog")
    id("maven-publish")
}

group = "com.acme.build"
version = "1.0.0"

catalog {
    versionCatalog {
        from(files("gradle/libs.versions.toml"))
    }
}

publishing {
    publications {
        create<MavenPublication>("catalog") {
            from(components["versionCatalog"])
        }
    }
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-catalogs")
        }
    }
}
```

The URL above is an **illustrative address**, not a real endpoint; only run publish after replacing it with an authorized repository and configuring secure credentials/CI secrets.

- `version-catalog` provides `catalog { versionCatalog { ... } }` and the `versionCatalog` component.
- `maven-publish` provides `MavenPublication` and publishing tasks.
- `from(files(...))` loads the TOML into the **publishing plugin's catalog extension**, not re-registering a catalog in the main build's Settings.
- `group` + project name `company-catalog` + `version` yields the default GAV `com.acme.build:company-catalog:1.0.0`, unless you override the publication's `artifactId`.
- `publishing.repositories` specifies the **upload target**; consumers need `dependencyResolutionManagement.repositories` to **download** the artifact.

Commands:

```bash
./gradlew generateCatalogAsToml
./gradlew publish
```

`generateCatalogAsToml` generates the catalog TOML output managed by the plugin; `publish` pushes the publication to the configured repository. You must verify the real repository, version, and credentials; without a valid server, this publish example **cannot run to completion**. What matters here is **how to configure it** and the artifact it produces.

### 7.2. Producer Groovy DSL

**`settings.gradle`:**

```groovy
rootProject.name = 'company-catalog'
```

**`build.gradle`:**

```groovy
plugins {
    id 'version-catalog'
    id 'maven-publish'
}

group = 'com.acme.build'
version = '1.0.0'

catalog {
    versionCatalog {
        from(files('gradle/libs.versions.toml'))
    }
}

publishing {
    publications {
        catalog(MavenPublication) {
            from components.versionCatalog
        }
    }
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-catalogs')
        }
    }
}
```

An alternative is defining aliases programmatically inside `catalog.versionCatalog` of the publishing plugin. However, if you want to both use the catalog in the main build and publish it, **keeping TOML as a single source of truth** is usually easier to audit than declaring the same aliases in two places.

## 8. Consumer Importing a Published Catalog in Settings

Suppose repository `service-app` does not have a `gradle/libs.versions.toml` file. It can consume the published catalog under the name `libs`.

**`settings.gradle.kts`:**

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-catalogs")
        }
        mavenCentral()
    }
    versionCatalogs {
        create("libs") {
            from("com.acme.build:company-catalog:1.0.0")
        }
    }
}

rootProject.name = "service-app"
```

`from("com.acme.build:company-catalog:1.0.0")` tells Gradle to fetch the **catalog artifact** from repositories in `dependencyResolutionManagement` and generate accessors for this build. After importing:

```kotlin
// build.gradle.kts
plugins {
    id("java")
}

dependencies {
    implementation(libs.commons.lang3)
}
```

If the catalog artifact has not been published, has the wrong GAV, lacks credentials, or lacks a repository, the consumer fails during import; diagnose the root cause instead of patching `implementation` with fake GAVs.

**Groovy `settings.gradle`:**

```groovy
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-catalogs')
        }
        mavenCentral()
    }
    versionCatalogs {
        create('libs') {
            from('com.acme.build:company-catalog:1.0.0')
        }
    }
}
rootProject.name = 'service-app'
```

Groovy build script:

```groovy
plugins {
    id 'java'
}
dependencies {
    implementation libs.commons.lang3
}
```

### 8.1. If the Consumer Already Has a Local libs.versions.toml

When a consumer has `gradle/libs.versions.toml`, Gradle **already creates** the `libs` catalog. Do not add another `create("libs")` for the published catalog. Use a different name, such as `orgLibs`:

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-catalogs")
        }
        mavenCentral()
    }

    versionCatalogs {
        create("orgLibs") {
            from("com.acme.build:company-catalog:1.0.0")
        }
    }
}
```

Then:

```kotlin
dependencies {
    implementation(orgLibs.commons.lang3)
}
```

This lets the **local catalog** (`libs`) and the **organization catalog** (`orgLibs`) coexist side by side. However, the two catalogs **do not automatically share `version.ref`** or requested versions: duplicates must be governed intentionally.

## 9. Importing TOML From a File Outside the Standard Directory

If a build has no `gradle/libs.versions.toml` or wants to add a newly named catalog, declare it in Settings:

**Kotlin:**

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("toolsLibs") {
            from(files("gradle/tools.versions.toml"))
        }
    }
}
```

**Groovy:**

```groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('toolsLibs') {
            from(files('gradle/tools.versions.toml'))
        }
    }
}
```

The file path here is resolved in the context of **the current build's** Settings. Another build wanting to import this file must supply its own valid path. Never assume `../gradle` is always the main root if builds are checked out differently.

### 9.1. The “One from, One File” Rule

According to Gradle, a catalog builder can call `from(...)` **only once**. When using `files(...)`, it must point to **a single file**.

**Wrong — do not use in a real build:**

```kotlin
versionCatalogs {
    create("combinedLibs") {
        from(files("gradle/a.versions.toml"))
        from(files("gradle/b.versions.toml"))
    }
}
```

Correct approaches: use **two differently named catalogs**, **merge into one TOML** before importing, or use the builder API to add entries after the single import.

**Two catalogs in the same build:**

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("toolsLibs") {
            from(files("gradle/tools.versions.toml"))
        }
        create("testLibs") {
            from(files("gradle/test.versions.toml"))
        }
    }
}
```

The standard `libs` catalog at root can still exist at the same time. To prevent name collisions, choose clear scoped names like `toolsLibs`, `testLibs`, `orgLibs`.

### 9.2. No Cross-Catalog Includes in TOML

You cannot write a `version.ref` inside `tools.versions.toml` that automatically points to `[versions]` of `libs.versions.toml`. Catalogs are **independent**.

If you must share a version across multiple catalogs, you can:

- Share **one TOML catalog** when no hard boundary is required.
- Keep each catalog self-contained and verify consistency in CI.
- Import a published catalog and intentionally supplement/override entries via the builder API.
- Read shared properties and call `version(...)` into each catalog in Settings if you have a data governance process.

Avoid thinking that calling `from` twice merges two files: Gradle intentionally forbids a single builder from importing multiple sources that way.

## 10. Overriding Versions in a Consumer Build

A build consuming a published catalog can change a version alias **only within its own catalog instance**:

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("orgLibs") {
            from("com.acme.build:company-catalog:1.0.0")
            version("commonsLang3", "3.17.0")
        }
    }
}
```

This snippet is the `versionCatalogs` part in Settings; when actually importing a Maven artifact, appropriate `repositories` are required as in section 8.

`commonsLang3` is a **version alias**; it is not the library alias `commons-lang3`. Library entries using `version.ref = "commonsLang3"` will pick up the overridden requested version. Entries specifying versions inline are not changed automatically.

Groovy:

```groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('orgLibs') {
            from('com.acme.build:company-catalog:1.0.0')
            version('commonsLang3', '3.17.0')
        }
    }
}
```

Overriding **does not modify** the published artifact and **does not force** the final resolved version when the graph still has constraints/conflicts. Within a team, each override should have a rationale, tests, and a plan to return to the standard version.

## 11. Plugin Aliases: Sharing Information Without Sharing Plugin Repositories

Besides libraries, TOML can contain plugin aliases:

```toml
[versions]
versionsPlugin = "0.52.0"

[plugins]
versionsReport = { id = "com.github.ben-manes.versions", version.ref = "versionsPlugin" }
```

**Kotlin build.gradle.kts:**

```kotlin
plugins {
    alias(libs.plugins.versionsReport)
}
```

**Groovy build.gradle:**

```groovy
plugins {
    alias(libs.plugins.versionsReport)
}
```

This is an **external plugin illustration**, not part of the runnable Java 17 setup in section 3. It requires a published plugin ID/version, a compatible Gradle Wrapper, and a valid plugin repository.

Remember:

- Catalog `[plugins]` stores **plugin ID/version**, **not** the repository Gradle uses to download the plugin.
- `pluginManagement.repositories` must be properly configured for external plugins.
- Catalog plugin aliases **cannot be used directly inside the Settings plugins block/settings plugins**.
- In the `plugins` block of **precompiled script plugins**, you cannot apply `alias(libs.plugins...)` identically to regular projects. You must put the plugin implementation on the build-logic classpath and apply its ID.
- Core plugins like `java` and `application` can be used directly via `id("java")` with no external plugin version.

## 12. Where Do Catalogs Differ From Dependency Platforms/BOMs?

When teams need to standardize dependencies, many confuse version catalogs with Maven BOMs or Gradle Java platforms.

| Version Catalog | Platform/BOM |
| --- | --- |
| Manages aliases and **requested** versions in Settings/TOML. | Publishes **dependency constraints** for the dependency graph. |
| Helps projects write clear dependency coordinates consistently. | Can align/bound resolved versions in the graph when declared. |
| Does not automatically add libraries to non-declaring projects. | Projects must declare `platform(...)` or corresponding platform dependency. |
| Does not guarantee the final version always matches TOML. | Constraint strength depends on platform/constraint type, e.g., enforced vs ordinary. |
| Can publish the catalog as a TOML artifact. | Can publish a platform component via the platform plugin/model. |

Example configuration referencing a hypothetical platform:

```kotlin
dependencies {
    implementation(platform("com.acme:java-platform:1.0.0"))
    implementation(libs.commons.lang3)
}
```

`com.acme:java-platform:1.0.0` is only an **illustrative coordinate**, not guaranteed to exist. Do not copy this into the Java demo before an actual platform artifact exists.

**Rule:** the catalog clarifies “what we want to use and what version is requested”; dependency resolution, constraints, locking, verification, repositories, and platforms decide “what is actually fetched, from where, and whether it is accepted”.

## 13. Diagnosing With Gradle Commands

### 13.1. Multi-Project Demo

```bash
./gradlew --version
./gradlew projects
./gradlew :lib:dependencies --configuration compileClasspath
./gradlew :lib:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew -q :app:run
```

Expectations:

1. `projects` lists `:lib` and `:app`.
2. Commons Lang3 appears in `:lib`'s dependency graph via alias.
3. `:app` has project dependency `:lib`, and the runtime graph pulls in Commons Lang3 transitively.
4. `:app:run` prints exactly `Shared catalog`.
5. `dependencyInsight` explains requested/selected versions when conflicts arise; it is not the sole tool for identifying repository URLs.

With Java 17, to compile manually **when a valid JAR is already present** at `third-party/commons-lang3-3.17.0.jar`:

```bash
mkdir -p out
javac -cp third-party/commons-lang3-3.17.0.jar -d out lib/src/main/java/demo/lib/Greeting.java
javac -cp out -d out app/src/main/java/demo/app/Main.java
java -cp "out:third-party/commons-lang3-3.17.0.jar" demo.app.Main
```

On Windows, use `;` instead of `:` in the `java -cp` classpath. Stdout:

```text
Shared catalog
```

The `javac` commands above do not download libraries: they only run when the JAR has already been prepared. This illustrates the distinction between **a catalog as Gradle metadata** and **an actual file classpath for javac/java**.

### 13.2. buildSrc/Included Build

In the main build, `./gradlew help` can trigger `buildSrc`. To inspect dependencies of an independent included build:

```bash
./gradlew -p build-logic dependencies --configuration runtimeClasspath
```

Condition: the `build-logic` layout matches the example in section 5 and Gradle recognizes it as a separate build; use `build-logic/settings.gradle.kts` to determine how its own catalog is imported.

Do not run `./gradlew :buildSrc:dependencies` as if `buildSrc` were a `:buildSrc` subproject of the main build. `buildSrc` is a special build, not automatically added to `include(":...")`.

### 13.3. Published Catalog

Before declaring a release complete, verify the producer publication GAV, TOML, and uploaded repository. On the consumer side, check that `settings.gradle(.kts)` imports the right coordinate, uses a readable repository, does not create a duplicate `libs`, and generates the expected aliases.

To compare whether two builds use the same version catalog, inspect **catalog version coordinates** or the TOML source and check the **resolved dependency graph**; do not merely compare `libs.x` accessor names.

## 14. Common Errors Table

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Unresolved reference: libs` in buildSrc | `buildSrc` does not auto-import the main catalog. | Add import in `buildSrc/settings.gradle.kts`. |
| `Unresolved reference: libs` in included build | Included build has its own Settings. | Import TOML or published catalog in the included build's Settings. |
| Duplicate `libs` creation in main build | Default `gradle/libs.versions.toml` exists and `create("libs")` was also called. | Remove the duplicate declaration or name the new catalog `orgLibs`. |
| `from(...)` called twice error | One builder importing multiple sources. | Only one `from` per builder; split catalogs or merge TOML. |
| Catalog file path does not exist | Wrong relative path from the configured build's Settings. | Check exact directory/checkout layout. |
| Published catalog import fails with not found | Not published, wrong GAV, repo, or credentials. | Check publication and `dependencyResolutionManagement.repositories`. |
| Alias exists but library still not found | Catalog specifies coordinates; it does not add the library repository. | Add proper module repository, check actual version. |
| Plugin alias cannot be found | Wrong plugin repository/mapping/version. | Check `pluginManagement.repositories` and plugin ID/version. |
| Precompiled script plugin `plugins` block fails on alias | Precompiled script plugin DSL limitation. | Use plugin ID and build-logic dependency classpath. |
| `version.ref` in second catalog not recognized | Catalogs are independent and do not cross-reference. | Provide the version alias in that catalog itself or use builder injection. |
| Two projects share catalog yet select different versions | Different dependency graphs, constraints, or platforms. | Run `dependencyInsight` and inspect graphs. |
| TOML fails to parse | Multi-line inline table, bad brackets, duplicate aliases. | Write valid TOML with single-line inline tables. |
| Catalog published successfully yet old consumer unchanged | Consumer still pins the old catalog version. | Release a new version and update the GAV in consumers. |
| CI differs from laptop | Different Gradle Wrapper, credentials, network, checkout, or cache. | Pin Wrapper, check permissions, run clean CI. |

## 15. Team Implementation Workflow

1. Determine scope: **one multi-project build** only needs `gradle/libs.versions.toml`; **multiple builds** need separate imports or publishing.
2. Pick a single source of truth for entries, preferring TOML with clear Git history.
3. Name aliases meaningfully; avoid ambiguous accessors, collisions, or unnecessary extra catalogs.
4. For `buildSrc` and `build-logic`, import the TOML file inside each build's **own Settings**; do not assume main Settings propagates data automatically.
5. Across multiple independent repositories, use a producer applying `version-catalog`/`maven-publish` and release immutable versions cleanly.
6. Each consumer imports the explicit GAV and configures repositories/credentials; never hardcode secrets.
7. If a consumer has a local `libs`, add `orgLibs` instead of re-declaring the same name.
8. Review version overrides so “sharing” never hides unjustified version drift.
9. Run `dependencies`, `dependencyInsight`, compile/test/run tasks, using CI and the Gradle Wrapper.
10. Separate responsibilities: catalogs manage notation; platforms/locking/verification/repository policies manage resolution behavior and provenance.

## 16. Quick Reference

| Goal | Approach |
| --- | --- |
| `:app` and `:lib` in the same build share a catalog | Put `gradle/libs.versions.toml` at root; access `libs.x` in both projects. |
| `buildSrc` uses the main build's catalog | In `buildSrc/settings.gradle(.kts)`: `from(files("../gradle/libs.versions.toml"))`. |
| Included build uses the main build's catalog | In `build-logic/settings.gradle(.kts)`: explicitly import TOML or published catalog. |
| Multiple Git repositories share a versioned catalog | Publish artifact using `version-catalog` and `maven-publish`. |
| Consumer fetches published catalog | Settings `dependencyResolutionManagement.versionCatalogs { create(...) { from("g:a:v") } }`. |
| Consumer already has a local `libs` | Create catalog `orgLibs`; do not create `libs` twice. |
| Separate tools/tests into distinct catalogs | Give each catalog its own name and TOML file. |
| Merge two TOMLs via two `from` calls | Unsupported; merge files or use separate catalogs/builders. |
| Need to enforce resolved versions | Use constraints, platforms/BOMs, or locking; do not rely solely on the catalog. |
| Need matching plugin versions across projects | Use plugin aliases in project build scripts, configure plugin repositories separately. |

**Conclusion:** **Projects in the same build** share catalogs from the build's Settings; **different builds** (including `buildSrc` and included builds) **do not automatically inherit** catalogs. Two sustainable sharing approaches are importing the same TOML into each build or distributing the catalog as a versioned Maven artifact. Either way, remember that a catalog only expresses dependency/plugin requests; artifact sources, actual version selection, and build quality must still be verified independently.

### Official Gradle Documentation

- [Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — aliases, TOML, imports, buildSrc, and publishing.
- [Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html) — managing dependencies in multi-project builds.
- [Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html) — independent scope of included builds.
- [Sharing Build Logic Using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html) — role of buildSrc.
- [Version Catalog Plugin](https://docs.gradle.org/current/userguide/version_catalog_plugin.html) — plugin, component, and catalog publishing tasks.