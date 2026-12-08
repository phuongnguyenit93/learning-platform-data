# JAR, ZIP, TAR, and Distinguishing `classes` from Distributable Artifacts in Gradle

## 1. Objective: Compiling Does Not Mean You Have a Deliverable Product

When running `./gradlew classes`, a Java project may have successfully produced `.class` files. However, a directory containing bytecode **does not mean** a JAR has been packaged, and it certainly does not mean another user can extract and run the complete application on a clean machine.

Gradle distinguishes these layers:

1. **Source**: the `.java` files and resources you write.
2. **Compiled outputs**: the compiled `.class` files and processed resources, typically under `build/classes/java/main` and `build/resources/main`.
3. **JAR artifact**: a Java archive containing the outputs of a source set, typically at `build/libs/<project>-<version>.jar`.
4. **ZIP/TAR archive**: a container file that can carry JARs, scripts, documentation, configuration, and runtime dependencies depending on the `CopySpec`.
5. **Application distribution**: a **convention-based distribution layout** (for example `bin/`, `lib/`, `config/`), containing launch scripts, runtime dependencies, and the components required to run the application.
6. **Publication**: an artifact/module published to a Maven/Ivy repository with coordinates and metadata for other projects to resolve. A publication may reference a JAR, but it **is not** the same operation as creating a ZIP/TAR.

After this lesson, you will be able to:

- Accurately distinguish `classes`, `jar`, `assemble`, `build`, and `check`.
- Understand `Jar`, `Zip`, and `Tar` as three Gradle task types, along with their similarities and differences in file format.
- Know that a JAR usually contains only main outputs and **does not automatically embed all runtime dependency JARs**.
- Create a Java 17 + Gradle Kotlin DSL example with a JAR, a custom ZIP, a custom TAR.GZ, and an application distribution.
- Inspect archive contents using `jar tf`, `unzip -l`, and `tar -tf`, instead of relying solely on the filename.
- Understand that `application` automatically applies `java` and `distribution`, creating `run`, `startScripts`, `installDist`, `distZip`, and `distTar`.
- Diagnose why `java -jar` fails to run even though `./gradlew run` and the generated start scripts succeed.
- Customize archive naming, source sets, copy specifications, duplicate policies, file permissions, and reproducibility.
- Choose the right artifact for publishing a library, distributing an application, providing sources, or deploying to a new machine.

**Rule of thumb:** `classes` produces **compiled contents**; `jar` produces a **Java binary artifact**; `distZip`/`distTar` produce a **distribution package following a specific layout**. A filename extension alone does not indicate that the package is self-sufficient to run.

## 2. From Source to `classes`, JAR, and Distribution

A typical Java application:

```text
src/main/java/demo/Main.java
src/main/resources/banner.txt
               |
               v
     compileJava / processResources
               |
        +------+------+
        |             |
        v             v
build/classes/      build/resources/
java/main/...       main/banner.txt
        |             |
        +------+------+
               |
               v
         sourceSets.main.output
               |
               +------------------------+
               |                        |
               v                        v
             jar                     run
               |                  (JavaExec with
               |                 runtimeClasspath)
               v
  build/libs/archive-lab-1.0.0.jar
               |
               +----------------------------+
               |                            |
               v                            v
       Custom Zip / Tar               Application plugin
    (contents per CopySpec)        startScripts + runtime deps
                                            |
                                +-----------+-----------+
                                |           |           |
                                v           v           v
                              distZip     distTar    installDist
                                |           |           |
                                v           v           v
                          .zip archive  .tar archive  directory tree
```

**Reading the diagram accurately:** `run` uses outputs/classes and runtime dependencies to launch, so it **does not necessarily wait for the JAR**. Meanwhile, an Application plugin distribution typically contains **the built JAR + runtime library JARs + scripts**. If a project uses custom plugins or variants, inspect the actual task graph.

### 2.1. `classes` Is a Lifecycle Task, Not a File Format

The Java plugin creates `compileJava`, `processResources`, and `classes`. The `classes` task typically depends on compilation and resource processing:

```text
classes
  ├── compileJava
  └── processResources
```

The outputs usually look like:

```text
build/
├── classes/java/main/demo/Main.class
└── resources/main/banner.txt
```

These are **compiled directories/outputs**, not a fixed-name `classes.jar`. Specifically:

- `./gradlew clean classes` does not need to produce a `build/libs/*.jar` file.
- `classes` does not resolve or copy all runtime JARs into the output directory.
- `processResources` may perform resource filtering/copying; the result does not necessarily match the raw bytes in `src/main/resources` if rules are configured.
- The classes directory can be used directly by an IDE, the `run` task, tests, or Gradle's variant-aware classpath.
- If an old JAR remains in `build/libs` after running `classes`, do not assume the `classes` task created it; run `clean classes` in a sandbox to observe.

### 2.2. What Is `sourceSets.main.output`?

With the Java plugin, `sourceSets.main.output` is a collection of compiled classes directories and processed resources for the `main` source set. It is packaged by `Jar` by default; it **is not** an output archive file. In Kotlin DSL, you can access it with:

```kotlin
val mainOutput = sourceSets.main.get().output
```

This **retrieves a `SourceSetOutput` object**; placing it in a build script does not write a file by itself. Tasks that accept it as an input will have Gradle wire task dependencies to the producer tasks when producer information is properly modeled.

When a project uses generated Java sources, annotation processing, or custom resource directories, the output may consist of multiple directories. Do not hardcode only `build/classes/java/main` and accidentally drop processed resources or generated classes.

## 3. Comparison Table of JAR, ZIP, and TAR

| Format | Gradle task type | Data format | Typical use | Automatically includes dependencies? |
| --- | --- | --- | --- | --- |
| **JAR** (`.jar`) | `Jar` | ZIP-compatible archive with Java conventions (`META-INF/MANIFEST.MF`) | Java library/module artifact, classpath | **No**, unless another packaging strategy is configured |
| **ZIP** (`.zip`) | `Zip` | ZIP archive, typically with per-entry compression | Application bundles, docs, scripts, assets | **Not automatically** for custom Zip; yes for Application distribution |
| **TAR** (`.tar`) | `Tar` | TAR container, uncompressed by default | Unix-style distribution, preserves structure/permissions | **Not automatically** for custom Tar; yes for Application distribution |
| **TAR.GZ** (`.tar.gz`/`.tgz`) | `Tar` + `Compression.GZIP` | TAR container with whole-stream gzip compression | Compressed Unix-style release bundle | Depends on `CopySpec` or distribution |
| **Application distribution** | `distZip`/`distTar`/`installDist` | ZIP/TAR or directory tree | App launched via scripts, JARs in `lib/` | **Includes runtime deps** via the Application plugin |

**A JAR actually uses the ZIP structure**, but a JAR follows Java class-loading, manifest, and JAR-signing conventions. Renaming `.zip` to `.jar` **does not** automatically create a valid Java artifact; conversely, a ZIP containing a JAR does not necessarily have a manifest for the JVM to run directly.

**TAR differs from ZIP:** TAR describes a file tree and metadata, and TAR itself is usually **uncompressed**; gzip compression is a separate step. Both ZIP and TAR can be used across multiple operating systems; there is no rule that "ZIP is only for Windows, TAR is only for Linux." Both default application packages typically carry **both the Unix script and the Windows script**.

## 4. What Does `jar` Include and Exclude by Default?

Applying the Java plugin:

```kotlin
plugins {
    java
}
```

Gradle creates the `jar` task (of type `Jar`), takes the `main` source set outputs, and usually produces `build/libs/<name>-<version>.jar`. If the project has `version = "1.0.0"` and name `archive-lab`, the default archive is:

```text
build/libs/archive-lab-1.0.0.jar
```

The typical contents are:

```text
META-INF/
META-INF/MANIFEST.MF
demo/Main.class
banner.txt
```

Excluded by default:

- `src/main/java/demo/Main.java` (uncompiled source, unless a sources JAR or custom packaging is enabled).
- `src/test/java/...` and test class outputs.
- `build/reports/tests/test`, PMD/SpotBugs/JaCoCo reports.
- All Maven dependencies in `runtimeClasspath`.
- Bash/Windows start scripts, README, license, and config files outside the source set unless explicitly added.
- Distribution directories `bin/`, `lib/`, `docs/`.

**Use `jar tf <file.jar>` to inspect rather than guessing from the filename.** If `ClassNotFoundException` or `NoClassDefFoundError` occurs with `java -jar`, the cause may be a missing runtime dependency, not a missing main class in the JAR.

### 4.1. What Does `Main-Class` in the Manifest Mean?

The `META-INF/MANIFEST.MF` file can declare:

```text
Manifest-Version: 1.0
Main-Class: demo.Main
```

This tells the JVM the entry point when using `java -jar`. However, **`Main-Class` does not add dependency JARs into the same archive**. According to `java -jar` semantics, the JVM relies on the executable JAR / manifest classpath; passing `-cp` alongside `-jar` does not work the way learners often expect. Generated application start scripts or custom launchers manage the classpath more explicitly.

Without `Main-Class`, you may encounter:

```text
no main manifest attribute, in archive-lab-1.0.0.jar
```

With `Main-Class` present but `commons-lang3` missing, you may encounter:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

These are **illustrative error forms**. Exact locations and stack traces vary by Java version and code path. Inspect the dependency graph and JAR contents before editing the manifest or trying to build a fat JAR.

## 5. Task Lifecycle: `classes`, `jar`, `assemble`, `check`, `build`

| Task | Role | Typical minimal output |
| --- | --- | --- |
| `compileJava` | Compiles main Java sources | `.class` outputs |
| `processResources` | Copies/transforms main resources | Resources outputs |
| `classes` | Lifecycle task for main compile + resources | Does not create an archive itself |
| `jar` | Creates Java archive of main outputs | `build/libs/<name>-<version>.jar` |
| `assemble` | Aggregates outputs to be assembled | For Java: usually jar; for Application: **also dist archives** |
| `test` | Runs unit tests in a test worker JVM | Test reports, does not create a distribution JAR |
| `check` | Runs verification tasks per plugins | Tests, static analysis, etc. |
| `build` | Aggregate lifecycle task | `assemble` + `check` |
| `run` | Launches the application via `JavaExec` | Direct runtime classpath, no archive needed |
| `distZip`/`distTar` | Packages the main distribution | ZIP/TAR with scripts and runtime JARs |
| `installDist` | Creates a directory distribution | `build/install/<project>/...` |

**Key point about the Application/Distribution plugin:** the distribution tasks `distZip`/`distTar` are wired into `assemble`. Therefore, `./gradlew assemble` or `./gradlew build` for an application can produce **both the JAR and the ZIP/TAR**; it is not true that "`assemble` only creates the JAR." If you only need a ZIP, invoke `distZip` directly to avoid creating an unwanted TAR. If you only want verification without building distribution archives, you can run `check`.

In a Java library project that **does not** apply the Distribution/Application plugin, `assemble` usually only pulls in the `jar` task along with any other archives configured by the build; it does not automatically generate `distZip`/`distTar`.

## 6. Standalone Demo: A Java 17 App with a Runtime Dependency

This example uses **Gradle Kotlin DSL**, the Application plugin (which automatically applies Java and Distribution), Java 17, and one external dependency: Apache Commons Lang 3. The steps will demonstrate:

- `classes` only produces compiled outputs/resources.
- `jar` creates a Java artifact with a manifest, but still requires Commons Lang.
- `run` and the generated distribution scripts work because the runtime classpath is complete.
- `distZip`/`distTar` provide the runtime dependencies and scripts.
- Custom `artifactZip`/`artifactTarGz` only contain what we explicitly declare and **do not automatically become a complete distribution**.

Prerequisites to run: **JDK 17**, a JDK 17-compatible Gradle Wrapper, and access to Maven Central when the dependency is not yet cached.

### 6.1. Directory Structure

```text
archive-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── README.md
├── src/
│   ├── main/
│   │   ├── java/demo/Main.java
│   │   └── resources/banner.txt
│   └── dist/
│       └── config/app.properties
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

This is a **single Gradle project**, not a multi-project build. The file `src/dist/config/app.properties` is placed into the distribution root by the Application/Distribution plugin convention, and **is not a resource on the main classpath**.

`settings.gradle.kts`:

```kotlin
rootProject.name = "archive-lab"
```

`README.md`:

```markdown
# Archive Lab

Run the generated script in bin/ after installing or extracting the distribution.
The application's JAR and runtime dependency JARs are under lib/.
```

`src/main/resources/banner.txt` (single line, ending with a newline):

```text
RESOURCE_OK
```

`src/dist/config/app.properties`:

```properties
mode=demo
```

The app in this example **does not read** `app.properties` itself; it only illustrates an external configuration file outside the JAR packaged into the distribution. Production projects need to define explicit config loading paths, secrets handling, and precedence.

### 6.2. Java Source `src/main/java/demo/Main.java`

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        String greeting = StringUtils.capitalize("hello from gradle");

        try (InputStream input = Main.class.getResourceAsStream("/banner.txt")) {
            if (input == null) {
                throw new IllegalStateException("banner.txt not on classpath");
            }
            System.out.print(new String(input.readAllBytes(), StandardCharsets.UTF_8));
        }

        System.out.println(greeting);
    }
}
```

The code relies on:

- `banner.txt` as a **processed resource** from the `main` source set, present in the JAR/classpath.
- `StringUtils` from **Apache Commons Lang 3**, which is not part of JDK 17. Gradle must provide the dependency on `compileClasspath` and `runtimeClasspath`.
- `getResourceAsStream("/banner.txt")` reading the resource from the classpath, not from a hardcoded machine filesystem path.
- `readAllBytes()`, available since Java 9; valid with toolchain 17.
- `StringUtils.capitalize("hello from gradle")`, returning the string `Hello from gradle`.

When the classpath is complete and the resource is present, the application's stdout is **exactly two lines**:

```text
RESOURCE_OK
Hello from gradle
```

This is only the **stdout from the Java program**; Gradle may also print task statuses, warnings, or download progress unless quiet mode is used.

### 6.3. Complete `build.gradle.kts`

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.bundling.Compression
import org.gradle.api.tasks.bundling.Tar
import org.gradle.api.tasks.bundling.Zip
import org.gradle.jvm.tasks.Jar

plugins {
    application
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("demo.Main")
}

// jar is a Java artifact: Main-Class specifies the entry point,
// and does NOT automatically embed Commons Lang into this jar.
tasks.named<Jar>("jar") {
    manifest {
        attributes["Main-Class"] = "demo.Main"
    }
}

// Add documentation to the main application distribution.
// src/dist/ is added by the distribution plugin convention.
distributions {
    main {
        contents {
            from("README.md") {
                into("docs")
            }
        }
    }
}

// Explicitly specify the reproducibility policy when the project still supports
// Gradle older than 9.0. Gradle 9+ uses these two values by default.
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

// Two custom archives: only contain jar + README, without
// start scripts or the Commons Lang runtime JAR.
tasks.register<Zip>("artifactZip") {
    archiveBaseName.set("archive-lab")
    archiveVersion.set("1.0.0")
    archiveClassifier.set("artifact-only")
    destinationDirectory.set(layout.buildDirectory.dir("packages"))

    from(tasks.named<Jar>("jar")) {
        into("lib")
    }
    from("README.md") {
        into("docs")
    }
}

tasks.register<Tar>("artifactTarGz") {
    archiveBaseName.set("archive-lab")
    archiveVersion.set("1.0.0")
    archiveClassifier.set("artifact-only")
    archiveExtension.set("tar.gz")
    destinationDirectory.set(layout.buildDirectory.dir("packages"))
    compression = Compression.GZIP

    from(tasks.named<Jar>("jar")) {
        into("lib")
    }
    from("README.md") {
        into("docs")
    }
}
```

**Points to verify carefully:**

1. `application` is a **Gradle core plugin**; it automatically applies the Java and Distribution plugins. You do not need to declare `java` and `distribution` a second time.
2. `group` is a coordinate used for module publication; it **does not change the default archive path** when base name/version are already configured.
3. `version="1.0.0"` gives the JAR a version suffix, and the default distribution archives use this version as well.
4. `java.toolchain` selects the Java 17 compiler; it does not force the JVM running the Gradle Daemon to also be 17.
5. `application.mainClass` specifies the main entry point for `run`/generated scripts. `jar.manifest` is configured separately to allow testing `java -jar`.
6. `distributions.main.contents` adds `README.md` into `docs/` inside the **distribution**, without automatically putting README into the JAR.
7. `src/dist/` is added by the Application/Distribution plugin convention to the distribution root, so `config/app.properties` appears in the ZIP/TAR/`installDist`.
8. `AbstractArchiveTask` configuration affects `Jar`/`Zip`/`Tar`. Gradle 9.0+ is reproducible by default for file order/timestamps/permissions; explicitly setting these two flags helps if Gradle 8.x is still used.
9. `from(tasks.named<Jar>("jar"))` takes a **task provider** as its source, so Gradle knows `artifactZip`/`artifactTarGz` need the output of `jar`. Do not point with a string path to a non-existent file and assume the producer task will run automatically.
10. The custom ZIP/TAR.GZ only contain **JAR + README**, without classpath libs and launch scripts; they are **custom archive bundles**, not a complete application distribution.
11. `archiveExtension.set("tar.gz")` sets the proper extension, while `compression = Compression.GZIP` actually enables gzip compression. Renaming `.tar` to `.tar.gz` without enabling compression is wrong.
12. Custom archives go into `build/packages/`; the default Application distribution goes into `build/distributions/`. Avoid having two tasks write to the same output path/name.

### 6.4. Running Each Phase in Order

On Linux/macOS:

```bash
./gradlew --version
./gradlew clean classes
./gradlew jar
./gradlew -q run
./gradlew distZip distTar installDist
./gradlew artifactZip artifactTarGz
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean classes
.\gradlew.bat jar
.\gradlew.bat -q run
.\gradlew.bat distZip distTar installDist
.\gradlew.bat artifactZip artifactTarGz
```

**After `clean classes`:** main classes/resources exist, no JAR needed yet. **After `jar`:** `build/libs/archive-lab-1.0.0.jar` exists. **After `run`:** the app runs via a classpath including Commons Lang, printing `RESOURCE_OK` and `Hello from gradle`. **After distribution tasks:** ZIP/TAR files and the install directory exist. **After custom tasks:** ZIP/TAR.GZ files containing only the JAR and README exist.

If the Gradle Wrapper does not yet exist in a brand-new directory, use a temporarily installed Gradle to generate the Wrapper, then run the commands above. If CI does not have JDK 17 and no toolchain download resolver is configured, the build may fail before the packaging step—do not conclude the source/JAR is wrong.

### 6.5. Expected Output Paths

```text
build/
├── classes/java/main/demo/Main.class
├── resources/main/banner.txt
├── libs/archive-lab-1.0.0.jar
├── distributions/
│   ├── archive-lab-1.0.0.zip
│   └── archive-lab-1.0.0.tar
├── install/archive-lab/
│   ├── bin/
│   │   ├── archive-lab
│   │   └── archive-lab.bat
│   ├── lib/
│   │   ├── archive-lab-1.0.0.jar
│   │   └── commons-lang3-3.14.0.jar
│   ├── config/app.properties
│   └── docs/README.md
└── packages/
    ├── archive-lab-1.0.0-artifact-only.zip
    └── archive-lab-1.0.0-artifact-only.tar.gz
```

This is the **expected output structure according to the demo's tasks and conventions**, not a literal log captured across every Gradle version. The files in `build/distributions` have an **inner root directory** named `archive-lab-1.0.0/` accordingly. The exact runtime dependency filenames and versions depend on the dependency Gradle resolves. If you change `archiveBaseName`, `applicationName`, `version`, or the distribution name, the paths will change.

### 6.6. Inspecting the JAR with the JDK

```bash
jar tf build/libs/archive-lab-1.0.0.jar
```

Expected key entries:

```text
META-INF/
META-INF/MANIFEST.MF
demo/Main.class
banner.txt
```

`jar tf` may print directories/entries in a different order. What matters is that the **class and resource are present**, not the display order. You can also read the manifest after unzipping, for example `unzip -p build/libs/archive-lab-1.0.0.jar META-INF/MANIFEST.MF` if the `unzip` tool is available.

Do not run `jar tf build/classes/java/main`: `jar tf` reads an archive file, not a directory for listing class contents. For a compiled output directory, use `find` or `Get-ChildItem`.

### 6.7. Trying `java -jar` to Understand Missing Dependencies

Because the build script configured `Main-Class`, you can try:

```bash
java -jar build/libs/archive-lab-1.0.0.jar
```

**Expected to FAIL** because `org.apache.commons.lang3.StringUtils` is not inside the plain JAR and the manifest does not declare an external classpath. Typical root cause:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

This **does not mean `jar` packaged incorrectly**. It packaged the exact default Java artifact; you are using the **wrong launch model** for an application with runtime dependencies.

Do not fix this by renaming a ZIP to a JAR or blindly stuffing the entire `runtimeClasspath` into the JAR. When a standalone runnable app is needed, use an application distribution / start scripts or a deliberate packaging strategy such as a Shadow fat JAR with clear dependency/resource merging, licensing, and duplicate policies.

### 6.8. Running the Installed Application Distribution

Linux/macOS:

```bash
./build/install/archive-lab/bin/archive-lab
```

Windows PowerShell:

```powershell
.\build\install\archive-lab\bin\archive-lab.bat
```

When a compatible Java runtime is available, the scripts generated by the Application plugin set up a classpath containing `lib/archive-lab-1.0.0.jar` **and** `lib/commons-lang3-3.14.0.jar`; application output:

```text
RESOURCE_OK
Hello from gradle
```

Note that **the target machine still needs a suitable Java runtime**, unless you also package a runtime image using `jlink`/`jpackage` or another tool. The default Application distribution **does not bundle its own JRE**. Do not advertise this ZIP/TAR as a native executable that requires no Java.

### 6.9. Inspecting ZIP and TAR with OS Tools

Linux/macOS:

```bash
unzip -l build/distributions/archive-lab-1.0.0.zip
tar -tf build/distributions/archive-lab-1.0.0.tar

unzip -l build/packages/archive-lab-1.0.0-artifact-only.zip
tar -tzf build/packages/archive-lab-1.0.0-artifact-only.tar.gz
```

PowerShell can inspect a ZIP using `tar -tf` in environments with ZIP-capable bsdtar, or use `Expand-Archive` into a **sandbox directory**. To inspect a JAR without `unzip`, use `jar tf` from the JDK. Windows `tar.exe` is present on many environments though not all older Windows versions; if missing, install a compatible TAR tool.

**Expected comparison:**

- `distZip`/`distTar`: has `bin/` launcher scripts and `lib/` containing app + Commons Lang JAR, `config/`, `docs/`.
- `artifactZip`/`artifactTarGz`: only has `lib/archive-lab-1.0.0.jar` and `docs/README.md`; **no Commons Lang and no scripts**.
- `jar`: has `demo/Main.class` and `banner.txt` inside the archive, without the full distribution hierarchy.
- `classes`: directory outputs, no ZIP/TAR.

It is the **contents** that determine whether an archive is meant for end-user execution, for developers consuming a library, or is just a manual bundle.

## 7. Why Do `distZip`/`distTar` Solve the Runtime Classpath Problem?

The Application plugin automatically creates a **main distribution** with a typical layout:

```text
archive-lab-1.0.0/
├── bin/
│   ├── archive-lab
│   └── archive-lab.bat
├── lib/
│   ├── archive-lab-1.0.0.jar
│   └── commons-lang3-3.14.0.jar
├── config/app.properties
└── docs/README.md
```

- `bin/` contains OS-specific start scripts generated by the `startScripts` task.
- `lib/` contains the app JAR and **all runtime dependencies** from the application's `runtimeClasspath`.
- `src/dist` adds optional files to the distribution root.
- `distributions.main.contents` adds custom documents or configs via `CopySpec`.
- `distZip` creates a ZIP of the layout, `distTar` creates a TAR of the layout, and `installDist` creates a filesystem tree for the same purpose.
- `assembleDist` is a lifecycle task that invokes both `distZip` and `distTar`.
- `assemble`/`build` may also produce distribution archives due to plugin wiring.

**Do not confuse this:** the Distribution plugin's default `distTar` is a **plain TAR** with extension `.tar`, not a TAR.GZ by default. To get a gzipped tarball, you must configure `compression`/`archiveExtension` on the appropriate task or create a custom `Tar` task as in the demo.

**If you do not want to ship every runtime dependency:** you must design a different distribution layout/launch strategy and prove the classpath remains valid. Deleting JARs from `lib` just to shrink size can cause `ClassNotFoundException` on a clean machine.

## 8. A Library JAR and an Application Distribution Are Two Different Contracts

### 8.1. A Java Library for Other Developers via Maven/Ivy

For a library module:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}
```

`jar` creates the binary library JAR; `maven-publish` can publish it alongside a POM/Gradle Module Metadata, group/name/version, API/runtime dependencies, and variants. **A bare JAR file does not fully describe transitive dependencies** when a consumer simply copies the file manually.

To add a sources JAR / Javadoc JAR:

```kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
```

These calls create the `sourcesJar` and `javadocJar` tasks along with outgoing variants/publications when supported by the plugins. A **Sources JAR** contains source files for IDEs/developers, **not** compiled classes for running the app. A **Javadoc JAR** contains documentation, not a runtime JAR.

This is **an approach for a library project**, not a drop-in replacement for the Application demo build script if you still want the code to run via `run`/`distZip`. A library artifact distribution can use the `java-library-distribution` plugin when a ZIP containing the library and runtime deps is needed for offline consumption, but that differs from an application distribution with start scripts.

### 8.2. An Application for Users to Run on a Clean Machine

For an application needing launch scripts and a classpath:

```kotlin
plugins {
    application
}

application {
    mainClass.set("demo.Main")
}
```

This is a **minimal launcher template**; it requires sources, dependencies, and repositories like the demo to actually run. If the app also needs database configs, templates, SQL migrations, native libs, or user docs, add them to the distribution with clear paths and permissions.

A server application may use a Docker/OCI image, a `jlink` runtime image, or a `jpackage` installer instead of traditional ZIP/TAR bundles. There is no single universally right choice; select the format based on the **consumer of the artifact**: developers resolve a Maven module, servers deploy an OCI image, ops downloads a TAR.GZ, end users run an installer, and CI archives a debug ZIP.

## 9. Customizing `Jar` Without Breaking the Default Output

Example of changing the **classifier** for an additional JAR without modifying the default `jar`:

```kotlin
tasks.register<Jar>("diagnosticsJar") {
    archiveClassifier.set("diagnostics")
    destinationDirectory.set(layout.buildDirectory.dir("libs"))

    from(sourceSets.main.get().output)
}
```

With `project.name=archive-lab` and `version=1.0.0`, this task produces:

```text
build/libs/archive-lab-1.0.0-diagnostics.jar
```

**Note:** this only creates **an additional JAR containing the main output**; it does not contain any special diagnostics files unless you add them. Task producer relationships may be needed for separately generated files. When using a source set output per the Gradle model, Gradle can wire producer tasks; when using only a string path to a file produced by another task, pass a `TaskProvider`/Provider output into `from(...)` or `builtBy`.

### 9.1. Which Properties Change the Archive Name?

```kotlin
tasks.named<Jar>("jar") {
    archiveBaseName.set("my-library")
    archiveVersion.set("2.0.0")
    archiveClassifier.set("plain")
    archiveExtension.set("jar")
}
```

For example, the JAR task will be named according to the convention:

```text
my-library-2.0.0-plain.jar
```

This is a **separate replacement snippet** for learning archive naming. Do not paste it into the Application demo and expect `archive-lab-1.0.0.jar` in the distribution/outputs/commands to stay unchanged. Publication plugins and generated start scripts may need alignment if you customize the classifier or name.

Properties of `AbstractArchiveTask`:

| Property | Role | Example |
| --- | --- | --- |
| `archiveBaseName` | Base part of the name | `archive-lab` |
| `archiveAppendix` | Additional descriptor before version | `cli` |
| `archiveVersion` | Version in the filename | `1.0.0` |
| `archiveClassifier` | Distinguishes artifact variants | `sources`, `plain`, `all` |
| `archiveExtension` | File extension, must match actual bytes | `jar`, `zip`, `tar`, `tar.gz` |
| `archiveFileName` | Overrides the entire name | `release.zip` |
| `destinationDirectory` | Output directory | `build/libs`, `build/distributions` |
| `archiveFile` | Provider of the full output path | Usable by other tasks/`CopySpec` |

Do not hardcode `build/libs/lib.jar` in a consuming task when the producer task already exposes an `archiveFile` provider. Using the provider informs Gradle of producer task dependencies and prevents mismatches when the version or classifier changes.

### 9.2. `META-INF/MANIFEST.MF` and Multi-Release JARs

A JAR manifest may include `Implementation-Title`, `Implementation-Version`, `Automatic-Module-Name`, `Main-Class`, or `Multi-Release: true` as needed.

- `Main-Class` specifies the executable entry point.
- `Automatic-Module-Name` supports JPMS naming for an automatic module; it does not generate a Java module descriptor automatically.
- Multi-release JARs use `META-INF/versions/<N>/...` according to JVM rules and require building/testing the appropriate bytecode variants; merely adding `Multi-Release: true` to the manifest without the proper layout is pointless.
- Manifest attributes do not replace Maven POM or Gradle Module Metadata.
- If JAR signing is used, the checksum/signature process is distinct from adding a few key/value entries to the manifest.

Include only manifest entries that serve the artifact's actual contract; do not "stuff extra metadata in just in case."

## 10. Customizing ZIP/TAR with `CopySpec`

`Jar`, `Zip`, and `Tar` share most of the **CopySpec** mechanism:

- `from(...)`: source file tree or `TaskProvider`.
- `into(...)`: relative path inside the archive.
- `include(...)`, `exclude(...)`: filter files.
- `rename(...)`, `eachFile(...)`: transform paths/names by policy.
- `duplicatesStrategy`: how to handle multiple sources sharing the same internal archive path.
- `filePermissions`/`dirPermissions`: permissions of entries when supported by the format/tool.

Example of a ZIP containing only docs and a script:

```kotlin
tasks.register<Zip>("docsZip") {
    archiveClassifier.set("docs")
    destinationDirectory.set(layout.buildDirectory.dir("packages"))

    from("README.md") {
        into("docs")
    }
    from("scripts") {
        include("*.sh")
        into("bin")
    }
}
```

**This snippet is not standalone if no `scripts` directory exists**; when the directory is missing or nothing matches, the scripts part may be empty. It does not auto-generate launchers like the Application plugin. Distinguish between declared copy sources and what was actually produced.

### 10.1. Two Sources Mapping to the Same Path Inside the Archive

For example:

```text
folderA/config.yml
folderB/config.yml
```

If both are added with `from(...)` into the archive root, they will collide at `config.yml`. Common strategies:

| `DuplicatesStrategy` | Effect |
| --- | --- |
| `FAIL` | Fails the task, forcing you to resolve the conflict |
| `EXCLUDE` | Skips subsequent duplicates; depends on ordering |
| `INCLUDE` | May create multiple entries at the same path; archive reading behavior can be unpredictable |
| `WARN` | Allows duplicates but logs a warning |
| `INHERIT` | Inherits from the parent `CopySpec` or task policy |

For distributions that will be extracted and deployed, `FAIL` is usually a good choice unless there is a deliberate reason to keep duplicates:

```kotlin
import org.gradle.api.file.DuplicatesStrategy

tasks.named<Zip>("artifactZip") {
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
```

This is an **addition to the demo**. Do not blindly set `EXCLUDE`, as it can silently drop an important config or service descriptor. For fat JARs, entries such as `META-INF/services/*` may need **proper semantic merging** rather than picking one arbitrarily.

### 10.2. Filtering Files and Internal Paths

```kotlin
tasks.named<Zip>("artifactZip") {
    from("docs") {
        include("**/*.md")
        exclude("private/**")
        into("manual")
    }
}
```

This is an **additional snippet if the project has `docs/`**; it is not part of the demo if `docs` does not exist. `CopySpec` paths are paths **inside the archive** and do not create corresponding directories outside. Placing a JAR under `into("lib")` puts the file under `lib/` inside the ZIP without moving the original in `build/libs`.

## 11. Plain TAR, TAR.GZ, and Script Execute Permissions

Gradle's `Tar` task has a `compression` property, for example:

```kotlin
import org.gradle.api.tasks.bundling.Compression
import org.gradle.api.tasks.bundling.Tar

tasks.register<Tar>("myCompressedTar") {
    archiveFileName.set("custom-bundle.tar.gz")
    destinationDirectory.set(layout.buildDirectory.dir("packages"))
    compression = Compression.GZIP
    from("src/dist")
}
```

This snippet assumes `src/dist` exists, as in the section 6 demo. If the project has no files there, the archive may be empty. Set **both the actual compression and the right extension** so extraction tools identify the format properly.

Inspection commands:

```bash
tar -tf build/distributions/archive-lab-1.0.0.tar
tar -tzf build/packages/archive-lab-1.0.0-artifact-only.tar.gz
```

- `tar -tf` for plain TAR.
- `tar -tzf` for TAR.GZ.
- Some `tar` implementations auto-detect gzip by signature or extension, but deployment documentation should state explicit commands.
- ZIP compresses per entry; TAR + gzip compresses the entire stream; random-access and streaming extraction behaviors differ.
- TAR stores permissions and ownership in its format; when deploying on Unix, preserve or set execute bits properly for scripts.
- ZIP can also carry permission metadata depending on the tool, though not every extraction tool preserves them across all operating systems.

**Gradle 9+ reproducible archive defaults and file permissions** must be understood carefully: fixed default permissions (`0644` for files, `0755` for directories) can affect script files in custom archives. The Application plugin handles distribution and start script permissions appropriately, but for a custom `Tar`/`Zip` containing `.sh` files you copy yourself, you must **set execute bits explicitly when needed**; do not assume a file ending in `.sh` can be run via `./script.sh` after extraction.

## 12. Archive Reproducibility

An archive with the same logical content can still produce different SHA-256 digests across two builds due to:

- File entries traversed in different filesystem order.
- Each entry recording the current timestamp.
- Different permissions, owner, or OS metadata.
- Generated files containing timestamps, machine paths, hostnames, build numbers, or random IDs.
- Dependencies from dynamic/changing versions resolving to different bytes.
- Different JDK compiler/toolchain, Gradle version, plugin version, or line endings.
- Different compression tool/level or manifest metadata.

Starting with **Gradle 9.0**, `AbstractArchiveTask` tasks (`Jar`/`Zip`/`Tar`/...) default to stable file ordering, fixed timestamps, and stable default permissions. For projects supporting older Gradle versions, you can state explicitly:

```kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

**This helps, but does not guarantee byte-for-byte reproducibility of the entire build.** If Java bytecode differs, a dependency JAR differs, or a script embeds paths/timestamps, archive bytes will still differ. Use a consistent Gradle Wrapper and Java toolchains, pin versions/dependency locking, enable dependency verification, and control generated files.

### 12.1. Measure SHA-256, Do Not Compare by File Size

Linux/macOS:

```bash
sha256sum build/libs/archive-lab-1.0.0.jar
sha256sum build/distributions/archive-lab-1.0.0.zip
```

PowerShell:

```powershell
Get-FileHash build\libs\archive-lab-1.0.0.jar -Algorithm SHA256
Get-FileHash build\distributions\archive-lab-1.0.0.zip -Algorithm SHA256
```

Run on two clean runners with the same Gradle/JDK/dependencies and compare the digest of **the exact same file**. Identical file sizes do not guarantee identical bytes. If hashes differ, inspect `jar tf`/`unzip -l` along with archive entry metadata, then compare each output to find the cause before disabling reproducibility flags.

### 12.2. Do Not Toggle Flags Just to "Fix Checksums"

Setting `isPreserveFileTimestamps=true` or `isReproducibleFileOrder=false` reduces reproducibility; do not re-enable them just to preserve source timestamps/permissions. Prove that functionality genuinely requires that metadata and document the exception.

When execute permissions must be preserved, set permissions deliberately for specific entries instead of inheriting arbitrary permissions from the host filesystem. For custom release archives, test **extracting and running them on the target OS**.

## 13. A Built Artifact Is Not a Published Artifact

`./gradlew jar` creates a file in the local build directory; it **does not** automatically push it to Maven Central, Artifactory, or Nexus. For another Gradle/Maven project to consume it by GAV coordinates, publishing is required:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

This is a **library publication example**, and cannot be copied directly into the Application demo without understanding Gradle scopes/components and repository credentials. In a real build, you also need `repositories` inside `publishing`, policies, POM/Gradle Module Metadata, and release versioning.

**The distinction:**

- `jar`: produces **artifact bytes**.
- `maven-publish`: generates/pushes **publication metadata and artifacts** by GAV, depending on the target task (for example `publishToMavenLocal` or `publish`).
- `distZip`/`distTar`: creates **archives for distribution** to end users/ops, not a Maven publication by default.
- `withSourcesJar()`/`withJavadocJar()`: adds **documentation/source variants**; they do not turn a plain jar into a full application distribution.

If your organization publishes a ZIP/TAR as a special Maven artifact, specify the type/classifier and how downstream consumers use it; do not assume `implementation("group:name:version")` will download a ZIP instead of the library JAR variant.

## 14. Fat JAR, Shaded JAR, and Spring Boot Executable JAR: Do Not Confuse with Plain JAR

When you want a single file runnable via:

```bash
java -jar app-all.jar
```

a common approach is building a **fat/uber JAR** containing app classes and dependencies. However, this **is not the default `jar`**:

- **Shadow plugin** or an equivalent tool can merge dependency JAR contents into a single JAR.
- **Spring Boot `bootJar`** has its own layout and classloader, unlike a plain `jar`.
- Some Java modules require native libraries, agents, security configuration, or external files, so even a fat JAR may not suffice for deployment.
- Shading/relocation can alter package names, reflection, service loaders, and license notices.
- Duplicate resources like `META-INF/services/*`, signatures from dependency JARs, and multi-release entries require proper handling.
- Libraries with licensing restrictions must not be bundled indiscriminately.

**Do not "roll your own fat JAR" like this:**

```kotlin
// Illustrative anti-pattern; do not use blindly in production.
tasks.named<Jar>("jar") {
    from(configurations.runtimeClasspath.get().map { zipTree(it) })
}
```

This snippet does not ensure `runtimeClasspath` contains only JARs, can resolve eagerly during configuration, handles duplicate resources/signatures poorly, and breaks metadata/relocation. It also does not manage module descriptors or transitive licensing. When an executable JAR is needed, choose a dedicated plugin with clear release/compatibility support and test the produced output.

**Selection rule:** if you only need to ship a JVM app to machines that already have Java, an Application distribution with `bin/` + `lib/` is very easy to inspect. If a single-file command or specialized packaging is required, a fat JAR can fit, provided it has a dedicated verification workflow.

## 15. Inspecting an Artifact Before Handing It Over

A technical checklist for a release package:

1. **Correct version/name?** Does `archive-lab-1.0.0.zip` match `project.version`? Make sure `unspecified` did not slip in accidentally.
2. **Correct contents?** Use `jar tf`, `unzip -l`, `tar -tf` to verify classes, resources, libs, scripts, and docs are present.
3. **Correct launcher?** Do generated `bin/archive-lab` and `bin/archive-lab.bat` run from the installed/extracted distribution?
4. **Correct runtime deps?** Is `commons-lang3-3.14.0.jar` copied into `lib/`, not just sitting in the Gradle cache?
5. **Correct Java version?** Are the bytecode/JDK toolchain and target runtime compatible?
6. **Correct permissions?** Does the POSIX start script have the execute bit in the deployment environment, or is it invoked via `sh`/`bash`?
7. **No leaked secrets?** Does the archive avoid `.env`, user-home `gradle.properties`, access tokens, private keys, or debug dumps?
8. **No duplicate entries?** Are duplicate paths/resources handled deliberately?
9. **No developer absolute paths?** Avoid archives containing `/Users/alice/...`, `C:\Users\...`, or generated scripts hardcoding a developer machine.
10. **Reproducible output?** Check reproducible build flags, stable dependencies, and checksums.
11. **Licenses/notices included?** If bundling third-party runtime JARs, comply with license/notice policies.
12. **Provenance/signatures?** Record SHA-256 and sign/attest release artifacts when required by the pipeline.
13. **Clean-machine smoke test?** Extract the release archive into a new directory and run the launcher without relying on project build outputs or the Gradle cache.
14. **Correct consumer contract?** If the artifact is a library, test a downstream Maven/Gradle consumer; if an application, test the start scripts.

**Important:** ZIP/TAR is a transport format, **not a security guarantee**. When extracting untrusted archives, guard against Zip Slip / path traversal, symlinks, and writing files outside a sandbox. Only extract artifacts from trusted sources with appropriate tools.

## 16. Symptom-Based Troubleshooting

| Symptom | Possible cause | Diagnosis/fix |
| --- | --- | --- |
| `./gradlew classes` passes but `build/libs` has no JAR | `classes` does not package an archive | Run `jar` or `assemble` |
| `jar` creates a JAR, but `java -jar` reports no main manifest | Missing `Main-Class` | Configure manifest or use the proper launcher |
| `Main-Class` exists, but `NoClassDefFoundError` occurs | Runtime dependencies are not inside a plain JAR | Use `run`/Application distribution or proper classpath packaging |
| `./gradlew run` passes, `java -jar` fails | `run` uses `runtimeClasspath`; plain JAR does not auto-bundle | Expected difference, not a `run` bug |
| `distZip` task does not exist | `distribution`/`application` plugin not applied | Apply the right plugin and check tasks |
| `installDist` creates no new JAR outside `lib` | It creates a directory tree, not a ZIP archive output | Inspect `build/install/<project>` |
| `distTar` produces `.tar` instead of `.tar.gz` | Default TAR does not gzip-compress | Configure `compression=GZIP` and extension or use a custom task |
| ZIP contains the JAR, but does not run on a clean machine | Missing runtime deps, start scripts, or Java | Use Application distribution and smoke test |
| `archiveFileName` looks right, but `tar -tzf` fails | Actual bytes are not gzipped; only renamed | Enable `Compression.GZIP` |
| Custom `artifactZip` is missing after `assemble` | Custom task not wired to lifecycle | Invoke the task directly or `assemble.dependsOn(artifactZip)` |
| `distZip` runs during `assemble` unexpectedly | Distribution plugin wires dist archives into `assemble` | Run `jar` if you only need the JAR; `check` for verification |
| Compile task is UP-TO-DATE, yet JAR did not update | `jar` has its own inputs/outputs and cache | Check task outcomes; use `--rerun-tasks` when verifying |
| JAR is missing `banner.txt` | Wrong resource path or `processResources` skipped/filtered | Inspect `src/main/resources`, `build/resources/main`, and `jar tf` |
| JAR includes test classes | Custom `from(sourceSets.test.output)` or wrong packaging | Bundle only `sourceSets.main.output` for main artifact |
| Multiple entries share the same path | Multiple sources map to the same relative path | Set `DuplicatesStrategy.FAIL`, fix `CopySpec` |
| Unix script fails with permission denied | Execute bit lost during archiving/copying/extraction | Set archive permissions and smoke test on target OS |
| TAR extracts wrong permissions | Differing tools/format/copy rules | Check tar headers, `filePermissions`, and target OS |
| ZIP/TAR SHA-256 changes between builds | Different timestamps/order/permissions/inputs | Pin toolchain/deps; enable reproducibility flags and inspect entry metadata |
| Archive contains unintended secret files | `CopySpec` used overly broad `from(".")` | Whitelist only required contents, exclude secrets, scan archive |
| `Could not find commons-lang3` | Wrong repo, network, or dependency coordinates | Check `mavenCentral()`, dependency graph, credentials |
| `build` fails due to unit test even though JAR was built | `build` includes `check`/`test` | Fix the test, or run `jar` when only a debug artifact is needed |
| `sourcesJar` is created but cannot run | It holds sources, not compiled classes | Use the binary JAR at runtime |
| Downstream consumer misses dependencies when copying JAR | A single JAR does not carry the full module graph | Publish Maven/Ivy metadata rather than just handing over a file |
| `java -jar` with `-cp` still misses dependencies | `-jar` does not combine `-cp` as assumed | Use generated start scripts or `java -cp ... demo.Main` |
| Application bundle fails if machine lacks Java | Default distribution does not bundle a JVM | Install a runtime, or use `jlink`/`jpackage`/container image |

## 17. A Useful Task Graph Verification Workflow

Practice commands:

```bash
./gradlew tasks --all
./gradlew classes --dry-run
./gradlew jar --dry-run
./gradlew distZip --dry-run
./gradlew assemble --dry-run
./gradlew check --dry-run
```

**`--dry-run` only plans execution without running tasks.** Use it to observe:

- `classes` typically requires `compileJava` and `processResources`.
- `jar` requires main outputs, so Gradle wires compile/resource tasks.
- `distZip` requires `jar`, `startScripts`, and runtime artifacts.
- `assemble` may require `distZip`/`distTar` via the Distribution plugin.
- `check` consists mainly of verification tasks and does not inherently build all distribution outputs.

After reading the graph, run the actual tasks before inspecting file contents:

```bash
./gradlew clean classes
./gradlew jar
./gradlew distZip
./gradlew installDist
```

Do not treat the existence of a stale file as proof that a task just ran; check console outcomes or use `clean` in a controlled sandbox.

## 18. Windows, Linux, and macOS: Equivalent Commands

| Task | Linux/macOS | Windows PowerShell |
| --- | --- | --- |
| Invoke Gradle Wrapper | `./gradlew jar` | `.\gradlew.bat jar` |
| Run installed app | `./build/install/archive-lab/bin/archive-lab` | `.\build\install\archive-lab\bin\archive-lab.bat` |
| Inspect JAR | `jar tf build/libs/archive-lab-1.0.0.jar` | `jar tf build\libs\archive-lab-1.0.0.jar` |
| Inspect ZIP | `unzip -l path.zip` | `Expand-Archive` to a temp directory, then `Get-ChildItem` |
| Inspect TAR | `tar -tf path.tar` | `tar -tf path.tar` (if `tar` is available) |
| Inspect TAR.GZ | `tar -tzf path.tar.gz` | `tar -tzf path.tar.gz` (if `tar` is available) |
| SHA-256 | `sha256sum path.zip` | `Get-FileHash path.zip -Algorithm SHA256` |

**Note:** macOS typically has `shasum -a 256` instead of `sha256sum`. These commands depend on the tools actually present in the shell; `jar` comes with an installed JDK, while `tar`/`unzip` may need to be installed in minimal environments.

### 18.1. Extracting a ZIP to Run in a New Directory

Linux/macOS:

```bash
mkdir -p build/unpacked
unzip build/distributions/archive-lab-1.0.0.zip -d build/unpacked
./build/unpacked/archive-lab-1.0.0/bin/archive-lab
```

If the ZIP extraction tool does not preserve the execute bit, the script may fail with permission denied; fix permissions per policy or run `sh ./build/unpacked/archive-lab-1.0.0/bin/archive-lab` for a smoke test. **Do not blindly alter permissions on untrusted files.**

Windows PowerShell:

```powershell
Expand-Archive build\distributions\archive-lab-1.0.0.zip -DestinationPath build\unpacked
.\build\unpacked\archive-lab-1.0.0\bin\archive-lab.bat
```

These commands only work after the ZIP has been created by `distZip`. With the custom `artifactZip`, there is no `bin/archive-lab` script, so the same launch command does not apply.

### 18.2. Running a TAR Distribution

Linux/macOS:

```bash
mkdir -p build/unpacked-tar
tar -xf build/distributions/archive-lab-1.0.0.tar -C build/unpacked-tar
./build/unpacked-tar/archive-lab-1.0.0/bin/archive-lab
```

The TAR format preserves more POSIX metadata than ZIP, though you should still verify executability, owner/group, and symlinks on the target OS/filesystem. Use a sandbox directory when extracting in CI, never extract directly into system directories.

## 19. Multi-Module Builds: Selecting the Right Scoped Artifact

Suppose:

```text
root/
├── settings.gradle.kts
├── core/build.gradle.kts
├── server/build.gradle.kts
└── cli/build.gradle.kts
```

If `:core` uses `java-library`, while `:server` and `:cli` use `application`:

- `:core:jar` creates a library JAR; it does not create a server ZIP.
- `:server:distZip` creates a distribution for the server, including runtime dependencies (possibly including the `:core` artifact).
- `:cli:distTar` creates a distribution for the separate CLI, with its own entry point and start scripts.
- `:server:assemble` can build both the JAR and distributions for `server`.
- Root `assemble` should not be used to guess per-module outputs if task wiring differs; use fully-qualified task paths.
- A `project(":core")` dependency lets Gradle wire tasks and variants instead of requiring manual copying of `core/build/libs/core.jar`.

Consumer example:

```kotlin
// server/build.gradle.kts
dependencies {
    implementation(project(":core"))
}
```

This is an **illustrative snippet**, not a standalone build script without plugins and settings. With the Application plugin in `:server`, the runtime classpath will include the appropriate artifact and dependencies of `:core` via Java variants.

When a release must bundle **multiple applications**, create a distribution with an explicit layout rather than zipping the entire root `build/`. Never build a release package using an unfiltered `from(".")`, as it can drag in keys, logs, caches, build reports, or local configs containing secrets.

## 20. Self-Check Questions

1. **How do `classes` and `jar` differ?** `classes` produces compiled/resource outputs, while `jar` packages main outputs into a Java archive.
2. **Is a JAR a ZIP?** A JAR uses a ZIP-compatible structure, plus Java/manifest rules; not every ZIP is a valid Java module/artifact.
3. **Does `java -jar` automatically resolve Maven dependencies?** No. The JVM does not query Maven Central or Gradle to download `implementation(...)`.
4. **Is having `Main-Class` enough for a JAR with a Commons Lang dependency to run?** No. The dependency must be on the runtime classpath or properly packaged.
5. **What does `run` from the Gradle Application plugin use?** A `JavaExec` task using main outputs and the runtime classpath.
6. **How do `distZip`/`distTar` differ from custom `Zip`/`Tar`?** An Application distribution has the plugin's layout, launch scripts, and runtime libs, whereas a custom archive contains only what its `CopySpec` declares.
7. **Why is `distTar` not `.tar.gz` by default?** TAR does not compress automatically; you must configure GZIP and the extension or use a custom `Tar` task.
8. **Does `installDist` create a ZIP?** No. It creates an assembled directory tree; `distZip` creates the ZIP file.
9. **Does `assemble` in an Application project create TAR/ZIP?** Usually yes, because the Distribution plugin wires its archive tasks into `assemble`.
10. **How do `check` and `build` differ?** `check` runs verification; `build` aggregates `assemble` and `check`.
11. **Does a custom `artifactZip` run automatically when `assemble` runs?** No, unless it is wired into the lifecycle dependency.
12. **Why is `from(tasks.named("jar"))` better than `from("build/libs/foo.jar")`?** A `TaskProvider` expresses producer output and dependency without hardcoding filenames/paths that can change.
13. **Is enabling reproducible file order enough for two machines to produce identical ZIP/JAR SHA-256 digests?** No; dependencies, toolchains, inputs, and generated contents must also be controlled.
14. **Does TAR always preserve execute permissions on the target machine?** Metadata can be stored, but extraction or the OS can alter it; smoke test on target.
15. **Can a sources JAR be used to run an application?** No, it contains sources rather than compiled classes.
16. **Do `maven-publish` and `distZip` have the same responsibility?** No; publishing creates repository module artifacts/metadata, while `distZip` creates an archive for users/ops.
17. **Is a fat JAR the default output of `jar`?** No. It requires dedicated packaging logic/tooling and duplicate/licensing handling.
18. **Does a zipped application need a JDK/JRE on the target machine?** The default Application distribution requires a compatible Java runtime; it does not bundle a JRE.

## 21. Pre-Delivery Build Checklist

- [ ] Identify the consumer: JVM developer, end user, CI, server ops, or Maven repository.
- [ ] Use `classes` for compiled outputs, `jar` for a Java artifact, and `distZip`/`distTar` for an application distribution.
- [ ] Ensure Java source/resource paths and `sourceSets.main.output` are properly managed by Gradle.
- [ ] Ensure the JAR contains required classes and resources; test classes are only added intentionally.
- [ ] If using `java -jar`, ensure the manifest `Main-Class` and runtime classpath/bundling are truly appropriate.
- [ ] If using an Application distribution, test `bin/` scripts and `lib/` JARs on a fresh machine.
- [ ] Ensure ZIP/TAR places config/docs/license files correctly without leaking secrets, keys, or logs.
- [ ] Ensure custom archive `from(...)` uses `TaskProvider`/`Provider` for generated outputs.
- [ ] Avoid creating duplicate entries or using ambiguous duplicate policies.
- [ ] Ensure TAR.GZ has both `Compression.GZIP` and the proper extension.
- [ ] Ensure archive filenames, versions, and classifiers are clear and destination paths do not overwrite each other.
- [ ] Verify execute permissions for Unix scripts and behavior on Windows when needed.
- [ ] Configure reproducible archive settings suitable for the Gradle version and pin toolchains/deps.
- [ ] Run `jar tf`/`unzip -l`/`tar -tf` to inspect the layout rather than relying on the filename.
- [ ] Test runtime **from the extracted/installed distribution**, not just `./gradlew run`.
- [ ] If publishing a library, ensure POM/Gradle Module Metadata are complete, not just the JAR file.
- [ ] Enforce SHA-256, provenance, and license policies for release binaries.
- [ ] Ensure CI runs the right tasks and archives reports/checksums before deploying.

## 22. Key Takeaways

- **`classes` = compile + resources**, not an archive.
- **`jar` = Java archive** containing main source-set outputs, not automatically including all runtime dependency JARs.
- **`Zip` and `Tar` are task types that build archives via `CopySpec`**; the format itself does not prove the contents are runnable.
- **`application` automatically applies Java + Distribution**, providing `run`, `startScripts`, `installDist`, `distZip`, and `distTar`.
- **An Application distribution** includes launch scripts and runtime libraries, unlike a custom ZIP/TAR holding only the app JAR.
- **`distTar` normally produces an uncompressed TAR**; for TAR.GZ, enable GZIP compression.
- **`assemble` can pull in dist archives**, `build` pulls `assemble` + `check`, and `check` does not need to package distributions.
- **Archive naming uses dedicated properties**: baseName/version/classifier/extension/destinationDirectory.
- **Gradle 9+ defaults to reproducible archive order, timestamps, and permissions**, though build reproducibility still requires stable inputs and toolchains.
- **Publishing** a library/module is a different task from creating a ZIP/TAR file to hand to an end user.

## Official Documentation

- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `processResources`, `classes`, `jar`, source sets, and task lifecycle.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `startScripts`, `installDist`, `distZip`/`distTar`, application distribution layout, and runtime dependencies.
- [Gradle — The Distribution Plugin](https://docs.gradle.org/current/userguide/distribution_plugin.html): `distZip`, `distTar`, `assembleDist`, `installDist`, `src/dist`, `assemble` wiring.
- [Gradle — Working with Files / Creating Archives](https://docs.gradle.org/current/userguide/working_with_files.html): `Jar`, `Zip`, `Tar`, `CopySpec`, archive names, duplicate files, reproducibility, and compression.
- [Gradle — AbstractArchiveTask API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.AbstractArchiveTask.html): archive properties, `reproducibleFileOrder`, and `preserveFileTimestamps`.
- [Gradle — Tar Task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.Tar.html): `Compression.GZIP` and TAR archive settings.
- [Gradle — Jar Task API](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html): `Jar` task/manifest behavior and ZIP format.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java library components, API/runtime variants, and source/Javadoc outputs.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publishing Maven module artifacts, POM/Gradle Module Metadata.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): Gradle Wrapper, reproducible archives, and security policies.
