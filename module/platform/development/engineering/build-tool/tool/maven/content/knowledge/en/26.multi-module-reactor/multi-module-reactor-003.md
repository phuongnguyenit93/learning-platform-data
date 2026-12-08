# Reactor Collection, Sorting, and Building of Modules in Maven

## 1. Overview: The Reactor Is the Multi-Module Build Orchestration Mechanism

When a Maven project consists of multiple modules, each with its own `pom.xml` and potentially depending on another module, manually running build commands in each directory one by one is both time-consuming and prone to ordering mistakes. **Maven Reactor** is the mechanism in Maven Core that helps Maven:

1. **Collect** the projects/modules participating in a build session.
2. **Sort** them according to the relationships that must be built first.
3. **Select the build scope** if CLI options such as `-pl` or `-am` are given.
4. **Execute (build)** lifecycles/goals on the selected projects in a valid order.

In Maven 3, the documentation usually summarizes the Reactor in three tasks: collect, sort, and build. Maven 4 documentation separates out the subproject selection step to clearly express partial-reactor selection cases. In both, the key idea is the **build graph**, not "Maven runs each module in folder-name order."

Diagram:

~~~text
Aggregator POM: <modules>
      |
      v
[COLLECT]
  read POM and modules list
  identify member projects
      |
      v
[SORT]
  analyze module relations -> dependency/plugin/extension
  establish order satisfying constraints
      |
      v
[SELECT]
  full reactor or select -pl, -am, -amd, -rf...
      |
      v
[BUILD]
  run phases/goals for selected projects
  record Reactor Summary and status
~~~

**The Reactor is not an optional plugin that must be downloaded separately.** It is a Maven Core capability when executing a multi-module build. Do not confuse it with an old plugin or `maven-dependency-plugin`.

After this lesson, you will be able to read POMs, predict build order constraints, distinguish aggregation/inheritance/dependency, create a runnable Java 17 multi-module project, use reactor CLI options for partial builds, and diagnose dependency cycles or unresolved dependencies.

## 2. Terms to Distinguish

| Term | Meaning | Automatically Creates Build Order Constraint? |
| --- | --- | --- |
| **Maven project** | Unit with a POM and Maven coordinates | Is a node in the build graph if collected |
| **Module/subproject** | Subproject listed by an aggregator | Participates in the reactor when collected |
| **Aggregator** | POM listing modules in `<modules>` (Maven 3) | Defines the collection scope; does not automatically declare all dependency relationships |
| **Parent POM** | POM declared by a child in `<parent>` to inherit config | An inheritance relationship; usually appears in the reactor if collected |
| **Project dependency** | `<dependency>` declaration referencing another artifact | If the dependency is also a module in the reactor, acts as a sort constraint |
| **Dependency management** | Manages versions/scopes of dependencies | **Does not** automatically create a project dependency or sort edge |
| **Plugin declaration** | Plugin actually used in `<build><plugins>` | Can create a sort edge if the plugin is also built in the reactor |
| **Plugin management** | Manages plugin versions/config | **Does not** automatically create a sort edge |
| **Build extension** | Extension artifact participating in the build | Can create a sort edge if it is a module in the reactor |
| **Lifecycle** | Sequence of phases such as compile, test, package, verify | Runs for each module after the reactor sorts them |
| **JPMS Java module** | `module-info.java` of the Java Platform Module System | **Not synonymous** with a Maven module in `<modules>` |

**A Maven module does not need `module-info.java`.** The Java 17 project example in this lesson is a Maven multi-module build without JPMS. Conversely, a single Maven project can contain a JPMS Java module.

The terms *upstream* and *downstream* are also helpful:

- If `runner` depends on `greeter`, then `greeter` is an **upstream dependency** of `runner`.
- `runner` is a **downstream dependent** of `greeter`.
- The build order must satisfy `greeter` completing its required steps before `runner` uses it.

## 3. Aggregation Differs from Inheritance and Dependency

These three relationships often appear together, yet **they do not replace one another**.

### 3.1. Aggregation: Listing Modules

A typical aggregator POM:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>api</module>
    <module>service</module>
    <module>web</module>
</modules>
~~~

The values `api`, `service`, and `web` are **relative paths to modules/POMs**, not required to match `artifactId` names. The reactor reads the POMs at those paths to collect projects.

`packaging=pom` is the proper type for an aggregator/parent that does not produce its own application JAR. A folder simply containing subfolders **not listed by the aggregator** does not automatically join a Maven 3 reactor.

### 3.2. Inheritance: Inheriting from a Parent

A child POM can declare:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>root-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

The child receives matching config/properties/pluginManagement from the parent per POM inheritance rules. **The `<parent>` block does not automatically turn the child into a module collected by the aggregator**. To run all children from root in Maven 3, root still needs appropriate `<modules>` declarations.

### 3.3. Dependency: One Module's Code Uses Another Module's Artifact

For example, `service` uses classes from `api`:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>api</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

This is a project dependency constraint. When both `api` and `service` are collected into the same reactor, Maven can **build `api` before `service`** and use the reactor artifact directly within the build session.

**Just because two children share a parent does not mean one child automatically depends on the other.** If code imports classes from a sibling, an appropriate dependency must be declared. Parent config only shares configuration.

### 3.4. Quick Distinction Example

~~~text
root/pom.xml
    ├── modules: api, service
    └── acts as parent for both api and service

api/pom.xml
    └── parent: root

service/pom.xml
    ├── parent: root
    └── dependency: api
~~~

- `modules` causes **api/service** to be collected when building root.
- `parent` makes them share Java release/version/plugin config.
- `dependency: api` forces **api before service** during Reactor sorting.

If `dependency: api` is removed from `service` while Java source still imports API classes, the compiler will not find the classes even though both modules sit in `<modules>`.

## 4. How Does the Reactor Collect Modules in Maven 3?

When standing at root with `pom.xml`:

~~~bash
mvn -B clean verify
~~~

Maven 3 reads the starting project POM, parses each `<module>` inside `<modules>`, and **recursively collects** modules declared by child aggregators. When active profiles add `<modules>`, the collected list is also affected by those profiles.

Example structure:

~~~text
root/
├── pom.xml               # modules: platform, applications
├── platform/
│   ├── pom.xml           # modules: core, utilities
│   ├── core/pom.xml
│   └── utilities/pom.xml
└── applications/
    ├── pom.xml           # modules: server, cli
    ├── server/pom.xml
    └── cli/pom.xml
~~~

The reactor can contain the root aggregator, `platform`, `applications`, and their respective descendant modules. **Maven does not scan all subfolders to "guess" which modules need building**. Only projects linked through valid multi-module configuration are collected.

Conditions that must hold:

- Each `<module>` points to an existing, readable POM with valid XML.
- Module paths are normally relative to the aggregator POM containing `<modules>`, not arbitrarily dependent on shell cwd.
- POMs must have valid GAV/parent resolution.
- No project appears erroneously duplicated in the same reactor.
- Required profiles are active.
- Executed from the right aggregator root or with `-f` pointing to the right POM.

**If a folder has a POM but is not listed**, building from root in Maven 3 will not automatically build it. If a module is listed but its POM does not exist, Maven reports an error during project reading/collection, before Java compilation.

### 4.1. Selecting a POM File from Another Location

In the parent directory of root:

~~~bash
mvn -f reactor-lab/pom.xml -B clean verify
~~~

Maven uses the POM specified by `-f`, without requiring the user to stand inside the exact root when running. The `-f` flag does not mean Maven searches for every project folder across the filesystem.

### 4.2. Non-Recursive

~~~bash
mvn -N validate
~~~

`-N` (`--non-recursive`) tells Maven not to execute down into child modules as a normal reactor build; very useful for validating the aggregator POM alone. If running only a `packaging=pom` parent, do not expect child Java modules to be compiled.

Note: Maven CLI details of project discovery can change across major versions; the following hands-on examples are designed primarily for **Maven 3.9.x**.

## 5. Reactor Sorting Is Topological Sorting of the Dependency Graph

Treat modules as **vertices** in a directed graph.

If `service` needs `core`'s artifact, we have the constraint:

~~~text
core -----> service
  \           |
   \          v
    -------> cli
~~~

The arrows here mean **the module on the left must be built before the module on the right**, not the direction a developer writes Java imports.

The Reactor's task is to find a topological order satisfying all real constraints. For an acyclic graph, there may be **multiple valid orders**: two independent modules can swap positions without error.

### 5.1. Relationships Used for Sorting

The Maven 3 guide on Reactor Sorting lists:

1. A project has a **dependency** on another module in the reactor.
2. A module **declares an actual plugin** where that plugin is another module in the reactor.
3. A plugin has a **dependency** on another module in the reactor.
4. A **build extension** references another module in the reactor.
5. If no constraint decides the order, **`<modules>` order** is used as a tie-breaker.

**Crucial:** only references that are **instantiated/actually declared as a dependency or plugin/extension** affect sorting. Entries sitting only in `<dependencyManagement>` or `<pluginManagement>` **do not create a sort edge**.

Do not use a `dependencyManagement` entry to force Maven to build a sibling first. If a project genuinely needs a sibling's artifact, it must have a direct/appropriate actual dependency or a real build relationship.

### 5.2. `<modules>` Order Is Not a Forced Build Order

Suppose root declares:

~~~xml
<modules>
    <module>runner</module>
    <module>greeter</module>
    <module>report</module>
    <module>math-core</module>
</modules>
~~~

Even though `runner` comes first in the XML, if `runner` depends on `greeter`/`report` and those two depend on `math-core`, Maven **does not build runner first**. The reactor prioritizes actual dependency relationships and places upstream modules before downstream modules.

If two modules have **no direct/indirect relationship** with each other, the order listed in `<modules>` is normally used when a default order is needed; with parallel builds, they may run concurrently. Thus never use module listing to replace the dependency graph.

## 6. Complete Java 17 Demo: Four Modules Whose Graph Differs from Declaration Order

This lab creates four JAR modules and one aggregator/parent POM:

- `math-core`: computes the sum of two integers.
- `greeter`: depends on `math-core`, builds a greeting.
- `report`: depends on `math-core`, builds a report string.
- `runner`: depends on both `greeter` and `report`, has `main` and a JUnit 5 test.

Root intentionally lists `runner` first to demonstrate that Reactor sorting does not blindly follow XML order.

### 6.1. Project Structure

~~~text
reactor-lab/
├── pom.xml
├── math-core/
│   ├── pom.xml
│   └── src/main/java/com/example/reactor/core/Numbers.java
├── greeter/
│   ├── pom.xml
│   └── src/main/java/com/example/reactor/greeter/Greeter.java
├── report/
│   ├── pom.xml
│   └── src/main/java/com/example/reactor/report/Report.java
└── runner/
    ├── pom.xml
    ├── src/main/java/com/example/reactor/runner/Main.java
    └── src/test/java/com/example/reactor/runner/MainTest.java
~~~

The modules share `groupId=com.example.reactor` and version `1.0.0`; root artifactId is `reactor-lab`. **Folder names are not Maven coordinates**. Graph:

~~~text
reactor-lab (pom aggregator/parent)
     |
     +----> math-core
                 |
        +--------+--------+
        v                 v
     greeter            report
        |                 |
        +--------+--------+
                 v
               runner
~~~

This is a **DAG** (directed acyclic graph). There is no dependency from `math-core` back to `runner`, so Maven can find a topological order.

### 6.2. Root pom.xml — Both Aggregator and Parent

Create `reactor-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.reactor</groupId>
    <artifactId>reactor-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>runner</module>
        <module>greeter</module>
        <module>report</module>
        <module>math-core</module>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Reading the root POM by its three roles:**

- `<packaging>pom</packaging>`: root does not produce a JAR containing the whole system's application.
- `<modules>`: root lists the four modules to collect.
- `<properties>` and `<pluginManagement>`: root acts as parent so children inherit Java release and managed plugin versions.

**Specifically:** `<pluginManagement>` is plugin management configuration; it **does not** automatically create a dependency between `math-core`/`greeter`/`report`/`runner`. The demo's sort order comes from `<dependencies>` in child POMs, not from the Compiler/Surefire/JAR Plugin version list.

This snippet uses Maven POM model `4.0.0`, suitable for Maven 3.9.x and compatible with Maven 4 in legacy POM mode.

### 6.3. math-core/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>math-core</artifactId>
    <packaging>jar</packaging>
</project>
~~~

`math-core` **has no dependencies on any sibling**. It inherits `groupId`, `version`, Java release, and pluginManagement from the parent.

### 6.4. math-core/Numbers.java

Create `math-core/src/main/java/com/example/reactor/core/Numbers.java`:

~~~java
package com.example.reactor.core;

public final class Numbers {

    private Numbers() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
~~~

The code uses standard Java `Math.addExact`, needing no external runtime dependencies. If the sum overflows `int`, the method throws `ArithmeticException`; the demo uses small numbers so the result is deterministic.

### 6.5. greeter/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeter</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

The dependency is declared with the **exact Maven coordinates** `com.example.reactor:math-core:1.0.0`. If code uses `Numbers` from the core module without this dependency in the POM, merely sitting in the same reactor does not add it to the classpath.

### 6.6. greeter/Greeter.java

Create `greeter/src/main/java/com/example/reactor/greeter/Greeter.java`:

~~~java
package com.example.reactor.greeter;

import com.example.reactor.core.Numbers;

public final class Greeter {

    private Greeter() {
    }

    public static String message() {
        return "Greeter sum=" + Numbers.add(2, 3);
    }
}
~~~

Module `greeter` compiles to classes calling `Numbers.add` from artifact `math-core`. The reactor must provide the right upstream artifact when compiling `greeter`.

### 6.7. report/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>report</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

`report` and `greeter` **do not directly depend on each other**; both depend only on `math-core`. This creates an opportunity for the Reactor to run them concurrently if a valid parallel build is used.

### 6.8. report/Report.java

Create `report/src/main/java/com/example/reactor/report/Report.java`:

~~~java
package com.example.reactor.report;

import com.example.reactor.core.Numbers;

public final class Report {

    private Report() {
    }

    public static String summary() {
        return "Report sum=" + Numbers.add(4, 6);
    }
}
~~~

### 6.9. runner/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>runner</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>greeter</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>report</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

**Explanation:**

- `runner` uses the artifacts of `greeter` and `report`, so it needs both corresponding dependencies.
- `greeter` and `report` transitively pull `math-core` onto the runtime/test classpath under Maven's default `compile`-scope dependency rules.
- JUnit has `test` scope only and is not packaged into the `runner` JAR.
- All sibling coordinates share `1.0.0` like the reactor.
- The root project uses `pluginManagement` to pin Surefire 3.5.2, supporting running JUnit Jupiter in the `test` phase.
- Having `runner` **first in `<modules>`** at root does not make Maven compile `runner` first.

**Note on the `xsi:schemaLocation` line:** use the standard Maven namespace and schema URL pair. When copying the sample project, you can normalize it like the other POMs in this lesson:

~~~xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd"
~~~

The schema URL attribute is for XML tooling/IDE schema recognition; reactor sorting is based on the POM model and dependencies, not the formatting of this attribute.

### 6.10. runner/Main.java

Create `runner/src/main/java/com/example/reactor/runner/Main.java`:

~~~java
package com.example.reactor.runner;

import com.example.reactor.greeter.Greeter;
import com.example.reactor.report.Report;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message());
        System.out.println(Report.summary());
    }
}
~~~

`Main` does not import `math-core` directly, yet it needs core's class when invoking methods from the two upstream modules. This is why the runtime classpath must include transitively required dependencies as well.

### 6.11. runner/MainTest.java

Create `runner/src/test/java/com/example/reactor/runner/MainTest.java`:

~~~java
package com.example.reactor.runner;

import org.junit.jupiter.api.Test;

import com.example.reactor.greeter.Greeter;
import com.example.reactor.report.Report;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void combinesResultsFromOtherModules() {
        assertEquals("Greeter sum=5", Greeter.message());
        assertEquals("Report sum=10", Report.summary());
    }
}
~~~

This is **one JUnit 5 test method** residing in `runner`; the remaining modules have no tests in the demo. The test runs via Maven Surefire when the reactor executes the `test` phase for `runner`.

## 7. Demo Dependency Map and Build Order

Actual relationships:

~~~text
math-core -> greeter
math-core -> report
greeter   -> runner
report    -> runner
~~~

Hence a **valid** ordering of the Java modules is:

~~~text
math-core
greeter
report
runner
~~~

Or:

~~~text
math-core
report
greeter
runner
~~~

Because `greeter` and `report` are mutually independent, both orders are valid with respect to dependencies. Maven 3 has a tie-breaker rule following `<modules>` declarations when no other edge exists, so a sequential build command will typically show `greeter` before `report` per the example POM order. However, **do not write CI assertions based on log timestamps/ordering of two independent modules**, especially when `-T` is enabled.

Aggregator `reactor-lab` with `packaging=pom` typically appears before its children because they declare this POM as parent; thus a typical **Reactor Build Order** has five entries:

~~~text
reactor-lab
math-core
greeter
report
runner
~~~

Do not rely on alphabetical folder names; the invariant condition is **math-core before greeter/report, and both greeter/report before runner**.

### Proving by Changing XML Order

If root changes `<modules>` to:

~~~xml
<modules>
    <module>runner</module>
    <module>report</module>
    <module>greeter</module>
    <module>math-core</module>
</modules>
~~~

the Reactor must still guarantee upstream before downstream. Swapping `report` and `greeter` may swap the tie-breaker between them, but **cannot make building `runner` before `math-core` valid**.

Do not modify production POMs merely to force an out-of-order dependent class to compile. If the relationship is real, **declaring the proper `<dependency>`** is the right solution.

## 8. Running the Demo: `mvn clean verify`

From the `reactor-lab/` directory:

~~~bash
mvn -version
java -version
mvn -B clean verify
~~~

**Prerequisites:** Maven 3.9.x, JDK 17+, and repository access to resolve plugins/JUnit when not already cached.

Maven will:

1. Read the root aggregator and child POMs.
2. Collect five projects: `reactor-lab`, `math-core`, `greeter`, `report`, `runner`.
3. Build the dependency graph from GAVs in the child POMs.
4. Sort into an order satisfying dependencies.
5. Execute the clean lifecycle and default lifecycle through `verify` for each selected project per the reactor execution plan.
6. Compile `math-core`; downstream modules use upstream artifacts in the reactor.
7. Run the JUnit test in `runner` when reaching the `test` phase.
8. Package the module JARs when reaching `package`.
9. Print the **Reactor Summary** with each project's success/failure status.

Expected JAR outputs:

~~~text
math-core/target/math-core-1.0.0.jar
greeter/target/greeter-1.0.0.jar
report/target/report-1.0.0.jar
runner/target/runner-1.0.0.jar
~~~

The root POM does **not** create `reactor-lab-1.0.0.jar` because `packaging=pom`. The Reactor Summary may contain varying runtimes and plugin/JUnit messages, so **do not assert that the entire Maven stdout is a fixed string**.

### 8.1. Running Main from Compiled Module Classes

POSIX/Linux/macOS example, still standing in `reactor-lab`:

~~~bash
java -cp "runner/target/classes:greeter/target/classes:report/target/classes:math-core/target/classes" com.example.reactor.runner.Main
~~~

On Windows PowerShell:

~~~powershell
java -cp "runner\target\classes;greeter\target\classes;report\target\classes;math-core\target\classes" com.example.reactor.runner.Main
~~~

**Exact stdout from the Java program**:

~~~text
Greeter sum=5
Report sum=10
~~~

All four module class directories are passed to `-cp`. Even though `Main` only imports `Greeter`/`Report`, those two classes use `Numbers` from `math-core`, so omitting `math-core/target/classes` would cause the JVM to fail when invoking the methods.

**Maven does not automatically build one executable Uber JAR from the whole reactor.** Each module produces its own JAR. `java -jar runner/target/runner-1.0.0.jar` will not work in this demo: there is no `Main-Class` manifest entry and runtime dependencies are not bundled. If you want a single-file executable, pick a dedicated packaging mechanism like Maven Shade/Assembly or build a distribution with `lib/`.

### 8.2. Verifying with the Reactor Summary

In the Maven output, look for the equivalent of:

~~~text
Reactor Summary for reactor-lab 1.0.0:
  reactor-lab .... SUCCESS
  math-core ...... SUCCESS
  greeter ........ SUCCESS
  report ......... SUCCESS
  runner ......... SUCCESS
~~~

This is merely a **schema of expected statuses**, not verbatim Maven stdout: real Maven output includes `[INFO]` prefixes, project names, and durations varying by version/concurrency.

If one module fails and dependent modules are skipped, the Reactor Summary shows `FAILURE` and `SKIPPED` accordingly. This is a good clue for locating the **first failing module**, instead of reading only a final error line at root.

## 9. Reactor Build Does Not Mean `mvn install` Per Module

A major advantage of the Reactor: during a **multi-module build session**, Maven can resolve a sibling artifact built within the reactor when a downstream module needs it, **without requiring manual `mvn install` on every sibling beforehand**.

For example:

~~~bash
mvn -B clean verify
~~~

from root can compile `math-core`, `greeter`, `report`, and `runner` in a single reactor, even when the local Maven repository does not yet contain `com.example.reactor:*:1.0.0`.

**`verify` differs from `install`:**

- `verify`: builds and runs checks through the `verify` phase, producing artifacts in each module's `target/`.
- `install`: proceeds to the `install` phase, storing artifacts/POMs into the **local Maven repository**.
- `deploy`: publishes per configuration to a remote repository.
- Reactor resolution: allows using artifacts **of modules participating in the same build session**, not automatically resolving arbitrary sibling folders outside the reactor.

For CI runs that only need to verify and package, `mvn clean verify` is a good choice. Use `install` when a separate tool/build needs to look up the artifact from the local repo or a workflow genuinely requires that step, rather than using `install` as a default workaround for a broken dependency graph.

### 9.1. What Happens When Building One Module Alone?

If you enter `runner/` and run:

~~~bash
mvn clean verify
~~~

on Maven 3 without participating in the full reactor, Maven must resolve `greeter`/`report` (and transitively `math-core`) from **local/remote repositories**. If those artifacts have not been installed/published at the right version, the build will fail.

In Maven 3, to run a build **including upstream modules** from root, use `-pl` and `-am`; this approach is introduced in the next section.

Maven 4 improves project root discovery and reactor-aware subproject builds; do not extrapolate Maven 4 details from the `cd runner; mvn ...` example meant for Maven 3.

## 10. Selecting Part of the Reactor with `-pl`, `-am`, `-amd`

Instead of building all four Java modules, you can use Maven CLI switches. With the example, run from root.

### 10.1. `-pl`: Selecting Projects

~~~bash
mvn -B -pl :runner verify
~~~

`-pl` is `--projects`, and selector `:runner` specifies artifactId `runner` in the reactor. You can also use:

~~~bash
mvn -B -pl com.example.reactor:runner verify
~~~

or the module path:

~~~bash
mvn -B -pl runner verify
~~~

**Selecting `runner` does not force Maven 3 to build all of its dependencies**. If `greeter`/`report` are not yet in a local/remote repository, building with only `-pl :runner` can fail. When you want to build upstream siblings in the reactor, add `-am`.

### 10.2. `-am`: Also-Make Upstream Dependencies

~~~bash
mvn -B -pl :runner -am clean verify
~~~

Maven selects `runner` and the **required project dependencies present in the reactor**. In the demo, those are `greeter`, `report`, `math-core` (plus parent/aggregator needed for the model).

One way to view it:

~~~text
selected: runner
    |
    +-- needs greeter ---> needs math-core
    |
    +-- needs report ----> needs math-core
~~~

Maven sorts so upstream builds before `runner`. `-am` **does not replace declaring dependencies**: it can only find relationships already present in the POM/build graph.

If `runner` merely writes an import from `math-core` without a valid direct/transitive Maven dependency, `-am` has no magic to scan `import com.example...` and add the module. Maven works off **POM metadata**, not by inferring graphs from Java source.

### 10.3. `-amd`: Also-Make-Dependents Downstream

~~~bash
mvn -B -pl :math-core -amd verify
~~~

`-amd` selects projects in the reactor that **depend on** `math-core`, directly or indirectly. In the demo, `greeter` and `report` use core, and `runner` uses those two modules. This is a useful strategy when modifying a core library and wanting to test affected consumers.

Distinguish clearly:

- `-am` pulls in **dependencies (upstream)** of the selected module.
- `-amd` pulls in **dependents (downstream)** of the selected module.

### 10.4. `-pl` Accepts a List

~~~bash
mvn -B -pl :greeter,:report verify
~~~

The comma selects two artifacts. However, because both need `math-core`, if you want to build all from source in the same reactor, add:

~~~bash
mvn -B -pl :greeter,:report -am verify
~~~

**Do not confuse `:artifactId` with folder name**. In the demo they match by design, yet `<module>libraries/core</module>` could contain `<artifactId>math-core</artifactId>`, in which case selector `:math-core` is not the path `libraries/core`.

## 11. `-rf`: Resume-From and the Trap of Uninstalled Dependencies

Suppose a build fails in module `runner` after `math-core`, `greeter`, and `report` built successfully. Maven 3 may suggest:

~~~bash
mvn -B -rf :runner verify
~~~

`-rf` corresponds to `--resume-from`: start from the chosen project in reactor order instead of rebuilding earlier projects.

**Maven 3 trap:** the previous build used `verify`, so upstream artifacts may exist only in `target/` and not yet be installed in the local repo. A standalone `-rf :runner verify` run may **not have upstream artifacts in the new reactor** and may not find them in repositories, causing a dependency resolution failure.

How to handle it:

1. For small demos, re-run **`mvn -B -pl :runner -am clean verify`** after fixing the error.
2. Or run a full reactor build `mvn -B clean verify`.
3. If a workflow strictly requires resuming in Maven 3, be clear whether upstream artifacts have already been installed/published.
4. Do not use `-rf` to "fix" dependency/version mismatches themselves.
5. Read the Reactor Summary to know exactly which module failed before choosing resume.

**Maven 4** improves reactor-aware resume and supports `--resume` (`-r`) along with upstream handling when resuming. Do not assume the same Maven 4 `-r` semantics apply to every Maven 3 installation.

## 12. `-N`: Processing Only the Starting POM

~~~bash
mvn -B -N validate
~~~

This is useful when checking the aggregator POM or running a root-only goal **without running the modules**.

Notes:

- `-N` does not turn a Java module into an independent artifact.
- `-N` does not install sibling dependencies.
- `mvn -N clean verify` at a `packaging=pom` root cannot be interpreted as "built the entire system."
- In Maven 4, combining `--non-recursive` with `--projects` can have specific semantics regarding descendants; read the version-specific documentation.

When you need to build a module and its upstream, `-pl :module -am` is a clearer model than trying to use `-N` and running inside each folder separately.

## 13. Failure Modes: `-ff`, `-fae`, `-fn`

The reactor has policies for handling a module build failure:

| Flag | Long Name | Behavior |
| --- | --- | --- |
| `-ff` | `--fail-fast` | Stop upon encountering a module failure; default is usually fail-fast |
| `-fae` | `--fail-at-end` | Continue building modules that can still build independently, summarize errors at the end of the reactor |
| `-fn` | `--fail-never` | Do not use failure results to return a failing exit status as usual |

Examples:

~~~bash
mvn -B -fae clean verify
~~~

If one module fails, modules **independent of the failed module** can still be attempted, while dependent modules that cannot build properly are skipped. `-fae` helps collect multiple errors in one CI run, but does not mean Maven builds despite missing upstreams.

~~~bash
mvn -B -ff clean verify
~~~

Stops early at the first failing module.

~~~bash
mvn -B -fn clean verify
~~~

**Not recommended as a CI quality gate.** `--fail-never` can make the Maven command exit status `0` even though Reactor Summary/logs contain failures; pipelines relying on exit code will mistakenly mark the job green. Use only in workflows accepting partial results, never letting release/publish depend on it.

### 13.1. Example Failure Graph

If `math-core` fails compilation:

~~~text
math-core  FAILURE
greeter    SKIPPED (needs math-core)
report     SKIPPED (needs math-core)
runner     SKIPPED (needs greeter + report)
~~~

If only `report` fails a test, `greeter` can still build because it does not depend on `report`; `runner` should not succeed with a failed upstream.

**Having downstream modules marked `SKIPPED` in the Reactor Summary is not a bug**—it is normally the sensible response to avoid using unverified artifacts.

## 14. Parallel Reactor Builds with `-T`

Maven can run a multi-module reactor in parallel when the graph allows:

~~~bash
mvn -B -T 2 clean verify
~~~

`-T 2` requests up to two build threads for eligible parallel processing. Another form:

~~~bash
mvn -B -T 1C clean verify
~~~

`1C` scales with CPU core count as defined by Maven. **`-T` does not force every module to run simultaneously**.

In the demo:

~~~text
math-core
   |
   +--> greeter ---+
   |               +--> runner
   +--> report ----+
~~~

- `math-core` must be ready before `greeter` and `report`.
- `greeter` and `report` can run concurrently if the scheduler/threads permit.
- `runner` must wait for both upstreams to finish successfully.
- Logs from modules may interleave; rely on the Reactor Summary and per-module reports for debugging.

### 14.1. Parallelism Does Not Automatically Make Build Tools Thread-Safe

If modules use a custom Maven plugin, external generators, shared temp directories, or the same test database, they can overwrite each other's results. The reactor graph knows **Maven project dependencies**, not a global file like `/tmp/generated.json` written by two modules.

Principles:

1. Use separate `${project.build.directory}` outputs per module.
2. Never have two modules write to a shared global file without locking.
3. Verify Maven goals/plugins support thread-safe execution.
4. When sharing an integration test backend, use per-job namespaces/data.
5. Do not assume tests passing sequentially will pass in parallel.
6. Start with `-T 2` and increase based on measurement rather than assuming more threads always means faster builds.
7. For non-reproducible failures, try a sequential build to distinguish race conditions from wrong dependency metadata.

`-T` optimizes throughput when the graph has independent modules, **without changing the dependency structure**.

## 15. How Does a Reactor Session Execute the Lifecycle?

Each Maven project has its own model, packaging, and plugin bindings. When invoking:

~~~bash
mvn clean verify
~~~

Maven executes goals/phases on the selected projects according to the reactor plan. In the demo:

- Aggregator `reactor-lab` has `packaging=pom`, compiles no Java, and produces no app JAR.
- `math-core`, `greeter`, `report`, `runner` have `packaging=jar`, so they use appropriate compiler/test/jar defaults.
- `runner` has a JUnit 5 test and pinned Surefire version.
- `pluginManagement` in the parent manages versions without automatically running arbitrary plugin goals.
- The reactor satisfies prerequisite relationships before building downstream when artifacts are needed.

**Reactor sorting does not mean Maven runs the `compile` phase across all modules simultaneously, then `test` across all modules, then `package` across all modules globally.** In a sequential Maven 3 build, Maven normally runs the requested phases for one project through its lifecycle before moving to the next project, within the scheduler and aggregator/non-aggregator goal rules; with `-T`, independent modules can run interleaved.

This distinction matters for:
- Plugins accessing a sibling's `target/classes` before the sibling exists.
- Generated sources passed via artifacts.
- Scripts performing side effects upon reaching the `package` phase.
- CI logs showing plugin goals from different modules interleaved.

Always **declare dependencies and lifecycle bindings**, rather than coordinating based on "seeing module X print logs before module Y."

## 16. Module Paths Are Not Artifact Coordinates

Suppose an aggregator writes:

~~~xml
<modules>
    <module>libraries/core</module>
    <module>apps/command-line</module>
</modules>
~~~

The POM of `libraries/core` might declare:

~~~xml
<artifactId>math-core</artifactId>
~~~

and `apps/command-line` might have:

~~~xml
<artifactId>runner</artifactId>
~~~

These are **two different namespaces**:

| Data | Example | Purpose |
| --- | --- | --- |
| Aggregator module path | `libraries/core` | Points to the POM during collection |
| ArtifactId | `math-core` | Part of the Maven artifact identifier |
| Full GAV | `com.example.reactor:math-core:1.0.0` | Resolves artifacts for dependencies |
| Java package | `com.example.reactor.core` | Namespace of Java sources/classes |
| Java module name (if using JPMS) | `com.example.reactor.core` | JPMS identity, independent of reactor listing |

You cannot use `<module>math-core</module>` instead of `<dependency>` in `runner` when `runner` needs to import `Numbers`. And do not select `-pl :libraries/core` because selector `:artifactId` differs from path: choose `-pl libraries/core` or `-pl :math-core`.

## 17. Version Matching and Reactor Dependency Resolution Errors

A classic mistake: root/child version is `1.0.0-SNAPSHOT`, while a consumer dependency still declares:

~~~xml
<dependency>
    <groupId>com.example.reactor</groupId>
    <artifactId>math-core</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

If the actual module in the reactor is `com.example.reactor:math-core:1.0.0-SNAPSHOT`, those are **two different artifact coordinates**. The reactor does not treat them as equivalent merely because they share a folder name.

You may encounter:

~~~text
Could not resolve dependencies for project ...
Could not find artifact com.example.reactor:math-core:jar:1.0.0 ...
~~~

This is an **illustrative error form**. Maven may attempt to resolve `1.0.0` from a repository, and if an older artifact version exists, the build is even more dangerous: it can use stale code while you assume you are building the sibling's source.

### 17.1. Version Strategies in Multi-Module Builds

- Use a unified version for modules in the same release train when appropriate.
- Declare child `<parent>` versions accurately.
- Manage versions of sibling dependencies via parent `<dependencyManagement>` to avoid repetition.
- When using `${project.version}`, `${revision}`, or CI-friendly versions, verify the Maven version and proper POM interpolation/flattening.
- Do not change one module's version individually and expect the reactor to still recognize the old relationship.
- Use `mvn help:effective-pom` and `dependency:tree` to verify final coordinates.

**`dependencyManagement` can manage versions for declared dependencies, yet it does not add dependencies to a child automatically.** That is the difference between managing metadata and creating a graph edge.

## 18. A Module Is Not Collected Even Though Its Folder Exists

Symptom:

~~~text
reactor-lab/
├── pom.xml  # modules: greeter, runner
├── math-core/pom.xml
├── greeter/pom.xml
└── runner/pom.xml
~~~

`math-core` has a POM and code, yet does not appear in root `<modules>`; the Maven 3 reactor **does not automatically collect** it when building root.

If `greeter` declares a dependency on `math-core`, Maven may look for the artifact in local/remote repositories, or fail if absent. That does not prove the root Reactor built `math-core`.

How to fix:
1. If `math-core` belongs to this build, add the right module path to the aggregator.
2. If `math-core` is an already-published external dependency, it does not need to be added to modules; just ensure GAV/version/repository are right.
3. Check module paths defined by active profiles.
4. Inspect Reactor Build Order/Summary to see which projects actually participate.

**A `pom.xml` sitting on the filesystem does not equal a reactor node.** Collection must go through the aggregation/project discovery mechanism for your Maven version.

## 19. Dependency Cycles Between Modules Prevent the Reactor from Sorting

A DAG allows a topological order. However, if:

~~~text
module-a -> module-b
module-b -> module-c
module-c -> module-a
~~~

then no order can build all three without a missing prerequisite. Maven will detect a **cyclic reference/dependency** in the reactor graph and fail before a normal build runs.

Invalid example:

~~~xml
<!-- In module-a -->
<dependency>
    <groupId>com.example</groupId>
    <artifactId>module-b</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

~~~xml
<!-- In module-b -->
<dependency>
    <groupId>com.example</groupId>
    <artifactId>module-a</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

These are **two fragments illustrating an invalid design**, not standalone runnable POMs.

### How to Fix a Dependency Cycle

1. Identify which APIs/data types are actually used by both modules.
2. Extract shared interfaces/contracts into an **upstream** `shared-api` module.
3. Invert dependency direction so a module depends on an abstraction rather than back on an implementation.
4. Use dependency injection or ports-and-adapters to avoid coupling.
5. If two modules have no useful boundary, consider merging them into one module.
6. Avoid adding `-am`, `-T`, or reordering `<modules>` to "work around" a cycle: **there is no topological order for a cycle**.

POM inheritance cycles are also a separate configuration error to fix; never make a parent point back to a child or create `relativePath`s forming an invalid graph.

## 20. Plugin and Extension Relationships Can Also Affect Ordering

Dependencies between Java modules are the easiest to grasp, yet the Reactor must also prioritize a module **defining a Maven plugin** before a module **using that plugin** when both are members of the build graph.

Example model:

~~~text
reactor:
  codegen-maven-plugin (packaging=maven-plugin)
         |
         v
  app-generator-consumer (declares that plugin)
~~~

If `app-generator-consumer` uses the plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>com.example.build</groupId>
            <artifactId>codegen-maven-plugin</artifactId>
            <version>1.0.0</version>
        </plugin>
    </plugins>
</build>
~~~

and `codegen-maven-plugin` is another module in the reactor, Maven can order the plugin module before the consumer. This is a **fragment about plugin relationships**, not a complete runnable plugin; building an actual plugin also requires proper packaging, plugin descriptors, and dependencies.

Other relationships:

- A plugin has a dependency on another module in the reactor.
- A build extension is declared and resides in the reactor.
- A module uses another artifact as its parent POM (subject to version-specific Maven rules).

### What Is Not Enough?

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>com.example.build</groupId>
                <artifactId>codegen-maven-plugin</artifactId>
                <version>1.0.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

**An entry under `pluginManagement` alone does not create a sort relationship.** If the consumer genuinely uses the plugin, there must be a corresponding declaration in the build or a valid plugin activation mechanism.

Similarly, an artifact in `<dependencyManagement>` is not yet a dependency edge. The Reactor does not guess "maybe it will be used in the future."

## 21. Parent and Aggregator Do Not Have to Be the Same POM

Many small projects use one root POM as both parent and aggregator (like the demo), yet that is only one option.

### 21.1. Parent Only for Inheritance

A corporate parent POM can manage:

- Java release.
- Dependency/plugin versions.
- Encoding and test configuration.
- Release policies.

Modules A and B might inherit the same parent while living in **two different repositories**, not belonging to a single reactor. A parent without `<modules>` does not make all descendants using it members of the current build session.

### 21.2. Aggregator Only for Grouping Builds

An aggregator POM can list projects **that do not inherit from it**. Each module can use a different parent, such as the Spring Boot starter parent. Aggregation determines collection; inheritance determines effective POM/config.

### 21.3. Why Does Distinguishing Them Matter?

- If a property/plugin config is missing, check **parent inheritance**, not just module paths.
- If a module is missing from the Reactor Summary, check **aggregation**, not just `<parent>`.
- If build order differs from expectations for dependencies, check the **actual dependency graph**, not just parent and module listings.
- If a module has a different package version, check actual GAV and dependency coordinates.

The three questions—"is the module collected?", "what config does the module inherit?", and "whom does the module need first?"—must be answered independently.

## 22. Active Profiles Can Change the Set of Collected Modules

The root POM can condition module collection with Maven profiles:

~~~xml
<modules>
    <module>math-core</module>
</modules>

<profiles>
    <profile>
        <id>full-build</id>
        <modules>
            <module>greeter</module>
            <module>report</module>
            <module>runner</module>
        </modules>
    </profile>
</profiles>
~~~

This is an **illustrative POM snippet**, not the Section 6 demo root POM. When activating the profile:

~~~bash
mvn -Pfull-build clean verify
~~~

Maven can collect the extra modules declared in the profile. When the profile is inactive, the module list differs.

Points to watch:

1. The POM model is built from active profiles before the final reactor execution plan is determined.
2. Do not assume profiles only change compiler flags; they can change the **set of modules**.
3. Do not run `-pl :runner` when `runner` is not in the collected reactor.
4. In CI, clearly document which profiles are used for full builds vs. lite builds.
5. A profile activated by OS/JDK/property/file can make the list differ from a developer's laptop.
6. If `<module>` entries are duplicated or have wrong paths, collection can fail.

Inspect with:

~~~bash
mvn help:active-profiles
mvn help:effective-pom
~~~

Help plugin commands can be affected by aggregator execution details, so verify which project you are inspecting when reading multi-module output.

## 23. Maven 3 and Maven 4: `modules` vs. `subprojects`

The runnable examples above use **Maven 3.9.x / modelVersion 4.0.0**. Maven 4 improves multi-project builds and uses the term **subproject** to avoid confusion with JPMS Java modules.

### 23.1. Maven 3 / POM Model 4.0.0

~~~xml
<modelVersion>4.0.0</modelVersion>
<modules>
    <module>core</module>
    <module>app</module>
</modules>
~~~

### 23.2. Maven 4 / POM Model 4.1.0

Maven 4 supports:

~~~xml
<modelVersion>4.1.0</modelVersion>
<subprojects>
    <subproject>core</subproject>
    <subproject>app</subproject>
</subprojects>
~~~

**Compatibility warning:** `<subprojects>` is for Maven 4 model 4.1.0. **Do not copy it into Maven 3 POMs**. Maven 4 still reads POM model 4.0.0 and legacy `<modules>`; model 4.1.0 introduces changes to schema, parent/version handling, and root discovery.

### 23.3. Improved Root Discovery and Resume

Maven 4 can locate the root of a multi-project setup from a subproject by walking up the tree to the root POM identified by `.mvn` or the `root` attribute (in model 4.1.0), with specific fallback rules.

Maven 4 also improves reactor-aware resume (`-r`, `--resume`, `--resume-from`) and subfolder builds. **Do not equate this behavior with Maven 3** when typing `mvn verify` inside the `runner` folder; check `mvn -version` and the docs for the version in use.

### 23.4. What Remains Unchanged Conceptually

- There must be a validly collected set of projects/subprojects.
- Actual GAVs and dependencies still drive many build relationships.
- `dependencyManagement`/`pluginManagement` do not automatically create an execution dependency edge.
- Cyclic dependencies still have no valid topological order.
- A child Maven project differs from a JPMS Java module.
- Parent inheritance and aggregation remain two separate concepts.
- Without a real relationship, do not rely on log ordering to coordinate builds.

Maven 4 docs on collect/select contain many new CLI details. For CI scripts running Maven 3.9, apply Maven 3 option semantics rather than mixing in Maven 4 examples.

## 24. Module Selection Commands by Practical Scenario

| Need | Maven 3.9.x Command from Root | Meaning |
| --- | --- | --- |
| Build and test the full reactor | `mvn -B clean verify` | All collected projects |
| Check only the root POM | `mvn -B -N validate` | Does not build child modules |
| Build runner along with dependencies | `mvn -B -pl :runner -am clean verify` | Suitable when the local repo is empty |
| Build only runner | `mvn -B -pl :runner verify` | May require upstream artifacts already published/installed |
| Build core and downstream tests | `mvn -B -pl :math-core -amd verify` | Useful when changing core |
| Build greeter and report with prerequisites | `mvn -B -pl :greeter,:report -am verify` | Selecting multiple modules |
| Run parallel build | `mvn -B -T 2 clean verify` | Respects graph, up to appropriate thread count |
| Stop early on failure | `mvn -B -ff clean verify` | Default fail-fast |
| Try building independent modules after error | `mvn -B -fae clean verify` | Collects multiple failures without dropping dependencies |
| Resume from runner on Maven 3 | `mvn -B -rf :runner verify` | Beware missing upstream artifacts |
| Invoke root POM from another folder | `mvn -f reactor-lab/pom.xml -B clean verify` | Uses the right aggregator |
| Install the whole reactor to local repo | `mvn -B clean install` | Only when local repo artifacts are needed |

**Do not put `-fn` in a CI release gate**. Check exact options with `mvn -help` for your Maven version to avoid version confusion.

## 25. Debugging "Maven Isn't Building the Module I Expected"

### 25.1. Module Was Not Collected

Sign: module is missing from `Reactor Build Order`/`Reactor Summary`.

Check:
- Is the path in `<modules>` correct?
- Is there a POM file there?
- Is the module declared in an active or inactive profile?
- Did the command use `-N`, `-pl`, or `-f` choosing a different POM/module set?
- Does a nested aggregator list its descendants properly?

Do not fix this by adding a dependency in a random module: collection and sorting are two different layers.

### 25.2. Module Is in the Reactor Yet Builds in a "Strange" Position

Sign: `runner` builds after `math-core` even though root lists `runner` first.

This is normally **correct** because `runner` needs `math-core` transitively through `greeter`/`report`. Check `<dependencies>` to understand the graph. If module B should wait for A because **it uses A's artifact**, declare a real dependency/plugin/extension relationship instead of relying on `<modules>` order.

### 25.3. Module Is in the Reactor Yet Maven Still Tries to Download the Artifact from a Repository

Check:
- Do the GAV/version/type/classifier requested by the consumer match the sibling project?
- Is the upstream module in the **selected projects set** after `-pl`?
- Are you using `-rf` and skipping an upstream built in a different invocation?
- Does the needed artifact have a separate type/classifier not produced by the sibling at the requested phase?
- Is a profile/parent changing the version?
- Is an old artifact with the same GAV in the local repo misleading your observation?

Inspection commands:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

In multi-module builds, check which project/module the plugin is processing when reading the output.

### 25.4. Circular Dependency

Sign: Maven reports cyclic dependency/interpolation/parent error before compile. Read the graph and extract shared APIs upstream. Changing `-T` or `-am` cannot produce a valid topological order for a cycle.

### 25.5. Building One Module Alone Cannot Find the Parent

`<relativePath>../pom.xml</relativePath>` must point to the right parent if the parent is not yet in the local repo. If the parent lives elsewhere or is published, configure `relativePath` accordingly. Do not copy the root POM into modules for convenience, as config/versions will diverge.

### 25.6. Module Is SKIPPED After Another Module Fails

Read the **first actual error** of the upstream module. If `math-core` fails, skipping `runner` is intentional to avoid using an invalid artifact. Fix core first, then build the needed upstream/downstream scope.

### 25.7. CI Runs Changed Module Yet Misses Downstream Checks

If you only build `-pl :math-core`, you may miss compile or test failures in `greeter`/`report`/`runner`. When changing core's API, `-pl :math-core -amd` or full reactor verify is more reliable, depending on pipeline requirements.

## 26. Maven Reactor and Dependency Tree: Two Related Yet Distinct Graphs

A module's **dependency tree** can contain artifacts outside the reactor (third-party JARs, parent POMs, BOM-managed libraries). The **reactor graph** consists of Maven projects collected/selected in the **current build session** and the relationships between them.

Example:

~~~text
runner dependency tree:
  runner
    +-- greeter
    |     +-- math-core
    +-- report
    |     +-- math-core
    +-- junit-jupiter (test)
          +-- junit-jupiter-api
          +-- junit-jupiter-engine
~~~

Here the JUnit libraries come from a Maven repository, not as modules of `reactor-lab`. The Reactor only builds projects collected by root/selection; it does not build JUnit Jupiter from source just because `runner` has a JUnit dependency.

**Essential differences:**

- `mvn dependency:tree` shows the resolved dependency graph/scopes per project.
- `Reactor Build Order` shows projects participating in the build in sorted order.
- `jar tf`/artifact inspection shows what was actually packaged.
- `Reactor Summary` shows success/failure results for each project.

Never treat any single one of those four inspection tools as complete proof for every question.

## 27. Reproducibility and CI: What to Pin

A stable reactor build needs:

1. Pinned Maven major/minor version via Maven Wrapper or CI image.
2. Pinned JDK and `maven.compiler.release`.
3. Pinned plugin versions and dependency versions.
4. Consistent GAVs for sibling dependencies.
5. No reliance on leftover artifacts in the local Maven repository.
6. `mvn clean verify` from the right aggregator for the full quality gate.
7. Intentional use of `-pl`/`-am`/`-amd` for selective builds.
8. No reliance on `-rf` in Maven 3 to recover uninstalled upstreams.
9. Care with `-T` when plugins/tests share files or databases.
10. Verification of per-module test counts and reports, not only a green Reactor Summary.
11. Separate module outputs under `${project.build.directory}`.
12. Never using `-fn` to mark CI passing.
13. Checking active profiles since they can change collection and dependency graphs.
14. Using Maven cache solely for speed, not as a substitute for accurate dependency metadata.
15. Controlling external repositories, credentials, and artifact provenance.
16. When the application needs a final executable/distro, picking an appropriate assembly/shade module; the reactor alone does not merge JARs into one.
17. When releasing multiple modules, publishing under a clear release train/version policy.
18. When upgrading Maven 3 → Maven 4, re-testing special CLI flags and POM model migration.

### Why Is "Building Everything" Still Useful?

Testing only the changed module is fast, yet risks missing regressions in downstream consumers. For API modules like `math-core`, building downstream matters. A sensible strategy is:
- Fast pull requests: build affected modules **and dependents** per the graph.
- Integration/nightly/release: build the full reactor in a clean environment.
- When releasing artifacts: verify installation/deployment properly with scopes and POM publication.

The exact scope of affected-project builds depends on scale and policy; Maven does not analyze `git diff` to decide which modules changed via `-pl` alone.

## 28. Exercises: Self-Check on How the Reactor Handles Scenarios

**Q1.** Root lists `service` before `core`, yet `service` depends on `core`. Which module must be built first?

**A:** `core`, because the reactor prioritizes actual project dependencies over module declaration order.

**Q2.** Two modules `a` and `b` do not depend on each other; what decides the default order?

**A:** In Maven 3 sorting, `<modules>` declaration order is used when no other constraint exists; with parallel builds, execution can be concurrent.

**Q3.** An artifact appears only in `<dependencyManagement>`. Does that cause the Reactor to build that module first?

**A:** No. Management does not automatically create a dependency edge.

**Q4.** Two modules share the same parent but have no direct/indirect dependency. Must the first always build before the second?

**A:** No, because merely sharing a parent does not mean they need each other's artifacts. They can be independent in the reactor.

**Q5.** Does `-pl :runner` automatically build all upstream modules in Maven 3?

**A:** No. Use `-am` when you want to build prerequisites in the reactor.

**Q6.** How does `-pl :math-core -amd` differ from `-am`?

**A:** `-amd` selects downstream dependents; `-am` selects upstream dependencies.

**Q7.** After `mvn clean verify`, will `-rf :runner` always resolve upstream artifacts on Maven 3?

**A:** No. Upstreams may not be installed in the local repo; run selectively with `-am` or run the full reactor when needed.

**Q8.** Does the Reactor automatically package four module JARs into a single Uber JAR?

**A:** No. It orchestrates project builds; bundled packaging requires a separate plugin/distro module.

**Q9.** If module `a` depends on `b` and `b` depends on `a`, can reordering `<modules>` fix it?

**A:** No. The graph has a cycle; no valid topological order exists.

**Q10.** Does `mvn -N validate` at root prove child Java modules compile?

**A:** No, because `-N` does not build descendants.

**Q11.** A module folder is not listed in `<modules>` yet has a `pom.xml`. Does a Maven 3 root reactor build it automatically?

**A:** No. Aggregation or an appropriate project selection/collection mechanism is required.

**Q12.** With `-T 2`, do two independent modules always have the same log order?

**A:** No. Logs may interleave; only prerequisite relationships must be respected.

**Q13.** Is `-fn` appropriate for a release CI quality gate?

**A:** No. It can mask failures in the exit status, making pipelines report false success.

**Q14.** Can Maven 4 `<subprojects>` and Maven 3 `<modules>` be used interchangeably in a POM 4.0.0?

**A:** No. `<subprojects>` is a Maven 4 modelVersion 4.1.0 mechanism; Maven 3 uses `<modules>`.

**Q15.** If `greeter` uses `math-core:1.0.0` while the reactor has `math-core:2.0.0`, does Maven treat them as the same artifact because the folder matches?

**A:** No. Maven resolves by coordinates/version; fix the dependency or version strategy.

**Q16.** If `runner` merely imports `Greeter` in source without declaring a Maven dependency, does `-am` auto-detect the import?

**A:** No. Reactor sorting and selection are based on POM/build metadata.

**Q17.** Can a parent POM exist without being an aggregator?

**A:** Yes. Parent serves inheritance; aggregator serves collection.

**Q18.** If a Java test in `runner` indirectly needs `Numbers.class`, what must be on the runtime classpath?

**A:** Runner, greeter, report, and math-core classes/JARs per the dependency graph; the demo passes all four directories via `java -cp`.

**Q19.** Does a Maven plugin built by one module and declared as an actual plugin by another module affect sorting?

**A:** It can, because a plugin declaration targeting a module in the reactor is one of the sorting relationships listed in the documentation.

**Q20.** When seeing `runner SKIPPED` after `math-core FAILURE` in the Reactor Summary, which module should you fix first?

**A:** Start with `math-core` because it is the upstream failure; `runner` was skipped due to lacking a valid prerequisite.

## 29. Checklist Before Merging or Releasing a Multi-Module Maven Build

1. Root aggregator has `packaging=pom` and lists the right modules.
2. All module paths lead to valid POMs; no missing folders or duplicate paths.
3. Child POMs declare appropriate parent/relativePath.
4. `groupId`, `artifactId`, `version`, type, and classifier are consistent between sibling dependencies and producers.
5. An actual `<dependency>` exists for every module whose source uses a sibling artifact.
6. Do not mistake `dependencyManagement`/`pluginManagement` for sort relationships.
7. No cycles exist in the dependency graph.
8. Clear rules exist for plugin modules/extensions used within the same reactor.
9. Java release, Maven/JDK/plugin versions are pinned and compatible.
10. Unit/integration tests run properly in every module requiring checks.
11. `mvn -B clean verify` from root succeeds in a clean environment.
12. Reactor Summary shows the right set of projects and expected statuses.
13. Test the final application with complete runtime classpath/distribution packaging.
14. When running `-pl`, use `-am` if upstream modules must be built from source.
15. When changing core's API, run downstream tests (`-amd`) or the full reactor.
16. Do not rely on Maven 3 `-rf` to find uninstalled upstream artifacts.
17. Do not use `-fn` in release CI.
18. With `-T`, no two modules write to the same output/global file without locking.
19. Do not assume build order from folder/path names.
20. Active profiles do not alter collection across environments unexpectedly.
21. Multi-module builds are not automatically an Uber JAR; choose a separate packaging/distro strategy.
22. CI captures per-module logs/reports without hiding failures/skips.
23. Repositories/caches only accelerate builds and do not replace proper metadata.
24. For Maven 4, distinguish model 4.0.0 and 4.1.0, root discovery, and `subprojects`.
25. Tested from a clean checkout using documented commands on target OS/JDK.

## References

- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Working with Multiple Subprojects (Maven 4)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — POM Reference: Aggregation, Inheritance, Dependencies](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Maven CLI Options Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [JUnit — User Guide](https://docs.junit.org/5.11.4/user-guide/)
