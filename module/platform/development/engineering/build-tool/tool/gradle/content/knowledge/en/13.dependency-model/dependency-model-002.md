# Coordinates `group`, `name`, `version`, `classifier`, and `extension` in Gradle

## 1. Goal: Know Exactly Which Module or File You Are Requesting

When Gradle needs a library from Maven Central, an internal repository, or an Ivy repository, the most common declaration is an **external module dependency** with the coordinates:

```text
group:name:version
```

Example:

```text
org.apache.commons:commons-lang3:3.14.0
```

These three components identify **one module at one version**, but a module can publish **multiple artifacts**: the main JAR, a sources JAR, a Javadoc JAR, a resource ZIP, an AAR, a POM, or a custom artifact. When a specific file is needed, Gradle lets you add a `classifier` and/or `extension`:

```text
group:name:version:classifier@extension
```

Example:

```text
org.apache.commons:commons-lang3:3.14.0:sources@jar
```

This lesson helps you:

1. Correctly explain **`group`, `name`, `version`, `classifier`, `extension`** and read coordinates in a build script.
2. Distinguish between **module/component**, **artifact file**, and **metadata** (`pom.xml`, Gradle Module Metadata).
3. Use string notation in **Groovy DSL** and **Kotlin DSL**, and know when a `classifier` or `@extension` is needed.
4. Understand a critical side effect: **`@extension` triggers artifact-only resolution, bypassing metadata and transitive dependencies**.
5. Practice with real artifacts of the same module on Maven Central and verify the downloaded filenames.
6. Recognize artifact naming mistakes, nonexistent classifiers, wrong repositories, wrong extensions, and distinguish module versions from filenames.

**Rule of thumb:** If you just want to add a normal Java library, start with **`group:name:version`**. Only specify `classifier`/`extension` when you genuinely need a special artifact and understand how metadata and transitivity are affected.

## 2. Anatomy of a Coordinate

Consider the hypothetical example:

```text
com.example.docs:manual-assets:2.4.1:vi@zip
│                │             │     │  │
│                │             │     │  └── extension = zip
│                │             │     └───── classifier = vi
│                │             └─────────── version = 2.4.1
│                └───────────────────────── name = manual-assets
└────────────────────────────────────────── group = com.example.docs
```

| Component | Meaning | Example | Key Point to Remember |
| --- | --- | --- | --- |
| `group` | Organization/publishing namespace of the module; corresponds to Maven `groupId` | `org.apache.commons` | Dots inside `group` are **not** separators between coordinate fields |
| `name` | Module name; usually corresponds to Maven `artifactId` | `commons-lang3` | Not a Java class name, Gradle task, or source directory |
| `version` | Requested module version | `3.14.0` | Not a classifier; versions can be subject to conflict resolution/constraints |
| `classifier` | Additional label to select an artifact within the same module/version | `sources`, `javadoc`, `tests` | Named by the **publisher**; not every classifier exists |
| `extension` | File extension of the artifact to fetch | `jar`, `zip`, `aar`, `pom` | Written after `@`; requesting directly with `@ext` **bypasses metadata** |

**Separators:** `:` separates `group`, `name`, `version`, and `classifier`; `@` introduces `extension`. Do not write `:jar` to specify an extension — the fourth part after `:` is the **classifier**. Do not write `@sources` if you want the `sources` classifier, because Gradle will interpret `sources` as the **file extension**.

**This is a syntax example, not a claim that the artifact exists:** `com.example.docs:manual-assets:2.4.1:vi@zip` only explains how each field is parsed. To resolve it, a repository must actually contain that module/artifact.

## 3. Four Notation Forms and Their Semantic Differences

| String notation | Parsed as? | How does Gradle handle it? |
| --- | --- | --- |
| `g:n:v` | Module `g:n`, requesting version `v` | Reads metadata and selects the artifact/variant according to consumer configuration |
| `g:n:v:c` | Module `g:n:v`, specifying classifier `c` | Requests the artifact with the classifier; exact semantics depend on publisher/metadata |
| `g:n:v@ext` | Artifact with extension `ext`, no classifier specified | **Artifact-only:** bypasses metadata/variants/transitive dependencies |
| `g:n:v:c@ext` | Artifact with classifier `c` and extension `ext` | **Artifact-only:** fetches the specific file, bypassing metadata/variants/transitive dependencies |

Real-world examples from Maven Central:

```text
org.apache.commons:commons-lang3:3.14.0
org.apache.commons:commons-lang3:3.14.0:sources
org.apache.commons:commons-lang3:3.14.0@jar
org.apache.commons:commons-lang3:3.14.0:sources@jar
org.apache.commons:commons-lang3:3.14.0@pom
```

**Critical trap:** `...:3.14.0` and `...:3.14.0@jar` are **not equivalent in the dependency graph**, even though in a typical Maven repository both may resolve to the same main JAR filename. The line with `@jar` skips interpreting POM/Gradle Module Metadata, so it does not pull in transitive dependencies declared in the metadata. Adding `@jar` out of a "habit for clarity" can leave an application missing libraries at runtime.

**Not every form is needed:** Classifier-only `g:n:v:sources` is syntax Gradle supports to request a classified artifact; when you only want **a single source file** and do not want to go through metadata, `g:n:v:sources@jar` states the artifact-only intent more clearly. However, IDE/Gradle tooling usually has its own mechanism for downloading sources/Javadoc, so you do not necessarily need to declare them as application dependencies.

## 4. Module, Artifact, Metadata: Three Non-Interchangeable Concepts

**Module (component):** `org.apache.commons:commons-lang3:3.14.0` is the module identity at version 3.14.0. A module can have *variants* for compile/runtime, carry dependency information, and contain one or more artifacts.

**Artifact:** An actual published file. Example filenames for the module above may include:

```text
commons-lang3-3.14.0.jar
commons-lang3-3.14.0-sources.jar
commons-lang3-3.14.0-javadoc.jar
commons-lang3-3.14.0.pom
```

**Metadata:** Describes the module, its dependencies/variants/artifacts, and consumption rules. Maven uses `pom.xml`/`.pom` files; Gradle Module Metadata uses `.module`; Ivy uses `ivy.xml`. Gradle reads the appropriate metadata to decide versions, transitive dependencies, variants, capabilities, and selected artifacts.

Typically in a Maven repository, an artifact by GAV is laid out along the path tree:

```text
<repository-root>/<group-with-dots-replaced-by-slashes>/<name>/<version>/
    <name>-<version>.pom
    <name>-<version>.jar
    <name>-<version>-<classifier>.<extension>
```

Applied to a real case:

```text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
    commons-lang3-3.14.0-sources.jar
```

This is a **Maven repository convention**, not a mandatory formula for every Ivy repository or all metadata. In Gradle, `name` is not synonymous with a bare filename; nor should a classifier be "invented" by appending a hyphen to the `name` coordinate.

### 4.1. `group` Differs from Java `package` and `project.group`

For example, a module has `group = "org.apache.commons"`, while the class used is `org.apache.commons.lang3.StringUtils`. The Java package/class name is not what Gradle uses to find the JAR in a repository. The Java compiler only sees the class **after the dependency has resolved into a file on the classpath**.

In a self-published project, the Gradle Project's `group` and `version` may be used as publishing coordinates, while `artifactId`/`name` is configured by the publishing plugin/publication (often related to the project name). However, when **consuming** an external library, the `g:n:v` coordinates declared in `dependencies` identify the requested module; it does not automatically inherit the application's current `project.group`.

### 4.2. `version` Does Not Include `classifier`

`3.14.0:sources` means **version `3.14.0`, classifier `sources`**. It is not version `3.14.0-sources`. One version can have multiple artifacts. Conversely, `3.14.0-RC1` or `1.0.0-SNAPSHOT` (when the publisher uses this naming) is **part of the `version` value**, not automatically split into a classifier.

Parse coordinates by the positions of `:` and `@`, not by guessing from `-` characters inside the version.

## 5. Declaring Regular Dependencies: No Classifier/Extension Needed

### 5.1. Groovy DSL in `build.gradle`

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

The `java` plugin creates the `implementation` configuration. `mavenCentral()` defines where to fetch the module; Gradle normally reads metadata, selects the variant/artifact matching the classpath, and handles transitive dependencies from the metadata. This is the recommended form for a normal Java library.

### 5.2. Kotlin DSL in `build.gradle.kts`

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

This is an **alternative file**—do not paste both Groovy and Kotlin DSL into the same build script. `implementation` is the **configuration/bucket** name created by the Java plugin; it is **not** part of the `group:name:version` coordinates.

Other buckets such as `api` (Java Library plugin), `compileOnly`, `runtimeOnly`, and `testImplementation` put the same module into **different usage scopes**. Changing `implementation` to `runtimeOnly` changes the classpath semantics, **even though the module coordinates remain identical**.

### 5.3. What Not to Do

```groovy
// Wrong purpose: using the sources classifier as a code dependency.
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0:sources@jar'
}
```

`sources.jar` contains **source code**, not a normal bytecode JAR for the Java compiler and runtime. If you need sources for IDE display, use the IDE/Gradle tooling mechanism to download sources; if you need to process a source JAR as a **data file**, create an appropriate configuration instead of placing it in `implementation`.

## 6. `classifier` — Selecting Secondary Artifacts of the Same Module

A Maven module may publish:

- `library-1.0.jar` — main JAR.
- `library-1.0-sources.jar` — sources artifact.
- `library-1.0-javadoc.jar` — documentation.
- `library-1.0-tests.jar` — test artifact, **if published by the publisher**.
- `library-1.0-all.jar` — bundled artifact, **only if the publisher uses the `all` classifier**.

Classifier names are **publisher-defined data**, not a universal keyword catalog that works across every Gradle build. For example, `sources` is fairly common, but if a module does not publish that file, Gradle will still report artifact not found. A classifier `all` does not guarantee "fat JAR" contents unless the publisher defines it that way.

### 6.1. Reading an Example Correctly

```text
org.apache.commons:commons-lang3:3.14.0:sources
│                  │           │      └─ classifier
│                  │           └──────── version
│                  └──────────────────── name
└─────────────────────────────────────── group
```

The version with an explicit extension:

```text
org.apache.commons:commons-lang3:3.14.0:sources@jar
```

The second line requests the exact **artifact file** with classifier `sources` and extension `jar`; because of `@jar`, it also carries **artifact-only** semantics (bypassing metadata). Do not confuse this with a Gradle feature variant that has attributes/capabilities.

### 6.2. When Is a Classifier Not the Best Approach?

If a publisher describes **multiple variants** using Gradle Module Metadata (e.g., JVM/Android, runtime/API, platform-specific, test fixtures, feature variants), selecting a variant via **attributes/capabilities** expresses the semantics properly. A standalone classified JAR does not self-describe "requires Java 17", "Android runtime only", or "requires module X"; a classifier is more like a filename label than a variant contract.

For example, when using Gradle's `java-test-fixtures`, consuming test fixtures can use:

```kotlin
// Illustrative snippet when the producer publishes a test-fixtures variant.
dependencies {
    testImplementation(testFixtures("com.example:lib:1.2.3"))
}
```

`com.example:lib:1.2.3` is only a **model-illustrative placeholder**, not an artifact verified to exist. `testFixtures(...)` (when supported by the plugin/variant and Gradle version) lets Gradle select a variant with metadata, which is generally more reliable than guessing a `tests` classifier. Do not use this snippet in the runnable demo in section 9.

## 7. `extension` and `@ext` — Requesting an Artifact by Extension

An extension is the part after the dot in the published filename: `jar`, `zip`, `aar`, `js`, `pom`, `tar.gz`, or a repository-specific format. In dependency notation, it is written after `@`:

```text
org.example:bundle:1.2@zip
org.example:bundle:1.2:assets@zip
org.apache.commons:commons-lang3:3.14.0@jar
org.apache.commons:commons-lang3:3.14.0@pom
```

**The most important point per Gradle documentation:** adding `@extension` turns the request into **artifact-only notation**. Gradle fetches the artifact by the requested name/extension and **does not download/interpret module metadata** to select variants and the module's dependency graph. Consequences:

1. Transitive dependencies described in POM/Gradle Module Metadata are **not automatically fetched** for this artifact-only dependency.
2. **Variant-aware selection** (attributes/capabilities) of the module no longer operates as a normal module dependency.
3. `@jar` is **not a longer but equivalent syntax** to a regular GAV.
4. If that artifact does not exist or the repository does not provide that format, resolution will fail — `@zip` does not convert a JAR into a ZIP.
5. `@extension` applies to **external module dependencies**; do not treat `project(":lib")@jar` or `files("some.jar")@jar` as valid syntax.

For example, if a module is published with a POM listing `dependency B`: declaring regular `g:n:v` tells Gradle that B is needed per metadata; declaring `g:n:v@jar` can yield **the same JAR of A while missing B**. Only use the second form if you intentionally want a standalone file and manage its accompanying dependencies yourself.

### 7.1. `@pom` Does Not Mean Importing Dependency Management

```text
org.apache.commons:commons-lang3:3.14.0@pom
```

This syntax requests the **POM file as an artifact**, not Maven's "import dependency management" instruction. If the goal is to consume a BOM for version management, Gradle uses `platform("group:name:version")` or `enforcedPlatform(...)` under the platform/constraints model. Do not replace it with `@pom` and assume the BOM's dependencies/constraints have been applied.

### 7.2. `@aar` Does Not Automatically Create Android Compatibility

An AAR is an Android archive format. In Android builds, prefer using the Android Gradle Plugin and standard module dependencies so consumers receive proper metadata/variants. Forcing `@aar` is only appropriate when you genuinely want a specific artifact and understand what metadata is skipped. If a plain Java project receives an AAR, Gradle does not automatically turn it into a valid Java JAR.

## 8. How Do `classifier` and `extension` Affect the Artifact Name?

In a typical Maven repository, artifact names generally follow the structure:

```text
<name>-<version>[-<classifier>].<extension>
```

| Requested notation | Artifact file likely looked up |
| --- | --- |
| `org.apache.commons:commons-lang3:3.14.0` | Usually selects `commons-lang3-3.14.0.jar` via metadata/variant |
| `org.apache.commons:commons-lang3:3.14.0:sources` | `commons-lang3-3.14.0-sources.jar` if published by the repo and Gradle selects the matching extension |
| `org.apache.commons:commons-lang3:3.14.0@jar` | `commons-lang3-3.14.0.jar`, but in artifact-only mode |
| `org.apache.commons:commons-lang3:3.14.0:sources@jar` | `commons-lang3-3.14.0-sources.jar` in artifact-only mode |
| `org.apache.commons:commons-lang3:3.14.0@pom` | `commons-lang3-3.14.0.pom` as an artifact file |

The table describes **this Maven module's convention**; it does not promise that the contents or metadata of every repository follow the exact same pattern. Gradle can choose another artifact via Gradle Module Metadata and variant resolution when `@extension` is not used.

**Common mistake:**

```text
org.apache.commons:commons-lang3:3.14.0:jar
```

This line has **classifier `jar`**, not "extension JAR"; Gradle may look for `commons-lang3-3.14.0-jar.jar` if suitable defaults apply, then fail when the artifact does not exist. To specify the file extension, you must use `@jar` (and accept artifact-only), or better yet, **omit the extension** when using a normal Java library.

## 9. Runnable Demo: Fetching the JAR, Sources JAR, and POM of the Same Module

This hands-on exercise uses **Groovy DSL**, requires no Java/Android plugin, and writes no data to the network. It creates three separate **resolvable configurations**, each using a different notation form. The reporting task collects **resolved filenames** and does not depend on per-machine cache paths.

Requirements: a Gradle Wrapper compatible with the local JVM and Maven Central connectivity on the first run (or artifacts already in cache). Create a standalone demo directory:

```text
coordinates-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

If the repository already has a Wrapper, keep it; if creating from scratch, use a temporarily installed Gradle to initialize the Wrapper, then use the Wrapper. No Java source is needed for this demo.

### 9.1. `settings.gradle`

```groovy
rootProject.name = 'coordinates-lab'
```

### 9.2. Complete `build.gradle`

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

repositories {
    mavenCentral()
}

// Three independent configurations; used solely for artifact resolution.
def binaryConfig = configurations.create('binaryArtifact') {
    canBeResolved = true
    canBeConsumed = false
}
def sourcesConfig = configurations.create('sourcesArtifact') {
    canBeResolved = true
    canBeConsumed = false
}
def pomConfig = configurations.create('pomArtifact') {
    canBeResolved = true
    canBeConsumed = false
}

dependencies {
    // Normal module dependency: reads metadata/variant.
    add(binaryConfig.name,
        'org.apache.commons:commons-lang3:3.14.0')

    // A specific artifact: classifier sources + extension jar.
    add(sourcesConfig.name,
        'org.apache.commons:commons-lang3:3.14.0:sources@jar')

    // A POM file as an artifact, NOT importing BOM/dependencies.
    add(pomConfig.name,
        'org.apache.commons:commons-lang3:3.14.0@pom')
}

abstract class InspectArtifacts extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.NONE)
    abstract ConfigurableFileCollection getBinaryFiles()

    @InputFiles
    @PathSensitive(PathSensitivity.NONE)
    abstract ConfigurableFileCollection getSourceFiles()

    @InputFiles
    @PathSensitive(PathSensitivity.NONE)
    abstract ConfigurableFileCollection getPomFiles()

    @TaskAction
    void printArtifactNames() {
        def fileNames = { files ->
            files.collect { it.name }.sort().join(', ')
        }
        println('binary = ' + fileNames(binaryFiles.files))
        println('sources = ' + fileNames(sourceFiles.files))
        println('pom = ' + fileNames(pomFiles.files))
    }
}

tasks.register('inspectCoordinates', InspectArtifacts) {
    group = 'learning'
    description = 'Compare artifacts by GAV, classifier, and extension'
    binaryFiles.from(binaryConfig)
    sourceFiles.from(sourcesConfig)
    pomFiles.from(pomConfig)
}
```

**Why does the demo use custom configurations?** The Java plugin's `implementation` is meant for application libraries; a source JAR or POM is a **file to inspect** and should not be placed on the application classpath. Separate `binaryArtifact`/`sourcesArtifact`/`pomArtifact` configurations are created, sufficient to download files and compare notations.

**Why use a task type instead of resolving files during configuration?** Three `ConfigurableFileCollection` properties are marked `@InputFiles`; Gradle can treat them as task inputs before running the action. The action only reads filenames without trying to access `Project`. `PathSensitivity.NONE` tells fingerprinting that file names/paths are not inputs affecting task outputs; in this demo it only prints filenames, so do not use it as a template for cacheable production outputs. If a task actually produces files that depend on artifact names, choose the appropriate path sensitivity and properly declare all outputs and relevant inputs.

### 9.3. Running on Linux/macOS

```bash
./gradlew -q inspectCoordinates
```

With the module's artifacts served by Maven Central as shown and not replaced by other rules/repositories, the **three lines printed by the task** are:

```text
binary = commons-lang3-3.14.0.jar
sources = commons-lang3-3.14.0-sources.jar
pom = commons-lang3-3.14.0.pom
```

`-q` reduces Gradle lifecycle lines; on the first download, network warnings or errors may still occur if the repository is unreachable. The output above is the **logical task stdout** when resolution succeeds, not a guarantee of download time, daemon logs, or cache state.

### 9.4. Running on Windows

PowerShell:

```powershell
.\gradlew.bat -q inspectCoordinates
```

Command Prompt:

```bat
gradlew.bat -q inspectCoordinates
```

The filename results are the same as above; Gradle manages cache paths per OS. This is why `File.name` is used when inspecting artifacts rather than hardcoding `~/.gradle/caches/...` in the script.

### 9.5. Comparing Graph and Artifacts

```bash
./gradlew dependencies --configuration binaryArtifact
./gradlew dependencies --configuration sourcesArtifact
./gradlew dependencies --configuration pomArtifact
./gradlew inspectCoordinates --info
```

These reports show the declaration/graph in each configuration. To see **which artifact files were actually selected**, the `inspectCoordinates` task prints filenames directly; a line in a dependency report does not always tell you the downloaded source/Javadoc/ZIP filenames.

**Lesson from the demo:** the same `group:name:version` can yield **three different files**, and `sources@jar` / `@pom` intentionally bypass metadata. The demo uses a module without transitive dependencies to keep the printed filename list short; therefore it **cannot demonstrate differences in transitivity by itself**. Section 10 provides a separate reasoning example for that.

## 10. Why Can `@extension` Cause `ClassNotFoundException`?

Suppose a publisher releases:

```text
com.example:feature-lib:1.0.0
  metadata:
    artifact = feature-lib-1.0.0.jar
    dependency = com.example:helper-lib:2.0.0

com.example:helper-lib:2.0.0
  artifact = helper-lib-2.0.0.jar
```

**This is a hypothetical model to explain transitivity**, not two modules verified to exist.

When declared as a normal module:

```groovy
dependencies {
    implementation 'com.example:feature-lib:1.0.0'
}
```

Gradle reads the metadata, so the dependency graph can include both `feature-lib` and `helper-lib` (depending on scope, variant, rules, and constraints). However, if changed to:

```groovy
dependencies {
    implementation 'com.example:feature-lib:1.0.0@jar'
}
```

Gradle skips `feature-lib`'s metadata and requests only the JAR file directly; `helper-lib` is **not pulled in automatically** through `feature-lib`'s metadata. At runtime, if code inside `feature-lib` needs classes from `helper-lib` that are missing from the classpath, `ClassNotFoundException` or `NoClassDefFoundError` can occur.

**Do not try to fix this by assuming `isTransitive = true` will read the skipped metadata**: the transitive flag cannot build a dependency graph Gradle does not know about. The proper fix is usually to go back to **`g:n:v`** and let metadata/variants decide; if a special artifact is needed, understand and declare required dependencies through an appropriate mechanism.

This is also why you should not "fix all JARs by adding `@jar` for clarity" in a repository that uses Gradle Module Metadata.

## 11. When Classifiers Cannot Replace Variant-Aware Resolution

Gradle supports **variant-aware dependency resolution**. Consumers have attributes such as usage (`java-api` or `java-runtime`), JVM version, library type, or platform. Publishers have variants, and each variant can carry **different artifacts and dependencies**.

Consider a producer with two variants:

```text
module: org.example:platform-lib:1.0
  variant java-api     -> artifact A + compile dependencies
  variant java-runtime -> artifact B + runtime dependencies
```

This is a conceptual diagram. You cannot assume adding a `runtime` classifier to the coordinates will automatically pick the `java-runtime` variant: a classifier is only a label on an artifact, whereas variant attributes form a **semantic selection contract**.

**Practical rules:**

- For Java/Kotlin/Android libraries with properly published metadata, **do not specify a classifier/extension** when you want the consumer to select the variant automatically.
- For sources/Javadoc lookup, use IDE/tooling or a separate configuration—do not place source JARs on the compile/runtime classpath.
- For a secondary ZIP/JS/JAR file not modeled as a variant, **artifact-only** may be appropriate if you do not need module dependency metadata.
- When the publisher controls what is published, prefer publishing **variants + artifacts + dependencies** via Gradle Module Metadata rather than multiple classified JARs without descriptive metadata.
- When consuming a legacy publication, **component metadata rules** can supplement missing information; this is an advanced solution, not guessing random classifier names.

**Key distinction:** `extension=jar` describes the file format; `org.gradle.libraryelements=jar` is an **attribute** in variant selection. The two concepts are related but cannot be substituted for each other by writing `@jar`.

## 12. `version`: Requested Does Not Guarantee Final Selected Version

Coordinates written in a script represent a **requested dependency**. When resolving a large graph, Gradle may have to choose among multiple requested versions of the same `group:name` due to transitive dependencies, constraints, platforms, locks, and resolution rules.

Example:

```text
app -> org.example:util:1.3
app -> org.example:feature:2.0
feature -> org.example:util:1.5
```

This is an **illustrative graph**, not artifacts verified to exist. Without special constraints, Gradle typically uses conflict resolution logic to choose one suitable version; you cannot deduce that the JVM classpath will definitely contain **both** `util-1.3.jar` and `util-1.5.jar` just because the graph requests both.

To check the actual **selected version**, run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Both commands assume the project applies the Java plugin and therefore has `runtimeClasspath`. Read the arrows and version selection reasons in the report; do not rely solely on the version written on one `implementation` line.

### 12.1. Dynamic Versions and Reproducibility

Gradle supports dynamic version requests such as `1.+` or `latest.release` in appropriate contexts, but the selected artifact can change whenever a new release appears in the repository. `1.0-SNAPSHOT` can even change bytes depending on publisher/repository policies. For reproducible production/CI builds, prefer fixed versions, dependency locking, dependency verification, and reviewed updates.

A single fixed version **does not guarantee the entire graph is fixed**, because transitive dependencies may declare dynamic versions, or other rules/constraints may alter the selection. Do not use `classifier` or `@extension` to "lock" a version; those are entirely different fields.

### 12.2. Version Catalogs Do Not Change the Nature of GAV

In `gradle/libs.versions.toml`:

```toml
[versions]
commonsLang3 = "3.14.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }
```

And in a Java project's `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

Aliases centralize `group/name/version`; this does not mean a version catalog automatically guarantees the selected version regardless of conflict resolution. If you need a secondary artifact like `sources@jar`, consider a separate dependency declaration/configuration; do not assume a normal module alias provides a classifier automatically.

## 13. Repositories Are Part of Coordinate Resolution

`g:n:v` does not contain a URL. Gradle must look in the **repositories** for the corresponding dependency scope. Example:

```groovy
repositories {
    mavenCentral()
}
```

For Maven Central and the module in the demo, Gradle looks up metadata/artifacts under the Maven layout. If your company uses a private repository, the URL and credentials must be declared via settings/project according to policy—never hardcode tokens in source files.

Three commonly confused repository scopes:

| What you are looking for | Where to define the repository | Dependency notation |
| --- | --- | --- |
| Gradle plugins via `plugins { }` | `pluginManagement.repositories` in settings | Plugin ID/version, not a regular module dependency |
| Libraries for the build script itself via `buildscript { }` | `buildscript.repositories` | `classpath("g:n:v")` inside `buildscript` |
| Libraries/ZIPs/JARs for the project | Project `repositories { }` or `dependencyResolutionManagement.repositories` in settings | `implementation("g:n:v")`, `runtimeOnly(...)`, custom configurations |

If a project enforces `RepositoriesMode.FAIL_ON_PROJECT_REPOS` in settings, **do not arbitrarily add project `repositories`**; configure them in settings per policy. If the first repository has broken metadata or missing artifacts, adding a second repository does not guarantee Gradle will "mix metadata and JARs" as hoped; verify repository origin and consistency.

Gradle caches artifacts, but caching does not invent a classifier or extension that the publisher never released. `--offline` cannot download artifacts for the first time if they are not yet in the cache.

## 14. Groovy Map Notation and Changes Across Gradle Versions

In many older build scripts, you may encounter **map notation**:

```groovy
// Legacy Groovy DSL — for reading legacy code only.
dependencies {
    implementation group: 'org.apache.commons',
                   name: 'commons-lang3',
                   version: '3.14.0'
}
```

Or syntax that adds `classifier` / `ext` keys in older DSLs/APIs. In that form, `ext` usually stands for **artifact extension**, not the project `ext` extra-properties extension.

**Current Gradle recommendation:** use **single-string GAV notation**. Gradle 9.1 deprecated map notation for external module dependencies, and documentation notes support removal in Gradle 10. Therefore, do not choose map notation as your default style for exercises, new plugins, or Gradle upgrades; in Groovy write:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

In Kotlin DSL, likewise prefer:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

**Do not confuse this warning with all named arguments in the Gradle DSL:** other APIs such as `exclude(group = "...", module = "...")` have their own rules. The deprecation applies to **map-style external module declarations**, not every use of named arguments.

To see which APIs are supported in a real project, run `./gradlew --version` (do not rely on a globally installed Gradle) and consult the documentation for that exact Gradle Wrapper version.

## 15. Common Errors and Remedies

| Symptom | Possible Cause | How to Verify / Fix |
| --- | --- | --- |
| `Could not find g:n:v` | Wrong GAV, version missing from repo, repo not configured | Verify `group/name/version`, Maven Central/private repo URL, and access rights |
| `...-sources.jar` not found | Publisher did not publish a `sources` classifier for that version | Check actual published artifacts; omit classifier if you want the main JAR |
| `g:n:v:jar` fails | `jar` is treated as the **classifier**, not the extension | Use `g:n:v` for a normal JAR; if genuinely artifact-only, use `g:n:v@jar` |
| `g:n:v@sources` fails | `sources` is treated as the extension so Gradle looks for `.sources` | Use classifier `:sources` or `:sources@jar` when it actually exists |
| Missing classes at runtime after adding `@jar` | Artifact-only bypasses metadata, losing transitives | Return to `g:n:v` so Gradle resolves metadata/graph |
| `ClassNotFoundException` after adding `sources@jar` to `implementation` | Sources JAR does not contain runtime bytecode | Use the main module JAR; use sources for tooling/reading code |
| `@zip` has no file | Module only publishes `.jar` or a different classifier | Changing extension cannot convert format; look up the actual artifact |
| `@pom` does not import BOM | `@pom` only downloads the POM as a file | Use `platform("g:n:v")` or dependency constraints |
| Machine A resolves, Machine B fails | Different repository access, credentials, cache, or proxy | Check repositories/CI credentials, `--info`, and test in a clean environment |
| Dependency shows a different version in report | Conflict resolution, constraint, platform, or lock | Run `dependencyInsight`; inspect selected version and selection reasons |
| Sources JAR exists, but IDE cannot open it | IDE tooling has not downloaded sources, different IDE settings | Enable IDE/Gradle tooling source download; do not force sources into runtime deps |
| Gradle reports no matching variant | Consumer and producer attributes are incompatible | Inspect metadata/variants; do not "fix" with arbitrary classifiers |
| Android app fails with `@aar` | Artifact-only loses metadata/variants/dependencies or missing Android plugin | Use module dependencies via Android Gradle Plugin with proper metadata |
| Map notation warning after Gradle upgrade | Named/map external module declaration is deprecated | Switch to `"g:n:v"` string notation per Wrapper docs |
| Dependency report does not show expected artifact name | The report describes the graph, not individual downloaded files | Check resolved filenames via an artifact inspection task or Gradle artifact reports |
| Coordinates are right, but file has unexpected contents | Publisher replaced bytes, untrusted repo, conflict/metadata redirect | Check artifact checksums, dependency verification, and repository origin |
| Gradle plugin task not found despite `mavenCentral()` | Plugin DSL uses `pluginManagement`, separate from project repositories | Declare plugin repositories properly in settings |

**Compact debugging workflow:**

1. Confirm the first three fields `group:name:version` match the published module.
2. Check whether `classifier` or `@extension` is truly needed; try plain GAV if the goal is an application library.
3. Confirm the **repository in the right scope** and user/CI access permissions.
4. Run `./gradlew dependencies --configuration ...` and `dependencyInsight` on a resolvable configuration; read the selected version.
5. For artifact-only dependencies, verify the actual filename in the repository and number of downloaded files; do not infer from the dependency report that a classifier/extension definitely exists.
6. When suspecting metadata/variant issues, inspect Gradle Module Metadata/POM, and use `--info` or `--stacktrace` when appropriate errors occur.
7. If the build must be reproducible, set up version locking/verification instead of trusting a personal machine's cache.

## 16. Self-Check Exercises

**Exercise 1:** Parse `org.example:analytics:2.3.5:reports@zip`.

Answer: `group=org.example`, `name=analytics`, `version=2.3.5`, `classifier=reports`, `extension=zip`. This is **artifact-only** because of `@zip`; do not assume POM transitive dependencies will be read.

**Exercise 2:** Someone writes `implementation("org.apache.commons:commons-lang3:3.14.0:jar")` and gets an artifact-not-found error. What is wrong?

Answer: `jar` in the fourth position is a classifier. For a normal Java library, fix it to `implementation("org.apache.commons:commons-lang3:3.14.0")`; `@jar` is not needed.

**Exercise 3:** Do these two lines differ in the dependency graph?

```kotlin
implementation("org.apache.commons:commons-lang3:3.14.0")
implementation("org.apache.commons:commons-lang3:3.14.0@jar")
```

Answer: **They can differ in metadata/graph**, even when both resolve to the same main JAR filename: the line with `@jar` bypasses metadata/variants/transitives. For a module with no transitive dependencies the file list may look identical, but the semantics are not the same.

**Exercise 4:** If you only need to download a sources JAR for source code analysis, should you put it in `implementation`?

Answer: No. Use IDE/tooling mechanisms or a separate configuration with `g:n:v:sources@jar`, understanding that it is artifact-only.

**Exercise 5:** A library publishes the ZIP `manual-2.0-fr.zip` under module coordinates `com.example:manual:2.0`. Write the notation to request that file.

Answer (when the repository actually follows Maven convention): `com.example:manual:2.0:fr@zip`. Do not put `:zip` at the end; remember `@zip` skips metadata.

**Exercise 6:** A build has `implementation("com.example:lib:1.0@pom")`. Does it import a POM BOM?

Answer: No. It requests a POM file as an artifact. If you need constraints/BOM, use the `platform` API or dependency management mechanisms accordingly.

**Exercise 7:** You declared `com.example:lib:1.0`, but the report selects `1.2`. Why?

Answer: There may be conflict resolution, a constraint, a platform, or a rule. Run `dependencyInsight` to see the reason; do not fix it with a classifier or extension.

**Exercise 8:** A module publisher provides Android and JVM variants with different dependencies. Should you request `:android@aar` by guessing the name, or use variant-aware metadata?

Answer: Prefer **variant-aware resolution** via appropriate plugins/attributes. Classifiers/extensions are only for requesting artifact files and do not fully express compatibility or dependencies.

## 17. Pre-Commit Checklist

- [ ] Verified `group:name:version` matches the actual module and corresponding repository.
- [ ] Chosen `implementation`/`api`/`runtimeOnly`/`testImplementation` properly by usage scope.
- [ ] Did not add `:sources`/`:javadoc` as default runtime/compile libraries.
- [ ] Did not mistakenly write `:jar` for extension or `@sources` for classifier.
- [ ] If `@extension` is used, explicitly accepted **artifact-only** behavior without relying on that module's transitive dependencies/variants.
- [ ] If secondary files are needed, verified the publisher actually releases the exact classifier and extension.
- [ ] For multiple platform/feature/JVM variants, preferred Gradle Module Metadata/attributes over guessed classifiers.
- [ ] Did not use map-style external module dependencies for new syntax in modern Gradle.
- [ ] Verified the dependency graph/selected versions with Gradle reports when conflicts occur.
- [ ] Managed versions intentionally; CI does not rely on dynamic/SNAPSHOT versions outside policy.
- [ ] Did not confuse plugin repositories, buildscript repositories, and project dependency repositories.
- [ ] Build runs with the Gradle Wrapper; if strong reproducibility is needed, considered dependency locking/verification.

## 18. Quick Summary

- **`group:name:version`** = identity of a requested **external module**.
- **`classifier`** = label for an **additional artifact** within the same module/version, e.g., `sources`.
- **`extension`** = file extension after `@`, e.g., `@jar`/`@zip`/`@pom`.
- **`group:name:version:classifier@extension`** requests a specific artifact; **`@extension` bypasses metadata and transitive dependencies**.
- One module can have **multiple artifacts**, and one variant can describe both artifacts and dependencies.
- `implementation`/`runtimeOnly` are **usage scopes**, not parts of coordinates.
- Maven filenames typically follow `name-version[-classifier].extension`, but repository metadata/variants decide when using regular GAV.
- For ordinary Java/Android libraries, use **plain GAV** so Gradle selects the right variant, and only specify classifier/ext when genuinely needed.

## Official References

- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): external module dependencies, `g:n:v` and `g:n:v:classifier@ext` forms, and map notation deprecation warning.
- [Gradle — Resolving Specific Artifacts](https://docs.gradle.org/current/userguide/resolving_specific_artifacts.html): artifact-only `@extension`, classifiers, and consequences of skipping metadata/transitive dependencies.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): how Gradle selects variants via attributes, artifacts, and dependencies.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Ivy, and Gradle Module Metadata.
- [Gradle — Component Metadata Rules](https://docs.gradle.org/current/userguide/component_metadata_rules.html): supplementing metadata for classified artifacts lacking variant semantics.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): preferring single-string notation and version management.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and reading resolution results.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): pinning resolved versions for reproducible builds.
