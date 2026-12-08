# Building a File Processing Pipeline with OSS, EventBridge, and Function Compute

> **Chapter:** Capstone Projects  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Objective:** Build an event-driven pipeline on Alibaba Cloud: when a CSV file is uploaded to Object Storage Service (OSS), EventBridge filters and routes the event to Function Compute (FC); the function validates, processes, and writes results back to OSS. The project integrates RAM permissions, consistency, retries/DLQ, monitoring, security, CI/CD, and cost control.
>
> **Lab scope:** Use only authorized **lab** buckets, accounts, and data. Domains, ARNs, buckets, functions, accounts, and regions in this document are examples; replace them with real console values when deploying. Never upload real customer data, passwords, or malicious files for testing.

## 1. Real-World Problem Statement and Expected Outputs

A retail system has a Java/Spring Boot application receiving hundreds of CSV files daily: store order reports, revenue summaries, or product classification tables. If the API waited to validate and aggregate the entire file synchronously inside the upload request, response latency would spike and concurrent uploads could overload the server.

Instead of having the Java application poll the bucket continuously, we want:

1. Authorized users upload files to the **`incoming/`** prefix in OSS.
2. OSS emits an event once the object has been created.
3. **EventBridge** ingests and filters CSV upload events matching the target bucket and prefix.
4. **Function Compute** is triggered by the event, eliminating the need to keep an ECS instance running 24/7.
5. The function validates the data and aggregates record counts and amounts by category.
6. Results are written as JSON under **`processed/`**.
7. If processing fails, logs/metrics and retry/DLQ mechanisms provide a path for investigation and recovery.
8. Operators can inspect results, processing latency, errors, costs, and lab status.

Because this is a **capstone**, requirements do not stop at "uploading triggers the function." Learners must prove the pipeline computes accurately, tolerates redelivered events, avoids self-triggering infinite loops, and includes structured error handling.

### 1.1. Success Criteria

| Outcome | Verification Method |
| --- | --- |
| Valid CSV uploaded to `incoming/` | A CloudEvent is recorded by EventBridge/FC |
| Accurate filtering | Files outside the prefix or other event types produce no output |
| Accurate function processing | Summary JSON reports exact row counts and totals |
| No infinite loops | Objects written to `processed/` do not re-trigger the same rule |
| Duplicate event handling | Final state stays identical with no doubled business effects |
| Controlled handling of bad files | Logged errors, failure status, and replay/DLQ path |
| Least privilege | FC only holds read permission for input and write permission for required output |
| Observable incidents | Request ID, event ID, source key, latency, and errors captured |
| Explainable costs | Tracked across OSS requests/storage, EventBridge, FC, and logs |
| Safe lab cleanup plan | Rules/triggers disabled and lab data deleted cleanly |

## 2. Reference Architecture

~~~mermaid
flowchart LR
    USER["Uploader / Spring Boot API"] -->|"PUT via SDK or signed URL"| IN[("OSS bucket: incoming/")]
    IN -->|"ObjectCreated event"| EB["EventBridge default event bus"]
    EB -->|"Rule: bucket + incoming/ + .csv"| FC["Function Compute event function"]
    FC -->|"GetObject"| IN
    FC -->|"PutObject JSON"| OUT[("OSS bucket: processed/")]
    FC -->|"Execution logs"| SLS["Simple Log Service"]
    EB -. "Delivery failure" .-> DLQ["DLQ / retry path"]
    FC -. "Invocation / execution errors" .-> ALERT["Monitoring + alert"]
    OUT --> READ["Spring Boot / dashboard reads results"]
~~~

**The data path** and **the event path** are separate:

- OSS holds the **file contents**. EventBridge does not forward all CSV bytes to the function.
- EventBridge delivers **event metadata** such as bucket, object key, event type, timestamp, and event ID.
- The function uses the **OSS SDK** to read file bytes during processing and save the output artifact.

Never stuff entire file contents into an event just to save a `GetObject` call: event buses are not designed as file stores, enforce payload size limits, and follow different semantics from object storage.

### 2.1. Resource Names in Examples

| Component | Illustrative Name | Role |
| --- | --- | --- |
| Alibaba Cloud region | Singapore, if required features are supported | Co-locates lab resources |
| OSS bucket | `capstone-file-lab-unique` | Stores input and output |
| Input prefix | `incoming/` | Only CSV objects here trigger the pipeline |
| Output prefix | `processed/v1/` | JSON summaries versioned by pipeline |
| Function | `csv-summary-handler` | Processes one or more CloudEvents |
| EventBridge rule/trigger | `oss-csv-upload-event` | Matches only `.csv` uploads to input |
| FC execution role | `role-fc-oss-csv-lab` | Scoped OSS read/write permissions |
| SLS log project | `capstone-file-logs` | Logs, investigation, and metrics |
| DLQ | Queue for failed events | Investigation and controlled replay |

Bucket names must be **globally unique** per OSS rules; do not reuse sample names that already exist. Feature availability varies by region and edition—verify in the console before provisioning.

### 2.2. Single Bucket or Two Separate Buckets?

**Simple lab:** one bucket separating `incoming/` and `processed/` prefixes.

**Production consideration:** two separate buckets to isolate permissions, lifecycles, and blast radius. When sharing one bucket, filtering the input prefix is mandatory; if a rule listens to all `ObjectCreated` events, every `PutObject` into `processed/` re-triggers the function, risking an **infinite event loop** and runaway bills.

## 3. Background Concepts: OSS, EventBridge, and Function Compute

### 3.1. Object Storage Service (OSS)

OSS is an object storage service. An object has:

- Bucket, object key, size, and metadata.
- ETag (not guaranteed to equal the full-file MD5, especially for multipart or encrypted uploads).
- Optional version ID when versioning is enabled.
- Access policy, encryption, and storage class.

Examples:

~~~text
oss://capstone-file-lab-unique/incoming/batch-2026-11-29.csv
oss://capstone-file-lab-unique/processed/v1/ab12.../cd34....json
~~~

Distinguish an **object key** from a filesystem path. OSS is a flat key namespace using slashes by convention as prefixes; prefixes are not necessarily real directories.

### 3.2. EventBridge

EventBridge acts as an event hub: receiving events from **Alibaba Cloud service event sources** and using **event rules** to route them to one or more targets. OSS emits events for object creation, deletion, copying, and more; select the exact event types and filters needed.

Do not assume every region delivers OSS events to EventBridge identically. EventBridge's OSS events documentation lists supported regions; verify at deployment time.

Reference: [OSS events on EventBridge](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events).

### 3.3. Function Compute

Function Compute runs event handlers, managing runtime provisioning, scaling, and billing by resource consumption and duration. Event functions differ from HTTP functions: the input is an **event payload**, not the uploader's HTTP request.

The FC execution role obtains temporary credentials to call OSS/cloud services. **Never embed account AccessKeys into source code or Docker images.**

References: [Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function), [Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1).

## 4. Native OSS Trigger vs. EventBridge-Based OSS Trigger?

Function Compute offers two common ways to react to OSS events.

| Option | Behavior | When to Use |
| --- | --- | --- |
| Native OSS trigger | Direct integration using OSS-specific event format | Simple use cases with minimal filtering |
| **EventBridge-based OSS trigger** | OSS → EventBridge → FC using CloudEvents, flexible prefix/suffix filtering | This capstone and architectures needing event governance |
| Rule created directly in EventBridge | Pick service event source, pattern, and FC target | Centralized routing management in EventBridge |

**This lesson chooses the EventBridge-based OSS trigger**, not the native trigger. This distinction matters because **event payloads differ**: EventBridge delivers a CloudEvents envelope with **`source`**, **`type`**, **`id`**, **`time`**, and **`data`**; native OSS triggers use a different `OSSEvents` structure.

Per 2026 FC documentation, EventBridge-based OSS triggers support multiple prefixes/suffixes with different limits from native triggers, and take roughly 30 seconds after creation to become active. No custom bucket polling is needed. [Configure EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger).

### 4.1. Avoiding Duplicate Trigger Paths

If you configure an EventBridge OSS trigger in the FC Console and also manually add an equivalent rule in the EventBridge Console, **a single upload can fire two independent invocations**. Choose one primary management path and inspect existing rules/targets before testing.

## 5. Input and Output Contract Design

### 5.1. CSV Contract

A valid input file:

~~~csv
record_id,category,amount
r001,books,10.50
r002,books,2.25
r003,stationery,3.00
~~~

Lab rules:

- UTF-8 encoding, optionally with UTF-8 BOM.
- Required headers: **`record_id`**, **`category`**, **`amount`**.
- `record_id` unique within a file, containing no PII.
- `category` consists only of Latin letters, digits, hyphens, or underscores, up to 32 characters.
- `amount` is a non-negative decimal with at most two decimal places and an upper bound.
- Maximum **2 MiB** and **10,000 data rows** per file in the demo.
- Reject empty files or header-only files if the contract requires data rows.
- Object key must sit under **`incoming/`** and end with **`.csv`**.

**Never rely on file extensions alone** for safety. The function must validate schema, encoding, contents, and size limits.

### 5.2. Output JSON Contract

Desired output:

~~~json
{
  "schemaVersion": "v1",
  "sourceBucket": "capstone-file-lab-unique",
  "sourceKey": "incoming/batch-2026-11-29.csv",
  "sourceSha256": "sha256-of-content",
  "rowCount": 3,
  "totalAmount": "15.75",
  "byCategory": {
    "books": {
      "rowCount": 2,
      "totalAmount": "12.75"
    },
    "stationery": {
      "rowCount": 1,
      "totalAmount": "3.00"
    }
  }
}
~~~

**`sourceSha256` above is a descriptive placeholder**; the sample code below computes the real 64-character hex digest from downloaded bytes. Serialize money as Decimal strings to avoid floating-point rounding errors. Never write raw rows, customer names, or secrets into output JSON.

### 5.3. Pipeline Versioning

When updating processing logic, bump **`schemaVersion`/`pipelineVersion`** (e.g., `v1 → v2`) and write outputs to the matching prefix. That enables:

- Reprocessing inputs under new logic without overwriting legacy outputs.
- Comparing results side-by-side across versions.
- Rolling back function versions/aliases without losing artifacts.
- Tracking downstream consumer dependencies.

Never let a new function silently change the schema of the same output key before downstream consumers are upgraded.

## 6. OSS Event Types to Subscribe To

In the demo, subscribe only to completed object creation events:

| Event Type | When Emitted | Process? |
| --- | --- | --- |
| `oss:ObjectCreated:PutObject` | Single-request `PutObject` upload | Yes |
| `oss:ObjectCreated:PostObject` | HTML form upload | Yes if the app uses this method |
| `oss:ObjectCreated:CompleteMultipartUpload` | Multipart upload finishes | Yes |
| `oss:ObjectCreated:CopyObject` | Object copied to a new key | Only if business logic needs it |
| `oss:ObjectCreated:InitiateMultipartUpload` | Multipart started, object incomplete | **No** |
| `oss:ObjectCreated:UploadPart` | Individual part uploaded | **No** |
| `oss:ObjectRemoved:DeleteObject` | Object deleted | **No** in a summary-generation pipeline |
| `oss:ObjectRestore:FinishRestore` | Cold object restored | Not a new upload |

In the lab, select **`PutObject`** and **`CompleteMultipartUpload`**, adding `PostObject` if real uploads use it. The EventBridge filter must simultaneously enforce:

- Source **`acs.oss`**.
- Exact bucket.
- Object prefix **`incoming/`**.
- Object suffix **`.csv`**.
- Approved event types.

**Never filter solely by `.csv`** if `processed/` could ever contain CSV files: function outputs could re-trigger the pipeline.

## 7. CloudEvents: Reading Fields Accurately Without Guessing Payloads

An EventBridge-based OSS trigger delivers a CloudEvent similar to this (abbreviated for readability):

~~~json
{
  "specversion": "1.0",
  "id": "event-demo-001",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "time": "2026-11-29T07:00:00Z",
  "data": {
    "region": "ap-southeast-1",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {
        "name": "capstone-file-lab-unique"
      },
      "object": {
        "key": "incoming/batch-2026-11-29.csv",
        "size": 72
      }
    }
  }
}
~~~

Additional fields such as **`aliyunaccountid`**, **`subject`**, **`eTag`**, and **`responseElements`** may appear depending on event type. **This is a simulated payload**; substitute your real bucket, region, and object key when running Test Function.

### 7.1. Fields Used in the Handler

| Field | Meaning |
| --- | --- |
| `source` | Event source, e.g., `acs.oss` |
| `type` | Standardized OSS event type |
| `id` | Event ID for tracing; insufficient as a business dedup key |
| `time` | Event timestamp |
| `data.region` | Region of the OSS event |
| `data.oss.bucket.name` | Source bucket |
| `data.oss.object.key` | Object key |
| `data.oss.object.size` | Size reported in the event |
| `data.oss.object.eTag` | ETag if provided |

**Never treat the event as the complete source of truth.** Files can be deleted or overwritten after the event fires. Handlers must verify bucket/prefix/size, re-read metadata via OSS APIs, and tolerate stale events.

### 7.2. Object vs. ObjectList

Depending on EventBridge target delivery settings, events may arrive as a **single object** or an **array of objects**. This lesson selects **CloudEvents / Object / Complete Event** for straightforward testing, while the code accepts arrays too so changing delivery settings will not break it.

If using **event transformation** to extract partial fields, the input schema changes. Update contracts and tests before deploying—never edit rules in the UI expecting the handler to adapt magically.

## 8. Before Creating Resources: Technical Preflight

### 8.1. Confirming Regions and Permissions

Verify:

1. OSS, EventBridge, and Function Compute are all active in your chosen region.
2. The OSS event source supports that region per current EventBridge docs.
3. The bucket and Function Compute target sit in a supported region pairing.
4. Your account can create buckets, functions, triggers/rules, RAM roles, and log projects.
5. Quotas cover concurrency, storage, vCPU/memory, and lab budget.
6. Execution roles and event-source invocations can be authorized per docs.
7. The function has network reachability to internal OSS endpoints if using private/internal access.
8. Policies forbid public buckets and logging sensitive content.
9. An owner and post-capstone cleanup date are assigned.

### 8.2. Resource Table

| Resource | Purpose | Potential Costs |
| --- | --- | --- |
| OSS bucket | Store raw files and summaries | Storage, PUT/GET/HEAD, data transfer |
| EventBridge rule/trigger | Filter and route events | Event processing/delivery per current pricing |
| FC function | Compute to process CSVs | Invocations, CPU/memory/duration, disk |
| RAM role/policy | Access permissions | Direct cost typically negligible |
| SLS | Logs/traces | Ingestion, storage, queries, retention |
| DLQ (if enabled) | Retain failed events | Queue/retention/operations |
| Monitoring/alerts | Detect failures | Metrics/notifications per tier |

**No fixed prices are listed** because region, edition, and pricing change over time. Use Alibaba Cloud Billing and the pricing calculator to estimate.

## 9. Creating the OSS Bucket and Key Prefixes

### 9.1. Bucket Setup

In the lab account's OSS Console:

1. Select the verified region.
2. Create a bucket with a globally unique name.
3. Set **Private ACL**; never use `public-read` or `public-read-write`.
4. Choose redundancy per lab needs and budget.
5. Enable server-side encryption if policy requires.
6. Allow only authorized uploaders to PUT under `incoming/`.
7. Do not grant delete or bucket-policy permissions to the function.
8. Review lifecycle and versioning rules before enabling automated deletion.

No physical folders need to be created; `incoming/` and `processed/` prefixes arise from object keys.

### 9.2. Safe Key Naming Conventions

~~~text
incoming/<batch-id>/<unique-upload-id>.csv
processed/v1/<key-hash>/<content-hash>.json
invalid/<batch-id>/<object-id>.json      (extension only)
archive/<year>/<batch-id>.csv             (only with retention policy)
~~~

In practice, avoid using unchecked client-supplied filenames as keys due to overwrite risks, PII leaks, invalid characters, and reconciliation difficulties.

### 9.3. One Input, One Generation

If a client overwrites the same key, an older event can arrive after a newer one. The capstone uses **immutable input keys** (UUID/batch ID) and checks ETags when present, disallowing overwrites on the standard path.

If your domain requires overwriting keys, enable OSS **versioning**, use version IDs in events/APIs where supported, and fetch the exact object generation. Never treat a bare key as sufficient identity when contents can change.

## 10. Least-Privilege RAM Authorization

Permissions split along two paths:

1. **Event source → Function Compute:** EventBridge/trigger holds service-trust permission to invoke the function.
2. **Function Compute → OSS:** the execution role holds permission to read `incoming/` and write `processed/`.

**These two permissions are separate.** Allowing EventBridge to invoke the function does not let the function read the bucket; granting the function OSS read permissions does not cause EventBridge to deliver events.

### 10.1. Permissions Needed by FC

| Operation | Scope |
| --- | --- |
| Read/Head source object | Lab bucket / `incoming/*` |
| Put summary JSON | Lab bucket / `processed/v1/*` |
| Read output metadata (if checking duplicates) | Lab bucket / `processed/v1/*` |
| Publish logs via SLS integration | Per configured log integration/role |
| No `DeleteObject` needed | Do not grant |
| No `PutBucketPolicy`/`PutBucketLifecycle` needed | Do not grant |
| No account-wide `oss:*` needed | Do not grant |

**Draft** RAM policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:capstone-file-lab-unique/incoming/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject", "oss:GetObject"],
      "Resource": ["acs:oss:*:*:capstone-file-lab-unique/processed/v1/*"]
    }
  ]
}
~~~

**Verify against RAM/OSS documentation and your real account before use.** Action names for HEAD/metadata calls, ARN wildcards, event source permissions, and resource scopes may require adjustments depending on integration details. Troubleshoot with `AccessDenied` logs and policy simulation rather than falling back to `AdministratorAccess`.

### 10.2. Function Runtime Credentials

For **Python 3.12 Function Compute**, official documentation notes `context.credentials` is no longer exposed as in older Python runtimes; instead, retrieve temporary STS credentials from runtime environment variables:

~~~text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
~~~

**Never manually create or paste static AccessKeys into these variables.** Attach the execution role to the function so Function Compute injects temporary runtime credentials automatically.

In older Python 3.10 runtimes, documentation still references **`context.credentials`**. Do not mix the two approaches across runtime versions. [Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1).

## 11. Configuring Function Compute

### 11.1. Core Parameters

Go to Function Compute Console → Functions → Create Function:

| Field | Lab Example | Notes |
| --- | --- | --- |
| Function name | `csv-summary-handler` | Single function, clear responsibility |
| Function type | Event Function | Do not use HTTP trigger for this workflow |
| Runtime | Python 3.12 (if supported in region) | Sample code targets this runtime |
| Handler | `index.handler` | File `index.py`, function `handler` |
| Memory | 512 MB | Tune to measured workload |
| Timeout | 60 seconds | Demo files capped at 2 MiB |
| Concurrency | Appropriate cap | Prevent bursts from exhausting quotas/OSS |
| Execution role | `role-fc-oss-csv-lab` | Least-privilege OSS access |
| Logs | Configured SLS log project/Logstore | Redact PII/secrets |
| Environment | `INPUT_BUCKET`, `OUTPUT_BUCKET`, `OSS_REGION` | Never store static credentials |

When using an internal OSS endpoint, verify FC networking and region alignment. Docs recommend internal OSS endpoints when the function and bucket share a region to avoid unnecessary Internet egress.

### 11.2. Why Use Python in This Capstone?

While the module emphasizes Java/Spring Boot, here **Spring Boot acts as the uploader/consumer**, and a Python FC handler keeps the CSV aggregation sample concise and easy to test. You may implement the FC handler in Java if your organization standardizes on one language, provided you use the matching Java runtime/handler signature, SDK, and packaging.

### 11.3. Environment Variables

~~~text
INPUT_BUCKET=capstone-file-lab-unique
OUTPUT_BUCKET=capstone-file-lab-unique
OSS_REGION=ap-southeast-1
MAX_INPUT_BYTES=2097152
MAX_ROWS=10000
~~~

Input and output share one bucket in this example; when splitting into two buckets, update `OUTPUT_BUCKET` and IAM/output policies. Region must match the OSS endpoint and FC deployment. Never put sensitive data in environment variables unnecessarily.

## 12. Sample Handler Code: Reading and Aggregating CSV

The code below illustrates a full pipeline with safe defaults:

- Processes only OSS CloudEvents with permitted event types.
- Validates bucket, key, prefix, suffix, and size limits.
- Calls HEAD before GET to verify size and ETag.
- Issues GET with `If-Match` to avoid reading content altered between calls.
- Parses UTF-8 CSV with `Decimal`, validating row counts and record IDs.
- Builds a **deterministic** output key and JSON from input key + content SHA-256 + pipeline version.
- Writes output under `processed/v1/`, never `incoming/`.
- Logs minimal metadata without printing file content or temporary credentials.
- Handles either single event objects or event lists (per delivery format).
- Raises exceptions on failures so triggers/FC record failures according to retry settings.

**Limitation:** loads small files (up to 2 MiB) into memory, not a streaming architecture for multi-GB files. Before production, add stronger overwrite/race protection, permanent error classification, audit/quarantine workflows, and live runtime/SDK testing.

### 12.1. `index.py`

~~~python
import csv
import hashlib
import io
import json
import os
import re
from decimal import Decimal, InvalidOperation

import oss2

PIPELINE_VERSION = "v1"
INPUT_BUCKET = os.environ["INPUT_BUCKET"]
OUTPUT_BUCKET = os.environ["OUTPUT_BUCKET"]
REGION = os.environ["OSS_REGION"]
MAX_BYTES = int(os.getenv("MAX_INPUT_BYTES", "2097152"))
MAX_ROWS = int(os.getenv("MAX_ROWS", "10000"))

EVENT_TYPES = {
    "oss:ObjectCreated:PutObject",
    "oss:ObjectCreated:CompleteMultipartUpload",
}

REQUIRED_COLUMNS = {"record_id", "category", "amount"}
CATEGORY_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
RECORD_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def auth_from_execution_role():
    # Python 3.12 FC runtime: temporary credentials, not static keys.
    return oss2.StsAuth(
        os.environ["ALIBABA_CLOUD_ACCESS_KEY_ID"],
        os.environ["ALIBABA_CLOUD_ACCESS_KEY_SECRET"],
        os.environ["ALIBABA_CLOUD_SECURITY_TOKEN"],
    )


def oss_bucket(auth, bucket_name):
    # Bucket and function are in an OSS-supported matching region.
    endpoint = "https://oss-" + REGION + "-internal.aliyuncs.com"
    return oss2.Bucket(auth, endpoint, bucket_name)


def parse_csv(payload):
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("invalid UTF-8 CSV") from exc

    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise ValueError("CSV header is missing")

    fields = set(reader.fieldnames)
    if not REQUIRED_COLUMNS.issubset(fields):
        raise ValueError("missing required CSV columns")

    totals = {}
    counts = {}
    seen_ids = set()
    rows = 0
    total_amount = Decimal("0.00")

    for row in reader:
        rows += 1
        if rows > MAX_ROWS:
            raise ValueError("too many rows")

        rec_id = (row.get("record_id") or "").strip()
        category = (row.get("category") or "").strip()
        raw_amount = (row.get("amount") or "").strip()

        if not RECORD_RE.fullmatch(rec_id):
            raise ValueError("invalid record_id")
        if rec_id in seen_ids:
            raise ValueError("duplicate record_id")
        seen_ids.add(rec_id)

        if not CATEGORY_RE.fullmatch(category):
            raise ValueError("invalid category")

        try:
            amount = Decimal(raw_amount)
        except InvalidOperation as exc:
            raise ValueError("invalid decimal amount") from exc

        if not amount.is_finite():
            raise ValueError("non-finite amount")
        if amount < 0 or amount > Decimal("100000000"):
            raise ValueError("amount out of range")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("amount has more than two decimals")

        totals[category] = totals.get(category, Decimal("0")) + amount
        counts[category] = counts.get(category, 0) + 1
        total_amount += amount

    if rows == 0:
        raise ValueError("CSV contains no records")

    return {
        "rowCount": rows,
        "totalAmount": format(total_amount, ".2f"),
        "byCategory": {
            name: {
                "rowCount": counts[name],
                "totalAmount": format(totals[name], ".2f"),
            }
            for name in sorted(totals)
        },
    }


def process_one(event, auth):
    if event.get("source") != "acs.oss":
        return {"status": "ignored", "reason": "unexpected source"}

    if event.get("type") not in EVENT_TYPES:
        return {"status": "ignored", "reason": "unexpected type"}

    data = event.get("data") or {}
    oss_data = data.get("oss") or {}
    bucket_name = (oss_data.get("bucket") or {}).get("name")
    object_data = oss_data.get("object") or {}
    key = object_data.get("key")

    if bucket_name != INPUT_BUCKET:
        raise ValueError("event came from an unapproved bucket")
    if data.get("region") != REGION:
        raise ValueError("unexpected OSS region")
    if not isinstance(key, str):
        raise ValueError("missing object key")

    if not key.startswith("incoming/") or not key.endswith(".csv"):
        return {"status": "ignored", "reason": "outside input filter"}

    if len(key) > 1024:
        raise ValueError("object key too long")

    source = oss_bucket(auth, INPUT_BUCKET)
    head = source.head_object(key)

    if head.content_length > MAX_BYTES:
        raise ValueError("input exceeds size limit")

    # Ignore events for a key that has subsequently changed.
    expected_etag = object_data.get("eTag")
    current_etag = head.etag.strip('"')
    if expected_etag and expected_etag.strip('"') != current_etag:
        return {"status": "ignored", "reason": "stale event"}

    # Conditional GET fails if object changed since HEAD.
    raw = source.get_object(
        key, headers={"If-Match": head.etag}
    ).read()

    if len(raw) > MAX_BYTES:
        raise ValueError("input exceeds size limit during GET")

    summary = parse_csv(raw)
    content_sha = hashlib.sha256(raw).hexdigest()
    key_sha = hashlib.sha256(key.encode("utf-8")).hexdigest()

    output_key = (
        "processed/" + PIPELINE_VERSION + "/"
        + key_sha + "/" + content_sha + ".json"
    )
    result = {
        "schemaVersion": PIPELINE_VERSION,
        "sourceBucket": INPUT_BUCKET,
        "sourceKey": key,
        "sourceSha256": content_sha,
        **summary,
    }
    serialized = json.dumps(
        result, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8")

    destination = oss_bucket(auth, OUTPUT_BUCKET)
    # Same logical result for duplicate delivery; see race discussion.
    destination.put_object(
        output_key,
        serialized,
        headers={"Content-Type": "application/json"},
    )

    print(json.dumps({
        "eventId": event.get("id"),
        "sourceKeyHash": key_sha[:16],
        "outputKey": output_key,
        "rows": summary["rowCount"],
        "status": "processed",
    }))
    return {"status": "processed", "outputKey": output_key}


def handler(event, context):
    # Python 3 FC handlers receive bytes for the event parameter.
    payload = json.loads(event)
    events = payload if isinstance(payload, list) else [payload]
    if len(events) > 100:
        raise ValueError("event batch too large")

    auth = auth_from_execution_role()
    responses = []
    for item in events:
        if not isinstance(item, dict):
            raise ValueError("invalid CloudEvent")
        responses.append(process_one(item, auth))
    return responses
~~~

### 12.2. Points to Review Before Production Use

- **Runtime:** code reads temporary credentials from **Python 3.12** environment variables. For Python 3.10, adapt to `context.credentials` per version docs.
- **Dependencies:** package **`oss2`** with your code or attach a compatible dependency layer—do not assume every version is pre-installed.
- **Memory:** loads the entire input into RAM, capped at 2 MiB for the lab.
- **`If-Match`:** reduces the chance of reading a different generation if overwritten, **not a substitute** for immutable input keys or version-specific reads in production pipelines.
- **ETag:** an opaque identifier, not a replacement for content SHA-256.
- **Duplicates:** concurrent invocations can PUT the same output key; deterministic payloads yield the same final state, though this does not mean **exactly-once execution** or **exactly-once billing**.
- **Error handling:** invalid CSV raises an error; if retries are active, the event retries until reaching the DLQ. Production should classify permanent errors for controlled quarantine.
- **Security:** lacks antivirus, MIME sniffing, parser sandboxing, and customer-data policies; do not expose to untrusted public uploads without those layers.
- **Concurrency:** no atomic compare-and-swap on outputs. If adding multiple writers or external side effects later, use a dedup store, conditional writes, or verified transactions.

## 13. Packaging Dependencies for FC

### 13.1. Illustrative `requirements.txt`

~~~text
oss2
~~~

In a real project, **pin a tested version** of `oss2` and check CVEs and Python runtime compatibility. This lesson omits a pinned version purely for illustration rather than endorsing whatever version happens to be latest.

### 13.2. Illustrative Packaging

~~~bash
# Illustrative commands, run in a local lab workspace,
# never on production clusters or accounts.
mkdir -p package
python -m pip install -r requirements.txt -t package
cp index.py package/
cd package
zip -r ../csv-summary-fc.zip .
~~~

**Windows note:** `cp`/`zip` are Unix shell commands; on PowerShell, use equivalent compression cmdlets or upload the folder/ZIP via the FC Console. You can also build in a CI pipeline instead of a personal laptop.

Use the FC runtime's **Upload ZIP/Folder** flow and set Handler **`index.handler`**. If building packages containing native wheels, ensure compatibility with the Linux FC runtime. Even for pure-Python `oss2` and its dependencies, verify packaging, SSL, and SDK imports live.

### 13.3. Deployment Verification

Verify in the FC Console:

- Runtime and handler name match.
- `oss2` imports cleanly.
- Execution role is attached.
- `INPUT_BUCKET`, `OUTPUT_BUCKET`, and `OSS_REGION` are accurate.
- SLS logging is enabled with valid permissions.
- Memory and timeout meet demo requirements.
- No duplicate triggers cause double invocations.

## 14. Configuring the EventBridge-Based OSS Trigger

In the Function Compute Console, select **`csv-summary-handler` → Triggers → Create Trigger → Object Storage Service (OSS)** under EventBridge-based cloud product events.

Configuration:

| Field | Illustrative Value |
| --- | --- |
| Trigger name | `oss-csv-upload-event` |
| Bucket | `capstone-file-lab-unique` |
| Object Prefix | `incoming/` |
| Object Suffix | `.csv` |
| Event Types | `PutObject`; `CompleteMultipartUpload` |
| Push Format | **CloudEvents**, not RawData |
| Event transformation | Complete Event, without stripping metadata |
| Target | `csv-summary-handler` |
| Version/Alias | Approved lab version/alias |
| Invocation mode | Choose sync or async as required |
| Retry/DLQ | Enable/configure thresholds per docs |

Do not start the object prefix with **`/`**. Prefix and suffix are literal string matches, not globs or regexes: **`incoming/`** differs from **`/incoming/`**.

Documentation notes EventBridge-based OSS triggers can take around **30 seconds** after creation to start delivering events. Do not immediately declare failure milliseconds after clicking Create. [Configure an EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger).

### 14.1. Auto-Generated Pattern

The FC Console can automatically generate the EventBridge rule/pattern from your chosen bucket, event types, prefix, and suffix. **Prefer inspecting the console-generated rule** rather than hand-editing raw JSON patterns without understanding the expressions.

High-level illustrative pattern:

~~~json
{
  "source": ["acs.oss"],
  "type": [
    "oss:ObjectCreated:PutObject",
    "oss:ObjectCreated:CompleteMultipartUpload"
  ]
}
~~~

**This is not a complete safe rule for deployment.** It omits bucket, prefix, and suffix filters. Keep all filter conditions in the rule/trigger configuration so unrelated OSS events do not invoke your function unexpectedly.

### 14.2. Manage from a Single Place

If you create the EventBridge OSS trigger in the FC Console, verify the resulting rule in the EventBridge Console. If using IaC/ROS/Terraform later, pick one **source of truth** so operators do not edit both places independently.

## 15. Testing the Handler Before Connecting Real OSS

### 15.1. Unit Testing `parse_csv`

Illustrative test snippet:

~~~python
from index import parse_csv

valid = (
    "record_id,category,amount\n"
    "r001,books,10.50\n"
    "r002,books,2.25\n"
    "r003,stationery,3.00\n"
).encode("utf-8")

result = parse_csv(valid)
assert result["rowCount"] == 3
assert result["totalAmount"] == "15.75"
assert result["byCategory"]["books"]["totalAmount"] == "12.75"
assert result["byCategory"]["stationery"]["rowCount"] == 1
~~~

Importing the module requires `oss2` installed in the local test environment. These tests are not executed during lesson authoring; learners run them in their own lab.

### 15.2. Negative Tests

| Input | Expected |
| --- | --- |
| CSV missing `amount` column | Validation error |
| Duplicate `record_id` | Validation error |
| `amount = abc` | Validation error |
| `amount = NaN` / `Infinity` | Validation error |
| Negative `amount` | Validation error per lab contract |
| Number with > 2 decimal places | Validation error |
| File > 2 MiB | Rejected before downloading full body |
| Non-UTF-8 file | Validation error |
| Event from wrong bucket | Rejected |
| Event outside `incoming/` | Ignored |
| Event with wrong source/type | Ignored |

**Never test with real malware, PII, or secrets** to exercise the parser; use safe synthetic fixtures.

### 15.3. Testing with a Sample CloudEvent

In Function Compute Console → Test Function → Configure Test Parameters, paste the simulated CloudEvent from Section 7, updating region, bucket, and key to point to an **existing lab object**. If the object does not exist, the handler fails at `HeadObject`, which is not an EventBridge bug.

## 16. End-to-End Testing by Uploading an OSS File

### 16.1. Test Upload

Create a valid CSV **per Section 5** and upload it:

~~~text
Bucket: capstone-file-lab-unique
Object key: incoming/test-batch-001.csv
Content-Type: text/csv
~~~

You can use the OSS Console, OSS SDK, or a scoped, short-lived signed URL. With a Spring Boot app, have the backend issue short-lived STS/signed URLs after authentication instead of sending permanent AccessKeys to browsers.

### 16.2. Expected Path

~~~mermaid
sequenceDiagram
    participant U as Client/Spring Boot
    participant O as OSS
    participant E as EventBridge
    participant F as Function Compute
    participant L as SLS
    U->>O: PUT incoming/test-batch-001.csv
    O-->>U: Upload succeeded
    O->>E: ObjectCreated event
    E->>E: Match bucket, prefix, suffix, type
    E->>F: Invoke with CloudEvents metadata
    F->>O: HEAD + conditional GET input
    O-->>F: CSV bytes
    F->>F: Validate and aggregate
    F->>O: PUT processed/v1/...json
    F->>L: Structured log
    F-->>E: Handler result
    U->>O: GET processed result when ready
~~~

### 16.3. Minimum Evidence

- OSS Console: file exists under `incoming/` with expected size and metadata.
- EventBridge: rule enabled, event matched, and delivery succeeded (or matching trace).
- FC: invocation log records event ID and output key.
- OSS: output JSON exists under `processed/v1/`.
- JSON content reports `rowCount=3`, `totalAmount=15.75`, `books` 12.75, `stationery` 3.00.
- Zero event loops or unbounded invocation spikes.
- Costs/usage remain within lab thresholds.

Never treat an HTTP 200 `PutObject` response as proof the function finished processing. **Upload only confirms the object was stored**; downstream processing runs asynchronously on events.

## 17. Idempotency: The Platform Does Not Guarantee Business Exactly-Once

Events can be redelivered due to retries, timeouts, or replays. Developers must design handlers so repeated deliveries do not duplicate outcomes.

### 17.1. Why Event ID Alone Is Not Enough

An EventBridge CloudEvent has an **`id`** field, yet a single object can trigger multiple valid events or be replayed by operators with a new event ID. If downstream logic charges money on every event, deduplicating solely by event ID can cause duplicates.

Processing identity should tie to:

\[
(\mathrm{bucket},\ \mathrm{objectKey},\ \mathrm{generation/contentHash},\ \mathrm{processorVersion})
\]

In the example, deterministic output keys combine:

- SHA-256 of the object key.
- SHA-256 of the content bytes.
- The processor version prefix.

Identical content, key, and version always produce the **same output key**.

### 17.2. Limitations of the Sample Code

Two concurrent invocations can still both:

1. HEAD and GET the input.
2. Compute the summary.
3. PUT to the same output key.

Because the serialized JSON is identical, the **final state** matches, though extra compute and OSS requests are spent. If the pipeline later sends emails, updates databases, or charges accounts, **overwriting deterministic JSON is insufficient**. You need a ledger/idempotency store with conditional writes or transactions—such as a processing-state table with unique keys, atomic claims, and a retry strategy.

### 17.3. Object Overwritten After Event Emission

If a delayed event arrives after its key was overwritten, reading the current key could produce a mismatched summary. The code checks ETag when available and passes `If-Match` on GET. However, ETag does not replace version IDs and does not cover every generation race.

Production recommendation: **immutable input keys**, enable bucket versioning when needed, and read specific versions where supported. Delete/expire inputs only per approved replay and retention policies.

## 18. Preventing Trigger Loops

This is one of the most dangerous bugs in event-driven pipelines.

### 18.1. Anti-Pattern

~~~mermaid
flowchart LR
    IN["PUT any object in bucket"] --> FC["Function"]
    FC --> OUT["PUT result into same bucket"]
    OUT --> IN
~~~

If a rule listens to all `ObjectCreated` events and outputs write back into the same bucket, every run emits a new event. That creates a **feedback loop** capable of spiking invocations and bills unexpectedly.

### 18.2. Defense Layers

1. Rule filters strictly on **`incoming/`** and suffix **`.csv`**.
2. Function **re-validates** bucket, prefix, suffix, and type.
3. Outputs write to **`processed/v1/`**, outside the input prefix.
4. Where possible, separate input and output buckets and IAM permissions.
5. Configure **concurrency caps** and budget alerts as secondary guardrails.
6. Monitor invocation rates, output/object counts, and event match ratios.
7. Ensure retries/DLQs cannot endlessly replay the same failure.

**Never rely solely on an `if` statement in code** instead of event filtering. Filtering at EventBridge avoids wasted invocations; the code guard backs up against misconfigured rules/routing.

## 19. Retries, Dead-Letter Queues, and Error Classification

### 19.1. Two Retry Layers

Distinguish between:

- **EventBridge delivery retries:** EventBridge fails to deliver the event to the target or treats the response as a delivery failure per invocation mode.
- **Function Compute async invocation retries:** once FC accepts the event, execution may fail and be retried by FC per async task config.

With **synchronous invocation**, error responses can trigger EventBridge delivery retries per policy. With **asynchronous invocation**, EventBridge receives a quick acceptance while execution may fail afterward; monitor **both layers**, never treating EventBridge delivery success as business processing success.

EventBridge docs cover [retries and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter). FC docs cover [asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/async-invocation-overview).

### 19.2. Transient vs. Permanent Errors

| Error | Initial Classification | Handling |
| --- | --- | --- |
| OSS returns 5xx or timeout | Transient | Bounded backoff retries |
| FC times out under load | Potentially transient | Cap concurrency, optimize/scale |
| OSS `HeadObject` 404 | Deleted or stale object | Check age/version; quarantine or skip |
| Wrong role / `AccessDenied` | Configuration/permanent until fixed | Fix IAM; do not retry forever |
| CSV missing column | Permanent bad input | Quarantine/record failure; do not loop |
| Oversized CSV | Permanent under current contract | Reject and guide valid upload |
| Invalid UTF-8 | Permanent | Log error without sensitive content |
| Wrong bucket/region event | Untrusted/misrouted | Reject/alert and inspect rule |
| Brief network loss to OSS | Transient | Retry and monitor |
| Output blocked by policy | Configuration | Fix policy/permissions and replay cleanly |

In the sample capstone code, invalid inputs raise `ValueError`. With retries enabled, invalid events repeat until reaching the DLQ. Production should add **failure classification**: permanent bad inputs can write an owned **quarantine record** and return success, throwing only on transient failures to retry. Avoid dumping raw PII into DLQs unnecessarily.

### 19.3. A DLQ Is Not a File Backup

DLQs hold **event metadata**, not full object bytes; if the input object was deleted, replaying the event cannot recover the file. Retain inputs per valid policies or enable backups/versioning before deletion.

When replaying a DLQ:

1. Verify event source, bucket/key, and permissions.
2. Confirm the input object/generation still exists.
3. Classify the error and fix the root cause.
4. Rate-limit reprocessing.
5. Record correlation IDs and replay attempts.
6. Confirm deterministic outputs and zero duplicate side effects.
7. Record whether each event succeeded or still failed.

## 20. Event Ordering and Consistency

Never assume EventBridge delivers events for the same bucket in **strict global order** without explicit documentation and configuration guarantees. Two create/overwrite events on the same key can arrive out of order or delayed.

Design principles:

- Assign each upload a **unique immutable key**.
- Process only completed objects; ignore `InitiateMultipartUpload`/`UploadPart`.
- Never use event arrival order to determine the "latest file."
- When batch aggregation state is needed, use a DB/ledger with idempotency and version checks.
- Event metadata is a pointer to data; perform conditional HEAD/GET to verify current state.
- Downstream consumers read output JSON by **`schemaVersion`** and **`sourceSha256`**, not guesses from timestamps.

If the goal were updating live orders instead of summarizing files, dedicated transaction, concurrency, and reconciliation designs would be required; this capstone intentionally confines side effects to OSS outputs.

## 21. Techniques for Large Files and Burst Traffic

Reading 2 MiB in memory suits the demo; multi-GB files or hundreds of thousands of uploads/second require different architectures.

### 21.1. Streaming and Work Splitting

- Use OSS range GETs and streaming parsers where supported by the file format.
- Enforce per-row and record-size limits, not just whole-file size.
- Split inputs into chunks/partitions before processing when the algorithm allows.
- Introduce producer/consumer queues or batch processing for high volume.
- Consider dedicated data services for heavy ETL, distributed SQL, or video/image transcoding.
- Persist progress state durably; FC local disk is ephemeral.

### 21.2. Concurrency and Quotas

If one upload triggers one invocation, 10,000 simultaneous uploads create a massive burst. Do not simply raise FC concurrency indefinitely:

- OSS request rates and bandwidth may be throttled.
- RAM/KMS and network capacity have limits.
- Downstream databases cannot handle 10,000 open connections.
- Log and Function Compute charges escalate rapidly.
- Retry amplification turns brief blips into storms.

Use **reserved concurrency**, event filtering, batching/queues, and backpressure within product limits. Test in staging and ramp load within guardrails.

### 21.3. End-to-End Latency

\[
T_{\mathrm{total}} =
T_{\mathrm{event\ publish}}
+
T_{\mathrm{routing}}
+
T_{\mathrm{queue}}
+
T_{\mathrm{FC\ startup}}
+
T_{\mathrm{OSS\ read}}
+
T_{\mathrm{process}}
+
T_{\mathrm{OSS\ write}}
\]

Events can experience bus delivery delays; **never infer pipeline completion from an HTTP upload timeout**. OSS events docs note some default-bus events can lag; monitor Event Tracing. Define file-processing SLOs using p95/p99 distributions and event-age metrics.

## 22. Observability: Logs, Metrics, Traces

### 22.1. Safe Structured Logs

Desired log entry:

~~~json
{
  "level": "INFO",
  "service": "csv-summary-handler",
  "eventId": "event-demo-001",
  "requestId": "fc-request-id",
  "sourceKeyHash": "abc123...",
  "schemaVersion": "v1",
  "status": "processed",
  "rowCount": 3,
  "durationMs": 250,
  "outputKey": "processed/v1/...json"
}
~~~

**Never print entire CSV files**, sensitive financial figures, AccessKeys/STS tokens, bucket policies, or all environment variables. If object keys might embed PII, log hashes or internal IDs rather than raw keys.

### 22.2. Metrics to Track

| Metric | Question Answered |
| --- | --- |
| OSS upload count | How many inputs arrived? |
| EventBridge matched/delivered/failed | Did events match the rule and reach FC? |
| FC invocation count | Are there trigger loops or missing runs? |
| FC error count/rate | How often does the function fail? |
| FC duration p50/p95/p99 | How does latency scale under load? |
| FC throttles/concurrency | Are resource caps being hit? |
| Unprocessed input object age | Is pipeline backlog growing? |
| DLQ depth/oldest message age | How old are unresolved failures? |
| Processed output count | Did all valid inputs produce outputs? |
| OSS 4xx/5xx | Permission, missing-object, or network errors? |
| SLS ingestion/errors | Are logs complete and within retention? |
| Cost per processed file | Is the pipeline within budget? |

Never mistake missing metrics for zero errors. When telemetry drops out, status must read **UNKNOWN / NO DATA**, backed by external synthetic probes.

### 22.3. Suggested Alerts

- FC error ratio above threshold over a 5–15 minute window.
- New messages in DLQ or oldest DLQ message age exceeding threshold.
- Upload count rising while output count lags beyond acceptable latency.
- Invocation rate far above upload rate (suspected trigger loop).
- Function duration approaching timeout.
- Spike in OSS `AccessDenied` or KMS failures.
- Cost anomalies or sudden output volume spikes.

Tune thresholds against baselines and real traffic; a low-traffic lab should not page whenever there are zero invocations.

## 23. Security: Protecting the Entire Upload Path

### 23.1. Threat Model

| Threat | Control |
| --- | --- |
| Unauthorized uploads | Private OSS bucket, short-lived signed URL/STS, authenticated API |
| Oversized uploads | Upload-size policy, FC size guard, quotas, lifecycle |
| Spoofed CSV / invalid encoding | Schema/content validation, parser limits |
| Duplicate uploads or overwrites | Immutable keys, idempotency, versioning |
| Over-privileged function | RAM role limited to Get `incoming`, Put `processed`, no Delete |
| Secrets leaked in logs | Redacted structured logs, SLS access control |
| Publicly accessible outputs | Private bucket and scoped read permissions |
| Replay inflating costs | Retry caps, DLQ, dedup, budget alerts |
| Malicious file exploiting parser | Runtime patching, dependency scans, sandboxing, content scanning |
| Spoofed/misrouted OSS events | Validate source/type/bucket/region/key; IAM trigger permissions |
| Encryption breaking function access | KMS role/decrypt access per policy |
| Data residency | Compliant region selection and copy paths |

### 23.2. Signed URLs Do Not Replace Authorization

Spring Boot can issue presigned URLs for direct client PUTs to OSS, yet the backend must verify:

- Is the user authorized to upload?
- Is the URL bound to one server-generated key, preventing key tampering?
- Are expiry, content length/type, and overwrite protections enforced?
- Are per-tenant upload counts and quotas enforced?
- After upload, are processed output downloads tenant-checked?
- Are cross-tenant guesses prevented despite UUID keys?

Never give browsers permanent RAM user AccessKeys, and never use root credentials.

### 23.3. Quarantine and Retention

For sensitive data or untrusted inputs, isolate **`quarantine/`** with strict permissions. Never auto-delete inputs right after writing `processed/` without an approved retention/replay policy.

Malware files require your security team's vetted scanning pipeline; this capstone does not supply production antivirus scanning.

## 24. Cost Model and Guardrails

### 24.1. Core Cost Components

\[
C_{\mathrm{pipeline}} =
C_{\mathrm{OSS\ storage}} +
C_{\mathrm{OSS\ operations}} +
C_{\mathrm{EventBridge}} +
C_{\mathrm{FC\ compute}} +
C_{\mathrm{logs}} +
C_{\mathrm{network}}
\]

If enabling a DLQ or intermediate queue, include its charges. If using RDS/Tablestore as a dedup ledger, add their storage and request charges.

### 24.2. Hypothetical Model

Assume:

- 100,000 files/month.
- 500 KiB per input file.
- Each file produces 1 event, 1 invocation, 1 GET, 1 HEAD, and 1 output PUT.
- Zero retries or duplicates in the ideal baseline.
- Average output size 1 KiB/file.
- Function takes 200 ms per invocation.

Then:

- Monthly new input storage is about **47.7 GiB/month** before lifecycle/versioning.
- Monthly output is about **0.095 GiB/month**.
- Total FC compute wall-time is about **20,000 seconds/month**; charges depend on memory/vCPU/concurrency model.
- Minimum OSS operations are about **300,000 HEAD/GET/PUT requests**, excluding initial upload requests, EventBridge, and result reads.
- EventBridge processes at least **100,000 matched events**, though billable event counts depend on the pricing model.

**These figures illustrate the model, not an invoice or Alibaba Cloud quote.** Plug in unit prices for your region and edition and compare against actual billing.

### 24.3. Guardrails

- Function concurrency cap.
- Memory/timeout sized to p95/p99.
- Bucket prefix filter preventing loops.
- Upload size limits and object count/quotas.
- Purposeful SLS retention/sampling.
- OSS lifecycle aligned with data owners; never purge inputs still needed for replay.
- Sufficient DLQ retention without keeping failed events forever.
- Budget and cost-anomaly alerts.
- Clean up lab resources upon completion.

If invocation rates jump multiples above expectations, **temporarily disable the trigger/rule per authorized runbook** and inspect the output prefix before proceeding. Do not hastily delete the bucket or function before preserving evidence.

## 25. Integrating with a Java/Spring Boot Application

While the capstone centers on event-driven serverless processing, the Java app can serve as the upload and result-query frontend/API.

### 25.1. Recommended Upload Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant API as Spring Boot API
    participant OSS as OSS
    participant EB as EventBridge
    participant FC as Function Compute
    B->>API: POST /uploads/request (auth + metadata)
    API-->>B: Short-lived signed PUT URL + immutable key
    B->>OSS: PUT incoming/...csv
    OSS-->>B: Upload accepted
    OSS->>EB: ObjectCreated
    EB->>FC: CloudEvent
    FC->>OSS: HEAD/GET + PUT processed JSON
    B->>API: GET /uploads/{id}/status
    API->>OSS: Check processed key/ledger
    API-->>B: PENDING / PROCESSED / FAILED
~~~

### 25.2. Why Does the Status Endpoint Need a Ledger?

The handler writes deterministic output keys containing the content SHA-256, whereas Spring Boot initially knows only the upload ID/input key, not the content hash. For reliable status tracking, production should maintain:

- A metadata record **`uploadId → key/status/outputKey`** in a database/Tablestore.
- An event/function updating status via conditional writes.
- Endpoint authorization restricted to permitted users/tenants.
- Explicit statuses: `PENDING`, `PROCESSING`, `SUCCEEDED`, `INVALID`, `FAILED`.
- Timeout/expiration states and reprocessing semantics.

In the capstone, checking outputs directly in the OSS Console can substitute for a status API; implementing the ledger is an advanced extension.

### 25.3. Never Make the Upload API Wait Synchronously

The upload API returns **202 Accepted** (or equivalent) once the object is accepted for asynchronous processing, along with `uploadId` and `statusUrl`. Return "processed successfully" only after confirmed function completion and verified outputs.

## 26. CI/CD, IaC, and Version Operations

### 26.1. Source of Truth

Store in Git:

~~~text
capstone-file-pipeline/
  README.md
  function/
    index.py
    requirements.txt
    tests/
  infrastructure/
    templates-or-terraform/
  scripts/
    create-test-fixture.sh
  docs/
    architecture.md
    runbook.md
    cost-estimate.md
~~~

This is an **illustrative project structure** for learners to build themselves, not files generated in the course repository.

### 26.2. Release Pipeline

1. Lint and run unit tests on `parse_csv`.
2. Run security/dependency scans on `oss2`/runtime.
3. Build a reproducible ZIP artifact.
4. Deploy a new FC version with IaC-managed role and environment variables.
5. Test the function with a CloudEvent fixture and lab object.
6. Promote version/alias after smoke tests PASS.
7. Confirm trigger target version/alias and retry/DLQ settings.
8. Monitor errors/latency; roll back the alias on failure.

### 26.3. Rollback Must Account for Output Schemas

Moving `v1 → v2` may change output schemas. Rolling back the function does not erase v2 outputs, and replaying events can generate new outputs. Define `schemaVersion`/consumer compatibility rules and never delete audit artifacts outside retention policies.

## 27. Symptom-Based Troubleshooting

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| OSS upload succeeds, no FC logs | Trigger/rule disabled, unsupported region, wrong event type | EventBridge Event Tracing, FC triggers |
| EventBridge sees event, fails delivery | Wrong target role/permission/region/target version | Rule target/delivery errors |
| No trigger immediately after upload | Trigger activating or event latency | Wait per docs; inspect traces |
| Infinite output generation | Rule listens to `processed/` too | Prefix filter + code guard; disable temporarily |
| FC `oss2` import error | Missing dependency or bad package | ZIP/layer/runtime build |
| FC `AccessDenied` reading input | Wrong execution role scope or KMS policy | RAM/OSS audits, region validation |
| FC 404 on input | Wrong key, object deleted/overwritten | CloudEvent key, HEAD/versions |
| FC UTF-8/CSV error | Invalid input | Parser logs, quarantine |
| FC timeout | Oversized file, slow I/O, concurrency | Size/duration metrics, memory |
| Wrong JSON totals | Float/locale usage, duplicate rows | Decimal tests, schema |
| FC invoked multiple times | Retries/replays or duplicate rules | Event ID, `outputKey`, rule list |
| Unintended output overwrites | Output name lacks hash/generation | Deterministic keys + immutable inputs |
| Missing SLS logs | Wrong log project/role/config/region | FC logging integration |
| DLQ filling up | Repeated errors, no owner handling | Retry logs, replay runbook |
| `.CSV` uppercase fails to trigger | Case-sensitive `.csv` suffix filter | Standardize naming contract |
| Multipart upload fails to trigger | Subscribed to `Initiate`/`UploadPart` instead of `Complete` | Event types and logs |
| EventBridge shows delivered, FC fails | Async invocation accepted, execution failed afterward | FC async task/metrics |
| Processed JSON publicly readable | Misconfigured bucket ACL/authz | OSS policies and signed downloads |
| Unusual costs | Loop, retries, excessive logs, lingering multipart parts | Billing/EventBridge/FC/OSS metrics |

Incident workflow: **observe → classify → verify root cause → minimal change → retest with real event → check business result**.

## 28. Step-by-Step Guided Lab

### Phase A — Initialization

1. Pick a region supporting OSS, EventBridge, and FC per console/docs.
2. Create a private lab bucket.
3. Establish `incoming/` and `processed/v1/` naming conventions.
4. Create a least-privilege RAM execution role.
5. Create a Function Compute Python 3.12 Event Function.
6. Attach SLS logging and environment variables.
7. Deploy `index.py` and the `oss2` package.
8. Unit-test the CSV parser with valid input.

**Phase gate:** Function deployed, SDK imports cleanly, zero static keys, IAM review PASS.

### Phase B — Wiring Events

1. Create an **EventBridge-based OSS trigger** (not a native OSS trigger).
2. Configure lab bucket, prefix `incoming/`, suffix `.csv`.
3. Select `PutObject` and `CompleteMultipartUpload`.
4. Select CloudEvents + Complete Event in an object format matching the handler.
5. Verify target FC and version/alias.
6. Verify the generated event rule with no duplicates.
7. Configure retries/DLQ as supported in the console.
8. Confirm the trigger is enabled and past activation delay.

**Phase gate:** Rule filters accurately and no output → input trigger loop exists.

### Phase C — Happy Path

1. Upload the 3-row CSV from Section 5.
2. Record upload timestamp and object key.
3. Verify EventBridge matched event and FC invocation.
4. Verify JSON output under `processed/v1/`.
5. Confirm `rowCount=3`, `totalAmount=15.75`, `books=12.75`, `stationery=3.00`.
6. Record end-to-end latency from upload to output readiness.
7. Confirm zero loop invocations triggered by the output.
8. Save redacted log metadata and screenshots as evidence.

**Phase gate:** Accurate output, zero security gaps or loops.

### Phase D — Negative Tests

| Test Case | Safe Execution | Expected Result |
| --- | --- | --- |
| `.txt` file | Upload `incoming/demo.txt` | Rule does not fire |
| `.csv` under output prefix | Upload `processed/demo.csv` | Does not fire |
| Wrong bucket | Upload to another authorized test bucket | Does not fire |
| CSV missing `amount` | Upload `incoming/invalid.csv` | Validation fails; retry/DLQ per config |
| Duplicate row ID | Test file with duplicate ID | Produces no invalid output |
| Oversized file | Synthetic file > 2 MiB in lab | Rejected by code |
| Duplicate event | Run Test Function twice with same CloudEvent | Same output key; no doubled business effect |
| Multipart complete | Authorized multipart SDK test upload | Triggers properly on `CompleteMultipartUpload` |
| Network/permission error | Isolated lab environment; never break shared prod roles | Error logged and alerted |
| Backlog | Rate-limited burst within guardrails | Zero dropped events; stays within quotas |

Never deliberately break shared RAM roles or registries just to run negative tests. Use mocks or isolated labs for network/permission errors.

### Phase E — Resilience

1. Resend the same CloudEvent and compare outputs.
2. Observe total invocations and repeated PUT counts.
3. Upload an invalid CSV and observe retry/DLQ state.
4. Fix the error or upload a corrected file under a **new key** and reprocess.
5. Check output `schemaVersion` and `sourceSha256`.
6. Simulate a 50–100 file burst within lab budget and measure p95 duration.
7. Confirm concurrency and timeouts remain within guardrails.
8. Report race/idempotency gaps and hardening plans.

### Phase F — Cost and Cleanup

1. Inspect usage/billing across OSS, EventBridge, FC, and SLS/DLQ.
2. Estimate cost per valid processed file.
3. Define TTLs for inputs, outputs, and logs per policy.
4. Export evidence free of sensitive data.
5. Disable triggers/rules before cleanup if needed to avoid stray invocations.
6. Delete **only** team-created lab resources after owner confirmation.
7. Verify unneeded lab resources stop accruing fees.

## 29. Acceptance Report Template

~~~yaml
capstone:
  title: OSS-EventBridge-FC file pipeline
  service: CLOUD_PROVIDERS_ALIBABA
  environment: lab
  region: ap-southeast-1
  inputPrefix: incoming/
  outputPrefix: processed/v1/
  pipelineVersion: v1
  targets:
    maxInputMiB: 2
    maxRows: 10000
    preventTriggerLoop: true
    noStaticAccessKeys: true
    eventIdempotency: final-state-deterministic
    invalidEventsTracked: true
  validation:
    validCsvSummary: PENDING
    prefixSuffixFilter: PENDING
    retryAndDlq: PENDING
    duplicateDelivery: PENDING
    ramLeastPrivilege: PENDING
    monitoring: PENDING
    costReview: PENDING
  measured:
    uploads: null
    successfulOutputs: null
    failedEvents: null
    p95ProcessingMs: null
    averageCostPerFile: null
  notes: "Prompt template, NOT actual cloud run results"
  owner: capstone-team
  decision: NOT_YET_VERIFIED
~~~

Switch `decision` to `PASS` only after tests run with verified evidence. **Never enter fake numbers** under `measured` to simulate deployment.

## 30. Capstone Grading Rubric

| Criterion | Weight | Full Marks Criteria |
| --- | ---: | --- |
| Architecture and event flow | 15% | Accurate explanation of OSS/EventBridge/FC, serving/data paths, anti-loop |
| OSS + EventBridge setup | 15% | Exact bucket/prefix/suffix/type filters; no duplicate rules |
| Function and data processing | 20% | Valid parser/Decimal/schema/size guards; deterministic output |
| RAM/OSS security | 15% | No static keys, private bucket, scoped execution role |
| Idempotency, retries, DLQ | 15% | Duplicate and failure tests; distinguishes permanent vs. transient errors |
| Observability and triage | 10% | Event tracing, FC logs, SLIs, and runbook |
| Cost and operations | 5% | Cost drivers, budget, concurrency, retention |
| Report / evidence | 5% | Real test records, gaps, clear PASS/FAIL criteria |

**Total: 100%.** Basic functionality earns partial credit, while high marks require security, replayability, and reliability evidence. Critical failures—unnecessary public buckets, static root AccessKeys, or uncontrolled trigger loops—block passing regardless of parser output accuracy.

## 31. Self-Check Questions

1. Does EventBridge pass the entire CSV file or only event metadata?
2. Why must separate `incoming/` and `processed/` prefixes be used?
3. How does a native OSS trigger differ from an EventBridge-based OSS trigger?
4. Which CloudEvents fields assist with tracing?
5. Why shouldn't you subscribe to `InitiateMultipartUpload` when processing only completed files?
6. For multipart uploads, which event type signals completion?
7. Why doesn't enabling a trigger guarantee events reach FC within the exact same millisecond?
8. When FC writes outputs into the same bucket, what prevents an infinite loop?
9. Why is event ID alone insufficient as a business idempotency key?
10. Does ETag always equal the MD5 of the entire object?
11. When an object key is overwritten between HEAD and GET, how does `If-Match` help?
12. If a stale event arrives after an overwrite, what risks remain?
13. Why is immutable input key naming an important design principle?
14. Where does Python 3.12 FC obtain temporary STS credentials per official docs?
15. How does EventBridge invocation permission differ from function OSS read permission?
16. Why shouldn't you grant `oss:*` to the function?
17. Why is `Decimal` better than `float` when summing currency?
18. Which risks does the 2 MiB limit in sample code mitigate, and which remain unsolved?
19. If an async invocation is acknowledged yet execution fails later, which logs/queues must you check?
20. Does a DLQ automatically store the full CSV body for restoration?
21. Why is endlessly retrying a CSV missing a column pointless?
22. What costs can processing the same valid file twice incur?
23. If sending emails from outputs, what extra mechanism prevents duplicate emails?
24. Why should raw CSV contents never be printed into SLS logs?
25. If output counts drop while OSS upload counts keep rising, which layers should you inspect?
26. What cost problems can storing one million tiny objects cause?
27. How should Spring Boot respond to uploads when the pipeline runs asynchronously?
28. Why is schema versioning needed when upgrading processing logic?
29. When should you use an intermediate queue or ETL engine instead of reading entire files in FC?
30. What minimum evidence proves the capstone is complete?

## 32. Extending the Project After Completion

### 32.1. Splitting into Two Functions

- Function 1: metadata validation and antivirus/safe-content scanning via approved tooling.
- Function 2: aggregation/transformation and output writing.
- Coordinate via EventBridge rules or queues to avoid overloading the pipeline.

### 32.2. Persisting State in a Database

Add Tablestore/RDS metadata:

~~~text
upload_id
tenant_id
object_key
object_generation
processor_version
status
result_object_key
attempt_count
created_at
updated_at
~~~

Design atomic claims and conditional updates to prevent duplicate side effects—a harder problem than saving deterministic JSON alone.

### 32.3. Image or PDF Transformations

Swap the CSV parser for thumbnail generation, PDF metadata extraction, or virus scanning while managing memory, timeouts, malicious-file handling, and sandboxing. Never run untrusted file parsers with broad privileges.

### 32.4. GitOps / ROS / Terraform

Manage OSS buckets, RAM roles, FC functions, EventBridge rules, SLS, and alerts via IaC. Pick one source of truth for triggers to avoid creating duplicate rules on redeploys.

### 32.5. Batch Replay

Use object inventories + job queues rather than firing millions of `Test Function` calls at once. Implement checkpoints, rate limiting, processing manifests, and deduplication state.

## 33. Operational Handover Checklist

| Area | Required Evidence |
| --- | --- |
| Architecture | OSS → EventBridge → FC → OSS diagram |
| Region | Verified OSS, EventBridge, and FC support |
| Bucket | Private, naming/retention, input/output prefixes |
| Event rules | Exact type/prefix/suffix, no duplicates |
| Function | Correct handler/runtime/dependencies/env |
| RAM | Execution role scoped to Get/Put only |
| Temporary credentials | Zero static AccessKeys |
| Input validation | Schema, bytes, rows, currency, key checks |
| Idempotency | Duplicate and stale event tests |
| Anti-loop | `processed/` does not trigger rule |
| Retry/DLQ | Failures detected with a reprocessing path |
| Observability | Event tracing, FC logs, alerts |
| Cost | Storage/operations/compute/logs and budget |
| CI/CD | Tests, release version/alias, rollback |
| Security | No PII/secrets in logs or public outputs |
| Operations | Runbook, owner, processing RTO/SLO |
| Evidence | Measured test report and redacted video/screenshots |
| Cleanup | Safe lab resource teardown plan |

## 34. Conclusion

The **"Building a File Processing Pipeline with OSS, EventBridge, and Function Compute"** capstone connects three core pillars of event-driven architecture on Alibaba Cloud:

- **OSS** as both file repository and event source.
- **EventBridge** routing matching uploads to targets via event patterns.
- **Function Compute** executing on-demand processing and generating retrievable artifacts.

A quality pipeline goes beyond producing correct JSON outputs: it must **filter events cleanly, prevent loops, protect credentials and data, tolerate duplicates and retries, handle errors gracefully, observe latency, and control costs**.

After completing the lab, learners must deliver the architecture, handler code, rule/trigger configs, test cases, real results, runbooks, and a cost report—building a foundation for image processing, document pipelines, batch ETL, or secure serverless Spring Boot integration.

## References

1. [Alibaba Cloud EventBridge — OSS events](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events): event types, schemas, and supported regions.
2. [Alibaba Cloud Function Compute — Configure EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger): prefix/suffix filters, CloudEvents, anti-looping.
3. [Alibaba Cloud Function Compute — Overview of cloud product event triggers](https://www.alibabacloud.com/help/en/functioncompute/cloud-product-event-triggers-overview): cloud event triggers and EventBridge.
4. [Alibaba Cloud EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): Function Compute and other targets.
5. [Alibaba Cloud EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): creating filter and routing rules.
6. [Alibaba Cloud EventBridge — Route events to Function Compute](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-function-compute): Object/ObjectList, sync/async invocation, and transformation.
7. [Alibaba Cloud EventBridge — Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): delivery retries and DLQs.
8. [Alibaba Cloud Function Compute — Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function): runtimes, roles, configuration.
9. [Alibaba Cloud Function Compute — Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1): handler signatures and Python 3.12 temporary credentials.
10. [Alibaba Cloud Function Compute — Context](https://www.alibabacloud.com/help/en/functioncompute/contexts): request IDs and runtime differences.
11. [Alibaba Cloud Function Compute — Process OSS upload events](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events): end-to-end example.
12. [Alibaba Cloud Function Compute — Grant event source permissions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1): invocation authorization.
13. [Alibaba Cloud Function Compute — Async invocation overview](https://www.alibabacloud.com/help/en/functioncompute/async-invocation-overview): retries, results, and async execution considerations.
14. [Alibaba Cloud OSS — API reference](https://www.alibabacloud.com/help/en/oss/developer-reference/api-overview): object lifecycle, `GetObject`, `PutObject`, and `HEAD`.
15. [Alibaba Cloud OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints): internal endpoints by region.
16. [Alibaba Cloud RAM — Overview](https://www.alibabacloud.com/help/en/ram/product-overview/what-is-ram): scoped roles/policies and least privilege.
17. [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): storing and analyzing logs.
18. [CloudEvents Specification](https://github.com/cloudevents/spec): `source`/`type`/`id`/`data` concepts and event envelopes.
