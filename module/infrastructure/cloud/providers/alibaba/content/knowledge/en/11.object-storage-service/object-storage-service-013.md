# Event Notifications and Event-Driven Object Processing on Alibaba Cloud OSS

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration. A real-world upload workflow does not end when an object saves successfully: the system must also **verify format, run security checks, generate thumbnails, transcode videos, extract metadata, update application state, and notify users**. Performing all of this inside the upload HTTP request drives up latency, invites timeouts, and hurts scalability.

**OSS event notifications** let applications react when object operations occur. Instead of polling an entire bucket asking "is there a new file yet?", you configure event types, object key scopes, and targets. Events route to **Simple Message Queue (SMQ, formerly MNS)**, **Function Compute**, or **EventBridge** via supported integrations. Workers or serverless functions consume events, inspect the object, and execute work asynchronously.

> **Core principle:** an event is a **signal that an OSS operation occurred**—it does not guarantee the file content is safe, grant read permissions, or provide exactly-once transactional delivery. Systems require **filtering for upload-completion events, idempotency, retries, live state checks, and data protection**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event producer**, **event notification rule**, **consumer**, **queue**, **trigger**, **retry**, and **dead-letter queue (DLQ)**.
2. Choose appropriate events across **ObjectCreated**, **ObjectRemoved**, **ObjectModified**, **ObjectDownloaded**, and **ObjectReplication** for business flows.
3. Explain why `ObjectCreated:*` can fire multiple times during a single multipart upload, and when to use `PutObject`, `PostObject`, and `CompleteMultipartUpload`.
4. Configure **OSS → SMQ queue** or **OSS → Function Compute**, comparing native OSS triggers with EventBridge-based OSS triggers.
5. Use **prefixes/suffixes** to filter objects and prevent infinite trigger loops when functions write outputs back to OSS.
6. Parse **OSS event payloads** and **EventBridge CloudEvents**, extracting bucket, key, timestamp, event type, and request ID.
7. Design **at-least-once + idempotent** upload pipelines using job keys, checkpoints, retries, DLQs, and DB state machines.
8. Practice generating thumbnails/metadata in Function Compute, inspect logs, and test single PUTs, multipart uploads, overwrites, failures, and duplicate events.
9. Enforce RAM least privilege, private buckets, request/function/queue cost controls, and end-to-end observability.

## 2. Why Process Objects via Events?

### 2.1. Synchronous vs. Event-Driven Processing

**Synchronous approach:** browser uploads video to backend; backend ingests bytes, inspects codecs, extracts thumbnails, scans payloads, writes DB, and finally responds. For large videos, execution drags on, failed requests restart from scratch, and API servers exhaust CPU or connection pools.

**Event-driven approach:** backend verifies permissions and issues upload URLs/STS, browser uploads straight to OSS, OSS emits an event when the final operation succeeds, and background workers process it. The browser receives **upload completed** quickly, then polls `PROCESSING → READY` from the app API.

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant API as App Backend
  participant OSS as OSS private bucket
  participant Q as SMQ queue
  participant W as Worker/Function
  participant DB as Database
  U->>API: Request upload permission
  API->>DB: Create PENDING asset + planned object key
  API-->>U: Signed upload URL or short-lived STS
  U->>OSS: Upload object
  OSS-->>U: Success
  OSS-->>Q: Matching ObjectCreated event
  Q->>W: Deliver notification
  W->>OSS: Read/inspect object
  W->>OSS: Write variant or artifact
  W->>DB: Idempotent READY / FAILED transition
  W-->>Q: ACK/delete message after commit
  U->>API: GET /assets/{id}/status
  API-->>U: READY + authorized read URL
~~~

**Two distinct completion milestones:** OSS returning **upload success** means bytes landed per the API call—**not** that antivirus, thumbnailing, or moderation finished. Frontend UX should clearly surface both stages.

### 2.2. Events Carry Metadata, Not Object Bytes

Notifications normally contain **bucket, object key, event type, timestamp, size, ETag, Region, and request ID**—never the full image or video. Consumers use **`GetObject`/`HeadObject`** via SDK/API with authorized credentials to download or inspect metadata.

Never embed AccessKeys inside events "for worker convenience." Events pass through queues and logs; credentials belong in **RAM roles / STS**. If workers handle personal data, queues, logs, and artifacts must obey matching retention and access policies.

### 2.3. Common Use Cases

| Scenario | Typical Trigger Event | Downstream Work |
| --- | --- | --- |
| User uploads avatar | `ObjectCreated:PutObject` or `PostObject` | Validate format, build thumbnail/WebP, update DB |
| Large multipart video upload | `ObjectCreated:CompleteMultipartUpload` | Verify whole file, transcode, build manifest |
| Copy object to public prefix | `ObjectCreated:CopyObject` | Refresh search index, inspect metadata, check policy |
| Object deleted | `ObjectRemoved:DeleteObject` / `DeleteObjects` where supported | Update index, audit log, handle tombstones |
| Metadata edited | `ObjectModified:UpdateObjectMeta` | Sync search/cache metadata |
| Lifecycle storage class change | `ObjectModified:ChangeStorageClass` | Review retrieval policies and costs |
| Bucket replication | `ObjectReplication:ObjectCreated` or equivalent | Sync destination metadata if needed |
| Cold/Deep Cold Archive restore | `ObjectRestore:FinishRestore` | Kick off post-restore processing |
| Track downloads | `ObjectDownloaded:GetObject` if needed and supported | Auditing/analytics; budget carefully for high frequency |

Exact event names and availability depend on **notification mechanism, trigger type, Region, and product version**. Never assume every event in this table fires on every target type.

## 3. Event Taxonomy: Which Operations Emit Events?

### 3.1. Most Important `ObjectCreated` Events

| Event | When It Fires | Start Processing **Whole New Object**? |
| --- | --- | --- |
| `ObjectCreated:PutObject` | Single-PUT upload succeeds | **Yes**, if app uses `PutObject` |
| `ObjectCreated:PostObject` | Form POST upload succeeds | **Yes**, if using `PostObject` |
| `ObjectCreated:CopyObject` | Object copied | Depends on workflow; copied objects may need processing |
| `ObjectCreated:AppendObject` | Bytes appended to appendable object | Careful: an append may not mean the file is finished |
| `ObjectCreated:InitiateMultipartUpload` | Multipart upload **initialized** | **No**: complete object does not exist yet |
| `ObjectCreated:UploadPart` | Individual part uploaded | **No**: parts aren't assembled yet |
| `ObjectCreated:UploadPartCopy` | Part copied | **No**: not assembled yet |
| `ObjectCreated:CompleteMultipartUpload` | Multipart finalized; parts merged into object | **Yes**, true completion point for multipart |
| `ObjectCreated:PutSymlink` | Symlink object created | Not by default: resolve symlink target and policy |
| `ObjectCreated:*` | All `ObjectCreated` ops, including multipart steps | **Avoid** using indiscriminately for "one finished file = one job" |

**Example:** uploading a video via multipart with 1 `InitiateMultipartUpload`, 3 `UploadPart` calls, and 1 `CompleteMultipartUpload` emits **five events** under `ObjectCreated:*`. A function listening to the wildcard and treating each as a finished file wastes downloads, hits race conditions, and burns money. Pipelines expecting finished files should select **`PutObject` + `PostObject` + `CompleteMultipartUpload`**, adding `CopyObject` when relevant. Picking exact events **cuts multi-step upload chatter**, yet **never replaces idempotency** for duplicates or retries.

### 3.2. Deletions and Object Versions

OSS deletion carries multiple semantics:

- **`DeleteObject`**: deletes by key or version per API call.
- **`DeleteObjects`**: batch deletes multiple objects.
- **Versioning-enabled buckets**: deleting a key **without `versionId`** normally creates a **delete marker**, unlike permanently erasing a specific version. Notification behavior can differ—or **omit `ObjectRemoved:DeleteObject` when creating a delete marker** per Function Compute docs.
- **Lifecycle/replication**: service-driven changes may emit distinct event categories; pick matching events and confirm destination support.

Immediately deleting DB records on a delete event risks losing records on mere delete markers or concurrent new uploads to the same key. Design **tombstone/version-aware reconciliation** before irreversible DB changes.

### 3.3. Filter Events at the Source

Match events to the **actual upload method**, not just file extensions. If mobile apps use PUT, listening only to `PostObject` catches nothing; multipart tools finalize with `CompleteMultipartUpload`. Test with the **exact SDK/uploader your app uses** before locking down rules.

## 4. Three Ways to Integrate OSS Events

### 4.1. OSS Event Notification → SMQ Queue or HTTP Endpoint

Using **SMQ (Simple Message Queue, formerly MNS)**:

~~~mermaid
flowchart LR
  OSS["OSS bucket: uploads/"] --> RULE["Event Notification Rule"]
  RULE --> SMQ["SMQ event/topic + subscription"]
  SMQ --> Q["SMQ queue or HTTP endpoint"]
  Q --> W["Worker on ECS/ACK/Function"]
  W --> DB["State DB"]
  W --> DEST["OSS processed/"]
  DLQ["DLQ/failed-job store"] -.-> W
~~~

You choose **Event Type**, **Prefix/Suffix** scope, and **Endpoint**. SMQ routes notifications to queues or HTTP endpoints per rule/subscription. Consumers can be long-running ECS/ACK workers or functions triggered downstream.

**Advantages:** queues buffer bursts, letting workers control concurrency, retries, and progress; great for long jobs or replayable pipelines. **Costs:** SMQ and worker compute fees, plus managing queues/topics/subscriptions, timeouts, retries, and DLQs.

Per OSS Event Notification docs updated September 23, 2026, notifications can fail to deliver to SMQ; OSS provides `x-oss-event-status` (Base64) in responses where supported to check delivery status. **Never equate upload success with guaranteed consumer receipt.**

### 4.2. Native OSS Trigger → Function Compute

With a **native OSS trigger** in Function Compute:

- Create a handler function.
- Pick **OSS** trigger, source bucket, event types, object prefix/suffix, and service role.
- Function invokes automatically on matching events.
- Bucket and function must reside in the **same Region**; current docs cap **native triggers at 10 per bucket**.
- Each native trigger supports **one prefix and one suffix**; **regular expressions** and wildcards inside prefixes/suffixes are unsupported.
- Native triggers on the same bucket with **overlapping event match scopes** can be rejected to avoid duplicate invocations. For fan-out across workflows, consider EventBridge.

~~~mermaid
flowchart LR
  U["Upload source/photo.jpg"] --> OSS["OSS bucket"]
  OSS -->|"Native OSS trigger: source/ + .jpg"| FC["Function Compute"]
  FC -->|"GetObject → resize"| OBJ["OSS processed/photo.webp"]
  FC -->|"Update status"| DB["RDS / metadata"]
  OBJ -.->|"Output outside source/ prefix"| OSS
~~~

**Advantages:** zero worker server management, fast setup for lightweight pipelines. **Limits:** watch concurrency, timeouts, memory, and quotas; long-running or multi-stage workflows often fit queues and workflow engines better.

### 4.3. EventBridge-Based OSS Trigger → Function Compute or Downstream

**EventBridge-based OSS triggers** fit multi-prefix/suffix filters, flexible routing, fan-out to multiple consumers, or supported cross-Region setups.

Per Function Compute docs updated April 15, 2026:

- Supports **multiple** prefix and suffix values per trigger (still no **regex/fuzzy matching**).
- Allows multiple EventBridge triggers with identical conditions without native semantic-uniqueness blocks.
- Scales past the **10 native OSS triggers/bucket** cap; EventBridge-based triggers carry a separate quota (current docs cite up to **50**).
- Newly created EventBridge triggers may take roughly **30 seconds** to become active.
- Offers **Sync** or **Async Invocation** and **Push Formats** such as **CloudEvents / RawData**; payload structure differs from native triggers.
- Supports cross-Region routing in supported patterns—account for permissions, transfer fees, and data residency.

| Criterion | OSS → SMQ | Native OSS → FC | EventBridge-based OSS → FC |
| --- | --- | --- | --- |
| Target | Queue/HTTP via subscription | Function Compute | Function via EventBridge, flexible routing |
| Buffering / scaling | Queue buffers bursts; worker controls rate | FC scales by invocations/quotas | EventBridge + FC per sync/async config |
| Multiple consumers | Multiple subscriptions/routes per config | Blocked on overlapping event scopes | Clean fan-out via rules/targets |
| Prefix/suffix | Source rule filters | Single prefix and single suffix | Multiple prefixes/suffixes, no regex |
| Region | Check OSS/SMQ regional support | Bucket and function **same Region** | Cross-Region options where supported |
| Payload | OSS notification JSON (encoded in SMQ) | Native OSS JSON `events[]` | CloudEvents or RawData |
| Best for | Long batches, retries/DLQ, spiky loads | Lightweight transforms, simple pipelines | Multi-route, fan-out, richer rules |

Quotas differ across **OSS Event Notification rules**, **native FC triggers**, and **EventBridge triggers**—never apply one limit to another. Check Console quotas in your Region before deploying.

## 5. Payload Formats: Native OSS Notification vs. EventBridge CloudEvents

### 5.1. What's Inside a Native OSS Notification?

OSS event notifications use JSON containing an **`events` array**. The sample below is **decoded, truncated, and synthetic**, not a live event:

~~~json
{
  "events": [
    {
      "eventName": "ObjectCreated:CompleteMultipartUpload",
      "eventSource": "acs:oss",
      "eventTime": "2026-11-29T04:00:00.000Z",
      "eventVersion": "1.0",
      "oss": {
        "bucket": {
          "name": "learning-uploads-example",
          "arn": "acs:oss:ap-southeast-1:1234567890123456:learning-uploads-example",
          "ownerIdentity": "1234567890123456"
        },
        "object": {
          "key": "source/course-17/video-01.mp4",
          "size": 10485760,
          "eTag": "EXAMPLE-ETAG"
        },
        "ossSchemaVersion": "1.0",
        "ruleId": "example-rule-id"
      },
      "region": "ap-southeast-1",
      "requestParameters": {
        "sourceIPAddress": "192.0.2.15"
      },
      "responseElements": {
        "requestId": "EXAMPLE-REQUEST-ID"
      },
      "userIdentity": {
        "principalId": "example-principal"
      }
    }
  ]
}
~~~

**Field breakdown:**

| Field | Meaning | Usage in Handler |
| --- | --- | --- |
| `events[]` | One notification can hold multiple records | Loop over **every event**; never hardcode `events[0]` alone |
| `eventName` | Operation type, e.g., `ObjectCreated:PutObject` | Filter to operations your pipeline handles |
| `eventSource` | OSS source `acs:oss` | Validate event origin |
| `eventTime` | ISO 8601/UTC timestamp | Tracing and diagnostics; never use as unique key |
| `oss.bucket.name` | Source bucket | Target exact resource and permissions |
| `oss.object.key` | Object key | Logical key to fetch, not a local filesystem path |
| `oss.object.size` | Object byte size | Guard workload limits before downloading |
| `oss.object.eTag` | Object ETag at event time | Reference validator; **not always MD5** |
| `oss.ruleId` | Rule that emitted the notice | Trace rule/pipeline |
| `region` | Bucket Region | Initialize OSS client with matching endpoint/Region |
| `responseElements.requestId` | OSS request ID | Debugging and correlation; not guaranteed unique event ID |

Real payloads may include `deltaSize`, `objectMeta`, `position`, `readFrom`, `readTo`, `xVars`, and identity fields depending on operation. **Optional fields are not guaranteed to appear.** Validate required fields and ignore unknown additions gracefully.

### 5.2. SMQ Delivery Encoding Layers

OSS Event Notification docs describe notification payloads as **Base64-encoded JSON**. SMQ wraps this in its own queue/topic delivery envelope. Depending on **SDK/push target**, consumers may receive:

1. An SMQ message holding a **Base64-encoded JSON** field → Base64-decode, then parse JSON.
2. Pre-decoded JSON string unpacked by an SMQ library → parse directly.
3. HTTP callback with a custom envelope → verify/parse envelope first, extract body per docs.

**Never guess and double-decode Base64.** During testing, log **safe envelope metadata only** and verify exact structure against your chosen SDK/target before writing production parsers. Never dump full messages containing sensitive filenames.

### 5.3. EventBridge: CloudEvents Differ from Native JSON

EventBridge OSS triggers can deliver **CloudEvents**. Conceptual example (synthetic values):

~~~json
{
  "specversion": "1.0",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "subject": "acs:oss:ap-southeast-1:1234567890123456:learning-uploads-example/source/photo.jpg",
  "id": "example-event-id",
  "time": "2026-11-29T04:00:00.000Z",
  "datacontenttype": "application/json",
  "data": {
    "eventName": "ObjectCreated:PutObject",
    "eventSource": "acs.oss",
    "oss": {
      "bucket": { "name": "learning-uploads-example" },
      "object": { "key": "source/photo.jpg", "size": 12345 }
    },
    "region": "ap-southeast-1"
  }
}
~~~

**Key difference:** CloudEvents places **`source`, `type`, `id`, `subject`** on the outer envelope while OSS details sit under **`data`**. A **native trigger** receives `{"events": [...]}`. EventBridge **RawData** differs again. Pick your **Push Format** upfront and test with real sample payloads from your Region.

Never run the exact same parser across trigger types without format detection, or you will hit `KeyError: events` or misparse `data`. **Sample schemas are illustrative, not frozen contracts**—extension fields and nesting can vary by event and version.

### 5.4. Event Payloads Are Not Final State Truth

`ObjectCreated:PutObject` describes an event at `T1`. If another uploader **overwrites the same key** at `T2` before a worker runs at `T3`, `GetObject(bucket, key)` reads the **new bytes**, not the `T1` upload.

To avoid processing the wrong version:

- Prefer **immutable object keys**, e.g., `source/asset-123/upload-uuid/original.jpg`.
- With **versioning**, fetch by exact **version ID** when provided and permitted; otherwise cross-check DB/generation before processing.
- Use `HeadObject` to inspect current existence, size/ETag/version, remembering **ETag never replaces app-verified content checksums**.
- Never rely solely on `eventTime` or message arrival order to determine write ordering.
- Delete/overwrite consumers need **generation**, tombstone, or expected-state models rather than blindly applying stale events.

## 6. Prefix/Suffix Filtering and Preventing Trigger Loops

### 6.1. Prefixes and Suffixes Are Plain String Matches

Sample key convention:

~~~text
source/
  avatars/user-001/a.jpg
  avatars/user-002/b.png
  videos/course-17/intro.mp4
processed/
  avatars/user-001/a-160.webp
  avatars/user-002/b-160.webp
  videos/course-17/intro-thumbnail.jpg
quarantine/
  suspicious-file-id
~~~

Trigger config for avatars:

| Field | Example Value | Meaning |
| --- | --- | --- |
| Bucket | `learning-uploads-example` | Input bucket |
| **Object Prefix** | `source/avatars/` | Keys starting with this string |
| **Object Suffix** | `.jpg` | Keys ending with `.jpg` |
| Event Type | `ObjectCreated:PutObject` (plus `PostObject`/`CompleteMultipartUpload` if used) | Fires when matching uploads finish |
| Output Key | `processed/avatars/.../a-160.webp` | Safely outside filter scope |

Prefixes **never begin with `/`**. `source/avatars/` is the leading substring of the **object key**, not an OS directory. Suffixes are literal strings too: `.jpg` is **not** a regex like `.*\.(jpg|jpeg)$`. Supporting `.jpg`, `.jpeg`, and `.png` requires multiple triggers/rules or EventBridge multi-suffix rules within quota.

**Example:** prefix `ab` matches both `ab/file.jpg` and `abc.jpg`, not `a/b.jpg`. Always include a trailing `/` like `source/avatars/` for clean logical isolation.

### 6.2. Consequences of a Trigger Loop

If a rule listens to `ObjectCreated:*` bucket-wide, a function reading `source/a.jpg` and writing `processed/a.webp` fires another `ObjectCreated:PutObject`—causing it to re-process `processed/a.webp` into `processed/processed/a.webp` endlessly:

- **Recursive explosion** of objects and function invocations.
- Runaway **OSS PUT/GET, storage, and SMQ/EventBridge bills**.
- Massive backlogs exhausting concurrency quotas.
- Painful cleanup because deleting or moving objects can trigger more events.

**Fix:** narrow source prefixes and write outputs to **non-matching prefixes**. For multi-stage pipelines, enforce strict stage isolation:

~~~text
source/      -> validation / thumbnail creation
validated/   -> transcoding (if next stage exists)
processed/   -> final output, NO re-processing triggers
errors/      -> error artifacts / DLQ dumps, no triggers
~~~

If business constraints force writing back into the same prefix, use **metadata/state markers** and early consumer exits—never rely solely on application code to contain trigger-loop billing risk.

### 6.3. Native Trigger Anti-Overlap Rules

For **native OSS triggers**, Alibaba Cloud checks for overlapping **event type + prefix + suffix** scopes. A trigger on `oss:ObjectCreated:*` can conflict with `oss:ObjectCreated:PutObject` on overlapping keys.

When one upload must drive **two independent workflows** (e.g., thumbnailing + audit), avoid colliding native triggers; instead use:

- One orchestrating native trigger dispatching to separate queues; or
- EventBridge OSS triggers/rules supporting fan-out; or
- Distinct **stage prefixes**.

Remember: **native triggers cap at 10/bucket with one prefix/suffix**, whereas EventBridge triggers allow multiple prefixes/suffixes under higher quotas. Never dodge limits by attaching dozens of bucket-wide triggers filtered only inside code.

## 7. Reliable Processing: At-Least-Once, Idempotency, Retries, and DLQ

### 7.1. Why Can the Same Event Run Twice?

Even listening strictly to `CompleteMultipartUpload`, async distributed pipelines experience:

- **Duplicate deliveries** or consumer retries.
- Worker succeeds then **crashes before ACKing** the queue.
- Function timeouts triggering platform async retries.
- Two distinct messages targeting one key due to **overwrites/copies**.
- Stale events arriving **after** newer events under out-of-order delivery.

Design for **at-least-once delivery + idempotent execution**, never expecting end-to-end exactly-once transport.

### 7.2. Job Identifiers Must Go Beyond Object Key

Identify logical work units via:

~~~text
operation = "image-thumbnail-v2"
bucket = "learning-uploads-example"
objectKey = "source/avatars/user-001/upload-uuid-456/a.jpg"
generation = "upload-uuid-456"  # backend-generated, immutable
processingKey = operation + ":" + bucket + ":" + objectKey + ":" + generation
~~~

Keying strictly by **`bucket + key`** causes overwrites to look like duplicates and skip valid work. Keying solely by `requestId` breaks across retries or duplicate deliveries. Anchor idempotency keys on **operation + object identity/generation**.

### 7.3. Object Pipeline State Machine

~~~mermaid
stateDiagram-v2
  [*] --> Pending: Backend issues upload token/key
  Pending --> Uploaded: Upload finishes / event arrives
  Uploaded --> Validating: Worker claims processing lease
  Validating --> Rejected: Invalid format / scan fail
  Validating --> Processing: Valid file
  Processing --> Ready: Artifact + metadata committed
  Processing --> Retryable: Transient error / timeout
  Retryable --> Processing: Bounded retry + lease
  Retryable --> Failed: Retry budget exhausted
  Rejected --> [*]
  Failed --> DLQ: Route to manual inspection
  Ready --> [*]
~~~

Sample metadata record:

| Field | Example | Meaning |
| --- | --- | --- |
| `assetId` | `asset-123` | App file identifier |
| `bucket` | `learning-uploads-example` | Real bucket |
| `objectKey` | `source/avatars/.../a.jpg` | Immutable source key |
| `sourceGeneration` | `upload-uuid-456` | Distinguishes uploads/overwrites |
| `state` | `PROCESSING` | Current state |
| `attempt` | `3` | Retry counter |
| `workerLeaseUntil` | Timestamp | Expires if worker crashes |
| `outputKey` | `processed/avatars/.../a-160.webp` | Processed artifact |
| `lastError` | `OSS_THROTTLED` | Latest failure reason (no secrets) |

### 7.4. Commit and ACK Ordering

For SMQ queues or custom workers:

1. Receive message and validate schema/source/bucket/key.
2. Fetch job record and confirm event matches expected upload/generation.
3. **Claim a lease** via conditional update to prevent concurrent processing of the same asset.
4. Scan/transform into **versioned output keys** (or per-job/attempt keys); never publish unverified files.
5. Upload output, confirm with OSS, and atomically commit metadata, checksum, and `READY` via transaction / idempotent CAS.
6. **DeleteMessage/ACK** the queue **only after durable commit**.
7. On transient mid-flight errors, **do not ACK**; let visibility timeout redeliver or safely requeue.
8. On permanent errors or exhausted retries, mark `FAILED/REJECTED`, send to DLQ/manual triage, and ACK per policy to stop infinite poison-pill loops.

**Race condition:** worker finishes and commits DB `READY`, then dies before ACK. The queue redelivers; the next consumer sees `processingKey` is already `READY` and **ACKs immediately without regenerating output**.

### 7.5. Retryable vs. Non-Retryable Errors

| Error Class | Examples | Expected Behavior |
| --- | --- | --- |
| Transient | OSS 5xx, network timeout, throttling, transient FC errors | Retry with **exponential backoff + jitter**, bounded max attempts |
| Contention | DB locks, lease timeouts, rate limits | Coordinated retry with metrics; prevent retry storms |
| Missing permissions | OSS `403 AccessDenied` from bad policy | Alert config error, fix RAM; blind retries won't help |
| Missing object | `NoSuchKey` after delete/overwrite | Reconcile generation and live state before retrying |
| Invalid payload | Bad MIME/magic bytes, oversized file, zip bomb | Mark `REJECTED`; stop retrying |
| Code/contract bug | Unsupported event schema, deterministic crash | Send to DLQ/alert, patch handler, replay |
| Output exists | Idempotency key already `READY` | Skip work, ACK cleanly |

**Never treat a DLQ as a permanent backup.** DLQs retain failed event messages only within TTL. Durable inputs/outputs live in OSS and metadata DBs. Build **controlled replay tooling** from DLQs or by scanning/reconciling objects post-fix.

## 8. Ordering and Reconciliation

### 8.1. Late or Out-of-Order Events

Suppose writes hit the same key `source/report.pdf`:

~~~text
T1: PutObject version/generation A
T2: PutObject version/generation B
T3: Consumer receives event B first
T4: Consumer finally receives event A
~~~

If the consumer handles event A at T4 via unversioned `GetObject`, it fetches **B**—potentially overwriting `READY(B)` metadata with `READY(A)`.

Recommendations:

- Use **immutable object keys** per upload instead of overwriting keys.
- If overwrites occur, enable **bucket versioning** and track reliable `versionId`/generation.
- Enforce DB **optimistic concurrency** or generation-based compare-and-set so stale events never overwrite newer states.
- At processing time, check **`HeadObject`** against app metadata; if current object mismatches, mark event **stale** and skip/reconcile.
- Never rely solely on `eventTime` to order writes across clocks, retries, and async queues.

### 8.2. Event Notifications Are Not a Backfill Mechanism

Creating a notification rule does **not** retroactively emit events for pre-existing objects. To process historical files:

1. Scan prefixes via paginated **`ListObjectsV2`** or **OSS Inventory**.
2. Diff DB state against live bucket/keys/versions and enqueue bounded backfill jobs.
3. Never assume an object missing from a listing was deleted outright without checking versioning, delete markers, and permissions.
4. During concurrent backfill and live events, share the **same idempotency keys** to avoid double work.
5. Track watermarks, scanned counts, errors, and retries rather than trusting notification totals alone.

### 8.3. Catching Dropped Events via Periodic Reconciliation

OSS → SMQ/EventBridge/Function should never be the sole source of business truth. Run periodic reconciliation (e.g., hourly or aligned with SLOs):

~~~text
for asset in database where state in (PENDING, UPLOADED, PROCESSING):
    head = OSS.HeadObject(asset.bucket, asset.objectKey)
    if head exists and durable processing record missing:
        enqueue_job_if_absent(asset.id, asset.generation)
    elif upload expired and object missing:
        mark_failed_or_expired(asset.id)
~~~

This is **pseudocode**, not runnable API calls. At large scale, pair with OSS Inventory to save `LIST` costs. If an event ever drops, reconciliation still finds and processes the stranded object.

## 9. Lab A: Native OSS Trigger Invoking Function Compute

Goal: upload images to a **private** bucket, notify Function Compute, and write thumbnails to a separate prefix **without causing a trigger loop**.

### 9.1. Environment and Permissions

| Component | Sample Value |
| --- | --- |
| Region | `ap-southeast-1` (if supported on account) |
| Bucket | `learning-event-lab-2026-a7f3` (must be globally unique) |
| ACL | Private; Block Public Access enabled |
| Input key | `source/avatars/lab-user-001/a.jpg` |
| Output key | `processed/avatars/lab-user-001/a-160.webp` |
| Function | `oss-thumbnail-event-lab` |
| Native trigger | Events `PutObject, PostObject, CompleteMultipartUpload`; prefix `source/avatars/`; suffix `.jpg` |
| Service role | `AliyunOSSEventNotificationRole` |
| Execution role | Authorized OSS `GetObject` on source, `PutObject` on target, and logging |

**Native triggers require bucket and function in the same Region.** Never use real personal photos, grant full OSS admin, or switch the bucket to `public-read` just so function code can download objects.

### 9.2. Step 1 — Prepare Bucket and Source

1. In OSS Console, create a lab bucket in the right Region; verify **Private**.
2. Adopt **`source/avatars/`** for inputs and **`processed/avatars/`** for outputs (key prefixes only; no Linux folders needed).
3. Prepare a valid, non-sensitive test JPG.
4. Optionally issue signed upload URLs/STS from backend with server-created keys for direct client testing.

### 9.3. Step 2 — Create the Function Compute Function

In **Function Compute Console → Functions**, create a Python 3/Node.js function. Start with a minimal handler that **parses and logs event counts** before adding image logic. Then add:

1. Read source object via **execution role**.
2. Validate magic-byte signature/true MIME, byte/pixel bounds, and metadata.
3. Build a 160 × 160 WebP thumbnail via image library or OSS Image Processing.
4. Write output to `processed/avatars/...` and commit `READY` idempotently.
5. Emit duration and error metrics; never log PII, AccessKeys, or presigned URLs.

The **trigger service role** `AliyunOSSEventNotificationRole` is distinct from the function's **execution role** reading/writing objects. Scope each by least privilege.

### 9.4. Step 3 — Create the Native OSS Trigger

1. Inside the function, open **Trigger → Create Trigger → OSS**.
2. Select the matching same-Region bucket.
3. Set **Object Prefix = `source/avatars/`** (no leading `/`) and **Suffix = `.jpg`**.
4. Select `oss:ObjectCreated:PutObject`, `oss:ObjectCreated:PostObject`, and `oss:ObjectCreated:CompleteMultipartUpload` matching real uploads.
5. Authorize `AliyunOSSEventNotificationRole` when prompted.
6. Save rule and inspect trigger status and invocation logs.

If an existing native trigger overlaps the same event scope, Console rejects it for semantic uniqueness. For dual workflows on one event, use EventBridge fan-out or have one function fan out into queues.

### 9.5. Step 4 — Upload and Test

~~~text
1. Upload source/avatars/lab-user-001/a.jpg via PutObject.
2. Confirm OSS returns upload success.
3. Open Function Compute invocation logs.
4. Verify eventName, oss.bucket.name, and oss.object.key match.
5. Write thumbnail to processed/avatars/... and verify no re-trigger occurs.
6. Test multipart upload and confirm only CompleteMultipartUpload triggers processing,
   ignoring InitiateMultipartUpload and UploadPart.
7. Replay a duplicate sample event in Function Test; verify no duplicate outputs/DB rows.
~~~

| Case | Input | Expected |
| --- | --- | --- |
| Valid JPG | `source/avatars/a.jpg` | Function receives valid event |
| Wrong prefix | `processed/avatars/a.jpg` | Source rule does not fire |
| Wrong suffix | `source/avatars/a.png` | Does not match `.jpg` |
| Multipart | `source/avatars/b.jpg` | Processed only after `CompleteMultipartUpload` |
| Duplicate event | Same payload sent twice | Zero duplicate commits/outputs |
| Fake `.jpg` | Non-JPEG bytes | `REJECTED`, never published |
| Transient OSS error | `GetObject` 5xx | Bounded retry/alert |
| Stale event | Newer object generation exists | Never overwrites newer generation data |

Wrap up the lab by deleting your lab trigger, confirming invocations cease, and cleaning up test functions, objects/buckets, and logs per permissions—never deleting shared resources.

## 10. Lab B: OSS Event Notification → SMQ Queue → Worker

For multi-GB videos, CPU-heavy work, or strict retry control, an **SMQ queue** decouples upload spikes from worker capacity.

~~~mermaid
sequenceDiagram
  participant OSS as OSS Bucket
  participant EN as OSS Event Notification
  participant Q as SMQ Queue
  participant W as ECS/ACK Worker
  participant DB as RDS
  participant OUT as OSS Output
  OSS->>EN: CompleteMultipartUpload
  EN->>Q: Event via topic/subscription
  W->>Q: ReceiveMessage
  Q-->>W: Notification body
  W->>DB: Claim processingKey
  W->>OSS: Get source object
  W->>OUT: Put transformed object
  W->>DB: Idempotent commit READY
  W->>Q: DeleteMessage after commit
  Note over Q,W: If worker crashes before ACK, message redelivers
~~~

### 10.1. Create the Queue

In **SMQ Console → Queue Model → Queues → Create Queue**:

- Pick a supported Region and create `asset-video-queue-lab`.
- Configure **visibility timeout**, retention, and retry/DLQ policy matching job runtime.
- For long jobs, renew leases or shard into segment jobs to avoid losing ownership.
- Scope worker RAM rights strictly to receiving/deleting on this queue; keep queue/topic provisioning in a separate admin role.
- Monitor **backlog count**, **oldest message age**, retries, and DLQ depth.

### 10.2. Create the OSS Notification Rule

In **OSS Console → Buckets → [bucket] → Data Processing → Event Notification**:

1. **Create Rule**, named `notify-video-upload`.
2. Select `CompleteMultipartUpload` (plus `PutObject`/`PostObject` only if actually used).
3. Set prefix **`source/videos/`** and suffix **`.mp4`**.
4. Select **Endpoint = Queue** and enter your queue name.
5. Grant permissions and verify the SMQ **topic/subscription** routes to the queue.
6. Upload a fresh test object once active.

OSS docs updated **May 7, 2026** note rules can take **roughly 10 minutes** to activate. Do not declare the setup broken seconds after saving. Some flows auto-create a topic that **still needs a queue subscription**—verify both in the SMQ Console.

### 10.3. Receive, Process, and ACK

~~~text
ReceiveMessage
 -> Extract SMQ envelope/body
 -> Base64-decode if required by format
 -> Parse JSON events[]
 -> Validate bucket/key/eventName/generation
 -> Claim processing lease (CAS)
 -> HeadObject/GetObject + validation/transform
 -> PutObject processed result + verify
 -> Commit READY/FAILED in database
 -> DeleteMessage/ACK ONLY AFTER durable commit
~~~

On transient failures, skip ACK so **exponential backoff + jitter** retries. On bad formats, malware, or permanent failures, record `REJECTED` or route to DLQ per policy—never spin infinitely on poison messages.

### 10.4. Testing Redelivery

1. Upload `source/videos/lesson-01.mp4` via multipart.
2. Receive message and check bucket/key/event type.
3. Let worker process and commit output.
4. **Intentionally skip ACK in lab**, wait out visibility timeout, and watch the message redeliver.
5. Next worker sees `processingKey` already `READY` and ACKs **without re-processing**.
6. Simulate a crash between output `PutObject` and DB commit: next worker reconciles existing output and completes cleanly.
7. Log retry counts, duplicate rate, backlog age, and recovery time.

Post-lab, delete the OSS notification rule and **check for leftover topics/subscriptions**. Per Alibaba Cloud docs, deleting a rule **does not auto-delete the created topic**. Clean up queues, functions, and logs per permissions and check billing.

## 11. Python Code: Safely Parsing Native OSS Events

This **Python standard-library** snippet parses **native OSS trigger JSON**. It **only filters and summarizes events** without calling OSS SDKs or databases—useful as a Function Compute unit-test base.

~~~python
import json
from typing import Any, Union

ALLOWED_EVENTS = {
    "ObjectCreated:PutObject",
    "ObjectCreated:PostObject",
    "ObjectCreated:CompleteMultipartUpload",
}
ALLOWED_BUCKET = "learning-uploads-example"
ALLOWED_PREFIX = "source/avatars/"
ALLOWED_SUFFIX = ".jpg"


def parse_native_event(raw: Union[bytes, str]) -> list[dict[str, Any]]:
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    message = json.loads(raw)
    records = message.get("events")
    if not isinstance(records, list):
        raise ValueError("Expected native OSS events[]")

    selected = []
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Invalid event item")
        oss = item.get("oss") or {}
        bucket = (oss.get("bucket") or {}).get("name")
        object_key = (oss.get("object") or {}).get("key")
        name = item.get("eventName")
        if not isinstance(bucket, str) or not isinstance(object_key, str):
            raise ValueError("Missing bucket/key")
        if bucket != ALLOWED_BUCKET or name not in ALLOWED_EVENTS:
            continue
        if not (object_key.startswith(ALLOWED_PREFIX)
                and object_key.endswith(ALLOWED_SUFFIX)):
            continue
        selected.append({
            "bucket": bucket,
            "key": object_key,
            "event": name,
            "request_id": (item.get("responseElements") or {}).get("requestId"),
        })
    return selected


def handler(event, context):
    """Function Compute native trigger; returns filtered metadata only."""
    raw = event.decode("utf-8") if isinstance(event, bytes) else event
    records = json.loads(raw)["events"]
    selected = parse_native_event(raw)
    # Production: verify generation, claim lease, call OSS SDK, CAS commit.
    return json.dumps({
        "accepted_count": len(selected),
        "ignored_count": len(records) - len(selected),
    })
~~~

Given a sample event holding one `ObjectCreated:PutObject` for bucket `learning-uploads-example` and key `source/avatars/a.jpg`, output is:

~~~json
{
  "accepted_count": 1,
  "ignored_count": 0
}
~~~

**Do not** feed SMQ Base64 or EventBridge CloudEvents directly into this parser; unwrap the envelope first:

~~~text
OSS native FC      -> parseJson(event).events
OSS via SMQ         -> parseEnvelope(message), decode payload if needed, events[]
EventBridge         -> parseCloudEvent(message), process data/type/source
~~~

During integration, test against **actual payloads captured in your lab**. Never accept unauthenticated HTTP POSTs claiming `eventSource=acs:oss` and process them with server OSS rights, as attackers can **forge JSON payloads**.

## 12. Security, Limits, and Operational Costs

### 12.1. Least Privilege per Stage

| Component | Required Permissions | What to Avoid |
| --- | --- | --- |
| Browser upload | Short-lived signed PUT/POST or scoped STS | Long-lived AccessKeys or `public-read-write` |
| OSS notification service | Service role pushing to permitted target | Account-wide admin rights |
| Function **execution role** | `GetObject` on `source/`, `PutObject` on `processed/`, logging | `oss:*` across entire bucket |
| SMQ consumer | Receive/Delete on target queue | Modifying/deleting arbitrary queues/topics |
| Job state writer | Conditional CAS updates on valid assets/jobs | Updating `READY` on arbitrary tenants/jobs |
| Operator | Read metrics/logs; approved trigger edits | Root keys or logging presigned URLs |

**Private buckets still work seamlessly:** workers and Function Compute authenticate via **RAM roles / STS**, never needing public buckets. When pushing notifications to an **HTTP endpoint**, verify **origin auth, SMQ signatures, TLS, and replay protection**—never trust a bare `eventSource=acs:oss` string any HTTP client could spoof.

### 12.2. Handling Untrusted Objects

An event announcing a new file **does not prove safety**. Before creating public artifacts:

1. Use `HeadObject`/`GetObject` to verify byte size and generation.
2. Validate **magic bytes** and real codecs—not just `.jpg`/`.pdf` suffixes or client-sent MIME types.
3. Enforce limits on bytes, pixel dimensions, frame counts, decode time, and archive nesting to prevent memory/CPU DoS.
4. Run malware/moderation scans per policy, using a **`quarantine`** prefix/bucket for suspect files.
5. Strip sensitive metadata (such as GPS EXIF tags) before publishing thumbnails.
6. Verify database owner/tenant; client-influenced keys are untrusted.
7. Publish URLs only after committing `READY`. Never expose unscanned uploads.

### 12.3. Cost Components

\[
C_{\text{pipeline}} \approx
C_{\text{OSS storage}}
+ C_{\text{OSS requests/egress}}
+ C_{\text{SMQ/EventBridge}}
+ C_{\text{Function Compute/ECS/ACK}}
+ C_{\text{logs}}
+ C_{\text{retries}}.
\]

**Hypothetical example:** 10,000 multipart files/day, each emitting one completion event and four intermediate events. Listening to `ObjectCreated:*` invokes the function **50,000 times/day** instead of ~10,000 (before retries), inflating bills and risking reads of incomplete objects. This is an **illustrative model**, not an Alibaba Cloud price sheet.

Control spend by choosing completion events, filtering prefixes/suffixes, capping concurrency and retries, buffering bursts with queues, setting temp lifecycles, capping SLS log retention, and setting budget alerts. Clean up **leftover topics/subscriptions after deleting notification rules**.

### 12.4. Backpressure and Scaling

When thousands of objects arrive per minute, invoking one function per event can hit Function Compute quotas, OSS QPS caps, or DB connection limits. Handle bursts by:

- Letting SMQ hold backlogs while monitoring **oldest message age** and queue depth.
- Scaling workers to sustainable throughput with **max concurrency/capacity caps** protecting OSS and DBs.
- Splitting long video/heavy jobs into **segment jobs** checkpointed to durable storage.
- Using exponential backoff + jitter to avoid synchronized retry storms.
- Separating **scan → transform → publish** stages with independent states and policies.
- Measuring **p95/p99 time-to-READY**, not just invocation counts.
- For cross-Region routing, checking Region support, permissions, transfer charges, and data residency.

## 13. Monitoring, Error Handling, and Runbooks

### 13.1. Operational Dashboard

| Layer | Observed Signals | What It Catches |
| --- | --- | --- |
| OSS | `PutObject`/`CompleteMultipartUpload`, API errors, `x-oss-event-status` if returned | Upload succeeded yet event emission failed |
| Notification rules | Rule enabled, match counts, last matched event | Wrong event/prefix/suffix or unactivated rule |
| SMQ | Queue depth, oldest age, receive/retry counts, DLQ | Backlogs or failing consumers |
| Function Compute | Invocations, errors, duration, throttles, concurrency | Trigger loops, timeouts, code crashes |
| Pipeline | `PENDING/PROCESSING/READY/REJECTED/FAILED`, p95 time-to-READY | Stuck jobs or delayed asset readiness |
| Output OSS | Output counts, sizes/checksums, 403/5xx, retention | Corrupt outputs, wrong permissions, missing artifacts |
| Security | RAM role edits, bucket ACL/policy changes, malware hits | Exposure or privilege abuse |
| Cost | OSS GET/PUT, FC duration, SMQ/EventBridge messages, SLS bytes | Runaway spending |
| Reconciliation | Missing jobs, stale events, replay success | Dropped events or out-of-order arrivals |

**Event delivered ≠ job completed.** Event counts measure infrastructure; `READY` status and output verification measure business health. Correlate both on dashboards by asset ID / correlation ID.

### 13.2. Symptom-Based Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Upload succeeds yet native FC never runs | Cross-Region bucket/function, trigger disabled, missing role | Check Region, role, and trigger state |
| Multipart never triggers | Selected `PutObject` only | Add `CompleteMultipartUpload` |
| One upload runs function repeatedly | Used `ObjectCreated:*` catching Initiate/UploadPart/Complete | Filter to completion events + add idempotency |
| Outputs cause endless invocations | Output lands inside source prefix | Write to `processed/` or separate bucket |
| Native trigger creation conflicts | Overlaps existing event/prefix/suffix rule | Use EventBridge fan-out or adjust design |
| New EventBridge trigger idle | Activating (~30 sec delay) | Wait briefly; verify rule/target |
| SMQ queue stays empty initially | Rule takes ~10 min to activate; missing topic/subscription | Check activation and queue/topic/subscription |
| Parser throws `KeyError: events` | Payload is CloudEvents `data` or SMQ Base64 | Match adapter to Push Format |
| Worker hits `NoSuchKey` | Object deleted/overwritten, stale event, or wrong key | `HeadObject`, generation check, reconcile |
| FC `GetObject` gets 403 | Execution role/bucket/KMS denies read | Fix permissions; never open public |
| FC output `PutObject` gets 403 | Missing write rights on `processed/` | Fix least-privilege policy |
| Delete event missing as expected | Versioning delete marker or wrong event type | Check version IDs and supported delete events |
| `READY` job re-runs | Late ACK, duplicate event, missing `processingKey` | Conditional commit / `READY` guard |
| OSS output exists while DB stays `PENDING` | Worker crashed between `PutObject` and DB commit | Reconcile artifact and commit idempotently |
| Queue backlog grows | Too few workers, throttling, DB pool bottleneck | Watch oldest age; scale within safe caps |
| Sudden cost spike | Trigger loop, multipart wildcard, retry storm | Disable/isolate bad rule and fix filters |
| Key decoded incorrectly | URL encoding / SDK mismatch | Compare exact object key; avoid double-decoding |
| Object exists with no job | Dropped notification or bad rule | Reconcile DB + OSS Inventory |
| Cross-Region pipeline fails | Native OSS FC requires same Region | Keep same Region or use supported EventBridge |

### 13.3. Runbook When the Pipeline Stalls

1. Capture **bucket, key, actual operation, Region**, and upload timestamp.
2. Verify **rule/trigger** is active with exact events and prefix/suffix.
3. Trace **delivery chain**: SMQ topic/subscription/queue or EventBridge/FC target.
4. Inspect sample payloads using privacy-safe logging (Base64 vs. CloudEvents vs. native).
5. Check RAM, KMS, bucket ACL/policy, and live object/version state.
6. Inspect worker logs, Function Compute errors, retries, DLQs, and DB job states.
7. When replaying, preserve the **same idempotency key** and target only exact valid objects/generations.
8. Verify `READY` counts, backlog drain, cost, and zero duplicate outputs.
9. Document root cause, detection, impact, prevention, and alert improvements in a postmortem.

Never fix permission errors by setting a bucket to `public-read-write`. Never retry malicious files or broken schemas endlessly.

## 14. Case Study: Avatars, Videos, and Submissions

### Scenario

An education platform receives 30,000 avatars/day, 2,000 lecture videos/day, and private PDF submissions. Avatars arrive via `PutObject`/`PostObject`; videos via multipart. Post-upload, the system scans files, generates thumbnails/posters/transcodes, and updates RDS. Ops mandates **zero unscanned files exposed publicly, zero duplicate completion webhooks, and automatic recovery if an event drops**.

### 14.1. Tasks

1. Propose prefixes including `source/avatars/`, `source/videos/`, `source/submissions/`, `processed/`, and `quarantine/`, specifying which hold triggers.
2. Select `PutObject`/`PostObject` for avatars and `CompleteMultipartUpload` for videos; explain why `ObjectCreated:*` is wrong overall.
3. Native triggers support one suffix: handle both JPG and PNG via appropriate triggers or EventBridge multi-suffix rules.
4. Assign Function Compute directly for lightweight jobs and SMQ + workers for long videos, contrasting timeout, concurrency, retry, and cost trade-offs.
5. Diagram **upload → event → validation → transform → OSS output → DB READY → ACK**.
6. Design a `processingKey` carrying **generation/version**, not just bucket + key.
7. Trace a duplicate event, a crash after upload before ACK, and generation A arriving after B, stating expected DB/output states.
8. Draft least-privilege RAM policies scoped by prefix and function.
9. Explain distinct handling for malware, spoofed extensions, and OSS 5xx errors.
10. Design reconciliation for stuck `PENDING/PROCESSING` files and historical backfills via Inventory/`ListObjects`.
11. Design a dashboard tracking p95 time-to-READY, oldest message age, error rates, retries, DLQs, and cost per processed object.
12. Document safe teardown for notification rules, topics/subscriptions, queues, Function Compute, OSS, and SLS.

### 14.2. Test Matrix

| Test | Input | Expected Result |
| --- | --- | --- |
| Valid JPG | `source/avatars/a.jpg` | Thumbnail `READY` once logically |
| PNG | `source/avatars/b.png` | Handled by matching suffix trigger |
| Multipart | `source/videos/v.mp4` | Processed only after `CompleteMultipartUpload` |
| Spoofed file | `.jpg` holding invalid bytes | `REJECTED`, never published |
| Output written | `processed/avatars/a.webp` | Zero trigger loops |
| Duplicate event delivery | Same asset/generation | Zero duplicate outputs/webhooks |
| Out-of-order events | A arrives after B | Never overwrites generation B with A |
| Crash before ACK | Output written or DB uncommitted | Retried and reconciled cleanly |
| Temporary queue failure | Uploaded yet unconsumed | Caught via alert, backlog check, or backfill |
| Pre-existing object | Uploaded before rule existed | Handled via backfill rather than waiting for live events |
| Missing permissions | Execution role lacks `PutObject` | Controlled error, fixed in RAM without opening public |
| Lab teardown | Delete rule | Orphan topics/subscriptions cleaned per permissions |

### 14.3. Self-Check Questions

1. Do event notifications carry full object bytes or metadata?
2. Why can wildcard `ObjectCreated:*` fire multiple times on multipart uploads?
3. What are the three common completion events for PutObject, form POST, and multipart?
4. Do native OSS triggers support buckets and functions in different Regions?
5. What risk do distinct source and output prefixes prevent?
6. Can you drop idempotency if you listen solely to `CompleteMultipartUpload`?
7. How does native JSON `events[]` differ from EventBridge CloudEvents?
8. Why is `bucket + key` alone unsafe when overwrites occur?
9. What happens if a worker crashes after committing DB `READY` but before ACKing?
10. Do objects existing before rule creation automatically emit events?
11. In a versioning-enabled bucket, does deleting a key erase object bytes right away?
12. Can you blindly trust the uploader's `Content-Type`?
13. Do the OSS trigger service role and the function execution role perform the same job?
14. Does raising function concurrency indefinitely always clear backlogs?
15. Does deleting an OSS notification rule delete the SMQ topic automatically?

**Answer guide:** (1) metadata, not file bytes; (2) matches Initiate/UploadPart/Complete; (3) `PutObject`/`PostObject`/`CompleteMultipartUpload`; (4) no; (5) trigger loops; (6) no, duplicates/retries still occur; (7) native wraps `events[]`, CloudEvents wraps `source`/`type`/`data`; (8) one key spans multiple generations; (9) message redelivers and must be skipped cleanly; (10) no, backfill needed; (11) typically inserts a delete marker; (12) no, validate magic bytes; (13) no; (14) no, OSS/DB/queues can bottleneck; (15) no, check leftover topics/subscriptions.

## 15. Summary and Official Documentation

**OSS event notifications** turn object operations into signals driving asynchronous pipelines. Native OSS triggers suit simple Function Compute tasks; **SMQ queues** handle long jobs, retries, and burst buffering; **EventBridge** brings multi-consumer routing and CloudEvents. Real-world reliability hinges on **picking completion events, prefix/suffix filtering, isolating source/processed keys, idempotency, retries/DLQs, and periodic reconciliation**—not merely toggling on a trigger.

### Official Alibaba Cloud Documentation

- [OSS — Event notifications for real-time object changes](https://www.alibabacloud.com/help/en/oss/user-guide/real-time-processing-file-changes-oss-event-notifications)
- [OSS — Configure OSS event notifications with SMQ](https://www.alibabacloud.com/help/en/oss/user-guide/tutorial-use-mns-to-send-notifications-for-oss-events)
- [SMQ — Create OSS event notification rules](https://www.alibabacloud.com/help/en/mns/user-guide/create-a-rule-to-generate-oss-event-notifications)
- [Function Compute — OSS triggers: events, limits and matching](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger)
- [Function Compute — Configure a native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1)
- [Function Compute — Configure an EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger)
- [Function Compute — Repeated invocation with multipart uploads](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-function-is-triggered-multiple-times-upon-object-uploads)
- [Function Compute — Troubleshoot trigger failures](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-trigger-cannot-trigger-function-execution)
- [Function Compute — Grant event source trigger permissions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1)
- [EventBridge — OSS events and schema](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events)
