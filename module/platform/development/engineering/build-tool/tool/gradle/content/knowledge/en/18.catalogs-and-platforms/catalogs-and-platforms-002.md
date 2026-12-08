# Structure of `libs.versions.toml`: `versions`, `libraries`, `bundles`, and `plugins`

## 1. What Problem Does a Version Catalog Solve?

In a Gradle Java project, you can write dependencies directly in multiple `build.gradle` files:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine:5.11.4'
}
~~~

When there are many subprojects, repeating coordinates and versions hurts maintainability: it is easy to mistype `group:name`, forget to bump a version in one module, or lose alignment between plugin and library versions. **Gradle Version Catalog** lets you place a catalog of dependency coordinates, version identifiers, bundles, and plugin IDs in one place, then access them via Gradle-generated accessors.

The standard file of a Gradle build is **`gradle/libs.versions.toml`**. When this file is in the right location under the root build, Gradle automatically imports it as a catalog named **`libs`** and provides type-safe accessors in project build scripts.

~~~text
gradle/libs.versions.toml
    |
    +-- [versions]  -----> libs.versions.<alias>
    +-- [libraries] -----> libs.<alias>
    +-- [bundles]   -----> libs.bundles.<alias>
    +-- [plugins]   -----> libs.plugins.<alias>
~~~

The sections have distinct purposes:
- **`[versions]`:** defines version keys, reusable across multiple library/plugin aliases.
- **`[libraries]`:** maps aliases to external module coordinates (`group:name[:version]`).
- **`[bundles]`:** groups aliases from `[libraries]` into a dependency bundle.
- **`[plugins]`:** declares Gradle plugin IDs and versions for use in `plugins { alias(...) }`.

**Important limits:** A version catalog contains **requested versions**, not locked final versions after conflict resolution. It also does not select repositories, download artifacts on its own, add every library to the classpath automatically, or replace a BOM/platform or dependency locking.

End-of-lesson goal: write valid TOML, use Groovy DSL aliases properly, build a Java 17 app and JUnit test from a catalog, distinguish catalogs from platforms/BOMs, and know how to diagnose TOML, version ref, alias, and plugin scope errors.

**Environment:** examples use Gradle **Groovy DSL** (`build.gradle`/`settings.gradle`), Gradle Wrapper, JDK 17+. On Linux/macOS run `./gradlew`; on Windows PowerShell run `.\gradlew.bat`. Illustrative versions are pinned for reproducibility and should not be assumed to be the latest.

## 2. Where and When Is the TOML File Loaded?

Structure:

~~~text
catalog-lab/
├── settings.gradle
├── build.gradle
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
└── gradlew.bat
~~~

`libs.versions.toml` resides in **`gradle/` of the root build**. That is an important convention: if you place `libs.versions.toml` next to `build.gradle` or rename it `catalog.versions.toml` without explicit import, Gradle **will not automatically create the `libs` catalog** from that file.

Combined template:

~~~toml
[versions]
commons = "3.17.0"
junit = "5.11.4"
pluginUpdates = "0.52.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commons" }
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }

[bundles]
test-api = ["junit-jupiter-api"]

[plugins]
dependency-updates = { id = "com.github.ben-manes.versions", version.ref = "pluginUpdates" }
~~~

In Groovy DSL, a project can use:

~~~groovy
dependencies {
    implementation libs.commons.lang3
    testImplementation libs.bundles.test.api
}
~~~

To apply a plugin alias, use **`plugins {}` in the project script**:

~~~groovy
plugins {
    alias(libs.plugins.dependency.updates)
}
~~~

The two snippets above are **illustrative snippets showing catalog usage**, not a standalone runnable project: plugins are needed to create `implementation`/`testImplementation`, along with repositories and matching Java code. Section 8 provides a **complete project** that can be run and tested.

### 2.1. How Is TOML Different From Groovy?

~~~toml
[versions]
lang = "3.17.0"    # TOML string

[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version.ref = "lang" }

[bundles]
text = ["commons-lang3"]
~~~

- Section names sit inside `[ ]`.
- `key = value` declares data.
- Inline objects use `{ ... }` with comma-separated pairs.
- Lists use `[ ... ]`.
- `#` starts a comment.
- `version.ref = "lang"` is a **TOML dotted key**, not a Gradle command.
- Do not put Groovy statements like `implementation libs.commons.lang3` inside TOML.

Gradle parses the TOML file and generates type-safe accessors. IDEs can suggest alias names and catch typos. If TOML syntax is invalid, the build can fail during configuration before any Java task runs.

## 3. `[versions]`: Naming and Reusing Versions

### 3.1. Declaring Version Strings

~~~toml
[versions]
commons = "3.17.0"
junit = "5.11.4"
junitPlatform = "1.11.4"
myPlugin = "0.52.0"
~~~

The line `junit = "5.11.4"` **does not** automatically add JUnit to the test classpath. It creates a version alias. Specific modules reference it via `version.ref`:

~~~toml
[libraries]
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-engine = { module = "org.junit.jupiter:junit-jupiter-engine", version.ref = "junit" }
~~~

Changing one `junit` version key updates the **version requests** of aliases referencing it. However, when Gradle picks the final selected version, dependency conflicts/constraints/platforms can still influence the outcome.

### 3.2. Required and Rich Versions

A regular version string is treated by Gradle as a required version (constraint semantics), not `strictly`. Rich versions can be declared as follows:

~~~toml
[versions]
stableLine = { strictly = "[3.12,4.0[", prefer = "3.17.0" }

[libraries]
text-core = { module = "org.apache.commons:commons-lang3", version.ref = "stableLine" }
~~~

Common members:
- `require`: requires a version or range; Gradle still resolves all constraints in the graph.
- `strictly`: strict bound; the selected version cannot fall outside that set.
- `prefer`: prefers a version when possible.
- `reject`: excludes versions in the list.
- `rejectAll`: rejects all candidates per rich version semantics.

Another example:

~~~toml
[versions]
safeLine = { require = "[1.4,2.0[", reject = ["1.6.0", "1.6.1"] }
~~~

This is an example of constraint syntax, not a recommended version choice for a specific artifact. When constraints conflict, Gradle can fail resolution rather than silently picking an arbitrary version.

**Do not use `strictly` everywhere to “lock everything”.** Version locking and platforms/BOMs have their own responsibilities; strict constraints are for cases where a real compatibility boundary must be enforced.

### 3.3. Using Version Accessors in Groovy DSL

If the catalog has `commons = "3.17.0"`:

~~~groovy
def requestedVersion = libs.versions.commons.get()
println "Version declared in catalog: " + requestedVersion
~~~

The resulting string here is the **declared version**. It does not prove `runtimeClasspath` actually resolved to that version: to see the selected version, use `dependencyInsight`.

Version accessors are Provider-based; keep them as Providers if an API accepts them without needing eager resolution. Avoid calling `.get()` eagerly at the top level just to turn the catalog into a pile of global strings when lazy wiring is possible.

## 4. `[libraries]`: Ways to Declare Dependency Coordinates

### 4.1. Three Representations for One Module

~~~toml
[libraries]
commons-as-string = "org.apache.commons:commons-lang3:3.17.0"
commons-as-module = { module = "org.apache.commons:commons-lang3", version = "3.17.0" }
commons-as-parts = { group = "org.apache.commons", name = "commons-lang3", version = "3.17.0" }
~~~

These are **three aliases pointing to the same module**, strictly for learning syntax. In a real project, you should have one clear alias rather than three redundant access paths.

Recommended style when versions are shared:

~~~toml
[versions]
commons = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commons" }
~~~

In Gradle Groovy DSL:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation libs.commons.lang3
}
~~~

The name `commons-lang3` in TOML becomes `libs.commons.lang3`. It supplies the coordinate/requested version just like `implementation 'org.apache.commons:commons-lang3:3.17.0'`, while Gradle's final selection and actual artifact still follow dependency resolution rules.

### 4.2. Library Aliases Return a Provider

`libs.commons.lang3` has a type equivalent to `Provider<MinimalExternalModuleDependency>`. In Groovy DSL you can use either:

~~~groovy
dependencies {
    implementation libs.commons.lang3
    // or: implementation(libs.commons.lang3)
}
~~~

There is no need to call `.get()` to add a dependency to `implementation`. Calling `libs.commons.lang3.get()` unwraps the dependency object; it **does not** mean Gradle has downloaded the JAR or resolved all transitive modules.

### 4.3. Libraries Without a Version

TOML allows versionless modules:

~~~toml
[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
~~~

This configuration makes sense when the version comes from a **BOM/platform or another constraint**. If nothing provides a version, the module will fail to resolve. A catalog does not guess the latest version.

### 4.4. What Is Not Stored in `[libraries]`

A TOML version catalog intentionally describes module coordinates and versions. It **does not directly express**:
- Repository URLs, credentials, mirrors.
- Exclusions of a transitive module.
- Classifiers, artifact types (`@aar`/`@zip`).
- Custom capability selection.
- Local `project(':core')` dependencies.
- Java toolchains or compiler flags.
- Task actions or execution order.

Those needs are configured in the Gradle build script or corresponding plugins/APIs. If you need a classifier, Gradle supports the `variantOf(libs.my.lib) { classifier('...') }` pattern at the dependency declaration site; do not invent a fake `classifier` field in TOML.

## 5. `[bundles]`: Grouping Multiple Library Aliases

A bundle creates a **group of dependency requests**, not a new artifact:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-engine = { module = "org.junit.jupiter:junit-jupiter-engine", version.ref = "junit" }

[bundles]
junit = ["junit-jupiter-api", "junit-jupiter-engine"]
~~~

Groovy DSL:

~~~groovy
dependencies {
    testImplementation libs.bundles.junit
}
~~~

Equivalent to adding both aliases to the same dependency scope:

~~~groovy
dependencies {
    testImplementation libs.junit.jupiter.api
    testImplementation libs.junit.jupiter.engine
}
~~~

**A bundle does not:**
- Create a merged JAR.
- Automatically act as a Maven BOM or Gradle platform.
- Force versions across the graph to match, even when entries share a version ref.
- Choose `api`/`implementation`/`runtimeOnly` on its own. The configuration you pass the bundle into decides.
- Enable JUnit Platform, register a Test task, or apply plugins.
- Accept plugin aliases from `[plugins]` as a library bundle.

In practice, a testing bundle can group libraries commonly used together; however, if a module only needs the API, pulling engine/runtime onto the compile classpath is not always optimal. Do not turn a bundle into a “whole company's dependencies” bucket.

### 5.1. The Bundle and BOM Trap

If TOML has aliases `junit-bom` and `junit-jupiter`, a bundle containing both **does not automatically wrap** the BOM item in `platform(libs.junit.bom)`. Gradle simply receives the dependency notations provided by the bundle. To have a BOM enforce constraints, declare `platform(...)` explicitly in your dependency declarations.

### 5.2. Accessor Data Types

`libs.bundles.junit` is a Provider for `ExternalModuleDependencyBundle`. It represents a set of library dependencies; `libs.junit.jupiter.api` is a Provider for one library. Both are different abstractions from a **resolved file collection** or JAR.

## 6. `[plugins]`: Plugin ID and Version

Plugin aliases belong to their own namespace:

~~~toml
[versions]
pluginUpdates = "0.52.0"

[plugins]
dependency-updates = { id = "com.github.ben-manes.versions", version.ref = "pluginUpdates" }
~~~

In the **project's `build.gradle`**:

~~~groovy
plugins {
    alias(libs.plugins.dependency.updates)
}
~~~

`alias(...)` passes a plugin requirement into Gradle's **plugins DSL**. The plugin is resolved via plugin repositories (Gradle Plugin Portal or repositories declared in `settings.gradle -> pluginManagement.repositories`), not by the Java app's `implementation`.

- `libs.plugins.dependency.updates` represents a `PluginDependency` via Provider.
- `libs.commons.lang3` represents a library dependency via Provider.
- Do not write `implementation libs.plugins.dependency.updates` to turn a Gradle plugin into a runtime library.
- Core plugins like `java-library` or `application` are usually applied directly with `id 'java-library'`, needing no version alias.

**Note:** Plugin `com.github.ben-manes.versions` and version `0.52.0` are just syntax examples; if you do not need to check dependency updates, installing this plugin is not required. The complete runnable project in section 8 does not apply any community plugin.

### 6.1. Root `apply false` and Subprojects

In a multi-project build, you can use:

**Root `build.gradle` snippet:**

~~~groovy
plugins {
    alias(libs.plugins.dependency.updates) apply false
}
~~~

**Subproject `build.gradle` snippet:**

~~~groovy
plugins {
    alias(libs.plugins.dependency.updates)
}
~~~

`apply false` in root declares the plugin requirement without applying the plugin to root immediately; subprojects can still apply the plugin when needed. Plugin versions are also subject to classpath/plugin resolution rules; do not mix differing version declarations across root/subprojects and legacy buildscript blocks without a clear design.

### 6.2. Catalog Plugin Aliases Cannot Be Used in `settings.gradle`

Gradle does not support using a `[plugins]` alias generated from a version catalog inside **settings files or settings plugins** in the same way as project `plugins {}`. If you need a plugin at the settings level, configure `pluginManagement`/settings plugins via the appropriate API rather than copying `alias(libs.plugins...)` from a build script and expecting it to work.

### 6.3. Plugin Versions Differ From Library Versions

A plugin and a library with similar names do not automatically share a release train. Share a `version.ref` only when the ecosystem's official documentation calls for it. For plugin aliases, current Gradle uses the required plugin version; rich plugin version specs like `strictly`/`prefer`/`reject` carry deprecation/warnings in newer documentation.

## 7. Alias Normalization and Naming Pitfalls

The name `junit-jupiter-api` in TOML becomes accessor `libs.junit.jupiter.api`. That is an actual rule, not something defined by the Java plugin.

| TOML alias | Type-safe accessor in Groovy DSL |
| --- | --- |
| `commons-lang3` | `libs.commons.lang3` |
| `junit-jupiter-api` | `libs.junit.jupiter.api` |
| `junit-platform-launcher` | `libs.junit.platform.launcher` |
| `ktor-client-core` | `libs.ktor.client.core` |
| `guava` | `libs.guava` |
| `dependency-updates` in `[plugins]` | `libs.plugins.dependency.updates` |
| `junit` in `[bundles]` | `libs.bundles.junit` |
| `commons` in `[versions]` | `libs.versions.commons` |

Hyphens `-` or underscores `_` create hierarchical accessor paths; camelCase names help avoid certain subgroup clashes.

### 7.1. Two Aliases Generating the Same Accessor

For example, two similar names:

~~~toml
[libraries]
someAlias = { module = "org.example:a", version = "1.0" }
some-alias = { module = "org.example:b", version = "1.0" }
~~~

Gradle may report an accessor name clash when they normalize to the same access path. Rename the aliases to two distinct names like `firstAlias` and `secondAlias`. Do not merely swap hyphens and still end up with the same accessor.

### 7.2. Parent-Child Accessors

For example, if `[versions]` has both `jackson` and `jackson-databind`, the `libs.versions.jackson` node can become a subgroup accessor. Gradle documentation permits calling `libs.versions.jackson.asProvider()` to retrieve the parent node's version if you cannot rename the alias. In a catalog you maintain yourself, collision-free names are usually easier to maintain.

### 7.3. Reserved Names

Certain names such as `extensions`, `class`, and `convention` are reserved. For **library aliases**, `bundles`, `versions`, and `plugins` cannot be used as the first subgroup. For instance, `versions-dependency` is invalid; `dependency-versions` or `versionsDependency` are alternative naming choices.

Use consistent, meaningful names (ecosystem + artifact), such as `junit-jupiter-api` and `commons-lang3`, rather than `util` or `latest`.

## 8. Complete Lab: Java 17, Commons Lang, and JUnit

This lab declares all four TOML sections and uses library aliases and a bundle in a real runnable Java 17 application. The plugin alias is **declared but not applied** in the main execution path, because core Java plugins suffice for the example.

### 8.1. Project Structure

~~~text
gradle-catalog-lab/
├── settings.gradle
├── build.gradle
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java
~~~

Prerequisites: a Gradle Wrapper compatible with Java 17, a JDK 17 installed or suitable toolchain provisioning, and internet access or Maven Central cache to download libraries. If the Wrapper is absent, use an installed Gradle to run `gradle wrapper` and commit the Wrapper files.

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-catalog-lab'
~~~

No manual TOML import is needed because Gradle auto-discovers `gradle/libs.versions.toml`.

### 8.3. `gradle/libs.versions.toml` — Complete

~~~toml
[versions]
commons = "3.17.0"
junit = "5.11.4"
junitPlatform = "1.11.4"
pluginUpdates = "0.52.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commons" }

junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-engine = { module = "org.junit.jupiter:junit-jupiter-engine", version.ref = "junit" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher", version.ref = "junitPlatform" }

[bundles]
junit = ["junit-jupiter-api", "junit-jupiter-engine"]

[plugins]
dependency-updates = { id = "com.github.ben-manes.versions", version.ref = "pluginUpdates" }
~~~

Here:
- `commons` is used by library `commons-lang3`.
- `junit` is shared between Jupiter API and engine.
- `junitPlatform` supplies a Launcher version compatible with JUnit 5.11.4.
- Bundle `junit` uses two aliases from `[libraries]`.
- Plugin alias `dependency-updates` exists but **does not enable the plugin automatically**.
- Repositories are not declared in TOML; they go in `build.gradle`.

### 8.4. `build.gradle` — Complete

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation libs.commons.lang3

    testImplementation libs.bundles.junit
    testRuntimeOnly libs.junit.platform.launcher
}

application {
    mainClass = 'demo.App'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Rationale for each part:
1. `application` sets up the Java project and `run` task without external plugins.
2. `mavenCentral()` is the **download source** for libraries. Catalogs do not hold URLs.
3. The Java toolchain requires JDK 17.
4. `libs.commons.lang3` adds Commons Lang to the main classpath.
5. `libs.bundles.junit` adds Jupiter API and engine to test dependencies.
6. `libs.junit.platform.launcher` supplies the JUnit Platform launcher at test runtime.
7. `useJUnitPlatform()` selects JUnit Platform to execute `@Test`.

### 8.5. `src/main/java/demo/App.java`

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        return "Catalog OK: " + StringUtils.capitalize("gradle");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

`App.java`/package matches the directory path. `StringUtils.capitalize("gradle")` produces `"Gradle"`, so program stdout is predictable.

### 8.6. `src/test/java/demo/AppTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

public final class AppTest {
    @Test
    void messageUsesCatalogDependency() {
        assertEquals("Catalog OK: Gradle", App.message());
    }
}
~~~

This is a real JUnit 5 test with `@Test`, not a method missed by the runner. `testImplementation` holds API/engine, `testRuntimeOnly` holds the Launcher, and the Test task is configured for JUnit Platform.

### 8.7. Running the Lab

~~~bash
./gradlew run --quiet
./gradlew test
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
~~~

**Exact stdout of the Java application with `run --quiet` (ignoring other Gradle logs if present in your environment):**

~~~text
Catalog OK: Gradle
~~~

`./gradlew test` should finish successfully if the environment and libraries/Gradle are compatible. **There is no fixed stdout from JUnit tests**, because Gradle renders task states/progress depending on its version and may report `UP-TO-DATE`. To inspect test results, check the report generated by the Test task.

`dependencies` shows the graph for a **resolvable configuration**, letting you verify the app's `runtimeClasspath` and `testRuntimeClasspath`. `dependencyInsight` shows the final version and selection reason for a module instead of looking only at the version ref.

### 8.8. Applying the Plugin Alias (Optional Extension)

After running the lab successfully, replace the `plugins` block with:

~~~groovy
plugins {
    id 'application'
    alias(libs.plugins.dependency.updates)
}
~~~

Then try:

~~~bash
./gradlew tasks --all
~~~

The new plugin alias must be resolved via plugin repositories; if the Plugin Portal or plugin version is unreachable in your environment, this optional step may fail. It is **not required** for the Java app and JUnit test of the lab.

## 9. One Catalog Used Across Multiple Subprojects

Suppose:

~~~text
multi-project/
├── settings.gradle
├── gradle/libs.versions.toml
├── core/build.gradle
└── app/build.gradle
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'multi-project'
include 'core', 'app'
~~~

If the TOML file is in the default location, both `:core` and `:app` can use `libs`.

**`core/build.gradle` snippet:**

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation libs.commons.lang3
}
~~~

**`app/build.gradle` snippet:**

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
    testImplementation libs.bundles.junit
}
~~~

These are only snippets explaining catalog scope; to run them, add repositories in the proper scope, Java sources, and `application.mainClass`.

**Distinction:** A catalog shares **names and coordinates**; it does not automatically add Commons Lang to every subproject. Each project decides whether to call `api`/`implementation`/`testImplementation`. `api`/`implementation` is determined by the Java Library plugin for exposing dependencies to consumer compile/runtime; the catalog does not control API exposure.

### 9.1. Using Centralized Repositories

In `settings.gradle`, you can configure:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
~~~

If `FAIL_ON_PROJECT_REPOS` is enabled, do not declare `repositories { mavenCentral() }` in project `build.gradle` files because the policy will reject it. This is a **repository management mechanism**, not part of the four TOML sections.

### 9.2. Do Not Confuse Plugin Repositories With Library Repositories

- `pluginManagement.repositories` in settings: source for resolving plugin IDs/markers.
- `dependencyResolutionManagement.repositories` or project `repositories`: source for resolving libraries.
- `publishing.repositories`: upload destination for artifacts, not where dependencies are downloaded for compilation.

Catalog aliases do not replace these three scopes.

## 10. Catalogs Differ From BOMs/Platforms: Two Complementary Mechanisms

The module context is **Catalogs and platforms**, so we must distinguish the two concepts:

| Criterion | Version Catalog | BOM / Gradle Platform |
| --- | --- | --- |
| Contents | Dependency aliases, version requests, bundles, plugin IDs | Constraints/version alignment for modules |
| Usage | `libs.<alias>`, `libs.bundles.*`, `libs.plugins.*` | `platform(...)`, `enforcedPlatform(...)` |
| Guarantees selected version? | No; conflict resolution can pick another | Constraints influence resolution; enforced platform has stronger semantics |
| Brings code onto classpath itself? | No; requires declaration on a configuration | Typically a platform provides constraints, not JARs |
| Groups multiple libraries? | `[bundles]` groups aliases | A BOM manages version constraints, not a bundle of JARs |
| Serves as Gradle plugin alias? | Yes, `[plugins]` | Does not replace plugin declarations |

**A catalog is an address book. A platform/BOM is a set of version rules for the graph. Dependency locking records selected versions to improve reproducibility.**

### 10.1. BOM With Versionless Library Aliases

You can write TOML:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
~~~

In a project with Maven Central:

~~~groovy
dependencies {
    testImplementation platform(libs.junit.bom)
    testImplementation libs.junit.jupiter
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Explanation:
- `libs.junit.bom` only supplies the BOM's Maven coordinate; you must use `platform(...)` to apply constraints.
- `libs.junit.jupiter` has no version. When the BOM is imported in the same dependency resolution context, constraints from the BOM can provide the version for the module.
- This illustrative snippet omits the Test launcher if your Gradle/JUnit setup needs it; it is not a complete replacement for the lab in section 8.
- A bundle containing `junit-bom` **does not automatically wrap** that dependency with `platform(...)`.

### 10.2. A Catalog Version Does Not Force Conflict Resolution

Suppose the catalog has `example-core = ...:1.2.0`, while another module requests `...:core:1.5.0`. Gradle can pick `1.5.0` if graph constraints/version selection allow it. Thus `libs.versions.example.get()` only tells you the declared value, not the selected version.

If the project requires reproducibility:
- Choose BOM/platform constraints when dependencies follow a release train.
- Use dependency locking when resolved versions must be recorded.
- Use rich version constraints when specific versions are banned or compatibility boundaries exist.
- Use dependency verification and repository policies for trust/integrity.

Never treat a bundle or a catalog version line as a promise that “every machine is guaranteed to resolve that exact version”.

## 11. Upgrading Versions and Checking Actual Results

A version catalog change requires checking impacts across compile/runtime/test:

1. Verify the new version is compatible with the Gradle Wrapper, JDK, and plugin ecosystem.
2. Update the exact `[versions]` key or the version inside the library alias.
3. Run `./gradlew test` and the project's integration tasks.
4. Inspect `dependencies` / `dependencyInsight` for the relevant configurations.
5. If locks are used, update lock state according to the build's workflow.
6. Check runtime behavior and release notes before releasing.

**Never simply edit the version in TOML and conclude the dependency has been upgraded.** If a library alias is unused by a project, it does not affect the classpath. If a stronger platform/constraint determines the selected version, the result can also differ from the version in TOML.

## 12. Defining Additional Catalogs Outside the Default File

A build can have multiple version catalogs by purpose, though most projects should start with **one `libs.versions.toml`** to avoid scattering accessors/versions.

Suppose:

~~~text
gradle/
├── libs.versions.toml
├── tools.versions.toml
└── test-libs.versions.toml
~~~

In **`settings.gradle`**:

~~~groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('tools') {
            from(files('gradle/tools.versions.toml'))
        }
        create('testLibs') {
            from(files('gradle/test-libs.versions.toml'))
        }
    }
}
~~~

As a result, projects gain `tools` and `testLibs` accessors; the default `libs` still comes from the default file.

**Error:** calling `from(...)` twice for the same catalog. A `VersionCatalogBuilder` accepts only one import source via `from(...)`. To add entries, use builder methods like `version(...)`, `library(...)`, or a separate catalog—do not combine two `from` calls into the same catalog.

Example of overriding a version after import:

~~~groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('sharedLibs') {
            from(files('gradle/shared.versions.toml'))
            version('commons', '3.17.0')
        }
    }
}
~~~

This snippet requires `gradle/shared.versions.toml` to exist and contain the relevant alias/ref. Projects will call `sharedLibs.<alias>`; it does not automatically become `libs.<alias>`.

### 12.1. `buildSrc` Is a Separate Build

`buildSrc` **does not automatically inherit** the main build's catalog. To use `libs` inside `buildSrc/build.gradle`, import it in `buildSrc/settings.gradle`:

~~~groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('libs') {
            from(files('../gradle/libs.versions.toml'))
        }
    }
}
~~~

The relative path in the example assumes `buildSrc/` sits alongside `gradle/` at the root. If the layout differs, adjust accordingly. Included builds also have their own catalog/settings contexts.

In **precompiled script plugins** inside `buildSrc`, you cannot always call `alias(libs.plugins.somePlugin)` directly inside `plugins {}` as in a normal project; build logic has its own plugin classpath rules. Consult the build-logic documentation when implementing convention plugins.

## 13. Advanced Uses and Limitations of TOML

### 13.1. Classifier

In TOML:

~~~toml
[libraries]
my-lib = { module = "com.example:my-lib", version = "1.0.0" }
~~~

If a classifier of a module is needed, such as a native artifact:

~~~groovy
dependencies {
    implementation(variantOf(libs.my.lib) {
        classifier('linux-x86_64')
    })
}
~~~

This is an illustrative snippet; the artifact with that classifier must actually exist in the repository. Do not add `classifier = ...` in `[libraries]`, because catalogs do not support that field. With variant-aware Gradle Module Metadata, prefer selecting variants via attributes/capabilities instead of classifiers when appropriate.

### 13.2. Excluding a Transitive Dependency

~~~groovy
dependencies {
    implementation(libs.commons.lang3) {
        exclude group: 'org.example', module: 'legacy-helper'
    }
}
~~~

This only illustrates exclude syntax and **does not claim Commons Lang actually pulls in `legacy-helper`**. Exclusions belong to the dependency declaration, not the TOML library alias. Only exclude after inspecting the graph, avoiding runtime failures from dropping a needed dependency.

### 13.3. Do Not Store Secrets

Version catalogs are usually committed to Git. Never store repository passwords, API keys, signing keys, or CI tokens in TOML. Such data belongs in Gradle credentials APIs/Providers/env/secret stores with proper access control.

### 13.4. Do Not Treat a Catalog as a Security Policy

A catalog does not verify artifact checksums/signatures, block untrusted repositories, or guarantee transitive dependencies are safe. Combine it with dependency verification, repository content filtering, dependency locking, and CI tests if your project has supply-chain security requirements.

## 14. Diagnosing Version Catalog Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `libs` does not exist | File at wrong path or build logic belongs to separate build | Use `gradle/libs.versions.toml`; import separately in buildSrc |
| Missing `libs.commons.lang3` | TOML alias is not `commons-lang3` or accessor mismatch | Check alias and normalization rules |
| `version.ref` points to nonexistent key | Missing `[versions]` key | Declare the version key or fix the ref |
| Bundle reports missing alias | `[bundles]` references a name absent from `[libraries]` | Fix the alias list |
| Plugin alias fails to resolve | Wrong ID/version or `pluginManagement.repositories` | Check plugin marker and plugin repositories |
| Using plugin alias in settings fails | Catalog plugin aliases cannot be used like project plugins in settings | Use appropriate settings/pluginManagement APIs |
| `libs.versions.*` prints A but dependency graph picks B | Catalog only specifies requested version; conflict/constraints pick another | Check `dependencyInsight` |
| Bundle does not run JUnit 5 | Missing engine/launcher or `useJUnitPlatform()` | Declare complete test deps and configure test task |
| Versionless module fails to resolve | No BOM/platform or constraint | Add version or import platform |
| TOML duplicate key | Two aliases with the same key in one section | Rename or merge |
| Accessor name clash | Two aliases normalize to the same path | Choose genuinely distinct names |
| Reserved alias name | `class`, `extensions`, `convention`, first subgroup `versions`/`bundles`/`plugins` | Rename to a valid identifier |
| `from(...)` used multiple times | One catalog builder accepts only one import source | Use one source or multiple catalogs |
| `libs` missing in `buildSrc` | Different build scope | Import in `buildSrc/settings.gradle` |
| Added library alias but compiler cannot find class | Not used in `implementation`/`api` in project, or missing repo | Add dependency declaration and repository |
| TOML has `plugins` but plugin is not applied | Declaring in catalog does not apply the plugin | Call `alias(libs.plugins...)` in project's `plugins {}` |

### 14.1. Verification Command Set

~~~bash
./gradlew help
./gradlew tasks --all
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
./gradlew test --info
~~~

- `help` is a quick check for TOML/alias/accessor parsing errors when Gradle configures the build.
- `dependencies` displays the graph of the requested configuration, not a fixed JAR list for every task.
- `dependencyInsight` provides selected versions and resolution reasons.
- `--info` helps diagnosis but may include environment details; avoid sharing logs containing credentials.

**Troubleshooting flow:** check file path → TOML syntax → alias section → accessor mapping → repository scope → selected version → task/test runtime. Do not wipe Gradle caches as a knee-jerk first reaction: that will not fix a wrong alias/`version.ref`.

## 15. Exercises With Answers

### Exercise 1 — Remembering the Four Sections

Question: What data do `[versions]`, `[libraries]`, `[bundles]`, and `[plugins]` store?

**Answer:** Version keys/rich constraints; module coordinates; groups of library aliases; Gradle plugin IDs/versions.

### Exercise 2 — Accessor Names

TOML has `commons-lang3` and `junit-jupiter-api` in `[libraries]`. How are they referenced in Groovy DSL?

**Answer:** `libs.commons.lang3` and `libs.junit.jupiter.api`.

### Exercise 3 — Broken Ref

~~~toml
[versions]
jupiter = "5.11.4"

[libraries]
junit-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
~~~

**Answer:** `version.ref` points to `junit`, but only `jupiter` exists. Fix the version key or the ref.

### Exercise 4 — What Is a Bundle?

Does `[bundles] junit = ["junit-jupiter-api", "junit-jupiter-engine"]` download an artifact named `junit-bundle.jar`?

**Answer:** No. It adds two dependency declarations when `libs.bundles.junit` is used on a configuration. It is neither a JAR nor a BOM.

### Exercise 5 — Plugin Alias

Given `[plugins] dependency-updates = ...`. Where is it used?

**Answer:** `plugins { alias(libs.plugins.dependency.updates) }` in project `build.gradle`. Not used as `implementation libs.plugins...` or by default in settings plugins.

### Exercise 6 — Java Runtime

Based on the lab, what does `./gradlew run --quiet` print?

**Answer:** `Catalog OK: Gradle`. The app uses Commons Lang via `libs.commons.lang3`. The test verifies that string via JUnit.

### Exercise 7 — Platform vs Catalog

Given `libs.junit.bom` (BOM coordinate) and `libs.junit.jupiter` (versionless). To use the BOM's version constraints, what do you write?

**Answer:** `testImplementation platform(libs.junit.bom)` followed by `testImplementation libs.junit.jupiter` in the appropriate configuration.

### Exercise 8 — How Is a Catalog Shared?

Root has `gradle/libs.versions.toml`, and two subprojects `:app` and `:core`. Do they automatically add every library in the catalog?

**Answer:** No. Both have the `libs` accessors, but only modules declaring `implementation`/`api`/`testImplementation` bring that dependency into their graph.

### Exercise 9 — buildSrc

Why does `buildSrc/build.gradle` not see `libs` even though the root project does?

**Answer:** `buildSrc` is a separate build; the TOML must be imported in `buildSrc/settings.gradle`.

### Exercise 10 — Different Version

The catalog requests `commons-lang3:3.17.0`, but `runtimeClasspath` reports a different selected version. Did Gradle ignore TOML?

**Answer:** Not necessarily. TOML created the version request; dependency graph conflicts/platforms/constraints can select another version. Use `dependencyInsight` to verify.

### Exercise 11 — Unloaded Plugin

`[plugins]` declares an alias, but `build.gradle` only has `plugins { id 'application' }`. Is the external plugin applied automatically?

**Answer:** No. Declaring an alias only populates the catalog; you must call `alias(libs.plugins.<alias>)` in the corresponding project script.

### Exercise 12 — Hands-On Task

Add a `guava` library to `[libraries]` and pick a version available on Maven Central. Use `implementation libs.guava` to add the dependency, run `dependencies --configuration runtimeClasspath`, and explain why the selected version can differ from the version you entered if the graph has a competing constraint.

**Pass criteria:** You can create a valid TOML with all four sections, use library/bundle/plugin aliases in the right places, run the Java 17/JUnit lab yourself, explain requested vs selected versions, and understand when to combine with BOM/platform/locking.

## 16. Adoption Checklist

- [ ] `gradle/libs.versions.toml` is placed properly at the root Gradle build.
- [ ] TOML has valid sections, unique aliases, and version refs pointing to existing keys.
- [ ] Library aliases accurately reflect `group:name`.
- [ ] Bundles contain only library aliases meant to be used together.
- [ ] Plugin aliases contain plugin IDs/versions and are used in the proper project `plugins {}`.
- [ ] Real repositories exist for project dependencies and plugin resolution.
- [ ] `api`/`implementation`/`testImplementation` are not confused with catalog sections.
- [ ] Catalog versions are not treated as enforced selected versions.
- [ ] BOMs are imported using `platform(...)`, without expecting bundles to act as BOMs.
- [ ] Rich strict versions are not used unless a compatibility policy has been established.
- [ ] `buildSrc`/included builds receive their own catalog import when needed.
- [ ] No credentials/tokens are stored in the catalog.
- [ ] Gradle `help`, `run`, `test`, and `dependencyInsight` are run after changing versions.

## 17. Official Documentation

- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): TOML sections, aliases/accessors, rich versions, bundles, plugins, and imports.
- [Gradle — Troubleshoot Version Catalog Problems](https://docs.gradle.org/current/userguide/how_to_fix_version_catalog_problems.html): reserved names, clashes, and catalog errors.
- [Gradle — Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html): module coordinates, repositories, and version catalogs.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): BOM/platform constraints, contrasted with bundles.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): dependencyResolutionManagement and repositories mode.
- [Gradle — Declaring Dependency Versions](https://docs.gradle.org/current/userguide/declaring_dependency_versions.html): rich versions, conflicts/constraints.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): controlling resolved versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): artifact verification.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependency reports, dependencyInsight.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin IDs, pluginManagement, and plugin resolution.