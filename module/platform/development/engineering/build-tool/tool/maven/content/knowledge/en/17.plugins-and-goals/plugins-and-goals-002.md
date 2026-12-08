# Mojo, Goal, and Plugin Descriptor in the Maven Execution Model

When running `mvn compile`, Maven does not inherently have a built-in Java method named `compile` for every project. Maven determines the **goals** to execute from the lifecycle and POM configuration, locates the plugin providing each goal, reads metadata to identify the **Mojo** implementing that goal, configures parameters, and then invokes the execution code. The key to this mechanism is the **plugin descriptor** inside the plugin JAR.

This lesson clarifies four concepts:

- **Plugin:** a Maven artifact containing a set of build capabilities, such as `maven-compiler-plugin` or a custom plugin written by your team.
- **Goal:** a named operation published by a plugin, such as `compiler:compile`, `surefire:test`, or `help:describe`. A plugin can have multiple goals.
- **Mojo:** the class/object implementing a goal. For Java plugins targeting Maven 3, the class typically extends `AbstractMojo`, declares `@Mojo`, and implements the `execute()` method.
- **Plugin descriptor:** the `META-INF/maven/plugin.xml` metadata inside the plugin JAR, describing goals, implementations, parameters, and execution requirements so Maven knows how to instantiate and invoke the Mojo.

```text
            mvn validate / mvn plugin:goal
                         |
                         v
               Effective POM + CLI
                         |
                         v
        Lifecycle phase + <executions>
                         |
                         v
              Maven execution plan
                         |
                         v
       Plugin artifact + plugin realm
                         |
                         v
     META-INF/maven/plugin.xml descriptor
                         |
                         v
          Goal -> Mojo implementation
                         |
                         v
      Parameter injection -> execute()
                         |
                         v
            Maven logs / results
```

This is a conceptual diagram, **not a mandatory internal method order** for every Maven version. Artifact resolution, plugin configuration, dependency collection/resolution, and execution can involve multiple Maven Core components.

This lesson focuses on **Maven 3.x, Java 17+, and Maven Plugin Tools Java annotations**. Maven 4 introduces new APIs and descriptors, so the details about descriptor structure and plugin classes below correspond to standard Java plugin development in Maven 3.

## 1. Distinguishing Plugin, Goal, Phase, Mojo, and Execution

| Term | Example | Role |
| --- | --- | --- |
| Plugin | `org.apache.maven.plugins:maven-compiler-plugin` | Artifact providing build capabilities. |
| Goal | `compiler:compile` | Operation name published by a plugin. |
| Mojo | Java class implementing the `compile` goal | Actual logic invoked by Maven. |
| Lifecycle | `default`, `clean`, `site` | Sequence of phases organizing a build. |
| Phase | `validate`, `compile`, `test`, `package` | Lifecycle milestone, not a Java class. |
| Execution | `<execution>` binding a goal to a phase | Configuration of one goal run in the build plan. |
| Descriptor | `META-INF/maven/plugin.xml` | Maps goal names to implementations and metadata. |
| Project POM | `pom.xml` | Declares project, plugins, dependencies, executions. |

Example:

```bash
mvn compile
```

This requests running the `compile` phase of the default lifecycle, including the required phases preceding it. Depending on packaging and the POM, Maven invokes the corresponding goals.

Meanwhile:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile
```

invokes **one specific goal** of the plugin by full coordinates. This command does not equate to running the entire lifecycle up to `compile`; if the project needs outputs produced by earlier phases, running the goal standalone may miss inputs.

The shorthand form:

```bash
mvn compiler:compile
```

uses `compiler` as a **plugin prefix**. Maven must resolve the prefix to an actual plugin based on configuration and repository metadata. In scripts/CI, the full GAV form is usually clearer.

**Conclusion:** a goal is not a phase; a Mojo is not a goal name; one phase can run multiple goals and one goal can have multiple executions.

## 2. A Plugin Is a Maven Artifact, Not an Application Java Dependency

A plugin has Maven coordinates `groupId:artifactId:version`, resolved from a local repository, remote repository, or configured mirror.

Examples:

```text
org.apache.maven.plugins:maven-compiler-plugin:3.14.1
org.apache.maven.plugins:maven-jar-plugin:3.4.2
org.apache.maven.plugins:maven-help-plugin:3.5.2
```

These version numbers are **specific versions for learning**, not claims of the latest releases.

In the POM:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
        </plugin>
    </plugins>
</build>
```

This is a **build plugin** configuration, not a dependency that application code can automatically `import`. Project dependencies live in `<dependencies>`, whereas dependencies needed to run a plugin are resolved by Maven into a separate **plugin realm**.

```text
Project classpath:                Plugin class realm:
  my-app                            maven-compiler-plugin
    └── application-api.jar          └── supporting-plugin-library.jar
```

A dependency in the project's `dependencyManagement` **does not automatically control every internal dependency of a plugin**. If an error occurs during plugin initialization, inspect the plugin version, plugin repositories, plugin dependencies, and the JVM running Maven rather than looking only at the application's dependency tree.

## 3. How a Goal Appears in a Build

There are two main ways a goal is used.

### 3.1. Direct Goal Invocation

```text
mvn groupId:artifactId:version:goal
mvn plugin-prefix:goal
```

Examples:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe
mvn help:describe
```

To use a short prefix for a custom/private team plugin, Maven may need `pluginGroups` and prefix metadata. If Maven reports "No plugin found for prefix", try the full GAV form before concluding the plugin does not exist.

### 3.2. Binding a Goal to a Lifecycle Phase

The following snippet belongs only inside a POM that already has `<project>`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.example.training</groupId>
            <artifactId>greeting-maven-plugin</artifactId>
            <version>1.0.0</version>
            <executions>
                <execution>
                    <id>greet-on-validate</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>greet</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

When the project runs `mvn validate`, Maven recognizes it needs to invoke the `greet` goal at the `validate` phase. Merely declaring the plugin in `<plugins>` **without an execution or suitable binding** does not cause Maven to run all of the plugin's goals automatically.

`<id>` is the name of an execution, `<goal>` is the operation name, and `<phase>` is where it is bound. Do not treat `<id>` as a Java class name or goal name.

## 4. Mojo Is the Execution Entry Point for a Goal

A typical Java Mojo:

- Extends `org.apache.maven.plugin.AbstractMojo` or implements the appropriate `Mojo` interface.
- Is annotated with `@Mojo(name = "...")` so Plugin Tools generates metadata.
- Implements `execute()`.
- Receives parameters via `@Parameter`.
- Logs via `getLog()`.
- Uses appropriate Maven exceptions to report failures.

A minimal, valid Java class:

```java
package org.example.training.mojo;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;

@Mojo(name = "ping")
public final class PingMojo extends AbstractMojo {
    @Override
    public void execute() throws MojoExecutionException {
        getLog().info("Ping from Maven Mojo");
    }
}
```

This is a **standalone Java Mojo class**, not yet a complete Maven plugin. It has no `main()` to run via `java PingMojo`, and Maven cannot discover the goal if you merely place the `.class` file into a plain JAR without a descriptor.

When the goal is invoked, the **message content** is:

```text
Ping from Maven Mojo
```

Maven logging may add `[INFO]` and other lines; thus this is not the entirety of Maven's stdout.

Two common exceptions:
- `MojoExecutionException`: the goal could not complete due to an execution/technical failure.
- `MojoFailureException`: the goal's check failed under an expected business/validation condition, such as a quality rule not being met.

Exceptions fail the build via Maven's mechanism; you should not rely on business log strings as the sole proof that a job succeeded.

## 5. Plugin Descriptor: The Metadata Maven Reads to Know Goals

A Maven 3 Java plugin typically packages:

```text
greeting-maven-plugin-1.0.0.jar
├── META-INF/
│   └── maven/
│       └── plugin.xml
└── org/example/training/mojo/
    └── GreetMojo.class
```

A real JAR can also contain a manifest, POM metadata, and resources. The diagram above highlights only two components.

The plugin descriptor `META-INF/maven/plugin.xml` contains:

| Metadata | Meaning |
| --- | --- |
| `groupId`, `artifactId`, `version` | Identity of the plugin. |
| `goalPrefix` | Prefix supporting `prefix:goal` syntax. |
| `mojos` | List of published Mojos/goals. |
| `goal` | Goal name invoked by users. |
| `implementation` | Implementation class name, e.g., `org.example.training.mojo.GreetMojo`. |
| `phase` | Default lifecycle phase if declared by the Mojo. |
| `parameters` | Parameter names, types, required flags, and descriptions. |
| `configuration` | Default values / parameter injection representation in the descriptor. |
| `requiresProject` | Whether the goal requires a Maven project. |
| `requiresDependencyResolution` | Project dependency scope that must be resolved before the goal runs. |
| `aggregator`, `threadSafe` | Information about reactor scope and parallel execution capability. |

A **heavily abbreviated** descriptor snippet for learning:

```xml
<plugin>
    <groupId>org.example.training</groupId>
    <artifactId>greeting-maven-plugin</artifactId>
    <version>1.0.0</version>
    <goalPrefix>greeting</goalPrefix>
    <mojos>
        <mojo>
            <goal>greet</goal>
            <implementation>org.example.training.mojo.GreetMojo</implementation>
            <phase>validate</phase>
            <parameters>
                <parameter>
                    <name>name</name>
                    <type>java.lang.String</type>
                </parameter>
            </parameters>
        </mojo>
    </mojos>
</plugin>
```

This is **not a complete Maven descriptor to copy and use as production metadata**. Plugin Tools generates all sections matching Mojo annotations and the POM for the specific tooling version, including default configuration. Never edit the generated file in `target`; edit the source annotations and rebuild.

### 5.1. Distinguishing Three Commonly Confused Files

| File | Typical location | Purpose |
| --- | --- | --- |
| `pom.xml` | Project/plugin root and artifact POM in repository | Coordinates, dependencies, packaging, build config. |
| `META-INF/maven/plugin.xml` | Inside the plugin JAR | Maps goals → Mojo classes, parameters, and execution requirements. |
| `maven-metadata.xml` | Repository layout | Version metadata, plugin prefix, and relevant resolution data. |

`pom.xml` does not replace `plugin.xml`. Maven can resolve the plugin JAR by GAV yet still fail if the descriptor is missing or the goal is absent from the descriptor.

## 6. How Does Plugin Tools Turn Annotations into a Descriptor?

When you write:

```java
@Mojo(
    name = "greet",
    defaultPhase = LifecyclePhase.VALIDATE,
    threadSafe = true
)
```

Plugin Tools understands this class publishes the `greet` goal with default phase metadata `validate` and is marked thread-safe by the author.

When you write:

```java
@Parameter(property = "greet.name", defaultValue = "Maven")
private String name;
```

Plugin Tools records metadata about parameter `name`, its default value, and its user property in the descriptor.

**Important point:** `defaultPhase=VALIDATE` **does not automatically activate the goal** in every project merely because the plugin is listed in `<plugins>`. It can act as the default phase when a project declares an execution without specifying a phase; for clarity and easy verification in learning and operations, bind `<phase>validate</phase>` explicitly in the POM.

Likewise, `threadSafe=true` does not inherently make code safe: a class writing to a shared file, using static mutable state, or calling concurrency-unsafe APIs can still suffer race conditions in a Maven parallel build.

### 6.1. The Descriptor-Generating Goal Is `plugin:descriptor`

**Maven Plugin Plugin** (artifact `org.apache.maven.plugins:maven-plugin-plugin`) provides the **`plugin:descriptor`** goal to generate the descriptor. Documentation for Plugin Plugin 3.16.0 states this goal has a default phase of `process-classes`, after Java classes have been compiled. With `maven-plugin` packaging, Maven has lifecycle bindings to generate the descriptor and package the plugin artifact.

Usually you only need to run:

```bash
mvn package
```

inside a properly configured plugin project, then inspect `target/classes/META-INF/maven/plugin.xml` and the matching entry inside the JAR. You can invoke `plugin:descriptor` individually for diagnostics, but with annotation-based Mojos, invoking the goal too early before required classes are compiled may fail to collect accurate metadata.

**Do not confuse the `plugin:descriptor` goal with the descriptor file**: the goal is the operation that generates the file, while `META-INF/maven/plugin.xml` is the metadata artifact.

## 7. Java 17 Lab: Building Your Own Maven Plugin and Invoking a Goal

The lab consists of two projects:
- `greeting-maven-plugin`: builds the plugin JAR, `GreetMojo` class, and descriptor.
- `demo-consumer`: uses the installed plugin and binds the `greet` goal to `validate`.

Prerequisites: JDK 17+, a Maven 3.x version compatible with the listed plugins, and network access to repositories or a full artifact cache. The example uses `maven-plugin-api:3.9.16`, `maven-plugin-annotations:3.16.0`, `maven-plugin-plugin:3.16.0`, and `maven-compiler-plugin:3.14.1`; version numbers are pinned so the lab is unambiguous, not implying every machine already has them cached.

### 7.1. Directory Structure

```text
plugin-lab/
├── greeting-maven-plugin/
│   ├── pom.xml
│   └── src/main/java/org/example/training/mojo/GreetMojo.java
└── demo-consumer/
    └── pom.xml
```

The `plugin-lab` root has no aggregator POM. Therefore, all commands use `-f` to target a project.

Linux/macOS:

```bash
mkdir -p plugin-lab/greeting-maven-plugin/src/main/java/org/example/training/mojo
mkdir -p plugin-lab/demo-consumer
cd plugin-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "plugin-lab/greeting-maven-plugin/src/main/java/org/example/training/mojo" | Out-Null
New-Item -ItemType Directory -Force -Path "plugin-lab/demo-consumer" | Out-Null
Set-Location plugin-lab
```

### 7.2. Complete Plugin POM

File `greeting-maven-plugin/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>greeting-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <plugin.tools.version>3.16.0</plugin.tools.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.16</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${plugin.tools.version}</version>
            <scope>provided</scope>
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
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${plugin.tools.version}</version>
                <configuration>
                    <goalPrefix>greeting</goalPrefix>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:
- `maven-plugin` packaging selects the appropriate lifecycle to generate the plugin descriptor and plugin JAR.
- The artifact name `greeting-maven-plugin` follows the naming convention for custom/team-authored plugins. The `maven-<name>-plugin` form is reserved by Apache Maven recommendation for official plugins.
- The `maven-plugin-api` dependency provides `AbstractMojo`, `MojoExecutionException`, and APIs used by Mojos.
- The `maven-plugin-annotations` dependency provides `@Mojo`, `@Parameter`, and `LifecyclePhase`.
- Both dependencies use `provided` to reduce the risk of unnecessarily bundling duplicate Maven APIs into the plugin.
- Plugin Plugin is pinned to version `3.16.0` so Plugin Tools generates the descriptor. `goalPrefix=greeting` sets the prefix name; invoking by full GAV still does not require prefix mapping.
- Java release 17 specifies bytecode requiring a compatible JVM when Maven runs the plugin.

### 7.3. Complete Mojo Class

File `greeting-maven-plugin/src/main/java/org/example/training/mojo/GreetMojo.java`:

```java
package org.example.training.mojo;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

/**
 * Logs a greeting when the greet goal runs.
 */
@Mojo(
    name = "greet",
    defaultPhase = LifecyclePhase.VALIDATE,
    threadSafe = true
)
public final class GreetMojo extends AbstractMojo {

    /**
     * Person or team to greet.
     */
    @Parameter(property = "greet.name", defaultValue = "Maven")
    private String name;

    @Override
    public void execute() throws MojoExecutionException {
        getLog().info("Hello, " + name + " from Mojo!");
    }
}
```

This is a valid Java class, though it has no `main` method. Maven calls `execute()` through the plugin framework.

Mapping:
- Goal name: `greet`.
- Mojo implementation: `org.example.training.mojo.GreetMojo`.
- Default phase metadata: `validate`.
- Parameter: `name`.
- User property when applicable: `greet.name`.
- Default parameter value: `Maven`.
- Log message produced by code: `Hello, ... from Mojo!`.

### 7.4. Build the Plugin, Inspect the Descriptor, and Install

From `plugin-lab`:

```bash
mvn -version
mvn -B -ntp -f greeting-maven-plugin/pom.xml clean install
```

With compatible Maven, JDK, and repository resolution, Maven compiles the class, runs the plugin packaging goals, generates the descriptor, and installs the plugin into the machine's **local Maven repository**.

Expected output paths:

```text
greeting-maven-plugin/target/classes/META-INF/maven/plugin.xml
greeting-maven-plugin/target/greeting-maven-plugin-1.0.0.jar
```

Inspect actual entries inside the JAR:

```bash
jar --list --file greeting-maven-plugin/target/greeting-maven-plugin-1.0.0.jar
```

Look for two entries:

```text
META-INF/maven/plugin.xml
org/example/training/mojo/GreetMojo.class
```

These are only **two expected entries**; the full output contains other files and the order may vary.

Filter output in Linux/macOS:

```bash
jar --list --file greeting-maven-plugin/target/greeting-maven-plugin-1.0.0.jar | grep -E 'plugin.xml|GreetMojo.class'
```

In PowerShell:

```powershell
jar --list --file greeting-maven-plugin/target/greeting-maven-plugin-1.0.0.jar | Select-String "plugin.xml|GreetMojo.class"
```

Open `target/classes/META-INF/maven/plugin.xml` in an editor to inspect the generated metadata. Find `<goal>greet</goal>`, `<implementation>org.example.training.mojo.GreetMojo</implementation>`, and the `name` parameter. **Do not edit files in `target`** to permanently modify the plugin because `mvn clean` deletes them; edit the annotations/POM and rebuild.

**`install` is not `deploy`:** install places the plugin on this local machine; CI or teammates' machines need the artifact in an appropriate remote repository or a separate build/install step.

### 7.5. Complete Consumer POM

File `demo-consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.consumer</groupId>
    <artifactId>demo-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.example.training</groupId>
                <artifactId>greeting-maven-plugin</artifactId>
                <version>1.0.0</version>
                <configuration>
                    <name>Team</name>
                </configuration>
                <executions>
                    <execution>
                        <id>greet-on-validate</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>greet</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

The consumer POM:
- Selects the plugin by GAV.
- Configures parameter `name=Team`.
- Binds the `greet` goal to the `validate` phase via an execution with its own ID.
- Requires no Java sources because `validate` runs before compilation.

### 7.6. Invoking the Goal via Phase or Directly

From `plugin-lab`, run:

```bash
mvn -B -ntp -f demo-consumer/pom.xml validate
```

Maven logs are expected to contain the **application/business message**:

```text
Hello, Team from Mojo!
```

This is not the entirety of stdout; Maven may prepend `[INFO]`, plugin execution headings, and `BUILD SUCCESS`.

Invoke the goal **directly**:

```bash
mvn -B -ntp -f demo-consumer/pom.xml org.example.training:greeting-maven-plugin:1.0.0:greet
```

The goal is invoked by GAV; it does not run all phases in the lifecycle. Because the consumer POM still configures `name=Team`, the expected message matches the example above.

To observe the user property from `@Parameter(property="greet.name")` **without being overridden by the consumer's `name=Team` configuration**, invoke it from the installed plugin project itself:

```bash
mvn -B -ntp -f greeting-maven-plugin/pom.xml org.example.training:greeting-maven-plugin:1.0.0:greet -Dgreet.name=CLI
```

Expected message in this case:

```text
Hello, CLI from Mojo!
```

Do not assume a single absolute precedence order across every case where both a user property and an execution `<configuration>` are present; verify the exact model and goal invocation being executed.

## 8. Inspecting Goal Descriptions with `help:describe`

The Maven Help Plugin's `help:describe` goal lets you inspect plugin/goal metadata without opening Java source code.

For example, inspecting the Compiler Plugin:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.14.1 -Dgoal=compile -Ddetail
```

With the lab plugin:

```bash
mvn -f demo-consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.example.training:greeting-maven-plugin:1.0.0 -Dgoal=greet -Ddetail
```

Information can include the goal name, description, requirements, default phase, parameters, user properties, and default values depending on the plugin version, packaged metadata, and how the Help Plugin formats output.

To list all goals in a plugin, omit `-Dgoal=...`:

```bash
mvn -f demo-consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.example.training:greeting-maven-plugin:1.0.0 -Ddetail
```

**Distinguish:** `help:describe` presents metadata; `plugin:descriptor` generates the descriptor when building a plugin; `META-INF/maven/plugin.xml` is the file Maven needs for execution. These three do not replace one another.

## 9. `pluginManagement`, `plugins`, and `executions`

| Configuration | Effect |
| --- | --- |
| `<build><pluginManagement>` | Supplies template version/configuration for a plugin when appropriately used; **does not create a goal execution**. |
| `<build><plugins>` | Declares plugins used; applies version/configuration to bound or invoked goals. |
| `<plugin><executions>` | Selects goals and phase/ID to run in the lifecycle. |
| `<plugin><configuration>` | Provides parameters at the plugin level. |
| `<execution><configuration>` | Provides configuration specific to the corresponding execution. |

For example, if the parent only has:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.example.training</groupId>
            <artifactId>greeting-maven-plugin</artifactId>
            <version>1.0.0</version>
        </plugin>
    </plugins>
</pluginManagement>
```

then child modules **will not automatically run `greet`**. The plugin must be activated via an actual binding/execution or invoked on the CLI. Managing a version is different from triggering a task.

### Packaging and Default Lifecycle Bindings

Maven has bindings depending on packaging:
- `jar`: typically binds goals related to `resources`, `compiler`, `surefire`, and `jar` to default phases.
- `pom`: does not automatically compile Java sources into a JAR like `jar` packaging.
- `maven-plugin`: adds lifecycle goals that generate descriptor/plugin metadata for the plugin artifact.

A custom goal's `@Mojo(defaultPhase=...)` attribute must not be mistaken for a new "global lifecycle binding."

## 10. From Execution Plan to `execute()`

You can break Maven's execution of a goal down into responsibilities:

1. **Model building:** reads `pom.xml`, parent, profiles, and relevant settings.
2. **Lifecycle planning:** selects phases/goals from CLI, packaging, and `<executions>`.
3. **Plugin resolution:** locates plugin artifact/POM by GAV from repositories and mirrors.
4. **Descriptor loading:** reads `META-INF/maven/plugin.xml` to learn goals and implementations.
5. **Mojo selection:** selects the `MojoDescriptor` by goal name.
6. **Requirements:** checks whether the goal needs a project, network, dependency resolution, or aggregator context.
7. **Plugin realm:** creates/prepares the classloading context for the plugin and its internal dependencies.
8. **Configuration:** applies POM/execution configuration, default values, and appropriate expressions/parameters.
9. **Invocation:** instantiates/configures the Mojo and calls `execute()`.
10. **Reporting:** forwards logs, errors, and status to the Maven build result.

These are **conceptual** responsibilities, not a fixed internal sequence across every version.

### Requirements Metadata

- `requiresProject`: whether the goal requires invocation within a Maven project context.
- `requiresDependencyResolution`: Maven must resolve the project's dependency files in the declared scope before invoking the goal.
- `requiresDependencyCollection`: the goal needs the set of dependency information without necessarily needing all resolved artifact files.
- `aggregator`: the goal operates at the reactor/project-set scope according to its specific semantics.
- `threadSafe`: annotation about parallel execution safety, not standalone proof that the implementation has no race conditions.

A plugin using `requiresDependencyResolution` refers to needing **project dependencies** data; it does not mean all plugin dependencies are mixed into the application's classpath.

## 11. Typical Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `No plugin found for prefix 'greeting'` | Missing prefix mapping or `pluginGroups` | Invoke full GAV; check plugin group ID and settings. |
| `PluginResolutionException` | Plugin artifact or POM cannot be downloaded | Check coordinates, `pluginRepositories`, mirrors, credentials. |
| `No plugin descriptor found at META-INF/maven/plugin.xml` | JAR is not packaged as a plugin | Check packaging, Plugin Plugin, and entries inside the JAR. |
| `Could not find goal 'greet'` | Descriptor missing goal or wrong name | Check `@Mojo(name="greet")`, rebuild/install right version. |
| `mvn validate` does not run `greet` | No execution/binding | Check `<executions>` and `<phase>validate</phase>`. |
| Incorrect parameter value | Wrong XML name, alias, property, or config | Check descriptor, `help:describe`, and effective POM. |
| `UnsupportedClassVersionError` | JVM running Maven is older than plugin bytecode | Check `mvn -version`; run with JDK 17+ for the lab. |
| Mojo throws exception | Execution or quality failure | Read root cause, input data, and sanitized logs. |
| Plugin fails under `-T` | Unsafe shared state/files | Test concurrency, verify actual `threadSafe` behavior. |
| Consumer does not see newly built plugin | Correct artifact not installed/published | Use `install` for lab or shared repository. |

### 11.1. Prefix Not Found

`mvn greeting:greet` can fail even if the plugin JAR already exists. Prefix discovery requires metadata and the appropriate list of plugin groups.

For a custom team plugin, a `settings.xml` snippet can declare:

```xml
<pluginGroups>
    <pluginGroup>org.example.training</pluginGroup>
</pluginGroups>
```

This is an **XML snippet inside `<settings>`**, not a project POM. If you just want a deterministic invocation, use:

```bash
mvn -f demo-consumer/pom.xml org.example.training:greeting-maven-plugin:1.0.0:greet
```

### 11.2. JAR Contains Classes but Lacks a Descriptor

Verify in order:
1. Does the plugin POM have `<packaging>maven-plugin</packaging>`?
2. Does the Java class have `@Mojo` properly and reside in `src/main/java`?
3. Does Maven Plugin Plugin have a version and run in the lifecycle?
4. Does `target/classes/META-INF/maven/plugin.xml` exist?
5. Does the final JAR have the `META-INF/maven/plugin.xml` entry?
6. Is the consumer loading an older plugin version from the local repository?

Merely seeing `GreetMojo.class` in the JAR **is not enough**; Maven needs the descriptor to know the goal name, implementation, and parameter mapping.

### 11.3. Goal Runs but Default Parameter Does Not Change

If the Java field is `name`, the direct configuration is:

```xml
<configuration>
    <name>Team</name>
</configuration>
```

Do not invent `<greetingName>Team</greetingName>` if the Mojo does not publish that parameter/alias. Maven does not guess from English semantics. Use `help:describe -Ddetail` and real metadata.

### 11.4. Plugin Errors Are Not Application Dependency Errors

Plugins run in the Maven JVM and have their own class realm. A plugin classloading failure differs from a Java application missing a runtime JAR. Likewise, `<repositories>` resolving project dependencies will not necessarily fix errors from `<pluginRepositories>`. You must identify the artifact type and build stage where the failure occurs.

## 12. Best Practices When Writing Custom Plugins

1. Name goals after clear actions, such as `generate-schema` or `verify-contracts`.
2. Write Javadoc and parameter descriptions so generated documentation/help is useful.
3. Use Plugin Tools to generate the descriptor from annotations rather than editing XML by hand.
4. Pin versions of the plugin, Maven API, and Plugin Tools to a tested set.
5. Use `provided` for Maven API/annotations where appropriate to avoid classpath conflicts.
6. Explicitly determine whether the goal requires a project, dependency resolution, and online mode.
7. If the goal writes files, default outputs under `${project.build.directory}` and allow path configuration.
8. Report errors using appropriate Maven exceptions; never write secrets/tokens to logs.
9. Mark thread-safe only after checking shared state/files in parallel builds.
10. Test using a **real consumer project** to verify descriptor, execution binding, and parameter injection, not just unit-testing Java methods alone.
11. Use the Maven Plugin Testing Harness and integration testing when developing production plugins.
12. Do not assume `package` publishes; you need `install`/`deploy` and appropriate repository permissions.

## 13. Self-Check Questions

**Question 1.** Are `mvn compile` and `mvn compiler:compile` the same?

**Answer:** No. The first requests the `compile` phase in the lifecycle; the second directly invokes the `compile` goal of the Compiler Plugin.

**Question 2.** Where does Maven map a goal to a Java class?

**Answer:** Through the plugin descriptor `META-INF/maven/plugin.xml` inside the plugin JAR, which contains goal names and implementation metadata.

**Question 3.** Is having a `@Mojo(name="greet")` class inside a JAR enough for Maven to invoke the goal?

**Answer:** No. The plugin JAR must have a valid descriptor and be properly resolved.

**Question 4.** Does `@Mojo(defaultPhase=VALIDATE)` cause the goal to run automatically with `mvn validate`?

**Answer:** No. A corresponding execution/binding or direct goal invocation is needed.

**Question 5.** Does `pluginManagement` cause plugins to run automatically?

**Answer:** No. It manages configurations/versions when the plugin is appropriately used.

**Question 6.** What value does the Java parameter `@Parameter private String name` receive from `<configuration><name>Team</name></configuration>`?

**Answer:** `Team`, under the lab POM configuration.

**Question 7.** Why might `mvn greeting:greet` report no plugin found while the full GAV command works?

**Answer:** Prefix mapping requires plugin groups/repository metadata; the full GAV form explicitly specifies the plugin to resolve.

**Question 8.** Does `mvn package` in the plugin project make the plugin usable on another CI machine?

**Answer:** No. It builds the artifact under `target`; CI needs to resolve a published artifact or build/install it itself.

**Question 9.** Which goal displays a goal's description and parameters from plugin metadata?

**Answer:** `help:describe` with `-Dplugin=...`, `-Dgoal=...`, and `-Ddetail` as needed.

**Question 10.** Does `threadSafe=true` guarantee that a Mojo sharing mutable state runs safely in parallel?

**Answer:** No. It is metadata/a declaration; the implementation must actually be safe and tested.

**Question 11.** Why does an application's `dependency:tree` not necessarily list internal dependencies of the Compiler Plugin?

**Answer:** The plugin realm is separate from the project dependency graph.

**Question 12.** The consumer runs `mvn validate` and the log shows `Hello, Team from Mojo!` without an app JAR yet; is there an error?

**Answer:** No. `validate` occurs before `package`; in the lab, the goal only emits a message.

## Official References

- [Apache Maven – Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development): writing Mojos, packaging plugins, running goals, and configuring parameters.
- [Apache Maven – Plugin Descriptor (Maven 3)](https://maven.apache.org/ref/3.9.9/maven-plugin-api/plugin.html): `META-INF/maven/plugin.xml`, goalPrefix, mojos, implementation, and parameters.
- [Apache Maven Plugin Plugin – Java annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html): `@Mojo`, `@Parameter`, and generating descriptors.
- [Apache Maven Plugin Plugin – plugin:descriptor](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html): goal that generates the plugin descriptor and its default phase.
- [Apache Maven Plugin Plugin – Usage](https://maven.apache.org/plugin-tools/maven-plugin-plugin/usage.html): output location `target/classes/META-INF/maven/plugin.xml`.
- [Apache Maven Help Plugin – help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): goal and parameter information.
- [Apache Maven – Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, packaging, and lifecycle bindings.
- [Apache Maven – Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): `plugins`, `pluginManagement`, and `executions`.
- [Apache Maven – Plugin Prefix Mapping](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html): `prefix:goal` syntax and plugin groups.
- [Apache Maven – Mojo API Specification](https://maven.apache.org/developers/mojo-api-specification.html): metadata requirements, Java classes, and Mojo lifecycle.
