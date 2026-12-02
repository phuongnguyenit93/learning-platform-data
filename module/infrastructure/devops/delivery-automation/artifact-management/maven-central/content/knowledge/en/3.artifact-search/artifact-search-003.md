# Identifying Version, Packaging Type, and Accompanying Files

When locating a JVM library on Maven Central, the library name in search results is only the starting point. Before adding a dependency, troubleshooting an artifact download error, or approving a CI/CD-produced release, you must identify the **exact version**, **packaging type**, and **the actual published file set**. These three pieces answer different questions: which release to fetch, which artifact type your program will consume, and whether sufficient metadata/documentation/signatures exist for distribution.

This lesson belongs to the **Artifact Lookup** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, targeting workflows for consuming and publishing JVM libraries to Maven Central using Maven, Gradle, and CI/CD. The guidelines also apply to many repositories following the Maven Repository Layout; publishing policies may differ per repository.

## 1. Finding the Exact Artifact Before Evaluating a Release

An artifact is minimally identified by its **GAV** coordinates:

```text
groupId:artifactId:version
org.slf4j:slf4j-api:2.0.16
```

Here `groupId` identifies the namespace, `artifactId` identifies the component within that namespace, and `version` specifies a concrete release. The example `org.slf4j:slf4j-api:2.0.16` illustrates syntax and lookup steps; in practice, check repository results at lookup time.

There are two complementary perspectives:

1. **Maven Central search interface:** visit [Maven Central Portal](https://central.sonatype.com/), search by `groupId` and `artifactId`, open the artifact page, and select the exact version. Check the coordinates on the detail page, the version list, and links to the POM/files if present.
2. **Direct Maven file repository:** access a repository such as [repo.maven.apache.org/maven2](https://repo.maven.apache.org/maven2/) and verify paths per the Maven Repository Layout. This is useful when confirming specific files, even if the search index has not yet reflected a newly published release.

For an artifact, the base path is computed as:

```text
<groupId with dots replaced by />/<artifactId>/<version>/
```

Example:

```text
org.slf4j:slf4j-api:2.0.16

org/slf4j/slf4j-api/2.0.16/
```

In this directory, the standard POM file is named `slf4j-api-2.0.16.pom`. When inspecting two artifacts with identical `artifactId`s yet different `groupId`s, treat them as **two distinct coordinates**. Do not rely solely on the short name displayed in the UI or on Java package paths inside code.

> **Lookup principle:** confirm the complete `groupId`, `artifactId`, and `version` from a trusted publishing source before evaluating file structure. A search result with a matching name or a copy in an unknown repository does not prove it is the artifact you need.

## 2. Identifying Which Versions Actually Exist and Should Be Used

Maven Central usually lets you view published versions of an artifact. To interpret that list, distinguish:

| Concept | Meaning | What to check |
| --- | --- | --- |
| **Concrete version** | Identifier string in GAV, e.g., `2.0.16`. | Whether the corresponding directory and valid POM/files exist in the repository. |
| **Latest / release in metadata** | Value recorded by the repository in artifact-level metadata, if provided. | Do not automatically assume it is the most compatible version for your project. |
| **Pre-release version** | May carry suffixes like `alpha`, `beta`, `rc`. | Actual stability level and publisher guidance. |
| **SNAPSHOT** | Development build whose contents can change between publications. | Requires a dedicated snapshot repository; not a release for publishing to Maven Central's release repo. |
| **Resolved version** | Final version used by Maven/Gradle after evaluating the dependency tree and conflict resolution rules. | Check dependency tree or dependency insight, not only the build file. |

With the Maven Repository Layout, artifact-level metadata typically resides at:

```text
org/slf4j/slf4j-api/maven-metadata.xml
```

This file may contain `versioning/versions`, `latest`, `release`, and `lastUpdated`. Each entry serves a different purpose: `versions` lists versions present in metadata, whereas `lastUpdated` indicates when metadata was updated in the repository's format. Do not treat `lastUpdated` as an official legal publication date or audit date for individual artifacts.

Illustrative metadata structure example (not the real contents of `slf4j-api`):

```xml
<metadata>
  <groupId>dev.example</groupId>
  <artifactId>audit-client</artifactId>
  <versioning>
    <latest>1.3.0</latest>
    <release>1.3.0</release>
    <versions>
      <version>1.1.0</version>
      <version>1.2.0</version>
      <version>1.3.0</version>
    </versions>
    <lastUpdated>20261130050000</lastUpdated>
  </versioning>
</metadata>
```

When a new release has just been published, the search UI index, metadata, and downloadable files may update at different times. If you do not see the new version in the UI, check the official repository URL and POM before concluding it does not exist.

**Choosing a version:** for reproducible builds, pin a concrete release version and document the project's dependency upgrade policy. Do not pick a version solely because the string looks largest: Maven's version comparison is not plain string comparison, and the highest version is not guaranteed to be compatible with your Java, Kotlin, framework, or other libraries.

## 3. Identifying Packaging Type from the POM

The **POM** (Project Object Model) is the XML document publishing coordinates, metadata, and describing how the artifact is declared to the Maven ecosystem. An important field is `<packaging>`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>audit-client</artifactId>
  <version>1.3.0</version>
  <packaging>jar</packaging>
</project>
```

This is a **minimal illustrative POM**, not yet containing all metadata required to publish to Maven Central. In a POM, when `<packaging>` is omitted, Maven defaults to **`jar`**. Additionally, `groupId` and `version` can be inherited from `<parent>`; thus if they do not appear directly at the root level, read the parent info before concluding the POM lacks coordinates.

| `packaging` type | Typical output | How to interpret on lookup |
| --- | --- | --- |
| `jar` | `artifactId-version.jar` and POM | Common JVM library; `jar` is the default when packaging is omitted. |
| `pom` | POM, typically no main JAR | Common for parent POMs or BOMs managing dependency versions. |
| `war` | `.war` file and POM | Web application archive; cannot automatically be used like an API library JAR. |
| `maven-plugin` | Typically plugin JAR and POM | Plugin running inside Maven; packaging name is not necessarily the file extension. |
| `bundle` | Typically JAR and POM | May appear when building an OSGi bundle with an appropriate plugin. |
| `aar` | `.aar` file and POM when published | Android library package; requires tools that understand this artifact type. |

**Distinguish three concepts:** `packaging` describes the project/artifact type in the POM; **extension** such as `.jar` or `.pom` is the physical filename suffix; **classifier** such as `sources` or `javadoc` distinguishes files sharing the same GAV. Not every packaging matches the extension. For instance, `maven-plugin` is typically distributed as a JAR.

A BOM with `packaging=pom` is usually imported by Maven via `dependencyManagement` with `type=pom` and `scope=import`, for example:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>1.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

This is also why **seeing no main JAR is not enough to conclude an artifact was published erroneously**. Identify the packaging and purpose of the dependency first.

## 4. Reading the File List Accompanying a Version

A typical JAR release may have the following files in the **same version directory**. Fictional example with `dev.example:audit-client:1.3.0`:

```text
dev/example/audit-client/
├── maven-metadata.xml
└── 1.3.0/
    ├── audit-client-1.3.0.pom
    ├── audit-client-1.3.0.jar
    ├── audit-client-1.3.0-sources.jar
    ├── audit-client-1.3.0-javadoc.jar
    ├── audit-client-1.3.0.pom.asc
    ├── audit-client-1.3.0.jar.asc
    ├── audit-client-1.3.0-sources.jar.asc
    └── audit-client-1.3.0-javadoc.jar.asc
```

This list illustrates **a typical case**. The presence of each file depends on project type, publishing configuration, timing, and repository policy.

| File group | Common naming rule | Purpose / lookup value |
| --- | --- | --- |
| **POM** | `artifactId-version.pom` | Confirms coordinates, packaging, dependencies, license, SCM, and developer info. |
| **Main artifact** | `artifactId-version.jar`, `.war`, `.aar`… | Payload consumed by build tools; extension depends on published artifact type. |
| **Sources** | `artifactId-version-sources.jar` | Packaged source code so IDEs support reading and navigation. |
| **Javadoc** | `artifactId-version-javadoc.jar` | API documentation accompanying the release. |
| **Gradle Module Metadata** | `artifactId-version.module`, if present | Describes Gradle-specific variants and dependencies; may coexist alongside POM. |
| **Signature** | `<full-filename>.asc` | Detached OpenPGP signature of the exact corresponding file. |
| **Checksum** | `<filename>.<algorithm>`, if provided by repo | Detects file changes/corruption compared to published digest values. |
| **Version metadata** | `maven-metadata.xml` at artifact level | Serves queries for version lists and version info. |

Some repositories provide checksum files with suffixes such as `.sha1`, `.md5`, `.sha256`, or `.sha512`. Check which files are actually present rather than assuming all types must exist. Checksums verify downloaded bytes; **checksums do not replace verifying signatures and trusted keys** when verifying release provenance.

A detached signature adds its suffix **after the complete filename**: `audit-client-1.3.0.jar.asc`, not `audit-client-1.3.0.asc.jar`. When verifying a release, each signature must match the exact byte version of the signed file.

Regarding source and documentation: `-sources.jar` and `-javadoc.jar` files are not runtime program dependencies. They enrich the developer experience and may be required components in the Maven Central publishing workflow depending on artifact type/applicable policy. Do not confuse them with a separate version or with separate `sources/`, `javadoc/` directories.

## 5. Hands-On Direct Lookup on Maven Central

Suppose you need to verify version `2.0.16` of `org.slf4j:slf4j-api`. Compute the directory from GAV, then try accessing the POM and main JAR:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
```

You can use `curl` to inspect HTTP status and download the POM:

```bash
# Check whether the POM file is reachable.
curl -I -L https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom

# Inspect POM contents to read version, packaging, and dependencies.
curl -fLsS https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom

# Inspect artifact-level metadata to see versions published by the repository.
curl -fLsS https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

In Windows PowerShell, use `curl.exe` if `curl` is mapped to a different alias. These commands are **operational examples** and do not assert that every endpoint, auxiliary file, or version is available at all times.

When needing to list all files in a version directory, you can use a repository browsing UI if the server supports it, or query expected paths directly; Maven repositories are not required to expose a standardized directory listing API. If no listing interface exists, do not conclude files are missing merely because the directory page shows no listing.

### Quick Cross-Check Workflow

```mermaid
flowchart TD
    A[Enter groupId and artifactId] --> B[Search on Maven Central]
    B --> C[Select specific version]
    C --> D[Cross-check POM in repository]
    D --> E{POM exists?}
    E -- No --> F[Check GAV, URL, and sync status]
    E -- Yes --> G[Read packaging and dependencies]
    G --> H[Check appropriate main artifact]
    H --> I[Cross-check sources, javadoc, signatures when applicable]
    I --> J[Test resolving with Maven or Gradle]
```

When acting as a **library consumer**, prioritize compatibility and dependency resolution. When acting as a **publisher**, also verify bundle completeness, verified namespace, POM metadata, signatures, and the version's publish status.

## 6. Checking Which Version Maven or Gradle Actually Uses

Finding a version on Central does not mean your project is running with that version. In a dependency graph, a library may be pulled in via transitive dependencies or altered by conflict resolution rules.

**Maven example** – declaring a specific version:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.16</version>
</dependency>
```

Then, in a Maven project with the plugin properly configured, run:

```bash
mvn dependency:tree -Dincludes=org.slf4j:slf4j-api
```

Dependency tree output helps verify the final version Maven selects in the dependency tree. If you need to download a single artifact for diagnostics, use the `dependency:get` goal of the Maven Dependency Plugin:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16 -Dtransitive=false
```

**Gradle Kotlin DSL example**:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

For a project with a `runtimeClasspath` configuration, this command helps determine the actual version and why it was chosen:

```bash
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` instead of `./gradlew`. Configuration names may differ in Android, Kotlin Multiplatform, or projects using plugins that do not define `runtimeClasspath`.

Both Maven and Gradle typically use caches. When search results on Central differ from build results, also inspect the repositories configured by the project, metadata caches, dependency locks/constraints, and organizational repository mirrors. Do not jump to the conclusion that the Maven Central page has wrong information.

## 7. Lookup Errors and Distinguishing Root Causes

| Symptom | Possibilities to check | How to verify |
| --- | --- | --- |
| Search returns results yet downloading the version fails | Version typed incorrectly, index not synced yet, or pointing to another repo | Verify full GAV and try the exact POM URL on the configured repository. |
| Only `.pom` file visible, no `.jar` | Artifact has `packaging=pom`, commonly a BOM or parent | Read `<packaging>` and usage purpose; do not assume a missing JAR. |
| JAR exists yet `-sources.jar` is missing | Sources publishing not configured or specialized artifact | Check build/bundle config; check current repository requirements. |
| Same library name yet different contents | Two different groups or wrong version chosen | Compare `groupId`, `artifactId`, `version`, and POM. |
| POM lacks group/version at root level | Inherited from parent POM | Check `<parent>` and the POM after inheritance resolution. |
| Gradle/Maven uses a different version than declared | Transitive dependencies, constraints, BOM, or conflict resolution rules | Read `dependency:tree` or `dependencyInsight`. |
| `.asc` file present yet unsure whether trustworthy | Key and signature not yet verified | Verify signature with a trusted key and exact artifact bytes. |
| No `-SNAPSHOT` files on Central release | Snapshot belongs to a separate development repository | Query the right snapshot repo, or use a published release version. |

If the POM or main artifact returns `404`, distinguish **artifact does not exist at that path** from **unreachable** due to proxy, authentication, mirror, or network error. HTTP status, actual URL, and repository configuration are signals for locating the cause.

Another issue is **immutable releases**: on Maven Central, never rely on overwriting the same release version to fix published content. In CI/CD workflows, if a published release has an error, plan to publish a new version following the proper workflow.

## 8. Hands-On Exercise: Reading a Release Set from GAV

Suppose a Maven repository contains these files (all data is fictional):

```text
com/acme/build/build-bom/3.2.0/build-bom-3.2.0.pom
com/acme/build/build-bom/maven-metadata.xml

com/acme/sdk/http-client/3.2.0/http-client-3.2.0.pom
com/acme/sdk/http-client/3.2.0/http-client-3.2.0.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0-sources.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0-javadoc.jar
com/acme/sdk/http-client/3.2.0/http-client-3.2.0.jar.asc
com/acme/sdk/http-client/maven-metadata.xml
```

The POM of `com.acme.build:build-bom:3.2.0` declares `packaging=pom`. The POM of `com.acme.sdk:http-client:3.2.0` declares `packaging=jar`.

Determine:

1. What are the exact GAVs of both artifacts? Should you expect a main JAR for `build-bom` following `artifactId-version.jar`?
2. In the `http-client` directory, which is the main library JAR, which is the source JAR, and which is the documentation JAR?
3. Which file has a listed `.asc` signature? Can you conclude the POM and two auxiliary JARs are also signed?
4. Where should you look to see the versions published by `http-client`? If Gradle still uses version `3.1.0`, what should you check?

### Reference Answers

1. The two GAVs are `com.acme.build:build-bom:3.2.0` and `com.acme.sdk:http-client:3.2.0`. With `packaging=pom`, having no main JAR for a BOM is normal.
2. `http-client-3.2.0.jar` is the main JAR; `http-client-3.2.0-sources.jar` holds source code; `http-client-3.2.0-javadoc.jar` holds API documentation.
3. The list shows only `http-client-3.2.0.jar.asc`. You cannot assert the other files are signed without checking their own signatures.
4. First check `com/acme/sdk/http-client/maven-metadata.xml`; then use Gradle's dependency resolution tools to see which BOM, constraints, or transitive dependencies affect selecting version `3.1.0`.

When looking up a library to add to a project or preparing to publish to Maven Central, always connect three layers of information: **coordinates and version**, **POM and packaging**, and **actual files in the repository**. Search results only find candidates; cross-checking the POM, artifacts, and resolution via Maven/Gradle reveals whether the release meets usage or CI/CD verification needs.
