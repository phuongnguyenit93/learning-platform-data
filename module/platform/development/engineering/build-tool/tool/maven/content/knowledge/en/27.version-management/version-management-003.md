# Maven Versions Plugin and Checking for Available Updates

In a Maven project, the versions of dependencies, build plugins, parent POMs, and version-management properties are often written directly in `pom.xml`. Over time, new releases may appear in the Maven repository. **Detecting available updates** is a different task from **actually upgrading and testing**.

MojoHaus **Versions Maven Plugin** (`org.codehaus.mojo:versions-maven-plugin`) supports both tasks: checking for newer available versions (*display/report goals*) and editing versions in the POM (*update/set/use goals*). The focus of this lesson is **checking safely, interpreting results accurately, and deciding whether to upgrade**.

Practical questions:
- Which version of `commons-lang3` is in use, and what newer versions exist in the repository?
- Since `junit.version` is declared via a Maven property, which report should you inspect?
- Do the Maven Compiler/Surefire/Checkstyle plugins in use have newer releases compatible with the current Maven/JDK?
- How should parent POMs, imported BOMs, and reactor modules be reviewed?
- Why is “the latest version” not necessarily stable or compatible?
- How do you filter out pre-releases, restrict major updates, save CI reports, and upgrade incrementally without losing rollback capability?

**Fundamental rule:** the `display-*` goals below **do not modify the source `pom.xml`**. They may read/download metadata, update the local Maven cache, or write a **report file** if you specify `outputFile`, but they do not automatically change versions in the POM. By contrast, `versions:update-properties`, `versions:use-latest-releases`, `versions:set-property`, `versions:set`, and several other goals **can modify the POM**.

This hands-on lab uses **Java 17**, **Maven 3.9+**, and **Versions Maven Plugin 2.22.0** pinned so examples are reproducible. According to the official compatibility table, Versions Plugin **2.22.0** requires at least **Maven 3.6.3 and JDK 8**, so JDK 17/Maven 3.9 satisfies the requirement. **2.22.0 is a published illustrative version, not a claim about today's latest release.** Which versions are reported as “available to upgrade” always depends on time, repositories, mirrors, and filter policies.

## 1. Which Versions Appear in a POM?

A project can manage many kinds of versions, not just a single `<version>` number.

| Location | Example | Meaning | Appropriate Inspection Goal |
| --- | --- | --- | --- |
| `<dependencies>` | `commons-lang3:3.12.0` | Library used by the project | `display-dependency-updates` |
| `<dependencyManagement>` | `junit-bom:5.10.2` | Version managed by BOM/parent | `display-dependency-updates` and model inspection |
| `<properties>` | `<junit.version>5.10.2</junit.version>` | Value referenced via `${junit.version}` | `display-property-updates` |
| `<build><plugins>` | `maven-surefire-plugin:3.6.1` | Plugin used for the build | `display-plugin-updates` |
| `<build><pluginManagement>` | Compiler/Surefire version | Plugin version management | `display-plugin-updates` / effective POM inspection |
| `<parent>` | Corporate parent `1.4.0` | Project inherits configuration model | `display-parent-updates` |
| `<build><extensions>` | Custom build extension | Extends Maven build behavior | `display-extension-updates` |
| Root project `<version>` | `1.0.0` | Version of **the project itself** | Not the same as a dependency update; use `versions:set` when intentionally changing |

**Important distinction:** Versions Plugin finds **candidate versions** for artifacts declared in the Maven model. It is **not** a vulnerability scanner, does not perform source API migration checks, does not prove binary compatibility, does not validate Docker images/npm dependencies, and does not replace tools like SBOM/SCA or unit/integration tests.

### 1.1. Exact Plugin groupId

Versions Maven Plugin has coordinates:

```text
groupId:    org.codehaus.mojo
artifactId: versions-maven-plugin
version:    2.22.0 (version used in this lab)
```

Unlike standard plugins under `org.apache.maven.plugins`, this plugin belongs to **MojoHaus**. You can shorten commands to `mvn versions:display-dependency-updates` when prefix resolution is configured/recognized, or invoke the **fully qualified goal** to pin the exact artifact and version:

```bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates
```

In this lab, `versions-maven-plugin` is explicitly declared in `<build><plugins>` at version 2.22.0, so both short and full forms have unambiguous meaning.

### 1.2. “Available” Does Not Mean “Should Adopt Immediately”

“A newer version exists in metadata” only means the plugin found a candidate version from accessible Maven repositories under the active filtering rules. It **does not assert** that:
- The candidate version supports Java 17 or Maven 3.9.
- The API remains compatible with project source.
- License/security/behavior satisfy product requirements.
- All transitive dependencies are compatible.
- The artifact has been synced to the internal mirror.
- The project has tests verifying the upgrade is safe.

Read the output as a **list of items to evaluate**, not a command to “upgrade everything to latest”.

## 2. Four Core Read-Only Inspection Commands

### 2.1. Check Project Dependencies

```bash
mvn -B -ntp versions:display-dependency-updates
```

This goal displays dependencies with newer versions per the Maven model, including dependency management and plugin dependency declarations depending on configuration/version. When a project uses a BOM or parent, check the **source managing the version** before choosing where to edit.

Pinned version form:

```bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates
```

### 2.2. Check Maven Build Plugins

```bash
mvn -B -ntp versions:display-plugin-updates
```

This goal checks Maven plugins used/managed by the project, while also considering Maven version prerequisites according to plugin capabilities. Do not equate plugins with project dependencies: Maven plugins run in the **build/plugin realm**, which has different Maven/JDK requirements from library runtimes.

You can check plugins without an explicit version in the POM that are managed by a parent/super POM using the goal parameter:

```bash
mvn -B -ntp versions:display-plugin-updates -DprocessUnboundPlugins=true
```

Do not assume every listed plugin should immediately be pinned into the POM; check whether it actually participates in the lifecycle, is build-compatible, and needs upgrading.

### 2.3. Check Versions Declared via Properties

```bash
mvn -B -ntp versions:display-property-updates
```

Source POM example:

```xml
<properties>
    <commons.lang3.version>3.12.0</commons.lang3.version>
    <junit.jupiter.version>5.10.2</junit.jupiter.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons.lang3.version}</version>
    </dependency>
</dependencies>
```

This is just a **POM snippet**, not a complete project. `display-property-updates` looks for properties linked to dependency/plugin versions. It does not report updates for “every property”; for example, `project.build.sourceEncoding=UTF-8` is not a version and has no version updates to suggest.

For a property shared across multiple artifacts, evaluate **updating the entire group together** (e.g., artifacts from the same BOM or framework family), rather than blindly bumping individual dependencies independently.

### 2.4. Check Parent POM

```bash
mvn -B -ntp versions:display-parent-updates
```

This goal is useful when a child has:

```xml
<parent>
    <groupId>dev.company.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.4.0</version>
</parent>
```

This is an **illustrative snippet**, not an existing parent in the lab. A parent update can alter dependencyManagement, pluginManagement, repositories, enforcer rules, and quality gates across **all child projects**, so the reactor must be tested before adopting it.

The lab below is a project **with no explicitly declared parent**, so `display-parent-updates` has no meaningful parent update to report. Use it on real projects that have `<parent>` when needed.

### 2.5. Extension: Build Extensions

```bash
mvn -B -ntp versions:display-extension-updates
```

When a POM has `<build><extensions>` or uses applicable core/build extensions, this goal detects newer versions. Extensions can participate very early in Maven bootstrap/model formation; always check Maven version compatibility, plugin APIs, and bootstrap behavior after updating.

## 3. Preparing the Java 17 Lab: Source Tree

The lab builds a Java application using **Apache Commons Lang 3.12.0** and **JUnit Jupiter 5.10.2**. These versions are chosen as starting points to observe updates; **there is no claim** that they are the latest or lowest-risk versions. JUnit is declared via a property to demonstrate `display-property-updates`.

```text
versions-audit-lab/
├── pom.xml
└── src/
    ├── main/java/dev/training/versions/
    │   ├── TextBanner.java
    │   └── Main.java
    └── test/java/dev/training/versions/
        └── TextBannerTest.java
```

Requirements:
- JDK 17+ with `java` and `javac`.
- Maven 3.9+.
- Ability to download plugins/dependencies from Maven Central or an authorized mirror.
- Permission to read the project and write to `target`/local Maven cache.
- On CI, Maven repository/proxy and credentials must be validly configured; this lesson requires no real credentials.

Linux/macOS:

```bash
mkdir -p versions-audit-lab/src/main/java/dev/training/versions
mkdir -p versions-audit-lab/src/test/java/dev/training/versions
cd versions-audit-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "versions-audit-lab/src/main/java/dev/training/versions" | Out-Null
New-Item -ItemType Directory -Force -Path "versions-audit-lab/src/test/java/dev/training/versions" | Out-Null
Set-Location versions-audit-lab
```

Maven/Java commands in the sections below assume you are **inside the `versions-audit-lab` directory**.

## 4. Complete POM with Versions Maven Plugin

File **`pom.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.versions</groupId>
    <artifactId>versions-audit-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <commons.lang3.version>3.12.0</commons.lang3.version>
        <junit.jupiter.version>5.10.2</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.lang3.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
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
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>versions-maven-plugin</artifactId>
                <version>2.22.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Analysis:
- `<packaging>jar</packaging>`: standard Java application with compiler, test, and JAR lifecycles.
- `maven.compiler.release=17`: uses Java 17 API/bytecode target.
- The two properties `commons.lang3.version` and `junit.jupiter.version` **are actively used to specify library versions**, so Versions Plugin can associate them with artifacts.
- `junit-jupiter` is `scope=test`, not needed for Java main runtime.
- Compiler/Surefire/JAR/Dependency Plugins have pinned versions for a stable baseline.
- Versions Plugin has a declared version **but no update goal bound to the lifecycle**. This is a safe practice: `mvn verify` will not edit the POM automatically, and checking updates is invoked explicitly when needed.

**Do not bind `versions:use-latest-releases` or `versions:update-properties` directly to `validate`/`compile`/`package` just to stay up-to-date.** That would make every build potentially edit the source POM and lose reproducibility.

## 5. Complete Java Source

### 5.1. `TextBanner.java`

File `src/main/java/dev/training/versions/TextBanner.java`:

```java
package dev.training.versions;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class TextBanner {

    private TextBanner() {
    }

    public static String message(String input) {
        if (StringUtils.isBlank(input)) {
            throw new IllegalArgumentException("name must not be blank");
        }

        String cleaned = StringUtils.trim(input)
            .toLowerCase(Locale.ROOT);
        String capitalized = StringUtils.capitalize(cleaned);
        return "Hello, " + capitalized + "!";
    }
}
```

This is a complete Java 17 file. `StringUtils.isBlank` and `StringUtils.capitalize` belong to Commons Lang, while `Locale.ROOT` is a JDK API preventing results from changing with system locale. If `input` is `null` or whitespace-only, the program throws `IllegalArgumentException`.

### 5.2. `Main.java`

File `src/main/java/dev/training/versions/Main.java`:

```java
package dev.training.versions;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(TextBanner.message(" mAVEN "));
    }
}
```

Running on Java 17 with Commons Lang on the classpath, expected stdout is **exactly one line**:

```text
Hello, Maven!
```

There are no Maven logs when running `Main.main` directly via the Java launcher. Maven logs are separate output from `mvn` commands.

### 5.3. `TextBannerTest.java`

File `src/test/java/dev/training/versions/TextBannerTest.java`:

```java
package dev.training.versions;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TextBannerTest {

    @Test
    void normalizesNameWithStableLocale() {
        assertEquals("Hello, Maven!",
            TextBanner.message(" mAVEN "));
    }

    @Test
    void rejectsWhitespaceOnlyInput() {
        assertThrows(IllegalArgumentException.class,
            () -> TextBanner.message("   "));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class,
            () -> TextBanner.message(null));
    }
}
```

These are **3 JUnit Jupiter tests**. `TextBannerTest` matches Surefire's default naming convention. Running `mvn clean verify` with the given POM and properly downloaded dependencies will execute these three test methods.

## 6. Verify the Baseline Build Before Checking Updates

Before any version changes:

```bash
mvn -version
mvn -B -ntp clean verify
```

Observe:
1. `mvn -version` should display the expected Maven/JDK.
2. Maven Compiler Plugin compiles `TextBanner` and `Main`.
3. Surefire runs three JUnit Jupiter tests.
4. Maven JAR Plugin packages `target/versions-audit-lab-1.0.0.jar`.
5. The build reaches `BUILD SUCCESS` if all phases succeed.

A summary line **representative of content**, not the entire Maven stdout:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

If the baseline fails due to a missing repository plugin or failing test, **resolve it first**; do not use a newer version as a blind guess that “upgrading will fix the error”.

### 6.1. Running Java Main with the Right Runtime Classpath

Because `TextBanner` uses Commons Lang, running Java main requires supplying the dependency JAR.

Copy runtime dependencies to an output directory:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies "-DincludeScope=runtime" "-DoutputDirectory=target/dependency"
```

Linux/macOS:

```bash
java -cp "target/classes:target/dependency/*" dev.training.versions.Main
```

Windows PowerShell:

```powershell
java -cp "target\classes;target\dependency\*" dev.training.versions.Main
```

**Exact stdout of the Java application:**

```text
Hello, Maven!
```

On Linux/macOS, use a colon `:` between classpath entries; on Windows, use a semicolon `;`. `target/dependency/*` is a classpath wildcard understood by the Java launcher to find JARs. This highlights the difference between **application runtime dependencies** and Maven build-plugin dependencies: you do not put `versions-maven-plugin` on the application classpath.

### 6.2. Optional Manual javac/java

Once `target/dependency/commons-lang3-3.12.0.jar` is present, you can compile main sources without Compiler Plugin:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -cp "target/dependency/*" -d manual-classes src/main/java/dev/training/versions/TextBanner.java src/main/java/dev/training/versions/Main.java
java -cp "manual-classes:target/dependency/*" dev.training.versions.Main
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path manual-classes | Out-Null
javac --release 17 -cp "target\dependency\*" -d manual-classes "src\main\java\dev\training\versions\TextBanner.java" "src\main\java\dev\training\versions\Main.java"
java -cp "manual-classes;target\dependency\*" dev.training.versions.Main
```

Output remains **`Hello, Maven!`**. This exercise demonstrates that Versions Maven Plugin only helps analyze **artifact versions** in the POM; the Java compiler needs real JARs on the classpath and cannot compile merely from a “newer version available” report.

## 7. Hands-On: Checking Updates for Dependencies

From the `versions-audit-lab` project root:

```bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates
```

The goal may report updates for Commons Lang or JUnit. Do not hardcode “the latest version is X” because the numbers vary by repository and time; if an internal mirror only exposes certain versions, the report may differ from Maven Central.

An **illustrative format example** using historically existing versions, **not actual stdout of a current run**:

```text
The following dependencies have newer versions:
  org.apache.commons:commons-lang3 ....... 3.12.0 -> 3.14.0
  org.junit.jupiter:junit-jupiter ......... 5.10.2 -> 5.11.4
```

A current run may propose **higher versions**, possibly split into direct dependencies and dependencyManagement sections; do not assert exact string equality against this illustrative snippet to decide CI PASS/FAIL.

### 7.1. Why Not Equate Direct Dependency Updates with Transitive Updates?

The POM directly declares `commons-lang3`, while JUnit Jupiter pulls in transitive artifacts such as API/engine/platform. Versions Plugin provides goals to evaluate project dependencies and management, **not a tool to individually update every transitive JAR regardless of framework/BOM-managed versions**.

To view the effective dependency graph:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

A dependency tree helps:
- Inspect `compile`/`test` scopes.
- See whether an artifact comes from a direct or transitive dependency.
- Spot version conflicts/mediation after an upgrade.
- Understand whether an artifact is managed by a BOM/parent.

**Do not confuse them:** `dependency:tree` describes **already resolved** versions, whereas `display-dependency-updates` queries **candidate updates**. Both should be used at different stages.

### 7.2. Before and After Update Comparison

A table suitable for an upgrade pull request:

| Artifact | Previous Version | Candidate | Reason/Source | Test Results |
| --- | --- | --- | --- | --- |
| `commons-lang3` | `3.12.0` | Version checked in report | Bugfix/API compatibility/security review | Not yet run before update |
| `junit-jupiter` | `5.10.2` | Version from property report | Aligns with Surefire/JUnit Platform | Not yet run before update |
| `maven-compiler-plugin` | `3.14.1` | Version from plugin report | Maven/JDK compatibility | Not yet run before update |

“Candidate” does not automatically mean “approved”. This table is an evaluation template, **not a live current report**.

## 8. Hands-On: Checking Plugin Updates

```bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-plugin-updates
```

Review these plugins:
- Maven Compiler Plugin: requires matching Maven + Java target.
- Maven Surefire Plugin: affects test engine, JUnit Platform, and fork behavior.
- Maven JAR Plugin: affects archive content/manifest.
- Maven Dependency Plugin: affects dependency analysis operations.
- Versions Maven Plugin: the plugin itself may have a newer version.

**Not all plugins are independent in compatibility.** For example, a newer plugin release may require Maven 3.9+ or a higher JDK version. `display-plugin-updates` has logic to consider Maven prerequisites, yet the upgrader still must read release notes and verify JDK requirements, API changes, plugin configuration, and tests.

### 8.1. Parent and pluginManagement

In multi-module builds, plugin versions are often managed in the parent:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a **POM snippet**. If a child uses Surefire via lifecycle or declares the plugin, pluginManagement can provide its version/configuration. However, `pluginManagement` **does not automatically activate a new custom plugin** merely by managing its version.

To evaluate properly:
1. Check the parent/pluginManagement where the version is managed.
2. Check the child's effective POM and active plugin executions.
3. Run `display-plugin-updates` on the appropriate module/parent.
4. Bump the version at the place owning the contract.
5. Test the full reactor when the parent changes.

### 8.2. “Newer” Yet JDK-Incompatible

Maven build plugins run on **the JDK that Maven itself is running on**, not just `maven.compiler.release`. If the project targets Java 17 but the Maven process runs on JDK 11, a plugin requiring Java 17 can fail to execute even though the code intends to compile for target 17. Therefore, check `mvn -version` first, not only the `maven.compiler.release` property.

## 9. Hands-On: Checking Property-Linked Updates

In the lab, two properties:

```xml
<commons.lang3.version>3.12.0</commons.lang3.version>
<junit.jupiter.version>5.10.2</junit.jupiter.version>
```

are used by dependency versions. Run:

```bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-property-updates
```

The report may propose candidate versions for those properties. If you do not see a property you expected:
- Is it in `<properties>` of the current project?
- Does a dependency/plugin `<version>` actually reference that property?
- Is the property defined in a parent or another active profile?
- Is the version managed via a BOM/dependencyManagement instead of a local property?
- Are filters or a `ruleSet` ignoring candidate versions?
- Which project module is being targeted to run the goal?

**Tip:** for a property that is not an artifact version, such as `project.build.sourceEncoding=UTF-8`, the plugin will not “find UTF-9” as a version update. This is a helpful distinction between Maven configuration properties and properties used to pin dependency versions.

### 9.1. One Property Shared Across a Library Group

Suppose a system has:

```xml
<properties>
    <junit.version>5.10.2</junit.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-api</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter-engine</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is a **snippet** to teach unified property versions; do not copy it into the lab, which already uses the `junit-jupiter` aggregate artifact. If two dependencies share a single property, updating the property affects **both**; test compatible versions together and check the framework compatibility guide.

A BOM version can also be stored in a property, but updating a BOM changes many artifacts it manages, so you must review the **effective dependency graph** afterward.

## 10. Parent POMs, BOMs, and Versions Not Written Directly on Dependencies

### 10.1. Parent POM Is a Special Artifact

For example, a child has:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
    <relativePath/>
</parent>
```

This is an **illustrative parent-structure snippet**, not required for the lab. A parent upgrade can bring changes to the Java baseline, dependencies, plugin defaults, resources, and test behavior. Do not change a parent simply because a higher version exists; read the corresponding framework migration guide/release notes.

Check:

```bash
mvn -B -ntp versions:display-parent-updates
```

The goal only reports candidates; it does not modify the parent declaration.

### 10.2. Imported BOM Is dependencyManagement, Not Parent

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.10.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an illustrative **snippet**. A BOM is not declared with `<parent>`. It manages versions for dependencies the project uses; **it does not automatically add JUnit to the classpath**. When checking updates:
- Check `display-dependency-updates` and `dependencyManagement`.
- If the BOM version uses a property, check `display-property-updates`.
- Review the list of artifacts receiving new versions after a BOM upgrade.
- Do not override individual transitive dependencies if the BOM already manages them properly, unless there is a verified reason.

### 10.3. Dependency Version Omitted in Child POM

A child may declare:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
</dependency>
```

Maven gets the version from the parent's `dependencyManagement` or an imported BOM. `display-dependency-updates` in supporting plugin versions has a `showVersionless` option to display version-managed dependencies; in 2.22.0, its default is **true** per goal documentation. Check the plugin version, effective POM, and where the version is managed; **do not hastily add an explicit version to the child just to update it**.

### 10.4. Internal Reactor Versions

In a multi-module reactor, internal modules may share a common project version. Do not blindly apply “latest remote” to internal dependencies belonging to the same reactor. That could point to an already-published artifact version, differing from the source version currently being built.

If you need to change the version of **the reactor projects themselves**, look at `versions:set` and `versions:update-child-modules` per policy, rather than using `display-dependency-updates` as a project-version-changing command.

## 11. Filtering Candidate Updates by Policy

Reports easily get noisy if they propose alpha/beta/RC/milestone builds or versions exceeding the level of change the project allows. Versions Plugin has multiple filtering mechanisms; understand the scope of each.

### 11.1. Snapshots and Pre-Releases Are Different

Default parameter:

```text
allowSnapshots = false
```

means **disallowing `-SNAPSHOT` versions** when searching for latest per that parameter's scope. However, `2.0.0-RC1`, `2.0.0-M2`, or `2.0.0-beta1` **do not necessarily carry the `-SNAPSHOT` suffix**, so merely disabling snapshots **does not mean every candidate is a stable GA release**.

Example:

```text
1.5.0          (release)
2.0.0-RC1      (release candidate, not a SNAPSHOT)
2.0.0-M2       (milestone)
2.0.0-SNAPSHOT (snapshot)
```

This illustrates version string styles, **not the version list of any specific artifact**.

### 11.2. Filtering Major Updates

```bash
mvn -B -ntp versions:display-dependency-updates -DallowMajorUpdates=false
```

The goal is to exclude candidates that change the major segment per the plugin's supported comparison. However, **do not assume every Maven version follows strict Semantic Versioning**; artifacts may use calendar versioning, qualifiers, or custom schemes.

To restrict further:

```bash
mvn -B -ntp versions:display-dependency-updates -DallowMinorUpdates=false
```

Per the 2.22.0 goal documentation, `allowMinorUpdates=false` **also implies `allowMajorUpdates=false`**. And **`allowIncrementalUpdates=false` implies both `allowMinorUpdates=false` and `allowMajorUpdates=false`**. Therefore, **do not** pass `-DallowIncrementalUpdates=false` thinking “show only major/minor”: it can leave you with no candidate updates in the major/minor buckets either.

### 11.3. Filtering Pre-Releases via ignoredVersions

A CLI example that works on standard Bash/PowerShell:

```bash
mvn -B -ntp versions:display-dependency-updates "-Dmaven.version.ignore=.*-RC.*,.*-M.*,.*-alpha.*,.*-beta.*"
```

The expressions are **Java regular expressions** used to exclude **candidate version strings** matching the patterns. Regexes can be case-sensitive; this example does not cover every other convention such as `-preview`, `-EA`, or `-cr`. It is a starting point for writing policy, **not an exhaustive list**.

You can also configure it inside the plugin:

```xml
<configuration>
    <ignoredVersions>
        <ignoredVersion>.*-RC.*</ignoredVersion>
        <ignoredVersion>.*-M.*</ignoredVersion>
        <ignoredVersion>.*-alpha.*</ignoredVersion>
        <ignoredVersion>.*-beta.*</ignoredVersion>
    </ignoredVersions>
</configuration>
```

This is a snippet inside `maven-versions-plugin` configuration and must be merged into the lab POM if you want to use it. MojoHaus documentation notes that `maven.version.ignore` supplies `ignoredVersions` from the command line and can **override a configured `ruleSet`** in corresponding versions. Do not accidentally wipe out the team's security/compatibility policy with a casual CLI flag.

### 11.4. `ruleSet` for Structured Rules

```xml
<configuration>
    <ruleSet>
        <ignoreVersions>
            <ignoreVersion type="regex">.*-RC.*</ignoreVersion>
            <ignoreVersion type="regex">.*-M.*</ignoreVersion>
        </ignoreVersions>
    </ruleSet>
</configuration>
```

`ruleSet` supports more complex rules than global regexes; for artifacts with quirky version histories, selective rules per group/artifact/range may be needed. When using `rulesUri` to point to an external ruleset, CI must ensure that location/resource is trusted and available. Never load a ruleset from an untrusted source and let it automatically decide upgrades.

### 11.5. `dependencyIncludes` and `dependencyExcludes`

`display-dependency-updates` has parameters to **select which input artifacts** are reported:

```bash
mvn -B -ntp versions:display-dependency-updates "-DdependencyIncludes=org.apache.commons:commons-lang3"
```

Important distinction:
- `dependencyIncludes`/`dependencyExcludes` select **which used dependencies** to inspect.
- `ignoredVersions`/`ruleSet` filter **which candidate versions can be upgraded to**.
- Do not pass a version string like `2.*-RC.*` to `dependencyExcludes` expecting it to stop the plugin from proposing RCs; use **version rules** for that purpose.

These parameters have specific extended GAV pattern syntax, classpath scopes, classifiers, and management rules. If strict production filtering is required, consult the goal docs for your **exact plugin version** rather than assuming every glob works like a shell wildcard.

## 12. Saving Reports Without Editing pom.xml

A common CI requirement is saving a text artifact for reviewers to inspect.

For example, after a build creates `target`:

```bash
mvn -B -ntp versions:display-dependency-updates "-Dversions.outputFile=target/dependency-updates.txt"
```

This **writes a text report file**, not editing `pom.xml`. The goal also provides `versions.logOutput` to control whether the report prints to the console and `versions.overwriteOutput` to handle existing files in supported versions.

For clean aggregation:
- Record the exact Maven/JDK versions used for the scan.
- Record plugin version 2.22.0 (or whichever version is actually used).
- Record timestamp, branch/commit, and repository mirror/profile.
- Attach the report file as a CI artifact if policy allows.
- Avoid committing temporary reports into project source if they belong only to a single build.
- Protect logs because Maven settings/proxies/URLs/stack traces may contain internal infrastructure details.

**Do not treat a report file with the same filename as fresh if the goal previously failed.** An output file from an earlier run might still exist; use a clean job workspace or check timestamps/exit status per CI policy.

### 12.1. Maven Site Reports

Versions Plugin also provides:
- `dependency-updates-report`.
- `plugin-updates-report`.
- `property-updates-report`.
- Aggregate report goals for multi-module sites in appropriate configurations.

If using Maven Site Plugin, you can configure `<reporting><plugins>` to generate reports. **Distinction:** `display-*` goals print/write text suited for CLI execution; `*-updates-report` goals produce Maven Site reports and are not equivalent to CLI display output.

Illustrative snippet:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>versions-maven-plugin</artifactId>
            <version>2.22.0</version>
            <reportSets>
                <reportSet>
                    <reports>
                        <report>dependency-updates-report</report>
                        <report>plugin-updates-report</report>
                        <report>property-updates-report</report>
                    </reports>
                </reportSet>
            </reportSets>
        </plugin>
    </plugins>
</reporting>
```

This is a **reporting snippet**, not a replacement for `<build><plugins>` in the lab. When running site/reports in CI, verify Maven Site Plugin, skin, rendering dependencies, and output paths before publishing.

## 13. After Evaluation: Controlled Update of a Property

**This section illustrates file-modifying goals. Do not run on an uncommitted production branch or a POM with unsaved edits without preparing a rollback.**

Suppose the team tested and approved Commons Lang **3.14.0** for the lab. Before editing:

```bash
git status --short
git diff -- pom.xml
```

These commands only illustrate observing a Git workspace; do not assume a newly created lab project has been `git init`ed. If not using Git, back up the POM via your source control tool.

Update a property to the **chosen** version:

```bash
mvn -B -ntp versions:set-property "-Dproperty=commons.lang3.version" "-DnewVersion=3.14.0"
```

`versions:set-property` **edits the source POM** and per the docs **does not verify the suitability of `newVersion`**; it applies the value you specify. The first time modifying goals run, they may create backup files like `pom.xml.versionsBackup`, unless backup creation is disabled.

Afterward:

```bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

And re-run Java main with the appropriate runtime dependency copy. Verify:
- Test count and assertions still pass.
- Main stdout is `Hello, Maven!` as before.
- No unexpected version conflicts.
- API/behavior and security/licensing are acceptable.
- Maven plugins/JDK remain compatible.
- Only the intended property in the POM was modified.

**Do not combine a modifying goal with the compilation lifecycle in the same invocation when avoidable.** Use **one command to update**, inspect the diff, then **another Maven invocation** to build/test—especially on Maven 3 and where the effective POM model is constructed when Maven starts the invocation.

### 13.1. `update-properties` vs. `set-property`

```bash
mvn -B -ntp versions:update-properties
```

is a command that **can automatically update multiple properties** based on version candidates/rules. Unlike `display-property-updates`, which only reports, it can edit the POM. When multiple libraries share properties, changes may span more than the single item you intended.

```bash
mvn -B -ntp versions:use-latest-releases
```

is also **a command that can modify dependency versions**. It is not a tool that guarantees API compatibility or avoids all pre-releases per policy, and should not be bound to the default build lifecycle. For projects managing versions via properties, `update-properties`/`set-property` may be the right path compared to trying to change dependency versions directly.

### 13.2. Backup/Revert/Commit in Versions Plugin

Per MojoHaus documentation, modifying goals can normally create `pom.xml.versionsBackup`. The plugin offers:
- `versions:revert`: restores from backups created by the plugin while still valid.
- `versions:commit`: deletes backups, accepting the modified files per the plugin's mechanism.

However, if you are using Git and already have other modifications, **do not rely on revert/commit to handle all kinds of edits**; check the diff first and inspect the exact files changed. Do not set `generateBackupPoms=false` just to avoid backup files if the team lacks a reliable rollback mechanism.

### 13.3. Never Blindly Upgrade “Latest” into Production

A properly controlled workflow:
1. Scan reports.
2. Pick candidates per release notes/compatibility/security policy.
3. Update a small batch.
4. Review the POM diff and dependency tree.
5. Run `mvn clean verify`.
6. Run integration/contract tests if frameworks/platforms changed.
7. Evaluate transitive updates, classpath, licenses, and SBOM.
8. Open a pull request; never alter immutable releases without approval.
9. If it fails, roll back the specific change; never mask test failures with `-DskipTests`.

## 14. Multi-Module Reactor: Where Should Goals Run?

Given the structure:

```text
workspace/
├── pom.xml              (packaging=pom, parent/aggregator)
├── core/
│   └── pom.xml          (jar)
├── service/
│   └── pom.xml          (jar)
└── app/
    └── pom.xml          (jar)
```

Versions may live in:
- Parent `<dependencyManagement>`.
- Shared parent `<properties>`.
- Individual child `<dependencies>`.
- Root `<pluginManagement>`.
- Per-child plugin declarations.
- Imported BOMs or another parent.

**Do not run a blanket update command at the root assuming every version will update as desired.** Know where **the version is owned** and which goals handle properties/management in your specific plugin version.

Example commands:

```bash
mvn -B -ntp -pl :service versions:display-dependency-updates
```

or scan the entire reactor from root:

```bash
mvn -B -ntp versions:display-dependency-updates
```

In a Maven reactor, `-pl` selects which module executes; `-am` adds upstream dependencies if needed. **Versions Plugin display goals mainly read POMs/metadata**, though Maven may still need to resolve parent/plugin/repository settings to build the model and run the plugin.

### 14.1. `excludeReactor` in Update Properties

Property-updating goals have parameters such as `excludeReactor` (per `update-properties` documentation). Updating internal module versions within the same reactor should not happen based on “latest remote” suggestions if modules are being built together at a new unified version. Manage project versions separately with `versions:set`/parent policy.

### 14.2. Parent Versions in a Reactor

If children inherit an internal root version, changing the parent `<version>` or leaving a child `<parent><version>` mismatched can prevent the reactor model from resolving. `versions:update-child-modules` serves the scenario of syncing parent references in designed workflows, yet **it is a modifying goal**, not a tool for discovering available dependency updates.

### 14.3. Why Might Reports Repeat Across Each Module?

When running a Maven goal in a multi-module reactor, the plugin can execute on multiple projects; logs/reports may repeat information about parent-managed versions or modules sharing the same dependency. Do not treat every repeated report line as an independent artifact requiring a separate PR. If a unified dashboard is needed, consider **aggregate Maven Site reports** or project-level graph analysis tools.

## 15. Maven Repositories, Mirrors, Proxies, and Metadata Freshness

Versions Plugin only sees versions Maven can **look up**. In enterprises, Maven Central may sit behind an internal Nexus/Artifactory/mirror; results depend on:
- `settings.xml` mirrors/proxies/servers.
- Repository policies (releases/snapshots).
- Authentication/authorization.
- Metadata cache and metadata updates.
- Active profiles.
- Plugin repositories (especially when checking Maven plugin artifacts).
- Network/DNS/TLS and artifact replication delay.

### 15.1. “No Updates” Does Not Mean Everything Is Latest on the Internet

If an internal mirror allows only approved versions, the plugin may report no higher candidates. That is **the accurate result within the current repository scope**, not proof that no newer release exists on Maven Central.

Similarly, if network failures or missing metadata occur, some candidates may go unseen or the goal may fail. Distinguish a genuinely complete report from one truncated by access errors.

### 15.2. Offline Mode

```bash
mvn -o versions:display-dependency-updates
```

This is an **illustrative command**, not a way to scan for fresh updates. Offline mode `-o` only uses metadata/artifacts already in the local cache. It may fail due to missing plugins/artifacts or show fewer/no new candidates even when online repositories have them. Evaluating new updates requires trustworthy source metadata and proper connectivity.

### 15.3. Network and Credential Security

Never place tokens/passwords on the command line, in `pom.xml`, or in shared `mvn -X` logs. Credentials normally belong in properly configured Maven settings or a CI secret manager. When reporting mirror errors, share only redacted relevant snippets; logs may reveal internal hostnames, repository paths, or environment details.

## 16. Interpreting the Magnitude of Version Changes

Maven version numbers may follow:
- `major.minor.patch`/incremental conventions.
- Maven qualifiers `-RC`, `-M`, `-beta`, `-SNAPSHOT`.
- Year/month/day or custom schemes.
- Vendor-specific suffixes.
- Version range constraints.

For example, seeing `1.8.7` and `2.0.0`, learners often assume a major update. However, **Versions Plugin cannot substitute for a library author's semantic compatibility guarantees** merely by comparing numbers. Java frameworks may introduce breaking changes in a “minor” update or remain compatible across a major bump depending on policy.

### 16.1. Reading Release Notes Before Upgrading

Checklist for each candidate:
1. Did minimum JDK/Maven requirements change?
2. Are there removed/deprecated APIs?
3. Did plugin configuration parameters change?
4. Did transitive dependencies/BOM versions change?
5. Did runtime behavior, logging, serialization, or the test engine change?
6. Are migration scripts or new runtime configs required?
7. Are there priority security patches or CVEs addressed?
8. Is it compatible with Java 17 and the actual deployment environment?

Distinguish “an update candidate is available” from “approved for upgrade”.

### 16.2. Dependencies and Plugins Have Different Lifecycles

Upgrading Commons Lang affects **application bytecode/runtime behavior**. Upgrading Surefire Plugin affects **how tests run, test providers, JVM forking, and reports**. Upgrading Compiler Plugin affects compilation flags, JDK compatibility, and generated bytecode. Therefore, acceptance criteria differ by artifact type; a passing `mvn test` is not sufficient for every kind of artifact.

## 17. Common Errors and Resolutions

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `No plugin found for prefix 'versions'` | Maven cannot resolve plugin prefix/group/repository. | Use fully qualified goal `org.codehaus.mojo:versions-maven-plugin:2.22.0` and check plugin repositories. |
| Plugin goal fails due to old JDK/Maven | Plugin version has prerequisites newer than toolchain. | Run `mvn -version` and check System Requirements for that exact plugin version. |
| No dependency updates shown | Restricted repo metadata, filters, snapshots off, version managed in parent/BOM. | Check mirror, goal log, effective POM, and `ruleSet`. |
| No property updates shown | Property not used as an artifact version or defined in another parent/profile. | Check property references and `display-property-updates`. |
| Candidate version is RC/beta | `allowSnapshots=false` does not exclude all pre-releases. | Use appropriate `ignoredVersions`/`ruleSet`. |
| New version fails to compile | API changes, higher minimum JDK, or transitive conflict. | Review release notes, compile errors, and `dependency:tree`. |
| Plugin update causes test count to drop to 0 | Surefire/JUnit engine/config incompatibility or naming filter. | Check test engine and `target/surefire-reports`, not just BUILD SUCCESS. |
| Update goal modifies unexpected POMs | Multi-module/parent-managed properties or broad selection scope. | Inspect Git diff, restrict goal scope, apply updates in small batches. |
| `pom.xml.versionsBackup` appears | Modifying goal creates backups by default policy. | Check `versions:revert`, `versions:commit`, keep source control clean. |
| Report differs between local and CI | Different mirrors/profiles/settings/caches, metadata availability. | Record Maven/plugin versions, repo policies, and active profiles. |
| Report suggests update, yet CI still passes with old version | Display goal only reports; it does not edit the POM. | Run a controlled update separately once approved. |
| `dependency:tree` differs from Versions Plugin report | One shows resolved graph, the other queries available candidates. | Compare each tool according to its actual purpose. |
| Parent update breaks child | Parent changed BOM, plugins, repositories, or Java baseline. | Test reactor and check migration guide before merging. |
| Offline report misses new versions | Local metadata cache is stale/incomplete. | Run online against authorized repositories after checking network. |
| Security scanner disagrees with report | Plugin is not a vulnerability scanner; dependency mediation/embedded JARs differ. | Use SBOM/SCA and inspect artifact contents separately. |

### 17.1. What Does “BUILD SUCCESS” of a Display Goal Prove?

It proves the goal completed under Maven reporting conditions; **it does not prove dependencies were updated or the application was tested with new versions**. After running only a display goal, the source POM still has the exact same versions as before.

### 17.2. Is “No dependency updates available” a Security Conclusion?

No. A mirror may lack candidates, filter rules may be overly strict, or metadata may be stale. Moreover, the current version may still contain unpatched vulnerabilities. Separate security policies and dedicated tools are needed.

### 17.3. Why Not Run `use-latest-releases` in Every CI Build?

Because it can modify the POM and make builds non-reproducible: the commit stays identical while results depend on later repository releases. Release pipelines should build from **pinned/reviewed versions**, while proposing upgrades should be a separate workflow (a tested PR).

## 18. Safe Update-Checking Workflow in Real Projects

**Phase A – Baseline**

```bash
mvn -version
mvn -B -ntp clean verify
```

Confirm the baseline compiles and passes tests. In multi-module builds, record per-module test counts/reports rather than only looking for BUILD SUCCESS.

**Phase B – Scan (Without Editing POM)**

```bash
mvn -B -ntp versions:display-dependency-updates
mvn -B -ntp versions:display-plugin-updates
mvn -B -ntp versions:display-property-updates
mvn -B -ntp versions:display-parent-updates
```

The parent command may have nothing to report if the project has no parent, yet running them separately clarifies each metadata category. When scanning extensions is needed, add `display-extension-updates`. No need to combine all four goals into one invocation; running them individually keeps logs readable and isolates per-category errors.

**Phase C – Evaluate**

Record candidate versions with source/release notes, major/minor/incremental scope, Maven/JDK constraints, security/licensing, migration effort, dependency graph, and test plan. Select a small, low-risk batch to upgrade first.

**Phase D – Controlled Update**

Use the appropriate modifying goal after creating a Git branch/backup. Example in the lab:

```bash
mvn -B -ntp versions:set-property "-Dproperty=commons.lang3.version" "-DnewVersion=3.14.0"
```

This is a **fixed version choice for illustration**, not a recommendation that 3.14.0 is today's latest release.

**Phase E – Re-Verify**

```bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

Check application stdout, JUnit reports, POM diff, and artifact contents. For significant framework/plugin updates, run additional integration/compatibility tests appropriate for the real product.

**Phase F – Review/Merge/Publish**

Merge/publish only when changes have clear rationale and pass quality gates. Never let Versions Plugin silently bump versions inside a release job.

## 19. Checklist Before Finalizing an Upgrade Decision

- [ ] Verified `mvn -version` and active JDK.
- [ ] Baseline build/tests succeeded.
- [ ] Versions Maven Plugin version is pinned, with requirements known.
- [ ] Distinguished dependency/plugin/property/parent/extension.
- [ ] Identified whether the version is managed in source POM, parent, BOM, or property.
- [ ] Display goals run separately, without auto-editing POM.
- [ ] Checked repository mirrors, profiles, and metadata freshness.
- [ ] Filtered snapshots/pre-releases per policy, without assuming RC is GA.
- [ ] Evaluated major/minor/incremental per artifact-specific versioning rules.
- [ ] Read release notes and migration requirements.
- [ ] Evaluated JDK/Maven/plugin framework compatibility.
- [ ] Prepared Git diff/rollback before running modifying goals.
- [ ] Re-ran `clean verify` after updating.
- [ ] Checked JUnit test count and reports.
- [ ] Inspected `dependency:tree` for transitives/version mediation.
- [ ] Tested consumers if the artifact is a library used by other projects.
- [ ] Checked SBOM/CVE/licenses separately rather than relying only on Versions Plugin.
- [ ] Ensured no update goal runs silently in every default build.
- [ ] CI reports include timestamp, commit, mirror/profile, and toolchain context.
- [ ] Upgrade reviewed before publishing.

## 20. Review Questions and Answers

**Q1.** What is Maven Versions Plugin used for?

**Answer:** Checking newer available versions for artifacts/parents/plugins/properties and assisting with modifying version declarations in POMs through dedicated goals.

**Q2.** Which command views dependency updates without editing the POM?

**Answer:** `mvn versions:display-dependency-updates`.

**Q3.** Which command views build-plugin updates?

**Answer:** `mvn versions:display-plugin-updates`.

**Q4.** Which command views property-linked version updates?

**Answer:** `mvn versions:display-property-updates`.

**Q5.** Which command views parent POM updates?

**Answer:** `mvn versions:display-parent-updates`.

**Q6.** Why is `display-dependency-updates` different from `dependency:tree`?

**Answer:** One goal queries candidate versions in repositories, while the other displays the current resolved dependency graph.

**Q7.** Does `allowSnapshots=false` exclude all `-RC`, `-M`, `-alpha` versions?

**Answer:** No. Those may not be SNAPSHOTs; use appropriate `ignoredVersions`/`ruleSet`.

**Q8.** How does `-DallowMinorUpdates=false` affect major updates?

**Answer:** Per Versions Plugin docs, false also implies `allowMajorUpdates=false`.

**Q9.** If `allowIncrementalUpdates=false` is set, will the plugin still suggest major/minor updates?

**Answer:** No, per documented goal parameter semantics: false implies both minor and major are also false.

**Q10.** Does `<dependencyManagement>` automatically add a dependency to the classpath?

**Answer:** No. It manages version/scope when a dependency is actually declared.

**Q11.** Does property `project.build.sourceEncoding` have version updates?

**Answer:** No; it is an encoding setting, not an artifact version.

**Q12.** Which Maven Versions Plugin version does the lab use?

**Answer:** `2.22.0` so the example has an explicit version; not claiming it is the latest.

**Q13.** How many JUnit tests does the lab have?

**Answer:** **3**: normalized name, whitespace-only input, null input.

**Q14.** What does the lab's Java application print?

**Answer:** Exactly one line: `Hello, Maven!`.

**Q15.** Does `versions:set-property` modify `pom.xml`?

**Answer:** Yes. It edits the property to the specified value, **without guaranteeing** compatibility or passing tests.

**Q16.** Why separate a modifying goal command from `mvn clean verify`?

**Answer:** So Maven builds in a fresh invocation reading the edited POM, keeping diff/rollback controlled and avoiding confusion with the previously loaded model.

**Q17.** Where does `pom.xml.versionsBackup` come from?

**Answer:** Modifying goals of Versions Plugin can create POM backups under default configuration.

**Q18.** In a multi-module build, should all internal project dependencies be updated to the latest remote?

**Answer:** Not automatically. Internal reactor versions need a dedicated synchronization policy; the latest remote may differ from the source being built.

**Q19.** Does a report showing no updates prove Maven Central has not released a newer version?

**Answer:** No. Mirrors, metadata caches, profiles, rules, or network conditions can limit visible candidates.

**Q20.** Is Versions Plugin a vulnerability scanner?

**Answer:** No. Separate SBOM/SCA/CVE workflows and manual reading of release/security notes are needed.

**Q21.** Why not bind `versions:use-latest-releases` to `package`?

**Answer:** Because it can edit the POM during default builds, making pipelines non-reproducible and hard to review.

**Q22.** How do you run a plugin with an exact version without relying on prefix resolution?

**Answer:** Invoke the fully qualified goal, e.g., `mvn org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates`.

## 21. Official References

- [MojoHaus – Versions Maven Plugin Introduction](https://www.mojohaus.org/versions/versions-maven-plugin/): purpose, goal categories, and reporting.
- [MojoHaus – Versions Maven Plugin Usage](https://www.mojohaus.org/versions/versions-maven-plugin/usage.html): distinguishing display goals and modifying goals, backups, Maven Site reports.
- [MojoHaus – Plugin Details / System Requirements](https://www.mojohaus.org/versions/versions-maven-plugin/plugin-info.html): list of goals and Maven/JDK requirements by plugin version.
- [MojoHaus – display-dependency-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-dependency-updates-mojo.html): `allowMajorUpdates`, `allowMinorUpdates`, `allowIncrementalUpdates`, `allowSnapshots`, `showVersionless`, `dependencyIncludes`, and rules.
- [MojoHaus – display-plugin-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-plugin-updates-mojo.html): checking plugin versions and `processUnboundPlugins`.
- [MojoHaus – display-property-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-property-updates-mojo.html): properties linked to artifact versions.
- [MojoHaus – display-parent-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-parent-updates-mojo.html): parent POM version candidates.
- [MojoHaus – Checking for new dependency updates](https://www.mojohaus.org/versions/versions-maven-plugin/examples/display-dependency-updates.html): `ignoredVersions`/`ruleSet` for pre-releases.
- [MojoHaus – set-property](https://www.mojohaus.org/versions/versions-maven-plugin/set-property-mojo.html): setting a property to `newVersion`.
- [MojoHaus – update-properties](https://www.mojohaus.org/versions/versions-maven-plugin/update-properties-mojo.html): updating property-linked artifact versions.
- [Apache Maven – Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, dependencyManagement, BOMs, and mediation.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): parent, properties, dependencies, plugins, and reporting.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor selection/sorting when scanning multi-module POMs.
- [Apache Maven – Plugin Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html): evolution of plugin Maven/JDK runtime requirements.
