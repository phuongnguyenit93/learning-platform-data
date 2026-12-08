# Checksums and Signatures: Integrity Checks and Source Verification

When downloading dependencies, receiving a JAR from a vendor, or building an artifact for release, two things must be determined: whether the contents have been altered compared to an approved version, and whether the artifact genuinely comes from a source or publisher you trust. **Checksums** and **digital signatures** support these two related but distinct goals.

A checksum is a hash value calculated from a file's bytes. If even a single bit changes, the hash value changes with overwhelmingly high probability. A digital signature uses a private key to sign data and a public key to verify the signature, thereby linking the artifact to the signer's identity or key. A valid checksum can prove a file matches a trusted digest; a valid signature can prove data was signed by the holder of the corresponding private key. Both are meaningful only when the source of the checksum or the public key is verified as trustworthy.

In Gradle, you can control dependencies using **dependency verification** with checksums and PGP signatures, check the Gradle Wrapper distribution with its own checksum, and inspect signed JARs with JDK tools. At release time, artifacts or publications can be signed so consumers can verify the source. These mechanisms complement TLS, dependency locking, SBOMs, and code review processes.

## 1. Integrity and Source Verification Are Two Different Goals

**Integrity** answers the question: does the current file match byte-for-byte an accepted reference copy?

**Source verification (authenticity/provenance)** answers the question: who or what system published this file, and do we trust that identity?

For example, a publisher releases a JAR file along with its SHA-256:

~~~text
order-client-1.0.0.jar
SHA256: 8f... (illustrative digest)
~~~

If you download the JAR and compute the exact digest retrieved from a trusted channel, you have evidence that the file has not changed relative to that reference copy.

However, if an attacker replaces both the JAR and the checksum file on the same compromised server, both files can still match. A checksum by itself does not identify who created the file.

A digital signature adds a link to a signing key. If the signature is valid and the public key is confirmed to belong to a publisher you trust, you have stronger evidence of the release's origin.

| Mechanism | What Does It Confirm? | What Must Be Trusted? |
|---|---|---|
| Checksum | File bytes match the reference digest | Source providing the digest |
| Digital signature | Data was signed with the corresponding private key | Signer's identity and public key |
| TLS/HTTPS | Transport channel to the server is authenticated and encrypted | Certificate chain and server hostname |
| SBOM | Components declared in the artifact/build | Generation process and SBOM accuracy |
| Provenance/attestation | Information about the artifact creation process | Issuing system and attestation signing identity |

No single mechanism guarantees software is completely safe. An artifact with valid checksums and signatures can still contain vulnerabilities or malicious code if the release source itself was compromised.

## 2. How Do Checksums Work?

Checksums are typically generated using a cryptographic hash function such as SHA-256 or SHA-512. The hash function takes file contents of arbitrary length and produces a fixed-length digest.

Example workflow:

~~~text
artifact.jar
    |
    v
SHA-256
    |
    v
256-bit digest
    |
    v
compare with trusted digest
~~~

If the file changes, the digest will typically differ. With SHA-256, the probability of two different files accidentally producing the same digest is negligibly small in practice.

Common algorithms:

| Algorithm | Usage Assessment |
|---|---|
| MD5 | Should not be used for security verification against adversaries due to known collision attacks |
| SHA-1 | Should not be used for new security goals due to practical collision attacks |
| SHA-256 | Common choice, suitable for modern integrity verification |
| SHA-512 | Strong choice, useful when systems or policies require it |

Prefer SHA-256 or SHA-512. If a legacy repository only publishes SHA-1, do not treat it as sufficient security evidence against an active adversary.

### A Digest Does Not Encrypt Content

A checksum is not encryption. Anyone with the file can compute the digest without a secret key. Nor can a digest recover the file's contents.

Checksums are useful only when the reference value comes from a trusted source and is bound to the exact artifact, version, and platform.

## 3. Computing Artifact Checksums

SHA-256 can be computed with several tools.

### Linux or macOS

~~~bash
sha256sum order-client-1.0.0.jar
~~~

On some macOS systems, you can use:

~~~bash
shasum -a 256 order-client-1.0.0.jar
~~~

### Windows PowerShell

~~~powershell
Get-FileHash .\order-client-1.0.0.jar -Algorithm SHA256
~~~

### Windows Command Prompt

~~~bat
certutil -hashfile order-client-1.0.0.jar SHA256
~~~

These commands only compute the digest of a local file. To verify it, compare the output against a digest published over a trusted channel.

Example:

~~~text
Expected SHA-256: 5b7c...9a20
Actual SHA-256:   5b7c...9a20
Result: MATCH
~~~

The values in the example are illustrative only. Never copy illustrative digests to verify real artifacts.

### Computing Checksums for Multiple Files

You can compute checksums for all artifacts in a directory:

~~~bash
sha256sum build/libs/*.jar
~~~

In PowerShell:

~~~powershell
Get-ChildItem .\build\libs\*.jar | Get-FileHash -Algorithm SHA256
~~~

When recording digests, explicitly associate them with the filename, version, and artifact type. Two files with similar names but different classifiers or platforms must have distinct digests.

## 4. Obtaining Checksums from a Trusted Source

Do not retrieve a file and its checksum from the same unprotected location and treat them as two independent pieces of evidence.

Good reference sources can be:

- Official release page over HTTPS with a valid certificate.
- Publisher's official repository.
- Independently authenticated release announcement channel.
- Reviewed metadata stored in an internal repository.
- Checksums signed with a verified release key.

If a publisher provides a separate checksum file, verify that the file comes from the right source and release. If there is a signature for the checksum file, verify the signature before trusting the digests inside.

An unsafe situation is downloading a JAR and its checksum from the same compromised mirror. An attacker can modify both so the digests still match. In such scenarios, a checksum or signature from an independent trusted source is required.

## 5. Digital Signatures and Public/Private Key Pairs

Digital signatures use a key pair:

- **Private key**: kept secret, used to generate signatures.
- **Public key**: can be distributed publicly, used to verify signatures.

High-level workflow:

~~~text
Publisher
    |
    | artifact
    v
Compute digest and sign with private key
    |
    v
Artifact + signature
    |
    | distribute
    v
Consumer
    |
    | use trusted public key
    v
Verify signature
~~~

If signed content is altered, signature verification fails. If a signature was created with a private key not matching the public key used, verification also fails.

### A Valid Signature Does Not Automatically Prove Identity

A public key can mathematically verify a signature, yet you still need to know who owns that key. If you receive the public key from the same untrusted source as the artifact, an attacker can swap both the artifact and the key.

Verify the public key's fingerprint through an independent channel, such as official release documentation, an organization's key directory, or direct confirmation per internal procedures.

Key lifecycle management is required: expiration, revocation, rotation, access control, and key compromise response procedures.

## 6. JAR Signing in the Java Ecosystem

Java supports signing JARs via the JDK's **jarsigner** tool. When signing, the tool creates metadata in `META-INF`, including the manifest and signature files.

A signed JAR typically contains files like:

~~~text
META-INF/
├── MANIFEST.MF
├── RELEASE.SF
└── RELEASE.RSA
~~~

Signature filenames and types vary depending on algorithms and configuration. The manifest contains entry digests; signature files hold signing information over the manifest or corresponding sections.

JAR signing protects signed entries inside the archive. If a signed entry is modified, added, or replaced in a way not covered by the signature, verification detects the anomaly.

### When Should a JAR Be Signed?

- Publishing Java libraries or applications externally.
- Distributing artifacts requiring publisher identity verification.
- Distributing applications in environments requiring source control.
- Meeting internal release workflows or security policies.

JAR signing does not replace checksums in all cases. They answer different questions and can be used together.

## 7. Signing a JAR with `jarsigner`

A JAR can be signed using a keystore containing a private key and corresponding certificate.

Illustrative example:

~~~bash
jarsigner \
  -keystore /secure/path/release.p12 \
  -storetype PKCS12 \
  -signedjar order-client-1.0.0-signed.jar \
  order-client-1.0.0.jar \
  release-key
~~~

The tool may prompt interactively for a password if not supplied via arguments. Never put passwords or private keys directly into commands, build scripts, committed config files, or CI logs.

In CI, private keys should be stored in a secret manager or a controlled signing service. Only release jobs should be granted permission to sign artifacts; pull request builds from untrusted code must not receive access to release keys.

A PKCS12 keystore or any format supported by the release environment can be used. The alias is the name of the entry holding the signing key in the keystore.

### Sign After Final Packaging

If an artifact is a Fat JAR or has gone through shading, relocation, resource merging, or manifest modification, sign it after all transformations are complete.

Any content change after signing can invalidate the signature. If the artifact needs to be modified, rebuild and re-sign the final version.

## 8. Verifying a JAR Signature

Using `jarsigner`:

~~~bash
jarsigner -verify -verbose -certs order-client-1.0.0-signed.jar
~~~

Strict mode can be used to treat severe signature/certificate warnings as errors:

~~~bash
jarsigner -verify -strict -verbose -certs order-client-1.0.0-signed.jar
~~~

Inspect certificates in the JAR:

~~~bash
keytool -printcert -jarfile order-client-1.0.0-signed.jar
~~~

When reading the output, check:

- Does the signature verify cryptographically?
- Are the necessary entries signed?
- Are there unsigned entries?
- Whose certificate is the signer's?
- Is the certificate expired or are there chain/trust issues?
- Does the fingerprint match an independently verified fingerprint?

A "jar verified" message does not automatically mean the certificate is trusted by the OS or organization. A self-signed certificate can still pass mathematical signature checks, but consumers need an explicit trust process for that certificate.

If using strict mode and the command returns a non-zero exit code, read the specific warnings. The signature may be invalid, the certificate chain untrusted, or the JAR may contain unsigned entries.

## 9. Verifying Certificates and Fingerprints

A certificate binds a public key to identity information. When receiving a publisher's certificate, verify its fingerprint via an independent channel.

Do not rely solely on the display name in the certificate. Names can be similar or insufficient to confirm the key owner.

Workflow:

1. Obtain the certificate or public key from the publishing source.
2. Compute or display the fingerprint.
3. Compare it against the fingerprint published via an independent trusted channel.
4. Check expiration and chain against PKI policies.
5. Check revocation status if supported by the system's workflow.
6. Record the key ID/fingerprint and verification timestamp.
7. Use the verified public key to verify the artifact.

For a JAR, certificates attached to the archive can be inspected with `keytool`:

~~~bash
keytool -printcert -jarfile order-client-1.0.0-signed.jar
~~~

If an organization uses internal certificates, consumers need an explicitly configured trust store and trust policy. Never disable certificate checking just to make a verification step pass.

## 10. Detached PGP Signatures for Artifacts

Many repositories publish detached signature files, commonly with a `.asc` extension:

~~~text
order-client-1.0.0.jar
order-client-1.0.0.jar.asc
~~~

The `.asc` file holds the PGP signature of the artifact. Consumers use GnuPG and the publisher's public key to verify it.

Example:

~~~bash
gpg --verify order-client-1.0.0.jar.asc order-client-1.0.0.jar
~~~

The output indicates whether the signature is valid with the key used. Continue verifying the key's fingerprint through a trusted channel.

If GPG reports a valid signature from an untrusted key, that only confirms the data matches the key on hand; it does not prove the key belongs to the rightful publisher.

Detached signatures are useful when artifacts are not JARs or when repositories require signing multiple file types such as POMs, module metadata, source archives, and binary archives.

## 11. How Does JAR Signing Differ from PGP Detached Signatures?

| Criterion | JAR Signing | PGP Detached Signature |
|---|---|---|
| Common tools | `jarsigner`, `keytool` | `gpg` |
| Where is signature stored? | Metadata inside the JAR | Separate signature file, e.g. `.asc` |
| Scope | Signed entries inside the JAR | Contents of the signed file |
| Artifact types | JAR | JAR, ZIP, POM, checksums, or other files |
| Verification | `jarsigner -verify` | `gpg --verify` |
| Certificate/key info | Certificate inside the JAR | Public key managed outside the artifact |

These two forms are not mutually exclusive. A project can sign JARs with `jarsigner` and simultaneously sign publication artifacts with PGP to satisfy repository or distribution workflows.

Understand the format required by consumers or repositories. An `.asc` file is not a JAR signature; conversely, signature metadata inside a JAR does not automatically replace detached signatures required by a repository.

## 12. Gradle Dependency Verification

Gradle provides **dependency verification** to validate dependencies resolved during a build before placing them on a classpath or using them.

Verification configuration is stored in:

~~~text
gradle/verification-metadata.xml
~~~

This file can contain expected checksums and trusted PGP key information. When the build resolves dependencies, Gradle compares artifacts and metadata against the configured verification data.

Dependency verification helps detect:

- Artifacts altered after the team approved them.
- A version whose contents differ from the recorded checksum.
- Artifacts missing from the verification metadata.
- Invalid signatures or signatures created by untrusted keys, if signature verification is enabled.
- Unexpected changes in module metadata, if metadata verification is enabled.

The verification metadata file should be managed in version control and reviewed alongside dependency changes.

### Checksums and Signatures in Dependency Verification

Checksums verify artifact bytes against accepted digests. PGP verification checks signatures and signing keys.

A build can use checksums without enabling signature verification. To verify PGP signatures, the proper public keys must be configured and trusted. Not every repository provides signatures for every artifact.

## 13. Generating Initial Verification Metadata

Gradle can generate the verification metadata file using the option:

~~~bash
./gradlew --write-verification-metadata sha256 build
~~~

To collect both SHA-256 checksums and PGP signature details when provided by the repository:

~~~bash
./gradlew --write-verification-metadata sha256,pgp build
~~~

The command must execute the tasks/configurations that resolve the dependencies the team wants under verification scope. A single build command does not necessarily resolve every configuration across the entire repository; dependencies used only in unexecuted tasks or source sets may not appear in the metadata file.

After generating the file:

1. Open `gradle/verification-metadata.xml`.
2. Inspect the added modules and artifacts.
3. Check checksums and key IDs.
4. Verify artifact sources and key fingerprints through independent channels.
5. Remove or adjust unwanted entries per policy.
6. Commit the file after review.

**Do not automatically trust every newly generated value.** If the machine or repository was compromised when running the generation command, Gradle could record checksums of untrusted artifacts. Metadata generation only gathers values; source verification and review remain necessary.

## 14. Structure of `verification-metadata.xml`

A condensed file can look like this:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<verification-metadata>
    <configuration>
        <verify-metadata>true</verify-metadata>
        <verify-signatures>false</verify-signatures>
    </configuration>
    <components>
        <component group="com.example" name="json-core">
            <artifact name="json-core-2.4.0.jar">
                <sha256 value="DIGEST_DA_XAC_MINH"/>
            </artifact>
        </component>
    </components>
</verification-metadata>
~~~

The digest in the example is a placeholder, not a usable checksum. Real files are generated by Gradle and must be reviewed.

Key sections:

- **configuration**: controls metadata and signature verification.
- **components**: declares modules and artifacts to verify.
- **artifact**: specifies the artifact filename.
- **sha256** or other algorithms: expected digest.
- **trusted-keys**: list of trusted PGP keys.
- **trusted-artifacts**: pattern-based exceptions for artifacts exempted from verification, to be used very sparingly.

### Enabling Metadata Verification

Property:

~~~xml
<verify-metadata>true</verify-metadata>
~~~

instructs Gradle to verify module metadata such as POMs or Gradle Module Metadata against declared verification data.

Metadata matters because it controls the dependency graph. An altered POM or `.module` file can cause consumers to receive different dependencies even if the main JAR is unchanged.

### Enabling Signature Verification

Property:

~~~xml
<verify-signatures>true</verify-signatures>
~~~

enables PGP signature verification according to verification configuration. When enabled, repository-provided signatures and matching trusted keys are required. If an artifact lacks a signature or its key is untrusted, the build can fail.

Do not blindly enable signature verification if repositories do not supply signatures. Define the policy for dependencies and use checksum verification where that is the accepted evidence.

## 15. Trusted Keys and PGP Key Management

Gradle dependency verification can record trusted PGP keys in the `trusted-keys` section of verification metadata.

Illustrative example:

~~~xml
<trusted-keys>
    <trusted-key id="0123456789ABCDEF"/>
</trusted-keys>
~~~

The key ID here is illustrative only. Real files must use verified keys.

Notes:

- Short key IDs may be insufficient to uniquely distinguish keys; verify full fingerprints.
- Keys can expire, be revoked, or be replaced.
- Publishers may use multiple keys across different releases.
- During key rotation, update metadata only after verifying the new key.
- Do not add a key simply because Gradle suggests it in logs without checking the source.
- Do not use broad `trusted-artifacts` rules to bypass checks across whole dependency groups.

If an artifact's signature changes keys, verify the key rotation notice from the publisher via an independent channel before updating `trusted-keys`.

## 16. Dependency Verification and Metadata Verification

JAR artifacts hold bytecode/resources. POMs and Gradle Module Metadata describe the dependency graph, versions, variants, and constraints.

If you verify only JARs without verifying metadata, an attacker can alter a POM or `.module` file to pull in malicious dependencies or alter the graph.

Therefore, for builds with high security requirements, consider verifying metadata as well:

~~~xml
<configuration>
    <verify-metadata>true</verify-metadata>
</configuration>
~~~

Gradle needs corresponding verification metadata for comparison. When metadata is intentionally updated, changes must be reviewed just like dependency code changes.

Metadata verification can cause a build to fail when a repository updates valid metadata while the old checksum has not been updated. That is a signal to review, not a reason to immediately turn off verification.

## 17. Updating Verification Metadata When Upgrading Dependencies

When intentionally upgrading a dependency version, checksums and metadata may change. Safe workflow:

1. Create a branch for the dependency change.
2. Check release notes and publishing source.
3. Run the build with the option to write verification metadata for the new version.
4. Inspect the diff of `gradle/verification-metadata.xml`.
5. Verify checksums or PGP keys against trusted sources.
6. Inspect the dependency graph before and after.
7. Run tests and build relevant consumer projects.
8. Review metadata changes alongside the version update.
9. Commit the metadata file once the artifact is approved.

Do not delete the entire `verification-metadata.xml` just to make a build pass. That removes verification policy for every dependency.

If a dependency was republished at the exact same coordinates/version with different content, investigate why. Do not automatically update the checksum to accept the new artifact; changing content under the same version can be a sign of repository overwriting or supply chain compromise.

## 18. Verifying Gradle Wrapper Distribution with SHA-256

Gradle Wrapper downloads a Gradle distribution from the URL in:

~~~text
gradle/wrapper/gradle-wrapper.properties
~~~

You can declare the SHA-256 checksum of the distribution ZIP:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=SHA256_DA_XAC_MINH
~~~

When the Wrapper downloads the distribution, it checks the downloaded file against the declared checksum. If it does not match, the Wrapper halts instead of proceeding with the wrong distribution.

The value `SHA256_DA_XAC_MINH` is a placeholder only. Obtain the official checksum matching the exact distribution file and version from a trusted Gradle source, and verify it per organizational policy.

### Distinguishing Wrapper Checksum from Dependency Verification

| Mechanism | Target Checked |
|---|---|
| `distributionSha256Sum` | Gradle distribution ZIP downloaded by the Wrapper |
| dependency verification | Dependencies and metadata resolved by Gradle |
| `jarsigner` | Signed entries inside a JAR |
| `gpg --verify` | File signed with a detached PGP signature |
| `sha256sum`/`Get-FileHash` | Digest of a specific file |

The Wrapper checksum does not verify project dependency JARs. Dependency verification does not replace the Gradle distribution checksum either.

### `gradle-wrapper.jar` Also Needs Protection

The Wrapper JAR is bootstrap code committed to the repository. `distributionSha256Sum` applies only to the distribution ZIP, not to `gradle-wrapper.jar`.

Obtain the Wrapper JAR from a trusted Wrapper generation process, review changes to this file, and apply integrity checks per organizational policy. Do not accept an unknown Wrapper JAR simply because the distribution checksum still matches.

## 19. Checksums and Signatures in the Gradle Release Workflow

If a library is published to a Maven repository, the Gradle Signing plugin can be used to generate signatures for publications.

Kotlin DSL example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.example"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "order-client"
        }
    }
}

signing {
    useGpgCmd()
    sign(publishing.publications["mavenJava"])
}
~~~

The Signing plugin integrates with publications to generate corresponding signatures for signed artifacts and metadata. Actual configuration depends on GPG tooling, keys, and repository requirements.

With GPG command mode, the release environment needs GPG and the private key configured securely. Never commit private keys or passphrases into the repository.

You can inspect generated tasks:

~~~bash
./gradlew tasks --all
~~~

After publishing to a test repository, confirm signature files are created and verify them using a trusted public key. Do not just verify that the sign task succeeded; verify the published artifact itself.

## 20. Storing Signing Keys Securely in CI

Private keys are sensitive assets. If exposed, an attacker can create artifacts or metadata with signatures that look like legitimate releases.

Principles:

- Store private keys in a secret manager or dedicated signing system.
- Grant access only to protected release jobs.
- Never place private keys in Git, build logs, intermediate artifacts, or shared images.
- Restrict who has permission to trigger release workflows.
- Separate pull request testing jobs from release signing jobs.
- Use short-lived credentials or a signing service if supported.
- Have a revocation and rotation plan ready if compromise is suspected.
- Maintain audit logs for signing operations.
- Verify fingerprints of public keys published to consumers.

Do not pass keystore passwords on the command line because they can appear in process lists or logs. Prefer CI secret handling and key input mechanisms supported by plugins/tools.

## 21. Verifying Artifacts After Packaging

Artifacts must be verified at the right point in the release flow. If a build produces a JAR, and a subsequent step edits the manifest, recompresses, or merges resources, the old signature is no longer valid.

A safe flow:

~~~text
Compile + Test
     |
     v
Package final JAR
     |
     v
Compute checksum
     |
     v
Sign final artifact
     |
     v
Verify signature and checksum
     |
     v
Publish immutable artifact
~~~

The order may vary depending on repository metadata signing workflows, but signatures must cover the exact final contents that consumers download.

After signing:

- Do not modify the JAR.
- Do not add resources.
- Do not change the manifest.
- Do not repack the archive.
- If contents must change, create a new artifact and re-sign.
- Recompute the checksum of the final file.
- Store signatures and checksums tied to the exact version.

For Fat JARs, sign after Shadow or the packaging tool completes merging and relocation.

## 22. TLS Does Not Replace Checksums or Signatures

HTTPS protects the connection to the repository and authenticates the server via its certificate chain. That is crucial, but does not by itself prove an artifact is the exact release intended by the publisher.

A legitimate repository can be compromised; a publish account can be hijacked; an artifact can be released by mistake. TLS protects the connection to that server, but does not detect malicious content already published beforehand.

Combine multiple layers:

- HTTPS to protect transport.
- Dependency verification to verify artifacts and metadata.
- Signatures to bind artifacts to release keys.
- Version locking/constraints to control dependency selection.
- Reviews and provenance to understand build origins.
- SBOMs to describe components in artifacts.
- CI policies to ensure checks run prior to release.

## 23. Dependency Locking Complements Checksums

Dependency locking records the actual resolved versions for configurations. It ensures subsequent builds use the same locked versions within the scope of managed lock state.

Example enabling dependency locking for configurations:

~~~kotlin
configurations.configureEach {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Write the lock state:

~~~bash
./gradlew dependencies --write-locks
~~~

Dependency locking controls **which version is chosen**. Checksum verification controls **artifact contents at that version**.

The two mechanisms complement each other:

| Control | What Does It Protect? |
|---|---|
| Version lock | Prevents the version graph from changing unexpectedly |
| Checksum verification | Detects artifact bytes differing from accepted digests |
| PGP signature | Verifies signatures and signing keys |
| Metadata verification | Detects changes in dependency metadata |
| Wrapper checksum | Verifies the Gradle distribution ZIP |

A lockfile does not prove a JAR's contents were not swapped under the same coordinates/version. A checksum does not determine which version should be chosen. Use both when build policy requires it.

## 24. SBOM and Provenance Complement Verification

**SBOM** (Software Bill of Materials) lists the software components included in a product. It helps answer which libraries and versions an artifact contains.

**Provenance** describes the origin and process that built an artifact, such as repository, commit, workflow, builder, and environment details.

Checksums and signatures do not replace SBOMs or provenance:

- Checksums verify bytes.
- Signatures verify a key's signature.
- SBOMs describe components.
- Provenance describes the build process and source.
- Reproducible builds allow comparing outputs across builds under equivalent conditions.

An artifact with a valid signature can still be built from untrusted source code. Therefore, source verification must consider the signer, source repository, commit, workflow, and release permissions.

## 25. Common Verification Errors

| Symptom | Possible Cause | Remediation |
|---|---|---|
| SHA-256 mismatch | Wrong file downloaded, tampered artifact, or digest taken from wrong version | Verify name/version, re-download from official source, and verify digest via independent channel |
| PGP signature invalid | File altered or signature does not match artifact | Check exact `.asc` file and artifact, verify download source |
| Signature valid but key untrusted | Public key not yet verified or trust not configured | Independently verify fingerprint, then update trust policy |
| JAR has unsigned entries | Unsigned entries exist or archive was modified after signing | Inspect contents and re-sign final artifact |
| `jarsigner` reports certificate chain warning | Self-signed certificate, missing intermediate, or CA absent from trust store | Verify chain and configure trust per policy |
| Gradle reports verification metadata missing | New dependency lacks entry in verification file | Verify source, generate metadata, and review diff |
| Gradle reports checksum mismatch | Artifact differs from accepted digest | Stop release, verify artifact/repository; do not blindly update checksum |
| Gradle cannot find PGP signature | Repository does not provide signature or artifact is unsigned | Confirm policy; use verified checksum or request publisher provide signatures |
| Wrapper reports distribution checksum mismatch | Downloaded ZIP does not match configured digest | Check URL, proxy/cache, and official checksum |
| Build fails after enabling metadata verification | POM or `.module` changed compared to recorded metadata | Review metadata changes and verify dependency graph before updating |
| Build fails on release key rotation | Old trusted key no longer matches | Verify key rotation via independent channel, then update `trusted-keys` |
| Signature invalidated after packaging | JAR edited after signing | Re-sign artifact after final packaging step |

Do not handle a checksum mismatch by immediately overwriting with the new digest. It is a security signal requiring investigation.

## 26. Dependency Verification Workflow in a Gradle Project

An applicable workflow:

1. Identify direct dependencies and versions needed by the build.
2. Use official repositories over HTTPS.
3. Enable dependency verification in Gradle.
4. Generate verification metadata with SHA-256; collect PGP when provided by the repository.
5. Independently verify fingerprints of publisher keys.
6. Review and commit `gradle/verification-metadata.xml`.
7. Enable metadata verification if POMs and Gradle Module Metadata need protection.
8. Enable dependency locking to fix selected versions.
9. Verify the Gradle Wrapper distribution with `distributionSha256Sum`.
10. Run builds in CI with the same verification policy.
11. When dependencies are upgraded, review changes in checksums, signature keys, and the dependency graph.
12. Never disable verification to bypass unexplained failures.

Initial metadata generation command:

~~~bash
./gradlew --write-verification-metadata sha256,pgp build
~~~

Once the file is reviewed and committed, normal builds will use that metadata to verify dependencies. Run any additional tasks needed to resolve configurations not reached by the initial command.

## 27. Artifact Verification Workflow Before Release

For artifacts produced by the project itself:

1. Run tests and build from a reviewed source/commit.
2. Produce the final artifact in a controlled release environment.
3. Compute SHA-256 or SHA-512 for the artifact.
4. Sign the artifact using a securely managed release key.
5. Verify the signature using a trusted public key.
6. Check the certificate, fingerprint, and trust status.
7. Store checksums, signatures, and metadata alongside the release.
8. Publish the artifact to a repository under an immutable release workflow.
9. Download the artifact from the repository like a consumer and verify again.
10. Store release logs, commit, builder identity, and provenance per policy.

Re-checking the file after downloading from the repository confirms the artifact was stored and distributed identically to the signed copy.

## 28. Key Principles to Remember

- Checksums verify file bytes against a trusted digest; they do not by themselves verify publisher identity.
- Digital signatures bind content to a private key; public keys/fingerprints must be verified through an independent channel.
- Prefer SHA-256 or SHA-512; avoid MD5 or SHA-1 for new security goals.
- Compute checksums with `sha256sum`, `shasum`, `Get-FileHash`, or `certutil` and compare against the exact version's digest.
- JAR signing uses `jarsigner`; PGP detached signatures use `gpg --verify`.
- Signature verification must check both signed contents and certificate/key trust.
- Sign JARs after all packaging, resource merging, and relocation steps complete.
- Gradle dependency verification stores policy in `gradle/verification-metadata.xml`.
- Generating metadata with `--write-verification-metadata` is only a collection step; verify sources and review before trusting.
- Enable `verify-metadata` when both POMs and Gradle Module Metadata need protection.
- `distributionSha256Sum` protects the Gradle Wrapper distribution ZIP, not dependency JARs or the wrapper JAR.
- Dependency locking fixes versions; checksum verification fixes contents; signatures verify release keys.
- TLS, SBOMs, provenance, and reproducible builds complement checksums/signatures.
- Never ignore checksum mismatches or update new digests before investigating.
- Keep private keys in a secret manager or signing service; never commit or print secrets to logs.
- Verify artifacts after downloading from repositories to ensure consumers receive the exact released build.

Checksums and signatures are two essential layers in build security. Checksums detect content altered relative to a reference; signatures verify that an artifact was signed by a key the organization trusts. By combining Gradle dependency verification, Wrapper checksums, JAR/PGP signatures, dependency locking, and controlled CI processes, teams can detect unexpected dependency changes and protect the artifacts they release.
