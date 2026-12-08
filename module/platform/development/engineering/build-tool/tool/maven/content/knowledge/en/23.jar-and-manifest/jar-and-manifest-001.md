# Maven JAR Plugin and the Main Artifact of packaging=jar

## 1. Objective

When a Maven project declares `<packaging>jar</packaging>`, Maven's default lifecycle binds the `jar:jar` goal of the **Maven JAR Plugin** to the `package` phase. After source code is compiled and resources are processed, the plugin creates a JAR file containing the product's classes and resources. That JAR is normally the **main artifact**: the primary output bound to the project's Maven coordinates, with an empty classifier.

For example:

```xml
<groupId>demo</groupId>
<artifactId>jar-artifact-lab</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
```

When using the default build directory and filename, the command:

```bash
mvn -B clean package
```

typically produces:

```text
target/jar-artifact-lab-1.0.0.jar
```

This lesson explains **packaging – lifecycle – plugin – goal – main artifact**, the files inside a JAR, `META-INF/MANIFEST.MF`, how to make a JAR runnable, runtime dependencies issues, attached artifacts with classifiers, install/deploy, and verifying output in CI.

**What not to confuse:** a generated JAR does not prove that unit tests ran, does not guarantee it contains all dependencies, and is not automatically runnable via `java -jar`. Those requirements must be verified separately.

## 2. Distinguishing the Components

| Concept | Example | Meaning |
| --- | --- | --- |
| Packaging | `jar` | Primary artifact type and lifecycle bindings |
| Build phase | `package` | Milestone in the default lifecycle |
| Plugin | `org.apache.maven.plugins:maven-jar-plugin:3.4.2` | JAR packaging tool |
| Goal | `jar:jar` | Creates a JAR from the current project |
| GAV | `demo:jar-artifact-lab:1.0.0` | Identifier `groupId:artifactId:version` |
| Main artifact | `jar-artifact-lab-1.0.0.jar` | Primary JAR, extension `jar`, empty classifier |
| Attached artifact | `jar-artifact-lab-1.0.0-tests.jar` | Supplemental artifact with a classifier, does not replace the main JAR |
| Manifest | `META-INF/MANIFEST.MF` | JAR metadata, may contain `Main-Class` |
| Main resource | `src/main/resources/messages/greeting.txt` | Data going into `target/classes` and the JAR |
| Test output | `target/test-classes` and `target/surefire-reports` | Test classes/reports, not included in the default main JAR |

A Maven artifact is resolved by groupId/artifactId/version plus type/extension and classifier when needed. Never equate the **filename in `target`** with the artifact's identity in a local/remote repository.

## 3. Default Lifecycle with packaging=jar

In a commonly configured Java `jar` project:

```text
process-resources       → resources:resources
                           copy src/main/resources → target/classes
compile                 → compiler:compile
                           compile src/main/java → target/classes
process-test-resources  → resources:testResources
test-compile            → compiler:testCompile
test                    → surefire:test
package                 → jar:jar
                           target/classes → target/*.jar
verify                  → additional verification goals if configured
install                 → install artifact into the local Maven repository
deploy                  → deploy artifact to a remote repository
```

Maven has many phases between these lines; the diagram only lists key goals related to JARs. Specific bindings may vary by packaging, Maven/plugin versions, parent, profiles, and declared executions.

Compare:

```bash
mvn -B test
mvn -B package
mvn -B verify
mvn -B clean package
mvn -B org.apache.maven.plugins:maven-jar-plugin:3.4.2:jar
```

- `test` runs up to the test phase, normally **without** creating the JAR at `package`.
- `package` runs all required preceding phases, then packages.
- `verify` goes through `package` and continues to configured subsequent checks.
- `clean package` deletes old outputs then runs to `package`, helping uncover errors masked by cached files in `target`.
- Invoking `jar:jar` directly **does not automatically run the full lifecycle before the package phase**. If `target/classes` is empty or stale, the plugin may produce a JAR missing classes/resources.

**Recommendation:** CI should run `mvn -B clean verify` or a lifecycle command suited to testing and release requirements, not use a standalone `jar:jar` goal as a substitute for compile/test.

## 4. What Does the jar:jar Goal Package?

The Maven JAR Plugin reads files from the **classes directory**, defaulting to `${project.build.outputDirectory}`, typically `target/classes`. The Compiler Plugin has generated `.class` files there; the Resources Plugin has copied resources there.

Example before packaging:

```text
target/classes/
├── demo/jar/JarApp.class
└── messages/greeting.txt
```

The output JAR may contain:

```text
META-INF/
META-INF/MANIFEST.MF
META-INF/maven/demo/jar-artifact-lab/pom.xml
META-INF/maven/demo/jar-artifact-lab/pom.properties
demo/jar/JarApp.class
messages/greeting.txt
```

Entries under `META-INF/maven` are normally added by Maven Archiver by default; archive configuration can alter this behavior. An actual JAR file also contains directory entries and other metadata, so the list above only illustrates key paths.

Under the standard layout:

- Classes in `src/main/java` after compilation → `target/classes` → **main JAR**.
- Files in `src/main/resources` after copying → `target/classes` → **main JAR**.
- Classes in `src/test/java` → `target/test-classes` → **not in the default main JAR**.
- Files in `src/test/resources` → `target/test-classes` → **not in the default main JAR**.
- Reports in `target/surefire-reports` → **not in the default main JAR**.

Key point: the JAR Plugin **does not compile Java**. It packages bytecode/resources already produced by earlier plugins. If a test class is misconfigured and lands in `target/classes`, the JAR Plugin may include it in the archive; there is no universal rule that “every class named Test is excluded”.

## 5. Important Parameters of the Maven JAR Plugin

For plugin version `3.4.2`, notable options include:

| Parameter | Role |
| --- | --- |
| `classesDirectory` | Input directory, defaults to `${project.build.outputDirectory}` |
| `outputDirectory` | Directory where the JAR is written, defaults to `${project.build.directory}` |
| `finalName` / `project.build.finalName` | Filename during build, typically defaults to `artifactId-version` |
| `classifier` | When present, creates/attaches a supplemental JAR instead of the main artifact |
| `includes` | Paths permitted into the JAR, relative to the input directory |
| `excludes` | Paths excluded from the JAR |
| `archive` | Maven Archiver: manifest, custom entries, metadata, etc. |
| `skipIfEmpty` | Skips archive creation if there is no content, when enabled |
| `forceCreation` | Forces JAR recreation even when inputs are considered unchanged |
| `outputTimestamp` | Timestamp of archive entries to support reproducible builds |
| `detectMultiReleaseJar` | Detects multi-release JAR layout when appropriate |

Do not confuse `<archive>` with compiler configuration: it does not determine whether Java sources compile successfully. Check the documentation for the **exact plugin version**, as parameters/defaults can differ across plugin releases.

### 5.1. includes/excludes Are Relative to the Input Directory

Example **configuration snippet**, not a complete POM:

```xml
<configuration>
    <excludes>
        <exclude>internal/debug/**</exclude>
        <exclude>config/local-only.properties</exclude>
    </excludes>
</configuration>
```

These paths are normally resolved relative to `target/classes`, **not** `src/main/java`. If you accidentally exclude `META-INF/services` or a framework-required resource, the JAR may still build but behave incorrectly at runtime.

Do not rely on excludes as the sole measure for securing secrets. If a credential already lives in the repository or was previously published, excluding it from a new JAR does not resolve the leak.

### 5.2. skipIfEmpty Does Not Fix “Not Compiled” Errors

`skipIfEmpty` does not generate bytecode when `target/classes` is empty. If an application is supposed to have many classes yet the JAR is empty, check source roots, Compiler Plugin, lifecycle command, includes/excludes, and `classesDirectory`—do not merely toggle `skipIfEmpty`.

### 5.3. forceCreation and Post-Processing Plugins

The JAR Plugin has a mechanism to avoid recreating the archive if the output is considered unchanged. When another plugin such as Shade **modifies the JAR file after the JAR Plugin creates it**, subsequent incremental builds may encounter issues due to the post-processed file. `forceCreation=true` can be useful to force regenerating the main JAR before the next processing step, but you must verify goal ordering and which plugin owns the final artifact. Do not enable it as a catch-all fix for every build discrepancy.

## 6. finalName and Maven Coordinates Are Not the Same

A POM with GAV:

```xml
<groupId>demo</groupId>
<artifactId>jar-artifact-lab</artifactId>
<version>1.0.0</version>
```

typically produces:

```text
target/jar-artifact-lab-1.0.0.jar
```

If you change it to:

```xml
<build>
    <finalName>my-service</finalName>
</build>
```

the local file may become:

```text
target/my-service.jar
```

**However, the project coordinates remain `demo:jar-artifact-lab:1.0.0`.** During `mvn install`/`mvn deploy`, Maven uses a repository layout based on GAV and artifact type/classifier, rather than treating an arbitrary local filename as new coordinates.

If the goal is to change the identity that other projects depend on, you must change `groupId/artifactId/version` following the release process. `finalName` usually serves file naming in `target` or distributions. CI should identify the exact output path rather than hardcoding a filename that no longer matches the POM.

## 7. Main Artifact: Why Must the Classifier Be Empty?

Maven has the concept of a **main artifact** per project. With `packaging=jar`, it is normally the JAR with no classifier, consumed via a simple dependency:

```xml
<dependency>
    <groupId>demo</groupId>
    <artifactId>jar-artifact-lab</artifactId>
    <version>1.0.0</version>
</dependency>
```

A dependency that does not specify a classifier targets the matching main artifact; it will not automatically pick `-tests.jar`, `-sources.jar`, or a supplemental JAR just because the filename shares the same base.

### 7.1. Do Not Run jar:jar Without a Classifier Twice

The default `jar` lifecycle **already has** a binding that creates the main JAR in `package`. If you add a new execution:

```xml
<execution>
    <id>extra-jar</id>
    <phase>package</phase>
    <goals>
        <goal>jar</goal>
    </goals>
</execution>
```

without a classifier, Maven may try to create the main artifact a second time and the JAR Plugin will fail, requiring a classifier for the supplemental artifact.

If you need to **customize the main JAR**, configure the plugin for the default binding. If you need **another JAR**, declare a classifier on the additional execution.

### 7.2. Example of an Attached JAR with a Classifier

Illustrative plugin snippet:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <id>attach-client-jar</id>
            <phase>package</phase>
            <goals>
                <goal>jar</goal>
            </goals>
            <configuration>
                <classifier>client</classifier>
                <includes>
                    <include>demo/client/**</include>
                </includes>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This configuration only makes sense if the project **actually has** classes in `demo/client` and is properly combined with the existing plugin declaration. It is not included in the runnable example in Section 12.

When successful, the project may produce:

```text
target/jar-artifact-lab-1.0.0.jar
target/jar-artifact-lab-1.0.0-client.jar
```

The first file is **main**; the second is **attached**. A consumer wanting to use the attached JAR must request the classifier:

```xml
<dependency>
    <groupId>demo</groupId>
    <artifactId>jar-artifact-lab</artifactId>
    <version>1.0.0</version>
    <type>jar</type>
    <classifier>client</classifier>
</dependency>
```

An attached JAR **does not automatically replace** the main artifact, and an artifact with a classifier does not always have the same public API/dependencies as the main JAR.

### 7.3. Test JAR, Source JAR, and Javadoc JAR

The Maven JAR Plugin also has the `jar:test-jar` goal to package `target/test-classes` into a JAR typically with classifier `tests`; this goal **does not run automatically in every `packaging=jar` project**. A source JAR is usually created by the Maven Source Plugin; a Javadoc JAR is created by the Maven Javadoc Plugin.

Hypothetical files:

```text
jar-artifact-lab-1.0.0.jar
jar-artifact-lab-1.0.0-tests.jar
jar-artifact-lab-1.0.0-sources.jar
jar-artifact-lab-1.0.0-javadoc.jar
```

do not appear together by default. The corresponding plugin/execution is required.

If sharing test utilities via a test JAR, remember that the producer's `test`-scoped dependencies are not automatically carried over completely to the consumer like a primary runtime library. Large projects often choose a **dedicated test-support module** to manage APIs and dependencies more clearly.

## 8. JAR and Manifest: What Does Main-Class Mean?

A JAR is a Java-defined ZIP archive. The standard path for the manifest is:

```text
META-INF/MANIFEST.MF
```

A manifest may contain:

```text
Manifest-Version: 1.0
Main-Class: demo.jar.JarApp
Implementation-Title: jar-artifact-lab
Implementation-Version: 1.0.0
```

These are **the lines to inspect**, not a fixed complete manifest. An archive may include additional Maven/JDK metadata or other attributes.

### 8.1. java -jar Requires Main-Class

To run:

```bash
java -jar target/jar-artifact-lab-1.0.0.jar
```

The Java launcher needs to know the entrypoint class via `Main-Class`, and that class must have an appropriate `public static void main(String[] args)` method.

If `Main-Class` is not configured, a library JAR is still a valid product, though `java -jar` may report:

```text
no main manifest attribute, in target/jar-artifact-lab-1.0.0.jar
```

This is a typical error form, with no guarantee of the exact message across every OS/JDK. **Not every library JAR needs an entrypoint.**

### 8.2. Configuring Main-Class with Maven Archiver

Under `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>demo.jar.JarApp</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

The `<archive><manifest><mainClass>` element is supported by Maven Archiver and writes `Main-Class` into the manifest. It **does not compile**, **does not run tests**, and **does not automatically find the right main class** if you declare an incorrect name.

### 8.3. Main-Class Does Not Mean Dependencies Are Bundled

Maven Archiver also supports:

```xml
<archive>
    <manifest>
        <mainClass>demo.jar.JarApp</mainClass>
        <addClasspath>true</addClasspath>
        <classpathPrefix>lib/</classpathPrefix>
    </manifest>
</archive>
```

The manifest may reference:

```text
Main-Class: demo.jar.JarApp
Class-Path: lib/commons-lang3-3.14.0.jar
```

**However, the `Class-Path` attribute does not copy dependency JARs** into `lib`. If the distribution requires `lib/commons-lang3-3.14.0.jar`, you must create and distribute that file in the right location. By default, the Maven JAR Plugin packages classes/resources of **the project itself**, not turning every dependency into classes inside the main JAR.

This explains why `java -jar` can throw `NoClassDefFoundError` even when the manifest has a valid `Main-Class`.

## 9. Library JAR, Thin Executable JAR, and Fat JAR

| Type | Primary Content | Characteristics |
| --- | --- | --- |
| Library JAR | Classes/resources used by other projects | Usually does not need `Main-Class` |
| Thin executable JAR | Product classes/resources, has `Main-Class` | Requires external dependencies on the classpath if the app uses them |
| Fat/uber JAR | Classes/resources + bundled/merged dependencies | Requires specialized packaging/transformer plugins |
| Framework repackaged JAR | Framework-specific layout/launcher | E.g., Spring Boot Maven Plugin |

The Maven JAR Plugin **does not create fat JARs on its own**. A project may use the Maven Shade Plugin, Assembly Plugin, or Spring Boot Maven Plugin to produce a distribution with dependencies, but their mechanisms differ: merging classes, relocating packages, handling `META-INF/services`, adding a boot loader, or attaching a classifier.

When using a post-processing plugin, ask: **which artifact is the final main artifact?** A plugin may replace the main JAR or produce a JAR with a classifier. Do not guess by picking the largest filename in `target`.

### 9.1. java -cp Syntax When Dependencies Are External

For a project with external runtime JARs and class `demo.app.Main`, for example on Linux/macOS:

```bash
java -cp "target/my-app.jar:lib/*" demo.app.Main
```

On Windows PowerShell:

```powershell
java -cp "target\my-app.jar;lib\*" demo.app.Main
```

This is only a **syntax example**, not a command for the sample Java project below. The `lib` directory must contain actual dependency JARs. On Windows, the classpath separator is `;`, whereas on POSIX-like systems it is usually `:`. With `java -jar`, how the Java launcher handles the application classpath differs from `java -cp ... Main`; you cannot fix missing dependencies by arbitrarily appending `-cp` alongside `-jar`.

## 10. How Maven Determines Filenames and Metadata in a JAR

By default, `project.build.finalName` is usually `${project.artifactId}-${project.version}`. Setting:

```xml
<build>
    <finalName>my-tool</finalName>
</build>
```

can change the local file in `target` to `my-tool.jar`, **without** changing the GAV upon install/deploy.

Inside the JAR there may be:

```text
META-INF/maven/demo/jar-artifact-lab/pom.xml
META-INF/maven/demo/jar-artifact-lab/pom.properties
```

This metadata is useful for tracing build origin, though it does not by itself prove the file is safe or that bytes from a repository are trustworthy. A rigorous release process also checks checksums, provenance, and release-overwrite prohibition policies.

### 10.1. outputTimestamp and Reproducibility

JAR Plugin 3.4.2 supports `outputTimestamp` and defaults to reading `${project.build.outputTimestamp}` when present. For example:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This helps stabilize entry timestamps in the archive. However, it **does not guarantee identical checksums** if plugins/JDKs, inputs, resource filtering, generated code, manifest, filesystem ordering, or post-processing steps still vary.

In production, pick the timestamp from a deterministic build/release source rather than defaulting every project to the fixed value from this exercise.

### 10.2. Multi-Release JARs Are a Special Case

A multi-release JAR can contain version-specific classes under `META-INF/versions/<N>/` and `Multi-Release: true` in the manifest so the JVM selects the appropriate implementation. JAR Plugin 3.4.x can detect this layout, but **does not automatically generate classes for multiple Java releases** from a single `maven.compiler.release`. Compiling each release separately, placing classes in the proper layout, and testing on multiple JDKs require additional configuration.

Do not turn the ordinary Java 17 JAR example in Section 12 into a multi-release JAR unless genuinely needed.

## 11. Pinning the Maven JAR Plugin Version

A single-module project can declare:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</build>
```

Multi-module projects can put the version in the parent's `<build><pluginManagement>` so inheriting modules use the same version:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

**Note:** `pluginManagement` manages versions/configuration and does not automatically trigger custom goals. However, in a `packaging=jar` project, the default lifecycle already binds `jar:jar`, so the managed version can apply to that binding.

A parent POM is only inherited when a child properly declares `<parent>`, not merely because an aggregator lists `<modules>`. Inspect the effective POM of each critical module to confirm the actual version.

According to Maven JAR Plugin `3.4.2` documentation, the plugin requires at least Maven 3.6.3 and JDK 8 **for the plugin itself**. This lesson's runnable example uses Java 17, so JDK 17+ is still required to compile and run the code.

## 12. Hands-On Java 17 + JUnit Jupiter 5 Project

We create the `jar-artifact-lab` project, containing a Vietnamese resource, a Java class that processes the resource, three unit tests, a main JAR configured with `Main-Class`, and an optional Java tool to inspect the artifact **after packaging**.

### 12.1. Project Structure

```text
jar-artifact-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/demo/jar/JarApp.java
│   │   └── resources/messages/greeting.txt
│   └── test/java/demo/jar/JarAppTest.java
└── tools/InspectJar.java
```

The file in `tools` is not part of the default Maven source roots; it uses Java source-file mode to verify the JAR after building, rather than being a product class.

### 12.2. Complete POM

File `jar-artifact-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>jar-artifact-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>demo.jar.JarApp</mainClass>
                        </manifest>
                        <manifestEntries>
                            <Implementation-Title>${project.artifactId}</Implementation-Title>
                            <Implementation-Version>${project.version}</Implementation-Version>
                        </manifestEntries>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation of key points:

- `packaging=jar` invokes `jar:jar` via the default lifecycle; no second execution needs to be declared for the main artifact.
- `maven.compiler.release=17` tells the compiler to target Java release 17; it does not install a JDK.
- `<mainClass>demo.jar.JarApp</mainClass>` adds `Main-Class` so `java -jar` can run.
- `Implementation-Title` and `Implementation-Version` populate the manifest from POM values.
- `project.build.outputTimestamp` supports reproducibility of entry timestamps.
- JUnit only has `test` scope; the application requires no runtime dependencies outside the JDK.
- Surefire runs unit tests and fails if no tests are found per the `failIfNoTests` setting; you must inspect actual reports to verify.

### 12.3. Java 17 Source Code

File `src/main/java/demo/jar/JarApp.java`:

```java
package demo.jar;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class JarApp {
    private JarApp() {
    }

    public static String readResource(String absolutePath) throws IOException {
        if (absolutePath == null || !absolutePath.startsWith("/")) {
            throw new IllegalArgumentException(
                    "resource path must start with /");
        }
        try (InputStream input =
                     JarApp.class.getResourceAsStream(absolutePath)) {
            if (input == null) {
                throw new IOException("Missing resource: " + absolutePath);
            }
            return new String(
                    input.readAllBytes(), StandardCharsets.UTF_8).strip();
        }
    }

    public static String message() throws IOException {
        return "JAR demo: " + readResource("/messages/greeting.txt");
    }

    public static void main(String[] args) throws IOException {
        System.out.println(message());
    }
}
```

Use `Class.getResourceAsStream` to read from the **classpath**, rather than reading a file with `Path.of("src/main/resources/...")`. That way the same code works whether the resource is in `target/classes` or inside the packaged JAR.

`InputStream.readAllBytes()` and `String.strip()` are available in Java 17. `strip()` removes trailing newlines from the text file, preventing unintended blank lines in stdout.

### 12.4. UTF-8 Resource File

File `src/main/resources/messages/greeting.txt`:

```text
Xin chào Maven!
```

The Resources Plugin copies it to `target/classes/messages/greeting.txt`. The JAR Plugin packages the corresponding entry as `messages/greeting.txt`. The leading `/` in `getResourceAsStream("/messages/greeting.txt")` means looking up from the classpath root.

### 12.5. Java Tests

File `src/test/java/demo/jar/JarAppTest.java`:

```java
package demo.jar;

import org.junit.jupiter.api.Test;
import java.io.IOException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class JarAppTest {
    @Test
    void readsMainResource() throws IOException {
        assertEquals("Xin chào Maven!",
                     JarApp.readResource("/messages/greeting.txt"));
    }

    @Test
    void makesExpectedMessage() throws IOException {
        assertEquals("JAR demo: Xin chào Maven!", JarApp.message());
        assertNotNull(JarApp.class.getResource("/messages/greeting.txt"));
    }

    @Test
    void rejectsMissingResource() {
        IOException error = assertThrows(IOException.class,
                () -> JarApp.readResource("/missing.txt"));
        assertEquals("Missing resource: /missing.txt",
                     error.getMessage());
    }
}
```

The three tests verify that the resource can be found on the classpath, the application returns the expected string, and an error is thrown when a resource is missing. Because tests run before the `package` phase, they **do not yet** prove the final JAR contains the right entries; the artifact must be inspected in the following steps.

### 12.6. Build and Stdout

From the `jar-artifact-lab` directory:

```bash
mvn -version
mvn -B clean package
```

With an appropriate Maven/JDK/repository environment, Surefire runs **3 tests, 0 failures, 0 errors, 0 skipped** and the JAR Plugin creates:

```text
target/jar-artifact-lab-1.0.0.jar
```

Test reports are in `target/surefire-reports`. Do not look solely at `BUILD SUCCESS`; verify the actual number of executed tests.

Run the JAR:

```bash
java -jar target/jar-artifact-lab-1.0.0.jar
```

Exact stdout **of the Java command alone**:

```text
JAR demo: Xin chào Maven!
```

With a suitable Java 17/UTF-8 terminal, the Vietnamese text renders properly. Alternatively:

```bash
java -cp target/jar-artifact-lab-1.0.0.jar demo.jar.JarApp
```

prints the same string. `java -jar` reads the main class from the manifest, whereas `java -cp ... demo.jar.JarApp` takes the main class directly from the CLI.

### 12.7. Inspecting the Entry List with jar tf

```bash
jar tf target/jar-artifact-lab-1.0.0.jar
```

You should find:

```text
META-INF/MANIFEST.MF
demo/jar/JarApp.class
messages/greeting.txt
```

The main JAR **should not contain**:

```text
demo/jar/JarAppTest.class
org/junit/jupiter/api/Test.class
```

Because test classes reside in `target/test-classes` and JUnit is a test dependency, they are not automatically bundled into the main JAR. Actual `jar tf` output contains many other entries, such as directories and Maven metadata; do not treat the minimal list above as the exact complete contents.

### 12.8. Inspecting the Manifest

On Linux/macOS:

```bash
mkdir -p jar-inspection
(cd jar-inspection && jar xf ../target/jar-artifact-lab-1.0.0.jar META-INF/MANIFEST.MF)
cat jar-inspection/META-INF/MANIFEST.MF
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path jar-inspection | Out-Null
Push-Location jar-inspection
jar xf ..\target\jar-artifact-lab-1.0.0.jar META-INF/MANIFEST.MF
Pop-Location
Get-Content .\jar-inspection\META-INF\MANIFEST.MF
```

Look for the attributes requested by the POM:

```text
Main-Class: demo.jar.JarApp
Implementation-Title: jar-artifact-lab
Implementation-Version: 1.0.0
```

These are only **the lines to verify**, not the entire manifest. Manifests have line-wrapping rules; a long value can span multiple physical lines. For automated QA, use the Java API to parse attributes rather than just grepping raw text.

### 12.9. Java 17 Reading the Final Artifact with JarFile

Optional file `tools/InspectJar.java`:

```java
import java.util.jar.Attributes;
import java.util.jar.JarFile;

public final class InspectJar {
    private InspectJar() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("pass one JAR path");
        }
        try (JarFile jar = new JarFile(args[0])) {
            String entrypoint = jar.getManifest()
                    .getMainAttributes()
                    .getValue(Attributes.Name.MAIN_CLASS);
            System.out.println("Main-Class: " + entrypoint);
            System.out.println("App class: "
                    + (jar.getEntry("demo/jar/JarApp.class") != null));
            System.out.println("Greeting: "
                    + (jar.getEntry("messages/greeting.txt") != null));
            System.out.println("Test class: "
                    + (jar.getEntry("demo/jar/JarAppTest.class") != null));
        }
    }
}
```

Java 17 supports running source files directly:

```bash
java tools/InspectJar.java target/jar-artifact-lab-1.0.0.jar
```

With the example's JAR, exact stdout:

```text
Main-Class: demo.jar.JarApp
App class: true
Greeting: true
Test class: false
```

This tool is not inside `src/main/java`, so it is not included in the JAR. If `tools/InspectJar.java` has not been created yet, the command will not run. It inspects the **packaged artifact**, complementing JUnit tests which run before packaging.

## 13. Main JAR and Maven install/deploy

Once the main JAR has been created, `install` and `deploy` use the artifact attached to the project along with its POM.

```bash
mvn -B clean install
```

Normally installs `demo:jar-artifact-lab:1.0.0` into the local Maven repository:

```text
~/.m2/repository/demo/jar-artifact-lab/1.0.0/
├── jar-artifact-lab-1.0.0.pom
└── jar-artifact-lab-1.0.0.jar
```

The default path may differ if settings override the local repository. Other metadata/auxiliary files are not listed.

`mvn deploy` pushes the artifact to a remote repository **only when** the project and environment have proper `distributionManagement`, credentials, and publish permissions. The sample exercise has no real publish server, so practicing deploy is unnecessary. Never run deploy against a production repository just to test creating a JAR.

A consumer using a default dependency with no classifier looks up the main JAR by the project's GAV and POM metadata. Therefore, never create only an attached JAR with a classifier and expect default consumers to pick it up.

## 14. Multi-Module: Each Module Has Its Own Main Artifact

Example:

```text
workspace/
├── pom.xml          (packaging=pom)
├── shared/pom.xml   (packaging=jar)
├── service/pom.xml  (packaging=jar)
└── web/pom.xml      (packaging=war)
```

When running `mvn -B clean package` from the root:

- Root `packaging=pom` has a **POM main artifact** and does not invoke the JAR Plugin to build a main JAR by default.
- `shared` has its own module main JAR.
- `service` has its own module main JAR.
- `web` uses `war` packaging, typically packaged by the Maven WAR Plugin.
- If `service` uses classes from `shared`, `service` must declare the dependency with the proper GAV; merely listing modules in an aggregator does not create a classpath dependency.

Do not point one module's source/resource directory straight at `../other-module/target/classes` just to “bundle a JAR”; that relies on filesystem output and build order, breaking the artifact contract.

A parent POM can manage the Maven JAR Plugin version in `pluginManagement`, but only children that **properly inherit the parent via `<parent>`** receive the configuration. For important modules, inspect the effective POM and actual artifact rather than guessing from the aggregator.

## 15. JAR QA in CI: Do Not Look Only at the Filename

A solid pipeline for `packaging=jar` should:

1. Check out the exact source commit.
2. Select an approved Maven/JDK version, preferring Maven Wrapper if managed by the project.
3. Run `mvn -B clean verify` with real tests, without skipping.
4. Read test reports and exit code, confirming the expected test count.
5. Identify the main JAR (empty classifier), without mistaking an attached JAR for it.
6. Use `jar tf` to verify expected classes/resources are present.
7. Read `MANIFEST.MF` to confirm `Main-Class` when the product needs to be executable.
8. Run a smoke test using the **packaged JAR**, not only via the IDE or test classpath.
9. Check for entries that **must not be present**, such as test fixtures, secrets, or logs.
10. Verify checksums/provenance and publish after QA passes.

QA commands for the example:

```bash
mvn -B clean verify
jar tf target/jar-artifact-lab-1.0.0.jar
java -jar target/jar-artifact-lab-1.0.0.jar
java tools/InspectJar.java target/jar-artifact-lab-1.0.0.jar
```

**Checking absence** is equally important: test classes, `target/surefire-reports`, and the JUnit library must not accidentally end up inside the main JAR. If another plugin repackages the artifact, re-run these checks on **the final artifact actually deployed**.

### 15.1. Checksum

Linux/macOS:

```bash
sha256sum target/jar-artifact-lab-1.0.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 target\jar-artifact-lab-1.0.0.jar
```

There is no fixed checksum in this lesson: it depends on the actual artifact bytes, JDK/plugin, and environment. If two clean builds from the same commit yield different hashes, check timestamps, generated resources, plugin versions, and non-deterministic inputs.

### 15.2. Inspecting JAR Binaries and Non-Java Resources

If you have PNGs, PDFs, fonts, or binary configuration files, do not blindly enable Maven Resources filtering on those files. Compare the SHA-256 of the input and extracted entry when byte preservation must be verified. A JAR with the right entry name whose resource was corrupted by filtering is not a valid output.

## 16. Common Issues and Isolation

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No `target/*.jar` | `package` phase did not run or build failed earlier | Check command and logs; try `mvn -B clean package` |
| JAR exists but lacks `.class` files | Compiler did not run, wrong source roots, wrong `classesDirectory` | Check `target/classes` and `jar tf` |
| JAR has classes but lacks resources | Resources Plugin did not copy or file was excluded | Check `target/classes`, includes/excludes |
| `no main manifest attribute` | Missing `Main-Class` | Configure `archive.manifest.mainClass` if an executable JAR |
| `Could not find or load main class` | Wrong `mainClass` FQCN or class not in JAR | Inspect manifest, check package/path |
| `NoClassDefFoundError` | Missing runtime dependency | Compare dependency graph and runtime classpath |
| Runs in IDE but `java -jar` fails | IDE supplies a different classpath than the artifact | Smoke test the final JAR |
| Test classes appear in main JAR | Test output mixed into main output or custom packaging | Check source roots and archive entries |
| JAR contains secrets | Resource/config was unintentionally packaged | Fix secret management and handle published artifacts |
| Packaging JAR twice throws an error | Added `jar:jar` execution without a classifier | Use a classifier for supplemental JARs or remove the extra execution |
| `-tests.jar` exists but consumer cannot find it | Consumer requests main JAR or lacks classifier | Check GAV, classifier, type |
| Local filename differs from repo artifact name | `finalName` differs from `artifactId-version` | Do not confuse filename with coordinates |
| POM packaging produces no JAR | `packaging=pom` does not bind default JAR goal | Confirm the proper module type |
| Empty JAR | No input or overly narrow `includes` | Check compile, resources, `skipIfEmpty` |
| JAR has `Main-Class` yet lacks libs | Manifest does not copy dependencies | Use an external classpath or dedicated packaging |
| JAR checksum changes without code changes | Different timestamps/encoding/JDK/plugin/generator | Check reproducibility and `outputTimestamp` |
| Shade/Boot produces a different JAR | Repackages/attaches/replaces artifact | Check plugin executions and final output artifact |
| `ServiceLoader` fails | Service descriptor excluded or not merged | Check `META-INF/services` inside JAR |
| Install/deploy fails after package passes | Repository/credentials/policy/metadata | Separate packaging failures from publishing failures |
| CI collects the wrong JAR | Glob picks an attached JAR or stale JAR | Clean build, check classifier and explicit paths |

### 16.1. Distinguishing Build Failure from Runtime Failure

If `mvn clean package` fails before `jar:jar` due to tests, fix the tests/code rather than changing the manifest. If Maven `package` succeeds yet `java -jar` fails, check **`Main-Class`, bytecode/JDK runtime, resources, and dependencies**. If execution works yet `mvn deploy` fails, check **`distributionManagement`, credentials/repository policy**, rather than immediately suspecting JAR contents.

### 16.2. When Shade/Boot/Assembly Intervenes

These plugins can add `original-*.jar`, `*-exec.jar`, or replace the main artifact; exact filenames depend on configuration. Do not assume the largest file under `target` is the right file. Confirm which plugin **attaches** and which **replaces** the artifact prior to `install/deploy`, then QA the actual bytes being published.

## 17. Checklist When Reviewing a POM and Artifact

- [ ] Is `packaging=jar` appropriate for the intended product?
- [ ] Is the Maven JAR Plugin version pinned and compatible with Maven/JDK?
- [ ] Is the primary JAR an **empty-classifier** artifact, with attached artifacts given clear classifiers?
- [ ] Is no extra classifier-less `jar:jar` goal declared that collides with the default binding?
- [ ] Does `target/classes` contain product classes/resources before packaging?
- [ ] Does the main JAR contain required classes/resources without test outputs or secrets?
- [ ] Does `Main-Class` match the class with `main` if it needs to run via `java -jar`?
- [ ] Are runtime dependencies supplied via an appropriate mechanism, without assuming the manifest bundles libraries?
- [ ] Is `finalName` properly distinguished from `groupId/artifactId/version`?
- [ ] Do includes/excludes avoid dropping required metadata, service descriptors, or resources?
- [ ] Do multi-module builds use parent/dependency/packaging properly without pointing across module `target` directories?
- [ ] Does a clean build run real tests with Surefire reports and an appropriate exit code?
- [ ] Has a smoke test been run on **the actual final JAR**, not just in the IDE?
- [ ] Do artifact/JAR metadata, checksums, provenance, and repository policies meet release requirements?
- [ ] After post-processing, have the final artifact and `install/deploy` path been verified?

**Conclusion:** `packaging=jar` instructs Maven to build the **main JAR** via the `jar:jar` goal in the `package` phase, packaging classes/resources from `target/classes`. The main artifact has an empty classifier and is identified by GAV/type; JARs with classifiers are **attached artifacts**. The JAR Plugin does not compile, run tests, bundle dependencies, or guarantee `java -jar` has an entrypoint. Understanding lifecycle, manifest, classpath, and artifact publishing lets you build accurate, verifiable, and reliably distributable JARs.

### Official Documentation

- [Maven JAR Plugin 3.4.2 — Plugin Documentation](https://maven.apache.org/plugins-archives/maven-jar-plugin-3.4.2/plugin-info.html)
- [Apache Maven JAR Plugin — jar:jar reference](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven Archiver — Set Up the Classpath / Make the JAR Executable](https://maven.apache.org/shared/maven-archiver/examples/classpath.html)
- [Apache Maven Archiver — Manifest](https://maven.apache.org/shared/maven-archiver/examples/manifest.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html)
- [Apache Maven — Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
