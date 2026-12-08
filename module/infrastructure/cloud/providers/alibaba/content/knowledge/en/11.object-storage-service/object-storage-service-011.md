# Cross-Bucket and Cross-Region Replication on Alibaba Cloud OSS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **Object Storage Service (OSS) data replication**, distinguishing **Same-Region Replication (SRR)** and **Cross-Region Replication (CRR)** from single-bucket internal redundancy.
2. Select source/destination buckets, accounts, Regions, object prefixes, and replication policies for data sharing, compliance, and disaster recovery (DR).
3. Understand **asynchronous** behavior, eventual consistency between two buckets, replication lag, RPO/RTO, and why replication alone does not guarantee active-active or zero-data-loss.
4. Configure historical object backfill, versioning, delete markers, permanent deletions, and lifecycle rules for either **exact mirroring** or **protection against accidental deletion**.
5. Identify which object attributes replicate and which bucket settings **do not**—notably bucket policies, CORS, static website hosting, storage class transitions, and chained replication.
6. Design RAM roles, cross-account bucket policies, SSE-KMS, least privilege, logging, recovery, and replication budgets.
7. Run SRR/CRR labs, verify data across two Regions, measure lag, design-test failover, and write safe failback runbooks.

## 1. Why Replicate When OSS Already Has High Durability?

In the **CLOUD_PROVIDERS_ALIBABA** module, a Spring Boot app on ECS/ACK receives images, documents, or invoices and writes objects to OSS; frontends fetch files via CDN; business data lives in ApsaraDB RDS. While OSS provides object infrastructure engineered for high durability, business requirements often demand **copies in a second Region**, isolated copies across environments, or continuity if the primary Region becomes unavailable.

**OSS Replication** automatically copies object changes from a **source bucket** to a **destination bucket** according to configured rules. Two core modes:

- **Same-Region Replication (SRR):** two buckets in the **same Alibaba Cloud Region**, either same account or cross-account.
- **Cross-Region Replication (CRR):** two buckets in **different Regions**, also same account or cross-account.

Per OSS documentation updated in 2026, replication is **asynchronous and near real-time**: it is not a synchronous two-phase write across both buckets. When a PUT to the source succeeds, the object may **not immediately exist** in the destination bucket. Replication time depends on object count, size, network, settings, and load—ranging from minutes to hours during heavy backlogs.

~~~mermaid
flowchart TB
    USER["Client / Spring Boot API"] --> PUT["PUT object into source OSS bucket"]
    PUT --> SRC["oss-shop-primary: Region A"]
    SRC --> QUEUE["OSS async replication"]
    QUEUE --> SRR["oss-shop-archive: Region A (SRR)"]
    QUEUE --> CRR["oss-shop-dr: Region B (CRR)"]
    CRR --> APP2["DR app in Region B"]
    DB["Separate RDS backup / data replication"] -. "Not replicated by OSS" .-> APP2
~~~

This shows two **independent replication rules originating at the source bucket** (A→B, A→C), never a B→C chain. Replicating objects to a second OSS bucket **does not replicate databases**, networks, ALBs, APIs, or DNS. It is **one piece** of a DR strategy, never the whole strategy.

### 1.1. Three Distinct Protection Layers

| Mechanism | Purpose | What It Does NOT Guarantee |
| --- | --- | --- |
| **Intra-bucket OSS redundancy** | Survives infrastructure faults per bucket redundancy type | Cross-Region copies; recovery from accidental deletions |
| **SRR** | Replicates objects to another bucket in the same Region | Surviving a whole-Region outage |
| **CRR** | Replicates objects to a bucket in another Region | Zero RPO, automatic traffic failover, or full-stack recovery |
| **Versioning** | Retains prior revisions; inserts delete markers on unversioned deletes | Protection if someone holds permanent-delete rights without retention |
| **Independent backups / WORM** | Preserves recovery points against logic bugs or malicious deletion | Instant real-time sync like replication |

Multi-AZ redundancy on a single bucket (depending on storage class/Region) differs from **SRR to a second bucket**. Never conflate intra-bucket multi-AZ durability with SRR or CRR.

### 1.2. Questions to Ask Before Enabling

1. **Why replicate?** Uniform datasets across environments, intra-region compliance, cross-region DR, or analytics closer to users?
2. **How much data loss is tolerable in an outage?** RPO in seconds, minutes, or hours?
3. **How fast must the service recover?** RTO covering compute, identity, database, DNS, and caches?
4. **Do we need protection from accidental deletion or ransomware?** If so, should deletes replicate, and do we have versioning/retention/independent backups?
5. **Which data actually needs replication?** Whole bucket or targeted prefixes like `invoices/`, `documents/`?
6. **Is the target Region legally permitted to hold this data?** Residency, compliance, KMS, and access boundaries.
7. **Maximum budget?** Two-Region storage, PUT requests, CRR transfer, KMS, RTC, transfer acceleration, logs, and DR drills.

## 2. SRR vs. CRR: Complete Comparison

| Criterion | **SRR** | **CRR** |
| --- | --- | --- |
| Bucket placement | Two buckets in **same Region** | Two buckets in **different Regions** |
| Same/cross-account | Both supported | Both supported |
| Cross-bucket consistency | Eventual, asynchronous | Eventual, asynchronous |
| Historical data | Optional backfill of pre-rule objects | Optional backfill as well |
| Object filters | All/prefix; tag filters under conditions | All/prefix; tag filters under conditions |
| Versioning | Both buckets must share identical state | Both buckets must share identical state |
| Delete sync | Configurable per mode/versioning | Configurable per mode/versioning |
| Protects against Region outage | **No** (same Region) | **Yes, copy exists in second Region** once replicated |
| Replication traffic fee | **No SRR traffic charge** per docs | **CRR traffic billed** |
| Destination requests | PUT requests billed per rules | Replication requests billed |
| RTC time target | Does not use CRR RTC | Available on **supported Region pairs** |
| Choose when | Intra-region compliance, account/env isolation, same-Region serving | DR, geo-replicas, multi-Region workloads |

**SRR is not cross-region DR.** If applications must survive an entire Region A outage, you need CRR or a fitting multi-region storage design.

### 2.1. Typical Architectures

**Pattern 1 – Same-Region copy for reporting:**

~~~text
Singapore Region
  production-bucket /reports/*
       └── SRR ──> reporting-bucket /reports/*
                 (isolated permissions for analyst team)
~~~

**Pattern 2 – Cross-Region DR with single primary writer:**

~~~text
Region A: Primary API → oss-orders-primary
                          │
                          └── CRR async → oss-orders-dr ← Region B DR API

Normally, DR API is read-only or standby.
In an outage: assess lag → approve cutover → shift app & data traffic
~~~

**Pattern 3 – Account separation to reduce operational blast radius:**

~~~text
Account PROD: source bucket  →  CRR or SRR  → Account DR: destination bucket
Source RAM role                                  Destination Bucket Policy
~~~

Cross-account replication builds a strong IAM boundary, yet only holds if credentials, admins, retention, and delete rights on the target are truly isolated. If a source admin can also delete the target bucket, it is not an independent safeguard against sabotage.

## 3. How Replication Works and What Gets Copied

### 3.1. Synchronization Flow

~~~mermaid
sequenceDiagram
    participant App as App / SDK
    participant A as Source bucket A
    participant Rep as OSS replication worker
    participant B as Destination bucket B
    App->>A: PUT /media/p01.jpg
    A-->>App: Succeeds at A
    Note over App,B: No guarantee B has the object yet
    Rep->>A: Pick up eligible change per rule
    Rep->>B: Replicate object + metadata
    B-->>Rep: Replica acknowledged
    App->>B: HEAD /media/p01.jpg
    B-->>App: Object present once replication completes
~~~

A successful PUT at source **does not wait** for destination acknowledgment. Applications must respect **cross-bucket eventual consistency**; never assume a HEAD on destination immediately after source PUT always returns 200.

### 3.2. Data That Replicates

2026 OSS documentation notes replication copies:

- **Object content** on creation or overwrite; **object name/key** is preserved.
- Object metadata including user-defined metadata, system attributes, and **object ACL**.
- **Object tags**, when matching replication rule conditions and features.
- Object versions under matching **versioning-enabled** setups.
- Objects created via **multipart upload**, as OSS assembles and finalizes them.
- **SSE-OSS** and **SSE-KMS** objects when encryption/KMS settings, key permissions, and encryption types align.

Example:

~~~text
SOURCE:
  oss://oss-shop-primary/documents/2026/invoice-0007.pdf

DESTINATION:
  oss://oss-shop-dr/documents/2026/invoice-0007.pdf

Object key preserved verbatim: documents/2026/invoice-0007.pdf
~~~

**Replication rules cannot rewrite keys into a new prefix at destination**—for instance, turning `documents/` into `backup/documents/`. Path changes require a separate post-copy pipeline or migration job.

### 3.3. What Does NOT Replicate

| Not Automatically Replicated | Impact and Handling |
| --- | --- |
| **Bucket Policy / RAM permissions** | Author dedicated security policies on the destination bucket |
| **CORS** | Configure separately on destination if frontends call it directly |
| **Static website hosting** | Configure hosting/endpoints independently |
| **Hotlink protection / Referer rules** | Destination does not inherit anti-hotlink rules |
| **Lifecycle rules** | Create dedicated lifecycle rules at destination per retention goals |
| **Bucket-level encryption/website settings** | Verify/configure independently; object encryption follows its own rules |
| **Storage class transitions** | Source tier changes do not sync automatically |
| **`x-oss-last-access-time`** | Last-access attributes do not replicate |
| **Replicas received from another rule** | No chained replication |
| **RDS, ECS, ALB, DNS, VPC** | Must have service-specific DR plans and backup/replication |

Rules **A→B** and **B→C** will not propagate objects replicated from A to B onward to C. To reach C, configure **A→C** directly.

### 3.4. Never Write Directly to Destination While Replicating

If an app or admin **PUTs the same object key straight into destination** during source replication, replicas can overwrite destination data or insert extra versions—breaking the **destination read-replica** assumption.

Recommendations:

- **Single active writer** for any replicated key set.
- Normal runtime apps at destination hold **read-only** permissions (aside from the replication role).
- During a true DR failover, explicitly flip policies/roles before allowing writes in Region B.
- If multiple independent writers are required, design key partitioning, event ordering, or conflict resolution—OSS replication **does not resolve active-active conflicts**.

## 4. Prerequisites and Limits to Verify

### 4.1. Bucket and Versioning Compatibility

- Source and destination must be **two distinct buckets**; a bucket cannot replicate to itself.
- **SRR:** same Region; **CRR:** different Regions.
- Accounts may match or differ; cross-account requires matching source RAM role + destination bucket policy.
- Both buckets must share the **same versioning state**: **both disabled/unversioned** or **both enabled**.
- **Versioning-suspended buckets are unsupported** when creating rules; do not change versioning states while replication is active.
- Never assume every storage class, Region pair, object type, appendable object, or new feature is compatible.

For production, **finalize versioning before creating rules**. While a rule is active, Alibaba Cloud restricts altering versioning on source or destination. Choosing wrong upfront can force redesigning and recreating rules.

### 4.2. Rules, Prefixes, and Tag Filters

Rules can replicate the **entire bucket** or keys matching a **prefix**, e.g.:

~~~text
Prefix filter: invoices/
Replicates:
  invoices/2026/11/a.pdf
  invoices/2026/11/b.pdf

Does NOT replicate:
  avatars/u001.png
  invoice-2026.txt
~~~

Prefixes are **not glob expressions**: do not write `invoices/*` when the service expects `invoices/`. Some consoles support **object tags** (match-all/match-any), yet **replicate delete markers / permanent version deletions** may not combine with tag filters. Resolve this before creating rules.

A source bucket can replicate to **multiple destination buckets**, with current docs citing a default limit of **100 rules** per bucket (increasable via support). Avoid creating overlapping rules carelessly, which inflates costs and complicates consistency checks.

### 4.3. Rules Are Major Changes Requiring Review

2026 OSS Console docs note that **created rules cannot be arbitrarily edited/deleted** in standard management flows; you can **Disable Replication** to stop ongoing sync. Specific APIs/tools govern rule management, so never assume every attribute can be tweaked post-creation. Verify rule settings, destination, historical backfill, delete behavior, KMS, and cost **before clicking Enable**.

### 4.4. Object Type and Region Restrictions

**Cold Archive** and **Deep Cold Archive** objects do not replicate—even after restore—per OSS limits. Certain **appendable objects** cannot replicate into Cold/Deep Cold Archive target buckets. For CRR spanning Mainland China and outside-Mainland Regions, docs note **Transfer Acceleration** is required and incurs extra charges.

Never pick a target Region purely by geographic proximity: verify data residency laws, replication availability, KMS support, Transfer Acceleration, and pair pricing.

## 5. Versioning, Delete Markers, and Whether to Replicate Deletions

This is the single most consequential **DR** design decision. Replication copies data to another bucket; if it blindly mirrors **every deletion**, accidental deletes or buggy scripts at source propagate straight to the replica.

### 5.1. When Versioning Is Disabled

In **unversioned** buckets, each key holds one current object; PUT overwrites, DELETE removes.

| Rule Policy | New PUT | Overwrite PUT | Source DELETE |
| --- | --- | --- | --- |
| **Replicate additions and modifications** | Copied to destination | New revision copied | **Not** deleted at destination |
| **Replicate additions, modifications and deletions** | Copied to destination | New revision copied | **Deletes** matching object at destination |

**Mirroring goal:** replicate deletes, accepting the risk of cascading accidental deletions. **Anti-deletion DR goal:** normally **do not replicate deletes**, pairing destination with independent lifecycle/backups; the two buckets **intentionally diverge** after source deletes.

### 5.2. When Versioning Is Enabled

Versioning retains **multiple versions** per key:

~~~text
oss://shop-primary/invoices/a.pdf
  version v1 -> initial version
  version v2 -> edited version (current)

DELETE invoices/a.pdf without versionId:
  inserts Delete Marker (becomes current)
  prior versions stay unless permanently deleted

DELETE invoices/a.pdf?versionId=v1:
  permanently deletes version v1 in source bucket
~~~

Note that destination version ID display and ID correlation depend on replication mechanics; inspect via **`ListObjectVersions`** or Console rather than assuming identical version IDs across both buckets.

With versioning enabled, the Console can offer two independent checkboxes:

1. **Replicate delete markers:** when an unversioned DELETE inserts a delete marker at source, create a matching delete marker at destination?
2. **Replicate permanent deletions of specific versions:** when a specific version is permanently deleted at source, delete its counterpart at destination?

| Scenario | With Marker/Version Delete Replicated | With That Option Disabled |
| --- | --- | --- |
| Unversioned DELETE | Destination gets delete marker; normal GET returns 404 | Destination keeps serving its current object |
| Specific `versionId` DELETE | Destination permanently deletes counterpart version | Destination retains its version |
| New PUT version | Replica of new version created | Still replicated if rule includes PUTs |

**Beware default behaviors:** OSS docs on versioned replication note **delete markers may replicate even when a rule appears scoped to additions/modifications**; current Console UIs also provide explicit **do not replicate delete markers** toggles. Never guess from high-level policy names—check **both delete-marker and version-specific deletion checkboxes** on the actual rule and test on a lab key.

~~~mermaid
sequenceDiagram
    participant A as Source versioned bucket
    participant B as Destination versioned bucket
    A->>A: PUT report.pdf v1
    A-->>B: Replicate v1
    A->>A: PUT report.pdf v2
    A-->>B: Replicate v2
    A->>A: DELETE report.pdf (no versionId)
    alt Replicate delete markers
      A-->>B: Create matching delete marker
      Note over B: GET report.pdf may now return 404
    else Do not replicate markers
      Note over B: B keeps current data independently
    end
~~~

### 5.3. Delete Markers Do Not Erase Old Versions Immediately

In a versioned bucket, an unversioned GET returns 404 when current is a **delete marker**, yet older versions survive. To recover:

- List versions and delete markers.
- Identify the clean content and timestamp.
- Remove the marker or promote a clean version to current via approved procedures.
- Check whether recovery writes replicate back to the other bucket.

Never execute permanent deletions without checking retention. **Versioning does not stop permanent deletion if a principal holds that permission**. For critical assets, separate read/replicate roles from version-delete roles, and consider cross-account targets, retention/WORM, and independent backups.

### 5.4. Lifecycle and Replication Are Separate Mechanisms

**Lifecycle rules do not copy** from source to destination. However, **object deletions triggered by source lifecycle** can replicate if delete sync is enabled:

~~~text
Source lifecycle: expire files after 30 days
Replication: sync DELETE = Yes
Destination: matching files vanish once source expires them
~~~

If DR needs 90-day retention, never blindly replicate 30-day source expirations. Under versioning, if destination expires **noncurrent versions** too aggressively, incoming delete markers can cause old revisions to vanish before bugs are caught.

**Decision table:**

| Goal | Reference Config | Trade-Off |
| --- | --- | --- |
| Keep two datasets closely aligned | Replicate PUTs and deletes per policy | Mistakes/bad deletes propagate to target |
| DR against accidental deletion | Versioning + restrict delete replication | Target keeps files intentionally deleted at source |
| Audit/retention | Versioning + WORM/independent backups | Higher cost and strict edit/delete restrictions |
| Timely data expiration | Dedicated per-bucket lifecycle rules | Must reconcile compliance, DR, and consistency |

No single delete policy fits all workloads—decide upfront whether **mirror consistency** or **deletion recovery** takes priority.

## 6. Historical Backfill and Avoiding Destination Overwrites

### 6.1. Historical Replication

When creating a rule, OSS lets you choose:

- **Replicate Historical Data = Yes:** backfills pre-existing objects alongside new/updated objects.
- **Replicate Historical Data = No:** replicates only new or modified objects after activation; older objects stay uncopied.

Never assume Console, SDK, and versions share the same default. Inspect the exact setting **saved in the rule** before enabling.

If source holds **10 million objects / 30 TB** and destination is empty, historical scanning and backfill can take hours or longer. FAQ docs note historical progress can **sit at 0%** while OSS scans huge object lists; inspect throughput/usage and permissions before assuming failure.

### 6.2. Destination Key-Collision Risk

Example:

~~~text
Source:      reports/2026/summary.csv = "Production copy"
Destination: reports/2026/summary.csv = "QA copy we needed to keep"
~~~

Replication can **overwrite** colliding keys at destination; without destination versioning, original data is lost. Safe setup:

1. Use a **fresh, empty destination bucket** whenever possible.
2. Enable versioning on **both buckets first** if version recovery is needed.
3. Back up and inventory any non-empty destination bucket beforehand.
4. Scope replication prefixes cleanly away from paths written by destination apps.
5. Pilot with a **`lab-replication/`** prefix before turning on large datasets.

### 6.3. Historical and Incremental Are Not Two Isolated Transactions

While historical backfill runs, applications keep PUTting new objects to source. OSS coordinates history scans and incremental replication, yet **overall catch-up time** depends on lag and backlogs. Before declaring "replication caught up," inspect:

- Historical replication status/progress in the OSS Console.
- **Latest replication time / replicated timestamp** and its lag behind wall-clock time.
- Spot-check **representative objects** via HEAD/Get/ListVersions on both buckets.
- Compare key counts, bytes, versions, metadata, tags, and valid checksums.
- Check KMS/permission errors or unsupported object types.

Never equate `Status = Enabled` with "all old data is safely in the DR Region."

## 7. Encrypted Replication: SSE-OSS, SSE-KMS, and Permissions

### 7.1. Replication Does Not Bypass Security Controls

OSS objects may be **unencrypted**, **SSE-OSS**, or **SSE-KMS**. Replicas follow object, destination-bucket, and replication-rule encryption settings. With SSE-KMS specifically, source uses a key in **Region A** while destination needs a **key in Region B** plus KMS permissions for the OSS replication role.

| Scenario | Configuration Needed |
| --- | --- |
| Unencrypted object, destination enforces encryption | Replica encrypted per destination config |
| SSE-OSS | Verify rule and destination encryption |
| SSE-KMS with custom CMK | Enable replicating KMS-encrypted objects; assign target key |
| Cross-account SSE-KMS | Source RAM role, destination bucket policy, and destination KMS key policy must align |
| KMS replication option left off | KMS-encrypted objects may **fail to replicate** |

Never manually export raw KMS key material across Regions. Use OSS-supported KMS keys/ARNs and policies; verify key state/rotation, decrypt rights, and DR readiness. Objects sitting in destination **remain unreadable** if the DR app lacks permission to use the destination KMS key.

### 7.2. Same-Account and Cross-Account Roles

During rule creation, OSS **assumes a RAM role** authorized to read source and write destination.

**Same account:**

~~~text
Account A:
  Source Bucket A -- RAM replication role --> Destination Bucket B
  Role policy: exact source read + destination write
~~~

**Cross-account:**

~~~text
Account A (source)
  RAM role for OSS replication
       │ source read
       ▼
  OSS replication service
       │ destination write (Bucket Policy permits role)
       ▼
Account B (destination)
  Bucket Policy + KMS Key Policy if SSE-KMS used
~~~

Per **cross-account CRR/SRR** docs, follow three steps: (1) source account creates the OSS replication RAM role with source read rights; (2) destination account adds a **Bucket Policy** allowing that role to write replicas; (3) return to source to create the rule. With SSE-KMS, also configure the destination key and key policy.

### 7.3. Least Privilege and DR Separation

- Admins creating rules need permissions like **`oss:PutBucketReplication`**, rule/progress read rights, and RAM role listing rights where needed.
- **Replication role** gets scoped to the exact buckets/objects—no unrelated account admin rights.
- **Region B application role** stays read-only on replicas during peacetime; grant write rights only upon an explicit failover decision.
- **Destination bucket policies and KMS key policies** never auto-replicate from source; configure and test them independently.
- Enable **ActionTrail** and OSS access logs per policy to track rule/policy edits and deletions.
- Separate permissions for **disabling replication, permanent version deletes, editing lifecycle, and KMS administration** so one leaked credential cannot destroy both copies.
- Never hardcode AccessKeys in labs/configs; use RAM roles, STS, or supported credential providers.

### 7.4. Retention and WORM Can Block Replicated Writes

**WORM (Write Once, Read Many)** prevents overwrites/deletes during retention. If destination enforces WORM, source overwrites or deletes may **fail to apply**, even with the rule Enabled. That protects data yet creates divergence between buckets.

Decide in design:

1. Should destination be a **continuously updated mirror** or an **immutable recovery vault**?
2. Apply WORM on destination or rely on periodic **independent backups**?
3. Does retention align with legal holds and user data-deletion laws?
4. When WORM blocks a replica update, how does ops detect and reconcile divergence?

Never treat WORM as a substitute for versioning or backups—it is a specialized guardrail. Before locking retention policies, remember **locked periods generally cannot be shortened**.

## 8. Replication Lag, RPO/RTO, and Replication Time Control (RTC)

### 8.1. What Is Replication Lag?

~~~text
t0  = App PUT succeeds in source bucket
t1  = OSS starts/processes object replication
t2  = Object becomes readable in destination bucket

Observed lag = t2 - t0  (measured on workload/lab)
~~~

Sources of lag: scan backlogs, millions of tiny objects, giant objects, request bursts, bandwidth caps, network latency, Region distance, and KMS/permission errors. **Near real-time does not guarantee sub-minute delivery**; OSS docs allow replication to take **minutes to hours** in some conditions.

### 8.2. RPO vs. RTO

| Metric | Question | Illustrative Example |
| --- | --- | --- |
| **RPO (Recovery Point Objective)** | Maximum acceptable data-loss window? | 10 minutes |
| **RTO (Recovery Time Objective)** | Maximum acceptable downtime to restore service? | 60 minutes |
| **Measured replication lag** | Observed replication delay? | 45 seconds at sample time |
| **Actual recovered point** | What point in time did DR actually reach? | Snapshot/replica at 14:20 UTC |

Example: Region A goes dark at **14:30 UTC**, while confirmed replicas in Region B reach **14:24 UTC**. Roughly **6 minutes of writes** may be missing in B; audit critical keys individually. **Pre-outage measured lag is not a hard RPO guarantee under crisis conditions.**

If a critical financial record demands **zero RPO**, async OSS replication **is insufficient**. Redesign transaction persistence, synchronous acknowledgments, DB transactions, or choose synchronous architectures.

### 8.3. RTC: Bounded Replication Time on Supported Region Pairs

**Replication Time Control (RTC)** is an optional, billed **CRR** feature covering a limited set of Region pairs. Per OSS docs updated **October 10, 2026**:

- Once RTC is active, **99.99% of newly written objects** replicate **within 10 minutes** subject to service conditions and limits.
- Without historical backfill, RTC activates in about **15 minutes** after enabling.
- With historical backfill, RTC activates about **1 hour after historical replication completes**.
- RTC enforces **bandwidth/QPS** caps; guarantees do not apply past quota.
- At documentation time, RTC covers selected pairs within **Mainland China** and **US (Silicon Valley) ↔ US (Virginia)**. **Never assume Singapore, Frankfurt, or arbitrary pairs support RTC.**

These figures do not represent full-app DR SLAs or replace RTO. Check current supported Region pairs and limits before promising RPOs or purchasing RTC.

### 8.4. Transfer Acceleration and Replication Throughput

Transfer Acceleration can speed CRR between certain Region pairs, notably crossing Mainland China boundaries. It **adds cost** without turning replication synchronous. When backlogs grow:

1. Inspect replication progress, error history, object counts, and sizes.
2. Check bandwidth/QPS limits.
3. Check for millions of tiny objects under sequential prefixes.
4. Inspect KMS, role permissions, and object storage classes.
5. Evaluate Transfer Acceleration, supported RTC, or quota-increase tickets with Alibaba Cloud Support.

Never throw acceleration fees at a backlog before ruling out blocked permissions or filters.

## 9. Setting Up Replication in the OSS Console

Menu labels reflect current OSS UI and may evolve. Practice on **lab buckets**; never add, edit, or delete production replication rules without change approval and budget sign-off.

### 9.1. Step 1 – Create Two Purpose-Built Buckets

Illustrative setup:

| Field | Source | Destination |
| --- | --- | --- |
| Bucket | `oss-shop-primary-lab` | `oss-shop-dr-lab` |
| Region | Singapore | Japan (Tokyo) |
| OSS endpoint | Fetch Singapore endpoint from Console | Fetch Tokyo endpoint from Console |
| Versioning | Enabled | Enabled |
| Public access | Private | Private |
| Encryption | SSE-KMS or SSE-OSS per policy | Compatible encryption; target-Region KMS key if needed |
| Lifecycle | Per source data needs | Tailored independently for DR |
| App writer | Writes to source only | No writes until failover |

Bucket names are **illustrative** and must be globally unique at creation. Pick Region pairs per compliance and availability—**Singapore→Tokyo** is standard CRR and does not automatically imply **RTC**.

For SRR, place **both buckets in the same Region**. If source already holds data, decide upfront whether to backfill and risk overwriting destination.

### 9.2. Step 2 – Prepare Identities and Permissions

**Same-account replication:**

1. In RAM, create a **service role** assumable by OSS.
2. Attach a policy granting only required source read and destination write/replication actions.
3. For SSE-KMS objects, check KMS policies and destination encryption.
4. Ensure Console operator holds rights to create and view rules.

**Cross-account replication:**

1. Source account creates the OSS replication role with source-bucket read rights.
2. Destination account attaches a **Bucket Policy** permitting that source role to write replicas.
3. For SSE-KMS, destination account creates/selects a KMS key and grants usage to the replication role.
4. Source account creates the rule targeting the destination account's bucket/Region.

Avoid `AliyunOSSFullAccess` when custom least-privilege policies work. While Console wizards may offer broad system roles for convenience, tighten permissions for production.

### 9.3. Step 3 – Create an SRR or CRR Rule

In **OSS Console → Buckets → source bucket → Data Management**:

- Pick **SRR** for same-Region buckets, **CRR** for cross-Region buckets.
- Select exact destination bucket, account, and Region.
- Replicate **all objects** or **specified prefixes** (e.g., `media/` and `invoices/`).
- Optionally add **Object Tagging** filters, noting limits around delete markers.
- Choose **Replicate Historical Data** or incremental-only.
- Select the DELETE policy matching **unversioned** or **versioned** buckets.
- For KMS, enable replicating KMS-encrypted objects and bind target key/role.
- For CRR, enable **Transfer Acceleration/RTC** only if eligible and budget-approved.
- Review summary, rules, and overwrite warnings, then click **Enable**.

**Checkpoint:** Docs note rules initialize in roughly **3–5 minutes**, yet that doesn't mean bytes finish arriving in 3–5 minutes. Monitor **replication progress** and inspect real objects.

### 9.4. Step 4 – Don't Forget Destination Bucket Settings

Replication copies **objects**, not bucket configurations. Configure independently at destination:

| Resource / Setting | Action at Destination |
| --- | --- |
| Bucket Policy, RAM grants | Keep private; allow only DR apps and replication role |
| Encryption & KMS | Create/assign keys and test object reads |
| Lifecycle | Set DR-aligned retention; avoid expiring old versions too early |
| Logging/alerts | Track GETs, replication errors, and security edits |
| CORS/hotlink/static website | Reconfigure if DR apps depend on them |
| DNS/CDN/origin | Prepare DR endpoints independently of source |
| Tags / cost center | Tag ownership and costs separately |
| WORM/backups | Add protections against accidental delete and ransomware |

### 9.5. Step 5 – Verify Real Data

After enabling:

1. Upload **`replication-test/run-001.txt`** with unique content/ID to source.
2. Confirm PUT succeeds at source.
3. Watch rule progress and poll **`HEAD`** on destination with sensible intervals.
4. Once destination returns 200, compare key, size, metadata, checksum/CRC if present, and bytes.
5. Upload a key **outside the prefix** and confirm it does not appear at destination.
6. Overwrite source and verify destination receives the new revision once replicated.
7. If versioning is on, test a **delete marker** on an **isolated lab key** to verify your delete policy.
8. If using KMS, test decryption/GET using the actual DR application role.
9. Record evidence: rule ID, Regions, object key, version ID, timestamps, lag, and status.

Never run deletion tests on production objects or live buckets; WORM/retention can lock unintended changes.

## 10. Observing via `ossutil`, SDK, and Event Notifications

### 10.1. Read-Only `ossutil` Commands

Alibaba Cloud **`ossutil`** inspects replication rules and progress. Examples follow **March 20, 2026** syntax; use a matching `ossutil` version and read-authorized credentials:

~~~bash
# List replication rules on source bucket:
ossutil replication --method get oss://oss-shop-primary-lab

# View replication progress across all rules:
ossutil replication --method get --item progress oss://oss-shop-primary-lab

# Check eligible destination Regions:
ossutil replication --method get --item location oss://oss-shop-primary-lab

# Check progress of a specific rule ID:
ossutil replication --method get --item progress oss://oss-shop-primary-lab RULE_ID
~~~

**Never run `replication --method put/delete` in a lab just to "inspect" status**—those mutate or remove rules. Relevant RAM permissions:

| Operation | RAM Permission |
| --- | --- |
| Create replication rule | `oss:PutBucketReplication` |
| View rules | `oss:GetBucketReplication` |
| View progress | `oss:GetBucketReplicationProgress` |
| View eligible Regions | `oss:GetBucketReplicationLocation` |
| Delete rule via API/CLI if supported | `oss:DeleteBucketReplication` |

In **progress** output:

- **`HistoricalObject = 1.00`** means 100% of historical backfill completed per task criteria.
- **`NewObject`** shows the incremental replication watermark timestamp—**not** a promise that destination is instantaneously up to date.
- Rule **`Status`** indicates running/paused state, yet verify actual objects and permissions too.

Never pass AccessKeys on command lines that land in shell history. Use credential providers, RAM roles, or secure CLI profiles per policy.

### 10.2. SDK Verification Algorithm Idea

An audit job can run:

~~~text
for each objectKey in sampleKeys:
    source = HeadObject(sourceBucket, objectKey)
    dest   = HeadObject(destBucket, objectKey)

    if dest missing:
        report "not replicated yet / filtered / failed"
    else:
        compare size, metadata, versioning state
        compare server CRC or content hash when supported
        record source and destination timestamps

    if versioning enabled:
        compare expected versions and delete marker behavior
~~~

**Never compare ETag alone to declare files identical**, since multipart uploads and encryption change ETag semantics. OSS FAQs prioritize **server CRC** or `Content-MD5` when available, then ETag; for critical data, stream-hash contents from both buckets.

During asynchronous replication, a few keys temporarily missing at destination represent **expected lag**, not necessarily failure. Verification jobs should use **bounded backoff retries**, deadlines, and distinct classifications for filter exclusions, permission errors, KMS issues, and lag.

### 10.3. Replication Event Notifications

OSS can emit events to **Simple Message Queue (SMQ)** or supported consumers for replication changes:

~~~text
ObjectReplication:ObjectCreated
ObjectReplication:ObjectRemoved
ObjectReplication:ObjectModified
~~~

Use these events to:

- Trigger downstream image/video processing at destination **after** replicas arrive.
- Log changes and measure source-to-destination propagation time.
- Alert when source sees ongoing events while destination stops receiving expected replica events.
- Maintain a tracking table of objects lagging behind in the DR Region.

Events do not guarantee **exactly-once business execution**; make consumers **idempotent**, verify via HEAD before processing, and configure retries/DLQs. Replication events signal object arrivals—they do not substitute for content, checksum, or RPO verification.

### 10.4. Meaningful Monitoring and Alerts

| Signal | How to Read | Suggested Alert |
| --- | --- | --- |
| **Rule Enabled/Disabled** | Is replication permitted to run? | Any unplanned state change |
| **Historical progress** | Has backfill finished? | Stalled beyond expected scan window |
| **Latest replicated timestamp** | Incremental sync watermark | Lag exceeds business RPO |
| **Replication events/errors** | Are replicas succeeding? | Events stop or error count spikes |
| **Source/dest object counts & bytes** | Volume/keys synced | Unexplained gap after backlog drains |
| **SSE-KMS errors** | Replication role/CMK broken | `AccessDenied`/`KeyDisabled` |
| **Destination GET success** | Can DR API actually read data? | Object present yet permissions/KMS fail |
| **CRR traffic/PUT requests** | Incremental cost | Abnormal spikes |
| **Delete markers/versions** | Are source deletes hitting DR? | Excessive deletes or bad lifecycle |

Set thresholds based on **acceptable RPO**, not arbitrary Console defaults. Retain **ActionTrail / OSS access logs** per security policy, budgeting for log storage and retention.

## 11. DR Planning: Failover and Failback Are Not Automatic

### 11.1. Replication Is Only the Data Layer

Example invoice-upload application:

~~~mermaid
flowchart LR
    CLIENT["Client"] --> DNS["App domain"]
    DNS --> ALBA["ALB + API in Region A"]
    ALBA --> OSSA["Primary OSS in A"]
    ALBA --> RDSA["Primary RDS in A"]
    OSSA -. "CRR async" .-> OSSB["Replica OSS in B"]
    RDSA -. "Separate backup/DR" .-> RDSB["DR RDS in B"]
    DNS -. "Conditional failover" .-> ALBB["Standby ALB + API in Region B"]
    ALBB --> OSSB
    ALBB --> RDSB
~~~

If CRR exists while Region B lacks **compute, database, IAM, and networking**, spinning them up costs precious time. **RTO does not equal replication lag.** Never declare "DR is ready" merely because files appear in the target OSS bucket.

### 11.2. Step-by-Step Failover Runbook

**Before an incident:**

1. Pre-create Region B buckets, roles, KMS keys, and DR config preserving full security posture.
2. Enable CRR and verify critical objects replicate.
3. Prepare DR API/ALB/VPC/RDS per service plans.
4. Document RPO/RTO, customer priority tiers, and DR activation authority.
5. Test the Region B API **reading objects with its actual application role**.
6. Define DNS TTLs and traffic-switch steps, accounting for resolver/CDN caching.

**When a Region A outage is suspected:**

1. Confirm a real outage and formally invoke DR per incident procedure.
2. Halt/freeze writers in Region A if reachable to prevent **split-brain** and un-replicated new writes.
3. Inspect replication progress and **last replicated timestamp**; estimate data gap and audit critical transactions.
4. Verify RDS/transaction state, OSS keys, KMS, and downstream dependencies in B.
5. Once data state is acceptable, enable writes for app B per plan, establishing B as the **single writer**.
6. Switch DNS/ALB/CDN or app config to Region B endpoints; verify TLS, status codes, downloads, and uploads.
7. Monitor errors, load, missing-object reports, logs, and user communications per runbook.

**Never let A and B write concurrently to the same key set** by configuring A→B and B→A rules. OSS replication has no active-active business conflict resolution; objects can overwrite out of order or produce unexpected current versions.

### 11.3. Failing Back to Region A

When Region A recovers:

1. Never immediately swing traffic back to A because **A is now behind B** after running in DR.
2. Inventory every object/version written to B during failover.
3. Plan **reverse synchronization or migration** from B back to A via supported rules/tools—never expect the old A→B rule to run in reverse.
4. Verify checksums, legitimate deletions, DB transactions, and ACL/KMS configs in A.
5. Pause B's writer at a cutover window, wait for sync completion, and verify consistency.
6. Cut DNS/traffic back to A only after application tests pass in A.
7. Restore primary replication rules, confirm roles/permissions and costs, and publish a postmortem.

**Never casually enable bidirectional replication over the same keys and call it failback.** Replicas written by a replication rule do not trigger chained re-replication, while objects written **directly** to B post-failover need deliberate reconciliation.

### 11.4. Scenarios Not Requiring Full-Region Failover

- A single prefix accidentally deleted: pull versions/backups from the destination bucket under proper permissions—**no need to fail over the entire app**.
- One corrupted object at source: restore from the verified destination version back to source.
- Multi-region read access: serve read-only replicas from destination via suitable CDN/endpoints while managing **lag** and permissions.
- Analytics consumers: anchor analytics jobs to a high-water mark timestamp rather than assuming catch-up while historical backfill runs.

## 12. SRR/CRR Costs and Budget Control

### 12.1. Cost Components

| Component | SRR | CRR |
| --- | --- | --- |
| **Replica storage** | Billed in destination bucket | Billed in destination Region |
| **Replication data traffic** | **Free SRR traffic** per docs | **CRR traffic billed**, typically to source owner |
| **Destination PUT/API requests** | Requests billed per OSS rates | Replication requests billed per OSS |
| **SSE-KMS API/keys** | Can apply | Can apply, notably cross-region/cross-account |
| **Transfer Acceleration** | Not needed for SRR | Extra charge if enabled |
| **RTC** | Does not apply (CRR feature) | Extra charge if enabled & supported |
| **Multiple versions** | Multiplies storage | Multiplies storage across both Regions |
| **Logs/audits/backups** | Billed per configuration | Billed per configuration |

Per 2026 OSS docs, **SRR** waives inter-bucket traffic charges while **destination PUT requests** still apply. In **cross-account CRR**, replication traffic bills to the **source bucket owner**; Transfer Acceleration and add-ons have separate pricing. Never assume "replication is free" just because files live inside the cloud.

### 12.2. Estimation Exercise

Suppose:

- Initial dataset to replicate: **5 TB**.
- Monthly new/modified data (including overwrites): **500 GB**.
- Average object size: **5 MiB** (excluding tiny-object edge cases).
- Retaining at least one replica, excluding noncurrent version growth.

In month 1 with historical backfill:

\[
\text{Transferred data (approx.)} \approx 5\,\text{TB} + 500\,\text{GB}
\]

Approximate monthly replica PUT count (assuming 5 MiB average on new writes):

\[
\text{Monthly replica PUT count} \approx
\frac{500\times 1024\,\text{MiB}}{5\,\text{MiB}} = 102{,}400
\]

These are **estimation models**, not unit prices. Multiply each line by **live OSS rates for the exact Region pair, storage class, request tier, RTC, and Transfer Acceleration**, factoring in repeated overwrites, versioning, retries, retention, delete sync, KMS, and lifecycle.

**Note:** A large file rewritten hourly accumulates far more **replicated bytes** per month than the bucket's steady-state size. Measure **write churn**, not just stored GB.

### 12.3. Optimizing Cost Without Breaking DR

1. Filter by **prefix/tag** to replicate only essential data, ensuring no critical objects get skipped.
2. Pick SRR vs. CRR based on **Region-loss tolerance**, not lowest sticker price.
3. Avoid retaining every historical version forever unless required; tune lifecycle carefully.
4. Skip RTC/Transfer Acceleration when RPO doesn't require it or the Region pair lacks support.
5. For hot global downloads, front with **CDN** rather than building extra full-bucket replicas as makeshift caches.
6. Tag buckets by **environment, owner, project, cost center**; set budgets, spike alerts, and audit bills.
7. For personal data, enforce legal retention and deletion rules before mirroring files indefinitely across Regions.

## 13. Diagnosing Replication Errors and Verifying Consistency

### 13.1. Common Symptoms Table

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Cannot create replication rule | Missing RAM action, source/dest versioning mismatch | `oss:PutBucketReplication`, bucket versioning, role trust |
| RAM user cannot see custom role | Missing RAM role list permission | `ram:ListRoles` and account scope |
| Rule Enabled yet destination stays empty | Prefix mismatch or historical backfill disabled | Inspect effective rule/filter; test new matching object |
| Source object replicated from another rule won't propagate | Chained replication unsupported | Check provenance; configure A→C directly |
| Historical progress stuck at 0% | Scanning huge object count or bad role | Check usage, logs, and replication permissions |
| Fails only on SSE-KMS files | Missing KMS replicate flag or key permissions | Source encryption, destination KMS key ARN/policy |
| PUT succeeds at A, immediate HEAD at B gets 404 | Normal async replication lag | Retry/backoff; check progress and RPO |
| Old files missing at destination | `Replicate Historical Data = No` | Check rule config and backfill plan |
| Existing key overwritten at destination | Historical/incremental collision | Destination versioning and write audit |
| DELETE at A doesn't delete at B | Delete replication disabled | Check unversioned/versioned delete policy |
| Deleted object still leaves old versions | Versioning inserted delete marker | List versions/delete markers |
| Source deletes version yet destination keeps it | Permanent delete replication off | Often the intended DR behavior |
| Destination refuses delete despite delete sync | Retention/WORM lock protecting it | Inspect WORM settings and retention period |
| Destination lacks CORS or Bucket Policy | Bucket-level settings don't replicate | Configure destination bucket separately |
| Storage class/lifecycle differs from source | Class transitions/lifecycle don't replicate | Configure destination lifecycle per retention |
| CRR abnormally slow | Bandwidth/QPS, tiny object count, Region distance | Progress, backlog, metrics, support quotas |
| DR app gets 403 reading object | Wrong destination policy, KMS, or endpoint | App RAM role, KMS policy, encryption state |
| RTC unavailable | Unsupported Region pair or quota | Check RTC docs and regional support |
| Bill spikes after enabling CRR | Replication traffic, destination storage/PUTs, KMS/RTC | OSS bills, object churn, transfer pricing |

### 13.2. Distinguishing "In Flight," "Filtered," and "Failed"

When **`reports/2026/nov.csv`** hasn't appeared at destination, check in order:

1. Confirm the object **actually exists at source** with exact key, version, and encryption state.
2. Confirm the rule is **Enabled** with the right target bucket/Region.
3. Check the key against **prefix/tag filters** (remember prefixes are not wildcards).
4. Check whether the object existed **before rule creation** and whether historical backfill was enabled.
5. Check whether the object itself arrived as a **replica from another rule** (chaining unsupported).
6. Inspect historical and incremental progress before declaring failure prematurely.
7. Check RAM role permissions, destination bucket policy, and KMS key/permissions.
8. Verify supported storage classes, WORM/lifecycle interactions, and quotas.
9. With evidence gathered, open an Alibaba Cloud Support ticket citing rule ID, buckets, Regions, key, and timestamps (never secrets).

For **`AccessDenied`**, distinguish **replication role failures** writing replicas from **application role failures** reading replicas. They use separate identities and policies—adding permissions to the wrong one fixes nothing.

### 13.3. Never Verify Consistency by Total Byte Size Alone

Two buckets with identical total bytes can hold **different keys**. A versioned bucket can weigh more due to noncurrent versions while current contents match. A DR bucket intentionally blocking delete replication will hold more objects than source.

Maintain:

- **Key manifest:** critical keys with expected versions, sizes, and hashes where available.
- **Cutoff timestamp:** compare only objects older than the confirmed replication watermark.
- **Checksum/CRC:** verify contents, not ETag alone.
- **Version/deletion policy:** explain expected deltas in version and delete-marker counts.
- **Exception list:** filtered keys, unsupported classes, permission blocks, intentional DR retention.
- **Reporting and ownership:** clear owner to investigate mismatches.

### 13.4. Checklist When Disabling a Rule

Per OSS FAQ, **Disable Replication** stops copying new changes while **leaving existing destination replicas intact**. Before re-enabling or changing strategies, assess objects written during the pause, historical backfill needs, and policy changes—never assume re-enabling catches up everything automatically without verifying docs and testing.

## 14. Lab: Setting Up SRR and CRR for Product Images and Invoices

**Scenario:** An e-commerce platform stores product images in **`media/`** and PDF invoices in **`invoices/`** on OSS. The Spring Boot app in the primary Region writes objects; the business wants a same-Region reporting copy plus cross-Region DR. Invoices must stay private, versioned, and protected against accidental deletion in the DR Region.

### 14.1. Architecture Requirements

Design three buckets:

| Bucket | Region / Account | Role | App Permissions |
| --- | --- | --- | --- |
| `oss-commerce-primary-lab` | Region A / PROD Account | Source, primary writer | Read + Write for API |
| `oss-commerce-reporting-lab` | Region A / REPORT Account | SRR destination | Read for analyst roles |
| `oss-commerce-dr-lab` | Region B / DR Account | CRR destination | Read-only before failover |

Requirements:

1. **SRR** replicates only **`media/`** and approved report paths; if cross-account, configure source RAM role and destination bucket policy.
2. **CRR** replicates **`invoices/`** and **`media/`** per DR needs.
3. Source and destination for each rule must share **Versioning Enabled**.
4. DR target must not automatically sync **permanent deletions or delete markers** when protecting against accidental deletion and supported by rule options.
5. If SSE-KMS is used, provision a destination KMS key and permissions.
6. Never chain **primary→reporting→DR**.

### 14.2. Task A – Complete Configuration Matrix Before Clicking Enable

| Field | SRR | CRR |
| --- | --- | --- |
| Source bucket | `commerce-primary-lab` | `commerce-primary-lab` |
| Destination | `commerce-reporting-lab` | `commerce-dr-lab` |
| Region | Same Region A | Region B (different from A) |
| Account | Can be cross-account | Can be cross-account |
| Object filter | `media/` | `media/` and `invoices/` |
| Historical data | Assess reporting needs | Yes if DR needs existing objects |
| Versioning | Enabled on both | Enabled on both |
| Delete markers | Per mirroring goal | Do not replicate for DR if appropriate |
| Permanent deletes | Per mirroring goal | Do not replicate for DR |
| Encryption | Per reporting policy | Target-Region KMS key if SSE-KMS |
| Observability | Progress + reporting checks | Progress + RPO/DR alerts |

**Note:** This is a **design matrix**, not an instruction to replicate/delete blindly without checking retention mandates. For regulated invoices, verify deletion rights and cross-Region residency first.

### 14.3. Task B – Deploy Rules in Lab

With an authorized lab account and budget:

1. Create source and both destination buckets using globally unique names.
2. Set Versioning **Enabled** on all three.
3. Upload at least three objects to source **before creating rules**:

~~~text
media/product-a.jpg
invoices/invoice-lab-001.pdf
temporary/do-not-replicate.txt
~~~

4. Create replication roles/policies for same-account or cross-account.
5. Enable SRR/CRR with exact prefixes and historical backfill if desired.
6. Wait for progress; verify `media/` in reporting and `media/` + `invoices/` in DR.
7. Confirm `temporary/` does **not** appear at destination.
8. Upload a new object post-activation and time PUT-to-HEAD availability at destination.
9. Record rule IDs and delete/KMS options immediately after creation.

Without live lab access, document the **paths, policies, and expected test matrix** without incurring costs or touching unauthorized environments.

### 14.4. Task C – Safely Test Versioning and DELETE

Use only an isolated **`replication-test/`** prefix:

1. PUT **`replication-test/item.txt`** with content **v1**.
2. PUT again to the same key with content **v2**; inspect versions.
3. DELETE without specifying `versionId`; observe source creates a delete marker.
4. Observe whether destination receives a matching marker per rule settings.
5. Run **`ListObjectVersions`** to confirm whether v1/v2 remain or were permanently deleted.
6. Never test permanent deletes on real data; only test on synthetic lab objects.

Record a table:

| Action | Source | Mirror Destination | Delete-Protected DR Destination |
| --- | --- | --- | --- |
| PUT v1 | Has v1 | Gets v1 after lag | Gets v1 after lag |
| PUT v2 | v2 current | Gets v2 current after lag | Gets v2 current after lag |
| DELETE without `versionId` | Current is marker | Gets marker if replicated | No marker if disabled |
| DELETE version v1 | v1 deleted if permitted | Deleted if permanent delete synced | Keeps v1 if unsynced |

If live results diverge from expectations, **don't immediately edit/delete rules**; capture screenshots/configs and verify rule mechanics in documentation.

### 14.5. Task D – Measure Replication Lag and Check RPO

Upload 10 small timestamped objects and track destination arrival times. Example hypothetical dataset:

| Object | Source PUT Time | Seen at Destination | Lag |
| --- | --- | --- | --- |
| `img-001` | 10:00:00 UTC | 10:00:32 UTC | 32 sec |
| `img-002` | 10:01:00 UTC | 10:01:48 UTC | 48 sec |
| `img-003` | 10:02:00 UTC | 10:03:25 UTC | 85 sec |
| `img-004` | 10:03:00 UTC | 10:03:41 UTC | 41 sec |

These are **synthetic illustrative figures**, not Alibaba Cloud benchmarks. Chart or compute min/max/p95 lag on larger samples. Note:

- Lag fluctuates with load; p95 across 10 objects **cannot** validate production SLAs.
- Historical backfill often runs slower than incremental sync.
- Bounded 10-minute targets apply only to supported Region pairs with active RTC.
- Set alert thresholds below target RPO so ops has lead time to react.

### 14.6. Task E – Runbook-Level Failover Drill

Assume Region A loses connectivity at **14:30 UTC**, confirmed replicas reach **14:24 UTC**, target RPO is **10 minutes**, and target RTO is **60 minutes**.

Answer:

1. Are all objects up to 14:24 guaranteed present? Which objects must be verified?
2. What risk applies to writes between 14:25 and 14:30?
3. How must API, ALB, RDS, RAM/KMS, DNS, and CDN be prepared in Region B?
4. When is B promoted to single writer?
5. How do you prevent A and B from both writing once A recovers?
6. How do you fail back without overwriting new objects written in B?

**Expectations:** verify data watermark and dependencies, authorize failover, cut apps over to Region B, track missing objects, and execute controlled reconciliation/failback before returning to A.

### 14.7. Task F – Cost and Security Estimate

Calculate cost components:

- Replica storage across Regions A/B.
- PUT requests and replication traffic.
- KMS, RTC, Transfer Acceleration if enabled.
- Logging/monitoring/backups, versioning, and object lifecycles.

Security checks:

- PROD app writes only to source bucket.
- DR destination stays private; standby app is read-only.
- Source role holds zero admin rights on unrelated buckets.
- Cross-account destination Bucket Policy permits only the exact principal.
- Audit logs record rule changes, object deletes, and permission edits.

### Lab Completion Criteria

Submit the three-bucket diagram, SRR/CRR rationale, rule and delete-policy matrix, explanation/evidence of replicated vs. excluded keys, version/delete-marker results, lag report, failover/failback runbook, RPO/RTO analysis, and cost/security table. All actions must stay within **authorized lab boundaries**.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating SRR as off-Region backup | Regional outage hits both buckets | Use CRR for Region-loss DR |
| Assuming CRR is synchronous | Immediate reads in B after PUT in A return 404 | Design for eventual consistency and lag |
| Treating replication as undeletable backup | Deletes/lifecycle propagate to target | Tune delete policy, versioning, WORM/backups |
| Omitting historical backfill yet expecting old files in B | Missing historical dataset | Enable backfill appropriately |
| Backfilling into a populated destination bucket | Colliding keys get overwritten | Use empty buckets or versioning/backups |
| Using glob `*` in prefixes | Rule filters incorrectly | Use clean prefix like `invoices/` |
| Mismatched bucket versioning states | Rule creation fails | Align versioning on both buckets first |
| Letting apps PUT same keys in both A and B | Conflicts and unpredictable versions | Single writer + controlled failover |
| Chaining A→B→C | Replicas from A stop at B | Configure direct A→C |
| Assuming Bucket Policy/CORS auto-copy | DR 403s or broken frontends | Configure destination bucket independently |
| Omitting KMS keys/roles in Region B | Objects replicate yet cannot decrypt/read | Configure roles, keys, and key policies |
| Treating Latest replication time as guaranteed RPO | Inaccurate recovery claims | Measure lag, verify objects, check SLAs |
| Assuming RTC covers every Region | Unavailable or miscalculated cost | Check supported pairs/RTC limits |
| Calling replication free | Rising traffic, PUT, KMS, and storage bills | Budget per SRR/CRR pricing |
| Short lifecycle in DR bucket | Old versions purged before incidents are noticed | Match retention to recovery goals |
| Checking only `Status = Enabled` | Bad roles or 0% progress go unnoticed | Check source/dest objects and events |
| Failing back the instant Region A recovers | Overwrites fresh objects created in Region B | Reconcile and reverse-sync safely |

## 16. Self-Check Questions

**1. How do SRR and CRR differ?**

SRR replicates between buckets in the **same Region**, CRR between buckets in **different Regions**; both are asynchronous and work same-account or cross-account.

**2. Does CRR guarantee an object exists in Region B as soon as PUT succeeds in Region A?**

No. CRR is asynchronous; wait for replication or confirm via HEAD/GET at destination.

**3. Why enable versioning on both source and destination?**

To preserve versions, enable recovering prior revisions, and handle delete markers. Replication requires identical versioning states on both buckets and forbids suspended state when creating rules.

**4. In unversioned buckets with PUT-only replication, does a source delete remove the destination object?**

No—if the rule strictly replicates additions/updates, source deletes do not propagate.

**5. With versioning on, how does DELETE without `versionId` differ from DELETE with `versionId`?**

Unversioned DELETE inserts a delete marker; versioned DELETE permanently erases that exact version if permitted.

**6. Why can't you assume "Replicate additions only guarantees no delete markers" across every rule?**

Marker and permanent-deletion sync carry dedicated Console/protocol controls; verify checkboxes, live rule config, and test on a lab key.

**7. Why avoid replicating permanent deletions when destination serves as anti-accident DR?**

Deleting a version at source could wipe out the recovery copy at destination.

**8. Do rules A→B and B→C propagate A's objects to C?**

No. OSS does not re-replicate incoming replicas; configure A→C directly.

**9. Does replication copy Bucket Policy, CORS, lifecycle, and static website settings?**

No. Configure those independently at destination.

**10. If SSE-KMS objects fail to appear at destination, what should you check?**

Verify KMS replication is enabled on the rule, source/destination roles, destination KMS key, and key policies.

**11. Does RTC guarantee every object in every Region replicates under 10 minutes?**

No. RTC covers only supported Region pairs once active and within limits, targeting **99.99% of newly written objects** within 10 minutes—not 100% globally.

**12. How do RPO and RTO differ?**

RPO measures tolerable time-window data loss; RTO measures total service recovery time. Replication lag is only one part of RTO.

**13. If historical progress stays at 0% for a long time, is the job definitely broken?**

Not necessarily. Progress can pause while OSS scans massive object counts, or a role may be misconfigured. Check usage, logs, permissions, and elapsed time.

**14. Why must failback reconcile data?**

Region B likely received new writes during DR while A holds stale state; switching straight back to A risks losing or overwriting data.

**15. Does replication replace independent backups?**

No. Accidental edits/deletes can propagate; versioning, WORM, independent backups, and restore drills remain essential.

## 17. Glossary

| Term | Meaning |
| --- | --- |
| **OSS** | Alibaba Cloud Object Storage Service |
| **Object key** | Unique logical path/name of an object inside a bucket |
| **Bucket** | Object container residing in a Region |
| **SRR** | Same-Region Replication across buckets in one Region |
| **CRR** | Cross-Region Replication across buckets in different Regions |
| **Source/Destination** | Origin bucket / target replica bucket |
| **Replication rule** | Configuration defining filters, target, policies, encryption, and synced actions |
| **Historical replication** | Backfilling objects created prior to enabling the rule |
| **Incremental replication** | Syncing ongoing new writes and updates |
| **Async / Eventual consistency** | Non-blocking replication where destination catches up after lag |
| **Replication lag** | Elapsed time from source write to destination readability |
| **RPO** | Recovery Point Objective, acceptable data-loss window |
| **RTO** | Recovery Time Objective, target service recovery duration |
| **Versioning** | Retaining multiple revisions of an object key |
| **Delete marker** | Marker recording logical deletion in a versioned bucket |
| **Permanent deletion** | Irreversibly removing a specific object version |
| **Lifecycle** | Rules transitioning classes or expiring objects/versions over time |
| **RTC** | Replication Time Control for supported CRR Region pairs |
| **Transfer Acceleration** | Conditional, billed feature accelerating long-haul transfers |
| **RAM role** | Identity assumed by OSS replication service |
| **Bucket Policy** | Resource policy allowing/denying bucket/object access |
| **SSE-OSS/SSE-KMS** | Server-side encryption using OSS or KMS keys |
| **WORM** | Write Once, Read Many immutability during retention |
| **Cutover/Failover** | Switching workloads to the DR environment |
| **Failback** | Returning from DR to primary after recovery |
| **Single writer / split-brain** | One authoritative writer vs. conflicting concurrent writers |
| **SMQ/Event notification** | Mechanism delivering object change and replication events |

## Official References

The sources below come from **Alibaba Cloud Documentation Center**, referenced against **2026** updates. Permissions, features, Region pairs, pricing, and quotas change over time; verify against Console and docs for your exact account/Region.

1. [OSS – Data replication overview: SRR and CRR](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-2/).
2. [OSS – Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/).
3. [OSS – Same-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/srr/).
4. [OSS – CRR within the same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account).
5. [OSS – Cross-account cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication).
6. [OSS – Same-account same-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/copy-with-same-account-and-same-region).
7. [OSS – Cross-account same-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/copy-across-accounts-in-the-same-region).
8. [OSS – Replication behavior with versioning, lifecycle, encryption and retention](https://www.alibabacloud.com/help/en/oss/user-guide/crr-in-specific-scenarios).
9. [OSS – Data replication FAQ and troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting).
10. [OSS – Required RAM permissions for data replication](https://www.alibabacloud.com/help/en/oss/user-guide/introduction-to-data-replication-permissions).
11. [OSS – Replication Time Control (RTC)](https://www.alibabacloud.com/help/en/oss/user-guide/rtc).
12. [OSS – Manage replication with ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/replication-1).
13. [OSS – Event notifications and ObjectReplication events](https://www.alibabacloud.com/help/en/oss/user-guide/real-time-processing-file-changes-oss-event-notifications).
14. [OSS – Traffic fees, including CRR traffic](https://www.alibabacloud.com/help/en/oss/traffic-fees).
15. [OSS – Data protection: versioning, backup and WORM](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview).
16. [OSS – Overview, durability and availability](https://www.alibabacloud.com/help/en/oss/user-guide/oss-overview).

**Key takeaway:** **SRR/CRR copies objects to another bucket**—it does not build a full DR application on its own. Explicitly decide **buckets/Regions/accounts, prefixes, versioning, historical backfill, delete markers, KMS, RPO, and costs** before creating rules. Enforce a **single writer**, monitor progress and real objects, protect replicas against accidental deletions, and **drill failover/failback** instead of trusting `Status = Enabled` alone.
