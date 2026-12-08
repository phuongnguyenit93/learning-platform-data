# Maven Plugins and Goals: Per-Module Goals vs. Project-Wide Aggregator Goals

> **Topic:** Build Tool Maven · **Group:** Plugins and Goals  
> **Focus:** distinguishing goals that process each Maven module individually, goals marked `aggregator`, and execution rules inside a multi-module reactor.

## 1. Core Answer

In a multi-module Maven project, the **reactor** collects modules, orders them by dependency relationships, and runs the requested build. Each concrete action of a Maven plugin is called a **goal**; the class/unit implementing a goal in a plugin is called a **Mojo**.

Not every goal shares the same scope:

- **Regular (non-aggregator) goal:** when invoked directly in a reactor, Maven can execute the goal for **each selected project/module**. For example, `dependency:tree` displays the dependency tree per project rather than merging everything into a single system-wide tree by default.
- **Aggregator goal (`aggregator=true` in descriptor):** when invoked **directly from the Maven CLI** in Maven 3, the goal executes **once for the selected reactor**, instead of once per module. Official examples: `help:effective-pom` and `javadoc:aggregate` both carry the metadata `Executes as an aggregator goal`.
- **Crucial caveat:** in Maven 3, if an **aggregator goal is bound to a lifecycle phase in a POM**, the `aggregator=true` attribute **does not automatically guarantee a single execution across the entire reactor**. Maven can execute the binding in **every module where that binding exists**; if the plugin configuration is inherited, it risks running repeatedly. This is a distinction between **CLI goal invocation** and **phase binding** that many introductory articles omit.

You must also distinguish two concepts both containing the word *aggregate*:

1. **Aggregator POM/project**: a POM listing `<modules>` so Maven knows which modules belong to the reactor, usually with `<packaging>pom</packaging>`.
2. **Aggregator goal/Mojo**: an attribute of **one specific goal** in the plugin descriptor; governs how Maven invokes that goal across multiple projects in context.

Having a root POM aggregating modules **does not mean every goal runs once**. Conversely, a plugin having an aggregator goal **does not create a reactor by itself** if run inside a standalone project.

After this lesson, you will know how to read plugin metadata, predict goal execution counts, build a three-POM Maven/Java 17 project, use `-pl`, `-am`, `-N`, and `-rf`, distinguish direct CLI from lifecycle bindings, and design a CI step to generate aggregated reports at the right time.

## 2. Terminology to Know

| Term | Exact meaning | Example |
| --- | --- | --- |
| Maven plugin | Collection of goals implementing build functionality | `maven-compiler-plugin`, `maven-dependency-plugin` |
| Goal | Specific task within a plugin | `compiler:compile`, `dependency:tree` |
| Mojo | Code unit implementing a goal | Java class registered under a goal name |
| Build phase | Milestone in a lifecycle, able to trigger multiple goals | `compile`, `test`, `package`, `verify` |
| Lifecycle | Ordered sequence of phases Maven runs up to the requested milestone | `default`, `clean`, `site` |
| Reactor | Maven mechanism that collects, orders, and builds multiple selected projects | Root POM with `core` and `app` |
| Module/subproject | Project with its own POM, GAV, and build section | `core/pom.xml`, `app/pom.xml` |
| Aggregator project | Project declaring `<modules>` to assemble a reactor | `reactor-goals-demo/pom.xml` |
| Aggregator goal | Goal with aggregator metadata to operate across multiple reactor projects | `help:effective-pom` |
| Plugin execution | A goal-to-phase binding and configuration in a POM | `<execution><phase>verify</phase>...` |
| Plugin inheritance | Plugins/configurations/executions from parent can be inherited by children | `<inherited>false</inherited>` to restrict |
| Thread-safe goal | Goal marked by the plugin as supporting concurrent execution | Attribute **distinct from** `aggregator` |

**Do not confuse phase with goal:** `mvn package` runs default phases up to `package`; `mvn dependency:tree` invokes a plugin goal. Running `mvn package dependency:tree` requests both a lifecycle segment and a goal, not a new phase definition.

## 3. How Does the Reactor Actually Work?

Suppose we have:

```text
reactor-goals-demo/
├── pom.xml                 # root aggregator + parent
├── core/
│   ├── pom.xml             # org.example:core:1.0.0
│   └── src/main/java/...
└── app/
    ├── pom.xml             # org.example:app:1.0.0
    └── src/main/java/...
```

`app` declares a direct dependency on `core`.

When running from root:

```bash
mvn clean package
```

The reactor is responsible for selecting projects, determining a **valid build order**, and then building each project. In the sample project, the logical order is:

```text
reactor-goals-demo (packaging pom)
          |
          v
         core (jar)
          |
          v
          app (jar, depends on core)
```

In the Maven 3 reactor, relationships affecting sorting include inter-module dependencies, plugin/plugin dependencies inside the reactor, build extensions, and parent POMs; `<modules>` ordering is used when no stronger edge exists. **Pure `dependencyManagement` and `pluginManagement` entries do not create build-ordering edges** because they do not materialize concrete dependency/plugin instances on their own.

**Reactor does not mean "run every phase once across all modules before moving to the next phase."** Under standard execution, Maven processes each project's lifecycle in reactor order; therefore the root project runs early. If a reactor-wide report should run only after every JAR is built, binding that report to the root's `verify` phase is unsafe: root `verify` can execute **before** child `package`.

### 3.1. `<modules>` and `<parent>` Are Two Independent Relationships

The root can be an **aggregator** because it declares `<modules>`. Modules can have the root as their **parent** because child POMs declare `<parent>`. These two mechanisms are often used together, yet they are not the same:

- `<modules>` tells Maven **which projects to build** in the reactor.
- `<parent>` lets children **inherit model settings** such as properties, `dependencyManagement`, and `pluginManagement`.
- A module listed in `<modules>` does not necessarily inherit from the root POM unless it declares a matching `<parent>` relationship.
- A project with a parent POM is not automatically a module listed by the current aggregator.

When wanting a plugin execution only at the root, evaluate **both aggregation and inheritance**, not merely `packaging=pom`.

## 4. Per-Module Goals

An ordinary goal without the `aggregator` flag is invoked by Maven in the context of **the current project**. With a multi-module reactor and an appropriate CLI goal, Maven runs the goal sequentially for each project in the selected reactor set.

Example:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Official documentation describes `dependency:tree` as "Displays the dependency tree for this project"; it **does not** declare `Executes as an aggregator goal`. Therefore, when invoked from a reactor root, you typically see a dependency tree **for each project**.

In the sample project:

- Root `packaging=pom` has neither Jackson nor `core` as an application dependency; root's tree will have few or no dependencies.
- `core` declares no external dependencies; `core`'s tree is likewise minimal.
- `app` has a **direct dependency** on `core`, so `app`'s tree displays `org.example:core:jar:1.0.0:compile` as expected.

This is **not a unified tree** merging and deduplicating all dependencies system-wide. The same external dependency can appear in multiple modules' trees if each module depends on it.

### 4.1. Compiler Goals Also Have Project Scope

`compiler:compile` compiles the sources of **the current module** and writes classes to that module's `target/classes` (per effective configuration). With two JAR modules:

```text
core/target/classes/org/example/core/Greeter.class
app/target/classes/org/example/app/Main.class
```

When running `mvn compile` from root, Maven traverses the compile phase for each project with a matching binding by packaging/lifecycle. **Root `packaging=pom` normally compiles no Java classes**; `core` and `app` have Java sources to compile.

Maven running the same goal for multiple projects **does not** merge their `target/classes` directories into one. Each module retains its own POM, build directory, dependencies, outputs, and test results unless explicitly configured otherwise.

### 4.2. Per-Module Is Not Always "Exact Number of Directories You See"

The **selected** reactor can differ from the full set of modules under root:

- `mvn -pl :app ...` selects the project with artifactId `app`.
- `mvn -pl :app -am ...` selects `app` plus **reactor dependencies** needed to build before it; typically includes `core` and relevant parent/aggregator if in the reactor.
- `mvn -N ...` processes only the project in the working directory without recursing into `<modules>`.
- IDEs or `-f` may select a different entry POM.
- A plugin goal configured with `skip` or a condition may be invoked yet produce no output.

Thus, never state "a per-module goal must run exactly three times" without knowing the selected reactor projects and goal configuration.

## 5. Aggregator Goals: A Mojo Attribute, Not Automatic Aggregation

A goal marked `aggregator=true` by a plugin can operate across the context of multiple projects in the reactor. Examples from official plugin pages:

| Goal | Official metadata | Purpose |
| --- | --- | --- |
| `help:effective-pom` | **Executes as an aggregator goal** | Displays effective POM/model with profiles |
| `help:describe` | **Executes as an aggregator goal** | Describes plugins, goals, and parameters |
| `javadoc:aggregate` | **Executes as an aggregator goal** | Generates aggregated API documentation per plugin capabilities |
| `dependency:tree` | **Not marked aggregator**; per-project goal | Lists dependency tree per project |

Read the metadata of **the specific goal**, rather than guessing from the plugin name. One plugin can contain both regular goals and aggregator goals; the attribute applies at the **Mojo/goal** level, not uniformly across every goal in a plugin.

### 5.1. Direct CLI in Maven 3: Aggregator Goals Typically Run Once

From a reactor root, for example:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

The `help:effective-pom` goal has an `aggregator` descriptor, so **when invoked directly via CLI**, Maven 3 treats the goal as a single aggregator execution over the selected reactor. The plugin's output can contain effective POM data for multiple projects depending on flags/version; do not count XML blocks to infer **how many times the goal was invoked**.

Conversely:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

is a per-project goal and runs in the context of each selected project. This pair of commands makes it convenient to **observe the difference**.

### 5.2. The Aggregator Flag Does Not Automatically Aggregate Data

Setting `aggregator=true` only affects execution semantics and certain ways Maven supplies reactor context, dependency resolution, or goal forking. By itself, it does not generate summary HTML, read every `target`, or ensure artifacts are packaged.

It is the **plugin's own code** that decides whether to read `reactorProjects`, `MavenSession`, or module outputs and combine them into one report. A goal with aggregator metadata that only prints config info is still an aggregator goal, not a built-in "merge dependencies" algorithm.

### 5.3. An Aggregator Goal Is Not `pluginManagement`

Putting Maven Javadoc Plugin's version in `<pluginManagement>` **does not make `javadoc:aggregate` run automatically**. The plugin must be invoked via CLI, declared in appropriate lifecycle/reporting sections, or triggered by another configuration.

Similarly, `dependencyManagement` does not create Maven reactor ordering edges: managing versions is distinct from executing plugin goals.

## 6. Common Pitfall: Direct Invocation Differs from Lifecycle Binding

This is an **essential Maven 3 exception**.

| Scenario | Behavior to remember |
| --- | --- |
| Invoke `mvn plugin:aggregator-goal` directly on reactor | Aggregator Mojo is **invoked once** in that execution |
| Bind the same goal to `verify` in root POM | Maven executes the goal when `verify` runs for a project having the binding; **does not defer until the end of the whole reactor** |
| Binding in root POM is **inherited** by children | Executions can occur in **multiple modules**; `aggregator=true` does not prevent repetition |
| Root binding uses `<inherited>false</inherited>` | Stops children from inheriting the plugin/execution; **root still runs at root's phase**, usually early |
| Run non-aggregator goal in reactor | Can run on **each selected project**, depending on context and config |
| `-T` parallel reactor | Must check `threadSafe`, locking/synchronization, and plugin compatibility; aggregator does not mean thread-safe |

Apache Maven's historical design docs explicitly note this drawback: **an aggregator Mojo runs once via direct CLI, yet when bound to a lifecycle it still runs for every project carrying the binding**. That is why plugin docs commonly recommend choosing one of two approaches: invoke the aggregator goal separately after the build, or configure lifecycle inheritance and timing very carefully.

### 6.1. Configuration Prone to Repeated Runs

**Illustrative anti-pattern**, placed in parent/root `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>aggregate-docs</id>
            <phase>verify</phase>
            <goals>
                <goal>aggregate</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

If children inherit from this parent POM, **the execution can bind across multiple modules**; `javadoc:aggregate`'s aggregator flag does not ensure single-execution behavior from the lifecycle. Furthermore, root `verify` normally runs before `core`/`app` finish building, so the report may lack expected classes/source outputs. Do not copy this fragment into production as a best practice.

### 6.2. `inherited=false` Solves Repetition, Not Timing

One way to prevent plugin/execution inheritance:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <inherited>false</inherited>
    <executions>
        <execution>
            <id>aggregate-docs</id>
            <phase>verify</phase>
            <goals>
                <goal>aggregate</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This **fragment** belongs in a POM where you want a root-only configuration. It stops children from inheriting the plugin config per standard Maven rules. However, when root is a project at the start of the reactor, an execution at root's `verify` still **does not mean "after all children finish verify."**

To aggregate outputs **after modules are packaged**, a straightforward pattern in Maven 3 is **two explicit invocations**:

```bash
mvn -B clean verify
mvn -B org.apache.maven.plugins:maven-javadoc-plugin:3.12.0:aggregate
```

The first command completes the reactor build. The second invokes the aggregator goal directly from root after modules have built. `javadoc:aggregate` may also fork the `compile` phase per plugin docs; thus total cost can include checking/recompiling parts Maven needs, and the JDK Javadoc tool must be available.

**Never promise it always generates just one HTML file**: Maven Javadoc Plugin has distinct report options, output directories, and multi-module behaviors across versions; in 3.x releases it can generate aggregated reports across module locations. What matters is checking **execution scope, timing, and report content**, not counting HTML files by intuition.

## 7. Java 17 Hands-On Lab: Root POM + core + app

Now let's build a real reactor with runnable code. The project contains two JAR modules and an aggregator/parent POM:

1. Root `reactor-goals-demo` has `<packaging>pom</packaging>`, `<modules>core, app</modules>`.
2. `core` provides class `org.example.core.Greeter`.
3. `app` declares a dependency on `core` and prints a greeting.
4. Modules inherit Java release 17 and the compiler plugin version from the parent.

The goal is not writing a custom plugin; we use **built-in/existing goals** to observe the reactor and aggregator/per-module metadata.

### 7.1. Full Directory Structure

```text
reactor-goals-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/main/java/org/example/core/Greeter.java
└── app/
    ├── pom.xml
    └── src/main/java/org/example/app/Main.java
```

Requires JDK 17+ and Maven 3.9.x. Internet/valid repository mirror access may be needed to download build plugins. No external runtime libraries beyond Java are needed to run the app, only the reactor dependency `app -> core`.

### 7.2. Root `pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>reactor-goals-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

- `packaging=pom` fits a POM that produces no main JAR.
- `<modules>` selects the two modules for the reactor to process.
- `<maven.compiler.release>17</maven.compiler.release>` sets a consistent Java target for children.
- `maven-compiler-plugin` has an explicit version and is inherited per POM inheritance rules; it does not force root to have `src/main/java`.
- `<modules>` does not establish that `app` needs `core`; the `<dependency>` declaration in `app` creates the edge for reactor sorting.

### 7.3. `core/pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example</groupId>
        <artifactId>reactor-goals-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>
</project>
```

`groupId`, `version`, and compiler settings come from the parent. Java sources in `core` compile as an independent JAR project in the reactor. The POM does not repeat `<modules>`; it is a child module, not an aggregator containing sub-modules.

### 7.4. `core/src/main/java/org/example/core/Greeter.java`

```java
package org.example.core;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Hello from core";
    }
}
```

The class has no external imports. `message()` returns a fixed string without using network, files, or current time, so output is deterministic.

### 7.5. `app/pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example</groupId>
        <artifactId>reactor-goals-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

`${project.version}` is a valid Maven expression inside the **dependency** `<version>` here, resolving to the effective project version (`1.0.0`). `app` now has a direct dependency on `core`, so the reactor knows to build `core` before `app`.

**Do not confuse with `<modules>`:** even though root lists `core` before `app`, we still need a dependency in `app` if `App`/`Main.java` uses `Greeter`. `<modules>` does not automatically put every module JAR onto every other module's compile classpath.

### 7.6. `app/src/main/java/org/example/app/Main.java`

```java
package org.example.app;

import org.example.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("app -> " + Greeter.message());
    }
}
```

Paths and package names match the POM and source files. This Java program compiles on JDK 17, provided the `core` artifact is available via the reactor or local Maven repository.

### 7.7. Build the Entire Reactor and Run the Application

From root `reactor-goals-demo/`:

```bash
java -version
javac -version
mvn -version
mvn -B clean install
```

Running `install` executes the corresponding phases for the root POM and two JAR modules, installing built artifacts into your **local Maven repository**. Do this first so that when **running `app` standalone** in the next command, Maven can resolve the installed `org.example:core:1.0.0` artifact.

Run `App` using Exec Maven Plugin with a pinned version:

```bash
mvn -q -f app/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.app.Main
```

**Exact stdout of the application** (excluding Maven/plugin logs):

```text
app -> Hello from core
```

Maven Exec Plugin constructs `app`'s classpath, including the `core` JAR installed in the local repository. In this example, there are no external runtime libraries beyond `core`.

Do not run `java -cp app/target/classes org.example.app.Main` expecting it to find `Greeter` — `core` lives in another JAR/module. To use the Java CLI directly, you must supply both `app/target/classes` and `core/target/classes` (or JARs) on the classpath with OS-appropriate path separators. Maven Exec Plugin avoids that difference.

**Expected build outputs:**

```text
core/target/classes/org/example/core/Greeter.class
core/target/core-1.0.0.jar

app/target/classes/org/example/app/Main.class
app/target/app-1.0.0.jar
```

The `packaging=pom` root project does not produce an application JAR like `reactor-goals-demo-1.0.0.jar`. It participates in the reactor and is installed as a POM artifact. Plugin logs may vary by version and OS; compare only `app -> Hello from core` as the application stdout.

## 8. Experiment 1: Per-Module Goal `dependency:tree`

After `mvn -B clean install`:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

From the reactor root, this non-aggregator goal runs for each selected project, and logs can show separate sections for:

- `reactor-goals-demo`
- `core`
- `app`

In `app`'s section, recognize the relationship:

```text
org.example:app:jar:1.0.0
\- org.example:core:jar:1.0.0:compile
```

This is the **logical portion of the tree**, not a verbatim copy of full Maven output. Root and `core` have no application dependencies, so their trees have few lines. Plugin versions may differ in indentation or tree-drawing characters.

### 8.1. Analyzing Only the `app` Module

```bash
mvn -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

`-pl :app` uses the artifactId to select project `app` in the reactor; only `app`'s dependency tree remains of interest. You can use relative path `-pl app` when standing at root and the module sits in `app/`.

### 8.2. Building Also the Modules Needed by `app`

```bash
mvn -B -pl :app -am clean package
```

`-am` (*also-make*) adds the **required reactor project dependencies** to the build set, avoiding needing to install `core` beforehand for a reactor **`package`** of `app`. Depending on project structure, parent/aggregator may also be included in the selection, so read `Reactor Build Order`/`Reactor Summary` instead of guessing goal counts.

A point worth remembering: `-am` does not mean every module in the repo is built. It selects **the modules needed to build the target**, not a "build everything" flag.

## 9. Experiment 2: Aggregator Goal `help:effective-pom`

Use a plugin goal officially marked as an aggregator:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

Characteristics:

- `help:effective-pom` has the attribute **Executes as an aggregator goal**.
- When invoked directly from the reactor root in Maven 3, this is **one aggregator goal invocation**, unlike per-project `dependency:tree`.
- Plugin output can show effective POMs/models with parent inheritance and active profiles; formatting and location depend on options/versions.
- Do not conclude "only one project was processed" just because the goal ran once: an aggregator can **read multiple projects** in the reactor.

You can run:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-help-plugin:3.5.2 -Dgoal=effective-pom -Ddetail
```

Goal `help:describe` is also an aggregator goal. It helps inspect metadata and parameters of the target goal. However, describe output may not print an exact `aggregator=true` line in all versions; the HTML documentation page for each goal (see references) is a clearer source.

### 9.1. Number of Goal Invocations Differs from Number of Modules in Report

For instance, `help:effective-pom` can write information for many modules in a single invocation, whereas `dependency:tree` can print multiple small sections in the terminal. Never use log line counts or output file counts as the sole metric.

**Separate three questions** when investigating:

1. **Execution count:** How many times does Maven invoke the goal?
2. **Input scope:** Does the goal receive the current module context or the reactor projects set?
3. **Output layout:** Does the goal create one file, multiple files, one table, or console output?

The `aggregator` flag primarily affects execution semantics; plugin implementation and configuration govern most actual input/output behavior.

## 10. Experiment 3: Changing the Reactor Set with CLI Flags

Important flags:

| Flag | Long name | Purpose |
| --- | --- | --- |
| `-pl` | `--projects` | Selects projects/modules to build |
| `-am` | `--also-make` | Adds reactor dependencies of selected projects |
| `-amd` | `--also-make-dependents` | Adds projects depending on selected projects |
| `-N` | `--non-recursive` | Processes only the current project without recursing into `<modules>` |
| `-rf` | `--resume-from` | Resumes reactor from a specified project |
| `-T` | `--threads` | Builds multi-module projects with parallel threads (when appropriate) |
| `-ff` | `--fail-fast` | Stops early on first failure (usually default) |
| `-fae` | `--fail-at-end` | Continues building remaining independent modules and reports failure at the end |
| `-f` | `--file` | Selects the input POM file |

Try from root:

```bash
mvn -B -pl :core clean package
mvn -B -pl :app -am clean package
mvn -B -pl :core -amd clean package
mvn -N validate
```

**Analysis:**

- `-pl :core`: selects module `core`, without requiring `app` to run.
- `-pl :app -am`: selects `app` and required upstream reactor dependencies, notably `core`.
- `-pl :core -amd`: selects `core` and its **dependents**, which in this example includes `app`. Build relationships may pull in additional projects depending on reactor structure.
- `-N`: only the root `pom` project, without building `core`/`app`.

### 10.1. `-N` with an Aggregator Goal Does Not Aggregate the Whole Project

```bash
mvn -N org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

This is still an **aggregator goal**, yet Maven is in a **non-recursive build**. The set of reactor projects it receives is restricted. You cannot look at a goal name containing `aggregate` and infer it saw every module in the repository.

If you want to aggregate the entire reactor, invoke from root with the right modules set and without unintended `-N` or `-pl` restrictions. If you only want a report for a subset of modules, select the right subset and check how the plugin handles selection.

### 10.2. `-rf` Is Not a Full Auto-Recovery Switch

For example, after a failure in `app`:

```bash
mvn -rf :app package
```

`-rf` chooses where to resume in the reactor; it **does not automatically guarantee** prerequisite modules were built/installed properly and does not restore missing artifacts. For a module depending on `core`, if the local repository lacks the right version of `core`, you may need `-am` or to build/install prerequisites per the rules of your Maven version.

Maven 3 and Maven 4 differ in reactor/resume behaviors; do not assume every combination of `-rf`, `-pl`, and `-am` yields identical results across all Maven releases.

## 11. If You Are Developing Your Own Maven Plugin

For plugin authors, each Maven goal is normally a **Mojo** Java class annotated with `org.apache.maven.plugins.annotations.Mojo`.

**Conceptual illustrative fragment**, not a complete plugin with POM/plugin descriptor/packaging:

```java
@Mojo(name = "summary", aggregator = true, threadSafe = false)
public final class SummaryMojo extends AbstractMojo {

    @Parameter(defaultValue = "${session}",
               readonly = true, required = true)
    private MavenSession session;

    @Override
    public void execute() throws MojoExecutionException {
        int selected = session.getProjects().size();
        getLog().info("Reactor projects available: " + selected);
    }
}
```

Matching imports (illustrative only, not standalone runnable code):

```java
import org.apache.maven.execution.MavenSession;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
```

**Explanation:**

- `name = "summary"` registers goal `myplugin:summary` if the class resides in a properly packaged and published Maven plugin.
- `aggregator = true` tells Maven to treat the Mojo as an aggregator in **supported contexts**.
- `session.getProjects()` retrieves the `MavenProject`s recorded by `MavenSession`; the list can change if the user selects a reactor subset with `-pl` or passes `-N`.
- `threadSafe = false` **does not** claim the Mojo can run safely in parallel; this flag is separate from `aggregator`.
- A plugin requires proper dependencies/plugin API, Maven plugin annotations, packaging, and plugin descriptor generation to run. This snippet only illustrates metadata; it is **not a standalone runnable Java 17 project**.

To write a **per-module** goal, leave `aggregator=false` (the default) and inject the current `MavenProject`. To make a goal truly aggregate data, you must **write the logic yourself to read projects, inspect/collect results, and generate reports**. Adding the annotation alone generates no reports.

### 11.1. Aggregator Does Not Mean Thread-Safe

Maven can run a reactor with:

```bash
mvn -T 2 clean verify
```

This is a parallel build example, not recommended as a default before checking plugin compatibility. Only Mojos with `threadSafe` metadata declare concurrent execution support. An aggregator goal may need reactor-wide read/write access and force other tasks to wait on locks to prevent race conditions; Maven 3 can emit warnings like **aggregator mojo requires exclusive access** in certain parallel builds.

**Do not treat a lock-waiting notice as proof a goal ran twice or deadlocked immediately.** Inspect build logs, timelines, plugin metadata, and test sequentially when needed. When writing to a shared output directory across modules, implement an explicit synchronization strategy.

## 12. When Should Aggregated Reports Run in CI?

A safe and clear workflow for Maven 3:

```bash
mvn -B clean verify
mvn -B org.apache.maven.plugins:maven-javadoc-plugin:3.12.0:aggregate
```

The first command builds/verifies **selected modules** in the reactor. The second invokes the doc-aggregation goal from root. This separation has clear advantages:

1. Reports do not run while child modules are not yet compiled.
2. It is easy to control the **reactor set** for both commands, avoiding invoking from a random submodule.
3. Simpler debugging: build failures in step 1 stay separate from Javadoc/report errors in step 2.
4. Avoids accidentally binding an aggregator goal into every module's `verify` via parent POM inheritance.
5. Artifacts/caches/logs can be preserved before running docs.

**Limitations:** `javadoc:aggregate` can fork the `compile` phase; it requires a JDK with the Javadoc tool, valid Java sources, and dependencies. For site reports, `reporting`/Site Plugin configuration takes a different execution path; do not treat those two commands as the sole pattern for every organization. In multi-module pipelines wanting a true reactor-wide report, check **documentation for the exact goal version** and verify output locations.

### 12.1. When You Only Need Info for One Module

Do not use an aggregator goal for every task. For example, to inspect `app`'s dependencies:

```bash
mvn -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

To compile `core` and modules needing it—or `app` and its prerequisites:

```bash
mvn -B -pl :app -am compile
```

Choosing the right scope is usually faster and avoids redundant reports. If a per-module goal has an output file parameter, make sure paths are **module-relative** such as `${project.build.directory}` instead of hardcoding a single shared path across modules.

### 12.2. Root-Only Lifecycle Binding When Necessary

Some builds need a task **only at root**, without necessarily being an aggregator goal. You can restrict inheritance:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-help-plugin</artifactId>
    <version>3.5.2</version>
    <inherited>false</inherited>
</plugin>
```

This is a POM fragment; **it neither binds a goal nor runs automatically**. If you truly bind a goal to a phase, add appropriate `<executions>` and verify its effect at root. `<inherited>false</inherited>` restricts inheritance of the plugin config; it **does not** turn a regular goal into an aggregator or defer execution to the end of the reactor.

### 12.3. Why Not Run `mvn -N verify` and Expect a Reactor-Wide Report?

`-N` stops Maven from descending into modules. It suits checking only the root POM or running root-only tasks that need no other artifacts, yet it **does not build children**. If a report needs classes/JARs from `core` and `app`, ensure they were built in an earlier step and the plugin has a mechanism to access them.

## 13. Common Misconceptions

| Common misconception | Reality |
| --- | --- |
| Root POM has `<modules>`, so every plugin goal runs only once | No. Reactor and Mojo `aggregator` are two separate concepts |
| An aggregator goal always runs exactly once regardless of how it is triggered | In Maven 3, **direct CLI** and **lifecycle binding** behave differently |
| Binding an aggregator goal to root `verify` runs after all children finish `verify` | No. Root usually sits at the start of the reactor order |
| `<inherited>false</inherited>` defers execution to the end of the reactor | No. It affects inheritance, not timing |
| `dependency:tree` merges all modules into one dependency tree | No. The goal outputs the dependency tree **of each project** |
| `help:effective-pom` only knows the root POM because it runs once | No. Aggregators can inspect/display multiple project models |
| `-pl :app` and `-pl :app -am` are identical | No. `-am` adds reactor prerequisites |
| `-N` still builds all `<modules>` | No. Non-recursive processes only the current project |
| `pluginManagement` controls how many times a goal runs | No. It manages config/versions; invocation still depends on bindings/CLI |
| `aggregator=true` merges module JARs into a fat JAR | No. That is the job of dedicated packaging/assembly/shade plugins |
| `threadSafe=true` means a goal runs once for the entire reactor | No. Thread safety is independent of aggregation |
| `-T` always speeds up aggregator goals | No. Locks, dependency order, and goal compatibility can constrain concurrency |
| `pom` packaging never runs any plugins | False. A root POM can have matching default bindings/configs/explicit goals |
| Any goal with "aggregate" in its name is guaranteed to have aggregator metadata | Check the docs for that **exact goal version** |
| All modules declaring the same parent automatically belong to root's reactor | No. `<modules>` defines the reactor from the aggregator |
| Parent `<modules>` ensures `app` sees `core`'s classes during compilation | No. `app` must declare a dependency on `core` |
| An aggregator goal must produce a single report file | No. Output layout is decided by the plugin |
| `-rf` automatically restores all missing prerequisites | No. Check selection, versions, local repo, and reactor state |
| Reports bound to `package` are guaranteed to read all child artifacts | No if the project contains an execution that runs before children finish packaging |
| Counting `[INFO]` lines tells you how many times a goal ran | Log formats vary; understand reactor selection, Mojo descriptors, and execution bindings |

## 14. Diagnostic Workflow When a Goal Runs Too Many Times, Too Few Times, or at the Wrong Time

### Step 1 — Identify the Reactor Scope

```bash
mvn -version
mvn -B validate
```

Inspect `Reactor Build Order`/`Reactor Summary` if Maven prints them. Check whether `-N`, `-pl`, `-am`, `-amd`, `-rf`, `-f`, or profiles changed the module set.

### Step 2 — Check Goal Metadata

Open the documentation for the exact goal version in use, especially:

- `Executes as an aggregator goal`
- `Binds by default to the lifecycle phase`
- `Requires a Maven project`
- `Requires dependency resolution`
- Whether `The goal is thread-safe` or not

Do not guess from the plugin name; even within one plugin, goals differ.

### Step 3 — Check the Invocation Path

Is the goal invoked **directly** via `mvn plugin:goal` or bound to a lifecycle in the POM? If it runs repeatedly across modules, inspect `<executions>` and plugin inheritance. Sometimes a user both binds a goal to `verify` **and invokes it directly**, causing both execution paths to run.

### Step 4 — Inspect the Module's Effective POM

```bash
mvn -pl :app org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

Read the module's `<build><plugins>` and `<executions>`. When investigating inheritance, inspect the separate effective POMs of root, `core`, and `app`, comparing execution IDs and phases. Do not read only the root POM and assume all children match.

### Step 5 — Check Timing and Artifacts

If an aggregating goal reports missing outputs, verify:

```text
core/target/core-1.0.0.jar
app/target/app-1.0.0.jar
```

If those files do not exist yet when root `verify` runs the aggregator, the issue may be **invocation timing**, not a Java compiler error. Consider splitting `clean verify` and the aggregator CLI command into two steps.

### Step 6 — Determine Report/Output Scope

If reports overwrite one another or multiple modules write to the same path:

- Per-module tasks should output under module `${project.build.directory}`.
- Aggregated tasks need a dedicated report directory and file-writing rules to avoid races/overwrites.
- For parallel `-T`, check plugin thread-safety and locking limits.
- Never disable error checks or skip modules just to turn a report "green."

## 15. Self-Check Quiz

**Question 1.** Root POM has `<modules>core,app</modules>`. If you run `mvn dependency:tree`, does it produce one shared dependency tree for the entire project?  
**Answer:** No. `dependency:tree` is a per-project goal; it produces output in the context of each selected reactor project.

**Question 2.** `help:effective-pom` is marked as an aggregator in docs. What is different when invoking it directly from a Maven 3 reactor root?  
**Answer:** It runs as a single aggregator goal invocation rather than one execution per module.

**Question 3.** If a goal with `aggregator=true` is bound to `verify` in a parent POM, will it always run only once?  
**Answer:** No. Lifecycle bindings can run in each module receiving the execution. `aggregator=true` does not automatically prevent inheritance/repetition.

**Question 4.** Does adding `<inherited>false</inherited>` to plugin config guarantee the aggregator runs after child builds?  
**Answer:** No. It restricts inheritance; timing still follows the phase of the project holding the execution.

**Question 5.** If CI needs aggregated Javadoc across all modules' classes, which workflow is clearest in Maven 3?  
**Answer:** Build/verify the full reactor first; then invoke `javadoc:aggregate` directly in a separate invocation from root.

**Question 6.** How does `-pl :app -am` differ from `-pl :app`?  
**Answer:** `-am` adds reactor prerequisites of `app`, including `core` in the sample project.

**Question 7.** If you pass `-N` at root and run an aggregator goal, is it guaranteed to read all child projects?  
**Answer:** No. `-N` selects a non-recursive reactor, restricting the project set visible to the goal.

**Question 8.** Does a root `packaging=pom` automatically produce a JAR containing `core` and `app`?  
**Answer:** No. Each JAR module packages separately; assembly/shade or a dedicated tool is needed for a combined artifact.

**Question 9.** Do `threadSafe` and `aggregator` mean the same thing?  
**Answer:** No. Thread-safe refers to concurrent execution; aggregator refers to reactor/multi-project execution semantics.

**Question 10.** `app` imports `Greeter`, yet only root `<modules><module>core</module>...` exists. Why can compilation fail?  
**Answer:** Because `<modules>` does not automatically add `core` to `app`'s classpath; `app/pom.xml` needs a `<dependency>` on `core`.

**Question 11.** What does `-pl :core -amd` mean?  
**Answer:** Selects `core` and reactor modules depending on `core`, which in the example includes `app`.

**Question 12.** An aggregator goal generates multiple HTML files. Does that prove Maven invoked the goal multiple times?  
**Answer:** No. Output layout is determined by the plugin; invocation count must be verified separately.

## 16. Checklist When Designing Plugin Executions in Multi-Module Builds

- [ ] Identified **goal name + plugin version** before adding to POM/CI.
- [ ] Read the goal's **aggregator** metadata; did not guess from its name.
- [ ] Distinguished **direct goal invocation** from **phase binding**.
- [ ] Recognized that root aggregator POM and parent POM may share a file yet are two independent relationships.
- [ ] Checked reactor selection from `-pl`, `-am`, `-N`, `-rf`, `-f`, and profiles.
- [ ] Verified `app` declares an actual dependency on `core`.
- [ ] Per-module goals write outputs per module rather than accidentally overwriting one shared path.
- [ ] Aggregated reports run only once all module data they read is ready.
- [ ] Did not treat `aggregator=true` as a substitute for implementing report aggregation logic.
- [ ] If bound in a parent, verified inheritance and execution count in children.
- [ ] In Maven 3 CI, preferred **two invocations** (build then report) when timing matters.
- [ ] Did not enable `-T` before checking goal thread safety and locking.
- [ ] Verified `help:effective-pom`, `dependency:tree`, and logs with the exact same flags.
- [ ] Checked Maven 3/4 versions to avoid extrapolating lifecycle/reactor features across generations.
- [ ] Ran the full Java 17 build and confirmed stdout `app -> Hello from core`.

## 17. Official Resources for Deeper Study

1. [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
2. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
3. [Apache Maven — Introduction to the POM: Aggregation and Inheritance](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
4. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
5. [Apache Maven Help Plugin — help:effective-pom, aggregator goal](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
6. [Apache Maven Help Plugin — help:describe, aggregator goal](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
7. [Apache Maven Dependency Plugin — dependency:tree, per-project goal](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
8. [Apache Maven Javadoc Plugin — javadoc:aggregate, aggregator goal](https://maven.apache.org/plugins/maven-javadoc-plugin/aggregate-mojo.html)
9. [Apache Maven — Maven Plugin Descriptor / aggregator Metadata](https://maven.apache.org/ref/4-LATEST/compat/maven-plugin-api/plugin.html)
10. [Apache Maven — Aggregator Plugins historical design](https://cwiki.apache.org/confluence/spaces/MAVENOLD/pages/9798429/Aggregator%2BPlugins)
11. [Apache Maven JIRA — MNG-6336: Aggregator Mojo in lifecycle](https://issues.apache.org/jira/browse/MNG-6336)
12. [Apache Maven — Maven 4 Multiple Subprojects Guide](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
13. [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)

**Final takeaway:** In Maven 3, `aggregator=true` on a Mojo allows a goal to run **once during direct CLI invocation on a reactor**. However, lifecycle bindings, inheritance, reactor selection, and per-project build timing still govern what actually happens. To produce an aggregated report after all modules finish building, design **both scope and timing properly**, rather than relying solely on the word `aggregate`.
