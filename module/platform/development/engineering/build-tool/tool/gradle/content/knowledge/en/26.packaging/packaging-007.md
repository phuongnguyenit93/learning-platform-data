# Keeping Archives Stable Across File Order and Timestamps in Gradle

Building the exact same Java source version twice and getting two `.jar` or `.zip` files with **different SHA-256 hashes** is a situation worth investigating. Often the Java classes and resources inside are identical, yet **the order of entries** inside the archive differs or each entry carries **the source file's timestamp** at packaging time. As a result, the checksum changes even though program behavior does not.

In Gradle, this is the **reproducible archives** problem: producing JAR/ZIP/TAR/WAR/EAR files with stable structure and metadata when the underlying inputs have not changed. The two core switches are:

- `reproducibleFileOrder = true`: traverses input files in a deterministic order, independent of filesystem enumeration order.
- `preserveFileTimestamps = false`: does not copy source file modification times into archive metadata; Gradle writes a standardized timestamp per archive type.

**Important version note:** starting in **Gradle 9.0**, archive tasks inheriting from `AbstractArchiveTask` enable reproducible file ordering, fixed timestamps, and normalized permissions by default. For Gradle **8.x**, or when keeping the policy explicit in build scripts shared across versions, configure both flags **explicitly**; permissions may also need normalization. This policy is documented in Gradle's "Reproducible archives" guide and the Gradle 9 upgrade guide.

This lesson belongs to the **Packaging** section of **Build Tool Gradle**, titled **"Keeping Archives Stable Across File Order and Timestamps"**. The hands-on lab uses **Java 17, Gradle Wrapper, `Jar`, and `Zip`**, builds twice from identical sources, and compares **byte-for-byte**, entry order, and entry timestamps using a Java program runnable directly with `javac`/`java`.

After this lesson, you will be able to:

1. Distinguish **files in an archive**, **entry order**, **entry timestamps**, **permissions**, **file contents**, and **archive checksums**.
2. Configure `AbstractArchiveTask` properly for Gradle 8.x/9.x in both Groovy DSL and Kotlin DSL.
3. Verify results via **two clean builds**, comparing hashes and metadata with Java 17.
4. Understand why toggling two flags alone is insufficient if manifests, generated files, JDKs, compression, or dependencies change.
5. Keep archives stable across CI and multiple OSes without stripping meaningful business metadata or breaking script execute permissions.
6. Diagnose differing JAR hashes layer by layer rather than disabling caching or tampering with external JAR timestamps.

## 1. Why "Build Succeeded" Does Not Mean an Archive Is Reproducible

Suppose two machines compile the same source code:

```text
Machine A (10:00):
  build/libs/app-1.0.jar
  sha256: X...

Machine B (16:00):
  build/libs/app-1.0.jar
  sha256: Y...
```

Both files may contain `demo/Main.class`, `config.properties`, and `META-INF/MANIFEST.MF`, yet ZIP/JAR stores **metadata and entry ordering** in its binary layout. Changing just a few metadata bytes changes the entire archive's checksum.

This has real operational impact:

- **Release verification:** harder to confirm an artifact downloaded from a repository was built from the published source and tools.
- **Supply-chain security:** reproducing an artifact to verify its hash is harder when metadata depends on build time.
- **Caching and deduplication:** identical logical contents with varying archive hashes reduce content-hash cache hit rates.
- **Release comparison:** impossible to tell whether bytes changed due to code edits or because the ZIP writer recorded a different `mtime`.
- **Incident investigation:** two pipelines reported "same commit" yet emitted two byte-different JARs.

However, **reproducible archives do not mean the entire build is reproducible**. Many other inputs matter: Java compiler/JDK patch versions, line endings, encoding, dependency contents, plugin versions, locale/timezone, selected file sets, native binaries, and time-dependent data.

## 2. What Does an Archive Actually Contain?

A JAR file is a form of ZIP, and WAR/EAR also use the ZIP structure. TAR is a different format, yet shares concerns around ordering, timestamps, and permission metadata.

An archive can contain:

```text
demo-1.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── demo/
│   ├── Main.class
│   └── ArchiveVerifier.class
└── config/
    └── app.properties
```

Each **entry** carries multiple pieces of information:

| Field | Example | Can alter the checksum? |
| --- | --- | --- |
| **Entry name/path** | `demo/Main.class` | Yes; entry names and their encoding are stored in the archive. |
| **Entry contents** | Java bytecode or UTF-8 text | Yes; usually the most semantically significant change. |
| **Entry order** | `META-INF/` before `demo/` | Yes; the same file set written in a different sequence changes ZIP bytes. |
| **Modification time** | Source file modification timestamp | Yes; entry metadata can differ. |
| **Unix permissions/mode** | `0644` or `0755` | Yes for archive formats storing this metadata. |
| **Compression/extra fields** | DEFLATE, level, ZIP headers | Yes; differing implementations/options produce different bytes. |
| **Directory entries** | `demo/` | Yes if archives include or omit directory entries differently. |
| **Manifest/metadata** | `Created-By`, `Implementation-Version` | Yes if values vary by machine or build time. |

A `demo/Main.class` file with a fresh `mtime` on disk does not automatically change the JAR when the archive task **does not preserve** timestamps. Gradle writes a predictable timestamp inside the archive instead of the input file's `mtime`.

### Two Easily Confused Concepts

**Filesystem order** is the order the OS returns when listing a directory; it does not guarantee `alpha.txt` is always read before `beta.txt`. `reproducibleFileOrder=true` makes **Gradle traverse sources in a stable order**, though it does not force every visible ZIP entry to form one strictly alphabetical list from top to bottom—especially with multiple `CopySpec`s, manifests, and directory entries.

**Timestamps inside the archive** differ from **the `mtime` of the archive file itself** on the OS. After two clean builds, `build/libs/app.jar` receives two different OS `mtime` values because it was created at two different times, yet **the bytes inside can still be identical**. Verify properly using SHA-256 or byte comparisons, not by comparing the external JAR file's `mtime`.

## 3. Mechanics of Gradle's Two Flags

### 3.1. `reproducibleFileOrder`

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    reproducibleFileOrder = true
}
```

This flag instructs Gradle to **traverse files from source directories in a reproducible order**, avoiding dependence on filesystem enumeration order. It applies to tasks extending `AbstractArchiveTask`, such as `Jar`, `Zip`, `Tar`, `War`, and `Ear` registered in the build.

The flag **does not**:

- Sort rows inside a CSV file generated by another task.
- Guarantee a generator creates files identically across machines.
- Strip timestamps or dynamic content inside individual entries.
- Force a plugin that writes ZIPs via an external library to obey Gradle's `AbstractArchiveTask`.

If a plugin uses Java's `ZipOutputStream` or an external CLI tool directly to create ZIPs, inspect **its own API**; Gradle's flags do not control external archive writers.

### 3.2. `preserveFileTimestamps`

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
}
```

When `false`, Gradle **does not copy the source file's `mtime`** onto each entry. It records a normalized timestamp following each format's rules. From Gradle 9.0 onward, this is the default; on Gradle 8.x, set it explicitly for stability.

When `true`, the archive records filesystem modification times. For example, two developers checking out sources at different times or a compiler regenerating classes will yield different timestamps, altering archive bytes despite semantically identical Java code.

**Do not try to fix mismatched hashes by running `touch` or shell commands on every file**: you only shift the problem onto a fragile manual step sensitive to OS and timezone. Configure the archive task at the proper level instead.

### 3.3. Default Changes in Gradle 9.0

| Archive task behavior | Gradle 8.x when unconfigured | Gradle 9.0+ when not overridden |
| --- | --- | --- |
| File ordering inside archive | Not guaranteed reproducible; often follows source/filesystem order | Reproducible by default. |
| Per-entry timestamps | Usually preserves source timestamps | Fixed/reproducible timestamps. |
| Permissions | May follow filesystem/source metadata | Files `0644`, directories `0755` by default. |
| Recommended configuration | Set flags explicitly and consider permissions | Can keep defaults, or set flags to state the policy clearly. |

The order and timestamp properties have existed since Gradle **3.4**, yet only in Gradle **9.0.0** did Gradle enable reproducible archive behavior by default. Older Gradle 7/8 tutorials recommend adding both flags, whereas newer Gradle 9 guides say they are unnecessary.

**Do not follow a version-agnostic guide blindly.** For builds supporting multiple Gradle versions, setting flags explicitly remains clear. On Gradle 9+, relying on defaults keeps scripts shorter as long as you verify no other plugin overrides them.

## 4. Configuring a Shared Policy for All Archive Tasks

This **Groovy DSL** pattern is commonly used when a project produces multiple JARs/ZIPs/WARs:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Place it in the appropriate project's `build.gradle` once Gradle's task container is available. `configureEach` configures existing tasks and tasks registered later without eagerly realizing every task upfront.

**Kotlin DSL**:

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Notice the **`is`** prefix in Kotlin DSL: these are boolean properties exposed by Java/Gradle APIs under Kotlin naming conventions; Groovy assigns `preserveFileTimestamps` and `reproducibleFileOrder`.

### At Which Level Should You Place It?

- **Single project:** place the block in that project's `build.gradle(.kts)`.
- **Multi-project:** use a **convention plugin** for projects creating archives, or configure each relevant project individually.
- **Internal plugin:** define the policy in the convention plugin applied to packaging modules.
- **Included builds:** note that each included build has its own configuration; a root project block does not control archive tasks in independent builds.
- **Plugin-created distributions:** check the actual task type. If it is `Zip`/`Tar`, `withType(AbstractArchiveTask)` usually covers it; if the plugin invokes an external packaging tool, handle it separately.

**Avoid** putting this block at the root and assuming every child project inherits it automatically. Gradle does not propagate task configuration from root to subprojects by inheritance. Use a convention plugin applied to each subproject rather than hard-to-maintain cross-project configuration from the root.

## 5. Permissions Also Affect Reproducibility

Gradle 9.0+ uses stable default permissions:

- Directory entries: `0755` (`rwxr-xr-x`).
- File entries: `0644` (`rw-r--r--`).

In older versions, filesystem/source permissions could be preserved into archive metadata. With Gradle 8.10.2 in this lab, we normalize them explicitly via the `CopySpec` API available since Gradle 8.3:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true

    filePermissions {
        unix('644')
    }
    dirPermissions {
        unix('755')
    }
}
```

**However, permissions must match their purpose.** If an archive contains `bin/start.sh` needing an execute bit, forcing `0644` on all files can prevent the script from running directly after extraction. Assign **stable yet accurate** permissions to that script (such as `0755`) instead of preserving arbitrary `chmod` bits from a developer's machine.

Controlled example when packaging a distribution:

```groovy
tasks.register('scriptsZip', Zip) {
    archiveFileName = 'scripts.zip'
    destinationDirectory = layout.buildDirectory.dir('distributions')
    from('scripts') {
        filePermissions { unix('755') }
    }
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

This is a **snippet** that works only when `scripts` and its script files exist. If a directory holds both scripts and non-executable docs, use separate `CopySpec` blocks for scripts and docs to assign accurate permissions.

In Gradle 9, `useFileSystemPermissions()` lets you opt back into source permissions, and `org.gradle.archives.use-file-system-permissions=true` adjusts the policy. Enable it only when permission metadata **is a genuine requirement** managed consistently by version control/OS policy—never unconditionally in cross-platform CI.

## 6. Java 17 Lab: Building a JAR and ZIP from Identical Fixed Sources

This lab creates:

- **JAR**: Java 17 code + a resource from the Java source set.
- **ZIP**: a bundle containing compiled Java outputs and two text files from `payload/`.
- **Java `ArchiveVerifier`**: opens both archives via `ZipFile`, comparing **bytes**, **entry order**, and **entry timestamps**.
- **Two clean builds**: saves `first.jar`/`second.jar` and `first.zip`/`second.zip` outside `build/`, then runs the verifier.

Prerequisites:

1. JDK **17** recognized by Gradle; if missing, install Java 17 or configure a valid toolchain resolver.
2. Gradle Wrapper **8.10.2** or a compatible 8.10.x/9.x version; because the policy is set explicitly, the example works on both lines, keeping newer API/default differences in mind.
3. No external library downloads needed, as it uses only the `java` plugin and the Java Standard Library.
4. Keep file contents identical between both builds, using the same Gradle/JDK and environment to observe the expected result.

### 6.1. Directory Tree

```text
reproducible-archive-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── payload/
│   ├── alpha.txt
│   └── nested/
│       └── beta.txt
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       ├── Main.java
        │       └── ArchiveVerifier.java
        └── resources/
            └── config/
                └── app.properties
```

The `archive-snapshots/` and `manual-classes/` directories will be created during verification; they **are not sources committed into the JAR**.

Wrapper files must be genuinely generated; if absent and a compatible Gradle is installed:

```bash
gradle wrapper --gradle-version 8.10.2
```

Use this command only to **initialize or upgrade the Wrapper intentionally**, not on every build. Gradle distributions require a compatible JDK to run the daemon; the lab requires a Java 17 toolchain for `JavaCompile`.

### 6.2. `settings.gradle`

```groovy
rootProject.name = 'reproducible-archive-lab'
```

### 6.3. Complete `build.gradle`, Groovy DSL

```groovy
plugins {
    id 'java'
}

group = 'demo.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

// Policy for all Jar, Zip, Tar... extending AbstractArchiveTask.
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true

    // Gradle 9 already has equivalent defaults.
    // Set explicitly so the Gradle 8.10.2 lab ignores source chmod bits.
    filePermissions {
        unix('644')
    }
    dirPermissions {
        unix('755')
    }
}

// Manifest contents determined by stable inputs.
tasks.named('jar', Jar) {
    manifest {
        attributes(
            'Implementation-Title': 'Reproducible Archive Lab',
            'Implementation-Version': '1.0.0'
        )
    }
}

// Standalone ZIP holding payload and compiled Java outputs.
tasks.register('bundleZip', Zip) {
    group = 'distribution'
    description = 'Bundle Java classes/resources and fixed payload'

    archiveBaseName = 'demo-bundle'
    archiveVersion = '1.0.0'
    destinationDirectory = layout.buildDirectory.dir('distributions')

    dependsOn tasks.named('classes')

    from('payload') {
        into('payload')
    }
    from(sourceSets.main.output) {
        into('app')
    }
}
```

**Why use `tasks.withType(AbstractArchiveTask).configureEach`?**

- Both `Jar` and `Zip` belong to the `AbstractArchiveTask` hierarchy.
- Establishes one shared policy instead of duplicating two flags on every task.
- Applies to `jar` provided by the Java plugin as well as `bundleZip` registered afterward.
- Avoids forcing eager realization of archive tasks that do not need to run.

**Why does `bundleZip` declare `dependsOn classes`?**

`sourceSets.main.output` holds compiled classes and processed resources, so a clean workspace needs the producer tasks to run before the ZIP reads them. `dependsOn tasks.named('classes')` makes the relationship explicit for learners: `JavaCompile` + `ProcessResources` prepare inputs, and `Zip` packages afterward.

**Why are `archiveVersion` and manifest values fixed?**

Versioned artifact names are easy to track; `1.0.0` is the chosen lab version. In real projects, derive version from an agreed release policy. Avoid writing `new Date()` or build times into the manifest just to look "informative," as that mutates archive bytes.

**Scope of file permissions:** normalizing `0644` and `0755` works for this lab because there are no shell scripts to execute. When packaging real distributions, entries needing an execute bit must be configured separately and consistently.

### 6.4. `src/main/java/demo/Main.java`

```java
package demo;

import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.io.InputStream;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream in =
                Main.class.getResourceAsStream("/config/app.properties")) {
            if (in == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            String value = new String(
                    in.readAllBytes(), StandardCharsets.UTF_8).trim();
            System.out.println("resource=" + value);
        }
        System.out.println("Hello, reproducible archive!");
    }
}
```

The resource is read from the **Java classpath**, not via a machine-specific absolute path. The program uses Java 17 APIs (though some also exist in earlier Java releases).

### 6.5. `src/main/resources/config/app.properties`

```properties
mode=stable
```

To prevent stdout from picking up generator-emitted comments or timestamps, we use a **static text file**. `Main.main` reads the entire file and calls `.trim()`, so the output is `resource=mode=stable` whether or not a trailing newline is present.

### 6.6. File `payload/alpha.txt`

```text
alpha
```

### 6.7. File `payload/nested/beta.txt`

```text
beta
```

These two files ensure the test includes at least one nested directory, useful for observing entry ordering and ZIP directory metadata. Source files can be copied or `touch`ed between builds in advanced experiments, yet **their content bytes must not change** if identical outputs are expected.

## 7. Java 17 Program to Read ZIP/JAR Archives and Compare Three Properties

We do not rely solely on hashing (which tells us **whether bytes differ**); we also compare **entry order** and **entry timestamps** to diagnose two of the most common causes of differences.

### 7.1. `src/main/java/demo/ArchiveVerifier.java`

```java
package demo;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class ArchiveVerifier {
    private ArchiveVerifier() {
    }

    private record Snapshot(
            List<String> names,
            List<Long> timestamps) {
    }

    private static Snapshot inspect(Path path) throws IOException {
        List<String> names = new ArrayList<>();
        List<Long> timestamps = new ArrayList<>();

        try (ZipFile zip = new ZipFile(path.toFile())) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                names.add(entry.getName());
                timestamps.add(entry.getTime());
            }
        }

        return new Snapshot(
                List.copyOf(names),
                List.copyOf(timestamps)
        );
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: ArchiveVerifier first.zip second.zip"
            );
        }

        Path first = Path.of(args[0]);
        Path second = Path.of(args[1]);

        Snapshot a = inspect(first);
        Snapshot b = inspect(second);

        // Files.mismatch == -1 means all bytes match identically.
        System.out.println(
                "sameBytes=" + (Files.mismatch(first, second) == -1L)
        );
        System.out.println(
                "sameEntryOrder=" + a.names().equals(b.names())
        );
        System.out.println(
                "sameEntryTimestamps=" +
                        a.timestamps().equals(b.timestamps())
        );
    }
}
```

**Why does this program work for both JAR and ZIP files?** `java.util.zip.ZipFile` reads ZIP archives, and JARs use the ZIP format. Both `.zip` and `.jar` files in the lab are valid ZIP archives. `ArchiveVerifier` uses a **Java record** (`Snapshot`), appropriate for Java 17.

**Why use `Files.mismatch` instead of reading whole files into RAM?** This API compares two files and returns `-1` when identical, avoiding loading huge archives into two byte arrays. It requires Java 12+, which Java 17 satisfies.

**Program limitations:**

- `sameEntryOrder=true` only confirms **the ordered list of entry names** matches across the two archives. It does not require alphabetical ordering.
- `sameEntryTimestamps=true` only confirms **the sequence of entry timestamps** matches in traversal order. If filenames differed yet timestamps happened to match, this could still be `true`; evaluate it alongside entry order and bytes.
- `sameBytes=true` is the strongest check for **two specific files**: all metadata, compressed bytes, and contents match.
- This program does not verify that two machines share the same JDK/Gradle/plugin versions; those inputs must be controlled in cross-environment tests.

### 7.2. Compiling and Running the Java Program Standalone

From the lab root using **JDK 17 on `PATH`**:

```bash
mkdir -p manual-classes
javac --release 17 -d manual-classes \
    src/main/java/demo/Main.java \
    src/main/java/demo/ArchiveVerifier.java
```

You can run `Main` manually after copying its resource onto the classpath:

```bash
mkdir -p manual-classes/config
cp src/main/resources/config/app.properties \
   manual-classes/config/app.properties
java -cp manual-classes demo.Main
```

Stdout of `Main`:

```text
resource=mode=stable
Hello, reproducible archive!
```

When running plain Java commands, **Gradle is not involved**; this confirms Java sources and resources work, yet does not replace building the ZIP/JAR or comparing the archives.

On Windows PowerShell, the equivalent is:

```powershell
New-Item -ItemType Directory -Force manual-classes/config | Out-Null
javac --release 17 -d manual-classes src/main/java/demo/Main.java src/main/java/demo/ArchiveVerifier.java
Copy-Item src/main/resources/config/app.properties manual-classes/config/app.properties
java -cp manual-classes demo.Main
```

## 8. Two Clean Builds: Comparing Files from Identical Sources Over Time

Now run the main experiment. `archive-snapshots/` is created **outside `build/`** so `clean` does not delete the files captured from the first build.

### 8.1. First Build

On Linux/macOS:

```bash
./gradlew clean jar bundleZip
mkdir -p archive-snapshots
cp build/libs/reproducible-archive-lab-1.0.0.jar \
   archive-snapshots/first.jar
cp build/distributions/demo-bundle-1.0.0.zip \
   archive-snapshots/first.zip
```

Gradle performs:

1. `clean` removes old outputs in `build/`.
2. `compileJava` compiles `Main.java` and `ArchiveVerifier.java` using the Java 17 toolchain.
3. `processResources` copies `config/app.properties` into `build/resources/main`.
4. `jar` packages main classes/resources with a stable manifest.
5. `bundleZip` packages `payload/` and main outputs under `app/`.
6. `AbstractArchiveTask` configuration controls ordering, timestamps, and permissions for both archives.

**Note:** artifact filenames here come from `rootProject.name`, `version`, and `archiveBaseName`. If you customize `archiveFileName` or the project name, adjust paths to match actual outputs.

### 8.2. Second Build

Without changing sources, build scripts, or the Java toolchain:

```bash
./gradlew clean jar bundleZip
cp build/libs/reproducible-archive-lab-1.0.0.jar \
   archive-snapshots/second.jar
cp build/distributions/demo-bundle-1.0.0.zip \
   archive-snapshots/second.zip
```

You can run the two builds several minutes apart, or on the same machine after a reboot. No manual `mtime` adjustments are needed; `clean` forces output classes to be regenerated with fresh filesystem timestamps.

### 8.3. Running the Java Verifier on Both JAR Files

```bash
java -cp manual-classes demo.ArchiveVerifier \
    archive-snapshots/first.jar \
    archive-snapshots/second.jar
```

When inputs, Gradle/JDK/plugin versions, and relevant environment settings are unchanged, expected stdout is:

```text
sameBytes=true
sameEntryOrder=true
sameEntryTimestamps=true
```

### 8.4. Running the Java Verifier on Both ZIP Files

```bash
java -cp manual-classes demo.ArchiveVerifier \
    archive-snapshots/first.zip \
    archive-snapshots/second.zip
```

Expected stdout is **identical**:

```text
sameBytes=true
sameEntryOrder=true
sameEntryTimestamps=true
```

If you get `sameBytes=false` while the other two are `true`, that only indicates entry names and timestamps match; **entry contents, compressed bytes, permissions, or other metadata** still differ. Dig deeper with `jar tf`, unpack/inspect files, compare binary entries, and check plugin/compiler versions.

If `sameEntryOrder=false`, check order reproducibility, input lists, and plugins altering ordering. If `sameEntryTimestamps=false`, check `preserveFileTimestamps` on **the task that actually creates the file** and any entries created by external tools.

### 8.5. Equivalent Commands on Windows PowerShell

```powershell
.\gradlew.bat clean jar bundleZip
New-Item -ItemType Directory -Force archive-snapshots | Out-Null
Copy-Item build/libs/reproducible-archive-lab-1.0.0.jar archive-snapshots/first.jar
Copy-Item build/distributions/demo-bundle-1.0.0.zip archive-snapshots/first.zip

.\gradlew.bat clean jar bundleZip
Copy-Item build/libs/reproducible-archive-lab-1.0.0.jar archive-snapshots/second.jar
Copy-Item build/distributions/demo-bundle-1.0.0.zip archive-snapshots/second.zip

java -cp manual-classes demo.ArchiveVerifier archive-snapshots/first.jar archive-snapshots/second.jar
java -cp manual-classes demo.ArchiveVerifier archive-snapshots/first.zip archive-snapshots/second.zip
```

Before running the verifier on Windows, compile the Java classes as in section 7.2; `manual-classes/demo/ArchiveVerifier.class` is not generated by a Gradle task because we invoke `java -cp manual-classes` manually. You could also run from `build/classes/java/main` after Gradle `classes`, though `manual-classes` keeps the standalone check transparent.

### 8.6. Additional Verification with OS Checksums

Linux/macOS with `sha256sum`:

```bash
sha256sum archive-snapshots/first.jar
sha256sum archive-snapshots/second.jar
sha256sum archive-snapshots/first.zip
sha256sum archive-snapshots/second.zip
```

macOS may provide `shasum -a 256` instead of `sha256sum`. In PowerShell:

```powershell
Get-FileHash archive-snapshots/first.jar -Algorithm SHA256
Get-FileHash archive-snapshots/second.jar -Algorithm SHA256
Get-FileHash archive-snapshots/first.zip -Algorithm SHA256
Get-FileHash archive-snapshots/second.zip -Algorithm SHA256
```

**Never fabricate a fixed SHA-256 value.** Real hashes depend on every byte: JDK, Gradle, OS, plugin versions, and exact configuration. What the lab checks is that **`first.jar`'s hash equals `second.jar`'s hash**, and likewise for the ZIP pair, under controlled conditions.

## 9. Equivalent Kotlin DSL for the Lab

For Kotlin DSL, replace `settings.gradle` with `settings.gradle.kts`, and `build.gradle` with `build.gradle.kts`. Java sources, payload, and resources remain unchanged.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "reproducible-archive-lab"
```

**`build.gradle.kts`:**

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.bundling.Jar
import org.gradle.api.tasks.bundling.Zip

plugins {
    java
}

group = "demo.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true

    filePermissions {
        unix("644")
    }
    dirPermissions {
        unix("755")
    }
}

tasks.named<Jar>("jar") {
    manifest {
        attributes(
            "Implementation-Title" to "Reproducible Archive Lab",
            "Implementation-Version" to "1.0.0"
        )
    }
}

tasks.register<Zip>("bundleZip") {
    group = "distribution"
    description = "Bundle Java classes/resources and fixed payload"

    archiveBaseName.set("demo-bundle")
    archiveVersion.set("1.0.0")
    destinationDirectory.set(layout.buildDirectory.dir("distributions"))

    dependsOn(tasks.named("classes"))

    from("payload") {
        into("payload")
    }
    from(sourceSets.main.get().output) {
        into("app")
    }
}
```

Key takeaways:

- Kotlin DSL uses `tasks.withType<AbstractArchiveTask>().configureEach { ... }`.
- Boolean properties use `isPreserveFileTimestamps` and `isReproducibleFileOrder`.
- File/archive destinations are Providers/Properties, using `.set(...)`.
- `sourceSets.main.get().output` retrieves `SourceSetOutput` via the Java plugin accessor.
- Manifest attributes in Kotlin use `"key" to "value"` pairs.
- `filePermissions { unix("644") }` and `dirPermissions { unix("755") }` apply a stable permission policy across all archives.

With the same Gradle 8.10.2, Java 17, and input tree, **comparing first and second builds** still expects three `true` lines for each archive pair. Changing both DSL and Gradle version at once while comparing hashes across environments is **no longer an apples-to-apples test**; account for metadata and toolchains.

## 10. Inspecting Entry Order, Not Just Entry Presence

Run:

```bash
jar tf archive-snapshots/first.jar
jar tf archive-snapshots/second.jar
jar tf archive-snapshots/first.zip
jar tf archive-snapshots/second.zip
```

`jar tf` lists entries stored in the archive. Do not hardcode an exhaustive list across Gradle versions because JARs may differ in manifest/directory entries; the lab also includes `ArchiveVerifier.class` and the nested record `ArchiveVerifier$Snapshot.class` if emitted by the compiler.

Key entries to look for:

```text
META-INF/MANIFEST.MF
demo/Main.class
demo/ArchiveVerifier.class
config/app.properties
```

These are **expected JAR entries**, not complete stdout, and not an assertion that they must appear in that exact written sequence.

For the ZIP:

```text
payload/alpha.txt
payload/nested/beta.txt
app/demo/Main.class
app/config/app.properties
```

These are expected ZIP paths, not a fixed absolute sequence to hardcode. What must be verified is that **both builds list the same entries in the exact same order**.

A ZIP may include directory entries `payload/`, `app/`, `app/demo/` depending on `CopySpec`/writer; do not treat the presence or absence of directory entries as an error. However, if two builds with identical inputs emit different directory entry sets, checksums will differ and you must investigate where directories are added or dropped.

### Why `sort filenames` Is Not Everything

A JAR includes a plugin-generated manifest that may be written first followed by classes/resources; a `Zip` task may define multiple `CopySpec` blocks in registered order. `reproducibleFileOrder` **does not promise every entry is globally sorted lexicographically**; it promises directory traversal is independent of filesystem order. Never write a test asserting `entries.equals(entries.sorted())` unless your build enforces that contract explicitly.

**Predictable order** is what matters, not necessarily **an arbitrary sort order you imposed**.

## 11. Timestamps Inside the Archive vs. Timestamps Outside the Archive

Distinguish three layers:

1. **Source file `mtime`:** when `src/main/resources/config/app.properties` or `build/classes/java/main/demo/Main.class` is created/modified on the filesystem.
2. **Entry timestamp inside the JAR/ZIP:** metadata written by the archive writer into ZIP central directory / local file headers per format rules.
3. **External JAR/ZIP file `mtime`:** when the OS creates or updates `build/libs/....jar`.

`preserveFileTimestamps=false` directly controls **layer 2**; it does not alter `mtime` at layer 1 or layer 3.

In the lab, after running:

```bash
./gradlew clean jar
```

`build/libs/reproducible-archive-lab-1.0.0.jar` gets a fresh `mtime` on the filesystem. That **does not force** `sameBytes` to be `false`, because the **external `mtime` of the JAR** is not stored as an entry inside the JAR itself.

### ZIP Time Resolution and Normalized Values

ZIP represents timestamps with its own resolution and bounds; it cannot store arbitrary instants or timezones identically. TAR has different rules as well.

In modern Gradle, normalized timestamps per format can differ. **Never write a test asserting every JAR entry must equal `1970-01-01T00:00:00Z`**. Current Gradle documentation cites a minimum ZIP timestamp of **1980-02-01 00:00**, and TAR **1970-01-02T00:00:00Z** when using the new `reproducibleFileTimestamp` mechanism; there are also resolution differences by archive format.

**The safest test in this lesson**: compare timestamps at matching entry positions across **two builds** from identical inputs and tools, rather than hardcoding a ZIP reader's numeric timestamp. Some `unzip -l` CLIs display timestamps in the local timezone, so eyeballing formatted text can mislead.

## 12. Choosing Your Own Timestamp in Newer Gradle

Beyond default normalized timestamps, recent Gradle versions offer **`reproducibleFileTimestamp`** on `AbstractArchiveTask`. Per Gradle API docs, this property arrived **in Gradle 9.7.0** with **incubating** status when documented.

It lets you choose a **meaningful yet stable** timestamp—for example, from `SOURCE_DATE_EPOCH` for a release—instead of the default constant timestamp.

**This snippet is for Gradle 9.7+ only; do not add it to the Gradle 8.10.2 lab**:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true

    reproducibleFileTimestamp =
        providers.environmentVariable('SOURCE_DATE_EPOCH').map {
            java.time.Instant.ofEpochSecond(it.toLong()).toEpochMilli()
        }
}
```

Equivalent Kotlin DSL, also only on supporting versions:

```kotlin
import java.time.Instant

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true

    reproducibleFileTimestamp.set(
        providers.environmentVariable("SOURCE_DATE_EPOCH").map {
            Instant.ofEpochSecond(it.toLong()).toEpochMilli()
        }
    )
}
```

**Why convert units?** `SOURCE_DATE_EPOCH` conventionally holds **seconds since the Unix epoch**, whereas the Gradle property expects **milliseconds**. `Instant.ofEpochSecond(...).toEpochMilli()` performs the exact unit conversion.

Important conditions:

- `preserveFileTimestamps` must be **`false`** when setting a custom reproducible timestamp; otherwise Gradle may fail.
- `SOURCE_DATE_EPOCH` must be supplied by pipeline/release policy and stay constant for a given source revision.
- This API **does not exist in Gradle 8.10.2**; do not paste it into older builds and conclude Gradle lacks reproducible archive support.
- Timestamps may still be constrained by archive format: ZIP has its own min/max bounds and resolution, as does TAR.
- Never assign the current wall-clock time to `SOURCE_DATE_EPOCH` on every build; doing so merely shifts nondeterminism from filesystem `mtime` into an environment variable.

### When Should You Use `SOURCE_DATE_EPOCH`?

It is useful when archive entries should carry **a deterministic release or commit timestamp** for provenance and auditing. However, if the goal is strictly **two builds producing identical bytes**, the default normalized timestamp is simpler and less error-prone.

One detail to verify: even if you set this timestamp on Gradle archives, **file contents generated by other tasks** may still embed timestamps, such as `BuildInfo.java` using `Instant.now()`. The property controls only **archive entry metadata**, not the contents of those files.

## 13. Generated Files: A Common Reason Hashes Still Differ

Suppose a task creates `build/generated/build-info.properties`:

```properties
build.time=2026-11-09T09:00:00Z
```

If every build writes the real execution time, the file contents change. When an archive copies that file into the JAR:

- `preserveFileTimestamps=false` only normalizes **entry `mtime`**.
- `reproducibleFileOrder=true` only normalizes **entry order**.
- Because `build.time=...` contents differ, **archive bytes still differ**.

Do not try to hack around this in `tasks.jar { ... }` by dropping metadata blindly without checking actual files. Set a clear policy:

1. Build-descriptor files must depend solely on **stable inputs** like the release version, commit hash, or a provenance-backed `SOURCE_DATE_EPOCH`.
2. If a timestamp is not needed inside the artifact, **do not generate it**.
3. If runtime auditing needs a timestamp, keep it **outside the artifact**—such as in a separate release manifest/SBOM/provenance record—or explicitly document the artifact as non-reproducible.
4. Generator tasks need accurate **inputs/outputs** and must avoid reading clocks, random seeds, or uncontrolled network state.
5. Never build from a workspace containing untracked machine-specific files.

### The `java.util.Properties.store()` Case

Java's `Properties.store(OutputStream, comments)` writes a comment line containing the current timestamp, making outputs differ byte-for-byte across runs even with identical key/value pairs. When such a file feeds an archive, the two archive flags cannot fix it.

Gradle provides the **`WriteProperties`** task, which produces more reproducible output (omitting the timestamp comment and sorting properties deterministically). When generating properties during a build, use that API/typed task and verify the producer's byte output before comparing JARs.

## 14. The Manifest: Small Content That Affects the Whole JAR

A JAR normally contains `META-INF/MANIFEST.MF`. A manifest may contain attributes such as:

```text
Manifest-Version: 1.0
Implementation-Title: Reproducible Archive Lab
Implementation-Version: 1.0.0
```

This is **illustrative content**, not a guarantee of exact byte ordering or line wrapping across all tool versions.

If you add:

```groovy
tasks.named('jar', Jar) {
    manifest {
        attributes 'Build-Time': new Date().toString()
    }
}
```

this is an **intentional anti-pattern**: build time changes on every run. Even though the `META-INF/MANIFEST.MF` entry timestamp is fixed, **the bytes inside the manifest** change and alter the JAR hash.

A better pattern:

```groovy
tasks.named('jar', Jar) {
    manifest {
        attributes(
            'Implementation-Version': project.version.toString()
        )
    }
}
```

This remains reproducible only if `project.version` is also a stable input—for instance, supplied consistently from version control or CI. If `project.version` comes from `-Pversion=` or environment variables and varies per run, the artifact has a genuine reason to differ.

### Metadata to Watch Out For

- `Created-By`, `Build-Jdk`, `Build-User` if added by plugins from environment state.
- `git.properties` files generated by external plugins.
- Build numbers or timestamps inside the manifest.
- Embedded SBOMs or provenance inside the archive.
- Generated source files containing timestamped comments.
- Service registration files (`META-INF/services`) merged in nondeterministic order.

**Do not assume every plugin injects these fields.** Open the real JAR/manifest, inspect actual byte contents, and check plugin documentation before concluding the cause.

## 15. Directories, Duplicates, and `CopySpec` Ordering

Archive tasks implement **`CopySpec`**:

```groovy
tasks.register('assetsZip', Zip) {
    destinationDirectory = layout.buildDirectory.dir('distributions')
    archiveFileName = 'assets.zip'

    from('assets/images') {
        into('images')
    }
    from('assets/config') {
        into('config')
    }

    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

This snippet works only when the source directories exist. The declaration order of `CopySpec` blocks is part of the build definition. **Fixing file traversal order** does not mean Gradle ignores script order and sorts across two `CopySpec`s by path; the build script configuration itself must remain deterministic.

### Entry Name Collisions

Suppose two sources contribute the same entry `config/app.properties`. Depending on `duplicatesStrategy` and Gradle/plugin defaults, this can create duplicate ZIP entries or fail. That causes problems:

- Some ZIP/JAR readers pick the first entry.
- Others pick the later entry.
- Two builds might even match hashes while holding unintended duplicates that break runtime behavior.

If duplicates are **not intentional**, configure explicitly:

```groovy
import org.gradle.api.file.DuplicatesStrategy

tasks.named('assetsZip', Zip) {
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
```

This is a **supplementary snippet** for `assetsZip` above. It fails on duplicate paths, catching packaging bugs early. Never use `EXCLUDE` to silently mask two distinct files sharing a name without understanding selection order.

**Do not use `reproducibleFileOrder` to "fix" duplicate contents**, because the flag controls traversal order rather than picking the right file.

### Empty Directories

Some archive writers emit directory entries; `includeEmptyDirs` and `CopySpec` settings affect empty directory handling. If a source tree contains differing empty directories across environments (such as hidden/untracked folders on one machine), ZIP bytes can differ even when file contents match.

For release artifacts, define an explicit policy for empty directories and avoid accidentally bundling `.DS_Store`, `Thumbs.db`, editor temp files, or outputs from previous builds.

### Avoid Packaging `build/` Back into the ZIP Itself

The following is dangerous:

```groovy
tasks.register('badZip', Zip) {
    from('.')
    destinationDirectory = layout.buildDirectory.dir('distributions')
}
```

It can pull in `build/`, stale outputs, the archive currently being written, `.gradle`, IDE configs, or secrets. Inputs bloat, turn nondeterministic, and can self-reference. **Specify only actual input directories or Providers**, such as `from('payload')` or `sourceSets.main.output`.

## 16. Stabilizing Filenames, Encoding, and Line Endings

Reproducible file order is not enough if **filenames** or **text contents** vary across operating systems.

### Filename Encoding

A ZIP/JAR can hold Unicode entry names. When platforms or tools handle filename encoding differently, archive bytes can diverge. Keep paths clean and avoid relying on OS default charsets when plugins write ZIPs. Gradle exposes `metadataCharset` on ZIP-based tasks for cases requiring explicit filename encoding control.

Do not use filenames with Vietnamese diacritics as your first cross-platform reproducibility test when filesystems normalize Unicode differently; start with ASCII fixtures, then test Unicode as an explicit requirement.

### Line Endings

Text files use either `LF` or `CRLF`, and team Git checkout settings can convert line endings per OS. If `payload/alpha.txt` has bytes `alpha\n` on Linux yet `alpha\r\n` on Windows, the archives definitely differ in **content**, not because of file ordering or timestamps.

Manage line endings via `.gitattributes` or deliberate normalization. If normalizing in Java/Gradle, specify output encoding and newlines explicitly; avoid altering text files when executables do not need it.

Conceptual repository `.gitattributes` example:

```gitattributes
*.java text eol=lf
*.properties text eol=lf
*.txt text eol=lf
```

This is a **policy example**, not a file required by the lab. Binary assets or Windows scripts may require different rules. Never flip an entire repository to LF without checking tool requirements.

### Path Separators

Inside archives, entry names use `/` per ZIP convention. Use Gradle File APIs/`CopySpec` rather than building `C:\...\folder` strings as entry names. When paths come from user input, validate them to keep `../` or absolute paths out of the archive.

## 17. JDK/Compiler/Toolchains as Sources of Variance Beyond Timestamps

Given the exact same `Main.java`, if one machine compiles with JDK 17's `javac` and another compiles with JDK 21, emitted `.class` files **can still differ** even when targeting identical source/target compatibility. Differences can arise from compiler implementation changes, patch releases, or altered defaults.

The lab specifies:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

This forms a contract:

- `java.toolchain` selects the Java compiler version per policy.
- `options.release=17` instructs the compiler to emit Java 17 bytecode and APIs.
- Use the exact same JDK distribution, vendor, and patch level for high-confidence **byte-for-byte cross-machine** checks, not merely the same major version 17.

**Do not confuse the Java toolchain with the Gradle JVM.** The Gradle daemon can run on a different compatible JDK while `JavaCompile` uses toolchain 17. Still, Gradle, plugins, and compression implementations should also be pinned and tested if byte-identical outputs across different OSes are required.

### Do Not Expect `--release 17` to Normalize Other Tasks' Metadata

`--release` governs `JavaCompile`. It does not strip timestamps inserted into resources by generator plugins, fix manifests emitted by a WAR plugin, or control compression libraries used by external ZIP tools.

## 18. Compression, ZIP Format, and Tool Versions

Two archives can contain identical entry bytes, names, and timestamps yet produce different overall ZIP files. Why?

- **Compression algorithm or level** may differ.
- **ZIP extra fields** or ZIP64 settings may differ.
- **Archive writer implementations** evolve across Gradle, JDK, and third-party plugin versions.
- **Permissions, owner, and group metadata** differ.
- **Directory entries** and bit flags differ.
- **TAR headers** or gzip wrapper metadata differ when building `.tar.gz`.

Thus, **`sameEntryOrder=true` + `sameEntryTimestamps=true` is not enough** to prove full reproducibility. Only `sameBytes=true` confirms two compared archive files match byte-for-byte.

### `ZipEntryCompression`

Gradle `Zip`/`Jar` tasks allow configuring compression (e.g., `DEFLATED` or `STORED`) via their APIs where appropriate. Pin compression choices if your product relies on specific extraction tools and byte-level policies; never alter compression just to chase a checksum without diagnosing the root cause.

### Zip64

`zip64` lets ZIP archives hold large files or more entries than classic ZIP limits allow. Toggling Zip64 alters how headers and extra fields are written. Do not enable Zip64 unless required and supported by consumers; nor is Zip64 a timestamp-stabilization feature.

### TAR and `.tar.gz`

TAR stores different metadata from ZIP: filename, mode, `mtime`, and optionally owner/group. When gzipping a TAR, the **gzip header** can also vary if an external tool performs compression. Always verify the final `.tar.gz` file, not just the inner TAR. Gradle's `AbstractArchiveTask` flags govern what Gradle writes; custom compression pipelines require checking each stage.

## 19. Does Entry Order Affect Runtime?

In most simple JARs, reordering class entries does not alter Java program behavior. Still, never assume entry order is completely irrelevant:

- Some tools scan entries sequentially and act in encounter order.
- Service loader resources or duplicate paths can misbehave if packaging is poorly defined.
- JAR signing and verification depend on structured metadata placement.
- ZIP consumers may care about directory entries, ordering, or compression layout.

**Reproducible file order is not a Java class-loading order guarantee.** If an application relies on entry order to pick a "first" resource, that design is brittle; select explicitly by name or metadata instead.

When targeting a package format whose consumers are order-sensitive, maintain **consumer compatibility tests** and explicit packaging rules. Never re-sort a signed JAR or released ZIP post-build with a random utility, as that can break signatures or verification metadata.

## 20. Incremental Builds, Build Cache, and Reproducibility

Three concepts are often conflated:

| Mechanism | Goal | Proves byte reproducibility? |
| --- | --- | --- |
| **`UP-TO-DATE` check** | Skip task when inputs/outputs match Gradle snapshots | **No**; the task may simply be skipped. |
| **Build cache** | Reuse cacheable task outputs when inputs match | **Does not prove** clean builds match each other. |
| **Reproducible archive** | Keep archive outputs stable for equivalent inputs/policies | Crucial piece, yet does not cover every generated input. |
| **Two clean builds + byte/hash comparison** | Verify two independently built artifacts under controlled conditions | Direct evidence for those two builds. |

If you merely run:

```bash
./gradlew jar
./gradlew jar
```

the second run reports `UP-TO-DATE`: Gradle did not rebuild the archive, so you are comparing **the exact same file**, not testing independent reproduction.

This lab uses `clean` between runs to force output recreation. If you suspect the build cache is restoring outputs, investigate with:

```bash
./gradlew clean jar bundleZip --no-build-cache --console=plain
```

Keep in mind `--no-build-cache` **does not disable every cache** (such as the dependency cache or configuration cache), and `clean` does not cure an actual source of nondeterminism. Use them for **verification**, not to turn every developer build into a slow clean build.

### When to Use `--rerun-tasks`

```bash
./gradlew jar bundleZip --rerun-tasks
```

`--rerun-tasks` forces task actions to re-execute instead of reusing up-to-date outputs, which helps during investigation. Still, two clean builds saved to separate snapshot files are clearer for demonstrating reproducibility.

**Note:** never register a Gradle task that spawns `gradle clean jar` via `Exec` inside the same build arbitrarily: that risks nested builds, deadlocks, or deleting outputs needed by other tasks in the graph. Capturing two snapshots **externally** across separate invocations in the lab is much cleaner.

## 21. Diagnosing Why Two JARs Have Different Checksums

Never start by wiping `~/.gradle`. Compare **layer by layer**:

```mermaid
flowchart TD
    A["Two clean builds / same commit?"] --> B{"Hashes equal?"}
    B -- "Yes" --> C["Archive reproducible in this test"]
    B -- "No" --> D["Compare entry names/order"]
    D --> E["Compare entry timestamps"]
    E --> F["Compare permissions/metadata"]
    F --> G["Compare entry contents, manifest, generated resources"]
    G --> H["Compare Gradle/JDK/plugin/compression, OS, locale"]
    H --> I["Fix nondeterminism source; rerun clean builds"]
```

Practical workflow:

1. **Same Git commit?** Confirm `settings.gradle`, build scripts, plugin versions, source files, and resources match.
2. **Same Wrapper?** Run `./gradlew --version` and compare `gradle-wrapper.properties`.
3. **Same Java toolchain?** Run `./gradlew javaToolchains` and check which JDK `JavaCompile` uses.
4. **Same source list?** Rule out untracked files, OS hidden files, stale generated outputs, and overly broad `from('.')`.
5. **Order differs?** Run `jar tf` or `ArchiveVerifier`.
6. **Timestamps differ?** Check flags on the task actually producing the archive rather than an unapplied block.
7. **Contents differ?** Extract into two temporary directories and hash individual entries, or use a safe ZIP diff tool.
8. **Dynamic manifest?** Look for unnormalized build times, usernames, hostnames, or commit dates.
9. **Generated files contain time/random/network data?** Fix the producer task before blaming the archive task.
10. **Permissions/compression/Zip64 differ?** Inspect archive metadata and Gradle/plugin versions.
11. **JAR signing, shading, or post-processing involved?** Identify which stage alters bytes.
12. **After fixing:** run two fresh clean builds, compare bytes/hashes, and archive the results.

If `sameEntryOrder=true` yet `sameEntryTimestamps=false`, the primary suspect is `preserveFileTimestamps` missing on **the actual archive-creating task** or a ZIP written by an external tool; adding `reproducibleFileOrder` again will not fix a timestamp mismatch.

If **entry contents differ**, toggling `preserveFileTimestamps` cannot make byte-different `Main.class` or `build-info.properties` files identical.

## 22. Common Scenarios with Packaging Plugins

### Shadow / Fat JAR

Fat-JAR plugins merge multiple dependency JARs into one archive. Byte differences can come from:

- Transitive dependency versions/bytes.
- Entry ordering when merging JARs.
- Duplicate resources and which copy wins.
- Merging service files.
- Metadata inherited from source JARs.
- The plugin's own manifest handling.

If the packaging task subtypes `AbstractArchiveTask`, it can inherit these flags. However, **it is not guaranteed** that every transform/shading stage is deterministic from these flags alone. Verify **the final fat JAR file**, not just the module's thin `jar`.

### Spring Boot `bootJar`

An executable JAR with layout and metadata managed by the Boot plugin contains many nested libraries. Parts rely on Gradle's archive task infrastructure, yet nested dependencies, `build-info`, layers, and launch scripts must also be checked. Do not assume that because `jar` is reproducible, `bootJar` automatically yields identical hashes.

### WAR / EAR

WAR/EAR archives package web resources, descriptors, libraries, and sometimes generated metadata. When built with Gradle archive tasks, the order/timestamp flags are a good starting point. Check `web.xml`, filtered resources, and plugin logic. Files copied from external tasks can still inject varying content.

### Android APK / AAB

APKs and AABs use the Android Gradle Plugin and specialized packaging/signing tools; you **cannot infer** full package behavior from `tasks.withType(AbstractArchiveTask)` in a Java/Zip lab. Consult AGP documentation and verify the final artifact directly.

### npm/Node Distributions, Docker Images, Native Archives

Even when orchestrated by Gradle, outputs created by external tools follow their own timestamp, tar layer, `mtime`, and compression rules. Making a `Zip` task reproducible does not automatically make a Docker image reproducible. Each packaging step must be controlled using its actual underlying tool.

## 23. CI and Cross-Environment Verification

A trustworthy build pipeline typically enforces:

1. Locked source revision (exact commit SHA).
2. Reviewed **Gradle Wrapper**, never an arbitrary pre-installed version.
3. Controlled Java toolchain/JDK distribution and patch level when comparing bytes.
4. Version catalog/BOM/dependency locking when third-party libraries exist.
5. Pinned and verified plugins and repositories.
6. Build inputs independent of wall clock, username, random seeds, or uncontrolled files.
7. Archive tasks configured with `reproducibleFileOrder=true` and `preserveFileTimestamps=false`; permissions per policy.
8. Final artifacts hashed with SHA-256 and paired with provenance metadata.
9. If `SOURCE_DATE_EPOCH` is used, derive it deterministically from the release/commit, never `now()`.
10. At minimum, test **two clean builds** from identical sources in a known environment; higher assurance tests reproduction across separate machines.

### Minimal CI Workflow

```bash
./gradlew --version
./gradlew clean jar bundleZip --no-build-cache --console=plain
sha256sum build/libs/reproducible-archive-lab-1.0.0.jar
sha256sum build/distributions/demo-bundle-1.0.0.zip
```

That runs **one build and prints hashes**, not yet a two-build comparison. To prove byte-for-byte repeatability under identical conditions, run a second build in a clean workspace/build directory, save the first output separately, and invoke `ArchiveVerifier`.

If CI uploads artifacts, do not overwrite the first build's output before comparing. Never upload `archive-snapshots/` to public CI if the project embeds proprietary code or credentials.

### Reproducible Across Machines: A Higher Bar

Reproducing **twice on the same machine** tests resistance to current timestamps, traversal order, and time-varying generated outputs. It **does not prove** archives match byte-for-byte across Windows and Linux or across two JDK vendors.

For stronger cross-machine verification:

- Start from a controlled source tarball or version-control snapshot.
- Match the Gradle Wrapper, plugins, and JDK distribution.
- Match line endings and source resource bytes.
- Use verified or pinned repository artifacts.
- Match locale/timezone or ensure outputs are independent of them.
- Inspect native binaries and archive permissions.
- Compare SHA-256 across two separate environments, not just `sameEntryOrder`.

If hashes diverge, treat it as diagnostic data to debug rather than forcing artifacts to match by stripping/rewriting ZIP metadata post-build.

## 24. Related Features That Do Not Replace Reproducible Archives

| Tool / Policy | What it does | Replaces the two archive flags? |
| --- | --- | --- |
| **Gradle Wrapper** | Pins Gradle distribution | No; older releases still need explicit flags. |
| **Java toolchain** | Selects Java compiler/runtime | No; does not alter ZIP timestamps. |
| **Dependency locking** | Locks selected graph versions | No; archive metadata bytes can still vary. |
| **Dependency verification** | Verifies checksums/signatures of downloaded deps | No; does not govern the newly built JAR. |
| **Build cache** | Reuses outputs on matching inputs | No; can mask nondeterministic tasks without clean rebuilds. |
| **`SOURCE_DATE_EPOCH`** | Reproducible release timestamp per policy | No; ordering and contents still matter. |
| **Reproducible file order** | Stabilizes file traversal | No; timestamps and contents still need control. |
| **No preserved timestamps** | Normalizes entry timestamps | No; order/content/permissions still matter. |
| **SHA-256 comparison** | Detects byte-different files | Does not fix root causes; it is a verification check. |
| **Reproducible Build plugin/tool** | Ecosystem-specific extra metadata controls | Read APIs and test actual outputs. |

**No single switch** guarantees every JAR, Docker image, APK, and ZIP from a repository is byte-for-byte reproducible.

## 25. Common Errors and Fixes

| Symptom | Possible cause | Inspection and fix |
| --- | --- | --- |
| JAR hash differs despite unchanged Java source | Entry timestamps preserved from filesystem | Set `preserveFileTimestamps=false` on the actual `Jar`/`AbstractArchiveTask`. |
| Two clean builds have different entry order | OS/filesystem traversal order or external writer | Set `reproducibleFileOrder=true`; inspect plugin writer. |
| ZIP entries match order/time yet bytes differ | Entry contents, permissions, compression metadata | Compare per-entry contents, manifest, metadata, Gradle/JDK versions. |
| Hash changes when incrementing build number | Build number embedded in manifest/filename/content | Use stable release versions; if intentionally changed, hash change is expected. |
| Java `.class` bytes differ across two machines | Different JDK compiler/vendor/patch options | Pin Java toolchain and compiler options; compare class files. |
| `.properties` resource has a timestamp comment | Producer uses `Properties.store` or wall clock | Switch to `WriteProperties` or deterministic generator. |
| ZIP contains `.DS_Store` or stale outputs | Overly broad `from('.')` | Narrow input directories; exclude non-artifact files. |
| Script in distribution fails to run after extraction | Forced `0644` permissions on executable script | Set `0755` intentionally for scripts. |
| `reproducibleFileTimestamp` does not exist | Using Gradle prior to 9.7 | Use default normalized timestamps; do not use new API on Gradle 8. |
| Fresh file has a new `mtime` despite matching checksum | Confusing external artifact `mtime` with entry metadata | Compare bytes/hashes and entry timestamps, not JAR filesystem `mtime`. |
| Archive order changed after adding a `CopySpec` | Build definition/input actually changed | Review `CopySpec`s and releases; expect hash changes when layout changes. |
| Release build fails on duplicates | Two sources map to the same entry path | Fix `CopySpec` or keep `DuplicatesStrategy.FAIL` and fix sources. |
| Fat JAR hash differs while thin JAR is stable | Shading/dependency merge/build-info variance | Inspect fat JAR task and nested metadata. |
| CI hash differs from local despite both flags set | Toolchains, line endings, deps, OS/permissions differ | Align inputs and build environments first. |
| Adding `touch` to build to "fix" timestamps | Non-portable and wrong layer | Use Gradle archive properties instead of manual `mtime` edits. |
| Only one `jar` build succeeded | No proof of repeatability | Run two clean builds and compare bytes. |
| `UP-TO-DATE` appears on the second run | Gradle reused output instead of rebuilding independently | Use `clean` or controlled `--rerun-tasks` when testing. |
| Signed JAR differs despite identical unsigned JAR | Signing metadata/timestamps/randomness | Check signing tool/policy; do not mutate signed JARs manually. |
| `jar tf` order is not alphabetical | Misunderstanding reproducible order | Compare entry sequences across builds; global sort is not guaranteed. |
| Gradle 9.0 output differs from Gradle 8.x | Changed defaults/implementation | Pin Wrapper during comparisons; understand upgrade changes and retest. |

## 26. Self-Check Exercises and Answers

**Q1.** Two JARs contain the same class entries yet have different SHA-256 hashes; is the Java code guaranteed to be different?

**Answer:** No. Entry order, timestamps, permissions, compression, or manifest metadata can differ even when class contents are semantically identical.

**Q2.** What does `reproducibleFileOrder=true` do?

**Answer:** It instructs Gradle to traverse source files in an archive task in a stable order rather than depending on filesystem enumeration order.

**Q3.** Does `preserveFileTimestamps=false` erase the `mtime` of `.java` files on disk?

**Answer:** No. It sets **archive entry** timestamp metadata without modifying source `mtime` or the external JAR file's `mtime`.

**Q4.** Starting from which Gradle version are archives reproducible by default according to official docs?

**Answer:** **Gradle 9.0.0**.

**Q5.** For Gradle 8.10.2, which two flags should be declared explicitly?

**Answer:** `reproducibleFileOrder = true` and `preserveFileTimestamps = false`, typically via `tasks.withType(AbstractArchiveTask).configureEach`.

**Q6.** Which common tasks are covered by `AbstractArchiveTask`?

**Answer:** `Jar`, `Zip`, `Tar`, and archive task types extending it such as `War` and `Ear`; it does not automatically cover external ZIP writers.

**Q7.** What does `sameBytes=true` mean in `ArchiveVerifier`?

**Answer:** Both inspected archive files match **byte-for-byte**, including entries, metadata, and compressed bytes.

**Q8.** If `sameEntryOrder=true` and `sameEntryTimestamps=true`, is `sameBytes=true` guaranteed?

**Answer:** No. File contents, compression, permissions, extra fields, or manifest contents can still differ.

**Q9.** How do you avoid comparing two `UP-TO-DATE` runs without actually rebuilding?

**Answer:** Run two clean builds (or controlled re-execution), save the two artifacts separately, and compare bytes/hashes.

**Q10.** Why should snapshot archives be saved outside `build/` in the lab?

**Answer:** The `clean` task wipes build outputs; saving `first.jar` inside `build/` would delete it before `second.jar` is built.

**Q11.** What is the expected stdout of `demo.Main` after copying the resource to the classpath?

**Answer:**

```text
resource=mode=stable
Hello, reproducible archive!
```

**Q12.** Which API does Java `ArchiveVerifier` use to compare full bytes without loading entire ZIPs into RAM?

**Answer:** `Files.mismatch(Path, Path)`, which returns `-1` when two files are byte-for-byte identical.

**Q13.** Why should you avoid asserting `entries.sorted()` on ZIP entries?

**Answer:** Reproducible traversal does not promise global alphabetical sorting; `CopySpec`s, manifests, and directory entries follow their own structure, yet stay **stable** across builds.

**Q14.** What happens if the manifest sets `Build-Time: new Date()`?

**Answer:** `META-INF/MANIFEST.MF` contents change on every build; the JAR hash changes even when entry timestamps are normalized.

**Q15.** Why can identical `payload/alpha.txt` still differ in bytes between Windows and Linux?

**Answer:** `CRLF`/`LF` line endings or encodings may differ if checkout/filter policies are inconsistent.

**Q16.** Is file permission `0644` suitable for a shell script meant to execute directly after extraction?

**Answer:** No. Scripts require an execute bit, such as `0755`; normalize permissions according to file role.

**Q17.** From which Gradle version is `reproducibleFileTimestamp` available per newer API docs?

**Answer:** **Gradle 9.7.0**, marked incubating in current documentation; do not use it in Gradle 8.10.2.

**Q18.** Which unit does `SOURCE_DATE_EPOCH` normally use, and which unit does Gradle's `reproducibleFileTimestamp` expect?

**Answer:** `SOURCE_DATE_EPOCH` uses **seconds** since the Unix epoch, whereas the Gradle property expects **milliseconds**.

**Q19.** If an external plugin generates a ZIP via its own CLI, does `tasks.withType(AbstractArchiveTask)` adjust that ZIP?

**Answer:** No. Inspect the actual archive-producing task/CLI and configure reproducibility in that tool.

**Q20.** Why can two machines using the exact same Gradle Wrapper still produce different checksums?

**Answer:** JDK/compiler, dependency bytes, source line endings, permissions, locale, ZIP compression implementation, generated data, or environment can still differ.

**Q21.** Does a reproducible archive automatically fix `Instant.now()` inside a generated resource?

**Answer:** No. Archive flags do not alter file contents; fix the generator or release metadata policy.

**Q22.** Should you set `duplicatesStrategy=EXCLUDE` to silence errors without inspecting colliding sources?

**Answer:** No. That can mask a packaging conflict; understand the sources and choose an explicit policy, typically failing on unexpected duplicates.

**Q23.** In a multi-project build, does placing these flags in root `build.gradle` ensure every subproject's `Jar`/`Zip` inherits them?

**Answer:** Not automatically. Configure per project or via a convention plugin applied to the target modules.

**Q24.** Should you modify a signed JAR/ZIP post-build to overwrite timestamps before publishing?

**Answer:** Never arbitrarily. Modifying bytes can invalidate signatures and provenance; fix reproducibility in the build and signing pipeline itself.

**Q25.** If `first.jar` and `second.jar` report `sameBytes=true`, what does that prove and what does it not prove?

**Answer:** It proves **the two tested files are byte-identical**. It does not prove every machine, time, OS, plugin, or JDK produces identical bytes unless tested across those environments.

## 27. Official References

- [Gradle — Working With Files: Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html): order/timestamp/permission mechanisms for archive tasks, version differences, `CopySpec`, and newer options.
- [Gradle — Upgrading to 9.0: Reproducible Archive Tasks](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html): default changes from Gradle 9.0.0 and how to opt out.
- [Gradle — AbstractArchiveTask API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/bundling/AbstractArchiveTask.html): `preserveFileTimestamps`, `reproducibleFileOrder`, `reproducibleFileTimestamp`, and semantics.
- [Gradle — Zip DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.Zip.html): destination, archive name, `CopySpec`, compression, and Zip64.
- [Gradle — Jar DSL](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html): JAR manifest, `CopySpec`, timestamp/order flags.
- [Gradle — Best Practices: Build Output Should Be Byte-for-Byte Reproducible](https://docs.gradle.org/current/userguide/best_practices_security.html): compiler/toolchain, timestamps, ordering, and supply-chain rationale.
- [Gradle — Working with Files: Permissions](https://docs.gradle.org/current/userguide/working_with_files.html#sec:file_permissions): `filePermissions`, `dirPermissions`, Unix modes, and copy/archive impact.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `processResources`, `jar`, source sets, and outputs.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): pinning the Java compiler/version used by the build.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): input/output tracking and up-to-date checks.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): why reproducible outputs benefit caching.
- [Reproducible Builds](https://reproducible-builds.org/docs/): principles of reproducible software artifacts, build time, and metadata.

**Conclusion:** To keep archives stable, **fix file traversal order** (`reproducibleFileOrder=true`) and **normalize entry timestamps** (`preserveFileTimestamps=false`); in Gradle 9.0+ these are defaults alongside stable permissions, while Gradle 8.x should declare them explicitly. Yet a build is only truly reproducible when **source contents, generated files, manifests, permissions, toolchains, dependencies, and packaging tools** are also controlled. Verify with **two clean builds and byte/hash comparisons**—never rely merely on `BUILD SUCCESSFUL`, the external JAR file's filesystem `mtime`, or two flags placed on a task that does not actually build the final artifact.