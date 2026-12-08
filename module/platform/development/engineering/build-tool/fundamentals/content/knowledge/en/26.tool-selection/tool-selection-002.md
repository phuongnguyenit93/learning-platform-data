# Maven: Project Model, POM, and Convention-Driven Lifecycle

Maven is a Java build and project management tool based on a standard project model, a central configuration descriptor called the **Project Object Model (POM)**, and predefined **lifecycles**. Instead of writing a sequence of tasks for every basic operation, a Maven project declares its information, dependencies, and plugins in the POM; Maven uses conventions for directories, project layout, and lifecycles to know how to compile, test, package, and install artifacts.

This philosophy is often described as **convention over configuration**: projects that follow the default conventions require minimal configuration. When custom requirements arise, the POM can override or extend behavior using plugins, properties, profiles, and build configuration.

Three core concepts to understand:

- **Project model:** How Maven understands a project's coordinates, packaging, dependencies, modules, plugins, profiles, and metadata.
- **POM:** The XML file describing the project and the rules Maven needs to build it.
- **Lifecycle:** A standard sequence of phases to which plugin goals are bound to perform work.

~~~text
                 pom.xml
                    |
                    v
             Maven project model
        /           |             \
       v            v              v
  Dependencies   Plugins       Packaging/modules
       \            |              /
        \           |             /
         v          v            v
             Lifecycle phases
                    |
                    v
       Compile -> Test -> Package
                    |
                    v
           Install / Deploy
~~~

When running `mvn package`, Maven does not look for a user-defined task named `package`. It proceeds to the `package` phase in the default lifecycle, executes preceding phases in order, and runs the plugin goals bound to those phases.

## 1. Convention over configuration

Maven provides built-in conventions so projects share a consistent structure. For a typical Java application, production source code resides in `src/main/java`, production resources in `src/main/resources`, test code in `src/test/java`, and test resources in `src/test/resources`.

Maven knows these locations without needing every directory declared in the POM. When a project uses the default layout, the POM can stay fairly concise.

~~~text
my-app/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/app/
    │   └── resources/
    └── test/
        ├── java/
        │   └── com/example/app/
        └── resources/
~~~

Default output directories:

- `target/classes`: compiled production classes and resources.
- `target/test-classes`: compiled test classes and resources.
- `target/surefire-reports`: test reports from Maven Surefire under common default configuration.
- `target/`: the project's overall output directory, cleaned by `mvn clean`.

### Benefits of conventions

- New team members can easily locate source code, tests, resources, and outputs.
- Plugins can work with default configuration.
- Projects across the same organization share nearly identical layouts.
- The POM focuses on what is unique rather than repeating every basic step.
- CI can use a standard set of commands across many projects.

### When is custom configuration needed?

A project may use custom source directories, code generators, frontend builds, or multiple artifact types. In those cases, the POM/plugins must explicitly declare locations and execution order. Only change conventions for concrete reasons; custom layouts are not necessarily wrong, but they increase configuration and onboarding requirements.

## 2. What is a POM?

POM stands for **Project Object Model**. The POM is the model Maven uses to understand a project and how to build it. The most common file is `pom.xml` at the project root.

A POM can describe:

- Coordinates identifying the project.
- Type of artifact produced.
- Direct dependencies and dependency management rules.
- Parent POM and child modules.
- Plugins and build configuration.
- Profiles and properties.
- Repositories and distribution management.
- Project metadata, licenses, developers, and SCM.

A minimal POM for a Java application:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>hello-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
</project>
~~~

`modelVersion` is the POM model version, not the application version. `groupId`, `artifactId`, and `version` identify the artifact's coordinates. `packaging` tells Maven what type of output the project produces and determines the corresponding default lifecycle bindings.

A POM can also declare `name`, `description`, `url`, `organization`, `developers`, `licenses`, `scm`, and `issueManagement`. This metadata is helpful for documentation and publication, though not all of it is required to compile a small project.

## 3. Maven coordinates: groupId, artifactId, and version

Maven identifies artifacts using primary coordinates:

- **`groupId`:** the group or namespace owning the artifact, usually in reverse-domain notation.
- **`artifactId`:** the specific artifact name within the group.
- **`version`:** the artifact version.

Example coordinates:

~~~text
com.example.platform:payment-core:2.3.0
~~~

These coordinates are commonly written in the order `groupId:artifactId:version`. In a Maven repository, the path is derived from `groupId`, `artifactId`, and `version`.

With `groupId` `com.example.platform`, `artifactId` `payment-core`, and `version` `2.3.0`, the JAR file is typically located at:

~~~text
com/example/platform/payment-core/2.3.0/payment-core-2.3.0.jar
~~~

### Packaging and classifier

In addition to GAV, an artifact can have a packaging/type and a classifier to distinguish different output forms. For example, a project can publish the main JAR along with sources and Javadoc JARs:

~~~text
payment-core-2.3.0.jar
payment-core-2.3.0-sources.jar
payment-core-2.3.0-javadoc.jar
~~~

A classifier distinguishes supplemental artifacts sharing the same primary coordinates. `packaging` in the POM describes the project's main artifact type, such as `jar`, `war`, or `pom`.

### Release and snapshot versions

A release version such as `2.3.0` typically represents an immutable release per repository policy. A snapshot version such as `2.4.0-SNAPSHOT` represents a development build that can be updated in a snapshot repository.

Avoid using snapshots as dependencies for strictly reproducible releases. Manage explicit versions, repositories, and redeploy policies appropriately.

## 4. Basic structure of a POM

A POM typically contains these main element groups:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>...</parent>

    <groupId>com.example</groupId>
    <artifactId>hello-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Hello Application</name>
    <properties>...</properties>

    <dependencies>...</dependencies>

    <dependencyManagement>...</dependencyManagement>

    <build>...</build>

    <profiles>...</profiles>
</project>
~~~

This illustrates element placement rather than a complete copy-paste POM. `parent` is optional. If `groupId` or `version` is inherited from the parent, child projects do not need to redeclare them.

### Properties

Properties allow defining reusable values in the POM, such as the target Java version or managed dependency versions. Maven interpolates properties in fields that support property expressions.

Example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

A property only takes effect when referenced by an appropriate plugin or dependency configuration. Setting a `java.version` property does not automatically guarantee every compiler plugin uses it unless the plugin is configured to read that property.

### Build

The `build` section typically contains plugins, resources, source directories, and build settings. `plugins` configures plugins used by the project. `pluginManagement` manages versions and default configurations for plugins declared in child projects or elsewhere.

## 5. A more complete Java application POM

The following example shows a JAR project with explicit dependencies, encoding, Java release, and plugin versions:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>hello-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Hello Application</name>
    <description>Example Java application built with Maven</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The example specifies explicit plugin versions to reduce reliance on environment default plugin versions. In a real project, use versions validated against your organization's Maven/JDK and update them according to policy.

With the POM above:

- `mvn compile` compiles production source code.
- `mvn test` runs phases prior to `test` and executes unit tests.
- `mvn package` creates the JAR after running phases prior to `package`.
- `mvn verify` continues through `package` and any configured verification steps.
- `mvn install` installs the artifact into the local Maven repository.

The POM does not need to manually list every `javac`, `jar`, or output directory command. Maven plugins and the lifecycle handle those steps by convention.

## 6. How the Maven model is constructed

The POM Maven uses in practice can come from multiple configuration layers. Maven builds an effective model from:

1. The current project's POM.
2. Inherited parent POMs.
3. Maven's default Super POM.
4. Active profiles and associated properties.
5. Model interpolation and inheritance rules.

The result is called the **effective POM**. It represents the configuration after Maven combines all relevant sources.

### Super POM

Maven has a Super POM that provides foundational defaults, including certain repositories, plugins, and build settings. Projects do not need to copy the Super POM into their own files.

When a build behaves unexpectedly, inspect the effective POM to see the actual configuration Maven is using instead of reading only a fragment of `pom.xml`.

### Viewing the effective POM

Use the Maven Help Plugin:

~~~shell
mvn help:effective-pom
~~~

You can save the output for investigation:

~~~shell
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

The effective POM can include many inherited settings and be quite long. Before sharing the output, check that no internal paths or sensitive data are included.

### Viewing active profiles

~~~shell
mvn help:active-profiles
~~~

This command helps identify which profiles are affecting the model. If two machines have different active profiles, dependencies, plugins, or properties may be configured differently despite using the same checkout.

## 7. Dependencies in the POM

Dependencies declare the libraries a project requires. Each dependency typically has `groupId`, `artifactId`, `version`, and `scope`.

Example:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>payment-core</artifactId>
        <version>2.3.0</version>
    </dependency>
</dependencies>
~~~

When Maven resolves dependencies, it downloads artifacts and required metadata from configured repositories. Dependencies can pull in transitive dependencies.

### Dependency scopes

Scope determines which classpaths/lifecycles a dependency is used on and whether it is propagated transitively.

| Scope | Compile classpath | Runtime classpath | Test classpath | Notes |
|---|---:|---:|---:|---|
| compile | Yes | Yes | Yes | Default if scope is omitted; usually propagated transitively. |
| provided | Yes | Not as a packaged runtime dependency | Yes | Expected to be provided by the runtime environment, e.g., servlet API in some WAR apps. |
| runtime | Not for main source compilation | Yes | Yes | Libraries needed only at runtime, e.g., JDBC drivers. |
| test | No | No | Yes | Used only for testing; not propagated transitively like normal compile/runtime dependencies. |
| system | Yes | Per classpath configuration | Yes | References a local file; discouraged due to poor portability. |
| import | Not a regular dependency scope | No | No | Used in `dependencyManagement` to import a BOM with `pom` packaging. |

Scope affects classpaths, not just descriptive labels. Choosing the wrong scope can let a project compile while missing classes at runtime, or accidentally bundle test libraries into production artifacts.

### Transitive dependencies

If project A depends on B and B depends on C, Maven may include C in A's dependency graph according to scope and mediation rules. This spares consumers from redeclaring every dependency of libraries they use indirectly.

However, if A's source code directly uses C's API, it is usually best to declare C directly. Relying on a transitive dependency is not an explicit project contract.

### Exclusions and optional

Unwanted transitive dependencies can be excluded using `exclusions`. A dependency can be marked `optional` so it is not automatically propagated to consumers like a normal dependency.

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Exclusions should have a clear reason and be tested for compatibility. Excluding a dependency a library still needs at runtime can cause `ClassNotFoundException` or `NoClassDefFoundError`.

## 8. Dependency mediation and the dependency tree

Multiple dependencies may request different versions of the same library. Maven uses mediation rules to choose a version from the dependency graph, where the nearest-definition principle plays a central role.

Do not guess the final version just by looking at direct dependencies. Inspect the dependency tree:

~~~shell
mvn dependency:tree
~~~

You can filter by artifact:

~~~shell
mvn dependency:tree -Dincludes=org.slf4j
~~~

To enforce consistent versions across multiple modules, use `dependencyManagement` or a BOM. When conflicts occur, identify which dependency pulls in the unwanted version and manage the version in the appropriate place.

### What is a BOM?

A Bill of Materials (BOM) is a POM that centrally manages the versions of a group of dependencies. Consumers can import the BOM into `dependencyManagement` to use versions tested together without repeating the version on every dependency.

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

A BOM manages versions without automatically adding every artifact in the BOM to the project. The project still declares the dependencies it actually uses.

## 9. dependencyManagement vs. dependencies

These two elements are frequently confused.

- `dependencies` declares the dependencies the project actually uses.
- `dependencyManagement` manages versions and default configurations for dependencies when the project or a module declares them.

Parent POM example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Child modules must still declare the dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If an entry exists only in `dependencyManagement` without a corresponding entry in `dependencies`, Maven does not add the library to the classpath automatically.

This is especially useful in multi-module projects: the parent centrally manages versions, while child modules declare only the libraries they actually need.

## 10. Parent POM and configuration inheritance

A project can declare a parent POM to inherit shared information and configuration. A parent can provide:

- Default `groupId`/`version`.
- Properties.
- Dependency management.
- Plugin management.
- Policy-driven repositories or profiles.
- Shared build configuration.

Child module example:

~~~xml
<parent>
    <groupId>com.example.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>3.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>orders-service</artifactId>
<packaging>jar</packaging>
~~~

If the parent can be found via `relativePath`, Maven can read the parent file from the checkout. Otherwise, Maven resolves the parent by coordinates from configured repositories.

### Inheritance is not aggregation

Parent-child inheritance and multi-module aggregation are two distinct concepts:

- **Inheritance:** a child project inherits configuration from a parent.
- **Aggregation:** a POM declares modules so the Maven reactor builds them in the same run.

A single POM can act as both parent and aggregator, though it is not required to. A parent can live in a separate repository; an aggregator can simply group modules without providing extensive inherited configuration.

### relativePath

By default, Maven looks for a parent POM at a conventional relative path. You can specify an explicit `relativePath` or leave it empty if you want Maven to resolve the parent strictly by repository coordinates. Ensure that local checkouts and repository publications do not unexpectedly produce two different parent models.

## 11. Multi-module projects and the Maven reactor

A multi-module project uses an aggregator POM with `packaging` set to `pom`, declaring child modules.

Example layout:

~~~text
platform/
├── pom.xml
├── platform-api/
│   └── pom.xml
├── platform-service/
│   └── pom.xml
└── platform-web/
    └── pom.xml
~~~

Root POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>3.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-api</module>
        <module>platform-service</module>
        <module>platform-web</module>
    </modules>
</project>
~~~

Each module has its own POM and can declare `platform-parent` as its parent.

### What does the reactor do?

The Maven reactor:

1. Discovers the projects declared in the aggregator.
2. Builds the list of projects/modules to build.
3. Examines dependency relationships between modules.
4. Sorts them into a valid build order.
5. Executes the requested lifecycle across the modules.
6. Reports per-module results in the reactor summary.

If `platform-service` depends on `platform-api`, the reactor knows to process the API module before the service module when that dependency is part of the reactor. There is no need to publish API to the local repository beforehand just for service to consume it in the same reactor build.

### Selecting modules in the reactor

Specify a module:

~~~shell
mvn -pl platform-service verify
~~~

Include modules the selected module depends on:

~~~shell
mvn -pl platform-service -am verify
~~~

Include modules that depend on the specified module:

~~~shell
mvn -pl platform-api -amd verify
~~~

`-pl` selects projects, `-am` adds upstream dependencies in the reactor, and `-amd` adds downstream dependents. These options are useful when working with large repositories.

## 12. Packaging shapes the default lifecycle

The `packaging` element defines the artifact type the project produces and influences which plugin goals are bound to the default lifecycle.

Common values:

| Packaging | Purpose |
|---|---|
| jar | Java library or application packaged as a JAR. |
| war | Web application archive. |
| pom | Parent/aggregator POM or BOM; does not produce a regular application JAR. |
| ear | Enterprise application archive in supported environments. |
| maven-plugin | Maven plugin artifact. |

`packaging` is not merely a file extension. It tells Maven which default lifecycle bindings to apply.

For example, `jar` packaging binds default goals for processing resources, compiling, compiling tests, running tests, and creating the JAR. `war` packaging has its own bindings for creating a WAR. Exact bindings depend on the Maven version and packaging/plugin mappings.

### jar packaging

A project with `jar` packaging typically creates a file under `target/` named from `artifactId` and `version`:

~~~text
target/hello-app-1.0.0.jar
~~~

### war packaging

Web projects use:

~~~xml
<packaging>war</packaging>
~~~

The Maven WAR Plugin produces a WAR following the web application structure. Dependencies with `provided` scope are commonly used for APIs supplied by the servlet container, depending on architecture and platform version.

### pom packaging

Aggregator/parent POMs typically use:

~~~xml
<packaging>pom</packaging>
~~~

It does not produce an application JAR. It manages modules, dependencies, or plugin configurations.

## 13. Maven has three independent lifecycles

Maven defines three built-in lifecycles:

1. **default:** builds and distributes the project.
2. **clean:** removes outputs generated by the build.
3. **site:** generates and deploys project site/documentation.

Each lifecycle consists of an ordered sequence of phases. Plugin goals are bound to phases to perform specific work.

### Default lifecycle

This is the most commonly used lifecycle for Java builds. Primary phases in order:

| Phase | High-level role |
|---|---|
| validate | Validates that the project is valid and all basic information is available. |
| initialize | Initializes build state. |
| generate-sources | Generates source code before compilation. |
| process-sources | Processes existing sources. |
| generate-resources | Generates resources. |
| process-resources | Processes/copies resources into the output directory. |
| compile | Compiles production source code. |
| process-classes | Post-processes compiled output. |
| generate-test-sources | Generates test source code. |
| process-test-sources | Processes test sources. |
| generate-test-resources | Generates test resources. |
| process-test-resources | Processes/copies test resources. |
| test-compile | Compiles test source code. |
| process-test-classes | Post-processes compiled test output. |
| test | Runs unit tests. |
| prepare-package | Prepares prior to packaging. |
| package | Creates the primary artifact such as JAR/WAR. |
| pre-integration-test | Prepares the integration test environment. |
| integration-test | Runs integration tests. |
| post-integration-test | Cleans up or tears down the integration test environment. |
| verify | Checks the artifact and build results after preceding steps. |
| install | Installs the artifact into the local repository. |
| deploy | Publishes the artifact to a remote repository per configuration. |

Phases are standard coordination points. Not every project has plugin goals bound to every phase.

### Clean lifecycle

Phases:

- `pre-clean`
- `clean`
- `post-clean`

Normally `mvn clean` runs through the `clean` phase, invoking the clean plugin to delete the project's output directory, usually `target/`.

### Site lifecycle

Phases:

- `pre-site`
- `site`
- `post-site`
- `site-deploy`

This lifecycle generates and deploys project documentation/sites. It is not a mandatory step during routine compilation or packaging.

## 14. How do phases and plugin goals differ?

A **phase** is a point in a standard lifecycle. A **goal** is a specific action provided by a plugin.

For example:

- Phase `compile` belongs to the default lifecycle.
- Goal `compiler:compile` belongs to the Maven Compiler Plugin.
- Phase `test` belongs to the default lifecycle.
- Goal `surefire:test` belongs to the Maven Surefire Plugin.
- Phase `package` belongs to the default lifecycle.
- Goal `jar:jar` belongs to the Maven JAR Plugin.

Maven binds plugin goals to phases based on default packaging or POM configuration. When a user invokes a phase, Maven executes preceding phases in order along with all goals bound to those phases.

### One phase can have multiple goals

For instance, the `package` phase may run the goal that creates the JAR, a goal creating an additional archive, or a custom plugin goal configured by the project. Execution order within the same phase can depend on plugin configuration and how Maven constructs the execution plan.

### A goal can be invoked directly

You can invoke a plugin goal directly:

~~~shell
mvn compiler:compile
~~~

This command invokes that specific goal, which does not equate to running all phases prior to `compile`. Therefore, steps like `validate`, `generate-sources`, or `process-resources` might not run as they would when invoking the `compile` lifecycle phase.

For normal builds, invoke lifecycle phases such as `compile`, `test`, `package`, or `verify`. Invoking goals directly is useful when diagnosing issues or running a standalone plugin operation.

## 15. Why invoking a phase runs earlier phases

A lifecycle is an ordered chain of phases. When running:

~~~shell
mvn package
~~~

Maven executes phases in the default lifecycle from the start up to `package`, including phases such as `validate`, `process-resources`, `compile`, `test-compile`, and `test`. Afterward, goals bound to the `package` phase are executed.

Similarly:

- `mvn compile` runs phases up through `compile`.
- `mvn test` runs up through `test`.
- `mvn package` runs up through `package`.
- `mvn verify` runs up through `verify`.
- `mvn install` runs up through `install`.
- `mvn deploy` runs up through `deploy`.

This lets a short command represent a consistent workflow. Users do not have to manually list every plugin goal in order.

### Combining multiple lifecycles

The command:

~~~shell
mvn clean package
~~~

instructs Maven to run the clean lifecycle through the `clean` phase, then run the default lifecycle through the `package` phase.

The command:

~~~shell
mvn clean verify
~~~

deletes old outputs and then runs the default lifecycle through `verify`. This is commonly used in CI when checking and packaging a project from a clean build state.

## 16. Default lifecycle bindings for a Java JAR

For `jar` packaging, Maven provides default plugin goal bindings. Exact details depend on the Maven version and packaging mappings, but the common flow looks like this:

| Phase | Common default goal | Work performed |
|---|---|---|
| process-resources | `resources:resources` | Copies production resources. |
| compile | `compiler:compile` | Compiles production Java sources. |
| process-test-resources | `resources:testResources` | Copies test resources. |
| test-compile | `compiler:testCompile` | Compiles test sources. |
| test | `surefire:test` | Runs unit tests. |
| package | `jar:jar` | Creates the JAR. |
| install | `install:install` | Installs the artifact into the local repository. |
| deploy | `deploy:deploy` | Uploads the artifact to a remote repository. |

This table describes common default bindings for `jar` packaging, not a fixed list across every Maven version or plugin override. The POM can change versions, add executions, or configure plugins.

The key point: when running `mvn package`, Maven knows how to compile, test, and build a JAR thanks to packaging mappings and plugin goals. The project does not need custom scripts calling the compiler and JAR tool manually.

## 17. Common Maven commands and their meanings

| Command | Result |
|---|---|
| `mvn validate` | Runs through the `validate` phase. |
| `mvn compile` | Compiles production source code. |
| `mvn test` | Compiles and runs unit tests. |
| `mvn package` | Runs prior phases and creates the artifact. |
| `mvn verify` | Runs through `verify`, including checks bound to the lifecycle. |
| `mvn install` | Runs through `install` and places the artifact in the local repository. |
| `mvn deploy` | Runs through `deploy` and publishes the artifact per configuration. |
| `mvn clean` | Deletes build outputs. |
| `mvn clean verify` | Deletes old outputs, then builds/tests/verifies. |
| `mvn -q test` | Runs tests with reduced console output. |
| `mvn -X test` | Runs with detailed debug logging; handle sensitive data carefully. |

### Differences between package, install, and deploy

- `package` creates the artifact in the project's output directory, usually `target/`.
- `install` places the artifact and metadata into the local Maven repository so other projects in the same environment can resolve it.
- `deploy` uploads the artifact to a remote repository declared in `distributionManagement`.

`install` does not mean installing an application onto the operating system. Nor does `deploy` in the Maven lifecycle mean deploying an application to a production server; it means publishing the artifact to a repository. Application deployment is a separate operational process.

### Skipping tests

Maven has options to skip test execution or both test compilation and execution. Understand the difference clearly:

- `-DskipTests` typically skips running tests while still compiling tests.
- `-Dmaven.test.skip=true` can skip both test compilation and test execution where supported by plugins.

Do not use these flags to hide test failures in release pipelines. Use them only for clear reasons when an appropriate alternative test step exists.

## 18. Plugins: how Maven extends build behavior

Maven core provides the model and lifecycle. Plugins provide concrete operations such as compiling, testing, packaging, checkstyle, generating sources, creating sites, or deploying.

A plugin can provide multiple goals. For example, the Maven Compiler Plugin has `compile` and `testCompile` goals. The Maven Surefire Plugin has the `test` goal. The Maven JAR Plugin has the `jar` goal.

### Declaring a plugin in the POM

Example:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

An explicit version prevents the project from depending on an implicit environment default plugin version. Plugin configuration applies to the corresponding goals as defined by the plugin.

### Plugin executions

You can bind a goal to a specific phase using `execution`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-checkstyle-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <id>check-style</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This example runs the `check` goal during the `verify` phase. Because `verify` comes after `package`, `mvn verify` goes through `package` first and then runs the check bound to `verify`.

### Plugin versions and reproducibility

If the POM omits plugin versions, Maven may select versions from default lifecycle mappings or current metadata/configuration. For stable builds, explicitly manage important plugin versions—especially compiler, test, packaging, code generation, and publication plugins.

## 19. pluginManagement vs. plugins

These two sections serve different roles:

- `build/plugins` declares plugins used by the project during the build.
- `build/pluginManagement` defines default versions/configurations for plugins declared in child projects or in the `plugins` section.

Parent POM example:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Child modules can declare the plugin under `plugins` to activate the managed configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

If a plugin is listed only in `pluginManagement`, do not assume all of its goals are automatically added to every module's lifecycle. `pluginManagement` mainly manages configuration/versions; activation still depends on the plugin being declared or bound by default lifecycle bindings.

This mirrors `dependencyManagement`: managing configuration does not automatically add the dependency or plugin to the project.

## 20. Surefire and Failsafe in the lifecycle

Maven commonly uses two distinct plugins for two test categories:

- **Surefire:** runs unit tests in the `test` phase.
- **Failsafe:** runs integration tests in the `integration-test` and `verify` phases per configuration.

Surefire typically discovers tests by class-naming conventions, such as classes ending with `Test`, `Tests`, or `TestCase` depending on plugin patterns and version. Includes/excludes or test framework providers can be configured.

Failsafe is designed to run integration tests and defer build failure reporting until `verify`, allowing `post-integration-test` to clean up the environment.

High-level flow:

~~~text
test
 |
 v
package
 |
 v
pre-integration-test
 |
 v
integration-test  (Failsafe: integration-test)
 |
 v
post-integration-test (cleanup)
 |
 v
verify (Failsafe: verify)
~~~

Calling only `mvn test` usually does not run integration tests bound to the `integration-test` phase. To verify both integration tests and post-package checks, use `mvn verify` or the appropriate target lifecycle.

### Configuring Failsafe

Plugin configuration example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Real projects may require include/exclude patterns, profiles, or service setup/cleanup. Do not invoke only the `integration-test` goal directly and assume the entire lifecycle and cleanup ran.

## 21. Resources and generated sources by convention

The Maven Resources Plugin processes resources following the default layout. Production resources in `src/main/resources` are copied to the output classpath; test resources in `src/test/resources` are copied to test output.

If resource filtering is needed to substitute properties, configure resource filtering. Be careful with binary files and content containing characters matching Maven property syntax; improper filtering can corrupt files.

### Generated sources

Code generators are typically bound to a phase before `compile`, such as `generate-sources` or `generate-test-sources`. Plugins should generate sources into an output directory and register that directory so the compiler recognizes it.

Do not rely on generated sources left over in `target/` from previous builds. `mvn clean` deletes `target`, so the lifecycle must be able to regenerate all required generated inputs.

### Output directory

Maven typically uses `target/` for project outputs. Plugins should write files into the corresponding module's build directory so multiple modules do not overwrite the same file in multi-module builds.

## 22. Profiles: one POM, conditional configuration

Maven profiles allow activating groups of settings conditionally or upon user selection. A profile can add dependencies, properties, repositories, plugins, or modules depending on scope and permitted elements.

Example profile enabling integration tests:

~~~xml
<profiles>
    <profile>
        <id>integration-tests</id>
        <properties>
            <run.integration.tests>true</run.integration.tests>
        </properties>
    </profile>
</profiles>
~~~

Explicit activation:

~~~shell
mvn -Pintegration-tests verify
~~~

Profiles can also be activated by JDK, OS, property, or file existence. Profiles placed in the POM are typically shared via source control; profiles in `settings.xml` have environment/user scope.

### Profiles are not a place to hide dependencies

If a dependency is required for every build but is declared only in a profile active on developer machines, CI may fail with missing dependencies. Only use profiles when differences are genuinely tied to environment or build purpose.

### Inspecting profiles

~~~shell
mvn help:active-profiles
~~~

When local and CI behaviors differ, check active profiles and properties passed via command line or settings.

## 23. POM, settings.xml, and repository configuration

Not all Maven configuration belongs in the POM.

- **POM:** describes the project and shareable build rules in the repository.
- **`settings.xml`:** user- or CI-environment configuration, such as server credentials, mirrors, proxies, and settings-level active profiles.
- **Local repository:** caches downloaded and locally installed artifacts on the machine.
- **Remote repository:** dependency source or publishing target.

Example `settings.xml` containing a mirror:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.com/maven-all</url>
        </mirror>
    </mirrors>
</settings>
~~~

If a mirror applies to all repositories, Maven routes requests through the mirror URL. Corresponding credentials are usually configured in the `servers` section using matching IDs.

### Do not commit secrets to the POM

The POM can include repository URLs if they are shared configuration, but should never contain usernames, passwords, or tokens. Credentials should be provided through `settings.xml` or CI secret mechanisms.

### Effective settings

Inspect applied settings configuration:

~~~shell
mvn help:effective-settings
~~~

The output may contain URLs, usernames, or environment details. Do not save or publicly share this output without checking for sensitive data.

## 24. Read repositories and deploy targets

The POM can declare `repositories` to download dependencies and `distributionManagement` to specify where artifacts are published.

Dependency repository example:

~~~xml
<repositories>
    <repository>
        <id>company-public</id>
        <url>https://repo.example.com/maven-public</url>
    </repository>
</repositories>
~~~

Publication target example:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

Credentials are mapped in `settings.xml` via the matching server ID. Regular build/test jobs need read access. Only jobs invoking `deploy` need write permission to the target repository.

`mvn deploy` in the Maven lifecycle publishes the artifact to a remote Maven repository. It does not deploy the application to production servers or Kubernetes. Application deployment is a separate step that may consume published artifacts or container images.

## 25. Maven Wrapper and environment consistency

Maven Wrapper lets a project specify its Maven version. The repository typically includes:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

Running on Linux/macOS:

~~~shell
./mvnw --version
./mvnw clean verify
~~~

On Windows:

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd clean verify
~~~

The wrapper does not pin everything automatically. You still need to manage:

- The JDK running Maven and compiler toolchains.
- Plugin versions.
- Dependency versions and repositories.
- Profiles/properties.
- External tools and services.
- Credentials and proxies.
- OS/architecture if native dependencies exist.

In CI, use the committed wrapper and log `java -version` along with `mvnw --version` for traceability.

## 26. Diagnosing configuration and lifecycle issues

When Maven behaves unexpectedly, determine the effective model and which phases/goals executed.

Useful commands:

~~~shell
mvn help:effective-pom
mvn help:active-profiles
mvn dependency:tree
mvn -X test
~~~

`-X` produces very detailed debug logs; be careful not to leak credentials or internal details into shared logs.

| Symptom | Possible cause | What to check |
|---|---|---|
| Maven cannot find a dependency | Wrong coordinates/version or artifact missing from repository | POM, dependency tree, repository URLs |
| Local build passes but CI misses dependency | Local cache or personal profile masking the issue | Cold repository, active profiles, settings |
| Java source uses new APIs but compiler errors | Compiler release/JDK mismatch | Actual JDK, compiler plugin, toolchain |
| Unit tests do not run | Test naming, Surefire version/provider, include/exclude | Surefire configuration and reports |
| Integration tests do not run | Invoked `test` phase instead of `integration-test`/`verify` | Lifecycle command and Failsafe execution |
| Plugin fails to download | Plugin repository/mirror/credentials | `pluginRepositories`, settings mirrors, server IDs |
| Parent POM fails to resolve | Wrong parent coordinates or `relativePath` | Parent declaration and repositories |
| Modules build in wrong order | Missing inter-module dependency or not building from aggregator | Reactor graph, module POMs |
| Deploy gets 401/403 | Wrong server ID or credentials/permissions | `distributionManagement` and settings servers |
| Artifact missing from remote repo | Did not run `deploy` or wrong deploy target | Lifecycle phase, `distributionManagement` |
| `clean` deletes needed files | Files placed in `target` without a task to regenerate them | Generated inputs and plugin bindings |
| POM config has no effect | Placed only in `dependencyManagement`/`pluginManagement` or inactive profile | Effective POM and active profiles |

### Investigation order

1. Verify Maven version and JDK.
2. Verify the project root/POM being used.
3. Inspect effective POM and active profiles.
4. Determine whether the command invokes a phase or a direct goal.
5. Inspect the dependency tree or plugin executions.
6. Check repositories/mirrors and credentials.
7. Inspect outputs in `target` and corresponding reports.
8. Verify the reactor module list for multi-module projects.

Read the first error with a clear root cause instead of looking only at the final `BUILD FAILURE` line.

## 27. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| A POM is just a file listing libraries | A POM is a project model containing coordinates, packaging, dependencies, plugins, modules, profiles, and metadata. |
| `modelVersion` is the application version | `modelVersion` specifies the POM schema/structure version. |
| `dependencyManagement` automatically adds dependencies | It manages versions/configuration; the project must still declare dependencies under `dependencies`. |
| `pluginManagement` automatically runs every plugin | It manages plugin versions/configuration; it does not necessarily activate plugin goals. |
| Parent POM and aggregator are the same concept | Parent is for inheritance; aggregator groups modules into the reactor. |
| `mvn package` only runs the `package` goal | It runs phases prior to `package` and then runs bound goals. |
| Phase and goal are the same thing | Phases belong to lifecycles; goals are actions provided by plugins. |
| `mvn test` always runs integration tests | Integration tests are typically bound to `integration-test`/`verify` via Failsafe. |
| `mvn install` installs the app on the machine | It installs the artifact into the local Maven repository. |
| `mvn deploy` deploys the app to production | It publishes the artifact to a remote Maven repository. |
| `clean` deletes the dependency cache | `clean` typically deletes project outputs like `target`, not the local repository. |
| Every project must declare all source directories | Maven has default conventions for sources, resources, and outputs. |
| Only the POM is needed for every environment | JDK, settings, credentials, repositories, and external tools must still be provided. |

## 28. Practice exercise

Practice with a new Java project:

1. Create a minimal POM with `groupId`, `artifactId`, `version`, and `jar` packaging.
2. Create sources in `src/main/java` and resources in `src/main/resources`.
3. Create tests in `src/test/java` and test resources if needed.
4. Run `mvn validate`, `mvn compile`, and `mvn test`; observe the output directories.
5. Add a JUnit dependency with `test` scope and verify it is not included in the application's runtime dependencies.
6. Add the Maven Compiler Plugin with an explicit version and target release.
7. Run `mvn package` and inspect the JAR inside `target/`.
8. Run `mvn install` and verify the artifact appears in the local Maven repository.
9. Create a parent POM with `dependencyManagement` and `pluginManagement`, then create two child modules.
10. Declare an inter-module dependency and run the build from the aggregator to observe reactor ordering.
11. Add an `integration-tests` profile and verify active profiles.
12. Configure Failsafe for a simple integration test, run `mvn test` and then `mvn verify` to see the lifecycle difference.
13. Inspect effective POM, active profiles, and the dependency tree.
14. Add `distributionManagement` in a test project and publish only when a sandbox repository and valid credentials are available.

After this exercise, you should be able to explain how Maven uses the POM to construct the project model, why conventions reduce configuration, how `dependencyManagement` differs from `dependencies`, how parent differs from aggregator, and how lifecycle phases differ from plugin goals.

## 29. Completion checklist for a convention-compliant Maven project

A Maven project can be considered clearly configured when:

1. The POM defines appropriate coordinates and packaging.
2. Sources/resources/tests follow conventions or declare custom paths explicitly.
3. Direct dependencies have managed versions and scopes.
4. Transitive dependencies and BOMs are controlled where needed.
5. Parent/module relationships are clear.
6. Key plugins have explicit versions and appropriate configurations.
7. Standard lifecycle commands produce the expected artifacts and run the intended tests.
8. Active profiles are known and do not implicitly depend on personal machines.
9. Repositories, settings, and credentials are safely separated.
10. Effective POM, dependency tree, and outputs can be used to trace failures.

Maven works effectively when a project accurately describes its model and follows the standard lifecycle. The POM defines what the project needs and how it is configured; conventions determine default locations and organization; the lifecycle coordinates plugin goals in sequence. Understanding these three parts allows you to read any Maven project, predict what a build command will do, and extend configuration without rewriting the entire workflow.
