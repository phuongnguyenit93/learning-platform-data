# Storage Classes and Selection by Access Frequency

## 1. Problem Statement: Which Data Needs Instant Access, and Which Can Wait?

An e-commerce system may store **product images** downloaded millions of times per day, **electronic invoices** downloaded by customers a few times a year, **operational logs** used only during incident investigations, and **historical backups** retained for years but almost never read. If all data types use the same storage tier, the system may incur unnecessary expense; if everything is moved to the cheapest tier, the application risks failing to read data when users need it.

Alibaba Cloud **Object Storage Service (OSS)** provides multiple **storage classes** to balance storage price, access frequency, retrieval latency, and data retrieval costs. A storage class is not just a label on a file: changing it can affect how objects are read, restored, and billed.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build and operate applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, security, scalability, monitoring, and cost control. This lesson in the **Object Storage Service** chapter focuses on **Storage classes and selection by access frequency**, grounded in practical Spring Boot, product image, backup, and log scenarios.

After this lesson, learners will be able to:

- Distinguish **Standard, Infrequent Access (IA), Archive, Cold Archive, and Deep Cold Archive**.
- Select an appropriate class from **access frequency, acceptable retrieval latency, expected retention, object size, and redundancy**.
- Explain **64 KB minimum billable size**, **minimum storage duration**, early-deletion charges, data retrieval fees, and temporary restored replicas.
- Distinguish **Archive RestoreObject** from **Archive Direct Read**; recognize when an application needs an asynchronous restore workflow.
- Design **lifecycle rules** based on last-modified or last-access time, controlling prefix/tag/object-size filters and tier transition ordering.
- Inspect metadata/storage classes, build a TCO table, apply RAM least privilege, monitor billing, and design data recovery policies.

> **Scope:** Alibaba Cloud documents the five storage classes above in the September 2026 OSS documentation. ZRS/LRS support, class transitions, restore priorities, quotas, pricing, and APIs may depend on Region and date. Use this material for design decisions and controlled labs; before production, verify pricing and limits in the target Region.

## 2. Where Do Storage Classes Sit in OSS?

A **bucket** belongs to a Region and has settings for redundancy, permissions, lifecycle, versioning, and default storage class. Inside the bucket reside **objects**, each with an object key, content, and metadata; each object carries a storage class based on how it was created or transitioned.

```mermaid
flowchart TB
    CLIENT["Web/mobile and Spring Boot"]
    EDGE["CDN or API service"]
    BUCKET["OSS bucket: commerce-data"]
    STD["Standard: assets/hot/"]
    IA["IA: invoices/recent/"]
    ARC["Archive: logs/history/"]
    COLD["Cold Archive: backups/"]
    DEEP["Deep Cold Archive: retention/"]
    CLIENT --> EDGE --> BUCKET
    BUCKET --> STD
    BUCKET --> IA
    BUCKET --> ARC
    BUCKET --> COLD
    BUCKET --> DEEP
```

The diagram groups by **prefix for illustration**; prefixes do not automatically determine storage class. You must specify the class on upload, use `CopyObject` to convert manually, or configure **lifecycle rules** for OSS to transition objects into the right class. A single bucket can hold objects of multiple classes simultaneously.

**Cloud disk, NAS, and OSS are three distinct storage types:**

| Characteristic | Cloud Disk EBS | File Storage NAS | OSS |
|---|---|---|---|
Interface | ECS block device / filesystem | Network filesystem | Object API by bucket/key |
Access | OS block read/write | Mount and file operations | HTTP/SDK/ossutil |
Operational unit | Disk, partition, filesystem | File/share/mount | Bucket, object, version, metadata |
Hot/cold tiering | Often requires separate disks/backups | Depends on NAS type/tiering | Storage classes + lifecycle rules |
Example | Self-managed DB data disk | Shared directory across ECS instances | Images, logs, documents, backups, media |

OSS storage classes primarily govern **how objects are stored and retrieved**—they do not replace database indexes, transaction locks, or POSIX filesystems. Applications that continuously update parts of a file at arbitrary byte offsets should generally not treat OSS like a standard block disk.

## 3. Five Storage Classes on Alibaba Cloud OSS

| Storage Class | Suitable Access Pattern | Data Retrieval | Minimum Storage Duration | Minimum Billable Size / Object |
|---|---|---|---|---|
**Standard** | Frequent access, instant response required | Real-time | None | Actual size |
**Infrequent Access (IA)** | Occasional reads, still needs instant access | Real-time, retrieval fee may apply | **30 days** | **64 KB** |
**Archive** | Rarely read, can wait for restore or pay for direct read | Restore ~**1 minute**; direct read if enabled on bucket | **60 days** | **64 KB** |
**Cold Archive** | Very rarely read, hours-long wait acceptable | Must restore, ~**1–12 hours** depending on priority | **180 days** | **64 KB** |
**Deep Cold Archive** | Very long-term retention, extremely rare reads, long wait acceptable | Must restore, ~**12 or 48 hours** | **180 days** | **64 KB** |

Retrieval times are **documented estimates**, not hard latency SLAs for every object at every moment. Colder classes may offer lower **storage unit prices per GB-month** while incurring **retrieval/request fees**, and restoring Cold/Deep Cold objects also incurs temporary replica charges. A tiny 1 KB object in IA/Archive/Cold/Deep Cold is still billed for a minimum of **64 KB**.

### 3.1. Standard — Hot Data

Standard is the default class on upload unless another class is specified. It fits product images/logos, CSS/JS, frequently accessed documents, newly published media, data with unknown read patterns, or any workload requiring real-time reads without coordinating restores.

- No minimum storage duration like IA/Archive.
- Billed by actual object size.
- Supports **LRS or ZRS** in applicable Regions.
- Storage may cost more than colder tiers, but avoids retrieval fees specific to colder classes.

Do not move customer-facing assets to Archive just because the CDN currently enjoys a high cache HIT ratio: on cache misses, purges, or deployments, the origin still needs to serve images/files promptly.

### 3.2. Infrequent Access (IA) — Rarely Read, Needed Immediately

IA suits data fetched infrequently that must still be returned immediately when requested: recent backups, on-demand accounting records, older rarely viewed images, or retained records that cannot wait for a restore job.

- **Real-time access**, though **reads incur retrieval fees** alongside standard request/traffic charges.
- **30-day minimum storage duration**: deleting or transitioning classes early still incurs charges for the remaining period.
- **64 KB minimum billable size/object**: millions of tiny objects can inflate billable capacity far beyond raw data size.
- Supports **LRS and ZRS** where supported by the Region.

IA is not a good choice merely because data is "infrequently accessed" if objects only live 2–7 days or get read repeatedly during traffic spikes. When read volume rises, retrieval fees can make total cost higher than Standard.

### 3.3. Archive — Long-Term Storage with Optional Direct Read

Archive targets old media, financial records, legal documents, research imagery, or long-term logs queried infrequently. Features include:

- **60-day minimum storage duration**, **64 KB/object** minimum billable size.
- By default, read via **restore** to create a readable temporary copy; restore time is typically around **1 minute**.
- **Archive Direct Read** enables real-time reads of unrestored Archive objects **if enabled on the bucket**; this carries separate retrieval pricing.
- Supports **LRS and ZRS** in supported deployments.

Do not equate "Archive supports direct read" with "Archive always behaves like Standard." Direct read must be explicitly enabled and comes with distinct limits and pricing; for growing read traffic, Standard or IA can be more economical.

### 3.4. Cold Archive — Cold Data with Hour-Scale RTO

Cold Archive suits long-term backups, rarely used raw video, compliance records, or data for infrequent periodic recovery.

- **180-day minimum storage duration**, **64 KB/object** minimum billable size.
- **Does not support Archive Direct Read**: must call restore before reading/downloading data.
- Restore priority tiers: **Expedited** typically within 1 hour, **Standard** ~2–5 hours, **Bulk** ~5–12 hours.
- Incurs **restore request fees, capacity retrieval fees, and temporary restored replica fees** per pricing schedule.
- Documented as supporting **LRS**; do not infer ZRS support just because Standard objects in the same bucket use ZRS.

If an API must respond within 200 ms, Cold Archive cannot be the sole data source. Designs must include a hot tier or an accepted request-then-restore workflow.

### 3.5. Deep Cold Archive — Extremely Cold Data

Deep Cold Archive is intended for data retained very long-term and accessed rarely or almost never: static legal archives, historical research data, compliance archives, or last-resort backups.

- **180-day minimum storage duration**, **64 KB/object** minimum billable size.
- Must restore before reading; **Expedited** priority typically ~12 hours or **Standard** ~48 hours.
- Incurs retrieval request, retrieval capacity, and temporary replica charges; consider regional restore quotas/throughput limits.
- **LRS** per product specification at time of reference.

Deep Cold Archive is **unsuitable** as the default bucket class for newly uploaded files that applications read regularly. Choose it only when recovery SLAs tolerate multi-day waits and retrieval costs are factored into TCO.

## 4. The Hot → Cold Axis and Initial Decisions

```mermaid
flowchart LR
    HOT["Standard<br/>Real-time, frequent reads"]
    WARM["IA<br/>Real-time, infrequent reads"]
    ARCH["Archive<br/>~1-min restore or direct read"]
    COLD["Cold Archive<br/>Hours-scale restore"]
    DEEP["Deep Cold Archive<br/>12/48-hour restore"]
    HOT -->|"Less frequent reads"| WARM
    WARM -->|"Longer retention"| ARCH
    ARCH -->|"Rare retrieval"| COLD
    COLD -->|"Extremely rare retrieval"| DEEP
```

This diagram shows a **common design progression**; it does not imply every transition between classes or redundancy modes is supported in every Region. Lifecycle supports permitted transition paths across LRS/ZRS and minimum intervals; moving back from cold to hot may require `CopyObject`, restore, or other documented mechanisms.

### 4.1. Six Decision Questions

1. **Read frequency:** how many GETs per week/month/quarter does an object receive? One cold object does not represent the entire bucket.
2. **Urgency:** must data return immediately, or are 1-minute, 5-hour, or 48-hour waits acceptable?
3. **Expected lifespan:** do objects live days, months, or years? Could they be deleted/overwritten before the minimum duration?
4. **Size and count:** are there millions of small files under 64 KB?
5. **Fault-tolerance needs:** is LRS or ZRS required, must data survive a zone failure, is cross-region DR needed?
6. **Total cost:** what is storage + operations + retrieval + restore + temporary replica + traffic + lifecycle + backup/monitoring?

A sensible starting rule is **Standard when access patterns are uncertain**; measure real usage and transition via lifecycle instead of locking fresh data into slow-restore tiers upfront.

## 5. Access Frequency Is Not the Only Criterion

| Object Group | Actual Frequency | Max Read RTO | Retention | Candidate Class |
|---|---|---|---|---|
Active product images | Many times/day | Tens–hundreds of ms at app layer | While product is active | Standard + CDN |
Discontinued product images | Maybe a few times/month | Still needed immediately on old pages | Many months | Standard or IA after measuring fees |
Prior-year invoice PDFs | Rarely read | May need instant download on customer request | Per accounting policy | IA if rarely read and objects are large enough |
Last month's logs | A few times during incidents | Minutes-long wait acceptable | 6–12 months | IA or Archive |
Old backups for DR drills | Very rare | Hours-scale RTO | 1–3 years | Archive/Cold Archive per RTO |
Long-term compliance docs | Almost never | 48-hour wait acceptable | Many years | Deep Cold Archive, controlled retention |
Temp files from import job | Created and deleted after 1 day | Real-time while job runs | 24 hours | Standard, lifecycle expiration |
10 million 2 KB JSONs | Rarely read | Depends on use case | Many months | Consider Standard or logical bundling before IA |

Frequency is **per object**, not merely total bucket GETs: in an image bucket, 1% of images may account for 90% of reads. Rules scoped by **prefix/tag/last-access** or explicit categorization therefore beat a blanket "move all images to Cold Archive after 30 days" policy.

### 5.1. Distinguish Access Latency from Application Latency

Standard/IA serve objects in real time, yet end-to-end response time still depends on Region, endpoint, TLS, user network, object size, and CDN. Archive/Cold/Deep Cold add a **data preparation stage** when unrestored. Lower cold-tier pricing does not speed up database queries or Spring Boot HTTP handling.

### 5.2. Durability, Availability, and Redundancy

**Durability** is the probability that data is not lost; **availability** is the ability to read/write when needed—they are not synonymous. OSS offers:

- **LRS (Locally Redundant Storage):** multiple replicas within one zone; an entire zone outage can make data temporarily unavailable.
- **ZRS (Zone Redundant Storage):** distributes data across multiple zones within a Region, via product-supported dual-zone or multi-zone schemes; improves single-zone fault tolerance.
- **Standard, IA, Archive** support ZRS/LRS depending on Region and conditions.
- **Cold Archive, Deep Cold Archive** are documented with LRS. Transitioning from Archive ZRS down to Cold Archive can alter redundancy level; review risks before setting lifecycle rules.

ZRS **is not a cross-region backup**, nor does it protect against accidental deletion, bad overwrites, or account compromise. High-value data across storage classes still needs versioning, Object Lock/WORM, independent backups, and tight RAM permissions.

## 6. Configuring Storage Classes: Bucket Default vs. Object Class

When creating a bucket in the OSS Console, you choose a **default storage class** (usually Standard) and redundancy type. The bucket's default class is set at creation and **cannot be directly changed afterward** per bucket-creation documentation updated in 2026. However, individual objects inside can use different classes via:

- Passing the `x-oss-storage-class` header on upload where supported by the API/method.
- Converting an object's class via **`CopyObject`** with a valid target storage class and source/target conditions.
- Configuring **lifecycle rules** so OSS automatically transitions classes by age or last-access time.

Example object layout:

```text
Bucket: commerce-objects-prod
  public/images/new/product-42.webp         -> Standard
  private/invoices/2026/order-10021.pdf      -> IA
  logs/access/2026/08/01/part-001.gz         -> Archive
  backups/monthly/2025-12.tar.gz             -> Cold Archive
  retention/2018/contracts/year-2018.tar     -> Deep Cold Archive
```

This illustrates **classification by purpose**, not a prescription that every old image or invoice belongs in those exact classes. Storage class belongs to the **object**, not inferred from folder names; a single prefix can contain objects of different classes.

When versioning is enabled on an OSS bucket, each version can have its own age and storage class. Overwriting an object key with a new version does not make noncurrent versions disappear or stop accruing charges.

## 7. Biggest Economic Mistake: Tiny Objects and Minimum Duration

### 7.1. 64 KB Minimum per Object

For IA, Archive, Cold Archive, and Deep Cold Archive, the minimum billable size is **64 KB per object**. Standard bills by actual size.

Example: one million small JSON files, **4 KiB** each:

```text
Actual total data:
  1,000,000 × 4 KiB = 3.815 GiB (approx.)

Minimum billable capacity in IA/cold classes:
  1,000,000 × 64 KiB = 61.035 GiB (approx.)

Inflation factor: 64 / 4 = 16x
```

A class with a lower GB-month rate than Standard can still cost more for tiny objects like these. Also factor in request charges for creating, downloading, transitioning, and deleting objects.

**Should small files be bundled?** For data like old logs or historical JSONs typically restored in batches, packing into Parquet/JSONL/compressed tar can cut object count and cost. You must maintain manifests, indexes, checksums, and access control; if business logic needs low-latency random reads of single items, packing into huge archives can raise read/restore costs.

### 7.2. Minimum Storage Duration and Early Transition/Deletion Fees

| Class | Minimum Storage Duration | Common Triggers for Early Charges |
|---|---|---|
Standard | None | No class-based early-deletion charge |
IA | 30 days | Changing class or deleting after 5 days |
Archive | 60 days | Deleting/transitioning after 20 days |
Cold Archive | 180 days | Moving to another tier after 90 days |
Deep Cold Archive | 180 days | Deleting after 30 days due to test mistake |

Example: a 1 GiB object transitions into IA and is deleted **10 days** later. Besides the 10 days already incurred, the system bills for the shortfall needed to satisfy the **30-day** minimum per product rules. Deleting an object **does not waive** billing obligations for the remaining minimum storage duration.

This is why lifecycle transitions must not be guessed arbitrarily, such as Standard day 10 → IA day 20 → Archive day 25: IA barely existed for 5 days before transitioning again, triggering fees for the 25 days short of its minimum duration.

## 8. Selecting Classes per Workload: Design Matrix

| Requirement | Primary Priority | Candidate Choice | Metrics to Measure |
|---|---|---|---|
Serve product images with CDN | Real-time reads, low origin latency | Standard | CDN HIT/MISS, OSS GETs, egress |
Contract PDFs still occasionally queried | Real-time retrieval despite low reads | IA after stabilization period | GETs/month, retrieval GB |
Recent logs for observability | Immediate search/incident response | Standard or IA | Investigation time and query needs |
Older logs past frequent query window | ~1-minute wait acceptable | Archive | Restore/batch retrieval demand |
Periodic backups rarely restored | Hours-scale RTO | Cold Archive | Restore time, bandwidth, and fees |
Multi-year compliance archiving | 12–48 hour wait acceptable | Deep Cold Archive | Retention, WORM, restore testing |
24-hour intermediate job files | Instant read, deleted quickly | Standard | Object lifetime, request count |
Millions of objects under 64 KB | Avoid minimum-billable inflation | Standard or pack before tiering | Object-size histogram |
Unpredictable historical user downloads | Fast readiness needed | IA or Standard, last-access lifecycle | GETs/GB and access-log freshness |

Do not hardcode fixed GB-month rates into design matrices because prices vary by Region, redundancy, date, and contract. For critical data, verify **security and RTO** before optimizing storage unit price.

## 9. Cost Model: More Than Storage Price per GB-Month

Cost components to include in decisions:

| Cost Item | What Triggers It? | Why It Affects Tier Selection |
|---|---|---|
**Storage capacity** | GB stored by class, duration, LRS/ZRS | Colder tiers typically have lower storage rates |
**Minimum billable size** | IA/Archive/Cold/Deep objects under 64 KB | Millions of tiny objects inflate billable capacity |
**Minimum storage duration** | Deleting/transitioning before 30/60/180 days | Shortfall capacity charge for remaining days |
**PUT/COPY/GET/LIST requests** | Uploads, downloads, lists, metadata, API calls | Request rates differ across storage classes |
**Data retrieval** | Reading IA, restoring Archive/Cold/Deep, or Archive Direct Read | Frequent reads can make cold tiers costlier than Standard |
**Restore requests** | Submitting restore jobs for frozen data | Especially significant with high object counts |
**Temporary restored replica** | Temporary copy created when restoring Cold/Deep Cold | Billed concurrently alongside the cold-tier copy |
**Network egress** | Outbound to Internet or billed network paths | Transfer fees do not vanish when switching classes |
**Lifecycle transition/deletion** | Rules auto-transitioning/deleting objects | Can incur request fees even without rule-config fees |
**CDN/processing/replication/logs** | Caching, image processing, cross-region, access logs, CRR | Must calculate whole-architecture TCO |

### 9.1. Conceptual Formula

For a group of objects in the same class over a time window:

```text
Total cost
  ≈ Billable storage GB × Storage rate × Time
   + Request count × Request price
   + Retrieved GB × Retrieval price
   + Restore request/retrieval charges (if any)
   + Temporary replica storage (if any)
   + Early-deletion/minimum-duration charges (if any)
   + Internet/network transfer
   + Extra services (CDN, processing, cross-region replication, logs)

Billable storage size:
  Standard: actual object size
  IA, Archive, Cold Archive, Deep Cold Archive:
    max(object size, 64 KB) per object
```

**Do not treat illustrative prices as real rates.** A learning exercise might assume Standard at \$0.020/GB-month, IA at \$0.010/GB-month, and IA retrieval at \$0.010/GB read. With 100 GB of data read once in full per month:

```text
Hypothetical example — NOT Alibaba Cloud pricing:
  Standard storage: 100 × 0.020 = $2.00/month
  IA storage:       100 × 0.010 = $1.00/month
  IA retrieval:     100 × 0.010 = $1.00 for one full read
  IA total:         $2.00 (excluding requests/network)

  If read in full twice:
    IA = 1.00 + 2 × 1.00 = $3.00
    Standard = $2.00
```

This shows the **break-even point depends on actual retrieved GB**, not just GET count. Reading 1% of an object differs from downloading the whole file; for Archive Direct Read, you must also check how the service meters byte **Ranges** when the connection opens.

### 9.2. Using Real Telemetry to Find the Break-Even Point

1. Gather average stored GB, **object size distribution**, and data age.
2. Group by prefix, owner, and use case; measure GETs/Range-GETs and actual bytes returned.
3. Document RTOs, emergency retrieval needs, customer SLOs, and DR drill frequency.
4. Pull pricing for the **exact Region, redundancy, billing period**, and request/retrieval tiers.
5. Model expected cost per class under both normal load and a bulk-read event.
6. Offset savings against transition costs, temporary replicas, requests, backups, replication, and monitoring.
7. Pick a class, pilot it, monitor actual bills, and revise assumptions if traffic diverges.

### 9.3. What Happens When Restoring 100 TB of Very Cold Data?

A DR event can suddenly demand massive reads from Cold/Deep Cold storage. Cost is not only the per-GB restore fee: there are restore throughput quotas/allocations, 1–48 hour waits, temporary replica storage, egress, ECS compute for processing, and operational time. If RTO is just 2 hours, **Deep Cold Archive cannot hold the sole copy of urgently needed data**; you need a hot tier/secondary backup or a different DR design.

## 10. Distinguishing Archive Direct Read from Restore Mechanics

**Archive Direct Read** is a bucket-level feature allowing reads of unrestored **Archive** objects without calling `RestoreObject` first. Key characteristics:

- Applies **only to Archive**, not **Cold Archive or Deep Cold Archive**.
- Requires enabling **Real-time Access of Archive Objects** on the bucket per product documentation.
- Carries a dedicated **Archive Direct Read retrieval capacity fee**, typically higher than restore-then-read for large single reads.
- Documentation allows operations such as `GetObject`, `CopyObject`, and certain image processing when enabled.
- The `archive_direct_read_size` field in OSS access logs helps track direct-read retrieved volume.

Example: a customer replays an old archived video that the site needs immediately. Archive Direct Read can be evaluated, yet if repeated downloads occur, retrieval charges may outweigh lower storage rates. An alternative is copying/promoting hot content back to Standard or keeping public delivery copies in a hot tier while retaining archival masters in Archive.

### 10.1. Range Reads Also Affect Billing

Per Archive Direct Read documentation, billable retrieval size is determined by the byte range requested when the HTTP connection is established. A client closing the connection early **does not necessarily reduce** the metered size for that range. Requesting 100 MB while consuming only 1 KB does not turn the retrieval charge into 1 KB. For image processing, metering may be based on the source image object rather than the smaller output thumbnail.

Always measure request patterns, Ranges, media player behavior, and CDN caching before exposing Archive Direct Read to end users.

## 11. RestoreObject: States, Wait Times, and Charges

For frozen objects, **restoring does not change the storage class**. It creates a **readable temporary copy for a defined period**, after which the copy expires and the object returns to its unrestored state.

```mermaid
stateDiagram-v2
    [*] --> Frozen
    Frozen --> Restoring: RestoreObject
    Restoring --> Restored: Temporary copy ready
    Restored --> Frozen: Copy validity expired
    Frozen --> [*]: Object deleted per policy
```

| Class | Restore Priority | Typical Duration | Temporary Readable Window |
|---|---|---|---|
Archive | Default | ~1 minute | **1–7 days** |
Cold Archive | Expedited | Within ~1 hour | **1–365 days** |
Cold Archive | Standard | ~2–5 hours | **1–365 days** |
Cold Archive | Bulk | ~5–12 hours | **1–365 days** |
Deep Cold Archive | Expedited | ~12 hours | **1–365 days** |
Deep Cold Archive | Standard | ~48 hours | **1–365 days** |

### 11.1. Asynchronous Protocol

1. Read object metadata to inspect its **storage class** and restore status.
2. If frozen, call `RestoreObject` with an appropriate temporary retention window and priority.
3. The initial response may be **HTTP 202 Accepted**: meaning the request was queued, **not that the object is readable yet**.
4. While restoring, poll status periodically with backoff; duplicate requests with the same priority may return **409 Conflict**, which should be handled as a business state rather than spawning infinite jobs.
5. Once restored, read the object via `GetObject` with valid permissions.
6. When the temporary copy expires, the object becomes frozen again; subsequent reads may require another restore.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant API as Spring Boot API
    participant OSS as Alibaba Cloud OSS
    participant JOB as Restore-polling worker
    U->>API: GET /documents/old-42
    API->>OSS: HEAD/GetObjectMetadata
    OSS-->>API: Cold Archive, not restored
    API->>OSS: RestoreObject (priority, days)
    OSS-->>API: 202 Accepted
    API-->>U: 202 + PENDING status and polling URL
    JOB->>OSS: Poll restore status with backoff
    OSS-->>JOB: Restoring
    JOB->>OSS: Next poll
    OSS-->>JOB: Restored
    U->>API: GET /documents/old-42 (once ready)
    API->>OSS: GetObject
    OSS-->>API: Content
    API-->>U: Download or controlled signed URL
```

This sequence illustrates an application design; `/documents/old-42` is an example route, not an OSS API. Production workflows require idempotent queues/jobs, timeouts, resumability, read authorization enforcement, auditing, and user notifications.

### 11.2. Restore Time Is Not Download Time

A Cold Archive object restored after 3 hours still has to **transfer bytes** from OSS to the consumer. For a 100 GB file, OSS throughput, network bandwidth, egress fees, and application processing speed further determine total time until the user receives the file. When budgeting **RTO**, sum restore queue + data transfer + checksum verification + system startup.

### 11.3. Temporary Replica Fees

For **Cold Archive/Deep Cold Archive**, restored copies generally incur **temporary storage fees** alongside the cold-tier original. Setting replica validity to 365 days for a one-off read wastes substantial money. Choose a fitting window—such as 1–3 days for a single download, or longer if multiple reads are planned during a campaign.

Conversely, setting validity too short causes the object to refreeze and require repeated restores, adding delay and extra fees. Size the window to predictable retrieval patterns.

## 12. Lifecycle Rules: Tiering by Object Age

**Lifecycle** automates transitioning objects to colder classes or expiring them by rule. Core rule components:

| Component | Function | Example |
|---|---|---|
**Filter** | Select objects by prefix, tag, or size | `logs/app/`, tag `retention=long`, size ≥ 64 KB |
**Clock** | Last-modified or last-access baseline | 30 days after last modification |
**Transition** | Move object to another class | Standard → IA |
**Expiration** | Delete after permitted retention window | Expire test logs after 30 days |
**AbortMultipartUpload** | Reclaim incomplete upload parts | Clean stale parts after 7 days |
**Status** | Enable/disable rule | Pause during edits |

**Prefixes match the start of object keys**, not real directory paths. Documented lifecycle rules do not support wildcards, suffix matching, or regex. A prefix `logs/` does not mean `*.log`, and a prefix `prod` can match both `production/...` and `products/...` if naming is sloppy.

### 12.1. Valid Tiering Example Respecting Minimum Durations

A large compressed backup set needing no real-time access, with a **900-day retention plan** (assumed business-approved):

| Age from Last-Modified | Action | Previous Class Minimum Duration Met? |
|---|---|---|
Day 0 | Upload Standard | Start |
Day 30 | Transition IA | Standard has no minimum duration |
Day 120 | Transition Archive | IA held for 90 days ≥ 30 |
Day 240 | Transition Cold Archive | Archive held for 120 days ≥ 60 |
Day 450 | Transition Deep Cold Archive | Cold Archive held for 210 days ≥ 180 |
Day 900 | Expire **only if retention permits** | Deep Cold Archive held for 450 days ≥ 180 |

```mermaid
flowchart LR
    S["Day 0: Standard"]
    IA["Day 30: IA"]
    A["Day 120: Archive"]
    C["Day 240: Cold Archive"]
    D["Day 450: Deep Cold"]
    X["Day 900: Expiration if allowed"]
    S --> IA --> A --> C --> D --> X
```

**This is a conceptual timeline**, not directly importable Alibaba Cloud YAML. Before applying, verify supported transition paths for your bucket's redundancy type/Region, object age calculation, version handling, and restore feasibility against RTO. If regulations mandate 5-year retention, **do not** set expiration at day 900.

### 12.2. Execution Loop Is Asynchronous

OSS typically loads new rules within **24 hours**; lifecycle jobs then run on a daily schedule, usually after **00:00 UTC (08:00 UTC+8)**. Transitions do not happen as synchronous transactions the instant the clock strikes a day boundary. On huge buckets or objects with many versions, processing can take longer; never treat lifecycle as a second-accurate scheduler.

Watch out when setting expiration rules: **deletion takes precedence over transition** if multiple rules match the same point. For instance, if both "transition to IA on day 365" and "expire on day 365" apply, the object can be **deleted**. That is a data-loss misconfiguration, not just a cost mistake.

### 12.3. Updating Lifecycle via API Can Overwrite All Rules

Per documentation, `PutBucketLifecycle` via SDK/API/ossutil **overwrites the entire existing lifecycle configuration**. To add one rule, you must first retrieve all existing rules, merge the new rule, review, and submit the complete set. Do not treat this as an append-single-rule API.

Change workflow:

1. Query and back up existing configuration in controlled IaC/version control.
2. Verify prefix/tag/object-size filters, precedence, delete rules, and minimum durations.
3. Review effects on current/noncurrent versions, Object Lock, retention, and archive restores.
4. Apply on a test bucket and observe behavior after a lifecycle run cycle.
5. Deploy to production via change request; re-verify the full rule set and billing.

Never tweak production lifecycle rules just to shave a few percent off costs without first running a **restore test** on the target data.

## 13. Last-Modified vs. Last-Access: Choosing the Right Clock

| Feature | Last-Modified Time | Last-Access Time |
|---|---|---|
Logic | Age since object was written/modified | Time elapsed since last accessed |
Suitable data | Logs, backups, reports with predictable lifespans | Images/documents with erratic popularity |
Needs access tracking | No | Yes |
Auto-promote IA back to Standard on read | No via this rule type | Optional depending on settings and product conditions |
Expiration rule | Supported | **Not supported** per access-based lifecycle docs |
Deep cold tiering | Per suitable LRS/ZRS transitions | Additional conditions/permissions may apply from Standard/IA to Archive/Cold/Deep |
Risk | Old objects still viewed often get cooled down | Tracker not instantaneously exact; fees and rules depend on access |

**Last-modified:** great for logs ("rarely used after 30 days, audit-only after 180 days"), but risky for older product images that suddenly regain popularity. Avoid naming schemes that cool "all old objects" indiscriminately regardless of traffic.

**Last-access:** requires enabling tracking; OSS initializes last-access timestamps when tracking is enabled and generally updates them **asynchronously within 24 hours**. If the same object is read multiple times in a day, the system may record only the first access in the cycle rather than every GET. Do not use last-access tracking as a per-read audit log.

Documentation permits last-access rules transitioning **Standard → IA** to optionally auto-promote IA back to Standard upon read. This does not mean Archive/Cold/Deep will instantly revert to Standard on a user GET; those tiers require restores or separate conversion workflows. Last-access transitions from Standard/IA into Archive/Cold/Deep may require **requesting feature permission via a support ticket** first.

### 13.1. "Intelligent Tiering" Is a Lifecycle Policy, Not a Sixth Default Class

In current documentation, OSS provides **Intelligent Tiering** through **last-access-based lifecycle rules**. Do not invent a sixth class alongside Standard, IA, Archive, Cold Archive, and Deep Cold Archive. Distinguish the **tracking/tiering automation feature** from the **per-object storage class**.

When access data is lacking, start with clear prefixes and simple age-based rules. Adopt last-access only after validating tracking behavior, fees, promotion rules, and interactions with versioning.

## 14. Permissions, Encryption, Compliance, and Accidental Deletion Protection

Moving data to colder tiers does not automatically make it more secure. OSS protection requires consistent **RAM policies, bucket policies, encryption, versioning, retention, and auditing**.

| Control Layer | Role | Impact on Storage Classes |
|---|---|---|
RAM least privilege | Restricts who can read, write, change class, restore, and delete | Separates lifecycle admin from data-read permissions |
Bucket policy/ACL | Governs object and bucket access | Misconfigured policies still expose IA/Archive objects |
Encryption | SSE-OSS/SSE-KMS per features and requirements | Encryption does not replace bucket/KMS permissions |
Versioning | Keeps prior versions on overwrite/delete | Old versions still occupy space and have their own lifecycle |
Object Lock / WORM | Prevents modification/deletion for mandatory retention period | Prevents lifecycle expiration from overriding retention |
Access logs/ActionTrail | Observes data requests and config changes | Detects abnormal reads/purges/copies/restores |
Cross-region replication/backups | Off-region copies if needed for DR | Reads/writes, target class/redundancy, and replica costs need separate design |

**Durability is not backup:** a ZRS bucket survives a zone failure but will not recover objects deleted by an authorized principal or a bad lifecycle rule. For invoices/compliance records, establish legal minimum retention requirements before permitting `DeleteObject` or expiration.

### 14.1. IAM for Restore Workflows

A worker restoring customer-authorized files needs only the necessary permissions (e.g., `oss:GetObject`, `oss:RestoreObject`, and related metadata permissions) scoped to a **specific prefix**—never `oss:*` on the entire bucket. Listing or batch-restore APIs may need scoped `oss:ListObjects`. Bucket lifecycle modification rights are administrative and should be separated from application runtime roles.

Importantly, permission to restore does not equal permission to view every object's contents. The application layer must still enforce **which user may download which invoice**, rather than relying solely on having a signed URL or knowing an object key.

### 14.2. Permissions and Lifecycle While Frozen

A frozen Cold/Deep Cold object still has metadata and can be deleted if policies allow; "cannot be read immediately" **does not protect an object from deletion**. For legal data, use product-supported WORM/retention mechanisms, separate write permissions from retention-change permissions, and audit every change.

## 15. Controlled Rollout Procedure in the OSS Console

This is a **dependency-ordered guide**; menu labels and quotas may evolve. Before production, verify account, Region, bucket, and exact RAM permissions. Never use a bucket containing real customer data as a testbed for tier transitions or deletions.

### Step 1 — Data Inventory

Catalog object groups including:

- Bucket/Region name and application prefixes/tags.
- Owner, data type, access permissions, required retention, and WORM needs.
- Object count, median/p95 sizes, percentage of objects smaller than **64 KB**.
- Stored capacity, monthly read counts and retrieved bytes, seasonal peaks.
- Retrieval RTO and bulk restore requirements during incidents.
- LRS/ZRS, cross-region replication, backup, and budget constraints.

Do not lump new images, current avatars, logs, and backups into one rule merely because they share a bucket. Where possible, standardize prefixes by data domain early so lifecycle rules and IAM permissions scope cleanly.

### Step 2 — Create a Test Bucket and Select Redundancy

In the OSS Console, pick the right Region, a valid bucket name, **private ACL by default where suitable**, default bucket storage class, and supported LRS/ZRS. Enable encryption, versioning, or Object Lock/WORM if required. Never assume Cold Archive objects inherit ZRS just because the bucket uses ZRS.

For testing, pick a **Standard bucket** for fresh data, then upload test objects under test prefixes:

```text
demo/hot/image-v1.webp
demo/warm/invoice-0001.pdf
demo/archive/log-2026-10.gz
demo/cold/backup-2026-06.tar.gz
demo/deep/retention-2024.tar.gz
```

Every sample file must be synthetic data with no customer info or secrets. Record each object's class, size, last-modified timestamp, checksum, and upload source.

### Step 3 — Configure Narrowly Scoped Lifecycle Rules

In the OSS Console, open the bucket → **Data Management → Lifecycle → Create Rule** per current UI. Target a **specific prefix** rather than the whole bucket when testing one group.

Illustrative descriptive configuration for **long-term backups**:

```yaml
# Desired state for design review.
# NOT the direct format of Alibaba Cloud PutBucketLifecycle API.
rule_name: backup-long-retention-example
enabled: true
filter:
  prefix: "demo/backups/"
  minimum_object_size: "64KB"
clock: last-modified
transitions:
  - at_age_days: 30
    to_class: InfrequentAccess
  - at_age_days: 120
    to_class: Archive
  - at_age_days: 240
    to_class: ColdArchive
  - at_age_days: 450
    to_class: DeepColdArchive
expiration:
  at_age_days: 900
  only_if_retention_policy_allows: true
```

This policy intentionally spaces tier intervals above minimum durations. **Do not copy this YAML into the Console/API**; configure via the Console form or actual API schema. For data legally required for many years, omit expiration or set it to the full compliant period; `demo/backups/` is an example and will not exist unless uploaded.

### Step 4 — Review the Execution Plan

Before enabling:

1. Check which objects match the prefix/tag/size; could any production objects be hit unintentionally?
2. Check overlapping rules that might trigger higher-priority **Delete** actions.
3. Verify every interval satisfies IA ≥ 30, Archive ≥ 60, Cold/Deep ≥ 180 days before transitioning/deleting.
4. Check LRS/ZRS shifts, cold-tier RTOs, and WORM constraints.
5. Cross-check against versioning and noncurrent versions; ensure lifecycle will not wipe recoverable versions.
6. Estimate fees: transition requests, minimum size floors, retrievals, temporary replicas, and early deletions.

### Step 5 — Test Before Scaling Out

Because lifecycle runs daily, do not expect immediate results after clicking Save. Use suitably aged test data or check after a service run cycle, inspecting object metadata/storage class and billing metrics. Do not attempt to spoof timestamps to "force" production rules if unsupported by the product.

### Step 6 — Ongoing Operations

Monitor object counts/GB per class, restore rates, retrieval fees, temporary replica usage, lifecycle errors, and drift against changing access patterns. Assign clear rule owners and require approval before shifting from IA/Archive down to Cold/Deep.

## 16. ossutil Examples for Inspecting and Restoring Objects

Alibaba Cloud provides **ossutil** to inspect metadata and invoke OSS APIs. The commands below use **hypothetical buckets/objects**; authenticate via approved credential methods and never put long-lived AccessKeys into terminal history.

### 16.1. Read-Only Inspection Commands

```bash
# View bucket class / object metadata via ossutil.
ossutil stat oss://example-bucket
ossutil stat oss://example-bucket/demo/hot/image-v1.webp

# View active lifecycle rules (requires oss:GetBucketLifecycle).
ossutil api get-bucket-lifecycle --bucket example-bucket

# Check Archive Direct Read status on bucket.
ossutil api get-bucket-archive-direct-read --bucket example-bucket
```

Object metadata output normally shows `X-Oss-Storage-Class` or an equivalent storage-class field. For versioned objects, check the specific `version ID`; inspecting only the current version's class does not describe older versions.

If the CLI returns AccessDenied, check **RAM metadata-read / bucket policy permissions**; do not hastily attach account-wide admin rights.

### 16.2. Restore Command That May Incur Charges

Run only on approved objects with `oss:RestoreObject` permission:

```bash
# Example: restore a Cold Archive object in a lab.
# Creates a job and may incur retrieval/request/temporary replica fees.
# --tier Standard is the restore priority, NOT converting the class to Standard.
ossutil restore oss://example-bucket/demo/cold/backup-2026-06.tar.gz \
  --days 3 \
  --tier Standard

# Check object status after restore.
ossutil stat oss://example-bucket/demo/cold/backup-2026-06.tar.gz
```

**Verify your ossutil version and exact syntax before running.** `restore` does not permanently change the storage class; `--days 3` sets how long the readable temporary copy persists once restored. When batch-restoring thousands of objects, throttle concurrency, respect regional quotas, and check budgets—never kick off bulk restores just for a "quick test."

### 16.3. Distinguish Restore from Copy-Based Class Conversion

| Operation | Result | Impact |
|---|---|---|
`RestoreObject` | Readable temporary copy; original class unchanged | Restore latency, retrieval fee, temporary storage per class |
`CopyObject` with target class | Object/copy written in new storage class per product rules | Request/read/write and conversion fees; may require restoring cold source first |
Lifecycle transition | OSS changes class automatically when rule matches | Scheduled execution, request/billing rules, and minimum duration |
Delete object | Deletes object/version per policy | Data loss without versioning/backups; minimum-duration charges may still apply |

Do not view `CopyObject` into a new class as a "temporary unlock" like restore. It can affect metadata, ETag, encryption/ACL, versioning, or permissions depending on how the copy runs. Verify outcomes via metadata, checksums, and read tests afterward.

## 17. Spring Boot: Coordinating Hot Object Downloads and Cold Restore Requests

Suppose an e-commerce app stores:

- `products/public/`: product images in Standard, served via OSS/CDN.
- `invoices/customer/`: per-user invoices, rarely accessed but strictly authorized.
- `reports/history/`: historical reports eligible for Archive.
- `backups/`: hourly/daily recovery snapshots; never served directly to customers.

### 17.1. Never Generate Signed URLs Before Authorization

An API flow should follow these steps:

1. Client sends a document ID—**never** letting the client dictate an arbitrary OSS object key.
2. Backend authenticates the user and verifies permissions against the document ID in the database.
3. Backend resolves bucket/key from the trusted internal record.
4. Backend inspects metadata/storage class and restore state when needed.
5. If hot/IA/restored: return bytes or a short-lived signed URL scoped to the right prefix/permission.
6. If frozen: start a restore job, return `202 Accepted` with status, and do not pretend the file is immediately downloadable.
7. Once restored, the client retries; the backend re-verifies authorization **again** before issuing the download path.

```mermaid
flowchart TD
    REQ["GET /api/documents/{id}/download"]
    AUTH{"Authenticated and owns document?"}
    META["Read OSS object metadata"]
    READY{"Object immediately readable?"}
    URL["Issue short-lived signed URL / stream"]
    RESTORE["Create idempotent restore job"]
    PEND["Return 202 PENDING + polling URL"]
    DENY["Return 403/404 per policy"]
    REQ --> AUTH
    AUTH -- "No" --> DENY
    AUTH -- "Yes" --> META --> READY
    READY -- "Yes" --> URL
    READY -- "No" --> RESTORE --> PEND
```

### 17.2. Java Pseudocode Example

This pseudocode illustrates **business logic**, not a directly compilable Java file. Method names must be replaced with the real APIs of your OSS SDK version:

```java
// PSEUDOCODE — not a directly runnable program.
DownloadResult requestDownload(String userId, String documentId) {
    Document doc = repository.findById(documentId);
    authorization.requireReadableBy(doc, userId);

    // bucket/key must come from a trusted record, never raw from client.
    ObjectMeta meta = ossClient.headObject(doc.bucket(), doc.key());

    if (meta.canReadImmediately()) {
        return DownloadResult.ready(
            signedUrlService.createShortLivedGetUrl(doc));
    }

    // At most one active restore job per object/version/priority where appropriate.
    RestoreJob job = restoreJobs.getOrStartIdempotently(
        doc.bucket(), doc.key(), doc.versionId());

    // Separate worker calls OSS RestoreObject and tracks completion.
    return DownloadResult.pending(job.id(), "RESTORING");
}
```

In production Spring Boot apps, consider separating `POST /api/documents/{id}/restore` from `GET /download` so a GET never silently triggers a costly restore job. Admin/user restore endpoints need authentication, auditing, rate limiting, and restore quotas to stop unauthorized or runaway restore costs.

### 17.3. Retry and Notification Flow

- Return `202 Accepted` while restoring, with a job ID and status for client polling.
- Do not poll OSS every 50 ms; use exponential backoff or supported event queues.
- Handle states `FROZEN`, `RESTORING`, `READY`, `FAILED`, `EXPIRED`, and idempotency if users click download repeatedly.
- Communicate **estimated** wait times and fee implications to users; never promise a rigid 1-hour SLA for Cold/Deep Cold.
- Cap retries, monitor failures, and provide an escalation path for urgent recoveries.

### 17.4. RAM Role Integration and Avoiding Static Secrets

Spring Boot on ECS should use an **instance RAM role** and the SDK's Credentials provider (or suitable workload identity on ACK/SAE) to sign OSS requests. Never embed AccessKeys in source code, Java properties, or user-data scripts. Separate the app's read-only role from lifecycle-admin and backup-restore roles; audit every restore and class-conversion request.

## 18. Observing Access Frequency and Actual Costs

Without telemetry, choosing storage classes is guesswork. Collect OSS metrics, access logs/SLS, billing data, and application metrics by **prefix/object family** rather than bucket totals alone.

| Signal | Source / Observation | Decision Supported |
|---|---|---|
Storage bytes per class | OSS/Billing/CloudMonitor where available | Track hot/cold data distribution |
Object count and size histogram | Inventory/batch reports | Spot 64 KB/object minimum fee inflation |
GET count and retrieved bytes | OSS access logs/SLS or metrics | Determine Standard vs. IA break-even |
Archive Direct Read bytes | `archive_direct_read_size` in access logs when enabled | Identify costly direct reads |
Restore requests and priority | OSS API/job logs, app telemetry | Costs, p95 wait times, quotas |
Temporary replica capacity | Billing for Cold/Deep Cold restores | Catch replicas kept too long |
Lifecycle transitions, rule edits | OSS lifecycle, ActionTrail if supported | Detect stalled or overwritten rules |
Early deletion charges | Detailed billing line items | Catch rules violating minimum duration |
Network egress | OSS network/billing/CDN | Separate retrieval fees from transfer fees |
Versioning/noncurrent capacity | Inventory/version listing/billing | Prune versions within legal retention |
Incomplete multipart parts | OSS bucket/multipart reports | Clean orphan parts via lifecycle |
403/404 errors and restore failures | OSS logs + application logs | Distinguish permissions, frozen class, and missing objects |

### 18.1. Suggested Alerts

- **Retrieval fees over budget** on an IA prefix or Archive Direct Read: check if data has turned hot again.
- **Spike in Cold/Deep Cold restores in one day**: could indicate a buggy job, incident, or shifted access pattern.
- **Rising early-deletion charges**: lifecycle violating minimum durations or premature deletions.
- **Object count growing much faster than storage bytes**: likely an explosion of tiny objects.
- **Data transitioned cold yet still needed immediately**: re-evaluate RTO, promote hot copies, or fix rules.
- **Lifecycle rule changed outside maintenance window**: cross-check IAM and IaC history.
- **DR restore drill misses RTO**: upgrade recovery tier or add replication/hot backups.

Never put sensitive document names, signed URLs, AccessKeys, tokens, or customer data into alert payloads or shared logs. For cost reporting, use bucket/prefix aliases and authorized business groups.

## 19. Case Study: Designing OSS for a Learning and Commerce Platform

### 19.1. Data Profiles and Requirements

An enterprise manages these datasets:

| Data Domain | Hypothetical Size | Behavior | Required RTO |
|---|---|---|---|
Product preview images/videos | 3 TB | Hundreds of thousands of GETs/day | Immediate |
Last 12 months of invoice PDFs | 500 GB | Low GETs, customers may request anytime | Immediate |
Historical monthly logs | 10 TB | Mostly for audits/investigations | Minutes to hours |
Monthly DB backups | 6 TB | Quarterly restore drills; urgent during outages | Under 6 hours |
Raw master media kept 7 years | 40 TB | Very rare, scheduled retrieval | 48–72 hours |
Temporary import files | 100 GB/month | Created and deleted within 1–3 days | Immediate while job runs |

### 19.2. Initial Tiering Plan

- **Product preview images/videos:** Standard, fronted by CDN to cut origin hits. Do not cool by file age if older products can still sell well.
- **Invoices:** IA candidate if size and frequency fit, still delivering real-time reads. Enforce per-customer authorization; never use public ACLs for speed.
- **Logs:** Standard during hot investigation window, transitioning to IA/Archive by last-modified with explicit retention and RTO. Never move security logs actively queried by SIEM to frozen tiers.
- **Backups:** Archive or Cold Archive **only after** running restore drills and measuring total download/startup time. If a <6-hour RTO is mandatory during wide outages, Cold Archive standard restore (2–5 hours) **may leave insufficient headroom**; consider keeping a hot backup tier.
- **7-year raw media:** Deep Cold Archive candidate; protect with WORM/retention, confirm 12–48 hour restore workflows and LRS risk.
- **Temporary import files:** Standard with auto-expiration when allowed; never use IA/Cold because lifetimes are too brief.

### 19.3. Pre-Check Before Putting Invoices in IA

Invoices are often small files. If 500 GB consists of millions of tiny PDFs, the 64 KB minimum billable size can make IA counterproductive. Gather **object count and size histograms** first. Also, because customers expect instant invoice downloads, Archive without Direct Read or Cold/Deep Cold poses a UX risk.

### 19.4. Verifying Backup RTO

A 2 TB Cold Archive backup at Standard priority may take hours to restore, followed by downloading to compute, checksum verification, DB import, and log replay. If **total RTO** is 4 hours, relying on a "2–5 hour restore" figure already signals SLA risk. Either maintain a hot backup/replica or choose a faster-restoring tier—never treat lower priority as a free performance trade-off.

## 20. Lab: Lifecycle and Historical Data Retrieval

### 20.1. Objective

In a **test account**, create synthetic datasets across Standard/IA/Archive and model Cold/Deep Cold decisions. Inspect metadata, compare minimum billable sizes, design lifecycle rules, execute a valid `RestoreObject`, and verify that Spring Boot handles frozen objects asynchronously.

### 20.2. Conditions and Guardrails

- Use a test bucket with **non-sensitive data**; never touch production buckets.
- Use a RAM role/user scoped to test object management, lifecycle tests, and restore tests; never attach account-wide admin rights.
- Set budgets and alerts; remember that **moving files to IA/Archive and deleting them minutes later can still incur minimum-duration charges**.
- Before creating Cold/Deep Cold objects, weigh restore fees and wait times; model them in a table rather than incurring real charges if preferred.
- Review regional quotas/constraints and ossutil/SDK versions.

### 20.3. Steps

1. Create a test bucket (Standard), deliberately pick LRS/ZRS, and attach owner/environment tags.
2. Upload synthetic files of **4 KiB, 100 KiB, and 10 MiB** under test prefixes.
3. Run `ossutil stat` to record `X-Oss-Storage-Class`, `Content-Length`, last-modified, and ID/version if present.
4. Calculate billable capacity when moving 1 million 4 KiB files to IA versus Standard.
5. Build a class-selection table for hypothetical GET frequencies: 1/day, 1/month, 1/quarter, almost never.
6. Design a last-modified rule at 30/120/240/450/900 days; justify how each gap meets minimum durations.
7. On the test bucket, configure a rule with a **very narrow prefix** or review it while disabled; verify the full rule set before saving.
8. Create a test Archive object via an authorized path, invoke restore, watch status move frozen → restoring → restored, and read it once ready.
9. Inspect Archive Direct Read on the bucket and **leave it disabled** unless your exercise specifically approves its goal and cost.
10. Simulate a Spring Boot endpoint returning `202 PENDING` for unrestored objects and `200/signed URL redirect` once ready and authorized.
11. Check usage/cost by class and draft a hypothetical total across storage + requests + retrieval + temporary replicas.
12. Clean up lab resources properly, checking for remaining duration charges and incomplete multipart parts; save lab notes.

### 20.4. Submission Summary Template

| Section | Required Output |
|---|---|
Classification | Table of all 5 classes and selection rationale |
Cost | Standard vs. IA comparison for 1 million tiny objects |
Minimum duration | Verification of 30/60/180-day rules avoiding early-deletion fees |
Restore | Recorded `202/READY` states and incurred costs |
Lifecycle | Prefix/tag scope, full rule set, transition/expiration order |
RTO | Sum of restore + transfer + verification + app startup |
Security | Least-privilege role, private bucket, no leaked signed URLs or STS |
Observability | Metrics and alarms to watch in production |

## 21. Common Misconceptions

| Misconception | Reality |
|---|---|
"Storage class only changes the $/GB price." | It also affects retrieval fees, minimum duration, availability, and restore times. |
"Cold Archive reads immediately like Standard." | Cold/Deep Cold must be restored before reading. |
"Archive can never be read directly." | Archive offers Direct Read if enabled and you accept its separate fees. |
"Archive Direct Read works on Deep Cold." | Applies only to Archive, never Cold/Deep Cold. |
"IA is ideal for files kept 3 days." | IA has a 30-day minimum duration; early deletion/transition still incurs fees. |
"Every class bills exact byte size." | IA/Archive/Cold/Deep enforce a 64 KB/object minimum. |
"Moving a million tiny JSONs to IA is definitely cheaper." | Minimum billable size can inflate billed capacity by 16x or more. |
"RestoreObject turns the object into Standard." | Restore creates a **temporary copy**; the original storage class stays unchanged. |
"HTTP 202 means the object can be downloaded now." | 202 means the restore request was accepted; the job is asynchronous. |
"Cold temporary restored replicas are free." | Cold/Deep Cold incur temporary replica storage charges for the retention window. |
"Deep Cold is always the cheapest." | TCO includes requests, retrieval, restore, egress, RTO, and recoverability. |
"Lifecycle rules execute right after clicking Save." | Rules load and run asynchronously on a schedule, taking time. |
"Prefixes support globs like `*.pdf`." | Documented lifecycle filters do not support wildcards/suffixes/regex. |
"PutBucketLifecycle just appends a new rule." | Calling the API can overwrite all existing rules. |
"When multiple rules match, transition runs before delete." | Delete takes higher precedence than transition at the same age. |
"Last-access updates instantly after every GET." | Tracking updates asynchronously, not as a per-request log. |
"Intelligent Tiering is a sixth OSS storage class." | Documentation implements tiering via last-access lifecycle rules. |
"Archive ZRS transitions to Cold still keeping ZRS." | Cold/Deep currently use LRS; transitioning may alter redundancy. |
"ZRS acts as backup against accidental deletion." | ZRS is intra-region redundancy; you still need versioning, retention, and backups. |
"Having the object key gives permission to read an invoice." | The app must authenticate/authorize before issuing a signed URL. |
"Deleting an object stops all charges." | Minimum-duration charges and retained versions/snapshots may persist. |

## 22. Review Questions

1. Name the five OSS storage classes and the suitable access pattern for each.
2. Why is Standard usually the safe default when an object's access pattern is unknown?
3. What are IA's benefits, and why can it cost more than Standard when read frequently?
4. How does billable capacity change when moving one million 4 KiB objects to IA?
5. Contrast the 30/60/180-day minimum storage durations across IA, Archive, Cold, and Deep Cold.
6. How does Archive Direct Read differ from RestoreObject in latency, cost, and end state?
7. Why do Cold Archive and Deep Cold Archive require an asynchronous restore API before downloading?
8. After RestoreObject succeeds, does the object's storage class automatically become Standard?
9. Should a file requiring 2-hour recovery have its sole copy in Deep Cold Archive? Why or why not?
10. Why must you measure actual bytes retrieved rather than total GET count when forecasting retrieval fees?
11. How do lifecycle prefix/tag/object-size filters differ from filename regexes?
12. How do last-modified and last-access rules differ in triggers, auto-promotion back to Standard, and update latency?
13. If an IA object transitions to Archive after just 5 days in IA, what is the billing consequence?
14. Why can setting expiration and transition at the same age delete an object immediately?
15. Why can `PutBucketLifecycle` wipe out existing rules if you do not fetch the full configuration first?
16. What distinguishes LRS from ZRS, and what risk arises when moving Archive ZRS to Cold?
17. Why does compliance data still need Object Lock/WORM or independent backups even in a cold tier?
18. How should a Spring Boot API serving archived invoices handle `202`/restore/polling states?
19. When OSS bills spike, what clues indicate tiny objects, retrieval fees, or temporary replicas?
20. Design a lifecycle for 3-year retention data that satisfies all minimum durations and includes a restore test plan.

## 23. Official References

The following Alibaba Cloud documents were referenced for this lesson, primarily updated around **September–October 2026**:

- [OSS — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/)
- [OSS — Storage solution selection](https://www.alibabacloud.com/help/en/oss/user-guide/selection-guidance-selection-guidance)
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4)
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview)
- [OSS — Storage fees and minimum billable size](https://www.alibabacloud.com/help/en/oss/storage-fees)
- [OSS — Data processing and retrieval fees](https://www.alibabacloud.com/help/en/oss/data-processing-fees)
- [OSS — Temporary storage fees for restored Cold/Deep Cold objects](https://www.alibabacloud.com/help/en/oss/temporary-storage-fees)
- [OSS — Convert object storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes)
- [OSS — Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/)
- [OSS — Lifecycle based on last-modified time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time)
- [OSS — Lifecycle based on last-access time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-access-time)
- [OSS — Archive Direct Read](https://www.alibabacloud.com/help/en/oss/user-guide/archive-direct-reading)
- [OSS — Restore objects](https://www.alibabacloud.com/help/en/oss/user-guide/restore-objects-for-access)
- [OSS — RestoreObject API](https://www.alibabacloud.com/help/en/oss/developer-reference/restoreobject)
- [OSS — ossutil stat](https://www.alibabacloud.com/help/en/oss/developer-reference/stat2)
- [OSS — ossutil get-bucket-lifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-lifecycle)
- [OSS — ossutil restore](https://www.alibabacloud.com/help/en/oss/developer-reference/restore-unfrozen-file)

**Applicability limits:** Figures such as 30/60/180 days, 64 KB, restore windows, and transition paths come from the documents cited above; absolute dollar amounts are hypothetical examples. Lifecycle rules, regional availability, pricing, redundancy, recoverability, and quotas must be re-verified prior to production deployment.

**Conclusion:** Selecting the right storage class must begin with **access frequency, retention duration, object size, and recovery RTO**, before comparing storage unit prices. Standard fits hot data, IA fits rarely read data needing immediate access, and Archive/Cold/Deep Cold cut storage costs when the business accepts restore workflows and retrieval fees. Lifecycle automates tiering, yet must be designed alongside permissions, minimum durations, versioning, fault tolerance, and restore drills to save money without breaking business requirements.
