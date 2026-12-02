# Distinguishing public key, private key, and protective passphrase

When publishing a JVM library to Maven Central, artifacts such as the main JAR, sources JAR, Javadoc JAR, and POM are typically signed using OpenPGP digital signatures. Users can use the **public key** to verify signatures, while the **private key** is held by the publishing person or system to create signatures. The private key is typically protected at rest with a **passphrase**.

These three concepts are related, yet cannot substitute for one another. The public key can be distributed to verifiers; the private key must be strictly guarded; the passphrase helps protect private key material when stored or used. Confusing a passphrase with an account password, placing a private key into a repository, or failing to verify a public key's fingerprint can expose signing authority or cause a team to trust the wrong signature.

This lesson belongs to the **Signing and Integrity** section of the JVM library publishing workflow. After this lesson, you will be able to:

- Explain how an OpenPGP key pair supports signing and verifying artifacts.
- Distinguish public data, secret key material, and the passphrase protecting a private key.
- Inspect the fingerprint, expiration, status, and identity associated with a public key.
- Create detached signatures, verify signatures, and understand the limits of verification results.
- Protect signing keys on developer workstations and in CI/CD before publishing to Maven Central.

## 1. The three components and their roles

| Component | Shareable? | What is it used for? | If exposed or lost |
|---|---|---|---|
Public key | Yes; must be distributed so others can verify | Checking signatures created by the corresponding private key | Exposing the public key alone does not expose signing authority; must ensure users fetch the right key |
Private/secret key | No; held only by authorized parties | Creating digital signatures for artifacts or messages | Exposure can allow others to forge signatures under that key's identity |
Passphrase | No; keep secret like an authentication credential | Unlocking or decrypting protected private key material | Exposure together with the private key file increases the risk of unauthorized use |

OpenPGP typically uses an **asymmetric key pair**. The private key and public key are mathematically related, yet deriving the private key from the public key via ordinary computation is practically infeasible as long as the algorithm and key size remain secure.

When signing:

1. The signing tool computes the required data from the artifact, usually via a cryptographic hash function.
2. The private key generates a signature bound to that content.
3. The signature is stored alongside the artifact or in a separate signature file.

When verifying:

1. The recipient obtains the artifact and corresponding signature.
2. The verification tool uses the public key to check the signature.
3. If artifact contents were modified or the signature does not match the key, verification fails.

```text
Publisher                               Consumer
---------                               --------
Artifact.jar
    |
    v
Sign using private key
    |
    +------> Artifact.jar.asc ---------> Signature + Artifact.jar
                                             |
Published public key ------------------------+
                                             v
                                      Verify signature
                                             |
                                        PASS / FAIL
```

An OpenPGP signature **does not encrypt the artifact**. Users can still download the JAR and its contents remain readable. The signature enables checking integrity and confirming the data was signed using the private key corresponding to the public key used for verification.

## 2. Public key: distributed for others to verify

A public key contains the data needed to verify signatures and usually carries identifying metadata such as user ID, email, expiration, status, and subkeys. Publishers can publish the public key or its fingerprint through appropriate channels so consumers can locate it and verify signatures.

A public key is not a secret. However, **obtaining the authentic public key is critical**. If a user downloads a fake public key substituted by an attacker, the signature may verify against the attacker's key and create a false sense of security.

### Fingerprint for identifying a key

A fingerprint is an identifier computed from the public key according to the OpenPGP standard. Users should cross-check the full fingerprint from another trusted channel, such as the organization's official documentation, a controlled release page, or a verified channel.

A basic inspection workflow:

```sh
gpg --show-keys --with-fingerprint maintainer-public.asc
gpg --list-keys --fingerprint
```

The first command displays key info and the fingerprint inside a public key file; the second displays public keys imported into the keyring. Compare the full fingerprint with the value published by the organization through a trusted channel. Do not rely solely on the display name or email in the user ID, because those fields can be set by whoever generated the key and do not prove identity on their own.

### Distributing and storing the public key

Public keys can be provided through:

- The project's official release page or documentation.
- A key server system or key distribution service used by the organization.
- A controlled internal repository.
- A public key publication mechanism required by the publishing portal.

Some key servers synchronize keys with one another; a key's presence on a key server does not mean the key owner's identity has been verified. Users still need to check the fingerprint and source trustworthiness.

When publishing public artifacts, publish the fingerprint, key identification details, and verification instructions in project documentation. Never send the passphrase or private key together with the public key.

## 3. Private key: used only to create signatures

A private key is secret material enabling signature creation. Anyone holding the private key can generate signatures that the corresponding public key verifies. Thus, access to the private key equals authority to sign on behalf of that key's identity.

In OpenPGP, a key pair can contain:

- **Primary key:** the main key representing the OpenPGP identity and managing certifications/subkeys.
- **Signing subkey:** a subkey designated for signing.
- **Encryption subkey:** a subkey used for encryption purposes.
- **Authentication subkey:** a subkey supporting authentication in compatible systems.

Not every key has the same capabilities. When choosing a key to sign artifacts, confirm that the key or subkey has signing capability and has not expired or been revoked.

Inspect available private keys:

```sh
gpg --list-secret-keys --keyid-format long
gpg --list-secret-keys --with-subkey-fingerprint
```

These commands list secret keys present in the current user's keyring. Output shows available keys, user IDs, fingerprints, subkeys, and statuses. Never share an entire exported secret key file or keyring directory contents when asking others for help.

### Protecting the private key

- Store the private key only on approved devices or signing services.
- Encrypt backups and restrict who has recovery access.
- Never commit the private key to Git, even in private repositories.
- Never send the private key via email, chat, or tickets.
- Never write the passphrase into scripts, logs, POMs, or command lines that may be recorded in history.
- Audit devices, accounts, and access permissions able to use the key.
- Have a plan to revoke the key and transition to a new one if exposure is suspected.

If a backup is needed, store an encrypted copy in a controlled location, separate access from the passphrase, and document who is responsible for recovery. A backup that cannot be restored or that nobody knows how to use will not help if the release machine is lost.

## 4. How does a passphrase protect a private key?

A passphrase is a secret string used to protect private key data. In standard OpenPGP configurations, the private key material is encrypted when stored; when a user needs to sign, GnuPG requests the passphrase to decrypt or unlock the required material.

A passphrase:

- Is not the public key.
- Is not the private key.
- Is not the Maven Central login password.
- Is not a publishing token or repository password.
- Must never be sent to artifact consumers for verifying signatures.

Think of it as:

```text
Private key (secret)
       |
       v
Protected at rest via encryption
       ^
       |
Passphrase (secret controlled by key owner)
       |
       v
Unlocked so signing tool can use private key
```

A strong passphrase protects against misuse of a stolen secret key file. However, it **does not replace access control**. If a machine is compromised and the key is already unlocked in an agent or signing process, an attacker can exploit the unlocked session without knowing the passphrase.

### Choosing and managing a passphrase

- Use a long, hard-to-guess passphrase and never reuse passwords from other accounts.
- Store it in an organization-approved password manager if policy permits.
- Never write it into public config files, unprotected environment variables, or shell commands saved to history.
- Supply the passphrase only when signing needs unlocking, via a prompt or proper secret mechanism.
- If passphrase exposure is suspected, evaluate whether the private key was accessed or unlocked during that window; consider rotating the key if safety cannot be guaranteed.

GnuPG can use an agent to cache the unlocked state for a period of time. This reduces how often the passphrase is entered, yet increases the importance of protecting login sessions, workstations, and the agent. Configure cache timeouts matching the key's sensitivity level.

## 5. Creating keys and viewing key info with GnuPG

The following examples show basic operations on a developer machine. Follow your organization's key and algorithm policies; never use personal data or fake emails as a real publishing identity.

### Creating a key pair

```sh
gpg --full-generate-key
```

GnuPG prompts for key type, length or algorithm, expiration, and user ID. Pick an organization-approved configuration and set a strong passphrase when prompted. A key used for public releases should have an expiration and a clear renewal/revocation workflow.

### Viewing fingerprints and subkey lists

```sh
gpg --list-secret-keys --keyid-format long --with-subkey-fingerprint
gpg --fingerprint
```

Record the full fingerprint of the release key in internal records and publish it through trusted channels. When picking a subkey for signing, confirm it has signing capability and is still valid.

### Exporting the public key

```sh
gpg --armor --export FULL_FINGERPRINT > maintainer-public.asc
```

Replace `FULL_FINGERPRINT` with the fingerprint of the key to publish. The file `maintainer-public.asc` is the ASCII-armored public key. You can double-check it:

```sh
gpg --show-keys --with-fingerprint maintainer-public.asc
```

Do not use `--export-secret-keys` to create a publicly shared file. Exporting secret keys is strictly for backups or key migration under approved security procedures.

## 6. Signing artifacts and verifying signatures

In the Maven Central workflow, artifacts can be signed using an OpenPGP **detached signature**. The signature is saved in a separate file, typically with the `.asc` extension:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
date-utils-1.2.0-sources.jar
date-utils-1.2.0-sources.jar.asc
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0-javadoc.jar.asc
date-utils-1.2.0.pom
date-utils-1.2.0.pom.asc
```

Depending on the release workflow, the artifacts requiring signatures and accompanying metadata files are determined by the publishing tool/portal. Do not assume only the main JAR needs a signature if the workflow requires signing all release components.

### Creating detached signatures

Example signing the main JAR:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0.jar
```

GnuPG produces `date-utils-1.2.0.jar.asc`. Depending on configuration, the tool may prompt for the passphrase to unlock the private key. Specifying an exact fingerprint avoids picking the wrong key when the keyring has multiple keys.

You can sign the POM and other artifacts similarly:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0.pom
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0-sources.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0-javadoc.jar
```

The commands above illustrate signing individual files. In a release pipeline, Maven/Gradle signing plugins or publishing tools can invoke GnuPG automatically and manage the artifact list; inspect plugin configuration to see exactly which files get signed.

### Verifying signatures

Recipients need both the artifact and the signature file:

```sh
gpg --verify date-utils-1.2.0.jar.asc date-utils-1.2.0.jar
```

GnuPG checks whether the signature matches the artifact content and corresponding public key. Other signatures can be verified using the same command pattern.

A successful verification result shows that the signature matches the data and the public key used for checking. It **does not by itself prove**:

- That the real-world or organizational identity of the private key holder has been verified.
- That the key belongs to the right Maven Central namespace.
- That the source code has no vulnerabilities or the artifact is benign.
- That the signed version is the latest or recommended version.

Therefore, before trusting a signature, verify the public key fingerprint via a trusted channel, its expiration/revocation status, and organizational trust policies.

## 7. Signatures, checksums, and namespace proof are not the same

| Mechanism | What does it detect/prove? | What does it NOT prove? |
|---|---|---|
Checksum (e.g., SHA-256) | Whether data matches the supplied digest | Who created the digest if the digest is unauthenticated |
OpenPGP signature | Data matches a signature created by the corresponding private key | Namespace ownership or absolute code safety |
Namespace verification | The party controls the namespace per portal workflow | That a specific artifact was properly signed |
Publishing credential | The account/process can perform publish actions per granted permissions | That artifact contents were not altered after release |

Checksums are useful for detecting data corruption in transit. However, if an attacker can replace both the artifact and an unauthenticated checksum, checksums alone cannot protect provenance. Digital signatures provide cryptographic verification anchored to a public key, yet the identity and trustworthiness of that public key must still be verified separately.

## 8. Key management in CI/CD

CI machines often need to sign artifacts automatically. This is a sensitive context because runners can be recreated, logs are stored, and multiple pipelines can run concurrently.

A secure design requires:

- Storing the private key or access to a signing service in an organization-managed secret store/vault.
- Granting secrets only to protected release jobs, never to every pull request from forks or untrusted code.
- Restricting who can run pipelines, edit workflows, and read secrets.
- Avoiding debug modes that can print secrets, passphrases, or key material to logs.
- Using short-lived credentials or a signing service/HSM if supported by the platform.
- Limiting agent caching and wiping temporary workspaces/credentials once the job finishes per policy.
- Having procedures to revoke keys, rotate tokens, and investigate if a runner is compromised.

If a private key must be imported into a GnuPG keyring on a runner, follow approved CI procedures and ensure data exists only inside a protected environment. Never pass a passphrase directly on a command line as a parameter string, since process lists, shell history, or logs can expose secrets.

### Distinguishing pipeline secrets

| Secret | Used for | Not a substitute for |
|---|---|---|
Private key passphrase | Unlocking key material to sign | Publishing token or portal password |
Private key | Creating signatures | Public key for verification |
Publishing token | Authenticating the job with the publishing service | OpenPGP signature |
Public key | Allowing consumers to verify signatures | Login credentials |

Managing each secret separately lets teams revoke the exact affected component during an incident. For example, if a publishing token leaks while the private key remains safe, revoke the token and audit publishing history; if the private key leaks, revoke/rotate the key and assess signed artifacts.

## 9. Key expiration, loss, or exposure

OpenPGP keys can have expiration dates. Key owners must track expiration dates and renew via supported procedures before releases are impacted. An older signature may still verify mathematically after a key expires, though consumer trust policies may evaluate it differently depending on signing time, expiration time, and revocation status.

### If the passphrase is forgotten

- There is no legitimate way to derive the passphrase from the public key.
- If the private key is currently unlocked in an agent or has a recoverable backup per procedure, follow approved recovery policies.
- If it cannot be unlocked and no recovery option exists, create a new release key, publish the new public key/fingerprint, and update the release workflow.
- Do not delete the old key from records if it was used to sign prior releases; consumers may still need the old public key to verify historical signatures.

### If the private key or passphrase is exposed

1. Stop pipelines/jobs capable of using the affected key.
2. Assess exposure scope: passphrase only, private key file, unlocked runner, or entire device.
3. Revoke access and revoke the key following the appropriate OpenPGP/portal procedure.
4. Generate a new key pair in a secure environment and publish the new fingerprint and public key via trusted channels.
5. Update CI/CD, release maintainers, and verification documentation.
6. Assess artifacts signed during the suspected window; notify stakeholders according to incident policy.

Never silently swap a public key on a documentation page without explanation. Consumers need to know from what time an old key was revoked or replaced in order to evaluate signatures of earlier releases.

### Revoking and publishing key status

OpenPGP supports a revocation certificate to mark a key as no longer trusted. Generate and store the revocation certificate when creating the key, in a separate secure location. When revocation is needed, publish the notice across channels consumers can inspect and update release records.

Revoking a key does not delete already-created signatures and does not automatically fix published artifacts. It signals that the key should no longer be trusted according to its revocation status. How historical signatures are evaluated depends on timing, timestamps, and consumer policy.

## 10. Checklist before signing and releasing

| Item | Question to confirm |
|---|---|
Selected key | Does the full fingerprint match the organization-approved release key? |
Capability | Does the key or subkey have signing capability and remain valid? |
Passphrase | Is it protected and absent from source code, logs, or command history? |
Private key | Do only release maintainers/jobs have access? Are backups encrypted with a recovery plan? |
Public key | Is it published through a trusted channel so consumers can verify the fingerprint? |
Artifact | Are version/GAV and contents exact, and unchanged after signing? |
Signatures | Do signature files match the exact artifacts and verify successfully? |
Namespace | Was the namespace verified independently of signing? |
CI/CD | Are secrets granted only to protected release jobs, with logs free of sensitive data? |
Recovery | Are renewal, revocation, key rotation, and incident response plans in place? |

A sample release flow:

```text
Build artifact
     |
     v
Inspect content and metadata
     |
     v
Select valid private key
     |
     v
Unlock with passphrase via protected mechanism
     |
     v
Sign artifact and POM
     |
     v
Verify signatures using public key
     |
     v
Upload per Maven Central workflow
     |
     v
Consumer downloads artifact + signature + public key
```

## 11. Self-check exercises

**Exercise 1.** A team wants consumers to verify the signature of `library-1.0.0.jar`. Which key should the team provide?

**Answer:** The public key corresponding to the private key that signed the artifact. Consumers do not need and must never receive the private key or passphrase.

**Exercise 2.** A passphrase-encrypted private key file is copied off a release machine. Does that mean the attacker can definitely sign artifacts immediately?

**Answer:** You cannot conclude for certain without knowing the passphrase and key state. However, private key file exposure is a serious incident; assess risk, protect the passphrase, check whether the key is unlocked in an agent, and consider revoking/rotating the key.

**Exercise 3.** GnuPG reports a valid signature. Does this prove the domain in `groupId` belongs to the publishing organization?

**Answer:** No. A signature only checks the relationship among data, signature, and public key. Namespace ownership must be verified via a separate process.

**Exercise 4.** Why should you not publish only a short key ID without a fingerprint?

**Answer:** A short key ID may not uniquely identify a key. A full fingerprint enables exact verification of the public key over a trusted channel.

**Exercise 5.** If the passphrase leaks while the private key has not been stolen, can the incident be ignored?

**Answer:** No. Determine which keys the passphrase can unlock, whether any backup or agent uses the private key, revoke the exposed secret, and evaluate whether the key could have been accessed. Response level depends on actual exposure scope.

## 12. Principles to uphold

Treat **the public key as verification information**, **the private key as signing authority**, and **the passphrase as the secret protecting private key usage**. Announce fingerprints through trusted channels, keep private keys inside controlled environments, manage passphrases via appropriate secret mechanisms, and prepare key revocation/rotation plans. When signing Maven Central artifacts, always verify signatures against the exact published files and manage namespace verification, publishing credentials, checksums, and digital signatures separately.
