# Understanding signature limits: they do not by themselves prove a library is safe or bug-free

A JAR file with a valid OpenPGP signature can still contain malware, security vulnerabilities, or logic bugs. A signature only indicates that the inspected bytes match data signed by the corresponding private key; to conclude that the key belongs to the right publisher, consumers must also verify the key's identity. Even when identity is right, a signature does not prove clean source code, a trustworthy build, or that the library suits the application.

In the **Signing and Integrity** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, the goal is to understand accurately what signatures and checksums can verify, their limits, and the additional controls needed in a JVM library publishing workflow. This is foundational to avoiding turning a “Good signature” message into an overstated claim of safety.

## 1. What do digital signatures confirm?

With OpenPGP signatures, the publisher uses a **private key** to generate a signature for a file. Consumers use the corresponding public key to verify the signature. Maven Central typically distributes detached signatures with the `.asc` extension next to the original file.

Example artifact set:

```text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
```

The `.asc` file does not contain a copy of the JAR; it contains signature data used to check the exact signed file. If a single byte of the JAR changes after signing, verification must fail. If the file is re-signed with a different key, consumers must verify whether the new key belongs to the right publisher.

A valid signature provides evidence of two things:

1. **Integrity of signed content:** data fed into verification matches the data for which the signature was created.
2. **Control of the signing key:** the signature was created with the private key corresponding to the public key used for verification, provided the algorithm and key remain valid.

The second point is often phrased as “the artifact was signed by key X”. Moving from that statement to “the artifact was published by the Acme team” requires another step: verifying that key X's fingerprint is genuinely tied to the Acme team.

## 2. What signatures do not prove on their own

| Question | Can a valid signature answer this? | Additional evidence required |
| --- | --- | --- |
| Do the JAR's bytes match the signed data? | Yes, if verifying the right signature and right file. | No additional evidence needed for integrity alone. |
| Is the signing key the designated public key? | Yes. | Confirm fingerprint and key status. |
| Does that key actually belong to the named organization/maintainer? | Not automatically. | Fingerprint obtained from an independent trusted channel and identity verification process. |
| Was the JAR built from the published source commit? | No. | Provenance, build links, reproducible builds, or independent reproduction workflows. |
| Is the source code free of malware? | No. | Review, code analysis, dependency checks, and source protection controls. |
| Is the library free of vulnerabilities or logic bugs? | No. | Testing, security analysis, fuzzing, dependency evaluation, and operational feedback. |
| Was CI/CD uncompromised? | No. | Pipeline, runner, permission, secret, and audit-log controls. |
| Are all transitive dependencies safe? | No. | SBOM, vulnerability scanning, provenance, and dependency policies. |
| Will the artifact run properly in every environment? | No. | Consumer tests, JDK/OS matrices, and compatibility testing. |

GnuPG explicitly states that a good signature does not mean software is trustworthy, stable, or bug-free; it means the received content matches what the signer signed. This is a core limitation to keep in mind when reading verification output. See [GnuPG FAQ – verifying downloaded files](https://www.gnupg.org/faq/gnupg-faq.html#8.19).

## 3. Distinguishing signatures, checksums, TLS, and namespace verification

These mechanisms answer different questions. They complement rather than replace one another.

| Mechanism | What evidence does it provide? | What does it NOT prove by itself? |
| --- | --- | --- |
| **Checksum** (SHA-256, SHA-512, MD5, SHA-1) | A digest value to detect whether downloaded content differs from the content used to compute the digest. | Does not authenticate who created the checksum. If an attacker alters both the artifact and checksum at the same source, comparison can still match. |
| **OpenPGP signature** | The corresponding private key signed the exact content; checks whether bytes changed after signing. | Does not prove the key belongs to the right organization if the fingerprint is unverified; does not assess software quality. |
| **HTTPS/TLS** | Protects the server connection and authenticates the endpoint via TLS certificates during the session. | Does not prove content hosted on the server is safe or built from trusted source code. |
| **Namespace verification** | The publisher proved control over the namespace under Central's process. | Does not prove every artifact in the namespace is free of bugs or malware. |
| **Build provenance/attestation** | Records source, builder, workflow, parameters, and relationship between inputs and artifacts in the chosen format. | Does not by itself guarantee the builder or source was uncompromised; the attestation issuer and chain must be trusted and verified. |
| **Reproducible build** | An independent build with identical inputs produces byte-for-byte comparable output if reproduction succeeds. | Does not prove input source code is benign or output is bug-free. |

Maven Central currently requires deployed files to be GPG/PGP signed with corresponding `.asc` files; checksum files are exempt. Current requirements documentation also mandates `.md5` and `.sha1` checksums while supporting `.sha256` and `.sha512`. These are repository bundle rules, **not recommendations to treat MD5/SHA-1 as security proof**. When evaluating contents, prefer comparing SHA-256/SHA-512 when provided and verifying signatures with a trusted key. Central policy can evolve, so re-check [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) when configuring releases.

A matching checksum only indicates two parties computed over identical content; a valid signature further binds content to a signing key. Yet both need trusted sources to hold meaning under a realistic threat model.

## 4. Why must the public key's fingerprint be verified?

A signature may be cryptographically valid while the downloaded public key is not the expected publisher's key. Display names, emails in the User ID, or keyserver search results are insufficient to prove identity; anyone can generate a key containing names/emails resembling another organization.

A verification workflow should include:

1. Obtain the key's full fingerprint from an independent channel, such as the project's official security page, authenticated release documentation, or a previously established communication channel.
2. Download the public key from the distribution source/keyserver announced by the project.
3. Display the fingerprint on your machine and compare the **entire fingerprint**, not only the last 8 or 16 characters.
4. Confirm the key is neither expired nor revoked and has the right signing purpose.
5. Record the verified fingerprint in your organization's trust management workflow.

Example displaying the fingerprint:

```bash
gpg --show-keys --with-fingerprint maintainer-public.asc
```

Or if the key is already in the keyring:

```bash
gpg --fingerprint FULL_FINGERPRINT
gpg --list-keys --with-subkey-fingerprint FULL_FINGERPRINT
```

Do not pull an arbitrary key from a keyserver and trust it automatically just because the User ID reads `release@example.org`. Keyservers distribute public keys; they are not identity certification authorities. GnuPG recommends obtaining certificates from trusted sources and comparing fingerprints against values announced by the owner via a trustworthy channel. See [GnuPG FAQ – validate certificates](https://www.gnupg.org/faq/gnupg-faq.html#8.12).

### “Good signature” and “trusted key” are two different conclusions

A `Good signature` message indicates the signature checked out against the key at hand. If GnuPG also warns that the key is not certified or not trusted, users lack sufficient basis to conclude that key belongs to the expected publisher.

An outcome must be read with all details:

- Whether the signature is valid.
- Which fingerprint or key ID created the signature.
- Whether the key remains valid, revoked, or expired.
- Whether that fingerprint matches the value verified outside the artifact distribution channel.

Never ignore trust warnings simply because the line `Good signature` appears.

## 5. Verifying detached signatures for Maven artifacts

For the artifact `retry-client-1.6.0.jar`, the explicit verification command is:

```bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
```

Passing both filenames explicitly identifies both the signature and the data being checked. Do not rely on GPG automatically guessing filenames when passing a single argument.

Do the same for the POM and attached artifacts:

```bash
gpg --verify retry-client-1.6.0.pom.asc retry-client-1.6.0.pom
gpg --verify retry-client-1.6.0-sources.jar.asc retry-client-1.6.0-sources.jar
gpg --verify retry-client-1.6.0-javadoc.jar.asc retry-client-1.6.0-javadoc.jar
```

If the bundle contains other artifacts (such as shaded JARs, ZIPs, or module metadata deployed as files), determine the applicable signing policy and verify signatures for every file requiring signing. Do not verify only the main JAR signature and infer that the POM, sources, and Javadoc are also valid.

When comparing SHA-256 checksums on Linux/macOS:

```bash
sha256sum retry-client-1.6.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\retry-client-1.6.0.jar -Algorithm SHA256
```

Compare the output against a SHA-256 published via a trusted source. If downloading both artifact and checksum from the same unauthenticated endpoint, checksums cannot prevent a scenario where that endpoint substituted both files.

### Interpreting verification results

| Verification result | Meaning and action |
| --- | --- |
| Good signature, verified fingerprint, valid key | Content matches signature of a key the organization tied to the publisher. Continue checking provenance, source, and software quality. |
| Good signature, yet unverified fingerprint | Only proves the signature is valid against the key on hand. Insufficient basis to trust publisher identity. |
| BAD signature or verification failed | Content does not match signature, signature mismatches file, or data changed. Halt consumption and investigate. |
| No public key | Missing public key to verify. Obtain key from a trusted source and verify fingerprint; do not skip verification. |
| Key expired/revoked | Must evaluate key status, signing time, revocation info, and trust policy. Do not automatically treat old artifacts as safe or malicious from one status line. |
| Signature file missing | Bundle does not meet Central's corresponding signing requirement or file is missing; inspect the release set. |

## 6. Signatures do not prove source code or build pipelines are trustworthy

Consider an artifact's path:

```mermaid
flowchart LR
    A[Source repository] --> B[Build dependencies]
    B --> C[CI runner and build scripts]
    C --> D[Binary artifact]
    D --> E[Signing key / signing service]
    E --> F[Artifact + .asc]
    F --> G[Repository and consumer]
```

The signature attaches at step E to the artifact's bytes at step D. It does not by itself verify steps A, B, or C.

Some scenarios:

- **Malicious code injected into source:** a maintainer with valid permissions merges a malicious change; the pipeline builds and signs that exact content. The signature remains valid.
- **Compromised dependency:** the build pulls a malicious dependency bearing a valid version; the final JAR is signed normally.
- **Compromised CI runner:** an attacker alters outputs before the signing step runs. The signing job signs the altered binary.
- **Stolen signing key:** an attacker produces new artifacts and valid signatures using the leaked private key.
- **Tampered build script:** a script can inject classes, resources, or payload-downloading code into the artifact after tests run.
- **Artifact modified after signing:** the old copy's signature will no longer verify against the new bytes; if the attacker also swaps the `.asc` file, users must rely on trusted fingerprints to detect the wrong signing key.

Consequently, signatures are most valuable when signing keys are protected, signing is tied to controlled builds, and consumers can relate artifacts back to reviewed source/revisions.

## 7. Additional controls to increase confidence

No single check proves software is safe. Build multiple independent layers of control:

| Control | Question supported | Limitations |
| --- | --- | --- |
| Code review and branch protection | Were source changes reviewed by accountable maintainers? | Reviewers can still miss bugs or malicious code. |
| Unit/integration/compatibility tests | Does intended behavior work in tested cases? | Tests cover only designed scenarios. |
| Static analysis and security scanning | Are known bug patterns or weaknesses present in source/binaries? | Tools have false positives/negatives and miss full context. |
| Dependency/SCA scan | Do dependencies have known vulnerabilities or license/risk issues? | Databases have lag; zero findings does not guarantee zero vulnerabilities. |
| SBOM | Which components and versions does the artifact declare? | An SBOM can be incomplete, inaccurate, or unbound to the exact binary. |
| Build provenance/attestation | By which workflow, source revision, and builder was the artifact created? | Attestations are only as trustworthy as their issuer, builder, and attestation chain. |
| Reproducible build | Does an independent build produce the exact same binary? | Does not prove input source code is non-malicious. |
| Artifact scanning and smoke tests | Does the final package contain secrets, stray files, or basic runtime errors? | Does not prove every code path or environment is safe. |
| OpenPGP signature | Do artifact bytes match data signed by a verified key? | Does not prove intrinsic quality or safety. |

### What do provenance and reproducible builds add?

**Provenance** records which source revision, workflow/builder, parameters, and input dependencies created an artifact. It helps trace origin and catch mismatches between the expected commit and actual build. Yet if the provenance-generating system is compromised or untrusted, attestations can record false data as well.

**Reproducible builds** allow an independent party to rebuild the same source and compare output digests. If results match, that provides stronger evidence of reproducibility from the described source and environment. Yet source code can contain intentional malicious behavior; two independent builds still reproduce the exact same malware.

These two controls answer different questions from signatures: signatures bind files to a signing key, provenance links files to a build process, and reproducible builds test reproducibility. They must be combined with review, testing, and security analysis.

## 8. Protecting signing keys and separating rights from ordinary builds

The private key is the foundation for creating signatures. If exposed, others can sign data whose signatures still verify cleanly against the old public key. A strong passphrase protects the key at rest, yet cannot prevent every misuse case once unlocked in a compromised process or runner.

Recommended practices:

- Keep the primary private key in a controlled location; restrict who has usage and export permissions.
- Never commit private keys, secret keyrings, passphrases, or exported secret key files to Git.
- Consider signing subkeys, hardware tokens/HSMs, or isolated signing services per organizational policy and publishing tool compatibility.
- Restrict which jobs can invoke signing; separate test/build jobs from release signing jobs.
- Sign artifacts only after source, dependencies, tests, and bundle reviews meet criteria.
- Harden runners, pin action/plugin versions, scope token permissions, and never let untrusted pull requests access signing secrets.
- Record fingerprint, signer/role, timestamp, version, and checksums in release records.
- Prepare a revocation certificate and rotation procedure; update public keys at published distribution sources.

Never grant release signing key access to arbitrary branch builds or every pull request. If an untrusted workflow can invoke the private key, the signature only proves that workflow used the key, not that the artifact passed approval.

### When a key expires or is exposed

An expired key and a compromised key are two different situations. An expired key can be extended by its owner via OpenPGP procedures if the owner still controls the key. If a private key leaks, revoke the key or related signing subkey, publish the new fingerprint via trusted channels, rotate CI secrets, and audit the history of affected releases/deployments.

For already-published releases, old signatures remain historical data; revocation status compels consumers to re-evaluate trust in the key and signing time. OpenPGP signature timestamps recorded by the signing system are not equivalent to an independent timestamp from a timestamp authority. When the exact time of key compromise is unknown, do not assume every historical signature is safe.

Maven Central does not allow replacing contents of an already-published release via normal overwriting. If a defective or potentially compromised artifact must be fixed, publish a new version through the proper workflow, clearly announce affected versions, and instruct users to upgrade. Never re-sign a different file and publish it under the same coordinates/version as though contents had not changed.

## 9. Signatures in a Maven Central bundle

According to Sonatype's current requirements documentation, every deployed file (e.g., POM, JAR, sources JAR, Javadoc JAR) needs a separate GPG/PGP signature with the `.asc` extension. `.asc` signature files do not need checksums, and checksum files do not need signatures. Maven Central documentation also requires `.md5` and `.sha1` checksums while accepting `.sha256` and `.sha512`.

Example:

```text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.pom.md5
retry-client-1.6.0.pom.sha1
retry-client-1.6.0.pom.sha256

retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
retry-client-1.6.0.jar.sha256

retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc

retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
```

This is an illustrative layout; sources/Javadoc checksums and SHA-512 may be added per bundle policy. Do not assume a publishing plugin automatically generates complete signatures: `central-publishing-maven-plugin` documentation specifies that the plugin supports checksum generation while prerequisites like GPG signatures must be configured separately.

Consult [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) and [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/) to verify the latest rules and configurations.

## 10. Multi-layered release verification

A consumer/release workflow can be split into steps:

```mermaid
flowchart TD
    A[Download artifact and metadata] --> B[Compare strong checksum if present]
    B --> C[Fetch public key from trusted source]
    C --> D[Compare verified fingerprint]
    D --> E[Check key status]
    E --> F[Verify each .asc signature]
    F --> G[Cross-check provenance and source revision]
    G --> H[Check SBOM and dependencies]
    H --> I[Run tests and security policies]
    I --> J[Evaluate compatibility in consuming app]
```

This sequence does not turn a signature into a safety certificate; it prevents stopping after a single verification check. For critical releases, retain enough evidence for others to repeat verification:

- GAV and download source URL.
- SHA-256/SHA-512 computed from received files.
- Verified public key fingerprint and the source used to confirm the fingerprint.
- Per-file verification results and key status.
- Source commit, build workflow/run ID, provenance, and SBOM if available.
- Tests, scanners, code reviews, and risk acceptance decisions.
- Responsible owner and verification timestamp.

## 11. Practice exercise: valid signature yet defective artifact

A team releases `com.acme:payment-client:3.1.0`. Consumers download the files:

```text
payment-client-3.1.0.jar
payment-client-3.1.0.jar.asc
payment-client-3.1.0.pom
payment-client-3.1.0.pom.asc
```

GPG returns `Good signature` for the JAR. The fingerprint matches the fingerprint on the project's official security page. However, a post-release review discovers:

- The JAR contains a hardcoded staging endpoint.
- A runtime dependency has a disclosed CVE.
- The release CI runner used an uncontrolled dependency cache.
- Project tests ran only unit tests, with no consumer smoke tests.

**Questions:**

1. What has been verified by the valid signature and matching fingerprint?
2. Does the signature prove the staging endpoint and runtime dependencies are safe?
3. How does CI's use of an uncontrolled dependency cache affect build trustworthiness?
4. What evidence should be collected to investigate?
5. If the released JAR contents must be fixed, what should the team do?

**Solution guide:**

1. There is evidence the JAR matches contents signed by the key whose fingerprint is tied to the project through a trusted channel. That supports verifying signing origin and key-anchored byte integrity.
2. No. Signatures do not evaluate endpoints, dependency vulnerabilities, or configuration suitability.
3. An uncontrolled cache can introduce unexpected dependencies into the build. A signature only binds the final binary to a key, not proving dependencies came from intended sources.
4. Collect source commit, dependency tree/SBOM, dependency digests, build logs, runner image, workflow revision, cache provenance, test results, and deployment history.
5. Fix source/configuration, update dependencies, run checks, and release a new version. Do not overwrite release `3.1.0`; clearly communicate the issue and the version to upgrade to.

This scenario shows that a signature can be completely valid while the software still has bugs or security risks. The accurate conclusion is “this binary matches the binary signed by a verified key”, not “this binary is safe”.

## 12. Acceptance criteria for signatures and integrity

| Item | Pass criteria |
| --- | --- |
| Per-file signatures | Every signable file in the bundle has its corresponding `.asc`; do not infer from the main JAR signature to other files. |
| Checksums | Checksums present per Central requirements; prefer SHA-256/SHA-512 for security comparisons when provided. |
| Public key | Retrieved from published source and fingerprint verified independently. |
| Key status | Checked expiration, revocation, and the actual key/subkey creating signatures. |
| Signed contents | Verified exact file, exact signature, exact GAV, and version. |
| Signing key protection | Private key and passphrase absent from source repos, artifacts, or logs; signing rights restricted. |
| Build provenance | Recorded source revision, workflow/builder, and build parameters; reproducible/cross-checkable when needed. |
| Software quality | Reviews, tests, SCA/SAST, and runtime checks appropriate to risk level. |
| Dependencies | Dependency inventory/SBOM and vulnerability handling workflow exist. |
| Consumer validation | Independent project downloads exact artifact and tests API/runtime in target environment. |
| Incident readiness | Procedures exist to revoke/rotate keys, notify users, and release patched versions. |
| Release evidence | Stored fingerprint, checksums, signatures, provenance, check results, and approver. |

OpenPGP signatures are an important layer for protecting key-based origin and detecting byte changes after signing. Yet actual trustworthiness depends on who owns the key, how it is protected, and how the artifact was built. Evaluating a JVM library requires combining signature verification with controls over source, build pipelines, dependencies, provenance, testing, and vulnerability management.

## Official documentation

- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — checksum, GPG/PGP signature, and POM requirements for Maven Central bundles.
- [Sonatype – Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/) — key generation, file signing, public key distribution, and handling expired keys.
- [Sonatype – Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — plugin configuration and the role of checksums/signatures in bundles.
- [GnuPG FAQ – Verifying downloaded files](https://www.gnupg.org/faq/gnupg-faq.html#8.19) — obtaining keys from trusted sources and limits of Good signature messages.
- [GnuPG Manual – gpg](https://www.gnupg.org/documentation/manuals/gnupg24/gpg.1.html) — detached signing commands, signature verification, and fingerprints.
- [Apache Maven – Guide to uploading artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html) — PGP signature requirements and immutable release rules.
