# Lifecycle Rules and Storage Class Transitions on Alibaba Cloud OSS

> **Chapter:** Object Storage Service
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Learning Context:** Learning how to build and operate applications on Alibaba Cloud—from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Learners practice designing secure, scalable, observable, and cost-controlled infrastructure.

A Spring Boot application stores product images, course materials, and log files on **Alibaba Cloud Object Storage Service (OSS)**. Fresh images are accessed constantly, materials for completed courses are reopened occasionally, and old logs serve mostly for audits. Keeping every object in **Standard** forever inflates storage bills, yet moving everything to **Deep Cold Archive** breaks real-time API responses and triggers high restore fees.

**Lifecycle rules** automate **object lifecycle management**: after a specified period since last modification or last access, OSS can transition objects to suitable storage classes, expire aged objects, or clean up incomplete multipart upload parts. A sound rule simultaneously balances **access frequency, maximum retrieval latency, retention mandates, versioning, cost, and recovery workflows**.

This lesson uses hypothetical buckets and datasets. All configuration and expiration commands are strictly educational examples; **never apply deletion rules to production buckets** without an inventory, data-preservation review, and sign-off from responsible owners.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **buckets, objects, keys, prefixes, tags, storage classes, lifecycle rules, transitions, expirations, and multipart parts**.
2. Compare the five OSS classes: **Standard**, **Infrequent Access (IA)**, **Archive**, **Cold Archive**, and **Deep Cold Archive**.
3. Diagram lifecycle tier transitions accounting for minimum storage durations and restore times.
4. Distinguish **last modified time** from **last access time** and know when access tracking must be enabled.
5. Scope rules using **prefixes, object tags, and object sizes**, without mistaking prefixes for real directories or regexes.
6. Understand the impact of **versioning, noncurrent versions, delete markers**, and incomplete multipart upload parts.
7. Create and verify rules via the OSS Console or `ossutil` without overwriting the entire existing configuration.
8. Design Spring Boot applications to handle cold objects: returning restore-required status, testing, and restricting permissions.
9. Estimate storage, request, retrieval, and early-deletion charges along with risks of premature tiering.
10. Operate safely: pilot on isolated buckets, verify outcomes, prepare rollbacks, and test live data readability.

## 2. From Business Problems to Storage Policies

Suppose an online learning platform holds three data groups:

| Object Group | Bucket Path | Access Pattern | Initial Requirement |
| --- | --- | --- | --- |
| Active course cover images | `courses/live/` | Viewed continuously via API/CDN | Instant reads, low latency |
| Videos/docs for completed courses | `courses/completed/` | Reopened occasionally | Cut storage cost while honoring retrieval SLA |
| Closed-period audit logs | `audit/exported/` | Very rarely accessed | Retain for mandated duration; expire when permitted |

An intentional design could be:

- `courses/live/` in **Standard**, keeping latency low for learners.
- `courses/completed/` transitioning to **IA** after 60 days without changes; if genuinely rarely accessed, moving onward to **Archive** when requirements allow.
- `audit/exported/` follows a dedicated retention process. Transition to **Cold/Deep Cold Archive** only if compliance permits hours-long waits when inspected.
- `tmp/uploads/` containing abandoned multipart uploads: purge **incomplete parts** after several days without confusing them with completed objects.

Decisions **must not depend solely on file extensions**. An `.mp4` video watched daily needs Standard, while a `.txt` legal record may require multi-year retention. Classify by **business criticality and access frequency** first, then pick prefixes, tags, or size filters to implement the policy.

### 2.1. Lifecycle Flowchart

```mermaid
flowchart LR
    Put["App uploads object\nStandard"] --> Hot["Active phase\nInstant reads"]
    Hot -->|"Age / idle threshold met"| IA["Infrequent Access\nInstant reads + retrieval fee"]
    IA -->|"Eligible"| Archive["Archive\nDirect read or restore depending on mode"]
    Archive -->|"Rarely read"| Cold["Cold Archive\nRestore required first"]
    Cold -->|"Long-term archive"| Deep["Deep Cold Archive\nLonger restore"]
    Deep -->|"Legally expired"| Delete["Expiration / Delete"]
    Hot -.->|"Depends on dataset"| Delete
    IA -.->|"Legally expired"| Delete
    Archive -.->|"Legally expired"| Delete
```

This illustrates **options**, not a mandate that every object pass through all five tiers. A rule can transition **Standard straight to Archive/Cold/Deep Cold** per product rules and limits. Add deletion rules only with explicit retention sign-off and deletion authority.

**Do not equate lifecycle with backups:** when lifecycle permanently expires an object or noncurrent version, it is destructive. Versioning, independent backups, replication, Object Lock/WORM, and anti-ransomware controls are related topics that **cannot be replaced by tier-transition rules**.

## 3. The Five OSS Storage Classes and Their Trade-Offs

OSS offers five storage classes; verify pricing, availability, and Region/redundancy support at deployment time.

| Storage Class | Access Pattern | Data Retrieval | Minimum Storage Duration | Minimum Billable Size |
|---|---|---|---|---:|
| **Standard** | Frequent, continuously changing | Immediate | None | Actual size |
| **Infrequent Access (IA)** | Less than ~once/month | Immediate; retrieval fee may apply | **30 days** | **64 KiB** |
| **Archive** | Less than ~once/90 days | Direct read if enabled, or restore first (~**1 minute** reference) | **60 days** | **64 KiB** |
| **Cold Archive** | Very rare, yearly scale | **Must restore**, typically **1–12 hours** depending on mode/data | **180 days** | **64 KiB** |
| **Deep Cold Archive** | Extremely rare, long-term archival | **Must restore**, standard modes **12 or 48 hours** | **180 days** | **64 KiB** |

**What minimum storage duration means:** deleting or moving out of IA before 30 days incurs shortfall charges for the remaining days; Archive is 60 days; Cold and Deep Cold are 180 days. This is a billing rule—**not** necessarily an API block preventing early deletion.

**What 64 KiB means:** a 1 KiB object in IA/Archive/Cold/Deep Cold is billed as **64 KiB**. Across millions of tiny objects, minimum-size storage and transition requests can outweigh per-GB savings.

### 3.1. Standard vs. IA: Both Immediate, Different Read Economics

- **Standard:** suits live images/JS/CSS/assets, frequently read files, or uncertain access patterns.
- **IA:** lower storage rate, yet **direct reads incur retrieval fees** and distinct billing rules. Apps still call normal `GetObject` when authorized—no separate restore job like Cold Archive is needed.

Do not move objects to IA simply because they are "older than 30 days" if users still download them frequently. Check **OSS access logs/metrics**, CDN misses, and app telemetry before switching classes.

### 3.2. Archive: Understanding Direct Read and Restore

Archive supports **Archive Direct Read** or restore-before-read depending on bucket mode and product capabilities. Never hardcode assumptions that Archive always serves bytes instantly—or conversely always takes hours.

- Verify whether **real-time access** is enabled for the bucket/workload.
- For restore workflows, apps must check status and handle delays; restores can incur request and retrieval charges.
- When OSS serves as a CDN origin, verify CDN behavior on Archived objects—do not assume CDNs fetch frozen files seamlessly across all settings.

### 3.3. Cold/Deep Cold: Asynchronous Design Required

Cold and Deep Cold cannot fulfill synchronous HTTP requests expecting responses in seconds. When business users request an archived video:

1. Verify the object exists and inspect `StorageClass`.
2. If cold, submit **`RestoreObject`** with a supported retrieval mode.
3. Persist job state in the app and return an **accepted/queued** response.
4. Poll restore status at reasonable intervals—never block HTTP requests for hours.
5. Once readable, issue a time-limited download URL or authorized stream.
6. Manage temporary replica expiration and track retrieval/temporary capacity costs.

**Never place Cold/Deep Cold objects directly behind real-time Spring Boot image APIs** without an explicit request-restore-then-download workflow.

### 3.4. LRS and ZRS When Cooling Down

- **LRS (Locally Redundant Storage):** data stored within a single Zone per product design.
- **ZRS (Zone-Redundant Storage):** improves multi-Zone fault tolerance on supported classes.
- **Cold Archive and Deep Cold Archive support LRS**, so transitioning Standard/IA/Archive ZRS objects to Cold/Deep Cold can **alter redundancy** per OSS rules.

If data must never depend on a single Zone, never pick a cold tier purely on unit price; evaluate cross-Region copies, independent backups, and SLAs. Check which classes and Regions support ZRS before saving rules.

## 4. Anatomy of a Lifecycle Rule

A bucket lifecycle rule typically has three parts:

1. **Filter/scope:** which objects match—prefix, tags, size thresholds, or supported combinations.
2. **Action:** storage class transition, expiration (deletion), incomplete multipart upload cleanup, or noncurrent version actions.
3. **Time condition:** days after **last modified**, days without access (**last access**), or exact date cutoffs.

| Configuration Element | Meaning | Example |
|---|---|---|
| `ID` | Unique rule identifier for auditing | `tier-completed-courses-v1` |
| `Status` | `Enabled` or `Disabled` | `Disabled` while reviewing |
| `Prefix` | Starting string of object keys | `courses/completed/` |
| `Tag` | Key/value tag filter | `retention=long` |
| `Filter/Not` | Excludes supported keys/tags | Exclude prefix `legal-hold/` |
| `ObjectSize` | Size filter where supported | Only objects > 64 KiB |
| `Transition` | When to change class | Day 60 → IA |
| `Expiration` | Age-based deletion | Day 730 → delete **if permitted** |
| `NoncurrentVersionTransition` | Tier older versions | Versions no longer current |
| `NoncurrentVersionExpiration` | Permanently delete old versions | N days after becoming noncurrent |
| `AbortMultipartUpload` | Purge unmerged multipart parts | After 7 days |

Not every field combines freely inside a single rule; **`NOT`, object size, tags, multipart cleanup, and delete markers** carry combination constraints per API/console docs. Build and validate configurations rather than assuming every combination works.

### 4.1. Prefixes Are Not Wildcards or Regexes

OSS object keys are flat strings, for example:

```text
courses/completed/2026/lesson.mp4
courses/completed-not-verified/report.json
courses/live/lesson.mp4
logs/app/2026-11-29.json
logs/application/2026-11-29.json
```

Setting prefix `courses/completed` matches **`courses/completed-not-verified/...` too**. To isolate a logical subtree, include a trailing slash: `courses/completed/`.

- Prefix **`logs/app/`** differs from **`logs/app`**.
- No `*`, `.*`, `.mp4` suffixes, or regexes exist in lifecycle prefix filters.
- "Folders" are purely **key conventions**, not POSIX directories with inodes.
- Prefixes must not start with `/` or `\` per OSS rules.

To match "all mp4 files," tag them `mediaType=video` at upload or standardize a `videos/` prefix. Never write `*.mp4` expecting glob matching.

### 4.2. Tags and Object Sizes

Tags shine when paths cannot express retention cleanly. Example:

| Object Key | Tag | Policy |
|---|---|---|
| `docs/2026/a.pdf` | `retention=standard` | Excluded from cold tiering |
| `docs/2026/b.pdf` | `retention=archive` | Eligible for Archive after N days |
| `docs/2026/c.pdf` | `legalHold=true` | Protected from expiration; governed by WORM/retention |
| `tmp/reports/part-01` | Untagged | Temp cleanup rule by prefix |

When combining prefix and tags, objects match only when **all conditions** hold concurrently. Editing tags can abruptly pull objects into or out of rules—audit upload/copy/tagging scripts so data isn't misrouted.

**Size filters** matter too: objects under 64 KiB moved to IA or colder still bill at 64 KiB minimum. Restrict rules to larger files or bundle tiny files prior to archiving—only if bundling preserves read/restore requirements.

## 5. When Does Lifecycle Execute? Not in Real Time

Alibaba Cloud OSS lifecycle runs **asynchronously**:

- After creating or editing a rule, OSS takes up to **roughly 24 hours** to load the configuration.
- Once loaded, background jobs sweep daily, typically **after 00:00 UTC** (08:00 UTC+8).
- Execution can stretch across buckets with huge object counts, tags, versions, or heavy write churn.
- A "30 days" rule **does not** guarantee transitions occur at the exact first second of day 30.
- Objects already past the threshold when a rule turns on are caught in subsequent sweeps; account for backlog and fees.

Sequence overview:

```mermaid
sequenceDiagram
    participant CI as Operator / CI
    participant API as OSS Lifecycle Config
    participant Scan as Daily Lifecycle Executor
    participant Obj as OSS Object
    CI->>API: PutBucketLifecycle / Console save
    API-->>CI: Rule accepted
    Note over API,Scan: Async rule load, up to ~24h
    Scan->>API: Read Enabled rules
    Scan->>Obj: Scan objects by prefix/tag/size
    Scan->>Scan: Evaluate age, versions, action precedence
    Scan->>Obj: Transition / Expire / Abort parts
    Obj-->>CI: StorageClass/state updates at execution time
```

**"Rule saved successfully" gives no per-object real-time SLA.** When an object must change classes immediately for business reasons, check manual conversion via **`CopyObject`** or equivalent APIs, accounting for fees and versioning effects.

### 5.1. Two Common Time Bases

| Condition | Meaning | Suitable Data |
|---|---|---|
| **Last-Modified-Time** | Age since object/version was last modified | Logs, periodic backups, fixed-schedule records |
| **Last-Access-Time** | Time since OSS recorded the last access | Media libraries with unpredictable repeat access |

Never treat the last time a student **viewed a file through CDN** as equivalent to OSS `LastAccessTime`: when CDN serves a cache HIT without hitting origin, OSS sees no `GetObject`. Behind CDNs, combine CDN/app metrics rather than relying solely on origin access tracking.

## 6. Designing Transition Schedules Around Minimum Durations

### 6.1. Meeting Day Thresholds

To avoid "stored for less than minimum duration" fees before moving onward or deleting:

- **IA:** 30-day minimum.
- **Archive:** 60-day minimum.
- **Cold Archive:** 180-day minimum.
- **Deep Cold Archive:** 180-day minimum.

Time calculation follows **each class's billing rules and transition type**. For many Last-Modified transitions, minimum duration accounting can tie back to **object `LastModified`** rather than simply resetting a clean clock on every transition. Safely space transitions with **generous intervals** and cross-check billing rules for your exact path.

### 6.2. Example Log Lifecycle Ending with Expiration at Day 780

Suppose `logs/app/` objects are write-once, with milestones measured from `LastModified`:

| Milestone | Action | Duration Since Previous Milestone |
|---|---|---:|
| Day 0 | Upload Standard | — |
| Day 60 | Standard → IA | 60 days in Standard |
| Day 150 | IA → Archive | 90 days since IA transition |
| Day 300 | Archive → Cold Archive | 150 days since Archive transition |
| Day 510 | Cold Archive → Deep Cold Archive | 210 days since Cold Archive transition |
| Day 780 | Deep Cold Archive → Expiration | 270 days since Deep Cold Archive transition |

The 90/150/210/270-day spans all exceed the **30/60/180/180-day** minimums. This table assumes **`LastModified` age anchors**, transitions firing close to schedule, no overwrites, and no prolonged backlogs. If a transition lags significantly, actual residency in the prior tier shrinks; add buffers and watch billing if early-deletion charges must be avoided strictly.

**This is purely a lab/design log tiering example.** Expiration days must reflect organizational retention mandates—never put day 780 on records requiring 7-year retention.

### 6.3. Simpler Policies Are Often Better

For older images still viewed occasionally, a simple policy:

```text
Standard (days 0-90)
    → IA (from day 90)
    → no auto-expiration / no deep cold tiering
```

saves meaningful money while keeping instant reads. Every extra transition and restore adds request/retrieval fees. **Fewer rules aligned with real traffic** are easier to run and less error-prone than five-stage cascades.

## 7. Lifecycle Based on Last-Modified

### 7.1. Best for Predictable Lifespans

Typical workloads:

- Daily system logs rarely modified after creation.
- Annual report files seldom queried after period close.
- Completed backup archives.
- Temporary caches with fixed retention windows.

Key behaviors:

1. Overwriting an object with a new upload updates the **current version's `LastModified`**.
2. LastModified rules ignore **reads**, so frequently viewed old files can still get cooled to IA/Archive.
3. Noncurrent versions measure **`NoncurrentDays`** separately from current version age.
4. Transitions run via background jobs, not synchronously at upload time.

### 7.2. Business Rule Spec Before Configuring

Example non-deleting rule:

```text
Rule ID       = tier-completed-videos-v1
Bucket        = oss-lifecycle-lab-<unique>
Prefix        = courses/completed/
Status        = Enabled
Time basis    = LastModified
Transition    = after 90 days -> IA
Expiration    = Disabled
Multipart     = Disabled
```

Re-uploading to the same key resets current-version age. For preserved datasets, consider versioning/retention—remembering **noncurrent versions carry their own charges and lifecycle rules**.

## 8. Lifecycle Based on Last-Access and Auto-Return to Standard

**Last-access-time lifecycle** uses access tracking to tier hot/cold data based on OSS-observed access activity.

Important facts from 2026 OSS documentation:

- You must **Enable Access Tracking** on the bucket before `LastAccessTime` rules take effect.
- When tracking starts, OSS initializes **existing objects' `LastAccessTime` to the enablement timestamp**—it cannot retroactively read years of past history.
- `LastAccessTime` updates **asynchronously**, usually within 24 hours.
- Multiple reads within one 24-hour window may record only the **first access** in that period, not every single GET.
- `LastAccessTime` rules are primarily for **transitions**—**do not rely on last-access conditions to delete data**.
- Only `GetObject` and documented operations update tracking; do not assume HEAD, LIST, or CDN HITs update it.
- Tracking carries an **object monitoring/management fee model**; while docs may note current fee waivers, pricing can change and requests/transitions still incur charges.

### 8.1. Example: Standard → IA After 90 Days Idle

```text
Zone/Prefix: media/library/
Rule:        LastAccessTime >= 90 days
Transition:  Standard -> IA
Option:      ReturnToStdWhenVisit = true
```

With **`ReturnToStdWhenVisit`** enabled, an IA object automatically promotes back to **Standard upon `GetObject`** per supported mechanics instead of staying IA. Promoting back to Standard can incur fees and must respect IA minimum durations. Do not enable it assuming "hot data automatically gets cheaper": repeated churn up and down tiers raises costs.

### 8.2. Transitioning to Archive/Cold/Deep via LastAccessTime

Per 2026 documentation, using **last-access-based lifecycle** to transition from Standard or IA down to **Archive, Cold Archive, or Deep Cold Archive** may require **submitting a support ticket for permission**. Never assume enabling tracking unlocks every class automatically. Verify Region, feature support, ticket approval, and constraints first.

**Strategy contrast:** for completed course files with sporadic reads, IA by `LastAccessTime` makes sense. For logs requiring strict 3-year retention, `LastModifiedTime` paired with retention policies is far easier to audit.

### 8.3. Don't Over-Rely on Last-Access Behind a CDN

If 10,000 users view an image via CDN and get 9,999 cache HITs, OSS logs only one origin fetch. OSS tracking may mark that wildly popular object "cold." When CDNs front your bucket, derive hotness from CDN/SLS logs and app analytics rather than OSS access tracking alone.

## 9. Versioning, Delete Markers, and Historical Versions

A **versioning-enabled** bucket retains versions on overwrites or unversioned deletes. That guards against accidental erasure, while changing how lifecycle actions behave per version.

### 9.1. Current Version vs. Noncurrent Version

```text
key: documents/contract.pdf

v1  (09/01)   - noncurrent
v2  (10/15)   - noncurrent
v3  (11/29)   - current

Lifecycle can apply distinct rules to v3 versus v1/v2.
```

**Current version:** returned by unversioned key lookups.

**Noncurrent version:** superseded revision. `NoncurrentVersionTransition` and `NoncurrentVersionExpiration` count days since becoming **noncurrent**, not from initial upload date.

### 9.2. When Expiration Hits the Current Version

In a **Versioning-Enabled** bucket:

- When the current version hits `Expiration`, OSS normally **inserts a new delete marker** as current rather than immediately erasing content bytes.
- The displaced content version becomes **noncurrent** and continues accruing storage charges per its class/size until handled.
- If a `NoncurrentVersionExpiration` rule applies, aged historical versions are **permanently deleted**.

In a **Versioning-Suspended** bucket, `null` version IDs and delete markers behave differently from Enabled; verify exact semantics before modifying policies.

**Classic trap:** enabling versioning for safety, adding current-version expiration, and forgetting noncurrent cleanup. Users see objects vanish while storage bills **fail to drop as expected**. Conversely, overly short noncurrent expiration wipes out the very revisions needed for recovery.

### 9.3. Delete Markers and Rollbacks

A delete marker marks an object logically deleted in standard listings. Recovery removes the marker safely or copies a prior version to current via OSS API/Console.

When configuring **`ExpiredObjectDeleteMarker`** to clean stray markers, verify conditions carefully: **never auto-purge markers on critical buckets without understanding how many data versions remain**. Purging markers or noncurrent versions alters query results and rollback options.

### 9.4. Scope Version Rules Independently

| Scenario | Target Affected | What to Check |
|---|---|---|
| `Transition` | Current object/version | Target class, fees, and readability |
| `Expiration` with versioning Enabled | Current version | Can insert delete marker and demote content to noncurrent |
| `NoncurrentVersionTransition` | Previous versions | Time since becoming noncurrent, target class |
| `NoncurrentVersionExpiration` | Previous versions | **Permanently deletes** historical versions |
| Cleanup expired delete markers | Eligible delete markers | Ensure state and recovery paths aren't lost |

Buckets storing legal records need **Object Lock/WORM/retention** rather than assuming versioning protects forever.

## 10. Incomplete Multipart Uploads: Easily Forgotten Waste

Large uploads use OSS multipart uploads:

1. `InitiateMultipartUpload` allocates an upload ID.
2. Client uploads parts.
3. `CompleteMultipartUpload` merges parts into the final object.
4. If the client crashes/abandons without completing or aborting, **unmerged parts** keep occupying storage and generating bills.

Lifecycle's **`AbortMultipartUpload`** purges parts from unfinished uploads after N days. Example:

```text
Prefix                = tmp/uploads/
AbortMultipartUpload  = 7 days
Expiration object     = Disabled
Transition object     = Disabled
```

**Do not confuse this:** it **never deletes completed objects** older than 7 days—it targets only parts of uncompleted multipart sessions. If legitimate slow uploads span multiple days, set a generous threshold so lifecycle never aborts active transfers.

In Spring Boot upload services:

- Implement explicit retry, resume, and abort handling.
- Log upload IDs and timestamps safely without leaking credentials.
- Report "upload succeeded" only after `CompleteMultipartUpload` and object verification.
- Treat lifecycle cleanup as a safety net, not a replacement for application error handling.

## 11. Multiple Matching Rules: Precedence and Overlap Risks

A bucket supports multiple lifecycle rules—up to roughly **1,000 rules/bucket** per current documentation.

When **multiple actions apply to the same object on the same day**, OSS resolves ties in this priority order:

1. **Delete/Expiration**
2. **Transition → Deep Cold Archive**
3. **Transition → Cold Archive**
4. **Transition → Archive**
5. **Transition → IA**
6. **Promote IA back to Standard on access** (when enabled)

Example:

```text
Rule A: logs/  -> IA after 365 days
Rule B: logs/  -> expire after 365 days
```

When both trigger on the same day, **delete wins**, skipping IA and deleting the object directly. To transition first and expire later, separate the day thresholds cleanly.

### 11.1. Same Action, Overlapping Prefixes

Rules for `logs/` and `logs/2026/` both expiring objects may collide depending on the **Allow Overlapped Prefixes** setting. The Console may require explicit overlap opt-in per policy; never assume overlapping rules save smoothly.

### 11.2. `PutBucketLifecycle` Replaces the Entire Configuration

**Critical safety rule:** calling `PutBucketLifecycle` via API/SDK/`ossutil` **overwrites the bucket's entire lifecycle configuration**, rather than appending one rule.

If the bucket holds Rule A and a pipeline submits a payload containing only Rule B:

```text
Before:      [Rule A]
PUT payload: [Rule B]
After:       [Rule B]        <- Rule A is wiped out
```

To add a rule safely:

1. Run `GetBucketLifecycle` to fetch **all existing rules**.
2. Back up the current config in controlled storage (without secrets).
3. Check for duplicate IDs, overlapping prefixes, version rules, and part rules.
4. Merge Rule A + Rule B into one complete payload.
5. Submit the merged set with `PutBucketLifecycle`.
6. Call `GetBucketLifecycle` again to verify IDs, scopes, and actions.
7. Verify a sample object after the executor runs.

**Never "roll back" by calling `DeleteBucketLifecycle`:** that wipes **every** lifecycle rule on the bucket, breaking retention and cleanup for other systems. Roll back by restoring the full prior configuration or disabling the offending rule.

## 12. Lab 1 — Creating a Lifecycle Rule via OSS Console

### 12.1. Safe Environment Prep

Resources:

- An authorized Alibaba Cloud lab account/Region.
- A **private** OSS bucket isolated from production with a globally unique name (e.g., `oss-lifecycle-lab-<unique>`).
- Non-sensitive test objects under `lab/archive/` and `lab/keep/`.
- RAM rights to view/edit lifecycle **scoped strictly to the lab bucket**.
- Cleanup plan for the bucket, versions, multipart parts, and billed resources after lab.
- Baseline log of object sizes, `LastModified`, `StorageClass`, and tags before changes.

**Never use real student/customer files or PII logs.** For rules involving expiration, start `Disabled` and require owner sign-off before enabling.

### 12.2. Step 1 — Classify and Upload Samples

Create three test objects:

| Key | Sample Size | Tag | Purpose |
|---|---:|---|---|
| `lab/archive/video-01.bin` | 1 MiB | `tier=archive` | Transition candidate |
| `lab/archive/tiny.txt` | 1 KiB | `tier=archive` | Demonstrates 64 KiB minimum billing |
| `lab/keep/config.txt` | 1 KiB | `tier=hot` | Must remain excluded from rule |

Upload as Standard to demonstrate lifecycle transitions. If the bucket uses another default class, record the actual initial class rather than assuming Standard.

### 12.3. Step 2 — Create a Narrow-Prefix, Non-Deleting Rule

In **OSS Console → Buckets → lab bucket → Data Management → Lifecycle → Create Rule**:

1. Set **Rule ID**: `lab-transition-to-ia-v1`.
2. Choose **Status = Enabled** if transition-only and cost-approved; use `Disabled` if awaiting review.
3. Select **Specified Prefix** and enter `lab/archive/`.
4. Optionally add tag `tier=archive` if supported by Console UI; verify object tags.
5. Choose **Last Modified Time**, transitioning to **IA after 30 days**.
6. Keep **Expiration = Disabled** and **Part Lifecycle = Disabled** in this initial test.
7. Review object scope, read patterns, and IA pricing (30-day minimum / 64 KiB floor).
8. Save and record **Rule ID** and timestamp (never exposing sensitive account IDs).

**Why don't classes change immediately?** Newly uploaded objects aren't 30 days old yet, and lifecycle runs asynchronously. Never attempt to spoof `LastModified` backward into the past. To observe real transitions early, use pre-aged lab objects or wait out the window—never widen rules onto other buckets.

### 12.4. Step 3 — Re-Read and Observe

Check:

- Does the rule show the exact prefix `lab/archive/` and Status?
- Was `lab/keep/config.txt` untouched?
- Did `lab/archive/tiny.txt` match, and if so, does the 64 KiB minimum make transitioning worthwhile?
- Once aged and swept by the executor, did `lab/archive/video-01.bin` transition to IA?
- Can the app still `GetObject` the IA file, noting different request/retrieval charges?
- If the rule didn't fire, check **`LastModified`, Status, prefix/tag, rule load window, Region, class rules, overlaps, and versioning**.

Never expect class changes the moment you click Save; lifecycle makes no synchronous guarantee.

### 12.5. Step 4 — Advanced: Try Last-Access Tracking

In a lab bucket **free of production data**:

1. Enable **Access Tracking** if supported by your account/Region; log the activation timestamp.
2. Add a rule moving `lab/media/` from Standard → IA after `90 days` without access.
3. If supported, test the option to auto-return to Standard on read; note fees and paths.
4. Observe that `LastAccessTime` can take up to 24 hours to update and starts at the enablement timestamp.
5. Evaluate only after waiting long enough for tracking updates—never expect a single GET to flip classes instantly.

**Goal of this step:** understand configuration and semantics, not force an IA transition inside one lab sitting.

## 13. Lab 2 — Controlled Lifecycle XML and `ossutil`

An XML example **without expiration**, meant for a lab bucket holding no other rules:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<LifecycleConfiguration>
  <Rule>
    <ID>lab-transition-ia-60d</ID>
    <Prefix>lab/archive/</Prefix>
    <Status>Enabled</Status>
    <Transition>
      <Days>60</Days>
      <StorageClass>IA</StorageClass>
    </Transition>
  </Rule>
</LifecycleConfiguration>
```

Save this to `lifecycle-configuration.xml` **on your lab machine** (never storing or sending secrets inside). Verify XML matches current Alibaba Cloud OSS API formatting.

### 13.1. Read-Before-Write Commands

Illustrative **`ossutil` v2 `api` subcommands**:

```bash
# Inspect current configuration only; makes no bucket changes
ossutil api get-bucket-lifecycle \
  --bucket oss-lifecycle-lab-REPLACE_ME

# WARNING: this command REPLACES the entire lifecycle configuration!
# Run only on lab buckets or with a payload merging all existing rules.
ossutil api put-bucket-lifecycle \
  --bucket oss-lifecycle-lab-REPLACE_ME \
  --lifecycle-configuration file://lifecycle-configuration.xml

# Re-read to confirm rules persisted properly
ossutil api get-bucket-lifecycle \
  --bucket oss-lifecycle-lab-REPLACE_ME
```

**Do not run verbatim:** swap in your authorized bucket name, configure OSS credentials via RAM role/STS/`ossutil config`, and verify your `ossutil` version and flags. If the bucket already holds rules, strictly follow **Get → Merge → Review → Put → Get**. Never skip the verification read after PUT.

With multiple rules, the XML must include **all** `<Rule>` elements inside a single `<LifecycleConfiguration>`. Never keep two separate XML files and PUT them one after another thinking OSS appends them.

### 13.2. Multi-Stage Policy Example Without Deletion

For long-lived LRS objects, **template only**:

```xml
<LifecycleConfiguration>
  <Rule>
    <ID>log-tiering-example</ID>
    <Prefix>logs/exported/</Prefix>
    <Status>Enabled</Status>
    <Transition>
      <Days>60</Days>
      <StorageClass>IA</StorageClass>
    </Transition>
    <Transition>
      <Days>150</Days>
      <StorageClass>Archive</StorageClass>
    </Transition>
    <Transition>
      <Days>300</Days>
      <StorageClass>ColdArchive</StorageClass>
    </Transition>
    <Transition>
      <Days>510</Days>
      <StorageClass>DeepColdArchive</StorageClass>
    </Transition>
  </Rule>
</LifecycleConfiguration>
```

**This is not a blanket recommendation for all logs.** Before enabling, confirm target classes are supported in your bucket/Region, redundancy aligns, log retention rules permit it, restore capacity suffices, and early-deletion buffers absorb executor delays.

### 13.3. Version-Specific API/JSON

`ossutil api put-bucket-lifecycle` accepts **XML or JSON** payloads per tool formatting. Example **single-rule** JSON:

```json
{
  "Rule": [
    {
      "ID": "lab-transition-ia-60d",
      "Prefix": "lab/archive/",
      "Status": "Enabled",
      "Transition": [
        {
          "Days": 60,
          "StorageClass": "IA"
        }
      ]
    }
  ]
}
```

Depending on CLI/SDK, `Rule` and `Transition` may be objects or arrays with extra optional fields. **Never assume this JSON shape works identically across every SDK**; check your exact `ossutil api put-bucket-lifecycle` and `PutBucketLifecycle` specs.

### 13.4. Testing Edits Without Dropping Existing Rules

After PUT:

- Rule count and IDs equal prior rules plus the new rule.
- Noncurrent-version, legal-retention, and multipart cleanup rules remain intact.
- Prefixes/Tags/Status/Days match without leaking across the whole bucket.
- Console displays expected schedules; inspect sample objects after one day.
- Keep a backup of the prior config to **PUT back the full previous config** on rollback rather than wiping all rules.
- Parallel CI pipelines touching the same bucket must lock or review edits so they never clobber one another's changes.

## 14. When Objects Turn Cold: Restoring and Spring Boot Flows

Apps must never call `GetObject` and treat every error as "OSS is down." Distinguish:

- Missing object or permission denied.
- Object exists yet sits in a class not immediately readable.
- Restore request submitted and in flight.
- Object restored with a temporary readable window.
- CDN/cache serving an edge copy out of sync with origin state.

### 14.1. Recommended Asynchronous API Flow

```mermaid
flowchart TD
    Client["User requests old file"] --> API["Spring Boot API"]
    API --> HEAD["HeadObject / metadata\nStorageClass + Restore status"]
    HEAD --> Decision{"Class & state?"}
    Decision -->|"Standard / IA / Direct-read Archive"| Ready["GetObject / safe presigned URL"]
    Decision -->|"Cold / Deep, unrestored"| Restore["RestoreObject with suited mode"]
    Restore --> Accepted["Save jobId + objectKey + state\nHTTP 202 Accepted"]
    Accepted --> Worker["Worker polls restore status\nBounded backoff"]
    Worker --> Check{"Readable yet?"}
    Check -->|"No"| Worker
    Check -->|"Yes"| Ready
    Decision -->|"Unauthorized / missing"| Error["403 / 404 / business error"]
    Ready --> Client
```

This is an architectural pattern. For Archive with Direct Read, take the fast path only if enabled and within cost/limit policies; otherwise route through restore.

**Never block HTTP threads, RDS transactions, or API requests for hours.** For cold restores, Spring Boot should enqueue a background worker task (EventBridge/Function Compute/worker), persist DB state, and notify the user when ready.

### 14.2. Sample Application Contracts

When restore is needed:

```json
{
  "documentId": "doc-lab-001",
  "storageClass": "ColdArchive",
  "state": "RESTORE_REQUESTED",
  "downloadReady": false,
  "message": "Document is being restored, please try again later."
}
```

When readable:

```json
{
  "documentId": "doc-lab-001",
  "storageClass": "ColdArchive",
  "state": "RESTORED_TEMPORARILY",
  "downloadReady": true,
  "downloadUrlExpiresAt": "2026-12-01T12:00:00Z"
}
```

These are **custom application response contracts**, not raw OSS JSON. The actual download link must be a **short-lived presigned URL** or protected stream—never assume restoring makes an object or bucket public.

### 14.3. Java Pseudocode (Illustrating Logic)

```java
// Pseudocode, NOT copy-pasteable SDK code.
// Implement using the appropriate OSS Java SDK (v2 or v1) and STS/RAM instance role.
DownloadDecision requestDocument(String bucket, String key, User user) {
    authorizeUserForObject(user, key);        // Business permission, not just RAM
    ObjectMeta meta = oss.headObject(bucket, key);

    if (meta.isImmediatelyReadable()) {
        return DownloadDecision.ready(
            createShortLivedAuthorizedDownloadUrl(bucket, key));
    }

    if (meta.isColdStorage() && !meta.isRestored()) {
        // Use an idempotency key to avoid spamming duplicate RestoreObject calls.
        ensureRestoreJobQueued(bucket, key, meta.versionId());
        return DownloadDecision.accepted("RESTORE_REQUESTED");
    }

    if (meta.isRestoreInProgress()) {
        return DownloadDecision.accepted("RESTORING");
    }

    return DownloadDecision.ready(
        createShortLivedAuthorizedDownloadUrl(bucket, key));
}
```

Functions shown are abstractions. Production code must handle `OSSException`, eventual state propagation, throttling, retries/backoff, restore timeouts, object versions, byte ranges, retrieval fees, auditing, and object ownership. Keep OSS AccessKeys out of `application.yml`; use **RAM roles / STS temporary credentials**.

### 14.4. OSS + CDN: Two Independent Caching and Lifecycle Layers

A CDN-cached file stays readable even after its OSS origin cools down—**until the CDN needs to re-fetch from origin**, at which point origin fetches fail if the object isn't restored.

Therefore:

1. Never transition active CDN origin objects to Cold/Deep while continuously served.
2. Monitor **cache TTL, purges, prefetches**, and CDN MISS rates—never mistake cache HITs for guaranteed origin availability.
3. For older media variants, keep them in IA for direct `GetObject`, or build a **restore-before-link** flow.
4. Origin updates after restore may require CDN cache-key/URL versioning—lifecycle does not purge CDNs.

## 15. Cost Model for Selecting Classes and Transition Days

Real cost goes beyond "$/GB-month." A guiding model:

```text
TotalCost =
    StorageClassBytes × UnitStoragePrice × Time
  + TransitionRequestCount × PricePerTransitionRequest
  + ReadRequests × RequestPrice
  + RetrievedBytes × RetrievalPrice
  + TemporaryRestoreCapacityFees
  + EarlyDeletionOrEarlyTransitionFees
  + NetworkEgressAndCrossRegionTraffic
  + MonitoringAndOperationalCosts
```

OSS meters units per request type, storage class, and Region. Transition, retrieval, and restore-priority rates differ; never collapse them into one `GB-month` number.

### 15.1. Small Objects Example: Savings or Extra Cost?

Suppose **100,000 objects** at **1 KiB** each:

- Actual stored bytes: 100,000 KiB ≈ **0.095 GiB**.
- Moving to IA/Archive/Cold/Deep with a 64 KiB/object floor: minimum billed capacity ≈ **6.10 GiB**.
- Plus **100,000 transition requests** adding request charges.

This is an illustrative capacity check, not a bill. Never move hordes of 1 KiB objects into colder tiers purely because the per-GiB rate looks cheaper.

### 15.2. Large File Retention Example

Suppose a 2 GiB object is rarely read; policy moves it to IA at day 90, Archive at day 180, and expires at day 730 per business rules.

Decision steps:

1. Compare 730 days of Standard against **90 days Standard + 90 days IA + 550 days Archive**.
2. Add **two transitions** plus projected retrieval/restore operations.
3. Verify minimum durations: 90 days IA and 550 days Archive exceed 30/60-day thresholds.
4. If recovery must take seconds, avoid slow-restore tiers.
5. Include Internet/CDN egress if users still download the file.
6. Pull exact Region/redundancy rates from OSS Pricing Calculator or Billing Console—never base production plans on guessed prices.

### 15.3. Risk of Early Transition or Deletion

Deleting an object 5 days after moving to IA can trigger shortfall charges for the rest of the 30-day minimum. Moving to Cold Archive and deleting 2 weeks later can generate a 180-day shortfall bill dwarfing 14 days of savings.

**"`Days = 30`" does not guarantee every object sits exactly 30 days in each tier.** `LastModified`-based rules anchor to object age and run asynchronously. Check adjacent transition gaps and rule edits over time.

## 16. Lifecycle Security and Governance: Small Permissions, Big Impact

Lifecycle mutates data automatically, including **irreversible deletion**. Treat every rule edit as a critical infrastructure change impacting data integrity.

### 16.1. Least-Privilege IAM/RAM

Relevant permissions:

| RAM Action | Purpose | Who Should Hold It |
|---|---|---|
| `oss:GetBucketLifecycle` | Read lifecycle config | Operators/auditors scoped to bucket |
| `oss:PutBucketLifecycle` | Create/replace **entire** lifecycle config | Backup/storage admins via approval workflow |
| `oss:DeleteBucketLifecycle` | Wipe all bucket lifecycle rules | Strictly restricted; omit from normal pipelines |
| `oss:PutBucketVersioning` | Modify versioning | Independent admin permission with review |
| `oss:RestoreObject` | Thaw cold objects | Only apps/workers with business justification |
| `oss:DeleteObject` & `oss:DeleteObjectVersion` | Delete objects/versions | Narrowly scoped, audited, retention-protected |

Illustrative RAM policy to **read/edit lifecycle on a lab bucket only**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetBucketLifecycle",
        "oss:PutBucketLifecycle"
      ],
      "Resource": "acs:oss:*:*:oss-lifecycle-lab-REPLACE_ME"
    }
  ]
}
```

This is a **reference example**—verify bucket-level RAM authorization in current docs, swap in your real bucket, and test `ALLOW/DENY` with the actual role. If dependent actions or extra resource scopes are needed, add only those documented rather than escalating to `AdministratorAccess`.

**Never grant `PutBucketLifecycle` to an upload-handling Spring Boot service.** Upload apps and lifecycle-admin pipelines are separate roles. Enforce RAM roles/STS, MFA/approvals, and ActionTrail change tracking.

### 16.2. Separation of Duties

- **Data owner:** sets retention duration, legal holds, and RPO/RTO.
- **Storage operator:** drafts rules and applies approved changes.
- **Security/compliance:** validates preservation rules, deletion limits, encryption, and logging.
- **Developer:** ensures apps handle cold classes and restore workflows.
- **FinOps:** audits bills, class mix, request/retrieval fees, and cost anomalies.

An automatic deletion rule can accidentally wipe audit evidence, incident logs, or legally mandated records. Retention mandates **must precede** expiration design.

### 16.3. Encryption, Versioning, and Object Lock

- OSS supports object/bucket encryption and KMS integration; changing storage classes **never** makes private data public.
- During restores, preserve strict object read permissions and never open bucket ACLs publicly.
- Versioning helps recover revisions **only until** `NoncurrentVersionExpiration` purges them.
- Object Lock/WORM/retention enforces immutability; verify regional/feature support and policies before pairing with lifecycle.
- Audit config edits via ActionTrail and store rule snapshots (free of credentials) in change-controlled Git repos.

## 17. Observability and Troubleshooting

### 17.1. What to Measure

| Metric or Observation Source | Objective |
|---|---|
| Capacity by storage class | Track Standard/IA/Archive/Cold/Deep mix over time |
| Object count & average size | Catch tiny-object mis-tiering early |
| Noncurrent version growth | Detect versioning preventing expected storage drops |
| Incomplete multipart parts | Catch uncleaned staging costs |
| Request/transition/retrieval costs | Track non-storage OSS charges |
| Sample `LastModified`/`LastAccessTime` | Verify whether objects qualify for rules |
| Lifecycle config IDs/Status | Spot disabled or overwritten rules |
| OSS access logs/SLS & app logs | Catch user errors when objects cool down |
| Restore requests / completion times | Verify cold-data retrieval meets SLAs |
| ActionTrail events | Identify who altered or wiped lifecycle policies |

Inspect **representative sample objects** per prefix/tag/class rather than staring solely at aggregate bills. A rule can work cleanly on 99% of objects while quietly wrecking the critical remaining 1%.

### 17.2. Diagnostic Table

| Symptom | Possible Cause | Checks |
|---|---|---|
| Rule saved yet objects haven't changed class | Not old enough, rule still loading, sweep hasn't run | Inspect Status, Days, creation time, wait a cycle |
| Prefix `logs/app` hits `logs/application/` | String prefix match missing trailing `/` | Use `logs/app/` and test sample keys |
| Rule unexpectedly deleted objects | Overlap; expiration beat transition | Inspect full rule set, precedence, and retention |
| New rule wiped out old rules | `PutBucketLifecycle` replaces **entire config** | Get–merge–put full config; restore backup |
| Moved to IA yet bill went up | 64 KiB floor, retrieval/transition fees, minimum duration | Count tiny objects, review billing breakdown |
| Previously instant object fails to read | Transitioned to Cold/Deep; needs `RestoreObject` | HEAD metadata, restore state, async app flow |
| File still loads via CDN despite cold OSS | CDN still serving cache HIT | Check OSS origin fetches and CDN MISSes |
| `LastAccessTime` ignores views | Tracking disabled, async lag, or CDN cache | Verify tracking and OSS/CDN logs |
| Last-access rule won't cool to Deep Cold | Missing permission/feature/Region support | Check support ticket / quotas |
| Versioning enabled, expiration doesn't cut bytes | Current became delete marker; versions remain | List object versions, check noncurrent rules |
| Noncurrent versions vanished permanently | `NoncurrentVersionExpiration` active | Check rules, ActionTrail, external backups |
| Incomplete multipart parts still billed | Missing `AbortMultipartUpload` or rule mismatch | Check upload IDs, prefix, day threshold, parts |
| Cannot pick Cold Archive on ZRS as expected | Target class supports LRS and alters redundancy | Check class/redundancy/Region compatibility |
| Object deleted before minimum duration | Premature expiration/transition | Inspect Days, billing, and overlapping rules |
| Rule Disabled yet objects still transitioned | Sweep started earlier or processing lag | Check timeline, executor runs, and metadata |
| Cannot delete/expire object | Object Lock, permissions, retention lock, or service error | Check WORM/legal hold/IAM and status |

### 17.3. Layered Investigation Steps

1. **Right bucket and Region?** Confirm bucket name, endpoint, environment, and object key.
2. **Right scope?** Trailing `/` on prefixes, tag/size matching, exclusions, and version IDs.
3. **Right time basis?** `LastModified` vs. `LastAccess`, tracking enabled, and timestamps.
4. **Right status and execution window?** Rule Enabled, loaded, and sweep completed.
5. **Right winning action?** Overlapping rules, conflicting expirations, or colder rules.
6. **Right storage class and read rights?** Metadata, restore state, RAM/bucket policies.
7. **Right cost math?** Minimum duration, 64 KiB floor, request/retrieval fees, multipart/versions.
8. **Right business behavior?** If users cannot read data, fix the policy/restore workflow instead of waiting blindly for the next sweep.

## 18. Capstone Exercise: Designing a Learning Material Lifecycle

**Scenario:** An online learning platform runs Spring Boot on ECS/ACK, stores videos and course records in OSS, and serves hot media via CDN. The company wants to cut historical storage costs while still serving materials on student demand and keeping audit logs per policy.

### 18.1. Business Requirements

- Active course videos are watched heavily every day.
- For 3 months after a course ends, occasional replays still occur.
- After one year, hours-long restore delays are acceptable for certain archived materials.
- Technical logs may expire per retention once approved by data governance.
- Records under legal hold **must never be deleted**.
- Data uses versioning, so historical revisions need dedicated management.
- Every lifecycle change must be auditable and cleanly reversible.
- Objective is cutting **total cost**, not merely GiB storage unit price.

### 18.2. Tasks

1. Classify prefixes `courses/live/`, `courses/completed/`, `audit/exported/`, `tmp/uploads/`, and legal-hold objects.
2. Assign Standard, IA, Archive, or Cold based on max read latency; explain why all videos shouldn't jump straight to Deep Cold.
3. Build a `LastModified` transition schedule satisfying minimum durations with buffer for executor delays.
4. Propose where `LastAccessTime` fits, noting limitations when CDN serves cache HITs.
5. Select prefixes/tags/object-size filters to keep 1 KiB files out of 64 KiB-minimum classes.
6. Decide on versioning and describe current/noncurrent versions plus delete markers under expiration.
7. Configure a **non-deleting** rule on a lab bucket and inspect it via Console or `GetBucketLifecycle`.
8. Demonstrate XML/JSON payloads and the Get–merge–put flow to protect existing rules.
9. Design `AbortMultipartUpload` for stale uploads without touching completed objects.
10. Sketch the Spring Boot API for Cold Archive requests and async restore states.
11. Estimate storage + requests + retrievals + minimum-duration fees, including tiny-object impact.
12. Plan audits/alerts for mis-tiering, premature deletions, noncurrent growth, and restore errors.
13. Write a bad-rule runbook: disable/restore config, audit affected objects, recover versions/backups where available.
14. Execute the test matrix below using lab data, marking which checks are simulated due to daily batch sweeps.

### 18.3. Test Matrix

| ID | Input / Condition | Expected |
|---|---|---|
| T1 | New Standard object under `courses/live/` | Unchanged because rule targets completed only |
| T2 | Object under `courses/completed/`, meeting age & tags | Transitions per policy after executor sweep |
| T3 | Object under `courses/completed-not-approved/` | Does not match prefix `courses/completed/` |
| T4 | 1 KiB object selected for IA | Document 64 KiB minimum billing risk |
| T5 | Object tagged `retention=standard` | Excluded from rule requiring `retention=archive` |
| T6 | Newly saved rule before sweep | Do not expect instant class change |
| T7 | Transitioned to IA, then downloaded | `GetObject` succeeds if authorized; retrieval fee may apply |
| T8 | Unrestored Cold/Deep file | App returns restore-needed status without blocking HTTP for hours |
| T9 | Cold/Deep restore finishes | App grants time-limited authorized download |
| T10 | LastAccess tracking newly turned on | Cannot infer historical reads before activation |
| T11 | Heavy CDN HITs, zero OSS GETs | OSS `LastAccessTime` misses real user views |
| T12 | Two rules same day: IA vs. Expiration | Expiration takes precedence |
| T13 | API PUT submits only new rule | **Risk of wiping old rules**; test readback and diff |
| T14 | Versioning-enabled bucket, current Expiration | Inserts delete marker and demotes current to noncurrent |
| T15 | `NoncurrentVersionExpiration` reached | Old versions permanently deleted |
| T16 | Incomplete multipart past threshold | Parts cleaned by `AbortMultipartUpload` |
| T17 | Legal hold / WORM retention data | Never placed into policy-violating delete rules |
| T18 | ZRS object moves to Cold/Deep | Account for shift to LRS and availability |
| T19 | Manually deleted IA object early | Early-deletion fee may apply |
| T20 | Policy edited and rule disabled | Already-executed actions don't auto-revert; runbook needed |
| T21 | Combined tag and prefix filters | Only objects meeting all conditions are processed |
| T22 | New upload at URL cached by CDN | Lifecycle does not purge CDN or browser caches |

**Deliverables:** lifecycle diagram, class/retention table, at least two Console/XML rules, versioning and multipart analysis, restore flow design, cost model, and test report showing live object metadata outputs.

**Pass criteria:** zero out-of-scope deletions; valid transition spacing; clear precedence understanding; clear last-modified/last-access distinction; Get–merge–Put evidence; app never treats Cold Archive like Standard; documented permissions, cost, and rollback plans.

### 18.4. Self-Check Questions

1. **Do lifecycle rules trigger the instant an object hits day 30?** No. OSS loads rules and runs sweeps asynchronously in batches.
2. **Is prefix `logs/app` equivalent to `logs/app/`?** No; `logs/app` also matches `logs/application`.
3. **Does IA need hours to restore before reading?** No; IA reads immediately, though retrieval fees may apply.
4. **Do Cold/Deep Cold make good origins for real-time APIs?** No, unless an async restore workflow and delay tolerance exist.
5. **Does Standard enforce a minimum storage duration?** No; IA/Archive/Cold/Deep enforce distinct minimums.
6. **What fee can trigger if an IA object is deleted after 5 days?** Shortfall charges for the unmet portion of the 30-day minimum.
7. **Is moving 100,000 1 KiB files to IA guaranteed cheaper?** No; the 64 KiB/object floor and transition requests can outweigh savings.
8. **Does `LastAccessTime` track every image view served by a CDN?** No; CDN HITs bypass the OSS origin.
9. **Can `LastAccessTime` rules directly expire objects?** Not per described mechanics; expiration uses age-based conditions.
10. **In a Versioning-Enabled bucket, does current-version Expiration erase bytes immediately?** No; it normally creates a delete marker and leaves content as noncurrent.
11. **Does `PutBucketLifecycle` append one rule or replace all rules?** It replaces the entire lifecycle configuration.
12. **Two rules on the same day: transition to IA vs. delete—which wins?** Delete.
13. **Does `AbortMultipartUpload` delete completed uploaded files?** No; it cleans only unfinished multipart parts.
14. **Does moving to Deep Cold always preserve ZRS?** No; that class currently uses LRS.
15. **Does rolling back a rule restore files permanently deleted by Expiration?** No; recovery relies on prior versions or independent backups if available.

## 19. Official Alibaba Cloud Documentation

The references below prioritize OSS documentation updated through **October 2026**. Verify limits/pricing by Region, redundancy, bucket type, and date before production rollout:

1. [OSS — Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/): mechanics, sweep schedule, scope, rule precedence, and fees.
2. [OSS — Overview of storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/): Standard, IA, Archive, Cold, Deep Cold, minimum sizes and durations.
3. [OSS — Convert storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes): permitted transition paths, LRS/ZRS, and LastModified/LastAccess rules.
4. [OSS — Lifecycle rules based on last modified time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time): creation, prefixes, expiration, and part cleanup.
5. [OSS — Lifecycle rules based on last access time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-access-time): access tracking, tiering, return-to-Standard, and limits.
6. [OSS — Lifecycle configuration elements](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-elements): XML, JSON, Prefix/Tag/Filter, Transition/Expiration/Abort.
7. [OSS API — PutBucketLifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/putbucketlifecycle): payload and replace-all semantics.
8. [OSS CLI — put-bucket-lifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/put-bucket-lifecycle): `ossutil api put-bucket-lifecycle`, XML/JSON files, and limits.
9. [OSS — Lifecycle examples](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-examples): multi-stage rules, filters, versioned buckets, and parts.
10. [OSS — Manage object versions with lifecycle](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions): current, noncurrent, delete markers, and version recovery.
11. [OSS — Lifecycle rule priorities](https://www.alibabacloud.com/help/en/oss/user-guide/priority-of-lifecycle-rules): deletion and class-transition precedence on overlapping conditions.
12. [OSS — Best practices for Deep Cold Archive](https://www.alibabacloud.com/help/en/oss/user-guide/deep-cold-archive-storage-usage-best-practices): minimum durations, lifecycle tiering, and expiration.
13. [OSS — Avoid early deletion fees](https://www.alibabacloud.com/help/en/oss/how-can-i-avoid-the-cost-of-insufficient-storage): how insufficient-duration fees are calculated.
14. [OSS — Intelligent tiering through LastAccessTime](https://www.alibabacloud.com/help/en/oss/user-guide/intelligent-tiering-through-lifecycle-rules-based-on-last-access-time): access tracking workflow and access-driven transitions.
15. [OSS — Bucket storage class and redundancy](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4): bucket settings and storage-class conversion limits.

**Key takeaway:** Lifecycle design is not just "cool old files, delete later." Follow **classify data → define retrieval/retention SLAs → pick classes and days → check versioning/multipart → pilot in a lab bucket → observe billing and restore readiness**. A successful policy reduces **total cost** while safeguarding data accessibility and recoverability.
