# Distinguishing Parent POM, Aggregator POM, and Bill of Materials (BOM)

In a Maven ecosystem, multiple projects can share build configuration, be built together in a single run, or share versions of a group of libraries. Maven provides three POM mechanisms commonly appearing in these scenarios: **Parent POM**, **Aggregator POM**, and **Bill of Materials (BOM)**. All three typically use `<packaging>pom</packaging>`, yet they serve different roles.

Misunderstanding these three roles easily leads to errors such as modules failing to receive inherited configuration, Maven omitting modules from the reactor, dependencies lacking managed versions, or consumers being unable to download the parent POM when using a published library. In a JVM library distribution workflow to Maven Central, you must clearly determine which POM is inherited, which POM coordinates multi-module builds, and which POM is imported to manage versions.

After this lesson, you will be able to:

- Explain inheritance from a parent POM and which elements Maven passes down to child projects.
- Identify an aggregator POM via `<modules>` and understand the role of the Maven reactor.
- Use a BOM inside `<dependencyManagement>` to manage versions without automatically adding libraries to the classpath.
- Distinguish the impact of each POM on the project being built versus consumers downloading artifacts from Maven Central.
- Design POMs for a multi-module project and verify the effective model before publishing.

## 1. Three POMs, Three Different Questions

| POM type | Question it answers | Primary mechanism | Typical impact |
|---|---|---|---|
Parent POM | What configuration and conventions do child projects inherit? | `<parent>` tag in child POM | Shares properties, dependency management, plugin/build configuration, and project info |
Aggregator POM | Which modules are built together in the same Maven reactor? | `<modules>` tag in aggregator POM | Maven locates and coordinates member projects in a single run |
Bill of Materials (BOM) | Which dependency versions should be managed consistently? | `<dependencyManagement>` and `<scope>import</scope>` | Consumers can import the version list to use for declared dependencies |

These three roles **are not three different packaging types**. Parent POM, aggregator POM, and BOM all typically use `pom` because the primary artifact is the POM file, not a bytecode JAR. A single POM can serve as both parent and aggregator; a POM with `dependencyManagement` can also be used as a BOM. However, you must distinguish the function each mechanism provides.

Think of it as:

```text
Parent POM       -> inherit configuration
Aggregator POM   -> group modules in reactor
BOM              -> import dependency version management rules
```

## 2. Parent POM: Sharing Configuration via Inheritance

A child project has only **one direct parent**. The child POM declares the parent's coordinates using `groupId`, `artifactId`, `version`, and optionally `relativePath`:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

This example states that the child project inherits from `com.example.build:platform-parent:1.0.0`. Maven locates the parent POM via parent lookup rules, first checking the file at `relativePath` in the source tree; if no matching parent is found there, Maven queries local/remote repositories by coordinates. With an empty `relativePath`, you can disable looking up the parent by relative path.

### What Is Typically Inherited

A Parent POM can provide:

- Shared `properties`, such as JDK version or library versions.
- `dependencyManagement` to manage dependency versions for child projects.
- `dependencies` declared at the parent level; these dependencies are inherited by child projects per Maven rules.
- Declared `build` and `plugins`, including shared plugin configuration.
- `pluginManagement` to manage default plugin versions/configurations when child projects declare plugin usage.
- Project info such as `licenses`, `developers`, `scm`, and appropriate metadata fields.

Point to distinguish: **`dependencyManagement` does not automatically add dependencies to the classpath**. It only provides managed versions and configurations when a dependency is declared where it is used. Likewise, **`pluginManagement` does not automatically activate every plugin**; it provides configuration/versions for plugins declared in `build/plugins` to follow.

### Parent POM Example

File `platform-parent/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Child POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.build</groupId>
        <artifactId>platform-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>

    <artifactId>date-utils</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The child POM inherits `groupId`, `version`, and properties from the parent. It declares JUnit without specifying a version because the parent already manages the version in `dependencyManagement`. However, the child module **still must declare JUnit in `dependencies`** to actually use that library.

If a parent declares a dependency directly inside `<dependencies>`, that dependency can be inherited by child modules even when child modules do not redeclare it. For shared foundational libraries, weigh this carefully; managing versions in `dependencyManagement` is usually more flexible than forcing every module to pull the same library onto its classpath.

## 3. Aggregator POM: Grouping Modules in the Maven Reactor

An Aggregator POM declares a module list using `<modules>`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.build</groupId>
    <artifactId>platform-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>date-utils</module>
        <module>json-utils</module>
        <module>sample-app</module>
    </modules>
</project>
```

With the directory structure:

```text
platform-reactor/
├── pom.xml
├── date-utils/
│   └── pom.xml
├── json-utils/
│   └── pom.xml
└── sample-app/
    └── pom.xml
```

When running Maven from the aggregator directory, Maven recognizes the member modules and builds the **reactor**:

```sh
mvn clean verify
```

The reactor enables Maven to orchestrate build order based on relationships among modules. If `sample-app` depends on `date-utils`, Maven can build the library module before the application module even though the listing order is not always the final build order. The Maven reactor has ordering rules based on dependencies and certain other plugin/extension relationships; do not treat the `<modules>` list as a simple sequential script.

You can target a single module and instruct Maven to also build the modules required before it:

```sh
mvn -pl :sample-app -am verify
```

`-pl` selects a project in the reactor, while `-am` (*also make*) instructs Maven to build projects that the selected module depends on. `-N` (*non-recursive*) can be used when you want to run only on the current project without descending into child modules.

### Aggregation Does Not Automatically Create Inheritance

An aggregator POM may list `date-utils` in `<modules>`, but doing so **does not make the module automatically inherit** properties, dependency management, or plugin configurations from the aggregator.

To inherit, the child POM must still declare:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

Conversely, a module can declare a parent POM without needing to be listed in the parent's `<modules>`. Parent relationships and aggregator relationships are two independent relationships.

## 4. BOM: Managing Versions Without Inheriting Full Configuration

A **BOM (Bill of Materials)** is a POM designed to publish a managed set of dependency versions. A BOM typically has `<packaging>pom</packaging>` and declares dependencies inside `<dependencyManagement>`.

Example `platform-bom/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>2.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Consumer imports the BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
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
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

After importing the BOM, the consumer can omit versions on dependencies managed by the BOM. However, **importing a BOM does not automatically add JUnit or Commons Lang to the classpath**. Libraries are only included when the consumer declares them in `<dependencies>` or receives them transitively via another dependency.

### `import` Only Has Meaning Inside `dependencyManagement`

A BOM declaration needs:

- `<type>pom</type>` to specify that the imported artifact is a POM.
- `<scope>import</scope>` to instruct Maven to import the BOM's `dependencyManagement` entries.
- Placement inside `<dependencyManagement><dependencies>`.

Putting a BOM with `scope import` directly inside `<dependencies>` is not the right way to import a BOM. A BOM also does not propagate full build configuration like a parent: it does not cause consumers to inherit properties, plugin configuration, or a list of modules from the BOM POM.

## 5. Detailed Comparison

| Criterion | Parent POM | Aggregator POM | BOM |
|---|---|---|---|
Primary relationship | Inheritance from parent POM | Grouping child modules in reactor | Importing dependency management |
Where declared | `<parent>` of child POM | `<modules>` in aggregator POM | `<dependencyManagement>` of consumer |
Cardinality | One direct parent per POM | A project can belong to a reactor coordinated by an appropriate aggregator | Consumers can import multiple BOMs |
Shares properties/build/plugin config | Yes, per inheritance rules | Not automatically just by listing modules | No |
Manages dependency versions | Possible via `dependencyManagement` | Does not manage by itself | Its primary purpose |
Automatically adds dependencies to classpath | Dependencies placed in parent's `dependencies` can be inherited; `dependencyManagement` does not | No | No |
Coordinates multi-module build | No, unless also an aggregator | Yes | No |
Typical packaging | `pom` | `pom` | `pom` |
Consumer goal on repository | Provides parent model for child POM | May be a POM artifact, but does not automatically become a module dependency | Provides a managed set of versions |

## 6. Can One POM Fulfill Multiple Roles?

**Yes.** In a multi-module project, the root POM is often both parent and aggregator:

```text
platform/
├── pom.xml                 (parent + aggregator)
├── core/
│   └── pom.xml             (child, inherits parent)
└── service/
    └── pom.xml             (child, inherits parent)
```

The root POM can contain `<modules>` to coordinate the reactor while also providing `properties`, `dependencyManagement`, and `pluginManagement` to modules declaring `<parent>` pointing to it. This is a common structure because a central POM can coordinate the build and standardize configuration.

A POM can also be imported by other consumers as a BOM if it has appropriate `dependencyManagement`. However, combining multiple roles should be designed clearly:

- Parent should focus on shared build configuration and conventions for inheriting projects.
- Aggregator should accurately describe the modules in the reactor and their paths.
- BOM should publish a stable set of dependency versions for consumers.

In a large ecosystem, separating `platform-parent`, `platform-reactor`, and `platform-bom` helps consumers manage versions without inheriting unrelated plugins, profiles, or build configurations.

## 7. Impact on Published POMs and Maven Central Consumers

The three different roles create different requirements when publishing.

### Parent POM Must Be Discoverable by Consumers

When a child library's POM contains:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

consumers downloading the child library from Maven Central must be able to resolve the parent POM to build the effective model. Therefore, if the published POM still references this parent, **the parent POM artifact must also be published to a repository accessible to consumers**, with the exact GAV. A relative path in the publisher's workspace is not a solution for external consumers.

Before publishing, inspect the child library's final POM to determine whether the parent is still referenced or has been handled by an appropriate publication-POM generation mechanism. If using a POM flattening tool, inspect the actual deployed POM file rather than viewing only the source POM in the workspace.

### BOM Is an Artifact for Consumers to Import

A BOM can be published as a standalone POM artifact. Consumers use the BOM coordinates inside `dependencyManagement` to align dependency versions. Because a BOM only manages versions, consumers still must declare the libraries they want to use.

A public BOM needs:

- Stable GAV coordinates and a concrete release version.
- Dependency versions that have been tested and are mutually compatible.
- A valid POM with project metadata compliant with the Maven Central workflow.
- Downloadability by consumers from the publishing repository.

### Aggregator Does Not Automatically Become a Consumer Dependency

The `<modules>` tag serves to organize builds in the publisher's reactor. When publishing a child module, the aggregator's module list does not automatically make the remaining modules dependencies of consumers. Dependency relationships must still be expressed via `<dependencies>` in the published POM.

If the aggregator is also a parent, the parent POM must be published when child module POMs still reference it. If the aggregator is used only to coordinate builds and is not referenced by child modules as a parent, publishing the aggregator is usually not a prerequisite for consumers to use the child modules.

### POM-Only Artifacts and Maven Central

Parent POMs, aggregator POMs, and BOMs typically use `packaging=pom`; the primary published artifact is the POM file, with no bytecode JAR. A POM-only artifact can still be published and consumed by Maven coordinates.

When preparing a public POM, provide project metadata per applicable publishing requirements, such as `name`, `description`, `url`, `licenses`, `developers`, and `scm`. The publishing workflow may also require artifact signing, checksums, and publication status verification. Having `pom` packaging does not exempt a POM from the metadata requirements of a public release.

## 8. Verifying POMs with Maven

### Viewing the Effective POM

To see what a child actually inherits after Maven merges parent, properties, profiles, and other configurations:

```sh
mvn -f date-utils/pom.xml help:effective-pom
```

The effective POM is useful for verifying:

- `groupId` and `version` inherited from the parent.
- Dependency versions supplied by `dependencyManagement`.
- Which plugin versions and configurations are in effect.
- Which profiles or properties have been applied.

If you need provenance details on elements in the effective POM and your Help Plugin version supports it, you can add `-Dverbose`:

```sh
mvn -f date-utils/pom.xml help:effective-pom -Dverbose
```

### Viewing the Dependency Graph

```sh
mvn -f date-utils/pom.xml dependency:tree
```

This command reveals direct/transitive dependencies and the actual versions Maven resolves. If a version is missing, check the parent/BOM and effective POM before editing the child POM.

### Checking the Reactor

In the aggregator directory:

```sh
mvn -pl :date-utils -am verify
```

If Maven cannot find the project in the reactor, check that the module is declared in `<modules>`, the relative path from the aggregator is right, and the module's POM is valid. If a module does not need to be built with the reactor, run directly from the module directory or install required dependencies into an appropriate repository.

## 9. Choosing the Right Model for Each Scenario

| Need | Mechanism to use | Reason |
|---|---|---|
Multiple modules need shared Java version, encoding, plugin versions | Parent POM | Inherits properties and build configuration |
Want to build `core`, `api`, `service` in a single command | Aggregator POM | Creates a Maven reactor containing the modules |
Different applications want to use the same set of library versions | BOM | Imports dependency versions without inheriting build config |
Modules need both shared config and building inside the reactor | Root POM acting as both parent and aggregator | Combines two independent relationships |
Consumers only want versions tested by the publishing team | Published BOM | Consumers import BOM in `dependencyManagement` |
Consumers use a child library whose POM references a public parent | Publish the parent POM or publish a properly flattened POM | Consumers must be able to resolve the library's POM model |

Avoid using a parent just to get a few versions when a BOM suffices; conversely, do not use a BOM expecting to share plugins or compiler configuration. Avoid adding a module to an aggregator expecting it to automatically inherit the parent.

## 10. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
`Non-resolvable parent POM` | Wrong parent GAV, parent not published/installed, or repository unreachable | Check coordinates, published POM, repositories, and `relativePath` |
Dependency missing `version` | No direct version and no matching managed entry from parent/BOM | Check `dependencyManagement` in effective POM and imported BOMs |
Changed parent yet child does not receive expected config | Child points to wrong parent or config is in `pluginManagement` without plugin declared | Check `<parent>`, effective POM, and `build/plugins` |
Module missing when running from root | Missing `<module>` or wrong module path | Fix module list and check POM at relative path |
Module aggregated yet does not inherit properties | Confusing aggregation with inheritance | Declare `<parent>` in child POM if inheritance is needed |
BOM imported yet dependency missing from classpath | BOM only manages versions, does not add dependencies | Declare needed dependencies in `<dependencies>` |
Consumer downloads child module yet cannot resolve parent | Published child POM references parent absent from consumer-accessible repos | Publish parent POM or inspect the deployed flattened POM |
Consumer resolves unexpected version | Direct version, different parent/BOM, or mediation rules | Inspect effective POM and `dependency:tree` |

## 11. Self-Check Exercises

**Exercise 1.** The root POM declares `<modules><module>core</module></modules>`. Does the `core` module automatically inherit `properties` from the root POM?

**Answer:** No. `<modules>` only places the project in the reactor. To inherit, `core/pom.xml` must declare the root POM in `<parent>`.

**Exercise 2.** A Parent POM has `dependencyManagement` managing JUnit version `5.10.2`. A child module does not declare JUnit in `<dependencies>`. Is JUnit automatically placed on the compile/test classpath?

**Answer:** No. `dependencyManagement` only manages versions and configuration. The module must declare JUnit in `<dependencies>` to use it.

**Exercise 3.** A consumer wants to use a set of library versions tested by the library team, without inheriting that team's Maven Compiler Plugin configuration. What should they use?

**Answer:** Use a BOM in `<dependencyManagement>`. A BOM imports a set of dependency versions without requiring consumers to inherit the full build configuration.

**Exercise 4.** A library is published with a child POM referencing `com.example.build:platform-parent:1.0.0`. External consumers download the library from Maven Central but fail to download the parent. Can you publish only the child JAR?

**Answer:** Not enough. Maven needs to resolve the parent POM to construct the effective model. Publish the parent POM with the exact GAV to a consumer-accessible repository or verify the published POM has been processed to no longer reference an unresolvable parent.

**Exercise 5.** A POM both has `<modules>` and is declared by child modules in `<parent>`. What roles is that POM playing?

**Answer:** It acts as both an aggregator coordinating the reactor and a parent providing inherited configuration. Both roles remain implemented by two separate mechanisms.

## 12. Pre-Release POM Preparation Workflow

1. **Identify POM roles.** Explicitly record which POM is parent, aggregator, and BOM; one POM can play multiple roles, but never rely on combined roles to infer a different mechanism.
2. **Verify inheritance relationships.** Confirm parent coordinates, `relativePath`, inherited configurations, and that the parent POM is resolvable by consumers if child POMs still reference it.
3. **Verify the reactor.** Confirm modules in `<modules>` exist, build in dependency order, and do not confuse aggregation with inheritance.
4. **Verify the BOM.** Ensure the BOM manages only intentional versions, consumers import the right coordinates, and still declare the dependencies they intend to use.
5. **Inspect effective POM and dependency tree.** Run `help:effective-pom` and `dependency:tree` to confirm final versions, plugins, parent, and dependencies.
6. **Inspect the published POM.** Cross-check public metadata, parent references, dependency scopes, and version management entries in the actual POM artifact.
7. **Complete the release workflow.** Once the POM and artifacts are accurate, proceed with signing, uploading, and verifying the release per the Maven Central workflow.

Parent POM answers **what a child project inherits**, Aggregator POM answers **which modules are built together**, and BOM answers **which versions dependencies should use**. Clearly separating these three roles keeps multi-module project structures maintainable and enables Maven Central consumers to resolve POMs and dependencies cleanly.
