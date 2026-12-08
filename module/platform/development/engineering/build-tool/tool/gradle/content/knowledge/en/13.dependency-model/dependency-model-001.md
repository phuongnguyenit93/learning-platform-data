# External Dependencies, Project Dependencies, and File Dependencies

**Topic:** Gradle Build Tool  
**Knowledge Group:** Dependency Model

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an **external module dependency** (external dependency), a **project dependency** (dependency on another project in the same build), and a **file dependency** (direct dependency on one or more files).
2. Understand why **dependency kind** and **dependency configuration** are two separate concepts; properly apply `implementation`, `api`, `runtimeOnly`, `compileOnly`, and `testImplementation`.
3. Declare all three dependency kinds using the Gradle Groovy DSL and know when a repository, module coordinates, Gradle project path, or file path is required.
4. Explain **transitive dependencies**, metadata, version resolution, variant-aware resolution, and the difference between `compileClasspath` and `runtimeClasspath`.
5. Build a **Java 17** practice project consisting of two Gradle subprojects and a JAR created with `javac`/`jar`: the application uses external, project, and file dependencies together.
6. Know how to use `dependencies`, `dependencyInsight`, and `projects` to diagnose issues; choose a sensible binary management approach for CI, development teams, and library publication.

**Core idea:** While all appear inside `dependencies { ... }`, an external dependency points to a **module with coordinates in a repository**; a project dependency points to **a Gradle project in the build**; and a file dependency points to an **existing file**, carrying no module metadata for Gradle to automatically discover that file's own dependencies.

## 1. Three Dependency Kinds in the Same Map

A Java application can use simultaneously:

- **Published library:** Apache Commons Lang from Maven Central.
- **Internal library:** module `:core` built by the team alongside the project.
- **Legacy vendor JAR:** file `app/libs/local-label.jar`.

Groovy DSL declaration forms:

~~~groovy
dependencies {
    // External module dependency:
    implementation 'org.apache.commons:commons-lang3:3.14.0'

    // Project dependency:
    implementation project(':core')

    // File dependency:
    implementation files('libs/local-label.jar')
}
~~~

This illustrates **three source kinds** in a single configuration. In the runnable lab project in section 6, Commons Lang is only used by `:core`, so the external dependency line is placed in `core/build.gradle`; `:app` uses `project(':core')` and the file dependency.

### 1.1. Quick Comparison

| Criterion | External Dependency | Project Dependency | File Dependency |
|---|---|---|---|
| Sample syntax | `implementation 'group:name:version'` | `implementation project(':core')` | `implementation files('libs/local.jar')` |
| Identifier | Group, module name, and version | Gradle project path | File path or `FileCollection` |
| Source | Configured Maven/Ivy repository or module repository | A project in the current build | Filesystem |
| Repository for that dependency itself? | Requires an appropriate repository source | No; however, the target project may use external modules | No |
| Has module metadata? | May have POM / Gradle Module Metadata / Ivy | Has project model, outgoing variants | No module metadata attached to file notation |
| Transitive dependencies | According to metadata and resolution rules | According to the target project's dependencies/variants | A file does not declare its own dependencies |
| Producer task | No compilation task for an external module in the current build | Gradle knows which task provides the classes/artifact | A bare file path does not specify the task producing the file |
| Version conflict resolution | Has identity/version for the module | Project variant/attribute resolution | No module version identity to reconcile like an external module |
| Publish | Can record the module dependency in published metadata | Usually represented as a module dependency after publishing | Not recorded as a module dependency with coordinates in the published descriptor |
| Best suited for | Published, versioned libraries | Modules in the same product/build | Legacy binaries, PoCs, or controlled scenarios |

**Nuance:** A file dependency can travel along the classpath when propagated through relationships between projects in the same build; however, consumers **outside** the build cannot automatically resolve a local file from a published POM the way they do with a module dependency. Therefore, one should neither conclude that file dependencies can never be propagated across a project dependency, nor promise that they are published like a module.

## 2. Separating Dependency Kind from Usage Scope

Gradle separates two questions:

1. **Which library is needed and where does it come from?** External, project, or file.
2. **Which classpath does it participate in?** Through a configuration provided by a plugin.

For example, all three kinds can be placed in `runtimeOnly`:

~~~groovy
dependencies {
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.13'
    runtimeOnly project(':runtimeSupport')
    runtimeOnly files('libs/driver.jar')
}
~~~

The snippet above illustrates syntax only: `:runtimeSupport` and `driver.jar` must exist in an actual project. Those dependencies are declared for runtime and are not automatically used to compile the main source code.

### 2.1. Common Configurations with the Java Plugin

| Configuration | Primary Role |
|---|---|
| `implementation` | Dependency used at both compile time and runtime within the module; with `java-library`, does not expose the `implementation` dependency on the consumer's compile classpath by default |
| `api` | Dependency belonging to the API of a `java-library` module, visible to consumers at compile time |
| `compileOnly` | Needed only for compilation; not present on the standard runtime classpath |
| `runtimeOnly` | Needed only at runtime; not added to `compileClasspath` |
| `testImplementation` | Dependencies for compiling/running tests |
| `testRuntimeOnly` | Dependencies needed only at test runtime |
| `annotationProcessor` | Processor for Java annotation processing, distinct from `implementation` dependencies |

These configurations depend on the **plugin**. For example, `api` is specific to `java-library`; you cannot assume every plugin provides it. For an app that needs a class from a local JAR in Java code, use `implementation files(...)`, not `runtimeOnly files(...)`.

**Distinguishing buckets from classpaths:** `implementation` is where you **declare** dependencies; `compileClasspath` and `runtimeClasspath` are configurations that Gradle **resolves** to find the actual files used for compiling/running.

### 2.2. When to Choose `api` Instead of `implementation`?

In a library module:

- If a dependency is only used **inside a method body** or implementation, prefer `implementation`.
- If a type from the dependency appears in a public method signature, public field, superclass/interface, or public annotation that consumers must see at compile time, consider `api`.
- `api` can enlarge the compile classpath of consuming projects; avoid overusing it "just to be safe."

The two dimensions are completely independent: an external dependency can be declared as `api` or `implementation`; the same applies to a project dependency. File dependencies are also placed in the appropriate configuration, despite their metadata limitations.

## 3. External Module Dependency

### 3.1. Group, Name, Version, and Repository

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

The three coordinate components:

~~~text
group             : name          : version
org.apache.commons: commons-lang3 : 3.14.0
~~~

- **group** identifies the publishing organization/namespace.
- **name** is the module/artifact.
- **version** specifies the requested version; the finally selected version may still be determined by conflict resolution or constraints.
- **repository** tells Gradle where to look for metadata and artifacts. Gradle does not enable Maven Central by default for every project; you must declare repositories according to your build model.

External dependencies do not need to be copied manually into `libs`. Gradle downloads and caches metadata/artifacts as needed when network and access permissions allow.

### 3.2. What Metadata Can Do That File Dependencies Cannot

A published module can carry:

- Coordinates, version, and artifact list.
- Its own dependencies, including transitive dependencies.
- Compile/runtime scope, variant, capability, and attribute information (depending on metadata format).
- Information required for resolution, version checking, and build reproducibility.

Suppose module A declares a dependency on module B in its metadata; when a project requests A, Gradle can include B in the appropriate graph. That is a **transitive dependency**.

Not every module has transitive dependencies. For instance, Commons Lang should not be assumed to pull in specific extra JARs purely for illustration.

### 3.3. Requested Version vs. Resolved Version

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

This requests `3.14.0`. In a complex graph, another branch may request a different version of the same module, and Gradle selects a version according to its resolution rules. Do not assert that the classpath definitely contains the exact written version without inspecting the graph.

Appropriate tools:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

Run these commands in the project that owns the dependency, or specify the project path in a multi-project build.

### 3.4. Prefer String Notation

For modern Gradle, use a single `group:name:version` string:

~~~groovy
implementation 'org.apache.commons:commons-lang3:3.14.0'
~~~

The legacy map notation such as `implementation group: ..., name: ..., version: ...` has been deprecated in Gradle 9.x and should not be used in new builds. If there is a specific classifier or extension, look up the standard notation in the Gradle documentation; do not arbitrarily turn every ZIP/JAR file into an ad-hoc string.

## 4. Project Dependency: Modules in the Same Multi-Project Build

### 4.1. Project Paths Come from `settings.gradle`

~~~text
my-product/
├── settings.gradle
├── app/build.gradle
└── core/build.gradle
~~~

**settings.gradle:**

~~~groovy
rootProject.name = 'my-product'
include('app', 'core')
~~~

**app/build.gradle:**

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
}
~~~

`:core` is a Gradle project path within the build—**not** Maven coordinates and not a filesystem path to a specific JAR.

The `:core` project must be included. If a `core` directory merely exists without being registered in `settings.gradle`, Gradle does not automatically treat it as a subproject. For nested projects, the path may be `:libs:core` depending on the `include` structure.

### 4.2. Task Dependencies Are Modeled Automatically

When `:app` consumes `:core`, Gradle can determine which classes/artifact outputs of `:core` are needed by `:app`. For example:

~~~bash
./gradlew :app:compileJava
~~~

Gradle schedules the required producer tasks of `:core` before the consumer `:app`. You do **not** need to add `dependsOn(':core:jar')` manually just to use a normal Java project dependency.

Do not assert that `:core:jar` must always run before `:app`'s `compileJava`. Gradle may select classes outputs or a JAR depending on variants and classpath optimizations. The accurate principle is that the consumer receives the required output with the appropriate task relationships.

### 4.3. Variant-Aware Resolution

The Java Library plugin provides typical variants:

- **apiElements** for compile consumers.
- **runtimeElements** for runtime consumers.

Gradle relies on attributes and consumer requirements to select a compatible variant. For `core`:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

If `core`'s code only uses Commons Lang internally, `:app` compilation sees `core`'s API without receiving Commons Lang on `compileClasspath` through `core`'s `implementation`; `:app` runtime still needs Commons Lang because `core` uses that library at runtime. This is the intended behavior: protecting the API boundary and minimizing unnecessary recompilation.

If a public API of `core` exposes a type from Commons Lang that consumers must compile against, change the appropriate declaration to:

~~~groovy
dependencies {
    api 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

This allows compile consumers to receive the API dependency. Do not convert all `implementation` declarations to `api` out of habit.

### 4.4. Projects in Another Build Do Not Automatically Become Project Dependencies

Another Git repository or an independent Gradle build cannot be referenced as `project(':core')` merely because it is named `core`. Appropriate options are:

- Publish that library to a Maven/Ivy repository and use an external module dependency.
- Use a composite build / `includeBuild` and dependency substitution when you genuinely want to develop multiple builds together.
- Reorganize into a multi-project build if the modules should share a single lifecycle.

This is why project dependencies are best suited for modules in the same build and development source.

## 5. File Dependency

### 5.1. Using `files` and `fileTree`

In `app/build.gradle`:

~~~groovy
dependencies {
    implementation files('libs/local-label.jar')
}
~~~

Gradle resolves the path relative to the **app project**, i.e., `app/libs/local-label.jar`. It does not query Maven Central or build that JAR automatically.

If there are multiple explicitly identified files:

~~~groovy
dependencies {
    implementation files('libs/a.jar', 'libs/b.jar')
}
~~~

If you truly need to scan all JARs in a directory:

~~~groovy
dependencies {
    implementation fileTree(dir: 'libs', include: ['*.jar'])
}
~~~

**Caution:** `fileTree` can pull old JARs, duplicate classes, or wrong versions onto the classpath. It does not automatically pick a "best" version via module conflict resolution. When the number of files is small and known ahead of time, explicit `files(...)` declarations are easier to audit.

### 5.2. File Dependencies Have No Module Metadata

The line:

~~~groovy
implementation files('libs/local-label.jar')
~~~

contains only a file path, without specifying group/name/version or the JAR's dependencies. If `local-label.jar` needs another library X at runtime, **Gradle will not automatically download X** just because the JAR contains bytecode referencing classes in X. You must declare X separately or convert the JAR into a module with metadata.

A JAR may contain a manifest, classes, or `module-info`; that is **not equivalent** to a Gradle file dependency having a POM or Gradle Module Metadata declaring all transitive dependencies.

### 5.3. Local JAR Conflicts

If `files('libs/foo-1.0.jar')` coexists with a newer external module `foo` and both contain the same classes, Gradle has no module version identity for the file dependency to reconcile like two modules sharing the same `group:name`.

Common risks:

- `NoClassDefFoundError` at runtime when a class is missing.
- `NoSuchMethodError` when code is compiled against a different version than at runtime.
- Duplicate classes making behavior depend on classpath order.
- Difficult license/security/provenance auditing.

Use modules with coordinates whenever possible and avoid copying multiple binary versions into `libs`.

### 5.4. File Dependencies and Publication

According to the Gradle documentation:

- File dependencies can travel along transitive classpaths **within the same build** through appropriate projects/configurations.
- File dependencies are **not** represented as coordinate-based dependencies in published POM/Ivy descriptors.
- External consumers cannot automatically download a local JAR solely from your published metadata.

Therefore, if publishing a library that requires a vendor JAR, place the vendor JAR in a Maven/Ivy repository with `group:name:version` and declare a module dependency. Do not just use `files('libs/vendor.jar')` and expect other users to automatically receive the complete classpath.

### 5.5. Task-Generated Files Need Producer Relationships

Insufficient example:

~~~groovy
dependencies {
    implementation files('build/generated/vendor.jar')
}
~~~

If `vendor.jar` only appears after another task runs, a static path does not supply task producer information by itself. You need a proper task output/artifact/provider wiring approach, or ensure the JAR is prepared before the build.

For JARs built by your team from source, a **project dependency** is usually simpler and more reliable because Gradle understands the producer–consumer relationship. For external JARs with a release lifecycle, a **module dependency** is better because it has coordinates and metadata.

### 5.6. A Repository on Disk Is Still a Repository

Example of a local Maven repository located in a directory:

~~~groovy
repositories {
    maven {
        url = uri('../local-maven-repo')
    }
}

dependencies {
    implementation 'com.example:vendor-lib:1.2.3'
}
~~~

This is an **external module dependency** even though the repository is on disk, provided the artifacts have proper layout and metadata. Local vs. remote location does **not** classify the dependency; how Gradle identifies and resolves the component is what decides.

## 6. Java 17 Lab: Combining All Three Dependency Kinds

We will build an application runnable with Gradle:

- `:core` uses Commons Lang resolved from Maven Central.
- `:app` uses a public class from `:core` via a project dependency.
- `:app` uses a class packaged into `local-label.jar` via a file dependency.

**Expected output when running the application:** a single line `Hello Java [local]`.

### 6.1. Structure

~~~text
dependency-kinds-lab/
├── settings.gradle
├── gradlew                       # generated when creating the Wrapper
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/GreetingFormatter.java
├── app/
│   ├── build.gradle
│   ├── libs/
│   │   └── local-label.jar       # produced by the javac/jar step
│   └── src/main/java/demo/app/App.java
└── vendor-src/
    └── demo/vendor/LocalLabel.java
~~~

Initially, you only need to create `settings.gradle`, the two `build.gradle` files, and the three `.java` files. The Wrapper files or JAR appear after their respective generation steps.

### 6.2. Root `settings.gradle`

~~~groovy
rootProject.name = 'dependency-kinds-lab'

include('core', 'app')

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

- `include` registers both `:core` and `:app` in the build.
- Maven Central acts as the shared source for external modules.
- No `repositories` block is needed in each `build.gradle` in this example because `dependencyResolutionManagement` is configured in settings.
- Network connectivity and repository access are required for the first resolution of Commons Lang; the vendor file is not downloaded from Maven Central.

### 6.3. Module `core` and the External Dependency

**core/build.gradle:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

**core/src/main/java/demo/core/GreetingFormatter.java:**

~~~java
package demo.core;

import org.apache.commons.lang3.StringUtils;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String greet(String name) {
        return "Hello " + StringUtils.capitalize(name);
    }
}
~~~

- `:core` needs Commons Lang to compile because it calls `StringUtils.capitalize`.
- The public method `greet` returns a JDK `String` and takes a `String`; it **does not expose any Commons Lang type** to consumers. Using `implementation` is appropriate.
- `capitalize("java")` produces `"Java"`.

### 6.4. Module `app` and Project/File Dependencies

**app/build.gradle:**

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.app.App'
}

dependencies {
    implementation project(':core')
    implementation files('libs/local-label.jar')
}
~~~

**app/src/main/java/demo/app/App.java:**

~~~java
package demo.app;

import demo.core.GreetingFormatter;
import demo.vendor.LocalLabel;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String line = GreetingFormatter.greet("java")
                + " " + LocalLabel.suffix();
        System.out.println(line);
    }
}
~~~

App needs **two classes**:

1. `GreetingFormatter` from `:core`, built by Gradle with the appropriate variant selected.
2. `LocalLabel` from the JAR in `app/libs`, which must be prepared before `app` compiles.

Commons Lang is not a direct dependency in `app/build.gradle` because `app` does not use `StringUtils`. At runtime, the external library still needs to appear on the runtime classpath so `core`'s code can execute.

### 6.5. Java File to Package as a Local JAR

**vendor-src/demo/vendor/LocalLabel.java:**

~~~java
package demo.vendor;

public final class LocalLabel {
    private LocalLabel() {
    }

    public static String suffix() {
        return "[local]";
    }
}
~~~

This is source code **to produce a binary for the file dependency**, not a Java source set directory of `app`. Therefore, Gradle's `app` project does not compile this file automatically. The next step uses `javac`/`jar` from JDK 17.

### 6.6. Preparing `local-label.jar`

Execute **from the `dependency-kinds-lab` root**.

Linux/macOS:

~~~bash
mkdir -p app/libs build/vendor-classes
javac -encoding UTF-8 -d build/vendor-classes vendor-src/demo/vendor/LocalLabel.java
jar --create --file app/libs/local-label.jar -C build/vendor-classes .
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force app\libs, build\vendor-classes | Out-Null
javac -encoding UTF-8 -d build\vendor-classes vendor-src\demo\vendor\LocalLabel.java
jar --create --file app\libs\local-label.jar -C build\vendor-classes .
~~~

Explanation:

- `javac` compiles package `demo.vendor` into `build/vendor-classes/demo/vendor/LocalLabel.class`.
- `jar` packages the `.class` files into `app/libs/local-label.jar`.
- The `-C build/vendor-classes .` option takes the contents of the classes directory so the proper package path is placed inside the JAR.

Verify the file:

~~~bash
jar --list --file app/libs/local-label.jar
~~~

The listing may include a manifest and other entries; the important class entry is:

~~~text
demo/vendor/LocalLabel.class
~~~

**This is a lesson about file dependencies, not a recommended CI workflow.** You manually created the JAR before running Gradle, so Gradle has no awareness of external `javac`/`jar` commands outside the build. For long-term projects, move `vendor-src` into its own Gradle project or publish the JAR to a repository, rather than relying on a manual file that exists only on one person's machine.

### 6.7. Running the Application

If the project has a Gradle Wrapper:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

If there is no Wrapper yet, use a compatible installed Gradle to run `gradle wrapper` once from the root, then use the generated scripts. The necessary Wrapper files should be committed in real projects.

With the exact code and JAR above, an appropriate JDK 17/toolchain, and Gradle resolving Commons Lang successfully, the **stdout line printed by `App.main`** is:

~~~text
Hello Java [local]
~~~

Part-by-part explanation:

- `GreetingFormatter.greet("java")` returns `"Hello Java"` using `StringUtils.capitalize` from the external dependency.
- `LocalLabel.suffix()` returns `"[local]"` from `local-label.jar`.
- `App` concatenates them with a space and prints the result.

Gradle logs, dependency download notices, and task graph output can vary by version and environment. The stdout block above records only the line guaranteed to be produced by the application.

### 6.8. Why Don't We Need to Build `core` into a JAR Manually?

The line `implementation project(':core')` describes a producer/consumer relationship at the project level. When compiling/running `app`, Gradle determines the appropriate outputs from `core` and the tasks that produce them. You do not need to copy `core/build/libs/*.jar` into `app/libs`.

Do not assume Gradle always runs `core:jar` before `app:compileJava`; some Java compilation paths may use classes outputs directly. The accurate conclusion is that **Gradle automatically manages task dependencies and variants/artifacts for project dependencies**.

By contrast, `files('libs/local-label.jar')` is just a file path. If you delete the JAR before running `app`, the `LocalLabel` class may not be found during compilation. The `run` task does not automatically know how to re-run `javac`/`jar` outside Gradle.

## 7. Observing the Dependency Graph and Classpath

Run the following commands from the lab root.

### 7.1. Inspecting `compileClasspath` and `runtimeClasspath`

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

You should see a branch referencing `project :core`. Commons Lang is in `core`'s `implementation`, so it can appear in `app`'s `runtimeClasspath` without being exposed in `app`'s `compileClasspath` via `core`'s API.

File dependencies may appear in the report as a file collection depending on the Gradle version; do not guess every exact line of report formatting. Inspect the classpath information that the build actually resolves.

### 7.2. Identifying the External Module in Use

~~~bash
./gradlew :core:dependencies --configuration compileClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

- `:core` needs Commons Lang to compile.
- `:app` runtime needs this library to execute `core`'s code.
- `dependencyInsight` explains how Gradle selects a version when a module appears in the resolved graph.

Do not expect a file dependency to provide the same kind of `group:name:version` for running version conflict analysis. For JAR files, inspect the path, hash, manifest, and actual binary.

### 7.3. Checking Project Paths

~~~bash
./gradlew projects
~~~

You should see `:app` and `:core`. If not, fix `settings.gradle`/`include` before troubleshooting project dependencies.

### 7.4. Cache and Offline Mode

After an online build has resolved the external library:

~~~bash
./gradlew :app:run --offline --quiet
~~~

The command can succeed when the Gradle Wrapper, JDK, and required external dependencies are already available; **offline mode does not create `local-label.jar`**. Gradle's dependency cache is separate from file dependencies in `app/libs`.

## 8. Understanding `api` vs. `implementation` by Example

In `:core`:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

With the public signature:

~~~java
public static String greet(String name)
~~~

the consumer does not need Commons Lang to compile a call to `greet`.

If a public method of `core` instead returns a type belonging to Commons Lang, for example:

~~~java
// Illustrating the API aspect only; do not change the lab code.
public static org.apache.commons.lang3.tuple.Pair<String, String> pair() {
    return org.apache.commons.lang3.tuple.Pair.of("left", "right");
}
~~~

the consumer must know the `Pair` type at compile time; in that case `core` should consider:

~~~groovy
dependencies {
    api 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

**Two different axes:** External/project/file answers where the dependency comes from; `api`/`implementation` describes the classpath relationship with consumers. A project dependency can also be `api` when it is part of the library's public API.

## 9. When Should You Avoid File Dependencies?

Signs you should migrate from a file dependency to a module or project:

1. Multiple developers use it, but each stores the JAR in a different location.
2. Clean CI lacks the binary, so the build only succeeds on a "manually prepared" machine.
3. The JAR requires other dependencies, but has no metadata for automatic resolution.
4. Both `foo-1.0.jar` and `foo-2.0.jar` coexist and cause duplicate classes.
5. You publish a library for consumers outside the build and want them to resolve dependencies automatically.
6. You need inventory tracking, version upgrades, or license, provenance, and vulnerability checks.
7. The JAR is actually built from source in the same repository you own.

Alternatives:

- **Use a project dependency** if you have the source and the module belongs in the same build.
- **Publish the binary to a Maven/Ivy repository** with `group:name:version` and proper metadata if it is an independently managed artifact.
- **Keep a file dependency under control** if it is only a temporary legacy binary; document a checksum/version policy and ensure every CI/dev environment has the exact file before the build.

**Do not confuse a Maven repo on disk with a file dependency.** The following is still an external module dependency if the repository has standard layout and metadata:

~~~groovy
repositories {
    maven {
        url = uri('../local-maven-repo')
    }
}

dependencies {
    implementation 'com.example:vendor-lib:1.2.3'
}
~~~

Local vs. remote location is not the classification criterion; **module identity and resolution mechanism** are what matter.

## 10. Common Errors and Diagnostics

### 10.1. `Could not find group:name:version`

**Common causes:** Wrong coordinates, unpublished artifact, missing repository, wrong authentication/proxy/TLS, or running `--offline` with an incomplete cache.

**Fix:** Verify `group`/`name`/`version` and actual repository configuration. `--refresh-dependencies` helps when metadata may be stale, but cannot fix wrong coordinates or missing access permissions.

### 10.2. `Project with path ':core' could not be found`

**Cause:** `settings.gradle` does not include `core`, or you are running a different build.

**Fix:** Check the root directory and `include('core')`, run `./gradlew projects`, and fix the project path; downloading a JAR from Maven Central is not the solution.

### 10.3. `Package demo.vendor does not exist`

**Cause:** `app/libs/local-label.jar` has not been created, wrong path, the JAR does not contain classes in the expected package, or `runtimeOnly` was declared instead of `implementation` when Java source needs it for compilation.

**Fix:** Verify `app/libs/local-label.jar` exists, run `jar --list`, and fix the file path and configuration if needed.

### 10.4. `NoClassDefFoundError` / `NoSuchMethodError` at Runtime

**Possible causes:** Local JAR missing transitive libraries, duplicate classes across two JARs, compile/runtime version mismatch, or the application only packages its own classes without runtime dependencies.

**Fix:** Compare `runtimeClasspath` with `compileClasspath`, use `dependencyInsight` for external modules, and use `jar --list`/checksums for file dependencies. Do not assume the Java plugin's `jar` task produces a fat JAR by default.

### 10.5. Editing `core` Source, but `app` Uses Old Classes

**Cause:** `app` still depends on a `core-old.jar` file or has duplicate classes instead of using only `project(':core')`.

**Fix:** Remove the old copied JAR from configuration and use a project dependency so Gradle automatically tracks the proper producer outputs.

### 10.6. `app` Cannot Import Commons Lang Even Though `core` Has the Dependency

**Cause:** In `java-library`, `core`'s `implementation` dependencies are not automatically exposed on `app`'s `compileClasspath`.

**Fix:** If `app` uses Commons Lang directly, declare it directly in `app`; if `core`'s public API exposes Commons Lang types, consider `api` in `core`.

### 10.7. Library Published, but Consumers Are Missing the Local JAR

**Cause:** File dependencies do not become coordinate-based module dependencies in the published descriptor.

**Fix:** Publish the JAR to a module repository and declare the appropriate version, or organize a separate distribution depending on the use case.

### 10.8. `implementation` Does Not Run as a Task

`implementation` is a configuration for declaring dependencies, not a task. Use `:app:dependencies` to view the graph and `:app:run` to run Java; do not invoke `./gradlew implementation` as a build action.

### 10.9. Task-Generated File, but Compilation Runs First

Simply writing `files('build/generated/lib.jar')` does not guarantee a task dependency. Wire the output `Provider`/artifact producer properly, or use a project module; do not rely on the file happening to exist from a previous build.

## 11. Checklist for Reviewing a New Dependency

1. Is the source a published module, a project in the same build, or a local file?
2. Does the configuration match compile/runtime/test usage?
3. For external dependencies: are `group`/`name`/`version` and repositories accurate?
4. For project dependencies: is the project path included and is the variant appropriate?
5. For file dependencies: is the path relative to the right project, is the binary available in clean CI, and are its version/checksum clear?
6. Are required transitive dependencies/metadata present?
7. Does any public API require `api` instead of `implementation`?
8. Do two JARs contain duplicate classes or incompatible versions?
9. Do changes in producer source properly update the consumer?
10. When published, can consumers outside the build resolve dependencies automatically?
11. Are there license/security/supply-chain risks to monitor?
12. Have you inspected the resolved dependency graph rather than only looking at the lines in `dependencies { ... }`?

## 12. Self-Check Exercises

**Exercise 1.** Write three lines of Gradle Groovy DSL: use Commons Lang 3.14.0 from Maven Central, module `:shared` in the same build, and file `libs/legacy.jar`, all for compile/runtime.

**Exercise 2.** Why doesn't `project(':shared')` work if `settings.gradle` has not included `shared`, even though the `shared` directory exists?

**Exercise 3.** `legacy.jar` needs Jackson at runtime, but it is a file dependency without a POM. Will Gradle automatically download Jackson?

**Exercise 4.** `core` uses Commons Lang only inside a method body. With `java-library`, should you choose `api` or `implementation`? Which dependencies does `app` receive at compile time vs. runtime?

**Exercise 5.** If a public method in `core` returns `org.apache.commons.lang3.tuple.Pair`, should `core` use `api` or `implementation`?

**Exercise 6.** `app` imports `StringUtils` directly; currently Commons Lang is only an `implementation` dependency of `core`. How should you handle the dependency in `app`?

**Exercise 7.** If `fileTree('libs')` contains `foo-1.0.jar` and `foo-2.0.jar`, will Gradle automatically pick one file like module version conflict resolution?

**Exercise 8.** You publish a module that has `files('libs/private.jar')`; can external consumers rely on the POM to automatically download `private.jar`?

**Exercise 9.** A JAR file is created by a custom task in the build; is declaring only `files('build/generated/a.jar')` enough for Gradle to automatically run the JAR-producing task before compilation?

**Exercise 10.** Why might `:app:dependencies --configuration runtimeClasspath` display more dependencies than the lines declared directly in `app/build.gradle`?

**Exercise 11.** When using `implementation project(':core')`, do you need to manually add `dependsOn(':core:jar')` for every consumer? Why or why not?

**Exercise 12.** Does the default `jar` task turn all `implementation` dependencies into a single JAR containing all classes?

### Suggested Answers

1. `implementation 'org.apache.commons:commons-lang3:3.14.0'`; `implementation project(':shared')`; `implementation files('libs/legacy.jar')`. Requires appropriate source and repository configuration.
2. Project paths must be registered in `settings.gradle`; Gradle does not automatically infer them from arbitrary directories.
3. No. File dependencies carry no transitive metadata; you must declare Jackson separately or use a module with metadata.
4. `implementation` is the right choice when `core` uses it internally; `app` compilation sees `core`'s API without seeing Commons Lang through `implementation` by default, while `app` runtime can include Commons Lang because `core` needs it.
5. `api`, if `Pair` is genuinely part of the public API needed for consumers to compile.
6. `app` should declare Commons Lang directly when using it directly; do not blindly change all of `core`'s dependencies to `api`.
7. No. `fileTree` can put both JARs onto the classpath.
8. No. The published descriptor does not automatically provide a module dependency for that local JAR.
9. Not necessarily. You need to connect the artifact with a `TaskProvider`/producer or generate the file prior to the build through a controlled workflow.
10. Because of transitive dependencies, project dependencies, and variant-aware resolution.
11. No. Gradle models producer/consumer tasks via project dependencies and variants.
12. No. The default `jar` task packages the project's own outputs; use a distribution or appropriate packaging if you need to bundle runtime dependencies.

## Official References

- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): module/project/file kinds, syntax, and file dependency characteristics.
- [Gradle — Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html): repositories, resolution, and dependency sources.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): including projects and project dependencies.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`, variants, and compile/runtime classpaths.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): configuration buckets and resolvable classpaths.
- [Gradle — Dependency Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): version constraints, dynamic/changing dependencies, and identifying versions of file dependencies.
- [Gradle — Dependency Insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): inspecting trees and version decisions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying artifacts/metadata when supply-chain control is required.

**Key takeaway:** External dependencies use **repositories and `group:name:version`**; project dependencies use **project paths and Gradle's task/variant model**; file dependencies use **file paths without module metadata**. Choose the right source and configuration, and inspect the resolved classpath. For long-lived systems, prefer versioned mechanisms, metadata, and reproducible build/publish workflows.
