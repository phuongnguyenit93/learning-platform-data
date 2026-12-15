# Secret Backup

## 1. Why Does an HMAC Shared Secret Need a Dedicated Backup Plan?

In HTTP request authentication using **HMAC with a shared secret**, the client signs a **canonical request** consisting of the HTTP method, URI, signed headers, and body or body digest. The server-side verifier retrieves the secret matching the client/key ID to recompute the HMAC, then checks the timestamp, nonce, and credential status. When the server loses a secret while the client is still using it, legitimate requests can no longer be verified. Conversely, if a backup accidentally contains plaintext secrets, anyone obtaining it can forge HMAC signatures for new requests.

```text
Client merchant-42                        HMAC API verifier
  HMAC-SHA256(secret-A, canonical)  --->   lookup (clientId, keyId)
                                            check credential state
                                            compute HMAC with secret-A
                                            check timestamp + nonce

Incident: credential database corrupted, key material inaccessible

Controlled remediation:
  A. Restore exact secret/version from encrypted backup then apply current policy
  B. Or issue a new secret/key ID and safely reprovision the client
```

The **Secret backup** lesson belongs to the *Secret management* chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module focuses on HTTP authentication using HMAC with canonical method/URI/headers/body, anti-replay via timestamp/nonce, key rotation, gateway/proxy testing, and distinguishing **authentication** from **authorization**. Backup is therefore not merely copying data; it is the ability to **safely recover credentials, revocation state, decryption permissions, and the consistency of dependent systems**.

Lesson goals:

- Classify assets requiring backup: secret material, client/key metadata, key rotation/revocation state, KMS references, audit logs, and related business state.
- Distinguish **replication, encrypted backup, snapshots, secret export, disaster recovery, and key rotation**.
- Design **envelope encryption** using a random AES-256-GCM DEK and KMS/HSM-managed key-encryption key (KEK).
- Bind `environment/clientId/keyId/secretVersion/backupId/KMS reference` to encrypted secrets using additional authenticated data (**AAD**).
- Explain why GCM prevents ciphertext tampering yet **does not stop restoring a valid old backup** to resurrect a revoked credential.
- Build restore runbooks, retention, and RPO/RTO; apply least privilege, dual control, immutable backups, cross-region readiness, and restore drills.
- Write Java 17 code illustrating encrypted envelope backup, restoring into **quarantine**, and testing metadata/ciphertext tampering.
- Test failover, lost nonce stores, idempotency stores, key rotation, clocks, and authorization after recovery.

**Critical principle:** decrypting a backup **does not** mean the credential is allowed to return to `ACTIVE`. Current revocation status, owner, allowed algorithm/protocol versions, and active security policies must be applied before the verifier accepts the secret.

## 2. What Needs to Be Backed Up?

### 2.1. Asset Inventory

| Component | Purpose | Protection |
| --- | --- | --- |
| **Raw HMAC shared secret** | Compute/verify HMAC-SHA256 requests | Back up using envelope encryption; never store plaintext |
| **Client ID, key ID, version** | Select exact secret per client and rotation epoch | Bind metadata tightly to secret version |
| **Owner, algorithm, validity** | Prevent cross-tenant auth, wrong algorithms, expired keys | Maintain authoritative policy for reconciliation |
| **Revocation/rotation history** | Prevent reactivating compromised or retired keys | Append-only/tamper-evident, anti-rollback |
| **KMS key reference, encryption context** | Unwrap encrypted DEK when authorized | Retain immutable key identity and grants |
| **Backup catalog and provenance** | Identify backup ID, source revision, and timestamp | Versioned/immutable, audited, completeness-checked |
| **Nonce/replay store** | Block replayed old HMAC requests | Dedicated restore or replay-window closure plan |
| **Idempotency/transaction state** | Prevent duplicate payments/orders | Durable journal, unique constraints, reconciliation |
| **Client provisioning state** | Client still knows matching secret/key ID | Synchronized via trusted provisioning channel |

Never put raw secrets into source code, Git, email, tickets, chat, committed `.env` config files, terminal screenshots, CI logs, or uncontrolled plaintext data dumps. Config files may hold **secret references** instead of secret values; applications use IAM/service identity to call the secret manager.

If you use a secret manager with vendor-supported backup/replication, prefer its official mechanisms. Some KMS/HSMs **forbid exporting raw KEKs** by design; never assume you can copy root keys out to object storage.

### 2.2. Replication and Backup Are Not the Same

```text
Primary secret store ---> synchronous/async replica
                          (accidental deletion or bad data can replicate)

Primary secret store ---> point-in-time encrypted, versioned backup
                          (independent failure domain and delete permissions)
```

Replication reduces downtime yet does not protect against credential compromise, ransomware, accidental deletion, or bad key rotations already replicated. Backups let you return to an older snapshot, **while introducing a security rollback risk** if current revocation status is not verified.

A serious backup program requires **storage, KMS key lifecycle, an immutable catalog, access approvals, and restore tests**. A job receiving `200 OK` from object storage is not proof you can restore.

### 2.3. Are Nonce/Idempotency Records the Same Kind of Backup?

**No.** HMAC secrets and credential metadata are typically long-lived; replay nonces have short TTLs yet require **very strong consistency** within their validity windows. If recovering key material loses already-claimed nonces, an old HMAC request can be replayed with a valid signature.

Idempotency/transaction records have a longer horizon; losing them lets clients legitimately retry with a fresh nonce and fresh HMAC, creating **duplicate side effects**. Therefore, after disaster recovery, check replay protection and business journals as well — not just secrets.

## 3. Backup Threat Model

### 3.1. What Might an Attacker Control?

Consider distinct cases separately:

1. Attacker reads a backup object **without** a KMS decrypt grant.
2. Attacker has a KMS decrypt grant **without** permission to read backup objects.
3. Attacker holds both permissions via an over-privileged IAM role.
4. Attacker modifies/deletes/copies ciphertext or metadata.
5. Attacker selects an **old backup with a valid AES-GCM tag** and requests restoration.
6. Attacker compromises break-glass access or the CI backup writer account.
7. Operator restores a key to the wrong environment/tenant or wrong secret version.
8. A region/cluster loses its KMS key, credential store, nonce state, or idempotency journal.

| Threat | Consequence | Primary control |
| --- | --- | --- |
| Plaintext backup stolen | Attacker can forge HTTP requests | Encryption + prohibit plaintext exports |
| Bucket read and decrypt on same role | Mass credential disclosure | Separation of duties, least privilege, approvals |
| Ciphertext/metadata tampered | Wrong secret/owner/version restored | AES-GCM tag and AAD binding |
| Valid old backup restored | Revoked key resurrected | Current revocation authority, anti-rollback |
| KMS KEK deleted prematurely | Wrapped DEKs permanently unrecoverable | KEK retention/re-wrap and restore drills |
| Inconsistent snapshot | Secret v7 labeled as v8 | Consistent reads/source revisions |
| Nonce state lost | Replays inside timestamp window | Durable replay recovery / fail-closed |
| Business journal lost | Double payments/payouts | Transactional outbox, reconciliation, unique constraints |
| Audit modified or deleted | Cannot prove who restored | Append-only logs, independent access control |

**Backups do not cure key compromise.** If a secret leaked, restoring that secret only restores verification capability while the attacker still knows the secret. Revoke/rotate, reprovision the client over a secure channel, investigate misuse, and review granted permissions.

### 3.2. Backup Security Spans Multiple Planes

Controlling object-storage ACLs alone is not enough. Govern:

- **Storage plane:** who can read/write/delete/version/purge backups and catalogs.
- **Identity plane:** who can mint service-account credentials or modify IAM grants.
- **Cryptographic plane:** who can call KMS Encrypt/Decrypt/Unwrap with what encryption context.
- **Application plane:** who can import/activate HMAC credentials.
- **Audit plane:** who can view or delete logs or disable alerts.

A single party holding all those permissions can bypass nearly every backup control. Separate roles, use short-lived credentials, approvals, and independent logging.

## 4. Envelope Encryption Instead of Plaintext Copies

### 4.1. Distinct Keys

```mermaid
flowchart TD
    A["HMAC shared secret from trusted store"] --> B["Fresh random 256-bit DEK + 96-bit IV"]
    C["Validated immutable metadata"] --> D["Canonical AAD bytes"]
    B --> E["AES-256-GCM encrypt HMAC secret with AAD"]
    D --> E
    B --> F["KMS wrap/encrypt DEK with encryption context"]
    D --> F
    E --> G["IV + ciphertext + 128-bit tag"]
    F --> H["Wrapped DEK + immutable KMS ref"]
    G --> I["Encrypted backup envelope"]
    H --> I
    C --> I
    I --> J["Immutable/offsite backup store + audit catalog"]
    J --> K["Authorized restore"]
    K --> L["KMS unwrap DEK + AES-GCM verify AAD/tag"]
    L --> M["Quarantined secret; NEVER auto ACTIVE"]
    M --> N{"Current owner, policy, revocation + approvals?"}
    N -- "Reject" --> X["Do not activate"]
    N -- "Approved" --> O["Controlled import/reprovision"]
```

Concepts:

- **HMAC shared secret:** sensitive key material to back up; client and server share it to sign/verify HTTP requests.
- **DEK (Data Encryption Key):** fresh random AES-256 key encrypting one backup payload; **not** the HMAC secret.
- **KEK (Key Encryption Key):** longer-lived key held by KMS/HSM used to wrap DEKs, never exported to production apps.
- **AES-GCM IV:** encryption nonce for the backup operation (e.g., 12 bytes). **Not HTTP `X-Nonce`**.
- **AAD:** metadata bound to the ciphertext, unencrypted yet authenticated.
- **Ciphertext + tag:** data stored in object storage; AES-GCM verification fails if altered without the key.

With AES-GCM, **never reuse `(DEK, IV)`** across two encryptions. The lab generates a **fresh 32-byte DEK and fresh 12-byte IV per backup** using `SecureRandom`. If reusing a DEK across multiple objects, strictly manage IV uniqueness and key-usage limits.

### 4.2. How Authenticated Encryption Protects Metadata

Suppose a manifest states `environment=prod`, `clientId=merchant-42`, `keyId=key-2026-b`. If an attacker alters it to `clientId=merchant-73` without recomputing a valid GCM tag using the secret key, decryption must fail due to AAD mismatch.

**AAD is not confidential:** client/key IDs or credential states in metadata still require access controls. AES-GCM provides *integrity/authenticity of the encrypted payload under the DEK* and AAD, **not** policy authorization to restore the backup.

KMS wrapping of the DEK also needs authentication/context binding. An interface with `wrap(dek, aad)` and `unwrap(blob, aad)` expresses the contract; production KMS adapters must enforce policy against the provider's **key reference and encryption context**.

### 4.3. AES-GCM Does Not Prevent Rollback

```text
Monday:   secret key-a status=ACTIVE -> backup B1 valid
Tuesday:  key-a REVOKED due to compromise
Wednesday: backup B2 records status REVOKED

Attacker chooses to restore B1:
  AES-GCM decrypts cleanly, because B1 was genuinely valid when created
  HOWEVER key-a must NEVER become ACTIVE again.
```

GCM detects **tampering** within a single envelope, but cannot tell which envelope is **most recent**. To prevent restore rollbacks:

- Restore into **quarantine**, never automatically setting `ACTIVE`.
- Cross-check the **authoritative revocation registry** and generation/version **that cannot roll back with the snapshot**.
- Revocation must override an old `captureState=ACTIVE`.
- Inspect immutable/source catalogs, signed manifests, or append-only audit logs to spot replaced/deleted/missing backups.
- If the secret leaked, issue a new key instead of reopening the old key.

Never treat `captureState` from an encrypted backup as current truth; it is merely a snapshot from capture time.

### 4.4. Immutable KMS Key References and Key Lifecycle

A wrapped DEK must identify **which KEK** created it. If a record stores only an alias that can be repointed to another key, future restores may fail to identify the original key. Store the provider's immutable key identity/version alongside any convenient configuration alias.

**Specific note on this lesson's V1 format:** `kmsKeyRef` is included in **AES-GCM AAD**. If you rotate to a new KEK and update `kmsKeyRef` in the manifest, the old AES-GCM tag becomes invalid. Therefore, you **cannot merely rewrap the DEK and edit the key reference field** while keeping the old ciphertext. V1 requires creating a **new envelope re-encrypted/re-authenticated under the new AAD** in an approved workflow, or keeping the old KEK usable until the backup expires retention. A V2 design wanting **DEK-only rewrapping** must separate stable data AAD from mutable wrapper metadata and protect the wrapper separately via an authenticated/signed manifest; require security review and golden tests before adopting.

If KMS/HSM forbids exporting key material, **do not treat that as an obstacle to bypass**. Use provider-supported replication, HSM backups, key lifecycle, and disaster recovery mechanisms.

## 5. Manifest HMAC-SECRET-BACKUP-V1 and Golden AAD

This lesson defines an **illustrative format** `HMAC-SECRET-BACKUP-V1` for the Java lab, not a mandatory KMS or HTTP standard.

### 5.1. Fields of an Encrypted Envelope

```yaml
formatVersion: 1
backupId: bkp-2026-001
environment: prod
clientId: merchant-42
keyId: key-2026-b
secretVersion: 7
algorithm: HmacSHA256
captureState: ACTIVE
capturedAtEpochSeconds: 1790000000
kmsKeyRef: kms-backup-prod-01

# Schema placeholders, NOT real ciphertext:
dataIvB64url: "<12-byte AES-GCM IV>"
wrappedDekB64url: "<wrapped 32-byte DEK>"
dataCiphertextB64url: "<GCM ciphertext including tag>"
```

**`captureState=ACTIVE` is not authorization to activate on restore.** `secretVersion=7` is the key material version, not an HTTP authentication Version field, a KMS key ID, or the backup format revision.

| Metadata | Lab validation | Role |
| --- | --- | --- |
| `formatVersion` | Exact `1` | Selects exact envelope codec |
| `backupId` | ASCII `[A-Za-z0-9._-]{1,64}` | Selects backup object |
| `environment` | ASCII `[A-Za-z0-9._-]{1,32}` | Blocks cross-environment restore |
| `clientId/keyId` | ASCII `[A-Za-z0-9._-]{1,64}` | Binds exact owner and credential |
| `secretVersion` | Positive integer | Selects exact credential generation |
| `algorithm` | Exact `HmacSHA256` | Prevents algorithm confusion |
| `captureState` | `ACTIVE` or `REVOKED` | Snapshot state for cross-checking |
| `capturedAtEpochSeconds` | Positive Unix epoch seconds | Source timestamp/audit |
| `kmsKeyRef` | ASCII `[A-Za-z0-9._-]{1,64}` | Lab key identity |
| `dataIv` | 12 raw bytes | AES-GCM IV |
| `wrappedDek` | Blob authentically wrapped by KMS | Unlocks DEK only when permitted |
| `dataCiphertext` | Ciphertext with 16-byte tag | Confidentiality and integrity |

Real KMS key identifiers may be ARNs/URIs containing `:` or `/`; production schemas must allow valid provider formats while **forbidding control characters/newlines**, ensuring canonical AAD stays unambiguous. The narrow lab regex does not apply to all KMS providers.

### 5.2. 10-Line Canonical AAD

Metadata in the fixture forms a UTF-8 string joined by LF `0x0A`, **with no trailing LF**:

```text
HMAC-SECRET-BACKUP-V1
backup-id:bkp-2026-001
environment:prod
client-id:merchant-42
key-id:key-2026-b
secret-version:7
algorithm:HmacSHA256
capture-state:ACTIVE
captured-at:1790000000
kms-key-ref:kms-backup-prod-01
```

Golden vector **independently computed** from SHA-256 over the AAD bytes:

```text
AAD line count: 10
AAD UTF-8 bytes: 214
AAD trailing LF: none

SHA-256(AAD), lowercase hex:
ef974ed0db1c065934fb0e271fb14968cb2498fe6610c186b66911add294df4d
```

This is a golden vector for **metadata canonicalization**, not the encrypted HMAC secret. AES-GCM ciphertext **must differ** across backup runs because fresh DEKs/IVs are randomly generated; never write tests expecting deterministic ciphertext.

### 5.3. Consistent Snapshot Between Secret and Metadata

A subtle bug:

```text
Thread 1 reads HMAC secret of key version 7
Thread 2 rotates key, active version becomes 8
Thread 1 reads metadata version 8, backs it up with secret v7
```

GCM still authenticates **the wrong metadata it was given**, since it has no knowledge of business consistency. The backup job must read descriptor and secret from **the same source revision/consistent snapshot**, or verify revision unchanged before publishing:

```text
read immutable descriptor version 7 + secret material version 7
verify owner/key/version mapping and revision
encrypt/write envelope
publish catalog pointer + audit with source revision
```

Obtain consistency guarantees from storage (transactions/snapshots/version tokens), rather than making two sequential API calls and hoping nothing changed.

## 6. Backup Lifecycle: From Snapshot Creation to Restorability Drills

### 6.1. Auditable Backup Workflow

```mermaid
flowchart TD
    A["Trusted scheduler / approved backup job"] --> B["Read consistent credential revision"]
    B --> C{"Owner, environment, status, policy valid?"}
    C -- "No" --> X["Do not export; audit reason"]
    C -- "Yes" --> D["Validate metadata and generate backup ID"]
    D --> E["Random fresh DEK and IV"]
    E --> F["AES-GCM encrypt secret with canonical AAD"]
    F --> G["KMS wrap DEK with encryption context"]
    G --> H["Publish encrypted envelope to immutable storage"]
    H --> I["Publish signed/append-only catalog + audit"]
    I --> J["Verify metadata integrity, availability, and retention"]
    J --> K["Periodic authorized restore drill into quarantine"]
```

A pipeline can operate as follows:

1. **Define explicit scope:** environment, client/key IDs, generations, and secret types. Backup jobs read only permitted versions; never use a secret-manager-wide admin account.
2. **Read consistent version:** same revision for descriptor, owner, status-at-capture, and raw HMAC secret; during rotation use revision tokens to detect concurrent edits.
3. **Validate and bound:** metadata schema, raw secret size, encryption algorithm policy, backup request ID, and storage destination. Never construct filenames from untrusted input.
4. **Encrypt in protected memory:** generate fresh 256-bit DEK, fresh 96-bit GCM IV, canonical AAD; KMS-wrap DEK under immutable KEK identity and context. Never write raw DEK/secret to temp disk.
5. **Upload encrypted envelope:** object storage with versioning, additional encryption at rest, immutable retention/WORM where appropriate, backup region/account in an isolated failure domain.
6. **Publish catalog** recording source revision, backup ID, timestamp, encrypted blob size, ciphertext checksum, and KMS key ref; protect catalog against tampering, deletion, or rollback.
7. **Report/audit:** log actor, approvals, source version, object URI, checksum, result, duration; never log plaintext secrets.
8. **Verify genuine recoverability:** object readable, KMS key identity exists, decrypt/restore drill in an approved environment succeeds, restore policy blocks revoked keys.
9. **Manage retention:** expired backups deleted per policy, after checking legal holds, forensic evidence, KEK dependencies, and client provisioning history.

**Never equate “backup upload succeeded” with “backup is restorable.”** An intact object whose KMS key was deleted, encryption context was omitted, or catalog revision is wrong can be unusable.

### 6.2. RPO and RTO Are Two Different Targets

- **RPO (Recovery Point Objective):** maximum acceptable amount of recent state lost in time if restoring to a backup.
- **RTO (Recovery Time Objective):** target elapsed time to restore service according to defined criteria.

Learning example: backing up credential metadata every 15 minutes targeting **15-minute RPO** and **60-minute RTO**. These are illustrative numbers, not fixed SLAs for every HMAC system.

| Asset | RPO risk | RTO risk |
| --- | --- | --- |
| Shared secret + key versions | New key issued to client not yet backed up | Valid client cannot sign with secret lost by server |
| Revocation registry | Latest revocation lost, old ACTIVE visible | Traffic must stay closed until revocations reconcile |
| KMS KEK + grants | Wrapped DEKs exist without decrypt capability | Restore KMS/permissions before opening envelopes |
| Nonce/replay records | Claimed nonce history lost | Must recover or drain replay window |
| Idempotency/payment journal | Committed side-effect records lost | Must reconcile/rebuild before reprocessing transactions |
| Gateway configuration | Uses stale canonicalizer or secret cache | Policy diverges across replicas |

A metric like “secret recovery RTO = 5 minutes” **does not mean** the payment endpoint is safe. Business RTO must include KMS, trusted clocks, replay state, authorization policy, idempotency journals, and canary verification.

### 6.3. Retention and KEK Lifecycle

Long-lived backups can retain secrets long after they were deleted from everywhere else. Keeping them too long widens exposure; deleting too early breaks recovery while clients still use those credential versions.

Retention policy should govern:

- Which backup versions remain needed while clients still use or migrate away from a secret.
- Whether backups of `REVOKED` keys are retained as forensic evidence, for how long, and under whose access.
- Whether expired backups have legal holds; how to purge and verify deletion.
- Which KEK protects each wrapped DEK; in format V1 with **KMS ref inside data AAD**, changing KEK/ref requires re-encrypting/re-authenticating a new envelope rather than editing metadata; test restores before retiring KEKs.
- Whether DR regions, staging, and developer workstations follow matching cleanup procedures.
- Who may alter retention or perform crypto-erasure; require multi-party approval for destructive deletions.

**Never delete a KEK merely because an alias moved to a new key.** If older encrypted DEKs remain wrapped under that KEK and retention requires restorability, those backups become undecryptable once the KEK is destroyed.

## 7. Access Control and Auditing

### 7.1. Separation of Duties

| Role | Typical least privilege | Permissions to restrict |
| --- | --- | --- |
| Backup writer | Read selected secret version, KMS wrap, append encrypted objects | Bulk decrypt/activate/delete backups |
| Backup auditor | Read sanitized catalogs/metrics/logs | Raw secrets, KMS decrypt |
| Restore operator | Read **one approved backup**, KMS unwrap into quarantine | Auto-ACTIVE, modifying revocation authority |
| Security approver | Verify restore/break-glass justification, approve action | Dumping all secrets to terminal |
| KMS admin | Manage grants/key lifecycle | Unrestricted backup read + decrypt outside workflow |
| Runtime verifier | Use active credentials in trusted secret store | Querying arbitrary backups or bulk key export |
| Incident responder | Revoke, rotate, investigate misuse | Re-enabling revoked secrets for recovery convenience |

Consider **dual control** for production restores, time-bound temporary decrypt grants, independent logging, MFA/approvals, and policies blocking export outside designated environments.

### 7.2. Backup Encryption Does Not Replace Storage Access Controls

There are at least four boundaries:

1. **Object storage:** who can read/write/delete/overwrite/version/purge backups and catalogs.
2. **KMS/crypto:** who can unwrap DEKs, under which exact key ID and encryption context.
3. **Credential lifecycle:** who can import secrets, toggle ACTIVE/REVOKED, and edit allowed auth versions.
4. **Audit/security:** who can view or delete logs, silence alerts, or change retention/approval rules.

If a single IAM principal can read all backups, decrypt any KEK, edit credential status, and delete logs, compromising it bypasses all controls. Separate duties and test **permission combinations**, not only individual ACLs.

### 7.3. Data That Must Never Enter Logs

```text
raw HMAC shared secret
raw AES DEK or raw KMS KEK
plaintext backup payload
toString() of decrypted secret objects
full Authorization header or full HMAC signature
KMS plaintext decrypt response
process memory dumps after restore
```

You may log backup ID, source revision, environment, immutable KMS ref, event code, authenticated actor, approval ID, and **ciphertext** checksums under appropriate access/retention controls. Tenant/client ID metadata can also be sensitive; do not expose them freely in logs.

Metrics like `backup_last_success_age`, `backup_restore_drill_pass`, `kms_decrypt_denied_total`, `backup_integrity_failures`, `restore_blocked_revoked_total`, and `revocation_propagation_lag` are safer than logging raw secrets. Avoid unbounded `backupId`/`clientId` labels causing high cardinality.

## 8. Restore Runbook: Multi-Layer Checks Before Resuming Traffic

### 8.1. Twelve Production Recovery Steps

1. **Determine incident cause:** storage loss, region outage, accidental deletion, key compromise, or ransomware. If the secret leaked, restoring the old key does not solve compromise; prioritize revoke/rotate.
2. **Put sensitive traffic into fail-closed mode** if credential state, nonce/idempotency stores, or clocks are untrusted. Never disable HMAC just to “restore service fast.”
3. **Select the exact backup ID and source revision** from the authoritative catalog; verify provenance, owner, integrity evidence, and approvals. Never just pick the newest filename.
4. **Verify KMS decrypt path**, key identity/encryption context, and target recovery region. If KEK cannot unwrap, never blame HMAC or try hardcoded fallbacks.
5. **Read the authoritative revocation/rotation registry independently of the snapshot**. Never treat `captureState=ACTIVE` as proof the key is currently permitted.
6. **Cross-check environment/tenant/key ID/version/algorithm/allowedVersions** against trusted policy and destination.
7. **KMS unwrap DEK and AES-GCM decrypt** with exact AAD; if tag fails, stop, raise an integrity incident, never drop AAD or attempt “best-effort” decryption.
8. **Receive data into quarantine only**, never exposing it directly to runtime verifiers. Minimize plaintext memory lifetime; never write temp files or logs.
9. **Approve import/reprovision** per current policy. Revoked/compromised secrets must be blocked; restoring client access may require issuing a new key via provisioning.
10. **Restore/reconcile replay and business state:** atomic nonce store, idempotency/transaction ledger, authoritative clock, gateway canonicalization, and key revocation cache.
11. **Run positive/negative canary tests:** valid HMAC from test client, revoked key rejected, duplicate header rejected, replay rejected, unauthorized resource denied, and idempotency preventing duplicate side effects.
12. **Gradually open traffic and audit outcomes:** monitor key mismatches, unknown nonce states, decrypt failures, unauthorized requests, and potential duplicate side effects.

### 8.2. Why Must Restores Go Into Quarantine?

A backup can be cryptographically valid yet:

- `captureState=ACTIVE` was saved **before the key was revoked**.
- Destination owner or environment differs from the original.
- Secret version is older than the active generation.
- Key was compromised despite valid ciphertext/AES-GCM tag.
- Allowed algorithm/authentication version was disabled by newer security policies.
- Backup catalog was rolled back despite intact ciphertext.

Therefore, the Java example returns **`QuarantinedSecret`** holding plaintext bytes strictly for testing, **without invoking credential activation**. Real code should use protected secret handles, secret manager import workflows, and dedicated approval gates. Never build a `restoreAndActivate` shortcut bypassing safety checks.

### 8.3. What If the KMS Key Is Gone?

When a KEK is permanently destroyed with no provider-recoverable key material, wrapped DEKs **cannot be decrypted**, even if encrypted objects are intact.

Proper strategies are retaining KEKs through retention, using KMS/HSM-supported key replication/backup, or generating **new envelope backups under a new KEK/AAD** verified by integrity checks and restore drills before retiring the old KEK. **Never merely rewrap DEKs and edit `kmsKeyRef` in format V1**, because that field is authenticated by the AES-GCM tag via AAD. If backups cannot be opened, **reprovision/rotate HMAC credentials** with clients over trusted channels.

Never demand exporting raw master keys when forbidden or unsupported by the provider.

### 8.4. Restoring Secrets While Losing Nonce State: Replay Risk

Suppose the HTTP HMAC freshness policy is:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 30
```

If the nonce store loses previously claimed nonces, pre-incident requests still carry valid HMACs; attackers can replay them inside the window and appear fresh.

Options:

- Recover a **durable, consistent replay state** before opening traffic.
- Or fail closed and **wait until all pre-incident signed requests have expired** under a trusted server clock, plus a safety margin.
- Or rotate/revoke/invalidate old key generations if uncontrolled or compromise is possible.

With `lastPossibleAcceptedAt=t0` and pre-incident verifiers using the same policy, a request accepted at `t0` may carry a timestamp **up to `t0+30`**. It only exits the window after **`t0+30+300 = t0+330`**. Thus a safe drain must wait **past `t0+330` seconds plus margin**, not 300 seconds, and only if `t0` is reliable and no old verifier path remains active.

If `t0` is unknown, clocks are untrusted, or old verifiers may still accept traffic concurrently, **do not guess a fixed wait**. Stay fail-closed, restore replay history, or invalidate the affected credential generations.

**Waiting out the timestamp window does not restore idempotency/payment journals.** A client can sign a new request (new nonce) for the same operation; if idempotency state is lost, the service can still double-charge or double-payout. Reconcile business effects and unique references separately.

## 9. Designing Tests That Distinguish “Backup Works” from “Restore Is Safe”

| Test tier | Required evidence | Example |
| --- | --- | --- |
| **Schema and AAD** | Golden bytes, validation, context consistency | 10 lines / 214 bytes / fixed SHA-256 |
| **Cryptography** | Fresh DEK/IV, AES-GCM tag, and KMS-wrapped DEK | Wrong AAD/ciphertext/IV fails |
| **Access control** | KMS/storage grants match exact actor and environment | Writer cannot decrypt; auditor gets no raw secret |
| **Restore policy** | Quarantine, anti-rollback / block revoked activation | ACTIVE backup B1 blocked by current registry REVOKED |
| **Distributed DR** | RPO/RTO, key rotation, replay/idempotency, gateway | Multi-replica/region restore drill |

Assert not only that “AES decrypts 32 bytes” but also **active credential counts, nonce claim behavior, and business side effects** post-restore. The lab below uses Java 17 with public test keys/secrets, no production secrets, and does not replace a real KMS/HSM.

## 10. Java 17: Encrypted Backup Envelope with AES-256-GCM

### 10.1. Class Design

Class `SecretBackupEnvelopeV1` demonstrates:

1. Validating metadata and building **10-line canonical AAD** matching the golden fixture.
2. Generating a **fresh random 256-bit DEK** and **fresh 96-bit IV** per backup.
3. AES-256-GCM encrypting exact **32-byte HMAC shared secrets** from the fixture.
4. Calling `KmsWrapper.wrap(dek,aad)` to encrypt the DEK using a KMS/HSM-controlled key.
5. Storing `Envelope` containing metadata, IV, wrapped DEK, and encrypted data+tag without storing raw secret/DEK.
6. Restoring with metadata **verified from an independent trusted source**, KMS unwrap, and AES-GCM tag/AAD verification.
7. Returning `QuarantinedSecret` with **no auto-activate API**; application policies/approvals handle activation separately.

**Use test-only secrets** in code. Production backups also require object serialization, IAM, real KMS providers, encrypted transport, source revision consistency, and durable/audited storage.

### 10.2. Class `SecretBackupEnvelopeV1`

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class SecretBackupEnvelopeV1 {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SECRET_BYTES = 32; // Lab HMAC key policy
    private static final int DEK_BYTES = 32;    // AES-256 DEK
    private static final int IV_BYTES = 12;     // GCM 96-bit IV
    private static final int TAG_BITS = 128;    // GCM 128-bit tag
    private static final String FORMAT = "HMAC-SECRET-BACKUP-V1";

    public record Metadata(
        int formatVersion,
        String backupId,
        String environment,
        String clientId,
        String keyId,
        int secretVersion,
        String algorithm,
        String captureState,
        long capturedAtEpochSeconds,
        String kmsKeyRef
    ) {}

    public record Envelope(
        Metadata metadata,
        byte[] dataIv,
        byte[] wrappedDek,
        byte[] ciphertextWithTag
    ) {
        public Envelope {
            Objects.requireNonNull(metadata, "metadata");
            dataIv = Objects.requireNonNull(dataIv, "IV").clone();
            wrappedDek = Objects.requireNonNull(
                wrappedDek, "wrapped DEK").clone();
            ciphertextWithTag = Objects.requireNonNull(
                ciphertextWithTag, "ciphertext").clone();
        }
        @Override public byte[] dataIv() {
            return dataIv.clone();
        }
        @Override public byte[] wrappedDek() {
            return wrappedDek.clone();
        }
        @Override public byte[] ciphertextWithTag() {
            return ciphertextWithTag.clone();
        }
    }

    // Quarantined secrets must NEVER sign/verify HTTP traffic.
    // Demo exposes copy helper for TEST only, not a production import API.
    public static final class QuarantinedSecret
            implements AutoCloseable {
        private final Metadata metadata;
        private byte[] secret;

        private QuarantinedSecret(Metadata metadata, byte[] secret) {
            this.metadata = Objects.requireNonNull(metadata);
            this.secret = secret.clone();
        }

        public Metadata metadata() {
            return metadata;
        }

        public synchronized byte[] copyBytesForTest() {
            if (secret == null) {
                throw new IllegalStateException(
                    "Quarantined secret already closed");
            }
            return secret.clone();
        }

        @Override
        public synchronized void close() {
            if (secret != null) {
                Arrays.fill(secret, (byte) 0);
                secret = null;
            }
        }

        @Override
        public String toString() {
            return "QuarantinedSecret[redacted]";
        }
    }

    // Production adapter must use an official KMS/HSM provider.
    // KEK must NEVER be exported into code or backup artifacts.
    public interface KmsWrapper {
        String immutableKeyRef();

        byte[] wrap(byte[] rawDek, byte[] encryptionContext)
            throws GeneralSecurityException;

        byte[] unwrap(byte[] wrappedDek, byte[] encryptionContext)
            throws GeneralSecurityException;
    }

    private SecretBackupEnvelopeV1() {}

    private static void requireToken(
            String field, String value, int maxLength) {
        if (value == null || !value.matches(
                "[A-Za-z0-9._-]{1," + maxLength + "}")) {
            throw new IllegalArgumentException(
                "Invalid " + field);
        }
    }

    // Single representation, forbidding newline/control injection.
    public static byte[] canonicalAad(Metadata m) {
        Objects.requireNonNull(m, "metadata");
        if (m.formatVersion() != 1
                || m.secretVersion() <= 0
                || m.capturedAtEpochSeconds() <= 0) {
            throw new IllegalArgumentException(
                "Unsupported backup metadata version/time");
        }
        requireToken("backupId", m.backupId(), 64);
        requireToken("environment", m.environment(), 32);
        requireToken("clientId", m.clientId(), 64);
        requireToken("keyId", m.keyId(), 64);
        requireToken("kmsKeyRef", m.kmsKeyRef(), 64);

        if (!"HmacSHA256".equals(m.algorithm())
                || !("ACTIVE".equals(m.captureState())
                    || "REVOKED".equals(m.captureState()))) {
            throw new IllegalArgumentException(
                "Unsupported credential algorithm/state");
        }

        String canonical = String.join("\n",
            FORMAT,
            "backup-id:" + m.backupId(),
            "environment:" + m.environment(),
            "client-id:" + m.clientId(),
            "key-id:" + m.keyId(),
            "secret-version:" + m.secretVersion(),
            "algorithm:" + m.algorithm(),
            "capture-state:" + m.captureState(),
            "captured-at:" + m.capturedAtEpochSeconds(),
            "kms-key-ref:" + m.kmsKeyRef()
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static Cipher newGcmCipher(
            int mode, byte[] rawAesKey, byte[] iv,
            byte[] aad) throws GeneralSecurityException {
        if (rawAesKey == null || rawAesKey.length != DEK_BYTES
                || iv == null || iv.length != IV_BYTES) {
            throw new IllegalArgumentException(
                "AES-GCM key/IV size mismatch");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, new SecretKeySpec(rawAesKey, "AES"),
            new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);
        return cipher;
    }

    public static Envelope backup(
            byte[] rawHmacSecret,
            Metadata metadata,
            KmsWrapper kms) throws GeneralSecurityException {
        if (rawHmacSecret == null
                || rawHmacSecret.length != SECRET_BYTES) {
            throw new IllegalArgumentException(
                "Lab requires exact 256-bit HMAC secret");
        }
        Objects.requireNonNull(kms, "KMS wrapper");
        byte[] aad = canonicalAad(metadata);
        if (!metadata.kmsKeyRef().equals(
                kms.immutableKeyRef())) {
            throw new IllegalArgumentException(
                "Unexpected KMS key reference");
        }

        byte[] dek = new byte[DEK_BYTES];
        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(dek);
        RANDOM.nextBytes(iv);

        try {
            Cipher cipher = newGcmCipher(
                Cipher.ENCRYPT_MODE, dek, iv, aad);
            byte[] encrypted = cipher.doFinal(rawHmacSecret);
            byte[] wrapped = kms.wrap(dek, aad);

            if (wrapped == null || wrapped.length == 0) {
                throw new GeneralSecurityException(
                    "KMS returned no encrypted DEK");
            }
            return new Envelope(
                metadata, iv, wrapped, encrypted);
        } finally {
            // Best effort; JCA/heap may retain extra copies.
            Arrays.fill(dek, (byte) 0);
        }
    }

    public static QuarantinedSecret restoreToQuarantine(
            Envelope backup,
            Metadata approvedExpectedMetadata,
            KmsWrapper kms) throws GeneralSecurityException {
        Objects.requireNonNull(backup, "envelope");
        Objects.requireNonNull(kms, "KMS");
        // Expected metadata MUST come from an independent trusted catalog
        // and approval, never trusting backup.metadata() blindly.
        if (!backup.metadata().equals(approvedExpectedMetadata)) {
            throw new IllegalArgumentException(
                "Backup metadata differs from approved target");
        }

        byte[] aad = canonicalAad(approvedExpectedMetadata);
        if (!kms.immutableKeyRef().equals(
                approvedExpectedMetadata.kmsKeyRef())) {
            throw new IllegalArgumentException(
                "Incorrect immutable KMS key reference");
        }

        byte[] iv = backup.dataIv();
        byte[] encrypted = backup.ciphertextWithTag();
        byte[] wrapped = backup.wrappedDek();
        // 32 secret bytes + 16 GCM tag bytes in lab.
        if (iv.length != IV_BYTES
                || encrypted.length != SECRET_BYTES + TAG_BITS / 8
                || wrapped.length == 0) {
            throw new IllegalArgumentException(
                "Malformed encrypted backup envelope");
        }

        byte[] dek = kms.unwrap(wrapped, aad);
        byte[] plaintext = null;
        try {
            if (dek == null || dek.length != DEK_BYTES) {
                throw new GeneralSecurityException(
                    "KMS returned invalid DEK length");
            }
            Cipher cipher = newGcmCipher(
                Cipher.DECRYPT_MODE, dek, iv, aad);
            // If key/AAD/IV/ciphertext/tag differ, doFinal FAILS.
            plaintext = cipher.doFinal(encrypted);
            if (plaintext.length != SECRET_BYTES) {
                throw new GeneralSecurityException(
                    "Unexpected HMAC secret length");
            }

            // Return quarantine only; never expose directly to runtime authn.
            return new QuarantinedSecret(
                approvedExpectedMetadata, plaintext);
        } finally {
            if (plaintext != null) {
                Arrays.fill(plaintext, (byte) 0);
            }
            if (dek != null) {
                Arrays.fill(dek, (byte) 0);
            }
        }
    }

    public static String aadSha256ForTest(Metadata metadata)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(canonicalAad(metadata));
        return HexFormat.of().formatHex(digest);
    }
}
```

### 10.3. Intentional Limitations

- Code backs up **32-byte secrets** only; real HMAC secrets may have different lengths, needing explicit validation/policy and avoiding weak keys. Never silently truncate secrets or use user passwords as HMAC secrets.
- `Envelope` does not carry enough **trusted truth** about revocation or backup freshness. `approvedExpectedMetadata` must come from a trusted catalog/approval, never merely copying `backup.metadata()`.
- `QuarantinedSecret` still holds a plaintext copy on the heap **even though not yet ACTIVE**. `close()` performs best-effort wiping of the internal array, yet JVM/JCA may hold copies. Production prefers protected secret handles, secret-manager import APIs, and minimizing when/where plaintext appears.
- `KmsWrapper` is an interface and does not provide IAM, dual control, or production key management. Real providers require key references, encryption contexts, request authentication, permissions, and auditing.
- AES-GCM verifies integrity for the chosen context; **it does not check current key status or catalog freshness**. An old valid B1 ciphertext still decrypts even if the credential was revoked after B1.
- `backup()` does not persist to object storage or a versioned catalog. Publishing, copying, retention, provenance, and source revision consistency belong to the orchestration layer.

## 11. Java 17: Lab Fake KMS and Golden/Negative Tests

### 11.1. Why Use a KMS Test Double?

Production applications should never contain raw KEKs in code; KMS/HSM enforces policy, key lifecycle, and auditing. Yet to study how **wrapped DEKs bind to metadata**, we can build an `InProcessKmsForLab` using **public test keys** and an in-memory AES-GCM wrapping step. It **does not replace KMS**, lacks IAM/rotation/HA, and must never run in production.

Here the key encrypting backup data is a random DEK; `InProcessKmsForLab`'s key acts as a **test-only** KEK. A dedicated IV for DEK wrapping is also freshly generated. A real KMS must ensure unique IVs/nonces and proper provider encryption-context semantics; never copy this test implementation into production.

### 11.2. Class `InProcessKmsForLab`

```java
import java.nio.ByteBuffer;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class InProcessKmsForLab
        implements SecretBackupEnvelopeV1.KmsWrapper {
    private static final SecureRandom RANDOM = new SecureRandom();
    private final String immutableKeyRef;
    private final SecretKeySpec labKek;

    // Pass visible raw KEK ONLY in LAB.
    // Production NEVER exports KEK from HSM/KMS.
    public InProcessKmsForLab(String keyRef, byte[] rawKek) {
        if (keyRef == null || keyRef.isEmpty()
                || rawKek == null || rawKek.length != 32) {
            throw new IllegalArgumentException("Invalid lab KEK");
        }
        immutableKeyRef = keyRef;
        labKek = new SecretKeySpec(rawKek.clone(), "AES");
    }

    @Override
    public String immutableKeyRef() {
        return immutableKeyRef;
    }

    private Cipher cipher(int mode, byte[] iv, byte[] context)
            throws GeneralSecurityException {
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(mode, labKek, new GCMParameterSpec(128, iv));
        c.updateAAD(context);
        return c;
    }

    @Override
    public byte[] wrap(byte[] rawDek, byte[] context)
            throws GeneralSecurityException {
        if (rawDek == null || rawDek.length != 32) {
            throw new IllegalArgumentException("Wrong DEK length");
        }
        byte[] iv = new byte[12];
        RANDOM.nextBytes(iv);
        byte[] sealed = cipher(
            Cipher.ENCRYPT_MODE, iv, context).doFinal(rawDek);
        return ByteBuffer.allocate(iv.length + sealed.length)
            .put(iv).put(sealed).array();
    }

    @Override
    public byte[] unwrap(byte[] wrappedDek, byte[] context)
            throws GeneralSecurityException {
        if (wrappedDek == null
                || wrappedDek.length != 12 + 32 + 16) {
            throw new IllegalArgumentException(
                "Invalid lab wrapped DEK size");
        }
        byte[] iv = Arrays.copyOfRange(wrappedDek, 0, 12);
        byte[] sealed = Arrays.copyOfRange(
            wrappedDek, 12, wrappedDek.length);
        return cipher(Cipher.DECRYPT_MODE, iv, context)
            .doFinal(sealed);
    }
}
```

### 11.3. Class `SecretBackupChecksV1`

Run tests using **public test data**. Real systems must never use `000102...` as secrets and must never use `InProcessKmsForLab` to protect production backups.

```java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.HexFormat;

public final class SecretBackupChecksV1 {
    private static final String EXPECTED_AAD_HASH =
        "ef974ed0db1c065934fb0e271fb14968"
      + "cb2498fe6610c186b66911add294df4d";

    @FunctionalInterface
    interface ThrowingAction {
        void run() throws Exception;
    }

    private static void expectReject(ThrowingAction action)
            throws Exception {
        try {
            action.run();
            throw new AssertionError(
                "Invalid backup unexpectedly accepted");
        } catch (GeneralSecurityException
                | IllegalArgumentException expected) {
            // Tag/context/metadata validation failed as required.
        }
    }

    private static SecretBackupEnvelopeV1.Metadata metadata() {
        return new SecretBackupEnvelopeV1.Metadata(
            1, "bkp-2026-001",
            "prod", "merchant-42", "key-2026-b",
            7, "HmacSHA256", "ACTIVE",
            1790000000L, "kms-backup-prod-01"
        );
    }

    private static byte[] publicTestHmacSecret() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static InProcessKmsForLab fakeKms() {
        return new InProcessKmsForLab(
            "kms-backup-prod-01",
            HexFormat.of().parseHex(
                "202122232425262728292a2b2c2d2e2f"
              + "303132333435363738393a3b3c3d3e3f")
        );
    }

    public static void main(String[] args) throws Exception {
        var metadata = metadata();
        byte[] aad =
            SecretBackupEnvelopeV1.canonicalAad(metadata);

        if (aad.length != 214
                || !EXPECTED_AAD_HASH.equals(
                    SecretBackupEnvelopeV1.aadSha256ForTest(
                        metadata))) {
            throw new AssertionError(
                "Metadata AAD golden vector changed");
        }

        byte[] secret = publicTestHmacSecret();
        var kms = fakeKms();
        var envelope = SecretBackupEnvelopeV1.backup(
            secret, metadata, kms);

        // Decrypt to QUARANTINED bytes, NEVER auto ACTIVE.
        try (var restored =
                SecretBackupEnvelopeV1.restoreToQuarantine(
                    envelope, metadata, kms)) {
            byte[] opened = restored.copyBytesForTest();
            try {
                if (!Arrays.equals(secret, opened)
                        || !metadata.equals(restored.metadata())) {
                    throw new AssertionError(
                        "Restore content/metadata mismatch");
                }
            } finally {
                Arrays.fill(opened, (byte) 0);
            }
        }

        // Modify ciphertext: AEAD integrity check must fail.
        byte[] badCt = envelope.ciphertextWithTag();
        badCt[0] ^= 1;
        var changedCt = new SecretBackupEnvelopeV1.Envelope(
            metadata, envelope.dataIv(),
            envelope.wrappedDek(), badCt);
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                changedCt, metadata, kms));

        // Modify data encryption IV: GCM tag must fail.
        byte[] badIv = envelope.dataIv();
        badIv[0] ^= 1;
        var changedIv = new SecretBackupEnvelopeV1.Envelope(
            metadata, badIv,
            envelope.wrappedDek(),
            envelope.ciphertextWithTag());
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                changedIv, metadata, kms));

        // Modify wrapped DEK: lab KMS unwrap must fail.
        byte[] badWrapped = envelope.wrappedDek();
        badWrapped[badWrapped.length - 1] ^= 1;
        var changedDek = new SecretBackupEnvelopeV1.Envelope(
            metadata, envelope.dataIv(),
            badWrapped, envelope.ciphertextWithTag());
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                changedDek, metadata, kms));

        // Wrong approved destination metadata -> reject.
        var wrongTenant = new SecretBackupEnvelopeV1.Metadata(
            1, "bkp-2026-001",
            "prod", "merchant-73", "key-2026-b",
            7, "HmacSHA256", "ACTIVE",
            1790000000L, "kms-backup-prod-01"
        );
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                envelope, wrongTenant, kms));

        // Attacker swaps envelope metadata directly: AAD unwrap fails
        // even if application naively passes expected=wrongTenant.
        var relabeled = new SecretBackupEnvelopeV1.Envelope(
            wrongTenant, envelope.dataIv(),
            envelope.wrappedDek(),
            envelope.ciphertextWithTag());
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                relabeled, wrongTenant, kms));

        // Wrong KEK even with same key ref cannot open it.
        var wrongKek = new InProcessKmsForLab(
            "kms-backup-prod-01", new byte[32]);
        expectReject(() ->
            SecretBackupEnvelopeV1.restoreToQuarantine(
                envelope, metadata, wrongKek));

        // Smoke test fresh DEK/IV (not a proof of RNG quality).
        var another = SecretBackupEnvelopeV1.backup(
            secret, metadata, kms);
        if (Arrays.equals(
                envelope.ciphertextWithTag(),
                another.ciphertextWithTag())) {
            throw new AssertionError(
                "Unexpected identical randomized ciphertext");
        }

        // Preventing resurrection of REVOKED credential is a separate POLICY test:
        // metadata.captureState=ACTIVE is a snapshot, not current truth.
        boolean authoritativeRevoked = true;
        if (!authoritativeRevoked) {
            throw new AssertionError(
                "Lab fixture must simulate revoked key");
        }
        // No activate method exists in the backup/restore API.
        // Production restore gate must query authoritative registry.

        Arrays.fill(secret, (byte) 0);
        System.out.println(
            "AAD golden, decrypt/quarantine and tamper tests OK");
    }
}
```

### 11.4. Which Tests Are Only the Starting Point?

The lab checks **encryption/decryption** and input integrity, not **IAM/KMS grants, immutable object storage, signed catalogs, restore approvals, or anti-rollback registries**. An old B1 backup with a valid tag can always be decrypted with the same KEK; **security policy** is what blocks activating a revoked credential.

`SecretBackupChecksV1` uses an in-process public test KEK, small-scale random AES-GCM nonces, and no provider outages/failover. For large-scale backups, a real KMS provider must enforce encryption contexts, key versions/ARNs, IV/nonce safety, throughput/rate limits, and auditing.

**Never run these Java examples on production secrets.** Real KMS/DR tests require approved staging accounts, test credentials, controlled grants, and never printing secrets to logs or local temp files.

## 12. Secret Backup Test Matrix

A thorough backup test must state the **source key version**, **backup object ID**, **metadata/AAD**, **KMS key reference**, **actor permissions**, **current credential status**, and **impact on HTTP authentication**. Merely asserting `AES-GCM.decrypt(...)` returns 32 bytes is insufficient.

### 12.1. Manifest, Cryptography, and Tamper Detection

| Test | Input / action | Mandatory outcome |
| --- | --- | --- |
| A01 | Golden metadata in `5.2` | 10-line AAD, 214 UTF-8 bytes |
| A02 | SHA-256 of exact AAD | `ef974ed0...94df4d` |
| A03 | Test 32-raw-byte HMAC secret | Backed up to encrypted payload; restores exact bytes to quarantine |
| A04 | Back up same secret/metadata twice | Fresh random DEK + IV; smoke test shows distinct encrypted outputs |
| A05 | Metadata missing `backupId` | Rejected before encryption |
| A06 | Metadata `environment`/`clientId` contains CR/LF | Schema rejected; no ambiguous AAD built |
| A07 | `formatVersion=2` on codec supporting V1 only | Rejected; never silently falls back to V1 |
| A08 | `algorithm=HmacSHA1` | Rejects out-of-contract algorithm |
| A09 | `secretVersion=0` or negative | Rejects metadata |
| A10 | `captureState` outside allowlist | Rejected |
| A11 | IV length != 12 bytes | Rejected before GCM decrypt |
| A12 | Ciphertext missing/altered tag | GCM auth fails; no usable plaintext |
| A13 | Flip one ciphertext byte | GCM tag fails |
| A14 | Flip one IV byte | GCM tag fails |
| A15 | Alter `clientId` in envelope | Trusted metadata mismatch or AAD/KMS auth fails |
| A16 | Alter `environment` or `keyId` | Cannot transplant secret across namespaces |
| A17 | Modify `capturedAt`, `secretVersion`, or `kmsKeyRef` | Rejects metadata/AAD mismatch |
| A18 | Modify wrapped DEK | KMS unwrap fails; never tries fallback secret/algorithm |

### 12.2. KMS, Access Control, and Lifecycle

| Test | Scenario | Mandatory outcome |
| --- | --- | --- |
| K01 | Backup writer has wrap but not unwrap permission | Can write backups; bulk restore denied |
| K02 | Restore operator lacks approval | KMS decrypt/import denied |
| K03 | Auditor views catalog only | No access to raw secret/DEK |
| K04 | Role reads object without KMS decrypt | Cannot open backup |
| K05 | Role has decrypt without storage read | Cannot enumerate all ciphertexts |
| K06 | One role accidentally holds read + decrypt + activate | IAM review/test flags excessive privilege |
| K07 | KMS wrap API unavailable | Backup fails; never exports plaintext instead |
| K08 | KMS decrypt API unavailable | Restore fails closed; no auto-activate |
| K09 | KMS decrypt returns wrong-length DEK (not 32 bytes) | Rejected before GCM decrypt |
| K10 | KMS unwrap with wrong encryption context | Rejected; never uses arbitrary context |
| K11 | KMS immutable ref mismatches metadata | Rejected; never guesses from alias |
| K12 | KEK retired while backup still within retention | Restore drill detects key-lifecycle defect |
| K13 | Rotate KEK in format V1 | Creates **new envelope with new AAD**; never merely rewraps and edits ref |
| K14 | Old KEK deleted while dependent ciphertexts remain | Negative DR test / blocked via dependency catalog |
| K15 | KMS grants widened across environments | Policy guardrails/alerts block cross-env decrypt |
| K16 | Actor creates/restores then deletes audit log | Independent append-only audit prevents or records attempt |
| K17 | Secrets appear in CI/env dumps or shell history | Redaction/secret scanning test catches it |
| K18 | Cross-region DR where KMS is not yet provisioned | Readiness test fails; never claim RTO met |

### 12.3. Restore Policy, Revocation, and Key Rotation

| Test | Setup | Mandatory outcome |
| --- | --- | --- |
| R01 | ACTIVE backup and authoritative key still ACTIVE | Restore considered **after approval**, no auto-activation |
| R02 | Backup B1 ACTIVE while current registry says REVOKED | **Never** restore key to ACTIVE |
| R03 | Confirmed secret compromise | Revoke/rotate; never treat restoring old secret as remediation |
| R04 | Approved restore `clientId` differs from backup | Rejected |
| R05 | Restore prod ciphertext into staging | Rejected unless **separate policy and approved re-encryption/reprovisioning** |
| R06 | Backup holds secret version 7, current generation 8 | Reject automatic downgrade |
| R07 | Source descriptor version 8 paired with raw secret version 7 | Consistent-snapshot backup test catches mismatch |
| R08 | Key ID already owned by another tenant | Never import/grant wrong-tenant principal |
| R09 | Key expired or `notBefore` in the future | Do not bypass validity during restore |
| R10 | Backup recorded under prohibited auth version | Credential `allowedVersions` policy still enforced |
| R11 | Operator holds decrypted plaintext in memory | Must not log/export arbitrarily |
| R12 | Restore returns `QuarantinedSecret` | Does not create verified principal or grant ACTIVE |
| R13 | Restore approved, then current registry flips to revoked | Recheck policy **right before activation**; reject |
| R14 | Backup catalog modified/deleted/swapped object ID | Detected via trusted provenance/audit/immutability |
| R15 | Old B1 ciphertext has valid GCM tag | Anti-rollback authority blocks resurrection |
| R16 | Two key IDs ACTIVE during migration | Restore exact version; never scan secrets for tag match |
| R17 | Recover key A after client moved to key B | Reconcile provisioning; never force client back to A |
| R18 | Revocation propagation incomplete | Keep production traffic closed on stale replicas |
| R19 | Restore policy admin compromised | Dual control/approval/canary detects or limits damage |
| R20 | Quarantine test secret after verification | Best-effort zeroization; zero local plaintext artifacts retained |

### 12.4. Disaster Recovery, Replay, Idempotency, and Gateway

| Test | Scenario | Mandatory outcome |
| --- | --- | --- |
| D01 | Backup object exists, yet KMS unwrap fails | Never report restore success |
| D02 | Newest object missing from trusted catalog | Never auto-select via filename/listing |
| D03 | Credential DB lost after last backup | RPO accurately reflects source revision/provisioning impact |
| D04 | Restore takes 5 minutes while replay/idempotency not ready | Do not claim full service RTO met |
| D05 | Nonce store restores durable claim history | Previously claimed nonces still rejected as replays |
| D06 | Nonce store lost while old request timestamps remain valid | Fail closed; disallow replays |
| D07 | Known lastAccepted `t0`, past=300/future=30 | Drain past `t0+330s+margin` before opening, if clock/boundary trusted |
| D08 | `t0` unknown or clocks untrusted | Never assume a fixed wait time and open blindly |
| D09 | Two replicas use local nonce stores after DR | Integration test detects two winners |
| D10 | Idempotency journal lost after payout commit | Reconciliation/unique business reference blocks double payout |
| D11 | Valid HMAC post-restore lacking scope | Authorization rejects |
| D12 | Gateway restored with wrong canonical URI config | Golden MAC/integration test catches signer/verifier mismatch |
| D13 | Gateway proxy alters Host/path/query/body | HMAC rejected for semantically altered request |
| D14 | Direct backend access bypasses gateway | Blocked or protected by equivalent verifier |
| D15 | Attacker sends `X-Verified-Client` post-restore | Does not spoof principal |
| D16 | HTTP/2/HTTP/3 alters signed header casing | Canonical semantic fields stay consistent |
| D17 | Nonce store unavailable / unknown write outcome | Fail closed; no business execution |
| D18 | DR failover to region with stale revocation cache | Revoked credentials rejected at all verifiers |
| D19 | Secrets restored, yet KMS key grants overly broad | Security gates fail readiness |
| D20 | Full DR rehearsal with test client + gateway + data stores | Validates HMAC, replay, authz, idempotency, audit, RPO/RTO |

**Total: 76 numbered test cases** (18 in group A, 18 in group K, 20 in group R, 20 in group D). A production test suite must turn each row into concrete fixtures, assertions, and telemetry rather than manual “pass/fail” notes.

### 12.5. Property-Based and Failure-Injection Tests

Invariants verifiable via randomized generation and fault injection:

- For every valid metadata tuple, `canonicalAad(metadata)` produces a unique representation; mutating any security field changes the AAD.
- Given metadata with the same schema for a different client/environment/version, an old envelope never decrypts under the new tuple.
- For any ciphertext with a flipped byte/bit, AEAD verification fails except with negligible tag-forgery probability.
- Any restored secret lands in **quarantine**, with zero automatic transition to ACTIVE.
- For any credential whose current state is `REVOKED`, regardless of snapshot `ACTIVE` and intact ciphertext, activation is denied.
- For any KMS decrypt error/timeout/unknown outcome, never fabricate a fake raw secret or fall back to plaintext.
- For any pre-incident request with a claimed nonce still inside the signed timestamp window, post-DR replays are never accepted.
- For any committed idempotency record, post-DR retries produce zero additional side effects for the same business intent.
- Across any V1→V2 backup format migration, never silently fall back to weaker parsers/algorithms.

Cryptography tests must never rely on **a single encrypt/decrypt class as their sole oracle**. Independently computed golden AAD vectors catch bugs where both encode and decode serialize metadata identically wrong. Production also needs external provider integration and signed manifest verification.

## 13. Boundaries to Verify After Recovery

### 13.1. How to Verify HTTP Authentication After Credential Recovery

A successfully restored HMAC secret backup must be verified **end-to-end from client to backend**:

```mermaid
sequenceDiagram
    participant C as Test client
    participant G as Gateway
    participant V as HMAC verifier
    participant K as Trusted credential store
    participant N as Shared nonce store
    participant B as Business service
    C->>G: POST signed method/URI/headers/body
    G->>V: Canonical request components
    V->>K: Lookup (environment, clientId, keyId)
    K-->>V: Active/restored credential only if approved
    V->>V: HMAC-SHA256 raw tag comparison
    V->>V: Signed timestamp freshness
    V->>N: Atomic claim nonce
    N-->>V: SUCCESS or DUPLICATE
    V-->>G: Verified principal only on success
    G->>B: Trusted security context
    B->>B: Authorization scope + resource + idempotency
    B-->>C: Authorized response
```

Specifically verify:

- **Client/server secret consistency:** the client is signing with the exact restored secret and key ID. Server recovery of key A must not cause SDKs that moved to B to revert to A.
- **Canonical request binding:** method, raw URI/query, trusted authority, selected headers, and exact body digest are interpreted identically by gateway and backend per contract.
- **Key state:** revoked keys never verify, even when HMAC is mathematically right.
- **Replay:** timestamp/nonce are signed; atomic claim runs only after MAC and time-window checks.
- **Authorization:** verified principal proves only possession of the secret; account, operation, and resource permissions are checked separately.
- **Idempotency:** a newly signed retry with a fresh nonce and the same business key produces no duplicate side effects.

### 13.2. Backing Up an HMAC Secret Is Not Backing Up a Client's Private Identity

HMAC uses a **shared secret**, not a private/public key pair like asymmetric digital signatures. If both server and client still hold the same secret, server-side restore restores interoperability. However, if **the client lost its secret**, restoring on the server does not restore the client's copy. You must run a secure key provisioning/rotation workflow, verifying the client's identity before sharing a new secret.

Never return secrets in public error responses or a `GET /debug/secrets` endpoint for customer support convenience. If the app supports re-issuance, issue a new key ID, audit it, restrict permissions, and consider one-time display over an authenticated channel per policy.

### 13.3. Managing Clocks and Time Post-DR

In HMAC request authentication, timestamps fail when server clocks drift. Metadata restores cleanly yet gateway B's clock lagging 60 seconds can make on-time client requests look “too far in the future.”

Tests must:

- Compare UTC/Unix epoch seconds against a trusted time source.
- Enforce consistent freshness policies across replicas, such as `[-300,+30]` seconds.
- Check seconds vs. milliseconds and signed timestamp representation.
- Monitor NTP offset/clock health; fail closed if timestamp verification is untrusted.
- Never trust caller-supplied `X-Received-At` or client timestamps to adjust server time.

### 13.4. Cross-Region KMS Recovery Planning

Cross-region backup is not safe merely by copying ciphertext to region B. You need:

- KMS/HSM key capabilities ready in the destination via vendor-supported recovery/replication.
- Region-specific IAM grants, encryption contexts, and immutable key IDs/versions.
- Independently verifiable backup catalog/provenance.
- Encryption key lifecycles, retention, and DR drills rehearsed prior to incidents.
- Secret material appearing only in protected memory/secret managers at the destination under policy, never transiting an operator's laptop.

If region B cannot decrypt wrapped DEKs, report **DR not ready** and fix the architecture — never downgrade security by embedding raw KEKs inside backup objects.

## 14. Real-World Scenarios with Solutions

### A. “Plaintext backup into a private bucket is enough”

The team exports `clientId,keyId,secret` to CSV and uploads it to a bucket readable by only one role.

**Analysis:** Bucket ACLs can be misconfigured or that IAM role compromised. Raw secrets in backups enable forging HMAC signatures for every client. Require envelope encryption, separate KMS grants, encrypted immutable storage, auditing, and forbid plaintext exports/logs.

### B. “Key revoked, yet yesterday's backup says ACTIVE”

A secret leaked today; yesterday's backup has `captureState=ACTIVE` and a valid AES-GCM tag. The operator restores and activates it immediately.

**Analysis:** This is a **rollback**. AEAD proves only authenticated encryption, not current validity status. Cross-check an independent authoritative revocation source, block auto-activation, and issue a new key after compromise.

### C. “Ciphertext copied to region B, DR complete”

Object-store replication succeeds, yet the KMS KEK in region A is unavailable in B; when DR needs unwrap, it fails.

**Analysis:** Having ciphertext does not equal being able to decrypt it. Require KMS/HSM recovery paths, grants, cross-region key policies, and real restore drills; RTO is unmet while unwrap is unavailable.

### D. “Rotate KMS key by just editing `kmsKeyRef`”

The operator rewraps the DEK under a new KEK, edits `kmsKeyRef` in the manifest, and keeps the data ciphertext unchanged because “the DEK didn't change.”

**Analysis:** Format `HMAC-SECRET-BACKUP-V1` includes `kmsKeyRef` inside **AES-GCM AAD**. Altering it invalidates the old ciphertext/tag. V1 must create a newly encrypted/authenticated envelope with the updated metadata, or a newer format version must keep data AAD stable and protect wrapper metadata separately.

### E. “AES-GCM decrypted 32 bytes, so open traffic”

The backup decrypts to the 32-byte secret and the verifier starts. Yet the post-incident nonce store is empty and requests signed 60 seconds ago remain within window.

**Analysis:** Old requests can be replayed. Restore consistent nonce history or fail closed until past the signed timestamp window under clear clock/trust boundaries, or rotate affected credentials. **Restoring the secret alone is not enough.**

### F. “Idempotency record lost while HMAC and nonce are valid”

A payout committed before the outage. Post-restore, the client retries with the old idempotency key and a fresh timestamp/nonce/HMAC. The business record is gone, so the server is about to issue a second payout.

**Analysis:** Nonces block replaying the exact same request/nonce, not valid retries with new nonces. Restore/reconcile idempotency journals, unique business references, provider idempotency, and transaction audits before enabling payout processing.

### G. “Revoke all keys when backup fails?”

A backup job fails because KMS wrap is temporarily unavailable, while the runtime credential store works fine.

**Analysis:** A backup failure is an **availability/recovery risk**, not a secret compromise. Alert, optionally restrict new provisioning without backups per policy, track RPO, and restore backup operations. Do not revoke every client simply because a backup job failed; conversely, fail closed when restore or replay state is untrusted per threat model.

### H. “One role can decrypt and delete logs for convenience”

An admin account can read all encrypted backups, call KMS Decrypt, activate credentials, and delete audit logs.

**Analysis:** Excessive blast radius. Enforce least privilege, separation of duties, short-lived grants, dual approval, and independent/tamper-evident auditing. IAM tests must check permission combinations, not isolated bucket ACLs.

### I. “Client rotated to key B, yet key A restored”

Client `merchant-42` already uses `key-2026-b`, while the server restores `key-2026-a` from an older backup.

**Analysis:** Current HMAC requests fail or restore the wrong security state. Check key ID, credential generation, client provisioning, and rotation policy. Never run try-all-secrets loops to rescue mismatched requests.

### J. “Restore to staging to debug with production secrets”

The team copies a prod encrypted backup to staging and requests a Decrypt grant to reproduce a bug.

**Analysis:** This widens the blast radius of production shared secrets. Never use production secrets in lower-trust environments. Create **test credentials and synthetic data** or use an isolated, approved, audited forensic/quarantine environment — never casually expose prod keys to staging.

### K. “Once restored, the Authorization header is automatically trusted”

The gateway verifier restores the secret accurately, yet the backend accepts `X-Verified-Client: admin` from external callers and ignores scopes.

**Analysis:** Backups cannot fix broken security boundaries. The verified principal must come from a protected authentication channel between gateway and backend; the service must check authorization per action/resource. Never trust caller-supplied forwarded identity headers.

### L. “An intact snapshot proves backup works”

The backup object exists with a valid checksum and AES-GCM tag, yet restore was never tested; the old KEK is already scheduled for deletion.

**Analysis:** Checksums and object presence are only part of the picture. Require **restore drills, KMS grant/key lifecycle checks, authoritative state reconciliation, and canary HMAC tests** to prove real restorability.

## 15. Secret Backup Acceptance Checklist

- [ ] Inventory all HMAC shared secrets, client/key IDs, key versions, validity windows, states, and owner/tenant mappings.
- [ ] Backup policy explicitly defines scope, schedule, RPO/RTO, retention, DR regions, legal holds, and recovery owners.
- [ ] Plaintext HMAC secrets never live in Git, config files, debug logs, spreadsheets, email, object dumps, or shell history.
- [ ] Uses **envelope encryption** or official secret-manager/HSM backups; KMS KEKs never export in plaintext.
- [ ] Each encrypted payload uses a **fresh random 256-bit DEK** and GCM IV meeting nonce-uniqueness requirements; strong GCM tag.
- [ ] AAD binds environment, client/key IDs, secret version, backup ID, algorithm, capture state, capturedAt, and immutable KMS reference under a versioned schema.
- [ ] Golden AAD bytes/format have cross-implementation tests; never silently normalize Unicode/newlines/field order during restore.
- [ ] Source secret and metadata are read from the **same consistent revision**, never labeling an old secret with a new version.
- [ ] Encrypted envelopes, wrapped DEKs, IVs, metadata, and catalogs reside in immutable/versioned/off-site storage suited to the threat model.
- [ ] Catalog/provenance and audit history prevent alteration, deletion, or rollback; AES-GCM tags alone do not enforce anti-rollback.
- [ ] Storage read, KMS decrypt, credential activation, approvals, and audit admin are **separated**; no single role holds all privileges arbitrarily.
- [ ] Restore is an approved workflow with explicit KMS key/context, decrypting into **quarantine**, never auto-ACTIVE.
- [ ] Current authoritative revocation/rotation/allowed-version policies are checked independently; old ACTIVE backups never revive REVOKED credentials.
- [ ] Secret compromise triggers revocation/rotation and secure client reprovisioning; restoring old secrets is not treated as remediation.
- [ ] Immutable KMS key references and key lifecycles stay valid throughout retention; never delete a KEK while dependent backups exist.
- [ ] For V1 format containing `kmsKeyRef` in AAD, KEK rotation creates a newly encrypted/authenticated envelope; **never merely rewrap and edit ref**.
- [ ] DR regions have verified KMS grants, backup catalogs, protected secret stores, and canary tests.
- [ ] Nonce replay history restores consistently, or sensitive traffic fails closed past the window with trusted clocks/margins.
- [ ] Idempotency/payment journals, unique business constraints, and provider reconciliation are verified before reopening transaction processing.
- [ ] Gateways/proxies/HTTP versions preserve the exact canonical method, URI, signed headers/body, and trusted principal propagation.
- [ ] HMAC verifier uses only keys matching owner/algorithm/ACTIVE/expiry; revoked keys are rejected across all replicas.
- [ ] HMAC authentication does not replace authorization; check scope/action/resource before business side effects.
- [ ] Tests cover encrypt/decrypt, wrong AAD, tampered IV/ciphertext/wrapped DEK, wrong KMS key, wrong environment, and anti-rollback.
- [ ] Restore drills include **negative security tests**: revoked key reject, duplicate header reject, replay nonce reject, unauthorized operation deny.
- [ ] Never declare RTO achieved merely because secrets decrypted; verify all security/data dependencies and business flows.
- [ ] Public errors leak neither secrets nor key state; audit/metrics enforce access control, redaction, and bounded cardinality.
- [ ] Before release/DR, record evidence of tested backup IDs, key references, source revisions, approvals, and measured RPO/RTO.
- [ ] End-to-end business tests confirm **no duplicate transactions** after lost responses, failovers, or old restores.

**Conclusion:** *Secret backup* for HTTP HMAC authentication is a **process preserving both confidentiality and correctness during recovery**. Raw shared secrets must be encrypted with managed DEKs/KEKs, bound to credential metadata via AAD, and stored alongside verifiable catalogs. On restore, **successful decryption is only the first step**: block rollbacks/revoked keys, verify key rotation and ownership, recover nonce/idempotency state, align gateways/clocks, and enforce **independent authorization** before opening traffic. A backup has genuine value only once the system has **safely rehearsed recovery** with both positive and negative tests across all published boundaries.
