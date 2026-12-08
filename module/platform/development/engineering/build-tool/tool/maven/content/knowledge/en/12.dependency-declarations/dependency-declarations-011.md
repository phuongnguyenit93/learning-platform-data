# Using `dependency:list`, `dependency:tree`, and `dependency:build-classpath` in Maven

When working on a Java project with many libraries, reading only `<dependencies>` in `pom.xml` is usually **not enough** to know which artifacts Maven actually uses. A direct dependency can pull in transitive dependencies, have its version changed by conflict mediation rules, carry its own scope, or be filtered by `<exclusions>`. The Maven Dependency Plugin provides three very useful goals for observing and handling this:

- **`dependency:list`:** displays a **flat list** of dependencies Maven resolved, including coordinates/versions/scopes.
- **`dependency:tree`:** displays a **relationship tree** to show which branch a dependency came from, explain transitive dependencies, and diagnose version conflicts.
- **`dependency:build-classpath`:** generates a **classpath string** containing paths to resolved dependency files, convenient for `java -cp` or external tools outside Maven.

The three goals have different outputs and purposes; they do not completely substitute for one another. This lesson uses Maven 3.9.x, JDK 17+, and Maven Dependency Plugin version **3.11.0** as the illustrative environment. This is a pinned version so syntax can be checked consistently, not a requirement that every project upgrade to this exact version.

## 1. From POM Declarations to Actual Dependencies

A project might declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is an XML **snippet** placed inside `<project>` of a POM. Maven does more than read two library declaration lines. It also resolves each artifact's POM, transitive dependencies, scopes, exclusions, optional flags, managed versions, and conflict mediation rules.

For example, declaring `junit-jupiter` in `test` scope can pull in JUnit Jupiter API/engine and JUnit Platform modules needed for testing. Therefore, the actual list may contain more artifacts than handwritten `<dependency>` blocks. Conversely, an excluded dependency or losing version in a conflict will not necessarily appear as a selected runtime node.

Key concepts:

| Concept | Meaning |
| --- | --- |
| Direct dependency | Declared in the project's `<dependencies>` or received via inheritance |
| Transitive dependency | Pulled into the dependency graph by another dependency per Maven rules |
| Artifact coordinates | `groupId:artifactId:version` plus type/classifier when present |
| Scope | Usage range across `compile`, `runtime`, `test`, `provided`, `system`… |
| Resolution | Process of determining versions, reading metadata/POMs, downloading artifacts from repositories |
| Mediation | Picking the winning version/branch when multiple paths lead to the same dependency |
| Local repository | Cache storing downloaded artifacts, typically `~/.m2/repository` |
| Dependency Plugin | Maven plugin providing `list`, `tree`, and `build-classpath` goals |

**Note:** `dependency:list` and `dependency:tree` inspect the **project's dependency graph**. They are not default tools for listing **dependencies of Maven build plugins themselves**. To inspect plugin dependencies, use appropriate plugin inspection goals/methods; do not treat project dependency output as every JAR Maven ever downloaded.

## 2. Setting Up and Invoking Maven Dependency Plugin

All three goals belong to the plugin:

```text
groupId:    org.apache.maven.plugins
artifactId: maven-dependency-plugin
version:    3.11.0
```

Short invocations in a directory containing `pom.xml`:

```bash
mvn dependency:list
mvn dependency:tree
mvn dependency:build-classpath
```

Explicit invocations, useful when the plugin is not pinned or when checking versions:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:list
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:build-classpath
```

To use the shortened `dependency:...` prefix reliably, manage the plugin version in the POM or parent POM:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-dependency-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
    </plugins>
</build>
```

This is a **POM snippet**. Declaring the plugin inside `<plugins>` does not automatically run all three goals during every phase. The three commands above invoke specific goals directly; to run automatically in the lifecycle, declare appropriate `<executions>`.

**Operational requirements:** Maven must be able to resolve the Dependency Plugin itself, the plugin's dependencies, and the required project dependencies. If the machine is offline or repositories are unreachable, goals can fail even when the POM has valid syntax. When using Maven Wrapper (`./mvnw` or `.\mvnw.cmd`), ensure the Wrapper is set up and uses a compatible Maven version.

### What Output Does Each Goal Produce?

| Goal | Primary Output | Question Answered | Used For |
| --- | --- | --- | --- |
| `dependency:list` | List of coordinates/scopes, one artifact per entry | Which artifacts/versions did the project resolve? | Inventory, scope filtering, dependency cross-checking |
| `dependency:tree` | Dependency tree and branches | Why is that artifact present; which branch brought it in? | Tracing transitive dependencies, version conflicts |
| `dependency:build-classpath` | A path string of files, separated per OS | How to pass resolved JARs to `java -cp`? | Running tools/Java outside Maven, generating classpath files |

`list` can include both direct and transitive dependencies after resolution; `tree` displays relationships leading to selected dependencies; `build-classpath` primarily outputs paths to **dependency files**, not a tree or conflict breakdown.

## 3. Java 17 Project Example with Direct and Test Dependencies

Create the project:

```text
dependency-goals-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/deps/App.java
    └── test/
        └── java/vn/example/deps/AppTest.java
```

The project uses `commons-lang3` in application code and JUnit Jupiter in tests. Two different scopes let us observe what each goal outputs.

### 3.1. Complete `pom.xml` File

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>dependency-goals-demo</artifactId>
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
            <version>3.17.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Plugin versions are pinned to make the example more reproducible; the first run requires access to repositories hosting these versions. `commons-lang3` has the default `compile` scope and JUnit has `test` scope. The POM has no `<dependencyManagement>` or parent besides the Super POM, making it straightforward to read.

### 3.2. Runnable Java Code

File `src/main/java/vn/example/deps/App.java`:

```java
package vn.example.deps;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        return StringUtils.isBlank("   ")
                ? "Dependency classpath OK"
                : "Unexpected result";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

`StringUtils.isBlank("   ")` returns `true` because the string contains only whitespace. Application code needs **Commons Lang on the compile classpath**, and running the `java` command needs **Commons Lang on the runtime classpath**.

File `src/test/java/vn/example/deps/AppTest.java`:

```java
package vn.example.deps;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Dependency classpath OK", App.message());
    }
}
```

JUnit is only for tests in this example; running the main application does not require loading JUnit JARs onto the runtime classpath.

### 3.3. Building Before Inspecting

Run inside `dependency-goals-demo`, with Maven 3.9.x and JDK 17+:

```bash
java -version
mvn --version
mvn -B clean verify
```

`verify` runs the required phases, compiles `App`/`AppTest`, runs the JUnit test, and builds the JAR per packaging. On success, the expected output includes `target/dependency-goals-demo-1.0.0.jar`.

**Do not treat Maven stdout as fixed output:** logs vary by version, OS, repository cache, and first-time downloads. In subsequent sections, lines showing artifact coordinates are *abbreviated samples*, not complete verbatim logs.

## 4. `dependency:list`: Inventorying Resolved Dependencies

Basic command:

```bash
mvn -B dependency:list
```

The `list` goal requires a Maven project and resolves dependencies up to test scope to list them. Output is a list of artifacts after resolution, usually including both direct and transitive dependencies, such as entries formatted like:

```text
org.apache.commons:commons-lang3:jar:3.17.0:compile
org.junit.jupiter:junit-jupiter:jar:5.11.0:test
org.junit.jupiter:junit-jupiter-api:jar:5.11.0:test
org.junit.jupiter:junit-jupiter-engine:jar:5.11.0:test
```

These are **illustrative lines that may appear**, not a guarantee of every entry or ordering. The actual list depends on each artifact's dependency POMs and resolution behavior. An entry typically displays `groupId:artifactId:type:version:scope`; a classifier may appear when an artifact uses one.

From `list`, you learn the selected artifact versions and scopes, yet **cannot tell for sure why** a transitive dependency appeared because parent–child relationships have been flattened. To trace the path that brought it in, use `dependency:tree`.

### 4.1. Filtering by Scope

```bash
# Only dependencies matching the runtime classpath
mvn -B dependency:list -DincludeScope=runtime

# View test scope (including dependencies available for testing)
mvn -B dependency:list -DincludeScope=test
```

In Maven Dependency Plugin, `includeScope` is a **threshold based on classpath construction**, *not* an exact string match against `<scope>` in the POM. Per the goal documentation:

| `-DincludeScope` | Filtering Meaning in `list`/`build-classpath` Goals |
| --- | --- |
| `runtime` | Includes **`compile` and `runtime`** dependencies |
| `compile` | Includes **`compile`, `provided`, `system`** |
| `test` | Includes all dependency scopes (equivalent to default) |
| `provided` | Only `provided` scope |
| `system` | Only `system` scope |

Therefore `-DincludeScope=runtime` **does not** mean "only dependencies literally written with scope `runtime`." In the example, Commons Lang at `compile` scope is still printed because it is needed when running the application. JUnit at `test` scope is excluded from that runtime set.

### 4.2. Filtering by `groupId` or Excluding Transitive Dependencies

```bash
# Inventory only dependencies in the JUnit group
mvn -B dependency:list -DincludeGroupIds=org.junit.jupiter

# Exclude transitives, focusing on direct dependencies
mvn -B dependency:list -DexcludeTransitive=true
```

`includeGroupIds` takes a comma-separated list of groupIds; `excludeTransitive=true` tells the goal to filter out transitive dependencies from the list. These are **reporting filters**; they do not edit the POM, delete libraries from the local repository, or change the build's dependency graph.

Other helpful parameters:

```bash
# Display absolute file paths of artifacts in the list
mvn -B dependency:list -DoutputAbsoluteArtifactFilename=true

# Write the list to a file
mvn -B dependency:list -DoutputFile=target/dependency-list.txt
```

`outputFile` of **`dependency:list`** uses the `outputFile` user property. Writing to a file avoids having to copy Maven console stdout, which also includes logs, terminal colors, or artifact download notices. Pick an appropriate path for CI if archiving reports.

### 4.3. What `list` Does Not Answer

- **Relationship paths** from project to dependency: `list` does not show branches.
- **Why a version won a conflict:** requires `tree`, checking `dependencyManagement`, and sometimes `-Dverbose`.
- **Plugin dependency list:** the project dependency list is not the plugin classpath.
- **Which libraries are actually loaded at runtime:** the resolved list does not prove every class was loaded by the JVM; the actual classpath and launch method still matter.

## 5. `dependency:tree`: Inspecting Direct, Transitive, and Conflict Relationships

Command:

```bash
mvn -B dependency:tree
```

An abbreviated tree in the sample project may look like:

```text
vn.example:dependency-goals-demo:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.17.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.0:test
   +- org.junit.jupiter:junit-jupiter-api:jar:5.11.0:test
   \- org.junit.jupiter:junit-jupiter-engine:jar:5.11.0:test
```

**This is an illustrative diagram with some transitive nodes omitted**, not verbatim output. Indentation with `+-` and `\-` indicates parent and child dependencies. The project is the root; Commons Lang and JUnit Jupiter are directly declared; the JUnit modules beneath come from transitive dependencies.

It explains why:

- An artifact appears even though the project's `pom.xml` did not declare it directly.
- Which branch a dependency enters through (e.g., via `junit-jupiter`).
- Whether multiple potential paths lead to the same library.
- How a dependency was filtered or a different version was chosen.

### 5.1. Filtering the Tree by Coordinates

```bash
# Only branches involving the org.junit.jupiter group
mvn -B dependency:tree -Dincludes=org.junit.jupiter

# Filter by a specific artifact
mvn -B dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

`tree`'s filter uses syntax close to `[groupId]:[artifactId]:[type]:[version]` and supports wildcards or empty segments per component. Filter flags are meant to **focus on a subset in the report**; they neither add nor remove dependencies from the build.

If using PowerShell/cmd and the filter contains `*` or shell-significant characters, quote arguments properly. For filter strings with commas, wrapping in quotes helps prevent unexpected shell expansion.

### 5.2. Viewing the Dependency Tree for a Specific Scope

```bash
mvn -B dependency:tree -Dscope=runtime
mvn -B dependency:tree -Dscope=test
```

In the `tree` goal, the parameter is **`scope`**, not `includeScope` as in `list` or `build-classpath`. It filters displayed nodes/branches by resolved scope. Do not mix up parameters across goals: `-DincludeScope=runtime` is documented for `list`/`build-classpath`; for `tree`, use `-Dscope=runtime`.

A scope report is not a guarantee of every piece of code loaded at runtime: application classloaders, packaging, containers/servers, and deployment also play a role.

### 5.3. Viewing Omitted Nodes and Conflicting Versions

```bash
mvn -B dependency:tree -Dverbose
```

Depending on the Dependency Plugin version, `-Dverbose` displays **omitted** nodes in the serialized tree, helpful when tracking conflicts or duplicates. A conceptual message example:

```text
...:lib-helper:jar:2.0:compile (omitted for conflict with 1.5)
```

This is **not default output** of the Java project in Section 3. It illustrates a case where two branches request different versions; Maven Resolver selects one version, while losing candidates can be dropped from the compact tree.

Understand the rules:

- Maven uses **nearest definition** (the dependency closer to the root in the graph usually wins) for conflicts on the same artifact when no special version management overrides it.
- At equal depth, the **first declaration encountered** may decide.
- `dependencyManagement` can control the chosen version and alter how mediation manifests.
- `exclusions` and optional dependencies can drop certain branches outright.
- By default `tree` describes the resolved dependency set, not a list of every proposed version. `-Dverbose` helps reveal omitted nodes, yet does not replace reading the effective POM and dependency management.

Do not try to resolve conflicts by deleting arbitrary libraries from `~/.m2/repository`: the cache does not govern graph versions by "whichever file exists on disk wins." Fix declarations, management, or exclusions deliberately and re-run tests.

### 5.4. Exporting the Tree to a File, JSON, or DOT

```bash
# Plain text file for diffing in CI
mvn -B dependency:tree -DoutputFile=target/dependency-tree.txt

# JSON: Dependency Plugin version 3.7.0 or newer
mvn -B dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json

# DOT: for diagramming tools such as Graphviz
mvn -B dependency:tree -DoutputType=dot -DoutputFile=target/dependency-tree.dot
```

Per official documentation, supported output formats include `text`, `dot`, `graphml`, `tgf`, and `json` (JSON added in Dependency Plugin 3.7.0). Choose the format per need: text for readability, JSON for analysis tools, DOT for graph visualization.

Note: `-DoutputFile` and `-DoutputType` are parameters **of the `tree` goal**; they do not alter how Maven packages the project or selects dependency versions. Output files can change when parent/BOM/profiles/settings change even if Java code is untouched.

## 6. `dependency:build-classpath`: Turning Dependencies into JAR Paths

`dependency:build-classpath` generates a **classpath string** containing paths to resolved artifact files (typically JARs in the local repository), for use with the JVM or other tools.

```bash
mvn -B dependency:build-classpath
```

Without `outputFile` or `outputProperty`, the goal logs the classpath at INFO level. Illustrative format on Linux/macOS:

```text
/home/dev/.m2/repository/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.jar:/home/dev/.m2/repository/org/junit/jupiter/junit-jupiter/5.11.0/junit-jupiter-5.11.0.jar:...
```

These paths **vary by machine and OS**, so they cannot be treated as fixed output. On Linux/macOS, the classpath path separator is `:`; on Windows it is `;`. Paths may contain spaces and backslashes. The goal has a parameter to override the separator, though normally you should leave the default matching the OS where the file is used.

### 6.1. Writing the Classpath to a File with the Exact Parameter Name

Here is an easy mistake when switching from `list`/`tree` to `build-classpath`:

```bash
mvn -B dependency:build-classpath -Dmdep.outputFile=target/dependency-classpath.txt
```

**`-Dmdep.outputFile` is the documented CLI user property for `build-classpath`.** By contrast, `dependency:list` and `dependency:tree` use `-DoutputFile`. Some docs or plugin XML configs use the `<outputFile>` tag, yet **CLI user property names do not always match XML element names**.

To extract only dependencies suited for the runtime classpath:

```bash
mvn -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt
```

In the sample project, that file must contain the path to `commons-lang3-3.17.0.jar` because it is a `compile` dependency needed at runtime; it **does not need JUnit** because JUnit has `test` scope. Do not assume a trailing newline or a fixed JAR order; to verify reliably, read the file and look for the artifact name.

Note on repeated runs: the goal checks file freshness. To ensure the file is regenerated even if already present, the supported parameter is `-Dmdep.regenerateFile=true`. Pick a separate output file per module in multi-module projects.

### 6.2. `build-classpath` Does Not Automatically Add `target/classes`

**Critically important:** the classpath produced by the goal is **paths to dependencies**, and does not automatically include the project's own `target/classes`. Therefore running only:

```bash
# Missing the project's own classes:
java -cp "$(cat target/dependency-classpath.txt)" vn.example.deps.App
```

can fail with `ClassNotFoundException` or `Could not find or load main class`, because `App.class` resides in `target/classes`, not inside the dependency JARs.

After `mvn clean verify` succeeds, to run the program **on Linux/macOS**, use:

```bash
mvn -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt

# Combine classes output and dependency classpath; quote to preserve spaces in paths
DEPS_CP="$(cat target/dependency-classpath.txt)"
java -cp "target/classes:$DEPS_CP" vn.example.deps.App
```

If testing the primary JAR itself instead of the classes directory:

```bash
java -cp "target/dependency-goals-demo-1.0.0.jar:$DEPS_CP" vn.example.deps.App
```

On Unix, the separator in the example is `:`. In Windows PowerShell:

```powershell
mvn.cmd -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt
$depsCp = (Get-Content -LiteralPath "target/dependency-classpath.txt" -Raw).Trim()
java.exe -cp "target/classes;$depsCp" vn.example.deps.App
```

On Windows, the classpath separator is `;`, not `:`. JAR files may sit under `C:\Users\...\.m2\repository`; the goal emits paths suited to the environment where it runs. **Do not copy a classpath file generated on Linux directly to Windows and run it as is.**

**Exact stdout** of the illustrative Java program when the classpath is correct:

```text
Dependency classpath OK
```

No `Main-Class` manifest configuration is needed because we use `java -cp ... vn.example.deps.App`. `java -jar` follows different manifest rules and does not use a command-line `-cp` classpath in the same way.

### 6.3. `includeScope` and `excludeScope` in `build-classpath`

Like `dependency:list`, this goal has `includeScope` and `excludeScope` to select dependency subsets. Examples:

```bash
# Runtime classpath
mvn -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-cp.txt

# Test classpath: includes all scopes matching the test threshold
mvn -B dependency:build-classpath -DincludeScope=test -Dmdep.outputFile=target/test-cp.txt
```

Do not assume `includeScope=compile` filters "only artifacts literally written with `scope=compile`": per plugin documentation, it also includes `provided` and `system`. For a Java app deployed to a servlet container, runtime/`provided` classpath decisions also depend on the container, not just the `build-classpath` string.

Filters like `includeGroupIds`, `excludeArtifactIds`, and `excludeTransitive` can be used when a specialized classpath is needed. However, **filtering out transitive dependencies can cause the app to fail with `NoClassDefFoundError` at runtime**. For ordinary applications, start from the full runtime classpath and exclude artifacts only when you understand why.

### 6.4. `build-classpath` Does Not Create a Fat JAR

This goal only produces a **path string**; it does not package dependency JARs into the main artifact, rewrite the manifest, copy all JARs into a release folder, or turn `target/...jar` into a self-contained executable.

To build a fat/uber JAR, you may need Maven Shade Plugin, Maven Assembly Plugin, or a framework repackage plugin; that is a different task from `dependency:build-classpath`. If deploying a Docker image, you may choose a layout holding the app JAR alongside libraries in a `lib` folder; that also requires copy/packaging configuration rather than only generating a classpath file.

## 7. Comparing the Three Goals on the Same Project

With the project in Section 3, run:

```bash
mvn -B clean verify
mvn -B dependency:list
mvn -B dependency:tree
mvn -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt
```

Comparing results:

| Observation | `list` | `tree` | `build-classpath` |
| --- | --- | --- | --- |
| Name/version of Commons Lang | Yes | Yes | Only via JAR filename/path |
| JUnit test dependency | Yes per default filter | Yes per tree/scope | Absent when `includeScope=runtime` |
| JUnit transitive chain | Flat list | Shows branch through JUnit | Only paths permitted by scope |
| Parent–child graph relationships | No | **Yes** | No |
| Nodes dropped due to conflict | Not explained | Viewable via `verbose` | No |
| Produces path string for JVM | Not directly | Not directly | **Yes** |
| Supports report file output | `-DoutputFile` | `-DoutputFile`, `-DoutputType` | `-Dmdep.outputFile` |
| Modifies POM/build itself? | No | No | No |

A **classpath string** can contain fewer artifacts than default `dependency:list` when you select `includeScope=runtime`. That is expected behavior, not Maven "losing" test dependencies.

## 8. How Do `scope`, `optional`, `exclusions`, and `dependencyManagement` Affect Results?

### 8.1. Scope Propagates Through the Dependency Graph

Not every transitive dependency retains the exact scope declared in lower-level POMs. Maven computes an **effective scope** from the leading dependency's scope, the child dependency's scope, and transitivity rules. Artifacts with `test` scope are normally excluded from the application's runtime classpath; `provided` is normally excluded from the runtime set selected by `build-classpath -DincludeScope=runtime`.

Therefore, read `list`/`tree` output to verify resolved scopes rather than assuming every artifact under a dependency shares the same scope.

### 8.2. `optional` and `exclusions`

If a library declares a dependency with `<optional>true</optional>`, it does not automatically become a transitive dependency of every consumer like a required dependency. Consumers may have to declare it directly if actually needed. `<exclusions>` on a direct dependency can also prune a transitive branch.

Example excluding an artifact in a POM (illustrating structure, not a config to apply to the Section 3 project):

```xml
<dependency>
    <groupId>vn.example.libs</groupId>
    <artifactId>integration-client</artifactId>
    <version>2.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>vn.example.libs</groupId>
            <artifactId>old-transport</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

If a real `integration-client` library depends on `old-transport`, the exclusion removes it from that resolution branch. The coordinates in the example are fictional: **do not copy to run** if the artifact does not exist. When editing exclusions, test compile/test/runtime because dropping a transitive dependency can remove needed classes.

### 8.3. `dependencyManagement` and BOMs

`dependencyManagement` in a POM/parent and BOM imports can dictate which version is selected during dependency resolution. However, they **do not automatically add dependencies** to the project. Therefore, an artifact whose version is managed in a BOM will not appear in `dependency:list` or `dependency:tree` unless an actual dependency branch requests it.

For example, a POM manages `org.apache.commons:commons-lang3:3.17.0`; if the project neither declares nor pulls in Commons Lang, it will not show up as a runtime JAR solely because management exists.

If the version in `list` differs from what you expected based on `<dependencies>`, inspect the effective POM, parent, BOMs, active profiles, and the dependency tree. Maven may have applied version management or mediated transitive branches.

## 9. Practical Scenarios and Workflow for Choosing the Right Goal

### 9.1. "An unfamiliar artifact appeared—who pulled it in?"

Use:

```bash
mvn -B dependency:tree -Dincludes=org.junit.jupiter
```

Observe the artifact's parent branch in the tree. If there are conflicting versions or omitted nodes, inspect `-Dverbose` and `dependencyManagement`. Then decide whether to update versions, replace direct dependencies, or apply a deliberate exclusion. Do not mistakenly tweak local cache or mirror settings when the issue lies in the dependency graph.

### 9.2. "I need the list of resolved dependencies for comparison or auditing"

```bash
mvn -B dependency:list -DoutputFile=target/dependency-list.txt
```

Coordinate output is useful for diffing between two builds; you can archive the report as a CI artifact. However, this **is not automatically a full SBOM** per CycloneDX/SPDX standards: it does not guarantee license, hash, vulnerability, container/native, or non-Maven dependency data. For formal SBOM requirements, use dedicated tools and your organization's supply-chain practices.

### 9.3. "I want to run a Java class from the terminal after compiling"

```bash
mvn -B clean package
mvn -B dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt
```

Then combine `target/classes` or the primary JAR with the contents of the classpath file using `:` or `;` per OS as in Section 6.2. If relying on the Java module path (`--module-path`) or module system, the traditional classpath may not reflect the full module graph; construct a launch command suited to the Java module system.

### 9.4. "I want to know why it works on my laptop yet fails in CI"

Run all three goals with **the same JDK/Maven/plugin versions** and matching Maven settings/active profiles as closely as possible. Compare:

1. `dependency:list`: which artifact versions and scopes differ?
2. `dependency:tree`: which transitive branch caused the difference?
3. `dependency:build-classpath`: where do actual files live, and is the OS separator right?
4. `help:effective-pom` (when needed): were parent/BOM/profiles applied as intended?
5. `mvn -X ...` (when allowed): are there repository resolution/cache issues—scrubbing sensitive info from debug logs.

Distinguish graph/version issues from artifact download failures: if Maven cannot download a dependency due to repository/credentials, all three goals can stop during resolution before printing results.

## 10. Multi-Module Maven: Per-Module Targets and Reactor

In a multi-module project, Maven can run goals across multiple reactor projects. Example root aggregator:

```text
multi-module/
├── pom.xml             (packaging=pom, has <modules>)
├── api/pom.xml
└── service/pom.xml
```

Invoking at the root:

```bash
mvn -B dependency:tree
```

may print separate trees for each module built. Do not interpret that as a single unified tree representing the whole organization. Modules `api` and `service` have their own dependency graphs, scopes, and plugin configurations.

When inspecting a specific module:

```bash
mvn -B -pl service dependency:tree
```

`-pl` selects a project/module in the reactor. If that module depends on sibling modules not yet installed or built appropriately, resolution can fail; run the required phases/goals on the reactor (`-am` to include needed upstream modules) or ensure internal artifacts exist in the local repository. Do not run `build-classpath` on one module and treat it as the combined classpath for the whole reactor.

With `build-classpath` across multiple modules, output to a **separate file per module** to avoid overwriting/mixing results; relative `target/...` paths are resolved relative to the executing project. When analyzing a service in CI, specify the module explicitly and preserve build profiles.

## 11. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `No plugin found for prefix 'dependency'` | Cannot resolve Dependency Plugin/prefix mapping; missing repository/`pluginRepository` | Pin plugin, use full goal coordinates, check mirrors/network |
| `PluginResolutionException` | Plugin JAR/POM or plugin dependencies could not be downloaded | Check plugin version, settings, cache, access rights |
| `DependencyResolutionException` | Project dependency missing, conflicting, or misdeclared | Check coordinates, parent/BOM, repositories, online/offline |
| `dependency:list` has more entries than POM | Transitive dependencies exist | Use `tree` to trace origin |
| `tree` lacks the version you expected | Mediation/management/omission | Effective POM, `tree -Dverbose`, exclusions |
| `build-classpath` includes JUnit when only runtime is wanted | Scope not filtered; default can include test | `-DincludeScope=runtime` |
| Classpath file not created at expected path | Wrongly used `-DoutputFile` instead of `-Dmdep.outputFile` | Use the right goal property and check path |
| `java` reports `Could not find or load main class` | Missing `target/classes`/project JAR in `-cp` or wrong main class name | Combine project output path with deps; check package/class |
| `NoClassDefFoundError` at runtime | Missing transitive JAR, over-filtered, or different classloader | Use full runtime graph; inspect `build-classpath` |
| Command works on Linux yet fails on Windows | Different separator `:`/`;`, path/quoting differences | Generate classpath separately on target OS and quote properly |
| `dependency:tree` does not show Maven build plugins | Goal reports project dependencies, not plugin graphs | Use plugin dependency inspection tools/goals |
| Multi-module project prints multiple reports | Maven applies goal across reactor projects | Select module with `-pl`, separate output files |
| `mvn -o dependency:tree` fails offline | Missing plugin/dependency metadata/cache | Warm cache online with all artifacts, then test offline |
| `json` tree rejects `outputType` | Dependency Plugin too old | Use plugin 3.7.0+ or available formats |
| Classpath contains paths from another machine | Copied absolute classpath file across machines/OSes | Regenerate classpath in target environment |

**Note on `ClassNotFoundException` vs. `NoClassDefFoundError`:** both can involve the classpath, yet are not identical. The first typically occurs when loading a class dynamically by name; the second can occur when the JVM tries to load a referenced class and cannot find it. Read the stack trace and check the exact artifact classpath rather than adding random JARs.

## 12. Key Misconceptions

| Misconception | Right Understanding |
| --- | --- |
| "`dependency:list` only lists direct dependencies." | By default it also includes resolved transitive dependencies; use `-DexcludeTransitive=true` when needed |
| "`dependency:tree` is just `list` printed across multiple lines." | `tree` shows **relationships** and branches leading to dependencies |
| "`build-classpath` builds a standalone runnable JAR." | It generates a **path string**, not a fat JAR |
| "The classpath file already includes the project's classes." | It normally lists only dependency artifact paths; add `target/classes`/project JAR when running |
| "`-DoutputFile` works identically across all three goals." | `list`/`tree` use `outputFile`; `build-classpath` uses `mdep.outputFile` |
| "`includeScope=runtime` means only dependencies written with `scope=runtime`." | Under classpath semantics it also includes `compile` dependencies |
| "`dependency:tree` shows every dropped version." | Default `tree` normally shows only the effective set; `verbose` helps display omitted nodes |
| "If a dependency is in the BOM, `list` always displays it." | Management does not automatically add a dependency to the graph |
| "Deleting the local cache makes Maven pick the right version." | Versions are decided by POMs, management, and mediation, not arbitrary cache files |
| "Maven build success means `java -cp` will always run." | You must pick the right scope, OS separator, and add project classes/JAR |
| "Maven Dependency Plugin is a built-in goal needing no download." | It is a plugin and must also resolve plugin artifacts |
| "A classpath file generated on machine A works verbatim on every machine." | Absolute paths and separators are environment-specific |

## 13. Self-Check Practice Exercises

**Exercise 1 — Finding a transitive dependency.** With the JUnit project in Section 3, run `mvn dependency:list` and `mvn dependency:tree`. Name one artifact appearing under `junit-jupiter` in the tree that is not directly declared in the project POM.

**Suggested answer:** for example `junit-jupiter-api` or `junit-jupiter-engine` from the resolved graph. `list` may display the same artifact yet does not reveal which branch pulled it in; `tree` shows the relationship.

**Exercise 2 — Selecting the runtime classpath.** You only want to run `vn.example.deps.App`, without running tests. Which classpath file generation command is appropriate, and why?

**Answer:** `mvn dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/dependency-classpath.txt`. It keeps Commons Lang (`compile` dependency needed at runtime) while excluding JUnit `test` scope under this filter.

**Exercise 3 — Running Java after generating the classpath.** Why might `java -cp "$DEPS_CP" vn.example.deps.App` fail to find the application's class?

**Answer:** the file generated by the goal contains only dependency paths, whereas `App.class` lives in `target/classes` or the primary JAR. You must combine the path to the project output using the OS-appropriate separator before invoking `java`.

**Exercise 4 — Finding conflicting versions.** Two dependencies lead to `x:y:1.0` and `x:y:2.0`. Which goal should be used first?

**Answer:** `dependency:tree` to locate the branches, optionally adding `-Dverbose` to see omitted nodes; then inspect `dependencyManagement` and the nearest-definition rule. `build-classpath` does not explain why a version won.

**Exercise 5 — Classpath results differ between CI and dev machine.** What are two causes that do not require editing Java source code?

**Suggested answer:** OS differences changing separators/paths; Maven settings/local repository or active profiles/parent versions differing, causing different artifacts to resolve. Cross-check effective POM, settings, and scopes before modifying dependencies.

## 14. Practical Checklist for Real Projects

1. Run inside the directory containing the right POM; verify `mvn --version` and the selected project.
2. Pin a Maven Dependency Plugin version suited to your environment (e.g., 3.11.0).
3. When you only want an **inventory**: use `dependency:list`, optionally with `includeScope` and `outputFile`.
4. When you want to **trace origins/conflicts**: use `dependency:tree`, filtering with `includes` and using `verbose` when needed.
5. When you want a **JAR path string**: use `dependency:build-classpath` with `-Dmdep.outputFile`; choose `includeScope=runtime` if only running the app.
6. If running Java outside Maven: add `target/classes` or the project JAR to `-cp`, quote paths, use `:` on Unix and `;` on Windows.
7. When versions differ from expectations: inspect parent, BOM, `dependencyManagement`, `scope`, `optional`, `exclusions`, and active profiles.
8. With a multi-module reactor: inspect the right module and avoid mixing outputs across projects.
9. If offline: ensure dependencies, plugins, and plugin dependencies are in the cache; `-o` does not download missing artifacts.
10. Verify with real builds/tests. All three goals aid **inspection/manual running**; they do not by themselves guarantee the application operates correctly, nor replace integration tests or dedicated SBOM tools.

## Official Documentation

- [Apache Maven Dependency Plugin — dependency:list](https://maven.apache.org/plugins/maven-dependency-plugin/list-mojo.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Dependency Plugin — dependency:build-classpath](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html)
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Apache Maven Dependency Plugin — Dependency Tree Output Formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
