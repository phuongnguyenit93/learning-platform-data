# Distinguishing a Build Aggregator POM from a Consumer-Facing BOM

## 1. Why are these two POM types easily confused?

In a multi-module JVM library, Maven usually has a root POM used to run the build for the entire reactor. When releasing the library, the team can also create a **BOM (Bill of Materials)** so users can select aligned versions of related modules and dependencies.

Both a build aggregator POM and a BOM typically have:

- Packaging set to `pom`.
- No bytecode JAR produced like a regular library module.
- Can be stored in a Maven repository and referenced by GAV coordinates.

Yet they solve two different needs:

- **Build aggregator POM (aggregator POM)** describes the modules belonging to a build. Maven uses it to build the reactor, determine ordering, and run the lifecycle across multiple projects.
- **Consumer-facing BOM** publishes a set of managed versions in `dependencyManagement`. Consumers import the BOM to use the library's dependencies without repeating versions in each declaration.

If the two POMs are treated as one, the team might accidentally publish the internal directory structure as a consumer contract, or think that importing a BOM automatically adds libraries to the classpath. Both lead to incorrect publishing and usage.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, clearly distinguishing POM roles helps organize GAVs, parent relationships, modules, and BOMs before packaging, signing, and publishing to Maven Central.

### Learning objectives

After this lesson, learners can:

1. Explain the roles of an aggregator POM, parent POM, and consumer BOM.
2. Distinguish project aggregation from project inheritance.
3. Describe how the Maven Reactor collects and orders modules.
4. Create a BOM with `dependencyManagement` and import a BOM in a consumer.
5. Determine which POMs must be published so consumers can resolve artifacts.
6. Inspect the effective POM and dependency tree to detect unexpectedly managed versions.

## 2. Three POM roles to distinguish

| POM type | Question it answers | Primary mechanism | Who uses it? |
| --- | --- | --- | --- |
| **Aggregator POM** | Which projects are built together? | `<modules>` and Maven Reactor | Development team/build pipeline |
| **Parent POM** | Which configuration do child projects inherit? | `<parent>` in child POM | Child modules and possibly consumers if parent is published |
| **BOM POM** | Which version should dependencies use? | `<dependencyManagement>` and `scope=import` | Library users |

A single POM can serve multiple roles. For example, a root POM may declare `<modules>` and also be referenced by modules in `<parent>`; in that case it is both an aggregator and a parent. However, **Maven does not automatically turn an aggregator into a parent** just because that POM has `<modules>`. Child modules must declare the `<parent>` relationship separately.

A BOM can also sit inside a multi-module build and be listed by the aggregator as a module. In that case, the BOM remains a POM artifact whose responsibility is managing dependency versions for consumers; being in the reactor simply helps the team build/release it alongside other modules.

## 3. Aggregator POM: organizing the Maven Reactor

An aggregator POM typically has `pom` packaging and lists module paths in the `<modules>` section.

Example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.build</groupId>
    <artifactId>acme-build</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-parent</module>
        <module>acme-core</module>
        <module>acme-http</module>
        <module>acme-bom</module>
    </modules>
</project>
~~~

When running Maven in the directory containing this POM, the Maven Reactor:

1. Collects the projects declared in the reactor.
2. Analyzes dependency relationships and related project relationships.
3. Sorts the build order so required projects are built before projects that depend on them.
4. Runs the requested goals/lifecycle phases on the selected projects.

Example command:

~~~bash
mvn clean verify
~~~

This command runs the lifecycle across the projects in the reactor. If the `acme-http` module depends on `acme-core`, Maven orders `acme-core` before `acme-http` based on the dependency relationship; teams should not rely on directory name ordering for coordination.

You can select one module and the modules it requires:

~~~bash
mvn -pl acme-http -am verify
~~~

`-pl` selects the project; `-am` instructs Maven to additionally build the required projects in the reactor. These options are useful when developing or checking a specific module in a large repository.

### An aggregator does not create dependencies automatically

Declaring:

~~~xml
<modules>
    <module>acme-core</module>
    <module>acme-http</module>
</modules>
~~~

only states that the two projects are managed in the same reactor. It does not mean `acme-http` automatically depends on `acme-core`. To use core classes/APIs, the `acme-http` POM must still declare the corresponding dependency in `<dependencies>`.

Similarly, declaring `<modules>` does not cause child modules to inherit properties, plugins, or dependencyManagement. To inherit, child modules must declare `<parent>`.

## 4. Parent POM: sharing configuration via inheritance

A parent POM helps multiple projects share settings such as:

- Properties and Java release level.
- `dependencyManagement` to manage dependency versions.
- `pluginManagement` to manage plugin versions/configuration.
- License, developers, SCM, and common metadata.
- Shared build configuration when genuinely needed.

A child POM declares its parent by GAV:

~~~xml
<parent>
    <groupId>com.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>2.4.0</version>
    <relativePath>../platform-parent/pom.xml</relativePath>
</parent>
~~~

The child POM can then inherit `groupId` and `version` if not redeclared, along with configuration sections for which Maven supports inheritance.

### Inheritance differs from aggregation

| Relationship | Which POM declares it? | Syntax | Result |
| --- | --- | --- | --- |
| Aggregation | Root POM | `<modules>` | Root POM knows which projects to build together |
| Inheritance | Child POM | `<parent>` | Child POM inherits configuration from parent |

A repository can use:

- A POM that only aggregates, without acting as a parent.
- A parent POM referenced by multiple projects, without aggregating them itself.
- A POM that both aggregates and acts as a parent.

Maven documentation clearly distinguishes these two relationships: aggregation is declared from the root POM pointing toward modules, whereas inheritance is declared from the child POM pointing toward the parent.

### Should a Parent POM contain direct dependencies?

If a dependency is declared in `<dependencies>` of a parent, that dependency may be inherited as a dependency of child modules. This can cause every module to pull in a library even if they do not need it.

Normally, a parent POM should use `dependencyManagement` to manage default versions and metadata; whichever module actually needs a dependency declares it in `<dependencies>`. Similarly, use `pluginManagement` to manage plugin versions/configuration, then activate plugins in the required projects.

## 5. BOM: publishing dependency versions for consumers

A BOM is a POM dedicated to dependency management. A BOM typically uses `pom` packaging and declares the dependency list inside `<dependencyManagement>`.

Example BOM for the Acme library suite:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme</groupId>
    <artifactId>acme-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <properties>
        <acme.version>2.4.0</acme.version>
        <jackson.version>2.18.2</jackson.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.fasterxml.jackson.core</groupId>
                <artifactId>jackson-databind</artifactId>
                <version>${jackson.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

In this example:

- `acme-bom` is an independent POM artifact with GAV `com.acme:acme-bom:2.4.0`.
- The BOM manages versions for `acme-core`, `acme-http`, and `jackson-databind`.
- The BOM does not automatically add these three dependencies to the consumer's classpath.
- Consumers must still declare the dependencies their application actually uses.

`dependencyManagement` defines the version/metadata applied when a dependency is declared or appears in the dependency graph. It is not equivalent to `<dependencies>`.

## 6. How does a consumer import a BOM?

A consumer imports a BOM in `dependencyManagement` using a dependency with:

- `type` as `pom`.
- `scope` as `import`.

Example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.customer</groupId>
    <artifactId>billing-service</artifactId>
    <version>1.0.0</version>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-bom</artifactId>
                <version>2.4.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-http</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The consumer has declared the BOM version as `2.4.0`. The two Acme dependencies do not need to declare versions because Maven retrieves the managed versions from the BOM.

If `<dependencies>` is omitted altogether, importing the BOM does not cause `acme-core` or `acme-http` to appear on the classpath automatically. This is the most important difference between dependency management and dependency declaration.

`scope=import` is only supported for dependencies with `type=pom` inside `dependencyManagement`. When importing, Maven replaces that declaration with the list of dependencies managed in the BOM's effective `dependencyManagement`.

## 7. A BOM is not a Parent POM

A consumer can import a BOM without inheriting the library's parent. This is a major advantage when the consumer project already has its own parent POM.

| Aspect | Parent POM | Imported BOM |
| --- | --- | --- |
| How used | Declared in `<parent>` | Declared in `<dependencyManagement>` |
| Maven relationship | Inheritance | Import dependency management |
| Properties | Can be inherited | Not imported as consumer properties |
| `pluginManagement` | Can be inherited | Not imported |
| Build/plugins | Can inherit related POM configurations | Not imported |
| Dependency versions | Can be provided via `dependencyManagement` | Provided via managed dependencies list |
| Direct dependencies | Dependencies in parent can be inherited | Does not automatically add dependencies to consumer |
| Suited for | Projects in the same organization/same build standard | Library users wanting aligned versions |

Importing a BOM only brings managed dependencies into the consumer POM's dependency management. It does not cause the consumer to inherit properties, build plugins, plugin executions, or arbitrary metadata from the BOM.

Therefore:

- Use a parent POM when projects need to share Maven configuration.
- Use a BOM when consumers only need a set of compatible dependency versions.
- A consumer can have its own parent and import BOMs from multiple libraries.

## 8. A sample repository with separate aggregator, parent, and BOM

To avoid mixing responsibilities, a repository can be organized as follows:

~~~text
acme-platform/
├── pom.xml                 # Aggregator POM: only coordinates the reactor
├── platform-parent/
│   └── pom.xml             # Parent POM: shared configuration, published
├── acme-core/
│   └── pom.xml             # JAR library
├── acme-http/
│   └── pom.xml             # JAR library, depends on acme-core
└── acme-bom/
    └── pom.xml             # BOM for consumers
~~~

Aggregator `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.build</groupId>
    <artifactId>acme-platform-build</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-parent</module>
        <module>acme-core</module>
        <module>acme-http</module>
        <module>acme-bom</module>
    </modules>
</project>
~~~

Parent `platform-parent/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <acme.version>2.4.0</acme.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${acme.version}</version>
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
~~~

POM `acme-core`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-core</artifactId>
    <packaging>jar</packaging>
</project>
~~~

POM `acme-http`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-http</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The `acme-bom` POM can inherit from the parent to share version properties, but remember that consumers importing the BOM will have to resolve the BOM's parent POM. Therefore, if the BOM references `acme-parent`, that parent must also be published and downloadable from a public repository:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-bom</artifactId>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${project.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

If you do not want the BOM to depend on a published parent POM, you can make the BOM standalone and declare the necessary properties/managed dependencies directly. What matters is that every parent referenced from a published POM must be resolvable by consumers.

## 9. Which POMs must be published to Maven Central?

Not every POM in a repository has the same distribution purpose.

| Artifact | Needs to be published? | Reason |
| --- | --- | --- |
| JAR `acme-core` | Yes | Consumers declare the dependency directly or via the BOM |
| JAR `acme-http` | Yes | Consumers declare the dependency directly or via the BOM |
| Parent POM `acme-parent` | Yes if published module POMs reference it | Maven needs the parent to build the effective model when reading the artifact's POM |
| BOM `acme-bom` | Yes if consumers are expected to import the BOM | Consumers need to download the BOM to manage versions |
| Build aggregator `acme-platform-build` | Only when intentionally distributed or used as a parent | If it only coordinates internal builds, it is not part of the consumer contract |

A POM with `packaging=pom` is still a Maven artifact with GAV coordinates and can be published. It does not produce a primary JAR like a `packaging=jar` project. Do not create an empty JAR just to make a parent/BOM look like a library; follow the publishing requirements that apply to POM artifacts.

### Why must the parent POM be present?

The POM of `acme-core` contains a `<parent>` element referencing `com.acme:acme-parent:2.4.0`. When a consumer downloads the `acme-core` POM, Maven needs to resolve the parent to build the effective POM. If the parent exists only in the producer's workspace and is not published, consumers may hit an unresolvable parent POM error.

Similarly, if `acme-bom` inherits from `acme-parent`, consumers importing the BOM also need to resolve the BOM's parent. Thus, checking the parent chain is part of the release checklist.

### Does a build aggregator necessarily have to be published?

Not necessarily. If the root POM only has `<modules>` to run the reactor and is not referenced as a parent by child modules, consumers do not need it to use the JARs/BOM. However, if the release job deploys the entire reactor, you must decide explicitly whether the aggregator POM is included in the deployment bundle; you should not accidentally create an extra public artifact without purpose.

## 10. How does a BOM manage direct and transitive dependencies?

`dependencyManagement` can supply versions for directly declared dependencies that omit a version, while also controlling the versions of certain dependencies appearing indirectly in the dependency graph.

Example BOM managing:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Consumer only declares the dependency when needed:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
~~~

Maven applies the version managed by the BOM. If the consumer declares a version directly on the dependency, that version is used for the direct dependency instead of the managed default. Therefore, to benefit from the BOM, avoid repeating versions unless intentionally overriding.

### Multiple BOMs imported together

A consumer can import multiple BOMs in `dependencyManagement`. If the same dependency appears in multiple BOMs, import order matters: according to examples in Maven documentation, the BOM declared earlier provides the version when the dependency is not directly managed in the current POM. Declarations in the current POM's `dependencyManagement` can override imported entries.

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.1</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If two BOMs manage the same dependency coordinates, inspect the effective POM to see the actual version. Avoid making consumers guess precedence; if a different version is needed, declare that entry explicitly in the consumer POM's `dependencyManagement`.

## 11. A BOM does not control consumer plugins

A BOM manages project dependencies. It does not replace a parent POM for managing:

- Maven Compiler Plugin.
- Surefire/Failsafe Plugin.
- Packaging, style checking, or code analysis plugins.
- Plugin executions and build configurations.
- Custom properties of the consumer project.

If an organization wants to share plugin versions, provide a parent POM or separate plugin configuration documentation. Importing a BOM does not turn `pluginManagement` inside the BOM into the consumer's `pluginManagement`.

Conversely, a consumer can import a BOM without inheriting the library provider's parent. This is what enables a BOM to work across many projects that have different parents.

## 12. Inspecting the effective POM and dependency tree

You should not just read the source POM files and assume Maven applied every version accurately. Print the effective POM to inspect the result after inheritance, profiles, and BOM imports:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

In `effective-pom.xml`, check:

- Whether the BOM import appears in the resulting dependency management.
- Whether the versions of `acme-core` and `acme-http` match the BOM.
- Whether the parent POM was resolved properly.
- Whether the current POM's dependencyManagement unexpectedly overrides the BOM.
- Whether any dependency/plugin version comes from a parent or another profile.

Inspect the dependency graph:

~~~bash
mvn dependency:tree
~~~

You can filter by group/artifact when the project is large:

~~~bash
mvn dependency:tree -Dincludes=com.acme
~~~

If a version is not as expected:

1. Check whether the dependency is declared directly or comes from a transitive dependency.
2. Check whether the consumer declared a version directly overriding the managed version.
3. Check the order of imported BOMs.
4. Check `dependencyManagement` in the parent and current POM.
5. Inspect the effective POM to determine the final version source.

The Maven Reactor also has its own rules: `dependencyManagement` and `pluginManagement` do not automatically determine module build order. Reactor ordering relies on initialized project relationships such as actual dependencies, parent module, plugins, or module declarations when no other rule applies.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `<modules>` makes child modules inherit from a parent | Modules lack expected properties/plugin config | Declare `<parent>` in each module needing inheritance |
| Thinking importing a BOM adds libraries automatically | Consumer has no dependencies on the classpath | Declare actual dependencies in `<dependencies>` |
| Using a BOM to share compiler/plugin config | Consumers do not receive expected pluginManagement | Use a parent POM or separate plugin configuration |
| Publishing a JAR while forgetting the referenced parent POM | Consumers cannot resolve the effective POM | Publish the parent POM and verify the parent chain |
| Publishing a BOM while forgetting the BOM's parent | Consumers cannot resolve the BOM model | Publish the parent or make the BOM standalone |
| Unintentionally making a build aggregator the parent | Consumers depend on a POM containing internal build structure | Separate the build aggregator from the published parent when needed |
| Importing multiple BOMs with overlapping versions without checking | Actual version differs from expected | Check import order and the effective POM |
| Writing versions on every dependency despite BOM management | Loses synchronization benefits; prone to drift | Omit versions on dependencies managed by the BOM |
| Putting dependencies in `<dependencies>` of parent just to manage versions | Every module may inherit unnecessary dependencies | Move them to `dependencyManagement` |
| Assuming `<modules>` order is always dependency order | Builds break easily when restructuring | Let Reactor sort by project relationships; declare real dependencies |

## 14. Workflow for releasing aggregator, parent, and BOM to Maven Central

When releasing a multi-module library suite, follow this sequence:

1. **Finalize GAVs and versions:** confirm versions for modules, parent, and BOM per the release policy.
2. **Verify parent chain:** every published POM must reference a publicly resolvable parent or use an appropriate standalone parent.
3. **Verify aggregator:** module list is accurate; no module to be released is omitted.
4. **Verify BOM:** all managed GAVs/versions exist in the planned release; the BOM does not accidentally declare SNAPSHOT versions.
5. **Build reactor:** run tests and verify from root; confirm module order and actual dependencies.
6. **Verify consumer:** create a test project that only imports the BOM, declares dependencies without versions, and compiles/tests.
7. **Package release:** generate POM/JAR/sources/Javadoc, sign and checksum artifacts as required; POM-only artifacts are handled per their packaging type.
8. **Upload and validation:** submit the deployment bundle, save the deployment ID, and read the validation result.
9. **Publish:** publish only after confirming the parent, JARs, and BOM are all properly included in the release.
10. **Post-publish verification:** use a clean consumer to resolve the BOM, parent, and modules from Maven Central.

### A single release can contain multiple GAVs

One deployment bundle can contain:

- Parent POM `com.acme:acme-parent:2.4.0`.
- Library JAR `com.acme:acme-core:2.4.0`.
- Library JAR `com.acme:acme-http:2.4.0`.
- BOM POM `com.acme:acme-bom:2.4.0`.

The artifacts still have separate GAVs and POMs. A bundle is the unit submitted to the Central Publisher Portal; it does not merge modules into a single JAR. Each coordinate and dependency relationship must be verified after publishing.

### Consumer smoke test after publishing

In a clean consumer project, import the BOM and declare the dependency:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>acme-http</artifactId>
    </dependency>
</dependencies>
~~~

Run:

~~~bash
mvn -U clean verify
~~~

Verify that `acme-http`, `acme-core`, and the parent POM resolve from the public repository; the dependency graph has the expected versions. The consumer test must run in an environment that does not rely on files installed from the producer's workspace.

## 15. Maven 4 and BOM packaging

In the common Maven 3.x POM model, a BOM typically declares:

~~~xml
<packaging>pom</packaging>
~~~

Current Maven documentation also describes `bom` packaging for the Maven 4 POM model with model version 4.1.0. During install/deploy, Maven 4 converts it into a standard POM form to maintain compatibility with Maven 3.x consumers. If you need to support multiple Maven versions or different build tools, do not switch `pom` to `bom` just because you see new syntax; verify the Maven version and compatibility requirements of your project first.

## 16. Self-check exercises

**Question 1.** Does a POM with `<modules>` automatically become the parent of those modules?

*Answer:* No. `<modules>` creates an aggregation relationship; modules that want to inherit must declare `<parent>`.

**Question 2.** What does the Maven Reactor do with projects listed by an aggregator?

*Answer:* Collects, sorts by project relationships, and builds the selected modules according to the lifecycle/goals.

**Question 3.** Does a BOM automatically add `acme-core` to the consumer's classpath?

*Answer:* No. A BOM manages versions; consumers must still declare dependencies in `<dependencies>`.

**Question 4.** Which two attributes does the BOM import syntax require?

*Answer:* `type=pom` and `scope=import`, placed inside `dependencyManagement`.

**Question 5.** A consumer already has its own parent POM. Can it use another library's BOM?

*Answer:* Yes. A BOM is imported into `dependencyManagement` and does not occupy the consumer's single parent POM slot.

**Question 6.** If a BOM inherits from a parent POM, does that parent need to be published?

*Answer:* Yes, if consumers need to resolve the published BOM. The parent must be downloadable from a public repository or configured repository.

**Question 7.** Does importing a BOM bring `pluginManagement` into the consumer?

*Answer:* No. A BOM import only brings the managed dependencies list; plugin configuration requires a parent POM or separate configuration.

**Question 8.** Two BOMs manage the same dependency with different versions. What needs to be checked?

*Answer:* The import order and `dependencyManagement` of the current POM; use the effective POM to confirm the actual version.

**Question 9.** Does a build aggregator necessarily have to be a public artifact on Maven Central?

*Answer:* No. Publish it only when intended for distribution or when consumers need to reference it, such as using it as a parent.

## 17. Official references

- Apache Maven — Introduction to the POM (Inheritance, Aggregation): https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Apache Maven — POM Reference (Packaging, Dependency Management, Aggregation): https://maven.apache.org/pom.html
- Apache Maven — Introduction to the Dependency Mechanism (Importing Dependencies, BOM POMs): https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Maven — Guide to Working with Multiple Modules (Reactor): https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Key takeaway:** An aggregator POM uses `<modules>` to organize the reactor build; a parent POM uses `<parent>` to share configuration through inheritance; a BOM uses `dependencyManagement` and `type=pom`/`scope=import` to manage versions for consumers. All of them can be POM artifacts, yet their purpose and audience differ. When publishing to Maven Central, publish every parent/BOM that consumers need to resolve, inspect the effective POM, and test a clean consumer before announcing the release.
