# Creating Archives, Reading Archives, and Consuming Task-Generated Artifacts in Gradle

## 1. Learning Objectives

In Java projects, build workflows frequently need to package resources, compiled classes, configurations, or reports into **archives** (`.zip`, `.tar`, `.tar.gz`, `.jar`), read archive contents, and pass those outputs to distribution or verification steps. Gradle provides `Zip`, `Tar`, `Jar`, `Copy`, and `Sync` tasks along with `zipTree`, `tarTree`, and the Provider API to implement this workflow in a **declarative, lazy, and dependency-safe** way.

By the end of this lesson, you will be able to:

1. Choose the right task (`Zip`, `Tar`, `Jar`) for each format.
2. Control the archive's filename, output location, and internal structure via `archiveFileName`, `destinationDirectory`, `from`, `into`, `include`, `exclude`, and `rename`.
3. Distinguish **copying a whole archive** from **reading/unpacking entries inside an archive**.
4. Use `zipTree()` for ZIP/JAR and `tarTree()` for TAR/TAR.GZ.
5. Use `TaskProvider.flatMap { it.archiveFile }` so another task consumes a generated artifact while preserving producer dependency metadata.
6. Know when to add `dependsOn` when converting an archive into a `FileTree`.
7. Use the Java plugin's registered `Jar` task rather than guessing paths under `build/libs`.
8. Verify results using the Gradle Wrapper, Java/JDK tools, or `--dry-run`.
9. Avoid duplicate entries, empty archives, missing inputs, stale artifacts, `Sync` data loss, malicious archives, and reproducibility differences across Gradle versions.

This lesson belongs to **Files and Resources** in Build Tool Gradle. The main examples use Gradle Kotlin DSL (`build.gradle.kts`) and the Gradle Wrapper. Complete standalone scripts vs. incremental snippets are clearly noted.

## 2. Archives, Artifacts, and the Task Graph

An **archive** is a single file holding named entries and internal paths; for example:

~~~text
sample-bundle.zip
└── app/
    ├── README.txt
    └── config/
        └── app.properties
~~~

An **artifact** is a build-produced output, which may be an archive or a `.txt` report, JSON metadata, or another file. When Gradle speaks of "an artifact produced by another task", what matters is not only where the file sits, but **which task produces it**.

A simple workflow:

~~~text
payload/  ------> bundle (Zip)
                     |
                     | archiveFile: Provider<RegularFile>
                     |
              +------+----------------+
              |                       |
              v                       v
        deliverBundle             unpackBundle
         (Copy ZIP file)          (zipTree + Copy)
              |                       |
              v                       v
    delivery/bundle.zip       unpacked/app/*.txt
~~~

`deliverBundle` needs the ZIP file itself. `unpackBundle` needs the entries **inside** the ZIP. They use different source APIs:

~~~kotlin
// Copy the ZIP file intact:
from(bundle.flatMap { it.archiveFile })

// Read entries inside the ZIP:
from(zipTree(bundle.flatMap { it.archiveFile }))
~~~

When one task consumes another task's output, Gradle must place the producer before the consumer in the task graph. Wiring via the `archiveFile` Provider can carry producer metadata; raw string paths typically do not.

## 3. Archive Types and Corresponding Tasks

| Archive | Task | When to use |
| --- | --- | --- |
| `.zip` | `Zip` | General file/directory distribution packaging |
| `.tar` | `Tar` | Storing file structures in TAR format |
| `.tar.gz`, `.tgz` | `Tar` with `Compression.GZIP` | Gzip-compressed TAR |
| `.jar` | `Jar` | Holding Java `.class` files, resources, and a manifest |
| `.war`/`.ear` | `War`/`Ear` with matching plugins | Packaging Java applications in supported environments |

**JAR uses the ZIP format**, so Gradle reads it with `zipTree()`. Do not look for `jarTree()`.

`Zip`, `Tar`, and `Jar` all operate on **`CopySpec`**: taking sources via `from`, filtering, renaming, placing at internal paths, and writing the archive. Unlike `Copy`, an archive task writes **a single output file** rather than copying entries directly into a directory.

### 3.1. Important Properties

| Property | Type | Effect |
| --- | --- | --- |
| `archiveFileName` | `Property<String>` | Archive filename, e.g. `sample-bundle.zip` |
| `destinationDirectory` | `DirectoryProperty` | Directory holding the output archive |
| `archiveFile` | `Provider<RegularFile>` | Computed archive file from name and destination directory; **read-only** |
| `archiveBaseName` | `Property<String>` | Base name when using naming conventions |
| `archiveAppendix` | `Property<String>` | Additional label between base name and version |
| `archiveVersion` | `Property<String>` | Version segment |
| `archiveClassifier` | `Property<String>` | Classifier segment such as `docs`, `sources`, `all` |
| `archiveExtension` | `Property<String>` | File extension, depending on format/compression |

Naming pattern:

~~~text
[baseName][-appendix][-version][-classifier].[extension]
~~~

Direct configuration example:

~~~kotlin
tasks.register<Zip>("bundle") {
    archiveFileName.set("sample-bundle.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )
    from("payload")
}
~~~

Creates the archive at `build/archives/sample-bundle.zip`.

Never write `archiveFile.set(...)`: `archiveFile` is a computed output Provider, not a property for setting the output path. To change the output file, configure `archiveFileName`, `destinationDirectory`, or the relevant naming segments.

## 4. Complete Hands-On Lab: Creating a ZIP, Delivering It, and Unpacking It

This is the main hands-on lab, runnable without external libraries outside Gradle. Assume the project has a Gradle Wrapper using Gradle 8.x or 9.x.

### 4.1. Prepare the Directory Tree

~~~text
archive-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── payload/
│   ├── README.txt
│   └── config/
│       └── app.properties
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

**`payload/README.txt`**

~~~text
Welcome to archive demo
~~~

**`payload/config/app.properties`**

~~~properties
app.name=archive-demo
~~~

**`settings.gradle.kts`**

~~~kotlin
rootProject.name = "archive-demo"
~~~

If a fresh project has no Wrapper yet, generate the Wrapper files using Gradle per your project workflow; `./gradlew` commands only work when those files exist.

### 4.2. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.file.DuplicatesStrategy
import org.gradle.api.tasks.Copy
import org.gradle.api.tasks.bundling.Zip

plugins {
    base
}

// Producer: packages contents of the payload directory.
val bundle = tasks.register<Zip>("bundle") {
    archiveFileName.set("sample-bundle.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )

    from(layout.projectDirectory.dir("payload")) {
        into("app")
    }

    // Explicit settings for consistency across Gradle 8/9.
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

// Consumer 1: copies the INTACT ZIP FILE.
// The archiveFile Provider retains producer metadata.
tasks.register<Copy>("deliverBundle") {
    from(bundle.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("delivery"))
}

// Consumer 2: unpacks ENTRIES INSIDE THE ZIP.
// Use explicit dependsOn when going through zipTree.
tasks.register<Copy>("unpackBundle") {
    dependsOn(bundle)
    from(zipTree(bundle.flatMap { it.archiveFile }))
    into(layout.buildDirectory.dir("unpacked"))
}
~~~

Points to understand:

- `plugins { base }` adds standard conventions and tasks such as `clean`.
- `tasks.register<Zip>` returns a `TaskProvider<Zip>`; it does not execute `Zip` at registration time.
- `from(payload) { into("app") }` places **the contents of `payload`** under an `app/` prefix inside the ZIP rather than packaging `payload/` itself as the top-level entry.
- The actual ZIP file is referenced via `bundle.flatMap { it.archiveFile }`.
- `deliverBundle` consumes the output Provider directly via `Copy.from(...)`; Gradle has enough metadata to infer the dependency.
- `zipTree(...)` converts the ZIP into a `FileTree`; `unpackBundle` adds `dependsOn(bundle)` to ensure the producer runs before unpacking, even if archive-to-tree conversion does not preserve full task dependency metadata.
- Reproducibility flags are set explicitly because Gradle 9 defaults to reproducible archives while Gradle 8 does not necessarily share the same defaults.
- `DuplicatesStrategy.FAIL` catches cases where two source files map to the same entry path inside the archive.

### 4.3. Running on Linux/macOS or Windows

Linux/macOS:

~~~bash
./gradlew clean deliverBundle unpackBundle
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean deliverBundle unpackBundle
~~~

Output structure to verify:

~~~text
build/
├── archives/
│   └── sample-bundle.zip
├── delivery/
│   └── sample-bundle.zip
└── unpacked/
    └── app/
        ├── README.txt
        └── config/
            └── app.properties
~~~

**Exact content** of `build/unpacked/app/README.txt`:

~~~text
Welcome to archive demo
~~~

**Exact content** of `build/unpacked/app/config/app.properties`:

~~~properties
app.name=archive-demo
~~~

Read the resulting files in the terminal:

~~~bash
cat build/unpacked/app/README.txt
cat build/unpacked/app/config/app.properties
~~~

PowerShell:

~~~powershell
Get-Content .\build\unpacked\app\README.txt
Get-Content .\build\unpacked\app\config\app.properties
~~~

Do not hard-match entire Gradle console logs, as task counts, cache messages, timings, and formatting vary by Gradle version. **The output files and their contents** are what this lab verifies.

### 4.4. Inspecting the Task Graph Without Running Actions

~~~bash
./gradlew deliverBundle --dry-run --console=plain
~~~

Typical partial output:

~~~text
:bundle SKIPPED
:deliverBundle SKIPPED
~~~

`bundle` appears **before** `deliverBundle` even though the command did not request `bundle` directly. That is the inferred dependency from the output Provider.

Similarly:

~~~bash
./gradlew unpackBundle --dry-run --console=plain
~~~

Expected output includes:

~~~text
:bundle SKIPPED
:unpackBundle SKIPPED
~~~

In the unpacking workflow, `dependsOn(bundle)` makes the task dependency explicit. With `--dry-run`, tasks are simulated and no files are created; `SKIPPED` in dry-run output is not an error.

### 4.5. Running Consumers Independently on a Clean Workspace

~~~bash
./gradlew clean deliverBundle
~~~

The `bundle` task is scheduled before `deliverBundle` copies the ZIP; you do not need to run two separate shell commands.

~~~bash
./gradlew clean unpackBundle
~~~

`bundle` is also scheduled before `unpackBundle`, because the consumer declares an explicit dependency. Both patterns let Gradle manage ordering via the task graph instead of invoking one task from another task's action.

## 5. Why Should `archiveFile` Be Passed as a Provider?

This is the most important principle when **consuming an artifact produced by another task**.

### 5.1. Good Pattern: Output Provider Tied to the Producer

~~~kotlin
val archiveProducer = tasks.register<Zip>("archiveProducer") {
    archiveFileName.set("product.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )
    from("payload")
}

tasks.register<Copy>("shipProduct") {
    from(archiveProducer.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("shipped"))
}
~~~

Here:

1. `archiveProducer` is a **`TaskProvider`**, not a file.
2. `archiveProducer.flatMap { it.archiveFile }` extracts a `Provider<RegularFile>` from the task's output.
3. `Copy.from(...)` receives a Provider holding both the file and metadata of the task that builds it.
4. Running `shipProduct` alone lets Gradle automatically add `archiveProducer` to the graph.
5. Changing `archiveFileName` or `destinationDirectory` on the producer requires zero edits to the consumer.

This is an **additional task example**, assuming `payload` and appropriate Gradle APIs are present; do not register it alongside another task of the same name.

### 5.2. Error-Prone Pattern: Hardcoding the Same Path

~~~kotlin
tasks.register<Copy>("shipBad") {
    from(layout.buildDirectory.file("archives/product.zip"))
    into(layout.buildDirectory.dir("shipped"))
}
~~~

This is only a **Provider of a file location**, unaware that `archiveProducer` builds it. Running `shipBad` alone before the ZIP exists means Gradle **cannot infer the dependency** from that path. `Copy` may copy nothing, or another task in the build may fail validation if the file is declared required.

A string `"build/archives/product.zip"` carries no metadata saying "built by task X".

### 5.3. Do Not Call `.get()` Too Early

~~~kotlin
// Anti-pattern during the configuration phase:
val rawFile = archiveProducer.get().archiveFile.get().asFile

tasks.register<Copy>("shipRawFile") {
    from(rawFile)
    into(layout.buildDirectory.dir("shipped"))
}
~~~

Calling `.get()` during configuration forces the task to realize eagerly, defeating configuration avoidance. A `java.io.File` also loses the producer link carried by the Provider chain. The right way to consume the output is:

~~~kotlin
from(archiveProducer.flatMap { it.archiveFile })
~~~

This single line is a **configuration snippet** placed inside `Copy` or `Zip`; it is not a standalone build script.

### 5.4. `from(taskProvider)` Is Also an Option

`CopySpec.from(...)` supports paths, `File`, `FileCollection`, `FileTree`, `Provider`, and tasks/`TaskProvider`. When using:

~~~kotlin
tasks.register<Copy>("shipAllTaskOutputs") {
    from(archiveProducer)
    into(layout.buildDirectory.dir("all-outputs"))
}
~~~

Gradle uses the output files published by the task and preserves the task dependency. However, when a producer has **multiple outputs** or the consumer needs one specific archive, `from(archiveProducer.flatMap { it.archiveFile })` is clearer.

**Never mix `from(taskProvider)` with manually invoking task actions.** Let Gradle build the graph and run the necessary tasks.

## 6. Copying an Archive vs. Unpacking an Archive

To **copy a ZIP intact** to a directory, use:

~~~kotlin
from(bundle.flatMap { it.archiveFile })
~~~

To **read entries inside a ZIP**, use:

~~~kotlin
from(zipTree(bundle.flatMap { it.archiveFile }))
~~~

In the second form, because the archive passes through a `FileTree` conversion function, **adding `dependsOn(bundle)` is safe and explicit** when the producer must be scheduled before the ZIP is opened.

### 6.1. `zipTree` Returns a `FileTree`

`zipTree(pathOrProvider)` creates a `FileTree` representing the contents inside a ZIP. A `FileTree` is a named, relative-path structure of files, not a single `.zip` file. It is evaluated lazily when a consumer needs its contents.

Example for an existing external archive:

~~~kotlin
tasks.register<Copy>("unpackThirdParty") {
    from(zipTree("third-party/assets.zip"))
    into(layout.buildDirectory.dir("third-party-assets"))
}
~~~

**Precondition:** `third-party/assets.zip` must exist and be a valid ZIP. This is an extra task snippet; if an external archive is missing, there is no producer task to pull into the graph automatically.

### 6.2. There Is No `jarTree`

JAR, WAR, and EAR files use the ZIP container, so you can write:

~~~kotlin
tasks.register<Copy>("unpackManifest") {
    from(zipTree("libs/example.jar")) {
        include("META-INF/MANIFEST.MF")
    }
    into(layout.buildDirectory.dir("jar-inspection"))
}
~~~

This example reads an **existing** JAR file at `libs/example.jar`. It extracts only the manifest if that entry exists. There is no separate `jarTree()` API needed here.

### 6.3. Using `tarTree` for TAR

Similarly:

~~~kotlin
tasks.register<Copy>("unpackThirdPartyTar") {
    from(tarTree("third-party/assets.tar"))
    into(layout.buildDirectory.dir("third-party-tar"))
}
~~~

For gzip-compressed TAR files with non-standard extensions, you can specify compression explicitly:

~~~kotlin
val content = tarTree(resources.gzip("third-party/data.bin"))
~~~

This is a **code snippet** producing a `FileTree`, valid only if `data.bin` actually contains a gzip-compressed TAR. `tarTree` can automatically detect compression from `.tar.gz` or `.tgz` extensions when named accordingly.

## 7. Filtering and Structuring Entries with `CopySpec`

An archive does not have to mirror the source tree as-is. Gradle lets you organize entries with `CopySpec`.

### 7.1. Adding a Directory Prefix with `into`

~~~kotlin
tasks.register<Zip>("nestedBundle") {
    archiveFileName.set("nested.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )
    from("payload") {
        into("distribution")
    }
}
~~~

Entries go into `distribution/README.txt` and `distribution/config/app.properties`. Source files on disk are neither renamed nor moved.

### 7.2. Selecting a Subset of Files with `include`/`exclude`

~~~kotlin
tasks.register<Zip>("configOnly") {
    archiveFileName.set("config-only.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )

    from("payload") {
        include("config/app.properties")
        into("config-data")
    }
}
~~~

This packages only `app.properties`. `include`/`exclude` use Ant/Gradle pattern rules; do not confuse them with file-creation operations. If patterns match nothing in the source, the archive may be empty or lack expected entries.

### 7.3. Renaming Entries

~~~kotlin
tasks.register<Zip>("renamedBundle") {
    archiveFileName.set("renamed.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )

    from("payload") {
        rename("README.txt", "INTRO.txt")
        into("app")
    }
}
~~~

When packaged, the `README.txt` entry becomes `app/INTRO.txt`, while **the original `payload/README.txt` stays unchanged**.

### 7.4. When Multiple Sources Produce the Same Entry Name

Suppose both `srcA/config.properties` and `srcB/config.properties` are placed at the archive root. Both produce `config.properties`, resulting in a **duplicate entry**.

You can set:

~~~kotlin
duplicatesStrategy = DuplicatesStrategy.FAIL
~~~

to catch this rather than accepting ambiguous output. Besides `FAIL`, Gradle supports `EXCLUDE`, `INCLUDE`, `WARN`, and `INHERIT`; choose according to real requirements rather than masking bugs by default. If both files are needed, place them under separate prefixes using `into("srcA")` and `into("srcB")`.

### 7.5. Distinguishing `into` on Archive Tasks vs. `Copy` Tasks

In `Zip`, `into("app")` inside a child `CopySpec` changes the **entry path inside the archive**. In `Copy`, `into(layout.buildDirectory.dir("unpacked"))` at the task level specifies the **destination directory on disk**.

Do not use `into(layout.buildDirectory.dir("archives"))` at the `Zip` task level expecting to choose where the ZIP file is saved. A `Zip`'s output folder is set by `destinationDirectory`.

## 8. Creating TAR and TAR.GZ Archives

A TAR stores entries in TAR format; TAR **is not compressed by default**. To produce a gzip-compressed TAR, configure the `compression` property.

Example in a project with a `payload` directory:

~~~kotlin
import org.gradle.api.tasks.bundling.Compression
import org.gradle.api.tasks.bundling.Tar

tasks.register<Tar>("bundleTarGz") {
    compression = Compression.GZIP
    archiveFileName.set("sample-bundle.tar.gz")
    destinationDirectory.set(
        layout.buildDirectory.dir("archives")
    )

    from("payload") {
        into("app")
    }

    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
~~~

This is an **extra snippet** for section 4's `build.gradle.kts`. Place both `import` lines at the top of the file alongside existing imports. Command:

~~~bash
./gradlew bundleTarGz
~~~

Result:

~~~text
build/archives/sample-bundle.tar.gz
~~~

**Simply naming a file `.tar.gz` does not perform gzip compression.** Ensure `compression = Compression.GZIP` is actually set.

### 8.1. Unpacking a TAR Created by Another Task

To reuse a `Tar` task, capture its `TaskProvider`:

~~~kotlin
val tarProducer = tasks.register<Tar>("tarProducer") {
    compression = Compression.GZIP
    archiveFileName.set("package.tar.gz")
    destinationDirectory.set(layout.buildDirectory.dir("archives"))
    from("payload")
}

tasks.register<Copy>("unpackTarProducer") {
    dependsOn(tarProducer)
    from(tarTree(tarProducer.flatMap { it.archiveFile }))
    into(layout.buildDirectory.dir("tar-unpacked"))
}
~~~

This is a **separate pair of tasks**, avoiding name collisions with `bundleTarGz`. It requires importing `Tar`, `Compression`, and `Copy`. `dependsOn(tarProducer)` guarantees the TAR.GZ is created before unpacking.

### 8.2. Do Not Mix Up `zipTree` and `tarTree`

- `.zip` and `.jar`: use `zipTree`.
- `.tar`: use `tarTree`.
- `.tar.gz`, `.tgz`: use `tarTree`; Gradle infers compression from standard extensions or `resources.gzip`.
- Never read `.tar.gz` with `zipTree` just because both "are compressed files".

If a third party misnames an extension, verify the actual format rather than trusting the filename alone.

## 9. Building a JAR with the Java Plugin and Consuming That Artifact Elsewhere

In a Java project, the `java` plugin automatically registers the `jar` task. It knows the compiled class/resource outputs; usually you should configure **this existing task** instead of manually zipping `.class` files from hardcoded paths.

### 9.1. Small Runnable Java Project

Create a separate directory:

~~~text
jar-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/example/Main.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

**`settings.gradle.kts`**

~~~kotlin
rootProject.name = "jar-demo"
~~~

**`src/main/java/example/Main.java`**

~~~java
package example;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Hello from JAR");
    }
}
~~~

**`build.gradle.kts`**

~~~kotlin
import org.gradle.api.tasks.Copy
import org.gradle.jvm.tasks.Jar

plugins {
    java
}

// The Java plugin's jar task is already registered in the project.
val applicationJar = tasks.named<Jar>("jar") {
    archiveFileName.set("hello.jar")
    manifest {
        attributes("Main-Class" to "example.Main")
    }
}

// Consumer: copies the JAR file without hardcoding build/libs.
tasks.register<Copy>("stageJar") {
    from(applicationJar.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("staged"))
}
~~~

With a valid JDK and Wrapper, run:

~~~bash
./gradlew stageJar
java -jar build/libs/hello.jar
~~~

In PowerShell:

~~~powershell
.\gradlew.bat stageJar
java -jar .\build\libs\hello.jar
~~~

Stdout of the **Java program**:

~~~text
Hello from JAR
~~~

Gradle creates:

~~~text
build/libs/hello.jar
build/staged/hello.jar
~~~

`stageJar` automatically pulls in `jar` and the compile/resource tasks `jar` depends on; you do not need to run two separate Gradle commands.

Because this Java app uses only the standard library, running `java -jar` needs no external runtime dependencies. In real applications, **a JAR usually does not bundle all dependency libraries**; configure an appropriate classpath/distribution or use an executable/fat JAR plugin.

### 9.2. Extracting One Entry from a JAR

Add to `jar-demo`'s `build.gradle.kts`:

~~~kotlin
tasks.register<Copy>("extractJavaClass") {
    dependsOn(applicationJar)
    from(zipTree(applicationJar.flatMap { it.archiveFile })) {
        include("example/Main.class")
    }
    into(layout.buildDirectory.dir("extracted-classes"))
}
~~~

Command:

~~~bash
./gradlew extractJavaClass
~~~

`build/extracted-classes/example/Main.class` is the bytecode extracted from the JAR. Since a JAR is a ZIP, `zipTree` reads this entry. The task declares `dependsOn` so the JAR is built before opening the archive.

### 9.3. Packaging a JAR into a ZIP Distribution

~~~kotlin
import org.gradle.api.tasks.bundling.Zip

tasks.register<Zip>("packageApplication") {
    archiveFileName.set("application.zip")
    destinationDirectory.set(
        layout.buildDirectory.dir("distributions")
    )
    from(applicationJar.flatMap { it.archiveFile }) {
        into("lib")
    }
}
~~~

This adds onto `jar-demo` and requires importing `Zip` at the top of the file. The ZIP contains the entry `lib/hello.jar`. Because `from(...)` accepts `jar`'s output Provider, Gradle infers the dependency. `zipTree` is not used here because the goal is to **keep the JAR file intact inside the ZIP**.

**Note:** merging multiple JARs by unpacking them into a single JAR can create duplicate entries, corrupt manifests, or drop service metadata. That is the *uber/fat JAR* problem; use a dedicated tool/plugin like Shadow when required.

## 10. Reading a ZIP with Java 17 (Complementing `zipTree`)

In Gradle build logic, `zipTree` is the standard way to read archives. If you need a standalone Java program to inspect a ZIP, the JDK provides `java.util.zip.ZipFile`.

Use the ZIP from section 4's `archive-demo`. Create **InspectZip.java** at the root:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class InspectZip {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Require one ZIP path");
        }

        try (ZipFile zip = new ZipFile(args[0])) {
            Collections.list(zip.entries()).stream()
                .filter(entry -> !entry.isDirectory())
                .map(ZipEntry::getName)
                .sorted()
                .forEach(name -> System.out.println("ENTRY " + name));

            ZipEntry readme = zip.getEntry("app/README.txt");
            if (readme == null) {
                throw new IllegalStateException("README not found");
            }

            try (var input = zip.getInputStream(readme)) {
                String text = new String(
                    input.readAllBytes(), StandardCharsets.UTF_8
                ).trim();
                System.out.println("README=" + text);
            }
        }
    }
}
~~~

Run on Linux/macOS:

~~~bash
./gradlew bundle
javac InspectZip.java
java InspectZip build/archives/sample-bundle.zip
~~~

On PowerShell:

~~~powershell
.\gradlew.bat bundle
javac InspectZip.java
java InspectZip .\build\archives\sample-bundle.zip
~~~

Exact stdout for the example's two source files:

~~~text
ENTRY app/README.txt
ENTRY app/config/app.properties
README=Welcome to archive demo
~~~

Here `.sorted()` ensures the order of the two `ENTRY` lines does not depend on entry storage order inside the ZIP. `try (ZipFile ...)` guarantees the file is closed, and `readAllBytes()` is suitable only when input files are small and trusted. When reading archives from the Internet, check sizes before reading whole entries into RAM.

This Java snippet **does not extract** to the filesystem; it lists entries and reads one entry directly. Its purpose is to contrast "reading an archive" with "copying an archive to a directory".

## 11. When Is `dependsOn` Needed vs. When Is the Dependency Inferred?

| Relationship | Example | Adds producer to task graph? |
| --- | --- | --- |
| Output Provider → `Copy` input | `from(bundle.flatMap { it.archiveFile })` | Yes, when the Provider carries task producer metadata |
| Explicit dependency | `dependsOn(bundle)` | Yes |
| Strong ordering | `mustRunAfter(bundle)` | No |
| Soft ordering | `shouldRunAfter(bundle)` | Neither guarantees ordering nor adds the producer |
| `zipTree` producing a `FileTree` | `from(zipTree(...))` | Do not assume it always retains full producer metadata; add explicit dependency when producer is required |

### 11.1. If You Only Have a File Path

A `String` like `"build/archives/sample-bundle.zip"` only represents a location. Gradle does not know `bundle` builds this file. Passing a raw path directly to `from` does not pull `bundle` into the graph. This causes builds that happen to pass locally due to stale artifacts yet fail on clean CI.

### 11.2. Why Not `mustRunAfter`?

~~~kotlin
tasks.named("unpackBundle") {
    mustRunAfter("bundle")
}
~~~

This **only** enforces ordering when both tasks are already scheduled. Running `unpackBundle` alone with `mustRunAfter` does not add `bundle`. A consumer needing a producer's output must declare a data dependency or explicit `dependsOn`.

### 11.3. Be Careful with Standalone Providers

A Provider created via `providers.provider { ... }` evaluates lazily, yet carries no task producer metadata. Do not wrap `bundle.get().archiveFile.get().asFile` in an arbitrary Provider just to defer path calculation; that strips inferred dependencies. Derive the Provider directly from the `TaskProvider` using `flatMap`.

### 11.4. When a Producer Has Multiple Outputs

`from(taskProvider)` pulls all outputs published by the task. However, if the consumer needs **a single archive file**, `from(taskProvider.flatMap { it.archiveFile })` is more explicit and avoids accidentally copying extra outputs.

## 12. Archive Reproducibility and Gradle Versions

Two ZIP files with identical contents can have different hashes if:

- Entry ordering differs.
- Entry timestamps differ.
- File/directory permissions differ.
- Inputs actually differ at the byte level (encoding, generated timestamps, compiler JDK, nondeterministic data).

Gradle 9.0 and newer build **reproducible** archives by default for `AbstractArchiveTask`s (`Zip`, `Tar`, `Jar`, etc.): entry ordering is normalized, timestamps are fixed, and default file/directory permissions are stable. For Gradle 8.x and earlier, do not assume the same defaults.

When explicit behavior is desired on supported versions, configure:

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
~~~

Place the import at the top of `build.gradle.kts`. These two properties stabilize archive metadata, yet **they do not automatically make inputs deterministic**. If your build embeds the current timestamp into a README, two archives will still differ.

### 12.1. File and Script Permissions

Gradle 9 uses stable default permissions for files (`0644`) and directories (`0755`) inside archives. If packaging a shell script that needs the execute bit, configure permissions explicitly for that entry. Avoid turning filesystem permissions back on globally if byte-for-byte reproducibility is the goal, since input permissions can vary across machines.

### 12.2. Hashing Artifacts

To check if two archives are byte-identical, use an OS or JDK SHA-256 tool. Differing hashes do not always come from Gradle: different JDK patch releases, build logic, or resources can also alter files. When investigating, check **input fingerprints, archive configuration, and toolchains**.

## 13. `Copy` vs. `Sync` When Unpacking

`Copy` only copies/updates files from sources and normally **does not delete stale destination files** no longer in the archive. `Sync` can delete contents in the destination directory to match the sources.

Sync pattern when the destination directory is **owned exclusively by this task**:

~~~kotlin
import org.gradle.api.tasks.Sync

tasks.register<Sync>("syncUnpackedBundle") {
    dependsOn(bundle)
    from(zipTree(bundle.flatMap { it.archiveFile }))
    into(layout.buildDirectory.dir("synced-bundle"))
}
~~~

This is an extra task snippet for section 4's `archive-demo`, requiring the import at the top of the file. Use `Sync` only into a dedicated build directory. Setting `into(".")` or a shared directory can wipe files outside the source—**never do that**.

### 13.1. `UP-TO-DATE`, `FROM-CACHE`, and `SKIPPED`

Gradle may skip executing a task action even though the task is in the graph:

- `UP-TO-DATE`: inputs/outputs are unchanged per Gradle's checks.
- `FROM-CACHE`: outputs restored from the build cache if supported by task/config.
- `NO-SOURCE`: task has no eligible source inputs where applicable.
- `SKIPPED`: skipped due to conditions or `--dry-run` simulation.

Therefore, "not seeing logs from the producer" does not prove the producer was absent from the graph. Check task statuses and output files.

### 13.2. Non-Existent Source Files

`Copy.from("wrong-path")` may copy nothing when the path does not exist; the task succeeding without error does not prove the archive is valid. For critical artifacts, verify sources exist and inspect essential entries after building the archive rather than relying only on `BUILD SUCCESSFUL`.

## 14. Security When Handling Archives

Archives from external sources carry more than data; they can contain abnormal entry paths, symbolic links, huge files, or massive entry counts.

**Risks to consider:**

1. **Path traversal / Zip Slip:** entry names intentionally escaping the destination directory. Do not assume every unpacking tool validates all cases; verify archive sources and validate paths.
2. **Zip bomb:** small compressed archives that expand to huge sizes, exhausting RAM, CPU, or disk.
3. **File overwriting:** duplicate entry paths overwriting existing data or yielding unpredictable results.
4. **Symlinks/permissions:** entries containing links or sensitive permissions affecting the host environment, especially across different extraction tools.
5. **Misconfigured `Sync` destination:** a sync task wiping user files in a shared folder.

To reduce risk: use trusted artifact sources; extract into a dedicated directory under `build/` (never the project root or home directory); validate entry names, sizes, and file counts when handling untrusted inputs; set clear duplicate policies; and never execute newly unpacked contents without verification.

Gradle's `zipTree`/`tarTree` are convenient file APIs, **not security scanners**. High-assurance security workflows may require dedicated format/archive inspection tools.

## 15. Sharing Artifacts in Multi-Project Builds and Publishing

In multi-module projects, artifacts are shared in two ways:

- **Within the build:** another module's task uses an output `Provider`/`TaskProvider` where APIs and configuration boundaries allow.
- **Via dependency/variant artifacts:** a consumer module declares a project dependency; Gradle resolves a variant/artifact exposed by the producer.

For example, when `:core` applies the Java Library plugin and `:app` uses Java:

~~~kotlin
dependencies {
    implementation(project(":core"))
}
~~~

This snippet belongs in `:app/build.gradle.kts` with a plugin providing the `implementation` configuration. Gradle selects the appropriate variant/classes artifact and wires task dependencies. Never hardcode `../core/build/libs/core.jar`.

For custom ZIP artifacts across modules, consider **consumable configurations/outgoing variants** when exposing a public cross-project interface. A standalone `Zip` task does not automatically publish an artifact or expose a consumable dependency.

**Distinguish three layers:**

~~~text
Task output         : archiveFile Provider
Dependency/variant  : cross-project consumption metadata
Publication         : publishing artifacts to a repository
~~~

Creating a `Zip` does not upload an artifact to a Maven repository. If you only need to pass a ZIP to another task in the same project, an output Provider is enough; no publication setup is needed.

## 16. Common Errors and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Consumer copies one ZIP file instead of unpacking | Used `from(archiveFileProvider)` | Use `from(zipTree(...))` |
| Consumer unpacks into files when you wanted the ZIP | Used `zipTree` instead of intact archive | Use `from(producer.flatMap { it.archiveFile })` |
| Consumer fails to trigger producer on clean CI | Used raw path with no dependency | Keep output Provider or `dependsOn` |
| Stale ZIP keeps getting delivered | Consumer hardcoded name/path | Use the producer's `archiveFile` |
| `zipTree` opens a missing file | Producer not scheduled or wrong path | Add `dependsOn` and check outputs |
| Archive entries sit at wrong paths | Wrong child `into` or unwanted prefix | Check `from`/`into` and list entries |
| Empty archive | Wrong source or `include`/`exclude` dropped all files | Check sources and task graph |
| Duplicate entry error | Multiple sources produce the same relative path | Separate prefixes or set `duplicatesStrategy` |
| `.tar.gz` is not gzipped | Renamed file but forgot `Compression.GZIP` | Set actual compression |
| Task in graph didn't run its action | `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED` | Inspect task state/logs and outputs |
| ZIP hash differs on CI | Entry order/timestamps/permissions/toolchain changed | Enable reproducible settings and deterministic inputs |
| `java -jar` complains missing `Main-Class` | Manifest not configured | Set `Main-Class` in the `jar` task |
| `java -jar` fails with missing runtime classes | JAR omits dependency libraries | Use an appropriate distribution/runtime classpath |
| `Sync` deletes files outside archive | `Sync` performed its intended sync behavior | Use a dedicated output directory |
| Reading a JAR with `tarTree` fails | Wrong format | JAR uses `zipTree` |
| Custom archive assumed to be published | No publication/variant configured | Configure publishing/outgoing artifacts separately |

## 17. Checking and Debugging with the Gradle Wrapper

Common commands:

~~~bash
./gradlew bundle --dry-run --console=plain
./gradlew deliverBundle --dry-run --console=plain
./gradlew unpackBundle --info --console=plain
./gradlew tasks --all --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat bundle --dry-run --console=plain
.\gradlew.bat deliverBundle --dry-run --console=plain
.\gradlew.bat unpackBundle --info --console=plain
~~~

`--dry-run` only simulates task actions; if build logic performs side effects during configuration, dry-run will not block all of them. `--info` explains why tasks ran, were skipped, or were up-to-date, though logs can be verbose.

With the JDK tool:

~~~bash
jar tf build/archives/sample-bundle.zip
~~~

JDK `jar` lists ZIP/JAR entries; output depends on entry order and whether directory entries exist. Do not treat literal listing text as the sole criterion; verify the required entries are present.

### 17.1. Diagnostic Checklist

1. Do source files actually exist at `from(...)`?
2. Did the archive producer set `archiveFileName` and `destinationDirectory` properly?
3. Do entry paths inside the ZIP match `into`/`include`/`exclude`?
4. Does the consumer want the intact archive or its internal entries?
5. Does the consumer use an output Provider, or just a `String`/`File` path?
6. If `zipTree`/`tarTree` reads a generated archive, is the producer guaranteed to be in the task graph?
7. Are there any duplicate entry issues?
8. Was the output `UP-TO-DATE` rather than the task failing to run?
9. If archive hashes differ, which timestamps/order/permissions or input files changed?
10. If using `Sync`, is the destination directory truly owned by that task?

## 18. Practice Exercises and Answers

**Q1:** Task `bundle` produces a ZIP, and task `release` must copy the intact ZIP. How should `from(...)` be written?

**Answer:**

~~~kotlin
tasks.register<Copy>("release") {
    from(bundle.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("release"))
}
~~~

This assumes `bundle` is the `TaskProvider<Zip>` from section 4.

**Q2:** How do you unpack the ZIP produced by `bundle` into `build/extract`?

**Answer:**

~~~kotlin
tasks.register<Copy>("extract") {
    dependsOn(bundle)
    from(zipTree(bundle.flatMap { it.archiveFile }))
    into(layout.buildDirectory.dir("extract"))
}
~~~

**Q3:** Why is `mustRunAfter(bundle)` insufficient?

**Answer:** Because `mustRunAfter` only orders tasks when both are already in the graph; it does not schedule the producer when only the consumer is requested. Use inferred dependencies or `dependsOn`.

**Q4:** Given the `jar` task created by the Java plugin, how do you obtain its output file regardless of version or classifier changes?

**Answer:** Use `tasks.named<Jar>("jar").flatMap { it.archiveFile }` instead of hardcoding `build/libs/...`.

**Q5:** When reading a JAR, do you use `zipTree` or `tarTree`?

**Answer:** `zipTree`, because a JAR is a ZIP archive.

**Q6:** A `Tar` task sets `archiveFileName` to `data.tar.gz` without `Compression.GZIP`. Is it guaranteed to be a gzipped TAR?

**Answer:** No. You must configure compression explicitly, not just set the filename extension.

**Q7:** Output archives have identical contents yet different hashes across two machines. What should you inspect?

**Answer:** Entry order, timestamps, permissions, input bytes, and JDK/toolchain; configure reproducibility settings appropriate for your Gradle version.

**Q8:** Is using `Sync` to unpack into a shared data directory safe?

**Answer:** No. `Sync` can delete files absent from sources; use a dedicated output directory, or use `Copy` if existing destination files must remain.

## 19. Concise Summary

**Remember the four core patterns:**

~~~text
CREATING ZIP / TAR / JAR
    task + from(source) + archiveFileName + destinationDirectory

COPYING AN ARCHIVE INTACT
    Copy.from(producer.flatMap { it.archiveFile })

READING / UNPACKING
    Copy.from(zipTree(...)) or Copy.from(tarTree(...))
    + ensure producer dependency when the archive is built by another task

KEEPING BUILDS CORRECT AND REPRODUCIBLE
    TaskProvider + Provider + right format + duplicates strategy
    + reproducible archive settings + inspecting output entries
~~~

**Rule of thumb:** when task B needs task A's output, fetch it **via A's output Provider**. To copy the archive file itself, pass the Provider directly; to read its entries, convert it to a `FileTree` while ensuring task A is in the graph. This avoids hardcoded paths, lets Gradle order tasks accurately, and updates artifacts whenever the producer changes.

## 20. Official Documentation

- Gradle — Working With Files: https://docs.gradle.org/current/userguide/working_with_files.html
- Gradle — Implementing Custom Tasks: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- Gradle — Controlling Task Execution: https://docs.gradle.org/current/userguide/controlling_task_execution.html
- Gradle — Configuring Tasks Lazily: https://docs.gradle.org/current/userguide/lazy_configuration.html
- Gradle — Best Practices for Tasks: https://docs.gradle.org/current/userguide/best_practices_tasks.html
- Gradle — Task Validation Problems: https://docs.gradle.org/current/userguide/validation_problems.html
- Gradle — Zip Kotlin DSL API: https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.tasks.bundling/-zip/index.html
- Gradle — Tar Kotlin DSL API: https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.tasks.bundling/-tar/index.html

The `current` URLs describe the latest Gradle release. In a specific repository, always check your **actual Gradle Wrapper version**, especially if the project still uses Gradle 8 or earlier with different reproducibility defaults than Gradle 9.