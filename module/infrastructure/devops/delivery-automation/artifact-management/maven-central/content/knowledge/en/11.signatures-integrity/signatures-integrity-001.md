# Role of GPG/PGP signatures for published artifacts

## 1. Why does a JAR need a signature?

A team publishes a JVM library to Maven Central. Users download the JAR with the exact GAV coordinates and a checksum matching the accompanying file. Yet an important question remains: **who created and signed this release?** If only a hash value sits next to the JAR, users can detect whether data changed compared to the received hash value, but cannot tell from the hash alone who is responsible for that content.

OpenPGP digital signatures (commonly called GPG/PGP signatures in the Maven ecosystem) add an asymmetric-key verification layer. The publisher uses a **private key** to sign the content; recipients use the corresponding **public key** to check the signature. When the signature is valid, the recipient has proof that the inspected content matches what was signed with the corresponding private key.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, signatures are part of the workflow for publishing JVM libraries with clear provenance. They help consumers verify integrity and associate artifacts with the publisher's signing key; they also enable the release pipeline to produce a verifiable set of files after download.

After this lesson, you will be able to:

- Distinguish checksums from digital signatures and understand the limitations of each mechanism.
- Explain the roles of the private key, public key, User ID, key ID, and fingerprint.
- Create `.asc` detached signatures, publish public keys, and verify signatures with GnuPG.
- Understand Maven Central's signature requirements and how to verify files in a release.
- Integrate artifact signing into the Maven GPG Plugin or Gradle Signing Plugin.
- Manage keys, passphrases, and secrets in CI/CD without exposing private keys.

## 2. How do digital signatures work?

GPG is the common name for **GnuPG**, an implementation of the OpenPGP standard. OpenPGP defines the data format and cryptographic mechanisms; GnuPG provides tools for key generation, signing, verification, and key management.

A simple signing and verification workflow:

```mermaid
flowchart TD
    A["Publisher finalizes JAR and POM"] --> B["GPG signs using private key"]
    B --> C["Create detached .asc signature"]
    C --> D["Distribute JAR/POM and signatures"]
    E["Consumer fetches public key"] --> F["Verify fingerprint and key identity"]
    D --> G["GPG checks signature against exact file"]
    F --> G
    G --> H{"Valid signature?"}
    H -->|"Yes"| I["Content matches this key's signature"]
    H -->|"No"| J["Reject or investigate artifact"]
```

Conceptually, the signing software computes a hash digest of the data and then uses the private key to create a cryptographic signature over that value. The recipient uses the public key to check it. If even a single byte of the signed file changes, verification will fail.

An OpenPGP signature **does not encrypt the JAR** and does not hide its contents. Anyone with the artifact can read it; only verifying the signature requires the corresponding public key. This is an origin and integrity verification mechanism, not a confidentiality mechanism.

### Four concepts not to confuse

| Mechanism | What does it check? | What is needed to trust it? | Limitations |
| --- | --- | --- | --- |
| **Checksum** such as SHA-256 | Do the current bytes produce the expected hash value? | The reference hash must come from a trusted source or be independently protected | Does not prove who created the artifact |
| **OpenPGP/GPG signature** | Does the content match a signature created by the corresponding private key? | The public key and fingerprint must be verified as belonging to the expected publisher | A valid signature does not prove the code is safe or bug-free |
| **HTTPS/TLS** | Is the connection to the server protected and authenticated per TLS certificates? | Valid certificate chain and hostname | Does not by itself prove who published the artifact |
| **Provenance/SBOM** | From which source, workflow, and dependencies was the artifact built; what components does it contain? | Evidence must be properly signed, stored, and verified | Does not replace verifying artifact signatures |

For example, if both a JAR and its SHA-256 file are replaced on a compromised server, a downloader may receive the new JAR with the new checksum and the comparison will still match. If the signature was created using a private key the attacker lacks, the old signature will fail to verify against the modified JAR. However, if the private key is stolen, the attacker can sign a different artifact; hence key management is a core part of release security.

## 3. OpenPGP keys, User ID, key ID, and fingerprint

### 3.1. Key pair

A key pair consists of:

- **Secret/private key:** only the publisher is permitted to use it to create signatures. It must be protected with a passphrase and strict access controls.
- **Public key:** can be distributed to consumers. Used to verify signatures and cannot be used in place of the private key for signing.

The public key and private key are cryptographically related. Recipients use the public key to verify signatures created by the corresponding private key.

### 3.2. User ID

A User ID typically contains a name, an email address, and sometimes a comment. Illustrative example:

```text
Example Library Maintainer <release@example.org>
```

The User ID helps humans read key information. However, a name/email line on a key does not by itself prove that person owns the domain or maintains the project. Users must verify this association through an independent channel.

### 3.3. Key ID and fingerprint

A **Key ID** is a shortened identifier of a key, convenient when typing commands or configuring plugins. A **Fingerprint** is a longer identifier computed from the public key data and is the value that should be used to verify key identity.

Do not confirm a key using only the last 8 characters of the key ID. Collisions or confusion can occur with short IDs. When verifying a publisher, compare the full fingerprint through a trusted channel, such as the project's official website, signed release documentation, or a release announcement published on an independent channel.

Commands to inspect keys:

```bash
# List secret keys that the current account has permission to use
gpg --list-secret-keys --keyid-format long

# Display the fingerprint of a public key
gpg --fingerprint KEY_ID

# View the fingerprint of a downloaded public key file
gpg --show-keys --with-fingerprint publisher-public.asc
```

Replace KEY_ID with the actual key identifier. Never include secret keys or passphrases in example commands or logs.

## 4. Generating and managing signing keys

### 4.1. Installing GnuPG and confirming the tool

Install GnuPG from an official source or your OS's trusted package manager. Then confirm:

```bash
gpg --version
```

On the build machine, ensure gpg is on the PATH if the Maven or Gradle plugin is configured to invoke system-installed GnuPG. Record the tool version in the release environment so you can investigate if the signing workflow changes.

### 4.2. Generating a key pair

Interactive command:

```bash
gpg --full-generate-key
```

In the wizard, the publisher chooses a key type and length matching security policy, enters a recognizable User ID, sets a key expiration, and configures a strong passphrase. Sonatype gives a 3072-bit RSA example in their GPG guide; the actual algorithm choice must be compatible with the signing tool, Central's verifier, and organizational cryptographic policy.

Do not use fake names or emails to create an illusion of authenticity. The User ID should be consistent with the project's publishing identity; binding the User ID to the publisher still requires independent verification.

After creation, list the keys and save the fingerprint:

```bash
gpg --list-secret-keys --keyid-format long
gpg --fingerprint KEY_ID
```

Record the fingerprint in release records or the project's security documentation so maintainers and consumers have an official reference source.

### 4.3. Protecting the private key and passphrase

The private key is the capability to create signatures representing the publisher. If the key is exposed, others can sign counterfeit artifacts with that key until it is revoked or deemed untrusted.

Principles to apply:

- Never commit private keys, exported secret keys, or passphrases to Git.
- Never place plaintext passphrases in POMs, settings.xml, committed gradle.properties, or release scripts.
- Protect the GnuPG directory, key backups, and the revocation certificate with strict access permissions.
- Use a strong passphrase; consider hardware devices or agents suited to your operational model.
- Restrict which accounts, runners, and CI jobs have permission to use the signing key.
- Do not enable debug logging or print environment variables containing secrets to logs.
- Separate artifact signing privileges from tokens used to upload to the Central Portal; the two permissions serve different operations.

GnuPG usually generates a revocation certificate when creating a key. Store this copy in a safe place separate from build machines and use it only when the key needs to be revoked. Do not delete the sole copy of the revocation certificate.

### 4.4. Publishing the public key

Consumers must have the public key to check signatures. You can export the public key in ASCII-armored format:

```bash
gpg --armor --export KEY_ID > publisher-public.asc
```

Publishers can distribute the key via supported keyservers. Example from the Central guide:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys KEY_ID
```

Consumers can fetch the key:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys KEY_ID
gpg --fingerprint KEY_ID
```

Sonatype currently lists keyservers such as keyserver.ubuntu.com, keys.openpgp.org, and pgp.mit.edu in the Central GPG guide. Keyserver policies and synchronization behavior can change; check current documentation before choosing where to publish.

**A keyserver only distributes keys; it does not verify key owners by itself.** An attacker can also upload a key bearing a name or email similar to the publisher's onto a keyserver. Therefore, after receiving a key, consumers must compare the fingerprint against the value published through an independent official channel. If the two fingerprints do not match, stop trusting the key even if the User ID looks familiar.

## 5. Detached .asc signatures

### 5.1. Creating a signature

For a finalized artifact, you can create an ASCII-armored detached signature:

```bash
gpg --armor --detach-sign report-core-1.2.0.jar
```

GnuPG creates the files:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
```

--detach-sign writes the signature into a separate file, while --armor converts the signature into ASCII text for convenient storage and distribution. The .asc file does not contain a copy of the JAR; it is a signature bound to the specific contents of that JAR.

### 5.2. Verifying a signature

After downloading the JAR, signature file, and public key:

```bash
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
```

Explicitly pass both filenames: the signature file first, followed by the signed data. Do not rely on automatic filename guessing by passing only one argument.

A valid result typically contains information like:

```text
gpg: Signature made ...
gpg:                using RSA key ...
gpg: Good signature from "Example Library Maintainer <release@example.org>"
```

This is illustrative output, not fixed output across all GnuPG versions. If GPG reports Good signature while also warning that the key is not certified or the User ID is untrusted, that means the cryptographic check succeeded, yet the signer's identity has not been verified under the current trust model.

**Two steps must both be completed:** (1) verify that the signature is valid against the public key, and (2) compare that key's fingerprint with the fingerprint the publisher announced through a trusted channel. The first step alone is not enough to conclude the right publisher.

### 5.3. Signatures break when artifacts change

If a publisher signs a JAR and then edits its contents, repackages it, or runs a plugin that alters the JAR's bytes, the old signature will no longer be valid. The workflow should follow this order:

1. Finish source code, build, tests, and packaging.
2. Inspect the final JAR, POM, sources JAR, and Javadoc JAR files.
3. Generate checksums and signatures for the exact files to be published.
4. Do not modify signed files afterward.
5. Verify signatures on the exact final bundle before uploading.

Do not sign an intermediate file and then upload a different file with the same name. Having the same filename does not mean having the same byte contents.

## 6. Signature and checksum requirements when publishing to Maven Central

According to Sonatype's current publishing requirements documentation, deployed artifact files must be accompanied by GPG/PGP signatures in `.asc` form. For a typical JAR library, the file set may include:

```text
report-core-1.2.0.pom
report-core-1.2.0.pom.asc
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
report-core-1.2.0-sources.jar
report-core-1.2.0-sources.jar.asc
report-core-1.2.0-javadoc.jar
report-core-1.2.0-javadoc.jar.asc
```

Each .asc signature must correspond to the exact signed file. A JAR signature cannot substitute for a POM or sources JAR signature.

### 6.1. Sidecar checksums and .asc signatures

Sonatype currently requires .md5 and .sha1 checksums for deployed files; .sha256 and .sha512 are supported though not mandatory per the requirements page. Because MD5 and SHA-1 are no longer suitable as tamper-resistance proof in an active-adversary environment, prefer checking SHA-256 or SHA-512 as well when available.

Partial file set example:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.md5
report-core-1.2.0.jar.sha1
report-core-1.2.0.jar.sha256
report-core-1.2.0.jar.sha512
report-core-1.2.0.jar.asc
```

Distinction:

| File | Role |
| --- | --- |
| .md5, .sha1, .sha256, .sha512 | Hash digest of content to detect byte differences |
| .asc | OpenPGP signature created with the private key |

Under Central's requirements, .asc files do not need sidecar checksums; checksum files also do not need .asc signature files. Checksums and signatures do not replace each other. Even if a publishing plugin generates checksums automatically, the publisher must still ensure signatures are created and accompany every corresponding artifact/POM.

### 6.2. Central Publishing Maven Plugin does not sign in place of the GPG Plugin

central-publishing-maven-plugin helps create bundles and generate accepted checksums under default settings, but it does not automatically create all required GPG/PGP signature files. Publishers must still integrate a dedicated signing tool and inspect the output bundle.

For projects using Gradle, the Gradle Signing Plugin can sign publications and attach signatures to published files. Regardless of the tool used, check the actual file list in the bundle; do not infer that just because the publish task succeeded, every signature is present and valid.

## 7. Integrating signing with the Maven GPG Plugin

### 7.1. Plugin configuration

The Maven GPG Plugin signs the main artifact, POM, and attached artifacts for deployment. The example below uses version 3.2.8 per plugin documentation at the time of writing:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>3.2.8</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                    <configuration>
                        <bestPractices>true</bestPractices>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The plugin requires GnuPG to be installed and callable from Maven's execution environment when using the default GPG Signer. The sign goal is bound to the verify phase; when the lifecycle reaches that phase, the plugin generates signatures for the prepared artifact, POM, and attached files.

### 7.2. Passphrases on developer machines and in CI

On an interactive workstation, use gpg-agent to handle unlocking and passphrase entry via pinentry. This avoids putting secrets into commands, terminal history, or project configuration files.

In non-interactive CI, the Maven GPG Plugin supports passing the passphrase via an environment variable; the default variable name is MAVEN_GPG_PASSPHRASE in recent versions. Store this variable in CI's secret store and grant it only to protected release jobs.

Do not use:

```bash
# Do not do this: the passphrase will appear in command line/history
mvn verify -Dgpg.passphrase=plain-text-secret
```

Do not put plaintext passphrases in the POM or settings.xml. Newer plugin versions deprecate older passphrase configuration methods and recommend gpg-agent or environment variables. The bestPractices option makes the plugin reject certain unsafe secret-handling approaches; enable it and adapt your pipeline accordingly.

### 7.3. Selecting the right key when a machine has multiple keypairs

If a GPG account holds multiple keys, do not let the build pick a random key or rely on keyring order. You can specify a key name/key ID through plugin configuration or the appropriate property, then inspect logs and verify that generated signatures have the expected fingerprint.

Do not store private keys in the source repository just so the build can find them. When CI needs a key, supply key material through a secret manager or isolated signing environment, restrict read permissions, and remove it from the runner afterward per organizational policy.

## 8. Integrating signing with the Gradle Signing Plugin

Gradle includes the built-in Signing Plugin, which supports OpenPGP signatures and can sign Maven publications. Kotlin DSL example:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.example.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

This example shows the publication signing portion, not a complete configuration to publish to the Central Portal. The project still needs Maven publication configuration, sources/Javadoc, metadata, checksums, and the appropriate upload service.

In CI, you can provide the ASCII-armored key and passphrase via Gradle Project Property secret storage such as:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

Do not store real values in gradle.properties inside the repository. If you prefer using the GnuPG agent instead of in-memory PGP keys, the Gradle Signing Plugin provides the useGpgCmd() method; configuration depends on the environment and requires GnuPG on the build machine.

When calling sign(publishing.publications["mavenJava"]), Gradle creates a task to sign the publication and attaches signatures to published artifacts/metadata. After building, verify that .asc files sit next to the exact JAR and POM, and verify at least one artifact set with GPG before releasing.

## 9. Managing key expiration, rotation, and revocation

A signing key needs lifecycle governance like any critical credential:

1. **Expiration:** set a key expiration per policy, monitor the expiration date, and schedule renewal or rotation before releases are disrupted.
2. **Backup:** protect the private key, backups, and revocation certificate in separate, access-restricted locations.
3. **Rotation:** when changing keys, announce the new fingerprint via the official website/documentation and retain information about the old key so consumers can check historical releases.
4. **Revocation:** if a key is exposed or no longer safe, use the revocation certificate to revoke it, announce the revocation status, and stop signing with that key.
5. **Investigation:** identify which releases were signed during the window of potential compromise; coordinate notices and publish replacement releases if necessary.

Do not delete old keys everywhere without a plan. Consumers may need the public key and its status to verify earlier releases. Revocations must be communicated clearly so users know which signatures remain trusted under policy.

### Note on signing subkeys

OpenPGP supports subkeys to separate signing, encryption, and authentication capabilities from the primary key. The Gradle Signing Plugin supports subkeys per Gradle's documentation. However, Sonatype's current GPG documentation notes that some Maven/Central flows may not recognize signatures created by a signing subkey and advises checking verification with the primary key.

Therefore, when preparing a release for Central, test signatures using the exact tools and compatibility requirements of the publishing workflow in use. Do not arbitrarily delete or revoke a subkey currently in use without understanding the impact on distributed signatures and keys; if switching keys is needed, plan, test, and announce the appropriate fingerprint.

## 10. Verifying a release from the consumer perspective

Suppose a consumer downloads:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
report-core-1.2.0.jar.sha256
```

A reasonable verification workflow:

### Step 1. Obtain the public key and compare the fingerprint

Retrieve the key from a keyserver or a publisher-distributed file, then inspect the fingerprint:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys KEY_ID
gpg --fingerprint KEY_ID
```

Compare the full fingerprint against the value published by the publisher via an official website or independent release channel. Do not take a fingerprint from the same unverified source and treat it as independent proof.

### Step 2. Check the signature

```bash
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
```

If the signature is invalid, the public key is missing, or the key is expired or revoked, stop accepting the artifact and investigate based on the status GPG returns. If GPG reports a good signature yet the key is not trusted, complete fingerprint verification before concluding the publisher's identity.

### Step 3. Compare strong checksums

On Linux:

```bash
sha256sum report-core-1.2.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.2.0.jar -Algorithm SHA256
```

Compare the value against the SHA-256 checksum from a trusted reference source. Signatures and checksums are two complementary checks; if the signature is valid and the fingerprint matches, the signature provides strong proof of the content signed by that key. Checksums remain useful for catching download, cache, or copy corruption.

### Step 4. Check the remaining files

Repeat the process for the POM, sources JAR, Javadoc JAR, and other attached artifacts. A valid signature on the main JAR does not automatically verify the POM or sources JAR signatures.

### Step 5. Record the results

Store the GAV, download URL, fingerprint, signature status, verified checksum, GPG version, and verification timestamp in build records or the dependency governance workflow. This allows reproducing results when investigating a release months later.

## 11. Common errors when signing and verifying

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| No public key | Machine lacks the corresponding public key | Fetch the key by key ID/fingerprint and verify the fingerprint via a trusted channel |
| BAD signature | File was modified, wrong accompanying file, or signature does not belong to that artifact | Check the exact .asc/artifact pair; re-download from a trusted source and investigate if it persists |
| Good signature but trust is unknown | GPG lacks enough information to confirm the User ID belongs to the expected party | Cross-check fingerprint with an independent source; do not rely solely on name/email |
| No secret key when signing | Build machine lacks the private key or plugin uses the wrong key ID | Check keyring/secret store, fingerprint, and job access permissions |
| Bad passphrase or agent fails to unlock | Wrong passphrase, agent not loaded, or CI runs non-interactively | Check GPG agent, secret environment variables, and batch mode |
| No .asc files in bundle | Plugin not bound to lifecycle or publication not configured for signing | Check sign task, verify phase, or Signing Plugin configuration |
| Central rejects bundle for missing signature | One or more artifacts/POM lack corresponding signatures | List every file to upload and check the accompanying .asc file for each |
| Signature valid before deploy but invalid afterward | Artifact modified after signing or bundle does not use the signed output | Sign after the final packaging step and inspect the final bundle |
| Key expired/revoked | Key expired or was revoked | Check key status, update key lifecycle plan, and release announcements |
| Subkey signature rejected by Central workflow | Compatibility difference between signing tool and verifier | Check current Sonatype docs, test the toolchain, and pick a compatible config |

Never bypass signature errors just to push a release through. If the cause is not yet identified, keep the bundle unpublished and resolve it before release.

## 12. Real-world scenario: signing a release in CI/CD

The Example Platform team releases report-core:1.2.0. The pipeline has these steps:

1. Check out the reviewed commit/tag.
2. Build the JAR, sources JAR, Javadoc JAR, and POM.
3. Run unit tests, check metadata, and confirm GAV.
4. Use the release job's secret/agent to sign each artifact and POM.
5. Generate or verify checksums per Central requirements.
6. Verify signatures and fingerprint in a test environment.
7. Package the bundle, upload to the Central Portal, and handle validation status.
8. After publishing, download a copy from the public repository and re-verify signatures/checksums as a consumer.

```mermaid
flowchart TD
    A["Reviewed commit/tag"] --> B["CI build + test"]
    B --> C["JAR, POM, sources, Javadoc"]
    C --> D["Check GAV and metadata"]
    D --> E["Sign with release key"]
    E --> F["Checksums and bundle check"]
    F --> G["Verify .asc + fingerprint"]
    G --> H["Upload Central Portal"]
    H --> I["Validation and publish"]
    I --> J["Consumer-side verification"]
```

Signing keys are granted only to protected release jobs, not to every pull request. If test jobs running from external forks or untrusted code can access secrets, attackers can extract the key. Separating signing permissions from publishing permissions, using controlled runners, requiring release approvals, and limiting secret lifetime reduce the risk surface.

A signature proves content matches the signing key; provenance or attestations can add evidence about the commit, workflow, and build environment. Combining these mechanisms increases traceability, though they do not replace software testing, vulnerability scanning, or code review.

## 13. Self-check exercises

1. Why is a matching SHA-256 checksum insufficient to conclude an artifact was published by the right publisher?
2. An .asc signature verifies successfully, yet GPG warns that the key is untrusted. What must you do before accepting the publisher?
3. Why are separate signatures needed for the POM, JAR, sources JAR, and Javadoc JAR?
4. If a plugin modifies the JAR after GPG signs it, what will the verification result be? How should the build workflow be reordered?
5. In CI, why should you not pass a passphrase directly via a Maven command-line argument?
6. How can the Gradle Signing Plugin sign a Maven publication? Why should you still inspect the .asc files after building?
7. If a signing key is exposed, what must the release team do regarding the key, past releases, and consumer notifications?

**Answer hints:** (1) A hash only compares contents to a digest; it does not bind data to a publisher's identity if the hash source is unauthenticated. (2) Verify the full fingerprint via an independent channel before evaluating key identity. (3) Each file has different contents and needs a signature bound to that exact file's bytes. (4) The old signature will be invalid; finish packaging first, then re-sign and verify the final bundle. (5) The passphrase can appear in command history or logs; use an agent or secrets via a secure environment. (6) Use sign(publishing.publications["mavenJava"]); inspect output to ensure each artifact/POM has a corresponding signature. (7) Stop using the key, revoke it using the revocation certificate, issue a replacement key, and announce the affected fingerprint/release status via official channels.

## 14. Official references

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): requirements for sources/Javadoc, checksums, GPG/PGP signatures, and POM when deploying artifacts.
- [Sonatype Central — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): key generation, file signing, public key distribution, key expiration, and compatibility notes.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): integrating artifact signing into the Maven lifecycle, using gpg-agent and passphrases in CI.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): signing parameters, bestPractices, signers, and secret management.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP signing, key configuration, and signing Maven publications.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): detached signature verification syntax and notes when calling gpg --verify.
- [Sonatype Central — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): role of the Central Publishing Maven Plugin and prerequisites to prepare before upload.

**Key takeaway:** checksums show whether data matches a hash value; OpenPGP signatures show whether data matches a key's signature; a verified fingerprint binds that key to the expected publisher. In the Maven Central workflow, sign every artifact and POM after completing the build, protect private keys, inspect the final bundle, and re-verify from the consumer's perspective.
