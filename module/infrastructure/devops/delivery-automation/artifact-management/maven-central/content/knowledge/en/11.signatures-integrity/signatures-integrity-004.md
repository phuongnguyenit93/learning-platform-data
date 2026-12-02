# Publishing the public key and checking signature verification capability

When publishing a JVM library to Maven Central, the publisher needs to help consumers verify whether an artifact is indeed the content signed by the expected release key. A common mechanism in the Maven ecosystem is **OpenPGP digital signatures** accompanying artifacts as detached signatures. To verify a signature, the recipient must obtain the corresponding public key and verify that the key truly belongs to the publisher.

Therefore, the work does not stop at running a signing command. The team must generate and protect a key pair, publish the public key where it can be retrieved, verify the fingerprint through a trusted channel, sign the right release files, and test verification from an independent environment. This is part of the workflow for ensuring artifact integrity and provenance.

## 1. Digital signatures, public keys, and checksums

OpenPGP uses a cryptographically related key pair:

- **Private key:** kept secret and used to create signatures. Only authorized people or systems may use it.
- **Public key:** distributed to recipients to verify signatures created by the corresponding private key.
- **Fingerprint:** a cryptographic digest identifying the public key, used to recognize the key and cross-check it via an independent channel.

When signing a file, the tool generates a signature from the file contents and private key. Recipients use the public key to check whether the signature matches the contents they hold.

~~~text
Publisher
    |
    | 1. Build artifact
    v
date-kit-1.2.0.jar
    |
    | 2. Sign with private key
    v
date-kit-1.2.0.jar.asc

Consumer
    |
    | 3. Fetch public key and verify fingerprint
    v
Publisher's public key
    |
    | 4. Verify signature against downloaded artifact
    v
Verification result
~~~

### How do signatures differ from checksums?

| Mechanism | What does it check? | Limitations |
| --- | --- | --- |
| SHA-256/SHA-512 checksum | Whether file contents match the provided hash value | If an attacker replaces both the artifact and the checksum at the same source, the checksum does not prove who published the file |
| OpenPGP signature | Whether file contents match a signature created by the corresponding private key | Requires verifying the fingerprint and the link between the public key and the publisher |

Checksums are useful for detecting transmission errors or data changes. Digital signatures add cryptographic proof of which key signed the content. The two mechanisms complement rather than replace each other.

A valid signature also **does not by itself prove the software is safe**. It proves the content matches a key's signature; recipients must still determine whether that key belongs to a trusted publisher and whether that version fits their needs.

## 2. Generating and identifying an OpenPGP key pair

The release team can use GnuPG (GPG) to generate and manage OpenPGP keys. Interactive command example:

~~~bash
gpg --full-generate-key
~~~

In the wizard, choose the key type, length, or parameters per security policy and publishing tool compatibility. Create a user ID reflecting an appropriate publishing identity; set a strong passphrase for the private key if required by your workflow. The name/email info in the user ID is identifying metadata and does not by itself prove Maven namespace ownership.

After creating the key, list secret keys:

~~~bash
gpg --list-secret-keys --keyid-format LONG
~~~

View the key's fingerprint:

~~~bash
gpg --fingerprint YOUR_KEY_ID
~~~

Replace YOUR_KEY_ID with the actual key ID or fingerprint. When recording a key, store the **full fingerprint**, algorithm, creation date, expiration date (if any), responsible owner, and key status. Do not record only the last few characters of the key ID because short values can cause ambiguity.

### Choosing a key for the release workflow

Before using a key in CI/CD, agree on:

1. Who owns and manages the release key?
2. Where is the key stored, and who is authorized to use it?
3. What passphrase or equivalent protection mechanism is in place?
4. Does the key have an expiration date and review schedule?
5. Who can revoke the key if compromise is suspected?
6. Through which channels is the fingerprint announced for consumers to verify?

For organizations, have a handover procedure when a maintainer leaves the team or release ownership changes. Never leave a release key existing only on a personal laptop with no maintenance or recovery plan.

## 3. Exporting and publishing the public key

The public key can be exported in ASCII-armored format for easy exchange and uploading to key distribution services:

~~~bash
gpg --armor --export YOUR_KEY_ID > public-key.asc
~~~

The public-key.asc file contains the public key; it does not contain the private key. You can provide this file in release documentation or upload the key to a public keyserver as required by the Maven Central workflow.

Example sending the key to an OpenPGP keyserver:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys YOUR_KEY_ID
~~~

The address above is an example of a public keyserver. Check Maven Central guidelines and organizational policy to select an accepted service at release time. Keyservers can synchronize slowly; a successful upload does not guarantee every recipient machine can retrieve it immediately.

### Publishing a key does not equal verifying identity

Keyservers primarily distribute key data. A key appearing on a keyserver **does not by itself prove** the key owner is the organization named in the user ID. Someone else can also create a key with the same name or email.

Consumers must verify the fingerprint from an independent, trusted channel, such as:

- The project's official security documentation or release page.
- An organizational page governed by the namespace owner.
- A release announcement channel controlled by the organization.
- An approved internal record published to consumers.

Do not take the fingerprint from the newly downloaded key file itself and treat that as independent evidence. If the artifact, public key, and fingerprint all come from the same compromised source, recipients have no basis to tell a real key from a fake one.

### Checking a published key

Download the key by fingerprint from the keyserver:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_FULL_FINGERPRINT
~~~

Then inspect the fingerprint:

~~~bash
gpg --fingerprint YOUR_FULL_FINGERPRINT
~~~

Compare the full received fingerprint with the value published through an independent channel. If they do not match, stop trusting that key to verify the release.

## 4. Signing artifacts with detached OpenPGP signatures

For a published artifact, the detached signature typically carries a .asc extension. Example:

~~~text
date-kit-1.2.0.jar
date-kit-1.2.0.jar.asc
~~~

Detached signatures allow distributing the signature separately from the original file. Recipients need both files to verify.

### Signing manually with GPG

Example creating an ASCII-armored signature:

~~~bash
gpg --armor --detach-sign \
  --output date-kit-1.2.0.jar.asc \
  date-kit-1.2.0.jar
~~~

Do not edit JAR contents after signing. If the artifact changes by even one byte, the old signature can no longer verify.

In an actual release, sign all files required by the publishing workflow, typically including the POM, main JAR, sources JAR, Javadoc JAR, and related artifacts. Inspect the final file list in publication/staging instead of signing only the main JAR and assuming the entire release is signed.

### Checking the signature immediately after creation

~~~bash
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

The command must report a valid signature against the corresponding key. Then check the fingerprint of the key used and compare it with the announced release fingerprint. A Good signature result only confirms the cryptographic relation between signature and key; it does not by itself confirm the identity of the person or organization owning the key.

## 5. Integrating artifact signing in Maven

Maven can use maven-gpg-plugin to sign artifacts produced during the lifecycle. Example configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>YOUR_APPROVED_PLUGIN_VERSION</version>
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
~~~

Replace YOUR_APPROVED_PLUGIN_VERSION with a version approved and pinned by the project. Configuration of the key, GPG executable, agent, and passphrase depends on the environment; consult the documentation of the plugin in use. Never place passphrases or plaintext private key contents in pom.xml.

Run the lifecycle:

~~~bash
mvn clean verify
~~~

If the execution is bound to the verify phase, Maven runs the signing goal in that phase after earlier phases. Inspect the target directory to confirm .asc files are generated for the proper artifacts. If the project has multiple modules, check each publication/module instead of checking only the root directory.

### Using GPG agent or CI secrets

The Maven GPG plugin can invoke GnuPG on the build machine. In CI, configure an agent or mechanism to load the private key/passphrase from a secret store per plugin and OS guidance. Never pass the passphrase via command-line arguments that could appear in process lists or logs. Never commit the private key to the repository.

If the Central Publishing Maven Plugin handles packaging and upload, signing must still be configured and checked per supported workflow. Do not assume that merely installing a publishing plugin automatically produces valid signatures.

## 6. Integrating artifact signing in Gradle

Gradle provides the Signing Plugin to sign publications. With Maven Publish, you can sign a MavenPublication:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "org.example.tools"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

When the Signing Plugin is configured, Gradle creates signatures for artifacts belonging to the specified publication. If the publication includes sources/Javadoc JARs attached to the Java component, those related artifacts must also be checked in the signing output.

### Loading keys in memory in CI

The Signing Plugin supports in-memory PGP keys. The example below reads data from environment variables supplied by a secret store:

~~~kotlin
val signingKey = providers.environmentVariable("SIGNING_KEY").orNull
val signingPassword = providers.environmentVariable("SIGNING_PASSWORD").orNull

signing {
    if (signingKey != null && signingPassword != null) {
        useInMemoryPgpKeys(signingKey, signingPassword)
        sign(publishing.publications["mavenJava"])
    }
}
~~~

SIGNING_KEY in the example is the protected private key content in the format required by the Gradle Signing Plugin; SIGNING_PASSWORD is the corresponding passphrase. Never write these two values to Git, logs, or artifacts. Explicitly define pipeline behavior when environment variables are missing: a release job should fail if signing is mandatory, rather than silently publishing unsigned.

For projects with multiple publications, explicitly specify which publications must be signed and verify each publication produces the full set of signature files. If using a dedicated Central Portal plugin, integrate the Signing Plugin with the publishing plugin according to the documentation for the version in use.

## 7. Verifying signatures from an independent environment

Do not check signatures only on the machine that generated them. Include a verification step from a clean directory or machine where the artifact and public key are downloaded like a real consumer.

### Verification workflow

1. Download the artifact and .asc signature file from the repository.
2. Fetch the public key by its announced fingerprint.
3. Verify the key's fingerprint.
4. Verify the signature for each signed file.
5. Compare checksums if provided by the release.
6. Record the result and the fingerprint used.

Example with a JAR:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_FULL_FINGERPRINT
gpg --fingerprint YOUR_FULL_FINGERPRINT
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

The key-fetching command is just an example; use a keyserver accepted by your current workflow. Before trusting the outcome, compare the printed fingerprint with the value published on an independent official channel.

### Verifying multiple files

For a release with POM, main JAR, sources, and Javadoc:

~~~bash
gpg --verify date-kit-1.2.0.pom.asc date-kit-1.2.0.pom
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
gpg --verify date-kit-1.2.0-sources.jar.asc date-kit-1.2.0-sources.jar
gpg --verify date-kit-1.2.0-javadoc.jar.asc date-kit-1.2.0-javadoc.jar
~~~

The list must match the module's actual artifacts. A POM/BOM-only module may have no main JAR; do not build a check assuming a JAR exists for every publication type.

### Verifying checksums

If the repository provides SHA-256:

~~~bash
sha256sum date-kit-1.2.0.jar
~~~

Compare the result with the published checksum value. On Windows, you can use Get-FileHash with the SHA256 algorithm. Checksums help detect content mismatches; signatures remain the cryptographic proof of the signing key.

## 8. Correctly interpreting verification results and trust models

GPG can output messages such as:

| Result | Meaning | Action required |
| --- | --- | --- |
| Good signature | Signature is valid against the public key in use | Cross-check fingerprint and key trust source |
| BAD signature | Content does not match signature or signature does not correspond | Stop using the artifact; re-download and investigate changes |
| No public key | Required public key is not yet in the keyring | Fetch key from an appropriate source, check fingerprint, then re-verify |
| Expired key/signature | Key or signature expired per OpenPGP metadata | Check signing time, key status, and acceptance policy |
| Revoked key | Key was revoked | Inspect revocation notice and determine if the release remains trusted |
| Good signature with trust WARNING | Signature is valid yet keyring lacks corresponding trust level | Verify fingerprint via an independent channel; do not skip identity verification |

A public key downloaded from a keyserver may carry a user ID naming a company, email, or maintainer. That user ID line is insufficient to prove ownership. Always verify the fingerprint via an independent channel, especially when installing artifacts into production systems.

**Signature validity and key trustworthiness are two separate evaluations.** A signature can be mathematically valid while created by a key that does not belong to the publisher users expect.

## 9. Managing key expiration, rotation, and revocation

Release keys must be governed across their entire lifecycle:

- Track expiration dates and renew keys before releases are needed.
- Announce new fingerprints via official channels when rotating keys.
- Maintain records linking releases, fingerprints, and signing times.
- Store private keys in a controlled environment; restrict who has signing rights.
- Have a revocation plan if a key is exposed or no longer authorized for use.

### When a key is exposed

If there is evidence or reasonable suspicion that a private key has been compromised:

1. Stop using the key to sign new releases.
2. Revoke the key using the proper OpenPGP process; publish the revocation certificate across key distribution channels.
3. Announce the affected fingerprint and discovery time to consumers.
4. Generate or provision a new key per organizational policy.
5. Publish the new fingerprint and verify key management authority.
6. Update CI/CD, Maven/Gradle configurations, and verification procedures.
7. Audit releases signed during the window of potential compromise and assess whether re-release or advisory notices are required.

Never merely delete a public key from a keyserver and assume the key is invalidated. Keyservers may retain key data; a revocation certificate informs recipients of the key's status. Revocation does not erase the history of previously created signatures.

### When a key expires

An expired key does not necessarily mean every signature created before expiration becomes invalid. Consider signing time, signature metadata, revocation status, and the organization's or consumer's verification policy. Do not arbitrarily extend expiration dates or ignore warnings without a governance decision.

## 10. Integrating signature verification into CI/CD

A release pipeline can be divided into stages:

~~~text
Check out exact tag/revision
          |
          v
Build JAR, POM, sources, Javadoc
          |
          v
Test and inspect artifact contents
          |
          v
Sign with protected key
          |
          v
Verify signatures and fingerprint
          |
          v
Publish to Central
          |
          v
Re-download artifact and verify independently
~~~

### Checks to automate

1. Release jobs receive the private key and passphrase from a secret store.
2. Artifacts and signatures are generated from the same revision and same version.
3. Every file in the release list has a signature per policy.
4. GPG verification succeeds before upload.
5. The signing fingerprint matches the fingerprint configured/approved for the release.
6. After publishing, re-download artifacts and signatures from the repository and re-verify.
7. Log results, GAVs, checksums, and fingerprints; never log tokens or private keys.

CI can use a temporary keyring during the job and delete it upon completion. Secret access should be restricted to protected release workflows; never grant private keys to pull requests from forks or unreviewed code.

If the pipeline uses Central Portal and checks publication status, distinguish signing errors from upload, validation, or publish errors. A valid signature does not guarantee POM/metadata meets all release criteria; conversely, a successful upload does not replace checking signatures and fingerprints.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Public key not found during verify | Key not imported or keyserver not yet synced | Fetch key by full fingerprint from a supported keyserver, inspect fingerprint, and retry |
| Good signature but unsure who owns the key | Relied solely on user ID inside key or keyserver | Cross-check fingerprint with an independent official channel |
| BAD signature | Artifact edited after signing, wrong signature file, or wrong version downloaded | Check filename, GAV, download time, and re-sign from final artifact if unpublished |
| Main JAR signature valid yet release lacks POM signature | Pipeline signed only one file | Check entire artifact list and signing config for all publications |
| GPG prompts for passphrase in CI and fails | Agent/keyring not loaded properly or secret missing | Inspect GPG config and secret mapping without printing secrets |
| Maven does not generate .asc | Plugin did not run, wrong execution/phase, or key not found | Check signing goal, verify phase, key ID, and redacted logs |
| Gradle publication lacks signatures | Publication not registered with Signing Plugin or key not loaded | Check sign(publication), in-memory key, and output files |
| Keyserver does not return newly uploaded key | Sync delay or wrong fingerprint/keyserver | Re-check later, use an appropriate keyserver, and compare fingerprints |
| Key expired or revoked | Key lifecycle management was not performed | Check key metadata, revocation notices, and key rotation procedure |
| Checksum matches yet signature fails | Checksum does not prove signing origin; artifact or signature may have changed | Stop using it; re-verify artifact source and key |

When investigating, retain the artifact name, GAV, fingerprint, and error messages free of secrets. Never send private keys, passphrases, or publishing tokens to support staff asking them to test.

## 12. Practice exercises

### Exercise 1: Is a valid signature enough to trust?

You download a JAR and `.asc` file from a repository. GPG reports Good signature, yet the key's fingerprint does not match the fingerprint published on the official project page.

**Question:** Should you use the artifact?

**Answer:** No. A valid signature only confirms content matches the key used. A fingerprint mismatch means the key has not been verified as belonging to the expected publisher. Stop and investigate the key and artifact sources.

### Exercise 2: Distinguishing checksums and signatures

A mirror supplies a JAR and a SHA-256 file; both match upon download. No OpenPGP signature exists.

**Question:** Can you conclude the JAR was published by the expected organization?

**Answer:** No. The checksum shows the JAR matches the supplied hash value, but if both artifact and checksum came from an altered source, the publisher cannot be proven. Independently verified signatures and fingerprints are required.

### Exercise 3: Signing multiple artifacts

A release has a POM, main JAR, sources JAR, and Javadoc JAR. The pipeline only creates an `.asc` file for the main JAR.

**Question:** Can the release be considered fully signed?

**Answer:** No, if release policy requires signing all artifacts. Inspect the publication list and generate/verify signatures for every file per publishing requirements.

### Exercise 4: Do keyservers prove identity?

A key has a user ID bearing a company's name and is found on a public keyserver.

**Question:** Is that sufficient proof to trust that the key belongs to the company?

**Answer:** No. Keyservers distribute keys but do not prove the user ID is genuine. You must verify the fingerprint through an independent official channel controlled by the company.

### Exercise 5: Exposed release key

A team discovers the private key was copied out of the CI environment.

**Question:** What are the first response steps?

**Answer:** Stop using the key, revoke it and announce key status, audit releases from the window of potential compromise, generate a new key, verify/publish the new fingerprint, and update CI. Do not merely delete the private key file from the build machine.

### Exercise 6: Verifying a release from a clean machine

You receive the GAV, artifact URLs, and official publisher fingerprint.

**Question:** State the basic verification sequence.

**Answer:** Download artifacts and signatures, fetch the public key by fingerprint, check the full fingerprint against an independent source, run gpg verify on each signed file, compare checksums if present, and record results alongside GAV/fingerprint. If any identity or signature check fails, stop trusting the artifact.

A release is verifiable when consumers can retrieve **the public key, a verified fingerprint, and matching signatures for every artifact**. Keeping private keys secure, publishing key status clearly, and automating verification in CI protect the integrity and traceability of JVM libraries on Maven Central.
