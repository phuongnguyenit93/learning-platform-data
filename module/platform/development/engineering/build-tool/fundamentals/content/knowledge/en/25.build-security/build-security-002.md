# Determining Trusted Sources for Tools, Wrappers, and Artifacts

A Java build does not only run the project's source code. It also downloads and executes the JDK, Gradle or Maven, wrappers, plugins, annotation processors, libraries, and sometimes external scripts or tools. Each of those components can directly affect build outputs and can execute code on the CI runner. If a component is replaced, downloaded from an untrusted source, or forged, an attacker can alter output artifacts, steal CI secrets, or inject malicious code into released software.

Therefore, the critical question is not just "can this file be downloaded?" but **"where did this file come from, who is responsible for publishing it, how do we verify it is the exact file published, and can the build prove it used that file?"**

This lesson explains how to determine trusted sources for the JDK, Gradle/Maven, wrappers, plugins, and dependencies; how to use HTTPS, checksums, and signatures; how to lock and verify artifacts; and measures to protect the build supply chain in CI.

## 1. What Is a Trusted Source?

A trusted source is a location or identity that an organization accepts as the authoritative basis for obtaining a tool or artifact. That source needs:

- A clear publisher identity or owning organization.
- A controlled distribution channel.
- Mechanisms for connection authentication and/or content verification.
- Release and incident-handling policies.
- Traceability for versions, checksums, signatures, or provenance.

Examples of sources an organization may accept:

- The official release page of a JDK vendor.
- The official Gradle distribution service or Maven distribution service.
- The Plugin Portal or a governed internal repository.
- Maven Central or official package registries.
- An internal artifact repository proxying approved upstream sources.
- An immutable release storage operated by the organization.

A website with HTTPS does not automatically become a trusted source. HTTPS authenticates the connection to a domain and protects data in transit; it does not prove that the domain belongs to the rightful publisher or that an artifact hosted there was not maliciously published.

## 2. The Trust Chain of a Build

A build can depend on multiple layers:

```text
Machine/runner and operating system
          |
          v
JDK / Java runtime
          |
          v
Gradle or Maven distribution
          |
          v
Wrapper scripts and wrapper JAR
          |
          v
Build logic and plugins
          |
          v
Direct and transitive dependencies
          |
          v
Compiler / test / packaging tools
          |
          v
Output artifact
          |
          v
Release / deployment repository
```

Each layer can download or execute components from another layer. For example:

- The wrapper JAR downloads the Gradle distribution.
- Gradle downloads plugins and dependencies.
- Maven downloads plugin goals and libraries.
- Annotation processors run during compilation.
- Test plugins launch test workers and external processes.
- Packaging plugins build JARs, WARs, or container images.

If you verify only application dependencies without verifying the wrapper or plugins, the trust chain still has gaps. A malicious plugin can read secrets or modify artifacts before application dependencies are even packaged.

## 3. Identify the Official Source Before Downloading

When selecting a tool or artifact, identify:

1. Exact product name and publisher.
2. Official release domain.
3. Distribution repository or endpoint published by the issuer.
4. Specific version required.
5. Checksum or signature page for that exact version.
6. Signing key fingerprint, if signatures exist.
7. Publisher's support, release, and security policies.

Do not locate executables by picking the first search engine result or downloading from a mirror of unknown ownership.

### Distinguishing Original Sources and Copies

An artifact can appear in multiple places:

- The publisher's official site.
- Public repositories.
- Mirrors operated by universities or organizations.
- Internal cache/proxy repositories.
- Files attached in issues or chat messages.

Copies can be valid, but there must be a verification path back to the publisher. An internal repository should clearly document its upstream sources, synchronization mechanisms, and artifact verification methods.

### Internal Sources Also Require Governance

Do not assume every file in an internal artifact repository is trustworthy by default. Determine:

- Who has permission to publish?
- Are snapshot and release upload permissions separated?
- Is overwriting release artifacts permitted?
- Are audit logs enabled?
- Are artifacts scanned or verified before promotion?
- Does the repository proxy only allowlisted upstreams?
- Is the dependency namespace controlled to avoid dependency confusion?

## 4. What Does HTTPS Protect?

HTTPS/TLS provides:

- Verification of the server's certificate against the client's trust store.
- Encryption of data transmitted over the network.
- Detection of data tampering during transit.
- Reduced risk of eavesdropping or in-transit modification.

HTTPS does not by itself confirm:

- That the artifact was published by the right project.
- That an account with publish permissions was not compromised.
- That the repository itself was not compromised.
- That the artifact contains no malware.
- That the selected version is the one reviewed by the organization.

Therefore, HTTPS is a necessary baseline layer, but should be combined with checksums, signatures, dependency verification, repository policies, and provenance as risk dictates.

Do not disable TLS certificate validation as a "quick fix" for certificate errors. If a runner uses internal certificates, install the proper trust chain into the OS or JDK following administrator guidance.

## 5. What Is a Checksum?

A checksum is a hash value computed from file contents. When downloading a distribution or artifact, you can compute SHA-256 on the file and compare it against the value published by the issuer over a trusted channel.

Linux example:

```bash
sha256sum gradle-8.10.2-bin.zip
```

macOS example:

```bash
shasum -a 256 gradle-8.10.2-bin.zip
```

PowerShell example:

```powershell
Get-FileHash .\gradle-8.10.2-bin.zip -Algorithm SHA256
```

If the computed hash differs from the official hash, do not use the file. Re-check the downloaded file, URL, proxy/cache, and release instructions.

### What Does a Checksum Prove?

A checksum confirms that the file being checked matches the content corresponding to the reference hash value.

However, a checksum is only useful when the reference value comes from a trusted source. If you download both the ZIP file and the SHA256 file from the same compromised server, an attacker can replace both. In that case, the two values still match, yet the artifact is untrusted.

Therefore, distinguish between:

- A hash computed locally for comparison.
- A hash published by the issuer.
- A hash delivered over an independent channel or signed.
- A hash reviewed by the organization and stored in the repository.

## 6. Digital Signatures and Publisher Verification

Digital signatures allow verifying that content was signed by the holder of the corresponding private key. Verifiers use the public key to check the signature and ensure the content has not changed since signing.

A signature is only trustworthy when the public key is bound to the publisher's identity through a trusted process.

The process typically includes:

1. Obtaining the public key or certificate from an official channel.
2. Checking the fingerprint via an independent channel or trusted documentation.
3. Storing the public key in a managed trust store/keyring.
4. Downloading the artifact and signature.
5. Verifying the signature.
6. Checking that the key is still valid, unrevoked, and used for its intended purpose.
7. Recording the version, fingerprint, and verification result.

### Fingerprint Matters More Than Display Name

A signer's name or email in metadata can be self-declared. The fingerprint is the identifier of the public key and must be matched against a trusted source.

Do not simply import whatever key accompanies an artifact and treat the signature as valid. If an attacker replaces both the artifact and the key, the signature may still verify mathematically, yet the signer's identity is unverified.

### Checksums and Signatures Differ

| Mechanism | Confirms | Limitation |
|---|---|---|
| SHA-256 checksum | Content matches reference hash value | Does not by itself confirm who created the hash |
| Digital signature | Content was signed by the corresponding private key | Requires verifying the public key and identity |
| HTTPS/TLS | Connection to a server with a valid certificate | Does not prove the artifact is the legitimate release |
| Provenance attestation | Information about how, where, and which workflow built the artifact | Requires verifying issuer, subject, and policy |
| SBOM | List of components in the artifact | Does not prove the artifact is safe or untampered |

These mechanisms complement one another.

## 7. Determining a Trusted Source for the JDK

The JDK is the execution platform for the compiler, build tool, plugins, and tests. An untrusted JDK can alter bytecode, interfere with processes, or read data in CI.

When choosing a JDK:

- Identify the vendor and distribution approved by the organization.
- Download from the vendor's official site or repository.
- Pin the JDK version and, if needed, the specific patch release.
- Verify checksums/signatures per vendor instructions.
- Use toolchains so builds do not depend on random JDKs installed on the runner.
- Record vendor, version, and build number in build metadata.
- Update the JDK on a schedule and apply security updates promptly.

### Do Not Just Check `java -version`

Commands:

```bash
java -version
javac -version
```

show the version currently selected on `PATH`, but do not prove where that distribution came from or how it was verified.

Multiple JDKs may exist on a runner. `JAVA_HOME`, `PATH`, Gradle toolchains, and Maven toolchains may point to different builds. Identify the JDK actually used to run the build and the JDK used for compiling/testing.

### Gradle Java Toolchains

Example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
```

This configuration requests a Java 21 toolchain from an appropriate vendor. It prevents the build from relying on the default JDK in `PATH`, though downloading and selecting distributions still require a trusted-source policy. Toolchain configuration does not automatically verify every JDK download source.

In CI, you can install the JDK from a pinned and verified image or setup action. When using containers, pin images by digest when reproducibility is needed and verify the image source.

## 8. Determining a Trusted Source for the Gradle Distribution

The Gradle Wrapper ensures everyone in the project uses the same Gradle version. The key configuration file is typically:

```text
gradle/wrapper/gradle-wrapper.properties
```

Example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<verified-sha256>
```

`distributionUrl` specifies the distribution to download. `distributionSha256Sum` enables the wrapper to verify the SHA-256 of the downloaded distribution.

The checksum value in the example is a placeholder. In a real project, obtain the exact checksum from the official release channel for that specific version and verify it before committing.

### Why Pin Versions?

When the URL points to a fixed version, builds reliably download the configured Gradle version. Avoid dynamic URLs, nightlies, or distributions of unknown origin for release builds.

Pinning example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
```

When changing versions, wrapper updates should be reviewed like a dependency/toolchain update: read release notes, check compatibility, verify the checksum, and run builds on CI.

### `-bin` and `-all`

Gradle provides different distributions, for example:

- `-bin`: a leaner runtime distribution, usually suitable for CI and building.
- `-all`: includes additional source and documentation, useful for IDEs or Gradle plugin development.

Using the right type reduces download size. Whichever type you choose, still pin the version and verify the checksum.

## 9. What Components Make Up the Gradle Wrapper?

In a repository there are typically:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

- `gradlew`: launch script on Unix-like systems.
- `gradlew.bat`: launch script on Windows.
- `gradle-wrapper.jar`: Java code executing the wrapper.
- `gradle-wrapper.properties`: distribution and checksum configuration.

Wrapper scripts and the wrapper JAR are committed into the source repository. Because they run before the Gradle distribution, treat them as critical code in the trust chain.

### Checking the Wrapper JAR

Gradle publishes official checksums for the wrapper JAR by version. When upgrading the wrapper, verify that the committed wrapper JAR matches the official Gradle release. An organization-approved wrapper validation process or action can be used, provided the action is pinned by commit SHA and its source is verified.

Do not verify only the distribution ZIP while ignoring the wrapper JAR. A modified wrapper JAR can run arbitrary code before downloading the distribution.

### Checking Wrapper Scripts

Review changes in `gradlew` and `gradlew.bat`. Scripts should not contain logic that downloads extra binaries from unrelated URLs, sends environment data externally, or bypasses checksums.

When updating the wrapper, check all four related files and review the diff before merging.

## 10. Safely Updating the Gradle Wrapper

You can run:

```bash
./gradlew wrapper --gradle-version 8.10.2
```

After running it, verify:

- `gradle-wrapper.properties` points to the right distribution URL.
- `distributionSha256Sum` is set with the official checksum.
- `gradle-wrapper.jar` matches the official release.
- `gradlew` and `gradlew.bat` have no unexpected modifications.
- CI runs cleanly on the supported JDK.
- Plugins and build logic are compatible with the new Gradle version.

You can run the wrapper task again per Gradle documentation to update wrapper files to the corresponding latest implementation version. Do not assume a single task run updated every component as desired; inspect the actual diff.

## 11. Determining Trusted Sources for Maven Distributions and Maven Wrapper

Maven Wrapper allows a project to pin the Maven version. Common files:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
.mvn/wrapper/maven-wrapper.jar
```

Depending on how the wrapper was generated, the wrapper JAR or downloader script may vary. Inspect the committed files and the wrapper type used by the project.

In `maven-wrapper.properties`, `distributionUrl` specifies the Maven distribution. A distribution checksum can be configured if the wrapper version supports it, such as the `distributionSha256Sum` property. Confirm the exact syntax against the project's wrapper version.

Illustrative example:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=<verified-sha256>
```

Do not use a placeholder checksum in a real project. Obtain the exact checksum from the official Maven source, verify it, and commit it alongside the wrapper change.

### Checking Wrapper Files

- Verify the URL points to the right Maven distribution and chosen version.
- Verify the checksum if supported by the wrapper.
- Review `mvnw`, `mvnw.cmd`, and the wrapper JAR/scripts.
- Ensure the wrapper does not download secondary scripts or binaries from unknown sources.
- Pin the wrapper version and test in CI.
- Never commit repository credentials into wrapper properties.

## 12. Wrappers Do Not Replace Build Tool Verification

A wrapper ensures users launch the version configured in the repository, but only if the wrapper files and distribution source are trustworthy.

If an attacker modifies `gradlew`, `mvnw`, or the wrapper JAR, they can execute code before the official build tool starts. If the distribution URL is altered, the wrapper can download a binary from another source.

Therefore, reviewing wrapper files is part of security code review. Branch protection and `CODEOWNERS` can require designated reviewers for changes to:

- `gradlew`, `gradlew.bat`.
- `gradle/wrapper/**`.
- `mvnw`, `mvnw.cmd`.
- `.mvn/wrapper/**`.
- Root build files and settings.
- Plugin management and repository definitions.

## 13. Determining Trusted Sources for Gradle Plugins

A Gradle plugin is code executed during the build. It can read source code, environment variables, the filesystem, and the network depending on process permissions.

Example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

When selecting a plugin, check:

- Exact plugin ID.
- Publishing organization/author.
- Official repository.
- Version and release notes.
- Maintenance level and security history.
- Dependencies pulled in by the plugin.
- Source code or documentation if deeper evaluation is needed.
- Compatibility with the project's Gradle and JDK versions.

Do not install a plugin just because its name resembles a popular plugin. Typosquatting can exploit typos in plugin IDs or artifact coordinates.

### Managing Plugin Repositories

In settings:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            url = uri('https://repo.example.com/gradle-plugins')
            content {
                includeGroupByRegex 'com\\.example(\\..*)?'
            }
        }
    }
}
```

Add only necessary repositories and restrict namespaces where appropriate. Do not add arbitrary repositories just to fix a plugin-not-found error without verifying the publisher.

### Pin Plugin Versions

Avoid relying on implicit versions or dynamic selectors. Use explicit versions and update intentionally. For plugins applied via `pluginManagement` or convention plugins, manage versions centrally so reviewers see changes.

## 14. Determining Trusted Sources for Maven Plugins

Maven plugins are also executable build code, such as compiler, Surefire, Failsafe, shade, signing, and deploy plugins.

Declare versions explicitly:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
```

Avoid letting important plugins use unknown versions or depend on defaults that differ across environments.

### Plugin Repositories

Maven can use `pluginRepositories` to locate plugins:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.com/maven-plugins</url>
    </pluginRepository>
</pluginRepositories>
```

Plugin repositories should be governed like dependency repositories. Add only approved sources and restrict publish permissions.

### Managing Plugins via Parent POM

In multi-module Maven builds, plugin versions can be managed centrally in a parent POM or `pluginManagement`. Understand that `pluginManagement` provides managed configuration/versions; modules must still apply plugins according to the build structure.

## 15. Determining Trusted Sources for Dependencies

Dependencies can be direct or transitive. A direct library chosen from a trusted repository can still pull in many other modules.

When reviewing dependencies:

- Check group, artifact, and version.
- Identify which repository is used.
- Inspect transitive dependencies.
- Check the version selected after conflict resolution.
- Verify artifacts per checksum/signature policies.
- Review maintainers, release history, and security advisories.
- Avoid unmaintained dependencies if suitable alternatives exist.
- Check package names for typosquatting or dependency confusion risks.

### Dependency Confusion

A risky situation arises when a project uses internal packages with an uncontrolled namespace while the build also searches public repositories. An attacker can publish a package with the same name or a higher version in a public registry so the build resolves the wrong one.

Reduce risk:

- Use a dedicated internal namespace/group.
- Use repository content filters or `exclusiveContent`.
- Manage repository order and repository policies.
- Proxy upstreams through a repository manager.
- Block internal packages from resolving from public registries.
- Review the dependency graph when adding new dependencies.

## 16. Gradle Dependency Verification

Gradle supports dependency verification to verify checksums or signatures of resolved artifacts.

Metadata is typically stored in:

```text
gradle/verification-metadata.xml
```

Initial checksum metadata can be generated:

```bash
./gradlew --write-verification-metadata sha256 help
```

This command resolves the dependencies required for the invoked task and writes checksum metadata for the observed artifacts. In practice, run appropriate tasks/configurations to cover the build's dependencies, then review the generated file.

### Do Not Blindly Accept Checksums

If a checksum is generated from an artifact just downloaded from an unverified repository, it only records the content received—it does not prove that content is good or from the rightful publisher.

Before committing metadata:

1. Identify the artifact origin.
2. Cross-check checksums/signatures against a trusted source if available.
3. Review changes in the verification metadata.
4. Confirm new artifacts actually belong to the intended dependency updates.
5. Commit the metadata along with the approved dependency changes.

### Verification Modes

Gradle verification metadata can configure checksums, trusted keys, and policies. Strict verification can be used to fail the build when an artifact lacks verification details matching policy. Read the Gradle documentation for your version and generate complete metadata before enabling strict mode across the entire build.

A verification metadata file managed in Git ensures developers and CI enforce the same policy.

## 17. Maven Checksums and Artifact Signatures

Maven repositories usually provide checksums alongside artifacts. Maven Resolver can check checksums according to the repository's checksum policy configuration.

However, a checksum from the same repository is not independent proof of publisher identity. It helps detect corrupted transfers or content mismatching checksum metadata, but if the repository is compromised both the artifact and checksum can be altered.

For signed artifacts, signatures can be verified using the publisher's public key/fingerprint through a trusted process. The Maven ecosystem can also use the GPG signing plugin in publishing workflows.

Points to remember:

- Signature verification must use a verified public key.
- Do not import a key simply because it accompanies the download.
- Verify fingerprints through an independent source.
- Manage key rotation and key revocation.
- Never store private signing keys in the source repository.
- Prefer HSM/KMS or a signing service if supported by the organization.

## 18. Repository Managers and Internal Proxies

An organization can use Nexus, Artifactory, or another repository manager to proxy upstream dependencies and manage internal artifacts.

Benefits:

- A single controlled access point for builds.
- Artifact caching to reduce network reliance.
- Allowlist/denylist policies.
- Separation of hosted, proxy, and group repositories.
- Audit logs and publish permissions.
- Retention and promotion management.
- Ability to scan/verify artifacts before allowing use.

However, a repository manager is only trustworthy when configured and governed properly. Check:

- Which upstreams are proxied?
- Are users allowed to publish into proxy repositories?
- Can release artifacts be overwritten?
- Who has administrator privileges?
- Are credentials protected?
- Who can modify metadata?
- Are backups, audits, and incident processes in place?

Do not treat an internal cache as an absolute source of trust simply because it sits inside the corporate network.

## 19. Pinning Versions and Locking the Dependency Graph

Version pinning tells the build the exact direct version to use. Locking records resolved versions, including transitive dependencies.

With Gradle:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Generate or update the lock state with the appropriate resolve task:

```bash
./gradlew build --write-locks
```

The lockfile is typically `gradle.lockfile` or the lock format corresponding to the Gradle version. Commit the lockfile to version control.

With Maven, manage versions through exact versions, BOMs, and `dependencyManagement`. Plugins/tools can be added to record the dependency graph or enforce convergence if needed. Maven does not have a built-in lockfile mechanism equivalent to Gradle in all projects.

Version pinning and lockfiles aid reproducibility, but do not by themselves verify artifact contents. Combine them with checksum/signature verification and repository immutability when required.

## 20. Controlling Source Repositories and Build Logic

Tool trust also depends on the source repository holding the build logic.

Files sensitive to the supply chain:

- `settings.gradle`, `settings.gradle.kts`.
- `build.gradle`, `build.gradle.kts`.
- `gradle/libs.versions.toml`.
- `gradle/wrapper/**`.
- `pom.xml`.
- Parent POMs.
- `.mvn/wrapper/**`.
- `mvnw`, `mvnw.cmd`.
- CI workflow YAML files.
- Dockerfiles and build scripts.
- Tool download/install scripts.
- Convention plugins and `buildSrc`/included builds.

Changes to these files can add repositories, plugins, scripts, or credential access. Branch protection, required reviews, and `CODEOWNERS` ensure changes are inspected by responsible reviewers.

### Reviewing Repository Changes

When a pull request adds a new repository, ask:

- Why is this source needed?
- Who owns the domain?
- Which artifacts will be resolved from it?
- Can content be restricted by group?
- Can an approved internal proxy be used instead?
- Is there a dependency confusion risk?
- Is additional checksum/signature verification needed?

## 21. CI Actions, Container Images, and Runners Are Also Tools

The build supply chain is not limited to Gradle/Maven. CI often uses actions, reusable workflows, container images, and runner images.

### Pin CI Actions

Avoid referencing actions solely by movable tags if policy requires fixed sources. Pinning by full commit SHA ensures the workflow references a specific revision. Review the SHA and the action's source before accepting it.

Illustrative example:

```yaml
- uses: actions/checkout@<reviewed-full-commit-sha>
```

The placeholder is not a usable value. Obtain the reviewed SHA from the action's official repository and update deliberately.

### Pin Container Images

Tags like `gradle:8.10.2-jdk21` can still be updated by the registry according to tag policies. When exact image contents must be fixed, pin by digest:

```yaml
container:
  image: gradle:8.10.2-jdk21@sha256:<verified-image-digest>
```

The digest must be obtained and verified from a trusted registry. When upgrading images, review the JDK, OS packages, Gradle, and bundled components.

### Runners

The runner is also part of the trust boundary:

- Prefer managed and up-to-date runners.
- Use ephemeral runners for untrusted jobs.
- Do not share workspaces between jobs with different trust levels.
- Restrict network egress and internal access.
- Do not leave credentials behind after jobs.
- Monitor image/OS patch levels.

## 22. Verifying Artifact Provenance

Provenance is information describing from which source, by which workflow, on which builder, and with what parameters an artifact was created.

A useful provenance attestation can include:

- Artifact digest.
- Source repository and commit.
- Build workflow identity.
- Builder/toolchain identity.
- Build invocation or parameters.
- Creation timestamp.
- Relationship between the artifact and source.

Provenance helps recipients assess whether an artifact was produced by the intended pipeline. However, you must verify the attestation signature and the issuer's trust policy. An unsigned provenance file or one created by an untrusted source does not increase trust on its own.

### Linking Artifacts with Digests

When releasing, record the artifact's SHA-256:

```bash
sha256sum application.jar
```

Store the digest alongside the version, commit, and build ID. When the artifact is downloaded for deployment, recompute the digest and compare it against the digest recorded over a trusted channel.

Do not rely solely on filename or version string, as a file's contents can be swapped under the same name.

## 23. SBOM Shows Which Components an Artifact Contains

An SBOM (Software Bill of Materials) is a list of software components inside an artifact or product.

An SBOM can record:

- Package name.
- Version.
- Package URL or coordinates.
- Supplier/author when available.
- License.
- Dependency relationships.
- Checksums or external references.
- Component identification metadata.

An SBOM is useful for:

- Looking up dependencies when a CVE is disclosed.
- Identifying which artifacts contain an affected library.
- Comparing components across releases.
- Supporting audits and compliance.
- Providing data for vulnerability scanners.

An SBOM is not a certification that an artifact is safe. It can miss components or contain inaccurate metadata if generated from incomplete inputs. Generate it from a trusted build/release process and bind it to the artifact's digest.

## 24. Vulnerability Scanning and Data Sources

Once the dependency graph and SBOM are known, vulnerabilities can be scanned using appropriate tools. Results depend on advisory databases and how the tool maps packages/versions.

Consider:

- Advisory source and last update timestamp.
- Direct vs. transitive dependency.
- Actual resolved version.
- Whether the vulnerable code path is used.
- Whether a patch or workaround exists.
- False positives and applicability scope.
- Remediation SLAs by severity.

Do not ignore alerts just because a scanner finds no direct declaration in `pom.xml`/`build.gradle`; a dependency can be transitive. Conversely, do not assume every package with a CVE is exploitable in every application. Evaluate version, configuration, and actual usage.

## 25. Artifact Promotion Instead of Rebuilding per Environment

A trustworthy release process typically builds an artifact once from a verified commit, then promotes that exact artifact across environments.

```text
Source commit
     |
     v
Trusted CI build
     |
     v
Compile + test + scan
     |
     v
Create artifact + digest + provenance
     |
     v
Staging repository
     |
     v
Approval / release policy
     |
     v
Promote same artifact to release repository
     |
     v
Deploy verified digest
```

If you rebuild separately for staging and production, dependency resolution, timestamps, environments, or toolchains may differ, resulting in non-identical artifacts.

Promotion preserves the exact bytes of the verified artifact. If environment-specific configuration is needed, inject configuration at runtime or build according to deterministic procedures—never modify artifact contents arbitrarily after signing.

## 26. Immutable Release Repositories

Release artifacts should be immutable once published. If the same `group:artifact:version` coordinates can be overwritten, version names cease to be reliable content identifiers.

Policies should include:

- Prohibiting redeployment/overwriting of release versions.
- Separating snapshot and release repositories.
- Allowing only release jobs to publish to the release repository.
- Enabling audit logs.
- Checking checksums/digests after publishing.
- Storing metadata about source commit and build.
- Having a process to revoke or quarantine compromised artifacts.
- Not using repository admin permissions in routine build jobs.

Snapshots may follow different update policies, but snapshots should not be used as production artifacts without recording exact timestamps/digests.

## 27. Typosquatting and Dependency Confusion

Attackers can create packages with names very close to popular packages or internal names. For example, a team intends to use `com.company:security-client`, mistypes the group or artifact, and resolves an attacker-controlled public package.

Mitigations:

- Review coordinates when adding dependencies.
- Use dedicated namespaces for internal artifacts.
- Use repository content filters / `exclusiveContent`.
- Control allowed repositories.
- Use proxy repositories and allowlists.
- Check maintainers, release history, and source code.
- Use dependency verification.
- Scan dependency graphs and SBOMs.
- Watch for new packages with names similar to critical dependencies.

Do not arbitrarily add public repositories to a build just to "see if it downloads."

## 28. Are Artifacts from Cache Trustworthy?

Caches accelerate builds, but do not independently prove provenance. A cache may hold:

- Dependency artifacts downloaded from upstream.
- Gradle/Maven plugins.
- Build outputs.
- Generated source.
- Resolution metadata.
- Files from previous jobs.

Identify which job created the cache, in which trust domain, and who can read/write it.

A critical rule: never allow untrusted jobs to write to a cache restored by trusted release jobs. If a pull request from a fork can poison a cache reused by main/release builds, an attacker can affect the output artifacts.

Measures:

- Separate cache keys and namespaces by trust level.
- Do not share writable caches between untrusted PRs and release jobs.
- Use remote build caches with separate read/write permissions.
- Verify dependency artifacts with checksums/signatures.
- Use ephemeral runners.
- Control cache restore paths and stored files.
- Never cache secrets or credential configs.

## 29. Source Checks Before Adding a New Dependency or Plugin

A review process can ask:

1. Are the package/plugin ID spelling and namespace exact?
2. Who is the publisher?
3. Where is the official repository?
4. Is the version pinned?
5. Do release notes explain the changes?
6. What are the transitive dependencies?
7. Are there reliable artifact signatures or checksums?
8. Are there security advisories or compromise history?
9. What execution privileges does the plugin have in the build?
10. Can an organization-approved dependency/plugin be used instead?
11. Does verification metadata, allowlist, or a policy exception need updating?
12. Who is responsible for updating and monitoring this dependency?

For build plugins, scrutiny should be strict because plugins run inside the build process and can access the CI environment.

## 30. Handling Checksum or Signature Mismatches

If a checksum does not match or a signature fails to verify:

- Stop using that artifact.
- Do not disable verification to push a release through.
- Check the URL and version.
- Check whether the file downloaded partially or a proxy cache is corrupted.
- Re-fetch checksums/signatures from the official source.
- Verify fingerprints and key status.
- Inspect the repository manager and audit logs.
- Notify the responsible security/platform team if compromise is suspected.
- Proceed only after reaching a conclusion and verifying the artifact.

Do not update checksum metadata just to make a build pass before determining why the hash changed. Doing so turns verification into rubber-stamping unknown content.

## 31. When a Tool or Artifact Compromise Is Detected

A response workflow:

1. Halt promotion/deployment of affected artifacts.
2. Identify the digest, version, and build runs that used the artifact.
3. Identify the related source commit, wrapper, plugins, and dependencies.
4. Inspect provenance, signatures, repository audit logs, and CI logs.
5. Revoke credentials that may have been accessed by the malicious process.
6. Isolate runners or caches suspected of poisoning.
7. Find other builds and releases using the same component.
8. Replace with a verified version or clean artifact.
9. Rebuild from trusted source in a trusted environment.
10. Preserve evidence, update allowlists/verification policies, and notify stakeholders.

If a malicious plugin ran in CI, evaluate whether secrets, signing keys, or deploy credentials were exposed. Simply deleting the dependency from the build file may not be enough; related tokens and keys may need rotation.

## 32. Gradle Example: A Set of Trusted-Source Controls

A build can combine restricted repositories, explicit versions, locking, and verification metadata.

Repository example:

```groovy
repositories {
    mavenCentral()

    maven {
        name = 'companyReleases'
        url = uri('https://repo.example.com/maven/releases')
        content {
            includeGroupByRegex 'com\\.company(\\..*)?'
        }
    }
}
```

Enable dependency locking:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Generate the lock state after resolving the required configurations:

```bash
./gradlew build --write-locks
```

Generate initial verification metadata:

```bash
./gradlew --write-verification-metadata sha256 help
```

Then review `gradle.lockfile` and `gradle/verification-metadata.xml`, verify checksums against trusted sources, and commit the changes. This configuration illustrates different layers; the project must ensure policy applies to all critical subprojects and configurations.

## 33. Maven Example: Pinning Plugins, Managing Repositories, and Verification

A parent POM can manage plugin versions centrally:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Repositories and plugin repositories should be configured to point to approved sources. Place credentials in user settings, not in the parent POM.

At release time, signing plugins can be required to sign artifacts and publish checksums/signatures per policy. Downstream consumers or pipelines verify signatures using independently verified keys.

Maven plugin/version pinning, BOMs, and `dependencyManagement` support reproducible resolution. They must be paired with repository policies, artifact immutability, and publisher verification.

## 34. Trust Review Workflow for a Build Change

When a pull request modifies the wrapper, JDK, plugins, repositories, or dependencies:

1. Identify exactly which components changed.
2. Identify the official source and publisher.
3. Check version, release notes, and support matrix.
4. Verify checksums or signatures per policy.
5. Check repository URLs and content scopes.
6. Review wrapper scripts/JAR or build logic.
7. Check the dependency graph and transitive versions.
8. Update lockfiles/verification metadata if needed.
9. Run CI on a managed runner/toolchain.
10. Generate SBOM/provenance if required by the release process.
11. Record digests and build metadata.
12. Promote the artifact only after checks and approvals complete.

## 35. Trusted-Source Identification Checklist

Before using a tool or artifact, determine:

- Who is the publisher and what is the official domain?
- Has this repository been approved by the organization?
- Is the version explicitly pinned?
- Are checksums/signatures available from a trusted channel?
- Has the public key fingerprint been independently verified?
- Are there any unusual changes in wrapper scripts/JAR?
- Does the distribution URL use HTTPS with the right host?
- Are JDK, build tool, and plugin versions managed?
- Are transitive dependencies controlled?
- Is dependency verification or a repository checksum policy enabled?
- Are release artifacts immutable?
- Do CI actions, container images, and runners come from trusted sources?
- Are caches separated by trust level?
- Are provenance/SBOM and digests recorded for released artifacts?
- Do reviewers inspect build logic and repository changes?

## 36. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| HTTPS means the artifact is definitely safe | HTTPS protects the connection; it does not prove the artifact was created by the right publisher. |
| Matching checksums are sufficient | You must verify the source providing the checksum; a hash from the same compromised source does not establish independent trust. |
| Valid signature means the signer is trustworthy | You must verify the public key/fingerprint and key status. |
| Wrappers make builds safe automatically | Wrappers pin versions; wrapper scripts/JAR and distribution URLs still must be verified. |
| Only application dependencies need verification | JDK, build tools, wrappers, plugins, actions, and container images are all in the trust chain. |
| Internal repositories are always trustworthy | Upstreams, publish permissions, audits, immutability, and verification still require governance. |
| Lockfiles verify JAR contents | Lockfiles fix versions; checksum/signature verification checks artifact contents. |
| SBOM proves software is safe | SBOM lists components; it is not a security certification. |
| Caches are harmless data | Caches can be poisoned or contain sensitive files; separate trust domains. |
| Pinning versions prevents all artifact changes | Repositories can overwrite releases; artifact immutability and digest verification are needed. |
| Reviewing only application source code is enough | Build scripts, wrappers, plugins, and CI workflows are also executable code needing review. |

## 37. Pre-Release Artifact Checklist

- Source commit has been reviewed and protected.
- CI workflows/actions are pinned and trusted.
- Runner/image and JDK have verified origins.
- Gradle/Maven wrapper and distribution have been verified.
- Plugin and dependency versions are managed.
- Repositories are allowlisted and use HTTPS.
- Checksums/signatures are verified per policy.
- Lockfiles and verification metadata have been reviewed.
- Build does not use snapshots/dynamic versions outside release policy.
- Tests, scans, and policy checks have completed.
- SBOM/provenance are generated if required by the process.
- Artifact digest is recorded.
- Artifact is published to an immutable repository.
- Artifact is promoted/deployed using the exact verified digest.
- Signing/deploy credentials are granted only to protected jobs.
- Logs, caches, and artifacts contain no secrets.

## 38. Applying These Principles in Practice

A build's trusted source is not merely the repository hosting JAR files. It is the entire chain consisting of the runner, JDK, build tool, wrapper, plugins, dependencies, repositories, and the artifact build/publish process.

Start with official sources and fixed versions. Verify checksums or signatures through trusted channels; pin wrapper distributions and review wrapper scripts/JARs; govern plugin and dependency repositories with allowlists; enable appropriate dependency verification; keep release artifacts immutable; and record digests, SBOMs, and provenance as needed.

CI must separate dependency read permissions from publish/deploy permissions, partition caches by trust level, and require reviews for build logic changes. When an invalid checksum, signature, or provenance is detected, stop using the artifact and investigate its origin instead of bypassing the check. This approach keeps builds reproducible and traceable while reducing the risk that an untrusted component compromises released software.
