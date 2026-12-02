# Cross-Checking Current Maven Central Metadata Requirements

A JVM library may build successfully yet still be rejected when published to Maven Central if the POM is missing required information, declares wrong coordinates, or omits required source, documentation, checksum, and signature files. The POM is the metadata contract between the publisher and the consumer's dependency management tool: it helps identify the artifact, understand its license, trace the source code, and resolve transitive dependencies.

This lesson belongs to the **Publication POM** chapter of the JVM library distribution workflow via Maven Central. The content cross-checks official Sonatype Central documentation at the time of writing (**30/11/2026**). Requirements may be updated by Sonatype; before every release, re-check the current Requirements page and publishing guidelines.

After this lesson, learners can:

- Identify the POM fields required by Maven Central and distinguish them from recommended information.
- Check GAV, packaging, project name, description, URL, license, developer, and SCM.
- Cross-check each artifact's POM against actual dependencies and corresponding source code.
- List the source/Javadoc JARs, checksums, and signatures required in a release bundle.
- Catch common metadata errors before submitting a deployment to the Central Publisher Portal.

## 1. Scope of Metadata Requirements

Sonatype Central sets minimum requirements to ensure users can find essential information about the published component. When building with Maven, much of this information comes from the project POM. When building with Gradle or another tool, the publisher must generate a POM and ensure it contains the required fields.

Distinguish three layers of verification:

| Layer | Content | Evidence |
| --- | --- | --- |
| **POM metadata** | Coordinates, project info, license, developer, SCM, and dependencies | The .pom file for the exact GAV |
| **Accompanying files** | Main artifact, sources, Javadoc, checksums, and signatures | File list in the bundle and repository layout |
| **Publishing workflow** | Namespace, publish permissions, validation, and deployment status | Central Portal and validation/publish results |

A syntactically valid XML POM does not guarantee Central compliance. Likewise, a publishing plugin finishing without error does not prove all metadata fields are complete. Inspect the generated POM and actual bundle before uploading.

## 2. Required POM Fields

Sonatype's Requirements page lists the required POM information. The table below summarizes how to cross-check each item:

| Field / element | Requirement | How to verify |
| --- | --- | --- |
| **groupId** | Group coordinate starting from a reverse-domain-name namespace | Belongs to a verified namespace and matches the project group |
| **artifactId** | Unique name of the component | Accurately reflects the published library/module |
| **version** | Component version; must not end with -SNAPSHOT | Concrete release version, not a development build |
| **packaging** | Must be declared if different from default jar packaging | E.g., pom, maven-plugin, war |
| **name** | Human-readable name of the project/component | Non-empty; uses a meaningful name |
| **description** | Project description | Clearly states functionality or purpose |
| **url** | URL providing additional information about the project | Points to an appropriate project page or info page |
| **licenses** | Declares license(s) used to distribute the component | License name and URL accurately reflect distribution rights |
| **developers** | Developer information | Records appropriate responsible team/individual details |
| **scm** | Source control management connection info | Declares connection and corresponding SCM info |

GAV fields determine the component's location in the repository. groupId typically uses a reverse domain name, artifactId identifies the component, and version identifies the release. Sonatype recommends Semantic Versioning so users understand the scope of changes; that is a versioning recommendation, whereas the explicit rule is that the version must not end with -SNAPSHOT.

If packaging is the default jar, the POM can omit the packaging element. If using another type, declare it explicitly—for example, pom for a BOM or parent POM, maven-plugin for a Maven plugin. Do not write packaging solely from the file extension without checking the actual component type.

**Namespace and GAV are related but do not replace each other.** Writing a groupId in the POM does not grant permission to publish to that namespace. Publishing rights must be verified separately in the Central Portal.

## 3. Project Name, Description, and URL

Sonatype requires all three elements: name, description, and url. These are human-facing details that help consumers understand the component rather than seeing only a coordinate string.

Example:

```xml
<name>Acme JSON Codec</name>
<description>JSON encoding and decoding library for JVM applications.</description>
<url>https://github.com/acme/json-codec</url>
```

Content should meet these criteria:

- name is concise and identifies the project; can be the product name or a name derived from coordinates.
- description describes actual functionality, avoiding vague slogans like “best library” or “useful tools”.
- url leads to a project page, documentation, or homepage with useful information; avoid fake URLs, localhost, or intranet-only paths without clear justification.

Do not confuse POM-level url with the SCM URL. The project URL is the starting point for someone wanting to learn about the component; SCM describes the source control system and how to connect to it.

## 4. Accurate License Declaration

Sonatype requires the POM to declare the license or licenses used to distribute the component. Example for Apache License 2.0:

```xml
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
</licenses>
```

If the project uses the MIT License, the content must reflect that license—never copy the Apache 2.0 example just to pass POM validation.

Some projects contain multiple components with different licenses. Identify the license applying to the published artifact and any components packaged inside it. If a dependency has its own terms, your project's POM does not alter that dependency's license.

When an organization uses SPDX to standardize license identification, cross-check names/identifiers in the [SPDX License List](https://spdx.org/licenses/). Recording a license name in the POM is metadata; it does not replace verifying intellectual property rights and source/binary distribution rights.

**Do not declare a license the project is not authorized to use.** If distribution rights are undetermined, stop the release and ask the project owner or authorized department to clarify.

## 5. Developer Information

Sonatype requires developer information in the POM. The Maven structure supports fields such as name, email, url, organization, and organizationUrl:

```xml
<developers>
    <developer>
        <name>Acme Platform Team</name>
        <email>platform-maintainers@example.org</email>
        <organization>Acme</organization>
        <organizationUrl>https://example.org</organizationUrl>
    </developer>
</developers>
```

These values are illustrative data only. When publishing for real, enter maintainable information authorized by the organization for public disclosure. If the team uses a group email or organizational profile page as a contact point, ensure that address is monitored.

Do not put personal addresses, internal HR details, or unmaintained emails into public metadata. The goal is for consumers to know who maintains the component and find an appropriate contact channel.

Sonatype's documentation states that developer information is mandatory, but do not assume every child element in the example is individually required. Provide accurate, useful information conforming to the Maven POM structure.

## 6. SCM Information

The POM must declare connection information for the source control management (SCM) system. Common elements:

- connection: read-only connection string.
- developerConnection: connection string for developers, typically supporting write access.
- url: web address of the SCM interface.

Git example:

```xml
<scm>
    <connection>scm:git:https://github.com/acme/json-codec.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/json-codec.git</developerConnection>
    <url>https://github.com/acme/json-codec</url>
    <tag>json-codec-1.2.0</tag>
</scm>
```

SCM fields must reflect the actual system and repository. tag can be used to link the release to the corresponding revision/tag; ensure the tag name exists and points to the source that built the artifact.

Sonatype requires SCM information, yet its documentation explicitly notes that the SCM URL **does not have to be publicly accessible**. If the source repository is private, you may declare a private URL or a placeholder stating the SCM is not public. That does not permit placing credentials or tokens into the POM.

Do not confuse developerConnection with credentials. A public POM should contain only an appropriate SCM string—never passwords, private keys, or login credentials.

## 7. Declaring Dependencies Properly for Consumer Resolution

Sonatype strongly recommends including the project's exact dependencies in the POM. This recommendation directly affects usability: Maven and compatible tools rely on dependency metadata to resolve transitive libraries instead of forcing consumers to declare them manually.

Example:

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
```

When cross-checking dependencies, verify:

- Are dependency GAVs right and do those versions exist in a repository consumers use?
- Do scopes (compile, runtime, provided, test) accurately reflect the component's needs?
- Is any dependency optional or used only in tests/build?
- Are there exclusions or dependency management rules altering resolution results?
- Does the POM inadvertently pull an internal dependency or an inaccessible private repository?

Dependencies required to compile or run the library must be described with the proper scope. Do not put JUnit, test fixtures, or build tools into runtime dependencies just because they appear in the development environment.

### Do Not Embed Private Repositories in the Publication POM

Sonatype documentation **discourages** using repositories and pluginRepositories elements in the POM. If a component needs a dependency, publish that dependency to Central when appropriate rather than requiring consumers to add external repositories themselves. This applies to both the publisher's own components and third-party dependencies.

A published POM containing internal repository URLs can prevent users outside the organization from resolving dependencies. Audit these elements in the final POM and ensure metadata does not unexpectedly rely on private infrastructure.

## 8. Complete POM Example for Cross-Checking

The example below illustrates a JAR library. Domain names, GAV, email, and repository are fictional data; replace them with real project information.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>json-codec</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme JSON Codec</name>
    <description>JSON encoding and decoding library for JVM applications.</description>
    <url>https://github.com/acme/json-codec</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Platform Team</name>
            <email>platform-maintainers@example.org</email>
            <organization>Acme</organization>
            <organizationUrl>https://example.org</organizationUrl>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/json-codec.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/json-codec.git</developerConnection>
        <url>https://github.com/acme/json-codec</url>
        <tag>json-codec-1.2.0</tag>
    </scm>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>
</project>
```

This is a structural example for cross-checking, not a POM ready to publish as-is. Before releasing, confirm:

1. Namespace com.acme.platform is verified and the account has publish permission.
2. artifactId, version, and SCM tag match the actual release.
3. The license truly applies to the component and distributed contents.
4. Developer/contact and project URL are accurate and authorized for public disclosure.
5. Dependencies are declared completely and do not rely on private repositories.
6. Main artifact, source/Javadoc JARs, checksums, and signatures have been generated per current requirements.

## 9. POM When Building with Gradle

When using the Gradle Maven Publish Plugin, the POM can be generated from a publication with metadata configured in the pom block. Kotlin DSL example:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "json-codec"

            pom {
                name = "Acme JSON Codec"
                description = "JSON encoding and decoding library for JVM applications."
                url = "https://github.com/acme/json-codec"

                licenses {
                    license {
                        name = "Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0"
                    }
                }

                developers {
                    developer {
                        name = "Acme Platform Team"
                        email = "platform-maintainers@example.org"
                        organization = "Acme"
                        organizationUrl = "https://example.org"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/acme/json-codec.git"
                    developerConnection = "scm:git:ssh://git@github.com/acme/json-codec.git"
                    url = "https://github.com/acme/json-codec"
                }
            }
        }
    }
}
```

Example values must be replaced with the project's metadata. The configuration above illustrates POM fields; it **does not complete the entire Central publishing workflow** such as artifact signing, preparing Javadoc/sources, generating checksums, or uploading the bundle.

For Gradle, inspect the actual POM generated by the publication rather than reading only the script. You can run the POM generation task corresponding to the publication name, for example:

```bash
./gradlew generatePomFileForMavenJavaPublication
```

Then locate the generated POM in the module's build directory and check GAV, name, description, URL, license, developer, SCM, and dependencies. The task name and output path depend on the publication name and project configuration.

## 10. Sources JAR, Javadoc JAR, Checksums, and Signatures

POM metadata is not the entire release bundle. According to Sonatype's Requirements page at the time of writing:

### Sources and Javadoc

Projects with packaging other than pom must provide JARs containing sources and Javadoc. For each main JAR named artifactId-version.jar, corresponding JARs are needed:

```text
json-codec-1.2.0.jar
json-codec-1.2.0-sources.jar
json-codec-1.2.0-javadoc.jar
```

Sonatype does not evaluate the contents of source/Javadoc in this requirement check, yet recommends accurate sources and thorough documentation. If sources or documentation cannot be provided, the documentation allows placeholder JARs to pass validation and recommends placing a README.md inside the JAR pointing to where more information can be found. For real libraries, provide useful source/Javadoc rather than placeholders.

For pom packaging such as a BOM or parent POM, this source/Javadoc JAR requirement does not apply under the rule stated above.

### Checksums

All deployed files need checksums with hex values:

- .md5 and .sha1: mandatory.
- .sha256 and .sha512: supported but not mandatory.

Example for POM and JARs:

```text
json-codec-1.2.0.pom.md5
json-codec-1.2.0.pom.sha1
json-codec-1.2.0.jar.md5
json-codec-1.2.0.jar.sha1
json-codec-1.2.0-sources.jar.md5
json-codec-1.2.0-sources.jar.sha1
json-codec-1.2.0-javadoc.jar.md5
json-codec-1.2.0-javadoc.jar.sha1
```

### GPG/PGP Signatures

Each deployed file needs a corresponding .asc GPG/PGP signature, for example:

```text
json-codec-1.2.0.pom.asc
json-codec-1.2.0.jar.asc
json-codec-1.2.0-sources.jar.asc
json-codec-1.2.0-javadoc.jar.asc
```

Two exceptions to remember:

- .asc files do not need checksums.
- Checksum files do not need .asc signature files.

Signatures must be created with an appropriate key, with the private key protected and verifiability checked against a trusted public key. The existence of an .asc file does not prove the signing key belongs to the rightful publisher.

### Bundle Example in Repository Layout

```text
com/acme/platform/json-codec/1.2.0/
├── json-codec-1.2.0.pom
├── json-codec-1.2.0.pom.asc
├── json-codec-1.2.0.pom.md5
├── json-codec-1.2.0.pom.sha1
├── json-codec-1.2.0.jar
├── json-codec-1.2.0.jar.asc
├── json-codec-1.2.0.jar.md5
├── json-codec-1.2.0.jar.sha1
├── json-codec-1.2.0-sources.jar
├── json-codec-1.2.0-sources.jar.asc
├── json-codec-1.2.0-sources.jar.md5
├── json-codec-1.2.0-sources.jar.sha1
├── json-codec-1.2.0-javadoc.jar
├── json-codec-1.2.0-javadoc.jar.asc
├── json-codec-1.2.0-javadoc.jar.md5
└── json-codec-1.2.0-javadoc.jar.sha1
```

This is an illustrative list of core files; SHA-256/SHA-512 checksums can be added. With multiple artifacts or classifiers, generate and verify the corresponding files for each deployed file.

## 11. What the Publishing Plugin Creates vs. What the Publisher Must Check

When using Maven, central-publishing-maven-plugin assists in creating the bundle and submitting it to the Central Publisher Portal. The plugin documentation states that the plugin **does not create all prerequisites** of a valid bundle: the publisher must still prepare sources/Javadoc JARs, signature files, and mandatory POM metadata. The plugin can generate checksums for files in the bundle; its current default configuration generates supported checksums.

Therefore, do not infer:

- Plugin ran successfully ⇒ POM definitely has complete metadata.
- Main JAR exists ⇒ source/Javadoc were generated.
- Checksums exist ⇒ files have been signed.
- Upload succeeded ⇒ deployment passed validation and was published publicly.

After the build, inspect the staging/bundle directory and check the actual file list. After upload, read the validation results in the Central Portal; fix errors in source/build and create a new deployment if necessary.

## 12. Pre-Publish Metadata Cross-Check Workflow

Follow this order to avoid missing items:

1. **Finalize GAV:** cross-check verified namespace, groupId, artifactId, release version; ensure version does not end with -SNAPSHOT.
2. **Check packaging:** if different from default jar, declare explicitly; if pom, confirm it is an intentional BOM or parent POM.
3. **Check project info:** ensure name, description, url are present and accurately describe the published component.
4. **Check license:** declare the license that truly applies and is authorized for distribution.
5. **Check developer:** ensure accurate developer/maintainer info authorized for public disclosure.
6. **Check SCM:** include appropriate SCM connection and URL; tag/revision reflects the release source. If SCM is private, describe clearly without placing credentials in the POM.
7. **Check dependencies:** declare accurate dependencies; exclude test/build-only items from runtime; audit repositories/pluginRepositories and private dependencies.
8. **Check accompanying files:** for packaging other than pom, verify corresponding source and Javadoc JARs; inspect actual POM/JAR/classifiers.
9. **Check checksums/signatures:** .md5, .sha1 for deployed files; corresponding .asc GPG/PGP signatures; SHA-256/SHA-512 can be added.
10. **Check bundle and validation:** verify repository layout, duplicate/unnecessary files, and Central Publisher Portal results.

Workflow diagram:

```mermaid
flowchart TD
    A["Finalize GAV and packaging"] --> B["Verify name, description, URL"]
    B --> C["Verify license, developer, SCM"]
    C --> D["Check dependencies and repositories"]
    D --> E["Produce main artifact, sources, Javadoc"]
    E --> F["Generate checksums and signatures"]
    F --> G["Review bundle and actual POM"]
    G --> H["Upload to Central Publisher Portal"]
    H --> I{"Validation passed?"}
    I -->|No| J["Fix build/metadata and create new deployment"]
    J --> E
    I -->|Yes| K["Publish and verify public artifact"]
```

## 13. Common Metadata Errors

| Error | Why it is a problem | How to fix |
| --- | --- | --- |
| Missing name, description, or url | Missing project info required by Central | Add accurate content to the published POM |
| Version ends with -SNAPSHOT | Snapshot is a development version, not a Central release version | Choose a concrete release version |
| Packaging omitted when different from jar | Consumers/build tools misidentify the component type | Declare pom, maven-plugin, or appropriate packaging |
| Missing licenses | Consumers do not know distribution terms | Verify the license and declare it accurately |
| Missing developers | Missing maintainer information | Add appropriate developer/team info |
| Missing scm | Hard to trace source code/revision | Add SCM connection and URL; state clearly if private |
| POM has dependencies without effective versions | Consumers cannot resolve dependencies | Check parent/BOM/dependencyManagement and the final POM |
| POM contains internal repository | External consumers may be unable to access dependencies | Publish needed dependencies to Central or redesign distribution channel |
| Missing source/Javadoc JAR | Bundle does not meet requirements for non-pom packaging | Configure build to generate the corresponding files |
| Missing .md5, .sha1, or signature | Bundle lacks mandatory files per current requirements | Check plugins and actual files before upload |
| Template POM is right yet generated POM is wrong | Metadata overwritten/inherited or publication uses unexpected config | Inspect the final POM file for the right publication/GAV |

## 14. Release Checklist

- [ ] Each artifact's POM has valid GAV and a verified namespace.
- [ ] Version does not end with -SNAPSHOT.
- [ ] Packaging is declared if different from default jar.
- [ ] Accurate name, description, and url are present.
- [ ] licenses accurately reflect distribution rights.
- [ ] developers contains appropriate maintainer information.
- [ ] scm has appropriate connection and URL; contains no credentials.
- [ ] Dependencies are declared accurately and resolvable from sources consumers are permitted to access.
- [ ] Does not rely on private repositories or pluginRepositories in the published POM if dependencies can be distributed via Central.
- [ ] Non-pom packaging has corresponding source JAR and Javadoc JAR.
- [ ] Deployed files have .md5 and .sha1; SHA-256/SHA-512 added if appropriate.
- [ ] Deployed files have GPG/PGP .asc signatures; checksums and .asc do not sign/checksum each other.
- [ ] POM, JAR, and auxiliary files have been inspected from the actual bundle.
- [ ] Central Publisher Portal validation results have been reviewed before publishing.

## Official References

- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): authoritative source for POM metadata, sources/Javadoc, checksums, and signatures.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): capabilities and limitations of central-publishing-maven-plugin.
- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): repository layout structure and files in a bundle.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): auditing redundant published artifacts, classifiers, and bundle size.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): POM structure and element meanings.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): Maven project model.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-the-dependency-mechanism.html): dependencies, scopes, and dependency management.
- [SPDX — License List](https://spdx.org/licenses/): list of license identifiers.
