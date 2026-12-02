# Distinguishing Dependency Locking From File Content Verification

## 1. Why Is Dependency Locking Not Enough to Protect the Supply Chain?

A Maven dependency is typically identified by GAV coordinates: `groupId`, `artifactId`, and `version`. Build tools use those coordinates along with repository metadata to locate POMs, JARs, and related artifacts. When teams want reproducible builds, they commonly pin versions or record the resolved dependency graph in a lockfile.

Dependency locking answers the question: **which module versions should the build use?** It helps prevent the dependency graph from changing automatically when a new version appears in a repository, a version range resolves differently, or a transitive dependency shifts.

However, dependency locking does not by itself answer the question: **are the bytes the build just downloaded actually the content that was inspected and approved?** If a JAR at the same GAV coordinates is replaced, a lockfile that only records versions can still allow the build to consume the new file. The coordinates did not change, yet the content did.

Protecting dependencies requires combining different mechanisms:

- **Dependency version/lock:** fixes the resolved module versions and graph.
- **Checksum verification:** computes a hash of the downloaded file and compares it against a trusted expected value.
- **Signature verification:** verifies the file was signed by a publishing key trusted by the organization.
- **Provenance/attestation:** provides evidence of the source, builder, workflow, and process that produced the artifact.

These mechanisms complement one another. Lockfiles do not replace checksums; checksums do not prove publisher identity; signatures do not prove source code is safe; provenance does not replace testing and dependency review.

In the Maven Central artifact management module, learners need to understand this distinction to control direct libraries, transitive dependencies, Maven/Gradle plugins, and artifacts downloaded in CI/CD.

After this lesson, learners can:

1. Distinguish version locking from byte-level integrity checks.
2. Explain why the same GAV can return different content if a repository or metadata is altered.
3. Configure Gradle dependency locking and dependency verification for their intended purposes.
4. Use Maven version management, dependency trees, and checksum policies without confusing them with lockfiles or checksum pinning.
5. Verify checksums and signatures from trusted sources.
6. Manage verification metadata changes through review.
7. Design pipelines that halt builds when dependencies have the wrong version or content.

## 2. Distinguishing Four Control Layers

| Mechanism | Bound data | Can detect | Cannot automatically detect |
| --- | --- | --- | --- |
| Version declaration / BOM | Declared or managed versions | Version ranges, dynamic versions, or conflicting versions if appropriate rules exist | A JAR with different bytes at the exact same GAV |
| Dependency lock | Resolved module versions, usually including transitive dependencies | Resolution graph changing outside the lock state | JAR/POM files whose content was replaced at the same version |
| Checksum verification | Hash of each artifact/metadata file | Downloaded bytes differing from expected hash | Who the real publisher is if hashes were fetched from an untrusted source |
| Signature verification | Signatures and trusted public keys | Files not matching the signature or signatures from untrusted keys | Quality, safety, or correct behavior of signed code |

A pipeline may use a lockfile without verifying checksums. In that case, it can resolve the exact version yet receive a tampered binary. Conversely, a pipeline with checksums but no version locking may download a new version with valid signatures/hashes even though the team has not reviewed the dependency graph change.

### 2.1. Example: Same GAV With Different Content

Suppose a project declares:

```text
com.example:report-core:1.4.0
```

The first build downloads a JAR with SHA-256:

```text
6b9f...a210
```

Later, a misconfigured mirror or repository returns a different JAR at the same path:

```text
com/example/report-core/1.4.0/report-core-1.4.0.jar
```

The new JAR has SHA-256:

```text
bd31...8c42
```

If the lock only records com.example:report-core:1.4.0, the version still matches and the lock has no information to tell the two byte sequences apart. Checksum verification with expected hash 6b9f...a210 detects the mismatch and fails the build.

If an attacker can replace both the JAR and the checksum file served from the same repository, that checksum comparison can still pass. When signatures are available, consumers must also verify signatures against independently authenticated public keys/fingerprints.

## 3. Version Management and Dependency Locking

### 3.1. Pinning Direct Versions

Declaring explicit versions helps reduce unexpected changes:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Explicit version declarations tell the project which module version it wants. Yet declaring direct versions alone does not guarantee the entire dependency graph is fixed: transitive dependencies may have their own versions, version ranges, or conflicts resolved according to build tool rules.

### 3.2. BOM and dependencyManagement

A BOM centralizes version management for a group of dependencies:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>6.2.3</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Projects can declare BOM-managed dependencies without repeating the version on each dependency. BOMs help align versions along a release train and make update diffs easier to review.

However, a BOM is version-management metadata, not a list of hashes for every JAR. If artifact content is replaced at the same coordinates, a BOM cannot detect it. A BOM also manages only the modules it covers; remaining dependencies in the dependency tree still need inspection.

### 3.3. Dependency Locking in Gradle

Gradle dependency locking stores resolved versions for configurations that have locking enabled. Lock state is typically stored in `gradle.lockfile` and should be committed to source control.

Kotlin DSL example:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Create or update lock state by resolving the configurations to lock:

```bash
./gradlew dependencies --write-locks
```

Abbreviated example of a `gradle.lockfile`:

```text
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath
org.slf4j:slf4j-api:2.0.16=compileClasspath,runtimeClasspath
```

The lockfile records resolved modules and versions, usually including transitive dependencies. When a subsequent build resolves a version or dependency graph differing from the lock state, Gradle can fail instead of silently altering the graph.

Dependency locking is especially useful when a project uses dynamic versions such as 1.+ or version ranges. However, locking should not be used to treat changing dependencies such as -SNAPSHOT as immutable. Gradle warns that changing versions can keep identical coordinates while changing content; snapshots require a separate strategy.

Scope note: `dependencyLocking { lockAllConfigurations() }` locks project configurations, but does not automatically lock `buildscript.classpath`. If a build uses script plugins via a buildscript block and needs to lock those dependencies, configure it separately:

```kotlin
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
```

Plugins declared via `plugins { }` still require version and download-source control; do not assume the application runtime lock state covers all code executing in the build.

### 3.4. Controlled Lock State Updates

When upgrading versions, produce a clear diff:

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

Then:

1. Inspect changes in gradle.lockfile.
2. Identify which direct and transitive dependencies changed.
3. Read release notes/changelogs and verify compatibility.
4. Run tests, static analysis, and integration tests.
5. Update checksum/signature metadata in a separate step.
6. Review lockfile and verification metadata alongside dependency changes.

Do not accept a new lockfile simply because a Gradle command generated it. A lockfile proves which versions were resolved during the update; reviewers still need to confirm the new versions are approved for use.

### 3.5. Maven Version and Dependency Graph Management

Maven uses versions in the POM, `dependencyManagement`, parent POMs, and BOMs to manage dependencies. The dependency plugin can inspect the actual graph:

```bash
mvn dependency:tree
mvn dependency:tree -Dverbose
mvn help:effective-pom
```

dependency:tree shows the versions resolved by Maven and transitive dependency paths. help:effective-pom shows the result after applying parents, properties, and dependency management.

For releases, prefer explicit versions and avoid version ranges/dynamic versions without a clear reason. The Maven Enforcer Plugin can apply rules such as forbidding unspecified dependency versions or enforcing dependency convergence.

Maven dependencyManagement and BOMs help manage versions; dependency:tree output is evidence of the resolved graph. They are not hash pinning for artifact contents. Maven core does not use gradle.lockfile or verification-metadata.xml as dependency verification formats; if an organization uses external plugins/extensions for locking or verification, those mechanisms must be managed and reviewed as distinct build components.

## 4. Checksum Verification: Verifying Downloaded Bytes

### 4.1. What Is a Checksum?

A checksum is a hash value computed from the bytes of a file. With SHA-256, changing even a single byte of a JAR almost certainly changes the hash.

A checksum answers the question: **does the current file match the file represented by the expected hash?**

A checksum does not directly answer:

- Who created the artifact?
- Was the artifact built from reviewed source code?
- Is the dependency safe or free of vulnerabilities?
- Was the expected hash obtained from a trusted source?

For critical dependencies, obtain the expected hash from an independent trusted source, such as an official release page, a signed release manifest, or verification metadata reviewed and committed by the organization. Hashes downloaded simultaneously from the same repository can detect transmission errors, but are not sufficient against a fully compromised repository.

### 4.2. Computing the Hash of a JAR

Linux:

```bash
sha256sum report-core-1.4.0.jar
```

macOS:

```bash
shasum -a 256 report-core-1.4.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.4.0.jar -Algorithm SHA256
```

Compare the value against the verified hash. Do not compare only two hashes downloaded from the same repository if the goal is anti-tampering verification.

### 4.3. Scope of Files Requiring Verification

A module can download multiple files:

- POM or Gradle Module Metadata.
- Main JAR.
- Sources JAR and Javadoc JAR.
- Native artifacts or platform-specific classifiers.
- Plugin markers/metadata and plugin JARs.
- Parent POMs, BOMs, and transitive dependencies.

Verifying only the main JAR is insufficient if the build also downloads plugins or metadata capable of altering the dependency graph. Gradle dependency verification can check both artifacts and metadata files; keep verify-metadata enabled unless there is an evaluated reason not to.

## 5. Gradle Dependency Verification

Gradle has its own dependency verification mechanism using `gradle/verification-metadata.xml`. This mechanism verifies artifact and metadata contents when Gradle downloads dependencies/plugins.

### 5.1. Generating Initial Metadata

You can generate SHA-256 checksums for resolved dependencies:

```bash
./gradlew --write-verification-metadata sha256
```

If artifacts have PGP signatures and the team has determined how to trust public keys, both checksums and signatures can be generated:

```bash
./gradlew --write-verification-metadata sha256,pgp
```

Gradle writes data to:

```text
gradle/verification-metadata.xml
```

When this file exists, Gradle enables dependency verification in builds. Artifacts or metadata without valid entries will fail verification under the default strict mode.

Dependency verification protects artifacts Gradle downloads from repositories. It does not automatically verify JARs produced by the project being built; internal artifacts still need tests, checksums, signing, and provenance in their own release pipeline.

### 5.2. Verification Metadata Example

Abbreviated example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<verification-metadata
    xmlns="https://schema.gradle.org/dependency-verification">
  <configuration>
    <verify-metadata>true</verify-metadata>
    <verify-signatures>true</verify-signatures>
  </configuration>
  <components>
    <component group="com.example" name="report-core" version="1.4.0">
      <artifact name="report-core-1.4.0.jar">
        <sha256 value="REPLACE_WITH_REVIEWED_SHA256"/>
        <pgp value="FULL_TRUSTED_KEY_FINGERPRINT"/>
      </artifact>
      <artifact name="report-core-1.4.0.pom">
        <sha256 value="REPLACE_WITH_REVIEWED_POM_SHA256"/>
      </artifact>
    </component>
  </components>
</verification-metadata>
```

The values in this example are placeholders and not for direct use. Real values must be generated from verified artifacts, then reviewed and committed to the metadata file.

Gradle can verify .asc PGP signatures and checksums. Even when a signature is valid, the public key must still be in the trusted keys list. A valid signature from an unverified key does not automatically make an artifact trustworthy.

### 5.3. Verifying Metadata Also Matters

POM and Gradle Module Metadata can declare transitive dependencies, version constraints, variants, and repository information. If an attacker alters metadata, they can cause the build to download additional unintended dependencies even without modifying the direct JAR.

Therefore, keep:

```xml
<verify-metadata>true</verify-metadata>
```

When metadata verification is disabled, the build may fail to detect altered POM or .module files. Disable it only with a specific risk assessment and compensating controls.

### 5.4. Bootstrapping Is Not a Security Review

The --write-verification-metadata command pulls data from whatever artifacts the repository currently returns. If the repository was compromised prior to bootstrapping, Gradle may write hashes of malicious artifacts into metadata.

After generating the file:

1. Review the entire diff.
2. Check hash sources, signatures, and fingerprints of critical dependencies.
3. Cross-check against release pages or official upstream channels.
4. Inspect entries carrying origin Generated by Gradle.
5. Do not automatically mark entries as verified without independent checks.
6. Commit metadata and keyrings alongside reviewed dependency changes.

Bootstrapping produces a quick draft; it does not confirm artifact provenance.

### 5.5. SNAPSHOT and Changing Dependencies

SNAPSHOTs can change bytes while the GAV stays the same. If verification metadata holds an old checksum, the build will fail when a new snapshot is downloaded. This is the intended behavior: the team must decide to accept the new snapshot and update metadata after review, or use a separate trust mechanism for controlled internal repositories.

Do not use lockfiles as a way to make SNAPSHOTs immutable. For production releases, prefer explicit versions, reviewed checksums, and signatures.

## 6. Maven Checksum Policy and Manual Verification

### 6.1. Repository Checksum Policy

Maven repositories can provide checksum files alongside artifacts. Maven checksumPolicy controls how Maven reacts when checksums are missing or mismatched:

- fail: halt the build when checksum verification fails.
- warn: warn and continue.
- ignore: ignore checksum errors.

In Maven 3, the default is typically warn; Maven 4 sets the default to fail. For consistent behavior across environments, declare it explicitly:

```xml
<repositories>
  <repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
    <releases>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

Maven's checksum policy checks checksums provided by the repository. It is not equivalent to a lock/hash pin independently verified by the team and committed to source control. If an attacker replaces both the artifact and checksum on the same repository, checksum policy alone does not prove the publisher.

### 6.2. Downloading and Verifying a Specific Artifact

You can download an artifact, checksum, and signature:

```bash
curl --fail --location --output report-core-1.4.0.jar \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

curl --fail --location --output report-core-1.4.0.jar.asc \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar.asc

sha256sum report-core-1.4.0.jar
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

The example uses hypothetical coordinates. After GPG verifies the signature, compare the public key's fingerprint against the fingerprint published through an independent channel. Good signature only proves the signature matches the key being used; it does not prove the key belongs to the right publisher unless the fingerprint is authenticated.

### 6.3. Maven Dependency Tree Is Version Evidence, Not File Integrity

The command:

```bash
mvn dependency:tree -Dverbose
```

shows resolved dependencies and versions. Its output can be saved in CI release records to compare builds. However, this output does not contain byte hashes of individual artifacts, so it cannot replace checksum verification.

To check contents, artifacts must be downloaded or checked with additional verification mechanisms suitable for Maven builds. Do not confuse dependency convergence or exact versions with integrity checks.

## 7. Digital Signatures and Public Key Trust

### 7.1. What Does a Signature Prove?

Publishers use private keys to sign artifacts or artifact digests. Consumers use public keys to verify signatures. If the file changes after signing, verification fails.

A signature confirms the artifact was signed with the private key corresponding to the public key. To conclude it is the expected publisher's key, consumers must verify the fingerprint and key publishing source.

### 7.2. Checking Fingerprints

Example with GnuPG:

```bash
gpg --fingerprint KEY_ID
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

Compare the full fingerprint against information published by the publisher via its official website, release documentation, or an authenticated independent channel. Do not rely solely on UID names, email addresses, or short key IDs.

### 7.3. Signatures Are Not Proof of Safe Code

A maintainer can sign an artifact that has bugs or malicious code. A signature only binds content to a signing key. It does not confirm:

- Source code was reviewed.
- The build process was not compromised.
- Transitive dependencies have no vulnerabilities.
- The artifact contains no unwanted behavior.

To increase confidence, combine signatures with provenance/attestations, source review, CI isolation, dependency scanning, and consumer tests.

## 8. Comparing Lock, Checksum, Signature, and Provenance in Practice

| Scenario | Lock | Checksum | Signature | Provenance |
| --- | --- | --- | --- | --- |
| Dependency range resolves to a new version | Can detect when lock state changes | Does not detect automatically if new hash is accepted | Does not detect automatically if new artifact is validly signed | Can describe corresponding build/source |
| JAR bytes replaced while GAV stays the same | No | Yes, if expected hash is trusted | Yes, if signature and key are verified | Can help trace the legitimate artifact |
| Attacker replaces JAR and checksum on same repository | No | Possibly not | Yes, if attacker lacks the trusted private key | Can detect divergence from build attestation |
| Artifact signed with an unknown key | No | Hash could still match | Yes, if trust policy requires approved keys | Can link builder/source |
| Artifact signed with a legitimate key yet contains a vulnerability | No | No | No | Provenance does not automatically prove safety |
| POM altered to add a malicious dependency | Not necessarily | Yes, if metadata files are hash-pinned | Yes, if POM has a trusted signature | Can record metadata/build inputs |
| Build uses a different plugin version | Lock/build plugin resolution can detect if covered | Can verify plugin bytes | Can verify plugin publisher | Can record workflow/toolchain |

For example, when report-core:1.4.0 keeps the same GAV yet its SHA-256 changes, the pipeline must halt and investigate. Do not automatically update checksum metadata just to turn the build green. First verify the artifact source, repository, signature, and release record; update expected values only when the change is intentional and approved.

## 9. Safe Dependency Change Workflow

A dependency-upgrade pull request should update version locks and verification metadata within the same reviewed change, while evaluating each file against its own purpose.

Suggested workflow:

1. Select the new version and read release notes/changelogs.
2. Check GAV, repository, and transitive dependencies.
3. Resolve the new graph in a clean environment.
4. Update Gradle lock state or Maven versions/BOM.
5. Download new artifacts and verify checksums from trusted sources.
6. Verify signatures and fingerprints if upstream publishes .asc files.
7. Update verification-metadata.xml with reviewed values.
8. Run tests, static analysis, and vulnerability/license scans.
9. Review diffs of lockfiles, verification metadata, POM/BOM, and dependency tree.
10. Commit changes along with the upgrade rationale and verification source.

### 9.1. When a Checksum Changes Unexpectedly

Do not immediately run bootstrap to accept the new hash. First:

- Halt pipelines consuming the artifact.
- Verify the URL, repository mirror, and GAV.
- Download the artifact from the official source or an independent repository.
- Compute hashes repeatedly on a clean download.
- Check the signature and fingerprint.
- Compare against the release manifest/provenance if available.
- Notify maintainers/repository operators if content tampering is suspected.

If the same release version on Maven Central returns different content than the verified copy, treat it as a supply chain incident requiring investigation. Do not overwrite hash pins to silence the alert.

### 9.2. When Signatures Change or Keys Rotate

Publishers may change signing keys due to rotation, expiration, or a security incident. When that happens:

1. Verify the key rotation announcement from an official channel.
2. Authenticate the new key fingerprint through an independent channel.
3. Check the effective date and status of the old key.
4. Review changes to trusted-keys/keyring.
5. Re-verify the artifact's signature.
6. Keep an audit record explaining why the trust anchor changed.

Do not add a new public key merely because the build reports an untrusted key. That is a signal to investigate, not an instruction to trust automatically.

## 10. Integrating Into CI/CD

### 10.1. Gradle Pipeline

A Gradle pipeline can run:

```bash
./gradlew --dependency-verification strict check
```

Lock state must be committed and configured for resolved configurations. Verification metadata must also be committed. When a verification failure occurs, CI should stop the build and save reports for investigation.

Do not set lenient or off in release pipelines just to bypass errors. If temporary investigation is needed in a development environment, document the exception and never use those outputs for release.

### 10.2. Maven Pipeline

Maven can run:

```bash
mvn -B -C clean verify
mvn -B dependency:tree -Dverbose
```

Depending on the Maven version, -C enables strict checksum policy when downloading artifacts. Also explicitly configure checksumPolicy fail for repositories used by the build.

Note: Maven's checksum policy still relies on checksums provided by the repository. For critical dependencies, supplement it with signature verification and/or an independently verified hash-pinning workflow.

### 10.3. Both Build Tools Need Plugin Protection

Plugins are code running on build machines and can execute tasks/scripts. Therefore:

- Declare explicit versions for Maven plugins and Gradle plugins.
- Control plugin repository sources.
- Verify plugin checksums/signatures where supported.
- Pin the Maven Wrapper distribution checksum and Gradle Wrapper distribution checksum.
- Restrict token/signing key privileges of build jobs.
- Isolate untrusted pull requests from release credentials.

Locking runtime libraries while ignoring build plugins leaves an open path for code execution in CI.

## 11. Common Errors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Lockfile unchanged yet JAR has a different hash | Lock records only versions, not bytes | Enable checksum/signature verification |
| Build changes transitive dependencies | Graph unlocked or dynamic versions exist | Generate/check lock state, pin versions/BOM |
| Gradle reports missing verification metadata | New dependency or artifact lacks an entry | Verify artifact first, then update metadata |
| Gradle reports checksum mismatch | File changed, corrupted cache, different repository served a different binary, or compromise | Halt build, check source/hash/signature before trusting |
| Gradle reports untrusted PGP key | Signature is valid yet key is not trusted | Verify fingerprint independently before adding trusted key |
| Maven only warns on checksums | Maven 3 may default to warn | Set checksumPolicy fail or use strict checksum option |
| Repository checksum passes yet mirror is suspected | Artifact and checksum may have been replaced together | Verify hash/signature from an independent source |
| SNAPSHOT verification fails | Content at the same GAV changed | Use a separate snapshot policy; do not relax strict verification for releases |
| Plugins remain unverified | Plugins sit outside configured lock/verification scope | Cover plugins/buildscript and wrapper distributions |

## 12. Dependency Protection Checklist

### Versions and Dependency Graph

- [ ] Direct versions are declared explicitly.
- [ ] Transitive dependencies have been inspected.
- [ ] Dynamic versions/ranges have documented justification and policy.
- [ ] Gradle lock state covers required configurations.
- [ ] Maven BOM/dependencyManagement is reviewed.
- [ ] Dependency tree is archived in CI release records.
- [ ] SNAPSHOT/changing dependencies are not used outside permitted environments.

### File Content

- [ ] Checksums are computed from the exact downloaded artifacts.
- [ ] Expected hashes originate from trusted sources.
- [ ] POM/Gradle Module Metadata are verified whenever possible.
- [ ] Gradle verification metadata is reviewed and committed.
- [ ] Maven checksum policy is not set to ignore.
- [ ] Checksum mismatches fail CI.

### Identity and Provenance

- [ ] Signatures are verified with appropriate public keys.
- [ ] Fingerprints are authenticated via an independent channel.
- [ ] Key rotations have approval/audit records.
- [ ] Build plugins and wrapper distributions are controlled.
- [ ] Source commit, workflow, builder, and artifact are linked in provenance.
- [ ] New keys/hashes from bootstrapping are never trusted automatically.

## 13. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Lockfile Does Not Detect Byte Changes

A Gradle project has gradle.lockfile locking com.example:report-core:1.4.0. The repository returns a new JAR at the same GAV. Explain why the build can still resolve that version, and how to add checksum verification to detect content changes.

### Exercise 2 — Bootstrapping Verification Metadata

Create a Gradle project with direct and transitive dependencies. Run --write-verification-metadata sha256, inspect gradle/verification-metadata.xml, then verify the hash of an artifact from its official source. Explain why not all Generated by Gradle entries should be trusted automatically.

### Exercise 3 — Maven Checksum Policy

Create a Maven project using a repository with checksums. Configure checksumPolicy as fail, download a dependency, and observe behavior when the checksum mismatches. Compare checksum policy with independent hash pinning and .asc verification.

### Exercise 4 — Repository Content Tampering Incident

A dependency at the same GAV has a changed SHA-256, yet the repository checksum still matches. Outline steps to investigate the repository mirror, official release page, signature, fingerprint, and provenance before accepting the artifact.

### Exercise 5 — Reviewing a Dependency-Upgrade Pull Request

A pull request updates a version, Gradle lockfile, and verification metadata. Write a review checklist to confirm the new version is approved, hashes come from trusted sources, signatures match the right key, and tests/security scans pass.

### Self-Assessment Questions

1. What problem does dependency locking solve in dependency resolution?
2. Why does a lockfile not prove a JAR has the right content?
3. How does a checksum differ from a digital signature?
4. Why might a checksum fetched from the same repository be insufficient against an attacker?
5. How do Gradle's gradle.lockfile and verification-metadata.xml differ in responsibility?
6. Why must a public key fingerprint be verified before trusting a signature?
7. What does Maven checksumPolicy=fail check and what does it still lack?
8. Why do POM and Gradle Module Metadata also need verification?
9. Why should dependency locking not be used to control SNAPSHOTs?
10. When a hash changes unexpectedly, why must the new hash not be bootstrapped immediately?

Dependency locking keeps builds using the selected versions. File content verification ensures downloaded bytes match trusted values; signatures confirm the publishing key and provenance supports tracing the artifact creation process. Combining these layers controls both the dependency graph and the actual content CI/CD puts into software.

## 14. Official References

- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking direct and transitive versions, lockfile locations, creating and updating lock states.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums, PGP signatures, trusted keys, and verification metadata.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): verification modes, bootstrapping, and limitations of automated metadata generation.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): dependencyManagement, version requirements, and BOMs.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): checksumPolicy and updatePolicy for repositories.
- [Apache Maven — Repository Policy API](https://maven.apache.org/ref/4-LATEST/api/maven-api-settings/settings.html): differing default checksumPolicy values between Maven 3 and Maven 4.
- [Apache Maven — Dependency Plugin Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html): dependency:tree and build classpath.
- [Apache Maven Resolver — How Resolver Works](https://maven.apache.org/components/resolver/how-resolver-works.html): dependency graph collection, conflict resolution, and artifact resolution.
- [Apache Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): producing reproducible artifacts from source and build environment.

Maven/Gradle versions may differ in defaults and features. When applying this to pipelines, check the documentation for the wrapper version in use and explicitly declare checksum/signature policies rather than relying on defaults.
