# How File Ordering, Encoding, Locale, and Paths Affect Maven Output

> **Topic: Reproducible Builds — Build Tool Maven.** This lesson analyzes often-overlooked input variables that cause two builds with **the same source and POM** to produce JARs differing in bytes, while guiding how to fix file ordering, UTF-8, locale, paths, timestamps, and toolchains so reproducibility can be verified.

## 1. "Build Success" Differs from "Reproducible Build"

A **reproducible build** means that using the same source code, build instructions, and defined/normalized environment, independent builders can produce **byte-for-byte identical artifacts**. Two JARs that run and give the same output are not necessarily identical at the byte level.

Example:

```text
Same Git commit and POM
    |
    +-- Machine A: Linux, UTF-8, en_US, /build/project
    |       |
    |       v
    |   target/app.jar -> SHA-256 AAA...
    |
    +-- Machine B: Windows, different charset/locale, C:\work\project
            |
            v
        target/app.jar -> SHA-256 BBB...

If AAA != BBB: the build is not bit-for-bit reproducible across those two environments.
If AAA == BBB: good evidence for two builds, does not automatically prove every environment.
```

The goal is not "every temporary file in `target` is identical". You must **define the comparison target**: main JAR, sources JAR, published POM, distribution ZIP/TAR, OCI image, or SBOM. For a Java library, this is first and foremost the **released JAR** and mandatory attached artifacts.

### Verification Levels

| Check | What Does It Prove? | What Does It Not Yet Prove? |
| --- | --- | --- |
| Two `mvn package` runs both `BUILD SUCCESS` | Compilation/tests/packaging reported no errors | Both artifacts have identical bytes |
| Two JARs produce identical stdout | One observable behavior is identical | Timestamps, entry order, manifest, metadata match |
| Two JAR SHA-256 hashes match | Compared files match byte-for-byte with negligible collision risk | Every independent environment will give the same output |
| `artifact:compare` passes against reference | Artifact Plugin confirms compared output matches reference within goal scope | All toolchain/OS/supply-chain variants are reproducible |
| Independent rebuild from source in another environment and hash check | Stronger evidence of reproducibility | Does not prove source contains no malware or business logic is right |

**A reproducible build does not mean a secure build, a bug-free build, or merely a cache hit.** It provides the ability to independently verify that a binary corresponds to a published source and environment.

## 2. Four Variable Groups Covered in This Lesson

| Group | Volatile Inputs | Impact on Output |
| --- | --- | --- |
| **File ordering** | `File.listFiles()`, `Files.walk()`, `HashMap`/`HashSet`, filesystem directory enumeration | Report line order, JSON/XML, file lists, classpath index, ZIP/JAR entries |
| **Encoding and line endings** | Default charset, UTF-8/Windows-1252, CRLF/LF, BOM, Maven resource filtering | Resource contents, source literals, generated text, archive checksum |
| **Locale, timezone** | `Locale.getDefault()`, `String.format`, `Collator`, `toLowerCase`, `ZoneId.systemDefault()` | Decimal separators, month/day names, sort order, casing, formatted timestamps |
| **Paths and filesystem** | `user.dir`, absolute build path, `/` vs. `\` separator, symlinks, case sensitivity, Unicode path normalization | Generated file contents, debug metadata, manifest, archive structure, input lookup errors |

Other causes frequently appear alongside these: **current time**, JDK/compiler/vendor version, plugin versions, environment variables, username/hostname, dependency ranges/SNAPSHOTs, unstable parallel build execution order, and non-deterministic annotation processors.

These four groups matter because without changing a single line of Java business logic, you can still alter the JAR's hash.

## 3. File Ordering: Filesystems Do Not Promise the Order You Expect

Suppose you have:

```text
assets/
├── a.txt
├── b.txt
└── c.txt
```

A program builds `index.txt` by iterating over the directory:

```java
// ANTI-PATTERN: element order is not guaranteed.
try (var stream = java.nio.file.Files.list(root)) {
    stream.forEach(path -> output.append(path.getFileName()).append('\n'));
}
```

`Files.list` does not guarantee consistent ordering. `File.listFiles()`, `Files.walk()`, or iterating over a `HashMap` should also never be treated as having a guaranteed business order.

On one machine, several runs may happen to return the same order. **That is not an API contract**, so it cannot serve as a basis for reproducibility.

### Right Way: Define Explicit Ordering

```java
try (var stream = java.nio.file.Files.list(root)) {
    stream
        .map(path -> path.getFileName().toString())
        .sorted()
        .forEach(name -> output.append(name).append('\n'));
}
```

`sorted()` here uses the natural order of Java `String`, **not relying on the default locale**. If a specification requires linguistic sorting for Vietnamese/German, choose a controlled `Collator`/locale and stable comparison policy; never implicitly use the machine locale.

### "Sorted" Must Apply to the Right Key

Sorting by absolute path can yield two different outputs between `/home/ci/project` and `C:\runner\project`. For an archive/report, it is usually best to produce **relative paths**, normalize separators to `/`, and then sort by those relative names.

Example:

```text
Avoid:
C:\agent\workspace\project\assets\a.txt
/home/runner/work/project/assets/a.txt

Prefer (logical name in archive):
assets/a.txt
```

You must also define how uppercase/lowercase and Unicode are handled: `A.txt` differs from `a.txt` on some filesystems, yet can collide on case-insensitive systems. Accented names can have different Unicode normalizations (NFC/NFD); "looking identical visually" does not guarantee the same byte sequence.

## 4. Entry Order in JAR/ZIP Also Affects Checksums

A JAR is a form of ZIP. Two archives with the same file list and same file contents can still **differ in bytes** due to:

- Different ordering of ZIP entries.
- Different timestamps/extended timestamps in local headers and central directories.
- Different ZIP metadata, permissions, and platform flags.
- Different compression mode/level or ZIP implementation.
- `META-INF/MANIFEST.MF` having different attribute order, values, or newlines.
- Plugin-generated metadata containing time, hostname, paths, or user.
- A generated file inside the archive having different contents despite identical source inputs.

Do not "solve" this by taking two archives, unzipping them, and comparing **only filenames**: that ignores both differing archive metadata and differing file contents.

### Preliminary Entry Order Check

```bash
jar tf target/repro-path-demo-1.0.0.jar
```

This command lists archive entries; it is useful for spotting unexpected components, **not sufficient to verify bit-for-bit identity**. To conclude, compare the SHA-256 of the JAR file itself.

### Modern Maven Plugins Supporting Reproducibility

Maven JAR Plugin since **3.2.0** supports `outputTimestamp`; here we use **3.4.2**. When `project.build.outputTimestamp` has a fixed value, the plugin normalizes archive entry timestamps instead of letting wall-clock time enter the ZIP.

Other plugins such as Source, Javadoc, Assembly, Shade, WAR, or Spring Boot repackage may produce additional artifacts. **Each plugin must be checked for its own version and reproducible output capabilities.** Setting a timestamp in JAR Plugin **cannot fix a JSON file generated by an application using an unsorted `HashMap`**.

## 5. Encoding: An Accented File Can Change Bytes Without Changing Meaning

A file `messages/greeting.txt` contains:

```text
Chào Maven
```

If saved in **UTF-8**, Vietnamese characters produce one byte sequence. If someone saves it in a local code page, or a tool reads/writes using a different default charset, output can suffer **mojibake**, parse errors, character substitution, or at least a different checksum.

### What Must Be Fixed

- Encoding of **Java sources**.
- Encoding of **resource files** when reading/writing/filtering.
- Encoding of **reports/documentation/generated text**.
- Encoding when the **Java application reads resources**.
- Encoding when the **application writes output**.
- Encoding of **console output** if stdout bytes are also a verified artifact.

In a Maven POM, useful properties:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

Maven Compiler Plugin reads `project.build.sourceEncoding` as the default for its `encoding` parameter. Maven Resources Plugin also uses this property by default for **filtered resources**, if not overridden.

**Do not misunderstand:** `project.build.sourceEncoding` does not force every tool and every file in the source tree to convert to UTF-8. It is a setting used by **supporting plugins**. A custom annotation processor or shell script can still use the system default encoding if written without explicit encoding.

### Java 17: Reading and Writing Explicitly in UTF-8

```java
String text = java.nio.file.Files.readString(
        path, java.nio.charset.StandardCharsets.UTF_8);

java.nio.file.Files.writeString(
        outputPath, text, java.nio.charset.StandardCharsets.UTF_8);
```

For classpath resources:

```java
try (var in = MyClass.class.getResourceAsStream("/messages/greeting.txt")) {
    if (in == null) {
        throw new java.io.IOException("Missing greeting resource");
    }
    String text = new String(
        in.readAllBytes(),
        java.nio.charset.StandardCharsets.UTF_8);
}
```

This classpath snippet **is a code fragment**, not a standalone class. The complete runnable project is in Section 10.

### A Specific Trap with `.properties`

The traditional Java `Properties.load(InputStream)` API interprets bytes as **ISO-8859-1**, not UTF-8 automatically. If a properties file is actually UTF-8, use `Properties.load(Reader)` with `InputStreamReader(..., StandardCharsets.UTF_8)`, or escape according to the applicable format.

In Maven resource filtering, `maven-resources-plugin` provides both `encoding` and `propertiesEncoding` (since 3.2.0) to handle properties files when needed. **Do not apply filtering to images, ZIPs, or binary files**; an assumed text transformation on binary data can corrupt contents.

## 6. Line Endings and BOM: LF Differs from CRLF at the Byte Level

Many text files can represent newlines with:

- **LF**: byte `0A`, common on Linux/macOS.
- **CRLF**: bytes `0D 0A`, common on Windows.

Two versions displaying the same lines of text can have different hashes:

```text
LF:   61 0A 62 0A         (a\nb\n)
CRLF: 61 0D 0A 62 0D 0A   (a\r\nb\r\n)
```

Both may be processed correctly by the application; however, if included as-is into a JAR, `.properties` file, generated README, or manifest, the JAR will differ in bytes.

### How to Control

1. Choose a standard EOL for **source text/resources**; usually LF in cross-platform repositories.
2. Use `.gitattributes` to ensure Git checks out according to convention.
3. For **generated text**, use explicit `"\n"` when the contract requires LF—do not use `System.lineSeparator()` or `%n` if you want identical byte output on Windows/Unix.
4. When reading external inputs with varying EOLs, normalize only at **permitted data boundaries**, without altering binaries or data requiring signature preservation.

An illustrative `.gitattributes`:

```gitattributes
*.java text eol=lf
*.xml text eol=lf
*.md text eol=lf
*.txt text eol=lf
*.properties text eol=lf
*.csv text eol=lf
*.sh text eol=lf
*.bat text eol=crlf
```

This is a **Git config file**, not a shell command. When adding it to an existing repository, review Git renormalization and commit the changes properly; do not run `git add --renormalize .` in someone else's repository outside your assigned scope.

**BOM** (Byte Order Mark, e.g., UTF-8 `EF BB BF`) is another byte difference. If a repo specifies UTF-8 without BOM, verify editors/toolchains do not automatically insert a BOM.

## 7. Locale: Identical Meaning Yet Different Text Representation

Java takes its **default locale** from the environment. If you format numbers or dates without specifying a locale, two environments can produce different strings.

```java
double amount = 1234.5;

// ANTI-PATTERN: depends on the JVM's default locale.
String unstable = String.format("%.2f", amount);

// MORE STABLE: fix locale for machine-readable formatting.
String stable = String.format(java.util.Locale.ROOT, "%.2f", amount);
```

With `Locale.ROOT`, the formatted number in the example is:

```text
1234.50
```

With a default locale using a comma as the decimal separator, `String.format("%.2f", amount)` can output `1234,50`. The two forms are not interchangeable if they belong to a file being hashed/signed.

### Linguistic Sort Order

`Collator.getInstance()` does not fix the locale when called with no arguments; comparison rules for `ä`, `a`, `z` can vary across languages and Unicode data versions. Define:

- **Machine-readable order:** natural Java `String` order, or an explicit comparator from the spec.
- **Human-facing linguistic order:** select a specific `Locale`, `Collator` strength/decomposition, and test against the JDK/Unicode/configuration version.

Not every list has to be sorted by the English alphabet; what matters is **a defined and controlled order**.

### Uppercase/Lowercase and Turkish I

`String.toLowerCase()` without a locale can depend on `Locale.getDefault()`. For protocol identifiers or non-linguistic keys, commonly use:

```java
String key = input.toLowerCase(java.util.Locale.ROOT);
```

However, **`Locale.ROOT` is not a universally safe identifier normalizer in every protocol**. Follow the rules of each data type; for filenames/paths, filesystem case sensitivity is an additional factor.

## 8. Timezone and Timestamps: Two Layers to Fix

**First, timestamps inside the archive:** JAR Plugin needs a stable input for ZIP entry times; that is the role of `project.build.outputTimestamp`.

**Second, text timestamps inside contents:** If code generates `report.json` with `LocalDateTime.now()`, or formats an `Instant` using the default timezone, file contents still vary by time/timezone even when ZIP entry timestamps are fixed.

### Configuring Maven Output Timestamp

```xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This is a **fixed example value** for the lab, not a recommendation to use 2024 for all releases. For real releases, you can use a verified release commit timestamp, or a controlled timestamp-update mechanism at release time. **Do not use a random wall-clock `now` on every build.**

The Maven Reproducible Builds Guide explains how Release Plugin updates `project.build.outputTimestamp` during release on supporting versions. Projects using CI-friendly versioning, Git-derived timestamps, or custom scripts must avoid circular inputs (e.g., a commit updating a timestamp causing that commit's own timestamp to change).

### Timestamps in Java Output

Anti-pattern:

```java
String report = "builtAt=" + java.time.ZonedDateTime.now();
```

Stable approach when displaying a point in time **provided as input**:

```java
java.time.Instant sourceTime =
        java.time.Instant.parse("2024-01-01T00:00:00Z");
String report = "builtAt=" + sourceTime.toString();
```

`Instant` in the example is fixed data, not reliant on `ZoneId.systemDefault()`. In most JSON/machine-readable reports, choose UTC under an explicit contract.

Do not write `user.name`, hostname, `user.home`, or CI agent path into the manifest without a real business reason. Such values make binaries environment-dependent.

## 9. Paths: Relative, Absolute, and Separators

Two runners can build the same commit under:

```text
/home/runner/work/product
C:\agent\_work\product
```

If a code generator writes:

```java
// ANTI-PATTERN: leaks the builder's absolute path.
String root = java.nio.file.Path.of(".").toAbsolutePath().toString();
java.nio.file.Files.writeString(outputFile, "buildRoot=" + root);
```

the generated file differs even though the source is identical. If this file is packaged into the JAR, the checksum differs.

### Four Rules

1. **Do not embed absolute workspace paths** in artifacts, unless required by spec and normalized.
2. When reporting filenames, take `root.relativize(path)` rather than `path.toAbsolutePath()`.
3. In archive logical paths, use `/` consistently instead of copying platform-specific `File.separator` into metadata.
4. Distinguish filesystem paths from **URLs/URIs**. Do not construct URLs by concatenating strings with `File.separator`; URIs follow their own conventions.

### How Else Do Filesystems Differ?

- Windows has drive letters and `\`; Unix uses `/`. Java `Path` handles paths via the filesystem provider.
- Windows/macOS may be case-insensitive by default; Linux is typically case-sensitive.
- Symlinks and executable permissions have different metadata; Git checkouts may handle them differently.
- File timestamps and filesystem granularity vary.
- Unicode filenames may be stored under different normalization forms.
- Path lengths, reserved filenames, and reserved device names can fail builds on one OS.
- ZIP/JAR entry names are **logical** paths inside the archive, not native OS `Path` strings.

**Do not fix paths with a blind `replace("\\", "/")` and assume it is safe:** you must still establish the proper root, guard against `..` path traversal on untrusted inputs, and handle symlinks per policy.

## 10. Complete Java 17 Demo: UTF-8 Input, Deterministic Ordering, Locale-Independent

We will build a small Maven project **`repro-path-demo`** with Java 17, a Vietnamese resource, an app printing a UTF-8 report in deterministic order, and a utility listing **sorted relative filenames**.

The POM pins relevant plugins and sets `project.build.outputTimestamp`. The goal is **verifiable output**, not claiming this configuration automatically solves every environmental factor of a large application.

### 10.1. Requirements

- Maven 3.9.x and JDK 17 (use **the same JDK distribution/build** for initial tests).
- Maven Central or mirror able to download JUnit 5.11.4 and Maven plugins.
- Terminal able to run `java`/`javac`/`jar`. For SHA-256 on Linux/macOS, use `sha256sum` or `shasum -a 256`; on Windows PowerShell use `Get-FileHash`.
- Initial two builds should share the same OS/JDK/Maven and identical source bytes. Afterward, try cross-platform builds to analyze differences.

### 10.2. Project Tree

```text
repro-path-demo/
├── pom.xml
├── .gitattributes
└── src/
    ├── main/
    │   ├── java/dev/lesson/repro/
    │   │   ├── DeterministicApp.java
    │   │   └── FileOrder.java
    │   └── resources/messages/greeting.txt
    └── test/java/dev/lesson/repro/
        ├── DeterministicAppTest.java
        └── FileOrderTest.java
```

**Do not create `target` manually**; Maven creates it during builds. Save `greeting.txt` in UTF-8, ideally with consistent LF newlines.

### 10.3. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>repro-path-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <release>17</release>
                </configuration>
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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.repro.DeterministicApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-artifact-plugin</artifactId>
                <version>3.7.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Key points:**

1. `maven.compiler.release=17` locks the Java 17 target; Compiler Plugin uses `encoding=UTF-8` for Java sources.
2. Resources Plugin copies `greeting.txt` under `src/main/resources` to `target/classes/messages/greeting.txt`. Here **`filtering=false`** prevents accidental substitution; UTF-8 source data must still match byte-for-byte.
3. `project.build.outputTimestamp=2024-01-01T00:00:00Z` passes a **fixed timestamp** to archive packaging plugins instead of the current build time. It does not alter bytes of a generated report if that report calls `now()`.
4. `maven-jar-plugin:3.4.2` supports `outputTimestamp`; the manifest points to the main class, so the JAR runs via `java -jar`.
5. `maven-artifact-plugin:3.7.0` provides `artifact:check-buildplan` and `artifact:compare` to evaluate plugin plans and compare outputs against a reference. **There is no automatic execution**: these goals are invoked explicitly when needed.
6. JUnit Jupiter is a test dependency only; it is not packaged into the runtime JAR.
7. Plugin versions are pinned to prevent one build from picking up another plugin implementation unintentionally. Reproducibility in real projects also requires pinning Maven/JDK, generated sources, dependency graph, and repo metadata.
8. Official docs state Artifact Plugin 3.7.0 runs on Maven >=3.6.3, JDK >=8; the example uses Maven 3.9/JDK 17 compatibly.

### 10.4. UTF-8 Resource — `src/main/resources/messages/greeting.txt`

```text
Chào Maven
```

Save as true UTF-8 (ideally without BOM). Add a trailing LF newline if following repo convention. The app calls `.strip()` when reading, so both with or without a trailing newline yield the same **string value**; however, **resource bytes inside the JAR still differ** if two checkouts keep different EOLs. That is why `.gitattributes` and comparing resource bytes—not just stdout—are needed.

### 10.5. `src/main/java/dev/lesson/repro/DeterministicApp.java`

```java
package dev.lesson.repro;

import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Map;

public final class DeterministicApp {

    private DeterministicApp() {
    }

    static String loadGreeting() throws IOException {
        try (InputStream input = DeterministicApp.class
                .getResourceAsStream("/messages/greeting.txt")) {
            if (input == null) {
                throw new IOException("Missing messages/greeting.txt");
            }
            return new String(input.readAllBytes(), StandardCharsets.UTF_8)
                    .strip();
        }
    }

    public static String render(Map<String, Integer> values, String greeting) {
        StringBuilder out = new StringBuilder();
        out.append("MESSAGE=").append(greeting).append('\n');

        values.entrySet()
                .stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(entry -> out.append(entry.getKey())
                        .append('=')
                        .append(entry.getValue())
                        .append('\n'));

        out.append("PRICE=")
                .append(String.format(
                        Locale.ROOT, "%.2f", new BigDecimal("1234.5")))
                .append('\n');

        return out.toString();
    }

    public static void main(String[] args) throws IOException {
        String greeting = loadGreeting();

        String report = render(
                Map.of("beta", 2, "alpha", 1, "gamma", 3),
                greeting
        );

        // Xác định cả byte encoding của stdout, không dùng charset console.
        System.out.write(report.getBytes(StandardCharsets.UTF_8));
        System.out.flush();
    }
}
```

**Explanation of each decision:**

- `loadGreeting()` reads the resource from the **classpath**, independent of `user.dir` or workspace absolute path.
- `StandardCharsets.UTF_8` ensures the resource file is read with explicit encoding; `.strip()` only normalizes boundary whitespace **for demo display purposes**, without modifying the source file.
- `Map.of(...)` does not promise iteration order; the code **does not rely** on that order.
- `sorted(Map.Entry.comparingByKey())` puts keys into fixed natural String order, independent of filesystem/locale.
- `append('\n')` produces explicit LF, independent of `System.lineSeparator()`.
- `String.format(Locale.ROOT, ...)` is independent of default locale when rendering decimals.
- `System.out.write(...UTF_8)` keeps **stdout bytes** stable even when the terminal's default charset differs. The terminal must support UTF-8 to render accents properly.
- No current time, hostname, username, or build directory is written to stdout.

**Exact stdout contents (UTF-8, LF):**

```text
MESSAGE=Chào Maven
alpha=1
beta=2
gamma=3
PRICE=1234.50
```

There is an LF character after `PRICE=1234.50`. If the OS console does not render UTF-8, accented characters may display garbled even though **the bytes produced by the app are valid UTF-8**.

### 10.6. `src/main/java/dev/lesson/repro/FileOrder.java`

```java
package dev.lesson.repro;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public final class FileOrder {

    private FileOrder() {
    }

    public static List<String> relativeFiles(Path root) throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            return paths
                    .filter(Files::isRegularFile)
                    .map(root::relativize)
                    .map(path -> path.toString()
                            .replace(File.separatorChar, '/'))
                    .sorted()
                    .toList();
        }
    }
}
```

This function:

- Traverses child files via `Files.walk` without **trusting initial order**.
- Computes paths relative to `root`, keeping absolute workspace roots out of the output.
- Normalizes `File.separatorChar` to `/` for logical names in reports/archives.
- Sorts by the final relative name, independent of filesystem enumeration order.
- Returns a stable new list given the **same set of files and same logical names**.

**Stated limitations:** the example does not follow symbolic links by default, and does not normalize NFC/NFD/case. For repositories with symlinks or complex accented names, a separate policy is needed to prevent differences across filesystem providers. If the input root points to a non-existent directory, the method throws `IOException` rather than silently returning an empty list.

### 10.7. `src/test/java/dev/lesson/repro/DeterministicAppTest.java`

```java
package dev.lesson.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.Map;

import org.junit.jupiter.api.Test;

class DeterministicAppTest {

    @Test
    void rendersStableOrderAndFormatting() {
        String actual = DeterministicApp.render(
                Map.of("gamma", 3, "alpha", 1, "beta", 2),
                "Chào Maven"
        );

        assertEquals(
                "MESSAGE=Chào Maven\n"
                        + "alpha=1\n"
                        + "beta=2\n"
                        + "gamma=3\n"
                        + "PRICE=1234.50\n",
                actual
        );
    }

    @Test
    void readsUtf8ClasspathResource() throws IOException {
        assertEquals("Chào Maven", DeterministicApp.loadGreeting());
    }
}
```

The test intentionally declares `Map.of` out of alphabetical order. It detects if someone removes `sorted()` in an environment whose iteration order does not match expected; still, a single input/order cannot prove all JDK variants, so cross-environment artifact comparison remains necessary.

### 10.8. `src/test/java/dev/lesson/repro/FileOrderTest.java`

```java
package dev.lesson.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileOrderTest {

    @TempDir
    Path tempDir;

    @Test
    void sortsPortableRelativeFileNames() throws IOException {
        Files.writeString(
                tempDir.resolve("z.txt"), "z\n", StandardCharsets.UTF_8);

        Path nested = Files.createDirectory(tempDir.resolve("data"));
        Files.writeString(
                nested.resolve("a.txt"), "a\n", StandardCharsets.UTF_8);

        assertEquals(
                List.of("data/a.txt", "z.txt"),
                FileOrder.relativeFiles(tempDir)
        );
    }
}
```

`@TempDir` creates a test-specific directory without hardcoding `/tmp` or `C:\Temp`. On both Linux and Windows, expected strings in the test use `/` as the logical separator.

### 10.9. Demo `.gitattributes` File

```gitattributes
*.java text eol=lf
*.xml text eol=lf
*.txt text eol=lf
*.md text eol=lf
*.properties text eol=lf
```

When source is managed by Git, this file keeps text EOLs consistent across checkouts. It does not alter bytes of files generated outside Git, and does not solve all metadata such as executable bits/symlinks.

## 11. Running the Demo Build and Checking Exact Stdout

From the project root:

```bash
mvn -version
java -version
mvn -B -ntp clean package
```

With matching toolchain, dependencies, and JUnit tests, expected output locations:

```text
target/classes/dev/lesson/repro/DeterministicApp.class
target/classes/dev/lesson/repro/FileOrder.class
target/classes/messages/greeting.txt
target/repro-path-demo-1.0.0.jar
target/surefire-reports/
```

These paths are **expected output locations**, not verbatim Maven stdout.

Run the Java executable JAR:

```bash
java -jar target/repro-path-demo-1.0.0.jar
```

**Exact program stdout**:

```text
MESSAGE=Chào Maven
alpha=1
beta=2
gamma=3
PRICE=1234.50
```

JAR Plugin set `Main-Class`, and resources were packaged into the JAR. The command does not require JUnit on the classpath because the test dependency has `test` scope.

### Inspecting Archive Entries

```bash
jar tf target/repro-path-demo-1.0.0.jar
```

Look for these entries (the listing may also contain `META-INF` and Maven metadata):

```text
dev/lesson/repro/DeterministicApp.class
dev/lesson/repro/FileOrder.class
messages/greeting.txt
META-INF/MANIFEST.MF
```

Do not expect `jar tf` lines **to appear in the exact order listed here**; the goal is to confirm the entries exist, then use SHA-256 to determine whether archive bytes match across two builds.

## 12. Comparing SHA-256 After Two Clean Builds in the Same Directory

Simple first step:

Linux:

```bash
mvn -B -ntp clean package
sha256sum target/repro-path-demo-1.0.0.jar
mvn -B -ntp clean package
sha256sum target/repro-path-demo-1.0.0.jar
```

macOS (if `sha256sum` is unavailable):

```bash
mvn -B -ntp clean package
shasum -a 256 target/repro-path-demo-1.0.0.jar
mvn -B -ntp clean package
shasum -a 256 target/repro-path-demo-1.0.0.jar
```

Windows PowerShell:

```powershell
mvn -B -ntp clean package
Get-FileHash -Algorithm SHA256 target\repro-path-demo-1.0.0.jar
mvn -B -ntp clean package
Get-FileHash -Algorithm SHA256 target\repro-path-demo-1.0.0.jar
```

**Expected** in a stable environment: both JAR hashes match. Do not print a sample hash as if it were a guaranteed constant, since actual bytes depend on JDK/Maven/plugin versions and checkout details.

**This is only a same-machine repeatability check**; it will not catch `user.dir` leaks or OS-specific behavior if both runs use the exact same directory.

## 13. Comparing Two Builds in Two Different Paths

To catch **absolute path** embedding bugs, build from **two different project directories**.

Linux/macOS example with demo source already created in the current directory:

```bash
SOURCE_DIR="$(pwd)"
mkdir -p /tmp/repro-build-A /tmp/repro-build-B
cp -R "$SOURCE_DIR/pom.xml" "$SOURCE_DIR/src" /tmp/repro-build-A/
cp -R "$SOURCE_DIR/pom.xml" "$SOURCE_DIR/src" /tmp/repro-build-B/

(
  cd /tmp/repro-build-A
  mvn -B -ntp clean package
)

(
  cd /tmp/repro-build-B
  mvn -B -ntp clean package
)

sha256sum /tmp/repro-build-A/target/repro-path-demo-1.0.0.jar
sha256sum /tmp/repro-build-B/target/repro-path-demo-1.0.0.jar
```

Only use sandbox directories **you are authorized to create or have confirmed contain no one else's files**. Do not use this command to overwrite an existing important `/tmp/repro-build-A`. On macOS use `shasum -a 256` instead of `sha256sum` if needed.

If hashes **match**, you have evidence of no path leak into the **main JAR** across two paths in the same environment. If hashes **differ**, analyze where the difference occurred rather than immediately blaming a Maven bug.

### Equivalent on Windows PowerShell

```powershell
$source = (Get-Location).Path
$a = Join-Path $env:TEMP "repro-build-A"
$b = Join-Path $env:TEMP "repro-build-B"
New-Item -ItemType Directory -Force -Path $a, $b | Out-Null

Copy-Item -LiteralPath (Join-Path $source "pom.xml") -Destination $a
Copy-Item -LiteralPath (Join-Path $source "src") -Destination $a -Recurse
Copy-Item -LiteralPath (Join-Path $source "pom.xml") -Destination $b
Copy-Item -LiteralPath (Join-Path $source "src") -Destination $b -Recurse

Push-Location $a
mvn -B -ntp clean package
Pop-Location

Push-Location $b
mvn -B -ntp clean package
Pop-Location

Get-FileHash -Algorithm SHA256 (Join-Path $a "target\repro-path-demo-1.0.0.jar")
Get-FileHash -Algorithm SHA256 (Join-Path $b "target\repro-path-demo-1.0.0.jar")
```

The PowerShell commands create two test directories under the system temp folder. **If they already hold `src`/`target` from another run**, inspect or pick fresh paths to avoid mixing build artifacts; this example intentionally does not delete arbitrary filesystem paths.

For a stricter check, create two clean checkouts of the **same Git commit** into two separate workspaces, pin the same toolchain/dependencies, and compare full outputs. Manual copying from an uncommitted working tree can carry over unversioned files.

## 14. Using Maven Artifact Plugin to Check All Published Outputs

The Maven Reproducible Builds documentation recommends:

```bash
mvn -B -ntp clean install
mvn -B -ntp clean verify artifact:compare
```

In the example, `maven-artifact-plugin` is pinned to `3.7.0`, so the `artifact:compare` prefix resolves to the declared plugin. The first `install` creates the reference artifact in the **Maven local repository**. The second rebuilds and `artifact:compare` compares the output against the reference within plugin scope.

If you want explicit plugin/version coordinates:

```bash
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

In a well-configured environment, `artifact:compare` confirms outputs match. The goal **fails the build by default on differences** per 3.7.0 docs. It may generate `.buildcompare`/`.buildinfo` reports for diagnostics. Inspect the actual report; do not assume non-artifact files were compared.

### Checking the Plugin Build Plan

```bash
mvn -B -ntp artifact:check-buildplan
```

This goal checks the plan for plugins on the list of known reproducibility offenders and suggests upgrades where needed. **It does not replace hash comparison**: a "supported" plugin version can still have application code, locale, encoding, or paths leak into the artifact.

### Note on Newer Maven Versions

Per the current Maven Reproducible Builds Guide, starting with **Maven 3.10.0** and **4.0.0-beta-5**, reproducibility mode is enabled by default under certain conditions. The demo still declares `project.build.outputTimestamp` explicitly for clarity and to avoid relying on implicit Maven version behavior. **Do not treat that as a guarantee that all custom plugins are inherently deterministic.**

### Local References Are Not Enough

Two builds in a shared workspace can accidentally share:

- The same username/hostname.
- The same absolute path and timezone.
- The same local repository cache or generated files.
- The same JDK vendor/build and shell.
- The same filesystem behavior.

Therefore, to claim **independently reproducible**, rebuild from clean source in a different environment, record JDK/Maven/plugins/dependency versions, and compare artifact hashes. When hashes differ, use a deeper diff tool (such as `diffoscope`) to find the diverging file/metadata.

## 15. Pinpointing Exactly Which Byte Changed When Hashes Differ

An effective diagnostic sequence:

### Step 1 — Confirm Identical Inputs

- Does `git rev-parse HEAD` match across both checkouts?
- Does `git status --porcelain` show uncommitted/modified files?
- Does `mvn -version` show the same Maven/JDK?
- Do effective POMs and active profiles match?
- Do build commands have the same `-D` flags and environment?
- Are dependencies/plugin versions pinned? Were any dynamic versions/SNAPSHOTs updated?

### Step 2 — Compare Main Artifact Hashes

```bash
sha256sum first.jar second.jar
```

If identical, no need to binary-diff that JAR. If different, continue.

### Step 3 — Compare Entries and Timestamps

```bash
jar tf first.jar
jar tf second.jar
```

If `zipinfo` is available:

```bash
zipinfo -v first.jar
zipinfo -v second.jar
```

Look for differing entry names/order, extra timestamps, compression methods, file modes/flags. Do not compare only **total ZIP size**: equal sizes do not guarantee identical bytes.

### Step 4 — Compare Internal Files

Extract into **two new separate directories** and compare filenames, bytes, EOLs, and metadata. Do not extract untrusted archives into important roots due to path traversal/symlink risks. In standard repos/CI, `diffoscope first.jar second.jar` shows hierarchical differences; this is an external tool outside Maven and must be preinstalled.

### Step 5 — Map the Divergence Location to Its Cause

| Difference | Possible Source | Verification Step |
| --- | --- | --- |
| Different ZIP entry timestamp | Build time/`outputTimestamp` not applied | JAR Plugin version, effective timestamp, ZIP headers |
| Same files, different entry order | Nondeterministic filesystem enumeration/archiver | Inspect `jar tf`, plugin version, sorting |
| `messages/greeting.txt` differs in bytes | UTF-8/EOL/BOM/checkout conversion | Hex diff bytes, `.gitattributes` |
| Generated `report.csv` differs in order | `HashMap`/`Files.walk`/parallel iteration | Sort by deterministic key before serializing |
| `report.json` uses `,` instead of `.` | Default locale | `Locale.ROOT`/deterministic JSON serializer |
| Text time shifted by timezone | `ZoneId.systemDefault()` or `now()` | Pass fixed `Instant`/UTC input |
| Absolute path appears inside file | `user.dir`/Build directory leak | Use relative root/path normalization |
| `MANIFEST.MF` differs | Attributes/timestamp/user/JDK metadata | Maven Archiver config/version |
| `*.class` differs | JDK/compiler/annotation processor/version | Pin JDK major/vendor and processors |
| `pom.properties` differs | Plugin-generated metadata, EOL | Update plugin; check Maven guide |
| Same contents yet ZIP metadata differs | Permissions/extra fields/archiver | Update archiver/plugin and normalize |
| File order changes every run | Parallelism/nondeterministic task execution | Serialize/sort; eliminate racing writes |

**Principle:** fix the cause at the **data generation source**. A post-package "JAR fixer" step can hide upstream bugs or break signatures/checksums. If using a post-build normalization plugin, verify it processes correctly while preserving source-to-binary traceability.

## 16. Which Java/Maven Environment Pieces Need Version Pinning?

### JDK: `--release 17` Does Not Guarantee Identical Compiler Binaries

`<maven.compiler.release>17</...>` selects the Java API level and classfile target for the compiler. **A different JDK 17 vendor/build or JDK 21 compiling with `--release 17`** can emit different `.class` bytes due to compiler implementation/optimizations/metadata. Equivalent runtime behavior does not prove matching bytecode.

For strict verification, record/pin:

- JDK vendor and exact build/distribution when needed.
- Maven distribution (can use Maven Wrapper).
- OS/container base image and architecture.
- Maven plugins, annotation processors, compiler options.
- Dependencies (avoid version ranges and mutable SNAPSHOTs when publishing releases).
- Environment vars affecting builds: timezone, locale, native tools, timestamps.
- Git checkout behavior, working-directory policy, symlinks/permissions.

### Maven Wrapper

Repositories can commit `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/...` so CI/devs use the exact same Maven distribution. This is a recommended project setup; **the demo does not create Maven Wrapper files**, so run your installed `mvn`.

### External Libraries and Version Ranges

If a dependency uses:

```xml
<!-- Anti-pattern for reproducible releases: dynamic dependency range -->
<version>[1.0,2.0)</version>
```

changing repository metadata can cause two builds to resolve different versions. Pin explicit versions and verify the dependency tree and BOM/parent versions. With `-SNAPSHOT`, the same version string can point to an artifact with new contents if the repository allows updates; do not use mutable snapshot dependencies in release reproducibility tests without locking/resolving.

## 17. Locale and Timezone in Unit Tests: Avoiding Fragile "Stable" Tests

A test written as:

```java
assertEquals("1234.50", String.format("%.2f", 1234.5));
```

may pass on a default English runner and fail on another runner. That reveals the implementation failed to declare a locale per contract, not that JUnit/Surefire is flaky.

**Fix production code** to `String.format(Locale.ROOT, "%.2f", ...)` when output requires a machine-readable `.` decimal, and test the expected output value. Do not merely force a locale in CI while ignoring that runtime code might run under another locale.

For tests handling dates/times, inject `Clock` rather than calling `Instant.now()` where deterministic metadata is generated:

```java
java.time.Clock fixed = java.time.Clock.fixed(
        java.time.Instant.parse("2024-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC);
java.time.Instant at = java.time.Instant.now(fixed);
```

This is an illustrative Java 17 fragment, not a standalone test class. It shows how to **turn the time source into an explicit input**; in real-time production features you still use a real clock, while build artifacts should not embed arbitrary current times.

## 18. CI: Preparing a Meaningful Reproducibility Check

A pipeline can split verification into two steps:

```text
Checkout specific commit/tag
        |
        v
Record Maven/JDK/OS/toolchains/dependency versions
        |
        v
Build A: clean package in workspace A
        |
        v
Store artifact A + SHA-256 + source commit
        |
        v
Build B: clean package in workspace B / another runner
        |
        v
Store artifact B + SHA-256
        |
        v
Compare artifact bytes/hashes
        |
        +--> Match: record reproducibility evidence
        |
        +--> Mismatch: inspect JAR entries, text files, locale, paths,
                      timestamps, plugin/compiler/environment
```

### Implementation Recommendations

1. Start with **the same environment, two directories** to catch clock/path and file ordering bugs.
2. Next vary **workspace path, locale, and timezone** in a controlled manner.
3. Then test **OS/JDK vendor/version** per target matrix; do not promise cross-platform identity when EOL inputs/native tools are uncontrolled.
4. Save SHA-256, artifact GAV, commit SHA, build command, Maven/JDK versions, and diff reports for debugging.
5. On mismatch, classify it as a **reproducibility gate failure**, not necessarily a business logic test failure.
6. When public verification is required, independent builders must receive full source tags, build instructions, and toolchain/policy details.
7. If release artifacts are signed, verify unsigned contents appropriately and recognize signatures/timestamps as artifacts needing their own reproducibility policy.

**Do not eliminate variance by skipping important artifacts.** For instance, ignoring all of `META-INF` can make QA falsely pass even while the manifest changes. Any comparison exclusions must be explicitly documented.

## 19. Common Mistakes and Anti-Patterns

### 19.1. Using `System.lineSeparator()` in Published Files

```java
String body = "a" + System.lineSeparator() + "b";
```

This fits some OS-specific UIs, but is unsuitable when a contract requires **byte-for-byte LF**. For artifact text output, choose `"a\nb"` or the specified newline policy.

### 19.2. Printing Default-Locale Numbers

```java
String report = String.format("%,.2f", 1234.5);
```

Output can be `1,234.50` or `1.234,50` depending on locale. If the output is a protocol/CSV/JSON format, pick an explicit locale/serializer and format.

### 19.3. Using Unordered Collections When Serializing

```java
for (String key : map.keySet()) {
    writer.write(key);
}
```

With `HashMap`, never treat traversal order as a contract. Sort keys or use a structure with a defined comparator/iteration order.

### 19.4. Putting Absolute Paths into Generated Metadata

```java
String debugInfo = Path.of(".").toAbsolutePath().toString();
```

Useful for diagnostic logging, but should not enter published files if independent reproducibility is desired. If build environment details must be recorded, place them in a **separate build attestation**, not arbitrarily embedded inside the main JAR.

### 19.5. Setting Only `outputTimestamp` and Claiming Everything Is Reproducible

`project.build.outputTimestamp` solves one crucial piece: archive entry timestamps in supporting plugins. It **does not sort data emitted arbitrarily by a Java generator**, does not force every tool to use UTF-8, does not lock JDK/locale, and does not fix unstable third-party plugins.

### 19.6. Comparing Hashes of Two Files with the Same Name Yet Different Inputs

`app-1.0.0.jar` from two different source commits can legitimately differ in bytes. Before filing a bug, check commit SHA, effective POM, dependencies, build flags, and environment. **Artifact version names are not proof of identical source.**

## 20. Quick Q&A

**Q1:** Two JARs run and return the same result, yet their SHA-256 differs; is there definitely a business logic bug?

**A:** No. Timestamps, archive entry order, metadata, encoding/EOL, or JDK compiler may differ. Reproducibility differs from functional correctness.

**Q2:** Can I trust the order of `Files.list` or `HashMap.keySet` when generating a report?

**A:** No. Sort by a defined key/relative path before writing output.

**Q3:** Does `project.build.sourceEncoding=UTF-8` automatically convert every resource and stdout to UTF-8?

**A:** No. Plugins/Java code must read/write with the proper encoding; unfiltered resources preserve source bytes, and stdout needs an explicit charset when comparing bytes.

**Q4:** Why is `.gitattributes` important when building on Windows and Linux?

**A:** It keeps Git checkout text EOLs consistent; CRLF and LF differ in bytes even when visually identical.

**Q5:** What does using `Locale.ROOT` accomplish?

**A:** Fixes the locale for operations passed to it, such as `String.format` and `toLowerCase`; it does not automatically fix timezone, filesystem, or every other formatting API.

**Q6:** Does setting `project.build.outputTimestamp` solve `/home/runner` paths appearing in generated files?

**A:** No. The path is still an input to the code generator; remove it or switch to relative/path normalization.

**Q7:** Two builds with the same path and machine share the same hash. Is cross-machine independence proven?

**A:** Not yet. Test clean checkouts and a different environment to detect environment leaks.

**Q8:** How does `mvn artifact:check-buildplan` differ from `artifact:compare`?

**A:** `check-buildplan` finds known plugin reproducibility issues; `compare` compares current outputs against a reference. They complement rather than replace each other.

**Q9:** Why can a `--release 17` project still differ in bytecode when compiled with different JDKs?

**A:** `--release` constrains language/API/classfile targets, not compiler implementation/vendor/version and annotation processors.

**Q10:** If JAR SHA-256s differ, what is the next step?

**A:** Verify identical source/environment, then list archive entries, compare timestamps/manifest/contents, and use `diffoscope` to pinpoint differing files/bytes.

**Q11:** How do you produce a portable path list?

**A:** Take relative paths from a fixed root, normalize separators to `/` for logical names, then sort with a defined comparator.

**Q12:** Does passing `mvn clean verify` mean the build is reproducible?

**A:** No. Build success and passing tests are quality signals; reproducibility requires comparing artifacts across independent builds.

## 21. Checklist for Real Projects

- [ ] Clearly define which artifacts must be byte-for-byte reproducible: JAR, sources, POM, ZIP, image...
- [ ] Pin Git commit/tag and verify clean source bytes.
- [ ] Pin Maven distribution, JDK vendor/build, or document the supported matrix.
- [ ] Pin plugin versions, annotation processors, and dependencies appropriately.
- [ ] Avoid dynamic dependency versions/mutable SNAPSHOTs outside policy.
- [ ] Declare `project.build.sourceEncoding=UTF-8` and configure related plugins.
- [ ] Establish text EOL/BOM policy with `.gitattributes` and editor settings.
- [ ] Do not filter binary resources as text.
- [ ] Configure `propertiesEncoding` if filtering Java properties with a specific encoding.
- [ ] Set `project.build.outputTimestamp` or a supported reproducible timestamp mechanism.
- [ ] Do not embed `now()`, username, hostname, or absolute paths into published outputs.
- [ ] Sort directory entries, collections, and generated maps before writing contents.
- [ ] Sort by **portable relative path**, not absolute path.
- [ ] Normalize path separators and filenames for filesystem constraints.
- [ ] Use `Locale.ROOT`/explicit locale for machine-readable formatting.
- [ ] Use UTC/fixed time inputs for metadata needing determinism.
- [ ] Use explicit UTF-8 when Java reads/writes resources/outputs.
- [ ] Use fixed LF if serialized formats require identical bytes.
- [ ] Run `artifact:check-buildplan` to spot plugin versions with known issues.
- [ ] Compare JAR SHA-256s across two `clean package` runs, then across two different paths.
- [ ] Run `artifact:compare` against a reference artifact when appropriate.
- [ ] On mismatch, use `jar tf`/`zipinfo`/`diffoscope` to find root cause.
- [ ] Run rebuilds on an independent runner if true reproducibility proof is needed.
- [ ] Save source commit, toolchain, build command, environment, and hashes as release evidence.
- [ ] Do not treat build reproducibility as a substitute for testing/security scans.

**Conclusion:** Maven reproducibility does not depend solely on timestamps inside the JAR. **File ordering** determines byte order when serializing/archiving; **encoding and EOL** determine text bytes; **locale/timezone** determine formatting; **paths** and filesystems can leak workspace names, separators, and metadata into artifacts. Fix/normalize every influential input, pin toolchains/plugins, and **compare actual artifacts via SHA-256 or Maven Artifact Plugin**, rather than inferring reproducibility from `BUILD SUCCESS`.

## Official References

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven — Reproducible/Verifiable Builds](https://cwiki.apache.org/confluence/spaces/MAVEN/pages/74682318/Reproducible+Verifiable+Builds)
- [Maven JAR Plugin — jar:jar outputTimestamp](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Maven Compiler Plugin — compiler:compile encoding](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Maven Resources Plugin — resources:resources](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Maven Resources Plugin — Character Encoding](https://maven.apache.org/plugins/maven-resources-plugin/examples/encoding.html)
- [Maven — Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Maven Artifact Plugin 3.7.0 — artifact:compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Maven Artifact Plugin 3.7.0 — artifact:check-buildplan](https://maven.apache.org/plugins/maven-artifact-plugin/check-buildplan-mojo.html)
- [Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [Reproducible Builds — SOURCE_DATE_EPOCH](https://reproducible-builds.org/docs/source-date-epoch/)

*This lab uses Java 17, Maven 3.9.x, Maven JAR Plugin 3.4.2, Resources Plugin 3.5.0, Compiler Plugin 3.13.0, Artifact Plugin 3.7.0, and JUnit Jupiter 5.11.4. Specific SHA-256 hashes depend on real binaries, so no fixed values are fabricated. Examples are designed for learners to build and verify independently, without claiming builds/hash comparisons were executed externally.*
