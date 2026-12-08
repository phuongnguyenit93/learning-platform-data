# Retention, WORM, and Protecting Data from Modification or Deletion

In a system using **Alibaba Cloud Object Storage Service (OSS)**, successfully saving an object does not mean it will stay intact throughout its legal or business retention period. A buggy program can overwrite a file, an operator can accidentally delete data, a lifecycle rule can expire too early, or a compromised account can call APIs to delete all objects. For **contracts, financial reports, electronic records, vouchers, audit logs, and tamper-resistant backups**, applications need retention policies and immutability stronger than standard IAM permissions.

Alibaba Cloud OSS supports **Write Once, Read Many (WORM)**: objects are written and can be read, while **protected data versions cannot be modified or deleted within the configured period**, even by the bucket owner once a compliance policy is active. In practice, this must work alongside **versioning, lifecycle, RAM/bucket policies, encryption, auditing, backups, and cost monitoring**. These mechanisms address different risks; no single toggle prevents every form of data loss.

This lesson belongs to the **Object Storage Service** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners deploy and operate Alibaba Cloud applications spanning accounts and RAM, VPC/ECS, OSS/databases, containers, serverless, events, monitoring, and cost optimization. The running scenario is an enterprise storing **contracts and transaction vouchers** in OSS that must lock finalized records for **365 days**, continue accepting new documents, and remain able to recover if an API inserts a *delete marker* that temporarily hides a file.

> **Operational warning:** enabling/locking WORM can create **irreversible** obligations and storage charges lasting until retention expires. WORM-changing operations here are described solely for training; never execute them on live buckets without approval from data owners, legal/compliance, and budget approvers. All bucket names, keys, and versions are synthetic examples.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **retention period**, **WORM**, **versioning**, **lifecycle expiration**, **replication**, and **backups** by what data-loss risks they mitigate.
2. Accurately explain **BucketWorm** (bucket-level protection) and **ObjectWorm** (per-object/version protection), including **ObjectWorm's invitation-only** status.
3. Describe the BucketWorm lifecycle **InProgress → Locked**, the 24-hour window, and the **extend-only, never shorten** constraint once locked.
4. Analyze how WORM interacts with versioning, same-key writes, delete markers, version IDs, and lifecycle.
5. Design RAM/bucket permissions, track activity via **ActionTrail**, verify restore readiness, and keep buckets private.
6. Plan document retention, budget for multiple versions, transition storage classes, and evaluate the impact of blocking early deletion.
7. Troubleshoot `409 FileImmutable`, `403 AccessDenied`, `404 Not Found`, and objects un-deletable after internal project timelines end.
8. Complete a **read-only policy analysis lab** without locking or deleting any live data.

## 2. Five Risks to Distinguish

| Risk | Consequence | Primary Control |
|---|---|---|
| User accidentally overwrites a contract | Signed content lost | Versioning, WORM on finalized versions |
| Operator/API deletes a file or version | Unrecoverable via standard GET | WORM, versioning, and backups |
| Compromised account calls `DeleteObject` | Can destroy history or hide objects | WORM blocking protected-version deletion, IAM, and auditing; inspect delete markers |
| App writes **wrong content on first upload** | Wrong data gets locked immutably | Pre-lock validation, manifest/hash checks, corrective workflows using additive revisions |
| Misconfiguration, Region outage, or lost read rights | Data unreachable despite still existing | Independent backups/DR, replicated copies, network and recovery procedures |

**WORM enforces immutability of stored bytes—it does not validate input accuracy.** A contract with the wrong signature date can still be locked immutably for 365 days. Design **approval workflows**, hash verification, version confirmation, and traceable addendum/correction policies.

## 3. Concepts: Retention, Immutable Objects, and Object Lock

A **retention period** is the window during which an object/version must be kept before deletion or modification is permitted under WORM rules. **WORM (Write Once, Read Many)** allows writing data and reading it repeatedly while blocking edits or deletions of protected content until retention ends.

OSS provides two distinct implementations:

- **Bucket-level retention policy (BucketWorm):** sets a **day-based** retention period applied uniformly across objects in the bucket. Locking bucket WORM enforces an immutable policy for covered data.
- **Object-level retention policy (ObjectWorm):** enabled on a versioned bucket, setting a **mode and `retain-until` date** per object version; new objects can inherit a default policy. Per guidance dated **September 21, 2026**, this feature is **available by invitation only**.

Never use the generic term "Object Lock" to assume OSS mirrors every feature of other clouds. Specifically, **OSS ObjectWorm currently supports only `COMPLIANCE`**, not **GOVERNANCE mode or legal hold** as seen in some other systems.

### What Does WORM Actually Protect?

Protection scope must be understood at the **object version** level rather than display path alone:

- On a bucket **without versioning**, overwriting or deleting a protected object is blocked.
- On a bucket **with versioning**, one key can hold multiple versions. WORM protects **the contents of each unexpired version**; uploading to the same key creates a **new version** without modifying the old one.
- A **delete marker** is a special versioning state and is **not protected by WORM**. Inserting a delete marker causes unversioned GETs to return `404` even though historical data versions remain intact and undeleted.

Thus, saying "WORM blocks every `DeleteObject` call" is **overstated** when versioning is on. What must be verified is that **protected data versions cannot be permanently deleted or altered during their retention window**.

## 4. Map of Layered Protections

~~~mermaid
flowchart TB
    APP["ECS / ACK / Function Compute App"] -->|"PUT / GET via TLS + STS"| OSS["Private OSS bucket"]
    IAM["RAM + bucket policy"] -. "API permissions" .-> OSS
    OSS --> VER["Versioning: retain version history"]
    OSS --> WORM["BucketWorm OR ObjectWorm"]
    OSS --> LIFE["Lifecycle: tiering, expire after permitted retention"]
    OSS --> AUDIT["ActionTrail management & data events"]
    OSS --> BACK["Backup/replication to independent admin boundary"]
    VER --> RESTORE["Recover from version ID"]
    WORM -. "Blocks editing/deleting protected data" .-> VER
    LIFE -. "Cannot expire versions still under retention" .-> WORM
~~~

| Mechanism | Prevents Overwrite | Prevents Permanent Delete | Recovers Old Content | Limited By |
|---|---|---|---|---|
| **RAM/bucket policy** | Restricts ops by permission | Restricts ops by permission | Does not auto-retain versions | Policy admins can alter policies |
| **Versioning** | Keeps old copy on same-key upload | Does not stop authorized **version ID** deletes | Yes, while version remains | Lifecycle, `DeleteObjectVersion`, and permissions |
| **BucketWorm Locked** | Protects in-retention revisions | Yes, for protected data versions | When paired with versioning | Bucket scope and locked duration |
| **ObjectWorm COMPLIANCE** | Protects each version assigned retention | Yes, until `retain-until` | Paired with versioning | Invitation-only availability and applied policy |
| **Lifecycle** | No | Can auto-delete on schedule | Does not back up | Must not conflict with retention |
| **Replication** | Creates replicas per rule | Depends on target policy | Depends on target versioning/retention | Sync lag or delete propagation |
| **Independent backup** | Preserves point-in-time copies | Separate retention/immutability | Yes, once backed up & restore-tested | RPO, RTO, retention, isolated permissions |

**Guiding rule:** use **versioning** for revision history; use **WORM** to **block premature edits/deletions**; use **independent backups/replication** against disasters and credential loss; and use **IAM/auditing** to prevent mistakes upfront and trace actors.

## 5. BucketWorm: Bucket-Wide Scope and Day-Based Retention

### 5.1. Prerequisites Before Enabling

For BucketWorm per OSS guidance updated **October 8, 2026**:

- A compatible OSS bucket; **BucketWorm and ObjectWorm are mutually exclusive** on the same bucket.
- Never enable BucketWorm alongside **OSS-HDFS** on one bucket.
- Versioning state must satisfy product rules. Current guidance supports **Enabled or Disabled** at setup; avoid starting in `Suspended` and verify in the Console.
- Operator holds required WORM permissions and formal approval for the duration.
- Inventory current objects, owners, lifecycles, and budget to sustain retention storage fees.

**Important update:** some older 2026 SDK/CLI pages still state BucketWorm cannot coexist with versioning. **October 8, 2026 BucketWorm docs explicitly describe combining both features** along with versioning-transition limits. Always trust current specs for your **exact bucket, Region, and API**, rather than copying outdated assumptions from old SDK pages.

### 5.2. `InProgress` and `Locked` States

~~~mermaid
stateDiagram-v2
    [*] --> InProgress: Create policy (e.g., 365 days)
    InProgress --> Locked: Lock within 24 hours
    InProgress --> Expired: 24 hours elapse unlocked
    InProgress --> Cancelled: Cancel while unlocked, if authorized
    Locked --> Locked: Extend retention only
    Expired --> [*]
    Cancelled --> [*]
~~~

**`InProgress`** starts upon policy creation and lasts **24 hours**. Data is protected during this window, yet the bucket owner or authorized admin can still **cancel the policy before locking**. If not locked within 24 hours, the policy expires.

**`Locked`** follows a successful lock operation. You can never **cancel the policy or shorten its duration**; you can only **extend** it. Attempts to edit or delete protected data typically return **`409 FileImmutable`**.

**Critical distinction:** "clicked Create Policy" is not "successfully Locked." For compliance, verify **`Locked` state** in the Console or API and preserve audit evidence.

### 5.3. How Long Does Retention Last?

BucketWorm sets a **Retention Period** in days—from **1 to 25,550 days** per current docs. Each object is retained for that duration relative to the last modified time used by the service's policy model.

For instance, with 30 days configured, an unmodified object uploaded on day T is retained roughly until **T + 30 days**. For objects created **before WORM was enabled**, check their upload/modification timestamps; **never assume existing objects automatically get 30 fresh days starting when WORM turns on**.

Use OSS timestamps and WORM query responses to evaluate real cases. Never compute exact-to-the-second expirations in **local timezones** when the service evaluates UTC timestamps and retention days.

### 5.4. Behavior After Locking

| Operation | On Unexpired Object |
|---|---|
| `GetObject` / read object | Allowed if IAM/bucket policy permits |
| `PutObject` with new key | Allowed per policies and quotas |
| Overwrite protected object when **versioning Disabled** | Blocked |
| Upload same key when **versioning Enabled** | Creates new version; old version stays untouched |
| **Permanently delete** protected version | Blocked |
| Unversioned `DeleteObject` when versioning Enabled | Can insert a **delete marker**, temporarily hiding the key |
| Delete entire bucket holding unexpired versions | Disallowed |
| Shorten retention or cancel Locked policy | Disallowed |
| **Extend** retention | Allowed per permissions and product rules |
| Lifecycle transition to another storage class | Allowed under conditions; preserves immutability |
| Lifecycle expiration targeting protected version | Cannot delete before retention expires |

Treat `409 FileImmutable` solely as proof that **one action was blocked**, never as proof that full backups/DR work. Isolate all live write/delete tests inside an **approved lab bucket**.

## 6. ObjectWorm: Per-Object/Version Policies

**ObjectWorm** provides **object-level retention** introduced in 2026. Per OSS guidance dated **September 21, 2026**, the feature is **invitation-only**: if absent from the Console or rejected by API, contact support to verify eligibility.

### 6.1. Non-Negotiable Constraints

- Bucket must have **versioning enabled** before enabling ObjectWorm.
- **No BucketWorm** on the same bucket.
- Once enabled, ObjectWorm **cannot be disabled**, and versioning cannot be turned off per rules.
- Currently supported mode is **`COMPLIANCE`**.
- Retention uses **`RetainUntilDate`** per object version in **ISO 8601 UTC** for API calls.
- ObjectWorm supports a **default retention policy** for **new** objects, or **Not Set** (leaving new objects unprotected unless set individually).

**Warning:** turning on ObjectWorm with **Not Set** and skipping per-object retention **does not make objects immutable**. Always verify the actual retention attached to each version.

### 6.2. Default Retention and Overrides

Suppose a bucket retains standard transaction records for 365 days by default while individual legal contracts require 7 years:

| Object | Rule | Meaning |
|---|---|---|
| `invoices/2026/INV-001.pdf` | Default `COMPLIANCE` 365 days | Protected by default policy for new objects |
| `contracts/2026/CT-001.pdf` | Explicit 7-year `RetainUntilDate` | Per-version policy takes precedence |
| `tmp/import-staging.txt` | If default is `Not Set` and none set | May **lack** WORM protection |
| Old versions uploaded prior to enabling ObjectWorm | Must be configured explicitly if needed | New defaults don't retroactively cover all prior versions |

Once **`RetainUntilDate`** takes effect under `COMPLIANCE`, it can only be **extended**, never shortened. That protects vital records and explains why you must never set multi-decade policies before completing legal review.

### 6.3. Comparing BucketWorm and ObjectWorm

| Feature | BucketWorm | ObjectWorm |
|---|---|---|
| Scope | Every object in the bucket | Per object version; optional default for new objects |
| Duration | Relative days from object timestamp | Absolute `RetainUntilDate`, second-level precision |
| Versioning | Disabled or Enabled per latest guidance | **Must be Enabled** |
| Coexists with the other mode | No | No |
| Availability | Per OSS BucketWorm support | **Invitation-only** as of 09/2026 docs |
| Mode | Bucket-level WORM compliance policy | Only `COMPLIANCE` currently supported |
| Lock/workflow | Create `InProgress`, **Lock within 24 hours** | Enablement irreversible; set bucket default / per-object policy |
| Best fit | Repositories with uniform retention | Repositories needing mixed retention horizons |

**If ObjectWorm is not enabled on your account:** never dump records with differing legal retention into one fixed-retention bucket blindly. Split into **multiple BucketWorm buckets by retention tier**, or plan around official feature onboarding. Never fake WORM with IAM Denies and call it compliance immutability.

### 6.4. Sample XML/API to Understand Object Policy

Illustrative **request body snippet—do not execute** in this lesson:

~~~xml
<Retention>
  <Mode>COMPLIANCE</Mode>
  <RetainUntilDate>2028-12-31T00:00:00.000Z</RetainUntilDate>
</Retention>
~~~

`PutObjectRetention` requires an ObjectWorm-enabled bucket and `oss:PutObjectRetention`. To target a **specific version**, pass its **`versionId`**; omitting `versionId` applies to the current version.

**Never use this XML in production without legal review.** `2028-12-31` is synthetic sample data, not a recommended retention date.

### 6.5. Behaviors to Know

- With ObjectWorm on, **new objects** inherit the default retention if configured.
- **Object-specific retention** overrides the default; under `COMPLIANCE`, existing end dates cannot be shortened.
- **Delete markers are not protected**; they can still be inserted or removed without erasing unexpired data versions.
- Multipart upload **parts** are not protected by ObjectWorm; only committed object versions receive retention.
- Per current docs, **Append Object is unsupported on buckets with default object-level retention**, and modifying Object ACLs on retained versions has restrictions.
- **Replication does not copy ObjectWorm settings** to destination buckets. Configure destination retention **independently**.

## 7. Versioning: Revision History Is Not Immutability

### 7.1. Three Versioning States

| State | Writing Same Object Key | Unversioned Delete |
|---|---|---|
| **Disabled** | Replaces old object (unless blocked by WORM) | Erases content, no automatic history |
| **Enabled** | Creates **new `versionId`**, keeps prior version | Inserts **delete marker**, keeps prior versions |
| **Suspended** | `null` version semantics differ; may replace `null` version | May insert `null` marker affecting `null` version |

With versioning Enabled, accidental overwrites are preserved; yet a caller holding `oss:DeleteObjectVersion` without WORM **can still permanently delete specific versions**. Versioning alone is therefore insufficient for compliance immutability.

### 7.2. Upload and Delete-Marker Timeline

~~~mermaid
sequenceDiagram
  participant A as Client A
  participant OSS as OSS with Versioning + WORM
  participant B as Client B
  A->>OSS: PUT contracts/C-101.pdf (content A)
  OSS-->>A: Version v1, retained
  A->>OSS: PUT same key (content B)
  OSS-->>A: New version v2, v1 still retained
  B->>OSS: DELETE key without versionId
  OSS-->>B: Delete marker v3
  B->>OSS: GET key without versionId
  OSS-->>B: 404 because v3 is a marker
  B->>OSS: GET key with versionId=v1
  OSS-->>B: Content A if authorized
~~~

The diagram uses short IDs `v1`/`v2`/`v3` for readability; real OSS version IDs differ.

**Crucial anti-ransomware lesson:** WORM preserves **`v1`/`v2`**, yet unversioned `DELETE` inserts markers that make apps treat files as missing. Operations must maintain a workflow of **`ListObjectVersions` → identify valid version → copy selected version as a new revision or handle markers per policy**.

Never strip delete markers automatically across the board: sometimes a marker represents a **legitimate logical deletion**. Recoveries require tickets, provenance checks, and auditing.

### 7.3. How to Recover a Version

1. Verify exact **bucket, object key, version ID, and WORM state**.
2. List **historical versions** and **delete markers** in the OSS Console.
3. Confirm the right version via metadata, hashes/manifests, and data-owner sign-off.
4. Prefer **copying the old version into a new current version** when business rules allow; this preserves history without deleting versions.
5. Only delete a delete marker after impact review and proper authorization; **`DeleteObjectVersion` is destructive**.
6. Verify GET by key/version, app permissions, and close the change ticket.

**Note:** restoring by copy creates a **new version**, which itself inherits active WORM protection and consumes additional storage.

## 8. Lifecycle, WORM, and Cold Storage

**OSS Lifecycle** transitions objects to cheaper classes or expires objects/previous versions by age. Combined with WORM, separate:

- **Transition:** changes storage class while preserving data immutability.
- **Expiration/delete:** deletes data—**cannot override WORM retention** on protected versions.

### 8.1. Example 365-Day Retention Plan

A team retains invoices for 365 days, reading them mainly in the first 30 days:

| Phase | Planned Policy | Verification |
|---|---|---|
| Day 0 | Upload object, verify hash/metadata | Version ID recorded, right owner & classification |
| Days 0–30 | OSS Standard, WORM active | Protected version cannot be overwritten/deleted |
| Days 31–365 | Transition to infrequent tier via lifecycle | Supported tier, acceptable retrieval fees/times |
| Past Day 365 | Retention expires **per version**; may not auto-delete yet | Requires explicit expiration policy and zero legal holds |
| Post-approval purge | Lifecycle or controlled deletion | Auditing, version lists, compliance sign-off |

**Retention expiry ≠ automatic deletion.** WORM expiration simply lifts the immutability lock so policies/permissions may delete; automatic deletion requires a matching lifecycle rule and zero other holds.

### 8.2. Versioning Growth

Suppose an 8 MiB contract is uploaded 12 times to the same key in one month. With versioning Enabled retaining all revisions, OSS stores roughly **12 × 8 MiB = 96 MiB**, before metadata or class billing floors. WORM locks every version until retention ends, preventing lifecycle from pruning redundant copies early.

Across **1 million contracts**, repeated API overwrites can explode GB-month bills. Mitigations:

- Use **immutable keys** embedding contract ID + business revision, avoiding pointless overwrites.
- Land only **approved finalized revisions** in the WORM bucket; keep staging/drafts elsewhere.
- Under ObjectWorm, distinguish default retention from targeted retention.
- Use lifecycle **transitions** to colder tiers—never expect expiration to bypass WORM.
- Track **current and noncurrent versions**, delete markers, and multipart parts.

### 8.3. Archive and Restoration

Objects transitioned to Archive/Cold Archive may need **restoring** before reads, depending on class and mode. If auditors require fetching contracts within **5 minutes**, never pick a slow-restore class merely for low GB-month rates.

**WORM does not guarantee read RTO**, only immutability. Always evaluate storage class, restore latency, retrieval fees, minimum durations, and business SLAs together.

## 9. Architecture Design: Stage, Approve, Lock

To avoid locking bad uploads, separate **working data** from the **compliance archive**:

~~~mermaid
flowchart LR
  U["Client/ERP"] --> ST["OSS staging bucket: private"]
  ST --> V["Scan malware, schema, hash, business checks"]
  V --> AP{"Approved?"}
  AP -->|"No"| RE["Reject / revise in staging"]
  AP -->|"Yes"| CP["Copy/PUT immutable key to OSS archive"]
  CP --> W["Archive bucket: versioning + WORM"]
  W --> READ["Authorized audit / download"]
  W -. "Events/actions" .-> A["ActionTrail/SLS"]
  W -. "Backup copy with independent retention" .-> DR["DR / secondary archive"]
~~~

### Pipeline Control Layers

1. **Staging bucket:** private, holds raw uploads for malware scanning, validation, and metadata checks; no long-term lock on unvetted files.
2. **Application approval:** captures business ID, approver, timestamp, hash, approval status, and audit event.
3. **Final Copy/PUT:** writes an immutable key like `contracts/2026/C-101/rev-0001.pdf`, persisting version ID/ETag and verification manifest.
4. **WORM archive bucket:** properly configured and locked retention; only an authorized promotion role writes approved files.
5. **Read-only consumers:** RAM role scoped to `GetObject`/List, with zero delete or policy rights.
6. **Backup/secondary copy:** independent retention and permissions at target, with verified restore readability.
7. **Auditing:** records request IDs, version IDs, policy state, actors, and approvals; verified periodically.

**Never treat ETag as a universal content hash** for multipart or specially encrypted objects. For integrity proof, maintain **application-computed SHA-256 in a protected separate manifest**, downloading exact versions to verify when auditing.

## 10. Console Setup Workflow for BucketWorm

This is a **descriptive runbook**, not actions to run inside this lesson. Before live execution, secure formal approval for duration, target datasets, and budget.

### Step A — Pre-Checks

Record:

| Field | Value to Confirm |
|---|---|
| Account/Region | Owner, OSS Region, data residency |
| Bucket | Dedicated bucket for uniform retention class |
| OSS-HDFS | Disabled if using BucketWorm |
| Versioning | Disabled or Enabled per design; no conflicting state |
| WORM type | BucketWorm; no ObjectWorm on same bucket |
| Retention | E.g., **365 days** approved by legal |
| Existing data | Inventory, object count, last modified, version list |
| Lifecycle | Transitions/expirations do not conflict with WORM |
| Budget | Funds sufficient for full retention including versions |
| IAM roles | Creators, lockers, readers, and auditors separated |
| Test plan | Never run first lock tests on a production bucket |

### Step B — Create Policy

In **OSS Console → Buckets → bucket → Content Security → Bucket-level Retention Policy → Create Policy**, enter the approved days. Policy enters **`InProgress`** and protects objects for up to 24 hours before locking.

Record **`WormId`**, UTC timestamp, and creator identity. Verify settings via **read-only queries**.

### Step C — Two-Person Verification Before Locking

At least one operator and one data/compliance owner verify:

- Exact **bucket ID/account/Region** and data classification.
- **Retention is neither too long** nor too short for mandates.
- Scheduled update/delete jobs won't break once Locked.
- Lifecycle, versioning, replication, RAM, and backup policies align.
- Long-term budget approved.

### Step D — Lock Within 24 Hours

Once approved, execute **Lock** on the policy. **This step is irreversible**: retention cannot be shortened or canceled once Locked.

Capture evidence of **`state=Locked`** and retention days. Never confuse **Extend** with freely editable policies.

### Step E — Post-Lock Monitoring

Confirm authorized uploads and reads continue working, while testing write/delete blocks only against an **isolated approved lab dataset**. Monitor `409 FileImmutable`, failing jobs, new versions, delete markers, noncurrent capacity, and storage spend.

## 11. APIs, `ossutil`, and Required Permissions

### 11.1. WORM Permissions and Least Privilege

| Action | Relevant RAM Action | Risk |
|---|---|---|
| Create BucketWorm | `oss:InitiateBucketWorm` | Affects entire bucket |
| Lock BucketWorm | `oss:CompleteBucketWorm` | **Cannot cancel or shorten** |
| Extend BucketWorm | `oss:ExtendBucketWorm` | Increases storage obligation and spend |
| Query BucketWorm | `oss:GetBucketWorm` | Read-only |
| Cancel `InProgress` while eligible | `oss:AbortBucketWorm` | Works only before Lock/expiry |
| Enable ObjectWorm | `oss:PutBucketObjectWormConfiguration` | **Cannot disable feature** |
| Set object retention | `oss:PutObjectRetention` | Cannot shorten `COMPLIANCE` |
| Read/delete objects | `oss:GetObject`, `oss:DeleteObject`, `oss:DeleteObjectVersion` | Must separate by role |

**Separate `oss:CompleteBucketWorm` holders from everyday upload applications.** Never grant ECS/ACK workers rights to create, cancel, or extend policies or delete versions. Compute workloads should hold only narrow prefix-write or read-only rights via RAM roles + STS rather than static AccessKeys.

### 11.2. Read-Only Queries with `ossutil` 2.x

Illustrative commands for an **existing authorized lab bucket** with read rights—queries only, zero mutations:

~~~bash
# Substitute your authorized lab bucket name; never put keys in commands.
ossutil api get-bucket-worm \
  --bucket compliance-archive-example \
  --output-format json

# Inspect bucket versioning state.
ossutil api get-bucket-versioning \
  --bucket compliance-archive-example \
  --output-format json

# List object versions (read-only) under an authorized prefix.
ossutil api list-object-versions \
  --bucket compliance-archive-example \
  --prefix contracts/2026/ \
  --max-keys 100
~~~

If the CLI fails due to missing permissions or absent policy, check **error code and `RequestId`**. `GetBucketWorm` won't show Locked if no policy exists. CLI flags differ between **`ossutil` 1.x and 2.x**; this lesson uses **`ossutil` 2.x**—check `ossutil api ... --help` for your installed version.

### 11.3. Creation/Lock APIs for Reading Comprehension (Do Not Run)

Per OSS docs, BucketWorm uses **`InitiateBucketWorm` → `CompleteBucketWorm` → `GetBucketWorm`**, and post-Lock **`ExtendBucketWorm`**. Listed strictly for classification:

~~~text
FOR READING ONLY - DO NOT EXECUTE IN LAB

InitiateBucketWorm: create retention policy (InProgress)
CompleteBucketWorm: transition to Locked, irreversible
GetBucketWorm: read status and retention
ExtendBucketWorm: extend retention once Locked
AbortBucketWorm: cancel only while unlocked and eligible

PutBucketObjectWormConfiguration: enable ObjectWorm (irreversible)
PutObjectRetention: set COMPLIANCE RetainUntilDate per version
~~~

In production automation, require separate two-stage approval, log policy IDs, and **never run `CompleteBucketWorm` or `PutBucketObjectWormConfiguration` as an automatic side effect of ordinary deploy scripts**.

## 12. RAM and Bucket Policies: Why Don't They Replace WORM?

**RAM policies and OSS bucket policies** stop a role from calling `DeleteObject` or `PutObject`. That is **access control**, not admin-independent immutability. An admin with policy-edit rights can loosen rules, whereas WORM compliance still blocks deleting protected versions until retention ends.

### 12.1. Sample Deny Logic for Document-Reading Apps

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject",
        "oss:DeleteObjectVersion"
      ],
      "Resource": [
        "acs:oss:*:*:compliance-archive-example/*"
      ]
    }
  ]
}
~~~

This **RAM policy example** **explicitly denies deletion** across objects in the named bucket. It does not grant GET rights; apps still need appropriate `Allow` statements elsewhere, and not every role receives this policy.

**Never call this Deny pattern "WORM."** If someone detaches or alters the policy, deletion rights change. Enforce least privilege alongside true WORM when immutability is mandated.

### 12.2. Private Buckets, TLS, SSE, and KMS

- Keep compliance buckets **private** by default.
- Enforce **HTTPS** for OSS SDK/API calls; restrict public endpoints via network/policy controls.
- Enable **server-side encryption** (SSE-OSS or SSE-KMS as appropriate) with governed KMS keys.
- Protect **decrypt/read rights** separately from retention rights; WORM does not guarantee encryption keys stay usable.
- For contract apps, enforce user authorization and short-lived signed URLs for downloads.
- Limit cross-account access and unnecessary signed URLs; keep links/tokens out of logs.

**Risk of "undeletable yet unreadable":** disabling a KMS key or losing decrypt permissions leaves WORM objects physically intact yet unreadable by apps. Manage key recovery independently of retention.

## 13. ActionTrail, SLS, and Audit Evidence

### 13.1. Two Event Categories

**ActionTrail** captures Alibaba Cloud control-plane operations (**management events**) like bucket/policy changes where supported. **Data events** record OSS object-level calls like `PutObject`, `GetObject`, `CopyObject`, `DeleteObject`, and `ListObjectVersions` per supported catalogs.

**Crucial fact:** ActionTrail retains **management events for 90 days by default**, while **OSS data events are not collected automatically**. To prove who modified/deleted objects, you must **create a trail enabling data events and deliver them to Simple Log Service (SLS) or OSS** per docs, budgeting for storage and query fees.

### 13.2. Protect Audit Trails Too

Never write audit logs into a bucket where the business application holds delete or overwrite rights. Recommended layout:

~~~mermaid
flowchart LR
  APP["ECS/ACK workload"] --> OSS["WORM document bucket"]
  OSS -. "OSS data events" .-> AT["ActionTrail trail"]
  ADM["Policy admin"] -. "Management events" .-> AT
  AT --> SLS["SLS Logstore with restricted reads"]
  AT --> AR["Audit archive bucket with suited retention"]
  SLS --> ALERT["Alert on policy edits, delete attempts"]
~~~

For ObjectWorm, current docs warn against casually routing **log shipping** into buckets with long default retention, because locked log files **cannot be pruned automatically**, driving up bills. Keep long-term audit logs in **dedicated buckets with approved retention and lifecycles** rather than locking every log stream blindly.

### 13.3. Minimum Evidence for a Compliance Record

| Evidence | Purpose |
|---|---|
| Bucket, account, Region | Pinpoints data origin |
| Object key + version ID | Proves the exact preserved revision |
| App SHA-256 / manifest | Proves content integrity |
| Retention type/state/period or `RetainUntilDate` | Proves policy coverage |
| UTC upload/approval timestamps | Baseline for retention math |
| Principal and `RequestId` | Traces operation actor |
| ActionTrail management/data event | Proves who called which API and when |
| Restore/verification report | Proves data remains readable/recoverable |

A screenshot showing "Locked" is necessary yet **insufficient** unless the organization also proves target objects actually reside in that bucket under active retention.

## 14. Replication, DR, and Data Durability

### 14.1. Replication Does Not Auto-Carry WORM Policies

In **cross-region replication (CRR)** or same-region replication (SRR), permissions and version handling depend on rule settings. 2026 OSS docs emphasize:

- Source and destination buckets manage **WORM policies independently**.
- For **ObjectWorm**, replication **does not copy ObjectWorm retention settings** to the destination bucket—configure target retention separately.
- With BucketWorm + versioning, versions replicate per rule, yet destination enforces its own policy; **source version deletes will not erase destination replicas** while destination retention still protects them.
- Replication introduces lag and conditions—it is not a **point-in-time recovery backup**.

A destination bucket **without WORM** can break compliance expectations even though objects replicated to a second Region.

### 14.2. When Separate Backups Are Still Needed

WORM stops **deleting/editing protected versions**, yet you still need:

- Copies in **another account/Region** if DR mandates it.
- Isolated KMS keys, admin roles, read roles, and networks.
- Tested restores validating **RTO/RPO**.
- **Manifests/version IDs** stored in a controlled system.
- Procedures addressing **delete markers** hiding objects while older versions persist.
- Recovery paths if a buggy source uploader writes corrupt files before locking.

**High durability does not replace backups.** Process errors, app bugs, ransomware, and accidental deletions are not solved by replication alone.

## 15. Retention Cost: More Versions Mean Higher Bills

### 15.1. Cost Elements to Include

| Cost Category | What Drives It |
|---|---|
| **OSS Storage (GB-month)** | Both current and **noncurrent versions** occupy capacity |
| **WORM retention** | Blocking early deletion extends **GB-month and version storage** charges |
| **Storage class** | Standard/IA/Archive/Cold Archive differ in storage rates, minimums, and retrieval |
| **Requests** | PUT/GET/LIST, `ListObjectVersions`, `CopyObject`, restores, lifecycle ops |
| **Data transfer** | Internet egress, cross-region traffic, or related paths |
| **Replication** | Replica storage, requests, and transfer fees |
| **Audit/backups** | ActionTrail delivery, SLS ingest/storage/indexing, OSS log archives, Cloud Backup |
| **Security** | KMS operations/keys, encryption, and related services |

**Never assume "WORM is free" means zero extra cost.** Even if the policy toggle itself carries no fee, preventing early deletion directly extends **GB-month and multi-version storage charges**. Check current pricing for your account/Region.

### 15.2. 365-Day Estimation Example

Assumptions:

- **100 GiB** of new documents monthly.
- Each document written once.
- **365-day** retention.
- No pre-existing data, no tier transitions, excluding replication/backups.

After 12 months, roughly **1,200 GiB** accumulates (approximate, ignoring exact calendar day counts). Throughout the year, billing tracks **cumulative stored capacity each month**, not a flat **100 GiB**.

| End of Month | Estimated Stored Footprint |
|---|---:|
| 1 | 100 GiB |
| 3 | 300 GiB |
| 6 | 600 GiB |
| 9 | 900 GiB |
| 12 | 1,200 GiB |

If a buggy app writes **three versions** per document instead of one, actual storage triples. With WORM locking all versions, lifecycle cannot prune the extra revisions early.

### 15.3. TCO Formula

\[
C_{\mathrm{total}} \approx
\sum_t \left(G_{\mathrm{stored},t}\times P_{\mathrm{storage},t}\right)
+ C_{\mathrm{requests}}
+ C_{\mathrm{retrieval}}
+ C_{\mathrm{transfer}}
+ C_{\mathrm{replication}}
+ C_{\mathrm{audit}}
+ C_{\mathrm{backup}}
\]

Here `G_stored,t` covers all object versions retained at time `t`, and `P_storage,t` reflects the **class, Region, and billing cycle**. Never apply one fixed rate across all classes or accounts.

### 15.4. Cutting Costs While Staying Compliant

- **Classify before uploading:** keep drafts and temp files out of long-term WORM buckets.
- **Immutable keys per revision:** eliminate pointless duplicate writes.
- **Lifecycle transitions** to colder tiers for rarely read objects while keeping retention intact.
- **Match retention to law and contracts:** avoid arbitrary "20 years just in case" when 3 years suffices.
- **Monitor version inventory** and noncurrent costs.
- **Alert before budget thresholds**, especially on batch ingestion and unexpected log growth.
- **Never attempt `DeleteObjectVersion` to save money** while retention applies—it will be blocked and violates governance.

## 16. Troubleshooting Common Errors

| Symptom | Mechanism to Check | Next Step |
|---|---|---|
| `409 FileImmutable` on delete/overwrite | WORM protecting version | Inspect `GetBucketWorm`/Object retention, timestamp, version ID |
| `403 AccessDenied` on read | RAM/bucket policy, ACL, KMS decrypt, signed URL | Check `RequestId`, principal, policies, and key state |
| Key GET returns `404` while Console shows previous versions | **Delete marker** is current | Run `ListObjectVersions`, verify version ID, get restore approval |
| ObjectWorm option missing | Invitation-only, Region/account support, or permissions | Check eligibility and 09/2026 docs |
| Cannot enable BucketWorm | OSS-HDFS, conflicting policy, versioning state, permissions | Check prerequisites; never disable live policies blindly |
| Policy stays `InProgress` for hours | Lock step not executed yet | Check 24-hour window and lock approvals |
| 24 hours elapsed without Lock | `InProgress` expired | Do not assume long-term WORM protection; restart workflow |
| Cannot cancel Locked policy | **Immutable by design** | Do not try workarounds; plan operations until expiry |
| Lifecycle doesn't delete aged files | Version still inside WORM, filter mismatch, or other versions | Inspect each version and lifecycle criteria |
| High noncurrent charges | Versioning retains old revisions; WORM blocks early purge | Audit inventory, overwrite behavior, and tiering |
| CRR succeeds yet target lacks WORM | Retention settings don't replicate | Configure and audit destination independently |
| Uploaded file had wrong hash from start | Bad input uploaded; WORM doesn't fix data | Issue traceable corrective revision |

### Runbook When a Contract "Disappears"

1. Confirm exact **bucket/Region/key**, application, and error timestamp.
2. Check whether GET returned `403` or `404`; never conflate the two.
3. Inspect **versioning state, current version, delete markers, and previous versions**.
4. Inspect BucketWorm/ObjectWorm status, version retention, and `LastModified`.
5. Query ActionTrail management/data events (if data trail is enabled) for that window.
6. Compare **hash/manifest** against the clean revision to restore.
7. Execute approved restore **without deleting protected versions**.
8. Log audit trail afterward and verify all clients read the right version.

## 17. Safe Capstone Lab: Choosing Policies and Verifying Evidence

**Goal:** design a tamper-resistant repository that still supports reading, recovery, and auditing. This lab can be completed **without creating or locking real buckets**.

### Part A — Classify Three Document Groups

| Group | Data | Retention Need | Mutability |
|---|---|---|---|
| Finalized invoices | `invoices/yyyy/mm/id.pdf` | 365 days (assumed) | Originals never edited |
| Signed contracts | `contracts/yyyy/id/rev.pdf` | 7 years (assumed) | Amended via new revision |
| Work-in-progress drafts | `staging/uploads/tmp-id.pdf` | 7 days | Editable and deletable early |

**Task:** select a bucket topology. A sound choice uses **separate staging bucket**, **separate 365-day BucketWorm bucket**, and **separate 7-year BucketWorm bucket**. If the account holds invitation-only ObjectWorm, evaluate **one versioned bucket with per-object/version retention**.

Explain why you must never place temp files inside a 7-year BucketWorm bucket without compliance and finance approval.

### Part B — Complete the Policy Matrix

| Item | Invoice Bucket | Contract Bucket | Staging |
|---|---|---|---|
| Retention/WORM type | … | … | … |
| Versioning | … | … | … |
| Lock level | … | … | … |
| Upload role | … | … | … |
| Read role | … | … | … |
| Early delete rights | … | … | … |
| Lifecycle transition | … | … | … |
| Backup/CRR | … | … | … |
| RTO/RPO | … | … | … |
| Cost / storage footprint | … | … | … |

### Part C — Analyze Simulated Record

Assume bucket `compliance-archive-example` has versioning Enabled and BucketWorm Locked:

~~~json
{
  "bucket": "compliance-archive-example",
  "worm": {
    "type": "BucketWorm",
    "state": "Locked",
    "retentionPeriodInDays": 365
  },
  "objectKey": "invoices/2026/11/INV-101.pdf",
  "versions": [
    {
      "versionId": "v1-demo",
      "contentSha256": "hash-v1-demo",
      "protected": true,
      "isCurrent": false
    },
    {
      "versionId": "v2-demo",
      "contentSha256": "hash-v2-demo",
      "protected": true,
      "isCurrent": false
    },
    {
      "versionId": "v3-delete-marker-demo",
      "isDeleteMarker": true,
      "isCurrent": true
    }
  ]
}
~~~

This is **not an OSS API response format**, merely an exercise model. Answer:

1. Why can unversioned GET return `404`?
2. Were `v1`/`v2` physically erased?
3. Can an authorized role GET `v1` directly?
4. Would `DeleteObjectVersion` targeting `v1` succeed during retention?
5. Should you delete the delete marker immediately without a recovery ticket?
6. If `v2` holds bad content, does WORM automatically fix it?
7. After copying `v1` into a new current version, how do storage footprint and retention periods change?

### Part D — Read Real Configuration (If Authorized Lab Bucket Exists)

Use **only the OSS Console or read-only OSS APIs** to:

1. Check versioning status.
2. Check **WORM type, state**, and duration.
3. List object versions under a test prefix.
4. Inspect object metadata and GET permissions.
5. Inspect lifecycle rules and storage classes.
6. Check whether an ActionTrail trail logs OSS data events to SLS/OSS.
7. Check Billing/OSS usage and noncurrent capacity.

**Never click Lock, enable ObjectWorm, or call DeleteObject/Abort/Extend during this read-only exercise.** Without an authorized bucket, complete using simulated JSON.

### Part E — One-Year Forecast

Assume **100 GiB/month**, 365-day retention, and three versions written per object due to an app bug. Calculate:

- Total footprint near the end of month 12 if nothing expires.
- Footprint if the bug is fixed to write final versions once.
- Storage amplification ratio.
- Costs beyond GB-month.
- Why lifecycle cannot delete the two "extra" versions during retention.

**Hint:** 100 GiB/month logical data × 3 versions yields ~**3,600 GiB** after 12 months versus ~**1,200 GiB** with one version per object.

### Part F — Handover Evidence Template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Retention, WORM, and Protecting Data from Modification or Deletion
Account / Region / Bucket:
Data classification / business owner:
WORM type: BucketWorm or ObjectWorm
WORM state (if BucketWorm): InProgress / Locked
Versioning status: Disabled / Enabled / Suspended
Retention period or RetainUntilDate:
Object key and version ID:
Approval reference for retention:
Read-only API result / timestamp UTC:
Lifecycle transition & expiration policy:
Backup / CRR and destination retention:
ActionTrail data events enabled: Yes / No
Proof of restore/readability:
Storage + noncurrent cost estimate:
Operator, auditor, reviewer:
Risks and remediation:
~~~

**Completion criteria:** learners accurately distinguish WORM, Versioning, and Lifecycle; understand Locked policies cannot be shortened; explain delete markers; design non-destructive recovery; and budget for per-version footprints.

## 18. Twelve Dangerous Misconceptions

| Misconception | Reality |
|---|---|
| "Versioning protects every old version from admins." | Principals with version-delete rights can erase them permanently without WORM. |
| "Creating BucketWorm without Locking suffices for compliance." | `InProgress` expires if unlocked past 24 hours. |
| "Locked retention can be shortened if needs change." | Locked policies can never be shortened or canceled. |
| "WORM rejects every `DeleteObject` call." | With versioning on, unversioned `DeleteObject` can insert delete markers. |
| "A delete marker means the PDF is gone forever." | Historical versions may remain intact and WORM-protected. |
| "BucketWorm and ObjectWorm can run together for double safety." | The two modes are mutually exclusive. |
| "ObjectWorm works on every account and Region." | As of 09/2026 docs, it is invitation-only. |
| "ObjectWorm supports Governance and Legal Hold like every cloud." | OSS currently documents only `COMPLIANCE`; never assume other APIs. |
| "Turning on ObjectWorm with `Not Set` locks new objects." | `Not Set` leaves new objects with no default retention lock. |
| "Lifecycle expiration deletes WORM-locked data." | Expiration cannot remove versions still inside retention. |
| "Replication automatically copies WORM settings." | Target retention must be designed independently. |
| "Immutable data is guaranteed always readable." | KMS keys, policies, networks, Archive tiers, and DR still govern availability. |

## 19. Self-Assessment Questions

1. How does WORM differ from versioning regarding **permanent deletion of a single version**?
2. Can a BucketWorm policy left `InProgress` after 25 hours unlocked count as long-term compliance protection?
3. Why does locking require dual approval and an object inventory first?
4. If legal retention is 365 days, does a 90-day lifecycle expiration rule override WORM?
5. With versioning Enabled, what happens when a client calls `DeleteObject` **without `versionId`**?
6. Why doesn't `404 Not Found` prove WORM failed?
7. Can ObjectWorm be enabled on a bucket already using BucketWorm? Why or why not?
8. Does an ObjectWorm default policy retroactively lock objects uploaded before enablement?
9. With records needing 1-year, 3-year, and 7-year retention, how would you separate buckets with BucketWorm versus using ObjectWorm?
10. Why can't a RAM policy denying `DeleteObject` replace WORM compliance?
11. If a bad file is uploaded and locked, how should business processes resolve it?
12. When CRR replicates data to Region B, why inspect bucket B's retention policy?
13. Why can a Cold Archive object be immutable yet fail a 5-minute RTO?
14. When an API writes three versions per contract, estimate the 1-year GB-month impact.
15. Does ActionTrail log every OSS `PutObject`/`DeleteObject` automatically, or must data events be enabled?
16. During an audit, is a screenshot of BucketWorm `Locked` enough? What metadata/versions/hashes/audits should accompany it?

## 20. Official Alibaba Cloud Documentation

The references below reflect **2026** publications. Older SDK/CLI pages may carry outdated assumptions; before irreversible actions, verify **exact Console, API, Region, account, and version** specs:

1. [OSS — Bucket-level retention policy (BucketWorm)](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies): `InProgress`/`Locked` states, 24-hour window, 1–25,550 days, versioning, and delete markers; updated October 8, 2026.
2. [OSS — Object-level retention policy (ObjectWorm)](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm): invitation-only feature, `COMPLIANCE`, versioning, defaults, and overrides; updated September 21, 2026.
3. [OSS — Enable ObjectWorm using ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/put-bucket-object-worm-configuration-ossutil): XML/JSON policies, irreversible enablement, and APIs.
4. [OSS — PutObjectRetention](https://www.alibabacloud.com/help/en/oss/developer-reference/putobjectretention): specifying `versionId` and `RetainUntilDate`.
5. [OSS — InitiateBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/initiate-bucket-worm): policy creation step.
6. [OSS — CompleteBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/complete-bucket-worm): Lock step, permissions, and 24-hour window.
7. [OSS — GetBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-worm): querying policy state via `ossutil`.
8. [OSS — ExtendBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/extend-bucket-worm): extending Locked policies only.
9. [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78): Disabled/Enabled/Suspended, historical versions, and billing.
10. [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket): `ListObjectVersions`, markers, and restores.
11. [OSS — Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker): current marker and GET 404 behavior.
12. [OSS — Lifecycle management](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/): transitions/expirations, noncurrent versions, and multipart parts.
13. [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy): Deny/Allow, resource-based access.
14. [ActionTrail — OSS data events](https://www.alibabacloud.com/help/en/actiontrail/product-overview/object-storage-oss-data-events): `PutObject`/`GetObject`/`DeleteObject` data-plane tracing.
15. [ActionTrail — What is ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management events, data events, and 90-day default.
16. [Alibaba Cloud CLI — Manage OSS resources](https://www.alibabacloud.com/help/en/cli/use-alibaba-cloud-cli-to-manage-oss-data): `ossutil` 1.x/2.x differences and API commands.

**Summary:** Protecting records in OSS takes more than one retention number. You must define **legal value, data versions, supported WORM mode, Lock state, per-version horizons, upload/read permissions, delete markers, compatible lifecycles, backups/replication, auditing, and budget**. Whenever irreversible changes lack formal approval, stop at **design and read-only queries**, because a mislocked WORM policy can break apps while locking unwanted data and costs for years.
