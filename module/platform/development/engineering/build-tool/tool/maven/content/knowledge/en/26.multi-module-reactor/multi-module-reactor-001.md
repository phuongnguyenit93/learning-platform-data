# Aggregator POM, packaging=pom, and Module Declarations in Maven Reactor

## 1. Why Does a Multi-Module Project Need an Aggregator POM?

When a Java product is split into multiple parts—shared libraries, business logic, CLI, API services, or adapters—going into each directory and running `mvn package` manually makes it easy to get the order wrong, miss a dependency, or produce inconsistent versions.

An **Aggregator POM** is a Maven project used to **list the modules that will be included in the same build run**. When Maven is invoked from the aggregator project, the Maven **reactor** collects the modules, determines the appropriate order based on dependency relationships, and executes the goals/phases on the selected projects.

For example, a repository has:

```text
reactor-demo/
├── pom.xml                <- aggregator
├── shared-core/
│   └── pom.xml            <- library
└── cli-app/
    └── pom.xml            <- application using shared-core
```

In the root `pom.xml`:

```xml
<packaging>pom</packaging>
<modules>
    <module>shared-core</module>
    <module>cli-app</module>
</modules>
```

Then run from the `reactor-demo` directory:

```bash
mvn clean package
```

Maven can build **the root POM, shared-core, and then cli-app** in a single reactor. If `cli-app` declares an actual dependency on `shared-core`, the reactor will order the build so the library is ready before compiling the application.

**Three concepts to separate immediately:**
- **Aggregator**: organizes **which projects are built together**, using `<modules>`.
- **Parent POM**: provides **inherited configuration**, using `<parent>` in child POMs.
- **Reactor**: the Maven mechanism that collects projects, orders them, and executes the build.

The aggregator and parent are often **the same POM in real-world projects**, but they are **not the same concept** and are not automatically equivalent.

## 2. The Role of `<packaging>pom</packaging>`

A Maven POM is a project description: `groupId`, `artifactId`, `version`, packaging, build plugins, dependencies, and configuration. If **packaging is not declared**, Maven typically defaults to `jar`.

A typical aggregator must set:

```xml
<packaging>pom</packaging>
```

Meaning:
1. This is a **POM**-type project, typically acting as an **aggregator/parent**, not a Java source module that needs to produce a product JAR.
2. With `pom` packaging, a `mvn package` run **does not automatically create `root/target/root.jar`** from all modules.
3. If `mvn install` is invoked, Maven can install the **root's POM artifact** into the local repository while also processing the modules in the reactor.
4. `pom` packaging is still a **valid Maven project**, which can have its own properties, pluginManagement, dependencyManagement, reporting, or separately configured plugin executions.
5. It does not cause dependencies between modules to appear automatically. Module names only describe **reactor participation**, not compile/runtime relationships.

A common mistake:

```xml
<project>
    ...
    <modules>
        <module>shared-core</module>
    </modules>
</project>
```

This is an **incomplete configuration example**, not a POM to copy. Because `<packaging>pom</packaging>` is not set, Maven applies the default `jar`, causing aggregation to be rejected or triggering a packaging-related error when loading the project. Explicitly declare `pom` for an aggregator.

**Distinguish from `<packaging>jar</packaging>` in child modules**: a Java library/application module can still build a JAR normally even though the root POM uses `pom`. Each module has its **own packaging** and its **own `target` directory**.

## 3. Where Do `<modules>` and `<module>` Point?

`<modules>` is a list of **relative paths from the directory containing the aggregator POM** to the subprojects.

For example:

```xml
<modules>
    <module>shared-core</module>
    <module>cli-app</module>
</modules>
```

With the aggregator file at `reactor-demo/pom.xml`, Maven looks for:

```text
reactor-demo/shared-core/pom.xml
reactor-demo/cli-app/pom.xml
```

**The `<module>` value is not Maven GAV coordinates** and does not mean `groupId:artifactId`. According to the Maven documentation, a module path can point to a project directory or directly to a POM file. The clearest and easiest-to-maintain approach is **one folder per module** and using the folder path.

Examples of paths that can be valid depending on the layout:

```xml
<modules>
    <module>libraries/core</module>
    <module>apps/cli</module>
    <module>../shared-tools</module>
</modules>
```

This is an **illustrative configuration for a different layout**, not part of the complete POM in this lesson. If a module uses `../`, you must ensure the path actually exists, does not stray outside the intended projects, and aligns with repository policy.

### Must the Folder Name and artifactId Be Identical?

No. For example:

```text
reactor-demo/
└── common-utils/
    └── pom.xml
```

The POM `common-utils/pom.xml` can declare `<artifactId>shared-core</artifactId>`; the aggregator still uses `<module>common-utils</module>` because `common-utils` is the **folder path**.

Even so, when the folder name matches the artifactId, the structure is easier to locate and commands like `-pl :shared-core` are easier to use. This is a convention, **not a Maven syntax constraint**.

### Path Errors

- Wrong: `<module>com.example:shared-core:1.0.0</module>` if that is not an actual path name.
- Wrong: `<module>src/main/java</module>` because that is normally a source directory without a project POM.
- Wrong: listing a folder that does not contain a valid POM.
- Right: a path to a module project whose POM Maven can load.

If Maven reports **Child module ... does not exist**, check the exact location and case sensitivity of the path, the module POM, and the location of the aggregator POM being run.

## 4. Aggregation Is Not Inheritance: A Comparison Table

| Comparison Point | Aggregation | Inheritance |
| --- | --- | --- |
| Where is it declared? | Aggregator POM has `<modules>` | Child POM has `<parent>` |
| Which direction does the relation point? | Aggregator points to modules | Child points to parent |
| Primary purpose | Group projects into **one reactor build** | Share and inherit **POM model/configuration** |
| Does it automatically create dependencies between modules? | No | No |
| Does it make the child inherit `groupId`, `version`, properties? | No | Possible, per inheritance rules |
| Does running `mvn package` at root run children? | Yes, with default reactor and valid modules | No, if root is only a parent and declares no modules |
| Requires POM packaging for root? | Yes, under the Maven aggregator model | A typical parent also uses `pom` |
| Can it exist independently? | Yes | Yes |

**Example of an aggregator that is not a parent:** The root POM only lists the modules. The child POMs can declare their own GAV and inherit from another parent (or inherit no separate parent). Root orchestrates the build without forcing children to receive root's properties.

**Example of a parent that is not an aggregator:** A POM `engineering-parent` defines `maven.compiler.release`, plugin versions, and dependencyManagement; other projects declare `<parent>` pointing to it. The parent **does not declare `<modules>`**. Running Maven in the parent's folder does not mean child projects in other repositories are automatically built.

**Example of both:** The root POM both has `<modules>` and serves as `<parent>` in the modules' POMs. This is the easiest pattern to learn and will be used throughout this lesson.

## 5. Java 17 Practice Model: Two Modules and One Root POM

We build a Java 17 project that **can compile, test, and run**:

```text
reactor-demo/
├── pom.xml
├── shared-core/
│   ├── pom.xml
│   └── src/
│       ├── main/
│       │   └── java/com/example/reactor/core/GreetingFormatter.java
│       └── test/
│           └── java/com/example/reactor/core/GreetingFormatterTest.java
└── cli-app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/com/example/reactor/app/Main.java
```

**Design:**
- Root `reactor-demo`: aggregator **and** parent, `pom` packaging.
- `shared-core`: JAR module containing the public API `GreetingFormatter`, with JUnit 5 unit tests.
- `cli-app`: JAR module depending on `shared-core` in compile scope; contains class `Main` printing the result from the library.

**Verification goals:** `mvn clean verify` from root builds both; reactor orders `shared-core` before `cli-app`; the `java` command runs both output classes; no need to run `mvn install` per module beforehand.

### 5.1. reactor-demo/pom.xml — Complete Root POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.reactor</groupId>
    <artifactId>reactor-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shared-core</module>
        <module>cli-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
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
```

Explanation:
- `modelVersion=4.0.0`: standard Maven POM model.
- `groupId`, `artifactId`, `version`: coordinates **of the root project**.
- `packaging=pom`: does not ask root to generate an application JAR.
- `<modules>`: relative paths to child project folders.
- `<properties>`: **inherited by children** when children point to root via `<parent>`.
- `<pluginManagement>`: centralizes compiler/surefire/jar plugin versions, helping modules use the same configuration when plugins are applied. It does not by itself cause Maven to download and execute a plugin outside lifecycle bindings.
- Root **does not declare a `<dependency>` from cli-app to shared-core**: that dependency belongs in **`cli-app`'s POM**.

Note: plugin versions are pinned so the example is reproducible. Requires **Maven 3.6.3+ compatible with the plugins and JDK 17+**, with repository access or a prior Maven cache.

### 5.2. shared-core/pom.xml — Library Module POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>shared-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

This is a **complete POM** for the module. It does not need to repeat `groupId` and `version` at the project level because Maven can inherit them from `<parent>`.

**What is `<relativePath>../pom.xml</relativePath>` for?** It is the path **from `shared-core/pom.xml` to the parent POM**. Maven normally checks `../pom.xml` by default if omitted; here it is written explicitly so learners can see the difference from `<module>shared-core</module>` in the root.

- `<module>` in the **aggregator**: points **down** to the child project.
- `<parent><relativePath>` in the **child**: points **up** to the parent POM for inheritance/local parent resolution.

The two paths serve two different relationships.

The JUnit 5 dependency is used **only in test scope**. `junit.jupiter.version` is a property inherited from the parent. Maven Surefire is bound to the `test` phase by `jar` packaging; the parent's pluginManagement selects the appropriate version.

### 5.3. cli-app/pom.xml — Application Module POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.reactor</groupId>
        <artifactId>reactor-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>cli-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>shared-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

**This is the line that determines the build order:** `cli-app` **declares a direct dependency** on `shared-core` using its real GAV. The reactor sees this dependency when both projects are in the same reactor and orders `shared-core` before `cli-app`.

**Merely listing both modules in `<modules>` is not enough** for Java code in `cli-app` to import classes from `shared-core`. There must be a `<dependency>` in the consuming module, or another suitable classpath mechanism. `dependencyManagement` also only manages default versions/scopes when a dependency is declared—it **does not automatically add a dependency to the classpath**.

This POM **does not configure `Main-Class`**. It will produce a plain JAR; to run the program, we use `java -cp` with the compiled classes/JARs. The aggregator **does not automatically package everything into a fat executable JAR**.

### 5.4. shared-core/src/main/java/com/example/reactor/core/GreetingFormatter.java

```java
package com.example.reactor.core;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, friend!";
        }
        return "Hello, " + name.strip() + "!";
    }
}
```

The code uses `String.isBlank()` and `String.strip()`, available since Java 11+, running on Java 17. There is no I/O or external dependency for the production class.

- `greet(" Maven ")` -> `Hello, Maven!`.
- `greet(" ")` -> `Hello, friend!`.
- `greet(null)` -> `Hello, friend!`.

Because the class is in package `com.example.reactor.core`, the source path must be `shared-core/src/main/java/com/example/reactor/core/GreetingFormatter.java`, not placed mistakenly inside `cli-app`'s package.

### 5.5. shared-core/src/test/java/com/example/reactor/core/GreetingFormatterTest.java

```java
package com.example.reactor.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingFormatterTest {

    @Test
    void greetsTrimmedName() {
        assertEquals("Hello, Maven!", GreetingFormatter.greet(" Maven "));
    }

    @Test
    void greetsBlankNameWithFallback() {
        assertEquals("Hello, friend!", GreetingFormatter.greet("  "));
    }
}
```

This is a JUnit Jupiter test with **2 test methods**, with a class name ending in `Test` matching Maven Surefire's default discovery. The `junit-jupiter` dependency is in `shared-core`'s POM with `scope=test`.

In a `mvn test` or later phase run, if both assertions pass, this module's Surefire report should show **2 tests, 0 failures, 0 errors**.

The report path is typically:

```text
shared-core/target/surefire-reports/TEST-com.example.reactor.core.GreetingFormatterTest.xml
```

Having the aggregator include this module in the reactor **does not replace the JUnit engine or Surefire**. Maven needs source files, test dependencies, and the test plugin working like a normal Java module.

### 5.6. cli-app/src/main/java/com/example/reactor/app/Main.java

```java
package com.example.reactor.app;

import com.example.reactor.core.GreetingFormatter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingFormatter.greet(" Maven "));
        System.out.println("Module: cli-app");
    }
}
```

The `cli-app` code imports `GreetingFormatter` from **another module**. If the app POM does not declare a dependency on `shared-core`, the Maven Compiler Plugin may report `package com.example.reactor.core does not exist`. This proves that aggregation **does not replace dependency declaration**.

**Exact stdout** when the classpath is complete:

```text
Hello, Maven!
Module: cli-app
```

## 6. Running the Reactor Build from the Root Directory

Ensure the three `pom.xml` files, `.java` files, and directories match the layout. At `reactor-demo`:

```bash
mvn -version
mvn -B -ntp clean verify
```

With a compatible Maven 3 and JDK 17+, Maven:
1. Reads the root aggregator with `pom` packaging.
2. Collects `shared-core` and `cli-app` from `<modules>`.
3. Sees that the app depends on the library and orders the modules validly.
4. Executes the appropriate phases on root, library, and app.
5. Compiles `GreetingFormatter` and runs 2 unit tests in `shared-core`.
6. Compiles `Main` with the `shared-core` dependency from the reactor.
7. Creates each separate JAR in the `package` phase.

Main outputs:

```text
shared-core/target/shared-core-1.0.0.jar
cli-app/target/cli-app-1.0.0.jar
shared-core/target/surefire-reports/TEST-com.example.reactor.core.GreetingFormatterTest.xml
```

There may also be metadata, reports, and `classes`, `test-classes`, `generated-sources` directories. **Do not expect** `reactor-demo/target/reactor-demo.jar`: the root has `pom` packaging.

### 6.1. Example Reactor Build Order

The Maven log usually contains a section similar to:

```text
Reactor Build Order:
reactor-demo
shared-core
cli-app
```

This is an **abbreviated illustration**; actual Maven output may print project names/coordinates and other lines. Module ordering can be constrained by parent and dependencies; `<modules>` should not be treated as a job list forced to run in exact manual order.

In this example, the app depends on core; therefore core must be ready before the app compiles.

### 6.2. Inspecting Each Module's JAR

```bash
jar tf shared-core/target/shared-core-1.0.0.jar
jar tf cli-app/target/cli-app-1.0.0.jar
```

The core JAR contains `com/example/reactor/core/GreetingFormatter.class`; the app JAR contains `com/example/reactor/app/Main.class`. `GreetingFormatter.class` is **not** automatically included in the app JAR, because the plain JAR Plugin does not bundle dependency classes.

### 6.3. Running the Java Application Using the Classpath

**Linux/macOS** at root:

```bash
java -cp "cli-app/target/classes:shared-core/target/classes" com.example.reactor.app.Main
```

**Windows PowerShell or Command Prompt** at root:

```powershell
java -cp "cli-app/target/classes;shared-core/target/classes" com.example.reactor.app.Main
```

In both environments, when the build succeeds and the classpath is correct:

```text
Hello, Maven!
Module: cli-app
```

`:` and `;` are **OS-specific classpath entry separators**, not module syntax in the POM.

**Note:** Do not run `java -jar cli-app/target/cli-app-1.0.0.jar` and assume the Maven reactor merged the library into the app. The example POM does not define `Main-Class` and does not build a fat JAR. If you want an executable distribution, that is a separate topic covering Maven JAR Plugin, manifest `Class-Path`, Shade/Assembly, or a launcher.

### 6.4. Running Using the Two JAR Outputs

After packaging, you can also use the JAR classpath.

Linux/macOS:

```bash
java -cp "cli-app/target/cli-app-1.0.0.jar:shared-core/target/shared-core-1.0.0.jar" com.example.reactor.app.Main
```

Windows:

```powershell
java -cp "cli-app/target/cli-app-1.0.0.jar;shared-core/target/shared-core-1.0.0.jar" com.example.reactor.app.Main
```

The example has no external **production** dependencies outside the core library, so these two JARs are sufficient for the program. If core had third-party production dependencies, the classpath would also need those runtime JARs.

## 7. What Does the Maven Reactor Use to Order Modules?

The Maven reactor does not run modules purely in declaration order. According to the official guide, the reactor:
1. Collects the modules included in the build run.
2. Analyzes relationships between projects in the reactor.
3. Orders them according to prerequisite relationships.
4. Executes goals/phases on the selected projects.

Relationships that **actually take effect in reactor sorting** include:
- Project A has an **actual dependency** on project B, which is also in the reactor.
- A project uses a **build plugin** that is a module in the reactor.
- A project uses a **plugin dependency** that is a module in the reactor.
- A project uses a **build extension** that is a module in the reactor.
- A project has a **parent** that is also in the reactor.
- In the absence of the constraints above, the order in `<modules>` can serve as a tie-breaker.

**Common pitfall:** Declaring a version in `<dependencyManagement>` or `<pluginManagement>` **does not create a sorting relationship**; that is management configuration, not an instantiated dependency/plugin. There must be an actual dependency/plugin applied.

### 7.1. Trying to Reverse the Declaration Order

In the root POM, you can—**on a practice copy**—reverse it to:

```xml
<modules>
    <module>cli-app</module>
    <module>shared-core</module>
</modules>
```

The `cli-app -> shared-core` dependency still exists. The reactor will still sort core before app according to the dependency, even though app appears first in the XML. When there are no mandatory relationships, the `<modules>` order can affect the order of independent projects.

**Do not try to use `<modules>` as a workaround for an undeclared dependency**. If the app imports core, declare `<dependency>` in the app POM; that is the required compile relationship.

### 7.2. Does Merely Being in the Same Reactor Let Modules Use Each Other's Classes?

No. This is a major trap when learning Maven:

```text
Aggregator has module A and module B
          !=
B automatically sees all classes of A
```

Only when B declares an appropriate dependency on A can Maven place A onto B's classpath. The aggregator helps build multiple projects in the right order; it does not turn multiple modules into **one project with a shared classpath**.

### 7.3. Circular Dependencies

If `shared-core` depends on `cli-app`, while `cli-app` depends on `shared-core`, the reactor will report a **cyclic dependency** because no valid build order exists.

The fix is to design clear boundaries:
- Core holds shared interfaces/value objects and does not depend on the application.
- Application depends on core.
- If both modules need a shared data type, move it to a third module lower in the graph rather than creating a cycle.

A dependency cycle cannot be resolved merely by reordering `<module>` lines.

## 8. Selecting One Module or a Reactor Branch via CLI

In a large repository, you do not always want to build every module. Maven 3 provides key options:

| Option | Common Meaning |
| --- | --- |
| `-pl` / `--projects` | Select only specific projects in the reactor |
| `-am` / `--also-make` | Also build reactor projects that the selected projects **depend on** |
| `-amd` / `--also-make-dependents` | Also build reactor projects that **depend on** the selected projects |
| `-N` / `--non-recursive` | Process only the current project without collecting modules for a recursive build |
| `-rf` / `--resume-from` | Resume building from the specified project in a matching reactor |
| `-fae` / `--fail-at-end` | When a module fails, attempt to build unblocked modules and report failures at the end |
| `-ff` / `--fail-fast` | Stop early on a module failure (default behavior) |

### 8.1. Selecting the Application by artifactId

At root:

```bash
mvn -B -ntp -pl :cli-app -am package
```

- `-pl :cli-app`: selects the Maven project with artifactId `cli-app`.
- `-am`: also includes **required module dependencies in the reactor** in the same build.
- For the demo, `shared-core` is a dependency of the app; Maven can build the library and then the app in the same reactor.

Path form:

```bash
mvn -B -ntp -pl cli-app -am package
```

Here `cli-app` **has no colon**, so Maven interprets it as a relative directory path. The `:cli-app` form is based on artifactId, which is often useful if the folder name and artifactId differ.

**Note:** `-pl :cli-app` alone does not automatically build all dependencies not yet present as artifacts in the local repository. To ensure module dependencies are built from the current checkout, add `-am` or build the entire reactor from root.

### 8.2. Building Core and Dependents

```bash
mvn -B -ntp -pl :shared-core -amd test
```

Maven selects `shared-core` and the reactor projects that depend on it—in the demo, `cli-app`. This can be useful when modifying core APIs and wanting to test consumers in the same repository.

`-amd` is **not** a feature that runs reverse dependencies from every Maven project on the Internet; it is limited to the **reactor collected** during the build run.

### 8.3. Processing Only the Root Aggregator POM

```bash
mvn -B -ntp -N validate
```

`-N` prevents recursive multi-module builds; the command above only runs `validate` for the root project. It does not compile or test `shared-core` or `cli-app`.

Because root has `pom` packaging, running `-N package` also does not create a single JAR containing all modules.

### 8.4. Running Maven from Another Directory with -f

```bash
mvn -f reactor-demo/pom.xml clean package
```

This command illustrates the case where the **working directory is the folder containing `reactor-demo`**, rather than inside root. `-f` selects the aggregator POM; module paths are resolved relative to the **POM's location**, not by artifactId name.

### 8.5. After a Build Failure: -rf and Its Limitations

For example, if Maven fails on `cli-app`:

```bash
mvn -B -ntp -rf :cli-app package
```

`-rf` means resume the reactor from a project. It **does not fix** errors on its own and does not guarantee all prerequisite module artifacts are available if an earlier module was not fully packaged/installed. In a clean CI run, when dependencies are missing, you may need to re-run with an appropriate selection/`-am` or run the full reactor.

**Do not use `-fn` (fail-never) to mask CI failures.** If a module must be green, check the exit code, logs, and Reactor Summary; `-fn` can produce exit code 0 even when a module build fails.

## 9. `<parent>` and `<relativePath>`: Inheritance Works Independently

In the child POM:

```xml
<parent>
    <groupId>com.example.reactor</groupId>
    <artifactId>reactor-demo</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

`<parent>` selects the inherited Maven model, identified by the **parent POM's GAV**. `<relativePath>` points to a local POM file to help Maven find the parent in the checkout; it does not replace the requirement that coordinates match.

Cases:
- **Sibling structure under root**: `../pom.xml` is usually the appropriate default.
- **Parent at `../build-parent/pom.xml`**: must set `<relativePath>` accordingly if you want Maven to read the parent from the filesystem.
- **Parent only in repository**: can set `<relativePath/>` to skip checking the default local parent path.
- **POM at relativePath has mismatched GAV**: Maven may report a parent resolution error or proceed to search repositories depending on version rules; do not "fix" this by arbitrarily changing GAVs to match.

**Important:** `<parent>` does not require the parent project to list the child in `<modules>`. Model inheritance can work as soon as the parent POM is resolved, even if the root parent does not act as an aggregator.

### Inheriting groupId and version

In the two child POMs of the demo, project-level `<groupId>` and `<version>` are **omitted**. Maven can inherit them from the root parent:

```text
com.example.reactor:shared-core:1.0.0
com.example.reactor:cli-app:1.0.0
```

Note that inherited groupId/version in a child **does not mean** `cli-app` already has a dependency on `shared-core`. Dependencies must be declared separately.

### Viewing the Effective POM

At root:

```bash
mvn -pl :cli-app help:effective-pom -Doutput=effective-cli.xml
```

The Help Plugin can print the effective POM after inheritance and plugin management. However, the output syntax/path when running from root with `-pl` requires paying attention to the project basedir; check the generated file in the module or use:

```bash
mvn -f cli-app/pom.xml help:effective-pom -Doutput=effective-cli.xml
```

The second command runs at root with `-f` pointing to the child POM; depending on Maven/goal options, output is typically resolved relative to the module's basedir or the output parameter. Use it to verify **groupId, version, compiler release, and actual dependencies** rather than assuming every project automatically gets the same classpath.

## 10. dependencyManagement and pluginManagement in an Aggregator/Parent

The root POM often plays two roles: aggregator + parent. This is a logical place to consistently manage versions without forcing every module to use the same dependencies.

### 10.1. Managing Dependency Versions Does Not Automatically Add Dependencies

The root parent can declare:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.reactor</groupId>
            <artifactId>shared-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If the child inherits the parent, `cli-app/pom.xml` can declare the dependency on `shared-core` without repeating the version:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.reactor</groupId>
        <artifactId>shared-core</artifactId>
    </dependency>
</dependencies>
```

These two snippets are **illustrative variants** and do not need to be added to the complete POMs in Section 5. They create a dependency only when the **child declares `<dependency>`**.

Having only `dependencyManagement` in the parent does **not** make `cli-app` automatically use `shared-core`, and the reactor **does not** use a managed-only relationship to order modules.

### 10.2. Plugin Management Does Not Always Execute a Plugin

The example root declares:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
        </plugin>
    </plugins>
</pluginManagement>
```

The purpose is to manage plugin versions/configuration. **A plugin only listed in `<pluginManagement>` is not equivalent to binding a new execution to every module's lifecycle**. Goals already bound by default packaging, such as `compiler:compile` in `jar` packaging, still execute; pluginManagement can supply their version/configuration.

If you need a custom plugin such as a code generator or a goal running in `generate-sources`, the module or parent must have a valid applied execution. Do not assume the root aggregator will automatically run a plugin just because that plugin has a version in pluginManagement.

## 11. Multi-Level Aggregators and Complex Layouts

A large repository can use nested aggregators:

```text
platform/
├── pom.xml
├── libraries/
│   ├── pom.xml
│   ├── common/
│   │   └── pom.xml
│   └── validation/
│       └── pom.xml
└── apps/
    ├── pom.xml
    └── cli/
        └── pom.xml
```

Root `platform/pom.xml` can list:

```xml
<modules>
    <module>libraries</module>
    <module>apps</module>
</modules>
```

`libraries/pom.xml` can itself be an aggregator:

```xml
<packaging>pom</packaging>
<modules>
    <module>common</module>
    <module>validation</module>
</modules>
```

These POMs are **only illustrative fragments**; full GAV and `<project>` elements are required to actually run. The reactor will collect modules according to the appropriate structure.

**Distinguish three types of relationships in the layout above:**
- Folder hierarchy: `libraries/common`.
- Aggregation: `platform` declares `libraries`, `libraries` declares `common`.
- Inheritance: `common/pom.xml` can choose `platform` or a separate parent POM in `<parent>`.

The parent POM does not have to sit directly one level up or coincide with the immediate aggregator. When the structure differs from the default, design `<relativePath>` carefully.

### Adding a New Module Safely

Suppose adding `apps/reporting`:
1. Create a valid `apps/reporting/pom.xml` (usually `jar` packaging).
2. Add `<module>reporting</module>` to `apps/pom.xml` if `apps` is the immediate aggregator.
3. Declare `<parent>` if inheritance is desired, with the correct GAV/relativePath.
4. Add `<dependency>` entries to other modules if the source actually uses them.
5. Run `mvn validate` from the relevant aggregator to confirm paths and POM parsing.
6. Run `mvn clean verify` or an appropriate selection to verify reactor sorting and output.

**Do not add a module to a `<modules>` list while forgetting to create the child POM**, and do not add fake dependencies just to force build order.

## 12. What Happens When a Module Is Not in the Reactor?

A Maven dependency can be:
- Another module **collected in the current reactor**;
- An artifact already in the **local repository**;
- An artifact downloaded from a **remote repository**.

The reactor can only sort/build the projects it collects. If `cli-app` declares a dependency on `shared-core` but you run **only** inside the `cli-app` folder on a clean machine, Maven may not see `shared-core` in the reactor and will try to resolve the artifact from a repository.

The following command is the **safest way for the demo from root**:

```bash
mvn -B -ntp clean verify
```

Or select the app along with its prerequisites:

```bash
mvn -B -ntp -pl :cli-app -am clean package
```

If an IDE opens the root aggregator while your terminal is inside `cli-app`, running `mvn package` in the terminal is **not equivalent** to running the full reactor at root. Check your working directory or use `-f` explicitly.

### Why Is `mvn install` Not a Mandatory Prerequisite in the Reactor?

When two modules are in the same reactor and the dependency is declared, Maven can feed the dependency module's artifact into the consumer module's build **without requiring it to be installed into the local repository first**. `install` mainly serves to store artifacts so builds/projects **outside the current reactor** can resolve them.

Do not use `mvn install` as a catch-all fix for module dependency errors if the real cause is a wrong GAV in the POM, a missing `<dependency>`, or an uncollected module.

## 13. Verifying Configuration with Maven Commands

### 13.1. Quick Reactor and POM Verification

```bash
mvn -version
mvn -B -ntp validate
```

`validate` helps catch many POM/module path errors before Java compilation. Do not conclude "the source code compiles cleanly" just because `validate` succeeded.

### 13.2. Testing All Modules

```bash
mvn -B -ntp clean test
```

`shared-core` should run two test methods; `cli-app` has no test sources so Surefire may report no tests to run (this is not inherently an error in the demo).

### 13.3. Packaging All Modules

```bash
mvn -B -ntp clean package
```

Look for the two JARs in `shared-core/target` and `cli-app/target`. **Root `packaging=pom` does not automatically create a third combined JAR.**

### 13.4. Selecting Required Modules

```bash
mvn -B -ntp -pl :cli-app -am verify
```

With the demo, core is built alongside app because app depends on core. If you want to build only core:

```bash
mvn -B -ntp -pl :shared-core test
```

### 13.5. Inspecting the Effective Model

```bash
mvn -f shared-core/pom.xml help:effective-pom
mvn -f cli-app/pom.xml help:effective-pom
```

Look for inherited fields, plugin versions, and the `app -> core` dependency. This is a configuration check and **does not replace actual compilation/testing**.

### 13.6. Inspecting the Dependency Graph

```bash
mvn -B -ntp -pl :cli-app -am org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

The relevant part of the expected output looks like:

```text
com.example.reactor:cli-app:jar:1.0.0
\- com.example.reactor:shared-core:jar:1.0.0:compile
```

This is an **abbreviated diagram**, not the full Maven log. Test-scoped dependencies of core are not necessarily transitively present on the app's runtime classpath.

## 14. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Aggregator reports it must use `pom` packaging | Root has `<modules>` but default packaging is `jar` | Add `<packaging>pom</packaging>` |
| `Child module ... does not exist` | `<module>` has wrong relative path or missing POM | Check actual folder and `pom.xml` |
| Maven does not build the new module | Forgot to add `<module>` in the aggregator at the right level | Fix `<modules>` in the appropriate POM |
| Only `root/pom.xml` is processed | Running `-N` or `-pl` targeting only root | Run Maven from root without `-N`, check selection |
| Child does not inherit Java release | Missing `<parent>` or parent has wrong GAV/path | Check `<parent>` and effective POM |
| Parent POM resolution error | Wrong `<relativePath>`, GAV mismatch, parent not resolved | Check local parent POM/repository |
| Module folder name differs from artifactId | Confused `<module>` path with dependency GAV | Use folder path in modules, GAV in dependency |
| App imports core but compiler says package does not exist | Aggregation exists but `<dependency>` is missing | Add `app -> core` dependency |
| App missing core class at runtime | Plain app JAR does not embed dependencies | Add runtime classpath, thin distribution, or Shade if needed |
| Modules build in wrong order | Inter-module dependency not actually declared | Check dependency graph; do not force XML order |
| `dependencyManagement` does not change reactor order | Only manages version without instantiating a dependency | Declare an actual dependency |
| Root `mvn package` does not create a combined JAR | `pom` packaging only aggregates builds | Check each module's `target`; use a packaging plugin if a distribution is wanted |
| Running `mvn -pl :cli-app package` fails to resolve core on a clean machine | Selected app without its reactor dependencies | Use `-am` or build the full reactor |
| `mvn -f cli-app/pom.xml` cannot see sibling module | Child POM is not an aggregator for siblings | Run from root aggregator or `-f root/pom.xml` |
| Reactor reports cyclic dependency | Two modules depend on each other circularly | Split modules/move shared interfaces to a lower layer |
| `mvn test` on core finds 0 tests | Wrong test source/annotation/provider/naming | Check JUnit dependency, Surefire, and report |
| `invalid target release: 17` | Older JVM/Maven compiler | Check `mvn -version`, use JDK 17+ |
| `-pl shared-core` fails to select the right module | In a different folder or using wrong path | Run from root or use `-pl :shared-core` |
| Module uses old parent version | Child `<parent><version>` does not match | Synchronize GAV and check effective POM |
| Root parent puts plugin in management but it does not run | Plugin lacks an appropriate execution/binding | Declare plugin/execution where needed |
| Maven 4 project differs in conventions | Using Maven 3 guide/configuration | Read the corresponding Maven 4 documentation |

### 8-Step Debugging Process

1. Verify you are **standing at the right root aggregator** and check `mvn -version` for Maven/JDK versions.
2. Check root `<packaging>pom</packaging>` and all `<module>` relative paths.
3. Check that each module has a `pom.xml`, valid GAV, and desired packaging.
4. If inheritance is expected, check child `<parent>` and `<relativePath>`.
5. If a module consumes classes from another module, check the actual `<dependency>`.
6. Run `mvn -B -ntp validate` and inspect the Reactor Build Order.
7. Run `mvn -B -ntp clean verify` and read each module's test reports.
8. Inspect each module's separate JAR and run Java with a classpath containing the required modules.

## 15. Maven 3 and Maven 4: Version Notes

The examples in this lesson use **Maven 3 and POM model 4.0.0** with `<modules>` in the aggregator. Apache Maven has a **separate guide for Maven 4**, where subproject collection/root discovery models differ and the documentation also describes `<subprojects>` configuration.

Therefore:
- If using Maven 3, follow `<modules>` syntax and reactor options per the Maven 3 guide.
- If trying Maven 4, read the Maven 4 guide on subprojects/root discovery; do not assume every command or configuration field in Maven 3 docs produces identical behavior.
- Do not change configuration syntax merely after seeing a newer guide: confirm `mvn -version`, Maven model/plugin versions, and test on an actual project.

The term "module" in this lesson primarily refers to a **Maven subproject/module in the reactor**, not the **Java Platform Module System** with `module-info.java`. These are two different mechanisms; they can coexist, but should not be conflated.

## 16. Practice Exercises

**Exercise 1.** Root has `<modules>` but lacks `<packaging>pom</packaging>`. Why is this dangerous?

*Suggested answer:* Maven defaults to `jar`, which is unsuitable for an aggregator under this lesson's model; use `pom` packaging for the root aggregator.

**Exercise 2.** Root has `<module>common-utils</module>`, while the child POM has `<artifactId>shared-core</artifactId>`. Is this an error?

*Answer:* No. `<module>` is the directory/POM path; `artifactId` is a Maven coordinate.

**Exercise 3.** Root POM has both `<modules>` and `<properties>`, but the child does not declare `<parent>`. Is the child guaranteed to receive the root's properties?

*Answer:* No. Aggregation does not automatically create inheritance.

**Exercise 4.** Root is a parent but does not declare `<modules>`. Does running Maven at root automatically build children that use it as parent?

*Answer:* No. A parent relationship is different from aggregation.

**Exercise 5.** `cli-app` imports class `GreetingFormatter`, but is only listed under `<modules>` alongside `shared-core`. What is missing?

*Answer:* An actual GAV dependency from `cli-app` to `shared-core`.

**Exercise 6.** If you reverse the order so `cli-app` comes before `shared-core` in `<modules>`, does the reactor force the app to build first?

*Answer:* No. The actual inter-module dependency forces core to build before app.

**Exercise 7.** Why is `mvn -pl :cli-app -am package` useful on a clean checkout?

*Answer:* `-pl` selects the app, and `-am` builds the modules the app depends on in the reactor.

**Exercise 8.** How many projects does `mvn -N validate` process at root?

*Answer:* Only the current root project, without recursively building modules.

**Exercise 9.** Does `mvn clean package` at root create one combined JAR of all modules?

*Answer:* No; root packages as a POM, and JARs are created separately in modules. Creating a fat JAR/distribution requires additional configuration.

**Exercise 10.** Does a dependency listed only in the parent's `<dependencyManagement>` automatically get added to the app classpath or affect reactor sorting?

*Answer:* No, not unless it is instantiated via an actual `<dependency>`.

## 17. Aggregator POM Design Checklist

- [ ] Root aggregator has `<packaging>pom</packaging>`.
- [ ] Root `<modules>` accurately lists relative paths to **Maven projects**.
- [ ] Each child directory has a valid `pom.xml`.
- [ ] Do not confuse `<module>` path with `groupId:artifactId:version`.
- [ ] Distinguish aggregator relationship from parent inheritance.
- [ ] If children should inherit properties/config, declare `<parent>` with accurate GAV.
- [ ] `<relativePath>` from child to parent POM is correct (or parent is intentionally resolved from a repository).
- [ ] Each module has the right packaging (`jar`, `war`, `pom`, etc., matching its role).
- [ ] A module consuming another module's public API must declare an actual `<dependency>`.
- [ ] Do not use `<modules>` ordering to compensate for a missing dependency.
- [ ] Do not create dependency cycles between modules.
- [ ] Root `pom` is not expected to produce a combined executable JAR.
- [ ] When using `-pl`, consider `-am` to build prerequisites in the reactor.
- [ ] Verify builds from root, Reactor Build Order, and individual `target/` directories.
- [ ] Child POMs inherit the expected versions/properties, verified with effective POM.
- [ ] JDK/Maven/plugin versions match Java 17 release.
- [ ] Before CI, have both a full-reactor build command and selective build to catch missing configuration.
- [ ] If using Maven 4, cross-check the separate subprojects/root discovery documentation.

**Conclusion:** An Aggregator POM is the entry point for a **Maven multi-module reactor**, using `<packaging>pom</packaging>` and `<modules>` to collect Maven projects, yet it **does not automatically create dependencies or inherit configuration**. Inheritance happens via `<parent>`, and actual compile/runtime relationships require `<dependency>` in the consuming module. Once you clearly understand the three relationships—**aggregation, inheritance, and dependency**—you can build an entire repository with a single command, select modules with `-pl`, build prerequisites with `-am`, and accurately predict reactor order.

## Official Apache Maven Sources

- [Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven — Introduction to the POM: Inheritance vs Aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Maven — POM Reference: Aggregation / modules](https://maven.apache.org/pom.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven — Maven 4 Guide to Multiple Subprojects](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
