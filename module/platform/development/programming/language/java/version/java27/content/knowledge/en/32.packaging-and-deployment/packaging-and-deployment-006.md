# CI/CD Pipelines, Artifact Verification, and Reproducible Releases in Java 27

A Java application may pass unit tests on a developer's machine yet fail to start on a server because of missing dependency JARs, the wrong Java version, absent runtime modules, or differing config files. Even when CI builds cleanly, **recompiling source code for production** can yield a different artifact from the one tested and approved.

In the **Packaging and Deployment** chapter of **Java 27**, the objective is to build a clear path from **source revision → build → artifact verification → publication → deployment → monitoring/rollback**, enabling an organization to answer:

1. From **which commit and configuration** was the running artifact built?
2. Which **JDK, Gradle/Maven, dependencies, and environment** participated in the build?
3. Can the output be **rebuilt and compared byte-for-byte**?
4. Is the deployed artifact **the exact file that was tested**?
5. Who or which system is authorized to **approve and execute deployment**?
6. If a defect appears, can we **trace it, revert to a prior version, and explain why**?

This lesson uses current Java SE 27 APIs and Gradle/Maven features; it does not rely on deprecated Java tools or preview features. Commands and configurations are **examples to adapt in appropriate projects**, not instructions to execute blindly against production.

## 1. Reproducible Builds, Artifact Verification, and Promotion Are Distinct Problems

| Concept | Question to Answer | Desired Outcome |
| --- | --- | --- |
| **Repeatable build** | Does re-running the same command on one machine yield stable results? | Minimal variance between builds |
| **Reproducible build** | Given identical source, build instructions, and defined environment, can an independent party produce a **byte-for-byte identical artifact**? | Byte-for-byte equivalence |
| **Artifact verification** | Does the file have the expected structure, behavior, and digest/signature? | Artifact is checked and trusted per policy |
| **Promotion** | Is the **exact artifact that passed verification gates** being deployed? | One immutable artifact moves through staging → production |
| **Deployment** | Does the artifact start, configure properly, and run healthily? | Stable operational release |
| **Rollback/recovery** | Can service be restored if the new version fails? | Restore compatible version and state |

**Do not conflate these:**

- Two files sharing a **SHA-256** is strong evidence their contents match, **not proof that the creator is trustworthy**.
- A file with a **valid digital signature** proves integrity and signer identity under a trust policy, **not that the code is secure or bug-free**.
- A **reproducible** build can still contain vulnerable dependencies.
- An artifact that passed tests **is not guaranteed to run well in production** if configs, secrets, schemas, or resources differ.
- Re-running `gradle build` after staging passes is a **rebuild**, not **promoting the exact artifact**.

### 1.1. Recommended Pipeline Diagram

~~~~text
      Pull request / merge into protected branch
                         |
                         v
             Verify source and permissions
                         |
                         v
          Pinned JDK 27 toolchain + build tool
                         |
                         v
            Resolve controlled dependencies
                         |
                         v
            Compile  →  Unit/Integration tests
                         |
                         v
            Package (JAR/runtime image/container)
                         |
                         v
            Verify structure, runtime, digest
                         |
                         v
            SBOM + provenance + sign artifact
                         |
                         v
               Publish immutable artifact
                         |
                         v
             Staging / smoke / acceptance
                         |
                         v
            Approval or deployment policy
                         |
                         v
             Production: deploy by digest
                         |
                         v
            Metrics, alerts, canary, rollback
~~~~

This diagram illustrates **logical stages**. Organizations may use Jenkins, GitHub Actions, GitLab CI, Azure DevOps, or internal tooling; job names and implementation mechanics differ. The core requirement is **contracts, evidence, and authorization across every gate**.

## 2. Defining the Release Unit of a Java 27 Application

Before designing CI/CD, decide what the **final artifact** is:

| Form | Contains | Suitable When | What Still Needs Verification |
| --- | --- | --- | --- |
| **Thin JAR** | App classes/resources, usually excluding dependencies | Runtime/classpath managed separately | Complete classpath/module path at runtime |
| **Executable JAR** | JAR with `Main-Class` in manifest | Run via `java -jar` | Whether runtime dependencies are distributed properly |
| **Fat/uber JAR** | Combines app classes and many dependencies | Packaging model compatible with classpath | Resource collisions, `META-INF/services`, stale signatures, licenses |
| **Modular JAR** | Includes `module-info.class` | Application uses JPMS | Module dependencies and module graph |
| **Custom runtime image** | Minimal JDK runtime built by `jlink` | Want control over modules/runtime | Platform, native libraries, reflective/dynamic services |
| **Native installer/app image** | App and runtime/launcher via `jpackage` | Desktop or OS-installer distribution | OS/architecture and signing/notarization |
| **OCI container image** | App, runtime, and filesystem/container config | Server/container workloads | Base image digest, user, secrets, health, and resource limits |

**A JAR is not automatically standalone executable.** `jar` from the JDK builds archives, yet running `java -jar` requires an entry point, and using external dependencies requires bundling or distributing them per an explicit contract.

### 2.1. One Release May Produce Multiple Artifacts

For example, release `1.4.2` might produce:

~~~~text
my-service-1.4.2.jar
my-service-1.4.2.pom
my-service-1.4.2-sources.jar
my-service-1.4.2-sbom.json
my-service-1.4.2.intoto.jsonl
sha256sums.txt
container image: registry.example.test/team/my-service@sha256:...
~~~~

These are **illustrative names and addresses**, not pre-existing artifacts. Each file has its **own digest**; an OCI image does not share the digest of the JAR inside it. Define clearly the **unit being signed and deployed**: JAR, runtime image, container image, or the entire release bundle.

### 2.2. Artifacts Must Not Contain Environment Secrets

Never embed production passwords, tokens, or private keys inside JARs, packaged `application.properties`, OCI layers, or provenance metadata. Separate configuration:

- **Fixed at build time:** module names/versions, bytecode target, dependency graph, built features.
- **Provided at deploy time:** endpoints, service accounts, deployment regions, resource sizing, separately managed secrets.

If every environment requires rebuilding the JAR just to change an endpoint, the same commit produces multiple non-equivalent artifacts and complicates promotion and rollback. Prefer **one binary across environments** paired with externalized configuration per policy.

## 3. Selecting and Pinning Build Inputs

A build can be viewed as a pure function:

~~~~text
artifact = build(
    source revision,
    build instructions,
    JDK distribution and version,
    Gradle/Maven and plugins,
    direct + transitive dependencies,
    environment / OS / architecture,
    explicitly allowed build parameters
)
~~~~

A build is repeatable only when every value affecting output is **described and controlled**.

### 3.1. Immutable Source Revision

- Every release must tie to a **commit SHA** or trustworthy content-addressed identifier.
- A **branch name** like `main` moves over time; a branch is insufficient for byte-for-byte reproduction.
- Tags can have protection policies, though many systems allow **moving tags** unless permissions are locked.
- The source tree must be clean, or any generated/externally fetched files must be explicitly tracked.

**Read-only inspection commands** in Git:

~~~~text
git rev-parse HEAD
git status --porcelain
git show -s --format='%H %cI' HEAD
~~~~

Do not inject `BUILD_TIME=now()` into manifests or app resources if two builds must emit identical bytes. If a timestamp is required, use a **normalized input-derived timestamp**, or record release metadata **outside** the artifact.

### 3.2. JDK and Java 27 Compiler Release

For products running Java 27:

~~~~text
Toolchain JDK: Java 27
Compiler target: --release 27
Expected class file major: 71
Runtime smoke test: Java 27
~~~~

`--release 27` constrains syntax level, class-file format, and JDK APIs to Java 27. **It does not choose the JDK compiler itself**; the compiler used must support release 27.

Gradle Kotlin DSL example (Gradle **9.8 and newer** support Java 27 per its compatibility matrix):

~~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
}
~~~~

With Maven 3 using a version-managed Compiler Plugin and a JDK 27 compiler selected:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~~

**Always verify:** the JVM running Gradle/Maven may differ from the compiler JDK selected by the toolchain; test JVMs and production JVMs must also be verified separately. Major version 27 alone is insufficient to pin **vendor, patch release, and architecture** for strict build reproducibility.

### 3.3. Pinning Build Tools and Plugins

- **Gradle:** use a reviewed Gradle Wrapper, manage distribution and plugin versions, and verify the distribution checksum per policy.
- **Maven:** use Maven Wrapper or a CI-managed Maven distribution; declare explicit versions for critical plugins such as compiler, resources, jar, surefire/failsafe, and publishing.
- External scripts/tools outside Gradle/Maven (Node, protobuf compilers, shells, code generators) must also have pinned versions and controlled inputs.

**Never mix** different Gradle or Maven versions across the same release candidate without clear justification. Plugin upgrades can alter manifests, resources, dependency resolution, or archive structure.

### 3.4. Locking Dependencies, Avoiding Mutable Versions

Dynamic version selectors like `1.+` or `SNAPSHOT` dependencies can resolve to different content over time. Control **both direct and transitive dependencies**:

- **Gradle:** dependency locking and dependency verification.
- **Maven:** version management via POM/`dependencyManagement`, version-locked BOMs, Enforcer rules, or an approved dependency workflow.
- Locking **coordinates (group/artifact/version)** alone is insufficient: if a repository permits mutating bytes under the same coordinates, add **checksum/signature** checks.

A `gradle.lockfile` pins versions, **but does not guarantee artifact content integrity**; `verification-metadata.xml` checks checksums/signatures, **but does not select safe dependency versions for you**.

## 4. Making JAR/ZIP/TAR Archives Ordered with Stable Timestamps

Common sources of non-determinism in archives:

| Source of Variance | Symptom | Mitigation |
| --- | --- | --- |
| Filesystem traversal order | JAR/ZIP entries swap order | Deterministic archive ordering |
| File modification time | Per-entry timestamps differ | Fixed/reproducible timestamps |
| Filesystem permissions | Modes differ across Linux/Windows | Normalized permissions |
| Manifest timestamps | Build time changes | Omit or derive from a fixed input |
| Random UUIDs / build IDs | Generated files vary every run | Move metadata outside or use verifiable inputs |
| Absolute paths | Build dir/username embedded in output | Relative paths or normalized prefixes |
| Locale, timezone, and charset | Text generation, sorting, or resources vary | Configure explicitly |
| Changed dependency or plugin | Classes/resources differ | Version pin/lock + verification |
| Compression implementation | ZIP bytes differ despite same content | Pin tool, version, and compression settings |

### 4.1. Gradle 9+: Reproducible Archives by Default

Starting in **Gradle 9.0**, `AbstractArchiveTask` subclasses such as `Jar`, `Zip`, and `Tar` default to reproducible settings: **deterministic file order, fixed timestamps, and normalized permissions**.

To state the policy explicitly in `build.gradle.kts` without relying on readers knowing the default:

~~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
~~~~

These two settings point in the **right direction** for stable archives and match Gradle 9+ defaults. Never flip them to `isReproducibleFileOrder = false` or `isPreserveFileTimestamps = true` just because an outdated example did so.

**Keep in mind:**

- This applies to tasks extending `AbstractArchiveTask`; third-party packaging plugins may use separate mechanisms.
- Fixed timestamps and ordering **do not fix** resource generators embedding timestamps, unstable dependencies, or differing compiler versions.
- Gradle 9+ also normalizes permissions. Scripts needing the executable bit must be configured deliberately; do not assume outputs retain source filesystem permissions.

Source: [Gradle — Working with Files / Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html).

### 4.2. Maven: `project.build.outputTimestamp`

Per the Maven Reproducible Builds guide, a POM can specify:

~~~~xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~~

This is an **illustrative fixed timestamp**, not necessarily a release date. Maven Archiver and supporting plugins use it to normalize archive entry timestamps. Upgrade **plugins to versions supporting reproducible output**; a POM property alone does not fix arbitrary output plugins.

Maven documentation notes that **Maven 3.10.0** and **Maven 4.0.0-beta-5** onward support enabling reproducible build mode by default, though verifying plugin support and actual outputs remains recommended. Older Maven 3 releases can enable it via the property and compatible plugin versions.

Never set the timestamp to the **current clock time** on each build:

~~~~xml
<!-- ANTI-PATTERN if this value changes on every rebuild -->
<!-- <project.build.outputTimestamp>BUILD_TIME_NOW</project.build.outputTimestamp> -->
~~~~

If tying to a source milestone, you may use a **normalized commit timestamp** per policy, provided two rebuilds receive the **exact same input**. Do not confuse release-candidate creation time with the worker's current wall-clock time.

Source: [Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html).

### 4.3. JDK 27 `jar --date`

When creating JARs directly with `jar`, Java SE 27 offers `--date` to set **entry timestamps** in create/update modes.

Example assuming `build/classes` already contains class files:

~~~~text
jar --create --file app.jar --date=2026-01-01T00:00:00Z -C build/classes .
jar --list --file app.jar
jar --validate --file app.jar
~~~~

`--date` **does not automatically** normalize input contents, file ordering across build steps, generated resources, or the dependency graph. When reproducibility matters, rely on a build tool with comprehensive determinism controls and **verify via digests**, not a single flag.

**Distinguish two completely different `--release` flags:**

- `javac --release 27`: chooses the Java level allowed **during compilation**.
- `jar --release 27`: writes **versioned entries in a multi-release JAR** under `META-INF/versions/27`; it is not a compiler release setting.

Do not use `jar --release 27` to “ensure Java 27 compatibility” without an explicit multi-release JAR design.

## 5. Inspecting JAR Structure and the Java 27 Runtime

### 5.1. Listing and Validating JARs with JDK Tools

~~~~text
jar --list --file build/libs/my-service.jar
jar --validate --file build/libs/my-service.jar
jar --describe-module --file build/libs/my-service.jar
~~~~

`jar --validate` in Java 27 catches issues such as **duplicate entry names**, invalid paths, or inconsistent APIs across a **multi-release JAR**. It does not run unit tests and **does not verify publisher authenticity**.

`jar --describe-module` is useful when the artifact is a modular JAR or declares an automatic module name; output depends on the JAR type and actual metadata. Never claim that merely having a `MANIFEST.MF` makes an archive a JPMS module.

### 5.2. Verifying the Entry Point

A JAR launched via `java -jar` needs `Main-Class` in its manifest. Gradle Kotlin DSL example:

~~~~kotlin
plugins {
    application
}

application {
    mainClass.set("com.example.Main")
}

tasks.jar {
    manifest {
        attributes("Main-Class" to "com.example.Main")
    }
}
~~~~

`application.mainClass` configures the entry point for the Gradle Application plugin; `Main-Class` allows `java -jar` to locate the main class. If the project has external dependencies, a **thin JAR** still requires those dependencies on the runtime classpath; `Main-Class` **does not create a fat JAR**.

Example Java program:

~~~~java
package com.example;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Java feature: " +
                Runtime.version().feature());
    }
}
~~~~

When targeting Java 27, smoke tests should run on **Java 27**:

~~~~text
java --version
java -jar my-service.jar
~~~~

This example expects `27` when run on a Java 27 JVM. Depending on policy, apps built with `--release 27` may run on newer compatible JVMs, though you must test on that target runtime rather than relying solely on version numbers.

### 5.3. Checking Class-File Version

~~~~text
javap -verbose -classpath build/libs/my-service.jar com.example.Main
~~~~

For normal bytecode compiled with **`--release 27`**, the class-file major version is **71**. If the artifact aggregates classes from multiple sources, check **relevant classes across the entire runtime dependency graph**, not just one application class.

`UnsupportedClassVersionError` occurs when deploying a Java 27 JAR/class onto an older JVM. Seeing a JDK 27 compiler in CI does not guarantee the container base image runs Java 27.

### 5.4. Verifying Signatures on Signed JARs

~~~~text
jarsigner -verify -verbose -certs -strict my-service-signed.jar
~~~~

`jarsigner` is the JDK 27 tool for **signing and verifying signed JARs**. `-strict` elevates serious warnings into stricter failures. Confirming a signature is mathematically present and valid **is not enough**: organizations must also verify the certificate chain, trust anchors, revocation/timestamps, and publisher identity per policy.

**Never sign a JAR using a private key committed to the repository.** Store private keys in a secret store, KMS, or HSM with tight, auditable access controls.

When inspecting an **OCI image**, use OCI artifact signing/verification tools; never use `jarsigner` to infer the signature status of the entire container image.

### 5.5. Scanning Archives for Sensitive Contents

Before publishing, confirm archives do not contain:

- Private keys, production `.env` files, tokens, or passwords.
- Test fixtures containing real user data.
- Debug dumps, heap dumps, core dumps, or logs.
- Unrelated build caches.
- CI configuration files containing secrets.

`jar --list` inspects entry names, **not file contents**. Enforce secret scanning, policy checks, clean data sources, and controlled publish permissions.

## 6. Java 27: `jlink` and `jpackage` in the Pipeline

### 6.1. Custom Runtime Image with `jlink`

`jlink` combines JPMS modules and module dependencies into a **dedicated runtime image** for the application. Example with module `com.example.app` in `mods`:

~~~~text
jlink --module-path mods --add-modules com.example.app \
      --output build/runtime-image \
      --no-header-files --no-man-pages
~~~~

Trailing `\` characters indicate **POSIX shell line continuations**. On Windows PowerShell, use a single-line command or PowerShell's line continuation syntax.

After linking:

~~~~text
build/runtime-image/bin/java --list-modules
~~~~

**Important limitations:**

- The image is tied to the **JDK, OS, and architecture** used to link it; never assume a Linux image is portable to Windows.
- `jlink` cannot “bundle arbitrary classpath JARs”; it requires a valid module graph.
- Apps using reflection, `ServiceLoader`, JNI, or dynamic loading must be tested for all real runtime modules and providers.
- Updating the runtime image for **JDK security patches** is the responsibility of the builder/publisher—it does not happen automatically when upstream releases a JDK patch.

### 6.2. `jpackage`: App Image and Installer

`jpackage` creates OS-appropriate app images or native installers. Example for a classpath app with `app.jar` in `dist/input`:

~~~~text
jpackage --type app-image --name MyApp \
    --input dist/input \
    --main-jar app.jar \
    --main-class com.example.Main \
    --dest dist/output
~~~~

This example assumes a POSIX shell; adapt path separators and line continuations on other OSes. `jpackage` invokes `jlink` automatically unless `--runtime-image` is supplied. To pass a pipeline-built runtime image, specify `--runtime-image` per JDK 27 docs.

**Never claim native installers are byte-for-byte reproducible across all OSes** without verifying: installer metadata, code signatures, notarization, compression, OS tools, and timestamps can all vary. For `jlink`/`jpackage`, treat **JDK vendor/patch, OS image, tooling, and signing config** as critical inputs.

Sources: [Oracle Java SE 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html), [jpackage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html).

## 7. Controlling Dependencies and the Supply Chain

A build with unchanged source code can still emit a different JAR if dependency resolution shifts. Downloading unverified artifacts can also execute untrusted code **during the build itself**, especially via plugins or annotation processors.

### 7.1. Gradle Dependency Locking

Gradle supports locking versions across resolved configurations. Example `build.gradle.kts`:

~~~~kotlin
plugins {
    java
}

dependencyLocking {
    lockAllConfigurations()
}
~~~~

Generate lock state **through a reviewed workflow**, such as when intentionally upgrading a dependency:

~~~~text
./gradlew dependencies --write-locks
~~~~

Inspect and commit the generated `gradle.lockfile` files per project/subproject; configurations not resolved in that run may lack lock entries. For multi-module builds and dynamic setups, make sure all actively used configurations are covered.

**Never regenerate lockfiles inside a release CI step to bypass resolution errors**, as doing so can silently upgrade dependencies. Updating lockfiles is a build-definition change requiring review.

`SNAPSHOT` or **changing modules** can alter contents under the same version label. Version locking does not make them immutable; for stable releases, prefer fixed release versions and artifact repositories with overwrite protection.

Source: [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

### 7.2. Gradle Dependency Verification

Gradle provides **dependency verification** to validate checksums and, when configured, signatures of downloaded artifacts. Configuration typically lives at:

~~~~text
gradle/verification-metadata.xml
~~~~

One way to **bootstrap metadata for review**:

~~~~text
./gradlew --write-verification-metadata sha256,pgp help
~~~~

After bootstrapping, maintainers must inspect every change, verify hashes/keys against trusted sources, and commit approved metadata. **Never blindly accept all checksums downloaded from the same untrusted source**: generating a hash file does not authenticate the publisher.

Normal CI builds should **verify** locked metadata rather than **regenerating** it when verification fails. Gradle can verify both artifacts and metadata such as POMs.

**Distinct control layers:**

| Mechanism | Prevents | Does Not Automatically Prevent |
| --- | --- | --- |
| Lockfile | Unexpected transitive version changes | Byte tampering under the same version |
| Checksum verification | Artifacts not matching trusted fingerprints | An upstream artifact that was already malicious |
| Signature verification | Artifacts not signed by trusted keys/identities | A trusted signer releasing a vulnerability |
| Vulnerability scanning | Known documented vulnerabilities | Undisclosed zero-days or business-logic bugs |

Source: [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html).

### 7.3. Maven Dependency and Plugin Management

With Maven, control:

- `<dependencyManagement>` or BOMs **with explicit versions**.
- Direct dependencies with exact version coordinates; avoid floating ranges in releases.
- `<pluginManagement>` / `<plugins>` with pinned versions for essential plugins.
- Plugin and artifact repositories sourced from trusted registries.
- Snapshot/retention policies prohibiting release artifact overwrites.
- To pin the effective dependency graph, use governed processes/plugins and record the resolved graph; **Maven does not ship a universal default lockfile equivalent to Gradle's for every POM**.

Condensed POM excerpt:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.5.0</version>
        </plugin>
    </plugins>
</build>
~~~~

These are **elements inside a POM**, not a complete XML document. Plugin versions shown here are **examples of released versions**; verify approved stable versions and Maven/JDK 27 compatibility before adopting them.

Never run blanket dependency or plugin upgrade commands inside a release pipeline without review. Version updates should be PRs modifying build inputs and tested in CI prior to merge.

### 7.4. An SBOM Is Not Version Locking

A **Software Bill of Materials (SBOM)** inventories product components, typically in formats such as **CycloneDX** or **SPDX**. An SBOM helps assess impact when a dependency has an issue, yet does not by itself:

- Block dangerous dependencies from being downloaded.
- Verify publisher signatures.
- Make JARs reproducible.
- Replace vulnerability scanning.

An SBOM must bind to a **specific artifact**, ideally via digest and sourced from **resolved dependencies** rather than just declared dependencies. When using an SBOM plugin, pin plugin versions, inspect the output, and sign/attest per release policy.

## 8. Verifying Reproducibility with Two Truly Independent Builds

Reproducible builds are not proven merely by saying “reproducible flags are enabled”. You must **attempt reproduction** and compare outputs.

### 8.1. Preliminary Check in One Environment

A simple Gradle check on Linux/macOS:

~~~~text
# Two builds on the same revision, assuming an appropriate build command.
./gradlew clean jar
sha256sum build/libs/my-service.jar

./gradlew clean jar
sha256sum build/libs/my-service.jar
~~~~

If the SHA-256 differs, the artifacts are **not byte-for-byte identical**. Check the actual filename in `build/libs`, since the Java plugin names JARs after project/version rather than always `my-service.jar`.

If the SHA-256 matches, that is only a **preliminary same-environment repeatability check**. Shared caches, environment state, plugins, or workspace state can still mask divergences. Do not treat it as proof that an independent party can reproduce the artifact.

On Windows PowerShell:

~~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\my-service.jar"
~~~~

Never rely on CRC32, MD5, or SHA-1 as primary release security fingerprints due to collision-resistance weaknesses.

### 8.2. Checking Two Clean Workspaces

A stronger test:

~~~~text
Workspace A: checkout commit S, JDK 27 build image E, dependencies D
    → clean build → artifact A → SHA-256 H1

Workspace B: independent checkout of commit S, build image E, dependencies D
    → clean build → artifact B → SHA-256 H2

PASS condition: H1 == H2 and artifact verified as expected type.
~~~~

Using the same build image/container verifies **reproducibility within a locked environment**. To prove a third party can reproduce independently, run in an **independent environment** and compare outputs rather than cloning inside the same workspace with a shared cache.

**Input requirements:**

1. Exact same source commit and controlled generated files.
2. Same JDK vendor/patch, Gradle/Maven, build plugins, and dependency content.
3. Same normalized timestamp value.
4. No dependence on current clock time, host paths, random seeds, or build host IDs.
5. No post-verification mutation of the artifact without generating a new digest/attestation.

### 8.3. Maven Artifact Plugin Build Comparison

Maven suggests a practical check:

~~~~text
# Build and install reference artifact into local repository:
mvn clean install

# Rebuild from the same source and compare against reference:
mvn clean verify artifact:compare
~~~~

`artifact:compare` comes from the Maven Artifact Plugin; depending on version/prefix resolution, your project may need to declare the plugin or invoke the fully qualified goal:

~~~~text
mvn clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
~~~~

**Keep clear:** comparing after `install` to the local repository **is not infrastructure-independent**. Same-machine comparisons can miss leaks from hostname, locale, paths, or local machine state. For deeper assurance, use an isolated workspace/agent with identical source and explicit toolchain definitions.

Sources: [Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html), [Maven Artifact Plugin — compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html).

### 8.4. What to Check When Hashes Differ

In order:

1. Verify you are comparing the **same artifact type and source commit**.
2. Unpack/compare **entry names, ordering, timestamps, and permissions**.
3. Diff `MANIFEST.MF` and generated metadata.
4. Compare class files and resources to separate compiler differences from archiver differences.
5. Look for embedded hostnames, usernames, absolute workspace paths, timezones, build times, and random UUIDs.
6. Check dependency lock/verification and classpath ordering stability.
7. Compare JDK vendor/patch, build plugins, locale, and compression implementation.

When comparing two archives, use **diffoscope** or an organization-approved archive analyzer. A differing checksum only tells you **there is a difference**; it does not explain why.

### 8.5. Signing and Release Metadata Can Change Bytes

Do not sign an artifact and expect its bytes to remain identical to the **unsigned artifact**. Steps like `jarsigner`, timestamp servers, notarization, attestation, or image manifest generation can introduce new metadata.

Clear policy:

- Verify reproducibility on the **unsigned build output** if that is the unit being rebuilt.
- Record the hash of the **final post-signing artifact** when deploying.
- If signed artifacts themselves must be byte-for-byte reproducible, you must control signing algorithms, timestamps, and all signature metadata; do not assume it happens automatically.
- Provenance must explicitly identify **which object's digest** is the subject; never mistake the unsigned hash for the signed artifact's digest.

## 9. Supply Chain Checks: SBOM, Signatures, and Provenance

In modern Java delivery, the question is not only “did it build?” but also “**where did this artifact come from, and was it altered after CI?**”.

### 9.1. Digests, Signatures, and Attestations Differ

| Evidence | Description | What It Does Not Guarantee |
| --- | --- | --- |
| **SHA-256 digest** | Fingerprint of the artifact's exact bytes | Does not authenticate who built or approved it |
| **Digital signature** | Proves an object was signed by a trusted key/identity per policy | A signer could still sign buggy or malicious code |
| **SBOM** | Inventory of product components and versions | Does not prove the artifact was built faithfully from source |
| **Build provenance** | Records builder, source revision, build inputs, and subject digest | Builder quality and trustworthiness still require evaluation |
| **Test report** | Evidence that a test suite ran and its results | Does not guarantee all behaviors or production parity |
| **Vulnerability report** | Matches components against known vulnerability databases | May miss newly discovered or undisclosed flaws |

Evidence must bind to the **exact digest** and be retained per policy for post-deployment auditing. A test report from another JAR with a different name and the same version string **is insufficient** evidence for the running artifact.

### 9.2. SLSA Build Provenance

SLSA uses **provenance** to describe how a build produced an artifact. An attestation typically includes:

- **Subject:** the artifact and its SHA-256 digest.
- **Builder:** the platform or CI system that executed the build.
- **Build definition:** source repository/commit, build parameters, and dependency inputs or how they are resolved.
- **Run details:** invocation and environment metadata as supported by the platform.
- **Signature/signing identity:** enabling verifiers to confirm the attestation came from an authorized builder, per deployment mechanism.

Currently, a widely used predicate is **`https://slsa.dev/provenance/v1`** wrapped in an **in-toto attestation**. Do not hand-craft JSON with a field named `provenance` and call it SLSA-compliant if it violates the schema and **lacks builder identity verification**.

Flow:

~~~~text
Commit S ──> Trusted CI Build B ──> Artifact sha256:H
                │                       │
                └──> Signed provenance ─┘
                          |
                          v
             Release verification policy
             "Allowed repo + builder + branch + H"
                          |
                          v
                        Promote
~~~~

**Verification at deploy time:** match the candidate artifact's digest against the **subject digest** in the attestation, and validate builder identity, allowed source revision/branch, and other policy constraints. Even a valid signature from a builder **outside the allowlist** must fail verification.

Source: [SLSA — Build Provenance](https://slsa.dev/spec/v1.0/provenance).

### 9.3. SBOM from the Resolved Graph, Not Only Declared Dependencies

A `pom.xml` or `build.gradle.kts` usually lists only **direct dependencies**, whereas runtime pulls in many **transitive** libraries. An SBOM should reflect what is actually inside the **runtime artifact** and clearly state its data source.

A useful SBOM records:

- Component name, version, package URL (purl), or suitable ID.
- Source/license and dependency relationships as supported by the tool.
- Component or file digests where available.
- Build artifact/release version described by the SBOM.
- Format/schema (CycloneDX or SPDX) and generating tool.

**Caution:** fat JARs, shaded packages, relocated dependencies, and native binaries complicate mapping “declared dependency ↔ shipped component”. Run SBOM generation at the proper stage and audit component lists rather than assuming a plugin automatically captures all runtime content.

### 9.4. Timing of Evidence Generation and Storage

A sensible sequence:

~~~~text
Build output
   |
   +--> content/structure/runtime tests
   |
   +--> reproducibility comparison
   |
   +--> digest final unsigned artifact
   |
   +--> signing / publication packaging
   |
   +--> digest final distributable artifact
   |
   +--> SBOM + provenance/attestation bound to intended digest(s)
   |
   +--> upload artifact + metadata to immutable repository
~~~~

Exact ordering may vary by signing/attestation tooling, yet **never let reports describe one bytestring while deploying a different bytestring**. If signing happens before attestation, bind the attestation to the signed subject digest. If signing happens after or externally, maintain a verifiable link between both objects.

### 9.5. What Happens When a Vulnerability Is Disclosed Post-Release?

Reproducible artifacts do not mean “never rebuild when a dependency is flawed”. The proper workflow:

1. Use SBOMs/release inventories to identify artifacts containing the affected dependency.
2. Assess applicability (reachability/exploitability) and remediation priority.
3. Patch the dependency or code via a new PR/commit.
4. Run the pipeline to produce a **new artifact with a new digest**.
5. Deploy the new artifact through staging/production and monitor.

**Never overwrite the bytes of a past release under the same immutable tag/version**, as doing so destroys traceability and comparison.

## 10. Designing CI/CD Pipeline Gates

Pipelines should enforce **fail-closed gates**: never advance to release if required evidence is missing or failing.

### 10.1. Stage Matrix and Gate Criteria

| Stage | Checks | Gate Pass Condition |
| --- | --- | --- |
| **Source admission** | Protected branch/commit, review, policy | Revision is approved |
| **Environment** | JDK 27, Gradle/Maven versions, toolchain | Matches supported versions |
| **Dependency resolution** | Locks, checksums/signatures, repositories | Valid graph, zero mismatches |
| **Compile** | `javac --release 27`, generated sources | Zero compiler errors |
| **Static quality** | Formatting, lint, policy analyzers | Zero blocking violations |
| **Unit tests** | Domain logic | Required test suite PASS |
| **Integration tests** | Database, HTTP, queues, TLS, config | Critical integration paths PASS |
| **Package** | JAR/image/OCI | Complete output produced |
| **Artifact validation** | Manifest, entries, class version, runtime, secret scan | Artifact actually starts and runs |
| **Security** | Vulnerability/secret/license/policy | Zero violations above threshold |
| **Reproducibility** | Rebuild digest comparison when required | Digest/byte comparison PASS |
| **Attestation** | SBOM, signature, provenance | Valid evidence bound to exact digest |
| **Publish** | Upload to immutable artifact registry | Content digest and metadata stored |
| **Staging** | Deploy exact digest, smoke, observability | Health criteria met |
| **Production approval** | Authorization, window, policy/approval | Valid approval recorded |
| **Production deployment** | Deploy exact digest from staging | Health/SLO met, rollback plan ready |

Security checks can enforce **release blocking**, **exception approval**, or **warnings** by risk tier; clearly document who holds exception authority, expiration windows, and required evidence. Never encode automation saying “if the scanner fails, release anyway to avoid delays” as a default rule.

### 10.2. Pull Requests Must Not Hold Production Publish Permissions

A PR from a fork or untrusted source can modify build scripts to execute arbitrary code. Therefore:

- **PR validation** jobs must not receive production deploy tokens, private signing keys, or broad secrets.
- **Publish/release** permissions belong strictly to protected workflows tied to approved commits/tags and policies.
- Never reuse untrusted workspaces, caches, or outputs directly inside privileged jobs without validation.
- If your platform supports short-lived identity/OIDC, prefer scoped ephemeral credentials over static repository tokens.
- Pin action/plugin versions and use approved download sources.

This matters because **build scripts are executable code**, not inert configuration data. A malicious dependency or plugin can execute as soon as dependency resolution or build runs, long before packaging finishes.

### 10.3. Build Once per Release Candidate

A workflow generally has two build types:

1. **Verification builds:** CI on PRs/branches validating active development commits.
2. **Release candidate build:** built from an approved commit, producing an immutable artifact identified by digest.

Once the release candidate passes staging, **production receives that exact digest**. Never build a new `release.jar` by running `./gradlew build` inside the deployment job.

If an **independent rebuild** is required to verify reproducibility, its output is used for **comparison**, not silently substituted as a separate production artifact bypassing release gates.

### 10.4. Parallelize CI While Preserving Dependencies

Example:

~~~~text
                 checkout / verify commit
                           |
                           v
                    resolve dependencies
                           |
              +------------+------------+
              |            |            |
              v            v            v
          unit tests    static checks   integration tests
              |            |            |
              +------------+------------+
                           |
                      package job
                           |
                   artifact verification
                           |
                     security checks
                           |
                    publish release
                           |
                 staging -> production
~~~~

Parallel jobs must not **overwrite a shared output directory on a shared workspace**. Each job needs an isolated working directory and artifacts, passing outputs onward explicitly by SHA/digest. Never let a pipeline pick “the newest file in a folder” as the release artifact.

## 11. Logical Pipeline Specification Example for Java 27

This example does not pretend to run verbatim on every CI provider. It is a **platform-agnostic specification** to map onto Jenkins, GitHub Actions, GitLab CI, or other providers.

~~~~yaml
# Illustrative pipeline - pseudo YAML, NOT provider-specific syntax.
source:
  trigger: "protected branch or approved release tag"
  revision: "immutable commit SHA"

build:
  jdk: "27, pinned vendor/update/image digest"
  buildTool: "approved Gradle Wrapper or Maven distribution"
  dependencyPolicy: "locked and verified"
  command: "clean test package"

qualityGates:
  required:
    - source-policy
    - unit-tests
    - integration-tests
    - artifact-structure
    - runtime-smoke-java27
    - secret-and-vulnerability-policy
    - digest-recording
    - provenance-verification

publish:
  artifactRepository: "immutable registry"
  metadata: "commit, toolchain, SHA-256, SBOM, provenance"

staging:
  input: "published artifact digest"
  requiredChecks: "smoke + readiness + metrics"

production:
  input: "the exact same digest used in staging"
  requires: "approval, environment policy, rollback plan"
~~~~

Each text entry above is a **design requirement**, not executable provider CLI syntax. When translating to a concrete CI file, consult provider docs for authentication, artifact passing, job permissions, and expression syntax. Never treat pseudo YAML as a tested pipeline.

### 11.1. Gradle Command Sequence Example in a Build Job

Assumptions:

- CI runs Java 27 via a controlled build image.
- Reviewed Gradle Wrapper at a version supporting Java 27.
- `build.gradle.kts` sets Java toolchain 27, `options.release.set(27)`, and policy locking/verification.
- `jar` task produces a JAR and tests are configured.

~~~~text
java --version
javac --version

./gradlew --version
./gradlew -q javaToolchains

./gradlew --no-daemon clean build

# Substitute the actual JAR name emitted by the jar task:
jar --validate --file build/libs/my-service.jar
jar --list --file build/libs/my-service.jar
sha256sum build/libs/my-service.jar
~~~~

`--no-daemon` avoids daemon reuse across Gradle invocations, yet **does not by itself** create a hermetic environment or guarantee reproducibility; Gradle may still spawn a temporary daemon per JVM settings. Build image, toolchain, dependency content, and artifact checks matter far more.

### 11.2. Maven Command Sequence Example

Assuming the POM configures compiler release 27, Maven toolchains if needed, managed plugin versions, and a fixed output timestamp:

~~~~text
mvn --version
mvn -B -V clean verify

jar --validate --file target/my-service-1.4.2.jar
jar --list --file target/my-service-1.4.2.jar
sha256sum target/my-service-1.4.2.jar
~~~~

`mvn verify` executes only plugins/goals bound to the lifecycle. It **does not automatically generate SBOMs, provenance, dependency scans, JAR signatures, or deployments** unless configured in the POM/CI.

### 11.3. Test the Packaged Artifact Against the Real Runtime, Not Just Compilation

If packaging a fat JAR, run **the fat JAR itself**, not classes directly from an IDE. If using a thin JAR, test with the **distributed runtime classpath**. If building a `jlink` image, run **`bin/java` inside that image**. If building an OCI image, test the **final OCI image digest** in staging.

A smoke test can verify:

- JVM feature version equals 27 per contract.
- App launches via its intended entry point.
- Configuration/secrets inject cleanly without leaking into logs.
- Readiness/health endpoints respond as expected.
- Critical database/queue paths connect in the test environment.
- Shutdown and restarts do not corrupt data.

Running `java --version` only checks the JVM on the current shell; a container or process launcher can still invoke a different JVM. Always verify the **actual runtime of the running application process**.

## 12. Immutable Releases: Version Strings, Digests, and Release Manifests

### 12.1. Versions Are for Humans; Digests Identify Bytes

Suppose release `1.4.2` ships in multiple formats:

~~~~text
my-service-1.4.2.jar                 SHA256=H1
my-service:1.4.2 (OCI tag)          digest=H2
my-service-1.4.2-linux-x64.tar.gz    SHA256=H3
~~~~

**H1, H2, and H3 will normally differ.** A container tag `1.4.2` can be overwritten if the registry lacks immutable tag policies; `sha256:...` digests identify exact byte content. For high-reliability environments, deploy by **digest** and keep versions/tags as searchable metadata.

### 12.2. Release Manifest as a Release Record

Illustrative JSON for a **sample release**:

~~~~json
{
  "service": "my-service",
  "version": "1.4.2",
  "source": {
    "repository": "https://git.example.test/team/my-service",
    "commit": "FULL_COMMIT_SHA"
  },
  "build": {
    "jdkFeature": 27,
    "compilerRelease": 27,
    "buildTool": "Gradle",
    "toolVersion": "PINNED_VERSION",
    "runnerImageDigest": "sha256:RUNNER_DIGEST"
  },
  "artifacts": [
    {
      "type": "jar",
      "uri": "registry.example.test/releases/my-service-1.4.2.jar",
      "sha256": "FULL_JAR_SHA256"
    },
    {
      "type": "oci-image",
      "uri": "registry.example.test/team/my-service@sha256:IMAGE_DIGEST",
      "digest": "sha256:IMAGE_DIGEST"
    }
  ],
  "evidence": {
    "testRun": "IMMUTABLE_CI_RUN_ID",
    "sbom": "SBOM_URI_AND_DIGEST",
    "provenance": "ATTESTATION_URI_AND_DIGEST"
  }
}
~~~~

This is **not a mandatory JDK release manifest standard**; field names are project-defined. Uppercase values are placeholders that must be replaced with **real identifiers/hashes** when generating a record. To protect against metadata tampering, sign the **manifest or attestation** and store it in a trusted system.

Note: a JSON metadata file may include its own timestamp or run ID and **need not be byte-for-byte reproducible** with the JAR. Distinguish the reproducible **build artifact** from the **release record** emitted at release time. If metadata itself must be reproducible, random fields and dynamic timestamps must also follow normalized input rules.

### 12.3. Never Modify Published Release Artifacts

Good publication policy:

- Artifact repositories must enforce **immutability or write-once policies** for releases.
- Prohibit overwriting a published version/digest coordinate.
- Separate `SNAPSHOT`/nightly artifacts from stable releases.
- Bind release metadata, SBOM, and provenance to the exact artifact digest.
- For fixes, publish a **new version**; never swap bytes under an old version.
- Define retention and retrieval for prior versions to support rollback.

Immutability at the overwrite level also requires controlled deletion/retention permissions. If operators can purge all prior versions, rollback can still fail even when overwrites are blocked.

## 13. OCI Images and Digest-Based Deployment

In server-side Java systems, an OCI container image typically comprises:

- Base runtime image (JRE/JDK or custom runtime).
- CI-built JAR and resources.
- Entrypoint, working directory, user, and environment metadata.
- Image layers and manifests per OCI format.

### 13.1. Pin Base Images by Digest

**Illustrative Dockerfile template**, unbuildable as-is due to the placeholder digest:

~~~~dockerfile
# Select an approved Java 27 runtime image for target OS/architecture.
# In a real Dockerfile, replace FULL_BASE_DIGEST with a valid SHA-256 digest.
FROM approved-registry.example.test/runtime/java27@sha256:FULL_BASE_DIGEST

WORKDIR /app
COPY my-service.jar /app/my-service.jar

# Base image must provide a matching user or define one per policy.
USER 10001

ENTRYPOINT ["java", "-jar", "/app/my-service.jar"]
~~~~

**Note:** This is a structural example, not an image verified on every Linux distribution. Verify the base image supplies `java`, UID 10001 can read and execute the files, filesystem/CA cert policies hold, and libc/architecture match.

Pinning `FROM` by digest eliminates **tag drift between builds**, yet **does not automatically** make the image fully reproducible. Timestamps, image builders, compression, build args, labels, metadata, multi-platform manifests, and layer construction can still produce different digests.

### 13.2. Distinguishing Manifest Digests from Layer Digests

OCI images consist of multiple content-addressed objects. The **image manifest digest** typically identifies the deployable image; for multi-platform image indexes, the index digest differs from each platform-specific manifest digest.

Therefore:

- Record the **URI + digest** returned by the registry upon publish.
- At deploy time, ensure the platform resolves the right architecture (e.g., `linux/amd64` or `linux/arm64`).
- Check whether provenance/attestations specify the **index or platform manifest** as subject per policy.
- Never take the JAR's checksum and call it the container image digest.

### 13.3. Never Put Secrets in Build Args or Image Layers

Supply secrets **at runtime** via a secret manager/store, or via dedicated build-secret mechanisms only when strictly needed during build. Avoid putting secrets into:

~~~~text
Dockerfile ENV SECRET=...
Dockerfile ARG PASSWORD=...
RUN echo "$TOKEN" > file
Application resources containing production passwords
~~~~

Even if a file is deleted in a subsequent layer, its contents remain in earlier layers. **Never** bake a secret into an image assuming a final cleanup step erases it.

### 13.4. A Full JDK Is Not Always Needed in Production

For a tested service, options include:

- A managed, patched Java 27 runtime image.
- A custom `jlink` runtime image matched to the module graph.
- A full JDK when operational/diagnostic requirements justify it and policy permits.

Runtime choice affects size, available modules, diagnostics, certificate stores, and security patching. Never strip JDK modules needed by your framework just to save a few MB without running full integration and smoke tests.

## 14. Promoting Staging → Production Without Rebuilding

Promotion goal:

~~~~text
CI Build
  my-service@sha256:H
             |
             v
       Artifact Registry
             |
        +----+----+
        |         |
        v         v
    Staging    Production
  digest H      digest H
~~~~

What **may change** between staging and production:

- Endpoints, hostnames, database URLs.
- Instance counts and resource limits.
- Secrets and credentials.
- Policy-governed feature flags.
- Network policies, ingress/TLS, autoscaling.

What **must not change**:

- Bytes of the approved JAR/container image.
- Source revision/commit and dependency graph of the artifact.
- Attestation subject digest.

### 14.1. What Should a Deployment Record Capture?

| Field | Example Meaning |
| --- | --- |
| Environment | staging / production |
| Artifact reference | Immutable URI or URI + digest |
| Source revision | Commit SHA |
| Release version | e.g., 1.4.2 |
| Approval | Approving person/process/policy |
| Deployment time | Deploy timestamp, not an embedded build timestamp |
| Config revision | Config and feature-flag revision |
| Migration revision | Database schema version / upgrade path |
| Health outcome | Readiness, smoke tests, metrics, and rollout status |

Because the artifact and environment config are **two independent inputs**, rollback may require reverting **deployment config as well** or moving config to a compatible state. Swapping only the JAR back may not suffice.

### 14.2. Why Not Rebuild at Deploy Time?

Suppose:

~~~~text
Staging: build commit S -> JAR hash H1 -> tests PASS
Prod:    build commit S -> JAR hash H2 -> deploy
~~~~

If **H1 != H2**, staging tests no longer apply directly to the bytes running in production. Even when hashes match, rebuilding widens risk surface and complexity.

The right pattern:

~~~~text
Build commit S -> artifact digest H
                    |
             staging tests PASS
                    |
               approval
                    |
       production deploy artifact H
~~~~

An organization can add an **independent verification rebuild** producing `H2`, while production still deploys the approved artifact `H` or an artifact verified under a defined release workflow.

### 14.3. Gated Approval Does Not Replace Technical Controls

Clicking a manual “Approve” button does not substitute for:

- Enforcing exact environments and immutable digests.
- Separating publish and deploy permissions.
- Signature and provenance verification.
- Audit logs and rollback history.
- Release windows and segregation of duties where required.

Conversely, an automated workflow enforcing all these policies can support controlled releases without manual clicks on every deploy, depending on organizational requirements.

## 15. Rollout, Health Checks, and Rollback

### 15.1. Three Common Rollout Strategies

| Strategy | How It Works | Pros | Must Control |
| --- | --- | --- | --- |
| **Rolling update** | Replaces instances/pods incrementally | Minimal parallel infrastructure needed | Capacity, readiness, old/new compatibility |
| **Blue/green** | Two parallel environments; switch traffic | Fast traffic cutover/revert | DB/schema, session state, double capacity cost |
| **Canary** | Sends small traffic slice first, scales up gradually | Observes risk before full rollout | Routing, metrics, thresholds, auto-halt |

No strategy eliminates all risk. For **backward-incompatible data changes**, rolling back the binary alone cannot restore altered data.

### 15.2. Meaningful Health Checks

Distinguish:

- **Liveness:** is the process in a state requiring restart?
- **Readiness:** is the instance ready to **receive traffic**?
- **Startup:** does the app need extra initialization time before liveness runs?
- **Business smoke tests:** verifying real core flows (e.g., sample read, test-environment write).

Never define a readiness endpoint that always returns `200 OK` even when required databases or dependencies are unreachable, if doing so routes traffic to broken instances. Conversely, **never couple liveness to transient downstream blips** that would cause pointless cascading restarts.

### 15.3. Safe Rollback with Database Migrations

Suppose v1 uses `customer_name` and v2 renames it to `full_name`. A migration dropping the old column immediately breaks v1 on rollback.

The standard pattern is **expand–migrate–contract**:

1. **Expand:** add the new structure while retaining the old path.
2. **Migrate:** deploy dual-compatible read/write code and backfill data incrementally.
3. **Verify:** confirm completeness and compatibility while v1/v2 coexist.
4. **Contract:** drop the old structure only after the rollback window closes and all consumers are updated.

**Never** run destructive database migrations automatically during production deploy solely because the Java artifact passed unit tests. Migrations require backup/recovery plans, compatibility reviews, and explicit rollback policies.

### 15.4. When to Halt a Canary?

Set thresholds **before deploying**:

- Error rate, HTTP 5xx, exception rate.
- Traffic-adjusted p95/p99 latency.
- JVM heap/GC pauses, thread pools, saturation.
- Database connection pools and timeouts.
- Critical business metrics such as successful order count.

A canary receiving too few requests lacks statistical confidence. When data is sparse, policy should define whether to **hold the canary, pause, or roll back**, never blindly ramping traffic up.

### 15.5. A Rehearsable Rollback Runbook

A practical runbook covers:

1. Identify the running version by **digest**, not just `latest`.
2. Identify the prior approved digest still available in the repository.
3. Verify database/config remain compatible with the older version.
4. Revert deployment to the prior digest or shift traffic back to blue using org tooling.
5. Verify readiness, business smoke tests, and metrics.
6. Record timestamp, operator/workflow, and root reason.
7. Conduct post-incident root-cause analysis without destroying evidence.

**Never include reckless database wipes or mass container deletions in a runbook** just to “get back to the old version”. Rollbacks touching data, traffic, and external systems require concrete plans.

## 16. Java 27 Example: Streaming Artifact Digest Verification

Besides `sha256sum` on Linux/macOS and `Get-FileHash` on PowerShell, Java SE 27 provides `MessageDigest`, `Files`, and `HexFormat` to compute SHA-256 in a streaming fashion without loading an entire JAR into RAM.

The self-contained program below can be saved as `ArtifactDigestVerifier.java`:

~~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

public final class ArtifactDigestVerifier {
    private ArtifactDigestVerifier() {
    }

    private static String sha256(Path path)
            throws IOException, NoSuchAlgorithmException {

        Objects.requireNonNull(path, "path");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) {
                    digest.update(buffer, 0, count);
                }
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java ArtifactDigestVerifier <file> <sha256>");
        }

        Path artifact = Path.of(args[0]);
        String expected = args[1];

        if (!expected.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException(
                    "Expected SHA-256 must contain 64 hexadecimal characters");
        }

        String actual = sha256(artifact);
        if (!actual.equalsIgnoreCase(expected)) {
            throw new IllegalStateException(
                    "Artifact digest mismatch; publication must stop");
        }

        System.out.println("Artifact digest verified: " + actual);
    }
}
~~~~

Example compilation and execution against an **existing** JAR file:

~~~~text
javac --release 27 ArtifactDigestVerifier.java
java ArtifactDigestVerifier path/to/my-service.jar ACTUAL_64_HEX_SHA256
~~~~

`ACTUAL_64_HEX_SHA256` is a placeholder, not a valid checksum. In a real pipeline, the **expected digest must come from a trusted source**, such as a signed release manifest/attestation or a secured registry. If the expected digest is computed from the freshly downloaded file in the same step and compared immediately, the check **proves nothing about file origin**.

This program checks **file bytes only**. It does **not** verify signatures, dependency vulnerabilities, JAR validity, or runtime compatibility. Those gates remain essential.

### 16.1. Why Use Streaming?

JARs, installers, and container layers can be huge. `Files.readAllBytes(path)` allocates memory to load the entire file into an array, risking heap pressure on large files. Using `Files.newInputStream` with a fixed buffer keeps digest memory overhead **virtually independent of artifact size**.

### 16.2. Handle Checksum Mismatches Fail-Closed

If SHA-256 mismatches:

1. Halt the publish/deploy step using that file.
2. Log the path/URI, expected digest, and actual digest in a controlled way.
3. Check for mixed-up platforms, versions, filenames, or signing/post-processing steps.
4. If unexplained, investigate the artifact repository, CI inputs, and possible supply-chain tampering.
5. Re-run verification only after confirming a trusted artifact source.

**Never** “fix” a mismatch by updating the expected digest inside the deploy job to match the file on disk—doing so defeats the check entirely.

## 17. Java 27 Pipeline Troubleshooting Matrix

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| CI cannot find JDK 27 | JDK not installed or wrong resolver/toolchain | Inspect JDK installation, Gradle `javaToolchains`/Maven toolchains |
| Compiler reports `release version 27 not supported` | Actual `javac` is too old | Align JDK 27 and compiler release consistently |
| Gradle daemon fails on JDK 27 | Outdated Gradle or incompatible plugin | Use Gradle 9.8+ as compatible, review plugin matrix |
| Two JARs from same commit have different SHA-256 | Timestamps, file order, random metadata, differing deps/tools | Compare archive entries, manifest, build inputs |
| Maven `outputTimestamp` set yet JARs still differ | Non-deterministic or unsupported plugin | Check plugin versions and generated sources/resources |
| Dependency checksum mismatch | Artifact changed or stale verification metadata | Halt, verify source, review verification metadata |
| CI “auto-updates” lockfile during run | Build step allowed to alter dependency resolution | Isolate lock updates into reviewed PRs |
| `jar --validate` fails | Duplicate entries, invalid paths, multi-release API inconsistency | Fix packaging task; never ignore errors |
| `java -jar` reports `no main manifest attribute` | Manifest lacks `Main-Class` | Configure entry point properly |
| `NoClassDefFoundError` after deploy | Thin JAR missing runtime dependency or module | Check classpath/module path and distribution |
| `UnsupportedClassVersionError` | Runtime JVM older than class-file target | Run Java 27 or rebuild under proper support contract |
| Custom `jlink` image missing module | Incomplete module graph, reflection, or service deps | Check `jdeps`, service loading, and integration tests |
| Container build yields new digest every run | Mutable base tag, unstable OCI metadata/layers | Pin base digest, builder/toolchain; diff manifests/layers |
| Valid attestation signature rejected | Builder/repo/source not on allowlist | Check release policy and subject digest |
| Staging PASS yet production behaves differently | Differing config, secrets, data/schema, or resources | Compare environment contracts, smoke tests, observability |
| Prod deployed wrong artifact | Selected by mutable tag or `latest` filename | Promote via immutable URI + digest |
| Binary rollback fails | New schema/config incompatible with old version | Expand–contract migrations, verify runbook |
| CI secret scan finds token in JAR | Resource/config file packaged by mistake | Strip from artifact, revoke/rotate exposed credential |
| Build passes yet SBOM missing | Generation/metadata binding unconfigured | Generate SBOM for resolved runtime graph |
| CI scan skipped due to provider error | Job skipped or platform error | Mandatory gates must fail closed per policy |

## 18. Exercises and Acceptance Criteria

### 18.1. Exercise A — Building the Same Artifact Twice

1. Pick a Java 27 project with a `jar` task or Maven `package`.
2. Pin commit, JDK distribution, build tool, and dependencies.
3. Enable appropriate reproducible archive/timestamp settings.
4. Clean-build in workspace A and record the JAR's SHA-256.
5. Clean-build independently in workspace B from the **exact same commit** and declared environment.
6. Compare SHA-256 digests, list entries, and diagnose any divergence.

**Acceptance criteria:** both artifacts share the same digest; all critical inputs are documented. If they differ, state the **identifiable root cause** rather than deleting outputs and retrying until luck strikes.

### 18.2. Exercise B — Distinguishing Artifact Provenance

Prepare three files in a test environment:

~~~~text
app-verified.jar       digest H1
app-rebuilt.jar        digest H2
app-tampered.jar       digest H3
~~~~

Only `app-verified.jar` matches the trusted release manifest digest. Test the deploy gate:

- Receiving `H1` proceeds once other policies pass.
- Receiving `H2` differing from `H1` fails despite identical version strings.
- Receiving `H3` fails and emits an alert.

**Acceptance criteria:** verification never auto-updates digests, never skips errors, and never deploys by `latest`.

### 18.3. Exercise C — Running the Real JAR on Java 27

1. Compile classes with `javac --release 27` or an equivalent build task.
2. Verify class-file major version `71`.
3. Validate `jar --validate` and the manifest.
4. Launch the artifact on a Java 27 runtime.
5. Run smoke tests covering the entry point and minimal functionality.
6. If using a thin JAR, verify accompanying classpath dependencies.

**Acceptance criteria:** artifact has valid structure, executes on Java 27, and misses no dependencies.

### 18.4. Exercise D — Rollback Without Rebuilding

1. Deploy version A with digest `H_A` to staging.
2. Deploy version B with digest `H_B` and verify health.
3. Simulate a controlled failure in staging.
4. Roll back to `H_A` using the stored registry artifact **without recompiling**.
5. Verify database/config compatibility and run smoke tests.

**Acceptance criteria:** active version and digest return to `H_A`, no new artifact is built, and an audit record logs the rollback decision.

### 18.5. Self-Assessment Criteria for Production Pipelines

| Criterion | Target Bar |
| --- | --- |
| Commit traceability | Exact commit SHA recorded per artifact |
| Compiler/runtime | JDK 27 and `--release 27` verified |
| Dependency graph | Versions locked/recorded; integrity policy enforced |
| Repeatability | Tested across two builds with digest comparison |
| Security gates | Blocking failures never silently flip to PASS |
| Artifact validation | Structural checks and runnable smoke tests pass |
| Release metadata | SHA-256 and SBOM/provenance evidence per policy |
| Publication | Immutable artifacts with searchable history |
| Promotion | Staging and production use the **same digest** |
| Recovery | Rollback runbook exists; schema/config compatibility tested |

## 19. Java 27 Release Checklist

### Before Build

- [ ] Approved source revision/commit; never build releases from dirty local workspaces.
- [ ] Managed CI runner or build image providing compatible JDK 27.
- [ ] Gradle Wrapper/Maven distribution, plugin versions, and compiler release pinned.
- [ ] Toolchain config pins both **javac** and the actual test JVM.
- [ ] Direct/transitive dependencies version-locked and verified per policy.
- [ ] No secrets or production permissions accessible in untrusted PR jobs.

### After Build and Before Publish

- [ ] Required unit/integration tests, static checks, and security gates PASS.
- [ ] JAR/runtime image/container image built from declared source and toolchain.
- [ ] `jar --validate`, manifest, entry point, and class-file version checked.
- [ ] Artifact smoke-tested on Java 27.
- [ ] Reproducibility tested to the committed level; digest recorded.
- [ ] No secrets, dumps, or sensitive test fixtures inside the artifact.
- [ ] SBOM, provenance, and signatures/attestations bound to exact subject digests.
- [ ] Artifact stored in a registry enforcing immutability and retention.

### Before and After Production Deploy

- [ ] Production deploys the **exact digest** verified in staging, without rebuilding.
- [ ] Source revision, approval, and config revision logged in deployment record.
- [ ] Secrets provisioned at runtime, never embedded in layers/images.
- [ ] Readiness/liveness/startup checks properly configured.
- [ ] Database migrations backed by backward compatibility and rollback policy.
- [ ] Canary/rolling/blue-green configured with thresholds, observation windows, and halt triggers.
- [ ] Prior release retained in registry and rollback procedure tested.
- [ ] Alerts, tracing, and metrics sufficient to diagnose post-release issues.
- [ ] Contacts, runbooks, and release decision audit trails recorded.

## 20. Official Docs and Reference Standards

- [Oracle Java SE 27 — jar](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): `--create`, `--date`, `--validate`, `--describe-module`, and multi-release JARs.
- [Oracle Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compiler `--release`, class-file targets, and core APIs.
- [Oracle Java SE 27 — javap](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): inspecting class-file metadata.
- [Oracle Java SE 27 — jarsigner](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jarsigner.html): signing and verifying signed JARs.
- [Oracle Java SE 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): building runtime images from JPMS modules.
- [Oracle Java SE 27 — jpackage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): app images and native installers.
- [Oracle Java SE 27 — MessageDigest](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/MessageDigest.html): SHA-256 digest API.
- [Oracle Java SE 27 — HexFormat](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HexFormat.html): formatting digests as hexadecimal.
- [Gradle — Java Compatibility](https://docs.gradle.org/current/userguide/compatibility.html): Java 27 supported from Gradle 9.8.0.
- [Gradle — Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html): deterministic order, timestamps, permissions.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved dependency versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums and signatures.
- [Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): `outputTimestamp` and independent verification.
- [Maven Artifact Plugin — compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html): comparing artifacts against a reference build.
- [SLSA — Build Provenance](https://slsa.dev/spec/v1.0/provenance): subject, builder, build definition, and attestation.
- [CycloneDX](https://cyclonedx.org/specification/overview/) and [SPDX](https://spdx.dev/use/specifications/): widely used SBOM standards.

**Conclusion:** A CI/CD pipeline for **Java 27** does not end with a green `gradle build` or `mvn package`. You must pin **source, toolchain, dependencies, and archive metadata**, then **verify the real artifact** via structural checks, runtime smoke tests, digests, and supply-chain evidence. Once a release candidate passes verification, **publish an immutable artifact and deploy that exact digest from staging to production** rather than rebuilding on every deploy. Reproducibility, integrity, provenance, authorization, observability, and rollback are complementary layers: only together do they form a traceable, auditable, and safely recoverable release workflow.
