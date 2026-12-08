# CI-Friendly Versions with revision, sha1, and changelist in Maven

## 1. Goal: Control Build Versions Without Editing POMs on Every CI Run

A Java project typically has at least three build types: development (`1.4.0-SNAPSHOT`), release (`1.4.0`), and CI builds tagged with commit provenance (`1.4.0-gabc123-SNAPSHOT`). If a repository contains dozens of modules, editing `<version>` in every POM to produce each variant easily leads to version drift, version-bump noise commits, and a tangled release pipeline.

**CI-friendly versions** is a Maven mechanism allowing three fixed-name placeholders directly in the project version:

- `${revision}` — base version component, e.g., `1.4.0`.
- `${sha1}` — optional extension component, e.g., `-gabc123`; **Maven does not fetch the Git SHA automatically**.
- `${changelist}` — status suffix component, usually `-SNAPSHOT`, or empty on release.

In a Maven 3 POM:

```xml
<version>${revision}${sha1}${changelist}</version>
<properties>
    <revision>1.4.0</revision>
    <sha1></sha1>
    <changelist>-SNAPSHOT</changelist>
</properties>
```

Maven computes the effective version **`1.4.0-SNAPSHOT`**. CI can override values via `-Drevision`, `-Dsha1`, `-Dchangelist` without editing source POMs.

This mechanism has been officially documented since **Maven 3.5.0-beta-1**. This hands-on lesson uses stable **Maven 3.9.x** and **Java 17** for full functionality and modern plugins.

### Limitations to Understand Up Front

1. This is a **version-string construction mechanism**, not a tool that auto-creates Git tags, signs artifacts, updates changelogs, or deploys.
2. **Only these three placeholder names** receive special Maven 3 handling in project version. Do not use arbitrary `${myVersion}` expecting equivalent behavior.
3. `sha1` is just a property name, not source verification; Maven **does not automatically execute `git rev-parse`**.
4. `changelist` does not auto-detect “building a release”; you/CI must pass an empty value to drop the suffix.
5. **Inter-module dependencies in Maven 3 should use `${project.version}`**, not `${revision}` as a complete version.
6. On **Maven 3**, when running `install` or `deploy`, **Flatten Maven Plugin** is normally required so published POMs have concrete coordinates that external consumers outside the reactor can resolve properly.
7. **Maven 4** introduces improvements with model `4.1.0`; do not blindly apply Maven 4 rules to Maven 3 POMs.

## 2. How Do the Three Properties Combine into a Version?

Maven evaluates an expression such as:

```text
effectiveVersion = revision + sha1 + changelist
```

This is a **string-concatenation diagram to understand the result**, not a separate expression syntax to write into the POM. Maven substitutes each supported placeholder with its value.

| revision | sha1 | changelist | Resulting Project Version |
| --- | --- | --- | --- |
| `1.4.0` | empty | `-SNAPSHOT` | `1.4.0-SNAPSHOT` |
| `1.4.0` | empty | empty | `1.4.0` |
| `1.5.0` | `-gabc123` | `-SNAPSHOT` | `1.5.0-gabc123-SNAPSHOT` |
| `2.0.0` | `-build42` | empty | `2.0.0-build42` |
| `2026.11.0` | empty | `-SNAPSHOT` | `2026.11.0-SNAPSHOT` |

Each value is **the exact string you supply**; Maven does not automatically insert a `-` hyphen or enforce semantic versioning formatting.

### `revision`: Base Version

Declare:

```xml
<revision>1.4.0</revision>
```

and override:

```bash
mvn -Drevision=1.5.0 clean verify
```

With empty `sha1` and `changelist=-SNAPSHOT`, the version is `1.5.0-SNAPSHOT`.

Do not set `revision=1.5.0-SNAPSHOT` while keeping `changelist=-SNAPSHOT`; the result becomes `1.5.0-SNAPSHOT-SNAPSHOT`, likely breaking repository policies.

### `sha1`: Optional Part of the Version String

Default declaration:

```xml
<sha1></sha1>
```

Attach a custom suffix:

```bash
mvn -Drevision=1.4.0 -Dsha1=-gabc123 -Dchangelist=-SNAPSHOT clean package
```

Result: `1.4.0-gabc123-SNAPSHOT`.

**No auto-Git logic exists.** To actually include a commit ID, the workflow must extract it from the checked-out commit and pass it to Maven. A short hash can collide if truncated too aggressively; it does not replace full Git SHAs, artifact checksums, signatures, or provenance.

### `changelist`: SNAPSHOT and Release

Default is usually:

```xml
<changelist>-SNAPSHOT</changelist>
```

On release:

```bash
mvn -Drevision=1.4.0 -Dsha1= -Dchangelist= clean package
```

Maven resolves `1.4.0`. Argument `-Dchangelist=` passes an **empty string**. Forgetting the `-` in `<changelist>-SNAPSHOT</changelist>` produces `1.4.0SNAPSHOT`, which is invalid as a standard snapshot suffix.

### Three Properties Do Not Equal Three Maven Artifact Attributes

Repositories still see a single artifact version string such as `1.4.0-gabc123-SNAPSHOT`. There are no separate revision, sha1, or changelist fields in GAV coordinates. `sha1` does not become a `classifier` either; a classifier is a distinct concept distinguishing secondary artifacts under the same GAV.

## 3. Wrong Examples: Arbitrary Properties or Nested Interpolation

**Do not substitute an arbitrary property for the supported trio:**

```xml
<!-- Not supported as a Maven 3 CI-friendly project version -->
<version>${buildVersion}</version>
```

**Do not expect nested interpolation to work as desired:**

```xml
<properties>
    <revision>1.4.0-${buildNumber}</revision>
</properties>
<version>${revision}</version>
```

The Maven CI-friendly documentation warns that nesting `${buildNumber}` inside `revision` does not behave as users expect. If a build number is truly needed, **compose the version/suffix in CI and pass a supported property**:

```bash
mvn -Drevision=1.4.0 -Dsha1=-build42 -Dchangelist=-SNAPSHOT clean verify
```

Never build version strings/commands from unvalidated user-supplied inputs. Repositories/tooling may reject versions containing illegal characters or violating release policy.

## 4. Where to Declare Properties and How to Override

Three common locations:

- **POM/parent POM `<properties>`**: shared defaults for developers.
- **`.mvn/maven.config`**: repository-scoped Maven CLI options.
- **Command line `-D...`**: explicit overrides from CI or the person running the build.

When a project defines default POM properties, CLI user properties `-Drevision=...`, `-Dsha1=...`, `-Dchangelist=...` override those defaults.

Sample `.mvn/maven.config`:

```text
-Drevision=1.4.0
-Dsha1=
-Dchangelist=-SNAPSHOT
```

This shows **file contents**, one option per line for modern Maven 3.x. This file is optional if the POM already defines defaults; the complete example below uses only POM properties.

### CI CLI Command

```bash
mvn -B -ntp -Drevision=1.4.0 -Dsha1= -Dchangelist=-SNAPSHOT clean verify
```

`-B` enables batch mode, `-ntp` disables transfer progress. These flags are unrelated to version semantics, yet keep CI logs clean.

Before building, inspect Maven and JDK:

```bash
mvn -version
java -version
javac -version
```

**`mvn -version` does not return the project version**; it prints the Maven distribution and JVM running Maven. To see the resolved project version, use Maven Help Plugin.

## 5. Maven 3 Multi-Module: Sharing a Version Across Parent and Children

A reactor with a parent POM and two modules:

```text
ci-friendly-demo/
├── pom.xml
├── greeter-core/
│   └── pom.xml
└── greeter-cli/
    └── pom.xml
```

In parent:

```xml
<groupId>dev.lesson</groupId>
<artifactId>ci-friendly-demo</artifactId>
<version>${revision}${sha1}${changelist}</version>
<packaging>pom</packaging>
```

In children:

```xml
<parent>
    <groupId>dev.lesson</groupId>
    <artifactId>ci-friendly-demo</artifactId>
    <version>${revision}${sha1}${changelist}</version>
</parent>
```

Parent version, groupId, and properties are inherited. When CI overrides revision/changelist, the whole reactor shares a consistent project version.

**Inter-module dependencies are a different matter.** In `greeter-cli/pom.xml`, the dependency on `greeter-core` must use:

```xml
<dependency>
    <groupId>dev.lesson</groupId>
    <artifactId>greeter-core</artifactId>
    <version>${project.version}</version>
</dependency>
```

Do not change it to:

```xml
<!-- Do not use for inter-module dependencies in the composite version example -->
<version>${revision}</version>
```

For example, if CI resolves `1.4.0-gabc123-SNAPSHOT`:

- `${project.version}` is **`1.4.0-gabc123-SNAPSHOT`**.
- `${revision}` is only **`1.4.0`**.
- If the dependency used `${revision}`, Maven would try resolving `greeter-core:1.4.0`, which the current reactor is not building.

Official Maven documentation also instructs using `${project.version}` for **inter-module dependencies**, even when the parent only uses `${revision}`.

### `<modules>` Does Not Create Dependency Edges

`<modules>` in the aggregator only selects modules for the Maven reactor to manage. `greeter-cli` does not automatically receive `greeter-core` on its classpath unless you declare `<dependency>`. Parent/aggregator and dependency graph are distinct concepts.

## 6. Hands-On Java 17 Project: Parent, Core Library, and CLI

We build a project with **three POMs and three Java files**, including one JUnit test. No database, network service, or native tool required. Default version is `1.4.0-SNAPSHOT` and can be changed via CI commands.

**Requirements:** Maven 3.9.x (or compatible Maven 3), JDK 17+, Maven Central/mirror to download plugins and JUnit. `deploy` is optional and not run in the demo.

### Full Structure

```text
ci-friendly-demo/
├── pom.xml
├── greeter-core/
│   ├── pom.xml
│   └── src/main/java/dev/lesson/core/Greeter.java
└── greeter-cli/
    ├── pom.xml
    ├── src/main/java/dev/lesson/cli/Main.java
    └── src/test/java/dev/lesson/cli/MainTest.java
```

### 6.1. Root `ci-friendly-demo/pom.xml` — Complete POM

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>ci-friendly-demo</artifactId>
    <version>${revision}${sha1}${changelist}</version>
    <packaging>pom</packaging>

    <modules>
        <module>greeter-core</module>
        <module>greeter-cli</module>
    </modules>

    <properties>
        <revision>1.4.0</revision>
        <sha1></sha1>
        <changelist>-SNAPSHOT</changelist>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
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
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>flatten-maven-plugin</artifactId>
                <version>1.8.0</version>
                <configuration>
                    <updatePomFile>true</updatePomFile>
                    <flattenMode>resolveCiFriendliesOnly</flattenMode>
                </configuration>
                <executions>
                    <execution>
                        <id>flatten-ci-versions</id>
                        <phase>process-resources</phase>
                        <goals>
                            <goal>flatten</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>flatten-clean</id>
                        <phase>clean</phase>
                        <goals>
                            <goal>clean</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation:**

1. `<version>${revision}${sha1}${changelist}</version>` is interpreted by Maven 3 under the CI-friendly mechanism.
2. `<packaging>pom</packaging>` means root is a parent/aggregator and does not package a Java JAR.
3. `<modules>` explicitly lists the two child directories.
4. Defaults produce version `1.4.0-SNAPSHOT`, still overridable from the command line.
5. `maven.compiler.release=17` selects the Java platform/compiler release. Compiler, Surefire, and JAR plugin versions are pinned in `pluginManagement` for `jar`-packaged children.
6. **Flatten Maven Plugin 1.8.0** is declared in `build/plugins`; plugin executions are inherited by children by default.
7. `resolveCiFriendliesOnly` focuses on resolving CI-friendly placeholders without stripping other metadata elements like other flatten modes do.
8. `updatePomFile=true` ensures Maven uses the flattened POM during `install`/`deploy`, which is especially critical for **parents with `pom` packaging**.
9. Goal `flatten` runs at `process-resources` before install/deploy; goal `clean` removes old generated flattened POMs during Maven's clean lifecycle.

### 6.2. `greeter-core/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.lesson</groupId>
        <artifactId>ci-friendly-demo</artifactId>
        <version>${revision}${sha1}${changelist}</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeter-core</artifactId>
    <packaging>jar</packaging>
</project>
```

No child `<version>` is needed since the version is inherited from the parent. `relativePath` helps Maven locate the source parent within the reactor; external consumers still need to resolve the parent artifact from an appropriate repository.

### 6.3. `greeter-core/src/main/java/dev/lesson/core/Greeter.java`

```java
package dev.lesson.core;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

No external Java libraries—just a single deterministic method to verify module dependency and runtime behavior.

### 6.4. `greeter-cli/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.lesson</groupId>
        <artifactId>ci-friendly-demo</artifactId>
        <version>${revision}${sha1}${changelist}</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeter-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeter-core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`<version>${project.version}</version>` on the `greeter-core` dependency is a key line: it keeps the internal dependency at the **resolved project version**, even when CI overrides `revision`, `sha1`, or `changelist`. JUnit Jupiter uses test scope so it is excluded from the normal application runtime classpath.

### 6.5. `greeter-cli/src/main/java/dev/lesson/cli/Main.java`

```java
package dev.lesson.cli;

import dev.lesson.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("GREETING=" + Greeter.greet("Maven"));
    }
}
```

The CLI module imports from the core module, proving an actual compile-time dependency between the two modules.

### 6.6. `greeter-cli/src/test/java/dev/lesson/cli/MainTest.java`

```java
package dev.lesson.cli;

import static org.junit.jupiter.api.Assertions.assertEquals;

import dev.lesson.core.Greeter;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void usesCoreDependency() {
        assertEquals("Hello, Maven!", Greeter.greet("Maven"));
    }
}
```

The JUnit test has no database/network dependencies and prints nothing to stdout. Surefire detects `MainTest` under default unit test naming rules.

### 6.7. Build the Entire Reactor

From the `ci-friendly-demo/` root:

```bash
mvn -version
mvn -B -ntp clean verify
```

Expected results if Maven resolves plugins/dependencies successfully:

- Parent, core, and CLI resolve to version `1.4.0-SNAPSHOT`.
- Module core is built before CLI due to the dependency relationship.
- `MainTest` executes one test and passes.
- JARs are created under `greeter-core/target` and `greeter-cli/target`.
- Flatten Plugin creates generated POMs preparing consumer metadata.

Expected **file paths**, not the entirety of Maven output:

```text
greeter-core/target/greeter-core-1.4.0-SNAPSHOT.jar
greeter-cli/target/greeter-cli-1.4.0-SNAPSHOT.jar
greeter-cli/target/surefire-reports/
```

### 6.8. Run CLI from Compiled Classes

Linux/macOS:

```bash
java -cp "greeter-cli/target/classes:greeter-core/target/classes" dev.lesson.cli.Main
```

Windows PowerShell:

```powershell
java -cp "greeter-cli/target/classes;greeter-core/target/classes" dev.lesson.cli.Main
```

**Exact stdout of Java main:**

```text
GREETING=Hello, Maven!
```

Both directories are specified on the classpath because CLI needs classes from core. `-cp` uses `:` on Linux/macOS and `;` on Windows.

### 6.9. Run from the Two Packaged JARs

Linux/macOS:

```bash
java -cp "greeter-cli/target/greeter-cli-1.4.0-SNAPSHOT.jar:greeter-core/target/greeter-core-1.4.0-SNAPSHOT.jar" dev.lesson.cli.Main
```

Windows PowerShell:

```powershell
java -cp "greeter-cli/target/greeter-cli-1.4.0-SNAPSHOT.jar;greeter-core/target/greeter-core-1.4.0-SNAPSHOT.jar" dev.lesson.cli.Main
```

Stdout remains:

```text
GREETING=Hello, Maven!
```

**Do not use `java -jar` here:** the example uses the standard Maven Jar Plugin without configuring `Main-Class` or runtime dependency packaging to create an executable JAR. This lesson focuses on **CI-friendly versions and consumer POMs**; do not confuse running Java main with an executable JAR.

## 7. Changing Versions Across the Reactor Without Editing Source

Run all commands at the root.

### Testing a New revision

```bash
mvn -B -ntp -Drevision=1.5.0 clean verify
```

With empty `sha1` and default `changelist`, artifacts carry versions:

```text
greeter-core-1.5.0-SNAPSHOT.jar
greeter-cli-1.5.0-SNAPSHOT.jar
```

Both parent and children resolve to the same version, and the CLI -> core dependency follows `1.5.0-SNAPSHOT` via `${project.version}`.

### Testing a Commit Suffix

```bash
mvn -B -ntp -Drevision=1.5.0 -Dsha1=-gabc123 -Dchangelist=-SNAPSHOT clean verify
```

Expected artifact names:

```text
greeter-core-1.5.0-gabc123-SNAPSHOT.jar
greeter-cli-1.5.0-gabc123-SNAPSHOT.jar
```

### Testing a Release Version

```bash
mvn -B -ntp -Drevision=1.5.0 -Dsha1= -Dchangelist= clean verify
```

Expected:

```text
greeter-core-1.5.0.jar
greeter-cli-1.5.0.jar
```

This only builds with a **release-like version string**; it does not automatically create tags, signatures, or upload artifacts to a release repository.

### Selecting Modules and Dependencies with `-pl` and `-am`

```bash
mvn -B -ntp -pl greeter-cli -am clean verify
```

`-pl` selects the CLI module, while `-am` instructs the reactor to build upstream modules needed by CLI—specifically `greeter-core` here. Omitting `-am` when the local repository lacks core at the matching version may cause Maven to fail dependency resolution.

## 8. Checking the Version Maven Actually Resolved

### 8.1. Maven Version vs. Project Version

```bash
mvn -version
```

only reports the Maven distribution and Java runtime, not which version the project will release.

To inspect the root project version:

```bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
```

Expected value:

```text
1.4.0-SNAPSHOT
```

With overrides:

```bash
mvn -q -Drevision=1.5.0 -Dsha1=-gabc123 -Dchangelist=-SNAPSHOT help:evaluate -Dexpression=project.version -DforceStdout
```

Expected value:

```text
1.5.0-gabc123-SNAPSHOT
```

This is the **expression value**; Maven/plugins may print additional logs or hints depending on configuration, so avoid fragile exact-string assertions against full console output.

### 8.2. Inspecting a Specific Module

```bash
mvn -q -pl greeter-cli help:evaluate -Dexpression=project.version -DforceStdout
```

With defaults, the module version is also `1.4.0-SNAPSHOT`. In real systems with profiles or per-module versions, inspect the exact target project.

### 8.3. Effective POM

```bash
mvn help:effective-pom
mvn help:active-profiles
```

These commands inspect parent inheritance, properties, plugin management, and dependency versions. **The effective POM is not necessarily the POM that gets installed/deployed**, because Flatten Plugin may swap the project's POM file after the goal executes.

## 9. Why Flatten on Maven 3 install/deploy?

Inside the reactor, Maven knows `revision`, `sha1`, and `changelist`. However, consumers outside the reactor do not always share those build properties and context. If Maven 3 publishes the POM verbatim with:

```xml
<version>${revision}${sha1}${changelist}</version>
```

consumers can fail to resolve parent/dependency metadata even if the JAR filename is correct.

An **illustrative error**, not full output:

```text
Could not find artifact dev.lesson:ci-friendly-demo:pom:${revision}${sha1}${changelist}
```

Official Maven docs recommend **Flatten Maven Plugin** for Maven 3 CI-friendly versions when you want `install` or `deploy` to produce consumer-usable POMs.

### 9.1. `flattenMode=resolveCiFriendliesOnly`

```xml
<configuration>
    <updatePomFile>true</updatePomFile>
    <flattenMode>resolveCiFriendliesOnly</flattenMode>
</configuration>
```

With this mode, Flatten Maven Plugin replaces **CI-friendly placeholders** with their resolved values while preserving the rest per mode policy. It differs from flatten modes that aggressively strip parent, build/plugins, metadata, or dependencies.

### 9.2. `updatePomFile=true` on Parents with `pom` Packaging

Per Flatten Plugin docs, by default the generated flattened POM is set as the project POM file for projects with packaging **other than `pom`**. For a parent POM with `pom` packaging, set `updatePomFile=true` if you want the parent to use the flattened POM during install/deploy.

If `.flattened-pom.xml` is created yet `install` still uploads the original POM, consumers may still hit the unresolved-placeholder failure.

### 9.3. Binding flatten Before install/deploy

Binding `flatten:flatten` to `process-resources` ensures the resolved POM is ready before `package/install/deploy`:

```xml
<execution>
    <id>flatten-ci-versions</id>
    <phase>process-resources</phase>
    <goals>
        <goal>flatten</goal>
    </goals>
</execution>
```

Binding `flatten:clean` to the clean lifecycle removes generated files. The complete POM in Section 6 already configures both executions. Running `mvn clean install` from root builds and installs modules and parent with proper versions.

### 9.4. Generated `.flattened-pom.xml`

After building, you may see:

```text
ci-friendly-demo/.flattened-pom.xml
ci-friendly-demo/greeter-core/.flattened-pom.xml
ci-friendly-demo/greeter-cli/.flattened-pom.xml
```

Inspect the **actual files** without hand-editing them:

- Is `<version>` of the project a concrete version?
- Does `<parent><version>` in children have a concrete value?
- Were `${revision}`, `${sha1}`, `${changelist}` substituted in the required fields?
- Were critical dependencies, `dependencyManagement`, and plugin metadata preserved per policy?
- Which file will Maven Install/Deploy Plugin actually use?

In many repositories, `.flattened-pom.xml` is added to `.gitignore` as a generated output, though you should follow your project's source-control policy.

## 10. Build, Install, and Test with an Independent Consumer

### 10.1. Install the Reactor

```bash
mvn -B -ntp clean install
```

With defaults, artifact coordinates are:

```text
dev.lesson:ci-friendly-demo:pom:1.4.0-SNAPSHOT
dev.lesson:greeter-core:jar:1.4.0-SNAPSHOT
dev.lesson:greeter-cli:jar:1.4.0-SNAPSHOT
```

Default paths in the Maven local repository look like:

```text
~/.m2/repository/dev/lesson/ci-friendly-demo/1.4.0-SNAPSHOT/
~/.m2/repository/dev/lesson/greeter-core/1.4.0-SNAPSHOT/
~/.m2/repository/dev/lesson/greeter-cli/1.4.0-SNAPSHOT/
```

If `settings.xml` specifies a custom `localRepository`, actual paths will differ. This is simply a map showing where to inspect.

### 10.2. Inspect the Installed POM, Not Just the JAR Name

In the installed POM, concrete versions should appear, e.g.:

```xml
<version>1.4.0-SNAPSHOT</version>
```

Child POMs must also carry a concrete parent version. If `${revision}${sha1}${changelist}` still remains in critical version positions, investigate the `flatten`/`updatePomFile` execution, plugin inheritance, and Maven Install Plugin POM source.

**A correct JAR filename does not prove the published POM is correct.** That is especially dangerous when a project builds cleanly inside its own reactor while external consumers fail to resolve parent/dependencies.

### 10.3. Independent Consumer POM

Another project, **declaring none of the three CI-friendly properties**, can use this POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>greeter-consumer</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.lesson</groupId>
            <artifactId>greeter-core</artifactId>
            <version>1.4.0-SNAPSHOT</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a POM for a **separate consumer**; do not add it to the reactor. With source `src/main/java/dev/consumer/App.java`:

```java
package dev.consumer;

import dev.lesson.core.Greeter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("consumer"));
    }
}
```

once `greeter-core` is properly installed, running:

```bash
mvn -B -ntp clean compile
```

can resolve the dependency and compile the class. **Stdout when running `App.main` with a runtime classpath containing the core JAR** (not stdout of `mvn compile`):

```text
Hello, consumer!
```

The consumer example proves why concrete-versioned POMs matter. Running Java still requires providing the runtime classpath or appropriate app packaging; `mvn compile` does not start the program.

## 11. CI Snapshots and Releases: Real-World Command Examples

### Routine CI Testing

```bash
mvn -B -ntp -Drevision=1.4.0 -Dsha1= -Dchangelist=-SNAPSHOT clean verify
```

All modules use `1.4.0-SNAPSHOT`. Nothing is uploaded to a repository yet.

### CI Attaching a Commit Suffix

Linux Bash on a repo checked out at the target commit:

```bash
COMMIT_SHORT="$(git rev-parse --short=7 HEAD)"
mvn -B -ntp -Drevision=1.4.0 "-Dsha1=-g${COMMIT_SHORT}" -Dchangelist=-SNAPSHOT clean verify
```

If `COMMIT_SHORT=abc1234`, the resolved version is:

```text
1.4.0-gabc1234-SNAPSHOT
```

This is an **illustrative Bash script**. On PowerShell, use equivalent variable/command substitution syntax. Never construct commands from raw branch names or untrusted strings; CI must validate inputs.

A short commit hash does not guarantee absolute uniqueness and does not replace full Git SHA/provenance; record those in build records/SBOM/artifact metadata as appropriate.

### CI Building a Release Version

```bash
mvn -B -ntp -Drevision=1.4.0 -Dsha1= -Dchangelist= clean verify
```

If release QA succeeds and the project has repository policy/credentials:

```bash
mvn -B -ntp -Drevision=1.4.0 -Dsha1= -Dchangelist= deploy
```

**Never run `deploy` against a real repository without proper permissions and release authorization.** It uploads Maven artifacts/POMs; it does not create Git tags, push Docker images, or deploy services.

Running `verify` and `deploy` as two invocations may re-execute parts of the build. For systems requiring immutable artifacts, ensure the artifact tested and the artifact published have **identical QA-verified contents** or prove reproducible rebuilds. Never test a SNAPSHOT version and silently publish a different release version without verifying the final artifact.

## 12. Parent POM, BOM, dependencyManagement, and Consumer Metadata

A root parent can contain `dependencyManagement`, `pluginManagement`, and `properties` essential to children and consumers. When flattening POMs:

- `resolveCiFriendliesOnly` is chosen to resolve CI-friendly variables while keeping most of the POM model intact, avoiding dropping necessary configuration.
- If a POM is a **BOM** meant for importing, Flatten Plugin also offers `flattenMode=bom`, yet that carries a different POM-content policy; do not swap `resolveCiFriendliesOnly` for `bom` without checking purpose and metadata.
- Parent `groupId/artifactId/version` must be concrete if consumers resolve via repository GAV.
- Internal module dependency versions should reflect the **resolved project version**, not an undeclared property at consumers.
- `pluginManagement` governs plugin versions; it does not automatically bind Failsafe or arbitrary goals to the lifecycle.
- CI-friendly properties are not a Maven BOM: they do not bulk-manage versions of external dependencies.

If a project relies on external parents or BOMs, inspect the **actual published POM** to confirm metadata complies with policy. Never assume “`.flattened-pom.xml` exists” is enough.

## 13. Maven 3 vs. Maven 4: Different Scopes of Applicability

Maven 4 has dedicated documentation for **multi-subproject builds with model 4.1.0**, improving automatic version resolution for parents/subprojects and dependencies.

| Feature | Maven 3 + model 4.0.0 | Maven 4 + model 4.1.0 |
| --- | --- | --- |
| CI-friendly version placeholders | `revision`/`sha1`/`changelist` supported | Continued/enhanced support in Maven 4 |
| Child parent version | Must use Maven 3-compatible syntax; may use CI-friendly placeholder | Can auto-detect parent/version under the new model |
| Cross-module dependencies | Use `${project.version}` for same-version modules | Version can be omitted with matching subproject auto-versioning |
| Installing/deploying CI-friendly POMs | Usually requires Flatten Plugin | Per Maven 4 model 4.1.0 docs with automatic versioning, no longer needs Flatten as in Maven 3 |
| POM and plugin compatibility | Maven 3 conventions | Has model/plugin changes requiring separate migration |

**This lesson intentionally uses Maven 3 + model 4.0.0.** Do not delete parent versions or inter-module dependency versions from the example POMs just from reading Maven 4 docs. Read the migration guide for your exact Maven version before switching strategies.

## 14. Distinguishing CI-Friendly from Versions and Release Plugins

- **Versions Maven Plugin** edits existing versions inside POMs, suited when teams want version updates recorded in Git commits.
- **Maven Release Plugin** supports prepare/tag/perform workflows tied to SCM and repository configuration, not just an expression in `<version>`.
- **CI-friendly placeholders** allow one source tree to build with multiple resolved versions from CI without modifying POMs per invocation.

No single option is “best” for every team. If release governance demands a dedicated commit bumping versions and tagging, literal versions may be simpler. If CI derives versions from Git tags/build context, CI-friendly reduces POM churn and keeps reactors aligned.

**CI-friendly does not enforce semantic versioning.** CI must validate version formats, prevent illegal reuse of release versions, and preserve immutable releases per repository policy.

## 15. Troubleshooting Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Project version contains literal `${buildVersion}` | Used property outside the three CI-friendly names in Maven 3 version | Use `revision`/`sha1`/`changelist` or another versioning mechanism |
| Version becomes `1.4.0-SNAPSHOT-SNAPSHOT` | SNAPSHOT suffix added twice | Omit suffix from revision if changelist already sets `-SNAPSHOT` |
| Version becomes `1.4.0SNAPSHOT` | `changelist` missing hyphen | Use `-SNAPSHOT` |
| `sha1` empty despite Git repo | Maven does not auto-read commit ID | CI must pass `-Dsha1=...` |
| CLI module cannot find core module | Inter-module dependency used `${revision}` instead of `${project.version}` | Fix dependency version |
| Root build passes, consumer fails | Published POM retains unresolved CI-friendly placeholders | Use Flatten Plugin and consumer test |
| Installed parent POM retains placeholders | Parent with `pom` packaging did not use flattened POM | Verify `updatePomFile=true` and execution |
| `.flattened-pom.xml` not generated | Flatten goal unbound or phase skipped | Check effective POM and Maven logs |
| Help Plugin version differs from POM default | CLI `-D`, `maven.config`, or active profile | Inspect effective project version |
| `-pl greeter-cli` fails while root passes | Core version absent from local repo and not built | Add `-am` |
| `mvn deploy` targets wrong repository | Wrong `distributionManagement`/settings/credentials | Check repository config and policy |
| Release artifact overwritten | Reused an old release version | Enable immutable release policy; check tags/digests |
| Maven 3 POM missing parent version after following Maven 4 guide | Mixed model 4.1.0 with 4.0.0 | Keep Maven 3-compatible declarations |
| JAR filename right yet metadata broken | Checked only filename, ignored published POM | Inspect installed/deployed POM |
| Invalid version from raw Git branch | Unnormalized/unvalidated input | Supply sanitized version string from CI |

### Diagnostic Commands

```bash
mvn -version
mvn help:active-profiles
mvn help:effective-pom
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -B -ntp clean verify
```

If more detail is needed:

```bash
mvn -B -ntp -e clean install
mvn -B -ntp -X clean install
```

`-X` may print local paths, repository URLs, system properties, and sensitive configuration fragments. Never post unfiltered debug logs publicly; never use a production deploy to “test version flags”.

## 16. Self-Check Exercises

**Q1.** POM has `<version>${revision}${sha1}${changelist}</version>`, defaults `revision=1.4.0`, `sha1` empty, `changelist=-SNAPSHOT`. What is the version?

**Answer:** `1.4.0-SNAPSHOT`.

**Q2.** Run `-Drevision=2.0.0 -Dsha1= -Dchangelist=`. What is the version?

**Answer:** `2.0.0`.

**Q3.** Can `${ciVersion}` replace `${revision}` in the project version position in Maven 3?

**Answer:** Not under the special CI-friendly mechanism. Use only the three supported property names.

**Q4.** Does Maven automatically compute `sha1` from Git HEAD?

**Answer:** No. CI must pass the property if a commit suffix is desired.

**Q5.** Composite resolved version is `1.4.0-gabc123-SNAPSHOT`. Should a dependency in the same reactor use `${revision}` or `${project.version}`?

**Answer:** Use `${project.version}` to reference the full version.

**Q6.** Does `mvn clean package` passing in the reactor prove an external Maven consumer can install the dependency outside the reactor?

**Answer:** No. You must verify the installed/deployed POM, proper flattening, and test an independent consumer.

**Q7.** Why does `<updatePomFile>true</updatePomFile>` matter on parents with `pom` packaging?

**Answer:** If a flattened POM is created yet Maven installs the original parent POM, consumers may still hit unresolved placeholders. This setting lets the plugin point install/deploy to the flattened POM.

**Q8.** Is `flattenMode=resolveCiFriendliesOnly` meant to strip all dependencies?

**Answer:** No. It resolves CI-friendly placeholders while keeping most of the POM model.

**Q9.** Maven 4 model 4.1.0 has subproject auto-versioning; can Maven 3 omit child parent versions the same way?

**Answer:** No. The two models have different rules; the demo uses Maven 3 model 4.0.0.

**Q10.** Does `-Dchangelist=` automatically push artifacts or create a Git tag?

**Answer:** No. It only affects the resolved project version for that invocation.

## 17. Checklist for Real CI Pipelines

- [ ] Know the repository's Maven distribution and POM model version.
- [ ] Use only `revision`, `sha1`, `changelist` as Maven 3 project version placeholders.
- [ ] POM defines defaults so developers can build locally without CI.
- [ ] Neither `revision` nor `changelist` appends `-SNAPSHOT` twice.
- [ ] CI passes version overrides explicitly and consistently across jobs/modules.
- [ ] Do not assume Maven auto-populates `sha1` from Git.
- [ ] CI verifies the actual Git commit and stores full SHA/provenance separately.
- [ ] Parent and child POMs follow the same composite version policy.
- [ ] Inter-module dependencies use `${project.version}`.
- [ ] `mvn help:evaluate` shows the expected version.
- [ ] Maven distribution version is not confused with project artifact version.
- [ ] Flatten Maven Plugin runs prior to install/deploy.
- [ ] `flattenMode=resolveCiFriendliesOnly` aligns with consumer metadata needs.
- [ ] Parents with `pom` packaging use the flattened POM when needed via `updatePomFile=true`.
- [ ] Inspected both the generated flattened POM and the **installed POM**.
- [ ] Tested with a consumer that does not declare CI-friendly properties.
- [ ] Never claim Maven repository metadata is valid solely from JAR filenames.
- [ ] Release repository disallows overwriting already-published versions per policy.
- [ ] Never leak secrets/tokens into POMs or CLI logs.
- [ ] Unit tests run and reports checked before releasing.
- [ ] Maven 3 rules distinguished from Maven 4 model 4.1.0.
- [ ] CI-friendly versions treated as a naming mechanism, not a replacement for release/QA/security workflows.

**Conclusion:** In Maven 3, CI-friendly versions use **`${revision}`, `${sha1}`, and `${changelist}`** to compute project versions without editing POMs on every CI run. In multi-module reactors, declare internal dependencies with **`${project.version}`**. When running install/deploy, use **Flatten Maven Plugin** or an equivalent verified POM-export mechanism so consumers never encounter unresolved placeholders. Never confuse generating a version string with signing, releasing, or deploying artifacts.

## Official Sources

- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [MojoHaus — Flatten Maven Plugin Usage](https://www.mojohaus.org/flatten-maven-plugin/usage.html)
- [MojoHaus — flatten:flatten Goal Parameters](https://www.mojohaus.org/flatten-maven-plugin/flatten-mojo.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Configuring Maven](https://maven.apache.org/configure.html)
- [Apache Maven — Maven 4 Migration Guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)

*Illustrative project based on Maven 3, POM model 4.0.0, Java 17, Flatten Maven Plugin 1.8.0, JUnit Jupiter 5.11.4, and pinned Maven plugins. Real release commands require verifying repository/credentials, consumer POMs, and quality assurance workflows.*
