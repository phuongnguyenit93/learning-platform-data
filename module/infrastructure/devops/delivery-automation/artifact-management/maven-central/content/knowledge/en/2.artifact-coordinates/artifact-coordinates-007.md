# Role of POM and maven-metadata.xml in Artifact Resolution

## 1. Why Does a GAV Coordinate Need Additional Information?

In Maven Central, a JVM library is normally referenced by **GAV** coordinates: `groupId:artifactId:version`. For example, `org.slf4j:slf4j-api:2.0.16` pinpoints the exact publishing group, artifact name, and version. However, build tools also need to know:

- At which path in the repository does the artifact reside?
- Which versions are available to choose from if configuration permits a version range?
- Which libraries does that release depend on, under what scope and conditions?
- For a `SNAPSHOT` version, if supported by the repository, which physical build file does it actually correspond to?

Two key metadata files answer these different sets of questions:

| File | Primary role | Information scope |
| --- | --- | --- |
| **POM** (`*.pom`, XML following the Maven Project Object Model) | Describes **one artifact at one version** and details needed to process dependencies, inheritance, and packaging | Bound to a specific `groupId:artifactId:version` |
| **`maven-metadata.xml`** | Describes **available versions** and, in some contexts, snapshot build selection or plugin lookup | Can sit at group, artifact, or snapshot-version level depending on purpose |

A helpful distinction: **the POM answers "what is this version and what does it need?"; `maven-metadata.xml` answers "which versions or builds does the repository know about?"**. Both support artifact resolution without replacing each other.

This is core knowledge in the *Artifact Identification* chapter: to publish a library to Maven Central, publishers must package exact GAVs and POMs; to consume libraries with Maven, Gradle, or CI/CD, consumers must understand how tools select versions and download related components.

## 2. Paths in a Maven Repository

Under standard Maven repository layout, dots in `groupId` convert to slashes, followed by `artifactId` and `version`:

```text
groupId    = org.slf4j
artifactId = slf4j-api
version    = 2.0.16

org/slf4j/slf4j-api/
├── maven-metadata.xml
└── 2.0.16/
    ├── slf4j-api-2.0.16.pom
    └── slf4j-api-2.0.16.jar
```

The diagram shows only files relevant to this lesson; real repositories can hold additional versions, source JARs, Javadoc JARs, signatures, and checksums.

For example, the POM matching the GAV above has this path-rule address:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
```

Artifact-level metadata sits at:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

**Key takeaway:** Once a fixed release version such as `2.0.16` is known, a client can compute the POM/JAR file paths directly from GAV and repository layout rules. It does not necessarily have to read `maven-metadata.xml` to locate those paths. Metadata becomes crucial when *selecting* versions or handling special contexts.

## 3. How Does the POM Participate in Dependency Resolution?

### 3.1. POM Published Alongside the Artifact

Publishers supply a POM containing identity, packaging, and required dependencies. Illustrative example for hypothetical library `com.example:report-core:1.3.0`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>
  <packaging>jar</packaging>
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

This is an abbreviated POM illustrating **dependency resolution**, not yet a POM with sufficient metadata for actual Maven Central publishing. `com.example` and `report-core` are hypothetical; the example does not guarantee artifact existence.

When an application declares `com.example:report-core:1.3.0`, Maven must read its POM to discover dependency `org.slf4j:slf4j-api:2.0.16`. Maven continues reading POMs of related dependencies to construct the **transitive dependency graph**.

```mermaid
flowchart TD
    A["Application: declares report-core:1.3.0"] --> B["Download report-core POM"]
    B --> C["Read dependency slf4j-api:2.0.16"]
    C --> D["Resolve POM and JAR of slf4j-api"]
    B --> E["Download report-core:1.3.0 JAR"]
    D --> F["Classpath after conflict resolution"]
    E --> F
```

A downloadable JAR **does not guarantee** its entire dependency graph resolves: the POM might declare non-existent coordinates, require a missing parent POM, or hit conflicting version constraints.

### 3.2. POM Sections That Affect Outcomes

| Field / mechanism | Impact on consumers |
| --- | --- |
| `groupId`, `artifactId`, `version` | Identify module and version to download; must align with repository paths. |
| `packaging` | Indicates primary artifact type: `jar`, `pom`, etc.; a BOM typically uses `packaging=pom` with no main JAR. |
| `dependencies` | Lists direct dependencies, serving as the starting point for transitive resolution. |
| `scope` | Affects which dependencies land on compile, test, and runtime classpaths and transitivity per Maven rules. |
| `optional` | When `true`, the dependency is not propagated automatically to library consumers; consumers must declare it directly if needed. |
| `exclusions` | Removes a specific transitive dependency branch from resolution paths. |
| `dependencyManagement` | Sets default versions or configs for dependencies declared elsewhere; by itself, does not add dependencies to the classpath. |
| `parent` | Enables inheriting configs/metadata; Maven may need to resolve the parent POM to construct the effective model. |
| `properties`, `profiles` | Can affect interpolated values or effective config depending on environment and activation conditions. |

A **BOM** (Bill of Materials) is typically a POM with `packaging=pom`, containing `dependencyManagement`, imported to align versions across related libraries. Example in a Maven application:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>report-bom</artifactId>
      <version>1.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

The snippet above illustrates syntax only; BOM `com.example:report-bom:1.3.0` is assumed to exist and manage desired versions. Importing a BOM governs versions yet **does not automatically add** `report-core` or other libraries to dependencies.

### 3.3. Raw POM, Parent POM, and Effective POM

A POM downloaded from a repository sometimes references `<parent>`, `properties`, or `dependencyManagement`. Maven constructs the **effective POM** (*effective POM*) by merging applicable configurations before computing full resolution. Hence, reading a single `<dependency>` element in a raw POM sometimes hides the final version.

For instance, module A's POM declares dependency X without a `version`, while its parent POM manages X's version in `dependencyManagement`. Maven finds the version after processing the parent. If the parent cannot be downloaded, resolving A can fail even when A's JAR exists.

When multiple dependency paths lead to different versions of the same artifact, Maven uses **dependency mediation**; typically the version closer to the root wins, and at equal depth declaration order can decide. Gradle uses a different version-selection mechanism, so never assume both tools always produce identical dependency graphs.

## 4. What Information Does `maven-metadata.xml` Hold?

### 4.1. Artifact-Level Metadata: Version List

Artifact-level metadata sits at:

```text
<repository-root>/<groupId-as-path>/<artifactId>/maven-metadata.xml
```

**Hypothetical** example for `com.example:report-core`:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <versioning>
    <latest>1.3.0</latest>
    <release>1.3.0</release>
    <versions>
      <version>1.1.0</version>
      <version>1.2.0</version>
      <version>1.3.0</version>
    </versions>
    <lastUpdated>20261130053000</lastUpdated>
  </versioning>
</metadata>
```

Meaning of elements:

- `<versions>`: version strings listed by the repository for the artifact.
- `<latest>`: newest version recorded in repository metadata; not an assertion that this version is stable or best suited.
- `<release>`: newest release version recorded in metadata.
- `<lastUpdated>`: timestamp when metadata updated, formatted `yyyyMMddHHmmss`; useful for detecting metadata changes, not security proof of the artifact.

Do not use `<latest>` or `<release>` as substitutes for deliberately choosing versions. Maven previously supported special version tokens `LATEST`/`RELEASE` in some contexts, yet they should not be used for reproducible builds. A version list also does not guarantee every corresponding POM/JAR is complete or compatible with your runtime.

### 4.2. Snapshot-Version-Level Metadata: Selecting a Build

In a **SNAPSHOT-enabled** repository, a logical version like `2.0.0-SNAPSHOT` can be stored under filenames containing timestamps and build numbers. Metadata inside the snapshot version directory maps the logical version to physical files:

```text
com/example/report-core/2.0.0-SNAPSHOT/
├── maven-metadata.xml
├── report-core-2.0.0-20261130.053000-2.pom
└── report-core-2.0.0-20261130.053000-2.jar
```

An abbreviated metadata snippet might look like:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>2.0.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.053000</timestamp>
      <buildNumber>2</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.0.0-20261130.053000-2</value>
        <updated>20261130053000</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>2.0.0-20261130.053000-2</value>
        <updated>20261130053000</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

Clients read `snapshotVersions` to pinpoint the actual file for the requested extension/classifier. Snapshot builds can change over time even while the consumer's dependency still reads `2.0.0-SNAPSHOT`; therefore snapshots are **unsuitable for representing production releases requiring strict reproducibility**.

**Note on Maven Central:** Maven Central is for stable releases, not a general `SNAPSHOT` publishing repository. The snapshot example above describes general Maven repository mechanics requiring a **dedicated snapshot repository** whose policy permits snapshots.

### 4.3. Group-Level Metadata: Maven Plugin Lookup

Another variant of `maven-metadata.xml` can reside in a groupId directory and hold **plugin prefix → artifactId** mappings. For instance, when Maven is asked to run a goal by plugin prefix, metadata for plugin groups helps locate the matching plugin. This is neither `report-core`'s version list nor a declaration of transitive dependencies.

Therefore, you cannot infer the meaning of `maven-metadata.xml` from filename alone. Check both its **path** and its inner XML elements.

## 5. Illustrating Resolution Flow From the Consumer Side

Suppose an application declares a fixed dependency:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.16</version>
</dependency>
```

Conceptually, Maven proceeds as follows:

1. Determine effective repositories (typically Maven Central for public dependencies, potentially influenced by `settings.xml`, mirrors, and project config).
2. Map GAV to POM and JAR paths using repository layout.
3. Read the POM to determine descriptors, parent, and required dependencies.
4. Continue resolving related dependencies, applying dependency management, scopes, exclusions, and version-selection rules.
5. Download needed files into the local repository cache and place appropriate artifacts on the build task's classpath.

If the dependency uses a **version range**, such as:

```xml
<version>[2.0.0,3.0.0)</version>
```

then Maven needs available version listings to pick a version satisfying the range. Artifact-level metadata plays a practical role in this step. However, version ranges can shift results when new releases appear in repositories; pinned versions or appropriate version locking are generally easier to control in CI/CD.

If requesting a `SNAPSHOT` version on a snapshot repository, Maven also needs version-level metadata to locate the timestamped snapshot. Never apply this snapshot workflow to a fixed release on Maven Central.

### Comparing Outcomes From Maven and Gradle

In Gradle Kotlin DSL, the corresponding fixed dependency is declared as:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Gradle can read POMs to learn dependencies from Maven-standard published libraries. For modules published with **Gradle Module Metadata** (`.module`), Gradle can even prefer richer metadata when repositories and configs permit. Thus, while the POM is central in Maven, it is not always Gradle's sole metadata source.

## 6. When Metadata Is Wrong or Caches Are Stale: Systematic Diagnosis

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| `Could not find artifact` for fixed GAV | Wrong GAV; version not yet published; mirror/repository lacks artifact; download blocked | Verify exact GAV and version URL; check active repositories and publish status. |
| Version range fails to pick expected version | Metadata not updated yet, range bounds exclude newer version, different repositories | Check `<versions>` and range expression; inspect metadata per repository. |
| JAR exists yet transitive dependencies are missing | POM missing/wrong dependencies; parent POM or declared dependency unresolvable | Read downloaded POM, parent POM, dependency tree, and full error messages. |
| New version published yet client still reports not found | Repository/CDN or local cache holds stale data; prior failed download was cached | Check direct remote path and cache update policies before refreshing. |
| Build uses old snapshot | Snapshot metadata or cache not refreshed per update policy | Check snapshot repository, update timestamps, and snapshot-level metadata. |
| Maven and Gradle select different dependencies | Different mediation/conflict resolution rules; Gradle Module Metadata; differing repo or constraint configs | Compare dependency graphs and actual metadata read by each tool. |

Maven keeps a **local repository** (usually `~/.m2/repository`) to cache artifacts and repository info; local metadata files may be named `maven-metadata-<repository-id>.xml`. Never treat a local copy as proof that current metadata on Maven Central is identical.

Useful commands:

```bash
# Run in a Maven project with dependencies to inspect
mvn dependency:tree

# Download a specific release coordinate to test resolution
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16

# Force Maven to re-check snapshots and previously missing cached releases
mvn -U dependency:resolve

# In a Gradle JVM project with Gradle Wrapper
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` instead of `./gradlew`. The Maven Dependency Plugin must be available to run `dependency:*` goals. Depending on the project, the Gradle configuration to inspect may be named something other than `runtimeClasspath`. The `-U` flag is a reasonable check for stale caches, yet **cannot fix a wrong GAV or a genuinely non-existent artifact**.

To inspect the public POM and metadata of the SLF4J example via HTTP:

```bash
curl -fL https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom
curl -fL https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

Open both resources and answer: where does the POM describe dependencies of **version 2.0.16**? Where does metadata list **versions of artifact slf4j-api**? The differing structures of the two files directly reflect their two distinct roles.

## 7. Publisher Perspective: Pre- and Post-Release Checks

For teams publishing JVM libraries to Maven Central, POMs and metadata carry different operational responsibilities:

- **The POM is prepared by the publisher.** It must accurately declare GAV, project details, licenses, SCM, developers, and dependencies meeting publishing requirements; build outputs must match the exact version.
- **Repository metadata is generated or updated by the publishing system/repository manager from published artifacts.** Publishers should observe results post-publish rather than trying to edit Maven Central's `maven-metadata.xml` manually like project source code.
- **Check consistency:** the new version appears in artifact-level metadata, corresponding POM/JAR paths are reachable, the POM has exact GAV and dependencies, and sources/Javadoc/signatures satisfy publishing requirements.
- **Test from a clean consumer environment:** try fetching the published GAV in an independent Maven/Gradle project to catch errors that build-machine caches might mask.
- **Separate integrity from metadata:** POM and `maven-metadata.xml` assist dependency resolution; signatures/checksums and provenance verification answer separate questions about downloaded file trustworthiness.

A release published on Maven Central is normally immutable. If a wrong POM or dependency is found after publishing, publishers must plan an appropriate fix—usually releasing a **new version**—rather than editing content under coordinates consumers already use.

## 8. Practice Exercises and Self-Check Questions

**Practice 1 — Reading descriptors and version indexes**

1. Open both SLF4J URLs in Section 6. Identify the GAV in the POM and list several versions inside `<versions>` of metadata.
2. Explain why `2.0.16` lets clients compute the `.pom` path immediately, whereas `[2.0.0,3.0.0)` requires additional data on available versions.
3. If a project website announces a new version not yet listed in metadata, propose verification steps before editing dependency declarations.

**Practice 2 — Finding bugs in a hypothetical publishing model**

A team publishes `com.example:report-core:1.3.0`. The JAR is downloadable, yet its POM declares an unpublished `com.example:report-util:9.9.9`. Artifact-level metadata for `report-core` still lists `1.3.0`.

Determine:

- Why can depending on `report-core:1.3.0` still fail even though metadata lists that version?
- Which file must be inspected to spot the broken dependency: POM or `maven-metadata.xml`?
- What should the publisher fix before releasing the next version, and what should consumers verify when upgrading?

**Self-assessment:** Learners have mastered this lesson when they can explain how POMs and metadata serve two distinct stages of artifact resolution; distinguish artifact-level metadata from snapshot-level metadata; identify the roles of parent POMs, dependency management, and transitive dependencies; and verify a GAV using Maven, Gradle, and public Maven Central files.
