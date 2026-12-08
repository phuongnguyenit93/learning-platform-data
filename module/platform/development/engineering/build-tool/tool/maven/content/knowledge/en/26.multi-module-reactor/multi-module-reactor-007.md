# Using `-am` to Build Upstream Input Modules in the Maven Reactor

## 1. The Problem: Building One Module While Missing the Modules It Depends On

In a multi-module Maven project, you may have three linked modules:

~~~text
foundation  ──►  service  ──►  cli

   (provides)     (uses foundation)
                       cli uses service
~~~

The arrows in this diagram indicate the **direction of providing to a downstream module**, not the direction dependencies are written in the POM. From Maven's perspective, `cli` **depends on** `service`, and `service` **depends on** `foundation`.

You want to build only the `cli` application without building unrelated modules. If you run:

~~~bash
mvn -pl :cli package
~~~

Maven may fail because it cannot find the `service` or `foundation` artifacts in local/remote repositories; worse yet, it may succeed using an **old** dependency version installed previously.

The right command when you want to build all required modules **from current sources inside the same Reactor** is:

~~~bash
mvn -pl :cli -am package
~~~

Here:

- `-pl` is short for `--projects`: selects the Maven projects/modules you want to build.
- `:cli` is a selector by **`artifactId`**; the colon is part of the selector syntax.
- `-am` is short for `--also-make`: additionally builds the Maven projects in the Reactor **that the selected projects require**.
- `package` is the lifecycle phase executed for all projects selected into the build.

This Knowledge article belongs to the **Multi-Module Reactor** topic and focuses deeply on the meaning, conditions, limits, and usage of `-am`, without confusing it with `-amd` or building the full Reactor.

**Expected learning outcomes:**

1. Understand how the Reactor collects modules, orders them, and executes the build.
2. Know when `-pl ... -am` is needed and why `-pl` alone can use stale dependencies.
3. Distinguish **upstream modules** (inputs) from **downstream modules** (consumers).
4. Understand `-am` only considers projects currently in the Reactor, rather than downloading source for every dependency from the internet.
5. Build a Java 17 Maven project with a root aggregator, three sequentially dependent modules, and one independent module.
6. Run `-pl`, `-am`, `-amd`, `test`, `package`, `install` commands and accurately predict the Reactor Build Order.
7. Distinguish aggregation, inheritance, dependency graph, and `dependencyManagement`.
8. Troubleshoot picking the wrong POM, missing modules, mismatched dependency versions, upstream test failures, and multi-module builds in CI.

Scope: **Apache Maven 3.x**, POM model 4.0.0, Java 17. Maven 4 differs in project root discovery and subproject selection, so do not arbitrarily apply Maven 4-specific behaviors to this lesson.

## 2. What Is the Maven Reactor?

In Maven, an aggregator POM with `<modules>` can collect multiple Maven projects. The overall execution mechanism is called the **Reactor**.

According to the official Apache Maven guide, the Reactor performs three key tasks:

1. **Collect** the Maven projects/modules available in the build.
2. **Sort** the projects so required modules are built before dependent modules.
3. **Build** the selected set of projects according to the required order and phases/goals.

A root aggregator typically has:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>cli</module>
    <module>tools</module>
    <module>service</module>
    <module>foundation</module>
</modules>
~~~

The `<module>` element is a **relative directory path** containing a module POM, not a groupId name or dependency coordinates. If `cli/pom.xml` exists, `<module>cli</module>` is valid.

**Being present in `<modules>` does not automatically create dependencies between modules.** To state that `cli` uses `service`, module `cli` must declare a dependency (or another relationship recognized by the Maven Reactor such as a plugin/build extension, depending on the scenario).

### Reactor vs. Local Maven Repository

- **Reactor:** the set of projects participating in the **current Maven invocation**.
- **Local repository:** cache/artifacts store installed at `~/.m2/repository` or a custom path.
- **Remote repository:** stores such as Maven Central or an internal repository.

`-am` only adds **projects from the Reactor** to the build set. It does not mean Maven fetches dependency source code from remote repositories. If an external dependency is outside the Reactor, Maven resolves it via the usual repository mechanism.

## 3. `-pl` Selects the Project; `-am` Expands to Inputs

Common syntax:

~~~bash
mvn -pl :cli -am clean package
~~~

Full form:

~~~bash
mvn --projects :cli --also-make clean package
~~~

In Maven 3, there are several ways to specify a project in `-pl`:

| Selector | Meaning | When Useful |
| --- | --- | --- |
| `-pl cli` | Selects the module by **relative path** `cli`. | Clear directory layout from the root aggregator. |
| `-pl :cli` | Selects the project by **`artifactId`** `cli`. | Wanting independence from simple directory paths. |
| `-pl dev.example:cli` | Selects by **`groupId:artifactId`**. | Duplicate `artifactId`s exist in the Reactor. |
| `-pl :cli,:tools` | Selects **multiple** projects, comma-separated. | Wanting to build several targets at once. |

The `:` in `:cli` is critical: a bare selector like `cli` is a path, not automatically an `artifactId`. If the folder name differs from `artifactId`, `-pl cli` and `-pl :cli` can select different things or one command can fail.

### Logical Meaning

Suppose dependencies are:

~~~text
foundation
   ▲
   │ dependency
service
   ▲
   │ dependency
cli

tools (independent)
~~~

When you select `-pl :cli`:

~~~text
Selected only: cli
~~~

When you add `-am`:

~~~text
Initial selection: cli
Inputs in Reactor: service, foundation
Required parent POMs in Reactor: parent aggregator if present
Not needed: tools
~~~

Maven sorts so `foundation` builds before `service`, then `cli`. The independent module `tools` does not participate unless selected explicitly or required by a relationship.

**There is no rule "`-am` = build every earlier module in the `<modules>` list."** `-am` relies on **relationships between projects**, not merely earlier/later position in XML.

## 4. Graph of Input and Output Modules

Let us call:

- **Upstream modules**: modules providing dependencies/inputs to the selected module.
- **Downstream modules**: modules depending on the selected module.

For the chain:

~~~text
foundation -> service -> cli
~~~

we have:

| Module Considered | Upstream (Needed from It) | Downstream (Needs It) |
| --- | --- | --- |
| `foundation` | No upstream library module in diagram | `service`, indirectly `cli` |
| `service` | `foundation` | `cli` |
| `cli` | `service`, indirectly `foundation` | None |
| `tools` | None | None |

This graph is a **module dependency graph**, not a runtime call graph. A project can still depend on external libraries like JUnit, yet they are not reactor modules in the demo.

### `-am` and `-amd` Point in Opposite Directions

| Flag | Long Name | Scope |
| --- | --- | --- |
| `-am` | `--also-make` | Also builds projects that the selected projects **need**. |
| `-amd` | `--also-make-dependents` | Also builds projects that **depend on** the selected projects. |

For example:

~~~bash
mvn -pl :cli -am package
~~~

selects `cli` and upstream `service`, `foundation`.

Conversely:

~~~bash
mvn -pl :foundation -amd package
~~~

targets `foundation` and downstream `service`, `cli`. In the demo, `tools` is independent and is not selected. `-amd` is suitable when modifying a core library and checking whether consuming modules still build/test.

**Caution:** in real graphs with complex dependency branches, inspect Reactor Build Order/Summary. Do not guess the final list from a simple diagram when a project has plugin dependencies, parents, profiles, or nested submodules.

## 5. Reactor Sorts by Actual Relationships, Not Only XML Order

Apache Maven 3 describes the relationships considered by the Reactor when sorting projects:

- A project's dependency on another module in the same build.
- A plugin declaration if the plugin is also a module in the build.
- A plugin dependency on a module in the build.
- A build extension using a module in the build.
- A POM parent relationship when the parent is a project in the build.
- `<modules>` order as a tie-breaker when none of the relationships above force another order.

**Important:** only references that are actually instantiated affect Reactor sorting. Merely listing a dependency in `<dependencyManagement>` or a plugin in `<pluginManagement>` **does not create a dependency edge** and does not force the Reactor to build that module first.

For example, the root POM intentionally places `cli` before `foundation`:

~~~xml
<modules>
    <module>cli</module>
    <module>tools</module>
    <module>service</module>
    <module>foundation</module>
</modules>
~~~

If `cli` declares a dependency on `service` and `service` declares a dependency on `foundation`, the Reactor still must order `foundation` and `service` before `cli`. Never rely on module order in the root POM to patch missing dependencies: fix the **proper dependency declarations**.

### Aggregation and Inheritance Are Two Distinct Concepts

**Aggregation** is the root POM having `<modules>` to collect projects.

**Inheritance** is a child module declaring `<parent>` to inherit `groupId`/`version`/`properties`/`pluginManagement` and other eligible POM sections.

A project can be aggregated without **needing** to inherit that aggregator POM; conversely, a module can have a parent POM while the current root build does not aggregate every module in the repository. In the demo, root is both **aggregator and parent** for simplicity.

Root having `packaging=pom` does not make root a Java JAR. Root typically manages shared configuration and produces its own POM artifact.

## 6. Java 17 Example: Four Modules, Three Sequential Dependencies

Let us create the project:

~~~text
maven-am-demo/
├── pom.xml
├── foundation/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/example/foundation/MessageSource.java
│       └── test/java/dev/example/foundation/MessageSourceTest.java
├── service/
│   ├── pom.xml
│   └── src/main/java/dev/example/service/GreetingService.java
├── cli/
│   ├── pom.xml
│   └── src/main/java/dev/example/cli/Main.java
└── tools/
    ├── pom.xml
    └── src/main/java/dev/example/tools/ToolsMain.java
~~~

Module roles:

- `foundation`: provides a message builder function.
- `service`: uses `foundation` to build a greeting.
- `cli`: uses `service` to print the greeting.
- `tools`: independent application module, **unrelated to CLI**; lets you observe whether `-am` selects extra modules.

There is a JUnit 5 test in `foundation` to verify that when `-am` selects upstream, the **`test` lifecycle phase also runs for the upstream input module**, rather than merely pulling an artifact from cache.

### 6.1. Complete Root `pom.xml`

Create `maven-am-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>maven-am-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>cli</module>
        <module>tools</module>
        <module>service</module>
        <module>foundation</module>
    </modules>

    <properties>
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
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Why intentionally place `cli` before `foundation` in `<modules>`?** To prove Maven does not force modules to build in declaration order when a dependency graph exists. The root POM manages Compiler/Surefire/JAR plugin versions, yet the `pluginManagement` section **does not automatically create module dependency relationships**.

### 6.2. `foundation/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-am-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>foundation</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Here the parent supplies `groupId`, `version`, and plugin versions; the module only adds `artifactId` `foundation` and the test dependency. JUnit from the Maven repository is an **external dependency**, not a module built from source by `-am` in the demo.

### 6.3. `foundation/src/main/java/dev/example/foundation/MessageSource.java`

~~~java
package dev.example.foundation;

public final class MessageSource {
    private MessageSource() {
    }

    public static String message(String name) {
        return "Hello " + name + " from foundation";
    }
}
~~~

This is valid Java 17 code with no external runtime dependencies.

### 6.4. `foundation/src/test/java/dev/example/foundation/MessageSourceTest.java`

~~~java
package dev.example.foundation;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MessageSourceTest {
    @Test
    void buildsMessage() {
        assertEquals(
                "Hello Maven from foundation",
                MessageSource.message("Maven"));
    }
}
~~~

The class name `MessageSourceTest` matches Maven Surefire's discovery convention; JUnit Jupiter 5.11.4 runs the test. When `foundation` participates in a build up to the `test` phase or later (such as `package`/`verify`), this test method is verified.

**Do not conclude from a single test log line alone that every module was built.** The Reactor Summary is where you inspect which modules participated.

### 6.5. `service/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-am-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>service</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>foundation</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

This is an **actual dependency edge** in the Reactor: `service` needs `foundation`. The expression `${project.version}` evaluates to `service`'s inherited version, `1.0-SNAPSHOT`.

**Important:** if you omit the dependency from `service` completely and only declare `foundation` in the parent's `dependencyManagement`, `service` Java code cannot import `MessageSource` automatically. `dependencyManagement` only manages the version/scope/etc. of a dependency **when the dependency is declared**.

### 6.6. `service/src/main/java/dev/example/service/GreetingService.java`

~~~java
package dev.example.service;

import dev.example.foundation.MessageSource;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String name) {
        return MessageSource.message(name) + " via service";
    }
}
~~~

This method calls a class from `foundation`. Maven must provide `foundation` when compiling `service`. The `-am` option allows building the fresh source version of `foundation` within the same invocation instead of hoping the local repository already has a matching artifact.

### 6.7. `cli/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-am-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>cli</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>service</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

`cli` depends **directly** on `service`. `service` depends on `foundation`, so `foundation` is an **indirect/transitive** dependency of `cli`. `-am` must traverse required dependency modules in the Reactor graph, not just the module one edge away from the selected project.

### 6.8. `cli/src/main/java/dev/example/cli/Main.java`

~~~java
package dev.example.cli;

import dev.example.service.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingService.greet("Maven"));
    }
}
~~~

The program prints a greeting constructed across two upstream modules. It uses no libraries outside the JDK other than the declared reactor modules themselves.

### 6.9. `tools/pom.xml` — Independent Module

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-am-demo</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>tools</artifactId>
</project>
~~~

`tools` declares no dependencies on `foundation`, `service`, or `cli`. Even though it sits in root `<modules>`, it is **not an upstream input of CLI**.

### 6.10. `tools/src/main/java/dev/example/tools/ToolsMain.java`

~~~java
package dev.example.tools;

public final class ToolsMain {
    private ToolsMain() {
    }

    public static void main(String[] args) {
        System.out.println("Tools module");
    }
}
~~~

This class merely illustrates that project `tools` can build independently. It is not called by CLI, and in `-pl :cli -am`, module `tools` is absent from the set of built projects.

## 7. Lab A — Building the Full Reactor

From directory `maven-am-demo` containing root `pom.xml`:

~~~bash
mvn --version
java -version
mvn clean package
~~~

A command **without `-pl`** normally builds all projects collected by the aggregator:

~~~text
maven-am-demo (parent/aggregator)
foundation
service
cli
tools
~~~

With the declared dependency graph, `foundation` must precede `service` and `service` must precede `cli`. Because `tools` is independent, its position relative to unrelated modules depends on `<modules>` order or how the Reactor sorts. **Do not treat a single full ordering of all five modules as a strict assertion when multiple orders are valid.**

Upon success:

- `foundation/target/classes` has `MessageSource.class`.
- `service/target/classes` has `GreetingService.class`.
- `cli/target/classes` has `Main.class`.
- `tools/target/classes` has `ToolsMain.class`.
- Surefire in `foundation` reports a total of **1 test, 0 failures, 0 errors, 0 skipped**.
- The module JARs produce `foundation-1.0-SNAPSHOT.jar`, `service-1.0-SNAPSHOT.jar`, `cli-1.0-SNAPSHOT.jar`, and `tools-1.0-SNAPSHOT.jar`.

These are **expected outcomes** for the lesson's sources/POMs, not a fixed full Maven log. Paths, durations, and independent project ordering vary by build.

## 8. Lab B — `-pl` Only, Without `-am`

Run in root:

~~~bash
mvn -pl :cli package
~~~

The requested project set is only `cli`. Maven will **not automatically build all upstreams from source** just because code in that module imports them. It attempts to resolve `dev.example:service:1.0-SNAPSHOT` and related dependencies via Maven's standard resolution.

Two typical outcomes exist:

1. **No matching artifact in repositories** → building `cli` fails because `service` or parent/dependency metadata cannot be resolved.
2. **Stale artifacts already exist in the local repository** → the build may pass yet use an old binary version, failing to reflect recent source edits in `service` or `foundation`.

Therefore documentation should never claim "`mvn -pl :cli package` always fails" or "always uses fresh source." The outcome depends on cache/repositories and project context.

### Why Is Building Only `cli` Misleading?

Suppose you modified:

~~~java
return MessageSource.message(name) + " via service";
~~~

in `GreetingService.java` yet only ran `mvn -pl :cli package`. If Maven picks up a previously installed `service-1.0-SNAPSHOT.jar`, the bytecode running **does not necessarily** include the new change. `-am` is the way to force upstream reactor projects to join the same build invocation.

**Do not use build success alone as proof that upstream source was recompiled.** Inspect the Reactor Build Order/Summary.

## 9. Lab C — `-pl :cli -am`: Building Inputs Too

Key command:

~~~bash
mvn -pl :cli -am clean package
~~~

Maven selects `cli` and then expands the set to upstream projects present in the Reactor:

~~~text
maven-am-demo (parent POM)
foundation
service
cli
~~~

**`tools` is not selected**, because it does not satisfy any dependency of CLI.

### Mandatory Graph Order

In this example, constraints to satisfy:

~~~text
parent POM
   │
   ▼
foundation
   │
   ▼
service
   │
   ▼
cli
~~~

Because all three modules share the same parent POM in the Reactor and have a clear dependency chain, the order above is expected. To verify, look for `Reactor Build Order` and `Reactor Summary` in the Maven log.

An **illustrative summary**:

~~~text
[INFO] Reactor Build Order:
[INFO] maven-am-demo
[INFO] foundation
[INFO] service
[INFO] cli
...
[INFO] Reactor Summary:
[INFO] maven-am-demo ........................ SUCCESS
[INFO] foundation ........................... SUCCESS
[INFO] service .............................. SUCCESS
[INFO] cli .................................. SUCCESS
[INFO] BUILD SUCCESS
~~~

Display names, dots, versions, and durations in real logs may differ. **What is verifiable is the project set and build-order relationships**, not exact whitespace matching.

### What If `tools/target` Still Exists?

Suppose you ran a full build earlier and then ran a selective build. Because `tools` was not selected, old files in `tools/target` can still remain on disk; seeing that directory **does not prove** `tools` was built in the current `-pl :cli -am` command.

More importantly, `clean` in a selective reactor build runs only on the executed projects. It does not clean every `target` directory of unselected modules. To confirm whether a module participated, read the Reactor Summary for **that exact invocation**, rather than inferring from old files.

## 10. Verifying the Java 17 Output

Once:

~~~bash
mvn -pl :cli -am clean package
~~~

has built successfully, run Java with all three module outputs on the classpath.

### Linux/macOS (Bash)

~~~bash
java -cp "cli/target/classes:service/target/classes:foundation/target/classes" dev.example.cli.Main
~~~

### Windows PowerShell

~~~powershell
java -cp "cli\target\classes;service\target\classes;foundation\target\classes" dev.example.cli.Main
~~~

**Exact program stdout:**

~~~text
Hello Maven from foundation via service
~~~

Why all three directories are required:

- `cli/target/classes` holds `Main.class`.
- `service/target/classes` holds `GreetingService.class`.
- `foundation/target/classes` holds `MessageSource.class`.

The classpath separator is `:` on Linux/macOS and `;` on Windows. On Windows, quote the argument so the shell does not interpret the semicolon as a PowerShell command separator.

**Do not run `java -jar cli/target/cli-1.0-SNAPSHOT.jar` in the demo**: the default JAR Plugin does not add a `Main-Class` manifest entry and does not bundle reactor dependencies into one JAR. Running via `java -cp` matches the existing main classes and classpath.

### Using JARs Instead of Directories Also Works

After `package` you can run (Linux/macOS):

~~~bash
java -cp "cli/target/cli-1.0-SNAPSHOT.jar:service/target/service-1.0-SNAPSHOT.jar:foundation/target/foundation-1.0-SNAPSHOT.jar" dev.example.cli.Main
~~~

The result is still:

~~~text
Hello Maven from foundation via service
~~~

However, this holds only if the JARs were built as in the demo. If a project uses Shade, Assembly, or plugins altering archives, verify the appropriate classpath and artifacts.

## 11. Lab D — Checking Whether Upstream Tests Run

Run:

~~~bash
mvn -pl :cli -am clean test
~~~

Because `-am` includes `foundation` in the Reactor build, Maven executes the lifecycle up to the `test` phase for that module, so `MessageSourceTest` runs per Surefire configuration.

You should see output equivalent in meaning to:

~~~text
Running dev.example.foundation.MessageSourceTest
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
~~~

This is an **illustrative plugin log**, not fixed full stdout. When building only through `test`, JAR files produced by `package` may not exist yet, yet classfiles in each module's `target/classes` are already compiled, enough to run `java -cp` as in Section 10.

### `-DskipTests` Does Not Disable `-am`

For example:

~~~bash
mvn -pl :cli -am -DskipTests package
~~~

`-am` still selects upstream modules as before. `-DskipTests` asks compatible test plugins **not to execute tests**; test sources can still be compiled. Never use `-DskipTests` as a way to select modules or drop upstreams from the Reactor.

The `-Dmaven.test.skip=true` option typically skips both **test compilation** and test execution in plugins supporting it. That differs from `-DskipTests`, yet neither **changes `-am`'s dependency direction**.

**Skipping tests is not recommended for release/CI verification** merely to shorten Reactor Build Order or bypass a unit test failure in an upstream module.

## 12. Lab E — Building Only up to `service`

Command:

~~~bash
mvn -pl :service -am clean package
~~~

Expected projects:

~~~text
maven-am-demo
foundation
service
~~~

`cli` is a **downstream consumer** of `service`, so it is not selected by `-am`. `tools` is independent and is also not selected.

If you only edited `service` and want to build it with its inputs, this is the right command. If you want to test **whether CLI consuming `service` still works**, consider `-amd` or targeting `cli` instead of just `-am` on `service`.

## 13. Lab F — The Reverse Direction with `-amd`

Run:

~~~bash
mvn -pl :foundation -amd clean package
~~~

`-amd` stands for **also make dependents**: in addition to `foundation`, the Reactor finds projects that **depend on it**, directly or across module chains. In the demo, this includes `service` and `cli`. Independent `tools` does not need to be selected.

| Command | Root Target | Expansion Direction | Expected Application Modules |
| --- | --- | --- | --- |
| `-pl :cli -am` | `cli` | Upstream | `foundation`, `service`, `cli` |
| `-pl :service -am` | `service` | Upstream | `foundation`, `service` |
| `-pl :foundation -am` | `foundation` | Upstream | `foundation` |
| `-pl :foundation -amd` | `foundation` | Downstream | `foundation`, `service`, `cli` |
| `-pl :tools -am` | `tools` | Upstream | `tools` |

In the example, the root parent POM can appear as a needed project because children inherit it. The table focuses on **application/JAR modules**, omitting parent from each cell.

When moving to a project with complex dependency branches, `-amd` expands strictly along the dependents direction; do not infer that it also automatically adds every upstream of every dependent the way `-am` does. If both groups are needed in one job, pick flags and project sets per Maven version capabilities, and check the Reactor Summary and actual build.

## 14. Selecting Multiple Modules with `-pl` and `-am`

You can select both CLI and Tools:

~~~bash
mvn -pl :cli,:tools -am package
~~~

The initial set has two modules; `-am` adds `cli`'s upstreams, while `tools` is retained because the user selected it:

~~~text
foundation
service
cli
tools
(+ parent POM per Reactor relationship)
~~~

Maven builds each project **once per invocation**, even when it is a dependency needed by multiple selected modules. This is an advantage over manually running `mvn install` per module, which easily causes duplicate builds and inconsistent outputs.

### Avoiding Selector Typos

For example:

~~~bash
mvn -pl :clii -am package
~~~

will not "fuzzy-match" `cli`. Maven 3 reports an error that the selected project was not found in the Reactor. Check the real `artifactId`, the `:`, the path, and the root POM. If inside a subdirectory, path selectors can depend on how you specify the aggregator.

## 15. Root Working Directory and `-f`

Commands in this lesson are run from **root `maven-am-demo`**. If standing inside module `cli`, Maven 3 normally lacks full aggregator/root Reactor context via `mvn -am package` alone.

To specify the root POM while in `cli/`:

~~~bash
mvn -f ../pom.xml -pl :cli -am clean package
~~~

`-f` is short for `--file`: tells Maven to start from the specified POM, in this case the root aggregator. Modules are then collected according to root's `<modules>`.

**Do not confuse:**

- `-f ../pom.xml`: chooses the POM for Maven to initialize the project/Reactor.
- `-pl :cli`: selects the project to build from the collected set.
- `-am`: expands to input projects within that set.
- `package`: phase to execute for the projects after selection.

If a terminal is opened inside a nested module, multiple aggregator POMs exist, or CI uses a different working directory, explicitly log `pwd`/working directory and the full Maven command. Many "selected project not found in Reactor" errors come from Maven looking at the **wrong aggregator POM**, not from `-am` being broken.

## 16. `-am` Does Not Automatically Install Artifacts into the Local Repository

The command:

~~~bash
mvn -pl :cli -am package
~~~

runs through the `package` phase for selected projects, creating required JARs in `target`. It **does not automatically perform `install`**.

If you truly want to put artifacts of selected projects and upstreams into the local Maven repository:

~~~bash
mvn -pl :cli -am install
~~~

This is a lifecycle build through `install`. In the demo, required artifacts/POMs are installed per Maven policy into the local repository (typically under `~/.m2/repository/dev/example/...`), while `tools` is not installed because it was not selected.

### Why Does a `package` Build Still Resolve Dependencies Inside the Reactor?

When Maven builds multiple modules in the same invocation, it can use projects/artifacts currently produced by the Reactor to resolve **intra-reactor dependencies**, instead of forcing you to `mvn install` upstreams beforehand. That is the practical goal of `-pl ... -am`.

If you switch to a new invocation selecting only `cli` without `-am`, Maven will require dependencies already installed in repositories. Thus "ran `package` with `-am` yesterday" does not mean today you can drop `-am` and reliably resolve every upstream.

### Do Not Confuse `install` with `deploy`

`mvn deploy` can push artifacts to a remote repository **if the project has appropriate `distributionManagement` or repository config and you have permissions**. Never run `mvn -pl :cli -am deploy` as a harmless experiment on a real system: it can publish the selected upstream modules as well.

To practice `-am`, `clean package` or `clean verify` is safer and requires no publishing.

## 17. Why Doesn't `-am` Automatically Solve Every Dependency Error?

### 17.1. Dependencies Outside the Reactor

If `service` depends on `org.apache.commons:commons-lang3` and root `<modules>` has no Maven project building `commons-lang3`, `-am` does not download `commons-lang3` source to build it. Maven still fetches the binary artifact from repositories via the normal mechanism.

**Reactor scope** decides which upstreams are built; **dependency resolver** decides where external artifacts are fetched from. The two mechanisms are related, yet distinct.

### 17.2. Module Not in Active `<modules>`

Suppose directory `another-library` exists yet is not collected by the root aggregator; `-am` cannot guess it is an input module just because the folder contains a `pom.xml`.

If modules are declared inside a Maven profile and that profile is inactive, the Reactor set will also differ. Inspect the root POM, active profiles, and Reactor Build Order.

### 17.3. Version Mismatch

`cli` depends on:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>service</artifactId>
    <version>2.0-SNAPSHOT</version>
</dependency>
~~~

yet module `service` has project version `1.0-SNAPSHOT`. Even though `service` source exists in the Reactor, the **coordinates do not match**, so Maven attempts to resolve `2.0-SNAPSHOT` from repositories and will not use the current module source as you expected.

This is an **intentionally wrong POM snippet** to explain the issue; do not insert it into the runnable `cli/pom.xml`. Fix the dependency version to match the real module, or use an appropriate version management mechanism.

### 17.4. Missing Actual Dependency Declaration

`service` only has a Java import:

~~~java
import dev.example.foundation.MessageSource;
~~~

without declaring `<dependency>` on `foundation` in `service/pom.xml`. The Reactor cannot identify the dependency solely from source imports; the compiler will also lack the classpath entry. **`-am` does not scan all Java sources to infer Maven dependencies.**

### 17.5. Unresolved Parent POM

The root aggregator and Maven parent do not have to be the same POM. If a module uses an external parent absent from local/remote repositories, Maven must resolve the parent via `relativePath` or repositories; `-am` does not fix all parent resolution errors.

In the demo, each module has:

~~~xml
<relativePath>../pom.xml</relativePath>
~~~

so Maven finds the parent at root. If CI checks out only one module without the root POM, inheritance config may fail to resolve.

### 17.6. Plugin, JDK, Test, or Config Errors Unrelated to Module Selection

`-am` only expands the project set; it does not fix:

- Maven plugin versions incompatible with the JDK.
- Failing unit test assertions in an upstream module.
- Missing resources or source compile errors.
- External dependencies unreachable due to repository/proxy issues.
- Cyclic dependencies preventing the Reactor from sorting.
- Insufficient CI memory or timeouts.

Do not treat `-am` as a "fix every build failure" flag. First determine whether the error comes from a **missing reactor upstream** or another root cause.

## 18. Dependency Graph Differs from `dependencyManagement`

A parent POM can manage a version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>foundation</artifactId>
            <version>1.0-SNAPSHOT</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is **dependency parameter management**. It does not automatically add `foundation` to the classpath of every child module.

`service` still needs:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>foundation</artifactId>
    </dependency>
</dependencies>
~~~

when actually using classes from `foundation`. This is an **alternative** to declaring explicit versions in runnable POMs: when the version is managed by the parent, the child dependency can omit `<version>`.

Similarly, `pluginManagement` manages versions/configuration when plugins are used, yet **does not automatically place dependency edges between modules**. Apache Maven documentation emphasizes that Reactor sorting examines instantiated references rather than using management-only entries to sort projects.

## 19. `-am` and Other Reactor Features

### 19.1. `-N` / `--non-recursive`

~~~bash
mvn -N validate
~~~

Builds only the current project without creating a recursive Reactor build from `<modules>`. If you need `-am` to find upstream sibling projects, `-N` works against that goal because it shrinks the collected project scope.

### 19.2. `-rf` / `--resume-from`

When a module fails in the Reactor, Maven may suggest resuming from that module:

~~~bash
mvn -rf :service package
~~~

However, resuming **does not mean** rebuilding all of its prerequisites. If upstream modules were not installed and the new build excludes them from the Reactor, dependency resolution can fail. In Maven 3, a clearer and usually more reliable way when needing to rebuild dependent parts is selecting the target with `-am`:

~~~bash
mvn -pl :cli -am package
~~~

This command may do more work than a partial resume, yet guarantees the target and its Reactor upstreams are evaluated together. When optimizing CI for large projects, choose based on error logs and actual artifact state rather than blindly resuming every case.

### 19.3. `-T` / `--threads`

~~~bash
mvn -T 2 -pl :cli -am package
~~~

`-T 2` enables the Maven reactor to build in parallel when modules are **independent**. It does not erase dependency order: `foundation` must still build before `service` needs it, and `service` before `cli`. For a linear chain, increasing threads may yield no speedup.

In graphs with independent branches, modules can run concurrently once prerequisites are ready. Do not set `-T` high without accounting for RAM, CPU, concurrent tests, and resource contention.

### 19.4. `-fae`, `-ff`, `-fn`

Reactor failure-handling options:

- `-ff` / `--fail-fast`: stop early when a module fails; typical default behavior.
- `-fae` / `--fail-at-end`: try building other unblocked modules and report aggregate errors at the end.
- `-fn` / `--fail-never`: attempt not to return a failing exit status for the entire Maven invocation; **very dangerous** if CI relies solely on exit code to mark PASS.

They **do not alter `-am`'s core objective**. If `foundation` fails compilation, `service` or `cli` still will not have a valid dependency just by passing `-fae`. Use fail-at-end to collect additional errors on independent branches, never to ignore a broken prerequisite.

## 20. CI: Choosing the Right Upstream Set, Avoiding Stale Dependencies

### CI for a CLI Application

From the repository root, a pipeline can run:

~~~bash
mvn --batch-mode -pl :cli -am clean verify
~~~

This checks both upstream `foundation` and `service` in the current build context. If unit test `MessageSourceTest` fails, the job fails before completing `cli`; that is the right signal because CLI depends on a broken foundation.

**There is no need to run `install` in every CI step** if the goal is merely verifying reactor source. `install` can be used when another job requires artifacts via the local repository, yet also risks polluting caches with stale SNAPSHOTs. In a single from-source build, `-am` enables intra-Reactor dependency resolution.

### CI Testing Core Library Changes

If a commit modifies `foundation`, you can use:

~~~bash
mvn --batch-mode -pl :foundation -amd clean verify
~~~

to select **dependents**. In the demo, both `service` and `cli` depend on `foundation`. However, in complex build graphs, confirm the project set in Reactor Build Order, especially when parent/plugin modules exist or part of the modules are out of current scope.

### Using Caches Properly

The local repository is a useful cache, yet is not the source of truth for recently edited source modules:

- `-pl :cli` alone may consume a stale installed artifact of `service`.
- `-pl :cli -am` brings upstream source projects into the same build to accurately resolve internal dependencies.
- External dependencies may still need downloading or reading from cache.
- `--offline` / `-o` works only when required dependencies/plugins are already cached; `-am` cannot synthesize missing external artifacts.

### Do Not Treat File Timestamps as Sole Proof

A file in `tools/target` may remain from a previous build, while `service/target` was newly generated. Preserve **command, commit, Maven/JDK versions, and Reactor Summary** to know which modules actually built in the job.

## 21. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `-pl :cli package` reports unresolved `service`. | No upstream artifact in repo; missing `-am`. | Run from root with `-pl :cli -am package`. |
| `-pl :cli package` PASSES yet misses new changes. | Maven used a stale installed upstream dependency. | Use `-am`, inspect reactor summary and class outputs. |
| Even with `-am`, `foundation` is missing. | `foundation` not in Reactor, version mismatch, or missing real dependency. | Check root modules, service dependency, and coordinates. |
| Maven reports selected project not found. | Wrong POM, wrong selector/path/artifactId. | Use root `-f`, `-pl :cli`, or full coordinates. |
| `-am` builds too many modules. | Target has many real Reactor dependencies or multiple projects selected. | Inspect Reactor dependency graph; do not drop prerequisites recklessly. |
| `-am` does not build `tools`. | `tools` is an independent module. | Expected behavior; pass `-pl :tools` if you want to build it. |
| `-am` does not build modules depending on `foundation`. | `-am` is upstream; dependents are downstream. | Use `-amd` for that need. |
| Reordering `<modules>` does not fix compile failure. | Missing dependency declaration or version mismatch. | Fix module POM; Maven computes topological order automatically. |
| `-DskipTests` still builds upstream modules. | Skipping tests differs from selecting projects. | Use proper `-pl`/`-am`; do not confuse test skipping with module skipping. |
| `mvn -pl :cli -am test` produces no JAR. | Phase `test` precedes `package`. | Use `package` if archives are needed. |
| `mvn -pl :cli -am package` leaves no artifact in `~/.m2`. | `package` does not execute `install`. | Use `install` when local artifacts are needed. |
| `java -jar cli-...jar` fails despite build success. | JAR has no `Main-Class` and does not bundle dependencies. | Use `java -cp` as shown or configure an archive/launcher. |
| `-am` does not fetch dependencies outside Maven Central. | External dependency has no source project in Reactor. | Check repositories/settings/network. |
| Module depends on a different version than source. | GAV mismatch; Reactor project does not satisfy that dependency. | Align versions/`dependencyManagement`. |
| Builds fast locally, fails on clean CI. | Local repository has stale SNAPSHOT cache. | Run selective reactor `-am` and test in a clean environment. |
| `-T 4` is no faster with 3 sequentially dependent modules. | Graph is essentially serial. | Reduce threads or parallelize only independent branches. |
| `-rf` fails with missing dependency on resume. | Resume did not rebuild needed upstream artifacts. | Re-run `-pl :target -am` or prepare prerequisites properly. |
| Upstream test FAIL blocks CLI from building. | Upstream test lifecycle ran via `-am`. | Fix the test or adjust workflow/phase intentionally; do not mask errors. |
| Project declares only `dependencyManagement` with no actual dependency. | Management does not create a classpath edge. | Declare `<dependency>` in the consuming module. |
| Building with `-N` hides sibling modules. | Non-recursive turns off Reactor recursion. | Omit `-N` so `-am` has the full module set. |

## 22. Checklist for Using `-am` Properly

Before running a selective build:

- [ ] Standing at the root aggregator or using `-f` pointing to the right root POM.
- [ ] `<modules>` contains required upstream projects in the active Reactor.
- [ ] Target specified unambiguously via path, `:artifactId`, or `groupId:artifactId`.
- [ ] Used `-pl` to explicitly select the target.
- [ ] Used `-am` when source of prerequisite reactor modules is needed.
- [ ] Distinguished `-am` (upstream) from `-amd` (downstream dependents).
- [ ] Dependencies in each module are genuinely declared and versions match the Reactor.
- [ ] Do not assume `dependencyManagement`/`pluginManagement` automatically creates module dependencies.
- [ ] Selected the right lifecycle phase: `test`, `package`, `verify`, or `install`.
- [ ] If upstream tests should run, did not accidentally skip tests.
- [ ] Inspected Reactor Build Order and Reactor Summary for the **current run**.
- [ ] Never use stale `target` files in unselected modules to guess which projects ran.
- [ ] Checked external dependency resolution separately from Reactor module resolution.
- [ ] In CI, recorded JDK/Maven versions, build command, and commit info.

### Common Shorthand Commands

~~~bash
# Build cli and its Reactor inputs
mvn -pl :cli -am clean package

# Run tests of cli along with upstream modules
mvn -pl :cli -am clean test

# Run verification through verify
mvn -pl :cli -am clean verify

# Install artifacts of cli and upstreams to local repository
mvn -pl :cli -am clean install

# Build service along with foundation, without cli
mvn -pl :service -am package

# From foundation, also build modules depending on foundation
mvn -pl :foundation -amd verify

# Select two targets, plus upstreams for both
mvn -pl :cli,:tools -am package

# When standing inside the cli directory, explicitly specify the root aggregator
mvn -f ../pom.xml -pl :cli -am clean package
~~~

All commands assume the demo project exists, are run from root except the last command, and target a compatible Maven 3. Adjust selectors for real project POMs.

## 23. Practice Exercises with Answers

### Exercise A — Predict the Reactor Project Set

Given the graph:

~~~text
foundation -> service -> cli
tools (independent)
~~~

predict which JAR modules are selected by:

1. `mvn -pl :cli package`
2. `mvn -pl :cli -am package`
3. `mvn -pl :service -am package`
4. `mvn -pl :foundation -am package`
5. `mvn -pl :foundation -amd package`
6. `mvn -pl :cli,:tools -am package`

**Answers:**

| Command | JAR Modules |
| --- | --- |
| (1) | `cli` |
| (2) | `foundation`, `service`, `cli` |
| (3) | `foundation`, `service` |
| (4) | `foundation` |
| (5) | `foundation`, `service`, `cli` |
| (6) | `foundation`, `service`, `cli`, `tools` |

The root parent POM may participate per parent relationships in the Reactor; the table focuses on JAR-producing modules. In real projects, verify against Reactor Build Order rather than relying purely on a prediction table.

### Exercise B — Build the Java 17 Project

1. Create the complete root POM and four module POMs from Section 6.
2. Create classes `MessageSource`, `GreetingService`, `Main`, and `ToolsMain`.
3. Create `MessageSourceTest` in `foundation`.
4. Run `mvn clean package`, observing all modules.
5. Run `mvn -pl :cli -am clean package`, confirming `tools` is absent from the Reactor Summary.
6. Run Java from `target/classes` per the Bash/PowerShell commands in Section 10 and verify stdout `Hello Maven from foundation via service`.
7. Run `mvn -pl :service -am clean package`, confirming `cli` is not built.
8. Run `mvn -pl :foundation -amd clean package`, recording the list of dependents.
9. Run `mvn -pl :cli -am clean test`, confirming tests in `foundation` still run.
10. Explain the difference between `mvn ... package` and `mvn ... install`.

### Exercise C — Stale Cache Bug

Someone modifies `GreetingService.greet` yet builds only:

~~~bash
mvn -pl :cli package
~~~

The command PASSES, yet CLI still prints the old message. Please:

1. Inspect the log to determine whether `service` was built in that invocation.
2. Check dependency versions and whether the local repository holds an old JAR.
3. Run `mvn -pl :cli -am clean package`.
4. Use `java -cp` with the modules' fresh class outputs to verify.
5. Explain why `-am` is usually more reliable than manually running `mvn install` separately across modules without knowing the order.

### Exercise D — Choose a CI Strategy

Team A wants to build a `cli` application along with its source libraries; Team B modifies `foundation` and wants to verify consuming modules; Team C only wants to compile `tools`. Choose:

- `-pl :cli -am` for A.
- `-pl :foundation -amd` for B, and verify prerequisites/repositories per the actual reactor graph.
- `-pl :tools` for C; add `-am` if `tools` has upstream reactor dependencies in a real project.

### Self-Evaluation Questions

- Why can `mvn -pl :cli package` PASS even though `service` source has not been built?
- Does `-am` automatically fetch Java source of an external dependency outside the Reactor from Maven Central?
- How does `-pl cli` differ from `-pl :cli`?
- Does `-am` rely on the dependency graph or `<modules>` order?
- Does `dependencyManagement` automatically create a dependency edge?
- When adding `-am`, can upstream tests run during the `verify` phase?
- If you only need built artifacts in `target`, is running `install` mandatory?
- Why does `-T 4` provide little benefit for a linear chain of modules?
- What need does `-amd` serve differently from `-am`?
- When inside a nested module, which option specifies the root POM?
- Why does the absence of `tools` from the Reactor Summary not guarantee `tools/target` does not exist?

## 24. Summary

**`-am` / `--also-make` is the tool for building input modules required by projects selected with `-pl` within the same Maven Reactor.** It lets you selectively build a target without missing prerequisites and without accidentally consuming stale previously installed SNAPSHOT binaries.

Remember:

~~~text
mvn -pl :cli -am clean package

                 selects cli
                     │
                     ▼
    finds prerequisite modules in Reactor
                     │
                     ▼
       foundation -> service -> cli
                     │
                     ▼
     builds in dependency order, without tools
~~~

Conversely, `-amd` selects projects **that depend on** the target. `-am` does not add external source dependencies, does not turn `package` into `install`, and does not fix wrong versions or missing dependency declarations. Sustainable usage requires **the right aggregator, the right dependency graph, the right selector, the right phase, and inspecting the Reactor Summary**.

## Official Documentation

- Apache Maven 3 — Guide to Working with Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Maven CLI Options Reference (`-pl`, `-am`, `-amd`): https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — Introduction to Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Maven Surefire Plugin — JUnit Platform Examples: https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html
