# Roles of the Library Publisher and Library Consumer

## 1. Two Roles in the Lifecycle of a JVM Library

When a development team writes a Java or Kotlin library, source code is only useful to other teams when it is packaged, published, and discoverable by build tools. **Maven Central** is the widely used public artifact repository in the JVM ecosystem; Maven and Gradle can download libraries from it based on identifiers and versions.

There are two main roles in this workflow:

- **Publisher**: the individual or team maintaining the library, deciding release contents, and submitting artifacts to Maven Central. Publishers are responsible for identity, metadata, compatibility, and release provenance verifiability.
- **Consumer**: the individual or team bringing the library into an application or another library. Consumers choose appropriate versions, declare dependencies, resolve conflicts, and assess the risks of code introduced into the system.

One team can hold both roles simultaneously: library A published by the team may use library B from another team. **Maven Central is the artifact distributor and host**, not a substitute for the publisher's technical responsibilities or the consumer's dependency assessment responsibilities.

After this lesson, learners can:

1. Distinguish the rights and responsibilities of publishers versus consumers.
2. Explain how both sides use GAV identifiers and POM metadata.
3. Describe publishing steps involving namespace verification, artifact signing, and release verification.
4. Inspect how Maven/Gradle downloads a dependency and list risks when consuming libraries.

## 2. GAV Is the Shared Identification Contract

A library on Maven Central is primarily identified via the **GAV** triplet:

| Component | Illustrative Example | Meaning |
| --- | --- | --- |
| `groupId` | `com.example` | Identifier group of the publishing entity; on Maven Central, the publisher must hold permissions for the corresponding namespace. |
| `artifactId` | `format-core` | Name of a library or component within that group. |
| `version` | `1.4.2` | Specific version the consumer wants to use. |

The full coordinate is `com.example:format-core:1.4.2`. This is **only a hypothetical example**; it does not mean that library exists or that namespace `com.example` belongs to the learner.

Publishers commit that published coordinates point to the exact artifact set and POM for that version. Consumers rely on the same coordinates to ask Maven/Gradle to download the right dependency. In a typical JVM library release, besides the main JAR, one may also find:

```text
format-core-1.4.2.pom
format-core-1.4.2.jar
format-core-1.4.2-sources.jar
format-core-1.4.2-javadoc.jar
... corresponding signatures and integrity verification files
```

`groupId`, `artifactId`, and `version` identify the main dependency; `classifier` and file extension distinguish supplemental artifacts such as the sources JAR or Javadoc JAR.

Publishers **must not attempt to overwrite an already published version**: repositories like Maven Central treat releases as immutable in normal release workflows. If a bug is found in `1.4.2`, prepare a new version such as `1.4.3`, then notify consumers. This GAV stability allows users to reproduce builds and investigate incidents.

## 3. What Are Publishers Responsible For?

### 3.1. Verifying Identity and Managing Publishing Permissions

Before publishing new coordinates to Maven Central, publishers must register and **verify permission to use the namespace** through the process provided by Sonatype Central Portal. Depending on the namespace, proof of ownership may involve a domain or a source-hosting account. Namespace verification helps limit one party from arbitrarily publishing libraries under another party's identity.

Publishing permissions and credentials must be managed separately from source code:

- Grant publishing permissions only to necessary people and CI/CD pipelines.
- Store tokens, private signing keys, and passwords in a secret management system; never put them into Git, public POMs, or logs.
- Control who can create releases, who approves them, and how to revoke or replace credentials if exposed.

Namespace verification is proof of **naming rights**. It does not by itself prove that the library's code is safe or bug-free.

### 3.2. Preparing Accurate Artifact Contents and POM

Publishers must release files matching the published source code and version. Before a release, teams typically must verify compilation, unit tests, public APIs, and compatibility with supported JVM versions.

The POM (`pom.xml`) is metadata readable by consumers and build tools. Besides GAV, the published POM should sufficiently describe name, purpose, project URL, license, developers, source location, and library dependencies. Condensed example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>format-core</artifactId>
  <version>1.4.2</version>
  <name>Format Core</name>
  <description>Data formatting utilities for the JVM</description>
  <url>https://example.com/format-core</url>
  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
    </developer>
  </developers>
  <scm>
    <url>https://example.com/format-core/source</url>
    <connection>scm:git:https://example.com/format-core.git</connection>
  </scm>
</project>
```

URLs and identifiers in the sample above are solely for learning how to read a POM. When actually releasing, replace them with accurate project details and satisfy Maven Central's current metadata requirements.

Publishers must also declare dependencies with the proper scopes. For instance, if a library needs an API at runtime yet the publisher accidentally declares it only for testing, consumers may encounter `ClassNotFoundException` when running their application. Wrong metadata can break consumption even when the main JAR built successfully.

### 3.3. Signing, Verifying, and Publishing Releases

The process of releasing a JVM library to Maven Central typically includes:

1. Freezing the version, source code, and release notes.
2. Building and testing artifacts from the frozen source; generating a sources JAR and Javadoc JAR as required for the release type.
3. Generating **cryptographic signatures** for signable files, usually via OpenPGP/PGP, using a private key controlled by the publisher.
4. Submitting the bundle or artifacts to an appropriate publishing system, such as the Central Portal workflow; inspecting check results and publishing only when requirements are met.
5. From the consumer's perspective, re-downloading the exact GAV from Maven Central, verifying POM, signatures, documentation, and running integration tests.

Signatures allow recipients to verify that a file matches the signing key and was not modified after signing. However, **verifying a valid signature alone is not enough to authenticate the publisher**: consumers also need to verify that the trusted public key truly belongs to the intended publisher. Similarly, checksums can detect data alterations during download or storage yet do not prove code provenance or safety.

CI/CD helps automate building, testing, packaging, signing, and submitting releases. Even when workflows run automatically, **publishers remain accountable for the final outcome**: misconfigurations, leaked keys, or incomplete POMs do not become Maven Central's responsibility.

## 4. What Are Consumers Responsible For?

### 4.1. Choosing the Right Source and Right Version

Consumers should identify libraries by GAV from official project documentation or trusted sources, cross-checking website, source repository, license, and release history. Matching `artifactId` alone is not enough: two different organizations can create two libraries with the same name yet different `groupId`s.

For a public library already on Maven Central, users **do not need to own a namespace, publishing token, or signing key** to download dependencies. They need network connectivity, suitable repository configuration, and valid coordinates.

In a Maven project, consumers can add a dependency:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>format-core</artifactId>
    <version>1.4.2</version>
  </dependency>
</dependencies>
```

With Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:format-core:1.4.2")
}
```

Both snippets above illustrate **syntax using a hypothetical GAV**, not an example that can be downloaded successfully if a publisher has not released those coordinates.

### 4.2. Understanding That Dependencies Pull Other Dependencies

Library A may depend on B and C; when a consumer adds A, Maven or Gradle must also handle **transitive dependencies**. POMs published by publishers help determine this graph, yet consumers must control which version is ultimately chosen, especially when multiple libraries request different versions of the same component.

Practical inspection commands in a project:

```bash
# Run in a Maven project directory
mvn dependency:tree

# Run in a Gradle project directory
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

On Windows you can use `gradlew.bat` instead of `./gradlew`. The `runtimeClasspath` configuration applies to standard JVM Gradle projects; configuration names may vary by plugin and project type.

Consumers need to read conflict warnings, run runtime tests, evaluate API changes, and check for dependencies with known vulnerabilities. Choosing a downloadable release does not mean it is suitable or safe for every application.

### 4.3. Verifying Integrity and Managing Upgrades

After selecting a release, consumers can:

- Inspect POM, license, source code, and release notes; cross-check GAV against official announcement channels.
- Verify checksums to detect altered files; verify signatures and **signing key identity** when risk models demand higher origin assurance.
- Lock or control dependency versions in builds; review and test prior to upgrading.
- Verify JDK compatibility, transitive dependencies, and application impact; record deployed version info for incident traceability.
- Report bugs to the publisher with version, stack trace, and a minimal reproduction if issues arise.

For example, to fetch a **real** artifact from Maven Central in an environment with Maven and network access, learners can run:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16
```

This command uses coordinates of an already published SLF4J library to illustrate consumer action. It only downloads the artifact into Maven's local cache; it does not grant publishing permissions and does not create a new release.

## 5. Responsibility Boundaries in a Release Flow

```mermaid
flowchart LR
    A["Publisher: source code, GAV, POM"] --> B["CI/CD: build, test, sign"]
    B --> C["Maven Central: validate and distribute"]
    C --> D["Consumer: Maven/Gradle resolve"]
    D --> E["Application: test, deploy"]
    E -. "Bug reports and upgrade requests" .-> A
```

| Situation | Who Leads Resolution? | Appropriate Action |
| --- | --- | --- |
| Namespace unverified so publishing fails | Publisher | Complete namespace ownership verification on the publishing system. |
| POM lacks metadata or artifact set missing required components | Publisher | Fix build/publish configuration and re-verify before publishing. |
| Artifact signature mismatches downloaded file | Publisher and consumer | Publisher checks signing/upload process; consumer stops using suspect file and re-verifies. |
| GAV declared yet Maven/Gradle reports not found | Consumer checks first; publisher assists if docs are wrong | Check spelling, repositories, and whether the version was actually published. |
| Two transitive dependencies cause a version conflict | Consumer, using data from publishers | Inspect dependency tree, adjust versions or dependency management config, and rerun tests. |
| Library has compatibility bug in new version | Both | Consumer temporarily stays on tested version or applies workaround; publisher fixes bug, releases new version, and documents changes. |

Key point: **publishers ensure publishability and provide trustworthy information about the library; consumers are responsible for deciding whether to include that library in their product**. The repository helps both sides exchange artifacts yet does not automatically verify properties such as security, performance, or business compatibility.

## 6. End-to-End Example: Releasing a Bug Fix

Suppose Team A maintains `com.example:format-core` and Team B uses version `1.4.2` in an application.

1. Team B discovers a Unicode character handling bug, creates a reproduction report, and specifies version `1.4.2`.
2. Team A fixes the code, adds regression tests, and decides to release `1.4.3`. Team A checks metadata, builds, signs, and publishes the new version using publisher credentials.
3. Once the new version is accessible through Maven Central, Team A announces the changes and upgrade instructions.
4. Team B updates the GAV to `com.example:format-core:1.4.3`, reruns tests, and inspects the dependency tree before deploying.

In this example, Team B cannot fix the bug merely by editing Team A's POM; Team A also cannot guarantee Team B's application will definitely work properly after upgrading. Both parties coordinate through **immutable versions, clear metadata, change notifications, and integration testing**.

## 7. Practical Exercises and Self-Check Criteria

**Exercise A — publisher perspective:** Outline a release for an internal library you want to make public on Maven Central. Specify the planned GAV, how to prove namespace rights, which POM fields need preparation, how to generate sources/Javadoc, how to manage signing keys, CI/CD steps, and how to confirm the artifact is downloadable post-publish. No need to submit any artifact to a real repository yet.

**Exercise B — consumer perspective:** In a test Maven or Gradle project, add the public dependency `org.slf4j:slf4j-api:2.0.16`. Run the command to show the dependency tree, find the GAV in the output, inspect the downloaded POM in the cache, and note whether there are any transitive dependencies. Then state what must be checked before bringing that dependency into a production system.

Learners complete the lesson when they can explain:

- Why publishers must verify namespaces and control credentials, whereas consumers only need public dependency coordinates.
- What POMs, GAVs, and signatures accomplish, as well as the limits of each mechanism.
- Why Maven/Gradle successfully downloading a JAR is not enough to conclude an application will be compatible and secure.
- When a published release has a bug, what each side must do to bring the fix into applications while keeping old versions traceable.

The publisher–consumer relationship is the foundation for subsequent steps of the Maven Central workflow: GAV identification, namespace verification, completing POMs, signing artifacts, automating publishing, and verifying release quality.
