# Distinguishing POM Configuration Inheritance from Module Aggregation in Maven

## 1. Two Mechanisms Appearing Together in Many Projects Yet Solving Two Different Problems

In Maven, a multi-module Java project typically has a `pom.xml` in the root directory and smaller `pom.xml` files inside each module. Because both **inheritance** (*POM inheritance*) and **aggregation** (*project aggregation*) can appear in the same root file, learners often treat them as a single feature. In reality, they are independent in purpose and reference direction:

- **Configuration inheritance:** A child POM declares `<parent>` to receive information and build policies from a parent POM once Maven assembles the *effective POM*. The relationship direction is **child → parent**.
- **Module aggregation:** An aggregator POM declares `<modules>` so Maven knows which child projects to collect and build in a single **Reactor** run. The relationship direction is **aggregator → module directories**.

```text
INHERITANCE                            AGGREGATION

app/pom.xml                            root/pom.xml
   │                                      │
   └─ <parent> ────> parent/pom.xml        ├─ <module>core</module> ──> core/pom.xml
                                          └─ <module>app</module> ───> app/pom.xml

"Whose config is inherited?"           "Which projects are built together?"
```

A quick sanity check: `<parent>` is **not** a directive to "build this module from the root"; `<modules>` is **not** a directive to "push dependencies and plugin configuration down to all modules."

| Criterion | POM Inheritance | Module Aggregation |
| --- | --- | --- |
| Primary declaration | `<parent>` in the child POM | `<modules>` in the aggregator POM |
| Reference direction | Child points to parent | Aggregator lists modules |
| Goal | Share configuration, manage versions, and build policies | Collect projects to build together in proper order |
| Responsible Maven component | Model builder/effective POM | Maven Reactor |
| Automatically creates a dependency between two modules? | No | No |
| Automatically lets modules inherit `properties`/`pluginManagement`? | Yes, per POM inheritance rules | No, not merely from being listed in `modules` |
| Automatically makes a command at root build all modules? | No | Yes, when running a Reactor build from the aggregator POM |
| Can be used independently? | Yes | Yes |

**Most important point:** One project can act as **both a parent POM and an aggregator POM**, but it is not required to be both.

## 2. POM Inheritance Mechanism: Using `<parent>` to Share Configuration

### 2.1. How Does a Child POM Point to a Parent POM?

A child POM can declare:

```xml
<parent>
    <groupId>edu.demo</groupId>
    <artifactId>learning-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

This is a **POM snippet**, not a complete XML file. Maven uses the `groupId:artifactId:version` coordinates to identify the parent; `relativePath` is where to try finding the local parent POM file. The default value of `relativePath` is `../pom.xml`, though writing it explicitly helps readers understand the project layout.

The parent usually uses `<packaging>pom</packaging>`. The child POM may omit `groupId` and `version` if it wants to inherit those two values from the parent, whereas the **child's `artifactId` must be specified separately** so each project has its own identity.

Maven does not perform simple textual XML copying. It builds the effective model by combining the child POM, parent POM, Super POM, defaults, and active configuration. Some child properties can override parent configuration; plugin executions with matching IDs are merged per Maven rules. Therefore, run `help:effective-pom` to inspect the post-inheritance result rather than guessing by reading a few XML lines.

### 2.2. Configurations Typically Inherited

| Content in Parent | Meaningful Behavior in Child |
| --- | --- |
| `groupId`, `version` | Child can receive both values if not declared separately |
| `properties` | Child receives properties such as `maven.compiler.release` and can override where appropriate |
| `dependencyManagement` | Sets default versions, scopes, or management metadata for dependencies when the child actually declares usage |
| `dependencies` | Dependencies declared directly in the parent can be inherited as real dependencies of the child |
| `build/pluginManagement` | Manages default versions and configurations of plugins that the child uses |
| `build/plugins` | Plugin/execution declarations can be inherited according to rules and the `inherited` flag |
| `repositories`, relevant build settings | Can affect how the child resolves artifacts and executes builds |
| `name`, `artifactId` | Should not be treated as identifiers inherited verbatim by the child; the child must define its own identity |

Not everything in a parent POM does the same thing in every child POM. For example, declaring a plugin under `pluginManagement` **does not automatically create a new execution for a goal**. However, when a plugin is already invoked by a default lifecycle binding or declared in `plugins`, the managed configuration applies to that plugin.

### 2.3. Distinguishing `dependencyManagement` and `dependencies`

Suppose the parent has:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This block **manages versions**. It does not yet put JUnit onto the classpath of every module. A module wanting to use JUnit still declares:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Maven fills in version `5.10.2` from the inherited dependency management. If instead of `dependencyManagement`, the parent put JUnit in `<dependencies>`, children would **inherit a real dependency** even if they did not need it. That is why shared libraries are usually managed in `dependencyManagement`, letting each module decide whether to use them.

### 2.4. Distinguishing `pluginManagement` and `plugins`

The parent can manage the Maven Compiler Plugin as follows:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

In a `jar` module, the standard compile goal is already bound to the compiler plugin by the default lifecycle; `pluginManagement` sets the version when that plugin executes. Yet `pluginManagement` is not a command to "run an arbitrary goal" for every module. For optional plugins, the plugin must be declared/applied and, if intended to run automatically in a phase, have appropriate `executions` or bindings.

By contrast, a plugin declared in the parent's `<build><plugins>` can be inherited down to children, including configured executions, unless inheritance rules/flags state otherwise. Therefore, do not put experimental plugins into the parent's `plugins` expecting only one module to run them.

### 2.5. Where Is the Parent POM Located?

If a child POM declares `<parent>`, Maven must resolve the exact parent POM. With a layout of `root/pom.xml` and `root/app/pom.xml`, `../pom.xml` is usually appropriate. If the parent lives elsewhere, specify the right `relativePath` or ensure the parent POM artifact can be resolved via the Maven/repository environment.

When the parent lives in a repository and you do not want Maven to try the POM file at the default local path, you can use:

```xml
<relativePath/>
```

This **does not turn the parent into a module**. It only affects how the parent POM is located. If the parent GAV is wrong, the parent version is missing from allowed repositories, or `relativePath` points to a POM with mismatched coordinates, Maven fails during the model-building stage before compilation even begins.

## 3. Module Aggregation Mechanism: Using `<modules>` to Organize the Reactor

### 3.1. Which Projects Does an Aggregator POM List Paths To?

A root POM can write:

```xml
<packaging>pom</packaging>

<modules>
    <module>core</module>
    <module>app</module>
</modules>
```

This is a **configuration snippet** in the root POM. Each `<module>` is a **relative path to a module directory**, where Maven looks for a child POM. It is not a `groupId` or `artifactId`. For example, `<module>core</module>` points to `root/core/pom.xml`.

The Maven Reactor collects the aggregated projects, determines relationships among them, sorts them into a valid order, and builds the selected projects. Running at the root:

```bash
mvn clean verify
```

Maven typically builds the root POM together with the selected modules. The root has `packaging=pom`, so it does not produce an application JAR like a `jar` module. Each module retains its own lifecycle, dependencies, and plugins according to its effective POM.

**Declaring `modules` does not create a classpath between modules.** If `app` needs classes from `core`, `app` must declare a dependency on the `core` artifact. Being listed together in `modules` only ensures Maven knows about both when constructing the Reactor; by itself it does not let `app` import classes from `core`.

### 3.2. Reactor Ordering Does Not Rely Solely on Position in `modules`

Maven inspects actual relationships between projects: project dependencies on other modules, plugins or plugin dependencies supplied by other modules, build extensions, and parent relationships inside the Reactor; the declaration order in `modules` is merely a fallback tiebreaker when no higher-priority constraint exists.

Example:

```text
app ── dependency edu.demo:core:1.0.0 ──> core
```

Even if the root POM lists `app` before `core`, the Reactor must pick an order that builds `core` before `app` needs it as a dependency. **Merely placing `core` in `dependencyManagement` does not create a dependency edge for Reactor sorting**; `app` must actually declare `<dependency>`.

### 3.3. Important Reactor Options

| Command at Root | Meaning |
| --- | --- |
| `mvn verify` | Executes up to `verify` for the default selected projects in the Reactor |
| `mvn -pl :app verify` | Selects the project with `artifactId=app`; does not automatically add missing dependencies |
| `mvn -pl :app -am verify` | Selects `app` and projects required as dependencies in the Reactor |
| `mvn -pl :core -amd verify` | Selects `core` and projects in the Reactor that depend on it |
| `mvn -N validate` | Does not recurse into modules; processes only the current project |
| `mvn -f app/pom.xml verify` | Uses `app`'s POM directly; does not automatically establish the root Reactor |

`-pl` is `--projects`; `-am` is `--also-make`; `-amd` is `--also-make-dependents`; `-N` is `--non-recursive`. The example uses the `:app` notation to select by `artifactId`, not directory path. Across Maven versions and complex projects, module selection is also affected by parent relationships, plugins/extensions, and the actual Reactor structure; check the project list printed in the logs rather than guessing module counts.

An aggregated module can inherit from a parent **different** from the root POM. And a module can inherit from the root even if the root does not list it for building in the Reactor.

## 4. Runnable Java 17 Example: Root as Both Parent and Aggregator

We will create three POMs: a root POM to share configuration and aggregate; a library module `core`; and an application module `app` depending on `core`. The Java code runs on Java 17 or newer with a compatible Maven version and access to download dependencies/plugins from the appropriate repository.

### 4.1. Project Structure

```text
learning-parent/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/main/java/edu/demo/core/Greeter.java
└── app/
    ├── pom.xml
    ├── src/main/java/edu/demo/app/Application.java
    └── src/test/java/edu/demo/app/ApplicationTest.java
```

All source directories follow Maven conventions. Each Java class has a `package` matching its directory tree. The root is purely a `pom` project; `core` and `app` are `jar` projects (the default when packaging is omitted).

### 4.2. Root `pom.xml` — Serving Both Roles Simultaneously

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>learning-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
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
                    <version>3.2.5</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Pinpoint the two purposes in the same POM:

- `<modules>` + `packaging=pom`: the root is an **aggregator**, helping Maven Reactor discover `core` and `app`.
- `properties`, `dependencyManagement`, and `pluginManagement`: the root is a **configuration parent** that modules inherit **only when** their POMs declare the corresponding `<parent>`.

`maven.compiler.release=17` and the compiler plugin version target Java 17. `junit.version` manages the test dependency without automatically adding JUnit to every module. Maven Compiler/Surefire versions are specified explicitly to avoid relying on varying default plugin versions. They are picked up by standard lifecycle bindings of `jar` projects as appropriate.

### 4.3. Module `core/pom.xml` — Inheriting from Root

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>learning-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>core</artifactId>
</project>
```

`core` does not repeat `groupId` and `version` because it inherits them from the parent. It also receives Java 17 compilation settings. This file has no `<modules>`, nor does it need to list `app`.

File `core/src/main/java/edu/demo/core/Greeter.java`:

```java
package edu.demo.core;

public final class Greeter {
    private Greeter() {
    }

    public static String message(String name) {
        return "Hello, " + name;
    }
}
```

The `Greeter` class knows nothing about the Maven Reactor. It is simply production Java code compiled to `core/target/classes/edu/demo/core/Greeter.class` when building module `core`.

### 4.4. Module `app/pom.xml` — Both Inheriting and Declaring a Real Dependency on `core`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>learning-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>

    <dependencies>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Two points to note:

1. The dependency `edu.demo:core:1.0.0` **is declared in module `app`**. It is this real dependency relationship that causes Maven to supply `core`'s classes to `app` during compilation and determines Reactor order, not the fact that root listed both modules.
2. The `junit-jupiter` dependency omits `version` because version `5.10.2` comes from the parent's `dependencyManagement`. JUnit appears on the test classpath because `app` **declared the dependency**, not because it was managed in the parent.

The value `${project.version}` in the POM evaluates to the current version of module `app` after inheriting from the parent, i.e., `1.0.0` in this example. When modules use independent versions, specify `core`'s actual version; do not blindly use `${project.version}` if they do not share versions.

File `app/src/main/java/edu/demo/app/Application.java`:

```java
package edu.demo.app;

import edu.demo.core.Greeter;

public final class Application {
    private Application() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message("Maven"));
    }
}
```

File `app/src/test/java/edu/demo/app/ApplicationTest.java`:

```java
package edu.demo.app;

import edu.demo.core.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ApplicationTest {
    @Test
    void greetsMaven() {
        assertEquals("Hello, Maven", Greeter.message("Maven"));
    }
}
```

JUnit Jupiter is executed by Surefire using the version-managed plugin. The test checks a pure method return value so it has no network or execution-order dependencies; the name `ApplicationTest` matches Surefire's standard test discovery pattern.

### 4.5. Building and Proving Both Mechanisms Work Together

From `learning-parent/`, run:

```bash
mvn clean verify
```

Maven constructs the Reactor from the root and both modules, choosing the proper order. `core` is compiled and packaged before `app` needs it as a dependency; `app` compiles both main and test code, and Surefire runs **1 passing test** when the environment and code match the example.

Key outputs:

```text
core/target/classes/edu/demo/core/Greeter.class
core/target/core-1.0.0.jar
app/target/classes/edu/demo/app/Application.class
app/target/test-classes/edu/demo/app/ApplicationTest.class
app/target/surefire-reports/...
app/target/app-1.0.0.jar
```

To run the compiled classes directly after the build without creating an executable/fat JAR, include **both modules** on the classpath.

Linux/macOS:

```bash
java -cp "app/target/classes:core/target/classes" edu.demo.app.Application
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;core\target\classes" edu.demo.app.Application
```

Exact stdout of this Java command:

```text
Hello, Maven
```

In this example, `app-1.0.0.jar` is a plain JAR that does not bundle dependencies and does not configure a `Main-Class` manifest entry. Thus, do not assume `java -jar app/target/app-1.0.0.jar` will work. The goal here is understanding **compilation/test configuration inheritance** and **Reactor inter-module dependency resolution**, not producing a standalone executable JAR.

You can choose to build `app` and the modules `app` depends on:

```bash
mvn -pl :app -am verify
```

`-am` includes dependent projects like `core` in the build. If you run only `mvn -pl :app verify` without a suitable `core` artifact already in the local repository, dependency resolution may fail because `core` is excluded from the build set. If building `app`'s POM standalone without the Reactor, the `core` artifact must also already exist in the repository or be installed first.

## 5. Inheritance Only, Without Aggregation

A company may publish a parent POM containing Java version, plugin versions, dependency versions, and quality rules to an artifact repository. Many projects in completely separate directories or repositories can all declare:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.0.0</version>
    <relativePath/>
</parent>
```

This is a **hypothetical parent coordinates example**, not a real downloadable artifact. Since the parent POM has no `<modules>` pointing to those projects, inheriting it **does not** make `mvn verify` in the parent's repository build all inheriting projects.

A variation within the same repository: root `pom.xml` has `packaging=pom` and build rules, while `app/pom.xml` declares parent `../pom.xml`. If root **omits `<modules>`**, running `mvn verify` from the root will not automatically "discover" and build `app`; you must run from `app` or use `mvn -f app/pom.xml verify`. A parent relation does not replace registering modules in the Reactor.

Use the **parent-only** model when sharing build standards across multiple applications, including applications that do not need to be released or built together. A parent POM typically has an independent release lifecycle from consuming modules.

## 6. Aggregation Only, Without Inheritance

A root POM can simply collect projects that need to be built together:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>edu.demo</groupId>
    <artifactId>suite-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>service</module>
        <module>client</module>
    </modules>
</project>
```

This is a structurally complete aggregator POM; it **does not automatically let `service` and `client` inherit its `groupId`, `version`, or plugin versions**. Both modules must have valid POMs of their own; they may declare an external repository parent, a different parent in the directory tree, or no explicit parent beyond the Super POM.

Example minimal `service` POM that does not inherit `suite-reactor`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.services</groupId>
    <artifactId>service</artifactId>
    <version>4.2.0</version>
</project>
```

The root can still build `service` in the Reactor because `<module>service</module>` points to it. However, if the root adds `<properties><maven.compiler.release>17</maven.compiler.release></properties>`, `service` **does not automatically inherit** that property, because `service`'s POM does not declare the root as its parent.

This model fits when you want a single command orchestrating multiple independent projects with different release cycles or parent policies.

## 7. Parent, Aggregator, and Dependency Are Three Distinct Relationships

A diagram combining all three relationships for the section 4 example:

```text
                 learning-parent/pom.xml
                    /            \
             modules:core      modules:app
                 │                  │
           core/pom.xml        app/pom.xml
                 │                  │
                 └── parent ↑  ↑ parent ┘
                    (both inherit learning-parent)

           app -- dependency edu.demo:core:1.0.0 --> core
```

Each arrow has a different meaning:

- **Parent:** Which POM supplies shared policies and configuration?
- **Module:** Which projects are recognized by the root to run together in one Reactor?
- **Dependency:** Which artifact must appear on the compile/runtime/test classpath of another project?

You cannot replace `<dependency>` with `<module>` or `<parent>` to put the `Greeter` class on `app`'s classpath. And even when `app` depends on the `core` artifact, Maven does not require both to be in the same source repository; the dependency can be resolved from a local/remote artifact repository without a shared Reactor build. The Reactor simply builds them together **when the corresponding projects are present and selected**.

## 8. POM Inheritance Is Not BOM Import

Maven also supports importing a BOM-style POM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>dependency-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

These are hypothetical BOM coordinates. A BOM lets you **import a set of dependency management rules**, not replicate `<parent>`: it does not make the project inherit plugin configurations, properties, or parent metadata. A project can have only **one direct parent** in `<parent>`, yet it can import multiple dependency management lists from BOMs when properly configured.

A BOM is also not an aggregator and does not build modules defined elsewhere. Distinguishing all three helps structure large organizations without forcing every project onto a single parent POM.

## 9. Verifying Actual Configuration Instead of Guessing

### 9.1. Inspecting a Module's Effective POM

After creating the example layout, you can run from the root:

```bash
mvn -f app/pom.xml help:effective-pom
```

This tells Maven Help Plugin to print `app`'s effective POM. When inspecting it, look for the inherited `groupId` and `version`, `maven.compiler.release`, `dependencyManagement`, `pluginManagement`, as well as the actual `core` and JUnit dependencies inside `dependencies`. You can pass `-Doutput=...` on Help Plugin versions that support it to write a file for comparison; there is no need to edit source POMs just to inspect results.

If expected settings do not show up in the effective POM, check the parent GAV, `relativePath`, active profiles, overrides, and active plugin versions. Do not conclude the right parent was used simply because two files share similar names.

### 9.2. Seeing Which Projects the Maven Reactor Selected

Run at the root:

```bash
mvn validate
mvn -N validate
mvn -pl :app -am validate
```

With a root aggregator, the first command traverses projects in the Reactor; the second runs only on the root project; the third selects `app` and projects required to build alongside it in the Reactor. Check the `Reactor Build Order` and summary printed by Maven rather than guessing the order purely from positions in `<modules>`.

If a module depends on an artifact outside the Reactor, `-am` does not copy the external project into the Reactor. Maven must still resolve that artifact through standard repository mechanisms.

### 9.3. Troubleshooting When a Child Cannot Resolve Its Parent

Common symptoms include messages like `Non-resolvable parent POM` or picking up the wrong POM at `../pom.xml`. Check:

- Does `groupId:artifactId:version` inside `<parent>` match the actual parent?
- Does `relativePath` point to the right file with matching coordinates?
- When using `<relativePath/>`, is the parent artifact already available in an allowed repository?
- If the parent version is a snapshot or in an internal repository, are repository policies and credentials configured properly?
- Are you running from a location without a POM, or pointing `-f` at the wrong project?

Parent lookup errors occur during the project model building phase, unlike Java dependency compilation failures. Editing `<modules>` by mistake will not fix a wrong parent GAV.

## 10. Common Mistakes and Misconceptions

| Misconception or Symptom | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| "Root has `modules`, so children inherit all plugin versions." | Aggregation does not create a parent relationship | Add the appropriate `<parent>` in the child or manage settings in the real parent |
| "Child declares parent, so running `mvn verify` at parent builds the child." | Inheritance does not register children into the Reactor | Add `<modules>` or build each project individually |
| "Both modules are in the same Reactor, so `app` can import `core` classes." | Reactor does not replace classpath dependencies | Declare `<dependency>` on `core` inside `app` |
| "Putting a dependency in `dependencyManagement` makes every module use it." | Management only supplies rules when the dependency is declared | Any module needing the dependency must declare it in `dependencies` |
| "Putting a plugin under `pluginManagement` makes its goals always run." | It does not create executions for arbitrary goals | Declare the plugin/execution or rely on existing lifecycle bindings |
| "Maven builds in the exact order listed in `modules`, even if `app` depends on `core`." | Reactor prioritizes dependency relationships and real edges | Let Maven sort; verify the Reactor log |
| "`<module>core</module>` means `artifactId` must be `core`." | The module entry is a relative directory path | Read `core/pom.xml` to see the real identifier |
| "A parent with `packaging=pom` is automatically an aggregator." | A parent can share configuration without declaring any modules | Only use `<modules>` when building together in a Reactor |
| "`-pl :app` automatically pulls `core` into the build." | `-pl` only selects projects, unlike `-am` | Use `-am` when dependent projects in the Reactor must also build |
| "`mvn -N verify` builds modules as usual." | `-N` disables aggregator Reactor recursion | Omit `-N` when you want modules built |
| "Root and module share `groupId/version`, so they must have a parent relationship." | Matching coordinate components do not constitute inheritance | Check `<parent>` inside the child POM |

Another serious mistake is placing test dependencies into `<dependencies>` of the parent POM without realizing every module will inherit that dependency. It is better to manage versions in `dependencyManagement` and only declare real dependencies in the modules that need them.

## 11. Practical Design Rules

**Choose a parent when:** multiple projects need shared Java release, encoding, plugin/dependency versions, quality check rules, or build policies. Projects can live in different repositories and need not be built together.

**Choose an aggregator when:** projects live in a single source tree and must be built/verified together—especially when inter-module dependencies exist—so the Reactor sorts the build order and CI can run from one entry point.

**Choose both when:** a multi-module repository needs **both** shared configuration **and** unified builds. This is the common pattern: the root has `packaging=pom` and `modules`, while each module has `parent` pointing back to the root. However, Maven imposes no requirement that both roles reside in the same POM if the system uses a layered design.

To hand off a verifiable multi-module Maven structure:

1. Open each child POM to confirm **parent GAV** and `relativePath`.
2. Open the aggregator POM to confirm the **list of module paths**.
3. Verify that each internal dependency is **actually declared** in consuming projects.
4. Run `mvn -f app/pom.xml help:effective-pom` to inspect post-inheritance configuration.
5. Run `mvn clean verify` from the aggregator to verify the multi-module build and test reports.
6. Test `mvn -pl :app -am verify` to confirm internal relationships and project selection behavior.
7. Verify actual artifacts and test results, avoiding relying solely on exit code 0 if critical steps were skipped.

**One-sentence takeaway:** `<parent>` answers **"Where does the child get its configuration?"**, `<modules>` answers **"Which projects does the root build together?"**, and `<dependencies>` answers **"Which artifacts does a project need to compile/run?"**. These three relationships work together, but none can substitute for another.

### Official Documentation

- [Apache Maven — Introduction to the POM: Project Inheritance vs Project Aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Guide to Working with Multiple Modules and Reactor Sorting](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to the Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
