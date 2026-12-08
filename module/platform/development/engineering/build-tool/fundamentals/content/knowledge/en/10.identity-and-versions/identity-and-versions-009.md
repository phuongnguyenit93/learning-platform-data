# Identifying Artifacts by Version and Tracing Back to Source Code

When a Java project is built and published, the output is typically one or more artifacts such as JARs, WARs, source archives, or documentation. So that other projects can locate and use the right artifact, the build ecosystem needs a stable identification scheme. In Maven and Gradle, a library module's standard identity is based on **group**, **artifact/module name**, and **version**.

The identifier tells you which group an artifact belongs to, its module name, and the version under which it was released. However, looking at artifact coordinates alone does not necessarily reveal which Git commit produced it. To trace a running JAR back to source code, you need to combine version coordinates with build metadata, commit hashes, checksums, and build provenance information.

## 1. What Is an Artifact and Why Does It Need Identity?

An **artifact** is a product created or distributed by a build process. In a Java project, an artifact is typically a JAR or WAR; additionally, it can be a sources JAR, a Javadoc JAR, a ZIP file, a report, an SBOM, or a package published to a repository.

For example, an order-processing library might produce:

```text
order-service-1.4.0.jar
order-service-1.4.0-sources.jar
order-service-1.4.0-javadoc.jar
order-service-1.4.0.pom
```

These files are associated with the same module and version, yet their contents and purposes differ. The primary JAR contains the library's bytecode and resources; `sources.jar` holds source code so IDEs can support viewing or debugging; `javadoc.jar` contains API documentation; the POM describes metadata and dependencies in Maven format.

If a repository only stored files with arbitrary names like `latest.jar` or `final-new.jar`, consumers would struggle to know which exact artifact to download, which version is in use, and whether two files with the same name share identical content. Artifact coordinates solve the identification problem at the module and version level.

## 2. Artifact Coordinates: Group, Artifact, and Version

In Maven, an artifact's basic identifier is:

```text
groupId:artifactId:version
```

For example:

```text
com.example.orders:order-service:1.4.0
```

Meaning of the three components:

| Component | Role | Example |
|---|---|---|
| `groupId` | Group or namespace organizing related modules. | `com.example.orders` |
| `artifactId` | Name of the module or artifact within the group. | `order-service` |
| `version` | Published version. | `1.4.0` |

`groupId` is typically named after the organization's or project's namespace. `artifactId` typically reflects the module name. These two values do not have to match Java packages. For example, artifact `com.example.orders:order-service` can contain packages like `com.example.order.api` and `com.example.order.domain`.

### 2.1. Classifiers and Extensions

In Maven repositories, beyond GAV there can also be **classifier** and **extension** to distinguish artifact files sharing the same module/version coordinates.

- **Extension** is the file format suffix, such as `jar`, `war`, `pom`, `zip`.
- **Classifier** distinguishes a variant or supplemental content, such as `sources`, `javadoc`, `tests`.

Example artifacts belonging to `com.example.orders:order-service:1.4.0`:

```text
order-service-1.4.0.jar
order-service-1.4.0-sources.jar
order-service-1.4.0-javadoc.jar
order-service-1.4.0-tests.jar
```

In the names above, `sources`, `javadoc`, and `tests` are classifiers; `jar` is the extension. The same GAV with different classifiers or extensions can represent distinct files.

Maven commonly represents full coordinates in the form:

```text
groupId:artifactId:version[:extension[:classifier]]
```

In Maven dependency declarations, the `<type>` element is typically used to specify the artifact kind and maps to the corresponding extension/handler; `classifier` is a separate field. Thus, when working with specialized artifacts, consider both `type` and `classifier` rather than looking only at GAV.

### 2.2. Artifact Path in a Maven Repository

A Maven repository organizes artifacts by group, artifact, and version. Dots in `groupId` are converted into `/` separators in the repository path.

For coordinates:

```text
com.example.orders:order-service:1.4.0
```

the Maven repository path typically looks like:

```text
com/example/orders/order-service/1.4.0/
├── order-service-1.4.0.jar
├── order-service-1.4.0.pom
├── order-service-1.4.0-sources.jar
└── order-service-1.4.0-javadoc.jar
```

This layout enables repositories and build tools to locate the exact artifact when consumers request matching coordinates. In practice, checksums, signatures, repository metadata, and Gradle Module Metadata may also accompany them.

## 3. Module Identification in Gradle

Gradle uses module identifiers of the form:

```text
group:name:version
```

For example:

```text
com.example.orders:order-service:1.4.0
```

For dependencies from Maven repositories, this notation aligns directly with GAV coordinates. In a Gradle build, `group` and `version` are project properties; the project name is typically used as the default artifact/module name, though it can be configured separately when publishing.

Example configuration:

```groovy
// build.gradle
plugins {
    id 'java-library'
}

group = 'com.example.orders'
version = '1.4.0'

base {
    archivesName = 'order-service'
}
```

These properties define the module coordinates when consuming or publishing. `archivesName` controls the generated archive filename where applicable; when publishing to Maven, `artifactId` can be set explicitly in the publication.

### 3.1. Declaring Gradle Dependencies by Coordinates

Another project can consume the published library:

```groovy
repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.example.com/releases')
    }
}

dependencies {
    implementation 'com.example.orders:order-service:1.4.0'
}
```

Gradle searches for the module by group, name, and version across configured repositories, then resolves the metadata and artifacts required for the corresponding configuration.

### 3.2. Publishing a Java Component to a Maven Repository

Gradle includes the `maven-publish` plugin to publish components in Maven repository format.

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.orders'
version = '1.4.0'

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-service'
        }
    }

    repositories {
        maven {
            name = 'localTest'
            url = layout.buildDirectory.dir('repo').get().asFile.toURI()
        }
    }
}
```

Command to publish to the local test repository:

```bash
./gradlew publish
```

This example creates a publication from the Java component and publishes it to `build/repo`. For shared repositories, configure URLs and credentials via environment variables or CI secrets per organizational policy. Do not place passwords or tokens in committed build scripts.

### 3.3. Gradle Module Metadata and POM

When publishing with Gradle, a Maven repository can contain both a POM and Gradle Module Metadata (`.module`). The POM describes coordinates, dependencies, and metadata under the Maven model. Gradle Module Metadata can additionally express variants, capabilities, attributes, and dependency constraints that the POM model cannot fully capture.

Thus, `group:name:version` coordinates identify the module at the baseline level; metadata enables Gradle to select the variant matching consumer needs, such as compile/runtime or specific attributes.

## 4. Artifact Versions and the Meaning of Version

Version is a crucial part of identity. It tells consumers which module release is being requested. However, Maven and Gradle do not enforce a single release policy across all projects. Development teams must choose a versioning convention and enforce it in the publishing workflow.

### 4.1. Release Versions

A release version is typically a stable value, for example:

```text
1.4.0
1.4.1
2.0.0
```

Many teams apply Semantic Versioning:

```text
MAJOR.MINOR.PATCH
```

- **MAJOR** increments for incompatible changes under the project's API policy.
- **MINOR** increments when adding backward-compatible functionality.
- **PATCH** increments for backward-compatible bug fixes.

SemVer is a convention chosen by the project; simply having three numeric parts does not mean the build tool automatically verifies that source changes follow compatibility rules.

### 4.2. Pre-Release Versions

Before an official release, teams can publish test builds such as:

```text
1.5.0-alpha.1
1.5.0-beta.2
1.5.0-rc.1
```

These versions indicate development states prior to release. How they are ordered and selected still depends on tool rules, repository metadata, and the project's versioning conventions. Do not assume every system interprets every version string identically to SemVer.

### 4.3. Snapshots and In-Development Versions

Maven commonly uses the `-SNAPSHOT` suffix for in-development versions:

```text
1.5.0-SNAPSHOT
```

A snapshot is a development version that can be republished as source code changes. Maven repositories can store snapshot artifacts under names containing timestamps and build numbers while updating metadata to locate the latest snapshot.

Because snapshots can change content while logical coordinates remain identical, they are suitable for integration during development but should not be treated as immutable releases. For official releases, use fixed versions and repositories enforcing non-overwrite policies on published artifacts.

Gradle can consume snapshot versions from Maven repositories and also supports dynamic selectors such as `1.+` or `latest.release`. Dynamic selectors allow resolution results to change over time or as repository metadata changes. Use them only when truly needed, while considering dependency locking and appropriate cache durations.

### 4.4. Fixed Versions, Dynamic Versions, and Dependency Locking

| Declaration Style | Example | Characteristics |
|---|---|---|
| Fixed version | `1.4.0` | Requests that exact logical version. |
| Snapshot | `1.5.0-SNAPSHOT` | Development version that can be updated in the repository. |
| Dynamic version | `1.+` | Build tool selects a matching version per metadata and resolution rules. |
| Version range | `[1.2,2.0)` | Requests a version within a range using tool-supported syntax. |

In Gradle, dependency locking can record resolved versions so subsequent builds use the same selection. Locking stabilizes version selection, though it does not guarantee a repository cannot overwrite the content of an already published artifact. To increase reliability, combine immutable releases, checksums/verification, and repository controls.

In Maven, `dependencyManagement` and BOMs help manage versions across modules; Maven also provides other dependency control mechanisms. Regardless of the tool, understand that declared versions and actually resolved versions can differ when using ranges, dynamic selectors, parents, or BOMs.

## 5. Declaring Coordinates in Maven

In `pom.xml`, a project declares its own coordinates:

```xml
<groupId>com.example.orders</groupId>
<artifactId>order-service</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

A consuming project declares the dependency:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.orders</groupId>
        <artifactId>order-service</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

If the dependency requires a classifier, you can declare:

```xml
<dependency>
    <groupId>com.example.orders</groupId>
    <artifactId>order-service</artifactId>
    <version>1.4.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
</dependency>
```

This example requests a test JAR published with classifier `tests`. The test JAR artifact must be produced and published properly; declaring a classifier on the consumer side alone does not create that file.

### 5.1. Maven Coordinates in Multi-Module Projects

Each Maven module can declare its own `artifactId` and inherit `groupId` or `version` from a parent POM. For example:

```xml
<parent>
    <groupId>com.example.orders</groupId>
    <artifactId>orders-parent</artifactId>
    <version>1.4.0</version>
</parent>

<artifactId>order-service</artifactId>
```

The module's effective coordinates are `com.example.orders:order-service:1.4.0`. When the parent version changes, inheriting modules can update accordingly. For multi-module releases, ensure related modules are published with a consistent set of versions and internal dependencies point to the right versions.

## 6. Artifact Coordinates Are Not a Commit Hash

Coordinates such as:

```text
com.example.orders:order-service:1.4.0
```

tell you the published module and version. They do not inherently contain information about the Git commit that produced the JAR.

For example, a team could build commit `abc1234`, publish `1.4.0`, and then accidentally build commit `def5678` and overwrite the exact same `1.4.0` coordinates in an internal repository that allows overwrites. The coordinates stay identical, yet the JAR contents have changed. In that situation, looking at GAV alone cannot pinpoint the exact source revision.

For reliable traceability, link these pieces of information:

```text
Source repository
       |
       v
Git commit SHA and source tree state
       |
       v
Build invocation / CI workflow / toolchain / dependencies
       |
       v
Artifact coordinates (group:name:version)
       |
       v
Artifact SHA-256 digest
       |
       v
Repository URL and provenance/attestation
```

Each piece answers a specific question:

- Coordinates answer: which module and version?
- Commit SHA answers: which source revision?
- Digest answers: what exact byte content does this specific artifact file have?
- Provenance answers: which builder/workflow produced it, and from which sources and materials?
- Repository URL answers: where was the artifact retrieved from?

## 7. Recording Source Metadata Inside Artifacts

A straightforward way to start traceability is writing the commit SHA and build metadata inside the JAR. Java JARs support a manifest at `META-INF/MANIFEST.MF`.

Commonly used manifest attributes include:

- `Implementation-Title`: module or component name.
- `Implementation-Version`: artifact version.
- `Build-Revision`: commit SHA used for the build.
- `Build-Source-Repository`: source code repository URL.

`Build-Revision` and `Build-Source-Repository` are custom attributes defined by project convention; they are not mandatory fields automatically generated by every tool.

### 7.1. Writing the Manifest with Gradle

CI typically supplies the commit SHA via an environment variable. Example with Gradle Groovy DSL:

```groovy
plugins {
    id 'java'
}

group = 'com.example.orders'
version = '1.4.0'

def buildRevision = providers.environmentVariable('GIT_COMMIT')
    .orElse('unknown')

tasks.named('jar') {
    manifest {
        attributes(
            'Implementation-Title': project.name,
            'Implementation-Version': project.version,
            'Build-Revision': buildRevision.get(),
            'Build-Source-Repository': 'https://git.example.com/orders/order-service'
        )
    }
}
```

When running in CI, pass the full commit hash into the environment before invoking Gradle. Shell example:

```bash
GIT_COMMIT="$(git rev-parse HEAD)" ./gradlew clean jar
```

On Windows PowerShell:

```powershell
$env:GIT_COMMIT = (git rev-parse HEAD).Trim()
.\gradlew.bat clean jar
```

In real pipelines, use the commit SHA variable provided by the CI system for the exact checkout being built, or verify that it matches `git rev-parse HEAD`. Do not rely solely on a branch name, as branches move over time.

### 7.2. Writing the Manifest with Maven

With the Maven Jar Plugin, you can write the revision into the manifest:

```xml
<properties>
    <scm.revision>unknown</scm.revision>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <configuration>
                <archive>
                    <manifestEntries>
                        <Implementation-Title>${project.artifactId}</Implementation-Title>
                        <Implementation-Version>${project.version}</Implementation-Version>
                        <Build-Revision>${scm.revision}</Build-Revision>
                    </manifestEntries>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
```

CI can pass the revision when invoking Maven:

```bash
./mvnw -Dscm.revision="$(git rev-parse HEAD)" clean package
```

The default `unknown` value prevents local builds from failing when no variable is passed, while release artifacts should require a valid revision. You can configure the pipeline to validate this variable before publishing to avoid releasing untraceable artifacts.

### 7.3. Metadata Inside a JAR Does Not Replace Provenance

A manifest is convenient when needing to quickly inspect the version or commit inside a JAR. However, metadata inside the artifact is written by the build process itself; if the builder or build source is untrusted, manifest contents can also be inaccurate.

A manifest does not prove that the JAR was genuinely built from the recorded commit. For stronger assurance, combine:

- CI checking out a specific commit and retaining workflow logs.
- Clean builds in a controlled environment.
- Artifact digests computed after building.
- Provenance/attestations recording source, builder, workflow, and artifact digests.
- Signatures or builder identity verification mechanisms when required by the organization.

## 8. SCM Metadata and Repository Links

Build metadata should point to the source code repository and exact revision. Maven POMs support declaring SCM information:

```xml
<scm>
    <connection>scm:git:https://git.example.com/orders/order-service.git</connection>
    <developerConnection>scm:git:ssh://git.example.com/orders/order-service.git</developerConnection>
    <url>https://git.example.com/orders/order-service</url>
    <tag>v1.4.0</tag>
</scm>
```

The URLs above are illustrative examples. `connection` describes read SCM access, `developerConnection` is typically for write access, `url` is the repository web page, and `tag` records the SCM tag attached to the release per project convention.

SCM metadata in the POM helps users locate the repository, yet tags can still move or be altered if the repository permits. A full commit SHA is a firmer revision identifier. With Git, store both the repository URL and commit SHA; if building from a source tree with uncommitted changes, record the dirty state or reject release publication per policy.

## 9. Checksums: Identifying the Exact Content of an Artifact

Version coordinates tell you which logical artifact was requested. Checksums identify the exact byte contents of a specific file.

For example, after producing `order-service-1.4.0.jar`, you can compute its SHA-256:

```bash
sha256sum order-service-1.4.0.jar
```

On PowerShell:

```powershell
Get-FileHash .\order-service-1.4.0.jar -Algorithm SHA256
```

Suppose the output is:

```text
SHA256: 8f... (64 hex characters)
```

The full digest can be used to compare an artifact downloaded from a repository against the artifact verified by CI. If two files share coordinates `1.4.0` yet have different digests, they do not contain the same bytes.

Checksums do not prove who created the artifact or which source code was used. Anyone with permissions to replace the artifact could also replace the checksum file if both reside in the same unprotected location. Therefore, checksums must be obtained through a trusted channel or bound within a signature/attestation.

## 10. Provenance and Traceability Chains

**Build provenance** is information recording the origin and creation process of an artifact. A useful provenance record can include:

- Source repository and revision (commit SHA).
- Builder, CI system, and executed workflow.
- Significant build parameters or configurations.
- Input materials, such as dependencies or source archives.
- Produced artifact coordinates.
- Output artifact digests.
- Timestamp or identifier of the build run.

Provenance helps answer: from which source was this artifact built, by which system, and is it genuinely the artifact that passed verification? Common attestation formats can represent this data under a standardized schema and sign it for consumer verification.

In software supply chain security workflows, provenance often accompanies an SBOM (Software Bill of Materials). An SBOM lists software components used inside the product; provenance describes the origin and how the artifact was produced. The two documents complement one another without replacing each other.

A traceability chain should work in both directions:

```text
From source to artifact:
  commit SHA
    → CI workflow run
    → build metadata and dependency materials
    → artifact coordinate
    → artifact digest

From artifact back to source:
  deployed JAR / image
    → read coordinate and digest
    → look up provenance for digest
    → verify builder and source revision
    → open the exact commit in repository
```

Without provenance, manifest metadata remains a useful clue, though with lower assurance because it cannot independently verify the artifact's creation history.

## 11. Release Immutability and Publishing Rules

Release coordinates should map stably to the same artifact content. If a repository allows overwriting `1.4.0`, consumers may download two different contents at two different times even though the dependency declaration never changed.

A reliable publishing policy typically includes:

1. Never reuse a release version for different content.
2. Use snapshot or pre-release versions for development requiring frequent updates.
3. Publish releases only after tests and mandatory checks pass.
4. Record the digest of every published artifact.
5. Store commit metadata and provenance bound to the digest.
6. Restrict repository write permissions and enable overwrite protection if supported by the repository.

If a bug is found in `1.4.0`, the standard approach is to fix the code, run checks, and release `1.4.1` or a new version per policy. Swapping contents behind `1.4.0` coordinates makes consumption history and incident investigation unreliable.

## 12. Reproducible Builds and Traceability Are Related Goals

A **reproducible build** aims to produce byte-for-byte identical artifacts when rebuilt from the same source and controlled inputs in an equivalent environment. **Traceability** aims to know which source revision and process produced a specific artifact.

The two goals are related yet distinct:

| Goal | Question | Supporting Information / Mechanisms |
|---|---|---|
| Identification | Which module and version is this? | Group, artifact/module name, version, classifier, extension |
| Source traceability | Which commit was it built from? | Repository URL, commit SHA, source tree state |
| Content identification | Which exact file is this? | SHA-256 digest |
| Provenance | Who/which system built it, and from what inputs? | CI workflow, builder identity, materials, attestation |
| Reproducibility | Can it be rebuilt to yield identical content? | Toolchain, dependency versions, lock state, deterministic configuration and workflow |

A build can be highly traceable yet fail byte-for-byte reproducibility if timestamps, file ordering, or environment details are written non-deterministically into the archive. Conversely, two builds might produce identical bytes yet still leave it unclear which source revision produced the artifact if commit and provenance are not recorded.

To improve reproducibility:

- Use Gradle Wrapper or Maven Wrapper to pin the build tool version.
- Declare plugin and dependency versions explicitly.
- Use dependency locking or BOM/constraints as needed.
- Select the JDK/toolchain explicitly.
- Avoid dynamic dependencies in release builds.
- Keep build scripts and code-generation inputs in version control.
- Avoid embedding current timestamps, absolute paths, or random data into artifacts unnecessarily.
- Use archive settings supporting stable timestamps and entry ordering when byte-for-byte reproducibility is required.

## 13. Verifying Artifacts After Publishing

After publishing, do not stop at checking that the `publish` command succeeded. Verify the actual artifact in the repository.

For a JAR, you can run:

```bash
# List JAR contents
jar tf order-service-1.4.0.jar

# Read manifest
unzip -p order-service-1.4.0.jar META-INF/MANIFEST.MF

# Compute digest
sha256sum order-service-1.4.0.jar
```

Checks to perform:

- Do coordinates and filename match the release version?
- Does the manifest record the right commit SHA and version?
- Does the JAR contain expected bytecode and resources?
- Do the POM or Gradle Module Metadata list accurate dependencies and variants?
- Does the digest of the artifact re-downloaded from the repository match the digest recorded after the build?
- Is there provenance or an attestation linking the digest to the commit and workflow?

If publishing a sources JAR, confirm it was built from the exact same source revision as the primary JAR. Two artifacts sharing the same version does not automatically guarantee they came from the same checkout if a pipeline is misconfigured.

## 14. Example of a Traceable Release Workflow

Suppose a team releases library `order-service` version `1.4.0`.

**Step 1 — Prepare the source revision.** Source code is committed to Git. CI checks out the full commit `abc123...` and verifies the working tree has no unexpected modifications.

**Step 2 — Fix build inputs.** CI uses the Gradle Wrapper committed in the repository, selects Java toolchain 21, and resolves plugins and dependencies according to locked configurations.

**Step 3 — Build and verify.** CI runs `clean build`, generating the JAR and test reports. If any mandatory check fails, the pipeline does not publish the release.

**Step 4 — Identify the artifact.** The publication is configured with coordinates `com.example.orders:order-service:1.4.0`. The repository receives the JAR, POM, and optionally sources/Javadoc JARs.

**Step 5 — Compute digests.** CI computes the SHA-256 of each published file and stores the digests in release metadata.

**Step 6 — Record provenance.** The system generates an attestation linking source repository, commit SHA, workflow run, build materials, and artifact digests.

**Step 7 — Verify.** Consumers or release gates verify coordinates, digests, and signatures/provenance per policy. When investigating runtime issues, developers read the manifest, obtain the digest, and look up provenance to find the exact commit.

Example final mapping:

| Attribute | Illustrative Value |
|---|---|
| Group | `com.example.orders` |
| Artifact | `order-service` |
| Version | `1.4.0` |
| Source repository | `https://git.example.com/orders/order-service` |
| Source revision | `abc123...` |
| Build workflow | `release.yml`, run `8421` |
| Artifact file | `order-service-1.4.0.jar` |
| Artifact digest | SHA-256 recorded in release metadata |

The values above only illustrate how records are captured. In real systems, obtain revision, workflow run, and digest directly from the exact build that produced the artifact.

## 15. Common Pitfalls in Identification and Traceability

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Consumer cannot find artifact | Wrong group, artifact, version, repository, or classifier | Compare coordinates in dependency declarations with repository layout. |
| JAR downloads but dependency metadata is missing | POM was not published or publication lacks metadata | Inspect the publication and POM/`.module` files in the repository. |
| Same version yet JARs have different contents | Repository allows overwrites or a snapshot version was updated | Enforce immutable releases, digests, and repository policies. |
| Unknown which commit built a running JAR | Artifact does not record source revision or lacks provenance | Write commit SHA into manifest and store attestations linking digests. |
| Manifest records the wrong commit | CI took SHA from a branch or variable mismatched with checkout | Use the actual checked-out commit SHA and verify with `git rev-parse HEAD`. |
| Dependency resolution differs across machines | Dynamic versions, snapshots, metadata caches, or differing repositories | Use fixed versions, locking, and controlled repositories. |
| Sources JAR does not match bytecode | Sources and binary were built from different checkouts | Publish them in the same pipeline with shared revision/provenance. |
| Checksum fails to verify origin | Checksum downloaded from same untrusted location or unsigned | Verify digests through a trusted channel and use attestations/signatures. |

## 16. Practice: Tracing a JAR Back to a Commit

In a Gradle Java project that can publish to a test Maven repository, perform the following:

1. Set `group`, project/artifact name, and `version` in the build script.
2. Configure `maven-publish` to publish the Java component to a local repository.
3. Pass the commit SHA into the `GIT_COMMIT` environment variable before running the build.
4. Write `Implementation-Version` and `Build-Revision` into the JAR manifest.
5. Run `./gradlew clean build publish`.
6. Open the repository directory and locate the path by group/artifact/version.
7. Read `META-INF/MANIFEST.MF` inside the JAR to confirm version and revision.
8. Compute the JAR's SHA-256 and store the result alongside build run info.
9. Re-download the artifact from the repository and compare digests.
10. Modify the source, bump the version, republish, and observe the new coordinates and digest.

With Maven, you can do the same by declaring GAV in the POM, configuring `maven-jar-plugin` to write `Build-Revision`, running `clean verify`, and then `deploy` to a test repository.

After practicing, answer these questions for yourself:

- What do GAV coordinates identify, and what do they leave unspecified?
- How does the `sources` classifier differ from an artifact's version?
- Why should release versions never be overwritten?
- How do commit SHA and artifact SHA-256 answer two different questions?
- Is a manifest enough to prove an artifact's origin? Why or why not?
- Does dependency locking guarantee that bytes of external artifacts never change?
- How does provenance connect a source revision to an artifact digest?

## 17. Conclusion

Artifacts are identified by module coordinates and versions. In Maven, baseline coordinates are `groupId:artifactId:version`, extendable with extensions and classifiers. Gradle uses `group:name:version` for modules and can publish Java components as Maven publications with appropriate metadata.

Version coordinates let consumers request the right module, yet they do not automatically reveal which commit produced the JAR or its exact byte contents. For traceability, record the source repository and commit SHA, compute artifact digests, and store build metadata and provenance linking source, builder, and materials to outputs. Combining immutable versions, wrappers, toolchains, and dependency management makes artifacts both easy to consume and verifiable when investigation is needed.
