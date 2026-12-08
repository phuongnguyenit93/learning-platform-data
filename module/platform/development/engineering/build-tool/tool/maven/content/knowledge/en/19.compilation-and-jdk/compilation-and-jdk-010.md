# Compiling JPMS Projects with module-info.java Using Maven

**JPMS (Java Platform Module System)** is the module system introduced in Java 9. In a Java 17 project, you can declare module boundaries with `module-info.java` and use the Maven Compiler Plugin to compile against the **module path** rather than relying solely on the traditional classpath.

A common point of confusion: **Maven modules** and **JPMS modules** are not synonymous. A Maven module is a subproject with a `pom.xml`, typically listed in an aggregator's `<modules>`. A JPMS module is a unit recognized by the JVM/`javac` by the name in `module-info.java`, with `requires` edges and `exports`/`opens` rules. The two concepts can map one-to-one in simple projects, yet they are managed by two distinct systems.

Minimal example of a module descriptor:

```java
module dev.training.catalog.cli {
    requires dev.training.catalog.core;
}
```

This means module `dev.training.catalog.cli` **reads** module `dev.training.catalog.core`. For code in CLI to use a class in Core, that class must also belong to an **exported package** (and have a compatible access modifier):

```java
module dev.training.catalog.core {
    exports dev.training.catalog.api;
}
```

Maven also needs to know where to find the artifact containing Core, for instance via a dependency in CLI's POM:

```xml
<dependency>
    <groupId>dev.training.jpms</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.0.0</version>
</dependency>
```

**Three non-interchangeable declarations:** `<dependency>` lets Maven resolve the artifact; `requires` establishes a JPMS readability edge between modules; `exports` allows code outside the module to access public APIs in that package.

This lesson guides you through building **two Maven subprojects containing two JPMS named modules**, configuring Java 17 compilation, building the reactor, running with `java --module-path --module`, inspecting `module-info.class`, fixing module readability and package export errors, and understanding limitations when mixing older Java libraries.

## 1. Three model layers to distinguish

| Layer | Concept | Files / tools | What it governs |
| --- | --- | --- | --- |
| Maven project | Artifact `groupId:artifactId:version` | `pom.xml`, Maven Resolver | Build, dependencies, versions, plugins, repositories. |
| Maven reactor | Multi-module Maven project | Parent `<modules>`, `-pl`, `-am` | Subprojects and build order based on real relationships. |
| JPMS | Java named module | `module-info.java`, `javac`, JVM | Module name, readability, package accessibility, and service binding. |
| Java package | Class namespace | `package x.y;` | Groups classes; does not create a JPMS module itself. |
| Java classpath | Traditional class lookup | `-cp` / `--class-path` | Classes generally join the unnamed module when run on classpath. |
| Java module path | Named module resolution | `-p` / `--module-path` | Where `javac`/JVM locate explicit or automatic modules. |

Example:

```text
Maven groupId:     dev.training.jpms
Maven artifactId:  catalog-core
Maven version:     1.0.0
JPMS module name:  dev.training.catalog.core
Java API package:  dev.training.catalog.api
Java class:        dev.training.catalog.api.Greeting
```

These names were chosen for clarity, yet **a JPMS module name cannot be reliably inferred from a Maven `artifactId` by any universal rule**. For explicit modules, the official name appears in `module-info.java`; for automatic modules, the name may come from the manifest or be derived from the JAR filename.

### Why use `module-info.java`?

When code only uses the classpath, placing a JAR on the classpath exposes its `public` classes and packages to any other JAR. With JPMS, a **module descriptor** enforces an API boundary: a module reads only declared modules, and unexported packages never become external APIs even if they contain `public` classes.

JPMS does not replace Java access modifiers. If a class is package-private, exporting its package still does not make the class public. To use a class from another module, **module readability, package export, and Java visibility** must all be satisfied.

## 2. Where does `module-info.java` live?

In the standard Maven layout, place the file at:

```text
src/main/java/module-info.java
```

The file must sit **directly at the module's source root**, not inside a package directory like `dev/training/...`. It declares one Java module:

```java
module dev.training.catalog.core {
    exports dev.training.catalog.api;
}
```

This file has no `package` declaration, contains no `public class Main`, and does not replace normal Java classes. When compiled, `javac` produces `module-info.class`; Maven JAR Plugin packages that descriptor class into the module's JAR.

Corresponding layout:

```text
catalog-core/
├── pom.xml
└── src/main/java/
    ├── module-info.java
    └── dev/training/catalog/api/
        └── Greeting.java
```

If you accidentally place `module-info.java` in `src/test/java`, you affect **test compilation**, not turning the main artifact into a JPMS module. If you omit it from both main sources and generated bytecode, the JAR lacks an explicit module descriptor in the main artifact.

## 3. Key directives in `module-info.java`

A module descriptor may declare:

```java
module dev.training.example {
    requires java.logging;
    requires transitive dev.training.publicapi;
    requires static dev.training.compileonly;

    exports dev.training.example.api;
    exports dev.training.example.internal to dev.training.friend;

    opens dev.training.example.model to dev.training.framework;

    uses dev.training.example.spi.Formatter;
    provides dev.training.example.spi.Formatter
        with dev.training.example.impl.DefaultFormatter;
}
```

**This is a syntax illustration, not a standalone compilable file**: the hypothetical modules, packages, and classes must actually exist to compile. Roles of each directive:

| Directive | Meaning |
| --- | --- |
| `requires m;` | Current module reads module `m` (which must be observable/resolved per JPMS rules). |
| `requires transitive m;` | Modules reading the current module also read `m` via transitive readability. |
| `requires static m;` | Required at compile time, optional at runtime during module resolution; code calling it can still fail if absent. |
| `exports p;` | Allows other modules with readability to access `public` types in package `p`. |
| `exports p to a,b;` | Qualified export, granting access only to modules `a` and `b`. |
| `opens p;` | Opens package for deep reflection at runtime; **does not grant compile-time import access** like `exports`. |
| `opens p to framework;` | Opens package only to the named module, useful for reflection-based frameworks. |
| `uses ServiceType;` | Module consumes a service via JPMS `ServiceLoader`. |
| `provides ServiceType with Impl;` | Module provides a service implementation. |

Every module **implicitly** reads `java.base`, so simple Java examples do not need `requires java.base;`. When using other JDK modules such as `java.util.logging`, the module normally needs `requires java.logging;`.

### 3.1. Readability and accessibility are two distinct conditions

Suppose CLI has `requires dev.training.catalog.core;`. This creates a **readability edge** to Core. If `dev.training.catalog.internal` is not exported, CLI **cannot import** a `public` class from that internal package via normal JPMS rules.

Conversely, if Core declares `exports dev.training.catalog.api;` while CLI lacks `requires dev.training.catalog.core;`, CLI still cannot read Core. To use the API normally, **both sides must be configured**.

### 3.2. `opens` is not `exports`

`exports` grants compile-time and runtime access to public/protected types and members; `opens` enables deep reflective access at runtime. A JSON/ORM framework may need reflection on non-public constructors/fields and thus require `opens`, yet you should avoid declaring `open module` or `--add-opens` across the entire application merely to silence an undiagnosed error.

Prefer **opening the exact package to the exact framework module** and reading the framework's docs. `opens` also never turns a package into a compile-time API for another module to import.

### 3.3. `requires transitive` is not a "Maven transitive dependency"

Maven collects transitive dependencies across POMs. JPMS `requires transitive` defines **module readability** when downstream modules read the current module. An artifact can appear in the Maven dependency tree and still be unusable from a named module if readability is missing.

For example:
- Maven: `app -> facade -> API`, so `app` receives the `API` JAR transitively.
- JPMS: `app` has `requires facade;` and `facade` has `requires transitive api;`, letting `app` read `api`.
- If `facade` only uses `requires api;`, `app` does not automatically gain readability to `api` and may need `requires api;` directly.

## 4. How does Maven Compiler Plugin compile JPMS?

Since Java 9, `javac` supports:
- `--release` to select target Java API/bytecode semantics.
- `--module-path` or `-p` to locate modules.
- `--module` or related modular compilation options depending on context.
- `--class-path` or `-cp` for traditional compilation.

Maven Compiler Plugin 3.14.1 supports `useModulePath` (defaulting to `true` in supporting configurations) and uses the module path when **targeting Java 9+ and `module-info.java`/`module-info.class` is present**. For standard Java 17 labs, do not pass `--module-path` manually in `compilerArgs`: Maven resolves POM dependencies and passes them to the compiler via plugin logic.

Key configuration:

```xml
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
```

This is a POM snippet, not a standalone file. `maven.compiler.release` maps to `javac --release 17`. That differs from setting only `<source>17</source>` and `<target>17</target>`: `--release` also restricts the targeted JDK API set.

**The machine running Maven must have a JDK whose `javac` supports release 17**, such as JDK 17 or newer supporting `--release 17`. If Maven runs on a JRE or an overly old JDK, `pom.xml` cannot conjure a newer compiler. Run `mvn -version` and `javac -version` to compare; Maven Toolchains can pick a different build JDK when genuinely needed.

### 4.1. What happens if `useModulePath=false`?

In a Maven Compiler Plugin version supporting this parameter:

```xml
<configuration>
    <useModulePath>false</useModulePath>
</configuration>
```

forces the plugin to use the classpath instead. For projects with `module-info.java` and `requires` module names, this can trigger "module not found" or visibility errors because modular sources require a modular compilation environment. **Do not disable the module path as a blind workaround for a JPMS error without understanding the root cause.** In standard JPMS projects, keeping the default is far simpler.

### 4.2. Compile goal and lifecycle

With `jar` packaging, `compiler:compile` binds to `compile` and `compiler:testCompile` binds to `test-compile`. Therefore:

```bash
mvn compile
```

executes all lifecycle goals up to `compile`; it is not equivalent to invoking `mvn compiler:compile` directly.

In a multi-module Maven reactor, Maven orders subprojects by **actual declared artifact dependencies**, not merely `<module>` listing order. That is essential for the two-module lab below.

## 5. Java 17 lab: two Maven modules, two JPMS named modules

We will create:
1. `catalog-core`: a Maven subproject containing JPMS module `dev.training.catalog.core`, exporting `dev.training.catalog.api`.
2. `catalog-cli`: a Maven subproject containing JPMS module `dev.training.catalog.cli`, which `requires` Core and calls Core's API.

**Parallel diagram of the two relationship types:**

```text
Maven reactor:
  jpms-lab (packaging=pom)
  ├── catalog-core  (dev.training.jpms:catalog-core:1.0.0)
  └── catalog-cli   (dev.training.jpms:catalog-cli:1.0.0)
         |
         +---- Maven dependency ----> catalog-core

JPMS runtime:
  dev.training.catalog.cli
         |
         +---- requires -----------> dev.training.catalog.core
                                          |
                                          +---- exports dev.training.catalog.api
```

Both subprojects are aggregated by Maven, yet each has its own **POM** and its own **module descriptor**. The lab requires no external Java libraries, using only JDK 17 and standard Maven plugins.

### 5.1. Complete directory tree

```text
jpms-lab/
├── pom.xml
├── catalog-core/
│   ├── pom.xml
│   └── src/main/java/
│       ├── module-info.java
│       └── dev/training/catalog/api/
│           └── Greeting.java
└── catalog-cli/
    ├── pom.xml
    └── src/main/java/
        ├── module-info.java
        └── dev/training/catalog/cli/
            └── Main.java
```

Create the exact files shown in the sections below. In Java, source directories must match `package` declarations, while `module-info.java` sits outside any package.

On Linux/macOS, from your workspace directory:

```bash
mkdir -p jpms-lab/catalog-core/src/main/java/dev/training/catalog/api
mkdir -p jpms-lab/catalog-cli/src/main/java/dev/training/catalog/cli
cd jpms-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "jpms-lab/catalog-core/src/main/java/dev/training/catalog/api" | Out-Null
New-Item -ItemType Directory -Force -Path "jpms-lab/catalog-cli/src/main/java/dev/training/catalog/cli" | Out-Null
Set-Location jpms-lab
```

### 5.2. Parent aggregator POM: `jpms-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.jpms</groupId>
    <artifactId>jpms-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>catalog-core</module>
        <module>catalog-cli</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Explanation:
- `packaging=pom` is for a parent/aggregator and produces no application JAR at the root.
- `<modules>` lists the two Maven subprojects included in the reactor when built from the root.
- `maven.compiler.release=17` is inherited by child projects via `<parent>`.
- `pluginManagement` manages Compiler/JAR Plugin versions when used by child `jar` lifecycles. It **does not bind arbitrary new goals by itself**.
- The parent does not put `catalog-core` on CLI's classpath just by listing it in `<modules>`. CLI still requires a `<dependency>`.

### 5.3. Core POM: `catalog-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.jpms</groupId>
        <artifactId>jpms-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>catalog-core</artifactId>
    <packaging>jar</packaging>
</project>
```

The Maven coordinates are `dev.training.jpms:catalog-core:1.0.0`. `groupId` and `version` come from the parent; `artifactId` is `catalog-core`.

**File `catalog-core/src/main/java/module-info.java`:**

```java
module dev.training.catalog.core {
    exports dev.training.catalog.api;
}
```

Core declares JPMS module `dev.training.catalog.core` and exports its public API package `dev.training.catalog.api`.

**File `catalog-core/src/main/java/dev/training/catalog/api/Greeting.java`:**

```java
package dev.training.catalog.api;

public final class Greeting {

    private Greeting() {
    }

    public static String message(String who) {
        return "Hello, " + who + " from JPMS!";
    }
}
```

The class is `public` and sits in the exported package. `message()` returns a deterministic `String` based solely on its argument, with no dependency on timestamps, locale, or network.

### 5.4. CLI POM: `catalog-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.jpms</groupId>
        <artifactId>jpms-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>catalog-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.training.jpms</groupId>
            <artifactId>catalog-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

CLI's **Maven dependency** on Core is **direct** using the default `compile` scope. This informs the reactor to build Core before CLI and lets Compiler Plugin supply the Core artifact.

Using `${project.version}` works here because both child projects inherit **the same version `1.0.0`**. If modules version independently, do not apply this expression blindly.

**File `catalog-cli/src/main/java/module-info.java`:**

```java
module dev.training.catalog.cli {
    requires dev.training.catalog.core;
}
```

`requires` must specify the **JPMS module name `dev.training.catalog.core`**, never Maven's `artifactId=catalog-core` or coordinates `dev.training.jpms:catalog-core`.

**File `catalog-cli/src/main/java/dev/training/catalog/cli/Main.java`:**

```java
package dev.training.catalog.cli;

import dev.training.catalog.api.Greeting;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message("Maven"));
    }
}
```

CLI places its main class in its own package and calls Core's public API. CLI **does not need to export** `dev.training.catalog.cli` for the Java launcher to invoke its main class via `--module module/mainclass`.

## 6. Compiling the full reactor with Maven

From the `jpms-lab` directory:

```bash
mvn -version
mvn -B -ntp clean package
```

The machine needs JDK 17+ and a Maven version compatible with the pinned plugins. On the first run, Maven may download Compiler Plugin, JAR Plugin, and their dependencies; no third-party application libraries are needed for the lab.

Expected flow:
1. Maven reads the root POM and discovers `catalog-core` and `catalog-cli`.
2. From the POM dependency, the reactor sees CLI depends on Core.
3. Compiler Plugin compiles Core, emitting `module-info.class` and `Greeting.class`.
4. JAR Plugin packages Core into `catalog-core-1.0.0.jar`.
5. CLI compiles with the Core module on the module path; `javac` checks `requires` and `exports`.
6. JAR Plugin packages CLI into `catalog-cli-1.0.0.jar`.

Expected outputs:

```text
catalog-core/target/catalog-core-1.0.0.jar
catalog-cli/target/catalog-cli-1.0.0.jar
```

Actual Maven logs include phase headers, plugin goal headers, and `BUILD SUCCESS` on completion. **Do not treat this summary as exact verbatim stdout**; log order and timings depend on the environment.

### 6.1. Why does building from the root matter?

If you run:

```bash
mvn -f catalog-cli/pom.xml package
```

before `catalog-core:1.0.0` is installed/published in an accessible Maven repository, Maven reports **Could not resolve dependencies**. CLI's POM declares a dependency on Core, yet passing `-f` to a child POM skips the root reactor.

Running from root:

```bash
mvn -pl :catalog-cli -am clean package
```

selects CLI plus any required upstream reactor projects (Core) via `-pl` (*projects list*) and `-am` (*also make*). This builds a subset of a reactor while still supplying internal module dependencies.

`<modules>` represents aggregation; `<dependency>` represents artifact dependency. Without the CLI-to-Core dependency, the reactor cannot infer Java classpaths merely from both appearing in the root POM.

## 7. Running the application via the JPMS module path

After `mvn clean package` succeeds, from **`jpms-lab`**, invoke the Java launcher with both JARs.

**Linux/macOS:**

```bash
java --module-path "catalog-core/target/catalog-core-1.0.0.jar:catalog-cli/target/catalog-cli-1.0.0.jar" --module dev.training.catalog.cli/dev.training.catalog.cli.Main
```

**Windows PowerShell:**

```powershell
java --module-path "catalog-core\target\catalog-core-1.0.0.jar;catalog-cli\target\catalog-cli-1.0.0.jar" --module dev.training.catalog.cli/dev.training.catalog.cli.Main
```

**Exact stdout of the Java program:**

```text
Hello, Maven from JPMS!
```

Command components:
- `--module-path` or `-p` tells the JVM where to find module JARs.
- Linux/macOS separates path entries with `:`, Windows with `;`.
- `--module` or `-m` selects the **main module** and optionally `/fully.qualified.MainClass`.
- `dev.training.catalog.cli/dev.training.catalog.cli.Main` combines the module name before `/` and the main class after `/`.
- The VM resolves `dev.training.catalog.cli` and its `requires dev.training.catalog.core` dependency from the module path before execution.

In this lab, `--class-path` is unnecessary because both JARs carry explicit module descriptors. Do not run `java -jar catalog-cli/target/catalog-cli-1.0.0.jar` and conclude JPMS is broken: the default JAR lacks a `Main-Class` manifest attribute and does not bundle the Core JAR.

### 7.1. Why does the runtime need both JARs?

Maven compiled the project and built two artifacts, yet **Maven JAR Plugin does not merge dependencies into a fat JAR by default**. Deploying only the CLI JAR without Core on the module path leaves `requires dev.training.catalog.core` unsatisfied and prevents the modular app from starting.

Production distribution requires configuring a launcher, module path, runtime image/container, or `jlink` as appropriate. `mvn package` does not automatically create a self-contained JVM runtime image.

### 7.2. Why can't traditional classpath replace everything?

In an application carrying `module-info.class`, running on the classpath causes classes to load under unnamed-module classpath semantics rather than named-module semantics. If your goal is **verifying JPMS**, execute on the module path as shown.

The classpath can assist gradual migration, yet you should never claim an app has validated `requires`/`exports`/`opens` merely because `java -cp` ran.

## 8. Checking whether a JAR contains `module-info.class`

Use the JDK's `jar` tool.

From `jpms-lab`:

```bash
jar --list --file catalog-core/target/catalog-core-1.0.0.jar
jar --list --file catalog-cli/target/catalog-cli-1.0.0.jar
```

In each JAR's entry list, look for:

```text
module-info.class
```

In Core JAR you will also see `dev/training/catalog/api/Greeting.class`; in CLI JAR, `dev/training/catalog/cli/Main.class`. Ordering and manifest entries vary by plugin/JDK version.

### 8.1. Describing the packaged module

Run:

```bash
jar --describe-module --file catalog-core/target/catalog-core-1.0.0.jar
jar --describe-module --file catalog-cli/target/catalog-cli-1.0.0.jar
```

The output displays real module metadata:
- Core: name `dev.training.catalog.core` and `exports dev.training.catalog.api`.
- CLI: name `dev.training.catalog.cli` and `requires dev.training.catalog.core`.

Do not assume identical formatting or ordering of `jar --describe-module` across JDKs. If a JAR lacks `module-info.class`, `jar --describe-module` describes a **derived automatic module** rather than an explicit module; read that indicator carefully.

### 8.2. Inspecting modules with the Java launcher

**Linux/macOS:**

```bash
java --module-path "catalog-core/target/catalog-core-1.0.0.jar:catalog-cli/target/catalog-cli-1.0.0.jar" --describe-module dev.training.catalog.core
```

**Windows PowerShell:**

```powershell
java --module-path "catalog-core\target\catalog-core-1.0.0.jar;catalog-cli\target\catalog-cli-1.0.0.jar" --describe-module dev.training.catalog.core
```

This command confirms the module descriptor as seen by the JVM. If the module cannot be found, verify JAR paths, module names, packaging, and whether the descriptor exists in the JAR.

**Diagnostic tip:** `java --validate-modules` with the module path can catch certain module-path issues before startup. However, do not treat it as a complete test of framework compatibility or reflective access.

## 9. Controlled error experiment: missing `requires`

After the lab works cleanly, **experiment on a copy for learning**, without breaking sources you need to keep stable.

In `catalog-cli/src/main/java/module-info.java`, replace the contents with:

```java
module dev.training.catalog.cli {
}
```

Then run:

```bash
mvn -B -ntp clean compile
```

Because `Main.java` has:

```java
import dev.training.catalog.api.Greeting;
```

while CLI does not `requires dev.training.catalog.core`, `javac` reports an error like `"package ... is not visible"` or `"module ... does not read ..."`. **Exact wording depends on the compiler and JDK version**; the core issue is **missing readability**, not a missing Maven dependency.

Restore:

```java
module dev.training.catalog.cli {
    requires dev.training.catalog.core;
}
```

If you remove the Maven `<dependency>` from the POM while keeping `requires`, the error changes to `"module not found: dev.training.catalog.core"` because Maven no longer supplies the Core artifact to the compiler. These two errors reflect **two different configuration layers**.

## 10. Controlled error experiment: unexported package

In `catalog-core/src/main/java/module-info.java`, change it to:

```java
module dev.training.catalog.core {
}
```

while CLI keeps:

```java
module dev.training.catalog.cli {
    requires dev.training.catalog.core;
}
```

`Greeting` is `public`, yet `dev.training.catalog.api` **is not exported**. The build fails with a visibility error similar to `"package dev.training.catalog.api is not visible (module dev.training.catalog.core does not export it)"`.

Restore:

```java
module dev.training.catalog.core {
    exports dev.training.catalog.api;
}
```

**Takeaway:** a `public` class is not enough if its package is unexported; `requires` does not export another module's packages.

### 10.1. Should you use `--add-exports` as a quick fix?

`--add-exports module/package=target` adds a qualified export at compile or run time per `javac`/JVM rules. It is a **compatibility or migration tool**, not default advice for bypassing encapsulation.

In code your team owns, fix the source module's descriptor or design a proper public API. When a third-party library cannot be changed immediately, document the reason and narrow scope of the flag and revisit it upon upgrading.

## 11. Must `module-info.java` and `pom.xml` match line-for-line?

There is no rule that "every Maven dependency must map one-to-one to a `requires`." Understand each declaration's purpose:

| Situation | Maven POM | `module-info.java` |
| --- | --- | --- |
| CLI compiles against Core's public API | Declares `catalog-core` dependency. | `requires dev.training.catalog.core;`. |
| Using JDK `java.logging` | Usually no separate Maven dependency for JDK modules. | `requires java.logging;`. |
| Dependency used only in unit tests | `<scope>test</scope>`. | Test module / JPMS testing strategy decides how modules are read. |
| Runtime dependency whose API is not imported directly | Maven `runtime` scope or packaging mechanism. | Depends on JPMS/service model; may need service binding. |
| Library acting as an API facade | May rely on Maven transitive dependencies. | `requires transitive api.module;` if consumers must read the API module. |
| Intentional compile-only dependency | Maven scope aligned with packaging. | `requires static optional.module;` when matching JPMS semantics, not an automatic 1:1 mapping. |

### 11.1. Why can module names and Maven coordinates differ?

The JPMS module name is chosen by the publisher in `module-info.class`. Maven only manages artifact coordinates and downloads the JAR. An artifact can have:
- `groupId=org.example`
- `artifactId=service-api`
- `version=2.1.0`
yet declare JPMS module name `org.example.service`.

Never write `requires org.example.service.api;` merely by guessing from `artifactId`; inspect `jar --describe-module --file ...` or the library's official documentation.

### 11.2. Why doesn't `dependency:tree` replace JPMS inspection?

`mvn dependency:tree` shows the **Maven dependency graph** with versions and scopes. It does not directly reveal module names, `exports`, `opens`, or JVM `requires` edges. When troubleshooting JPMS issues, combine:
- `mvn dependency:tree` to verify resolved artifacts.
- `jar --describe-module` to inspect descriptors.
- `module-info.java` to inspect API boundaries.
- `java --module-path ... --module ...` to verify runtime behavior.

## 12. Integrating libraries without `module-info.java`

Many older JARs were published before Java 9. When placed on the module path, JPMS treats them as **automatic modules**. An automatic module is named using:
1. `Automatic-Module-Name` in the JAR manifest, if present; otherwise
2. A name derived from the JAR filename via Java rules, which can shift if artifact naming, versioning, or packaging changes.

Therefore, **never guess module names from Maven GAVs**. Run:

```bash
jar --describe-module --file path/to/legacy-library.jar
```

Substitute the real JAR path. If the output indicates `"automatic"`, the module lacks an explicit bytecode descriptor. Its name comes from the manifest or filename derivation, so prefer libraries whose maintainers publish a stable module name.

### 12.1. Limitations of automatic modules

Automatic modules ease migration but carry risks:
- Package exports and readability are much more permissive than explicit modules.
- Filename-derived names can break when the library ships an official modular release.
- Two JARs sharing a package or derived module name conflict on the module path.
- Legacy library dependencies may need special handling when mixing named modules and the classpath.

Notably, **a named module cannot use a normal `requires` to read the "unnamed module"** holding classpath classes. Putting a JAR on the classpath and writing `requires artifact.name;` will not work. During mixed migrations, design module-path/automatic-module placement and migration flags deliberately instead of treating classpath and module path as interchangeable.

### 12.2. Do not add `Automatic-Module-Name` if explicit `module-info` exists

Once a JAR contains a valid `module-info.class`, the explicit descriptor name is authoritative. Manifest `Automatic-Module-Name` primarily stabilizes naming for **non-modular JARs** placed on the module path.

## 13. Split packages and duplicate module names

A **split package** occurs when classes in the same package exist in multiple modules. Among JPMS named modules, this causes compile-time or module-resolution failures due to readability/visibility rules.

Dangerous example:

```text
module alpha.jar:
    dev.training.shared.Config

module beta.jar:
    dev.training.shared.Helper
```

Both define `dev.training.shared` in different JPMS modules. Errors report that a package is read from more than one module or that the module path contains a conflict. **Do not assume `mvn dependency:tree` catches split packages**, as this check operates on module/package layout rather than GAVs alone.

Remediation:
- Refactor packages into module-specific namespaces.
- Remove duplicate JARs or incompatible artifacts.
- Never merge JARs blindly hoping JPMS ignores the overlap.
- Avoid classloader hacks or `--patch-module` unless you fully understand the risks.
- Check the dependency tree for duplicates and inspect JAR contents/descriptors.

**Duplicate module names** are also problematic: two distinct JARs can declare the same JPMS module name. Different Maven coordinates do not guarantee unique module names.

## 14. `requires static` is not synonymous with Maven `provided` or `optional`

These three mechanisms express different things:
- `requires static other.module;`: JPMS dependency required at compile time, optional during runtime resolution.
- Maven `<scope>provided</scope>`: dependency present during compile/test, expected from the runtime environment.
- Maven `<optional>true</optional>`: Maven transitive dependency not automatically propagated to downstream consumers.

They can coexist in a system, yet there is **no automatic 1:1 mapping**. If code actually invokes a `requires static` module's classes at runtime when that module is absent, class loading or execution will still fail. Use `requires static` purposefully for optional integrations, never to "hide" a mandatory dependency.

## 15. `requires transitive`: designing a facade API

Suppose library module `dev.training.catalog.facade` exports an API whose signatures expose types from `dev.training.catalog.core`. If facade consumers must use Core's public types in that contract, the facade declares:

```java
module dev.training.catalog.facade {
    requires transitive dev.training.catalog.core;
    exports dev.training.catalog.facade.api;
}
```

This is an illustrative `module-info` snippet, not part of the basic two-module lab. A matching `facade` module and `dev.training.catalog.facade.api` package must exist to compile.

When a client writes `requires dev.training.catalog.facade;`, transitive readability lets the client read Core within JPMS. **Maven still needs the Core artifact on the module path** via direct or transitive Maven dependencies and project configuration.

Do not overuse `requires transitive` for internal implementation dependencies: it widens the module API surface visible to clients and increases coupling. Use it only when the public API contract genuinely requires it.

## 16. `opens` and frameworks using reflection

JSON, DI/ORM, and test frameworks often access non-public constructors or fields. Under JPMS, an `exports` directive alone does not allow **deep reflection**.

For example, suppose `dev.training.catalog.core` has package `dev.training.catalog.model` used by a hypothetical framework `dev.training.serialization`:

```java
module dev.training.catalog.core {
    exports dev.training.catalog.api;
    opens dev.training.catalog.model to dev.training.serialization;
}
```

This is a **hypothetical configuration example**: to add it to the lab, you would have to create the `model` package, provide a real framework module, and update dependencies. Do not copy it verbatim expecting the baseline lab sources to compile.

Runtime failures often throw `InaccessibleObjectException` when a framework calls `setAccessible` on an unopened member. Correct steps:
1. Identify the source module and target package from the stack trace.
2. Consult the framework's documentation.
3. If you own the source module, consider `opens p to framework.module;`.
4. If you cannot edit the source, consider a targeted `--add-opens source.module/package=target.module` with documented justification and scope.
5. Follow least privilege; never open entire modules merely to silence one error.

## 17. Testing JPMS projects with Maven

JPMS impacts **unit tests** because test code frequently accesses non-exported classes or uses reflection-based test frameworks.

Maven Surefire Plugin provides documentation on *Java Modularity (JPMS) in Tests* and manages the module path depending on plugin version and configuration, including patching test classes into the main module or running a separate test module. Never infer Surefire behavior solely from the presence of `module-info.java` in main sources.

In real projects:
- Pin a tested Maven Surefire Plugin version, e.g., `3.5.3` where approved by your organization.
- With JUnit 5, declare the proper test dependency version and check the test engine/provider's JPMS support.
- Decide whether tests form a **separate test module**, patch into the main module, or run on the classpath.
- Do not add `opens`/`--add-opens` unconditionally just to pass tests; open only the packages the framework genuinely needs.
- Run `mvn clean verify` in an environment with consistent JDK/Maven versions and inspect test reports.

**The lab in Sections 5–8 intentionally omits a test framework**, so it has no separate tests. Running `mvn clean package` there verifies compilation, packaging, and modular launch—not JUnit JPMS testing.

### 17.1. Distinguishing `testCompile` from runtime

You may encounter cases where:
- `mvn compile` succeeds because main modules and exports are valid.
- `mvn test-compile` fails because test sources cannot see an unexported package under test.
- `mvn test` fails when a framework reflects on an unopened package.
- `java --module ...` still runs fine for application modules.

These failures occur under **different classpaths/module paths and requirements**. Never use `mvn -DskipTests package` as a "fix" for JPMS issues. If tests must be bypassed temporarily, record why and re-enable verification before release.

## 18. Advanced configuration: `compilerArgs`, module path, and toolchains

In the lab, standard configuration needs only `maven.compiler.release=17` and a compatible plugin version. Maven Compiler Plugin manages the module path from source/module metadata.

Occasionally larger systems pass extra compiler arguments:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
        <compilerArgs>
            <arg>-Xlint:all</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

This is a **snippet inside `<build><plugins>`**, not a complete POM. `-Xlint:all` aids compiler warning diagnostics. There is no need to add `--module-path` manually when Maven already manages dependencies and module paths properly. Hardcoding local path strings in the POM hurts portability and diverges from Maven Resolver.

### 18.1. Compiler Plugin with Maven 3 and Maven 4

Maven Compiler Plugin 4.x introduces new project/dependency types for Maven 4. The 4.x documentation covers JPMS specifically, yet **you should not mix 4.x configuration into a 3.14.1 lab**. When upgrading Maven or Compiler Plugin, read the migration guide and test thoroughly rather than merely bumping the version number in the POM.

### 18.2. Compiling Java 17 requires a compatible compiler

Setting `<release>17</release>` does not install JDK 17. With Maven Toolchains Plugin, you can select an installed compiler JDK separate from Maven's runtime JVM depending on plugin/toolchain setup, which requires dedicated toolchains configuration. Without toolchains, verify via `mvn -version` that Maven runs on a sufficiently recent JDK.

An error like `"release version 17 not supported"` usually indicates the active compiler does not support `--release 17`. Fix the JDK or toolchain—**never delete `module-info.java` as a workaround**.

## 19. How to verify the module graph and Maven dependency graph

### Maven dependency tree

After a full build, from the root:

```bash
mvn -pl :catalog-cli dependency:tree
```

Illustrative dependency output:

```text
dev.training.jpms:catalog-cli:jar:1.0.0
\- dev.training.jpms:catalog-core:jar:1.0.0:compile
```

This is an **abbreviated excerpt**, not the full Maven log. If invoked when the local Maven repository lacks the Core artifact and resolution occurs outside the reactor, you may need `mvn install` from root or an invocation including upstream reactor context.

### JPMS module descriptor

```bash
jar --describe-module --file catalog-core/target/catalog-core-1.0.0.jar
jar --describe-module --file catalog-cli/target/catalog-cli-1.0.0.jar
```

This prints **module name, `requires`, and `exports`**, not Maven dependency versions. Combining both inspections gives full visibility into artifact resolution and module readability.

### Running in modular mode

```bash
java -p "catalog-core/target/catalog-core-1.0.0.jar:catalog-cli/target/catalog-cli-1.0.0.jar" -m dev.training.catalog.cli/dev.training.catalog.cli.Main
```

This follows Linux/macOS syntax using the short forms of `--module-path` and `--module` from Section 7. In Windows PowerShell, use `;` instead of `:` on the module path.

## 20. Typical JPMS errors and fixes

| Symptom | Common root cause | Resolution |
| --- | --- | --- |
| `module not found: dev.training.catalog.core` | Maven/Javac cannot find Core artifact on module path or module name is wrong. | Check POM dependency, `module-info`, reactor, local repo, and compiler config. |
| `package ... is not visible` | CLI lacks `requires` or package is not exported. | Check both consumer `requires` and provider `exports`. |
| `package ... is declared in module ... which does not export it` | Class is `public`, yet package is not an exported API. | Export the public package intentionally or use an exported public API. |
| `UnsupportedClassVersionError` | Runtime/Maven JVM is older than compiled bytecode. | Align Java/JDK versions and keep `release` matching requirements. |
| `release version 17 not supported` | Compiler JDK does not support Java 17. | Use JDK 17+ or an appropriate toolchain. |
| `module-info.class` missing from JAR | Source placed in wrong folder, compile skipped, or different packaging. | Check `src/main/java/module-info.java`, compiler, and JAR contents. |
| Runtime fails to resolve Core | Deployed only CLI JAR without Core JAR on module path. | Supply all required modules in the launcher/distribution. |
| Two modules export the same package | Split package / duplicate package across readable named modules. | Separate packages, remove duplicate JARs, or align dependencies. |
| `InaccessibleObjectException` | Framework uses deep reflection on an unopened package. | Add targeted `opens` or controlled migration flags. |
| Maven build succeeds, yet `java -jar` fails | Launcher lacks `Main-Class` manifest or dependencies. | Run `java -p ... -m ...`, or configure appropriate launcher/packaging. |
| Compiles in IDE, fails in Maven | Different JDK, module path, or annotation processing settings. | Re-import Maven POM, check JDK, `module-info`, and compiler flags. |
| Test compile or reflection fails | JPMS testing differs from main compilation. | Check Surefire JPMS mode/test descriptor and grant minimal access. |

### 20.1. Distinguishing three kinds of "not found"

**Maven artifact not found:** POM reports `Could not resolve dependencies` — the issue lies in Maven GAVs, repositories, or the reactor before the compiler even receives JARs.

**JPMS module not found:** compiler/JVM reports `module not found` — the artifact may exist, yet the module name or module path does not match.

**Package not accessible:** compiler reports `package is not visible` or runtime reflection throws an access exception — the JAR/module exists, yet readability/`exports`/`opens` denies access.

Each of these three has a distinct fix. Do not blindly dump every JAR onto the classpath without identifying which layer failed.

## 21. Workflow for migrating a legacy Maven app to JPMS

A traditional classpath project was built without `module-info.java`. To modularize:

1. **Inventory the dependency graph** with Maven and identify which JARs remain non-modular.
2. **Choose stable module names** under your organization's namespace; check for collisions with existing modules.
3. **Keep package names distinct** and eliminate split packages across modular projects.
4. **Add `module-info.java` in `src/main/java`** of each module being converted, declaring only necessary `requires`.
5. **Export only public API packages**, keeping internal implementation packages unexported.
6. **Handle framework reflection** with scoped `opens` directives where required.
7. **Pin compatible JDK and Maven Compiler Plugin versions**; prefer `--release` over `source`/`target` alone whenever possible.
8. **Inspect automatic module names** using `jar --describe-module` and manifest metadata rather than unstable derived names.
9. **Build the reactor and run in modular mode**, not solely inside an IDE or classpath mode.
10. **Reconfigure test runtimes** (Surefire/JPMS) where tests need special access.
11. **Package a valid distribution** with explicit launcher, module path, and runtime dependencies.
12. **Run integration tests in CI** on the target JDK and log temporary module-access flags with a plan to retire them.

Not every project needs to modularize every dependency immediately. JPMS pays off when you want strict encapsulation, modular runtimes, or clean API boundaries, though migration can hit friction with legacy libraries and reflection-heavy frameworks. Weigh benefits against maintenance cost rather than adding module descriptors merely to appear modern.

## 22. Review questions and answers

**Question 1.** Where should Core's `module-info.java` be placed in a Maven project?

**Answer:** `catalog-core/src/main/java/module-info.java`, directly at the source root. It compiles to `module-info.class`.

**Question 2.** Does Maven `<artifactId>catalog-core</artifactId>` mean the JPMS module name is `catalog-core`?

**Answer:** No. The example's module name is `dev.training.catalog.core`, declared in `module-info.java`.

**Question 3.** CLI has a Maven dependency on Core, yet lacks `requires dev.training.catalog.core;`. Will importing Core classes compile under JPMS?

**Answer:** No. Maven finding the artifact is not enough; JPMS also requires readability to the Core module.

**Question 4.** Core has `exports dev.training.catalog.api;` while CLI lacks the Maven dependency. Is adding `requires` alone sufficient?

**Answer:** No, if Maven does not place the Core artifact on the module path; the dependency artifact must be resolved properly.

**Question 5.** Why might a Java `public` class in `dev.training.catalog.internal` still be unusable from CLI?

**Answer:** That internal package is not exported in Core's module descriptor, so other modules cannot access it under standard JPMS rules.

**Question 6.** How does Maven choose the JDK target in this lab?

**Answer:** The parent POM sets `<maven.compiler.release>17</maven.compiler.release>` and manages Maven Compiler Plugin 3.14.1.

**Question 7.** Which command builds both Maven projects in dependency order from the root?

**Answer:** `mvn -B -ntp clean package` executed inside `jpms-lab`.

**Question 8.** Why run `java --module-path ... --module ...` instead of `java -jar`?

**Answer:** That launches the named module under JPMS and resolves `requires` from the module path. The default JAR neither sets `Main-Class` nor bundles dependencies.

**Question 9.** Which JDK command inspects a JAR's module metadata?

**Answer:** `jar --describe-module --file path/to/artifact.jar`.

**Question 10.** Does `requires transitive api.module;` replace Maven `<dependencies>`?

**Answer:** No. It governs JPMS readability, not resolving artifacts from Maven repositories.

**Question 11.** Does `opens` export a package for compile-time imports?

**Answer:** No. `opens` grants runtime deep reflection access; `exports` governs public API accessibility.

**Question 12.** Are `requires static` and Maven `optional` identical?

**Answer:** No. One belongs to JPMS module resolution and the other to Maven transitive dependency propagation, with no one-to-one mapping.

**Question 13.** Can two JARs with different `groupId`s cause problems if they declare the same JPMS module name?

**Answer:** Yes. Maven GAVs are independent of module names; the module path will reject duplicate module names.

**Question 14.** Does a successful `mvn package` guarantee Surefire tests using reflection will pass?

**Answer:** No. JPMS test module paths and framework reflective access must be configured and verified separately.

**Question 15.** Why is `-pl :catalog-cli -am` useful in a Maven reactor?

**Answer:** It selects CLI along with required upstream Maven projects so Core builds in the same invocation rather than requiring Core to be pre-installed.

## 23. Official references

- [Oracle Java SE 17 – Java Language Specification, Chapter 7 (Modules)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html): module declarations; `requires`, `exports`, `opens`, `uses`, and `provides`; readability.
- [Oracle Java SE 17 – java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `--module-path`, `--module`, `--describe-module`, and module runtime options.
- [Oracle Java SE 17 – javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release`, `--module-path`, compiler modules, and module source layout.
- [Oracle Java SE 17 – jar](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): `--describe-module` and `--list` for inspecting JAR contents/descriptors.
- [Apache Maven Compiler Plugin 3.14.1 – Usage](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.1/usage.html): compiler goals, lifecycle bindings, and plugin version.
- [Apache Maven Compiler Plugin – Java 9+ module-info](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/module-info.html): Java 9+ applications with `module-info` and Java 8 dual-compatibility cases.
- [Apache Maven Compiler Plugin 3.14.0 – compiler:testCompile](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.0/testCompile-mojo.html): `useModulePath` (defaults to true when `module-info` and Java 9+ are used).
- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): Maven goals/phases and packaging lifecycle bindings.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor, subprojects, and build ordering.
- [Apache Maven Surefire Plugin – Java Modularity (JPMS) in Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/jpms.html): test modules, test engines, and JPMS configurations.
- [OpenJDK – JEP 261: Module System](https://openjdk.org/jeps/261): JPMS goals and the module path model.
