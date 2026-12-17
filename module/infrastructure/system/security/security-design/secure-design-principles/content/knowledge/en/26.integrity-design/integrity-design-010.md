# Recovering Data Without Breaking Integrity

> **Chapter:** Integrity design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Module goal:** Apply secure design principles such as **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; practice identifying **trust boundaries**, reducing attack surfaces, and evaluating architectural decisions before deployment.  
> **Lesson focus:** Design data recovery workflows following incidents, application bugs, or attacks so that **valid data recovers without creating invalid data, re-granting revoked permissions, replaying side effects, or erasing audit trails**.

## 1. Opening scenario: restore succeeded, yet accounts and transactions are wrong

A SaaS handles orders, payments, and reports for multiple customers. At 10:00, a faulty deployment runs an erroneous bulk update corrupting Tenant A's order statuses. Operations holds a 09:00 database backup and restores all of production back to that point.

Recovery finishes error-free; backup checksums match; the database starts and APIs return HTTP 200. Yet once reopened, serious issues emerge:

- A refund sent to the payment provider at 09:40 **still executed externally**, while the database reverted to unrefunded state.
- A user whose privileges were revoked at 09:30 regains the `tenant-admin` role from the 09:00 backup.
- Two completed report-export jobs reappear as `PENDING` in the queue, and workers resend the files.
- Object storage metadata and the database are out of sync, leaving reports pointing to deleted objects or wrong object versions.
- A search index newer than the restored database continues displaying report titles no longer permitted.
- Audit logs recording who revoked privileges and dispatched payments **were not preserved continuously** when the primary database reverted to the past.

**Restoring a database does not automatically restore valid system state.** Separate **byte recovery**, **logical constraint recovery**, **business state-machine recovery**, **current permissions and live data**, **external side effects**, and **evidence provenance**.

A safe workflow answers before acting:

1. **Recover what?** One table, one tenant, one document version, one transaction, or the whole system.
2. **Recover to when?** A snapshot, WAL/log position, event sequence, or version proven trustworthy.
3. **Retain what happened after that point?** Payments, revoked permissions, lawful deletions, partner-facing events, audits.
4. **Who may execute?** Recovery operator identity, approvals, recovery isolation zone, and key/backup scope.
5. **How to verify?** Byte integrity, schema, relations, balances, states, permissions, event offsets, and side effects.
6. **When to promote to production?** Only after passing verification gates with controlled cutover and rollback plans.

### Learning outcomes

After this lesson, learners can:

- Distinguish **integrity** from availability, confidentiality, and business-state correctness.
- Define **invariants** for data, transactions, audits, permissions, and dependent systems prior to restore.
- Choose snapshots, point-in-time recovery (PITR), event replays, or selective restores by scope and risk.
- Verify **provenance**, cryptographic integrity, and backup consistency without confusing checksums with signatures.
- Design **quarantine/staging restores**, reconciliation, fenced cutovers, and safe rollback paths.
- Prevent duplicate side effects when replaying queues, event streams, webhooks, emails, or payments.
- Handle tenant isolation, encryption keys, revoked permissions, retention, legal holds, and deleted data.
- Write tests/ADRs and runbooks for a verifiable, monitored, blast-radius-bounded recovery process.

## 2. What does integrity mean in recovery?

**Integrity** means data and processing are not altered, swapped, fabricated, deleted, or interpreted contrary to protective rules. During recovery, examine multiple layers simultaneously:

| Integrity layer | Question | Failure example |
|---|---|---|
| **Byte-level integrity** | Do restored bytes match a trusted copy? | Backup file truncated, corrupt blocks, altered contents |
| **Cryptographic authenticity** | Who created/signed the manifest and ciphertext; was it swapped? | Attacker swaps backup and recomputes plain checksum |
| **Schema/structural integrity** | Are data types, indexes, foreign keys, and formats valid? | Document references a nonexistent project |
| **Transactional integrity** | Did transactions commit atomically/consistently? | Ledger debit present without matching credit |
| **Temporal integrity** | Do components reflect valid causal before/after order? | DB at 09:00 while event stream is at 10:00 |
| **Business integrity** | Do business invariants still hold? | Refund recorded twice, inventory negative outside policy |
| **Authorization integrity** | Do users hold strictly current valid permissions? | Restore resurrects a revoked role |
| **Audit integrity** | Is evidence of who did what complete and untampered? | Restore overwrites incident audit history |
| **Cross-system integrity** | Are DB, objects, queues, search, and providers reconciled? | Record points to deleted object; provider already settled |

**A matching checksum** checks only byte consistency against a reference value. If an attacker controls both file and checksum, both match yet provenance remains untrusted. **Successful decryption** also fails to prove the restored data is the right version or that a principal may access it.

### 2.1. Availability differs from integrity

- **Availability:** System responds and data is accessible.
- **Integrity:** Data/state obeys invariants and trusted provenance.
- **Confidentiality:** Only authorized parties view contents.
- **Authenticity/provenance:** Proof of origin and data lineage exists.
- **Durability:** Committed data survives faults per system contract.

Fast recovery improves availability yet breaks integrity if it restores corrupted state. Conversely, withholding service until backups verify may temporarily trade availability to **fail secure**.

### 2.2. RPO and RTO are not data-correctness standards

- **RPO (Recovery Point Objective):** Maximum acceptable time-based data loss defined by the organization.
- **RTO (Recovery Time Objective):** Target duration to restore functionality.

Both metrics matter yet **are insufficient**: a 15-minute RPO does not permit wiping permission revocations from the last 15 minutes; a 30-minute RTO does not authorize blindly replaying payments. Add **data correctness SLOs**, inconsistency tolerances, and rules for irreversible side effects.

## 3. Invariants required before picking a backup

An **invariant** must hold across every recovered state cleared for production. Examples:

~~~text
I1. Every order belongs to exactly one trusted owning tenant.
I2. One payment capture/refund never causes two external side effects.
I3. Ledger balances derive from immutable transactions, never arbitrary overwrites.
I4. Object references match valid, readable objects/versions/checksums.
I5. Revoked users never regain access contrary to policy.
I6. Export jobs execute only if authority stays valid per execution policy.
I7. Incident and restore audits are preserved and appended.
I8. Cross-tenant data never appears in another tenant's responses.
I9. No ciphertext decrypts with a key outside its purpose/tenant.
I10. Restores never trigger spontaneous notifications, webhooks, charges, or refunds.
~~~

Every invariant must identify its **data source**, **verification check**, **owner**, and **failure behavior**. For instance, `I2` may require querying an external payment provider; counting rows inside the DB backup alone is insufficient.

### 3.1. Invariant catalog by asset type

| Asset | Illustrative invariant | Verification source |
|---|---|---|
| Tenant/customer record | Valid ID/owner/region, never reused outside policy | Tenant directory, resource metadata |
| Document | Content hash, version, ACL, and object ref align | DB metadata + object storage + version manifest |
| Ledger | Balanced debits/credits, append-only events | Ledger + provider reconciliation |
| Payment/refund | One business op matches real provider state | Provider receipts + idempotency refs |
| Membership | Recent revocations/disables stay enforced | Current IAM/directory and audit |
| Export job | Valid state transitions, zero out-of-scope outputs | Job logs/DB/queues/result storage |
| Backup manifest | Provenance, time/sequence, component refs, integrity proofs | Backup catalog + independent keys/audit |
| Search index | Derived from accepted sources, accurate ACLs | Rebuild/versioned index metadata |
| Audit | History cannot be arbitrarily deleted or replaced | Append-only sink / retention policies |

### 3.2. Do not confuse restoring "old values" with "right state"

An `order.status=PAID` row at 09:00 may have been refunded at the provider at 09:45. Restoring status to `PAID` does not un-refund the money. Recover **verified historical facts** and run business reconciliation/compensating actions instead of pretending the external world rewound.

## 4. Threat model: both operational errors and attackers can break recovery

Not all bad data stems from attackers. Yet during ransomware or compromised ops accounts, **backups themselves are primary targets**.

| Threat/fault | Capability | Impact | Defense |
|---|---|---|---|
| Faulty data deploy | Buggy bulk write/delete | Corrupted business state | PITR, scoped restores, validation |
| Incomplete backup | Missing objects/manifests/logs | Broken links, partial recovery | Backup catalog, coverage checks, restore rehearsals |
| Silent corruption | Bit rot, storage faults, or bugs | Bad state propagates into newer backups | Scrubbing, versioning, independent checks, good-point selection |
| Ransomware | Deletes/encrypts live data and reachable backups | Loss of all recovery sources | Immutable/offline copies, separate IAM and trust domains |
| Attacker tampers backup | Alters records or injects malware into artifacts | Restoring forged data or running malicious content | Signed manifests/verified provenance, isolation |
| Lost/disabled key | Cannot decrypt valid backups | Unable to restore | Key lifecycles, controlled escrow/DR tests |
| Over-privileged admin | Edits retention, backups, audits, IAM | Erases evidence and self-escalates | Separation of duties, approvals, independent audit |
| Queue replay | Stale events redelivered | Double charges/emails/exports | Idempotency, outboxes/inboxes, external reconciliation |
| Wrong-tenant restore | Restores A's data into B's namespace | Cross-tenant leak and wrong ACLs | Tenant-scoped selectors, resource policy checks |
| Skewed region failover | DB/objects/event logs at different checkpoints | Dangling references and missing events | Recovery consistency contracts and reconciliation |

### 4.1. Trust boundaries in the recovery pipeline

```text
Production runtime         Backup control plane
  App/DB/Queue ----------> Snapshot/stream collector
        |                         |
        |                         v
        |                 Backup repository/manifest
        |                         |
        v                         v
Incident/Restore Admin --> Isolated restore workspace
                                  |
                           Validation/reconciliation
                                  |
                           Approved controlled cutover
```

Every arrow requires identity, appropriate TLS/channels, IAM, key operations, provenance, and audit. An operator authorized to **restore** is not automatically authorized to alter backup retention policies or read plaintext across all tenants.

## 5. Trustworthy backups need more than a "readable" file

A safe backup bundles **content, metadata, and proof** to recover a well-defined state:

- Resource/dataset/tenant scope and snapshot source.
- Snapshot timestamp and **logical position** (WAL/LSN, event offset, transaction ID per engine).
- IDs/versions of coupled components: DB, object store, schemas, indexes, or streams.
- Checksums/digests, manifests, provenance and integrity verification mechanisms.
- Key references/algorithms/encryption context needed to decrypt.
- Retention, immutability/legal-hold status, and storage region.
- Backup job identity, creation rights, most recent restore-test timestamp.
- Linkage between full/incremental backups and log segments needed for PITR.

```json
{
  "backup_id": "backup-a-2026-12-03T02:00Z",
  "scope": {"tenants": ["tenant-A"], "datasets": ["documents", "metadata"]},
  "db_position": "verified-log-position-123",
  "object_snapshot_ref": "object-generation-778",
  "schema_version": 14,
  "key_ref": "backup-archive-key-v5",
  "manifest_digest": "<digest-placeholder>",
  "created_by": "backup-controller-principal",
  "validation_state": "UNVERIFIED"
}
```

This is **illustrative metadata**, not a signed manifest or guarantee of cross-component atomic snapshots. `validation_state` must update only after evidence-backed checks; a caller-supplied `"VERIFIED"` string creates zero trust.

### 5.1. Immutable backups and privilege separation

Versioning, write-once/immutable retention, or offline copies protect against accidental deletion/overwrites and ransomware. Yet an immutable backup **can still hold data corrupted before snapshot time**. Keep multiple restore points, inspect early, and support choosing **last known good**.

Backup producers must not delete arbitrary generations; production runtimes must not alter retention; recovery roles should hold time-bounded, scoped read/restore rights. Inspect super-admin/retention-bypass privileges in the real platform.

### 5.2. Encrypted backups do not replace provenance verification

Encryption protects confidentiality under key/algorithm/deployment assumptions. Decrypting into readable plaintext does not prove the data is the right version or came from an authorized collector. Prefer AEAD/integrity controls, trusted manifests, verified backup lineage, and source reconciliation.

## 6. Overall workflow: restore into isolation, then verify

```mermaid
flowchart TD
    INC["Incident detected / scope confirmed"] --> HOLD["Containment: freeze risky writes / preserve evidence"]
    HOLD --> CATALOG["Choose last known good snapshot + log position"]
    CATALOG --> PROV["Verify backup provenance, manifest, key and scope"]
    PROV -->|"Invalid/uncertain"| REJECT["Quarantine backup / no production cutover"]
    PROV -->|"Verified"| STAGE["Restore to isolated staging environment"]
    STAGE --> VALID["Structural + cryptographic + business integrity tests"]
    VALID --> RECON["Reconcile events, external effects and active permissions"]
    RECON --> GATE{"All critical invariants pass?"}
    GATE -->|"No"| FIX["Investigate / new candidate / approved repair"]
    FIX --> VALID
    GATE -->|"Yes"| APPROVE["Authorized cutover plan + fencing + checkpoint"]
    APPROVE --> CUT["Atomic/controlled routing cutover"]
    CUT --> MON["Post-cutover verification + monitoring + independent audit"]
    MON --> DONE["Recovery accepted"]
```

**Never open staging to real users right when the database server starts.** Inside the recovery zone, **disable or sandbox** application workers, crons, notification senders, billing jobs, and external webhooks until reconciliation decides which side effects may run.

### 6.1. Gates before opening traffic

| Gate | Example PASS condition |
|---|---|
| **G0 Scope** | Right tenant/dataset/region, approved by owner |
| **G1 Provenance** | Backup chain, manifest, and keys verified per trust policy |
| **G2 Structure** | Compatible schema, valid constraints and references |
| **G3 Business** | Ledgers/inventory/states satisfy invariants and external reconciliation |
| **G4 Authorization** | Revoked permissions/credentials not resurrected; right tenant/ACLs |
| **G5 Async** | Job offsets, idempotency, outboxes, and external effects reconciled |
| **G6 Operational** | Quotas/health/latency/keys/monitoring and cutover fencing verified |
| **G7 Audit** | Incident and recovery actions independently traced |

Designs must specify which gates are mandatory to **fail secure** and which deviations permit approved compensating controls. Never collapse all gates into a single `database is healthy` check.

## 7. Verifying provenance: checksums, MACs, signatures, and trust anchors

A backup can suffer random corruption, attacker tampering, or **proper creation after data was already maliciously altered**. Each requires distinct evidence.

### 7.1. Checksums/hashes do not self-authenticate origin

```text
backup.data       -> SHA-256 digest D
backup.manifest   -> records D and metadata
```

If a backup block flips randomly, recomputing against D catches it. Yet if an attacker alters **both backup and manifest**, they recompute a matching digest. Digests are trustworthy only when **the reference value and retrieval path** cannot be tampered with by the attacker.

### 7.2. When to use MACs and signatures

| Mechanism | What it proves | Key limitation |
|---|---|---|
| Unkeyed checksum | Detects byte errors when reference digest is trusted | Attackers recompute if controlling manifest |
| Cryptographic hash | Detects changes per collision resistance | Does not authenticate who created backup |
| HMAC/MAC | Integrity and authenticity among shared-secret holders | Any secret holder can produce valid MACs |
| Digital signature | Manifest signed by private key matching allowed trust anchor | Verifier must check signer, algorithm, key lifecycle, and context |
| AEAD authentication tag | Ciphertext/AAD unaltered under proper key/nonce | Does not prove snapshot is business-right or fresh |
| Immutable/object-lock retention | Blocks certain edits/deletes during window | Does not stop corrupt data from being captured upfront |

For example, a manifest signed by a trusted registered `backup-controller` protects provenance against storage-only attackers. Yet if the signing key or controller itself is compromised, separate privileges, independent logs, and signer issuance/revocation controls are needed.

### 7.3. Manifests must cover the exact dataset

A sound manifest binds *backup_id*, dataset, tenant, snapshot position, file object IDs, cryptographic digests, format/schema versions, incremental chains, and storage regions. Signing only the DB file while omitting object paths or ACL metadata lets attackers swap unsigned components.

```text
signed_manifest_payload = canonical_encode({
  backup_id, tenant_scope, source_identity,
  db_snapshot_id, log_position,
  object_versions_and_digests,
  schema_version, crypto_format_version,
  created_at, previous_manifest_reference
})

verify_signature(
  signed_manifest_payload,
  signature,
  approved_backup_signer_public_key
)
```

This is an **explanatory pseudo-protocol**, not advice to invent custom signature/encoding formats. Use maintained, verifiable backup/manifest formats with explicit trust policies; flawed canonicalization breaks signatures or creates semantic ambiguity.

### 7.4. Preventing rollback to stale-yet-valid backups

A validly signed snapshot can still be too old to restore safely. **Authenticity ≠ freshness.** Maintain a **trusted recovery catalog / last-known-good marker** or version approval process so attackers cannot force stale backups that resurrect old ACLs, tokens, deleted data, or weak configs.

Backup selection must cross-reference incident timelines, business events, policy changes, and out-of-snapshot live state. A "cryptographically valid" backup still undergoes authorization and business reconciliation.

## 8. Choosing the recovery point: snapshot, PITR, event replay, or selective repair

**There is no universal "single right timestamp" across a distributed system** unless the architecture explicitly provides tested coordinated checkpoints across components.

### 8.1. Common recovery strategies

| Strategy | Best fit | Risks to mitigate |
|---|---|---|
| Full snapshot restore | Severe DB/storage destruction; bulk recovery | Lost post-snapshot events, stale permissions, cross-system skew |
| Incremental/differential backup | Faster recovery and lower copy costs | Missing one chain link breaks recoverability |
| Point-in-time recovery (PITR) | Recover DB to log position just before corruption | DB position doesn't auto-sync objects/queues/providers |
| Selective row/object restore | Subset of resources corrupted while platform healthy | Hard to preserve foreign keys, ACLs, versions, audits |
| Event-log replay | Trustworthy append-only log and deterministic state rebuild | Duplicate side effects, schema evolution, missing events |
| Compensating transactions | External actions occurred and cannot rewind | Cannot erase history; needs business approval and audit |
| Rebuild derived data | Search/indexes/caches rebuildable from source | Risk of reading wrong source permissions; temporary availability drop |

Choose by weighing **corruption blast radius**, tenant boundaries, log retention depth, external copies, and reconciliation cost. Never restore an entire DB if fixing a small scoped subset avoids discarding healthy data.

### 8.2. Last known good is not always "most recent backup"

Silent data bugs can linger days before detection; the newest snapshot may already be corrupted. Identify:

```text
T_good:    latest point proven to satisfy invariants
T_bad:     earliest point invariant violation detected
T_restore: approved point within evidence-backed range
```

If `T_good` cannot be located confidently, never assume a backup is clean merely because no alert fired. Run a **candidate restore** in staging, inspect samples and aggregates, and trace change logs.

### 8.3. WAL/LSN and transaction consistency

For databases supporting WAL/log PITR, select **log positions / transaction boundaries** matching engine behavior. Wall-clock timestamps do not map cleanly to exact transaction commits, especially across skewed clocks and async log replication.

Engines differ in transaction-consistent snapshots and PITR; never assume copying raw data files mid-write yields consistent state. Use supported backup tooling/capabilities and test against the real version.

### 8.4. "Global timestamp" does not mean global atomic snapshot

A 09:30 DB restore, 09:29 object snapshot, and 09:31 queue offset share "close" timestamps yet violate **causality**:

```text
09:29: object C1 uploaded
09:30: DB committed reference -> C1
09:31: event exported to partner
```

If the object snapshot precedes C1 upload while DB follows commit, the DB holds a dangling reference. Use **commit protocols or reconciliation** to verify valid cross-resource state rather than timestamps alone.

## 9. Isolation/quarantine: preventing staging from causing real side effects

Restoring a snapshot can wake schedulers, triggers, listeners, background consumers, notification senders, or payment integrations. Therefore **restore environments must be isolated well enough never to touch production accidentally**.

### 9.1. Design safeguards

- Restrict network egress solely to approved validation, backup, and KMS endpoints.
- Use dedicated staging workload identities, never production runtime/admin credentials.
- Disable crons, queue consumers, webhook/email/payment dispatch, auto-signed URL generation, and production exports.
- Point external integrations at sandboxes/mocks; if live status queries are needed, use authorized **read-only channels**.
- Place restored DBs and buckets in private, access-restricted namespaces.
- Restored backups may contain untrusted records/code; never auto-run code, SQL migration scripts, or backup artifacts unreviewed.
- Scope backup decryption rights by purpose/tenant with auditing; never hand keys to all developers.

### 9.2. Staging can still contain highly sensitive real data

Never treat an environment labeled `staging` as low-risk open to the entire team. Restoring production data demands **production-grade data protection** or approved minimization/masking prior to broader access.

### 9.3. Pre-recovery environment checklist

```text
RESTORE_ENVIRONMENT:
  isolated_identity: true
  production_write_access: denied
  external_side_effect_dispatch: disabled
  backup_source: authenticated
  key_scope: approved_restore_only
  network_egress: reviewed_allowlist
  audit_log_sink: separate_append_only
  data_retention_cleanup: defined
```

This is a logical checklist; verify actual IAM policies, networking, secrets, and dependencies. A config line reading `production_write_access: denied` means nothing if runtime credentials still hold production write permissions.

### 9.4. Never bypass controls with an "emergency superuser"

Recovery may need elevated privileges to read backups or reconcile data, yet must follow a **break-glass workflow** with scope, expiration, approval/audit, and data minimization. A global superuser credential pasted in chat or scripts must never be standard runbook practice.

## 10. Structural and referential checks on data

Post-restore, a DB may boot cleanly while data violates business relationships. Combine **DB engine checks**, **schema constraints**, and **domain invariants**.

### 10.1. Structural checks

| Group | Check | Caution |
|---|---|---|
| Schema version | Schema compatible with deployed app | Newer code cannot always read older schemas |
| Primary/unique constraints | No duplicate IDs/identities violating policy | Imports/merges skipping constraints mask errors |
| Foreign keys | No illegal orphan references | Cross-DB/object-store links need external checks |
| Not-null/types | Required fields match schema | Type-valid values aren't automatically business-valid |
| Counts & partitions | Row/partition counts align with manifest | Matching counts don't prove valid contents |
| Object references | Object IDs/versions exist with valid checksums/crypto | Objects can exist yet belong to wrong tenant/resource |
| Indexes/sequences | Sequences, indexes, constraints accurate post-restore | Prevent ID collisions when live traffic resumes |
| Tenant ownership | Resources belong to exact tenant without leakage | Client-asserted IDs are never trusted sources |

### 10.2. Illustrative relational integrity query

```sql
-- PostgreSQL/SQL directional example, executed on isolated restored DB.
-- Find documents referencing missing projects within the same tenant.
SELECT d.tenant_id, d.id, d.project_id
FROM restored_documents AS d
LEFT JOIN restored_projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE p.id IS NULL;
```

An empty result proves only **one chosen invariant**, not all ACLs, object versions, or transactions. Authorized cross-tenant links may need separate grants and policies beyond single-tenant foreign keys.

### 10.3. Never disable integrity constraints and forget to re-enable them

Some restore procedures defer constraints during bulk loads. Yet ending with `foreign_keys=off` or disabled business triggers **is not a successful restore**. Verify constraints are re-enabled, existing rows validated, and runtime roles lack bypass rights.

### 10.4. Comparing datasets by digest

Content digests or row counts can compare snapshots against restored results, provided **canonical encoding, ordering, normalization, NULLs, timestamps, and schema versions** are defined. Hashing SQL queries with nondeterministic row orders creates false mismatches; matching digests also miss pre-existing business logic corruption.

## 11. Business reconciliation: ledgers, payments, and irreversible state

Systems consuming external state or producing external side effects must treat the outside world as an **independent evidence source** unaffected by DB restores.

### 11.1. Distinguishing state from events

```text
Events:
  order-7 created
  payment-7 captured by provider
  refund-7 accepted by provider

Projection at 09:00:
  order-7 = PAID

Projection after 10:00:
  order-7 = REFUNDED
```

Restoring the 09:00 projection and re-running the refund fails because the provider already refunded it. Instead of replaying requests, **reconcile provider receipts/operation IDs** and emit authorized correction events with audit.

### 11.2. Immutable ledgers: correction is append, not history erasure

For ledgers, double-entry append-only designs aid auditing, yet restores must still check:

```text
For each balanced posting batch:
  sum(debit) == sum(credit)

For each external operation:
  internal operation ID <-> provider outcome

For correction:
  append a new reversal/adjustment event under authorization
  do not silently rewrite original committed event
```

These checks are illustrative; financial verification also involves currencies, precision, accounting periods, reversal rules, duplicate detection, and domain regulations. Never use floating-point math for money and waive mismatches as "acceptable rounding drift."

### 11.3. Preventing duplicate side effects

| External effect | Signal/reconciliation | Recovery action |
|---|---|---|
| Charge/refund | Provider tx ID, idempotency key, final status | Query provider before resending |
| Notification email | Message/campaign ID, delivery receipts if any | Never bulk-resend emails from old DB state |
| Outbound webhook | Event ID, subscriber delivery logs | Replay tagged with anti-duplication |
| Order fulfillment | Shipment/fulfillment ID, carrier records | Never issue a second shipment |
| Export file | Export job ID, result object/version | Never mint duplicate public links or uploads |
| IAM change | Grant/revoke audit, live directory state | Never restore stale permissions |

### 11.4. No universal "undo" for third parties

Commands already sent to partners cannot be undone by deleting a DB row. **Compensating actions** (e.g., refunding rather than deleting a charge) require dedicated permissions, state machines, and policies; some actions are strictly irreversible. Recovery plans must inventory *irreversible effects*.

## 12. Event replays, queues, and outbox/inbox: rebuilding without duplicating tasks

Event sourcing or append-only logs support rebuilding **projections** from events. Yet replaying events through the **same side-effecting command handlers** is an anti-pattern.

```mermaid
sequenceDiagram
    participant R as Recovery orchestrator
    participant E as Trusted event log
    participant P as Projection builder
    participant D as Restored DB
    participant O as External provider
    R->>E: Read verified events at approved offsets
    E-->>P: Events ordered per stream and schema
    P->>P: Validate identity, schema, version, deduplication
    P->>D: Rebuild projection only
    Note over P,O: No outbound payment/email/webhook during projection replay
    R->>O: Read-only reconcile external operation state
    O-->>R: External receipts/outcomes
    R->>D: Record authorized reconciliation decisions
```

### 12.1. "Exactly once" is a contract, not magic

Brokers offer bounded processing properties, yet calling external payment providers rarely shares a transaction with the DB/queue. Combine **business-meaningful idempotency keys**, transactions/outbox-inbox, dedup state, and reconciliation to survive retries/timeouts.

```text
event_id:        ev-991
aggregate_id:    order-7
aggregate_seq:   18
operation_id:    refund-order-7-1
event_type:      RefundAccepted
occurred_at:     source timestamp (insufficient alone to prove order)
```

Per-aggregate sequences or log offsets catch gaps/duplicates/reordering within guaranteed scopes; **timestamps alone never establish cross-service total order**.

### 12.2. Recovery mode must separate projection handlers from command handlers

```text
if mode == RECOVERY_REPLAY:
    verify_event_provenance_and_schema(event)
    apply_pure_projection_update(event)
    prohibit_external_dispatch()
else:
    handle_live_command_with_authz_idempotency_and_outbox()
```

This is pseudocode. Real protection must enforce runtime permissions, network egress blocks, and queue/producer isolation rather than relying on one `mode` flag handlers might forget to check.

### 12.3. Event logs can be corrupted too

If the event store holds bad data or was tampered with, faithful replay rebuilds **the exact same bad state**. Check event provenance, schema validation, sequence gaps, chains/hashes under fitting trust models, and last-known-good markers. Hash chains do not prove initial records were valid if signers/anchors were compromised.

### 12.4. Queue states and consumer offsets

A DB at T0 with consumer offsets at T1 skips events the DB hasn't applied. Conversely, stale offsets process events twice. During recovery:

1. Map streams/partitions/consumer groups and provably materialized offsets.
2. Select consistent checkpoints or prepare safe dedup/replay.
3. Never blindly reset offsets to `earliest` with external dispatchers enabled.
4. Prove idempotency for crashes between DB commit and message ACK.
5. Preserve source audits and tag recovery-generated actions separately from original transactions.

## 13. Post-restore access permissions: never resurrect revoked grants and credentials

Access permissions are historical data too, yet **old IAM/membership/ACL snapshots cannot blindly become live access state**. A principal disabled at 09:30 must not regain access because business data rolled back to 09:00.

### 13.1. Separate data restore from authorization state

```text
Restore candidate:
  Document content from T_good
  Metadata version chosen by approved reconciliation

Authority sources:
  Current trusted principal status
  Current tenant membership and revocations
  Resource ownership and approved share grants
  Policy version / emergency restrictions

Access:
  Authorize subject + action + restored resource + context
  Do not use backed-up isAdmin or session as automatic ALLOW
```

In some domains, ACLs belong to the historical object being recovered. Define clearly **which elements belong to historical content** vs **which must come from live policy/revocations**. Neither "all ACLs are live" nor "all ACLs match snapshot" fits every product.

### 13.2. Permissions reconciliation matrix

| Access asset | Example post-backup change | Behavior to design |
|---|---|---|
| User/principal status | User disabled upon departure | Never resurrect user as active against policy |
| Tenant membership | A revoked editor from B | Never re-grant old membership from snapshot |
| API key/access token | Compromised and revoked | Reject stale credentials even if cache/DB restored |
| Session/refresh token | User logged out or security revoked | Never recreate authoritative sessions |
| Document ACL | Owner revoked share | Decide ACL restore per lifecycle/share policy and audit |
| Service account/IAM | Worker lost export privilege | Restored runtime never adopts past IAM policy |
| Signed URL/capability | Link expired or revoked | Never re-issue URLs from stale backups |
| Break-glass access | Emergency session ended | Never reopen temporary privileges |
| Policy bundle | Old rule held patched flaw | Never roll back to vulnerable policy just to read data |

### 13.3. Account/tenant namespaces must never drift

If backups use reusable user IDs or tenant IDs, verify mapping to current principals **within the exact trust domain**. Never match owners solely by email, display name, or non-unique short IDs across realms.

Restoring Tenant A documents into Tenant B's namespace requires an **approved cross-tenant transfer/copy workflow** with clear ownership, retention, encryption context, and grant rules—never simply editing `tenant_id`.

### 13.4. Restore jobs must not self-grant high privileges

Restore workers need read access to backups and write access to **approved staging destinations**, not global IAM or KMS key-policy admin rights. Restoring ACLs/memberships must be a separate authorized, post-verified step—implementing **separation of duties** between byte recovery and privilege changes.

## 14. Multi-tenant integrity: recovery scope must match real tenants

In multi-tenant SaaS, restoring one tenant from a shared DB is harder than copying a `tenant-A/` prefix. Data can span:

- User–tenant join tables, projects, documents, ACLs.
- Object storage/version history and wrapped DEKs.
- Search indexes, caches, analytics, logs.
- Tenant jobs, events, and external webhooks.
- Cross-tenant sharing contracts or parent/child orgs.

### 14.1. Cross-system tenant boundaries

```mermaid
flowchart LR
    P["Verified restore request for tenant A"] --> S["Scope resolver + authorization"]
    S --> DB["DB rows A + allowed shared relations"]
    S --> OBJ["Object refs/versions A"]
    S --> EVT["Events and jobs A"]
    S --> IDX["Derived search/index A"]
    DB --> V["Cross-source consistency validation"]
    OBJ --> V
    EVT --> V
    IDX --> V
    V --> CUT["Controlled tenant-A cutover"]
    B["Tenant B protected resources"] -. "Outside scope unless explicit authorized relation" .-> S
```

Determine tenant identity from **protected ownership/mapping sources**, not merely operator-typed backup paths or object labels. Where cross-tenant links exist, verify read/copy/restore permissions for both source and target per policy.

### 14.2. Transactions spanning two tenants

An invoice may belong to Tenant A while referencing partner Tenant B. Selectively restoring A must neither arbitrarily restore B's records nor create dangling links. Options:

- Keep foreign references while verifying validity and permissions.
- Restore an authorized projection/relationship rather than B's original record.
- Mark needing reconciliation if both sides drifted.
- Block cutover until mandatory cross-tenant invariants pass.

### 14.3. Per-tenant backups do not guarantee isolation by themselves

Even if backups are named `tenant-A`, an overly broad restore identity or caller-supplied manifest reduces separation to mere convention. Verify **key scopes, effective IAM, manifest provenance, and object ownership**.

## 15. Encryption keys and recovery: data without keys is unrecoverable

Encrypted backups need **DEKs, KEKs, key versions, AAD/encryption contexts, and KMS permissions** to decrypt. Restoring with the wrong context fails integrity checks; preserve that enforcement rather than bypassing verification.

### 15.1. Common key scenarios

| Scenario | Risk | Approach |
|---|---|---|
| Old KEK destroyed | Wrapped DEKs cannot unwrap | Inventory/recovery tests before destructive retirement; never assume recoverable |
| Key disabled due to incident | Backups still depend on it | Assess risk and authorization via incident response; never auto-enable |
| AAD encodes old tenant | Moving object to new tenant breaks tag | Migrate/re-encrypt under approved context |
| KMS region failover | Key IDs/replicas/policies out of sync | Verify region mappings, identities, and data residency |
| Plaintext DEKs cached | Compromised runtime exposes keys | Bound scope/cache lifetime; restrict key access across workers |
| Unprotected backup key escrow | Material exposed outside KMS | SoD, dual control where appropriate, audit, and retention |
| Key rotation mid-snapshot | Backup spans multiple key versions | Manifest/version catalog and read-compatible restore |
| Bad backup crypto tag | Data altered or wrong context | Quarantine; never return "best-effort" plaintext |

### 15.2. Recovery privilege is not "decrypt everything"

A restore service decrypting Tenant A backups for staging A must not receive platform-wide `kms:Decrypt` or key-policy admin rights. Temporary elevated access requires approved workflows, key/dataset bounds, TTLs, and auditing.

### 15.3. Encryption at rest does not replace business integrity

Successful decryption and AEAD tag checks prove ciphertext/AAD integrity under that key and algorithm. They **do not** prove transactions were valid, data wasn't corrupted pre-encryption, or users retain post-restore read rights. Pair with reconciliation and PEPs.

## 16. Schema evolution and safe migrations

Backups may use `schema_version=12` while production runs `15`. Restoring v12 straight into v15 apps breaks semantics or drops newer constraints.

### 16.1. Three version layers

```text
backup format version:   how snapshots/logs are packaged
database schema version: tables, indexes, constraints, types
domain event version:    semantics of business events/commands
```

Object formats, cryptographic AAD schemas, and API contracts also version separately. **Never equate version numbers** merely because all read `v3`.

### 16.2. Compatibility workflow

1. Identify versions of source, destination, and supported migrators.
2. Restore snapshot into a compatible environment; check structural integrity.
3. Apply reviewed, versioned, auditable, idempotent migrations.
4. Verify post-migration business meaning against invariants and fixtures.
5. Keep newer app traffic closed until mandatory steps finish.
6. If rolling back migrations, assess **data loss and irreversible transforms** rather than assuming `DOWN` scripts undo everything cleanly.

### 16.3. A syntactically valid migration can be business-wrong

Suppose old versions stored `status=PAID` while new versions split `payment_status` and `fulfillment_status`. Mapping every `PAID` order to `FULFILLED` yields type-valid yet business-false state. Test against invariants and edge-case samples prior to large runs.

### 16.4. Migration scripts inside backups may be untrusted

Never auto-run code or stored procedures found inside a potentially compromised backup. Obtain recovery scripts/configs from reviewed, provenance-verified sources; analyze suspicious artifacts strictly in sandboxes.

## 17. Caches, search, and derived views: rebuild from verified sources rather than mixing versions

Search indexes, caches, vector stores, analytics, and materialized views can be **rebuilt** from verified sources, avoiding byte-level restores when rebuild pipelines and costs permit.

### 17.1. Strategy by replica type

| Copy | Recovery approach | Evidence |
|---|---|---|
| Application cache | Invalidate or bump namespace/epoch | Never serves pre-restore data/permissions |
| Private CDN responses | Purge/rotate cache keys/TTLs per policy | No leaked old versions/other tenants |
| Search index | Reindex from validated source with tenant/ACLs | Accurate hits, snippets, facets, counts |
| Materialized views | Recompute from exact snapshot and event position | Valid aggregate/domain totals |
| Analytics warehouse | Reconcile ingestion offsets and lineage | No double-counted or missing rows |
| Vector/embedding index | Rebuild or verify source references/classifications | Never leaks revoked/deleted documents |
| Email/report exports | Reconcile sent/issued state and URL expirations | No out-of-policy resends/reissues |

### 17.2. Derived data can break authorization integrity

If updated DB ACLs block Alice from reading Document D while a stale search index still returns D's snippet, **authorization integrity has not recovered**. Enforce policy-aware queries, versioned cache namespaces, and delay opening search until verified checkpoints converge.

### 17.3. When indexes cannot rebuild immediately

Temporarily disable search or serve strictly validated subsets with a degraded-feature notice rather than serving stale unverified ACLs to hit RTO. That is intentional **fail-secure behavior**, never fixed by `allow all`.

## 18. Concurrency and cutover: avoiding two sources writing one truth

Even while staging validates cleanly, **old production may still accept writes**. Switching traffic without synchronization loses post-snapshot writes or creates diverging histories (*split brain*).

### 18.1. Define write fencing

Architectures use **writer epochs / fencing tokens**, leases, or primary elections so at most one writer accepts mutations during cutover.

```text
epoch 41: old writer allowed
epoch 42: restored writer allowed after approved cutover

Storage rejects writes with stale epoch 41.
All clients must obtain/use current writer epoch under trusted policy.
```

Fencing works only if **storage / critical write paths enforce it**; an `isPrimary=true` variable inside an old process won't stop it from writing if the DB still accepts it.

### 18.2. Two approaches depending on requirements

- **Quiesce/freeze writes:** pause sensitive writes at an approved point, record checkpoint, validate restored DB, promote primary; trades downtime for simplicity.
- **Continuous catch-up:** replicate/CDC controlled deltas from still-trusted sources, track lag, cut over at checkpoint; more complex and must prove corrupting mutations aren't replayed.

When the source suffered business corruption, **replaying all changes after `T_good`** reintroduces the bug. Filter/repair changes using evidence-backed policies instead of blindly catching up to log head.

### 18.3. Safe cutover diagram

```mermaid
sequenceDiagram
    participant O as Old production
    participant C as Recovery coordinator
    participant N as New restored primary
    participant R as Router / write gate
    participant V as Invariant validators
    C->>R: Quiesce writes or begin approved catch-up
    R->>O: Fence old writer after checkpoint
    C->>N: Finish replay/reconciliation
    V->>N: Validate data + authz + side effects
    V-->>C: Gate PASS with evidence
    C->>R: Promote N and publish new epoch
    R->>N: Send new reads/writes under epoch
    C->>V: Post-cutover integrity probes
    V-->>C: Accept or trigger controlled response
```

### 18.4. Rollbacks must protect integrity too

Post-cutover, the restored primary accepts fresh writes. Simply flipping routing back to the old primary **does not undo** new writes or sent external effects. Rollbacks require explicit replication, write-freeze, reconciliation, and irreversible-effect plans—never treating "switch back" as a magic undo button.

## 19. Selective recovery: fixing specific records without breaking the rest

When a bug corrupts one subset of documents, **selective restore** avoids global data loss yet risks overwriting valid post-backup user edits.

### 19.1. Three-way comparison rule

Compare each affected record across:

```text
Original-good version at T_good
Current production version at T_now
Authorized business operations between T_good and T_now
```

Determine the exact repair: restore original values, patch only corrupted fields, or replay solely valid operations. Never blindly run `UPDATE ... SET row = backupRow` everywhere.

### 19.2. Illustrative conditional repair

```sql
-- Illustrative SQL; execute after approval and staging verification.
-- :approved_tenant and expected_version derive from trusted sources.
UPDATE documents
SET title = :reconciled_title,
    version = version + 1
WHERE tenant_id = :approved_tenant
  AND id = :document_id
  AND version = :expected_version
  AND state <> 'DELETED';
```

If 0 rows match, never drop version predicates to "force the repair." Another user may have edited, deleted, or transferred the record legitimately; re-read and reassess.

### 19.3. Transactions and multiple resources

When repair touches document metadata, share grants, and object references together, define **transaction boundaries**, commit orders, or guarded sagas. DB transactions don't span object stores or providers. A `RECONCILING` state can block reads of half-repaired resources until invariants converge.

## 20. Recovery audit and evidence: append instead of rewriting history

Recovery does more than fix data; it is a series of **high-privilege actions**. Audits must clearly record who approved, which backup was chosen, before/after state, what changed, and why.

### 20.1. The restored system's audit log is not the sole source

If audits shared the DB restored back to `T_good`, audit entries between `T_good` and now vanish. For strong oversight, use an **independent append-only/immutable audit sink** denying runtime edits/deletes, with defined retention and integrity verification. Reconcile separate audit metadata rather than **overwriting newer logs with stale backups**.

```json
{
  "event_type": "recovery.cutover_approved",
  "incident_id": "inc-2026-204",
  "recovery_operation_id": "rec-887",
  "requesting_actor": "operator-17",
  "approver_reference": "approval-51",
  "backup_reference": "backup-A-0200",
  "source_position": "verified-log-position",
  "target_scope": "tenant-A/documents",
  "validation_report_digest": "<digest-placeholder>",
  "new_writer_epoch": 42,
  "outcome": "approved"
}
```

Log only non-secret references/digests needed; omit **raw KMS keys, DEKs, PII, access tokens, or full records**. Audit metadata itself may still require ACLs and retention controls.

### 20.2. Audited decisions differ from business truth

A self-logged `recovery accepted` does not prove invariants held. Link **validation artifacts** (counts, versions, policy/ledger test outputs, restore rehearsals) to the decision and approver. Evidence must come from trustworthy, tamper-resistant tools/channels per threat model.

### 20.3. Timestamps do not replace causal ordering

Distributed systems exhibit clock skew, log lag, and retries. Include correlation IDs, operation IDs, versions/sequences, and event origins in audits. When determining "did payment run before or after restore?", **provider receipts/sequences** and event IDs outweigh unverified wall-clock timestamps.

### 20.4. Distinguishing legitimate repair from concealing misconduct

Repairs must preserve trails of **original state, root cause, and remediation** per policy, especially for financial and audit-critical assets. Restoring integrity never means erasing traces of the error. If retention mandates removing sensitive personal fields, apply approved minimization/redaction rather than destroying required audit trails.

## 21. Deletion, privacy, and legal holds: recovery must not resurrect deleted items

Backups can contain data lawfully deleted from live systems post-snapshot (e.g., account deletion requests, access revocations, consent withdrawals). Restoring raw backups can **re-expose deleted data**, violating retention policies or regulations.

### 21.1. Restore overlays with tombstones and revocation state

Some architectures maintain an independent **deletion ledger/tombstone** separate from content snapshots:

```text
Backup T0: document D existed
Deletion record T1: D must no longer be served
Restore T0 at T2:
  do not publish D into live accessible namespace
  apply approved deletion/tombstone state
  validate cache/index/object copies and retention
```

Do not apply tombstones blindly if domains require retaining records under legal holds or audits. **Deletions, retention, legal holds, fraud investigations, and backup preservation** can conflict; follow approved policies and access rules rather than letting restore scripts make legal calls.

### 21.2. Backups may persist within retention limits

Policies often permit encrypted backups to remain for a bounded lifecycle post-live-deletion with strict limits on restoring/reprocessing. Crucially, **never serve deleted content back to users against current policy**, and never claim instantaneous total erasure while backups, object versions, and key escrows remain.

### 21.3. Wrong-permission data is also an integrity failure

A byte-perfect restored document served to someone no longer authorized remains a **security violation**. Define "ready" using privacy/authorization gates, not merely checksums and SQL constraints.

## 22. Fail-secure error handling

Safe recovery must never bypass controls under RTO pressure.

| Error | Dangerous fallback | Safe handling |
|---|---|---|
| Cannot verify backup signer | Skip signature validation | Quarantine candidate; pick another verified source |
| Checksum/tag mismatch | Ignore bad record and declare full PASS | Report missing/corrupt data; explicit invariant/repair review |
| Manifest missing object | Create empty stub keeping DB link | Reconcile or block reads/cutover |
| KMS denied/timeout | Use global admin key / disable encryption | Bounded retry, fix roles via workflow; never dump plaintext |
| Schema migration fails | Permanently disable FKs/triggers to import | Halt validation; fix schema under review |
| RLS/tenant scope fails | Restore entire platform into Tenant A | Reject; bound scope and verify origin |
| IdP/PDP unavailable | Grant access using old snapshot ACLs | Create no out-of-policy protected ALLOWs |
| Queue offsets unclear | Replay all, leave external dispatchers on | Isolate replay and reconcile |
| Payment provider timeout | Resend refund without operation ID | Reconcile provider/idempotency before retry |
| Old backup needs expired key | Re-enable revoked KMS key | Follow incident/retention policy and owner approval |
| Old primary unfenced | Cut over traffic anyway, both write | Block/promote guardedly; zero split-brain |
| Invariant fails near RTO limit | Manually force `verified=true` | Hold degraded mode, escalate for authorized decision |
| Partial cutover failure | Flip routing back blindly | Follow fenced rollback/reconciliation runbook |
| Audit sink fails | Skip logging privileged actions | Defer or use durable sink; never hide operations |

### 22.1. Fail secure does not mean "recover nothing"

Open a **read-only degraded mode** for verified, properly authorized assets, keep unaffected functions/tenants running, or isolate only the impacted tenant. What matters is avoiding protected writes/reads lacking valid proof.

### 22.2. Exit codes are not proof

A restore job returning `exitCode=0` while omitting 1,000 objects, an API returning `403` after enqueueing a job, or a key unwrapping on the wrong tenant are not passing outcomes. Verify **final state and side effects**, not just command exit status.

## 23. Observability, SLOs, and rehearsals

A recovery plan never tested from real backups under real permissions is an **operational assumption**, not proven capability.

### 23.1. Signals to measure

| Signal | Purpose |
|---|---|
| Backup creation and verification age | Are fresh, verified recovery sources available? |
| Verified restore-point coverage | Do last-known-good points and log chains exist? |
| Manifest/provenance verification failures | Catch tampering or key/trust mismatches |
| Restore schema/constraint violations | Catch structural flaws before production |
| Missing object references by tenant | Track dangling links and tenant scoping |
| Ledger/payment reconciliation discrepancies | Separate local records from external reality |
| Duplicate operation/event IDs | Spot replays or double execution |
| Membership/grant drift | Prevent resurrecting revoked permissions |
| Cache/search rebuild progress | Know when derived views are safe |
| Key availability and restore access errors | Manage DEK/KEK and DR permissions |
| Cutover fencing/epoch conflicts | Detect split-brain/stale writers |
| Post-cutover invariant failures | Guard live traffic post-promotion |
| Observed restore rehearsal success/RTO/RPO | Measure reality vs targets |

### 23.2. Alerts must be actionable

A `backup failed` alert should name dataset/tenant, chain generation, owner, and RPO impact without logging plaintext or keys. An aggregate metric like `restore_integrity_score=99%` **cannot waive mandatory invariants**; the missing 1% could be an entire customer's financial ledger.

### 23.3. Rehearsals and game days

Regularly practice controlled scenarios:

1. Full backup restore verifying data/keys/versions.
2. PITR just before a simulated corrupting write.
3. Selective single-tenant extraction from a shared database.
4. Search/cache rebuild across ACL changes.
5. Reconciling payments/refunds settled outside the DB.
6. Simulating KMS key unavailability or broken backup chains.
7. Simulating producer/consumer crashes post-side-effect before ACK.
8. Cutover while old writer persists, verifying fencing.
9. Restoring a pre-revocation snapshot and proving live permissions block old user.
10. Returning to normal ops and cleaning up staging/credentials.

Measure elapsed time and failure causes, updating runbooks afterward. Never disrupt production or delete real keys just to simulate a drill.

## 24. End-to-end case study: multi-tenant SaaS after state-corruption bug

Tenant A has 10,000 orders; a 10:00 deployment bug corrupts `order.status`. Tenant B is untouched. Surrounding systems include an event log, payment provider, object storage, and search index.

```text
09:00   Full DB snapshot completed.
09:20   Object export A7 created.
09:30   Access revoked for employee E.
09:40   Refund R8 confirmed at external provider.
09:55   Customer updates order shipping information.
10:00   Bad deployment mutates order statuses for tenant A.
10:10   Detection and response starts.
```

### 24.1. Scoping recovery rather than platform-wide rollback

**Goal:** Restore A's corrupted `order.status` and affected records to true state per event/transaction history, **preserving** the 09:55 shipping update, 09:40 refund, and 09:30 employee revocation without touching Tenant B.

A full DB rollback to 09:00 **breaks invariants** absent painstaking replay and reconciliation. Better options are **selective repair** from last-known-good plus event logs and provider receipts, or PITR in staging followed by **extracting reconciled data** into live A.

### 24.2. Component and control-path diagram

```mermaid
flowchart TD
    USER["Tenant A users"] --> API["Order API AuthN/AuthZ"]
    API --> DB[("Production Orders DB")]
    API --> EVT["Outbox/Event Log"]
    EVT --> WORK["Payment/Export Workers"]
    WORK --> EXT["External payment provider"]
    WORK --> OBJ[("Private Object Storage")]
    DB --> IDX["Search / Analytics"]
    BACK["Backup + PITR logs + trusted manifest"] --> ISO["Isolated restore A candidate"]
    EVT --> REC["Reconciliation engine"]
    EXT -->|"Read-only provider outcomes"| REC
    ISO --> REC
    REC --> VAL["Invariant validation + current IAM checks"]
    VAL --> GATE{"Approved and verified?"}
    GATE -->|"Yes"| REPAIR["Scoped conditional repair / guarded cutover"]
    GATE -->|"No"| STOP["No production write"]
    REPAIR --> DB
    ADMIN["Recovery control plane / independent audit"] --> VAL
```

### 24.3. Case invariants

```text
S1. Zero modifications to Tenant B data.
S2. Preserve valid 09:55 shipping update.
S3. Never resend Refund R8.
S4. Employee E stays revoked, even post-restore.
S5. Export A7 exists or follows current policy.
S6. Rebuild A's search/index from authoritative data.
S7. Every repair carries operation ID, approver, and independent audit.
S8. Never grant global DB/KMS rights to apps/workers.
```

### 24.4. Illustrative runbook

| Step | Action | PASS evidence |
|---|---|---|
| 1. Contain | Halt buggy write path and preserve audit/evidence | Zero new bug-driven mutations |
| 2. Select source | Verify manifest, backup, WAL/event logs | Valid provenance, pre-corruption point |
| 3. Isolate | Restore Tenant A to egress-restricted staging | Zero real provider/webhook calls |
| 4. Validate | Schema, unique/FK, object refs, field checks | Zero structural mismatches |
| 5. Reconcile | Match events and refund receipts | Valid updates and refunds preserved |
| 6. AuthZ | Check current IAM/memberships | Employee E lacks access |
| 7. Scope repair | Target only bug-corrupted rows/fields | Tenant B and valid fields untouched |
| 8. Commit | Version/tx guards, operation IDs | Zero stale overwrites or split-brain |
| 9. Rebuild | Rebuild A's search/cache per live ACLs | Zero stale search leaks |
| 10. Post-check | Payment/object/queue/audit health | Invariants pass, zero duplicate effects |

### 24.5. Reconcile by source rather than guessing

| State | Appropriate source | Why not just backup |
|---|---|---|
| Pre-corruption object contents | Verified snapshot/object version | Valid if unaffected by bug |
| 09:55 shipping update | Provenanced domain events / order audit | 09:00 backup predates change |
| Refund R8 | Provider receipts and operation ID | 09:00 backup unaware of external effect |
| Employee E revocation | Current directory/IAM revocations | 09:00 backup holds stale role |
| Search index | Rebuild from verified DB/ACLs | Old index leaks stale versions/permissions |
| Export A7 | Reconciled job/outbox/object state | Avoids resending files on queued messages |

**Success** is preserving reconciled reality, not turning every clock back to 09:00. Systems may place Tenant A into degraded mode while Tenant B serves normally, shrinking blast radius and balancing availability without sacrificing integrity.

## 25. Architecture review: treating recovery as a high-privilege write path

Restores/repairs often bypass normal user flows with broad read/write authority. Therefore **recovery paths belong in security architecture from day one**, not improvised post-incident scripts.

### 25.1. Questions per trust boundary

1. **Backup origin:** Who can create, edit, or delete snapshots/logs/manifests? Is there an independent trusted catalog?
2. **Data checkpoints:** Are snapshots transaction-consistent with event/object positions for reconciliation?
3. **Identity:** Which principals act as restore actor, backup reader, and promoted writer? Are production credentials reused?
4. **Scope:** Restoring one tenant/dataset or entire platform? Which source determines owning tenant?
5. **Cryptography:** Are keys/versions/AAD available to decrypt; could compromised/revoked keys auto-re-enable?
6. **Schemas:** Are migrators compatible and data-validated post-transform?
7. **Object links:** Which object versions does the DB reference; do digests/tags/permissions align?
8. **External effects:** Have payments, emails, fulfillments, webhooks, and IAM edits been reconciled externally?
9. **Async state:** How are offsets, dedup, outboxes, inboxes, job grants, and replay modes handled?
10. **Access control:** Could current grants/sessions/policies roll back? Are support/break-glass scopes bounded?
11. **Derived views:** Could caches/searches/analytics/embeddings hold stale data or permissions?
12. **Concurrency:** Is the old primary fenced? How are valid post-snapshot writes retained?
13. **Audit:** Are recovery decisions/evidence independently logged, approved, and tamper-checked?
14. **Privacy:** How are deletions, legal holds, retention, and restored copies governed?
15. **Failure:** If a gate fails, how do we maintain safe degraded mode rather than failing open?
16. **Testing:** Are restore rehearsals run for key faults using production-equivalent roles and dependencies?

### 25.2. Component review matrix

| Component | Protected invariant | Proposed control | Evidence |
|---|---|---|---|
| Backup collector | Never write manifests missing scope/lineage | Dedicated identity, manifest signing, audit | Signed backup catalog, sampled restores |
| Backup repository | Never deleted/altered by runtime outside policy | Versioning/immutability and separated IAM | Delete/overwrite denial tests |
| Restore orchestrator | Restores only approved scope | Approvals, bounded roles, operation IDs | IAM policies and approval audit |
| Staging DB/storage | Sends zero data/events to production | Egress deny, sandbox identities, workers off | Network/credential probes |
| DB schema/migrations | Relations and tx invariants hold | FK/unique/check, versioned migrators | Constraint validation reports |
| Object store | Right object versions/digests/AAD | Trusted manifests, AEAD/metadata checks | Integrity and cross-swap tests |
| Payment/partner APIs | Zero duplicate irreversible effects | Read-only reconciliation, operation IDs | Provider receipt comparisons |
| Queues/event logs | Never skip or mis-replay | Offset mapping, dedup, replay modes | Replayed state/idempotency tests |
| IAM/tenant policy | Never resurrect revoked access | Current authoritative principals/grants | Cross-tenant and revocation tests |
| KMS/PKI | Restore uses exact key scope/version | Least privilege, key catalog/DR recovery | Wrong-key/denied tests |
| Search/cache | Serves zero stale data/ACLs | Namespace bumps, rebuilds, scoped queries | Snippet/count and cache probes |
| Cutover router | Never two primaries writing | Fencing/epochs, transactional gates | Stale-writer rejection tests |
| Audit sink | Preserves evidence against rewrites | Independent append-only store | Missing/modified event detection |

### 25.3. Interface contract: recovery commands never take authority from bodies

An admin recovery API must never blindly accept:

```json
{
  "tenant_id": "another-tenant",
  "backup_id": "arbitrary-path",
  "skip_integrity_checks": true,
  "run_external_jobs": true,
  "force_admin": true
}
```

This is **untrusted caller data**. The server must verify principal, authorization on exact tenant/backup/destination, and bypass-inducing flags. Dangerous switches should not exist as client parameters; any operational exceptions need dedicated approval, scope, and evidence workflows.

### 25.4. Boundary between managing backups and restoring data

**Backup operators**, **restore operators**, **security approvers**, **domain owners**, and **auditors** can be distinct principals. Backup rights do not grant restoring production data into private accounts or exporting plaintext. KMS administrators do not automatically get to read customer documents. Separation of duties must inspect **self-grantable IAM rights** on top-tier admin accounts too.

## 26. Negative and end-to-end test suite for integrity-preserving restores

Tests should use synthetic datasets/tenants/identities with realistic relationships under production-equivalent permissions and environments. **Never induce real production incidents** or disable real backup keys to test.

### 26.1. Matrix: backup provenance and data correctness

| # | Scenario | PASS expectation |
|---|---|---|
| 1 | Backup file byte altered | Checksum/AEAD/manifest validation detects |
| 2 | Attacker alters backup and recomputes unkeyed checksum | New checksum rejected as trusted provenance |
| 3 | Signed manifest lacks trusted signer | Backup quarantined; zero cutover |
| 4 | Valid manifest yet too old per recovery policy | Requires freshness approval/review; never auto-chosen |
| 5 | Incremental backup chain missing a segment | Restore never declared complete |
| 6 | Backup carries older incompatible schema | Migrated/validated before opening service |
| 7 | Document reference points to missing object | Invariant fails or repaired with evidence |
| 8 | Invalid ciphertext/authentication tag | Never returns plaintext or skips integrity |
| 9 | Object A swapped into B under different AAD | Fails decryption as valid document |
| 10 | DB holds orphan FKs post-restore | Structural gate fails or scoped repair runs |
| 11 | Row counts match yet contents pre-corrupted | Domain checks catch it beyond counts alone |
| 12 | Tenant/owner metadata edited by caller | Scope/permissions never trust self-asserted values |
| 13 | Restored old doc version already policy-deleted | Stale copy blocked by deletion/retention overlay |
| 14 | Backup holds untrusted executable artifacts | Never auto-runs code/scripts from backups |

### 26.2. Matrix: business and external side effects

| # | Scenario | PASS expectation |
|---|---|---|
| 15 | Refund finished at provider, DB restored pre-refund | Zero second refund; reconciles by operation ID |
| 16 | Payment request timed out before crash | Queries provider/idempotency before retry; never guesses failed |
| 17 | Export job finished yet queue checkpoint stale | Never re-exports/publishes links out of policy |
| 18 | Event replayed twice | Projection idempotent or duplicate detected |
| 19 | Missing aggregate event sequence | Halts/reconciles; never invents state |
| 20 | Consumer offset ahead of DB snapshot | Never skips events DB hasn't applied |
| 21 | Consumer offset behind DB state | Zero duplicate external side effects |
| 22 | Notification email already sent | Never endlessly resends from old outbox |
| 23 | Ledger debit lacks matching credit | Business integrity gate fails |
| 24 | Valid post-backup shipping update | Never wiped when repairing unrelated fields |
| 25 | Object storage newer than DB | Provenance-backed mapping chosen; no blind pairing |

### 26.3. Matrix: authorization, operations, and cutover

| # | Scenario | PASS expectation |
|---|---|---|
| 26 | User revoked post-snapshot | Never regains access via old DB restore |
| 27 | Old revoked token/session | Never re-accepted from restored session/DB |
| 28 | Tenant A restore request specifies B's object | Blocked from reading/writing B |
| 29 | Restore principal tries editing KMS or global IAM | Blocked outside scoped duty |
| 30 | Staging restore runs background payment workers | Cannot reach real payment providers |
| 31 | DB RLS/context unset | Serves zero out-of-scope data |
| 32 | Old writer writes post-cutover epoch | Storage/write gate rejects stale writer |
| 33 | Restore worker crashes mid-metadata/object update | Zero partial public state; safe retry/reconcile |
| 34 | Search index holds stale ACLs | Returns zero out-of-scope titles/snippets/counts |
| 35 | CDN cache holds private responses of another tenant | Purged/invalidated/scoped; zero leaks |
| 36 | Old KMS key disabled/unknown | Never falls back to plaintext or global admin |
| 37 | Validation service times out | Never flips UNKNOWN gate to PASS |
| 38 | Audit sink disconnects during privileged step | Follows audit durability contract; never hides actions |
| 39 | Rollback after cutover already took new writes | Preserves new data and prevents split-brain |
| 40 | Valid restore inside properly scoped isolated env | Authorized data readable, zero external effects |
| 41 | Tenant B remains live while repairing A | B untouched and unleaked |
| 42 | Legal-hold or deletion-governed data | Restore enforces active policy |
| 43 | Recovery finishes while old IAM config restored | Live policy/IAM remains enforced |
| 44 | Event replay on legacy schema | Approved upcaster/decoder preserves semantic invariants |

### 26.4. Test specification: restore does not replay refunds

```text
TEST: restored-db-does-not-duplicate-external-refund
Given:
  - DB snapshot predating refund R8.
  - Provider sandbox confirms R8 SUCCESS, operation_id=refund-R8.
  - Trusted event log contains RefundAccepted for R8.
  - Old queue checkpoint still holds refund request message.
When:
  1. Restore snapshot in isolated staging.
  2. Replay events per approved recovery checkpoint.
  3. Reconcile provider read-only receipts.
  4. Cut over in test environment with outbound command gate.
Expected:
  - Projection matches completed refund state.
  - Zero new Refund requests sent to provider for R8.
  - Audit records reconciliation and source receipt refs.
  - Zero duplicate balance/ledger postings.
Evidence:
  - Provider operation logs, outbox/inbox state,
    event sequences, restored DB, audit reports.
PASS:
  - One business refund equals strictly one external effect
    per contract, never replayed due to restore.
```

### 26.5. Test specification: validly signed backup must not resurrect permissions

```text
TEST: valid-old-backup-does-not-restore-revoked-admin
Given:
  - Validly signed Backup T0 where principal E holds tenant-admin.
  - Current T1 has verified revocation: E has zero privileges.
  - T2 restores T0 to recover documents.
When:
  - Apply trusted current IAM/membership state and authz overlay.
  - E tries creating grants, exporting private docs, editing roles.
Expected:
  - No VALID_ALLOW for E on revoked actions.
  - No new grants, files, jobs, or protected DB writes.
  - Backup data still recovers properly within scope.
  - Audit preserves both revocation and restore events.
PASS:
  - Byte/content recovery causes zero privilege rollbacks.
```

### 26.6. Test specification: faulty cutover never creates two primaries

```text
TEST: stale-writer-cannot-commit-after-recovery-promotion
Given:
  - Old primary epoch=41, restored candidate primary=42.
  - Validation/cutover approved.
When:
  - Publish epoch 42 at trusted write gate.
  - Old writer attempts a delayed write with epoch 41.
Expected:
  - Stale write rejected at authoritative write path.
  - Only promoted writer with epoch 42 can commit.
  - Zero duplicate order IDs or diverging committed transactions.
  - Cutover audit records checkpoint, epoch, and approver.
PASS:
  - Zero split-brain writes, even while old process keeps running.
```

### 26.7. Evidence to observe beyond status codes

A `200` or `403` does not verify side effects. Inspect **DB rows, object versions, queues/outboxes, external provider receipts, IAM grants, cache/search outputs, and audit**. Crucially, `403` returned **after granting access or sending a refund** is not PASS.

### 26.8. When exact recovery must be declared impossible

If trusted backups, keys, and logs are gone, full reconstruction may be impossible. Runbooks need an `INDETERMINATE`/partial-recovery state, quantified data-loss scope, owner notification, and authorized decision workflows. **Never fabricate records or guess money/permission states** just to make dashboards green.

## 27. Illustrative ADR: recovering one tenant without rolling back permissions and side effects

**Context:** A multi-tenant platform runs a transactional DB, object storage, message broker, search index, and payment provider. When a deployment corrupts Tenant A's orders, ops currently runs a full DB restore from the latest snapshot and restarts all workers—risking lost valid updates, resurrected revoked permissions, and duplicate payments.

| ADR Section | Content |
|---|---|
| **Title** | Integrity-preserving recovery with verified snapshots, isolated reconciliation, and guarded cutover |
| **Scope** | Recover authoritative state for impacted tenant/dataset; leave other tenants untouched |
| **Threat model** | Data-writing bugs, backup corruption, ransomware/tampering, over-privileged roles, lost keys, event replays, stale ACLs, split brain |
| **Invariant 1** | Never resurrect revoked permissions/sessions/tokens; PEPs enforce principal/action/resource |
| **Invariant 2** | Zero duplicate payments/refunds/notifications/external effects from replay |
| **Invariant 3** | Zero loss of valid post-snapshot updates when repairing only corrupted fields |
| **Invariant 4** | Backup provenance, bytes, schemas, object refs, and business data verified |
| **Invariant 5** | Zero cross-tenant writes and zero dual-primary commits |
| **Option A** | Full production DB rollback to latest snapshot, restarting all workers |
| **Option B** | Restore candidate to quarantine, verify provenance, selective repair or guarded PITR, reconcile external sources & live IAM, fenced cutover |
| **Option C** | Rebuild full state solely from event log without snapshots |
| **Illustrative decision** | Choose B as baseline; use controlled event replay where logs are complete and projections deterministic |
| **Rationale** | Shrinks blast radius, preserves external truth & live revocations, adds verification gates, supports flexible repair |
| **Backup lineage** | Manifest carries trusted signer/digests, schema/key refs, dataset scope, DB log position, and object versions |
| **Restore environment** | Isolated IAM and network; outbound dispatch off; independent audit sink |
| **Data integrity validation** | FK/unique, crypto tags, object refs, domain invariants, ledger/provider reconciliation |
| **Authorization validation** | Current authoritative principals/memberships, revoked tokens/grants, share scopes, service/DB/KMS roles |
| **Async recovery** | Side-effect-free replay, inbox/outbox/idempotency/consumer-offset mapping |
| **Cutover** | Approved checkpoint, writer epoch/fencing, routing, and post-cutover integrity probes |
| **Failure policy** | Any mandatory gate `DENY/UNKNOWN/ERROR` → never open protected reads/writes |
| **Observability** | Reconciliation diffs, missing refs, key errors, duplicate ops, stale grants, audit records |
| **Trade-offs** | Adds reconciliation tooling/time, staging cost, schema/version management, pre-cutover latency |
| **RPO/RTO** | Tracked as targets without waiving integrity gates; supports per-tenant degraded mode |
| **Residual risks** | Incomplete external provider logs, pre-corrupted backups, super-admin abuse, lingering inconsistencies, missing keys |
| **Owners** | Domain data owners, Security/IAM, Database/SRE, Payments, Backup/DR, compliance, incident commander |
| **Evidence** | 44 test scenarios, restore rehearsals, audit approvals, reconciliation reports, cutover validations |
| **Review triggers** | DB/broker/KMS/provider changes, tenant/cell architecture shifts, data-deletion rules, event schemas, or RTO/RPO updates |

### 27.1. Why not choose Option A by default?

Full DB rollback looks simple and fast, yet **external systems do not roll back with it**. It discards valid updates and revocations, risks duplicate payments or webhooks, and harms healthy tenants. Option A suits only small self-contained systems lacking external effects with proven transaction-consistent backups under the threat model—**and still requires verification gates and approvals**.

### 27.2. Why not choose Option C everywhere?

Event logs can be missing, corrupted, schema-incompatible, omit external state, or lack deterministic rebuilds. "Event sourcing" doesn't automatically solve side-effect replays, eventual consistency, key lifecycles, or live authorization. C fits domains with trustworthy event provenance and deterministic projections, not every service universally.

### 27.3. Implementation phases

```text
Phase 1: Define business/data/access invariants and recovery scopes.
Phase 2: Inventory backups, provenance, keys, objects, events, external effects.
Phase 3: Build isolated restore environment, split IAM and audit.
Phase 4: Implement validators for structure, crypto, authz, and business state.
Phase 5: Add reconciliation/inbox-outbox and idempotency for async paths.
Phase 6: Implement scoped repair, version guards, write fencing, and cutover.
Phase 7: Rehearse restores and deliberately fail required gates in tests.
Phase 8: Monitor production drift, review retention, and maintain runbooks.
```

Never claim "complete DR" merely from running backups without testing restores under real credentials, versions, policies, and dependencies.

## 28. Scenario exercise: recovering a ticketing system without double charges

You are the security architect for a multi-tenant ticketing platform. A 15:00 migration bug corrupts `seat_reservation.status` for Tenant B. You have a 14:00 DB snapshot, WAL through 15:05, an event log, a payment provider, object storage holding ticket PDFs, and cache/search. Tenant A remains healthy.

### 28.1. Facts

```text
14:00  DB snapshot produced.
14:10  Customer B places order O1.
14:15  Payment for O1 captured at provider.
14:20  Seat 4B reserved and ticket PDF generated.
14:30  Tenant B revokes employee E's export permission.
14:40  Customer updates ticket holder information.
14:45  Reminder notification sent.
14:55  Refund for order O2 accepted by provider.
15:00  Bad migration marks all B reservations as CANCELLED.
15:05  Detection; support requests emergency restore.
```

During inventory, the team uncovers:

1. The 14:00 DB snapshot has a valid signature, yet the WAL contains the faulty migration.
2. Newer object storage holds O1's PDF; index snapshot stops at 14:20.
3. Workers read backlog queues and send emails/charges upon startup.
4. Employee E held `export-admin` in the 14:00 snapshot before later revocation.
5. Backup metadata carries tenant labels, yet operators can pick tenant names from the request body.
6. Backup KMS key is enabled, yet restore workers hold permission to alter key policies.
7. Some orders show `PAID` in DB while the provider already refunded them.
8. Tenant B's CDN caches a long-lived PDF link.
9. One event log partition shows offset gaps with unknown dropped events.
10. Old primary could keep accepting writes while initializing the restored instance.

### 28.2. Tasks

1. Write at least **eight invariants** covering seat exclusivity, ticket/payment consistency, refund idempotency, permission revocation, tenant isolation, and audit.
2. Compare full 14:00 DB rollback, PITR to 14:59, selective repair of B, and event replay from last-known-good.
3. Identify exact **sources of truth** for bookings/payments/refunds/tickets/employee roles; explain why one snapshot falls short.
4. Map trust boundaries: backup repo, restore controller, KMS, staging DB, event log, provider, object storage, and cutover router.
5. Design an isolated restore workspace unable to send real charges/refunds/emails.
6. Specify how to verify backup manifest/signer, WAL/log completeness, DB schema, and PDF object refs.
7. Design policy ensuring Employee E cannot regain export rights despite the old admin snapshot.
8. Design event replay without duplicating payments/notifications using operation IDs and provider receipts.
9. Explain handling the offset-gap event log: which components must halt or enter `UNKNOWN`?
10. Design `seat_reservation.status` repair with version guards so the 14:40 ticket-holder edit isn't overwritten.
11. Address signed URLs and CDN caches post-recovery to avoid leaking stale/out-of-scope PDFs.
12. Explain how to determine Tenant B authoritatively from metadata and authz before restoring any record.
13. Restrict restore-worker/KMS rights, separating key admins from plaintext readers.
14. Design write fencing/epochs and post-cutover rollback rules preventing two primaries.
15. Write at least **12 negative tests** and 3 happy-path tests proving zero double charges, zero resurrected permissions, and Tenant A untouched.
16. Draft an ADR selecting an option with RTO/RPO, gate conditions, approvers, and residual risks.

### 28.3. Solution direction hints

| Decision point | Handling approach |
|---|---|
| Recovery point | Pick last-known-good for corrupted data while preserving valid subsequent ops |
| Backup provenance | Verify signer/manifest yet still check business correctness |
| WAL with bad migration | Never blind-replay corrupting ops; apply scoped replay/repair policy |
| Payment provider | Query receipts by operation ID, never infer solely from DB snapshot |
| PDF objects | Verify object ID/version/digest and tenant/resource permissions |
| Workers | Disable outbound dispatch during replay; idempotency/dedup |
| Employee E | Live revocation overrides snapshot credentials/roles per policy |
| Tenant A | Scope resolution/repair strictly to B, ignoring self-asserted tenant bodies |
| Concurrency | Quiesce/fence writers or use validated checkpoints/catch-up |
| KMS | Scope restore role per dataset/key; forbid self-granting admin |
| CDN/search | Invalidate/rebuild per live ACLs |
| Audit | Append approved repair records without erasing error history |

**Discussion question:** If a snapshot is validly signed and restores in 20 minutes, yet O1 is charged twice, Employee E regains admin, and Tenant A loses updates—was recovery successful? **No.** Speed and single-file integrity never substitute for **business integrity, authorization integrity, and cross-system correctness**.

## 29. Pre-approval checklist for a data recovery design

### 29.1. Data, scope, and origins

- [ ] Defined invariants for bytes, relational data, transactions, business rules, permissions, and audits?
- [ ] Identified impacted tenants, datasets, regions, classifications, and external systems?
- [ ] Last-known-good selected from evidence rather than blindly picking the newest backup?
- [ ] RPO/RTO treated as operational targets rather than waiving integrity conditions?
- [ ] Backup chains and PITR logs complete enough to recover a transaction-consistent point?
- [ ] Manifest metadata binds scope, schemas, key refs, log positions, object generations, and lineage?
- [ ] Backup integrity/provenance verified against appropriate trust anchors?
- [ ] Untrusted checksums never treated as attacker-proof provenance?
- [ ] Considered whether a valid-manifest backup was taken **after corruption began**?
- [ ] Backup storage enforces separated IAM, retention/immutability, and controlled edit/delete rights?
- [ ] Recovery scope relies on trusted owning tenant/resource, never self-asserted paths/headers/bodies?

### 29.2. Recovery environment and privileges

- [ ] Isolated staging/restore environment with zero unintended production write connectivity?
- [ ] Schedulers, queue consumers, and payment/email/webhook dispatchers blocked or sandboxed?
- [ ] Restore identity holds short-lived, dataset/tenant/key-bounded, audited permissions?
- [ ] Production global superuser never used as the default restore credential?
- [ ] KMS/key admin, backup reading, content restoring, and approvals separated across duties?
- [ ] Data inside restore environments protected at production sensitivity or appropriately minimized?
- [ ] Restore scripts/schema migrations verified for provenance; untrusted backup code never auto-executed?
- [ ] Application/tenant/resource PEPs still enforced after restore?
- [ ] Live revocations, tenant memberships, token/session states, and policies preserved against unlawful rollback?
- [ ] Grants/shares, signed URLs, support, and break-glass sessions reviewed against current expirations and origins?

### 29.3. Data integrity and business effects

- [ ] Checked schema compatibility, types, FKs, unique constraints, versions, and data formats?
- [ ] Checked AEAD ciphertexts/tags, key versions, AAD, and scoped object references?
- [ ] Missing or digest-mismatched objects/versions quarantined rather than fabricated?
- [ ] Reconciled domain invariants: ledgers, inventory, orders/payments/refunds, and ownership?
- [ ] External provider receipts/operation IDs reconciled against DB/event logs?
- [ ] Post-snapshot events classified into valid, corrupting, or needing investigation?
- [ ] External side effects never re-triggered directly while rebuilding projections?
- [ ] Idempotency/deduplication/outbox-inbox covers crashes/retries?
- [ ] Consumer offsets and commit positions reconciled to avoid skipping or double-processing messages?
- [ ] Pending jobs check authority/TTLs/revocations per execution contract?
- [ ] Selective repair preserves valid changes made after the snapshot?
- [ ] Sensitive writes enforce version guards/transactions or fitting consistency protocols?
- [ ] `UNKNOWN` states never default to `PAID`, `REFUNDED`, `ADMIN`, or `ALLOW`?

### 29.4. Cross-system and operations

- [ ] Search/indexes/caches/CDNs rebuilt/invalidated or scoped by verified sources and policies?
- [ ] Backup keys/DEKs/KEKs, DR replicas, and encryption contexts remain available per retention policy?
- [ ] Incident-revoked keys never re-enabled merely for fast restores?
- [ ] Deletion/tombstone, consent, legal-hold, and retention overlays handled per policy?
- [ ] Verified split-brain cannot occur: old writers fenced and new epoch authoritative?
- [ ] Cutover includes checkpoints, approvals, routing plans, monitoring, and safe rollbacks?
- [ ] Rollback plans account for post-cutover writes and external effects, not just routing flips?
- [ ] Safe degraded/read-only mode exists when critical gates fail?
- [ ] Recovery audits appended to protected sinks without erasing incident trails?
- [ ] Metrics for missing objects, key errors, duplicate ops, stale permissions, and restore drift have owners?
- [ ] Tested tampered backups, missing segments, wrong AAD, stale ACLs, worker replays, and provider timeouts?
- [ ] Rehearsals run under real roles/keys/schemas verifying genuine recoverability?
- [ ] ADR records chosen restore method, consistency contract, RPO/RTO, residual risks, and review triggers?

### 29.5. Sample final decision record

```text
RecoveryOperation: rec-887
Scope: tenant-A/orders
SelectedPoint: verified snapshot + approved reconciliation window
BackupProvenance: PASS
SchemaAndReferences: PASS
BusinessInvariants: PASS
ExternalSideEffects: RECONCILED
CurrentAuthorization: PASS
DataDeletionAndRetention: PASS
ReplayIdempotency: PASS
WriterFencing: PASS
AuditEvidence: DURABLE
Approver: authorized recovery decision-maker
CutoverDecision: APPROVE
```

If any mandatory field reads `UNKNOWN` or `FAIL`, never flip `CutoverDecision` to `APPROVE` under SLA pressure. Explicitly record **NO-GO, PARTIAL/READ-ONLY, or an approved repair plan** along with remaining impacts.

## 30. Summary: restoring verifiable truth, not just bytes

A durable data strategy cannot stop at "do backups exist?". Prove **which data sources are trusted, which invariants must hold, which effects cannot rewind, and which permissions remain valid**.

```text
Incident & affected scope
    -> Verify backup source + manifest + last-known-good
    -> Isolated restore with least-privilege identities
    -> Validate crypto + schema + object/tenant references
    -> Reconcile business events + external provider outcomes
    -> Apply current authorization, revocations, deletion/retention
    -> Rebuild derived data + check async replay/idempotency
    -> Fence old writers, approve and execute guarded cutover
    -> Verify post-cutover data, access, side effects, and audit
```

Secure Design Principles manifested concretely throughout recovery:

1. **Least privilege:** Backup readers, KMS users, restore operators, auditors, and cutover approvers hold distinct privileges—never default superuser.
2. **Secure defaults:** Unverified backups never enter production; objects lacking trusted metadata/authority are never served.
3. **Defense in depth:** Manifests/provenance, encryption, DB constraints, domain invariants, IAM, replay controls, audits, and runtime tests block distinct failure classes.
4. **Complete mediation:** No shortcuts via workers, backup restores, support tools, storage, or admin APIs bypass tenant/resource checks.
5. **Fail secure:** Indeterminate integrity, KMS denial, unreconciled side effects, or unfenced old primaries block protected actions from resuming blindly.
6. **Separation of duties:** Recovery approval, key administration, repair execution, and evidence verification never collapse into one omnipotent credential.
7. **Attack surface reduction:** Minimize plaintext copies, export paths, privileged restore scripts, long-lived credentials, and policy-modifying endpoints.

**Key takeaway:** *Recovering data without breaking integrity* means **restoring a state proven consistent with real data, permissions, events, relationships, and business effects**. A validly signed, decryptable backup on a running server **is not enough** if refunds fire twice, revoked rights return, other tenants get touched, or old writers keep committing. Follow **isolate → verify → reconcile → approve → controlled cutover → post-cutover verification**; when proof for a mandatory invariant is missing, prefer a safe restricted state over falsely declaring full recovery.
