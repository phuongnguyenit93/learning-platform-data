# Distinguishing Build Success from Readiness to Release to External Users

## 1. A green build does not mean the library is ready to release

Suppose a team develops the JVM library `slugify-core`. Running `mvn clean verify` or `./gradlew clean build` succeeds on a developer's machine. That tells you a set of build tasks finished in the **current environment and configuration**. It does not yet prove that an external user can safely discover, download, compile, run, and upgrade the library.

A build can be green while:

- The POM lacks license, project URL, SCM, or required dependency declarations.
- The JAR runs inside internal modules yet lacks classes, resources, or dependencies when consumed independently.
- The build uses artifacts already in local cache or an internal repository, while external consumers cannot download those dependencies.
- The library compiles on a newer JDK yet its bytecode or APIs are incompatible with the declared minimum JDK.
- A change to a public method causes linkage errors in older applications even though the repository's unit tests still pass.
- Sources/Javadoc JARs, signatures, checksums, or namespace details are not ready for the Maven Central workflow.
- The release lacks upgrade instructions, has an unclear license, or has a version that does not reflect the extent of API changes.

**Build success** is evidence that configured build and test steps passed. **Release readiness** is evidence that the artifact can be identified, verified, distributed, consumed, and maintained by users who have no access to the team's internal environment.

In the DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL module, the goal is preparing a JVM library with clear GAV, verified namespace, valid POM and signatures, while verifying releases across Maven, Gradle, and CI/CD. Therefore, release decisions must evaluate both the build output and the consumer experience.

~~~mermaid
flowchart TD
    A["Source code and release tag"] --> B["Build / compile / test"]
    B --> C{"Build green?"}
    C -->|No| X["Fix build errors"]
    X --> B
    C -->|Yes| D["Check API, JDK, and compatibility"]
    D --> E["Check JAR, POM, sources, Javadoc"]
    E --> F["Check dependencies, license, security"]
    F --> G["Sign, checksums, provenance, and namespace"]
    G --> H["Test independent consumption with Maven and Gradle"]
    H --> I{"All release gates passed?"}
    I -->|No| J["Fix and create new candidate"]
    J --> B
    I -->|Yes| K["Upload and validate on Central Portal"]
    K --> L["Publish and verify public artifact"]
~~~

## 2. Layers of evidence needed before releasing

A good release candidate must pass multiple verification layers. Not every project needs the exact same level of control, yet each team should document which criteria apply and who is accountable.

| Verification layer | Question to answer | Typical evidence |
| --- | --- | --- |
| Build and tests | Does the source code compile and behave properly in tested scenarios? | CI logs, test reports, coverage per policy |
| API and compatibility | Do existing consumers continue compiling/running as committed? | API diff, binary compatibility check, migration tests |
| Runtime and JDK | Does the artifact run on declared Java versions? | Test matrix, bytecode target, integration tests |
| Package | Do the JAR and auxiliary files have accurate contents, names, and formats? | Artifact list, manifest, sources/Javadoc JARs |
| Metadata | Are GAV, POM, license, SCM, and dependencies accurate? | Effective POM, packaged POM, dependency report |
| Supply chain | Can artifact origin be traced and integrity verified? | Signatures, checksums, SBOM/provenance if applicable |
| Consumer experience | Can external projects resolve and use the artifact? | Sample Maven/Gradle consumer, test from empty cache |
| Publication | Are namespace and bundle accepted by Portal, publishing the right GAV? | Portal deployment status, public POM/JAR URLs |
| Release operations | Do users know changes, upgrade steps, and where to report bugs? | Release notes, README, API docs, support channel |

Build pipelines typically automate only the first few layers well. Release pipelines must extend into the later steps so “BUILD SUCCESS” does not turn into a promise exceeding actual evidence.

## 3. Locking release identity before packaging

### 3.1. A release must trace back to source code

Before building a release, establish:

- The official source repository and branch.
- The exact commit used to create the release.
- An immutable or protected tag, e.g., `v1.2.0`.
- The GAV version to be published.
- JDK, Gradle/Maven Wrapper, and build configuration used in CI.
- Who or which pipeline is authorized to approve and publish.

Illustrative GAV example:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

The same release GAV must always point to the exact same contents. Never rebuild and swap bytes under an already-published version. If a bug is found after release, create a new version such as `1.2.1` per project policy and document which release it supersedes.

### 3.2. Version must reflect compatibility commitments

For libraries with a public API, Semantic Versioning is a helpful convention:

- **MAJOR:** incompatible changes to the published API/usage.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes.

For example, if `1.2.0` is widely used, adding a new method can usually be `1.3.0`; fixing a bug without changing the API can be `1.2.1`. Removing a public method or changing parameter types may require a new major version.

SemVer is only useful when the team clearly defines API scope and honors commitments. For JVM libraries, consider binary compatibility, source compatibility, and runtime behavior; a change can compile cleanly yet still break older applications at runtime.

### 3.3. Releases and snapshots serve different purposes

| Version type | Purpose | Usage |
| --- | --- | --- |
| `1.2.0` | Stable release, fixed contents | Consumers can pin and reproduce builds |
| `1.3.0-SNAPSHOT` | Unfinalized development build | Used in test environments/separate snapshot repositories |
| `1.3.0-rc1` | Release candidate if the project uses this convention | Tested prior to publishing the official release |

Do not include `SNAPSHOT` dependencies in a public release as if they were immutable versions. If a published library's POM points to a snapshot or internal repository, users outside the organization may fail to resolve dependencies.

## 4. Checking APIs and compatibility

### 4.1. Unit tests do not cover every API commitment

Suppose a library previously released:

~~~java
package com.example.slug;

public final class Slugify {
    public String convert(String input) {
        // ...
        return input;
    }
}
~~~

In a later version, the author changes the signature:

~~~java
public String convert(CharSequence input) {
    // ...
    return input.toString();
}
~~~

Consumer source code may still compile when calling `convert("hello")`, yet compiled bytecode looks for a method whose descriptor accepts `String`. If the old method was removed, older applications may hit `NoSuchMethodError` at runtime. Unit tests inside the new repository may miss this because all tests were recompiled against the new API.

For public libraries, check:

- **Binary compatibility:** can bytecode compiled against the old version still link with the new version?
- **Source compatibility:** does old consumer source code still compile when upgrading the dependency?
- **Behavioral compatibility:** did results, exceptions, side effects, ordering, or contracts change?
- **Serialization compatibility:** can previously saved data still be read after upgrading?
- **Module/package compatibility:** did packages, service providers, module descriptors, or reflective access change?
- **Thread-safety/performance contracts:** if documented, were any of these commitments broken?

Tools such as Revapi or japicmp can compare API/binary surfaces between two JARs. Tools only provide signals; the team must still evaluate impact against publicly committed APIs.

### 4.2. Using deprecation as a transition path

When replacing an old API, mark it deprecated, add the new API, and provide a migration guide before removing it in a major release:

~~~java
public final class Slugify {
    public String toSlug(CharSequence input) {
        // implementation
        return input.toString();
    }

    /**
     * @deprecated Use {@link #toSlug(CharSequence)}.
     */
    @Deprecated(since = "1.3.0", forRemoval = true)
    public String convert(String input) {
        return toSlug(input);
    }
}
~~~

This example illustrates a transition workflow. Before setting `forRemoval = true` or deleting a method, verify version support policy and migration guides. Javadoc must explain the replacement; release notes must state the planned removal milestone.

### 4.3. Checking JDK and bytecode target

A library compiling successfully on a new JDK does not mean it runs on an older JDK. For example, a project configures JDK 21 to compile while declaring support for Java 17. If JDK 21 bytecode or APIs slip into the artifact, Java 17 consumers may encounter class loading or missing method errors.

With Gradle, configure toolchain and release target explicitly:

~~~kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

The example uses JDK 21 as the toolchain while emitting Java 17 bytecode/APIs. Only do this when code genuinely complies with Java 17 APIs; run tests on JDK 17 to verify. Configuring `options.release` helps the compiler enforce target platform APIs, though it does not replace runtime testing on the lowest JDK.

With Maven, configure the compiler plugin via `maven.compiler.release` or the equivalent property for the plugin version in use:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Document both the **JDK used to build** and the **minimum Java supported by the artifact** in release documentation. These two values can differ.

## 5. Testing the artifact as an independent consumer

### 5.1. Why is a sample consumer needed?

Unit tests normally use the classpath and configuration inside the library repository. External consumers see only what the artifact published: JAR, POM, Gradle Module Metadata (if present), transitive dependencies, and public docs.

An essential test is creating a small project in a separate directory with no dependency on the library's source sets, then declaring the exact GAV as a user would.

Maven consumer example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.consumer</groupId>
  <artifactId>smoke-test</artifactId>
  <version>1.0.0</version>

  <dependencies>
    <dependency>
      <groupId>com.example.libs</groupId>
      <artifactId>slugify-core</artifactId>
      <version>1.2.0</version>
    </dependency>
  </dependencies>
</project>
~~~

Gradle consumer example:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

The GAV `com.example.libs:slugify-core:1.2.0` here is a hypothetical example. Before publishing, the consumer smoke test can pull the artifact from a local staging repository or controlled temporary repository. After publishing, re-run against the real GAV on Maven Central to verify the public distribution path.

### 5.2. Testing from an empty cache

If the development machine already holds the JAR in `~/.m2/repository` or `~/.gradle/caches`, a build can pass even when remote repositories fail to serve the artifact. Therefore, release smoke tests should use a clean environment or isolated cache.

Maven example:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-consumer-repo clean verify
~~~

Gradle example:

~~~bash
./gradlew --gradle-user-home .gradle-consumer-home clean build
~~~

Both commands must run inside the **consumer project** with the dependency declared. An isolated cache reveals accidental reliance on previously downloaded artifacts. If an internal mirror/proxy is used, record the source repository clearly so results are not mistaken for direct downloads from Central.

### 5.3. Verifying both compile and runtime

Smoke tests should not check only whether the dependency downloads. The consumer must invoke an actual public API, for example:

~~~java
import com.example.slug.Slugify;

public class SmokeTest {
    public static void main(String[] args) {
        String value = new Slugify().toSlug("Hello Maven Central");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Unexpected library result");
        }
    }
}
~~~

Compile, test, and run the program inside the consumer project. This catches:

- Public classes or resources missing from the JAR.
- Transitive dependencies absent from POM/metadata.
- Dependencies declared with the wrong scope (compile/runtime/test).
- Public APIs not behaving as documented.
- JARs that only run when internal files or configs from the origin repository exist.

For plugin libraries, annotation processors, JDBC drivers, SPIs, or Java modules, add smoke tests exercising their respective loading mechanisms; a single simple method call is not enough.

## 6. Inspecting packages and the release artifact set

### 6.1. Main JAR must contain the right contents

Inspect the JAR built from the release commit/tag:

~~~bash
jar tf target/slugify-core-1.2.0.jar
~~~

With Gradle, paths usually sit in `build/libs/`. With Maven, usually in `target/`. Actual paths depend on project configuration.

Check:

- Expected public packages/classes are in the JAR.
- Required resources, service descriptors, and config files are packaged.
- No secrets, local files, logs, caches, or unwanted debug classes are included.
- Manifest carries appropriate entries if needed by the project.
- No duplicate classes or misnamed auxiliary artifacts.
- Version, JAR filename, and GAV are consistent.

### 6.2. Publish file set

A Java library with `jar` packaging usually needs to prepare:

| File | Purpose |
| --- | --- |
| `slugify-core-1.2.0.jar` | Main bytecode artifact |
| `slugify-core-1.2.0.pom` | GAV, project metadata, and dependencies |
| `slugify-core-1.2.0-sources.jar` | Source code for IDEs and user lookup |
| `slugify-core-1.2.0-javadoc.jar` | API Javadoc |
| `*.asc` | GPG/PGP signatures of artifacts per publish requirements |
| Checksums | Allow verifying downloaded content matches published digests |

Exact requirements depend on packaging type and Central Portal rules at release time. For instance, a `pom`-packaged BOM differs from a library JAR. Do not assume every artifact type requires the exact same file set; verify against Sonatype's current requirements.

Sources/Javadoc are not merely “box-checking”. They help consumers inspect implementations, debug in IDEs, and understand APIs. If the Javadoc task fails due to doclint errors, decide whether to fix the docs or configure documented exceptions; never silently ship empty Javadoc.

## 7. POM must accurately describe how consumers use the library

### 7.1. POM is a metadata contract

The POM enables Maven and tools reading Maven metadata to identify artifacts, dependencies, and project info. Shortened example:

~~~xml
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
  <description>Java library for URL-friendly slugs.</description>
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
    <tag>v1.2.0</tag>
  </scm>
</project>
~~~

Example addresses and identities must be replaced with real information. Valid XML in a POM does not guarantee publish eligibility; verify mandatory metadata, licenses, SCM, namespace, and artifact set per Central requirements.

### 7.2. Dependency scopes must be accurate

A common mistake is declaring test dependencies as production dependencies or omitting runtime dependencies.

| Intent | Common Maven scope | General effect |
| --- | --- | --- |
| API/implementation needed by consumers | `compile` (default) | Included in compile and runtime graphs |
| Needed only at runtime, not consumer compile | `runtime` | Included in runtime graph |
| Needed only to compile the library; consumer provides it | `provided` | Not transitively propagated like regular runtime dependencies |
| Used only in tests | `test` | Not propagated to consumers |
| Optional dependency | `optional` | Not transitively pulled in by default like regular dependencies |

With Gradle `java-library`, choosing `api` versus `implementation` also expresses whether a dependency belongs to the library's public API or is purely an implementation detail. When publishing, Gradle translates dependency info into corresponding metadata. Test consumers with both Maven and Gradle if the library claims support for both.

### 7.3. Do not expose internal repositories

Inspect the packaged POM to ensure it does not contain:

- Repository URLs reachable only inside a VPN.
- Snapshot dependency coordinates not publicly published.
- File paths, usernames, tokens, or secrets.
- Unintended version ranges or dynamic versions.
- Dependencies resolved from a private repository with no matching public source.

If the organization uses Nexus/Artifactory, an internal repository may serve as an upstream proxy during builds. That does not mean public consumers know that internal URL. Public artifacts must reference dependencies external users can resolve per published repositories and policies.

## 8. Licenses, documentation, and external usability

### 8.1. Licenses must be clear

External users need to know under what terms they may use, modify, and distribute the library. Before releasing:

- Determine the licenses applying to source code, documentation, examples, and bundled assets.
- Include required license and notice files in the source repository/package per project policy.
- Declare licenses accurately in the POM and project page.
- Verify transitive dependencies and their license obligations under legal/organizational processes.
- Never state one license in the POM while distributing a conflicting LICENSE file.

A `<license>` element in the POM is discovery metadata, not a substitute for the license text or compliance review.

### 8.2. Minimum documentation for consumers

The README or project page should answer:

1. What problem does the library solve, and what is its support scope?
2. What is the minimum JDK requirement, and which build tools are verified?
3. What are the GAV and Maven/Gradle dependency snippets?
4. Is there a short runnable API example?
5. Are there limitations, configurations, or runtime dependencies?
6. What are the versioning, compatibility, and deprecation policies?
7. Where are the changelog, migration guide, license, and bug reporting channel?

Example snippet:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

This example is only valid once the artifact is actually published at the corresponding GAV. Before that, use the candidate GAV against a staging/local repository and clearly note its pre-release status.

### 8.3. Release notes must describe user-visible changes

Release notes should cover:

- Key features or bug fixes.
- Breaking changes and deprecated/removed APIs.
- Minimum JDK version and dependency changes.
- Actionable migration instructions.
- Known issues or remaining limitations.
- Commit/tag or links to release documentation.

Do not merely list internal ticket IDs. External users need to understand code impact and upgrade paths without accessing a private company issue tracker.

## 9. Security and artifact provenance

### 9.1. What do signatures and checksums solve?

GPG/PGP signatures allow recipients to verify whether a file matches the signature created by the corresponding private key. Trust value depends on whether recipients **trust the right public key** and reliably associate that key with the publisher.

Checksums detect altered bytes relative to a reference digest. If both checksum and file come from the same compromised source, a checksum alone cannot prove provenance.

These two mechanisms support integrity and signing-origin verification, yet they do not prove source code is bug-free or completely secure.

### 9.2. Managing release secrets

- Private keys and passphrases are accessible only in controlled signing environments.
- Central Portal user tokens are stored in CI secret stores, never committed to Git.
- Grant publish permissions under least privilege; restrict who can create tags and trigger releases.
- Never print secrets or key contents to logs.
- Maintain procedures to revoke/rotate tokens and handle compromised signing keys.
- Separate pull-request CI permissions from production release permissions.

### 9.3. SBOM and provenance

For projects with supply-chain requirements, consider attaching or archiving with the release:

- **SBOM**: list of components and dependencies contained in the product.
- **Build provenance/attestation**: commit, builder, workflow, and artifact creation conditions.
- **Test reports**: test results tied to the commit/tag.
- **Verification metadata**: checksums/signatures trusted under policy.

These records help operations teams trace impact when CVEs or incidents occur. Not every project needs to publish the same level of detail; follow organizational policy and avoid leaking confidential information in public SBOM/provenance artifacts.

## 10. Checking namespace and Maven Central publishing conditions

Before uploading:

1. The `groupId` namespace is registered/verified in Sonatype Central Portal.
2. The publishing account or token has appropriate permissions for the namespace.
3. POM has the right GAV and complete project metadata.
4. Bundle contains JAR, POM, sources/Javadoc (if required), signatures, and checksums per current rules.
5. Release version has not already been used for different contents.
6. CI builds from a reviewed tag/commit, not an arbitrary working directory.
7. POM and dependencies do not expose internal repositories or snapshots.
8. Someone is responsible for monitoring validation and publish states.

Central Portal can reject a bundle for missing metadata, wrong namespace, missing files, or invalid signatures. Read the exact validation error and fix the root cause in configuration/build; never manually edit already-signed contents afterward, as that invalidates signatures.

### 10.1. Upload, validate, and publish are distinct steps

A successful deploy command or upload action only proves the Portal received the request at that stage. You must check deployment status in the Portal, wait for validation to complete, and perform publishing per the project's automatic/manual policy.

API states may include `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, or `FAILED`. States and UI workflows can evolve with the service; treat the Portal's current status as authoritative.

After publishing:

- Access the POM/JAR at the published repository URL and GAV.
- Test resolving from a consumer project with an empty cache.
- Check Central Search after index updates; do not confuse index lag with upload status.
- Record release URL, deployment ID, tag, commit, and smoke test results.

Public release artifacts on Maven Central are immutable. If contents are wrong, release a new version and guide users to switch to the fixed release.

## 11. Building a gated release pipeline

An example pipeline:

~~~mermaid
flowchart TD
    A["Protected tag / release commit"] --> B["Clean build in CI"]
    B --> C["Unit + integration tests"]
    C --> D["API compatibility + JDK matrix"]
    D --> E["Package JAR, POM, sources, Javadoc"]
    E --> F["Inspect metadata, license, dependencies"]
    F --> G["Sign + checksums + provenance if applicable"]
    G --> H["Consumer smoke test from staging"]
    H --> I{"Release review"}
    I -->|Reject| J["Fix and create new candidate"]
    J --> B
    I -->|Approve| K["Upload Central Portal"]
    K --> L["Validate / publish"]
    L --> M["Remote consumer test and save release evidence"]
~~~

Steps should enforce stop conditions:

| Gate | PASS condition | If FAIL |
| --- | --- | --- |
| Source gate | Tag points to the right commit, working tree/build inputs deterministic | Halt release, lock down source |
| Test gate | Unit/integration tests pass and JDK matrix matches commitment | Fix code or adjust support policy |
| API gate | No unintended/unversioned breaking changes | Change version or provide migration path |
| Package gate | JAR/POM/sources/Javadoc valid, no leaked extra files | Fix plugins/package tasks and rebuild |
| Metadata gate | GAV, POM, dependencies, license, SCM accurate | Fix metadata before signing |
| Security gate | Signatures/checksums and supply-chain checks meet policy | Investigate keys, bytes, dependencies |
| Consumer gate | Maven and Gradle resolve, compile, test, run from clean cache | Fix POM/Gradle metadata/package |
| Publish gate | Valid namespace, Portal validation and publish succeed | Read Portal errors, fix candidate |
| Remote gate | POM/JAR downloadable and release notes public | Hold release announcement, investigate distribution |

Do not grant publishing tokens to jobs running on every pull request. Only protected, approved tag/release workflows should hold signing and publishing permissions.

## 12. Release-ready decision checklist

Before releasing, reviewers can use the checklist below. A box should only be checked when corresponding verification evidence exists.

### Source code and compatibility

- [ ] Release tag and commit are identified, reviewed, and protected.
- [ ] Version accurately reflects API change level.
- [ ] API/binary compatibility checked against project commitments.
- [ ] Minimum JDK and bytecode target are clearly documented.
- [ ] Tests run across key JDKs/build tools.

### Artifacts and metadata

- [ ] JAR contains exact classes/resources, free of secrets or internal files.
- [ ] GAV, filenames, and versions match.
- [ ] POM has accurate description, URL, license, developers, SCM, and dependencies.
- [ ] Dependency scopes/optional/exclusions are accurate.
- [ ] No snapshot dependencies or internal-only repositories.
- [ ] Sources/Javadoc JARs have useful contents and build cleanly.
- [ ] Gradle Module Metadata (if published) accurately reflects variants/capabilities/dependencies.

### Security and publishing

- [ ] Namespace/groupId is verified and token has publish permissions.
- [ ] Signatures created with securely managed keys.
- [ ] Checksum and verification policies applied.
- [ ] SBOM/provenance generated if required by policy.
- [ ] Portal validation passed and deployment published.
- [ ] Public artifact verified via official repository URLs.

### Consumer experience

- [ ] Independent Maven consumer resolves GAV and builds successfully.
- [ ] Independent Gradle consumer resolves GAV and builds successfully.
- [ ] Smoke test invokes public APIs at compile and runtime.
- [ ] Tests executed from clean cache or isolated environment.
- [ ] README, API docs, release notes, migration guide, and license are accessible.

If an item does not apply, document the reason and who approved the exception. “The build succeeded” is not a valid reason to skip a release gate directly affecting consumers.

## 13. Diagnosing: green build yet unusable by consumers

| External symptom | Common cause | Evidence to inspect |
| --- | --- | --- |
| Maven/Gradle reports GAV not found | Not published, wrong GAV, Portal not yet published, or index/repository not yet updated | Portal status and POM/JAR URLs |
| Consumer compile fails with missing class | JAR missing classes or wrong artifact/classifier | `jar tf`, remote JAR, compile smoke test |
| Runtime `NoClassDefFoundError` | Missing/wrong-scope runtime dependency or missing transitive dependency | POM, Gradle metadata, runtimeClasspath |
| Runtime `NoSuchMethodError` | Binary incompatibility or different dependency version resolved | API diff, dependencyInsight, compatibility tests |
| Java version error loading class | Bytecode target higher than consumer JDK | `javap -verbose`, compiler release, JDK matrix |
| IDE does not display sources/Javadoc | Missing sources/Javadoc JARs or published with wrong names | Repository directory and classifiers |
| Users cannot read POM dependencies | Bad metadata or dependency resides in internal repository | Remote POM, effective POM, repository configuration |
| Portal rejects release | Missing/invalid namespace, POM, signatures, or bundle | Validation report, file list, and key details |
| Works on author's machine, fails on clean machine | Cache masked errors, local artifacts, or internal mirror | Test with empty cache and allowed repositories |
| New version breaks existing apps | API/behavior compatibility not tested | API diff, migration tests, release notes |

An effective diagnostic approach traces the exact consumer path: **GAV → repository → POM/metadata → dependency graph → classpath → runtime behavior**. Not every post-release error is Maven Central's fault; many originate from packages or metadata generated prior to upload.

## 14. Self-assessment questions

1. What does a successful `mvn clean verify` prove, and what remains unproven?
2. Why do unit tests inside the repository fail to catch every binary compatibility issue of a published library?
3. If a library compiles with JDK 21 while declaring Java 17 support, what must be configured and tested?
4. What consequences can a valid-XML POM containing a dependency from an internal repository cause for consumers?
5. Why is a sample consumer running from a clean cache needed in both Maven and Gradle?
6. What do signatures and checksums prove, and what do they not prove?
7. Why does a successful upload not mean the artifact is publicly published?
8. If a bug is discovered after a GAV has been released to Maven Central, how should versioning and user guidance be handled?

## References

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, checksums, and signatures.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): registering and verifying a namespace.
- Sonatype — [Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring publishing via Central Portal.
- Sonatype — [Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): integrating Gradle and Central Portal.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): immutability principle for published artifacts.
- Apache Maven — [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases and meaning of verify/deploy.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): metadata structure and dependencies in POMs.
- Gradle — [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting JDKs for builds.
- Gradle — [Publishing Libraries](https://docs.gradle.org/current/userguide/publishing_setup.html): preparing and publishing libraries.
- Gradle — [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency checksums/signatures.
- Semantic Versioning — [2.0.0](https://semver.org/spec/v2.0.0.html): MAJOR/MINOR/PATCH conventions.
- Revapi — [Project Documentation](https://revapi.org/): API change and compatibility analysis.
