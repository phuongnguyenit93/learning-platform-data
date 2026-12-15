# Backup Key Metadata: Safely Backing Up and Restoring HMAC Key Metadata

## 1. Operational Problem: Why Must Key Metadata Be Backed Up Separately?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests with HMAC using a **shared secret**. The server selects a key by key ID/version, reconstructs the **canonical request** from method, URI, signed headers, or body hash per contract, verifies the MAC, validates timestamp/nonce against replay, and builds the principal. **Authorization** runs only after authentication and relies on server-controlled permissions/policies.

A production design needs more than just secret storage; it also requires **key metadata** to answer:

- Which key ID belongs to which credential/client?
- Which secret is referenced, and which version is active?
- Is the key revoked, expired, or inside a rotation overlap?
- Which HMAC algorithms and signing protocol/canonicalization versions are permitted?
- How do time policies, tenants, scopes, and authorities apply?
- When did a change take effect, and through which administrative workflow?
- Have all replicas/regions observed the updated policy and revocation cutoff?

If the metadata table is lost or rolled back, the system may **fail to look up secrets**, reject all valid requests, apply stale authorities, or—far worse—**re-accept a revoked key** because the backup is too old. Good backups restore operational continuity **and** policy-compliant security decisions.

**Backing up key metadata** is the process of copying, protecting, verifying, and restoring data describing credential/HMAC key lifecycles while **never conflating metadata with raw secret material**.

This lesson belongs to the **Operations** chapter. The objective is operating a recoverable metadata store that supports HMAC verification, key rotation, proxies/gateways, and anti-replay without turning backups into a security bypass mechanism.

### Learning Outcomes

After this lesson, you will be able to:

1. Identify which data belongs to key metadata versus cryptographic secrets.
2. Design schemas, versioning, and lifecycle states suited for backup and restore.
3. Establish RPO/RTO, encryption, access controls, integrity, freshness, and anti-rollback guarantees.
4. Distinguish consistent snapshots, incremental backups, WAL/CDC, and credential lifecycle journals.
5. Design restores that **never resurrect revoked keys** or enforce stale policies.
6. Verify secret references against secret manager/KMS without exporting raw keys.
7. Coordinate restores with nonce stores, timestamp windows, and fail-closed semantics.
8. Practice recovery runbooks, Spring Boot integration, monitoring, and fault-injection testing.

## 2. Distinguishing Key Metadata, Key Material, and Nonce State

These data groups **are not interchangeable**.

| Group | Examples | Purpose | Backup Approach |
|---|---|---|---|
| **Key metadata** | Key ID, client/tenant ID, secret reference, algorithm allowlist, created/expire/revoked timestamps, key state, policy revision | Determines which secret may be used and which principal/authorities are granted | Encrypted, integrity-checked, anti-rollback snapshots/PITR/event journals |
| **Key material** | Raw HMAC shared secrets, KMS-wrapped secret bytes, secret manager values | Actually computes and verifies MACs | Dedicated protection/recovery workflow of the secret manager or KMS; **never place raw secrets inside metadata backups** |
| **Replay state** | Reserved nonces, credential scopes, remaining TTLs | Prevents valid signed requests from being reused within the timestamp window | Evaluate continuity/persistence separately; **never assume restoring metadata restores anti-replay** |
| **Audit/lifecycle events** | Key created/rotated/revoked, policy changes, admin approvals | Reconciles changes and proves restores did not regress state | Append-only/immutable per policy, preserving sequence and an independent source |
| **Application config/policy** | Signing protocol v2, allowed algorithms, URI canonicalization rules | Defines signature meaning and verification logic | Versioned configuration management aligned with metadata revisions |

A metadata store might hold **encrypted key blobs** or wrapped keys. In that case, those fields remain **encrypted cryptographic key material**, not benign metadata. They must be backed up under secret and KMS recovery controls rather than routine metadata table permissions.

### 2.1. A Secret Reference Is Not a Secret

A record may store:

```text
key_id:            partner-a-key-v4
secret_ref:        vault://hmac/partner-a/key/v4
secret_version:    4
algorithm:         HMAC-SHA256
state:             ACTIVE
policy_revision:   1287
```

`secret_ref` is a **pointer identifier**, not the secret value. After restoring, the system must still confirm:

- The reference points to the exact provisioned secret version.
- The target environment's secret manager/KMS actually holds that value.
- The service instance is authorized to read it under current IAM policies.
- References are not crossed across staging, production, regions, or tenants.
- Algorithm, key length, and lifecycle state comply with policy.

Never derive or regenerate a shared secret from key ID, version, or secret reference. Metadata backups **cannot** recover a secret permanently deleted from the secret manager without a separate authorized key-material recovery mechanism.

### 2.2. Metadata Can Still Be Highly Sensitive

Even without raw secrets, metadata backups reveal partner rosters, tenant IDs, revocation timestamps, Vault/KMS structures, IAM policies, and rotation schedules. They therefore require:

- Encryption at rest and in transit with least-privilege access control.
- Zero exposure on web servers, public buckets, or CI artifacts.
- Separation of privileges between **reading backups** and **using key material**.
- Retention, auditing, key rotation, and PII compliance per policy.

## 3. Threat Model: Backups Are Also an Attack Surface

Backup/restore designs must defend against not only data loss but also security state manipulation.

| Threat | Impact | Primary Mitigation |
|---|---|---|
| Unauthorized backup read | Leaks credential inventory, secret refs, policies | Encryption, access controls, network isolation, auditing |
| Backup tampering | Points to wrong secret ref/authority; reactivates revoked key | Authenticated integrity, schema/business validation, dual control |
| Replacing backup with an older copy | Rolls back revocations or rotation cutoffs | Trusted revision floor, durable revocation journal, anti-rollback |
| Deletion / ransomware | Loss of restore capability | Immutable/offsite copies, separation of duties, recovery drills |
| Altered secret reference | Uses another tenant's or environment's key | Binding checks, environment/tenant constraints |
| Metadata backed up, secret manager lost | Unable to verify HMACs | Separate secret recovery plan, fail closed |
| Metadata restored, nonce store lost | Old requests can be replayed | Anti-replay continuity strategy; refuse unsafe traffic |
| Restored without authority mappings | Clients receive wrong permissions | Reconcile IAM/authorization policies at matching revision |
| Stale cache post-restore | Replicas keep using old keys/policies | Epoch fencing, cache invalidation, rollout verification |
| Attacker alters retention/logs | Loses evidence of who revoked a key | Protected lifecycle audit and change journal |

**Successful recovery** means more than the DB reporting `UP`. You must prove **every accepted key is still permitted** under the latest authoritative policy.

## 4. Metadata Model and Key Lifecycle Invariants

An HMAC credential design typically separates client, key version, and policy mutations.

### 4.1. Recommended Fields

| Field | Example | Invariant to Preserve |
|---|---|---|
| `credential_id` | `cred-7df2` | Stable ID, unique within scope |
| `client_id` | `partner-a` | Trusted server-side binding, never taken blindly from unverified requests |
| `tenant_id` | `tenant-12` | Never crosses tenants during restore |
| `key_id` | `partner-a-v4` | Unique within defined namespace |
| `key_version` | `4` | Consistent mapping to exact secret version |
| `secret_ref` | `vault://.../v4` | Contains no raw secret; version-pinned/immutable reference where possible |
| `algorithm_id` | `HMAC-SHA256` | Allowlisted enum, never arbitrary raw strings |
| `signing_contract_version` | `HMAC-REQ-V2` | Matches client/server canonicalization |
| `status` | `ACTIVE`/`PREVIOUS_ALLOWED`/`REVOKED`/`EXPIRED` | Never reverts from `REVOKED` to `ACTIVE` on restore |
| `valid_from`, `valid_until` | UTC timestamps | Never widens windows via old backups |
| `revoked_at`, `revocation_reason` | UTC + reason code | Effective revocations must be preserved |
| `authority_policy_ref` | `orders-writer-v3` | Points to policy at right revision |
| `created_at`, `updated_at` | UTC | Audit trail; does not replace monotonic revisions |
| `record_revision` | `1287` | Conflict detection / version control |
| `global_security_epoch` | `244` | Prevents replicas/backups from serving older policies when designed |

**State example:** `PENDING` → `ACTIVE` → `PREVIOUS_ALLOWED` → `REVOKED` or `EXPIRED`. This is an illustrative lifecycle model; transitions must be business-controlled and audited.

`REVOKED` is usually **terminal for that key identity/version**: to re-enable a client post-incident, issue a new credential/key version rather than "reviving" a revoked secret. Any policy exception requires strict approvals and checks—never let a restore decide unilaterally.

### 4.2. Example SQL Schema

```sql
-- PostgreSQL: illustrative schema; add schema migrations,
-- foreign keys, enum constraints, and indexes per real workload.
CREATE TABLE hmac_key_metadata (
    credential_id        UUID           NOT NULL,
    client_id            VARCHAR(128)   NOT NULL,
    tenant_id            VARCHAR(128)   NOT NULL,
    key_id               VARCHAR(160)   NOT NULL,
    key_version          INTEGER        NOT NULL,
    secret_ref           VARCHAR(512)   NOT NULL,
    algorithm_id         VARCHAR(32)    NOT NULL,
    contract_version     VARCHAR(32)    NOT NULL,
    lifecycle_status     VARCHAR(32)    NOT NULL,
    valid_from           TIMESTAMPTZ    NOT NULL,
    valid_until          TIMESTAMPTZ,
    revoked_at           TIMESTAMPTZ,
    authority_policy_ref VARCHAR(160)   NOT NULL,
    record_revision      BIGINT         NOT NULL,
    updated_at           TIMESTAMPTZ    NOT NULL,
    PRIMARY KEY (credential_id, key_version),
    UNIQUE (tenant_id, key_id, key_version),
    CHECK (key_version >= 1),
    CHECK (record_revision >= 1),
    CHECK (lifecycle_status IN (
      'PENDING', 'ACTIVE', 'PREVIOUS_ALLOWED', 'REVOKED', 'EXPIRED'
    )),
    CHECK (algorithm_id IN ('HMAC-SHA256', 'HMAC-SHA512')),
    CHECK (valid_until IS NULL OR valid_until > valid_from)
);
```

This example **excludes** raw secrets. An application may add client/tenant/policy tables with foreign keys and an event journal. `revoked_at` does not replace reconciling against the **latest revocation ledger**; a backup record may predate a revocation committed after the snapshot.

### 4.3. Record Version Differs From Key Version

- `key_version` identifies a specific secret generation.
- `record_revision` increments when key metadata or policies change.
- `global_security_epoch` (if used) identifies the generation of a policy/key inventory snapshot.
- `signing_contract_version` identifies the canonical request format.
- `backup_generation` identifies when the backup artifact was produced.

These are independent axes. Never assume "key v4 in backup generation 4 is the latest state." A fresh backup can still hold stale records if taken from a lagging replica.

## 5. RPO and RTO: Quantifying Recoverability

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time. **Recovery Time Objective (RTO)** is the target maximum time to restore service.

Example classification by data type:

| Data / Decision | Consequence of Losing Recent Changes | Design Requirement |
|---|---|---|
| Newly provisioned client/key | New client cannot authenticate | RPO matching provisioning SLA |
| In-progress key rotation | Confuses active/previous keys, spikes 401s | Synchronized metadata/secret versions |
| **Revoked** key | **May re-accept disallowed keys** | Zero rollback; independent ledger/authority |
| Reduced authority | May restore overly broad permissions | Policy revision floor, reconcile with IAM |
| Canonical/algorithm cutoff | May accept deprecated signing protocols | Block downgrades via current policy |
| Nonce/replay state | May allow replays within timestamp window | Separate continuity / fail-closed strategy |
| Security audit events | Missing incident evidence | Durable event pipeline, retention |

**An RPO of several minutes may be tolerable for onboarding metadata**, yet is unsafe for revocations or privilege reductions. If a revocation took effect at 10:00 and you restore a 09:55 snapshot, the system **must never re-allow that secret** simply because the backup predates the revocation.

### 5.1. Designing a Trusted Source of Truth for Revocations

One strategy is maintaining a protected **append-only lifecycle journal** or revocation ledger with **monotonically increasing revisions/sequences**, stored independently of the snapshot that could roll back. Restore must replay/reconcile every mandatory revocation and policy change committed after the snapshot, then verify the final state.

Core condition: the ledger/epoch must have a **sufficiently independent trust anchor** backed up and restored under policy. If both snapshot and ledger roll back to the same past point, there is no way to know newer revocations existed. A monotonic counter inside the same rolled-back DB **cannot prevent rollback by itself**.

Use an independent authority source, quorum/consensus store, append-only immutable storage with separated access keys, or an equivalent mechanism suited to your threat model. Never claim `updated_at` or a SHA-256 checksum alone prevents rollback.

## 6. Recommended Backup and Restore Architecture

```mermaid
flowchart TD
    A["Trusted credential metadata DB"] --> B["Consistent snapshot / PITR"]
    A --> C["Lifecycle change journal"]
    B --> D["Encrypted, access-controlled backup store"]
    C --> E["Protected monotonic audit/revocation authority"]
    D --> F["Isolated recovery staging"]
    E --> F
    G["Secret manager / KMS\nseparate key-material recovery"] --> F
    F --> H{"Schema, integrity, freshness,\nsecret refs, revocation floor OK?"}
    H -->|No| X["Quarantine snapshot;\nprotected traffic fail closed"]
    H -->|Yes| I["Reconcile policy/key state\nand publish new security epoch"]
    I --> J["Refresh caches / application rollout"]
    J --> K["Synthetic HMAC tests:\nactive, revoked, replay, authz"]
    K --> L["Controlled traffic restoration"]
```

The goal is building a **restore candidate** isolated from production, validating it thoroughly, and **publishing** it in a controlled step. Never overwrite a DB serving live HMAC requests with an unverified snapshot, as replicas could read inconsistent intermediate states during replacement.

### 6.1. Three Layers to Protect

1. **Metadata snapshot/PITR** to capture state at a consistent point.
2. **Lifecycle journal/authority** to recover post-snapshot mutations and prove revocations/policies were not rolled back.
3. **Secret manager recovery** to confirm referenced secret versions still exist and are accessible under target IAM.

Missing layer 2 lets stale restores resurrect revoked keys. Missing layer 3 leaves valid metadata unable to compute HMACs. Missing nonce continuity lets even a "green" metadata restore lose anti-replay protection.

## 7. Designing Consistent Backups

### 7.1. Consistent Snapshots at Transaction Boundaries

Suppose a rotation creates key v5, transitions v4 to `PREVIOUS_ALLOWED`, and updates the active pointer. If backups capture tables at slightly different instants, you might observe:

```text
active_version = v5
key_v5 metadata = not yet present
key_v4 state = PREVIOUS_ALLOWED
```

Restoring that snapshot leaves the **active pointer referencing a missing record** or causes instances to select the wrong key. Therefore:

- Database backups must achieve transactional consistency at a single point, or PITR via engine-supported WAL/redo logs.
- Record the LSN/transaction boundary or source sequence whenever tools provide it.
- When metadata spans multiple stores, use explicit commit/reconciliation protocols/sagas rather than assuming independent snapshots are globally atomic.
- Never back up by running `SELECT *` table-by-table across replicas with differing lag and calling it a consistent snapshot.
- Schema version, policy version, and event-journal position must accompany the metadata backup.

### 7.2. Full, Incremental, WAL/CDC

| Type | Advantage | Risks / Controls |
|---|---|---|
| **Full snapshot** | Simple point-in-time restore | Worse RPO if infrequent; large size |
| **Incremental/differential** | Reduces per-run volume | Needs complete unbroken chain, integrity, clear dependencies |
| **PITR via WAL/redo logs** | Finer recovery point selection | Requires retained WAL and verified replay testing |
| **CDC/lifecycle journal** | Near-real-time change tracking | Must preserve commit/order and ignore uncommitted events |
| **Immutable/offsite copies** | Protects against accidental deletion/ransomware | Requires key/retention management and recovery drills |

A `key_revoked` event emitted before commit whose DB transaction rolls back **must not** be treated as revoked, and vice versa. Use the outbox pattern or atomic commit mechanisms between state and events where consistency is required. "Journal written" metrics must define durability clearly.

### 7.3. Backup Sources Must Be Fresh Enough

If reading from a secondary replica, check replication lag and WAL/sequence freshness. A backup "completed at 11:00" could reflect source state from 10:45 due to replica lag. Track `source_commit_position` and `source_observed_at` instead of relying only on `backup_completed_at`.

## 8. Backup Manifest: Knowing Exactly What Was Backed Up

Every backup should carry a manifest; example **illustrative metadata, containing no secrets**:

```yaml
schema_version: 3
backup_id: "hmac-meta-20261128-0008"
environment: "staging-example"
source_cluster_id: "credential-registry-stg"
created_at_utc: "2026-11-28T04:00:00Z"
source_commit_position: "LSN_OR_SEQUENCE_FROM_DB"
security_policy_epoch: 244
lifecycle_journal_position: 18640
snapshot_format: "encrypted-database-snapshot"
encryption_key_reference: "kms://backup-domain/staging/key-3"
object_count: 1280
checksum_algorithm: "SHA-256"
checksum_value: "REPLACE_WITH_REAL_DIGEST"
integrity_signature_ref: "REPLACE_WITH_VALIDATED_MANIFEST_SIGNATURE"
restore_policy_id: "hmac-key-metadata-v3"
```

**Placeholders are not verified values**: a real backup pipeline must compute checksums and verify manifest signatures/AEAD tags per published format. Never simply record `"SHA-256"` and skip verification.

Critical fields:

- **Environment/cluster identity:** prevents restoring production data into staging or vice versa without controlled transformation.
- **Source commit position:** cross-checks against the journal and other backups.
- **Security epoch/journal position:** detects snapshots older than authoritative state.
- **Schema version:** identifies required migrations.
- **Encryption/key reference:** decrypts using authorized keys; never store raw encryption keys.
- **Integrity proof:** confirms artifacts were neither tampered with nor mixed up.
- **Retention/legal hold:** enforces retention/deletion rules.

Manifests themselves need protection. Identifiers can reveal infrastructure layout; restrict to authorized administrative channels.

## 9. Encryption, Authenticity, Access Control, and Backup Key Management

### 9.1. Encryption at Rest and in Transit

- Encrypt backups using AEAD or organization-approved authenticated encryption.
- Transfer over TLS/mTLS or identity-verified encrypted channels; never send artifacts over plain HTTP.
- Use a **backup encryption key** separate in purpose from **HMAC request shared secrets**.
- Restrict decryption rights to appropriate recovery automation/operators with auditing.
- Protect keys/wrapping keys inside KMS/HSM/secret managers with independent recovery.

**Never use a client shared secret to encrypt metadata backups.** Keys for request authentication and keys for backup encryption have separate lifecycles, trust domains, and purposes.

### 9.2. Integrity Differs From Freshness/Anti-Rollback

A SHA-256 checksum only tells whether bytes changed relative to a **trusted** digest. It **does not prove** a valid system produced the backup, and **does not stop** an attacker from swapping both backup and checksum with an older pair.

Add:

- AEAD tags or manifest signatures/MACs using an independently protected key.
- Comparison against a monotonic epoch/revocation ledger from a verified authority.
- Checks on backup source/environment, incremental chains, and journal gaps.
- Approvals and auditing for production restores.

A **validly signed yet stale** backup may still be forbidden from production restoration if it would resurrect revoked keys.

### 9.3. Operational Permissions

Separate duties:

| Role | Least-Privilege Scope |
|---|---|
| Backup producer | Read source data and write backup artifacts to designated store |
| Backup storage operator | Manage retention/availability; **does not necessarily hold decrypt permission** |
| Restore operator | Provision restore candidates inside isolated environments |
| Security approver | Review evidence, confirm policy floor/revocation reconciliation |
| Secret manager custodian | Manage separate access/recovery for key material |
| Auditor | View manifests and backup/restore events without receiving raw secrets |

Immutability/WORM, retention locks, and cross-failure-domain copies protect against deletion; they do not prevent selecting **the wrong backup version** without policy verification.

## 10. Key Rotation and Revocation: The Hardest Part of Restoring

Consider this timeline:

```text
09:00  Snapshot S captures key-v3=ACTIVE.
09:15  Issue key-v4=ACTIVE; key-v3=PREVIOUS_ALLOWED.
09:30  Revoke key-v3 due to suspected secret leak.
10:00  Metadata DB corrupted.
10:05  Operator prepares to restore S (09:00).
```

If S is restored and traffic resumes, the server might accept `key-v3` again despite its 09:30 revocation. **That is a security incident**, not merely a backup bug.

### 10.1. Invariants to Preserve

1. **Monotonic revocation:** a revoked key identity/version must never be resurrected by a restore.
2. **Policy minimum:** never restore deprecated/banned allowed algorithms or canonical protocols.
3. **Authority restriction:** never restore broader permissions than current policy permits.
4. **Key version binding:** active/current pointers always resolve to valid records and matching secret versions.
5. **Rotation overlap:** previous-key acceptance windows must not be arbitrarily extended via old timestamps.
6. **Auditability:** know who changed what, when, at which revision, and who approved it.

To achieve this, restore must consult the **trusted current policy authority** and apply all ordered post-snapshot changes; if that authority is unreachable or untrustworthy, **safe restoration cannot be asserted**. When permitted keys cannot be proven, deny protected requests per fail-closed policy during recovery.

### 10.2. Revocation Reconciliation Workflow

```mermaid
flowchart TD
    A["Snapshot S at revision r"] --> B["Restore into staging"]
    B --> C["Read trusted lifecycle ledger"]
    C --> D{"Ledger sequence/epoch\n>= required floor?"}
    D -->|No / unknown| X["Quarantine / fail closed"]
    D -->|Yes| E["Replay/apply committed changes after r"]
    E --> F["Check revoked keys, policy cutoffs,\nauthority references"]
    F --> G{"No policy rollback\nor inconsistent secret ref?"}
    G -->|No| X
    G -->|Yes| H["Publish new revision/epoch\nwith approval"]
    H --> I["Invalidate caches and validate"]
```

Note: `required floor` must come from a trusted authority external to the restored snapshot. If both the ledger and required floor are lost, an older metadata backup **cannot** self-prove no subsequent revocations occurred; invoke alternative trusted recovery procedures or handle credentials under incident policy.

## 11. Relationship With Secret Manager and KMS

Metadata usually holds secret references pointing to Vault, cloud secret managers, or KMS-backed stores. Even a successful metadata restore halts HMAC verification if permissions or decryption capability for secrets are broken.

### 11.1. Secret References Must Be Validated

After restoring, for each eligible key:

- Confirm the reference belongs to the right environment, client/tenant, and expected secret version.
- Confirm the service principal holds **read/unwrap** rights under current IAM.
- Confirm the key/version was not destroyed under retention rules.
- Validate key bytes/format/algorithm compatibility **without logging values**.
- Verify secret lifecycle aligns with metadata; the secret manager may have revoked a version unknown to the snapshot.
- Never silently pick "latest" secret version when metadata pins a specific version; "latest" could point to a different key.

If key material was destroyed, metadata references alone cannot reconstruct MACs. Execute a separate key-restoration/re-provisioning process with approvals and trust controls.

### 11.2. Environment Hazards

A reference like `vault://hmac/client-A/v2` might exist in both staging and production while holding **different secrets**. References and restore policies must enforce environment/tenant binding; never assume matching path names mean matching keys.

### 11.3. Never Try Multiple Secrets to "Rescue" Requests

If a restore leaves metadata pointing to the wrong secret version, never fix it by iterating over every secret in the store until a signature matches. That expands the accepted credential set, creates an oracle, and breaks key rotation. Fix the underlying metadata and validate against known contract test vectors.

## 12. Nonce/Replay State: Restoring Metadata Does Not Restore Anti-Replay

This is a critical boundary in HMAC operations.

Suppose request R is validly signed with an unexpired timestamp and nonce N. The server reserved N in Redis. The metadata DB corrupts and gets restored, while Redis is also reset or restored from an older snapshot lacking N. If requests immediately resume, **R could be accepted a second time** within the timestamp window even with exact key metadata.

### 12.1. Continuity Strategies

| Strategy | Meaning | Security Requirement |
|---|---|---|
| Nonce store with reliable persistence/failover | Preserves anti-replay state across failures | Guarantee reservations do not roll back inside window |
| Suitable durable ledger/checkpoint | Recovers unexpired nonces | Consistent ordering and atomic reserve semantics |
| Quarantine/deny window after state loss | Temporarily rejects protected requests until old replay window expires | **Fail closed** whenever safety cannot be proven |
| New protocol epoch/nonce namespace | Shifts into a fresh freshness domain | Safe only if client and server cryptographically bind epoch into MAC and reject old epochs |
| Incident credential re-provisioning | Replaces secrets and key IDs when continuity fails | Requires coordination, cutoffs, and authoritative key revocation |

It is **not enough** to "restart Redis and resume `SET NX`." A fresh Redis instance has no memory of nonces used prior to the crash. Nor is clearing one local nonce cache safe while other replicas continue serving requests.

### 12.2. TTL and Timestamp Windows

If the server permits timestamps within `±Δ` plus clock skew, nonce retention must prevent any previously accepted request from succeeding again **while its timestamp remains valid**. Set TTL relative to receipt time, contract window, and skew—never blindly pick "5 minutes" without checking boundaries.

During recovery, if nonce state is lost without a continuity mechanism, a strict option is **halting protected requests** across the risk window (covering timestamp bounds and published clock skew) or transitioning via cryptographically bound rekey/epoch protocols. Never swap `401 replay` for `200` to preserve uptime.

### 12.3. Idempotency Differs From Anti-Replay

Nonces prevent reusing **the exact same signed message**. They do not prevent a client from sending two distinct-nonce requests submitting the same order. Write APIs need separate business idempotency keys/policies. Idempotency records also carry different backup/restore consistency requirements than nonce stores; never substitute one mechanism for the other.

## 13. Runbook: Scheduled Key Metadata Backups

A practical backup plan should define **who**, **when**, **consistency points**, **freshness**, **encryption keys**, and **success evidence**.

### Phase 1 — Preparation

1. Scope data: key records, lifecycle states, authority policy references, protocol versions, event journal positions; exclude raw secrets if policy keeps secrets in a separate store.
2. Check schema migrations and compatibility with restore tooling.
3. Define RPO/RTO, full + incremental/WAL cadence, and protected retention.
4. Verify backup destinations, least-privilege IAM, and KMS encryption key recovery.
5. Verify no credentials/secrets leak into logs, filenames, or metric labels.

### Phase 2 — Creating a Consistent Copy

1. Select a snapshot/transaction boundary using DB-supported capabilities.
2. Record `source_commit_position`, observation timestamp, schema version, and source cluster.
3. Capture snapshot and required WAL/change journal chain.
4. Encrypt artifacts before shipping to shared storage or use trusted server-side encryption with appropriate authentication/integrity.
5. Generate manifest, integrity proof, and retention metadata.

### Phase 3 — Immediate Post-Backup Verification

1. Verify artifact completeness, size, digest, AEAD tag, and valid signature.
2. Verify all incremental parts and unbroken journal continuity.
3. Confirm snapshot meets RPO against **source commit position**, not merely completion timestamp.
4. Emit `backup.created`/`backup.verified` audits with backup ID, epoch, and outcome; avoid logging unnecessary secret refs.
5. Track scheduled restore drills; never treat `backup job exit code 0` as proof of recoverability.

### Phase 4 — Protection and Monitoring

- Maintain copies in separate failure domains with policy-compliant retention locks/immutability.
- Separate backup writer, restore reader, and security approver accounts.
- Alert on backup job failures, stale backups, invalid manifests, or failed verifications.
- Run periodic restore drills into isolated environments.
- Include encryption key accessibility and secret manager recovery in DR plans.

## 14. Runbook: Restoring Metadata During a Production Outage

**Goal:** return the system to secure HMAC verification, not merely recover database tables.

### Step 1 — Isolate and Enforce Fail-Closed

- Classify the incident: metadata DB outage, corruption, accidental deletion, ransomware, or policy rollback.
- Record UTC window, affected replicas/regions, release versions, and policies.
- Block protected requests from passing the verifier when key state cannot be resolved; return `503` or contract infrastructure errors.
- Do not rely on "last-known-good caches" unless revocation/policy freshness can still be guaranteed.
- Preserve corruption and audit evidence before running potentially overwriting operations.

### Step 2 — Select and Validate Backup Trustworthiness

- Pick a candidate satisfying RPO and matching environment/schema.
- Verify manifest, integrity proof, encryption key reference, and backup source.
- Inspect snapshot revision, commit position, and lifecycle journal position.
- Cross-check the required security epoch/revocation floor **from an independent authority**.
- If part of the change log is missing/unclear: pause restore/publish and never open traffic under stale policies.

### Step 3 — Restore Into an Isolated Staging Zone

- Restore snapshot/PITR into a dedicated staging/recovery database.
- Apply reviewed schema migrations; never run unsafe scripts touching secrets.
- Replay **committed** lifecycle changes in order, handling idempotency/duplicate events and gaps.
- Validate uniqueness, foreign keys, active pointers, and valid state transitions.
- Confirm revoked/expired records did not revert to `ACTIVE`.

### Step 4 — Reconcile Secrets and Policies

- Verify version-pinned secret references still resolve under current IAM.
- Reconcile current policies for algorithms, canonical contracts, authorities, and cutoffs.
- Check key rotation overlaps, `valid_from`/`valid_until`, and `revoked_at`.
- Determine whether the nonce/replay store preserved continuity or requires quarantine.
- Never copy raw secrets into reports or run queries dumping all key material.

### Step 5 — Controlled Publish

- Obtain owner/security approval per severity.
- Publish **one consistent generation/epoch**; avoid split reads across new snapshots and old caches.
- Invalidate caches and confirm replicas moved to at least the required epoch.
- Refuse protected requests on nodes not yet confirmed, or enforce centralized rejection.
- Ramp traffic gradually while tracking accepted/rejected/unavailable counts and dependency latency.

### Step 6 — Verify With Signed Synthetic Checks

Use **test-only** credentials through the gateway with contract-signed requests:

1. Active key + valid signature + fresh nonce → authentication accepted.
2. Revoked key, even with an exact signature under the old secret → **rejected**.
3. Expired key or banned algorithm → rejected.
4. Key inside valid rotation overlap → accepted within window, rejected past cutoff.
5. Reusing nonce from an already-accepted request → rejected (once continuity verified).
6. Valid HMAC lacking authority → `403`; authentication passed.
7. Gateway rewrites public path/query per contract → HMAC succeeds; altering path post-signing → rejected.
8. Key/nonce store unavailable → fail closed; controller unexecuted.
9. Zero raw secrets, MACs, nonces, or raw bodies logged in test artifacts.

**Never** re-open production traffic just because health endpoints return `UP`. Connectivity checks do not prove revocation or anti-replay correctness.

## 15. Java/Spring Boot: Separating Metadata Repositories From Secret Resolvers

Java 17/Spring Boot 3 example illustrating metadata reading for HMAC authentication. This is not a complete backup engine—backup/restore must be owned by a dedicated administrative service/job.

### 15.1. Explicitly Modeled Data Types

```java
import java.time.Instant;
import java.util.Set;

public enum KeyLifecycle {
    PENDING, ACTIVE, PREVIOUS_ALLOWED, REVOKED, EXPIRED
}

public enum AllowedHmacAlgorithm {
    HMAC_SHA256, HMAC_SHA512
}

public record HmacKeyMetadata(
        String credentialId,
        String clientId,
        String tenantId,
        String keyId,
        int keyVersion,
        String secretRef,
        AllowedHmacAlgorithm algorithm,
        String signingContractVersion,
        KeyLifecycle lifecycle,
        Instant validFrom,
        Instant validUntil,
        Instant revokedAt,
        String authorityPolicyRef,
        long recordRevision,
        long securityEpoch) {
}
```

**Never place raw key material inside `HmacKeyMetadata`**. If an application has an `HmacCredential` class carrying secrets, prevent auto-generated `toString()` or structured logging from leaking contents. Treat `secretRef` as sensitive metadata too and exclude it from API responses.

### 15.2. Validating Metadata State Before Using Secrets

```java
public final class HmacKeyEligibility {

    public boolean allowedForVerification(
            HmacKeyMetadata key,
            Instant now,
            long requiredSecurityEpoch) {

        if (key.securityEpoch() < requiredSecurityEpoch) {
            return false; // Stale policy: must fail closed.
        }
        if (key.lifecycle() == KeyLifecycle.REVOKED
                || key.lifecycle() == KeyLifecycle.EXPIRED
                || key.lifecycle() == KeyLifecycle.PENDING) {
            return false;
        }
        if (key.revokedAt() != null
                && !now.isBefore(key.revokedAt())) {
            return false;
        }
        if (now.isBefore(key.validFrom())) {
            return false;
        }
        return key.validUntil() == null
                || now.isBefore(key.validUntil());
    }
}
```

This is an **illustrative local guard**, not complete anti-rollback or authorization logic. `requiredSecurityEpoch` must come from a sufficiently fresh trusted authority; if unreachable, **never use `0` or a stale default** to "keep running." When current state is missing, the verifier must fail closed per policy.

Keys in `PREVIOUS_ALLOWED` need additional rotation overlap/cutoff checks per policy; `allowedForVerification` alone does not govern all versions. Algorithms and contracts must also pass current allowlists—never let client headers override metadata.

### 15.3. Handling Inconsistent Metadata

```java
public VerifiedHmacIdentity verify(HttpServletRequest request) {
    // Outline only, not immediately compilable code.
    ParsedHmacEvidence evidence = parseAndValidate(request);
    long requiredEpoch = policyAuthority.currentRequiredEpoch();

    HmacKeyMetadata meta = metadataRepository.resolve(
            evidence.keyId());

    ensureConsistentAndEligible(meta, requiredEpoch);

    SecretKeyMaterial secret = secretResolver.resolveVersionPinned(
            meta.secretRef(), meta.keyVersion());

    byte[] canonical = canonicalizer.build(request, meta);
    verifyMacConstantTime(secret, canonical, evidence.signature());
    verifyTimestampWindow(evidence.timestamp());
    nonceStore.reserveAtomically(meta.credentialId(),
                                evidence.nonce());
    return principalFactory.fromTrustedMetadata(meta);
}
```

Classes/helpers here are **pseudocode**. Real implementations must enforce:

- Header/body size limits before parsing, checking duplicates and encoding.
- Never treating a client-declared key ID as the principal before MAC verification.
- Returning `401` for invalid credentials without leaking key existence/version details.
- **Failing closed** (typically `503`/`5xx`) when policy authority, metadata store, secret resolver, or nonce store is unavailable—never misclassifying as signature mismatch.
- Comparing MACs with an appropriate API (such as `MessageDigest.isEqual` after validating decoded signature length).
- Reserving nonces only after appropriate signature/freshness checks so attackers cannot exhaust valid clients' nonces.
- Never logging secrets, expected signatures, raw canonical requests, or config objects carrying key material.
- Enforcing authorization afterward using reconciled server-side authority/tenant policies.
- In WebFlux, using non-blocking reactive clients/`Mono` and bounded `Flux<DataBuffer>`, never calling `block()` on event loops.

**Restores must never patch the verifier to "try every key"** when metadata is broken. Exactly one key/version must be chosen from trusted sources.

## 16. Auditing and Metrics for Backup/Restore

Backups require observability independent of business request logging.

### 16.1. Audit Events

Structured event example:

```json
{
  "event": "hmac.metadata.backup.verified",
  "event_time": "2026-11-28T04:03:00Z",
  "backup_id": "hmac-meta-20261128-0008",
  "source_cluster_class": "credential-registry",
  "source_policy_epoch": 244,
  "source_commit_position_class": "recorded",
  "integrity_check": "passed",
  "encryption_check": "passed",
  "object_count": 1280
}
```

Additional events include `backup.failed`, `restore.started`, `restore.validated`, `restore.blocked_rollback`, `restore.published`, and `restore.failed`. Emit `restore.published` only after full validation and actual publish completion.

Never log full secret refs, raw credentials, shared secrets, MACs, DB connection strings containing passwords, raw KMS keys, or unnecessary internal manifests.

### 16.2. Suggested Metrics

| Metric / Target | Bounded Labels | Meaning |
|---|---|---|
| `hmac_metadata_backup_success_total` | `result=success/failure` | Backup job counter |
| `hmac_metadata_backup_age_seconds` | `environment_class` | Age of latest validated backup |
| `hmac_metadata_backup_verify_failures_total` | `reason=integrity/schema/sequence` | Backups failing verification |
| `hmac_metadata_restore_duration_seconds` | `phase=download/validate/reconcile/publish` | Identifies restore bottlenecks |
| `hmac_metadata_restore_blocked_total` | `reason=stale_epoch/revocation_gap/missing_secret_ref` | Surfaces unsafe restore attempts |
| `hmac_metadata_policy_epoch_lag` | `service_group` | Nodes lagging behind policy epoch |
| `hmac_dependency_unavailable_total` | `dependency=key_store/nonce_store` | Loss of HMAC verification capability |

Names above are **application/job-defined meters**, not built-in Spring Boot metrics. Never use raw `keyId`, secret references, backup object paths, nonces, or unbounded tenant IDs as metric labels.

### 16.3. Alerts and Dashboards

An operational dashboard should show:

- Age of the latest verified backup compared against RPO.
- WAL/incremental chain health and journal lag.
- Latest restore drill duration compared against RTO.
- Integrity/decryption failures and quarantined backup counts.
- Policy epoch skew between authority and nodes.
- Key/nonce store availability and HMAC authn `accepted`/`rejected`/`unavailable` counts.
- Volume of `previous_allowed` key usage near cutoffs (without raw key IDs).
- Revocation/cutoff events and negative signed canary outcomes.

Having `"backup success = true"` without ever running a restore drill never proves RPO/RTO targets are met.

## 17. Testing Restores: Security Checks Are Mandatory, Not Just Row Counts

Restore tests need metadata + lifecycle journal + secret references + nonce state in an isolated environment. Never put raw production secrets into test fixtures.

| Scenario | Initial State | Expectation After Restore |
|---|---|---|
| Fresh snapshot, valid integrity | No post-snapshot changes | Restores and verifies cleanly |
| Stale snapshot pre-revocation | Key-v3 `ACTIVE` in backup, later revoked | Never publishes `ACTIVE`; reconciles revocation |
| Stale snapshot pre-permission drop | Role `orders:create` later removed | Does not restore revoked role |
| Missing lifecycle journal segment | Post-snapshot changes unknown | **Block publish / fail closed** |
| Tampered snapshot | Altered payload or manifest | Integrity check fails |
| Valid-byte yet stale snapshot | Valid checksum/signature, epoch below floor | **Block rollback** |
| Valid source, wrong environment | Staging/production mismatch | Block import absent authorized migration |
| Missing secret ref | Active metadata points to destroyed key | Cannot verify; block/repair safely |
| Version-mismatched secret ref | Metadata v4 pointing to v5 value | Never auto-pick "latest"; validation fails |
| Rotation overlap | Current + previous within window | Accept versions strictly per cutoff |
| Revoked key re-created with same ID | ID collision hazard | Enforce immutable identity + explicit new version |
| Incompatible schema migration | Older snapshot schema | Block or migrate per tested plan |
| Stale replica cache | DB published new epoch | Stale nodes reject protected traffic |
| Reset nonce store | Lost used-nonce history | Quarantine/continuity protocol; never fail open |
| Key store disconnected | Metadata still readable | Protected requests return appropriate `5xx` |
| Valid HMAC, missing authority | Active credential, policy denies | `403`, not `401` |
| Gateway canonical path rewrite | Signed public URL | Positive/negative tests follow contract |
| Audit/metrics collector fails | Restore must still preserve policy | No security bypass; audit policy enforced |

### 17.1. Contract Tests for Secret Refs and Key States

Use test fixtures:

```text
credential = test-partner-A
key-v3: previously ACTIVE, later REVOKED at revision 101
key-v4: ACTIVE at revision 102
snapshot: revision 100 (contains v3 ACTIVE)
ledger:   committed revocation 101, activation 102
required_security_epoch: 102

EXPECTED:
- restored v3 = REVOKED
- restored v4 = ACTIVE
- HMAC signed by v3 -> rejected
- HMAC signed by v4 with fresh nonce -> accepted
- HMAC signed by v4 replayed -> rejected
```

Tests must assert **HTTP outcomes through the real verifier**, not just checking that `lifecycleStatus` equals `REVOKED` in an object. If caches or secret resolvers still serve v3, DB-level assertions pass while production remains broken.

### 17.2. Validator Unit Test With JUnit

```java
@Test
void revokedKeyFromNewerAuthorityMustNeverBeReactivated() {
    HmacKeyMetadata stale = fixtureKey(
            "test-v3", KeyLifecycle.ACTIVE,
            100L /* snapshot epoch */);

    long requiredEpoch = 102L; // Trusted, never taken from snapshot.

    HmacKeyEligibility eligibility = new HmacKeyEligibility();

    assertFalse(eligibility.allowedForVerification(
            stale, Instant.parse("2026-11-28T04:00:00Z"),
            requiredEpoch));
}
```

`fixtureKey` is a test helper; this tests only the guard. Full tests must verify revocation ledger reconciliation, policy epoch publishing, cache invalidation, and signed-request rejection. Never turn `HmacKeyEligibility` into a new source of rollback authority.

### 17.3. Chaos/Fault Injection and RTO

Test database loss, network partitions, replica lag, missing WAL segments, KMS decrypt timeouts, secret manager outages, process restarts, corrupted snapshots, partial restores, and multi-region failovers in authorized environments.

Report results:

```text
Scenario: stale snapshot before key revocation
Recovery input: snapshot epoch 100, required epoch 102
Integrity validation: PASS
Freshness validation: FAIL before reconciliation
Reconciliation: replay committed events 101..102
Policy validation: PASS
Revoked key accepted after restore: NO
Active key accepted with fresh nonce: YES
Replay accepted: NO
Actual restore duration: <measured value>
Result: PASS only if every security invariant holds
```

`<measured value>` must reflect real measurements from drills—never fabricate numbers to claim RTO compliance.

## 18. Common Operational Mistakes

1. **Confusing metadata backups with secret backups.** Restoring references never recreates deleted key material.
2. **Embedding raw shared secrets in metadata backup files.** Expands leak surface and breaks separation of duties.
3. **Assuming checksums prevent rollback.** Stale snapshots with valid checksums can still resurrect revoked keys.
4. **Omitting a lifecycle event journal.** Loses revocations/cutoffs committed after snapshots.
5. **Storing the epoch floor inside the rolled-back DB.** Leaves no independent authority to detect stale state.
6. **Backing up from lagging replicas without source positions.** Mistaking old data for fresh backups.
7. **Capturing tables inconsistently.** Active pointers, policy refs, and key versions fall out of sync.
8. **Equating backup job success with restore success.** Unproven whether artifacts decrypt, migrate, or publish.
9. **Neglecting KMS/secret manager recovery.** Intact metadata still leaves verifiers unable to resolve secrets.
10. **Picking secret "latest" when metadata pins a version.** Signs wrongly or accepts the wrong key.
11. **Skipping cache invalidation.** Replicas keep accepting pre-revocation keys.
12. **Restoring an empty nonce store and opening traffic immediately.** Permits replayed requests.
13. **Dropping HMAC/nonce verification to achieve green readiness.** Turns an outage into a bypass.
14. **Restoring previously revoked permissions.** Authorization fails despite valid HMACs.
15. **Putting secret refs, key IDs, and client IDs into metric labels.** Causes cardinality explosions and information leaks.
16. **Placing backups in public buckets/CI artifacts.** Exposes topology and credential inventory.
17. **Restoring directly into production without staging/approval.** Hard to roll back or debug faulty state.
18. **Skipping gateway tests.** Local HMAC tests pass while signed public paths rewrite incompatibly.
19. **Conflating 401/403/5xx during recovery.** Blurs invalid credentials, missing permissions, and dependency outages.
20. **Destroying incident evidence before recovery.** Loses forensics on corruption/compromise.

## 19. Practical Exercise: Recovering HMAC Metadata After an Outage

An `orders-api` system has:

- `POST /api/orders` requiring HMAC-SHA256 over method, public canonical URI, `Content-Type`, SHA-256 of raw JSON body, timestamp, and nonce.
- Spring Security Servlet or WebFlux verifying HMAC, then enforcing `orders:create` authority.
- SQL credential registry storing key metadata; Vault/secret manager storing version-pinned shared secrets.
- Redis storing used nonces atomically with TTL covering the timestamp acceptance window.
- Gateway rewriting `/v1/orders` to `/internal/orders` per trusted ingress contract.
- Multiple replicas caching key metadata with TTL and invalidation.
- Backups have a 09:00 snapshot, plus a lifecycle journal containing a 09:15 rotation and 09:30 revocation. Metadata DB corrupts at 10:00.

### 19.1. Implementation Tasks

1. **Design schema:** key ID, client/tenant, version-pinned secret reference, algorithm, contract version, lifecycle state, validity window, authority policy, and revision; store zero raw secrets.
2. **Seed test data:** `key-v3` active at snapshot, `key-v4` active after rotation, `v3` revoked after cutoff; record committed journal events and trusted epoch floor.
3. **Create snapshot/PITR:** capture consistent commit position, schema version, manifest, integrity proof, and retention lock.
4. **Configure storage:** backup encryption keys separate from HMAC signing keys, backup/restore RBAC, offsite/immutable copies, KMS recovery.
5. **Restore to staging:** import snapshot, verify integrity/decryption/schema and event-journal continuity.
6. **Reconcile:** replay committed rotation/revocation events, confirm authority policies did not roll back, and old algorithms/canonical contracts did not reopen.
7. **Validate references:** `key-v4` secret resolves at exact version; revoked `key-v3` stays unusable even if old secret remains in store.
8. **Manage nonce continuity:** simulate a Redis reset; select quarantine or approved anti-replay continuity; prove zero replays accepted.
9. **Approved publish:** bump epoch, sync replicas/caches, route protected traffic solely to validated instances.
10. **Test through gateway:** valid public URI signed with `key-v4` → accepted; path altered post-signing → `401`; revoked `key-v3` → rejected; principal missing scope → `403`; store outage → `5xx`/fail closed.
11. **Observe:** collect backup age, restore duration, epoch lag, dependency errors, and HMAC auth decisions without logging secrets, signatures, nonces, or raw bodies.
12. **DR report:** document RPO/RTO targets vs measured timings, authority sources checked, evidence gaps, and follow-up actions.

### 19.2. Self-Assessment Questions

- Why might a snapshot with a valid checksum still be barred from production restore?
- Is metadata holding `secret_ref` sufficient to restore full HMAC verification if Vault loses its data?
- When restoring to a point before a revocation, what mechanism reveals the key was subsequently revoked?
- Why can a `security_epoch` stored inside the same DB backup not prevent rollback by itself?
- When Redis loses used nonce state, why is `SET NX` on an empty Redis insufficient against replays of pre-crash requests?
- If a client has a valid HMAC yet lost an authority after the snapshot, how must restore handle it?
- Why should you not call `Mac` across every secret version until a signature matches when metadata points to the wrong version?
- What makes a restore report more meaningful than "DB up, health endpoint UP"?

### 19.3. Completion Criteria

The lab succeeds when you demonstrate:

- Metadata backups **exclude** raw HMAC signing secrets and are protected across storage, transport, identity, and auditing.
- Restores are **consistent and verifiable**, checking manifest integrity, environment/schema, journal position, and policy epoch.
- Revoked keys and revoked authorities **never resurrect** from older snapshots.
- Secret references exist, match exact version/tenant/environment, and have independent key-material recovery.
- Nonce anti-replay preserves continuity, or protected requests fail closed until safety can be proven.
- Traffic routes only to replicas running verified policy generations; stale caches never make outdated decisions.
- Valid HMAC lacking permissions returns `403`; invalid credentials return `401`; unavailable dependencies return appropriate `5xx` with zero bypasses.
- Golden vectors and signed synthetic checks pass across gateway, key rotation, timestamp/nonce, and body canonicalization.
- RPO/RTO, DR drill outcomes, metrics/alerts, evidence gaps, and recovery steps are thoroughly documented.

**Conclusion:** Backing up key metadata for HMAC authentication is **a problem of preserving security decisions across time**, not merely copying database rows. Useful backups must restore exact key/version/secret-reference mappings, retain the latest revocations and authority reductions, block post-crash replays, and enforce verification before reopening traffic. When metadata, secret material, lifecycle authorities, and nonce state are governed within separate boundaries, systems recover availability without sacrificing authentication, integrity, or authorization.
