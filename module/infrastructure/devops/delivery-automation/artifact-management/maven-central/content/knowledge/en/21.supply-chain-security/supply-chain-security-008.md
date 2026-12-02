# Preparing Incident Response When Signing Keys, Tokens, or Publishing Accounts Are Compromised

OpenPGP keys, Central Portal user tokens, and namespace management accounts protect different parts of the library publishing pipeline. When any of these credentials is exposed, an attacker can sign fake artifacts, upload unauthorized deployments, or take over namespace administration. If multiple credentials are exposed together, they can produce a release that appears valid in both signature and publishing origin.

Response must begin as soon as there is credible evidence of credential exposure. Do not wait for confirmation of abuse before revoking privileges. At the same time, preserve evidence, determine the potentially affected time window and coordinates, restore a clean release path, and notify consumers when there is a risk of forged artifacts.

This lesson belongs to the **Supply Chain Security** chapter of the Maven Central artifact management module. The module guides consuming and publishing JVM libraries: GAV identification, namespace verification, POM preparation, artifact signing, and release verification using Maven, Gradle, and CI/CD.

After this lesson, you can:

- Distinguish the impacts of compromised signing keys, Central Portal tokens, or publishing accounts.
- Trigger incident response, isolate pipelines, and preserve evidence.
- Properly revoke an OpenPGP key or signing subkey.
- Revoke and replace Portal tokens, and handle compromised accounts or members.
- Inspect potentially affected deployments, GAVs, signatures, digests, and workflows.
- Handle already-public artifacts under Maven Central's immutability policy.
- Restore safe publishing and notify consumers.

## 1. Understanding the Three Credential Types to Protect

These credentials do not substitute for one another:

| Component | Role | If compromised, an attacker can |
|---|---|---|
OpenPGP secret signing key | Creates signatures for POMs, JARs, and release artifacts | Produce signatures appearing to come from the key owner, sign malicious content, or forge builds |
Central Portal user token | Authenticates upload/publish requests | Upload deployments to namespaces the account has access to, depending on granted permissions |
Central Portal account | Signs in and manages organizations, namespaces, members, and tokens | Create/revoke tokens, modify members/permissions, or perform publishing actions per role |
CI/CD secret store | Supplies credentials to workflows | Expose tokens/keys to untrusted jobs or anyone able to modify workflows |
Runners and build agents | Executes builds, signing, and uploads | Read secrets in the runtime environment, swap artifacts before signing, or extract credentials from processes |

### Impact by Scenario

| Incident | Primary risk | Immediate priority |
|---|---|---|
Only Portal token exposed | Unauthorized upload/publish using token permissions | Revoke token, halt publish jobs, inspect deployments and audit trails |
Only signing key exposed | Signing fake artifacts, eroding signature trust | Revoke key/subkey, replace key, and identify signatures during the exposure window |
Portal account compromised | Creating new tokens, changing permissions, hijacking namespaces, or publishing | Lock access, recover identity, inspect members and audit logs |
Runner or workflow compromised | Reading tokens/keys and modifying artifacts before signing | Isolate runner, disable workflow, audit code, and rotate all secrets the runner accessed |
Both token and key exposed | Able to both publish and generate matching signatures | Treat as a severe supply chain incident, halt publishing, and investigate all GAVs |

An exposed token does not automatically prove the signing key was exposed. Conversely, an exposed signing key does not grant upload rights. However, if both were present in the same compromised runner or workflow, treat both as affected until a narrower scope is proven.

## 2. When Must Incident Response Be Triggered?

Do not wait for a malicious artifact to appear. Trigger the procedure upon any of these signals:

- Secret scanning detects a Portal token or private key in a repository, pull request, log, or package.
- A token, signing key, or settings file is accidentally pasted into an issue, chat, ticket, or email.
- An unknown runner, compromised build agent, or workflow runs untrusted code while secrets are accessible.
- Unusual sign-ins, token creations, permission changes, member changes, or namespace changes occur.
- Unexpected deployments, unplanned release GAVs, unknown tags, or signatures using unapproved fingerprints appear.
- Consumers report artifacts whose hash, signature, or content differs from the announced release.
- Staff with publishing privileges leave the organization without their tokens, namespace permissions, or keys being revoked.

If a secret appeared in public logs, treat the credential as exposed even after the log is deleted. Removing the display does not invalidate the token or private key.

## 3. Activating and Triaging the Incident

The discoverer must immediately notify the incident commander or security, release engineering, and namespace owner contacts. Assign one coordinator to maintain the timeline and release-status decisions.

### Reference Severity Levels

| Level | Condition | Action |
|---|---|---|
SEV-1 — critical | Account/namespace hijacked; both token and signing key exposed; unauthorized artifact published | Halt all releases, isolate pipelines, revoke credentials, notify security/legal/comms, and contact Central Support |
SEV-2 — high | Credible exposure of private signing key or Portal token; no unauthorized artifact seen yet | Halt related publishing, revoke credentials immediately, inspect deployments and audit logs |
SEV-3 — probable | Secret appeared in a restricted location with unknown access; runner or workflow shows anomalies | Isolate exposure source, rotate conservatively, and investigate |
SEV-4 — preventive | Legacy unused credentials found, departing member, or insecure key-storage practice | Revoke per change plan, audit permissions, and strengthen controls |

Severity can escalate as more indicators surface. Never downgrade severity merely because no suspicious deployment has been found yet; logs may be incomplete or retention windows insufficient.

## 4. Immediate Actions: Isolate While Preserving Evidence

In the first minutes, the goal is to prevent further credential use while preserving enough data to determine scope.

1. **Open an incident record.** Log reporter, UTC discovery time, credential type, discovery location, and coordinator.
2. **Halt automated publishing.** Pause release workflows, schedules, webhooks, or publish jobs that can access credentials.
3. **Isolate suspicious runners.** Stop accepting new jobs; preserve snapshots/logs per forensic procedures before deleting or rebuilding runners.
4. **Preserve evidence.** Export audit logs, workflow runs, deployment IDs, upload logs, commits/tags, artifact digests, and snapshots of relevant state.
5. **Revoke exposed credentials.** Act immediately after recording minimal essential details; do not let investigation prolong token validity.
6. **Notify accountable stakeholders.** Alert security lead, namespace owner, release manager, and teams needed to coordinate consumer communications.

If malicious activity is ongoing, containment takes priority. Evidence preservation should run in parallel when possible; never delay revoking tokens just to collect more logs.

### Do Not Destroy Traces

- Do not delete workflow runs, failed deployments, or logs before exporting evidence.
- Do not force-push or rewrite Git history before recording commits, actors, and timestamps.
- Do not delete keyrings, runner disks, or secret store versions needed for investigation before preserving forensic copies.
- Never paste private keys, tokens, or passphrases into support tickets to prove identity.
- Do not drop `FAILED` deployments if Sonatype needs to investigate; deployment files can aid investigation.

## 5. Responding When a Central Portal Token Is Exposed

Central Portal requires user tokens for publishing via the Portal API. Tokens are created from the User Tokens page in Central Portal; credential details are displayed only at creation and cannot be viewed again after closing the dialog. Tokens must be managed as secrets with publishing privileges.

### Revoking and Replacing

1. Pause all publish jobs using the affected token.
2. Identify which account owns the token, its display name, creation/expiration timestamps, and where it was installed.
3. Open the User Tokens page in Central Portal and use the delete/revoke action if provided by the current interface. If no self-service option is visible, you are unsure whether the token is invalidated, or account takeover is suspected, contact Central Support to request revocation and await confirmation. While waiting, keep publishing pipelines halted.
4. Generate a new token in Central Portal after the account and namespace are secured.
5. Update secret stores, Maven `settings.xml`, Gradle properties, CI environments, and related release systems.
6. Verify no copies of the old token remain in repositories, logs, caches, runners, artifacts, or personal machines.
7. Run a controlled test publish after verifying clean permissions and workflows.

**Deleting a token from GitHub Secrets or a secret manager does not revoke the token in Central Portal.** You must invalidate the credential on the provider side first, then replace the value wherever it is consumed.

### If the Portal Account Was Also Compromised

- Recover passwords through the Central Portal login page or the identity provider used to sign in.
- Secure linked email, Google/GitHub/SSO accounts; change passwords and enable MFA as supported by the identity provider.
- Revoke sessions, app passwords, or login tokens as supported by the identity provider.
- Audit organization members, pending invitations, Admin/Member roles, and namespace permissions.
- Check for newly created tokens, newly claimed namespaces, permission changes, and unrecognized publishing activity.
- If an Admin account is compromised, coordinate with Central Support; Organization Management documentation states that an Admin cannot suspend or modify the permissions of another Admin.

If the suspected account is a Member, an Organization Admin can temporarily suspend the member in the Portal. Suspended users lose organization access and cannot publish to namespaces belonging to that organization. If permanent removal is required, an Admin can remove the member after documenting rationale and evidence.

### Never Send Credentials to Support

Central Support will never ask for usernames/passwords, publishing tokens, PGP private keys, or secrets for verification. Sonatype explicitly states that if a publisher sends such information to Support, they will treat the credentials as compromised; the password will be reset and publisher tokens revoked. When opening a ticket at central-support@sonatype.com, send only deployment IDs, GAVs, timestamps, redacted logs, and incident descriptions.

## 6. Responding When an OpenPGP Signing Key Is Exposed

A private key can be used to forge signatures appearing to originate from the key owner. Whenever key copying is suspected, treat the key as untrusted for signing new releases, even without proof of use.

### Identifying Exact Exposed Key Material

Record:

- Primary key fingerprint and key ID.
- Whether the private primary key, signing subkey, or entire keyring was exposed.
- Where the key resided: CI secret, keyring file, GnuPG home, hardware token, HSM, or developer machine.
- Who and which workflows had read access to the key.
- Time window during which the key could have been accessed.
- GAVs, `.asc` signatures, and deployments signed during that time window.

If only a signing subkey was exposed while the primary key remained protected, the subkey can be revoked individually using the primary key. If the primary private key was exposed, lost control, or cannot be trusted, revoke the entire OpenPGP certificate and transition to a new key.

### Using a Revocation Certificate

GnuPG generates a revocation certificate so the key owner can announce that a public key is no longer in use. Generate and store the certificate at key creation time, separate from the private key. When a compromise occurs:

1. Retrieve the revocation certificate from protected offline storage.
2. Verify the certificate fingerprint matches the exact key to revoke.
3. Import the revocation certificate into the management keyring.
4. Export/update the public key containing the revocation notice.
5. Distribute the revoked public key across keyservers and the project's official channels.
6. Update security documentation so consumers know the old fingerprint is no longer valid for new releases.

General command example:

```sh
gpg --import revoke.asc
gpg --fingerprint OLD_KEY_ID
gpg --keyserver keyserver.ubuntu.com --send-keys OLD_KEY_ID
gpg --armor --export OLD_KEY_ID > old-public-key-revoked.asc
```

`revoke.asc` must be a valid revocation certificate for the exact key. Never send or upload the private key. After importing, verify the output and fingerprint before distributing the revoked public key.

### Revoking Only a Signing Subkey

If the primary key remains safe while a signing subkey was exposed, open the key in GnuPG and select the exact subkey from the list:

```text
gpg --edit-key PRIMARY_KEY_ID
gpg> list
gpg> key N
gpg> revkey
gpg> save
```

`N` is the actual subkey index in the `list` output; never copy a fixed sample number. Confirm the selected fingerprint/key ID is the exposed signing subkey, not an encryption subkey or the primary key. GnuPG revokes subkeys via `revkey`; do not use `delkey` to erase traces of a subkey that has already been distributed.

Then export and distribute the updated public key with revocation information:

```sh
gpg --armor --export PRIMARY_KEY_ID > public-key-updated.asc
gpg --keyserver keyserver.ubuntu.com --send-keys PRIMARY_KEY_ID
```

If the primary private key was also exposed, revoke the entire key rather than revoking only the signing subkey.

### If No Revocation Certificate Remains

- If you still control the primary private key, generate a revocation certificate per GnuPG instructions and store it safely.
- If the primary key is lost or unusable to create a revocation, contact keyserver administrators and public key distribution channels per their procedures; do not assume a public key can be deleted from all keyservers.
- Publish the old fingerprint and compromise status on the project's official website/repository, release notes, and security advisory.
- Generate a new key, verify its fingerprint through an independent channel, and update consumer verification details.

### Generating and Deploying a Replacement Key

1. Generate the new key on a clean signing machine or key-protection device.
2. Store the private key and passphrase in an HSM, hardware token, or controlled secret/signing service.
3. Export the public key, record its fingerprint, and verify the fingerprint via an independent channel.
4. Distribute the public key to keyservers supported by Central and on the project's official channels.
5. Update Maven/Gradle/CI configurations to sign with the new key.
6. Run a test build, sign a test file, and verify the signature from a clean machine.
7. Confirm the toolchain and signing workflow satisfy Maven Central's current GPG requirements before the first release with the new key.

Sonatype maintains dedicated documentation on GPG and signature verification requirements. That documentation notes compatibility considerations for signing subkeys with certain Maven/Nexus verifiers; therefore, whenever changing key structure or switching to subkeys, test the exact signature produced by your release toolchain and confirm it passes current Central requirements.

## 7. Investigating Potentially Affected Deployments and Artifacts

After blocking credentials, inventory all publishing activity within the exposure window. Do not look only for already-public artifacts; unpublished deployments may also contain malicious content.

### Inspecting Central Portal

- Retrieve the deployment list, deployment IDs, names, PURLs/GAVs, and upload timestamps.
- Compare statuses: `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, `FAILED`.
- Identify which workflow/run created each deployment and which token/account could have performed it.
- Check for deployments absent from the release schedule or created by unknown actors.
- For unauthorized `VALIDATED` or `FAILED` deployments, preserve details first; then consider dropping them per Portal procedures.
- For `PUBLISHING` or `PUBLISHED` deployments, contact Central Support immediately if unauthorized content is suspected; do not assume you can cancel them yourself.

If Sonatype assistance is needed for a `FAILED` deployment, do not drop it before saving evidence because deployment files can help investigation.

### Inspecting Artifacts and Signatures

For every suspicious GAV, save:

- POM, JAR, sources/Javadoc JARs, and `.asc` files.
- SHA-256 of every file downloaded from Central.
- Public key fingerprint used to verify signatures.
- PURL, repository URL, version, and appearance timestamp.
- Hashes of artifacts in internal build outputs and release manifests.

Compare against artifacts built from trusted commits/tags on a clean runner. A valid signature only indicates the file was signed with the corresponding private key; if the key itself was exposed, a signature is insufficient to prove the artifact was released by the legitimate team.

### Inspecting CI/CD and Accounts

Audit:

- Unusual workflow runs, unexpected tags/branches, and whether fork pull requests ran jobs with secrets.
- Changes to workflows, GitLab CI, Jenkinsfiles, reusable workflows, actions/plugins, and publish scripts.
- Unknown runners, runner persistence, background processes, files modified outside workspaces, and network egress.
- Secrets configured at repository, environment, organization/group, and secret-manager levels.
- Audit logs: token creation, permission changes, member invitations/removals, namespace access, role changes, and publishing activity.
- Credentials still cached in Maven `settings.xml`, Gradle user home, build caches, artifacts, logs, container images, and developer machines.

GitHub recommends auditing audit logs, workflow runs, code changes, and any credentials accessible to suspicious runs. If a secret appeared in logs, rotate it even if the system partially masked the value; redaction does not guarantee all transformations are hidden.

## 8. Assessing Already-Public Artifacts

Maven Central does not allow editing or deleting components once published. The immutability policy guarantees consumers can download identical content for the same release version. Therefore, incident response must shift to impact assessment and releasing remediated versions.

### Defining the Trust Window

Construct a timeline:

| Milestone | Meaning |
|---|---|
`T_last_known_good` | Last time keys, tokens, accounts, and runners were confirmed uncompromised |
`T_first_exposure` | Time when the credential may first have been exposed |
`T_first_suspicious_use` | First anomalous action observed |
`T_revoke` | Time when token/key/account access was invalidated |
`T_clean_rebuild` | First clean build using new credentials |

When the exact exposure time is unknown, use a wider window and mark releases within that window as requiring investigation. Never automatically label a release safe merely because its signature timestamp precedes discovery time.

### Classifying Releases

| Category | Handling |
|---|---|
Builds whose commit, digest, runner, and signature are all proven trustworthy before `T_first_exposure` | Can remain listed as unaffected, with supporting evidence |
Builds within the potential credential exposure window | Evaluate manually; compare artifacts against reproducible builds and trusted manifests |
Deployments created by unknown actors or with mismatched digests | Treat as suspicious releases; contact Central Support and publish an advisory if already public |
Releases signed by a compromised key during the exposure window | Warn consumers that signatures are insufficient to prove origin; provide the new fingerprint and upgrade instructions |
Releases with unverifiable provenance | Treat as unverified; stop promoting them as trusted releases |

Revoking a public key does not delete `.asc` files from Central and does not replace notifying consumers. Consumers must update public keys/revocation information and evaluate releases against the affected time window.

## 9. Notifying and Supporting Consumers

If unauthorized artifacts may have been published or signatures are no longer trustworthy, the team must notify quickly with clear scope and actionable guidance.

A security advisory should include:

- Library name, affected GAV/versions, and PURLs.
- Potentially affected time window and level of certainty.
- Old signing key fingerprint that was revoked or is no longer trusted.
- Replacement key fingerprint and where to obtain the official public key.
- Safe version recommended for upgrading.
- Instructions to inspect dependency trees, caches, and downloaded artifacts.
- Temporary mitigations if a patch is not yet available.
- Advisory link, contact channel, and next update time.

Do not claim every artifact in the window is malicious without evidence. Clearly distinguish `confirmed affected`, `potentially affected`, and `verified unaffected`.

### What Must Consumers Do?

- Identify projects using GAV/versions listed in the advisory.
- Delete or quarantine suspicious artifacts from caches/build images per internal policy.
- Upgrade to the newly published and verified version.
- Verify signatures against the new fingerprint through an independent channel.
- Rebuild applications and deploy per artifact-replacement procedures.
- Preserve logs and hashes if forensic investigation is needed.

For transitively resolved dependencies, use Maven `dependency:tree` or Gradle `dependencies`/`dependencyInsight` to identify which module pulls the affected artifact into the application.

## 10. Restoring a Clean Release Path

Re-open publishing only after resolving root causes and obtaining evidence of a clean system.

1. **Clean the source.** Revert or remove unauthorized workflow/script changes; review branch protection, tag protection, and merge permissions.
2. **Replace credentials.** Deploy new tokens, new keys, and least-privilege namespace permissions.
3. **Clean runners.** Decommission suspected compromised runners per forensic procedures; provision new runners from vetted images.
4. **Rebuild from trusted source.** Use reviewed commits/tags, version/checksum-locked dependencies, and pinned toolchains.
5. **Sign in a clean environment.** Use a controlled signer; verify fingerprints and signatures.
6. **Inspect the bundle.** Compare GAV, POM, artifact digests, signatures, checksums, and deployment contents.
7. **Approved publish.** Require manual approval for the first release after an incident.
8. **Post-publish verification.** Download artifacts from Central, compare digests, verify signatures, and test a clean consumer build.
9. **Enhanced monitoring.** Monitor token usage, audit logs, new deployments, and namespace changes during post-recovery.

### Never Reuse Old Credentials

Never return an old private key to CI merely because a new build succeeded. Never reuse an exposed token even after deleting it from logs. Never re-enable an old runner before concluding investigations. Every credential within potential access scope must be replaced or proven unaffected.

## 11. Preventing Recurrence

### Protecting Signing Keys

- Keep primary private keys in an HSM, hardware token, or controlled offline storage.
- Put only minimal signing material into signing services; avoid long-lived private keys in repository secrets when safer options exist.
- Separate build privileges from signing privileges; routine build/test jobs do not need private signing keys.
- Protect passphrases and revocation certificates separately.
- Schedule regular checks of expiration, fingerprints, access rights, and key-rotation procedures.
- Rehearse revoke/rotate procedures before an incident happens.

### Protecting Central Portal

- Use dedicated user tokens for publishers/service accounts; never share personal tokens in chat.
- Set appropriate expirations, name tokens by workload, and maintain a token inventory.
- Issue new tokens upon staffing changes or suspected exposure; delete unused tokens.
- Apply least-privilege organization member roles and namespace permissions.
- Maintain at least two securely managed Admins to avoid single-account dependency; protect Admin accounts with MFA and an identity provider.
- Audit Organization Audit Logs and memberships regularly.

### Protecting CI/CD

- Expose secrets only to protected branches/tags and approved environments.
- Never expose Portal tokens or signing keys to pull requests from forks.
- Separate build/test jobs from publish jobs; only publish jobs receive credentials.
- Pin actions/plugins to vetted versions or commits; review workflow changes.
- Use ephemeral runners or runners rebuilt after every job handling sensitive secrets.
- Restrict network egress of signing/publishing jobs where feasible.
- Enable additional secret masking, yet never treat masking as a primary defense.
- Enable audit logs, secret scanning, and retention long enough for investigations.

### Pre-Incident Readiness

- Maintain a credential map: where each token lives, who owns it, and which namespaces it accesses.
- Archive current key fingerprints, public keys, revocation certificates, and rotation instructions.
- Maintain an inventory of GAVs, deployment IDs, release owners, and repositories.
- Prepare a contact tree: security, release engineering, namespace admins, Central Support, and communications.
- Create advisory templates and incident response checklists.
- Run tabletop drills for token leaks, key leaks, and account takeovers on an organizational cadence.

## 12. Example Scenarios

### Scenario A: Portal Token Appears in CI Logs

A debug workflow prints the entire environment to logs. Secret masking fails to hide the token after a script transforms the token into another format.

**Response:**

1. Stop the workflow and invalidate the token in Central Portal.
2. Save the run ID, logs, commit, and timestamp when the token could have been read.
3. Inspect deployments and audit trails during the exposure window.
4. Delete logs/artifacts containing secrets per policy after preserving necessary evidence.
5. Create a new token, update the secret store, and run an approved test publish.
6. Fix the debug script so it does not print the environment and add secret scanning checks.

### Scenario B: Signing Key Extracted From Runner

A self-hosted runner is compromised and the attacker obtains the private key file and passphrase.

**Response:**

1. Isolate the runner and disable jobs that can use the key.
2. Revoke the signing key using its revocation certificate; if only a subkey was exposed and the primary key remains safe, revoke that exact subkey.
3. Distribute the revoked public key and publish the old fingerprint.
4. Inspect every artifact signed during the window when the runner could have been accessed.
5. Generate a new key on a clean signer, update build configurations, and test signatures.
6. Release a new version if any release is suspected; notify consumers.

### Scenario C: Central Portal Admin Account Hijacked

Unusual logins occur, a new token is created, and an unknown Member is invited to the organization.

**Response:**

1. Secure the identity provider account and request access recovery.
2. Have a trusted Admin audit audit logs, tokens, invitations, roles, and namespace permissions.
3. Suspend or remove suspicious members; revoke unaccepted invitations.
4. Contact Central Support if an Admin account is compromised or privileges cannot be revoked.
5. Inspect deployments across all organization namespaces.
6. Create new tokens after restoring access and re-enable pipelines with approval.

## 13. Incident Response Checklist

### In the First 15 Minutes

- [ ] Open an incident record and assign an incident commander.
- [ ] Identify suspected exposed credentials: key, token, account, runner, or multiple.
- [ ] Halt workflows/jobs capable of continuing to publish.
- [ ] Isolate runners or machines showing signs of compromise.
- [ ] Save timestamps, logs, run IDs, deployment IDs, commits/tags, and artifact digests.
- [ ] Revoke exposed credentials; do not wait for investigation completion.
- [ ] Notify security lead and namespace owner.

### During Investigation

- [ ] Determine `T_last_known_good`, `T_first_exposure`, and `T_revoke`.
- [ ] Audit token creations, account logins, and member/role/namespace changes.
- [ ] Inspect deployments from `PENDING` to `PUBLISHED` within the affected window.
- [ ] Compile lists of GAVs/PURLs and signature fingerprints.
- [ ] Compare artifacts against trusted build outputs and manifests.
- [ ] Preserve deployments/logs needed for Central Support.
- [ ] Classify releases as confirmed/potentially affected/unaffected.

### Before Re-Opening Publishing

- [ ] Old tokens are invalidated and new tokens issued.
- [ ] Old keys/subkeys are revoked and public revocations distributed.
- [ ] New key fingerprints are independently verified.
- [ ] Accounts, organization members, and namespace permissions have been audited.
- [ ] Workflows/runners have been cleaned or rebuilt.
- [ ] Clean build, signing, and bundle checks succeeded.
- [ ] Approval is obtained for the first post-incident publish.
- [ ] Consumers received advisories if any artifacts were affected.

## 14. Self-Check Exercises

**Exercise 1.** A Central Portal token was printed in logs, yet no strange deployment has appeared. Must it be revoked?

**Answer:** Yes. Treat the token as exposed, halt jobs, revoke the token on the Central Portal side, replace the token in the secret store, and inspect deployments/audit logs. Deleting logs does not invalidate the token.

**Exercise 2.** A signing subkey was exposed while the primary key stayed offline. Can you simply delete the subkey from the keyring?

**Answer:** Never merely delete it. If the public subkey was distributed, revoke the subkey so revocation information propagates to consumers; then distribute the updated public key. Verify the exact subkey before running `revkey`.

**Exercise 3.** A Central Portal token was exposed, yet the signing key was not. Are previously signed artifacts automatically considered forged?

**Answer:** Not automatically. Tokens and signing keys have different roles. Inspect deployments created with the token; if an unfamiliar artifact exists, compare signatures, digests, and build sources to determine scope.

**Exercise 4.** A published artifact carries a signature from a key later revoked. Can the artifact be deleted or the `.asc` file replaced on Central?

**Answer:** No. Public components are immutable. The team must announce the signature risk, publish the new fingerprint, release a safe version, and guide consumers to upgrade.

**Exercise 5.** A Portal Admin is compromised yet a Member can still sign in. Can that Member suspend the compromised Admin?

**Answer:** Not under the current Organization Management model. Only Admins can manage members; an Admin cannot suspend or change permissions of another Admin. Coordinate with another Admin and Central Support to restore access.

## 15. Recommended Operational Procedure

1. **Detect and triage.** Determine which keys, tokens, accounts, or runners may be exposed; open an incident record.
2. **Isolate.** Halt publishing pipelines, lock suspicious runners, and restrict release triggers.
3. **Preserve evidence.** Save audit logs, workflow runs, deployment IDs, GAVs/PURLs, digests, and timelines.
4. **Revoke.** Revoke OpenPGP keys/subkeys; invalidate Portal tokens; recover accounts and namespace permissions.
5. **Investigate.** Determine the exposure window, actors, deployments, and potentially affected artifacts.
6. **Assess consumer impact.** Compare artifacts against trusted builds, classify releases, and prepare advisories.
7. **Recover.** Generate new tokens/keys, clean runners, rebuild, and re-sign in a trusted environment.
8. **Publish remediation.** Use a new version, verify signatures/checksums, and perform post-publish Central checks.
9. **Notify.** Publish affected GAVs, old/new fingerprints, and upgrade instructions.
10. **Harden and drill.** Improve permissions, secret handling, auditing, revocation backups, and response procedures.

## References

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/)
- [Sonatype — Organization Management, Members and Audit Logs](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [GnuPG — OpenPGP Key Management](https://gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html)
- [GnuPG — GPG Manual and Revocation](https://www.gnupg.org/documentation/manuals/gnupg24/gpg.1.html)
- [GitHub — Responding to a Security Incident](https://docs.github.com/en/code-security/tutorials/secure-your-organization/respond-to-a-security-incident)
- [GitHub — Common Security Incident Investigation Areas](https://docs.github.com/en/code-security/reference/security-incident-response/investigation-areas)

When signing keys, tokens, or publishing accounts are compromised, you must simultaneously **revoke privileges that could be abused, preserve evidence, identify affected GAVs, and recover with new credentials in a clean environment**. For already-public artifacts, notifying consumers and releasing a fixed version is the proper remediation; existing content on Maven Central cannot be replaced.
