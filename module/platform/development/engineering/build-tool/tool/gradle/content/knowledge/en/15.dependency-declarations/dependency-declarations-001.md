# Declaring Dependencies Using Coordinate Strings and Structured Notation in Gradle

## 1. Concept: A Dependency Has an Identity and a Scope of Use

Gradle manages the components that a project needs to **compile**, **test**, **run**, or **package** a product. An *external module dependency* published to a repository such as Maven Central typically has three identity fields:

- **group:** the publisher's namespace, such as `org.apache.commons`.
- **name:** the module/artifact name, such as `commons-lang3`.
- **version:** the requested version, such as `3.17.0`.

These three components form the **GAV coordinates** (*group:artifact/version* or *group:name:version*):

```text
org.apache.commons:commons-lang3:3.17.0
└────── group ─────┘ └── name ──┘ └version┘
```

In Gradle, the same module can be declared using a **coordinate string** (string notation) or a **structured** form specifying group/name/version separately. However, you must distinguish between **two completely different structured forms**:

1. **Map/named arguments placed directly inside `implementation(...)`:** commonly seen in older builds, currently **deprecated since Gradle 9.1**, and according to the Gradle 9.x documentation, **will no longer be supported in Gradle 10**.
2. **Structured map in a TOML version catalog:** still the modern mechanism for centrally managing group/name/version, **not subject to the deprecation mentioned above**.

Therefore, for new code, prefer **a GAV string** or **an alias from a version catalog**; learn the legacy map form to read, diagnose, and migrate safely.

### Learning Objectives

After completing this lesson, you should be able to distinguish between notations, identify the right configuration/repository, convert between Groovy DSL ↔ Kotlin DSL, understand why a requested version differs from a selected version, use catalogs/constraints, and verify dependencies yourself with Gradle commands.

## 2. The Configuration Sits Outside the GAV String

Consider:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

`implementation` is a **dependency configuration** — a bucket indicating the context in which the dependency is used. It is **not part of the GAV**; the GAV string only describes the module and version to locate.

| Part | Example | Role |
| --- | --- | --- |
| Configuration | `implementation` | Places the library onto the corresponding classpath/variant of the project. |
| Group | `org.apache.commons` | Publishing namespace. |
| Module name | `commons-lang3` | Module name in the repository. |
| Version | `3.17.0` | Requested version; may be subject to conflict resolution. |
| Repository | `mavenCentral()` | Where metadata and artifacts are resolved from. |
| Plugin | `java` or `application` | Creates configurations such as `implementation`. |

Setting `group = "com.myproject"` on `Project` refers to the artifact identity **published by your project**; it does not change the group of the Commons Lang3 module used by the application.

Common configurations:

- `implementation`: implementation code needs the dependency for the corresponding compile/runtime.
- `compileOnly`: needed only at compile time, not automatically added to the runtime classpath.
- `runtimeOnly`: needed at runtime, not needed on the compile classpath.
- `testImplementation`: libraries used to compile/run tests, not application runtime.
- `testRuntimeOnly`: libraries needed only at test runtime.
- `api`: used with the `java-library` plugin or a plugin providing an API configuration, for dependencies belonging to the library's public API.

Replacing `implementation` with `runtimeOnly` while keeping the same GAV **can cause Java source compilation to fail**. When switching notations, you must preserve the configuration as well.

## 3. Prerequisites for a Declaration to Work

An external module dependency requires:

1. A **Plugin** that creates the corresponding configuration, such as `java`, `java-library`, or `application`.
2. A **Repository** containing the module/version, usually declared via `repositories { mavenCentral() }` in the project or `dependencyResolutionManagement.repositories` in settings.
3. **Valid coordinates**, along with compatible network, proxy, authentication, and metadata for the environment.

Kotlin DSL example:

```kotlin
// build.gradle.kts
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Groovy DSL:

```groovy
// build.gradle
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

Both snippets represent the exact same dependency. **Do not confuse the module repository with the plugin repository**: `pluginManagement.repositories` is used for the plugin DSL, whereas `repositories` here is used for `implementation` modules.

`file("...")` and `project(":core")` belong to other dependency types; they are not GAV coordinate modules. They will be distinguished in a later section.

## 4. Approach 1: Declaring with a GAV Coordinate String

### 4.1. Groovy DSL

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.17'
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
}
```

Groovy allows omitting parentheses in method calls: `implementation 'g:n:v'` is equivalent to `implementation('g:n:v')`. Single or double quotes can both be used for static strings, though a Groovy GString in double quotes can perform variable interpolation.

### 4.2. Kotlin DSL

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.17")
    testImplementation("org.junit.jupiter:junit-jupiter-api:5.11.4")
}
```

Kotlin requires parentheses and `"..."` strings; `'a'` is a `Char` character, not a String. The examples in this section primarily illustrate notation: a real JUnit configuration also needs a suitable test engine and a Test task using the JUnit Platform.

**Advantages of GAV strings:** concise, consistent between Groovy and Kotlin, easy to compare with Maven Central coordinates, and currently preferred by Gradle for direct dependencies.

### 4.3. Do Not Swap Group and Name

```text
Correct:
org.apache.commons:commons-lang3:3.17.0

Wrong by intent:
commons-lang3:org.apache.commons:3.17.0
```

Gradle does not guess or reorder them automatically. Coordinates have meaning according to published metadata, not based on the Java package of an imported class.

## 5. Approach 2: Map or Named-Arguments Form in Legacy Builds

### 5.1. Groovy Structured Form

```groovy
// Legacy notation — not recommended for new code.
dependencies {
    implementation group: 'org.apache.commons',
                   name: 'commons-lang3',
                   version: '3.17.0'
}
```

An equivalent form with parentheses:

```groovy
dependencies {
    implementation(
        group: 'org.apache.commons',
        name: 'commons-lang3',
        version: '3.17.0'
    )
}
```

In Groovy, `group: ...`, `name: ...`, and `version: ...` are Map entries. This is a single external module dependency, **not three separate dependencies**.

### 5.2. Kotlin Named Arguments

```kotlin
// Legacy notation — only for reading comprehension or migration.
dependencies {
    implementation(
        group = "org.apache.commons",
        name = "commons-lang3",
        version = "3.17.0"
    )
}
```

Kotlin uses `=` in the named-arguments form. Do not copy Groovy's `group: '...'` syntax into Kotlin. Conversely, do not use Kotlin-style `group = "..."` inside a Groovy Map and assume the meaning is the same.

### 5.3. Gradle 9.1 and Gradle 10 Warning

Current Gradle documentation explicitly states: **the map/named-argument notation for external module dependencies is deprecated as of Gradle 9.1 and will be removed in Gradle 10**. Therefore:

- You need to **understand** it to read historical builds, but **do not choose it** for new modules.
- When upgrading Gradle, migrate to GAV strings or a version catalog beforehand.
- Enable `--warning-mode all` on your existing Gradle Wrapper to detect deprecations in the build.
- **Do not confuse** this warning with every method that accepts named arguments. For example, `exclude(group = "...", module = "...")` is an exclusion configuration and does not belong to the **module declaration map notation** being removed.
- Do not simultaneously change versions, switch plugins, change repositories, and edit notation if you only want a safe migration.

### 5.4. Migrating to a GAV String

Groovy before and after (**choose one**, do not keep both at the same time):

```groovy
// Before: legacy
dependencies {
    implementation group: 'org.apache.commons',
                   name: 'commons-lang3',
                   version: '3.17.0'
}

// After: keep only this block once migrated
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

Kotlin before and after (**choose one**):

```kotlin
// Before: legacy
dependencies {
    implementation(
        group = "org.apache.commons",
        name = "commons-lang3",
        version = "3.17.0"
    )
}

// After: keep only this block
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

The `group/name/version` parts retain their exact values and order. If the old version had `exclude`, `transitive`, `because`, or `version { ... }`, preserve those modifiers accurately when converting to GAV.

## 6. Modern Structured Form: Version Catalog TOML

In multi-module builds, repeating versions across dozens of build scripts makes maintenance difficult. Gradle allows placing a catalog at `gradle/libs.versions.toml`. The `group/name/version` form in **TOML** is not subject to the map-notation deprecation discussed in section 5.

### 6.1. TOML Separating group, name, version.ref

**`gradle/libs.versions.toml`:**

```toml
[versions]
commonsLang3 = "3.17.0"

[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version.ref = "commonsLang3" }
```

Gradle automatically generates the `libs` catalog from this conventional filename on Gradle versions that support version catalogs. The alias `commons-lang3` typically generates the accessor `libs.commons.lang3`.

In Kotlin DSL:

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.commons.lang3)
}
```

In Groovy DSL:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation libs.commons.lang3
}
```

### 6.2. Other Forms of the Same TOML Alias

Use one of the following three forms; **do not declare duplicate aliases**:

**Module + version reference form:**

```toml
[versions]
commonsLang3 = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }
```

**GAV string form in TOML:**

```toml
[libraries]
commons-lang3 = "org.apache.commons:commons-lang3:3.17.0"
```

**Explicit group/name/version form:**

```toml
[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version = "3.17.0" }
```

All three can represent the same module; choose the style that fits your organization. Catalogs enable centralized version management, alias usage in code, and IDE completion support.

### 6.3. A Catalog Does Not Pin the Resolved Version

A catalog manages the **requested version**, while Gradle still applies conflict resolution, platforms/constraints, and variant matching during resolution. If you need to **enforce** a version, use rich version constraints, a platform, or dependency locking per project policy rather than relying solely on the TOML structure.

A standard version catalog is not the place to put `exclude`, a classifier, or `@zip` directly on a dependency. These modifiers must be configured at the call site or through the appropriate dependency model.

## 7. GAV String + Configuration Block: Structuring Behavior Without Legacy Map Notation

If a dependency needs a rationale, an exclusion, or a version policy, you still keep the modern string form and attach a closure/lambda.

### 7.1. because: Documenting Rationale

Kotlin:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0") {
        because("Standardized string utilities are needed")
    }
}
```

Groovy:

```groovy
dependencies {
    implementation('org.apache.commons:commons-lang3:3.17.0') {
        because 'Standardized string utilities are needed'
    }
}
```

`because` provides explanatory information for dependency governance; it does not turn a library into a plugin.

### 7.2. Version Constraint: strictly

Kotlin:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            strictly("3.17.0")
        }
    }
}
```

Groovy:

```groovy
dependencies {
    implementation('org.apache.commons:commons-lang3') {
        version {
            strictly '3.17.0'
        }
    }
}
```

`strictly("3.17.0")` expresses a stricter version requirement than a standard GAV. If other constraints in the graph conflict and cannot be resolved, Gradle may fail with an error instead of silently picking an unsuitable version. Do not use `strictly` for every module without a clear compatibility policy; `require`, `prefer`, and `reject` are also useful rich version tools.

**Note:** A normal `"g:n:1.0"` GAV describes a *requested version*, not necessarily the final version when another dependency requests a higher version. Check `dependencyInsight`.

### 7.3. Excluding a Transitive Dependency

Kotlin:

```kotlin
dependencies {
    implementation("org.example:feature:1.0") {
        exclude(group = "org.slf4j", module = "slf4j-simple")
    }
}
```

Groovy:

```groovy
dependencies {
    implementation('org.example:feature:1.0') {
        exclude group: 'org.slf4j', module: 'slf4j-simple'
    }
}
```

`org.example:feature:1.0` is a **hypothetical illustrative** coordinate; the artifact is not guaranteed to exist. Excluding on one dependency path does not necessarily remove the module from the entire graph if another dependency still pulls it in. **Named parameters of exclude must not be confused with legacy map declarations**.

### 7.4. Disabling Transitivity When Justified

Kotlin:

```kotlin
dependencies {
    implementation("org.example:legacy-lib:1.0") {
        isTransitive = false
    }
}
```

Groovy:

```groovy
dependencies {
    implementation('org.example:legacy-lib:1.0') {
        transitive = false
    }
}
```

`isTransitive = false`/`transitive = false` prevents Gradle from automatically fetching dependencies transitively declared by the module on this path. If the module needs another library at runtime, a `ClassNotFoundException` may occur. Do not disable transitivity merely to "keep the classpath clean" without knowing actual runtime needs.

## 8. Classifiers and Extensions: Extensible Coordinate Strings

Beyond the three GAV parts, Gradle supports specialized notations:

```text
group:name:version
group:name:version:classifier
group:name:version@extension
group:name:version:classifier@extension
```

Illustrative example:

```kotlin
dependencies {
    runtimeOnly("org.example:sample:1.0:resources")
    runtimeOnly("org.example:sample:1.0@zip")
    runtimeOnly("org.example:sample:1.0:resources@zip")
}
```

These `org.example` coordinates **are not guaranteed to exist**, and the three lines are three *optional cases* that should not be copied together at the same time.

- **Classifier** is used when the publisher actually provides an artifact with that classifier; for example, sources, javadoc, or resources.
- **`@extension` is artifact-only notation**: Gradle requests the artifact with that extension and **bypasses metadata-based resolution**; according to current documentation, it does not preserve standard variant/transitive handling.
- Appending `@jar` to every dependency does **not** mean "more explicit": it can alter semantics. Prefer standard GAV and let Gradle use variant-aware metadata unless a special artifact is genuinely required.

A TOML version catalog only captures group/name/version; specialized classifier/extension needs should be expressed using the appropriate API outside the alias when necessary.

## 9. Dependencies That Do Not Use External Module GAV

Not every dependency in Gradle is `group:name:version`.

### 9.1. ProjectDependency

Another project within the same multi-project build:

```kotlin
// build.gradle.kts
dependencies {
    implementation(project(":core"))
}
```

Groovy:

```groovy
dependencies {
    implementation project(':core')
}
```

`:core` must be declared in settings (for example, `include(":core", ":app")`). Gradle uses the `ProjectDependency` model and variants; it does **not** look up `:core` as a Maven coordinate on the Internet. Artifact-producing tasks are wired according to the appropriate dependency model.

### 9.2. FileCollectionDependency

A local JAR file:

```kotlin
dependencies {
    implementation(files("libs/manual.jar"))
}
```

Groovy:

```groovy
dependencies {
    implementation files('libs/manual.jar')
}
```

`libs/manual.jar` is resolved relative to the current project; the file must exist. `FileCollectionDependency` lacks transitive metadata like a published external module. Whenever possible, use a module dependency with clearer provenance and metadata.

### 9.3. A Plugin Is Not an implementation Dependency

```kotlin
plugins {
    id("java")
}
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

`id("java")` requests a Gradle plugin, while `implementation(...)` requests a module for the project. Do not add a plugin ID as a library dependency and expect Gradle to apply the plugin automatically.

## 10. Complete Java 17 Hands-On Lab: GAV String

The following example runs on JDK 17 and a Gradle Wrapper supporting JDK/Java toolchain 17, with network access to Maven Central or cached artifacts. It illustrates **a real external module** and how Gradle places the library onto the compile/runtime classpaths.

### 10.1. Directory Tree

```text
gradle-dependency-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "gradle-dependency-lab"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

The `application` plugin provides Java support, `implementation`, and the `run` task. Gradle downloads/reads Commons Lang3 metadata and artifacts from the repository when the configuration needs resolution.

**`src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String result = StringUtils.capitalize("gradle");
        System.out.println("Result=" + result);
    }
}
```

Here the Java class belongs to package `demo` and has the same name `Main` as the file `Main.java`, matching `application.mainClass = "demo.Main"`.

### 10.2. Running and Observing Output

From the project root with the Gradle Wrapper:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew compileJava
./gradlew -q run
./gradlew build
```

On Windows, use `gradlew.bat` instead of `./gradlew`. When initializing a new project without a Wrapper on a machine where Gradle is already installed, you can generate the Wrapper with `gradle wrapper` and then use the Wrapper for all subsequent commands.

**Stdout printed by the Java program:**

```text
Result=Gradle
```

`StringUtils.capitalize("gradle")` returns `"Gradle"`; `-q` keeps Gradle logs concise. Besides program stdout, Gradle may output module download info or task status depending on log level and cache state.

### 10.3. Equivalent Groovy DSL Version

Replace settings with **`settings.gradle`**:

```groovy
rootProject.name = 'gradle-dependency-lab'
```

Replace the build script with **`build.gradle`**:

```groovy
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

application {
    mainClass = 'demo.Main'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

The code in `src/main/java/demo/Main.java` **does not change**. These two script files are **replacements for the Kotlin files**; do not leave both build scripts active in the same project while doing the exercise.

### 10.4. Converting the Exercise to a Structured Catalog

Add `gradle/libs.versions.toml`:

```toml
[versions]
commonsLang3 = "3.17.0"

[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version.ref = "commonsLang3" }
```

Simply **replace** the single dependency line in Kotlin:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

Or Groovy:

```groovy
dependencies {
    implementation libs.commons.lang3
}
```

Re-run `./gradlew -q run` and `./gradlew dependencies --configuration runtimeClasspath`. Because the alias points to the same coordinates/version, the Java output remains `Result=Gradle`. Do not add both the GAV string and the alias side by side in the same dependency block.

### 10.5. Verifying with javac Outside Gradle

If you have the real Commons Lang3 3.17.0 JAR in a `lib` directory, Java 17 can also compile directly:

```bash
mkdir -p out
javac -cp lib/commons-lang3-3.17.0.jar -d out src/main/java/demo/Main.java
java -cp "out:lib/commons-lang3-3.17.0.jar" demo.Main
```

Stdout:

```text
Result=Gradle
```

On Windows, the classpath separator is `;` (not `:`) and you can use `mkdir out`. The `javac` commands above **require the JAR to already exist in `lib`**; unlike Gradle, `javac` does not automatically look up or download external modules from repositories.

## 11. Inspecting Resolved Dependencies

From the exercise:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew --warning-mode all help
```

- `dependencies` prints the dependency graph of the configuration. If the module appears in `runtimeClasspath`, it participates in the corresponding scope.
- `dependencyInsight` helps identify which dependency requested the module, why a version was selected, and the impact of constraints/conflicts.
- `--warning-mode all` is especially useful when migrating away from legacy map notation; actual warnings depend on the Gradle version and APIs used by the project.
- Dependency inspection commands **do not by themselves prove** that the Java program behaves correctly; you still need `compileJava`, `test` if applicable, and `run` when using the Application plugin.

**Do not equate the declared version with the selected version.** If `A` requests `g:n:1.0` and `B` requests `g:n:1.2`, conflict resolution and constraints/platforms can lead to a single common version. A GAV string is usually a *version request*. If you need exact enforcement or long-term build reproducibility, consider rich versions, dependency locking, and platforms/BOMs per policy.

## 12. Safe Migration from Map Notation to GAV String

A concrete procedure to avoid altering behavior:

1. Identify the **exact configuration** (`implementation`, `api`, `testImplementation`...).
2. Read the full `group`, `name`, and `version`; note any qualifiers such as `-jre`, `-RC`, or `-SNAPSHOT`.
3. Check whether there is a `classifier`, `extension`, `exclude`, `transitive`, `because`, or `version { ... }`.
4. Combine `group:name:version` into a single GAV string; keep the same configuration.
5. Move valid modifiers into the corresponding configuration closure; **do not drop** exclusions or version policies.
6. Keep only **one declaration** after migration.
7. Compare `dependencies` and `dependencyInsight` before/after; run compile/test/run.
8. Enable warnings on your current Gradle version and verify compatibility before Gradle 10.

**Kotlin — before/after (choose only one block):**

```kotlin
// Before: legacy map/named arguments
dependencies {
    implementation(
        group = "org.example",
        name = "feature",
        version = "2.0"
    ) {
        exclude(group = "org.slf4j", module = "slf4j-simple")
        isTransitive = true
    }
}

// After: GAV string, preserving modifiers
dependencies {
    implementation("org.example:feature:2.0") {
        exclude(group = "org.slf4j", module = "slf4j-simple")
        isTransitive = true
    }
}
```

`org.example:feature:2.0` is a **hypothetical** module, shown for illustration only. These are two alternative versions, not two coexisting dependencies.

## 13. Common Errors and Misconceptions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Could not find group:name:version` | Wrong group/name/version, repository lacks the module, network or permission issue. | Verify GAV against the publisher; check project/settings repositories. |
| `Unresolved reference: implementation` in Kotlin | Plugin providing the configuration has not been applied before script compilation. | Apply `java`/`application`/appropriate plugin in `plugins`. |
| `Too many characters in a character literal` | Using `'g:n:v'` in Kotlin. | Use `"g:n:v"`. |
| Deprecation warning in Gradle 9.1+ | Using map/named arguments directly in a dependency declaration. | Migrate to a GAV string or version catalog. |
| Build fails after upgrading Gradle | Script still uses notation removed in Gradle 10. | Convert syntax prior to upgrading; verify Wrapper/version. |
| `libs.commons.lang3` not recognized | Missing properly named catalog or wrong alias. | Check `gradle/libs.versions.toml`, `[libraries]`, and sync Gradle. |
| Resolved version differs from version in TOML | Conflict resolution, constraints, or another platform. | Use `dependencyInsight` to inspect the selected version and reason. |
| `No matching variant` | Incompatible variant attributes, not merely a GAV string issue. | Check Java target, plugins, metadata, and variant requirements. |
| Local JAR file not found | `files("libs/x.jar")` points to the wrong project or the file does not exist. | Check the path relative to `projectDir` and the actual file. |
| Build succeeds but runtime throws `ClassNotFoundException` | Wrong scope or missing transitive dependency. | Check `runtimeClasspath`, exclusions, and `transitive`. |
| Copying both string and catalog alias | Duplicate declaration of the same module. | Keep only one notation for that dependency. |
| Adding `@jar` arbitrarily | Activates artifact-only mode, bypassing metadata-based resolution. | Use standard GAV; only use `@ext` when a special artifact is genuinely needed. |
| Project dependency not found | `:core` is not included or the project path is wrong. | Check `settings.gradle(.kts)` and `./gradlew projects`. |

### Easy-to-Confuse Case: TOML Structure Is Not Deprecated

```toml
[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version = "3.17.0" }
```

This is a **version catalog structure**, not calling `implementation(group=..., name=..., version=...)` in Kotlin/Groovy. Do not delete a structured catalog just because you read a warning about *dependency map notation*.

## 14. Maintenance and Security Principles

- Use **GAV strings** for concise direct declarations; use a **catalog** when multiple projects need synchronized versions.
- Do not change versions or scopes in the same operation as changing notation unless specifically required.
- Trust only controlled repositories; do not add unknown repositories to "fix" dependency not found errors.
- Do not hard-code repository tokens/passwords in build scripts; use Gradle properties/credentials and CI secret systems.
- Avoid dynamic versions like `1.+` if the build requires reproducible results; consider dependency locking and constraints.
- Do not force classifiers/extensions when standard metadata/variant-aware resolution already selects the right artifact.
- Place test dependencies in test configurations; consider `api` when another library appears in the public API of a `java-library`.
- Use the Gradle Wrapper so everyone runs the same version; read deprecation docs matching the actual Wrapper version.
- Use `dependencyInsight` when versions or transitive graphs behave unexpectedly instead of adding duplicate declarations.

## 15. Quick Reference Table

| Need | How to Write It | Status |
| --- | --- | --- |
| Module in Kotlin | `implementation("g:n:v")` | **Recommended.** |
| Module in Groovy | `implementation 'g:n:v'` | **Recommended.** |
| Legacy Kotlin map | `implementation(group = "g", name = "n", version = "v")` | **Deprecated since Gradle 9.1.** |
| Legacy Groovy map | `implementation group: 'g', name: 'n', version: 'v'` | **Deprecated since Gradle 9.1.** |
| Structured version catalog | `{ group = "g", name = "n", version = "v" }` in TOML | Valid for catalogs. |
| Version catalog alias | `implementation(libs.commons.lang3)` | Suitable for multi-project builds. |
| Rich version | `implementation("g:n") { version { strictly("v") } }` | Use when a version policy is required. |
| Transitive exclusion | `implementation("g:n:v") { exclude(group = "...", module = "...") }` | Valid modifier, distinct from legacy map. |
| Internal project | `implementation(project(":core"))` | `ProjectDependency`, does not download from Maven. |
| Local JAR | `implementation(files("libs/x.jar"))` | `FileCollectionDependency`, file must exist. |
| Special artifact | `runtimeOnly("g:n:v@zip")` | Artifact-only, bypasses metadata. |

**Final Summary:** `group:name:version` is a way to express *module identity*, whereas `implementation`/`testImplementation` represents *scope of use*. Legacy map/named-arguments notation helps learners read historical builds but should not be used in new code; TOML version catalogs with `group`, `name`, and `version` are the modern structured choice. Verify against repositories, the resolved dependency graph, and actual build outputs instead of looking only at syntax.

### Official References

- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): dependency types, GAV, map deprecation.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): preferring GAV strings, migration.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases and structured TOML.
- [Gradle — DependencyHandler API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts.dsl/-dependency-handler/index.html): module/project/file dependencies.
- [Gradle — Resolving Specific Artifacts](https://docs.gradle.org/current/userguide/resolving_specific_artifacts.html): classifiers and artifact-only.
- [Gradle — Rich Versions](https://docs.gradle.org/current/userguide/rich_versions.html): strictly, require, prefer, reject.
