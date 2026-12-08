# Versioning and Recovering Overwritten or Deleted Objects in Alibaba Cloud OSS

## 1. Context and Objectives

The Orders system stores PDF invoices, product images, and report files in **Alibaba Cloud Object Storage Service (OSS)**. A buggy deployment causes the service to upload a file with the same object key but bad content; in another incident, an operator accidentally deletes an active report. Without a history mechanism on the bucket, overwrites or deletions can destroy data needed for recovery.

**OSS Versioning** retains multiple revisions of an object in the same bucket. Once enabled at the right time, the service assigns a **`VersionId`** to writes and inserts a **delete marker** on unversioned deletes. Administrators can locate prior revisions, download them for verification, and restore the required contents.

Within the **Object Storage Service** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson spans from data modeling to hands-on recovery, connecting VPC, ECS, RAM, OSS, databases, security, incident response, observability, and cost control.

After this lesson, learners will be able to:

1. Distinguish `Disabled`, `Enabled`, and `Suspended` bucket versioning states.
2. Explain `VersionId`, current/noncurrent versions, delete markers, and GET/PUT/DELETE behaviors.
3. Recover overwritten objects by **copying a historical version into a new current version**.
4. Recover deleted objects by restoring a prior version or removing a delete marker under controlled procedures.
5. Use the OSS Console and `ossutil` to enable versioning, inspect history, download, and restore specific versions.
6. Design least-privilege RAM policies to block unauthorized permanent version deletions.
7. Combine versioning with lifecycle, backups, replication, monitoring, and retention to balance recoverability with cost.
8. Write a runbook covering preparation, verification, rollback, and data-loss drills in a **lab bucket**.

**Core principle:** Versioning is not equivalent to an immutable backup. Principals holding specific version-deletion rights or lifecycle rules expiring noncurrent versions can still render data unrecoverable.

## 2. How OSS Manages Buckets, Object Keys, and Versions

In object storage, a **bucket** is the container namespace; an **object key** is the logical identifier, such as `invoices/2026/order-1001.pdf`. UI folders are displayed via `/` prefixes rather than POSIX directories as in NAS.

With versioning enabled, one key can hold multiple data versions:

```text
Bucket: orders-invoices-prod (example)
Object key: invoices/2026/order-1001.pdf

2026-11-29 09:00  PUT PDF v1  -> VersionId=A
2026-11-29 10:30  PUT PDF v2  -> VersionId=B (current)

Object key                         VersionId    Status
invoices/2026/order-1001.pdf       B            Current
invoices/2026/order-1001.pdf       A            Noncurrent
```

`A` and `B` are illustrative; real `VersionId` values are OSS-generated, typically long strings. Never infer chronological order by comparing `VersionId` strings lexically. Rely on version listings, modification timestamps, metadata, and the `IsLatest` flag.

| Term | Explanation | Consequence |
| --- | --- | --- |
| Bucket versioning | Configured **at bucket level** | Applies to all matching objects in the bucket, not just one folder |
| Object key | Logical path of an object in the bucket | Multiple versions share the same key |
| VersionId | Identifier of a specific version | Used for targeted downloads, copies, or deletes |
| Current version | Logically latest version | GET without `VersionId` normally fetches this version |
| Noncurrent version | Historical version no longer current | Remains stored and typically continues accruing storage charges |
| Delete marker | Special marker indicating logical deletion | When current, GET without `VersionId` returns 404 |
| Null version | Version with `VersionId` `null`, tied to pre-versioning or suspended state | Can be overwritten when the bucket is suspended |

**Versioning preserves object data and per-version attributes**, yet it is not source-code version control: object revisions have no merge, branch, or business conflict resolution like Git. Applications must still govern business keys, authorized writers, valid payloads, and which revision is published.

## 3. Three Bucket Versioning States

| State | On PUT to Same Key | On DELETE Without `VersionId` | Recoverability |
| --- | --- | --- | --- |
| **Disabled** (default initial state) | Overwrites existing content | Removes object from bucket | No prior-version history provided by OSS Versioning |
| **Enabled** | Assigns a new `VersionId`; old becomes noncurrent | Inserts delete marker; prior versions remain | Prior revisions can be read/copied unless permanently deleted |
| **Suspended** | Creates/replaces a `null` `VersionId`; keeps existing ID'd versions | Inserts/replaces a `null` delete marker per service rules | Existing ID'd history stays, yet new writes lack full protection |

### 3.1. Disabled

New buckets start **Disabled** unless enabled at creation. Overwriting an object while Disabled and enabling versioning afterward **does not bring back lost content**. You must rely on external backups, replicas, or copies if available.

### 3.2. Enabled

Once enabled, OSS assigns a unique `VersionId` to every newly written object in the bucket. Uploading again to the same key creates a fresh version while keeping prior versions. Deleting without a `VersionId` inserts a delete marker without erasing historical versions. Versioning can be enabled at creation or on an existing bucket.

### 3.3. Suspended

**Suspending does not revert to Disabled and does not erase history.** Existing versions with dedicated IDs remain stored per active policies. However, new uploads can receive `null` versions and overwrite prior `null` versions; new deletes can create `null` delete markers. Thus, once suspended, you may lose the ability to undo **subsequent overwrites of the `null` version**.

**One-way rule:** once a bucket has ever been Enabled, it cannot return to never-enabled (`Disabled`/`Unversioned`). It can only toggle between `Enabled` and `Suspended`. Review bucket lifecycle, cost, and application behavior before enabling.

### 3.4. Objects Existing Before Versioning Was Enabled

Objects uploaded prior to enabling versioning carry a **`null` version**. Enabling versioning preserves existing objects and ACLs. Subsequent PUTs generate new `VersionId`s while the prior `null` version becomes noncurrent. When reviewing history, do not mistake `VersionId=null` for an API error or missing object.

## 4. Timeline: How Overwrites and Deletes Affect Data

```mermaid
flowchart TD
    A["PUT valid invoice → Version A"] --> B["Accidental PUT bad invoice → Version B, current"]
    B --> C["DELETE without VersionId → Delete marker M, current"]
    C --> D{"How should we recover?"}
    D --> E["Copy Version A → New Version C, current"]
    D --> F["Delete exact delete marker M → Version B reappears"]
    E --> G["Default GET returns copied Version A"]
    F --> H["Default GET returns pre-delete Version B"]
```

Concrete example:

| Time | Operation | Current | Remaining Data Versions | GET Key Without `VersionId` |
| --- | --- | --- | --- | --- |
| T1 | PUT valid content | A | A | Content A |
| T2 | Accidental PUT bad content | B | B, A | Content B |
| T3 | DELETE without `VersionId` | Delete marker M | B, A | 404 Not Found |
| T4a | Copy A as new revision | C (content A) | C, B, A; marker M becomes noncurrent | Content A |
| T4b (alt branch from T3) | Delete exact marker M | B | B, A | Content B |

Branches T4a and T4b are **independent strategies**—do not execute both blindly without verifying the desired outcome. If B was a bad overwrite, simply removing marker M brings back B, **not A**. When recovering from complex incidents, pinpoint the exact `VersionId` holding clean content.

### 4.1. GET With and Without `VersionId`

- `GET bucket/key` fetches the current version when current is a data object.
- If current is a **delete marker**, unversioned GET normally returns `404 Not Found`.
- `GET bucket/key?versionId=A` retrieves version A if still present and authorized, even when current is a delete marker.
- Permanently deleting A by `VersionId` removes A from OSS Versioning GET/restore paths.

For apps behind public object URLs, CDNs, or HTTP caches, restoring the current object does not instantly refresh every client: check CDN/browser caches, cache headers, and explicit invalidation.

## 5. Enabling Versioning in the OSS Console

### 5.1. Creating a New Bucket

1. Sign into the **Alibaba Cloud OSS Console** and select the right Region.
2. Go to **Buckets → Create Bucket**.
3. Configure bucket name, storage class, ACL (typically **Private**), encryption, and security guardrails.
4. Toggle **Versioning** on during bucket creation.
5. Confirm settings, create the bucket, and verify status shows Enabled.

### 5.2. Enabling on an Existing Bucket

In the current OSS Console:

1. Open **Buckets** and select the target bucket.
2. Open **Content Security → Versioning** (menu names may vary slightly by Console version).
3. Click **Enable Now** and confirm.
4. Verify Versioning status shows Enabled.
5. Under **Object Management → Objects**, toggle **Show** next to **Previous Versions** to view history.

**Change-management check:** before enabling in Production, record approver, app impact, bucket owner, existing lifecycle rules, projected storage growth, and restore targets. Versioning storage is not free; heavily updated buckets can grow rapidly.

## 6. Enabling and Checking via `ossutil`

Alibaba Cloud provides **`ossutil`** as the OSS CLI. The commands below match current documented `ossutil` syntax; install the right version, configure endpoint/Region, and authenticate with an approved RAM Role/STS or credential provider. **Never embed long-lived AccessKeys in code or lab screenshots.**

Assume lab bucket `orders-versioning-lab-example` (illustrative placeholder; substitute your own bucket):

```bash
# Check lab bucket versioning state.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example

# ENABLE versioning: mutates bucket config, run only when authorized.
ossutil bucket-versioning --method put oss://orders-versioning-lab-example enabled

# Re-read status; expect Enabled.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example
```

On `AccessDenied`, check `oss:PutBucketVersioning` for updates and `oss:GetBucketVersioning` for reads; verify exact bucket owner, Region, endpoint, and RAM policy. Denials can also stem from bucket policies or org-level controls.

Command to switch to Suspended (illustrative only; **never use this to fix an object deletion incident**):

```bash
ossutil bucket-versioning --method put oss://orders-versioning-lab-example suspended
```

Suspending does not restore permanently deleted versions and weakens recovery for future writes. Keep versioning Enabled during exercises.

## 7. Inspecting `VersionId` History and Delete Markers

With versioning on, the OSS Console offers a **Previous Versions** view showing both real data versions and delete markers. Inspect the complete list, not just current objects.

### 7.1. Listing in the Console

1. Open **OSS → Buckets → target bucket**.
2. Go to **Object Management → Objects**.
3. Toggle **Show** next to **Previous Versions**.
4. Locate the exact object key and inspect `VersionId`, Last Modified, `IsLatest`, Size, Storage Class, and Delete Marker.
5. Before restoring, **download the candidate version and verify its contents**. Never rely purely on timestamps—a newer version might still be corrupt.

### 7.2. Listing via `ossutil`/OpenAPI

```bash
# List all versions/delete markers in the lab bucket.
ossutil api list-object-versions --bucket orders-versioning-lab-example

# Filter to invoice prefix only.
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix invoices/2026/order-1001.pdf \
  --output-format json
```

`ListObjectVersions` returns **`Versions`** and **`DeleteMarkers`**, each holding `VersionId`, key info, timestamps, and `IsLatest`. When `IsTruncated=true`, output is **incomplete**: paginate using `NextKeyMarker` and `NextVersionIdMarker`; never conclude "older versions are gone" from page one alone.

**Synthetic, truncated** sample output:

```json
{
  "IsTruncated": false,
  "Versions": [
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "B",
      "IsLatest": false,
      "Size": 12530
    },
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "A",
      "IsLatest": false,
      "Size": 12480
    }
  ],
  "DeleteMarkers": [
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "M",
      "IsLatest": true
    }
  ]
}
```

**Note:** `VersionId` values A/B/M are illustrative labels, not real API IDs. Objects can hold additional metadata and older revisions, so verify against live outputs.

## 8. Recovering an Overwritten Object

### 8.1. Scenario

At 09:00, `reports/daily-2026-11-29.csv` holds approved data (`VersionId` A). At 10:00, a broken pipeline uploads an empty file to the same key (`VersionId` B). Unversioned GETs now receive B; data A remains only in history.

**Preferred recovery:** locate A, download/verify A, and **copy A onto the same object key**. Under Enabled versioning, this creates a **new `VersionId` C** as current while preserving A and B for auditing unless removed by lifecycle or permanent deletion.

```text
Before: [B current (bad)] → [A noncurrent (good)]
Copy A to same key
After:  [C current (good content)] → [B noncurrent] → [A noncurrent]
```

Why not just delete B so A becomes current again? Deleting a version can be **permanent**; accidentally deleting A has no undo in versioning. Copying preserves full history and gives cleaner auditability.

### 8.2. Recovering via OSS Console

1. Confirm the bucket is Enabled or still holds accessible history.
2. Go to **Objects** and enable **Previous Versions**.
3. Pick the key and select verified version A.
4. Click **Restore** on version A and confirm updating the current version.
5. Verify afterward: unversioned GET returns the good content, and history shows the newly created revision per service rules.
6. Log before/after `VersionId`s, operator identity, checksum/business verification, and request ID in the incident ticket.

OSS Console documentation calls restoring a historical revision to current "Restore." This **differs** from the "Restore" operation used to thaw **Archive/Cold Archive/Deep Cold Archive** objects: storage-class restore makes frozen bytes temporarily readable without promoting an old version to current.

### 8.3. Recovering via `ossutil revert`

Modern `ossutil` includes `revert` targeting a `VersionId` or relative point:

```bash
# Use only on lab objects after confirming the desired VersionId.
# Restore historical version by actual VersionId (replace PLACEHOLDER).
ossutil revert \
  oss://orders-versioning-lab-example/reports/daily-2026-11-29.csv \
  ACTUAL_VERSION_ID

# Revert to the immediately preceding version per ossutil syntax.
ossutil revert \
  oss://orders-versioning-lab-example/reports/daily-2026-11-29.csv \
  HEAD~0
```

`HEAD~0` steps back to the immediately preceding revision **per `revert` rules**, which may not be the clean revision after multiple bad writes or markers. In real incidents, always specify a **verified `VersionId`** rather than relying on relative offsets. Depending on state, `revert` may delete a current marker or copy an old revision; verify exact behavior in your installed `ossutil` docs beforehand.

### 8.4. Recovering via API/SDK

An internal recovery tool can execute:

1. `ListObjectVersions` on the target key with pagination.
2. `GetObject` with `versionId=A` (or inspect metadata and download A) to verify contents.
3. `CopyObject` from **exact key + `versionId=A`** back to the same bucket/key.
4. Verify `x-oss-version-id` of the new copy and validate current object contents.
5. Audit log key, source `VersionId`, new `VersionId`, checksum, and approver.

**Pseudocode** example (not directly runnable SDK code):

```text
restoreOverwritten(bucket, key, trustedVersionId):
    verifyOperatorApproval(bucket, key, trustedVersionId)
    old = getObject(bucket, key, versionId=trustedVersionId)
    verifyBusinessContentAndMetadata(old)
    result = copyObject(
        sourceBucket=bucket,
        sourceKey=key,
        sourceVersionId=trustedVersionId,
        destinationBucket=bucket,
        destinationKey=key
    )
    verifyCurrentObject(bucket, key, expectedContent=old)
    audit(sourceVersion=trustedVersionId, newVersion=result.versionId)
```

Required API permissions and metadata preservation depend on SDK, encryption/KMS, object size, storage class, and bucket policies. Never assume copying an unrestored cold version or restricted source succeeds automatically.

## 9. Recovering a Deleted Object

### 9.1. Deleting Without `VersionId`: Creating a Delete Marker

Suppose an operator runs `DELETE invoices/2026/order-1001.pdf` in an Enabled bucket. OSS inserts **delete marker M** as current. The file disappears from standard listings and GET returns `404`, while A/B remain in history.

Two recovery options:

| Option | Effect | When to Use |
| --- | --- | --- |
| **Copy a verified data version** as new current | Creates new version C without deleting marker M | Preferred for safe recovery, audit history, or when the pre-delete revision was bad |
| **Delete exact delete marker M** | Permanently deletes M; nearest underlying version becomes current | Only after verifying the revealed version is clean and holding proper authorization |

**Deleting a marker and deleting a data version use the same `VersionId`-targeted API style with vastly different consequences.** Picking the data version's ID permanently erases the content you wanted to save. Before deleting a marker, confirm `DeleteMarker=true` and `IsLatest=true`.

### 9.2. Recovering via Console

Open **Object Management → Objects → Show Previous Versions**, choose the clean data version, and click **Restore**. Never click **Permanently Delete** just thinking it "undoes deletion." If explicitly removing a marker, select the exact **delete marker** row, confirm its `VersionId`, log it, and remember deleting the marker itself cannot be undone.

### 9.3. Recovering via `ossutil`

```bash
# Lab object only. After confirming current is a delete marker and the revision below is clean:
ossutil revert \
  oss://orders-versioning-lab-example/invoices/2026/order-1001.pdf \
  HEAD~0

# Or restore verified data version A directly:
ossutil revert \
  oss://orders-versioning-lab-example/invoices/2026/order-1001.pdf \
  ACTUAL_VERSION_ID
```

With `HEAD~0`, when current is a delete marker, `revert` docs describe removing the marker so the prior revision resurfaces. This **modifies history**, unlike copying which preserves all revisions. For critical data, favor Console Restore or `CopyObject` from an approved source `VersionId`.

### 9.4. Not Every 404 Is a Delete Marker

Before attempting recovery, distinguish:

- Typo in key or different case/prefix (`invoices/a.pdf` vs. `Invoices/a.pdf`).
- Wrong bucket, Region, or endpoint.
- Missing `GetObject` permission or bucket policy block (can appear as 403).
- Current version is a delete marker (404), while historical versions exist.
- Object was **permanently deleted** earlier or never existed in the bucket.
- CDN/browser still caches a 404 even after OSS origin recovery.

Verify `ListObjectVersions`, exact bucket/key, and actual request source before declaring data unrecoverable.

## 10. Warning: Permanent Version Deletions and Suspended Impact

### 10.1. DELETE With `VersionId`

In Enabled or Suspended buckets, a DELETE **specifying `VersionId`** permanently deletes that exact version. If you delete the sole remaining clean version, Versioning cannot magically recreate lost bytes.

| Logical Command | Behavior in Enabled Bucket |
| --- | --- |
| `DELETE /key` | Inserts new delete marker; older versions normally recoverable |
| `DELETE /key?versionId=M` where M is delete marker | Removes marker M; prior version can resurface |
| `DELETE /key?versionId=A` where A is data | **Permanently deletes** version A data |
| Lifecycle `NoncurrentVersionExpiration` | **Permanently deletes** aged noncurrent versions |

**Operational rule:** application accounts/roles typically need only PUT/GET and occasionally unversioned DeleteObject; never hand out `oss:DeleteObjectVersion` or lifecycle-modification permissions to ordinary workers.

### 10.2. Suspended State and `null` Versions

When Suspended, new PUTs can create a `null` version that overwrites any prior `null` version. Unversioned DELETEs can insert a `null` delete marker, replacing prior `null` markers/versions per service rules. Historical versions with unique IDs remain, yet data overwritten while suspended under the `null` version loses prior overwrite history.

**Never use Suspended solely as a cost-cutting shortcut** without assessing risk. To curb costs, analyze retention, churn, and noncurrent version lifecycle rules first, checking alignment with RPO targets.

### 10.3. Versioning Does Not Stop Every Attack

An attacker or buggy script holding permanent version-delete rights, lifecycle-edit rights, or bucket-delete rights can still destroy history. Defending against ransomware and privileged mistakes requires role separation, auditing, independent backups, and—for compliance—OSS WORM/retention features where supported.

## 11. Combining Versioning with Lifecycle to Control Footprint

Versioning protects against accidents yet grows stored data. Uploading a 100 MiB file daily for 30 days accumulates roughly **3,000 MiB of versioned data**, before compression, storage class rules, or deletions. Versioning carries **no activation fee itself**; charges accrue from per-version storage, requests, retrievals, and network traffic.

### 11.1. Current-Version Expiration vs. Noncurrent Expiration

| Lifecycle Action | In Enabled Bucket | Risk |
| --- | --- | --- |
| Current-version `Expiration` | Typically inserts a delete marker; current content becomes noncurrent | Live URLs return 404 even though bytes stay billed |
| `NoncurrentVersionExpiration` | Permanently deletes expired historical versions | Deleted revisions cannot be restored |
| Transition version storage class | Moves versions to cheaper tiers per policy | Retrieval latency/fees; restores may need thawing |
| Expired delete marker cleanup | Purges eligible markers per service rules | Understand behavior when data versions remain |
| Abort incomplete multipart uploads | Purges unfinished multipart parts | Saves money; does not recover objects |

### 11.2. Purpose-Driven Version Retention Examples

| Dataset | Illustrative History Goal | Considerations |
| --- | --- | --- |
| `invoices/` | Long retention per accounting/legal rules, plus independent backups | Verify retention and permanent-deletion risks |
| `reports/daily/` | Keep noncurrent 90 days if business approves | After 90 days, older versions cannot be restored |
| `tmp/` | Short retention, early cleanup | Never store sole recoverable copies here |
| `build-artifacts/` | Retain selected release revisions and checksums | Align with rollback/audit needs |

These are **design illustrations**, not default enabled rules. Never apply a 90-day expiry to invoices simply because temp reports use 90 days. Data owners must sign off on retention, immutability, and recovery risk.

### 11.3. Common Pitfalls

Pre-existing lifecycle rules stay active after enabling versioning. When turning on versioning in Production, audit **every rule**: current expiration, noncurrent expiration, transitions, marker cleanup, and incomplete multipart cleanup. An overly aggressive noncurrent expiry can purge the exact version needed for rollback after a bad deploy.

**Never treat delete markers as a guaranteed 30-day "recycle bin."** OSS Versioning has no default recycle bin; retention of historical bytes depends entirely on explicit version deletions and active lifecycle policies.

## 12. Backup, Replication, ZRS, and Versioning Serve Different Roles

| Mechanism | What It Protects | What It Does NOT Guarantee |
| --- | --- | --- |
| OSS Versioning | Per-key history across normal overwrites/deletes | Permanent version deletions, multi-step app bugs, compromised admin accounts |
| OSS LRS/ZRS | Infrastructure durability/availability per storage class/Region | Bad application writes or user deletions |
| Cross-region replication (CRR) | Copies data across buckets/Regions per config | Not automatically an immutable backup; deletion sync rules apply |
| Independent backup | Isolated recovery points on schedule with separate retention | Requires restore drills; lags latest writes |
| WORM/retention | Blocks edits/deletes during protected window | Does not validate data prior to write or replace full-system backups |
| App audit/business versioning | Tracks which revision is valid and who approved it | Does not replace storage durability or backups |

Define **RPO/RTO** explicitly. Versioning recovers a handful of objects fast, yet if a bug deletes millions of files, identifying right versions, restoring copies, updating DB metadata, and purging CDNs takes time—drill at scale.

For critical buckets, consider backups isolated in a **separate account or permission boundary** unmodifiable by Production apps. CRR replicas do not act as independent backups if source delete privileges propagate to destination replicas.

## 13. RAM Policy: Separating Normal Writes/Deletes from Version Deletions

### 13.1. Relevant Permissions

| Task | Relevant Permission | Principle |
| --- | --- | --- |
| View bucket versioning status | `oss:GetBucketVersioning` | Read-only for auditors/operators |
| Enable/suspend versioning | `oss:PutBucketVersioning` | Approved Platform/Security admins only |
| List object versions | `oss:ListObjectVersions` | For restore operators |
| Read current version | `oss:GetObject` | Scoped by bucket/key/prefix |
| Read historical version | `oss:GetObjectVersion` per corresponding API/policy | Only for principals needing history access |
| Write/copy restored revision | `oss:PutObject` + source version read permission | With payload checks and auditing |
| Normal object delete | `oss:DeleteObject` | Only where business requires |
| Permanent version delete | `oss:DeleteObjectVersion` | Strictly restricted, requires approval |
| Modify lifecycle | Corresponding OSS lifecycle permissions | Separated from app runtime roles |

Exact action names depend on the OSS API/SDK call and context; verify RAM permission tables and bucket policies when authoring live policies. Tools like `ossutil revert` may require combining read, version, copy, and delete permissions depending on the recovery path taken.

### 13.2. Recommended Role Separation

- **Application writer:** reads/writes within its prefix; barred from modifying versioning/lifecycle or deleting historical versions.
- **Restore operator:** lists versions, downloads historical revisions, copies back to current; explicit marker deletion granted per incident.
- **Security auditor:** inspects events, logs, and versioning config without modifying data.
- **Storage administrator:** adjusts versioning/lifecycle only through approved, audited change workflows.
- **Backup operator:** operates in a separate account/boundary keeping backups unreachable by app roles.

Keep Bucket ACL **Private**, enforce least privilege with **RAM Roles/STS** instead of AccessKeys in ECS images/containers, and guard who can alter bucket policies or KMS keys—since decrypt rights govern recovery of encrypted objects too.

### 13.3. Logging and Alerts

Log `PutBucketVersioning`, `PutObject`, `DeleteObject`, `DeleteObjectVersion`, and `PutBucketLifecycle` via ActionTrail/OSS logging/SLS where supported, capturing principal, request ID, bucket/key/version, timestamp, and outcome. Alert on sudden spikes in delete markers, policy edits, or abnormal noncurrent storage growth.

Never store critical logs exclusively inside a bucket the failing application can delete; ship logs to an account/store with independent retention and access controls.

## 14. Business-Level Recovery, Not Just Byte Recovery

Restoring OSS bytes does not automatically restore the application:

- **RDS metadata:** databases often store object keys, ETags, checksums, MIME types, and publish states. Verify DB records still align with the restored revision.
- **Object metadata:** `Content-Type`, `Cache-Control`, tags, and encryption affect client behavior; check whether `CopyObject` preserves or resets metadata per request flags.
- **Checksums:** never assume ETag equals whole-file MD5, especially for multipart or encrypted objects. Rely on trusted app/OSS checksums where supported.
- **Caches:** CDN/browsers may still cache the bad revision or 404; run controlled invalidations or wait out TTLs.
- **Permissions:** restored versions still require valid ACL/bucket policies; never flip to `public-read` to "fix" a 403.
- **Events:** copying/restoring may fire `ObjectCreated`/`Deleted` events or serverless triggers; guard against feedback loops.

**Orders example:** if a PDF invoice was overwritten, support must confirm the exact `orderId`, business revision, signature/total, and customer download result. Picking a file solely by "second-newest timestamp" risks serving the wrong invoice.

## 15. Overwrite/Deletion Incident Runbook

### Phase A — Identify and Contain

1. Record bucket, Region, object key/prefix, and incident start time.
2. Identify symptoms: wrong content, 404, 403, or missing file.
3. If a faulty pipeline is active, **halt the bad writer/deleter** or revoke its credentials per incident procedure so it doesn't overwrite restored data.
4. Inspect bucket versioning state and lifecycle rules without altering config before recording baseline state.
5. Assign incident owner, approver, and blast radius; snapshot `VersionId` lists before mutating anything.

### Phase B — Locate the Clean Version

1. List `Versions` and `DeleteMarkers` for the key/prefix, handling pagination.
2. Download candidate versions separately and verify checksums/contents against business records.
3. Check whether candidate versions sit in cold/archive storage or face KMS restrictions.
4. Confirm the **target `VersionId` to restore**—never assume "second-latest is always right."

### Phase C — Recover

1. Prefer **Console Restore / `CopyObject` of the clean version as a new current version** for single objects.
2. If only a delete marker sits over a verified clean version, removing that **exact marker** is permissible with approval after backing up `VersionId` lists and weighing risks.
3. For batch recoveries, dry-run key lists, restrict prefixes, and respect quotas/rate limits to avoid over-restoring.
4. Record source `VersionId` and new `VersionId` (or deleted marker) in the incident log.

### Phase D — Verify

1. Run an unversioned GET on the key and verify content and metadata.
2. Verify the old `VersionId` remains accessible if using history-preserving copy.
3. Verify RDS metadata, Orders API, CDN, and end-user downloads.
4. Review access logs, alerts, recovery costs, and remaining version footprints.

### Phase E — Prevent Recurrence

Conduct root-cause analysis: which pipeline misfired, which role held `DeleteObjectVersion`, whether lifecycle retention was too short, or whether backups/alerts were missing. Apply approved fixes, drill in a lab bucket, and update runbooks.

## 16. Common Errors and Misconceptions

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| File missing from current listing | Current version is a delete marker | Enable Previous Versions, inspect `DeleteMarkers` |
| 404 persists after restore | CDN cached 404, wrong bucket/key, current still a marker | Check OSS origin directly, inspect history and CDN cache |
| No prior versions exist | Versioning was Disabled, Suspended `null` overwrite, or lifecycle/version deletion | Check enable/suspend timestamps and external backups |
| `AccessDenied` listing versions | Missing `oss:ListObjectVersions`, bucket policy, or RAM condition | Check role/STS and policies |
| Current downloads fine, old version denied | Missing `GetObjectVersion` or KMS rights | Verify `GetObjectVersion` and KMS policies |
| `revert HEAD~0` surfaces wrong data | Immediately prior revision was also bad | Target a verified `VersionId` explicitly |
| Deleted marker yet wrong content remains | Underlying version was a bad overwrite | Copy the clean historical version to current |
| Cannot recover after `DeleteObjectVersion` | Data version permanently erased | Check independent backups/replicas if any |
| Storage footprint balloons | Frequent PUTs/CopyObjects, missing noncurrent expiration | Measure per-version storage, apply approved retention |
| SDK GET with `versionId` fails | Wrong key path/encoding, creds, or `VersionId` | Verify exact request, key case, and response |
| Restoring Archive/Cold Archive version fails | Version sits in cold class needing thaw | Run storage-class restore workflow accounting for fees |
| Downstream API still shows wrong file | App cache, CDN, DB metadata, or async pipeline lag | Check end-to-end data and purge caches carefully |
| Bucket uses OSS-HDFS alongside versioning | Features should not be enabled together | Follow Alibaba Cloud guidance for safe state/cleanup |

**Be careful with `rm -r --all-versions`:** recursive all-version deletes across a prefix/bucket wipe current versions, historical versions, and markers alike. Never embed bulk deletes inside recovery scripts just to "tidy up."

## 17. Lab: Overwriting, Deleting, and Recovering an Object

### 17.1. Environment Setup

Use a **completely separate OSS lab bucket** with zero real data, using a learner-selected name and Region. Document budget, authorized principals, Private bucket ACL, lifecycle rules (if any), and cleanup plan. Never test version deletion in Production buckets.

Assume:

```text
Lab bucket: orders-versioning-lab-example
Object key: reports/lab-001/report.csv
Content A: orderId,amount / o-1,100
Content B: orderId,amount / o-1,999 (bad)
Goal: recover content A after overwrite by B and after DELETE
```

### 17.2. Step-by-Step Lab

1. **Check bucket state:** use Console or `ossutil bucket-versioning --method get`.
2. **Enable versioning:** set Enabled; log timestamp and operator identity.
3. **Upload A:** create local `report-a.csv` and upload to `reports/lab-001/report.csv`.
4. **Overwrite with B:** upload `report-b.csv` to the **same key**; record both `VersionId`s from Console/`ListObjectVersions`.
5. **Observe:** unversioned GET returns B; GET with `VersionId` A returns A.
6. **Recover A:** run Console Restore or `ossutil revert` with `VersionId` A; confirm a new current version holds A.
7. **Delete without `VersionId`:** delete only this lab key; verify default GET returns 404 and a delete marker appears.
8. **Recover from delete:** restore the clean data version via Console Restore; or if practicing marker removal, delete **only the current marker** after checking the underlying version.
9. **Check cost/lifecycle:** inspect version count and storage; test retention settings in the **lab** per approved workflow without deleting needed versions.
10. **Wrap up:** export test logs and retain or delete the lab bucket per policy; before closing a versioned bucket, confirm no current/noncurrent versions or markers linger to accrue fees.

Example `ossutil` commands using local files in your working directory:

```bash
# Prerequisites: local report-a.csv and report-b.csv already created.
# Bucket name is a placeholder. NEVER run on Production buckets.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example

# Only when authorized and targeting a lab bucket:
ossutil bucket-versioning --method put oss://orders-versioning-lab-example enabled

# Upload twice to the same key to create history.
ossutil cp ./report-a.csv oss://orders-versioning-lab-example/reports/lab-001/report.csv
ossutil cp ./report-b.csv oss://orders-versioning-lab-example/reports/lab-001/report.csv

# List object versions.
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix reports/lab-001/report.csv

# Download version A to verify; replace ACTUAL_VERSION_ID_A with real ID.
ossutil cp \
  oss://orders-versioning-lab-example/reports/lab-001/report.csv \
  ./recovered-a.csv \
  --version-id ACTUAL_VERSION_ID_A

# Restore A as current using its exact VersionId:
ossutil revert \
  oss://orders-versioning-lab-example/reports/lab-001/report.csv \
  ACTUAL_VERSION_ID_A

# VERIFY instead of bulk deleting:
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix reports/lab-001/report.csv
```

Run the unversioned DELETE (to create a delete marker) in the **Console on the lab bucket**, selecting a single object key without choosing Permanent Delete. When using CLI, carefully distinguish default key delete from version delete and avoid recursive/`all-versions` flags.

### 17.3. Test Matrix

| Test | Scenario | Pass Criteria |
| --- | --- | --- |
| T01 | Bucket after enabling | Versioning Enabled with state evidence |
| T02 | Upload content A | Current GET returns A; `VersionId` A recorded |
| T03 | Upload B to same key | Current GET returns B; A preserved in history |
| T04 | GET with `VersionId` A | Returns intact A under valid permissions |
| T05 | Copy/Restore A as current | Default GET returns A; new recovery version created |
| T06 | DELETE without `VersionId` | Current becomes delete marker; default GET returns 404 |
| T07 | GET prior version after DELETE | Data version still downloadable if retained and authorized |
| T08 | Recover after delete marker | Current GET returns clean content |
| T09 | App role attempts `DeleteObjectVersion` | Denied by policy |
| T10 | Check billing/lifecycle | Current and noncurrent storage accounted for; retention documented |
| T11 | Simulated CDN or DB metadata lag | Clearly distinguishes healthy OSS from stale cache/DB |

**Deliverables:** A/B/M/C version diagram, real `VersionId`s, command logs, A/B test files, T01–T11 test matrix, recovery runbook, RAM matrix, and cost review. If completing on paper, state expected outcomes clearly without presenting simulated steps as live OSS runs.

## 18. Long-Term Cost Control and Operations

Costs extend beyond current object bytes:

| Cost Category | Cause | Mitigation |
| --- | --- | --- |
| Current + noncurrent storage | Every PUT/CopyObject retains full copies | Forecast version churn; set prefix retention |
| Storage classes | Historical versions moved to IA/Archive/Cold Archive | Account for retrieval fees and minimum storage durations |
| Requests | Version listings, historical GETs, CopyObject, marker deletions | Monitor batch jobs and API call rates |
| Internet/replication traffic | Client downloads or cross-Region replication | Use appropriate endpoints; verify transfer rates |
| Independent backups | Isolated snapshots and restore drills | Budget against RPO/RTO targets |
| Audit/monitoring | ActionTrail, OSS logging, SLS | Right-size retention; avoid logging sensitive data |
| Encryption/KMS | Keys and cryptographic API usage | Review key lifecycle and decrypt rights |

Simple forecast example: 10,000 report files averaging 2 MiB each, updated twice per month with each upload adding a full revision. After one month, historical version data alone adds roughly **39.1 GiB** (10,000 × 2 × 2 MiB), excluding current revisions, multi-month retention, and overhead. These are illustrative figures; actual billing follows storage class, byte-hours, requests/retrievals, and regional rates.

Alert on total storage, noncurrent version counts/bytes, lifecycle edits, and abnormal delete-marker spikes. Periodically drill restoring old versions **before** lifecycle rules expire them.

## 19. Production Readiness Checklist

- [ ] Target buckets, Regions, object prefixes, and RPO/RTO requirements identified.
- [ ] Versioning Enabled/Suspended/Disabled distinguished; no expectation that late enabling recovers prior overwrites.
- [ ] Versioning enabled before critical files are created/edited, alongside independent backups if needed.
- [ ] Applications barred from `oss:DeleteObjectVersion` unless explicitly approved.
- [ ] Versioning/lifecycle admin rights separated from object-write roles and audited.
- [ ] Tooling available to list `Versions`/`DeleteMarkers` with proper pagination.
- [ ] Workflow downloads and verifies historical content before restoring.
- [ ] Recovery favors copying historical versions to a new current version; marker deletion done explicitly only when verified.
- [ ] Team understands unversioned key deletes vs. permanent `VersionId` deletions.
- [ ] Lifecycle rules do not purge noncurrent versions earlier than required recovery windows.
- [ ] Plans cover Archive/Cold Archive thawing and KMS permissions during restores.
- [ ] Interactions tested across CDN, caches, RDS metadata, and event triggers.
- [ ] Independent backups/replication/retention established rather than relying on Versioning alone.
- [ ] Monitoring tracks noncurrent storage, requests, transfers, and cost spikes.
- [ ] Incident runbook defines approvers, scope, logging, testing, and rollback.

## 20. Official Alibaba Cloud References

The official links below verify feature behavior; UI/API capabilities, permissions, and pricing vary by Region, bucket type, and date.

- [Enable versioning for data restoration and version control](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — states, overwrite/delete impacts, activation, and costs.
- [Manage objects in a versioning-enabled bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) — viewing, downloading, deleting, and restoring individual versions.
- [Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker) — 404 when current is a marker, and marker handling.
- [Manage objects in a versioning-suspended bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-suspended-bucket) — `null` versions and limitations when suspended.
- [ossutil: bucket-versioning](https://www.alibabacloud.com/help/en/oss/developer-reference/bucket-versioning) — enabling, suspending, and querying bucket state.
- [ossutil: list-object-versions](https://www.alibabacloud.com/help/en/oss/developer-reference/list-object-versions) — listing `Versions`/`DeleteMarkers` with pagination.
- [ossutil: revert](https://www.alibabacloud.com/help/en/oss/developer-reference/revert-recovery-version) — targeting `VersionId`, `HEAD~n`, `NOW~time`.
- [ossutil: cp download object](https://www.alibabacloud.com/help/en/oss/developer-reference/cp-download-file) — downloading specific versions via `--version-id`.
- [CopyObject API](https://www.alibabacloud.com/help/en/oss/developer-reference/copyobject) — copying historical versions into new current versions.
- [Versioning with lifecycle rules](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — current/noncurrent expiry, marker cleanup, and retention.
- [OSS lifecycle configuration elements](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-elements) — `NoncurrentVersionExpiration`, `Expiration`, and markers.

**Safety note:** Bucket names, timestamps, payloads, `VersionId`s A/B/C/M, and commands in this lesson are illustrative only. All live creation, deletion, or recovery commands must run strictly in lab buckets or approved Production change windows with verified buckets, keys, and `VersionId`s. A `status: WRITTEN` marker confirms only that the Markdown lesson is complete per STEP 4, not content QA sign-off or live recovery validation.
