# Disaster recovery copy: secure disaster recovery copies across the data lifecycle

## 1. What is a disaster recovery copy?

A **disaster recovery copy (DR copy)** is a copy of data and/or system state prepared to **restore service when the primary environment can no longer operate** due to infrastructure failure, deployment-region outage, sabotage, ransomware encryption, widespread misconfiguration, or major disruption. Depending on design, it may reside in **another region, a separate security account, an isolated backup vault, offline storage, or a standby environment**.

Within the **Backups and copies** chapter, a DR copy is not merely "an extra copy for safety". It expands **storage locations retaining data**, **decryption paths**, **access permissions**, **attack surface**, and **risk of resurrecting deleted data**. DR copies must therefore be governed alongside policies for **classification, data minimization, purpose and sharing limitation, masking, retention, deletion, and log/backup/test controls** in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module.

For example: a scheduling platform stores phone numbers, appointments, support notes, and payment statuses. The system needs recovery copies to maintain service if the primary region fails. That **does not mean** every debug log, temporary CSV file, expired message, or test dataset must be replicated indefinitely to the DR region.

> **Principle:** DR copies must suffice to restore **approved business capabilities**, while holding only **genuinely required data and configurations**, backed by an **owner, permissions, keys, placement, retention, test schedule, and post-restore deletion/reconciliation procedures**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **DR copies, backups, replicas, snapshots, archives, exports, and immutable/offline copies**.
2. Define **recovery scope, dependency graphs, RPO, RTO, data minimization, and consistency**.
3. Design a **copy inventory**, data classifications, and boundaries for **tenants, regions, accounts, recipients, and purposes**.
4. Apply **least privilege, encryption, KMS/HSM, key availability, segregation of duties, and ransomware defense**.
5. Select **hot/warm/cold recovery, point-in-time recovery, incremental/full backups, immutable, or air-gapped protections** per threat model.
6. Connect **retention, legal holds, deletion ledgers, and restore reconciliation** so deleted data does not resurrect.
7. Design **failover/failback, restore validation, integrity checks, DR drills, and incident handling**.
8. Build **YAML** policies, **JSON** copy registries, and illustrative **SQL, Java/Spring Boot, Mermaid, and Gherkin** artifacts.
9. Evaluate **coverage, evidence, achieved RPO/RTO, privacy risks, cost, and feasibility** without putting real data into test zones.

## 2. How do DR copies differ from backups, replicas, and archives?

| Mechanism | Primary purpose | Characteristics | Must not assume |
| --- | --- | --- | --- |
| **DR copy** | Recover a service or business capability post-disaster | Has playbooks, recovery dependencies, standby zones, RPO/RTO, testing | Every DR copy is immutable or survives source compromise |
| **Backup** | Provide restore points after errors/deletions/ransomware | Full, incremental, differential, PITR, retention schedules | Having backups means the whole app runs in another region |
| **Replica** | Copy mutations for high availability/fast reads/failover | Synchronous or asynchronous, near real time | Replicas protect against accidental deletes or replicated ransomware |
| **Snapshot** | Point-in-time volume/database/object state | Potentially copy-on-write, crash- or app-consistent | Every snapshot is source-independent or transaction-quiesced |
| **Archive** | Long-term storage for obligations or active basis | Kept long; retrieval may be slow/costly | Archives are DR copies or always fast to restore |
| **Export** | Extraction for sharing/reporting/migration | CSV, SQL dumps, PDFs, object bundles | Exports have sufficient consistency, rights, and dependencies for DR |
| **Immutable/WORM copy** | Limits tampering/deletion during lock window | Platform-enforced retention locks | Expired-purpose data can always be deleted immediately |
| **Offline/air-gapped copy** | Limits live-system attackers from destroying copies | Separated management/network paths, media ingestion/retrieval workflows | Zero access paths, zero operator errors, or media cannot be lost |

### Replicas aid availability yet replicate errors

If a `DELETE` lacking a `WHERE` clause hits primary, a synchronous replica executes the exact same mutation. If ransomware runs under database service privileges and corrupts records, replicas persist the encrypted/corrupted state too. **Replication never replaces independent recovery points**, and DR plans must separate **logical corruption/ransomware** from **physical infrastructure loss**.

### Existing backups do not guarantee usability

A snapshot may capture the database while missing **application secrets, schema migrations, network routing, IAM, DNS, certificates, KMS recovery paths, or startup ordering**. Recoverability must be proven via **restore drills and business-level validation**, not merely a "backup job succeeded" badge.

## 3. Disaster recovery is a workflow, not just a file

DR copies belong to an end-to-end **disaster recovery plan** comprising:

1. **Business Impact Analysis (BIA):** which services/capabilities need recovery, and outage impacts.
2. **Dependency inventory:** databases, event brokers, APIs, object stores, IAM, KMS, DNS, networks, configs, integrations.
3. **Recovery objectives:** RPO and RTO per workload tier.
4. **Copy strategy:** copy types, frequency, consistency, encryption, sites, lifecycles.
5. **Security boundaries:** who can create, read, list, delete, restore, or decrypt copies.
6. **Recovery runbook:** verifying sources, picking recovery points, provisioning environments, ordered restoration.
7. **Data protection controls:** classification, minimization, masking, deletion/hold reconciliation, recipient bounds.
8. **Verification:** integrity checks, app behavior, unauthorized access checks, retention, restored data correctness.
9. **Failover/failback:** shifting traffic, preventing split-brain, resyncing, resuming backup schedules.
10. **Evidence and improvement:** minimal metadata logs, reviews, drills, incident remediation, policy updates.

~~~mermaid
flowchart LR
    B["Business purpose / BIA"] --> S["Define recovery scope and RPO/RTO"]
    S --> M["Minimal classified copy manifest"]
    M --> C["Create protected DR copies"]
    C --> I[("DR copy inventory / retention")]
    C --> T["Integrity and isolated restore drills"]
    T --> D{"Recovery point valid?"}
    D -- "No" --> F["Remediate / rebuild safe recovery points"]
    D -- "Yes" --> R["Restore into controlled environment"]
    R --> P["Reapply current deletion, IAM and purpose rules"]
    P --> V["Business validation and safe cutover"]
    V --> A["Failback / reconcile / cleanup"]
    A --> I
    F --> C
~~~

**The "restore → reapply deletion" arrow is vital:** an older snapshot may be valid for DR while holding records legitimately deleted afterward. Never let users or consumers read recovered copies before **reconciling current deletions/permissions** within required scope.

## 4. Threat model: what do DR copies protect against and what harms can they cause?

| Scenario | DR requirement | New risk introduced by copies |
| --- | --- | --- |
| **Disk/node failure** | Recover from replica, snapshot, or consistent backup | Backups given broad IAM, lacking retention |
| **Full region outage** | Copy in separate failure domain with ready dependencies | Unapproved cross-region transfers or missing KMS keys |
| **Mass accidental deletion** | PITR/backup pre-error, choosing accurate point | Restoring snapshot resurrects expired-retention data |
| **Ransomware** | Clean recovery point isolated from attacker delete/edit | Online snapshots in same account wiped by attacker |
| **Silent data corruption** | Integrity checks, multiple points, app-level checks | Backups hold pre-existing corruption while jobs stay "green" |
| **Key loss or KMS outage** | Approved recovery path for needed keys/material | Overly broad key escrow or unprotected key copies |
| **Compromised backup admin** | SoD, immutable policies, logs, emergency controls | Admin extracts plaintext or wipes all snapshots |
| **Replicated credential compromise** | Restore clean config, rotate secrets | DR copy carries the exact exposed tokens/secrets |
| **Privacy deletion requests** | Block future reads, expire on schedule, reconcile on restore | DR copies prolong deleted data lifespans |
| **External recipient abuse** | Govern external copies or contract follow-ups | DR copies shared with vendors out of purpose |

### Two opposing dangers

- **Data loss from insufficient DR:** unrestorable backups, locked keys, missed RPO/RTO.
- **Data retention/exposure from excessive DR:** raw data duplicated across accounts/regions, broad keys/access, ownerless unexpiring copies.

Never fix the first danger by **"copying everything forever"**. Design around **business recovery purpose** and per-asset risk.

## 5. RPO, RTO, consistency, and prioritization

**Recovery Point Objective (RPO)** is the target **acceptable data-loss timeframe** upon recovery; **Recovery Time Objective (RTO)** is the target **time to restore service** after an outage. These are **vetted targets**, not observed measurements merely because they sit in YAML.

| Concept | Question | Illustrative example, not a universal SLA |
| --- | --- | --- |
| **RPO** | If primary region fails, how old may the latest valid copy be? | Active deliveries target losing no more than a few minutes of data |
| **RTO** | Once disaster is declared, how soon must functions resume? | Critical status APIs target recovery within an approved hour window |
| **Recovery consistency** | Do DBs, events, and objects reflect logically aligned state? | Payment states must not diverge from order states on recovery |
| **Recovery granularity** | Must one field/tenant recover or the whole DB? | One accidental message deletion shouldn't force whole-platform rollback |
| **Recovery dependency order** | Which services must come up first? | Identity/KMS/DB before apps needing decryption |
| **Actual recovery achieved** | Which RPO/RTO did a real drill hit? | Measured from timestamps/evidence and concrete test cases |

### RPO does not prove privacy

Very low RPO may demand **near-real-time replication**. Yet replicas can persist expired-retention records, cross unapproved regions, or mirror accidental deletions. **RPO/RTO and data-protection goals** must be evaluated together.

### Common trade-offs

- **Synchronous replication** avoids lost commits yet increases latency, network coupling, and replicates logical errors.
- **Asynchronous replication** relaxes latency constraints yet introduces lag and potential unshipped data on abrupt loss.
- **Periodic PITR/full snapshots** offer pre-error rollback points yet recover slower and lose post-checkpoint edits.
- **Cold/offline copies** better resist live compromises yet incur transport, mounting, key recovery, and startup time.

**Never pick technology from a single RPO/RTO number.** Account for corruption models, consistency, cost, permissions, geography, retention, key availability, and validation durations.

## 6. Tiering workloads by recovery value and data sensitivity

Not every table/log/file needs top-tier DR.

| Illustrative tier | Mission | Data considerations | Direction |
| --- | --- | --- | --- |
| **Tier A – critical operations** | Live bookings/transactions | Order states, schedules, refs, key metadata | Tight recovery points, clear consistency, frequent tests |
| **Tier B – supporting operations** | Support, mandatory operational reports | In-purpose case records, minimal attachments | Proportionate RPO/RTO, protected labels and retention |
| **Tier C – rebuildable derived data** | Caches, rebuildable search indexes | Derived indexes/chunks/previews | Consider rebuilding over separate raw copies, measuring time/cost |
| **Tier D – temporary/transient** | Temp exports, debug payloads, CI artifacts | Short-TTL copies or test data | Usually excluded from DR replication without clear justification |
| **Separately held records** | Records under valid hold/preservation | Scoped copies | Restricted access, controlled retention/recovery, no broad open rights |

### Copy only what recovery needs

To restore **appointment statuses**, many **indexes/caches** can rebuild from primary. Copying **full contact caches** to DR may be unnecessary. Conversely, recovering message attachments by backing up DB rows alone leaves the app running with broken files. Decisions must rest on **dependency maps and restore drills**.

### Should deleted data remain in older recovery points?

An immutable backup may continue holding legitimately deleted data under **vetted backup retention**. This trade-off requires **restricting access, blocking non-DR use, enforcing expiry, and anti-resurrection on restore**—never interpreting backup persistence as permission to revive data in production.

## 7. Data inventory and copy registry for DR

A **DR copy registry** clarifies which copies exist, why, where, under what permissions, and until when.

| Attribute | Purpose |
| --- | --- |
| **`copy_ref` / `source_asset_ref`** | Identifies copy and source |
| **`owner` / `recovery_service_ref`** | Who is accountable and which capability it recovers |
| **`classification` / `scope`** | Sensitivity, tenants, fields/categories, excluded data |
| **`copy_type` / `consistency`** | Replica, snapshot, PITR, immutable, object copy; app/crash-consistent |
| **`source_version` / `recovery_point`** | Source snapshot/log position or verified recovery point |
| **`location` / `failure_domain`** | Region, zone, account, isolated vault, environment |
| **`recipient`/`access scope`** | Which workloads/admins can list, create, delete, restore, decrypt |
| **`encryption`/`key_ref`** | Key identity/scope and recoverability if primary fails |
| **`immutability`/`retention`** | Lock mode, start/end, lifecycle expiry, hold conditions |
| **`dependencies`** | KMS, DNS, configs, schemas, apps, secrets, queues |
| **`integrity evidence`** | Checksum/manifest checks and restore drill results |
| **`deletion`/`restore reconciliation`** | Ledger/tombstone versions, post-restore obligations |
| **`cost`/`egress controls`** | Volume, access, replication, retrieval budgets |

### Illustrative DR copy registry JSON

~~~json
{
  "copy_ref": "dr-copy-demo-041",
  "source_asset_ref": "booking-primary-db",
  "recovery_service_ref": "booking-critical-flow",
  "owner_ref": "booking-data-owner",
  "classification_ref": "confidential-booking-data",
  "copy_type": "PITR_RECOVERY_SET",
  "recovery_point_ref": "pitr-demo-2026-11-30T08",
  "consistency_ref": "database-transaction-consistent",
  "destination_ref": "isolated-dr-account-region-demo-b",
  "failure_domain_ref": "separate-account-and-region",
  "encryption_key_ref": "approved-dr-key-ref",
  "key_recovery_plan_ref": "dr-key-access-playbook-v2",
  "immutability_ref": "approved-immutable-copy-window",
  "retention_ref": "critical-service-dr-schedule",
  "current_lifecycle_state": "PROTECTED",
  "restore_requires_deletion_ledger_ref": "current-deletion-ledger",
  "last_integrity_check_ref": "integrity-check-demo-021",
  "last_restore_drill_ref": "restore-drill-demo-014"
}
~~~

**All IDs and values are synthetic.** Registries never hold raw personal data or keys. Metadata still reveals topology, data types, and backup schedules, requiring IAM, encryption, access logging, and its own retention.

## 8. Data lineage: one copy can span multiple data layers

A service recovery image may bundle **databases, attachments, runtime configs, environment variables, log files, temp exports, connection strings, cached session tokens, TLS keys, search outputs, or debug dumps**. These are **infrastructure-created copies**, rarely pure "database-only" copies.

~~~mermaid
flowchart TD
    SRC["Classified production sources"] --> DB[("Database + PITR logs")]
    SRC --> OBJ[("Attachments / object versions")]
    SRC --> MSG[("Broker + offsets / DLQ")]
    SRC --> CF["Config / manifests / dependency versions"]
    SRC --> LOG[("Logs / traces / diagnostics")]
    DB --> DR[("Protected DR recovery set")]
    OBJ --> DR
    MSG --> DR
    CF --> DR
    LOG -. "Only if necessary and approved" .-> DR
    DR --> STG["Isolated restore environment"]
    STG --> CLR["Reapply current deletion / IAM / retention"]
    CLR --> APP["Validated recovery service"]
~~~

### Three lineage risks

1. **Unapproved sources added:** new deployments write sessions/tokens onto snapshotted volumes; sensitive data silently flows into DR.
2. **Required sources omitted:** DB backup passes while object storage/manifests are missing, breaking restoration.
3. **Unmanaged derived copies:** search embeddings, PDF previews, or temp files deleted on primary linger inside DR images.

Mitigate by governing **backup selection rules, file exclusions, data contracts, and versioned manifests**; verify via **authorized restore drills and inventory scans**, not just job names.

## 9. Classification, sensitivity, and DR copy scope

DR copies typically **inherit source classification**, sometimes carrying **greater impact** by aggregating multiple tenants or business domains.

| Illustrative label | Example | Controls when copying to DR |
| --- | --- | --- |
| **Public** | Approved published data | Integrity, provenance, availability, ensure no unpublished versions mix in |
| **Internal** | Metrics, secret-free business configs | IAM, source/version control, approved DR regions |
| **Confidential** | Customer contacts, appointments, addresses | Encryption, purpose/region restrictions, restore IAM, audits, and retention |
| **Restricted** | Authentication secrets, key material, ultra-sensitive records | Avoid needless duplication; dedicated secret managers/KMS and heightened approvals |
| **Unlabeled/unknown** | New files, unclassified logs | Never assume Public; classify/hold or apply temporary floor protection |

**Taxonomy is illustrative**; apply your organization's real label scheme. Encrypted copies do not become Public; recipients or DR operators may still hold decrypt rights.

### Multi-tenant aggregation

One DB snapshot may hold tenants A, B, and C even when recovery tests concern only tenant A. Operators restoring **full production snapshots into staging** can expose other tenants. Enforce **separate restore workspaces, controlled access, masking/synthetic test data, and no production copies in lower-trust environments** absent justified workflows.

### Aggregate impact

A DR vault centralizing **all orders, conversations, and billing references** carries higher blast radius than isolated tables. Enforce tight access, split data/key domains where feasible, monitor reads, and prepare DR credential compromise response plans.

### Store raw or minimized copies?

If DR aims to **restore valid business operations**, necessary source data must be backed up accurately enough to recover. Yet **log payloads, PII in temporary exports, token caches, and test fixtures** need not follow blindly. For **derived datasets**, consider backing up **schemas/lineage/build recipes** and rebuilding rather than copying raw payloads, if RTO/RPO and dependencies allow.

## 10. Purpose-to-copy mapping and data minimization

Build a matrix of **recovery purpose × data type × recovery method**. Never blindly apply production DB retention or scope to every copy.

Legend: **R = Required**, **C = Conditional**, **D = Derivable/Rebuildable**, **N = Not Needed**.

| Asset category | Booking recovery | Support recovery | Reporting recovery | Non-real-data DR drill |
| --- | --- | --- | --- | --- |
| **Appointment refs/status/time** | R | C | D | Synthetic fixture |
| **Contact phone/email** | C per real use case | C per valid case | N | N, use synthetic |
| **Minimized payment reference** | C | N | C if suitable | Synthetic fixture |
| **Raw payment secrets/credentials** | N if dedicated vault used | N | N | N |
| **Support notes** | N | C while retention valid | N | Synthetic fixture |
| **Unexpired attachments** | C per workflow | C | N | Synthetic fixture |
| **Search/analytics indexes** | D | D or C if RTO demands | D | Synthetic rebuild |
| **Broker offsets, outbox/inbox states** | C/R per consistency | C | C | Fixture |
| **Temporary CSV/PDF exports** | N if regenerable | N unless special need | N | N |
| **Body-containing debug logs** | N by default | N | N | N |
| **Retained audit metadata** | C per schedule/obligation | C | C | Synthetic events |
| **Deletion ledger/tombstones** | R against resurrection | R | R if relevant | Synthetic ledger |

**R does not authorize copying to arbitrary regions**; data owners, classifications, legal/contractual conditions, IAM, and lifecycles still govern.

### Minimization levers

1. **Exclude:** drop temporary exports, build artifacts, unneeded debug dumps.
2. **Separate:** isolate secrets in secret/key managers with separate DR workflows, outside DB dumps.
3. **Rebuild:** regenerate search/caches/analytics from restored, deletion-reconciled sources.
4. **Project:** back up task-sufficient data products instead of full entities where architectures support it.
5. **Expire:** enforce TTL/lifecycles on backup generations and drill-created copies.
6. **Protect:** apply encryption, IAM, integrity, and access evidence to mandatory copies.

### Never exclude data simply because it is "rarely accessed"

A rarely opened attachment may be **retained transaction evidence**, or a tiny outbox row may be essential to avoid double-sending orders on failover. Minimization must follow **business dependencies and obligations**, not just query frequency.

## 11. DR topology: hot, warm, cold, and isolated backups

| Model | Description | Strengths | Risks/conditions |
| --- | --- | --- | --- |
| **Hot standby** | Near-ready infrastructure, continuous replication | Fast recovery when properly tested | Cost, replicated corruption, broad access surface |
| **Warm standby** | Partial infrastructure ready; requires scaling/restore | Balances speed and cost | Relies on deployments/keys/networks and playbooks |
| **Cold standby** | Stores recovery artifacts; provisions on incident | Cuts cost and runtime exposure | Longer RTO; must verify IaC and key readiness |
| **Cross-zone replica** | Replica in separate failure zone within same region | Protects against zone failure and aids HA | Fails if entire region goes down |
| **Cross-region DR copy** | Backups/replicates to another region | Protects against region loss, architecture-dependent | Residency/transfer policies, cost, lag, KMS locality |
| **Isolated immutable vault** | Copy in separate account/permission domain with lock | Resists deletion/tampering from compromised prod rights | Admin/root access, keys, lock settings, and recovery need testing |
| **Offline/air-gapped backup** | Copy disconnected from live primary network | Limits lateral movement/ransomware blast radius | Sync cadence, transport/custody, integrity checks, RTO |

### Choose by threat model, not marketing names

A "DR region" governed by the **same organization admin credentials** can still be wiped if admin accounts fall. An "immutable backup" fails if **keys are deleted** or locks misconfigured. A "cold backup" fails when **restore tools/configs become incompatible**.

### Multiple recovery points

Plans may pair **replication** for rapid hardware failures with **independent recovery points** against corruption/ransomware. These layers need **distinct retention and permissions**; never replicate all points indefinitely. Layering works only when **a single attack/failure cannot destroy all layers simultaneously**.

## 12. Consistency: snapshots, PITR, transaction, and event boundaries

DR consistency governs whether **applications actually start cleanly for business**.

### Consistency levels to distinguish

| Level | Meaning | Risk |
| --- | --- | --- |
| **Crash-consistent** | Equivalent to sudden power loss at an instant | Apps need recovery journals; cross-system workflows unaligned |
| **Application-consistent** | App/DB coordinated a valid checkpoint | Still can miss transactions across DB, brokers, object stores |
| **Transaction-consistent DB** | DB recovers transactions per engine guarantees | Does not auto-align event/object versions |
| **Point-in-time recovery (PITR)** | Restore base then replay logs to chosen timestamp | Needs continuous intact logs and deletion-safe target selection |
| **Cross-system consistent checkpoint** | Coordinated via workflows/outboxes/inboxes, manifests, recovery order | Requires explicit protocol; no free global ACID |

### Booking–payment–notification example

~~~text
T0  Booking stored: state=PENDING.
T1  Payment provider accepted payment reference.
T2  Booking updated: state=CONFIRMED.
T3  Outbox event written for notification.
T4  Notification consumer sent reminder.
T5  DR snapshot of DB taken while broker is at another offset.
~~~

Restoring DB to T2 while replaying the broker from pre-T3 can **duplicate notifications** or lose confirmations. Require **idempotency, outbox/inbox, external reconciliation, offsets/positions, and replay rules**, not merely "back up both DB and Kafka".

### PITR and deletion

Rolling PITR back before an accidental deletion fixes errors, yet rolling back prior to **legitimate privacy/retention deletions** demands **reapplying the current deletion ledger and purpose/authorization** before serving. Never treat "full table restore" as permission to undo all deletions.

### Appropriate checkpoints

A recovery set should capture **DB recovery points, broker offsets/watermarks, object version refs, schema versions, app build/config versions, key refs, and deletion-ledger watermarks**. These refs are sensitive metadata; protect them and exclude access tokens.

## 13. Snapshot/PITR pipelines: integrity and selection safeguards

A backup/DR pipeline should follow these stages:

1. **Classify and select** assets per recovery plan.
2. **Capture consistent points** via proper DB/storage mechanisms; log transaction/log positions.
3. **Export over protected channels** without leaving long-lived plaintext staging.
4. **Encrypt and authenticate** copies, managing key refs/versions.
5. **Verify transfer integrity** via checksums/manifests, not just HTTP success.
6. **Record inventory:** `copy_ref`, location, scope, retention/locks, keys, recovery points.
7. **Enforce access boundaries:** backup writers cannot delete immutable copies or decrypt arbitrary snapshots.
8. **Lifecycle older copies** per schedule and scoped holds.
9. **Test restores in isolation** using synthetic data or protected environments.
10. **Check corruption/ransomware indicators** before picking production recovery points.

### Hashes/checksums cannot replace encryption

Checksums catch transit bit-flips or byte edits, yet **provide no confidentiality**. When attackers can modify both files and checksums, use **authenticated manifests/signatures or provenance controls**. Hashes of low-entropy personal fields can be guessed; never publish raw PII hashes.

### Untrusted sources post-incident

When primary is suspected compromised, continuing to replicate **all data/runtime images** to DR can propagate malware, tokens, and tampered records. Run **recovery point triage**: verify clean snapshots, integrity, image provenance, rotate credentials, and restore inside isolation.

## 14. Cross-region, cross-account, and sharing conditions

A DR copy in another region is a **storage transfer/sharing action** across boundaries, even within the same organization.

| Boundary | Questions to answer |
| --- | --- |
| **Region/country** | Where are assets stored/processed, and are data-location/cross-border conditions vetted? |
| **Cloud account/subscription** | Who owns it; are there shared global admins or overly broad cross-account roles? |
| **Provider/vendor** | Which providers process data, and what are contract/onward-access terms? |
| **Tenant** | Do multiple tenants share one DR vault? Do restores/tests isolate rows? |
| **Environment** | Is production data leaking into development/test? |
| **KMS boundary** | Where do keys live; if primary fails, can DR decrypt within scope? |
| **Network/egress** | Over what channels do copies travel—TLS, endpoint verification, traffic controls? |

### Never infer specific legal rules from technical flags alone

Encrypting data in region B **does not by itself prove** compliance with cross-border/regional rules. Evaluate **data types, party roles, purposes, contracts, processing conditions, and applicable rules**. This lesson sets no universal statutory checklist.

### DR is not an avenue to expand business access

A provider or DR admin restoring infrastructure **does not automatically** gain permission to read customer messages or export customer DBs. **IAM, role separation, encryption, key grants, and monitored break-glass** must preserve the line between **copying/restoring** and **reading business payloads**.

## 15. Encryption and key recoverability

An encrypted backup missing usable keys is **unrecoverable**; conversely, backups easily decrypted across accounts widen exposure.

### Balanced key architecture

~~~mermaid
flowchart TD
    PROD["Classified primary data"] --> CAP["Approved backup writer"]
    CAP --> ENC["Envelope encryption / authenticated copy"]
    ENC --> VAULT[("Isolated DR copy vault")]
    KEY["Approved KMS/HSM key hierarchy"] --> ENC
    KEY --> REC["Scoped key recovery path"]
    VAULT --> REST["Isolated DR restore role"]
    REC --> REST
    REST --> VERIFY["Integrity / permission / deletion checks"]
    VERIFY --> SVC["Recovered authorized service"]
    AUD[("Safe key and restore audit")] -. "Events" .- KEY
    AUD -. "Events" .- REST
~~~

### Key controls

| Area | Control |
| --- | --- |
| **Encryption at rest** | Snapshots/objects/backup media and sensitive metadata protected |
| **Encryption in transit** | TLS and endpoint verification across copy/restore paths |
| **Key hierarchy** | Appropriate DEK/KEK avoiding one key spanning unrelated assets where feasible |
| **Key availability** | DR has tested key recovery paths when primary KMS/region is down |
| **Key IAM** | Backup writers cannot decrypt by default; restore roles need approval and scope |
| **Key rotation/recovery** | Compatible with backup generations; never destroy keys needed for obligated recovery |
| **Audit** | KMS/restore metadata logged; never log raw DEKs/KEKs, secrets, or key material |
| **Crypto-erasure** | Assess only when key scopes/copies/retention align; revoking rights differs from destruction |

### Blindly copying keys is dangerous

Never embed **private keys, root secrets, or raw env vars** inside DR images readable by all backup admins. With multi-region KMS or key replication (where supported), define explicit **governance and recovery paths** rather than assuming keys exist everywhere automatically.

### What if primary KMS is completely lost?

DR drills must test **primary KMS unavailability**, not just network failover while still fetching keys from primary. If recovery depends on keys in the failed domain, real RTOs can blow past targets despite intact DB copies.

## 16. IAM, SoD, and destructive actions on DR copies

Separate permissions for **create copy, list inventory, restore, decrypt, modify retention, delete, rotate key, approve DR activation** by role and risk.

| Role | Needed rights | Not granted by default |
| --- | --- | --- |
| **Backup writer** | Writes copies per policy to approved vault | Deleting/shortening immutable retention, reading plaintext |
| **Backup inventory reader** | Views operational metadata | Accessing snapshot contents or keys |
| **DR restore operator** | Triggers approved restores into isolated zones | All tenants, all backup generations, or prod data exports |
| **Key custodian** | Manages key policies/recovery per SoD | Reading customer/message data via key administration |
| **Security reviewer** | Verifies incidents, compromises, and restore approvals | Arbitrary data edits or unaudited permission loosening |
| **Data/privacy owner** | Governs scope/retention/deletions and approved regions | Direct infrastructure overrides skipping change control |
| **Retention worker** | Executes lifecycles against policies/manifests/holds | Blanket deletion of all DR copies |
| **Audit/control owner** | Reviews copy inventory, drills, outcomes, pending gaps | Viewing raw PII unless required |

### Separation of duties

Compromising a **backup writer token** must not allow **wiping all recovery points**. A restore operator must not pull **production snapshots onto laptops/dev tenants**. High-impact actions need **dual control, JIT access, step-up auth, approvals, and audited break-glass**.

### Break-glass is not a blanket bypass

When a disaster is declared, an **emergency workflow** can enable scoped key/restore actions tied to an incident ref, expiry, logs, and post-review. Never use emergencies to waive **tenant isolation, recipient checks, hard prohibitions, or deletion obligations**.

### Do not overlook root-level controls

Immutable/vault protections can still be undone by **organization/root-level admins or pre-lock config edits**. Threat models must check **control-plane compromise, account recovery, policy mutations, and email/MFA dependencies**, not only runtime service roles.

## 17. Ransomware resilience: immutable, isolated, and clean recovery points

A DR copy helps only if **it resists the same attack path that compromised primary**. Ransomware can:

- Encrypt/overwrite primary data while corruptions **replicate**.
- Delete or shorten backup retention in the same account if privileges overlap.
- Destroy **backup catalogs, manifests, keys, IAM, or management planes**.
- Plant malicious payloads/credentials inside recovery images.
- Break **PITR log chains** or taint the latest snapshot.
- Exfiltrate plaintext via backups/exports even while copies stay intact.

### Defense-in-depth layers

| Layer | Role |
| --- | --- |
| **Immutable retention/locks** | Blocks editing/deleting recovery points inside approved windows |
| **Separate account/control plane** | Prevents compromised prod credentials from wiping copies |
| **Offline/air-gap copies** | Limits lateral movement in appropriate models |
| **Independent keys and recovery plan** | Enables recovery if source KMS/credentials fall |
| **Multiple validated points** | Allows picking pre-corruption points rather than just the latest |
| **Integrity/provenance verification** | Detects tampered copies or swapped restore tools |
| **Destructive API monitoring** | Alerts on snapshot deletions, lock edits, mass exports, key policy changes |
| **Regular isolated restore drills** | Proves copies decrypt and run applications end-to-end |

### Immutability and deletion can collide

A copy **locked against early deletion** may hold records that later expire or get deletion requests. Vet **retention lock windows, usage restriction methods, expiry, and restore reconciliation** when provisioning vaults. Never pick arbitrary multi-year locks and blame "can't delete"; equally, never break ransomware defenses by letting every operator shorten locks.

### Never restore the newest copy without verification

**Newest backup ≠ clean backup.** Investigate compromise timelines, tampered/stolen data, pre-incident checkpoints, clean configs/keys, and safe replay of post-point valid transactions. Restore into **isolation** to scan/verify before cutover.

## 18. DR copy retention: distinct from source data lifecycles

**Source retention**, **DR copy retention**, **object-version retention**, **audit retention**, and **holds** can differ, yet must be defined and reconciled together.

| Asset | Preservation need | Limits to specify |
| --- | --- | --- |
| **Live customer record** | Source purpose and legal/business conditions | Field-level deletion, object lifecycles, access |
| **Periodic DR snapshot** | Rollback/restore within recovery window | Expiry, immutability window, key scope, region, owner |
| **PITR logs/WAL** | Recovery between snapshots | Log chain retention, encryption, log hygiene |
| **Replica** | HA and zone/node recovery | Replicates deletes/corruption; no historical point guarantee |
| **Temporary restore workspace** | Drills or incident recovery | Workflow-bounded short TTL, privileged IAM, cleanup |
| **Diagnostic image** | Incident triage when justified | Secret/PII risks, explicit hold/expiry, isolation |
| **Deletion ledger** | Prevents resurrecting deleted data | Minimal metadata; retained at least across restore horizon |
| **Backup audit evidence** | Proves backup/restore/lifecycles | No raw payloads; independent retention |

### Recovery windows vs. anti-resurrection windows

While retaining **older backups** across a window, **deletion state** must remain reapplicable whenever any copy in that window restores. Size **tombstone/deletion ledger** retention across the **restore horizon, log retention, and reuse/replay risks**, never pruning deletion metadata the moment primary hard-deletes finish.

### Never assume "no online copies" means clean

Backups may have tiered into **cold archives**, or older copies may sit in **object versioning**. Inventories must track **storage classes, accounts, generations, and lifecycle job outcomes**; checking only active buckets misses copies due for expiry.

### Retain only with justification

RTO/RPO do not justify keeping **years of snapshots**. Backup generations require **approved retention windows and expire/recycle jobs**, plus time-bound, owned hold exceptions. Test/drill environments must never become unexpiring storage.

## 19. Deletion and legal holds: handling immutable DR copies

Deletion workflows must separate **halting production use** from **technical constraints of immutable DR copies**.

### States to track

| State | Interpretation |
| --- | --- |
| **SOURCE_DELETE_COMPLETED** | Source target deleted within verified scope |
| **MANAGED_ACTIVE_COPIES_PURGED** | Managed live copies/caches/indexes cleared |
| **DR_COPY_PRESENT_UNTIL_APPROVED_EXPIRY** | DR copy stays inside bounded protection window with restricted use |
| **RESTORE_RECONCILIATION_REQUIRED** | Any restore from this copy must reconcile current deletion state |
| **DR_COPY_EXPIRED_AND_PURGED** | Lifecycle removed DR target per defined mechanism/evidence |
| **DEFERRED_BY_VALID_HOLD** | Deletion deferred by justified, scoped hold |
| **UNKNOWN_OR_PARTIAL** | Lacks evidence for one or more targets; never report complete |

### Legal holds differ from read/share permissions

A hold may mandate keeping certain records, **without granting operators, testers, or partners permission** to browse them. Once released, **recalculate retention eligibility** and run cleanup per policy so holds never silently turn into unowned permanent retention.

### Never prematurely claim "all copies deleted"

In architectures with immutable backups, truthful reporting states: **"Data is no longer served across verified active targets; DR copies remain inside protected retention windows until scheduled expiry; any restore applies the current deletion ledger before resuming service."** This differs from **immediate physical erasure across all media**.

### What if policy genuinely mandates deletion before locks expire?

This demands **governance/risk/privacy/legal review** and fitting technical design. Never break WORM locks or destroy shared keys wiping valid data. Evaluate **granular encryption/key scopes, selective backup designs, short eligible immutable windows, and restricted restore + future expiry** under applicable conditions. Never claim a single technical trick satisfies all legal regimes.

## 20. Deletion ledgers and restore anti-resurrection

**Resurrection** happens when an old snapshot holds a legitimately deleted record, and restoring brings it back as **ACTIVE** to be served by APIs/workers.

~~~text
T0  Customer message M-042 is valid and backed up in snapshot S1.
T1  Retention ends; message M-042 is legitimately deleted.
T2  Deletion ledger L2 records source_ref, version, effective time.
T3  Primary region fails; DR restores from S1.
T4  Without L2, M-042 can reappear or be recreated by event replay.
T5  Apply L2 and current policies before public serving;
    M-042 stays nonservable, cleanup runs across restored targets.
~~~

### Two non-interchangeable sources of truth

- **Backup snapshot** states data as it stood **at capture time**.
- **Current deletion/retention/permission ledger** states what data **is permitted to exist, be served, and processed today**.

Restores must combine **both**, never treating snapshots as current permission authority.

### Safe data-restoration sequence

1. Identify the **recovery point** and copy trustworthiness.
2. Build an **isolated restore environment** lacking public endpoints or consumer egress.
3. Restore databases/objects/brokers per consistency plan.
4. Load the **current deletion ledger/tombstones** from a trusted source immune to backup rollback, or equivalent verifiable mechanism.
5. Apply **do-not-serve flags, purge actions, updated retention/hold rules**, and reconcile objects/versions.
6. Revalidate **current actor/tenant permissions, partner assignments, grants, and key policies**.
7. Rebuild **search/caches/materialized views** from the deletion-filtered dataset.
8. Block **event replays/job retries** carrying deleted data or stale permissions.
9. Run **privacy/security/business validations** and record coverage/evidence.
10. Open public traffic/partner egress only after hard gates pass.

### Watch out for deletion ledgers inside the same backup

If the ledger is **rolled back alongside snapshot S1**, deletions from T1–T2 vanish. Maintain an **independent durable history/reconciliation source** and recovery workflow ensuring the ledger reaches a current watermark before serving. If the current ledger is unreachable, **hold/quarantine recovery** rather than exposing stale data.

## 21. Restore permissions and grants also require reconciliation

Not only business data goes stale: **IAM grants, session tokens, external share links, approval records, service credentials, partner assignments, and policy versions** inside snapshots can revert to outdated states too.

| Restored asset | Risk | Required action |
| --- | --- | --- |
| **User roles/grants** | Revoked users regain read access | Reconcile against trusted current identity/authorization state |
| **Recipient allowlists** | Former partners resume receiving shares | Verify recipient registry/contracts and disable stale flows |
| **API tokens/sessions** | Old tokens reactivate or leaked secrets return | Rotate/revoke; never blindly restore tokens |
| **KMS grants/key policies** | DR roles retain overly wide decrypt rights | Apply current key policies and scoped restore roles |
| **DLP exceptions** | Expired exceptions reactivate | Re-evaluate current policies, expirations, and approval versions |
| **Retention/holds** | Expired records reused; unreviewed old holds persist | Apply current schedules, holds, and deletion ledgers |
| **Queue/outbox jobs** | Re-sends data to stale recipients | Reauthorize, idempotency, and replay guards |

### Guard against fail-open external dependencies

During a disaster, IdPs or policy registries may be unreachable. Never flip endpoints to **allow all** as a workaround. Engineer **approved emergency authorization**, scoped roles, and safe degradation for non-PII functions. Where mandatory constraints cannot be verified, keep high-risk data **held/restricted** per policy.

### Auditing post-DR decryption

A key custodian may unlock keys to **restore the DB**, yet that grants reviewers no business right to read all customers' phones/addresses. Record **key operation metadata, restore actors, scopes, and purposes** without logging raw keys or data.

## 22. DR drills: testing without spreading production data

**DR drills** are vital, yet cloning full production datasets into shared staging/test accounts accessible to developers is a major flaw.

### Four testing tiers by risk

| Option | Data | When suitable |
| --- | --- | --- |
| **Synthetic workload restore** | Fake data, fake identifiers, test keys | Testing workflows, automation, schemas, permissions, baseline RTO |
| **Masked/tokenized derivative** | Justifiably transformed copy, restricted mappings/keys | Testing logic with realistic structure; needs re-identification review |
| **Isolated production-data restore drill** | Real data inside production-equivalent/stricter isolation | When true recovery proof is mandatory; needs approvals, IAM, no-egress, cleanup |
| **Tabletop/simulation** | No real data; exercises runbooks and decisions | Testing ownership, dependencies/failures; never replaces physical restore |

### Isolated production drill checklist

1. **Approve scope, rationale, actors, environment, data categories, and timeframe.**
2. Restore inside an **isolated account/network** with zero public endpoints.
3. Enforce **least-privilege JIT access**, audits, and restricted decryption.
4. **Never run live** email/SMS/payment/export/webhook consumers; use safe sinks or block egress.
5. Reconcile **current deletions/retention/holds** before querying test data.
6. Ban **debug body logging** and raw screenshots/exports outside the workspace.
7. Seed **synthetic probe records** to measure observable flows.
8. Verify **restore consistency, app health, and business invariants**, not just DB startup.
9. Post-drill, **delete temporary volumes, snapshots, object exports, caches, keys/session grants, and logs on schedule**.
10. Record **evidence and limitations**, never saving full production data as proof.

### Synthetic tests do not prove everything about production

Synthetic data prevents leaks yet may miss **scale, schema drift, key compatibility, real backup artifacts, and cross-system consistency**. Combine drill tiers **by risk and authorization**, never assuming synthetic drills alone prove every DR claim.

## 23. Failover and failback must not corrupt data or purpose

**Failover** shifts traffic to the DR environment. **Failback** returns operations to primary (or a new primary) once stabilized. Both risk **concurrent writes in two places**, causing split-brain, duplicate notifications, and conflicts.

### Reference failover sequence

1. Declare **disaster** per authority/incident plan; define scope.
2. Assess **source compromise** and pick a clean/viable recovery point.
3. Provision **identity, KMS, network, data copies, and app versions** at DR.
4. Guarantee a **single write authority** or vetted conflict-handling protocol.
5. Restore and **apply current deletion/permission/retention rules**.
6. Quarantine/disable **outbound side effects** until state/idempotency checks pass.
7. Run validations and measure actual RPO/RTO.
8. Cut over traffic with monitoring, rate limits, and rollback criteria.
9. Record **promotion time, authority epoch/term, recovery watermark**, owners, and evidence.

### Split-brain

If old primary still accepts writes after DR opens writes, conflicting mutations diverge. Naive failback merges can resurrect deleted data or fire duplicate events. Enforce **fencing/leader epochs/lease protocols or consensus cutovers** per platform—never flip DNS and hope old primary dies.

### Failback must reconcile, never blindly overwrite

Returning to primary requires reconciling **new DR writes, deletion tombstones, recipient grants, external side effects, schema versions, and event offsets**. Never overwrite DR with an old primary snapshot that discards valid deletions or transactions processed during failover.

### Notifications, payments, and partner actions

A reminder or payment capture already executed at DR **must not re-fire** via event replay on failback. Enforce **business idempotency keys, external reconciliation, and consumer watermarks**. If a contact's sharing permission expired, post-DR consumer replays must not resend to partners under stale approvals.

## 24. DR copy retirement: cleanup after recovery and drills

Post-DR or post-drill remnants can include:

- **Temporary restored DB volumes, snapshots, and clones**.
- **Recovered app instances** with caches and logs.
- **Unpacked/decrypted staging artifacts**.
- **Object versions, exports, search indexes, and report snapshots**.
- **Temporary IAM roles, credentials, service accounts, signed URLs, and key grants**.
- **Broker retries/DLQs and replay checkpoints**.
- **Test evidence** potentially holding accidental raw data.

### Cleanup workflow

1. Build a **resource manifest** of items created during the DR run, owners, and classifications.
2. Shut down **active workloads** and outbound connectors.
3. Revoke **temporary IAM/session/key grants** and rotate secrets used during recovery.
4. Delete/cloak **restored datasets, volumes, file exports, caches/indexes** per retention and holds.
5. Check remaining **object versions/snapshots/replicas** in managed scope.
6. Reconcile **backup retention** so foundational recovery points are not accidentally wiped.
7. Clean up **audit/log copies** per approved schedule without keeping raw diagnostics.
8. Log **per-target cleanup outcomes**, marking PENDING/UNKNOWN if unverified.
9. Review **incident lessons and policy drift**; update runbooks.

### Never accidentally delete copies needed for ongoing recovery

An operator trying to "clean DR after failback" by **deleting an entire bucket** can wipe policy-mandated backup generations and key references. Cleanup must distinguish **temporary restore artifacts** from **protected DR recovery sets** via refs/versions/owners, never ambiguous directory names.

## 25. Recovery runbook: who does what, and in what order?

A usable DR copy needs a **tested runbook**, not just an architecture diagram.

| Stage | Tasks | Minimum evidence |
| --- | --- | --- |
| **Declare** | Confirm disaster, authority, scope, incident ref | Decision, timestamp, authorized actor |
| **Contain** | Block unsafe write paths, check compromise, preserve evidence | Fencing/isolation decision |
| **Select** | Pick copy/point meeting RPO and cleanliness/integrity | `copy_ref`, source position, validation |
| **Authorize** | Issue narrow JIT restore/key access | Grant/expiry, SoD, actor, and purpose |
| **Provision** | Stand up network, IAM, KMS, DB, object store, app version | IaC/dependency versions |
| **Restore** | Recover per consistency/recovery order | Restore jobs, checkpoints, errors |
| **Reconcile** | Apply current deletion ledger, IAM, recipients, retention | Ledger watermark, outcomes |
| **Validate** | Verify business/security invariants and no-egress pre-cutover | Test reports and gaps |
| **Cut over** | Grant write authority and shift traffic safely | Promotion epoch, health, timestamp |
| **Fail back/retire** | Sync data and clean temporary copies/grants | Cleanup evidence, residual risks |

Disasters can knock out primary owners. Maintain **controlled backup authority**, emergency approval paths, and audits. **Break-glass** is never license to wipe immutable backups or export production data arbitrarily. Because runbooks reveal topologies, key paths, and IAM roles, restrict their access and omit raw secrets.

## 26. Policy YAML: purpose-bound creation and use of DR copies

The example below is a **data-formatted governance policy**, not directly runnable configuration for a cloud vendor. Owners must approve RPO/RTO and durations per workload.

~~~yaml
policy_id: classified_disaster_recovery_copy
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  business: recovery_business_owner
  data: classified_data_owner
  security: data_protection_security
  platform: dr_platform_owner
default_decision: deny
scope:
  environments:
    - production
  allowed_services:
    - approved_booking_service
    - approved_order_service
  asset_selection: from_approved_recovery_manifest
  unknown_classification: hold_for_review
required_preconditions:
  - recovery_purpose_is_documented
  - current_inventory_and_classification
  - purpose_to_asset_and_field_mapping
  - verified_source_and_destination_accounts
  - region_and_recipient_conditions_approved
  - defined_rpo_rto_and_consistency_boundary
  - encryption_key_access_and_recovery_tested
  - retention_and_immutability_compatible
  - deletion_ledger_reconciliation_available
selection:
  include:
    - business_state_required_for_recovery
    - retained_attachments_with_valid_purpose
    - transaction_logs_and_outbox_state_if_needed
    - schema_and_configuration_versions_without_raw_secrets
    - minimal_deletion_and_access_reconciliation_metadata
  exclude_by_default:
    - temporary_plaintext_exports
    - raw_debug_request_response_payloads
    - production_data_cloned_into_tests
    - expired_analytics_derivatives
    - local_session_tokens_and_rebuildable_cache
  exceptions_require_owner_approval: true
protection:
  require_authenticated_copy_transport: true
  require_encryption_at_rest: true
  use_scoped_key_hierarchy: true
  segregate_backup_write_restore_delete_and_decrypt_roles: true
  deny_unapproved_cross_tenant_restore: true
  independent_failure_domain_required: true
  immutability_or_isolation: per_ransomware_threat_model
  prohibit_raw_keys_and_plaintext_in_audit: true
retention:
  schedule_ref: approved_recovery_retention_schedule
  protect_immutable_window: true
  hold_check_required: true
  prevent_unbounded_retention: true
  expire_unneeded_drill_clones: true
restore:
  require_authorized_incident_or_drill_ref: true
  provision_in_isolated_target_first: true
  require_integrity_and_key_validation: true
  enforce_current_deletion_ledger_before_serving: true
  enforce_current_identity_policy_and_recipient_registry: true
  block_outbound_side_effects_until_reconciled: true
  verify_application_business_invariants: true
  require_target_scoped_cleanup: true
monitoring:
  record_copy_and_restore_metadata_only: true
  alert_on_unusual_download_or_delete_attempts: true
  alert_on_backup_failure_or_restore_gap: true
  audit_retention_ref: approved_dr_audit_schedule
  require_restore_drill_evidence: true
review_triggers:
  - new_sensitive_field_or_tenant
  - new_region_account_or_provider
  - key_or_iam_policy_changed
  - rpo_rto_or_dependency_changed
  - deletion_retention_or_hold_policy_changed
  - ransomware_or_data_leak_incident
  - repeated_restore_failure
  - new_backup_generation_format
~~~

### Policies must be enforced in reality

`selection.include/exclude` maps to backup jobs/manifests; `key/roles` to IAM/KMS; `retention/immutability` to lifecycles/vaults; `restore gates` to orchestration. Having `default_decision: deny` in YAML accomplishes nothing if operators can restore raw snapshots to arbitrary accounts.

When adding sensitive fields or upgrading Internal to Confidential, review **both new and existing DR copies**, retention, and restore rights against current policies. Approvals for older contract versions do not auto-extend to new assets.

## 27. Recovery manifests: scope and integrity

A **recovery manifest** lists the consistent components of a recovery set, not just one DB dump filename.

~~~json
{
  "manifest_ref": "dr-manifest-demo-051",
  "manifest_version": 3,
  "recovery_service_ref": "booking-critical-flow",
  "source_environment_ref": "approved-prod-account-A",
  "destination_ref": "isolated-dr-account-B",
  "recovery_point_ref": "consistent-point-demo-051",
  "components": [
    {
      "component_ref": "booking-db-base-backup",
      "type": "DATABASE_BACKUP",
      "consistency_ref": "transaction-consistent",
      "asset_version_ref": "db-position-demo-310"
    },
    {
      "component_ref": "booking-pitr-log-chain",
      "type": "DATABASE_LOG_CHAIN",
      "range_ref": "wal-range-demo-310-420"
    },
    {
      "component_ref": "booking-attachments",
      "type": "OBJECT_VERSION_MANIFEST",
      "version_ref": "object-bundle-demo-018"
    },
    {
      "component_ref": "booking-outbox-state",
      "type": "BUSINESS_DELIVERY_CHECKPOINT",
      "version_ref": "outbox-checkpoint-demo-012"
    }
  ],
  "schema_version_ref": "booking-schema-v18",
  "application_build_ref": "approved-build-demo-202",
  "encryption_key_ref": "dr-keyring-ref-03",
  "current_deletion_ledger_required": true,
  "require_identity_and_recipient_reconciliation": true,
  "integrity_record_ref": "dr-integrity-demo-051",
  "retention_ref": "approved-recovery-schedule",
  "manifest_signature_ref": "protected-manifest-signature-demo",
  "recovery_state": "COPY_VERIFIED_RESTORE_NOT_YET_TESTED"
}
~~~

**All IDs are synthetic.** Manifests store refs without keys/ciphertext dumps/personal values. Combining a DB backup at time T with object versions at T+15 minutes rarely yields consistent state; establish explicit **recovery positions/watermarks and consistency protocols**.

Checksums catch accidental corruption, yet stopping manifest tampering requires **authenticated provenance/signatures or equivalent controls**. A hash does not prove trusted origin if attackers can overwrite both the backup and the checksum.

## 28. SQL: copy registry, lifecycles, and restore state

This PostgreSQL-like schema illustrates **metadata inventory** without storing raw customer data.

~~~sql
CREATE TABLE dr_copy_registry (
    copy_ref VARCHAR(100) PRIMARY KEY,
    source_asset_ref VARCHAR(120) NOT NULL,
    recovery_service_ref VARCHAR(120) NOT NULL,
    source_scope_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(100) NOT NULL,
    destination_ref VARCHAR(160) NOT NULL,
    failure_domain_ref VARCHAR(100) NOT NULL,
    recovery_point_ref VARCHAR(120) NOT NULL,
    consistency_ref VARCHAR(80) NOT NULL,
    encryption_key_ref VARCHAR(120) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    immutable_until TIMESTAMPTZ,
    eligible_expiry_at TIMESTAMPTZ NOT NULL,
    lifecycle_state VARCHAR(30) NOT NULL,
    manifest_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    last_verified_at TIMESTAMPTZ,
    CHECK (lifecycle_state IN (
      'CREATING', 'PROTECTED', 'RESTORE_ELIGIBLE',
      'RETENTION_EXPIRED', 'PURGE_PENDING', 'PURGED',
      'DEFERRED_BY_HOLD', 'UNKNOWN'
    ))
);

CREATE TABLE dr_restore_operations (
    operation_ref VARCHAR(100) PRIMARY KEY,
    copy_ref VARCHAR(100) NOT NULL
      REFERENCES dr_copy_registry (copy_ref),
    incident_or_drill_ref VARCHAR(120) NOT NULL,
    actor_ref VARCHAR(120) NOT NULL,
    target_environment_ref VARCHAR(160) NOT NULL,
    requested_recovery_point_ref VARCHAR(120) NOT NULL,
    deletion_ledger_watermark_ref VARCHAR(120),
    policy_version_ref VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (state IN (
      'AUTHORIZED', 'RESTORING', 'ISOLATED',
      'RECONCILING', 'VALIDATING',
      'READY_FOR_CUTOVER', 'CUTOVER_COMPLETE',
      'FAILED', 'CLEANUP_PENDING', 'CLOSED'
    ))
);
~~~

### 28.1. Selecting expired-retention candidates

~~~sql
-- Selects candidates for review ONLY; NOT a storage delete command.
SELECT copy_ref, destination_ref, manifest_ref
FROM dr_copy_registry
WHERE eligible_expiry_at <= :trusted_now
  AND lifecycle_state IN ('PROTECTED', 'RESTORE_ELIGIBLE')
  AND (immutable_until IS NULL OR immutable_until <= :trusted_now);
~~~

Before deleting, workers must check **current legal holds, owner approvals, retention policies, and object/version scopes**. Metadata queries miss external constraints—never auto-delete backups solely from DB expiry columns.

### 28.2. Transitioning restore to reconciliation

~~~sql
UPDATE dr_restore_operations
SET state = 'RECONCILING',
    deletion_ledger_watermark_ref = :verified_current_watermark,
    updated_at = :trusted_now
WHERE operation_ref = :operation_ref
  AND state = 'ISOLATED';
~~~

**`Affected rows = 1`** only proves metadata transitioned, not that the ledger was applied. Advancing to `READY_FOR_CUTOVER` requires **readback/security/business tests**, current IAM, and deletion/retention reconciliation.

### 28.3. Multi-tenant isolation

Restore operation lookups must enforce **authorized service/tenant scope**, not just `copy_ref`. Hard-to-guess copy IDs never replace authorization, and admin privileges still require classification-appropriate scope/approval.

## 29. Java/Spring Boot: policy gate prior to restore

The example below is an **illustrative design**, not a production DR system. Interfaces require backing by real identity, registry, storage, KMS, and orchestration components.

### 29.1. DTOs

~~~java
package com.example.dr;

public record DrRestoreRequest(
    String copyRef,
    String incidentOrDrillRef,
    String approvedTargetEnvironmentRef,
    String requestedRecoveryPointRef
) {}

public record DrRestoreReceipt(
    String operationRef,
    String state,
    String correlationRef
) {}
~~~

Never let clients submit `actor_ref`, `is_admin`, `skip_deletion_reconciliation`, `decrypt_key_material`, or `restore_to_any_url` as trusted authority.

### 29.2. Workflow service

~~~java
package com.example.dr;

import org.springframework.stereotype.Service;

@Service
public class ScopedDrRestoreService {

    private final DrPolicy policy;
    private final DrCopyRegistry copies;
    private final DrRestoreOperationLedger operations;
    private final IsolatedRestoreOrchestrator orchestrator;
    private final DeletionAndAccessReconciler reconciler;
    private final SafeDrAudit audit;

    public ScopedDrRestoreService(
        DrPolicy policy,
        DrCopyRegistry copies,
        DrRestoreOperationLedger operations,
        IsolatedRestoreOrchestrator orchestrator,
        DeletionAndAccessReconciler reconciler,
        SafeDrAudit audit
    ) {
        this.policy = policy;
        this.copies = copies;
        this.operations = operations;
        this.orchestrator = orchestrator;
        this.reconciler = reconciler;
        this.audit = audit;
    }

    public DrRestoreReceipt requestRestore(
        TrustedActor actor,
        DrRestoreRequest request
    ) {
        VerifiedDrScope scope =
            policy.requireAuthorizedRestore(actor, request);
        DrCopy copy = copies.requireVerifiedCopy(scope);

        DrRestoreReceipt receipt =
            operations.recordIntentIfAbsent(scope, copy);

        // Always begin in approved isolated target environment.
        orchestrator.requestIsolatedRestore(
            scope, copy, receipt.operationRef()
        );

        audit.recordSafeEvent(
            scope, receipt.operationRef(), "RESTORE_REQUESTED"
        );
        return receipt;
    }

    public void validateForCutover(
        TrustedActor actor,
        String operationRef
    ) {
        VerifiedDrScope scope =
            policy.requireCurrentCutoverAuthority(actor, operationRef);

        ReconciliationReceipt result =
            reconciler.requireCurrentStateApplied(scope, operationRef);

        policy.requireValidatedSecurityAndBusinessState(scope, result);
        operations.markReadyForCutover(
            operationRef, result.verifiedWatermarkRef()
        );
        audit.recordSafeEvent(
            scope, operationRef, "CUTOVER_GATES_VERIFIED"
        );
    }
}
~~~

**Does not compile standalone:** `TrustedActor`, `DrPolicy`, `DrCopyRegistry`, `DrRestoreOperationLedger`, `IsolatedRestoreOrchestrator`, `DeletionAndAccessReconciler`, `SafeDrAudit`, `VerifiedDrScope`, `DrCopy`, and `ReconciliationReceipt` are abstractions. Real implementations require **durable jobs, idempotency, transaction/outbox patterns, fencing, approvals, key recovery, reliable audits, and cleanup**.

### 29.3. Accepted differs from completed

An API may return **202 Accepted** after creating an operation. `RESTORING` means the job is running; `READY_FOR_CUTOVER` requires passing integrity, business tests, current deletion/permission reconciliation, and approval. Never report DR successful immediately after submitting a snapshot restore request.

## 30. Safety when orchestrating async DR jobs

Recovery spans multiple platforms and needs an `operation_ref` bound to **copy/manifest/target/incident/policy**. If requests retry on timeouts, reconcile against the ledger before spinning up a duplicate restore workspace.

| Situation | Mistake | Handling |
| --- | --- | --- |
| **Restore accepted yet API timed out** | Retry spawns multiple raw clones | Target receipts, idempotent operations, resource registry |
| **Primary recovers while DR is promoted** | Both sites accept writes | Fencing, leader epoch/lease, controlled failback |
| **KMS key unavailable** | Disables encryption or falls back to plaintext secret | Hold, approved key recovery, never fail-open |
| **Deletion ledger unavailable** | Public API runs immediately because DB is healthy | Restricted mode until ledger is trustworthy |
| **Retry queue holds DB dump** | Spawns uninventoried copies | Opaque refs, secure orchestration |
| **Drill cleanup fails** | Production data lingers long in test | Per-resource cleanup ledger/escalation |
| **Permissions change mid-restore** | Stale grant used to decrypt/cut over | Revalidate current IAM/policy before sensitive steps |

When using brokers/outboxes, commands carry `operation_ref`, `target_ref`, `state`, `correlation`, never raw snapshots or keys. At-least-once delivery needs idempotent consumers, conditional state transitions, and durable outcomes; never claim exactly-once across DB/KMS/storage/network without true guarantees.

## 31. Audit and evidence: protecting DR copy secrecy

DR audits must prove **which copies were created, who holds rights, how restores tested, outcomes, and cleanup** without creating a second personal datastore in logs.

### Illustrative DR event

~~~json
{
  "event_ref": "dr-audit-demo-072",
  "operation_ref": "dr-operation-demo-031",
  "event_type": "DR_RECONCILIATION_VERIFIED",
  "actor_ref": "authorized-dr-operator-demo-03",
  "workload_ref": "isolated-dr-orchestrator",
  "incident_or_drill_ref": "approved-dr-drill-demo-12",
  "source_copy_ref": "dr-copy-demo-041",
  "manifest_ref": "dr-manifest-demo-051",
  "recovery_point_ref": "consistent-point-demo-051",
  "target_environment_ref": "isolated-dr-account-B",
  "policy_ref": "classified_disaster_recovery_copy:v4",
  "key_access_ref": "approved-key-grant-demo-032",
  "deletion_ledger_watermark_ref": "current-ledger-watermark-demo",
  "authorization_reconciled": true,
  "recipient_grants_reconciled": true,
  "business_validation_ref": "dr-validation-demo-078",
  "outcome": "ISOLATED_RESTORE_VALIDATED_NOT_YET_CUTOVER",
  "occurred_at": "2026-12-01T08:12:00Z",
  "correlation_ref": "dr-trace-demo-031"
}
~~~

This is **synthetic metadata**, yet actors, source copies, environments, and timestamps still reveal infrastructure topology or link to individuals. Apply **access controls, integrity, retention, redaction, and monitoring** to audits.

### Distinguishing evidence by state

| Event/evidence | What it proves | What it does NOT prove |
| --- | --- | --- |
| **BACKUP_JOB_SUCCEEDED** | Write job completed per API/driver | Copy can restore into a running application |
| **COPY_INTEGRITY_VERIFIED** | Bytes/manifest match per verification method | Business data is clean or free of excess secrets/PII |
| **COPY_IMMUTABLE_UNTIL** | Copy has lock per observed configuration | Zero control-plane bypass rights or zero key-loss risk |
| **RESTORE_STARTED** | Job initiated | Restore completed |
| **RESTORE_STORAGE_COMPLETED** | DB/objects restored | IAM/deletion/retention or business workflows are safe |
| **DELETION_RECONCILED** | In-scope ledger/policies applied and verified | All external offline copies vanished |
| **DRILL_VALIDATED** | Test run passed listed checks | Untested workloads/scenarios are guaranteed recoverable |
| **CUTOVER_COMPLETED** | Traffic/write authority shifted per runbook | Failback is trivial or every event reconciled |
| **CLONE_CLEANUP_CONFIRMED** | Target clones handled per evidence | Foundational recovery set deleted or remote copies gone |

### Never log raw data during restores

**DB dumps, access tokens, user messages, phones, addresses, raw DEKs/KEKs, signed object URLs, and diagnostic snapshots** belong outside general audits. Logs/telemetry/traces need **safe schemas** recording only refs, outcomes, durations, and reason codes. If a case requires a forensic image with raw data, govern it as a **separate asset** with approvals/retention/holds—never auto-syncing into broad tickets.

### Audits may need tamper protection

DR incidents or ransomware can involve privileged insiders. Evaluate **separating the logging plane, integrity protection, access reviews, and immutable evidence** per threat model. However, immutable audit retention still needs bounded durations—never an excuse to retain metadata indefinitely.

## 32. Metrics and DR quality targets

**Backup counts** are an insufficient KPI. Having 1,000 snapshots guarantees zero recovery if keys are lost or all snapshots carry corruption.

| Metric | What to measure | Pitfall |
| --- | --- | --- |
| **Recovery copy coverage** | Required services/assets holding valid recovery sets | Failing to check dependencies or uninventoried copies |
| **Actual RPO achieved** | Gap from outage to latest valid recovered point | Using backup file timestamp instead of committed data watermark |
| **Actual RTO achieved** | Time from defined incident start to safe/validated service | Stopping the clock at VM boot before APIs are usable |
| **Restore success rate** | Share of drills passing acceptance criteria | Testing only file download instead of application logic |
| **Clean recovery point confidence** | Extent recovery sets are checked against corruption/compromise | Assuming newest copy is clean |
| **DR key availability** | Scoped keys/material usable in DR failure domain | Testing only while primary KMS remains healthy |
| **Copy encryption/immutability coverage** | Share of required copies protected per policy | Checking lock settings without testing destructive roles |
| **Cross-region and account review coverage** | Copies approved for data-location/recipients | Treating encryption as satisfying all transfer conditions |
| **Deletion reconciliation coverage** | Restores verifying current ledgers, tombstones, permissions | One passing drill does not prove legacy backups safe |
| **DR copy retention compliance** | Backups/clones having expiry and cleanup owners | Overlooking object versions, cold tiers, and drill clones |
| **Privileged restore audit completeness** | Key decrypts, clone creations, exports, restores, cutovers audited | Logs capturing raw payloads and leaking PII |
| **Unverified/partial gaps** | Workloads, targets, recipients, and drills unverified | Turning UNKNOWN into PASS |

### Formulas and cohort definitions

~~~text
copy_coverage =
  recovery_required_assets_with_valid_recovery_sets
  / discovered_recovery_required_assets

restore_drill_success_rate =
  drill_runs_meeting_all_declared_acceptance_checks
  / completed_drill_runs_in_same_cohort

deletion_restore_compliance =
  isolated_restores_with_verified_current_deletion_guards
  / isolated_restores_required_to_apply_guards

dr_cleanup_coverage =
  temporary_restore_resources_with_verified_cleanup_or_valid_hold
  / discovered_temporary_restore_resources
~~~

When denominators equal zero, report **NO_DATA/NOT_APPLICABLE** instead of 100%. Specify **cohorts, timeframes, measurement points, workloads/tiers, and uninstrumented paths**.

### Illustrative RTO and RPO with clear measurement anchors

Suppose a workload targets **15-minute RPO, 2-hour RTO** (example only). If primary region fails at **10:00**, the latest suitable recovery point reflects commits up to **09:50**, and the service resumes safe operation at **11:20**, then **observed data-loss window is ~10 minutes** and **observed restore time is ~80 minutes** under those assumptions. That satisfies targets in the measured drill, yet **does not prove** meeting targets if KMS also goes down or the latest backup holds corruption.

### KPIs do not replace data-protection assessments

A DR achieving availability while restoring legitimately deleted data is a **lifecycle quality failure**. Mark **DR validation PASS** only when **business functionality, security boundaries, and deletion/retention** within test scope all pass evaluation.

## 33. Failure modes and safe fallbacks

| Incident | Appropriate response |
| --- | --- |
| **Backup writer lacks permissions** | Job fails explicitly, alerts; never fall back to broad root admin tokens |
| **Primary compromised** | Pick clean copy via incident review; never auto-promote newest snapshot |
| **Copy transfer corruption** | Integrity check fails; pick another recovery point or regenerate |
| **Backup manifest missing attachments** | Mark recovery incomplete; never declare app restorable |
| **PITR log chain has gap** | Do not claim RPO met; record earliest safe point and limitation |
| **DR region unavailable** | Fail over to alternate designed failure domain; never ad-hoc move data against policy |
| **DR KMS key unavailable** | Hold and use approved key recovery; never drop encryption/verification |
| **Restore permissions overly broad** | Block JIT grant, review scope; never push snapshot into shared dev account |
| **Immutable retention misconfigured** | Escalate; never claim ransomware-resistant before verifying |
| **Deletion ledger out of date** | Never serve stale data publicly; hold restricted/quarantined until reconciled |
| **Old consent/grant/recipient restored** | Revoke/re-evaluate current state prior to egress |
| **Search rebuild re-exposes raw content** | Halt rebuild, reapply deletion tombstones, test lineage |
| **Replicated secret exposed** | Rotate/revoke credentials and investigate; never restore old tokens |
| **Failover split-brain** | Fence/block writes, reconcile conflicts per playbook |
| **External payment/notification duplicates** | Enforce idempotency and reconcile with providers; never replay blindly |
| **Drill spawns out-of-scope raw clones** | Contain, restrict ACLs, clean up, and run incident review if warranted |
| **Vault retention expired yet purge fails** | Alert/retry lifecycle; never claim deleted while copy persists |
| **Backup restored without app validation** | Hold ISOLATED/VALIDATING; never equate storage restore with complete DR |

### Distinguish fail-safe from abandoning DR duties

If full restoration blocks on a missing ledger or KMS, **non-PII functions** may operate in a **preapproved degraded mode**, without exposing whole datasets on public APIs lacking authorization checks. **Graceful degradation** must be pre-designed and tested, never improvised by disabling authentication or DLP.

### Recovery copies can also be targets of malicious deletion

Never expose `delete_copy(copy_ref)` via user APIs or organization-wide scripts. Destructive operations require **resource type, owner, approved lifecycle, hold check, exact copy/version, and dual control** aligned with risk. Treat bursts of retention-shortening or immutable-copy deletion requests as a **security signal needing triage**.

## 34. Disaster recovery copy test matrix

A DR copy satisfies requirements when it recovers **valid data and permitted functions**; therefore test **availability, consistency, integrity, privacy/security, and retention**. The cases below use **synthetic fixtures**, avoiding deleting production data or sending real PII into unapproved environments.

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| **Copy selection** | Temporary raw CSV absent from approved manifest | Not auto-copied to DR; inventory records exclusion |
| **Required dependency** | DB backup exists while attachment manifest missing | Recovery set marked INCOMPLETE, never falsely green |
| **Unlabeled asset** | New debug volume lacks classification | Held/reviewed; never publicly copied or silently dropped |
| **Confidential asset** | DR copy holds contact records per approved purpose | Classification retained; IAM/keys/regions/retention scoped |
| **Aggregation risk** | Snapshot bundles multiple tenants | Blast radius and restore access reviewed; tenant isolation |
| **Wrong region** | Destination absent from approvals | Disallow creating copy in out-of-policy region |
| **Wrong account** | Backup writer target pointed at personal/dev account | Denied; destination identity checked |
| **Cross-tenant restore** | Operator with tenant A rights requests dataset B restore | Denied prior to decrypt/copy |
| **Backup writer IAM** | Writer attempts deleting or reading plaintext snapshot | Denied per separated permissions |
| **DR operator IAM** | Unapproved restore role demands raw data export | Denied; restoration differs from business read |
| **Self-approval** | Actor approves high-impact restore for themselves | SoD policy blocks where independence required |
| **Expired JIT access** | DR grant expires prior to decrypt | Revalidated, denied, or re-requested per policy |
| **KMS primary outage** | Primary region KMS unreachable | DR key recovery path succeeds per approval or fails safely |
| **Wrong KMS key context** | Ciphertext/DEK context mismatches manifest | Authenticated decrypt fails; integrity validation preserved |
| **Key destruction** | Shared KEK protects multiple valid backups | Blocks reckless destruction wiping valid data |
| **Transport integrity** | Copy transfer partially tampered | Integrity/provenance check catches; never promoted |
| **Malformed manifest** | Unauthorized component injected into manifest | Rejected/held; never restores arbitrary assets |
| **Snapshot consistency** | Crash-consistent image requires DB recovery | Recovered DB state/invariants valid or marked failed |
| **PITR log gap** | Missing WAL/binlog segment in recovery window | Does not claim RPO met; selects evidenced point |
| **Cross-system consistency** | DB state and event offsets diverge | Outbox/inbox, idempotency, reconciliation handle duplicates/gaps |
| **Async replica lag** | DR replica trails source | Measures actual RPO from committed data watermark |
| **Logical corruption replication** | Primary edited wrongly prior to replication | Independent clean recovery point available or limitation reported |
| **Ransomware copy deletion** | Compromised production identity tries wiping DR copy | Isolated/immutable control blocks within tested scope |
| **Control-plane privilege** | Org/root-like admin tries altering retention | Alert/dual control/hard protection per threat model |
| **Old backup contains deleted data** | Snapshot restored from before privacy deletion | Current ledger/tombstones apply prior to public serving |
| **Deletion ledger rollback** | Ledger restored with old snapshot lacks recent entries | Reconciles against independent current ledger; never fails open |
| **Old authorization** | User role or partner grant active then, revoked now | Restore enforces current permissions, never reopening old rights |
| **Expired DLP exception** | Backup contains old exception | Unused post-restore; current policy verified |
| **Replayed notification** | Broker replays event in DR | Avoids duplicate customer email/SMS/payment side effects |
| **Cached token in image** | DR image holds exposed or expired token | Unused; rotated/revoked and exposure bounded |
| **Search reindex** | Deleted data shows up in index post-restore | Reindex enforces deletion guard, preventing re-serving |
| **Restore to test env** | Operator asks for full prod clone on shared staging | Denied or routed to isolated approved workflow; synthetic default |
| **Egress during drill** | Notification worker in restore lab hits live provider | Egress blocked/mocked; zero messages reach customers |
| **DR drill cleanup** | Temp DB/object/volume lingers post-drill | Per-target cleanup, owner escalation if pending |
| **Immutable expiry** | Retention ends while object remains | Lifecycle alert, purge per policy/holds, separate evidence |
| **Valid legal hold** | DR copy holds record under scoped hold | Obligated data preserved; access restricted |
| **Hold release** | Hold ends after retention elapsed | Recomputes expiry and cleans per policy |
| **Failover split-brain** | Old primary still accepts writes post-DR promotion | Fencing/leader epoch blocks or reconciliation handles |
| **Failback merge** | DR site holds new writes and deletion tombstones | Not overwritten by stale primary snapshot; reconciled |
| **Audit leakage** | Fake fixture marker leaks into debug logs | Test fails; strip raw payloads from logs/telemetry |
| **Partial evidence** | Storage restore passes while business checks fail | Not `READY_FOR_CUTOVER`; reported partial/failed |
| **Missing cleanup evidence** | Delete API for DR drill clone returns 202 | Never claim physical purge until verified |
| **Emergency access** | Operator break-glass lacks incident ref/expiry | Denied or routed to approved emergency workflow |
| **Production data in CI** | Test job demands raw customer dataset | Denied; uses synthetic data/keys or protected drill scope |
| **Recipient copy beyond scope** | DR vendor granted unneeded download | Revoked/denied; incident/contract follow-up if received |

### Layer-by-layer test success

- **Copy-level:** data matches scope; bytes/integrity/provenance evidenced.
- **Restore-level:** DBs/objects/schemas/keys recovered and usable.
- **Application-level:** business invariants, auth, connectivity, and dependencies valid.
- **Privacy-level:** retention, deletion ledgers, grants, DLP, tenant/recipient rules applied pre-egress.
- **Lifecycle-level:** temp clones/grants/logs cleaned; immutable copies have schedules and owners.

**Never treat an HTTP 200, snapshot status `AVAILABLE`, or DB ping as proof every layer passes.** For DENY cases, also verify **zero clones, key accesses, raw exports, or unauthorized network egress occurred**.

## 35. Gherkin: acceptance criteria for safe DR copies

~~~gherkin
Feature: Classified and privacy-safe disaster recovery copies

  Scenario: Recovery copies contain only approved assets
    Given a booking service has an approved recovery manifest
    And a temporary plaintext CSV export is not required for recovery
    When the backup writer creates a protected recovery set
    Then only authorized assets are included in the copy manifest
    And the temporary export is not copied by default

  Scenario: A backup job succeeded but application recovery is incomplete
    Given the database snapshot exists and passed a storage checksum
    But a required attachment version manifest is missing
    When a DR validation job checks the recovery set
    Then the set is marked incomplete for the declared workload
    And the job does not report a successful full application restore

  Scenario: Backup writer cannot delete independent recovery copies
    Given a backup writer identity can create copies in an isolated vault
    When the same identity attempts to remove a protected copy
    Then the deletion request is denied by the configured control
    And a safe security event is recorded

  Scenario: DR restore requires current authority
    Given an operator has no approved incident or drill scope
    When the operator requests a restore of confidential customer data
    Then the policy gate denies the operation
    And no raw clone or decryption grant is created

  Scenario: Disaster recovery is not dependent on primary KMS
    Given the approved DR design includes an independent key recovery path
    And the primary KMS is unavailable
    When an authorized isolated DR drill begins
    Then the scoped key recovery procedure is evaluated and tested
    And production-wide decrypt access is not granted by default

  Scenario: Old backup cannot resurrect legitimately deleted data
    Given an old DR snapshot contains message M before its approved deletion
    And current deletion history confirms the message is no longer eligible
    When the snapshot is restored to an isolated target
    Then the current deletion history is applied before public serving
    And message M remains nonservable in API, search and cache

  Scenario: Restored grants and recipients are revalidated
    Given partner A's data sharing permission expired after the snapshot
    When the system restores the old policy database
    Then current recipient and permission state is reconciled
    And partner A cannot resume an expired data transfer

  Scenario: An isolated restore drill does not send real notifications
    Given a restore drill uses approved production-like dependencies
    And the environment is configured to block external side effects
    When queued notifications are replayed for validation
    Then no real customer receives an email or SMS from the drill
    And the drill records test outcomes without raw contact data

  Scenario: Corruption in the latest copy requires selecting a clean point
    Given the newest recovery set fails integrity or incident checks
    When the recovery coordinator evaluates candidate copies
    Then the invalid set is not promoted to production
    And the actual achievable recovery point is reported transparently

  Scenario: Failover prevents concurrent active writers
    Given the old primary may still accept writes
    When the DR site is promoted to active service
    Then the documented fencing or leader protocol is applied
    And concurrent conflicting write authority is prevented or safely managed

  Scenario: Immutable retention does not bypass deletion obligations
    Given a legitimate deletion occurred after an immutable DR snapshot
    And the snapshot remains within an approved recovery retention window
    When deletion status is reviewed
    Then the protected copy is restricted to recovery use
    And the expiry and restore reconciliation plan are recorded
    And no global immediate-erasure claim is made without evidence

  Scenario: Recovery workspace is cleaned after a drill
    Given a DR drill created temporary restored volumes and grants
    When the authorized drill ends
    Then temporary resources are retired under an approved manifest
    And each cleanup outcome is verified or tracked as pending
    And protected foundational recovery copies remain intact

  Scenario: Failback preserves DR writes and deletion decisions
    Given new business writes and deletion tombstones occurred at the DR site
    When the team initiates failback to a recovered primary
    Then the reconciliation plan accounts for new writes and tombstones
    And older primary snapshots cannot silently overwrite valid changes

  Scenario: Auditing does not copy confidential content
    Given a synthetic recovery fixture contains a distinctive fake marker
    When a backup and restore drill runs
    Then general audit events contain approved metadata only
    And the marker does not appear in unapproved logs or review tickets
~~~

These scenarios are **sample acceptance criteria, not executed tests**. Real deployments must wire observability across copies, KMS, IAM, storage, apps, brokers, audits, and deletion ledgers using synthetic fixtures or approved protected drills.

## 36. End-to-end scenario: DR for a multi-tenant booking platform

### 36.1. Context

A booking platform comprises these services:

- **Appointment Service:** booking states, times, locations, tenants, and users.
- **Contact Vault:** encrypted emails/phones, used for notifications when eligible.
- **Payment Adapter:** references/outcomes, integrating with external providers.
- **Messaging/Support Service:** tickets/conversations with bodies and attachments.
- **Notification Worker:** sends email/SMS post-booking via outbox/inbox.
- **Analytics/Search:** derived indexes and reports.
- **Identity/Policy Service:** roles/tenants/assignments, purposes, consent/processing states.
- **KMS/HSM:** protects sensitive data and secrets.
- **Object Store + Broker:** attachments, outboxes/events, retries/DLQs.
- **Backup Vault/DR Region:** snapshots/PITR and recovery copies.

Data inventory includes:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_time, location_code, appointment_status,
contact_email, contact_phone, free_text_note,
payment_reference, support_message_ref, attachment_ref,
assigned_venue_ref, created_at, updated_at,
retention_ref, deletion_version
~~~

One team proposes hourly **cloning of the entire production database, logs, caches, session data, and temporary exports** into a DR account in another region, aiming for low RTO/RPO. All DR operators can download snapshots locally for "quick tests"; there are no key-recovery drills, separate deletion ledgers, or cleanup plans.

### 36.2. Critiquing the initial design

| Decision | Problem | Redesign |
| --- | --- | --- |
| **Copy all data/logs/caches** | Ships raw contacts/debug payloads/expired exports to DR | Purpose-to-asset mapping; exclude transients; rebuild derivatives |
| **Any operator downloads snapshots** | Expands business reads and leak surface | JIT isolated restore, owner approval, key separation |
| **DR shares prod admin credentials** | Attackers can wipe both source and copies | Threat-model-aligned failure/control-plane isolation |
| **No PITR/event consistency plan** | DB recovers while notifications/payments duplicate or vanish | Recovery positions, outbox/inbox, and idempotency |
| **Keys only in primary KMS** | Primary outage leaves backups undecryptable | Approved DR key recovery path; drill while primary is down |
| **No deletion history tracking** | Legitimately deleted data resurrects post-restore | Independent deletion ledger and pre-serving reconciliation |
| **No region/location governance** | Risks violating approved sharing/storage terms | Recipient/region/contract governance pre-copy |
| **Drills use real data on staging** | Personal data spills into weaker environments | Synthetic by default; isolated protected drills when required |
| **Reporting Backup OK = DR OK** | Untested keys, app logic, consistency, failover | Business-level restore drills and evidence |
| **No copy expiry** | Over-retention, storage, and key exposure | Retention owners, immutable windows, lifecycle evidence |

### 36.3. Target model

A **Recovery Service Plan** can be structured as:

| Service/asset | Capability needing recovery | Copy strategy |
| --- | --- | --- |
| **Appointment DB** | Valid bookings, statuses, transaction consistency | Protected snapshots + PITR/replica per target, restore drills |
| **Contact Vault** | Only fields retaining valid purpose and rights post-restore | Encrypted protected copy, dedicated key-recovery plan |
| **Outbox/inbox state** | Zero duplicate notifications | Restore checkpoints + external idempotency/reconciliation |
| **Attachment objects** | Access to files within valid retention | Versioned object manifests, encrypted copies, and owners |
| **Search index/BI cache** | Search/reports must not restore deleted contents | Prefer ledger-filtered rebuild; backup only if RTO demands and vetted |
| **Secrets/configs** | Services run under current credentials | IaC/schema/config versions + secret-manager recovery; no raw env dumps |
| **Temporary exports** | Mostly regenerable or purpose-ended | Excluded by default; exceptional retention requires owner |
| **Deletion ledger** | Anti-resurrection | Protected current-state/history source independent of rolled-back snapshots |

### 36.4. Incident timeline

1. **08:00:** primary data normal, snapshots/PITR running.
2. **08:20:** a user's message data is legitimately deleted; ledger logs deletion version and target outcomes.
3. **08:40:** a booking's venue assignment transfers from partner A to B; A's access is revoked.
4. **09:00:** major outage renders primary region unavailable.
5. **09:10:** DR team selects the **08:00** copy because newer points lack proven cleanliness/consistency.
6. **09:30:** copy restores into isolation; **the message deleted at 08:20 and A's old assignment still exist in the snapshot**.
7. **09:40:** reconcile current deletion ledger, identity/partner registries, and process post-snapshot updates via approved recovery protocol.
8. **10:15:** business validations pass; only then may cutover proceed per authority.

**Timestamps are illustrative**; never promise exact wall-clock timings across real systems. If **current ledger/assignment state is unavailable**, mark `UNKNOWN` and enter a safe/degraded mode rather than serving stale data to A.

### 36.5. Gated recovery sequence

~~~mermaid
sequenceDiagram
    actor O as DR operator
    participant PDP as Incident/policy approval
    participant INV as Protected copy inventory
    participant KM as Approved DR key recovery
    participant ENV as Isolated restore environment
    participant LED as Independent deletion/access ledger
    participant TEST as Business/security validators
    participant ROUTE as Traffic/write authority
    participant AUD as Safe audit
    O->>PDP: Request scoped restore for incident
    PDP->>PDP: Verify actor, purpose, tenant and destination
    PDP-->>O: Short-lived authorized operation
    O->>INV: Select verified recovery copy/manifest
    INV-->>O: Copy ref and provenance
    O->>KM: Request scoped key access
    KM-->>O: Approved recovery-key capability
    O->>ENV: Restore copy into isolated target
    ENV->>ENV: Verify integrity and consistent state
    ENV->>LED: Fetch current deletion and grant decisions
    LED-->>ENV: Trusted ledger watermark and current policy
    ENV->>ENV: Apply tombstones, revoke old grants, block replay
    ENV->>TEST: Run business and data-protection validation
    TEST-->>PDP: Results and known gaps
    PDP-->>ROUTE: Authorize fenced cutover only if gates pass
    ROUTE-->>O: Controlled service promotion outcome
    ENV->>AUD: Operation and validation metadata only
~~~

**Never pass raw DEKs through actor O**; the diagram shows authorized capability flow. In reality, key operations execute inside services/HSMs without exposing keys to human operators. Also, **restore outcomes** differ from **evidence that recipients deleted offline copies**.

### 36.6. Outcomes across variants

| Scenario | Decision |
| --- | --- |
| Snapshot holds needed contacts yet encryption key fails restore | Insufficient for recovery; invoke key recovery plan or report blocker |
| Current ledger proves message M deleted | Do not serve M; purge/guard restored DB/search/caches |
| Partner A lost assignment | Do not restore old sharing grant; send no events/reports to A |
| Outbox event in snapshot already sent pre-disaster | Reconcile/idempotency; prevent duplicate SMS/payments |
| Immutable copy holds deleted record until expiry | Restrict strictly to recovery-only, log expiry and anti-resurrection |
| Restore lab reaches live SMS provider network | Block egress or mock; never let drills message customers |
| Primary comes back accepting duplicate writes | Fencing/leader protocol; never overwrite-merge two DBs |
| DR drill finishes leaving real-data clones | Owned cleanup ledger, delete exact targets; never leave staging clones indefinitely |

### 36.7. Measuring success

Do not measure merely "database booted". Recovery validation passes when **in-scope services run with proper consistency, valid keys/permissions, deleted data stays suppressed, revoked recipients receive nothing, zero duplicate side effects fire, audits log no raw payloads, and cleanup has an owner**.

## 37. Hands-on exercise: designing DR copies for a multi-tenant service

### 37.1. Prompt

You oversee an e-commerce platform:

~~~text
order_ref, tenant_ref, customer_ref,
recipient_phone, delivery_address, order_status,
payment_reference, support_note, message_ref,
attachment_ref, partner_assignment_ref,
created_at, updated_at, deletion_version
~~~

The stack uses **PostgreSQL, object storage, Redis, Kafka, search indexes, KMS, partner APIs, a notification service, audits, and a backup vault**. A security assessment requires:

1. Continuing order-status and delivery functions across a regional outage.
2. Protecting backups against production account compromise.
3. Excluding unjustified copies of secrets, debug payloads, or expired exports.
4. Enforcing region/tenant boundaries and recipient limits.
5. Preventing resurrection of retention-deleted data.
6. Preventing duplicate notifications/payments upon broker replay.
7. Proving RPO/RTO **via a real drill**, not just config.
8. Cleaning up real-data restore environments afterward.

The engineering team proposes:

~~~text
1. Synchronously replicate the entire database to the DR region.
2. No independent backups needed since replicas exist.
3. Any admin can decrypt and download snapshots.
4. Back up logs, caches, temporary CSVs, and CI artifacts alongside the DB.
5. Keep copies forever to prepare for any eventuality.
6. Test restores via full production clones into shared staging.
7. Use only KMS keys in the primary region.
8. When primary fails, open the DR API first and fix permissions later.
9. Restore tokens/recipient grants from old snapshots as-is.
10. Declare DR successful if the database healthcheck passes.
11. Skip cleanup because the DR region is only for disasters.
12. On failback, overwrite DR with an old primary snapshot.
~~~

### 37.2. Tasks

1. Analyze **at least twelve risks** in the proposal across **availability, integrity, confidentiality, privacy lifecycle, and operations**.
2. Build a **BIA/tier mapping** across order status, payments, notifications, support, search, and analytics.
3. Propose justified **RPO/RTO**, consistency boundaries, and recovery ordering per workload group.
4. Draw a **dependency/data flow map** covering DB, KMS, secrets, brokers, object stores, audits, deletion ledgers, and recipients.
5. Build a **purpose-to-copy matrix**: Required/Conditional/Derivable/Not Needed, highlighting raw debug logs, caches, and temp exports.
6. Select a **topology**: hot/warm/cold + independent protected recovery points; explain the ransomware threat model.
7. Design a **copy registry** including owner, classification, source, destination, keys, recovery points, immutability, retention, and last drill.
8. Create a **YAML policy** for backup selection, destinations, IAM, key scopes, retention, current-deletion reconciliation, and cleanup.
9. Design a **recovery manifest** for PostgreSQL PITR, attachment versions, schemas/configs, and outbox/inbox states.
10. Describe **key restoration** if primary KMS suffers an outage; keep raw keys out of backup admin accounts.
11. Specify **separation of duties** among backup writer, restore operator, key custodian, and reviewer.
12. Handle an **immutable copy** containing a legitimately deleted message: states, restricted rights, expiry, restore guards, and evidence.
13. Propose an **independent deletion ledger** and application sequence prior to public serving.
14. Design **failover/failback** against split-brain and replayed sent notifications.
15. Write a **SQL metadata registry** and conditional state transitions for restore operations.
16. Write **Spring Boot** pseudocode enforcing pre-restore authorization and pre-cutover validation.
17. Plan an **isolated DR drill** using synthetic fixtures, plus one protected production-like drill if strictly needed.
18. Define a **post-drill cleanup manifest**, separating temporary clones from foundational backups.
19. Write **at least 15 test cases** covering wrong regions/tenants, KMS outages, missing log chains, ransomware, deletion resurrection, revoked grants, duplicate notifications, unsafe staging, and cleanup.
20. Design a dashboard measuring **actual RPO/RTO, restore validation, key readiness, current-deletion compliance, copy coverage/retention, and known gaps**.
21. Write an incident runbook when the **newest snapshot is found corrupted or compromised**, showing clean-point selection.
22. Explain why **encryption and replicas alone are insufficient** to prove both recoverability and data rights protection.

### 37.3. Minimum answer guidance

| Asset | Needed in DR? | Right approach |
| --- | --- | --- |
| **Order state and references** | R | Snapshot/PITR consistency, restore validation |
| **Active delivery customer contacts** | C | Scoped encryption, key recovery, current assignments |
| **Payment authorization secrets** | Never casually left raw in DB/exports | Secret manager/provider-specific recovery, no extra copies |
| **Valid attachments** | C/R per business | Version manifests, encryption, retention, restore drills |
| **Search caches** | Often D | Rebuild from deletion-reconciled state |
| **Outbox/inbox/consumer checkpoints** | C/R per consistency model | Idempotency, recovery point coordination |
| **Temp CSVs/debug body logs** | N by default | Exclude; governed exception if genuinely required |
| **Current deletion ledger** | R | Independent protected history, restore guard |
| **Retained audit metadata** | C | Separate retention, no raw payload copies |

### 37.4. Expected deliverables

Learners should submit a **recovery design sheet**, **copy inventory**, **BIA/RPO/RTO decision table**, **YAML policy**, **JSON manifest**, **Mermaid architecture**, **gated restore runbook**, **test matrix**, **cleanup plan**, and **audit/evidence schema**.

Strong solutions explain **if both primary and primary KMS fail, which DR copy can decrypt to restore business state**, while proving **retention-expired messages/PII and revoked partner permissions stay blocked from re-serving**.

## 38. Anti-patterns: abundant DR copies that are unsafe or unusable

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **"Having a replica is enough DR."** | Logical deletes/corruption/ransomware propagate | Independent clean recovery points and restore drills |
| Many backups yet **never restore-tested** | Unknown schema/key/dependency viability | Full application-level validation per RPO/RTO |
| **Copy everything** out of fear | Over-retention, raw logs, and secrets spill into DR | Purpose-to-copy mapping, exclude/rebuild, owner approval |
| Copying full prod into **shared staging** | Widens readers and leaks tenants/PII | Synthetic default; isolated protected drills when required |
| Missing **copy registry/owner** | Unknown expiry, contents, or locations | Inventory, classification, manifests/versions, retention evidence |
| **Backup writer** can delete/decrypt all | One credential compromise wipes or leaks all copies | Segregated roles, JIT, least privilege |
| DR shares primary control plane/keys | Prod attacker easily wipes DR | Threat-model-based account/key/retention isolation |
| Calling **WORM** absolute ransomware defense | Keys/control plane or lock configs still expose gaps | Test destructive permissions, key recovery, and drills |
| Keeping immutable backups **forever** | Out-of-purpose data lingers, inflating risk | Approved retention and expiry controls |
| Prematurely deleting **shared keys** for one record | Destroys recovery for valid other records | Key scope/lifecycle reviews; granular crypto-erasure if apt |
| No plan for **primary KMS loss** | Backups survive yet cannot decrypt | Tested, approved DR key-recovery process |
| Storing raw **DEKs/KEKs/secrets** with snapshots | DR copy holds both keys and ciphertext | KMS/secret managers, scoped access, separate protection |
| Treating **encryption at rest** as stopping insiders | Admins with decrypt IAM still pull plaintext | Object/field authorization, SoD, and audits |
| Treating **checksums** as proof against tampering | Attackers edit both bytes and checksums | Protected provenance/authenticated manifests |
| Assuming **newest backup** is always clean | Restores corruption/malware/compromised tokens | Incident timeline analysis, isolated clean-point selection |
| **PITR logs under-retained** | Cannot reach required recovery points | Log chain coverage and validity checks |
| DB snapshot missing **object versions** | App runs while attachments fail to open | Component manifests and cross-system validation |
| Using **DB healthcheck** as DR acceptance | Missing/wrong IAM/keys/events/recipients | Security, privacy, and business tests |
| **Measuring RTO at VM boot** vs. usable service | Green KPIs while users remain down | Consistently defined and measured RTO endpoints |
| **Measuring RPO via file timestamp** vs. commit watermark | Underreports real data loss | DB/event recovery positions, measured loss |
| Ignoring **transaction/outbox consistency** | Duplicate payments/notifications on replay | Idempotency and cross-system recovery protocols |
| Restoring old snapshot and **immediately opening public API** | Deleted data and revoked rights resurrect | Independent pre-cutover deletion/IAM/recipient reconciliation |
| Storing deletion ledger **only inside old snapshot** | Ledger rolls back too, losing new deletions | Independent current deletion history/watermarks |
| Treating **legal holds** as blanket read permissions | Exposes data held for specific cases | Separate holds from access policies |
| Deleting source and claiming **all backups erased** | Immutable/cold copies persist | Per-target statuses, retention expiry, restore guards |
| Restoring snapshot IAM grants, sessions, and partner rights | Stale rights allow unauthorized access | Revalidate current access and recipient policies |
| Assuming **another region** auto-satisfies processing rules | Violates recipient/location obligations | Dedicated data-location/contract governance |
| Letting any backup admin **download raw dumps** | Exfiltration from DR vault | Deny exports, monitor, JIT isolated restores |
| Allowing drills to fire **real SMS/emails/payments** | Real side effects and wrong data sent externally | No-egress/mocks, replay/idempotency tests |
| Failover lacking **fencing** | Split-brain, conflicting writes | Leader epochs/leases or cutover protocols |
| Failback via **overwriting with old primary** | Loses new DR writes/deletions | Reconcile data/ledgers/events before switching |
| Never cleaning restored clones | Production plaintext lingers in DR/test accounts | Resource manifests, expirations, deletion evidence |
| Cleaning DR by **wiping entire vaults/buckets** | Destroys foundational recovery copies still needed | Scoped cleanup by owner/version/retention |
| Audits dumping full **DB dumps/phones/secrets** | Spawns new sensitive datastores | Metadata-only audits, protected evidence |
| Omitting **UNKNOWN/PARTIAL** when targets fail | False reporting, hidden gaps | Per-target outcomes and escalation |
| Focusing only on RTO/RPO, dropping **privacy tests** | Availability achieved while data lifecycle breaks | Deletion/authorization/retention gates required for PASS |
| Not reviewing on **new fields** | Backup labels/scopes silently widen | Schema/data inventory triggers and contract tests |

## 39. Checklist for building and operating Disaster recovery copies

### A. Business recovery and data selection

1. **Which services need DR?** Are owners, BIA, and scope clear?
2. **Are RPO/RTO approved per workload?** Are real timings measured?
3. **Are consistency boundaries defined?** DBs, brokers, objects, external side effects?
4. **Is the dependency inventory complete?** Identity, KMS, secrets, DNS, IaC, configs, attachments?
5. **Are assets and fields classified?** Do unknown/unlabeled items have policies?
6. **Is there an R/C/D/N purpose-to-copy map?** Are only recovery-needed data copied?
7. **Can caches/search/analytics be rebuilt?** If backed up, is the RTO/RPO justification clear?
8. **Are temp exports, debug payloads, secrets/test data excluded by default?**
9. **Is multi-tenant aggregate impact assessed?** Are restore boundaries enforced?

### B. Placement, protection, and keys

10. **Are destination accounts/regions/failure domains approved?**
11. **Are processing/contract/data-location terms reviewed?**
12. **Are source and recipient identities verified along copy paths?**
13. **Are encryption in transit and at rest properly configured?**
14. **Do key scopes/DEKs/KEKs limit blast radius?**
15. **Does the DR key recovery path work when primary KMS is down?**
16. **Are manifests/logs/backup scripts free of raw secrets/keys?**
17. **Are backup writer, restore operator, delete admin, and key custodian duties separated?**
18. **Do high-risk restores/decrypts enforce SoD, JIT, step-up auth, and audits as needed?**
19. **Are immutable/isolated backups tested against ransomware threat models?**
20. **Can a compromised prod identity delete copies or alter retention?**

### C. Copy integrity, retention, and deletion

21. **Does the copy registry track `copy_ref`, owner, scope, keys, retention, and last drill?**
22. **Do recovery manifests record DB positions, PITR chains, object versions, and configs?**
23. **Are checksums/provenance verified via trusted sources?**
24. **Are multiple clean recovery points kept against primary corruption?**
25. **Does every DR copy have clear expiry/immutability windows/hold policies?**
26. **Are DR snapshots and clones prevented from indefinite retention "just in case"?**
27. **Does legitimately deleted data have a durable independent ledger/tombstone store?**
28. **Do restores apply current deletions/retention/holds before serving?**
29. **Do restores reconcile grants/recipients/roles against current state?**
30. **Do backup lifecycles handle object versions/cold tiers and key dependencies?**
31. **When using crypto-erasure, is there evidence of key scope and plaintext copies?**

### D. Restoration, testing, and incident response

32. **Do runbooks specify decision authority and recovery ordering?**
33. **Do restores start in isolated/no-egress environments per policy?**
34. **Are primary KMS outages, region losses, and ransomware/corruption scenarios tested?**
35. **Do drills validate business/security/privacy criteria beyond DB healthchecks?**
36. **Does event replay enforce idempotency across payments, emails, SMS, and partner APIs?**
37. **Does failover enforce fencing/leader epochs or anti-split-brain mechanisms?**
38. **Does failback reconcile DR writes and deletion tombstones?**
39. **Do public serving and partner egress open only after required gates pass?**
40. **When ledgers/policies/keys are unavailable, are safe fallbacks defined and tested?**
41. **Are tests run confirming zero raw data leaks into audits/logs/traces and CI?**
42. **Are clones/volumes/grants/temp files inventoried and cleaned up post-drill?**
43. **Does cleanup separate temporary restore assets from protected foundational copies?**
44. **Are achieved RPO/RTO backed by measurements/evidence with known gaps?**
45. **Are alerts active for backup failures, retention drift, unauthorized restores/downloads/deletions?**
46. **Are UNKNOWN/PARTIAL states reported accurately without claiming all copies deleted/restorable?**
47. **Are review triggers set for new regions, fields, partners, backup classes, or KMS policies?**
48. **Are incident runbooks ready if a DR copy leaks data or serves expired data?**

## 40. Summary

A **disaster recovery copy** is far more than a snapshot sitting in another region. It is a **data asset with a recovery purpose, classification, owner, location, keys, permissions, consistency requirements, retention, evidence, and a tested recovery path**. Copies increase availability yet also expand leak surfaces and risk holding data past need unless governed.

Sound design starts from **BIA, RPO/RTO, dependency maps, and purpose-to-copy mapping**, choosing **replicas, snapshots, PITR, hot/warm/cold, immutable, or isolated backups** aligned to failure/threat models. **Replicas can propagate logical errors**, backups lacking recoverable keys are unusable, and **backup job succeeded does not equal business recovery passed**.

Crucially for **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **disaster recovery must never resurrect deleted data or revoked permissions**. Every restore must reconcile **independent deletion ledgers, current retention/holds, IAM, partner assignments, and policies** before serving users or emitting external side effects. Data across **logs, temporary exports, test clones, search, backup generations, object versions, and recipient copies** need dedicated lifecycles; expired tokens/links are not physical erasure, and immutable backups require justified expiry and usage limits.

An accountable DR program **proves it can recover right functionality within target timeframes and consistent state, while protecting data against over-privileged access, over-retention, and out-of-purpose restoration**. Where evidence for a target, recovery point, or copy is incomplete, report **PARTIAL/UNKNOWN with an owner and remediation plan**, rather than asserting an unverified absolute.
