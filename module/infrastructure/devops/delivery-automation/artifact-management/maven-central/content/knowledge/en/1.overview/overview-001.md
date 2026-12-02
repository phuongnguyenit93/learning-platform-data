# What Is Maven Central and What Role Does It Play in the Java Supply Chain?

## 1. The Problem: How Does a Library's Source Code Reach Other Applications?

Suppose a team develops a Java library for string processing. The team can put source code on GitHub, yet applications wanting to use the library still need to know: where to download the compiled build, which exact version to choose, what other libraries the library depends on, and how to verify whether the received file matches the release. If every team sent JAR files over email or asked users to compile from Git themselves, upgrading, version control, and automation would be very hard to scale.

**Maven Central** solves the core part of that distribution problem. It is a major **public artifact repository** of the Java/JVM ecosystem, operated by Sonatype. Library developers publish releases with explicit identifiers and metadata; build tools such as Apache Maven or Gradle download these releases as dependencies for other projects.

Within the scope of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, Maven Central must be viewed from both sides: the **library publisher** and the **library consumer**. Understanding repositories, GAV identifiers, namespaces, POMs, signatures, publishing workflows, and verification forms the foundation for building a JVM library distribution chain with clear provenance.

After this lesson, learners can explain:

- How Maven Central differs from Maven, Gradle, GitHub, and internal artifact repositories.
- Why a library needs a `groupId:artifactId:version` (GAV) identifier, a POM, and accompanying files.
- How Maven Central participates in the flow from source code, CI/CD, and publishing to dependency resolution.
- The guarantees and limits of namespaces, checksums, GPG signatures, and version immutability.
- What publishers and consumers must verify to reduce supply chain risks.

## 2. What Is Maven Central and What Is It Not?

An **artifact** is a product of the software build process: for example a `.jar` file containing bytecode, an Android `.aar` library, a `.pom` file describing a module, or supplemental files for documentation and verification. An **artifact repository** stores and serves these files according to uniform identification, versioning, and path-structure rules.

Maven Central is a **remote repository** accessible over HTTPS. The familiar artifact download address is `https://repo.maven.apache.org/maven2/`. Sonatype's lookup and release management service is provided through **Central Portal** at `https://central.sonatype.com/`. The two addresses serve different purposes: one distributes artifacts, while the other supports discovery and publishing.

| Component | Role | Usage Example |
| --- | --- | --- |
| **Apache Maven** | Tool for project management, building, testing, and dependency resolution | Reads `pom.xml`, runs `mvn test`, `mvn package` |
| **Gradle** | Build automation tool, also capable of fetching and publishing artifacts | Reads `build.gradle.kts`, calls `mavenCentral()` |
| **Maven Central** | Public repository for JVM library releases | Serves `.jar`, `.pom`, and metadata of a version |
| **Central Portal** | Sonatype's UI and service for managing namespaces, deployments, validation, and publishing | Checks whether a deployment is `VALIDATED` or `PUBLISHED` |
| **Git/GitHub/GitLab** | Stores source code history, reviews, issues, and tags | Holds source code used to build a release |
| **Internal artifact repository** | Distributes private software or acts as a proxy/cache per organizational policy | Nexus Repository, Artifactory, enterprise repositories |
| **Local repository** | Artifact cache on developer machines or CI runners | Maven's `~/.m2/repository` directory |

Therefore, **pushing source code to Git does not mean publishing to Maven Central**. Conversely, being able to download a JAR from Central does not mean the source code, license, security posture, or whether the signer is trustworthy has been verified.

### Why Does Maven Central Have Major Influence?

Many Java, Kotlin, Scala, and JVM-language projects use Maven-compatible repository conventions. When a library is published properly, a project elsewhere can declare a concise dependency and let the build tool automatically look up coordinates, download the required version, and handle related dependencies. As a result, library reuse and CI/CD automation do not depend on manual file exchanges.

## 3. Maven Central's Position in the Java Software Supply Chain

The **software supply chain** encompasses the people, systems, and processing steps that create, package, distribute, fetch, and execute software. For a public JVM library, Maven Central is the **distribution point between publisher and consumer**, as well as the place where tools look up versions and metadata.

```mermaid
flowchart LR
    A["Source code, commits, and tags"] --> B["CI: build, test, check"]
    B --> C["Artifact + POM + docs + signatures"]
    C --> D["Central Portal: upload, validate, publish"]
    D --> E["Maven Central"]
    E --> F["Maven / Gradle resolves dependencies"]
    F --> G["Build application and distribute product"]
    H["Key, permission, version, and security governance"] -.-> B
    H -.-> D
    H -.-> F
```

The diagram depicts a common flow; not every project uses the same CI tool or upload method. Maven Central **does not compile source code on behalf of publishers**; artifacts are already built before being submitted for publication.

### 3.1. For Publishing Teams

Publishers use pipelines to build a version from a specific commit, run tests, prepare the POM, attached sources, Javadoc, checksums, and signatures, and send them to the publishing service. Maven Central provides a shared download point that consumers can reference by GAV. Publishing teams must maintain consistent metadata and release processes so other teams can reuse the library.

### 3.2. For Consuming Teams

Consumers declare dependencies by GAV in their builds. Maven or Gradle locates POMs and artifacts from configured repositories and brings the required versions into compilation, testing, or application execution. If a dependency has other dependencies, the tool can further resolve **transitive dependencies** according to metadata and the tool's own rules.

### 3.3. For Organizations and DevOps

Central provides a public distribution source with a uniform structure, convenient for controlled builds, third-party component monitoring, license management, vulnerability scanning, and release traceability. However, enterprises typically add repository proxies/caches, dependency allowlists, security checks, and Software Bill of Materials (SBOM) tracking. These measures are the responsibility of pipelines and the organization; presence on Central does not replace them.

## 4. GAV Identification: Every Library Has Explicit Coordinates

A Maven component is typically referenced via three coordinates:

```text
groupId:artifactId:version
com.example:string-kit:1.2.0
```

| Field | Meaning | Illustrative Example |
| --- | --- | --- |
| `groupId` | Namespace of the organization or project, usually based on a reversed domain name | `com.example` |
| `artifactId` | Name of the module or component inside `groupId` | `string-kit` |
| `version` | Specific release, distinguishing it from other versions of the same component | `1.2.0` |

**The example in this lesson is hypothetical**: `com.example:string-kit:1.2.0` is not claimed to be an existing artifact on Central. If an organization owns domain `example.com`, it can request namespace verification matching `com.example`; you must not claim another organization's namespace.

The standard storage rule turns dots in `groupId` into slashes, then appends `artifactId`, `version`, and the filename:

```text
com.example:string-kit:1.2.0
  └── com/example/string-kit/1.2.0/
      ├── string-kit-1.2.0.pom
      ├── string-kit-1.2.0.jar
      ├── string-kit-1.2.0-sources.jar
      ├── string-kit-1.2.0-javadoc.jar
      ├── string-kit-1.2.0.jar.asc
      └── ... (signatures and checksums for the corresponding files)
```

For example, the expected URL for the POM file of that hypothetical coordinate is:

```text
https://repo.maven.apache.org/maven2/com/example/string-kit/1.2.0/string-kit-1.2.0.pom
```

The path above illustrates the mapping rule; it may return 404 if the artifact has not been published. Beyond GAV, the Maven ecosystem also has `packaging`, `classifier`, and `extension`. For instance, `string-kit-1.2.0-sources.jar` uses the `sources` classifier; it serves for reading source code rather than replacing the main JAR when running an application.

### 4.1. Namespace and Publishing Permissions

Central Portal requires namespace verification before allowing publication. For an organization's domain, publishers usually prove DNS control with a TXT record; for certain source code hosting services, account-linked verification is available. A namespace such as `io.github.<account-name>` may suit individual authors using GitHub; exact verification methods depend on the Portal's current rules.

Namespace verification helps prevent impersonation of reputable `groupId`s, yet **is not certification that code in every artifact under the namespace is safe**. Controlling publishing account access and protecting credentials remain especially important.

### 4.2. Release Versions and SNAPSHOT Versions

Each official release version on Maven Central is governed by the **immutability** principle: once published, publishers cannot arbitrarily overwrite the bytes of `1.2.0` with another build. To fix bugs or release updates, developers should choose a new version such as `1.2.1`. This is a vital condition so consumers can reference the same identifier and receive the exact published contents.

`1.3.0-SNAPSHOT` instead represents an in-development build that can change across builds. Central Portal currently supports publishing and consuming `-SNAPSHOT` through a **separate SNAPSHOT repository** once the namespace has the corresponding feature enabled; these builds do not become immutable releases in the public Maven Central repository. Therefore, SNAPSHOTs should not be used as official releases or long-term inputs for production builds.

Semantic Versioning (`MAJOR.MINOR.PATCH`) conventions often help communicate API change scope, yet Maven does not automatically verify that a publisher followed SemVer. Consumers still need to read changelogs and test compatibility.

## 5. What Information Does an Artifact Set Carry?

Do not imagine a release consists solely of a `.jar` file. A library may run yet remain hard to use, hard to verify, or ineligible for publication if metadata and supporting files are missing.

| Component | Function in the Supply Chain |
| --- | --- |
| `string-kit-1.2.0.jar` | Compiled product containing classes and resources for consumption |
| `string-kit-1.2.0.pom` | Describes coordinates, project info, license, authors, SCM, and dependencies |
| `string-kit-1.2.0-sources.jar` | Attached source code helping IDEs navigate, debug, and users inspect implementation |
| `string-kit-1.2.0-javadoc.jar` | API documentation accompanying the release |
| `*.asc` | Detached GPG/PGP signatures, supporting verification of whether files match a signing key |
| `*.md5`, `*.sha1`, `*.sha256`, `*.sha512` | Checksums to detect content differences during storage/transit |
| Repository metadata | Helps tools look up versions and resolve modules |

Under Sonatype's publishing requirements, a typical JAR artifact needs an accompanying POM, sources JAR, and Javadoc; primary files need `.asc` signatures. Current documentation requires `MD5` and `SHA-1` checksums for deployment files, while also supporting `SHA-256` and `SHA-512`. Publishing plugins can generate checksums automatically. **For security purposes, prefer strong algorithms such as SHA-256** when checking contents; MD5 and SHA-1 are unsuitable as standalone tamper-resistance evidence.

Cases where a module only has `packaging=pom` (such as a BOM or parent POM) differ from regular JAR libraries: compiled code, sources, and Javadoc JARs are not necessarily present as in the example.

### 5.1. Why Is the POM Nearly as Important as the JAR?

POM stands for **Project Object Model**, usually residing in a Maven project's `pom.xml` or generated during publishing by another tool. It does not only serve the publisher's build; the **published POM** is also the input for consumers to discover dependencies and component details.

An illustrative POM may contain:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>string-kit</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>String Kit</name>
    <description>Illustrative string processing library for the JVM</description>
    <url>https://github.com/example/string-kit</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <developers>
        <developer>
            <name>Example Team</name>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://github.com/example/string-kit.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example/string-kit.git</developerConnection>
        <url>https://github.com/example/string-kit</url>
    </scm>
</project>
```

**Note:** organization details, URLs, and library names here are solely for learning how to read a POM, not data of an actual project. When releasing, the POM must use the license, developer info, SCM, and URL accurate for your project. If the library depends on other artifacts, the POM must also declare `<dependencies>` accurately; if missing, users may encounter runtime errors despite successfully downloading the main JAR.

### 5.2. Direct Dependencies and Transitive Dependencies

Suppose the `billing-service` application directly declares `com.example:string-kit:1.2.0`. If `string-kit`'s POM declares a `text-parser` library at an applicable scope, the build tool can pull in `text-parser` even though the application never wrote those coordinates in its build file. This is a **transitive dependency**.

```mermaid
flowchart TD
    A["billing-service"] -->|"direct dependency"| B["com.example:string-kit:1.2.0"]
    B -->|"declared in POM, hypothetical example"| C["com.example:text-parser:2.0.0"]
```

When multiple branches request different versions, Maven and Gradle have version selection and conflict resolution rules that are not completely identical. Therefore, the GAV of a direct dependency is insufficient to describe all components brought into an application. You must inspect the **dependency tree/graph** and manage versions of transitive dependencies as well.

## 6. How Do Consumers Fetch Libraries from Maven Central?

### 6.1. With Apache Maven

Maven uses Central as the default remote repository when no override configuration exists. Developers add dependencies into `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>string-kit</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
```

Then they can run:

```bash
mvn dependency:tree
mvn verify
```

The first command lets you observe the actual dependency tree; the second runs the appropriate verification/build lifecycle per project configuration. The coordinates above are illustrative: to run successfully on a real machine, replace them with a published artifact.

Maven typically downloads missing components from remote repositories and stores them in the local cache `~/.m2/repository`. In enterprise environments, `settings.xml` may define a mirror pointing to Nexus, Artifactory, or an internal proxy; in that case, artifacts may pass through the organization's cache instead of downloading directly from Central.

### 6.2. With Gradle Kotlin DSL

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:string-kit:1.2.0")
}
```

`mavenCentral()` tells Gradle where to look for dependencies; `implementation(...)` specifies the component to use. Gradle also has its own cache and dependency resolution rules. Distinguish **configuring downloading dependencies from Central** from **configuring publishing artifacts to Central**: using `mavenCentral()` neither grants permissions nor automatically publishes the project's library.

### 6.3. What Happens When Resolving a Dependency?

1. The build tool reads the GAV request and repository list.
2. It checks caches, metadata, and version or mirror rules.
3. It downloads needed POMs/metadata and identifies further dependencies by scope and relevant configurations.
4. It selects versions according to the tool's mechanism and downloads artifacts needed for the classpath.
5. The build uses the resolved artifacts to compile, test, package, or run the application.

Automatic artifact downloading **does not mean** the tool verified the publisher's identity via GPG signatures or assessed all code as safe. Integrity checks, trusted keys, allowed dependency lists, and vulnerability checks must be explicitly configured in pipelines.

## 7. How Do Publishers Put a Library on Maven Central?

The high-level workflow below highlights control points; detailed Maven, Gradle, and CI/CD configurations are covered in subsequent practical lessons of the module.

### Step 1. Finalize Identifiers and Verify Ownership

Choose a `groupId` matching a verified namespace, a stable `artifactId`, and a new release version. Sign in to Central Portal, complete namespace verification via a supported mechanism, and verify accounts/users with publishing permissions. Do not publish under a `groupId` representing an organization your team does not control.

### Step 2. Prepare the Project and POM Metadata

Ensure the POM has GAV, name, description, URL, license, developer info, and SCM as required. Declare real dependencies, check scopes, and avoid putting secrets or sensitive paths into artifacts. Confirm distribution licenses for included code and resources.

### Step 3. Build and Test from a Specific Revision

CI should check out source from a defined commit/tag, run tests and appropriate checks, and package the JAR, sources, and Javadoc. Clearly linking **version ↔ commit/tag ↔ pipeline run ↔ artifact** enables traceability when investigating bugs or issuing patches.

### Step 4. Sign and Prepare Checksums

Use the publisher's GPG/PGP key to sign required files; generate or let the plugin generate checksums. Private keys must be managed as sensitive secrets and never committed to repositories. In CI operations, grant tokens and publishing permissions with least privilege, with the ability to revoke/rotate when needed.

### Step 5. Upload Bundle and Confirm Inspection Results

Send artifacts to the **Central Publisher Portal** using an appropriate integration. The Portal checks release criteria such as bundle structure, POM, sources/Javadoc, signatures, and applicable requirements. Deployments may pass through `VALIDATING` and then `VALIDATED`; if failing, they enter `FAILED` with reasons to address.

### Step 6. Publish the Release

Once a deployment passes validation, the publisher can publish manually or configure automatic publishing when appropriate. Only the `PUBLISHED` state indicates publishing completed in the Portal. After publishing, a new version must be used if you want to change artifact contents. The search UI may update more slowly than files becoming available in the repository.

### Step 7. Verify from the Consumer's Perspective

Create a clean project or independent CI environment, declare the newly published GAV, download the dependency, and run tests exercising the library's API. Check the POM, JAR, signatures, and checksums as needed; confirm transitive dependencies are pulled properly. This step catches issues that only surface in consumer environments, such as a POM missing a dependency or a mispackaged JAR.

### Note on Current Publishing Tools

As of **June 30, 2025**, the legacy OSSRH infrastructure ceased operations; new publishing workflows must go through Central Portal or the compatibility mechanism provided by Sonatype. Many older guides that only configure `nexus-staging-maven-plugin` and OSSRH URLs no longer directly reflect the current publishing flow.

For Maven, Sonatype documents the `org.sonatype.central:central-publishing-maven-plugin` plugin. Example plugin configuration in `pom.xml`:

```xml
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
```

Version `0.12.0` is an example per Sonatype documentation at the time of writing; cross-check the latest version and configuration before real use. The plugin must be placed inside `<build><plugins>` of the POM; publishing tokens must be securely configured with a server ID matching `central` in Maven `settings.xml`. The snippet above **is not sufficient to publish**: the project still needs to generate sources/Javadoc, sign with GPG, and complete metadata. Once prepared, `mvn deploy` can create a bundle and upload it to the Portal for inspection; with `autoPublish=false`, a manual publish step remains after validation passes.

For Gradle, you can use the `maven-publish` workflow combined with an appropriate Central Portal integration, or community solutions listed in Sonatype documentation. At the time of writing, Sonatype does not yet provide an official Gradle plugin equivalent to the Maven plugin above; therefore, carefully check the plugin, endpoint, credential management, and publish status verification steps instead of assuming default `publish` pushes directly to Central.

## 8. Value and Limits of Trust Mechanisms

Maven Central plays an important role in the supply chain, yet **being distributed through a major repository does not mean an artifact is automatically completely trustworthy**. Clearly distinguish the protective layers:

| Mechanism | What Does It Tell You? | What Does It Not Guarantee by Itself? |
| --- | --- | --- |
| **Namespace verification** | The publisher proved namespace control per the prescribed process | That the source has no malware or that the account holder was not compromised |
| **GAV and immutable releases** | The component has a stable identity/version, and release contents cannot be arbitrarily overwritten | That the version has no vulnerabilities or design flaws |
| **Checksums** | The downloaded file matches the compared hash value | That a hash fetched from the same untrusted source guarantees the publisher's identity |
| **GPG/PGP signatures** | You can verify the file matches the signature and the signer's public key | That the key truly belongs to the expected author group if not verified through a trusted channel |
| **POM/SCM/license metadata** | Provides traceability details, terms, and dependency graph | That declared info is always accurate or meets enterprise policies |
| **CI, SBOM, SCA, and policy** | Helps control inputs, components, vulnerabilities, and processes | Eliminates all risks from external code and infrastructure |

### 8.1. Signature Verification Example

After downloading an actual release along with its corresponding signature file, you can run:

```bash
gpg --verify library-1.2.0.jar.asc library-1.2.0.jar
```

The command only illustrates filenames. A "Good signature" result only states that the signature is valid **against the supplied signing key**; the verifier must validate the key's fingerprint via a trusted channel and check whether the key belongs to the expected publisher. Checking strong checksums like SHA-256 detects byte changes, yet by itself provides no independent proof of the signer's identity.

### 8.2. Typical Risks

- **Typosquatting:** adding a dependency whose name resembles a popular package yet belongs to a different namespace. Mitigation: look up exact GAVs from official sources and review all dependency changes.
- **Compromised publishing account or token:** an attacker can publish a new version under the hijacked namespace. Mitigation: least-privilege access, protecting tokens/keys, reviewing audit trails, and having revocation procedures.
- **Compromised transitive dependencies:** an indirectly pulled component may contain bugs or malware. Mitigation: inspect dependency trees, SCA, SBOMs, and perform tested updates.
- **Non-reproducible builds:** the same source tag yet changing toolchains, plugins, or dynamic dependencies lead to different outputs. Mitigation: pin tool and dependency versions, use lockfiles/verification metadata where appropriate, and record build metadata.
- **Unintended repositories or mirrors:** configurations automatically adding less-trusted artifact sources can alter download origins. Mitigation: manage repository order, mirrors, and policies permitting only approved sources.

Additional measures may include scheduled vulnerability and license scanning, generating CycloneDX/SPDX SBOMs, storing CI provenance, and isolating publishing permissions. SBOMs show which components are inside a build; provenance helps answer which process and source created a release. They complement Maven Central's metadata rather than being automatically supplied in full by Maven Central for every library.

## 9. How Do Maven Central and Internal Repositories Work Together?

Central fits public releases that others are permitted to download. Conversely, internal-only libraries, artifacts containing proprietary code, or packages not yet intended for public distribution are typically stored in access-controlled repositories. Many organizations place a repository manager as a **proxy/cache** in front of Central to reduce downloads, observe dependencies, and enforce centralized policies.

```mermaid
flowchart LR
    D["Developer / CI"] --> P["Internal proxy repository"]
    P -->|"cache miss"| C["Maven Central"]
    P -->|"approved artifact"| D
    I["Internal library"] --> R["Private hosted repository"]
    D --> R
```

Do not confuse a **hosted** repository (storing the organization's own builds) with a **proxy** repository (fetching and caching builds from external sources). For public releases, having a mirror does not change GAV identity; however, inspection policies, cache refresh schedules, and source configurations can affect which artifact a build actually retrieves. In CI environments, record repository URLs, tool versions, and dependency graphs for investigation.

## 10. Real-World Scenario: Releasing `string-kit` for Three Consuming Teams

Team A maintains the `string-kit` library for three Java applications. Previously Team A sent `string-kit.jar` directly over chat. One application still ran an old JAR, one received a new build with the exact same filename, and the operations team did not know which packages the library depended on. Builds had no consistent way to cross-check.

When moving to a Maven Central-compatible publishing workflow:

1. Team A registers a legitimately owned namespace and picks `com.example:string-kit:1.2.0` as an illustrative identifier.
2. The pipeline builds from the `1.2.0` commit/tag, runs tests, and generates the JAR, POM, sources, Javadoc, signatures, and checksums.
3. Team A uploads and inspects the deployment in Central Portal, announcing the release only after the state reaches `PUBLISHED`.
4. All three consuming teams declare the same GAV in Maven or Gradle, inspect the dependency graph, and confirm application behavior via tests.
5. When a bug is found, Team A releases `1.2.1`; users proactively bump the version per their change processes. The contents of `1.2.0` are not silently altered.

**Value achieved:** the same coordinates identify the same release, artifacts carry metadata for tools, the library is distributed automatically, releases have traceability from source/CI to consumers, and publishing permissions can be governed. This still requires testing and additional security layers before deploying to production.

### Self-Check Exercises

1. A project uses `com.example:payment-api:2.1.0`. If the publisher alters contents while keeping the same GAV, what release principle is violated? What is the proper fix?
2. A library's POM only provides the main JAR, missing SCM and license metadata. How does this affect publishing and provenance tracing?
3. An application declares one direct dependency yet the dependency tree shows seven additional libraries. Where do those libraries come from and which tools should inspect them?
4. Why is having a valid `.asc` signature insufficient to conclude the signer is the trusted library owner?
5. Why does `mavenCentral()` in Gradle allow **consuming** dependencies yet is not a **publishing** configuration?

**Reference Hints:** (1) Releases on Central are immutable; publish `2.1.1` or an appropriate new version. (2) Missing metadata reduces verifiability, traceability, and can cause deployments to fail validation. (3) Those are usually transitive dependencies; inspect with `mvn dependency:tree` or Gradle's `dependencies` report. (4) You must verify the fingerprint and a trusted source for the key. (5) `mavenCentral()` only adds a resolution source; publishing requires namespace permissions, metadata, signing, and the Portal workflow.

## 11. Official Documentation for Further Study

- [Apache Maven – Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local repositories, caching, mirrors, and artifact download mechanics.
- [Sonatype – Register a Namespace](https://central.sonatype.org/register/namespace/): choosing a `groupId` and verifying namespaces.
- [Sonatype – Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, signatures, and checksums.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): plugin configuration and publishing states.
- [Sonatype – Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): information on Gradle integrations.
- [Sonatype – Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): separate SNAPSHOT repository and snapshot limitations.
- [Sonatype – OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/): publishing infrastructure changes starting in 2025.

Key takeaway for upcoming lessons: **Maven Central is the artifact distribution infrastructure of the Java/JVM supply chain**. GAV answers "which component and version is this", POM answers "what is this component and what does it depend on", signatures/checksums support file verification, and namespaces, CI/CD, and provenance controls help teams publish and consume libraries traceably.
