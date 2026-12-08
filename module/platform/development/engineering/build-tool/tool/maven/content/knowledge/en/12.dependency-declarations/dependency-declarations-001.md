# Maven Dependencies and the Structure of a Dependency Declaration

## 1. Why Does Maven Need Dependencies?

In Java, applications commonly use libraries developed by third parties: string processing, JSON, database connectivity, logging, testing, or HTTP clients. When using `javac` manually, you have to download JARs yourself and assemble the classpath. Maven replaces that with structured declarations in `pom.xml`.

A **dependency** is an artifact that a project needs in order to compile, run, or test. You declare the artifact using Maven coordinates; Maven reads the metadata, finds the matching version in local/remote repositories, downloads the required files, and places them on the classpath according to `scope`.

In a POM, a direct dependency is declared **inside `<dependencies>`** as a **`<dependency>`**:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
```

This is a **POM snippet**, not a complete `pom.xml`. Once placed inside a valid `<project>` element, it states that the project needs the `commons-lang3` library version `3.17.0`. Because no `scope` is declared, Maven uses the default `compile`.

Typical flow:

```text
pom.xml: <dependencies>
      |
      v
Read groupId + artifactId + version + type/classifier/scope
      |
      v
Look up local Maven repository
      |
      +-- Matching artifact and metadata present --> Use cache
      |
      +-- Missing --> Look up remote repositories / mirrors --> Download
      |
      v
Read artifact's POM, inspect transitive dependencies
      |
      v
Build dependency tree and classpath by scope
      |
      +-- compile --> compile main code
      +-- test    --> compile/run tests
      +-- runtime --> run application
```

Maven **does not download and use every artifact on the Internet**: it processes the exact dependency graph determined by the effective POM, transitive declarations, scopes, exclusions, and version selection rules. All of those begin with declaring a dependency properly.

## 2. The Maven Coordinate Trio: groupId, artifactId, version

A typical artifact is identified by:

```text
groupId:artifactId:version
org.apache.commons:commons-lang3:3.17.0
```

Three key fields:

| Field | Meaning | Value in Example |
| --- | --- | --- |
| `groupId` | Group/organization publishing the artifact; usually follows reverse domain name format | `org.apache.commons` |
| `artifactId` | Module/library name within the group | `commons-lang3` |
| `version` | Version of the artifact to use | `3.17.0` |

The storage path in a Maven repository typically reflects the coordinates, for example:

```text
org/apache/commons/commons-lang3/3.17.0/
  commons-lang3-3.17.0.jar
  commons-lang3-3.17.0.pom
  (other metadata/integrity checks if present)
```

`groupId` is split into directories by dots; `artifactId` and `version` determine the rest. This is the structure of an **artifact repository**, not the `src/main/java` source directory structure.

Although often referred to briefly as GAV, a dependency can also be distinguished by **`type` and `classifier`**. Do not confuse Maven coordinates with Java package names: the `commons-lang3` artifact has the Java package `org.apache.commons.lang3`, but not every library is required to follow that simple transformation.

### Fixed Versions and Reproducibility

Declaring `<version>3.17.0</version>` ensures different machines share the same version selection intent. You should not arbitrarily use dynamic versions or version ranges in a project that requires reproducible builds, because artifact selection can change depending on the time and repository metadata.

A version like `1.0.0-SNAPSHOT` indicates an in-development build; the contents of a SNAPSHOT can be updated according to repository policy. Release versions such as `3.17.0` are normally expected to be more stable. A release should only be replaced by a new version rather than overwriting the same coordinates.

## 3. Full Structure of the dependency Element

Beyond GAV, Maven supports several fields that control how a dependency is used:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>example-lib</artifactId>
    <version>1.2.3</version>
    <type>jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
    <optional>true</optional>
    <exclusions>
        <exclusion>
            <groupId>org.example</groupId>
            <artifactId>old-helper</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

**This snippet only illustrates all fields, not a real dependency ready to copy and build.** The `com.example:example-lib:1.2.3` coordinates, `tests` classifier, and excluded artifact are all examples; a classifier only works when the publisher actually provides the corresponding artifact.

| Element | Required? | Meaning |
| --- | --- | --- |
| `groupId` | Usually yes | Publishing group |
| `artifactId` | Usually yes | Artifact name |
| `version` | Needs a version source | Can be written directly or provided from `dependencyManagement` |
| `type` | No; defaults to `jar` | Artifact type, e.g., `jar`, `pom`, `test-jar` |
| `classifier` | No | Distinguishes an artifact variant, e.g., `sources` or `tests` when published |
| `scope` | No; defaults to `compile` | Determines which classpaths the dependency is on, and affects dependency propagation |
| `optional` | No; defaults to `false` | Whether this dependency should be propagated normally to consuming projects |
| `exclusions` | No | Excludes specific transitive dependencies by `groupId` + `artifactId` |
| `systemPath` | Only used with `scope=system`; not recommended | Direct path to a JAR on the machine, reducing reproducibility |

In most projects, **there is no need to write every field**. An accurate declaration usually only needs `groupId`, `artifactId`, `version` or a managed version, and `scope` if different from the default:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

`<optional>` and `<exclusions>` are for needs with specific reasons; adding them out of habit can obscure what is actually needed.

## 4. Understanding Scope Before Adding a Dependency

`scope` determines the classpaths associated with a dependency. Common scopes:

| Scope | Main code at compile | Normal runtime | In tests | Notes |
| --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | Most libraries that the application needs |
| `provided` | Yes | Usually not placed on the runtime dependency classpath by Maven | Yes | Runtime environment is expected to supply the API/library itself |
| `runtime` | Not directly on main code compile | Yes | Yes | Drivers/implementations only needed when running |
| `test` | No | No | Yes | JUnit, mocking, and test tools |
| `system` | Similar to provided, but takes JAR from `systemPath` | Should not rely on Maven for distribution | Depends on corresponding scope | Not recommended due to machine-path dependency |
| `import` | Not a normal classpath scope | No | No | Only used for `pom`-type POMs in `dependencyManagement` |

The table describes typical classpaths when using standard plugins/lifecycles. Specialized packaging plugins, application server environments, or custom classloaders can alter runtime details.

Examples of how to choose:

- `commons-lang3` called from `src/main/java` → `compile` (omitting `scope` is also fine).
- `junit-jupiter` only appears in `src/test/java` → `test`.
- A JDBC driver only loaded by name at runtime, while main code compiles solely against the appropriate API → `runtime` can be used if the design truly does not import driver classes at compile time.
- APIs supplied by a servlet container → usually use `provided`; if run standalone without a container, this dependency may be missing.
- A BOM (Bill of Materials) → `type=pom`, `scope=import` in `dependencyManagement`; a BOM does not create runtime dependencies.

**Common mistake:** setting JUnit to `compile` scope causes testing APIs to appear unnecessarily on the main classpath or propagate to consuming projects. Setting a library directly imported by main code to `test` may cause `mvn compile` to report that the package/class does not exist.

## 5. A Real Java 17 Maven Example Using Two Dependencies

Create the following project to observe one library serving application code and one library serving only tests.

```text
dependency-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/course/App.java
    └── test/
        └── java/dev/course/AppTest.java
```

### 5.1. Complete POM

Create `dependency-demo/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.course</groupId>
    <artifactId>dependency-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Library used by main code: default compile scope -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>

        <!-- Used only for testing: test scope -->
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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Here `<dependencies>` declares the **project's libraries**; `<build><plugins>` are the **tools Maven uses to build/test/run the example**. The two sections serve different purposes. Maven Compiler Plugin with `maven.compiler.release=17` requires a JDK that supports Java 17. Maven Surefire Plugin has a pinned version to run JUnit Jupiter via JUnit Platform; Exec Maven Plugin launches the program with the project's runtime dependencies without having to assemble the classpath manually.

### 5.2. Java Code Using a Compile Dependency

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String displayName(String input) {
        if (StringUtils.isBlank(input)) {
            return "Khách";
        }
        return StringUtils.capitalize(input.strip());
    }

    public static void main(String[] args) {
        System.out.println("Xin chào, " + displayName("maven") + "!");
    }
}
```

In the code above, `StringUtils` comes from the `commons-lang3` JAR. `isBlank` checks for `null`, empty strings, or whitespace-only strings; `capitalize` uppercases the first character of the stripped name. There is no need to download the JAR file manually or configure the classpath in an IDE: Maven reads the dependency to construct the compile classpath.

### 5.3. Tests Using a Test Dependency

Create `src/test/java/dev/course/AppTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void formatsNameFromDependency() {
        assertEquals("Maven", App.displayName("  maven  "));
    }

    @Test
    void usesFallbackForBlank() {
        assertEquals("Khách", App.displayName("   "));
    }

    @Test
    void usesFallbackForNull() {
        assertEquals("Khách", App.displayName(null));
    }
}
```

The tests use `@Test` and `assertEquals` from JUnit Jupiter. The three tests do not depend on the network, time, or external data. This is a **complete** example; no extra code needs to be inserted into other classes.

### 5.4. Running the Build and Verifying Results

Inside the `dependency-demo` directory, with JDK 17+ and Maven installed:

```bash
mvn -version
mvn clean verify
mvn -q -Dexec.mainClass=dev.course.App exec:java
```

The first command verifies Maven/JDK. The `clean verify` command compiles main code, test code, runs the three tests, and creates the project's JAR. When all three tests pass, Maven reports `BUILD SUCCESS` (other log lines depend on the environment). The last command uses Exec Maven Plugin to launch the program with a classpath containing the appropriate dependencies.

The **stdout of the Java program** is:

```text
Xin chào, Maven!
```

The `mvn -q` command may still print warnings or error messages from the launcher/plugin depending on the environment; the line above is what `App.main` prints on a successful run. If using Maven Wrapper, replace `mvn` with `./mvnw` or `mvnw.cmd` depending on the operating system.

Typical build output:

```text
target/classes/dev/course/App.class
target/test-classes/dev/course/AppTest.class
target/surefire-reports/
target/dependency-demo-1.0.0-SNAPSHOT.jar
```

Dependency JARs are cached by Maven in the local repository, usually under `~/.m2/repository/org/apache/commons/commons-lang3/3.17.0/`, **not** in `target/classes`. A standard JAR packaged by Maven Jar Plugin **does not automatically bundle** commons-lang3 and JUnit into a fat JAR. Therefore:

```bash
java -cp target/classes dev.course.App
```

may throw `NoClassDefFoundError` for `StringUtils` if that library is not on the runtime classpath. Do not treat this as a Maven failure to download the dependency: `java -cp target/classes` invokes the JVM standalone without asking Maven to supply the dependency JARs. Run via `exec:java` in this lesson to get the right classpath; if you want an executable/fat JAR, you need to configure an appropriate packaging plugin in a separate lesson.

## 6. Direct Dependencies and Transitive Dependencies

If you declare `A`, and `A`'s POM declares `B`, Maven may need `B` even though your project's POM does not directly write `B`. This is a **transitive dependency**.

```text
Application (root)
   |
   +-- A (direct)
         |
         +-- B (transitive)
                |
                +-- C (further transitive)
```

Maven resolves the graph according to POM metadata, scope, optional flags, exclusions, and version conflict rules. Not every dependency in a library's POM propagates through: `test`, `provided`, `optional`, and exclusions can prevent a graph edge from appearing in the consuming project. This is why looking only at the root POM's `<dependencies>` sometimes does not reveal all JARs on the classpath.

To view the actual tree of the example project:

```bash
mvn dependency:tree
```

Or filter for a single dependency:

```bash
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

These are goals of the Maven Dependency Plugin; the first run may need to download the plugin. The output lists resolved dependencies along with their scopes and transitive branches. Depending on the plugin version and flags, the display of nodes omitted due to conflicts/duplicates may vary; read the actual logs rather than predicting every line.

### When Version Conflicts Occur

Suppose two transitive branches both require an artifact at two different versions. By default, Maven uses **dependency mediation** rules, notably selecting the definition "nearest to the root project"; if two paths have the same depth, declaration order may decide. Do not assume "Maven always automatically picks the latest version".

When the chosen version is not what you want, you can declare that artifact directly in `<dependencies>` or manage the version via `<dependencyManagement>`. Always check compatibility; forcing a different version can cause `NoSuchMethodError` at runtime even when compilation succeeds.

## 7. dependencyManagement vs. dependencies

The two names are very similar, but their functions differ:

- **`<dependencies>`**: *actually requires* the artifact to participate in the project under the corresponding scope.
- **`<dependencyManagement>`**: *manages default configuration/versions* when a dependency is requested in the appropriate place; **does not automatically add a library to the classpath** merely because a management entry exists.

Example **child snippets** to place under `<project>` in a POM (at the same level, not a full POM):

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

In this configuration, the direct declaration of `commons-lang3` in `<dependencies>` **can omit `version`** because the version already has a source from `dependencyManagement`. If you delete the `<dependencies>` block and leave only `dependencyManagement`, the project **does not automatically depend** on commons-lang3.

This pattern is very useful for parent/multi-module POMs: one place decides versions, and modules declare only the libraries they actually use. You should not put every dependency in the parent `<dependencies>` just to "manage versions", as that can accidentally give child modules unnecessary dependencies.

### Using a BOM (Bill of Materials)

A BOM is a POM-type artifact dedicated to providing a coordinated set of versions. To import a BOM, use **type `pom` and scope `import` in `dependencyManagement`**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This example uses the JUnit BOM at the same version as the lab library. The BOM helps manage JUnit versions, but **the `junit-jupiter` entry in `<dependencies>` is still needed** if the project uses JUnit Jupiter; a BOM does not automatically enable the test framework. Do not use `scope=import` for regular JARs in `<dependencies>`.

## 8. Optional and Exclusions: Controlling Dependencies Propagated to Other Projects

### 8.1. optional Is Not the Same as test Scope

A library may offer several features, some of which only need a dependency when the user enables that feature. The library developer can write:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>special-adapter</artifactId>
    <version>1.2.3</version>
    <optional>true</optional>
</dependency>
```

This is an **illustrative coordinate**, not an example to download directly. `optional=true` states that **a project consuming this library does not automatically receive special-adapter through normal transitive dependency resolution**; a project that needs that feature may have to declare the adapter directly.

For the declaring library itself, the optional dependency still serves the build according to its scope. `optional` is not a way to skip a dependency when compiling the library itself, nor does it replace `scope=test`.

### 8.2. exclusions Remove a Transitive Dependency Branch

When a library brings in an unsuitable dependency, you can exclude it on that exact edge:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>example-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>legacy-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The snippet above only explains syntax; the `com.example` artifacts are **illustrative**, with no requirement that they exist on Maven Central. An exclusion identifies an artifact by `groupId` and `artifactId`, not by version. It applies to dependency paths originating from that specific dependency; **it does not globally ban the artifact across all other paths**.

Do not use exclusions just to silence warnings before understanding which library needs the artifact. If you exclude a dependency that the library's runtime code still calls, the program may fail with `ClassNotFoundException` or `NoClassDefFoundError`.

## 9. type, classifier, and Artifact Variants

A declaration without `type` defaults to targeting a `jar`-type artifact. However, a project can publish multiple types/outputs:

- `<type>pom</type>`: references a POM artifact, especially common with BOMs in `dependencyManagement`.
- `<type>test-jar</type>`: a specially created/published test artifact type; you must verify that the publisher provides it.
- `<classifier>sources</classifier>`, `<classifier>tests</classifier>`: distinguishes variants of an artifact when the publisher has built and uploaded those variants.

Syntax example, **only use when the publisher provides a tests JAR**:

```xml
<dependency>
    <groupId>dev.team</groupId>
    <artifactId>test-fixtures</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

Do not arbitrarily add `classifier=sources` to use a library at runtime: a sources JAR usually contains source code, not compiled classes to run. If a variant artifact cannot be found, check the full coordinates (including type/classifier) and the publisher's documentation before assuming the repository is broken.

## 10. system Scope and systemPath: Why Avoid Them?

Maven also supports `scope=system` with `systemPath`:

```xml
<dependency>
    <groupId>dev.local</groupId>
    <artifactId>legacy-lib</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/libs/legacy-lib.jar</systemPath>
</dependency>
```

This is an **illustrative snippet of a discouraged practice**; it only works if the JAR exists at that exact path on the machine. Maven does not look up or download that file from repositories. It reduces the ability to rebuild on CI, in other repositories, or when the file is not shared.

A better approach is to publish the artifact properly to an internal repository or, for local testing, install a real JAR using Maven Install Plugin with appropriate coordinates. Then use a normal `<dependency>`. Do not use `systemPath` as a long-term workaround to bypass version and repository management.

## 11. How Does Maven Find a Dependency?

When Maven encounters artifact coordinates, it:

1. Creates a dependency request from GAV and additional attributes such as type/classifier.
2. Uses the Maven environment's **local repository** (usually at `~/.m2/repository`) to look up existing copies.
3. Resolves missing artifacts/metadata from effective remote repositories, possibly through mirrors configured in `settings.xml`.
4. Reads the artifact's POM to discover transitive dependencies, applying scope/optional/exclusions and version selection rules.
5. Constructs the appropriate classpaths for compile, test, runtime, and plugins/lifecycle.

**Note:** main code libraries do not live in `target/` merely because they were downloaded. `target/` holds build outputs of the **current project**, whereas external libraries are usually cached in the local repository; the runtime classpath must include them in an appropriate way.

A dependency with valid coordinates that still fails to download can be caused by a wrong version, repository/mirror configuration, SNAPSHOT/release policy, network, access permissions, or cache. Do not change coordinates just to make an error disappear without verifying that the artifact is actually the intended one.

Verification steps:

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

- `mvn -version` checks which Maven/JDK is actually running.
- `help:effective-pom` shows the model after inheritance from parent POM, profiles, and dependencyManagement.
- `dependency:tree` shows the resolved dependency graph, useful when there are many transitive artifacts or scope/version conflicts.

Some Maven plugins such as Help/Dependency Plugin may need to be downloaded on first invocation. Do not conclude that the command failed due to Java code when the log simply states Maven could not download the plugin.

## 12. Common Mistakes When Declaring Dependencies

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `package org.apache.commons.lang3 does not exist` | `commons-lang3` not declared, unsuitable scope, or resolution failure | Verify GAV, scope, repositories, and POM |
| `Could not find artifact ...` | Wrong coordinates/version, repository lacks artifact, offline/missing cache | Check artifact in real repository and effective settings |
| `Missing version for dependency` | Omitted `version` without a corresponding entry in `dependencyManagement` | Add `version` or manage it at the appropriate level |
| Tests using JUnit do not compile | Missing `junit-jupiter` or tests placed mistakenly in `src/main/java` | Declare `test` scope and place tests in `src/test/java` |
| `java -cp target/classes ...` fails with `NoClassDefFoundError` | JVM does not pick up external JARs when run directly | Use `exec:java` or a proper runtime classpath |
| Two libraries require different versions | Transitive dependency conflict and mediation rules | Inspect `dependency:tree`, choose compatible version |
| Added `<dependencyManagement>` but library is missing | Managing versions does not automatically add a dependency | Add the declaration to `<dependencies>` |
| Enabled `optional=true` expecting the library not to use that dependency | Confusing `optional` with `scope` | Remember `optional` mainly affects transitive consumers |
| Exclusion breaks runtime | Excluded a genuinely needed artifact or another branch still brings it in | Inspect the graph and runtime needs |
| Set `classifier=tests` but Maven cannot find artifact | Publisher does not provide that classified artifact | Verify artifact existence and full coordinates |
| Used `systemPath` to point to a personal JAR | File does not exist on other machines/CI | Put the artifact in a repository and manage versions |
| Only checked that artifact exists on own machine | Local repository has installed/cached copy that CI lacks | Test with a clean environment/local repo and proper remote repositories |

Additionally, **do not blindly copy a dependency found on the Internet**. Check the publishing source, version, license, and security risks. When updating versions, run tests and inspect the dependency tree before merging into the main branch.

## 13. Verified Workflow for Adding a New Dependency

In a real project, you can follow this workflow:

1. **Identify the need**: is the library needed for main code, only at runtime, or only for tests?
2. **Verify a trusted source** and exact coordinates: `groupId`, `artifactId`, `version`; check whether classifier/type is needed.
3. **Choose the minimal correct scope**: default `compile` when used by main code; `test` for testing tools.
4. **Declare in `<dependencies>`**. If the project has a parent/BOM, prefer consistently managed versions.
5. **Run the build**: `mvn clean verify`; resolve artifact download, compiler, or test errors if they appear.
6. **Inspect the dependency tree**: `mvn dependency:tree`; check transitive versions and duplicates.
7. **Run the application in the corresponding environment**: verify the runtime classpath, especially if using `provided`, `runtime`, or custom packaging.
8. **Review POM changes** before committing and update documentation if the dependency significantly impacts distribution.

For libraries required at runtime, a passing test build **may not be enough** if you package a standard JAR and run it directly without dependencies. You must verify the actual way the application will be distributed/executed in the target environment.

## 14. Self-Check Exercises

1. Write a `<dependency>` using `org.apache.commons:commons-lang3:3.17.0` and explain the exact meaning of GAV.
2. In the demo POM, name the two direct dependencies and each library's scope. Why should JUnit not appear on the application's main/runtime classpath?
3. Run `mvn clean verify`. Distinguish where `App.class`, `AppTest.class`, and the downloaded `commons-lang3` JAR are stored.
4. Change `commons-lang3` from the default scope to `test` (only on an experimental branch), run `mvn compile`, observe and explain the error; then revert it.
5. Run `mvn dependency:tree` to find the direct and transitive dependencies of JUnit Jupiter.
6. Move the `commons-lang3` version into `dependencyManagement` and omit the version in the direct declaration. Prove it still builds. Then delete the direct declaration and explain why application code can no longer see `StringUtils`.
7. Suppose a direct dependency A has a transitive branch B and you add an exclusion for B on A. If another direct branch C also depends on B, can B still appear? Why?
8. Compare `optional=true` with `scope=test` and explain how they solve two different problems.
9. A team member only received `commons-lang3-3.17.0-sources.jar` and cannot compile code. What did they misunderstand about `classifier` and artifacts?
10. When needing a stable version on CI, why should you avoid uncontrolled version selection mechanisms and avoid pointing `systemPath` to a library that only exists on a personal machine?

## 15. Conclusion and Official Documentation

A standard Maven dependency has the structure `<dependencies><dependency>...`. Remember:

- **GAV** describes the artifact to fetch; **type/classifier** can distinguish variants.
- **Scope** determines where the dependency is present; **optional/exclusions** partially control transitive behavior.
- **dependencies** actually add libraries; **dependencyManagement/BOM** help manage versions, but do not automatically add to the classpath.
- Maven relies on POM metadata, local/remote repositories, and the dependency graph for resolution; check `dependency:tree` when results do not match expectations.
- Do not assume a JAR in `target/` already bundles all dependencies: packaging and constructing the runtime classpath are responsibilities that must be verified separately.

References:
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference, Dependencies](https://maven.apache.org/pom.html#dependencies)
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Apache Maven — Guide to Using BOMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html#importing-dependencies)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
