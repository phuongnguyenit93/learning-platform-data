# Attaching Source Code with the Maven Source Plugin

## 1. Why Does a Java Library Need a Source JAR?

A Java project normally produces a JAR containing `.class` files. When another project uses that JAR as a dependency, the JVM executes bytecode, yet developers struggle to read the implementation without source code. A **sources JAR** lets IDEs download the matching `.java` files for a binary dependency, inspect implementations, set breakpoints, and correlate stack traces.

Under **JAR and manifest**, distinguish two artifacts:

- **Binary JAR** from the Maven JAR Plugin: typically contains `.class` files, resources, and `META-INF/MANIFEST.MF`.
- **Sources JAR** from the Maven Source Plugin: contains source files gathered from source roots plus selected metadata/resources per configuration; filenames normally end with `-sources.jar`.

For example, a Maven project with:

```text
groupId    = dev.course
artifactId = source-attach-demo
version    = 1.0.0-SNAPSHOT
packaging  = jar
```

If the Source Plugin is properly configured, after `mvn clean package` you will see:

```text
target/source-attach-demo-1.0.0-SNAPSHOT.jar
target/source-attach-demo-1.0.0-SNAPSHOT-sources.jar
```

Both files share the same base coordinates, yet the **source JAR has classifier `sources`**. By default, Source Plugin 3.4.0 uses `<attach>true</attach>` so Maven can treat the source JAR as an **attached artifact** in subsequent phases.

The aim of this lesson is to produce both artifacts, inspect their contents, and understand why a generated source JAR **might not be attached** if POM configuration disables attachment.

## 2. Source Plugin Does Not Replace JAR Plugin or Javadoc Plugin

| Artifact | File Example | Typical Contents | Tool |
| --- | --- | --- | --- |
| Binary JAR | `demo-1.0.jar` | `.class`, manifest, resources | `maven-jar-plugin` |
| Sources JAR | `demo-1.0-sources.jar` | `.java` sources and related items | `maven-source-plugin` |
| Javadoc JAR | `demo-1.0-javadoc.jar` | HTML API documentation | `maven-javadoc-plugin` |
| Compiled test JAR | `demo-1.0-tests.jar` | Test `.class` files | `maven-jar-plugin:test-jar` |
| Test sources JAR | `demo-1.0-test-sources.jar` | Test `.java` files | `maven-source-plugin:test-jar-no-fork` |

**A sources JAR is not an executable JAR.** Do not run `java -jar ...-sources.jar` expecting the JVM to compile the Java files inside on the fly. A standard JVM requires bytecode and an appropriate runtime classpath. Nor is a source JAR a bytecode decompiler: it packages the actual source files present in the project at build time.

IDEs can automatically associate the `sources` artifact with the binary artifact using `groupId/artifactId/version/classifier`; consumers **should not add the sources JAR to runtime dependencies** just to browse code.

## 3. “Creating a Source JAR” and “Attaching a Source JAR” Are Two Operations

Maven has one **primary artifact** and can have multiple **attached artifacts**.

For example:

```text
Primary artifact
  groupId    = dev.course
  artifactId = source-attach-demo
  version    = 1.0.0-SNAPSHOT
  type       = jar
  classifier = (none)

Attached sources artifact
  groupId    = dev.course
  artifactId = source-attach-demo
  version    = 1.0.0-SNAPSHOT
  type       = jar
  classifier = sources
```

When the Source Plugin runs:

1. It locates source roots and packages source files into an archive in the build directory.
2. When `attach=true`, it registers the archive as an attached artifact of the Maven project.
3. Subsequent `install`/`deploy` phases and supporting plugins can then include this attached artifact.

If `attach=false`, the plugin can still write the sources JAR into `target/`, yet **does not register it as an attachment**. Thus, merely checking file existence with `jar tf` is **not enough** to conclude Maven installed or published it.

Do not “attach” by copying the sources JAR inside the binary JAR. Maven manages them as two independent artifacts linked by coordinates.

## 4. Goals of the Maven Source Plugin

Maven Source Plugin 3.4.0 offers notable goals:

| Goal | Role | Characteristics |
| --- | --- | --- |
| `source:jar` | Creates main sources JAR | **Forks** the lifecycle up to `generate-sources` before running |
| `source:jar-no-fork` | Creates main sources JAR | **Does not fork** the lifecycle; suited for binding into builds |
| `source:test-jar` | Creates test sources JAR | For test sources; forks lifecycle |
| `source:test-jar-no-fork` | Creates test sources JAR | Does not fork; suited for binding when test sources are needed |
| `source:aggregate` | Aggregates sources across modules | For aggregator use cases; does not replace per-module source JARs by default |

The key distinction is between `jar` and `jar-no-fork`:

- The `jar` goal suits direct CLI invocations where the user wants the plugin to ensure `generate-sources` tasks run beforehand.
- The **`jar-no-fork`** goal avoids spawning a separate lifecycle loop, making it **the right choice in a POM when binding to `package` or `verify`**.
- If you already bound Source Plugin to run during `package`, avoid invoking another source-packaging goal with the same classifier in the same lifecycle without understanding attachment handling; duplicate-attachment errors can occur.

**Per Maven Source Plugin documentation, goal `jar-no-fork` has default phase `package`.** This lab still specifies `<phase>` explicitly so you do not have to rely on memorizing the default.

## 5. Minimal Configuration to Attach Sources

Place the following inside `<build><plugins>` of the POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.4.0</version>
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

This is a **plugin snippet**, not a complete POM.

- `groupId`, `artifactId`, `version` identify the plugin.
- `execution id=attach-sources` names the execution in Maven logs; it is **not a classifier**.
- `phase=package` places the goal into the lifecycle before `install` and `deploy`.
- `goal=jar-no-fork` uses existing source roots without forking another build cycle.
- Classifier defaults to `sources` and `attach` defaults to `true`, so declaring those two tags is optional.

To be explicit, you can add to the same `<plugin>` element:

```xml
<configuration>
    <attach>true</attach>
    <classifier>sources</classifier>
</configuration>
```

**Do not create a second `<plugin>` block solely for this configuration.** In the sample project below, we explicitly set `attach=true` and keep the default classifier.

## 6. Binding at package or verify?

Both phases precede `install` in the default lifecycle. The difference is when the file is generated:

| Binding | `mvn clean package` | `mvn clean verify` | `mvn clean install` |
| --- | --- | --- | --- |
| `<phase>package</phase>` | Sources JAR produced | Present | Present and installable |
| `<phase>verify</phase>` | Not yet created by this execution | Sources JAR produced | Present and installable |

The Source Plugin Usage page illustrates attaching in the `verify` phase. In this lesson, we use **`package`** so both binary JAR and source JAR appear right after a short build command.

If you merely declare the Source Plugin in `build/plugins` **without an execution**, Maven does not run `source:jar-no-fork` automatically just because packaging is `jar`. The default lifecycle builds the binary JAR via JAR Plugin, yet **does not attach sources automatically**.

## 7. Complete Hands-On Java 17 Project

We create a Maven project with main code, test code, and the Source Plugin. Everything is runnable from scratch, assuming no files from other lessons.

### 7.1. Structure

```text
source-attach-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/course/
    │       ├── Greeter.java
    │       └── App.java
    └── test/
        └── java/dev/course/
            └── GreeterTest.java
```

Requirements: JDK 17+, Maven 3.9.x or compatible, network or cached plugins/dependencies. Versions are pinned for reproducibility in this exercise, **not claimed to be the latest versions for all time**.

### 7.2. Complete pom.xml

Create `source-attach-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>source-attach-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <configuration>
                    <attach>true</attach>
                </configuration>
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
        </plugins>
    </build>
</project>
```

This complete POM serves these roles:

1. Compiler Plugin with `maven.compiler.release=17` selects the target Java Platform.
2. `project.build.sourceEncoding=UTF-8` lets the compiler read files containing Vietnamese text consistently.
3. JUnit Jupiter (`test` scope) and Surefire Plugin run tests in the `test` phase.
4. JAR Plugin packages the binary JAR from compiled code.
5. Source Plugin `jar-no-fork` runs in `package`, creating and attaching the source JAR.

### 7.3. Greeter.java Source Code

Create `src/main/java/dev/course/Greeter.java`:

```java
package dev.course;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Tên không được để trống");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

`Greeter` uses no libraries outside the JDK. `String.isBlank` and `String.strip` are in Java 17, so the code compiles under release 17.

### 7.4. App.java Source Code

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet(" Lan "));
    }
}
```

Exact stdout **produced by the application** when run properly:

```text
Xin chào, Lan!
```

### 7.5. JUnit Tests

Create `src/test/java/dev/course/GreeterTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void normalizesName() {
        assertEquals("Xin chào, Lan!", Greeter.greet(" Lan "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.greet("   "));
    }

    @Test
    void rejectsNullName() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.greet(null));
    }
}
```

Surefire runs **3 unit tests**. The Source Plugin is configured with `jar-no-fork` for **main sources**, so `GreeterTest.java` does not end up in the **main sources JAR**. To include test sources, use `test-jar-no-fork` separately.

## 8. Building and Verifying Both JAR Files

In `source-attach-demo`, run:

```bash
mvn -version
mvn clean package
```

Expected results with valid JDK/Maven and repositories:

- Maven compiles `Greeter.java` and `App.java`.
- Surefire runs 3 JUnit tests; all pass.
- JAR Plugin creates the binary JAR.
- Source Plugin runs execution `attach-sources` and creates the sources JAR.
- Maven prints `BUILD SUCCESS`.

Key paths to look for:

```text
target/classes/dev/course/Greeter.class
target/classes/dev/course/App.class
target/test-classes/dev/course/GreeterTest.class
target/source-attach-demo-1.0.0-SNAPSHOT.jar
target/source-attach-demo-1.0.0-SNAPSHOT-sources.jar
target/surefire-reports/
```

Illustrative log lines may include:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
... maven-source-plugin:3.4.0:jar-no-fork (attach-sources) ...
BUILD SUCCESS
```

These lines are **representative results**, not verbatim full logs.

### 8.1. Inspecting Contents with jar tf

The JDK provides `jar`, runnable in Bash/zsh and PowerShell:

```bash
jar tf target/source-attach-demo-1.0.0-SNAPSHOT.jar
jar tf target/source-attach-demo-1.0.0-SNAPSHOT-sources.jar
```

In the binary JAR, find:

```text
dev/course/Greeter.class
dev/course/App.class
```

In the sources JAR, find:

```text
dev/course/Greeter.java
dev/course/App.java
```

These are the entries to inspect, **not the complete output**, as `META-INF/MANIFEST.MF`, Maven descriptors, and directories may also appear in the archive.

The core distinction is `.class` belongs in the binary JAR while `.java` belongs in the source JAR. Looking only at filenames without inspecting contents can miss packaging mistakes.

### 8.2. Running the Application

Since main code uses only the Java Standard Library, run:

```bash
java -cp target/classes dev.course.App
```

**Exact stdout:**

```text
Xin chào, Lan!
```

Do not use `java -jar ...-sources.jar` to run the program. The example POM does not configure `Main-Class` in the binary JAR either, so the proper test command is `java -cp target/classes ...`.

### 8.3. Verifying Packaged Source Remains Unicode Text

You can extract the sources JAR with a ZIP/JAR tool and open `dev/course/Greeter.java` in a UTF-8 editor. The packaged source should still show `"Xin chào, "` and `"Tên không được để trống"`.

The Source Plugin does not “compile” `.java` into `.class` when creating a sources JAR. It packages source files, while the Compiler Plugin generates bytecode in its separate compile step.

## 9. Attaching and Installing into the Maven Local Repository

`mvn clean package` creates both files under `target/`, yet **has not installed them into the local repository**. To install the primary artifact and attached artifacts:

```bash
mvn clean install
```

Because the Source Plugin ran during `package` before Maven reached `install`, the Install Plugin installs both the binary JAR and the sources JAR.

With the default local repository, files to look for:

```text
~/.m2/repository/dev/course/source-attach-demo/1.0.0-SNAPSHOT/
    source-attach-demo-1.0.0-SNAPSHOT.jar
    source-attach-demo-1.0.0-SNAPSHOT-sources.jar
    source-attach-demo-1.0.0-SNAPSHOT.pom
    other Maven metadata
```

If settings or CLI flags set a custom `maven.repo.local`, the actual directory will differ. Do not assume every machine uses `~/.m2/repository`.

### 9.1. Using an Isolated Local Repository for Practice

Bash/zsh:

```bash
mvn clean install "-Dmaven.repo.local=$PWD/.maven-repo-lab"
```

PowerShell:

```powershell
$repo = Join-Path (Get-Location).Path ".maven-repo-lab"
mvn clean install "-Dmaven.repo.local=$repo"
```

Verify after installation succeeds at:

```text
.maven-repo-lab/dev/course/source-attach-demo/1.0.0-SNAPSHOT/
```

Note: using an **empty** local repository will cause Maven to re-download JUnit and plugins while online. Add this cache to `.gitignore`:

```gitignore
target/
.maven-repo-lab/
```

This is `.gitignore` file content, not terminal commands. Never commit Maven local repositories or temporary artifacts to Git to “solve” dependencies.

### 9.2. When Do IDEs Download Sources?

A normal consumer declares the dependency in its POM **without a classifier**:

```xml
<dependency>
    <groupId>dev.course</groupId>
    <artifactId>source-attach-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</dependency>
```

When an IDE knows the Maven repository holds both binary and sources artifacts, its **Download Sources / Attach Sources** feature looks up classifier `sources` for the same `groupId/artifactId/version`.

If you installed into `.maven-repo-lab` instead of the repository your IDE reads, the IDE will not see the sources yet. Point it to the matching repository rather than manually adding the sources JAR to the program's runtime classpath.

To understand classifiers, the following XML dependency only **illustrates requesting the sources artifact** and should not replace a normal binary dependency:

```xml
<dependency>
    <groupId>dev.course</groupId>
    <artifactId>source-attach-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
```

A dependency with classifier `sources` delivers source code, not bytecode for a consumer in a standard Java build.

## 10. Deploying a Source JAR to a Remote Repository

Once attached, the Maven Deploy Plugin can publish the POM, binary JAR, and attached artifacts together to an authorized remote repository.

Prerequisites:

- Release/snapshot repositories properly configured in `distributionManagement` or deployment workflows.
- Credentials managed via Maven settings/secret store; never hardcode passwords in POMs.
- CI has publish permissions and completed checks on the source archive prior to release.
- Source and binary artifact versions match; never alter sources of an already-published release.

An example **illustrating syntax only, not a real server**:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

**Never run `mvn deploy` against a real repository just as an exercise.** Deploying creates/updates shared artifacts for others and must follow authorized release procedures.

Do not confuse `mvn install` (installs locally on the current machine) with `mvn deploy` (pushes artifacts to a remote repository). Both rely on proper attachment of the source archive, yet their target location and impact differ greatly.

## 11. Parameters of jar-no-fork

Per Maven Source Plugin 3.4.0 documentation:

| Parameter | Default | Effect |
| --- | --- | --- |
| `attach` | `true` | Attaches the archive to the project |
| `classifier` | `sources` | Classifier distinguishing the sources artifact |
| `outputDirectory` | `${project.build.directory}` | Directory receiving the output archive |
| `finalName` | `${project.build.finalName}` | Base filename before the `-sources` suffix |
| `excludeResources` | `false` | Whether to exclude resources from the source archive |
| `includePom` | `false` | Whether to package the POM via this parameter |
| `includes` / `excludes` | Uncustomized | Patterns filtering files inside the archive |
| `skipSource` | `false` | Skips creating the source archive when enabled |
| `forceCreation` | `false` | Forces recreating the archive |
| `outputTimestamp` | `${project.build.outputTimestamp}` | Timestamp for entries, supporting reproducibility |

### 11.1. attach=false Differs from skipSource=true

These two options are easy to confuse:

- `attach=false`: skips **attaching** the created archive to the project; the file may still exist in output.
- `skipSource=true`: skips **creating the sources archive** altogether per policy.
- `excludeResources=true`: still creates the source archive yet omits resources from its contents.
- Custom `classifier`: changes the artifact's identity; if consumers/IDEs expect `sources` and the plugin sets another name, automatic source fetching may fail.

Snippet illustrating non-attached configuration:

```xml
<configuration>
    <attach>false</attach>
</configuration>
```

Change only the **Source Plugin's configuration** in the main POM to experiment, then restore `attach=true`; do not leave `attach=false` in a release pipeline that expects source attachment.

### 11.2. Resources and POM Metadata

By default `excludeResources=false`, so resources can be included in the source archive depending on project layout and plugin settings. If large unneeded images/videos exist, you can use:

```xml
<configuration>
    <excludeResources>true</excludeResources>
</configuration>
```

This is an **alternative/supplemental snippet** under Source Plugin, not a Maven Resources Plugin setting. Excluding resources from the **source JAR** does not strip resources from the binary JAR.

By default `includePom=false`, yet since Source Plugin 3.x, the sources JAR can still contain a Maven descriptor under `META-INF/maven/...`. Therefore, never claim a sources JAR holds only `.java` files, nor take the presence of a POM inside the descriptor as proof that `includePom=true`.

### 11.3. Changing finalName and classifier

Example:

```xml
<configuration>
    <finalName>custom-source-file</finalName>
    <classifier>sources</classifier>
</configuration>
```

The file under `target/` becomes `custom-source-file-sources.jar`, yet **the Maven coordinates used during install/deploy still derive from the project's GAV and classifier**. Changing the filename does not change `groupId/artifactId/version`.

Do not rename the `sources` classifier arbitrarily if you want IDEs and standard build tools to resolve sources by convention. The classifier is a key part of artifact resolution identity.

### 11.4. Filtering Paths and Security

Example file-filtering configuration:

```xml
<configuration>
    <excludes>
        <exclude>**/internal/**</exclude>
    </excludes>
</configuration>
```

This illustrates a **pattern**, not a reliable security control. A file omitted from the sources JAR can still live in Git or inside the binary artifact as strings/metadata. Before publishing a source archive, audit source contents, licenses, secrets, and internal information.

## 12. Attaching Test Sources When Needed

Main sources and test sources reside in separate source roots. `jar-no-fork` packages main sources; to also create a **test source JAR**, use `test-jar-no-fork`.

Replace `<executions>` in the Source Plugin with:

```xml
<executions>
    <execution>
        <id>attach-main-sources</id>
        <phase>package</phase>
        <goals>
            <goal>jar-no-fork</goal>
        </goals>
    </execution>
    <execution>
        <id>attach-test-sources</id>
        <phase>package</phase>
        <goals>
            <goal>test-jar-no-fork</goal>
        </goals>
    </execution>
</executions>
```

This is a **replacement configuration**; do not add a duplicate main-sources execution if another execution with the same classifier already exists.

Output typically adds:

```text
target/source-attach-demo-1.0.0-SNAPSHOT-test-sources.jar
```

When inspected with `jar tf`, you should find `dev/course/GreeterTest.java`.

**Do not confuse:**

- Maven Source Plugin `test-jar-no-fork` creates a test sources JAR, normally with classifier `test-sources`.
- Maven JAR Plugin `jar:test-jar` creates a compiled test classes JAR, normally with classifier `tests`.
- An archive containing test sources **does not fetch JUnit, does not run tests**, and must not be placed on a production runtime classpath.

Organizations may not want to publish internal test fixtures or test sources; not every project should attach test sources.

## 13. When to Use jar vs. jar-no-fork

Source Plugin documentation recommends `jar-no-fork` for **lifecycle bindings** because it avoids forking a new build cycle.

For a project without an attach-sources execution configured, a direct CLI invocation can be:

```bash
mvn org.apache.maven.plugins:maven-source-plugin:3.4.0:jar
```

The `jar` goal forks to `generate-sources`. When bound to `package`, parts of source generation may execute twice or trigger side effects, especially in projects with code generators.

With the runnable POM from Section 7 configured, use:

```bash
mvn clean package
```

Do not invoke `source:jar` directly in the same build unless you know how duplicate classifiers/attachments will be handled.

Calling `jar-no-fork` alone from the CLI **does not guarantee** lifecycle source-generation goals have run; that is why invoking a phase like `package` is best when a project has generated code.

## 14. Generated Sources and compileSourceRoots

Some projects generate Java code from OpenAPI, protobuf, JAXB, or annotation processors:

```text
generate-sources
    -> target/generated-sources/...
    -> plugin registers source root (when appropriate)
    -> compile
    -> package: source:jar-no-fork
```

Three conditions to verify:

1. The generator runs **before** the phase that packages the source archive.
2. The generated-sources directory is registered/visible in the source roots used by the Source Plugin, when required by the plugin.
3. Generated code files exist before the source goal executes.

**Do not assume every file under `target/generated-sources` automatically lands in the sources JAR.** A generator might write files without registering them as a Maven source root. Run `mvn clean package` then `jar tf ...-sources.jar` to verify.

If generated sources are missing, check the generator or Maven Build Helper Plugin and phase ordering. Do not blindly switch from `jar-no-fork` to `jar` to “trigger” generation; that can run generation twice.

## 15. Multi-Module Projects and Aggregate Sources

Suppose a reactor has:

```text
parent/
├── pom.xml            (packaging=pom)
├── api/
│   └── pom.xml        (packaging=jar)
└── service/
    └── pom.xml        (packaging=jar)
```

Normally each module should have its own source attachment:

```text
api-1.0.0.jar
api-1.0.0-sources.jar
service-1.0.0.jar
service-1.0.0-sources.jar
```

The Source Plugin provides `source:aggregate` to bundle sources across modules for specialized distributions. **An aggregate archive does not replace per-module source attachments for dependency modules.** IDEs look up sources using each module's individual coordinates.

In the parent POM:

- `pluginManagement` manages the Source Plugin version/configuration.
- `build/plugins` can supply an execution inherited per the Maven model.
- Child modules may need to declare the plugin explicitly if the parent only uses `pluginManagement`.
- An aggregator `packaging=pom` project with no sources may not need a source archive; avoid forcing empty modules to run the goal without reviewing.

When unsure which modules attach sources, run `mvn help:effective-pom` on the module and inspect `package` phase logs.

## 16. Profile to Attach Sources Only on Release

Organizations may publish source JARs only during releases. In that case, move the Source Plugin configuration into a profile:

```xml
<profiles>
    <profile>
        <id>release-sources</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-source-plugin</artifactId>
                    <version>3.4.0</version>
                    <executions>
                        <execution>
                            <id>attach-sources</id>
                            <phase>verify</phase>
                            <goals>
                                <goal>jar-no-fork</goal>
                            </goals>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

**This is an alternative configuration** to the always-on execution in the sample POM; do not include both without understanding execution ID merging. To activate the profile and reach `verify`:

```bash
mvn -Prelease-sources clean verify
```

If the profile is inactive, the Source Plugin inside that profile **does not run**. If you stop at `package` while the goal binds to `verify`, it **has not been invoked yet**. During releases, ensure the pipeline activates the right phase/profile so sources are attached prior to install/deploy.

## 17. Reproducibility, Licenses, and Sensitive Data

Published source JARs expose source code and comments that authors might not want public. Never treat the Source Plugin as an access-control boundary.

Before publishing:

- Inspect source archive entries with `jar tf`.
- Ensure no secrets, tokens, credentials, internal documents, or user data appear in sources/resources.
- Verify license/NOTICE files and any source-distribution obligations.
- Verify the source JAR version matches the binary JAR, and generated sources match the commit/release.
- Never overwrite a published release artifact's contents; issue a new version for fixes.

The Source Plugin provides `outputTimestamp` to support reproducible archives:

```xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This is a format example, not a mandate that all builds use this date. A fixed timestamp **is not enough to guarantee bit-for-bit reproducibility** if generated contents, entry ordering, or build environments vary.

Never stuff source code into a fat JAR just so consumers can read source. Source attachment and runtime packaging are independent concerns.

## 18. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mvn package` builds no sources JAR | Goal not bound, profile inactive, or bound to `verify` | Check executions/phase and active profiles |
| `-sources.jar` exists yet missing after install | `attach=false` or different repo | Check `attach`, actual local repo, and logs |
| Source archive lacks `.java` files | Empty/wrong source roots or wrong module built | Check source roots and `jar tf` |
| Using `source:jar` runs generation twice | Goal forks the lifecycle | Prefer `jar-no-fork` in executions |
| Duplicate attached artifact error | Two goals/executions share the same classifier | Remove duplicate attachment, keep one clear execution |
| IDE cannot download sources | Not installed/deployed, GAV/classifier mismatch, or wrong repo | Verify binary and attachment coordinates |
| Source JAR contains overly large resources | Default `excludeResources=false` | Enable `excludeResources=true` if appropriate |
| `GreeterTest.java` missing from main source archive | Only `jar-no-fork` ran | Use `test-jar-no-fork` when genuinely needed |
| Build outputs archive with different filename | Custom `finalName` or `outputDirectory` | Check POM and logs |
| Sources JAR lacks generated Java | Generator did not run or register source root | Check `generate-sources`, build helper, and archive |
| `packaging=pom` module creates no sources | Aggregator module has no source | Do not force source archives on empty modules |
| `mvn deploy` fails | Wrong remote repo/credentials/policy | Check `distributionManagement`, settings, permissions |
| Source and binary versions differ | Inconsistent build inputs or release process | Pin versions, verify commit and pipeline |
| Build passes yet no POM at source archive root | Default `includePom=false` | Distinguish `includePom` from Maven descriptor |
| Garbled Vietnamese characters in source | Source/editor not consistently UTF-8 | Inspect source bytes and encoding |
| Built test source JAR yet lacks test classes | Test sources are not compiled tests | Use Maven JAR Plugin `test-jar` if `.class` needed |

A reliable diagnostic sequence:

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn clean package
jar tf target/source-attach-demo-1.0.0-SNAPSHOT-sources.jar
```

If execution ID details are needed, run `mvn -X clean package`, reviewing logs before sharing since they may contain internal paths and environment details.

## 19. Completion Checklist

1. Source Plugin has a pinned version and is configured under `build/plugins`.
2. Execution `jar-no-fork` is bound to the desired phase.
3. `attach=true`; no duplicate executions share classifier `sources`.
4. `mvn clean package` reports 3 unit tests PASS and builds both binary and sources JARs in the example.
5. `jar tf` on the binary JAR shows `Greeter.class` and `App.class`.
6. `jar tf` on the sources JAR shows `Greeter.java` and `App.java`.
7. Did not confuse test sources, source JARs, Javadoc, and compiled test classes.
8. `mvn clean install` installs both binary and sources into the right local repository.
9. If using a CI/release profile, the right phase and profile are activated.
10. Generated sources/resources are included or excluded intentionally.
11. Source archive contains no confidential data and includes proper licensing.
12. Did not deploy to a remote repository without authorization.

## 20. Self-Check Exercises

1. Why isn't a source JAR a binary JAR, and why can't it run a normal JVM?
2. Write a Source Plugin execution running `jar-no-fork` in the `package` phase and explain each XML tag.
3. What are the default `classifier` and `attach` values in Source Plugin 3.4.0?
4. If `attach=false`, where can the source archive file still exist? Why is it not installed as an attachment?
5. Create `source-attach-demo`, run `mvn clean package`, and identify both JARs.
6. Use `jar tf` to find `Greeter.java` in the source archive and `Greeter.class` in the binary.
7. Run `java -cp target/classes dev.course.App` and record the exact stdout.
8. Run `mvn clean install` and verify the `sources` classifier in the local repository.
9. Move the execution to the `verify` phase. When is `-sources.jar` created?
10. Why is `jar-no-fork` better suited for lifecycle bindings than the forking `jar` goal?
11. Try adding a second source execution with the same classifier. What can happen?
12. Build a test sources archive using `test-jar-no-fork`; compare with Maven JAR Plugin `test-jar`.
13. If an IDE cannot attach sources, which `groupId/artifactId/version/classifier` and repository should you check?
14. Why doesn't parent `pluginManagement` automatically create source archives for every module?
15. If generated code exists in `target/generated-sources` yet is missing from the source JAR, which phases/source roots do you inspect?
16. If a resource contains a secret and default Source Plugin has `excludeResources=false`, how would you review the exposure risk?
17. Can the Source Plugin create a Javadoc JAR directly? Which tool does that?
18. When should a release profile attach sources instead of running on every `package`?
19. If `finalName` changes, do GAV coordinates change? What role does the classifier play?
20. Why is `outputTimestamp` only one piece of a reproducible build?

## 21. Summary

**Maven Source Plugin** builds a project's source archive; to distribute it properly alongside the binary JAR, **bind `jar-no-fork` to the appropriate phase and keep `attach=true`**. The plugin defaults to classifier `sources`, enabling IDEs and repository tools to pair the source archive with the same-version binary dependency.

In the Java 17 example, `mvn clean package` builds both the binary JAR and sources JAR; `mvn clean install` installs the artifacts into the local repository; three JUnit tests verify code behavior; and `jar tf` shows which archive holds `.java` vs. `.class`. For multi-module builds, generated code, release profiles, or security policies, verify source roots, execution bindings, and actual archive contents rather than relying solely on `BUILD SUCCESS`.

## 22. References

- [Maven Source Plugin — Introduction](https://maven.apache.org/plugins/maven-source-plugin/)
- [Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html)
- [Maven Source Plugin 3.4.0 — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Maven Source Plugin 3.4.0 — jar](https://maven.apache.org/plugins/maven-source-plugin/jar-mojo.html)
- [Maven Source Plugin 3.4.0 — test-jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/test-jar-no-fork-mojo.html)
- [Maven Source Plugin — Configuration](https://maven.apache.org/plugins/maven-source-plugin/examples/configureplugin.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/)
- [Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)