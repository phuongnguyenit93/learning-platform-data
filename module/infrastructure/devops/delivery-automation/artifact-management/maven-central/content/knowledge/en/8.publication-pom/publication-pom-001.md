# Declaring Coordinates and Packaging Matching the Released Component

When releasing a JVM library to Maven Central, two decisions in the POM determine what component users will find and receive: **Maven coordinates (GAV)** and **packaging type (packaging)**. GAV specifies the group, artifact name, and version; packaging describes the type of product the build creates and the Maven steps run to produce it.

If GAV does not match the namespace, version, or repository path, consumers cannot resolve the right artifact. If packaging does not reflect the actual component, Maven may run the wrong lifecycle, produce the wrong file type, or publish a POM/JAR for the wrong purpose. A project can build successfully on the author's machine yet still publish wrong coordinates or a bundle missing components.

This lesson belongs to the **Publication POM** chapter of the JVM library lifecycle management service: GAV identification, namespace verification, POM preparation, artifact signing, and release verification. The focus is on declaring coordinates and packaging appropriate for what consumers will download.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of `groupId`, `artifactId`, and `version`.
2. Choose stable GAV coordinates matching the verified namespace and the project's version policy.
3. Calculate the artifact path according to the Maven Repository Layout and read release filenames.
4. Explain how `<packaging>` affects the build output and lifecycle bindings.
5. Choose appropriate packaging for a JAR library, parent/aggregator POM, BOM, and Maven plugin.
6. Distinguish project packaging from dependency `<type>` and `<classifier>`.
7. Inspect the effective POM, build output files, and bundle contents before publishing to the Central Publisher Portal.

## 2. GAV Is the Address of an Artifact Version

A Maven coordinate is typically written in the form:

```text
groupId:artifactId:version
com.example.platform:telemetry-core:1.4.0
```

| Component | Meaning | Example | Design decision |
| --- | --- | --- | --- |
| `groupId` | Publishing group or namespace | `com.example.platform` | Choose a namespace portion the organization/account is authorized to use |
| `artifactId` | Component name within the group | `telemetry-core` | Use a short, stable name describing the module's role |
| `version` | Specific version of the component | `1.4.0` | Reflect change scope and follow the release policy |

GAV answers three questions: who publishes it, which component it is, and which version it is. It does not by itself describe the source code, license, API, JAR contents, or signatures. That information requires separate metadata and evidence.

For example, two modules belonging to the same organization can have GAVs:

```text
com.example.platform:telemetry-core:1.4.0
com.example.platform:telemetry-json:1.4.0
```

They share the same `groupId` and `version` but have two different `artifactId`s, because they have different responsibilities and dependency graphs.

### 2.1. Choosing a groupId Matching the Namespace

`groupId` is usually based on a reverse domain name; for example, the owner of `example.com` can use the `com.example` namespace. An account or organization on a source code hosting platform may be granted a dedicated namespace, such as `io.github.examplepublisher`, according to the corresponding verification mechanism of the Central Publisher Portal.

Before choosing a groupId:

- Verify that the namespace is declared and verified in the Central Publisher Portal.
- Ensure the POM's `groupId` falls within the scope the publisher is authorized to release.
- Keep naming consistent across modules so consumers recognize the same ecosystem.
- Do not choose a groupId just because it does not appear in search results; the absence of an artifact does not prove you have the right to publish to that namespace.

**Namespace and groupId are closely related but are not always the same business concept.** The Portal verifies namespace ownership; coordinates in the POM use groupId to identify the artifact. When registering, follow the mapping rules and verification status displayed by the Portal.

### 2.2. Choosing a Stable artifactId

ArtifactId identifies a specific module within a group. Use lowercase letters, hyphens to separate words, and keep the name consistent across versions:

- `telemetry-core`: shared API/core.
- `telemetry-json`: JSON integration.
- `telemetry-spring-boot-starter`: Spring Boot integration module.
- `telemetry-maven-plugin`: plugin running in Maven.

Avoid embedding the version in the artifactId, such as `telemetry-core-v1`, when the version is already represented in the `<version>` field. Changing the artifactId creates a different coordinate and forces consumers to change their dependency declarations.

### 2.3. Choosing a Release Version

Version should follow a policy that can be explained to consumers. Semantic Versioning is a common convention:

- MAJOR: incompatible API/behavior changes.
- MINOR: backward-compatible functionality additions.
- PATCH: backward-compatible bug fixes.

For example, `1.4.0` → `1.4.1` for a bug fix, if the project policy uses SemVer. Maven does not force every version to follow SemVer; Maven has its own version string comparison rules.

The Central Repository is for releases and does not accept versions ending in `-SNAPSHOT` under current publishing policy. `1.4.0-SNAPSHOT` is suitable for development in a snapshot repository; when publishing a release, choose a concrete version such as `1.4.0`. A published release is immutable, so modifying its contents requires creating a new version.

## 3. GAV in the POM and Inheritance Mechanism

A minimal POM for a JAR library can start as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
```

`<modelVersion>4.0.0</modelVersion>` is the POM model version. The three GAV fields at the project level identify the coordinates. `<packaging>jar</packaging>` tells Maven the project will produce a JAR and use the corresponding lifecycle bindings.

If `<packaging>` is omitted, Maven defaults to `jar`. When publishing, explicitly declare any packaging other than the default so reviewers clearly see the component type. For the default JAR, this field can be omitted, though declaring it explicitly also helps avoid confusion when the project structure changes.

### 3.1. Inheriting groupId and version from a Parent

In a multi-module project, a child module can inherit `groupId` and `version` from a parent:

```xml
<!-- parent pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-parent</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>telemetry-core</module>
    <module>telemetry-json</module>
  </modules>
</project>
```

Child module POM:

```xml
<!-- telemetry-core/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>com.example.platform</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.4.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>

  <artifactId>telemetry-core</artifactId>
  <packaging>jar</packaging>
</project>
```

The child module has the effective GAV:

```text
com.example.platform:telemetry-core:1.4.0
```

`groupId` and `version` are inherited; the child module's `artifactId` must be declared. When releasing, inspect the **effective POM** to confirm the final coordinates rather than reading only the first few lines of the source POM.

### 3.2. Parent and Aggregator Are Not Synonymous

A POM can act as a parent for child modules to inherit configuration, and/or as an aggregator to group modules in the same reactor via `<modules>`. These two concepts are independent:

- Parent relationship uses `<parent>` in the child POM.
- Aggregation uses `<modules>` in the root POM so Maven builds multiple modules in a single reactor.
- A POM can do both, but it is not required.
- If a child artifact's POM references a published parent, consumers must be able to resolve that parent POM. Therefore, the parent POM must be published with the exact coordinate and version, unless the project intentionally uses another POM packaging approach.

## 4. How Are Coordinates Mapped to Repository Paths?

The Maven Repository Layout translates coordinates into file paths. The common rule:

```text
<repository>/
  <groupId with dots replaced by slashes>/
    <artifactId>/
      <version>/
        <artifactId>-<version>[-<classifier>].<extension>
```

For GAV `com.example.platform:telemetry-core:1.4.0`, the release directory is:

```text
com/example/platform/telemetry-core/1.4.0/
```

Common files found in this directory:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
...
```

The project POM has extension `pom`. The main artifact of a JAR project has extension `jar`. Sources and Javadoc are attached artifacts using classifiers `sources` and `javadoc`. Signatures and checksums have the corresponding suffixes.

Naming formula:

```text
<artifactId>-<version>.<extension>
<artifactId>-<version>-<classifier>.<extension>
```

Example:

```text
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom
```

**Key point:** packaging does not appear as part of GAV. Packaging affects the main artifact and lifecycle; extension/classifier describe the specific file stored in the repository. Therefore, do not insert `jar` into the coordinate like `com.example.platform:telemetry-core:jar:1.4.0` and call it GAV. Some Maven output displays packaging in the middle for readability, but standard GAV remains groupId, artifactId, and version.

## 5. What Is Packaging and What Does It Control?

`<packaging>` is a project-level field in the POM. It describes the type of artifact the project produces and helps Maven select the appropriate lifecycle mapping. Each packaging has plugin goals bound to default phases.

| Packaging | Typical output artifact | Purpose |
| --- | --- | --- |
| `jar` | JAR | Java/JVM library or classpath-run application |
| `pom` | POM | Parent POM, aggregator POM, BOM, or metadata-only project |
| `maven-plugin` | Plugin JAR with plugin descriptor | Plugin extending Maven functionality |
| `war` | WAR | Web application deployed to a servlet container |
| `ear` | EAR | Enterprise application package containing component modules |
| `ejb` | EJB JAR | Enterprise JavaBeans component in an appropriate system |
| `rar` | RAR | Resource adapter archive |
| Custom packaging | Per provided extension/lifecycle mapping | Custom artifact type defined by a plugin or build extension |

Maven core currently documents common packagings such as `pom`, `jar`, `maven-plugin`, `ejb`, `war`, `ear`, and `rar`. Other types can be provided by plugins/build extensions. Do not pick a packaging name just because it sounds right; Maven must have an appropriate lifecycle mapping and artifact handler to know how to build and name the file.

### 5.1. Packaging jar

`jar` is the default and most common packaging for JVM libraries. The lifecycle typically binds goals such as:

| Phase | Commonly bound goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

Therefore `mvn package` produces the main JAR in the `target/` directory. For publishing a regular Java library, `jar` is usually the right choice.

Example:

```xml
<groupId>com.example.platform</groupId>
<artifactId>telemetry-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Do not use `pom` packaging simply because a POM is easier to create. If the component actually contains bytecode that consumers need to use, the main artifact must be an appropriate JAR.

### 5.2. Packaging pom

`pom` is used when the primary product is POM metadata, not a runtime JAR. Typical cases:

- Parent POM sharing compiler, plugin, properties, and dependency management configuration.
- Aggregator POM grouping modules via `<modules>`.
- BOM defining a set of tested versions in `<dependencyManagement>`.
- A POM that only describes a component or relationship without packaging code.

Packaging `pom` does not produce a class JAR containing code. Its lifecycle does not run compile/test/package steps like a `jar` project; the install/deploy phases can still install and publish the POM.

**Parent, aggregator, and BOM are roles of a POM, not three different packaging values.** All three typically use `<packaging>pom</packaging>`, but their structure and how consumers use them differ.

### 5.3. Packaging maven-plugin

If the published component is a Maven plugin, use `maven-plugin` packaging so Maven applies the lifecycle binding that generates the plugin descriptor alongside the plugin JAR.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.build</groupId>
  <artifactId>quality-check-maven-plugin</artifactId>
  <version>1.0.0</version>
  <packaging>maven-plugin</packaging>

  <name>Quality Check Maven Plugin</name>
  <description>Example Maven plugin for project checks</description>
  <url>https://example.com/quality-check-maven-plugin</url>

  <dependencies>
    <dependency>
      <groupId>org.apache.maven</groupId>
      <artifactId>maven-plugin-api</artifactId>
      <version>3.9.9</version>
      <scope>provided</scope>
    </dependency>
  </dependencies>
</project>
```

This example only illustrates packaging and the Maven API dependency; an actual plugin needs to declare goals/mojos, annotations or descriptors, plugin tools configuration, and tests using the plugin testing harness. Packaging `maven-plugin` is not an alternative to `jar` for an ordinary Java library.

### 5.4. Packaging war, ear, and Other Types

`war`, `ear`, `ejb`, and `rar` describe components serving specific Java enterprise/web deployment styles. If the intended deliverable is a WAR web application, declare `war` so the lifecycle packages the proper structure. If the product is a library whose classes are directly imported by other applications, it should normally be a JAR, not a WAR just because the project contains a servlet.

A custom packaging only works when the build has a plugin/extension providing the lifecycle mapping and artifact creation logic. When using an uncommon packaging, you must verify that the plugin is present in the CI environment, the actual file is produced, the artifact handler resolves the right extension, and Central accepts the bundle.

## 6. How Do Packaging, Dependency Type, and Classifier Differ?

These three terms are easily confused because all of them affect artifact filenames, but they live in different places:

| Attribute | Where is it? | Role |
| --- | --- | --- |
| `<packaging>` | Project POM | Type of artifact the project creates and lifecycle mapping |
| `<type>` | A dependency declaration | Type of artifact the project is requesting; mapped by an artifact handler to an extension and sometimes a classifier |
| `<classifier>` | A dependency declaration or attached artifact | Distinguishes another variant of the same GAV, e.g., sources, javadoc, tests |

For example, a project with `jar` packaging creates the main artifact:

```xml
<packaging>jar</packaging>
```

A consumer declares a regular JAR dependency:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

`<type>jar</type>` is the default, so it does not need to be written. When a consumer needs an attached artifact, such as a JAR containing test utilities:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

Type `test-jar` is mapped by the Maven artifact handler to extension `jar` and classifier `tests`. It can be written explicitly:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <classifier>tests</classifier>
  <type>jar</type>
  <scope>test</scope>
</dependency>
```

Both representations can be equivalent when Maven's artifact handler maps `test-jar` as above. When you need to understand the exact file Maven resolves, check the type handler rather than assuming `type` is always the file extension.

### 6.1. Sources and Javadoc Are Classifiers

Source and Javadoc JARs are typically attached artifacts for the same GAV:

```text
com.example.platform:telemetry-core:1.4.0
  main artifact: telemetry-core-1.4.0.jar
  classifier=sources: telemetry-core-1.4.0-sources.jar
  classifier=javadoc: telemetry-core-1.4.0-javadoc.jar
```

They do not require the project to change packaging from `jar` to `sources` or `javadoc`. The Maven Source Plugin and Maven Javadoc Plugin create attached JARs, typically through the release lifecycle.

## 7. Choosing the Right Packaging Based on the Actual Deliverable

| Component to publish | Example GAV | Packaging to choose | Consumer usage |
| --- | --- | --- | --- |
| Java API library | `com.example:telemetry-core:1.4.0` | `jar` | Add dependency and import classes |
| JSON integration module | `com.example:telemetry-json:1.4.0` | `jar` | Add module when JSON functionality is needed |
| Parent POM | `com.example:telemetry-parent:1.4.0` | `pom` | Declare `<parent>` |
| Version management BOM | `com.example:telemetry-bom:1.4.0` | `pom` | Import in `dependencyManagement` |
| Project aggregator | `com.example:telemetry-reactor:1.4.0` | `pom` | Typically used in multi-module build/release |
| Maven plugin | `com.example.build:quality-check-maven-plugin:1.0.0` | `maven-plugin` | Declare in `<build><plugins>` |
| Web application | `com.example:admin-console:1.0.0` | `war` | Deploy into an appropriate web environment |

Do not choose packaging based on how the product is colloquially named. Identify the artifact the consumer needs to download: a JAR containing classes, a POM managing versions, a Maven plugin, a deployable WAR, or another type.

### 7.1. BOM Example

A BOM uses `pom` packaging and centralizes version management:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-bom</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>telemetry-json</artifactId>
        <version>1.4.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
```

Consumer imports the BOM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>telemetry-core</artifactId>
  </dependency>
</dependencies>
```

A BOM does not pull `telemetry-core` onto the classpath merely because it appears in `dependencyManagement`. It provides the version for the dependency when the consumer declares that module. Therefore, a BOM is an independent POM artifact that needs a GAV and must be published so consumers can resolve it.

### 7.2. Parent POM and BOM Can Be Combined but Have Different Goals

A parent POM typically shares plugin configuration, properties, repositories, compiler settings, dependency management, and build rules. A BOM focuses on dependency version management and is imported via `type=pom`, `scope=import`.

A POM can act as both a parent and have `dependencyManagement` like a BOM, but it should be named and documented clearly so consumers understand how to use it. If a lightweight BOM is needed across multiple build systems, separating the BOM artifact from the internal build parent usually reduces unnecessary inherited configuration.

## 8. The Publication POM Must Be Aligned with GAV and Packaging

A POM with valid coordinates is still not enough to publish to Maven Central. Users need metadata to understand the component, license, developers, and source repository. The example below extends the `telemetry-core` JAR POM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <name>Telemetry Core</name>
  <description>Core APIs for application telemetry</description>
  <url>https://example.com/telemetry</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>

  <developers>
    <developer>
      <id>examplepublisher</id>
      <name>Example Platform Team</name>
      <url>https://example.com/team</url>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/examplepublisher/telemetry.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/examplepublisher/telemetry.git</developerConnection>
    <url>https://github.com/examplepublisher/telemetry</url>
    <tag>telemetry-core-1.4.0</tag>
  </scm>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
```

The name, URL, license, developers, and SCM information in the example are fictional data. When applying this in practice, replace them with real information, and especially never declare a license that the project does not have the right to use.

### 8.1. Points That Must Match

| Check | POM | Artifact/release |
| --- | --- | --- |
| Group | `groupId` | Namespace and group directory in the repository |
| Module name | `artifactId` | Artifact filename prefix |
| Version | `version` | Version directory and filename suffix |
| Product type | `packaging` | Extension/type of the main built artifact |
| Parent | `parent` | Parent POM resolvable by coordinates and version |
| SCM tag | `scm/tag` | Git tag pointing to the source used for the release |
| Sources/Javadoc | Plugin/attached artifacts | Files with the corresponding classifiers |
| POM metadata | `name`, `description`, `url`, `licenses`, `developers`, `scm` | POM published for consumers |

Do not use inconsistent coordinates across the POM, Git tag, release notes, and bundle. A release may contain multiple modules, but each module has its own GAV and appropriate packaging.

## 9. Checking Coordinates and Packaging Before Publishing

First verify how the POM is read by Maven and inspect its effective values:

```bash
mvn -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -q help:evaluate -Dexpression=project.packaging -DforceStdout
```

Generate the effective POM to inspect fields inherited from the parent and profile configurations:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Verify the project structure and generated files:

```bash
mvn -B clean verify
mvn -B package
```

For `jar` packaging, inspect the main JAR:

```bash
jar tf target/telemetry-core-1.4.0.jar
```

Confirm the JAR contains the expected classes/resources. For `pom`, verify the installed/packaged POM and that `dependencyManagement` or `modules` are correct. For `maven-plugin`, verify the plugin descriptor is generated and the goal can be recognized by Maven. For `war`, inspect the web archive contents according to the deployment structure.

Once plugins for sources/Javadoc and signing are configured, check the expected release files in the output/staging directory:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar
telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
telemetry-core-1.4.0-sources.jar.asc
telemetry-core-1.4.0-javadoc.jar.asc
```

The list above illustrates a typical JAR library. A BOM/parent with `pom` packaging has the POM as its main artifact and is exempt from the sources/Javadoc JAR requirement under current Central guidelines. For packagings other than `pom`, check the sources/Javadoc requirements for the actual component; do not assume every archive type is exempt.

### 9.1. Consumer Verification

A valuable check is creating a separate Maven project, declaring only the release GAV, and checking whether Maven resolves the right artifact type. For a JAR library:

```xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Run:

```bash
mvn dependency:tree
mvn test
```

If the artifact is a BOM, try importing it in `dependencyManagement`. If the artifact is a Maven plugin, declare it in `build/plugins` and invoke the plugin's goal. Consumer testing helps catch coordinate, packaging, and metadata errors that a single publisher-side build command can miss.

## 10. Common Declaration Mistakes

| Mistake | Symptom | Resolution |
| --- | --- | --- |
| Wrong groupId/namespace | Portal rejects authorization or consumers cannot find expected coordinates | Verify the namespace and compare against the effective POM |
| Wrong artifactId | Consumers declare the documented name while the repository contains a different name | Finalize module names before publishing and check filenames |
| Version still has `-SNAPSHOT` | Central rejects the release | Use a concrete release version and corresponding tag |
| Child POM cannot resolve parent | Consumer downloads the JAR but Maven cannot construct the effective POM | Publish the parent POM before/within the same bundle and confirm parent GAV |
| Using `pom` for a library with bytecode | No main JAR for consumers to import classes from | Choose `jar` or the packaging matching the product |
| Using `jar` for a metadata-only BOM | Maven runs the JAR lifecycle even though the project has no code/main artifact for its purpose | Switch to `pom` and declare `dependencyManagement` |
| Confusing packaging with dependency type | Declaring `<packaging>test-jar</packaging>` or thinking classifier changes packaging | Use packaging on the project, and type/classifier on dependencies |
| Using custom packaging without an extension | Maven cannot find the lifecycle mapping or fails to create the right file | Declare the build extension/plugin providing the packaging and pin its version |
| Output file does not match POM | Bundle is missing the main artifact or has the wrong extension | Check lifecycle bindings, plugin output, and staging directory |
| Only JAR present, missing POM/sources/Javadoc/signature | Portal validation fails or consumers lack metadata | Complete the bundle according to Central requirements for the packaging type |

## 11. Hands-On Exercise: Choosing GAV and Packaging for Four Components

A team developing the `event-stream` ecosystem has the following components:

| Component | Content | Release goal |
| --- | --- | --- |
| Core API | Shared Java classes with public API | Consumers add as a dependency to compile/run |
| JSON adapter | Module converting objects to JSON | Consumers add only when using JSON features |
| Version catalog | Set of versions for Core and JSON adapter | Consumers import to manage versions consistently |
| Build checker | Plugin checking Maven configuration | Consumers declare in build plugins |

Design GAV coordinates for each component under the fictional namespace `io.github.examplepublisher`, version `2.0.0`. Choose the packaging and explain:

1. Why should Core API and JSON adapter be two separate JARs?
2. Why does the version catalog use `pom` packaging and not produce a JAR?
3. Why does the build checker need `maven-plugin` packaging?
4. Which GAVs do consumers declare in `<dependencies>`, which GAV goes in `<dependencyManagement>`, and which GAV goes in `<build><plugins>`?
5. If Core API's POM inherits from a parent POM, what additional artifact must be published for consumers to resolve the POM?
6. Which files are required in Central's bundle for a JAR library, and which artifact type is exempt from sources/Javadoc under current guidelines?

**Suggested solution:**

| Component | Suggested GAV | Packaging | How consumers use it |
| --- | --- | --- | --- |
| Core API | `io.github.examplepublisher:event-stream-core:2.0.0` | `jar` | `<dependencies>` |
| JSON adapter | `io.github.examplepublisher:event-stream-json:2.0.0` | `jar` | `<dependencies>` when needed |
| Version catalog/BOM | `io.github.examplepublisher:event-stream-bom:2.0.0` | `pom` | `<dependencyManagement>` with type `pom`, scope `import` |
| Build checker | `io.github.examplepublisher:event-stream-maven-plugin:2.0.0` | `maven-plugin` | `<build><plugins>` |

If Core API has a parent POM `io.github.examplepublisher:event-stream-parent:2.0.0`, ensure the parent is resolvable in a repository accessible to consumers. For Central, the bundle should include the parent POM along with the child modules if child POMs reference it. A JAR library requires a POM, main JAR, sources/Javadoc JARs, signatures, and checksums per current requirements. `pom` packaging such as a BOM/parent is exempt from the sources/Javadoc JAR requirement; POM files still require metadata, signatures, and checksums.

## 12. Pre-Release Review Checklist

- [ ] `groupId` is within the verified publisher namespace.
- [ ] `artifactId` accurately describes the module and is stable.
- [ ] `version` is a concrete release, not ending in `-SNAPSHOT`.
- [ ] `packaging` reflects the actual artifact type.
- [ ] Parent, aggregator, and BOM have clear roles/structures.
- [ ] Consumer declarations use the right GAV and mechanism (`dependencies`, `dependencyManagement`, or `build/plugins`).
- [ ] `<type>` and `<classifier>` are used only for dependencies/attached artifacts for the right purpose.
- [ ] Effective POM has the expected coordinates after inheritance/profiles.
- [ ] Output files and Maven Repository Layout match GAV, extension, and classifier.
- [ ] POM has accurate project metadata, license, developers, and SCM.
- [ ] Bundle contains all required files for the packaging type, along with signatures/checksums.
- [ ] An independent consumer can resolve and use the artifact after publishing.

## 13. Official References

- [Apache Maven — Maven Coordinates and Packaging in POM Reference](https://maven.apache.org/pom.html): meaning of groupId, artifactId, version, packaging, classifier, and type.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): coordinate properties, GAV, classifier, and extension.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repositories/layout.html): how groupId/artifactId/version/classifier/extension map to file paths.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): packaging and default goals bound to lifecycle phases.
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/): coordinates, packaging, POM metadata, sources/Javadoc, signatures, and checksums.
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): how to configure the plugin, credentials, and bundle upload for validation.

The example namespaces `com.example.platform` and `io.github.examplepublisher` are for illustration only. When publishing in practice, replace them with a verified namespace and coordinates your organization is authorized to use. Content should be cross-checked against official documentation and the Maven/plugin versions pinned in your pipeline.
