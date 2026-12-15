# Do Not Back Up Keys That Are No Longer Needed

## 1. Principle: Back Up Only Keys With Valid Recovery Needs

**Key backup** is creating and maintaining a controlled copy of key material or mechanisms sufficient to restore key usability after loss, hardware failure, regional outages, or disasters. Backups may take the form of encrypted material copies, copies in standby HSMs, key shares under threshold schemes, or recovery mechanisms managed by KMS providers.

The principle **"Do not back up keys that are no longer needed"** means an organization must prove key material still serves a **business purpose, historical data decryption, signature verification, retention compliance, or disaster recovery** before continuing to maintain backups of it. Once all dependencies finish and retention permits destruction, keeping copies simply "in case we need them someday" is unwise.

Conversely, a key that stopped encrypting new data **is not necessarily unneeded**. A DEK may remain required to decrypt archives; a public key/certificate may remain required to verify legacy signatures; a KEK may still wrap DEKs inside multi-year snapshots. Deleting backups of such keys prior to dependency clearance can render data unrecoverable.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Backup and recovery** chapter, connecting:

- The key lifecycle from generation, provisioning, storage, usage, rotation, and revocation to destruction.
- Symmetric and asymmetric keys, digital signatures, HMAC, KMS/HSM.
- Envelope encryption, DEKs/KEKs, key wrapping, and key inventories.
- Backup/restore, disaster recovery, cryptoperiods, retention, and crypto-shredding.
- Access control, separation of duties, auditing, and incident response.

**Remember:** Back up only material necessary to recover an approved objective. **Never retain backups of keys whose dependencies expired, whose retention ended, or that were compromised as though they remain valid recovery keys.** Needed backups must be protected independently, restore-tested, and assigned end dates.

## 2. Why Should Not Every Key Be Backed Up?

Every key copy creates another target where attackers can hunt for secrets. Replicating a key across multiple vaults, backup media, snapshots, standby machines, or escrow widens the surface needing protection and auditing.

| Risk | What Can Happen |
|---|---|
| **Expanded attack surface** | More copies, more credentials, and more locations become targets |
| **Unbounded retention** | Legacy keys keep decrypting data long after purpose ended |
| **Wider compromise** | Attackers stealing backup copies can use them offline, bypassing primary KMS |
| **Version drift** | Restoring wrong key material, stale aliases, or outdated policies |
| **Harder revocation** | Unknown which copies still linger to delete or replace |
| **Lost custody control** | Backups fall outside initial quorum, SoD, or permissions |
| **Harder proof of destruction** | Keys persist inside snapshots, media, escrow, or replicas |
| **Cost and complexity** | Additional encryption, inventory, access, rotation, and restore overhead |

### 2.1. Backups Do Not Automatically Make Systems Safer

Backups improve resilience against failures yet multiply secret copies. Plaintext backups sitting in easily accessible storage can turn a non-exportable KMS into a system holding **exportable key copies outside the KMS**.

### 2.2. "Just in Case" Is Not a Clear Purpose

Every backup needs **owner, purpose, dependencies, recovery objective, retention, access policy, and destruction conditions**. If you cannot point to which data or workflow requires that key to recover, keeping additional copies should be reconsidered.

## 3. Distinguishing Key Backups, Ciphertext Backups, and Config Backups

These items relate yet do not substitute for one another:

| Asset | Contains What? | Is It a Key Material Copy? |
|---|---|---|
| **Ciphertext backup** | Encrypted data | No |
| **Encrypted DEK** | DEK wrapped under KEK | Not plaintext DEK; still depends on KEK |
| **Plaintext DEK backup** | Raw DEK bytes | Yes; high risk |
| **KEK backup/export** | Material wrapping DEKs | Yes; usually requires HSM/controlled escrow |
| **KMS metadata/config backup** | Key IDs, policies, grants, labels, aliases | Contains no raw keys by default |
| **HSM backup/replica** | Material protected inside HSM domain | Provides key recovery mechanism; device/provider-dependent semantics |
| **Recovery shares** | Secret shares under threshold scheme | Components able to reconstruct secret |
| **Public key/certificate archive** | Public keys and trust info | Not a private key secret |
| **Key inventory** | Metadata, owners, usage, dependencies | Must never hold raw key bytes |

### 3.1. Ciphertext Backups Without Key Recovery Paths Are Incomplete

A database snapshot containing ciphertext and encrypted DEKs without valid KEK/recovery paths may be undecryptable. Conversely, backing up keys without required ciphertext/metadata cannot restore applications either.

### 3.2. Never Put Plaintext Keys into Application Backups

Never serialize raw DEKs/KEKs/private keys into database dumps, app configs, VM images, heap dumps, or logs merely to "guarantee restore". Use engineered **key wrapping, HSM backups, KMS replication, or recovery ceremonies**.

## 4. How Must "No Longer Needed" Be Proven?

A key should be deemed no longer needing backup only after assessing all dependencies and retention. Answer all of these questions:

1. Do any producers still Encrypt, Sign, MAC, Wrap, or derive keys under this material?
2. Do any consumers still need to Decrypt, Verify, Unwrap, or authenticate historical data?
3. Do any ciphertexts, encrypted DEKs, archives, snapshots, backups, replicas, or exports still depend on it?
4. Do legal, contractual, audit, litigation, or legal hold requirements apply?
5. Do any restore/rollback copies still need the key inside recovery windows?
6. Do digital signatures, certificate chains, or timestamps need long-term verification?
7. Do any recovery shares, HSM replicas, or provider-managed backups still hold material?
8. Do any derived or child keys depend on the parent secret?
9. Are any offline apps, batch jobs, DR sites, or partners not yet cut over?
10. Have owners and approvers confirmed end-of-purpose and evidence?

### 4.1. Dependency Clearance Precedes Deleting Backups

Do not search only the live database for key IDs. Inspect **all data versions, object storage, archives, snapshots, replicas, offline media, DR sites, and outbound exports**.

### 4.2. Finding Zero Dependencies Does Not Prove Zero Dependencies

If inventories are incomplete or audits spotty, the honest state is **unknown/evidence gap**, not "zero dependencies left". Complete investigation or obtain risk acceptance before removing recoverability.

## 5. Lifecycle: Active, Decrypt-Only, Retired, Revoked, and Destroyed

A key can halt some operations while remaining required for others.

| State | New Encrypt/Sign | Historical Decrypt/Verify | Backup/Recovery |
|---|---|---|---|
| **Active** | Permitted per policy | Permitted | Per recovery requirement |
| **Decrypt-only / Verify-only** | No | May remain permitted | May remain mandatory |
| **Retired** | No under old purpose | May be needed within retention | Retain if dependencies exist |
| **Revoked** | Prohibited per policy | Incident/type-dependent; maybe controlled migration | Never restore active if compromised |
| **Pending destruction** | No | Only if policy/provider permits under control | Preparing dependency closure |
| **Destroyed** | No | Impossible to use destroyed material | Create no new operational backups |

### 5.1. Retired Does Not Mean Backup Unneeded

For example, a DEK retired when apps switched to a new DEK, yet encrypted archives remain within retention. The old DEK may still be needed for **historical Decryption**, so its recovery path must stay intact.

### 5.2. Revoked Due to Compromise Differs from Scheduled Retirement

Compromised keys should not restore from backups for continued ordinary use. Retaining **forensic evidence** may follow separate procedures, yet those copies stay isolated, flagged compromised, and barred from production operation.

### 5.3. Destroyed Requires Evidence

Merely deleting aliases, key references, or metadata does not prove material destruction. Require provider/HSM status, confirmation of replica/recovery-copy erasure per actual semantics, and destruction records.

## 6. Originator-Use and Recipient-Use: Keys Stop Encrypting Yet Still Decrypt

Backup management must distinguish:

- **Originator-use period:** window when a key may create new ciphertext, MACs, or signatures.
- **Recipient-use period:** window when a key remains needed to Decrypt/Verify prior outputs.
- **Recovery/retention period:** window when the organization must maintain data and key-dependency recoverability.
- **Destruction eligibility:** moment when all dependencies and retention duties expire.

For instance, DEK-A stopped encrypting in June when shifting to DEK-B. However, invoice backups from January through May still use DEK-A. If records retain for seven years, appropriate key recovery paths must persist across that timeframe unless data is migrated/re-encrypted and thoroughly verified.

### 6.1. Do Not Extend Backups Purely Beyond Purpose

Once data passes retention, is validly deleted, has no backups or legal holds, and all restore windows close, retaining key backups serves no valid purpose. Run verified destruction workflows.

### 6.2. Do Not Delete Keys Merely Because Originator-Use Ended

Stopping new encryption does not eliminate decryption needs. Removing backups prematurely destroys historical data access even while live systems keep running smoothly.

## 7. Classifying Backup Needs by Key Type

| Key Type | Typical Backup/Recovery Need | When to Stop Keeping Backups |
|---|---|---|
| **Per-object DEK** | Keep encrypted DEK with ciphertext and KEK recovery path | Object passed retention; zero archives/legal holds |
| **Per-tenant/database DEK** | Required to recover historical data and backup snapshots | All data/backups migrated, verified, and cleared |
| **KEK in KMS/HSM** | Provider replication, HSM backups, or recovery ceremonies per policy | Material retired/destroyed and all wrapped DEKs migrated/validly erased |
| **Private signing key** | Continuity if signer identity must keep signing; highly sensitive backups | Key compromised, purpose ended, zero new signing needs; keep public verification archive separately |
| **Public verification key/certificate** | Archive to verify historical signatures | Retention expired and verification obligations ended |
| **HMAC/PSK** | Recovery if peers must keep authenticating with same secret | Secret rotated and all consumer/legacy acceptance stopped |
| **TLS/mTLS private key** | Recovery may maintain DR identity | New certificate/key issuable; avoid keeping old copies forever |
| **CA root/intermediate key** | Offline backups, quorum/escrow, recovery ceremonies | CA replaced and all chain/issuance dependencies finished |
| **SSH user key** | Usually regenerable; avoid ad-hoc centralized private key backups | User credential revoked, use case ended |
| **Recovery shares** | Custody/quorum needed to restore master secrets | Old scheme/share epoch reconstituted and dependencies cleared |

### 7.1. DEKs: Usually Backed Up Wrapped

Applications typically store **encrypted DEKs** beside ciphertext. This avoids storing plaintext DEKs while still requiring protection for the KEK or recovery path able to unwrap them. If encrypted DEKs survive while the KEK is destroyed, corresponding ciphertext may become unrecoverable.

### 7.2. KEKs: Avoid Uncontrolled Raw Exports

For KMS/HSM, prefer backup/replication/recovery mechanisms supported by the provider or device. If policy permits export/escrow, enforce **independent wrapping, dual control, custody, auditing, and restore testing**. Never assume every managed KMS permits export or backs up identically.

### 7.3. Signing Keys: Public History Differs from Private Backup

Public keys/certificates may require long retention to validate historical signatures. Back up private signing keys strictly when explicit continuity/recovery mandates exist alongside commensurate protection. If compromised, never restore to resume signing.

## 8. Deciding Backups Based on Recovery Objectives

Every key backup must answer **what recovers, who recovers, within what duration, and how**.

| Recovery Objective | Required Key Material | Decision |
|---|---|---|
| Recover encrypted database | DEKs via encrypted DEKs + KEK recovery path | Maintain recovery path within retention |
| Recover legacy archive | Historical DEK/KEK version or migrated copy | Retain controlled key archive |
| Resume service signing after HSM loss | Signing key recovery per policy/quorum | Back up only if continuity demands |
| Verify old signatures | Public keys/certificate chains and timestamp evidence | Keep public verification archive |
| Maintain webhook HMAC | Active shared secret and provisioning path | Back up active secret if recovery requires; retire old |
| Recover root CA | CA private key via ceremony and quorum | Specially protected offline backup |
| Recover personal SSH | Mint fresh credential and update trust | Usually unnecessary to back up user private keys |
| Recover compromised key | Never reactivate compromised material | Mint fresh material; isolate forensic copy if needed |

### 8.1. RPO/RTO Do Not Justify Plaintext Copies

Recovery Point Objectives and Recovery Time Objectives dictate backup frequency and restoration speed, never dumping raw keys wherever convenient. Improve RTO via **HSM replicas, pre-approved quorums, multi-region KMS, or wrapped key recovery** while preserving separation of duties.

### 8.2. Do Not Back Up Every Key "to Lower RTO"

If a key regenerates safely without protecting stored data, backups are often unnecessary. Ephemeral session keys or single-session keys regenerate upon reconnect; keeping backups increases risk without meaningfully improving recovery.

## 9. Backup Decision Policy: Retain, Regenerate, or Do Not Back Up

Avoid one policy across all key types. Classify by **purpose, exportability, data dependencies, recovery objectives, compromise state, and retention**.

| Condition | Suggested Decision | Rationale |
|---|---|---|
| Key active and loss severely disrupts service | Maintain approved recovery mechanism | Meets availability |
| Key stopped encrypting yet ciphertext needs Decrypt | Keep recovery path for recipient-use | Historical data still depends on it |
| Key replaced and all data/backups migrated, verified | Open destruction review; create no new backups | Recovery purpose ended |
| Ephemeral, regenerable key protecting no stored data | Do not back up | Safer and lower-risk to regenerate |
| Key confirmed compromised | Create no operational backups for reactivation | Prevents reviving exposed secrets |
| Signing key purpose ended yet public verify needed | Keep public key/cert evidence; private backup only on explicit need | Verify needs no private key |
| Key under legal hold or retention dependency | Retain per policy, scope rights and duration | Preservation duties remain active |
| Inventory/evidence incomplete | Do not conclude unneeded; open review | Prevents wiping active dependencies |

### 9.1. Explicit Decision States

A key registry may track states such as:

- **BACKUP_REQUIRED:** recovery objective and dependencies identified.
- **PROTECTED_RECOVERY_CONFIGURED:** provider/HSM/escrow recovery configured and verified.
- **NO_NEW_BACKUP:** create no more copies; current key may still operate.
- **RETAIN_EXISTING_FOR_ARCHIVE:** retain recovery copy strictly for historical Decrypt/Verify.
- **DESTRUCTION_REVIEW:** dependencies/retention appear finished, awaiting approval.
- **COMPROMISED_ISOLATED:** barred from operational restore; forensic evidence preserved per incident policy.
- **DESTROYED_VERIFIED:** material and scoped recovery copies processed with evidence.

These states are illustrative; organizations must align semantics with KMS/HSM and inventory systems.

### 9.2. Never Treat "Backup Exists" as Sufficient Status

You must know **where backups reside, what they contain, who can restore them, which keys they depend on, when restoration last succeeded, and when destruction is due**. An unopenable backup file or one lacking authorized recovery roles is unreliable DR.

## 10. Designing Secure Key Backups

When recovery is genuinely needed, protect copies **at least as strictly as—or stricter than—active production systems**.

### 10.1. Foundational Requirements

- **Encryption at rest:** backup material protected via appropriate wrapping/backup mechanisms.
- **Independent trust boundary:** backup protection keys never loop back to the very key being backed up.
- **Access isolation:** accessible solely to approved recovery principals.
- **Separation of duties:** creators, holders, approvers, and auditors hold distinct accountability.
- **Dual control/quorum:** enforced on master keys, CA keys, or wide-blast-radius recovery material.
- **Immutable/append-only auditing:** log backups, restores, accesses, and destructions.
- **Geographic separation:** keep DR recovery copies across failure domains without gratuitous duplication.
- **Integrity verification:** detect tampered or incomplete backups.
- **Retention/deletion policies:** define expiry triggers and deletion mechanics.
- **Restore exercises:** prove workflows actually function rather than trusting file existence.

### 10.2. Avoiding Circular Dependencies When Wrapping Backups

~~~text
KEK-A protects DEK-A
Backup of KEK-A is encrypted solely under KEK-A itself
KEK-A lost -> impossible to decrypt KEK-A's backup
~~~

Recovery designs need **independent root/recovery keys or HSM/provider backup mechanisms** able to recover without needing the lost key. Document wrapping relationships in dependency graphs, verify acyclicity, and rehearse.

### 10.3. Never Export Raw Keys Merely for Backup Convenience

If providers offer HSM backups, multi-region replicas, or key recovery ceremonies, prefer them. Where policy permits exports, require justification, independent wrapping targets, access controls, custody, auditing, and destruction plans. **Exportable backups sharply widen blast radius** if media is lost.

## 11. KMS and HSM: Never Assume Identical Backup Semantics

Managed KMS, cloud HSM, on-premises HSM, and software key vaults differ in **material storage, replication, export, deletion, and disaster recovery**. Policies must never assume all providers auto-back up key material or restore identically.

### 11.1. What to Verify From Providers

| Attribute | Question |
|---|---|
| **Material durability** | Across which domains does the provider guarantee durable storage? |
| **Regional scope** | Are keys single-region or multi-region/replica-capable? |
| **Key replication** | Do replicas hold identical material or distinct material? |
| **Exportability** | Can raw keys export; under what conditions and permissions? |
| **Backup/restore** | Are backups automatic or manual; who can restore? |
| **Deletion** | How do disable, pending deletion, and destroyed differ? |
| **Recovery identity** | Which principals/quorums are required to recover? |
| **Audit coverage** | Are backups, restores, exports, and policy changes logged? |
| **Failure domains** | How do provider outages, account suspensions, or region losses impact keys? |
| **Portability** | Can keys restore to alternate devices/providers, under which standards? |

### 11.2. KMS Key Resources and Raw Material Are Not the Same

Backing up key resource configs, aliases, policies, or grants **does not back up raw key material**. Conversely, having material backups while missing policies/permissions, context, key versions, or app metadata can leave applications unable to use keys.

### 11.3. Multi-Region Is Not Automatically an Independent Backup

Replicas may share control planes, accounts, billing, admin identities, or provider failure domains. Assess **independence of failures, permissions, and recovery** rather than counting regions.

### 11.4. HSM Backups Require Quorum Control

HSM backup/restore may demand backup domains, operator cards, M-of-N shares, secure transport, or compatible hardware. Re-verify quorum whenever custodians resign; never let dwindling share counts break recoverability.

## 12. Envelope Encryption: Storing Wrapped DEKs Properly

In envelope encryption, **DEKs** encrypt data and **KEKs** protect DEKs. Records typically store:

- Ciphertext payload.
- Nonce/IV and AEAD authentication tag.
- AAD schema/context needed for authentication.
- Encrypted/wrapped DEK.
- KEK reference and material/version metadata.
- Algorithm/format version and object/tenant identity.

~~~mermaid
flowchart TD
    P["Plaintext"] --> E["AEAD Encrypt"]
    D["DEK"] --> E
    E --> C["Ciphertext + nonce + tag"]
    D --> W["Wrap DEK"]
    K["KEK in KMS/HSM"] --> W
    W --> X["Encrypted DEK"]
    C --> R["Backup record"]
    X --> R
    M["AAD + keyRef + version + format metadata"] --> R
~~~

### 12.1. Back Up Ciphertext and Encrypted DEKs from the Same Revision

Never save ciphertext from a new revision paired with an encrypted DEK from an old revision. Use **immutable record versions, manifests, or transactions/CAS** so payloads, nonces, tags, AAD, wrapped DEKs, and key metadata stay synchronized.

### 12.2. KEK Recovery Is a Dependency of Encrypted DEKs

Wrapped DEKs hold zero recovery value without surviving KEKs/material or provider unwrap mechanisms. Key inventories must link **KEKs → encrypted DEKs → objects → backups/archives**.

### 12.3. Avoid Plaintext DEK Backups When Wrapped DEKs Meet Recovery Objectives

When encrypted DEKs sit beside ciphertext and KMS/HSM offers reliable recovery paths, adding plaintext DEK backups raises risk needlessly. Exceptions demand threat models, approvals, and explicit retention caps.

### 12.4. Rewrap Does Not Replace Dependency Backups

Upon KEK rotation, DEKs can rewrap under the new KEK; before retiring old KEKs, verify **every encrypted DEK version, snapshot, and archive** is migrated or retains an approved recovery path.

## 13. Offline Backups, Immutable Storage, and Split Knowledge

High-blast-radius material like root CAs, recovery masters, or HSM backup domains require offline/quorum backup mechanisms. This prevents attackers controlling production from wiping recovery copies too.

### 13.1. Control Layers

- **Offline/isolated storage:** disconnected from continuous production mounts.
- **Immutable retention:** blocks unauthorized tampering/deletion during approved windows.
- **Encryption/wrapping:** backups protected by independent recovery roots.
- **M-of-N custody:** threshold-distributed shares/credentials.
- **Geographic separation:** prevents one disaster wiping both production and backups.
- **Access ceremonies:** restoration requires requests, approvals, operators, and auditing.
- **Periodic inventories:** audit copies, owners, locations, and statuses.
- **Controlled destruction:** destroy copies and media per policy upon retention expiry.

### 13.2. Offline Does Not Equal Absolute Safety

Offline media can be stolen, misplaced, degraded, copied, or opened by misauthorized holders. Enforce encryption, tamper evidence, custody logs, physical inventories, and restorable checks.

### 13.3. Immutability Needs Time Bounds Too

Immutable backups resist ransomware/illicit deletion yet can lock expired or compromised keys. Designs need **time-bounded retention locks, approved legal holds, and post-lock destruction workflows**.

### 13.4. Split Knowledge and Dual Control

Never let one individual hold everything needed to restore wide-blast-radius root secrets. Yet thresholds must not live solely on paper: verify share independence, quorum, custodian turnover, and realistic recovery drills.

## 14. Key Backup Retention Must Tie to Data Retention

Key backups must generally survive at least while data needs Decrypt/Verify and recovery duties apply. Yet keys need not outlive organizational needs indefinitely.

### 14.1. Retention Matrix

| Data/Key | Factors Driving Retention |
|---|---|
| Encrypted database backups | Backup retention, restore windows, legal holds |
| Invoice/contract archives | Statutory retention and integrity verification duties |
| Per-object DEKs | Object retention and all backup/version copies |
| KEKs wrapping DEKs | Dependent encrypted DEK sets and DR retention |
| Private signing keys | New signing/continuity needs; separate public verification evidence |
| HMAC secrets | Peer/consumer acceptance windows and operational needs |
| Root CA keys | Issuance/certification windows and recovery policies |
| Ephemeral session keys | Typically end with sessions; keep no post-session backups |

### 14.2. Data Retention and Key Retention Are Not Always Identical

Once data is fully re-encrypted under a new key and older backups expire/delete, old keys may qualify for destruction earlier than new data's retention. Conversely, while old archives survive, historical keys may remain needed even after apps stop encrypting with them.

### 14.3. Reflect Legal Holds in Inventories

Keys may be retained for litigation or investigations. Legal holds require **owners, scopes, approvals, review dates, and release criteria** rather than becoming unaccountable indefinite exceptions.

### 14.4. Backups Do Not Substitute for Retention Policies

Keeping keys forever to recover deleted data can clash with data deletion mandates. Specify explicitly which data persists, which keys persist, and when both terminate.

## 15. Backups and Key Compromise: Never Restore Exposed Secrets

Backups handle material loss/corruption, whereas restoring copies of compromised keys **reactivates the same vulnerability**.

### 15.1. Distinguishing Loss from Compromise

| Scenario | Recovery Goal |
|---|---|
| HSM fails, key unexposed | Restore identical material from protected backup if policy allows |
| Region outage, key remains trusted | Fail over/restore via provider recovery mechanisms |
| Raw DEK exposed | Never restore old DEK for reuse; rotate DEK and assess re-encryption |
| KEK exposed | Never reactivate old KEK; generate new KEK, assess wrapped DEKs |
| Private signing key copied | Never restore to Sign; mint fresh key pair and update trust |
| HMAC secret exposed | Never re-provision old secret to peers; rotate secret |
| Recovery share compromised | Reconstitute/re-share or rekey per scheme; handle old share |

### 15.2. Forensic Backups Differ from Operational Backups

Incidents may require preserving **evidence of compromised material** for investigation. Keep forensic copies isolated, tightly restricted, explicitly labeled, and barred from operational recovery. Evidence retention must follow legal/security policies.

### 15.3. Never Restore Old Backups Without Checking Creation Time

A backup may post-date an attacker's initial intrusion. Restoring it can bring back compromised keys, credentials, policies, or persistence. Identify clean recovery points and rebuild control planes when needed.

### 15.4. Restores Can Resurrect Stale Privileges

Backups of IAM configs, KMS grants, secret manager policies, and CI/CD manifests may harbor revoked rights. Never restore those privileges verbatim alongside data; **reconcile current policies and deny lists** prior to starting workloads.

## 16. Dependency Clearance Workflow Before Stopping Backups

A clearance workflow can cover:

1. Identify **key material identity/version** and lifecycle state.
2. List all producers/consumers and permitted operations.
3. Query ciphertexts, encrypted DEKs, archives, snapshots, replicas, and backup catalogs.
4. Map keys to data owners, tenants, retention, and legal holds.
5. Verify re-encryption/rewrap migrations completed via read-after-write and restore tests.
6. Check offline consumers, partners, batch jobs, and DR sites.
7. Check recovery shares, HSM replicas, provider-managed backups, and media copies.
8. Evaluate regenerability or alternate recovery sources if dropping backups.
9. Issue decision: **NO_NEW_BACKUP / RETAIN / DESTRUCTION_REVIEW**.
10. Obtain independent approval, save evidence, and schedule review/destruction dates.

### 16.1. Search by Material Identity

Aliases rename or shift to new material versions. Map aliases, provider key IDs, material versions/fingerprints (where supported), wrapped DEK metadata, and import provenance. Never rely solely on key names in app configs.

### 16.2. Search Beyond Live Online Data

Often overlooked sources: object versioning, database PITR, snapshots, offline tapes, developer exports, partner copies, staging, analytics lakes, DLQs, test fixtures, and legal archives.

### 16.3. Decisions Not to Back Up Need Accountable Owners

Key/data owners confirm dependencies; security/key custodians assess material exposure; backup/DR owners confirm recovery paths; independent approvers authorize destruction if applicable. Never let automated scripts infer from key age alone to delete backups.

## 17. Restore Tests: Proving Backups Actually Work

Untested backups are merely **assumptions about recoverability**. Checking file existence or matching checksums does not prove apps can recover data with keys.

### 17.1. What to Test

- Restore real backup ciphertext and metadata inside an isolated environment.
- Resolve exact key IDs/material versions without relying on mutable aliases.
- Unwrap encrypted DEKs using approved KMS/HSM recovery identities.
- AEAD Decrypt/Verify with exact nonces, tags, and AAD.
- Verify historical signatures against point-in-time public keys/certificate chains.
- Test tenant/object authorization to block out-of-scope restoration.
- Measure RTO/RPO and document operator/quorum steps.
- Verify audit events, custody, and zero plaintext key leakage in output.
- Confirm app reader/algorithm compatibility.
- Rehearse with primary region/KMS endpoints offline if DR objectives require.

### 17.2. Test Frequency

Cadence scales with criticality, retention, provider changes, rotation schedules, and DR requirements. Keys guarding multi-year financial data demand different cadence than ephemeral keys. **After KEK changes, HSM swaps, quorum updates, or backup migrations**, run appropriate tests before retiring old recovery paths.

### 17.3. Restore Tests Must Not Leak Keys

Use dedicated recovery roles, isolated environments, non-sensitive synthetic samples where feasible, and log outcomes/metadata only. Never dump raw DEKs/KEKs for visual inspection.

### 17.4. Restore Tests Also Audit Dependency Graphs

If restoration works only when one specific operator logs in or one legacy alias lingers, that flags unmanaged dependencies. Document manual steps and eliminate single-person dependencies.

## 18. Backup Destruction and Crypto-Shredding When Keys Are Unneeded

Once valid recovery goals expire, address **key material, backup copies, wrapped copies, replicas, shares, and metadata enabling restores** per policy.

### 18.1. Copies to Account For

- Vault/escrow backup exports.
- HSM backup media and replicas.
- Recovery shares, smartcards, operator credentials.
- Snapshots/VM images/backup catalogs caching plaintext secrets.
- Encrypted key blobs still unwrappable by other keys.
- Secret manager versions and caches/replication.
- Offline tapes, archives, DR sites, and partner copies.
- Forensic copies carrying separate legal holds or retention.

### 18.2. Never Confuse Deleting Metadata with Deleting Keys

Deleting aliases or key records may remove only references. Obtain provider/HSM confirmation of material destruction, verify replica/recovery semantics, and save evidence. If backup media is immutable, wait out retention locks or apply approved crypto-shredding workflows.

### 18.3. Conditional Crypto-Shredding

Crypto-shredding relies on destroying all material/recovery paths capable of decrypting data. If raw key copies sit outside your control boundary, you cannot claim ciphertext is undecryptable simply because KMS shows Destroyed.

### 18.4. Critical Key Destruction Requires Dual Control

For shared KEKs, root CAs, or recovery masters, destruction demands dependency clearance, independent approvals, provider readbacks, and evidence. Never let the same actor create backups and unilaterally approve destroying them.

### 18.5. Never Recreate Keys from Old Snapshots Post-Destruction

Restoring legacy backup catalogs or DR snapshots post-destruction can accidentally resurrect retired key material. Maintain **tombstones/deny lists, version floors, or restore reconciliation** to strip destroyed/compromised material after every restore.

## 19. Key Inventories and Backup Registries

Organizations cannot decide which backups remain needed without knowing **which keys exist, what data they guard, where copies live, and who owns them**.

| Attribute | Content |
|---|---|
| **Key identity** | Provider key ID, material version, alias mapping, provenance |
| **Purpose/type** | DEK, KEK, signing, HMAC, CA, recovery, ephemeral |
| **Owner/custodian** | Data owner, key owner, recovery custodian, approver |
| **Algorithm/usage** | Algorithm, key size, Encrypt/Decrypt/Sign/Verify/Wrap permissions |
| **Lifecycle state** | Active, decrypt-only, retired, revoked, pending destruction, destroyed |
| **Dependencies** | Ciphertexts, wrapped DEKs, archives, certificates, child keys |
| **Backup locations** | KMS/HSM replicas, escrow, offline media, backup IDs |
| **Backup form** | Wrapped material, HSM backups, shares, provider recovery |
| **Recovery objective** | RPO/RTO, datasets/services covered |
| **Retention/holds** | Expiry, legal holds, review dates, destruction eligibility |
| **Access controls** | Recovery principals, quorum, SoD, audit references |
| **Last restore test** | Date, outcome, scope, evidence, unresolved gaps |
| **Compromise status** | Trusted, suspected, confirmed, isolated |
| **Destruction evidence** | Provider results, media sanitization, replica/escrow clearance |

### 19.1. Never Store Plaintext Keys in Inventories

Inventories store **metadata and references** only. Never paste raw DEKs/KEKs/private keys, HMAC secrets, passwords, or recovery shares into spreadsheets/CMDBs for "ease of management".

### 19.2. Backup Catalogs Must Track Key Dependencies

Backup systems need metadata mapping which ciphertexts need which key versions, which encrypted DEKs need which KEKs, and which recovery workflows apply. Without data-to-key linkage, retention expiry and restoration both break.

### 19.3. Sync State After Rotation and Destruction

Upon rotation/rewrap/re-encryption, update registries with new material versions and remaining legacy dependencies. Upon destruction, record confirmed provider statuses and block snapshot restores from reviving old material.

## 20. Operational Lifecycle: From Backup Creation to Retirement

### 20.1. Approving a New Backup

1. Record recovery objectives, data owner, key owner, and retention.
2. Prove keys cannot regenerate or regeneration fails RTO/RPO.
3. Choose suitable KMS/HSM/escrow mechanisms, avoiding unnecessary plaintext exports.
4. Define independent root wrapping/recovery and quorum.
5. Provision recovery identities under least privilege.
6. Record backup locations, versions, material identities, and custody.
7. Run restore testing in a controlled environment.
8. Set review dates and destruction conditions at creation time.

### 20.2. Periodic Backup Reviews

- Does the key still serve new Encrypt/Sign or only historical Decrypt/Verify?
- Which data/backups still depend on it?
- Did the latest recovery test pass?
- Have any custodians or principals changed?
- Do uninventoried copies or obsolete backup locations exist?
- Was the key rotated, revoked, compromised, or did provider semantics change?
- Are retention/legal holds still active?
- Can copy counts drop while still meeting recovery objectives?

### 20.3. Retiring Backups

1. Halt new backup jobs for that exact material version.
2. Confirm all consumer/data dependencies and retention.
3. Inspect archives, replicas, offline media, and recovery shares.
4. If needed, migrate data onto new keys and restore-test.
5. Open destruction reviews with independent approvals.
6. Destroy copies per policy/provider and collect evidence.
7. Update registries, deny lists, and backup catalogs.
8. Test that restoring old snapshots never revives destroyed keys.
9. Monitor old-key usage and exceptions until closure.

### 20.4. Never Delete Backups Under Legal Hold

Verify legal holds or preservation duties with authoritative owners. If key backups must remain to read held data, bound access rights and purposes; once holds release, route to destruction review instead of auto-extending forever.

## 21. Java 17: Planner Evaluating Key Backup Retention Needs

The example below is a pure **decision planner**. It classifies whether to create recovery backups, retain existing copies, stop making new copies, or open destruction reviews. Code **never calls KMS/HSM, deletes keys, or executes real backups**.

Principles demonstrated:

- Keys still needed for Decrypt/Verify or with dependent data keep recovery paths.
- Compromised keys never restore operationally from old backups.
- Destroyed keys create no new backups.
- Unexpired retention or legal holds block destruction eligibility.
- Configured and tested recovery avoids redundant duplicate backups.
- Destructive decisions always require independent review/approvals.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class KeyBackupPlanner {
    public enum Lifecycle {
        ACTIVE,
        DECRYPT_ONLY,
        VERIFY_ONLY,
        RETIRED,
        REVOKED,
        DESTROYED
    }

    public enum Action {
        CREATE_PROTECTED_RECOVERY_BACKUP,
        VERIFY_EXISTING_RECOVERY,
        RESTORE_TEST_REQUIRED,
        RETAIN_FOR_HISTORICAL_DATA,
        DO_NOT_CREATE_NEW_BACKUP,
        DO_NOT_RESTORE_COMPROMISED_KEY,
        ISOLATE_FORENSIC_EVIDENCE,
        DESTRUCTION_REVIEW,
        BLOCK_DESTRUCTION,
        REQUIRE_INDEPENDENT_APPROVAL
    }

    public record KeyRecord(
        String keyId,
        Lifecycle lifecycle,
        boolean requiredForDecrypt,
        boolean requiredForVerify,
        boolean dependentCiphertextExists,
        boolean legalHold,
        boolean retentionExpired,
        boolean compromised,
        boolean recoveryRequired,
        boolean protectedRecoveryConfigured,
        boolean restoreTestPassed
    ) {}

    public record Plan(
        String keyId,
        Set<Action> actions
    ) {}

    public static Plan evaluate(KeyRecord key) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(key.keyId());
        Objects.requireNonNull(key.lifecycle());

        if (key.keyId().isBlank()) {
            throw new IllegalArgumentException("Missing key ID");
        }

        EnumSet<Action> actions = EnumSet.noneOf(Action.class);

        if (key.lifecycle() == Lifecycle.DESTROYED) {
            actions.add(Action.DO_NOT_CREATE_NEW_BACKUP);
            return new Plan(key.keyId(), Set.copyOf(actions));
        }

        if (key.compromised()) {
            actions.add(Action.DO_NOT_RESTORE_COMPROMISED_KEY);
            actions.add(Action.DO_NOT_CREATE_NEW_BACKUP);
            actions.add(Action.ISOLATE_FORENSIC_EVIDENCE);
            actions.add(Action.REQUIRE_INDEPENDENT_APPROVAL);
            if (key.requiredForDecrypt() || key.requiredForVerify()
                    || key.dependentCiphertextExists()
                    || key.legalHold() || !key.retentionExpired()) {
                actions.add(Action.BLOCK_DESTRUCTION);
            }
            return new Plan(key.keyId(), Set.copyOf(actions));
        }

        boolean historicalDependency =
            key.requiredForDecrypt()
            || key.requiredForVerify()
            || key.dependentCiphertextExists();

        boolean retentionBlocked =
            !key.retentionExpired() || key.legalHold();

        boolean activePurpose = key.lifecycle() == Lifecycle.ACTIVE;

        if (historicalDependency) {
            actions.add(Action.RETAIN_FOR_HISTORICAL_DATA);
        }

        if (key.recoveryRequired()) {
            if (key.protectedRecoveryConfigured()) {
                actions.add(Action.VERIFY_EXISTING_RECOVERY);
                actions.add(Action.DO_NOT_CREATE_NEW_BACKUP);
                if (!key.restoreTestPassed()) {
                    actions.add(Action.RESTORE_TEST_REQUIRED);
                }
            } else {
                actions.add(Action.CREATE_PROTECTED_RECOVERY_BACKUP);
            }
        } else {
            actions.add(Action.DO_NOT_CREATE_NEW_BACKUP);
        }

        if (activePurpose || retentionBlocked || historicalDependency) {
            actions.add(Action.BLOCK_DESTRUCTION);
        } else {
            actions.add(Action.DESTRUCTION_REVIEW);
            actions.add(Action.REQUIRE_INDEPENDENT_APPROVAL);
        }

        return new Plan(key.keyId(), Set.copyOf(actions));
    }

    public static void main(String[] args) {
        KeyRecord archiveKey = new KeyRecord(
            "archive-dek-v4",
            Lifecycle.DECRYPT_ONLY,
            true,
            false,
            true,
            false,
            false,
            false,
            true,
            true,
            true
        );

        Plan plan = evaluate(archiveKey);
        System.out.println(plan.keyId());
        System.out.println(plan.actions());
        // Print metadata/actions only; never print key bytes.
    }
}
~~~

### 21.1. Reading Planner Outputs

- **CREATE_PROTECTED_RECOVERY_BACKUP:** recovery objective exists without configured recovery mechanisms.
- **VERIFY_EXISTING_RECOVERY:** recovery mechanisms exist; verify usability without spawning extra copies.
- **RESTORE_TEST_REQUIRED:** recovery configured yet lacks passing restore test evidence.
- **RETAIN_FOR_HISTORICAL_DATA:** Decrypt/Verify or ciphertext dependencies remain.
- **DO_NOT_CREATE_NEW_BACKUP:** no justification for new copies, or key destroyed/compromised.
- **DO_NOT_RESTORE_COMPROMISED_KEY:** never reintroduce exposed material to production.
- **DESTRUCTION_REVIEW:** eligible for destruction evaluation—not yet permission to delete.
- **BLOCK_DESTRUCTION:** legal holds, retention, or dependencies remain.

### 21.2. Example Limitations

The planner relies solely on passed inputs; it cannot prove inventory completeness, understand provider-specific backup semantics, or spot out-of-band raw key copies. Production requires trusted inventories, approval workflows, auditing, provider readbacks, restore evidence, and explicit unknown handling. **Never treat missing dependency booleans as false implying zero dependencies**; maintain a distinct UNKNOWN state in real systems.

### 21.3. Why Doesn't the Planner Delete Backups Directly?

Key backups may be the sole recovery path for archives or DR. Destruction requires inspecting dependency graphs, legal holds, retention, restores, and provider semantics. Sample code emits review actions only; separate executors enforce least privilege and dual control.

## 22. Backup and Destruction State Workflow

A workflow can separate **backup requests, recovery configuration, restore verification, halting new copies, and copy destruction**.

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED: Key material registered
    INVENTORIED --> NEED_ASSESSED: Recovery objective reviewed
    NEED_ASSESSED --> BACKUP_APPROVED: Backup is justified
    NEED_ASSESSED --> NO_NEW_BACKUP: No recovery need
    BACKUP_APPROVED --> RECOVERY_CONFIGURED: KMS/HSM/escrow configured
    RECOVERY_CONFIGURED --> RESTORE_VERIFIED: Restore test passed
    RESTORE_VERIFIED --> RETAINED: Retention/review active
    RETAINED --> DEPENDENCY_REVIEW: Key retired or data migrated
    DEPENDENCY_REVIEW --> RETAINED: Dependency remains
    DEPENDENCY_REVIEW --> DESTRUCTION_APPROVED: Dependencies cleared
    DESTRUCTION_APPROVED --> DESTROYED_VERIFIED: Provider/media evidence
    NO_NEW_BACKUP --> DEPENDENCY_REVIEW
    DESTROYED_VERIFIED --> [*]
~~~

### 22.1. States Must Carry Concrete Meaning

- **INVENTORIED:** material, owner, purpose, and dependencies registered.
- **NEED_ASSESSED:** recovery objectives and retention evaluated.
- **BACKUP_APPROVED:** valid purpose and approvals obtained.
- **RECOVERY_CONFIGURED:** provider/HSM/escrow mechanisms configured.
- **RESTORE_VERIFIED:** restore testing passed with evidence.
- **RETAINED:** copies held within approved retention/holds.
- **NO_NEW_BACKUP:** create no new copies; key may still operate.
- **DEPENDENCY_REVIEW:** verifying all data/consumer/backup dependencies finished.
- **DESTRUCTION_APPROVED:** owners/approvers authorized destruction.
- **DESTROYED_VERIFIED:** provider/media evidence confirms scoped material processed.

### 22.2. Idempotency and Asynchronous States

Backup jobs, provider APIs, and deletion workflows may time out or retry. Track **backup IDs, key material versions, operation IDs, and state revisions**; read back state prior to retrying. Never treat timeouts as license to mint endless duplicate copies, nor treat HTTP success as confirmed provider destruction.

### 22.3. Restores Must Respect Tombstones

If a key was destroyed/compromised, restoring legacy snapshots must never resurrect it as active. Keep **deny lists/tombstones/version floors** outside rollback-prone snapshots; enforce before workloads receive keys.

## 23. Auditing and Backup Lifecycle Evidence

Every backup/no-backup decision must be explainable later.

### 23.1. Illustrative Audit Record

~~~json
{
  "changeId": "key-backup-review-042",
  "keyRef": "archive-dek-v4",
  "materialVersion": "v4",
  "decision": "RETAIN_EXISTING_FOR_ARCHIVE",
  "reason": "HISTORICAL_CIPHERTEXT_DEPENDENCY",
  "dataScope": "billing-archive-2024",
  "recoveryMethod": "KMS_UNWRAP_VIA_APPROVED_ROLE",
  "approvedBy": "key-owner-17",
  "verifiedBy": "dr-auditor-03",
  "lastRestoreTest": "2026-10-12T09:30:00Z",
  "reviewAt": "2027-04-12T00:00:00Z"
}
~~~

Illustrative schema only, not a standard KMS provider format. Never put plaintext keys, recovery shares, bearer tokens, or sensitive business data into audits.

### 23.2. Evidence to Retain

- Key inventories/material versions and owners.
- Recovery objectives, data dependencies, and retention/holds.
- Backup mechanisms, locations, access policies, and custody.
- Approvals and separation of duties.
- Restore test results, RTO/RPO, and manual steps.
- Provider states, backup/replica identifiers, and audit references.
- Dependency clearance, destruction requests, and provider confirmations.
- Residual risks, evidence gaps, and next review dates.

### 23.3. Audits Must Not Hold the Secrets Being Protected

Audits record **references, operations, actors, outcomes, and evidence IDs**. Logging raw keys to "prove the right key" turns audit storage into a high-risk secondary secret vault.

## 24. Case Studies

### 24.1. Case A — Retired DEK With Active Archive Retention

A billing system transitions from DEK-A to DEK-B. Live data uses DEK-B, while legacy invoice snapshots and archives retain ciphertext encrypted under DEK-A.

**Right Decisions:**

1. Create no new plaintext DEK-A backups when encrypted DEKs and KEK recovery paths satisfy policy.
2. Keep required recovery paths for DEK-A while archives still depend on it.
3. Set DEK-A to decrypt-only, blocking new Encrypt operations.
4. Restore-test a sample archive from real backups.
5. Track retention, legal holds, and surviving archive copies.
6. Once archives expire or re-encrypt/migrate and pass verification, open destruction review.

**Lesson:** Keys no longer encrypting new data can still be needed for historical Decryption; stopping new backups does not mean deleting needed recovery paths.

### 24.2. Case B — Ephemeral Session Key Backed Up in VM Image

A team packages VM images containing process memory snapshots and temporary session key configs. The key served a finished connection session yet the image stays archived long-term.

**Risks:**

- Purpose-expired secrets linger inside images.
- Anyone reading images extracts keys/session states.
- Restoring images reuses stale credentials or unsafe states.

**Remediation:**

1. Stop baking memory/unneeded secrets into images.
2. Rebuild clean images generating fresh session keys at workload startup.
3. Audit image copies, registries, snapshots, and access logs.
4. Destroy secret-tainted images per retention/policy after verifying dependencies.
5. Add checks stripping secrets, tokens, and volatile keys from golden images.

**Lesson:** Ephemeral keys should regenerate per session; backing them up simply prolongs exposure.

### 24.3. Case C — KEK Has Recovery Backup Never Tested for Restore

An enterprise holds offline HSM backups for years. Custodians changed, legacy HSM models hit end-of-support, and zero restore drills ever ran.

**Risks:**

- Backups exist without compatible hardware/quorum.
- Recovery shares may be missing or holders departed.
- Archived encrypted DEKs fail to Unwrap during disasters.

**Remediation:**

1. Inventory backup domains, media, shares, operator credentials, and device compatibility.
2. Designate custodians, verify thresholds/quorums, and dual control.
3. Run restore exercises in lab/DR per policy.
4. If unrestorable, plan migrations/recovery while active keys still operate.
5. Retire old recovery paths only after replacements pass testing.
6. Set test and review schedules when creating backups.

**Lesson:** Backups lacking restore evidence do not guarantee availability.

### 24.4. Case D — Compromised Key Restored From Old Backup

A signing key leaked; the organization generated a fresh key pair and updated verifiers. Later, a DR restore rolled back an old VM snapshot containing the old private key and old signer config.

**Remediation:**

1. Maintain tombstones/deny lists for old key material and old key IDs.
2. Apply current policy post-restore before permitting signers to run.
3. Revoke old Sign rights and inspect verifier trust.
4. Purge old private material from images/snapshots per incident policy and retention.
5. Test DR restores confirm old signing keys stay inactive.
6. Retain historical public verification evidence separately as needed.

**Lesson:** Recovery can inadvertently restore compromise if snapshots are not reconciled against current security states.

## 25. Backup and Recovery Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Active key with approved recovery objective | Recovery mechanism configured and restore-tested |
| Ephemeral key post-session | No new operational backups created |
| Retired DEK with remaining archives | Recovery path retained for historical Decryption |
| DEK data and backups fully re-encrypted | Dependency review clears before destruction |
| KEK still wraps encrypted DEKs in snapshots | KEK backups/recovery paths retained |
| KEK alias changes while material stays same | Inventory keeps mapping without treating as new key |
| New KEK rewrapped live data yet old archives unmigrated | Old recovery dependencies remain tracked |
| Private signing key purpose ended | Public verification archive handled separately; private backup per continuity need |
| Private signing key compromised | Old operational copies blocked from restore |
| Public certificate needed for historical Verify | Public evidence stored per retention |
| HMAC secret rotated, consumers still accept old | Hold removing recovery material until cutover, with hard cutoff |
| Old HMAC secret compromised | Old secret blocked from re-provisioning as active |
| KMS config backup lacks key material | Config backup never counted as key backup |
| Provider-managed KMS uses replication | Scope/failure domains verified; never assumed independent backup |
| HSM backup media lacks quorum | Restore test fails; remediation opened |
| Recovery share holder departs | Quorum/custody updated and rehearsed |
| Backup wrapping key depends on backed-up key itself | Dependency cycle caught and redesigned |
| Plaintext DEK included in database dump | Security validation fails |
| Immutable backup holds compromised key | Evidence isolated; barred from operational restore |
| Active legal hold | Destruction blocked with owner/review date |
| Retention expired yet archive copies linger | Dependency scan uncovers all copies prior to clearance |
| Zero dependencies found due to incomplete inventory | Marked UNKNOWN; never inferred NO_DEPENDENCY |
| Restore ciphertext from backup | Decrypt/Verify succeeds with exact key version/AAD |
| Wrong key alias resolved after rename | Version pinning/provider ID catches mismatch |
| Restore test checks checksums only | Rejected as incomplete end-to-end recovery test |
| Single admin holds restore role | SoD/single-person dependency logged and fixed |
| Tampered backup | Integrity check catches and blocks corrupt restore |
| Uninventoried backup copy discovered | Incident/remediation opened; destruction not marked complete |
| Backup retention lock active | Wait for policy/legal clearance before deleting |
| Key destroyed yet old snapshots remain | Tombstones/deny lists block resurrecting key as active |
| DR restore brings back revoked credentials | Reconcile current policies before starting workloads |
| Duplicate backup jobs | Idempotency prevents redundant duplicate copies |
| Provider API timeout during backup | Readback/reconcile before retrying |
| Provider API returns ScheduleDeletion | Never report Destroyed lacking confirmation |
| Destruction request lacks approval | Workflow denies |
| Forensic backup of compromised key | Isolated, labeled, access-logged; barred from operational restore |
| Root CA key backup | Offline custody/quorum and restore ceremonies tested |
| RPO/RTO changes | Re-evaluate recovery mechanisms and copy counts |
| Key rotation finishes | Inventories, backup catalogs, and dependency versions synced |
| Zero recovery objectives remain | Stop new backups; open destruction review per policy |

### 25.1. Positive and Negative Tests

**Positive tests** confirm authorized personnel recover exact data, exact tenants, and exact key versions within approved RTO/RPO.

**Negative tests** confirm unauthorized principals cannot read backups, restore keys, extract recovery shares, alter audits, or return destroyed/compromised material to service.

Never use raw production keys in tests or log secrets. Use test keys, non-sensitive data, canary recovery identities, and approved environments.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Backing up all keys by default | Inflates attack surface and retention | Justify recovery objectives per key |
| Backing up zero keys to reduce risk | Loses historical data recoverability | Keep controlled recovery paths for dependencies |
| Deleting backups because keys retired | Archives become undecryptable | Separate originator-use from recipient-use |
| Keeping backups forever | Old keys unlock stale data past purpose | Retention and destruction reviews |
| Putting plaintext DEKs in DB dumps | Spreads raw secret copies | Store wrapped DEKs and protect KEKs |
| Encrypting KEK backups with that KEK itself | Unrecoverable when KEK is lost | Independent recovery roots, zero wrapping cycles |
| Treating KMS config backups as material backups | Holds policies without recoverable keys | Verify provider backup semantics |
| Treating multi-region replicas as independent backups | Shared accounts/control planes still fail together | Assess failure domains and privilege separation |
| Never restore-testing | Backups fail during real outages | Periodic drills and post-migration tests |
| Retaining private signing backups post-compromise | Reactivates signature forgery risk | Isolate forensic copies; zero operational restores |
| Rewrapping exposed DEKs and declaring safe | Attackers still hold old DEKs | Replace DEKs and evaluate re-encryption |
| Destroying KEKs while encrypted DEKs remain | Permanent data loss | Dependency graphs and restore clearance |
| Deleting aliases and calling it destruction | Material/replicas may linger | Provider confirmations and evidence |
| Failing to inventory offline tapes/exports | Stray copies survive | Inventory all media and recipients |
| One person holding shares and approving restores | Breaks separation of duties | Quorum and independent approvals |
| Immutable backups lacking expiry | Compromised keys locked forever | Time-bounded retention locks and hold reviews |
| Restoring old snapshots without policy reconciliation | Revoked credentials/keys revive | Enforce tombstones/version floors before workloads run |
| Using boolean false for unknown dependencies | Accidentally deletes sole backup | Explicit UNKNOWN state and evidence reviews |
| Checking checksums only | Does not prove Decrypt/Verify works | End-to-end restore tests |
| Skipping last-restore-test tracking | Unknown if recovery paths still function | Backup registry with dates and evidence |
| Using forensic backups in production | Reintroduces exposed secrets | Mandatory isolation and labeling |
| Ignoring legal holds | Deletes material needed for legal duties | Hold owners and clearance |
| Keeping key backups to revive deleted data | Clashes with data retention/deletion rules | Align data and key retention |
| Unowned key backups | Nobody accountable for reviews/destruction | Assign owners, custodians, approvers |
| Retrying backup jobs spawning duplicate copies | Multiplies secret copies and costs | Idempotency by key version/backup ID |

## 27. Self-Check Questions

**Q1. Does "do not back up keys that are no longer needed" mean never backing up retired keys?**

**Answer:** No. Retired keys may remain needed to Decrypt/Verify archives or historical backups. Stop backing up only after dependency and retention clearance.

**Q2. Why can backing up every key increase risk?**

**Answer:** Every copy adds places attackers can steal secrets, expands permissions/custody needing defense, and complicates revocation/destruction.

**Q3. Is an encrypted DEK a plaintext key backup?**

**Answer:** No. It is a wrapped DEK, though it still depends on KEKs or unwrap recovery mechanisms.

**Q4. Is ciphertext backup alone enough to recover data?**

**Answer:** No if missing encrypted DEKs, KEK/recovery paths, nonces/tags/AAD, and required metadata.

**Q5. Does backing up KMS aliases and policies recover raw key material?**

**Answer:** Not by default. Config/metadata backups differ from material backups or replication; verify provider semantics.

**Q6. Can a key that stopped encrypting new data still need backups?**

**Answer:** Yes. It may still be required to Decrypt/Verify historical data, archives, or snapshots within retention.

**Q7. Why avoid plaintext DEK backups when wrapped DEKs meet recovery needs?**

**Answer:** Plaintext copies create offline theft targets, whereas wrapped DEKs plus KEK recovery paths already meet the objective.

**Q8. Which keys must KEK backups remain independent from?**

**Answer:** Recovery wrapping/root mechanisms must avoid circular dependencies decryptable solely by the KEK being backed up.

**Q9. Is multi-region KMS automatically an independent backup?**

**Answer:** No. Replicas may share accounts, control planes, admins, and provider failure domains; assess independence.

**Q10. Why do HSM backups need quorum and restore testing?**

**Answer:** Missing operator cards/shares, incompatible hardware, or unmet thresholds can render backups unrestorable even when media survives.

**Q11. How do legal holds affect key backup deletion decisions?**

**Answer:** If keys are needed to read held data, block destruction or follow corresponding approvals/retention.

**Q12. Can forensic backups of compromised keys restore to production?**

**Answer:** No. Preserve them strictly inside isolated domains for investigation; never use for operational recovery.

**Q13. Why check whether backups were created before or after compromise?**

**Answer:** Post-intrusion backups may contain exposed/altered keys, credentials, or policies.

**Q14. Why must restore tests actually run Decrypt/Verify?**

**Answer:** Checksums prove only unchanged bytes; they do not prove keys, metadata, AAD, provider permissions, and app readers can recover data.

**Q15. When can destruction reviews open?**

**Answer:** Once all producers/consumers, ciphertexts/archives, backups, replicas, legal holds, and recovery windows clear with evidence and approvals.

**Q16. Is deleting a key alias crypto-shredding?**

**Answer:** No. Aliases/references vanish while key material and recovery copies can remain intact.

**Q17. Does crypto-shredding hold if attackers already copied raw keys?**

**Answer:** No. Provider destruction does not wipe copies outside your control boundary.

**Q18. Why can old snapshots revive destroyed keys?**

**Answer:** Snapshots hold legacy material/configs. Restores must enforce tombstones/deny lists and current security states before starting workloads.

**Q19. Should boolean false represent unknown key dependencies?**

**Answer:** No. Unknown must be a distinct state; missing evidence does not prove zero dependencies.

**Q20. When is a backup considered genuinely useful?**

**Answer:** When holding an approved recovery objective, proper protection, owners/custody, active retention, and passing restore test proof.

## 28. Implementation Checklist: "Do Not Back Up Keys That Are No Longer Needed"

Before creating, retaining, or deleting a key backup, confirm:

- **Purpose:** Encrypt, Decrypt, Sign, Verify, HMAC, CA, recovery, or session?
- **Material identity:** provider key ID, material version, alias mapping, and provenance explicit?
- **Dependencies:** ciphertexts, wrapped DEKs, archives, snapshots, replicas, offline media, and partners listed?
- **Recipient-use:** stopped Encrypting yet still needed for historical Decrypt/Verify?
- **Recovery objective:** RPO/RTO, service/data scope, and owner approved?
- **Regeneration:** safely regenerable or must old material persist to read data?
- **Backup form:** wrapped material, HSM backup, replica, escrow, or shares; plaintext copies avoided?
- **Root recovery:** wrapping/recovery keys independent, free of dependency cycles?
- **Provider semantics:** KMS/HSM backup, replication, export, deletion, and restore verified?
- **Access:** recovery principals, least privilege, dual control, quorum, and SoD clear?
- **Locations:** all backups, media, snapshots, exports, and replicas inventoried?
- **Retention:** expiry, review dates, legal hold owners, and destruction conditions set?
- **Restore tests:** actual Decrypt/Verify, RTO/RPO, and auditing verified?
- **Compromise:** exposed keys marked isolated and barred from operational restore?
- **Rotation:** rewrap/re-encryption updated key versions, nonces, tags, AAD, and metadata?
- **Migration:** all consumers/offline jobs/DR sites cut over or holding approved exceptions?
- **Destruction:** dependency clearance, legal holds, independent approvals, and provider evidence complete?
- **Snapshot restore:** tombstones/deny lists block destroyed/compromised material from returning?
- **Auditing:** backup/restore/decision/destruction events logged without raw secrets?
- **Ownership:** key owners, data owners, custodians, backup/DR owners, and approvers assigned?
- **Unknowns:** evidence gaps recorded explicitly rather than assumed no-dependency?
- **Closure:** registries, backup catalogs, monitoring, and next review dates updated?

## 29. Decision Tree: Should We Keep Backing Up This Key?

~~~mermaid
flowchart TD
    A["Identify key material/version"] --> B{"Key compromised?"}
    B -->|Yes| C["No operational restore; isolate forensic evidence"]
    B -->|No| D{"Still used for new Encrypt/Sign?"}
    D -->|Yes| E["Assess recovery objective and backup protection"]
    D -->|No| F{"Still needed for Decrypt/Verify or data dependencies?"}
    F -->|Yes| G["Keep recovery path needed for historical use"]
    F -->|No| H{"Retention/legal hold/DR window active?"}
    H -->|Yes| I["Retain per scope, owner, and duration"]
    H -->|No| J["Dependency clearance + independent approval"]
    J --> K["Destruction review and provider/media evidence"]
    E --> L["Restore tests + periodic reviews"]
    G --> L
    I --> L
    C --> M["New material + data/trust migration"]
~~~

This decision tree guides classification. If inputs are **unknown**, pause at review and gather evidence rather than guessing the "no dependencies left" branch. If compromised, forensic preservation or controlled migration access may still apply, yet never turn forensic copies into active recovery keys.

## 30. Conclusion

**"Do not back up keys that are no longer needed"** minimizes secret copies and limits how long key material persists. It does not mean deleting every retired key. DEKs may remain needed for archives; KEKs may still wrap encrypted DEKs; public keys may remain needed to Verify historical signatures; root CAs or recovery material may require offline quorum backups.

Sound decisions rest on **purpose, key material identity, originator/recipient-use, dependency graphs, retention/legal holds, and recovery objectives**. Truly needed backups require protection via KMS/HSM, independent wrapping, least privilege, dual control, inventories, and restore testing. Once dependencies end, halt new copies, audit all surviving copies, obtain approvals, and destroy per provider/media evidence. Once keys are compromised, never restore them into active service; separate forensic preservation from operational recovery.

Combine **key lifecycles, DEKs/KEKs, envelope encryption, KMS/HSM, backup/DR, cryptoperiods, retention, auditing, separation of duties, and crypto-shredding** to both recover legitimate data and eliminate purposeless key copies.
