# Retries, Execution Failures, and Idempotent Function Design on Alibaba Cloud

## 1. Context: One Event Can Cause Business Logic to Run Twice

An enterprise runs an Orders application on Alibaba Cloud. When a customer uploads an invoice to Object Storage Service (OSS), an event invokes **Function Compute (FC)** to validate it, generate a thumbnail, and save the outcome. On one run, the function writes the thumbnail successfully but loses database connectivity before recording `SUCCEEDED`. FC treats the execution as failed and may redeliver the same event. If the function simply does "process → save file → write DB," the next run risks overwriting files, creating multiple OSS versions, or sending duplicate notifications.

The stakes are even higher for payments: a function calls a payment gateway, succeeds, and times out before receiving the response; unconditional retries can double-charge the customer. In serverless systems, **retries protect availability, whereas idempotency protects business correctness across retries and duplicate events**.

In the **Serverless and Application Platforms** chapter of **CLOUD_PROVIDERS_ALIBABA**, this lesson uses **Function Compute 3.0**, OSS, EventBridge, Simple Message Queue (MNS), RDS, RAM, and Simple Log Service (SLS) to design fault-tolerant, secure, and cost-controlled workflows. Code and schema snippets are for study; before production, verify against your active runtime, APIs, and account permissions.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish errors **before event admission**, errors **inside the runtime**, errors **delivering results/callbacks**, and **downstream system** errors.
2. Compare retries across FC synchronous invocations, asynchronous invocations, and triggers/event streams.
3. Explain why at-least-once delivery forces functions to handle duplicates and ambiguous timeouts.
4. Define **business-stable idempotency keys**, payload hashes, and key retention scopes.
5. Use **unique constraints**, transactions, leases/fencing tokens, and durable state to prevent races between concurrent executions.
6. Design safe side effects across OSS, RDS, and payment APIs while recognizing local transaction boundaries.
7. Configure async retries, message lifetimes, Task Mode, success/failure destinations, and dead-letter handling.
8. Operate via logs, traces, metrics, alerts, controlled re-drives, and fault-injection labs.

**Core message:** Do not try to make the network "deliver exactly once"; assume the same event can arrive multiple times and design so **final observable business state stays unchanged under duplicate processing**.

## 2. Foundations: Retries, At-Least-Once, and Idempotency

### 2.1. What Is a Retry?

A **Retry** repeats an operation after an error or an unconfirmed outcome—for example, OSS temporarily returning 503, RDS timing out, FC throttling, or EventBridge failing to reach a target. Retries raise completion odds without proving the earlier attempt had zero effect.

Some failures are transient, while others are permanent. Blindly retrying `AccessDenied` or malformed inputs wastes money and builds queue backlogs.

### 2.2. What Is Idempotency?

For an operation `f`, idempotency means:

```text
f(f(x)) = f(x)

Idempotent example:
SET order.status = PAID  (when state transitions are guarded)
    -> running again with the same paymentId does not charge twice

Non-idempotent example:
INSERT INTO payments(amount=100)
    -> running twice can create two payment transactions
```

In event-driven systems, the practical goal is **one observable business outcome per idempotency key**, rather than ensuring physical handler code executes strictly once. CPU work, logs, OSS reads, or pre-commit steps **may still execute multiple times**.

### 2.3. Three Delivery Semantics

| Semantic | Meaning | Risk example |
| --- | --- | --- |
| At-most-once | Events may be lost, never redelivered | Function fails to run and event is never retried |
| At-least-once | System redelivers when success is uncertain; duplicates possible | Order processed twice if unguarded |
| Exactly-once effect | **Business outcome** does not repeat when input is redelivered | Requires unique keys, transactions/idempotent downstreams |

Per Function Compute security documentation, **asynchronous invocations are processed with an at-least-once guarantee**. Never assume exactly-once from event ordering, RequestId, or process memory. Even synchronous calls that FC does not auto-retry can still be resent by **clients, gateways, or end users**.

### 2.4. Three Scenarios Requiring Different Thinking

| Scenario | What could happen | Defense |
| --- | --- | --- |
| Failure before doing anything | Safer to retry | Backoff, retry caps, root-cause checks |
| Side effect succeeded, response lost | Retry risks repeating the side effect | Cross-service idempotency key and state verification |
| Two concurrent runs on the same key | Both see "not done yet" if only doing SELECT then INSERT | Unique constraints, atomic claims, locks/fencing |

## 3. Synchronous vs. Asynchronous Invocation: Who Owns Retries?

FC supports synchronous and asynchronous calls. Error sources, responses, and retry ownership **differ by invocation path**.

| Dimension | Synchronous invocation | Asynchronous invocation |
| --- | --- | --- |
| Mechanism | Client waits for handler to finish and returns response | FC queues request internally and returns acceptance |
| Response meaning | Outcome or error of current run | **Accepting the request does not mean the handler succeeded** |
| FC auto-retries handler errors? | **No** | **Yes** for eligible error types, per async config |
| External retries | SDK/client, HTTP gateway/trigger, or operator may retry | Producer/trigger may duplicate beyond FC internal retries |
| Completion tracking | Direct response and traces | Monitoring, async events, destination callbacks, Task Mode |
| Suited for | APIs needing immediate responses | Image processing, ETL, exports, webhook post-processing |

FC **HTTP triggers** run **synchronously** unless specified otherwise; clients can request async via `X-Fc-Invocation-Type: Async`. When FC accepts an async HTTP call, it returns **202 Accepted**: this proves receipt only, not business status `SUCCEEDED`.

### 3.1. Synchronous Errors and Blind Retry Risks

```text
Client -- POST /pay --> FC handler
                           |
                           +--> Payment API: charge succeeds
                           |
                           +--> FC timeout / response socket drops

Client sees timeout -> resends POST
                           |
                           +--> without idempotency: charged twice!
```

FC **does not auto-retry synchronous invocations**, yet clients still implement their own retries for transient errors. Critically, a `timeout` is an **ambiguous outcome**, never proof that an operation failed to happen.

### 3.2. Async Errors and Duplicate Events

```mermaid
flowchart TD
    EVT["Producer / OSS / EventBridge"] --> Q["FC async queue"]
    Q --> RUN["Handler attempt 1"]
    RUN --> SIDE["Write OSS / DB / API"]
    SIDE --> ERR{"Handler completed?"}
    ERR -->|Yes| OK["Succeeded + optional OnSuccess"]
    ERR -->|No| RETRY["Retry per policy and TTL"]
    RETRY --> RUN2["Handler attempt 2: may receive event again"]
    RUN2 --> GUARD["Idempotency guard / read state"]
    GUARD --> FIN["Skip duplicate side effect; finish"]
    RETRY --> EXHAUST["Retries or TTL exhausted"]
    EXHAUST --> FAIL["Failure destination / DLQ if configured"]
```

For retries, treat **FC async queue**, **trigger delivery**, **application orchestrator**, and **downstream SDKs** as distinct layers. Never multiply retry counts across layers to claim an event runs exactly N times; permanent errors drop earlier and TTLs can expire first.

## 4. Function Compute Retry Policy and 2026 Limits

Per FC documentation updated April–October 2026, **asynchronous invocation** behaves as follows:

| Error class | FC behavior | Cost/notes |
| --- | --- | --- |
| `HandledInvocationError`, `UnhandledInvocationError` | Retries **up to 3 times by default** after failure; configurable from **0 to 8 retries** | Each handler execution can be billed |
| Exceeded concurrency limit | FC retries for up to **5 hours** with exponential backoff starting at 0.5 s per docs | Throttled attempts before execution are not billed as invocations |
| Internal error | Retry mechanism table states **no retry** on this branch | Infrastructure investigation, Alibaba Cloud support |
| Insufficient FC resources | Per retry table, no retry on this branch | Review quotas, Region, resource options |
| Message TTL expired | Event discarded/Expired per Task Mode and callbacks | Stops retrying |

**FC 3.0 async configuration:** `maxAsyncRetryAttempts` sets post-error retries (**0–8**, default **3**). `maxAsyncEventAgeInSeconds` sets message lifetime (**1–604,800 seconds**, default **86,400 seconds** = 24 hours). Confirm exact API and account limits before deploying.

### 4.1. Console: Updating Async Policy

1. Open **Function Compute Console → Functions**, select Region and function.
2. Open **Tasks / Task Mode** and async configuration sections per current UI.
3. Set **Maximum Retries** and **Maximum Message Lifetime**; verify the targeted version/alias.
4. Enable a **failure destination** when critical data cannot be dropped; define ownership and replay.
5. Deploy config, verify readback values, and watch metrics during controlled error tests.

**Policy example (descriptive YAML, NOT directly applicable config):**

```yaml
function: orders-report-worker
invocationType: Async
asyncPolicy:
  maxAsyncRetryAttempts: 2       # illustrative; map to actual API fields
  maxAsyncEventAgeInSeconds: 3600
  onFailure: mns-queue-or-eventbridge-target
  onSuccess: audit-or-notification-target
```

Avoid two mistakes: `maxAsyncRetryAttempts=2` does not mean two total attempts, and `Maximum Message Lifetime` is not the run-time limit for a **single** invocation. Function execution timeout is configured separately.

### 4.2. Retries Always Have Deadlines and Bounds

If each attempt has timeout `T` and retries `R`, total duration can approach `(R+1)×T` plus queuing/backoff; actual TTL, quotas, and trigger policies alter the total. If a request needs results within 2 minutes, do not set a 24-hour queue TTL and assume the user will wait.

## 5. Trigger/EventBridge Retries Differ from FC Handler Retries

**There is no single retry policy across all triggers.** Specifically:

- **Native OSS trigger:** object events deliver to FC under OSS/FC rules; verify delivery and source retries.
- **EventBridge-integrated trigger:** EventBridge has its own **delivery-to-target** retries, fault tolerance, and DLQs. EventBridge event stream docs note Backoff Retry (e.g., 3 retries at 10–20 s intervals) and Exponential Decay (up to 176 retries over one day).
- **FC async invocation:** once FC queues the event, handler failures trigger FC's own retry policy.
- **HTTP client/SDK:** caller code decides when to retry.
- **MNS/RocketMQ/Kafka:** queue consumers manage acks, visibility timeouts, delivery retries, and DLQs per product.

### 5.1. Two Layers That Must Not Be Conflated

```text
EventBridge event stream
     |
     | 429 / 5xx calling FC endpoint
     |   -> EventBridge delivery retry
     v
FC accepts async event successfully
     |
     | FC handler queries RDS and throws exception
     |   -> FC async retry
     v
Handler may run multiple times for the same event
```

If EventBridge delivers successfully (FC accepted) and the handler later throws, **do not assume EventBridge still views it as a delivery failure to retry**: for async, track at the FC layer. On sync triggers, logic errors can trigger source-level retries per product docs. Check each trigger's **Invocation Method**.

### 5.2. Choosing Retry Behavior by Failure Type

| Failure | Retry? | Handling |
| --- | --- | --- |
| HTTP 429/FC throttling | Bounded, backoff+jitter | Lower concurrency, request quota raise, limit batch size |
| OSS/RDS 503, transient network reset | Bounded | Explicit timeouts, backoff, verify idempotency |
| Invalid JSON schema / missing required field | **Do not auto-retry repeatedly** | Flag data error, send to failure destination/DLQ |
| Missing RAM permissions (`AccessDenied`) | Generally no until config fixed | Alert and fix policy instead of looping endlessly |
| Object deleted/moved before processing | Business-dependent | Verify version, handle out-of-order/stale events |
| Payment API timeout after sending charge | **Only via same idempotency key/downstream semantics** | Query transaction state before issuing a new charge |
| Incompatible code logic bug | Do not retry as-is | Roll back function version/alias or patch bug |

## 6. Classifying Execution Errors: Where It Broke, Who Owns It

| Layer | Error examples | Signals | Where to investigate |
| --- | --- | --- | --- |
| Producer/trigger | OSS prefix mismatch, bad event source role | Zero invocations visible | Trigger settings, EventBridge, role, region |
| Admission/queue | Payload too large, bad signature, queue TTL expired | FC rejects or event Expired | HTTP status, RequestId, TTL, quotas |
| Initializer | RDS connect failure, broken package | Handler logic never starts | Initializer logs, networking, secrets |
| Runtime/handler | Null pointer, bad input, OOM, timeout | `Handled/UnhandledInvocationError`, error logs | Code, resource metrics, tracebacks |
| Downstream dependency | RDS deadlock, OSS timeout, payment 503 | Service API errors, 5xx, high latency | RDS/OSS/third-party traces |
| Resource/throttling | FC capacity, instance concurrency quota | 429/ResourceExhausted/throttles | FC Quota Center, reserved/on-demand concurrency |
| Destination callback | RAM lacks permissions, deleted MNS queue, size limit | DestinationInvocationErrors | Callback config, logs/metrics |
| Business logic | Wrong amount written, duplicate invoice, stale event | Handler may still return success | Business invariants, DB constraints/audits |

Key distinctions:

- **Function execution success** does not mean **business success**. Returning `200 OK` without committing data stops FC from retrying.
- **Returning an error JSON response** may not signal an invocation failure to the runtime. Separate business responses from runtime exceptions per handler contract.
- **Failing after a side effect occurs** carries the highest duplicate risk because FC sees a failure while the downstream already committed.

### 6.1. Timeouts and Cold Starts

`Function time out after...` happens when code exceeds configured timeout, RDS/OSS stalls, or work is CPU-heavy. Review execution timeout, downstream connect/read timeouts, and memory/CPU. While FC supports high max runtime timeouts in docs, **never crank timeouts to the maximum to hide infinite loops**. Timed-out invocations can leave external side effects committed; never delete an idempotency record merely because no response arrived.

### 6.2. Throttling Cannot Be Fixed by Adding Retries

Concurrent invocations roughly equal:

```text
Concurrency ≈ request_rate (RPS) × execution_duration (seconds)
```

When execution slows down due to sluggish downstreams, concurrency climbs. Cap function concurrency, use queues/backpressure, and monitor RDS connections. FC quotas vary by Region, config, and Quota Center; never assume uniform numbers across accounts.

## 7. Architecture Example: OSS Upload → FC → Thumbnail → RDS

Design:

```mermaid
flowchart TD
    UP["Uploader"] --> SRC["OSS: incoming/"]
    SRC --> EVT["OSS trigger or EventBridge"]
    EVT --> FC["Function Compute async handler"]
    FC --> DB["RDS idempotency ledger"]
    FC --> IMG["Read source object by VersionId"]
    IMG --> OUT["OSS: processed/ thumbnail"]
    OUT --> DB
    FC --> LOG["SLS + CloudMonitor"]
    FC --> DEST["OnFailure -> MNS/EventBridge"]
    DEST --> OPS["Operator / safe re-drive"]
```

### 7.1. Business Contract Event

```json
{
  "eventId": "evt-example-001",
  "eventType": "ObjectCreated",
  "bucket": "orders-lab-input",
  "objectKey": "incoming/order-1001.jpg",
  "versionId": "sample-oss-version",
  "contentHash": "sha256-example",
  "operation": "thumbnail-v2",
  "jobId": "job-1001-v2"
}
```

This JSON is an **app-normalized envelope**, not a mandatory native OSS or EventBridge format. Handlers must parse the **actual trigger format**, URL-decode object keys per encoding rules, and validate `bucket`, prefix, and permissions. When OSS Versioning is enabled on the source bucket, read using VersionId to fetch the exact version that emitted the event rather than a newer overwrite.

### 7.2. Dangerous Crash Timing

```text
FC attempt #1:
  1. INSERT ledger: PROCESSING
  2. GET OSS source
  3. PUT thumbnail -> OSS succeeds
  4. CRASH before UPDATE ledger to SUCCEEDED

FC retry #2:
  1. Sees ledger not SUCCEEDED
  2. Must verify output already exists with matching hash; skip duplicate write
  3. Only when state verified, commit SUCCEEDED
```

This relies on passing **the exact same jobId/operation/version** across requests, ledger rows, output keys, and logs. Generating a fresh random idempotency key **every time the handler starts** is useless because retries get new keys.

## 8. Designing Idempotency Keys: Stable, Scoped, Collision-Resistant

### 8.1. Right Key per Business Flow

| Operation | Recommended idempotency key | Avoid |
| --- | --- | --- |
| Thumbnail for one OSS object version | `tenantId + bucket + key + VersionId + transformVersion` | `bucket+key` alone if objects are overwritten and each version needs processing |
| Invoice generation | `tenantId + orderId + invoiceRevision` | FC RequestId, timestamps |
| Payment | `tenantId + paymentIntentId + operation=charge` | Random UUID per retry |
| Webhook sync | Provider event ID + tenant + event type | Full body hash if provider alters irrelevant fields |
| Batch ETL | Dataset ID + batch ID + pipeline version | Container instance ID |
| Scheduled report | Report type + business date + timezone + revision | Actual FC execution timestamp |

**VersionId may be absent or null** on buckets without OSS Versioning; in that case use producer-assigned identifiers or content snapshots so keys don't silently change before processing. Never assume ETag is always MD5: multipart uploads and encryption change ETag semantics.

### 8.2. Rules for Good Keys

1. **Stable:** all retries of the **same business action** carry the identical key.
2. **Scoped:** namespace by tenant, event type, and environment so orders never collide.
3. **Payload-bound:** store `payload_hash`; reusing an old key with different input must raise a conflict error instead of silently returning stale results.
4. **Version-aware:** if "reprocess with algorithm v3" is a distinct action, include `transformVersion=v3`.
5. **Retention-aware:** keep ledger entries at least across retry windows, DLQ re-drives, and client retry horizons; pruning too early allows duplicates days later.
6. **Privacy-safe:** keep emails, card numbers, and raw PII out of keys/logs; hash/HMAC sensitive identifiers.

**Never use FC RequestId as a default business idempotency key.** Retried events generate fresh invocations, whereas one business action needs one constant key. `TaskID` in Task Mode helps **deduplicate task submissions**, yet cannot replace business-layer deduplication across retries or distinct TaskIDs.

## 9. Persisting Idempotency State: RDS, Unique Constraints, and State Machines

**Never rely solely on an in-memory Set/cache inside one FC instance.** Instances are created, reused, and scaled horizontally; consecutive events have no guarantee of hitting the same process.

### 9.1. Durable Ledger Model

Sample **MySQL 8 on RDS** schema (architectural pattern for discussion only):

```sql
CREATE TABLE function_jobs (
  idem_key       VARCHAR(191) NOT NULL PRIMARY KEY,
  payload_hash   CHAR(64) NOT NULL,
  status         ENUM('PROCESSING', 'SUCCEEDED', 'FAILED_PERMANENT')
                     NOT NULL,
  lease_owner    VARCHAR(80) NULL,
  lease_until    DATETIME(6) NULL,
  fencing_token  BIGINT NOT NULL DEFAULT 0,
  result_uri     VARCHAR(1024) NULL,
  error_code     VARCHAR(100) NULL,
  updated_at     TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                     ON UPDATE CURRENT_TIMESTAMP(6),
  created_at     TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);
```

| Field | Purpose |
| --- | --- |
| `idem_key` | Unique PK: enforces one logical job |
| `payload_hash` | Blocks reusing the same key with different inputs |
| `status` | PROCESSING, SUCCEEDED, or terminal non-retryable failure |
| `lease_owner` | Attempt/worker identifier currently holding execution rights |
| `lease_until` | Lease expiration time, allowing recovery of crashed jobs |
| `fencing_token` | Monotonic counter incremented per takeover, blocking stale workers from committing |
| `result_uri` | URI of produced output, returned on duplicate calls |
| `error_code` | Business failure classification when halting retries |

A schema alone does not prevent races or protect downstreams. Acquire **leases and transition states atomically** via transactions/conditional `UPDATE`s checking affected row counts. Never hold an RDS transaction open across multi-second OSS or payment API calls.

### 9.2. Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: first claim / transaction
    PROCESSING --> SUCCEEDED: side effect verified + conditional commit
    PROCESSING --> PROCESSING: lease timeout / new fencing token
    PROCESSING --> FAILED_PERMANENT: invalid input / business rejection
    SUCCEEDED --> SUCCEEDED: duplicate returns previous result
    FAILED_PERMANENT --> FAILED_PERMANENT: duplicate returns known error
```

When a handler hits a **transient error**, leave the ledger in `PROCESSING` until lease expiry (or record a retryable state) and rethrow so FC retries. Catching errors and returning success stops FC from retrying unfinished jobs. On permanent errors, persist structured error state and trigger alerts—never hide failures behind `return {ok:true}`.

## 10. Claim → Execute → Commit Algorithm Against Concurrent Duplicates

### 10.1. Transaction-Safe Pseudocode

```text
handle(event):
    key = buildStableKey(event)
    digest = hashCanonicalInput(event)
    owner = uniqueAttemptId()

    BEGIN short DB transaction:
      INSERT ledger(key,digest,PROCESSING,owner,lease_until,fence=1)
        IF NOT EXISTS
      SELECT ledger WHERE key = ? FOR UPDATE
      IF digest differs:
          ROLLBACK; reject conflict
      IF status == SUCCEEDED:
          COMMIT; return saved result
      IF status == FAILED_PERMANENT:
          COMMIT; return known permanent failure
      IF active lease belongs to another attempt:
          COMMIT; return "in progress" or retry later
      IF stale lease:
          update owner, lease_until and increment fencing_token
    COMMIT

    # Never hold DB transaction open across external I/O.
    source = loadExactInputVersion(event)
    result = performIdempotentWork(key, source)

    BEGIN short DB transaction:
      UPDATE ledger SET status=SUCCEEDED, result_uri=result.uri
       WHERE key=? AND owner=? AND fence=? AND status=PROCESSING
      IF affected_rows != 1:
          ROLLBACK; do not claim success, reconcile external result
    COMMIT

    return result
```

This is **pseudocode**, not runnable MySQL/FC SDK code. In real implementations, `owner`, lease, and fencing token must be updated **atomically** in row-locked transactions, and waiting attempts need a backoff strategy. `SELECT ... FOR UPDATE` protects only the short DB transaction; it does not replace downstream idempotency.

### 10.2. Why Are Fencing Tokens Needed?

Suppose attempt A holds a 60-second lease and pauses on a downstream timeout. After 60 seconds, attempt B takes over and processes the job. Then A wakes up, still believing it owns the lease, and writes its result. Checking only lease timestamps or a `PROCESSING` flag lets A overwrite newer state.

A **fencing token** increments on every takeover—say A got `token=4`, B got `token=5`. All DB commits enforce `token=5` after takeover. For non-DB side effects (OSS/payments), downstreams must support **idempotency keys, conditional writes, or version checks**; RDS fencing **cannot stop** an already-dispatched OSS request finishing late.

### 10.3. Ledger TTL Is Not FC Queue TTL

`maxAsyncEventAgeInSeconds=3600` caps message age in FC's queue; how long the ledger stays is a **business retention policy**. If operators can re-drive from a DLQ 7 days later, deleting ledger rows after one hour breaks duplicate protection. Size retention to cover max retry window + buffer + replay horizon + compliance rules.

## 11. Truly Idempotent Side Effects: OSS Output, RDS State, and Payments

### 11.1. OSS: Verifiable Output Keys on Retry

Suppose input is `incoming/order-1001.jpg` version `versionId=A`, transform `thumb-v2`. Derive the output key from business identity:

```text
input:  oss://orders-lab-input/incoming/order-1001.jpg?versionId=A
job:    tenant-1:order-1001:A:thumb-v2
output: oss://orders-lab-output/processed/tenant-1/order-1001/A/thumb-v2.jpg
```

Before reprocessing, verify whether output already exists with **metadata/checksums or DB state proving matching input/transform version**. If complete, return the existing result URI; if partial or invalid, run cleanup/reconciliation. Never write outputs into the same `incoming/` prefix triggering the function, or it will self-trigger in a loop.

**Safer upload strategy:** write to immutable keys; use conditional writes **when supported by OSS SDK/API and current rules**, or write to a staging key and promote via a transaction-controlled RDS status record. Never assume PUT to the same key is exactly-once: OSS Versioning creates new versions even for identical bytes.

### 11.2. RDS: Enforcing Business State via Unique Constraints

Example invoices table:

```sql
CREATE TABLE invoice_revisions (
  tenant_id   VARCHAR(64) NOT NULL,
  order_id    VARCHAR(64) NOT NULL,
  revision    INT NOT NULL,
  object_key  VARCHAR(512) NOT NULL,
  content_sha CHAR(64) NOT NULL,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (tenant_id, order_id, revision)
);
```

A function may execute twice, yet inserting `(tenant_id, order_id, revision)` succeeds **only once**. On duplicate-key errors, read the existing row and **compare payload hashes**; do not blindly treat all duplicate keys as success if contents differ. Across multiple tables, commit inside one transaction.

### 11.3. Payments: Requiring Provider-Side Idempotency

Having a `SUCCEEDED` ledger in RDS **cannot** protect a charge if the HTTP call reached the payment gateway and the response dropped. The gateway must support provider-specific idempotency keys or status lookup by `paymentIntentId`. Without that, implement reconciliation/outbox workflows and manual ops tooling rather than retrying charges blindly.

### 11.4. Outbox When Updating Both DB and Publishing Events

```text
RDS transaction:
   UPDATE order -> PAID
   INSERT payment_event_outbox(id=paymentIntentId) in same transaction
   COMMIT

Outbox worker/publisher:
   read unpublished rows
   emit event with stable eventId
   mark sent / retry

Consumer:
   deduplicate by eventId in durable ledger
```

**Outbox binds DB state and publish intent inside one transaction**; broker delivery remains at-least-once, so consumers still need idempotency. Never chain external API calls and RDS commits expecting automatic distributed ACID transactions.

## 12. FC Task Mode: Preventing Duplicate Submissions and Tracking Lifecycles

For **asynchronous tasks**, FC exposes detailed lifecycle states for querying/stopping and supports `TaskID`:

```text
Enqueued -> Processed -> Running -> Succeeded
                          |
                          +--> Retrying -> Running
                          |
                          +--> Failed / Stopped / Expired / Invalid
```

Per FC docs updated **2026-08-04**:

- `GetAsyncTask` and `ListAsyncTasks` inspect task status, logs, and metadata as supported.
- Setting header `x-fc-async-task-id` to a **stable ID across submissions** deduplicates task creation. FC can return **409** on duplicate TaskID submissions.
- Task records remain queryable for **7 days** after creation per current limits. Do not treat them as a long-term idempotency ledger.
- Task Mode fits workflows needing lifecycle tracking/control, though docs note added latency and throughput limits; do not enable it needlessly on ultra-low-latency endpoints just for TaskID.

**Important:** `TaskID` prevents duplicate **task submissions**, not duplicate side effects inside retries or events resubmitted under different TaskIDs. Business keys and downstream idempotency remain mandatory.

### 12.1. Async HTTP Request with TaskID Example

```bash
# Example endpoint, NOT a live URL.
# Function / HTTP trigger must exist, be auth-protected, and have Task Mode enabled.
curl -X POST "https://fc-example.invalid/process" \
  -H "Content-Type: application/json" \
  -H "X-Fc-Invocation-Type: Async" \
  -H "X-Fc-Async-Task-Id: tenant-1-order-1001-thumb-v2" \
  -d '{"jobId":"job-1001-v2","objectKey":"incoming/order-1001.jpg"}'
```

The `.invalid` suffix prevents accidental production calls. **Never put sensitive PII in TaskIDs**, since IDs surface in logs/metrics. When retrying after client timeout, resend the **exact same TaskID and payload**; if you receive 409, **query the existing task's status** instead of generating a new TaskID immediately.

## 13. Result Destinations, Failure Destinations, and Dead-Letter Queues

An async function can exhaust all retries and still fail. Without capturing failed outcomes, critical events can be dropped with no recovery path. FC supports configuring **asynchronous result callbacks** to targets like **Simple Message Queue (formerly MNS)**, **Function Compute**, **EventBridge**, or **ApsaraMQ for RocketMQ 4.0** per product limits.

### 13.1. OnSuccess and OnFailure

```text
FC async invocation
  |
  +-- Handler success -------------------> OnSuccess destination
  |                                         -> audit/notification
  |
  +-- Failed after retry policy / TTL ---> OnFailure destination
                                            -> queue / event bus
                                            -> triage / controlled re-drive
```

**OnFailure does not automatically fix errors.** It saves failure context for operators or recovery workflows; it does not mean the system auto-replays the business operation. If the failure destination is another function, it must also be idempotent and loop-free.

Typical FC callback payload:

```json
{
  "timestamp": 1660120276975,
  "requestContext": {
    "requestId": "example-request-id",
    "functionArn": "acs:fc:cn-hangzhou:123456789:functions/orders-worker",
    "condition": "FunctionResourceExhausted",
    "approximateInvokeCount": 3
  },
  "requestPayload": "{\"jobId\":\"job-1001-v2\"}",
  "responseContext": {
    "statusCode": 200,
    "functionError": "UnhandledInvocationError"
  },
  "responsePayload": ""
}
```

This is an **abbreviated illustrative payload** matching FC callback docs; ARNs, accounts, and states are examples. `approximateInvokeCount` tracks delivery attempts, not business attempt counters. When targeting EventBridge, the event is wrapped inside CloudEvents structure.

### 13.2. Callbacks Can Fail Too

When delivering to a destination, **5xx** errors may be retried by FC with exponential backoff (docs cite up to about 30 minutes). **4xx** errors from missing permissions, invalid endpoints, or oversized payloads cannot recover via retries.

Destination payload limits depend on target service; FC docs state:

| Destination | Documented payload limit | Tip |
| --- | --- | --- |
| Simple Message Queue / MNS | 64 KB | Send IDs, reason, and pointer to large data |
| EventBridge | 64 KB | Keep event envelope compact; never embed files |
| Function Compute | Per FC runtime/request limit | Avoid infinite function recursion |
| ApsaraMQ RocketMQ 4.0 | 4 MB | Check edition: 5.0 unsupported for this destination type |

**Do not make the failure destination your sole visibility channel.** Enable `DestinationInvocationErrors` metrics, log callback errors, and maintain an independent status ledger.

### 13.3. Distinguishing EventBridge Event Stream DLQs

EventBridge **retry & dead-letter queues** handle failures **delivering events to targets**. In event streams:

- **Backoff Retry:** short retry policy, e.g., 3 times at 10–20 s intervals.
- **Exponential Decay Retry:** longer retry policy, up to 176 attempts over 24 hours.
- **Fault tolerance allowed:** after exhausting retries, route to DLQ if configured, otherwise discard.
- **Fault tolerance prohibited:** pauses the stream until the issue is resolved per policy.

Never conflate **EventBridge DLQ** with **FC OnFailure destination**: one stores delivery failures before the target accepts the event; the other stores execution failures after FC accepts the request and exhausts its retry policy. Critical systems monitor **both**.

## 14. Handling Permanent Errors: Stop Wasted Retries Without Hiding Failures

Errors such as unsupported image formats, missing mandatory business fields, or canceled orders **will never succeed by replaying the identical payload**. Achieve two goals:

1. Stop automatic infinite retries on these errors.
2. Preserve enough context to fix inputs or investigate causes.

Approaches:

- **Reject upstream before invoking FC** at the API/producer when detectable immediately.
- **Inside the handler**, transactionally mark `FAILED_PERMANENT`, log a safe reason, and **write an outbox event to route to quarantine/DLQ**. After committing, returning infrastructure success avoids pointless retries while business state explicitly shows failure.
- To let **FC emit OnFailure** via thrown exceptions, accept the configured retry attempts before OnFailure fires; document this policy clearly so business failures aren't silently swallowed.
- For fixable input errors, operators issue an approved **revision or replay action** with a tracked revision key rather than mutating payloads under an existing idempotency key.

**Warning:** `return {"ok": false}` does not necessarily mark the FC invocation failed—it often looks like **handler success** returning a JSON body. Depending on runtime and invocation mode, separate **exceptions that trigger FC retries** from **business failures recorded in the ledger**.

### 14.1. Response Contract That Preserves Error Visibility

```json
{
  "jobId": "job-1001-v2",
  "businessStatus": "FAILED_PERMANENT",
  "errorCode": "UNSUPPORTED_IMAGE_FORMAT",
  "retryable": false,
  "correlationId": "corr-001"
}
```

This is a **business schema** for DB/quarantine and status queries, not a built-in FC response protocol. Keep raw stack traces and access tokens out of user-facing responses.

## 15. Idempotent Python Handler Example – Components to Implement

The snippet below is **structured Python pseudocode**, not a directly deployable function. Modules `ledger`, `oss`, `outbox`, and `validation` are interfaces you must implement with RDS transactions, OSS SDKs, secret management, and proper retry primitives—never replace them with an in-memory `dict` in production.

```python
def handler(event, context):
    # event is normalized from native OSS / EventBridge in a separate adapter.
    cmd = validation.parse_and_validate(event)

    # Stable across retries; never use context.request_id as business key.
    idem_key = validation.make_key(
        cmd.tenant_id,
        cmd.bucket,
        cmd.object_key,
        cmd.version_id,
        cmd.transform_version,
    )
    payload_hash = validation.hash_canonical(cmd)

    # claim() must be an atomic transaction with unique index + lease/fence.
    claim = ledger.claim(idem_key, payload_hash, context)

    if claim.kind == "ALREADY_SUCCEEDED":
        return {"jobId": idem_key, "result": claim.saved_result}

    if claim.kind == "CONFLICTING_PAYLOAD":
        raise validation.InvalidIdempotencyReuse(idem_key)

    if claim.kind == "FAILED_PERMANENT":
        return {"jobId": idem_key, "status": "FAILED_PERMANENT"}

    if claim.kind == "IN_PROGRESS_ELSEWHERE":
        # Wait/defer or raise transient error for bounded FC retry.
        raise validation.BusyRetryable("Another attempt owns the lease")

    owner, fence = claim.owner, claim.fencing_token
    try:
        # Read exact input version, not arbitrary current object.
        src = oss.get_exact_source(cmd)
        validation.verify_source_hash(src, cmd.content_hash)

        target_key = validation.deterministic_output_key(cmd)

        # Require conditional write / idempotent publish + verification.
        result = oss.ensure_output(target_key, src, cmd.transform_version)

        # Only latest owner/fence may commit SUCCEEDED state.
        accepted = ledger.complete_if_owner(
            idem_key, owner, fence, result.object_uri, result.checksum
        )
        if not accepted:
            raise validation.StaleAttempt("Lease already transferred")
        return {"jobId": idem_key, "status": "SUCCEEDED",
                "result": result.object_uri}

    except validation.PermanentInputError as err:
        # Transaction records FAILED_PERMANENT + alert outbox atomically.
        ledger.fail_permanently_with_outbox(idem_key, owner, fence, err.code)
        return {"jobId": idem_key, "status": "FAILED_PERMANENT"}

    except Exception:
        # Do not delete ledger; do not fake success.
        # FC async may retry; next run reconciles OSS/DB to avoid duplicates.
        raise
```

### 15.1. Critical Details to Implement Properly

- `claim`: unique key + transaction + lease + fencing; never unlocked `SELECT` then `INSERT`.
- `ensure_output`: if output exists, **verify matching input/version/hash** before declaring done. Never mask an unrelated file colliding on the key.
- `complete_if_owner`: conditional update asserting `affected_rows == 1`.
- `fail_permanently_with_outbox`: commit failure state and audit/quarantine outbox event in one DB transaction.
- When crashes occur between OSS writes and DB commits, the next attempt must run **reconciliation** instead of blindly re-uploading or double-charging.
- Across lease takeovers, downstreams still need their own idempotency/compare-and-set; DB fencing only guards DB state.
- Do not persist `context.request_id` as a long-lived owner across lifecycles; generate a service-scoped attempt ID to distinguish retries.

### 15.2. Why Not Span One Transaction Across OSS APIs?

Holding `BEGIN ... COMMIT` open across OSS transfers or payment API calls causes long row locks, deadlocks, pool exhaustion, and collapsed throughput. RDS transactions **cannot span OSS**. Use **short DB transactions + deterministic outputs + reconciliation**, or sagas/outboxes with proper compensation.

## 16. SLS, CloudMonitor, and Correlation IDs: Tracing Every Attempt

Functions that retry must emit clear evidence answering: "Which event arrived twice? Which attempt handled it? Did the side effect commit? Is a replay needed?"

### 16.1. Structured Logs

Log these fields per attempt (never secrets):

```json
{
  "timestamp": "2026-11-29T02:15:00Z",
  "service": "orders-image-worker",
  "environment": "lab",
  "eventId": "evt-example-001",
  "idempotencyKeyHash": "redacted-key-digest",
  "taskId": "task-example-001",
  "fcRequestId": "req-example-991",
  "attempt": 2,
  "fencingToken": 5,
  "phase": "reconcile-output",
  "businessState": "SUCCEEDED",
  "downstream": "OSS",
  "latencyMs": 145,
  "errorCode": null
}
```

**Distinguish three IDs:**

- `eventId`: producer/trigger event ID, useful for root causes and duplicate deliveries.
- `taskId`: prevents duplicate submissions in FC Task Mode when kept stable.
- `fcRequestId`: locates a single invocation in Alibaba Cloud/SLS; **never substitute for business keys**.

Multiple retries of one job get different RequestIds; carry the same `jobId` end to end. Avoid logging raw payloads holding PII, card details, AccessKeys, or active signed OSS URLs.

### 16.2. Metrics to Monitor

| Group | Signals | Action when threshold breached |
| --- | --- | --- |
| FC runtime | Invocation failures, timeouts, duration p95/p99, memory/OOM | Inspect code, resources, dependencies |
| Async queue | Processing latency, backlog, event age, Expired/discarded | Raise capacity, fix consumers, check TTL |
| Concurrency | Throttles/ResourceExhausted, on-demand instance count | Quotas/limits, backpressure, reserved concurrency |
| Destinations | `FunctionDestinationErrors`, `FunctionDestinationSucceed` | Fix permissions/targets, retain events and replay |
| Business ledger | Stale PROCESSING leases, conflicting payloads, duplicates suppressed | Alert reconciliation, check keys and races |
| Downstream | RDS deadlocks/connection caps, OSS 5xx, payment timeouts | Backoff, rate limits, transaction tuning |
| Data correctness | Duplicate charges, output hash mismatches, stale revisions | Severity-1 incident, halt replays |
| Cost | Extra attempts, queue time, SLS/OSS/MNS charges | Right-size, cap retries and log verbosity |

CloudMonitor offers **Asynchronous Invocation Processing**, **Asynchronous Invocation Processing Latency**, **Asynchronous Invocation Trigger Events**, and **Asynchronous Requests Backlogs**; UI names/aggregations vary by version. Task Mode lets you inspect `Enqueued`, `Running`, `Retrying`, `Succeeded`, `Failed`, and `Expired`.

### 16.3. Protecting Telemetry Data

SLS and ledger retention must cover forensics and retry/re-drive windows while complying with PII policies. Never leave `print(event)` in functions handling sensitive data; log hashed IDs, statuses, and error codes minimally.

## 17. Security, RAM Permissions, and Networking on Retry Paths

| Actor | Required permissions | Block |
| --- | --- | --- |
| Producer/trigger | Invoke specific FC function/alias | Calling Production accidentally or overbroad cross-account invoke |
| FC runtime role | `oss:GetObject` source prefix, `oss:PutObject` output prefix, read secret/RDS | `oss:*`, hardcoded AccessKeys, writing to input prefix |
| FC destination role | Send to approved target queue/topic/event bus | Sending callbacks to external queues or un-audited targets |
| Dispatcher/Task Mode | Invoke/query/stop tasks within scope | Arbitrary users stopping/re-driving payment jobs |
| Replay operator | Read failure destination, view ledger, resubmit events | Unbounded bulk replays, skipping payload validation |
| Security/auditor | Read logs, audit policy changes | Unlogged edits/deletes of business ledger |

**RAM and networking:** Function Compute may need VPC configuration to reach private RDS; RAM roles do not create network routes/firewalls. When secrets rotate, retries must never fall back to old package-hardcoded credentials. If OSS source/target span Regions, verify endpoints, pricing, network paths, and cross-region policies.

**Minimum security baseline:**

1. Keep source/output buckets **Private**, with non-overlapping `incoming/` and `processed/` prefixes.
2. Runtime role only reads/writes allowed objects; omit `DeleteObjectVersion` or bucket lifecycle edit rights unless required.
3. Obtain secrets via approved mechanisms (Secrets Manager/RAM Role/STS); keep out of images/source/logs.
4. Restrict the ledger RDS user strictly to required tables; isolate DB backups and audits.
5. Authenticate event producers; never let untrusted events specify arbitrary buckets, tenants, or write paths.
6. Require approval, rate limits, and dry-runs for incident replays so attackers cannot abuse retries to inflate bills.

## 18. Performance and Cost: Retries Consume Resources Too

A single event can trigger multiple function invocations, OSS GET/PUTs, RDS queries, callback messages, and logs. Total cost is not just inbound event count.

```text
Total_cost ≈ sum(billable_duration_of_each_handler_attempt × resource_rate)
           + invocation charges (where applicable)
           + OSS reads/writes/storage/transfer
           + RDS compute/connections/transactions
           + MNS/EventBridge delivery and DLQ storage
           + SLS/CloudMonitor and audit retention
```

Illustrative example: 1,000 uploads produce 1,000 async events. If 100 events hit transient errors once, retry once, and succeed, that yields **1,100 handler executions** before counting other retries, duplicates, or callbacks. Cache/memory and network behavior also affect per-attempt cost. This **is not** an official price estimate; measure real billed durations and billable invocations.

### 18.1. What to Optimize

- **Downstream timeouts shorter than function execution timeout** with an overall deadline; never let SDK calls hang until the runtime gets killed.
- **Bounded SDK retries with backoff+jitter**; avoid multiplying deep SDK retry loops inside FC retries uncontrollably.
- **Concurrency limits sized to RDS capacity**, not FC's max quota; apply queues/backpressure.
- Minimize transfer: pass object keys in events rather than embedding large images in async payloads.
- Cut redundant work via `SUCCEEDED` ledger entries and deterministic outputs rather than recomputing on duplicates.
- Enable **provisioned instances** when cold-start latency matters and budget allows; this never replaces retries/idempotency.
- Use dead-letter/quarantine queues and manual replay instead of infinite retries on bad data.
- Monitor down to **business outcomes**, not just HTTP 200 or FC Succeeded rates.

### 18.2. Preventing Infinite-Cost Trigger Loops

An OSS trigger on `incoming/` whose handler writes back into `incoming/` triggers itself endlessly. Filter **object prefix/suffix** on the trigger and write outputs to `processed/` or another bucket. Native OSS triggers require same-Region buckets and functions; EventBridge-based triggers organize routing differently—verify routes before choosing.

Never rely solely on the idempotency ledger to stop loops: every new output PUT can emit a fresh **eventId or VersionId**, minting a new business key and looping forever if trigger namespaces overlap.

## 19. Runbook When an Async Batch Keeps Failing

### Phase A — Isolate

1. Identify function name/alias, Region, trigger type, time window, business job IDs, and customer impact.
2. Inspect FC invocation metrics, async backlog, throttles, duration, failed destinations, and task events.
3. Separate admission/delivery errors, handler errors, callback errors, and business data defects.
4. If the function is double-charging, looping, or corrupting data, **pause producers/triggers or throttle concurrency** per the incident plan immediately.
5. Note image/code version, recent RAM/network/secret changes, and deploys; avoid changing multiple variables at once.

### Phase B — Preserve Evidence and Prevent Event Loss

1. Confirm failure destination/DLQ is wired properly and safely readable by operators.
2. Export ledger status breakdowns; sample events across `SUCCEEDED`, expired-lease `PROCESSING`, and `FAILED_PERMANENT`.
3. Never purge queues/ledgers/logs before reconciling; note Task Mode query history expires after 7 days per docs.
4. If message TTLs are close to expiring, plan a controlled re-drive promptly—raising TTL later will not resurrect already-Expired messages.

### Phase C — Remediate at the Right Layer

| Symptom | Check | Action |
| --- | --- | --- |
| Zero invocations | OSS trigger prefix/region/role, EventBridge route | Fix source trigger, role, or routing |
| FC 429 errors | Quotas, instance concurrency, downstream latency | Reduce rate, raise quotas appropriately, add backpressure |
| Handler timeout | FC logs, RDS/OSS latency, CPU/memory | Fix code/queries, timeouts, split job |
| OSS/RDS AccessDenied | RAM Role, bucket/RDS policies, VPC | Fix least-privilege permissions and routes |
| Permanent input errors | Schema, content hash, business rules | Quarantine + notify; stop futile retries |
| Duplicate outputs/charges | Ledger and downstream idempotency | Halt replays, reconcile, fix race |
| Task Expired | TTL, backlog, concurrency | Re-drive from durable source if data remains |
| OnFailure callback errors | `FunctionDestinationErrors`, 4xx/5xx | Fix permissions, target queue/bus, payload size |

### Phase D — Controlled Re-Drive

1. Select specific DLQ/quarantine jobs rather than blindly replaying the entire queue.
2. Check **idempotency key + payload hash** and verify whether side effects already occurred.
3. If side effects succeeded, reconcile/update the ledger per procedure; never re-issue charges.
4. When re-running, keep the same key for the same business action; if inputs were patched into a new revision, create a tracked revision key.
5. Canary a handful of events first; check job success, duplicate suppression, OSS/RDS load, and cost.
6. Throttle replay rate to fit quotas/DB capacity, pausing if metrics breach thresholds.
7. Archive RequestId, TaskID, business ID, attempt counts, decisions, and final outcomes.

### Phase E — Prevent Recurrence

Audit code, retry configs, TTLs, key normalization, DB unique constraints, lease fencing, downstream timeouts, trigger loop filters, DLQ ownership, and alert thresholds. Test fault injections in Staging before releasing fixes.

## 20. Hands-On Lab: Proving Duplicate Handling Without Double Results

### 20.1. Lab Setup

Create a **private lab OSS bucket** with `incoming/` and `processed/`, an async FC function, a lab RDS MySQL database or durable store with **atomic conditional writes**, SLS logs, and an MNS queue/EventBridge event bus as failure destination. Prepare a sample image containing no sensitive data.

Parameters:

```text
Function:          orders-thumbnail-lab
Source bucket:     orders-lab-input
Trigger prefix:    incoming/
Output bucket:     orders-lab-output
Output prefix:     processed/
Business key:      bucket + key + versionId + transformVersion
Transform version: thumb-v2
Function invoke:   Async
Retry attempts:    2 (lab illustrative)
Event TTL:         3600 s (lab illustrative)
```

Bucket/function names are **placeholders**; create resources only in authorized accounts/Regions after checking costs. Native OSS triggers require same-Region buckets and functions per docs; otherwise use a supported EventBridge route.

### 20.2. Ordered Tasks

1. **Inspect FC policy:** review sync/async modes, retry attempts, message TTL, Task Mode, and OnFailure destinations.
2. **Build ledger:** create unique keys/indexes, PROCESSING/SUCCEEDED/FAILED_PERMANENT states, lease owner/fencing token, payload hash, and result URI.
3. **Normalize events:** parse real OSS/EventBridge formats into an envelope without generating fresh keys per invocation.
4. **Upload one object:** confirm a single job executes, output is accurate, and DB shows `SUCCEEDED`.
5. **Resend duplicate events sequentially:** submit the same input 2–3 times; code may run multiple times while output/ledger keeps one business outcome.
6. **Send concurrent duplicates:** fire two requests with the same key simultaneously; unique constraints and atomic claims prevent two owners committing.
7. **Fail before side effects:** throw a transient exception during lab OSS read; verify bounded FC retries and logs.
8. **Fail after OSS PUT before DB commit:** retry must detect valid output, reconcile, and avoid duplicate side effects.
9. **Trigger permanent failure:** send a non-image file; confirm clean quarantine/error state with no retry storm.
10. **Simulate downstream timeout/throttling:** measure backoff, invocation counts, `429`/5xx handling, and queue times.
11. **Test Task Mode:** submit duplicate `x-fc-async-task-id`; inspect duplicate submission handling and `GetAsyncTask` if available.
12. **Test failure destination:** force failures past max retries in the lab; verify OnFailure carries correlation IDs and diagnostic payload.
13. **Test callback failure:** intentionally break destination permissions in the lab, observe `FunctionDestinationErrors`, then restore policy.
14. **Verify loop prevention:** upload source to `incoming/` and confirm output in `processed/` does not re-trigger the function.
15. **FinOps summary:** record attempts, billed durations, RDS/OSS requests, callback volume, and storage; propose cost optimizations.

### 20.3. Test Matrix

| ID | Scenario | Pass criterion |
| --- | --- | --- |
| T01 | Single valid event | Right output, ledger `SUCCEEDED`, queryable result URI |
| T02 | Sequential duplicate events | No unnecessary new business outputs created |
| T03 | Concurrent duplicates | Single valid claim owner; no race double-commit |
| T04 | Exception before side effect | Retried per policy, no corrupt output |
| T05 | Exception after OSS PUT | Retry detects valid output and reconciles |
| T06 | Attempt A lease expires, B takes over | Fencing token blocks stale A from overwriting B |
| T07 | Invalid input | Clear business error status and quarantine record |
| T08 | Throttle/503 failure | Bounded backoff, no retry storm |
| T09 | Duplicate TaskID submission | Duplicate submission signal returned and prior task queryable |
| T10 | Retries exhausted | OnFailure destination receives context when configured |
| T11 | Broken callback permissions | Warning metrics/logs fire, failure not lost silently |
| T12 | OSS trigger loop | `processed/` outputs do not match `incoming/` source filter |
| T13 | OSS/RDS permissions | Runtime cannot read/write outside permitted bucket/prefix/schema |
| T14 | Observability | Logs capture eventId, hashed business key, task/request/attempt IDs |
| T15 | Cost report | Compares input event counts vs. attempt counts and supporting charges |

**Deliverables:** data diagram, schema/unique constraints, idempotency key table, handler code/pseudocode, FC async/trigger/destination configs, logs/metrics, output object, T01–T15 results, and re-drive runbook. If working in a simulated environment only, mark **expected results** explicitly rather than claiming live execution.

## 21. Anti-Patterns to Avoid

| Anti-pattern | Why it fails | Do instead |
| --- | --- | --- |
| "FC async guarantees exactly once." | At-least-once; retries can repeat | Business idempotency + durable ledger |
| Using `context.requestId` as business key | Retries create distinct invocations | Stable orderId/event version + operation |
| Unlocked `if not exists: INSERT` | Two concurrent attempts race | Unique constraints/conditional claims |
| Redis `SETNX` treated as eternal completion | TTL expires, mid-step crashes, missing output URI | State machine/ledger + downstream idempotency |
| Deleting ledger on function timeout | Side effects may already have committed | Keep lease, reconcile before retrying |
| Marking SUCCEEDED before OSS write/charge | False success when downstream fails | Verify output/ack with conditional completion |
| Retrying 400/AccessDenied forever | Retries cannot fix bad config or inputs | Quarantine, alert, manual replay |
| Returning `200 OK` on every exception | FC stops retrying thinking invocation succeeded | Distinguish platform exceptions from business status |
| No failure destination/DLQ configured | Events dropped after retries/TTL | OnFailure + EventBridge DLQ and alerts |
| Writing output to source trigger prefix | Fresh loop on every PUT | Source `incoming/`, output `processed/` |
| Tracking only FC RequestId | Cannot link retries together | eventId/jobId/taskId + structured logging |
| Relying on Task Mode forever | Task history expires | Durable ledger with business retention |
| Holding RDS transactions open across external APIs | Deadlocks/lock contention/pool exhaustion | Short transactions + outbox/saga |
| Failing to block duplicate charges at payment provider | DB fencing cannot stop already-sent HTTP charges | Provider idempotency + reconciliation |

## 22. Production Checklist

- [ ] Documented event sources, sync/async invocation modes, and all retry layers/limits.
- [ ] Stable business idempotency key with tenant/operation/version and payload hash.
- [ ] Unique index, atomic claim, lease/fencing, or equivalent concurrent duplicate guard.
- [ ] Tested crashes **after side effect but before DB commit**, with retry reconciliation.
- [ ] Never uses RequestId, timestamps, or per-attempt random UUIDs as business keys.
- [ ] Downstream idempotency enforced for payments, notifications, and OSS/DB writes.
- [ ] FC async retries/TTL aligned with deadlines, budget, and downstream capacity.
- [ ] Task Mode/TaskID used where submission tracking is needed, recognizing TaskID only deduplicates submissions.
- [ ] OnFailure destination configured; if using EventBridge, DLQ/fault tolerance configured independently.
- [ ] Real owner assigned to review DLQs and run controlled re-drives; queues never ignored.
- [ ] Transient, permanent, and ambiguous outcomes classified cleanly without swallowing errors or looping infinitely.
- [ ] Connect timeouts, overall deadlines, backoff+jitter, and concurrency/backpressure configured.
- [ ] OSS trigger prefixes/suffixes prevent loops; RAM/runtime permissions scoped strictly to read/write targets.
- [ ] SLS logs include correlation IDs without leaking tokens, PII, or full signed URLs.
- [ ] Alerts configured for invocation failures, async backlogs, destination errors, and business duplicates.
- [ ] Load and fault-injection tests cover concurrent attempts, timeouts, expired TTLs, and provider failures.
- [ ] Ledger/backup/log retention exceeds retry windows and re-drive horizons.
- [ ] Budgeted for extra attempts, OSS/RDS/MNS/EventBridge charges, logs, and provisioning.
- [ ] Rollback plan covers code/versions plus data reconciliation if duplicates ever slip through.

## 23. Official Alibaba Cloud References

The pages below are the official sources verified at authoring time, focused on FC 3.0 and 2026 documentation updates:

- [Function Compute — Configure a retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — no internal sync retry; async retries by error class (04/2026).
- [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — default 3 retries, 0–8 configurable, message TTL, destinations, and callback errors (10/2026).
- [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — Task Mode, duplicate TaskID 409, states, and 7-day query retention (08/2026).
- [Function Compute — PutAsyncInvokeConfigInput](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-putasyncinvokeconfiginput) — `maxAsyncRetryAttempts` and `maxAsyncEventAgeInSeconds`.
- [Function Compute — Synchronous calls](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations) — responses and concurrency.
- [Function Compute — HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview) — default sync invocation, async header, status 202.
- [Function Compute — Data-plane security](https://www.alibabacloud.com/help/en/functioncompute/data-plane-security-1) — at-least-once async invocation, isolation, and security.
- [Function Compute — Shared responsibilities](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1) — idempotent functions and instance reuse.
- [Function Compute — OSS triggers](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger) — prefixes/suffixes, loop avoidance, Regions, and trigger types.
- [Function Compute — Advanced trigger retry](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers) — separating EventBridge-integrated trigger retries from FC async.
- [EventBridge — Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — delivery retries, fault tolerance, and DLQs (03/2026).
- [Function Compute — Function timeout troubleshooting](https://www.alibabacloud.com/help/en/functioncompute/function-time-out-after) — timeouts, CPU, downstream delays.
- [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) — concurrency, runtime, payload, and Region quotas.
- [Function Compute — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) — concurrency/throttling and limits.

**Note:** Function names, buckets, users, payloads, ARNs, TaskIDs, durations, and run outputs in this lesson are illustrative. Retries, TTLs, Task Mode, EventBridge, and permissions can differ by Region, version, and invocation path. Never run fault injections or re-drives against live production payments. **Idempotent does not mean a function only runs once; it means the system preserves a single accurate business outcome even when runs repeat, time out, or arrive out of order.**
