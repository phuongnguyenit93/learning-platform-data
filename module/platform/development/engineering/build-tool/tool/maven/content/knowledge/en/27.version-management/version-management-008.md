# Role of Flatten Maven Plugin When a Consumer-Ready POM Is Needed

## 1. The Problem: Build POMs and Consumer POMs Have Different Needs

In a Maven project, `pom.xml` usually holds information both **to build the artifact** and **for other projects to consume the artifact**. Developers need parent POMs, plugins, profiles, compiler settings, release processes, and version variables such as `${revision}`. Library users (consumers) usually need `groupId:artifactId:version`, artifact type, dependencies with valid versions, scopes, exclusions, and release metadata.

If you publish a POM verbatim while it still depends on an unpublished internal parent or a CI-supplied version variable, consumers can fail even if the JAR downloads cleanly. MojoHaus **Flatten Maven Plugin** produces a **flattened POM** that handles build-only details and normalizes essential consumer information.

The plugin has two core goals:

- `flatten:flatten`: generates a flattened POM, named `.flattened-pom.xml` by default, and depending on `updatePomFile`, can switch `MavenProject`'s POM reference to this file.
- `flatten:clean`: cleans up the generated flattened POM.

When properly configured and executed **before** `install`/`deploy`, Maven uploads the flattened POM to the repository alongside the binary artifact. The plugin does not modify bytecode, bundle JARs, publish without `install`/`deploy`, or replace Maven Versions Plugin or dependency scanners.

### Learning Objectives

1. Distinguish source/build POM, effective POM, and the actual POM in the artifact repository.
2. Understand Maven CI-friendly versions `${revision}`, `${sha1}`, `${changelist}` and why they relate to published POMs.
3. Configure `flatten-maven-plugin` in the lifecycle, `updatePomFile`, and cleanup.
4. Know how to select `flattenMode=defaults`, `oss`, `ossrh`, `bom`, `resolveCiFriendliesOnly`, `clean`, or `fatjar`.
5. Distinguish `flattenDependencyMode=direct`, `inherited`, and `all`.
6. Understand the risk of publishing a BOM or parent POM whose information gets stripped.
7. Build a Java 17 library using a CI-friendly version and inspect both the generated POM and installed POM.
8. Write a separate Maven consumer project declaring only the library's GAV, run Java, and verify transitive dependencies.
9. Diagnose repository POM, profile, GAV, parent, `dependencyManagement`, and Maven 4 difference errors.
10. Know the verification checklist to run prior to a release.

## 2. Three POM Types: Do Not Confuse Their Purposes

### 2.1. Build POM (Source `pom.xml`)

This is the file developers commit to Git and edit directly. It may contain:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>greeting-lib</artifactId>
  <version>${revision}</version>
  <properties>
    <revision>1.4.2</revision>
    <commons.version>3.17.0</commons.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.commons</groupId>
      <artifactId>commons-lang3</artifactId>
      <version>${commons.version}</version>
    </dependency>
  </dependencies>
  <!-- build/plugins/profiles ... -->
</project>
~~~

This is an **illustrative fragment**; the complete runnable POM is in Section 8. `${revision}` sets the CI-friendly project version, while `${commons.version}` is standard Maven property interpolation. When the producer builds, Maven resolves both. However, if a consumer reads a published POM where placeholders or parents still depend on the build environment, the artifact can become unusable.

### 2.2. Effective POM

Maven combines the source POM with parent, Super POM, active profiles, defaults, `dependencyManagement`, and properties to construct the **effective model** for the current build session. You can export it:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
~~~

The effective POM is a build debugging tool; it is **not automatically the POM installed into local/remote repositories**. It often carries extensive plugin/build configuration that consumers do not need.

### 2.3. Flattened/Consumer POM

The generated POM may resemble:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>greeting-lib</artifactId>
  <version>1.4.2</version>
  <packaging>jar</packaging>
  <dependencies>
    <dependency>
      <groupId>org.apache.commons</groupId>
      <artifactId>commons-lang3</artifactId>
      <version>3.17.0</version>
    </dependency>
  </dependencies>
</project>
~~~

This only **illustrates the required fields**, not a byte-for-byte guaranteed output file. Different modes retain or drop different elements, such as licenses, SCM, repositories, properties, and `dependencyManagement`.

Key point: artifact `version` is now `1.4.2` and the dependency version is `3.17.0`, rather than forcing consumers to know `revision` or `commons.version` from the producer's context.

### 2.4. Pipeline Diagram

~~~text
source pom.xml
  |
  +--> Maven build/effective model --> compiler/test/package --> library.jar
  |
  +--> flatten:flatten  --> .flattened-pom.xml
                                  |
                        updatePomFile=true
                                  |
                                  v
                       MavenProject.file reference
                                  |
                             install/deploy
                                  |
                     repository .pom + .jar
                                  |
                                  v
                         consumer Maven build
~~~

`updatePomFile` updates the **MavenProject POM file reference** for the session; it does not open and overwrite source `pom.xml` on disk. This is not a plugin for editing `<version>` in source POMs.

## 3. Why Does Maven Need a Dedicated Published POM?

### 3.1. CI-Friendly Project Version Placeholders

Maven 3.5+ permits special property names inside `project.version`, such as:

~~~xml
<version>${revision}</version>
~~~

or combinations of `revision`, `sha1`, `changelist`. With versions supplied via:

~~~xml
<properties>
  <revision>1.4.2</revision>
</properties>
~~~

or CLI:

~~~bash
mvn -B -ntp -Drevision=1.4.3-SNAPSHOT clean package
~~~

the producer build can determine its version. However, publishing a POM with `<version>${revision}</version>` where consumers lack the property is **unsafe release metadata**. The Maven CI Friendly guide recommends Flatten Plugin in the install/deploy workflow for such setups.

Never use an arbitrary key like `${myVersion}` in project version assuming equivalent CI-friendly semantics. Furthermore, inter-module dependencies follow their own rules; in multi-module builds, Maven docs instruct using `${project.version}` where appropriate.

### 3.2. Build-Only Parent POM Not Present in the Repository

A source project may use:

~~~xml
<parent>
  <groupId>dev.example.build</groupId>
  <artifactId>internal-parent</artifactId>
  <version>42</version>
</parent>
~~~

If the consumer POM retains this parent GAV yet the consumer repository cannot access that parent, Maven throws `Non-resolvable parent POM`. For an ordinary library, flattening can remove the parent after resolving necessary inherited values. However, for an artifact that **is itself a published parent POM**, stripping `build`/`properties`/`pluginManagement` breaks the inheritance contract. Never pick one flatten mode for every POM type.

### 3.3. Missing Dependency Versions and Metadata

If the source library uses `dependencyManagement`, imported BOMs, inherited dependencies, or version properties, the consumer POM must describe the graph accurately. If flattening drops a version or strips a runtime-required dependency, consumers can hit `Could not resolve dependencies` or `NoClassDefFoundError` at call time. Hence, **plugin execution alone is not proof of valid output**; you must read the generated/installed POM and test an external consumer outside the reactor.

### 3.4. Build-Only Plugins Need Not Be Passed to Library Consumers

Maven Compiler Plugin, Surefire, Javadoc, Source Plugin, JaCoCo, release profiles, and code-formatting rules exist primarily to build the artifact; consumers of an ordinary library usually do not need them in the POM. Conversely, `licenses`, `developers`, `scm`, and `description` may still be mandatory under public repository policy. That is why `flattenMode` must match the artifact type and target repository.

## 4. Plugin and Lifecycle

Plugin coordinates:

~~~text
org.codehaus.mojo:flatten-maven-plugin
~~~

This lesson uses **1.8.0** to match verified official documentation. Newer versions may exist; read release notes and compare generated POMs when upgrading. Never assume defaults stay identical across versions.

Common POM fragment:

~~~xml
<plugin>
  <groupId>org.codehaus.mojo</groupId>
  <artifactId>flatten-maven-plugin</artifactId>
  <version>1.8.0</version>
  <configuration>
    <flattenMode>defaults</flattenMode>
    <updatePomFile>true</updatePomFile>
  </configuration>
  <executions>
    <execution>
      <id>flatten</id>
      <phase>process-resources</phase>
      <goals><goal>flatten</goal></goals>
    </execution>
    <execution>
      <id>flatten-clean</id>
      <phase>clean</phase>
      <goals><goal>clean</goal></goals>
    </execution>
  </executions>
</plugin>
~~~

Why:

- `process-resources` runs **before install/deploy** in the default lifecycle, ensuring the flattened POM is ready when Maven publishes.
- `updatePomFile=true` switches `MavenProject` to use the generated file for publishing. For `packaging=jar`, this is often the default, yet declaring it explicitly helps auditing.
- `flatten:clean` deletes `.flattened-pom.xml` in basedir. Standard Clean Plugin mainly cleans `target`.
- `.flattened-pom.xml` defaults to sitting next to source `pom.xml`; this can be changed via `flattenedPomFilename`/`outputDirectory`, provided clean and CI stay aligned.

`mvn flatten:flatten` only generates the POM; it does not automatically install or deploy. For consumers to resolve via a Maven repository, run `mvn install` or `mvn deploy` in a properly configured build.

### 4.1. Source POM Is Not Overwritten on Disk

Example source tree:

~~~text
greeting-lib/
├── pom.xml                 (source of truth, preserved)
├── .flattened-pom.xml      (generated)
├── src/
└── target/
    └── greeting-lib-1.4.2.jar
~~~

`updatePomFile` is not equivalent to `mvn versions:set`. You can add `.flattened-pom.xml` to `.gitignore` since it is a generated file:

~~~gitignore
.flattened-pom.xml
~~~

If an organization intentionally version-controls the generated POM, enforce a reconciliation policy; never commit both files and let them drift after a version bump.

## 5. `flattenMode`: Which Elements Are Kept vs. Dropped?

| `flattenMode` | Meaning per MojoHaus 1.8.0 | When to Consider |
| --- | --- | --- |
| `defaults` | Strips most optional elements, retains repositories per mode definition | Simple consumer POM, commonly for internal builds |
| `clean` | Strips all optional elements controlled by the mode | Ultra-minimal; easily loses release metadata |
| `oss` | Retains optional elements useful for OSS, excluding repositories and pluginRepositories | Public libraries requiring project metadata |
| `ossrh` | Retains optional elements typically required by OSS repository hosting | When repositories require licenses, SCM, developers |
| `bom` | Like `ossrh`, but preserves `dependencyManagement` and properties | `packaging=pom` BOMs imported downstream |
| `fatjar` | Strips optional elements and dependencies | Only if the artifact is truly self-contained and consumers need no dependencies |
| `resolveCiFriendliesOnly` | Resolves only `revision`/`sha1`/`changelist`, preserves everything else | Need CI-friendly placeholders resolved without flattening other structure |

### 5.1. `defaults` and Public Publishing

With `defaults`, the POM may lack `licenses`, `scm`, `developers`, or `description`. Many public repositories require these fields. A green producer build does not prove metadata satisfies release policy. Consider `oss` or `ossrh`, then inspect the **published POM** and repository policy.

### 5.2. `resolveCiFriendliesOnly`

~~~xml
<configuration>
  <flattenMode>resolveCiFriendliesOnly</flattenMode>
  <updatePomFile>true</updatePomFile>
</configuration>
~~~

This mode primarily substitutes `${revision}`/`${sha1}`/`${changelist}` in applicable slots while preserving other POM elements, including parent/build/`dependencyManagement`. It does **not** strip references to an internal build parent. Use it when you need concrete versions while preserving build/parent inheritance contracts.

### 5.3. `fatjar` Is Not Meant for Ordinary Libraries

If a library JAR calls an external library yet `flattenMode=fatjar` causes the consumer POM to **omit the dependency**, downstream builds may compile or fail at runtime. Choose it only when the binary genuinely shades or self-manages its dependencies and you have tested behavior outside the reactor. Never use this mode just to “shrink POM size” without understanding the graph.

## 6. `flattenDependencyMode` Differs from `flattenMode`

`flattenMode` governs **which POM elements remain**. `flattenDependencyMode` governs **how deeply dependencies are flattened**.

| Mode | Meaning |
| --- | --- |
| `direct` | Processes only direct dependencies; does not promote inherited dependencies from parent to direct |
| `inherited` | Processes direct + inherited dependencies; default per 1.8.0 docs |
| `all` | Beyond direct/inherited, promotes transitive dependencies into direct dependencies with resolved versions |

Example:

~~~xml
<configuration>
  <flattenMode>defaults</flattenMode>
  <flattenDependencyMode>inherited</flattenDependencyMode>
</configuration>
~~~

`all` can help when a library relies on complex `dependencyManagement`, yet it alters how the graph is presented to consumers. Do not use `all` by default unless you understand `optional`, scopes, exclusions, and dependency mediation. A `provided` or `test` dependency behaves very differently from `compile`.

**Distinction:** `dependencyManagement` only manages versions/constraints; it **does not create dependencies** in the graph. A flattened POM should expose only actual dependencies, not copy every managed entry as a direct dependency needlessly.

## 7. Complete Lab: Publish a Java 17 Library Locally, Run an Independent Consumer

Goal: Producer uses version `${revision}`, POM flattens to `1.4.2` with resolved dependency versions. A **separate consumer project** declares only `dev.example:greeting-lib:1.4.2` and runs without directly declaring Commons Lang.

### 7.1. Prerequisites and Structure

Requires JDK 17+, Maven 3.9.x, Maven Central/mirror for downloading dependencies/plugins. No database, Docker, web server, or credentials needed.

~~~text
flatten-consumer-lab/
├── greeting-lib/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/example/greeting/Greeting.java
│       └── test/java/dev/example/greeting/GreetingTest.java
└── consumer-app/
    ├── pom.xml
    └── src/main/java/dev/consumer/ConsumerMain.java
~~~

**Do not** declare `consumer-app` as a reactor module of the producer in this lab; they must communicate via the **local Maven repository** after `mvn install` to genuinely test the POM consumers receive.

### 7.2. Complete `greeting-lib/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>greeting-lib</artifactId>
    <version>${revision}</version>
    <packaging>jar</packaging>

    <properties>
        <revision>1.4.2</revision>
        <commons.version>3.17.0</commons.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.version}</version>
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
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>flatten-maven-plugin</artifactId>
                <version>1.8.0</version>
                <configuration>
                    <flattenMode>defaults</flattenMode>
                    <flattenDependencyMode>inherited</flattenDependencyMode>
                    <updatePomFile>true</updatePomFile>
                </configuration>
                <executions>
                    <execution>
                        <id>flatten</id>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Analysis:** `revision=1.4.2` sets the artifact version; `commons.version` sets the dependency version; JUnit `scope=test` is not propagated to consumer runtime; Flatten Plugin runs at `process-resources` and supplies its output to install. `defaults` fits this internal demo; for public releases, evaluate `oss`/`ossrh` and metadata.

### 7.3. `Greeting.java`

`greeting-lib/src/main/java/dev/example/greeting/Greeting.java`:

~~~java
package dev.example.greeting;

import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        String safe = StringUtils.isBlank(name)
                ? "world"
                : StringUtils.capitalize(name.trim());
        return "Hello, " + safe + "!";
    }
}
~~~

`StringUtils` comes from Commons Lang, **not the JDK**. `Greeting.hello(" maven ")` returns `Hello, Maven!`.

### 7.4. `GreetingTest.java`

`greeting-lib/src/test/java/dev/example/greeting/GreetingTest.java`:

~~~java
package dev.example.greeting;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {

    @Test
    void formatsNames() {
        assertEquals("Hello, Maven!", Greeting.hello(" maven "));
        assertEquals("Hello, world!", Greeting.hello(null));
    }
}
~~~

One test method with two assertions. It verifies library logic, **not the downstream consumer POM**.

### 7.5. Producer: Clean Install

Inside `greeting-lib`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean install
~~~

Expected Maven log indicators upon completion:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Generated files:

~~~text
greeting-lib/
├── pom.xml
├── .flattened-pom.xml
└── target/greeting-lib-1.4.2.jar
~~~

`.flattened-pom.xml` sits in **project basedir** by default, not under `target`. Inspect the generated POM:

~~~bash
cat .flattened-pom.xml
~~~

In Windows PowerShell:

~~~powershell
Get-Content .flattened-pom.xml
~~~

Look for:
- `groupId=dev.example`, `artifactId=greeting-lib`, `version=1.4.2`.
- Commons Lang dependency has version `3.17.0`, no longer `${commons.version}`.
- If JUnit test dependency appears, scope must remain `test`, not compile/runtime.
- Unneeded build plugins may have been stripped per `defaults`.

Do not expect the XML to match a template string byte-for-byte; modes/plugin versions may vary formatting or retained metadata.

### 7.6. Inspect the Real Installed POM

With the default local repository:

~~~text
~/.m2/repository/dev/example/greeting-lib/1.4.2/
├── greeting-lib-1.4.2.jar
└── greeting-lib-1.4.2.pom
~~~

Linux/macOS:

~~~bash
cat "$HOME/.m2/repository/dev/example/greeting-lib/1.4.2/greeting-lib-1.4.2.pom"
~~~

PowerShell:

~~~powershell
Get-Content "$HOME\.m2\repository\dev\example\greeting-lib\1.4.2\greeting-lib-1.4.2.pom"
~~~

The path changes if `settings.xml` sets a custom `localRepository`. Query Maven via Help Plugin:

~~~bash
mvn -q -DforceStdout help:evaluate -Dexpression=settings.localRepository
~~~

**The installed POM is key evidence**: if `.flattened-pom.xml` looks right yet the repository POM still has `${revision}` or a build-only parent, check `updatePomFile`, phase bindings, and `packaging` before claiming publication succeeded.

### 7.7. Complete Consumer `pom.xml`

`consumer-app/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>consumer-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>greeting-lib</artifactId>
            <version>1.4.2</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The consumer **does not declare `commons-lang3` directly**. If `greeting-lib`'s installed POM properly declares the compile dependency, Maven resolves Commons Lang **transitively**.

### 7.8. `ConsumerMain.java`

`consumer-app/src/main/java/dev/consumer/ConsumerMain.java`:

~~~java
package dev.consumer;

import dev.example.greeting.Greeting;

public final class ConsumerMain {
    private ConsumerMain() {
    }

    public static void main(String[] args) {
        System.out.println("CONSUMER OK: "
                + Greeting.hello(" maven "));
    }
}
~~~

The main class does not import Commons Lang, yet producer code invokes `StringUtils` at runtime. This makes the library's transitive dependency metadata testable.

### 7.9. Build and Run the Independent Consumer

Inside **`consumer-app`**, not `greeting-lib`:

~~~bash
mvn -B -ntp compile
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.6.4:java -Dexec.mainClass=dev.consumer.ConsumerMain
~~~

Exec Maven Plugin runs the class with the consumer's Maven dependency classpath. Maven may print INFO lines; **the application's exact stdout line** is expected to be:

~~~text
CONSUMER OK: Hello, Maven!
~~~

If the consumer runs, we prove `dev.example:greeting-lib:1.4.2` and its Commons Lang dependency work **via the installed POM**, without needing producer sources in the same reactor.

### 7.10. Inspect the Consumer's Dependency Graph

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Expected structure:

~~~text
dev.consumer:consumer-app:jar:1.0.0
\- dev.example:greeting-lib:jar:1.4.2:compile
   \- org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

This illustrates the core lines; real Maven logs may include INFO prefixes. Producer's test-scoped JUnit Jupiter must not appear as a runtime transitive dependency of the consumer.

### 7.11. Optional Execution via `java` Launcher

After `mvn compile` in the consumer, copy runtime dependencies:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/lib
~~~

POSIX:

~~~bash
java -cp 'target/classes:target/lib/*' dev.consumer.ConsumerMain
~~~

Windows PowerShell:

~~~powershell
java -cp "target\classes;target\lib\*" dev.consumer.ConsumerMain
~~~

Both should print:

~~~text
CONSUMER OK: Hello, Maven!
~~~

Classpath separator is `:` on Linux/macOS and `;` on Windows. `lib/*` is a Java launcher wildcard matching JARs directly inside that folder, not searching subdirectories recursively.

### 7.12. Changing Version via CLI

At producer:

~~~bash
mvn -B -ntp clean install -Drevision=1.4.3-SNAPSHOT
~~~

The new artifact GAV becomes `dev.example:greeting-lib:1.4.3-SNAPSHOT`. The consumer POM declaring `1.4.2` **does not auto-upgrade**; to adopt the newer version, update the consumer's dependency version and rebuild. Flatten Plugin is not Maven Versions Plugin and does not perform release management.

## 8. `packaging=pom` Cases: BOMs and Published Parents

### 8.1. A BOM Is an Artifact Managing Dependency Versions

A BOM usually has `<packaging>pom</packaging>` and `dependencyManagement`:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>platform-bom</artifactId>
  <version>2.0.0</version>
  <packaging>pom</packaging>

  <properties>
    <commons.version>3.17.0</commons.version>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons.version}</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
~~~

This is a **BOM-describing fragment**, not a runnable project with release configuration. If you flatten a BOM using a mode that strips `dependencyManagement`, consumers importing the BOM receive zero managed versions.

Recommended configuration:

~~~xml
<configuration>
  <flattenMode>bom</flattenMode>
  <updatePomFile>true</updatePomFile>
</configuration>
~~~

`bom` preserves `dependencyManagement` and `properties` per documentation. Because it may retain entries as declared, **never assume every imported BOM, inherited parent property, or other placeholder resolved completely**. Inspect the published BOM and test a real importing consumer:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>2.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Then have the consumer declare Commons Lang without a version in `dependencies`, and run `dependency:tree` to verify `3.17.0` is managed properly.

### 8.2. `updatePomFile` Has Different Defaults for `pom` Packaging

Per MojoHaus docs, default `updatePomFile` usually **only swaps the POM reference when packaging is not `pom`**. With `packaging=pom`, explicitly enable `updatePomFile=true` if you want to publish the generated POM, with `flattenMode=bom` defaulting to true as an exception.

This means **`.flattened-pom.xml` existing on disk does not prove the repository `.pom` is that file**. For BOMs/parents/aggregators, inspect the installed/deployed POM.

### 8.3. Published Parent POMs May Need Build Configuration Kept

If `platform-parent` is a POM inherited by other projects, it may hold `properties`, `pluginManagement`, `build/plugins`, and `dependencyManagement`. Flattening with `defaults` or `clean` strips these and breaks downstream child builds.

Distinguish:

- **Internal build-only parent**: may exist solely in producer source/repo; flatten ordinary libraries to strip the parent reference.
- **True published parent**: downstream children must continue inheriting build config; consider `resolveCiFriendliesOnly`, skipping flatten, or specialized retention settings.
- **BOM**: consumers import it for `dependencyManagement`; use `bom` and test downstream imports.
- **Aggregator**: only holds `modules` coordinating the reactor; not necessarily published for consumers.

Never conclude from a passing `mvn install` on a `pom`-packaged artifact that downstream child contracts remain intact.

## 9. Multi-Module Builds, Inherited Dependencies, and Profiles

A project may look like:

~~~text
workspace/
├── pom.xml
├── api/pom.xml
└── impl/pom.xml
~~~

Root `packaging=pom` has `version=${revision}`. Children `api`/`impl` are JARs sharing the version. Risks:

1. **A passing reactor build does not prove published consumer POMs are valid.** The reactor resolves modules from the source tree, which remote consumers lack.
2. `impl` may depend on `api`; installed `impl.pom` must specify a resolved, repository-valid version of `api`.
3. Each module typically generates `.flattened-pom.xml` in its **module basedir**; never share one file across multiple GAVs.
4. Root `packaging=pom` requires a separate decision: BOM, published parent, or build-only aggregator.
5. Never confuse `<modules>` with `<parent>`; aggregation does not imply dependencies or inheritance.
6. `pluginManagement` supplies configuration defaults, yet you must confirm plugin executions apply to modules being published.
7. For CI-friendly versions, the Maven guide instructs using `${project.version}` for inter-module dependencies where appropriate rather than placing `${revision}` everywhere arbitrarily.

### 9.1. Profiles Can Alter the Consumer Graph

Producers may define profiles activated by JDK, OS, file, property, `-P`, Maven settings, or environment. Flatten Plugin has specific profile activation rules and `embedBuildProfileDependencies`. There is no rule saying “flatten always removes all profiles”.

- Profiles active during the producer build can alter effective dependencies.
- OS/JDK-driven profiles may be preserved for downstream selection by environment.
- Property/file-activated dependencies can be embedded depending on plugin options.
- If CI and laptops activate different profiles, generated POMs may differ.

Never publish an artifact whose dependency graph accidentally depends on an unstable profile. Inspect the generated POM and run consumer tests in target environments.

## 10. Install, Deploy, Signing, and Release Metadata

`flatten:flatten` only builds the POM. `mvn install` installs artifact + POM into the local repository; `mvn deploy` publishes to a remote repository if `distributionManagement`, repository IDs/credentials, and permissions are valid.

~~~bash
mvn -B -ntp clean install
mvn -B -ntp clean deploy
~~~

**Never run deploy without configured targets and proper permissions.** When publishing to Nexus/Artifactory/Maven Central, verify license/SCM/developers metadata, source/javadoc artifacts, checksums/signatures, SBOMs, and vulnerability scanning per repository policy. `flattenMode=defaults` may drop optional fields required by public repositories; choose `oss`/`ossrh` or a verified configuration instead.

If artifacts are signed, ensure the signed POM **is the exact POM being deployed**. Never sign the original POM and then deploy a different generated POM without verifying plugin/goal ordering.

A release version like `1.4.2` should be immutable per repository policy. Flatten does not change versions after packaging. Never republish the same GAV with different bytecode expecting consumer caches to reflect it consistently.

## 11. Maven 4 and Built-In Consumer POMs

MojoHaus Flatten Maven Plugin is standard in **Maven 3.x**. **Maven 4** introduces a native build-POM vs. consumer-POM separation and built-in flattening options; semantics and defaults may differ and evolve across releases. Therefore:

- Read the docs for your exact Maven 4 version rather than blindly copying MojoHaus `flattenMode` settings.
- Check whether native flattening is active; default consumer POMs may retain different build/inheritance sections.
- Do not combine MojoHaus Flatten Plugin with the native mechanism without inspecting the actual output artifact POM.
- Test consumers from a repository using published GAVs, not solely inside the source reactor.

The goal is an **accurate repository POM**, not simply having a plugin named “flatten” run.

## 12. Common Errors and How to Investigate

### 12.1. Consumer Reports Unresolved `${revision}`

Compare source vs. published POM, check whether `flatten:flatten` ran before install/deploy, check `updatePomFile`, and confirm `revision` was supplied via properties/CLI. Source POM keeping `${revision}` is **not necessarily a bug**; the bug is an unconsumable repository POM.

### 12.2. `.flattened-pom.xml` Exists, Yet Installed POM Is Still the Original

Likely causes: `updatePomFile=false`, `pom` packaging defaulting to not updating, plugin running too late, or building under a different profile/module. Never hand-edit source `pom.xml` to mask it; fix the plugin/lifecycle, rebuild, and inspect the repository POM.

### 12.3. Non-Resolvable Parent POM

Source or published POM still points to an unpublished parent. `resolveCiFriendliesOnly` preserves parent references; ordinary libraries may need a mode that strips the parent and resolves inherited values. If a published parent is genuinely part of the consumer's build contract, publish the parent so it is resolvable.

### 12.4. Consumer Missing a Dependency or Version

`flattenMode=fatjar` can strip dependencies; `flattenDependencyMode`, `optional`, `exclusions`, imported BOMs, scopes, and `dependencyManagement` also affect output. Diff source/flattened/installed POMs and consumer `dependency:tree`. Do not use `all` as a blanket cure-all.

### 12.5. BOM Imports Yet Manages No Versions

The chosen mode may have stripped `dependencyManagement` or needed `properties`. Use `bom`, test a consumer importing the BOM, and inspect actual downstream versions.

### 12.6. Published Parent Lost Compiler/`pluginManagement` Settings

Minimal `defaults` is unsuitable when children must inherit build configuration. Preserve the POM contract or choose a non-flattening strategy.

### 12.7. Public Repository Rejects Missing Metadata

The mode stripped licenses/SCM/developers or required signatures/source JARs are missing. Use `oss`/`ossrh` and verify release policy; a passing producer Maven build is insufficient.

### 12.8. `mvn clean` Does Not Delete `.flattened-pom.xml`

`maven-clean-plugin` primarily deletes `target`; the generated POM lives in project basedir. Bind `flatten:clean` to the `clean` lifecycle and keep filename/outputDirectory synchronized.

### 12.9. Consumer Runs in IDE Yet Fails to Resolve in CI

The IDE may use cached artifacts or different Maven reactor/import settings. Check local/remote repositories, actual POMs, versions, settings/mirrors, permissions, and clean consumer builds. Never guess the exact plugin version is the culprit without logs.

### 12.10. Built with a New Version, Yet Consumer Fetches the Old One

`mvn -Drevision=...` changes the producer version; the consumer's dependency version must be updated to match. Maven caches/snapshot metadata and repository policies also apply. Flatten does not automatically bump consumer dependencies.

### 12.11. Public POM Exposes Private Repository URLs

By specification, `defaults` retains repositories; consumers may see private URLs or try to access them. For public artifacts, consider `oss` to strip repositories/pluginRepositories, and ensure dependencies are published where consumers have read access.

### 12.12. Effective POM Looks Good, Yet Published POM Fails

`help:effective-pom` reflects the build model, **not the installed POM**. Always inspect `.flattened-pom.xml` and `artifact-version.pom` in the repository, then run a consumer build.

## 13. 8-Step Release Verification Workflow

1. Confirm Maven/JDK/plugin versions and define the artifact version.
2. Run `mvn clean verify` with the exact profiles/CI properties used for release.
3. Inspect `.flattened-pom.xml` after flatten: GAV, packaging, dependencies, scopes, optional/exclusions.
4. Confirm no unresolved CI placeholders remain in fields consumers need.
5. Run `mvn install` or `mvn deploy` with the full lifecycle, not just `package`.
6. Read the **installed/deployed POM**, not only source POM or effective POM.
7. Create a consumer **outside the reactor**, depending solely by GAV; run `dependency:tree` and a runtime use case.
8. For public releases, verify licenses/SCM/developers, signatures, artifact integrity, and repository policies.

In multi-module builds, repeat steps 3–7 for every module actually published.

## 14. Exercises and Answers

**A.** `pom.xml` uses `${revision}` and the producer build PASSES. Must the repository POM resolve the version? — **Yes**: consumers must receive valid GAVs; inspect the published POM.

**B.** Does `flatten:flatten` upload to Maven Central once it creates the file? — **No**: install/deploy and credentials/policies are separate steps.

**C.** Does `updatePomFile=true` overwrite source `pom.xml` on disk? — **Not under the primary mechanism**: it switches `MavenProject`'s file reference so install/deploy use the generated POM.

**D.** Does `packaging=pom` share the same `updatePomFile` default as JAR? — **No**: watch `bom` mode or set true explicitly.

**E.** Is a BOM stripped of `dependencyManagement` still a useful BOM? — **Not as intended**: imports lose managed versions; consider `flattenMode=bom`.

**F.** Should a parent POM for downstream children unconditionally flatten with `defaults`? — **No**: it easily strips `pluginManagement`/properties/build config needed by children.

**G.** Is `resolveCiFriendliesOnly` the same as `defaults`? — **No**: it focuses on resolving CI-friendly placeholders while retaining other POM structure.

**H.** A library JAR needs Commons Lang, yet its flattened POM omits that dependency; what happens to consumers? — **Possible runtime failure**: preserve dependency metadata and test consumers.

**I.** Do `flattenMode` and `flattenDependencyMode` do the same thing? — **No**: one selects POM elements; the other controls dependency flattening depth.

**J.** Does `mvn clean package` place the artifact into the local repo for consumers? — **No**: `install` or remote `deploy` is required.

**K.** Does a passing multi-module reactor build prove remote POMs will resolve? — **Not yet**: test the artifact from a repository with an independent consumer.

**L.** Is Maven 4's native consumer POM always identical to MojoHaus plugin output? — **No**: behaviors/versions differ and must be verified.

## 15. Final Checklist

- [ ] Distinguish source POM, effective POM, and published consumer POM.
- [ ] Producer GAV resolves to the right version.
- [ ] No unresolved `revision`/`sha1`/`changelist` in published POM.
- [ ] Flatten Plugin bound prior to install/deploy.
- [ ] `updatePomFile` configured appropriately for packaging type.
- [ ] Generated POM is not accidentally committed; flatten clean is configured.
- [ ] Mode matches ordinary library, public release, BOM, or parent.
- [ ] Direct/inherited/transitive dependencies handled accurately.
- [ ] Scopes, optional flags, exclusions, and version management are accurate.
- [ ] If build parent is stripped, consumers hold no unresolvable parent references.
- [ ] If publishing a parent, child-managed properties/plugins remain intact.
- [ ] If publishing a BOM, `dependencyManagement` and properties are importable.
- [ ] Profiles and CI properties do not alter the generated POM unexpectedly.
- [ ] Inspected installed/deployed `artifact-version.pom`.
- [ ] Consumer project outside the reactor builds and runs via repository GAV.
- [ ] For public releases, licenses/SCM/developers/signatures meet policy.
- [ ] Maven 4 evaluated separately against native consumer POMs.

## 16. Official Documentation

1. [MojoHaus Flatten Maven Plugin — Introduction](https://www.mojohaus.org/flatten-maven-plugin/): role of consumer POMs.
2. [Flatten Maven Plugin — Usage](https://www.mojohaus.org/flatten-maven-plugin/usage.html): binding `process-resources`/`clean` and `updatePomFile`.
3. [Flatten Plugin 1.8.0 — flatten:flatten](https://www.mojohaus.org/flatten-maven-plugin/flatten-mojo.html): `flattenMode`, `flattenDependencyMode`, `updatePomFile`, profile handling.
4. [Flatten Plugin — flatten:clean](https://www.mojohaus.org/flatten-maven-plugin/clean-mojo.html): deleting generated POMs.
5. [Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html): `revision`, `sha1`, `changelist`, and install/deploy.
6. [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependencies, scopes, BOMs, optional, exclusions.
7. [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `process-resources`, `install`, `deploy`.
8. [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): producer effective POM.
9. [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): consumer dependency graph.
10. [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html): consumer runtime test.
11. [Apache Maven 4 — What's New](https://maven.apache.org/whatsnewinmaven4.html): consumer POMs and built-in flattening.
12. [Flatten Plugin — Multi-module Example](https://www.mojohaus.org/flatten-maven-plugin/examples/example-multiple-versions.html): central versions and modules.
