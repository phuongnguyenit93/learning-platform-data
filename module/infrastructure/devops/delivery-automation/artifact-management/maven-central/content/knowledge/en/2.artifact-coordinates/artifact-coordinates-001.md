# Coordinates `groupId`, `artifactId`, and `version` in the Maven Ecosystem

When a JVM application declares a dependency on a library, Maven or Gradle needs to know **the exact library and the exact version** to download from the artifact repository. The three pieces of information `groupId`, `artifactId`, and `version` form **GAV coordinates** (*Group – Artifact – Version*). This is the foundation for building, managing dependencies, and publishing libraries to Maven Central.

In the JVM library distribution workflow, choosing the right GAV must precede finalizing the POM, signing artifacts, and configuring CI/CD: if the identity is wrong, users may not find the library or may be unable to upgrade as expected.

## 1. What Do GAV Coordinates Identify?

Consider a hypothetical library with coordinates:

```text
com.example.toolkit:date-kit:1.4.2
└──────┬───────┘ └───┬──┘ └─┬─┘
     groupId     artifactId version
```

| Component | Example value | Meaning |
| --- | --- | --- |
| `groupId` | `com.example.toolkit` | Namespace of the publishing organization or team, usually written as a reversed domain name. |
| `artifactId` | `date-kit` | Name of **a specific library or module** within that namespace. |
| `version` | `1.4.2` | Version of the module the project intends to use or release. |

Combining all three components identifies **one version of one module**. For example:

- `com.example.toolkit:date-kit:1.4.2` and `com.example.toolkit:date-kit:1.5.0` are **two versions of the same module**.
- `com.example.toolkit:date-kit:1.4.2` and `com.example.toolkit:time-kit:1.4.2` are **two different modules**.
- `com.example.toolkit:date-kit:1.4.2` and `org.sample:date-kit:1.4.2` have **two different `groupId`s** and therefore are not the same coordinates.

In this example, `com.example.toolkit` is only a hypothetical name for illustration; ownership of the `example.com` domain is not implicitly assumed.

**Distinguishing concepts:** a *project* is the project building the library; a *module* is the unit managed for dependencies by coordinates; an *artifact* is an output file such as a JAR or POM placed in a repository. One module can have multiple artifact files associated with the same version.

## 2. Choosing `groupId`: Namespace and Publishing Rights

A common convention is reversing the publisher's domain name:

| Hypothetical scenario | Illustrative `groupId` |
| --- | --- |
| Team owns domain `example.org` | `org.example` or `org.example.libs` |
| Company owns domain `acme.test` | `test.acme` or `test.acme.platform` |
| Author has a namespace granted via GitHub identity | Can use forms like `io.github.<account-name>` per namespace verification rules |

For Maven Central, **picking a `groupId` that looks valid does not mean having publishing rights**. The publisher must have a verified namespace or corresponding permissions in Maven Central's publishing management system. Verification can tie to domain control or an ownership-proof method supported by the service.

Before the first release, check:

1. The namespace is verified and the account or CI workflow is authorized to publish under that namespace.
2. The `groupId` in the POM actually falls within the authorized namespace scope.
3. The `groupId` name will remain suitable as the project adds more modules; avoid having to rename coordinates solely due to internal refactoring.

Do not confuse `groupId` with Java/Kotlin package names. A library can publish under `com.example.toolkit` while source code uses package `com.example.time`; the two names **are not required to match**. Even so, keeping naming consistent helps users recognize the library's origin.

## 3. Choosing `artifactId`: The Module Name Users Declare

`artifactId` should be concise, predictable, and stable. In a multi-module project, you might name them:

```text
com.example.toolkit:date-kit:1.4.2
com.example.toolkit:date-kit-json:1.4.2
com.example.toolkit:date-kit-testing:1.4.2
```

These names represent the core library, JSON integration, and testing utilities. They share a `groupId` yet remain **separate artifacts**, each with its own POM and dependency relationships.

Changing `artifactId` after publishing is akin to changing the library's lookup address: old dependency declarations do not automatically redirect to the new name. When coordinates genuinely must move, the publisher must provide a clear compatibility plan or migration guide; Maven provides a POM *relocation* mechanism for certain coordinate moves.

## 4. Choosing `version`: Release Identity and Reproducibility

`version` is part of module identity and must be managed intentionally. The `MAJOR.MINOR.PATCH` scheme, such as `1.4.2`, is very common:

- **MAJOR**: usually incremented for incompatible API contract changes.
- **MINOR**: usually incremented when adding backward-compatible capabilities.
- **PATCH**: usually incremented for compatible bug fixes.

This is how **Semantic Versioning** is applied when a project actively commits to those rules; **Maven does not require every library to follow SemVer**. Maven has its own rules for comparing version strings and suffixes, so do not assume every spelling of `alpha`, `rc`, `final`, or metadata carries identical meaning across every tool.

### Release and SNAPSHOT

| Version | Purpose | Usage characteristics |
| --- | --- | --- |
| `1.4.2` | Official release | Users expect stable content. A version published to Maven Central cannot be replaced with different content under the same coordinates. |
| `1.4.3-SNAPSHOT` | Development build | Content can change across repeated builds and uploads; normally resides in a dedicated snapshot repository, not as a final release on Maven Central. |
| `2.0.0-rc1` | Release candidate | A distinct version string; conventions like `rc1` are chosen by the project. |

For example, after `com.example.toolkit:date-kit:1.4.2` is released, if a bug is found, fix the source code and publish `1.4.3` (or the next appropriate version). **Do not overwrite `1.4.2`**: doing so causes two builds declaring the same GAV to receive different bytes, breaking verification and reproducibility.

**For applications consuming libraries, prefer pinning explicit versions** such as `1.4.2`. Version ranges or dynamic versions can cause builds to change over time. For example, Maven supports range syntax like `[1.4,2.0)`, while Gradle supports dynamic versions like `1.+`; those are two syntaxes from two different tools and require proper dependency locking policies if used.

## 5. Representing GAV in Maven and Gradle

### 5.1. Projects Published With Maven

GAV fields sit in `pom.xml` at the `project` level:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.toolkit</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.4.2</version>
    <packaging>jar</packaging>
</project>
```

This is a minimal POM illustrating **coordinates**, not yet a complete POM for publishing to Maven Central. When publishing, prepare additional required metadata, license details, developers, source control info, and related artifacts per applicable publishing policies.

`<packaging>jar</packaging>` specifies the primary packaging format; `jar` is also the default for many Maven projects. `packaging` **is not a fourth component of GAV**, yet helps tools determine the build lifecycle and primary artifact.

In Maven, `groupId` and `version` can be inherited from a parent POM. If a child project does not declare these two fields directly, inspect the **final resolved values** (*effective POM*) before publishing. The module's `artifactId` must still be specified.

### 5.2. Applications Consuming a Library via Maven

Consuming applications declare exact GAV inside the `dependencies` section:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.toolkit</groupId>
        <artifactId>date-kit</artifactId>
        <version>1.4.2</version>
    </dependency>
</dependencies>
```

Maven uses repository configurations along with the library's POM to retrieve artifacts and resolve *transitive dependencies*. Having the right GAV does not guarantee downloadability: that version must **actually be published** in a configured repository.

### 5.3. Applications Consuming a Library via Gradle

With Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.toolkit:date-kit:1.4.2")
}
```

The string `"group:artifact:version"` maps directly to GAV in Maven. With Groovy DSL (`build.gradle`), the equivalent dependency declaration is:

```groovy
dependencies {
    implementation 'com.example.toolkit:date-kit:1.4.2'
}
```

To **publish** a library from Gradle, distinguish project properties from publication coordinates. Minimal example in `build.gradle.kts`:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.toolkit"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }
}
```

`group` and `version` set two components of GAV. If `artifactId` is not specified on `MavenPublication`, Gradle normally defaults to the project name (`project.name`), so a directory or module name differing from `date-kit` can yield unintended coordinates. The configuration above shows only coordinates and publication; a complete publishing config also needs POM metadata, signing, credentials, and the appropriate publishing channel.

## 6. How Are Coordinates Mapped to Repository Paths?

Standard Maven repositories use a GAV-based layout: replace dots in `groupId` with slashes, followed by `artifactId`, `version`, and filename. With the hypothetical example:

```text
com.example.toolkit:date-kit:1.4.2
                  │
                  ▼
com/example/toolkit/date-kit/1.4.2/
├── date-kit-1.4.2.pom
├── date-kit-1.4.2.jar
├── date-kit-1.4.2-sources.jar
└── date-kit-1.4.2-javadoc.jar
```

This is an **illustrative layout**, not a claim that those hypothetical files actually exist on Maven Central. For a real release, a repository may also contain signatures and checksums. A POM-only library or another packaging type also has a file set differing from a typical JAR example.

The POM path segment in this example is:

```text
com/example/toolkit/date-kit/1.4.2/date-kit-1.4.2.pom
```

Therefore, when verifying a published library, checking the GAV-based path catches many typos in `groupId`, `artifactId`, or `version`. Search pages may update their index later than artifact availability; inspecting the repository directly is a useful cross-check.

### When Is GAV Not Enough to Point to One Exact File?

GAV identifies a module version; **artifact type** (`type`/`extension`) and **classifier** identify variant files. For example, `date-kit-1.4.2-sources.jar` uses classifier `sources` yet still belongs to module `com.example.toolkit:date-kit:1.4.2`.

In Maven you can request the source-code artifact with:

```xml
<dependency>
    <groupId>com.example.toolkit</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.4.2</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
```

Standard libraries normally point application dependencies to the main artifact; `sources` and `javadoc` files primarily serve IDEs and documentation. There is no need to add `sources` to runtime dependencies.

## 7. Role of GAV in Dependencies and Reproducibility

Suppose application `billing-service` depends directly on:

```text
com.example.toolkit:date-kit:1.4.2
```

The POM of `date-kit` in turn depends on `org.sample:calendar-core:2.0.0`. Build tools can bring `calendar-core` into the dependency tree even when the application does not declare it directly. If multiple libraries pull in different versions of `calendar-core`, Maven and Gradle apply **their own conflict resolution rules**; a version appearing in one POM does not guarantee it is the final version on the classpath.

Inspect the actual dependency set using:

```bash
# Maven: view the dependency tree of the open project
mvn dependency:tree

# Gradle: view dependencies of runtime classpath
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, `gradlew.bat` can replace `./gradlew`. These commands apply to **consuming projects or library projects** respectively; run them inside a directory with a valid build configuration.

For reproducible builds, besides pinning GAV you must control repository sources, transitive dependencies, and locking or version-management configs if required by the project. Identical GAVs across **two different repositories** do not automatically guarantee both store identical content, making artifact origin an important part of the software supply chain.

## 8. Common Mistakes When Preparing a Maven Central Release

| Scenario | Practical problem | Remediation |
| --- | --- | --- |
| Choosing a `groupId` without a verified namespace | Repository rejects publishing or account lacks permissions | Verify namespace and publishing rights before configuring CI/CD. |
| `artifactId` in Gradle differs from expected name | Publication appears under unintended coordinates | Check `project.name` and set `artifactId` explicitly in publication. |
| Declaring `1.4.2` when only `1.4.3` was published | Tools cannot find the requested version | Cross-check exact GAV against contents present in the repository. |
| Using `1.4.3-SNAPSHOT` with only Maven Central release configured | Cannot download snapshot | Use an appropriate snapshot repository during development or depend on a published release. |
| Modifying JAR and attempting to re-upload under `1.4.2` | Violates release immutability | Increment version and publish a new GAV. |
| Changing `groupId` or `artifactId` across releases without notice | Users continue referencing the old address | Keep coordinates stable or publish migration guides; consider POM relocation when appropriate. |
| Checking JAR filename while ignoring POM | Missing metadata or broken dependencies | Check POM, main artifact, and publication info before releasing. |

Note: `name` and `description` in the POM are human-readable display fields; they **do not replace** `groupId`, `artifactId`, `version`. Likewise, valid GAV coordinates alone do not satisfy Maven Central eligibility: metadata, source artifacts, licenses, signatures, and release verification steps are also required.

## 9. Workflow for Applying GAV to a New Library

A team building a date-and-time library for the JVM can follow this sequence:

1. **Choose a namespace under the team's control.** Verify the publishing namespace with Maven Central before using the corresponding `groupId`.
2. **Name `artifactId` after the module's role.** For example `date-kit`, independent of temporary directory names on a developer's machine.
3. **Choose version per release policy.** Use `1.0.0` if it is the first stable release under project policy; during development, `1.0.0-SNAPSHOT` can be used in an appropriate repository.
4. **Configure the same GAV in build and publication.** Inspect generated POMs, especially in multi-module projects or projects with a parent POM.
5. **Complete the release artifact set.** Ensure the main JAR (if applicable), POM, sources, documentation, signatures, and metadata satisfy current publishing requirements.
6. **Verify the published release.** Check coordinates, repository paths, and try declaring a dependency at that exact version from another JVM project; then document the GAV clearly in usage docs.

### Practice Exercise

A hypothetical team owns the valid namespace `org.example.analytics` and wants to publish module `metrics-core`, version `0.9.0`.

**Question 1.** Write the GAV, Maven dependency declaration, and POM path according to Maven repository layout.

**Reference Answer:**

```text
GAV:
org.example.analytics:metrics-core:0.9.0

POM path:
org/example/analytics/metrics-core/0.9.0/metrics-core-0.9.0.pom
```

```xml
<dependency>
    <groupId>org.example.analytics</groupId>
    <artifactId>metrics-core</artifactId>
    <version>0.9.0</version>
</dependency>
```

**Question 2.** Version `0.9.0` was published yet contains a bug. Is it allowed to keep the same GAV and replace the JAR contents?

**Answer:** No. Publish a **new version**, such as `0.9.1` if consistent with versioning policy, so every release continues to bind to immutable content.

**Question 3.** Are two libraries with the same `artifactId=metrics-core` and `version=0.9.0` yet different `groupId`s considered the same coordinates?

**Answer:** No. `groupId` is a mandatory part of GAV and gives the two modules distinct identities.

When designing a library for release, document the intended GAV from the start and use it consistently across docs, POMs, Gradle/Maven configs, CI/CD workflows, and release verification steps. This consistency allows users to declare dependencies accurately and trace artifact provenance.
