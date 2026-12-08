# Source Artifacts, Documentation, Checksums, and Accompanying Signatures

When releasing a Java library or application, the main JAR file is rarely everything users and distribution systems need. Users may need source code for reading or debugging, API documentation for integration, checksums to detect altered files, and digital signatures to verify who released the artifact.

A well-formed release bundle must ensure accompanying files belong to the exact same version, are built from the same revision, and can be independently verified. If the source JAR is out of sync with the binary JAR, Javadoc is built from different source code, or checksums are generated before the final artifact is complete, recipients may download every file and still lack a trustworthy release bundle.

This lesson explains the types of accompanying artifacts, how to generate them with Maven and Gradle, the difference between checksums and digital signatures, how to verify before use, and the workflow for packaging, signing, and distributing a Java release.

## 1. What Makes Up a Java Release?

A Java library typically consists of a main artifact and several supporting files.

Example release bundle for the library `sample-library` version `1.4.0`:

```text
sample-library-1.4.0.jar
sample-library-1.4.0-sources.jar
sample-library-1.4.0-javadoc.jar
sample-library-1.4.0.pom
sample-library-1.4.0.module
sample-library-1.4.0.jar.sha256
sample-library-1.4.0.jar.asc
sample-library-1.4.0-sources.jar.sha256
sample-library-1.4.0-sources.jar.asc
SHA256SUMS
SHA256SUMS.asc
LICENSE
NOTICE
README.md
CHANGELOG.md
sbom.json
```

Not every project generates all of the files above. Which files need to be released depends on the distribution method, consumers, and organizational policies.

| Component | Purpose |
|---|---|
| Binary artifact | Compiled executable or library file, usually JAR/WAR |
| Source artifact | Source code corresponding to the binary, usually a source JAR |
| API documentation | API docs, usually a Javadoc JAR or HTML |
| POM/module metadata | Metadata for build tools to resolve dependencies and variants |
| Checksum | Verify whether file contents were altered or corrupted in transit |
| Detached signature | Verify an artifact or manifest was signed by the corresponding key |
| License/NOTICE | Usage rights and copyright notices |
| SBOM | List of software components contained in the product |
| Provenance/build metadata | Information about source, environment, and artifact build process |

The main artifact, sources, documentation, and metadata must all be tied to the same version. Do not take source files from the latest branch and pair them with a binary from an old tag.

## 2. Binary Artifacts

A binary artifact is the compiled and packaged product. For Java, the common format is JAR; web applications may release a WAR; some projects produce a ZIP or TAR containing the application, libraries, and launch scripts.

Example:

```text
sample-library-1.4.0.jar
```

A binary JAR typically contains:

- `.class` files.
- Packaged resources.
- Manifest.
- Metadata required by the application or library.
- Possibly a module descriptor or service provider configuration.

The binary is the file users add to their classpath or build dependencies. Recipients need to know which Java release the artifact was compiled for, which dependencies it has, and which version it uses.

Do not edit the binary after checksums or signatures have been created. Modifying the manifest, adding files, or repackaging the JAR invalidates old checksums and signatures for the new file.

## 3. Source Artifacts: Source Code Accompanying the Binary

A source artifact contains source code corresponding to the released binary. In the Maven ecosystem, the filename typically carries the `sources` classifier:

```text
sample-library-1.4.0-sources.jar
```

A source JAR typically contains `.java` files and source resources needed for IDEs to display source, assist debugging, or let users read the implementation.

### 3.1. Why Are Source JARs Needed?

Source artifacts are useful in many scenarios:

- IDEs display source code when users navigate into a dependency's classes.
- Debuggers can set breakpoints and display matching source lines.
- Integrators understand how the API behaves.
- Library maintainers can inspect the released source.
- Analysis or license-checking tools gain additional input.

A source JAR does not replace the binary JAR. Users still run the binary; the source JAR primarily serves reading, debugging, and analysis.

### 3.2. Sources Must Match the Exact Binary Version

The source JAR must be built from the exact commit or tag that produced the binary. If sources come from a newer branch, code lines and line numbers may not match the running bytecode.

Several issues can arise:

- Breakpoints land on the wrong line.
- Stack traces do not correspond to displayed source.
- APIs in source differ from binary APIs.
- Source files include unreleased changes.
- Source archive accidentally includes test fixtures or internal files.

Build binary and source artifacts in the same pipeline, from the same checkout and the same version.

### 3.3. Do Not Put Secrets into Source Artifacts

Source JARs are often distributed publicly or to a broader audience than internal binaries. Before releasing, ensure the sources do not contain:

- Passwords or API tokens.
- Private keys.
- Machine-specific configuration files.
- Data dumps or logs.
- Still-valid test credentials.
- Internal files not authorized for distribution.

Do not assume only binaries require security review. A source JAR can expose sensitive data in plain readable text that a binary might not contain.

## 4. Generating Source JARs with Maven

The Maven Source Plugin can create a source JAR and attach it to the packaging or release process.

Example in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

When running the appropriate lifecycle, the plugin creates the source JAR and attaches it to the project artifacts.

Example:

```bash
./mvnw clean package
```

For publishing workflows, the `deploy` goal deploys attached artifacts alongside the main artifact according to project configuration:

```bash
./mvnw clean deploy
```

Goal names, plugin versions, and deployment settings must be clearly managed in the project. Check the `target` directory and logs to confirm the source JAR was actually created.

### 4.1. Source JARs in Multi-Module Projects

In Maven multi-module builds, each module can produce its own source JAR. Parent modules of packaging `pom` typically have no source code and thus do not necessarily have a source JAR.

Determine which modules are released and which are internal only. Avoid publishing empty source JARs or source files for modules without corresponding binaries.

## 5. Generating Source JARs with Gradle

The Gradle Java Plugin can generate a source JAR via `withSourcesJar`.

Example `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'maven-publish'
}

group = 'com.example'
version = '1.4.0'

java {
    withSourcesJar()
}
```

Gradle creates the `sourcesJar` task and attaches the source artifact to the Java component. You can verify with:

```bash
./gradlew tasks --all
./gradlew sourcesJar
```

The source JAR typically resides in `build/libs`:

```text
build/libs/sample-library-1.4.0-sources.jar
```

With the Maven Publish Plugin, the Java component can include the source JAR in the publication:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
```

When the publication draws from `components.java` and `withSourcesJar` is enabled, the source artifact is attached to the publication via the Java component mechanism.

There is no need to hand-craft a source ZIP task if the plugin already supplies the standard artifact. If the project has custom source sets or multiple modules, specify clearly which sources belong to the publication.

## 6. API Documentation and Javadoc

Javadoc describes the public API of a Java library. Good documentation tells users about classes, interfaces, methods, parameters, return values, exceptions, and usage.

An API documentation set typically includes:

- Package summaries.
- Class and interface documentation.
- Constructor and method documentation.
- Parameters and return values.
- Exceptions that may be thrown.
- Usage examples.
- Module/package overviews.
- Links to related documentation.

API documentation is commonly released as Javadoc HTML and can be packaged into a Javadoc JAR:

```text
sample-library-1.4.0-javadoc.jar
```

### 6.1. Javadoc Must Match the Released API

Javadoc must be generated from the exact source revision and compile configuration corresponding to the binary. If Javadoc comes from a different commit, users might read about a method that does not exist in the JAR or miss an API change.

Ensure:

- Same release version.
- Same released source set.
- Same public API.
- Same module/package configuration.
- Links to appropriate dependency documentation.
- Documentation is not generated from stale generated files.

### 6.2. Javadoc Differs from README

A README typically introduces the project, installation steps, quick examples, and getting-started instructions. Javadoc focuses on specific APIs.

A release bundle may include:

- README: general usage overview.
- Javadoc: API details.
- User guide: integration and configuration workflows.
- Migration guide: changes between versions.
- Changelog: change history.
- Reference documentation: architecture and detailed behavior.

Not all documentation must live inside the Javadoc JAR. Documentation websites or separate ZIP files may be released, provided the documentation version is clearly stated.

## 7. Generating Javadoc JARs with Maven

The Maven Javadoc Plugin can generate a Javadoc JAR and attach it to the artifacts.

Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Run:

```bash
./mvnw clean package
```

The plugin creates the Javadoc JAR in `target` if configuration and sources are valid. Certain Javadoc errors can fail the build, such as broken class references, invalid links, or documentation incompatible with the active JDK.

Do not disable all checks merely to produce a file. Distinguish real documentation errors from toolchain warnings and select an appropriate policy.

### 7.1. Javadoc for Multi-Module Projects

With multiple modules, you can generate per-module documentation or aggregate documentation depending on project structure. Aggregate documentation is helpful when users need a unified entry point, provided only released API modules are included.

## 8. Generating Javadoc JARs with Gradle

The Gradle Java Plugin supports `withJavadocJar`:

```groovy
plugins {
    id 'java'
    id 'maven-publish'
}

group = 'com.example'
version = '1.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}
```

This configuration creates two tasks:

- `sourcesJar`.
- `javadocJar`.

The Javadoc JAR is attached to the Java component and can accompany the publication.

Example:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
```

Run:

```bash
./gradlew clean javadocJar sourcesJar
```

Or run the publish task appropriate for the target repository.

If Javadoc generation fails, check sources, JDK, doclint, external links, and module configuration. Do not manually craft an empty Javadoc JAR just to satisfy a filename requirement.

## 9. Metadata Accompanying Artifacts

Besides sources and documentation, users need metadata so build tools resolve dependencies accurately.

### 9.1. Maven POM

A POM describes:

- Group ID, artifact ID, and version.
- Packaging.
- Dependencies.
- Scopes and optional dependencies.
- Dependency management.
- Exclusions.
- License and SCM metadata if declared.
- Project and publication details.

Example Maven coordinates:

```text
com.example:sample-library:1.4.0
```

The POM is normally published alongside the JAR in a Maven repository.

### 9.2. Gradle Module Metadata

Gradle can publish a `.module` file containing more detailed variant and dependency metadata than a POM in several scenarios.

Example:

```text
sample-library-1.4.0.module
```

This metadata helps Gradle choose matching variants based on attributes, capabilities, and dependency constraints. Do not hand-edit the module metadata file after Gradle generates the publication.

### 9.3. License, NOTICE, and Changelog

A release bundle may include:

- LICENSE.
- NOTICE.
- CHANGELOG.md.
- README.md.
- Migration guide.
- Third-party notices.

These files help users understand usage rights, changes, and upgrade considerations.

Ensure licenses and notices accurately reflect the dependencies and contents actually distributed. If a product bundles multiple libraries, third-party notices may need to be aggregated per the organization's legal policy.

### 9.4. SBOM and Provenance

An SBOM (Software Bill of Materials) lists the software components inside an artifact or product. It supports dependency inventory and vulnerability response.

Provenance describes which source, which workflow, and which environment produced the artifact. Provenance is not the same as a checksum or artifact signature, though it may be signed to verify origin.

These files are valuable in the software supply chain, especially when releasing to customers or systems with traceability requirements.

## 10. What Is a Checksum?

A checksum is a value computed from a file's contents using a hash function. Recipients recompute the hash on the downloaded file and compare it with the value provided by the publisher.

SHA-256 example:

```text
sample-library-1.4.0.jar
SHA256: 9f... (illustrative value)
```

If even a single byte of the file changes, the SHA-256 hash almost certainly changes.

Checksums are commonly used to detect:

- Corrupted downloads.
- Files altered during transit.
- Artifacts corrupted in storage or copying.
- Downloaded files that do not match the published file.

### 10.1. Checksums Do Not Prove Who Released the File

A checksum alone does not authenticate the publisher's identity. If an attacker can replace both the JAR and the checksum file on the same server, recipients can recompute the hash and still see both files match.

Therefore:

- Checksums verify integrity against a reference value.
- Digital signatures verify that a value or artifact was signed by the holder of the corresponding private key.
- Recipients must still verify the public key or signing identity through a trusted channel.

Do not treat a `.sha256` file downloaded from the same server as the JAR as independent proof of origin.

## 11. Generating Checksums with SHA-256

### 11.1. Linux and macOS

Compute checksum:

```bash
sha256sum sample-library-1.4.0.jar
```

Save to a file:

```bash
sha256sum sample-library-1.4.0.jar > sample-library-1.4.0.jar.sha256
```

Verify:

```bash
sha256sum -c sample-library-1.4.0.jar.sha256
```

A successful result typically prints the filename with status `OK`. If hashes do not match, the command reports `FAILED`.

On macOS, `shasum` can be used:

```bash
shasum -a 256 sample-library-1.4.0.jar
```

### 11.2. Windows PowerShell

Compute hash:

```powershell
Get-FileHash .\sample-library-1.4.0.jar -Algorithm SHA256
```

You can save the value to a text file in the format specified by the release process. When verifying, recompute the hash and compare it exactly with the published value.

Example:

```powershell
$expected = (Get-Content .\sample-library-1.4.0.jar.sha256).Split(' ')[0]
$actual = (Get-FileHash .\sample-library-1.4.0.jar -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expected.ToLower()) {
    throw 'SHA-256 checksum mismatch'
}
```

This snippet assumes the sidecar file puts the hash in the first field. If the manifest format differs, parse according to that format.

### 11.3. Choosing a Hash Algorithm

SHA-256 is a common choice for release checksums. Do not use MD5 or SHA-1 for tamper detection because they no longer meet modern collision-resistance requirements.

Checksums are not encryption. Users need no secret to compute SHA-256; anyone possessing the file can compute the same hash.

## 12. Checksums for the Entire Release Bundle

If a release contains multiple files, you can generate a manifest listing checksums for all artifacts:

```bash
sha256sum sample-library-1.4.0.jar sample-library-1.4.0-sources.jar sample-library-1.4.0-javadoc.jar sample-library-1.4.0.pom > SHA256SUMS
```

Recipients download the files and manifest, then run:

```bash
sha256sum -c SHA256SUMS
```

This verifies multiple files together consistently. However, if the manifest is unsigned or not fetched from a trusted source, recipients still have not verified who created the manifest.

A good practice is to sign the checksum manifest. Once the manifest's signature is valid, recipients verify each file's checksum against the signed list.

Generate the manifest only after all final files have been packaged. Do not modify files after checksums have been computed.

## 13. Digital Signatures and Detached Signatures

Digital signatures use a key pair:

- Private key: kept secret by the publisher and used for signing.
- Public key: used by recipients to verify the signature.

With asymmetric signatures, the signature is created using the private key and can be verified with the corresponding public key.

A detached signature is a separate signature file, usually carrying the `.asc` suffix in OpenPGP workflows:

```text
sample-library-1.4.0.jar
sample-library-1.4.0.jar.asc
```

The `.asc` file does not contain a copy of the JAR. It holds the signature bound to the signed file's contents. If the JAR contents change, signature verification fails.

### 13.1. What Does a Signature Verify?

A valid signature indicates:

- The verified contents match the signed contents.
- The signature was created by the private key corresponding to the public key used for verification.
- The file has not changed since signing, within the cryptographic assumptions and algorithms used.

A valid signature does not by itself prove the software is safe, bug-free, or free of malware. It verifies the signing source and the integrity of the signed data.

### 13.2. Verifying the Public Key

Recipients must know who owns the public key. Do not simply download a key from the same location as the artifact and trust it immediately.

Fingerprints can be verified via an independent channel such as:

- The publisher's official website.
- Authenticated release documentation.
- An organization's key directory or key management system.
- Confirmed internal communication channels.
- Trust policies of the repository or distribution platform.

Without verifying key identity, a signature only proves the file was signed by some key, which is insufficient to confirm the intended publisher.

## 14. Signing and Verifying with GPG/OpenPGP

GPG is a commonly used tool to generate and verify detached signatures.

### 14.1. Creating a Signature

With the private key configured in the keyring:

```bash
gpg --armor --detach-sign sample-library-1.4.0.jar
```

The command produces the file:

```text
sample-library-1.4.0.jar.asc
```

You can sign the checksum manifest:

```bash
gpg --armor --detach-sign SHA256SUMS
```

Generated file:

```text
SHA256SUMS.asc
```

Private keys must be protected with a passphrase and appropriate storage. Do not commit private keys to Git, include them in source JARs, or log key material.

### 14.2. Verifying a Signature

Once you have the publisher's public key and have verified its fingerprint:

```bash
gpg --verify sample-library-1.4.0.jar.asc sample-library-1.4.0.jar
```

Or verify the manifest:

```bash
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
```

Order matters:

1. Verify the signature on the checksum manifest.
2. Verify each file's checksum against the authenticated manifest.

If the signature is invalid or a checksum mismatches, do not use the artifact until the cause is identified.

### 14.3. Signatures and Key Rotation

Signing keys can expire, be revoked, or need replacement when a key holder leaves the organization. The release process requires policies covering:

- Who is permitted to hold or use the private key.
- Where keys are stored.
- Secure backup and recovery procedures.
- How keys are rotated.
- How new key fingerprints are announced.
- How compromised or lost keys are handled.
- How to verify historical signatures after a key expires or is revoked.

If a private key is compromised, revoke or replace the key per procedure, evaluate releases signed during the window of exposure, and communicate necessary details to users.

## 15. Signing Inside JARs with `jarsigner`

Java provides the `jarsigner` tool to sign JAR contents. This is a different mechanism from detached OpenPGP signatures.

Sign a JAR:

```bash
jarsigner -keystore release-keystore.p12 -storetype PKCS12 sample-library-1.4.0.jar release-key-alias
```

Verify:

```bash
jarsigner -verify -verbose -certs sample-library-1.4.0.jar
```

JAR signing writes signature metadata inside the archive, typically under `META-INF`. The JVM or tooling can verify signatures of the signed entries.

### 15.1. JAR Signing vs. Detached Signatures

| Aspect | Detached signature | JAR signing |
|---|---|---|
| Signature location | Separate file such as `.asc` | Metadata inside the JAR |
| Scope | File signed per workflow | Signed entries inside the JAR |
| Example tool | GPG/OpenPGP | `jarsigner` |
| Distribution | Artifact and signature file | Signed JAR |
| Trust | Verify public key and fingerprint | Verify certificate chain/trust per policy |

JAR signing suits applications or systems that verify signatures at the Java archive level. Detached signatures suit verifying release files or checksum manifests across distribution platforms.

Both mechanisms can be used together if policy demands. A signature inside a JAR does not automatically replace checksums or detached signatures of the release bundle.

### 15.2. Certificates and Trust

With `jarsigner`, recipients must check the certificate chain, validity period, revocation status, and signer subject identity according to trust policy. Being told a JAR is signed does not mean the certificate is trusted.

If only a self-signed certificate is used without a way for recipients to verify its fingerprint, the signature may check integrity without establishing trusted identity.

## 16. Signing Publications with Gradle

The Gradle Signing Plugin can sign artifacts declared in a publication.

Example with Maven Publish:

```groovy
plugins {
    id 'java'
    id 'maven-publish'
    id 'signing'
}

group = 'com.example'
version = '1.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}

signing {
    sign publishing.publications.mavenJava
}
```

The Signing Plugin generates signatures for publication artifacts according to signing configuration. In real environments, configure the private key securely and follow the organization's key management scheme.

Do not hardcode private keys or passphrases directly in `build.gradle`. Retrieve them from the CI secret store or secure environment configuration. Avoid printing secret values to logs.

### 16.1. Signing Publications After Artifacts Are Finalized

Signatures must match the exact bytes of the published artifact. If another task modifies the JAR after signing, the signature becomes invalid.

The pipeline should follow this order:

1. Compile and package.
2. Generate source JAR and Javadoc JAR.
3. Generate POM/module metadata.
4. Sign publication artifacts per configuration.
5. Generate or sign the checksum manifest per workflow.
6. Publish the entire release bundle.

Exact task ordering is managed by Gradle's task graph and plugins. Confirm which files the publication actually contains and that signatures are created for the exact set of files being released.

## 17. Signing Artifacts with Maven

The Maven GPG Plugin can generate OpenPGP signatures for artifacts during build or deployment.

Example plugin configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>3.2.7</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The example above illustrates binding the sign goal to the lifecycle. Real configurations must match the plugin version, GPG executable, keyring, and the organization's private key management.

Batch mode can be used in CI:

```bash
./mvnw --batch-mode clean verify
```

Do not put passphrases directly into a committed POM. Use a secret store and secure runner configuration.

### 17.1. Signing Attached Artifacts

If source JAR and Javadoc JAR are attached prior to signing, the plugin must be configured to run at a stage where those artifacts already exist. Inspect logs and the `target` directory to verify that corresponding signature files were generated.

Do not check only the binary JAR signature and assume sources, Javadoc, and POM were signed as well.

## 18. Order of Checksum and Signature Generation

Processing order matters because any modification after signing invalidates prior signatures or checksums.

A reference sequence:

```mermaid
flowchart TD
    A["Check out exact release tag"] --> B["Build binary"]
    B --> C["Generate source artifact"]
    C --> D["Generate Javadoc and metadata"]
    D --> E["Inspect release contents"]
    E --> F["Generate checksum manifest"]
    F --> G["Sign artifacts or manifest"]
    G --> H["Upload all files"]
    H --> I["Re-download and verify"]
```

Two common approaches:

- Generate individual checksums and signatures for each artifact.
- Generate one checksum manifest covering all protected files, then sign that manifest.

The second approach reduces the number of signatures to manage and allows verifying the entire release bundle, provided the manifest lists all files. Some distribution platforms require per-artifact signatures; follow repository requirements.

Do not modify artifacts after the checksum/signing step. If even a single byte needs changing, regenerate the related checksums and signatures.

## 19. Verifying the Release Bundle After Upload

Do not verify files solely in the workspace before upload. Re-check files downloaded from the distribution location because uploads, proxies, mirrors, or storage can introduce errors.

Workflow:

1. Download binary JAR.
2. Download source JAR and Javadoc JAR.
3. Download POM/module metadata.
4. Download checksum manifest and signatures.
5. Verify public key/fingerprint.
6. Verify signatures.
7. Verify checksums.
8. Open archives and inspect required files.
9. Confirm version and classifiers.
10. Attempt to resolve dependencies from the repository like a real consumer.

Example:

```bash
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
```

After checksums pass, inspect contents:

```bash
jar --list --file sample-library-1.4.0.jar
jar --list --file sample-library-1.4.0-sources.jar
jar --list --file sample-library-1.4.0-javadoc.jar
```

If users download artifacts from a Maven repository, create a small test project declaring dependencies by coordinates to confirm repository metadata and classifiers work properly.

## 20. Structure of a Complete Release Directory

A release directory can be organized as follows:

```text
release/
├── sample-library-1.4.0.jar
├── sample-library-1.4.0.jar.asc
├── sample-library-1.4.0-sources.jar
├── sample-library-1.4.0-sources.jar.asc
├── sample-library-1.4.0-javadoc.jar
├── sample-library-1.4.0-javadoc.jar.asc
├── sample-library-1.4.0.pom
├── sample-library-1.4.0.pom.asc
├── SHA256SUMS
├── SHA256SUMS.asc
├── LICENSE
├── NOTICE
├── README.md
├── CHANGELOG.md
├── sbom.json
└── provenance.json
```

File names and counts depend on the distribution system. If the repository generates metadata or checksums automatically, avoid uploading duplicate files or incompatible formats.

For Maven repositories, the main artifact, classifiers, and POM must follow the coordinate layout. Do not rename them arbitrarily after deployment because build tools rely on `groupId`, `artifactId`, `version`, and `classifier` to resolve them.

## 21. Signing Key Management Governance

Private keys are sensitive assets. If a private key is exposed, someone else can create signatures appearing to come from the publisher.

A key management policy should specify:

- Who is authorized to sign releases.
- Which hardware security module, signing service, or secret store holds the key.
- Whether release approval is required prior to signing.
- Backup and recovery procedures.
- How keys are rotated or revoked.
- How public keys and fingerprints are published.
- How key expiration is monitored.
- How signing operations are audited.

In CI, prefer centrally managed signing mechanisms over placing private key files in repositories. If a temporary key file is needed, create it in a protected job area, restrict permissions, and delete it per procedure right after signing.

Do not share private keys via email, chat, or artifact files.

## 22. Signatures Do Not Replace Provenance and SBOM

These mechanisms answer different questions:

| Mechanism | Question |
|---|---|
| Checksum | Does the file match the reference content? |
| Signature | Which key signed the content, and has it been modified? |
| Provenance | From which source, workflow, and environment was the artifact built? |
| SBOM | Which software components are inside the artifact? |
| Test report | Which checks ran, and what were the results? |

A validly signed artifact can still contain vulnerable dependencies. An SBOM helps inventory dependencies, yet does not prove which source built the artifact. Provenance can link an artifact to a workflow, yet signatures or trust policies must be verified to trust the provenance.

A mature release process combines the appropriate mechanisms rather than using one file to substitute for all others.

## 23. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repository has only binary JAR | Source JAR generation not enabled | Configure Maven Source Plugin or Gradle `withSourcesJar` |
| Missing Javadoc JAR | Javadoc not attached or doc generation task failed | Configure Javadoc Plugin/`withJavadocJar` and check task |
| Displayed source mismatches during debugging | Source JAR came from a different revision | Build binary and sources from the same commit/tag |
| Checksum mismatch | File altered, corrupted, or stale checksum | Re-download from trusted source and inspect manifest |
| Checksum valid but publisher unknown | Only hash present, no signature or trusted reference | Verify publisher signature and fingerprint |
| GPG reports BAD signature | Artifact changed or signature does not match file | Check file pairs and re-download the release bundle |
| GPG reports missing public key | Signer's public key not imported | Fetch key from a trusted source and verify fingerprint |
| Valid signature but untrusted key | Key identity not yet verified | Check fingerprint and trust policy |
| JAR signing reports untrusted certificate | Certificate chain or trust store not configured | Verify certificate according to organizational policy |
| File changed after signing | Repackaging or metadata edit happened after signing | Finalize artifacts first, then regenerate signatures |
| Source JAR contains secrets | Local files or resources got packaged | Exclude sensitive files and rebuild source archive |
| Javadoc JAR belongs to another version | Built or uploaded stale output by mistake | Clean, build from same revision, and verify name/version |
| Checksum manifest missing files | Only listed part of the release bundle | Generate manifest from final artifact list |
| Release has POM but missing classifiers | Publication failed to attach sources/Javadoc properly | Inspect publication component and artifact attachments |

## 24. Recommended Release Workflow

A workflow suitable for a Java library:

1. Check out the exact release tag or approved commit.
2. Confirm version in build configuration.
3. Set up the correct JDK and Maven/Gradle Wrapper versions.
4. Compile, test, and run required checks.
5. Build binary JAR/WAR.
6. Build source JAR from the same revision.
7. Build Javadoc JAR and user documentation.
8. Generate POM or Gradle module metadata.
9. Attach license, notice, changelog, and SBOM if needed.
10. Inspect archive contents, classifiers, and version.
11. Generate checksums for final artifacts.
12. Sign artifacts or the checksum manifest with the release key.
13. Upload the complete release bundle to the repository/registry.
14. Re-download from the distribution site and verify signatures and checksums.
15. Record metadata, provenance, and release results.

If any artifact changes after signing, regenerate the associated checksums and signatures. If sources or documentation fail to build, do not silently substitute files from a prior release.

## 25. Key Takeaways

- A Java release bundle can include binary, source, Javadoc, POM/module metadata, checksums, signatures, and supporting docs.
- Source JARs help with reading code and debugging; they must match the exact commit and version of the binary.
- Javadoc JARs describe APIs; READMEs, user guides, migration guides, and changelogs serve separate purposes.
- Maven Source Plugin and Javadoc Plugin can attach source/Javadoc artifacts.
- Gradle Java Plugin supports `withSourcesJar` and `withJavadocJar`.
- SHA-256 checksums detect mismatched file contents, but do not by themselves authenticate publisher identity.
- Digital signatures verify signed contents and the signing key; recipients must verify public keys/fingerprints.
- Detached OpenPGP signatures differ from signatures embedded inside JARs created by `jarsigner`.
- Never put private keys into Git, source JARs, logs, or artifacts.
- Generate checksums and signatures after artifacts are finalized; do not edit files post-signing.
- Signing a checksum manifest can protect a list of multiple artifacts in a single release bundle.
- Re-verify files after downloading from the repository, not solely inside the workspace.
- Provenance, SBOM, checksums, signatures, and test reports provide distinct kinds of evidence.

## 26. Self-Check

1. Which accompanying artifacts besides the binary JAR does a Java library commonly release?
2. How does a source JAR differ in purpose from a binary JAR?
3. Why must a source JAR be generated from the same commit as the binary?
4. What are Maven Source Plugin and Gradle `withSourcesJar` used for?
5. How does a Javadoc JAR differ from a README and a migration guide?
6. What does an SHA-256 checksum help detect?
7. Why does a checksum downloaded from the same server not independently prove origin?
8. What is a detached signature?
9. How does GPG verify an `.asc` signature file?
10. How does JAR signing with `jarsigner` differ from a detached OpenPGP signature?
11. Why must a public key's fingerprint be verified?
12. Why must an artifact never be modified after generating checksums and signatures?
13. How can an entire release bundle be protected by signing `SHA256SUMS`?
14. How do SBOM and provenance differ in purpose from checksums/signatures?
15. Which files should be re-verified after uploading a release?

Once you can generate sources and documentation from the right revision, compute checksums for finalized artifacts, sign with protected keys, and verify the bundle after downloading, you have mastered preparing supporting components for a trustworthy Java release.
