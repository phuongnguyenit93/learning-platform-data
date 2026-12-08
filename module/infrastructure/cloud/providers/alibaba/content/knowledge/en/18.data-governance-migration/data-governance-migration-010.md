# Long-Term Retention and Policy-Driven Data Deletion

## 1. Why “Deleted from the Application” Does Not Mean Data Is Gone

An e-commerce platform on **Alibaba Cloud** runs Spring Boot on ECS/ACK, orders in **ApsaraDB RDS**, invoice files in **Object Storage Service (OSS)**, logs in **Simple Log Service (SLS)**, analytics in **MaxCompute/Hologres**, event histories in **Tablestore**, pipelines in **DataWorks**, and backups in **Cloud Backup**. A customer requests deletion of data whose purpose has ended. The app API deletes the RDS row and returns `200 OK`; yet:

- Document/image objects remain in **OSS**, potentially inside **previous versions** even when the current key returns `404`.
- Long-term files have transitioned to **Archive/Cold Archive**, and some versions sit locked under **WORM retention**.
- Rows deleted from RDS still survive inside **backups/PITR**, read replicas, CDC exports, audit logs, or data warehouses.
- MaxCompute summary tables hold **denormalized** copies, Tablestore keeps events, Hologres serves dashboards, and Tair caches profiles.
- **OSS cross-region replication (CRR)**, off-site backups, and DR regions enforce separate deletion rules.
- Object or table deletions execute **asynchronously**; evidence must distinguish API acceptance, unreadable state, purged versions, and expired backups.

Conversely, an enterprise carrying **mandatory record-keeping duties** can break regulations if it blindly wipes records immediately upon a user request while a **legal hold, evidence preservation mandate, or statutory retention schedule** still applies.

Therefore **data lifecycle governance** must answer simultaneously: *how long is it kept, where does it live, who accesses it, when can it be deleted, who approves, which copies must vanish, and how do we prove it?*

This lesson belongs to the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, covering building and operating Alibaba Cloud systems from accounts/RAM/VPC/ECS/OSS/RDS to containers, serverless, event integration, security observability, and cost. It ties together **long-term archival, hot-to-cold tiering, recovery, and policy-driven erasure**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **retention, archival, expiration, deletion, purge, cryptographic erasure, legal hold, and backup expiry**.
2. Build a **data inventory** and **retention schedule** specifying data class, purpose, owner, Region, deletion triggers, and proof.
3. Design **OSS lifecycle rules** from Standard → IA/Archive/Cold Archive/Deep Cold Archive → expiration, accounting for minimum billable duration and restore cost/RTO.
4. Understand **OSS versioning**, delete markers, noncurrent versions, cross-region replication, and how they impact deletion verification.
5. Distinguish **BucketWorm**, **ObjectWorm**, RAM delete permissions, and legal hold procedures—never attempting to bypass retention locks.
6. Analyze data lifecycles across **RDS backups/PITR**, **Cloud Backup vaults**, **MaxCompute lifecycles**, **Tablestore TTL**, and derived datasets.
7. Architect an **end-to-end erasure workflow** featuring case IDs, approvals, hold gates, discovery, execution, verification, and evidence.
8. Schedule safe deletion/purges without destroying data still subject to retention obligations.
9. Design sandbox tests, runbooks, audits, and **FinOps** for long-term storage.

**Scope and boundaries:** day counts in examples such as 30/90/365/2,555 days are **illustrative for learning**, never universal legal mandates or legal advice for any jurisdiction/industry. Privacy, accounting retention, evidence preservation, and erasure rights vary by operating territory; **legal/privacy/compliance owners must approve every retention schedule**. Never delete real data, schedule real KMS key deletions, or alter production WORM locks solely for practice.

## 2. From Creation to Destruction: A Dataset’s Lifecycle

~~~mermaid
flowchart LR
    CREATE["Collect / Create"] --> USE["Active usage: hot"]
    USE --> COOL["Warm / Infrequent"]
    COOL --> ARCH["Long-term archive"]
    ARCH --> CHECK{"Retention expired AND no hold?"}
    CHECK -->|No| KEEP["Retain with access restrictions"]
    KEEP --> CHECK
    CHECK -->|Yes| ERASE["Approved deletion / purge"]
    ERASE --> VERIFY["Verify all versions / replicas / derivatives"]
    VERIFY --> EVID["Record evidence + close case"]
~~~

*Logical diagram, not a single OSS lifecycle rule.* Transactional DBs, backups, object storage, and data warehouses follow **distinct deletion mechanics, recovery semantics, and latencies**.

| Term | Meaning | Common Misconception |
| --- | --- | --- |
| **Data retention** | Obligation/policy keeping data for a defined period | Does not require keeping data on the costliest hot tier |
| **Archival** | Moving cold data to low-access storage to optimize cost | Neither deletion nor a substitute for backups |
| **Expiration** | Data meets policy conditions to expire | Bytes may not be physically purged instantaneously |
| **Logical delete / soft delete** | Hides or flags records/objects inactive | Recoverable; does not equal a purge |
| **Delete marker** | In OSS versioning, a marker making the current key return deleted | Noncurrent versions still remain |
| **Purge** | Removing permitted versions/copies per system mechanics | Requires proof and may run asynchronously |
| **Cryptographic erasure** | Destroying managed decryption keys to render ciphertext unreadable | Does not erase copies encrypted elsewhere |
| **Legal hold** | Legal/governance directive halting deletion | Not just a bucket tag overriding legal authority |
| **WORM** | Write Once, Read Many: blocks modification/deletion until lock expires | Intentionally conflicts with early deletion requests |
| **Data subject erasure** | Fulfilling personal data deletion requests under applicable law | Must weigh statutory exceptions and derived copies |
| **Backup expiry** | Backups aging out and purged by service policy | Does not happen immediately when a live DB row is deleted |
| **Evidence of deletion** | Reconciled logs/statuses/manifests for a case | A single API `200 OK` does not prove full erasure |

### 2.1. Three Types of “Deleted” to Report Explicitly

**Category A – Absent from live business paths:** APIs return “not found,” business queries exclude it, caches are invalidated.

**Category B – Directly managed versions/copies purged:** OSS versions, warehouse rows/partitions, DB tables, and direct copies processed across the target manifest.

**Category C – Backups/recovery snapshots expired:** backups, snapshots, replicas, and DR archives expired or awaiting scheduled service retention expiry. For immutable sources, report **pending until scheduled expiration** rather than claiming instant completion.

A sound erasure workflow records **per-layer state**, never collapsing everything into a single `isDeleted=true` flag.

## 3. Design Retention Policies Around Data, Not Storage Tiers

Before picking OSS Archive/Deep Cold, answer:

- **What** is the data (invoices, user profiles, raw clickstreams, backups, telemetry, audit logs)?
- Who is the **data owner**, legal stakeholder, and **system of record**?
- Is the collection purpose still active or finished?
- What minimum/maximum retention duties apply by **region and data class**, including exceptions?
- What **starts the clock**: creation date, order completion, contract end, or erasure request receipt?
- Can data be aggregated/anonymized, or must raw originals stay intact?
- What retrieval SLA is needed: real-time, minutes, 1–12 hours, or 12–48 hours?
- What are RPO/RTO, backup/DR, and evidentiary needs?
- How long must **deletion evidence** survive **after underlying data is erased**?

### 3.1. Illustrative Retention Schedule

| Data Class | System of Record & Copies | Clock Start Trigger | Hot/Warm/Archive (Hypothetical) | Deletion Trigger |
| --- | --- | --- | --- | --- |
| `order_records` | Primary/replica RDS, MaxCompute marts, OSS exports, backups | Order finalized / contract ended | Active RDS; OSS archive when cold | Retention expired **and** zero holds |
| `customer_profile` | RDS, Tair cache, search indexes, analytics | Account closure or valid request | Active until purpose ends | Erasure workflow subject to legal exceptions |
| `telemetry_raw` | Tablestore, raw OSS, DataWorks outputs | Event/ingestion timestamp | 30d hot, 90d warm, archive if needed | TTL / partition expiry per policy |
| `application_logs` | SLS, OSS exports, backups | Event/ingestion date | Short query window, controlled archive | Log retention unless security/legal hold |
| `financial_evidence` | OSS WORM archive and registry | Signing date or legal event | Archive/Cold per retrieval SLA | **Never delete** before lock expiry and approval |
| `database_backup` | RDS backup/PITR, Cloud Backup | Backup chain creation time | Per backup/RPO policy | Chain expiry once RPO remains satisfied |
| `deletion_evidence` | Audit system / SLS / OSS proof ledger | Case closed date | Infrequent access; minimal fields | Separate evidence retention policy, zero raw PII |

**Architectural example only—numbers are non-binding.** Version every rule with a `policy_id` so two services never apply conflicting lifetimes to the same data class.

### 3.2. Minimum Fields in a Retention Policy Record

~~~yaml
# Internal enterprise policy example; NOT an Alibaba API schema.
policy_id: retention.orders.v3
classification: confidential
data_owner: commerce-data-owner
legal_basis_ref: approved-retention-register
region_scope: approved-regions-only
retention_start_event: order_finalized
retention_duration_days: 365
archive_allowed: true
require_immutable_archive: false
delete_after_retention: true
block_when_legal_hold: true
required_approvals:
  - data_owner
  - privacy_or_legal
verification:
  require_all_storage_locations: true
  require_all_object_versions: true
  backup_treatment: expire_per_policy
evidence_retention_policy: deletion-evidence.v2
~~~

These belong in an **internal policy registry**; never paste this YAML into the OSS Console as a lifecycle configuration. `365` is purely pedagogical. Track every policy edit with **effective date, approver, rationale, impacted datasets, and rollback**.

## 4. Data Inventory: Discovering Every Copy Before Deleting

A deletion request for `customer_id` may span:

~~~mermaid
flowchart TB
    ID["Data subject / customer_id"] --> RDS["RDS primary + read replicas"]
    ID --> OSS["OSS documents + versions + CRR"]
    ID --> OTS["Tablestore events"]
    ID --> DWH["MaxCompute/Hologres/SLS derived data"]
    ID --> CACHE["Tair/Redis + search caches"]
    ID --> BAK["RDS PITR/Cloud Backup/OSS backups"]
    ID --> EXPORT["CSV/API exports/partner copies"]
    ID --> AUDIT["Security/audit evidence: separate retention"]
~~~

**One system-of-record is never the whole footprint.** Periodically refresh data maps via **DataWorks Data Map/metadata/lineage**, OSS tags/prefixes, RDS schemas, IAM/resource inventories, logs, and data contracts—remember automated lineage misses ad-hoc API exports, dynamic SQL, and shadow backups.

### 4.1. Sample Dataset Inventory Record

| Field | Example Entry |
| --- | --- |
| Dataset ID / owner | `orders.events.v2`, `commerce-data` |
| Classification | Confidential / personal / regulated |
| Primary source | RDS MySQL project/instance/table |
| Downstream | MaxCompute `dwd_orders`, Hologres dashboard, OSS exports |
| Auxiliary copies | Tair cache, read replicas, snapshots, DR OSS |
| Matching identifier | Internal opaque ID (mapping stored securely) |
| Retention policy version | `retention.orders.v3` |
| Legal hold state | None / Pending review / Active + case ID |
| Residency / transfer | Region, destinations, vendor contracts |
| Archive/backup owner | Platform / DBA / Backup team |
| Deletion mechanism | Row delete, object-version purge, partition cleanup, backup expiry |
| Verification method | Readback/probe + version list + job proof |

Never put `customer_email` or national IDs inside OSS object keys or **metric labels** for searchability; use opaque IDs with access-controlled lookups.

### 4.2. Inventory Must Capture Off-Pipeline Copies

Debug dumps, temporary ECS exports, analyst ZIP downloads, notebook outputs, DataWorks staging files, external BI extracts, and partner transfers rarely show up in automated lineage. Enforce **asset ownership, export approvals, and partner contracts**—never certify complete deletion from one RDS SQL `DELETE`.

## 5. Selecting the Retention Clock and Expiration Anchor

**Clock start triggers** differ across business domains and cloud features:

| Data / Mechanism | Typical Clock | What to Verify |
| --- | --- | --- |
| Orders / contracts | Completion/termination timestamp | When statutory retention begins |
| User profiles | Purpose end or verified erasure request | Legal turnaround limits and exceptions |
| OSS object lifecycle | Age since **last modified time** or specific date rules | Differs from business event dates |
| OSS noncurrent version | Age since becoming **noncurrent** | Differs from original upload timestamp |
| OSS BucketWorm | **Last modification time + retention period** per docs | Blocked before `retain until` |
| MaxCompute table lifecycle | Table/partition **`LastModifiedTime`** | Backfills/overwrites reset the clock |
| Tablestore Wide Column TTL | **Attribute version timestamp** | Does not auto-match business event timestamps |
| RDS/Cloud Backup retention | Backup age/cycle and chain dependencies | Actual purge waits on dependent backup chains |

### 5.1. Clock-Skew Risk Example

Suppose an order occurred in 2024 and the contract ended in 2026, yet records were **imported into OSS in 2027**. An OSS rule stating “expire 365 days after last modified” counts from the 2027 upload, not the 2026 contract end. When retention depends on **business event dates**, manage expiration via **metadata/catalogs, tags/prefixes, or controlled batch governance** and verify eligibility explicitly rather than relying blindly on object age.

### 5.2. Timezones and Boundary Dates

Store policy anchors and timestamps in **explicit UTC**, displaying local timezones cleanly in dashboards. OSS lifecycles run on service schedules rather than second-accurate crons; MaxCompute reclaims during periodic scans. Where statutory deadlines are measured strictly by calendar dates, build **buffers and monitoring** matching service docs/SLAs—never promise exact 00:00:00 physical deletion.

## 6. OSS Storage Classes: Longer Retention Is Not Always Cheaper on Every Tier

**Object Storage Service (OSS)** provides **Standard, Infrequent Access (IA), Archive, Cold Archive, and Deep Cold Archive**, differing in **storage rates, minimum billable object sizes, minimum storage durations, retrieval latency/fees, and Region/redundancy support**.

Per Alibaba Cloud **Storage classes** docs updated September 2026:

| Storage Class | Typical Access Pattern | Minimum Billable Storage Duration | Retrieval Behavior |
| --- | --- | --- | --- |
| **Standard** | Multiple times/month | None | Direct low-latency read |
| **Infrequent Access (IA)** | Less than once/month | **30 days** | Direct read; retrieval fees apply |
| **Archive** | Less than once/90 days | **60 days** | Direct access or restore depending on feature/mode |
| **Cold Archive** | Rare, < once/year | **180 days** | Must **restore before reading**; typically 1–12 hours |
| **Deep Cold Archive** | Almost never read | **180 days** | Must restore; retrieval options around **12/48 hours** |

**Distinguish minimum billable duration from legal retention.** Objects in Deep Cold Archive **are not legally forced to stay 180 days**; deleting or transitioning earlier simply triggers **early deletion charges** for the remaining minimum period. Conversely, storing 7-year archives on Standard works technically yet wastes budget.

### 6.1. RTO Can Outweigh Storage Price

If audited records must be produced within **4 hours**, Deep Cold Archive violates retrieval SLAs. Choose storage classes by total cost and SLA:

\[
\text{Total Cost of Ownership} =
\text{Storage} + \text{Request/Retrieval} + \text{Restore} +
\text{Traffic} + \text{Minimum-duration penalties} +
\text{Operational overhead}.
\]

**Hypothetical example:** two 7-year records. Record A is retrieved twice weekly—IA/Archive retrieval fees skyrocket; Record B is read only during rare disputes—Deep Cold Archive wins if RTO permits.

### 6.2. Small Objects and API Call Overhead

IA/Archive/Cold enforce **minimum billable object sizes** depending on class/option (docs cite **64 KB** across several classes). Storing billions of **hundred-byte** log objects individually costs far more than batching files with an index manifest. When batching:

- Maintain metadata to locate and **selectively purge** records per policy; deleting a single record inside a packed object requires a controlled rewrite pipeline.
- Partition batches by **retention class** and **legal hold state** so one held row never locks an entire multi-tenant archive.
- Verify checksums/manifests and end-to-end restores rather than trusting upload `200 OK` alone.

## 7. OSS Lifecycle: Automated Tiering and Conditional Expiration

A **lifecycle rule** is bucket-level metadata scoped by **Prefix, Tag, or ObjectSize** (as supported) executing **Transition** or **Expiration** actions. OSS docs updated **2026-10-21** note rule updates can take **up to 24 hours to take effect** and run asynchronously on system schedules, not real-time crons.

~~~mermaid
flowchart LR
    PUT["OSS PUT logs/2026/..."] --> STD["Standard"]
    STD -->|30 days| IA["Infrequent Access"]
    IA -->|90 days| AR["Archive"]
    AR -->|365 days| EX{"Expire & no WORM protection?"}
    EX -->|Yes| DEL["Deletion behavior by versioning state"]
    EX -->|No| HOLD["Retained / protected"]
~~~

**30/90/365 are illustrative numbers.** Transitions—especially into/out of Archive/Cold Archive—must obey **allowed transition paths** and minimum storage durations. Never write overlapping rules assuming sequential code-like execution.

### 7.1. Rule Scopes

| Filter | Example | Risk |
| --- | --- | --- |
| **Prefix** | `logs/app-a/` | Overbroad prefix like `logs/` sweeps in all apps |
| **Tag** | `retention-class=short` | Requires consistent, trustworthy tagging |
| **Object size** | Objects above supported threshold | Smaller objects silently skipped |
| **Last-modified age** | Transition at 30d, expire at 365d | Diverges from business event dates |
| **Noncurrent-version age** | Delete old versions N days after becoming noncurrent | Counts from replacement/delete, not original upload |

OSS lifecycle prefix filters **do not support wildcards, suffixes, or regexes**. `logs/*.csv` does not match all CSVs under `logs/`—it matches the literal prefix string configured.

### 7.2. Operator-Reviewed Rule Design Example

~~~yaml
# PSEUDOCODE describing desired state; NOT an OSS API payload.
rule_id: archive-observability-logs-v2
bucket: app-logs-sandbox
enabled: true
filter:
  prefix: logs/service-a/
  tags:
    policy: logs-archive-v2
current_object:
  transition:
    - after_days: 30
      storage_class: IA
    - after_days: 90
      storage_class: Archive
  expiration:
    after_days: 365
previous_versions:
  expiration:
    after_noncurrent_days: 180
abort_incomplete_multipart:
  after_days: 7
guardrails:
  prohibit_if_legal_hold: true
  require_approval: true
  bucket_versioning_state: explicit
~~~

**This guide provides no live deletion commands.** Before translating desired state into OSS configs, inspect versioning, WORM locks, tag/prefix scopes, overlaps, pending multipart uploads, and live object listings using your version’s SDK/CLI.

### 7.3. Rule Overlaps and Priority Behavior

When one rule triggers **Transition** and another triggers **Expiration** concurrently, OSS applies priority rules—docs note **deletion can take precedence over transition** in specific cases. Design **non-overlapping scopes**, lint policies pre-deploy, and test with synthetic objects in sandboxes.

### 7.4. Never Treat Lifecycle Rules as Immediate Erasure Fulfillment

Lifecycles execute **asynchronously** for bulk age-based tiering/expiry. User privacy erasure requests need **tracked work items, identifier discovery, and explicit deletion workflows**—never tag an object and promise immediate deletion within minutes.

## 8. OSS Versioning: A Delete Marker Is Not Permanent Deletion

OSS buckets have three versioning states: **Disabled, Enabled, Suspended**. Once enabled, you can **suspend** versioning, yet never revert to **Disabled**.

| Versioning | Overwrite Behavior | Deleting Key Without `versionId` |
| --- | --- | --- |
| **Disabled** | Overwrites current object; no version history | Deletes current object directly |
| **Enabled** | Creates new version, retains older versions | Inserts a **delete marker**; noncurrent versions remain |
| **Suspended** | Distinct `null` version semantics; historical versions stay | Inserts/overwrites a delete marker with `null` version ID |

Example:

~~~text
Bucket versioning=Enabled
  invoices/2026/001.pdf

v001 uploaded in January        ← previous version
v002 corrected in February      ← previous version
v003 current in March           ← current

DELETE invoices/2026/001.pdf (without versionId):
  v004 delete marker            ← current marker
  v003, v002, v001              ← retained versions, still billed

GET invoices/2026/001.pdf → 404
GET with authorized versionId may still fetch old version.
~~~

**Therefore `HEAD 404` never proves purge.** Enumerate **`ListObjectVersions`**, inspect all versions and delete markers, and purge per permissions/retention. Deleting a **specific noncurrent `versionId`** where permitted can be **irreversible**.

### 8.1. Current Expiration vs. Noncurrent Expiration

In versioning-enabled buckets, lifecycle **current expiration** inserts a **delete marker**, pushing the current object to noncurrent—it does not purge bytes. **`NoncurrentVersionExpiration`** actually purges older versions after their noncurrent age, unless blocked by WORM.

A complete purge policy needs:

1. **Current expiration** aligned with the retention clock.
2. **Previous/noncurrent expiration** with appropriate days.
3. Rules for **expired delete markers** per OSS behavior—never strip delete markers blindly while older versions remain.
4. Respect for WORM protections; lifecycles cannot override locks.
5. Verification across **destination replicas**, not only the source.

### 8.2. Accidentally “Resurrecting” Data by Deleting Markers

If the current version is a **delete marker** shielding older versions underneath, **deleting that marker by `versionId`** promotes the latest previous version back to current, **exposing old data again**. That is a severe privacy/security hazard. Runbooks must never treat delete-marker cleanup as generic housekeeping.

### 8.3. Counting Storage Versions in Cost Models

Every retained version incurs storage charges. Overwriting a 1 GB CSV daily in a versioning-enabled bucket without noncurrent expiration accumulates gigabytes rapidly, inflating both bills and exposure surface.

## 9. WORM and Deletability: Enforce Policy Ordering

OSS provides **Write Once, Read Many (WORM) retention policies** protecting records from alteration or deletion during a locked window.

### 9.1. `BucketWorm` – Bucket-Level Retention

Per documentation updated **2026-10-08**:

- **`BucketWorm`** blocks modifying or deleting objects during the retention period, even by the bucket owner.
- Creating a policy opens a **24-hour `InProgress` window** to confirm/lock. **Once locked, retention cannot be shortened or deleted** (only extended conditionally).
- Policies can pair with **lifecycle transitions to lower storage classes** while keeping bytes immutable.
- Bucket versioning may be Enabled or Disabled, yet **cannot be Suspended when creating a policy** per prerequisites; once locked, toggling versioning is restricted.
- Lifecycles **cannot delete WORM-protected object versions** while active; deletion/overwrite attempts fail with `409 FileImmutable`.
- **`BucketWorm` and `ObjectWorm` cannot be enabled on the same bucket**.

### 9.2. `ObjectWorm` – Object/Version-Level Retention

Alibaba Cloud provides **`ObjectWorm`** for per-object/version locks, documented (2026-09-21) as **invitation-only** with regional/feature restrictions. It lets objects/versions carry individual retention dates rather than one bucket-wide duration. Current docs describe **compliance mode**: protected objects cannot be deleted or overwritten—even by root—before `retain-until`.

**Never assume every OSS Region/account has `ObjectWorm`.** When records require differing lifetimes and only `BucketWorm` is available, **split buckets by retention class** or separate storage domains—never attempt to bypass WORM.

### 9.3. Comparison

| Requirement | OSS Lifecycle | Versioning | `BucketWorm` / `ObjectWorm` |
| --- | --- | --- | --- |
| Transition Standard → Archive | Yes | Combinable | Allowed when retention permits |
| Auto-expire / delete objects | Yes per rules | Depends on versions | **Blocked prior to `retain-until`** |
| Recover overwritten/deleted objects | Not its primary purpose | Yes via previous versions | Immutability protection; not a backup |
| Block early admin deletion | No | No guarantee | Yes once locked per mode |
| Per-object retention periods | By filter/tag/rule scope | By version lifecycle rules | `ObjectWorm` if eligible; bucket-wide on `BucketWorm` |
| Early erasure workflow | Per technical policy | Must purge versions | May be **legally/technically blocked** until expiry |

### 9.4. Legal Hold vs. WORM

A **legal hold** is a legal/governance directive suspending deletion for litigation or audits, often arising **after** scheduled expiry was set. WORM is the technical enforcement mechanism blocking deletion. Never let an application flag like `legal_hold=false` silently lift legal holds; maintain an audited **legal case registry**, dedicated authorization, and approvals before any purge.

### 9.5. Never “Work Around” Conflicts

Suppose a customer requests erasure today while their invoice sits inside a **7-year locked WORM policy**. Systems must never try disabling versioning, spoofing clocks, deleting KMS keys, or migrating buckets to evade retention. Instead:

1. Verify **statutory exceptions and retention mandates** with Legal.
2. Restrict serving/application visibility where permitted.
3. Record case status **`DEFERRED_RETENTION_LOCK`** and policy-driven `retain_until`.
4. Track until expiry, then execute the approved deletion workflow.
5. Respond accurately within legal boundaries without promising impossible early purges.

## 10. OSS Replication, Backups, and Cross-Region Copies

**Same-Region Replication (SRR)** or **Cross-Region Replication (CRR)** replicates objects into destination buckets. Include destination data residency, ownership, access policies, and encryption keys in your data map. Never assume deleting from the source removes destination replicas synchronously.

### 10.1. Deletion Replication Depends on Rules and Versioning

OSS **Data replication FAQ** notes deletion propagation depends on:

- Whether the source bucket has **versioning** enabled.
- Whether the rule replicates **additions/modifications only** or **deletions** too.
- Whether the delete specified a **`versionId`**.
- Whether the destination enforces **WORM retention** or delete blocks.
- Whether replication is caught up or facing **lag/errors**.

| Scenario | What Must Be Verified |
| --- | --- |
| Unversioned source, replicate adds/updates only | Deleting source **does not delete** destination |
| Unversioned source, replicate deletions | Destination deletes per rule; verify via readback |
| Versioned source, delete key without `versionId` | May replicate **delete marker** leaving old versions intact |
| Destination holds active WORM lock | Deletion blocked; respect retention |
| Replication lagging/paused | Destination copy outlives source |
| External partner exports | Outside OSS replication control completely |

**Erasure checklists must verify source and every destination independently.** Replication rules copying objects may not mirror version deletions as assumed; inspect live bucket docs/configs and verify destination listings under the same `case_id`.

### 10.2. Never Confuse CRR with Backup

Replication mirrors **mutations**: corruption, ransomware encryption, or accidental deletes can propagate per rule. Backups require **point-in-time history, immutability, restore drills**, and independent retention to satisfy RPO/RTO. Conversely, backups extend how long deleted data lingers—so include backup lifecycles in retention schedules.

### 10.3. CRR Auditing

Track replication status, rule filters, target Regions, completion lag, KMS/permission errors, target lifecycles, and WORM constraints. Creating a replica is never **data deletion**—update inventories, residency reviews, and transfer/storage budgets accordingly.

## 11. RDS: Row Deletion, Snapshots, PITR, and Post-Release Backups

**ApsaraDB RDS for MySQL/PostgreSQL** holds live tables, read replicas, backup sets, **Point-in-Time Recovery (PITR)** logs, and potential cross-region backups. Deleting a row via SQL:

~~~text
DELETE FROM customer_profiles WHERE customer_id = ?;
COMMIT;

  ↓ primary no longer returns row
  ↓ read replica applies changes asynchronously
  ↓ backups/PITR might still restore a snapshot containing the old row
  ↓ downstream CDC, OSS exports, analytics require their own handling
~~~

This SQL is **illustrative with placeholders**—never run blindly on live data. `DELETE` removes matching rows in one database subject to FKs, transactions, audits, and retention exceptions. No single `DELETE FROM` sweeps across every Alibaba Cloud service.

### 11.1. RDS MySQL Backup Retention

Per 2026 RDS MySQL **Full backup** docs:

- Automatic full backups are typically enabled with minimum frequencies/retentions tied to engine, edition, and disk type.
- **Log backups** power PITR; log retention ties closely to full backup retention.
- Extending retention increases backup storage fees; shortening retention may not free bytes immediately while backup chains remain dependent.
- Long-term backup retention or downloading backups to OSS/local creates **new billable copies** needing access governance.

Never disable backups to expedite data erasure and leave production unrecoverable. Define a **backup exception** in erasure policies and keep backups isolated/non-serving until they expire naturally.

### 11.2. Backups Survive Instance Release

Per **RDS MySQL Backup retention for released instances** updated **2026-10-28**, qualifying **cloud-disk RDS MySQL instances** purchased since 2024-02-01 default to **`Latest`**: the final backup is retained post-release (first 7 days free, then billed). Options include **`Latest`, `All`, `Do Not Retain`** per product rules.

**Governance impact:** `Release instance` **does not prove backups or data vanished**. Audit **Backups for Deleted Instances**, cross-region backups, downloaded files, and retention policies. Switching to **`Do Not Retain`** irreversibly destroys backups—require owner/legal/DR approval rather than flipping it solely to save money.

### 11.3. When Backups Still Hold Deleted Rows

It is normal for active DB rows to be purged while older point-in-time backups retain them until expiration. Handle cleanly:

1. Prevent live apps from surfacing deleted records (including caches/search indexes).
2. Document **backups hold historical data** until `backup_expiry_expected`.
3. Restrict backup restore permissions, enforce encryption/auditing, and permit restores strictly under change approval.
4. On any **backup restore**, enforce a mandatory **deletion replay ledger / tombstone registry** re-applying lawful deletions before opening traffic.
5. When backups age out per service policy, verify via policy/console status rather than fabricating physical overwrite claims.

**Backups do not require surgical row editing** when the service lacks granular backup mutation; document retention windows, security isolation, and legal exceptions clearly.

### 11.4. Avoid “Dropping Production Backup Retention to 1 Day”

Slashing backup retention cripples PITR, violates RPO, breaks evidence rules, and weakens ransomware recovery. Resolve conflicts between privacy deletion and backup retention jointly across **Legal/Privacy + DBA/SRE**—never let an erasure API alter global DB backup retention.

## 12. Cloud Backup Vaults, Immutable Backups, and Backup Chains

**Cloud Backup** stores protected copies across workloads (ECS, file systems, databases) in vaults whose lifecycles **differ from** OSS lifecycles:

| Component | Primary Control | Caveat |
| --- | --- | --- |
| Backup plan | Schedule and retention policy | Each protected source can carry distinct plans |
| Backup vault | Backup sets and access controls | Vaults may enforce immutability |
| Archive plan | Moves/copies backups to archive tiers | Retention may lock upon creation |
| Backup chain | Dependent full + incremental/log sets | Cannot delete base backups without breaking restore points |
| Immutable backup | WORM-like lock during retention | Cannot be deleted/edited early even by admins |
| Restore workflow | Rehydrates/restores data | Needs deletion replay pre-cutover |

Alibaba Cloud’s **Manage backup vaults** and **Immutable backup** docs state once immutable backup is enabled on an eligible vault, **it cannot be turned off**, blocking early modification/deletion regardless of account privileges. Some DB backup vaults retain an **entire backup chain** until the final dependent point expires, delaying storage drops.

### 12.1. When Can a Backup Vault Be Deleted?

Only after:

- Zero **retention duties or legal holds** cover any backup sets inside.
- Recovery objectives moved cleanly elsewhere with verified restore drills.
- Backup chains are no longer needed for PITR.
- Data owners, platform/DR, and security approve.
- Costs and irreversible blast radius are confirmed.

Never treat vault deletion as a side step of erasing one user record; its **blast radius** spans thousands of customers and entire systems.

## 13. MaxCompute: Lifecycle Follows `LastModifiedTime`, Not Partition Date

**MaxCompute** supports table-level **`LIFECYCLE`** to reclaim inactive tables/partitions. Per **MaxCompute Lifecycle** docs updated September 2026:

- **Non-partitioned table:** reclaimed once `LastModifiedTime` exceeds lifecycle.
- **Partitioned table:** lifecycle evaluates **each partition’s `LastModifiedTime` independently**, yet the setting lives **at the table level**, not per partition.
- Without `LIFECYCLE`, tables do not auto-reclaim; periodic scans mean expiry isn't exact to the minute.
- **Backfills, upserts, and partition overwrites reset `LastModifiedTime`**, unintentionally extending retention.
- DataWorks scheduling dependencies **do not stop MaxCompute from reclaiming** expired partitions.

~~~sql
-- SANDBOX MaxCompute DDL example; never run without change approval.
CREATE TABLE IF NOT EXISTS ods_events_retention_lab (
    event_id STRING,
    event_type STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 90;
~~~

Here `LIFECYCLE 90` means **90 days since each partition’s last modification**, **not** deleting data whose business date exceeds 90 days. Backfilling `ds=20240101` today resets that partition’s clock.

### 13.1. Never Equate `ds` with `LastModifiedTime`

| Partition | Business Data Date | Last Modified Date | Policy: “Keep 90 Days from Event” | `LIFECYCLE 90` by `LastModifiedTime` |
| --- | --- | --- | --- | --- |
| `ds=20260101` | 2026-01-01 | 2026-01-01 | Expires around April 2026 | Reclaimed after 90 idle days |
| `ds=20260101` | 2026-01-01 | 2026-11-01 (backfill) | Business data long expired | Retained another 90 days from Nov 1 |

If policies require **hard retention anchored on event date**, build **governance jobs filtering by business partitions + hold registries** with audit proof, or design time-partitioned tables/data contracts accordingly—never set `LIFECYCLE` alone and declare legal compliance.

### 13.2. DataWorks Data Map and Ownership

**DataWorks Data Map** catalogs metadata/lineage across MaxCompute/Hologres/Tablestore per connector/edition. Yet lineage is **discovery input, not an erasure engine**. Before dropping partitions, verify DataWorks DAGs/backfills won't **re-populate** that partition tomorrow.

### 13.3. MaxCompute Recycle/Recovery Windows

**Manage table lifecycle** docs note reclaimed data can sit in a **recycle bin** for a default recovery period before permanent purge (docs cite one day in standard scenarios). Log **logical reclaimed → recovery available → permanently expired**, never claiming `DROP PARTITION` instantaneously destroys internal copies.

## 14. Tablestore TTL and `maxVersions`: Expiration Is Not Instant Physical Purge

In **Tablestore Wide Column**, TTL is a table attribute; every **attribute column version** carries a millisecond epoch timestamp, and **TTL counts from that version timestamp**.

Per **Data versions and TTL** docs updated May 2026:

- `TTL = -1` retains data indefinitely (distinct from lacking a business retention policy).
- TTL uses **seconds**, typically **`>= 86,400` seconds** (1 day) or `-1`.
- Expired data turns **unreadable**, then is **deleted asynchronously** by GC—expiry is not instant physical erasure proof.
- `maxVersions` caps retained versions per attribute; lowering it renders older versions unreadable while async deletion catches up.
- **Secondary/search indexes carry separate TTL/`maxVersions` behaviors**; verify index lifecycles so derived copies don't linger or fail writes.

### 14.1. Example Policy Logic

~~~text
Wide Column table: telemetry_raw
  TTL = 30 * 86400 seconds  (technical example)
  maxVersions = 1
  data owner-approved retention = 30 business days

Risk:
  a row written today with a custom version timestamp 60 days in the past
  → version is already past TTL upon write;
  check max version offset and version-timestamp assignment rules.
~~~

When clients send **device-reported event timestamps**, guard against clock skew and block clients from backdating versions to bypass retention/integrity rules. When business retention differs from version-timestamp TTL, isolate via time-bucketed tables/exports and controlled cleanup jobs.

### 14.2. Local Indexes, GSI, and Search Indexes

A null `GetRow` does not prove all indexes are empty. Global Secondary Indexes and Search Indexes update asynchronously. Erasure workflows must **inspect index status/refresh state**, retention rules, and physical outputs via service APIs.

## 15. SLS, NAS, ECS, and Easily Overlooked Copies

### 15.1. Simple Log Service (SLS)

**SLS Logstores** enforce day-based retention or permanent/tiered storage. **How do I delete logs?** (updated 2026-06-16) explicitly states SLS **does not support deleting individual log records directly**; logs expire automatically once past the Logstore retention period. Changing a Logstore’s retention impacts **all tenants/services in that Logstore** destructively.

**Clean design upfront:**

- Keep PII, passwords, tokens, and signed URLs out of logs.
- Split **Logstores by data class and retention schedule** when lifetimes differ.
- Redact/mask before ingestion.
- When individual erasure arises, align with legal/privacy teams within system limits—never slash retention across a shared Logstore impulsively.
- Handle logs already exported to OSS/MaxCompute separately.

### 15.2. File Storage NAS

NAS provides shared filesystems for ECS/ACK/FC; file deletion, snapshots, and backups are distinct layers. On NAS editions supporting lifecycle/archival tiers, verify mount, retrieval, and billing rules beforehand. Unlinking an inode in a mounted directory never deletes **Cloud Backup or OSS archive copies**.

### 15.3. ECS System/Data Disks and Snapshots

Running `rm` inside a VM or `DELETE` inside a guest DB leaves existing **ECS snapshots** untouched. When replacing disks/instances, enforce **snapshot retention**, backup ownership, disk encryption, IAM controls, and asset release checklists. Never advise block-overwriting “secure erase” tools on virtualized cloud storage, which lack physical block semantics and waste IOPS.

### 15.4. Tair/Redis and Caches

Cache TTL controls serving freshness only—never system-of-record retention. On customer deletion, invalidate caches, search indexes, and CDN edge copies, and check persistence/snapshots if backups are enabled on the cache.

### 15.5. DataWorks Staging and ETL Exports

DataWorks jobs spill intermediate files into OSS, MaxCompute temp tables, Hologres staging, job logs, and external exports. Retention policies must sweep **intermediate artifacts** and replay outputs—never let backfill jobs resurrect deleted users from stale snapshots.

## 16. Processing Data Deletion Requests: From Intake to Proof

Production data deletion requires a **governed workflow**, not bare `DeleteObject` or `DELETE` calls.

~~~mermaid
flowchart TB
    REQ["Receive verified request / policy expiry"] --> IDENT["Authenticate requester; identify records"]
    IDENT --> MAP["Discover all datasets, copies and destinations"]
    MAP --> GATE{"Legal hold, retention, exceptions?"}
    GATE -->|Active/unknown| HOLD["Restrict access; defer and review"]
    GATE -->|Eligible| APPROVE["Dual approval + impact assessment"]
    APPROVE --> PLAN["Generate scoped deletion manifest - dry run"]
    PLAN --> EXEC["Execute per-system idempotent handlers"]
    EXEC --> RECON["Verify versions, replicas, caches, indices, warehouse"]
    RECON --> BAK["Track backup retention/erasure replay"]
    BAK --> EVID["Record evidence and close/partially defer"]
    HOLD --> EVID
~~~

### 16.1. Eight Stages

| Stage | Output | Principle |
| --- | --- | --- |
| **1. Intake** | Case ID, identity verification, requested scope | Never delete from an unverified email |
| **2. Classification** | Policy/version and data categories | Separate erasable data from mandatory-retention records |
| **3. Discovery** | Manifest of storage locations and dependencies | Never overlook previous versions, CRR, or snapshots |
| **4. Hold/eligibility** | Per-system verdict: `eligible`, `blocked`, `pending` | Legal/privacy owner signs off |
| **5. Approval** | Change ticket, reviewers, execution window | Separate approver from executor |
| **6. Execution** | Per-target request ID, status, timestamp | Idempotent, bounded retries, tightly scoped |
| **7. Verification** | Query/list readbacks, counts, backup expiry schedule | Distinguish logical vs. physical/backup state |
| **8. Closeout** | Evidence ledger and final state | Report **partially deferred** honestly—never fake Completed |

### 16.2. Explicit Case States

~~~text
RECEIVED
  → IDENTITY_VERIFIED
  → INVENTORY_COMPLETE
  → RETENTION_REVIEWED
  → APPROVED
  → EXECUTING
  → VERIFICATION_PENDING
      ↳ PENDING_BACKUP_EXPIRY
      ↳ DEFERRED_LEGAL_HOLD
      ↳ DEFERRED_WORM_RETENTION
      ↳ PARTIAL_FAILURE_RETRYABLE
  → VERIFIED_COMPLETE (when all conditions are met)
  → CLOSED_WITH_DOCUMENTED_EXCEPTIONS (if legally permitted)
~~~

**`CLOSED_WITH_DOCUMENTED_EXCEPTIONS` does not mean “all copies wiped”**; reports must clearly detail what remains, why, and when it resolves.

## 17. Conflicts Between Deletion Requests and Retention Duties: Decision Table

| Scenario | Delete Immediately? | Action |
| --- | --- | --- |
| Retention expired, zero holds, zero dependencies | Yes after approval | Scoped delete + verify |
| Valid customer request yet invoices legally retained | Not all records | Separate non-retained data; lock down access to retained invoices |
| Active litigation/incident legal hold | Not inside hold scope | Freeze, log case, await formal release |
| Active locked `BucketWorm` | Blocked by OSS | Log pending + `retain-until`; never bypass |
| Backups still inside retention hold old row | No surgical backup edits | Isolate, track expiry, enforce restore replay |
| Multi-user SLS Logstore lacks per-record delete | Never slash global Logstore TTL | Prevent sensitive ingest; manage per policy/limits |
| Data shared with third-party partner | Coordinate externally | Issue contractual deletion notice and capture acknowledgement |
| Truly anonymized aggregates | Verify definition and residual risk | May retain as approved aggregate data |
| Requester identity unverified | No | Verify identity to block unauthorized destruction |

Never invent universal rules like “everything stays 7 years” or “delete within 24 hours”; obligations depend on jurisdiction, record class, and statutes. Legal must maintain the retention register as laws evolve.

### 17.1. Data Minimization Beats Arguing Over Deletion Later

Revenue reports rarely need `customer_name`, phone numbers, and street addresses. Stripping PII **before** syncing to DWS/ADS shrinks the erasure footprint dramatically. Assess **re-identification risk** on tokenization/aggregation—unsalted email hashes rarely qualify as anonymous.

### 17.2. Scope Legal Holds per Record, Not Org-Wide

If litigation covers 20 invoices, hold those exact 20 records—never lock an entire shared bucket under indefinite WORM unless required. **Organize buckets by retention domain** so locks never freeze unrelated expiring data.

## 18. Deletion Manifest: Defining Exact Impact

Generate manifests specifying **case ID, target IDs, policy version, opaque subject IDs, environment, Region, and expected verification methods**. Example:

~~~json
{
  "caseId": "erase-case-2026-0042",
  "subjectRef": "opaque-subject-ref-7",
  "policyVersion": "retention.customer-profile.v4",
  "approved": false,
  "dryRun": true,
  "targets": [
    {
      "system": "RDS",
      "dataset": "customer_profile",
      "region": "approved-region-a",
      "selector": "opaque_id",
      "expectedRows": 1,
      "method": "transactional_delete_if_eligible"
    },
    {
      "system": "OSS",
      "dataset": "customer-documents",
      "region": "approved-region-a",
      "keyPrefix": "customers/opaque-subject-ref-7/",
      "enumerateAllVersions": true,
      "method": "version_aware_retention_checked_purge"
    },
    {
      "system": "MaxCompute",
      "dataset": "customer_activity_derived",
      "region": "approved-region-a",
      "selector": "opaque_id",
      "method": "rebuild_affected_partitions"
    },
    {
      "system": "Backup",
      "dataset": "approved-backup-vault",
      "region": "approved-region-a",
      "method": "expire_per_retention_and_replay_on_restore"
    }
  ]
}
~~~

**Internal company manifest example, not an OSS/RDS API.** `approved: false` and `dryRun: true` prevent treating samples as live execution commands. `expectedRows` alone never authorizes deletion—verify **matching business key + tenant ownership + zero legal holds**.

### 18.1. Per-Target Audit Fields

| Field | Meaning |
| --- | --- |
| `case_id` | Links all actions under one request |
| `target_id` | Unique identifier of one system/copy |
| `resource_arn/name` | OSS bucket, RDS instance, MaxCompute table, backup vault |
| `policy_version` | Governing retention rule at execution |
| `hold_state` | Active / none / unknown |
| `expected_impact` | Forecast rows/objects/versions/partitions |
| `executor_identity` | Executing RAM role/service identity |
| `request_id` | Cloud API request ID, job ID |
| `started_at/completed_at` | UTC timestamps |
| `verification` | Query/list/consistency/backup expiry evidence |
| `outcome` | Deleted/pending/blocked/failed with rationale |

Log **minimal IDs**—never copy object contents, SQL literals, or raw PII into tickets/logs.

## 19. Dual-Layer Approval Before Destruction

**Separation of duties**:

- **Request validator:** confirms requester identity and data-subject scope.
- **Data owner:** confirms deletion will not break business integrity.
- **Legal/privacy owner:** checks retention duties, legal holds, and exceptions.
- **Platform executor:** runs the approved manifest under a tightly scoped IAM role.
- **Independent verifier:** validates outcomes via read-only evidence.
- **Auditor:** inspects evidence/metrics without deletion privileges.

### 19.1. Never Grant Fleet-Wide Deletion to Routine Pipelines

An FC job purging `tmp/approved-sandbox/` does not need `oss:DeleteObjectVersion` on all production buckets. Normal RDS app roles never need `DROP DATABASE`; deleting a backup vault or KMS key is fundamentally different from deleting one customer row. Enforce resource-scoped custom RAM policies, SCPs/Control Policies, and approval tiers.

### 19.2. Check Holds Both at Planning and Right Before Execution

Legal holds can arrive after review. Check `hold_state` **twice**: during planning and immediately before execution. If policy changed in between, **revalidate and re-approve** the manifest—never execute stale queued manifests weeks later.

## 20. Idempotent Deletion Orchestrator with Bounded Retries

~~~mermaid
sequenceDiagram
    participant REQ as Intake API
    participant GOV as Policy/Hold Registry
    participant ORCH as Deletion Orchestrator
    participant SRC as RDS/OSS/Analytics
    participant EVD as Evidence Ledger
    REQ->>GOV: Validate subject and retention
    GOV-->>REQ: Eligible/Deferred + policy version
    REQ->>ORCH: Approved dry-run manifest + case ID
    ORCH->>GOV: Recheck legal hold before execute
    GOV-->>ORCH: Eligibility verdict
    loop Each approved target
        ORCH->>SRC: Scoped idempotent action
        SRC-->>ORCH: Request ID / outcome / error
        ORCH->>SRC: Independent readback/version inventory
        SRC-->>ORCH: Verification outcome
        ORCH->>EVD: Append immutable evidence event
    end
    ORCH-->>REQ: Complete/Partial/Pending retention
~~~

### 20.1. Safe Pseudocode (No Live Cloud Calls)

~~~text
function planAndMaybeExecute(case):
    validateRequesterIdentity(case)
    assert case.targets are within approved resources

    latestPolicy = policyRegistry.resolve(case.policyVersion)
    manifest = discoverCopies(case.opaqueSubjectId, latestPolicy)

    for target in manifest:
        target.eligibility = legalAndRetentionDecision(target)
        target.expectedImpact = estimateAffectedRowsAndVersions(target)

    persistImmutablePlan(manifest)
    if case.dryRun:
        return manifest // Deletes nothing.

    assert manifest.dualApprovalValidAtExecutionTime
    for target in manifest:
        if legalAndRetentionDecision(target) != ELIGIBLE:
            record(target, "DEFERRED_OR_BLOCKED")
            continue
        assert target within approved manifest scope
        executeIdempotentHandler(target, boundedRetryPolicy)
        verifyTargetAndRecordEvidence(target)

    scheduleBackupExpiryTrackingAndRestoreReplay(case)
    return summarizeRealOutcomesWithoutClaimingUnsupportedPurge()
~~~

**Design points:** handlers treat “already absent” as **idempotent success** once target scope is verified; never retry `AccessDenied`, WORM `FileImmutable`, or wrong-account errors as transient timeouts. Route partial failures to a **dead-letter/exception queue**, and never set `case=COMPLETED` while pending copies remain.

### 20.2. Avoid Unbounded Global Retry Queues

During OSS/RDS outages, thousands of queued erasures retrying together can cause storms. Cap concurrency per service/Region, enforce jittered exponential backoff, retry budgets, and deadlines, and alert on SLA breaches. Prefix/bucket deletions require **dry-run count caps** triggering fresh approval if real impact exceeds estimates.

## 21. Verification: Inspect True State Rather Than One API Response

| Layer | Verification Method | Limitation |
| --- | --- | --- |
| RDS active row | Query exact opaque ID across primary + check replica lag | Backups still hold row |
| Tair cache | Key lookup / refresh path confirming invalidation | Persistence/backups carry separate retention |
| OSS unversioned | Authorized `HEAD`/`GET`/`List` | Must still check CRR/exports |
| OSS versioned | `ListObjectVersions` (current + previous + markers) | WORM/lag; `GET 404` is insufficient |
| OSS CRR destination | Listing/metadata in every target bucket | Replication rules and lag |
| MaxCompute/Hologres | Row count / partition checksums, downstream views | Materialized outputs can regenerate |
| Tablestore | `GetRow` + index checks after delay | Async TTL, index lag |
| SLS | Logstore retention policy/status | Cannot prove individual record purged immediately |
| Backups | Retention schedule + vault/backup sets + audits | Chains stay intact until final point expires |
| External exports | Vendor acknowledgements + contractual proof | Lack direct technical query access |

### 21.1. Verification Must Prove Sufficiency

On a versioned OSS object:

~~~text
HEAD key → 404                    (checks current view only)
ListObjectVersions(key) → v001    (data still exists)
Erasure case status → PARTIAL / PENDING

After meeting valid prerequisites and purging versions:
ListObjectVersions(key) → no retained data versions
Check destination/backup scope → per location
Erasure case status → verified based on recorded scope
~~~

**Never claim “zero copies anywhere”** when cloud providers do not expose every internal physical block, backup snapshot, or external partner copy. Use accurate bounded statements: “verified zero object versions remain in listed buckets,” “backups scheduled to expire on date X,” “awaiting vendor confirmation.”

### 21.2. Tamper-Resistant Evidence Ledger Free of Raw Data

Log events: request received, identity verified, policy decision, legal hold checks, approvals, scoped execution, provider request IDs, readback results, pending items, and closeout. Store evidence under OSS WORM/SLS per policy while ensuring **zero personal data is reproduced** inside evidence records.

## 22. KMS and Cryptographic Erasure: Useful Yet Never Replaces Deletion Workflows

**Key Management Service (KMS)** manages encryption keys for OSS/RDS/backups. One frequently cited pattern is **cryptographic erasure**: destroying the **decryption key** so ciphertext becomes unreadable.

**This carries extreme blast-radius risk if misapplied.** One customer-managed key (CMK) often encrypts **millions of objects, multiple databases/snapshots, and audit evidence**. Deleting that key renders **all dependent data unrecoverable**, including mandatory retained records.

### 22.1. How KMS Key Deletion Works

Per 2026 Alibaba Cloud KMS docs:

- Customer-managed keys are **not deleted instantly**; you schedule deletion with a **waiting period** (docs note 7–366 days).
- While **`Pending Deletion`**, the key cannot run normal encrypt/decrypt/data-key operations.
- Before the waiting period expires, you can **cancel deletion**; once finalized, KMS deletion is **irreversible**.
- **Service-managed keys** follow provider-managed lifecycles and cannot be manually deleted like CMKs.

### 22.2. Decision Matrix

| Scenario | Delete the Key? | Rationale |
| --- | --- | --- |
| Erasing one customer from a shared CMK-encrypted OSS bucket | **No** | Key protects other customers’ data |
| Retiring an entire isolated vault/archive with zero remaining retention duties | Only after Security/DR/Legal approval | Audit all encrypted assets, backups, and replicas first |
| Key still encrypts retained audit logs / WORM objects | **No** | Breaks statutory retention and retrievability |
| Routine security key rotation | Rotate, do not delete | Old ciphertexts still need decryption |
| Objects already purged with proof while key serves other workloads | Keep key per policy | Never delete keys just “for extra proof” |

**Never use crypto-erasure to evade WORM or legal holds.** Rendering held records unreadable before expiry still violates preservation duties. Build a **key dependency inventory** before ever scheduling deletion.

### 22.3. Envelope Encryption and Data-Key Isolation

For greenfield designs, envelope encryption scoped per **dataset/tenant** with isolated data keys shrinks blast radius if cryptographic erasure is later needed. Still evaluate app complexity, KMS quotas, rotation, DR, backup key material, and audits—never assume per-tenant keys work out of the box across every managed service.

## 23. Automating Retention: Policy-as-Code with Guardrails

Manage OSS lifecycles, MaxCompute lifecycles, and retention schedules via approved IaC or CI/CD pipelines rather than untracked Console edits.

~~~mermaid
flowchart LR
    REG["Retention register vN"] --> GEN["Generate service-specific desired policies"]
    GEN --> VALID["Static lint, scope check, min duration, WORM check"]
    VALID --> PREVIEW["Dry-run affected dataset count / sample"]
    PREVIEW --> REVIEW["Legal + owner + platform approval"]
    REVIEW --> APPLY["Apply to sandbox → controlled production"]
    APPLY --> MON["Readback policy, alerts, audit trail"]
    MON --> REG
~~~

### 23.1. Required Validation Rules

| Check | Failure Condition |
| --- | --- |
| `policy_id`/`version` | Policy lacks owner, version, or change ticket |
| Prefix scope | New rule widens `logs/app-a/` to `logs/` without approval |
| Age trigger | Uses last-modified instead of business date without approval |
| Min billable duration | Early transition/expiry creates unbudgeted early-deletion charges |
| WORM compliance | Desired expiration precedes `retain_until` |
| Versioning | Current expiration lacks noncurrent lifecycle when purges are mandated |
| CRR replication | Source configured while destination lacks matching policy |
| Data residency | Archive/replica crosses into forbidden Regions |
| Backup/PITR | Shortens retention below RPO/retention floor |
| Existing object impact | Impacted object/byte counts breach safety cap |
| Negative testing | Rule accidentally matches held/protected objects |
| Rollback ability | Irreversible actions (WORM lock, key delete) lack special review |

### 23.2. Never Assume Every Policy Change Can Roll Back

- **OSS Lifecycle:** edits apply forward, yet **permanently deleted objects/versions** never return by reverting the rule.
- **MaxCompute Lifecycle:** raising values does not restore reclaimed partitions past recovery windows.
- **Locked `BucketWorm`:** cannot be shortened once locked.
- **Deleted KMS keys post-waiting period:** permanently unrecoverable.
- **Shortened SLS retention:** purged logs cannot be recovered.

Policy-as-code therefore requires **pre-deploy simulation and approvals**, not merely `git revert` after an incident.

## 24. Monitoring and Auditing Long-Term Retention

| Layer | Metric / Event | Why Needed |
| --- | --- | --- |
| OSS lifecycle | Rule status/version, objects/bytes per storage class, transition/expiry jobs | Confirm rules actually execute |
| OSS versioning | Previous version / delete marker counts, noncurrent bytes | Prevent cost runaway and erasure gaps |
| OSS WORM | Retained object counts, `retain-until` dates, `FileImmutable` errors | Track holds cleanly |
| OSS CRR/SRR | Replication status/lag/failures, target storage class | Keep replicas and lifetimes aligned |
| RDS backups | Backup age, PITR window, post-release policy, snapshot storage | Protect RPO and avoid orphaned backups |
| Cloud Backup | Vault retention, immutability, restore points, backup chain sizes | Monitor immutable vaults |
| MaxCompute | Table/partition lifecycles, `LastModifiedTime`, reclaim events | Spot backfills resetting retention clocks |
| Tablestore | TTL/`maxVersions`/index status/storage usage | Catch lingering stale/index data |
| SLS | Logstore retention days, permanent flags, exports | Prevent PII outliving policy |
| Workflow | Open/pending/failed erasure cases, approval age, retries, coverage | Track SLA compliance |
| Security | RAM policy edits, KMS scheduled deletions, WORM config edits | Detect risky changes |
| Billing | IA/Archive/Cold storage, retrievals, noncurrent bytes, snapshots | FinOps oversight |

**ActionTrail** records control-plane events like policy edits, resource deletions, and MaxCompute lifecycle reclaims where supported. **SLS/CloudMonitor** gather logs/metrics—never assume lifecycle expiration emits a per-file audit event in your preferred format. Build **verifiable evidence from cloud API readbacks, policy snapshots, and event logs**.

### 24.1. High-Priority Alerts

- New OSS prefix rule sets deletion **shorter than the retention floor**.
- Versioning enabled while **noncurrent versions climb rapidly** without an expiration policy.
- Sudden **bulk archive restores** or egress fee spikes.
- Deletion attempts hitting active legal holds (`409 FileImmutable` spikes).
- RDS/Cloud Backup retentions shortened or vault immutability toggled outside change tickets.
- KMS key entering **`Pending Deletion`** while active resources depend on it.
- Erasure cases **breaching SLA**, `PARTIAL_FAILURE`, or `PENDING_BACKUP_EXPIRY` overdue.
- Old MaxCompute partitions refreshing `LastModifiedTime` due to backfills, breaking schedules.
- DR Region falling out of sync with primary policy revisions.

### 24.2. Audit Evidence Must Not Copy Original Data

Never attach full customer records or backup rows to deletion tickets “as proof.” A **manifest hash**, `resource_id`, masked/opaque object version IDs, counts, Cloud API request IDs, UTC timestamps, executor/approver IDs, and readback outcomes satisfy audits cleanly. Embedding raw payloads creates **a brand-new PII copy you must later erase**.

## 25. FinOps: Optimizing Total Lifecycle Cost

Cost drivers:

~~~text
Total data lifecycle cost ≈
    Hot storage (OSS Standard / active RDS / data warehouse)
  + IA / Archive / Cold / Deep Cold storage
  + minimum billable duration / early deletion charges
  + metadata, object versions, indexes, replicated copies
  + lifecycle transition / retrieval / restore requests
  + Cloud Backup vault / RDS backup and PITR
  + compute for export, ETL, backfill, purge and verification
  + cross-Region transfer and egress
  + audit/governance/monitoring cost
  + cost of failed restoration or retention violations
~~~

**Rates vary by Region, storage class, redundancy, operation type, and account—never hardcode stale unit prices into policies.** Use Billing/Cost Management for current estimates.

### 25.1. Example: 100 TB Retained for 5 Years

Assume steady growth adding **2 TB/month** where most objects are rarely read after 90 days:

| Data Age | Candidate Storage Class | Rationale |
| --- | --- | --- |
| Days 0–30 | Standard | High likelihood of edits/reads |
| Days 31–90 | IA | Lower access; direct reads still fast |
| Days 91–365 | Archive | Infrequent access within retrieval SLA |
| Day 365 to retention expiry | Cold/Deep Cold if supported | Lowers storage spend if RTO permits |
| Expired, zero holds | Approved expiration/purge | Clean up both current and previous versions |

**This tiering is an evaluation starting point**, not a guarantee every transition path is supported. Verify allowed lifecycle transitions and minimum durations; if archives get restored frequently, retrieval fees can exceed keeping data in IA.

### 25.2. Early Deletion Charges

Moving an object into Cold Archive (180-day minimum) and deleting it 10 days later bills for the **remaining unused minimum storage period**. Never design a 30-day retention policy that tiers into Cold Archive on day 20 and deletes on day 30 just because per-GB storage rates look cheap.

### 25.3. Versioning Multiplies Storage

Overwriting a 100 MB report 30 times in a versioning-enabled bucket without noncurrent lifecycle expiration leaves nearly **3 GB** (pre-compression/overhead). Include **previous-version bytes** on FinOps dashboards and retention registers, not just current object bytes.

### 25.4. “Free for a Few Days” Backups Still Need Owners

Released RDS instances left on `Latest` backup retention begin billing once the free window closes per docs. FinOps must never flip to `Do Not Retain` unilaterally without DR/legal approval. Alert on **retained backups of released instances** and assign owners.

## 26. Risk Assessment: Keeping Too Long vs. Deleting Too Early Both Hurt

| Risk | Keeping Too Long | Deleting Too Early |
| --- | --- | --- |
| Privacy/security | Proliferating PII copies, huge blast radius | Blocks verification/investigation duties |
| Compliance | Violates data minimization / retention ceilings | Violates statutory retention / legal holds |
| Operational | More backups/indexes/exports to secure | Destroys PITR/restore ability and needed data |
| Cost | Inflated storage/versions/CRR/logs | Early deletion fees and costly external recovery |
| Analytics | Stale data heightens unauthorized-access risk | Skewed KPIs / missing baselines |
| Audit | Fragmented inconsistent copies | Missing incident forensic trails |

Balance both sides using **classification-driven retention**, **versioned policy decisions**, legal hold gates, data minimization, restore drills, and **approvals for destructive actions**. Deletion speed must never be the sole KPI if it compromises compliance or recoverability.

## 27. Lab 1: Building a Retention Register and Data Map for a Storefront

**Objective:** draft a retention and erasure plan using synthetic specifications—no cloud account or live deletions required.

### 27.1. Synthetic Dataset

A storefront holds:

- 100,000 orders in RDS plus 20,000 invoice PDFs in OSS.
- 5 million clickstream events in Tablestore copied to MaxCompute for reporting.
- SLS logs holding request paths and internal user IDs (zero raw credentials).
- Daily RDS backups, one Cloud Backup vault, and CRR on OSS documents.
- 2,000 closed accounts; 40 accounts in active disputes under legal hold.

### 27.2. Tasks

1. Complete a **data inventory** across four classes (`order_records`, `user_profiles`, `clickstream_raw`, `audit_logs`).
2. Identify **system of record**, downstream copies, data owner, Region, and versioning/backups.
3. Propose retention clocks per class (event time, order finalized, contract end, log ingestion).
4. Isolate disputed accounts as **deferred**, blocking deletion even past expiry.
5. Draw the **deletion propagation DAG** from RDS customer → OSS documents → MaxCompute/Hologres marts → cache → backups → external copies.
6. Record `earliest_eligible_delete_at` and policy versions in UTC using **hypothetical** retention windows.

### 27.3. Sample Output

| Dataset | Trigger | Hypothetical Retention | Hold? | Mechanism |
| --- | --- | ---: | --- | --- |
| User profile past purpose | Verified erasure request | Per legal decision | No | App/RDS + downstream + backup tracking |
| Retained invoices | Order finalized | Per legal register | Yes if disputed | Archive/WORM, deferred purge |
| Raw clickstream | Event ingested | 90 days | No | Tablestore TTL + MaxCompute lifecycle/verification |
| SLS access logs | Log ingestion | 30 days | Per security case | Logstore retention; no per-record delete |

**Pass criteria:** never assign one uniform retention window to every dataset; never schedule destroying WORM locks or backups merely because a user row was deleted.

## 28. Lab 2: Designing OSS Lifecycles via Dry-Run

**Prerequisites:** an **isolated OSS sandbox bucket** holding strictly synthetic data, read-only permissions to inspect configs/metadata; never touch shared production buckets or locked WORM policies. Focus on **reading and previewing**, never creating destructive live rules.

### 28.1. Object Layout

~~~text
sandbox-bucket/
  lab-retention/logs/2026-01/app-01.json
  lab-retention/logs/2026-02/app-02.json
  lab-retention/invoices/2026-01/invoice-01.pdf
  lab-retention/hold/case-01.pdf
  lab-retention/tmp/import-01.csv
~~~

In a spreadsheet, add columns: `storageClass`, `lastModifiedUtc`, `policyId`, `retainUntil`, `wormState`, `versioning`, `replicationDestination`, and `sizeBytes`.

### 28.2. Steps

1. In the OSS Console, open the **exact sandbox bucket** and inspect current Storage Class, Versioning, Lifecycle, and Retention Policy states.
2. Scope a policy **strictly to prefix `lab-retention/logs/`** transitioning to IA at 30d, Archive at 90d, and expiring at 365d (hypothetical).
3. **Exclude** `invoices/` and `hold/`, documenting why.
4. For each synthetic object, compute `lastModified + 30/90/365 days` against asynchronous lifecycle scheduling.
5. If versioning is Enabled, trace **current expiration → delete marker** while previous versions await `NoncurrentVersionExpiration`.
6. If CRR is enabled, add a destination-bucket verification step so erasure isn't claimed from the source alone.
7. Review minimum storage durations and early-deletion charges for target storage classes.
8. Output a **preview manifest** of impacted objects with `approved=false`, `dryRun=true`—send zero delete API calls.

### 28.3. Mandatory Questions

- Why does `lab-retention/logs/*.json` fail to work as a wildcard filter as you might expect?
- If `app-01.json` is overwritten after 200 days, how does its current lifecycle clock reset?
- If `BucketWorm` locks until 2030 while lifecycle expiration hits in 2027, what happens?
- Why does `GET 404` on a versioned bucket fail to prove previous versions are gone?
- If an object spent 10 days in Cold Archive before deletion, what fee applies?

**The lab completes cleanly as a manifest/dry-run.** Testing real transitions requires a dedicated budgeted bucket, proper API versions, and account-owner consent—never lock WORM in labs since locked periods are irreversible.

## 29. Lab 3: Modeling Retention Decisions in Plain Java

**Objective:** write **side-effect-free** eligibility logic without calling Alibaba Cloud APIs, proving holds and retention gates run before emitting manifests.

Java 17 code:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RetentionDecision {
    public record Verdict(boolean eligible, String reason, Instant notBefore) {}

    public static Verdict evaluate(
            Instant now,
            Instant retentionStart,
            long retentionDays,
            boolean activeLegalHold) {

        Objects.requireNonNull(now);
        Objects.requireNonNull(retentionStart);
        if (retentionDays < 0) {
            throw new IllegalArgumentException("retentionDays must be non-negative");
        }
        Instant retentionDeadline =
                retentionStart.plus(Duration.ofDays(retentionDays));

        if (activeLegalHold) {
            return new Verdict(false, "LEGAL_HOLD", retentionDeadline);
        }
        if (now.isBefore(retentionDeadline)) {
            return new Verdict(false, "RETENTION_NOT_EXPIRED", retentionDeadline);
        }
        return new Verdict(true, "POLICY_ELIGIBLE_FOR_REVIEW", retentionDeadline);
    }
}
~~~

**Key insight:** `eligible=true` means **passing one simple time/hold gate**, **not** authorization to delete. Production checks must still verify jurisdiction, WORM locks, cloud copy inventories, dual approvals, identities, business dependencies, and policy versions. `Duration.ofDays` uses fixed 24-hour days; if policy mandates “7 calendar years,” use **calendar-year** arithmetic and legal leap-day rules rather than `7 * 365`.

### 29.1. Expected Test Cases

| Case | Retention Start | Days | `now` | Legal Hold | Verdict |
| --- | --- | ---: | --- | --- | --- |
| A | 2026-01-01 UTC | 30 | 2026-01-15 UTC | No | Not expired |
| B | 2026-01-01 UTC | 30 | 2026-02-01 UTC | No | Eligible for review |
| C | 2026-01-01 UTC | 30 | 2026-05-01 UTC | Yes | Legal hold blocks |
| D | 2026-01-01 UTC | 0 | 2026-01-01 UTC | No | Eligible; still requires approval |
| E | 2026-01-01 UTC | -1 | Any | No | Reject invalid policy |

**Warning:** WORM retention periods can outlast Java’s policy deadline; treat WORM as a mandatory downstream gate, never a bug to bypass.

## 30. Lab 4: RDS and Backup Retention – Synthetic Paper Drill

**Objective:** prove SQL deletion leaves backups/PITR intact using a **simulated timeline**—do not delete real RDS instances or backups.

### 30.1. Dataset

~~~text
RDS MySQL sandbox:
  customerId = demo-17
  row exists at 2026-10-01
  backup created at 2026-10-01 23:00
  row deleted with authorized SQL at 2026-10-10 12:00
  backup retention remains until 2026-10-31 (assumption)

Results:
  Active RDS query after delete → not found
  Restore of 2026-10-01 backup → row can reappear
~~~

### 30.2. Exercises

1. Build a table tracking `production deleted` / `read replicas applied` / `backup retained` / `backup expired`.
2. Contrast a **same-day restore** vs. **restoring from pre-10/10**; when is deletion replay required?
3. Explain why setting backup retention to 0 just to erase `demo-17` is forbidden.
4. When releasing an RDS instance, inspect **Backups for Deleted Instances** and `Latest`/`All`/`Do Not Retain` per disk type/version.
5. Design the test flow: **restored sandbox quarantine → apply deletion ledger → verify row absent → permit serving**.

**Pass criteria:** clearly separates active row deletion from backup retention until expiry without falsely claiming full physical destruction.

## 31. Lab 5: MaxCompute Lifecycle vs. Business-Date Policy

**Objective:** prove `LIFECYCLE N` keys off `LastModifiedTime`, not partition `ds`.

### 31.1. Model

~~~text
Table: events_ods, LIFECYCLE 90

Partition A: ds=20260101
  event date:     2026-01-01
  last modified:  2026-01-02

Partition B: ds=20260101 (after backfill)
  event date:     2026-01-01
  last modified:  2026-10-20

Rule: reclaim after 90 days of no modification.
~~~

Despite sharing `ds`, Partition B’s lifetime extends due to backfilling. Explain why a **policy deleting events >90 days past business date** cannot rely on `LastModifiedTime` lifecycles alone.

### 31.2. Design Tasks

1. Calculate when each partition becomes **eligible** for reclaim under `LastModifiedTime`.
2. Propose a **DataWorks governance job** selecting partitions by `ds`, checking legal holds/approvals, and logging a manifest pre-deletion.
3. Assess whether downstream DataWorks backfills could recreate dropped partitions, requiring a deletion ledger.
4. Track MaxCompute lifecycle reclaim events via ActionTrail/metadata as available, noting the **recovery window**.

**Note:** never execute `DROP TABLE`/`DROP PARTITION` in production for practice.

## 32. Lab 6: End-to-End Erasure Request Drill

**Objective:** produce an auditable evidence trail using **strictly synthetic data**, without running live cloud deletions.

### 32.1. Context

User `opaque-user-42` passed identity verification and is eligible for marketing-profile erasure; however, **their payment invoices carry mandatory retention**, and RDS backups stay within a 30-day recovery window.

### 32.2. Steps

1. Generate case ID, identity verification status, and data categories.
2. Discover copies from the data map: RDS profile, OSS avatars, OSS invoices, Tair cached profile, MaxCompute marketing mart, RDS backups, and SLS audit logs.
3. Assign per-target retention/hold verdicts: profile/marketing eligible; invoices **`DEFERRED_LEGAL_RETENTION`**; backups **`PENDING_BACKUP_EXPIRY`**.
4. Build a dry-run manifest and route to Data Owner and Privacy Owner for approval.
5. Simulate handlers on **synthetic data**; for versioned OSS objects, **enumerate all versions**, not just `HEAD`.
6. Record readbacks post-execution across active RDS, Tair, MaxCompute, OSS current/previous versions, and CRR destinations.
7. Schedule internal workflow reminders for backup expiry and invoice retention end—never auto-delete without fresh approval.
8. Assemble the evidence record: approvals, policy version, synthetic request IDs, verification outcomes, and pending dates.
9. Draft the requester notification per legal-approved wording without leaking internal infrastructure details.

### 32.3. Verification Table

| Target | Outcome | Auditable Statement |
| --- | --- | --- |
| RDS active profile | Verified absent | Absent from primary table by exact key |
| Tair cache | Invalidated | API no longer serves cached profile |
| OSS avatar current/versions | Verified after enumeration | Zero versions remain in checked buckets |
| OSS invoice WORM | Deferred | `retain-until` and policy ID recorded |
| MaxCompute marketing mart | Rebuilt/redacted | Queries return zero rows for subject |
| RDS backups | Pending expiry | Non-serving; restores must replay deletion ledger |
| SLS audits | Retained per policy | Contains zero raw PII; follows Logstore retention |
| Overall case | Closed with documented exceptions or pending | **Never** claims all copies destroyed |

**The lab succeeds by surfacing what cannot yet be deleted**, not by forcing every row green.

## 33. Retention and Deletion Acceptance Matrix

| ID | Test Case | Expected Outcome |
| --- | --- | --- |
| R01 | Dataset lacks owner or policy version | Blocked at deletion planning |
| R02 | Retention counts from order finalized yet OSS object uploaded later | Last-modified never replaces business date |
| R03 | Rule targets OSS prefix `logs/app-a/` | Does not match `logs/app-b/` |
| R04 | Rule prefix includes wildcard | Flagged in review since OSS prefix filters lack wildcards |
| R05 | 20-day-old data requiring 365-day retention | No premature expiration |
| R06 | 365-day-old data under active legal hold | Deferred; not deleted |
| R07 | Locked `BucketWorm` | Cannot shorten retention or delete protected versions |
| R08 | `ObjectWorm` unavailable in Region | Blocked from selection unless confirmed |
| R09 | Both `BucketWorm` and `ObjectWorm` configured on one bucket | Caught as mutually exclusive |
| R10 | Versioning Enabled, `DeleteObject` omits `versionId` | Current becomes delete marker; old versions survive |
| R11 | `GET` returns 404 yet `ListObjectVersions` shows old versions | Purge not claimed |
| R12 | Deleting a delete marker while old versions remain | Prevented due to data-resurrection risk |
| R13 | Current lifecycle inserts marker only | Noncurrent expiration verified separately |
| R14 | Source deleted while CRR destination still holds object | Incomplete until destination verified |
| R15 | Active WORM on destination | Deletion deferred per policy |
| R16 | IA object deleted before 30 days | Minimum-duration / early-deletion charge accounted |
| R17 | Cold object needed within 2 hours | RTO fails; storage tier picked on RTO, not just GB rate |
| R18 | RDS row deleted while earlier snapshot persists | Marked pending backup expiry + restore replay |
| R19 | RDS released with `Latest` backup policy | Audited under Backups for Deleted Instances and billing |
| R20 | Cloud Backup immutable vault active | Never attempts deleting vault/backups early |
| R21 | Backup chain with dependent incremental sets | Avoids deleting base backup breaking restore points |
| R22 | Old MaxCompute `ds` backfilled today | `LastModifiedTime` shifted; diverges from event date |
| R23 | MaxCompute partition reclaimed by lifecycle | Reclaim event, recovery window, and downstream impact logged |
| R24 | Tablestore TTL expired before async GC | Distinguishes unreadable from physically purged |
| R25 | Tablestore GSI/Search index lagging | Indexes/derived copies verified independently |
| R26 | Multi-subject SLS Logstore | Never shortens global Logstore TTL for one subject |
| R27 | DataWorks temporary OSS exports hold subject | Inventoried and cleaned up |
| R28 | Uninvalidated Tair cache | Case fails application-serving verification |
| R29 | External vendor hasn’t confirmed | Status remains `PENDING_VENDOR_ACK` |
| R30 | Unverified requester identity | Data deletion blocked |
| R31 | Legal hold arrives after plan approval | Caught by pre-execution recheck and paused |
| R32 | Deletion job retries after timeout | Zero duplicate/out-of-scope deletions beyond manifest |
| R33 | Actual match count far exceeds estimate | Auto-blocked pending fresh approval |
| R34 | Mis-scoped SQL `DELETE` threatens entire tenant | Guardrails block broad prefix/tenant deletes |
| R35 | Shared KMS CMK encrypts multiple datasets | Blocks scheduling key deletion for one subject |
| R36 | KMS key enters `Pending Deletion` outside change control | Alert triggered and dependencies audited |
| R37 | Backup restored from pre-erasure point | Deletion ledger replayed before serving |
| R38 | WORM audit evidence embeds raw PII | Caught as data-minimization violation |
| R39 | Target empty yet verification evidence missing | Remains `VERIFICATION_PENDING`; never auto-closed |
| R40 | Retention rule edited then Git-reverted | Never claims reverted config restores purged bytes |

**Acceptance evidence:** policy version, case ID, approval IDs, UTC timestamps, target resources/Regions, WORM/hold states, API/job request IDs, version listings, backup schedules, actual verification outcomes, pending reasons, billing impact, and exception lists—never just `status=SUCCESS` on an orchestrator job.

## 34. Troubleshooting: Diagnosing Lifecycle and Erasure Failures

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| OSS object hasn’t moved to IA after due days | Lifecycle rule not loaded yet, wrong tag/prefix scope, invalid transition path | Rule status, `lastModified`, tags, lifecycle docs |
| OSS object didn’t vanish right at 00:00 | Lifecycle is asynchronous | Check service execution schedule and effective dates |
| OSS `403 AccessDenied` listing versions | RAM lacks version-listing permissions | IAM scope, resource ARN, executor role |
| OSS `409 FileImmutable` | WORM retention still active | Policy ID, `retain-until`, legal holds |
| `HEAD 404` yet storage still bills | Delete markers and historical versions remain | `ListObjectVersions`, noncurrent bytes |
| CRR destination still holds data | Differing deletion replication rules, lag, or target WORM | Destination inventory, CRR policy |
| IA/Cold bill didn’t drop after deletion | Minimum-duration / early-deletion fees or leftover versions | Billing details, class transition dates |
| Object unreadable post-transition | Cold/Deep Cold requires restore first | Retrieval class, RTO, restore status |
| Deleted RDS row reappears post-restore | Snapshot predates deletion | Restore quarantine + deletion replay ledger |
| Released RDS still bills for backups | `Latest`/`All` post-release backup retention | Deleted Instance Backups, policy, owner |
| Cloud Backup vault refuses deletion | Immutable retention or active backup chain | Vault type, policy, chain dependencies |
| Old MaxCompute `ds` not reclaimed | Partition recently backfilled, updating `LastModifiedTime` | Partition metadata, DataWorks jobs |
| Tablestore rows unreadable yet storage bytes stay | TTL expired awaiting async GC | TTL/version config, async reclaim metrics |
| SLS logs won’t delete by customer ID | SLS lacks per-record delete | Logstore retention, privacy review |
| Deletion API succeeded yet app still shows data | Tair cache, read replica, index, BI extract | End-to-end read paths and lineage |
| Deletion workflow stuck | Hold review, pending approvals, retries, wrong Region | Case state, manifest, dead-letter queue |
| Actual target count mismatches estimate | Discovery missed versions/exports or filter too broad | Halt execution, re-verify scope |
| KMS decryption fails post-key-schedule | CMK in `Pending Deletion` | Key associations, owner approval, urgent security review |
| Audit trail unverifiable | Logs hold text only without request IDs/versions | Append evidence ledger and run independent readback |

### 34.1. Runbook When “Deleted” Data Reappears

1. Identify the **exact exposure path**: app API, RDS replica, Tair, old OSS version, Hologres/MaxCompute, BI cache, or partner system?
2. Log `case_id`, internal opaque ID, timestamp, trace ID, and environment—**never paste raw personal data into tickets**.
3. Restrict serving/access on the exposed copy per policy without destroying forensic evidence.
4. Inspect the deletion manifest: was that target included, what status did each step reach, and which version/Region was missed?
5. Check whether **backup restores, backfills, or CDC replays** resurrected the record from an older source.
6. Inspect **OSS delete markers**, previous versions, and CRR targets—never strip markers blindly if old versions could resurface.
7. Check legal holds/WORM: if legally held, set deferred status and lock down serving per Legal’s ruling.
8. If eligible for deletion, execute the **approved per-target handler** with bounded retries and readbacks—never tweak global bucket/DB retention rules.
9. Re-verify all read paths, log outcomes, and update the data map / deletion replay ledger.
10. If PII leaked, trigger the **security/privacy incident procedure** under policy and statutory notice rules.

### 34.2. Runbook When a Policy Accidentally Deletes Too Broadly

**Never execute further destructive actions trying to “fix” it.** Halt the offending pipeline/lifecycle rule if authorized; isolate jobs; capture config snapshots, ActionTrail events, and affected object/version lists; and evaluate valid restore sources. Once objects/partitions are permanently purged without valid backups, **recovery may be impossible**—never promise recovery without provider confirmation. Escalate to Data Owner, Legal, and SRE to assess both data loss and compliance fallout.

### 34.3. Runbook When WORM Blocks Deletion

`409 FileImmutable` often means **protection is working as designed**, not a bug to disable. Verify `BucketWorm`/`ObjectWorm`, `retain_until`, legal basis, policy version, and data class. Mark the case deferred, restrict serving where permitted, schedule post-retention review, and never try deleting KMS keys or using root to circumvent locks.

## 35. Operational Metrics and SLOs for Data Deletion

| KPI | Definition | Misinterpretation to Avoid |
| --- | --- | --- |
| Eligible-case time-to-complete | Approval to verified completion across eligible active/derived targets | Never count deferred WORM as technical failure |
| Overdue cases | Requests breaching statutory/policy SLA | Separate legal blocks / awaiting-vendor delays |
| Inventory coverage | Share of datasets with complete owner/policy/location records | Auto-lineage ≠ 100% discovery |
| Verified-target fraction | Verified targets / eligible targets | Does not imply all physical cloud replicas |
| Backup expiry backlog | Cases awaiting backup-chain expiry | Never drop backups breaching RPO just to improve KPIs |
| WORM conflict rate | Erasure requests hitting immutable objects | Use to guide better bucket segmentation |
| Restore replay success | Restore drills applying deletion ledger with zero resurrection | Must be tested, not merely documented |
| Policy drift | Resources diverging from approved retention configs | Needs alerting/auditing |
| Archived data restore p95 | Retrieval time from Cold/Deep Cold | Drives legal discovery RTO |
| Lifecycle cost per TB-month | Total storage/versions/retrieval/operations | Not just Standard/Deep Cold GB price |

**Quantitative targets** belong to Legal, Privacy, Security, and platform owners per statutes and contracts. Never set “100% physical byte purge in 1 hour” when WORM, backups, and asynchronous lifecycles make that impossible.

## 36. Case Study: Retail Platform Retaining Invoices 7 Years and Erasing Marketing Data

**Hypothetical scenario:** a retail enterprise balances three retention goals:

1. **Financial/invoice records** retained for years per a legal-reviewed retention register.
2. **Marketing and behavioral data** kept solely while purpose remains valid under approved policy.
3. **Operational backups** satisfying RPO/RTO without becoming permanent business archives.

Assets:

| Data | Source & Copies | Access Pattern |
| --- | --- | --- |
| Orders/transactions | RDS MySQL primary, replicas, backups/PITR | Transactional, recovery |
| Invoice PDFs | OSS evidence bucket, CRR destination | Rare audit / legal discovery |
| Customer profiles/avatars | RDS + versioned OSS + Tair cache | Active app personalization |
| Clickstream/campaign events | Tablestore + MaxCompute/Hologres | Analytics, short/medium retention |
| Security/audit logs | SLS + select OSS archive logs | Incident forensics, dedicated policy |
| Disaster recovery | RDS/OSS/Cloud Backup snapshots | RPO/RTO restoration |

### 36.1. Storage Tier Design

For **invoice PDFs**:

~~~text
Invoice finalized
   → OSS bucket by retention domain, encrypted, access-controlled
   → WORM retention locked to legally confirmed period
   → Lifecycle tiering through IA/Archive/Cold per retrieval SLA
   → Once hold-free and past retain-until:
       approved purge / version-aware cleanup / CRR verification
   → Deletion evidence retained per dedicated policy
~~~

For invoices, WORM **locks bytes immutably** through the mandatory period; lifecycles adjust storage classes only where supported without breaking retention. Never let apps set `retain-until` directly from untrusted HTTP input or try overriding locks with root credentials.

For **marketing clickstreams**:

~~~text
Event ingest → Tablestore raw with controlled TTL
             → DataWorks → MaxCompute DWD/DWS (lifecycle + policy clock)
             → Analytics aggregates stripped of unneeded PII
             → Approved delete after policy expiry
~~~

If Tablestore keeps 90 days while MaxCompute DWD backfills and retains 365 days, record that clearly in the data inventory—never assume Tablestore TTL clears analytics.

### 36.2. Erasure Request by Customer ID

Customer `opaque-user-42` closes their account. Legal decision:

- **Profile/avatar/marketing IDs** are eligible for deletion.
- **Invoices/order evidence** carry mandatory retention and must stay locked down.
- **Security incident logs** stay intact where preservation rules apply.
- **Backup snapshots** within a 30-day recovery window require deletion replay upon restore.

Workflow:

~~~mermaid
flowchart TB
    REQ["Verified erasure case"] --> SPLIT{"Data class"}
    SPLIT -->|Profile/marketing| ACTIVE["RDS profile + Tair + OSS avatar versions"]
    SPLIT -->|Derived analytics| DERIVED["Tablestore + MaxCompute + Hologres"]
    SPLIT -->|Invoice/evidence| WORM["OSS WORM retained, access restricted"]
    SPLIT -->|Backups| BACK["Retention schedule + restore replay ledger"]
    ACTIVE --> V["Independent verification"]
    DERIVED --> V
    WORM --> P["Deferred with retain-until"]
    BACK --> P
    V --> REPORT["Evidence report with partial/pending status"]
    P --> REPORT
~~~

### 36.3. Common Wrong Calls

| Decision | Wrong | Right |
| --- | --- | --- |
| Delete account from RDS | Claim all user data vanished | Handle derived copies and backups too |
| Destroy invoice | Try bypassing `BucketWorm` for erasure request | Retain during statutory window; restrict access |
| Delete OSS avatar | Single `DeleteObject` then close case | Enumerate all versions and CRR targets |
| Purge analytics | Drop entire multi-user DWS table | Rebuild/redact affected partitions with approval |
| Cut SLS retention | Shrink shared Logstore TTL for one user | Segregate data, stop PII ingest, manage per policy |
| Cut backups | Drop 30-day PITR just to “purge immediately” | Follow retention/DR policy + restore replay |
| Delete KMS key | Schedule deletion on shared CMK | Never crypto-erase shared keys |
| Archive evidence | Paste raw PII into tickets | Store minimal auditable manifests/evidence |

### 36.4. Acceptance Gate

Never mark a case `VERIFIED_COMPLETE` if:

- OSS previous versions or CRR targets remain outside documented retention exceptions.
- MaxCompute/Hologres queries or Tair still return erasable user data.
- The deletion replay ledger isn't wired into restore runbooks.
- Evidence lacks approvals, policy versions, request IDs, or readback outcomes.
- Active WORM/legal holds/pending backups go undocumented as exceptions.

Instead, report **“active in-scope data erased; mandatory retained records access-restricted until date X”**, using legal-approved phrasing.

### 36.5. Disaster Recovery Plan

Suppose 20 days post-erasure, primary RDS fails and DBAs restore a 25-day-old snapshot containing erased profiles. Recovery must:

1. Restore into a **quarantined network/environment**.
2. Reconcile deletion ledger entries from the snapshot timestamp up to present.
3. Replay approved deletions while honoring business-data retention exceptions.
4. Validate active RDS rows, cache rebuilds, CDC replays, and MaxCompute/Hologres outputs.
5. Open live endpoints only after data, privacy, QA, and owner sign-offs.

**This is part of realistic RTO.** Never skip privacy replay just to shave minutes off recovery.

## 37. Production Checklist: Design, Implementation, and Audit

### 37.1. Policy and Ownership

- [ ] Retention register approved by Data Owner, Legal/Privacy, and Security.
- [ ] Every dataset tracks **`policy_id`/version**, data class, Region, start trigger, expiry semantics, and owner.
- [ ] Lifecycle states track at least **active, archived, blocked/held, eligible, purging, verified, backup pending**.
- [ ] Periodic reviews triggered on law/contract/service updates—never hardcode sample durations from guides.
- [ ] Legal hold registry tracks owner/scope/expiry/approvals and blocks app-level overrides.
- [ ] Data inventory covers systems of record, replicas, backups, warehouses, logs, caches, exports, and vendors.

### 37.2. OSS and Object Storage

- [ ] Storage classes balance **RTO, retrieval fees, and minimum billable durations**, not just GB rates.
- [ ] Lifecycle prefix/tag/size scopes dry-run tested and free of unintended overlaps.
- [ ] **Last-modified clock vs. business-event clock** explicitly distinguished.
- [ ] Versioned buckets define current/noncurrent expirations and full version enumeration.
- [ ] Runbooks warn against careless delete-marker deletion resurrecting prior versions.
- [ ] `BucketWorm`/`ObjectWorm` selected per Region/edition support and mutual exclusivity.
- [ ] Locked retention never faces early deletion attempts; exceptions tracked cleanly.
- [ ] CRR/SRR destinations enforce explicit policies, residency, owners, versions, and verification.
- [ ] KMS key ownership, encryption scopes, and dependencies audited.

### 37.3. RDS, Backups, and Data Platforms

- [ ] RDS backups/PITR align with RPO/RTO and retention register.
- [ ] **Post-release backup** policies checked per RDS MySQL instance and disk type.
- [ ] Cloud Backup immutable vaults and backup-chain lifetimes inventoried.
- [ ] Restore drills incorporate **deletion replay** and privacy verification.
- [ ] MaxCompute lifecycles reconciled against business-date policies, accounting for backfills.
- [ ] Tablestore TTL/`maxVersions`/secondary-search indexes verified per data class.
- [ ] SLS Logstore retention matches policy without ingesting unneeded secrets/PII.
- [ ] DataWorks/Hologres/staging exports carry explicit deletion policies.
- [ ] ECS/NAS snapshots, local exports, and vendor copies accounted for.

### 37.4. Execution, Verification, and Governance

- [ ] Intake verifies subject identity and basis, blocking forged deletion requests.
- [ ] Legal holds and eligibility checked at **both planning and execution**.
- [ ] Dual approvals, scoped IAM roles, dry-run manifests, row caps, and change tickets enforced.
- [ ] Per-system handlers are idempotent with bounded retries and dead-letter queues.
- [ ] Independent readbacks verify current/previous versions, replicas, and downstream consumers.
- [ ] Evidence ledger logs minimal request IDs, case IDs, policy IDs, timestamps, and outcomes—zero raw PII.
- [ ] Deferred/pending cases actively tracked rather than closed prematurely.
- [ ] Alerts monitor policy drift, overdue cases, unexpected key deletions, and lifecycle errors.
- [ ] FinOps dashboards track versions, tiers, retrievals/restores, backups, and CRR.
- [ ] DR/restore workflows never re-expose previously erased data.

## 38. Common Mistakes

| Mistake | Consequence | Proper Fix |
| --- | --- | --- |
| “Deleted on API means all data is gone” | Backups, indexes, and CRR survive | Discovery + per-target verification |
| “Archiving equals deleting” | Data still resides intact | Separate archival from destruction |
| “Deep Cold is always cheapest” | High retrieval and early-deletion fees | Model TCO + RTO |
| “Lifecycles delete right at 00:00:00” | Asynchronous execution | Use buffers, monitoring, clear deadlines |
| “OSS lifecycle tracks invoice finalized date” | Counts from object metadata | Build business-date governance if required |
| “Prefix `*.json` acts as a wildcard” | Rule fails to match expected objects | Use literal prefixes/tags |
| “Versioning = complete deletion” | Noncurrent versions survive | Enumerate + expire prior versions |
| “`HEAD 404` proves purge” | Delete marker hides versions | Call `ListObjectVersions` |
| “Deleting markers is harmless cleanup” | Resurrects prior versions | Inspect version history first |
| “Enabling CRR always syncs deletes” | Rules, versioning, and WORM differ | Verify destination directly |
| “WORM removes need for backups” | Immutability does not replace PITR/restore | Pair WORM with backups/DR |
| “Root credentials can delete WORM” | Locked retention blocks everyone | Respect `retain-until` |
| “`ObjectWorm` exists in every Region/account” | Invitation-only / conditional feature | Check docs, Console, support |
| “Legal hold is just an app-toggled tag” | Lacks legal governance authority | Maintain formal legal hold registry/approvals |
| “One user erasure justifies cutting SLS Logstore TTL” | Destroys evidence for all other users | Isolate Logstores and review privacy rules |
| “RDS `DELETE` wipes backups too” | PITR restores deleted rows | Track backup expiry + restore replay |
| “Releasing RDS stops all backup bills” | `Latest`/`All` retained backups still bill | Audit Deleted Instance Backups |
| “Cloud Backup lets admins delete any vault anytime” | Immutability and backup chains block | Verify retention, chains, and owners |
| “MaxCompute `LIFECYCLE 90` means 90 days from `ds`” | Backfills reset clock | Distinguish `LastModifiedTime` |
| “Tablestore TTL physically deletes immediately” | Async GC deletion | Report unreadable vs. purged |
| “Cache TTL expiry erases system data” | Sources, backups, and analytics remain | Delete across full data map |
| “Deleting a shared KMS CMK forgets one user” | Destroys everyone else’s encrypted data | Run scoped per-target deletions |
| “`git revert` recovers purged objects” | Permanent deletes cannot revert | Enforce preflight, approvals, backups |
| “Audit proof must store the raw deleted record” | Creates a brand-new PII copy | Store minimal verifiable evidence |
| “Re-running DataWorks only restores needed data” | Backfills resurrect erased records | Apply deletion ledger / reconcile |

## 39. Self-Check Questions

**1. How do retention and archival differ?** Retention is the policy/duty to keep data for a period; archival merely moves cold data to cheaper storage tiers.

**2. Does deleting an object in a versioning-enabled OSS bucket with HTTP 200 prove purge?** No; deleting without `versionId` inserts a delete marker while prior versions stay intact.

**3. Is `HEAD 404` sufficient proof of erasure for a versioned OSS object?** No. Check noncurrent versions, delete markers, CRR targets, and retention locks.

**4. Why can deleting a delete marker re-expose an old file?** The underlying previous version becomes current again and becomes readable via normal key requests.

**5. Do OSS lifecycles fire at the exact minute an object hits 90 days?** No; OSS loads and runs lifecycle rules asynchronously on schedules.

**6. Which storage classes require restore before reading?** Cold Archive and Deep Cold Archive commonly require restore; Archive offers direct access or restore modes depending on features.

**7. How does IA/Archive/Cold minimum billable duration differ from legal retention?** One is a **billing rule**; the other is a **policy/legal duty**.

**8. Can a locked `BucketWorm` policy be deleted early?** No, by design; never try bypassing it.

**9. Can `BucketWorm` and `ObjectWorm` be enabled together on one bucket?** No. `ObjectWorm` also carries invitation-only/Region constraints in 2026 docs.

**10. Are legal hold and WORM the same thing?** No. Legal hold is a legal/governance decision; WORM is technical immutability enforcement.

**11. When an object hits lifecycle expiry while WORM remains active, what happens?** Deletion is blocked/deferred until the valid lock expires.

**12. Does cross-region replication guarantee source deletions delete destination copies?** Not automatically; behavior depends on replication rules, versioning, delete markers, and WORM.

**13. Why doesn’t deleting an RDS row erase backups?** Backups/PITR store historical snapshots/logs under independent retention schedules.

**14. When restoring a backup predating an erasure case, what must you do?** Restore in an isolated quarantine and replay the deletion ledger before opening traffic.

**15. Can a released RDS instance still hold backups and incur fees?** Yes. Certain cloud-disk RDS MySQL instances default to `Latest` post-release retention; check Backups for Deleted Instances.

**16. Can an admin delete a Cloud Backup immutable vault immediately?** No, while retention/immutability locks remain active.

**17. Does MaxCompute `LIFECYCLE 90` keep data 90 days past event date `ds`?** No; it tracks `LastModifiedTime` per table/partition, which backfills reset.

**18. Which timestamp governs Tablestore TTL?** The attribute’s version timestamp, not automatically the business event date.

**19. Does Tablestore TTL expiration mean physical bytes vanished instantly?** No; expired rows turn unreadable and await async background GC.

**20. Does SLS let you delete individual log records directly?** 2026 docs state no; logs expire by Logstore retention.

**21. Why avoid deleting a shared KMS CMK to erase one user’s data in a shared bucket?** It breaks decryption across all other users and workloads sharing that key.

**22. When is an erasure case legitimately complete?** When every **eligible** target passes verification and all pending/legal exceptions are transparently tracked under approved closeout definitions.

**23. Why define retention clocks from business events?** Services like OSS and MaxCompute track `last modified`, which diverges from contract/event dates.

**24. What happens if an OSS lifecycle deletes an object 10 days after it moved to Cold Archive?** Early-deletion fees apply for the unmet minimum storage period, subject also to WORM checks.

**25. Is an ActionTrail “deletion accepted” event proof all physical copies vanished?** No; perform per-target readbacks and disclose evidence boundaries.

**26. Why recheck legal holds immediately before executing deletion?** Holds or policies may update while a manifest awaits approval.

**27. What belongs in a deletion manifest?** Case ID, policy version, resource scope, owner, legal holds, expected impact, approvals, handlers/verification, and statuses.

**28. How does dual approval help?** Separates eligibility/scope validation from destructive execution, cutting human error and abuse risk.

**29. Why must deletion jobs be idempotent?** Timeouts and retries re-run jobs; retries must never widen scope or misreport completion.

**30. Why plan backup retention and privacy erasure together?** Backups preserve recovery history, yet privacy mandates preventing restored records from resurfacing live.

**31. Data vanished from the system of record yet Hologres still serves it—what broke?** Missing downstream erasure, mart rebuild, or cache invalidation in the inventory.

**32. When is an OSS WORM evidence ledger appropriate?** When tamper-resistant audit logs are needed with minimal non-PII metadata, never turning the ledger into a new PII store.

**33. What drives choosing Cold vs. Deep Cold Archive?** TCO, retrieval frequency, retrieval RTO, object sizes, minimum durations, Region support, and legal rules.

**34. Why avoid packing records from mixed retention classes into one huge object?** One held or deleted record forces retaining, purging, or rewriting the entire bundle.

**35. What should you do on encountering `FileImmutable`?** Inspect WORM/`retain-until` and legal holds; defer or follow approved procedures without bypassing.

**36. If backups still hold data for a pending erasure case, what is the proper status?** `PENDING_BACKUP_EXPIRY` or closed with explicit exceptions—never claim all copies destroyed.

**37. Can `git revert` on policy-as-code restore objects already purged by a lifecycle rule?** No; reverting configuration never recovers purged bytes.

**38. When long-term storage bills spike unexpectedly, what do you check first?** Previous versions, storage class transitions, early deletions/retrievals, retained backups of released instances, replication copies, and abandoned exports.

**39. Who must approve retention durations?** Data Owners and Legal/Privacy/Compliance owners per governance; engineers implement and verify rules.

**40. What belongs in an accurate “erasure complete” report?** Scope, checked systems, per-target outcomes, approved exceptions, backup expiry dates, timestamps, request IDs, and verification boundaries.

## 40. Official Alibaba Cloud Documentation

The links below align with Alibaba Cloud documentation updated in **2026**. Sample retention days in this lesson are synthetic. Before production execution, verify **Region, product edition, API version, data residency, WORM state, billing model, IAM permissions**, and applicable laws:

1. [OSS – Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53) – Standard/IA/Archive/Cold/Deep Cold, minimum billable durations, restore/retrieval.
2. [OSS – Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) – scope, actions, rule loading, and asynchronous scheduling; updated 2026-10-21.
3. [OSS – Lifecycle based on last modified time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time) – prefixes, tags, overlapping rules, noncurrent expiration.
4. [OSS – Lifecycle configuration elements](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-elements) – XML/API fields, transitions/expiration/versioning.
5. [OSS – Lifecycle and object version management](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) – current expiration and noncurrent version cleanup.
6. [OSS – Manage objects in a versioned bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – deleting by version ID, permanent deletion, and restore.
7. [OSS – Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker) – why markers return 404 and how deleting markers resurrects previous versions.
8. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) – Disabled/Enabled/Suspended and per-version billing.
9. [OSS – `BucketWorm` retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) – locks, `retain-until`, and immutable data; updated 2026-10-08.
10. [OSS – `ObjectWorm` retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm) – per-object retention, invitation-only/Region constraints; updated 2026-09-21.
11. [OSS – Replication troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting) – deletion propagation dependent on versioning/policies/WORM.
12. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – versioning, replication, and backup-like features.
13. [RDS MySQL – Full backups and log backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) – backup retention, PITR, and period settings.
14. [RDS MySQL – Backups of released instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) – `Latest`/`All`/`Do Not Retain`, billing; updated 2026-10-28.
15. [RDS MySQL – Release and unsubscribe](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/release-or-unsubscribe-from-an-instance) – recycle bin, post-release backups, and data retention.
16. [RDS MySQL – Long-term backup retention](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/retain-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-for-a-long-period-of-time) – long-term backup options.
17. [Cloud Backup – Manage backup vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) – vault policies, retention, backup chains, and immutability.
18. [Cloud Backup – Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) – WORM vaults/retention and irreversible lock behavior.
19. [MaxCompute – Lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/lifecycle) – table/partition `LastModifiedTime` and asynchronous reclaim.
20. [MaxCompute – Manage lifecycle](https://www.alibabacloud.com/help/en/maxcompute/lifecycle-management-operations) – table-level lifecycle, reclaim, and recycle window.
21. [Tablestore – Data versions and TTL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/data-versions-and-ttl) – attribute version timestamps, TTL, async deletion.
22. [Tablestore – TableOptions](https://www.alibabacloud.com/help/en/tablestore/developer-reference/tableoptions) – `time_to_live`, `max_versions`, version offset.
23. [SLS – How to delete logs](https://www.alibabacloud.com/help/en/sls/how-do-i-delete-logs) – retention-based deletion and limits on per-log deletion.
24. [SLS – Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore) – Logstore retention days and permanent storage.
25. [DataWorks – Data Map Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-map/) – metadata, lineage, ownership, and edition limits.
26. [KMS – Manage keys](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-keys-2) – deletion protection, scheduled deletion, key dependency risks.
27. [KMS – Key management FAQs](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq) – key deletion waiting periods and service-managed keys.
28. [OSS – Bucket overview](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-overview) – storage classes, redundancy, and constraints.

### Conclusion

**Long-term retention and policy-driven data deletion are not two buttons labeled “Archive” and “Delete.”** They form an auditable pipeline spanning **OSS versions, WORM, CRR, RDS/PITR, Cloud Backup, MaxCompute, Tablestore, SLS, caches, ETL exports, and third-party copies**. Begin with a **data inventory and business-aligned retention clock**, pick storage classes by **RTO/TCO**, lock records carrying preservation obligations, and execute erasure via **hold gate → dual approval → scoped dry-run → idempotent execution → independent verification → evidence**.

A sound architecture not only purges data past its mandate, but also **never deletes held data early**, **never destroys recoverability**, **never resurrects erased data from backups**, and **never claims completion beyond observed proof**.
