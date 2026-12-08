# Using help:describe to Inspect Goals, Parameters, and Execution Requirements in Maven

## 1. Why Look Up Plugin Metadata?

When running Maven, steps such as compiling Java, testing, processing resources, packaging JARs, or deploying artifacts are carried out primarily through **plugin goals**. Each plugin has multiple goals, and each goal has its own **parameters**, default values, and execution requirements. Simply reading a goal name is not enough to know whether a flag is valid.

For example, you might want to:
- know whether `compiler:compile` accepts `<release>` or `<source>`, their value types, and how to pass them via `-D`;
- find which goals are provided by `maven-compiler-plugin`;
- know whether a goal requires a Maven project or dependency resolution;
- check if a goal has a default lifecycle phase, supports parallel builds, and is an aggregator;
- distinguish a "described goal" from a "goal Maven actually ran";
- explain discrepancies between the plugin version whose docs you are reading and the actual version in your project.

Maven Help Plugin provides the **`help:describe`** goal to inspect the description of a plugin or a single goal (Mojo). It reads metadata published by the plugin, including **goals, parameters, and execution requirements**. This is a lookup step before editing a POM or when investigating why a Maven command behaves unexpectedly.

> **Core rule:** running `help:describe` is **reading information**. It **does not execute the described goal**; to compile, run tests, or package, you must invoke the actual phase/goal in a separate command.

This lesson uses Maven 3.9.x, Maven Help Plugin 3.5.2, Maven Compiler Plugin 3.13.0, and Java 17 for concrete version numbers, though the lookup technique applies across many plugins.

## 2. Concepts to Distinguish Before Using `help:describe`

### 2.1. A Plugin Is an Artifact; a Goal Is an Operation Provided by the Plugin

A plugin has Maven coordinates, for example:

```text
groupId    = org.apache.maven.plugins
artifactId = maven-compiler-plugin
version    = 3.13.0
```

This plugin has goals such as `compiler:compile` (compiling main sources) and `compiler:testCompile` (compiling test sources). A goal is also called a **Mojo** (*Maven plain Old Java Object*) in the context of Maven plugin descriptors.

Syntax to invoke a goal directly by prefix:

```bash
mvn compiler:compile
```

Syntax pinning full coordinates:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
```

With the short prefix `compiler:compile`, Maven must resolve the plugin prefix and version from current configuration/metadata. Full coordinates are useful when reproducing an issue on an exact plugin version.

### 2.2. A Goal Is Not Synonymous with a Lifecycle Phase

`compile` is a **phase of the default build lifecycle**; `compiler:compile` is a **goal belonging to Compiler Plugin**.

```bash
mvn compile
```

asks Maven to run phases up to `compile`, including goals bound by lifecycle mapping and the POM to the appropriate phases. For a typical `packaging=jar` project, part of this step is `compiler:compile`.

Conversely:

```bash
mvn compiler:compile
```

invokes the compiler goal directly, without necessarily running all preceding phases as `mvn compile` does. If a project needs source/resource generation before compiling, results of the two approaches can differ.

**`help:describe` supports both directions of lookup:**
- `-Dcmd=compile`: asks about the **phase** and lifecycle mapping for the project/packaging.
- `-Dcmd=compiler:compile`: asks about the **plugin goal**.
- `-Dplugin=compiler -Dgoal=compile`: selects the exact goal inside a specific plugin.

### 2.3. Plugin Descriptor, Effective POM, and Runtime Are Three Different Sources

There are three separate questions:

1. **What can the goal do?** Check `help:describe` and goal documentation for the exact plugin version.
2. **What is the project configuring?** Check `help:effective-pom`, parent, profiles, `pluginManagement`, and `<build><plugins>`.
3. **What did the build actually do?** Check Maven execution logs, test reports, output files, and actual errors.

A plugin having a `release` parameter does not mean the project sets `release=17`; and a project setting `release=17` does not guarantee the current JDK is new enough to compile it. Do not use one tool as a substitute for all other evidence.

## 3. Complete `help:describe` Command and Its Own Parameters

Maven Help Plugin 3.5.2 provides the goal:

```text
org.apache.maven.plugins:maven-help-plugin:3.5.2:describe
```

Short invocation:

```bash
mvn help:describe -Dplugin=compiler
```

Full coordinates pinning the Help Plugin version:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=compiler
```

**Distinguish the two versions:** `maven-help-plugin:3.5.2` is **the tool doing the describing**, while `maven-compiler-plugin:3.13.0` is **the plugin being described**. Pinning both avoids misleading answers when multiple versions of a plugin coexist in the local repository.

### 3.1. Parameter Table for `help:describe`

| Parameter passed to describe goal | Meaning | Example |
| --- | --- | --- |
| `-Dplugin=...` | Identifies plugin by prefix, `groupId:artifactId`, or `groupId:artifactId:version` | `-Dplugin=compiler` |
| `-Dgoal=...` | Shows only one goal belonging to the specified plugin | `-Dgoal=compile` |
| `-Ddetail=true` | Shows detailed information, especially parameters and requirements | `-Ddetail=true` |
| `-Dminimal=true` | Requests a more concise report | `-Dminimal=true` |
| `-Dcmd=...` | Describes a Maven command: phase, lifecycle, or goal | `-Dcmd=compile` |
| `-DgroupId=...` | GroupId of the plugin, used together with artifactId | `-DgroupId=org.apache.maven.plugins` |
| `-DartifactId=...` | ArtifactId of the plugin, used together with groupId | `-DartifactId=maven-compiler-plugin` |
| `-Dversion=...` | Version of the plugin to describe when specifying groupId/artifactId separately | `-Dversion=3.13.0` |
| `-Doutput=...` | Writes description output to a UTF-8 file instead of console stdout | `-Doutput=compiler-describe.txt` |

You do not need to supply both `-Dplugin` and `-DgroupId/-DartifactId/-Dversion` at the same time. Pick **one clear way to identify the plugin**.

The names `plugin`, `goal`, `detail`, and `cmd` are **parameters of Maven Help Plugin's describe goal**. They are not parameters like `release`, `fork`, or `outputDirectory` of Compiler Plugin. Do not confuse **the describing tool** with **the described goal**.

### 3.2. Three Ways to Look Up the Same Plugin

**Short prefix form:**

```bash
mvn help:describe -Dplugin=compiler
```

Quick and convenient, though it may pick a plugin version depending on project/prefix resolution. Do not treat the output as evidence for a specific version without checking the header of the output.

**Separate group/artifact/version fields:**

```bash
mvn help:describe -DgroupId=org.apache.maven.plugins -DartifactId=maven-compiler-plugin -Dversion=3.13.0
```

Suitable when plugin coordinates are already known.

**Pinning both plugin versions and selecting a goal:**

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true
```

This is the main command of the lesson. Quoting `"-Dplugin=..."` works on Linux/macOS and avoids argument-parsing quirks in PowerShell. This command **describes** `compiler:compile` at version 3.13.0 without performing compilation.

## 4. Reading from Plugin Overview Down to a Specific Goal

### Step 1: View all goals

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0"
```

The output displays plugin identity, goal prefix, description, and the goals published by the descriptor. Key takeaway: which plugin, which version, and **which goals actually exist**. A plugin may have several goals without all of them running in every lifecycle.

### Step 2: Narrow down to the exact goal

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile
```

This avoids reading metadata for the entire plugin when you only need `compile`. To describe the test compilation goal, replace `-Dgoal=compile` with `-Dgoal=testCompile`; the two goals are related, yet their requirements, source roots, and outputs differ.

### Step 3: Enable details

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true
```

Depending on the descriptor and tool version, detailed output can show:
- goal name and description;
- attributes such as **requires project**, **requires dependency resolution**, **default phase**, **thread-safe**, and **aggregator** when declared;
- list of **parameters**, types, required/default values, user properties;
- `Since` metadata indicating when a parameter was introduced, and other info published by the plugin.

**Do not expect every plugin version to print identical labels.** Rely on the meaning of each field rather than copying an "exact output" block from an old version as a rigid template.

### Step 4: Find the right configuration location

If you see that Compiler Plugin's `release` parameter supports user property `maven.compiler.release`, you can pick one of the POM configuration options:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

or plugin configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

These are **two separate XML snippets**, not two complete POMs. Use a single clear configuration source in hands-on examples to avoid precedence confusion. User properties also usually allow running `mvn -Dmaven.compiler.release=17 compile`.

## 5. How to Read Each Parameter Field: Do Not Guess from Names

### 5.1. Parameter Name and XML Element

The parameter name is the starting point for writing the goal's `<configuration>`. For instance, `release` is written as:

```xml
<configuration>
    <release>17</release>
</configuration>
```

However, not all parameters take a single string; lists/maps/files/booleans have different structures. Check **Parameter Details** and examples for the **exact plugin version** when configuring nested elements.

### 5.2. What Does Type Mean?

Common table:

| Type in metadata | How to interpret |
| --- | --- |
| `String` | String value; may still need to match a valid set of values |
| `boolean` | true/false |
| `File` | File or directory path |
| `List<String>` | Multiple string items, requiring the exact XML nesting expected by the plugin |
| `int` or other numeric | Numeric value; may have valid range constraints |
| `Map` / object | Complex structure; check documentation |

Type **does not mean the plugin validates every value before the build**. For example, a `String`-typed parameter does not accept any arbitrary string semantically; `release=banana` is still invalid for compiling Java.

### 5.3. Required Does Not Mean You Must Pass `-D`

A parameter can be marked `Required: Yes` yet have a **Default** resolved from the Maven model. For example, `outputDirectory` of the compiler goal can use an expression from the project. That means the goal needs a value after Maven evaluates configuration—**not** that you must pass `-DoutputDirectory` on every run.

Values can come from:
- default values in the descriptor;
- `project.build.outputDirectory` or the Maven project model;
- `<configuration>` in the POM/parent/plugin execution;
- profiles/user properties and other sources per Maven rules.

Conversely, `Required: No` does not guarantee the goal always runs in any environment without parameters. It may still require input files, a JDK, or external services.

### 5.4. Default: Constant or Expression to Resolve

Metadata can specify a default expression, such as:

```text
Parameter: outputDirectory
Default: ${project.build.outputDirectory}
```

This is a **paraphrase of metadata fields**, not a claim that `help:describe` always prints those exact two lines. Maven still has to interpolate `${project.build.outputDirectory}` in the real POM context (for standard JAR projects, typically resolving to `target/classes`).

**Default is not necessarily the final value.** If the POM overrides the output directory or plugin configuration, the effective runtime value when the goal runs may differ.

### 5.5. User Property: Exact Name After `-D`

Compiler Plugin's `compile` goal publishes parameter `release` with user property `maven.compiler.release`. Thus you can run:

```bash
mvn -Dmaven.compiler.release=17 compile
```

**Do not assume `-Drelease=17` also works.** For CLI configuration, use the exact **User Property** published by the plugin. Some parameters have no standalone user property; in those cases configure them in the POM/plugin rather than inventing CLI flags.

### 5.6. Since, Deprecated, and Plugin Version

If a parameter lists a `Since` field, verify that your plugin version supports it. If a parameter is marked deprecated, read the explanation/replacement. Newer Compiler Plugin doc pages may describe parameters absent from 3.13.0; always **pin the version in `help:describe`** and prefer version-matched documentation.

When upgrading a plugin version, review plugin requirements (Maven/JDK), changed parameters, and compatibility before adopting new features.

## 6. Execution Requirements of a Goal: Reading and Understanding Properly

This is the second central part of the topic alongside parameters.

### 6.1. Requires a Maven Project

If metadata states `Requires a Maven project to be executed`, the goal needs a POM/project context. `compiler:compile` has this requirement.

Do not run `compiler:compile` in an empty directory expecting Maven to hunt down every `.java` file on your machine. The compiler goal also needs source roots, output directories, and project context.

**Some Maven Help Plugin goals** can look up metadata without a project, yet that **does not mean** the goal being described also requires no project.

### 6.2. Requires Dependency Resolution

The `compiler:compile` goal requires resolving project dependencies in the `compile` scope before executing compilation. That means Maven must obtain the JARs needed for the compile classpath, if the project declares any.

Consequences:
- an unreachable repository or bad dependency coordinates can fail the build before compilation begins;
- "scope compile" does not make the plugin itself a compile dependency of the application;
- a Maven plugin has its own **plugin classpath**, while the application has its own **project dependency graph**;
- other goals may require `test` scope or different resolution, so do not assume all goals behave like the compiler goal.

`help:describe` shows resolution requirements; to see **which specific dependencies are chosen**, run `dependency:tree`.

### 6.3. Default Lifecycle Phase Does Not Prove Automatic Execution in Every Project

Compiler goal metadata may state a default phase of `compile`. However, **a goal having a default phase** and **a packaging lifecycle mapping binding that goal** are related but distinct concepts.

For a standard `packaging=jar` project, `mvn compile` invokes the compiler goal via the mapping. For `packaging=pom` or custom packagings, mappings and executions can differ.

Therefore use:
- `help:describe -Dcmd=compile` to inspect phase information in the project's context;
- `help:effective-pom` to inspect plugin executions;
- Maven logs to verify exactly which goals ran in a build.

### 6.4. Thread-Safe Is Information About the Goal, Not a System-Wide Guarantee

Maven Compiler Plugin's `compile` goal is described as thread-safe and supports parallel builds. This helps Maven manage the reactor with `-T`, yet **it does not mean** other goals, custom scripts, annotation processors, or external resources in the same build are thread-safe.

A goal not marked thread-safe can trigger warnings in parallel builds. Do not enable `-T` solely because the compiler goal has positive metadata. Evaluate the entire lifecycle and dependency graph.

### 6.5. Aggregator Is Not an Aggregator POM

A plugin goal can be marked **aggregator**. Help Plugin's `help:describe` is published as an aggregator goal; that goal has reactor-wide aggregation semantics. Meanwhile, an **aggregator POM** is a POM with `<modules>`.

Do not confuse:
- `aggregator=true` in a plugin descriptor;
- `<packaging>pom</packaging>` and `<modules>` in a project;
- `requiresProject=true`;
- `threadSafe=true`.

These are separate attributes. An aggregator goal does not mean it compiles every module like `mvn compile`.

### 6.6. Metadata Does Not Cover All External Prerequisites

`help:describe` cannot verify external prerequisites outside Maven:
- JDK/toolchains must have compatible versions;
- deploy goals may require repository credentials/permissions;
- integration tests may need containers/services/databases;
- file-processing goals may require input paths to exist;
- CI environments may lack variables or write permissions.

**Reading requirements is a first step, not a substitute for running tests.** For specialized plugins, always read version-specific plugin docs and verify the real environment.

## 7. `-Dcmd` Helps Distinguish Phases, Lifecycles, and Plugin Goals

### 7.1. Describing the `compile` Phase

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dcmd=compile
```

This command asks for a description of the `compile` phase in the project/packaging context. It can display the lifecycle and mapped goals; **it does not run the compiler**.

### 7.2. Describing the `compiler:compile` Goal

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dcmd=compiler:compile" -Ddetail=true
```

This queries a Maven goal using command syntax. When you want tighter control over the Compiler Plugin version, use `-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile` as shown in Section 3.

### 7.3. Describing the `clean` Lifecycle

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dcmd=clean
```

Maven can explain the clean lifecycle with `pre-clean`, `clean`, and `post-clean`. The command above **does not delete** `target`. The executing command is:

```bash
mvn clean
```

Those are two completely different actions. Do not confuse using Help Plugin with running a lifecycle merely because both contain the word `clean`.

### 7.4. Reading the Parameters of `help:describe` Itself

`help:describe` is itself a goal, so it also has metadata. Run:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:help -Ddetail=true -Dgoal=describe
```

The `help:help` goal (invoked here by full coordinates) documents parameters for goals **inside Help Plugin**. When the target is inspecting Compiler Plugin, use `help:describe` with `-Dplugin=compiler`.

Some plugins also provide their own `plugin-prefix:help` goal, though you should not assume every plugin supports an identical help goal. `help:describe` is the general mechanism for inspecting plugin descriptors.

## 8. Complete Hands-On Lab: Maven 3.9.x + Java 17

We create a simple project with a `pom.xml` and a Java class. The goal is not just Hello World, but clearly seeing the difference between **describing a goal**, **running the compile phase**, and **running compiled code**.

### 8.1. Directory Structure

```text
describe-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── describe/
                        └── App.java
```

Open a terminal in `describe-lab`. Requires Maven 3.9.x and JDK 17+, with repository access to download plugins on the first run.

### 8.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>describe-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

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

Explanation:
- `packaging=jar` selects standard lifecycle mappings.
- `maven.compiler.release=17` requests compilation targeting Java 17 when supported by the JDK.
- `maven-compiler-plugin:3.13.0` pins the exact version matching the goal we will inspect.
- No external libraries are needed because the code uses the JDK.
- This POM **does not execute compilation by itself** when you run `help:describe`; it simply provides the project context for Maven commands.

### 8.3. File `src/main/java/com/example/describe/App.java`

```java
package com.example.describe;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, Maven help:describe!");
    }
}
```

This is a complete Java 17 class with `main(String[] args)`. The source path matches the package and class name. After successful compilation, bytecode normally resides under `target/classes/com/example/describe/App.class`.

### 8.4. Step 1 — Check Which Maven and Java Versions Are Running

```bash
mvn -version
```

If Maven is running on JDK 11 while the POM requests `release=17`, the compiler may fail because that JDK does not support that target, unless a toolchain or custom compiler is configured. **That is a compile-environment error, not a `help:describe` error.**

### 8.5. Step 2 — Describe Compiler Plugin Without Compiling Yet

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true
```

Look for information like:

| Item to look for | Meaning |
| --- | --- |
| `maven-compiler-plugin:3.13.0` | Exact plugin version being described |
| `compile` | Goal being described |
| Requires project | Yes, the goal requires a Maven project |
| Requires dependency resolution | Scope `compile` |
| Default phase | `compile` |
| Thread-safe | Goal declares support for parallel execution |
| `release` | Parameter of the compiler goal |
| `maven.compiler.release` | User property for the `release` parameter |
| `outputDirectory` | Where compiled class output is written, usually from the project model |

This is an **expected metadata interpretation table**, not a verbatim copy of logs. Display formatting depends on Help Plugin and the Compiler Plugin descriptor/version.

**Note:** even if the describe command succeeds, it **does not produce** `App.class`. If `target/classes` already exists from a previous build, distinguish old data from the result of the current operation.

### 8.6. Step 3 — Compare Phase and Goal

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dcmd=compile
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dcmd=compiler:compile" -Ddetail=true
```

The first command queries the **`compile` phase**; the second queries the **`compiler:compile` goal**. Both are lookup commands; neither replaces `mvn compile`.

### 8.7. Step 4 — Actually Compile

```bash
mvn clean compile
```

Maven runs the clean lifecycle and the default lifecycle up to `compile`; in this example, the compiler compiles `App.java` and creates `target/classes/com/example/describe/App.class` on a successful build.

### 8.8. Step 5 — Run Java and Observe Exact stdout

```bash
java -cp target/classes com.example.describe.App
```

**Stdout from the Java command alone:**

```text
Hello, Maven help:describe!
```

Logs from `mvn clean compile` can vary depending on Maven/JDK/cache and repository state. **The line above is not the full stdout of Maven**; it is the direct output of `System.out.println` in Java.

### 8.9. Step 6 — Use the Exact User Property Name

Metadata for `release` exposes user property `maven.compiler.release`. You can run:

```bash
mvn -Dmaven.compiler.release=17 clean compile
```

In the POM above, the property is already 17, so this example produces no visible difference; it illustrates **using the right user property name**. Never use `-Drelease=17` merely because the parameter is named `release`.

If you change release to 21 on JDK 17, you may encounter `release version 21 not supported`. Do not treat that as a contradiction in Help Plugin: describing metadata does not guarantee your installed compiler/JDK supports that target.

## 9. Saving Descriptions to a File and Checking Effective Configuration

### 9.1. Using `-Doutput`

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true -Doutput=compiler-describe.txt
```

`-Doutput` instructs Help Plugin to write the description to `compiler-describe.txt` in UTF-8. That file is a **documentation output of Help Plugin**, not a source/build artifact of Compiler Plugin. If the plugin does not print the long description to the console when `-Doutput` is set, open the specified file.

### 9.2. Inspecting the Effective POM

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

`help:effective-pom` shows the POM after parent/profile/interpolation and relevant build configuration. In the example, look for `maven-compiler-plugin` version `3.13.0` and property `maven.compiler.release`.

Comparison:
- **`help:describe`:** what does the goal support, and what parameters/requirements exist?
- **`help:effective-pom`:** what has the project configured/inherited for versions/plugins/values?
- **`mvn -X compile`:** how did Maven actually select plugin/execution configurations? Debug logs are very long and can expose infrastructure info, so redact before sharing.

### 9.3. Described Plugin Version Differs from Executed Plugin Version

You can run `help:describe` on Compiler Plugin 3.13.0 even if your project actually runs a different version. Therefore:
1. Obtain the actual version from `help:effective-pom` or Maven build logs.
2. Pass **that exact version** in `-Dplugin=groupId:artifactId:version`.
3. If a guide suggests a new option, verify the option already exists in the version you are running.

`mvn -version` only reports Maven/JDK; it does not report the compiler plugin version.

## 10. POM Plugin Executions Differ from Goal Metadata

In a POM, a plugin can be configured at the plugin level or per execution:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <executions>
        <execution>
            <id>extra-compile</id>
            <phase>compile</phase>
            <goals>
                <goal>compile</goal>
            </goals>
            <configuration>
                <showWarnings>true</showWarnings>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is an **illustrative execution structure snippet**; do not paste it into the runnable POM in Section 8. With default `packaging=jar`, the compiler goal is already mapped to the compile phase; adding another execution can trigger compilation an extra time.

`help:describe` can show which goal and User Property `showWarnings` belongs to, yet it **does not automatically tell you how all executions merge in your project**. Inspect `help:effective-pom` and lifecycle logs to see how many times a goal runs.

### 10.1. A Goal Can Have a Default Phase Yet Still Not Be Automatically Bound

The default phase in the descriptor is **goal metadata**. When Maven runs a goal depends on packaging lifecycle mappings and `<execution>` elements in the POM. Therefore, when running `mvn verify`, do not read a plugin's default phase and assume it is definitely present in every project.

### 10.2. Goals Within the Same Plugin Can Have Different Metadata

`compiler:compile` and `compiler:testCompile` are both Compiler Plugin goals, yet they handle different source roots, dependencies, and outputs. If configuring the test compiler, describe it separately:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=testCompile -Ddetail=true
```

Do not take `compile`'s parameter list and assume `testCompile` is completely identical. For plugins with multiple goals, always record **both plugin GAV and specific goal** in docs/issues.

## 11. Common Errors When Using `help:describe`

| Symptom | How to check and resolve |
| --- | --- |
| `No plugin found for prefix 'compiler'` | Prefix resolution could not locate plugin; try full GAV |
| `Plugin ... could not be resolved` | Check GAV/version, repository, mirror, proxy, credentials, offline/cache |
| Description is too brief | Add `-Dgoal=... -Ddetail=true` |
| Output is too long | Target a specific goal with `-Dgoal=...`; avoid describing the whole plugin |
| Passed only `-Dgoal=compile` | `-Dplugin` is needed so Maven knows which plugin owns `compile` |
| Confused `-Dcmd=compile` and `-Dgoal=compile` | `cmd` describes phase/command; `goal` describes a goal in a selected plugin |
| Described 3.13.0 but build uses another version | Check effective POM, pluginManagement, parent, and Maven logs |
| `-Dmaven.compiler.release=17` still fails target check | Check JDK/toolchains and running plugin version |
| `-Drelease=17` has no effect | Must use the right User Property, e.g., `maven.compiler.release` |
| Required: Yes even without passing `-D` | Parameter may have a default expression or model injection |
| Described `outputDirectory` differs from build path | Project may override outputDirectory or plugin configuration |
| `help:describe` succeeds yet no `.class` exists | Expected: describe **does not execute** `compiler:compile` |
| Direct goal invocation differs from phase invocation | `mvn compiler:compile` is not equivalent to all steps of `mvn compile` |
| `-Doutput=...` prints no description in terminal | Output was written to the file |
| PowerShell `-D...` causes parse errors | Quote the full argument like `"-Dplugin=..."` |
| Shows thread-safe yet `-T` still warns | Other plugins/goals in the build may not be thread-safe |
| New plugin docs list a parameter not shown by describe | You are running an older plugin version; match versions |
| Multi-module project context is unclear | Use `-f path/to/pom.xml` when needed and check aggregator/phase |
| `help:effective-pom` omits plugin default parameters | Effective POM is not a copy of the plugin descriptor; use both |
| Network error while describing without building | `help:describe` may need to download Help Plugin or the described plugin's metadata |

### 11.1. Why Can `help:describe` Fail in Offline Mode?

`help:describe` does not execute Compiler Plugin, yet it still needs to **resolve Help Plugin and metadata for the described plugin**. If required artifacts are absent from the local repository, running offline `-o` can fail. This is a resolution/cache issue, not missing Java sources.

Check network, mirrors/proxies/repositories, plugin versions, and settings; if deeper debugging is needed, run `mvn -e` or `-X` selectively. Do not share raw logs containing credentials, internal paths, or tokens.

### 11.2. Do Not Rely on Partial Output to Conclude a Goal Is Safe

Goal metadata showing `threadSafe=true` does not mean every plugin in the reactor is thread-safe. `Required: No` does not mean the goal needs no JDK, files, or services. `Default phase=compile` does not mean every `pom`-packaged project will compile code.

Always combine:
1. Goal metadata from `help:describe`.
2. Project configuration from `help:effective-pom`.
3. Version-matched plugin docs.
4. Actual Maven execution and representative tests.

## 12. Practical Workflow When Reading an Unfamiliar Plugin Goal

1. **Record the exact plugin GAV and goal from the error log or POM.** Do not rely solely on prefix names.
2. **Inspect the plugin overview** using `help:describe -Dplugin=groupId:artifactId:version`.
3. **Inspect the goal in detail** using `-Dgoal=... -Ddetail=true`.
4. **Note key parameters**: Name, Type, Required, Default, User Property, Since, deprecated if any.
5. **Note execution requirements**: Requires Project, Requires Dependency Resolution, Default Phase, Thread-safe, Aggregator if published.
6. **Read the effective POM** of the right module to locate applied configs and executions.
7. **Test one small change** using the right CLI user property or documented plugin configuration.
8. **Run the actual lifecycle/goal**, checking class outputs, test reports, and application behavior.
9. **Document the rationale and versions** so teammates/CI can reproduce the outcome.

For specialized plugins requiring databases, Docker, network, or deploy credentials, add a step checking external prerequisites in plugin docs. Do not use Help Plugin to verify the status of those services.

## 13. Self-Assessment Exercises

**Exercise 1:** Which command inspects metadata and which executes?

```bash
mvn help:describe -Dplugin=compiler -Dgoal=compile -Ddetail=true
mvn compile
```

Answer: the first **describes**; the second **executes the lifecycle up to compile**.

**Exercise 2:** You see parameter `release` has User Property `maven.compiler.release`. To set Java 17, should you use `-Drelease=17` or `-Dmaven.compiler.release=17`? Answer: **`-Dmaven.compiler.release=17`**.

**Exercise 3:** Parameter `outputDirectory` is marked required yet has a default expression from the project. Must you enter `-DoutputDirectory` every time? **No**, Maven can compute the value from the model/config.

**Exercise 4:** What does `-Dcmd=compile` ask about? **A phase**. What does `-Dcmd=compiler:compile` ask about? **A plugin goal**.

**Exercise 5:** Goal `compiler:compile` requires dependency resolution for scope `compile`. Does that mean Maven puts every JAR in `~/.m2` on the classpath? **No**; only dependencies resolved by the project for the appropriate scope.

**Exercise 6:** Does a thread-safe goal guarantee every custom script in the build is safe with `mvn -T 4`? **No**.

**Exercise 7:** `help:describe` describes Compiler Plugin version 3.13.0, while build logs show 3.12.1. Does the description reliably reflect the executing plugin? **No**; describe the exact active version.

**Exercise 8:** Run `-Dgoal=testCompile -Ddetail=true` for the same Compiler Plugin 3.13.0. Compare source roots, dependency resolution, and outputs with `compile`. Why should you not copy configuration between the two goals without checking?

## 14. Checklist Before Changing Plugin Configuration

- [ ] Know the exact **plugin `groupId:artifactId:version`** and goal.
- [ ] Invoked `help:describe` with `-Dgoal=... -Ddetail=true`.
- [ ] Distinguished Name, Type, Required, Default, User Property, and Since for parameters.
- [ ] Checked Requires Project, dependency resolution, phase, thread-safe, and aggregator if published by the plugin.
- [ ] Cross-checked `help:effective-pom` in the exact module.
- [ ] Used the exact `-Duser.property` name rather than guessing from XML names.
- [ ] Distinguished **describing a goal** from **executing a goal or lifecycle phase**.
- [ ] Verified Maven/JDK/toolchains and artifact resolution.
- [ ] Ran actual build/tests after changing configuration.
- [ ] Redacted sensitive data before sharing logs or output files.

**Key takeaway:** `help:describe` answers "**What parameters, defaults, and execution requirements does this goal have?**" `help:effective-pom` answers "**What did the project configure?**" Running Maven and tests answers "**What does the build actually do?**" Knowing how to use all three prevents guessing wrong plugin parameters, lifecycle bindings, and execution requirements.

### Official Apache Maven Documentation

- [Maven Help Plugin — help:describe and its parameters](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
- [Maven Help Plugin — Configuring Describe Goal](https://maven.apache.org/plugins/maven-help-plugin/examples/describe-configuration.html)
- [Maven Help Plugin — Usage](https://maven.apache.org/plugins/maven-help-plugin/usage.html)
- [Maven Compiler Plugin — compiler:compile goal](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
