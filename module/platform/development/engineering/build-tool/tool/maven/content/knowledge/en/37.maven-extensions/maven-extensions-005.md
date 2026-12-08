# Declaring Goal Dependency Resolution Requirements in Maven

## 1. The Problem: Which Dependencies Does a Maven Plugin Goal Need?

You are writing a Maven plugin with two goals:

- `collect-graph`: analyzes the list of `groupId:artifactId:version` coordinates and transitive dependencies of a project, **without needing to open JAR contents**.
- `list-runtime-files`: inspects the dependency JAR files that the application needs at runtime, so it must have the actual artifact file paths.

Both goals use `MavenProject`, yet they need Maven to prepare data at **two different levels**. If undeclared, a goal may see an incomplete graph or receive `Artifact#getFile() == null`. If declared too broadly, Maven must download unneeded artifacts, causing slowdowns, breaking offline usage, or failing in an early phase.

Maven lets plugin authors express this requirement directly in `@Mojo`:

```java
@Mojo(
    name = "collect-graph",
    requiresDependencyCollection = ResolutionScope.TEST
)
```

and:

```java
@Mojo(
    name = "list-runtime-files",
    requiresDependencyResolution = ResolutionScope.RUNTIME
)
```

Key distinction:

> **Collection** builds information about the dependency graph and artifact coordinates; **resolution** also attempts to locate/download the artifact files so the goal can use those files. Requirements must be declared at the **Mojo/goal** level, not just in the plugin's POM dependencies.

This lesson belongs to **Extending Maven**. Examples are written for **Maven 3.9.x**, **Java 17**, and **Maven Plugin Tools 3.16.0**, aligned with Apache Maven plugin development guidelines in 2026. This material is for **Maven plugin developers**, not only users configuring application dependencies.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish dependency graph collection from artifact file resolution.
2. Declare `requiresDependencyCollection` and `requiresDependencyResolution` using `@Mojo` and `ResolutionScope`.
3. Know which dependency scopes each enum constant covers in Maven 3.
4. Understand why `@Mojo` does not automatically force a goal to run in a lifecycle phase.
5. Retrieve dependencies via `MavenProject#getArtifacts()` and safely check `Artifact#getFile()`.
6. Distinguish dependencies of the **project being built** from dependencies of the **Maven plugin itself**.
7. Build a real Java 17 plugin with two goals and a `META-INF/maven/plugin.xml` descriptor.
8. Create a consumer project with compile/runtime/test dependencies and compare outputs.
9. Understand why Maven can report a resolution error **before** invoking `execute()`.
10. Avoid overly broad scope resolution in early phases or across unbuilt multi-module reactors.
11. Inspect descriptors and debug with the Maven Help Plugin, Maven Dependency Plugin, and logs.
12. Write tests/integration checks to verify scope and file requirements are accurate.

## 2. Collection vs. Resolution: Differing in Maven's Responsibility

### 2.1. What Is Dependency Collection?

A Maven dependency has at least attributes such as:
- `groupId`, `artifactId`, `version`;
- extension/type and classifier if any;
- scope such as `compile`, `runtime`, `test`, `provided`, `system`;
- metadata from POMs, `dependencyManagement`, exclusions, and `optional`;
- transitive relationships in the dependency graph.

To **collect**, Maven Resolver reads the project model and necessary POMs/metadata, selects versions, applies mediation/filters, and constructs the dependency set. It may contact repositories for **POM descriptors and metadata**, but **is not required to download executable JAR files**.

Example:

```text
app:1.0
├── org.apache.commons:commons-lang3:3.14.0 (compile)
├── org.slf4j:slf4j-api:2.0.13           (runtime)
└── org.junit.jupiter:junit-jupiter:5.11.4 (test)
    ├── junit-jupiter-api
    ├── junit-jupiter-params
    └── junit-jupiter-engine
```

This is an **abbreviated diagram**, not the entire graph resolved by Maven: JUnit has additional transitive components and versions depend on POM/mediation. If a goal only prints coordinates, downloading every JAR is unnecessary.

### 2.2. What Is Dependency Resolution?

**Resolve** goes further than collection: Maven must make the actual files corresponding to artifacts in the requested scope available, e.g., `commons-lang3-3.14.0.jar` in the local repository. On `MavenProject`, `Artifact#getFile()` can point to the resolved file/directory.

```text
project POM + dependency graph
                |
                v
            collection
                |
                v
       coordinates/scopes
                |
                v
             resolution
                |
                v
       actual artifact files
```

Resolution may require Maven to download artifacts, check repositories/mirrors, verify checksums per policy, populate the local cache, or use reactor outputs. If an artifact is missing and Maven cannot fetch it, the goal may **never be invoked**.

### 2.3. Comparison Table

| Property | `requiresDependencyCollection` | `requiresDependencyResolution` |
| --- | --- | --- |
| Purpose | Know which dependencies/transitive coordinates exist | Have actual files for dependencies in scope |
| Reads POMs and metadata | May be needed | May be needed |
| Downloads dependency JARs | Not required by collection alone | May be needed if absent from local cache |
| `Artifact#getFile()` | May be `null` | Usually has an appropriate file/dir when resolution succeeds |
| Use cases | Coordinate-based license lists, inventory/graph, version analysis | Copy/extract JARs, bytecode scanning, opening artifact files |
| Advantage | Fewer binary downloads; suitable for some early phases | Goal can operate on artifact contents |
| Limitation | Must not assume files are present | May fail/slow down if artifacts are missing |
| Declaration syntax | `@Mojo(requiresDependencyCollection = ...)` | `@Mojo(requiresDependencyResolution = ...)` |

**Common misconception:** collection **does not mean offline**. If a transitive dependency's POM is not yet cached, Maven may still contact a remote repository to fetch POMs/metadata. The only difference is that it **does not require downloading binary JARs** for every dependency.

### 2.4. Collection-Only May Still See Files

If an earlier phase or goal already resolved dependencies, a single Maven run may already have files in the local cache and `Artifact` objects may point to them. Thus the accurate statement is that **files are not guaranteed**, not "every `getFile()` is always `null` under collection."

To write reliable plugins:
- if you only print coordinates: **do not call `getFile()`**;
- if you must read contents: **declare an appropriate `requiresDependencyResolution`**;
- if you inspect paths conditionally: check `null`/`exists()`, and fail with a clear error message.

## 3. Mojo-Level Configuration: Annotations, Descriptor, and Maven Core

### 3.1. `@Mojo`

Apache Maven Plugin Tools provides the annotations:

```java
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.ResolutionScope;
```

Example:

```java
@Mojo(
    name = "inspect",
    requiresDependencyResolution = ResolutionScope.RUNTIME,
    threadSafe = true
)
public final class InspectMojo extends AbstractMojo {
    // ...
}
```

During the Maven plugin build, `maven-plugin-plugin` reads annotations and generates the descriptor `META-INF/maven/plugin.xml` inside the plugin JAR. **Maven uses this descriptor to know the goal's requirements before calling Java code**.

`@Mojo` is declarative metadata, not an API call that downloads dependencies inside `execute()`.

### 3.2. `requiresDependencyResolution`

```java
@Mojo(
    name = "inspect-jar-files",
    requiresDependencyResolution = ResolutionScope.RUNTIME
)
```

Signals that before the goal starts, Maven must resolve dependencies belonging to the runtime classpath scope. Required JARs (if not already present) are prepared **before** the goal's code checks `Artifact#getFile()`.

Do not pick `ResolutionScope.TEST` just because it "covers everything." For a runtime-only goal, `TEST` can force downloading JUnit/Surefire-related **project test dependencies** unrelated to the task, slowing builds and increasing repository failure surface.

### 3.3. `requiresDependencyCollection`

```java
@Mojo(
    name = "inspect-graph",
    requiresDependencyCollection = ResolutionScope.TEST
)
```

Choose this when the goal needs information on **the entire test-classpath dependency set**, without opening JAR files. It is the natural choice for a goal printing coordinates or analyzing dependency scopes.

### 3.4. What If Undeclared?

With the Java `@Mojo` annotation in Maven Plugin Tools 3.16.0, the defaults are:

```text
requiresDependencyResolution = NONE
requiresDependencyCollection = NONE
```

**Documentation note:** Some older plugin descriptor docs describe the default of the descriptor field `requiresDependencyResolution` differently for historical reasons; the current `@Mojo` **annotation** default is `ResolutionScope.NONE`. When writing Java code with annotations, consult the exact version's Javadocs and inspect the **actual descriptor** after building rather than relying on old doc tables.

If a goal only reads `project.getName()`, `project.getBuild().getDirectory()`, or processes config without needing dependencies, **`NONE` is right** and avoids unnecessary Maven work.

### 3.5. `@Mojo` Does Not Automatically Invoke a Goal in the Lifecycle

`@Mojo(defaultPhase = LifecyclePhase.VERIFY)` only sets the goal's **default phase** in the descriptor. It **does not automatically cause the plugin goal to run** when a user merely adds the plugin to a POM. Running via the lifecycle requires an appropriate execution binding:

```xml
<executions>
    <execution>
        <id>inspect-after-test</id>
        <phase>verify</phase>
        <goals>
            <goal>collect-graph</goal>
        </goals>
    </execution>
</executions>
```

This is a **plugin configuration fragment** to place under `<build><plugins><plugin>` in the consumer POM. Do not paste it into the plugin source POM expecting it to apply to every downstream project automatically.

## 4. `ResolutionScope`: Enum Constants to Remember

Per `org.apache.maven.plugins.annotations.ResolutionScope` (Plugin Tools 3.16.0):

| Enum | Descriptor Value | Dependencies Requested in Maven 3 |
| --- | --- | --- |
| `NONE` | Not requested | No collection/resolution requested |
| `COMPILE` | `compile` | `compile` + `system` + `provided` |
| `RUNTIME` | `runtime` | `compile` + `runtime` |
| `TEST` | `test` | `compile` + `system` + `provided` + `runtime` + `test` |
| `COMPILE_PLUS_RUNTIME` | `compile+runtime` | `compile` + `system` + `provided` + `runtime` |
| `RUNTIME_PLUS_SYSTEM` | `runtime+system` | `compile` + `system` + `runtime` |

**`COMPILE_PLUS_RUNTIME` and `RUNTIME_PLUS_SYSTEM`** are documented in Javadocs as Maven 3–specific combinations. When designing plugins targeting both Maven 3 and 4, check Maven 4 runtime API/compatibility docs instead of blindly copying enum behavior from Maven 3.

### 4.1. Scope Threshold vs. a Single Dependency's Scope

In a consumer POM:

```xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
    <scope>runtime</scope>
</dependency>
```

`<scope>runtime</scope>` declares **a single dependency's scope**. In contrast, `ResolutionScope.RUNTIME` in `@Mojo` specifies the **goal's requirement for the set of dependencies to prepare**.

They are related but **not the same configuration**. Setting `@Mojo(...RUNTIME)` does not rewrite `<scope>` in the POM. And manually filtering inside `execute()` does not tell Maven to resolve missing JARs beforehand.

### 4.2. `COMPILE` Does Not Automatically Include `runtime`

The enum name can mislead. Per Maven Plugin Tools:

- `COMPILE` = `compile` + `system` + `provided`.
- `RUNTIME` = `compile` + `runtime`.
- `TEST` = all main groups.

If a plugin needs compile dependencies plus runtime-only artifacts **without test**, consider `COMPILE_PLUS_RUNTIME` on Maven 3. If it only needs the application's execution classpath, `RUNTIME` is usually more appropriate.

### 4.3. `TEST` Does Not Mean "Only `test`-Scoped Dependencies"

`ResolutionScope.TEST` requests the dependency set sufficient for the **test classpath**, so it includes `compile`, `runtime`, `provided`, `system`, and `test`. A goal using `TEST` can add significant download overhead compared to `RUNTIME`. Do not mistake `TEST` for a filter returning only artifacts with `<scope>test</scope>`.

## 5. Hands-On Project: A Maven Plugin with Two Independent Goals

We create a real plugin with `maven-plugin` packaging and a separate consumer project. This example **can be built/installed/run** on Maven 3.9.16 and JDK 17 with access to Maven Central (or a configured mirror).

The project name uses `scope-inspector-maven-plugin` per the convention of not claiming the `maven-...-plugin` prefix reserved for official Apache Maven plugins.

### 5.1. Project Structure

```text
maven-goal-resolution-lab/
├── scope-inspector-maven-plugin/
│   ├── pom.xml
│   └── src/main/java/dev/example/training/plugin/
│       ├── CollectGraphMojo.java
│       └── ListRuntimeFilesMojo.java
└── scope-inspector-consumer/
    ├── pom.xml
    ├── src/main/java/dev/example/consumer/ConsumerMain.java
    └── src/test/java/dev/example/consumer/ConsumerMainTest.java
```

These are two **independent** Maven projects, not a multi-module Maven reactor; the goal is to separate **building the plugin** from **consuming the plugin**. We run `mvn install` on the plugin and then invoke Maven CLI with full plugin coordinates in the consumer.

### 5.2. Maven Plugin POM (Complete)

File `scope-inspector-maven-plugin/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example.training</groupId>
    <artifactId>scope-inspector-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>
    <name>Dependency Scope Inspector Maven Plugin</name>

    <prerequisites>
        <maven>3.9.0</maven>
    </prerequisites>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven-plugin-tools.version>3.16.0</maven-plugin-tools.version>
        <maven-api.version>3.9.16</maven-api.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>${maven-api.version}</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-core</artifactId>
            <version>${maven-api.version}</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${maven-plugin-tools.version}</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${maven-plugin-tools.version}</version>
                <configuration>
                    <goalPrefix>scope-inspector</goalPrefix>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Plugin POM explanation:**

- `<packaging>maven-plugin</packaging>` activates the lifecycle needed to generate the Maven plugin descriptor.
- `maven-plugin-api` provides `AbstractMojo`, `MojoExecutionException`, logger.
- `maven-core` provides `MavenProject`. The example accesses artifact models via `org.apache.maven.artifact.Artifact`.
- `maven-plugin-annotations` provides `@Mojo`, `@Parameter`, `ResolutionScope`.
- API/Core/Annotations are all `provided` because the Maven host supplies the runtime APIs; do not unnecessarily bundle another copy of Maven Core inside the plugin JAR.
- `maven-plugin-plugin:3.16.0` generates `META-INF/maven/plugin.xml` from annotations; no need to hand-write the descriptor.
- `goalPrefix=scope-inspector` helps when using a short plugin prefix; this lesson uses **full coordinates** to avoid ambiguity.
- `maven.compiler.release=17` means the plugin requires a Java 17-compatible runtime; it does not promise Java 8/11 support.
- `maven-api.version=3.9.16` pins against Maven 3.9.16. To support older Maven 3 releases, build/test against the **minimum Maven API** and an appropriate CI matrix, avoiding APIs introduced only in 3.9.16.
- `<prerequisites><maven>3.9.0</maven>` is for plugin projects, not an arbitrary convention for Java application projects.

### 5.3. `CollectGraphMojo.java` — Collecting Coordinates Without Requiring JARs

Path `scope-inspector-maven-plugin/src/main/java/dev/example/training/plugin/CollectGraphMojo.java`:

```java
package dev.example.training.plugin;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;

import org.apache.maven.artifact.Artifact;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
import org.apache.maven.plugins.annotations.ResolutionScope;
import org.apache.maven.project.MavenProject;

/**
 * Displays the coordinates of test-classpath dependencies.
 * File contents are not needed.
 */
@Mojo(
        name = "collect-graph",
        requiresDependencyCollection = ResolutionScope.TEST,
        threadSafe = true
)
public final class CollectGraphMojo extends AbstractMojo {

    @Parameter(
            defaultValue = "${project}",
            readonly = true,
            required = true
    )
    private MavenProject project;

    @Override
    public void execute() throws MojoExecutionException {
        Set<Artifact> collected = project.getArtifacts();
        if (collected == null) {
            throw new MojoExecutionException(
                    "Maven did not provide the collected dependency set");
        }

        List<Artifact> sorted = new ArrayList<>(collected);
        sorted.sort(Comparator.comparing(Artifact::getId));

        getLog().info("Collected artifacts: " + sorted.size());

        for (Artifact artifact : sorted) {
            getLog().info(
                    "COORD " + artifact.getGroupId()
                    + ":" + artifact.getArtifactId()
                    + ":" + artifact.getVersion()
                    + " scope=" + artifact.getScope()
            );
        }
    }
}
```

**Why does this code match the intent?**

1. `@Mojo(name = "collect-graph")` registers the goal named `collect-graph`.
2. `requiresDependencyCollection = ResolutionScope.TEST` requests collection across the full test classpath.
3. `@Parameter(defaultValue = "${project}", readonly = true, required = true)` injects the current `MavenProject` into the field; it is **not a dependency-scope annotation**.
4. `project.getArtifacts()` returns the set of artifacts Maven prepared for the goal, including transitive dependencies selected by Maven rules.
5. Sorting by `Artifact#getId()` keeps log order deterministic, since `Set` does not guarantee display order.
6. The goal **does not call `getFile()`**, read JARs, copy artifacts, or request resolution.
7. Output prints actual names/versions/scopes from Maven without hardcoding dependency counts.
8. `threadSafe=true` is valid here because the goal writes no shared state, uses no static mutable state, and only logs `MavenProject` data. Plugins touching the filesystem/network require thorough review before claiming thread safety.

**Note:** `project.getArtifacts()` reflects the dependencies Maven prepared and filtered for the actual execution. It is not raw POM text and does not necessarily retain every candidate eliminated by mediation. To see a full graph with conflicts/omissions and why each was kept or dropped, use appropriate Maven Resolver APIs or dependency analysis tools instead of treating `Set<Artifact>` as the full mediation history.

### 5.4. `ListRuntimeFilesMojo.java` — Requiring Artifact Files

Path `scope-inspector-maven-plugin/src/main/java/dev/example/training/plugin/ListRuntimeFilesMojo.java`:

```java
package dev.example.training.plugin;

import java.io.File;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;

import org.apache.maven.artifact.Artifact;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
import org.apache.maven.plugins.annotations.ResolutionScope;
import org.apache.maven.project.MavenProject;

/**
 * Lists files associated with resolved runtime dependencies.
 */
@Mojo(
        name = "list-runtime-files",
        requiresDependencyResolution = ResolutionScope.RUNTIME,
        threadSafe = true
)
public final class ListRuntimeFilesMojo extends AbstractMojo {

    @Parameter(
            defaultValue = "${project}",
            readonly = true,
            required = true
    )
    private MavenProject project;

    @Override
    public void execute() throws MojoExecutionException {
        Set<Artifact> artifacts = project.getArtifacts();
        if (artifacts == null) {
            throw new MojoExecutionException(
                    "Maven did not provide the resolved dependency set");
        }

        List<Artifact> sorted = new ArrayList<>(artifacts);
        sorted.sort(Comparator.comparing(Artifact::getId));

        getLog().info("Runtime artifacts: " + sorted.size());

        for (Artifact artifact : sorted) {
            File file = artifact.getFile();

            if (file == null || !file.exists()) {
                throw new MojoExecutionException(
                        "Resolved artifact has no usable file: "
                        + artifact.getId());
            }

            getLog().info(
                    "FILE " + artifact.getGroupId()
                    + ":" + artifact.getArtifactId()
                    + ":" + artifact.getVersion()
                    + " scope=" + artifact.getScope()
                    + " => " + file.getAbsolutePath()
            );
        }
    }
}
```

**Intentional technical choices:**

- The goal requests `RUNTIME`, so Maven prepares **compile + runtime** dependencies without proactively fetching test-only artifacts.
- `Artifact#getFile()` makes sense here because the goal genuinely needs file/directory references.
- Checking `file != null` and `file.exists()` gives clearer errors if a special artifact, repo, or reactor output behaves unexpectedly.
- Avoids `file.isFile()` because in certain reactor/build scenarios an artifact path legitimately points to an output directory. If a use case strictly requires a **JAR archive file**, check `type`/`extension` and `isFile()` specifically.
- `file.getAbsolutePath()` depends on OS, local repository, and working directory. This lesson avoids fabricating a fake "exact" stdout for those paths.
- Sorting makes logs easy to compare across two runs in the same resolution state.
- If Maven cannot resolve an artifact, failure normally happens **before** `execute()`. The checks in code are defense-in-depth, not a substitute for the annotation requirement.

### 5.5. Two Goals in One Plugin with Different Requirements

A Maven plugin is a single artifact containing multiple Mojos. Each Mojo chooses its own requirements:

```text
scope-inspector-maven-plugin:1.0.0
    |
    +-- collect-graph
    |      requiresDependencyCollection = TEST
    |
    +-- list-runtime-files
           requiresDependencyResolution = RUNTIME
```

You do not need to force the whole plugin to use `TEST` resolution. **Maven reads metadata for the invoked goal**, so a coordinate-only goal does not trigger binary downloads required by another goal.

## 6. Consumer Project: Compile, Runtime, and Test Dependencies

### 6.1. Complete Consumer `pom.xml`

File `scope-inspector-consumer/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example.training</groupId>
    <artifactId>scope-inspector-consumer</artifactId>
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
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
            <scope>runtime</scope>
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
                <version>3.16.0</version>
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

**Three dependency scopes to compare:**

- `commons-lang3:3.14.0` defaults to **`compile`**. It belongs to the `RUNTIME` classpath set as well.
- `slf4j-api:2.0.13` specifies `<scope>runtime</scope>`. It belongs to `ResolutionScope.RUNTIME` but not `COMPILE`.
- `junit-jupiter:5.11.4` specifies `test`. It appears in the `TEST` collection set along with transitive test dependencies, yet **is excluded from runtime-only resolution**.

This is a classification example; the app does not need to call Commons Lang/SLF4J APIs to demonstrate scopes. Maven still processes the artifacts based on POM declarations. In production projects, remove unused dependencies to reduce supply-chain/size footprint, whereas here they are included intentionally for the lab.

### 6.2. `ConsumerMain.java`

File `scope-inspector-consumer/src/main/java/dev/example/consumer/ConsumerMain.java`:

```java
package dev.example.consumer;

import java.util.Locale;

public final class ConsumerMain {

    private ConsumerMain() {
    }

    public static String format(String value) {
        if (value == null || value.isBlank()) {
            return "scope=none";
        }
        return "scope=" + value.strip().toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(format(" Runtime "));
    }
}
```

The program uses only the Java standard library, so `java -cp target/classes` needs no dependency JARs on the CLI. `Locale.ROOT` keeps output consistent across operating systems. Program correctness **does not depend on** the plugin goals succeeding—they are separate Maven analysis steps.

### 6.3. `ConsumerMainTest.java`

File `scope-inspector-consumer/src/test/java/dev/example/consumer/ConsumerMainTest.java`:

```java
package dev.example.consumer;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class ConsumerMainTest {

    @Test
    void formatsText() {
        assertEquals("scope=runtime",
                ConsumerMain.format(" Runtime "));
    }

    @Test
    void handlesBlank() {
        assertEquals("scope=none",
                ConsumerMain.format("   "));
    }

    @Test
    void handlesNull() {
        assertEquals("scope=none",
                ConsumerMain.format(null));
    }
}
```

There are **3 JUnit Jupiter tests**. `maven-surefire-plugin:3.5.2` discovers `*Test` classes by naming convention. If Maven test output says `Tests run: 0`, that must not be treated as the expected result.

## 7. Building, Generating the Descriptor, Installing the Plugin, and Running Both Goals

### 7.1. Checking the Environment

Run:

```bash
mvn -version
java -version
```

The example requires Maven **3.9.16** and Java **17+**. The plugin source is compiled targeting Java 17; `@Mojo` annotations/Plugin Tools 3.16.0 and Maven API 3.9.16 are fixed-version dependencies. If you only have Maven 3.8, you are not in the tested environment for this lesson and may lack required APIs/features.

### 7.2. Building and Installing the Plugin in the Local Maven Repository

From `scope-inspector-maven-plugin`:

```bash
mvn -B -ntp clean install
```

Maven will:
1. Download dependencies of the **plugin project** per the plugin POM.
2. Compile both Mojo classes.
3. Run `maven-plugin-plugin` to generate `META-INF/maven/plugin.xml`.
4. Package `scope-inspector-maven-plugin-1.0.0.jar`.
5. Install the JAR/POM/metadata into the local repository.

This is a local command **that does not publish to Maven Central**. `mvn install` is required so the independent consumer can locate the plugin by its pinned coordinates.

Verify the JAR contains the descriptor:

```bash
jar tf target/scope-inspector-maven-plugin-1.0.0.jar
```

The listing must include:

```text
META-INF/maven/plugin.xml
```

And the classes:

```text
dev/example/training/plugin/CollectGraphMojo.class
dev/example/training/plugin/ListRuntimeFilesMojo.class
```

These are **lines expected to appear in `jar tf` output**, not the entire exact output: entry order, directory entries, and other metadata depend on the JAR build.

### 7.3. Building the Independent Consumer

From `scope-inspector-consumer`:

```bash
mvn -B -ntp clean verify
java -cp target/classes dev.example.consumer.ConsumerMain
```

With Maven Central or a mirror reachable, the expected Maven test summary is:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a summary excerpt, **not the full Maven console log**.

**Exact stdout** of the Java application:

```text
scope=runtime
```

If building offline, dependencies/plugins must already exist in the local repository. `mvn -o` can fail if a POM/JAR artifact was never downloaded; an offline failure does not by itself prove an annotation is wrong.

### 7.4. Invoking `collect-graph`

In the consumer directory:

```bash
mvn -B -ntp dev.example.training:scope-inspector-maven-plugin:1.0.0:collect-graph
```

Maven reads the descriptor, prepares **dependency collection for `TEST` scope**, and invokes `CollectGraphMojo.execute()`.

**Illustrative output showing only representative lines:**

```text
[INFO] COORD org.apache.commons:commons-lang3:3.14.0 scope=compile
[INFO] COORD org.junit.jupiter:junit-jupiter:5.11.4 scope=test
[INFO] COORD org.slf4j:slf4j-api:2.0.13 scope=runtime
```

Beyond these three lines there may also be **transitive JUnit/artifact entries**, and the actual log order is sorted by `Artifact#getId()`, not necessarily matching the order of those three illustrative lines. Do not hardcode `Collected artifacts: 3`, since the count is larger due to the transitive graph. The takeaway to verify is that **`TEST` collection includes test dependencies** without requiring binary JAR downloads solely because of this annotation.

### 7.5. Invoking `list-runtime-files`

```bash
mvn -B -ntp dev.example.training:scope-inspector-maven-plugin:1.0.0:list-runtime-files
```

Maven prepares artifacts in **`RUNTIME` scope** and calls `ListRuntimeFilesMojo.execute()`.

Typical output contains lines shaped like:

```text
[INFO] FILE org.apache.commons:commons-lang3:3.14.0 scope=compile => .../commons-lang3-3.14.0.jar
[INFO] FILE org.slf4j:slf4j-api:2.0.13 scope=runtime => .../slf4j-api-2.0.13.jar
```

These use **path placeholders** and are sample log lines only, not verbatim stdout. The local Maven repository path varies by OS/username/mirror, and the log may include additional entries depending on dependency resolution. **JUnit test-only artifacts are not requested by `RUNTIME` scope**, even if they were downloaded earlier during `verify`.

### 7.6. Directly Comparing Collection and Resolution

Across both runs:
- `collect-graph` prints coordinates and **uses no file paths**;
- `list-runtime-files` prints file paths and requires files to exist;
- `collect-graph` uses `TEST`, so it can list JUnit;
- `list-runtime-files` uses `RUNTIME`, so it does not require test-only JUnit;
- If consumer `verify` already ran beforehand, test JARs were already downloaded, so **do not use HTTP request counts on a subsequent call as proof** of collection behavior. Observe inside an isolated local repository if you want to measure network activity, while avoiding deleting your main cache.

## 8. Inspecting the Descriptor: How Maven Recorded the Annotations

### 8.1. Why Is `plugin.xml` Needed?

Maven needs to know goal requirements **before executing code**. The plugin JAR contains the descriptor at:

```text
META-INF/maven/plugin.xml
```

Maven Plugin Plugin generates the descriptor during `process-classes` for `maven-plugin` packaging and bundles it into the JAR. Thus editing Java annotations **without rebuilding/reinstalling the plugin** leaves consumers using the stale descriptor.

### 8.2. Reading the Descriptor from the JAR

You can extract the JAR into a controlled temporary directory and open `META-INF/maven/plugin.xml`, or run Maven Help Plugin to inspect goal metadata. For example, in `consumer`:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:describe -Dplugin=dev.example.training:scope-inspector-maven-plugin:1.0.0 -Dgoal=collect-graph -Ddetail
```

`maven-help-plugin:describe` displays goal requirements and parameters from plugin metadata. You can also pass `-Dgoal=list-runtime-files` to compare.

### 8.3. Expected Descriptor Fragments

**The snippets below are fragments** of `plugin.xml`, not the full descriptor:

```xml
<mojo>
    <goal>collect-graph</goal>
    <requiresDependencyCollection>test</requiresDependencyCollection>
    <!-- other generated elements -->
</mojo>
```

For the second goal:

```xml
<mojo>
    <goal>list-runtime-files</goal>
    <requiresDependencyResolution>runtime</requiresDependencyResolution>
    <!-- other generated elements -->
</mojo>
```

Presence of the right element/value is what to verify; the descriptor includes many other fields, and unrequested fields may be omitted. Do not manually insert these fragments into the plugin JAR to "patch" annotations; fix the source, rebuild/install, and verify the actual artifact in use.

### 8.4. Checking the Effective Plugin Version

Invoking with full coordinates:

```bash
mvn dev.example.training:scope-inspector-maven-plugin:1.0.0:collect-graph
```

ensures plugin version `1.0.0` is used, rather than another version chosen by Maven plugin prefix/version resolution. When debugging "I edited `@Mojo` but behavior didn't change," check:
- running the exact version/canonical GAV;
- plugin JAR was reinstalled after edits;
- local repository has no duplicate/stale version;
- consumer Maven uses the expected `settings.xml`/repository;
- no plugin version override in POM/parent;
- descriptor inside the **exact JAR** contains the expected attributes.

## 9. Relationship with Lifecycle Phases

### 9.1. Resolution Happens Before `execute()`

General order:

```text
User invokes Maven goal
        |
        v
Maven resolves the plugin and reads plugin.xml
        |
        v
Reads goal's requiresDependencyCollection/Resolution
        |
        v
Prepare project dependencies for declared scope
        |
        +--- Failure (repo/missing artifact/network)
        |       |
        |       v
        |    BUILD FAILURE before execute()
        |
        v
Configure/inject Mojo @Parameter fields
        |
        v
Call execute()
```

This is why a goal may **not even print its first log line inside `execute()`** when Maven fails dependency resolution. If you want to handle missing JARs "softly" inside the goal, you cannot just `catch` inside `execute()` when the error happens **before the method is called**.

If your use case needs a list of unresolved coordinates, choose collection-only or invoke appropriate Maven Resolver APIs with custom error handling instead of forcing full resolution via annotation.

### 9.2. Early Phases and Unpackaged Reactor Modules

Suppose a reactor:

```text
root/
├── common/
├── library/ (depends on common)
└── app/     (depends on library)
```

A goal requesting `ResolutionScope.TEST` at `validate` or `generate-sources` may demand JARs from sibling modules **that have not yet been compiled/packaged**. Maven Dependency Plugin documents this scenario: `dependency:resolve` can fail when modules are unbuilt, whereas `dependency:collect` only needs POM information and is therefore more suitable in early phases.

Solutions depending on the case:
- Goal only needs coordinates -> `requiresDependencyCollection`.
- Goal needs JARs -> run after a lifecycle phase that has produced/resolved the artifacts, e.g., `package` then the goal.
- Design Maven reactor build order/dependencies clearly.
- Do not bind full-resolution goals too early when outputs do not yet exist.
- If there is a module dependency cycle, fix the graph rather than tweaking scopes arbitrarily.

### 9.3. `@Mojo.defaultPhase` Does Not Force Automatic Execution

Example:

```java
@Mojo(
    name = "audit",
    defaultPhase = LifecyclePhase.VERIFY,
    requiresDependencyResolution = ResolutionScope.RUNTIME
)
```

If the consumer does not bind the plugin goal to an execution, `mvn verify` will not automatically call `audit` merely because `defaultPhase` is set. Default phase helps certain plugin configuration/descriptor mechanisms choose a phase once an execution exists. Specify `<executions>` in the consumer POM when you want it to run automatically on every build.

### 9.4. `requiresProject` vs. Dependency Requirements

`@Mojo(requiresProject = true)` (the goal default) states that the plugin needs a `MavenProject` from a POM. It **does not imply** project dependencies are resolved. Conversely, a goal with `requiresProject = false` can run outside a project directory, yet cannot access `MavenProject.getArtifacts()` as when building an actual project.

If a goal analyzes the dependency graph, keep `requiresProject=true` (default) and declare collection/resolution explicitly.

## 10. `MavenProject`, `Artifact`, and Classpath APIs

### 10.1. `getArtifacts()`

In Maven 3:

```java
Set<Artifact> artifacts = project.getArtifacts();
```

retrieves the dependency artifacts corresponding to what Maven prepared for the project and execution context, typically including transitive dependencies. **Do not treat it as a complete raw Maven Resolver dependency tree**: candidates eliminated by dependency mediation may no longer appear in the final set.

For collection-only goals, prefer reading `groupId`, `artifactId`, `version`, `scope`, `type`, `classifier`. Do not assume `getFile()` is always non-null.

### 10.2. `getDependencyArtifacts()` and Direct Declarations

`MavenProject` also has `getDependencyArtifacts()` related to the set of dependency artifacts declared directly by the project model. In Maven 3, APIs/lifecycles have lazy-loading states; if you need to accurately distinguish **direct declarations** from resolved transitive dependencies, verify against your Maven version/phase and test with multi-level projects.

**Do not substitute `project.getDependencyArtifacts()` for `getArtifacts()` assuming it naturally yields all transitive artifacts.** To trace the origin/path of a dependency, use Maven Resolver dependency graph APIs or check `mvn dependency:tree`.

### 10.3. Classpath Elements

`MavenProject` also provides methods such as:
- `getCompileClasspathElements()`;
- `getRuntimeClasspathElements()`;
- `getTestClasspathElements()`.

These APIs return path lists for the respective classpath, which can include the project's own output directories. Goals must declare requirements matching the paths they intend to consume. **`Artifact#getFile()` and classpath elements are not identical lists**: classpath elements typically include the project's own output directory, whereas `project.getArtifacts()` only covers dependency artifacts.

### 10.4. Plugin Dependencies Are Not Project Dependencies

In the plugin POM we declared:

```xml
<dependency>
    <groupId>org.apache.maven</groupId>
    <artifactId>maven-core</artifactId>
    <version>${maven-api.version}</version>
    <scope>provided</scope>
</dependency>
```

This is a dependency of the **Maven plugin project** to compile the Mojo. It does not put Maven Core into the consumer's runtime dependency graph.

Conversely, the consumer POM has `commons-lang3`, `slf4j-api`, and `junit-jupiter`. The two `@Mojo` annotations instruct Maven to prepare **consumer project dependencies**, not "auto-download the plugin's own dependencies."

Plugin dependencies are resolved by Maven to populate the plugin class realm; that is a **separate operation** from the goal's project dependency collection/resolution.

### 10.5. `requiresDependencyResolution` Does Not Add Dependencies to a Project

If a consumer POM does not declare SLF4J, setting `ResolutionScope.RUNTIME` **will not inject SLF4J into the graph**. The annotation merely says "prepare the **existing** dependencies belonging to this scope." Nor does it promote a `test` dependency to `runtime` or alter direct/transitive relationships.

## 11. When to Use `NONE`, `COMPILE`, `RUNTIME`, or `TEST`?

### 11.1. Reading Only `MavenProject` Metadata

A goal printing project version or build directory:

```java
@Mojo(name = "print-version")
```

Needs no collection/resolution. That is the default `NONE`. Picking `TEST` only makes Maven download extra dependencies that go unused.

### 11.2. Generating a Coordinate-Based Dependency Inventory/License List

```java
@Mojo(
    name = "inventory",
    requiresDependencyCollection = ResolutionScope.TEST
)
```

Suitable when you want coordinate names, scopes, and versions without inspecting JAR bytes. However, a real license checker might need to read artifact POM/license metadata or JAR license files; analyze the **goal's true inputs** to decide whether collection suffices.

### 11.3. Scanning Bytecode for Production Runtime

```java
@Mojo(
    name = "scan-runtime-classes",
    requiresDependencyResolution = ResolutionScope.RUNTIME
)
```

If the goal must open runtime JAR files, choose `RUNTIME`. If it also needs to scan test libraries, switch to `TEST` and accept broader downloads.

### 11.4. Compiler/Annotation Processing

A goal analyzing compile-only/`provided` dependencies may need `COMPILE`. If it also needs runtime-only JARs, consider `COMPILE_PLUS_RUNTIME` in Maven 3. Base the choice on actual classpath sets rather than goal names.

### 11.5. Copying All Dependency JARs into a Directory

If the goal needs test artifacts too, select full `TEST` resolution. However, do not use `TEST` when you only want to deploy production runtime JARs, as test-only code does not belong in standard runtime distributions.

### 11.6. Using Both Collection and Resolution

Both attributes can be declared on the same Mojo, though **you should not blindly duplicate both**. For a goal that uses resolved files of a given scope, `requiresDependencyResolution` usually expresses the need directly and resolution already operates on the graph. If a goal genuinely needs a different collection scope than its resolution file scope, verify how your Maven version handles both attributes and populates `MavenProject`, and write integration tests. Do not assume Maven merges scopes by some arbitrary rule without testing.

## 12. Common Errors When Declaring Scopes Incorrectly

### 12.1. Goal Declares `NONE` Yet Reads `getArtifacts()`

If a goal requests neither collection nor resolution, `project.getArtifacts()` may be unprepared depending on context. A run following another lifecycle phase may work by accident, while invoking the goal directly from scratch fails. **Do not depend on lucky ordering**: declare requirements via annotation.

### 12.2. Collection-Only Yet Opens JAR Files

Conceptually wrong code:

```java
@Mojo(
    name = "open-jar",
    requiresDependencyCollection = ResolutionScope.TEST
)
public class OpenJarMojo extends AbstractMojo {
    // execute() assumes every artifact.getFile() is non-null
}
```

This is an **anti-pattern fragment**, not a complete class. Collection provides coordinates, not guaranteed files. If the goal actually reads bytes, switch to the appropriate resolution requirement.

### 12.3. Resolving `TEST` Every Time

A plugin needing only the compile classpath that specifies `TEST` can download JUnit/Mockito/Testcontainers or huge unneeded dependencies. CI slows down and may fail if test repositories are offline even when production artifacts are available. Lower to `COMPILE` or `RUNTIME` if that fits the use case, then verify the actual graph and tests.

### 12.4. Full Resolution at `validate` Before Sibling Artifacts Exist

Maven reports a missing reactor artifact when the plugin runs too early. **Collection-only** suits goals that do not need JARs; if JAR inspection is required, move the execution phase after outputs exist and modules build in graph order.

### 12.5. Thinking `@Component` Must Be Used to Receive `MavenProject`

To obtain `MavenProject` in a Maven 3 Mojo, the common pattern is:

```java
@Parameter(
    defaultValue = "${project}",
    readonly = true,
    required = true
)
private MavenProject project;
```

`@Parameter` with expression `${project}` tells the Maven Plugin Manager to inject `MavenProject` into the goal. `@Component` injects other services/roles and should not be swapped casually. When migrating to Maven 4's new plugin APIs/DI, consult migration docs.

### 12.6. Omitting `provided` Scope on Maven APIs

If a plugin POM bundles an incompatible Maven Core version inside the plugin class realm, classloading/version conflicts can occur. Declare Maven API/Core and annotations per plugin authoring guidelines—typically `provided`—and test across supported Maven versions.

### 12.7. Running a Plugin Prefix and Maven Picks the Wrong Plugin

The command `mvn scope-inspector:collect-graph` requires prefix mapping that may not be configured, or Maven may select another version. In tutorials, use full coordinates:

```bash
mvn dev.example.training:scope-inspector-maven-plugin:1.0.0:collect-graph
```

If you want a short prefix, configure POM/`pluginGroups`/metadata appropriately. **An artifact name following the convention does not automatically guarantee prefix resolution**.

## 13. Dependency Resolution Is Influenced by POM, Maven Resolver, and Repositories

### 13.1. Dependency Mediation

Maven can encounter multiple versions of the same artifact in the transitive graph. Dependency mediation (nearest definition, tie handling) determines the winning version, and `dependencyManagement` can govern versions. Both goals in this lesson see the **artifacts Maven selected**, not all candidate versions.

Do not manually "patch" a selected version in plugin logs claiming it is the active artifact. To analyze conflicts, combine `mvn dependency:tree` and Maven Resolver graph details.

### 13.2. Optional and Exclusions

`<optional>true</optional>` and `<exclusions>` along a dependency path can keep a transitive dependency out of the graph. `requiresDependencyResolution = TEST` **does not force Maven to ignore exclusions**. It only requests files for the artifacts remaining in the selected scope.

### 13.3. Repositories, Mirrors, and Offline Mode

Both collection and resolution may require:
- POM descriptors and metadata;
- repository mirrors from `settings.xml`;
- authentication for private repositories;
- Maven Resolver cache;
- the plugin artifact and the plugin's own dependencies.

In offline mode (`mvn -o`), collection can fail if a transitive POM is missing, even though users think "no JAR download means it runs offline." Resolution additionally demands binaries, making failures even more likely on a cold cache.

### 13.4. Snapshots and Dynamic Versions

SNAPSHOT metadata or version ranges can change the dependency graph over time. When troubleshooting a goal:
- record Maven/JDK/plugin versions;
- check `settings.xml`/mirrors;
- compare `mvn dependency:tree`;
- check `-U`/`updatePolicy` if SNAPSHOT metadata needs refreshing;
- avoid release artifacts depending on unmanaged mutable dependencies;
- do not change dependency coordinates merely to dodge a download error without finding the root cause.

## 14. Optimizing Performance and Correctness

### 14.1. Do Not Over-Resolve

A goal that merely prints a line with `project.getVersion()` might mistakenly declare `ResolutionScope.TEST`. Maven downloads dependencies and validates repositories **before** printing that line, slowing the CLI or failing for unrelated reasons. Changing the annotation to `NONE` is far better.

### 14.2. What Does Collection Save?

With a cold local Maven cache:
- Collection reads POMs/metadata to compute the graph.
- Resolution reads POMs/metadata **and must obtain binary JAR files** for the scope.
- For very large graphs, collection typically transfers far fewer bytes.

However, collection still incurs graph mediation, transitive metadata I/O, and HTTP requests for uncached POMs. Never quote quantitative benchmarks like "70% faster" without measuring. With a warm cache, the difference may be minimal.

### 14.3. Choosing the Matching Scope

`RUNTIME` usually has fewer dependencies than `TEST`. There is no universal rule that it is always smaller, because real graphs and scopes vary. Measure actual counts, downloads, and CI timings before and after changing annotations; do not generalize from a single cold-download build.

### 14.4. Avoid Redundant Resolver API Calls

If Maven has already satisfied the annotation requirement and the goal only needs selected artifacts, use the prepared `MavenProject` data. Do not run a separate remote resolution pass for the exact same dependencies without reason. Low-level Resolver APIs are useful when you need alternate repositories, classifiers, conflict graph analysis, or custom error handling—but back them with tests for version mediation, scopes, and error behaviors.

### 14.5. Artifact Files Are Untrusted Data

A goal that resolves JAR files and opens their contents must treat dependency contents as **untrusted input**:
- check archive paths and prevent Zip Slip when extracting;
- bound file sizes and decompression;
- do not execute dependency code just to "scan" it unnecessarily;
- verify checksums/signatures/provenance per security policy;
- do not read out-of-scope resources or CI secrets;
- do not log private repository tokens.

Dependency resolution itself does not guarantee artifacts are free of malicious code.

## 15. Testing a Maven Plugin According to Goal Requirements

### 15.1. Logic-Only Tests Are Insufficient

A unit test directly calling `new CollectGraphMojo().execute()` lacks `MavenProject` injection and descriptor behavior, because `@Mojo` is used by Maven to prepare the execution context. Mocking the field alone does not prove Maven collected/resolved real dependencies before running.

An **integration test** using a consumer POM and the target Maven runtime is essential.

### 15.2. Minimum Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| `TEST` collection | Consumer with compile/runtime/test dependencies | Includes test dependency coordinates |
| `RUNTIME` resolution | Consumer with commons, slf4j, JUnit | Has compile/runtime files, does not request test-only |
| Missing artifact binary | Uncached artifact and unreachable repo | Resolution error before `execute` |
| Missing POM metadata | Offline with uncached transitive POM | Collection can also fail |
| `NONE` goal | Does not need dependency metadata | Does not force resolving project deps |
| Maven profiles | Active profile adds a dependency | Graph changes accordingly |
| Exclusion | Excludes a transitive artifact | Artifact omitted from selected set |
| Reactor early phase | Goal bound before sibling packaging | Full resolution may fail; collection fits better |
| Updated plugin version | Rebuild/refresh local plugin JAR | Updated descriptor reflects new requirement |
| Parallel reactor | `-T 2` with plugin state | No shared mutable state or file races |

### 15.3. Using Maven Invoker Plugin for Production Plugins

Apache Maven Plugin Testing offers several strategies; real projects can use the Maven Invoker Plugin or Maven Plugin Testing Harness to run sample projects and assert logs/artifacts. This lesson provides **two separate projects** so learners can run the CLI and observe directly. There is no automated descriptor test in the sample POM; claiming multi-Maven-version support requires a CI integration matrix.

### 15.4. What to Assert in Integration Tests?

For a real plugin:
- Descriptor contains `requiresDependencyCollection=test` on the collect goal.
- Descriptor contains `requiresDependencyResolution=runtime` on the file goal.
- `collect-graph` does not demand artifact files and logs the test-only coordinate.
- `list-runtime-files` has valid runtime artifact paths and does not require test-only files.
- The build does not run a stale cached plugin.
- Missing artifact failures are properly classified at the Maven dependency resolution layer.
- Output and logs contain no tokens/secrets.
- Reactor compatibility is tested if reactor support is claimed.

## 16. Troubleshooting: Goal Missing Dependencies or Maven Failing

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `getArtifacts()` empty on direct goal call | Neither collection nor resolution declared | Set the right `@Mojo` requirement |
| `Artifact#getFile() == null` | Collection-only or file not resolved | Use `requiresDependencyResolution` if bytes needed |
| JUnit missing in `RUNTIME` goal | JUnit is `test`-scoped | Choose `TEST` if test files are required |
| `TEST` goal pulls many unused JARs | Requirement overly broad | Narrow scope to fit use case |
| Coordinates present yet no JAR | Collection-only worked as designed | Do not treat as bug if goal needs no files |
| Download timeout before first `execute` log | Maven resolving dependencies before goal | Check repo/network/mirror |
| Offline collection fails | POM/metadata uncached | Warm metadata or adjust offline policy |
| Offline resolution fails | Binary artifacts uncached | Pre-resolve binaries/check repository |
| Reactor module artifact missing | Goal runs before module packages | Move to later phase or use collection-only |
| Annotation changed but behavior didn't | Stale plugin JAR/descriptor | Rebuild/install and check GAV/`plugin.xml` |
| Compiler error `MavenProject` not found | Missing `maven-core` dependency | Declare Maven Core API `provided` |
| Compiler error `@Mojo` not found | Missing `maven-plugin-annotations` | Declare Plugin Tools Annotations `provided` |
| Plugin has no goals | Descriptor not generated | Check `maven-plugin` packaging, plugin-plugin lifecycle |
| `Could not find goal` | Wrong goal name or stale descriptor | Check `plugin.xml` and full coordinates |
| Wrong plugin selected by prefix | `pluginGroups`/metadata/versions | Invoke full plugin `GAV:goal` |
| `NullPointerException` on `getFile()` | Bad assumption about file presence | Check null and declare resolution |
| Dep graph missing excluded artifact | POM exclusions/optional | Check `dependency:tree`/POM graph |
| Conflict version differs from expected | Dependency mediation/management | Check effective POM + `dependency:tree` |
| Test CLI very slow | `TEST` resolution downloading too much | Choose minimal scope |
| Plugin classloading error | Conflicting bundled Maven API/Core | Use `provided` scope, test Maven versions |
| Goal does not run with `verify` | Missing execution binding | Configure `executions`/phase |
| Multi-module runs multiple times | Per-module Mojo by default | Distinguish aggregator vs. per-module |
| `-T` warns plugin not thread-safe | `threadSafe` not declared/tested | Enable only when genuinely safe |
| Output contains different Windows paths | Different local cache/paths | Do not hardcode absolute file paths |
| CI missing private repo credentials | Missing mirror/settings server ID | Grant appropriate read-only access |
| Plugin resolves fine yet scan fails | Malformed/oversized JAR | Validate archive contents and bound scan |

### 16.1. Recommended Runbook

1. Confirm the goal is invoked with the **full GAV** of the right plugin version.
2. Check whether the plugin JAR contains `META-INF/maven/plugin.xml`.
3. Cross-check descriptor requirements against `@Mojo` in source.
4. Check Maven runtime version/JDK and `settings.xml`.
5. Determine whether failure happens **before or inside `execute()`**; add a log line at the start of `execute()` if needed.
6. Run `mvn dependency:tree` on the consumer to see selected dependencies.
7. Compare `@Mojo` scope against the use case: coordinates only or file bytes?
8. For missing JARs, check cache/repository/offline/mirrors.
9. For reactors, check phase, dependency ordering, and module outputs.
10. Update the annotation or lifecycle phase, rebuild/install the plugin, and re-run the integration case.
11. Do not bump to `TEST` scope or add extra repository credentials as a "quick workaround" when unneeded.
12. Verify results/performance after fixing and add regression integration tests.

## 17. Self-Assessment Exercises

**1.** Which requirement should a goal declare if it only prints `project.getVersion()`? **`NONE`** (no collection/resolution needed).

**2.** Goal needs `groupId`/`artifactId`/`version` of the whole test graph without opening JARs? **`requiresDependencyCollection = ResolutionScope.TEST`**.

**3.** Goal opens JARs to inspect bytecode of runtime libraries? **`requiresDependencyResolution = ResolutionScope.RUNTIME`**.

**4.** Does collection-only always work offline? **No.** It may need uncached POMs/metadata.

**5.** Does collection-only guarantee every `Artifact#getFile()` is non-null? **No.** Files may be null.

**6.** When resolution-only cannot find an uncached artifact and remote is unreachable, when does it fail? Usually **before `execute()`**.

**7.** Does `ResolutionScope.COMPILE` include runtime-only dependencies? **No.**

**8.** Which scopes does `ResolutionScope.RUNTIME` include in Maven 3? **`compile` and `runtime`**.

**9.** Does `ResolutionScope.TEST` fetch only test dependencies? **No.** It includes `compile`, `provided`, `system`, `runtime`, and `test`.

**10.** Want `compile`/`provided`/`system`/`runtime` without `test` in Maven 3—what do you use? **`COMPILE_PLUS_RUNTIME`**.

**11.** Should a plugin author declare `TEST` on every goal because it is the strongest? **No.** It wastes downloads and widens the failure surface.

**12.** Does goal resolution invent dependencies absent from the consumer POM? **No.** It only prepares existing selected dependencies.

**13.** Does `maven-core` in the plugin POM add itself to the consumer's runtime dependencies? **No.** That is a plugin implementation dependency.

**14.** How is `MavenProject` declared on a Mojo field? **`@Parameter(defaultValue = "${project}", readonly = true, required = true)`**.

**15.** Does `@Mojo(defaultPhase=VERIFY)` make a plugin auto-run when added to a POM? **No**, not without an appropriate execution binding.

**16.** Where is the descriptor generated? **`META-INF/maven/plugin.xml`** inside the plugin JAR.

**17.** After changing an annotation, the consumer still uses the old requirement—what to check? Plugin version/JAR/descriptor and whether `mvn install` ran.

**18.** Does `project.getArtifacts()` contain every candidate discarded by version conflicts? **Not guaranteed**; it is the selected/resolved set.

**19.** Which official Maven Dependency Plugin goal illustrates collection-only? **`dependency:collect`**.

**20.** Which Maven Dependency Plugin goal performs full resolution? **`dependency:resolve`**.

**21.** Why are `plugin:descriptor` requirements processed before `execute`? Maven must prepare dependency context per metadata before calling the Mojo.

**22.** When a missing artifact must be reported as data rather than failing immediately, should you use annotation-driven full resolution? Prefer collection-only or Resolver APIs depending on the use case, with explicit error handling.

**23.** Is `getRuntimeClasspathElements()` identical to `getArtifacts()`? **No**; the classpath can include the project's output dir.

**24.** What does `@Mojo(threadSafe=true)` mean? The author asserts safety under Maven parallel builds; actual state/file concurrency must still be verified.

**25.** When seeing `BUILD FAILURE` before the goal's first log line, what should you debug? Plugin descriptor, dependency resolution/repositories, phase, and Maven runtime.

## 18. Checklist for Maven Plugin Authors

- [ ] Determine whether the goal needs **coordinates** or **actual artifact files**.
- [ ] Declare `requiresDependencyCollection` when only graph metadata is needed.
- [ ] Declare `requiresDependencyResolution` when files must be opened/copied/scanned.
- [ ] Use the smallest `ResolutionScope` sufficient for the goal: `NONE`/`COMPILE`/`RUNTIME`/`TEST` or Maven 3 combinations.
- [ ] Do not confuse `TEST` with "only test dependencies."
- [ ] Do not confuse `requiresDependencyResolution` with a dependency's `<scope>` in a POM.
- [ ] Do not try to use annotations to inject undeclared dependencies.
- [ ] Plugin POM uses `maven-plugin` packaging.
- [ ] `maven-plugin-annotations` and Maven API/Core dependencies use `provided` scope.
- [ ] Maven Plugin Plugin generates the descriptor from annotations.
- [ ] Verify exact `META-INF/maven/plugin.xml` after building.
- [ ] Invoke the plugin using full GAV to avoid wrong versions.
- [ ] Inject `MavenProject` via `@Parameter(defaultValue="${project}")`.
- [ ] Do not assume `project.getArtifacts()` holds all graph candidates.
- [ ] Do not use `getFile()` in a collection-only goal without checking state.
- [ ] For goals needing JAR files, check file null/`exists` and file type.
- [ ] Explicitly specify lifecycle execution binding and phase if auto-run is desired.
- [ ] Do not bind full-resolution goals too early before reactor modules are packaged.
- [ ] Remember failures can occur before `execute()`.
- [ ] Test offline/mirrors/private repositories without raising privileges unnecessarily.
- [ ] Test per-module/aggregator and parallel execution when supporting multi-module builds.
- [ ] Include integration tests for scopes, transitive graphs, and missing artifact scenarios.
- [ ] Do not waste `TEST` resolution if the goal only uses runtime dependencies.
- [ ] Do not read/execute untrusted JAR contents beyond goal requirements.
- [ ] Verify Java/Maven version compatibility before publishing the plugin.
- [ ] Document plugin goals and behavior for artifacts/missing files.

## 19. Conclusion

**Declaring the right requirement is part of the contract between Maven Core and a Maven plugin goal.** Goals needing only the dependency graph should use `requiresDependencyCollection`; goals needing JAR contents should use `requiresDependencyResolution`. `ResolutionScope` specifies **which classpath set Maven must prepare**, not an arbitrary filter or a mechanism to rewrite consumer POM scopes.

Declaring **too little** leaves a goal accidentally dependent on earlier phases and prone to `getFile() == null`; declaring **too much** causes extra artifact downloads, slowdowns, or premature repository failures. The best verification is writing a plugin with a clear descriptor, testing it against a consumer project with compile/runtime/test dependencies, checking `plugin.xml`, running goals directly, and adding integration tests for missing-file and multi-module cases.

### Official Documentation

- [Apache Maven — Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development)
- [Apache Maven Plugin Tools — Using Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html)
- [Maven Plugin Tools 3.16.0 — Mojo Annotation Javadoc](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Mojo.html)
- [Maven Plugin Tools 3.16.0 — ResolutionScope](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/ResolutionScope.html)
- [Maven Plugin Tools 3.16.0 — Parameter Annotation](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Parameter.html)
- [Apache Maven — Plugin Plugin Usage/Descriptor](https://maven.apache.org/plugin-tools/maven-plugin-plugin/usage.html)
- [Apache Maven — Mojo API Specification](https://maven.apache.org/developers/mojo-api-specification.html)
- [Apache Maven 3 — Plugin Descriptor Model](https://maven.apache.org/ref/3.9.12/maven-plugin-api/plugin.html)
- [Apache Maven Dependency Plugin — dependency:collect](https://maven.apache.org/plugins/maven-dependency-plugin/collect-mojo.html)
- [Apache Maven Dependency Plugin — dependency:resolve](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-mojo.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)