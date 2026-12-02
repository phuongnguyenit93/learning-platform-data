# Journey from Finding a Library to Publishing and Verifying a Version

Maven Central is a core public repository of the JVM ecosystem. A team can **consume** libraries published by others using Maven or Gradle, while also **producing and publishing** its own libraries. Both directions meet at one point: users can reliably reuse a version only when that version's identity, contents, metadata, and provenance are verified.

This lesson walks through the full lifecycle: find a library → choose the right version → integrate into an application → identify a new library → verify publishing permissions → prepare POM, artifacts, and signatures → upload to Central Publisher Portal → confirm the version was actually distributed. Examples use Java, Maven, and Gradle; the same principles apply to other JVM libraries.

> **Service context:** As of June 30, 2025, OSSRH ceased operations. Current publishing workflows use **Central Publisher Portal** at https://central.sonatype.com together with suitable plugins, APIs, or integration tools. Legacy guides instructing signing into Nexus 2/OSSRH or closing staging repositories on OSSRH are no longer the default workflow.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain **GAV** coordinates and a version's path inside a Maven repository.
2. Find and evaluate a dependency before adding it to a project.
3. Distinguish build success, upload success, validation success, and public release success.
4. Prepare a library with valid POM, license, sources JAR, Javadoc JAR, signatures, and checksums.
5. Describe the roles of namespaces, Portal user tokens, Maven/Gradle, and CI/CD pipelines.
6. Verify a version via the Portal, HTTP, a fresh consuming project, and signature verification.

## 2. Overall Diagram of a Release

```mermaid
flowchart LR
    A["Find library"] --> B["Inspect GAV, POM, and provenance"]
    B --> C["Test integration, check compatibility"]
    C --> D["Design library and pick release GAV"]
    D --> E["Verify namespace"]
    E --> F["Build, test, generate sources/javadoc/POM"]
    F --> G["Sign artifacts, generate checksums"]
    G --> H["Upload to Central Portal"]
    H --> I{"Validation passed?"}
    I -- "No" --> F
    I -- "Yes" --> J["Publish version"]
    J --> K["Fetch back from Maven Central and verify"]
```

The workflow involves two roles:

| Role | Tasks | Evidence Needed |
| --- | --- | --- |
| Library consumer (*consumer*) | Find and evaluate dependencies, declare versions, run tests | Build locks version and runs properly with library |
| Library publisher (*publisher*) | Prove rights to `groupId`, package, sign, and publish | Portal shows `PUBLISHED`, files exist in public repository, independent consumer can download |
| CI/CD | Automate testing, release checks, and distribution | Build/test/sign/upload logs with deployment ID and commit/tag |

**Critical handoff point:** A build or upload command reporting success does not prove others can download the version from Maven Central. Verification at the final step is required.

## 3. Reading GAV Identifiers and Repository Structure Correctly

Each version of a library is typically identified by:

```text
groupId:artifactId:version
org.apache.commons:commons-lang3:3.12.0
```

| Field | Meaning | Example |
| --- | --- | --- |
| `groupId` | Namespace of publishing organization/team; usually based on reversed domain name | `org.apache.commons` |
| `artifactId` | Component name inside the namespace | `commons-lang3` |
| `version` | Exact version | `3.12.0` |
| `packaging` | Packaging format, usually `jar` by default; may be `pom` or another type | `jar` |
| `classifier` | Supplemental variant attached to the same GAV | `sources`, `javadoc` |

The `groupId:artifactId` pair identifies a library line; adding `version` identifies a specific release. Do not treat `artifactId` alone as unique: two organizations can use the same artifact name.

For a hypothetical GAV `io.github.examplepublisher:tiny-math:1.0.0`, the main JAR is stored following Maven Repository Layout at:

```text
https://repo.maven.apache.org/maven2/
  io/github/examplepublisher/tiny-math/1.0.0/
    tiny-math-1.0.0.pom
    tiny-math-1.0.0.jar
    tiny-math-1.0.0-sources.jar
    tiny-math-1.0.0-javadoc.jar
```

`.asc` files are signatures, while `.md5`/`.sha1` and optionally `.sha256`/`.sha512` files are checksums of the corresponding files. The POM also describes dependencies, license, developers, and SCM. Build tools rely on the POM to resolve *transitive dependencies*, rather than downloading only the main JAR.

**Releases differ from SNAPSHOTs:** `1.0.0` is a defined release version and in principle immutable. `1.0.1-SNAPSHOT` is a development label with a separate distribution mechanism; do not use snapshots as examples of public releases. Once a release is published to Central, its bytes cannot be replaced under the same GAV; fix bugs with a new version.

## 4. Stage A — Finding and Evaluating a Library for Use

Suppose Java string utilities are needed. A real library used for illustration is `org.apache.commons:commons-lang3:3.12.0`.

### Step A1. Find Coordinates from a Trusted Source

Open [Central Portal](https://central.sonatype.com/) and search by library name or `groupId:artifactId`. Read the artifact page to obtain coordinates, version list, POM, and link to source code. Cross-check against the project's official repository; avoid taking coordinates solely from unattributed blog posts or unmaintained forks.

When multiple results have similar names, cross-check `groupId`, owner, SCM, license, and functional description. Do not assume a library is "official" merely because its name matches a project name.

### Step A2. Evaluate Before Adding to an Application

| Question | How to Check |
| --- | --- |
| Right functionality? | API/reference docs, usage examples, module scope |
| Fits environment? | Java/Kotlin version, architecture, framework, OS if native code exists |
| Legally distributable? | License and accompanying obligations |
| Clear provenance? | Project page, SCM, authors/publishers, changelog |
| Dependency risks? | Dependency tree, transitive dependencies, CVEs, dependency conflicts |
| Maintained and stable? | Release notes, update history, breaking changes |

The highest version is not automatically the best fit. In real projects, pick a compatibility-tested version, pin it, and upgrade via a tested process.

### Step A3. Declare the Dependency

In Maven `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
  </dependency>
</dependencies>
```

In Gradle Kotlin DSL `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
```

Inspect resolution:

```bash
mvn dependency:tree
./gradlew dependencies --configuration runtimeClasspath
```

In the example, run the command matching the build tool in use. Observe whether the final version in the dependency graph is right, or whether it was overridden by a BOM, dependency constraint, or version conflict. You can write a test calling a real API to confirm the application runs.

**Stage A output:** record GAV, source code URL, license, minimum Java version, reason for choosing the version, and integration test results.

## 5. Stage B — Designing the Library to Publish

To illustrate the publishing side, use the **Tiny Math** project and hypothetical GAV:

```text
io.github.examplepublisher:tiny-math:1.0.0
```

All URLs containing `examplepublisher` are placeholders for the lesson. When practicing, replace them with accounts, repositories, and namespaces owned/authorized by the learner.

### Step B1. Decide Identity and Versioning Policy

Pick a `groupId` under a verified namespace, a stable `artifactId`, and a previously unpublished version. Clearly decide the Java target, public APIs, license, backward compatibility level, and how patch releases are issued.

Use Semantic Versioning as a communication convention where suitable, without mistaking it for a mandatory technical rule of the repository. Create a Git tag matching the exact commit that produces the release; write release notes/changelog explaining changes.

### Step B2. Create an Account and Verify the Namespace

1. Register/sign in at [Central Publisher Portal](https://central.sonatype.com/).
2. Declare a namespace matching the intended `groupId`. For example, the owner of `example.com` can request `com.example`; users of a supported source platform can use a personal namespace like `io.github.<username>`.
3. Complete ownership verification per Portal instructions: DNS TXT record containing the verification key or verification flow via the source-hosting service.
4. Check that the namespace shows verified status and the account actually holds publish permissions. Owning a Git repository does not automatically grant rights to any `groupId`.

Then create a **Portal user token** on the [token management page](https://central.sonatype.com/usertoken). The token authenticates uploads; it is a credential pair generated by the Portal and must be stored in the machine or CI's secret store, never committed to the repository. The token does not replace a signing key.

### Step B3. Inventory Mandatory Files

A typical JAR library needs these files:

| Component | Role |
| --- | --- |
| `tiny-math-1.0.0.jar` | Bytecode/resources for consumers to run |
| `tiny-math-1.0.0.pom` | GAV, metadata, dependency graph |
| `tiny-math-1.0.0-sources.jar` | Source code for IDEs, reading, and debugging |
| `tiny-math-1.0.0-javadoc.jar` | API documentation |
| `*.asc` corresponding to each file above | OpenPGP signatures for checking authenticity/integrity when trusting the right key |
| corresponding `*.md5`, `*.sha1` | Checksums per Central's distribution requirements |
| `*.sha256`, `*.sha512` if present | Stronger checksums for integrity verification |

For pure `pom`-packaged artifacts, rules for attaching sources/Javadoc differ from regular JARs; check Central's requirements for the actual packaging type. Do not arbitrarily include test files, secrets, logs, or internal docs inside artifacts.

**Distinguish three forms of evidence:** checksums indicate whether bytes match published values; signatures prove contents were signed with a given key; trustworthy ownership/provenance additionally requires verifying the identity and trust chain of the key, SCM, and CI workflow. An attacker can replace a checksum alongside a file, so checksums cannot replace signatures.

## 6. Stage C — Preparing the POM and Building with Maven

The following example assumes a Java 17 library where the project already has source code and unit tests. Replace sample metadata with real details; the license in the POM must match the actual license of the source code.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>io.github.examplepublisher</groupId>
  <artifactId>tiny-math</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <name>Tiny Math</name>
  <description>A small illustrative Java math library</description>
  <url>https://github.com/examplepublisher/tiny-math</url>

  <licenses>
    <license>
      <name>The Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>examplepublisher</id>
      <name>Example Publisher</name>
      <url>https://github.com/examplepublisher</url>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://github.com/examplepublisher/tiny-math.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/examplepublisher/tiny-math.git</developerConnection>
    <url>https://github.com/examplepublisher/tiny-math</url>
  </scm>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-source-plugin</artifactId>
        <version>3.3.1</version>
        <executions>
          <execution>
            <id>attach-sources</id>
            <goals><goal>jar-no-fork</goal></goals>
          </execution>
        </executions>
      </plugin>

      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-javadoc-plugin</artifactId>
        <version>3.11.3</version>
        <executions>
          <execution>
            <id>attach-javadocs</id>
            <goals><goal>jar</goal></goals>
          </execution>
        </executions>
      </plugin>

      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-gpg-plugin</artifactId>
        <version>3.2.7</version>
        <configuration>
          <gpgArguments>
            <arg>--pinentry-mode</arg>
            <arg>loopback</arg>
          </gpgArguments>
        </configuration>
        <executions>
          <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals><goal>sign</goal></goals>
          </execution>
        </executions>
      </plugin>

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
</project>
```

In this configuration:

- `maven-source-plugin` and `maven-javadoc-plugin` build supplemental artifacts so IDEs and readers can view source/APIs.
- `maven-gpg-plugin` signs attached files when the lifecycle reaches `verify`; requires configuring the private key, key passphrase, and GPG in the runtime environment.
- `central-publishing-maven-plugin` packages a bundle and submits it to Publisher Portal when running `deploy`; the plugin generates checksums per its config yet does not supply missing metadata, sources/Javadoc, or signatures itself.
- `autoPublish=false` lets the practitioner inspect validation results before deciding to release. Once the pipeline is trusted, `true` can be configured per release policy.

On a developer machine, user token details live in `~/.m2/settings.xml` (not in `pom.xml`):

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>REPLACE_WITH_PORTAL_TOKEN_USERNAME</username>
      <password>REPLACE_WITH_PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

`id` must match the plugin's `publishingServerId`. In practice, load secrets via environment variables/secret managers and restrict file permissions on `settings.xml`. This example intentionally contains placeholders, not usable credentials.

Illustrative commands:

```bash
# Test on developer machine before signing key is configured:
mvn -B clean verify -Dgpg.skip=true

# Release: requires a valid signing key and Portal token:
mvn -B clean deploy
```

Only execute `deploy` after namespace, version, POM, source code, tests, and release policies are ready. With `autoPublish=false`, `mvn deploy` may complete upload/validation yet still requires clicking **Publish** in the Portal.

## 7. Stage D — If the Project Uses Gradle

Gradle can generate POMs, source/Javadoc JARs, and signatures via the `maven-publish`, `java`/`java-library`, and `signing` plugins. Minimal example in Kotlin DSL:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "io.github.examplepublisher"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Tiny Math")
                description.set("A small illustrative Java math library")
                url.set("https://github.com/examplepublisher/tiny-math")
                licenses {
                    license {
                        name.set("The Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
                developers {
                    developer {
                        id.set("examplepublisher")
                        name.set("Example Publisher")
                    }
                }
                scm {
                    url.set("https://github.com/examplepublisher/tiny-math")
                    connection.set("scm:git:https://github.com/examplepublisher/tiny-math.git")
                }
            }
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Common commands:

```bash
./gradlew test build
./gradlew publishToMavenLocal
```

Before running `publishToMavenLocal` with signing configured as above, a valid signing key must be present or local test steps adjusted separately. That command writes only to the **local** Maven repository.

To publish **to Central Publisher Portal**, add a Portal-compatible distribution step: e.g., integrating [JReleaser](https://jreleaser.org/) or a community plugin listed by Sonatype, or packaging a Maven repository layout bundle and uploading via the [Publisher API](https://central.sonatype.org/publish/publish-portal-api/). **Gradle's `maven-publish`, standing alone, does not automatically execute Central Portal's upload/validation/publish workflow.** Sonatype does not yet provide an official Gradle plugin for the Portal, so check documentation and exact versions of supplemental tools.

Whether using Maven or Gradle, the end conditions are identical: valid metadata, properly packaged artifacts, verifiable signatures, and confirmation of the version in the public repository.

## 8. Stage E — Signing, Packaging, and Self-Checking Before Upload

### Step E1. Managing Signing Keys

OpenPGP uses a key pair: **private key** to sign, **public key** for recipients to verify. With GnuPG, you can inspect configured keys:

```bash
gpg --list-secret-keys --keyid-format LONG
gpg --list-keys --keyid-format LONG
```

Publish your public key per publisher/trusted-keyserver instructions so consumers can verify. Never commit private keys, passphrases, or Portal tokens. CI needs dedicated secrets, restricted permissions, and rotation procedures if compromised.

Example verifying a file pair once the right public key is present:

```bash
gpg --verify tiny-math-1.0.0.jar.asc tiny-math-1.0.0.jar
```

A "Good signature" result proves the signature matches **the key currently used**; you must still verify that key's fingerprint through a trusted channel to bind the key to the project owner.

### Step E2. Self-Checking the Bundle

Before releasing, cross-check:

- `groupId/artifactId/version` coordinates in the POM and bundle paths match.
- POM has `name`, `description`, `url`, `licenses`, `developers`, `scm`, and accurate dependency metadata.
- Main JAR, sources, and Javadoc can be opened and read; public API matches expected version.
- POM/JAR/sources/Javadoc have corresponding `.asc` signatures; checksums match file bytes.
- No secrets, local machine files, unsuitable dependencies, or internal data are inside the package.
- Release tag, commit, actual source code, and declared version all match one tested state.

Example quick inspection via command (in an environment with appropriate tools):

```bash
jar tf target/tiny-math-1.0.0.jar
jar tf target/tiny-math-1.0.0-sources.jar
jar tf target/tiny-math-1.0.0-javadoc.jar
```

File existence does not guarantee valid contents; test sources/Javadoc, check public APIs, unit tests, and dependencies declared in the published POM.

## 9. Stage F — Uploading, Validation, and Publishing via Central Portal

One upload creates one **deployment** in Central Publisher Portal. With the Maven plugin, `mvn deploy` performs the corresponding preparation and upload; with Gradle, a dedicated Portal integration solution is needed. If uploading a bundle manually, the bundle must follow Maven Repository Layout directory structure and include metadata, signatures, and checksums.

View states as a state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload bundle
    PENDING --> VALIDATING
    VALIDATING --> FAILED: Missing/wrong metadata, signature, permissions
    VALIDATING --> VALIDATED: Validation passed
    VALIDATED --> PUBLISHING: User selects Publish
    PUBLISHING --> PUBLISHED: Distribution succeeded
    FAILED --> [*]: Fix and create new deployment
    PUBLISHED --> [*]
```

When selecting auto-publish mode, the system can proceed after validation without a manual confirmation step. Do not conflate states:

| State | What Has Been Confirmed? | Next Action |
| --- | --- | --- |
| `PENDING` / `VALIDATING` | Bundle submitted and being processed | Monitor check results |
| `FAILED` | Bundle failed requirements or encountered processing error | Read details, fix build/bundle, re-upload |
| `VALIDATED` | Bundle passed validation | Test/review, then Publish if in manual mode |
| `PUBLISHING` | Distributing to public repository | Wait for publish success state |
| `PUBLISHED` | Portal confirms deployment has been published | Check files in repository and test an independent consumer |

With the [Publisher API](https://central.sonatype.org/publish/publish-portal-api/), operations exist to upload bundles, query status by `deploymentId`, and publish or drop deployments per permissions and current state. `deploymentId` should be saved in release logs for auditability. API tokens and `deploymentId` serve different roles: tokens authenticate, while `deploymentId` tracks a single deployment.

> **Critical boundary:** Once a release is published to Maven Central, it cannot be edited, overwritten, or deleted under normal release workflows. If a bug is found, prepare `1.0.1` or an appropriate new version and re-release with the new GAV.

## 10. Stage G — Integrating CI/CD with Release Controls

A responsible pipeline separates **code quality verification** from **publishing permissions**. For example:

1. Every pull request: build, unit tests, dependency, API, and license checks.
2. Pre-release: select version, update changelog, review POM, and create tag from a tested commit.
3. When an authorized release tag is pushed: build artifacts from that commit, run tests, sign, and upload.
4. Monitor validation; actively Publish if using `autoPublish=false`.
5. Post-publish: save `deploymentId`, commit SHA, GAV, and consumer verification results.

Condensed GitHub Actions workflow example for Maven (assuming `pom.xml` from Stage C is configured and secrets are set):

```yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Java, Maven credentials and GPG key
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
          cache: maven
          server-id: central
          server-username-env-var: MAVEN_USERNAME
          server-password-env-var: MAVEN_PASSWORD
          gpg-private-key: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
          gpg-passphrase-env-var: MAVEN_GPG_PASSPHRASE

      - name: Build, test, sign and upload
        run: mvn -B --no-transfer-progress clean deploy
        env:
          MAVEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          MAVEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
          MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

This example automates only up to upload/validation because `autoPublish=false`. You must confirm the deployment in the Portal to publish. A complete workflow should also restrict who can create release tags, verify tag `v1.0.0` matches POM `1.0.0`, store logs/release provenance, and isolate publishing permissions from jobs running untrusted pull request code.

**Three secret types to distinguish:** Portal token username/password authenticates uploads; OpenPGP private key signs artifacts; passphrase unlocks the private key. Never print them to logs, never put them in source files, and never expose secrets to builds from untrusted branches/PRs.

## 11. Stage H — Verifying a Published Version

Suppose `io.github.examplepublisher:tiny-math:1.0.0` was genuinely published (these coordinates remain a hypothetical example, not asserting existence). Perform four verification layers in order.

### H1. Verify Status in the Portal

Open the deployment and confirm **`PUBLISHED`** status. Record `deploymentId`, GAV, publish timestamp, and associated commit/tag. `VALIDATED` is not enough; the version may not be public yet.

### H2. Check Files Directly on Maven Central

URL structure follows Maven Repository Layout, e.g.:

```text
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.pom
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.jar
https://repo.maven.apache.org/maven2/io/github/examplepublisher/tiny-math/1.0.0/tiny-math-1.0.0.jar.asc
```

You can use `curl -fI <URL>` to check HTTP status of the POM/JAR. A `404` right after publishing may be due to sync delay or wrong URL/GAV; distinguish it from a `FAILED` notice from the Portal. Being visible on the search page does not guarantee artifacts exist in every cache, and downloading via URL does not guarantee the search index has updated yet.

### H3. Test from an Independent Consumer

Create a new Maven project, **without using a local repository** that already holds artifacts you built yourself. Add the dependency using the exact published GAV; run a unit test calling a public API. You can verify downloading the artifact first via:

```bash
mvn -U dependency:get -Dartifact=io.github.examplepublisher:tiny-math:1.0.0 -Dtransitive=false
```

Then inspect the downloaded POM and the test project's dependency tree. A successful build in a clean environment proves distribution to users far more strongly than release pipeline logs alone.

### H4. Verify Integrity and Signatures

Download the JAR and `.asc` file from the same version, obtain/verify the publisher's public key fingerprint via a trusted channel, and verify:

```bash
gpg --verify tiny-math-1.0.0.jar.asc tiny-math-1.0.0.jar
sha256sum tiny-math-1.0.0.jar
```

Compare SHA-256 against a trusted recorded checksum or the `.sha256` file from the repository (if present). Remember a valid signature is conclusive only once the key's identity is verified. For tighter supply chain control, also archive commits/tags, CI logs, SBOMs, or attestations if supported by your project process.

**Definition of done:** a release is considered verified when the Portal shows `PUBLISHED`, files with the right GAV are accessible via the repository, a clean consumer resolves and exercises the API, and checksums/signatures pass appropriate checks.

## 12. Common Errors and How to Locate Faults

| Symptom | Causes to Check | Resolution Path |
| --- | --- | --- |
| Found similar name yet code is wrong | Wrong `groupId`, artifact from different owner | Cross-check GAV, POM, SCM on Central |
| Dependency conflict or `NoSuchMethodError` | Transitive versions, binary incompatibility, JDK target | Print dependency tree, align version, test runtime |
| `401 Unauthorized` on upload | Wrong/missing Portal token, expired token | Regenerate/verify token and `settings.xml`/secrets config |
| `403 Forbidden` or namespace rejected | Account lacks rights to `groupId`; duplicate version | Check namespace, publisher permissions, and version |
| Validation fails due to metadata | Missing `licenses`/`developers`/`scm`, invalid POM | Fix POM, rebuild, and upload new deployment |
| Validation fails due to files | Missing source/Javadoc JAR, signature, checksum, or wrong layout | Check bundle and artifact-generating plugins |
| GPG signing fails in CI | Private key not imported, wrong passphrase, missing loopback pinentry | Check secret injection and plugin signing mode |
| Gradle `publishToMavenLocal` finishes yet Central has nothing | Published only to local machine | Add Central Publisher Portal integration |
| `mvn deploy` finished yet outsiders cannot download | Deployment only `VALIDATED`; still `PUBLISHING`; or distribution delay | Check Portal status, execute Publish, and test URL |
| Want to overwrite published `1.0.0` | Central releases are immutable | Bump version and release `1.0.1`/new version |

An effective investigation traces the failing stage: dependency resolution → build → file generation → signing → authentication/authorization → validation → publish → distribution. Save logs with GAV, commit/tag, plugin version, and `deploymentId`; strip tokens, passphrases, and sensitive data from shared logs.

## 13. Capstone Practical Exercise

**Context:** A team has a Java library `tiny-math` containing API `add(int, int)`. The team owns a valid namespace and plans to release version `1.0.0`.

**Requirements:**

1. Pick a real dependency on Central for implementation; record GAV, license, SCM, JDK compatibility level, and selection rationale.
2. Write the `add(int, int)` API, unit tests, and a short usage guide; generate a POM with valid metadata, sources, and Javadoc.
3. Configure signing, verify JAR, POM, and `.asc`; record the public key fingerprint.
4. Draw a CI diagram with build, test, sign, upload, validation, and publish gates. State who is authorized to run each step.
5. If a valid namespace/token/key is available, perform a test upload per authorized workflow; check `VALIDATED` before public release.
6. Once the version is genuinely `PUBLISHED`, create an independent consumer downloading the GAV, run tests, and verify signatures. If practicing solely in a simulated environment, describe the commands to run and expected evidence; do not treat it as a real release.

**Recommended Acceptance Table:**

| Gate | Passing Evidence |
| --- | --- |
| Discovery | Link to real artifact, GAV, license, SCM |
| Quality | Unit tests pass, clear API/JDK target |
| Packaging | Complete POM/JAR/sources/javadoc, accurate metadata |
| Provenance | Valid signature, verified fingerprint, linked to commit/tag |
| Publishing | Deployment `PUBLISHED` with specific GAV |
| Consumer | Clean consumer resolves successfully and API tests pass |

**Scenario Question:** If `1.0.0` was already released yet the `add` function is found to return wrong results on an edge case, should you repackage and upload with the same GAV? No. You must fix, test, update the changelog, choose a new version (e.g. `1.0.1` per project policy), sign, and re-verify the entire flow. Immutability rules keep old builds reproducible based on identical published contents.

## 14. Official References

The links below are documents for checking requirements and configurations at implementation time (cross-checked November 30, 2026):

- [Sonatype — Maven Central Requirements: metadata, source/Javadoc, signatures, checksums](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Register and Verify a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — Generate a Portal User Token](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Maven Publishing Plugin on Central Portal](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Options for Publishing from Gradle](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Publisher API and Deployment States](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Guide to Creating/Verifying OpenPGP Signatures](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Why Published Releases Cannot Be Modified](https://central.sonatype.org/faq/can-i-change-a-component/)
- [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/)
- [GitHub Actions — Maven Publishing and GPG in `setup-java`](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md)

Plugin and CI integration steps may vary by tool version. When applying to a real project, pin tested plugin versions, cross-check corresponding docs, and dry-run quality gates before creating a public release.
