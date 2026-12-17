# Protecting Backups and Snapshots

## 1. Backups and Snapshots Are Security Assets, Not Just Recovery Tools

In real systems, **backups** (recovery copies) and **snapshots** (point-in-time state captures) both preserve operational resilience and form **comprehensive copies of sensitive data**. A tightly locked-down production database whose copies sit in an overly permissive bucket, on personal devices, or inside test environments undermines every upstream protection control.

Consider a multi-tenant billing SaaS. Its primary database enforces service-level permissions, while database snapshots capture data across tenants A, B, and C together. If a monitoring operator can **take snapshots, share snapshots, restore them into a database they control, and read the restored copy**, they gain a data-access path bypassing the API's PEP entirely. Conversely, if all backups sit in the same account, under the same credentials, and within the same deletion blast radius as production, an operational error or compromised admin can **destroy both live data and recovery capabilities**.

These two opposing risks are equally critical:

1. **Copy leakage and abuse:** Backups hold PII, financial records, secrets, keys, audits, and configs; overly broad read/export/restore rights compromise confidentiality.
2. **Loss of recoverability:** Backups get deleted, tampered with, maliciously encrypted, corrupted, or become undecryptable/unrestorable when needed, breaking integrity and availability.

**Protecting backups and snapshots** therefore requires safeguarding **confidentiality, integrity, and availability**, ensuring **verifiable recoverability**, and governing permissions to **create, read, list, copy, share, alter retention, delete, restore, and manage keys**.

This lesson belongs to the **Data protection** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It applies the module's goals: **least privilege, secure defaults, defense in depth, fail secure**, identifying **trust boundaries, reducing attack surface**, and evaluating **secure recovery architectures prior to deployment**.

After this lesson, you will be able to:

- Distinguish backups, snapshots, replicas, PITR, object versioning, archives, and **genuine recoverability**.
- Build threat models spanning **paths from production to recovery vaults and from vaults back to runtime environments**.
- Design verifiable **backup identities, IAM, KMS, encryption, retention, immutability, multi-account isolation, and restore approvals**.
- Select mechanisms ensuring **consistency, RPO/RTO, integrity, and availability** per asset.
- Handle **data deletion, legal holds/retention, restoring old snapshots, multi-tenant data, and expired credentials** without resurrecting stale privileges.
- Practice **restore drills, privilege-escalation tests, fault injection, incident runbooks**, and transparent-tradeoff ADRs.

> **Rule:** Never equate "we have snapshots" with "we have secure backups." Recovery capability is sound only when copies are **protected, sufficiently consistent, isolated from key single points of failure, paired with usable keys/restore paths, and tested**.

## 2. Distinguishing Backup Mechanisms and Real Guarantees

These terms are frequently used interchangeably, causing architectural mistakes:

| Mechanism | What It Typically Does | What It Does Not Guarantee Alone |
| --- | --- | --- |
| **Backup** | Stores data/metadata for scheduled policy-driven recovery | Cleanliness, surviving decryption keys, or actual restorability |
| **Storage snapshot** | Captures volume/object/filesystem state at a moment | Application consistency, account isolation, or deletion resistance |
| **Database snapshot** | Captures/exports DB state at a checkpoint | Transaction-granular recovery or complete WAL/log chains |
| **Read replica** | Maintains near-real-time copy for reads or failover | Protection against bad deletes or ransomware (errors replicate immediately) |
| **PITR** (*point-in-time recovery*) | Recovers to a valid timestamp from base backups + transaction logs | Infinite history or intact log chains and keys |
| **Object versioning** | Retains multiple object revisions per storage rules | Independent backups, proper version policies, or protection from version deletion |
| **Archive / cold tier** | Long-term or low-cost storage | Fast RTO or instant data/key retrieval |
| **Immutable / WORM copy** | Restricts or blocks modification/deletion for a window per mode | Correctness of source data or immunity to all misconfigurations/privileges |
| **Offline / air-gapped copy** | Removes direct production control-plane connectivity | Freshness, automated testing, or effortless restoration |

A snapshot inside the same failure domain suits **deployment rollbacks or quick recovery from accidental deletes**, yet rarely defends against **cloud account takeover, control-plane compromise, or ransomware**. A synchronous replica immediately propagates destructive commands; it aids availability rather than replacing deep backup history.

### Three Separate Questions

1. **Recover what?** Data, schemas, transaction histories, object stores, configs, secret references, IAM policies, certificates, app artifacts, DNS/routing, audits?
2. **Recover from what?** Snapshots, full/incremental backups, log chains, object versions, cross-region/cross-account copies, offline media?
3. **Recover with what?** Restore identities and permissions, KMS keys, compatible tool versions, secure network zones, approved operators, runbooks, and tests?

If a backup holds an encrypted database whose **KMS key, trust store, or decrypt grant** vanished, the copy sits intact yet unusable. If a restore recovers rows while dropping **row-level security, tenant mappings, or current policies**, data resurfaces under wider permissions than intended.

## 3. RPO, RTO, and Recovery Scope Must Align with Business Needs

- **RPO (Recovery Point Objective):** Maximum acceptable data loss, typically expressed as lag from the incident to the latest recoverable point.
- **RTO (Recovery Time Objective):** Maximum acceptable downtime to restore a service capability to a defined operational state.
- **Retention:** Historical depth and duration copies are kept; never synonymous with RPO.
- **Recovery scope:** Restoring a single table, tenant, application, region, or full platform; costs and risks differ sharply.
- **Integrity objective:** Restored data must reflect a consistent business state, not merely valid byte counts.

### Example Target Check

A system takes a nightly full backup and keeps it for 30 days. If failure strikes at 18:00 with only the 00:00 full backup, actual RPO approaches **18 hours**; 30-day retention **does not make RPO 30 minutes**. Continuous transaction logs/PITR tighten recoverable points, yet still require verifying lag, log-chain integrity, and replayability.

| Assumed Asset | Recovery Target | Technical Verification |
| --- | --- | --- |
| Orders database | Tight RPO, strict transactional consistency | Base backup + WAL/PITR, checkpoint restore, integrity checks |
| Search index | Reconstructible from authoritative source | Rebuild logic, index mappings, tenant filters, rebuild time |
| Temporary report exports | Regenerable; short retention | Source data / approved projections; avoid backing up unneeded PII |
| Payment reconciliation | Zero misstated balances or duplicate charges | Provider references, event states, idempotency, reconciliation |
| Identity / IAM state | Zero resurrection of revoked users/keys/roles | Authority versions, post-restore reconciliation, trusted backups |

**Never invent universal RPO/RTO numbers.** Data owners, business continuity, and security must agree on tolerable loss/downtime, matching recovery mechanisms, and drill evidence.

## 4. Threat Model: Who Can Read, Alter, or Destroy Copies?

Analyzing backups goes far beyond API guards on live data. Examine every principal able to:

- Create or export snapshots from source systems.
- Copy snapshots to external projects, accounts, or buckets.
- Read backup objects or mount restored snapshots.
- Restore backups into weaker environments.
- Alter KMS key policies, grants, rotation, or deletion schedules.
- Alter lifecycle/retention, delete markers, versions, or legal holds.
- Grant permissions to other identities or mint restore credentials.
- Alter backup jobs/schedules, storage destinations, policies, or logs.
- Halt new backups, corrupt copies, or wipe recovery logs.
- Restore legacy snapshots containing deleted data or revoked admin keys.

### Adversary and Failure Categories

| Risk Source | Assumed Capability | Consequence |
| --- | --- | --- |
| External internet actor | Calls APIs; probes scoped export/restore bugs | Triggers or downloads cross-tenant backups |
| Compromised workload | Runtime credentials, service network | Reads backups/raw DBs if grants are too wide |
| Compromised CI/CD | Alters configs, artifacts, or backup scripts | Disables backups or redirects destinations/retention |
| Operator mistake | Holds certain restore/delete privileges | Restores to unsafe targets or loses copies |
| Compromised cloud/storage admin | Alters IAM/roles and vault policies | Deletes/copies backups and blocks recovery |
| Ransomware in production | Modifies/deletes live data and reachable shares | Encrypts both source and network-mounted backups |
| Vendor or backup service failure | Reads/holds copies per contract | Exposure, retention drift, or failed restores |
| Disaster or regional outage | Loss of dependent zone/region/account | Simultaneous loss of non-independent primary and backup |
| Logic bug / human error | Replicated bad deletes/updates | Recent backups hold corrupted state; older clean point needed |

### Critical Questions

1. If **production admin credentials** leak, can the attacker wipe every recovery point?
2. If an attacker controls the **backup account**, can they extract plaintext via KMS?
3. If a **database admin** creates a snapshot, can they share it outside the tenant/account?
4. If the backup account is locked out, is there a tested, isolated **emergency recovery path**?
5. If policy allows 30-day retention, do archive tiers or replicas keep data silently longer?
6. If a snapshot restores from before an identity incident, what stops revoked privileges from reactivating?

The most critical **trust boundaries** lie between **production data planes** and **backup control planes**, between backup storage and **restore environments**, and between **operators/CI** and key/retention systems. TLS/encryption never erases these boundaries because data is decrypted and accessed at destinations.

## 5. Data Flow Diagram: Sources, Copies, Keys, and Recovery Paths

~~~mermaid
flowchart LR
    USER[User / Tenant] -->|B1 Request| API[Application / PEP]
    API -->|B2 Scoped operations| DB[(Primary DB)]
    DB -->|B3 Base backup / snapshot| RUN[Backup Runner]
    DB -->|B4 WAL / log stream| LOGS[(Transaction Log Archive)]
    RUN -->|B5 Encrypted backup| VAULT[(Backup Vault)]
    RUN -->|B6 Inventory / checksum metadata| MAN[(Manifest Store)]
    VAULT -->|B7 Protected copy| DR[(Separate DR Account / Region)]
    KMS[Key Manager / KMS] -->|B8 Key-use grants| RUN
    KMS -->|B9 Restore decrypt| REST[Isolated Restore Environment]
    VAULT -->|B10 Approved restore| REST
    LOGS -->|B11 PITR chain| REST
    MAN -->|B12 Verify versions/hashes| REST
    REST -->|B13 Verified promotion| PROD[Recovery Production]
    OPS[Backup Operator] -->|B14 Scheduled backup control| RUN
    SEC[Security / Recovery Approver] -->|B15 Restore approval| REST
    RUN -.->|B16 Audit events| AUD[(Protected Audit)]
    REST -.->|B17 Audit events| AUD
~~~

**B1–B17 are illustrative boundaries.** Managed cloud backup services may not deploy a separate DB-reading runner as drawn; security events must still flow to an audit sink with independent permissions and retention. Redraw against your actual architecture and identities rather than trusting a service merely because it is named "Vault."

### Privilege Separation per Path

| Path | Desired Principal | Protections |
| --- | --- | --- |
| Primary → Backup runner | Backup workload identity scoped to target assets | Narrow DB/snapshot grants, issuer/audience/TTL |
| Backup runner → Vault | Job/prefix-scoped write/append | No default delete, retention override, or arbitrary reads |
| Vault → DR copy | Dedicated replication identity | Destination trust, KMS scoping, integrity verification |
| Vault → Restore | Dedicated restore principal, JIT and approved | Bounded recovery point/target, audited, never public |
| Restore → New production | Release / incident owner | Security gates, identity/policy/data reconciliation |
| Operator → Control plane | Schedule/job management without default plaintext | SoD against key usage, destructive ops, approvals |
| Security → KMS / IAM | Policy-bound grant and recovery key administration | Never unite create–read–delete–cover-up in one role |

**A principal permitted to create snapshots does not inherently need export, share, restore, or delete rights.** Where platforms cannot split these actions natively, document the limit and add **compensating controls** like separate accounts, approvals, JIT access, IAM conditions, auditing, and out-of-account monitoring.

## 6. Inventorying Backups and Snapshots: Beyond Counting Files or Buckets

A **backup inventory** catalogs sources, recovery points, and every downstream copy. One asset can span multiple artifacts: base snapshots, incrementals, transaction logs, manifests, indexes, object versions, and disaster-recovery (DR) copies. Knowing a bucket name does not tell you whether all restore dependencies exist.

### Fields to Record

| Attribute | Question |
| --- | --- |
| Asset / resource ID | Which database, schema, tenant, volume, bucket, namespace, or app? |
| Data owner / classification | Does it contain PII, payments, secrets, health data, source code, audits, or regulated data? |
| Scope / tenant | How many tenants sit in a cluster-level snapshot; can they separate on restore? |
| Recovery objectives | RPO, RTO, consistency, and co-restored application components? |
| Backup type & dependencies | Full, incremental/differential, WAL/PITR, object versions, config, and schema versions? |
| Source and destination | Account/project, region, vault/bucket, storage class, third-party processor? |
| Security principals | Who can create, list, read, share, copy, delete, restore, alter retention, or invoke keys? |
| Encryption and keys | Key ownership, KMS policies, key versions, algorithms/configs, cross-account grants? |
| Integrity evidence | Manifests, checksums, signatures/provenance, passed restore drills, error logs? |
| Retention / immutability | TTLs, lock modes, legal holds, minimum retention, lifecycles, and exceptions? |
| Recovery procedure | Restore runner/tools, app versions, approvals, secret refs, network segmentation? |
| Operational owner | Who handles alerts, restore drills, purge approvals, and failures? |

### Example Manifest Describing a Recovery Point

~~~yaml
# Illustrative example: not a specific backup vendor's schema.
recovery_point:
  id: orders-20261203-0200
  protected_asset: orders-primary
  tenant_coverage:
    mode: multi_tenant_database
    tenants: all-in-source
  classification: restricted
  created_at: "2026-12-03T02:00:00Z"
  backup_type: base_snapshot
  consistency: application_consistent
  database_checkpoint_ref: checkpoint-9233
  required_log_chain_ref: orders-wal-series-88
  source_environment: production
  destination:
    account_ref: independent-backup-account
    vault_ref: orders-vault
    region_ref: approved-dr-region
  encryption:
    required: true
    key_ref: backup-recovery-key-1
  retention:
    expires_after_policy: "30d"
    immutable_until_ref: retention-policy-42
  last_restore_verification:
    result: pending
  owner: data-platform
~~~

**Never accept `consistency: application_consistent` or `result: success` as proof** if self-asserted without verification. Manifests must be generated by trusted pipelines, tamper-protected, reconciled against **source checkpoints, integrity, and restore outcomes**, and flag missing transaction logs explicitly.

### Relationship to Data Minimization

When workloads only use a few fields, backing up entire multi-tenant clusters creates a **huge blast radius**. Yet volume/cluster backups may be the only practical way to hit RTO; therefore separate:

- **Recovery copies** needing full source consistency: enforce strict privileges, keys, and retention.
- **Analytics/export copies** serving queries: enforce projections, field reduction, and scoping.
- **Tenant-specific restores**: restore into an isolated zone and extract solely the target tenant rather than dropping full multi-tenant backups into that tenant's environment.

Never label a **multi-tenant backup** as belonging solely to Tenant A just because Tenant A requested a restore; snapshot permissions span multiple subjects' data.

## 7. Isolating Backups from Production Incidents and Ransomware

Recovery strategies typically rely on **multiple copies, distinct failure domains, and at least one recovery path unreachable from routine production privileges**. The familiar **3-2-1** mnemonic (multiple copies, diverse media/locations, off-site copy)—and modern variants adding immutability/offline copies and restore verification—are **heuristics, not guarantees**: three copies sharing one IAM admin or backup key can fail together.

### Failure Domain Tiers

| Isolation Tier | Risks Mitigated | Limitations |
| --- | --- | --- |
| Different volume on same host | Single-volume failure | Shared host/OS/credentials can destroy both |
| Different machine / zone | Hardware or zone outage | Same account admin, region, keys, or network |
| Different region | Regional outage | Account compromise, shared policies/KMS, broken replication |
| Separate account/project & IAM boundary | Bounds production credential blast radius | Organization/root trust and cross-account roles may stay overly strong |
| Dedicated recovery vault with retention lock | Blocks modification/deletion during window | Lock modes/retention must be verified; broad decrypt still leaks data |
| Offline or air-gapped | Cuts direct production API deletion paths | Logistics, copy age, RPO/RTO impact, and drill overhead |

**Isolation is a property of effective privileges and connectivity**, not account names or private subnets. If a production role can assume backup admin in the separate account, the two accounts are not truly independent security domains.

### Defense-in-Depth Isolation Model

~~~mermaid
flowchart LR
    PROD[Production / Workload] -->|Scoped write-only backup transfer| ING[Backup Ingest]
    ING --> VAULT[(Protected Backup Vault)]
    VAULT -->|Policy-controlled replication| COPY[(Separate Account / DR Vault)]
    VAULT --> LOG[(Independent Audit / Alerts)]
    COPY --> LOCK[Immutable Retention Controls]
    OPS[Production Operator] -.->|No delete/retention admin| COPY
    RSEC[Recovery Security Approver] -->|JIT approval| REST[Isolated Restore Runner]
    REST -->|Approved read/decrypt| COPY
    REST --> CLEAN[Validated Recovery Environment]
~~~

This diagram states **authorization intent**, not automatic behavior of any cloud service. Actual write, list, and delete semantics depend on specific backup APIs; test with restricted production roles to confirm they **cannot** delete recovery points or weaken lock policies.

### Ransomware Resistance Must Cover Administrative Privileges

Essential questions:

1. If a runtime application is compromised, can it overwrite or delete backup objects directly?
2. If a CI/CD role can alter job schedules, can attackers pause backups silently for days?
3. If root/organization admin credentials leak, which retention lock mode applies and do bypass paths exist?
4. If attackers destroy/disable KMS grants, do immutable copies remain decryptable?
5. If backups ingest source-encrypted/corrupted data, do older **clean, consistent recovery points** survive within retention?
6. If telemetry sits in the same account, who detects paused backups or wiped logs?

**Immutability does not mean clean or usable.** An immutable snapshot can faithfully lock in ransomware-encrypted files captured moments before the snapshot. Maintain sufficient recovery-point history, clean-point identification, integrity checks, and drills.

## 8. Immutability, Object Locks, and Retention: Know Exact Enforcement Guarantees

Platforms offer **WORM (write once, read many)**, object locks, immutable backup vaults, retention locks, legal holds, and versioning. These features **vary widely in enforcement strength** by vendor and mode.

### Distinguishing Protection Layers

| Mechanism | Purpose | What Must Be Verified |
| --- | --- | --- |
| Versioning | Preserves object history | Who can delete old versions, insert delete markers, or edit lifecycles? |
| Retention policy | Governs retention windows | Who can shorten TTLs, delete early, change storage classes, or alter replication? |
| Governance-mode lock (where available) | Blocks routine deletions | Who holds lock-bypass rights, and is bypassing monitored? |
| Compliance-mode lock (where available) | Stricter provider-enforced retention | Exact platform, account, and lock-duration constraints |
| Legal hold (where available) | Blocks deletion for special cases | Who sets/lifts holds and how holds interact with retention? |
| Vault lock | Protects recovery points per vault rules | Who manages/disables locks, asset coverage, activation grace windows? |
| Offline copies | Eliminates direct production API deletion | Transfer cadence, custody, integrity, and restorability |

**Never equate feature names.** Enabling bucket versioning where **the same admin can delete all versions** gives weak anti-destruction protection. Conversely, unshortenable compliance locks can hinder **policy-mandated data deletion**; calibrate windows after evaluating business recovery and applicable obligations.

### Configurations Must Prevent "Operational Bypasses"

A system with snapshot locks whose operational scripts still hold:

~~~text
delete_backup_snapshot()
shorten_retention_to_zero()
disable_backup_schedule()
destroy_backup_key()
copy_backup_to_unapproved_account()
restore_to_public_test_database()
~~~

must make every destructive action **impossible for routine roles** or gated behind **approved control-plane workflows**. Never hand operators a `skip_backup_security_checks=true` flag merely to troubleshoot errors quickly.

### Retention Should Not Simply Be Maximized

Excessively long backup retention inflates **costs, PII exposure, key-lifecycle complexity, and stale-data recovery points**. Too-short retention risks missing **slow corruption or dormant ransomware**. Balance recovery history, detection lag, deletion duties, storage, and recovery times.

## 9. Least Privilege and Separation of Duties for the Backup Control Plane

Backup systems often hold privileged read access bypassing business APIs. Hence **a backup operator is a privileged principal**, even if the UI offers only a "Create Backup" button.

### Roles to Consider

| Functional Role | Responsibilities | Privileges to Withhold |
| --- | --- | --- |
| Backup scheduler | Trigger/manage jobs for assigned assets | Read plaintext, delete vaults, alter KMS policies |
| Backup writer | Write backups/manifests to target prefixes/vaults | Bypass retention, delete locked recovery points |
| Backup observer | View job health, lag, safe metadata | Download full PII backups or KMS decrypt |
| Backup custodian | Manage storage/retention via workflows | Arbitrarily restore and browse data |
| Recovery approver | Approve single restore/target | Execute restores unilaterally or self-approve |
| Restore executor | Execute restores for approved point/target | Broadly export or share any backup |
| Key administrator | Manage key lifecycles/grants | Default plaintext data decryption |
| Security auditor | View audits and evidence | Modify/delete logs or backup artifacts |

**Not every organization needs eight distinct roles.** What is mandatory is **analyzing which privileges combine to read, delete, and cover tracks across all copies**, then enforcing separation or compensating controls.

### Effective Permissions and Privilege Escalation

Audit indirect paths:

- Permission to **AssumeRole / impersonate** restore operators.
- Permission to edit **backup policies, IAM, or KMS grants** and self-grant decryption.
- Permission to edit **CI/CD pipelines** running backup jobs under high privileges.
- Permission to read backup agent **environment variables or secret stores**.
- Permission to spin up **restore targets** and alter network/IAM to expose reads.
- Permission to **disable or delete audits**, alerts, and immutability rules.

Someone lacking a **Download Snapshot** button who can edit their own role to enable it still sits in the blast radius. Run **access reviews against effective permissions**, not just group names.

### Temporary Grants for Restores

~~~yaml
# Illustrative approval record, not a signed token.
restore_approval:
  request_ref: restore-204
  asset_ref: orders-primary
  recovery_point_ref: orders-20261203-0200
  target_ref: isolated-recovery-account
  purpose: incident-recovery-drill
  requester_ref: recovery-operator-1
  approved_by: security-reviewer-2
  valid_from: "2026-12-03T09:00:00Z"
  valid_until: "2026-12-03T10:00:00Z"
  restrictions:
    internet_egress: denied_unless_approved
    customer_read_access: denied_until_validation
    production_promotion: separate_approval_required
~~~

A hand-edited YAML is **not proof of authority**. Executors must verify approvals from trusted stores or tamper-evident records, validating **resource, identity, scope, and expiry**, while auditing actual side effects.

## 10. Encrypting Backups: Protecting Data While Preserving Recovery Paths

**Encryption at rest** and **encryption in transit** are vital in most threat models, yet never replace **IAM, storage isolation, data minimization, auditing, and restore integrity**. If a workload can read backup objects **and** invoke KMS decrypt, ciphertext still becomes plaintext in unauthorized hands.

### Encryption Layers

| Layer | Protects | Design Considerations |
| --- | --- | --- |
| In transit | Data leaving sources over backup/network paths | Authenticated channels, endpoint trust checks, TLS/cert lifecycles |
| Client / backup-agent side | Data encrypted before leaving source zone | Key distribution, metadata/manifests, key lifecycles |
| Storage-provider side | Stored objects/volumes at rest | Evaluate storage-read rights alongside decrypt rights |
| Envelope encryption | DEKs protect data; KEKs protect DEKs | KMS grants, key wrapping, key versions, recovery |
| Zone / tenant key separation | Shrinks blast radius | Multi-tenant restore complexity, rotation, cross-account grants |

### Key Lifecycles Must Match Backup Lifecycles

A backup kept 90 days whose key expires or deletes on day 30 causes **permanent recovery failure**. Conversely, keeping keys indefinitely with wide decrypt permissions expands exposure risk. Plan:

1. Record **key owner, key reference, and key version** in manifests without leaking key material.
2. Separate **backup-encrypt identities** from **approved restore-decrypt identities**.
3. Ensure **key rotation** stays compatible with legacy backups, including cross-region and offline copies.
4. Protect **revocation/disabling/destruction** with approvals/holds and recovery dependency checks.
5. Include **KMS outages** in DR plans: which keys can restore runners reach if the primary region/account is down?
6. Run **recovery tests** with real restricted IAM and keys, not unencrypted test dumps.

### Typical Failure Modes

~~~text
Backup object exists. Checksum passes.
Encryption key from KMS is unavailable or destroyed.
=> Data cannot be restored even though the snapshot appears intact.

Production database uses key-prod-1.
Backup copied to region B, but restore role there lacks decrypt grant.
=> Cross-region copy exists but DR recovery fails.

Backup key can be used by all CI jobs.
=> Short-lived job compromise may decrypt broad historical datasets.
~~~

**Fail secure:** Never strip encryption or publish plaintext backups when KMS is unavailable. Report inability to restore, trigger approved key-recovery runbooks, and avoid "quick fixes" via unapproved superuser grants.

### Never Confuse Key Rotation with Data Deletion

Many rotation schemes preserve decryption via prior key versions; **rotating keys does not delete backups**. Conversely, destroying keys can make data undecryptable yet **does not prove plaintext copies, exported keys, or separately keyed snapshots vanished**. When relying on cryptographic erasure, inventory all copies and key material.

## 11. Consistency: Having Bytes Does Not Guarantee a Restorable Application

A volume snapshot taken mid-write is often merely **crash-consistent**: equivalent to disk state after sudden power loss. Databases may recover via WAL/journals where supported, yet that never proves the **entire application** returns to a valid business state.

**Application-consistent backups** coordinate components to recover at aligned business boundaries: DB checkpoints/transactions, file/object storage, queues/outboxes, schema versions, and external state.

### Consistency Levels

| Level | Expected Guarantee | Risks to Verify |
| --- | --- | --- |
| Ordinary file copy | Bytes copied over a time window | Files change mid-copy; metadata and data diverge |
| Crash-consistent snapshot | Storage coherent per snapshot engine | DB/app recovery still relies on journals/WALs and startup checks |
| Transactionally consistent DB backup | DB recovers to clean transaction boundary | Unsynchronized with object stores, payment providers, or caches |
| Application-consistent multi-component | Dependencies coordinated to usable business state | Coordination overhead, quiescing delays, distributed state |
| PITR to timestamp | Rewinds to chosen point along valid log chain | Missing/corrupt logs, version mismatch, irreversible external effects |

### Orders DB and Object Storage Example

At T1, a user uploads an invoice:

~~~text
T1   Application writes PDF to object storage.
T2   DB commits invoice record pointing to object key.
T3   DB snapshot is captured.
T4   Object storage backup captures a different point in time.
~~~

Restoring DB at T3 alongside an object backup from **before T1** leaves DB records pointing to missing files. Reversing the skew creates **orphan objects**. Both require **reconciliation** or coordinated snapshots—DB snapshots alone cannot fix it.

### Financial Transactions Are Even Harder

A refund already processed at a Payment Provider before a DB snapshot creates stale "unrefunded" state after restore. If workers **replay queued jobs** without idempotency and provider reconciliation, the system can **issue duplicate refunds**.

Restoring systems with external side effects requires:

1. **Event/transaction IDs** and provider references to check what already settled.
2. **Idempotency keys** bound to business operations.
3. **Reconciliation** before re-enabling outboxes/queues.
4. **Executor freeze / fencing** during recovery so two systems never execute concurrently.
5. **Re-validating approvals, workflow versions, and executor privileges** before resuming.

### Consistency Takeaway

A backup labeled "application-consistent" must document **which components lie inside the boundary, which checkpoints apply, and which external dependencies cannot snapshot atomically**. Never assume UI labels mean SaaS, providers, queues, and object stores recover atomically together.

## 12. Database Recovery, WAL/PITR, and Chain Dependencies

Database engines offer varying backup modes: physical backups, logical dumps, volume snapshots, transaction-log archiving, managed backups, and point-in-time recovery. Never assume commands or formats generalize across engines.

### PITR Prerequisites

- Which **base backup** anchors the chain, and for which DB/cluster version?
- Are **WAL/binlog/transaction logs** complete and unbroken from base backup to target recovery time?
- Which bucket/account holds the log chain—does it match the base backup's encryption, immutability, and retention?
- Do **timelines/epochs, failover histories, or log sequence numbers** affect recovery points?
- Does the restore target match **DB engine versions, extensions, collations, schemas, and parameters**?
- Does recovery fail loudly on corrupt/missing segments rather than silently stopping short?
- Can you pick a **clean point before logic corruption or ransomware began**, not merely before detection?

### Timeline Example

~~~text
00:00  Base backup B1 completes.
00:01  Transaction logs begin archiving.
09:30  Order 101 completes payment.
10:05  New app release introduces status-corruption bug.
11:00  Incident detected.
11:10  Team selects a recovery point prior to 10:05.

Goals:
  - verify complete log chain;
  - restore in isolation to a valid checkpoint;
  - reconcile external payment/warehouse/queue state;
  - never promote restored DB to production before security gates pass.
~~~

**10:05** is illustrative: spotting a bug at 11:00 does not mean discarding all valid transactions from 10:05 to 11:00; business owners must weigh **roll-forward, replay, surgical repair**, or earlier restore points against acceptable data loss.

### Incremental Backups and Dependency Graphs

~~~text
Full Backup F1
  + Incremental I2
  + Incremental I3
  + Log segments L4...Ln
     -> Recoverable Point Rn

If I2 or a required log segment is lost or corrupt,
R_n may be unrecoverable even though F1 and I3 survive.
~~~

Never delete a base backup simply because newer incrementals exist while chains still depend on it. Retention lifecycles must account for **chain dependencies and manifests**, and restore tests should verify **newest, intermediate, and oldest committed retention points**.

## 13. Integrity, Authenticity, and Detecting Tampered/Corrupt Backups

Backup storage reporting upload success does not guarantee healthy backups: source data may already be wrong, files truncated, manifests malformed, log chains broken, or a privileged actor may have **altered both payloads and checksums**. Distinguish **byte checks** from **provenance and usability checks**.

| Check | Detects | Does Not Prove Alone |
| --- | --- | --- |
| Object count / size | Obvious empty/missing artifacts | Data integrity or right resource |
| Checksum / hash | Byte corruption/changes against trusted digest | Who computed digest, clean source, usable keys |
| Authenticated encryption | Ciphertext integrity under valid key/mode | Business validity of contents |
| Signed manifest / provenance | Artifact originated from expected pipeline if keys/verification secure | Pipeline wasn't compromised or backup actually restores |
| DB consistency check | Engine-level structural coherence | Consistency with external dependencies |
| Sample data / query checks | Specific business invariants pass | Every record or transaction is valid |
| Full restore rehearsal | Real-world evidence for one recovery scenario | Every future recovery point will work |

### Manifests Are Tamper-Sensitive Assets

~~~json
{
  "backup_id": "orders-20261203-0200",
  "source_asset": "orders-primary",
  "source_checkpoint": "checkpoint-9233",
  "backup_format_version": 4,
  "objects": [
    {
      "object_ref": "base-part-001",
      "size_bytes": 1048576,
      "digest_algorithm": "SHA-256",
      "digest": "illustrative-not-a-real-digest"
    }
  ],
  "log_chain_ref": "orders-wal-series-88",
  "encryption_key_ref": "backup-recovery-key-1",
  "created_by_workload": "trusted-backup-runner",
  "manifest_integrity_ref": "signed-attestation-reference"
}
~~~

**The example above does not contain a valid signature/hash**; never copy it into production for verification. In practice, digests must be computed from actual bytes, manifest provenance must be protected, checks must use trusted keys/sources and valid certificate/key versions. Never rely solely on JSON fields submitted by a restore requester to prove a backup is safe.

### Integrity vs. Malicious Data

A properly signed backup can still preserve **malware, web shells, backdoor accounts, or pre-snapshot tampered records**. Integrity proves bytes match a reference, **not that contents are benign**. During compromise recovery:

- Establish the **earliest plausible compromise window** using logs and forensics.
- Select a recovery point before that window or perform controlled remediation.
- Scan/audit artifacts, images, configs, and account states inside isolation.
- Never run scripts or automation from suspect snapshots under production privileges unverified.
- Rotate/revoke credentials potentially exposed prior to the snapshot.

## 14. Verifiable Backup Schedules, Completeness, and Monitoring

A backup job reporting "Success" may still miss **new volumes, schemas, object prefixes, tenants, or transaction logs**. Monitor **coverage and recoverability**, not just exit codes.

### Metrics and Pitfalls

| Metric | What to Measure | Common Trap |
| --- | --- | --- |
| Last successful recovery point | Latest valid recovery point per asset | Another job succeeding doesn't prove this asset backed up |
| Effective RPO lag | Time gap to actual reconstructible recovery point | Fresh snapshot yet missing WAL chain |
| Protected asset coverage | Share of DBs/volumes/buckets/tenants/services under policy | Incomplete inventory yields fake 100% |
| Restore verification age | Time since last passed restore drill | Backup success ≠ restore success |
| Recovery point integrity | Verified manifests, hashes, and log chains | Hash generated from already-altered data |
| Retention compliance | Required history and locks present | Old archives deleted early or retained past limit |
| Immutable copy coverage | High-risk assets protected from source deletion | Actual lock modes/roles never tested |
| Key recoverability | Restore rights and compatible key versions | KMS account/region outage or disabled key |
| Backup job failures | Error counts, trends, retry backlogs | Retries masking repeated missed windows |
| Unexpected admin changes | Altered schedules, destinations, retention, grants, keys | Same admin altering backups can silence alerts |

### Monitoring Anti-pattern

~~~text
Backup dashboard: GREEN.
Reason: daily scheduled job returned HTTP 200.

Actual state:
  - database added a new tablespace not covered;
  - WAL archive failed for 12 hours;
  - backup KMS key was disabled;
  - independent vault copy has not replicated for 3 days;
  - last successful restore test was never recorded.

Conclusion: green job status is insufficient evidence.
~~~

### Designing Alerts and Thresholds

Tie alerts to **asset RPO/RTO, criticality, and retention**. Never wait a week to alert on missing log archives for tight-RPO sources; regenerable data can carry lighter rules. Avoid blanket fixed thresholds without business context.

High-value alerts: **missed backup runs**, **replication lag**, **log archive gaps**, **immutability/retention changes**, **snapshots shared to unfamiliar accounts**, **KMS grant changes**, **blocked deletion attempts**, **restores to unapproved targets**, and **overdue restore drills**.

**Independent observability** matters: if the same production admin can silence alarms and wipe logs, forensic visibility disappears in an incident. Ship critical audits/metrics to isolated IAM/retention zones.

## 15. Retention and Data Deletion: Backup Erasure Is Non-Trivial

Backups retain **data already deleted from primary systems**. WORM/immutable copies and physical snapshots cannot selectively scrub single rows without breaking integrity. This creates an explicit engineering tension among **data minimization/privacy**, **recoverability**, **mandatory retention**, and **security integrity**.

### Four Distinct States

| State | Meaning | Assurance |
| --- | --- | --- |
| Deleted from primary | Row/object removed from live store | Says nothing about backups, caches, or replicas |
| Active copies restricted | Search/caches/reports stop returning data | Offline backups may still hold it |
| Recovery copy expired / purged | Backup aged past retention or purged per tech | Does not prove vendor/client devices erased copies |
| Restored then reconciled | Restored data runs through deletion rules pre-serve | Requires authoritative deletion ledger and testing |

**Never claim "completely erased" while immutable backups remain restorable within retention.** Equally, never cite backup retention as an excuse to hoard data forever; establish **explicit policies aligned with organizational and legal requirements**, owners, reviews, and evidence.

### Deletion Ledgers and Restore-Time Remediation

One architectural pattern records **tamper-protected deletion/restriction rules** in an isolated control plane without storing extra unneeded PII:

~~~yaml
deletion_rule:
  id: del-1012
  tenant_ref: tenant-A
  subject_ref: pseudonymous-customer-41
  effective_version: 84
  applicable_datasets:
    - customer_contact
    - customer_marketing_profile
  reason_ref: retention-policy-11
  required_on_restore: true
  status: active
~~~

When restoring a recovery point **predating `deletion_rule`**, the isolated restore environment must **reconcile against current rules**, executing deletions, masking, suppressions, or access blocks **before serving application traffic**.

### Why Guards Are Still Needed Alongside a Ledger

- The ledger itself could be lost or stale if restored from the same old backup.
- Subject IDs may shift or recycle if identity design isn't stable.
- Copies sent to vendors or downloaded by clients live outside the platform.
- Late tombstone/delete events can be overwritten by older CDC upserts.
- Records under mandatory retention must stay kept yet hidden from former users.

**Protect ledgers independently or reconstruct them from current authorities**, checking versions, audits, and per-target states. Never execute arbitrary deletions from unauthenticated headers or messages.

### Legal Holds and Retention Exceptions

Where **legal holds** or special retention obligations apply, verify who may place/lift holds, which copies are affected, and how off-purpose usage is blocked. Never assume "legal hold" grants broad read access—holds often merely block deletion while **read access remains tightly restricted**.

## 16. Secure Restores: Never Turn Recovery Zones into Backdoors

**Restore is a sensitive security operation**: it reintroduces original data, stale permissions, old configs, and secret references into a new environment. "Successful recovery" requires **picking the right recovery point, right target, verifying identities/keys, and passing data and policy gates before serving**.

### Recommended Recovery Sequence

~~~mermaid
flowchart TD
    A[Incident / Recovery Request] --> B[Verify requester & asset scope]
    B --> C{Approval & recovery point valid?}
    C -->|No| X[Reject and audit]
    C -->|Yes| D[Create isolated restore environment]
    D --> E[Grant time-bound read/decrypt access]
    E --> F[Verify backup manifest, logs, compatibility]
    F --> G{Integrity and dependency checks pass?}
    G -->|No| Q[Quarantine / investigate / choose another point]
    G -->|Yes| H[Restore data and application dependencies]
    H --> I[Reconcile IAM, tokens, deletion, tenant mappings]
    I --> J[Run security and business consistency tests]
    J --> K{Release gate passes?}
    K -->|No| Q
    K -->|Yes| L[Approved promotion / traffic switch]
    L --> M[Monitor, close JIT grants, retain evidence]
~~~

### Phases

| Phase | Required Outputs | Errors to Block |
| --- | --- | --- |
| Initiation | Incident/change ID, asset, goals, RPO/RTO, requester | Unauthorized user/tenant requesting full snapshot |
| Point selection | Verified clean recovery point, intact chains/keys | Picking latest snapshot already carrying malware |
| Target selection | Isolated account/network/storage, tight IAM & egress | Restoring production DB to public test endpoint |
| Access grant | JIT restore identity, narrow KMS grants, audit | Using shared root key or global admin |
| Artifact checks | Hashes/manifests/log chains and tool compatibility | Unpacking/running unverified code from backups |
| Recovery | Usable data/schema/configs/dependencies | DB matches while files/queues/approvals skew in time |
| Reconciliation | Identities/entitlements/deletions/key rotations/external ops | Resurrecting disabled admins, old secrets, duplicate charges |
| Acceptance test | PEP, tenant isolation, business invariants, performance | App boots yet leaks Tenant B to A |
| Promotion | Separate approval, rollback-ready routing | Exposing test clone publicly or running dual workers |
| Post-restore | Audits, grant revocation, temp-copy cleanup, root cause | Leaving temp restore copies without retention |

### Restoring Does Not Equal Releasing

Data may be restored into **isolation strictly for forensics**, never opened to customers. A finished restore job does not prove passage of:

- **Malware/config integrity reviews** post-compromise.
- **Identity/tenant policy reconciliation** after loading stale state.
- **Data deletion/retention remediation** for expired records.
- **Financial/provider reconciliation** prior to starting payment workers.
- **Network/egress exposure reviews** preventing unintended public access.
- **Sensitive data ACL tests** across tenants A/B and unauthorized principals.

Only authorized approvers may **promote** restored environments; never let backup-restore accounts create public ingress or switch production DNS directly.

## 17. Restore Drills: Proving Backups Actually Work

Backups can run cleanly every night for months while never being tested. During a real outage, teams often discover missing DB versions, lost backup keys, lacking cloud grants, broken log chains, outdated runbooks, or unreachable vendors.

### Testing Tiers

| Tier | What Is Tested | What Remains Unproven |
| --- | --- | --- |
| Static policy review | IAM, topology, schedules, key dependencies | Whether objects actually restore |
| Metadata / manifest check | Backups, chains, checksums, retention | Whether the application functions post-restore |
| File / object restore test | Retrieve artifacts via restore role | DB/app health and tenant security |
| Database PITR exercise | Restore DB to verified checkpoint | Consistency with external providers and app tiers |
| Application restore rehearsal | API, DB, object store, queues, configs, PEP in isolation | Real outages with different timing/blast radius |
| Full DR scenario | Fail over operations per disaster playbook | Novel compromises, multi-region edge cases |

Full DR drills are not needed weekly for every asset; tune **cadence and depth** to criticality, architectural churn, RPO/RTO, and risk. Still, every sensitive system needs **at least one genuine tested restore path**, never substituting "job succeeded" badges.

### Drill Checklist

1. Pick a **policy-selected recovery point**, not only the newest one.
2. Verify **checksums/signatures, manifests, log chains, and key references**.
3. Run using the **real restore principal**, never an ad-hoc developer superuser.
4. Spin up an **isolated restore environment** matching runbook networking and IAM.
5. Measure **actual recovery duration** from start until acceptance criteria pass.
6. Verify **RPO loss**, checkpoints, transactions, audit/event IDs, and irreversible side effects.
7. Test **authn/authorization** across roles, tenants, PII projections, and deleted records.
8. Verify **application health**, DB constraints, indexes, background jobs, and search consistency.
9. Ensure **zero real emails, payments, or webhooks** fire outward from the drill.
10. Clean up **temp copies, logs, snapshots, KMS grants, and credentials** afterward.
11. Log **failures and gaps** in ADRs/runbooks with owners and due dates.

### Explicit Success Criteria

Never mark "Restore PASS" just because the login UI loads while order records are incomplete, schemas drift, policies fail open, or test workers trigger real provider charges. Define success across **business operations, security controls, data integrity, and measured recovery time**.

### Illustrative Drill Report

~~~yaml
restore_drill:
  drill_id: dr-20261203-01
  asset_ref: orders-primary
  recovery_point_ref: orders-20261203-0200
  isolated_target: recovery-lab-A
  started_at: "2026-12-03T09:00:00Z"
  measured_recovery_point_lag: "17m"
  measured_recovery_duration: "1h25m"
  checks:
    encrypted_restore: pass
    db_integrity: pass
    tenant_access: pass
    stale_identity_reconciliation: pass
    external_payment_reconciliation: pending
    outbound_calls_blocked: pass
  final_result: not_approved_for_production_promotion
  owner: platform-recovery-team
~~~

**Numbers and statuses are illustrative.** Because `external_payment_reconciliation` remains `pending`, the report **cannot declare overall PASS** if transaction consistency is a release requirement. No single drill proves coverage of every failure mode.

## 18. Incident Response: Ransomware, Key Loss, and Suspected Snapshot Leaks

During active incidents, preserve **recovery options**, contain spread, safeguard forensic evidence, and identify clean recoverable states. Never rush to restore backups back into an environment still under attacker control.

### Scenario A — Unauthorized Encryption or Deletion

1. Activate **incident response** and bound impact; cut off offending principals/connections.
2. Secure **vaults, isolated copies, KMS keys, and audits** under responder control.
3. Verify **immutable/offline copies** remain usable without panicking and altering retention.
4. Identify plausible clean recovery points from forensic timelines; flag timeline uncertainty clearly.
5. Restore into an **isolated recovery environment** with public traffic and payment jobs blocked.
6. Inspect for malware, config drift, secret compromise, bad IAM grants, and business integrity.
7. Reconcile off-DB state; choose rollback vs. roll-forward per RPO and business duties.
8. Promote to production under approved change workflows with heightened monitoring.

### Scenario B — KMS Key Unusable

Snapshot files survive, yet decryption fails:

- Inspect **key ID/version, grants, key status, region/account, TTLs, and replication** rather than assuming file corruption.
- Execute approved **key recovery / cross-account access** plans; never paste raw keys into tickets/chats.
- If keys are genuinely destroyed and unrecoverable by design, record **recovery loss** accurately and pivot to independent backups/keys if available—never fabricate success.
- Post-incident, examine how the control plane allowed disabling/destroying keys still supporting backups.

### Scenario C — Suspected External Snapshot Sharing

- Gather **list/copy/share/export/restore/KMS decrypt** events across available logs.
- Check **destinations and principals** that accessed copies; never disable a link and assume nobody read it.
- Cut off sharing paths and decrypt grants while preserving recoverability.
- Classify exposed contents—tenants, PII, financials, secrets—to gauge impact.
- Execute escalation/notifications per **organizational workflows and applicable obligations** rather than drawing legal conclusions from incomplete logs.
- Harden IAM, networking, audits/retention, and track circulated copies.

### Preserve Evidence Without Blocking Recovery

You may need to **retain compromised images/backups** for forensics while restoring from **clean copies**. Separate forensic evidence access and retention from live serving teams rather than placing compromised dumps into shared developer data lakes.

## 19. Cloud-Native, Kubernetes, SaaS, and Secondary Copies

Modern "application backups" span multiple control planes and stores:

| System | What to Examine | Common Mistakes |
| --- | --- | --- |
| Kubernetes workloads | PersistentVolumes, databases, manifests, secret refs, CRDs, namespaces, admission/IAM | Backing up YAML/deployments while forgetting PV data |
| Managed databases | Native snapshots, PITR logs, replicas, parameter groups, users/grants | Relying on default auto-backups without ever testing restores |
| Object storage | Versions, lifecycles, replication, multipart uploads, ACLs/policies | Deleting live objects while older versions stay readable |
| Container registries / artifacts | Images, signatures/provenance, release manifests | Restoring data when old app images vanished or changed |
| Git / CI / CD | IaC, pipelines, runner identities, secret references | CI holds rights to wipe backup vaults and silence alarms |
| SaaS applications | Vendor backup/export APIs, tenant backup options, retention, account ownership | Assuming SSO/admin portals include complete backups |
| Identity providers | Accounts, groups, policies, MFA bindings, signing keys, recovery flows | Restoring stale state re-enables revoked accounts/keys |
| Observability | Audit events, traces, logs needed for recovery forensics | Backups omit evidence or logs vanish alongside source |

### Kubernetes: Backing Up Resources Differs from Backing Up Data

**Kubernetes manifests** declare desired state, while **PersistentVolumes** hold actual data; PV snapshots can be crash-inconsistent if databases are mid-write. Also address:

- Current workload identities, service accounts, RBAC, and admission policies.
- KMS/secret-provider references and credential re-issuance.
- Compatible operator/CRD versions and schemas.
- Backup-agent permissions across namespaces, PV snapshots, and cloud storage.
- Network policies isolating recovery namespaces.

Restoring a cluster requires testing **secret handling, access policies, namespace isolation, and data consistency**—not merely seeing Pods `Running`.

### SaaS: Providers Do Not Automatically Cover Your Data Duties

Even when a SaaS vendor manages backups, confirm **export/restore capabilities, tenant coverage, retention, SLAs, admin ownership, contractual deletion confirmations, snapshot visibility, and security logs**. Never assume a vendor supports selective restore or immutable backups without evidence.

### Copies on Client Devices or Third Parties Are Still Copies

App exports end up on laptops, reporting buckets, tickets, or support machines. These **secondary backups/exports** need owners, ACLs, encryption, retention, and deletion workflows—never exclude them from your threat model simply because they sit outside managed backup services.

## 20. Fail Secure for Backups and Restores

Recovery infrastructure fails when needed most. Dependency failures must never translate into **bypassing backup read, write, or deletion protections**.

| Failure | Anti-pattern | Secure Behavior |
| --- | --- | --- |
| Backup KMS timeout | Write unencrypted plaintext backup | Halt or bounded retry; never drop protection |
| Backup vault unavailable | Fall back to public/default bucket | Use **approved** standby destination or fail safely |
| Snapshot permission denied | Auto-assume global admin | Never escalate; fix grants via workflow |
| Manifest / checksum mismatch | Restore despite error | Quarantine, investigate, pick another recovery point |
| PITR log segment missing | Ignore gap and claim target time reached | Report target unachievable; evaluate alternatives |
| Restore target unclear | Spin up DB in default network | Refuse restoring protected data until target verified |
| Retention lock blocks delete | Strip all locks or destroy key | Escalate policy; preserve retention obligations |
| Operator / approver unreachable | Open blanket all-access | Follow pre-approved incident/break-glass with JIT & audit |
| Legacy identities in backup | Reuse stale roles/sessions right away | Reconcile revocations/grants before serving |
| Backup copy suspected infected | Restore directly to production | Restore into isolation and inspect |
| Partial restore missing objects | Run app as if complete | Hold in controlled degraded/quarantined state |
| Audit service fails | Drop mandatory audit to speed restore | Use approved durable audit fallback or pause gated action |

**Fail secure does not mean deleting data or halting everything permanently on any error.** Non-sensitive features may run in degraded mode while dedicated recovery proceeds, yet IAM, encryption, and approvals protecting copies must never silently drop.

## 21. Security Testing for Backups and Snapshots

**Test strictly in authorized environments** using synthetic data, test accounts/roles, and disposable recovery points. Actions like deleting backups, locking KMS, changing retention, outage drills, and ransomware simulations must follow **approved runbooks**—never run destructive experiments against live production.

### Test Matrix B01–B60

| Code | Scenario | Outcome to Prove |
| --- | --- | --- |
| B01 | Backup scheduler creates recovery point for assigned asset | Right source, manifest, encrypted target, and audit |
| B02 | Scheduler lacks permission on a new asset | Flags uncovered asset rather than reporting fake success |
| B03 | Production runtime tries listing/reading vault backups | Denied beyond assigned duties |
| B04 | Production runtime tries deleting a recovery point | Denied or blocked by retention lock per design |
| B05 | Production runtime tries altering retention policy | Denied permission to alter or bypass |
| B06 | CI runner tries redirecting backup destination | Permitted only for approved pipeline/principal |
| B07 | Operator creates snapshot and tries sharing to unapproved account | Share/export blocked and audited |
| B08 | Backup observer tries downloading plaintext DB | Metadata role lacks data access |
| B09 | Backup writer tries running restore/decrypt | Write role holds no read/restore privileges |
| B10 | Restore executor runs restore without approval | Creates no data copy in target |
| B11 | Approved restore for Asset A, executor specifies Asset B | Policy pins exact recovery point and resource |
| B12 | Approved restore for test account, executor picks public/prod target | Out-of-scope target denied |
| B13 | Restore JIT grant expires | Read/decrypt/restore privileges end cleanly |
| B14 | Operator attempts self-approving own restore | Governance or compensating control blocks SoD breach |
| B15 | Simulated production compromise inside shared account | Independent backup copy survives source-account deletion |
| B16 | DR account assumes cross-account role with wrong trust policy | Out-of-scope assume/copy/delete denied |
| B17 | Region A→B copy drops network mid-transfer | Incomplete copy never reported valid against manifest |
| B18 | Source region unavailable during DR restore | Independent keys/backups/runbook restore per target |
| B19 | Versioned bucket admin tries deleting old versions | Confirms versioning limits vs. retention locks |
| B20 | Retention lock tested under configured mode and window | Delete/bypass blocked for scoped principals |
| B21 | Legal hold active while normal actor tries lifting | Only valid authority alters holds |
| B22 | Retention expires; legitimate lifecycle cleanup runs | Deletes per policy with audit without breaking active chains |
| B23 | Full backup has tampered checksum | Quarantined; never restored as valid |
| B24 | Manifest tampered while payload untouched | Detects manifest tampering per integrity design |
| B25 | Incremental object missing from chain | Dependent recovery point flagged unrecoverable |
| B26 | WAL/log segment missing for target PITR timestamp | Never claims requested recovery time achieved |
| B27 | Log sequence/timeline shifts post-DB failover | Restore selects valid chain/version |
| B28 | Snapshot taken mid-write is crash-consistent | Tests DB recovery and invariants without assuming app-consistent |
| B29 | DB backup and object store skew in time | Reconciliation detects orphan/missing references |
| B30 | Legacy payment DB restored after provider refunded | Reconciliation/idempotency stops duplicate refunds |
| B31 | Encrypted backup missing restore KMS grant | Fails cleanly without plaintext or fallback |
| B32 | Backup encryption key rotates version | Legacy recovery points remain decryptable per retention |
| B33 | KMS key disabled in test simulation | Monitoring/guards alert instead of reporting restore-ready |
| B34 | Workload with KMS Sign grant tries decrypting backup | Action/key IAM policy denies |
| B35 | Key admin tries reading backup plaintext | SoD or compensating control blocks access |
| B36 | Backup job returns HTTP 200 without writing objects | Monitoring checks manifest/coverage, flags unhealthy |
| B37 | Backup schedule disabled for a window | Alerts against target RPO rather than failing silently |
| B38 | WAL archive lag exceeds target | Asset-level effective RPO alert fires |
| B39 | New volume/schema added outside backup policy | Discovery/coverage flags gap and assigns owner |
| B40 | Snapshot clean of ransomware yet carries malicious script/config | Quarantined and reviewed prior to production promotion |
| B41 | Restoring snapshot predating admin disablement | Reconciliation keeps stale admin/sessions/creds blocked |
| B42 | Restoring snapshot holding deleted customer record | Deletion ledger/retention guard enforces removal pre-serve |
| B43 | Old CDC upsert replays post-restore recreating deleted row | Versions/tombstones prevent resurrection |
| B44 | Tenant A user requests restoring multi-tenant snapshot | No path exposes Tenant B data |
| B45 | Production backup restored to under-protected staging | Target policy blocks or enforces baseline controls |
| B46 | Recovery drill runs with outbound email/payment active | Sandbox egress blocks unintended external calls |
| B47 | Backup operator downloads temp files to laptop | Workflow/egress controls and audits block or flag |
| B48 | Backup job logs/traces inspected for DB creds/raw data | Structured logs/redaction and sink ACLs prevent leaks |
| B49 | Cloud auditor tries editing/deleting backup evidence | Lacks audit-mutation permissions |
| B50 | Incident responder uses break-glass role past scope/TTL | JIT, approval, expiry, and audits enforced |
| B51 | Recovery drill restores DB using proper role | DB, schema, account, and tenant guards hold |
| B52 | Recovery drill picks non-existent timestamp in chain | Fails accurately rather than fabricating recovery |
| B53 | Cold storage retrieval delay tested | Actual RTO measured and deviations recorded |
| B54 | DR restore lacks a dependency (config/secret ref) | Refuses marking production-ready |
| B55 | Production account and backup key both offline | Tested DR path succeeds or gap documented honestly |
| B56 | Backup vendor returns ack without copy confirmation | Stays pending/reconciling rather than Completed |
| B57 | User requests deletion while immutable backup active | Status/explanation accurately reflects retention and restore guard |
| B58 | Multi-tenant recovery point needing only Tenant A restore | Isolated extraction + PEP prevents exposing full snapshot |
| B59 | Simulated ransomware corrupts source while vault stays isolated | Clean point restores; source credentials cannot wipe vault |
| B60 | Authorized least-privilege backup/restore post-policy change | Permit flow succeeds, proving system isn't deny-everything |

### Proving Outcomes Beyond Status Codes

**A `Deny` API response means little if side effects ran before the check.** For negative tests, inspect:

- **Backup storage:** Were objects, copies, delete markers, or retention edits created?
- **IAM / KMS:** Which principal invoked keys, created grants, or assumed roles, and under what effective scope?
- **Restore targets:** Was any new DB/volume spun up with weak networking/ACLs?
- **Jobs / queues:** Were backup/restore tasks enqueued prior to rejection?
- **Audits / alerts:** Were critical events sent somewhere the acting principal cannot erase?
- **Application:** Post-restore, what can users A/B actually read, and does the PEP hold?
- **External business effects:** Did emails, payments, webhooks, or event replays escape?

An API returning **403** after already creating a multi-tenant snapshot in an unapproved account **fails**. Conversely, blocking everything passes negative tests while **breaking real recovery**—always run positive tests B01, B51, and B60.

### Designing Controlled Failure Injection

~~~text
Arrange:
  - Synthetic A/B data, active DB writes, backup inventory, test KMS key.
  - BackupWriter lacks delete and restore grants.
  - RestoreExecutor holds JIT grant strictly for recovery point R.

Act:
  1. Take full backup R with manifest and log chain.
  2. Sever WAL uploader / simulate missing segment in test.
  3. Block a KMS decrypt grant or supply wrong destination account.
  4. Test restores under both authorized and unauthorized scopes.

Assert:
  - Missing conditions => zero promotion or exposure.
  - Backup/restore outcomes report exact failures.
  - Recovery from valid point => app data and PEP pass checks.
  - Zero raw secrets or PII in logs.
~~~

**Never simulate ransomware using real malware.** Use synthetic data, test roles, non-production copies, reversible changes, or simulated corruption/unauthorized calls under approved runbooks without touching live customer systems.

## 22. Practice Exercise: Designing Secure Backups for Multi-Tenant SaaS

### Context

A platform comprises Orders DB, Billing, Object Storage, Search Index, Analytics, Kubernetes workers, IdP, and a Payment Provider. Tenants A, B, and C store customer data, invoices, and transactions. Current state:

1. Nightly DB snapshots sit in the **same account/region** as production; any `CloudAdmin` can delete them.
2. A synchronous replica is treated as "backup #2," yet preserves no history.
3. Cross-region copies lack **KMS decrypt grants** for restoration.
4. Incremental backups rely on log archives; log shipping stopped 14 hours ago while dashboards stayed green.
5. Backup jobs run with permissions to **read every table, delete snapshots, and edit vault retention**.
6. CI runners can repoint backup destinations to arbitrary buckets via config.
7. Snapshot **application consistency** with object-storage invoices is unverified.
8. Restore scripts create DBs in the default network using stale admin credentials embedded in backup configs.
9. Operators restored an old snapshot and restarted the Refund Worker without reconciling against the Payment Provider.
10. An admin disabled post-snapshot regained active sessions and roles upon restore.
11. Tenant A requested contact deletion while WORM snapshots stay within approved retention.
12. No restore drills exist; the team assumes "nightly backup success is plenty."
13. Backup logs print bucket names, key IDs, and occasionally raw DB connection strings with passwords.
14. Support staff can invoke a snapshot export API to copy multi-tenant DBs to staging.

**Assumed business goals:** Recover Orders/Billing within owner-defined loss and downtime bounds; prevent User A, Support, or regular runtimes from reading/restoring Tenant B; protect backups against destruction from production; preserve audits and transaction integrity.

### Part A — Build Recovery Inventory and DFD

Map:

~~~text
User -> Orders/Billing APIs -> Orders DB <-> Payment Provider
                              |-> Base snapshot -> Backup Vault
                              |-> WAL logs ------> Log Archive
                              |-> Replica
Object Storage -> Document Backup -> Separate Vault
Kubernetes / IaC -> Config/Artifact Backup
Backup Vault -> Cross-account/Region Copy
Backup Vault + Logs + KMS -> Isolated Restore Environment
Identity / Deletion Authority -> Post-restore Reconciliation
Backup/Restore Operators -> Control Plane / Audit
~~~

Mark every **trust boundary** and **failure domain**. For each flow, record principals, keys/grants, classification, owners, retention, RPO/RTO contribution, and recovery dependencies.

### Part B — Backup and Restore Authorization

Design at least five roles:

| Role | Permitted | Prohibited |
| --- | --- | --- |
| `BackupWriter` | Write backups to designated vault/scope | Self-delete, bypass retention, or restore plaintext |
| `BackupObserver` | View schedules and health metadata | Download DBs or alter KMS grants |
| `VaultCustodian` | Manage policies under change control | Self-approve restores for private purposes |
| `RestoreExecutor` | Restore approved asset/point/target via JIT | Pick public targets or grant arbitrary data rights |
| `RecoveryApprover` | Approve incident/asset/target per policy | Bypass audits or retention locks |
| `KeyAdmin` | Manage scoped key lifecycles/grants | Routine plaintext reading of full backups |

Explain how to test **effective permissions**, including role assumption, CI config edits, KMS key policies, and restore target networks.

### Part C — Choose Copy Architecture

Compare:

- **A:** Snapshots and replicas in the same account, encryption enabled.
- **B:** Primary backups with manifests/PITR plus immutable copies in an isolated DR account/region; separated backup-write vs. restore-read rights; independent audits.
- **C:** Like B, adding offline or air-gapped copies per threat model.

Explain why A **fails** against account takeover/ransomware; why B fits as a strong baseline while retaining **organization/root/KMS/shared-policy dependencies**; and how C reduces extra risks at the cost of logistics, lag, and operational complexity.

### Part D — Recovering Transactions and Access Controls

Suppose a snapshot runs at T1, a provider refund completes at T2, an admin is disabled at T3, and a customer requests contact deletion at T4. On an incident at T5, the team restores to T1:

1. Which assets risk **resurrecting stale state**?
2. How must Payment Provider state and idempotency reconcile before starting workers?
3. How should identity revocations and KMS/key rotations reapply?
4. How are customer deletions and retention/holds reconciled prior to promotion?
5. Should recovery target public staging by default? Why not?
6. What evidence proves Tenant A cannot read Tenant B from the snapshot?

### Part E — Test Plan

Select at least **18 cases from B01–B60**, requiring:

- Production role trying to delete isolated vault copies.
- Retention locks and bypass permissions.
- Misconfigured KMS decrypt grant.
- PITR missing log segment.
- Crash-consistent snapshot mid-write.
- Skewed DB and object-storage backups.
- Post-restore duplicate payment refund.
- Stale admin sessions and deletion ledger.
- Unsafe target network.
- Backup job returning success with missing artifacts.
- DR region outage or key unavailability.
- At least two valid Permit restores, one including app/tenant PEP verification.

Record **action, principal, asset, expected result, timing, actual side effects, log evidence, owner, and residual risks** per case. Never mark PASS without real restore verification or matching evidence.

### Part F — Runbook and Failure Plan

Define:

1. Triggering recovery and obtaining approvals.
2. Selecting clean recovery points with complete dependencies.
3. Verifying integrity/keys/chains and restoring in isolation.
4. Blocking outbound financial/email/webhook side effects.
5. Reconciling identities, deletions, tenant mappings, and transactions.
6. Passing acceptance gates, promoting, rolling back, and cleaning up.
7. Communications, owners, audits, metrics, and post-mortems.

**Pass criteria:** The solution does not merely hoard snapshots—it **protects recoverability, blocks unauthorized reads, reconciles stale state upon restore, and proves safe recovery through testing**.

## 23. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-DATA-PROTECTION-009
Title: Secure, Recoverable, and Verifiable Backups and Snapshots

Context:
  Multi-tenant SaaS uses Orders/Billing DB, object storage, K8s,
  search, IdP, external payments, and operational systems.
  Snapshots previously lived in the same account/IAM as production.
  Operator/backup roles were overly broad; WAL and KMS lacked DR testing.

Goals:
  Protect confidentiality, integrity, and availability of recovery copies.
  Meet owner-approved RPO/RTO targets.
  Eliminate unapproved read/delete/restore paths;
  separate backup failure domains cleanly.
  Gate restores on security, data, and business acceptance checks.

Assets:
  Primary DB, tenant PII, payment/order state, object files,
  WAL/log archives, snapshots, manifests, IAM/KMS,
  application configs, audits, and deletion state.

Threat Model:
  Production credential compromise, ransomware, insider exports,
  snapshot sharing, key destruction, retention bypasses,
  backup pipeline tampering, region outages, stale identities,
  unsafe restore targets, and cross-tenant exposure.

Trust Boundaries:
  App->DB; Source->Backup Runner; Runner->Vault;
  Vault->Independent DR; Vault->Restore; Restore->Production;
  Backup/Restore Principal->KMS; CI/Admin->Control Plane;
  Deletion Authority->Restored Data; System->External Provider.

Design Invariants:
  1. Backup writers lack delete, share, decrypt, or restore privileges.
  2. No single production principal can wipe all copies.
  3. Recovery points carry verified manifests, chains, keys, and restore tests.
  4. Missing dependencies never downgrade encryption, IAM, or retention.
  5. Restores target isolated zones strictly via JIT, approval, and audit.
  6. Zero promotion lacking identity, deletion, and payment reconciliation.
  7. Retention and deletions reflect approved policies.
  8. Stale permissions/events never resurrect outside policy.

Options:
  A. Same-account snapshots and replicas with encryption-at-rest.
  B. Policy-driven snapshots/PITR with manifests and chains;
     immutable copy in independent DR domain;
     separate IAM/KMS grants, audits, and restore drills.
  C. Same as B, adding offline/air-gapped copies per threat model.

Illustrative Decision:
  Adopt B as baseline, C for high-risk tiers where warranted.
  Define RPO/RTO and consistency per asset.
  Assign dedicated owners to backup policies and KMS key lifecycles.
  Prohibit wildcard/admin credentials in routine jobs.
  Require authorization and isolated targets for all restores.
  Reconcile PITR, object storage, and external financial state.
  Release gates verify tenant policies, identity revocations,
  deletion state, network exposure, and data integrity.

Implementation:
  - Asset inventory and backup dependency graph.
  - Scoped grants for backup writer, vault custodian, recovery approver,
    restore executor, and key admin.
  - Versioned manifests, checksums/provenance, and protected audits.
  - Cross-failure-domain DR copies with verified retention locks.
  - Restore drills with measurable targets and evidence.
  - Lifecycle/retention, legal holds, and restore-time deletion guards.

Tradeoffs:
  Storage/transfer/retention costs; extra IAM/KMS operations,
  approvals, and drills; cross-region latency and key complexity.
  Air-gapping increases RPO/RTO; strict WORM complicates early deletion.
  Multi-component backup consistency requires reconciliation workflows.

Residual Risks:
  Root/organization control-plane compromise;
  immutable backups capturing pre-existing source corruption;
  copies sitting with vendors or clients;
  finite revocation bounds on keys/backups;
  provider semantic differences and uninventoried paths.

Evidence:
  Inventory, DFD, effective IAM/KMS grants,
  restore approval and access logs, retention lock tests,
  PITR chain checks, recovery drill reports,
  tests B01-B60, and security/business acceptance sign-offs.

Release Criteria:
  Valid backup paths operate; recoverability is demonstrated.
  Production/runtime principals cannot read or wipe all copies in tests.
  Measured RPO/RTO meet targets or gaps carry assigned owners.
  Unverified paths have risk owners and mitigations.

Owners:
  Business/Data Owners, Backup/DBA, Security/IAM,
  Platform/SRE, Application, Finance, and Incident Response.
~~~

**This ADR illustrates decision structure only.** Real deployments must verify exact provider immutability, retention, cross-account KMS, PITR, IAM granularity, and platform limits. Choosing Option B never guarantees compliance or immunity against all ransomware variants.

## 24. Backup and Snapshot Protection Design Checklist

### Data Scope and Architecture

- [ ] Inventoried all **databases, volumes, object stores, app state, identity state, policies, logs, and transaction dependencies** needing backup.
- [ ] Each backup/snapshot specifies **data owner, classification, tenant scope, purpose, retention, and recovery objectives**.
- [ ] Clearly distinguished **replicas, snapshots, base/incremental backups, WAL/PITR, object versioning, cold archives, and offline copies**.
- [ ] Every recovery point maps to required artifacts, logs, keys, and formats.
- [ ] RPO/RTO and business integrity criteria are agreed per asset, never confusing retention with RPO.
- [ ] Backup scope never silently widens when adding tables, volumes, schemas, or tenants.
- [ ] Multi-tenant backups are governed as multi-subject sensitive assets, never readable by any single tenant.

### IAM, Trust Boundaries, and Privileges

- [ ] Backup writers hold zero unneeded delete, restore, or decrypt permissions.
- [ ] Restore executors require explicit approval bound to **asset, recovery point, target, purpose, and TTL**.
- [ ] Operators, CI, KMS admins, and tenant admins cannot arbitrarily copy/share backups to unapproved targets.
- [ ] Checked indirect escalation: **AssumeRole, IAM grants, KMS policy edits, CI configs, storage lifecycle edits**.
- [ ] Separation of duties or compensating controls protect restores, deletions, retention bypasses, and key destruction.
- [ ] Production/runtime compromise cannot wipe all recovery copies within the threat model.
- [ ] DR vaults occupy truly independent failure domains, not merely another region under the same destroy-all admin.
- [ ] Backup/control-plane audits and alerts cannot easily be silenced/deleted by the acting principal.
- [ ] Access reviews and break-glass workflows enforce owners, TTLs, strong auth, and auditing.

### Encryption, Integrity, and Availability

- [ ] Backups in transit and at rest use encryption matching threat model and storage.
- [ ] KMS keys, grants, versions, and usage regions are tracked in manifests/DR plans without leaking key material.
- [ ] Key rotation, expiry, disabling, and destruction align with retention so valid copies never turn unreadable unexpectedly.
- [ ] KMS or backup outages never fall back to plaintext, public buckets, or admin credentials.
- [ ] Immutability/lock/retention modes are proven via real permission tests rather than marketing labels.
- [ ] Restore integrity checks verify manifests, checksums/provenance, chain/log continuity, and data consistency.
- [ ] Sufficient history survives to select points predating corruption or compromise per risk model.
- [ ] Dependent tools, configs, and app artifacts are recoverable alongside DB bytes.
- [ ] Backup monitoring tracks asset coverage, effective RPO, immutable copy health, and restore drill age.

### Restores and Data Lifecycle

- [ ] Restore targets default to isolated networks blocking unapproved public ingress/egress and payment/email jobs.
- [ ] Legacy accounts and credentials in old snapshots never reactivate automatically.
- [ ] Current deletion/retention rules apply before promotion using verified authorities rather than stale ledgers.
- [ ] DBs, object files, queues, event logs, and external provider transactions reconcile before resuming.
- [ ] Sensitive side effects like payments/refunds enforce idempotency and reconciliation.
- [ ] Tenant A cannot read full B/C data via multi-tenant snapshot restores or extractions.
- [ ] Temp files, restore staging, logs, job artifacts, and JIT grants are cleaned up post-drill.
- [ ] Backup retention and legal holds have dedicated owners/workflows without false instant-erasure promises on immutable copies.
- [ ] Copies sent to vendors, user devices, or manual exports are inventoried and governed accordingly.

### Acceptance Evidence

- [ ] **Negative tests** verify unauthorized share/delete/decrypt/restore and wrong targets fail.
- [ ] **Positive tests** verify valid asset restoration under least privilege.
- [ ] Tested broken backup chains, checksum mismatches, missing KMS grants, and dependency outages.
- [ ] Tested restoring multiple historical points, including near retention boundaries where required.
- [ ] Real RPO/RTO measured during restore drills rather than assumed from job schedules.
- [ ] Post-restore tests confirm stale permissions and revoked access stay closed.
- [ ] Verified audits, per-target states, data side effects, and remediation gaps.
- [ ] ADR documents cost, availability, immutability-vs-deletion tradeoffs, and residual risks.

### Eight Questions You Must Answer Before Production

1. If **production admin** privileges are compromised, which recovery points survive and who holds the decryption keys?
2. If both the production account and its KMS become unreachable, can DR copies still restore?
3. If a backup job reports success while missing one log segment, will your team notice before an incident?
4. If an operator restores a database predating a user's disablement, what stops stale permissions from reviving?
5. When a customer requests deletion while WORM backups remain in retention, how does the deletion workflow account for them?
6. If someone authorized to read metadata tries exporting a full snapshot, does IAM block it?
7. Before switching production traffic to a restored environment, who approves and who validates business/data integrity?
8. If the latest recovery point is tainted, do older clean points and a reliable method to pinpoint them exist?

## 25. Self-Assessment Questions

1. How do backups differ from snapshots, read replicas, and PITR?
2. Why might snapshots in the same account and credential boundary as production fail against ransomware?
3. Does an encrypted backup with a valid checksum guarantee restorability? What else could be missing?
4. How do RPO, RTO, and retention differ? Give a concrete example.
5. Why can a read replica propagate accidental deletes immediately instead of replacing historical backups?
6. How does crash-consistent differ from application-consistent?
7. How do you restore DB and object storage consistently when captured at different times?
8. Why can restoring a legacy payment DB trigger duplicate refunds?
9. How does one missing segment in a WAL/PITR chain affect recovery points?
10. What privileges should `BackupWriter` hold, and what must it lack?
11. Why can permission to edit KMS key policies equal permission to read backups?
12. How do you verify a DR account is **genuinely independent** of production admins?
13. Are object versioning and immutable retention identical?
14. Is a WORM backup guaranteed to be clean? Why or why not?
15. What bypass paths can different retention lock modes allow?
16. Why record backup encryption key references/versions inside manifests?
17. Does key rotation automatically invalidate old backups?
18. On KMS failure, why must you never save a "temporary" plaintext backup?
19. Should an operator authorized to create snapshots automatically hold share, restore, and delete rights?
20. Does a passed lab restore guarantee your DR plan always hits RTO?
21. When selecting a post-incident recovery point, why avoid blindly picking the latest one?
22. Why must restores enter an isolated zone before promoting to production?
23. How can a deleted data subject resurrect through an old snapshot?
24. How should a deletion ledger protect provenance, versions, and integrity?
25. Does a legal hold authorize administrators to browse held plaintext data?
26. Why is an HTTP 200 job status insufficient proof of asset coverage?
27. Which backup metrics matter more than counting snapshot files?
28. How must a recovery drill monitor external **side effects** outside the application?
29. If a negative test gets 403 yet already exported a backup file, did it pass?
30. What level of separation between backups and production is required to shrink blast radius?
31. Why does packing multiple tenants into one snapshot heighten restore risks?
32. What risks arise when copying full production databases into staging?
33. What else must Kubernetes recovery restore beyond YAML manifests and PV snapshots?
34. When a SaaS vendor claims "we take backups," what follow-up questions must customers ask?
35. If immutable backups keep 90 days yet systems must honor earlier deletions, what design balances both?
36. If all backups share one KMS key and every operator holds decrypt, what happens if that key or role leaks?
37. When a data owner mandates tight RPO, how do you verify the backup schedule truly delivers it?
38. When are offline/air-gapped copies worth considering, and what operational tradeoffs do they bring?
39. Describe a scenario where a backup's hash validates cleanly yet the restored app remains insecure.
40. How do least privilege, fail secure, defense in depth, and trust boundaries combine inside a backup ADR?

## 26. Summary: Protecting Recoverability and Data Simultaneously

Backups and snapshots are never "policy-exempt zones" simply because they exist for disaster recovery. On the contrary, they often hold **the most data for the longest time**, governed by **read/export/restore/delete** privileges capable of bypassing source API controls. Secure design identifies **which copies are genuinely needed**, builds **independent failure domains**, governs permissions, retention, and keys via **least privilege**, checks **integrity, consistency, and recovery chains**, and validates **restore drills** against **security and business acceptance gates**.

During incidents, avoid restoring stale snapshots into open networks or treating restored bytes as authoritative current state: reconcile **IAM, tenants, deletions, keys, job replays, and external transactions** first. When valid permissions, keys, or integrity evidence are absent, **fail securely** rather than loosening access; for emergencies, execute pre-designed **JIT/approval/audited** workflows.

**Key takeaway:** *A secure backup is one that is both resilient against unauthorized reads or destruction and provably restorable under proper privileges, accurate state, and tested procedures.* That protects **data confidentiality** alongside **system continuity**.
