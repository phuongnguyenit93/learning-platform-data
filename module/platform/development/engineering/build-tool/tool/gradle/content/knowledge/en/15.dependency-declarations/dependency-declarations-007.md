# Local Dependencies from `files`, `fileTree`, and Metadata Limitations in Gradle

## 1. Context and Objectives

A Java project sometimes needs a JAR that exists only locally on disk, was delivered by a vendor as a binary, or has not yet been published to a Maven/Ivy repository. Gradle lets you place that JAR onto the classpath using `files(...)` or collect multiple files by filename pattern using `fileTree(...)`. These two APIs are convenient, yet often misunderstood: **putting a JAR onto the classpath does not mean Gradle understands the JAR as a module with group, version, transitive dependencies, and variants**.

This lesson helps you:

- Declare file dependencies in the proper scope using **Gradle Kotlin DSL** (`build.gradle.kts`).
- Distinguish `files("libs/a.jar")` from `fileTree("libs") { include("*.jar") }` and module dependencies `group:name:version`.
- Understand why local JARs **carry no module metadata** and Gradle does not automatically resolve transitive dependencies for them.
- Build and run a **Java 17+** application using a local JAR entirely with JDK tools and the Gradle Wrapper.
- Spot issues caused by missing transitives, duplicate classes, FileTree ordering, compile/runtime differences, and artifact publication.
- Wire a **task-generated** JAR to its producer via task-output providers or `builtBy`.
- Know when to migrate to a **project dependency** or a published module with POM/Gradle Module Metadata.
- Diagnose with `dependencies`, `jar --list`, `jdeps`, Gradle logs, and an independent consumer project.

`./gradlew` commands illustrate Linux/macOS; use `.\gradlew.bat` on Windows PowerShell. Places with non-standalone snippets are clearly marked; do not assume a demo file that does not yet exist will appear automatically.

## 2. Three Different Dependency Types

| Type | How It Is Declared | What Does Gradle Know? | Characteristics |
| --- | --- | --- | --- |
| **Module dependency** | `implementation("org.example:lib:1.0")` | Module coordinates, metadata from repository, potentially versions/variants/transitives. | Best for published and shared libraries. |
| **Project dependency** | `implementation(project(":lib"))` | Project component, outgoing variants, tasks, and dependency edges within the build. | Best for source modules in the same build. |
| **File dependency** | `implementation(files("libs/lib.jar"))` | A file path or collection of files added to a configuration. | No module metadata; transitives cannot be inferred automatically. |
| **FileTree dependency** | `implementation(fileTree("libs") { include("*.jar") })` | Files matched by a pattern. | Still a file dependency; file ordering is not guaranteed. |

**Key point:** in `implementation(files("libs/a.jar"))`, `implementation` specifies the usage scope (configuration), whereas `files(...)` specifies that the source is a file or set of files, **not** a module from a repository. Gradle can still fingerprint JAR contents as a classpath input for `JavaCompile`; lacking **module metadata** does not mean Gradle is blind to byte-level changes in the file.

### From Module to Artifact

For ordinary module dependencies, Gradle reads metadata such as `.module`, Maven `pom.xml`, or Ivy `ivy.xml` to determine dependencies, version rules, and variants before resolving artifacts. With `files(...)`, Gradle already has a direct file path, so **there is no graph metadata to trace transitive JARs**. A filename like `commons-codec-1.15.jar` that looks like a Maven artifact does not automatically inject `group = commons-codec` and `version = 1.15` into Gradle's component model.

## 3. `files(...)`: Listing Files Directly

Basic usage in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation(files("libs/vendor-api.jar"))
    runtimeOnly(files("libs/vendor-runtime.jar", "libs/vendor-bridge.jar"))
    testImplementation(files("libs/test-helper.jar"))
}
~~~

This is a **syntax template**, assuming those JARs actually exist. No dependency is downloaded automatically just because you wrote a filename.

- `implementation(files(...))` puts the JAR on the standard Java project compile and runtime classpaths.
- `compileOnly(files(...))` serves compilation only and is not automatically on the runtime classpath.
- `runtimeOnly(files(...))` is available at runtime, insufficient for main source to import classes directly at compile time.
- `testImplementation(files(...))` serves the test source set without automatically placing the JAR in production artifacts.
- These buckets exist once the Java, Java Library, Application, or another appropriate plugin is applied. Writing `dependencies` in an empty project does not create `implementation` on its own.

The path `libs/vendor-api.jar` is **relative to the project** being configured. In a multi-project build, `app/build.gradle.kts` with `files("libs/x.jar")` normally points to `app/libs/x.jar`, not automatically to root `libs/x.jar`. If you need a file at the root, point to it explicitly with the appropriate Gradle layout API; avoid machine-specific absolute paths like `C:\Users\alice\Downloads\vendor.jar`.

### Multiple Explicit Files

~~~kotlin
dependencies {
    implementation(files("libs/a.jar", "libs/b.jar", "libs/c.jar"))
}
~~~

This lets reviewers see the exact list of files. Do not "optimize" by switching to a glob when you only have a few JARs: a new file should not silently enter the classpath. `files` is not a Maven module download syntax: `repositories { mavenCentral() }` does not make Gradle fetch transitive metadata for path-specified files.

## 4. Runnable Java 17 Hands-On Lab Without External Repositories

Goal: compile a Java class into `libs/local-greeter.jar` yourself, then run a Gradle application using that class. All code compiles with JDK 17+.

### 4.1. Structure

~~~text
local-dependency-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/local/java/demo/local/LocalGreeter.java
├── src/main/java/example/App.java
└── libs/
    └── local-greeter.jar   # to be created with JDK jar
~~~

Assuming you already have a working Gradle Wrapper in the test project. `settings.gradle.kts`:

~~~kotlin
rootProject.name = "local-dependency-demo"
~~~

`src/local/java/demo/local/LocalGreeter.java`:

~~~java
package demo.local;

public final class LocalGreeter {
    private LocalGreeter() {
    }

    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

`src/main/java/example/App.java`:

~~~java
package example;

import demo.local.LocalGreeter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(LocalGreeter.greet("Gradle"));
    }
}
~~~

### 4.2. Build Script

Complete `build.gradle.kts`:

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.App")
}

dependencies {
    implementation(files("libs/local-greeter.jar"))
}
~~~

No `mavenCentral()` is required because this library is a file dependency. `application` includes Java support and creates the `run` task; the Java toolchain requires a matching JDK 17 or configured provisioning.

### 4.3. Creating the JAR with the JDK

Linux/macOS, run at root:

~~~bash
mkdir -p libs build/local-classes
javac -encoding UTF-8 -d build/local-classes src/local/java/demo/local/LocalGreeter.java
jar --create --file libs/local-greeter.jar -C build/local-classes .
jar --list --file libs/local-greeter.jar
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force libs | Out-Null
New-Item -ItemType Directory -Force build/local-classes | Out-Null
javac -encoding UTF-8 -d build/local-classes src/local/java/demo/local/LocalGreeter.java
jar --create --file libs/local-greeter.jar -C build/local-classes .
jar --list --file libs/local-greeter.jar
~~~

`javac -encoding UTF-8` preserves Unicode strings when sources are saved as UTF-8. `jar --create` packages `demo/local/LocalGreeter.class` into `libs/local-greeter.jar`. `jar --list` displays the entries, where the class above should appear. Do not invoke `javac` from `build.gradle.kts` at configuration time as a side effect just to build the JAR; this is an external step to prepare sample input outside Gradle.

### 4.4. Running and Confirming Output

~~~bash
./gradlew -q run
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Stdout from `example.App.main` is:

~~~text
Xin chào, Gradle!
~~~

Other Gradle/daemon messages depend on version and environment, especially the first time a toolchain is resolved. If you do not see the output, check `jar --list`, package name, classpath, file path, and the status of `compileJava`.

Key takeaways:

1. App **compiles** because Gradle puts the JAR file onto `compileClasspath`.
2. App **runs** because the JAR is placed onto `runtimeClasspath`.
3. Gradle **does not automatically know group, version, or transitive metadata** solely from `libs/local-greeter.jar`.
4. If you modify `LocalGreeter`, recreate the JAR, and run again, Gradle can detect the changed classpath input. **Lacking module metadata does not mean skipping JAR content in up-to-date checks**.
5. Running `dependencyInsight` with an invented group/name does not turn a local file into a module: inspect paths, classpaths, and artifact contents when diagnosing.

## 5. `fileTree(...)`: Selecting a Group of Files by Pattern

When a vendor supplies a directory containing multiple JARs:

~~~text
libs/
├── core.jar
├── helper.jar
├── helper-sources.jar
├── tools/
│   ├── image.jar
│   └── debug-tool.jar
└── docs/
    └── notes.txt
~~~

Listing all JARs:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation(fileTree("libs") {
        include("**/*.jar")
        exclude("**/*-sources.jar")
        exclude("**/*-javadoc.jar")
        exclude("**/debug-*.jar")
    })
}
~~~

`fileTree("libs")` creates a FileTree rooted at that directory. `include`/`exclude` filters files using **glob patterns**. `**/*.jar` fits when subdirectories are included; `*.jar` is commonly used for JARs directly in the top directory. When restricting to a specific kind of JAR, use clear naming conventions and inspect the actual matched file set.

### Quick Comparison with `files`

| Aspect | `files("libs/a.jar", "libs/b.jar")` | `fileTree("libs") { include("*.jar") }` |
| --- | --- | --- |
| What is selected? | Two explicit paths. | Every file matching the pattern. |
| Adding a new file | Does not automatically become a dependency. | Can be picked up automatically. |
| Reviewing build logic | Explicit list visible in script. | Requires inspecting directory contents. |
| File ordering | Explicit list is easier to control. | **Not guaranteed stable by Gradle**. |
| Group/version | None. | None. |
| Transitive metadata | None. | None. |
| Module conflict resolution | Not applied as module-identity dependencies. | Also not applied. |
| Reproducibility | Better when file bytes and paths are fixed. | Prone to drift when file set/order changes. |

**Important note from Gradle documentation:** the order of files in a `FileTree` can vary **even on the same machine**. This affects tasks with classpath/order-sensitive inputs and cache hit rates. Do not use `fileTree` to select "the newest JAR" or "the preferred JAR", or treat glob order as a version resolution policy.

### Pitfalls of Overly Broad Globs

- The directory contains both `library-1.0.jar` and `library-2.0.jar`: both may enter the classpath, with no module conflict resolution to pick one version.
- The directory has `library-sources.jar` or `library-javadoc.jar`: `fileTree` can accidentally pull them onto `runtimeClasspath`.
- A new JAR placed in `libs` by an IDE or download: it joins the classpath even though the build script did not change.
- Different JVMs, Gradle versions, or tasks may handle classpath ordering slightly differently; if **duplicate classes sharing package and name** exist across multiple JARs, runtime behavior becomes unpredictable.

With a small number of files, **prefer explicit `files`**. For long-term shared libraries, **prefer publishing modules with real metadata**.

## 6. Metadata Limitations: How Do They Differ from Module Dependencies?

A module from a Maven/Ivy/Gradle repository can provide:

- **group:name:version** identity, origin, and version metadata.
- Lists of other dependencies it requires (transitives).
- Scopes and version constraints.
- Gradle variants/attributes, capabilities, artifact variants, and Java API/runtime separation.
- Organized artifact publication with integrity checks per repository policy.

A file dependency describes only a file: `libs/vendor.jar`. Gradle does not open the JAR and "guess a POM" or the libraries it requires.

### Consequence 1: No Automatic Resolution of Transitive Dependencies

Suppose `vendor-client.jar` was compiled against APIs from `commons-codec`. Simply declaring:

~~~kotlin
dependencies {
    implementation(files("libs/vendor-client.jar"))
}
~~~

**Does not** cause Gradle to add `commons-codec:commons-codec`. If `vendor-client`'s public method signatures expose types from codec, you may hit **compile** errors. If the app calls a method that loads codec internally at runtime, compilation may succeed while execution throws `NoClassDefFoundError` or `ClassNotFoundException`.

Temporary workaround once you know the exact dependency:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation(files("libs/vendor-client.jar"))
    implementation("commons-codec:commons-codec:1.15")
}
~~~

Gradle now treats `commons-codec` as a **separate direct dependency of the application**, not a transitive edge recovered from `vendor-client.jar`'s metadata. If the vendor provides an official POM, it is far better to consume or publish the module properly instead of maintaining manual JAR lists.

### Consequence 2: No Version Conflict Resolution by Module Identity

Two files `libs/codec-1.11.jar` and `libs/codec-1.15.jar` lack group/name identity for Gradle to recognize them as two versions of **the same module** and pick one. If both land on the classpath, they may contain classes with identical FQCNs where the JVM picks whichever comes first. A **dependency constraint** such as `constraints { implementation("commons-codec:commons-codec:1.15") }` affects only **module identities** in the graph; it does not swap out `codec-1.11.jar` for another JAR.

Similarly, a version catalog alias only references module coordinates; it does not attach logical version semantics to JARs in `libs/`.

### Consequence 3: Variant and Capability Metadata Are Lost

For module/project dependencies with metadata, Gradle can choose the `java-api` variant at compile time and `java-runtime` at runtime, and resolve capability conflicts. With a local JAR, you place **that exact file** into the chosen configuration. Gradle does not know which local JAR is an API variant, a runtime variant, targeted at Java 17, or carrying a feature unless you model it explicitly.

### Consequence 4: Audit Tools Lack Complete Information

A descriptive JAR filename still does not prove publisher, version, license, or provenance. Tools reading only the module dependency graph may miss local binaries. For vendor JARs, track checksums, download sources, licenses, versions, and update plans outside the graph when metadata is absent. Do not use local JARs to bypass dependency security governance policies.

## 7. Two-JAR Experiment: App Fails at Runtime Due to Missing Transitive Dependency

A Java 17 example without external libraries directly illustrates the consequence of missing metadata.

### Two Independent Source Classes

`src/local/java/demo/base/BaseFormatter.java`:

~~~java
package demo.base;

public final class BaseFormatter {
    private BaseFormatter() {
    }

    public static String format(String name) {
        return "Hello, " + name;
    }
}
~~~

`src/local/java/demo/adapter/Adapter.java`:

~~~java
package demo.adapter;

import demo.base.BaseFormatter;

public final class Adapter {
    private Adapter() {
    }

    public static String message() {
        return BaseFormatter.format("Gradle");
    }
}
~~~

Create both JARs with JDK 17 on Linux/macOS:

~~~bash
mkdir -p libs build/base-classes build/adapter-classes
javac -d build/base-classes src/local/java/demo/base/BaseFormatter.java
jar --create --file libs/base.jar -C build/base-classes .
javac -cp libs/base.jar -d build/adapter-classes src/local/java/demo/adapter/Adapter.java
jar --create --file libs/adapter.jar -C build/adapter-classes .
~~~

On Windows PowerShell, create `libs` and the two `build/...-classes` directories first with `New-Item -ItemType Directory -Force ... | Out-Null`, then run the same `javac` and `jar` commands. `Adapter.class` uses `BaseFormatter.class`, yet `adapter.jar` **does not contain** `BaseFormatter`.

`src/main/java/example/App.java`:

~~~java
package example;

import demo.adapter.Adapter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Adapter.message());
    }
}
~~~

`settings.gradle.kts` names the project, and `build.gradle.kts` uses `application` with `mainClass` set to `example.App`. Initially declare only:

~~~kotlin
dependencies {
    implementation(files("libs/adapter.jar"))
}
~~~

`App` only needs `Adapter` to compile, and `message()` returns `String`, so compilation succeeds. When run, however, the JVM tries to load `demo.base.BaseFormatter`, which is **missing from `runtimeClasspath`**. A typical error is:

~~~text
java.lang.NoClassDefFoundError: demo/base/BaseFormatter
~~~

This is the **expected error category**, not the full immutable JVM/Gradle stacktrace. Add the missing file:

~~~kotlin
dependencies {
    implementation(files("libs/adapter.jar", "libs/base.jar"))
}
~~~

Run `./gradlew -q run`; stdout from `main` is:

~~~text
Hello, Gradle
~~~

**Root cause:** compiling `adapter.jar` against `base.jar` does **not turn** "adapter depends on base" into Gradle module metadata. Consumers receive only the JARs explicitly declared. If the two JARs were published as modules with POM/Gradle Module Metadata describing their relationship, consumers would receive `base` transitively.

## 8. How Are File Dependencies Published?

This is a critical limitation explicitly documented by Gradle: **file dependencies are not included in published dependency descriptors** (POM/Ivy/Gradle module publications in the way normal module dependencies are declared). Consequently, a library relying on `api(files("libs/vendor-api.jar"))` inside a monorepo **is not sufficient** to ensure repository consumers receive `vendor-api.jar`.

Example project `:sdk`:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api(files("libs/vendor-api.jar"))
}
~~~

If project `:app` in the same build uses `implementation(project(":sdk"))`, `:sdk`'s file dependency may participate in **transitive dependencies within the same build**, depending on the variant/model. Gradle documentation notes this capability. However, once `:sdk` is **published** as a module so an **independent build** declares `implementation("com.company:sdk:1.0")`, the published dependency descriptor carries no corresponding module dependency for `vendor-api.jar`. External consumers may fail with missing classes.

**Do not conflate these two facts:**
- Within **the same build**, file dependencies can be propagated via project dependencies.
- In **published component metadata**, file dependencies are not automatically converted into published dependencies for external consumers.

**Solution:** publish the vendor binary as a `group:name:version` module with proper metadata and its actual transitives, then have `:sdk` declare a module dependency in `api` or `implementation` as appropriate. After publishing, create an **independent consumer project** consuming only the repository/published artifacts and run compile and runtime tests. Do not assume safety merely because your monorepo build passes.

## 9. When a JAR Is Generated by Another Gradle Task

If `libs/vendor.jar` already exists before the build starts, `files(...)` simply points to the path. However, if the file is produced by a **producer task**, do not write bare `files("build/generated/helper.jar")` expecting Gradle to know it must run the producer before the consumer.

There are two separate concerns:

1. **Task dependency / producer association** so the file is built before the consuming task reads it.
2. **Module metadata** for transitive dependencies, variants, and versions. Having concern 1 does not automatically grant concern 2.

### File Collection from a TaskProvider

Illustrative `build.gradle.kts` snippet:

~~~kotlin
plugins {
    java
}

val generateLocalJar by tasks.registering(Jar::class) {
    archiveFileName.set("generated-helper.jar")
    destinationDirectory.set(layout.buildDirectory.dir("generated-jars"))
    from(layout.projectDirectory.dir("prebuilt-classes"))
}

dependencies {
    implementation(files(generateLocalJar))
}
~~~

This snippet **assumes the `prebuilt-classes` directory already contains `.class` files**; the `Jar` task does not compile sources. `files(generateLocalJar)` uses the TaskProvider's output and carries task dependency metadata so Gradle orders the producer before the consumer. For Java sources within the same build, `project(":lib")` is usually the better choice when possible.

### When You Only Know the Output Path: `builtBy`

Another illustrative snippet — **do not paste alongside an identically named task without redesigning**:

~~~kotlin
val localJar = files(
    layout.buildDirectory.file("generated-jars/generated-helper.jar")
) {
    builtBy("generateLocalJar")
}

dependencies {
    implementation(localJar)
}
~~~

Here `builtBy` specifies which task builds the file; **it does not create the file itself**, nor does it add POM/module metadata. The `generateLocalJar` task must actually exist and produce the corresponding output. If the producer needs proper inputs/outputs for up-to-date checks and the Build Cache, declare those accurately as well.

**Anti-pattern:**

~~~kotlin
dependencies {
    implementation(files("build/generated-jars/generated-helper.jar"))
}
~~~

If the JAR is generated by another task without producer association, Gradle may compile before the file exists or pick up a stale file left in the build directory. Never use `afterEvaluate` or write files during configuration to "fix" ordering; declare proper task relationships and outputs.

## 10. `flatDir` Does Not Produce Standard Metadata Either

Commonly seen in legacy projects:

~~~kotlin
repositories {
    flatDir {
        dirs("libs")
    }
}

dependencies {
    implementation("legacy:vendor-client:1.0")
}
~~~

`flatDir` can locate artifacts by filename and synthesize **minimal metadata** from the present JAR. However, it **does not support full POM/Ivy metadata** and therefore does not know `vendor-client`'s real transitive dependencies. Gradle recommends **avoiding flatDir** whenever a proper repository can be used.

| Approach | Repository Lookup? | Reads Real POM/Gradle Module Metadata? | Resolves Transitives Automatically? |
| --- | --- | --- | --- |
| `files("libs/a.jar")` | No. | No. | No. |
| `fileTree("libs")` | No. | No. | No. |
| `flatDir { dirs("libs") }` | Yes, by artifact filename. | No; synthesized metadata. | Does not know real transitives. |
| Maven/Ivy repository with metadata | Yes. | Yes, if published properly. | Yes, based on metadata. |
| Project dependency | No binary repo lookup needed. | Uses Gradle project model/variants. | Yes, via the project graph. |

If Gradle finds the same module in both `flatDir` and a repository with real metadata, Gradle typically prefers the real metadata. `flatDir` is not a way to force-override every Maven module.

### Better: Publish the Module to a Maven/Ivy Repository

Hypothetical Maven repository layout:

~~~text
repo/
└── com/company/vendor-client/1.0/
    ├── vendor-client-1.0.jar
    └── vendor-client-1.0.pom
~~~

Once the JAR is properly published with a POM containing its dependencies and valid coordinates, consumers can declare:

~~~kotlin
repositories {
    maven {
        url = uri("repo")
    }
}

dependencies {
    implementation("com.company:vendor-client:1.0")
}
~~~

**This is a consumption example**, not an automated procedure to generate a repo or POM. Merely renaming and copying a JAR into that directory does not create transitive metadata. You must publish valid POM/Gradle Module Metadata using the Maven Publish plugin or your organization's artifact management workflow. For CI and multi-machine teams, a controlled internal repository is generally better than relying on a local folder present only on the author's machine.

## 11. `@jar`, Classifiers, and File Dependencies: Clear Distinctions

Gradle supports **artifact-only notation** on module coordinates such as:

~~~kotlin
dependencies {
    // Syntax illustration; artifact com.example:legacy:1.0 is not created here.
    implementation("com.example:legacy:1.0@jar")
}
~~~

This is **not** the same mechanism as `files("libs/legacy.jar")`: it remains a module-notation declaration requesting a specific artifact extension, yet it can **bypass module/transitive/variant metadata resolution** for that request. Using `@jar` just to "grab a single JAR quickly" can drop transitive dependencies similarly to using local files.

A **classifier** such as `sources` or `javadoc` is also not synonymous with a Gradle variant. A module can publish multiple artifacts yet still rely on metadata/attributes to select the right one for compile vs. runtime. Do not put `sources.jar` onto the runtime classpath simply because a glob matched it.

**Conclusion:** when module dependency management is needed, use normal module notation with a repository and metadata. `files`, `fileTree`, `flatDir`, and artifact-only `@jar` all carry trade-offs; do not overuse them to mask missing metadata.

## 12. Version Catalogs, Constraints, Lockfiles, and Security

Well-known dependency management features **cannot automatically fix missing metadata** on local files.

- **Version catalog**: `libs.versions.toml` defines aliases for module dependencies; if you write `implementation(files("libs/a.jar"))`, the catalog does not assign a group or version to the file.
- **Dependency constraints**: `constraints { implementation("g:n:1.2") }` governs versions of **module g:n already present in the graph**; it does not locate `libs/n-1.0.jar` and replace it with 1.2.
- **Dependency locking**: locks resolved versions of a module graph for reproducible builds; it does not turn an anonymous JAR into a published module.
- **Dependency verification**: provides Gradle artifact verification where supported. For local binaries, you must still verify checksums, signatures, vendors, and provenance per policy; do not assume local files are verified automatically like repository modules.
- **SBOM/license audits**: tools relying on module coordinates may lack sufficient information to identify local files. Maintain a manifest recording filename, hash, vendor, license, and version if the project must embed local JARs.

Example external manifest (not Gradle syntax):

~~~text
File: libs/vendor-client.jar
Vendor: verified supplier
Version: version recorded in handoff documentation
SHA-256: value computed from the exact release file
Required libraries: list of modules/JARs per vendor documentation
License: license verified prior to distribution
~~~

Do not invent fake hash values in a README and call them evidence. Compute hashes on actual bytes using approved OS/JDK tools; compare against values published by a trusted source. Never run JARs from unknown sources just to see if they work.

## 13. Reproducibility: Controlling File Sets and Classpath Order

A file dependency using a developer's personal path easily breaks CI. Use project-relative paths or a properly managed artifact repository.

With `fileTree`, apply three additional controls:

1. **Restrict the file set**: tight include/exclude patterns and naming rules; keep old versions and source/doc/test JARs out of runtime.
2. **Do not rely on FileTree order**: Gradle does not guarantee traversal order, even on the same machine. If the classpath has two JARs providing the same fully qualified class name, do not rely on file ordering to "pick a version".
3. **Track binary contents**: when a JAR is updated while keeping the same filename, source control, checksums, or the artifact repository must record the byte changes. Gradle tasks can detect classpath input changes, while auditing and versioning remain separate responsibilities.

A build that "worked yesterday" does not prove today's JAR has the same bytes or license. Similarly, an unchanged `build.gradle.kts` does not guarantee the `fileTree("libs")` file set stayed unchanged.

## 14. Diagnosing with Gradle and the JDK

From the section 4 example:

~~~bash
./gradlew --version
./gradlew -q run
./gradlew compileJava --info
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
jar --list --file libs/local-greeter.jar
jdeps libs/local-greeter.jar
~~~

- `--version`: identifies the exact Gradle and JDK in use.
- `run`: verifies the class is on `runtimeClasspath` and the program executes.
- `compileJava --info`: reveals why compilation re-ran; classpaths are tracked inputs.
- `dependencies --configuration ...`: checks how Gradle configured the configuration and whether file dependencies are included; the report may display `files` without a Maven transitive tree.
- `jar --list`: confirms the JAR contains the expected classes/packages, without inferring POM info.
- `jdeps`: analyzes static class references, useful for hinting at missing libraries, though it cannot guarantee detecting reflection/ServiceLoader usage or recreating publish metadata.
- `dependencyInsight --dependency g:n --configuration runtimeClasspath`: very useful when analyzing **module** selection, but do not expect it to explain GAV coordinates for an identity-less local file.

### Common Errors

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `package ... does not exist` at compile time | JAR not on `compileClasspath`, wrong path, or file lacks the class. | Check `implementation(files(...))`, package, `jar --list`. |
| `NoClassDefFoundError` at runtime | Missing transitive JAR or improper `compileOnly`. | Inspect `runtimeClasspath`, vendor docs, add required module/file. |
| `NoSuchMethodError` | Incompatible binary version on classpath, duplicate classes in multiple JARs. | Remove duplicate JARs, check versions and classpath order. |
| `dependencyInsight` cannot find local library name | File dependency has no module identity. | Inspect file path, classpath, and JAR entries instead of guessing group. |
| Adding a JAR to `libs` alters the build | Overly broad `fileTree` pattern. | Use explicit `files` or narrow patterns / migrate to modules. |
| CI cannot find `libs/vendor.jar` | File not distributed or uses personal machine path. | Supply binary from controlled source, consistent path, checksum. |
| Maven consumers miss vendor classes | File dependencies are absent from published descriptors. | Publish vendor as a module with metadata; test an independent consumer. |
| Java task runs before JAR-producing task | Dependency is a raw path lacking producer association. | Use task outputs / `builtBy` / proper task dependencies. |
| Build Cache hits drop after using `fileTree` | File ordering or matched set varies. | Prefer explicit files or module dependencies; control the file set. |
| `flatDir` fails to pull dependent modules | Lacks complete POM/Ivy metadata. | Publish to a Maven/Ivy repository with metadata. |
| Constraint fails to upgrade local JAR version | Constraints apply to module GAVs, not file paths. | Manage the artifact explicitly or publish a module to use constraints. |
| `implementation` unresolved in Kotlin DSL | Plugin creating the configuration has not been applied. | Apply `java`, `java-library`, `application`, etc. to the project. |

## 15. Decision Workflow for Production Projects

1. **Is the library source in the same build?** Prefer `project(":lib")`: Gradle provides variant modeling and task dependencies.
2. **Is there an official published module?** Use `group:name:version` and a real repository rather than copying JARs into `libs`.
3. **Only a vendor binary exists?** Verify origin, license, hash, and transitive list; use explicit `files(...)` temporarily to keep scope tight.
4. **Vendor provides a multi-JAR bundle?** You may use `fileTree` with tight include/exclude patterns, checking for duplicate classes/versions and never relying on glob order.
5. **JAR generated by another task in the build?** Use output providers or `builtBy`, avoiding raw string paths across projects.
6. **Will the library be published externally?** Publish the vendor binary as a module with metadata, update the dependency declaration, and test a consumer in a separate build.
7. **After migrating?** Compare `compileClasspath`/`runtimeClasspath`, run tests/runtime checks, and verify the transitive graph, artifact bytes, and license manifest.

### Review Checklist

- [ ] Local JAR has a justified reason over a module or project dependency.
- [ ] Paths are independent of personal machines; CI resolves the exact same bytes.
- [ ] Explicit `files` used for a small set of JARs; tight patterns on `fileTree` if unavoidable.
- [ ] No uncontrolled duplicate JAR versions or duplicate classes.
- [ ] Scope (`implementation`/`runtimeOnly`/`compileOnly`/`testImplementation`) reflects actual usage.
- [ ] File dependencies are not expected to infer transitive modules, version constraints, or variants.
- [ ] Task-generated JARs have proper producer association, avoiding stale files.
- [ ] Published dependency descriptors are tested independently; file dependencies are not assumed to be published.
- [ ] Vendor, hash, license, update plan, and JAR provenance are documented.
- [ ] Compile and runtime tests run in a CI-like environment against actual artifacts.
- [ ] Neither `flatDir` nor `@jar` is used as a default workaround to "recover" metadata.

## 16. Self-Check Questions

1. **Does `files("libs/a.jar")` automatically know the version of `a.jar`?** No. It is a file path, not a GAV module.
2. **Does `fileTree` automatically resolve transitive dependencies?** No; it only selects files by glob.
3. **Is `FileTree` order guaranteed to be stable on the same machine?** Gradle does not guarantee it, which can affect classpaths and caching.
4. **Is a JAR named `codec-1.15.jar` equivalent to `commons-codec:commons-codec:1.15`?** No; at most equivalent in bytes if verified, never equivalent in metadata.
5. **If `adapter.jar` uses `base.jar` at runtime and only `adapter.jar` is declared, what happens?** App may compile, yet runtime lacks `BaseFormatter`; you must add `base.jar` or use proper module metadata.
6. **Are file dependency bytes tracked by `JavaCompile`?** Yes, because the classpath is a task input. Missing module metadata is a separate concept.
7. **Does `api(files(...))` in a project appear as a module dependency in a published POM?** No; file dependencies are omitted from published dependency descriptors.
8. **In a multi-project build, can a file dependency propagate transitively?** Possibly via project variants within the same build; that does not mean external consumers will receive it.
9. **Does `flatDir` read full Maven POMs?** No; it uses synthesized metadata from the artifact.
10. **Can a dependency constraint upgrade `libs/codec-1.11.jar` to a 1.15 JAR?** No; constraints target module identities in the graph.
11. **If a local JAR is generated by another task, what must you do?** Wire the `TaskProvider` output or `builtBy`/task dependency so the producer runs first.
12. **Does `@jar` preserve a module's metadata and transitives?** Artifact-only notation can bypass metadata for that dependency.
13. **Why can a new JAR placed in `libs` change a build even when the script is untouched?** If `fileTree` matches the pattern, the new file enters the classpath.
14. **What should be used for libraries shared across repositories?** Versioned modules on a Maven/Ivy repository with proper POM/Gradle Module Metadata.
15. **How do you diagnose missing classes caused by transitive file dependencies?** Inspect `runtimeClasspath`, `jar --list`, `jdeps`, and stacktraces rather than checking compile pass alone.

## Official Gradle Documentation

- [Declaring Dependencies — File Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): `files`, `fileTree`, metadata, FileTree ordering, publication, and `builtBy`.
- [Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): why `flatDir` lacks real POM/Ivy metadata.
- [Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): separating graph resolution from artifact resolution.
- [Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): Gradle Module Metadata, POM, Ivy, variants, and transitive graphs.
- [Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): local Maven/Ivy and repository layouts.
- [Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`.
- [Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): FileCollection, FileTree, and file operations.
- [Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): publication semantics and variants.
