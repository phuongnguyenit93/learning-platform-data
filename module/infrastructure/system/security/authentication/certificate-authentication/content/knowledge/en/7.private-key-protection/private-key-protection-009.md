# Preventing Key Exposure Through Code Repositories, Logs, Builds, and Deployment Packages

## Objective

A private key is a critical credential in systems using digital certificates. This key may represent a server, device, user, workload, or CA. If a private key is copied outside controlled boundaries, others can use it to impersonate the subject, establish connections under that identity, or sign data within the scope accepted for that key.

Private keys can leak in many places beyond the primary key store: source repositories, commit history, logs, debug output, temporary directories, caches, builds, deployment images, release packages, backups, and support systems. Deleting a file from the current directory does not guarantee earlier copies have disappeared.

This lesson belongs to `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`: understanding digital certificate authentication and related factors. It focuses on general private key protection principles, independent of programming language or deployment platform. After this lesson, you will be able to:

- Identify common leakage points for private keys across the development and deployment lifecycle.
- Distinguish private keys from certificates, public keys, and CSRs.
- Design rules preventing secrets from entering code repositories, logs, builds, and release packages.
- Organize key provisioning and usage under least privilege.
- Detect exposed keys using automated scanning and monitoring processes.
- Respond to incidents via revocation, key rotation, impact assessment, and copy control.
- Embed preventive controls into development, build, and release pipelines.

## 1. Why Must Private Keys Be Protected at Every Stage?

A digital certificate typically contains a public key and identifying information. Certificates can be sent to other parties to verify signatures or establish connections. The corresponding private key must remain within the control boundary of the certificate's subject.

Certain private keys carry immense blast radius:

- **Server TLS key:** anyone possessing the key can prove key possession during server authentication sessions while the certificate remains accepted.
- **Client or device authentication key:** anyone possessing the key can spoof the device or workload to systems trusting that certificate.
- **Code or package signing key:** anyone possessing the key can produce signatures making software or release packages appear to come from a legitimate publisher.
- **CA key:** anyone possessing the key can sign other certificates within the CA's authority. This is generally far more severe than compromising a single server key.

Not every private key holds the same scope of authority. Risk depends on certificate type, usage purpose, trust policy, validity period, revocability, and where the key is accepted. However, whenever the full usage history of a leaked key cannot be verified, that key must be treated as at risk of unauthorized use.

### Private Keys, Certificates, and CSRs Are Not the Same

| Component | Contents | Handling |
|---|---|---|
| Private key | Secret enabling cryptographic operations under the key's identity or role | Must be protected; never placed in code repos, logs, or release packages |
| Public key | Public half of the key pair, used to verify signatures or perform public operations | Can be distributed per protocol and policy |
| Certificate | Public key, identity, attributes, and CA signature | Usually distributed publicly; still verify contents and origin |
| CSR | Public key and request details, usually signed to prove key possession | Contains no private key; protect identity and transaction details |

A file whose extension or name suggests it is a certificate is not proof of its contents. Actual format and data type must be verified. Files containing blocks labeled as private keys—even encrypted keys—must be handled as sensitive material.

## 2. Common Leakage Paths

Private keys can appear outside the primary key store due to manual actions, misconfigurations, automated pipelines, or support tools. The table below summarizes locations to review:

| Location | How Leakage Can Occur | Primary Prevention |
|---|---|---|
| Source code repository | Accidentally committing key files, configs, or test copies | Never store keys in repositories; scan pre-commit and server-side |
| Version history | Key deleted in a newer commit still remains in old history | Scan history; treat as incident and rotate key |
| Pull requests, reviews, issues | Pasting key contents or attaching files containing keys | Safe sharing rules; scan text and attachments |
| Logs and telemetry | Printing environment variables, file contents, requests, or debug dumps | Never log secrets; redact sensitive data at source |
| Builds | Copying keys into output directories or intermediate bundles | Isolate secrets from outputs; scan each stage |
| Caches | Caches retaining key files, working directories, or decrypted data | Isolate caches, restrict permissions and TTL |
| Deployment images | Keys baked into image layers or default configs | Never bake keys into images; inject secrets at runtime |
| Release packages | Key files bundled into archives, installers, or packages | Inspect final package contents prior to release |
| Backups | Keys appearing in directory backups, snapshots, or support archives | Classify, encrypt, control access, and enforce retention |
| Workstations | Keys sitting in downloads, temp directories, or personal copies | Managed key stores, least privilege, and controlled cleanup |

Leaks do not occur solely from intentional exfiltration. A debugging step, an overly broad packaging glob, or an automated backup can push a key outside its protection boundary.

## 3. Preventing Private Keys from Entering Code Repositories

Source repositories are frequently cloned across workstations, build servers, forks, and archival systems. Thus, committing a private key to a repository can spawn many hard-to-inventory copies.

### Storage Rules

- Never commit real private keys into repositories, including internal or private ones.
- Never store keys in sample configs, illustrative examples, documentation, test fixtures, or deployment scripts.
- Never place keys inside a project directory assuming packaging rules will automatically exclude them.
- Never store key decryption passphrases in the same repository or alongside the key ciphertext.
- Never use production keys in development, testing, or demo environments.
- Never paste private keys into commit messages, review comments, issues, or support threads.

Removing a file in a new commit leaves it inside repository history if it was ever tracked. Ignore rules only prevent adding certain untracked files going forward; they do not erase data already committed, cloned, or backed up.

### Multi-Point Secret Scanning

An effective detection pipeline uses multiple layers:

1. **Pre-commit:** scan new files and changes for early warning.
2. **On pull request creation:** scan diffs and attachments where supported.
3. **Repository server-side:** perform independent checks before accepting pushes or merges.
4. **Periodic full-repository scans:** locate secrets lingering in history or older branches.
5. **Post-incident scans:** inspect forks, mirrors, and accessible copies across the organization.

Do not rely solely on developer-side scanners. Users can bypass hooks, use alternative clients, or upload directly to the server. Server-side checks and incident response procedures remain necessary.

### Identifying Private Keys

Scanners can look for private key block headers, common key formats, high entropy, or known content patterns. For example, text markers may include:

~~~text
-----BEGIN PRIVATE KEY-----
-----BEGIN ENCRYPTED PRIVATE KEY-----
-----BEGIN RSA PRIVATE KEY-----
-----BEGIN EC PRIVATE KEY-----
~~~

These markers aid detection only. Binary formats lack text markers; encrypted or packaged files may also miss simple pattern matches. Conversely, documentation may contain illustrative headers without real keys.

Therefore, scanners should combine format patterns, structural parsing, context, fingerprints, and verification workflows. When a finding may be a real key, restrict visibility of the contents and route it through a controlled incident channel. Never copy raw keys into tickets or chat messages asking others to verify.

### Do Not Treat Rewritten History as Proof of Safety

Deleting commits or rewriting history reduces exposure through certain paths, but does not prove all copies vanished. Others may have cloned, forked, mirrored, downloaded archives, or backed up the repository.

If a real key appeared in a repository, treat it as a key exposure incident. Cleaning history is a subsequent exposure-reduction step, never a replacement for disabling or rotating the key.

## 4. Preventing Private Keys in Logs and Telemetry

Logs, traces, error reports, and monitoring telemetry are often shipped to multiple systems, teams, and vendors. A private key written to logs can outlive the original file and replicate across analytics platforms.

### Log Sources to Control

- Application and system logs.
- Build, packaging, and deployment tool logs.
- Inputs or outputs of automation steps.
- Debug info and request traces.
- Error reports, crash dumps, and diagnostics.
- Command histories, process arguments, and printed environment variables.
- Support records, screenshots, and attachments.

Do not print key contents to confirm a file loaded successfully. Instead, log operation status, correlation IDs, or non-sensitive fingerprints when verification is needed.

### Redacting Data at the Source

The safest approach is avoiding putting secrets into log data in the first place. Redaction layers in log collectors act as a secondary guardrail, never the sole defense.

Example of safe logging:

~~~text
certificate_key_load: success
key_reference: key-ref-7f2a
private_key_material: [REDACTED]
request_id: req-1842
~~~

This example illustrates log structure only; reference values are not keys. In practice, reference IDs should also be evaluated to ensure they do not reveal internal details or allow unauthorized access.

Key rules:

- Never log key file contents or decrypted payloads.
- Never dump all environment variables when they may contain secrets.
- Never log parameters containing access paths or secret contents.
- Never embed keys inside error messages or exceptions.
- Never enable debug modes that dump full raw inputs in production environments.
- Redact data before shipping to centralized logging, telemetry, or third parties.
- Restrict log read access and retention durations based on sensitivity.

### Why Output Redaction Alone Is Insufficient

A log redaction filter may recognize only exact registered secret values. If a key is transformed, split, encoded, or placed in another field, filters may miss it. Tools may also emit data before redaction executes.

Design applications so keys are not loaded into loggable strings needlessly, never place secrets in exception messages, and inspect data paths end-to-end. Log redaction reduces residual risk; it does not replace avoiding secret logging.

## 5. Preventing Private Keys in Builds

Builds often generate numerous intermediate artifacts: output directories, archives, deployment images, installers, caches, and reports. Overly broad packaging rules can sweep a key sitting in a working directory into the build output.

### Isolating Secrets from Outputs

- Include in builds only files required for the deliverable.
- Never copy working directories or sensitive configuration folders indiscriminately.
- Never place private keys in resource folders, default configs, or sample data.
- Never generate production keys during software build steps if keys can be generated and managed where used.
- Use references to a key management service or secret store rather than raw key material.
- Grant secret access strictly to the step requiring it, for the shortest possible duration.
- Clean up temporary data post-step via controlled procedures, also handling caches and snapshots.

A build may require code or package signing. In that case, keep the signing key inside a signing service or appropriate security hardware. The build submits a signing request and receives the signature rather than exporting the private key into output directories.

### Never Bake Keys into Deployment Images

Deployment images are frequently copied, cached, shared across environments, and retained across versions. If a private key enters an image layer, deleting the key in a later layer does not remove it from earlier layers or image history.

Design images to contain application code and non-sensitive configuration. At startup, workloads obtain key access through a controlled mechanism such as a secret store, key management service, hardware security module, or workload identity. When signing or authenticating, prefer operations via references or cryptographic services that never export the key.

### Inspecting Intermediate Outputs

Scanning only the final release package is necessary but insufficient. Keys may enter caches, reports, temp files, or image layers before final assembly. Pipelines should map all outputs that can be retained, shared, or reused and scan at those boundaries.

## 6. Preventing Private Keys in Deployment and Release Packages

Deployment packages include archives, installers, packages, images, bundles, init scripts, configs, and operational docs. A clean package in a prior release does not guarantee the next release stays clean if packaging rules change.

### Controlling Package Contents

Before releasing:

- List expected files in the package.
- Compare actual contents against an allowlist.
- Scan for private keys, passwords, and other secrets across all readable or inspectable files.
- Inspect nested archives, image layers, and embedded resources.
- Check sample configs to ensure no real secret values appear.
- Verify packages contain no working directories, caches, or diagnostic data.
- Store scan results bound to the exact version ID and package digest.

A content manifest clarifies which files were intentionally packaged. However, manifests are useful only when reconciled against the actual finished artifact. Never trust an expected file list without verification.

### Secrets at Deployment Time

If a workload requires a private key, provision it after the package has been built and verified. Provisioning should bind to the specific workload identity and environment.

- Development environments never receive production keys.
- Each service receives only keys required for its function.
- Each environment maintains isolated keys and permissions.
- Access is revocable when a workload is removed or replaced.
- Keys are never written into static configs inside the package.
- Temporary copies and caches require retention, deletion, and inventory policies.

If a package needs to include public certificates, that does not authorize including corresponding private keys. Inspect actual file types rather than filtering only by filenames containing "certificate" or "key."

## 7. Designing Key Management Instead of Copying Key Files

An effective risk-reduction strategy is minimizing how many places a private key exists and how many people or processes can read it.

### Secret Stores and Key Management Services

A secret store controls storage, issuance, and revocation of secret values. A key management service or security hardware can execute signing, decryption, or authentication without returning raw private keys to the application.

When choosing a mechanism, clarify:

- Who can generate keys?
- Who can use keys?
- Who can export or back up keys?
- Which identities and purposes bind to each key?
- How is usage authority revoked?
- Which activities are logged and monitored?
- How are key rotation and recovery governed?

Not every system needs the same hardware tier. CA keys or release signing keys typically require stronger protection and separation of duties than test environment keys.

### Least Privilege

Key access should be granted strictly by need:

- Developers do not need to read production keys to build applications.
- Test pipelines do not need access to release signing keys.
- A service may only use keys belonging to its identity and purpose.
- Key store administrators do not implicitly need usage access to every key.
- Permissions to create, use, export, rotate, and revoke can be separated across distinct roles.

Even if a key is non-exportable, still control who can request the hardware or service to use it. Non-exportability does not make all signing requests safe.

### Short-Lived Keys and Workload Identities

Where supported, use workload identities and short-lived credentials instead of distributing static long-lived keys. This reduces the abuse window if credentials leak and cuts down copying keys across environments.

Still, short-lived credentials must be issued to the right workload, right audience, and right scope. Automated issuance needs a root of trust and controls preventing attackers from spoofing another workload's identity.

## 8. Isolating Keys by Purpose and Environment

Never share a single private key across unrelated roles. Separating keys limits blast radius and enables selective revocation.

Examples of separation:

| Scope | Appropriate Key | Principle |
|---|---|---|
| Development | Dedicated test keys | Never trusted in production |
| Integration testing | Test-environment keys | Represents test services only |
| Production TLS | Service- or workload-specific private key | Usage restricted by endpoint and identity |
| Code or package signing | Dedicated signing key | Usable only by authorized signing service |
| Intermediate CA | Scoped issuing CA key | Strict controls, monitoring, and revocation procedures |
| Backup/recovery | Policy-governed recovery keys/material | Separate authorization and auditing |

Reusing the same key between development and production risks letting a weakly protected test box or repo compromise live environments. If a dev key leaks, it must be incapable of authenticating in production.

Also weigh using one key across multiple hostnames or workloads. If one key represents too many identities, compromising it impacts numerous services. Consolidate only with clear operational justification and an evaluated trust scope.

## 9. Controlling CI/CD Pipelines and Automation

Continuous integration, build, and deployment pipelines touch repositories, secret stores, build hosts, and release systems. Overly broad permissions can turn a routine build step into an access path to production keys.

### Separating Permissions by Stage

- Source validation steps only need repository read access and test execution.
- Build steps do not need production keys unless performing required signing or authentication.
- Signing steps receive only permission to use the signing key for the right package and version.
- Deployment steps receive only permission to provision secrets to target workloads.
- Release steps must never automatically access unrelated keys.

### Restricting Permissions of Automated Jobs

An automated job may execute on code contributed by others. If that job holds standing access to production keys, untrusted code could attempt to read, copy, or invoke the key.

Evaluate:

- Which jobs run on changes from untrusted branches or sources?
- When are secrets injected into the execution environment?
- Are permissions scoped per job or shared across the entire pipeline?
- Can one job access logs, caches, or artifacts of another job?
- Who can modify pipeline definitions?
- Is independent approval required before sensitive key operations?

Masking secret variables in logs does not replace access restrictions. If a job can read a key, it can exfiltrate it over another channel or encode it to evade log filters.

### Ephemeral Execution Environments

Ephemeral build hosts or execution environments reduce long-term key retention if properly configured. Still, control snapshots, caches, logs, temp folders, disks, and administrative access. A supposedly ephemeral environment can leave data behind in underlying storage layers.

## 10. Detecting Exposed Keys

Prevention does not eliminate all mistakes. Systems require early detection and response workflows.

### Detection Signals

- Repository scanners detect blocks resembling private keys.
- Release packages contain key files missing from the approved manifest.
- Logs or error reports contain key markers or suspected key material.
- A key is accessed from an anomalous identity, device, or location.
- A signing service receives off-schedule or out-of-scope requests.
- A certificate is issued or used on an unregistered endpoint.
- Keys appear in unapproved backups or storage systems.

Not every alert is a true incident. Scanners may flag documentation examples, dummy keys, or unrelated encrypted blobs. Never dismiss an alert simply because a file resides in an internal repo or contains "test" in its name.

### Triaging Findings

When evaluating a finding, determine:

1. Is the data genuinely a private key?
2. Which certificate, subject, or environment does it belong to?
3. Is the key still valid and trusted?
4. Where may the key have been copied?
5. Who or which process had access?
6. Are there signs of unauthorized use?
7. Is this a production, test, CA, or retired key?

Verification must limit viewers and avoid pasting raw keys into unapproved tools or channels. Use fingerprints, key IDs, metadata, and management records for correlation.

## 11. Responding to Private Key Exposure

When credible evidence indicates a private key appeared in an unauthorized location, treat it as potentially compromised. Deleting the file where it was found does not make the key safe again.

A general response workflow:

### Step 1: Contain the Incident

- Restrict access to locations holding the exposed key.
- Halt releasing or copying additional builds containing the key.
- Record discovery timestamp, source, and responders.
- Preserve required forensic evidence without proliferating copies of the secret.
- Notify PKI or key management owners.

### Step 2: Scope the Impact

- Identify which certificate or role the key belongs to.
- Determine when the key may have become exposed.
- Locate copies across repositories, history, logs, caches, artifacts, packages, deployment images, backups, and support systems.
- Identify services or relying parties trusting that certificate.
- Audit key usage logs for anomalous issuance or signing indicators.

### Step 3: Invalidate and Rotate the Key

- Revoke affected certificates per CA and system policies.
- Block or remove key usage permissions in the management store.
- Generate a new key pair in a controlled environment.
- Submit a new CSR and complete verification and issuance.
- Update services, devices, and dependent parties to the new certificate.
- Confirm the old key is no longer used in operational workflows.

If the exposed key is a CA key, execute the corresponding CA incident response procedure, evaluate issued certificates, and notify dependent parties. Impact can span well beyond a single service.

### Step 4: Reduce Exposure of Remaining Copies

After the key is invalidated or replaced:

- Remove the key from active branches and distributed packages.
- Clean repository history via governed procedures if needed.
- Handle artifacts, caches, images, logs, and backups per retention policies.
- Contact owners of known mirrors, forks, or copies.
- Re-check storage points that may have received the key.

Never delay revocation or rotation merely to focus on rewriting history. Purging copies reduces ongoing exposure, yet cannot prove no external copies were made.

### Step 5: Verify Recovery

- Verify the new certificate is properly installed.
- Confirm dependent parties switched to the new key.
- Verify revocation status of the old certificate per policy.
- Re-scan affected repositories and release packages.
- Review root cause and add controls to prevent recurrence.
- Archive incident records, decisions, and verification outcomes.

## 12. Real-World Scenarios and Remediation

### Scenario A: Key Committed Then Deleted in a Later Commit

A team member accidentally adds a private key file to a repository. After noticing, they delete it in the next commit.

**Problem:** the key may remain in repository history, clones, forks, mirrors, and backups. Anyone with history read access can extract it.

**Remediation:** treat the key as potentially compromised; identify affected subjects and certificates; revoke or disable per policy; generate a new key; inventory copies; then scrub history and enforce server-side scanning.

### Scenario B: Debug Logs Contain Key Contents

A component dumps the entire configuration file on error. The config contains an unencrypted private key.

**Problem:** logs may ship to centralized platforms, vendors, or broadly permissioned teams. Fixing the config file does not remove already-distributed logs.

**Remediation:** stop logging sensitive data; restrict permissions and retention on affected logs; trace where logs were forwarded; treat the key as potentially exposed; rotate the key and audit logging configs.

### Scenario C: Key Appears Inside a Deployment Image

A build step copies the entire working directory into an image. A private key used in testing sat in that directory.

**Problem:** images get cached, pushed to registries, and deployed across environments. Deleting the key in a subsequent layer may not scrub earlier layers.

**Remediation:** halt distributing affected images; identify image versions and deployment targets; handle key exposure; rebuild clean images from scratch using allowlisted files; scan the final image and accessible layers.

### Scenario D: Encrypted Key Placed in a Release Package

A release package includes an encrypted private key file. Meanwhile, the decryption passphrase sits in an accompanying deployment config.

**Problem:** ciphertext and passphrase coexist inside the distribution bundle. Anyone obtaining both can recover the key. Even without the passphrase, ciphertext can be copied for offline cracking.

**Remediation:** treat the package as potentially exposing the key; identify recipients and copies; rotate the key if unauthorized access occurred; strip both keys and passphrases from packaging workflows; shift to runtime secret delivery or a key management service.

### Scenario E: Test Key Used in Production

A team reuses a test key to save configuration time.

**Problem:** test keys may have been shared widely, stored in fixtures, or committed to repos. Once trusted in production, key compromise blast radius expands significantly.

**Remediation:** replace production keys with keys generated and governed under production policy; remove trust in the test key in production environments; audit all services accepting that key.

## 13. Embedding Controls Across the Development and Release Lifecycle

An effective policy operates continuously, not solely right before release.

| Stage | Required Control | Operational Evidence |
|---|---|---|
| Design | Classify keys, define subjects and trust scopes | Key inventory and permission diagrams |
| Key generation | Generate in controlled boundary, select compliant algorithms | Key creation records and key IDs |
| Development | Keep real keys out of repositories and sample data | Scan results and review rules |
| Build | Avoid copying keys into outputs, caches, or logs | Output scan reports and job permission configs |
| Signing | Use controlled signing service or security hardware | Key usage logs and release IDs |
| Packaging | Scan packages, image layers, and nested contents | Manifests and package verification results |
| Deployment | Provision secrets by workload identity, environment, and least privilege | Provisioning records and access permissions |
| Operations | Monitor usage, rotate, and revoke | Audit logs and lifecycle schedules |
| Retirement | Disable keys, handle copies, and update trust | Revocation records and inventory checks |

### Automated Checks Must Have Explicit Scope

A scanning suite should define:

- Which key types and formats must be detected.
- Which locations are scanned: code diffs, history, logs, artifacts, images, packages, and backups.
- How findings suspected to be real keys are triaged.
- Who is authorized to confirm false positives.
- How to prevent allowlists from becoming unchecked bypasses.
- How scan results bind to exact release versions.

If test keys must be generated for testing, use mock keys or dedicated keys untrusted in production. Never place real keys into documentation examples or tests merely to validate scanner detection.

## 14. Private Key Protection Review Checklist

Before merging changes or releasing packages, verify:

- [ ] No real private keys exist in source files, configs, docs, fixtures, or new commit history.
- [ ] Repositories are scanned both developer-side and server-side.
- [ ] File ignore rules are not mistaken for erasing committed data.
- [ ] Logs, traces, crash dumps, and error messages contain no keys or decrypted payloads.
- [ ] Environment variables and process arguments are not dumped wholesale.
- [ ] Builds do not copy sensitive directories into outputs or caches.
- [ ] Deployment images and image layers contain no private keys.
- [ ] Release packages are inspected for actual contents, including nested archives.
- [ ] Production keys are separated from development, testing, and sample data.
- [ ] Key usage permissions follow identity and least privilege.
- [ ] Signing keys operate via protected services or hardware where appropriate.
- [ ] Secrets are injected at runtime rather than statically packaged.
- [ ] Caches, artifacts, backups, and logs have explicit access and retention policies.
- [ ] Procedures exist to detect, revoke, rotate keys, and purge copies upon exposure.
- [ ] Scan and inspection results are tied to the exact released version.

## 15. Incident Analysis Exercise

A development team prepares to release a new version. During review, a scanner flags a block formatted like a private key in repository history. The team confirms the file was already deleted from the current branch. Meanwhile, a build job log contains partially redacted config output, and a deployment image from the previous version remains stored in the registry.

Formulate a response plan and answer:

1. Why is deleting the file from the current branch insufficient to conclude the key is safe?
2. Which copies outside the repository must be checked?
3. How do you determine which certificate or role the key belongs to without pasting key contents into a ticket?
4. When must the certificate be revoked and a new key pair generated?
5. In what order should logs, deployment images, and caches be handled to curb further exposure?
6. How do you identify which versions contained the key and which environments deployed them?
7. Which controls must be added to prevent keys from entering repository history and build outputs?
8. Who must approve resuming releases after rotating the key and verifying dependent parties?

**Self-check hints:**

- Repository history, clones, forks, mirrors, and backups may still hold the key.
- Logs and deployment images must be inventoried by version ID and storage location.
- Correlate using key fingerprints, certificate serials, reference IDs, and management records instead of sharing the raw key.
- If a real key left controlled boundaries, treat it as potentially compromised and execute revocation or replacement per policy.
- Purging copies reduces exposure but never replaces key rotation.
- Resume releases only once the new key is deployed, dependent parties have migrated, and scans no longer detect the old key in managed outputs.

Private keys must be protected from creation through revocation. Code repositories, logs, builds, caches, deployment images, and release packages can all create unintended copies. Secure design minimizes storage locations, restricts usage rights, scans across multiple boundaries, and prepares incident response workflows. Once a key is exposed, deleting files only limits exposure; scope the impact, invalidate or replace the key, and verify dependent systems have transitioned to new credentials.
