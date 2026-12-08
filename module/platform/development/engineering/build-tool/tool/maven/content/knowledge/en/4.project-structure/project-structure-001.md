# `pom.xml` and the Root Directory of a Maven Project

A Maven project typically begins with a `pom.xml` file. This file tells Maven **which project is being built, what libraries and plugins the project uses, and how it should be packaged**. The directory containing `pom.xml` is the **Maven project root directory** (project base directory, commonly referred to as `project.basedir`). From this base point, Maven determines default paths such as `src/main/java`, `src/test/java`, and `target`.

Two important points to grasp from the outset:

1. **`pom.xml` describes the project and how Maven builds it.** It is an XML configuration model, not a line-by-line command script.
2. **The project root directory is the reference point for resolving paths.** Opening a terminal in another directory does not automatically relocate the project's `src` directories, provided you still instruct Maven to build the right POM using `-f`.

In a multi-module repository, each Maven module can have its own `pom.xml` and `project.basedir`. The Git root directory does not always coincide with the Maven project root directory.

## 1. What is a POM and where does Maven find it?

**POM** stands for *Project Object Model*. In Maven 3, a typical POM file is named `pom.xml` and uses `modelVersion` `4.0.0`. When running a command such as:

```bash
mvn package
```

Maven by default looks for the POM in the current working directory, reads the project information, and executes the plugins corresponding to the phases of the build lifecycle.

Example:

```text
workspace/
└── hello-maven/                 <- Maven project root directory
    ├── pom.xml                  <- POM of hello-maven
    ├── src/
    │   └── main/
    │       └── java/
    └── target/                  <- appears after building
```

If the terminal is in `workspace/hello-maven`, the command `mvn package` operates on `hello-maven/pom.xml`. If the terminal is in `workspace` and there is no `workspace/pom.xml`, this command typically reports an error indicating a missing POM/project. You can explicitly specify the POM:

```bash
mvn -f hello-maven/pom.xml package
```

The `-f` (or `--file`) option lets you use a different POM file, or a directory containing `pom.xml`. The path `hello-maven/pom.xml` in the example is resolved relative to where the command is run; once the POM is selected, standard project paths are resolved relative to the directory containing that POM.

**Distinguishing three types of "root":**

- **Working directory (cwd):** where the terminal/process was launched. Check with `pwd` (Linux/macOS) or `Get-Location` (PowerShell).
- **Project basedir:** the directory containing the POM file selected by Maven; used in the expression `${project.basedir}`.
- **Repository/Git root:** the root directory of Git version control; it may contain one or more independent Maven projects.

`MAVEN_HOME` (where Maven is installed), `~/.m2` (user-specific configuration and repository), and `project.basedir` are **different** locations.

## 2. Basic Elements of `pom.xml`

A minimal standalone Maven POM has the following structure:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0</version>
</project>
```

Meaning:

| Element | Role | Example |
| --- | --- | --- |
| `<project>` | Root element of the POM model. | Wraps the entire configuration content. |
| `<modelVersion>` | POM model version. | `4.0.0`; **not** the installed Maven version. |
| `<groupId>` | Identifier of the publishing group/organization. | `com.example` |
| `<artifactId>` | Name of the artifact/project within the group. | `hello-maven` |
| `<version>` | Artifact version. | `1.0.0` or `1.0.0-SNAPSHOT` |
| `<packaging>` | Packaging type, optional. | `jar` (default), `war`, `pom`... |

The three coordinates `groupId:artifactId:version` identify a Maven artifact; in the example above, that is `com.example:hello-maven:1.0.0`. By default, `packaging` is `jar` if not declared. The output JAR filename is typically formed from `artifactId` and `version`, such as `hello-maven-1.0.0.jar`, unless the build is configured otherwise.

In a child POM that inherits from a parent POM, `groupId` and `version` can be inherited and therefore do not necessarily need to be repeated. The standalone POM in the example above declares all three coordinates for clarity.

### What else does the POM describe?

Sections that commonly appear as a project grows:

- `<name>`, `<description>`, `<url>`: project identification and documentation metadata.
- `<properties>`: reusable properties, such as the Java version or source encoding.
- `<dependencies>`: required libraries and dependency scopes such as `compile` and `test`.
- `<dependencyManagement>`: manages versions and certain dependency configurations for reuse where declared; **does not automatically add a dependency** to the classpath simply because it is listed here.
- `<build>` and `<plugins>`: configures plugins that execute compile, test, package, and other tasks.
- `<build><pluginManagement>`: manages plugin versions/configurations for consumers; does not mean every plugin listed here will be executed.
- `<parent>`: inherits configuration from a parent POM.
- `<modules>`: lists modules participating in a multi-module build.
- `<profiles>`: conditional configuration variants.

The POM belongs to the project source and is typically committed to Git. Account-specific secrets such as repository passwords or CI tokens should not be written directly into `pom.xml`; use user settings, environment variables, and appropriate secret mechanisms instead.

## 3. Standard Directory Structure Relative to Project Root

Maven favors **convention over configuration**: if you place files in standard locations, most basic plugins understand them without needing paths redeclared.

```text
hello-maven/
├── pom.xml
├── README.md                         <- project documentation (optional)
├── .gitignore                        <- Git rules (optional)
├── .mvn/                              <- project-specific Maven configuration (optional)
│   ├── maven.config
│   ├── jvm.config
│   └── wrapper/
│       └── maven-wrapper.properties
├── mvnw                               <- Maven Wrapper for Linux/macOS (optional)
├── mvnw.cmd                           <- Maven Wrapper for Windows (optional)
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/demo/
│   │   │       └── App.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/
│       ├── java/
│       │   └── com/example/demo/
│       │       └── AppTest.java
│       └── resources/
│           └── test-data.txt
└── target/                            <- build output, typically not committed
    ├── classes/
    ├── test-classes/
    └── hello-maven-1.0.0.jar
```

The diagram illustrates items that **may exist** after a build; not all of them need to be created beforehand. Meaning of the locations:

| Path relative to `project.basedir` | Purpose |
| --- | --- |
| `pom.xml` | Configuration model of this project itself. |
| `src/main/java` | Application/library Java code; subdirectories usually follow package names. |
| `src/main/resources` | Resources placed on the main classpath, such as configuration and data files. |
| `src/test/java` | Java test code. |
| `src/test/resources` | Resources dedicated to tests. |
| `target/classes` | Main `.class` files and resources after compilation/resource processing. |
| `target/test-classes` | Test classes and resources after test compilation. |
| `target/` | Build output directory (default), which may contain JARs, WARs, reports, and intermediate results. |
| `.mvn/` | Project-specific Maven/JVM options, extensions, and Wrapper configuration when used. |
| `mvnw`, `mvnw.cmd` | Maven Wrapper scripts, allowing the project to select a specific Maven distribution. |

For projects with `war` packaging, `src/main/webapp` is also the standard location for web resources. Specialized plugins may introduce other directories. You should not assume any directory named `src/anything` will be built by Maven: custom sources must be supported by a plugin or build configuration.

**Important rule:** `src` contains developer-managed inputs; `target` contains build-generated outputs. The `mvn clean` command typically deletes `target` by default, and a subsequent build recreates it. Therefore, do not store source code or important data solely inside `target`, and typically add `target/` to `.gitignore`.

## 4. Complete Example: Creating a Java 17 Maven Project from Scratch

To clearly see the relationship between the POM, project root, and outputs, create the following structure:

```text
hello-maven/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── demo/
                        └── App.java
```

You can create the directories manually using your IDE/File Explorer or run the following commands before copying the file contents.

Linux/macOS:

```bash
mkdir -p hello-maven/src/main/java/com/example/demo
cd hello-maven
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path hello-maven/src/main/java/com/example/demo
Set-Location hello-maven
```

### 4.1. Contents of `pom.xml` at the Project Root

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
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
    </build>
</project>
```

Explanation of points directly related to how the build works:

- `packaging=jar` instructs Maven to package the output as a JAR. In the example, this value is written explicitly even though it is also the default.
- `maven.compiler.release=17` tells the Compiler Plugin to compile targeting Java 17. The build machine needs a JDK that supports Java 17 and is properly selected by Maven.
- Both plugin versions are explicitly pinned so that results are less affected by Maven's default plugin versions. Plugins may be downloaded from the repository on the first build; a network connection is required if they are not already cached.
- There is no need to specify `src/main/java` or `target` in the POM because Maven already has default conventions for them. When a different layout is needed, you can customize `<build><sourceDirectory>` or `<build><directory>`, but only do so with a clear reason.

### 4.2. Contents of `src/main/java/com/example/demo/App.java`

```java
package com.example.demo;

public final class App {
    public static void main(String[] args) {
        System.out.println("Hello Maven");
    }
}
```

The file path `src/main/java/com/example/demo/App.java` corresponds to the package declaration `com.example.demo`. Each `.` in the package becomes a `/` directory separator in a standard Java source tree.

### 4.3. Building and Running

Inside the `hello-maven` directory (where `pom.xml` resides):

```bash
mvn -version
mvn validate
mvn clean package
java -cp target/hello-maven-1.0.0.jar com.example.demo.App
```

The last command runs the `com.example.demo.App` class compiled and packaged inside the JAR. **Exact stdout of the Java program**:

```text
Hello Maven
```

Log lines from the preceding Maven commands depend on the version, machine, and dependency cache state, so there is no single fixed Maven stdout template that applies to every environment.

After `mvn clean package` succeeds, the output structure may include:

```text
hello-maven/
└── target/
    ├── classes/
    │   └── com/example/demo/App.class
    ├── maven-archiver/
    └── hello-maven-1.0.0.jar
```

**Note:** The JAR above is created as a standard/library JAR; it **does not automatically include** `Main-Class` in its manifest. That is why the example uses `java -cp ... com.example.demo.App`. To run with `java -jar`, you need to configure the manifest or an appropriate packaging plugin.

If the machine does not have Maven on `PATH`, you can use the project's Maven Wrapper (if provided): `./mvnw clean package` on Linux/macOS or `.\mvnw.cmd clean package` in PowerShell. The Wrapper does not appear automatically simply because `pom.xml` exists.

## 5. How Does Maven Resolve Relative Paths?

For a single-POM project, the default paths can be understood as follows:

```text
${project.basedir}
├── pom.xml
├── src/main/java            -> main source code
├── src/test/java            -> test source code
└── target/                  -> output
```

When Maven processes a specified POM, `${project.basedir}` is typically the directory containing that POM. Maven can use this property in path configurations:

```xml
<properties>
    <example.docsDir>${project.basedir}/docs</example.docsDir>
</properties>
```

Here, `${project.basedir}` is a **Maven expression** interpolated when processing the POM, not a shell variable like `$PWD` and not `${user.home}`. Relative paths used in plugin configurations are generally interpreted according to each parameter's own rules; check the plugin documentation if behavior differs from expectations.

Suppose you have:

```text
work/
├── docs/
└── service-a/
    ├── pom.xml
    └── src/main/java/...
```

If you are in `work/` and run:

```bash
mvn -f service-a/pom.xml package
```

Maven builds the `service-a` project; it still reads default source files under `work/service-a/src/main/java`, not `work/src/main/java`. Likewise, the default output goes to `work/service-a/target`.

### Confirming the Actual Project Root Using Maven

Run inside the project directory, or add `-f` if standing elsewhere:

```bash
mvn help:evaluate -Dexpression=project.basedir -q -DforceStdout
```

The result is the project path determined by Maven (for example `/home/user/work/service-a`; the actual value depends on the machine). This requires the Maven Help Plugin; on the first run it may need to download the plugin. You can also use:

```bash
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.packaging -q -DforceStdout
```

These commands are useful when an IDE, shell, or CI picks the wrong working directory or the wrong POM. If there are multiple POMs in a repository, specify `-f` and verify `project.basedir` before modifying the project structure.

## 6. `pom.xml` in Multi-Module Projects

In a multi-module Maven project, the top-level root directory may contain an **aggregator POM** that lists the modules. Each module still has its own directory and its own POM:

```text
shop-platform/
├── pom.xml                     <- aggregator POM
├── common/
│   ├── pom.xml                 <- common module POM
│   └── src/main/java/...
└── api/
    ├── pom.xml                 <- api module POM
    └── src/main/java/...
```

Example contents of `shop-platform/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.shop</groupId>
    <artifactId>shop-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>common</module>
        <module>api</module>
    </modules>
</project>
```

Here `<module>common</module>` is a relative path from the directory containing the aggregator POM. Maven will look for the module's POM at `common/pom.xml`. The same applies to `api`. Declaring `<modules>` establishes **aggregation**, allowing the Maven Reactor to collect and order subprojects when building from the aggregator; it does not automatically create module directories or POMs.

Common commands:

```bash
# Run from shop-platform/
mvn clean verify

# Build only the api module and the reactor modules that api depends on
mvn -pl :api -am verify
```

`-pl` selects projects in the reactor, and `-am` instructs Maven to also build the required modules they depend on. If `api` does not declare a dependency on `common`, `-am` will not infer the relationship solely from names or directories.

### Aggregator and Parent Are Two Different Relationships

**Aggregation** is declared via `<modules>` in the aggregating POM. **Inheritance** is declared via `<parent>` in the child POM to inherit configuration. A single POM can serve as both aggregator and parent, though it is not required to.

Example header of `shop-platform/api/pom.xml` when inheriting from a parent:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.shop</groupId>
        <artifactId>shop-platform</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>api</artifactId>
    <packaging>jar</packaging>
</project>
```

The `api` POM inherits `groupId` and `version` from the parent, while having its own `artifactId`. `relativePath` points to the parent POM file from the child POM's location; its common default value is `../pom.xml`. This configuration only describes the inheritance relationship; `api` is only part of the `shop-platform` reactor when the aggregator lists the corresponding module.

**Common pitfall:** the `shop-platform` directory is the aggregator's root, whereas `shop-platform/api` is the `project.basedir` of the `api` module itself. Unless configured otherwise, the output of the `api` module is placed in `shop-platform/api/target`, rather than being automatically collected into `shop-platform/target`.

A Git repository can also contain multiple independent Maven projects **without** an aggregator POM. Seeing multiple `pom.xml` files alone is not enough to conclude they belong to a single reactor.

## 7. Your Written POM vs. the Effective POM

During a build, Maven does not only look at the raw text of `pom.xml`. It assembles the project model from:

- the project's own POM;
- configuration inherited from the parent POM (if any);
- the **Super POM** with its default values;
- active profiles and properties in the build session.

The result is called the **effective POM**. It explains why a project with only a minimal POM still knows the `src/main/java` source directory, the `target` output directory, and the default behavior of many plugins.

To inspect the model after Maven combines everything:

```bash
mvn help:effective-pom
```

If you specify `-f` for the actual build, use the same `-f` when viewing the effective POM:

```bash
mvn -f service-a/pom.xml help:effective-pom
```

Note that the effective POM can be much longer than the source file and may contain extensive inherited information. Do not copy the entire effective POM to replace your project's `pom.xml`. To change a setting, locate where it is actually defined in the project POM, parent, profile, or relevant configuration.

## 8. Distinguishing `pom.xml` from Nearby Files at the Project Root

| File/Directory | Is it a POM? | Purpose |
| --- | --- | --- |
| `pom.xml` | Yes | Describes the Maven project, dependencies, plugins, packaging, and modules. |
| `.mvn/maven.config` | No | Default Maven CLI flags for the project. |
| `.mvn/jvm.config` | No | JVM options for running Maven, such as heap limits. |
| `.mvn/wrapper/maven-wrapper.properties` | No | Maven distribution selected by the Wrapper. |
| `mvnw`, `mvnw.cmd` | No | Scripts to launch Maven through the Wrapper. |
| `.git/`, `.gitignore` | No | Git metadata and ignore rules; does not inherently define `project.basedir`. |
| `settings.xml` in `~/.m2` | No | User-level settings, such as mirrors, proxies, and credentials. |
| `target/` | No | Build output, typically a reproducible directory. |

`pom.xml` is project-scoped, whereas `~/.m2/settings.xml` is user-scoped. Wrapper configuration files do not replace `pom.xml`: the Wrapper chooses which Maven distribution to run, while the POM describes the project being built.

## 9. Common Mistakes and How to Handle Them

**1. Running `mvn package` from the wrong directory.** Maven cannot find the POM or builds a different POM. Check `pwd`/`Get-Location`, switch to the right root directory, or use `mvn -f path/to/pom.xml package`.

**2. Placing `pom.xml` inside `src/main/java`.** Maven by default looks for the POM at the project root, not inside the Java source folder. Move the POM to the intended root directory and keep `src/main/java` beneath it.

**3. Mistaking `pom.xml` for a place to store Java source code.** The POM describes how to build; Java source code consists of `.java` files in the source tree. Do not write Java directly inside the POM XML.

**4. Seeing an empty `src/main/java` and assuming Maven will find source code anywhere.** Plugins follow standard directories or explicitly declared configurations. If sources are at a custom path, configure the plugin/build properly.

**5. Committing `target/` to Git or editing files in `target/` for permanent changes.** `target` is regenerated or deleted on clean; make changes to sources in `src` and the POM, then rebuild.

**6. Mistaking the directory containing `.git` for the project root of every module.** In a monorepo, a subdirectory has its own `pom.xml`; check the `project.basedir` of the specific module.

**7. Using `<modules>` and assuming modules automatically inherit all dependencies/versions.** Aggregation and inheritance are two different mechanisms. To inherit configuration, the child POM must declare an appropriate `<parent>`.

**8. Declaring a dependency in `<dependencyManagement>` and assuming Java classes can already import it.** This block primarily manages dependency configuration; required dependencies must still be listed in the project's `<dependencies>` or inherited according to the applicable model.

**9. Changing `MAVEN_HOME` to move `pom.xml` or `target`.** Maven Home is where the Maven tool is installed. The location of the POM determines `project.basedir`; output locations can be configured in the POM/plugins.

**10. Mistaking a generated JAR for a JAR runnable with `java -jar`.** `jar` packaging does not automatically declare an entry point. Without `Main-Class`, use `java -cp ... fully.qualified.MainClass` or configure an appropriate plugin.

## 10. Self-Check Exercises

**Question 1.** Given the directory tree `repo/backend/pom.xml` and `repo/backend/src/main/java`, and the terminal is currently in `repo/`. What command should be run to build `backend` without changing directories?

**Suggested Answer:** `mvn -f backend/pom.xml package`. The selected project basedir is `repo/backend`; standard sources remain under `repo/backend/src/main/java`.

**Question 2.** A project does not declare `<packaging>`. What default packaging type does Maven use, and where does the output go?

**Suggested Answer:** The default is `jar`, and output typically goes into the project's `target` directory, i.e., `${project.basedir}/target`, unless altered by build configuration.

**Question 3.** Why can the `api` module have its own `pom.xml` and still inherit the Java version from the POM in the parent directory?

**Suggested Answer:** Because `api/pom.xml` declares `<parent>` and inherits valid configuration from the parent POM. Merely listing `api` in the aggregator's `<modules>` does not by itself create an inheritance relationship.

**Question 4.** How can you tell exactly which POM Maven is building when a project has many directories?

**Suggested Answer:** Check the `-f` argument and working directory; run `mvn help:evaluate -Dexpression=project.basedir -q -DforceStdout` and inspect `project.artifactId`. You can also run `mvn help:effective-pom` to inspect the final resolved configuration.

## Apache Maven References

- [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): role, syntax, and POM elements; Super POM; parent and aggregation.
- [POM Reference](https://maven.apache.org/pom.html): XML model and Maven configuration properties.
- [Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html): standard directory structure and default outputs.
- [Maven Getting Started Guide](https://maven.apache.org/guides/getting-started/index.html): relationship between `pom.xml`, `src`, and `${project.basedir}`.
- [Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor and module selection commands.
- [Maven CLI Options](https://maven.apache.org/ref/3.9.7/maven-embedder/cli.html): `-f`, `-pl`, and `-am` options.
- [Maven Help Plugin – evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html) and [effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): inspecting basedir and effective configuration.
- [Maven Compiler Plugin – Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html): `maven.compiler.release` option.
