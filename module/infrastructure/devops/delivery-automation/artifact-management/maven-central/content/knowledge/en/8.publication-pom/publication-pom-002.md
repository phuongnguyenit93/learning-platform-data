# Providing Project Name, Description, and URL in the Publication POM

## 1. Why Does the POM Need to Clearly Introduce the Project?

A JVM library published to Maven Central is not consumed solely via its JAR file. Users also read the POM to understand what the module is, what purpose it serves, which project it belongs to, and where to find documentation. When a team locates an artifact via GAV, the name, description, and URL fields help them confirm they are looking at the right component before adding a dependency.

Imagine two artifacts with different coordinates that both have the display name `core`. If the POM lacks a project description and URL, readers will have difficulty distinguishing the functionality, scope, and maintenance source of each library. Conversely, a POM with clear metadata helps IDEs, artifact search pages, dependency management tools, and reviewers understand the context of the release.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, the POM is part of the JVM library distribution package. This lesson focuses on three fields:

- `name`: a human-readable name of the project or module.
- `description`: a short description of the component's functionality and scope.
- `url`: the address of the project's official homepage or landing page.

These three fields complement GAV; they do not replace GAV. `groupId`, `artifactId`, and `version` remain the coordinates tools use to identify the artifact; `name`, `description`, and `url` help humans recognize and learn about that artifact.

After this lesson, you will be able to fill out these three fields properly in the POM, choose a stable project URL, distinguish the project page from SCM URLs and repository URLs, inspect the metadata generated during the build, and verify the actual published POM.

## 2. The POM Is Metadata Accompanying the Artifact

A **POM** (*Project Object Model*) is an XML document describing a Maven project. In a library release, the POM is typically distributed alongside the JAR at the same GAV coordinates. For a fictional artifact:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.2.0
packaging:  jar
```

the typical Maven repository path contains:

```text
com/example/platform/report-core/1.2.0/
├── report-core-1.2.0.jar
├── report-core-1.2.0.pom
├── report-core-1.2.0-sources.jar
└── report-core-1.2.0-javadoc.jar
```

The domain names and coordinates `com.example.platform:report-core:1.2.0` in this lesson are fictional examples and do not imply that the artifact exists on Maven Central.

When Maven or Gradle resolves a dependency, the POM provides metadata such as dependencies, scopes, licenses, developers, and project information. When a person opens the POM, they can also see the module's name and description, homepage, source repository, or issue tracker if the publisher declared these fields.

```mermaid
flowchart LR
    A["Source + build configuration"] --> B["Maven produces artifact and POM"]
    B --> C["Verify POM metadata"]
    C --> D["Sign and package the release"]
    D --> E["Central Portal"]
    E --> F["Maven Central: JAR + POM"]
    F --> G["Consumer reads GAV and metadata"]
    G --> H["Select, integrate, and verify dependency"]
```

A POM is machine-parseable data, yet many fields are also aimed at humans. If the `name` field is an obscure internal code, `description` merely says “library”, and `url` points to an unrelated page, the artifact may still have valid GAV coordinates but will be very hard to evaluate and use.

## 3. The Three Fields: name, description, and url

A minimal POM snippet illustrating the three fields:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs for building and validating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>
</project>
```

The `example.com` domain is reserved for illustrative purposes. When publishing for real, replace it with a URL under the project's control whose content accurately reflects the library.

### 3.1. name: Human-Readable Name of the Project or Module

`<name>` is a human-readable label. It commonly appears in Maven reports, search interfaces, documentation, or metadata of tools that consume the POM. This field should help readers recognize the product even when `artifactId` is abbreviated.

Examples:

| `artifactId` | Appropriate `name` | Reason |
| --- | --- | --- |
| `report-core` | `Report Core` | Readable name corresponding to the reporting platform core module |
| `http-signing-client` | `HTTP Signing Client` | Clearly states the function and component type |
| `acme-bom` | `Acme Platform Bill of Materials` | Indicates this is a BOM managing versions |
| `acme-parent` | `Acme Build Parent` | Indicates the role of a parent POM |

Avoid overly generic names like `Library`, `Common`, or `Module` when the project can use a more descriptive name. Avoid adding the version into `name` if doing so forces the name to change on every release; the version already has its own field in GAV.

`name` is not an identifier key and does not replace `artifactId`. Two artifacts can share the same display name, so consumers must still verify the exact GAV before adding a dependency.

### 3.2. description: Short, Specific, and Accurately Scoped Description

`<description>` explains what the component does, who it is for, or what problem it solves. A good description usually answers:

1. What core capability does the library provide?
2. What type of application or architectural layer does it serve?
3. Where does the module's scope end, if the name could be misleading?

Good example:

```xml
<description>
    Core APIs and validation utilities for generating business reports on the JVM.
</description>
```

Weak example:

```xml
<description>
    A useful library for developers.
</description>
```

The second example does not state what problem the library solves. Descriptions like “best”, “fastest”, or “enterprise-ready” also carry little value without accompanying criteria or evidence.

The description should:

- Be written as short sentences using terminology consistent with the README and API documentation.
- State only released functionality and avoid promising unimplemented features.
- Distinguish core modules, adapters, integrations, plugins, BOMs, and parent POMs.
- Not include passwords, tokens, internal hostnames, personal machine paths, or private operational data in a public POM.
- Avoid keyword stuffing to boost search visibility; metadata should help users identify the artifact accurately.

`description` is metadata text, not a full README. Tutorials, examples, and changelogs belong on the project page or dedicated documentation, linked from an appropriate URL.

### 3.3. url: Project Page Address

`<url>` usually points to the project's official homepage or overview page. That is where users can find an overview, documentation, installation guides, and links to the source repository.

Example:

```xml
<url>https://example.com/platform/report-core</url>
```

An appropriate URL should:

- Be publicly accessible without requiring an internal account.
- Use HTTPS and belong to a domain controlled by the organization/project.
- Point to the introduction page for that specific artifact or the product suite containing it.
- Contain enough information for users to identify its purpose, supported versions, and documentation links.
- Remain stable across versions; if the project moves addresses, provide a redirect or official notice.

Do not set `url` to a local directory path, a temporary CI run page, a direct JAR download link for a single release, an internal repository manager URL, or an unrelated page just to avoid leaving the field blank. Those URLs do not help consumers understand the project and may expose information that should not be public.

## 4. Distinguishing Project URL, SCM URL, and Other URLs

A POM can contain multiple URLs. They serve different purposes and should not duplicate the same address across every field when their actual roles differ.

| Field | Role | Illustrative example |
| --- | --- | --- |
| `<url>` | Project homepage/overview page | `https://example.com/platform/report-core` |
| `<scm><url>` | Web page to browse the source code repository | `https://github.com/example/report-core` |
| `<scm><connection>` | SCM connection address typically used for reading/cloning | `scm:git:https://github.com/example/report-core.git` |
| `<scm><developerConnection>` | Connection for developers, may use SSH | `scm:git:ssh://git@github.com/example/report-core.git` |
| `<issueManagement><url>` | Place to track bugs or feature requests | `https://github.com/example/report-core/issues` |
| `<ciManagement><url>` | Project CI system status/information page | `https://github.com/example/report-core/actions` |
| `<distributionManagement>` | Artifact distribution target when publishing via Maven configuration | Repository endpoint provided by the organization or publishing service |

The URLs above are examples. Some projects may use GitLab, Codeberg, a custom issue tracker, or another CI platform.

**The Project URL does not prove that the artifact's source code resides at the SCM URL.** It is a link declared by the publisher. To evaluate provenance, consumers need to verify the repository, tag/commit, release notes, and build evidence where available.

### A More Complete POM with Project Metadata

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs and validation utilities for generating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>

    <organization>
        <name>Example Platform Team</name>
        <url>https://example.com</url>
    </organization>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>example-maintainers</id>
            <name>Example Platform Maintainers</name>
            <url>https://example.com/platform/team</url>
            <roles>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example/report-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/report-core.git</developerConnection>
        <url>https://github.com/example/report-core</url>
        <tag>report-core-1.2.0</tag>
    </scm>
</project>
```

The POM above illustrates placing the three primary fields in the context of related metadata. The domain, organization, license, maintainers, and repository are all fictional; when releasing, the publisher must replace them with real data they have the right to use. Do not choose Apache License 2.0 just because it is a common example: the license in the POM must match the actual distribution rights of the source code and resources.

## 5. Which URL Should You Choose When a Project Has Multiple Modules?

A product may consist of multiple artifacts:

```text
report-platform/
├── report-api
├── report-core
├── report-jdbc
└── report-bom
```

If the modules belong to the same project, `<url>` can point to the shared project page. However, `name` and `description` should accurately describe each artifact's role:

| Artifact | `name` | Suggested `description` |
| --- | --- | --- |
| `report-api` | `Report API` | Public API contracts for the report platform. |
| `report-core` | `Report Core` | Core report generation and validation utilities for the JVM. |
| `report-jdbc` | `Report JDBC Integration` | JDBC integration for loading report data from relational databases. |
| `report-bom` | `Report Platform BOM` | Dependency version alignment for Report Platform modules. |

The descriptions are illustrative examples in English; projects may choose another language as long as it is consistent and clear to the intended audience. Do not copy an identical generic description across every module when their functionalities differ.

### Parent POM, Aggregator POM, and BOM

- **Parent POM** primarily provides inherited configuration such as properties, plugin management, and dependency management. If published publicly, its name/description should clearly state it is a base POM intended to be used as a parent.
- **Aggregator POM** lists modules so the Maven reactor builds them together. If an aggregator is also a parent, it can fulfill both roles; the two concepts remain distinct.
- **BOM** publishes a set of version management rules. A BOM's POM should clearly state which artifacts or library suite have aligned versions, rather than describing the BOM as an executable JAR.

Example metadata for a BOM:

```xml
<packaging>pom</packaging>
<name>Report Platform BOM</name>
<description>Dependency version alignment for the Report Platform modules.</description>
<url>https://example.com/platform/report-platform</url>
```

With `packaging=pom`, the artifact does not need a bytecode JAR like an ordinary library. Nevertheless, the POM is still the published artifact, and users still need to know which set of versions it manages.

## 6. Metadata Content Must Match the Actual Release

A release POM is part of the usage contract between publisher and consumer. Incorrect metadata can cause confusion even when the JAR downloads successfully.

Examples:

- The name says `Database Migration Tool`, yet the artifact only provides JDBC access APIs and does not run migrations.
- The description claims Java 8 support, yet the release bytecode requires Java 17.
- The URL points to another project's repository after copying a POM.
- The URL points only to the `main` branch, whereas users need to view the source code of a specific release version.
- A child module's description is inherited/copied from the parent, leading users to think two artifacts have the same function.

These fields do not directly alter GAV, but they affect artifact discoverability, identification, and evaluation. If consumers select the wrong library because of inaccurate metadata, they may pull an unsuitable dependency into their application or waste time tracking down the source.

### Rules for Writing Metadata

| Field | Do | Avoid |
| --- | --- | --- |
| `name` | Use a product/module name consistent with documentation | Generic names, embedding versions, marketing slogans |
| `description` | Accurately describe core functionality and scope | Unsubstantiated claims, overly long text, copying from another module |
| `url` | Use HTTPS, an official stable page, publicly accessible | Local URLs, temporary build pages, links with tokens, internal URLs |

POM content must be valid XML. Special characters must be escaped according to XML rules. For example, `&` in text nodes must be written as `&amp;`; never write a bare `&` in a URL query string or description. Use UTF-8 and check encoding before publishing.

Do not include secrets in description or URL fields: POMs on Maven Central are public metadata and can be downloaded by any consumer.

## 7. Declaring the Three Fields in a Maven Project

### 7.1. Regular Maven POM

For a Maven project, place these fields directly below GAV in `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Report Core</name>
    <description>Core APIs and validation utilities for generating business reports on the JVM.</description>
    <url>https://example.com/platform/report-core</url>
</project>
```

If the project uses a parent POM, fields may be inherited or overridden according to Maven Model rules. For the metadata you want consumers to see on a specific module, inspect the **effective POM** and the final POM generated upon deploy.

### 7.2. Using Properties to Organize Metadata

Maven supports properties in many positions within the POM. A project can centralize shared information in `<properties>` and reference it from metadata fields. This approach is helpful when multiple modules share a project URL or product name. However, verify that values are interpolated in the effective POM model and published POM; do not leave unresolved interpolation expressions in public metadata.

For public metadata, explicit static values are usually easier to review. Only use properties when they reduce duplication or support a controlled multi-module workflow.

### 7.3. Parent POM and Child Modules

If the parent contains:

```xml
<name>Report Platform</name>
<description>Shared build and dependency management for the Report Platform.</description>
<url>https://example.com/platform/report-platform</url>
```

child modules can inherit some project metadata per the Maven Model. If a child module is a public artifact with its own functionality and documentation page, consider overriding `name`, `description`, and `url` in the child POM so consumers do not confuse product-level details with module-level details.

Not every field needs to be repeated. What matters is that the **effective POM and published POM** present the exact information consumers need.

## 8. When Building with Gradle but Publishing a Maven POM

A project can use Gradle to build while still publishing artifacts according to the Maven repository layout. With the `maven-publish` plugin, metadata can be provided inside `MavenPublication`:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Report Core")
                description.set(
                    "Core APIs and validation utilities for generating business reports on the JVM."
                )
                url.set("https://example.com/platform/report-core")
            }
        }
    }
}
```

This is a partial publication configuration example, not a complete configuration for publishing to Maven Central. The project still needs a target repository, license/developer/SCM information, artifact signing, and the appropriate Central Portal workflow. `publishing.repositories` in Gradle and Central Portal integration plugins are separate configuration pieces.

**Key takeaway:** Maven consumers read the POM generated by Gradle. Therefore, inspect the generated publication POM or the POM inside the release bundle to verify that `name`, `description`, and `url` have the expected values. Do not just inspect `build.gradle.kts` and assume the published metadata is already correct.

## 9. Checking the POM Before Release

### 9.1. Inspecting the Effective Model

You can use the Maven Help Plugin:

```bash
mvn help:effective-pom
```

Read the `project` section to confirm GAV, `name`, `description`, and `url` after parent inheritance and profile application. In a multi-module project, run it within each module or select the right module to avoid inspecting the parent POM by mistake.

You can check a single property value individually with:

```bash
mvn help:evaluate -Dexpression=project.name -q -DforceStdout
mvn help:evaluate -Dexpression=project.description -q -DforceStdout
mvn help:evaluate -Dexpression=project.url -q -DforceStdout
```

These commands require the Help Plugin to be resolvable from a repository. They report the values Maven evaluates in the currently running project; they do not prove the final uploaded POM has the same content.

### 9.2. Inspecting the Generated POM File for Publication

With Maven, `mvn package` or `mvn deploy` can produce the artifact and POM in `target` or a staging bundle depending on plugins. Open the generated POM and check:

- GAV matches the release version.
- `name`, `description`, and `url` are non-empty and contain no placeholders.
- The URL is reachable and belongs to the project.
- License, developer, and SCM metadata are consistent with source documentation.
- Dependencies are declared with the right scope and version.
- No internal repository URLs, secrets, or values that only exist on the build machine are present.

### 9.3. Inspecting the Published POM from the Consumer's Perspective

After Central Portal publishes successfully, retrieve the POM via the repository path for the exact GAV:

```text
https://repo.maven.apache.org/maven2/com/example/platform/report-core/1.2.0/report-core-1.2.0.pom
```

This is an illustrative URL based on fictional coordinates. Download the actual POM:

```bash
curl -fL \
  -o report-core-1.2.0.pom \
  "https://repo.maven.apache.org/maven2/com/example/platform/report-core/1.2.0/report-core-1.2.0.pom"
```

Open the downloaded file and compare the three fields against the expected content. If the published POM differs from the source POM, examine the POM generation process, parent, flatten plugin, or publication configuration. Releases on Central are managed under an immutability principle; if the metadata of an already published version is wrong, address it by releasing a new version and updating documentation rather than assuming the old POM file can be overwritten.

## 10. Common Mistakes and How to Fix Them

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| `name` only says `Library` | Users have trouble recognizing the module | Choose a readable name reflecting the product or function |
| `description` is too generic | Unclear what the library does | Write one or two sentences about functionality and scope |
| `url` points to a personal page or unrelated repository | Official project page is obscured | Use the project page; move SCM to `<scm>` |
| `url` uses an internal hostname | External consumers cannot access it; may leak infrastructure info | Replace with a stable public page |
| `url` contains a secret token/query | Leaks sensitive information in a public POM | Remove the secret and rotate credentials if already published |
| Child module inherits an inaccurate description | Artifact metadata is misleading | Override name/description/URL on the module as needed |
| Gradle build has metadata but generated POM lacks it | Maven consumers do not see the information | Inspect the `pom { }` configuration and generated POM |
| POM in Git is right but POM on Central is wrong | Public metadata does not match the release | Inspect the POM-generating plugin and upload bundle; release a new version if already published |
| Invalid XML due to `&` character | Tools fail to parse the POM | Escape as `&amp;` and validate XML before publishing |

## 11. Real-World Scenario: A Multi-Module Library

The Example Platform team publishes three artifacts: `report-core`, `report-jdbc`, and `report-bom`. The shared homepage is `https://example.com/platform/report-platform`, while the source code lives in a monorepo on GitHub.

Initially, the team copied the same metadata into all three POMs:

```xml
<name>Report Platform</name>
<description>Report Platform libraries for JVM applications.</description>
<url>https://example.com/platform/report-platform</url>
```

This information is not completely wrong, but it does not help users distinguish each artifact's role. The team adjusts it:

| Artifact | `name` | `description` |
| --- | --- | --- |
| `report-core` | `Report Core` | Core report generation and validation utilities for the JVM. |
| `report-jdbc` | `Report JDBC Integration` | JDBC integration for loading report data from relational databases. |
| `report-bom` | `Report Platform BOM` | Dependency version alignment for Report Platform modules. |

The three POMs can still share the same project URL because they all belong to one product. Each POM has an SCM URL pointing to the monorepo; the release/tag and module path must be clear enough for consumers to locate the exact source code. The team checks the effective POM for each module, inspects the generated POM in the bundle, and re-downloads the POM after Portal publishes.

As a result, consumers can tell which artifact is the core library, which one provides JDBC integration, and which one only manages versions. Metadata becomes a useful part of dependency selection rather than merely XML fields filled in to satisfy a publishing form.

## 12. Self-Check Exercises

1. Why can `name` not replace `artifactId` when consumers declare a dependency?
2. Write a `description` for a `csv-validator` library that validates CSV structure and data rules before importing into a system.
3. A POM has `<url>https://github.com/acme/project.git</url>`. This URL is reachable, but is it always the best project homepage? Where should the repository URL be placed?
4. A child module inherits `name` and `description` from its parent, yet its functionality differs. How would you handle the metadata?
5. `mvn help:effective-pom` shows the right URL, yet the POM on Central lacks the URL. What steps need to be checked next?
6. A BOM has `packaging=pom`. Should it be described as a runtime library or a set of dependency management rules?

**Suggested answers:** (1) `artifactId` is part of GAV, whereas `name` is just a human-readable label. (2) Describe the capability to validate CSV structure, headers, and column rules; avoid generic marketing. (3) A Git URL is an SCM/repository URL; the project URL should point to the overview/documentation page, while SCM is declared in `<scm>`. (4) Override the metadata in the child POM to reflect the module. (5) Inspect the generated POM, flatten/publication plugins, bundle contents, and the file downloaded from the repository. (6) Describe the BOM as version alignment for modules, not a runtime JAR.

## 13. References

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): POM structure and the `name`, `description`, `url`, `organization`, `licenses`, `developers`, and `scm` fields.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): role of the Project Object Model, coordinates, and project metadata.
- [Apache Maven — Maven Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM after inheritance and configuration.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): metadata and artifact requirements when publishing to Maven Central.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): configuring Maven publications and POM metadata with Gradle.

When preparing a publication POM, verify **name for identification, description for understanding functionality, and URL for locating the project page**. All three fields must be consistent with GAV, documentation, the source repository, and the actual release. Finally, verify the published POM on Maven Central from the consumer's perspective; only the published POM tells you the exact metadata that dependency users will receive.
