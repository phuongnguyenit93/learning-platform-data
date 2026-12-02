# Distinguishing signatures that identify the signer from checksums that detect file changes

When downloading a JVM library from Maven Central, how do you know the received JAR file is intact? And how do you know who published that file? These two questions are related yet not identical. A **checksum** (a hash value used to check a file) helps detect data differing from a reference value. A **digital signature** uses a private key to sign data and a public key to verify that the content was signed by whoever holds the corresponding private key.

A matching checksum does not by itself prove who created the artifact. A valid signature also does not by itself prove the real-world identity of the signer unless the public key's fingerprint is verified. To evaluate a library's provenance, consumers must combine integrity checks, signature verification, and confirmation that the public key belongs to a publisher they trust.

This lesson belongs to the **Signing and Integrity** chapter of JVM library lifecycle management. Contents progress from hash and OpenPGP signature principles to signing, verifying, key management, Maven/CI integration, and inspecting bundles published to Maven Central.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain what a checksum is and why it detects modified files.
2. State the limitation of checksums when reference values are downloaded from the same mutable source.
3. Explain how digital signatures bind content to a private key and are checked using a public key.
4. Distinguish a `Good signature` result from having verified the signer's identity.
5. Create and manage OpenPGP keys, fingerprints, public keys, private keys, and passphrases.
6. Sign files as detached signatures and verify them with GnuPG.
7. Prepare checksums and signatures for the POM, JAR, sources JAR, and Javadoc JAR.
8. Integrate artifact signing into Maven/CI/CD and troubleshoot common integrity errors.

## 2. Two different security questions

Suppose a publisher releases `telemetry-core-1.4.0.jar`. A consumer downloads the file and also receives:

- `telemetry-core-1.4.0.jar.sha256`: the SHA-256 digest of the JAR.
- `telemetry-core-1.4.0.jar.asc`: the detached OpenPGP signature.
- Publisher's public key: the public key used to check the signature.

Each component answers a different question:

| Mechanism | Primary question | Condition for trust |
| --- | --- | --- |
| Checksum/hash | Do the file's bytes match the reference digest? | The reference digest must come from a trusted source |
| Digital signature | Was the content signed by the private key corresponding to this public key? | Signature is valid and public key/fingerprint is independently verified |
| Namespace/GAV | Under what name and scope was the artifact published? | Namespace is verified and the publisher holds authorization |
| CI/release provenance | From which source code and workflow was the artifact built? | Trusted link across source, commit, pipeline, build, and artifact |

```mermaid
flowchart TD
    A["Download JAR and metadata"] --> B["Recompute SHA-256"]
    B --> C{"Digest matches?"}
    C -->|"No"| X["Stop: file differs from reference value"]
    C -->|"Yes"| D["Verify .asc signature"]
    D --> E{"Valid signature?"}
    E -->|"No"| Y["Stop: bad/unverifiable signature"]
    E -->|"Yes"| F["Cross-check public key fingerprint"]
    F --> G{"Fingerprint belongs to trusted publisher?"}
    G -->|"No"| Z["Identity not yet verified"]
    G -->|"Yes"| H["Evidence of integrity and signing key"]
```

**A way to remember:** a checksum checks *whether content differs*; a signature checks *which key signed the content*. To conclude the key belongs to a specific person or organization, a key-identity verification step is required.

## 3. Checksums: detecting data that differs from a hash value

### 3.1. Hashing produces a digest

A cryptographic hash function takes data of arbitrary length and outputs a fixed-length string called a *hash* or *message digest*. The same data and algorithm always yield the same digest; changing a single byte usually changes the digest dramatically.

Example:

```text
Input A: telemetry-core-1.4.0.jar
SHA-256: <digest-A>

Input B: telemetry-core-1.4.0.jar after one byte is modified
SHA-256: <digest-B>

Digest A and digest B will differ with overwhelming probability.
```

A digest is a computed result, not content encryption. You cannot recover the JAR from its SHA-256. The goal is to produce a short fingerprint for comparison.

### 3.2. Computing and comparing checksums yourself

On Linux/macOS:

```bash
sha256sum telemetry-core-1.4.0.jar
sha512sum telemetry-core-1.4.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA256
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA512
```

Results can be compared against accompanying checksum files or values announced by the publisher via a trusted channel. If they differ, stop using the artifact until the cause is identified.

### 3.3. Checksums do not authenticate origin on their own

Suppose a distribution server is compromised. An attacker replaces the JAR and also replaces the `.sha256` file with the fake JAR's digest. A consumer downloading both from the same server will compute a matching digest, yet still receive a counterfeit artifact.

Therefore:

- Checksums help detect transmission errors, storage corruption, or differences from a reference value.
- Checksums fetched from the same untrusted source do not prevent simultaneous replacement of both file and digest.
- Checksums do not prove which publisher created the file.
- Authenticating origin requires digital signatures and a verified public key.

### 3.4. MD5, SHA-1, and SHA-2 in the Maven Central workflow

Sonatype's current publishing requirements documentation states:

| Checksum format | Requirement per Central docs | How to use |
| --- | --- | --- |
| `.md5` | Required | Compatibility metadata per repository requirements; not for security assurance |
| `.sha1` | Required | Compatibility metadata per repository requirements; not for modern security assurance |
| `.sha256` | Supported, not mandatory per current list | Recommended for stronger integrity verification |
| `.sha512` | Supported, not mandatory per current list | Can be used when policy requires stronger digests |

A repository format requirement does not mean all algorithms offer equal security. NIST recommends migrating from SHA-1 to SHA-2 or SHA-3; SHA-1 has collision weaknesses, meaning two different inputs can be crafted with the same digest in certain attack scenarios. Treat MD5/SHA-1 as compatibility formats per Central's current requirements, while security policy should prioritize SHA-256/SHA-512 and digital signatures.

Sources: [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/) and [NIST — Retires SHA-1 Cryptographic Algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm).

## 4. Digital signatures: binding content to a signing key

### 4.1. OpenPGP key pair

OpenPGP uses a cryptographically related key pair:

- **Private key:** kept secret, used to create signatures.
- **Public key:** shared with recipients to verify signatures.
- **Fingerprint:** a digest identifying the public key, usually a long hex string; used to compare the inspected key accurately against a confirmed key.
- **User ID (UID):** name/email attached to the key for human recognition; the UID is self-asserted info and does not prove identity on its own.
- **Passphrase:** protects the private key at rest; not a public key or Portal token.

When signing, software uses the private key to create a signature bound to the content. Recipients use the corresponding public key to verify. If data is altered after signing, signature verification fails.

```mermaid
flowchart LR
    A["Original artifact"] --> B["Private key signs"]
    B --> C["Detached signature .asc"]
    A --> D["Distributed artifact"]
    C --> E["Consumer"]
    D --> E
    F["Public key"] --> E
    E --> G["Check signature"]
    G --> H["Result: content matches key's signature"]
```

### 4.2. A valid signature does not mean identity is verified

A `Good signature` result means the data matches a signature created by the private key corresponding to the public key used. It **does not by itself prove** that the UID in the key belongs to the organization named in the README or that the key holder is authorized by that organization to publish.

Example:

1. A consumer imports a public key from a keyserver.
2. GnuPG verifies the file and prints `Good signature from "Acme Release <release@example.com>"`.
3. This proves the file matches the signature of the newly imported key.
4. Without comparing the fingerprint against Acme's official channel, the consumer has insufficient grounds to conclude Acme actually controls that key.

Keyservers help distribute/look up public keys; they are not identity verification authorities. Confirm fingerprints via an independent trusted channel, such as an official release page, organizational security documentation, verified key-management channel, or direct communication with maintainers.

### 4.3. Signatures do not prove an artifact is completely safe

A valid signature does not assert that:

- The source code has no vulnerabilities.
- The artifact contains no malware.
- The build was not tampered with before signing.
- The signer reviewed every change.
- Internal dependencies carry no license or security risks.

Signatures prove a cryptographic link between data and the signing key. Safety assessment also requires source review, testing, dependency scanning, provenance, pipeline access controls, and approval workflows.

## 5. Generating and managing signing keys

Sonatype instructs using GnuPG (GPG), an OpenPGP implementation, to generate keys, sign, and verify artifacts.

### 5.1. Checking GnuPG

```bash
gpg --version
```

Install GnuPG from your OS's official distribution source or [GnuPG](https://gnupg.org/). Check tool versions and organizational algorithm policies before generating keys.

### 5.2. Generating keys

You can use the full interactive wizard:

```bash
gpg --full-generate-key
```

Select algorithm, key size, expiration, name, and email per current security policy. Use a strong passphrase to protect the private key. Never copy example keys or UIDs from documentation into real environments.

After creation, list secret keys:

```bash
gpg --list-secret-keys --keyid-format long
```

List the public key's fingerprint:

```bash
gpg --fingerprint <KEY_ID>
```

The fingerprint is the value to record in publisher records. Avoid relying only on a short key ID since it is shorter and prone to ambiguity; when verifying identity, compare the full fingerprint.

### 5.3. Protecting the private key

- Store the private key only on controlled release machines or in an appropriate secret manager.
- Never commit private key files, passphrases, or keyring copies to Git.
- Enable a passphrase, restrict filesystem permissions, and encrypt backups.
- Restrict CI secrets to proper release pipelines/tags; never grant secrets to jobs running untrusted pull request code.
- Maintain procedures for backup, renewal, revocation, and key rotation.
- Never send private keys to consumers; distribute only the public key.

Losing the private key can eliminate the ability to sign under the old identity. Exposing the private key can allow others to sign forged artifacts under that key. When compromise is suspected, revoke the key per OpenPGP workflow, announce the new fingerprint, and update consumer verification workflows.

### 5.4. Distributing the public key

Export the public key:

```bash
gpg --armor --export <KEY_ID> > publisher-public.asc
```

You can upload the public key to a Sonatype-supported keyserver for users to look up. Simultaneously publish the full fingerprint on the project's official channel. Consumers need to import the public key and verify its fingerprint independently.

Example looking up/importing a public key from a keyserver (substitute a keyserver and key ID matching current documentation):

```bash
gpg --keyserver <KEYSERVER> --recv-keys <KEY_ID>
gpg --fingerprint <KEY_ID>
```

Do not treat a successful key import as trusted identity. Compare the fingerprint against the value obtained from an official source.

### 5.5. Note on signing subkeys when publishing to Central

An OpenPGP certificate may contain a primary key and subkeys. Some GnuPG setups automatically pick a subkey with signing capability instead of the primary key. Current Sonatype documentation warns that Maven and Nexus verify artifact signatures using only the **primary key**; if signed with a signing subkey, consumers or verification workflows may fail to recognize the signature under Central requirements.

Before releasing, inspect `gpg --list-secret-keys` output and the `using ... key` line during signing/verification to see which key is actually used. If a key has a signing subkey, follow Sonatype's guidance on using the primary key or deleting/revoking the signing subkey. Do not hastily delete or modify keys actively used in production: assess impact on old signatures, distributed public keys, and rotation plans. [Sonatype — Delete a Sub Key](https://central.sonatype.org/publish/requirements/gpg/#delete-a-sub-key)

## 6. Signing files and verifying detached signatures

### 6.1. Creating detached signatures

For a built JAR:

```bash
gpg --armor --detach-sign telemetry-core-1.4.0.jar
```

GnuPG produces `telemetry-core-1.4.0.jar.asc`. This is a detached signature: the JAR remains intact and the signature resides in a separate file.

For the POM and other artifacts, create corresponding signatures:

```bash
gpg --armor --detach-sign telemetry-core-1.4.0.pom
gpg --armor --detach-sign telemetry-core-1.4.0-sources.jar
gpg --armor --detach-sign telemetry-core-1.4.0-javadoc.jar
```

Always sign **after file contents are finalized**. If you edit the POM, swap the JAR, recompress sources, or modify a single byte after signing, the old signature can no longer verify.

### 6.2. Verifying signatures

On a consumer machine holding the appropriate public key:

```bash
gpg --verify telemetry-core-1.4.0.jar.asc telemetry-core-1.4.0.jar
```

For detached signatures, pass both the signature file and the data file. GnuPG verifies the signature against the exact specified content. Do not run only `gpg --verify file.asc` and assume every related file was checked; always specify the corresponding artifact file.

Results to evaluate:

| Result | Meaning | Action |
| --- | --- | --- |
| `Good signature` | Content matches signature of the key used | Proceed to verify full fingerprint and trust |
| `BAD signature` | Content does not match signature | Stop using the file, re-download, and investigate |
| `No public key` | Machine lacks the matching public key | Fetch public key from an appropriate source, check fingerprint, then re-verify |
| Expired/revoked key | Key status requires further evaluation | Check timing, policy, and publisher notices; do not ignore warnings |
| Data file not found | Wrong path passed or artifact missing | Specify the exact .asc and original file |

GnuPG may report a valid signature while the UID is uncertified under the machine's trust model. Distinguish the cryptographic state of a signature from the trust state of an identity.

## 7. Checking checksums independently from signatures

After downloading the JAR and digest file:

1. Compute the JAR's SHA-256.
2. Compare against the `.sha256` file contents or the value published by the publisher.
3. If they do not match, stop and re-download from the official source.
4. If they match, proceed to verify the signature using the public key.
5. Verify the public key's fingerprint via a trusted channel.

Example on Linux:

```bash
sha256sum telemetry-core-1.4.0.jar
cat telemetry-core-1.4.0.jar.sha256
```

Example on Windows:

```powershell
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA256
Get-Content .\telemetry-core-1.4.0.jar.sha256
```

Checksum file formatting can vary by generating tool; read the digest value according to the tool's format. Avoid mistakenly comparing filenames, newline characters, or digests of a different classifier.

### 7.1. Why are both still needed?

| Case | Checksum | Signature |
| --- | --- | --- |
| File corrupted in transit | Can detect if a trusted digest exists | Can detect because signature becomes invalid |
| JAR replaced and digest from same source also replaced | Cannot detect if trusting only that checksum source | Publisher's signature remains invalid against the fake JAR |
| JAR replaced yet old signature kept | Insufficient if digest was also replaced | Detects signature mismatch |
| Correct JAR yet unverified public key | Digest may match | Cryptographically valid signature, yet signer identity unconfirmed |
| Want to confirm file matches previously published artifact | Compare digest from trusted source | Verify signature and publisher key |

## 8. Files requiring checksums and signatures when publishing to Maven Central

According to Sonatype's current publishing requirements documentation:

- Every deployed file needs valid checksums; docs list `.md5` and `.sha1` as required, with `.sha256` and `.sha512` supported.
- Every deployed file needs a GPG/PGP signature with a corresponding `.asc` file.
- `.asc` files do not need checksums.
- Checksum files do not need `.asc` signatures.
- For projects with packaging other than `pom`, Central requires a Javadoc JAR and sources JAR corresponding to the main JAR artifact.

Example bundle of a typical JAR library:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar

telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
telemetry-core-1.4.0-sources.jar.asc
telemetry-core-1.4.0-javadoc.jar.asc

telemetry-core-1.4.0.pom.md5
telemetry-core-1.4.0.pom.sha1
telemetry-core-1.4.0.jar.md5
telemetry-core-1.4.0.jar.sha1
telemetry-core-1.4.0-sources.jar.md5
telemetry-core-1.4.0-sources.jar.sha1
telemetry-core-1.4.0-javadoc.jar.md5
telemetry-core-1.4.0-javadoc.jar.sha1

# Stronger digests may also be included:
telemetry-core-1.4.0.pom.sha256
telemetry-core-1.4.0.pom.sha512
telemetry-core-1.4.0.jar.sha256
telemetry-core-1.4.0.jar.sha512
...
```

This is an illustrative filename layout, not a bundle to upload verbatim. With `pom` packaging, sources/Javadoc JAR requirements are waived; the POM and deployed files must still meet checksum/signature requirements. When other attached artifacts exist, apply the rules to every actual deployed file.

Source: [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 9. Integrating signing into Maven and CI/CD

### 9.1. Maven GPG Plugin

You can bind the artifact-signing goal to the lifecycle so every release run signs attached files automatically. Abbreviated config example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.8</version>
      <configuration>
        <bestPractices>true</bestPractices>
      </configuration>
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

The example uses Maven GPG Plugin 3.2.8, a stable version documented by Apache Maven at the time of writing. In deployment, still pin a tested version and consult the corresponding plugin documentation. Configure the key and GPG executable in the build environment; use gpg-agent or environment variables for the passphrase per plugin guidance. Enable `bestPractices` so the plugin enforces secret-handling checks. Never put private keys or passphrases directly in the POM.

### 9.2. Central Publishing Maven Plugin does not replace the signing step

The Central Publishing Maven Plugin can assemble bundles and generate supported checksums per configuration, yet **does not automatically create all prerequisites** such as sources/Javadoc and GPG signatures. The pipeline must still prepare those files before uploading.

Conceptual workflow:

```mermaid
flowchart TD
    A["Check out release tag"] --> B["Build and test"]
    B --> C["Create JAR, POM, sources, Javadoc"]
    C --> D["Sign each artifact and POM"]
    D --> E["Generate checksums"]
    E --> F["Inspect bundle"]
    F --> G["Upload Central Publisher Portal"]
    G --> H["Validation"]
    H --> I["Publish"]
    I --> J["Re-download and verify independently"]
```

### 9.3. Controlling secrets in the pipeline

- A secret store holds the private key or access to a signing service and the passphrase.
- Only release jobs from controlled tags/branches can read signing secrets.
- Never log private keys, passphrases, tokens, or secret contents.
- Record commit SHA, tag, GAV, JDK/Maven/plugin versions, key fingerprint, and deployment ID.
- After signing, never modify artifacts before upload.
- Include a signature and checksum verification step directly in the pipeline before creating the deployment.

If using a remote signing service or HSM, the private key does not have to appear on the runner; the pipeline sends signing requests through an authenticated service. This reduces storing private keys in CI, though service call permissions and audit logs still require governance.

## 10. Common errors and how to investigate

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| Checksum mismatch | File corrupted, wrong artifact/version downloaded, or stale digest | Re-download both artifact and checksum from exact GAV; confirm source |
| Checksum matches yet artifact is fake | Digest fetched from the same altered source | Verify signature and fingerprint via an independent channel |
| `BAD signature` | File changed after signing, wrong file signed, or non-matching signature | Check exact .asc and data file pair; re-sign from final artifact |
| `No public key` | Consumer has not imported the public key | Obtain public key and fingerprint from a trusted publisher source |
| `Good signature` yet UID untrusted | Link between fingerprint and publisher not yet verified | Cross-check fingerprint via an official channel |
| CI does not generate .asc | GPG not installed, plugin did not run in right phase, or secret/keyring unready | Inspect sign goal logs, GPG home, and secret permissions |
| GPG prompts for passphrase and job hangs | Pinentry/agent configuration unsuitable for non-interactive environment | Configure agent or loopback per GPG/plugin docs, inject secret safely |
| Key expired | Key expiration date passed | Renew or rotate key per plan, distribute updated public key/fingerprint |
| Private key leaked | Signing credential compromised | Revoke key, assess signed artifacts, announce new fingerprint and remediation steps |
| Portal validation missing signature | Deployed file lacks corresponding .asc | Inspect every file in bundle and generate signatures for all files requiring signing |
| Checksum of .asc or signing checksum wrongly requested | Confused file scope | Per Central docs, .asc does not need checksums and checksum files do not need .asc |

## 11. Practice exercise: verifying a release

**Context:** Publisher Acme releases:

```text
com.acme.platform:telemetry-core:1.4.0
```

The consumer downloads the JAR, `.sha256`, and `.asc` files. The organization publishes the signing key fingerprint on its official security page. Another copy of the JAR was sent over a chat channel.

**Tasks:**

1. Compute SHA-256 of the JAR downloaded from Central and compare with the checksum file.
2. Compute SHA-256 of the copy received via chat; determine whether the two files have identical contents.
3. Import the public key from the appropriate distribution source and verify the full fingerprint against Acme's security page.
4. Run `gpg --verify` with the exact `.asc` and JAR file pair.
5. Try verifying the signature against the other copy; record the result.
6. Verify that the POM, sources JAR, and Javadoc JAR also have corresponding signatures and checksums in the bundle.
7. Write separate conclusions for three questions: do contents match the checksum, is the signature valid, and is key identity verified.

**Result recording table:**

| Check | Evidence | Conclusion |
| --- | --- | --- |
| Checksum | Self-computed SHA-256 and published digest | Match / Mismatch |
| Signature | `gpg --verify` result | Good / Bad / Missing public key |
| Fingerprint | Full fingerprint from public key and official channel | Match / Unverified |
| Provenance | Release tag, publisher, deployment, and commit | Sufficient / Insufficient evidence |

**Discussion question:** If the checksum matches yet the signature is invalid, should the artifact be used? No. A checksum result only shows the file matches the reference digest; when the signature is invalid, there is no proof the file matches content signed by the publisher's key. Stop using it and investigate the distribution source.

## 12. Checklist before publishing

- [ ] Artifacts have finished building and were not modified after signing.
- [ ] Suitable OpenPGP key pair exists; private key is protected with a passphrase.
- [ ] Full fingerprint is recorded and published via official channels.
- [ ] Public key is distributed so consumers can retrieve and verify it.
- [ ] POM and all deployed artifacts have corresponding .asc signatures.
- [ ] Deployed files have checksums per Central's current requirements.
- [ ] SHA-256 or SHA-512 is present to support stronger integrity verification.
- [ ] Signatures verified with public key and fingerprint confirmed independently.
- [ ] CI does not expose private keys, passphrases, or tokens.
- [ ] Procedures exist for key renewal, revocation, and rotation.
- [ ] An independent consumer can download artifacts and check checksums/signatures.

## 13. Official references

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): list of required checksums, GPG/PGP signatures, and metadata for Central.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): key generation, file signing, public key distribution, verification, and managing expired keys.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): role of the Central Publishing Maven Plugin, checksums, and prerequisites to prepare separately.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): meaning of `--detach-sign`, `--verify`, and how to verify detached signatures.
- [NIST — Retires SHA-1 Cryptographic Algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm): reasons for migrating from SHA-1 to SHA-2/SHA-3.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): published artifacts cannot be edited/deleted; a new version must be released for bug fixes.
- [Apache Maven — Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): `gpg:sign` goal, `verify` phase, and passphrase protection configuration.

The GAVs, filenames, and fingerprints in this lesson are illustrative. In real work, use the artifacts, fingerprints, and key servers appropriate for the publisher; consult Sonatype documentation and the GnuPG/plugin versions supported by your organization.
