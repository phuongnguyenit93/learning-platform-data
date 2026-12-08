# Function Compute and the Event-Driven Execution Model

When users upload product images to **Object Storage Service (OSS)**, an application may need to generate thumbnails, read metadata, validate formats, or send notifications. A traditional approach is maintaining **ECS** machines running a polling loop to check the bucket, while most of the time there are no new files. With **Alibaba Cloud Function Compute (FC)**, you deploy the processing code as a function and configure a **trigger** so the service invokes the code when a matching event occurs. The platform manages the execution infrastructure, allocates resources on demand, and meters usage.

**Function Compute** is Alibaba Cloud's **event-driven, fully managed** compute platform, usable for HTTP APIs, object processing, logs, messages, cloud events, and scheduled tasks. "Serverless" does not mean there are no servers or no limits: users remain responsible for **code, data, permissions, reliability, consistency, performance, observability, and billing**. If events are delivered twice, code fails after writing partial data, or a trigger creates a loop, you need a design to handle those cases rather than simply turning on autoscaling.

This lesson belongs to the **Serverless and Application Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module guides building and operating applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration, while emphasizing secure, scalable, monitored, and cost-controlled architectures. The running example uses **FC 3.0** to process images just uploaded to OSS, write results to a different prefix, prevent recursive runs, track failures, and plan a budget.

> **Version scope:** This documentation references **Function Compute 3.0** guides updated in 2026. FC 2.0 has a different service/function structure, handler configuration, and some different protocols/features. Do not copy FC 2.0 commands or payloads into FC 3.0 without verifying. Example resource IDs, endpoints, buckets, and metrics in this lesson are illustrative, not actual execution results.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the components **event source → trigger/rule → FC function → downstream destination**, and explain why event-driven differs from polling.
2. Distinguish **event function**, **web/HTTP function**, built-in runtime, custom runtime, custom container, and instance lifecycle.
3. Choose suitable triggers for OSS, time, HTTP, EventBridge, logs, and message services; distinguish **native** from **EventBridge-based** triggers.
4. Explain **synchronous/asynchronous** invocation, queues, retries, timeouts, dead-letter destinations, and **asynchronous Task Mode**.
5. Write a Python handler to parse JSON events and properly separate **native OSS** and **CloudEvents/EventBridge** payloads.
6. Design **idempotency, deduplication, partial failure, at-least-once delivery, backpressure**, and avoidance of recursive triggers.
7. Use RAM roles/STS, VPC, bucket policies, authorization, TLS, and secret management to protect functions.
8. Estimate concurrency, cold starts, timeouts, **Compute Units (CU)** cost, along with OSS, EventBridge, SLS, and related service charges.
9. Observe request IDs, failure rates, throttles, queue backlogs, duration, cold starts, and logs to verify SLOs.
10. Complete the lab analyzing OSS events and proposing an FC deployment **without creating real resources**.

## 2. Event-Driven Computing: From Action to Function

An **event** indicates that something has happened or it is time to act: an object was uploaded, a message arrived in a queue, a schedule fell due, or an HTTP client sent a request. A **producer** emits the event; a **trigger/rule** receives and filters it; **FC** executes the handler; and the code interacts with **OSS, RDS, ApsaraMQ, Tablestore, SLS**, or other APIs.

~~~mermaid
flowchart LR
  P["Producer: OSS / SMQ / EventBridge / HTTP"] --> T["Trigger + filter / event rule"]
  T --> F["FC Function: handler + runtime"]
  F --> R["OSS / DB / queue / API"]
  F --> M["CloudMonitor + SLS"]
  F -. "Async success / failure destination" .-> DL["EventBridge / Message Queue / other function"]
~~~

### A Basic Workflow

1. A client uploads `source/item-101.jpg` to OSS.
2. OSS emits an **ObjectCreated** notification with bucket, object key, and event details.
3. A native OSS trigger or EventBridge rule decides whether the event matches the condition.
4. FC receives the event, allocates a suitable instance or reuses a warm instance, and invokes the handler.
5. The handler reads the object, generates a thumbnail, and saves it to `processed/item-101.webp`.
6. FC writes logs/metrics and performs callbacks or retries according to the invocation type if needed.

**Key takeaway:** The event **notifies that the object exists**; it does not necessarily contain the full **bytes of the file**. The handler must **GET the object from OSS** using the SDK and appropriate permissions. Do not confuse the event payload with the file content.

### How Do Polling and Event-Driven Differ?

| Criterion | ECS polling | FC event-driven |
|---|---|---|
| Activation | Worker actively scans bucket/queue on a schedule | Event source notifies when rule matches |
| Infrastructure | Manage ECS, processes, OS, and autoscaling | FC manages compute instances |
| Variable load | Must estimate running worker count | Scales automatically with invocations within quota |
| Timeliness | Depends on polling interval | Depends on event delivery, queue, and capacity |
| Failure handling | Self-implemented retry/queue/DLQ | Platform mechanisms exist, but idempotency must still be designed |
| Cost | ECS and related resources while running | Invocation + resource usage + supporting services |
| Deployment unit | Continuously running service/worker | Function code + trigger + policy + version |

Event-driven is **a way of organizing execution**; it does not automatically guarantee *exactly once*, global event ordering, or cross-service transactions.

## 3. What Components Make Up Function Compute 3.0?

### 3.1. From FC 2.0 to FC 3.0

According to FC 3.0 documentation, a **function** is a top-level resource; FC 2.0 used a **service** level to manage functions. Therefore, roles, networking, log configuration, versions, and aliases in FC 3.0 attach directly to the function under the new model. A 2.0 guide may use different API names or navigation than the 3.0 Console.

| FC 3.0 Component | Meaning |
|---|---|
| **Function** | Deployment unit, including code/image, runtime, handler, CPU/memory, timeout |
| **Trigger** | Connects an event/HTTP source to a function version/alias |
| **Instance** | Execution environment allocated/reused by FC |
| **Runtime** | Built-in (Python, Node.js, Java...), custom runtime, or container |
| **Function role** | RAM role assumed by FC so code can access Alibaba Cloud APIs |
| **Network configuration** | VPC, vSwitch, security group, and egress/invocation restrictions |
| **Log configuration** | SLS Project/Logstore for function/request logs |
| **Version** | Immutable snapshot of code/config after publishing |
| **Alias** | Name pointing to a version, supporting traffic shifting/canary |
| **Elasticity policy** | Minimum instances, per-instance concurrency, capacity modes |
| **Task mode** | Observing/managing the lifecycle of async invocations |

**FC 3.0 does not replace ECS/ACK/RDS in every case.** It suits logic that can be packaged around events, low-to-moderate-state APIs, short or moderate tasks within supported timeouts, or bursty workloads. Databases should still live in durable services; code should not treat the function's local filesystem as the source of truth.

### 3.2. Event Function and Web Function

| Function Type | Workload Type | Input and Output |
|---|---|---|
| **Event function** | OSS, EventBridge, message/log events, SDK invocation | Handler receives `event` and `context`, returns result per runtime |
| **Web function / HTTP handler** | HTTP API, web framework, request/response | Receives HTTP via trigger or custom domain; semantics depend on built-in/custom runtime |
| **Custom runtime** | Custom language/framework | Process/framework adheres to FC runtime protocol |
| **Custom Container** | OCI image, complex system dependencies | App inside container; must satisfy FC runtime/port/handler contract |

**HTTP triggers on FC 3.0 built-in runtimes** map HTTP requests into the event handler using a specific contract; **custom runtime/Custom Container** receives HTTP directly in the web process. Before porting Flask, Spring Boot, or Express to FC, choose the right runtime contract—do not assume every HTTP request reaching a handler has the same JSON as an OSS trigger.

### 3.3. Handler and Execution Context

With the Python event runtime, a typical handler looks like:

~~~python
def handler(event, context):
    # event: bytes or string/value passed by the runtime
    # context: request metadata, function info, logger, ...
    return "processed"
~~~

The **Handler** configuration takes the form `index.handler` if the file is `index.py` and the method is `handler`. FC invokes this function when an invocation is dispatched to an instance.

**Do not store business state solely in global variables.** An instance may be reused across invocations so global variables/caches may persist; an instance may also be destroyed at any time. Globals are appropriate for holding **SDK clients/connection pools** if thread-safe, but deduplication, counters, and job status must be stored in Tablestore, RDS, or another durable system.

## 4. Instance Lifecycle: Initialization, Execution, and Destruction

An invocation entering FC may use an already-initialized instance (**warm start**) or require creating a new instance (**cold start**). A cold start can include allocating compute, downloading the image/code, starting the runtime, and running the initialization hook.

~~~mermaid
sequenceDiagram
  participant S as Event source
  participant F as FC Scheduler
  participant I as Function instance
  participant B as OSS / RDS
  S->>F: Invoke(event)
  alt No available instance
    F->>I: Create instance + load code/runtime
    I->>I: Initializer (if configured)
  end
  F->>I: handler(event, context)
  I->>B: API/SQL per permissions
  B-->>I: Result
  I-->>F: Return/throw
  F-->>S: Sync result or async acceptance
  Note over I: Instance may be reused, sleep, or destroyed
~~~

The **Initializer hook** runs after an instance is initialized and before the first handler; it is used for loading models, creating pools, and setting up dependencies. The **PreStop hook** serves cleanup when an instance terminates under platform lifecycle rules. Do not rely on PreStop to commit business data, because crashes, timeouts, or forced terminations do not guarantee it always runs to completion.

### Cold Start and Instance State

| Factor | Impact |
|---|---|
| Large package/image | Time spent downloading/initializing |
| VPC connection | Can add init and network setup time |
| DB connection/init | Can cold-hit downstream services or exceed connection limits |
| Minimum instances/provisioned resources | Reduces cold starts in exchange for idle/capacity cost |
| Per-instance concurrency | Reduces the number of instances needed if workload handles concurrency well |
| GPU/model loading | Cold starts are typically more noticeable than small web handlers |
| In-instance cache | Helpful when warm, but must not be used as sole storage |

**Do not evaluate cold starts solely by handler duration.** Measure end-to-end client latency or event processing latency, including queue wait, init, and downstream calls.

## 5. Triggers: What Conditions Create an Invocation?

According to FC 3.0 documentation, triggers can be **native/two-way integrated**, **EventBridge-based**, or **one-way integrated** configured on the source side. A function has a **trigger count limit** depending on type/account; the 2026 trigger management documentation states a limit of **up to 10 triggers/function** for the described model. Check quotas/editions and avoid designs relying on unlimited triggers.

### 5.1. Typical Trigger Types

| Trigger / event source | Activation type | Common invocation | Scenario |
|---|---|---|---|
| **HTTP trigger / custom domain** | HTTP(S) request | Sync by default; async optional | Webhook, API, web app |
| **Time trigger** | Cron/interval schedule | Async | Data cleanup, sending summaries |
| **Native OSS trigger** | Put/Copy/CompleteMultipart... | Async | Image resize, document parsing |
| **EventBridge-based OSS** | OSS events via EventBridge | Per integration | Cross-region, multi-target filtering/routing |
| **Cloud product event trigger** | EventBridge default/custom bus | Per integration | ECS state, alerts, ActionTrail, IoT |
| **SMQ topic** (formerly MNS) | Pub/sub notification | Async | Notification fan-out |
| **SMQ queue/EventBridge-based** | Message queue consumer | Sync/async per trigger | Backpressure, retry, worker |
| **ApsaraMQ for RocketMQ/Kafka** | Message/topic stream | Per integration and consumer policy | Batch/partition message processing |
| **Simple Log Service trigger** | Log ingestion | Sync per trigger docs | Log transformation, detection |
| **Tablestore trigger** | Table changes | Sync per integration | Processing record changes |
| **API Gateway/ALB integration** | Gateway/LB routing | Per product | Public/internal API |

**Invocation methods and retries vary by trigger.** For example, a native OSS trigger passes into FC **asynchronously**, whereas an SLS trigger can be **synchronous** from the source side. Do not rely on the name "event trigger" to assume every message flows through the same FC queue.

### 5.2. Differences Between Native Triggers and EventBridge-Based Triggers

- **Native OSS trigger:** Simple when the bucket and function are in the **same region**, filtering by event type/prefix/suffix, with the source invoking the function directly via integration.
- **EventBridge-based OSS trigger:** Goes through an event bus/rule, using **CloudEvents**-style payloads; supports more flexible configuration, multiple prefixes/suffixes, complex routing, and cross-region scenarios per documentation.
- **Cloud product triggers:** EventBridge aggregates events from multiple Alibaba Cloud services and routes them to functions/targets. EventBridge has its own event filtering, quotas, and billing.
- **One-way integration:** Rules/triggers are created on the **API Gateway or ALB source side**; they cannot necessarily be edited from FC's Triggers tab.

A source OSS bucket has a **limit on native triggers** and non-overlapping event type + prefix/suffix rules. If complex fan-out routing or multiple functions handling the same condition are needed, **EventBridge** usually scales more easily.

### 5.3. Do Not Use Triggers as Data ACLs

Trigger rules decide **when a function is invoked**, not whether the code has permission to GET objects or PUT results. For image processing, you simultaneously need:

1. Permission from **event source → invoke FC**.
2. **Function execution role** with **OSS GetObject** on the source prefix.
3. **OSS PutObject** permission on the target prefix.
4. Bucket policy/VPC/network permitting the actual requests.
5. Request source controls to prevent an attacker from spoofing an HTTP payload and causing the function to read out-of-scope keys.

## 6. Synchronous and Asynchronous Invocation

### 6.1. Synchronous: Waiting for the Result

With synchronous invocation, the caller sends a request and **waits for the handler to finish** before receiving a response. Use it for APIs needing immediate results, quick validation, or operations without a long queue.

~~~mermaid
sequenceDiagram
  participant Client
  participant FC
  participant DB
  Client->>FC: Invoke (sync)
  FC->>DB: Execute logic
  DB-->>FC: Result
  FC-->>Client: Response or error
~~~

**FC does not automatically retry logic errors for direct synchronous invocations.** If the client wants retries, the client must define when to retry, exponential backoff, and an **idempotency key**. For source triggers with their own retry mechanism, the source may re-invoke even when the invocation is synchronous; these are two distinct layers.

### 6.2. Asynchronous: Accept First, Process Later

With async invocation, FC **persists the request in an internal queue** and returns an acceptance confirmation instead of waiting for the handler. An HTTP trigger can accept the `X-Fc-Invocation-Type: Async` header and return **HTTP 202** upon accepting the request; 202 **does not mean the job has finished processing**.

~~~mermaid
sequenceDiagram
  participant Client
  participant Queue as FC internal async queue
  participant FC as Function instance
  participant Dest as Success / failure destination
  Client->>Queue: Async invoke(event)
  Queue-->>Client: 202 Accepted
  Queue->>FC: Execute handler
  alt success
    FC-->>Dest: Success callback if configured
  else failure
    Queue->>FC: Retry if eligible
    FC-->>Dest: Failure callback when retries exhausted
  end
~~~

Use async for video processing, thumbnail generation, slow API calls, sending emails, batch jobs, and activities not requiring an immediate response. Clients need a **request ID/task ID** or callback to check progress, and should not poll the function URL as if each new request queries an old job's status.

### 6.3. Selection Table

| Attribute | Synchronous | Asynchronous |
|---|---|---|
| Caller waits for result | Yes | No; receives acceptance |
| Client timeout risk | High if processing takes long | Lower on job-submission request |
| FC internal queue | Not like async queue | Yes |
| Retry on handler error | Caller/trigger-specific | Per async invocation policy |
| Job status | Direct response | Task Mode / callback / app state |
| Examples | HTTP data GET, validation | Image transform, batch export |
| Ensuring business delivery | Needs idempotency design | Also needs idempotency and failure handling |

## 7. Two Retry and Error Layers to Distinguish

**This is the most critical part when building resilient event-driven systems.** Errors can occur when **the event source fails to deliver the request to FC**, and errors can occur when **FC has accepted the request but the handler fails to process it**.

### 7.1. Source → FC Errors (Trigger Delivery)

An EventBridge trigger or message consumer may invoke FC and receive **429 throttling**, **5xx system errors**, or permission errors. **Trigger-level policy** retries depend on the trigger type, backoff configuration, fault tolerance, and DLQ. EventBridge-based triggers have specific documentation on backoff retry/exponential decay, fault tolerance, and dead-letter queues.

For example, if the source gets 429, the trigger may retry even though the function code **has never executed once**. Looking only at function logs will not reveal why an event arrived late; you must inspect **source/trigger metrics** and the DLQ.

### 7.2. Execution Errors After FC Accepts an Async Request

According to **Asynchronous invocation** updated **2026-10-29**:

- Handler errors can be retried automatically by FC **up to 3 times by default**, configurable from **0–8 retries** per policy.
- **Maximum message lifetime** defaults to **86,400 seconds (1 day)**, configurable between **1–604,800 seconds**, after which messages may expire/be discarded.
- Concurrency exceeded has a separate backoff strategy within the processing window; it does not mean every error retries infinitely.
- Retry executions are **invocations that can be billed**; trigger-level retries and async retries do not share the same policy.
- If you need to preserve success/failure context, configure a **result callback destination** with appropriate permissions.

**Never hardcode the assumption "FC will always retry N times for every error."** Determine the error class, invocation type, trigger source, async policy, message TTL, and account quota.

### 7.3. DLQ and Async Destinations

| Mechanism | When to use | Where it lives |
|---|---|---|
| **Trigger-level dead-letter queue** | Source/consumer cannot deliver event after retries or fault tolerance | Configured on trigger/source |
| **FC async failure destination** | FC accepted async event but handler failed/exhausted retries | Configured on FC async callback/destination |
| **FC async success destination** | Need fan-out/notification after processing completes | FC async callback |
| **Application error table** | Need full business status/metadata, queryable by job | Tablestore/RDS/OSS |
| **CloudFlow** | Multi-step/branching workflows needing orchestration | Dedicated workflow service |

A message sent to a trigger-level DLQ **does not mean** the handler ran and failed. Conversely, async logic errors after FC accepts a message may **not appear in the trigger-level DLQ**, and instead go to the **FC failure destination** if configured.

### 7.4. Practical Error Table

| Error | Likely stage | Proper response |
|---|---|---|
| HTTP 403 from trigger/invoke | Caller/source lacks permission | Check invoke permission, AuthMode, RAM/trust |
| HTTP 429 throttling | Quota/concurrency/trigger source | CloudMonitor Throttles, retry policy, capacity |
| HTTP 5xx system | FC platform/trigger integration | Record RequestId, retry/backoff by error type |
| Handler throws error | Function runtime | Fix code, idempotency, FC async retry |
| Out of memory/timeout | Function runtime | Tune memory/CPU/timeout, measure dependencies |
| OSS GetObject 403 | Function role or bucket policy/KMS | Least privilege, region/endpoint, role |
| OSS GetObject 404 | Wrong key/version or file deleted | Verify event key and version; do not retry forever |
| Destination callback failure | FC → MQ/EventBridge | Inspect callback metrics/logs, role/destination |
| Message expired | FC async queue | Alert on expiration, backpressure, and re-drive path |

## 8. Architecture Example: Image Processing After OSS Upload

### 8.1. Input/Output Prefix Separation Model

~~~mermaid
flowchart LR
  USER["Frontend / Client"] -->|"Upload signed URL"| SRC["OSS bucket / source/*.jpg"]
  SRC -->|"ObjectCreated"| TR["Native OSS trigger: source/ + .jpg"]
  TR -->|"Async event"| FC["FC Python image-processor"]
  FC -->|"GetObject"| SRC
  FC -->|"PutObject"| OUT["OSS bucket / processed/*.webp"]
  FC -->|"idempotency / job status"| DB["Tablestore or RDS"]
  FC -. "Logs / metrics" .-> SLS["SLS + CloudMonitor"]
  FC -. "Failure callback" .-> DL["EventBridge / MQ"]
  OUT --> CDN["CDN / app consumption"]
~~~

**Separating input and output** is mandatory in this example: the trigger only matches `source/` and suffix `.jpg`, while output goes to `processed/` with suffix `.webp`. If the function writes thumbnails back to the monitored prefix/suffix, each output file can generate a new event, causing a **trigger loop** that inflates invocations and bills.

### 8.2. Choosing the Trigger and Region

With a **native OSS trigger**:

- The OSS bucket and FC function must be in the **same region**.
- Select appropriate event types (e.g., `oss:ObjectCreated:PutObject`, `oss:ObjectCreated:CompleteMultipartUpload` depending on how clients upload).
- Set **prefix** `source/` and **suffix** `.jpg`; the prefix **must not start with `/`**.
- Configure the **trigger role** allowing OSS to invoke FC, typically following the Console workflow using `AliyunOSSEventNotificationRole`.
- Bind to the proper **function version/alias**; avoid pointing production triggers to LATEST if you want a pinned production version.

If you need multiple filter paths, cross-region support, or fan-out to multiple processors, consider an **EventBridge-based OSS trigger**. This type uses a **CloudEvents envelope** and its own delivery rules; the payload does not match native OSS.

### 8.3. Sample Native OSS Payload

**Abbreviated** example event in native OSS format; fields vary by event type:

~~~json
{
  "events": [
    {
      "eventVersion": "1.0",
      "eventSource": "acs:oss",
      "eventName": "ObjectCreated:PutObject",
      "eventTime": "2026-11-29T02:00:00.000Z",
      "oss": {
        "bucket": {
          "name": "shop-images-lab"
        },
        "object": {
          "key": "source/item-101.jpg",
          "size": 345678,
          "eTag": "example-etag-for-lesson"
        }
      }
    }
  ]
}
~~~

**Do not embed the whole image in the JSON event.** The event only describes the bucket and object key; the handler then uses the OSS SDK to read bytes under its permissions. The object key in the event is **untrusted data**: validate prefix/suffix/bucket and normalize/URL-decode according to the source format before building paths or queries.

### 8.4. Python Handler Parsing Only the Event

The example below **runs with standard Python** to study the structure; **it does not connect to OSS, create files, or transmit secrets**. The handler can be configured as `index.handler` in an FC built-in Python event function.

~~~python
import json
import logging

logger = logging.getLogger(__name__)

ALLOWED_BUCKET = "shop-images-lab"
INPUT_PREFIX = "source/"
INPUT_SUFFIX = ".jpg"

def handler(event, context):
    if isinstance(event, (bytes, bytearray)):
        raw = event.decode("utf-8")
    elif isinstance(event, str):
        raw = event
    else:
        raise ValueError("Event must be JSON bytes/string")

    payload = json.loads(raw)
    records = payload.get("events")
    if not isinstance(records, list) or not records:
        raise ValueError("Native OSS event must contain non-empty 'events' array")

    accepted = []
    for record in records:
        try:
            obj = record["oss"]["object"]
            bucket = record["oss"]["bucket"]["name"]
            key = obj["key"]
            event_name = record["eventName"]
            event_source = record["eventSource"]
        except (KeyError, TypeError) as exc:
            raise ValueError("Malformed OSS event") from exc

        if not isinstance(key, str) or not isinstance(bucket, str):
            raise ValueError("Invalid bucket/key")
        if event_source != "acs:oss":
            raise ValueError("Unexpected event source")
        if bucket != ALLOWED_BUCKET:
            raise ValueError("Unexpected bucket")
        if not key.startswith(INPUT_PREFIX) or not key.lower().endswith(INPUT_SUFFIX):
            logger.info("Ignored out-of-scope object")
            continue
        if not event_name.startswith("ObjectCreated:"):
            logger.info("Ignored non-create event")
            continue

        # In production: fetch OSS object; validate; deduplicate;
        # transform image; put to processed/; write durable status.
        accepted.append({"bucket": bucket, "key": key, "eventName": event_name})

    request_id = getattr(context, "request_id", "local-test")
    logger.info("FC request %s accepted %d records", request_id, len(accepted))
    return json.dumps({"acceptedCount": len(accepted)}, ensure_ascii=False)
~~~

**Reading note:** In FC Python 3 runtimes, `event` is usually **bytes**; the handler decodes and parses JSON itself. This code **illustrates input validation logic**, not a complete image conversion pipeline. In production, handle URL-encoding/escape characters on OSS keys per the event specification; do not rely solely on string slicing to prevent path traversal, and do not write uploaded files to arbitrary directories from an unvalidated key.

### 8.5. EventBridge Payloads Differ from Native OSS

An **EventBridge-based OSS trigger** delivers a **CloudEvents**-style event (abbreviated):

~~~json
{
  "specversion": "1.0",
  "id": "evt-lab-0001",
  "source": "acs.oss",
  "type": "oss:Bucket:ObjectCreated:PutObject",
  "time": "2026-11-29T02:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "bucket": {
      "name": "shop-images-lab"
    },
    "object": {
      "key": "source/item-101.jpg"
    }
  }
}
~~~

This is an **illustrative envelope, not the full/mandatory JSON schema of EventBridge OSS**. In real projects, capture a sample event from the **actual trigger** (Console/Test Event or safe logging) and validate ``specversion/id/type/source/data`` against current EventBridge docs; do not use the native `payload["events"]` parser for CloudEvents.

## 9. Idempotency and Duplicate Events

Event-driven workloads must assume **an event can arrive again** due to retries, publishers, client re-uploads, or callbacks. Design for **at-least-once processing** unless a specific product/flow proves otherwise. Do not assume events arrive in global order or execute only once.

### 9.1. Example of Duplicate Processing Bug

A handler GETs an image, creates a thumbnail, succeeds at PutObject, and then fails updating database status. FC retries the invocation and generates the thumbnail again. If the output name includes a new timestamp on every retry, the bucket accumulates duplicate copies and costs rise.

Instead, use a stable **idempotency key**:

\[
K = \operatorname{Hash}(\text{bucket}+\text{key}+\text{versionId/ETag}+\text{transformVersion})
\]

- Data with **OSS versioning**: prefer the object's true version ID if supported by the event.
- Without version ID: use ETag and suitable metadata, noting **ETag is not always a content SHA-256** and behaves differently for multipart uploads.
- **transformVersion** allows reprocessing after changing the processing algorithm.
- Do not use the **FC request ID** as a business key if a new invocation is generated on retry.

### 9.2. Durable Deduplication Workflow

1. Build the key from bucket + object identity + transform version.
2. Use a KV/Tablestore/RDS table with **conditional insert/unique constraint** to mark `PROCESSING`.
3. If the key is already `SUCCEEDED`, return the processed result without rewriting the output.
4. If the key has been `PROCESSING` for too long, check lease/timeout and output state before reclaiming.
5. Generate a **deterministic** output key, e.g., `processed/item-101-v2.webp`.
6. Transition status to `SUCCEEDED` only after OSS output is written and verified.
7. On failure, record structured error status; retry safely.
8. Monitor keys stuck in `PROCESSING` to handle stale leases.

**There is no automatic ACID transaction spanning OSS PutObject and a Tablestore/RDS update.** Design reconciliation: when the DB indicates incomplete work but the output already exists, retries check the output before writing; use outbox/saga patterns for complex pipelines.

### 9.3. Event Ordering and Versions

If a user uploads two versions of the same key in rapid succession, **the event for the older version may be processed after the newer one**. A handler that only takes the key and GETs the "current object" may fetch the wrong version. When exact per-upload processing is required, enable versioning, record/pass the **version ID** in the job record, and call GetObject by version if supported by the integration.

When no version ID is present in the event, verify ETag/LastModified and adopt a **latest-wins** or **immutable object key** policy. Do not claim "OSS strong consistency guarantees event delivery in upload order."

## 10. Queues, Backpressure, and Async Task Mode

### 10.1. Do Not Turn a Spike Into an Avalanche on RDS/OSS

Suppose **20,000 files** are uploaded in one minute. FC can scale rapidly, but if each invocation opens 10 RDS connections, connection count grows with instance count and overwhelms RDS.

Design **backpressure**:

- Cap **max concurrent instances** or per-instance concurrency based on the bottleneck resource.
- Use **SMQ/ApsaraMQ** when you need consumer pacing, visibility, DLQ, and batch policies.
- Optimize SDK connection reuse; do not open a large new pool inside every invocation.
- Set timeouts and retries with **jitter/backoff**, avoiding simultaneous retries of every job when the DB recovers.
- Separate permanent errors (corrupt file) from transient errors (throttle/timeout).
- Set **minimum instances** only when latency/SLOs require it, avoiding unnecessary idle charges.

### 10.2. Sizing with Simple Little's Law

In steady state, estimate concurrency:

\[
C \approx \lambda \times W
\]

Where `λ` is requests/events per second and `W` is average processing time (seconds).

Example: **10 images/second**, each taking **3 seconds**:

\[
C = 10 \times 3 = 30\ \text{concurrent invocations}
\]

If a function handles **1 invocation/instance**, about **30 instances** are needed in steady state, before accounting for retries or cold starts. If instance concurrency >1 is enabled, **instance count** may drop, but CPU/memory/socket pools must suffice; increasing concurrency 10x does not imply throughput increases 10x.

### 10.3. Async Task Mode to Track Job Progress

Enable **Asynchronous Task Mode** if you need per-invocation state management. The 2026 FC docs describe states:

- `Enqueued`: message entered the queue.
- `Processed`: dequeued, waiting for an available instance.
- `Running`: handler is executing.
- `Succeeded`, `Failed`, `Stopped`, `Expired`, or `Invalid`: terminal result per policy.

You can query task status, stop tasks, and use task IDs to prevent duplicate task submissions as supported. However, **task-level dedup does not replace business idempotency** when two events with different IDs represent the same object/version.

### 10.4. When Do You Need CloudFlow?

If the workflow is **upload → scan → transform → AI classification → write database → notify**, where each step has retries/timeouts and depends on prior results, consider **CloudFlow** for orchestration, state transitions, branches, and compensation. One long function with many side effects is harder to recover than small steps with clear input/output contracts.

## 11. HTTP Trigger and Event Function: API Example

### 11.1. HTTP Trigger Authentication Options

FC supports HTTP endpoints with **No Authentication, Signature, JWT, Bearer/Basic** depending on configuration and endpoint type. With **No Authentication**, anyone knowing the URL can invoke the function and incur charges. If a public API requires authentication, place **API Gateway/ALB/WAF** in front or verify JWTs/scopes inside the function.

A **custom domain** helps manage hostnames/TLS and may be needed for proper browser behavior. Do not hardcode FC endpoint VIPs because the platform can change IPs.

### 11.2. HTTP Sync and Async Responses Differ

~~~bash
# Illustrative URL only, not a real endpoint.
# If the trigger uses Signature/JWT, valid credentials must be sent.
curl -X POST "https://api.example.com/jobs" \
  -H "Content-Type: application/json" \
  -d '{"objectKey":"source/item-101.jpg"}'

# Request-level asynchronous invocation:
curl -X POST "https://api.example.com/jobs" \
  -H "Content-Type: application/json" \
  -H "X-Fc-Invocation-Type: Async" \
  -d '{"objectKey":"source/item-101.jpg"}'
~~~

On a successful async call, **HTTP 202 Accepted** only indicates FC accepted the invocation. The API design should return/record a **job ID**, provide a separate status endpoint (backed by Tablestore/RDS/Task Mode), and avoid returning "image processed successfully" while the job is still queued.

### 11.3. Handling HTTP Responses in the Built-In Python Runtime

Do not directly reuse the OSS handler example to return HTTP statuses. In the **FC 3.0 built-in HTTP trigger runtime**, the input event contains method/path/headers/body per the documented format and the output is an object containing **`statusCode`, `headers`, `body`**. Illustrative response data example:

~~~json
{
  "statusCode": 202,
  "headers": {
    "content-type": "application/json"
  },
  "body": "{\"jobId\":\"job-101\",\"status\":\"accepted\"}"
}
~~~

**This is sample response data, not a replacement for a complete HTTP handler.** In production, follow the runtime's exact event/response contract, handle content encoding, CORS, auth, and size limits, and never put secrets in the body.

## 12. Versions, Aliases, and Safe Deployment

### 12.1. LATEST vs. Published Version

In FC 3.0, `LATEST` holds code/config under active development. On **Publish Version**, FC creates an **immutable** snapshot with a version ID. An **Alias** is a pointer to a version and can split traffic for **canary rollouts**.

Deployment example:

1. Test `LATEST` code with sample events.
2. Publish version `1` as baseline; point alias `prod` to version 1.
3. Update code to the new handler, test, and publish version `2`.
4. Configure alias `prod` to split, e.g., **95% version 1, 5% version 2** per feature support.
5. Monitor errors/duration/outputs per version.
6. If SLOs pass, shift alias `prod` to 100% version 2; on error, revert alias to 1.

### 12.2. Which Alias Should a Trigger Bind To?

A trigger can target a function **version/alias**. If bound directly to `LATEST`, newly deployed code can immediately affect production. Binding to alias `prod` decouples code publishing from traffic shifting.

**Rolling back an alias does not undo side effects:** an invocation of v2 may already have written new objects or modified the database. Therefore schema migrations need backward compatibility and handlers must be idempotent.

### 12.3. CI/CD and Configuration

- Manage code, dependencies, runtime versions, and IaC/Serverless Devs in Git.
- Never store AccessKeys in repos or function environment variables when a RAM role can be used.
- Pin dependency versions and check vulnerabilities and supply-chain integrity.
- Separate staging and production resources, aliases, and OSS buckets where appropriate.
- Publish versions/aliases after testing with a rollback plan and recorded change ticket.
- Track quota/price impacts when updating memory/CPU/concurrency.

## 13. Permissions: Trigger Role, Function Role, and Deployer

An FC architecture typically has **three independent permission groups** (and service/caller roles):

| Who is calling? | Required permissions | Example |
|---|---|---|
| **Operator/CI** | Manage FC function/config/triggers/versions | Create/Update/Deploy function |
| **Event source** | Permission to **invoke function** | OSS/SMQ/EventBridge delivering events to FC |
| **Function code** | Read/write downstream resources | OSS GetObject `source/*`, PutObject `processed/*` |
| **Log delivery/managed service** | SLS/VPC/ACR permissions via service role | Write FC logs, establish VPC connectivity |
| **End user/client** | Call HTTP/API per policy | Signature/JWT or app authorization |

The **function execution role** is assumed by FC to obtain **STS temporary credentials**. This is the standard way for code to call OSS, Tablestore, or RDS; there is no need to embed long-lived AccessKeys in code.

### 13.1. Python 3.12 and Context Credentials

A difference in the **Python 3.12 FC runtime**: the `context.credentials` field from older runtimes has been replaced by environment variables supplied by FC to SDKs (`ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, `ALIBABA_CLOUD_SECURITY_TOKEN` per docs). Python 3.10 code using `context.credentials` should not be copied verbatim to 3.12.

**Do not print/log those credential variables.** When deploying production SDKs, choose a credential provider chain compatible with the FC version to automatically pick up STS. You must also grant the RAM role actual least-privilege permissions; having STS without `oss:GetObject` still yields 403.

### 13.2. Environment Variables and Secrets

FC supports configuring **environment variables** and encrypts them at rest, but encryption at rest should not be treated as sufficient to store every secret in code/config. Prefer **Secrets Manager/KMS** or appropriate secret governance per policy. Environment variables have size and naming limits; do not hardcode sensitive values into build artifacts.

### 13.3. VPC and Networking

Per 2026 FC docs, newly created functions can access the **public network** by default but cannot automatically access services inside a private VPC. To reach **RDS/NAS/ECS private endpoints**, enable **Allow VPC Access**, choose VPC/vSwitch/security group, and verify routing/network rules. VPC access can affect cold starts; do not enable it merely to "look secure" when there is no network need.

**VPC permission is not IAM permission:** a working route to RDS does not mean the database accepts a username/password; `oss:GetObject` permission does not mean the private network path is right. Verify **identity, policy, network, TLS, and application authorization** together.

## 14. Logging, Monitoring, and Tracing

### 14.1. Minimum Telemetry to Collect

| Metric | Operational meaning |
|---|---|
| **Invocation count** | Total calls, detecting trigger loops |
| **Error rate / Error count** | Handler errors, platform errors |
| **Duration p95/p99** | Event or HTTP processing latency |
| **Cold start count/duration** | Initialization time impacting SLOs |
| **Concurrent executions / instances** | Compared against quota and downstream capacity |
| **Throttles / rejected requests** | Quota, concurrency limits, and load peaks |
| **Async queue backlog/latency** | Messages queued too long |
| **Expired/discarded messages** | Events unprocessed within lifetime |
| **Destination failures** | Callbacks failing to reach MQ/EventBridge |
| **OSS/RDS errors** | Downstream dependency 403/404/429/5xx |
| **Cost** | CU CPU/memory/disk, invocations, SLS/OSS/queue |

**CloudMonitor** provides metrics/alerts; **Simple Log Service (SLS)** stores request logs, function logs, and instance metrics if configured. FC can enable **request-level metrics** and **instance-level metrics** in the Logstore to pinpoint which requests suffered cold starts or errors.

### 14.2. Structured Logs and Request IDs

Do not log entire event payloads when object keys contain personal names or query tokens. Use minimal fields such as `request_id`, `event_source`, `bucket_alias`, `object_hash`, `duration_ms`, `status`, `attempt`, and `error_class`.

Illustrative log example:

~~~json
{
  "request_id": "req-demo-0001",
  "event_source": "oss",
  "object_hash": "sha256:example",
  "status": "processed",
  "duration_ms": 240,
  "duplicate": false
}
~~~

**Request ID is not an idempotency key.** Use the request ID to trace one execution; use a business key to recognize the same object/revision across multiple processing attempts.

### 14.3. Sample Dashboard/Alerts

| Scenario | Suggested alert |
|---|---|
| HTTP function error > baseline | Error rate/5xx elevated over multiple windows |
| Async queue backed up | Backlog and processing latency exceed SLO |
| OSS event loop | Invocation count spikes abnormally relative to source objects |
| RDS overloaded | Pool usage/connection count, retries, and FC concurrency |
| Lost messages | Async expiration/failure destination rising |
| Abnormal cost | CU/hour, SLS ingestion, and OSS PUT/GET spikes |
| Cold starts slowing API | p95 latency/cold start count |
| Logs missing in SLS | No new records/ingestion delay despite invocations increasing |

Alerts are **design patterns**; actual thresholds must come from baselines, hourly traffic, SLOs, and budgets. A function running 3 times/day should not share thresholds with an API serving thousands of requests/s.

## 15. Function Compute and Associated Service Costs

**The 2026 FC 3.0 billing model uses Compute Units (CU):** consumption is computed from invocations, vCPU time, memory time, disk time, and other resources (GPU if used), with coefficients per configuration/tier/billing method. Free trials/resource plans may exist depending on account eligibility; do not assume every account still has free quota.

### 15.1. Simple Model

\[
C_{\mathrm{FC}} \approx
C_{\mathrm{invoke}}
+ C_{\mathrm{vCPU\ active}}
+ C_{\mathrm{memory}}
+ C_{\mathrm{disk}}
+ C_{\mathrm{idle/provisioned}}
+ C_{\mathrm{GPU\ if\ any}}
\]

Total workflow cost:

\[
C_{\mathrm{workflow}} \approx
C_{\mathrm{FC}}+C_{\mathrm{OSS\ requests/storage/egress}}
+C_{\mathrm{MQ/EventBridge}}+C_{\mathrm{SLS}}
+C_{\mathrm{network}}+C_{\mathrm{downstream}}
\]

**CU unit prices, tiers, and regions** must be taken from the current Billing/price page. Do not use an unverified monetary unit price to budget production.

### 15.2. Minimum Instances Impact the Bill

Per 2026 billing/instance-type documentation:

- **Minimum instances = 0:** purely elastic/on-demand, typically no execution charges when there are no invocations under default config.
- **Minimum instances ≥ 1:** keeps resources pre-warmed to reduce cold starts, **incurring charges even when idle** depending on instance state.
- Instances have **active**, **light sleep**, and, where supported, **deep sleep** states; CPU/memory/disk types have different coefficients and billing conditions.
- **Provisioned/elastic modes** have their own time accounting and rounding policies; read the exact instance type documentation to compare.

**Keeping warm instances to reduce latency is not free.** A low-event workload requiring near-zero cold starts can cost much more than pure pay-per-request.

### 15.3. Invocation Sizing Example

Suppose there are **50,000 images/day**, handler takes **0.8 s/image** with 1 vCPU and 1 GiB configured (for logical resource calculation only), with no retries:

\[
T_{\mathrm{active}} = 50{,}000 \times 0.8 = 40{,}000\ \text{invocation-seconds/day}
\]

This corresponds to **40,000 vCPU-seconds** and **40,000 GiB-seconds** if configuration and execution mode match. Add **50,000 invocations**, disk, and other applicable billing items. If **10% of events fail and retry**, compute usage and OSS requests increase; if a trigger loop generates three extra events per image, costs can multiply severalfold.

**This is not a price sheet.** FC bills by CU and billing granularity, resource tier, and execution mode; do not directly multiply `40,000 × price/second` without checking coefficients and states.

### 15.4. FinOps Guardrails

- Configure **trigger prefix/suffix** to avoid self-invoking loops.
- Set appropriate quotas/concurrency and alerts on invocation rates.
- Size timeouts/memory proportionally; do not assign 10 GiB to a 50 MiB handler unnecessarily.
- Use minimum instances based on **latency SLO and real traffic**, rather than always keeping >0.
- Check SDK retry/backoff to prevent infinite retries on permanent OSS/RDS 403 errors.
- Keep logging, retention, and SLS indexing within budget.
- Clean up **unused versions/aliases, stale triggers, test Logstores, and incomplete OSS multipart uploads** per approval.
- Reconcile account/region in Billing, CU usage, and external service charges.

## 16. Choosing FC, SAE, ACK, ECS, or EventBridge?

**Function Compute** is not the only choice when building applications on Alibaba Cloud. EventBridge/queues **transport messages**, FC **runs event-driven code**, and other compute platforms keep workloads running continuously under their own models.

| Need | Initial choice | Why |
|---|---|---|
| Uploaded images needing few-second processing | FC + OSS trigger | Event-activated, minimal server ops |
| Small webhook/API with variable traffic | FC HTTP | Elastic scaling, HTTP responses |
| Long-lived Java Spring Boot service | **Serverless App Engine (SAE)**, ACK, or ECS | Platform-supported service/runtime lifecycle |
| Microservices needing custom Kubernetes CRDs/controllers | ACK | Full Kubernetes control and scheduling |
| Stream workers maintaining steady long-lived connections | ECS/ACK/SAE or suitable consumer service | Avoid forcing event functions onto ill-suited workloads |
| Fan-out/route events to multiple consumers | EventBridge + FC/queue | Independent filtering/routing |
| Multi-step workflow with branches/retries | CloudFlow + FC | Durable workflow, orchestration |
| AI/GPU batch when FC features support it | FC GPU or suitable compute | Must measure start latency/cost/quotas |
| Database needing durable storage/transactions | RDS/Tablestore/PolarDB | FC does not replace a database |

If a workload runs continuously and consumes CPU 24/7, FC is **not automatically cheaper than ECS/SAE**. Compare **total cost, engineering time, latency, concurrency, limits, observability, and operational responsibilities**.

## 17. Lab 1 — Simulating OSS Events Without a Cloud Account

**Goal:** Understand the native OSS event schema without creating buckets/triggers or incurring charges.

### 17.1. Creating a Test Event in the Console When Authorized

If granted access to a test function, open **FC Console → Functions → select region/function → Code/Test** and configure a **Test Event** using the native OSS payload. All parameters in the example are dummy data; never use production buckets.

You may save the JSON locally in your IDE to inspect it. In this exercise step, **do not create files or run code outside the assigned workspace deliverables**.

### 17.2. Three Events to Analyze

**Valid event:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "shop-images-lab"},
      "object": {"key": "source/item-101.jpg"}
    }
  }]
}
~~~

**Prefix mismatch event:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "shop-images-lab"},
      "object": {"key": "processed/item-101.jpg"}
    }
  }]
}
~~~

**Wrong bucket event:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "other-bucket-lab"},
      "object": {"key": "source/item-101.jpg"}
    }
  }]
}
~~~

Using the handler in Section 8, build the table:

| Input | Expected behavior | Reason |
|---|---|---|
| `source/item-101.jpg` right bucket | Accept 1 record | Prefix/suffix/bucket match |
| `processed/item-101.jpg` | Ignore | Prevents output from re-triggering |
| Right key but wrong bucket | Reject | Do not process out-of-scope data |
| JSON missing `events` | Reject | Payload violates contract |
| Event source other than OSS | Reject | Do not trust key name alone |

**Improvement note:** The illustrative handler checks eventSource, bucket, event name, and prefix; in a system with multiple direct callers, you must also verify **caller permissions, event authenticity, and schema** per integration before performing side effects. An `eventSource` field inside caller-sent JSON does not by itself prove the event originated from OSS.

## 18. Lab 2 — Designing a Thumbnail Pipeline with FC + OSS

**Scenario:** A system receives 200,000 new images/day, peaking at 30 images/s, average processing time 1.5 s, output images converted to WebP and stored for 90 days. The team must ensure no image is "silently lost" after async retries are exhausted.

### 18.1. Sizing Problem

\[
C_{\mathrm{peak}} = 30 \times 1.5 = 45\ \text{concurrent invocations}
\]

If each instance handles one invocation, roughly **45 concurrent instances** are needed to keep up with steady peak, excluding bursts/cold starts/retries. Account/region limits in **Quota Center** are real constraints; never assume every account has unlimited capacity.

### 18.2. Input Architecture Design

| Component | Recommended configuration |
|---|---|
| OSS source | Private bucket, prefix `source/` |
| OSS output | Prefix `processed/` or separate output bucket |
| Trigger | Same-region native OSS; `ObjectCreated` per upload method, filtering `source/` + format |
| FC runtime | Built-in Python 3 suitable for image libs, or custom container |
| IAM | Trigger invoke role; function role GET source + PUT processed |
| Deduplication | Table of `object-id + version + transform-version` |
| Invocation | Async |
| Failure handling | Retry policy + FC async failure destination |
| Observability | Request ID, SLS function logs, async backlog, errors, outputs |
| Quota | Concurrency sized to peak and downstream |
| Deployment | Version + alias `prod`, canary before cutover |
| Billing | FC CU, OSS requests/storage/egress, SLS, EventBridge/MQ if enabled |

### 18.3. Implementation Procedure (Only If Authorized)

1. Create a private test bucket with clearly separated source/output prefixes.
2. Create a test function, select runtime and handler, and set timeout/memory based on benchmarks.
3. Create a **Function Role** with minimal OSS permissions, and configure SLS logging if budget permits.
4. Configure a native OSS trigger in the **same region** as the bucket with prefix/suffix.
5. Enable/set async retries and **failure destination**, and test controlled failures.
6. Upload a test file to `source/`; verify invocation logs and **only one properly named output**.
7. Submit the same event twice (simulated) and verify idempotency works.
8. Test callback failure and evaluate re-drive from the failure destination.
9. When releasing a new version, canary from 5% to 100% via alias once metrics stabilize.
10. Clean up resources **per the approved procedure** to avoid lingering SLS/OSS/FC charges.

If you do not have permission to create cloud resources, complete the lab with a **design table + event payloads + retry/billing analysis**. Real file uploads are not required to meet the learning objective.

### 18.4. Hypothetical Failure Injection

| Scenario | Expected outcome in design |
|---|---|
| Duplicate event after OSS upload | Key/idempotency blocks duplicate output write |
| FC writes output then times out | Retry checks output and status, avoiding duplicate side effects |
| OSS GET 403 due to missing RAM permission | Clear error log, alert; fix IAM, do not retry forever |
| 20,000 simultaneous events | Queue/backpressure, concurrency limits, avoiding RDS overload |
| Function writes back into `source/` | Trigger loop—detected and prevented via prefix |
| Message exceeds lifetime | Expiration metric and failure handling workflow |
| Version v2 produces bad images | Alias rollback + output/version remediation workflow, not assuming data rollback |
| Logstore has no records | Check log config/function role/SLS and ingestion delay |

## 19. Operations: Playbook When a Function Does Not Run

| Symptom | Suspected layer | Safe checks |
|---|---|---|
| OSS upload produces no invocation | Trigger disabled, wrong event type/prefix/suffix, region, trigger role | OSS object metadata, FC Triggers, source event logs |
| Native OSS trigger reports region mismatch | Bucket and function in different regions | Use same region or EventBridge-based integration |
| HTTP function returns 403 | HTTP auth mode, caller signature/JWT | Trigger authentication, RequestId |
| HTTP async has no output despite 202 | Enqueued, not yet completed | Task Mode/backlog, failure destination |
| High 429/Throttles | Concurrency quota, max instances, consumer spike | CloudMonitor, Quota Center, source retry |
| Handler JSON parse error | Native vs CloudEvents schema mismatch or undecoded bytes | Masked test event, runtime docs, logs |
| OSS GET 403 | Function role/bucket policy/KMS | STS/role policy and ObjectKey |
| OSS GET 404 | Key/version missing or output not ready | Object versioning, event ordering |
| Function timeout | Heavy task/slow network, insufficient memory | Duration, cold start/timeout metrics |
| Error calling private RDS | VPC access, SG/route, DB credentials | Network settings, RAM vs DB auth |
| Runs repeatedly forever | Output matches input prefix, retrying permanent error | Trigger filters, error class, idempotency |
| Empty logs | SLS config/delivery permission or data not ingested yet | FC Logs, SLS Project/Logstore |
| Abnormal CU cost spike | Retries/cold starts/min instances/loop | FC Billing, invocation rate, log details |

**Investigation rule:** Verify in sequence: **was the event emitted → did the trigger match/authorize → did FC accept the request → did the handler run → did downstream succeed → was the callback delivered**. Each stage has its own logs and retry semantics; never deduce root cause from a single "Function failed" message.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Serverless means no quotas or idle fees." | FC has concurrency/instance limits; minimum instances >0 can incur idle fees. |
| "The OSS trigger pushes the image file inside the JSON event." | The event only contains metadata; code must GET the object via the OSS SDK. |
| "All triggers use async." | Trigger type/integration determines sync vs. async. |
| "HTTP 202 means the image finished processing." | It only confirms the async request was accepted. |
| "Synchronous invocation retries automatically when the handler throws." | Direct sync FC does not retry automatically; the caller or source trigger must decide. |
| "One retry policy applies to every error." | Trigger delivery and FC async execution have separate policies. |
| "Trigger-level DLQ always captures async invocation handler exceptions." | You need an FC async failure destination for execution errors. |
| "FC guarantees exactly-once event processing." | You must design idempotency, duplicate delivery handling, and compensation. |
| "With the same object key, version ID is unnecessary." | Rapid updates can cause processing the wrong current object. |
| "Writing thumbnails into the same source prefix is always safe." | It can cause a recursive trigger loop driving high costs. |
| "Having a RAM role lets the function reach private RDS automatically." | VPC routing/SG and DB authorization are still required. |
| "Because instances are reused, global cache is enough for state." | Instances can be destroyed; business state must be durable. |
| "Python 3.12 has `context.credentials` like Python 3.10." | 3.12 changed context/credential access. |
| "Alias rollback reverts data back to the old state." | It only reroutes code versions; it does not roll back OSS/DB side effects. |
| "FC compute is free when triggers are rarely active." | External costs remain, such as OSS requests, SLS, EventBridge, and minimum instances. |

## 21. Self-Assessment Questions

1. Draw the producer–trigger–function–destination flow for an OSS upload.
2. If an OSS event is 1 KiB JSON but the image is 5 MiB, where does the handler fetch the image?
3. When do you choose a native OSS trigger vs. an EventBridge-based trigger?
4. Why does a native OSS trigger require the bucket and function to be in the same region?
5. Why filter `source/` and write outputs to `processed/`?
6. At 20 events/s, each taking 2.5 s, what is the approximate concurrency?
7. How do synchronous and asynchronous invocations differ in response and queuing?
8. Does an HTTP 202 from an async call guarantee the handler succeeded?
9. How does trigger-level retry on 429 differ from FC async handler retry?
10. Why does a trigger-side DLQ not automatically capture async handler errors?
11. Distinguish `request_id` from `idempotency_key`.
12. If the handler PUTs output successfully and then fails to update the DB, how should retry be designed?
13. Why is version ID important when two events for the same key arrive out of order?
14. What must you note about credential providers and context in Python 3.12 FC?
15. Why does a RAM policy for `oss:GetObject` not automatically make VPC RDS reachable?
16. Which fields should appear on a CloudMonitor/SLS dashboard?
17. When is minimum instances >0 reasonable, and what is its billing impact?
18. Does rolling back an alias reverse already-created thumbnail images?
19. Compare FC with SAE/ACK for a continuously running Spring Boot API.
20. Name three non-FC cost components of an OSS → thumbnail → CDN pipeline.

## 22. Official Alibaba Cloud Documentation

The links below reference FC 3.0 features as of late **November 2026**; before production deployment, verify current Console behavior, regions, versions, limits, and pricing.

1. [Function Compute — What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute): event-driven, managed compute, use cases.
2. [Function Compute — FC 3.0 User Guide](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new): managing functions, runtimes, triggers, monitoring.
3. [Function Compute — FC 3.0 vs FC 2.0](https://www.alibabacloud.com/help/en/functioncompute/feature-updates-in-function-compute-3): function/service, network, role, and API differences.
4. [Function Compute — Trigger overview](https://www.alibabacloud.com/help/en/functioncompute/trigger-overview): trigger types and invocation models.
5. [Function Compute — Trigger management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers): native/two-way, one-way integration, and quotas.
6. [Function Compute — OSS triggers](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger): regions, event types, prefix/suffix, and loops.
7. [Function Compute — Native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1): event source configuration, filters, and role.
8. [Function Compute — EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger): CloudEvents envelope and cross-region/routing.
9. [Function Compute — Process OSS uploads](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events): Python native OSS events, handlers, and test payloads.
10. [Function Compute — Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1): handler/event/context and credential differences.
11. [Function Compute — Synchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations): responses, quotas, and concurrency.
12. [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): queue/retries, callbacks, TTL, and 202.
13. [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task): Task Mode, states, backlog, and management.
14. [Function Compute — Advanced trigger features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers): trigger-level retries, fault tolerance, and DLQ.
15. [Function Compute — HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests): auth modes, HTTP endpoints.
16. [Function Compute — Python runtime context](https://www.alibabacloud.com/help/en/functioncompute/contexts): request IDs and Python 3.12 context changes.
17. [Function Compute — Function role](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services): RAM role, STS, and downstream permissions.
18. [Function Compute — Configure network](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings): VPC/vSwitch/SG and cold starts.
19. [Function Compute — Logging](https://www.alibabacloud.com/help/en/functioncompute/configure-the-logging-feature): SLS, request/instance metrics, and fees.
20. [Function Compute — Versions and aliases](https://www.alibabacloud.com/help/en/functioncompute/use-versions-and-aliases-to-implement-canary-release): immutable versions, aliases, and canary.
21. [Function Compute — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-fc/): CU, resource usage, and billing methods.
22. [Function Compute — Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): active/idle states, CPU/memory/disk, and granularity.
23. [Function Compute — Basics](https://www.alibabacloud.com/help/en/functioncompute/basics): handler, initializer, PreStop lifecycle hooks.
24. [Function Compute — High-concurrency requests](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests): instance concurrency and provisioned resources.

**Conclusion:** FC lets you run code on events without managing ECS workers, but a reliable event-driven system needs more than a handler: **right trigger source/region, right schema, proper auth/RAM/VPC, idempotency, retries and failure destinations, backpressure, versioned deployments, logging/metrics, and a budget**. Verify the entire journey **event emitted → FC accepted → handler processed → output confirmed → errors have a recovery path** before moving a serverless pipeline into production.
