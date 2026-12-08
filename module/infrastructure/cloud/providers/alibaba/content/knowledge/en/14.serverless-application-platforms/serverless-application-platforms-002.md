# HTTP, OSS, and Time Triggers for Function Compute on Alibaba Cloud

In a cloud application, not every job needs an always-on server. An API may need to respond to **HTTP requests**, image files uploaded to **Object Storage Service (OSS)** need thumbnails generated, and a revenue report only needs to run daily at 02:00. **Alibaba Cloud Function Compute (FC) 3.0** supports **triggers** that invoke functions on HTTP requests, service events, or recurring schedules; the execution infrastructure is provisioned serverlessly.

This lesson is in the **Serverless and Application Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners connect FC with Spring Boot APIs, ECS, ACK, RAM, OSS, RDS, event queues, operations, security, and cost control. The focus is on **choosing the right trigger for business logic, understanding payloads, granting least-privilege permissions, preventing duplicate processing, and measuring behavior under load**.

> **Scope:** Function Compute 3.0 with HTTP, OSS, and Time triggers per Alibaba Cloud documentation published through November 2026. Bucket/function names, endpoints, tokens, prices, and timestamps in examples are learning assumptions. Verify actual regions, runtimes, versions, quotas, and billing before production.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the **event source → trigger → function → downstream service** flow and distinguish invoke permissions from the execution role.
2. Create an **HTTP trigger** with GET/POST, suitable authentication, and understand **FC 3.0 built-in runtime** request/response mapping.
3. Compare **event functions** with **web functions/custom runtimes** when receiving HTTP.
4. Create a **native OSS trigger** by event type, prefix, and suffix; parse OSSEvents; and prevent self-triggering loops when writing outputs to OSS.
5. Distinguish **native OSS** from **EventBridge-based OSS triggers** across regions, rule counts, prefixes/suffixes, and CloudEvents.
6. Configure a **Time trigger** by interval/cron/CRON_TZ and convert between UTC and Vietnam time.
7. Design appropriate **retries, idempotency, DLQ/failure destinations, concurrency limits, logs, and alerts**.
8. Practice all three triggers on lab resources and plan operational cost measurement.

## 2. What Is a Trigger?

A **Function** holds code, runtime, memory/vCPU, timeout, execution role, VPC, logs, and concurrency settings. A **Trigger** defines the event source and conditions for FC to invoke the function. One function can have multiple triggers, though the handler must recognize each payload; in production it is usually simpler to split functions by responsibility.

~~~mermaid
flowchart TD
  H["HTTP Client / Webhook"] --> HT["HTTP Trigger"]
  O["OSS ObjectCreated"] --> OT["Native OSS / EventBridge OSS"]
  S["Time schedule UTC / CRON_TZ"] --> TT["Time Trigger"]
  HT --> F["FC 3.0 runtime"]
  OT --> F
  TT --> F
  ROLE["Execution RAM Role"] -. "Temporary STS credentials" .-> F
  F --> DATA["OSS / RDS / MQ"]
  F --> LOG["SLS + CloudMonitor"]
~~~

A trigger **is not a permanently running polling process**. The source service or scheduler calls FC when an event matches. Function instances may be reused across invocations, but global variables or temporary filesystems **are not durable state storage**.

### 2.1 Entities to Distinguish

| Entity | Role | Example |
| --- | --- | --- |
| Function | Code and runtime invoked | orders-thumbnail |
| Trigger | Activation rule | HTTP POST, OSS PutObject, cron |
| Trigger permission/role | Allows **event source** to call function | AliyunOSSEventNotificationRole |
| Function execution role | Allows **function code** to use cloud resources | Read prefix source/, write prefix processed/ |
| Function version/alias | Selects execution version | alias prod |
| Synchronous invocation | Caller waits for result | HTTP API |
| Asynchronous invocation | Request queued for async processing | File processing job |
| Logs/metrics | Tracks invocations and errors | Request ID, SLS, CloudMonitor |

**Granting OSS permission to invoke a function does not automatically grant the code permission to read objects.** The execution role needs its own RAM policy; avoid long-lived Alibaba Cloud AccessKeys in environment variables or source code.

### 2.2 Synchronous vs. Asynchronous

| Criterion | Sync | Async |
| --- | --- | --- |
| Response to caller | Waits for function to finish, then receives response | Only confirms acceptance, not business completion |
| On handler error | No automatic FC sync retry; caller decides retry | Retried per config/error; can use failure destination |
| Observability | HTTP status, request ID, response time | Async invocation metrics, task status, queue age, retries |
| Best suited for | Validation APIs and fast responses | Image/video transforms, event processing |
| Risk | Client timeouts and retries causing duplicates | At-least-once/duplicate processing without idempotency |

The **Asynchronous invocation** doc updated 2026-10-29 describes handler errors typically retrying up to **3 times by default**, depending on config and error type; throttling errors use a different backoff mechanism. **Do not apply this rule by default to every native trigger or every event**: verify the specific invocation mode and error policy.

## 3. Choosing Triggers by Business Requirement

| Requirement | Trigger | Main constraints |
| --- | --- | --- |
| REST API / webhook | **HTTP** | Authentication, authorization, methods, latency |
| Accept request then return task ID | **HTTP async** or HTTP → MQ | Status 202 does not prove processing finished |
| Upload image/video to OSS | **OSS ObjectCreated** | Filters, output prefix, loop prevention, idempotency |
| Multi-region/multi-rule OSS events | **EventBridge OSS** | Event shape, cross-region routing, retries |
| Daily report | **Time trigger cron** | Timezone, duplicate runs, schedule and data alignment |
| Scan backlog every 15 minutes | **Time interval** | Overlaps, deadlines, partial progress |
| Multi-step/compensation | Combine trigger with **MQ/CloudFlow** | Orchestration and business transactions |

~~~mermaid
flowchart LR
  C["Partner webhook"] --> H["HTTP Trigger"] --> API["FC webhook"] --> MQ["MQ"]
  U["Upload input/a.jpg"] --> OSS["OSS Trigger"] --> IMG["FC thumbnail"] --> OUT["OSS output/a-small.jpg"]
  T["02:00 daily"] --> TIME["Time Trigger"] --> REP["FC reporting"] --> DB["RDS"]
~~~

Do not cram all three flows into one huge handler just because FC lets you attach multiple triggers. Each flow has **different payloads, authentication, SLAs, and retry semantics**.

## 4. Preparing Function Compute 3.0

### 4.1 Prerequisites and Initial Setup

1. Account with FC activated; select a region, e.g., **ap-southeast-1** (Singapore).
2. Create an operations/CI RAM role with needed FC permissions; separate deploy role from **function execution role**.
3. Choose a supported runtime such as Python built-in/event runtime, Node.js, or web/custom runtime.
4. Define **handler**, code package, memory/vCPU, timeout, and concurrency; measure rather than guessing.
5. If calling RDS inside a private VPC, configure VPC/vSwitch/security group, DNS, and suitable network egress.
6. Enable **Simple Log Service (SLS)** and CloudMonitor; configure log retention, alerts, cost tags, and budgets.
7. Create a private OSS bucket or supporting services **only if the lab requires them**, to avoid unwanted charges.

### 4.2 Event Function and Web Function

| Execution model | How HTTP is received | Suitable for |
| --- | --- | --- |
| FC 3.0 **built-in event runtime** | HTTP request mapped to JSON **event** passed to handler | Small APIs, webhook handlers, event processors |
| **Custom runtime/web function** | Runs a web server receiving requests per FC runtime contract | Flask/FastAPI/Express/Spring Boot or custom frameworks |
| **Custom container** | Runs web server/process in container per FC config | Custom images, native dependencies, or custom runtimes |

**Do not drop an event handler directly in place of a custom runtime web server.** **FC 3.0 built-in runtime** HTTP triggers have different mappings than FC 2.0, while custom runtimes/custom containers use their corresponding web protocols.

### 4.3 Creating a Function and Trigger from the Console

Go to **Function Compute → Functions → Create Function**, choose runtime, code/handler, and configure resources, execution role, networking, and logs. Deploy the function, then open **Function Details → Trigger → Create Trigger**. Each trigger should target a tested **version or alias** rather than carelessly pointing to LATEST in production. Per trigger management docs updated 09/2026, a function supports **up to 10 triggers**, though source-specific limits may also apply.

## 5. HTTP Trigger: Calling Functions via HTTP(S)

An HTTP trigger provides a **function URL** to accept GET/POST/PUT/DELETE or enabled methods. This fits when an app needs synchronous responses, or wants to push requests into async processing and return a task ID.

### 5.1 Configuring an HTTP Trigger

Under **Function Details → Trigger → Create Trigger → HTTP Trigger**:

| Field | Recommendation | Meaning |
| --- | --- | --- |
| Name | orders-http | Distinguishes trigger in audits |
| Version / Alias | Tested prod | Avoids accidentally exposing untested LATEST |
| Request Methods | GET and POST if sufficient | Do not open all methods unnecessarily |
| Authentication | Signature / JWT / Bearer | Blocks invalid callers |
| Disable Internet URL | Enable if not using public default endpoint | **Does not auto-block custom domains** |
| Domain/TLS | HTTPS and managed custom domain | Stable hostname, browser/API behavior |

**No Authentication** means anyone reaching the endpoint can invoke it if the network allows. For invoice/order APIs, enforce auth at the trigger or gateway/function and verify **business authorization**, rate limits, and payload limits.

Per 09/2026 docs, **Disable Internet URL** blocks access via the public default URL, but **custom domain access is not automatically disabled**. FC may rotate VIPs, so never hardcode IP addresses.

### 5.2 Authentication Methods

| Mechanism | Suitable for | What must be checked |
| --- | --- | --- |
| **Signature Authentication** | Backends using Alibaba Cloud SDK/STS | Signing timestamp, headers, secret protection |
| **JWT Authentication** | Clients/identity providers issuing JWTs | Issuer, audience, expiry, signature, scopes |
| **Bearer Authentication** | Callers with issued tokens | TTL, rotation, secure token storage |
| **No Authentication** | Truly public endpoints | Implement business auth/WAF/rate limiting yourself |

For signatures, prefer **temporary STS credentials** over long-lived AccessKeys. JWT/Bearer authenticates the caller, but **does not replace checking whether a user is authorized to view a specific order**.

### 5.3 FC 3.0 Built-In Runtime HTTP Event

A POST is converted into a JSON payload (simplified):

~~~json
{
  "version": "v1",
  "rawPath": "/orders/validate",
  "body": "{\"orderId\":\"o-123\"}",
  "isBase64Encoded": false,
  "headers": {
    "Content-Type": "application/json"
  },
  "queryParameters": {},
  "requestContext": {
    "requestId": "demo-request-id",
    "http": {
      "method": "POST",
      "path": "/orders/validate"
    }
  }
}
~~~

This is an **illustrative subset**. The **rawPath** field may be URL-encoded; **requestContext.http.path** is the decoded path; binary bodies may be Base64-encoded with **isBase64Encoded=true**. Do not assume the body is always valid JSON or that all headers are always present.

### 5.4 Python Built-In Event Function Handler

~~~python
# index.py — configure handler=index.handler for FC built-in runtime
import base64
import json
import logging

logger = logging.getLogger(__name__)

def http_response(status, payload):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "isBase64Encoded": False,
        "body": json.dumps(payload, ensure_ascii=False)
    }

def handler(event, context):
    try:
        req = json.loads(event) if isinstance(event, (str, bytes)) else event
        http = req.get("requestContext", {}).get("http", {})
        method = http.get("method")
        path = http.get("path")

        if method == "GET" and path == "/health":
            return http_response(200, {"ok": True})
        if method != "POST" or path != "/orders/validate":
            return http_response(404, {"error": "not_found"})

        raw = req.get("body") or ""
        if req.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        data = json.loads(raw)
        order_id = data.get("orderId")
        if not isinstance(order_id, str) or not order_id.startswith("o-"):
            return http_response(400, {"error": "invalid_order_id"})

        # Format illustration only: production must verify caller identity,
        # permission on orderId, idempotency, and full schema validation.
        logger.info("request_validated")
        return http_response(200, {"accepted": True, "orderId": order_id})
    except (ValueError, TypeError, KeyError):
        return http_response(400, {"error": "invalid_request"})
~~~

The snippet above **is not a complete production ordering API**. You need auth/authz, schema validation, request size limits, replay protection, database transaction design, and PII redaction in logs. The handler returns **statusCode, headers, body** for FC to map to an HTTP response; uncaught errors via the function URL can return **502**, so use **X-Fc-Request-Id** to trace logs.

### 5.5 Synchronous and Asynchronous HTTP

HTTP triggers are **sync** by default. If the function supports async invocation, send header **X-Fc-Invocation-Type: Async**:

~~~bash
# Only call lab function URLs you are authorized to access.
# Replace FUNCTION_URL with real endpoint; sample commands omit auth headers.
curl -i -X POST "<FUNCTION_URL>/orders/validate" \
  -H "Content-Type: application/json" \
  -d '{"orderId":"o-123"}'

curl -i -X POST "<FUNCTION_URL>/orders/validate" \
  -H "X-Fc-Invocation-Type: Async" \
  -H "Content-Type: application/json" \
  -d '{"orderId":"o-123"}'
~~~

With async, HTTP **202** only indicates **the request was accepted for async processing**; it **does not prove the task succeeded**—you must track async task/result destinations, error metrics, and business task IDs. If the trigger requires JWT/Bearer/Signature, include valid credentials for that scheme; do not use sample commands to bypass auth. Failed synchronous handlers are not retried automatically by FC; the client must choose an appropriate retry and idempotency policy.

### 5.6 FC-Specific HTTP Notes

- **Content-Disposition** on the default function URL can cause browsers to download the response as a file; use a custom domain when rendering web content.
- CORS only governs cross-origin browser behavior; it does not authenticate callers.
- Headers starting with **X-Fc-** and certain system headers are managed by FC and should not be overridden.
- There is no zero cold-start guarantee; measure **p95/p99**, especially with JVM/Spring Boot or large images.
- For partner webhooks, verify signature/nonce/timestamp per the partner's protocol and **record an idempotency key before side effects**.

## 6. OSS Trigger: Running Functions When Objects Change

An **OSS trigger** uses bucket events to invoke FC. For example, when a client uploads an image to **source/**, a function validates the input, generates a thumbnail, and saves the new image to **processed/**. For private data, the bucket can stay **private with Block Public Access ON**, without enabling anonymous access.

~~~mermaid
sequenceDiagram
  actor User
  participant OSS as Private OSS bucket
  participant TR as OSS native trigger
  participant FC as FC thumbnail function
  participant DB as Metadata store
  User->>OSS: Signed PutObject source/a.jpg
  OSS->>TR: ObjectCreated:PutObject if rule matches
  TR->>FC: Invoke with OSSEvents
  FC->>OSS: GetObject source/a.jpg (execution role)
  FC->>FC: Validate and resize
  FC->>OSS: PutObject processed/a-thumb.jpg
  FC->>DB: Atomic mark processed
  Note over OSS,TR: processed/ does not match source/ filter
~~~

### 6.1 Common OSS Event Types

| Event | When emitted | Notes |
| --- | --- | --- |
| **oss:ObjectCreated:PutObject** | Uploaded via PutObject | Suitable for standard SDK object uploads |
| **oss:ObjectCreated:PostObject** | Uploaded via HTML form | Needed if browser uses form POST |
| **oss:ObjectCreated:CompleteMultipartUpload** | Parts of large file finished assembling | Process only when object is complete |
| **oss:ObjectCreated:CopyObject** | Object copied | Can trigger when pipelines copy files |
| **oss:ObjectRemoved:DeleteObject** | Object deleted | Delete/update corresponding metadata or index |
| **oss:ObjectCreated:*** | Group of object-creation operations | Broad coverage; distinguish each API's semantics |

Do not listen only to **PutObject** if the SDK uses **multipart upload**; many large files emit their final event only on **CompleteMultipartUpload**. Conversely, do not treat **UploadPart** events as indicating the object is ready for processing.

### 6.2 Configuring a Native OSS Trigger in the Console

1. Create an **event function** with a handler like index.handler in **ap-southeast-1**.
2. Create a private lab OSS bucket **in the same region**, e.g., orders-media-lab (illustrative name only; replace with a real bucket name).
3. Go to **Function Details → Trigger → Create Trigger → OSS**.
4. Select the bucket and **oss:ObjectCreated:PutObject**; add **CompleteMultipartUpload** if multipart uploads are expected.
5. Set **Object Prefix: source/** and **Object Suffix: .jpg**; do not start the prefix with **/** and do not use regex.
6. Select the appropriate function version/alias and enable the trigger; grant the event source permission to invoke the function using the documented role, e.g., **AliyunOSSEventNotificationRole**.
7. Attach a **function execution role** with only **oss:GetObject** on source/* and **oss:PutObject** on processed/*.
8. Use a simulated event to test the parser, then upload a real test file to verify end-to-end.

**Important limits:** Native OSS triggers require the bucket and function to be in the **same region**; up to **10 native triggers per bucket** per 2026 documentation. Each native trigger supports **one prefix and one suffix**, with no regex. Creating a new rule whose **event type + prefix + suffix** duplicates or overlaps an existing native trigger may be rejected.

### 6.3 Preventing Loops When a Function Writes Output

~~~text
Wrong:
  OSS upload source/a.jpg
    → function writes source/a-small.jpg
    → function receives source/a-small.jpg again
    → function writes source/a-small-small.jpg
    → ... continuously, breaking business logic and inflating costs.

Right:
  Trigger filter: source/ + .jpg
  Input:  source/a.jpg
  Output: processed/a-small.jpg
  Output does not match the trigger filter.
~~~

Use **two separate buckets** when output data has different security/retention requirements than input, or separate **non-overlapping prefixes**. In code, still **re-verify bucket/key** and reject malformed filenames. Set concurrency limits, budget alerts, object size limits, and rate limits so a loop or event burst cannot cause runaway bills.

### 6.4 Native OSSEvents: Payload and Handler

The native event has a root **events** array; each record includes **eventName, eventTime, region, oss.bucket.name, oss.object.key**, and other fields:

~~~json
{
  "events": [
    {
      "eventName": "ObjectCreated:PutObject",
      "eventSource": "acs:oss",
      "eventTime": "2026-11-29T02:00:00.000Z",
      "region": "ap-southeast-1",
      "oss": {
        "bucket": {"name": "orders-media-lab"},
        "object": {
          "key": "source/a.jpg",
          "size": 15360,
          "eTag": "example-only"
        }
      }
    }
  ]
}
~~~

This is an **abbreviated payload for learning**, not the entire JSON structure emitted by OSS. One invocation can contain multiple records; code must iterate through every record and handle partial failures.

~~~python
# index.py — native OSS parser, does NOT actually download/resize/upload
import json
import logging

log = logging.getLogger(__name__)
ALLOWED_BUCKET = "orders-media-lab"
SOURCE_PREFIX = "source/"

def handler(event, context):
    payload = json.loads(event) if isinstance(event, (str, bytes)) else event
    records = payload.get("events")
    if not isinstance(records, list) or not records:
        raise ValueError("Missing native OSS events array")

    accepted = 0
    for rec in records:
        oss = rec.get("oss") or {}
        bucket = (oss.get("bucket") or {}).get("name")
        key = (oss.get("object") or {}).get("key")
        event_name = rec.get("eventName")

        if bucket != ALLOWED_BUCKET:
            raise ValueError("Unexpected bucket")
        if not isinstance(key, str) or not key.startswith(SOURCE_PREFIX):
            log.warning("Skipping object outside source prefix")
            continue
        if not key.lower().endswith((".jpg", ".jpeg")):
            continue
        if event_name not in ("ObjectCreated:PutObject",
                              "ObjectCreated:CompleteMultipartUpload"):
            continue

        # Production: normalize/decode key per OSS event specification,
        # use function role STS to read object, validate file and size,
        # claim idempotency atomically, write output under processed/,
        # commit success; raise on recoverable errors for retry.
        log.info("eligible event in permitted bucket")
        accepted += 1

    return {"acceptedRecords": accepted}
~~~

The code above only distinguishes **event structure and filtering**. It lacks malicious file scanning, OSS SDK/credential calls, atomic idempotency claims, and full partial-batch error handling. Production code must handle URL-encoded keys per the event spec and **must not assume eTag is always an MD5 hash or unique business key**.

### 6.5 Idempotency for Object Processing

An event may arrive again on retry or from multiple sources. Build an **idempotency key** based on the identity of the object being processed, for example:

~~~text
jobKey = hash(bucketName, objectKey, versionId or stable content identifier, operation)

Business state:
  UNSEEN → PROCESSING → SUCCEEDED
             |
             └── timeout/recoverable failure → retryable
~~~

- Use a **unique constraint/conditional write/atomic claim** in the database so only one worker owns the job.
- Handle stuck claims if a worker crashes: lease/expiry, ownership token, and bounded retries.
- If output was written to OSS before the DB committed, retries must **check existing output** or use deterministic output names and idempotent operations.
- Do not use a global variable inside a function instance as a lock: FC can run many independent instances.
- If input objects can be overwritten at the same key, use versioning/true version identifiers to prevent stale events from processing newer content.

## 7. Native OSS vs. EventBridge-Based OSS Trigger

**EventBridge** supports routing OSS events before invoking FC. Compared to native triggers, this path expands filtering and cross-region capabilities, while adding configuration components, billing, and failure semantics.

| Criterion | Native OSS trigger | EventBridge OSS trigger |
| --- | --- | --- |
| Region | **Bucket and function in same region** | Supports cross-region routing via EventBridge |
| Prefix/suffix | One value of each type | **Multiple prefixes/suffixes** |
| Regular expressions | No | No |
| Trigger limit | Up to **10 native/bucket** | Can exceed native limit; subject to EventBridge quotas |
| Rule overlap | Duplicate/overlapping event + prefix + suffix checked | Multiple event rules may match; duplicates must be controlled |
| Payload | **OSSEvents** root events | Selectable **CloudEvents** or **RawData** |
| Invocation mode | Per native integration config | Supports sync/async in EventBridge trigger config |
| Retry/DLQ | Per invocation mechanism and event source | Has advanced trigger settings and EventBridge policies |
| Cost | OSS requests + FC + logs/network | May add EventBridge usage and related destinations/queues |

### 7.1 Configuring EventBridge-Based OSS

1. Activate **EventBridge** and grant required roles/service-linked permissions.
2. Go to **FC → Functions → Function Details → Trigger → Create Trigger** and select the **EventBridge-based** OSS trigger.
3. Choose the bucket, **one or more** prefixes/suffixes, and OSS event types.
4. Choose **CloudEvents or RawData** push format matching the handler's parser.
5. Choose sync/async and configure retry/dead-letter/failure routing as supported by the trigger.
6. Test with sample events and real OSS events; inspect logs and event bus metrics.

**CloudEvents does not match native OSSEvents.** Switching a function from native to EventBridge without updating the handler commonly causes root `events` parsing failures. An EventBridge trigger may take a short interval after creation before receiving events (documentation notes about 30 seconds); do not rely on this delay as an SLA.

### 7.2 CloudEvents Example (Abbreviated)

~~~json
{
  "specversion": "1.0",
  "id": "demo-event-id",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "time": "2026-11-29T02:00:00Z",
  "data": {
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "orders-media-lab"},
      "object": {"key": "source/a.jpg"}
    }
  }
}
~~~

EventBridge includes additional metadata such as **subject, aliyunaccountid, region** depending on configuration; **RawData** strips the CloudEvents metadata wrapper depending on the selected mode. Production handlers must inspect the **actual schema from Test Function** for the exact trigger in use, validate **source/type/bucket**, and guard against duplicates.

### 7.3 One Event Triggering Multiple Jobs?

If a single ObjectCreated event must simultaneously generate thumbnails, scan for viruses, and update a search index:

- Use **EventBridge rules** to fan out to different functions.
- Or have one function receive the event and publish a message to MQ for independent consumers.
- Separate responsibilities, permissions, and retries: a thumbnail failure should not force virus scanning to re-run.
- Do not create multiple native OSS triggers with identical rules and rely on unguaranteed processing order.

## 8. Time Trigger: Running Functions Periodically

A **Time trigger** invokes a function at a specific time or interval without an HTTP client or OSS upload. Typical use cases: nightly report aggregation, cleaning expired data, checking contract statuses, refreshing caches, and sending periodic notifications.

### 8.1 Three Schedule Types

| Type | Example | When to use |
| --- | --- | --- |
| **Interval** | Every 15 minutes | Small backlog polling / periodic data sync |
| **Select Custom Time** | Daily at 02:00 in chosen timezone | Business schedules easy to verify in UI |
| **Custom Cron** | FC 6-field cron and timezone | Complex schedules/exact times |

**FC cron is not necessarily identical to 5-field Linux cron.** FC documentation uses **six fields**, for example **0 0 4 * * *** to run at 04:00 UTC every day:

~~~text
0    0    4    *    *    *
sec  min  hour day  mon  weekday

# 02:00 Vietnam time (UTC+7) = 19:00 UTC the previous day.
0 0 19 * * *

# Illustrative named timezone, if region supports CRON_TZ syntax:
CRON_TZ=Asia/Ho_Chi_Minh 0 0 2 * * *

# Every 15 minutes can use Interval=15 minutes in console,
# or @every 15m syntax if supported by the API/trigger mode in use.
~~~

**Vietnam time milestone:** 02:00 on November 30 in HCMC corresponds to **19:00 UTC on November 29**. Because UTC cron evaluates against UTC dates, verify schedules via **actual runs** or a cron validator, especially for first-of-month or end-of-month expressions.

Per **Time triggers** documentation updated 2026-03-19, cron runs in **UTC by default**, while **CRON_TZ** allows selecting a timezone when supported by the corresponding configuration. In timezones with **DST**, a local timestamp can repeat or be skipped during clock transitions; schedule away from transition windows. **Asia/Ho_Chi_Minh** currently has no DST, though you should still log UTC triggerTime for auditing.

### 8.2 Configuring a Time Trigger in the Console

1. Select **Functions → reporting function → Trigger → Create Trigger → Time Trigger**.
2. Set name **daily-report** and choose a tested version/alias.
3. Choose **Interval, Custom Time**, or **Custom Settings/Cron Expression**.
4. Set the timezone explicitly; for a 02:00 Vietnam time report, avoid accidentally setting 02:00 UTC which fires at **09:00 Vietnam time**.
5. Set a concise **Trigger Message**, such as job name or reporting period. Payload limit per docs is **128 KB**; never include passwords/AccessKeys.
6. Create the trigger, check **next execution** if shown by the UI, run Test Function with a sample event, and monitor the actual trigger firing.

### 8.3 Timer Event Format

A Time trigger passes JSON with fields **triggerTime, triggerName, payload**:

~~~json
{
  "triggerTime": "2026-11-29T19:00:00Z",
  "triggerName": "daily-report",
  "payload": "{\"job\":\"orders-daily-report\",\"version\":\"v1\"}"
}
~~~

**payload is a string entered by the trigger creator**, which may contain a JSON-serialized string. If using JSON inside payload, parse it a second time; never assume payload is always an object. TriggerTime is when the scheduler fired, **not automatically equal to business_date** when aggregating by timezone.

### 8.4 Python Handler Validating Schedule (Lab)

~~~python
# index.py — Python built-in Event Function
import json
import logging
from datetime import datetime, timezone

log = logging.getLogger(__name__)

def handler(event, context):
    evt = json.loads(event) if isinstance(event, (str, bytes)) else event
    trigger_name = evt.get("triggerName")
    trigger_time = evt.get("triggerTime")
    raw_payload = evt.get("payload", "")
    if trigger_name != "daily-report":
        raise ValueError("Unexpected timer trigger")
    if not isinstance(trigger_time, str):
        raise ValueError("Missing triggerTime")

    params = json.loads(raw_payload) if raw_payload else {}
    if params.get("job") != "orders-daily-report":
        raise ValueError("Unexpected job type")

    # Production: compute business_date in Asia/Ho_Chi_Minh,
    # atomic claim (job_name, business_date), run read-only query,
    # write report to OSS, and commit success status.
    log.info("daily report scheduled at %s", trigger_time)
    return {"accepted": True, "triggerTime": trigger_time}
~~~

This snippet only parses/validates and **does not aggregate RDS data yet**; it requires roles, connection/timeouts, retry/idempotency, and business_date calculation. If the timer uses a non-JSON trigger message, adjust the parser accordingly. Do not log the entire payload if it contains sensitive data.

### 8.5 Overlapping Runs: A Cron Does Not Guarantee Exclusive Execution

Suppose a job runs for **20 minutes** while the trigger fires every **15 minutes**; the second invocation can start before the first completes. Solutions:

- Choose an interval larger than max processing duration when possible.
- Use a **distributed lock** in RDS/Redis/Tablestore with a lease, fencing token, and expiry checks.
- Use a **unique key on job_name + business_date/time_window** so retries do not generate duplicate reports.
- If the workload is too long, have the timer only **enqueue the job** into MQ/CloudFlow or an async task rather than running all logic in one invocation.
- If a job runs late, have a **catch-up/backfill** strategy rather than assuming the scheduler will replay all missed periods.

~~~text
Trigger: every 15 minutes
Job A starts 01:00, finishes 01:20
Job B starts 01:15 → 5-minute overlap

Do not use a global variable locked=True in the function:
FC can spin up multiple concurrent runtime instances.
Use a datastore/lock service with atomic operations.
~~~

## 9. Permissions and Security Across All Three Triggers

Serverless reduces responsibility for **managing the OS and underlying compute**, but does not reduce responsibility for **IAM, data, networking, and application authentication**. A function granted OSS FullAccess with an HTTP endpoint set to No Authentication is a severe risk even though the underlying server is managed.

### 9.1 Two Independent Permission Directions

~~~mermaid
flowchart LR
    SOURCE["OSS / EventBridge / HTTP Caller / Scheduler"] --> INVOKE["Trigger invokes FC"]
    INVOKE --> FUNC["FC function"]
    FUNC --> DATA["OSS / RDS / SLS / MQ"]
    GRANT["Trigger permission / service role"] -. "Allows invoke" .-> INVOKE
    EXEC["Function execution role + STS"] -. "Allows Get/Put API" .-> DATA
~~~

| Subject | Required permissions | Avoid |
| --- | --- | --- |
| OSS trigger/service role | Invoke function via supported integration | Read/delete access on entire bucket if only invoking |
| Image-processing execution role | GetObject input prefix; PutObject output prefix | OSS FullAccess, RAM AdministratorAccess |
| Reporting execution role | Read required data and PutObject on exact prefix | Permission to delete entire databases/buckets |
| HTTP backend caller | Invoke function + valid identity/auth | Root AccessKey embedded in client |
| CI/CD deployer | Deploy functions/triggers in specific project | Admin access across all cloud services |
| End user | Business permissions via API/STS/presigned URL | Secrets belonging to function role |

The **execution role** supplies temporary STS credentials via supported context/SDK mechanisms. Never hardcode AccessKeys in code packages, images, logs, config, or Dockerfiles.

### 9.2 Securing OSS and Inbound HTTP

1. Keep the OSS bucket **private** with **Block Public Access** enabled when public access is unnecessary.
2. The function only reads **source/** and writes **processed/**, and must not alter bucket ACLs.
3. Use HTTPS, authN at the HTTP trigger/gateway or function, and authZ per **user/tenant/resource**.
4. Prevent webhook replay with **timestamp + signature + nonce**, storing idempotency keys for a reasonable TTL.
5. Apply rate limiting/WAF to public HTTP endpoints; cap body size and data types.
6. Never treat **CORS** as a firewall or authorization: non-browser clients are not bound by CORS.
7. On OSS events, re-verify **object existence, version, size, MIME**, and content rather than trusting event metadata alone.
8. Encrypt data in transit/at rest as required, and configure backups/versioning and retention for critical data.

### 9.3 Network Dependencies

| Function target | What to check |
| --- | --- |
| RDS private endpoint | VPC/vSwitch/SG, route, DNS, DB auth, connection timeout |
| OSS internal endpoint | Matching region, execution role, private path if supported |
| External webhook/API | Internet/NAT egress per FC/VPC mode, TLS, allowlists |
| SLS | Log write permission, retention, no leaked secrets |
| MQ/EventBridge | Trigger/service role, queue/bus quotas, and destination policies |

**Simultaneous cold starts across hundreds of instances** can open too many RDS connections. Cap database connections, use proxies/queues/concurrency controls, and test traffic spikes. Never create unbounded connections or pools per invocation.

## 10. Retries, Idempotency, and Error Handling

**Receiving an event does not mean side effects execute only once.** With OSS/EventBridge/async, invocations can be redelivered; with HTTP, clients retry after timeouts. Handlers must be designed for **idempotent** outcomes so they do not create extra invoices, double-credit balances, or write duplicate objects.

### 10.1 Scenarios Requiring Defense

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| HTTP client times out after function commits | Client resends POST | Idempotency-Key + stored result |
| OSS event retry/duplicate | Same image processed twice | Unique key per object/version |
| Async handler throws error | FC retries multiple times | Bounded retries, backoff, failure destination |
| Concurrency quota exceeded | Backlog and latency rise | Concurrency limit, queue metrics, circuit breaker |
| Timer runs longer than interval | Two invocations for same business period | Distributed lease/lock + unique key |
| Output PutObject succeeded, DB commit failed | Retry writes duplicate | Deterministic output, conditional commit/reconciliation |

### 10.2 Sync HTTP and Idempotency Keys

**Synchronous invocations are not automatically retried by FC.** Callers should retry 429/5xx with backoff + jitter and a retry limit, while avoiding retries on 400 invalid input. For order/task creation POSTs:

~~~text
idempotency_key = tenant_id + ":" + caller_key

Atomic business state:
  IF key does not exist:
     INSERT key, status=PROCESSING
     execute business logic with proper transaction/outbox
     UPDATE key, status=SUCCEEDED, result=...
  ELSE:
     RETURN stored result/status
~~~

Do not just SELECT then INSERT non-atomically: two concurrent calls can both see the key missing. Use unique constraints/conditional writes and handle lock leases, TTLs, and mid-step failures.

### 10.3 Asynchronous Retries and Failure Destinations

Per **FC Asynchronous invocation** documentation updated **2026-10-29**:

- Handler errors typically have **3 default retries**, configurable per mode.
- Concurrency throttling has separate retry/backoff and duration rules.
- You can set a **maximum message lifetime** to avoid executing stale tasks.
- **Success/failure destinations** can send results/context to FC, EventBridge, or MQ per supported services.
- **Task Mode** lets you inspect Enqueued, Running, Succeeded, Failed, and other async task states.

Do not lump retries across **event source**, **EventBridge**, **FC async**, and **business application** into one fixed number. Document each retry layer in the runbook and intentionally test failures in the lab.

### 10.4 Poison Events, DLQs, and Replay

1. Distinguish **permanent errors** (bad schema, malicious file, unsupported format) from **transient errors** (OSS/RDS timeout).
2. For permanent errors, route to quarantine/failure handling instead of looping forever.
3. For transient errors, retry with bounded attempts, exponential backoff + jitter.
4. Once thresholds are exceeded, send to the configured **failure destination/DLQ**; fire alerts and retain minimal context.
5. Provide a controlled replay tool that causes no extra side effects when reprocessing.

~~~mermaid
flowchart TD
    E["Event / Async Request"] --> V{"Validate"}
    V -->|Permanent invalid| Q["Quarantine / audit"]
    V -->|Valid| C{"Atomic idempotency claim"}
    C -->|Already done| OK["Acknowledge without side effects"]
    C -->|New| WORK["Execute / write output"]
    WORK -->|Success| DONE["Commit + metrics"]
    WORK -->|Transient error| RETRY{"Retry budget left?"}
    RETRY -->|Yes| E
    RETRY -->|No| DLQ["Failure destination + alert"]
~~~

The diagram shows **recommended application logic**; not every trigger type has an automatic DLQ. Configure callbacks/failure destinations or EventBridge/MQ according to actual capabilities.

## 11. Logging, Tracing, and Monitoring

| Layer | Metrics and logs | Purpose |
| --- | --- | --- |
| FC execution | Invocations, errors, duration p50/p95/p99 | Detect errors/latency |
| Compute | Memory/vCPU, cold starts, concurrency | Sizing and quotas |
| HTTP | 4xx/5xx, latency, request ID | Auth, validation, timeouts |
| OSS | New objects, matched events, output counts, PUT/GET | Ensure no missed events or loops |
| Timer | Scheduled counts, actual start, last successful business period | Missed and overlapping runs |
| Async | Queue age, retries, failed/expired, task status | Reliability and backlogs |
| Dependencies | RDS connections, OSS latency, MQ backlog | Avoid mistaking downstream errors for FC errors |
| Billing | CU, min/resident instances, SLS/NAT/OSS usage | True cost visibility |

### 11.1 Structured Logs

~~~json
{
  "timestamp": "2026-11-29T02:00:00Z",
  "function": "orders-thumbnail",
  "triggerType": "oss-native",
  "requestId": "example-fc-request-id",
  "eventId": "example-event-id",
  "result": "success",
  "durationMs": 381
}
~~~

Do not log full HTTP Authorization headers, STS tokens, presigned URLs, images, or invoice details. Use the **request ID** from function URL/logs and the **OSS event ID / EventBridge event ID** to correlate a transaction across steps.

### 11.2 Essential Alerts

- HTTP 5xx or timeouts exceeding threshold over a 5–10 minute window.
- Test OSS PutObject executed, but no function invocation observed.
- Invocation count jumping to multiples of new source objects (suspected loop).
- Async failure destination growing steadily or queue age exceeding SLO.
- Scheduled timer time passed without updating **last_successful_business_period**.
- RDS connection spikes, OSS AccessDenied, or SLS logging disabled.
- Compute/OSS/NAT costs exceeding budget or unintended warm instances created.

**A successful function invocation does not automatically mean the business transaction succeeded.** Add application metrics/synthetic transactions and verify RDS/OSS outputs.

## 12. Cost Model

FC 3.0 meters **resource usage converted into Compute Units (CU)**, invocations, and instance configuration modes; idle instance charges can apply when minimum/resident capacity is enabled. OSS, EventBridge, RDS, NAT/EIP, and SLS are billed separately. Do not assume a single fixed USD unit price across all regions.

| Trigger | FC charges | Related charges |
| --- | --- | --- |
| HTTP | Invocations/resource usage, warm capacity if selected | Gateway/WAF, NAT, RDS, logs |
| Native OSS | Compute for event processing/retries | OSS GET/PUT, storage, transfer, SLS |
| EventBridge OSS | FC usage | EventBridge routing, failure destinations, OSS |
| Timer | Per-period invocations and compute | RDS queries, OSS exports, logging |

### 12.1 Hypothetical Quantitative Example

~~~text
HTTP 100,000 requests/day × 30 = 3,000,000 invocations/month
OSS 20,000 images/day × 30 = 600,000 source events/month
If avg 1.2 runs per OSS event due to duplicates/retries:
  600,000 × 1.2 = 720,000 executions/month
Timer 1 time/day × 30 = 30 executions/month

Illustrative total executions/invocations ≈ 3,720,030 / month
~~~

This **is not a USD bill**. You must add CPU/memory/duration, min instances if any, OSS GET/PUT, EventBridge, SLS, egress, RDS, NAT, and other component fees. Received invocations and billable invocations can differ on rejections/throttling depending on product policy.

~~~text
TCO_month =
    FC_compute_CU_and_invocation_bill
  + Warm_or_resident_capacity_if_any
  + OSS_requests_storage_transfer
  + EventBridge_and_MQ_usage
  + RDS_NAT_network
  + SLS_monitoring_security
  + Operations_incident_cost
~~~

Do not conclude serverless is always cheaper than ECS/ACK: for **24/7** workloads requiring low warm p99 and many retries, compute + idle capacity can be high; for sparse workloads, FC often reduces idle server costs. Compare under the **same workload, SLO, region, and observation window**.

## 13. Hands-On Lab: Creating Three Triggers for Three Functions

**Scenario:** An orders-api application in Singapore needs a webhook API, thumbnail generation for OSS uploads, and daily report aggregation. Each business task gets **its own function** for easier testing, permissions, and retry policies.

| Lab function | Trigger | Input | Expected output |
| --- | --- | --- | --- |
| **orders-http-lab** | HTTP GET/POST | Mock JSON | HTTP status 200/400/404 and logs |
| **orders-oss-lab** | OSS ObjectCreated | source/test.jpg | Valid log; optionally write processed/ in advanced step |
| **orders-timer-lab** | Time interval/cron | triggerTime + payload | Period logged, no duplicate writes |

### 13.1 Part A — Preparing Lab Resources

1. Select an authorized lab account/region; apply resource group/tags **environment=lab**, **project=orders-fc**.
2. Create an OSS bucket with **private + Block Public Access** and a test object containing no sensitive data.
3. Create separate execution roles as needed: HTTP needs no OSS if only echoing; OSS only reads source/ and writes processed/ if creating thumbnails; timer only reads report sources and writes output.
4. Create three Python built-in functions with valid handler entry points, logging/monitoring, and timeouts/memory.
5. Set budget alerts and short retention for lab logs. Never use AdministratorAccess for runtime roles.

### 13.2 Part B — HTTP Trigger

1. Create **orders-http-lab** and deploy the Python code from Section 5.4.
2. Create an HTTP trigger allowing only GET and POST, choosing appropriate **Signature/JWT/Bearer**. If using **No Authentication** in the lab, the function must not touch sensitive data and must be cleaned up immediately after the lab.
3. Test **GET /health**, **POST /orders/validate** with valid and invalid JSON, and unsupported methods/paths.
4. Compare HTTP status, headers, body, **X-Fc-Request-Id**, function logs, and execution duration.
5. Test **X-Fc-Invocation-Type: Async** if supported, confirming a 202 response differs from task completion.
6. Discuss adding an idempotency key if POST actually writes to RDS or emits an MQ event.

### 13.3 Part C — OSS Trigger

1. Create **orders-oss-lab** with the parser code from Section 6.4.
2. Attach a native OSS trigger for **PutObject** from a same-region bucket, prefix **source/**, suffix **.jpg**.
3. Run **Test Function** with OSSEvents JSON, confirming the parser rejects foreign buckets and keys outside source/.
4. Upload **source/test.jpg** via signed OSS SDK/Console; confirm invocation and logs.
5. Upload **other/test.jpg**; confirm no corresponding invocation occurs.
6. If uploads use multipart, configure **CompleteMultipartUpload** and separately test the completion event.
7. In the advanced step, write a thumbnail to **processed/** and verify no trigger loop occurs.
8. Verify the function role lacks **oss:DeleteBucket, oss:PutBucketAcl**, or public policies.

### 13.4 Part D — Time Trigger

1. Create **orders-timer-lab** with the code from Section 8.4.
2. Choose a **5–15 minute interval** during the lab to observe runs; do not set a tiny interval that floods invocations.
3. Set Trigger Message to a small JSON string like {"job":"orders-daily-report","version":"v1"}; do not put passwords or AccessKeys there.
4. Inspect **triggerTime, triggerName, payload** in logs and cross-check against UTC.
5. After testing, adjust the schedule to **02:00 Asia/Ho_Chi_Minh** or **19:00 UTC previous day** and verify actual firing.
6. Design a distributed lock or unique business_date in the database for overlapping runs.

### 13.5 End-to-End Test Matrix

| Case | Action | Expected result |
| --- | --- | --- |
| H1 | HTTP POST valid JSON | 200 and valid response structure |
| H2 | HTTP malformed JSON | 400, no crash/data loss |
| H3 | Anonymous request to protected HTTP | Rejected per auth method |
| H4 | HTTP async | 202 means accepted, not completed |
| O1 | OSS source/test.jpg | Event and invocation observed |
| O2 | OSS other/test.jpg | Does not match filter |
| O3 | Output processed/test-thumb.jpg | Does not re-trigger itself |
| O4 | Input object missing due to deletion right after event | Error classified, retry/quarantine per design |
| O5 | Same event redelivered | No duplicate output/DB record created |
| T1 | Scheduled timer | triggerTime and business period accurate |
| T2 | Two overlapping timer runs | One business period does not produce duplicate reports |
| F1 | Simulate transient OSS/RDS timeout | Retry/backoff/failure destination as configured |
| F2 | Disable/misconfigure IAM policy in controlled lab | Clear AccessDenied, no admin workaround |

**Test Function is not equivalent to testing a real trigger.** Test Function validates parser/code, whereas real events prove event source matching, role, permissions, region, network, and behavior under load.

### 13.6 Lab Cleanup and Cost Control

After the lab, **disable/delete triggers**, delete lab functions per permissions, remove created OSS objects, and check for remaining EventBridge rules, SLS logstores, NAT/EIP, minimum instances, and RDS/MQ resources. Never delete production buckets, logs, or data. Follow change review and verify billing after cleanup.

## 14. Trigger Troubleshooting Runbook

| Symptom | Common cause | How to check |
| --- | --- | --- |
| HTTP returns 401/403 | Unsigned request, invalid JWT/Bearer, URL blocked | Auth mode, signer, time drift, headers, Disable Internet URL |
| HTTP returns 502 | Handler crash, bad response mapping, runtime init error | X-Fc-Request-Id, FC invocation logs, handler traceback |
| Browser downloads response | Default function URL adds attachment behavior | Use supported custom domain/headers, check frontend |
| HTTP 202 but job unfinished | Async invocation only confirms acceptance | Check async tasks, status, and failure destination |
| OSS upload does not trigger | Event type mismatch PutObject/CompleteMultipartUpload, wrong prefix/suffix | Inspect actual OSS API used, trigger config, logs |
| Native OSS trigger fails to create | Cross-region, >10 triggers/bucket, or overlapping filters | Region, bucket rules, EventBridge option |
| OSS trigger loops continuously | Output written to same trigger prefix/bucket | Emergency-disable trigger, fix prefix and policy |
| OSS function receives event but 403 reading image | Trigger invoke role works, execution role lacks GetObject | Function RAM role and object ARN/prefix, bucket policy |
| EventBridge OSS handler reports missing events | Native parser applied to CloudEvents/RawData | Check Push Format, data/root schema |
| Newly created EventBridge trigger inactive | Rule not active yet or missing role/event bus | Trigger state, activation wait, EventBridge delivery metrics |
| Timer fires 7 hours off | Cron written as UTC but interpreted as Vietnam time | CRON_TZ, 6-field cron, triggerTime |
| Timer duplicates reports | Scheduler overlap/duplicate invoke/retry | Unique business period, distributed lock, logs |
| Missing logs | SLS not enabled, wrong role/logstore/retention | Function configuration, log service permissions |
| Execution duration increasing | Cold starts, large images, slow OSS/RDS, low CPU | Duration, memory/CPU, init time, dependency metrics |
| Async task expired | Queue backlog, concurrency quota, or timeout/policy | Async message lifetime, task state, CloudMonitor metrics |
| Unexpected bill spike | Trigger loop, retry storm, idle min instances, OSS egress | Billing details, invocation counts, storage/network |

### 14.1 Ordered Diagnostic Workflow

~~~text
Confirm: Account + Region + Function + Version/Alias + TriggerName
  ↓
Is trigger present, enabled, with correct event filter/method/timezone?
  ↓
Did the event source actually emit a matching event?
  ↓
Is invoke permission/service role valid?
  ↓
Does execution role have sufficient OSS/RDS/MQ permissions?
  ↓
Does runtime handler parse the right payload type?
  ↓
Function logs + X-Fc-Request-Id + error type + metrics?
  ↓
Downstream state and business idempotency?
  ↓
Retry/DLQ/failure destination + cost impact?
~~~

**Never troubleshoot by making buckets public, disabling HTTP authentication, granting AdministratorAccess, or removing concurrency limits.** Pinpoint the exact failing layer before changing configuration.

## 15. Production Design Patterns by Trigger

### 15.1 HTTP: Order Webhook Receiver

**Goal:** Partner sends a POST webhook; the API must verify the signature and create a single order record without duplicating on caller timeout.

- HTTP trigger with **Signature/JWT/Bearer** per protocol; HTTPS custom domain if needed.
- Handler validates timestamp/nonce/request size/schema before writing.
- Persist **idempotency key** in RDS/Tablestore atomically.
- If processing is long, simply enqueue to MQ/async task and return **202 + task ID** to the caller.
- Downstream consumer updates state and has its own failure route.
- Monitor HTTP error rate, p95 latency, task completion, and blocked duplicates.

### 15.2 OSS: User Profile Avatars

**Goal:** After an image upload, generate a thumbnail without letting the image processor read invoices or out-of-scope objects.

- Private bucket; application issues signed upload URLs or STS scoped to **source/{tenant}/**.
- Native OSS trigger for ObjectCreated, image suffix, source prefix.
- Function execution role only reads source/ and writes processed/.
- Validate object size/format, scan for malware, use idempotent output keys.
- Use versioning or immutable object keys if inputs can change while a job is running.
- Monitor failed events, quarantine, and retries; never write output to source/.

### 15.3 Time: Daily Revenue Report

**Goal:** Generate a report for the previous day every day at 02:00 Vietnam time, save to OSS, and mark processed.

- Time trigger using **Asia/Ho_Chi_Minh** timezone or exact UTC conversion.
- Handler computes **business_date = previous day in business timezone**, rather than blindly taking the UTC date.
- Database enforces unique key on **job_name + business_date**; use lease/lock for long jobs.
- Query data under transaction/snapshot isolation if consistency is needed.
- Set timeouts and pagination/checkpoints to avoid overly long single invocations.
- Write results to OSS with deterministic keys; store checksum/row counts and completion status.
- Maintain a backfill procedure for missed days and alert when last_successful_date falls behind schedule.

## 16. Self-Assessment Exercises

### Scenario A — Choosing HTTP Invocation

A partner webhook creates a refund request. The partner retries on HTTP timeout, while the backend operation actually takes 45 seconds.

1. Why can sync HTTP cause the partner to retry even when the work succeeded?
2. Design **HTTP → async task/MQ → RDS** with a task ID and callback/query status.
3. Propose an idempotency key, TTL, and atomic claim step.
4. State where Signature/JWT/Bearer is used and where authorization lives.
5. When HTTP returns 202, how should the partner check the final outcome?

**Hint:** 202 means accepted, not refunded; prevent a second refund with business keys and transactions.

### Scenario B — Infinite OSS Event Loop

A bucket has a trigger for all ObjectCreated events. The function reads **source/a.jpg**, produces **source/a-small.jpg**, and writes it back to the same bucket.

1. Draw the invocation loop graph and explain the cost impact.
2. Fix using **prefix source/** and **processed/** or separate buckets.
3. What extra checks are needed in the handler even when trigger filters are right?
4. If one event can be retried three times, how do you avoid three outputs/DB records?
5. To trigger 3 steps—scan, resize, and indexing—from the same event, should you use Native OSS or EventBridge/MQ, and why?

**Hint:** Event filters prevent loops; an idempotency datastore protects against duplicate delivery; EventBridge/MQ supports controlled fan-out.

### Scenario C — 02:00 Schedule in Vietnam

The business requires a daily report at 02:00 in **Asia/Ho_Chi_Minh**.

1. Convert 02:00 Vietnam time to UTC for a daily schedule.
2. Explain why cron **0 0 2 * * *** does not correspond to 02:00 Vietnam if timezone defaults to UTC.
3. Name two configuration methods (CRON_TZ and UTC cron) and how to verify them.
4. If the job takes 90 minutes while the trigger runs hourly, what happens?
5. Propose a unique key and backfill process for late/missed days.

**Hint:** **02:00 UTC+7 = 19:00 UTC of the previous day**; use 6-field cron and verify actual triggerTime.

### Scenario D — Billing and Reliability

A function processes 15,000 OSS events/day with 2-second duration, retries increasing average runs by 1.1x; a Time trigger runs once/day.

1. In a 30-day month, how many **source OSS events** occur? How many **expected executions** including retries?
2. Calculate the Time trigger run count, excluding retries.
3. Explain why executions cannot be converted to USD without CPU/memory/CU and other fees.
4. Propose alerts for retry storms, output loops, and concurrent function bursts.
5. Distinguish handler errors, quota throttling, event mismatches, and IAM AccessDenied in a runbook.

**Hint:** Source OSS events = **450,000**, average executions = **495,000**, timer = **30**; insufficient data to price in USD.

## 17. Pre-Production Checklist

- [ ] Correctly identified **HTTP, OSS native/EventBridge, or Time** trigger per business source.
- [ ] Tested function **version/alias** exists; test code is not pushed straight to production traffic outside process.
- [ ] HTTP exposes only required methods, with complete auth and business authorization.
- [ ] HTTP async returns task ID/status; clients do not mistake 202 for business success.
- [ ] Native OSS bucket/function match region; event filters, prefix, suffix, and trigger count stay within quota.
- [ ] EventBridge parser handles **CloudEvents/RawData**, not an incompatible native parser.
- [ ] OSS input/output prefixes do not overlap; handler guards against loops and malformed data.
- [ ] Time cron/CRON_TZ verified via **triggerTime** and business timezone.
- [ ] Retry/backoff, idempotency, failure destination/DLQ, replay, and timeouts clearly designed.
- [ ] RAM trigger invoke role and function execution role separated; no unnecessary admin grants.
- [ ] Private bucket, VPC, RDS, SLS, and credentials scoped to least privilege.
- [ ] Monitoring covers HTTP 5xx, function errors, queue age, trigger misses, duplicates/loops, and last successful business period.
- [ ] Real events and real errors tested in lab, with rollback and cleanup procedures.
- [ ] Calculated FC compute/CU + OSS/EventBridge/RDS/NAT/SLS costs and set budget alarms.

## 18. Official Alibaba Cloud Documentation

The references below were verified against Alibaba Cloud documentation published through **November 2026**. Before production deployment, verify current regions, runtimes, versions, and limits.

- [Function Compute — Trigger Management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — trigger types, version/alias, and quotas.
- [Function Compute — Configure an HTTP trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests) — methods, authentication, and Disable Internet URL.
- [Function Compute — HTTP Trigger Overview](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview) — function URL, async invocation, default domain, HTTP headers.
- [Function Compute — Invoke HTTP built-in function](https://www.alibabacloud.com/help/en/functioncompute/http-trigger-invoking-function-1) — FC 3.0 request/response event format.
- [Function Compute — Signature Authentication](https://www.alibabacloud.com/help/en/functioncompute/configure-signature-authentication-for-http-triggers) — request signing and verification.
- [Function Compute — OSS triggers and limitations](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger) — event types, cross-region, limits, and loop avoidance.
- [Function Compute — Configure a native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1) — selecting events, prefix, suffix, and trigger role.
- [Function Compute — Process OSS file uploads](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events) — native OSSEvents handler, event/context, and STS function role.
- [Function Compute — EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger) — CloudEvents/RawData, multi-prefix, and async mode.
- [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers) — interval, 6-field cron, timezone, payload.
- [Function Compute API — TimerTriggerConfig](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-timertriggerconfig) — cronExpression, enable, payload.
- [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — retries, message lifetime, success/failure destinations.
- [Function Compute — Retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync vs. async error behavior.
- [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task states and managing async execution.
- [Function Compute — Troubleshoot trigger failures](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-trigger-cannot-trigger-function-execution) — source mismatch, IAM, and payloads.
