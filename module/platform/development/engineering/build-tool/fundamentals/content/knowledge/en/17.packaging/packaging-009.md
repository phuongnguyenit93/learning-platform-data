# Sources, API Documentation, and Auxiliary Artifacts

A Java library is typically released as a JAR containing bytecode and resources so other applications can consume it. However, library users also need to read source code when debugging, view API documentation when integrating, download shared test files, or verify the provenance and integrity of a release. Consequently, a single release can produce multiple artifacts alongside the primary JAR.

Common auxiliary artifacts include a **Sources JAR** containing source code, a **Javadoc JAR** containing HTML API documentation, a test JAR or test fixtures, ZIP/TAR distribution archives, an SBOM, checksums, and signatures. They usually share base Maven coordinates with the primary artifact while being distinguished by a classifier or file extension. The build tool is responsible for generating them from the right inputs, attaching them to the publication, and publishing them under the same version.

This lesson explains the role of each artifact type, how Maven and Gradle generate and publish them, how consumers retrieve the right variants, and what to watch out for so releases are usable, debuggable, and verifiable.

## 1. Primary Artifact and Auxiliary Artifacts

A Maven/Gradle project can produce multiple files from the same source tree. For example, a library might release:

```text
customer-model-1.4.0.jar
customer-model-1.4.0-sources.jar
customer-model-1.4.0-javadoc.jar
customer-model-1.4.0-tests.jar
customer-model-1.4.0.pom
customer-model-1.4.0.module
customer-model-1.4.0.jar.sha256
customer-model-1.4.0.jar.asc
```

This is an illustrative list; not every project produces every file. Typical roles:

| Artifact | Contents | Primary Consumer |
|---|---|---|
| Primary JAR | Bytecode and resources of the library/application | JVM, dependent projects |
| Sources JAR | `.java` files matching the released version | IDEs, developers debugging and reading implementations |
| Javadoc JAR | HTML API documentation generated from Javadoc comments | IDEs, developers integrating the library |
| Test JAR/test fixtures | Shared test classes or test utilities | Other test projects |
| Distribution ZIP/TAR | Application, dependency libraries, scripts, and guides | Deployers/operators |
| POM/Gradle Module Metadata | Coordinates, dependencies, and publication metadata | Maven/Gradle during resolution |
| SBOM | Software Bill of Materials and related details | Security, compliance, operations |
| Checksum | Digest for verifying file contents | Clients or pipelines verifying downloads |
| Signature | Cryptographic proof bound to the artifact | Consumers verifying publisher and integrity |

The primary artifact and auxiliary artifacts are typically built from the same version/release. Publishing them together lets users download the exact source and documentation matching the binary they are using.

## 2. Classifiers and Identifying Auxiliary Artifacts

In a Maven repository, the primary artifact is usually identified by coordinates:

```text
groupId:artifactId:version
```

An auxiliary artifact can add a **classifier** to distinguish a variant:

```text
groupId:artifactId:version:classifier:extension
```

Examples:

```text
vn.acme:customer-model:1.4.0              -> customer-model-1.4.0.jar
vn.acme:customer-model:1.4.0:sources      -> customer-model-1.4.0-sources.jar
vn.acme:customer-model:1.4.0:javadoc      -> customer-model-1.4.0-javadoc.jar
vn.acme:customer-model:1.4.0:tests        -> customer-model-1.4.0-tests.jar
```

A classifier does not replace `groupId`, `artifactId`, or `version`. It identifies a variant released alongside the primary artifact. The extension indicates the file format, such as `jar`, `zip`, or `tar.gz`.

Some common conventions:

- `sources`: source code.
- `javadoc`: HTML API documentation.
- `tests`: test classes or test utilities.
- `all`: often used by some plugins for bundled archives, though not a universal standard classifier across all projects.
- `linux-x86_64`, `windows-x86_64`: project-specific classifiers distinguishing binaries per platform.

Consumers must declare the right classifier when requesting an auxiliary artifact. For example, declaring a dependency on the primary JAR does not make Maven automatically pull the Sources JAR or Javadoc JAR onto the compile/runtime classpath. IDEs can download sources and documentation separately to display upon user request.

## 3. Sources JAR: Source Code Accompanying the Binary

A Sources JAR is an archive containing the `.java` source files corresponding to a released artifact version. The filename typically carries the `-sources.jar` suffix and the `sources` classifier.

Example layout:

```text
customer-model-1.4.0-sources.jar
└── com/
    └── example/
        └── customer/
            ├── Customer.java
            ├── CustomerId.java
            └── CustomerRepository.java
```

A Sources JAR enables IDEs to display source when developers navigate into a dependency's classes, set breakpoints, inspect implementations, or read processing logic. It also helps users understand library behavior when Javadoc alone does not explain enough.

### 3.1. Sources JAR vs. Source Repository

A Sources JAR is only a snapshot of source files packaged for a single version. It does not replace a Git repository:

- It contains no commit history, branches, tags, issues, or pull requests.
- It does not necessarily include all build scripts, CI workflows, and project docs.
- It usually contains only source belonging to the released artifact/module.
- It provides no contribution or review workflow like a VCS.

A Git tag may point to the commit that produced the Sources JAR, yet a Sources JAR and a Git repository serve different purposes.

### 3.2. Which Sources Go Into the Sources JAR?

Typically, a Sources JAR includes sources from the main source set. Projects must decide whether to include:

- Developer-written Java sources.
- Sources generated by annotation processors.
- Sources generated by custom code-generator tasks.
- Submodule sources in multi-module publications.

Generated sources may reside under `target/generated-sources/...` or `build/generated/sources/...`. If the Sources JAR should contain them, configure source sets/source roots or the corresponding plugin. Do not assume all generated sources are automatically included in the archive.

Do not place test sources into a production Sources JAR unless intentional. Test sources are typically released separately or kept in the source repository.

### 3.3. The Sources JAR Must Match the Binary

The Sources JAR must be created from the exact same commit, version, and source configuration as the binary JAR. If the binary was built from tag `v1.4.0` while the Sources JAR was created from a development branch after that tag, IDEs may display code that does not match the bytecode being debugged.

Release pipelines should build binaries, sources, and documentation from the same checkout and version. Do not manually upload a Sources JAR built at another time and attach it to an existing release coordinate.

## 4. Javadoc JAR: Packaged API Documentation

A Javadoc JAR is an archive containing HTML generated by the Javadoc tool from source code and Javadoc comments. The filename typically has the `-javadoc.jar` suffix and the `javadoc` classifier.

Example layout:

```text
customer-model-1.4.0-javadoc.jar
├── index.html
├── overview-tree.html
├── allclasses-index.html
├── com/
│   └── example/
│       └── customer/
│           ├── Customer.html
│           └── CustomerRepository.html
├── element-list
└── resources/
```

Exact filenames and HTML structure vary with the JDK/Javadoc tool version. What matters is that the Javadoc JAR holds generated documentation, not source code and not application bytecode.

### 4.1. Javadoc Comments

Javadoc extracts information from `/** ... */` comments attached to classes, interfaces, methods, constructors, fields, and packages/modules.

Example:

```java
/**
 * Finds a customer by identifier.
 *
 * @param id the customer identifier to look up
 * @return the customer if present
 * @throws IllegalArgumentException if id is null
 */
public Optional<Customer> findById(CustomerId id) {
    // implementation
}
```

Javadoc can generate API description pages, hierarchies, packages, methods, and links between data types. Common tags:

| Tag | Purpose |
|---|---|
| `@param` | Describes a method/constructor parameter or type parameter |
| `@return` | Describes the return value |
| `@throws` / `@exception` | Describes exceptions that may be thrown |
| `@since` | Indicates the API version in which the element was added |
| `@deprecated` | Marks an API as no longer recommended and notes the replacement |
| `@see` | References related APIs or documentation |
| `{@link ...}` | Links inline to another API type/member |
| `{@code ...}` | Renders an inline code snippet |
| `{@inheritDoc}` | Inherits documentation from a super-declaration where appropriate |

Good Javadoc describes the usage contract, input preconditions, results, side effects, exceptions, and API constraints. Merely repeating the method name or writing generic comments does not help integrators understand behavior.

### 4.2. Javadoc for Public APIs vs. Internal APIs

Published libraries should prioritize documenting public/protected APIs intended for consumers. With the module system, Javadoc options can control which packages appear in documentation. Internal APIs should not inadvertently become contracts users rely on.

Documentation must stay synchronized with the binary version. When APIs change, the Javadoc JAR must be regenerated for that release; never attach documentation from another version.

### 4.3. Linking to Dependency Javadoc

Javadoc can link to external API docs using the `-link` option or corresponding plugin configuration. For example, a library's docs can link to Java SE APIs or dependency Javadocs.

External links let readers jump from dependency types to official docs. However, builds may become network-dependent if the plugin needs to fetch package lists/element lists from URLs. For offline or restricted-network CI, plan how external docs are supplied and how warnings/errors are handled.

## 5. Maven: Creating a Sources JAR

The Maven Source Plugin creates a source archive and can attach it to the project publication. Configuration usually sits under `build/plugins` in the POM:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The `jar-no-fork` goal creates the Sources JAR and attaches it to the project so publish phases like `install` or `deploy` handle it alongside the primary artifact. You can run the goal directly or via the configured lifecycle:

```bash
./mvnw clean package
```

After building, inspect `target/` to confirm a `*-sources.jar` file exists. Exact timing and naming depend on plugin configuration and lifecycle execution.

### 5.1. Including Generated Sources in the Sources JAR

If the project has sources generated by annotation processors or code generators, confirm those source roots are registered with the Maven project/compiler plugin. The Source Plugin has options for processing source roots added during the build. Exact integration depends on the generator and plugin version.

Do not manually copy all `target/generated-sources` folders into the source archive. Include only sources belonging to APIs/implementations the project intends to release, avoiding intermediate files or internal-only generated sources.

## 6. Maven: Creating a Javadoc JAR

The Maven Javadoc Plugin generates HTML documentation and provides the `jar` goal to package it into a Javadoc JAR. Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

When the matching package lifecycle runs, the plugin generates HTML, packages it, and attaches the `javadoc` classifier. You can run:

```bash
./mvnw clean package
```

or invoke the Javadoc goal directly during development:

```bash
./mvnw javadoc:javadoc
```

The `javadoc:javadoc` goal builds documentation in the output directory without necessarily attaching a Javadoc JAR for publishing. To release the `javadoc` classifier, use `javadoc:jar` or the corresponding execution.

### 6.1. Configuring Javadoc for Complex APIs

Some projects require extra configuration:

- `source` or `release` matching the Java version.
- `links` to Java platform or dependency Javadocs.
- `doclint` to check documentation syntax and completeness.
- `failOnError`/`failOnWarnings` per project quality policy.
- Including/excluding packages or source files.
- Source and documentation encoding.

Condensed configuration example:

```xml
<configuration>
    <source>21</source>
    <encoding>UTF-8</encoding>
    <doclint>all</doclint>
    <links>
        <link>https://docs.oracle.com/en/java/javase/21/docs/api/</link>
    </links>
</configuration>
```

Parameter names and how they pass to the Javadoc tool depend on the Maven Javadoc Plugin version. When upgrading JDKs, verify plugin compatibility with that JDK and whether doclint options remain valid.

### 6.2. Javadoc Failures from Comments or Dependencies

Javadoc can fail even when compilation succeeds, for example:

- Linking to a nonexistent type or one absent from the doclet classpath.
- A `@param` tag not matching parameter names.
- Invalid HTML inside comments.
- The Javadoc tool failing to reach an external link's docs.
- Modules/packages not selected properly when Javadoc runs.

Handle warnings/errors according to project policy. If certain errors from external dependencies must be temporarily suppressed, configure exclusions purposefully while keeping your library's own API documentation clean.

## 7. Gradle: Creating a Sources JAR

The Gradle Java plugin can build a Sources JAR via `withSourcesJar()`. When enabled, the plugin registers a `sourcesJar` task and adds the source artifact to the Java component's outgoing variants/publication.

Kotlin DSL example:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "vn.acme"
version = "1.4.0"

java {
    withSourcesJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

Gradle registers the `sourcesJar` task. Run:

```bash
./gradlew sourcesJar
```

or:

```bash
./gradlew build
```

The file typically appears in `build/libs/` with the `sources` classifier, e.g. `project-1.4.0-sources.jar`.

`withSourcesJar()` reads sources from the main source set per Java plugin configuration. If there are generated sources or additional source directories, register them with the appropriate source set so the artifact reflects intended contents.

## 8. Gradle: Creating a Javadoc JAR

The Gradle Java plugin can build a Javadoc JAR via `withJavadocJar()`. This option registers a `javadocJar` task and attaches Javadoc documentation to the outgoing Java component.

Example:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

Related tasks:

```bash
./gradlew javadoc
./gradlew javadocJar
```

The `javadoc` task generates HTML in the build output; `javadocJar` packages the HTML into an archive with the `javadoc` classifier. If you want to publish documentation, ensure `withJavadocJar()` or an equivalent publication setting is enabled.

### 8.1. Configuring the Javadoc Task

You can configure the `Javadoc` task to adjust encoding, source level, links, and doclint:

```kotlin
tasks.withType<Javadoc>().configureEach {
    options.encoding = "UTF-8"
    (options as StandardJavadocDocletOptions).apply {
        links("https://docs.oracle.com/en/java/javase/21/docs/api/")
        addBooleanOption("Xdoclint:all", true)
    }
}
```

This example demonstrates configuring the `Javadoc` task using Kotlin DSL. Import the relevant types or use the APIs exposed by Gradle; doclet options may vary by JDK. Consult the Javadoc tool documentation for your target JDK version.

## 9. Publishing Sources/Javadoc Alongside the Publication

Creating files in `build/libs/` or `target/` does not automatically mean those artifacts are published. The build must attach the artifacts to a publication or configure deployment so the repository receives them.

### 9.1. Maven

When the Source Plugin and Javadoc Plugin attach classifiers to the Maven project, `install` and `deploy` phases can install/publish auxiliary artifacts alongside the primary artifact:

```bash
# Install into local repository for testing
./mvnw clean install

# Publish to the configured remote repository
./mvnw clean deploy
```

Normally the repository receives the primary JAR, POM, Sources JAR, and Javadoc JAR if their corresponding executions ran cleanly. If a plugin creates a file without attaching the artifact, the file may sit in `target/` without being deployed.

### 9.2. Gradle

When using `maven-publish` and `from(components["java"])`, the Java component carries binary, sources, and Javadoc variants enabled by `withSourcesJar()`/`withJavadocJar()`.

Publish to Maven Local:

```bash
./gradlew publishToMavenLocal
```

Publish to the configured repository:

```bash
./gradlew publish
```

Specific task names depend on publication and repository names, such as `publishMavenJavaPublicationToCompanyRepository`. Use `./gradlew tasks --all` to inspect exact task names.

When a publication is constructed manually instead of `from(components["java"])`, declare auxiliary artifacts explicitly. Otherwise `sourcesJar` or `javadocJar` may be built yet never appear in the repository.

## 10. Test JARs and Test Fixtures

Some libraries want to share test utilities across modules, such as data-building fixtures, mock servers, or test helpers. You can release a separate test JAR, while avoiding putting test-only classes into production artifacts.

### 10.1. Maven Test JAR

The Maven JAR Plugin provides the `test-jar` goal to package test classes as an artifact with the `tests` classifier:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <goals>
                <goal>test-jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Consumers can declare the test artifact using the matching type/classifier:

```xml
<dependency>
    <groupId>vn.acme</groupId>
    <artifactId>customer-model</artifactId>
    <version>1.4.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
```

Test JARs are normally used only in `test` scope. Consumers still must declare needed production dependencies; do not assume a test JAR carries all runtime dependencies of the library.

### 10.2. Gradle Test Fixtures

Gradle provides the Java Test Fixtures plugin to organize test utilities as a dedicated source set:

```kotlin
plugins {
    `java-library`
    `java-test-fixtures`
}
```

Test fixtures usually reside in:

```text
src/testFixtures/java/
src/testFixtures/resources/
```

Other modules can consume fixtures via the matching dependency helper, for example:

```kotlin
dependencies {
    testImplementation(testFixtures(project(":customer-model")))
}
```

The Test Fixtures plugin creates a distinct variant for fixtures and supports publishing/consuming through Gradle metadata. When publishing to a Maven repository for Maven consumers, understand how the variant maps to classifiers/metadata and confirm consumer compatibility. Test fixtures are test-support APIs, not default production APIs.

## 11. Distribution Archives: ZIP and TAR

Beyond JARs, an application may need a distribution bundle containing:

- The application JAR.
- Runtime dependencies inside a `lib/` directory.
- Launch scripts.
- Sample configuration files.
- README, license, and notices.
- Operational or migration helper files.

A distribution might have the layout:

```text
order-service-1.4.0/
├── bin/
│   ├── order-service
│   └── order-service.bat
├── lib/
│   ├── order-service-1.4.0.jar
│   ├── jackson-databind.jar
│   └── logging.jar
├── conf/
│   └── application.properties.example
├── README.md
├── LICENSE
└── NOTICE
```

Distribution archives are normally published as `.zip` or `.tar.gz`. They differ from JARs: an archive can contain arbitrary files and scripts, whereas a JAR is a Java package with specific structure/metadata.

### 11.1. Gradle Application Plugin and Distribution Plugin

Gradle's Application plugin can build a distribution containing the application JAR, runtime dependencies, and launcher scripts:

```kotlin
plugins {
    application
}

application {
    mainClass = "com.example.order.Main"
}
```

Common tasks:

```bash
./gradlew installDist
./gradlew distZip
./gradlew distTar
```

`installDist` builds the distribution layout inside the build directory; `distZip` and `distTar` create the corresponding archives. Contents follow application distribution conventions and can be customized via `distributions`.

Example adding documentation files:

```kotlin
distributions {
    main {
        contents {
            from("README.md")
            from("LICENSE")
            into("conf") {
                from("src/dist/conf")
            }
        }
    }
}
```

Never place configuration containing secrets or developer-machine-only files into a distribution. Package sample files and let the deployment environment supply real values.

### 11.2. Maven Assembly Plugin

The Maven Assembly Plugin can build ZIP/TAR archives from a descriptor. For instance, an assembly descriptor might specify:

```xml
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0">
    <id>distribution</id>
    <formats>
        <format>zip</format>
        <format>tar.gz</format>
    </formats>
    <includeBaseDirectory>true</includeBaseDirectory>
    <dependencySets>
        <dependencySet>
            <outputDirectory>lib</outputDirectory>
            <scope>runtime</scope>
        </dependencySet>
    </dependencySets>
    <fileSets>
        <fileSet>
            <directory>src/dist</directory>
            <outputDirectory>/</outputDirectory>
        </fileSet>
    </fileSets>
</assembly>
```

A full descriptor can also configure file permissions, includes/excludes, output names, and dependency filtering. Include only needed runtime dependencies in the archive; omit test dependencies or build-time processors unless the application uses them at runtime.

## 12. SBOM: Software Bill of Materials

An SBOM (Software Bill of Materials) is a structured document listing the software components inside a product. An SBOM can record:

- Component names and versions.
- Package URLs (`purl`) or package identifiers.
- Suppliers and origin info where available.
- Dependency relationships among components.
- Licenses and copyright info when identified.
- Hashes or artifact verification info if supported by tooling.

Common formats include CycloneDX and SPDX. An SBOM can be released as a separate JSON/XML file, attached to the release, or stored in an artifact/security management system.

An SBOM is neither Javadoc nor a plain dependency tree. It serves component inventory, vulnerability assessment, license tracking, and provenance traceability. Generate SBOMs from the actual resolved dependency graph and artifacts of that exact release; relying only on direct dependency declarations can miss transitive dependencies.

In Maven/Gradle, plugins or dedicated tools can generate SBOMs in CI. Store the SBOM alongside the same version as the primary artifact and clarify which build variant, profile, or platform it describes.

## 13. Artifact Checksums and Signatures

Checksums and signatures may both accompany artifacts, yet serve distinct goals.

### 13.1. Checksums

A checksum is a digest computed from file contents, commonly SHA-256 or SHA-512. Consumers download the artifact and recompute the digest to verify the file was not altered or corrupted in transit.

Examples generating SHA-256:

```bash
# Linux
sha256sum customer-model-1.4.0.jar

# macOS
shasum -a 256 customer-model-1.4.0.jar

# Windows PowerShell
Get-FileHash customer-model-1.4.0.jar -Algorithm SHA256
```

A checksum only confirms contents match the compared digest. If an attacker can replace both the artifact and the checksum file at the same unauthenticated location, a checksum alone does not prove a trusted publisher.

### 13.2. Digital Signatures

A digital signature binds artifact contents to the publisher's signing key. For JARs, the JDK provides `jarsigner` to sign and verify archives. Some repositories/pipelines also use detached signatures, such as `.asc` files produced by a compatible signing system.

Consumers must verify the signature and trust the public key/certificate according to policy. Seeing a signature file next to a JAR does not by itself mean the artifact was verified.

Never commit private keys or keystore passwords into a source repository. Release CI should retrieve keys from a secret manager/HSM or organizational key-protection system, restrict signing permissions, and keep audit logs.

## 14. Publication Metadata: POM and Gradle Module Metadata

Artifact repositories store metadata alongside binaries so build tools know how to consume artifacts.

**Maven POM** describes coordinates, dependencies, scopes, packaging, and other metadata. When Sources/Javadoc JARs are published with classifiers, Maven consumers can fetch those files via the corresponding coordinates/variants.

**Gradle Module Metadata** typically has a `.module` extension and describes variants, capabilities, attributes, and dependencies under Gradle's model. It can express multi-variant publications more accurately than traditional Maven POMs.

A Gradle publication can produce both a POM and Gradle Module Metadata depending on configuration/repository. Gradle consumers can leverage rich metadata; Maven consumers primarily rely on POM and artifact/classifier coordinates.

Metadata does not replace JARs. It describes how to resolve and select artifacts. If metadata advertises a variant or classifier whose corresponding file was not published, consumers can fail when resolving or downloading the artifact.

## 15. Maven: Checking and Publishing All Artifacts

After configuring the Source Plugin, Javadoc Plugin, and auxiliary plugins, you can run:

```bash
./mvnw clean package
```

List the output directory:

```text
target/
├── customer-model-1.4.0.jar
├── customer-model-1.4.0-sources.jar
├── customer-model-1.4.0-javadoc.jar
└── ...
```

Inspect individual files:

```bash
jar --list --file target/customer-model-1.4.0-sources.jar
jar --list --file target/customer-model-1.4.0-javadoc.jar
```

Then publish:

```bash
./mvnw deploy
```

For a complete release, ensure every artifact-attaching execution ran cleanly before the `deploy` phase. Running a goal manually to generate a file without attaching it to `MavenProject` may result in `deploy` uploading only the primary artifact and skipping auxiliary files.

In multi-module Maven builds, each module can have its own primary and auxiliary artifacts. Place plugin executions in the appropriate parent or declare them on modules meant to be published, avoiding accidental Javadoc/test artifact creation for unpublished modules.

## 16. Gradle: Checking and Publishing All Artifacts

With the Java plugin, you can run:

```bash
./gradlew clean jar sourcesJar javadocJar
```

Check outputs in `build/libs/`. When a publication uses `from(components["java"])`, enabled sources/Javadoc variants can be included in the Maven publication.

Test-publish to the local Maven repository:

```bash
./gradlew publishToMavenLocal
```

Then inspect coordinates under:

```text
~/.m2/repository/<group path>/<artifact>/<version>/
```

When publishing remotely, check the specific publication task, credentials, and repository endpoint. Do not assume that because `jar`, `sourcesJar`, and `javadocJar` ran, all files automatically appear on the remote; verify that the publication actually includes those artifacts.

## 17. Synchronizing Versions and Provenance

The binary, sources, Javadoc, SBOM, and distribution archive should all reflect a single release. For example:

```text
Git tag:             customer-model-v1.4.0
Source commit:       <commit hash>
Maven coordinate:    vn.acme:customer-model:1.4.0
Binary:              customer-model-1.4.0.jar
Sources:             customer-model-1.4.0-sources.jar
Javadoc:             customer-model-1.4.0-javadoc.jar
SBOM:                customer-model-1.4.0.cyclonedx.json
Checksum:            customer-model-1.4.0.jar.sha256
Signature:           customer-model-1.4.0.jar.asc
```

Pipelines should generate all artifacts from the same commit and record build metadata such as JDK, build tool version, dependency graph, build number, and repository destination if needed. This lets consumers identify the running binary, developers open matching sources, and security teams reconcile SBOMs.

Published release versions should be immutable. If sources or Javadoc change after release, cut a new version or follow an organization-approved release correction process; never silently replace files under existing release coordinates.

## 18. Reproducible Artifacts and File Creation Timestamps

For two builds with identical source and configuration to yield consistent or byte-identical artifacts, control factors that affect archives:

- Entry ordering in ZIP/JAR files.
- File entry timestamps.
- JDK and build plugin versions.
- Encoding and locale.
- Whether generated documentation embeds dates/times or machine paths.
- Resolved dependencies and plugins.
- Build metadata written into manifests or metadata files.

Reproducibility does not mean every file is byte-for-byte identical if the pipeline intentionally embeds timestamps or build IDs. When reproducibility is needed, enable reproducible archive features of your build tool/plugins, pin tool and dependency versions, and avoid embedding absolute paths or unstable environment data in artifacts.

Sources JARs and Javadoc JARs should follow the same principles. If the binary is reproducible yet Javadoc embeds current timestamps or environment-dependent links, auxiliary artifacts can still differ across builds.

## 19. Common Errors When Releasing Auxiliary Artifacts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| IDE fails to download sources | Sources JAR not published or wrong classifier | Check `*-sources.jar` and publication |
| IDE shows no API docs | Javadoc JAR missing or Javadoc goal only wrote local HTML | Use goal/variant that attaches Javadoc JAR and publish |
| Source mismatches bytecode | Sources JAR built from different commit/version | Build all artifacts from the same checkout/release |
| Javadoc build fails | Invalid comment/tag/HTML/link/module configuration | Check Javadoc logs, doclint, and external links |
| File exists in `target/` yet missing from remote repository | Artifact not attached or publication omitted it | Check Maven executions / Gradle publication components |
| Consumer fails to resolve test JAR | Wrong classifier/type or artifact not published | Check dependency coordinates and repository contents |
| Distribution lacks dependencies | Archive descriptor grabbed only main JAR or wrong scope | Check runtime dependency set and ZIP/TAR contents |
| SBOM mismatches artifact | Generated from different profile/variant or timing | Generate SBOM from exact release build and record version metadata |
| Checksum mismatch | File modified after computing digest or corrupted download | Recompute from final artifact after all packaging/signing steps |
| Invalid signature | Archive modified after signing or wrong key/certificate | Sign last and verify against the final released file |

## 20. Suggested Release Workflow

A Java library release pipeline can run in this order:

```text
Checkout release tag / commit
          |
          v
Set up pinned JDK and build tool
          |
          v
Resolve dependencies and clean build
          |
          v
Compile + test + quality checks
          |
          v
Build primary JAR/WAR
          |
          +--> Build Sources JAR
          |
          +--> Build Javadoc JAR
          |
          +--> Build test artifact if needed
          |
          +--> Build distribution archive if needed
          |
          +--> Generate SBOM/provenance if required by policy
          |
          v
Inspect artifact contents and metadata
          |
          v
Compute checksums / sign artifacts
          |
          v
Publish under same version to artifact repository
          |
          v
Record release metadata and link to source commit
```

The order of signing and checksum generation must follow repository/publisher workflows. If any step alters a file after checksums or signatures were produced, regenerate verification data for the final contents.

Not every project needs every artifact. Public libraries generally benefit from publishing Sources JARs and Javadoc JARs; internal applications may need distribution ZIP/TAR archives; security pipelines may require SBOMs and signatures. Pick artifacts based on how consumers use the product.

## 21. Key Takeaways

- Primary artifacts are usually JARs/WARs; auxiliary artifacts supply sources, API docs, test utilities, distributions, or verification data.
- Classifiers like `sources`, `javadoc`, and `tests` distinguish variants under the same GAV; they do not replace primary coordinates.
- A Sources JAR holds source code for the released version, contains no Git history, and does not replace a source repository.
- A Javadoc JAR holds HTML generated from Javadoc comments; it helps consumers understand APIs without reading implementations.
- Maven Source Plugin and Maven Javadoc Plugin can attach auxiliary artifacts so `install`/`deploy` release them alongside the binary.
- Gradle's Java plugin supports `withSourcesJar()` and `withJavadocJar()`; publications must pull variants from the Java component or declare artifacts explicitly.
- Test JARs/test fixtures share test code and must not be confused with production APIs.
- Distribution ZIP/TAR bundles can hold the application, runtime libraries, launchers, sample configuration, and documentation.
- SBOMs, checksums, and signatures serve inventory, verification, and provenance; each has a distinct role.
- Build all artifacts from the same commit/version, inspect publications, and keep release artifacts immutable.

When preparing to release a Java library, identify whether consumers need binaries, sources, API docs, or distribution bundles as well. Configure the build to generate the right artifacts, attach them to the same publication, and publish from a single checkout/version. That ensures developers can debug with matching sources, integrate using accurate Javadoc, and operations have complete metadata to verify and trace the release.
