# Managing keys used in CI and planning key rotation

## 1. Why is key management part of the release workflow?

When a publisher signs artifacts for release to Maven Central, signatures are only meaningful if the private key is controlled across the build lifecycle. If the key leaks, others can create new signatures bearing that key's identity. If the key is lost or expires without a replacement plan, the team may be unable to sign the next release. If the pipeline mistakenly signs with an old key or fails to verify fingerprints, consumers may receive artifacts whose origin is hard to authenticate.

A JVM library release workflow must manage at least two independent credentials:

- **Publishing token:** authenticates the publisher with the Central Publisher Portal to submit bundles.
- **Private signing key:** signs the POM, JAR, and required release files so consumers can verify signatures.

This lesson focuses on the **private signing key** in CI/CD environments: where to store it, how to supply it to signing jobs, how to restrict access, how to monitor expiration, and how to transition to a new key when needed. The publishing token must still be managed separately; rotating the signing key does not automatically rotate the upload token.

After this lesson, learners can design signing flows for pipelines, distinguish expiration from key compromise, plan key transitions with an overlap phase, handle compromise incidents, and verify signature continuity after release.

## 2. Key model and information to manage

### 2.1. Private key, public key, and fingerprint

OpenPGP uses a key pair:

- **Private key:** the secret part used to create signatures. Only the publisher or an authorized signing service may use it.
- **Public key:** the part distributed to consumers for verifying signatures.
- **Fingerprint:** the cryptographic identifier of the public key. This is the value to compare when confirming a key truly belongs to the expected publisher.
- **Key ID:** a shorter identifier convenient for certain commands and tools, though it should not replace the full fingerprint in identity verification workflows.
- **Passphrase:** protects the private key at rest or when tooling unlocks the key for signing; a passphrase does not replace the private key.

A valid signature only indicates the signature matches the public key used to check it. Consumers must still verify the public key's fingerprint through a trusted channel independent of where artifacts were downloaded.

### 2.2. Key lifecycle record

Every key used for releases should have a management record:

| Field | Information to record |
| --- | --- |
| Full fingerprint | Key identifier authorized to sign releases |
| Owner | Responsible individual, team, or organization |
| Purpose | Signing Maven Central artifacts, which environments or products |
| Creation date | When key management began |
| Expiration date | When renewal or replacement is needed |
| Private key storage | Secret manager, compatible KMS/HSM, or dedicated signing environment |
| Authorized users/processes | Release team and authorized CI jobs |
| Public key distribution | Keyserver or official channel publishing the fingerprint |
| Status | Active, retiring, expired, revoked, or compromised |
| Signed releases | GAV, version, commit/build ID, and signing fingerprint used |

This record lets teams trace which release was signed by which key, who owns the key, whether the key remains authorized for use, and what notices are needed upon changes.

### 2.3. Primary key and signing subkeys

OpenPGP can organize a primary key alongside subkeys for dedicated purposes. Some organizations keep the primary key in an offline environment to manage identity and use a dedicated signing subkey in CI. This can reduce exposure of the primary key, yet should only be adopted when signing tooling and the target system's publishing requirements support that exact structure.

Before putting a subkey into a pipeline, test which key/fingerprint actually creates signatures, consumer verification capability, public key distribution, and Maven Central's current requirements. Do not assume all plugins, GPG agents, or validators handle subkeys identically. Without thorough testing, use a key model already verified compatible by your organization.

## 3. Designing private key storage and provisioning for CI

### 3.1. Prefer controlled secret stores

Private keys and passphrases must never be stored in source repositories, POMs, Gradle build files, public Docker images, logs, or shared caches. Suitable storage options include:

- The CI/CD platform's secret manager, scoped to environments or protected release workflows.
- Vault/KMS or a key management service that signing tools can integrate with.
- A dedicated signing service where the pipeline submits artifacts to sign and receives signatures back without ever downloading the private key directly.
- Compatible HSM systems or hardware devices if organizational policy requires private keys never to leave hardware.

Storage selection must consider OpenPGP integration capability, backup/recovery procedures, audit logs, and permission scoping. Not every KMS/HSM natively supports the OpenPGP formats or algorithms used by Maven/Gradle plugins; verify with real testing.

### 3.2. Grant keys only to trusted release jobs

Do not grant private keys to every build. A common design:

1. Pull requests from forks or untrusted branches may only run build/test and never receive signing secrets.
2. Release jobs run only from protected release tags or branches.
3. Secret access is bound to a release environment and authorized approvers.
4. Signing jobs run on isolated, ephemeral runners and never reuse workspaces from untrusted jobs.
5. Only the signing step receives the private key; ordinary compile/test steps do not need access to the key.
6. Logs must never print secret contents, private keys, passphrases, or sensitive environment variables.

If the CI platform supports OIDC for fetching short-lived secrets from a secret manager, you can use that mechanism instead of long-lived credentials in pipeline config. OIDC permissions must be scoped by repository, workflow, branch/tag, and environment; never grant one broad identity to all pipelines.

### 3.3. Using a temporary GPG home on runners

If a plugin needs local GnuPG, one approach is creating a per-job GPG directory, importing the private key from the secret store, signing, and deleting the directory on exit. Conceptual POSIX shell example:

```bash
export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"
trap 'rm -rf "$GNUPGHOME"; rm -f "$SIGNING_KEY_FILE"' EXIT

# Import key from temporary file injected by secret manager
gpg --batch --import "$SIGNING_KEY_FILE"

# Check fingerprint and key usability before signing
gpg --list-secret-keys --keyid-format long

# Plugin/build signs artifacts during the release step

# Trap cleanup removes GPG home and private key file when the job ends,
# even if the build or signing step returns an error.
```

This illustrates a Linux/macOS runner. On Windows, use temporary directory creation, ACLs, and file deletion appropriate for the runner. Cleanup commands should sit inside a block that always runs on job exit, even if building or signing fails.

Never store private keys inside workspaces that could be uploaded as CI artifacts, caches, or debug snapshots. If runners are reused, ensure keyrings and temporary files are wiped before the runner picks up the next job.

### 3.4. Protecting passphrases and GPG agent

Passphrases must come from a secret manager, never written directly into shell commands or command-line arguments that can appear in process lists. Prefer pinentry/agent or passphrase input mechanisms supported by the plugin and runner environment. If a temporary file is required, restrict read permissions, minimize lifetime, and delete it in cleanup.

The GPG agent can cache unlocked state for a configured duration. On shared runners, inspect cache timeouts, sockets, and home directories so subsequent jobs never inherit a previous job's unlocked state. On ephemeral runners, stop the agent and remove GPG home after signing.

Never enable plugin or GPG debug logging in release pipelines if logs could emit sensitive data. When investigating, use filtered logs and confirm secret masking config before sharing.

## 4. Separation of duties and change control

### 4.1. Principle of least privilege

Signing rights should be granted to as few people and jobs as possible:

- Regular developers have build/test permissions without read access to private keys.
- Release maintainers can trigger release workflows per policy.
- Signing jobs can use the key without necessarily having permission to administer or modify secrets.
- Key admins manage lifecycle, backups, and revocation without needing to execute every release directly.
- Consumers receive only public keys; they have zero access to signing secrets.

Separating roles reduces the risk that a single leaked token or compromised pipeline can simultaneously alter source code, read keys, and publish artifacts without a second control.

### 4.2. Approvals and auditing

For critical releases, enforce controls:

1. Release tags are created from reviewed commits.
2. CI verifies tag/commit and test status.
3. Authorized approvers approve the release environment.
4. The signing job records key fingerprint, GAV, commit SHA, and build ID.
5. The upload job uses a separate publishing token and records deployment ID/Portal status.
6. Audit logs contain no private keys, passphrases, or raw tokens.

Audit records should allow tracing **who approved, which workflow ran, which artifacts were signed, which key was used, and which deployment was submitted**. Fingerprints are identifying data suitable for logging; private keys must never be logged.

### 4.3. Never re-use signatures after artifacts change

Detached signatures are computed over file contents. If a publisher modifies the POM, JAR, Sources JAR, or Javadoc JAR after signing, old signatures no longer match the new content.

Therefore, the sequence must be:

1. Build final artifacts.
2. Inspect contents, metadata, and checksums.
3. Sign the exact files to be uploaded.
4. Verify signatures locally.
5. Create the bundle and upload without altering signed file contents.

If changes happen after signing, regenerate signatures for modified files and re-verify the entire bundle. Never reuse signatures from a prior build.

## 5. Tracking key expiration and preparing for rotation

### 5.1. Scheduling checks ahead of expiration

Do not wait until release day to check keys. Teams should automate reminders at milestones such as 90 days, 60 days, and 30 days before expiration. These are illustrative schedules; actual timing depends on organizational policy and approval processes.

Each check should confirm:

- The key has not expired and retains the proper signing usage.
- The private key remains accessible in the signing environment.
- The passphrase or unlocking mechanism works.
- Published public keys and fingerprints can still be retrieved.
- The pipeline can generate valid signatures on a test artifact.
- A rotation plan and responsible owner are ready if expiration is near.

You can inspect key information with:

```bash
gpg --list-keys --keyid-format long
gpg --list-secret-keys --keyid-format long
gpg --fingerprint YOUR_KEY_ID
```

Do not inspect only the UID name or short key ID. Record the full fingerprint, expiration, status, and signing capability. Distinguish key expiration from Portal token expiration; the two schedules are tracked independently.

### 5.2. Standard rollover plan

When a key nears expiration or the organization proactively rotates keys, execute a transition with an overlap phase:

1. **Preparation:** generate the new key in an approved environment; verify algorithm, key usage, expiration, and signing compatibility with plugins.
2. **Publish public key:** distribute the new public key to keyservers/official channels and announce the fingerprint on the website or release documentation.
3. **Verification:** test signing a sample artifact and verify with the new public key in an independent consumer environment.
4. **Update CI:** load the new private key into the secret manager, update configured key ID/fingerprint, and test the pipeline on a release candidate.
5. **Cut over releases:** begin signing new releases with the new key; clearly record the first version using the new fingerprint.
6. **Preserve historical verification:** continue distributing the old public key so consumers can check previously signed releases, unless the old key was compromised and must be marked revoked.
7. **Decommission:** remove the old private key from signing jobs once the transition phase is complete and no pipeline still depends on it.

During the overlap period, do not sign the same release with two keys just “to be safe” unless release policy requires it and tooling explicitly supports it. What matters is that consumers know which fingerprint signed which version.

### 5.3. Extending an existing key or creating a new key?

| Option | When appropriate | What to watch out for |
| --- | --- | --- |
| Extend current key | Key remains well-controlled, no sign of compromise, identity and workflow still fit | Update expiration, check keyserver/public key, and verify consumers receive updated info |
| Create new key | Change of owner, algorithm policy, signing environment, or desire to re-scope authority | Must announce new fingerprint, update CI, and keep old public key for historical signatures |
| Rotate signing subkey | OpenPGP architecture and tooling support separating signing key from primary key | Must verify subkey is published and accepted by Central Portal/plugins/consumers |

Extending expiration does not fix a compromised key. If compromise is suspected, treat it as a security incident and execute revocation/replacement rather than merely extending expiration.

## 6. Handling exposed, lost, or revoked keys

### 6.1. When private key exposure is suspected

If unauthorized access to a private key is discovered:

1. Immediately stop signing jobs and lock secret access.
2. Prevent pipelines from automatically releasing with the suspected fingerprint.
3. Determine the earliest time the key could have been exposed, which runners/jobs/repositories had access, and affected releases.
4. Generate a new key following approved procedures.
5. Generate and distribute a revocation certificate for the old key per OpenPGP procedure.
6. Announce the new fingerprint, old key status, and affected window via official channels.
7. Investigate artifacts signed during the affected window; coordinate with consumers and support processes to issue clear advisories.

Do not merely delete the secret from CI and consider the incident closed. If someone else copied the private key, deleting the publisher's copy does not revoke external copies.

### 6.2. Revocation versus expiration

- **Expired:** the key has passed its configured lifetime. Expiration is determined from key metadata.
- **Revoked:** the owner or authorized party issues a revocation indicating the key is no longer trusted for the stated reason.
- **Compromised:** the private key may have fallen under unauthorized control; this is a severe reason to stop use and revoke.
- **Lost:** the publisher no longer has access to the private key. Without a securely recoverable backup, a new key must be created; a private key cannot be reconstructed from a public key.

Expiration does not necessarily carry the same meaning as compromise. A signature created before expiration can still be checked cryptographically if the public key remains available, though trust policies and verification tools may show expiration warnings. Consumers must evaluate signing time, key status, and fingerprint announcement sources.

If a key is compromised, old signatures do not automatically reveal whether they were created before or after the attacker gained key access. Timestamps inside signatures do not prove signing time reliably without an independent timestamping authority. Teams must clearly announce the scope of releases requiring review rather than claiming all historical signatures are safe.

### 6.3. Generating and storing a revocation certificate

With GnuPG, you can generate a revocation certificate for a key via the appropriate workflow:

```bash
gpg --output revoke.asc --gen-revoke YOUR_KEY_ID
```

The revocation certificate must be stored safely, separate from CI runners, with strict access controls. It is not a private signing key, yet anyone holding it can issue a key revocation notice. Never put a revocation certificate into a public repository before revocation is actually needed.

When deciding to revoke, import/apply the revocation per GnuPG procedure and distribute the updated public key:

```bash
gpg --import revoke.asc
gpg --armor --export YOUR_KEY_ID > revoked-public-key.asc
```

These commands are conceptual examples; confirm exact key ID, keyring, and status before running against a real release key. Revocation has long-term impact on consumer trust—never test-run it against production keys.

### 6.4. Post-incident recovery

After establishing the new key:

- Audit all workflows, runners, secret stores, developer machines, and backups that previously held the old private key.
- Revoke or delete old credentials per policy, inspecting caches and logs so no unexpected copies remain.
- Update the new public key/fingerprint across official channels and release documentation.
- Create a new release with a new GAV/version if published artifacts need fixing or replacement. Never assume immutable artifacts on Maven Central can be overwritten.
- Announce which releases were signed with which key and what consumers should do.

## 7. Verifying signature continuity

### 7.1. Checking artifacts before and after rollover

Before switching keys, prepare a verification suite:

1. Pick an artifact published with the old key and the old public key.
2. Verify the old signature in a clean environment.
3. Sign a test artifact with the new key.
4. Verify the new signature using the new public key.
5. Check that the fingerprint reported by GPG matches the announced fingerprint.
6. Verify the pipeline logs the exact fingerprint and does not accidentally fall back to the old key.

Verification example:

```bash
gpg --verify report-core-1.3.2.jar.asc report-core-1.3.2.jar
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

The first and second commands succeed only when the corresponding public keys are present in the keyring and signatures match the exact files. If an artifact changed after signing, its signature will no longer be valid.

### 7.2. Recording release provenance

Each release should have a minimal provenance record:

| Field | Example |
| --- | --- |
| GAV | `com.example:report-core:1.4.0` |
| Source commit | Commit SHA of built source code |
| CI run | Workflow ID/build number |
| Build tool/JDK | Maven/Gradle and JDK used |
| Artifact checksums | SHA-256 of each release file |
| Signing fingerprint | Fingerprint of the key that signed |
| Portal deployment | Deployment ID/publish status |
| Timestamp | Timestamp from CI/Portal system |

Checksums verify file contents; signatures verify files carry a signature matching a key; provenance traces how artifacts were built. None of the three mechanisms completely replaces the other two.

## 8. Example timeline-based rollover plan

Suppose current signing key `K1` expires in 90 days. The team wants to use key `K2` for new releases:

| Time | Action | Required outcome |
| --- | --- | --- |
| T-90 days | Check K1 expiry, generate K2 in an approved environment | K2 has clear fingerprint, expiration, and owner |
| T-75 days | Publish K2 public key and fingerprint | Consumers can fetch and verify K2 |
| T-60 days | Test signing sample artifact with K2 in CI | Valid signature; job uses K2 only when configured |
| T-45 days | Switch release candidate to K2, run independent consumer check | Test artifact verified with K2 public key |
| T-30 days | Use K2 for new releases, record fingerprint in provenance | New releases trace cleanly to key |
| T-0 | Stop granting K1 to new signing pipelines if no dependencies remain | K1 retained only as public key for historical verification |

Milestones are illustrative only. If K1 is compromised, do not wait until T-0; halt usage and respond to the incident immediately.

## 9. Checklist for managing keys in CI/CD

Before enabling release signing jobs:

- [ ] Private key resides in an approved secret manager, KMS/HSM, or signing service.
- [ ] Passphrase is managed separately and never appears in commands/logs.
- [ ] Only protected release workflows/environments can access signing secrets.
- [ ] Pull requests from forks or untrusted branches never receive private keys.
- [ ] Signing runners are isolated with temporary GPG home and guaranteed cleanup on failure.
- [ ] Full key fingerprint is confirmed before signing.
- [ ] Public key and fingerprint are published via official channels.
- [ ] Expiration date, owner, and rollover plan are documented.
- [ ] Revocation certificate is stored separately under access controls.
- [ ] Pipeline records GAV, commit, build ID, checksums, and fingerprint.
- [ ] Artifacts are never modified after signing.
- [ ] Consumer test verifies signatures with the published public key.

## 10. Practice exercises and self-assessment questions

### Exercise 1 — designing the signing zone in CI

A project uses Maven, Central Publisher Portal, and GPG. Diagram a pipeline covering build/test, packaging, signing, signature verification, and upload. Mark which job needs the publishing token, which job needs the private key/passphrase, and which jobs must never receive any signing secrets.

### Exercise 2 — planning key rotation

Key `K1` expires in 45 days. The team expects two releases next month. Schedule creating K2, publishing the public key, testing signing in CI, cutting releases over to K2, keeping K1's public key for historical artifacts, and removing K1 from the pipeline. State the evidence to retain at each step.

### Exercise 3 — handling a compromise

A shared runner was compromised and the team is unsure whether the private key was read. Identify the first action, how to stop releases from continuing to use K1, information to collect, how to create/revoke keys, and how to notify consumers about potentially affected releases.

### Self-assessment questions

1. Why must the private signing key and publishing token be stored, permissioned, and rotated independently?
2. Why should private keys never be granted to build jobs from untrusted pull requests?
3. What risks does a temporary GPG home mitigate on runners?
4. How does a full fingerprint differ from a short key ID for verification purposes?
5. How does extending a key differ from creating a new key and revoking a key?
6. Why does a valid signature not by itself prove the public key belongs to the right publisher?
7. When a private key is compromised, why can you not simply delete the CI secret and keep using the key?
8. Why should the old public key be preserved to verify historical releases when the old key was not compromised?

Sound key management makes every release traceable, lets consumers verify signatures, and lets release teams rotate keys without breaking verifiability. This is part of the responsibility of distributing JVM libraries with clear provenance through Maven Central.
