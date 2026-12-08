# Organizing Parent and Aggregator Together or Separately in a Multi-Module Maven Reactor

## 1. Two Roles Often Placed in One pom.xml, Yet Distinct

When working with a Maven *multi-module project*, there are two independent responsibilities:

- **Parent POM**: a POM that another project **declares in `<parent>`** to inherit shared information or build configuration, such as `groupId`, `version`, `properties`, `dependencyManagement`, and `pluginManagement`.
- **Aggregator POM**: a POM that has `<modules>` so Maven **collects child projects into a single reactor**, orders the build according to actual relationships, and executes the requested phases/goals.

A single `pom.xml` can play **both roles**:

~~~text
root/pom.xml              <- parent + aggregator
    |
    +-- greeting-core/pom.xml  <- <parent> points to root
    |
    +-- greeting-cli/pom.xml   <- <parent> points to root
~~~

It is also possible to **separate the two roles**:

~~~text
root/pom.xml                       <- aggregator, has <modules>
    |
    +-- build-parent/pom.xml        <- parent, does not need <modules>
    +-- greeting-core/pom.xml      <- inherits build-parent
    +-- greeting-cli/pom.xml       <- inherits build-parent
~~~

In the second structure, an aggregator can gather projects **that do not inherit from it**. Meanwhile, a parent POM can be inherited by many projects without **containing any `<modules>` list**.

**Key takeaway to remember:**

> **`<parent>` answers "where does this project inherit configuration from?", whereas `<modules>` answers "which projects must Maven gather into the reactor when running from here?". The two relationships do not automatically substitute for each other.**

This article guides you through choosing the combined or separated model, how to properly write `relativePath`, versioning, management, reactor commands, and a Java 17 example that builds on its own in Maven 3.9.x.

## 2. Comparison Table of the Two Relationships

| Question | Inheritance via Parent | Aggregation via Reactor |
| --- | --- | --- |
| Who declares the relationship? | The **child project** writes `<parent>`. | The **aggregator** writes `<modules>`. |
| What does the POM know? | The parent has `groupId:artifactId:version` coordinates and file path/repository resolution. | A list of relative paths to project modules. |
| Primary role | Configuration inheritance, version management, and plugin policies. | Collecting multiple projects, selecting the build set, and sorting build order. |
| Does it require `packaging=pom`? | A POM used as a parent POM must have `pom` packaging. | An aggregator using `<modules>` also typically has `pom` packaging. |
| Does it automatically add libraries to the classpath? | Not just by having `<parent>`; dependencies must be declared or genuinely inherited via `dependencies`. | No; `<modules>` does not create a Maven `<dependency>`. |
| Does it automatically trigger plugin goals? | `pluginManagement` does not automatically activate new goals merely by being inherited. | `<modules>` does not create any plugin execution. |
| Does it require the parent to be an aggregator? | No. | It does not require collected projects to inherit from the aggregator. |
| Effect when running from root | The parent model is applied to children with a matching `<parent>`. | The reactor builds the modules collected/selected by the aggregator. |
| Does `dependencyManagement` determine build order? | No. | The reactor sorts by **instantiated relationships** such as project dependencies, and only falls back to declaration order when no other rule applies. |

**Note:** `parent` in a POM is a build-model relationship, not Java inheritance or a Java package. Maven modules are also not JPMS modules (`module-info.java`); this exercise does not use JPMS.

Official sources: *Apache Maven — Introduction to the POM* and *Guide to Working with Multiple Modules*.

## 3. How Does Maven Model a Parent?

A child project declares:

~~~xml
<parent>
    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-root</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>greeting-core</artifactId>
~~~

This is a **child POM snippet**, not a complete POM. Maven locates the right parent POM according to the declared coordinates and `relativePath`/repository configuration.

If the child does not specify its own `groupId` or `version`, Maven can **inherit** those two values from the parent, whereas **`artifactId` is not inherited** because each project needs its own artifactId.

Items commonly inherited or merged per the Maven model:

- `groupId` and `version` if the child does not set its own.
- Shared `properties`, such as `maven.compiler.release=17`.
- `dependencyManagement` to manage versions/scopes/exclusions when a dependency is declared.
- `pluginManagement` to manage default versions/configurations for used plugins.
- `dependencies` and `build/plugins` if the parent intentionally declares them there; merge/inheritance rules must be understood clearly.
- Organization/repositories/reporting info and certain other metadata per POM inheritance rules.

Points **not to misunderstand**:

- `<modules>` is not a list automatically "inherited by the child to run other modules."
- The parent's `<artifactId>` does not become the child's artifactId.
- `profiles` in a POM are not simply copied verbatim as independent profiles of the child; the **effects of active profiles in the parent** can participate in the effective model depending on the case.
- Having `<dependencyManagement>` in the parent does not give the child **automatic dependencies**; the child still must declare actual dependencies.
- Parent `<pluginManagement>` does not create new executions in the child if the plugin is not referenced/bound appropriately.

Therefore, to know **what a child actually receives**, inspect the **effective POM** of that exact child instead of looking only at the parent POM.

## 4. What Does an Aggregator Do with `<modules>`?

A simple aggregator:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>greeting-core</module>
        <module>greeting-cli</module>
    </modules>
</project>
~~~

Each `<module>` is a **relative path from the directory containing the aggregator POM**, not necessarily a Maven artifactId or a Java package.

The Maven reactor performs three main tasks:

1. Collects the Maven projects declared by the aggregator, including nested aggregators when present.
2. Analyzes **actually declared** relationships between those projects to determine a valid build order.
3. Builds/runs goals for the selected set of projects, following dependency order or other relationships supported by the reactor.

If `greeting-cli` has a dependency on `greeting-core`, Maven will normally build core before CLI **even if the two `<module>` entries are written in reverse order**. This is due to the **project dependency**, not because the children inherited the same parent.

According to the official Maven 3 guide, the reactor also considers certain other instantiated relationships such as **plugin declarations**, **plugin dependencies**, and **build extension declarations** referencing a project in the reactor. `dependencyManagement` and `pluginManagement` **do not create reactor sort relationships** merely by having managed entries.

## 5. When to Choose Parent + Aggregator in One Place?

The combined model is suitable when:

- Small or medium monorepo where child projects belong to the same product.
- Modules **share the same release lifecycle/version** and mostly the same build policies.
- Children genuinely want to inherit shared Java release, plugin versions, encoding, test dependency versions, etc.
- A single command at root should build all projects.
- The team wants simple onboarding: **one root `pom.xml`** both explains modules and holds shared configuration.

Example:

~~~text
greeting-combined/
├── pom.xml              <- parent + aggregator
├── greeting-core/
│   ├── pom.xml           <- inherits ../pom.xml
│   └── src/
└── greeting-cli/
    ├── pom.xml           <- inherits ../pom.xml
    └── src/
~~~

Benefits:

1. Fewer POM files, fewer places to check.
2. Children use `<relativePath>../pom.xml</relativePath>` naturally.
3. A plugin policy change can be applied consistently across all children.
4. Reactor root is very easy to run: `mvn clean verify`.
5. Shared versions are generally easier to manage within the same repository.

Limitations:

- The parent can easily bloat and hold configuration no longer suitable for every child.
- If a library in another repository only needs to inherit build policies, pulling in the parent POM of a specific product reactor can cause unnecessary **coupling**.
- A parent POM published for external consumers might carry `<modules>` referencing a source tree that does not exist on the consumer's side; this does not by itself fail artifact dependencies, but complicates lifecycle and release governance if shared across independent repositories.
- Build plugins placed directly in `build/plugins` may run or be inherited more broadly than intended.

**Practical criterion:** if owned by the same team, sharing the same release cadence, and modules are consistent, the combined model is usually the simplest and clearest choice.

## 6. Example A: Parent and Aggregator Sharing the Root POM

### 6.1. Complete File Structure

Create the project:

~~~text
greeting-combined/
├── pom.xml
├── greeting-core/
│   ├── pom.xml
│   ├── src/main/java/org/example/reactor/core/GreetingFormatter.java
│   └── src/test/java/org/example/reactor/core/GreetingFormatterTest.java
└── greeting-cli/
    ├── pom.xml
    └── src/main/java/org/example/reactor/cli/Main.java
~~~

The example uses **Java 17+, Maven 3.9.x**, JUnit Jupiter 5.11.4, Maven Compiler Plugin 3.13.0, and Maven Surefire Plugin 3.5.2. Plugin versions are **pinned examples**, not assumed to be the latest production releases.

We intentionally introduce a **CLI → core** dependency so learners can observe Maven reactor sorting. No external runtime libraries are needed; when running Java, we pass both JARs on the classpath.

### 6.2. greeting-combined/pom.xml — Root as Both Parent and Aggregator

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-root</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <!-- The dependency graph, not this list's order, places core first. -->
        <module>greeting-cli</module>
        <module>greeting-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.example.reactor</groupId>
                <artifactId>greeting-core</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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

**This is a standalone, valid POM** with `pom` packaging.

- Root has `<modules>`, so it is an **aggregator**.
- Both children will use `<parent>...greeting-root...</parent>`, so root is also a **parent**.
- `dependencyManagement` manages the versions of `greeting-core` and JUnit; it **does not automatically add them as project dependencies** in the two children.
- `pluginManagement` manages compiler/surefire/jar versions when those plugins are used by the lifecycle. It **does not bind a new custom goal** merely by having an entry in management.
- `packaging=pom` means root **does not automatically create `greeting-root-1.0.0.jar`**; root's job is configuration and orchestration.
- We placed `greeting-cli` before `greeting-core` in modules to test the false assumption "builds in declaration order"; the reactor still has to honor `greeting-cli` depending on core.

### 6.3. greeting-core/pom.xml — Child Inheriting Root

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-root</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

In this child:

- `groupId` and `version` are inherited from root.
- `artifactId=greeting-core` is its own identifier, not inherited.
- The JUnit dependency has **`scope=test`**, and its version is omitted because the parent `dependencyManagement` manages `5.11.4`.
- JAR packaging means `greeting-core` produces a library JAR.
- The child does not need to declare the compiler plugin version itself; parent configuration and lifecycle mapping apply via the effective POM.

**Note on test dependencies:** if you only put JUnit in the parent's `dependencyManagement` without a `<dependency>` in core as shown above, the test compiler **cannot see** JUnit automatically.

### 6.4. greeting-cli/pom.xml — Child Depending on Core

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-root</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.reactor</groupId>
            <artifactId>greeting-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

This is the **real Maven dependency edge**: from `greeting-cli` to `greeting-core`. The parent manages the version so the child does not have to repeat `1.0.0` in the dependency.

If you delete this `<dependencies>` block, simply having both modules listed by the aggregator **does not create a compile dependency**. `Main.java` with its import from core will not compile in a standard setup.

### 6.5. Java 17 Source: GreetingFormatter.java

Path `greeting-core/src/main/java/org/example/reactor/core/GreetingFormatter.java`:

~~~java
package org.example.reactor.core;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String greet(String rawName) {
        String name = rawName.strip();
        if (name.isEmpty()) {
            name = "guest";
        }
        return "Hello, " + name + "!";
    }
}
~~~

The code needs no third-party library. `String.strip()` is in JDK 11+, and Java 17 supports it. Calling `greet(" Maven ")` returns `"Hello, Maven!"`. `greet("   ")` returns `"Hello, guest!"`. The example assumes `rawName` is non-null; null is intentionally unhandled in this simple API.

### 6.6. Test Source: GreetingFormatterTest.java

Path `greeting-core/src/test/java/org/example/reactor/core/GreetingFormatterTest.java`:

~~~java
package org.example.reactor.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingFormatterTest {
    @Test
    void trimsNameAndHandlesBlankString() {
        assertEquals("Hello, Maven!", GreetingFormatter.greet(" Maven "));
        assertEquals("Hello, guest!", GreetingFormatter.greet("   "));
    }
}
~~~

This is **one JUnit Jupiter test method** containing two assertions. `GreetingFormatterTest` matches Surefire's `*Test` convention. JUnit Jupiter allows package-private classes and test methods.

With this core test, when the reactor runs the `test` phase, the unit test is picked up and run by Surefire. Do not call this code an integration test just because the build has multiple Maven modules; it is still a small, isolated logic test.

### 6.7. App Source: Main.java

Path `greeting-cli/src/main/java/org/example/reactor/cli/Main.java`:

~~~java
package org.example.reactor.cli;

import org.example.reactor.core.GreetingFormatter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("message=" + GreetingFormatter.greet(" Maven "));
    }
}
~~~

The code imports `GreetingFormatter` from the core JAR. This relationship requires the dependency in `greeting-cli/pom.xml` and forces the reactor to build core before CLI.

## 7. Building and Running Example A: Verifiable Results

From the `greeting-combined/` directory:

~~~bash
mvn -B -ntp clean verify
~~~

If Maven/JDK are compatible and plugins/JUnit can be resolved, the reactor collects root + 2 child projects. Per the `greeting-cli -> greeting-core` relationship, core must be built before CLI even though root `<modules>` lists CLI first.

Key artifacts after the build:

~~~text
greeting-core/target/greeting-core-1.0.0.jar
greeting-cli/target/greeting-cli-1.0.0.jar
greeting-core/target/surefire-reports/
~~~

This is an **abbreviated tree**, not the entire `target/` or Maven log. Test class `GreetingFormatterTest` contains **one test method**. CLI does not yet configure `Main-Class` in its manifest, and the CLI JAR does not bundle the core dependency inside itself. So do not expect `java -jar greeting-cli/target/greeting-cli-1.0.0.jar` to work immediately.

Run on Linux/macOS from root:

~~~bash
java -cp "greeting-cli/target/greeting-cli-1.0.0.jar:greeting-core/target/greeting-core-1.0.0.jar" org.example.reactor.cli.Main
~~~

**Exact stdout of the `java` command alone:**

~~~text
message=Hello, Maven!
~~~

On Windows PowerShell/CMD, separate classpath entries with `;`:

~~~powershell
java -cp "greeting-cli\target\greeting-cli-1.0.0.jar;greeting-core\target\greeting-core-1.0.0.jar" org.example.reactor.cli.Main
~~~

**The Java output is identical.** The two JAR names follow artifactId/version because we did not customize `build.finalName`. If you run `java -cp` with only the CLI JAR and omit the core JAR, the application will fail with `NoClassDefFoundError` when loading `GreetingFormatter`; a proper reactor build does not mean the `java` command automatically discovers all Maven dependencies.

## 8. Important Reactor Commands in the Combined Model

Execute at the **root aggregator** `greeting-combined/`:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp -pl :greeting-cli -am package
mvn -B -ntp -pl :greeting-core test
mvn -B -ntp -N validate
~~~

Explanation:

- `clean verify`: builds all modules collected by the reactor through `verify`.
- `-pl :greeting-cli`: selects the Maven project with artifactId `greeting-cli` in the reactor.
- `-am` or `--also-make`: additionally selects required reactor project dependencies, including `greeting-core`. Without `-am`, CLI may require the core artifact to already be installed or resolvable from a repository.
- `-pl :greeting-core`: selects only the core project. Goals such as `test` run only on the actually selected projects.
- `-N` or `--non-recursive`: processes only the current POM without recursing into modules. With root `pom` packaging, `-N validate` does not compile the two JARs.

**Why run from the right location?** If you `cd` into `greeting-cli/` and run `mvn package`, Maven can read the child POM and the parent at `../pom.xml`, yet **does not automatically assemble the full reactor from the parent aggregator** just because the child has `<parent>`. If the core dependency is not yet in a local/remote repository, an isolated child build can fail. Run from the aggregator root with `-pl :greeting-cli -am`, or install/deploy the core artifact properly.

## 9. When Should Parent Be Separated from Aggregator?

The separated model is appropriate when:

1. A **build parent** needs to be shared across multiple repositories/products, where each product has a different set of modules.
2. A repository wants a **lightweight root aggregator** that only describes which products are built, avoiding coupling tool policies with reactor orchestration.
3. Modules share common build configuration but do not necessarily need to be built together for every task.
4. An organization wants to release the **build-parent POM** on its own release lifecycle independently of each application product.
5. CI needs to change reactor composition (module selection/profiles) independently of a cleanly versioned/pinned parent POM.
6. Multiple product roots apply an organizational parent without wanting the parent to know the paths to all projects across every repository.

Separated structure in the **same repository**:

~~~text
greeting-split/
├── pom.xml                <- aggregator only
├── build-parent/
│   └── pom.xml            <- parent only
├── greeting-core/
│   └── pom.xml            <- parent: ../build-parent/pom.xml
└── greeting-cli/
    └── pom.xml            <- parent: ../build-parent/pom.xml
~~~

This structure has **four POMs** instead of the three POMs in Example A. In return, the roles are clear, and `build-parent` can be managed/released as an independent POM artifact.

**Do not split without a real need.** Splitting purely for "theoretical purity" forces newcomers to track extra files and publication order without yielding real benefit.

## 10. Example B: Root Aggregator Separated from build-parent POM

For a fair comparison, use the **exact same three Java source files from Sections 6.5–6.7**, with the same packages/classes/methods, changing only the Maven POMs.

Complete structure:

~~~text
greeting-split/
├── pom.xml
├── build-parent/
│   └── pom.xml
├── greeting-core/
│   ├── pom.xml
│   ├── src/main/java/org/example/reactor/core/GreetingFormatter.java
│   └── src/test/java/org/example/reactor/core/GreetingFormatterTest.java
└── greeting-cli/
    ├── pom.xml
    └── src/main/java/org/example/reactor/cli/Main.java
~~~

**Do not mix POMs from Example A and Example B under the same root.** These are **two alternative layouts**, not two systems meant to run together. The Java files are copied verbatim from A to B to test the POM structural difference.

### 10.1. greeting-split/pom.xml — Aggregator-Only Root

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>build-parent</module>
        <module>greeting-cli</module>
        <module>greeting-core</module>
    </modules>
</project>
~~~

Root has `<modules>`, so it is an **aggregator**, yet children `greeting-core` and `greeting-cli` **do not declare this root as their parent**. Root does not contain `dependencyManagement` or `pluginManagement` in this example; those configurations belong to `build-parent`.

Consequences:

- Running `mvn clean verify` from root collects the listed projects.
- Root `greeting-reactor` **does not become the groupId/artifactId/version parent of the children** merely because it has `<modules>`.
- Root does not automatically share `properties` with children through aggregation.
- `<module>build-parent</module>` makes the parent POM **present in the reactor's project set** when run from root. This is useful for a shared build/release, but it is **not a strict prerequisite for a parent to be inherited** once resolvable via file path/repository.

We still list CLI before core to show that the **project dependency relationship** determines the order of the two JARs.

### 10.2. greeting-split/build-parent/pom.xml — Parent Without Aggregation

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-build-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.example.reactor</groupId>
                <artifactId>greeting-core</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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

This parent **has no `<modules>`**: it is a POM acting as a **configuration source**, not an instruction orchestrating all child projects. Children inherit it only if `<parent>` points to the exact coordinates.

When published/reused in another repository, this parent makes sense independently of a specific product's directory structure.

**Design point:** Because `build-parent` does not declare application dependencies in `build/dependencies` (or top-level `<dependencies>`), it does not pull a library into every child merely by being inherited. It only manages versions. This is good for sharing build policies without accidentally altering each application's dependency graph.

### 10.3. greeting-split/greeting-core/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../build-parent/pom.xml</relativePath>
    </parent>

    <artifactId>greeting-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Unlike Example A, the child **does not point to `../pom.xml`**. From `greeting-core/`, to find `greeting-split/build-parent/pom.xml`, the right path is `../build-parent/pom.xml`.

Maven checks the POM at the relative path against the expected coordinates. If `relativePath` points to the root aggregator (artifactId `greeting-reactor`) while `<parent>` expects `greeting-build-parent`, Maven may report **parent.relativePath points at wrong local POM** or fail to resolve the parent.

Do not fix this by forcing the aggregator and parent artifactIds to match; fix the path and coordinates instead.

### 10.4. greeting-split/greeting-cli/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../build-parent/pom.xml</relativePath>
    </parent>

    <artifactId>greeting-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.reactor</groupId>
            <artifactId>greeting-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Here, `greeting-cli` simultaneously:

- **Inherits** configuration from `greeting-build-parent`.
- **Depends** on the `greeting-core` artifact via a Maven project dependency.
- **Is included in the reactor** by aggregator `greeting-reactor` when building from root.

Those are **three independent relationships**. Parent inheritance does not replace Maven dependencies, and aggregator membership does not replace Maven dependencies. `<modules>` can list CLI before core, yet Maven must still honor CLI's dependency on core when building.

## 11. Building and Running Example B

At root `greeting-split/`:

~~~bash
mvn -B -ntp clean verify
~~~

Maven collects:

~~~text
org.example.reactor:greeting-reactor:1.0.0       packaging pom
org.example.reactor:greeting-build-parent:1.0.0  packaging pom
org.example.reactor:greeting-core:1.0.0          packaging jar
org.example.reactor:greeting-cli:1.0.0           packaging jar
~~~

This is a list of **projects expected to be collected**, not verbatim ordering or log output. Both parent and aggregator have `pom` packaging and **do not produce separate JARs**; the two children package main JARs. Maven needs core before CLI due to CLI's actual dependency.

Run the same Java program with a classpath similar to Example A:

~~~bash
java -cp "greeting-cli/target/greeting-cli-1.0.0.jar:greeting-core/target/greeting-core-1.0.0.jar" org.example.reactor.cli.Main
~~~

**Exact stdout of the Java command alone:**

~~~text
message=Hello, Maven!
~~~

On Windows:

~~~powershell
java -cp "greeting-cli\target\greeting-cli-1.0.0.jar;greeting-core\target\greeting-core-1.0.0.jar" org.example.reactor.cli.Main
~~~

The result is identical. The Java files in Example B are **verbatim copies** of Sections 6.5–6.7, because the lesson compares **how parent and aggregator are organized**, without changing app behavior.

If you run:

~~~bash
mvn -B -ntp -f build-parent/pom.xml clean verify
~~~

Maven only sees the `build-parent` POM, which **contains no `<modules>`**. This command **does not build all of greeting-core/CLI**. To build the entire reactor, run at the root aggregator `greeting-split/pom.xml`.

## 12. relativePath in Both Models: A Very Common Mistake

### 12.1. Default Value of relativePath

In Maven 3, if `<relativePath>` is omitted, the default value under `<parent>` is typically:

~~~xml
<relativePath>../pom.xml</relativePath>
~~~

Maven tries the parent POM at that path first while checking matching coordinates. If no valid local parent is found, Maven resolves the parent from repositories via the appropriate mechanism.

This fits **Model A**, where the parent sits in the directory directly above the child:

~~~text
greeting-combined/pom.xml
greeting-combined/greeting-core/pom.xml
~~~

However, in **Model B**, the parent is in a sibling directory:

~~~text
greeting-split/build-parent/pom.xml
greeting-split/greeting-core/pom.xml
~~~

so it must explicitly declare:

~~~xml
<relativePath>../build-parent/pom.xml</relativePath>
~~~

### 12.2. relativePath Is Not a Module Path

In the aggregator:

~~~xml
<module>greeting-core</module>
~~~

the path is interpreted **from the aggregator POM** to the core project.

In the child:

~~~xml
<relativePath>../build-parent/pom.xml</relativePath>
~~~

the path is interpreted **from the child project** to the parent POM.

The two paths point in **opposite directions**. Therefore, you cannot use `relativePath` to "add a module" or `<modules>` to "declare a parent."

### 12.3. When the Parent Is Distributed via a Repository

With a shared corporate parent already published to a Maven repository, you might see:

~~~xml
<parent>
    <groupId>org.example.build</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>3.2.0</version>
    <relativePath/>
</parent>
~~~

**This is an illustrative snippet** of a different parent from the runnable examples. An empty `<relativePath/>` in Maven 3 instructs Maven to skip local parent lookup via the default path and prioritize resolution from repositories. The project must have the parent POM installed or downloadable from a remote repository. Do not copy this into Example B because there the parent **lives in the same source tree** and is not necessarily published yet.

Maven 4 documentation introduces changes to how parents are located within the set of projects being built; this lesson's primary guide **targets Maven 3**. When migrating to Maven 4, consult Maven 4-specific docs rather than assuming all resolution details are identical.

## 13. What Is Actually Inherited vs. Not Inherited by Default

| Element | Managed/Inherited via Parent POM? | Aggregator POM with Only `<modules>`? |
| --- | --- | --- |
| `groupId`, `version` | Can be inherited by children when the child uses `<parent>`. | Does not change module groupId/version merely by aggregating. |
| `artifactId` | Child must specify its own artifactId. | Does not affect child artifactId. |
| `properties` (Java release/encoding) | Can be inherited and intentionally overridden. | Does not flow down to modules if they do not inherit the aggregator. |
| `dependencyManagement` | Children can receive managed versions/scopes/exclusions. | Does not apply to modules that do not inherit. |
| `dependencies` | Can be inherited if the parent places actual dependencies here. | Does not add dependencies merely by listing a module. |
| `pluginManagement` | Children can inherit plugin versions/default config. | Does not adjust plugin config of modules that do not inherit. |
| `build/plugins` | Subject to inheritance/merge/execution rules. | Does not run on children that do not inherit. |
| `modules` | Not a child → parent inheritance mechanism. | Read by Maven to collect reactor modules. |
| `repositories`/`pluginRepositories` | Can participate in the effective model per Maven rules. | Does not automatically supply config to modules unless inherited. |
| `profiles` | Effects of active profiles from the parent can enter the model; profile definitions are not simply copied. | Only profile-defined modules if the corresponding profile is active; not inheritance. |

**A practical risk:** if a shared root is both parent and aggregator, a plugin goal placed in `build/plugins` can be inherited by every child and run multiple times, even when you only wanted it to run once at root. For aggregator-style goals (generating a release report, distribution ZIP, aggregated SBOM), choose the proper plugin goal semantics, configure `<inherited>false</inherited>` where appropriate, or move the plugin execution to a reactor-only project.

Conversely, placing a plugin only in `pluginManagement` without invoking/binding it does not guarantee it executes. Use `effective-pom` and actual logs to verify.

## 14. dependencyManagement vs. dependencies, pluginManagement vs. plugins

### 14.1. dependencyManagement

The parent only specifies:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.reactor</groupId>
            <artifactId>greeting-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This **does not turn every child into a consumer of greeting-core**. Only a child that **declares an actual `<dependency>`**, such as `greeting-cli`, establishes the `CLI → core` relationship in the project graph.

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-core</artifactId>
    </dependency>
</dependencies>
~~~

Version `1.0.0` is supplied by the parent management for this actual entry.

**Reactor sorting:** Maven using `dependencyManagement` solely to pick versions is not treated as a dependency edge. In Models A and B, the actual relationship resides in `greeting-cli/pom.xml`.

### 14.2. pluginManagement

The parent manages:

~~~xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</pluginManagement>
~~~

The benefit is that children can use the managed version/configuration when the Maven lifecycle or plugin declaration applies the compiler plugin. However, a custom plugin outside the default lifecycle will **not automatically run a new execution** merely by appearing in `pluginManagement`. To run an actual task, there must be a plugin execution in `build/plugins` (or a suitable lifecycle binding).

**Do not put every plugin directly in the parent's `build/plugins`** just to pin versions; distinguish "managing policy" from "forcing execution." Especially with aggregator-only tasks, placing them at the wrong inheritance level can cause repeated executions or duplicate artifacts.

## 15. Reactor Sort Order: Do Not Confuse List Order with Dependency Order

In both examples, the aggregator lists:

~~~xml
<modules>
    <module>greeting-cli</module>
    <module>greeting-core</module>
</modules>
~~~

Yet `greeting-cli/pom.xml` has:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.reactor</groupId>
        <artifactId>greeting-core</artifactId>
    </dependency>
</dependencies>
~~~

Therefore, the Maven reactor must ensure core is built before CLI so CLI gets the right artifact/classpath.

The Apache Maven 3 reactor guide lists the relationships that can influence sorting: **actual project dependencies**, **plugin declarations referencing a reactor module**, **plugin dependencies**, and **build extension declarations** referencing a reactor module. When no constraint applies, the order in `<modules>` may be used as a fallback.

**Two crucial points:**

1. `<dependencyManagement>` only manages versions; it does not create an edge.
2. `<pluginManagement>` also does not automatically create an edge.

If you remove the `CLI → core` dependency while keeping core in `<modules>`, Maven **does not automatically add core to CLI's compiler classpath**. Even if you reorder `<modules>` so core is listed first, CLI still lacks the dependency declaration and will fail to compile because `GreetingFormatter` cannot be resolved.

To understand the reactor build order, check **Reactor Build Order** in the logs and dependency declarations, rather than inferring it solely from XML `<modules>`.

## 16. Parent and Aggregator Do Not Have to Sit in the Same Directory

Choose one of the following layouts depending on your goal:

### 16.1. Together, Direct Subdirectories

~~~text
project/
  pom.xml                  # parent + aggregator
  module-a/pom.xml
  module-b/pom.xml
~~~

Children use `<relativePath>../pom.xml</relativePath>`. This is the easiest pattern to learn.

### 16.2. Parent in a Sibling Directory to Children, Aggregator at Root

~~~text
project/
  pom.xml                  # aggregator only
  build-parent/pom.xml     # parent only
  module-a/pom.xml
  module-b/pom.xml
~~~

Children use `<relativePath>../build-parent/pom.xml</relativePath>`, while the aggregator uses `<module>build-parent</module>`, `<module>module-a</module>`, `<module>module-b</module>`.

### 16.3. Parent in a Shared Repository, Aggregator in Product Repo

~~~text
product-repo/
  pom.xml                  # aggregator only
  service/pom.xml          # parent from artifact repository
  cli/pom.xml              # parent from artifact repository
~~~

Children set parent `org.example.build:company-build-parent:3.2.0` and can use `<relativePath/>` to intentionally force repository resolution. Here, **no local `build-parent` directory** needs to be listed by the aggregator.

### 16.4. Aggregator in a Subdirectory Rather Than Root

Maven allows an aggregator POM at `build/aggregator/pom.xml` listing modules with appropriate relative paths, such as `../../module-a`. However, choosing a non-root layout can make CI commands and `-f` harder to read. Never put machine-specific absolute paths or paths valid only on one team member's laptop in module paths.

**Rule:** `<modules>` is calculated from the aggregator POM; `<relativePath>` is calculated from the child POM. Design the source tree first, then fill in paths in the proper direction.

## 17. Why Must the Parent POM Still Be Resolved When Building a Child Independently?

When Maven reads a child POM containing:

~~~xml
<parent>
    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-build-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../build-parent/pom.xml</relativePath>
</parent>
~~~

Maven must build the child's **effective model**: it must locate the parent POM to know properties, version management, plugin defaults, etc. Without the parent, Maven cannot build the child model properly.

In a shared repository (Example B), the path `../build-parent/pom.xml` suffices for Maven to locate the parent when the full source tree is present. If the child is checked out/built **separately** (without the `build-parent` directory), the parent POM must already exist in a local/remote repository or use a suitable distribution strategy.

**Do not use `-am` to fix parent resolution errors.** `-am` selects reactor dependencies of a project; it does not conjure a missing parent POM from disk/repository. If the local parent is missing and the child POM needs it, Maven can fail right during model building.

For parents shared across multiple repos:

1. Publish the parent with clear coordinates and version.
2. Configure repositories/mirrors per organizational policy.
3. Pin `<parent><version>...` in consuming projects.
4. Test the build from a clean checkout without relying on a parent POM accidentally cached locally.
5. When bumping the parent version, evaluate impacts on compile/test/plugin policies separately.

This is one of the architectural reasons why a **shared parent should often be separated from a product aggregator**.

## 18. Are a Parent POM and a BOM the Same Thing?

**No.** A `pom`-packaged POM can be used as:

- A **Parent POM** via `<parent>`: provides broad inheritance including properties/pluginManagement/dependencyManagement, etc.
- A **BOM (Bill of Materials)** when imported via `<dependencyManagement><dependency scope="import" type="pom">`: primarily provides **dependency management** without bringing along full parent inheritance.
- An **Aggregator** via `<modules>`: selects projects participating in the reactor.
- A single project can play one or several roles depending on how it is used.

Example **BOM import snippet**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.build</groupId>
            <artifactId>company-dependencies-bom</artifactId>
            <version>5.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an illustrative snippet **separate from the runnable projects in Sections 6/10**; no actual BOM artifact accompanies this lesson.

A project has only **one direct parent** in `<parent>`, yet it can import multiple BOMs with proper version/conflict governance. Thus organizations often:

- Use a **shared build parent** to manage Java/plugin/quality policies.
- Use a **BOM** to manage a set of dependency versions shared across products.
- Use an **aggregator** to group source projects within each repository/product.

There is no need for a single mega-parent doing everything if the three lifecycles/versions differ.

## 19. How to Inspect the Effective POM and Reactor Graph

### 19.1. Effective POM for a Child

In the root of Example A or B:

~~~bash
mvn -B -ntp -pl :greeting-cli org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
~~~

The Help Plugin command shows how the child ultimately receives information from the parent and Super POM. Look for:

- `groupId=org.example.reactor` and `version=1.0.0`.
- `dependencyManagement` containing `greeting-core=1.0.0`.
- `build/plugins`/`pluginManagement` receiving the appropriate compiler/surefire/jar versions.
- `greeting-cli` having an actual dependency on `greeting-core`.
- **Do not** infer that a config appearing in the effective POM always means the plugin goal ran; check lifecycle bindings and logs.

To save output to a file per plugin configuration, you can use the Help Plugin's `-Doutput=...` option if supported; choosing a specific path is not required for this lesson.

### 19.2. Dependency Tree

~~~bash
mvn -B -ntp -pl :greeting-cli org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

With the lesson's model, the CLI tree contains the dependency on:

~~~text
org.example.reactor:greeting-core:jar:1.0.0:compile
~~~

This is a **line describing expected coordinates**, not the full Maven log. It shows how the dependency graph differs from merely putting core in `<modules>`.

### 19.3. Reactor Selection

~~~bash
mvn -B -ntp -pl :greeting-cli -am clean package
~~~

Maven selects CLI along with the required reactor dependencies; the program needs core to compile. Use this command when you only want to build the CLI application and its related internal dependencies.

### 19.4. Checking Inherited Version

~~~bash
mvn -B -ntp -pl :greeting-cli org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.version -q -DforceStdout
~~~

With both models currently using version `1.0.0`, the expected value is:

~~~text
1.0.0
~~~

This is the **expected return value**; it does not guarantee Maven logs won't include extra metadata if plugin versions/environments differ.

## 20. Two Ways to Organize a Parent Across Multiple Repositories

### 20.1. Separate Centrally Published Parent

A platform team owns:

~~~text
build-conventions-repo/
  pom.xml   -> org.example.build:company-build-parent:3.2.0
~~~

Different product repos have their own aggregators, and children use:

~~~xml
<parent>
    <groupId>org.example.build</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>3.2.0</version>
    <relativePath/>
</parent>
~~~

Advantages: policies are versioned and upgraded intentionally; product aggregators do not depend on the parent's source path in another repo.

Risks: a parent publication outage or mirror disallowing downloads causes new builds to fail; changing the parent version can upgrade Maven plugins, Java release, or test policies simultaneously. Requires release notes, compatibility checks, and repository governance.

### 20.2. Separate Parent Located Right Inside the Monorepo

Model B keeps the parent in `build-parent/` while the root aggregator contains all modules. That separates **POM roles**, without forcing separation of **Git repositories** or publishing the parent separately.

Advantages: changes to the parent and children can still be tested in the same PR/repo; the `pom`-packaged parent participates in the reactor; developers do not have to install the parent manually when building from root with the right local `relativePath`.

Drawbacks: more POM files, and running directly from a child may still require the parent source to also be checked out.

**Choose based on governance/release needs**, not a dogma that "a parent must live in another repository."

## 21. Pitfalls When Migrating from the Combined Model to the Split Model

Suppose a child initially has:

~~~xml
<parent>
    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-root</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

After creating `build-parent/pom.xml` and a separate root aggregator, update it to:

~~~xml
<parent>
    <groupId>org.example.reactor</groupId>
    <artifactId>greeting-build-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../build-parent/pom.xml</relativePath>
</parent>
~~~

At the same time:

1. Move **properties/dependencyManagement/pluginManagement** intended for inheritance from the old root to the new `build-parent`.
2. Keep `<modules>` and `pom` packaging in the root aggregator, but **no longer treat it as the parent**.
3. Ensure `build-parent` is listed in the reactor if you want to build/publish it alongside the product.
4. Review `build/plugins` in the old root: which executions need to be inherited, which belong only at the aggregator, and which belong in a single child?
5. Review actual `dependencies`: do not accidentally move dependencies used by a single child into the parent, adding them to every child.
6. Set shared or independent versions per policy; if the parent version differs from the product version, children must declare the right parent version.
7. Verify `relativePath`s on both Linux and Windows; use `/` in POM paths for good portability.
8. Run a clean build from root, then test building individual modules using the `-pl/-am` strategy.
9. Compare the effective POM before and after migration for a representative child, especially compiler/surefire/plugins, dependency versions, and repositories.
10. Update CI scripts to run the right aggregator POM, not confusing `-f build-parent/pom.xml` with a full reactor build.

**Do not mass-rename application artifact coordinates unnecessarily.** Parent/aggregator names can change while `greeting-core` and `greeting-cli` keep `org.example.reactor:...:1.0.0` in the demo; update consumer dependencies only if the app GAV actually changes.

## 22. Commonly Misused Maven Commands

| Command/Setting | Wrong Expectation | Behavior to Understand |
| --- | --- | --- |
| `mvn -f build-parent/pom.xml verify` | "Will run all children inheriting this parent." | Only runs the project and modules that POM aggregates; B's parent **has no modules**. |
| `mvn -N package` from root | "Will build the reactor quickly without plugins." | `-N` disables recursive reactor collection; runs only the root POM. |
| `mvn -pl :greeting-cli package` | "Automatically builds core because it shares modules." | Without `-am`, may require the core artifact in a repository; build set selects only CLI. |
| `mvn -pl :greeting-cli -am package` | "Gives CLI the Java classpath of all modules." | Only selects required reactor dependency projects; classpath is still determined by `<dependencies>`. |
| `mvn -pl :greeting-core -amd test` | "Runs only core." | `-amd` adds **reactor dependents** (e.g. CLI) if applicable, unlike `-am`. |
| `mvn -rf :greeting-cli verify` | "Automatically builds upstream modules lacking artifacts." | Resumes from a module; may require upstream artifacts to already exist, not equivalent to `-am`. |
| Putting core in `dependencyManagement` | "CLI can import core." | No, `<dependencies>` is still missing in CLI. |
| Putting compiler in `pluginManagement` | "All custom executions will run automatically." | No; management configures plugins that are actually used/bound. |
| `<parent><relativePath>../pom.xml` in layout B | "Root will find build-parent." | Wrong path; needs `../build-parent/pom.xml`. |
| Editing only root aggregator `<modules>` | "Immediately changes every child's plugin config." | No inheritance occurs if children do not point to root as parent. |

**Specifically about `-pl`:** a module can be selected by path or `:artifactId`; use the syntax appropriate to your project/Maven version. In a reactor with duplicate artifactIds across groups, choose a more explicit identifier to avoid ambiguity.

## 23. Shared Parent and Plugin Inheritance: Avoid Creating Side Effects for Every Module

The parent is typically where you place:

~~~xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</pluginManagement>
~~~

This is a good choice for managing the compiler version.

However, if you place an **actual plugin execution** in the parent's `build/plugins`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>
    <executions>
        <execution>
            <id>print-message</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target>
                    <echo message="parent-execution"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

then this snippet (if placed under `<build><plugins>`) can be **inherited** and applied in children, causing the echo to run across multiple modules. That behavior is useful if **every module** needs a policy check, but wrong if you only wanted a one-time operation at the product-level aggregator.

To restrict inheritance, some plugins or executions can use:

~~~xml
<inherited>false</inherited>
~~~

Only insert `<inherited>false</inherited>` where permitted by the POM/plugin schema and with a clear purpose. For work that truly needs to run once at the end of the reactor, also check whether the plugin goal is an aggregator goal and choose the right execution/phase. `<inherited>false</inherited>` **does not automatically turn an arbitrary goal into an aggregator goal**.

In Examples A/B, we do **not** run Antrun; the example above is an **illustrative snippet of a possible anti-pattern**, not part of the runnable POMs.

## 24. Parent, Children, and Release Versioning

In Example A:

~~~text
org.example.reactor:greeting-root:1.0.0       <- parent + aggregator
org.example.reactor:greeting-core:1.0.0       <- child library
org.example.reactor:greeting-cli:1.0.0        <- child app
~~~

In Example B:

~~~text
org.example.reactor:greeting-reactor:1.0.0       <- aggregator
org.example.reactor:greeting-build-parent:1.0.0  <- parent
org.example.reactor:greeting-core:1.0.0          <- child library
org.example.reactor:greeting-cli:1.0.0           <- child app
~~~

Both layouts use version `1.0.0` for illustration. **In practice, the parent version and product/app versions do not have to match.** A corporate parent might be `3.2.0` while an app is released as `2026.11`. Changing the parent version is a build-policy upgrade decision and does not mean the app version must increase unless your release process requires it.

### 24.1. Why Does the Parent POM Need to Be Published?

When a child JAR is uploaded to a Maven repository, its POM typically contains `<parent>`. A clean consumer/build machine needs to resolve that parent when constructing the child's effective POM per Maven rules. If the parent is not in the repository and has no valid local source path, Maven may fail to read the child model even though the JAR file exists.

Therefore, when publishing modules for users outside the reactor:

- Ensure the parent POM can be resolved by its exact GAV, especially with corporate/private repositories.
- Ensure dependency versions/classifiers and POM metadata are accurate.
- Do not just copy `target/*.jar` and omit the POM/parent while expecting Maven consumers to automatically resolve the transitive graph.

### 24.2. Does an Aggregator Need to Be Published?

**Not by default.** If the root aggregator is only used to orchestrate source builds, a consumer using a child JAR **does not need the aggregator POM** merely because the child is listed by root. If the aggregator is **also the parent** (Model A), that parent POM does need to be resolvable in its capacity as parent.

In Model B, you can choose not to publish `greeting-reactor` if it is purely orchestration; however, `greeting-build-parent` must be published if published children still reference it in their POMs and consumers must resolve via a repository.

**Note:** `mvn install` from the root reactor normally installs all selected POM modules into the local repository. The presence of an aggregator POM in the repository does not mean consumers need to declare it as a dependency.

## 25. CI/CD: Which Commands to Run and How to Set Cache

For both A and B, pipelines should run from the **aggregator root** when verifying the whole product:

~~~bash
mvn -B -ntp clean verify
~~~

If you only want to verify CLI and its dependencies:

~~~bash
mvn -B -ntp -pl :greeting-cli -am clean verify
~~~

Do not pick `build-parent/pom.xml` as the build entrypoint in Model B when the goal is to build the whole product.

An illustrative GitHub Actions workflow:

~~~yaml
name: Maven reactor verify
on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify all reactor modules
        run: mvn -B -ntp clean verify
~~~

This is an **example workflow**, assuming the runner already has a recent/compatible Maven and the repository root is the aggregator. It does not pin the Maven distribution version; in production, use the Maven Wrapper or a controlled Maven version management mechanism.

If the project has the Maven Wrapper committed to Git, the corresponding command is:

~~~bash
./mvnw -B -ntp clean verify
~~~

However, Examples A/B **do not create wrapper files**. Do not run `./mvnw` if the repository lacks the actual files. On Windows CI, shell commands must also fit the runner and wrapper script.

To avoid "works on my laptop because of local cache":

1. Use CI repositories/caches according to organizational policy.
2. Verify child POMs can resolve their parent in the checkout/repository as expected.
3. Check `mvn --version` and actual JDK 17, not just `maven.compiler.release`.
4. Use `-pl/-am` explicitly for partial builds.
5. Check statuses/test reports **per module**, not just the `pom`-packaged root POM.
6. For artifacts published to others, test resolution in a clean environment to catch an unpublished parent POM.

## 26. Common Error Cases and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Non-resolvable parent POM`. | Parent has wrong coordinates/version, wrong `relativePath`, or repository lacks parent. | Cross-check `<parent>`, relative path from child, parent artifact GAV, and repository permissions. |
| `parent.relativePath points at wrong local POM`. | Layout split the parent out, yet child still points to `../pom.xml`. | Change to `../build-parent/pom.xml` or follow parent repository resolution policy. |
| Root aggregator runs, yet child does not get Java 17 property. | Child does not inherit aggregator, inheriting another parent instead. | Put properties in the **actual parent** and check the effective POM. |
| Child fails compilation unable to find `GreetingFormatter`. | CLI has not declared a project dependency on core or cannot resolve the artifact. | Add `<dependency>` with proper GAV, build from root with `-am`, or install core. |
| `<modules>` order with CLI before core causes confusion. | Assumed list order is the entire build order. | Inspect reactor sort and Maven dependencies; `CLI → core` means core must build first. |
| `dependencyManagement` has core, yet CLI cannot import it. | Management does not create an actual dependency. | Add core to `greeting-cli/dependencies`. |
| Parent has `pluginManagement`, yet custom goal does not run. | Plugin is not bound/referenced. | Configure plugin execution in the right `build/plugins`. |
| Antrun/plugin execution runs on every child unexpectedly. | Inherited `build/plugins` from parent. | Check inheritance/`inherited=false`/intended execution scope. |
| `mvn -f build-parent/pom.xml verify` does not build core/CLI. | Parent is separated and has no `<modules>`. | Run from the **aggregator root**. |
| Running from CLI folder fails even though root build passes. | Child does not automatically form a full reactor from parent; core not installed. | Use root `-pl :greeting-cli -am` or install dependencies. |
| CI on clean checkout reports missing parent. | Parent only existed in laptop local cache or is unpublished. | Publish/install parent per policy or check out parent source with proper `relativePath`. |
| After splitting, consumer fails to resolve child POM. | Child references new parent not yet published. | Publish parent first/per release workflow and inspect POM metadata. |
| Root POM produces no JAR. | `pom` packaging working as designed. | Look for JARs in `greeting-core/target` or `greeting-cli/target`. |
| `java -jar greeting-cli-1.0.0.jar` does not run. | No `Main-Class` and core dependency is not bundled. | Use `java -cp` as shown, or configure an executable/fat JAR separately. |
| `mvn -N verify` builds only root. | `-N` disables recursion. | Remove `-N` when you want to build modules. |
| Parent build policy changed, yet children behave differently. | A module has overridden profiles/plugins/dependencies. | Inspect effective POM per module and plugin execution logs. |
| Shared parent breaks on older Java/Maven. | Parent upgraded compiler/plugin versions not yet supported by downstream toolchain. | Pin/check build toolchain, release notes, and test parent upgrades per product. |
| Aggregator contains personal machine module paths. | `<modules>` declared absolute/non-portable paths. | Use valid relative paths from the aggregator POM. |

**Diagnostic flow:** check which POM the project is being run from → check aggregator `<modules>` → check child `<parent>`/`relativePath` → check effective POM → check actual dependencies between modules → check reactor build order → check plugins and CLI selection.

## 27. Design Checklist Before Choosing a Model

- [ ] Distinguished inheritance, aggregation, and project dependencies as **three different relationships**.
- [ ] Know which project is the actual parent and which POM is the aggregator root.
- [ ] Parent POM has `pom` packaging and clear GAV coordinates.
- [ ] Aggregator POM has `pom` packaging and `<modules>` specifies valid relative paths.
- [ ] Child `<parent>` points to accurate coordinates/`relativePath`, rather than guessing from folder names.
- [ ] If intending to inherit `groupId`/`version`, child does not specify conflicting values unintentionally.
- [ ] Each child has a distinct `artifactId`.
- [ ] Versions for inter-module dependencies are managed or declared explicitly.
- [ ] Any child actually using another library must have `<dependencies>`; management does not add them automatically.
- [ ] Plugin versions and build policies are managed in the parent, with custom executions placed in the right project/phase.
- [ ] Reactor order is verified via instantiated dependencies, not relied on strictly from the modules list.
- [ ] If splitting the parent, decided whether to publish/build the parent alongside the root reactor.
- [ ] CI runs from the aggregator root, unless intentionally building only the parent.
- [ ] `-pl/-am/-amd/-N/-rf` are used intentionally, not confused with inheritance.
- [ ] Any child needing standalone builds can resolve both parent and project dependencies.
- [ ] Test reports and JAR outputs are checked in the proper child `target/`.
- [ ] Shared parent does not pull inappropriate executions/dependencies into every child.
- [ ] When releasing, Maven consumers can resolve the parent POM of published children.
- [ ] Release/version governance is documented if the parent is shared across repositories.
- [ ] After migration, compared effective POMs and ran clean builds before/after.

## 28. Self-Check Questions

1. **Do `<parent>` in the child and `<modules>` in the root mean the same thing?**  
   No. Parent specifies the source of **inheritance**; modules specifies the **aggregation/reactor** project set.

2. **Can a single root POM act as both parent and aggregator?**  
   Yes. Model A uses `greeting-root/pom.xml` with `pom` packaging, children point to root, and root lists modules.

3. **Can an aggregator gather projects that do not inherit from it?**  
   Yes. Model B's root `greeting-reactor` aggregates core/CLI; children inherit `greeting-build-parent`.

4. **Can a parent POM have no `<modules>`?**  
   Yes. A parent only needs to be pointed to by children and have `pom` packaging; it does not need to aggregate.

5. **Does `<modules>greeting-core</modules>` automatically provide a classpath to CLI?**  
   No. CLI needs an actual Maven dependency on core. Also, the valid XML is `<modules><module>greeting-core</module></modules>`.

6. **If modules list CLI before core, yet CLI depends on core, which project builds first?**  
   The reactor must build core before CLI according to the dependency edge.

7. **Does parent `dependencyManagement` automatically let a child import core?**  
   No. The child must still declare `<dependencies>`; management supports versions/scopes.

8. **In Model B, is setting `relativePath=../pom.xml` in the child correct?**  
   No; that is the aggregator with different coordinates. Use `../build-parent/pom.xml`.

9. **Does `mvn -f build-parent/pom.xml verify` build all of Reactor B?**  
   No; the parent declares no modules. Run from the aggregator root.

10. **If the parent is in a remote repository, can `<relativePath/>` be used?**  
    Yes, that disables local parent lookup by relative path in Maven 3; the parent must resolve from a repository.

11. **Why is `mvn -pl :greeting-cli -am package` useful?**  
    It selects CLI and CLI's upstream reactor dependencies (including core), instead of trying to build CLI in isolation.

12. **Within the same repository, does separating the parent require publishing the parent separately?**  
    No. If the local parent path exists, a reactor build can resolve the parent from the source tree; publication is needed when builds/consumers outside the source tree need the parent.

13. **When publishing a child artifact, why can the parent POM matter?**  
    The published child POM has `<parent>`; consumer Maven builds need to resolve the parent to build the effective model and transitive dependency management.

14. **Does `pluginManagement` guarantee a custom plugin goal runs?**  
    No. It manages configuration for used/bound plugins without creating all executions automatically.

15. **If you only want a plugin to run on the aggregator, what should you watch out for when root is also the parent?**  
    Check plugin goal semantics and inheritance; a `build/plugins` execution can propagate down to children unless restricted.

16. **Must the parent version equal the product version?**  
    No. A shared build parent can be versioned and released independently of the products using it.

17. **Does a project that is only aggregated (without inheriting root) receive root's project properties?**  
    Not automatically. Only inheritance or actually applied configuration brings properties into the effective POM.

18. **Which layout should be chosen first for a small team sharing releases and build policies?**  
    Combined parent + aggregator is usually simpler; split only when there is a clear reuse/governance or lifecycle need.

## 29. Official References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — defines inheritance, aggregation, `relativePath`, and the combined model.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — reactor collection, sorting, instantiated relationships, `-am`, `-amd`, `-N`, and `-rf` in Maven 3.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — `parent`, `modules`, inheritance, `dependencyManagement`, `pluginManagement`, `build` element, and packaging.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — actual dependencies, management, and scope.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycles with `pom` and `jar` packaging, `test`/`verify` phases.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html) — inspecting inheritance results and active profile effects.
- [Apache Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html) — inspecting model expressions like `project.version`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — project dependency graph and resolved versions.
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html) — profile activation and inherited effects.
- [Apache Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — Java 17 release in Maven builds.
- [Apache Maven Surefire Plugin — Using JUnit 5 Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html) — JUnit Jupiter test execution.

**Conclusion:** Parent and aggregator are **two POM roles**, not two types of Java code or two ways of writing the same relationship. Choose **one POM serving as both parent and aggregator** when modules belong to the same product, share policies, and need simplicity; **separate a shared parent from the aggregator** when you want to reuse build conventions, manage releases independently, or have multiple repositories with different module sets. In every model, children must point to the right `<parent>`, the aggregator must list the right `<modules>`, and modules actually using code from another module must declare `<dependency>`. Verify with `mvn clean verify`, `-pl/-am`, effective POM, and Java runtime rather than guessing from folder names.
