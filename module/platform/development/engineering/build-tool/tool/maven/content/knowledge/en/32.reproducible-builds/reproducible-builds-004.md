# `project.build.outputTimestamp` and Time Metadata in Maven Archives

## 1. The Problem: Identical Source Code Yet Different JAR Checksums

In Maven **reproducible builds**, a common scenario is that the same Git commit, the same `mvn clean package` command, and the same Java application produce two `.jar` files with **different SHA-256 hashes**.

Not every change comes from bytecode or logic. A JAR is a **ZIP archive**, where each entry carries metadata such as name, contents, size, modification time, and format attributes. If the packaging plugin uses the **current wall-clock time** as the timestamp for entries, two archives built minutes apart can differ **in metadata bytes** even though the `App.class` inside is identical.

Maven provides the property:

```xml
<project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
```

Packaging plugins that support reproducible archives, such as an appropriate version of Maven JAR Plugin, use this value to **stabilize entry timestamps inside the archive** instead of stamping arbitrary build times.

This is **one part** of a reproducible build, not a magic switch that makes every Java artifact identical. If sources, dependencies, compilers, encodings, generated resources, or manifests differ, the same `outputTimestamp` can still yield JARs with different checksums.

### Lesson Objectives

After studying this lesson, you will be able to:

1. Distinguish the **on-disk modification time** of the JAR file from **individual ZIP/JAR entry timestamps** and **time strings embedded inside file contents**.
2. Understand `project.build.outputTimestamp`, ISO 8601 formats, and Unix epoch seconds accurately.
3. Configure Maven JAR Plugin to produce archives with stable time metadata.
4. Run a Java 17 + JUnit 5 project with source code, resources, tests, and a tool to inspect ZIP entries.
5. Build twice and compare SHA-256/byte-for-byte, rather than only looking at `BUILD SUCCESS`.
6. Know why a fixed timestamp is **necessary but not sufficient** and how to handle other sources of nondeterminism.
7. Design reproducibility checks for CI, multi-module Maven builds, and release processes.

## 2. How Is a "Reproducible Build" Defined?

A build is called **reproducible** when the same source, same conditions/toolchain, and same build instructions produce **byte-for-byte identical artifacts**, enabling independent verification by another party.

Three levels must be distinguished:

| Level | What Is Verified? | Is Reproducibility Proven? |
| --- | --- | --- |
| **Compile/test pass** | Code works in the current environment | **No** |
| **Two JARs with same name/size** | Filename and size did not change | **No** |
| **Two JARs with same SHA-256** | Both output files have overwhelming probability of identical bytes; use `cmp` to confirm | Evidence for **the two builds tested** |
| **Independent rebuild in another environment with matching bytes** | Reproducibility can be independently verified | Stronger evidence |

**Matching SHA-256 hashes across two builds on the same machine do not prove every environment will produce identical bytes.** Dependencies on username, workspace path, timezone, JDK vendor/version, or OS may exist that a same-machine test fails to expose.

Reproducibility is valuable because it helps:

- Verify that a released artifact matches the published source.
- Detect the impact of uncontrolled toolchains, caches, or generated files.
- Increase trust in the software supply chain and incident investigations.
- Compare artifacts across CI runners or between a developer's build and an auditor's build.
- Prevent binaries from differing solely because of packaging date and time.

**Do not equate reproducibility with absolute security.** Two byte-identical artifacts can still share the same bugs or vulnerabilities. Testing, dependency/SBOM scanning, provenance, and code review are still needed alongside comparison.

## 3. Multiple Kinds of "Timestamps" Exist in One Build

This is the core concept of this lesson. Look at the diagram:

```text
source file App.java
  |  filesystem mtime (when saved/checked out)
  v
javac -> target/classes/dev/course/App.class
  |  filesystem mtime of .class (typically compile time)
  v
Maven JAR Plugin
  |  reads project.build.outputTimestamp
  |  packages ZIP entries:
  |    META-INF/MANIFEST.MF          -> ZIP entry timestamp
  |    dev/course/App.class         -> ZIP entry timestamp
  |    banner.txt                   -> ZIP entry timestamp
  v
target/repro-archive-lab-1.0.0.jar
  |
  +-- filesystem mtime of the JAR file on disk
  +-- ZIP entry timestamps inside the JAR
  +-- manifest/resource contents (may contain date/time text)
```

**Three layers must be separated:**

### 3.1. Filesystem Modification Time (mtime)

This is OS metadata for the **outer JAR file** or files under `src/` and `target/classes/`. When Maven recreates the JAR, `ls -l`, `stat`, File Explorer, or PowerShell may show a new mtime. That **does not prove the JAR bytes differ**.

A build can produce two JAR files with:
- **Identical** SHA-256.
- **Different** write times on disk.

The outer file's mtime is **not necessarily stored inside the JAR's own payload**.

### 3.2. ZIP/JAR Entry Timestamp

A JAR is a ZIP container. Each entry (file or directory inside the ZIP) has metadata, including a modification timestamp. Maven JAR Plugin supports `outputTimestamp` to control the **time of archive entries**.

Example:

```text
META-INF/
META-INF/MANIFEST.MF
dev/course/App.class
dev/course/Greeting.class
banner.txt
```

Changing a single metadata byte of an entry can **change the checksum of the entire JAR** even though the code content is unchanged. This is why two JARs created at different times commonly differ if packaging does not normalize timestamps.

### 3.3. Date and Time Inside File Content

A resource or manifest may contain text:

```properties
build.time=2026-11-10T09:15:00Z
build.user=builder-123
```

If these are generated from `Instant.now()`, environment, or current date, **`outputTimestamp` does not automatically alter this text content**. It only controls archive metadata for plugins that support it.

If `banner.txt` is filtered via resource filtering to include the current date/time on every run, the bytes **inside the entry** still differ despite fixed metadata timestamps. Fix the generator/filtering or use a reproducible value from source/release metadata.

## 4. Syntax and Meaning of `project.build.outputTimestamp`

Modern Maven/packaging plugins accept timestamp formats such as:

### 4.1. ISO 8601 with Explicit Timezone

```xml
<properties>
    <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

`Z` denotes UTC. ISO 8601 with a valid offset can be used, though UTC reduces confusion across developers in different timezones.

**Do not choose the time of each CI run** if the goal is for builds of the same source to produce identical bytes. Use a **stable point tied to the source/release**.

### 4.2. Unix Epoch Seconds

The same point in time can also be written:

```xml
<properties>
    <project.build.outputTimestamp>1735689600</project.build.outputTimestamp>
</properties>
```

The value **1735689600** is the number of **seconds** from `1970-01-01T00:00:00Z` to `2025-01-01T00:00:00Z`.

**Seconds, not milliseconds.** Do not replace it with `1735689600000` thinking it represents the same instant; that number is milliseconds and violates the required epoch-seconds format.

### 4.3. Formats to Avoid

```text
Avoid:
  2025-01-01                (date only, missing offset-time)
  01/01/2025                (locale-dependent, invalid ISO offset)
  now                       (not a stable timestamp)
  1735689600000             (milliseconds instead of epoch seconds)
  2025-01-01T00:00:00       (missing UTC offset)
```

Maven plugins/Archiver can fail parsing invalid values. **Do not turn a timestamp parse error into "0 violations" or a false passing build.** Fix the configuration properly.

### 4.4. `SOURCE_DATE_EPOCH` and Timestamp Origins

The Reproducible Builds project proposes the `SOURCE_DATE_EPOCH` environment variable, an integer number of Unix UTC seconds tied to the source. If CI has a stable value, it can map:

```xml
<properties>
    <project.build.outputTimestamp>${env.SOURCE_DATE_EPOCH}</project.build.outputTimestamp>
</properties>
```

**Condition:** CI must set this variable before Maven runs. If the variable is absent or not a valid integer, behavior depends on interpolation/plugin and may error.

The easiest approach for this lesson is a **fixed timestamp directly in the POM**. In production, pick a reproducible source commit/release timestamp rather than running `date +%s` on **every build**.

Some versions of Maven Archiver fall back to `SOURCE_DATE_EPOCH` when the property is unconfigured. That is **archiver-version-dependent behavior**, not a reason to skip checking the project's effective property and plugin versions.

## 5. Maven Core and Plugin Versions: Environment-Specific Configuration

**Maven core is not the only component governing reproducible archives.** Much packaging occurs inside Maven plugins. Per official Maven docs, a project on Maven 3.9.x can enable this via `project.build.outputTimestamp` and supporting plugin versions.

Note a change over time:

- **Maven 3.9.x:** declare the property explicitly in the POM/parent to make intent clear and avoid relying on defaults.
- **Maven 3.10.0 and newer:** Maven Super POM provides a default `project.build.outputTimestamp`, enabling reproducible-build mode by default in core.
- **Maven 4.0.0-beta-5 and newer** also have corresponding defaults per Maven guidance.
- **Even with core defaults enabled, outdated plugins or non-deterministic generated content will still cause artifact bytes to differ.**

In other words: **"newer Maven" does not equal "every artifact is always reproducible".** Maven JAR Plugin, Source Plugin, WAR Plugin, Shade Plugin, Assembly Plugin, Spring Boot Maven Plugin, or custom packaging plugins must each be verified for version and configuration.

In the example below, we pin **maven-jar-plugin:3.4.2**, a version supporting the `outputTimestamp` parameter (feature introduced in JAR Plugin 3.2.0).

## 6. Runnable Example: Java 17 Project Producing a Fixed-Timestamp JAR

Self-contained lab with complete POM, Java source, resource, JUnit tests, and a Java utility to inspect entry timestamps.

### 6.1. Directory Tree

```text
repro-archive-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/dev/course/
│   │   │   ├── Greeting.java
│   │   │   ├── App.java
│   │   │   └── ArchiveInspector.java
│   │   └── resources/
│   │       └── banner.txt
│   └── test/
│       └── java/dev/course/
│           └── GreetingTest.java
└── target/                 (created by Maven after build)
```

Requirements: JDK **17+**, Maven 3.9.x or newer, ability to download plugins/JUnit from a repository (if not already in the local cache).

### 6.2. Complete `pom.xml`

Create `repro-archive-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>repro-archive-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this POM suitable?**

- `project.build.outputTimestamp` is explicitly declared and fixed.
- Maven JAR Plugin 3.4.2 reads `${project.build.outputTimestamp}` by default for the `outputTimestamp` parameter. **No custom execution is needed to "re-enable" the `jar` goal**: the `packaging=jar` lifecycle already invokes `jar:jar`.
- Compiler pins Java release 17; Resources Plugin 3.3.1 and Surefire/JAR Plugin have explicit versions.
- `project.build.sourceEncoding=UTF-8` prevents decoding mismatches on Unicode resources/sources.
- JUnit Jupiter is in `test` scope only; the main app has no runtime dependencies beyond the JDK.
- The POM does not create an executable fat JAR and does not set `Main-Class`; run via `java -cp target/classes`.
- There are **3 unit tests** to verify logic, independent of reproducibility measurements.

If you want to make explicit that JAR plugin uses the property, the following **optional** block goes inside the existing `maven-jar-plugin` `<plugin>` element:

```xml
<configuration>
    <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
</configuration>
```

In plugin 3.4.2, this configuration expresses the same intent as the default. **Do not duplicate `maven-jar-plugin` as two separate tags inside `<plugins>`** just to add `<configuration>`; add it to the existing plugin element.

### 6.3. `Greeting.java`

Create `src/main/java/dev/course/Greeting.java`:

```java
package dev.course;

public final class Greeting {
    private Greeting() {
    }

    public static String say(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Tên không hợp lệ");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

This class does not read clocks, process environment, filesystem, or random state. Identical inputs produce identical outputs, which is helpful when demonstrating build reproducibility.

### 6.4. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("APP: " + Greeting.say(" Maven "));
    }
}
```

**Exact** stdout line:

```text
APP: Xin chào, Maven!
```

### 6.5. `ArchiveInspector.java` — Viewing Entry Timestamps

Create `src/main/java/dev/course/ArchiveInspector.java`:

```java
package dev.course;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class ArchiveInspector {
    private ArchiveInspector() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ArchiveInspector <path-to-jar>");
        }

        Path jarPath = Path.of(args[0]);

        try (ZipFile zip = new ZipFile(jarPath.toFile())) {
            zip.stream()
                .filter(entry ->
                    entry.getName().equals("META-INF/MANIFEST.MF") ||
                    entry.getName().equals("dev/course/App.class") ||
                    entry.getName().equals("banner.txt"))
                .sorted(Comparator.comparing(ZipEntry::getName))
                .forEach(entry -> {
                    var time = entry.getLastModifiedTime();
                    String printed = time == null
                            ? "(không có time field)"
                            : time.toString();
                    System.out.println(
                            entry.getName() + " => " + printed);
                });
        }
    }
}
```

Meaning:

- `java.util.zip.ZipFile` reads **entries inside the archive** without executing code in the JAR.
- `ZipEntry.getLastModifiedTime()` returns each entry's metadata modification time as a `FileTime`.
- `getName()` is only the entry name; `getLastModifiedTime()` is **not the mtime of the outer JAR file**.
- The code prints only three key entries sorted by name to avoid noise.
- Timestamps are decoded by the JVM from ZIP metadata; display formatting in external tools may use local timezones/formatting. Therefore, **the artifact hash remains the byte-for-byte criterion**.

Do not claim this program "verifies the entire archive is reproducible" simply because three timestamp lines match; it is a **metadata diagnostic tool**, while all other bytes must be compared separately.

### 6.6. `banner.txt`

Create `src/main/resources/banner.txt` containing exactly the following content, ending with a newline:

```text
Maven reproducible archive lab
```

This normal resource is copied by Maven Resources Plugin into `target/classes/banner.txt`, then packaged into the JAR.

**Do not enable resource filtering using the current date** in this example; adding `build.timestamp=...` generated from the system clock can cause hashes to differ even with fixed ZIP entry times.

### 6.7. `GreetingTest.java`

Create `src/test/java/dev/course/GreetingTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void trimsWhitespace() {
        assertEquals("Xin chào, Maven!",
                Greeting.say(" Maven "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.say("   "));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.say(null));
    }
}
```

There are **3 JUnit Jupiter tests**: trimming whitespace, rejecting blank strings, and rejecting null. They do not write files or generate random data, minimizing extra variables in the lab.

## 7. First Build: Verifying Functionality and ZIP Entries

From the `repro-archive-lab` directory, run:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.course.App
```

With a valid JDK/Maven/dependencies, Maven compiles Java 17, runs 3 tests, builds the JAR, and reports build success.

Abbreviated log milestone:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

These are markers in the Maven output, **not a verbatim transcript** of the log.

Application stdout:

```text
APP: Xin chào, Maven!
```

The JAR is created at:

```text
target/repro-archive-lab-1.0.0.jar
```

Inspect entry names:

```bash
jar tf target/repro-archive-lab-1.0.0.jar
```

In the list you should see `META-INF/MANIFEST.MF`, `dev/course/Greeting.class`, `dev/course/App.class`, `dev/course/ArchiveInspector.class`, `banner.txt`, along with Maven metadata that may be generated.

**Note:** `jar tf` only lists entry names; it is **not** a tool to compare entry timestamps. Use `jar tvf` or `ArchiveInspector` to inspect times:

```bash
jar tvf target/repro-archive-lab-1.0.0.jar
java -cp target/classes dev.course.ArchiveInspector target/repro-archive-lab-1.0.0.jar
```

Three entries printed by the inspector sorted by name:

```text
META-INF/MANIFEST.MF => <timestamp displayed by JVM>
banner.txt => <timestamp displayed by JVM>
dev/course/App.class => <timestamp displayed by JVM>
```

The `<timestamp displayed by JVM>` strings **are annotations**, not literal program stdout. Observe the real output and verify whether timestamps stay stable across two builds.

**Do not confuse timezones:** `jar tvf` may format date-time values in the local timezone. An entry with the same normalized instant can still display differently across two machines using different tools. Hashes confirm archive bytes.

## 8. Building Twice: Checking SHA-256 and Byte-for-Byte

This is the most important test.

### 8.1. On Bash/zsh (Linux/macOS)

From `repro-archive-lab`:

```bash
mvn -B -ntp clean package
cp target/repro-archive-lab-1.0.0.jar ../reference.jar
sha256sum ../reference.jar

sleep 3

mvn -B -ntp clean package
sha256sum ../reference.jar target/repro-archive-lab-1.0.0.jar
cmp ../reference.jar target/repro-archive-lab-1.0.0.jar
```

Interpretation:

- The first build creates the JAR and copies it outside `target/` so `clean` does not delete it.
- `sleep 3` merely spaces the two builds in wall-clock time without affecting the fixed `outputTimestamp`.
- The second `clean package` builds a fresh JAR.
- `sha256sum` lists both hashes. **If both match**, the two artifacts share the same hash.
- `cmp` prints nothing when the files match and returns exit code 0; if they differ, it reports the offset/difference and returns non-zero.

**Bash/macOS note:** some macOS systems have `shasum -a 256` instead of `sha256sum`. In that case use:

```bash
shasum -a 256 ../reference.jar target/repro-archive-lab-1.0.0.jar
```

No "fixed expected hash" is printed in this doc: actual SHA-256 depends on bytes of plugins, bytecode, versions, and file contents, and must be computed from the built artifact.

### 8.2. On Windows PowerShell

Run from `repro-archive-lab`:

```powershell
mvn -B -ntp clean package
Copy-Item target\repro-archive-lab-1.0.0.jar ..\reference.jar

Start-Sleep -Seconds 3

mvn -B -ntp clean package
Get-FileHash ..\reference.jar -Algorithm SHA256
Get-FileHash target\repro-archive-lab-1.0.0.jar -Algorithm SHA256
```

Both `Hash` values in PowerShell should match if the artifacts are reproducible in the current environment. To compare exact bytes via .NET:

```powershell
$first = [System.IO.File]::ReadAllBytes((Resolve-Path ..\reference.jar))
$second = [System.IO.File]::ReadAllBytes((Resolve-Path target\repro-archive-lab-1.0.0.jar))
[System.Linq.Enumerable]::SequenceEqual[byte]($first, $second)
```

Expected to print `True` when the files have identical bytes. For huge JARs, reading entire files into RAM is suboptimal; SHA-256 is sufficient for the lab, or use a stream-based diff tool.

### 8.3. Why Is `clean` Needed?

If you only invoke `mvn package` repeatedly, the JAR plugin or other plugins may **skip recreating the artifact** when inputs are unchanged. Matching hashes when the plugin did not actually re-run **do not prove timestamps are normalized**. Running `mvn clean package` deletes `target/` before each new build, creating a more reliable test.

Still, **`clean` does not clear the Maven local repository cache**. The same machine may use the same dependencies and toolchain. For a stronger independent check, run in separate, explicitly managed workspaces/containers/runners.

## 9. Intentionally Testing `outputTimestamp` Changes

Keep the source identical, but override the property on the Maven CLI to alter only the **archive entry timestamp**.

### 9.1. Running from the Original POM with Timestamp A

```bash
mvn -B -ntp clean package "-Dproject.build.outputTimestamp=2025-01-01T00:00:00Z"
```

Save the result outside `target/`:

```bash
cp target/repro-archive-lab-1.0.0.jar ../timestamp-A.jar
```

### 9.2. Building with Timestamp B

```bash
mvn -B -ntp clean package "-Dproject.build.outputTimestamp=2025-01-02T00:00:00Z"
```

Save:

```bash
cp target/repro-archive-lab-1.0.0.jar ../timestamp-B.jar
sha256sum ../timestamp-A.jar ../timestamp-B.jar
```

Unless another build step overrides the timestamp policy, **the two ZIP archives typically differ in bytes** because internal timestamps changed; inspect using `jar tvf` or `ArchiveInspector`.

We cannot promise exact hashes or that every entry always gets a new timestamp in every plugin/format. The experiment's goal is to make clear **how a timestamp input affects bytes even when code is identical**.

### 9.3. Rebuilding with Timestamp A

```bash
mvn -B -ntp clean package "-Dproject.build.outputTimestamp=2025-01-01T00:00:00Z"
sha256sum ../timestamp-A.jar target/repro-archive-lab-1.0.0.jar
```

The hash is expected to return to Timestamp A's value when the rest of the build is deterministic. **The same JDK/compiler/plugin/config is required**; if the environment changed or source was edited, do not attribute failures to the timestamp.

On Windows, PowerShell uses the same argument string `"-Dproject.build.outputTimestamp=..."`, replacing `cp` with `Copy-Item` and `sha256sum` with `Get-FileHash` as shown earlier.

## 10. ZIP Metadata: Details Handled by the Timestamp Property

A ZIP entry can contain:

- Entry name, e.g., `dev/course/App.class`.
- Compressed payload data.
- Compression method and compressed/uncompressed size.
- CRC of the entry data.
- Modification time in the ZIP header.
- Extra fields (which may hold extended time metadata).
- External attributes/mode, permission bits.
- Entry ordering in the central directory.
- Fields and metadata specific to the packaging tool.

**`project.build.outputTimestamp` mainly targets archive entry timestamps for supporting plugins**. It does not mean every ZIP field will match across tools of different versions.

### 10.1. ZIP Format Limitations

Classic ZIP uses MS-DOS-style time fields; these have range limits and **resolution typically of 2 seconds**, not exact milliseconds. Some implementations use ZIP extra fields with extended timestamps.

Consequences:

- Avoid choosing timestamps too far outside valid format/plugin bounds.
- When comparing output across different ZIP programs, inspect extended fields, timezone interpretation, and entry ordering.
- An ISO 8601 value with odd seconds may be represented/rounded differently across tools; in basic guides, pick a clear UTC timestamp with even seconds such as `2025-01-01T00:00:00Z`.
- Do not conclude byte-level reproducibility based solely on date strings shown in File Explorer/`unzip` listings.

### 10.2. Directories Are Also ZIP Entries

A JAR can contain entries for directories such as `META-INF/` and `dev/course/`. If a plugin only fixes timestamps for files without normalizing directory entries, the JAR still risks checksum differences.

Maven Archiver and plugins with reproducible modes are designed to handle relevant archive metadata; however, when using **custom ZIP tasks or older plugins**, check directory entries, manifests, and plugin-generated files as well.

### 10.3. Why Can a Few Seconds' Difference Change the Checksum?

ZIP headers store encoded timestamps in bit fields. Even a single byte change alters the SHA-256 of the whole archive, even though each entry's CRC and payload contents remain identical.

This is the difference between:

- **Same program behavior** (same console output).
- **Same class bytecode** (potentially identical).
- **Same full JAR bytes** (requires both archive metadata and contents to match).

For independently verifiable releases, you must care about **the third level**.

## 11. Manifest, `pom.properties`, and Plugin-Generated Metadata

A JAR typically contains:

```text
META-INF/
META-INF/MANIFEST.MF
META-INF/maven/dev.course/repro-archive-lab/pom.xml
META-INF/maven/dev.course/repro-archive-lab/pom.properties
dev/course/App.class
dev/course/Greeting.class
dev/course/ArchiveInspector.class
banner.txt
```

These components have two time layers:

1. **ZIP entry timestamp** of `META-INF/MANIFEST.MF` or `pom.properties` itself.
2. **Text/byte content** of the manifest or generated metadata.

`outputTimestamp` helps stabilize the first layer. It **does not automatically strip fields** such as `Build-Time: 2026-...`, timestamps in generated resources, or compiler/vendor info in the manifest if another plugin injects them into the **contents**.

### 11.1. Inspecting the Manifest

```bash
unzip -p target/repro-archive-lab-1.0.0.jar META-INF/MANIFEST.MF
```

If `unzip` is unavailable, you can use the JDK:

```bash
jar xf target/repro-archive-lab-1.0.0.jar META-INF/MANIFEST.MF
```

The `jar xf` command extracts into the current working directory, having the **side effect of creating `META-INF/MANIFEST.MF`**. Only run this in an appropriate/empty lab directory so you do not overwrite files unintentionally. When only reading in CI, prefer a read-only ZIP tool or the Java `JarFile` API.

### 11.2. Manifest Fields Can Differ Across JDK Versions

Some versions of Maven Archiver write fields such as `Build-Jdk-Spec` or `Created-By`. If built with JDK 17 vs. JDK 21, manifest contents or `.class` bytecode may differ, even when `maven.compiler.release` is set to 17.

**`--release 17` does not mean JDK 21 produces the exact same bytes as JDK 17.** That flag limits API/language targets, not promising byte-for-byte identity across compiler versions.

How to check: print `mvn -version` and `java -version` in both environments, and compare manifest contents and class bytes before blaming every discrepancy on ZIP timestamps.

### 11.3. Maven Metadata Is Not a Build Timestamp

A Maven repository's `maven-metadata.xml` is repository versioning/snapshot metadata. It is distinct from `META-INF/MANIFEST.MF` inside the JAR and is not fixed merely by `project.build.outputTimestamp`.

If a repo publishes timestamped snapshots, the **timestamp/build number in the repository filename/metadata** can change per deploy even if the inside of the JAR is packaged reproducibly. Distinguish:

- **Artifact payload bytes** (the JAR ZIP).
- **Repository object key/filename/version metadata**.
- **Server upload reception time**.
- **Filesystem mtime of the downloaded file**.

A reproducible release artifact does not require the repository server to record the same upload time on every attempt.

## 12. Non-Reproducible Sources That `outputTimestamp` Does Not Fix

Common causes:

| Source of Variance | Example | How to Check/Mitigate |
| --- | --- | --- |
| **Generated code content** | Generating a class with `Instant.now()` each build | Replace with stable version/SCM revision |
| **Resource filtering** | `build.time=${maven.build.timestamp}` | Remove current time; use stable source date |
| **Different JDK/compiler** | JDK 17 vs. JDK 21, different vendor/version | Pin JDK/toolchain, compare classes/manifest |
| **Different Maven plugin version** | Jar 3.x vs. older version | Pin versions, audit buildplan |
| **Dependency range/SNAPSHOT** | Library updated between builds | Use fixed released versions; manage checksums |
| **OS newlines** | CRLF on Windows vs. LF on Unix | Configure encoding/line endings, `.gitattributes` |
| **Locale/timezone** | Generator formats dates in default locale | Use UTC/`Locale.ROOT` when generating content |
| **Filesystem paths** | Embedding `/home/user/project` in generated source | Use relative paths or omit absolute paths |
| **Username/hostname** | Manifest `Built-By: alice` | Remove or normalize field |
| **Random IDs** | Generating UUIDs in source/resources | Use stable, deterministic identifiers |
| **Archive entry ordering** | Nondeterministic HashMap/Set iteration | Plugin normalizes ordering or sort inputs |
| **Permissions/external attrs** | ZIP entry mode differs on Windows/Linux | Use plugins supporting stable metadata |
| **Compression/ZIP implementation** | Different compression library/level | Pin plugin+archiver implementations |
| **Generated source timestamps** | Annotation processor writes current time | Configure processor or patch generator |
| **SCM checkout semantics** | Dirty working tree/different untracked files | Build from clean commit/tag with exclusions |
| **Multi-module outputs** | Module A built from cache with different content | Build reactor consistently, aligned versions |
| **Profiles/environment** | `-Pprod` vs. `-Pdev` | Pin profiles, CLI args, env |
| **Secrets injection** | Copying tokens/keys into resources | Do not package secrets into binaries; use runtime secret stores |
| **Native binaries** | JNI/Graal/native compiler emits metadata | Inspect native toolchain separately |
| **Source/javadoc artifacts** | Sources JAR still uses current timestamp | Upgrade source/javadoc/assembly plugins supporting `outputTimestamp` |

Key point: **having the same source by commit name is not enough if build dependencies/plugin binaries resolve differently**. A dependency version range or SNAPSHOT can alter contents even while the POM stays unchanged.

Per Maven guidance, run `artifact:check-buildplan` to scan build plugins against known reproducibility issues. This is an audit step, **not proof that artifact bytes match**.

## 13. Source JAR, Javadoc JAR, WAR, EAR, Shade, and Spring Boot

The lab builds an **ordinary JAR**, while real projects have many archive types.

### 13.1. Source JAR

Maven Source Plugin supports the `outputTimestamp` parameter and defaults to `project.build.outputTimestamp` in compatible versions. When a project attaches `-sources.jar`, it is also a ZIP archive requiring stable entry timestamps.

Plugin snippet (place inside `<build><plugins>`; this is **not a standalone POM**):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <phase>package</phase>
            <goals>
                <goal>jar-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Separately verify hashes of `target/repro-archive-lab-1.0.0-sources.jar` if adding this snippet. **A reproducible main JAR does not prove the sources JAR is also reproducible.**

### 13.2. Javadoc JAR

Javadoc tools can generate HTML with metadata/formatting dependent on the JDK and options. Packaging a Javadoc JAR still requires normalizing archive timestamps, and **HTML content must be deterministic**. Pin JDK and Maven Javadoc Plugin versions, and check timestamp-related options in the actual toolchain used.

### 13.3. WAR, EAR, Assembly ZIP, and Shaded/Fat JARs

These plugins package many files, depend on third-party archives, and create special resources/manifests/indexes. Verify:
- The plugin version supports reproducible output.
- Whether it uses `project.build.outputTimestamp` directly or via its own configuration.
- Whether entry ordering is stable.
- Whether it embeds build time or filesystem metadata.
- Whether it unpacks/repacks dependencies with their own timestamps.
- Whether both the main archive and attached artifacts match across two builds.

**Do not mechanically copy Maven JAR Plugin config to Spring Boot `repackage` or Shade Plugin and assume it works.** Each plugin has its own parameters/version policy; consult the corresponding plugin docs.

### 13.4. Maven Release Plugin and Timestamps

Per the official Reproducible Builds guide, Maven Release Plugin starting from **3.0.0-M1** can **automatically update `project.build.outputTimestamp` in the release commit** at the same time it bumps versions.

This enables a strategy:
- SNAPSHOT builds use timestamps per branch/source policy.
- When preparing a release, the release plugin updates a stable timestamp into the POM of the tagged commit.
- Verifiers check out **that exact tag** and use the timestamp in the POM, rather than the actual rebuild time.

This is a mechanism for **locking a fixed milestone in release source**, not continually updating the timestamp on every CI run. If using custom release tooling, design an equivalent property update or use a stable source commit timestamp.

## 14. Using Maven Artifact Plugin to Compare Artifacts

Manual SHA-256 checks are useful, and Maven also has goals dedicated to reproducible builds.

### 14.1. Checking the Plugin Buildplan

```bash
mvn org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

This goal analyzes the buildplan to detect plugins/versions with known reproducible build issues. It is a **static check of the build configuration**, not a comparison of two newly built JAR files.

### 14.2. Comparing the Current Artifact Against an Installed Copy

From the lab project:

```bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

Meaning:

1. `clean install` builds the artifact and installs it into the local repository as a reference.
2. The second `clean verify` builds fresh output from the same source.
3. `artifact:compare` compares the output against the installed reference (or configured reference repository), producing a summary/diagnostics.

**Note:** comparing against an artifact installed in the same local repository is a **local** check, not an independent rebuild by a third party. Maven Artifact Plugin has parameters such as `referenceRepo` or `-Dreference.repo=...` to compare against an appropriate reference repository.

You may run:

```bash
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare -Dreference.repo=central
```

only when **that GAV actually exists on Central**; the lab project `dev.course:repro-archive-lab:1.0.0` is unpublished, so no reference will be found. Do not use Central as a reference for artifacts that have never been uploaded.

### 14.3. When Checksums Do Not Match

Systematic investigation steps:

1. Verify the reference file and current file have the **same GAV and exact version bytes**.
2. Run `mvn -version`/`java -version`, and compare JDK/Maven/plugins, OS, and profiles.
3. Use `jar tf` to compare entry names/order.
4. Use `jar tvf` or `ArchiveInspector` to inspect entry timestamps.
5. Compare `META-INF/MANIFEST.MF` and `pom.properties`.
6. Extract both JARs into **two separate empty directories**, and compare entry payload contents and file lists.
7. If differences remain, use `diffoscope` or an equivalent binary/archive diff tool to find byte-level differences.
8. Identify **which plugin/generator created the differing file**; fix at the source, then rerun two fresh builds.

Example with `diffoscope` installed:

```bash
diffoscope ../reference.jar target/repro-archive-lab-1.0.0.jar
```

This tool is not a required Maven plugin; it just helps inspect differences. Installing `diffoscope` is not required to complete the basic SHA-256 example.

## 15. Comparing Time Metadata and Actual Contents

To avoid flawed inferences, review several scenarios:

| Scenario | ZIP Entry Timestamp | File Payload Content | JAR SHA-256 |
| --- | --- | --- | --- |
| Same source, same `outputTimestamp`, same toolchain | Expected equal | Expected equal | **Likely equal**, must measure |
| Same source, different `outputTimestamp` | May differ | May match | Usually differs |
| Same `outputTimestamp`, generated resource uses `Instant.now()` | May match | Differs | Differs |
| Same `outputTimestamp`, different compiler JDK major | May match | Bytecode/manifest may differ | May differ |
| Same ZIP bytes, outer JAR file has different filesystem mtime | Equal | Equal | **Equal** |
| Same file size and filenames, different timestamps | Differs | May match | Differs |
| Two JARs with same SHA-256 yet `ls -l` shows different mtime | Equal | Equal | Equal |

**Do not use file size or Maven `BUILD SUCCESS` in place of SHA-256/byte comparison.** Even when displayed timestamps match, differences in manifest, file order, or class bytes will still cause checksums to differ.

## 16. CI/CD: Verifying Reproducibility with Evidence

A simple CI gate can build twice from the same checkout and compare hashes, provided **both runs actually produce fresh artifacts**.

Proposed flow:

```text
checkout fixed commit/tag
          |
          +-- verify JDK, Maven, plugins, sources, dependencies
          |
          +-- Build A: mvn clean package
          |      save JAR A outside target
          |
          +-- Build B: mvn clean package
          |      save JAR B
          |
          +-- compare SHA-256 and/or byte-for-byte
          |
          +-- match -> evidence for this CI environment
          |
          +-- mismatch -> inspect archive metadata and contents
```

Bash example on a CI runner (educational, running in this project's repo):

```bash
set -eu

mvn -B -ntp clean verify
cp target/repro-archive-lab-1.0.0.jar ../ci-reference.jar

mvn -B -ntp clean verify
cmp ../ci-reference.jar target/repro-archive-lab-1.0.0.jar

sha256sum ../ci-reference.jar target/repro-archive-lab-1.0.0.jar
```

Thus, if bytes differ, `cmp` returns non-zero and `set -e` fails the shell step. Do not add `|| true` to mask a mismatch when mandatory verification is required.

### 16.1. Stronger Scenario: Two Independent Environments

To prove external reproducibility:

- Check out the same source commit/tag into **two separate directories/workspaces**.
- Use Maven Wrapper or a controlled Maven version, and a controlled JDK toolchain.
- Use fixed dependency versions, avoiding mutable SNAPSHOTs and version ranges.
- Consider isolated Maven local repos to reduce risk from stale artifacts.
- Set locale/timezone/line endings per policy and record environment info.
- Build on independent runners/containers.
- Compare hashes of **all deliverable artifacts** (JAR, sources JAR, WAR, attached artifacts), not just one file.
- Analyze mismatches and update policy/tooling.

**A container does not automatically make a build reproducible.** Containers still depend on image digests, build tools, downloaded dependencies, and input files. Pinning images by digest and providing artifact checksums/provenance helps reduce uncertainty.

### 16.2. Do Not Use a Wall-Clock Timestamp as the Release Baseline

A bad strategy:

```xml
<project.build.outputTimestamp>${maven.build.timestamp}</project.build.outputTimestamp>
```

when `maven.build.timestamp` is computed from **each new Maven execution time**. Having the same source produce a new timestamp on every build defeats the goal.

Better strategies:
- A fixed value in the tagged release POM.
- A stable commit timestamp from SCM (of the exact commit being built), normalized to UTC.
- `SOURCE_DATE_EPOCH` supplied by CI from stable source/release metadata.
- An official release mechanism that updates the POM timestamp **once when cutting source**, not on every rebuild.

## 17. Frequently Asked Questions

**Q1. Does `outputTimestamp` change the JAR file's timestamp in File Explorer?**

No. It primarily controls timestamps of ZIP entries handled by supporting packaging plugins. The outer JAR's filesystem mtime can still reflect the last build time.

**Q2. Does the same `outputTimestamp` guarantee identical SHA-256?**

No. File contents, manifest, plugin versions, JDK, paths, locale, source archive, and entry ordering can all still differ.

**Q3. Why doesn't `jar tf` show timestamps?**

Because `jar tf` lists file/entry names. Use `jar tvf`, `ArchiveInspector`, or an appropriate ZIP inspector to view time metadata.

**Q4. Why is a UTC reference needed?**

To avoid ambiguous offset interpretations. Tools may display local timezones for the same instant, so comparing bytes/hashes remains more reliable than date formatting.

**Q5. Are ISO 8601 and Unix epoch seconds interchangeable?**

Yes, if representing the same instant and supported by the plugin version. For example, `2025-01-01T00:00:00Z` equals `1735689600` seconds. Do not use milliseconds.

**Q6. With Maven 3.10.0, is declaring the property in the POM still needed?**

Core 3.10.0 supplies a default reproducible `outputTimestamp`; declaring it explicitly is still helpful if you want a **fixed timestamp tied to source/release** or compatibility with Maven 3.9.x environments. Check effective POM and plugin versions.

**Q7. Does Maven JAR Plugin 3.4.2 already support `outputTimestamp`?**

Yes. The `outputTimestamp` parameter has been supported since JAR Plugin 3.2.0 and defaults to `${project.build.outputTimestamp}`.

**Q8. Why do builds of the same source differ on Windows and Linux?**

Common causes are line endings, paths, file permissions, and toolchain/environment. Fixed timestamps do not replace normalizing these factors.

**Q9. Do I need to delete `~/.m2/repository` before every test?**

Not necessarily, and never blindly. First run `clean` to rebuild outputs; when suspecting cache/dependency mismatches, use a controlled isolated local repo.

**Q10. Why can archive entry dates match while JAR bytes still differ?**

Because many fields exist beyond dates: manifest content, bytecode, ordering, compressed data, generated resources, file attributes.

**Q11. Does the `FileTime` printed by the Java Inspector always match the ISO string in the POM?**

Do not assert this universally across every ZIP encoder/JVM/timezone toolchain. It shows the metadata decoded by Java; a hash check confirms bit-for-bit output.

**Q12. If a Maven release has an automatic timestamp, can it still be reproducible?**

If the timestamp is locked into the **release tag POM** once, rebuilds from that exact tag can reuse that timestamp. If the timestamp changes on **every Maven run**, it does not meet the goal.

## 18. Exercises

1. Draw a diagram of the three time layers: source/output filesystem mtime, ZIP entry timestamp, text timestamp in manifest/resources.
2. Create the complete POM/Java source/resource/tests from the lesson and run `mvn clean verify`.
3. Run `java -cp target/classes dev.course.App` and verify exact stdout.
4. Inspect `META-INF/MANIFEST.MF` and `banner.txt`; explain how ZIP metadata differs from file contents.
5. Run `jar tf` and `jar tvf`; show why the two commands display different information.
6. Run `ArchiveInspector` and record the timestamps of the three ZIP entries.
7. Rebuild with `mvn clean package` after a few seconds; compare SHA-256 and bytes against the copied JAR.
8. Use epoch seconds `1735689600` instead of ISO; why is the same instant represented?
9. Override the timestamp to `2025-01-02T00:00:00Z`; observe entry timestamps and SHA-256.
10. Override back to `2025-01-01T00:00:00Z`; compare against reference A.
11. Why can a second `mvn package` without `clean` give false confidence when JAR Plugin skips rebuilding?
12. Change `Greeting.java` to print a different message while keeping the timestamp; does the checksum stay the same?
13. If a resource containing `Instant.now()` is generated at build time, does the timestamp property automatically fix those bytes?
14. Are JDK 17 and JDK 21 with `--release 17` guaranteed to produce identical bytecode/manifests?
15. Why must source JARs and Javadoc JARs be checked separately for reproducibility?
16. Run Maven Artifact Plugin `check-buildplan` and explain what it checks and what it does not check.
17. Run `artifact:compare` against an installed reference; why is this not yet an independent rebuild?
18. Write a CI step with `cmp` that fails the build when artifacts differ.
19. Why do repository snapshot metadata timestamps differ from metadata inside the JAR?
20. When Maven 3.10+ sets `outputTimestamp` by default, what causes can still make artifacts non-reproducible?

## 19. Checklist Before Declaring an Archive Reproducible

- [ ] Source commit/tag is clearly defined and the working tree is clean.
- [ ] `project.build.outputTimestamp` is a stable ISO offset-time or epoch **seconds**.
- [ ] The timestamp value does not invoke `Instant.now()` on every build.
- [ ] Maven version and JDK/toolchain are controlled.
- [ ] Maven build plugins pin versions; JAR Plugin is new enough to support `outputTimestamp`.
- [ ] Resource/source encoding and line endings are normalized.
- [ ] No username, local paths, random IDs, or dynamic build times are embedded in bytecode/resources/manifest.
- [ ] No uncontrolled dependency version ranges/mutable snapshots are used.
- [ ] JAR entries including files/directories/manifest have stable timestamps.
- [ ] Used `mvn clean package` to genuinely rebuild **twice**.
- [ ] SHA-256 of both artifacts computed; bytes compared when needed.
- [ ] Filesystem mtime is not confused with archive entry timestamps.
- [ ] Inspected ZIP entry names/order and payloads if checksums mismatched.
- [ ] Main JAR and attached artifacts (`sources`/`javadoc`/war/zip) verified separately.
- [ ] For independent reproducibility, tested rebuilding in a different workspace/toolchain with clear policy.
- [ ] Comparison results, tool versions, and artifact checksums recorded for auditability.

## 20. Summary

**`project.build.outputTimestamp` is an input that fixes the time metadata of file/directory entries in archives created by supporting Maven plugins.** It does not directly alter the JAR file's disk write time, does not automatically rewrite date strings embedded in manifests/resources, and does not guarantee every plugin/toolchain is deterministic.

With Maven JAR Plugin 3.4.2, configuring:

```xml
<project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
```

stabilizes ZIP entry timestamps inside the JAR. The Java 17 example includes **3 unit tests**, a program printing **`APP: Xin chào, Maven!`**, a resource file, and `ArchiveInspector` to inspect archive entry times. Building twice with `clean` and comparing SHA-256/bytes provides real verification.

Mindset to remember:

> **Reproducible build = controlled inputs/source/toolchain + packaging tools producing stable metadata + verifying byte-for-byte identical artifacts.** Fixing `outputTimestamp` solves just one of many causes of divergence.

## 21. Official References

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven JAR Plugin — jar:jar parameters, outputTimestamp](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven — Maven 3.10.0 Release Notes](https://maven.apache.org/docs/3.10.0/release-notes.html)
- [Apache Maven Artifact Plugin — artifact:compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Apache Maven Artifact Plugin — Plugin Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Apache Maven Source Plugin — source:jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Apache Maven — Configuring Build Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Reproducible Builds — SOURCE_DATE_EPOCH specification](https://reproducible-builds.org/specs/source-date-epoch/)
- [Reproducible Builds — Timestamps](https://reproducible-builds.org/docs/timestamps/)
