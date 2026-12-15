# Post-Compromise Rotation

## 1. What Is Post-Compromise Rotation?

**Post-compromise rotation** is the process of replacing cryptographic keys, credentials, and trust material that may have been leaked or used without authorization after a security incident is detected. Its goal is to **end continued abuse of the old material, establish a clean new trust domain, and restore operations on verified new keys**.

Merely flipping a key alias or creating a new KMS key version does not necessarily finish post-compromise rotation. If an attacker still holds a plaintext DEK, private signing key, HMAC secret, cloud token, or self-grant permissions, they can continue decrypting, forging signatures/MACs, or regaining access after the system believes rotation succeeded.

For example: an AES-GCM DEK was printed to a CI log. Operations rotated the KEK and rewrapped the encrypted DEK under the new KEK. However, the attacker had already downloaded the plaintext DEK from the log and can still decrypt historical ciphertexts. **Proper handling requires evaluating DEK replacement and re-encrypting affected data**, alongside addressing every copy and permission behind the exposure.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **Post-compromise rotation** belongs to the **Revocation and Compromise** chapter, connecting:

- Key lifecycle: generation, provisioning, storage, usage, rotation, revocation, and destruction.
- Symmetric keys, asymmetric keys, digital signatures, and HMAC/PSK.
- KMS/HSM, envelope encryption, DEK/KEK, and key wrapping.
- IAM, workload identities, trust anchors, certificates, and key inventory.
- Incident response, backup/DR, auditing, testing, and cryptoperiod governance.

**Core principle:** Rotate only after understanding **what the attacker may control, which material leaked, which data depends on it, and which control planes remain trustworthy**. Fresh keys must be generated and distributed from a domain with restored trust; if an attacker still controls that environment, they can steal the new keys too.

## 2. Goals and Post-Compromise Phases

Post-compromise rotation sits inside a broader incident response flow:

| Phase | Goal | Examples |
|---|---|---|
| **Containment** | Stop ongoing attacker activity | Isolate hosts, revoke tokens/sessions, deny KMS grants |
| **Eradication** | Remove persistence and root causes | Clean/rebuild workloads, patch flaws, replace compromised credentials |
| **Recovery** | Restore service in a clean trust domain | Provision new keys, cut over producers/consumers, restore data |
| **Post-compromise rotation** | Replace affected material and trust | Rotate DEKs/KEKs/signing/HMAC keys, certificates, and service credentials |
| **Validation/monitoring** | Prove the attacker has no way back | Negative tests, audits, old-key-use alerts, DR exercises |

Rotation may run alongside containment, yet **fresh keys must never be issued across channels or endpoints still controlled by the attacker**. During an active incident, the exact sequence is set by the incident commander and key owner according to danger level, availability needs, and evidence.

### 2.1. Rotation Does Not Replace Eradication

If the attacker can still edit pipelines, read secret managers, or assume privileged roles, they will capture replacement keys the moment they are provisioned. Therefore remediate **persistence, compromised identities, deployment paths, endpoints, and control planes** alongside key rotation.

### 2.2. Recovery Does Not Mean Re-Enabling All Old Permissions

Post-incident environments should start with **fresh or verified identities, least privilege, reviewed key policies, new secrets, and independent audits**. Never restore an old role or token wholesale just because an earlier config snapshot is convenient.

## 3. Classify the Compromise Type Before Selecting Rotation

Not every incident exposes raw key bytes. Classify accurately:

| Incident Type | What May Be Controlled | Primary Action |
|---|---|---|
| **Credential compromise** | Password, PAT, cloud access key, OAuth token | Revoke/rotate credential, audit operations used |
| **Identity/workload compromise** | IAM role, service account, instance/pod identity | Isolate workload, revoke sessions/grants, rebuild identity |
| **KMS/HSM API misuse** | Sign/Decrypt/Unwrap/GenerateDataKey calls | Block principal, inspect outputs and business actions |
| **Plaintext DEK exposure** | Direct payload encryption key | New DEK and evaluate payload re-encryption |
| **Plaintext KEK exposure** | Ability to unwrap encrypted DEKs | New KEK, dependency inventory, evaluate exposed DEKs |
| **Private signing key exposure** | Ability to sign outside KMS/HSM | New key pair and verifier trust updates |
| **HMAC/PSK exposure** | Ability to forge MACs or spoof peers | New secret, cut over producers/verifiers, reject old |
| **Certificate/CA compromise** | Ability to impersonate identities in trust domain | PKI recovery, trust-anchor/certificate rollout |
| **Recovery share compromise** | Ability to participate in threshold recovery | Revoke custodian, re-share/reconstitute per scheme |
| **Nonce/algorithm misuse** | Cryptographic security broken without raw key theft | Stop affected key use, replace key/migrate ciphertexts |
| **Unknown scope** | Unclear what the attacker obtained | Broad controlled containment, preserve evidence, investigate |

### 3.1. "Non-Exportable Key" Does Not Prove "No Data Exposure"

KMS may keep a KEK non-exportable while returning **plaintext DEKs** from `GenerateDataKey`/`Decrypt` to applications. If a compromised principal holds API permissions and captures outputs, DEKs can leak while the KEK remains safely inside the HSM.

### 3.2. "Sign Permission" Is Also a Form of Compromise Capability

Even when a private key stays inside an HSM, an attacker can use the HSM as a **signing oracle**. Investigate generated signatures, inputs/approvals, and Sign permissions. Replacing key material does not undo forged signatures already issued.

## 4. Exposure Assessment: Deciding What Must Be Replaced

Rotation choices must reflect **what the attacker could know, copy, or execute**, rather than just alert names or principal titles.

### 4.1. Mandatory Questions

- Does the attacker hold **raw key bytes** or only API invocation rights?
- Is the key exportable? Are plaintext outputs exposed via KMS SDK, HSM, application, or secret manager?
- Which credentials could re-grant access after revocation?
- Could the attacker alter **key policies, grants, trust stores, CI/CD pipelines, or secret provisioning**?
- Which ciphertexts, encrypted DEKs, backups, logs, or key shares were downloaded?
- Can the exact key material/version be identified rather than only an alias/reference?
- Which consumers or offline regions still rely on the old key?
- Do logs fully cover operations and the timeframe?
- Were derived keys or credentials created from a leaked parent secret?
- Can a clean environment be established before issuing new material?

### 4.2. Evidence Levels

| Status | Meaning | Decision Usage |
|---|---|---|
| **Confirmed exposed** | Evidence confirms material/credential reached unauthorized actors | Replace per incident policy |
| **Potentially exposed** | Exposure path existed; attacker acquisition cannot be excluded | Evaluate by sensitivity and blast radius; typically treat cautiously |
| **Misuse suspected** | Anomalous behavior without proof of raw material leak | Contain, inspect operations and outputs before deciding scope |
| **No evidence with adequate coverage** | Sufficient logging/controls back a bounded conclusion | Revoking permissions alone may suffice if policy/threat model permits |
| **Unknown due to evidence gap** | Logging or inventory insufficient | Never label "not compromised"; record residual uncertainty |

### 4.3. Distinguish Key ID from Key Material

Two key IDs can point to the same imported bytes; switching an alias creates no independent key. Conversely, one alias may resolve to a newer provider material version. Inventory needs **provider key identity, material version/provenance, and usage** to avoid rotating the wrong key or missing copies.

## 5. Root of Trust and Clean Recovery Environment

New keys are only trustworthy if generated, approved, stored, and distributed inside a **control domain no longer influenced by the attacker**.

~~~mermaid
flowchart TD
    A["Compromised environment"] --> B["Containment + preserve evidence"]
    B --> C["Eradicate persistence / rebuild trusted control plane"]
    C --> D["Verify IdP, IAM, CI/CD, KMS/HSM admin paths"]
    D --> E["Establish clean recovery identities"]
    E --> F["Generate replacement material in trusted boundary"]
    F --> G["Provision to authorized consumers"]
    G --> H["Verify cutover, deny old material, monitor"]
~~~

### 5.1. Components to Verify Before Generating New Keys

- **IdP/MFA:** administrator accounts, federation trusts, recovery codes, and sessions.
- **Cloud IAM:** root/admin roles, `AssumeRole`, `PassRole`, `CreateGrant`, policy mutations.
- **CI/CD:** runners, deployment keys, build artifacts, pipeline definitions, and signing jobs.
- **KMS/HSM:** operator accounts, key policies, grants, quorum, audit sinks.
- **Secret manager:** master credentials, access policies, replication, and cached secrets.
- **PKI/trust:** CAs, certificate issuance, JWKS publishing, and trust-store edit rights.
- **Endpoints:** clean images, EDR posture, malware persistence, and access paths.
- **Backup/DR:** source snapshots, restore identities, offline copies, and key recovery.

### 5.2. Never Generate New Keys on a Compromised Host

If an attacker holds root on the key-generation host or tampered with SDK/runtime code, they can steal plaintext keys at creation time. For sensitive keys, prefer **non-exportable KMS/HSM generation**, clean builds, verified workload identities, and Separation of Duties.

### 5.3. Trust-Anchor Compromise Needs Dedicated Recovery

If a root CA, IdP federation root, signing trust root, or KMS admin domain was compromised, rotating leaf keys alone is inadequate. **Rebuild the trust hierarchy**, distribute new trust anchors via an independent channel, update verifiers, and handle credentials issued during compromise.

## 6. Rotation Order Follows Dependencies, Not a Rigid List

A common sequence is:

1. **Contain compromised access:** revoke identities, tokens, sessions, grants, and self-escalation paths.
2. **Restore clean control plane/root of trust:** IdP, IAM, CI/CD, KMS/HSM admin, and auditing.
3. **Replace credentials used to manage/provision keys:** service accounts, deployment creds, API tokens, operator identities.
4. **Replace compromised trust/identity material:** CAs, signing keys, mTLS client certs, JWKS.
5. **Replace data-protection keys:** KEK/DEK/HMAC per exposure and dependencies.
6. **Cut over producers/consumers:** verify key versions, old-key acceptance, and caches.
7. **Re-encrypt/rewrap and recover data:** matched to key type and exposure level.
8. **Retire/destroy old material:** only after dependency, retention, and DR clearance.

This is a **reference sequence**, not mandatory order for every incident. For instance, a private signing key actively minting fake tokens may require urgent trust revocation before full CI cleanup completes. The incident commander must balance **halting ongoing attacker activity** against **issuing fresh keys into an uncleaned environment**.

### 6.1. Dependency Graphs Matter More Than Linear Order

A DEK may depend on a KEK; a KMS-calling service depends on IAM/workload identity; verifiers depend on CA/JWKS; recovery depends on custodian quorum. Replacing one node without securing its trust dependencies can leave an attacker reentry path open.

## 7. Plans by Key Material Type

| Affected Asset | Replacements Typically Evaluated | What Is Insufficient |
|---|---|---|
| Cloud/API credential | New credential, new identity/session | Rotating KMS alias only |
| Leaked plaintext DEK | New DEK and re-encrypt at-risk data | Rewrapping old DEK |
| Leaked plaintext KEK | New KEK, rewrap DEKs, assess DEK exposure | Disabling KMS key and claiming all blobs safe |
| HMAC/PSK | New secret, roll out, reject old | Revoking one user only |
| Private signing key | New key pair, revoke old trust, address signatures/tokens | Calling DisableSign in HSM only |
| TLS/mTLS private key | New key pair/certificate, update trust and sessions | Deleting file on one host only |
| CA/trust anchor | PKI hierarchy/trust recovery | Rotating leaf certificates only |
| Recovery share | Custodian/share reconstitution per scheme | Disabling account only |
| Nonce misuse | New key, stop old Encrypt, assess re-encrypt | Editing nonce metadata or rewrapping KEK |

### 7.1. Not Every Credential Is an Encryption Key

API tokens, PATs, SSH keys, workload identities, and certificate private keys can open doors to KMS or data. They require separate replacement/revocation followed by assessing **which key operations ran under that credential**.

## 8. Rotation After a DEK Compromise

A **DEK (Data Encryption Key)** directly encrypts payloads. If a plaintext DEK leaked, an attacker can decrypt any collected ciphertexts without contacting KMS.

### 8.1. Execution Flow

1. Identify the exact DEK material/version, algorithm, and all dependent objects/tenants/backups.
2. Block producers from further Encrypt calls under the compromised DEK.
3. Generate a fresh DEK via KMS/CSPRNG inside a clean environment.
4. Authenticate data access; **Decrypt and Verify** legacy records per approved workflow.
5. Re-encrypt plaintext using the new DEK, fresh nonce, and valid AAD.
6. Wrap the new DEK under an active KEK; update envelope metadata atomically via transaction/CAS.
7. Verify ciphertext/tag/AAD, tenant/object binding, and read-after-write.
8. Cut over consumers and backup jobs to the new version.
9. Monitor legacy DEK usage; retire/destroy per dependencies and retention.
10. Disclose clearly which data may have been read prior to migration.

### 8.2. Rewrap Is Insufficient When a DEK Is Compromised

~~~mermaid
flowchart LR
    A["Old ciphertext"] --> B["Leaked DEK-A"]
    C["Wrapped DEK-A"] --> D["KEK-v1"]
    D --> E["Rewrap to KEK-v2"]
    E --> F["New wrapped DEK-A"]
    B --> G["Attacker still holds DEK-A"]
    G --> H["Can still decrypt old ciphertext"]
~~~

Rewrapping changes the wrapper, **not DEK-A's bytes**. If an attacker copied DEK-A, they retain the ability to decrypt legacy ciphertexts.

### 8.3. Migration Must Account for Historical Data

Not every copy of data sits in the active primary database. Inventory object versions, archives, snapshots, replicas, exports, backups, and data already delivered to consumers. Re-encrypting live tables while ignoring archives leaves legacy ciphertexts decryptable with the leaked DEK.

### 8.4. Never Bypass AEAD Verification to Salvage Data

If tag/AAD verification fails, never return unauthenticated plaintext. Investigate corruption/tampering and recover from trusted backups or evaluated recovery procedures.

## 9. Rotation After a KEK Compromise

A **KEK (Key Encryption Key)** typically protects many DEKs. When a raw KEK leaks, an attacker can unwrap any matching encrypted DEK blobs they collected.

### 9.1. Response

- Block new Wrap operations and compromised principal access.
- Create a new KEK in verified clean KMS/HSM.
- Rewrap active DEKs under the new KEK; update keyRefs/material versions.
- Inventory encrypted DEK blobs the attacker could have obtained historically.
- Evaluate which DEKs may have been unwrapped offline.
- Where DEKs may have leaked, run DEK replacement/re-encryption by scope.
- Test Decrypt/restore on archives and DR before retiring the old key.

### 9.2. When Does Rewrap Alone Suffice?

If the event is strictly a **planned KEK migration** with zero sign of KEK/DEK exposure, rewrapping can preserve DEKs and ciphertexts. Once a raw KEK is copied, never assume legacy encrypted DEK blobs remain secret from the attacker.

### 9.3. A New KEK Does Not Replace a DEK

`KEK-v2` does not create a fresh nonce namespace for `DEK-A`. If payloads keep using `DEK-A`, `DEK-A`'s nonce state, usage counters, and cryptoperiod stay unchanged.

## 10. Rotating HMAC/PSK After Compromise

Shared HMAC keys or PSKs are often replicated across multiple producers and verifiers. Once leaked, an attacker can produce valid MACs outside the system.

### 10.1. Cutover Workflow

1. Identify every producer, verifier, tenant, partner, and environment holding the old secret.
2. Generate a new secret using an appropriate CSPRNG/KMS/secret manager.
3. Assign a key version/purpose and provision via authenticated channels.
4. Cut producers over to compute MACs with the new secret.
5. Verify verifiers installed the new version and validate exact key IDs.
6. End acceptance of the old secret per incident severity; never dual-verify indefinitely.
7. Investigate requests/MACs/replays during the incident window.
8. Revoke/retire the old secret and scan backups, logs, and CI artifacts.

### 10.2. Rotation Does Not Replace Anti-Replay

Requests bearing valid MACs under the old secret can still be replayed. Protocols need timestamps/challenges/sequences/operation IDs and replay state. Post-compromise, address both **secret authenticity** and **forged business requests**.

### 10.3. Segregate Secrets to Shrink Blast Radius

Never share one PSK across all services, partners, and tenants. Segregate per purpose, environment, peer, and tenant so one breach never forces rotating the entire trust domain.

## 11. Rotating Private Signing Keys and Restoring Verifier Trust

If a private signing key was copied, an attacker can sign outside HSM/KMS boundaries. Post-compromise rotation must address **both signers and verifiers**.

### 11.1. Steps

- Stop new Sign under the old key and revoke compromised principals/credentials.
- Generate a new key pair inside an HSM/KMS or appropriate protected boundary.
- Update the signing service, key ID/`kid`, and approval policies.
- Publish the new public key/certificate/JWKS from a trusted issuer/source.
- Make verifiers reject the old compromised key per policy.
- Check caches, token TTLs, offline verifiers, and federations.
- Investigate signatures/tokens issued during the incident window.
- Retain public verification history needed for audit/legal policy while blocking new signing under the old key.

### 11.2. JWT/JWKS

Changing `kid` while retaining the same private key bytes is not rotation. Deleting an old JWK from one endpoint does not prove all verifiers refreshed. Verify **issuer, audience, algorithm allowlists, cache expiries, token revocations, and effective verifier trust**.

### 11.3. Non-Exportable HSM with Abused Sign API

Even without raw private key export, an attacker calling Sign arbitrarily requires investigating signed inputs/digests/documents, approvals, and business rights. A fresh key or trust update may still be needed depending on severity, yet **the issue goes beyond raw key exposure**.

## 12. Rotating Certificates, CAs, and Trust Anchors

Certificates operate inside a trust ecosystem. Replacing one leaked leaf client certificate may suffice, whereas a **CA or trust-distribution compromise** demands broader action.

| Component | Post-Compromise Handling |
|---|---|
| TLS server private key | Generate new key pair/cert, deploy, verify clients |
| mTLS client private key | Issue new credential, revoke old cert, update authorization |
| Intermediate CA | Assess chain, revoke/replace CA, update trust stores |
| Root CA/trust anchor | PKI recovery via independent ceremony, distribute new trust |
| JWKS issuer key | Rotate signing key, update verifier trust/caches |
| SSH CA | Rotate CA key, revoke certs, update trust and principals |

### 12.1. Revoking a Certificate Does Not Delete the Private Key

Certificate revocation tells compliant verifiers to reject the credential, yet cannot erase copied private keys. An attacker holding the key can keep attempting impersonation against clients missing revocation updates.

### 12.2. Trust Propagation

CRL/OCSP, certificate caches, JWKS caches, pinned public keys, service meshes, and offline devices refresh on different schedules. Measure **effective trust** at verifiers, not merely CA/provider status.

### 12.3. Root Compromise Requires an Independent Distribution Channel

If the certificate issuance or trust-store delivery channel was compromised, pushing new trust anchors through that same channel lets the attacker swap keys again. Use an independent recovery channel and approval per PKI policy.

## 13. Rotating Workload Identities, API Credentials, and Service Secrets

Compromised cloud access keys, PATs, OAuth client secrets, or workload tokens often provide the **entry vector** into KMS or secret managers. Replace them inside a cleaned control plane.

### 13.1. Required Tasks

1. Identify the exposed credential and every identity/session derived from it.
2. Revoke legacy tokens/sessions, role assumptions, and credential-minting rights.
3. Check whether the attacker modified IAM, deployment manifests, service accounts, or secret policies.
4. Create new workload identities/credentials through managed mechanisms.
5. Grant strict least-privilege scopes and operations; never grant broad Decrypt/Sign merely for migration convenience.
6. Update producers, consumers, CI jobs, scheduled tasks, and offline agents.
7. Verify old credentials fail rejection checks with no refresh/reissue path left.
8. Audit all KMS/API operations executed under the old identity.

### 13.2. Never Confuse New Credentials with New Key Material

Rotating a cloud API key does not change DEKs/KEKs. Yet the old credential could have fetched plaintext DEKs, modified grants, or read sibling secrets. Trace **operation outputs and transitive permissions**, never stopping at credential revocation.

### 13.3. CI/CD Secrets Require Cleaning the Pipeline Too

If an attacker controls a runner or pipeline definition, they will capture replacement secrets on the very next deploy. Rebuild runners and verify repo protections, signing provenance, environment approvals, and artifact retention before injecting new credentials.

## 14. KMS/HSM Rotation After Compromise

KMS/HSM protects key material, yet incidents impact **material, API permissions, admin control, or audits** in distinct ways.

### 14.1. Four Cases to Distinguish

| Incident | Primary Response |
|---|---|
| **Decrypt-authorized principal compromised** | Revoke identity/grants, investigate returned DEKs/plaintext |
| **Raw KEK material exposed** | New KEK, audit collectible wrapped DEKs, replace DEKs as needed |
| **KeyAdmin/control plane compromised** | Rebuild IAM/KMS admin, grants, policies, audits, recovery roles |
| **HSM/quorum/recovery domain compromised** | Dedicated PKI/HSM incident, reconstitute/rekey, verify root of trust |

### 14.2. Never Rely Only on Enabled/Disabled State

Provider flags do not tell the whole application story. A key may be Disabled while already-exported raw material persists; conversely an Enabled key whose principal was revoked may block callers. Inspect **provider key state, effective policy, grants, sessions, app caches, and material provenance**.

### 14.3. KMS Automatic Rotation Does Not Automatically Rotate Every DEK

Some providers auto-rotate KEKs or managed keys. Applications may still store encrypted DEKs wrapped under legacy material versions or keep using long-lived generated DEKs. Distinguish **KEK material rotation, DEK replacement, rewrapping, and payload re-encryption**.

### 14.4. The Audit Domain Can Also Be Compromised

If an attacker had permissions to delete logs or alter audit sinks, restore **independent logging/retention** and mark the blind-spot period. Never treat "zero events" as "zero operations" when audit integrity was broken.

## 15. Recovery Shares, Backup Keys, and Key Ceremonies

Recovery shares or backup keys can reconstruct control over master material. When a shareholder, custodian, or backup location is compromised, evaluate **thresholds, copy counts, quorums, and all recovery routes**.

### 15.1. Steps

- Verify the actual scheme and threshold; never assume from roster headcount.
- Revoke smartcards, operator credentials, and ceremony privileges of affected custodians.
- Inventory share copies, escrow, backup media, and offline copies.
- Re-share/reconstitute or replace master material per scheme capabilities and policy.
- Ensure enough clean custodians remain to preserve availability for recovery.
- Drill recovery with independent approvers and audits.
- Never reconstruct plaintext master keys for transfer over email, wikis, or tickets.

### 15.2. Re-Share Differs from Rekey

Some threshold schemes support **refresh/re-share** to rotate shares/custodians while representing the same underlying secret. When the master secret itself leaked, re-sharing it **cannot make the old secret confidential again**; generate new master material and migrate dependencies.

### 15.3. Evaluate Backups as a Key Distribution Channel

An unprotected raw KEK backup defeats non-exportable enforcement in primary KMS. Inspect encryption at rest, access controls, custody, physical media copies, restore permissions, and backup creation times.

## 16. Derived Keys and Key Hierarchy: Rotate the Whole Tree When a Parent Leaks

A system may derive many keys from a **master secret, root key, or KDF input**. When parent material leaks, attacker recomputation threatens derived child keys too.

~~~mermaid
flowchart TD
    R["Leaked root/master secret"] --> KDF["KDF / key derivation"]
    KDF --> A["DEK-A"]
    KDF --> B["HMAC key-B"]
    KDF --> C["Signing seed-C"]
    A --> D["Encrypted dataset A"]
    B --> E["Webhook authentication"]
    C --> F["Signing identity"]
~~~

### 16.1. Never Rotate One Child Key While Leaving a Leaked Parent

If the attacker holds the parent secret and knows derivation context, they can re-derive new child keys. You must:

1. Replace the root/master secret with fresh material generated in a clean environment.
2. Review derivation labels, salts, contexts, algorithms, and versions.
3. Derive new child keys with explicit **domain separation**.
4. Update every consumer/producer to the new key version.
5. Re-encrypt/replace data or trust appropriately per child key type.
6. Block old parent/child versions per usage policy.
7. Audit and test to confirm no service keeps deriving from the old root.

### 16.2. Domain Separation Cannot Rescue a Leaked Parent

Distinct labels prevent cross-purpose key confusion, yet offer zero secrecy if an attacker holds the **parent secret** and required derivation inputs.

### 16.3. Do Not Assume Every Unrelated Key in the System Leaked

Only keys actually derived from or dependent on the compromised material sit inside direct derivation blast radius. Independently generated keys may remain unexposed, though shared credentials/control planes must still be checked.

## 17. Nonce Reuse, Algorithm Compromise, and Cryptographic Operation Failures

Post-compromise rotation also covers **broken cryptographic assumptions** even without raw key theft.

### 17.1. AES-GCM Nonce Reuse

Reusing `(DEK, nonce)` across multiple Encrypt operations compromises confidentiality and integrity. Response:

- Block new Encrypt calls under the affected DEK material.
- Identify exact key material and colliding nonce/operation pairs.
- Check multi-writer races, counter rollbacks, retries, and snapshot restores.
- Generate a fresh DEK and cut producers over.
- Evaluate re-encrypting legacy data, plaintext exposure, and tampering risk.
- Never reset nonce counters merely because a KEK or alias changed.

### 17.2. Algorithm or Protocol Downgrade

If an attacker forces weak suites or parsers accept unsafe legacy formats, rotating keys while leaving downgrade paths open fails to address root cause. You must:

- Tighten algorithm allowlists and protocol policies.
- Remove unsafe fallbacks.
- Migrate ciphertexts to approved suites via verified workflows.
- Restrict legacy readers under tight controls while banning new Encrypt under prohibited suites.
- Test rejection of unknown versions, duplicate fields, and downgrade attempts.

### 17.3. Never Edit Nonces/AAD Manually

Nonces, tags, ciphertexts, and AAD form an atomic AEAD record. Never tweak one field in place to "make a record pass." Always **Decrypt/Verify valid originals and re-Encrypt** under fresh material and metadata; if originals fail verification, follow approved recovery/evidence procedures.

## 18. Re-Encryption, Rewrapping, and Migration Consistency

Three commonly confused operations:

| Operation | What Changes? | Does Payload Ciphertext Change? |
|---|---|---|
| **Rewrap DEK** | Wrapped DEK / KEK reference / context | Typically no |
| **Rotate DEK** | Generates new data-key material | Yes once data is re-encrypted |
| **Re-encrypt payload** | Decrypt/Verify then re-Encrypt under new key/nonce | Yes |

### 18.1. Safe Migration Workflow

1. Snapshot affected objects and dependencies by **key material version**.
2. Assign operation IDs and target key versions per batch.
3. Read ciphertext + nonce + tag + AAD + encrypted DEK from a consistent revision.
4. Validate authorization and **Decrypt/Verify** the original.
5. Encrypt under the new DEK, fresh nonce, and chosen AAD schema.
6. Wrap the new DEK and update metadata atomically via **transaction/CAS**.
7. Read back and verify Decrypt/Verify using a production-equivalent reader.
8. Record migration state and reconcile timeouts/partial failures.
9. Clear old dependencies only after backups/archives/replicas are handled.

### 18.2. Avoid Inconsistent Dual-Writes

Updating ciphertext without updating encrypted DEK/nonce/tag in the same revision leaves readers seeing **new ciphertext + old wrapped DEK** or vice versa. Use immutable revisions, atomic manifests, or proper transactions.

### 18.3. Retries Must Never Re-Encrypt with an Already-Used Nonce

If storage times out after persisting ciphertext, read state back by operation ID first. Resend immutable records if intact, or allocate a brand-new unused nonce if re-encrypting under the same DEK. Never reuse reserved counters.

### 18.4. Chunked/Streaming Data

For chunked encryption, verify every chunk, nonce uniqueness, ordering, chunk count, and authenticated manifest. Partially re-encrypting while keeping an old manifest breaks consistency or enables truncation/reordering.

## 19. Post-Compromise Old-Key Policy

After replacing material, define **what the old key may still do**. Never use one generic "old key" state across every key category.

| Key Type | New Operations | Historical Operations |
|---|---|---|
| **Leaked DEK** | Block new Encrypt | Controlled Decrypt strictly for migration as needed; assess exposed data |
| **Leaked KEK** | Block new Wrap/Unwrap per policy | Controlled migration if needed; never treat old blobs as safe from attacker |
| **Leaked HMAC/PSK** | No new MAC generation | Verifiers reject old secret per appropriate cutoff |
| **Leaked signing private key** | Block new Sign | Public-key verification/history governed by trust & incident policy |
| **TLS/mTLS credential** | Stop new handshakes with old credential | Terminate/expire existing sessions/caches per policy |
| **Certificate/CA** | Stop issuing/accepting under old trust policy | Historical validation may retain archival evidence |
| **Recovery share** | Stop quorum participation for old share | Retain evidence/custody per retention; never reuse |

### 19.1. Decrypt-Only Is a Temporary Migration State

An old DEK blocked from Encrypt may need restricted Decrypt rights to migrate records. If the DEK leaked, Decrypt remains sensitive and requires explicit **principals, datasets, time windows, auditing, and shutdown deadlines**.

### 19.2. Never Maintain Old-Key Compatibility Indefinitely

Long compatibility windows give attackers extra room to exploit leaked secrets. Monitor old-key usage and enforce approved cutoffs. Once compromise is confirmed, favor rejecting old keys; exceptions must document residual risk and strict bounds.

## 20. Cutover, Cache Invalidation, and Stopping Attacker Re-Entry

Rotation succeeds only once **every producer, consumer, verifier, and recovery path** adopts the clean state.

### 20.1. Checkpoints

- JVM/native memory, DEK caches, HMAC secret caches, and signing agents.
- Kubernetes secrets, sidecars, service meshes, environment variables.
- CI/CD runners, deployment manifests, build artifacts, scheduled jobs.
- JWKS/certificate caches, trust stores, pinned public keys.
- Queues/DLQs, offline clients, batch workers, mobile devices.
- Multi-region KMS replicas, backup restore images, disaster recovery roles.
- Automation permitted to mint fresh credentials/grants.

### 20.2. Key Epochs and Monotonic Versions

Consumers should track the **current allowed key version/epoch**. Receiving stale post-cutover messages must not reactivate old material. Protect version state against rollback/replay from trusted sources.

### 20.3. Restarting Does Not Erase Secrets

Restarts clear volatile RAM, yet leave copies in logs, snapshots, backups, CI artifacts, or attacker endpoints. Cache invalidation belongs in the workflow, never substituting for material rotation after exposure.

### 20.4. Monitor Old-Key Usage

After cutover, alert whenever:

- Producers run new Encrypt/Sign/MAC/Wrap under the old key.
- Consumers present legacy tokens/certificates/roles.
- Non-migration principals call KMS Unwrap/Decrypt on the old key.
- Verifiers still accept legacy signing/HMAC keys.
- Backup/DR jobs attempt startup using stale secret versions.
- Fresh credentials get minted from un-rebuilt pipelines.

## 21. Post-Compromise Rotation Runbook

Runbooks translate incident assessment into actions with **owners, approvals, states, and evidence**. Never treat a single API 200 as finished.

~~~mermaid
flowchart TD
    A["Incident confirmed / suspected"] --> B["Contain access and preserve evidence"]
    B --> C["Rebuild or verify clean control plane"]
    C --> D["Inventory keys, identities, and dependencies"]
    D --> E["Classify exposure by material and operation"]
    E --> F["Approve replacement scope and migration plan"]
    F --> G["Generate new material in trusted boundary"]
    G --> H["Provision and cut over consumers"]
    H --> I["Re-encrypt / rewrap / update trust as needed"]
    I --> J["Verify positive and negative paths"]
    J --> K["Retire old use; clear dependencies"]
    K --> L["Monitor, document residual risk, and close"]
~~~

### 21.1. Incident Intake and Containment

- Record **incident ID, time window, principals, key references, environment, and severity**.
- Isolate compromised endpoints/workloads, revoke sessions/tokens, and block self-grant paths.
- Revoke KMS grants, IAM roles, and credentials per approved scope.
- When operations are abused, block specific operations or disable keys per provider semantics and blast-radius review.
- Preserve audits, logs, and forensic evidence before destructive changes erase investigative clues.

### 21.2. Restoring a Clean Control Plane

- Verify IdP/admin identities, MFA/recovery methods, and federation trusts.
- Rebuild CI/CD runners, deployment agents, and secret provisioning paths if controlled.
- Verify KMS/HSM admins, quorums, grants, key policies, and audit sinks.
- Inspect trust anchors, CA/JWKS publishers, and service identity issuance.
- Establish fresh recovery principals with least privilege and independent approval.

### 21.3. Defining Replacement Scope

Maintain a decision record per key/credential:

| Field | Required Details |
|---|---|
| **Asset identity** | Exact key ID/material version/credential ref |
| **Exposure state** | Confirmed, potentially exposed, misuse suspected, evidence gap |
| **Dependencies** | Consumers, ciphertexts, encrypted DEKs, backups, verifiers |
| **Required action** | Revoke, replace, rewrap, re-encrypt, trust update, or no material rotation |
| **Owner/approver** | Accountable owner and independent approver |
| **Cutover target** | New version, deadline, regions, and consumers |
| **Verification** | Positive/negative tests, restore tests, provider readbacks |
| **Residual risk** | Potentially exposed data, offline consumers, evidence gaps |

### 21.4. Generating and Provisioning Replacements

- Generate replacement material inside KMS/HSM or verified clean boundaries.
- Record key origin, algorithm, usage, version, owner, and cryptoperiod.
- Provision wrapped keys/credentials via authenticated channels matching exact identity and purpose.
- Never paste raw secrets into chat, email, issue trackers, unmanaged CI vars, or shell history.
- Separate requester, approver, executor, and auditor via SoD.

### 21.5. Cutover and Retirement

- Cut producers or consumers first per protocol; define explicit compatibility windows.
- Verify consumers load the right material/version, context, and scope.
- Block new old-key operations per policy.
- Reconcile timed-out or partially failed operations.
- Handle offline clients, regions, queue replays, and backup jobs.
- Retire/destroy old material only after dependency and recovery criteria pass.

## 22. Java 17: Post-Compromise Rotation Planning

The example below is a **pure planner** classifying assets and generating review/action sets. It makes no KMS calls, revokes no principals, generates no raw keys, and destroys no material. Production integrations connect incident inventories, approval services, provider SDKs, and independent auditing.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class PostCompromiseRotationPlanner {
    public enum AssetType {
        ACCESS_CREDENTIAL,
        DATA_ENCRYPTION_KEY,
        KEY_ENCRYPTION_KEY,
        SHARED_HMAC_SECRET,
        PRIVATE_SIGNING_KEY,
        CERTIFICATE_OR_CA,
        RECOVERY_SHARE,
        DERIVED_ROOT_SECRET
    }

    public enum Exposure {
        ACCESS_MISUSE_SUSPECTED,
        MATERIAL_POTENTIALLY_EXPOSED,
        MATERIAL_CONFIRMED_EXPOSED
    }

    public enum Action {
        REVOKE_IDENTITIES_AND_SESSIONS,
        CONTAIN_COMPROMISED_WORKLOAD,
        VERIFY_CLEAN_CONTROL_PLANE,
        PRESERVE_EVIDENCE,
        INVENTORY_DEPENDENCIES,
        ASSESS_EFFECTIVE_PERMISSIONS,
        REPLACE_ACCESS_CREDENTIAL,
        ASSESS_NEW_DEK_AND_REENCRYPT,
        ASSESS_NEW_KEK_AND_REWRAP,
        ASSESS_DEPENDENT_DEKS,
        REPLACE_SHARED_SECRET,
        REPLACE_SIGNING_KEY_AND_UPDATE_TRUST,
        REBUILD_PKI_TRUST,
        RECONSTITUTE_RECOVERY_SHARES,
        ROTATE_ROOT_AND_DERIVED_KEYS,
        CUT_OVER_CONSUMERS,
        INVALIDATE_CACHES,
        VERIFY_OLD_KEY_DENIED,
        VERIFY_NEW_KEY_AND_RESTORE,
        REQUIRE_INDEPENDENT_APPROVAL
    }

    public record IncidentAsset(
        String incidentId,
        AssetType assetType,
        Exposure exposure
    ) {}

    public record RotationPlan(
        String incidentId,
        Set<Action> actions,
        boolean materialReplacementReviewRequired
    ) {}

    public static RotationPlan plan(IncidentAsset item) {
        Objects.requireNonNull(item);
        Objects.requireNonNull(item.incidentId());
        Objects.requireNonNull(item.assetType());
        Objects.requireNonNull(item.exposure());

        if (item.incidentId().isBlank()) {
            throw new IllegalArgumentException("Missing incident ID");
        }

        EnumSet<Action> actions = EnumSet.of(
            Action.REVOKE_IDENTITIES_AND_SESSIONS,
            Action.CONTAIN_COMPROMISED_WORKLOAD,
            Action.VERIFY_CLEAN_CONTROL_PLANE,
            Action.PRESERVE_EVIDENCE,
            Action.INVENTORY_DEPENDENCIES,
            Action.ASSESS_EFFECTIVE_PERMISSIONS,
            Action.CUT_OVER_CONSUMERS,
            Action.INVALIDATE_CACHES,
            Action.VERIFY_OLD_KEY_DENIED
        );

        boolean materialRisk =
            item.exposure() != Exposure.ACCESS_MISUSE_SUSPECTED;

        switch (item.assetType()) {
            case ACCESS_CREDENTIAL ->
                actions.add(Action.REPLACE_ACCESS_CREDENTIAL);

            case DATA_ENCRYPTION_KEY -> {
                if (materialRisk) {
                    actions.add(Action.ASSESS_NEW_DEK_AND_REENCRYPT);
                    actions.add(Action.VERIFY_NEW_KEY_AND_RESTORE);
                }
            }

            case KEY_ENCRYPTION_KEY -> {
                if (materialRisk) {
                    actions.add(Action.ASSESS_NEW_KEK_AND_REWRAP);
                    actions.add(Action.ASSESS_DEPENDENT_DEKS);
                    actions.add(Action.VERIFY_NEW_KEY_AND_RESTORE);
                }
            }

            case SHARED_HMAC_SECRET -> {
                if (materialRisk) {
                    actions.add(Action.REPLACE_SHARED_SECRET);
                }
            }

            case PRIVATE_SIGNING_KEY -> {
                if (materialRisk) {
                    actions.add(
                        Action.REPLACE_SIGNING_KEY_AND_UPDATE_TRUST);
                }
            }

            case CERTIFICATE_OR_CA -> {
                if (materialRisk) {
                    actions.add(Action.REBUILD_PKI_TRUST);
                }
            }

            case RECOVERY_SHARE -> {
                if (materialRisk) {
                    actions.add(Action.RECONSTITUTE_RECOVERY_SHARES);
                    actions.add(Action.VERIFY_NEW_KEY_AND_RESTORE);
                }
            }

            case DERIVED_ROOT_SECRET -> {
                if (materialRisk) {
                    actions.add(Action.ROTATE_ROOT_AND_DERIVED_KEYS);
                    actions.add(Action.VERIFY_NEW_KEY_AND_RESTORE);
                }
            }
        }

        if (materialRisk) {
            actions.add(Action.REQUIRE_INDEPENDENT_APPROVAL);
        }

        return new RotationPlan(
            item.incidentId(),
            Set.copyOf(actions),
            materialRisk
        );
    }

    public static void main(String[] args) {
        var incident = new IncidentAsset(
            "ir-2026-118",
            AssetType.DATA_ENCRYPTION_KEY,
            Exposure.MATERIAL_CONFIRMED_EXPOSED
        );

        var plan = plan(incident);
        System.out.println(plan.incidentId());
        System.out.println(plan.actions());
        // Print action metadata only; never print key bytes or tokens.
    }
}
~~~

### 22.1. Planner Limitations

- It does not validate compromise evidence; `Exposure` must come from reliable incident assessment.
- Real incidents often span multiple asset types and dependency chains simultaneously.
- It knows nothing of specific KMS/HSM semantics, provider key states, or certificate revocation.
- It does not guarantee clean control planes, IAM least privilege, or SoD.
- It executes no rewrap/re-encryption and performs no data-exposure verification.
- Output is a **plan requiring review**, not blind automated execution.

Production orchestration needs **incident/action IDs, idempotency, approvals, provider readbacks, reconciliation, audits, kill switches, and safety guards**. Especially never grant `DestroyKey` to a planner just to "complete" a rotation.

## 23. Workflow State, Idempotency, and Concurrency

Post-compromise rotation can span hours or days across many teams and consumers. Use a state machine to prevent confusing **created new key** with **completed full cutover**.

~~~mermaid
stateDiagram-v2
    [*] --> CONTAINED: Access paths blocked
    CONTAINED --> TRUST_RECOVERY: Control plane verified
    TRUST_RECOVERY --> SCOPED: Assets and dependencies mapped
    SCOPED --> APPROVED: Replacement plan approved
    APPROVED --> MATERIAL_READY: New material generated
    MATERIAL_READY --> DISTRIBUTING: Provision to consumers
    DISTRIBUTING --> MIGRATING: Rewrap/re-encrypt/trust update
    MIGRATING --> VERIFYING: Cutover checks
    VERIFYING --> RETIRING: All required consumers verified
    RETIRING --> MONITORING: Old operations denied
    MONITORING --> CLOSED: Residual risk accepted
    CLOSED --> [*]
~~~

### 23.1. What Must States Actually Reflect?

- **CONTAINED:** compromised paths blocked and confirmed via readback.
- **TRUST_RECOVERY:** fresh identities/control planes verified.
- **SCOPED:** inventory/dependency graph sufficient for decisions.
- **APPROVED:** owners and independent approvers signed off replacement scope.
- **MATERIAL_READY:** provider created fresh material under proper key policy.
- **DISTRIBUTING:** consumers actively receiving the new version.
- **MIGRATING:** rewrap/re-encryption/trust updates executing.
- **VERIFYING:** positive/negative tests, data integrity, and DR restore verified.
- **RETIRING:** old material blocked from new use; dependencies cleared.
- **MONITORING/CLOSED:** monitoring persistence/old-key use and tracking residual risk.

### 23.2. Retries and Duplicate Events

1. Use stable incident IDs and action IDs.
2. Read provider state and operation status before retrying.
3. Reconcile on API timeouts; never assume an operation failed to execute.
4. Never spawn duplicate replacement keys from repeated webhooks.
5. Never flip aliases mid-resolution without consumer version pinning.
6. Use CAS/immutable revisions for envelope migration.
7. Mark batches complete only after **read-after-write verification**.

### 23.3. Preventing Conflicting Rotation Workers on the Same Key

One worker could rewrap DEKs while another begins re-encrypting. Enforce locks/leases or fenced revisioned state transitions so stale workers never overwrite newer metadata. Keep operations idempotent with explicit reconciliation.

## 24. Backups, DR, and Historical Data After Compromise

Backups frequently hold **old ciphertexts, encrypted DEKs, and legacy key references**. Rotation is incomplete if production uses new keys while archives/DR fail recovery or still rely on compromised material.

### 24.1. Dependency Inventory

~~~text
Compromised KEK-v1
   |
   +-- Wrapped DEKs for live objects
   +-- Encrypted DEKs in object versions
   +-- Database snapshots
   +-- Offline archives / legal retention
   +-- DR replicas and recovery media
   +-- Offline batch consumers
~~~

With DEK compromise, replacing the DEK and re-encrypting payloads must cover **all ciphertext copies**. Re-encrypting only live records leaves old backups decryptable under the leaked DEK.

### 24.2. Restore Tests Must Exercise Real Recovery Paths

1. Restore ciphertext, nonce, tag, AAD schema, and encrypted DEK from backup.
2. Use an approved recovery principal in a clean DR environment.
3. Unwrap with the right key version; verify trusted tenant/object scope.
4. Decrypt/Verify payload via a compatible reader.
5. Verify apps never reuse legacy credentials or legacy Encrypt keys.
6. Verify audits, access controls, and key availability.
7. Document which backup generations migrated versus which remain pending.

### 24.3. Do Not Destroy Old Keys Simply Because Production Cut Over

An old key may remain necessary to read backups, archives, or historical signatures. If compromised, manage retention risk via tight Decrypt boundaries, isolated recovery, archive re-encryption, and deadlines. Destroying too early destroys valid data.

### 24.4. Crypto-Shredding After Compromise

Destroying material in KMS cannot erase raw copies already held by an attacker. Crypto-shredding applies only across **organizationally controlled copies and recovery paths**, backed by provider evidence. Never treat deleting a `keyRef` row in a database as destruction proof.

## 25. Auditing, Evidence, and Post-Rotation Monitoring

Every replacement must trace **why it changed, who approved it, what new material is active, which consumers migrated, and where the old key remains referenced**.

### 25.1. Illustrative Audit Record

~~~json
{
  "incidentId": "ir-2026-118",
  "actionId": "rotate-dek-batch-042",
  "action": "REENCRYPT_WITH_NEW_DEK",
  "assetRef": "orders/dek-material-v12",
  "replacementRef": "orders/dek-material-v13",
  "scopeRef": "tenant-42/orders-2026",
  "requestedBy": "rotation-worker-prod",
  "approvedBy": "security-approver-17",
  "sourceRevision": 91,
  "targetRevision": 92,
  "result": "VERIFIED",
  "verifiedAt": "2026-11-28T04:10:00Z"
}
~~~

This is an illustrative schema, not a universal KMS standard. Never record plaintext DEKs/KEKs, private keys, HMAC secrets, bearer tokens, or sensitive business payloads.

### 25.2. Evidence to Retain

- Incident report, scope, time window, and confidence assessment.
- Revoked principals/sessions/grants with provider readbacks.
- Pre-migration key inventory and dependency snapshot.
- Approvals, action IDs, new key references/material versions.
- KMS/HSM operation records, consumer cutovers, and negative tests.
- Rewrap/re-encryption coverage, integrity checks, and restore outcomes.
- Old-key-use metrics, pending consumers, exceptions, and deadlines.
- Residual data exposure, evidence gaps, and risk owner.

### 25.3. Post-Rotation Monitoring

Track at minimum:

- Old keys still executing new Encrypt/Sign/MAC/Wrap.
- Old credentials/roles/sessions still accepted.
- Old JWKS/certificates/HMAC keys still trusted by verifiers.
- Non-migration Unwrap/Decrypt under the old KEK.
- Consumers/regions failing to adopt the new key epoch.
- New credentials logged or showing anomalous reads.
- Re-encryption failures, revision conflicts, or failing backup restores.
- Attacker persistence reappearing through pipelines, endpoints, or identities.

### 25.4. Do Not Close Incidents Merely Because Key Rotation Reached 100%

Every key in inventory might be rotated while the attacker retains **persistence**, credential-minting rights, or trust-distribution control. Closure demands **eradication, effective deny, clean control planes, data/trust recovery, and accepted residual risk**, not key-version counts alone.

## 26. Case Studies: Common Post-Compromise Rotation Patterns

### 26.1. Case A — DEK Leaked in CI Logs

A pipeline logged a plaintext DEK, archived in artifact storage. An attacker could download both logs and ciphertexts from object storage.

**Response:**

1. Stop the logging pipeline and preserve evidence.
2. Revoke CI credentials, access tokens, and anomalous artifact read rights.
3. Verify runner/pipeline/control plane cleanliness before issuing new keys.
4. Identify DEK material, objects, backups, and exposure duration.
5. Generate a new DEK; block Encrypt under the old DEK.
6. Re-encrypt identified payloads, updating encrypted DEK/nonce/tag/AAD by revision.
7. Handle archives and snapshots, not live data alone.
8. Assess data breach: attacker may have decrypted prior to migration.
9. Add secret redaction, scanning, and tests blocking key-byte logging.

**Lesson:** A non-exportable KEK does not protect plaintext DEKs printed to CI logs.

### 26.2. Case B — KEK Copied Alongside Encrypted DEK Backups

A backup operator copied a raw KEK and downloaded multi-tenant encrypted DEK blobs. The KMS account was later revoked, yet the attacker retains both assets.

**Response:**

1. Isolate backup access and revoke operator credentials/quorum.
2. Restore clean KMS/HSM administration, audits, and recovery identities.
3. Generate a new KEK and rewrap valid active DEKs.
4. Assess downloaded encrypted DEK blobs: the attacker can unwrap them with the old KEK.
5. Identify potentially exposed DEKs and re-encrypt corresponding data with fresh DEKs.
6. Run archive/DR restore tests; log migrated generations.
7. Retire old KEK after dependency/retention review without assuming Disable erased attacker copies.

**Lesson:** When an attacker holds both KEK and wrapped DEKs, rewrapping live blobs does not protect previously stolen blobs.

### 26.3. Case C — Private Signing Key Stolen, Verifiers Cache Old Public Key

A JWT private key was copied from a build server. The signer rotated its key, yet multi-region verifiers kept caching the old JWKS.

**Response:**

1. Isolate build server, replace deployment credentials, and rebuild runners.
2. Generate a fresh signing key pair in HSM/KMS.
3. Update issuer and public JWKS over a clean trust channel.
4. Revoke legacy trust per incident severity, beyond merely dropping one entry.
5. Inspect verifier caches, offline services, token lifetimes, and active sessions.
6. Detect/assess forged tokens issued during the incident window.
7. Verify the compromised old `kid` is rejected across all required verifiers.
8. Retain public historical verification evidence per policy.

**Lesson:** Private key rotation is incomplete while verifiers still trust the old public key.

### 26.4. Case D — Attacker Controls CI/CD and Steals Replacement Keys After Rotation

Operations spotted a leaked cloud credential, revoked tokens, and rotated API secrets. Yet an attacker-controlled CI runner read the newly rotated secret from environment variables on the very next deploy.

**Response:**

1. Stop pushing new secrets into compromised runners.
2. Isolate the runner; revoke runner identities and deployment credentials.
3. Audit pipeline definitions, repo permissions, artifacts, and build provenance.
4. Rebuild CI/CD from clean images/definitions, hardening approvals and signing.
5. Recreate service identities/credentials from a clean control plane.
6. Re-rotate secrets exposed during subsequent deploys.
7. Verify zero lingering persistence, rogue self-hosted runners, or token caches.
8. Monitor credential issuance and secret reads post-recovery.

**Lesson:** Without eradicating persistence, post-compromise rotation simply hands the attacker fresh secrets.

## 27. Post-Compromise Rotation Verification Matrix

| Scenario | Expected Outcome |
|---|---|
| Plaintext DEK leaked | Fresh DEK and re-encryption assessment across all dependent ciphertexts |
| Only KEK alias switched | Never reported as DEK rotation |
| KEK leaked with wrapped DEKs | Assesses DEKs attacker could unwrap offline |
| Rewrapping a leaked DEK | Never treated as complete remediation |
| KMS principal compromised with non-exportable key | Access revoked and Decrypt/Sign outputs investigated |
| Private signing key copied | New key pair and old verifier trust addressed |
| `kid` changed while keeping same private bytes | Test flags fake rotation |
| Verifier caching old JWKS | Cutover test fails until resolved |
| Shared HMAC secret leaked | New version and old-key acceptance cutoff |
| Verifier accepts old secret indefinitely | Policy test fails |
| CA/trust anchor compromised | PKI recovery and trust-store rollout executed |
| Recovery share leaked | Quorum/custodian reconstitution review |
| Parent KDF secret leaked | Derived child keys inventoried and replaced per dependency |
| Credentials rotated while CI runner stays compromised | Clean runner/control plane check fails |
| Attacker holds CreateGrant/ChangeKeyPolicy | Self-escalation blocked |
| New key created on compromised host | Security review rejects provisioning |
| New key sent over plaintext channel | Negative test rejects |
| AES-GCM nonce reuse | Legacy Encrypt halted and re-encryption assessed |
| KEK rewrap keeps DEK identical | DEK nonce/usage state not reset |
| Migration times out post-write | Reconciles op/revision without ambiguous ciphertext state |
| Concurrent rotation workers | CAS/fencing prevents stale metadata overwrite |
| Old producer keeps encrypting | Old-key-use alert and deny policy trigger |
| Old signing key still trusted in one region | Trust propagation check detects gap |
| Offline consumer reconnects | Epoch/version guard prevents old-material revival |
| Backup archive holds old wrapped DEK | Dependency inventory/restore path documented |
| Attempting KEK destroy before DR restore | Destruction guard blocks |
| Live data re-encrypted while snapshots skipped | Coverage test catches leftover legacy data |
| New secret appears in logs | Secret scanning/redaction alerts |
| Duplicate incident webhook | Idempotent workflow avoids creating extra keys |
| KMS timeout during Generate/Disable | Readback/reconciliation determines provider state |
| Attacker tampered with audit sink | Independent audit source flags evidence gap |
| Negative test sees old principal still Decrypt/Sign | Rotation remains unverified |
| Positive test tries decrypting wrong tenant | Blocked by authorization/AAD/context |
| Re-encryption finishes after data was read | Residual exposure still reported |
| Only new key version exists with no consumer evidence | Cutover must not be marked complete |

### 27.1. Positive and Negative Tests Must Run Together

- **Positive:** valid workloads use new keys for authorized tenants/objects/purposes; migrated data decrypts/verifies; backups restore cleanly.
- **Negative:** legacy principals denied; old signing/HMAC keys untrusted per policy; stale workers blocked from Encrypt; forged keyRefs/tenants rejected.
- **Operational:** retries, failovers, multi-region behavior, cache invalidation, auditing, and reconciliation verified.
- **Security:** analyze what an attacker still holding raw keys can do to older ciphertexts to report residual risk accurately.

## 28. Common Post-Compromise Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rotating before removing attacker persistence | Attacker steals fresh keys | Eradicate/rebuild control plane before provisioning |
| Revoking IAM only, ignoring raw key copies | Attacker operates offline | Exposure assessment and material replacement |
| Rewrapping an exposed DEK | Old DEK still decrypts ciphertexts | New DEK and scoped re-encryption |
| Rotating KEK and claiming all DEKs changed | Payloads keep old DEKs | Track DEK material versions separately |
| Changing signing `kid` only | Old private key bytes remain valid | Generate fresh key pair |
| Deleting JWKS entry only | Verifiers still cache old public key | Trust propagation and cache checks |
| Keeping legacy HMAC forever for backward compatibility | Attacker keeps minting MACs | Bounded cutoff per incident severity |
| Disabling KMS while ignoring app DEK caches | Consumers retain plaintext keys | Cache invalidation / workload replacement |
| Re-encrypting live rows only | Old archives/backups stay decryptable | Dependency inventory and archive migration |
| Destroying KEK before restore tests | Irrecoverable data loss | Dependency clearance and DR verification |
| Assuming non-exportable eliminates data exposure | Decrypt API may have returned plaintext DEKs | Audit operations and outputs |
| Failing to rotate key-provisioning credentials | Attacker regains access | Rotate identities, CI/CD, and secret manager creds |
| Generating new keys in compromised environment | Attacker steals replacement immediately | Clean recovery environment |
| Ignoring parent/derived key links | Child keys remain re-derivable | Root/derivation dependency rotation |
| Tweaking nonces in legacy metadata | Breaks AEAD tags or gives false safety | Decrypt/Verify and properly re-encrypt |
| Resetting nonces after KEK rotation | Causes AES-GCM reuse under old DEK | Tie nonce state to DEK material |
| Missing CAS/idempotency | Partial writes or stale workers corrupt envelopes | Immutable revisions/reconciliation |
| Treating KMS 2xx as completion | Consumers/verifiers have not cut over | Readbacks and positive/negative tests |
| Not monitoring old-key usage | Old material lingers in active traffic | Metrics/alerts and deny policies |
| Failing to preserve evidence | Cannot determine true scope | Independent audits/retention |
| Claiming re-encryption restores secrecy of read data | Misstates incident impact | Report residual exposure honestly |
| Treating `keyRef` deletion as crypto-shredding | Raw keys/backups may persist | Provider destruction proof and recovery review |
| Blindly rotating everything regardless of scope | Outages, data loss, migration risk | Exposure-driven plan and owner sign-off |

## 29. Self-Check Questions

**Q1. How does post-compromise rotation differ from scheduled rotation?**

**A:** It is triggered by an incident or suspected compromise, requiring containment, exposure assessment, a clean recovery environment, and proof the attacker can no longer abuse legacy material.

**Q2. Why shouldn't you rotate directly on a machine the attacker might still control?**

**A:** The attacker can steal new keys at creation or provisioning time. Restore a clean root of trust and control plane first.

**Q3. Does revoking a KMS grant recall already-copied plaintext DEKs?**

**A:** No. Grants only control KMS operations; copied DEKs allow offline decryption of collected ciphertexts.

**Q4. When a DEK leaks, is rewrapping under a new KEK enough?**

**A:** No. Evaluate a fresh DEK and data re-encryption; rewrapping leaves plaintext DEK bytes unchanged.

**Q5. When a KEK leaks, why inspect older encrypted DEK blobs?**

**A:** The attacker may have collected both the KEK and wrapped DEKs, enabling offline unwrapping even after KMS revocation.

**Q6. Does non-exportable KMS eliminate data exposure risk?**

**A:** No. `Decrypt`/`GenerateDataKey` can return plaintext DEKs, and Sign APIs can be abused as oracles.

**Q7. Why is changing `kid` not a real signing-key rotation?**

**A:** `kid` is merely an identifier; if private key bytes stay identical, the attacker can keep signing with the old material.

**Q8. When a private signing key leaks, why update verifiers?**

**A:** Verifiers may still trust the old public key and accept forged signatures. Address trust revocation/rollout, caches, and token policies.

**Q9. Can a leaked HMAC secret be fixed solely by disabling one secret holder's user account?**

**A:** Not enough. They may hold a copy of the secret and mint MACs externally; issue a new secret and reject the old one.

**Q10. If a KDF root secret used to derive many child keys leaks, what is required?**

**A:** Inventory the derivation tree, replace the root material, derive/cut over fresh child keys with domain separation, and update dependent data/trust.

**Q11. Why clean CI/CD before injecting replacement secrets?**

**A:** A compromised runner or pipeline can exfiltrate newly issued credentials during the next deploy.

**Q12. Can an old DEK be kept for historical decryption after compromise?**

**A:** A narrowly scoped, audited migration path may be needed while banning new Encrypt; if the DEK leaked, assess prior reads and re-encrypt.

**Q13. Does KEK rotation reset a DEK's nonce state?**

**A:** No. Rewrapping only changes the outer wrapper; DEK bytes stay the same.

**Q14. Why must backups/DR be inside rotation scope?**

**A:** Archives hold old ciphertexts/encrypted DEKs; missing them either leaves data decryptable by attackers or breaks restore capability.

**Q15. Does re-encryption make attackers forget previously captured plaintext?**

**A:** No. It protects future states without recalling copied or inferred data.

**Q16. Why avoid judging completion purely by rotated key-version count?**

**A:** Consumers, verifiers, caches, offline regions, and control planes may still rely on old material; require effective cutover evidence.

**Q17. Does revoking a certificate at the CA make all clients distrust it instantly?**

**A:** Not automatically. Clients may cache or skip revocation checks; verify effective verifier trust.

**Q18. When might rewrapping DEKs suffice?**

**A:** During planned KEK migrations where DEKs were not compromised and the threat model permits keeping payload keys; never sufficient when plaintext DEKs leaked.

**Q19. Why do rotation workflows need idempotency and CAS?**

**A:** To prevent duplicate alerts, retries, and concurrent workers from spawning duplicate keys or overwriting envelope revisions out of order.

**Q20. What conditions allow closing post-compromise rotation?**

**A:** Attacker persistence eradicated, clean control plane verified, replacements cut over, old-key usage blocked, data/DR tested, and residual risk accepted by owners.

## 30. Post-Compromise Rotation Implementation Checklist

Before closing the workflow, verify:

- **Incident:** incident ID, severity, time window, principals, and involved key material recorded?
- **Containment:** sessions, tokens, IAM roles, KMS grants, and self-escalation paths blocked?
- **Eradication:** endpoints, CI/CD, secret provisioning, and control plane verified clean?
- **Root of trust:** IdP, IAM, KMS/HSM admins, CA/JWKS, audit sinks, and recovery roles trusted?
- **Exposure:** separated raw key exposure, API misuse, credential compromise, and evidence gaps?
- **Inventory:** key material/versions, derived keys, consumers, ciphertexts, backups, and trust dependencies mapped?
- **DEK:** if plaintext DEK leaked, evaluated fresh DEK, re-encryption, and archive copies?
- **KEK:** if KEK leaked, assessed collectible wrapped DEKs and potential unwrapped DEKs?
- **HMAC/PSK:** new secret provisioned, producers/verifiers cut over, old acceptance cutoff enforced?
- **Signing:** new private key, verifier trust/JWKS/certificates, caches, and historical signatures handled?
- **PKI:** CA/trust-anchor compromise has recovery path and independent distribution channel?
- **Recovery shares:** custodians/quorum/share copies handled and restore tests passing?
- **Derived keys:** parent/root compromise propagated across derivation dependency graph?
- **Nonce/AEAD:** key/nonce state, tags/AAD, and algorithm policy accurate; never reset nonces on KEK-only rewrap?
- **Migration:** rewrap vs re-encrypt separated; CAS, idempotency, and read-after-write verification active?
- **Consumers:** all producers, readers, regions, queues, offline jobs, and verifiers switched versions?
- **Caches:** plaintext keys, tokens, sessions, sidecars, and runtime caches invalidated/bounded?
- **Old material:** new Encrypt/Sign/MAC/Wrap under old keys blocked; historical usage bounded and audited?
- **Backup/DR:** archives, snapshots, replicas, and recovery principals tested via real Decrypt/Restore?
- **Audit:** action IDs, approvals, provider outcomes, key refs/versions, and evidence protected independently?
- **Monitoring:** old-key use, stale credentials, persistence, migration failures, and verifier caches monitored?
- **Residual risk:** potentially read data, evidence gaps, and exceptions documented?
- **Destruction:** never destroy material before dependency/retention/restore clearance and provider confirmation?
- **Closure:** owner, approver, positive/negative test outcomes, monitoring plan, and post-incident review complete?

**Remember:** **Post-compromise rotation** is more than minting a new key version. You must **remove attacker reentry paths, restore a clean root of trust, identify exact exposed material and data, replace the right DEKs/KEKs/signing keys/HMACs/credentials, cut over every consumer, and lock down old-key acceptance**. **Rewrap cannot save a leaked DEK; changing `kid` cannot rescue a copied private key; revoking IAM does not erase raw keys; and rotating inside a still-compromised CI/CD pipeline only feeds attackers fresh secrets.** Combine **KMS/HSM, envelope encryption, IAM, SoD, key inventories, audits, backup/DR, idempotent migrations, and negative tests** to rebuild a verifiably trustworthy domain.
