# Distinguishing Apache Maven, Maven Central, and Central Publisher Portal

## 1. Why Are These Three Names Easily Confused?

When developing a Java or Kotlin library, we often hear phrases like "build with Maven", "the library is on Maven Central", and "push the release through Central Portal". These three phrases refer to **three components at different positions in the JVM library distribution chain**:

- **Apache Maven** is a tool running on a developer machine or CI runner to manage projects, resolve dependencies, and execute build steps.
- **Maven Central** (the Central Repository) is the public repository where users download published library versions along with their metadata.
- **Central Publisher Portal** is the system for **publishers**: registering and verifying namespace ownership, receiving release packages, checking requirements, and promoting valid versions to Maven Central.

Key takeaway: **the tool that builds artifacts, the repository that stores artifacts, and the portal that receives releases are three separate roles**. A project using Gradle can still download dependencies from Maven Central and publish libraries to it via the Central Publisher Portal workflow.

### Learning Objectives

After this lesson, learners can:

1. Point out who uses each component, what it is used for, and what data passes through that component.
2. Explain how GAV coordinates help build tools find the right library in Maven Central.
3. Describe the journey from a local build to a public version downloaded via Maven or Gradle.
4. Distinguish **build**, **install**, **upload**, **validate**, and **publish** operations to diagnose publishing errors in the right place.

## 2. Quick Comparison of the Three Components

| Criterion | Apache Maven | Maven Central | Central Publisher Portal |
| --- | --- | --- | --- |
| Nature | Build and project management tool | Public artifact/metadata repository | Portal and service managing the publishing workflow |
| Primary audience | Developers, CI machines | Library consumers; build tools | Library owners, release CI/CD operators |
| Common inputs | Source code, POM files, dependencies, plugins | Published artifacts and dependency download requests | Namespace details, credentials, artifact bundle, and signatures |
| Outputs | JARs, test reports, metadata, or a deployment request if configured | Distributes JARs/POMs and related files by version | Deployments validated, approved, and published to Central |
| Where used | Maven CLI commands, e.g. `mvn package` | Repository URLs such as `https://repo.maven.apache.org/maven2/` | Website `https://central.sonatype.com/` plus publishing APIs/plugins |
| Is Maven mandatory to participate? | No: you can build with Gradle | No: Maven, Gradle, and other tools all work | No: can connect via Maven plugin, API, bundle upload, or compatible solutions |

The name **Maven Central** reflects the ecosystem and repository format; it does not mean Apache Maven must be installed to use this repository. Similarly, **Central Publisher Portal** is not where source code is compiled instead of Maven/Gradle.

## 3. Apache Maven: Building Artifacts and Resolving Dependencies

Apache Maven organizes projects around the **Project Object Model (POM)**, typically the **pom.xml** file in the root directory. The POM declares project coordinates, dependencies, plugins, build configuration, and metadata. Maven uses a **lifecycle** along with plugins to execute corresponding tasks.

For example, a hypothetical library has coordinates:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>
</project>
~~~

Here, **com.example:telemetry-core:1.2.0** is the **GAV** coordinate (*groupId:artifactId:version*). Names and domains are illustrative only; real publishing requires an authorized namespace.

Several commands help distinguish each state:

~~~bash
mvn clean package
mvn verify
mvn install
mvn deploy
~~~

- **package**: compiles, runs relevant lifecycle steps, and packages outputs, such as creating a JAR file in the `target` directory.
- **verify**: runs additional verification steps in the lifecycle, if the project configures corresponding plugins.
- **install**: places the newly built artifact into the machine's **local Maven repository**, typically under `~/.m2/repository`, so other local projects can use it.
- **deploy**: the Maven phase for sending artifacts to a configured publishing system; **this command by itself does not guarantee appearance on Maven Central**. With the Central Portal workflow, you must integrate the right publishing plugin/mechanism and wait for validation and publication steps.

When a project uses external dependencies, Maven usually fetches artifacts from the local cache first; if absent, the tool queries appropriate remote repositories, typically including Maven Central. Thus Maven can both **consume** libraries and participate in **preparing and submitting** libraries for publication.

## 4. Maven Central: Distribution Repository for Consumers

Maven Central is a **repository** containing open-source libraries for the JVM ecosystem, accompanied by POMs and related files. It stores public **releases**; releases with the same GAV coordinates are kept immutable and cannot be arbitrarily overwritten with new contents.

### GAV Determines Artifact Path and Identity

As an illustrative example, with coordinate **com.example:telemetry-core:1.2.0**, a typical Maven repository organizes files as follows:

~~~text
com/example/telemetry-core/1.2.0/
├── telemetry-core-1.2.0.pom
├── telemetry-core-1.2.0.jar
├── telemetry-core-1.2.0-sources.jar
├── telemetry-core-1.2.0-javadoc.jar
└── ... corresponding signature and checksum files
~~~

The **groupId** replaces dots with slashes in the path. **artifactId** identifies the project component and **version** identifies the release. The directory above is a structural example; **it does not mean this hypothetical artifact has been published**.

On the consumer side, Maven downloads the dependency by adding it to the POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
~~~

When using Gradle (Kotlin DSL), the semantically equivalent syntax is:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.2.0")
}
~~~

Both snippets above describe the **consuming side** of a library. They do not grant upload permissions and do not create a release on Maven Central.

### What Do Consumers Actually Download?

Users do not just need the JAR. Maven/Gradle also read the **POM and dependency metadata** to determine indirect libraries (*transitive dependencies*). Files such as sources JARs or Javadoc JARs aid reading source code and documentation in IDEs. Signatures and checksums are used to verify provenance or file integrity in corresponding steps.

Finding a version on the search page is not enough to confirm the entire consumption workflow is sound: you must test resolving the **exact GAV** from the public repository and verify both artifacts and metadata.

## 5. Central Publisher Portal: Verifying Publishers and Promoting Releases to Central

**Central Publisher Portal** is the publishing workflow provided by Sonatype. Publishers use Central Portal to manage **namespaces**, verify publishing permissions, submit artifact bundles, inspect validation results, and control releases. Central Portal also has other lookup/management functions; here we focus on the part for **publishers**.

### Step 1: Have a Verified Namespace

For example, to publish under **com.example**, the publisher must prove control of the **example.com** domain, typically using a DNS TXT record requested by the Portal. For source-hosting account-based namespaces such as **io.github.<account-name>**, the verification process depends on the provider and login method.

**The namespace determines the groupId scope you are allowed to publish**, rather than merely typing any arbitrary `groupId` into a POM and gaining rights to it. This step helps prevent one team from publishing libraries under another organization's identity.

### Step 2: Prepare the Complete Artifact Set

A typical JAR library release requires:

- **POM** containing GAV, name, description, project URL, license, developers, source code management (SCM) info, and accurate dependencies.
- **Main JAR**, **sources JAR**, and **Javadoc JAR** per requirements for JAR-packaged components.
- **GPG/PGP signatures** for signable files, with the **.asc** extension, and valid checksums. Publishing plugins can generate checksums, yet parts like sources, Javadoc, and artifact signing must be configured separately.

A POM with only the three GAV fields may suffice to illustrate how Maven identifies a project, yet **lacks sufficient metadata for publishing to Central**.

### Step 3: Submit the Deployment with an Appropriate Tool

Publishers can use **central-publishing-maven-plugin** in Maven, upload a bundle via the UI, call the **Portal Publisher API**, or use a suitable Gradle integration. If using CI/CD, Portal tokens must be stored in CI's secret management mechanism and never inserted directly into the source repository.

The following Maven plugin snippet only illustrates the role of connecting to the Portal; POM, sources, documentation, signatures, and credentials must still be prepared per guidelines:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

In the configuration above, **central** is the ID of the corresponding credentials in Maven configuration, **not a download repository address**. The plugin version is an example from reference docs; when configuring an actual project, check currently supported versions.

### Step 4: Validate and Then Publish

After receiving the bundle, the Portal creates a **deployment** and checks requirements such as namespace, structure, metadata, signatures, and mandatory files. A deployment can be **uploaded successfully** yet still have **validation failed**; in that case, fix the build and create a new deployment.

If validation passes, the publisher can approve **Publish** manually or configure automatic publishing when appropriate. Only after the release is published and synced to the public repository can consumers download it via Maven Central. **Upload succeeded ≠ publish succeeded ≠ download verified**.

### Note on Legacy OSSRH Guides

**OSSRH (OSS Repository Hosting) ceased operations on June 30, 2025.** Guides instructing direct uploads to legacy OSSRH/Nexus staging may not apply to new projects. Sonatype provides the **OSSRH Staging API** compatibility mechanism for certain migration workflows, yet that is a compatibility layer to the Portal, not the legacy OSSRH system still running. When designing new pipelines, start from current Central Publisher Portal documentation.

## 6. Two-Way Diagram: Publisher and Consumer

~~~mermaid
flowchart TD
    A["Source code + POM / Gradle config"] --> B["Maven or Gradle: build and test"]
    B --> C["JAR + POM + sources + Javadoc + signatures"]
    C --> D["Plugin / API / bundle upload"]
    N["Publisher: verified namespace + token"] --> D
    D --> E["Central Publisher Portal"]
    E --> F{"Validation passes?"}
    F -->|No| G["Read errors, fix build, and resubmit"]
    G --> B
    F -->|Yes| H["Publish manually or automatically"]
    H --> I["Maven Central: public release"]
    I --> J["Consumer's Maven / Gradle"]
    J --> K["Resolve GAV, download JAR/POM, use dependency"]
~~~

The diagram shows the **publishing path** flowing from source code through build tools to the Portal and public repository, while the **consumption path** begins when an application's Maven/Gradle queries Maven Central. Publisher accounts and user tokens belong to the publishing side; applications only downloading public releases normally do not need those credentials.

## 7. Real-World Scenario: Releasing telemetry-core 1.2.0

Suppose the **telemetry-core** library team wants external Java applications to be able to declare dependency **com.example:telemetry-core:1.2.0**. Follow where each operation happens:

| Task | Responsible Component | Completion Sign |
| --- | --- | --- |
| Compile and run tests | Apache Maven or Gradle | Build passes, generating JAR from tested source |
| Package metadata, sources/Javadoc, sign files | Build tool and configured project plugins | Valid file set ready for upload |
| Prove permission to use `com.example` | Central Publisher Portal | Namespace shows verified and account has publish permissions |
| Submit release package | Plugin/API/bundle upload connecting to Portal | Portal receives deployment |
| Check POM, signatures, structure | Central Publisher Portal | Deployment passes validation |
| Publish 1.2.0 | Central Publisher Portal | Deployment published and synced to Maven Central |
| Integrate into another application | Consumer's Maven/Gradle + Maven Central | Resolves exact GAV and downloads public artifact |

If the author runs **mvn install** successfully yet a colleague cannot download 1.2.0, that is expected behavior: the new artifact only exists in the local Maven repository on the author's machine. If the Portal reports the deployment was received yet not published, users still cannot treat the version as a release available on Central.

A CI/CD pipeline for a library typically follows this sequence:

~~~text
Check source code
  -> test and build
  -> generate POM / sources / Javadoc
  -> sign and prepare checksums
  -> upload to Central Publisher Portal
  -> check validation
  -> publish
  -> verify downloadable from Maven Central using an independent consuming project
~~~

In workflows requiring release approval, you can keep the **Publish** step as a manual action after validation. In automated workflows, enable **autoPublish** only after access permissions, metadata, and pre-release checks are stable.

## 8. Distinguishing Common Errors

| Symptom | Where to Check? | Typical Cause |
| --- | --- | --- |
| Build command fails or does not produce JAR | Apache Maven/Gradle, POM, plugins, source/test | Code fails to compile, tests fail, packaging config incorrect |
| Dependency cannot be resolved | GAV declaration, repository config, network, local cache | Wrong version, artifact not yet published, or unsuitable repository used |
| Portal rejects namespace | Central Publisher Portal | Not verified or account lacks permission for `groupId` |
| Upload receives authentication error | Token and publisher plugin/API config | Wrong token, expired token, or mistakenly used legacy credentials |
| Upload succeeds yet validation fails | Deployment error report on Portal | Missing POM fields, sources/Javadoc, signatures, or wrong bundle structure |
| Validation passes yet not downloadable | Publish/sync status and consumption endpoint | Publish not yet executed or release not yet available in public repository |
| Want to modify the JAR of an already published GAV | Versioning process | Central releases are immutable; must publish a **new version** |

A useful diagnostic principle: **a successful build only proves local outputs were created**. When reporting "released", you must point to real GAV coordinates, publish status, and the ability for others to resolve that version from the public repository.

## 9. Self-Check Questions

**1. Can a Gradle project depend on a library on Maven Central?** Yes. Maven Central is a repository independent of build tools; Gradle supports the `mavenCentral()` configuration.

**2. Does declaring a dependency in `pom.xml` create a new library on Central?** No. It asks Maven to find and download an existing library; publishing is a separate workflow for publishers.

**3. Does running `mvn install` put the artifact on Maven Central?** No. `install` writes into the local repository of the machine running the command.

**4. Why is namespace verification needed before publishing?** Because publishing rights by `groupId` must belong to the rightful individual or organization, preventing identity squatting.

**5. If the Portal reports upload succeeded, can the release be announced publicly right away?** Not yet. It must pass validation, be published, and be verified as distributed through Maven Central.

**6. Why are sources JAR, Javadoc JAR, and a complete POM needed?** They help users understand the library, enable better IDE support, and provide consuming tools with metadata to manage dependencies; these are also requirements of the Central publishing process.

## 10. Official Documentation for Reference

- Apache Maven – Introduction: https://maven.apache.org/what-is-maven.html
- Sonatype – About the Central Repository: https://central.sonatype.org/pages/about/
- Sonatype – Register a Namespace: https://central.sonatype.org/register/namespace/
- Sonatype – Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype – Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype – Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype – Publishing by Using a Gradle Plugin: https://central.sonatype.org/publish/publish-portal-gradle/
- Sonatype – OSSRH Sunset: https://central.sonatype.org/publish/publish-maven/

**Key takeaway:** Apache Maven helps **build** and manage dependencies; Maven Central helps **distribute/consume** public artifacts; Central Publisher Portal helps namespace owners **validate and publish** releases. All three components collaborate, yet each has its own responsibilities, access permissions, and verification methods.
