# Maven Assembly Plugin: Packaging ZIP, TAR, and Java Application Distributions

## 1. Why Do We Need a Distribution Package Instead of Just a JAR?

`mvn package` typically builds a JAR containing the classes and resources of a Java project. However, a recipient of the application may also need runtime libraries, startup scripts, installation guides, sample configs, and release notes. If you only hand them `app.jar`, an application using external dependencies can fail to run even though it built and passed tests.

A distribution package might have this structure:

~~~text
assembly-demo-1.0.0/
├── README.txt
├── bin/
│   ├── run.sh
│   └── run.cmd
└── lib/
    ├── assembly-demo-1.0.0.jar
    └── commons-lang3-3.14.0.jar
~~~

Users extract a ZIP or TAR.GZ file and run the corresponding script. They only need a sufficiently recent Java runtime—neither Maven nor source code is needed to launch the application.

**Maven Assembly Plugin** produces such packages by reading an **assembly descriptor**: an XML file specifying archive formats, files/directories to copy, Maven dependencies to include, target paths, file permissions, and various distribution options. It is designed for building **distributions**, not merely fat JARs.

### Learning Outcomes

After this lesson, you will:

1. Distinguish binary JARs, uber-JARs, and ZIP/TAR distribution archives.
2. Understand the `assembly:single` goal, the `package` phase, and how to bind an execution to the Maven lifecycle.
3. Know how to use built-in descriptors `bin`, `jar-with-dependencies`, `src`, and `project`.
4. Write a custom descriptor with `id`, `formats`, `includeBaseDirectory`, `fileSets`, `files`, and `dependencySets`.
5. Choose among `zip`, `tar`, `tar.gz`, and understand file permissions and root directory naming.
6. Build a complete **Maven 3.9.x / Java 17 / JUnit 5 project** using Assembly Plugin **3.8.0** and a real runtime dependency.
7. Package the app, Commons Lang 3, README, and Linux/macOS and Windows scripts into both ZIP and TAR.GZ.
8. Inspect with `jar tf`, `tar -tzf`, extract, run smoke tests, and verify exact stdout.
9. Understand when archives get **attached** for `mvn install`/`deploy` and the effect of `appendAssemblyId=false`.
10. Diagnose missing dependencies, archives containing wrong files, multi-module duplicate packages, non-runnable JARs, and risks of leaking secrets.

Versions pinned in this lesson are **reproducible example versions**, not claims of always being the latest.

## 2. Distinguishing JAR, Uber-JAR, and Distribution

| Type | Contents | Example | Purpose |
| --- | --- | --- | --- |
| Binary JAR | Project's classes and resources | `assembly-demo-1.0.0.jar` | Java classpath, Maven dependency |
| Uber/fat JAR | Project classes and merged dependency contents | `app-all.jar` | Running a single archive containing many classes |
| Distribution ZIP | JAR, lib, scripts, docs | `assembly-demo-1.0.0-dist.zip` | Cross-platform release |
| Distribution TAR.GZ | Same layout inside gzip-compressed TAR | `assembly-demo-1.0.0-dist.tar.gz` | Unix/Linux release |
| Source archive | Source tree and required metadata | `*-src.zip` | Users downloading source/project |

Maven **JAR Plugin** builds the main JAR; Maven **Shade Plugin** provides transformers/relocation to handle issues when merging multiple JARs; Maven **Assembly Plugin** typically creates a **bundle of files** with a custom layout. Assembly also has the `jar-with-dependencies` descriptor, yet it does not replace all of Shade's capabilities.

The example application genuinely uses Commons Lang 3. The binary JAR does not contain `StringUtils`, whereas the distribution contains a **separate Commons Lang JAR** under `lib`. The script runs:

~~~bash
java -cp "lib/*" vn.example.assembly.App
~~~

The classpath wildcard is handled by the Java launcher, loading JAR files directly inside `lib`. Do not run `java -jar app.jar` expecting Java to guess where all dependencies live; having `Main-Class` in the manifest does not mean the manifest supplied `Class-Path` for them.

## 3. How Assembly Plugin Participates in the Maven Lifecycle

The main goal of plugin 3.8.0 is:

~~~text
org.apache.maven.plugins:maven-assembly-plugin:3.8.0:single
~~~

It can be invoked directly:

~~~bash
mvn assembly:single
~~~

However, if the descriptor requires the JAR produced by the project, invoking the standalone goal from a clean checkout can miss inputs. For Java applications, binding the goal to `package` is usually better:

~~~text
src/main/java  -> compile
src/test/java  -> test-compile -> Surefire tests
                                   |
                                   v
                               package
                                   |
                         maven-jar-plugin:jar
                                   |
                         project binary JAR
                                   |
                         maven-assembly-plugin:single
                           /                 \
                          v                   v
                     ZIP distribution    TAR.GZ distribution
                                   |
                         install/deploy if run to those phases
~~~

### 3.1. Plugin Declared Yet Not Guaranteed to Run

Merely declaring:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.8.0</version>
</plugin>
~~~

**does not automatically create a ZIP/TAR on every `mvn package`**. You need a descriptor and an execution binding goal `single` to the lifecycle, or invoke the CLI goal once inputs are ready.

### 3.2. Proper Execution Configuration

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.8.0</version>
    <configuration>
        <descriptors>
            <descriptor>src/assembly/distribution.xml</descriptor>
        </descriptors>
    </configuration>
    <executions>
        <execution>
            <id>build-distribution</id>
            <phase>package</phase>
            <goals>
                <goal>single</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin snippet**; the full runnable POM is in section 7. `id=build-distribution` is the Maven execution ID, **not** a classifier or output name. `goal=single` is the `assembly:single` goal. The legacy goal name `assembly:assembly` should not be used in modern configs.

### 3.3. One Descriptor Can Produce Multiple Archives

Although the goal is named `single`, a descriptor can declare:

~~~xml
<formats>
    <format>zip</format>
    <format>tar.gz</format>
</formats>
~~~

It creates two archives from the same content definition. `single` refers to processing assembly descriptors in a single goal execution, **not limiting output to one extension**.

## 4. Built-In Descriptors and When to Write a Custom One

Assembly Plugin provides four built-in descriptor references:

| `descriptorRef` | Contents | Common Outputs |
| --- | --- | --- |
| `bin` | Project binary artifact, README/LICENSE/NOTICE, and docs if present | ZIP, TAR.GZ, TAR.BZ2 |
| `jar-with-dependencies` | JAR with dependencies unpacked into the archive | JAR |
| `src` | Source tree package | ZIP, TAR.GZ, TAR.BZ2 |
| `project` | Project files package for source/build distribution | ZIP, TAR.GZ, TAR.BZ2 |

Using a built-in descriptor:

~~~xml
<configuration>
    <descriptorRefs>
        <descriptorRef>bin</descriptorRef>
    </descriptorRefs>
</configuration>
~~~

The `bin` template is convenient for quick prototyping yet does not by default create your system's exact `bin/run.sh`, `bin/run.cmd`, `lib/` layout. When an explicit layout is required, a custom descriptor is easier to maintain and test.

**Distinction:**

- `descriptorRefs/descriptorRef`: name of a descriptor packaged on the plugin classpath, e.g., `bin`.
- `descriptors/descriptor`: path to a descriptor file you wrote, e.g., `src/assembly/distribution.xml`.
- `descriptorSourceDirectory`: another way to locate descriptor files.

In the lab project, use only **`descriptors`**, avoiding mixing all three lookup mechanisms in one demo.

### 4.1. When to Choose Shade?

Built-in `jar-with-dependencies` unpacks libraries into a single JAR. It works for some simple applications, yet can run into issues with colliding resources, `META-INF/services`, signed JAR metadata, or class/package conflicts. Maven Shade Plugin provides **resource transformers** and **relocation** to solve those problems.

If your goal is "a distribution folder with separate libraries", Assembly fits naturally. If your goal is "a single JAR launched via `java -jar` with conflict handling", consider Shade or your framework's plugin.

## 5. Key Elements in an Assembly Descriptor

A custom descriptor has Maven Assembly's own XML namespace/schema, **not** the `pom.xml` schema:

~~~xml
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/ASSEMBLY/2.2.0
                              https://maven.apache.org/xsd/assembly-2.2.0.xsd">
    <id>dist</id>
    <formats>
        <format>zip</format>
        <format>tar.gz</format>
    </formats>
    <includeBaseDirectory>true</includeBaseDirectory>
    <!-- fileSets/dependencySets content added below -->
</assembly>
~~~

This is an **illustrative XML skeleton**, not yet a complete descriptor for an application.

| Node | Role |
| --- | --- |
| `id` | Assembly identifier, typically becomes the classifier and filename suffix |
| `formats` | Selects one or more archive formats |
| `includeBaseDirectory` | Wraps all contents inside a top-level directory |
| `baseDirectory` | Customizes the top-level directory name |
| `fileSets` | Copies groups of files from directories with includes/excludes |
| `files` | Copies a specific single file, optionally renaming it |
| `dependencySets` | Pulls Maven dependencies by scope/filters |
| `moduleSets` | Collects artifacts/sources from reactor modules |
| `componentDescriptors` | Shares reusable descriptor parts |
| `containerDescriptorHandlers` | Handles certain descriptor contents requiring merging |

### 5.1. id, classifier, and version Are Three Different Things

Project POM declares:

~~~text
groupId    vn.example
artifactId assembly-demo
version    1.0.0
~~~

Descriptor declares:

~~~xml
<id>dist</id>
~~~

When `appendAssemblyId=true` (default), archives will be named:

~~~text
assembly-demo-1.0.0-dist.zip
assembly-demo-1.0.0-dist.tar.gz
~~~

`dist` is the assembly ID/classifier, not another version of the project. The project's name and coordinates `vn.example:assembly-demo:1.0.0` stay unchanged.

### 5.2. Root Directory of the Archive

With:

~~~xml
<includeBaseDirectory>true</includeBaseDirectory>
~~~

and no custom `baseDirectory`, the plugin defaults to `${project.build.finalName}` as the root directory name, e.g., `assembly-demo-1.0.0`. Thus inside the ZIP you will see:

~~~text
assembly-demo-1.0.0/README.txt
assembly-demo-1.0.0/bin/run.sh
assembly-demo-1.0.0/lib/assembly-demo-1.0.0.jar
~~~

This keeps extraction from scattering `bin`/`lib` directly into the current directory. With `includeBaseDirectory=false`, files sit at archive root; use that only when the receiving system expects that layout.

### 5.3. ZIP, TAR, TAR.GZ

In the descriptor you can list:

~~~xml
<formats>
    <format>zip</format>
    <format>tar</format>
    <format>tar.gz</format>
</formats>
~~~

- `zip`: generally friendly on Windows and common compression tools.
- `tar`: uncompressed Unix archive.
- `tar.gz`: gzip-compressed TAR, common on Linux/macOS systems.
- `tar.bz2`, `tar.xz`, and certain other formats are supported by the plugin when genuinely needed.

The lab creates **ZIP and TAR.GZ**; if you add `tar`, the plugin also creates `assembly-demo-1.0.0-dist.tar`. To inspect an uncompressed TAR, use `tar -tf`; for TAR.GZ use `tar -tzf`. Test extraction on actual target platforms before finalizing release formats.

## 6. How Do fileSets, files, and dependencySets Differ?

### 6.1. fileSets: Gathering Files from a Directory

~~~xml
<fileSet>
    <directory>${project.basedir}/src/dist/bin</directory>
    <outputDirectory>bin</outputDirectory>
    <includes>
        <include>run.sh</include>
        <include>run.cmd</include>
    </includes>
    <fileMode>0755</fileMode>
</fileSet>
~~~

`directory` is the **source** path. `outputDirectory` is the destination **inside the archive**. `includes/excludes` select files. `fileMode` is Unix-style octal permissions, e.g. `0755` so scripts have execute permissions when the archive/unpack tool preserves metadata.

### 6.2. files: A Single Specific File, Optionally Renamed

~~~xml
<files>
    <file>
        <source>${project.basedir}/src/dist/README.txt</source>
        <outputDirectory></outputDirectory>
        <destName>INSTALL.txt</destName>
        <fileMode>0644</fileMode>
    </file>
</files>
~~~

This is an **illustrative excerpt**, not part of the main descriptor. If added, `README.txt` is copied as `INSTALL.txt`. If another `fileSet` also copies README, you could end up with **two copies** in the archive.

### 6.3. dependencySets: Driven by the Maven Dependency Graph

~~~xml
<dependencySets>
    <dependencySet>
        <outputDirectory>lib</outputDirectory>
        <scope>runtime</scope>
        <useProjectArtifact>false</useProjectArtifact>
        <useProjectAttachments>false</useProjectAttachments>
        <useTransitiveDependencies>true</useTransitiveDependencies>
        <unpack>false</unpack>
    </dependencySet>
</dependencySets>
~~~

- `scope=runtime`: selects dependencies needed on the runtime classpath (covering compile/runtime), excluding test-only JUnit.
- `useProjectArtifact=false`: does not automatically add the main project JAR to the `dependencySet`, since the example copies it via a separate `fileSet`.
- `useProjectAttachments=false`: does not automatically pull attached project archives into `lib`.
- `useTransitiveDependencies=true`: includes transitives needed when a library depends on other libraries.
- `unpack=false`: keeps each dependency JAR intact rather than unpacking classes into the same directory.

If `useProjectArtifact=true` is set in `dependencySet` **at the same time** a `fileSet` copies the main JAR to the same path, duplicate entry collisions can occur. Pick one consistent mechanism for the main artifact.

**Do not hardcode `~/.m2/repository` paths to copy dependencies.** Maven Resolver already knows exact versions/classifiers/scopes, and the local repository path can differ across developer machines, Windows, and CI.

### 6.4. Runtime vs. Test Dependencies

In the sample project:

~~~text
commons-lang3:3.14.0  -> compile/runtime dependency -> needed in lib/
junit-jupiter:5.11.4  -> test dependency            -> not needed in lib/
~~~

Putting a `junit-jupiter` JAR into a runtime distribution merely because "the library was downloaded" is a scope mistake. It increases size, license surface, and classpath complexity. Use `scope=runtime` and inspect the actual archive.

## 7. Complete Java 17 Project

Create the files under `assembly-demo`:

~~~text
assembly-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/assembly/App.java
    ├── test/java/vn/example/assembly/AppTest.java
    ├── assembly/distribution.xml
    └── dist/
        ├── README.txt
        └── bin/
            ├── run.sh
            └── run.cmd
~~~

There are **7 files** to create: POM, `App.java`, `AppTest.java`, `distribution.xml`, `README.txt`, `run.sh`, and `run.cmd`. Do not create `target` manually; Maven generates outputs on build.

Environment requirements: Maven **3.9.x**, JDK **17+**, ability to fetch Commons Lang, JUnit, and plugins from configured Maven repositories/mirrors.

### 7.1. pom.xml — Complete Configuration

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>assembly-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.assembly.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-assembly-plugin</artifactId>
                <version>3.8.0</version>
                <configuration>
                    <descriptors>
                        <descriptor>src/assembly/distribution.xml</descriptor>
                    </descriptors>
                    <appendAssemblyId>true</appendAssemblyId>
                    <attach>true</attach>
                </configuration>
                <executions>
                    <execution>
                        <id>build-distribution</id>
                        <phase>package</phase>
                        <goals>
                            <goal>single</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Design notes:

- `maven.compiler.release=17` targets Java 17 bytecode/API.
- `commons-lang3` is a **real runtime dependency**, called directly by `App`.
- JUnit Jupiter is scoped `test`; Surefire runs tests before packaging.
- JAR Plugin produces the binary JAR with `Main-Class` manifest, without bundling Commons Lang.
- Assembly Plugin 3.8.0 binds `single` to `package`, reading layout from the descriptor.
- `appendAssemblyId=true` keeps the `dist` suffix; `attach=true` registers secondary archives for lifecycle `install`/`deploy`.

### 7.2. src/main/java/vn/example/assembly/App.java

~~~java
package vn.example.assembly;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message(String subject) {
        if (subject == null || subject.isBlank()) {
            throw new IllegalArgumentException("subject is required");
        }

        String normalized = subject.trim().toLowerCase(Locale.ROOT);
        return "Maven Assembly: " + StringUtils.capitalize(normalized);
    }

    public static void main(String[] args) {
        System.out.println(message("  distribution  "));
    }
}
~~~

`App` invokes `StringUtils.capitalize` rather than importing it unused. `toLowerCase(Locale.ROOT)` prevents output from varying by machine default locale. **Exact stdout** when the app runs with the full runtime classpath:

~~~text
Maven Assembly: Distribution
~~~

### 7.3. src/test/java/vn/example/assembly/AppTest.java

~~~java
package vn.example.assembly;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsDistributionName() {
        assertEquals(
                "Maven Assembly: Distribution",
                App.message("  distribution  ")
        );
    }

    @Test
    void normalizesCase() {
        assertEquals(
                "Maven Assembly: Hello world",
                App.message("  HELLO WORLD  ")
        );
    }

    @Test
    void rejectsBlankInput() {
        assertThrows(
                IllegalArgumentException.class,
                () -> App.message("   ")
        );
    }
}
~~~

With Maven Surefire/JUnit Jupiter declared, **3 tests PASS** and 0 failures/errors are expected. Test classes and JUnit test dependencies should not appear in the distribution's `lib`.

## 8. Complete Descriptor: src/assembly/distribution.xml

~~~xml
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/ASSEMBLY/2.2.0
                              https://maven.apache.org/xsd/assembly-2.2.0.xsd">

    <id>dist</id>
    <formats>
        <format>zip</format>
        <format>tar.gz</format>
    </formats>

    <includeBaseDirectory>true</includeBaseDirectory>

    <fileSets>
        <fileSet>
            <directory>${project.build.directory}</directory>
            <outputDirectory>lib</outputDirectory>
            <includes>
                <include>${project.build.finalName}.jar</include>
            </includes>
            <fileMode>0644</fileMode>
        </fileSet>

        <fileSet>
            <directory>${project.basedir}/src/dist/bin</directory>
            <outputDirectory>bin</outputDirectory>
            <includes>
                <include>run.sh</include>
                <include>run.cmd</include>
            </includes>
            <fileMode>0755</fileMode>
        </fileSet>

        <fileSet>
            <directory>${project.basedir}/src/dist</directory>
            <outputDirectory></outputDirectory>
            <includes>
                <include>README.txt</include>
            </includes>
            <fileMode>0644</fileMode>
        </fileSet>
    </fileSets>

    <dependencySets>
        <dependencySet>
            <outputDirectory>lib</outputDirectory>
            <scope>runtime</scope>
            <useProjectArtifact>false</useProjectArtifact>
            <useProjectAttachments>false</useProjectAttachments>
            <useTransitiveDependencies>true</useTransitiveDependencies>
            <unpack>false</unpack>
        </dependencySet>
    </dependencySets>
</assembly>
~~~

This is a **runnable** descriptor, not an incomplete illustrative XML. Both ZIP and TAR.GZ share the exact same file list, differing only in container format.

### 8.1. Checking Each Input Into the Archive

1. First `fileSet` reads `target/assembly-demo-1.0.0.jar` and places it in `lib/`.
2. Second `fileSet` reads `src/dist/bin/run.sh` and `run.cmd`, placing them in `bin/`. Mode `0755` suits Unix executable scripts; preserving permissions from ZIP depends on the extraction tool.
3. Third `fileSet` reads `src/dist/README.txt`, placing it at the archive's root directory.
4. `dependencySet` pulls Commons Lang 3 via Maven dependency resolution into `lib/`, unpacked = false. `useProjectArtifact=false` avoids adding the main JAR twice.
5. Because `scope=runtime`, the JUnit `test` dependency is not selected for the distribution.

### 8.2. Do Not Copy All of `target`

**Wrong approach:** declaring an unrestricted `fileSet` copying everything from `${project.build.directory}`. That can pull test reports, compiled class outputs, stale JARs, or even the archive itself into the archive; the bundle swells and becomes unstable.

The right approach is using:

~~~xml
<includes>
    <include>${project.build.finalName}.jar</include>
</includes>
~~~

to select the exact binary JAR. Similarly, do not copy the entire project directory and try to filter with a giant `excludes` list; **allowlist** the exact files permitted for release.

## 9. Linux/macOS Script: src/dist/bin/run.sh

~~~sh
#!/usr/bin/env sh
set -eu

APP_HOME="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"

exec java -cp "$APP_HOME/lib/*" vn.example.assembly.App "$@"
~~~

Explanation:

- `#!/usr/bin/env sh` uses a Unix-like shell.
- `set -eu` stops on command failures or unset variables (where applicable in `sh`).
- The script computes `APP_HOME` as the parent directory of `bin`, independent of where the user runs it from.
- `"$APP_HOME/lib/*"` is passed as a single classpath argument; the Java launcher expands JARs directly inside `lib`.
- `"$@"` forwards arguments to `main`; the example currently takes no arguments.
- `exec` replaces the shell process with the Java process, preserving exit status.

The script only requires a Java 17+ runtime on `PATH`. It does not install Java or Maven.

### 9.1. Why Not Hardcode Absolute Paths?

If the script wrote `/home/dev/build/target/...`, the release file would fail on recipients' machines. Computing the path relative to script location makes the distribution **portable** when extracted to any readable directory.

### 9.2. Why Must the Classpath Be Quoted?

Quotes preserve the classpath argument if directory paths contain spaces. If the shell expands `*` before invoking Java, the argument splits into multiple filenames; quoting `"$APP_HOME/lib/*"` lets the Java launcher resolve JARs itself.

The `lib/*` wildcard does not search subdirectories under `lib`. With our sample descriptor, JARs sit directly inside `lib`, so the command works.

## 10. Windows Script: src/dist/bin/run.cmd

~~~bat
@echo off
setlocal
set "APP_HOME=%~dp0.."
java -cp "%APP_HOME%\lib\*" vn.example.assembly.App %*
exit /b %ERRORLEVEL%
~~~

- `%~dp0` is the directory containing the batch script.
- `..` moves up to the distribution root.
- `lib\*` is the classpath wildcard for the application JAR and Commons Lang.
- `%*` forwards arguments passed to the batch script.
- `exit /b %ERRORLEVEL%` returns Java's exit code to the caller.

This is a CMD/batch file, **not** a PowerShell `.ps1`. Users can still invoke `run.cmd` from PowerShell. Never write a Bash script and simply rename its extension to `.cmd`, as the syntax is incompatible.

## 11. README: src/dist/README.txt

~~~text
Maven Assembly Demo 1.0.0

Requires Java 17 or newer on PATH.

Contents:
  bin/run.sh   Unix-like launcher
  bin/run.cmd  Windows CMD launcher
  lib/*.jar    Application JAR and runtime dependencies

Linux/macOS:
  sh bin/run.sh

Windows CMD:
  bin\run.cmd

Expected output:
  Maven Assembly: Distribution

This archive is a folder distribution, not a native installer.
Do not copy only the application JAR: it requires the other JARs
in the lib directory.
~~~

This is a complete plain-text README for the demo. A real production release also needs licenses/notices, JDK installation instructions, configuration docs, log paths, upgrade/rollback guidance, support info, and checksums if policy requires.

Do not place passwords, API keys, credentials, or private service endpoints in README/scripts/descriptors.

## 12. Building and Inspecting Real Files

In the `assembly-demo` directory:

~~~bash
java -version
mvn -version
mvn clean package
~~~

Expected lifecycle progression:

~~~text
compile        -> App.class
test-compile   -> AppTest.class
test           -> 3 JUnit tests PASS
package        -> maven-jar-plugin:jar
package        -> maven-assembly-plugin:single
                   -> ZIP distribution
                   -> TAR.GZ distribution
BUILD SUCCESS
~~~

The lines above are a **diagram**, not verbatim Maven logs. The `target` directory will contain key files:

~~~text
target/
├── assembly-demo-1.0.0.jar
├── assembly-demo-1.0.0-dist.zip
├── assembly-demo-1.0.0-dist.tar.gz
├── classes/vn/example/assembly/App.class
├── test-classes/vn/example/assembly/AppTest.class
└── surefire-reports/
    └── TEST-vn.example.assembly.AppTest.xml
~~~

Maven may generate additional metadata/build outputs. Do not treat this tree as an exhaustive list of every file inside `target`.

### 12.1. Inspecting ZIP with the JDK jar Tool

~~~bash
jar tf target/assembly-demo-1.0.0-dist.zip
~~~

Important entries:

~~~text
assembly-demo-1.0.0/README.txt
assembly-demo-1.0.0/bin/run.sh
assembly-demo-1.0.0/bin/run.cmd
assembly-demo-1.0.0/lib/assembly-demo-1.0.0.jar
assembly-demo-1.0.0/lib/commons-lang3-3.14.0.jar
~~~

`jar tf` can list ZIP files because JAR is a ZIP-based archive. Actual output may include directory entries and different ordering; logical contents/paths are the verification criteria.

**JUnit `junit-jupiter` must not appear** in `lib` because it is a test-only dependency. In larger projects, still inspect all libraries since transitive dependencies or profiles can affect inclusion.

### 12.2. Inspecting TAR.GZ

In an environment with `tar`:

~~~bash
tar -tzf target/assembly-demo-1.0.0-dist.tar.gz
~~~

Logical structure should match the ZIP. The `tar` tool may display path prefixes or directory entries differently from ZIP tools. Do not demand byte-for-byte identical text listings.

If `<format>tar</format>` is added to the descriptor, the command to inspect uncompressed TAR is:

~~~bash
tar -tf target/assembly-demo-1.0.0-dist.tar
~~~

Do not pass the gzip `-z` option on an uncompressed TAR.

### 12.3. Inspecting the Binary JAR

~~~bash
jar tf target/assembly-demo-1.0.0.jar
~~~

Expected main items:

~~~text
META-INF/MANIFEST.MF
vn/example/assembly/App.class
~~~

The binary JAR **does not have to contain `StringUtils.class`**, because Commons Lang sits in its own JAR inside the distribution's `lib`. That matches a non-Shade design.

## 13. Extracting and Running the ZIP on Linux/macOS

~~~bash
mkdir -p target/unpacked
unzip target/assembly-demo-1.0.0-dist.zip -d target/unpacked
sh target/unpacked/assembly-demo-1.0.0/bin/run.sh
~~~

Exact stdout:

~~~text
Maven Assembly: Distribution
~~~

The script locates `lib` automatically; users do not have to `cd` to root before running. `unzip` is an OS utility outside Maven/JDK; ensure it is installed for this step.

If `unzip` is absent, use any compatible ZIP tool to extract into a clean folder and run the script similarly.

## 14. Extracting TAR.GZ and Running on Linux/macOS

~~~bash
mkdir -p target/unpacked-tar
tar -xzf target/assembly-demo-1.0.0-dist.tar.gz -C target/unpacked-tar
sh target/unpacked-tar/assembly-demo-1.0.0/bin/run.sh
~~~

Stdout:

~~~text
Maven Assembly: Distribution
~~~

This tests the **actual contents of the TAR.GZ package**, rather than just seeing Maven produce a `.tar.gz` filename.

### 14.1. Script Execute Permissions

The descriptor sets `fileMode=0755` for the `bin` fileSet. TAR preserves Unix file permissions; ZIP and extraction tools across platforms do not necessarily restore execute bits identically. That is why the lesson uses `sh .../run.sh` instead of depending on the execute bit.

In real products, if users will invoke `./bin/run.sh`, test chmod/permissions **after extracting with the exact tool users will run**.

## 15. Extracting ZIP on Windows PowerShell

~~~powershell
Expand-Archive -LiteralPath '.\target\assembly-demo-1.0.0-dist.zip' -DestinationPath '.\target\unpacked' -Force
& '.\target\unpacked\assembly-demo-1.0.0\bin\run.cmd'
~~~

Stdout:

~~~text
Maven Assembly: Distribution
~~~

`Expand-Archive` is a PowerShell cmdlet; `&` invokes the CMD script. When using Windows CMD directly, users can navigate to the distribution root and run `bin\run.cmd`.

If the script cannot find Java, run `java -version` in **that terminal**. Having JDK/Maven on the build machine does not guarantee a Java runtime is installed on the receiving machine.

### 15.1. Smoke Tests Should Not Depend on the Maven Classpath

To test with Java directly from the project root after extraction:

~~~bash
java -cp "target/unpacked/assembly-demo-1.0.0/lib/*" vn.example.assembly.App
~~~

Stdout should match above. If this command works while the script fails, the bug is likely in the script's path calculation or quoting. If both fail because `StringUtils` is missing, inspect `dependencySet` and `lib` contents.

A test running only `mvn test` **does not prove** the distribution package has all libraries; Maven supplied dependencies on the test classpath automatically.

## 16. How Assembly Attaches to Maven install/deploy

Assembly Plugin 3.8.0 has options:

~~~xml
<appendAssemblyId>true</appendAssemblyId>
<attach>true</attach>
~~~

Both default to `true`, though the sample POM specifies them explicitly for learning clarity.

- `appendAssemblyId=true` retains `-dist` in the output filename and classifier when attaching.
- `attach=true` registers generated archives as Maven **attached artifacts** of the project.

Command:

~~~bash
mvn clean install
~~~

runs through `package` then `install`. Within the same Maven invocation, Assembly creates the ZIP/TAR.GZ first; Install Plugin then copies the main artifact and attached archives to the local repository. In the default local repo:

~~~text
~/.m2/repository/vn/example/assembly-demo/1.0.0/
├── assembly-demo-1.0.0.pom
├── assembly-demo-1.0.0.jar
├── assembly-demo-1.0.0-dist.zip
└── assembly-demo-1.0.0-dist.tar.gz
~~~

The directory may contain extra metadata/checksums, and local repo location may vary by settings. **Seeing the ZIP in `target` does not prove it was attached/installed.** Check the output of that `install` run and files in the repository for the corresponding version.

### 16.1. Classifier Is Not Primary Packaging

Logical coordinate representation:

~~~text
vn.example:assembly-demo:1.0.0:jar
vn.example:assembly-demo:1.0.0:zip:dist
vn.example:assembly-demo:1.0.0:tar.gz:dist
~~~

Both secondary artifacts carry classifier `dist` and different extensions/types. They are not standard Java dependencies to put on a `compile` classpath.

### 16.2. Be Careful with appendAssemblyId=false

If you write:

~~~xml
<appendAssemblyId>false</appendAssemblyId>
~~~

the plugin drops the assembly ID from the filename and creates an artifact **without a classifier** under this mechanism. When the assembly has the **same format as primary packaging**, the output can compete with or replace the main artifact. For ZIP/TAR distributions, keep `true` to distinguish archives and avoid metadata conflicts.

### 16.3. No Need to Actually Deploy in This Lab

~~~bash
mvn clean deploy
~~~

runs the lifecycle up to `deploy` and can publish attached artifacts if project/repository settings are configured. Do not run this against an organizational repository or Maven Central just to experiment, because publishing can create persistent artifacts and requires valid credentials/permissions.

## 17. Common Mistakes with fileSets

### 17.1. Copying the Entire `target` Directory

An unrestricted `fileSet` from `${project.build.directory}` can dump into the archive: old JARs, Surefire reports, build intermediates, generated sources, even the archive currently being constructed. The right approach is **defining an allowlist**, e.g., only `${project.build.finalName}.jar`.

### 17.2. Wrong outputDirectory

`outputDirectory` is a relative path **inside the archive**. Setting it mechanically to `/absolute/path/on/ci/agent` does not copy files to a user machine directory on extraction. Use clear destination names like `bin`, `lib`, `conf`, `docs`.

### 17.3. Overly Broad Includes Patterns

Pattern `**/*` under project root can sweep POMs, sources, build caches, test data, `.env` files, or secrets into the package. Review the descriptor and archive contents before publishing; prefer explicitly listing permitted files.

### 17.4. Confusing fileMode and directoryMode

`fileMode=0755` controls file permission metadata in a `fileSet`; `directoryMode` serves the corresponding role for directories. Do not grant execute bits to every JAR/README. Permission metadata inside archives does not override filesystem/ACL policies on the user's machine.

## 18. Common Mistakes with dependencySets

### 18.1. Missing Commons Lang at Runtime

If you omit `dependencySet`, `mvn test` can still PASS because Maven puts Commons Lang on the test/compile classpath. Yet the distribution only has the app JAR; calling `App.message` can throw `NoClassDefFoundError: org/apache/commons/lang3/StringUtils`.

**Fix:** check `mvn dependency:tree`, the `dependencySets` descriptor, and JARs inside `lib`, rather than manually hacking libraries into the main artifact.

### 18.2. Accidentally Bundling JUnit into the Runtime Archive

If the `dependencySet` scope is too broad or a `fileSet` copies from a full cache, `lib` may end up with JUnit even though the app does not need it. Set `scope=runtime` and inspect the archive; avoid `scope=test` for end-user bundles unless specially justified.

### 18.3. Duplicated Project Artifact

`useProjectArtifact` defaults to `true` in `dependencySet`. In this sample we **intentionally set it to `false`** because the main JAR was already placed into `lib` by a `fileSet`. Leaving it `true` can insert the project JAR twice or trigger an entry collision. Pick one single mechanism.

### 18.4. Wrong JAR Filenames

`dependencySet` uses the plugin's filename mapping. When artifacts share `artifactId`/`version`/classifier patterns, ensure mapping yields unique names. In complex projects, inspect `outputFileNameMapping` to prevent collisions in `lib`; renaming files in the archive may require updating scripts/classpaths if not using a wildcard.

## 19. How ZIP and TAR Differ Beyond File Extensions

| Aspect | ZIP | TAR | TAR.GZ |
| --- | --- | --- | --- |
| Structure | Entries inside ZIP | TAR entries | Gzip-compressed TAR entries |
| Size | ZIP-compressed | Uncompressed | Gzip-compressed |
| Common tools | `unzip`, `jar tf`, PowerShell `Expand-Archive` | `tar -tf` | `tar -tzf` |
| Unix permissions | Depends on archiver/unpacker | Unix-style permission metadata | Same as TAR |
| Target users | Common on Windows | Unix/tooling | Linux/macOS/Unix |

ZIP and TAR.GZ archives can hold identical logical contents yet differ in bytes, headers, and metadata. Do not expect matching checksums. Compute checksums **individually per file**, extract into a clean directory, and run smoke tests.

### 19.1. Long File Paths in TAR

Assembly Plugin has parameter `tarLongFileMode`, accepting modes such as `warn`, `fail`, `gnu`, `posix`. When distributions contain deep nested paths and recipients use modern `tar` tools, consider:

~~~xml
<tarLongFileMode>posix</tarLongFileMode>
~~~

This is an optional snippet **inside Maven Assembly Plugin configuration**, unnecessary for our short-path demo. Test compatibility with actual extraction tools rather than enabling it blindly for an unexamined warning.

### 19.2. Line Endings in Launchers

Unix shell scripts need shell-compatible line endings; Windows CMD scripts commonly use CRLF though many tools handle LF too. Assembly descriptors provide `lineEnding` on `fileSet`/`file`. For cross-OS releases, you can separate `fileSets` for `run.sh` and `run.cmd` to apply `unix`/`dos` respectively if build/source control environments require it. Our demo preserves source file contents for the simple scripts.

**Never enable text filtering** on binary JARs/ZIPs: it can corrupt archive bytes.

## 20. Filtering and Sensitive Data

Assembly `fileSet`/`file` has parameter `filtered` to substitute tokens in **text resources** using Maven/filter properties. Example **optional snippet, not among the 7 demo files**:

~~~xml
<fileSet>
    <directory>${project.basedir}/src/dist/conf</directory>
    <outputDirectory>conf</outputDirectory>
    <includes>
        <include>application.properties</include>
    </includes>
    <filtered>true</filtered>
</fileSet>
~~~

Use only when file contents have intentional tokens and proper charset. Do not filter images, certificates, or binary archives unless the plugin explicitly supports/targets those file types and the workflow is tested.

**Do not put real secrets** into distributed files: production DB passwords, cloud keys, API tokens, `.env`, private keys, user logs, sensitive internal hostnames. Once published, artifacts can be cached and distributed widely. Use secret-free config templates; inject secrets at deployment time via CI/secret managers under proper access controls.

Also review `LICENSE`, `NOTICE`, and OSS license obligations for runtime dependencies. The plugin copies libraries; **it does not automatically guarantee** every license requirement is satisfied.

## 21. When to Use Assembly and When to Use Shade?

Decision table:

| Need | Suitable Tool |
| --- | --- |
| Package project classes into a JAR | Maven JAR Plugin |
| Create a distribution containing `bin`, `lib`, `README` | Maven Assembly Plugin |
| Merge classes/deps and handle `ServiceLoader`, relocation | Maven Shade Plugin |
| Simple built-in JAR bundling deps | Assembly `jar-with-dependencies` |
| Build runtime image with JDK modules | JDK `jlink` |
| Build OS installer/native launcher | JDK `jpackage`/installer tools |
| Run inside a container image | Container/OCI tooling |

A project can combine **Shade then Assembly**: Shade builds the uber-JAR, and Assembly bundles it with scripts and docs. In that setup, prevent dependency JARs from being added to `lib` a second time if already inside the uber-JAR. Verify the exact artifacts Assembly selects and lifecycle execution order.

**Do not treat Assembly and Shade as interchangeable plugins** just because both can produce a `.jar` file. Assembly describes **distribution packages**, while Shade solves **class/resource merging**.

## 22. Multi-Module Builds and the Distribution-Owning Module

A reactor might look like:

~~~text
platform-parent/
├── pom.xml                 packaging=pom
├── core/
│   └── pom.xml             packaging=jar
├── cli/
│   └── pom.xml             packaging=jar
└── distribution/
    └── pom.xml             packaging=pom or jar
~~~

A distribution may need JARs from both `core` and `cli`. However, if you bind an Assembly Plugin execution in the parent and leave it **inherited** by default, the goal can run in multiple child modules, creating duplicate/empty packages or wrong paths.

Recommendations:

- Parent uses `pluginManagement` to manage **versions and shared settings** without producing outputs automatically.
- Only the distribution-owning module declares/binds `assembly:single`.
- Set `<inherited>false</inherited>` when an execution must not propagate to child modules.
- Use `dependencySets` or `moduleSets` to pull artifacts from modules once they are packaged.
- Inspect `mvn help:effective-pom` on the **exact module** creating the distribution.
- Ensure artifacts exist in the reactor in proper build order before assembling.

Example:

~~~bash
mvn -pl :distribution -am package
~~~

`-pl` selects the module by `artifactId`, and `-am` builds upstream dependent modules in the reactor. However, if a module does not genuinely declare a dependency relationship to another module, `-am` does not create build order or guarantee valid package inputs. Keep dependencies/modules explicit and avoid unintended inherited Assembly executions.

### 22.1. When to Use moduleSets?

`moduleSets` lets descriptors select project artifacts or sources from the reactor. It is helpful for system-wide ZIPs spanning modules, yet requires attention to aggregator context, lifecycle phases, and when module artifacts become ready. Do not copy a `moduleSets` snippet from another tutorial without verifying plugin version and actual reactor layout.

### 22.2. Avoid Shared Output Paths in Parallel Builds

Two modules writing into the same `target/distribution` folder or same archive filename can race on output, especially under parallel builds. A dedicated distribution module or per-module/build-ID output directory is much easier to verify.

## 23. Common Assembly Plugin Parameters

| Parameter | Meaning | Usage |
| --- | --- | --- |
| `descriptors` | Custom XML files | Used in the demo |
| `descriptorRefs` | Predefined descriptors | Use `bin` or `src` when sufficient |
| `appendAssemblyId` | Whether to append id/classifier to output | Keep `true` for distributions |
| `attach` | Whether to attach archive to Maven project | `true` for `install`/`deploy` |
| `formats` | Archive formats | Useful when overridden via profiles |
| `finalName` | Filename prefix in `target` | Does not alter Maven coordinates in repos |
| `outputDirectory` | Directory where plugin writes archives | Defaults to `target` |
| `skipAssembly` | Skip the Assembly goal | Handy when dev builds don't need dist |
| `runOnlyAtExecutionRoot` | Controls running only at execution root | Be careful in multi-module builds |
| `tarLongFileMode` | How long paths are handled in TAR | Tune only when needed |
| `dryRun` | Validate processing without creating final archive | Debug configurations |

### 23.1. Skipping Assembly Does Not Skip Tests

~~~bash
mvn -Dassembly.skipAssembly=true package
~~~

In Assembly Plugin 3.8.0, `assembly.skipAssembly` is the property for `skipAssembly`. The command still builds the main JAR and runs tests normally, skipping only the ZIP/TAR distribution execution.

Conversely:

~~~bash
mvn -DskipTests package
~~~

still builds the distribution while Surefire skips running tests. Never report "3 tests PASS" when skip flags were used.

### 23.2. Direct Goal Invocation Can Use Stale Files

~~~bash
mvn assembly:single
~~~

This goal does not automatically run `compile`/`test`/`package` beforehand. If the main JAR does not exist yet or is stale, the distribution can fail or bundle an old version. For the demo, prefer `mvn clean package` or `mvn clean install` to guarantee the full lifecycle runs.

If Assembly is already bound to `package`, running `mvn package assembly:single` runs the Assembly goal **twice** in one command; unnecessary.

## 24. Systematic Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `mvn package` produces no ZIP/TAR | `single` not bound / inactive profile | Check effective POM and logs |
| Descriptor not found | Wrong file path/XML namespace | Verify `src/assembly/distribution.xml` |
| Package misses app JAR | Wrong `fileSet` input/include or JAR not built yet | Check `target` and packaging order |
| Package misses Commons Lang | Wrong `dependencySet` scope/selection | `mvn dependency:tree`, check `lib` |
| JUnit appears in `lib` | Scope too broad or copied cache folder | Select only `runtime` dependencies |
| Runtime throws `NoClassDefFoundError` | Missing libs or wrong script classpath | Use `jar tf`, `java -cp "lib/*" ...` |
| `java -jar` fails despite `Main-Class` | Binary JAR lacks dependencies | Use distribution script or Shade |
| Script fails outside root directory | Relative lib path depends on CWD | Compute `APP_HOME` from script location |
| Extracted ZIP scatters files directly | `includeBaseDirectory=false` | Set `true` when a root folder is wanted |
| Script loses execute bit | ZIP extraction/different tool | Run `sh bin/run.sh`/restore `chmod` |
| Test/log/secret files inside package | Overly broad `fileSet` includes | Use allowlists, pre-release scans |
| Archive contains its own output ZIP/TAR | Copied all of `target` | Include only the main JAR |
| Filename lacks `-dist` | Different `id` or `appendAssemblyId` | Check descriptor/config |
| ZIP exists yet absent from repository | `attach` false or `install` not run | `mvn clean install`, inspect repo |
| Unexpected Commons Lang version | `dependencyManagement`/conflict | Effective POM/dependency tree |
| TAR long-path error | Path limit, tar mode/tool | Inspect `tarLongFileMode` |
| Multi-module builds archive in every child | Execution inherited from parent | Bind only in distribution module |
| Green build yet tests never ran | `-DskipTests` or plugin config | Check Surefire test count |
| Unable to download plugin/dependency | Maven repo/proxy/mirror issue | Fix dependency resolution first |

### 24.1. Six Investigation Steps

1. Record Maven command, Java/Maven versions, active profiles, and module.
2. Run `mvn help:effective-pom` to verify Assembly Plugin version, executions, and descriptor.
3. Check `maven-jar-plugin:jar` and `maven-assembly-plugin:single` logs, ordering, and results.
4. Read `id`/`formats`/`fileSets`/`dependencySets` in the descriptor and verify source paths.
5. Inspect archive contents via `jar tf`/`tar -tzf`, confirming main JAR, runtime libs, and scripts.
6. Extract into a clean directory and run a smoke test on a real Java runtime.

Helpful commands:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn clean package
jar tf target/assembly-demo-1.0.0-dist.zip
tar -tzf target/assembly-demo-1.0.0-dist.tar.gz
~~~

If enabling Maven debug `-X`, scrub internal secrets/URLs from logs before sharing.

## 25. CI, Releases, and Artifact Safety

A sound pipeline can separate stages:

**Build/test:** `mvn clean test` runs JUnit tests; this alone stops before `package` and builds no ZIP/TAR.

**Package:** `mvn clean package` produces the main JAR and distribution archives, checking exact filenames, classifiers, and formats.

**Archive QA:** list entries in ZIP/TAR, confirming no test-only dependencies, out-of-allowlist files, secrets, or stale versions appear.

**Smoke test:** extract ZIP/TAR and run the real script on Java 17+, without using the Maven test classpath to accidentally mask missing dependencies.

**Install/staging:** verify main and attached artifacts have right coordinates/versions. Only deploy to remote repositories when release policy permits and credentials are properly configured.

### 25.1. Reproducibility

To reproduce a distribution, record revision, Maven/JDK versions, plugin versions, dependency graph, archive contents, test reports, and individual checksums for ZIP/TAR.GZ. Metadata timestamps, file permissions, and compression affect archive bytes; the two formats **will not share identical checksums** even with identical logical contents.

### 25.2. Licenses and Configuration

Distributing runtime libraries can incur license/`NOTICE` obligations. Maintain a pipeline reviewing OSS dependencies and SBOMs per policy. Never leave credentials inside filtered `.env`/config files packaged into ZIP/TAR; anyone downloading the archive can read them regardless of `fileMode`.

## 26. Hands-On Exercises

**Exercise A — Distinguishing artifacts.** Explain the differences among the main JAR, `-dist.zip`, and `-dist.tar.gz`. Why is a separate Commons Lang JAR needed?

**Exercise B — Building the project.** Create all 7 files from sections 7–11. Run `mvn clean package`, verify 3 JUnit tests PASS and both archives exist.

**Exercise C — Selecting inputs.** Identify which `fileSet` copies the main JAR, which copies scripts, which copies README, and which `dependencySet` copies Commons Lang.

**Exercise D — Inspecting ZIP.** Use `jar tf ...dist.zip` to locate `lib/commons-lang3-3.14.0.jar`. Verify no unintended JUnit test dependencies appear.

**Exercise E — Inspecting TAR.GZ.** Run `tar -tzf` and compare logical paths with the ZIP. Why do formats differ while application contents must match?

**Exercise F — Smoke test.** Extract the ZIP and run `run.sh`/`run.cmd` for your OS. Stdout must be exact `Maven Assembly: Distribution`.

**Exercise G — Missing dependency.** In a copy of the exercise, remove `dependencySet`, rebuild, and extract into a clean directory. Predict the runtime error, then restore the descriptor.

**Exercise H — Uncompressed TAR.** Add `<format>tar</format>`, build, and inspect with `tar -tf`. Why does `tar.gz` use `-z` while plain TAR does not?

**Exercise I — Dropping the root folder.** Try `includeBaseDirectory=false` and inspect paths in the ZIP. Compare the extraction experience.

**Exercise J — Permissions.** Review `fileMode=0755` on scripts and `0644` on JAR/README. Why can ZIP extraction on Windows/Linux treat permissions differently?

**Exercise K — Attached artifacts.** Run `mvn clean install` and locate the ZIP/TAR for that version in the local repo. If files exist in `target` yet are absent from the repo, investigate `attach` and the `install` command.

**Exercise L — Assembly vs. Shade.** Design an alternative when requirements demand a single executable JAR without `lib`, explaining `META-INF/services` and relocation issues.

**Exercise M — Multi-module.** Propose a distribution-owning module for a `core` + `cli` reactor. Why shouldn't an Assembly execution be bound by default for every module?

**Exercise N — Security review.** A POM copies the entire project root into a ZIP. List risky exposed files such as `.env`, private keys, logs, or internal sources and replace with an allowlist.

**Exercise O — CI gate.** Define required evidence: 3 tests PASS, ZIP/TAR containing libs/scripts, smoke test success, attached artifacts in repository, and valid checksums.

## 27. Final Checklist

- [ ] Know the differences among binary JAR, fat JAR, and distribution archive.
- [ ] Selected Assembly Plugin 3.8.0 and goal `assembly:single`.
- [ ] Bound the goal to `package` after the main JAR can be created.
- [ ] Descriptor has proper namespace/schema, clear `id`, and explicit `formats`.
- [ ] ZIP/TAR.GZ contain a single root directory per policy.
- [ ] `fileSets` copy only permitted JAR, scripts, and README.
- [ ] `dependencySets` select only runtime libraries without duplicating the project JAR.
- [ ] JUnit test-only libraries do not enter `lib`.
- [ ] Scripts resolve `lib` relative to their own location.
- [ ] Execute permissions and line endings verified on receiving platforms.
- [ ] `mvn clean package` runs all tests and creates all archives.
- [ ] `jar tf` / `tar -tzf` confirm actual layout.
- [ ] Smoke test runs from the extracted archive without relying on the Maven classpath.
- [ ] `mvn clean install` confirms ZIP/TAR are attached under the right version.
- [ ] No secrets, logs, test reports, or out-of-policy source files leaked.
- [ ] Licenses, `NOTICE`, checksums, and SBOM handled per release policy.
- [ ] In multi-module builds, distribution has a clear module owner with no duplicate archives.

**Conclusion:** Maven Assembly Plugin specifies **which files to package, into which folders, and in which formats**. `fileSets` select files from the workspace, `dependencySets` select runtime libraries per the Maven dependency graph, and `assembly:single` at `package` produces ZIP/TAR outputs. A distribution meets standards only when it **extracts cleanly, locates all dependencies, runs properly on the target runtime, and contains nothing outside release scope**.

## 28. Official Documentation

- [Apache Maven Assembly Plugin — Introduction](https://maven.apache.org/plugins/maven-assembly-plugin/): plugin purpose and primary goal.
- [Apache Maven Assembly Plugin 3.8.0 — Usage](https://maven.apache.org/plugins/maven-assembly-plugin/usage.html): `descriptorRefs`/`descriptors`, `single`, and the `package` phase.
- [Apache Maven Assembly Plugin — assembly:single](https://maven.apache.org/plugins/maven-assembly-plugin/single-mojo.html): parameters `attach`, `appendAssemblyId`, `skipAssembly`, `formats`, `tarLongFileMode`.
- [Apache Maven Assembly Plugin — Assembly Descriptor Format](https://maven.apache.org/plugins/maven-assembly-plugin/assembly.html): `id`, `fileSets`, `files`, `dependencySets`, `moduleSets`.
- [Apache Maven Assembly Plugin — Predefined Assembly Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html): `bin`, `jar-with-dependencies`, `src`, `project`.
- [Apache Maven Assembly Plugin — Including and Excluding Artifacts](https://maven.apache.org/plugins/maven-assembly-plugin/examples/single/including-and-excluding-artifacts.html): dependency inclusion/exclusion, `useProjectArtifact`.
- [Apache Maven Assembly Plugin — Multimodule Examples](https://maven.apache.org/plugins/maven-assembly-plugin/examples/multimodule/index.html): reactor modules and distributions.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `package`/`install`/`deploy`.
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): Maven dependency scopes and transitive libraries.
- [Java SE 17 — java Launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): classpath wildcards and JVM options.
