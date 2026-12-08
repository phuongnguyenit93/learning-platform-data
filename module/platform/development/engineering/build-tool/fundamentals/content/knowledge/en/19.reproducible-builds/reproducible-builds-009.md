# Comparing Checksums and Tracing Why Artifacts Differ

In a build workflow, multiple copies of an artifact can exist from the same source code: a build on a developer's machine, a build on CI, a copy downloaded from a repository, or a copy promoted to a deployment environment. If these files differ in size or do not share the same checksum, the team must determine whether they genuinely differ in content or only in packaging metadata.

A **checksum** is a value computed from a file's contents using a hash algorithm. Comparing checksums tells you whether two files have identical bytes. However, a checksum only detects differences; it does not by itself explain why artifacts differ, who built the artifact, or whether the artifact matches expected source code.

To trace the root cause, combine checksums with source info, build configuration, resolved dependencies, execution environment, and comparison of internal archive structure. This is a key part of reproducibility: identical source, dependencies, and controlled build conditions should yield identical artifact contents.

## 1. What Is a Checksum?

A checksum is a value computed from input data. In software release workflows, cryptographic hash functions such as SHA-256 are commonly used to create a fingerprint for an artifact.

For example, `order-service.jar` might produce a SHA-256 string like:

```text
9a1d...e42c  order-service.jar
```

An actual SHA-256 string is 64 hexadecimal characters long. Changing even a single byte in the file will almost certainly change the hash value.

Checksums have several properties:

- The same input content and the same algorithm produce the same hash value.
- The hash value has a fixed length, independent of file size.
- You cannot practically reverse-engineer original content from a checksum like decrypting ciphertext.
- A tiny change in data typically produces a vastly different hash value.
- With strong cryptographic hashes like SHA-256, finding two different payloads with the same hash is considered practically infeasible in normal verification scenarios.

A checksum is neither encryption nor a digital signature. It is a byte-level content identifier.

## 2. Why Compare Artifact Checksums?

Suppose an application is built on CI and then downloaded onto a deployment host. The team wants to confirm that the received file is the exact file built and published.

```text
Source + Build configuration
             |
             v
        CI build
             |
             v
    order-service.jar -----> SHA-256: H1
             |
             v
        Artifact repository
             |
             v
    Downloaded JAR --------> SHA-256: H2
```

If `H1` equals `H2`, both files have identical byte contents under the chosen algorithm. This catches files modified or corrupted during storage, transfer, or copying.

Cases where checksums are useful:

- Comparing artifacts produced on two build machines.
- Confirming a file downloaded from a repository matches the published file.
- Verifying a file was not altered after moving across environments.
- Detecting differences between artifacts of two commits or two pipelines.
- Confirming a cache or copy step supplied the expected file.
- Recording an artifact's content identifier in a release manifest or release record.

Checksums are especially helpful when proving two files are byte-identical. If hashes differ, the next step is finding which bytes differ and where the change originated.

## 3. Computing Checksums with SHA-256

### 3.1. Linux

Many Linux systems provide `sha256sum`:

```bash
# Compute checksum
sha256sum order-service.jar

# Save checksum to a sidecar file next to the artifact
sha256sum order-service.jar > order-service.jar.sha256

# Verify file against saved checksum
sha256sum -c order-service.jar.sha256
```

If the file has not changed, verification typically prints `OK`. If content differs, it reports `FAILED` or a corresponding status.

### 3.2. macOS

You can use `shasum`:

```bash
shasum -a 256 order-service.jar
shasum -a 256 order-service.jar > order-service.jar.sha256
shasum -a 256 -c order-service.jar.sha256
```

The `-a 256` flag selects SHA-256. Do not rely only on the checksum filename; ensure the algorithm is explicitly specified and matches on both sides.

### 3.3. Windows PowerShell

PowerShell provides `Get-FileHash`:

```powershell
Get-FileHash .\order-service.jar -Algorithm SHA256
```

Output includes `Algorithm`, `Hash`, and `Path` fields. You can compute hashes for two artifacts:

```powershell
$first = Get-FileHash .\build-a\order-service.jar -Algorithm SHA256
$second = Get-FileHash .\build-b\order-service.jar -Algorithm SHA256

$first.Hash -eq $second.Hash
```

`True` indicates both files have the same SHA-256; `False` indicates they differ at the byte level.

### 3.4. Choosing the Right Algorithm

For modern artifact verification, prefer SHA-256 or stronger algorithms supported by your organization. Avoid MD5 or SHA-1 for security verification because they no longer meet modern collision-resistance requirements.

CRC32 or simple checksums can catch some accidental transmission errors, but are unsuitable for verifying artifacts against intentional tampering. When a workflow requires security-meaningful integrity, use cryptographic hashes and a trusted checksum source.

## 4. Interpreting Checksum Comparison Results

Suppose two builds produce:

```text
Build A: 2f3a...9b10
Build B: 2f3a...9b10
```

Both artifacts are byte-identical under SHA-256. You can proceed with using the verified artifact per release workflow.

If the result is:

```text
Build A: 2f3a...9b10
Build B: 81ce...41af
```

The two files differ. You cannot yet conclude source code differs, dependencies differ, or a security issue occurred. The hash only indicates the byte contents are not identical.

Distinguish three cases:

1. **Matching checksums:** both files are byte-identical; this is strong evidence of content uniformity.
2. **Differing checksums, identical extracted contents:** archive metadata may differ, such as timestamps, entry order, compression, or metadata outside file content.
3. **Differing checksums with differing internal entries:** identify which entry changed, then trace the source generating that entry.

A JAR is a ZIP archive. Thus, two JARs can contain identical `.class` files and resources yet differ in bytes due to file modification times stored in ZIP headers or entry ordering. Conversely, two archives with the same entry count and nearly identical sizes can still contain different bytecode.

## 5. Checksums Do Not Prove Artifact Provenance

Suppose a server provides two files:

```text
order-service.jar
order-service.jar.sha256
```

A recipient downloads both files from the same source and computes the hash. If values match, the JAR matches the checksum supplied by that source. However, if the source is compromised and an attacker replaces both the JAR and the checksum file, the check will still pass.

Therefore, distinguish:

| Mechanism | Question Answered | Limitation |
|---|---|---|
| Checksum/hash | Does the file have the same bytes as the reference hash? | Does not prove who created or published the hash |
| Digital signature | Was the content signed by the key matching a trusted certificate/public key? | Requires proper key management and trust chains |
| Build provenance/attestation | Which source, process, and environment produced the artifact? | Requires a trustworthy provenance generation and verification system |
| Reproducible build | Can a byte-equivalent artifact be recreated from controlled inputs? | Requires controlling source, dependencies, and output-affecting environment factors |

When confirming an artifact came from your organization, obtain checksums via an independently authenticated channel or verify digital signatures/attestations. Do not treat a `.sha256` file sitting next to an artifact on an untrusted source as sufficient proof of origin.

## 6. Checksums and JAR Digital Signatures

JARs support content signing via `jarsigner`. Digital signatures verify signed content and signer key identity per trust policy.

Verify signature:

```bash
jarsigner -verify -verbose -certs order-service.jar
```

For meaningful results, inspect signer details, certificates, trust status, and tool warnings. A mathematically valid signature on an archive does not automatically mean the signer is an organization the recipient trusts.

Digital signatures and checksums can be used together:

- SHA-256 compares or confirms file content against a known value.
- Digital signatures verify the file was signed by the corresponding key.
- Provenance adds details about source commit, build workflow, builder, and inputs.

Modifying an entry inside a signed JAR invalidates that entry's signature. Therefore, release workflows typically finish packaging, sign the artifact, and then compute the checksum of the final file for publication. When investigating reproducibility, also compare JARs before the signing step to separate packaging differences from signing differences.

## 7. Verifying the Right Artifacts Before Tracing Causes

First ensure you are comparing the right two files:

- Same artifact type (e.g., both are application JARs, not comparing a JAR against a ZIP distribution).
- Same module and same classifier.
- Same version or same source commit if testing reproducibility.
- All packaging and signing steps completed using the same process.
- Not accidentally comparing an old cached file against a fresh artifact.

Record each file's name, size, creation time, path, and checksum. This prevents accidentally comparing a pre-signed artifact with a post-signed one or mistaking an intermediate task output for the release artifact.

Linux example:

```bash
ls -l build-a/order-service.jar build-b/order-service.jar
sha256sum build-a/order-service.jar build-b/order-service.jar
```

PowerShell example:

```powershell
Get-Item .\build-a\order-service.jar, .\build-b\order-service.jar |
    Select-Object FullName, Length, LastWriteTimeUtc

Get-FileHash .\build-a\order-service.jar, .\build-b\order-service.jar -Algorithm SHA256
```

Filesystem timestamps are not necessarily the timestamps stored inside the archive. Do not use `LastWriteTime` as the sole evidence of when contents were built.

## 8. Tracing Differences Inside a JAR/ZIP

### 8.1. Listing Entries

Use `jar tf` to inspect the entry list:

```bash
jar tf build-a/order-service.jar > entries-a.txt
jar tf build-b/order-service.jar > entries-b.txt
diff -u entries-a.txt entries-b.txt
```

If lists differ, entries were added, removed, or renamed. If lists match, the byte contents of one or more entries may still differ.

### 8.2. Inspecting Sizes and Archive Metadata

With ZIP utilities like `unzip` or `zipinfo`:

```bash
unzip -lv build-a/order-service.jar
unzip -lv build-b/order-service.jar
```

You can observe compressed size, uncompressed size, and entry timestamps. If entry contents appear identical while metadata differs, timestamps or compression method may explain why archive checksums differ.

### 8.3. Extracting and Comparing Every Entry

Extract both JARs into separate directories:

```bash
mkdir extracted-a extracted-b
unzip -q build-a/order-service.jar -d extracted-a
unzip -q build-b/order-service.jar -d extracted-b
diff -ru extracted-a extracted-b
```

If `diff` reports no differences, extracted entries are identical according to the comparison tool. The archives can still differ due to ZIP metadata or how entries were ordered/compressed.

If differences appear, output pinpoints which files differ. Start with small, readable entries like `META-INF/MANIFEST.MF`, properties, JSON, or auto-generated resources. For `.class` files, use bytecode analysis tools or compare compilation outputs to pinpoint the change.

### 8.4. Using Deep Comparison Tools

`diffoscope` can inspect nested archives and surface differences across layers such as ZIP, JAR, manifests, text files, and binaries. When available in your environment:

```bash
diffoscope build-a/order-service.jar build-b/order-service.jar
```

It speeds up locating differing entries. Tool output still needs interpretation alongside build info; a timestamp diff might be packaging noise, whereas a class or resource diff may reflect genuinely different inputs.

## 9. Common Causes of Differing Artifacts

### 9.1. Timestamps in Archives

JARs/ZIPs can store entry modification times. If build A creates a file at 10:00 and build B creates the same file at 11:00, the archives can differ in bytes even when `.class` contents do not change.

Timestamps can originate from:

- Source files or copied file timestamps.
- Creation time of files generated in tasks.
- Timestamps written into ZIP entries.
- Build time embedded in manifests or resources.

For reproducible archives, normalize timestamps instead of using the build machine's current time.

### 9.2. Entry Order in Archives

If files are traversed from a filesystem or unstable collection order, two packaging runs can write entries in different orders. Extracted contents match while archive bytes differ.

Builds should sort archive inputs deterministically. Gradle provides archive reproducibility options; Maven plugins also require configuration and versions supporting reproducible outputs.

### 9.3. Different Dependency Versions or Artifacts

Two machines can resolve different versions if the build uses dynamic versions like `1.+`, `latest.release`, changing metadata, or inconsistent repositories. Dependencies with the same coordinates can also be replaced by different artifacts if an internal repository or cache holds differing content.

Inspect:

- Declared versions vs. actually selected versions.
- Dependency constraints, platforms/BOMs, and resolution rules.
- Dependency lock state.
- Repositories and mirrors used.
- Checksum verification metadata.
- Artifact classifier, variant, and packaging.

### 9.4. Different Build Tool, Plugins, or JDK

Different Gradle/Maven versions, different plugin versions, or different JDKs/compilers can produce different outputs. Compilers can change bytecode, metadata, or how debug information is emitted across versions.

Compare the Wrapper, Maven Wrapper, plugin versions, build-running JDK, Java toolchain, compiler options, and release target. Saying "both use Java 21" is not enough; JDK vendor or patch updates can differ, and plugins can change too.

### 9.5. Embedded Absolute Paths and Environment Info

Generated sources, resources, or debug metadata may record workspace paths:

```text
C:\agent\_work\42\s\src\main\java\...
```

or:

```text
/home/runner/work/order-service/order-service/src/main/java/...
```

If two machines use different workspaces and the compiler/task writes that path into output, `.class` or generated files can differ. Check compiler debug options, source maps, generated metadata, and toolchain path-normalization capabilities.

### 9.6. Time, Timezone, Locale, and Environment Variables

File-generating tasks might use `new Date()`, current time, timezone, locale, or environment variables. For example, a `build-info.properties` file containing:

```properties
build.time=2026-11-13T08:00:00Z
build.host=runner-17
```

Two builds will differ even on identical source. If build time/host info is needed for operations, decide whether to accept non-reproducible artifacts or move that information into provenance/attestations outside the artifact.

Some tools honor the `SOURCE_DATE_EPOCH` environment variable to apply a normalized timestamp, though not every Gradle plugin, Maven plugin, or custom task obeys it automatically. Rely on this variable only when the specific tool supports it and its behavior has been verified.

### 9.7. Generated Files and Processing Order

Tasks generating code, resources, or metadata can yield different outputs if:

- Input data is collected in non-deterministic order.
- Tasks depend on state or leftover files from earlier builds.
- Files are generated from external APIs whose data changes.
- Generator versions differ.
- Tasks read time, hostname, username, or working directory.
- File encoding or line endings differ.

For reproducibility, make inputs complete and explicit, sort data before writing, specify encoding, avoid reading hidden state, and pin generator versions.

### 9.8. Manifests and Release Metadata

Manifests can include `Build-Jdk`, `Implementation-Version`, `Build-Time`, `Created-By`, or plugin-added attributes. If these values change, JARs get different checksums even when `.class` files match.

Compare manifests before suspecting the compiler. If metadata must reflect time or builder identity, store it in separate provenance; if it must live inside the JAR, decide explicitly whether values are normalized.

### 9.9. Artifact Signing

Signing a JAR adds metadata/signatures to the archive. If signing processes or timestamping differ, final files can have different checksums even when pre-signed contents match.

When investigating, compare artifacts before the signing step if possible, then verify the final artifact's signature separately. Never modify a JAR after signing unless re-signing via a valid process.

## 10. Creating Reproducible Archives with Gradle

Gradle provides properties on archive tasks to normalize entry ordering and timestamps.

Groovy DSL example:

```groovy
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Kotlin DSL example:

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Meaning of these two settings:

- `preserveFileTimestamps = false`: do not preserve original input file timestamps in the archive in a way that varies across builds.
- `reproducibleFileOrder = true`: sort entries deterministically during packaging.

Modern archive tasks may already use reproducible defaults depending on Gradle version and task. Explicit declaration makes policy visible and consistent, though you must check whether custom plugins/tasks respect those properties.

These two properties normalize only part of packaging. If tasks already generated files with differing contents or resolved different dependencies, the archive will still differ. Fix input sources and file-generating tasks too.

## 11. Creating Reproducible Archives with Maven

Maven Archiver and packaging plugins support the `project.build.outputTimestamp` property to normalize timestamps in archives.

Example in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</build>
```

The timestamp in the example is fixed. In real workflows, teams can derive a stable timestamp from the source revision if plugins and workflow are configured to support it. Do not use each build's current time if byte-for-byte reproducibility is the goal.

For greater stability, pin Maven plugin versions and check other plugins that also create archives or generated resources. `project.build.outputTimestamp` does not automatically normalize every file produced by arbitrary plugins.

## 12. Controlling Dependencies So Two Builds Use the Same Inputs

### 12.1. Using Explicit Versions

Avoid declaring dependencies with dynamic versions in builds needing reproducibility:

```groovy
// Can change over time
implementation 'com.example:client:1.+'

// Explicit version
implementation 'com.example:client:1.4.2'
```

Explicit versions make requirements clearer, yet a repository can still return different artifact content if an artifact is replaced. Therefore, combine with checksum verification when high integrity is needed.

### 12.2. Dependency Locking

Gradle dependency locking records selected versions for locked configurations. This prevents future builds from picking new versions merely because repository metadata changed.

Locking answers "which version was resolved?". It does not verify that the downloaded JAR has the same bytes as before. To check artifact content, use dependency verification.

### 12.3. Dependency Verification

Gradle dependency verification verifies checksums or signatures of downloaded dependencies. Generate an initial metadata file with:

```bash
./gradlew --write-verification-metadata sha256 build
```

Gradle records verification data for artifacts resolved during the run. The file typically lives at:

```text
gradle/verification-metadata.xml
```

Teams must review generated metadata, confirm checksums/signatures come from trusted sources, and commit the file. When later builds resolve dependencies, Gradle checks artifacts against trusted metadata.

Do not blindly trust every checksum recorded during a build if the repository source or build machine has not been verified. If an artifact was tampered with before metadata generation, new checksums would only record unwanted content.

### 12.4. Differences Between Locking and Verification

| Mechanism | Controls | Does Not Solve By Itself |
|---|---|---|
| Version Catalog | Where aliases and versions are declared | Does not lock downloaded artifact content |
| Platform/BOM/constraints | Compatible or constrained versions in the graph | Does not verify artifact checksums |
| Dependency locking | Selected versions in configurations | Does not prove JAR content is valid |
| Dependency verification | Checksums/signatures of resolved artifacts | Does not select versions or prove build source |
| Reproducible build | Ability to recreate identical output from controlled inputs | Does not prove builder or publishing source is trustworthy |

These mechanisms complement one another. A build can use catalogs, BOMs, locking, and verification together.

## 13. Collecting Environmental Info When Two Artifacts Differ

When two build machines produce different checksums, capture each build's inputs before changing configuration.

Information to compare:

| Group | Information to Record |
|---|---|
| Source | Git commit, branch/tag, working tree state, generated source, and submodules |
| Build tool | Gradle Wrapper or Maven Wrapper version |
| Build runtime | JDK version, vendor, JVM options |
| Toolchain/compiler | Java toolchain, compiler release/options, annotation processors |
| Plugins | Gradle/Maven plugin versions and packaging plugins |
| Dependencies | Version graph, lockfile, repositories, checksum verification metadata |
| Operating system | OS, CPU architecture, filesystem, and path differences |
| Locale/time | Timezone, locale, encoding, line endings, and relevant environment variables |
| Build command | Tasks/phases, profiles, project properties, and passed arguments |
| Output | Path, size, checksum, and pre/post-signing state |

Basic commands:

```bash
# Commit and source status
git rev-parse HEAD
git status --short

# Gradle and JVM running Gradle
./gradlew --version

# Maven and JVM running Maven
./mvnw --version

# Default Java runtime in shell
java -version
```

Two machines can share the same commit while having different working trees due to uncommitted files, generated sources, or files produced by local scripts. Thus `git status --short` is essential, not just `git rev-parse HEAD`.

## 14. Investigation Process for Differing Artifact Checksums

Follow this sequential workflow to avoid changing multiple variables at once.

### Step 1: Confirm the Right Two Artifacts

Record path, size, artifact type, version, classifier, and signing state. Confirm both were built from the same commit if checking reproducibility.

### Step 2: Recompute SHA-256

Compute checksums on both files with the same tool/algorithm. If checksums match, the initially observed difference may have come from mixing up files or comparison tools. If they differ, proceed.

### Step 3: Check Source and Build Configuration

Compare Git commit, working tree, Wrapper, JDK, toolchain, plugin versions, project properties, build profiles, and dependency locks. Confirm repositories and dependency metadata did not change.

### Step 4: Inspect Archive Structure

List entries with `jar tf` and check timestamps/sizes with `unzip -lv` or an equivalent ZIP tool. If entry order or timestamps differ, inspect reproducible archive settings.

### Step 5: Extract and Locate Differing Entries

Extract both artifacts into separate directories and compare recursively. If only the manifest or metadata differs, locate the task/plugin generating that metadata. If `.class` files differ, inspect compiler, toolchain, annotation processors, compiler options, and generated source. If dependency JARs differ, inspect the dependency graph and repositories.

### Step 6: Trace Back to the Entry's Producer

For each differing entry, identify which task created or copied it. Inspect inputs, outputs, time, environment variables, locale, workspace paths, and external system data. Fix the earliest point of divergence rather than patching the final archive file.

### Step 7: Normalize and Rebuild

Fix root causes such as timestamps, file ordering, dependency versions, generators, or environment variables. Run two clean builds with identical inputs in two independent environments.

### Step 8: Re-Verify and Save Evidence

Compare SHA-256 again, and save commit, build command, toolchain, dependency lock/verification metadata, and artifact checksums. For releases, verify signatures and provenance per organizational policy.

## 15. Example Investigation of a JAR Checksum Mismatch

Suppose CI A and CI B both build commit `abc123` and produce `order-service.jar`. Results:

```text
CI A: SHA-256 = 8f0a...a120
CI B: SHA-256 = b713...d941
```

The team confirms both working trees are clean, and Wrapper and JDK match. Next, list entries:

```bash
jar tf ci-a/order-service.jar > entries-a.txt
jar tf ci-b/order-service.jar > entries-b.txt
diff -u entries-a.txt entries-b.txt
```

Entry lists are identical. Next, inspect ZIP metadata:

```bash
unzip -lv ci-a/order-service.jar
unzip -lv ci-b/order-service.jar
```

Entry timestamps differ across many entries. Extract both archives and compare contents:

```bash
mkdir a b
unzip -q ci-a/order-service.jar -d a
unzip -q ci-b/order-service.jar -d b
diff -ru a b
```

No entry content differences appear. This shows the cause likely lies in archive metadata. The team normalizes timestamps and entry order in the archive task, rebuilds from identical source, and recomputes checksums.

If checksums still differ afterward and `diff -ru` points to `META-INF/MANIFEST.MF`, the team looks for manifest attributes generated from build time, hostname, or plugin version. If the differing entry is a `.class` file, they inspect compiler and generated source instead of assuming ZIP timestamps.

This example shows that checksums detect mismatches, archive comparison isolates them, and tracing the entry producer explains the cause.

## 16. Distinguishing Harmless Differences from Meaningful Differences

Not every byte difference carries the same risk level.

| Difference Type | Example | How to Evaluate |
|---|---|---|
| Archive metadata | ZIP timestamps, entry order, compression metadata | May not affect behavior, yet changes checksums and breaks byte reproducibility |
| Build metadata | Build time, hostname, `Created-By` | Determine whether intentional or unintended environment leakage |
| Resources | Properties, JSON, templates, service descriptors | Can alter runtime configuration or behavior |
| Bytecode | Differing `.class` files | Inspect compiler, source, generated code, and dependency APIs |
| Dependencies | Differing library JARs or versions | Can change behavior, APIs, security, and runtime |
| Signatures | Differing signature entries or signing timestamps | Verify signer, signature status, and signing process |

If two archives extract identically while having different checksums, they are not byte-identical. If release requirements demand byte-for-byte reproducibility, metadata differences remain an issue to fix. If the goal is only functional equivalence, the team may judge archive metadata differences as non-behavioral, backed by clear evidence and policy.

Do not ignore differences in `.class` files or resources simply because tests pass. Tests may not cover affected code paths, and a different dependency can introduce vulnerabilities or untested behavioral changes.

## 17. Checksums in Release and Storage Workflows

A release pipeline can perform these steps:

```text
Checkout exact source revision
          |
          v
Build with pinned toolchain/dependencies
          |
          v
Package reproducible artifact
          |
          v
Run tests and inspect artifact
          |
          v
Sign final artifact (if required)
          |
          v
Calculate SHA-256 of final file
          |
          v
Publish artifact + checksum + provenance
```

The checksum must be computed on the exact final file recipients download. If a JAR is signed after computing the checksum, signing alters the file and the earlier checksum no longer represents the final artifact.

Store alongside the release:

- Artifact name and version.
- SHA-256 of the final file.
- Source commit or tag.
- Build tool/Wrapper and JDK/toolchain.
- Relevant dependency lock and verification metadata.
- Signer/signature details if applicable.
- Build provenance or pipeline run ID.

When recipients download the artifact, they compute the hash and compare it against the value provided via a trusted channel. If signed, they verify the signature against the organization's trust policy.

## 18. Common Mistakes

- **Assuming differing checksums always mean differing source code.** Timestamps, entry order, or manifests can make archives differ at the byte level.
- **Assuming matching checksums prove an artifact is safe.** It only proves it matches a reference hash; the reference source must be trusted.
- **Using MD5/SHA-1 for new verification requirements.** Prefer SHA-256 or stronger organization-approved algorithms.
- **Comparing only file sizes.** Two files of identical size can still have different contents.
- **Inspecting only entry names.** Identical entry lists do not mean internal bytes are identical.
- **Ignoring dependency metadata.** Same source with differently resolved dependencies produces different artifacts.
- **Checking only the Wrapper while forgetting JDK and plugins.** Fixed build tool versions do not mean compiler and plugins are identical.
- **Using current time in generated resources.** Output changes on every build.
- **Computing checksums before signing and publishing them for the signed file.** Hashes will no longer match the final artifact.
- **Treating all metadata differences as harmless.** Define whether the goal is byte reproducibility or functional equivalence and evaluate accordingly.
- **Trusting checksums downloaded from the same unverified source.** If the source is compromised, both artifact and checksum can be swapped.

## 19. Applied Exercise

A Gradle project builds the same commit on two runners. Both `application.jar` files have identical sizes yet different SHA-256 checksums.

Draft an investigation plan:

1. Which details must be confirmed to ensure you are comparing the same artifact and same source revision?
2. Which commands compute SHA-256 on Linux, macOS, and Windows?
3. Why is a differing checksum insufficient to conclude bytecode differs?
4. How do you use `jar tf` and which ZIP tools compare entry lists, timestamps, and sizes?
5. If extracting both JARs gives identical contents, which archive factors could cause differing checksums?
6. If `META-INF/MANIFEST.MF` differs, which embedded details should you look for?
7. If a `.class` file differs, how should you check the compiler, JDK, toolchain, and generated source?
8. Which properties does Gradle use to normalize archive timestamps and ordering?
9. Which property does Maven use to set a stable output timestamp?
10. How do dependency locking and dependency verification differ?
11. Why do checksums not replace digital signatures or build provenance?
12. At what point should checksums be computed if artifacts are signed before release?

Practice by building the same source twice, computing checksums, listing JAR entries, and extracting to compare. Then vary timestamps or add a generated file containing the current time to observe checksums change. Normalize inputs, rebuild, and check whether both artifacts produce matching checksums.

## 20. Principles for Maintaining Reproducibility

- Use an explicit source revision and build from a clean working tree.
- Pin Gradle/Maven Wrapper, plugin versions, JDK, and compiler/toolchain.
- Manage dependency versions with explicit versions, platforms/BOMs, and dependency locking when appropriate.
- Verify dependency checksums or signatures from trusted sources.
- Normalize timestamps and entry order in archives.
- Avoid embedding current time, hostname, username, workspace paths, or uncontrolled environment variables in output.
- Sort input collections and specify encoding/line endings when generating files.
- Compare artifacts at both the archive level and entry-content level.
- Isolate differences from packaging, compiler, dependencies, and signing to trace the exact source.
- Compute checksums after the final step that modifies the artifact and store the value with release metadata.
- Use digital signatures and provenance when confirming artifact origin is required.

Checksums answer whether two artifacts are byte-identical. When they differ, inspecting archive structure, comparing individual entries, and cross-checking build inputs reveals whether the divergence came from timestamps, metadata, dependencies, compiler, or environment. Combining these steps helps teams safeguard artifact integrity and move toward a reproducible build process.
