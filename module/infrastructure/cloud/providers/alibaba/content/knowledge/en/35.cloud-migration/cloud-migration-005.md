# Migrating Files, Objects, and Verifying Integrity

## 1. Context: Moving Data Without Losing Data Meaning

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy and operate applications on Alibaba Cloud using accounts, RAM, VPC, ECS, OSS, databases, containers, and event services; while practicing security, scalability, monitoring, and cost control. A common step during **migrating systems to Alibaba Cloud** is transferring millions of files from an on-premises NAS/file server or objects from S3-compatible storage to **Object Storage Service (OSS)**.

Finishing an upload command does not mean migration is finished. An object might have the right name yet be missing bytes, have the wrong `Content-Type`, lack metadata, get overwritten by an older version, or become unreadable by the application after RAM/KMS permission changes. A Spring Boot application may connect to OSS successfully yet still return HTTP 403 when downloading an invoice, or serve a PDF with a wrong hash.

**Lesson objective:** design and execute a file/object migration process featuring **inventory, integrity proof, delta synchronization, cutover/rollback, and application-layer verification**. This lesson covers file/object data, not migrating an entire database with a single object copy command.

After studying, learners can:

1. Distinguish **POSIX files**, **objects**, object keys, metadata, ACLs, versions, and checksums.
2. Select the right method: **`ossutil` 2.x**, **Data Online Migration**, **SRR/CRR**, **Lightning Cube**, **Jindo DistCp**, or dedicated backup/restore.
3. Build source inventories and path → object key mapping rules, handling Unicode names, zero-byte files, deep paths, and files currently being written.
4. Migrate in two phases—**bulk copy → incremental/delta**—with write freezing or app coordination at cutover.
5. Verify **counts, total bytes, content/CRC-64 or SHA-256, and metadata**; explain why **ETag is not always MD5**.
6. Verify RAM, private buckets, HTTPS, SSE-KMS, keys, and read/write permissions post-migration.
7. Design an auditable runbook with go/no-go thresholds, rollback plan, costs, and post-migration verification.

Accounts, buckets, keys, figures, and commands named `example` in this lesson are **illustrative data**, not real environments authorized for modification. Never run write or delete commands against production without a plan, authorization, and approval.

## 2. Understanding Differences Between Filesystems and OSS

### 2.1. File Servers/NAS and Object Storage Do Not Share Semantics

In a traditional filesystem, files typically have:

- Directory paths, inodes, `uid/gid/mode` permissions, ACLs, owners, `mtime`, `ctime`.
- Symbolic links, hard links, rename/move operations, partial in-place edits.
- Locking/mounting/atomic rename mechanisms depending on the filesystem.

In **Alibaba Cloud OSS**, an object is identified by **bucket + object key** and consists of **byte content + metadata**. OSS uses a flat key namespace; the `/` in `reports/2026/summary.pdf` is a character in the key, not proof of a real POSIX directory. An object is normally replaced by uploading a new object under the same key rather than randomly editing bytes on disk.

| Characteristic | File System / NAS | OSS |
| --- | --- | --- |
| Identity | Path and filesystem metadata | Bucket + object key, optionally with version ID |
| Directories | Structure with filesystem semantics | Prefix of the object key; "folders" are usually a display convention |
| Permissions | UNIX mode, ACL, user/group | RAM policy, bucket policy, ACL, signed URLs, and KMS permissions per config |
| Data edits | Partial write/append depending on filesystem | Usually upload new object; append API exists for matching object types |
| Metadata | Owner, POSIX timestamps, xattrs | HTTP headers and user metadata; does not automatically preserve all POSIX attributes |
| Links/locks | Symlinks/hard links, file locks | Not directly equivalent to POSIX links/locks |
| Listing | Tree traversal | `ListObjects` by prefix, paginated; versioning if enabled |
| Integrity | Hash computable directly on file | CRC-64, Content-MD5/ETag per operation, download/compare checksum |

**Rule:** if an application needs **POSIX semantics, file locks, or random writes**, evaluate NAS or OSS-HDFS and compatibility rather than simply swapping local paths for `oss://...`. OSS suits object data, images/videos, archives, invoices, static assets, backups, and data lakes accessed via object semantics.

### 2.2. Defining Key Mapping Rules

A straightforward convention:

~~~text
Source:
  /data/shop/invoices/2026/11/inv-0001.pdf

Root to migrate:
  /data/shop

Destination:
  oss://shop-migration-stage/invoices/2026/11/inv-0001.pdf

Rule:
  objectKey = relativePath(sourceFile, sourceRoot)
  do not put absolute drive paths into the key
~~~

Check edge cases: uppercase/lowercase names, spaces, accented characters, long names, `#` and `?` characters, overly deep paths, zero-byte files, collisions from Unicode normalization, symlinks, and special files. **OSS keys are case-sensitive**, UTF-8 encoded, and length-limited; verify current rules before normalizing.

If multiple sources have `images/a.png` and merge into one bucket, namespace them like `tenant-a/images/a.png` to avoid **collisions**. Never auto-normalize names or replace characters without saving a reversible mapping.

### 2.3. Metadata Is Also Business Data

| Attribute | Example | If Lost or Altered Wrongly |
| --- | --- | --- |
| `Content-Type` | `application/pdf` | Browser renders/downloads the file incorrectly |
| `Content-Encoding` | `gzip` | Application may decode content incorrectly |
| `Cache-Control` | `private, max-age=3600` | Excessive caching or data leakage |
| `Content-Disposition` | `attachment; filename="invoice.pdf"` | Wrong filename or download behavior |
| Custom metadata | `x-oss-meta-origin-id` | Cannot recover provenance/audit trail |
| Object tags | `data-class=internal` | Tag-based lifecycle and governance stop working |
| ACL/bucket policy | Private / role per prefix | 403, or worse: accidental public exposure |
| Storage class | Standard / IA / Archive | Different retrieval times and restore fees |
| Encryption | SSE-OSS / SSE-KMS | Missing KMS rights render data unreadable |
| Versioning | Current version, version ID | Cannot recover older versions if unmigrated |

No tool by default **preserves all metadata from every source**. Data Online Migration preserves only **partial metadata** depending on source type and documented limits. Build a **metadata mapping** and verify with `HeadObject`/APIs at the destination. `LastModified` at the target can differ from the source; if original timestamps matter, record them in controlled user metadata/manifests rather than assuming OSS `LastModified` equals old `mtime`.

## 3. Surveying Data Before Migration

### 3.1. What Should the Source Inventory Contain?

| Attribute | Purpose |
| --- | --- |
| Source system, account, region/endpoint | Define security boundaries, egress cost, and network path |
| Root/path, bucket/prefix, object count | Establish a clear migration scope |
| Object key or relative path | Verify key mapping and prevent overwrites |
| Size in bytes, total volume | Estimate duration, capacity, and fees |
| Modification time, version ID | Detect deltas, conflicts, files currently being written |
| Checksum with algorithm | Compare source–destination content without mixing up MD5/CRC/SHA-256 |
| Metadata/ACL/encryption | Check permissions, browser behavior, KMS needs |
| Storage class, retention/WORM | Determine whether source is readable or needs archive restore |
| Owner, tenant, sensitivity level | Govern access and required integrity depth |
| Write/read frequency and churn | Choose snapshot/cutover timing and delta approach |

Manifests should record **snapshot time** and **migration batch ID**. An inventory taken at 08:00 does not automatically reflect files created at 09:00; you need a mechanism to track and reconcile changes.

### 3.2. Traceable Verification Manifest Sample

~~~json
{
  "schemaVersion": 1,
  "batchId": "shop-files-wave-01",
  "snapshotAtUtc": "2026-12-01T09:00:00Z",
  "source": {
    "type": "LocalFS",
    "root": "/data/shop"
  },
  "destination": {
    "type": "OSS",
    "region": "ap-southeast-1",
    "bucket": "shop-migration-stage",
    "prefix": ""
  },
  "objects": [
    {
      "sourcePath": "invoices/2026/11/inv-0001.pdf",
      "objectKey": "invoices/2026/11/inv-0001.pdf",
      "sizeBytes": 184532,
      "sha256": "<64 hex chars from source>",
      "contentType": "application/pdf",
      "migrationStatus": "DISCOVERED",
      "verificationStatus": "NOT_CHECKED"
    }
  ]
}
~~~

This JSON is a **project-defined governance format**, not a mandatory Alibaba Cloud schema. Never put access keys, tokens, passwords, or raw personal data into manifests/logs. Store manifests in a read-only/immutable location and link the manifest hash to the ticket to prove approved scope.

### 3.3. Classifying by Difficulty

- **Many small files:** overhead in listing, opening files, and request counts; optimize via batching and tuned concurrency.
- **Few huge objects:** multipart, checkpoints, bandwidth, and checksum time dominate.
- **Files currently being written:** require snapshots or app coordination to pause writes; never trust `mtime` at a single instant.
- **Multi-version objects:** decide whether to migrate all versions or current only; handle delete markers and retention separately.
- **Archive/Cold Archive data:** evaluate restore/tiering and fees before reading or transferring.
- **Critical data:** requires full content verification, not proportional sampling.
- **Rapidly changing data:** requires controlled delta sync and a brief freeze/write stop at cutover.

## 4. Choosing the Right Migration Tool

Per Alibaba Cloud OSS documentation updated in 2026, the main tool groups are:

| Source → Target | Tool or Feature | Suitable When | Key Limitations |
| --- | --- | --- | --- |
| Local file server → OSS, small–medium | **`ossutil` 2.x `cp`** | Need scripting, batch upload, and resumable transfer | Must self-manage host, connectivity, retries, and integrity checks |
| Local file server → OSS, scheduled repeats | **`ossutil sync`** | Need initial sync plus multiple delta runs | Not real-time; risk of target deletion when using `--delete` |
| On-prem LocalFS/NAS → OSS, centralized | **Data Online Migration** with LocalFS/agent where applicable | Need managed tasks, monitoring, reports, and speed limits | Support scope, source rights, bandwidth, and metadata depend on source |
| S3/Azure Blob/GCS/COS/S3-compatible → OSS | **Data Online Migration** | Supported data source, want managed migration | Egress from source cloud; check overwrite, object versions/metadata |
| OSS bucket → bucket in same region | **`ossutil cp`** (small–medium), **SRR** (as needed) | Copy objects, sync buckets | SRR is not a synchronous transaction and scope must be checked |
| OSS bucket → bucket in different region | **Cross-Region Replication (CRR)** | Need async inter-region object replication | Lag, replication rules, version/delete semantics, and fees |
| HDFS → OSS/OSS-HDFS | **Jindo DistCp** | Distributed big data in Hadoop | Format, metadata, and commit semantics compatibility |
| Massive volume, limited Internet | **Lightning Cube (offline migration)** | TB–PB with physical transfer per supported program | Device shipping, lead time, security, and separate fees |
| A few small files | OSS console / SDK `PutObject` | Testing, simple migration | Unsuitable for large-scale orchestration |

**Do not confuse Alibaba Cloud CLI `aliyun` with `ossutil`:** both are CLIs, but their operations and credential configurations differ. OSS migrations commonly use **`ossutil` 2.x**, OSS SDKs, or Data Online Migration; check the exact version and help output.

### 4.1. Risk-Based Selection Rules

1. Can both source and target be **fully scanned**? Are list permissions and pagination available?
2. Can data **pause writes** during an approved window? If not, what delta strategy guarantees zero missed objects?
3. Must **multiple versions, object metadata, ACLs, user metadata, or retention** be preserved?
4. Which **Internet, VPC, Express Connect/VPN** paths and bandwidth limits exist?
5. Are **per-object reports** and resumable retries required?
6. Are **in-transit/at-rest encryption**, cross-region, or cross-account transfers required?
7. Do migration duration and egress/storage/request fees fit the plan?

## 5. Multi-Phase Migration Architecture

### 5.1. Data Flow and Verification

~~~mermaid
flowchart LR
  SRC[("Source file server / S3 / OSS")]
  INV["Inventory + manifest<br/>size, key, hash, metadata"]
  MOVE["ossutil or<br/>Data Online Migration"]
  STAGE[("OSS staging bucket/prefix")]
  CHECK["Reconcile: key/count/size<br/>checksum + metadata"]
  APP["Spring Boot app<br/>canary read/write"]
  CUT["Controlled cutover"]
  AUD["SLS / ActionTrail / migration logs"]
  SRC --> INV
  SRC -->|"bulk + delta"| MOVE
  MOVE --> STAGE
  INV --> CHECK
  STAGE --> CHECK
  CHECK -->|"PASS"| APP
  APP -->|"acceptance"| CUT
  MOVE -.-> AUD
  CHECK -.-> AUD
  CUT -.-> AUD
~~~

Keep the **source intact during the rollback window** and use a **dedicated target bucket/prefix** so existing production objects are never overwritten accidentally. Switch traffic/read paths only after both data verification and application tests pass.

### 5.2. Execution Phases

| Phase | Activity | Control Gate |
| --- | --- | --- |
| 0 — Discovery | Source inventory, key/metadata mapping, load estimate | Zero "unowned" datasets |
| 1 — PoC | Migrate a representative sample, compare hashes/metadata, test app | Prove tooling and mapping |
| 2 — Bulk | Transfer large historical volume, throttled to protect source | Resumable, auditable jobs/reports |
| 3 — Delta | Transfer files/objects added or changed since bulk started | Delta set tracked, race-free |
| 4 — Freeze/cutover | Stop writes or use another consistency mechanism, run final delta, verify | Go/no-go and switch authorization |
| 5 — Stabilization | App canary, 403/404/5xx, latency, checksums, backlog | SLIs met, zero missing/corrupt objects |
| 6 — Retire source | Only after approved retention/rollback window | Owner confirmation, full backups and audit |

**Warning:** "Migration task completed" is only a transport status. Per the [Data Online Migration verification guide](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration), the service **does not automatically guarantee data consistency**; users must verify source–destination parity and confirm separately.

## 6. Preparing Security and Connectivity

### 6.1. Separating Identities and Permissions

| Principal | Permissions Typically Needed | Avoid |
| --- | --- | --- |
| Migration source reader | List/Get on exact bucket/prefix or read source directory | Full source admin, source delete rights |
| Migration destination writer | Put/List and multipart APIs on target prefix; metadata/tags if needed | DeleteBucket, public ACL, writing outside prefix |
| Verification reader | List/Head/Get on source and destination | Write/delete rights or reading out-of-batch data |
| Application cutover role | Business read/write rights on target OSS bucket | Self-modifying account-wide policies |
| Auditor | View jobs/reports and supported cloud API changes | Reading secrets, editing logs, deleting backups |

Use **RAM roles/short-lived STS credentials** when running from ECS/ACK or with supported identity federation. Data Online Migration has credential/trust requirements by source type; when a third-party source AccessKey is unavoidable, store it in an approved mechanism, minimize scope, and schedule revocation/rotation post-migration. Never use root AccessKeys.

### 6.2. Target Bucket and KMS

- Create the bucket in the **region matching residency and latency requirements**; verify endpoints from where the tool runs.
- Keep buckets **private**; avoid public-read for invoices, customer data, and internal files.
- Consider **SSE-OSS/SSE-KMS** per threat model and compliance; upload/download roles and verification roles need proper KMS rights when using CMKs.
- Enforce **HTTPS/TLS**; when running from ECS in the same region, evaluate private endpoints to avoid Internet egress within supported scope.
- Check **bucket versioning**, lifecycle, retention/WORM, logging, and policies **before** transferring.
- For highly sensitive data, consider application-layer encryption; however, account for comparing **ciphertext bytes** versus **plaintext bytes** accordingly.

### 6.3. Testing Network Paths and Impact

Source NAS/file servers may still serve live applications. Scanning millions of files or computing full checksums can spike IOPS. Raising concurrency abruptly can starve other services of network bandwidth.

Before migrating, measure throughput, latency, IOPS, CPU, and OSS request performance. Limit `--job`, `--parallel`, and `--maxupspeed` per `ossutil` help, starting small and scaling after benchmarking. In Data Online Migration, apply rate limits or off-peak scheduling if the source carries critical business load.

## 7. `ossutil` 2.x Usage Examples: Uploading Files and Objects

### 7.1. Checking the Tool and Permissions

Assuming **Linux Bash shell**, source directory `/data/shop/exports/`, target `oss://shop-migration-stage/exports/`. Run only in an approved test environment:

~~~bash
# Check version and syntax first.
ossutil version
ossutil cp --help
ossutil sync --help

# List bucket/prefix and verify matching permissions.
ossutil ls oss://shop-migration-stage/
~~~

**Never embed literal AccessKeys in commands or documentation.** Configure `ossutil` credentials via RAM/STS/environment methods supported by your version. Permission to list a bucket does not prove permission for `PutObject` or `KMS Decrypt` on objects.

### 7.2. Testing One File, Then a Small Directory

~~~bash
# Example uploading one test file; this WRITES to the target bucket.
ossutil cp \
  /data/shop/exports/invoices/inv-0001.pdf \
  oss://shop-migration-stage/exports/invoices/inv-0001.pdf

# Upload a vetted small batch; -r processes directory trees.
ossutil cp \
  /data/shop/exports/sample/ \
  oss://shop-migration-stage/exports/sample/ \
  --recursive --job 3
~~~

**Note:** exact syntax and flags depend on the `ossutil` version. `cp` supports upload/download/copy, automatic multipart for large files, and resumable transfers via checkpoints. Read `ossutil cp --help` on the installed version; do not apply `ossutil` 1.x flags to 2.x.

### 7.3. Bulk Upload with Checkpoints

~~~bash
# Run only in an authorized lab exercise.
# Do not use --delete, and never switch ACL to public-read.
ossutil cp \
  /data/shop/exports/ \
  oss://shop-migration-stage/exports/ \
  --recursive \
  --job 6 \
  --checkpoint-dir /var/tmp/ossutil-migration-checkpoints
~~~

For large files, `ossutil` selects **resumable/multipart transfer** above thresholds. After network interruptions, rerun under matching conditions to resume; protect the checkpoint directory from unintended edits. Abandoned multipart uploads leave **billable incomplete parts**; configure lifecycle rules to clean up abandoned multiparts after an approved period without deleting active uploads.

Do not assume `cp` automatically verifies all pre-existing target content. If target objects already exist, confirm the **overwrite/ignore-existing** and metadata strategy before running on real datasets.

### 7.4. Delta Sync with `sync`

~~~bash
# Sync local source to OSS target on a schedule/batch.
# Lock scope with exact source folder and target prefix.
ossutil sync \
  /data/shop/exports/ \
  oss://shop-migration-stage/exports/ \
  --job 4
~~~

Unlike `cp`, `sync` scans both source and destination before transferring; per 2026 docs, the default source file limit is **2 million** and the maximum configurable limit is **5 million** per sync run. Beyond that scale, partition prefixes/batches or pick another tool. Depending on comparison mode, `--update` can trigger heavy `HEAD` requests and request fees.

**Do not use `--delete` during migration/cutover unless a separate plan verifies every difference and approves deletion.** This flag causes `sync` to delete target objects absent from the source, which is dangerous if the target already holds objects created by the application after bulk copy. See [ossutil sync local-to-OSS docs](https://www.alibabacloud.com/help/en/oss/developer-reference/sync-synchronize-local-files-to-oss).

### 7.5. How `cp` and `sync` Differ

| Criterion | `ossutil cp` | `ossutil sync` |
| --- | --- | --- |
| Goal | Copy/upload/download specified resources | Bring two datasets closer into sync |
| Source/target scan | Can start copying while scanning source | Scans both source and target before transfer |
| Scale | No `sync`-style file count cap documented | Default 2M, max 5M source files/run |
| Multipart/resume | Yes for large files | Yes per workflow |
| Delete target objects missing at source | No `--delete` option like `sync` | Has `--delete` option, high risk |
| Delta behavior | Must specify copy/batch conditions | Handles changes per command comparison logic |
| Best suited for | Clear bulk and batch copies | Final delta when source/target are controlled |

**Do not treat `sync` as real-time synchronization:** it runs only when invoked or scheduled. To achieve real-time/near-real-time updates for a live writing application, design object-write pipelines or supported source–destination replication; OSS SRR/CRR works **between buckets**, not by watching a local directory. See [scheduled synchronization with ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/configure-scheduled-synchronization-tasks).

## 8. Data Online Migration: Moving from Other Object Storage to OSS

### 8.1. When to Choose the Managed Service

**Data Online Migration** fits when syncing from AWS S3, Azure Blob, GCS, Tencent COS, S3-compatible object storage, HTTP/HTTPS, or LocalFS via supported methods; the console manages **source addresses, destination addresses, migration tasks, progress, and reports**.

Managed execution avoids copy scripts on every server, but still requires correct permissions and overwrite modes. Migrating from another cloud over the Internet can incur **egress charges at the source provider**.

~~~mermaid
flowchart LR
  SOURCE["S3 / GCS / Azure Blob / COS / LocalFS"]
  ADDRESS["Source address<br/>endpoint, scope, credential"]
  TASK["Data Online Migration<br/>task + speed limit"]
  DEST["Alibaba Cloud OSS<br/>target bucket/prefix"]
  REPORT["Migration report<br/>success/fail, CRC, metadata"]
  VERIFY["Independent verification<br/>count, hash, metadata"]
  SOURCE --> ADDRESS --> TASK --> DEST
  TASK --> REPORT --> VERIFY
  DEST --> VERIFY
~~~

### 8.2. Controlled Task Creation Workflow

1. Create **source data address**: endpoint, source bucket/prefix, access mode, region, and **read-only** credentials within allowed scope.
2. Create **destination data address**: dedicated bucket/prefix, RAM role for `PutObject` and needed APIs; configure encryption, tags, and lifecycle.
3. Create migration task: choose source/target, object selection, **overwrite policy**, file/version handling, and supported schedule.
4. Set **bandwidth throttling** or run off-peak to protect the source system.
5. Monitor task progress, throughput, failures, retries, and reports. Never treat a 100% progress bar as proven integrity.
6. Verify source–target **count/content/metadata**, review failure reports, and run retries/remediation if needed.
7. Once confirmed, complete the **Confirm data integrity and consistency** status in the console per service guide.

When S3/object stores have versioning enabled, explicitly decide whether to **migrate current objects only or all versions**; listing versions and handling delete markers require different permissions than standard `ListObjects`. Never assume migration restores full version history identically by default.

### 8.3. Important Service Limitations

- The tool reads from sources over standard APIs; behavior varies by provider and storage class.
- Copied metadata is **partial**, omitting some custom/ACL/ownership/timestamp fields under source semantics.
- If a target object shares the same key and overwrite is enabled, **target data is overwritten**; hence use a dedicated staging prefix.
- Concurrent source reads and target writes can skew verification; establish a clear source snapshot/freeze/cutover.
- The service **does not guarantee data consistency by itself**; verification and sign-off remain the migration team's responsibility per [official guidance](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration).

## 9. OSS → OSS: Distinguishing Copy, SRR, and CRR

### 9.1. Same-Region Copy

For objects in the same region, `ossutil cp` supports copying objects to another bucket/path in that region per current docs. Good for medium datasets and repeatable batches. For massive datasets or ongoing sync, evaluate **Same-Region Replication (SRR)**.

### 9.2. Cross-Region Replication

Per current docs, **`ossutil cp` does not support direct OSS → OSS cross-region copying**. Across two buckets in different regions, use **CRR** or a suitable Data Online Migration/download-upload architecture. CRR is **asynchronous replication**, so:

- Check rule creation time and whether **historical data** is replicated or needs a separate initial backfill.
- Monitor replication lag/failed operations; do not just check that a rule exists.
- Versioning and **deletion propagation** follow specific rules; do not enable delete replication without a data-protection plan.
- Target bucket metadata, encryption/KMS, ownership, and policies need separate evaluation.
- A CRR rule meant for DR/backup **does not replace** a migration process with a defined cutover and verification.

### 9.3. Decision Table

| Scenario | First Choice | Mandatory Additions |
| --- | --- | --- |
| Same account/region buckets, few hundred GB | `ossutil cp` | Integrity manifest, metadata check |
| Many TB between same-region buckets | SRR or Data Online Migration per workflow | Historical backfill, lag, status, and reconciliation |
| Cross-region buckets | CRR | Replica lag, scope/deletes, cutover |
| External S3 → OSS | Data Online Migration | Source egress, MD5/CRC/metadata mapping |
| Local NAS → OSS, continuously written | Bulk + delta + freeze/CDC by source | Handle `mtime`/renames/deletes, final reconciliation |

## 10. Verifying Integrity: Count, Content, and Metadata

Alibaba Cloud Data Online Migration defines three validation dimensions: **file count, file content, and partial file metadata**. A rigorous check separates all three and records per-dimension results instead of declaring a "match" just because total bytes are close. See [Data Online Migration validation workflow](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration).

### 10.1. Count and Manifest Reconciliation

Let:

~~~text
S = set of object keys in source snapshot scope
D = set of object keys in destination snapshot scope

MissingKeys    = S - D
UnexpectedKeys = D - S
CommonKeys     = S ∩ D
~~~

Only when source/destination are locked to a **compatible snapshot point** should sets S and D match exactly. If the destination holds out-of-batch canary/cutover objects, UnexpectedKeys must be **classified**, never auto-deleted.

| Result | Meaning | Action |
| --- | --- | --- |
| MissingKeys non-empty | Source objects absent at destination | Retry exact IDs/keys; check filters, permissions, and reports |
| UnexpectedKeys non-empty | Target objects absent from manifest | Classify new writes/collisions/pre-existing target data; do not delete rashly |
| Same key, different size | Corrupt content, transformation, or source updated | Hold cutover for that object; compare versions and hashes |
| Same count, different keys | Object sets still mismatch despite equal counts | Compare key sets, not just counts |
| Same count & size, different hash | Byte corruption or version mismatch | Download to verify, retry exact version |

Every OSS listing API uses **pagination**. Pulling only the first page of `ListObjects` to compare against the full source causes false results. Manifests must normalize key encoding and version points before comparison.

### 10.2. ETag, MD5, CRC-64, and SHA-256

| Algorithm/Field | Support and Purpose | Limitations |
| --- | --- | --- |
| **ETag** | API object identifier, useful for detecting changes | **Not always equal to full-object byte MD5**; multipart/copy can compute ETag differently |
| **Content-MD5** | Client sends Base64 MD5 on PutObject/UploadPart; OSS checks received data | Not automatically an end-to-end SHA-256; for multipart, each part differs from whole object |
| **CRC-64/ECMA-182** | OSS returns `x-oss-hash-crc64ecma`; compare with CRC-64 of source bytes | Must use identical CRC variant; some legacy objects/parts may lack it |
| **SHA-256 application checksum** | Strong cloud-independent hash, suited for end-to-end manifests | OSS does not store SHA-256 by default for every object; must compute/stream bytes separately |
| **Size and LastModified** | Fast filter, cheaper than reading full payload | Insufficient to prove byte-level integrity |

**Critical rule:** compare checksums using **the same algorithm, the same byte payload, and the same object version**. Never compare a CRC-64 string to SHA-256, or treat a multipart ETag as a whole-file MD5. Per [OSS Data Verification docs](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/), `PutObject` normally has an ETag matching the byte MD5, whereas other creation methods may not.

### 10.3. How CRC-64 Is Used

In OSS, CRC-64/ECMA-182 appears in the `x-oss-hash-crc64ecma` header where supported by the operation/object. During upload, tools/SDKs can validate CRC-64 between client and received data; for post-migration verification, fetch CRC-64 from **`HeadObject`/migration reports** and compare it with CRC-64 computed on **source bytes**.

If the source is S3 and lacks a compatible CRC-64 ECMA header, **stream/read the source to compute it** with the matching algorithm. To verify SHA-256 across all data, stream-download to compare or use an application-generated pre-migration SHA-256 manifest; a self-written `sha256` metadata tag is merely a claim until verified against actual bytes.

**Do not enable `--disable-crc64` purely for speed without an alternative verification method.** With multipart uploads, check per-part and whole-object checksums per supported API/SDK; `Content-MD5` on `CompleteMultipartUpload` verifies only the **request body of the complete call**, not the entire object's bytes.

### 10.4. End-to-End SHA-256 for Critical Objects

For business data needing high assurance:

1. Compute **SHA-256 of source files** from a stable snapshot, saving along with source key/size/version into a manifest.
2. Transfer data via `ossutil` or Data Online Migration.
3. Use a tool/SDK to read the **exact target object version**, streaming bytes to compute SHA-256.
4. Compare both SHA-256 digests and sizes, marking `VERIFIED` on match; inspect metadata separately.
5. On mismatch: retain source, block cutover for that object, investigate source drift/overwrite/encoding/client transforms, and retry.

For large objects, stream hashes in chunks to avoid loading entire files into RAM. For data encrypted at the **application layer** before transfer, clarify whether you are comparing **ciphertext bytes** or **plaintext bytes**; two different layers cannot be compared directly.

## 11. Practical Code: Generating a Source SHA-256 Manifest

This is **illustrative Python code for learning**; no execution is needed while authoring. It only reads a source directory and writes a local JSON manifest; **it does not connect to the cloud or delete anything**. Run in an environment authorized to read mock data.

~~~python
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_stream(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(chunk_size):
            digest.update(block)
    return digest.hexdigest()


def build_manifest(root: Path):
    root = root.resolve(strict=True)
    results = []
    keys_seen = set()

    for path in sorted(root.rglob("*")):
        # Do not follow symlinks to avoid escaping root or cycles.
        if path.is_symlink() or not path.is_file():
            continue

        rel = path.relative_to(root).as_posix()
        if rel in keys_seen:
            raise ValueError(f"Object key collision: {rel}")
        keys_seen.add(rel)

        before = path.stat()
        checksum = sha256_stream(path)
        after = path.stat()

        # Fail-closed if the file changed while reading.
        if (before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            raise RuntimeError(f"Source file changed during hashing: {rel}")

        results.append({
            "objectKey": rel,
            "sizeBytes": after.st_size,
            "mtimeNs": after.st_mtime_ns,
            "sha256": checksum,
        })

    return {
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "sourceRoot": str(root),
        "count": len(results),
        "items": results,
    }


if __name__ == "__main__":
    source = Path("/data/shop/exports")
    manifest = build_manifest(source)
    output = Path("./migration-source-manifest.json")
    output.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Manifest entries: {manifest['count']}")
~~~

**Limitations:** checking size/mtime before and after **does not strictly prove snapshot consistency** if an app rewrites content while preserving timestamps; use **filesystem snapshots, freeze, app quiesce, or version-aware sources** when concurrent writes occur. The script also does not handle hard links/sparse files, special files, or POSIX ACLs, and should not hold hundreds of millions of entries in RAM: at large scale, export manifests in **streaming/paginated** fashion and lock source versions.

### 11.1. Verifying an Object by Sample Download

Example **read** operation on a migrated object:

~~~bash
# Run on a verification host with OSS GetObject permission.
ossutil cp \
  oss://shop-migration-stage/exports/invoices/inv-0001.pdf \
  ./verification/inv-0001.pdf

# SHA-256 on downloaded file and original at the same snapshot.
sha256sum ./verification/inv-0001.pdf
sha256sum /data/shop/exports/invoices/inv-0001.pdf
~~~

Conclude identical bytes only when SHA-256 matches; if the source changed after the snapshot, compare against the **frozen copy** or exact source version. `sha256sum` is a Linux/macOS example; on Windows use the equivalent command such as `Get-FileHash -Algorithm SHA256`.

### 11.2. Sampling vs. Full Verification Strategy

In massive migrations, re-downloading every object to hash can consume excessive time and egress. Tier your approach:

| Tier | Objects | Verification Method |
| --- | --- | --- |
| **Mandatory 100%** | Invoices, contracts, irreplaceable data, legal files | Per-key existence, size, compatible SHA-256/CRC-64, critical metadata |
| **100% inventory + selective content** | Regenerable assets, long-term logs | Full key/size/count + stratified sample hashing |
| **Stratified sample** | Massive datasets under tight verification budgets | Sample across file sizes, storage classes, prefixes, Unicode, multipart, hot/cold |

**Sampling does not replace full checks** where legal/correctness rules require 100% assurance. [Data Online Migration documentation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration) also recommends full validation for core business data.

## 12. Verifying Metadata, Versions, and Permissions Post-Migration

### 12.1. Metadata Comparison Sample

~~~json
{
  "objectKey": "invoices/2026/11/inv-0001.pdf",
  "expected": {
    "contentType": "application/pdf",
    "contentDisposition": "attachment",
    "cacheControl": "private, max-age=3600",
    "dataClass": "internal",
    "access": "private"
  },
  "actual": {
    "contentType": "application/pdf",
    "contentDisposition": "attachment",
    "cacheControl": "private, max-age=3600",
    "dataClass": "internal",
    "access": "private"
  },
  "status": "PASS"
}
~~~

Format is illustrative. For metadata that legitimately changes during migration (such as `LastModified`), compare against an approved **mapping rule** rather than demanding all fields match verbatim. If `Cache-Control` differs for static assets, check CDN caching/invalidation.

### 12.2. Version Testing

For versioned sources, decide explicitly:

- Migrate **only the current version** or full history?
- Which permissions are needed to list/get **version IDs**?
- How to handle **delete markers**, expired versions, and legal holds?
- Might old versions need recovery if users discover bugs post-cutover?

Never assume matching object keys guarantee content from the **same point in time**. When objects have source version IDs, record the version ID in the manifest and fetch/compare using that exact version. Current-only sync may be right for the application, provided **source backups exist** if history still holds value.

### 12.3. Testing Permissions Using Real Roles

Test at least:

1. **Uploader role:** can write objects to assigned prefix, **cannot** write outside prefix.
2. **Reader role/API:** retrieves expected object, has KMS decrypt permission when using CMK.
3. **Tenant isolation:** User A cannot fetch User B's objects via signed URL/API.
4. **Anonymous caller:** cannot access private objects.
5. **Auditor:** reading reports and logs does not grant reading plaintext documents.

Run security tests in staging/canary under granted rights; never try exploiting production. If the app gets 403 errors, inspect RAM, bucket policies, signed URL expiry, CORS, endpoint/region, and KMS before widening permissions to `oss:*` on all buckets.

## 13. Delta Migration and Zero-Loss Cutover

### 13.1. Why Bulk Copy Alone Is Insufficient

Suppose bulk copy starts at 00:00 and finishes at 05:00; meanwhile customers upload 1,000 new invoices and edit 50 images. If you only move the 00:00 dataset, **the destination misses 1,050 changes**. If `sync` runs while the app writes continuously, an object can change between listing and transfer.

Options:

| Strategy | When Used | Risks / Controls |
| --- | --- | --- |
| **Short write freeze** | Can temporarily pause uploads at cutover | Easy to verify final snapshot; requires communicating downtime |
| **App-level dual-write** | Can write to both stores with a journal | Must handle partial failures, idempotency, replay, conflicts |
| **Event-based replication** | Source emits reliable events with recovery scans | Late/duplicate/out-of-order events; needs periodic reconciliation |
| **Incremental batch sync** | Moderate write rate, clear schedule | Not real-time; needs final freeze/delta and verification |
| **Bucket SRR/CRR** | OSS → OSS within supported scope | Asynchronous; check lag/version/delete semantics |

**Dual-write does not automatically guarantee consistency**: if writing succeeds at source but fails at target, the app needs a durable outbox/queue and object-ID/version reconciliation. Without that machinery, **a brief write freeze + final delta** is far easier to prove.

### 13.2. Example Cutover Timeline

| Milestone (Assumed) | Activity | Go/No-Go |
| --- | --- | --- |
| T−7 days | PoC, key mapping, network/IAM/KMS, initial manifest | At least one round-trip file succeeds |
| T−3 days | Bulk transfer, handle failed objects, measure throughput | Reports stable with source checkpoint |
| T−1 day | Incremental sync and 100% inventory reconciliation | Zero missing critical files |
| T−30 min | Source snapshot/freeze or scheduled write stop | Owner confirms write state |
| T | Final delta + checksum/metadata check | 0 mismatches on mandatory data |
| T+ | Switch app config/canary to OSS | HTTP 403/404/5xx and business SLIs pass |
| T+24 hours | Compare access logs, audit, cost, and residual diffs | Decide keep source/rollback or proceed |

Schedule is **illustrative**; include local time, UTC, operator, and safe rollback cutoff in real change tickets.

### 13.3. Switching Spring Boot Configuration

Before cutover, the app reads files via local/NFS; after cutover, it uses the appropriate OSS SDK, resolving object keys from mapping/business IDs. Put a feature flag behind the switch:

~~~yaml
# Conceptual config example; contains no secrets.
storage:
  mode: oss
  bucket: shop-migration-stage
  region: ap-southeast-1
  prefix: exports/
  enableFallbackReadToSource: false
  verifyObjectMetadata: true
~~~

Business checks needed:

- Upload API returns consistent object key/version without false-positive success.
- Download API serves proper `Content-Type`, `Content-Disposition`, and tenant authorization.
- Range requests or streaming work for large files if supported by the app.
- CORS, signed URL expiry, CDN caching, and custom domains are configured properly.
- When an object is missing at target, logs include a trace ID to decide retry vs. controlled fallback.

**Never leave source read fallback enabled indefinitely:** fallback hides missing objects at the target so migration never truly completes. If used, measure fallback hit rate, enforce a TTL, and alert on anomalies.

### 13.4. Rollback

Safe rollback requires the source to remain recoverable with no unreversed **new writes** existing solely at the target. Once the app starts writing to the target OSS, rollback cannot just flip a flag back to source; you must:

1. Inventory every object created/modified/deleted post-cutover.
2. Decide how to replay/merge back to source or promote target as the new authoritative store.
3. Verify data and security on the rollback source.
4. Revert configuration and test business flows.
5. Preserve logs and snapshots from both sides during investigation.

Rollback criteria and the **point of no rollback** must be approved before cutover, avoiding rushed decisions during an incident.

## 14. Performance and Cost Optimization

### 14.1. Estimating Transfer Duration

~~~text
Ideal time (seconds)
  = total bytes to transfer × 8 / effective throughput (bits/second)

Actual time
  = transfer time + request overhead + retries + source scanning
    + throttling + checksum verification + delta/cutover
~~~

For example, **1 TiB** at **100 Mbit/s** effective throughput takes about **24.4 ideal hours** for a single pass. If bandwidth is shared, millions of small files exist, or 100% of data must be re-read for verification, total duration can be much longer. Run a **representative 10–100 GiB benchmark** to measure real throughput instead of trusting theoretical link speeds.

### 14.2. Cost Breakdown

| Component | Potential Charges |
| --- | --- |
| Source cloud | Data egress, GET/LIST requests, Archive retrieval, API charges |
| Network | Express Connect/VPN, Internet bandwidth, transfer acceleration if enabled |
| Target OSS | Storage by class, PUT/LIST/HEAD/GET, abandoned multipart parts, replication |
| Verification | GET data to hash, per-object HEAD, scan/list; egress if downloaded over Internet |
| KMS | Encryption/decryption requests and key instances by type |
| Tools/agents | Compute/VMs running `ossutil`, temp disks, Data Online Migration, or offline devices |
| Cutover | Dual-running both locations, CDN revalidation, source cleanup/retention |

**Do not cut verification costs by skipping integrity checks altogether.** Instead, select full vs. sampled depth by data criticality, use private networks where supported, and optimize scanning/hashing via manifests.

### 14.3. Factors That Slow Migration

- Massive numbers of tiny files (few KiB each) → high request volume and filesystem traversal overhead.
- Excessive `--job`/parallelism → CPU/memory/context-switching, quotas, throttling/EOF errors.
- Source NAS serving live production workloads → competing read IOPS.
- Reading un-restored Archive/Cold Archive objects → not immediately accessible.
- Credential/role errors, expired signed URLs, KMS permissions.
- Files mutating mid-upload → forces retries and version re-checks.
- Using `--update` across millions of keys → huge HEAD request counts.
- Restarting multipart uploads from scratch due to deleted/inaccessible checkpoints.

## 15. Monitoring, Reporting, and Common Failures

### 15.1. Metrics to Track per Batch

| Metric | Meaning |
| --- | --- |
| `source_count` / `destination_count` | Object counts in source/destination snapshots |
| `missing_keys` / `unexpected_keys` | Namespace discrepancies |
| `bytes_transferred` / `bytes_verified` | Transferred and verified volume |
| `checksum_mismatches` | Byte mismatches among verified objects |
| `metadata_mismatches` | Content-Type, tags, ACLs, etc. differing from mapping |
| `retry_count` / `failed_objects` | Transfer reliability and remediation load |
| `migration_throughput_mbps` | Actual throughput over time |
| `delta_lag_seconds` | Delay syncing source changes to target |
| `app_oss_403_404_5xx` | Post-cutover application impact |
| `verification_coverage` | Fraction of objects/bytes fully hash-checked |

These are **team-proposed metric names**, not all built into the console. Data Online Migration reports, `ossutil` logs/checkpoints, OSS access logs/SLS, ARMS, and ActionTrail supply different pieces of evidence. Never log plaintext files, AccessKeys, or tokens.

### 15.2. Troubleshooting Matrix

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| Source and destination counts differ | Missed listing page, wrong exclude/filter, active source writes | Paginate listings fully, normalize snapshot/version, inspect missing set |
| Same ETag but hashes fail comparison | ETag is not standard MD5 for multipart | Compute SHA-256/CRC-64 over identical bytes |
| Same size but SHA-256 differs | Content altered, object overwritten, wrong key mapping | Halt cutover, inspect version/timestamp, retry |
| 403 downloading object | RAM/bucket policy, signed URL, KMS, endpoint | Test with real role, trace request ID |
| PDF/image downloads but fails to open | Wrong Content-Type/Encoding/Disposition | Run `HeadObject`, check metadata mapping |
| Object key characters changed | Unicode normalization, URL encoding, relative path mapping | Compare raw/encoded keys in manifest, check edge cases |
| Slow upload or many 429/5xx | Excessive concurrency, source IO, or OSS throttling | Lower jobs, backoff retries, measure throughput |
| Unexpected multipart storage charges | Aborted uploads, unresumed checkpoints | Check `ListMultipartUploads`, configure lifecycle cleanup |
| Delta still missing at cutover | Concurrent source writes, non-real-time sync | Freeze, final delta, reconcile snapshots |
| Archive data unreadable | Not yet restored/rehydrated | Schedule restore, estimate fees, check status |
| SRR/CRR lag | Async replication, rules/scope/permissions | Monitor lag, retry, verify at target |
| Task "Completed" yet mismatches exist | Tool does not verify on user's behalf | Inspect count/CRC/metadata reports, run remediation |

### 15.3. Per-Object Lifecycle States

~~~text
DISCOVERED
   |
   v
QUEUED --> TRANSFERRING --> TRANSFERRED
                             |
                             v
                        VERIFYING
                       /         \
                     PASS        FAIL
                      |            |
                      v            v
                  VERIFIED      RETRY/REVIEW
                      |
                      v
                   CUTOVER_READY
~~~

Never transition a batch to `CUTOVER_READY` while **unresolved mismatches** remain on mandatory objects. If discrepancies are waived for low-criticality data, log the exact **exception list, impact, and approver**.

## 16. Lab Exercise: Migrating Invoices and Images from File Server to OSS

**Hypothetical scenario:** a Spring Boot app stores PDF invoices and product images on an office file server. Data totals **250,000 files** (~2 TiB), including zero-byte files, accented filenames, and large images; users upload daily. Goal: migrate to OSS `ap-southeast-1`, private bucket using a RAM role, preserving HTTP metadata, 100% invoice hash verification, and minimal downtime.

### Task 1 — Design the Source Inventory

Build a table:

| Attribute | What to Record |
| --- | --- |
| Path/source file ID | Original path and business ID |
| Proposed object key | Mapping avoiding collisions, Unicode issues, and bad prefixes |
| Size, source version/mtime | Distinguish changing vs. stable files |
| SHA-256, file type | Byte verification |
| `Content-Type`, `Cache-Control` | Metadata mapping |
| Business class and owner | Full vs. sampled validation rules |
| Status | `DISCOVERED`/`TRANSFERRED`/`VERIFIED`/`FAILED` |

Analyze handling of symlinks, hard links, hidden files, zero-byte files, open files, and files exceeding multipart thresholds.

### Task 2 — Choose Method and Justify

Compare **`ossutil cp + sync`** with **Data Online Migration LocalFS/agent**. Select based on network topology, file count, downtime window, metadata, and reporting needs. State why `sync --delete` is avoided.

### Task 3 — Write a Bulk/Delta Plan

1. Pilot 100–1,000 representative files and measure hashing/upload speeds.
2. Create a private bucket and prefix-scoped role.
3. Run bulk upload with the approved tool.
4. Save failures, checkpoints, and object lists.
5. Run scheduled delta syncs and a **final delta after stopping writes**.
6. Verify counts, bytes, invoice SHA-256 hashes, and metadata.
7. Canary test API upload/download after updating configuration.

### Task 4 — Build an Integrity Test Suite

| Test | Expectation |
| --- | --- |
| Full key-set comparison | Zero missing mandatory invoices |
| Zero-byte file | Object exists with exact key and size 0 |
| Unicode names and special chars | Keys unchanged outside approved mapping |
| Large multipart file | Full-file SHA-256 matches; do not compare ETag directly to MD5 |
| `Content-Type` and `Content-Disposition` | PDFs open/download properly |
| Private bucket and tenant isolation | No cross-tenant reads; anonymous denied |
| Final delta | Files created right before freeze exist at right version |
| KMS/role | Read/write works under right role without overly broad permissions |
| App-level test | API serves exact invoice bytes and business states |

### Task 5 — Go/No-Go and Rollback

Define thresholds: 0 mismatches on invoices; all required object keys present; critical metadata passes; canary HTTP 403/404/5xx within bounds; rollback data source intact. Provide a **procedure to reconcile post-cutover writes** if reverting to the file server.

### Task 6 — Post-Migration Audit and Report

Populate summary table:

| Metric | Illustrative Result to Fill |
| --- | --- |
| Source total objects / bytes | Frozen inventory values |
| Transferred objects / bytes | Tool/report values |
| Verified keys / bytes | Full-checked and sampled portions |
| Failed/mismatch/exceptions | List of IDs and owners |
| Delta lag at cutover | Actual measured lag |
| Metadata failures | Details, scope, and remediation |
| Business SLI | Invoice upload/download, 403/404/5xx |
| Cost | Egress, storage, requests, KMS, overlap |
| Status | PASS/NO-GO and approvals |

**Deliverables to submit:** `migration-plan.md`, `source-manifest.json`, `key-mapping.md`, `integrity-report.md`, `cutover-runbook.md`, and `post-migration-audit.md`. These are **illustrative lab artifacts**, not instructions to create extra files inside this module during lesson authoring.

## 17. Mistakes to Avoid

1. **Deleting source immediately when transfer job says Completed:** verify and honor the rollback window first. See [migration and post-check workflow](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/what-to-do-next).
2. **Comparing only total file counts:** equal counts can still hide mismatched key sets.
3. **Comparing only file sizes:** two equal-sized files can have different contents.
4. **Comparing multipart ETags to whole-file MD5s:** not consistent across operations. See [ETag/MD5/CRC-64 rules](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/).
5. **Ignoring metadata:** wrong `Content-Type`, ACL, `Cache-Control`, storage class, or KMS breaks apps.
6. **Using `--delete` without review:** accidentally deletes target objects absent from source.
7. **Ignoring files currently being written:** unstable snapshots/`mtime` lead to missing or mismatched versions.
8. **Not paginating inventory listings:** only processes the first page of listed objects.
9. **Assuming one `sync` run equals real-time sync:** subsequent changes never propagate automatically.
10. **Using one admin credential for migration:** widens blast radius if leaked.
11. **Maxing concurrency from the start:** saturates NAS/network and triggers throttling.
12. **Treating SRR/CRR as synchronous transactions:** replication requires monitoring lag and mismatches.
13. **Lacking a runbook once target accepts writes:** rollback is no longer just swapping source URLs.
14. **Skipping verification costs:** re-downloading to hash incurs GET/egress fees that must be budgeted.
15. **Believing OSS equals a POSIX filesystem:** breaks apps needing old file locks/renames/permissions.
16. **Forgetting versioning, retention, and Archive:** historical or cold files may remain unmigrated.

## 18. Self-Check Questions

1. Why does OSS object key `a/b/c.pdf` not prove a POSIX directory `a/b` exists?
2. For a file server containing symlinks and hard links, what must be done before converting to OSS objects?
3. Is a successful migration task sufficient proof of data integrity? What are the three verification dimensions?
4. Why cannot a multipart object's ETag be used by default as the whole-file SHA-256/MD5?
5. Explain the roles of `Content-MD5` and `x-oss-hash-crc64ecma`, and how the two mechanisms differ.
6. If the source creates new files while `sync` runs, why are a final delta and write freeze/replay needed?
7. Describe how to reconcile two object key sets using `S−D` and `D−S`.
8. A bucket holds both current objects and many older versions. How do you decide migration scope?
9. If the target OSS is private and the invoice download API returns 403, which permissions and configs must you check?
10. When migrating S3 from another cloud to OSS, which charges arise at the source provider?
11. When should Lightning Cube be chosen over Internet upload?
12. Why is enabling cross-region replication without monitoring lag insufficient for cutover?
13. If 5 minutes after cutover new objects exist only in target OSS, what steps are needed to roll back to the file server?
14. For legal data requiring strict integrity, is sampling sufficient? Why or why not?

## 19. Alibaba Cloud References

Official documentation to check syntax and limits by OSS version/region/source type:

1. [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview) — choosing methods, SRR/CRR, Lightning Cube, Jindo DistCp.
2. [Data Online Migration — Product overview](https://www.alibabacloud.com/help/en/data-online-migration/product-overview/what-is-data-online-migration) — managed migration, agent mode, and supported sources.
3. [Data Online Migration — Background information](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/background-information-for-migration-to-oss) — source and destination limitations.
4. [Data Online Migration — Prepare a migration](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/preparations-for-migration-to-oss) — source/destination credentials.
5. [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss) — overwrite, scope, and throttling.
6. [Data Online Migration — Validate consistency](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration) — count/content/metadata; requires independent verification.
7. [Data Online Migration — Migration reports](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/what-to-do-next) — failure reports, checksums, and migrated fields.
8. [OSS — Data verification: ETag, MD5, CRC-64](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/) — characteristics of each checksum.
9. [OSS — CRC-64 ECMA verification](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64) — retrieving and comparing CRC-64.
10. [OSS — ossutil cp](https://www.alibabacloud.com/help/en/oss/developer-reference/cp/) — upload, download, same-region copy, multipart/resume.
11. [OSS — ossutil sync local to OSS](https://www.alibabacloud.com/help/en/oss/developer-reference/sync-synchronize-local-files-to-oss) — max file limits, flags, and `--delete` warning.
12. [OSS — Scheduled sync using ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/configure-scheduled-synchronization-tasks) — not real-time for local sources.
13. [OSS — Manage object metadata](https://www.alibabacloud.com/help/en/oss/user-guide/manage-object-metadata-10) — Content-Type, Encoding, Cache, and user metadata.
14. [OSS — Product concepts](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss) — buckets, keys, prefixes, object model.
15. [OSS — Object key constraints](https://www.alibabacloud.com/help/en/oss/terms-2) — case sensitivity, UTF-8, and name lengths.
16. [Data Online Migration — Migrate Amazon S3 to OSS](https://www.alibabacloud.com/help/en/data-online-migration/background-information-for-migration-from-amazon-s3-to-oss) — Internet egress and migration reports.

**Expected outcome:** a file/object migration is only complete when you can prove **right object set → right bytes/versions → right metadata and permissions → app reads/writes properly → final delta misses zero changes → rollback path and audit evidence exist**. Data transport tools are only the vehicle; **reconciliation and controlled cutover** protect data integrity and system continuity.
