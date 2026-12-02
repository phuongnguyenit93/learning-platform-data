# Flow from Source Code to Software Package (Artifact) Downloaded by Applications

## 1. The Big Picture

Suppose Team A writes a Java library named **Slugify Core** to convert text into URL-safe strings. Team B wants to use that library in an application without copying source code. Team A packages and publishes version `1.2.0` to **Maven Central**; Team B declares a dependency in Maven or Gradle, and the build tool automatically finds and downloads the required files.

This is the core workflow of artifact management in the JVM ecosystem:

1. **Develop:** manage source code, run tests, and select a release version.
2. **Build:** compile code to bytecode, run tests, and package the JAR along with metadata.
3. **Prepare release:** verify namespace permissions, describe the project with a POM, generate source/Javadoc JARs, signatures, and checksums.
4. **Publish:** submit the file set to Sonatype Central Portal, pass validation checks, and release to Maven Central.
5. **Distribute:** Maven Central serves artifacts from the repository; tools and proxies can store cached copies.
6. **Consume:** the application declares the GAV, resolves dependencies (including transitive dependencies), downloads into caches, puts the library onto compile/runtime classpaths, and builds or runs the application.

**Distinguish two moments:** library developers *publish* artifacts to Maven Central; an application's build tool *resolves/downloads* artifacts when building the application. A typical Java application does not download JARs from Maven Central on every startup. Runtime downloading only occurs with special mechanisms like plugin loaders or dynamic class loading.

```mermaid
flowchart LR
    A["Git source code<br/>+ tests"] --> B["CI: compile, test,<br/>package"]
    B --> C["JAR + POM<br/>sources/Javadoc"]
    C --> D["GPG signing<br/>+ checksums"]
    D --> E["Central Portal<br/>upload and validate"]
    E --> F["Publish to<br/>Maven Central"]
    F --> G["Repository/CDN<br/>or proxy cache"]
    G --> H["Maven/Gradle<br/>resolve dependency"]
    H --> I["Local cache<br/>+ classpath"]
    I --> J["Build and run<br/>application"]
```

The diagram shows **the journey of a release**. Upload succeeding does not mean the artifact is already public: Central Portal still validates and may wait for the owner to click publish.

## 2. What Is an Artifact? Why Is GAV Needed?

An **artifact** is a storable and distributable output of a build process, such as `.jar`, `.war`, `.pom`, packaged source code, API docs, or BOMs. In this example, the primary product is `slugify-core-1.2.0.jar` containing compiled `.class` files.

Maven and Gradle need a stable address to identify components. In the Maven ecosystem, the foundational address is **GAV**:

| Component | Illustrative Value | Role |
| --- | --- | --- |
| `groupId` (G) | `com.example.libs` | Namespace of the publishing organization/team; must belong to a verified namespace when publishing |
| `artifactId` (A) | `slugify-core` | Specific name of the library within the group |
| `version` (V) | `1.2.0` | Specific version identifying the contents users want to download |
| `packaging` | `jar` | Main artifact type; supplemental info in POM |
| `classifier` | `sources`, `javadoc` | Distinguishes supplemental files sharing the same GAV |

Hypothetical **GAV example**, used for illustration and not asserting the library actually exists on Maven Central:

```text
com.example.libs:slugify-core:1.2.0
```

Following Maven Repository Layout, this GAV maps to the path:

```text
com/example/libs/slugify-core/1.2.0/
  slugify-core-1.2.0.pom
  slugify-core-1.2.0.jar
  slugify-core-1.2.0-sources.jar
  slugify-core-1.2.0-javadoc.jar
```

An illustrative URL to the JAR in a standard repository looks like:

```text
https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.jar
```

`groupId` converts dots into slashes; `artifactId` and `version` form the subsequent directory levels. Build tools compute paths from GAV and metadata without users needing to know full URLs.

**Do not confuse namespace with Java package name.** `groupId` typically follows a reversed domain name and may resemble a package prefix, yet they are two distinct concepts. Publishing permissions depend on the verified namespace in Central Portal, not on whether Java source code has a `package com.example.libs;` line.

## 3. From Source Code to Publishable Files

### 3.1. Preparing Source Code and Version

Example Maven project structure:

```text
slugify-core/
├── pom.xml
└── src/
    ├── main/java/com/example/slug/Slugify.java
    └── test/java/com/example/slug/SlugifyTest.java
```

Before releasing, authors must inspect public APIs, tests, licenses, declared dependencies, and the version to release. Version `1.2.0` denotes a specific release build; for public libraries, choose version numbers per a clear convention (such as Semantic Versioning if appropriate).

### 3.2. Build and Package

With Maven:

```bash
mvn -B -ntp clean verify
```

Common flow: `compile` compiles `.java` into `.class`; `test` runs unit tests; `package` builds the JAR; `verify` executes configured checks up through the verify phase. `clean` removes old build outputs. These are **Maven lifecycle phases**, not standalone commands executed purely by name semantics.

With Gradle, an equivalent path is:

```bash
./gradlew clean build
```

`build` typically combines compilation, testing, and check/packaging steps per enabled plugins. Common outputs reside in `target/` (Maven) or `build/libs/` (Gradle). To release from CI, rebuild on the frozen revision/tag with the proper JDK and build config, rather than taking a JAR of unclear origin from a personal laptop.

### 3.3. The POM Is the Artifact's "Contract"

The JAR contains bytecode; the **POM (Project Object Model)** file contains information for others to identify and use the library. Key metadata includes GAV, name and description, project URL, license, developers, source code management (SCM) address, and library dependencies. If a POM omits a needed dependency, consuming applications may lack libraries during compilation or execution.

Condensed POM example focusing on release metadata (addresses and identities are examples to be replaced with real information):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Java library for generating URL-safe strings.</description>
  <url>https://example.com/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
  </scm>
</project>
```

This is an **illustration of metadata**, not a complete publishing configuration. Real projects must declare dependencies and plugins/tasks to generate the sources JAR, Javadoc JAR, signatures, and upload artifacts. A syntactically valid XML POM can still be rejected if mandatory metadata is missing or mismatches accompanying artifacts.

### 3.4. File Set Before Upload

For a Java artifact with `jar` packaging, a release set typically includes:

| File | Purpose |
| --- | --- |
| `slugify-core-1.2.0.jar` | Bytecode/component consumed by applications |
| `slugify-core-1.2.0.pom` | GAV, project info, transitive dependencies |
| `slugify-core-1.2.0-sources.jar` | Source code for IDE display and inspection |
| `slugify-core-1.2.0-javadoc.jar` | API documentation |
| `*.asc` | GPG/PGP signatures of signable files |
| `*.md5`, `*.sha1` | Mandatory checksums per current publishing requirements; tools can also generate SHA-256/SHA-512 |

Not every artifact is a JAR: for instance, BOMs typically use `pom` packaging. Sources/Javadoc JAR requirements apply to projects with non-`pom` packaging per Sonatype docs. Signatures confirm files match the signing key if the verifier has a trusted public key; checksums detect files differing from published values. **Checksums alone do not prove authorship**, and Maven/Gradle by default do not automatically verify PGP trust of every dependency.

## 4. From Local Artifact to Maven Central

### 4.1. Registering and Verifying a Namespace

The author signs in to **Central Portal** (`https://central.sonatype.com/`), registers a namespace, and proves management control over that namespace. For group `com.example.libs`, an appropriate namespace and publish permissions per Portal rules are required. Verification can rely on DNS or supported source-hosting account flows, such as certain `io.github.<account-name>` cases.

This process limits strangers from arbitrarily publishing artifacts under another organization's identity. A Portal login account **is not enough** without permissions for the corresponding namespace.

### 4.2. Generating Signatures and Authenticating Uploads

The publishing flow uses two distinct types of credentials:

- **GPG/PGP key:** used to sign published files, producing `.asc`.
- **Central Portal user token:** used to authenticate upload requests via tools/APIs. This is not a GPG key.

In CI, both secret types must be supplied via a secret manager or CI's secrets mechanism, with restricted permissions and avoiding log printing. Never commit private keys, passphrases, or user tokens to Git. Maintain token rotation, revocation, and release/tag protection processes.

### 4.3. Submitting Bundles and Waiting for Portal Verification

With Maven, you can use plugin `org.sonatype.central:central-publishing-maven-plugin`. Illustrative configuration inside `<build><plugins>` of the POM, using the plugin version published in Sonatype docs at the time of writing:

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

`publishingServerId` matches `<server><id>central</id>` in Maven's `settings.xml`, where the tool reads the user token. The plugin uploads the artifact bundle and generates checksums per its configuration, yet **does not automatically create all missing** source/Javadoc JARs, signatures, or mandatory POM metadata; those steps must be configured in the project.

After testing and preparing all requirements, a Maven release workflow typically runs:

```bash
mvn -B -ntp clean deploy
```

The `deploy` phase, when configured with Central Publishing Plugin, sends the release to Central Portal. Depending on config and state, command completion may only confirm upload/validation without guaranteeing the release is already publicly downloadable. With `autoPublish=false`, the publisher must manually approve and publish in the Portal. For automated release CI, you can use `autoPublish=true` and optionally wait for `published` status; enable this mode only once review controls are ready.

If using Gradle, the `java-library`, `maven-publish`, and `signing` plugins generate publications, POMs, source/Javadoc JARs, and signatures. To upload to **Central Portal**, an additional Portal-compatible distribution tool is needed, such as a suitable community plugin, JReleaser, Publisher API integration, or manual bundle upload. The Gradle `publish` command by itself **does not implicitly mean** sending to Maven Central; the destination depends on configured repositories and plugins.

Example artifact-generation declaration using Gradle Kotlin DSL:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example.libs"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "slugify-core"
            // Add pom { name, description, url, licenses,
            // developers, scm } with real release information.
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

The Gradle snippet above illustrates how to **create a publication** and require signing; it has not yet configured GPG keys, full POM metadata, or the Portal upload channel. Those parts must be completed before releasing.

### 4.4. Validation, Publish, and Sync

Central Portal receives the file bundle, checks namespace permissions, and verifies release conditions. With the Publisher API, typical states include:

```text
Upload -> VALIDATING -> VALIDATED -> PUBLISHING -> PUBLISHED
                     \-> FAILED
```

- **VALIDATING:** Portal is checking the bundle.
- **VALIDATED:** bundle passed checks yet may be awaiting publish approval.
- **PUBLISHING:** Portal is executing artifact publication.
- **PUBLISHED:** release has been published to Maven Central.
- **FAILED:** validation or publishing failed; inspect errors, fix the build, and re-upload.

After publishing, additional time may be needed for content, CDNs, or search indices to update. Portal status and direct accessibility via repository URLs are stronger evidence than merely seeing the name in search UI. Files publicly released to Maven Central are treated as **immutable**: if a bug is found, release `1.2.1` or an appropriate new version; do not overwrite `1.2.0`.

**Release and snapshot:** version `1.2.0` is a fixed release. Versions with the `-SNAPSHOT` suffix are for development and have a separate flow/repository if supported, not treated as regular immutable Maven Central releases. Do not promote snapshots as official release artifacts.

## 5. What Does a Consuming Application Download and How?

### 5.1. Declaring Dependencies in Maven

A Maven application declares:

```xml
<dependencies>
  <dependency>
    <groupId>com.example.libs</groupId>
    <artifactId>slugify-core</artifactId>
    <version>1.2.0</version>
  </dependency>
</dependencies>
```

Maven includes Maven Central access by default. When running `mvn compile` or `mvn package`, Maven identifies dependencies in the project model, checks the local cache at `~/.m2/repository`, and downloads missing files from configured repositories. The library's POM provides transitive dependency details, e.g. if Slugify Core needs an external Unicode library; Maven will continue resolving that dependency per scope and version selection rules.

To view the dependency tree:

```bash
mvn -B -ntp dependency:tree
```

### 5.2. Declaring Dependencies in Gradle

With Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
```

Gradle uses module metadata to identify artifacts and dependency relationships, fetches files from repositories if absent from cache, and attaches them to classpaths per configuration (`compileClasspath`, `runtimeClasspath`, etc.). Default caches typically reside under `~/.gradle/caches`.

Inspecting application dependencies:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slugify-core --configuration runtimeClasspath
```

`implementation` indicates a library is needed for the application's implementation, yet whether the library is present at runtime still depends on project type, plugins, and dependency config. When packaging as a *fat JAR*, runtime image, or container, dependencies can be bundled or copied into the output; that is a subsequent application build step, not Maven Central's responsibility.

### 5.3. Resolution Process from the Build Tool's Perspective

1. Read declared direct dependencies (GAV).
2. Apply repository configs, proxies/mirrors, credentials if any, and version selection policies.
3. Read POMs or related metadata to find transitive dependencies and usage scopes.
4. Resolve version conflicts per Maven or Gradle rules.
5. Download required files over HTTPS, using or updating caches.
6. Place selected artifacts onto classpaths to compile, test, or run the application.

For instance, an application uses library A `1.2.0`, A depends on B `2.0`, while the application's library C depends on B `3.0`. Maven/Gradle must select an appropriate version of B per its own rules; having JARs available on Central **does not guarantee** application compatibility or conflict freedom. You must inspect dependency trees, run integration tests, and pin suitable versions when build reproducibility is needed.

If a company uses Nexus/Artifactory or a repository mirror, applications may download from an **internal proxy** rather than connecting directly to Maven Central. Proxies hold copies to accelerate builds, reduce external traffic, and enforce control policies; the original source of the artifact may still be Maven Central.

## 6. Example CI/CD Workflow from Tag to End User

A viable JVM release pipeline has the following control gates:

| Stage | Action | Gate to Proceed |
| --- | --- | --- |
| 1. Freeze code | Create and protect tag `v1.2.0` pointing to release commit | Tag/commit reviewed |
| 2. Test | CI checks out tag, uses fixed JDK, runs unit/integration tests and quality checks | Build and tests succeed |
| 3. Package | Generate JAR, POM, source/Javadoc JARs; verify GAV = `...:1.2.0` | Complete files, accurate metadata |
| 4. Sign | Generate PGP/GPG signatures and checksums; check signature/checksum files | Artifacts and accompanying evidence valid |
| 5. Upload | Submit bundle via Central Publishing Plugin/API/Portal using granted token | Portal accepts deployment |
| 6. Validate and approve | Check validation errors; owner approves if manual publishing | Publish status succeeds |
| 7. Verify | Access POM/JAR in Maven Central, test consuming from an independent Maven/Gradle project | Dependency resolution and real usage tests pass |
| 8. Announce | Write release notes and GAV instructions for users | Users can declare the right version |

At step 3, **POM and JAR must share the same GAV**; never build `1.2.1` code and label filenames `1.2.0`. At step 5, never run two jobs concurrently publishing the same GAV. At step 7, test from an environment without stale caches to catch missing files or misdeclared dependencies.

**An independent post-publish test:** create a tiny application project containing only dependency `com.example.libs:slugify-core:1.2.0` and call a public API. If it downloads, compiles, and runs, the pipeline has proved far more than "upload reported no error": the path from release to consumer actually works.

## 7. Common Errors and How to Pinpoint Where They Occur

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Portal rejects namespace/GAV | Namespace unverified or token lacks publish permissions | Granted namespace, actual `groupId`, account, and token |
| Validation reports missing metadata | POM lacks name/description/URL/license/developer/SCM | POM inside bundle and XML content |
| Reports missing JAR or signature | Missing sources/Javadoc JAR, missing `.asc`/checksum, mismatched filename | Bundle file list and build/signing task logs |
| Upload succeeds yet dependency 404 | Deployment only `VALIDATED`, not published; wrong URL/GAV; syncing in progress | Portal status, direct URL, `groupId`/`artifactId`/`version` |
| Error re-releasing same version | Release GAV already exists and cannot be overwritten | Bump version and create a new release |
| Compiles yet runtime throws `NoClassDefFoundError` | Missing runtime dependency or wrong scope/classpath | POM dependencies, `runtimeClasspath`, fat JAR/container image |
| User receives unexpected build | Cache, proxy, or version conflict resolution rules | Dependency tree, lockfile/BOM if applicable, repository config |
| Valid checksum yet doubtful origin | Checksum only compares contents against published value | Signatures, trusted public key, provenance, and supply chain policy |

Diagnose by **stage**: local build → bundle → Portal validation → publish → repository → dependency resolution → runtime. Each stage has its own logs and verification signals; a runtime error is not necessarily a Maven Central error.

## 8. Verifying a Release with Clear Provenance

A trustworthy public library should answer:

- **Who published it?** Namespace verified; POM metadata shows organization, developers, source location.
- **What was published?** Consistent GAV and JAR/POM/sources/Javadoc files; license and dependencies declared.
- **Was it altered?** Cross-check checksums and signatures when security policies require; protect signing keys, tokens, and release permissions.
- **Where was it built from?** Corresponding source commit/tag, CI build logs, test reports, and release notes; SBOM/provenance can be added if project policy requires.
- **Can users download it?** POM/JAR accessible from the repository and dependency resolution succeeds in an independent application.

Maven Central is the **distribution repository**, Central Portal is the **gateway putting artifacts into the repository**; Maven/Gradle are the **tools finding, downloading, and using artifacts**. Separating these roles helps understand incident root causes and design verifiable release pipelines.

## 9. Self-Check Questions

1. Why is uploading a single JAR file to an HTTP server insufficient to publish a JVM library usable reliably via Maven/Gradle?
2. Given GAV `org.example.tools:parser-core:2.3.1`, write its directory path per Maven Repository Layout and the corresponding POM/JAR filenames.
3. What is the difference between `VALIDATED` and `PUBLISHED` in Central Portal? Why can a successful deploy command still leave applications hitting 404?
4. When library A uses library B, what do Maven/Gradle rely on so applications automatically download B? What happens if dependency metadata is missing?
5. Why must a new version be created to fix bugs once `1.2.0` has been published? What evidence do signatures and checksums add?
6. Describe how you prove a release completed its journey from source commit to consuming application, even when a company uses a repository proxy.

## References

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, source/Javadoc JARs, checksums, and GPG signatures.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): how to choose and verify namespaces.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring Central Publishing Maven Plugin, authentication, and publishing modes.
- Sonatype — [Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): options for connecting Gradle to Central Portal.
- Sonatype — [Publisher API](https://central.sonatype.org/publish/publish-portal-api/): deployment lifecycle and processing states.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): principle of never overwriting releases.
- Sonatype — [Consume Central](https://central.sonatype.org/consume/): how Maven Central distributes artifacts to build tools.
- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): declaring and handling transitive dependencies.
- Gradle — [Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): dependency resolution, configuration, and caching.
