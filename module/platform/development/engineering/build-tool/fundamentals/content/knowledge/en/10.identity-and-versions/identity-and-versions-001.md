# What Is an Artifact: Libraries, Applications, and Accompanying Files

In a Java build process, an **artifact** is a product created and packaged so that another party can use, distribute, deploy, or store it. An artifact can be a library JAR for another project to add as a dependency, an executable JAR to run an application, a WAR to deploy to an application server, a distribution ZIP/TAR containing a program and required files, or a container image.

Therefore, an artifact does not simply mean "a JAR file." What matters is who the artifact is built for, how it is consumed, what accompanying components it requires, and what version information identifies it.

A library and an application may both be built from Java source and both produce a JAR file, yet their usage contracts differ. A library is placed on the classpath by another project to consume its API. An application is launched or deployed as a complete product. Accompanying files such as POMs, Gradle Module Metadata, checksums, signatures, source JARs, Javadoc, licenses, SBOMs, or configuration files help users and distribution systems understand, verify, and use the artifact properly.

## 1. Understanding Artifacts Through Intended Use

An artifact can be defined by three elements:

- **Content:** the file or package containing code, resources, dependencies, metadata, or documentation.
- **Identity:** name, version, file type, classifier, and origin information.
- **Consumption contract:** how users or other systems retrieve and use that product.

For example:

| Artifact | Who Uses It? | How It Is Used |
|---|---|---|
| `orders-domain-1.4.0.jar` | Another Java service | Declare as a dependency and call its API |
| Executable `orders-service-1.4.0.jar` | Runtime or operator | Run with `java -jar` if packaged appropriately |
| `orders-service-1.4.0.war` | Application server or servlet container | Deploy using the WAR model |
| `orders-service-1.4.0-dist.zip` | Installer or deployment system | Extract and run included scripts |
| Container image | Container runtime or orchestration platform | Pull the image and create containers |
| POM or Gradle module metadata | Consumer's build tool | Read dependency and publication information |

An artifact can be produced by a Gradle task, a Maven plugin, a container packaging tool, or a pipeline combining multiple tools. The final artifact is typically pushed to a repository, registry, or storage system for consumers to retrieve.

### 1.1. Not Every File in the Build Directory Is an Artifact

The `build/` directory can contain many files:

- Compiled class files.
- Generated sources.
- Processed resources.
- Test results and reports.
- Temporary files.
- JARs or WARs.
- Distribution ZIPs.
- Metadata for publication.

Some files are intermediate outputs that only feed subsequent tasks. Some files are artifacts meant for distribution. Some files are verification reports. Just because a file resides in `build/` does not mean it is a published product.

There are also artifacts created outside the `build/` directory, such as a container image pushed to a registry or a package published by a release system. Identify an artifact based on the task that creates it and its consumption purpose, not merely on the file's location.

## 2. Java Libraries: Artifacts for Other Projects to Use

A Java library provides code and resources for other projects to use. Consumers usually do not run a library as a standalone program. They declare the library in a dependency configuration, and the build tool downloads the artifact and places it on the compile classpath or runtime classpath depending on the purpose.

For example, a project might declare:

~~~groovy
dependencies {
    implementation 'com.example:orders-domain:1.4.0'
}
~~~

Here:

- `com.example` is the group.
- `orders-domain` is the artifact name.
- `1.4.0` is the version.

The build tool locates the publication with matching coordinates in the configured repositories, reads its metadata, and resolves the required dependencies.

### 2.1. Typical Contents of a Library JAR

A typical library JAR may contain:

~~~text
orders-domain-1.4.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/
    └── example/
        └── orders/
            ├── Order.class
            ├── OrderId.class
            └── OrderStatus.class
~~~

In addition to class files, a JAR may contain:

- Resources the library needs at runtime.
- Default configuration files or schemas.
- Service provider configurations in `META-INF/services/`.
- Metadata used by annotation processors or frameworks.
- Package metadata or Java module information when the project is configured accordingly.

A library JAR typically does not bundle all of its dependencies. Dependencies are described through publication metadata so the consumer's build tool can resolve them separately. This is an important distinction between a regular library and a fat JAR or shaded JAR.

### 2.2. API and Implementation Dependencies

With the Gradle Java Library plugin, you can distinguish between public and internal dependencies:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.example:public-types:2.0.0'
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

`api` is used for dependencies whose types or APIs appear in the library's public API and must be visible to consumers on the compile classpath under the Java Library plugin model. `implementation` is for dependencies needed to implement the library but not exposed as compile dependencies to consumers.

For example, if a public method accepts a `PublicType` from another dependency, that dependency may need to be declared with `api`. If the dependency is only used internally in the implementation, `implementation` is usually more appropriate.

Declaring these properly prevents consumers from receiving unnecessary compile dependencies while avoiding missing-type errors when compiling code that uses the library.

### 2.3. Libraries Need Publication Metadata

When publishing a library to a Maven-compatible repository, the JAR file is usually accompanied by a POM. The POM describes the coordinates and dependencies so Maven or other build tools can consume the publication.

With Gradle, a publication can also provide Gradle Module Metadata, typically with the `.module` extension. This metadata represents variants and dependencies under Gradle's model, which is richer than a POM in many cases.

Consumers should not have to guess which dependencies a library requires. Metadata is an essential part of the artifact's consumption contract.

## 3. Java Applications: Artifacts to Run or Deploy

A Java application is typically built to run as a program or deploy into a runtime environment. Unlike a library, the primary consumer of an application artifact is usually a Java runtime, application server, container platform, or deployment system.

Common forms include:

- An executable JAR containing the application and an appropriate launch mechanism.
- A WAR deployed to an application server or servlet container.
- A distribution ZIP/TAR containing binaries, scripts, libraries, and configuration files.
- A container image containing the runtime, application, and required components according to the chosen packaging approach.

### 3.1. A Regular JAR Is Not Necessarily Standalone-Runnable

The Java plugin provides the `jar` task to package the main source set's outputs into a JAR. This JAR typically contains the project's classes and resources, but does not automatically include all runtime dependencies.

Therefore, the command:

~~~bash
java -jar orders-service.jar
~~~

only works if the JAR has the appropriate structure and manifest, and the required dependencies are available in the way the runtime expects. A library JAR or regular JAR does not necessarily have a main class or bundled dependencies to run standalone.

To run an application, you can use one of these approaches:

- Provide a classpath along with runtime dependencies.
- Package an executable/fat JAR using an appropriate plugin.
- Create an application distribution with launch scripts.
- Package the application into a container image.

### 3.2. Executable JARs and Fat JARs

An executable JAR usually specifies an entry point in its manifest, such as `Main-Class`, or uses a loader mechanism provided by a framework. A fat JAR / uber JAR typically merges dependencies into a single archive or organizes them in a special layout.

With the Spring Boot Gradle plugin, the `bootJar` task creates an executable JAR following Spring Boot's loader structure. A typical layout is:

~~~text
orders-service-1.4.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
└── BOOT-INF/
    ├── classes/
    └── lib/
        ├── spring-core-....jar
        └── ...
~~~

Application classes reside in `BOOT-INF/classes/`, while runtime dependencies usually reside in `BOOT-INF/lib/`. This structure is specific to executable Spring Boot JARs; do not assume every JAR shares this layout.

You can inspect the structure with:

~~~bash
jar tf build/libs/orders-service-1.4.0.jar
~~~

And run the application if the artifact is actually an executable JAR:

~~~bash
java -jar build/libs/orders-service-1.4.0.jar
~~~

### 3.3. WARs and Application Servers

A WAR (Web Application Archive) is a web application packaging format commonly used with servlet containers or application servers. A WAR can contain:

- Web application classes.
- Web resources.
- Dependency libraries in `WEB-INF/lib/`.
- Required deployment descriptors or metadata.
- Static assets.

For example:

~~~text
orders-web.war
├── index.html
├── WEB-INF/
│   ├── classes/
│   ├── lib/
│   └── web.xml
└── ...
~~~

The exact layout depends on the framework and packaging configuration. With the Gradle War plugin, the `war` task creates a WAR from the source sets and configured web application resources. Deployment depends on the target server and the corresponding Jakarta/Servlet API version.

A WAR is not the same as an executable JAR. They have different deployment contracts, so they cannot be substituted for one another simply by renaming the file extension.

### 3.4. Application Distributions

When an application needs to ship with startup scripts, libraries, sample configuration files, or installation documentation, a distribution may be more suitable than a single JAR.

The Gradle Application plugin supports creating application distributions. Common tasks include:

- `installDist`: creates an installed distribution layout in the build output.
- `distZip`: creates a ZIP distribution.
- `distTar`: creates a TAR distribution.

Example structure:

~~~text
orders-service/
├── bin/
│   ├── orders-service
│   └── orders-service.bat
└── lib/
    ├── orders-service-1.4.0.jar
    ├── dependency-a.jar
    └── dependency-b.jar
~~~

A distribution can include the application JAR, dependencies, and launch scripts generated according to the plugin configuration. It is useful when users need to install and run the application without assembling the classpath manually.

### 3.5. Container Images

A Java application can also be released as a container image. An image can contain:

- A base operating system or runtime image.
- An appropriate JRE/JDK.
- The application artifact.
- Dependencies packaged or placed in the filesystem.
- An entry point and default configuration.

An image is typically identified by repository name and tag, or by an immutable digest. For example:

~~~text
registry.example.com/platform/orders-service:1.4.0
registry.example.com/platform/orders-service@sha256:...
~~~

Tags help humans identify versions, but they can be moved or overwritten depending on registry policy. A digest identifies specific image contents. A serious release should record the image digest when exact traceability is required.

A container image is a deployment-level artifact. The JAR inside the image can still be a Java-level application artifact. A pipeline can manage both layers of products.

## 4. Accompanying Artifact Files

The primary artifact alone is not always sufficient for consumers to use or for an organization to release a product safely. Many accompanying files provide metadata, dependencies, documentation, verification capabilities, or operational guidance.

Accompanying files can be grouped as follows:

| Group | Examples | Purpose |
|---|---|---|
| Publication metadata | POM, Gradle Module Metadata | Tell build tools the coordinates, variants, and dependencies |
| Documentation | README, Javadoc, changelog | Help consumers understand usage and changes |
| Source package | Sources JAR | Allow viewing source code corresponding to a library |
| License and notices | LICENSE, NOTICE | Licensing terms and attribution information |
| Integrity and authenticity | SHA-256 checksum, signature | Verify integrity and authenticate origin |
| Software inventory | SBOM | Describe components and dependencies in the product |
| Provenance | Build metadata, attestation | Record the source and process that produced the artifact |
| Runtime support files | Sample configs, scripts, certificate bundles by design | Support installation and operations |

Not all of these files belong inside the JAR. Some are placed alongside the artifact in a repository; some are stored on a release page; some are provided by a registry or pipeline. You should clearly define which files are part of the publication, which are supporting documentation, and which are solely for internal verification.

### 4.1. POM and Gradle Module Metadata

POM XML is the standard metadata format for Maven repositories. A POM can describe:

- Group ID, artifact ID, and version.
- Packaging.
- Dependencies.
- Dependency scopes.
- Project, license, and developer information if declared.
- Other publication information.

Gradle Module Metadata provides a more detailed model of variants and dependencies. For example, a library can publish distinct variants for compile and runtime, or carry target JVM attributes. A Gradle consumer can use this metadata to select the appropriate variant.

If a library is published with missing or incorrect metadata, consumers may encounter dependency resolution errors, missing transitive dependencies, or mismatched variants.

### 4.2. Sources JAR and Javadoc JAR

A library can additionally provide:

- A Sources JAR containing the source code corresponding to the binary.
- A Javadoc JAR containing generated API documentation.

These files enable IDEs to display source code when users navigate into a dependency, or allow developers to read API documentation. They do not replace the binary JAR and are usually not placed on the runtime classpath.

With the Gradle Java plugin, you can enable both artifacts as follows:

~~~groovy
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

When a publication is configured from the Java component, these artifacts can be included in the publication according to the plugin and component configuration.

### 4.3. README, Changelog, License, and NOTICE

Accompanying documentation helps users know:

- What problem the library solves.
- How to declare the dependency.
- Main APIs and usage examples.
- Minimum Java version.
- Notable changes across versions.
- Required license terms and attributions.

For an application distribution, a README or operations guide can describe environment configuration, network ports, environment variables, and how to start/stop the program.

License and NOTICE files must be handled according to the obligations of dependencies and release policies. Do not assume that simply placing a generic LICENSE file satisfies all requirements for every distributed component.

### 4.4. Checksums, Signatures, and Provenance

Checksums, such as SHA-256, help detect file changes when compared against a trusted reference value:

~~~bash
sha256sum orders-service-1.4.0.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash .\orders-service-1.4.0.jar -Algorithm SHA256
~~~

A checksum does not by itself confirm who created the artifact. If both the artifact and checksum are replaced together, they can still match. Digital signatures help verify that an artifact or metadata was signed by a corresponding key. Provenance/attestations record the source, process, or environment that produced the artifact in a format and system used by the organization.

When releasing software, this evidence helps recipients verify downloaded files and trace the build that produced them.

### 4.5. SBOM

An SBOM (Software Bill of Materials) is an inventory of software components in a product, typically including dependencies, versions, and related identifying information. An SBOM helps organizations understand which libraries a product contains for inventory, vulnerability assessment, and dependency risk management.

An SBOM can be published alongside the artifact or stored in the release system. It does not replace the dependency metadata used for build resolution; its primary purpose is to describe the composition of the produced product.

## 5. Artifact Identification: Name, Version, Classifier, and Extension

An artifact needs a stable identity so consumers can retrieve the right product. In a Maven-compatible repository, basic coordinates typically consist of:

- **groupId:** the publisher's group or namespace.
- **artifactId:** the module/product name.
- **version:** the release version.

For example:

~~~text
com.example:orders-domain:1.4.0
~~~

An artifact file in a Maven repository typically follows the naming pattern:

~~~text
artifactId-version[-classifier].extension
~~~

For example:

~~~text
orders-domain-1.4.0.jar
orders-domain-1.4.0-sources.jar
orders-domain-1.4.0-javadoc.jar
orders-domain-1.4.0.pom
orders-domain-1.4.0.module
~~~

A classifier distinguishes variants or auxiliary files sharing the same group, artifact, and version. An extension indicates the file type, such as `jar`, `pom`, `zip`, or `war`.

Do not use classifiers as a substitute for versions. `sources` and `javadoc` are common classifiers used to identify documentation/source files accompanying a binary.

### 5.1. Version Is Part of Product Identity

Versions help consumers choose the right release and help organizations distinguish releases. For example:

- `1.4.0`: a specific release.
- `1.4.1`: a subsequent update.
- `2.0.0`: a version that may contain major breaking changes according to the project's versioning policy.
- `1.5.0-SNAPSHOT`: a development version not yet a stable release under Maven snapshot conventions.

Version increment rules should align with the organization's API compatibility policy and release process. Do not change only the version in the filename while forgetting publication metadata or version information embedded inside the artifact.

### 5.2. Filenames Are Not the Sole Source of Identity

An artifact can be renamed during upload, stored in object storage, or tagged in a container registry. Therefore, store publication coordinates or digests alongside the file. Do not rely solely on the filename to identify a release.

With Maven repositories, group/artifact/version and repository metadata identify the artifact. With container registries, repository name and digest are key identifiers. With distribution ZIPs, filenames usually need to state the product name and version clearly.

## 6. Library Publication with Gradle

A library does not just need to produce a JAR; it also needs to publish its binary and metadata so consumers can resolve dependencies.

Groovy DSL example using Java Library and Maven Publish:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'localBuildRepository'
            url = layout.buildDirectory.dir('repo')
        }
    }
}
~~~

The configuration above:

- Applies the Java Library plugin to create the library component.
- Applies the Maven Publish plugin to configure publications.
- Sets the group and version.
- Enables source and Javadoc artifacts.
- Creates a publication from `components.java`.
- Configures an output repository in the build directory for demonstration.

You can run:

~~~bash
./gradlew publish
~~~

Gradle will generate and publish the components according to the publication configuration. In the example, the repository is located in the project's build directory; this is a local demonstration repository, not a production release configuration.

In real environments, the repository is typically an internal Maven repository or an organizational artifact repository service. Authentication credentials should be obtained from an appropriate secret mechanism, not hard-coded in build scripts or committed to Git.

### 6.1. Consumers Using the Publication

A consumer can configure the repository and dependency:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.example.com/releases')
    }
}

dependencies {
    implementation 'com.example:orders-domain:1.4.0'
}
~~~

The build tool reads metadata to resolve the binary and related dependencies. If the publication has accurate POM or Gradle Module Metadata, consumers do not need to manually download transitive JARs and assemble the classpath by hand.

## 7. Packaging an Application with Gradle

An application can use the Java Application plugin to create a distribution:

~~~groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '1.4.0'

application {
    mainClass = 'com.example.orders.Main'
}
~~~

Common tasks:

~~~bash
./gradlew installDist
./gradlew distZip
./gradlew distTar
~~~

`installDist` creates the distribution in the build output for inspecting the layout. `distZip` and `distTar` create archives for storage or distribution.

For a Spring Boot application, you can apply the Spring Boot Gradle plugin and use the `bootJar` task to build an executable JAR. For a web application requiring a WAR, use the War plugin and configure it for the deployment environment.

The key point is to choose the artifact format based on how the application will be operated. Do not choose a JAR simply because it is a familiar output if the actual runtime requires a distribution or container image.

## 8. Variants and Platform-Specific Artifacts

A publication sometimes has multiple variants. For example:

- Compile and runtime variants of a library.
- Variants targeting a specific Java version.
- Native artifacts for Windows, Linux, or macOS.
- Artifacts for x86_64 or ARM64 architectures.
- Variants for Android or another target platform.

Gradle can model variants through attributes and outgoing configurations. Consumers select the matching variant based on dependency attributes and the consumption environment.

This differs from simply creating multiple files with different names. If a publication needs to support automatic variant selection by consumers, variant metadata must be declared accurately. Classifiers can distinguish files, but they do not replace the entire variant selection model.

For native artifacts, operating system, architecture, ABI, and runtime dependencies must be especially clear. A binary built on Linux does not automatically run on Windows just because both files share the same version.

## 9. How Should Primary Artifacts and Accompanying Files Be Released?

There is no single rule for every product. Classify them by consumer:

| File | Library Publication | Application Release |
|---|---|---|
| Binary JAR/WAR | Required by the publication | Usually the primary product or a distribution component |
| POM / `.module` | Needed for repository-based dependency resolution | Usually not needed to run the app, unless publishing an app component as a dependency |
| Sources JAR | Useful for developers | Usually not needed |
| Javadoc JAR | Useful for API consumers | Usually not needed |
| Runtime dependencies | Metadata describes dependencies; usually resolved separately | Can be packaged inside an executable JAR, distribution, or image |
| README/changelog | Useful for consumers | Useful for installation, upgrades, and operations |
| LICENSE/NOTICE | Must be reviewed per release obligations | Must be reviewed per release obligations |
| Checksum/signature | Supports verifying downloaded files | Supports verifying release artifacts |
| SBOM/provenance | Useful for supply chain | Useful for supply chain and operations |

For libraries, POMs and Gradle Module Metadata are usually critical because consumers' build tools need to read them. For applications, operators typically need the binary/distribution, configuration, scripts, deployment instructions, and release notes. Do not release the exact same set of files for every product type without considering how it is consumed.

## 10. Being Created Does Not Mean Ready for Release

A task succeeding in producing a file only indicates that the task completed according to its configuration. Before releasing, define the product's acceptance criteria:

- The artifact was built from the right source revision.
- Version and coordinates are correct.
- Package type and target platform are correct.
- Required tests and verifications have passed.
- Dependency metadata is appropriate.
- Required accompanying files have been generated.
- No temporary files or sensitive data were accidentally packaged.
- Checksums/signatures/provenance were generated if required by release policy.
- The artifact can be used by consumers or runtimes according to the published contract.

For example, a library JAR might exist yet lack a required public API class. An executable JAR might be built yet lack a mandatory runtime configuration. A distribution ZIP might contain a startup script yet lack executable permissions or reference incorrect paths. Checks must match the artifact type.

### 10.1. Inspecting JAR Contents

You can list the contents:

~~~bash
jar tf build/libs/orders-domain-1.4.0.jar
~~~

Check the manifest:

~~~bash
unzip -p build/libs/orders-domain-1.4.0.jar META-INF/MANIFEST.MF
~~~

For a library, verify the packages, classes, and resources that consumers require. For an executable Spring Boot JAR, verify the loader layout and dependencies. For a WAR, verify `WEB-INF/` contents. For a distribution ZIP, list the archive and verify `bin/`, `lib/`, configs, or required documentation.

### 10.2. Smoke Testing Like Real Consumption

A valuable verification method is testing consumption of the artifact in the exact way end users will:

- Library: create a sample consumer or test fixture, declare the dependency from the repository, and compile code using the API.
- Executable JAR: run using the expected launch command in a test environment.
- WAR: deploy to a compatible application server/container.
- Distribution: extract into a fresh directory and run the script in a clean environment.
- Container image: pull the image by digest and run with the expected environment configuration.

Smoke tests do not replace the test suite, but they catch packaging errors or missing files that internal unit tests cannot see.

## 11. Common Mistakes When Defining Artifacts

| Mistake | Consequence | How to Prevent |
|---|---|---|
| Confusing a library JAR with an executable JAR | Consumers cannot run the file or miss dependencies | Clearly define the product type and packaging task |
| Missing POM or module metadata | Consumers cannot resolve dependencies properly | Publish components and metadata using standard configurations |
| Using wrong group/artifact/version | Consumers download the wrong product or version | Manage coordinates consistently |
| Only renaming the file to represent a new version | Internal or repository metadata mismatches | Update the project version and publication metadata |
| Missing runtime dependencies in a distribution | Application fails at startup | Inspect the classpath or distribution structure |
| Accidentally including test reports in a runtime package | Bloated package or leaked unnecessary info | Separate intermediate outputs from release artifacts |
| Forgetting license/NOTICE | Missing compliance information when distributing | Manage legal files based on dependencies and policy |
| Publishing only a checksum without a trusted source | Cannot verify authenticity | Combine with appropriate signatures or provenance |
| Using mutable container tags without recording digest | Hard to identify the exact deployed image | Record the digest in release metadata |

## 12. Comprehensive Example: Same Source Code, Two Artifact Types

Suppose a repository has two projects:

~~~text
commerce-platform/
├── orders-domain/
│   └── src/main/java/
└── orders-service/
    └── src/main/java/
~~~

`orders-domain` is a library containing shared models and business logic. `orders-service` is an application using that library.

The library can produce a publication:

~~~text
com.example:orders-domain:1.4.0
├── orders-domain-1.4.0.jar
├── orders-domain-1.4.0.pom
├── orders-domain-1.4.0.module
├── orders-domain-1.4.0-sources.jar
└── orders-domain-1.4.0-javadoc.jar
~~~

The application can produce an executable artifact:

~~~text
orders-service-1.4.0.jar
orders-service-1.4.0.jar.sha256
orders-service-1.4.0-sbom.json
orders-service-1.4.0-provenance.json
~~~

If the application is released as a distribution, the file set might be:

~~~text
orders-service-1.4.0-dist.zip
├── bin/
├── lib/
├── conf/
├── README.md
└── LICENSE
~~~

The library publication is resolved as a dependency by the consumer's build tool. The application artifact is used by a runtime or deployment platform. Accompanying files support dependency resolution, documentation, verification, and operations.

Even when the two projects share the same version, each artifact still needs its own identity. Whether versions are synchronized or independent depends on the repository's release policy.

## 13. Naming Rules and Release Organization

Artifact names should immediately tell recipients the product, version, and variant. Some principles:

- Use a stable artifact name consistent with the module or product.
- Use versions according to the project's policy.
- Use classifiers for sources, Javadoc, or file variants when appropriate.
- Use the extension matching the package type.
- Avoid generic names like `final.jar`, `latest.jar`, or `output.zip` in long-term release storage.
- Record repository coordinates or digests alongside the file.
- Do not overwrite immutable releases if repository policy requires unique versions.
- Separate snapshot/development publications from release repositories.

For container images, tags can be human-friendly, while digests identify exact contents. For Maven publications, GAV coordinates are the primary identifier. For distribution ZIPs, filenames usually need clear product names and versions.

## 14. Pre-Release Artifact Definition Checklist

Before handing a product over to consumers or a deployment environment, confirm:

- [ ] Identified whether this is a library, application, or distribution.
- [ ] Selected the right artifact-producing task.
- [ ] The binary contains the right classes and resources.
- [ ] Dependencies are packaged or described properly for the consumption model.
- [ ] Group, artifact, and version coordinates are accurate.
- [ ] Classifier and extension accurately reflect the variant.
- [ ] POM/Gradle Module Metadata is present when the publication requires it.
- [ ] Sources, Javadoc, README, changelog, LICENSE, or NOTICE are provided when needed.
- [ ] Accompanying runtime configs and scripts match the deployment method.
- [ ] Required tests and verifications are complete.
- [ ] Checksums, signatures, SBOM, or provenance are generated per release policy.
- [ ] The artifact has been tested by consuming or launching it the way end users will.
- [ ] Release metadata records the source revision and artifact identity.

## Conclusion

An artifact is a build product packaged for use by a specific consumer. For a Java library, the artifact is typically a JAR alongside dependency metadata and developer-supporting files. For an application, the artifact can be an executable JAR, WAR, distribution, or container image accompanied by configurations and operational documentation. Accompanying files such as POMs, Gradle Module Metadata, Sources/Javadoc, licenses, checksums, signatures, SBOMs, and provenance provide information necessary for consumption, distribution, and verification.

When defining an artifact, start from its intended use and consumer contract. From there, choose the appropriate format, packaging task, version, metadata, and accompanying files. A successfully generated file is only a build output; a releasable artifact requires a clear identity, accurate content, and sufficient information for recipients to both use and verify it.
