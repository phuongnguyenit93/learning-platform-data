# Distinguishing JAR, WAR, and POM at the Maven Project Model Level

## 1. What Do the Three Packaging Values Indicate?

In a Maven project, `pom.xml` describes the **project model**: coordinates (`groupId`, `artifactId`, `version`), dependencies, plugins, build configuration, and packaging method. The `<packaging>` element is an important choice: it determines the **main artifact type** of the project and the **plugin goals Maven binds by default to each build phase**.

Three common types:

| `<packaging>` | Typical Main Artifact Produced | Typical Purpose | Goal at `package` Phase by Default Binding |
| --- | --- | --- | --- |
| `jar` | `<artifactId>-<version>.jar` | Java library, Java application, or module containing classes and resources | `jar:jar` |
| `war` | `<artifactId>-<version>.war` | Servlet-based web application, usually deployed to a servlet container | `war:war` |
| `pom` | POM model document (`.pom` artifact when installed/published) | Parent POM, multi-module aggregator, BOM, or metadata-providing project | No default JAR/WAR creation goal at `package` |

**Distinguish three concepts:** (1) `pom.xml` is the **configuration file** every Maven project needs; (2) `<packaging>pom</packaging>` is the **packaging type of the project itself**; (3) the `.pom` artifact is the **project model stored in a Maven repository** when installed or published. Same name, different roles.

If `<packaging>` is omitted, Maven defaults to **`jar`**. Changing `packaging` is not merely changing a file extension: it changes default lifecycle goals and how content is gathered for packaging.

## 2. How Does `packaging` Tie to Artifact Coordinates?

A minimal project might declare:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.acme</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
</project>
```

`groupId:artifactId:version` are the three core coordinate components identifying the project—in this example, `dev.acme:catalog-core:1.0.0`. `packaging` describes the **artifact format**, usually affecting the main artifact's extension. Dependencies can also specify `type`, `classifier`, and scope to distinguish variants; for normal Java dependencies, Maven assumes `type=jar`.

Keeping the same `groupId`, `artifactId`, `version` while changing from `jar` to `war` causes `mvn package` to aim for creating `catalog-core-1.0.0.war` using web packaging. This is a **project model change**, not a safe operation merely because the output filename differs. You must verify source layout, dependencies, and plugins appropriate for the new type.

Artifact filenames default based on `artifactId` and `version`; `finalName`/plugin configuration can rename files inside `target/`, without changing dependency coordinates themselves. Do not rely solely on a filename on disk to deduce GAV.

## 3. JAR: Java Module and Library

**JAR (Java ARchive)** is a ZIP file following Java conventions, usually containing `.class` files and resources. With `packaging=jar`, Maven binds `maven-jar-plugin:jar` to the `package` phase by default. The file usually sits at `target/<artifactId>-<version>.jar`.

Typical JAR project structure:

```text
catalog-core/
├── pom.xml
└── src/
    └── main/
        ├── java/dev/acme/catalog/Greeter.java
        └── resources/application.properties
```

`pom.xml` snippet conveying the essentials:

```xml
<groupId>dev.acme</groupId>
<artifactId>catalog-core</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
```

The snippet above **is only a fragment inside `<project>`**, not a standalone POM XML file; place it inside a complete POM structure as in section 2.

Java 17 example, file `src/main/java/dev/acme/catalog/Greeter.java`:

```java
package dev.acme.catalog;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting() {
        return "Hello from JAR";
    }

    public static void main(String[] args) {
        System.out.println(greeting());
    }
}
```

To compile on Java 17, choose a Maven Compiler Plugin version supporting `release=17` and set `maven.compiler.release=17` in `<properties>`. An appropriate configuration snippet is:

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
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
```

This is also a **snippet placed inside `<project>`**. Once the project has appropriate Java and plugin configuration, run from the directory containing the POM:

```bash
mvn -B -ntp clean package
java -cp target/catalog-core-1.0.0.jar dev.acme.catalog.Greeter
```

The program prints:

```text
Hello from JAR
```

`java -cp` works with the example JAR because `Greeter` has `main` and requires no external dependencies. **Not every JAR can run with `java -jar`**: that command requires an appropriate `Main-Class` in the manifest (or a specialized packaging mechanism). A typical library JAR needs no `main`. The default JAR also does not bundle external dependencies into a "fat JAR"; creating an executable/uber JAR requires appropriate configuration (such as a packaging or repackaging plugin).

**When to choose `jar`?** When a module provides reusable Java code, API/logic libraries, infrastructure components, or a Java application with an appropriate startup mechanism. Using `jar` does not force a project to be a command-line app; it is an artifact type, not a "UI type".

## 4. WAR: Packaging a Web Application for a Servlet Container

**WAR (Web Application Archive)** is a Java web application package structured for a servlet container to understand. With `packaging=war`, Maven binds the `maven-war-plugin:war` goal to the `package` phase by default. Traditional web applications deploy the WAR onto a compatible servlet container such as Tomcat.

A web project can have the structure:

```text
catalog-web/
├── pom.xml
└── src/
    └── main/
        ├── java/                  # Servlets/controllers if any
        ├── resources/             # Classpath resources
        └── webapp/
            ├── index.html         # Example static page
            └── WEB-INF/           # May contain web.xml, depending on app
```

The built WAR has characteristic paths:

```text
catalog-web-1.0.0.war
├── index.html
└── WEB-INF/
    ├── classes/                   # Compiled classes and classpath resources, if any
    └── lib/                       # Dependency JARs to package, if any
```

Actual contents depend on sources and dependencies; empty directories may be omitted. `src/main/webapp` provides web resources (HTML, JSP, CSS, images...), while `src/main/java` holds Java sources if the app has Servlets or web code. WARs typically place dependencies in `WEB-INF/lib`, whereas container-provided APIs are usually declared with scope `provided` to avoid bundling duplicates.

Complete `pom.xml` template for a web app **with only a static page** (sufficient to learn WAR packaging; no Servlet compilation needed):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.acme</groupId>
    <artifactId>catalog-web</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Create the file `src/main/webapp/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>Catalog Web</title>
</head>
<body>
    <h1>Hello from WAR</h1>
</body>
</html>
```

Run:

```bash
mvn -B -ntp clean package
```

With the configuration above and a compatible Maven version (Maven 3.6.3+ meets Maven WAR Plugin 3.5.1 requirements), `target/catalog-web-1.0.0.war` is expected to be generated. You can inspect its contents using `jar tf target/catalog-web-1.0.0.war`; entry names will reflect the webapp structure. There is no `java` command running a class in this example because the app only contains an HTML page.

**Note:** `<failOnMissingWebXml>false</failOnMissingWebXml>` allows the example to package without `WEB-INF/web.xml`; real applications must satisfy the deployment contract of the Servlet/container and framework in use. A standard WAR **is not automatically an executable JAR**. Some frameworks like Spring Boot can produce a separate executable WAR when appropriate plugins/launchers are configured, but that is an add-on capability, not default behavior of `packaging=war`.

**When to choose `war`?** When the deliverable is a Servlet-based web application and deployment infrastructure expects a WAR artifact. For services running with an embedded server, a project can choose JAR or WAR depending on deployment strategy; do not conclude "web apps must be WAR".

## 5. POM: Model, Parent, and Aggregator Instead of Application Binary

**POM** stands for *Project Object Model*. Every Maven project has a POM, normally in `pom.xml`; however, a project with `<packaging>pom</packaging>` has the **primary role of providing metadata/configuration**, such as:

- **Parent POM:** provides shared configuration or versions for child POMs to inherit via `<parent>`.
- **Aggregator:** declares `<modules>` so the Maven Reactor collects and builds multiple modules in one run.
- **BOM:** a POM project describing a unified list of dependency versions in `<dependencyManagement>`, which can be imported via a dependency with `type=pom`, `scope=import` inside `<dependencyManagement>`.

At the `package` phase, type `pom` **has no default JAR/WAR goal**. Running `mvn package` on a POM serving solely as parent/metadata does not create `target/*.jar` or `target/*.war` for that project itself. During `mvn install` or `mvn deploy`, the POM model can be installed into the local repository or published to a remote repository as an artifact with the `.pom` extension.

A child POM still has `pom.xml` even when the child's `packaging` is `jar` or `war`. Thus, **POM packaging does not conflict with having a POM file**: the comparison here is among **three packaging types**: `jar`, `war`, and `pom`.

### Parent and Aggregator Are Two Distinct Roles

- **Inheritance:** a child POM declares `<parent>`, receiving inheritable info/configuration such as version, properties, dependency management, and plugin management. Simply declaring a parent **does not automatically** force Maven to build all modules.
- **Aggregation:** an aggregator POM declares `<modules>`, allowing commands run at the root to trigger building the listed modules. Simply declaring modules **does not mean** every module inherits configuration from that POM.

A root POM often handles **both roles**. However, they are not synonymous: a parent can exist outside the reactor; an aggregator can also list modules that have a different parent. Do not look at `<packaging>pom</packaging>` and assume `<modules>` must be present.

## 6. Complete Example: One Root POM, One JAR Module, and One WAR Module

This example illustrates **all three packaging types within a single Maven Reactor**. Directory tree:

```text
training-suite/
├── pom.xml
├── toolkit/
│   ├── pom.xml
│   └── src/main/java/dev/acme/Greeter.java
└── website/
    ├── pom.xml
    └── src/main/webapp/index.html
```

### 6.1. `training-suite/pom.xml`: Root `pom`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.acme</groupId>
    <artifactId>training-suite</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>toolkit</module>
        <module>website</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

This POM coordinates the modules and supplies properties to child POMs that declare `<parent>`. `maven.compiler.release` takes effect when a compiler plugin version supporting `release` is used. `training-suite` **itself** does not package a Java archive at the `package` phase.

### 6.2. `toolkit/pom.xml`: `jar` Module

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.acme</groupId>
        <artifactId>training-suite</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>toolkit</artifactId>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The child module inherits `groupId`, `version`, and `properties` from the parent (since those two coordinates are not redeclared). Create `toolkit/src/main/java/dev/acme/Greeter.java`:

```java
package dev.acme;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Hello from toolkit";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

When running `package`, the module generates `toolkit/target/toolkit-1.0.0.jar`. The Java 17 class above can run via `java -cp toolkit/target/toolkit-1.0.0.jar dev.acme.Greeter`.

### 6.3. `website/pom.xml`: `war` Module

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.acme</groupId>
        <artifactId>training-suite</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>website</artifactId>
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.acme</groupId>
            <artifactId>toolkit</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Create `website/src/main/webapp/index.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Website</title></head>
<body><h1>Demo Web Page</h1></body>
</html>
```

From the **root directory `training-suite`**, run:

```bash
mvn -B -ntp clean package
```

Maven Reactor automatically determines the build order to satisfy dependency relationships: `toolkit` must be built before `website` because `website` declares a dependency on `toolkit`. Expected outputs:

```text
training-suite/pom.xml
toolkit/target/toolkit-1.0.0.jar
website/target/website-1.0.0.war
```

`training-suite/pom.xml` is the **model file** of the root module, not a JAR/WAR artifact built in `target/`. With Maven `install`, the root POM and modules are installed into the local repository by each project's coordinates, e.g., the root POM at `~/.m2/repository/dev/acme/training-suite/1.0.0/training-suite-1.0.0.pom`.

Because `website` depends on `toolkit` with the default `compile` scope, the WAR will normally contain that JAR at `WEB-INF/lib/toolkit-1.0.0.jar`. Changing the scope (such as `provided`) or WAR Plugin configuration can change what gets packaged into the WAR.

Run the demo Java program from the root directory after building:

```bash
java -cp toolkit/target/toolkit-1.0.0.jar dev.acme.Greeter
```

**Exact stdout:**

```text
Hello from toolkit
```

The command above runs the `Greeter` class inside the JAR; it **does not** start a servlet container or open the WAR. To actually run the website, deploy `website-1.0.0.war` to a suitable servlet container.

**Self-verification:** at the project root, use `jar tf toolkit/target/toolkit-1.0.0.jar` to see `dev/acme/Greeter.class`; use `jar tf website/target/website-1.0.0.war` to see `index.html` and `WEB-INF/lib/toolkit-1.0.0.jar`. `jar tf` is part of the JDK tools and only lists archive contents rather than running the application.

## 7. Packaging Controls the Lifecycle, Does Not Replace Dependencies and Plugin Configuration

All Maven projects have `clean`, `default`, and `site` lifecycles, yet **goals bound by default to phases of `default` depend on `packaging`**. Under standard bindings:

| Phase | `jar` | `war` | `pom` |
| --- | --- | --- | --- |
| `compile` | `compiler:compile` | `compiler:compile` | No default compile goal |
| `test` | `surefire:test` | `surefire:test` | No default test goal |
| `package` | `jar:jar` | `war:war` | No default packaging goal |
| `install` | `install:install` | `install:install` | `install:install` for POM |
| `deploy` | `deploy:deploy` | `deploy:deploy` | `deploy:deploy` for POM |

Goals for resources and test compilation are also bound to other phases for JAR/WAR. Plugins and executions added by users in the POM can **supplement or change behavior**, so the table describes *defaults*, not a rule forbidding `pom` projects from running any goal.

- `mvn package` runs through the `package` phase, including preceding phases; `mvn install` goes further and places the artifact/POM in the local Maven repository.
- `mvn deploy` aims to publish to a configured remote repository; it differs from deploying a WAR onto a servlet container. The word **deploy** in the Maven lifecycle does not mean "start the website".
- `mvn -N package` from a multi-module root runs **only the root project**; if the root has `packaging=pom`, you may see `BUILD SUCCESS` with no JAR/WAR from modules, because `-N` disables recursion into modules.
- You can invoke a goal directly such as `mvn jar:jar`, but that goal does not replace all preparatory phases of `package`. Learn `mvn package` first so Maven runs the lifecycle in proper order.

**Dependency** relationships must also be understood independently from packaging: a `war` project can depend on a `jar`; a `jar` project can serve as a library for multiple modules; a BOM POM provides managed versions but **is not added onto the runtime classpath like a JAR**. A web app can run using a JAR model with an embedded server, so packaging type alone does not dictate the entire deployment architecture.

## 8. Common Misconceptions

**Misconception 1 — "A project with `pom.xml` has packaging `pom`."** False. Every Maven project has a POM; if `<packaging>` is omitted, the default is `jar`.

**Misconception 2 — "Choosing `war` just means renaming `.jar` to `.war`."** False. A WAR has a web deployment layout and its own packaging goal. Changing the file extension does not create proper `WEB-INF/classes`, `WEB-INF/lib`, or web resources.

**Misconception 3 — "A JAR can always run with `java -jar`."** False. Library JARs need no main class; an executable JAR requires an appropriate manifest/launcher mechanism and sometimes dedicated dependency packaging.

**Misconception 4 — "WAR always needs an external server, and JAR cannot be a web app."** Too absolute. Traditional WARs usually deploy onto a servlet container; modern frameworks can create JARs with an embedded web server or executable WARs depending on configuration. Distinguish based on actual deployment requirements and plugins.

**Misconception 5 — "`packaging=pom` creates an empty JAR for the parent."** False by default. A parent POM provides metadata; during `install`, Maven stores the POM in the repository with a `.pom` extension and does not generate a `.jar` by default.

**Misconception 6 — "Declaring `<modules>` means modules inherit from the parent."** False. Aggregation via `<modules>` and inheritance via `<parent>` are two independent relationships. The example in section 6 uses both.

**Misconception 7 — "Maven `deploy` will deploy the WAR onto Tomcat."** False. Maven's normal `deploy` phase uploads the artifact to an **artifact repository**; deploying the application to a container is a separate step handled by infrastructure/plugins.

**Misconception 8 — "`BUILD SUCCESS` at the root POM guarantees every module was packaged."** Not necessarily. Check if the command used `-N`, which modules Reactor selected, and each module's `Reactor Summary` entry. If running at the root of a full reactor and a module fails, the whole build usually fails, yet `BUILD SUCCESS` only reflects the set of projects/goals that actually ran.

## 9. Choosing Packaging Type When Designing a Project

| Design Question | Usually Suitable Choice | Reason |
| --- | --- | --- |
| Does the module provide Java classes/resources for other modules? | `jar` | JAR is suited for use as a dependency. |
| Is it a web app deployed as a servlet web application archive? | `war` | WAR carries webapp layout and dependencies per container contract. |
| Want to define shared dependencies/plugins/versions for multiple modules? | `pom` for parent | Child POMs can inherit configuration via `<parent>`. |
| Want one command to build all modules in dependency order? | `pom` for aggregator + `<modules>` | Reactor collects and orders the build. |
| Want to publish a dependency version catalog for multiple projects? | `pom` for BOM | Provides metadata in `dependencyManagement`; not a runtime binary. |
| Want to run a web service with an embedded server? | Depends on plugins/framework and environment | Many projects choose executable JAR; executable WAR configs also exist. |

Start from the **role of the module and how the system distributes/deploys the deliverable**, then choose `packaging`, plugin configurations, dependencies, and source structure. In multi-module projects, a `pom` root, `jar` libraries, and `war` web apps form a common layout, though not mandatory for every system.

## 10. Self-Check Questions

1. **A POM omits `<packaging>`.** Which type does Maven pick? **`jar`** by default.
2. **Project `catalog-web` declares `<packaging>war</packaging>`.** Which goal does the `package` phase invoke by default? **`war:war`**.
3. **A root POM has `<packaging>pom</packaging>` and `<modules>`.** Does the root automatically generate `target/*.jar`? **Not by default bindings**; child modules can generate their own artifacts.
4. **Module A uses `<parent>`, but is absent from the parent's `<modules>`.** Does building from the parent automatically build A? **Not just because of inheritance.** It must be included in the reactor or built separately.
5. **A library JAR lacks `Main-Class`.** Is it a broken artifact? **No**; libraries are not required to launch via `java -jar`.
6. **What does `mvn install` on a `pom`-packaged parent put into the local repo?** The parent's **POM artifact** and the artifacts of built modules if the reactor includes them.
7. **Running `mvn -N package` from a multi-module root shows SUCCESS but no WAR.** Why? **`-N` does not enter modules**; the `pom`-packaged root project has no default WAR-packaging goal.
8. **Can a Spring Boot app run as an executable JAR even while serving HTTP?** **Yes**, when the embedded server plugin/launcher is configured; artifact type and runtime architecture are determined by actual configuration.

## Official Documentation for Reference

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): default packaging and goals bound to the lifecycles of `jar`, `war`, and `pom`.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): Project Object Model, parent inheritance, and aggregation.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Reactor, build order, and `-N`, `-pl` options.
- [Apache Maven WAR Plugin — Usage](https://maven.apache.org/plugins/maven-war-plugin/usage.html): `war:war`, webapp structure, and WAR packaging.
- [Apache Maven WAR Plugin — Goal war:war](https://maven.apache.org/plugins/maven-war-plugin/war-mojo.html): parameters and conventions of the WAR Plugin.

**Key point:** `<packaging>` belongs to **each project's Maven model**: `jar` packages Java code/resources, `war` packages Servlet web apps, and `pom` provides model and orchestration/configuration. All three still use `pom.xml`; the module's purpose and the goals bound to the lifecycle determine what a build produces.
