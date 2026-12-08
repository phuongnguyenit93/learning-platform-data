# Release Metadata and Information Needed by Projects Consuming a Library

When a team releases a Java library, uploading a JAR file alone is not enough. Projects consuming the library need to know who owns the artifact, what version it is, which Java platform it was built for, which libraries it depends on, how to use its API, whether it is compatible with previous versions, and where to obtain documentation or integrity evidence.

Collectively, this information is called **release metadata**. Part of the metadata is stored in a POM or Gradle Module Metadata so build tools can resolve dependencies. Another part is provided through documentation, release notes, checksums, signatures, SBOMs, and build provenance so users can integrate, evaluate, and verify the library.

Good metadata enables consumers to use a library without needing to know the internal details of its build process. It also helps build tools select the right variant, resolve transitive dependencies, recognize compatibility requirements, and trace artifact origin. If metadata is missing or incorrect, the library might download successfully yet fail to compile, fail at runtime, pull in unnecessary dependencies, or be difficult to verify during deployment.

## 1. Release Artifacts and Release Metadata

A library release typically consists of multiple components:

| Component | Example | Role |
| --- | --- | --- |
| Main artifact | payment-client-2.4.0.jar | Bytecode and resources of the library |
| POM | payment-client-2.4.0.pom | Maven metadata and dependencies |
| Gradle Module Metadata | payment-client-2.4.0.module | Rich variant and dependency metadata for Gradle |
| Sources JAR | payment-client-2.4.0-sources.jar | Source code for reading and debugging |
| Javadoc JAR | payment-client-2.4.0-javadoc.jar | API documentation |
| Checksum | .sha256, SHA256SUMS | Integrity verification |
| Signature | .asc or system-specific signature | Verification of signer/signing key |
| Release notes | CHANGELOG.md or release page | Changes, bug fixes, and breaking changes |
| SBOM | bom.json, bom.xml | Software Bill of Materials |
| Provenance | Attestation or build metadata | Source and process that produced the artifact |

Not every repository requires storing all of the files above. However, the main artifact and required dependency metadata must be published accurately; documentation, checksums, and origin information help consumers evaluate and use the release more safely.

## 2. Coordinates Identifying a Library

In a Maven repository, an artifact is typically identified by the coordinates:

    groupId:artifactId:version

Example:

    com.example.billing:payment-client:2.4.0

Components:

- **groupId:** namespace of the organization or team owning the artifact.
- **artifactId:** name of the module or library.
- **version:** release version.
- **packaging/type:** artifact type, typically jar, pom, or war.
- **classifier:** additional variant, such as sources, javadoc, or a specific platform.

In Gradle, an external module is typically identified by group, name, and version. Repositories can store additional metadata to distinguish variants.

Coordinates should be stable and unique within a repository's scope. Two different libraries should not share the same coordinates unless they represent the same module and follow the same versioning rules.

### Choosing groupId and artifactId

An organization can use namespaces based on domains it owns:

    com.example.platform:logging-api
    com.example.platform:logging-core
    com.example.billing:payment-client

Names should reflect the library's role and scope. Avoid overly generic names such as common, utils, or library when the organization has many modules; they make searching harder and cause coordinate collisions.

For internal libraries, use a dedicated group and publish to an internal repository. Do not rely on internal coordinates that collide with public modules on Maven Central.

## 3. Version Is Contract Information

Versions help consumers choose a specific release and assess the degree of change.

A common approach is Semantic Versioning:

    MAJOR.MINOR.PATCH

Example:

    2.4.0

- **MAJOR:** changes incompatible with the API or behavior per the project's versioning policy.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes.

Semantic Versioning is a convention that the project must apply consistently. Build tools do not automatically prove that a 2.5.0 release is truly backward-compatible with 2.4.0. The release team must check APIs, behavior, and dependencies before choosing a version.

### Release and SNAPSHOT

A release version like 2.4.0 should represent immutable content. Do not republish a different artifact under the same release coordinates.

Development versions may use:

    2.5.0-SNAPSHOT

Snapshots are often updated repeatedly, and repository metadata may point to new timestamped builds. This mechanism is intended for active development, not as an immutable input for a reproducible production release.

### Pre-release Versions

Teams can use suffixes such as:

    3.0.0-alpha.1
    3.0.0-beta.2
    3.0.0-rc.1

They indicate an unofficial/pre-release status according to the project's conventions. Version selection policies and stability levels must be clearly communicated so consumers do not mistake pre-releases for production releases.

## 4. What Information Does a POM Provide to Maven Consumers?

The POM is the central metadata of a Maven artifact. When a consumer declares a dependency, Maven reads the POM to learn about artifact details and transitive dependencies.

Dependency example:

    <dependency>
        <groupId>com.example.billing</groupId>
        <artifactId>payment-client</artifactId>
        <version>2.4.0</version>
    </dependency>

Consumers normally do not need to list every dependency that payment-client requires manually. Maven reads the published POM and constructs the dependency graph.

A POM can describe:

- groupId, artifactId, version, and packaging.
- project name, description, and URL.
- license.
- SCM and source management details.
- developers or organization.
- dependencies and scopes.
- optional dependencies.
- dependencyManagement and BOM if the POM is used as a parent or platform.
- plugins/configuration for builds when the POM serves as a parent project.

Not all fields in a POM affect runtime resolution. For example, name, description, licenses, and SCM help users understand and evaluate the project; dependencies and scopes directly affect the dependency graph.

## 5. Dependency Metadata Must Describe Runtime Accurately

A library must declare the dependencies that consumers actually need to compile or run.

POM example:

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>

When a consumer uses payment-client, Maven can bring these dependencies into the graph according to scope and mediation rules.

### Dependency Scopes in a Library

| Scope | Common Meaning for Consumers |
| --- | --- |
| compile | Regular dependency, transitive and needed for compile/runtime per Maven rules |
| runtime | Needed at runtime but not used to compile the main source of the current module |
| provided | Expected to be supplied by the consumer environment; not transitive like standard compile |
| test | Used only when building/testing the library itself, not a runtime dependency for consumers |

For instance, JUnit is only used to test payment-client and should be declared with scope test. Do not let JUnit become a compile dependency for every application using the library.

A public API in payment-client might reference a type from another dependency. If consumers need that type to compile code calling the API, the dependency must be published with the appropriate scope and structure.

### Optional Dependencies

An optional dependency indicates that consumers do not automatically receive that dependency as a normal transitive dependency.

Example:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>payment-cloud-adapter</artifactId>
        <version>1.2.0</version>
        <optional>true</optional>
    </dependency>

Optional is suitable when a feature is used only by some consumers. Documentation must state clearly which dependencies a consumer needs to declare to use that feature.

Do not mark a dependency required at runtime as optional merely to make the dependency tree look smaller. Consumers may compile successfully yet fail when invoking the corresponding functionality.

## 6. Distinguishing Library Dependencies from dependencyManagement

The published POM of a library must describe the dependencies the library actually uses. The dependencyManagement section manages versions/metadata for dependencies declared elsewhere; it does not automatically add every listed dependency to the consumer's classpath.

Example:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.17.2</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

Consumers typically receive BOM management rules when using that POM in the appropriate role, such as inheriting from a parent or importing the BOM into the consumer's own dependencyManagement.

If publishing a BOM, the BOM's POM typically has packaging pom and a dependencyManagement section listing versions of a group of artifacts. Consumers import the BOM to align versions. A BOM does not mean every listed library automatically becomes a consumer dependency.

## 7. Gradle Module Metadata and POM

Gradle can consume both Maven POMs and Gradle Module Metadata. Module Metadata usually has the extension:

    payment-client-2.4.0.module

This metadata can describe richer information than a traditional POM, especially:

- Multiple variants of the same module.
- Variant attributes such as usage and target JVM.
- Per-variant dependencies.
- Dependency constraints and rich version information.
- Capabilities and relationships between variants.

A Java library module can provide compile and runtime variants. Consumers select the variant matching their configuration and attributes.

The POM remains very important because Maven and many other tools use it. When Gradle publishes a component via maven-publish, Gradle can publish both POM and Gradle Module Metadata if the publication and repository support it.

### Do Not Rely Solely on `.module`

Not all consumers read Gradle Module Metadata. Maven consumers typically rely on the POM. Therefore, metadata critical to the dependency graph should be compatibly represented in the POM where possible, or documented if the two formats cannot express everything identically.

If POM and `.module` conflict, tools may resolve differently. Inspect published metadata and test with all consumer types that the library commits to supporting.

## 8. Variants and Platform Attributes

A library may offer multiple variants:

- Compile API.
- Runtime artifact.
- Variants compatible with a specific Java level.
- Variants for different platforms or architectures.
- Variants containing additional documentation or metadata.

Gradle Module Metadata can describe variants and attributes that help Gradle pick the right artifact. For example, a consumer requiring JVM 17 can choose a variant compatible with JVM 17 instead of one supporting only JVM 21.

When publishing with the Java Library Plugin, Gradle can include target JVM information in variant metadata based on compile options/toolchain configuration. This allows Gradle consumers to assess compatibility during resolution.

Traditional Maven POMs lack a single universal standard field for every variant attribute. Maven projects typically document the Java baseline and may use Maven Enforcer or internal conventions for checks.

### Publishing the Java Baseline

Consumers need to know the minimum Java version the library requires. For example:

    Requires Java 17 or later.

This information should appear in the README, release notes, and release documentation. If Gradle metadata carries a target JVM attribute, make sure it accurately reflects the actual bytecode.

Do not rely solely on the JDK version installed on the release machine. A library built with JDK 21 can still target Java 17 if compiler options are configured properly; conversely, merely writing Java 17 in the README does not make Java 21 bytecode run on Java 17.

## 9. Metadata Describing the Public API

Consumers need to know which classes, interfaces, methods, and data types form the supported API. A library should distinguish:

- Public API committed to remain stable.
- Internal API, which may change without notice.
- Extension points or SPIs for plugins.
- Deprecated APIs and expected removal timelines.
- Thread-safety behavior, lifecycle, and usage constraints where relevant.

Javadoc helps describe the public API contract. Sources JARs allow consumers to read implementations while debugging, though implementations do not themselves become compatibility contracts.

### Public API Is Not Just `public` Classes

A `public` class may still be an internal detail if the project does not commit to supporting it. Documentation must clarify which packages or modules are considered public API.

If using JPMS, `module-info.java` can declare exports for public packages. However, exports do not replace API documentation or versioning policy.

### Deprecated APIs

When replacing an API, you should:

1. Mark the old API deprecated.
2. Indicate the replacement API.
3. State the expected removal time or version if a policy exists.
4. Provide migration examples.
5. Remove it only in accordance with major version rules or published compatibility policies.

Consumers need this information to plan version upgrades rather than being surprised by breaking changes.

## 10. Sources JAR and Javadoc JAR

Two common supplementary artifacts:

    payment-client-2.4.0-sources.jar
    payment-client-2.4.0-javadoc.jar

The Sources JAR contains source code corresponding to the release. It allows IDEs to display code when debugging or navigating into the library.

The Javadoc JAR contains generated API documentation. IDEs can attach the documentation to the dependency to show method, parameter, and exception descriptions.

These artifacts should not be treated as runtime dependencies of an application. They serve development and documentation.

### Maven Source and Javadoc Artifacts

The Maven Source Plugin and Javadoc Plugin can attach `sources` and `javadoc` classifiers during packaging/deployment.

Example invocation:

    mvn source:jar javadoc:jar deploy

In real projects, configure plugin versions and executions in the POM or release profile so CI publishes artifacts consistently. Verify that the Javadoc build succeeds and classifier artifacts are deployed.

### Gradle Source and Javadoc Artifacts

With the Java plugin:

    java {
        withSourcesJar()
        withJavadocJar()
    }

Gradle can create `sourcesJar` and `javadocJar` to publish alongside the Java component when using maven-publish.

If the library cannot generate clean Javadoc due to warnings or doclint errors, the team needs a clear policy on handling them. Do not publish empty Javadoc or Javadoc that does not correspond to the artifact version.

## 11. Project and Contact Information

Consumers need to know who maintains the library, where to find the source code, and where to report bugs.

Useful details:

- Name and short description.
- Website or documentation page.
- SCM URL and tag corresponding to the release.
- Issue tracker or support page.
- Organization/developer maintainers.
- Channel for reporting security advisories.
- Version support policy.

Maven POM supports fields such as name, description, url, licenses, scm, developers, and issueManagement.

Example:

    <name>Payment Client</name>
    <description>Java client for the Example payment API.</description>
    <url>https://github.com/example/payment-client</url>
    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
            <distribution>repo</distribution>
        </license>
    </licenses>
    <scm>
        <connection>scm:git:https://github.com/example/payment-client.git</connection>
        <url>https://github.com/example/payment-client</url>
        <tag>v2.4.0</tag>
    </scm>
    <issueManagement>
        <system>GitHub Issues</system>
        <url>https://github.com/example/payment-client/issues</url>
    </issueManagement>

This information should point to the exact repository, tag, and support page for the release. A nonexistent SCM tag or one pointing to a different commit weakens traceability.

## 12. License and Usage Rights

Consumers need to know the legal terms for using, modifying, and distributing the library.

Metadata should specify:

- The license of the library itself.
- A link to the license text.
- Licenses of significant dependencies if bundled.
- Notices or attributions that must be retained upon distribution.
- Related restrictions or obligations.

The `licenses` field in the POM is descriptive license metadata; it does not replace bundling the LICENSE, NOTICE, or mandatory notices inside the artifact/repository.

If a library uses multiple dependencies with different licenses, the release team must manage licenses across the entire dependency graph. Consumers may require SBOMs and license reports to evaluate internal policies.

Do not list a generic license in the POM if the actual source, binaries, and dependencies do not comply with that license.

## 13. Release Notes and Changelog

Release notes are among the most important information sources for consumers deciding whether to upgrade versions.

Helpful release notes typically state:

- Version and release date.
- New features.
- Bug fixes.
- Breaking changes.
- Deprecated or removed APIs.
- Dependency or Java baseline changes.
- Changes in default configuration.
- Fixed security vulnerabilities where disclosable.
- Migration instructions and upgrade considerations.

Example:

    ## 2.4.0
    - Added retry configuration for PaymentClient.
    - Fixed timeout handling for asynchronous requests.
    - Requires Java 17 or later.
    - Updated the HTTP transport dependency.
    - Deprecated LegacyPaymentRequest; use PaymentRequest instead.

Release notes should reflect the exact published artifact. If release 2.4.0 has already been issued, do not alter artifact contents under the same coordinates to add changes; release a new version or update release documentation under an audited policy.

### Migration Guide

For major releases, a migration guide should clearly specify:

- Old API and new API.
- How to change configurations.
- Dependency or plugin versions needing upgrades.
- New Java baseline.
- Changed default behaviors.
- Steps required before deployment.

A good migration guide lowers integration costs and enables consumers to upgrade in a controlled manner.

## 14. Checksums and Artifact Integrity

The repository or release pipeline can provide SHA-256 checksums for each artifact.

Example:

    sha256sum payment-client-2.4.0.jar

Or on Windows PowerShell:

    Get-FileHash -Algorithm SHA256 -LiteralPath '.\payment-client-2.4.0.jar'

Consumers downloading the artifact can recompute the digest and compare it with the published value.

Checksums help detect:

- Files corrupted during transfer.
- Artifacts altered after publishing.
- Downloading the wrong file or wrong version.
- Discrepancies between artifacts stored in CI and those in the repository.

Checksums do not prove who released the artifact if an attacker can replace both the file and the checksum. When origin authentication is required, digital signatures or trusted attestation mechanisms are needed.

## 15. Digital Signatures and Publisher Authentication

Artifacts can be signed with the releasing organization's private key. Consumers use the public key or an independently distributed trust system to verify the signature.

With Maven, artifacts can be signed using OpenPGP and published alongside signature files, usually with the `.asc` extension. The Maven GPG Plugin is a common way to integrate artifact signing into the release workflow.

Example GPG signature verification command:

    gpg --verify payment-client-2.4.0.jar.asc payment-client-2.4.0.jar

Verification is only meaningful when the public key is confirmed to belong to the right organization/maintainer. Do not fetch a public key from the same untrusted source and blindly trust the signature.

Never publish the private signing key alongside artifacts or print it to build logs. Private keys should reside in a controlled secret store or signing service, accessible only to authorized release pipelines.

## 16. SBOM for Consumers

A Software Bill of Materials (SBOM) is an inventory of software components contained in a product or artifact.

An SBOM can indicate:

- Component names and versions.
- Package URLs or component identifiers.
- Suppliers/producers.
- Licenses.
- Dependency relationships.
- Component hashes.
- Origin information or external references.

Common formats include CycloneDX and SPDX. SBOMs help consumers inspect dependency graphs, licenses, and impact when a library has a security vulnerability.

### SBOM Must Tie to a Specific Artifact

An SBOM should clearly identify:

- The artifact or product described.
- Version and build ID.
- Creation timestamp.
- SBOM generation tool.
- Scope of included components.
- Whether runtime, test, or build-tool dependencies are included.

An SBOM of a source tree and an SBOM of a binary may differ. If consumers need to know which libraries are actually packaged into the runtime artifact, generate the SBOM from the exact product or corresponding dependency graph.

An SBOM does not replace Maven/Gradle dependency metadata. It serves inventory and analysis; POM or module metadata is still needed for build tools to resolve dependencies.

## 17. Build Provenance and Artifact Origin

Provenance describes where an artifact came from and by what process it was produced. Metadata may include:

- Source repository and commit SHA.
- Tag or release identifier.
- Builder identity.
- CI workflow/job.
- Build tool and JDK versions.
- Key parameters or profiles.
- Dependency lock state.
- Build timestamp.
- Artifact digest.

Provenance helps consumers or release systems trace an artifact back to the source and pipeline that created it.

A self-written `build-info.txt` file inside a JAR can be helpful, but does not independently prove that the information is truthful. Attestations signed by a trusted builder can provide stronger evidence.

When releasing an important library, you might store:

    payment-client-2.4.0.jar
    payment-client-2.4.0.pom
    payment-client-2.4.0.module
    payment-client-2.4.0-sources.jar
    payment-client-2.4.0-javadoc.jar
    payment-client-2.4.0.jar.sha256
    payment-client-2.4.0.jar.asc
    sbom.cdx.json
    provenance.json
    release-notes.md

The actual list depends on repository policy and consumer needs. Files should share consistent names/versions and be linked to the same release.

## 18. Publishing Metadata with Maven

Maven uses a POM to describe artifacts and dependencies. The `maven-deploy-plugin` typically publishes the artifact and POM to the repository configured in `distributionManagement`.

Example library POM:

    <project>
        <modelVersion>4.0.0</modelVersion>
        <groupId>com.example.billing</groupId>
        <artifactId>payment-client</artifactId>
        <version>2.4.0</version>
        <packaging>jar</packaging>

        <name>Payment Client</name>
        <description>Java client for the Example payment API.</description>
        <url>https://github.com/example/payment-client</url>

        <licenses>
            <license>
                <name>Apache License, Version 2.0</name>
                <url>https://www.apache.org/licenses/LICENSE-2.0</url>
            </license>
        </licenses>

        <scm>
            <connection>scm:git:https://github.com/example/payment-client.git</connection>
            <tag>v2.4.0</tag>
        </scm>

        <dependencies>
            <dependency>
                <groupId>org.slf4j</groupId>
                <artifactId>slf4j-api</artifactId>
                <version>2.0.16</version>
            </dependency>
        </dependencies>
    </project>

In real releases, the POM also needs parent/version management, plugin versions, and appropriate repository details. The example above shows only the core metadata consumers need to understand the artifact.

### distributionManagement

Publish repositories can be configured as:

    <distributionManagement>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.com/releases/</url>
        </repository>
        <snapshotRepository>
            <id>company-snapshots</id>
            <url>https://repo.example.com/snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

Corresponding credentials are placed in `settings.xml` with a server id matching the repository id. Do not store tokens or passwords inside committed POMs.

### Deploy

The command:

    mvn deploy

runs the lifecycle up to `deploy` and publishes artifacts/POM according to plugin configuration and `distributionManagement`. If signing artifacts, generating sources/Javadoc, or creating SBOMs is needed, configure those steps in the release pipeline and verify files are published properly.

## 19. Publishing Metadata with Gradle `maven-publish`

Gradle provides the `maven-publish` plugin to publish Java components and POMs.

Groovy DSL example:

    plugins {
        id 'java-library'
        id 'maven-publish'
    }

    group = 'com.example.billing'
    version = '2.4.0'

    java {
        withSourcesJar()
        withJavadocJar()
    }

    publishing {
        publications {
            mavenJava(MavenPublication) {
                from components.java
                pom {
                    name = 'Payment Client'
                    description = 'Java client for the Example payment API.'
                    url = 'https://github.com/example/payment-client'
                    licenses {
                        license {
                            name = 'Apache License, Version 2.0'
                            url = 'https://www.apache.org/licenses/LICENSE-2.0'
                        }
                    }
                    scm {
                        url = 'https://github.com/example/payment-client'
                    }
                }
            }
        }
        repositories {
            maven {
                name = 'companyReleases'
                url = uri('https://repo.example.com/releases/')
                credentials {
                    username = providers.gradleProperty('repoUser').orNull
                    password = providers.gradleProperty('repoToken').orNull
                }
            }
        }
    }

This configuration creates a publication from the Java component and adds POM metadata. Sources/Javadoc JARs are generated to be published with the component.

Credentials should be obtained from Gradle properties or protected secret environments rather than committing real values. Repository URLs and credentials must be configured per release environment.

### Gradle Module Metadata

When publishing a Gradle component via `maven-publish`, Gradle can publish a `.module` file alongside the POM and artifacts if metadata publication is enabled and the repository supports storing that file.

Gradle Module Metadata retains richer variant and dependency information than POM. Gradle consumers can use this metadata to choose suitable variants. Maven consumers continue using the POM.

After publishing, inspect the repository to ensure expected files exist and metadata accurately reflects the component. Do not assume that merely because the publish task succeeded, the POM/`.module` files are complete.

## 20. Checking Metadata Before Publishing

A release pipeline should verify:

- Group, artifact, and version match the release.
- SNAPSHOT is not used for an official release if policy requires immutable versions.
- POM has correct dependencies and scopes.
- Optional dependencies are used properly.
- Java baseline and target JVM reflect actual bytecode.
- Public API and deprecated APIs are documented.
- License, SCM, issue tracker, and project URL are accurate.
- Sources/Javadoc artifacts are generated if required by policy.
- Release notes match actual changes.
- Checksums and signatures are generated for the exact final artifact.
- SBOM/provenance reference the correct build ID, commit, and digest.
- No credentials or sensitive data appear in metadata.

Metadata checks should run on packaged artifacts or a staging repository, not just on source POMs/build scripts.

## 21. Testing Artifact Usage as an Independent Consumer

A useful check is to create a small consumer project that declares only the published coordinates and attempts to compile/test.

Maven consumer example:

    <dependency>
        <groupId>com.example.billing</groupId>
        <artifactId>payment-client</artifactId>
        <version>2.4.0</version>
    </dependency>

Gradle consumer example:

    dependencies {
        implementation 'com.example.billing:payment-client:2.4.0'
    }

The test project should use the staging repository or actual release repository with appropriate access permissions. Verify:

- Dependency resolves from the right source.
- POM and Gradle metadata are readable.
- Public API compiles.
- Transitive dependencies land in the right configurations.
- Runtime smoke tests pass.
- Javadoc and sources can be downloaded if published.
- Java baseline is met.

Do not run tests solely inside the library project itself. The internal build might see source sets or dependencies that real consumers do not have.

## 22. Inspecting Published POM and Gradle Module Metadata

With Maven, download the POM from the staging repository and inspect:

    payment-client-2.4.0.pom

Check groupId, artifactId, version, dependencies, scopes, optional flags, and project info.

With Gradle, inspect:

    payment-client-2.4.0.module

Check variants, attributes, dependencies, constraints, and artifact file names.

You can use the consumer's dependency report:

    mvn dependency:tree

or:

    ./gradlew dependencies --configuration runtimeClasspath

Results must align with the library's contract. If Maven and Gradle consumers receive different graphs, examine the metadata formats and resolution rules of each tool.

## 23. Metadata and API Compatibility

Version metadata only helps consumers choose a release. It does not by itself prove API compatibility.

A library should have a verification process for:

- Public APIs added/removed/changed.
- Public data types changing packages or signatures.
- Methods changing visibility or thrown exceptions.
- Default behavior changes.
- Changes in dependencies exposed in the public API.
- Java baseline increases.
- Module exports/requires changes.

API binary compatibility checkers can be used in CI. Results should be checked against the project's versioning policy.

### Binary Compatibility vs. Source Compatibility

A change may still recompile from source yet break binary compatibility for previously compiled consumers. For instance, changing a method signature or removing a method can cause consumers to hit `NoSuchMethodError` at runtime.

Release notes should document breaking changes and migration steps. For incompatible changes, bump the major version per the project's Semantic Versioning policy.

### Dependency Compatibility

Even when the library's own API does not change, upgrading transitive dependencies can alter the classpath or runtime behavior. Release metadata must reflect accurate dependencies; the release pipeline should test with the published versions.

## 24. Security Metadata and Dependency Inventory

Consumers often need to evaluate a library before permitting its use in production. Helpful security metadata includes:

- SBOM.
- License inventory.
- Dependency versions.
- Security advisories or links to vulnerability pages.
- Release provenance.
- Artifact checksums/signatures.
- Contact or process for reporting vulnerabilities.

Not every vulnerability can be described fully inside a POM. A separate security policy or advisory page can be provided and linked from project documentation.

If a vulnerability is discovered in a dependency, the release team should update the dependency, retest, publish a new version, and clearly describe the impact in release notes. Do not silently modify an old release artifact under the same coordinates to swap a dependency.

## 25. Repository Metadata and Release Immutability

A release version should be immutable:

    com.example.billing:payment-client:2.4.0

always points to the exact same JAR contents and metadata in the release repository.

If the same coordinates are republished with a different JAR or POM:

- Consumer caches may retain the old build.
- Other machines may download the new build.
- Checksums and signatures will no longer match.
- Dependency graphs may change even though coordinates remain identical.
- Investigation and build reproducibility become difficult.

Repository managers should enforce policies preventing release redeployment/overwrites. If there is a bug in an artifact, release a new patch version such as `2.4.1`. For snapshots, update policies can be more flexible, provided timestamp metadata and caching are understood.

## 26. BOM and Platform Metadata

A BOM helps consumers manage multiple dependency versions as a compatible set.

Maven BOM example:

    <project>
        <modelVersion>4.0.0</modelVersion>
        <groupId>com.example.platform</groupId>
        <artifactId>platform-bom</artifactId>
        <version>5.2.0</version>
        <packaging>pom</packaging>
        <dependencyManagement>
            <dependencies>
                <dependency>
                    <groupId>com.example.billing</groupId>
                    <artifactId>payment-client</artifactId>
                    <version>2.4.0</version>
                </dependency>
                <dependency>
                    <groupId>com.example.identity</groupId>
                    <artifactId>identity-client</artifactId>
                    <version>3.1.0</version>
                </dependency>
            </dependencies>
        </dependencyManagement>
    </project>

Consumer imports the BOM:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>platform-bom</artifactId>
                <version>5.2.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

Consumers can then declare managed dependencies without repeating versions.

With Gradle, a BOM can be used via `platform`:

    dependencies {
        implementation platform('com.example.platform:platform-bom:5.2.0')
        implementation 'com.example.billing:payment-client'
        implementation 'com.example.identity:identity-client'
    }

A BOM/platform is version-management metadata; it does not automatically add all managed artifacts to the classpath. Consumers still declare the libraries they actually use.

## 27. Metadata for Multiple Artifact Variants

A library may publish multiple classifiers or variants:

- Main JAR.
- Sources.
- Javadoc.
- Native artifacts for specific platforms.
- Compile/runtime variants.
- Artifacts for test fixtures.

Classifiers in Maven commonly distinguish supplementary artifacts sharing the same base coordinates. The Gradle variant model provides a richer description based on attributes and capabilities.

Consumers need metadata to know which artifact is suitable. If multiple files are published without clear metadata/naming, consumers may download the wrong file or not know how to use it.

Do not use classifiers as an arbitrary substitute for versions. If an artifact has significantly different APIs or behavior, consider separate modules/versions or clearly described variants.

## 28. Release Information Needed in User Documentation

Beyond machine-readable metadata, the documentation page or release README should specify:

1. Maven/Gradle coordinates.
2. Required repositories if not using Maven Central.
3. Java baseline and toolchain requirements.
4. Dependency declaration examples.
5. Optional dependencies or modules.
6. How to configure authentication if a private repository requires it.
7. Main APIs and usage examples.
8. Release notes and migration guides.
9. License and support policy.
10. Links to checksums, signatures, SBOM, and provenance if available.

Example for consumers:

    dependencies {
        implementation 'com.example.billing:payment-client:2.4.0'
    }

If the library is published to a private repository:

    repositories {
        maven {
            url = uri('https://repo.example.com/releases/')
        }
    }

Do not put real usernames/passwords into examples. Use secrets or credential mechanisms appropriate to the build tool.

## 29. Workflow for Releasing a Library with Complete Metadata

A release pipeline can be organized as:

    Choose version and commit
             |
             v
    Compile + unit/integration tests
             |
             v
    Check API compatibility
             |
             v
    Generate JAR + POM/module metadata
             |
             v
    Generate sources/Javadoc
             |
             v
    Generate SBOM and provenance
             |
             v
    Compute checksums and sign artifacts
             |
             v
    Publish to staging repository
             |
             v
    Verify metadata using test consumer
             |
             v
    Promote/publish immutable release
             |
             v
    Publish release notes and documentation

The exact ordering depends on the repository manager and signing process. Some systems sign after publishing to staging; others sign before uploading. What matters is that signatures and checksums correspond to the exact final bytes distributed.

### Staging Repository

Publishing to staging before official release helps verify:

- POM and Gradle Module Metadata.
- Dependency graph.
- Sources/Javadoc.
- Signatures and checksums.
- Consumer compatibility.
- Artifact naming and versioning.

Promote the release only when required checks pass. If staging is not used, test on a dedicated test repository before releasing.

## 30. Checklist for Consumers Receiving a Library

Consumers can evaluate a release with these questions:

| Question | Information to Inspect |
| --- | --- |
| Is this the right library? | Group, artifact/module name, and version |
| Is the release stable or experimental? | Version, release channel, and changelog |
| Is it compatible with current Java? | Java baseline, target JVM/variant |
| Which dependencies are pulled in? | POM, Gradle Module Metadata, dependency report |
| Which APIs are supported? | Javadoc, public API docs, deprecation policy |
| Can it be debugged? | Sources JAR and guides |
| Is the license suitable? | POM license, LICENSE/NOTICE, SBOM |
| Is the artifact intact? | SHA-256 checksum |
| Is the release source trustworthy? | Signature, provenance, and builder identity |
| What are the upgrade risks? | Release notes, migration guide, compatibility report |
| Where to report bugs? | SCM, issue tracker, and security contact |

## 31. Common Metadata Errors

### POM Missing Runtime Dependencies

The library works in the development project, yet consumers hit `NoClassDefFoundError` because a dependency needed at runtime was not published with the right scope.

### Including Test Dependencies in Runtime Metadata

Consumers receive JUnit, Mockito, or unnecessary test utilities. Check test scopes and publish configurations.

### Stating the Wrong Java Baseline

Metadata or documentation says Java 11 while bytecode/variants require Java 17. Consumers may resolve successfully and then fail at compile or runtime.

### Inconsistent POM and Gradle Module Metadata

Maven and Gradle consumers receive different dependency graphs or variants. Inspect the publication component and published metadata.

### Release Version Overwritten

Two consumers declaring the same coordinates download different bytes. Protect the repository against redeployment and release a new version when needed.

### Release Notes Missing Breaking Changes

Consumers upgrade versions unaware that APIs or behavior changed. Clearly document migrations and compatibility.

### Sources/Javadoc Do Not Match Binary

IDEs display source code different from the running bytecode. Publish sources/Javadoc from the same commit and build record as the main artifact.

### Checksum Generated Before Artifact Finalization

The checksum does not match the final distributed file. Compute digests after repackaging/signing/finalization in a unified process.

### Inaccurate License or Provenance

Consumers cannot assess usage rights or origin. Generate metadata from actual inputs and review before release.

## 32. Practical Principles

- Use stable, unique coordinates and versions.
- Keep release artifacts immutable; use a new version when fixes are needed.
- Publish accurate POM and/or Gradle Module Metadata.
- Describe dependencies, scopes, optional flags, and variants accurately.
- Declare Java baseline and platform compatibility.
- Distinguish public API, implementation details, and deprecated APIs.
- Provide appropriate Javadoc, sources, and release notes.
- Publish license, SCM, issue tracker, and support channels.
- Generate checksums for final artifacts; use signatures/provenance when origin verification is needed.
- Provide SBOM and dependency evidence as required.
- Verify metadata using an independent consumer before releasing.
- Keep POM, `.module`, sources, Javadoc, and binary synchronized to the same commit/version.

Release metadata is the contract between the library author and projects consuming the library. POM and Gradle Module Metadata allow build tools to resolve the right artifacts and dependencies; versions, Java baseline, and API documentation help consumers assess compatibility; release notes and migration guides explain changes; checksums, signatures, SBOMs, and provenance support integrity verification, inventory, and origin tracking. A release is truly usable only when this information is accurate, consistent, and tied to the exact published artifact.
