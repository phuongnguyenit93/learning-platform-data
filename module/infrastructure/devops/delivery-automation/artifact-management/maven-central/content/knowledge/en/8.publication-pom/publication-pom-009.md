# Keeping Publication Metadata Consistent Across Maven, Gradle, and Release Documentation

## 1. Why Must a Library's Metadata Be Unified?

A JVM library typically appears in multiple places: a Maven POM, Gradle publication configuration, the Maven Central page, README, release notes, Git tags, and API documentation. These places serve different purposes, yet they all describe **one product and one release**.

Suppose a team releases the library:

~~~text
GAV:         com.example:telemetry-core:1.5.0
Name:        Telemetry Core
Description: API for collecting and normalizing telemetry for JVM applications
URL:         https://github.com/example/telemetry-core
License:     Apache License 2.0
SCM tag:     v1.5.0
~~~

If the POM states version `1.5.0` while release notes state `1.4.0`, or the POM declares Apache-2.0 while the repository publishes MIT, consumers will not know which source to trust. Similarly, an SCM URL pointing to the wrong repository or an outdated developer identity reduces traceability and contactability.

**Publication metadata needs a single primary place of management, used to generate the POM, Gradle metadata, and release documentation.** Each consumer-facing location may present the data differently, but the values of product- and release-identifying fields must match.

This lesson belongs to the **Publication POM** chapter of the DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL module. Its goal is to help publishers keep GAV, descriptions, licenses, authors, SCM, dependencies, and release notes synchronized when using Maven, Gradle, and CI/CD.

### Learning Objectives

After this lesson, learners can:

1. Identify the metadata fields that must be kept consistent across the POM, Gradle publication, and release documentation.
2. Choose a single authoritative data source for project information, versions, and releases.
3. Configure Maven POM and Gradle Maven Publication to produce equivalent metadata.
4. Distinguish product-descriptive metadata from operational details, credentials, and deployment targets.
5. Design a CI step to inspect the generated POM before signing and publishing to Maven Central.

## 2. Which Information Must Be Kept Consistent?

| Category | Common fields | Where users see or use it |
| --- | --- | --- |
| Artifact identification | `groupId`, `artifactId`, `version`, packaging, classifier | Repository path, dependency declarations, artifact filenames |
| Product identification | `name`, `description`, `url` | POM, artifact info page, README |
| Usage rights | License name, URL, LICENSE/NOTICE files | POM, source repository, project page |
| Maintainers | Developer ID, name, organization, roles, URL | POM, project page, contact channels |
| Source code and tracking | SCM URL, connection, tag, issue tracker | POM, Git repository, release/tag |
| Dependency relationships | GAV and scope/variants | POM, Gradle Module Metadata, dependency graph |
| Release information | Version, date, changes, breaking changes, checksums | Release notes, Git tag, CI run, release page |

Not every field changes under the same cadence. For instance, `name` and `description` usually remain stable across many versions; `version` and SCM tag change with every release; the developer list or issue tracker URL may be updated when the organization changes.

### Distinguishing Identifiers from Descriptive Information

- **GAV** is a machine-readable identifier. Getting one component wrong can resolve a dependency to a different artifact or create a different release path.
- **Name/description/URL** help users understand what the artifact is and find the right project.
- **License/developer/SCM** help users evaluate usage rights, maintenance responsibility, and code provenance.
- **Release notes/tag** explain the contents of a specific version and must match the built and published artifact.

For example, changing the description does not create a new GAV coordinate. However, changing the version from `1.5.0` to `1.5.1` creates a new release and requires updating the tag, changelog, artifact, and verification records.

## 3. Choosing a Single Authoritative Data Source

A project should designate an **official source of truth** for each category of information, rather than maintaining similar values manually in multiple files.

| Project type | Often suitable as authoritative source | Generated or cross-checked data |
| --- | --- | --- |
| Maven project | Parent POM or release module's POM | Effective POM, artifacts, release docs |
| Gradle project | Build configuration/version catalog or project convention plugin | MavenPublication POM, Gradle Module Metadata, release docs |
| Multi-module | Shared config at root and per-publication specific metadata | Per-module GAV, dependency graph, each artifact's POM |
| Same library with two build pipelines | One version-controlled metadata file or one build pipeline with exclusive publishing authority | Maven POM and Gradle POM generated from the same data |

If a library only uses Maven to build and publish, there is no need to add Gradle metadata merely to create two places to edit. If a library has both independent Maven and Gradle publications, explicitly define **who owns version and metadata**, how data is shared, and which pipeline is authorized to create releases.

An easy-to-operate rule is:

1. Project identifiers and metadata values are stored in the source repository.
2. The release version is locked at a traceable point, typically a release commit/Git tag or pipeline version property.
3. POM/metadata are generated from the authoritative source.
4. Release notes reference the exact tag, version, and CI run that built the artifact.
5. CI checks consistency before signing and publishing.

Do not use the **JAR filename** as the authoritative source for version or metadata. The filename is a result of GAV and classifier, not the single source describing a release.

## 4. Metadata Structure in a Maven POM

A library publication POM typically contains project info, license, developers, and SCM. Example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
    <packaging>jar</packaging>

    <name>Telemetry Core</name>
    <description>API for collecting and normalizing telemetry for JVM applications.</description>
    <url>https://github.com/example/telemetry-core</url>
    <inceptionYear>2023</inceptionYear>

    <organization>
        <name>Example Engineering</name>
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
            <id>telemetry-team</id>
            <name>Telemetry Team</name>
            <organization>Example Engineering</organization>
            <organizationUrl>https://example.com</organizationUrl>
            <roles>
                <role>developer</role>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example/telemetry-core.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/telemetry-core.git</developerConnection>
        <url>https://github.com/example/telemetry-core</url>
        <tag>v1.5.0</tag>
    </scm>

    <issueManagement>
        <system>GitHub Issues</system>
        <url>https://github.com/example/telemetry-core/issues</url>
    </issueManagement>
</project>
~~~

All organization names, domains, accounts, and GAVs in the example are **illustrative data**. When used in practice, replace them with information the project is authorized to disclose and re-verify the license from the source repository.

### Meaning of Each Field Group

- `name`: human-readable product name, does not replace `artifactId`.
- `description`: short, accurate description of the library's scope.
- `url`: homepage or project page accessible to users.
- `licenses`: declares the actual license of the released code; never pick a license just because it is a common value.
- `developers`: maintainer identity or team and relevant roles. Disclose only appropriate contact data.
- `scm`: source control management system info; tag must match the source used for the release.
- `issueManagement`: where users report bugs or track issues.
- `organization` and `inceptionYear`: supplementary info if appropriate.

**Metadata must reflect the reality of the project.** Never declare an organization, author, license, or URL without basis just to make the POM look complete.

## 5. Keeping Maven POMs Consistent in Multi-Module Builds

For multi-module Maven projects, shared fields can live in the parent POM; each module declares only its own identifier and necessary specific info.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.5.0</version>
    <packaging>pom</packaging>

    <name>Telemetry Libraries</name>
    <description>Shared metadata and build configuration for telemetry libraries.</description>
    <url>https://github.com/example/telemetry</url>
    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <scm>
        <connection>scm:git:https://github.com/example/telemetry.git</connection>
        <url>https://github.com/example/telemetry</url>
        <tag>v1.5.0</tag>
    </scm>

    <modules>
        <module>telemetry-core</module>
        <module>telemetry-exporter</module>
    </modules>
</project>
~~~

This is a simplified example. Each module can have its own artifactId and dependencies; for published modules, inspect the **final deployed POM** to confirm inherited fields are accurate and module coordinates are not confused with the parent POM.

Module example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>telemetry-parent</artifactId>
        <version>1.5.0</version>
    </parent>
    <artifactId>telemetry-core</artifactId>
    <name>Telemetry Core</name>
</project>
~~~

When publishing, the parent POM can also be an artifact consumers need to resolve. Ensure the parent is published or handled per the proper publication structure, without leaving child POMs referencing a parent that exists only in the build machine's local repository.

### Viewing the Effective POM and Published POM

~~~bash
# Maven: view POM model after inheritance
mvn help:effective-pom

# Maven: view the value of a project property
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Build artifact in target directory for inspection
mvn -pl telemetry-core -am package
~~~

`effective-pom` helps catch unexpectedly inherited or overridden fields. However, a project's effective POM and deployed POM can differ due to plugin configurations, profiles, or flattening. Therefore, whenever there is a POM transformation step for release, inspect the **final POM file included in the publication**.

## 6. Generating a Maven POM from Gradle Maven Publish

A Gradle project can create a Maven-compatible publication using the `maven-publish` plugin. Metadata is declared inside the `pom` block:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.5.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Telemetry Core")
                description.set("API for collecting and normalizing telemetry for JVM applications.")
                url.set("https://github.com/example/telemetry-core")
                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0")
                        distribution.set("repo")
                    }
                }
                developers {
                    developer {
                        id.set("telemetry-team")
                        name.set("Telemetry Team")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.com")
                    }
                }
                scm {
                    connection.set("scm:git:https://github.com/example/telemetry-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/example/telemetry-core.git")
                    url.set("https://github.com/example/telemetry-core")
                    tag.set("v1.5.0")
                }
            }
        }
    }
}
~~~

This is a Kotlin DSL example for a publication named `mavenJava`. Target repository configuration for publishing lives separately in `publishing.repositories`; never put authentication tokens inside the POM block. When publishing for real, integrate the Central Publisher Portal and required artifact signing steps.

### Which Fields Come from the Project, Which Must Be Declared?

| Information | Common Gradle source | Notes |
| --- | --- | --- |
| `groupId` | `project.group` or publication | Must verify authorized publishing namespace |
| `artifactId` | `MavenPublication.artifactId` or defaults from project name | Can be overridden; verify final coordinates |
| `version` | `project.version` or publication | Must match tag and release notes |
| Dependencies/variants | `components["java"]` | Gradle generates metadata from component |
| `name`, `description`, `url` | `pom` | Declare explicitly so POM has readable info |
| License, developers, SCM | `pom.licenses`, `pom.developers`, `pom.scm` | Cross-check against repository and actual legal info |

Do not assume everything present in `build.gradle.kts` automatically appears in the POM. Only fields supported by the publishing plugin or explicitly declared are written into Maven metadata.

## 7. Maven POM and Gradle Module Metadata: Consistent Yet Not Identical

Gradle can publish two metadata formats:

- **Maven POM**: the standard format for Maven and compatible tools to consume dependencies.
- **Gradle Module Metadata** (typically a `.module` file): describes variants, attributes, and dependencies using Gradle's richer model.

When a Gradle publication generates a POM, the POM can contain a marker instructing Gradle to prefer `.module` metadata if that file is published and accessible. Maven consumers still use the POM. Because the two formats express different dependency models, **not every Gradle variant detail can be fully represented in a Maven POM**.

This is especially important for:

- `api` vs. `implementation`: Gradle distinguishes exposing a dependency on the compile classpath; Maven POMs represent this via scopes like `compile` or `runtime` according to mapping rules.
- Platform/BOM: Gradle has variants and attributes for platforms; POMs can use `dependencyManagement`/import scope.
- Classifiers and auxiliary artifacts: POMs can represent classifier artifacts, though you must inspect the actual publication.
- Optional dependencies and feature variants: mapping between Gradle and Maven may not be strictly one-to-one.

If the same library serves both Maven and Gradle consumers, test **both types of consumers**. A successful build on the Gradle producer does not guarantee Maven consumers receive the right dependency graph; conversely, a valid POM does not prove every Gradle variant is accurate.

### Inspecting the Gradle-Generated POM

For a publication named `mavenJava`, run:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

The generated POM typically resides at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Task name and path depend on the publication name. Open the generated file and cross-check GAV, name, description, URL, licenses, developers, SCM, and dependencies. If the project has multiple publications, inspect each POM individually.

## 8. Keeping Version, SCM Tag, and Release Notes Pointing to the Same Release

Version is the link between the build and release documentation. Example:

| Component | Value that must align |
| --- | --- |
| Maven POM or Gradle project | `1.5.0` |
| Published GAV | `com.example:telemetry-core:1.5.0` |
| Git tag | `v1.5.0` |
| Release notes heading | `Telemetry Core 1.5.0` |
| Artifact filename | `telemetry-core-1.5.0.jar` |
| CI release record | Built tag/commit and publish status of version `1.5.0` |

A Git tag may have a `v` prefix while the POM version field does not. That is not a contradiction if the project policy clearly specifies the conversion rule. What matters is that the tag points to the exact commit that produced the artifact carrying that GAV.

### Release Notes Example

~~~markdown
# Telemetry Core 1.5.0

Release date: 2026-11-30

## Added
- Added telemetry label converter.

## Fixed
- Fixed timestamp normalization bug when timezone is missing.

## Compatibility
- No breaking changes to committed public API.

## Artifacts
- com.example:telemetry-core:1.5.0

## Source
- Git tag: v1.5.0
~~~

The content above only illustrates structure. Release date and changes must come from the actual release; never write a date or compatibility promise just because a document template contains one.

If a release includes breaking changes, release notes must state this clearly, the version must follow the published versioning policy, and that information must match the changelog and actual API.

## 9. Avoiding Multiple Sources of Metadata Drifting Apart

| Discrepancy | Consequence | Prevention |
| --- | --- | --- |
| Version in POM differs from Gradle publication | Maven and Gradle download two different versions or release mismatches | Lock version in one place; CI cross-checks GAV |
| Description differs from README | Users misunderstand the library's scope | Use a concise canonical description and sync on updates |
| POM license differs from LICENSE file | Conflicting legal information | Verify license from source code and compare POM with license file |
| Wrong SCM URL or nonexistent tag | Hard to trace back to artifact source | Verify URL, commit, and tag before publishing |
| Outdated developer list | Inaccurate contact or attribution | Use verified team identities and review periodically |
| Gradle POM lacks SCM/license even though README has them | Consumers reading only the POM miss metadata | Inspect the generated POM; do not infer from README |
| Release notes cite a different GAV from artifact | Cannot reconcile contents and version | Generate release notes from the locked version/tag or check automatically |
| Wrong classifier published | Consumers receive executable JAR or wrong auxiliary artifact | Inspect publication artifact list and filenames |

### Data That Should Not Enter a Public POM

Do not include the following in published metadata:

- Passwords, access tokens, private keys, signing passphrases, or repository credentials.
- Internal URLs used only for development environments if public users are not authorized to access them.
- Personal machine paths, OS usernames, or unnecessary CI environment details.
- Personal emails or contact details not authorized for public disclosure.
- Claims about licenses, certifications, audits, or ownership that the project has not verified.

The POM is metadata distributed alongside the artifact; treat it as public content that may be cached long-term.

## 10. Checking Consistency in CI/CD

The release pipeline should verify data **before signing and publishing**, because releases published to Maven Central are immutable by GAV. A verification sequence can include:

~~~mermaid
flowchart TD
    A["Select commit and release tag"] --> B["Read authoritative metadata source"]
    B --> C["Build with Maven or Gradle"]
    C --> D["Generate POM and publication metadata"]
    D --> E["Cross-check GAV, license, SCM, developers"]
    E --> F{"Metadata and tag consistent?"}
    F -->|No| G["Stop pipeline, fix metadata source"]
    G --> B
    F -->|Yes| H["Verify artifact, sources/Javadoc, and classifiers"]
    H --> I["Sign artifact and prepare deployment"]
    I --> J["Central Publisher Portal: upload and validate"]
    J --> K["Publish"]
    K --> L["Independent Maven/Gradle consumer verifies release"]
    L --> M["Store release notes, checksums, and CI results"]
~~~

### Minimum Checks

1. **GAV:** groupId belongs to the verified namespace; artifactId and version match the approved release.
2. **Version/tag:** tag exists and points to the exact commit; version in POM or Gradle publication matches the tag per convention.
3. **POM:** name, description, URL, license, developers, and SCM are non-empty and accurate.
4. **Artifact:** right packaging, classifiers, sources/Javadoc, and no confusion between an executable JAR and a library JAR.
5. **Dependencies:** scopes/variants and versions are accurately represented for Maven/Gradle consumers.
6. **Release notes:** version, changes, compatibility, and GAV match the artifact.
7. **Provenance:** store CI run, commit, checksums, and signatures per workflow.
8. **Consumption:** test resolving and using the artifact from an independent consumer environment after publishing.

### Helpful Verification Commands

~~~bash
# Maven: view POM after inheritance
mvn help:effective-pom

# Maven: get project effective version
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Gradle: generate POM for publication named mavenJava
./gradlew generatePomFileForMavenJavaPublication

# Gradle: list available publication tasks
./gradlew tasks --all
~~~

These commands help observe configuration and generated files; they do not replace comparing against the Git tag, release notes, actual license, or namespace on the Central Publisher Portal.

## 11. Real-World Scenario: Same Library Built by Maven and Gradle

Suppose a team maintains `telemetry-core` and has two pipelines:

- Pipeline A builds/publishes with Maven.
- Pipeline B builds and generates a Maven publication with Gradle for another consumer.

If the two pipelines independently declare versions, URLs, licenses, developers, and SCM, they can gradually drift apart. Management approach:

1. Lock project values in a single metadata file or a single owned, version-controlled configuration.
2. Designate one primary release pipeline or explicitly define which pipeline produces the official artifact.
3. Have Maven/Gradle read or receive the same values rather than copying manually in multiple places.
4. Generate POMs from both builds when comparison is needed; normalize unsupported fields and document intentional differences.
5. Cross-check dependency graphs from Maven and Gradle consumers, especially when variants, optional dependencies, or classifiers exist.
6. Authorize only one release process to publish a given GAV; never let two pipelines race to produce different content under the same version.

If two pipelines serve only compatibility testing, the non-authoritative pipeline can produce test artifacts in an isolated environment without sharing official release coordinates.

### Illustrative Release Comparison Table

| Field | Maven POM | Gradle publication | Release documentation |
| --- | --- | --- | --- |
| Group | `com.example` | `project.group` | GAV in installation guide |
| Artifact | `telemetry-core` | publication artifactId | Library name |
| Version | `1.5.0` | `project.version` | Release heading/tag |
| Name | Telemetry Core | `pom.name` | README/release title |
| Description | Standard description | `pom.description` | Product description |
| License | Apache License 2.0 | `pom.licenses` | LICENSE file |
| SCM | Repository and tag | `pom.scm` | Source/tag link |
| Dependencies | POM dependencies/scopes | Components/variants | Installation guide and compatibility changes |

The goal is not making every file character-for-character identical; the goal is that **values carrying the same meaning reflect the same truth**.

## 12. Self-Check Questions

**1. Why must GAV in the POM and Gradle publication match?**

*Answer:* Because they represent the artifact's identity. If group, artifact, or version differs, the two tools may publish/consume two different coordinates.

**2. The README already states the license. Can the `<licenses>` field be omitted from the POM?**

*Answer:* Do not draw that conclusion. The POM is metadata that tools and artifact pages read; declare the actual license in the POM and keep it aligned with the license file.

**3. What does the `scm.tag` field signify?**

*Answer:* It indicates the SCM tag tied to the source of the released version; it must exist and point to the exact commit that produced the artifact.

**4. Does Gradle automatically put every project property into the Maven POM?**

*Answer:* No. Only fields supported by the publishing plugin or configured inside the publication appear. Inspect the generated POM.

**5. Do the POM and Gradle Module Metadata always contain the exact same dependency model?**

*Answer:* No. Gradle Module Metadata can describe variants and attributes in finer detail; the POM is the Maven model, which has mapping limitations.

**6. Should a Central Publisher Portal token be placed in the POM so CI can publish automatically?**

*Answer:* No. Credentials must be supplied via an appropriate secret store/settings, never placed in public metadata.

**7. Why must both Maven and Gradle consumers be tested after publishing?**

*Answer:* Because POM, Gradle Module Metadata, dependency scopes/variants, and classifiers can be interpreted differently; testing both consumers confirms the artifact works across both ecosystems.

## 13. Official References

- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Gradle User Manual — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
- Gradle User Manual — Publishing Customization: https://docs.gradle.org/current/userguide/publishing_customization.html
- Gradle User Manual — Gradle Module Metadata: https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html
- Gradle User Manual — Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Key takeaway:** The POM, Gradle publication, and release documentation are different views of the same product. Choose a metadata source with clear ownership, generate the POM from that source, verify GAV/license/SCM/dependencies and release notes in CI, and only then sign and publish. After releasing, re-verify with independent Maven and Gradle consumers to confirm users receive the exact artifact.
