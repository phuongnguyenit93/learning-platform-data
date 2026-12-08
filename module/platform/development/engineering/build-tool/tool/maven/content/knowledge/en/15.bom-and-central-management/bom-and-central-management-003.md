# Why declaring management does not automatically add libraries to a project

> **Build Tool Maven · BOM and Central Management**  
> Core topic: **`dependencyManagement` and BOMs specify how to select versions/configurations when a dependency is used; `dependencies` is what declares the project's actual dependencies.**

## 1. Short answer

In Maven, **managing a dependency** and **using a dependency** are two separate actions:

- **`<dependencyManagement>`** is where you define **rules** for an artifact: normally its version, and potentially scope, type, or exclusions. It **does not decide on its own** that every module must download and use that artifact.
- **`<dependencies>`** is where a project declares **the libraries it actually depends on**. A dependency declared here is placed by Maven into the dependency graph; needed JARs can enter the compile, test, and runtime classpaths depending on scope.
- **BOM (Bill of Materials)** is a POM acting as a **catalog of managed versions/configurations**. Importing a BOM into `dependencyManagement` does not mean importing all JARs managed by the BOM into the application.
- **`<parent>`** enables inheriting configuration from a parent POM, including `dependencyManagement`. Inheriting a version management table **still does not automatically add JARs** to child modules.

For example, a BOM manages `jackson-databind` version `2.17.2`; a module wanting to use `ObjectMapper` must have a matching **dependency declaration**. If you only import the BOM, the Java compiler may report `package com.fasterxml.jackson.databind does not exist`, even though `mvn validate` read the BOM successfully.

A way to remember:

> **Management answers "if library X is needed, which version/configuration should be used?"; Dependencies answers "which libraries does this project actually need?"**

After this lesson, you will be able to explain, practice, and diagnose both steps in Java 17 projects, inherited POMs, and multi-module reactors.

## 2. Mental model: management table differs from dependency graph

Picture Maven having two sets of information:

```text
                     EFFECTIVE POM OF THE MODULE
                                |
                 +--------------+--------------+
                 |                             |
                 v                             v
         dependencyManagement              dependencies
            (RULE TABLE)                   (USAGE LIST)
                 |                             |
       Jackson databind -> 2.17.2             |  if declaration exists
       Jackson core     -> 2.17.2             +----> jackson-databind
       Jackson annotations -> 2.17.2                   |
                 |                                     +--> jackson-core
                 |                                     +--> jackson-annotations
                 |                             |
       DOES NOT CREATE EDGES              ADDS TO DEPENDENCY GRAPH
       IN DEPENDENCY GRAPH                AND CLASSPATH BY SCOPE
```

The left side acts like a **version-selection policy table**. The right side is the module's **actual usage demand**. When Maven sees a dependency declared in `<dependencies>` or entering the graph transitively (*transitive dependency*), it uses the appropriate management rules to compute the effective configuration.

This is an important design for multi-module projects. If a parent manages 100 libraries, yet module `api` only needs 2 libraries and module `web` needs 10, we do not want each module automatically receiving all 100 JARs. **Centralized management does not mean shared usage.**

### 2.1. Table distinguishing easily confused structures

| Structure | Where declared | Primary effect | Automatically adds JARs to module? |
| --- | --- | --- | --- |
| `dependencyManagement` | `project/dependencyManagement/dependencies` | Manages version/scope/metadata for dependencies encountered in the graph | **No** |
| `dependencies` | `project/dependencies` | Declares direct project dependencies; resolves transitive dependencies | **Yes**, according to scope and artifact type |
| BOM import | A `type=pom`, `scope=import` dependency **inside** `dependencyManagement` | Imports management entries from another POM | **No** |
| `parent` | `project/parent` | Inherits model, including management and inherited configurations | **Not via management alone**; see parent `dependencies` distinction in section 8 |
| `pluginManagement` | `project/build/pluginManagement` | Manages plugin versions/configuration | Does not run arbitrary plugins automatically |
| `build/plugins` | `project/build/plugins` | Declares plugins actually participating in build configuration | Can execute goals when bound/called |

The "Automatically adds JARs?" column refers to **the Java project's dependency classpath**, not the POM metadata itself or plugin dependencies. Maven still needs to **download or read the BOM POM file** to determine managed versions, but that step is completely different from downloading and adding every JAR listed in the BOM.

## 3. What does `dependencyManagement` do?

A POM can manage two libraries:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-core</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **XML fragment**, not yet a complete POM.

It means:

1. If the module's model needs `jackson-databind` and that dependency's version is governed by this entry, Maven has a rule to choose version `2.17.2`.
2. If the module **does not** declare `jackson-databind`, and no transitive dependency requires it, **management does not generate a dependency on its own**.
3. If another module wants to use `jackson-databind`, it can declare the dependency at module level and omit `version` when the applicable management is in effect.
4. For transitive dependencies, management of **the project being built** can affect the effective version/scope per Maven rules. That is managing a dependency already participating in the graph, **not adding an unrequested artifact on its own**.

This is helpful for multi-module projects: a parent or BOM can manage many versions without bloating every module.

### 3.1. When a module actually needs Jackson

Declare directly:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

Maven can pull version `2.17.2` from the management table above. **There is no need to repeat `<version>2.17.2</version>`** when that management applies.

If the module lacks corresponding management and declares a JAR without `version`, Maven 3 typically reports a model error like:

```text
'dependencies.dependency.version' for
com.fasterxml.jackson.core:jackson-databind:jar is missing.
```

This is an **illustrative error shape**; line breaks, prefixes, and log formatting vary by Maven version. Maven cannot reliably guess a version just because the user omitted the version field.

### 3.2. `dependencyManagement` is more than `<version>`

Beyond version, a management entry can specify `scope`, `type`, `classifier`, `exclusions`, and other Maven-supported fields. The effective configuration depends on the direct declaration and how Maven merges each field.

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>shared-api</artifactId>
            <version>1.3.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is **not** a command to add `shared-api` to all modules. Only a module actually using that API declares:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>shared-api</artifactId>
</dependency>
```

If scope is managed and the module specifies no other scope, Maven can apply `provided` from management. **A real artifact must still exist** in a repository, and the scope usage must be appropriate. The coordinate `org.example:shared-api:1.3.0` is only a structural illustration, not an assumption that Maven Central hosts this artifact.

## 4. What is a BOM and why does importing a BOM still add no JARs?

**BOM — Bill of Materials** is a POM publishing dependencyManagement entries for a set of libraries designed and tested together. For example, Jackson's BOM defines versions for Jackson Databind, Jackson Core, Jackson Annotations, and many other Jackson modules.

In **Maven 3.x**, the standard way to import a BOM is to declare it **inside** `dependencyManagement` with:

- `<type>pom</type>`
- `<scope>import</scope>`
- Correct coordinates: `groupId`, `artifactId`, `version`

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Maven downloads the **POM artifact** `com.fasterxml.jackson:jackson-bom:2.17.2`, reads the dependency management entries inside it, and merges them into the effective management table. It does not interpret "import" as "every artifact in the BOM becomes `<dependencies>`."

For Jackson BOM `2.17.2` itself, the coordinates used in this lesson are:

```text
BOM artifact:
  com.fasterxml.jackson:jackson-bom:pom:2.17.2

One artifact managed by the BOM:
  com.fasterxml.jackson.core:jackson-databind:jar:2.17.2

Some related artifacts:
  com.fasterxml.jackson.core:jackson-core:jar:2.17.2
  com.fasterxml.jackson.core:jackson-annotations:jar:2.17.2
```

Note: the Jackson JARs are only selected into the **resolved dependency graph** when the project has a direct or transitive dependency requiring them.

### 4.1. `import` scope is not like `compile` scope

`import` is a special scope, **only meaningful** on a `type=pom` dependency **inside `<dependencyManagement>`**. It replaces the import entry with the dependencyManagement content of the imported POM.

Do not do the following:

```xml
<!-- WRONG PURPOSE: not how to import a BOM into the management table -->
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson</groupId>
        <artifactId>jackson-bom</artifactId>
        <version>2.17.2</version>
        <type>pom</type>
        <scope>import</scope>
    </dependency>
</dependencies>
```

This is an **anti-example**, not a POM file to build. `scope=import` is in the wrong context if placed in regular `<dependencies>`. A BOM is also **not a JAR library** containing `ObjectMapper` for you to import classes from.

### 4.2. BOM managing versions does not mean all modules need the libraries

Suppose a BOM manages 30 artifacts. One module only processes JSON with `jackson-databind`; another also needs `jackson-dataformat-xml`; a third does not process JSON at all. Each module **declares only the dependencies it uses**. The BOM keeps their versions aligned without causing 30 unnecessary dependencies.

That is the value of a BOM: **reducing version duplication and providing a consistent compatibility policy**, not adding libraries across the board.

## 5. Complete Java 17 example: importing only the BOM will not compile yet

The lab consists of two states of **the same project**:

- **Phase A:** import Jackson BOM with **no direct Jackson dependency yet**. Maven reads the BOM successfully, yet Java code using `ObjectMapper` fails to compile due to missing JARs on the classpath.
- **Phase B:** add the direct `jackson-databind` dependency **without writing a version**. Maven obtains the version from the BOM, resolves the JAR and transitive dependencies; Java compiles and runs.

This is a clear verification: **the BOM manages versions; direct declarations bring libraries into the project**.

### 5.1. Project structure

```text
bom-management-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
```

Requires **JDK 17+**, **Maven 3.x**, and Internet/repository cache suitable for resolving BOM/plugins/JARs.

### 5.2. Initial POM: management only, Jackson usage not declared yet

Create `bom-management-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>bom-management-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.17.2</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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

**Reading this POM step-by-step:**

1. The project is a Java 17 JAR with coordinates `org.example:bom-management-demo:1.0.0`.
2. `dependencyManagement` imports a BOM published as a POM.
3. **There is no project-level `<dependencies>` block.** Therefore, the project has not requested `jackson-databind` as a direct dependency.
4. Maven Compiler Plugin has its version pinned; this does not supply JSON libraries for application code.
5. `target/` is the output directory created when Maven compiles successfully; there is no need to create it manually.

### 5.3. Java file: src/main/java/org/example/App.java

```java
package org.example;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        String json =
                mapper.writeValueAsString(Map.of("status", "BOM works"));

        System.out.println(json);
    }
}
```

The code is **valid Java 17**, with consistent package and file path. `Map.of` creates a map with **only one entry**, so it does not depend on iteration order of multi-entry maps when checking stdout. `ObjectMapper` belongs to **`jackson-databind`**.

### 5.4. Trying Phase A

Run from `bom-management-demo/`:

```bash
java -version
javac -version
mvn -version
mvn validate
mvn clean compile
```

**Expectation:**

- `mvn validate` can succeed if the BOM POM is resolved and the Maven model is valid. This is a **model-building/validation** step, not Java compilation.
- `mvn clean compile` **fails**, because the module has not declared the dependency containing class `ObjectMapper`.

The compiler message may look like:

```text
package com.fasterxml.jackson.databind does not exist
cannot find symbol: class ObjectMapper
```

This is an **illustrative error pattern**, not an exact log copy across every OS/JDK/compiler. The error does not mean the BOM failed to manage `jackson-databind`; it means **the JAR has not been placed on the compile classpath**.

**Important:** do not fix this by putting `jackson-bom` into regular `<dependencies>`. You must add the **JAR artifact actually needed**.

### 5.5. Checking the dependency tree when only importing the BOM

You can invoke:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
```

In Phase A, the project's graph **has no direct `jackson-databind` dependency**, so do not expect the tree to list all Jackson JARs just because the POM has a BOM import. Maven may download BOM metadata and some plugins to run the goal; **metadata resolution does not mean library JARs were added to the project's graph**.

Note that tree output may include project/POM details or plugin logs; do not expect a completely blank terminal. The question to answer is **whether `com.fasterxml.jackson.core:jackson-databind` is present in the resolved dependency graph yet**.

### 5.6. Phase B: declaring the actual dependency

**Keep the BOM import unchanged** and add this block at the `<project>` level, sibling to `<dependencyManagement>`:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

Notice `<version>` is **deliberately omitted**. Maven consults the management table supplied by Jackson BOM and uses version `2.17.2`.

Desired model:

```text
project
  |
  +-- dependencyManagement
  |     |
  |     +-- jackson-bom:pom:2.17.2 (import)
  |
  +-- dependencies
  |     |
  |     +-- jackson-databind:jar:(version taken from BOM)
  |
  +-- build / plugins
        |
        +-- maven-compiler-plugin
```

These are two **distinct** blocks. Each block appears once at the project level (barring valid inherited configs); do not paste `<dependencies>` **inside** `<dependencyManagement>` and expect Maven to treat it as a direct dependency.

### 5.7. Building and running the program

After adding the direct dependency:

```bash
mvn clean package
mvn -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.App
```

**Exact stdout of the Java program**:

```text
{"status":"BOM works"}
```

This is the stdout produced by `App.main`; Maven Exec Plugin may print its own logs depending on configuration. We use the Exec Plugin goal with fixed version `3.5.1` to run the program using the Maven-resolved dependency classpath. There is no need to add this plugin to the POM for the lesson.

**Why not run `java -cp target/classes org.example.App` directly?** Because `target/classes` only holds project classes, not Jackson JARs. Plain `java` needs the full external classpath; Exec Plugin builds the appropriate Maven classpath automatically. Similarly, `java -jar target/bom-management-demo-1.0.0.jar` does not automatically create an executable/fat JAR just because Jackson is a dependency. The lab configures neither a `Main-Class` manifest entry nor shading.

### 5.8. Verifying versions and graph after declaring

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
mvn help:effective-pom -Doutput=effective-pom.xml
```

Now the tree will show `jackson-databind` as a **direct dependency**. Jackson Databind also has transitive dependencies such as `jackson-core` and `jackson-annotations`; final versions can be influenced by the BOM, additional `dependencyManagement`, or dependency mediation in larger projects.

For this **single sample POM** importing only Jackson BOM `2.17.2`, the main Jackson Core/Annotations/Databind versions align with that BOM. In the effective POM, you may see many **managed dependencies** imported by the BOM, while the actual graph only includes artifacts required by direct and transitive dependencies.

Inspect **both**:

- `effective-pom` shows **management rules** and effective declarations.
- `dependency:tree` shows the **selected dependency graph**.

Beginners often open the effective POM, see dozens of items in `dependencyManagement`, and think Maven pulled all those JARs. That understanding is **incorrect**.

## 6. Why does BOM import work this way?

### 6.1. A BOM solves the version problem, not the usage requirement

If `module-a` uses Jackson Databind, `module-b` uses Jackson Dataformat XML, and `module-c` does not need Jackson, a shared BOM is still useful:

```text
parent / common BOM
      |
      +-- manages jackson-databind / jackson-core / ...
      |
      +-- module-a: dependencies -> jackson-databind
      |
      +-- module-b: dependencies -> jackson-dataformat-xml
      |
      +-- module-c: no Jackson dependencies
```

Each module takes only what it needs. Inheriting/importing a BOM lets every module share the same version policy without forcing all modules to download/bundle every artifact in the BOM. This separation makes the POM model reflect module architecture accurately and reduces unnecessary dependencies.

### 6.2. A BOM can hold more management entries than an application needs

A framework BOM can manage hundreds of artifacts. Importing it may lengthen the effective POM, yet **does not mean the classpath or JAR balloons proportionally**. To know what actually enters the classpath, inspect the dependency graph and packaging.

### 6.3. A BOM is not a "starter"

A framework may provide both:

- **BOM:** a version catalog, imported in `dependencyManagement`.
- **Starter** or aggregate dependency: an artifact declared **in `dependencies`** that pulls in multiple modules via transitive dependencies.

The two serve different purposes. A *starter* intentionally pulls additional libraries into a module; a BOM alone **does not** do that.

Do not conclude "importing BOM X automatically gives feature X." If a module needs an API/implementation, read the library's documentation to declare the right artifact.

## 7. Parent POM: `dependencyManagement` and `dependencies` have different effects

In multi-module projects, many people know a parent POM can share configuration with children, then mistakenly think **everything declared in the parent carries the same meaning**.

### 7.1. Parent manages versions — children still must choose dependencies

**Parent POM, fragment:**

```xml
<project>
    <!-- Coordinates, packaging=pom, modelVersion... -->
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson.core</groupId>
                <artifactId>jackson-databind</artifactId>
                <version>2.17.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This is **not a complete POM to copy and run**, because minimal model elements have been omitted with a comment. Meaning: the parent **manages** version `2.17.2`, without automatically adding the dependency to child modules.

**Child POM wanting to use Jackson, fragment:**

```xml
<parent>
    <groupId>org.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>json-module</artifactId>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

If the actual parent POM has matching coordinates and `<packaging>pom</packaging>`, the child inherits the management table without repeating the version. `relativePath` only helps Maven locate the parent POM in the workspace; it **does not** mean "add dependencies from the management table."

### 7.2. Different case: parent declares real `<dependencies>`

**Parent POM, fragment:**

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

Unlike `dependencyManagement`: dependencies in a parent POM are **typically inherited** by children under Maven inheritance rules, barring specific configurations and inheritance settings. In that case, a child can receive Jackson as a **real** dependency even without writing a Jackson block itself.

Therefore, the statement "the parent does not add libraries on its own" **is only true for entries inside `dependencyManagement`**, not when the parent has inherited direct **`dependencies`**. You must read the exact XML location rather than just spotting an artifact name in the parent.

### 7.3. Why put shared versions in dependencyManagement instead of parent dependencies?

If a parent adds a dependency inside `<dependencies>`, many child modules can receive it even when unnecessary. In large systems, this easily causes every module to drag along dependencies that cross boundaries.

Practical recommendations:

1. Parent/BOM **manages** shared versions.
2. Each module **declares** artifacts it actually uses.
3. Use shared dependencies in the parent **only when every module truly needs them** and inheritance consequences have been reviewed.
4. Do not mix the goal of "consistent management" with "forcing every library onto every module."

### 7.4. Inheritance is not aggregation

- `<parent>` in a child POM creates a model **inheritance relationship**.
- `<modules>` in an aggregator POM tells Maven **which modules to build** in the reactor.

An aggregator declaring modules **does not make them inherit dependencyManagement** if each module's POM lacks an appropriate parent relationship. Conversely, a child with a parent **is not necessarily built by a root aggregator** unless listed in its modules.

## 8. Version, scope, and precedence cases to understand clearly

### 8.1. Direct declaration with an explicit version

If a BOM manages `jackson-databind=2.17.2` yet a module writes:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.1</version>
    </dependency>
</dependencies>
```

The module is requesting a different version **explicitly**. Do not think a BOM always "hard-locks" every dependency and prevents a module from specifying its own version. Effective version selection depends on direct declarations, management, and mediation rules; here, the module intentionally diverged from the BOM-managed version, so compatibility must be evaluated.

**Recommendation:** if you want a BOM to control a set of compatible modules, omit versions in declarations across consuming modules and avoid arbitrary overrides.

### 8.2. DependencyManagement and transitive dependencies

Maven has *dependency mediation*—when multiple paths lead to an artifact, Maven usually uses **nearest definition**, with declaration order breaking ties at equal depth. However, **`dependencyManagement` in the current project** can govern the version of an artifact in the transitive graph and takes precedence under Maven rules; it does not just fill in omitted `<version>` tags on direct dependencies.

For example, a module uses library A, and A pulls in an older version of C. If the project manages C at a different version, management can select C at the managed version **when C participates in the graph**. Yet management **does not add C on its own** if nothing requests C directly or transitively.

An official note: management for **project dependencies** does not automatically control versions of **plugin dependencies** for build plugins. To manage plugins, use `pluginManagement`/plugin configuration and its dedicated mechanisms.

### 8.3. Scope in management

Suppose a parent manages an API as `provided`, and the child declares the artifact without specifying a scope. Maven can apply the scope from management. Scope matters for actual classpath/packaging:

| Scope | Common effect |
| --- | --- |
| `compile` | Present on project compile/test/runtime classpaths and can propagate through dependency graph |
| `provided` | Needed for compile/test; runtime relies on the environment providing it |
| `runtime` | Needed at runtime/test; not used to compile main source APIs |
| `test` | For test compile/test runtime |
| `import` | Only used with BOM/POM imports inside `dependencyManagement` |

Do not change scopes or write direct scopes merely to silence warnings without understanding classloaders and deployment environments.

### 8.4. Exclusions and optional dependencies

A BOM/management can supply exclusions in some cases, yet it is **not a substitute for declaring dependencies**. If a direct dependency pulls in an unwanted library, an exclusion can be placed on the corresponding declaration. That differs from a standalone management entry putting an artifact onto the classpath.

Similarly, a dependency marked `optional=true` upstream does not propagate automatically to every consumer. If the application truly needs an optional artifact, declare it directly.

## 9. When importing multiple BOMs: how are version conflicts resolved?

A project may import multiple BOMs to coordinate multiple library groups:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-a-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-b-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **illustrative fragment**; `org.example:platform-a-bom` and `platform-b-bom` are dummy names, not assuming artifacts exist in any repository.

If both BOMs manage artifact X at two versions, they create a **management conflict**. Maven documentation states that when two BOMs import the same entry and the importing project has not declared that entry directly in its own `dependencyManagement`, **the BOM declared earlier** may be chosen for the duplicate entry. Do not apply a rule like "higher version always wins" or guess that the later BOM always wins.

If you truly need a specific version, declare explicit management in the project:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Here the explicit entry and the BOM share the same version solely to illustrate **precedence structure**. If overriding to a different version, you must assess compatibility with the rest of Jackson BOM yourself. Do not treat overriding as the default solution whenever two BOMs contend.

**Important boundary:** a *management* conflict differs from a conflict in the *resolved dependency tree*. Inspect `help:effective-pom` for final management; inspect `dependency:tree` for which artifact versions actually entered the graph. Relying on only one output type can mislead.

## 10. Distinguishing BOM import from parent inheritance

A project can only have **one direct parent POM**, yet it can **import multiple BOMs**. This is why Maven introduced BOM imports: organizations want to combine version policies from multiple ecosystems without turning every BOM into a parent.

Example:

```xml
<parent>
    <groupId>org.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a fragment placed inside a child POM. The **parent** can supply properties, build settings, `pluginManagement`, repositories, etc., per Maven inheritance. **Jackson BOM** only contributes imported dependencyManagement entries, **without turning into a second parent**. They do not share the same role.

Do not use `<parent>` just to manage multiple library sets if the team needs to use an existing organizational parent. Importing a BOM is the more suitable mechanism when the goal is **coordinating dependency versions**.

### 10.1. Importing a BOM does not inherit all properties/plugins of the BOM

Inside a source BOM POM file, you may see sections such as `<properties>`, a parent POM, or build plugins. What gets imported via `import` scope is the **effective dependency management content**, not all sections of the BOM via inheritance. Therefore:

- Do not expect private properties of the BOM to automatically become shared properties in your POM.
- Do not expect plugins in the BOM to be automatically configured/executed in your project.
- Do not expect a BOM to create a runtime classpath on its own.
- You can consult BOM metadata to see managed versions, yet using a library still requires declaring the dependency.

## 11. PluginManagement is a useful analogy, but do not mix roles

Maven has a similar mechanism for build plugins:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a plugin version management fragment, similar to a **rule table**. It does not mean arbitrary plugin goals have been activated. However, **there is a difference to note**: Maven has **default plugin bindings** by packaging/lifecycle (such as the compiler goal for JARs). Therefore, do not take the analogy too mechanically as "a plugin in pluginManagement will never run"; a plugin may already be bound by default or declared elsewhere.

The shared lesson: **managing configuration** does not mean **declaring direct usage**. Meanwhile, detailed mechanisms for plugins and dependencies differ.

## 12. Practical verification using Maven Help Plugin and Dependency Plugin

After editing the POM and building the sample project, run:

```bash
mvn -version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn dependency:tree
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
mvn dependency:analyze
```

These commands answer different questions:

| Tool | Answers the question | Cannot prove |
| --- | --- | --- |
| `mvn help:effective-pom` | Which dependencyManagement entries and dependencies exist in the effective POM? | That all managed entries are on the runtime classpath |
| `mvn dependency:tree` | Which artifacts were resolved and via which edges? | That Java source actually uses APIs of all those artifacts |
| `mvn dependency:analyze` | Does bytecode reference directly declared or transitive dependencies? | Every usage via reflection, ServiceLoader, or runtime config |
| `mvn clean compile` | Do sources compile against the current compile classpath? | Sufficient providers when running in production |
| `mvn clean verify` | Do the lifecycle and quality gates through verify complete? | That artifacts are definitely safe or compatible with every runtime |

### 12.1. When Maven reports missing version

If a module declares:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

yet lacks BOM/parent management or the BOM does not manage the matching coordinates/type/classifier, Maven reports a missing version. Questions to check:

1. Is the BOM imported **in the right place** `dependencyManagement/dependencies`?
2. Are both `<type>pom</type>` and `<scope>import</scope>` present?
3. Are the BOM version/coordinates accurate and can the POM artifact be resolved?
4. Does the module dependency declare the right `groupId`, `artifactId`, and matching type/classifier?
5. Is a parent or profile producing different management than expected?
6. Are there signs of different Maven settings/remote repositories in CI?

### 12.2. When the POM validates yet Java fails to compile

If the error is `package ... does not exist`, inspect the **project dependency tree**. If the JAR artifact containing the class does not appear in the tree yet, check whether the module **declared actual `<dependencies>`**. Do not spend time just adjusting BOM versions when the cause is a missing declaration.

If the class is only in `test` scope while main sources use it, the issue may be **wrong scope**. If the class is in `runtime` scope yet needed to compile, that may also be the wrong scope. Maven does not automatically "promote" every managed dependency to `compile` just because code imports it.

### 12.3. When an artifact stays in the tree despite removing direct declaration

This is a different case: the dependency may come from a **transitive dependency** or **inherited parent `<dependencies>`**. Run `dependency:tree` to trace the path. Do not conclude the BOM added the JAR on its own when another dependency actually pulled it in.

For dependencies used directly by module sources, declare them directly rather than relying solely on transitive artifacts. `dependency:analyze` helps find `Used undeclared` cases detectable via bytecode.

## 13. Common mistakes and misconceptions

| Symptom / claim | Correct explanation | How to handle |
| --- | --- | --- |
| Imported BOM yet `ObjectMapper` fails to compile | BOM only manages, does not add JARs | Add direct `jackson-databind` to `<dependencies>` |
| `effective-pom` shows `jackson-databind` but tree does not | It may only be a managed entry | Distinguish `dependencyManagement` from `dependencies` |
| Omitted `<version>` on dependency yet Maven says missing | No matching management yet | Check BOM import, parent, and coordinates |
| BOM has type `pom` so it must download JARs too | POM metadata is not implementation JARs | Declare the actual artifact containing the API |
| Placed `<scope>import</scope>` in regular `<dependencies>` | Used import in the wrong context | Move BOM into `dependencyManagement` |
| Parent has Jackson in `dependencyManagement` so child gets Jackson | Only the version policy is inherited | Child adds dependency |
| Parent `<dependencies>` also does not give child the JAR | Incorrect under normal inheritance | Check parent direct deps and effective POM |
| Artifact appears in tree without direct declaration | Pulled transitively or inherited directly | Trace dependency edge with tree |
| BOM manages new version yet direct dep uses another version | Module specifies version directly or has override | Check direct version, management, and tree |
| Two BOMs contend on version, second BOM definitely wins | Import rules may favor earlier-declared BOM | Read effective POM and declare intentional override |
| Put version into `dependencyManagement` of another module | Management is not automatically shared across whole reactor | Inherit right parent or import BOM in relevant module |
| Importing BOM will enable plugin of the same name | BOM import is not POM inheritance | Declare/manage plugins separately |
| `mvn validate` PASS means dependency classes are on classpath | Validate does not compile code | Run compile and check tree |
| `dependency:tree` shows JAR means app uses it | Tree only shows resolved artifact graph | Use analyze and check runtime |
| Added dependency only in BOM yet app cannot use it | BOM authoring and module usage are separate | Declare dependency in consuming module |
| BOM has 200 entries means build pulls 200 JARs | Managed entries are not direct dependencies | Inspect dependency tree/packaging |
| `java -jar` fails missing Jackson class despite Maven package succeeding | Thin JAR lacks external runtime classpath | Use Maven Exec, libraries on classpath, or proper packaging |
| Maven fails to find BOM in offline build | BOM POM not in local repo yet | Prepare local cache or repo access |
| Changing BOM affects many modules | Shared version policy changed | Test reactor, verify compatibility per module |

**Do not fix a classpath error by always "adding both the BOM and every JAR".** That defeats the benefits of management and can introduce unneeded dependencies. Add the exact artifacts the module uses.

## 14. When should you use a BOM vs declaring versions directly?

**Use a BOM** when:

- A project has multiple modules sharing a library ecosystem.
- A framework releases a suite of artifacts tested at coordinated versions.
- The team wants to upgrade a set of dependencies by changing a single BOM version after running tests.
- The parent POM is already dedicated to shared build configuration and management from other ecosystems is needed without a second parent.

**Declare versions directly** when:

- A small module has very few dependencies and no suitable BOM exists.
- You are intentionally overriding an artifact for compatibility/security and have verified it.
- The library is not covered by any effective management catalog.

There is no requirement that every dependency must use a BOM; **clarity and reproducibility** are the criteria. A BOM does not replace reviewing CVEs, licenses, API compatibility, and dependency upgrades. Older versions in examples are for learning purposes only, not recommendations for latest secure production versions.

### 14.1. Notes when upgrading a BOM

When changing `jackson-bom` from one version to another:

1. Identify which modules actually use Jackson via direct/transitive dependencies.
2. Check managed versions expected to change.
3. Check explicit overrides in direct dependencies or local `dependencyManagement`.
4. Run `mvn clean verify` for supported modules.
5. Run integration/runtime tests with real serialization/deserialization formats.
6. Compare `dependency:tree` and check the team's security/compatibility policies.

Upgrading a BOM can change the versions of **libraries already in use**. It **does not automatically turn previously unused libraries into new dependencies**.

## 15. Multi-module project: example of separation of responsibilities

Suppose a reactor:

```text
platform/
├── pom.xml            # parent + aggregator; imports BOM
├── service-a/
│   └── pom.xml        # service-a uses Jackson
└── service-b/
    └── pom.xml        # service-b does not use Jackson
```

**Root POM** imports Jackson BOM in `dependencyManagement` and declares `<modules>`:

```xml
<packaging>pom</packaging>
<modules>
    <module>service-a</module>
    <module>service-b</module>
</modules>
```

This is a fragment; the root also needs `groupId`, `artifactId`, and `version` coordinates. Each child must declare `<parent>` pointing to the root with matching GAV/path to inherit management.

**service-a/POM**, fragment:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

**service-b/POM** does not need Jackson, so it declares no Jackson dependency. Even though both children inherit the BOM import from the parent, `service-b`'s graph **does not contain Jackson** merely because of that BOM.

If `service-b` later needs JSON, add the dependency in **service-b** rather than editing root `<dependencies>` to force every module to use it. This is a useful separation pattern between **shared rules** and **specific needs**.

### 15.1. Do not import a BOM from an unresolvable child module

Maven must read the BOM POM to build the effective POM very early. If a BOM is defined as an unbuilt module in a cyclic structure or the importer relies on a child module that cannot yet be resolved, dependency/model resolution cycles can occur. Maven documentation warns against importing a BOM that is a submodule the importer cannot resolve, and against parent/import cycles. For internal BOMs, design publishing/installation/checkout cleanly without creating cycles.

## 16. Self-check questions

**Q1:** Imported `jackson-bom` yet `ObjectMapper` cannot be found during compile. Is the BOM broken?  
**A:** Not necessarily. The BOM may be read properly, yet the project lacks a direct `jackson-databind` dependency. Check `<dependencies>` and the tree.

**Q2:** Why can `mvn validate` succeed while `mvn compile` fails in Phase A?  
**A:** Validate builds/checks the model configuration; compile needs Jackson classes on the compile classpath, which BOM import does not add on its own.

**Q3:** After importing the BOM, the child declares `jackson-databind` without `<version>`; where does Maven get the version?  
**A:** From the effective `dependencyManagement` of the BOM/parent; in the sample lesson, `2.17.2`.

**Q4:** Do all artifacts listed in `<dependencyManagement>` appear in `dependency:tree`?  
**A:** No. The tree reflects actual resolved dependencies, not all managed entries.

**Q5:** The parent POM has `jackson-databind` in `<dependencies>`; does the child inherit the JAR?  
**A:** Normally yes under Maven inheritance rules. This is the difference from `dependencyManagement`.

**Q6:** Does BOM import make the project inherit the compiler plugin and properties of the BOM like a second parent?  
**A:** No. Import scope brings in effective `dependencyManagement` entries, not the full POM model via inheritance.

**Q7:** A BOM manages 100 libraries. The project declares only 1 library. Are 100 JARs immediately on the classpath?  
**A:** No; only actual dependencies and suitably resolved transitives.

**Q8:** Two BOMs manage artifact A at different versions. Can you assume the highest version wins?  
**A:** No. Check import/order rules and explicit management; verify with `effective-pom` and `dependency:tree`.

**Q9:** Does changing a BOM version cause a module not using library X to have X added to its graph?  
**A:** Not from changing management alone. A direct/transitive dependency must require X.

**Q10:** Does `dependencyManagement` manage libraries transitively belonging to build plugins?  
**A:** Not through the same mechanism as project dependencies; plugin/plugin-dependency management has separate rules.

**Q11:** When a child directly uses classes from a transitive dependency, should it declare a direct dependency?  
**A:** Yes, it should. If upstream changes its dependency graph, the code still has an explicit contract and is less prone to sudden breakage.

**Q12:** In the lab, why is running the program via Maven Exec Plugin more convenient than `java -cp target/classes`?  
**A:** Exec Plugin uses the Maven classpath containing Jackson dependencies; plain `target/classes` does not contain external JARs.

## 17. Lesson mastery checklist

- [ ] Distinguish **version management** from **usage declaration**.
- [ ] Know that BOM import in Maven 3 is `type=pom`, `scope=import` placed **inside dependencyManagement**.
- [ ] Do not confuse BOM POM metadata with JARs containing runnable classes.
- [ ] Create a Java 17 POM with Jackson BOM 2.17.2 and understand why `ObjectMapper` fails to compile without a direct dependency.
- [ ] Add `jackson-databind` under `<dependencies>` without writing a version.
- [ ] `mvn clean package` succeeds and running `App.main` outputs `{"status":"BOM works"}`.
- [ ] Understand that `jackson-core` and `jackson-annotations` can enter the graph transitively from `jackson-databind`.
- [ ] Use both `help:effective-pom` and `dependency:tree` to distinguish managed entries from resolved dependencies.
- [ ] Know that parent `dependencyManagement` **does not automatically add JARs**, whereas parent `<dependencies>` can be inherited as real dependencies.
- [ ] Do not confuse `dependencyManagement` with `pluginManagement` or `build/plugins`.
- [ ] Understand that management can affect **transitive versions** already present in the graph without adding artifacts on its own.
- [ ] Know how to handle BOM conflicts and direct version overrides by verifying effective POM/tree.
- [ ] In multi-module projects, only modules actually needing a library declare the corresponding dependency.
- [ ] When upgrading a BOM, run compile, unit/integration tests, and compatibility/security checks rather than just changing the version number.

## 18. References

1. [Apache Maven — Introduction to the Dependency Mechanism: Dependency Management, Importing Dependencies, BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
2. [Apache Maven — POM Reference: Dependencies and Dependency Management](https://maven.apache.org/pom.html)
3. [Apache Maven — Introduction to the POM: Inheritance and Aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
4. [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
5. [Apache Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html)
6. [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
7. [Maven Central — Jackson BOM 2.17.2](https://central.sonatype.com/artifact/com.fasterxml.jackson/jackson-bom/2.17.2/pom)
8. [Maven Central — Jackson Databind 2.17.2](https://central.sonatype.com/artifact/com.fasterxml.jackson.core/jackson-databind/2.17.2)
9. [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)

**Takeaway message:** *`dependencyManagement`/BOM defines the versions ready to be selected; `<dependencies>` defines the libraries a module actually uses. Having a management rule does not mean having the library on the classpath.*
