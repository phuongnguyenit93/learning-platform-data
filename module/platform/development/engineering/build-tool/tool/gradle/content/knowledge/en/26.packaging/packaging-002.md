# Configuring Archive Name, Version, Classifier, and Contents in Gradle

## 1. Objectives and Context

In Gradle, packaging is more than just running `jar` and grabbing a file from `build/libs`. A build may need a JAR containing Java classes, a ZIP containing documentation, a TAR.GZ for Linux machines, a sources JAR, a Javadoc JAR, or an artifact with a dedicated classifier. Filenames must stay consistent with the release version, contents must be accurate, and consuming tasks must locate the file even if its name or output directory changes.

This lesson clarifies **archive name, version, classifier, and contents** in Gradle's Packaging topic. After studying it, you will be able to:

- Explain how Gradle combines `archiveBaseName`, `archiveAppendix`, `archiveVersion`, `archiveClassifier`, and `archiveExtension` into a filename.
- Use `archiveFileName` to override the complete name and understand the consequences.
- Distinguish `project.version`, archive version, manifest version, and Maven publication version.
- Set `destinationDirectory` properly and use the `archiveFile` Provider to wire outputs between tasks.
- Control archive contents with `from`, `into`, `include`, `exclude`, and `CopySpec`.
- Build a runnable **Java 17** JAR with `Main-Class`, resources, and extra contents; build a separate documentation ZIP.
- Understand `DuplicatesStrategy`, reproducible archives, source/Javadoc JARs, and the limits of the `all` classifier.
- Build a TAR.GZ with `Tar` and proper compression rather than just changing the extension.
- Inspect artifacts with `jar --list`, `java -jar`, SHA-256, and Maven publication metadata.
- Diagnose missing classes/resources, wrong names, overwritten outputs, and accidental secret packaging.

Examples use **Gradle Kotlin DSL** and the Gradle Wrapper. Code snippets clearly distinguish between **complete standalone files** and **replacement configuration fragments**. On Windows PowerShell, use `.\gradlew.bat` instead of `./gradlew`.

## 2. Default Naming Rules of `AbstractArchiveTask`

Gradle uses `AbstractArchiveTask` as the base model for archive tasks such as `Jar`, `Zip`, and `Tar`. Unless `archiveFileName` is specified directly, the archive name is constructed by the pattern:

~~~text
[archiveBaseName]-[archiveAppendix]-[archiveVersion]-[archiveClassifier].[archiveExtension]
~~~

Empty components **do not** produce extra hyphens. Examples:

| Base | Appendix | Version | Classifier | Extension | Resulting name |
| --- | --- | --- | --- | --- | --- |
| `orders` | empty | `1.2.3` | empty | `jar` | `orders-1.2.3.jar` |
| `orders` | `cli` | `1.2.3` | `demo` | `jar` | `orders-cli-1.2.3-demo.jar` |
| `orders` | empty | `1.2.3` | `sources` | `jar` | `orders-1.2.3-sources.jar` |
| `orders` | `docs` | `1.2.3` | `manual` | `zip` | `orders-docs-1.2.3-manual.zip` |
| `orders` | empty | empty | `nightly` | `zip` | `orders-nightly.zip` |

**The task name does not automatically define the filename.** A task `tasks.register<Zip>("createDocs")` does not automatically create `createDocs.zip`. The archive name comes from the properties and conventions above.

### Properties to Remember

| Property | Gradle type | Role |
| --- | --- | --- |
| `archiveBaseName` | `Property<String>` | Base part of the name, usually derived from project name or `base.archivesName`. |
| `archiveAppendix` | `Property<String>` | Additional segment after base, e.g., `cli`/`docs`. |
| `archiveVersion` | `Property<String>` | Version segment in the **archive filename**. |
| `archiveClassifier` | `Property<String>` | Artifact classifier, e.g., `sources`, `javadoc`, `linux`. |
| `archiveExtension` | `Property<String>` | File extension, such as `jar`/`zip`/`tar.gz`. |
| `archiveFileName` | `Property<String>` | Complete filename; overrides the composed pattern. |
| `destinationDirectory` | `DirectoryProperty` | Directory holding the archive **externally**. |
| `archiveFile` | `Provider<RegularFile>`, read-only | Output file = directory + filename. |

These properties use `Property.set(...)` and can preserve laziness via Providers. Do not treat them as global Strings for hardcoding paths across the build.

### Conventions from the Base/Java Plugin

- `base.archivesName` defaults to `project.name`.
- `archiveVersion` follows `project.version`; when the project has no specific version, the version segment may be omitted.
- `archiveAppendix` and `archiveClassifier` are usually empty unless overridden.
- `Jar`/`War` in the Java ecosystem typically output to `build/libs`.
- Distribution-style `Zip`/`Tar` typically output to `build/distributions`.
- `archiveExtension` depends on the task and compression; there is no single shared extension.
- Other plugins or the task itself can alter conventions, so **check the actual output** instead of guessing defaults.

Gradle provides a project-level DSL:

~~~kotlin
base {
    archivesName = "company-product"
    libsDirectory = layout.buildDirectory.dir("company-libs")
    distsDirectory = layout.buildDirectory.dir("company-dist")
}
~~~

This is a **configuration fragment** for projects with the Base plugin or a plugin that applies Base (such as Java). It overrides conventions for matching archive tasks; if a task explicitly sets `archiveBaseName.set(...)` or `destinationDirectory.set(...)`, the task's explicit value can take precedence over the shared convention.

## 3. Archive Properties Differ from Project/Maven Artifact Identity

Consider a project:

~~~kotlin
group = "org.example"
version = "1.2.3"

tasks.named<Jar>("jar") {
    archiveBaseName.set("customer-api")
    archiveAppendix.set("server")
    archiveClassifier.set("demo")
}
~~~

This is a fragment in a project with the Java plugin applied. The local file might be named `customer-api-server-1.2.3-demo.jar`. However:

- `project.name` remains the project name in `settings.gradle.kts`.
- `group` remains `org.example`.
- `project.version` remains `1.2.3`.
- `archiveVersion` only determines the version segment of the filename if not overridden.
- Maven `artifactId` and `version` belong to `MavenPublication`, and are not reliably inferred from a custom filename.
- `archiveClassifier` may map to a classifier in a Maven publication if published, but **does not automatically create Gradle variants or capabilities**.

**Important:** the classifier `all` does not turn a regular JAR into a **fat/uber JAR**. The name is only metadata; the contents determine which dependencies the JAR actually holds.

## 4. Complete Java 17 Lab: Executable JAR and Documentation ZIP

We will build a project producing **two files**:

~~~text
build/packages/hello-app-cli-1.2.3-demo.jar
build/distributions/hello-app-docs-1.2.3-manual.zip
~~~

The JAR contains Java code, a resource, and docs, with a valid `Main-Class` so it runs on JDK 17. The ZIP contains only the documentation files. There are no external Java runtime libraries, so `java -jar` runs without resolving transitive dependencies.

### 4.1. Directory Structure

~~~text
hello-archive/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/example/Main.java
├── src/main/resources/config/banner.txt
├── docs/README.md
└── legal/NOTICE.txt
~~~

Requirements: an available Gradle Wrapper, and JDK 17 installed or a suitable Java toolchain resolver. This demo project requires no external Maven dependencies.

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "hello-archive"
~~~

### 4.2. Java Code: `src/main/java/example/Main.java`

~~~java
package example;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        System.out.println("ARCHIVE_OK");

        try (InputStream in =
                 Main.class.getResourceAsStream("/config/banner.txt")) {
            if (in == null) {
                throw new IllegalStateException("Missing banner resource");
            }

            String message = new String(
                in.readAllBytes(),
                StandardCharsets.UTF_8
            ).trim();

            System.out.println("MESSAGE=" + message);
            System.out.println("ARG_COUNT=" + args.length);
        }
    }
}
~~~

`InputStream.readAllBytes()` and `StandardCharsets.UTF_8` are valid on JDK 17. The resource is read from the classpath **inside the JAR**, independent of the current working directory.

### 4.3. Resource File

`src/main/resources/config/banner.txt`:

~~~text
Hello from resources
~~~

Java calls `trim()`, so whether the file has a trailing newline does not change the output.

### 4.4. Documentation

`docs/README.md`:

~~~markdown
# Hello Archive

A small Java 17 application packaged as a runnable JAR.

The documentation ZIP contains this guide and a NOTICE file.
~~~

`legal/NOTICE.txt`:

~~~text
Educational archive packaging demonstration.

No third-party Java runtime libraries are included in this sample.
~~~

This NOTICE is for **educational purposes in this lesson** and does not replace real licensing or provenance for an actual product release.

### 4.5. Complete `build.gradle.kts`

~~~kotlin
plugins {
    java
}

group = "org.example"
version = "1.2.3"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.named<Jar>("jar") {
    archiveBaseName.set("hello-app")
    archiveAppendix.set("cli")
    archiveVersion.set(project.version.toString())
    archiveClassifier.set("demo")
    archiveExtension.set("jar")

    destinationDirectory.set(
        layout.buildDirectory.dir("packages")
    )

    manifest {
        attributes(
            "Main-Class" to "example.Main",
            "Implementation-Title" to "Hello Archive",
            "Implementation-Version" to project.version.toString()
        )
    }

    // The Java plugin already packages classes + main resources into jar.
    // Only add files that do not belong to sourceSet output.
    from("legal") {
        include("NOTICE.txt")
        into("META-INF")
    }

    from("docs") {
        include("README.md")
        into("docs")
    }

    exclude("**/*.bak")
    duplicatesStrategy = DuplicatesStrategy.FAIL

    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}

val docsZip by tasks.registering(Zip::class) {
    archiveBaseName.set("hello-app")
    archiveAppendix.set("docs")
    archiveVersion.set(project.version.toString())
    archiveClassifier.set("manual")
    archiveExtension.set("zip")

    destinationDirectory.set(
        layout.buildDirectory.dir("distributions")
    )

    from("docs") {
        include("**/*.md")
        into("docs")
    }

    from("legal") {
        include("NOTICE.txt")
        into("legal")
    }

    duplicatesStrategy = DuplicatesStrategy.FAIL
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}

tasks.named("assemble") {
    dependsOn(docsZip)
}
~~~

This is the **complete build script** for the lab:

1. `java` creates the `jar` task and the `assemble` lifecycle task.
2. `tasks.named<Jar>("jar")` configures the JAR task created by the Java plugin rather than creating a duplicate JAR task.
3. `archiveBaseName` = `hello-app`, appendix = `cli`, version = `1.2.3`, classifier = `demo`, extension = `jar` compose the filename by rule.
4. `destinationDirectory` places the JAR in `build/packages`, no longer in the default `build/libs`.
5. `manifest.attributes("Main-Class" to "example.Main")` tells `java -jar` the entry point.
6. The Java plugin automatically attaches `sourceSets.main.output` to the JAR: `Main.class` and resource `banner.txt` are packaged.
7. The two `from` blocks add NOTICE and README into separate directories inside the JAR.
8. `docsZip` creates the documentation ZIP named `hello-app-docs-1.2.3-manual.zip`.
9. `assemble.dependsOn(docsZip)` makes `assemble` also build the custom ZIP; a `Zip` task does not join `assemble` unless wired.
10. `DuplicatesStrategy.FAIL` raises an error instead of silently skipping entries with the same destination path.
11. `isReproducibleFileOrder` and `isPreserveFileTimestamps` support reproducibility across Gradle versions.

### 4.6. Running Gradle and Java

Linux/macOS:

~~~bash
./gradlew --version
./gradlew clean assemble

jar --list --file build/packages/hello-app-cli-1.2.3-demo.jar

java -jar build/packages/hello-app-cli-1.2.3-demo.jar alpha beta

jar --list --file build/distributions/hello-app-docs-1.2.3-manual.zip
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean assemble
jar --list --file build/packages/hello-app-cli-1.2.3-demo.jar
java -jar build/packages/hello-app-cli-1.2.3-demo.jar alpha beta
jar --list --file build/distributions/hello-app-docs-1.2.3-manual.zip
~~~

**Stdout of `Main.main`, exactly three lines:**

~~~text
ARCHIVE_OK
MESSAGE=Hello from resources
ARG_COUNT=2
~~~

The JAR entry listing must contain at least:

~~~text
META-INF/MANIFEST.MF
META-INF/NOTICE.txt
example/Main.class
config/banner.txt
docs/README.md
~~~

And the documentation ZIP must contain:

~~~text
docs/README.md
legal/NOTICE.txt
~~~

`jar --list` may also show directory entries, and print order is not a contract to hardcode in tests. The Java code runs because `example.Main` has a `main` method, `Main-Class` is valid, and the program uses no external runtime JARs.

### 4.7. Compiling Java Directly to Isolate Source Errors from Gradle Errors

To verify Java sources before examining packaging, Linux/macOS:

~~~bash
mkdir -p build/manual-classes/config
javac -encoding UTF-8 -d build/manual-classes src/main/java/example/Main.java
cp src/main/resources/config/banner.txt build/manual-classes/config/banner.txt
java -cp build/manual-classes example.Main alpha beta
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual-classes/config | Out-Null
javac -encoding UTF-8 -d build/manual-classes src/main/java/example/Main.java
Copy-Item src/main/resources/config/banner.txt build/manual-classes/config/banner.txt
java -cp build/manual-classes example.Main alpha beta
~~~

Both run `Main` with the same stdout as above. However, the `javac`/`java -cp` test only proves **code/resource classpath** correctness; it does not verify archive naming or the manifest. To verify those, run `./gradlew assemble`, `jar --list`, and `java -jar`.

## 5. `archiveFileName` Overrides the Entire Default Name

By default:

~~~kotlin
tasks.named<Jar>("jar") {
    archiveBaseName.set("hello-app")
    archiveVersion.set("1.2.3")
    archiveClassifier.set("demo")
}
~~~

produces a file like `hello-app-1.2.3-demo.jar` (with an empty appendix). However, if you write:

~~~kotlin
tasks.named<Jar>("jar") {
    archiveFileName.set("app.jar")
}
~~~

the full filename is `app.jar` even if `archiveBaseName`, `archiveVersion`, and `archiveClassifier` have other values. `destinationDirectory` still determines the external directory of the archive.

This is an **alternative naming approach**; do not add it to the lab if you still want the filenames from section 4.

### When Should You Use a Fixed Filename?

It can be helpful for a container image/Dockerfile that always copies `app.jar`. However, keep in mind:

- Changing `project.version` does not make `app.jar` update automatically.
- Two releases writing to the same directory can overwrite each other.
- CI artifact retention may lose version information unless external metadata is stored.
- Scripts expecting `*-1.2.3.jar` will not find it.
- Maven identity/POM may still use a different version.

Do not simply change the extension `.jar` to `.zip` and assume the package has become a proper distribution; the task type and contents must still be right.

## 6. `archiveVersion` Differs from `project.version` and Manifest Version

Three places can hold the same version without automatic two-way synchronization:

~~~kotlin
group = "org.example"
version = "2.0.0"

tasks.named<Jar>("jar") {
    archiveVersion.set(project.version.toString())

    manifest {
        attributes(
            "Implementation-Version" to project.version.toString()
        )
    }
}
~~~

- `project.version` is the project version and the convention used by many plugins and publications.
- `archiveVersion` is the version segment in the **filename**.
- `Implementation-Version` is a **manifest attribute** inside the JAR.
- `MavenPublication.version` is the published artifact version, which can be configured separately.

If someone writes `archiveVersion.set("release")` while `project.version` remains `2.0.0`, the filename has `release` while the publication may use `2.0.0`. This is not always an error, but it easily causes confusion if versioning is undocumented.

One way to centralize version:

~~~properties
version=1.2.3
group=org.example
~~~

in `gradle.properties`, then archive tasks read `project.version.toString()`. Avoid hardcoding different versions across build scripts without a clear reason.

### `SNAPSHOT`, Commit Hashes, and Dynamic Naming

The name `hello-app-1.2.3-SNAPSHOT.jar` is just a version string; it does not automatically configure a snapshot repository, Git commit, or source provenance. If a commit hash is needed, establish a clear metadata workflow and avoid embedding arbitrary timestamps or usernames that break reproducibility.

## 7. `archiveClassifier`: Artifact Name Does Not Determine Contents

Common classifiers:

| Classifier | Intended purpose | Requirement to be valid |
| --- | --- | --- |
| `sources` | JAR containing Java sources. | Task actually packages `.java` files. |
| `javadoc` | JAR containing HTML Javadoc. | Task generates docs and puts output in the archive. |
| `tests` | Test-classes artifact. | Has appropriate test output/classpath. |
| `linux`/`windows` | OS-specific build. | Scripts/binaries match the OS. |
| `all` | Commonly used for a fat JAR. | Task/plugin actually bundles runtime deps. |
| `demo` | Demonstration artifact. | Does not change contents automatically. |

Counterexample:

~~~kotlin
tasks.named<Jar>("jar") {
    archiveClassifier.set("all")
}
~~~

Setting that name **does not** put all dependencies from `runtimeClasspath` into the archive. The Java plugin's standard JAR packages the project's compiled classes and resources, not a shaded bundle. If a fat JAR is needed, use an appropriate plugin (such as Shadow) and understand merge rules, licenses, service descriptors, and classpath configuration.

### Sources and Javadoc JARs

With the Java Library plugin:

~~~kotlin
plugins {
    `java-library`
}

java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Gradle creates and registers sources and Javadoc artifacts using conventional classifiers. Do not manually register another `sourcesJar` if the plugin already creates a task with that name.

If you need to adjust the base name of the sources JAR:

~~~kotlin
tasks.named<Jar>("sourcesJar") {
    archiveBaseName.set("hello-library")
}
~~~

This is a **supplementary fragment** used only after `withSourcesJar()`. Changing a classifier or name does not turn a compiled class JAR into a sources JAR unless sources are supplied via `from(...)`.

### Classifiers and Maven Consumers

A classifier is part of artifact metadata when publishing, but it is not a Gradle **capability** or **variant attributes**. If you want consumers to opt into an optional feature with its own dependency graph/variants, model a feature variant instead of merely producing a `-feature.jar` file.

If publishing a **main library JAR**, be careful before changing `archiveClassifier` on the main `jar` task itself: Maven consumers usually expect the main artifact to have no classifier. You can keep the default main JAR and register additional JAR tasks with classifiers like `docs`/`tests`/`all`.

## 8. `destinationDirectory` Places the File Outside; `into` Places Files Inside

Example:

~~~kotlin
tasks.named<Jar>("jar") {
    destinationDirectory.set(
        layout.buildDirectory.dir("release")
    )
}
~~~

only changes the **external output directory** to `build/release`; it does not create a `release/` directory inside the JAR.

Conversely:

~~~kotlin
tasks.register<Zip>("docsBundle") {
    from("docs") {
        into("documentation")
    }
}
~~~

gives `docs/README.md` an entry path of `documentation/README.md` inside the ZIP, without specifying where the ZIP itself is saved on disk.

### `archiveFile` Is the Provider for the Actual Output

Instead of guessing `build/libs/foo.jar`, let another task reference the output:

~~~kotlin
val binaryJar = tasks.named<Jar>("jar")

tasks.register<Copy>("stageJar") {
    from(binaryJar.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("staging"))
}
~~~

This is a **build script fragment** requiring a project with the Java plugin applied. `archiveFile` is a `Provider<RegularFile>` reflecting both `destinationDirectory` and `archiveFileName`. Wiring the task output provider lets Gradle track the producer and avoids relying on stale path strings when the name or version changes.

Counterexample:

~~~kotlin
tasks.register<Copy>("stageJarBad") {
    from("build/libs/hello-app-1.2.3.jar")
    into(layout.buildDirectory.dir("staging"))
}
~~~

If the JAR moves to `build/packages` or gains a classifier, the hardcoded path breaks; a raw path string also does not carry full producer task dependencies.

### Do Not Call `get()` Too Early

`archiveFileName.get()` returns only the filename; `archiveFile.get().asFile` returns the file path. For task wiring, keep Providers lazy as long as possible so Gradle can track dependencies and lazy configuration. Avoid reading paths during configuration and converting them into strings across subprojects.

## 9. Controlling Contents via `CopySpec`: `from`, `into`, `include`, `exclude`

Archive tasks expose a **CopySpec**. It determines which files are copied into the archive and their entry paths.

~~~kotlin
tasks.register<Zip>("releaseBundle") {
    archiveBaseName.set("my-package")
    archiveVersion.set("1.0")

    from("docs") {
        include("**/*.md")
        into("documentation")
    }

    from("config") {
        include("*.properties")
        into("config")
    }

    exclude("**/*.tmp")
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

This is a **configuration fragment**, assuming the `docs` and `config` directories exist. If `docs/guide/start.md` exists, its entry will be `documentation/guide/start.md`. If `config/app.properties` exists, its entry will be `config/app.properties`.

### Distinguishing the Four Operations

- `from("docs")`: source on the filesystem/project.
- `into("documentation")` inside a nested `from`: entry path **inside the archive**.
- `include("**/*.md")`: accepts only files matching the pattern.
- `exclude("**/*.tmp")`: rejects files matching the pattern.

Patterns are evaluated relative to their corresponding source/`CopySpec`. `**` matches multiple directory levels. For complex layouts, inspect actual archive entries with JDK `jar --list` before publishing; do not assume patterns behave like arbitrary regexes.

### Multiple `from` Blocks Do Not Create Separate Archives

~~~kotlin
from("docs") {
    into("docs")
}
from("legal") {
    into("legal")
}
~~~

Within the **same archive task**, both sources go into **one archive** under two subtrees. To create two separate ZIP files, you need two archive tasks or separate distribution configurations.

### `eachFile` and `filesMatching`

Gradle offers per-entry APIs if you need to adjust paths, permissions, or apply special transformations. When you only need to organize directories, prefer `from {... into(...) }`, as it is easier to follow than rewriting paths for every file in a callback. Be careful if callback logic reads current time, environment variables, or external files, as that can break reproducibility and cacheability.

## 10. Entry Name Collisions and `DuplicatesStrategy`

Two sources can both contain `README.md` and map into `docs/README.md`. In a ZIP/JAR, duplicate entries can fail or coexist depending on the strategy.

| Strategy | Behavior |
| --- | --- |
| `DuplicatesStrategy.FAIL` | Throws an error if multiple files target the same destination path. |
| `DuplicatesStrategy.EXCLUDE` | Keeps the first item and skips subsequent items. |
| `DuplicatesStrategy.INCLUDE` | Does not block duplicates; multiple entries with the same name may exist. |
| `DuplicatesStrategy.WARN` | Emits a warning without dropping duplicates. |
| `DuplicatesStrategy.INHERIT` | Inherits strategy from the parent `CopySpec`; common in nested specs. |

In a release pipeline, **FAIL** is usually a safe starting point because it makes collisions explicit. Using `EXCLUDE` just to "make the build green" without knowing which file is right can silently drop resources.

Especially with fat JARs, `META-INF/services/*` must be merged according to format semantics; blindly picking `EXCLUDE` can drop service providers. Libraries with distinct `LICENSE` or `NOTICE` files must also not be silently overwritten.

In the lab, we configured:

~~~kotlin
duplicatesStrategy = DuplicatesStrategy.FAIL
~~~

This helps catch problems immediately at build time. If a conflict occurs, inspect the input paths and layout instead of immediately switching the default to `INCLUDE`.

## 11. `Jar`, Java Source Sets, and the Manifest

The Java plugin creates `jar` from production **`sourceSets.main.output`**. This typically consists of:

~~~text
src/main/java/*.java
    -> compileJava
    -> build/classes/java/main/**/*.class
    -> JAR entries

src/main/resources/**
    -> processResources
    -> build/resources/main/**
    -> JAR entries
~~~

You do not need to write `from("src/main/java")` inside `jar` to get classes; doing so can accidentally package raw Java source files into the binary JAR instead of compiled classes.

### Manifest for an Executable JAR

~~~kotlin
tasks.named<Jar>("jar") {
    manifest {
        attributes(
            "Main-Class" to "example.Main",
            "Implementation-Version" to project.version.toString()
        )
    }
}
~~~

This fragment applies when `example.Main` has `public static void main(String[] args)`. `Main-Class` is the **fully qualified Java class name**, not `example/Main.class` or `Main.java`.

If the JAR relies on external dependencies:
- `Main-Class` does not automatically add them to the runtime classpath.
- `java -jar` may fail with `NoClassDefFoundError` if other libraries are missing.
- Use Application distributions, an explicit manifest `Class-Path` with a proper layout, or a fat JAR plugin if a single JAR is genuinely required.
- Do not try to solve this merely with `archiveClassifier.set("all")`.

### Manifest Version Differs from Publication Version

`Implementation-Version` lives in `META-INF/MANIFEST.MF`. It does not alter `project.version`, the POM, or Gradle Module Metadata. To keep them aligned, read from the same version source when the build script populates the manifest.

### Sources JAR vs. Binary JAR

- `jar`: compiled classes and resources.
- `sourcesJar`: source files.
- `javadocJar`: generated HTML docs.
- `archiveClassifier` only contributes to filename/metadata; it does not change the content source.

## 12. `Zip`, `Tar`, Compression, and Extension

A ZIP task:

~~~kotlin
tasks.register<Zip>("releaseDocs") {
    archiveBaseName.set("sample")
    archiveVersion.set("1.0")
    archiveClassifier.set("docs")
    destinationDirectory.set(
        layout.buildDirectory.dir("distributions")
    )

    from("docs") {
        into("docs")
    }
}
~~~

If `docs` exists, it creates a ZIP containing files from that directory. The `docs` classifier distinguishes the filename rather than acting as an automatic "package docs" instruction.

A TAR.GZ task:

~~~kotlin
tasks.register<Tar>("releaseTarGz") {
    archiveBaseName.set("sample")
    archiveVersion.set("1.0")
    archiveClassifier.set("linux")

    compression = org.gradle.api.tasks.bundling.Compression.GZIP
    archiveExtension.set("tar.gz")

    destinationDirectory.set(
        layout.buildDirectory.dir("distributions")
    )

    from("scripts") {
        into("bin")
    }
}
~~~

This is an **example fragment**, assuming `scripts` has files. Per naming rules, the resulting file is `sample-1.0-linux.tar.gz`. Setting `archiveExtension.set("tar.gz")` on a `Zip` task **does not turn** ZIP data into TAR.GZ; you must choose `Tar` and the right `compression`.

### Is a JAR Just a ZIP?

A JAR uses the ZIP container structure, but adds Java manifest and classpath conventions. Do not assume that simply renaming a ZIP to `.jar` makes the JVM recognize it as an executable Java package. Class files and a proper manifest are required.

### File Permissions and OS

If a TAR contains shell scripts, consider permissions/execute bits and the target OS. Gradle 9 uses reproducible permission defaults; however, making a script executable may require configuring explicit file permissions. Inspect the actual files after extraction on the target OS rather than relying on the `linux` classifier.

## 13. Reproducible Archives: Ordering and Timestamps

A well-behaved build should produce identical archive bytes from identical inputs and toolchains. However, archive metadata can differ because of:
- Filesystem directory traversal order.
- Entry timestamps.
- File/directory permissions.
- Manifest entries containing build timestamps, hostnames, or usernames.
- Generated files containing UUIDs or the current time.
- Different JDK, compiler, plugin, or dependency versions.

**Gradle 9+**, per current documentation, builds `AbstractArchiveTask` archives with reproducible file order, timestamps, and permissions by default. **Gradle prior to 9** may have different defaults; do not cite the latest guide as proof of behavior for an older Wrapper.

An explicit configuration compatible across versions:

~~~kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
~~~

This reduces sensitivity to source filesystem ordering and timestamps. **It does not guarantee** identical SHA-256 hashes if generated contents, compilers, manifests, or artifact dependencies differ.

### Checking Actual Checksums

Linux/macOS:

~~~bash
sha256sum build/packages/hello-app-cli-1.2.3-demo.jar
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 build/packages/hello-app-cli-1.2.3-demo.jar
~~~

The exact hash must be **computed from real bytes**. Never hardcode a fixed hash in instructions and call it the expected result. To test reproducibility, run two clean builds from identical sources in a controlled environment and compare SHA-256 digests.

### Advanced Timestamps/Permissions

Newer Gradle versions also offer APIs such as `reproducibleFileTimestamp` and file permission configuration. If using them, verify that your Gradle Wrapper supports those APIs, understand ZIP/TAR timestamp limits, and check their relationship with `isPreserveFileTimestamps`. Do not try to use newer APIs on older Gradle simply because docs for Gradle 9 compile them.

## 14. Files Generated by Another Task Must Have a Producer Dependency

If an archive needs `build/generated/notes/RELEASE.txt`, merely adding `from("build/generated/notes")` may not guarantee that the notes-generating task runs before the archive task.

Build script fragment example:

~~~kotlin
val generateNotes by tasks.registering {
    val output =
        layout.buildDirectory.file("generated/notes/RELEASE.txt")

    outputs.file(output)

    doLast {
        val target = output.get().asFile
        target.parentFile.mkdirs()
        target.writeText("Release notes for sample", Charsets.UTF_8)
    }
}

val releaseBundle by tasks.registering(Zip::class) {
    archiveBaseName.set("sample")
    archiveVersion.set("1.0")

    // Producer must run before the archive reads the output.
    dependsOn(generateNotes)

    from(layout.buildDirectory.dir("generated/notes")) {
        into("notes")
    }
}
~~~

This is an **illustrative task fragment** and does not need to be added to the main lab. When `releaseBundle` runs, Gradle schedules `generateNotes` first; the file becomes `notes/RELEASE.txt` inside the ZIP.

For production custom task types, use `@Input`, `@OutputFile`, `RegularFileProperty`, and `TaskProvider` wiring for optimal caching and Configuration Cache support. `afterEvaluate` is not a substitute for task dependencies: deferring configuration does not cause a file to be generated before execution.

### Provider-Based Wiring

When sourcing an archive from a task output, use `TaskProvider.flatMap` or APIs accepting a `TaskProvider` to preserve task relationships. Avoid calling `tasks.getByName(...)` at configuration time just to extract a file path, as it can eagerly configure tasks and hinder build optimization.

## 15. Which Archive Tasks Run with `assemble`/`build`?

The Java plugin attaches the `jar` task to the `assemble` lifecycle task. The Base/Java plugins create lifecycle tasks such as `assemble`, `check`, and `build`, but **a custom ZIP task does not automatically join `assemble` simply by being of type `Zip`**.

Proper pattern:

~~~kotlin
val docsBundle by tasks.registering(Zip::class) {
    from("docs")
}

tasks.named("assemble") {
    dependsOn(docsBundle)
}
~~~

This is a supplementary fragment in a project with the Base/Java plugin. When running `./gradlew assemble`, Gradle adds `docsBundle` to the task graph.

Conversely:

~~~kotlin
tasks.register<Zip>("docsBundle") {
    from("docs")
}
~~~

only registers the task. Do not paste **both examples** into the same file, as that would duplicate the task name. To run the custom archive by itself, invoke `./gradlew docsBundle`.

### Multi-Project Builds

Each subproject has its own name, version, and `layout.buildDirectory`. If you route all outputs into a shared directory with identical filenames, tasks can overwrite each other or Gradle will report overlapping outputs. Differentiate by module/version/classifier or keep outputs within each subproject.

## 16. Maven Publish: Local Filename Does Not Equal Public Coordinates

When publishing a Java library to a Maven repository, use the Maven Publish plugin with a Java component that provides explicit metadata:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.example"
version = "1.2.3"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "hello-library"
        }
    }
}
~~~

This is a **separate library publishing sample**; do not paste it directly into the section 4 lab, which changes the main `jar` classifier to `demo`. The publication has coordinates `org.example:hello-library:1.2.3`, which is distinct from merely renaming a local file.

### Custom Docs ZIP Artifact

When the `mavenJava` publication and `docsZip` task already exist, you can add:

~~~kotlin
publishing {
    publications {
        named<MavenPublication>("mavenJava") {
            artifact(tasks.named<Zip>("docsZip")) {
                classifier = "docs"
                extension = "zip"
            }
        }
    }
}
~~~

This is a **configuration fragment**; it does not create `docsZip` or `mavenJava` on its own. The archive task is attached as a publication artifact; Gradle can infer extension/classifier from the task, though this example sets them explicitly.

Things to verify:

- The main JAR does not gain an unintended classifier if consumers expect an unclassified artifact.
- Artifacts within a publication have distinct identities, usually via classifier + extension.
- A supplementary ZIP does not automatically define a Gradle feature variant/capability or dependency graph.
- A publication's `artifactId`/`version` can differ from `archiveBaseName`/`archiveVersion`; do not infer them from filenames.
- `publish` does not automatically upload every `Zip` task in a project unless you configure the publication/artifact.
- If you only need to upload a ZIP to a CI artifact store, you do not necessarily have to turn it into a Maven artifact.

With the publication defined:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
./gradlew publishToMavenLocal
~~~

These commands are only available when `maven-publish` and the matching publication name exist. Inspect the POM, Gradle Module Metadata, and actual artifacts using an independent consumer before releasing.

## 17. Do Not Package the Entire Project Root and Leak Secrets

Counterexample:

~~~kotlin
tasks.register<Zip>("unsafeBundle") {
    from(".")
}
~~~

Copying the entire project root can bundle `.env`, private keys, Gradle caches, logs, IDE configs, test reports, and sensitive build artifacts into the ZIP.

Safer approach:

~~~kotlin
tasks.register<Zip>("safeDocs") {
    from("docs") {
        include("**/*.md")
        exclude("**/internal/**")
    }

    from("legal") {
        include("NOTICE.txt")
    }
}
~~~

Always **whitelist inputs** and inspect archive contents before publishing. Do not assume files ignored by Git are automatically excluded by Gradle. When building archives from untrusted inputs, guard against entry paths containing parent traversal and validate paths on extraction to prevent Zip Slip.

An actual release needs accurate NOTICE/LICENSE files for copyright and dependencies; never use a sample NOTICE to mask real licensing or provenance.

## 18. Troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| JAR name does not change after updating version | `archiveFileName` overridden | Remove override or redesign filename policy |
| JAR has version 1.1 while POM has version 1.2 | `archiveVersion` differs from `project.version`/publication version | Unify the version source |
| `jar` still goes to `build/libs` | `destinationDirectory` configured on the wrong task | Use `tasks.named<Jar>("jar")` and `layout.buildDirectory.dir(...)` |
| `java -jar` says no main manifest attribute | Missing `Main-Class` | Set manifest attribute with the proper FQCN |
| `java -jar` throws `NoClassDefFoundError` | Missing external runtime dependencies | Use distribution/classpath/fat JAR with actual contents |
| `-all.jar` still lacks dependency classes | `archiveClassifier` only changes the name | Configure a proper fat JAR task/plugin |
| ZIP does not contain docs files | Wrong `from` path or non-matching include pattern | Check source path and `jar --list` |
| `getResourceAsStream` returns `null` | Resource missing from JAR or wrong path | Check `src/main/resources`, includes, and archive entries |
| File appears in the wrong directory inside ZIP | `into` placed on the wrong `CopySpec` | Fix nested `from { into(...) }` |
| Duplicate entry failure | `DuplicatesStrategy.FAIL` detected a collision | Inspect sources, fix destination paths, or merge explicitly |
| `stageJar` uses old path after rename | Hardcoded file path | Use `jarTask.flatMap { it.archiveFile }` |
| Custom ZIP does not run in `assemble` | Not wired into lifecycle | `assemble.dependsOn(docsBundle)` |
| Two subprojects overwrite the same file | Identical output name and directory | Differentiate by project/version/classifier |
| Checksums differ between two machines | Differing timestamps/order/compiler/generated content | Enable reproducible flags, pin inputs/toolchains |
| TAR.GZ fails to extract | Changed extension without using `Tar` + GZIP | Use the real task type and compression |
| Maven consumer cannot find artifact | Wrong `artifactId`/classifier/publication | Inspect `MavenPublication`, POM, and artifacts |
| JAR contains Java sources instead of classes | Used `from("src/main/java")` instead of compiled output | Use the Java plugin's `jar` + `sourceSets` output |
| Archive contains secret files | Overly broad `from(".")` | Whitelist sources and scan the artifact |

## 19. Release Checklist

- [ ] Use the right task (`Jar`/`Zip`/`Tar`) for the desired format.
- [ ] Filenames reflect base, appendix, version, classifier, and extension per policy.
- [ ] Do not override `archiveFileName` if the name should update automatically with version.
- [ ] `destinationDirectory` is accurate and does not collide with other outputs.
- [ ] `project.version`, `archiveVersion`, manifest, and publication version are aligned as needed.
- [ ] Archive contents include only required files; no accidental secrets.
- [ ] `from`/`into`/`include`/`exclude` verified via actual archive listing.
- [ ] Duplicate entries handled by an intentional policy.
- [ ] Runnable JAR has `Main-Class` and complete runtime classpath.
- [ ] Class files and resources are right; do not confuse a sources JAR with a binary JAR.
- [ ] Use the `archiveFile` Provider for tasks consuming the output.
- [ ] Generated inputs have proper task dependencies or output providers.
- [ ] Reproducible ordering/timestamps/permissions controlled per Gradle version.
- [ ] Custom archives wired into `assemble` if required by the lifecycle.
- [ ] Publication includes the main artifact and proper classifier artifacts.
- [ ] Run `jar --list`, `java -jar`, and checksums/tests before release.
- [ ] CI avoids hardcoded filenames/paths that break after version changes.

## 20. Self-Check Questions

1. **How does Gradle name archives?** Using `base-appendix-version-classifier.extension`, omitting absent parts.
2. **Does the task name automatically decide the filename?** No.
3. **Does `archiveClassifier.set("all")` create a fat JAR?** No; it is only a name/metadata.
4. **Does `archiveFileName.set("app.jar")` still update automatically with version?** No, because the name is explicit.
5. **How do `destinationDirectory` and `into` differ?** External output directory vs. directory entries inside the archive.
6. **What does `archiveFile` return?** A `Provider` for the actual output file.
7. **Does `archiveVersion` change `project.version`?** No.
8. **Does `Implementation-Version` in the manifest change the Maven POM?** No.
9. **What is needed for `java -jar` to run?** Compiled main class, `Main-Class`, and full runtime deps.
10. **Does a standard JAR automatically include all external libraries?** No.
11. **Does setting the classifier to `sources` turn a binary JAR into a sources JAR?** No.
12. **What entry does `from("docs") { into("help") }` create for README?** `help/README.md`.
13. **What is the benefit of `DuplicatesStrategy.FAIL`?** Prevents silently creating duplicate paths.
14. **Does Gradle 9 default to reproducible archive ordering and timestamps?** Yes, according to current documentation; for older versions, check defaults.
15. **Does changing a `Zip` extension to `tar.gz` create a TAR.GZ?** No; use `Tar` + `Compression.GZIP`.
16. **Does a custom ZIP run automatically during `assemble`?** No, unless wired.
17. **Why use `flatMap { it.archiveFile }`?** Preserves the output provider and producer relationship.
18. **Does changing `archiveBaseName` automatically change Maven `artifactId`?** Do not assume so.
19. **If both `jar` and `docsZip` output to the same directory, what must you watch out for?** Avoid colliding output filenames and verify contents and versions.
20. **Which commands inspect the real result?** `jar --list --file`, `java -jar`, SHA-256, and publication metadata if publishing.

## Official Gradle Sources

- [Gradle — Working With Files / Archives](https://docs.gradle.org/current/userguide/working_with_files.html): archive naming, contents, `CopySpec`, and reproducibility.
- [Gradle — AbstractArchiveTask](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.AbstractArchiveTask.html): archive properties, `archiveFileName`, `archiveFile`, `destinationDirectory`.
- [Gradle — Jar Task](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html): JAR content, manifest, and archive naming.
- [Gradle — Zip Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.Zip.html): Zip archive configuration.
- [Gradle — Tar Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.Tar.html): TAR compression and extension.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): `archivesName`, default directories, and `assemble`.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): Java plugin `jar` and manifest.
- [Gradle — DuplicatesStrategy](https://docs.gradle.org/current/javadoc/org/gradle/api/file/DuplicatesStrategy.html): `FAIL`, `EXCLUDE`, `INCLUDE`, `WARN`, and `INHERIT`.
- [Gradle — CopySpec API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/CopySpec.html): copy source, destination, filters.
- [Gradle — Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`/artifactId/version.
- [Gradle — Custom Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): supplementary artifacts, classifier, and extension.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `TaskProvider`, `named`, `register`.
