# Event Delivery, Retry, and Failed Target Handling on Alibaba Cloud

## 1. Context: The Event Was Accepted, but the Workflow Has Not Succeeded Yet

A learning platform runs **Spring Boot** on **ECS, Container Service for Kubernetes (ACK)**, or **Serverless App Engine (SAE)**. When a student submits an assignment, the application persists the result in **ApsaraDB RDS**, publishes an `AssignmentSubmitted` event via **EventBridge**, and routes it to **Function Compute (FC)** to generate a notification, **Simple Message Queue (SMQ, formerly MNS)** for asynchronous tasks, or an **HTTP API** of the grading service.

During exam hours, tens of thousands of students submit at the same time. The API has already written to RDS and EventBridge has accepted the event, but the target fails with `HTTP 503`, times out, or the function crashes. EventBridge can retry; meanwhile, the grading service **already committed to RDS and then crashed before sending ACK**. At this point:

- An event may be **delivered multiple times** even though there was only one submission.
- Retries piling onto an already overloaded target prolong the outage.
- A payload with an invalid schema can fail logically forever, even after hundreds of retries.
- If **fault tolerance is allowed** without configuring a DLQ, events may be **discarded after retries are exhausted**.
- If **fault tolerance is prohibited**, EventStream may **stop processing**, causing backlog to grow.
- EventBridge may deliver successfully into a **queue**, yet downstream consumer processing failures are still business errors.
- Without tracing, idempotency, and a replay runbook, it is very difficult to prove there is no data loss or duplication.

This lesson belongs to the **API and Workflow Orchestration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module guides building and operating Alibaba Cloud applications from accounts/RAM and VPC/ECS/OSS/RDS to containers, serverless, and event integration; this lesson focuses on **event delivery, retry, recovery, security, monitoring, and cost**.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **publish accepted**, **event matched**, **delivered**, **consumer processed**, and **business committed**.
2. Explain **at-least-once delivery** and why an **idempotent consumer** is a design requirement.
3. Choose EventBridge **event bus/rule/target**, **EventStream**, **CloudFlow**, or **SMQ** according to requirements.
4. Accurately read **backoff/exponential decay retry**, **fault tolerance allowed/prohibited**, and **DLQ**.
5. Classify transient/permanent/throttling/timeout/permission/poison event errors and determine the appropriate action.
6. Design Spring Boot/FC handlers that report errors accurately according to the target contract.
7. Use **business event IDs, DB unique constraints, transactional outbox**, and controlled DLQ/replay.
8. Monitor EventBridge **Event Trace, matched/unmatched events, delivery successes/failures, and downstream latency**.
9. Know how to use **CloudFlow Retry/Catch** for multi-step orchestration and compensation.
10. Run labs with positive/negative tests, fault injection, and safe replay/rollback.

### 1.2. Scope and Prerequisites

- Topic/queue names, IDs, hosts, and accounts in this lesson are **mock data**, not real provisioned resources.
- Product figures follow documentation up to **29/11/2026**; verify against the current **region, edition, event source/target type, API version, and console**.
- Retries in **EventBridge event rules**, **EventStream**, **CloudFlow**, and **SMQ consumers** are not a single unified policy.
- Some YAML blocks are used to describe *policy design*; recognize that they are **not API payloads**.
- Do not run fault injection in production without approved budget, load ceiling, permissions, and rollback.

## 2. Five Levels of "Success" for an Event

### 2.1. Source Transaction Differs from Broker ACK and Business Completion

~~~mermaid
sequenceDiagram
    participant U as Student
    participant API as Submission API
    participant DB as RDS
    participant EB as EventBridge
    participant FC as Function Compute
    participant OUT as Notification DB
    U->>API: POST /submissions
    API->>DB: Commit submission + outbox
    DB-->>API: Commit OK
    API-->>U: 202 Accepted with submissionId
    Note over API,EB: Outbox publisher sends committed event
    API->>EB: PutEvents AssignmentSubmitted
    EB-->>API: Publish accepted
    EB->>FC: Route & deliver event
    FC->>OUT: Idempotent write notification
    OUT-->>FC: DB commit
    FC-->>EB: Target success
~~~

| Milestone | Means | Does Not Prove |
| --- | --- | --- |
| RDS commit | Submission and outbox are durable in the source transaction | EventBridge has received it |
| `PutEvents` accepted | EventBridge accepted the event on the bus | A rule matched or the target received it |
| Rule matched | The event satisfies the event pattern | The target is healthy or has permission |
| Target delivered | EventBridge received a success signal from the target | The queue consumer committed the business logic |
| Business committed | The effect in the authoritative data store is persisted | Retries/duplicates in other services do not exist |

**Do not use a single "publish success" metric to conclude that the entire system processed the business operation successfully.**

### 2.2. At-Least-Once Delivery and Ambiguous Outcomes

EventBridge can push events **at least once**; duplicates occur when a response/ACK is lost:

- **True failure:** the target crashed before committing; retry helps reprocess it.
- **False failure:** the target committed, but the response timed out; EventBridge retries and creates a second delivery.

The target cannot know with certainty whether the previous attempt committed based solely on the attempt count. You must persist the **processed event ID within the same business transaction** or use an equivalent mechanism.

### 2.3. Arrival Order Does Not Mean Emit Order

~~~text
E1: AssignmentSubmitted(submission=101, version=1)
E2: AssignmentCancelled(submission=101, version=2)

Retry of E1 can arrive after E2.
~~~

If you use an unconditional `UPDATE submission SET status = ...`, an older event can overwrite a newer state. Use **aggregate version/optimistic locking**, conditional transitions, or ordered partitions/queues where appropriate. **Fault tolerance prohibited** only stops further processing **of that specific EventStream task**; it does not guarantee system-wide ordering across multiple targets.

### 2.4. Identifier Types

| ID | Role |
| --- | --- |
| `event.id` | Tracks the EventBridge envelope and trace |
| `data.eventId` | **Business event ID**, stable across publish/retry/replay |
| `data.submissionId` | Aggregate identifier |
| `data.version` | Processing version per aggregate |
| `correlationId`/`traceId` | Correlates logs and request journeys |
| `consumerName` | Isolates deduplication scope across consumer pipelines |

If replaying from a DLQ creates a new EventBridge envelope ID, **do not change the business eventId** so that consumers can still detect duplicates. The deduplication key is typically `(consumerName,eventId)`, not just `event.id` when the envelope changes.

## 3. Choosing EventBridge Event Bus, EventStream, SMQ, or CloudFlow

### 3.1. Event Bus and Event Rules

**EventBridge event bus** ingests custom/cloud service events and routes them via **event rules** to FC, HTTP(S) APIs, SMQ/MNS, RocketMQ, or another event bus. Suitable for:

- Fan-out of `AssignmentSubmitted` events to grading, notification, and analytics.
- Routing based on `source`, `type`, `subject`, or `data` content.
- Decoupling producer applications from consumer applications for independent deployment.
- Event tracing and measuring delivery success/failure per rule.

According to **Manage event rules** updated 11/03/2026, one rule supports a maximum of **5 targets**, and targets must reside in the same region as the rule. **An event can be delivered successfully to FC while failing at another HTTP target**; monitoring must be per target.

### 3.2. EventStream (Message Integration)

**EventStream** is a data transfer task between one source and one target, typically pulling/pushing continuously. Policies per documentation:

- **Backoff retry** and **exponential decay retry**.
- **Fault tolerance allowed**: once retries are exhausted, send to **DLQ if configured** or discard the event and continue.
- **Fault tolerance prohibited**: once retries are exhausted, **stop processing** and the task may return to the `Ready` state.
- **Unrecoverable config error**: the task may enter `Start Failed`/`Startup Failed`; increasing retries will not fix it.

**The `Ready` state here is the EventStream task state**, not HTTP 200 or an event bus stopped in the same way.

### 3.3. SMQ/MNS Queue

When EventBridge delivers an event to an **SMQ queue**, EventBridge can consider delivery successful as soon as the queue accepts the message. Afterward:

1. The consumer calls `ReceiveMessage`.
2. The worker executes business side effects.
3. Upon success, the worker calls `DeleteMessage` with the exact receipt handle.
4. If not deleted before the **visibility timeout**, the message can reappear.
5. When exceeding **max receive count**, it can be moved to an SMQ DLQ per queue policy.

**SMQ consumer retry via visibility/redelivery is distinct from EventBridge delivery retry to the queue.** SMQ documentation dated 20/06/2026 also notes that retention in the DLQ **does not reset from scratch** when a message moves from the source queue; check lifetime/retention before relying on the DLQ to preserve evidence.

### 3.4. CloudFlow (Serverless Workflow)

CloudFlow is suitable when processing involves **multiple stateful steps, branching, timeouts, retry/catch, and compensation**:

~~~text
Validate Submission
  → Check Plagiarism
  → Grade
  → Persist Result
  → Notify Student
~~~

CloudFlow **Retry/Catch** handles errors in Task/Parallel/Map states. If business logic requires rollback compensation (for example, releasing a reservation after a later step fails), design **Saga/compensating actions** that record transaction states. CloudFlow **does not automatically turn multiple RDS/OSS/HTTP calls into a distributed ACID transaction**.

### 3.5. Service Selection Matrix

| Need | Component | Guardrail |
| --- | --- | --- |
| One event fanned out to multiple recipients | EventBridge Bus/Rule | Event pattern, per-target retry, tracing |
| Continuous transfer source → target | EventStream | Retry/fault tolerance, DLQ, task status |
| Workers reading with backlog and independent ACK | SMQ/RocketMQ/Kafka | Visibility/offset, dedup, consumer capacity |
| Multi-step workflow with compensation on failure | CloudFlow | Retry/Catch, timeouts, business compensation |
| HTTP endpoint executing business logic | API Gateway/SAE/FC + EventBridge target | AuthN, response contract, idempotency |
| Guarantee event emission after RDS commit | Transactional outbox | Background publisher, durable state, unique ID |

**No product by itself provides exactly-once end-to-end business effects** when mutating multiple different systems.

## 4. Event Envelopes, Event Rules, and Undelivered Events

### 4.1. Versioned Event Design

An illustrative custom event for the learning platform:

~~~json
{
  "id": "6c88376b-6bc0-4bce-9e54-2f7a14d8e921",
  "source": "learning.submission-api",
  "type": "AssignmentSubmitted",
  "subject": "submission/sub-20261129-101",
  "time": "2026-11-29T05:20:00Z",
  "datacontenttype": "application/json",
  "data": {
    "eventId": "evt-sub-20261129-101",
    "tenantId": "school-demo",
    "submissionId": "sub-20261129-101",
    "assignmentId": "assn-204",
    "version": 1
  }
}
~~~

This is a **CloudEvents-style educational envelope**. Before calling the API, verify the exact schema/field constraints of your chosen EventBridge event source and SDK. **Do not put PII or large PDF files** into the event; store files in **OSS** with separate identity/access controls, and keep only an opaque reference in the event.

### 4.2. Unmatched Events Are Not Target Delivery Errors

Example rule filter:

~~~json
{
  "source": ["learning.submission-api"],
  "type": ["AssignmentSubmitted"]
}
~~~

If the producer emits `type=AssignmentSubmit`, the event may still **be accepted by the bus** without matching:

- **No target delivery attempt** occurs.
- Target retries do not run automatically.
- A DLQ attached to a failed target will not automatically capture unmatched events.
- You must monitor **Matched events / Unmatched events** and inspect the event pattern.
- Contract testing must validate event `source`, `type`, `subject`, and version.

**A "catch-all" audit rule** can help detect drift, but privacy, duplicate delivery, and billing must be reviewed before enabling it.

### 4.3. Event Transformation Is an Independent Failure Source

An EventBridge target can use parameter mapping/templates to transform the body, headers, or query. Example:

~~~text
Incoming data:
  data.eventId      = "evt-sub-101"
  data.submissionId = "sub-101"

Outgoing API contract:
  eventId           = "evt-sub-101"
  submissionId      = "sub-101"
~~~

If the template drops `eventId`, the consumer loses its dedup key. If it turns `submissionId` into an empty string, the API may return `400` or return `200` while processing incorrectly. You must:

1. Version transformation rules alongside schemas.
2. Test with fixtures containing missing/null fields, Unicode, and maximum allowed payload sizes.
3. Never place tokens or PII in URL query parameters because they are frequently logged.
4. Put rule changes behind approval and test in staging before production.
5. Track **filter/transformation failures** separately from target delivery failures.

### 4.4. EventBridge Quotas Are Not Target SLOs

Per the **Limits** page (10/03/2026), reference limits include:

| Resource | Documented Limit | Implication |
| --- | ---: | --- |
| Custom event buses/region | 50 | Organize domains/tenants sensibly |
| Rules/custom bus | 50 | Do not create a separate rule per student |
| Targets/rule | 5 | Bounded fan-out |
| Custom bus throughput | 3,000 events/s | Check bursts and quotas |
| Default bus throughput | 10,000 events/s | Do not use as a substitute for all custom buses |
| Event size | 256 KB | Large payloads → OSS |
| Batch size (PutEvents) | 16 events | SDK batching within quota |
| Total batch size | 1 MB | Account for body and protocol overhead |

Limits **can vary by region, account, and quota request**. Check current limits, and do not use throughput quotas to promise API p99 or downstream fault tolerance.

## 5. Classifying Target Errors Before Deciding on Retries

### 5.1. Transient, Permanent, and Ambiguous Errors

| Error | Example | Handling Strategy |
| --- | --- | --- |
| **Transient network** | TCP reset, brief timeout, DNS jitter | Bounded retry with backoff |
| **Target throttling** | HTTP 429, FC concurrency exhausted | Backoff, reduce concurrency, scale capacity if needed |
| **Server unavailable** | HTTP 502/503/504 | Retry, health check, circuit breaker |
| **Ambiguous timeout** | RDS committed, HTTP response lost | **Idempotency** before any retry |
| **Permanent malformed payload** | Invalid JSON, missing required field | Quarantine/repair; do not retry blindly |
| **AuthN/AuthZ** | HTTP 401/403, service role lacks permission | Fix identity/permissions and audit |
| **Resource missing** | Queue/topic/function deleted | Restore resource and update rule |
| **Business conflict** | Submission already cancelled, stale version | Conditional transition, no-op, or compensation |
| **Data layer transient** | RDS deadlock/lock wait | Bounded transaction retry with jitter |
| **Poison event** | Event always throws an exception | DLQ, classification, patch, replay |

Note: **429 is a 4xx status, yet it is typically retryable after backoff** on the client side per protocol; whether EventBridge retries depends on the **target integration**. Do not assume every `4xx` is dropped or every `5xx` is automatically retried across all connectors.

### 5.2. HTTP Status Codes Must Carry Real Meaning

A Spring Boot handler returning:

~~~text
HTTP 200 OK
{"status":"queued"}
~~~

only means **accepted into a durable next step** when it has already persisted the message to a **durable queue/DB**. If the endpoint receives the request and merely spawns an in-memory thread, a crash will lose the work while EventBridge has already stopped delivery retries.

- If synchronous processing/commit succeeds, return an appropriate success response.
- If deferred processing is needed, **write to a durable queue** before returning ACK.
- If the commit fails, return an error matching the target contract so EventBridge detects it.
- If a permanent payload error occurs, choose a quarantine policy or HTTP outcome supported by the integration documentation—do not swallow the error just to exhaust retries.
- On timeout where commit might have succeeded, rely on **event ID uniqueness**, not retry counts.

### 5.3. FC Functions Must Throw for EventBridge to Detect Failures

The **Route events to Function Compute** documentation updated in 2026 states that for EventBridge to retry when an FC target fails to process an event, **the function must throw an exception**. Pseudocode example:

~~~text
try:
    validate(event)
    commit_idempotent_business_effect(event)
    return SUCCESS
catch TransientDatabaseError as e:
    record_metric("delivery_processing_failed")
    throw e
catch PermanentPayloadError as e:
    if durable_quarantine_succeeded:
        return ACCEPTED_QUARANTINED   # a deliberate business decision
    else:
        throw e
~~~

If the function merely executes `return {"success":false}` while the FC runtime records the invocation as successful, EventBridge may not retry because the target returned an ACK. For **FC async invocation / API destinations / custom HTTP gateways**, check the specific response/error contract; do not assume they interpret exceptions identically.

### 5.4. Error Handling Order

~~~mermaid
flowchart TD
    INPUT["Target receives event"] --> CHECK{"Schema / auth / version valid?"}
    CHECK -->|"No"| PERM["Quarantine / error classification"]
    CHECK -->|"Yes"| IDEM{"Already processed?"}
    IDEM -->|"Yes"| ACK["ACK success: no duplicate effect"]
    IDEM -->|"No"| TX["Begin atomic business transaction"]
    TX --> COMMIT{"DB commit successful?"}
    COMMIT -->|"Yes"| ACK
    COMMIT -->|"No transient"| RETRY["Throw / retryable failure"]
    COMMIT -->|"No permanent"| PERM
    PERM --> Q{"Quarantine durable?"}
    Q -->|"Yes"| ACK
    Q -->|"No"| RETRY
~~~

Do not return `200` for a poison event and drop it if business rules require preserving evidence; there must be an explicit **quarantine policy** and audit trail.

## 6. Retry: Backoff, Exponential Decay, and Amplification

### 6.1. Official Retry Policies for EventStream/Message Integration

According to **EventBridge Retry policies and dead-letter queues** (11/03/2026) and **Message Integration** (25/08/2026):

| Policy | Max Retries | Interval | Total Window |
| --- | ---: | --- | --- |
| **Backoff Retry** | 3 | Random 10–20 seconds each | Tens of seconds, depending on execution |
| **Exponential Decay Retry** | 176 | Starts at 1 second, doubles up to max 512 seconds | Up to 1 day |

**Backoff is the default in EventStream/Message Integration documentation.** **CloudFlow** has an entirely different Retry model: you declare `MaxAttempts`, `IntervalSeconds`, and `BackoffRate` per state. **SMQ** uses visibility timeout/receive retries. EventBridge **event rule targets** also have Retry/Dead-letter options depending on supported target; check current configuration.

### 6.2. Capped Exponential Backoff

~~~text
Attempt delay sequence (illustrative, EventStream Exponential Decay):
  1s, 2s, 4s, 8s, 16s, 32s, 64s, 128s, 256s, 512s, ...
  capped at 512s, overall retry window up to 24h.
~~~

Backoff reduces pressure on a recovering system. However, when 100,000 events fail together, **attempt rates over time** remain huge, especially if batches of retries align. Also apply **concurrency caps, rate limiting, jitter, and load shedding** at layers you control.

### 6.3. Multi-Layer Retry Amplification

Suppose:

- Producer app retries publish 3 times.
- EventBridge target has 3 retries **after the first attempt**.
- Consumer calls RDS/API with 3 attempts.

~~~text
Upper-bound illustration if retries are nested:
  3 publisher attempts × 4 target delivery attempts × 3 downstream tries
  = 36 downstream attempts
~~~

**36 is an upper-bound illustration**, not a guarantee that Alibaba Cloud will generate 36 calls: actual behavior depends on layers and conditions. Compute an **end-to-end retry budget** rather than assuming raising max attempts everywhere improves reliability.

### 6.4. Java Full Jitter for Application-Owned Retries

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    private RetryDelay() {}

    public static Duration fullJitter(int attempt) {
        int n = Math.max(0, Math.min(attempt, 10));
        long expMs = 250L * (1L << n);
        long capMs = Math.min(30_000L, expMs);
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1));
    }
}
~~~

This snippet is a **pure Java 17 utility** for **application retries**, not an EventBridge retry policy configuration. Set max attempts, an overall deadline, and retryable exception types; honor `Retry-After` on HTTP 429/503 when supported by the protocol/client.

### 6.5. Event Age Is a Business SLO

If assignment submission notifications must arrive within 30 seconds, a 1-day retry policy can preserve events for later processing but **fails the near-real-time SLO**. Separate them:

- **Critical submission record:** persisted durably in RDS and outbox.
- **Notification:** can retry/DLQ and deliver delayed notifications.
- **Grade finalized:** requires data accuracy/no duplicates; use versioning and alerts.
- **Analytics telemetry:** may tolerate bounded event loss per policy, but must be measured.

Do not evaluate every pipeline solely by `delivered eventually`; track **delivery age, business completion age, and loss/duplicate indicators**.

## 7. Fault Tolerance and DLQ: Deciding Whether to Keep or Discard Events

### 7.1. Retry Exhausted → Two Paths

~~~mermaid
flowchart TD
    E["Event delivery failed"] --> R["Apply configured Retry strategy"]
    R --> S{"Successful?"}
    S -->|"Yes"| OK["Mark delivery successful"]
    S -->|"No after exhausted"| F{"Fault tolerance policy"}
    F -->|"Allowed"| DL{"DLQ configured?"}
    DL -->|"Yes"| STORE["Send failed raw event to DLQ"]
    DL -->|"No"| LOSS["Event discarded"]
    F -->|"Prohibited"| BLOCK["Task blocks / state Ready"]
    BLOCK --> RESOLVE["Manual fix and resume task"]
    STORE --> REPLAY["Investigate, repair, controlled replay"]
~~~

This describes the **EventStream/Message Integration** mechanism per documentation. When using an **event rule target** or **CloudFlow schedule**, setting/status labels may differ; **do not treat this flowchart as a generic state machine across all products**.

### 7.2. Fault Tolerance Allowed

- Pros: a failing event does not block other events, so throughput can continue.
- Cons: **no DLQ → automatic recovery opportunity is lost** after the retry window expires.
- Practical recommendation: for data that must not be lost, **configure a DLQ before selecting allowed** and establish a backlog handling process.

**Allowed does not mean "zero data loss".** You must verify the DLQ exists, IAM/service permissions are correct, retention is long enough, and alerts plus a replay runbook are in place.

### 7.3. Fault Tolerance Prohibited

- Persistent event failure causes the **task to block**, preventing important events from being skipped.
- The task may return to `Ready` per EventStream documentation and stop processing further events.
- Requires an owner to be alerted, fix the **root cause**, and restart/resume per documentation.
- Trade-off: throughput drops, backlog builds up, and downstream SLAs may be breached.

Only choose **Prohibited** when ordering or delivery guarantees for that specific stream truly require it and the business accepts blocking; it does not replace durable auditing and downstream safeguards.

### 7.4. Non-Retryable Configuration Errors

Errors such as missing resources, invalid target configuration, or invalid service roles can be **non-retryable**; EventStream documentation describes `Start Failed`/`Startup Failed` states when a task cannot start, **regardless of retry strategy**.

Procedure:

1. Check the target endpoint/resource/ARN/region.
2. Verify RAM/service-linked role permissions.
3. Check VPC route/DNS/SG if targeting a private API.
4. Fix the configuration within a change window.
5. Re-run preflight/validation and resume according to the task state.
6. Check the event backlog and delivery gap before and after recovery.

**Do not wait for 176 retries to fix an `AccessDenied` caused by a missing RAM role permission.**

### 7.5. A DLQ Does Not Replay Itself

A DLQ is **storage for failure evidence**; it does not automatically:

- Classify permanent vs. transient errors.
- Fix malformed payload schemas.
- Preserve global ordering during replay.
- Suppress duplicate business side effects.
- Guarantee retention never expires.
- Send messages back to the source once the target recovers.
- Prove grading succeeded.

You need a **DLQ consumer/replay worker** with dedicated permission scope, rate limiting, idempotency, and auditing.

### 7.6. Supported DLQ Targets

EventBridge **Retry policies and dead-letter queues** documentation lists DLQ targets such as:

- **ApsaraMQ for RocketMQ**
- **Simple Message Queue (SMQ/MNS)**
- **ApsaraMQ for Kafka**
- **EventBridge event bus**

Availability of each type depends on the **EventStream/EventBridge integration and region**. Never treat a DLQ as "always available": the queue/topic itself or target permissions can also fail; alerts and DLQ delivery tests are required.

### 7.7. EventBridge DLQs Differ from SMQ Queue DLQs

| Where the DLQ Lives | Failure Before Entering DLQ | Retry Scope |
| --- | --- | --- |
| EventBridge target/stream DLQ | EventBridge failed to deliver the event to the target | EventBridge delivery retries |
| SMQ queue DLQ | Worker received message but did not call DeleteMessage / exceeded max receive count | Queue visibility/redelivery |
| RocketMQ/Kafka consumer DLQ (if model supports) | Consumer processing failed after deliveries | Broker/consumer retry policy |
| Custom RDS quarantine table | Application classified a permanent payload/business error | Application-owned logic |

**Do not use one shared DLQ size dashboard for every tier** and conclude no events are lost. You need to know at which hop an event failed.

## 8. DLQ Triage, Quarantine, and Controlled Replay

### 8.1. Distinguishing Retry, Quarantine, and Replay

**Retry** automatically attempts redelivery for transient errors. **Quarantine** sets aside events needing investigation that are not yet safe to resend. **Replay** actively redelivers events once the root cause is fixed, with rate limits, idempotency, and audit logging. **Having a DLQ does not mean events are replayed automatically.**

### 8.2. Metadata to Capture

~~~json
{
  "businessEventId": "evt-sub-101",
  "eventType": "AssignmentSubmitted",
  "schemaVersion": 1,
  "source": "learning.submission-api",
  "firstPublishedAt": "2026-11-29T05:20:00Z",
  "failedAt": "2026-11-29T05:21:08Z",
  "target": "grading-api",
  "failureCategory": "HTTP_503",
  "attemptCount": 4,
  "traceId": "trace-lab-101",
  "replayGeneration": 0,
  "payloadRef": "oss://lab-quarantine/evt-sub-101.json"
}
~~~

This is an **application-proposed audit schema**, not a claim that EventBridge automatically writes all of these fields into a DLQ. EventBridge documentation describes storing the **raw failed event**; `failureCategory` and `attemptCount` may need to be correlated from **Event Trace/logs**. `oss://...` is merely an illustrative reference, not a publicly open object URL.

### 8.3. Seven-Step DLQ Procedure

1. **Contain:** reduce failing traffic and pause replay until impact is understood.
2. **Classify:** network, throttling, invalid schema, IAM, missing resource, or business conflict.
3. **Preserve:** keep original payload, trace, eventId, timestamps, and checksum if needed.
4. **Repair:** restore target, permissions, transform, or patch schema via change review.
5. **Validate:** run a canary replay with a few mock or approved events.
6. **Replay:** cap rate/concurrency; preserve business eventId; monitor duplicates and p99.
7. **Reconcile:** compare RDS authoritative records, remaining DLQ count, errors, and business outcomes.

**Never mutate the raw payload without leaving a trace;** if correction is required, create a newly versioned corrected copy and retain the hash/link to the original.

### 8.4. Replay Preserves Business ID, Not Necessarily Envelope ID

~~~text
Original:
  EventBridge envelope id = e-001
  data.eventId = evt-sub-101

Replayed:
  EventBridge envelope id = e-201
  data.eventId = evt-sub-101
  data.replayGeneration = 1

Consumer dedup key = (consumerName, data.eventId)
~~~

If the business ID changes during replay, the handler will treat it as a brand-new event and may grade or send emails a second time.

### 8.5. Replay Must Not Consume Full Target Capacity

Suppose the DLQ backlog is **120,000 events**, sustainable target throughput is **200 events/s**, and live traffic is **150 events/s**:

~~~text
Total target safe throughput       = 200 events/s
Current live traffic               = 150 events/s
Theoretical leftover replay budget =  50 events/s
Minimum drain time                 = 120.000 / 50 = 2.400 s = 40 minutes
~~~

This is a hypothetical model. To protect SLOs, also reserve headroom for bursts, retry amplification, target p99, storage, and quotas. Replaying faster than 50/s can cause new backlog to grow instead of shrink.

### 8.6. Before Deleting from the DLQ

- Verify the target **business effect** in RDS/authoritative store, not just `PutEvents accepted`.
- Audit both the original event ID and any corrected version.
- Confirm no unresolved side effects remain (email/OSS/external APIs).
- Follow retention and approval policies.
- Do not delete immediately after "replay sent" if the downstream consumer is still failing.

### 8.7. Poison Events vs. Outage Events

| Type | Symptom | Handling |
| --- | --- | --- |
| Outage | Many event types hit 503/timeout together | Repair target, bounded replay |
| Poison | One event ID/schema version consistently fails 400/parse | Quarantine, fix contract |
| Permission | One target fails 403 while others succeed | Fix RAM/role; do not retry blindly |
| Business conflict | Stale version or duplicate transaction | Idempotent no-op/compensation |
| Expired event | Delivered too late for business validity | Manual disposition, retain audit |

## 9. Idempotent Consumer with RDS: Preventing Duplicate Processing at the Right Layer

### 9.1. An Event Can Be Redelivered After Commit

~~~mermaid
sequenceDiagram
    participant EB as EventBridge
    participant G as Grading Worker
    participant DB as RDS
    EB->>G: Deliver E1
    G->>DB: INSERT processed_event(E1) and grade
    DB-->>G: COMMIT
    Note over G,EB: Response lost: target timeout
    EB->>G: Retry E1
    G->>DB: INSERT processed_event(E1)
    DB-->>G: Duplicate key: already committed
    G-->>EB: ACK success without duplicate grade
~~~

### 9.2. Sample SQL on RDS MySQL

~~~sql
-- LAB only: database and table must be isolated from production.
CREATE TABLE processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE submission_grade (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    submission_id VARCHAR(100) NOT NULL,
    grade DECIMAL(6,2) NOT NULL,
    source_event_id VARCHAR(128) NOT NULL,
    UNIQUE KEY uk_submission_id (submission_id)
) ENGINE=InnoDB;
~~~

You must write **`processed_event` and `submission_grade` within the same transaction**. If you write and commit the dedup ledger separately first, a process crash before writing the grade will cause retries to assume it was already processed when no grade exists.

### 9.3. Java Spring Boot Handler

Assuming Java 17, Spring Boot 3.x, Spring JDBC, and `TransactionTemplate` sharing the same transaction manager/DataSource with `JdbcTemplate`:

~~~java
package com.example.learning.events;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class GradingEventHandler {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public GradingEventHandler(JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    public void handle(AssignmentSubmitted event) {
        validate(event);

        try {
            tx.executeWithoutResult(status -> {
                jdbc.update(
                    "INSERT INTO processed_event(consumer_name,event_id) " +
                    "VALUES (?,?)",
                    "grading-worker", event.eventId());

                // Exercise data: grade comes from the event. Production must
                // compute grades, check authorization, and validate versions independently.
                jdbc.update(
                    "INSERT INTO submission_grade(" +
                    "submission_id,grade,source_event_id) VALUES (?,?,?)",
                    event.submissionId(), event.grade(), event.eventId());
            });
        } catch (DuplicateKeyException duplicate) {
            Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM processed_event " +
                "WHERE consumer_name=? AND event_id=?",
                Integer.class, "grading-worker", event.eventId());
            if (count != null && count == 1) {
                return; // Already processed, safe to ACK.
            }
            throw duplicate; // Other constraint failure, not duplicate event.
        }
    }

    private void validate(AssignmentSubmitted e) {
        if (e == null ||
            e.eventId() == null || e.eventId().isBlank() ||
            e.submissionId() == null || e.submissionId().isBlank() ||
            e.grade() == null) {
            throw new IllegalArgumentException("Invalid event schema");
        }
    }
}
~~~

~~~java
package com.example.learning.events;

import java.math.BigDecimal;

public record AssignmentSubmitted(
    String eventId,
    String submissionId,
    BigDecimal grade
) {}
~~~

**Limitations of this example:** Student/tenant authorization and grade validity checks are not implemented here; they are mandatory in production. If `submission_grade` hits a unique constraint from **a different event**, the new event's ledger insert rolls back so it will **not mistakenly ACK as a duplicate delivery**. The handler relies on RDS transactional uniqueness; test races between concurrent workers and JDBC transaction semantics.

### 9.4. Business `eventId` vs. Aggregate Version

~~~text
Delivery dedup key = (consumerName, eventId)
Business state key = (submissionId, aggregateVersion)
~~~

Two distinct events (`Submitted(v1)` and `Cancelled(v2)`) must preserve business ordering separately. Optimistic locking can be used:

~~~sql
-- Lab SQL; submission_state table must be created per application.
UPDATE submission_state
SET status='GRADED', version=version+1
WHERE submission_id=?
  AND version=?
  AND status='SUBMITTED';
~~~

When 0 rows are updated, do not retry indefinitely: the version may be stale, the state may have transitioned, or the record may be missing. Classify it as a business conflict.

### 9.5. Beyond DB Transactions: Outbox and Reconciliation

For example, if a handler writes to RDS and then sends an email:

~~~text
RDS grade committed
Email API accepted
Worker crashed before EventBridge ACK
Event redelivered
~~~

An RDS transaction cannot roll back an already-sent email. Design a **transactional outbox** for `EmailRequested(eventId)`, a separate sender with an idempotency key if supported by the provider, or reconciliation when the provider lacks an exactly-once contract. **Do not claim "exactly-once email" solely because of Kafka producer idempotence or an RDS unique index.**

## 10. Transactional Outbox: Preventing Event Loss Between RDS and EventBridge

### 10.1. Producer Dual-Write Problem

If Spring Boot performs two independent steps:

~~~text
1. COMMIT submission to RDS
2. Call EventBridge PutEvents
~~~

then the app can crash right after step 1. The submission is saved, but the event is never published. Reversing the order (publish before RDS commit) is also wrong: consumers could process an event whose transaction later rolls back.

**Transactional outbox** persists both the submission and the outbox event record **in the same RDS transaction**, and a separate worker publishes to EventBridge within a bounded retry budget.

### 10.2. RDS MySQL Outbox Schema

~~~sql
-- LAB only.
CREATE TABLE submission (
    id VARCHAR(100) NOT NULL PRIMARY KEY,
    student_id VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
    event_id VARCHAR(128) NOT NULL PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload_json JSON NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at DATETIME(6) NULL,
    INDEX idx_outbox_pending (state, next_attempt_at, created_at)
) ENGINE=InnoDB;
~~~

### 10.3. Writing Together in One Transaction

~~~sql
START TRANSACTION;

INSERT INTO submission(id,student_id,status)
VALUES ('sub-101','student-demo','SUBMITTED');

INSERT INTO event_outbox(
    event_id, aggregate_id, event_type, payload_json, state)
VALUES (
    'evt-sub-101', 'sub-101', 'AssignmentSubmitted',
    JSON_OBJECT('eventId','evt-sub-101',
                'submissionId','sub-101','version',1),
    'PENDING'
);

COMMIT;
~~~

After COMMIT, even if the app restarts, the worker can pick up `PENDING` rows. **Do not publish events outside the transaction and assume RDS + EventBridge form a distributed atomic commit.**

### 10.4. Outbox Worker and Retry

~~~mermaid
flowchart TD
    P["Outbox PENDING"] --> CLAIM["Claim row with lease/lock"]
    CLAIM --> SEND["PutEvents"]
    SEND --> OK{"Accepted?"}
    OK -->|"Yes"| DONE["Mark PUBLISHED, record event ID"]
    OK -->|"Temporary error"| RET["Attempt++, schedule next_attempt_at"]
    OK -->|"Permanent error"| FAIL["FAILED/quarantine with owner"]
    RET --> P
    SEND -. "Crash after accepted<br/>before PUBLISHED" .-> P
~~~

**An event can still be published twice** if EventBridge accepts it and the worker crashes before updating `PUBLISHED`. Therefore, consumer idempotency remains mandatory **even when the source uses an outbox**.

### 10.5. Multiple Publishers Must Claim Safely

When running multiple replicas on ACK/SAE:

- Use `SELECT ... FOR UPDATE SKIP LOCKED` if the RDS engine/version and isolation level support it, or lease owner/expiry.
- Claim rows in a short transaction; do not hold row locks across long HTTP calls.
- Bound batch size, worker concurrency, and rate; avoid scanning the full table every second.
- On crash, lease expiration allows another worker to reclaim rows.
- Enforce `maxAttempts`/deadlines and a `FAILED` state to alert an owner.
- Track `oldest_pending_age`, `pending_count`, publish errors, and successful publish rate.

Never generate a new `businessEventId` for the same outbox row after a failure: doing so breaks deduplication.

### 10.6. Verifying `PutEvents` and Partial Failures

- Inspect both **HTTP status** and **response body/entries**, not merely whether the network call completed.
- For batches, mark `PUBLISHED` only for entries that were accepted.
- Errors like `403 AccessDenied` or invalid bus require fixing permissions/resources; do not retry forever.
- `5xx`/timeout errors can be retried with backoff, noting the outcome may be ambiguous.
- Prefer RAM roles/temporary credentials for cloud APIs; never hard-code AccessKeys.
- Log error codes and trace IDs, not secrets or PII.

EventBridge **Use SDK for Java to publish events** documentation distinguishes 200 (accepted), 4xx errors requiring client/auth fixes, and retryable 5xx errors. **429 throttling** requires honoring retry hints/rate limits; verify SDK and EventBridge API response schemas for your version.

## 11. Spring Boot HTTP Target: Returning ACKs According to the Business Contract

### 11.1. Sample Controller

Assuming Java 17/Spring Boot 3.x with `GradingEventHandler` from Section 9. This shows **handler logic**; production still requires an auth filter, TLS, tenant validation, and body size limits.

~~~java
package com.example.learning.events;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/internal/events")
public class GradingEventController {
    private final GradingEventHandler handler;

    public GradingEventController(GradingEventHandler handler) {
        this.handler = handler;
    }

    @PostMapping("/assignment-submitted")
    public ResponseEntity<Void> receive(
            @RequestBody AssignmentSubmitted event) {
        handler.handle(event); // Commit before ACK.
        return ResponseEntity.noContent().build(); // HTTP 204
    }
}
~~~

If RDS encounters a transient error, the exception must map to an HTTP status tested against the target integration contract—never `catch (...) { return ok(); }`. A `204` is only valid after business commit or durable quarantine is confirmed.

### 11.2. HTTP Response Classification

| Scenario | Recommended HTTP/Handler Behavior | What to Verify |
| --- | --- | --- |
| Commit succeeded | 2xx | Idempotency record exists |
| Duplicate already committed | 2xx, no-op | No second email/grade created |
| RDS temporarily unavailable | 503 or throw | EventBridge target retry contract |
| Rate limit | 429/503 with backoff | Target-specific throttling semantics |
| Malformed payload schema | 400 or durable quarantine | No infinite retries |
| Wrong credentials | 401/403 | Repair IAM/Connection |
| Stale aggregate version | Idempotent skip or business conflict | Do not overwrite newer state |
| Unknown timeout | Fail, retry-safe dedup | Target may already have committed |

**Do not assume EventBridge automatically retries all 429 or 5xx codes identically across every HTTP target type.** Check the exact policy of the API Destination or HTTP gateway. If the target is **Function Compute**, documentation requires **throwing an exception** so EventBridge recognizes the failure.

### 11.3. API Destination: Connections and Private Networking

The EventBridge **Route events to an API destination** page updated 20/06/2026 describes:

- Custom event bus + event source + event rule.
- Target API destination and **Connection**.
- Authentication types: **None**, **Basic**, **API Key**, **OAuth 2.0 Client Credentials**.
- Network type **Internet or VPC**; VPC requires appropriate VPC/vSwitch/SG setup.
- Retry Policy, Fault Tolerance Policy, and DLQ in target configuration.
- Event ID on publish and **Event Trace** to inspect delivery results.

Older FAQ entries for **HTTP endpoint targets** noted that HTTP targets required a public endpoint. **API Destination with Connection Network Type=VPC**, by contrast, is a documented workflow. Distinguish **target types** instead of assuming all HTTP targets share identical private/public rules.

### 11.4. When the Target Is API Gateway/SAE

- API Gateway handles authentication, throttling, request validation, and observability by feature.
- The backend SAE/ACK/ECS application must still enforce business transactions, idempotency, and response contracts.
- Never place events into a local in-memory queue and return 200, as rollouts/restarts will lose events.
- You may place a durable queue/SMQ in front of the API to smooth bursts; in that case, monitor the **queue consumer** separately.
- Use supported VPC/private routes and TLS per **API Destination** capabilities; if exposed over public HTTPS, enforce identity, network restrictions, and proper auth policies.

### 11.5. Preventing SSRF and Secret Leakage

- Never derive the destination URL directly from user-supplied payload fields.
- Use an allowlist of hosts/paths under reviewed configuration.
- Never forward raw client `Authorization` headers inside event envelopes.
- Never place tokens or PII in URL query strings where access logs may capture them.
- Validate CA certificates and hostnames; never disable TLS verification.
- Use least-privilege RAM roles/service-linked roles when EventBridge invokes targets.
- Never log `Connection` secrets in tickets or SLS.

## 12. CloudFlow Retry/Catch: When an Event Triggers a Multi-Step Workflow

### 12.1. When Is Orchestration Needed Instead of Simple Fan-Out?

For `AssignmentSubmitted`:

~~~text
Validate Submission
   → Check Plagiarism
   → Grade
   → Persist Result
   → Notify Student

On failure:
   → Retry transient step
   → Catch permanent failures
   → Compensate reserved resources if needed
   → Record workflow state and alert
~~~

If independent consumers simply react to EventBridge events, event routing suffices. When you must **wait for step 1 before running step 2**, with branching, deadlines, task tokens, and compensation, **CloudFlow** is more appropriate.

### 12.2. State-Level Retry and Catch

According to CloudFlow **Error handling** updated 11/03/2026:

- `Retry` is evaluated **before** `Catch`.
- Task, Parallel, and Map states can use Retry/Catch per supported state type.
- Each Retry rule defines `Errors`, `Description`, `MaxAttempts`, `IntervalSeconds`, and optional `BackoffRate`, `MaxBackoffSeconds`.
- If multiple retry rules match, the **first matching rule** applies.
- Once retries are exhausted, `Catch` transitions to `Next`; if multiple catch rules match, only the first match executes.
- `FnF.ALL` is a wildcard; place it after specific rules.
- `OutputConstructor` can build error context output for the catch state; without it, the catch state may lack required error details.

### 12.3. Illustrative FDL/YAML Example

~~~yaml
# CloudFlow-style educational FDL. Confirm exact resourceArn,
# API version/state names, and deployment syntax in current docs.
Type: StateMachine
Name: GradeSubmissionWorkflow
SpecVersion: v1
Description: Grade an assignment with explicit error handling
StartAt: RunGrading
States:
  - Type: Task
    Name: RunGrading
    ResourceArn: "acs:fc:<region>:<account-id>:functions/<function-name>"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FnF.TaskTimeout
        Description: Retry transient grading errors
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2
        MaxBackoffSeconds: 30
    Catch:
      - Errors:
          - FnF.ALL
        Description: Move to manual remediation state
        OutputConstructor:
          action: "MANUAL_REVIEW"
          workflow: "grading"
        Next: ReviewError
    Next: Completed
  - Type: Pass
    Name: ReviewError
    End: true
  - Type: Pass
    Name: Completed
    End: true
~~~

**This is an educational template** illustrating `Retry/Catch`, not guaranteed copy-paste code for every workflow generation, FC ARN format, or integration mode. Verify exact **FDL syntax, ResourceArn, FnF error names, and deployment workflow**, and test in staging first.

### 12.4. Error Categories in CloudFlow

| Error Type | Meaning | Policy |
| --- | --- | --- |
| `FnF.TaskTimeout` | Task step timed out | Bounded retry, idempotency |
| `FnF.Timeout` | Overall workflow timed out | Catch/alert per configuration |
| `FC.ResourceThrottled` | FC concurrency/throttling | Backoff and capacity scaling |
| BusinessValidationError | Invalid input data | Catch/quarantine; do not retry blindly |
| `FnF.ALL` | Catch-all for supported CloudFlow errors | Place last in the rule list |

Do not blindly retry `FnF.ALL` repeatedly if the payload has a permanent error; use an error taxonomy to select appropriate retries.

### 12.5. EventBridge Scheduling to CloudFlow Has Its Own Retry Layer

CloudFlow **EventBridge event scheduling** documentation notes that **EventBridge pushes to CloudFlow** have retry/fault tolerance/DLQ before the workflow actually starts. **Once CloudFlow execution begins**, `Task Retry/Catch` is the error-handling layer **inside the workflow**.

~~~text
EventBridge scheduling push retry/DLQ
          |
          v
CloudFlow execution starts
          |
          v
Task A Retry/Catch → Task B Retry/Catch → Completed/Compensate
~~~

Having two layers can create **multiple workflow executions for the same business event** when push outcomes are ambiguous. Use `data.eventId` as the workflow/business idempotency key rather than relying solely on auto-generated run IDs.

### 12.6. CloudFlow Compensation Is Not Automatic DB Rollback

Suppose step 1 reserves a grading server slot and step 2 fails. A catch step can invoke `ReleaseReservation`. However:

- Release itself can fail; it also needs retry and idempotency.
- Workflow rollback does not unsend already-dispatched emails.
- You must record Saga state and alert if compensation also fails.
- Never allow Catch to swallow a business-critical failure and report `SUCCESS` unresolved.
- Choose timeouts/deadlines matching RTO/RPO.

## 13. Monitoring: Finding Which Hop Stalled an Event

### 13.1. Event Trace by Event ID

Per EventBridge **Route events to an API destination** updated 20/06/2026:

1. Open **EventBridge Console → Event Buses**.
2. Select the target region and custom event bus.
3. Publish a test event and save the event ID (the console may auto-copy it).
4. Go to **Event Tracking → Query By Event ID**.
5. Open **Event Trace → Event Delivery** and inspect each target/rule.
6. Read delivery status, response/error details, and timestamps.
7. Correlate with SLS/ARMS/FC logs and `data.eventId` at the target.

Event Trace answers **where the event went**, not whether RDS or email side effects are durable. If the event did not match a rule, inspect the event pattern; if the target ACKed but business processing did not finish, inspect **consumer queue/app logs**.

### 13.2. CloudMonitor Metrics

EventBridge **View metric monitoring** updated 17/07/2026 lists:

- **Matched events** and **Unmatched events** by rule.
- **Successful deliveries** and **Failed deliveries**.
- **Downstream response time** in milliseconds.
- **Inbound event count** by bus.
- Time range and rule selection for analysis.

Distinguish clearly:

| Metric | Diagnoses | Insufficient to Conclude |
| --- | --- | --- |
| Inbound event count | Did producers send events into the bus? | Rule matching |
| Matched events | Did the pattern match? | Target receipt |
| Unmatched events | Event type/schema drift | Delivery failure |
| Successful deliveries | Target ACKs | Full business completion |
| Failed deliveries | Target invocation errors | Which target and why without tracing |
| Downstream response time | Latency until target ACK | Queue consumption lag |
| Outbox pending age | Source falling behind on publishing | Broker/target processing |
| DLQ backlog/oldest age | Failed events requiring remediation | All business events recovered |

The **Cloud Monitor update** dated 16/09/2026 notes that starting **22/09/2026 (UTC+8)** EventBridge metrics added a `region` dimension (for example `output_event_fail_origin`, `output_event_latency_origin`, `filter_event_success_origin`). When configuring metric queries/alarms, specify the right dimensions so an empty dashboard is not mistaken for zero errors.

### 13.3. Observing the Business Event Lifecycle

An event may pass through:

~~~text
RDS outbox PENDING
   → EventBridge PutEvents accepted
   → Event matched rule
   → Target HTTP/FC invoked
   → Target business committed
   → Consumer acknowledgement
   → Completed / quarantined / DLQ
~~~

Applications should emit **structured logs**:

~~~json
{
  "timestamp": "2026-11-29T05:20:00Z",
  "service": "grading-worker",
  "environment": "staging",
  "businessEventId": "evt-sub-101",
  "eventbridgeEventId": "eb-event-id-redacted",
  "correlationId": "trace-lab-101",
  "target": "grading-api",
  "stage": "BUSINESS_COMMIT",
  "result": "SUCCESS",
  "attempt": 2,
  "latencyMs": 81
}
~~~

**Never log raw student answers/grades/PII, AccessKeys, or target bearer tokens.** If the event envelope contains user identifiers, use pseudonymous references and enforce retention and log access controls.

### 13.4. SLOs, SLIs, and Alerts

**Hypothetical** example for the learning platform:

| SLO | Illustrative Target | Source of Evidence |
| --- | --- | --- |
| Publish accepted | ≥99.9% / 15 min | Outbox + PutEvents responses |
| Critical event delivery | ≥99.9% within 5 min | EventBridge delivery metrics + event age |
| Grading business complete | p99 under 2 min | RDS processing timestamps |
| Permanent event loss | 0 for submission/grade events | Source → processed reconciliation |
| Unprocessed DLQ age | Under 15 min for business-critical events | DLQ oldest age + owner acknowledgment |
| Poison event isolation | Does not block independent events past SLA | Task status, DLQ/error categories |
| Duplicate grade effect | 0 | RDS unique constraints + reconciliation |
| Sensitive payload logging | 0 | Log audits / SLS policy |

These figures are **not Alibaba Cloud SLAs**; adjust them to your application. Most importantly, verify **business correctness**: a delivered event that writes the wrong grade is still a failure.

### 13.5. Two-Tier Alerting

**Transport alerts:** EventBridge delivery failure rate, EventStream blocked state, FC errors/throttles, API Gateway 5xx, queue depth.

**Business alerts:** submissions lacking grades past deadline, spike in duplicate event rejections, outbox notifications pending too long, failed compensations.

Never rely solely on a single CloudMonitor CPU alert. Without DLQ monitoring or with broken IAM send permissions, events can be dropped unnoticed.

### 13.6. Reconstructing an Incident Timeline

~~~text
12:00:00 API RDS commit & outbox created
12:00:01 EventBridge accepted event
12:00:02 Rule matched, first delivery to FC failed (503)
12:00:14 Retry still failed, same event ID
12:00:50 Event routed to DLQ after retry policy exhausted
12:01:05 Incident alert triggered
12:08:00 FC restored
12:08:30 Canary replay succeeded
12:10:00 Controlled replay started at 50/s
12:14:00 Backlog cleared and RDS results reconciled
~~~

This is a **simulated timeline**, not an exact product retry schedule. Determine root causes using **real timestamps and traces**, rather than inferring retry counts solely from first and last logs.

## 14. Incident Runbook: Handling a Failing Target

### 14.1. Triaging from Symptoms

~~~mermaid
flowchart TD
    START["Business event not completed"] --> PUB{"EventBridge publish accepted?"}
    PUB -->|"No"| OUT["Outbox/API auth, quota, network, PutEvents response"]
    PUB -->|"Yes"| MATCH{"Matched rule?"}
    MATCH -->|"No"| RULE["Pattern/type/source/transform mismatch"]
    MATCH -->|"Yes"| TARGET{"Target delivery succeeded?"}
    TARGET -->|"No"| RET["Trace response, target health, retry, IAM, DLQ"]
    TARGET -->|"Yes"| BUS{"Business commit done?"}
    BUS -->|"No"| CON["Queue consumer, FC handler, RDS, dedup, offsets"]
    BUS -->|"Yes"| OK["Mark completed, audit latency"]
    RET --> FIX["Repair target + bounded replay/reconcile"]
    CON --> FIX
    RULE --> FIX
    OUT --> FIX
~~~

### 14.2. Troubleshooting Matrix

| Symptom | Layer / Likely Cause | Action |
| --- | --- | --- |
| `PutEvents` 403 | RAM/STS, API identity | Check role/actions and token |
| `PutEvents` 429 | Quota/throttling | Bounded backoff, rate limit, quota request |
| `PutEvents` HTTP 200 but nothing at target | Pattern unmatched / target config | Event trace, matched/unmatched metrics |
| Target Function Compute timeout | FC duration, RDS call, network | FC logs, duration/concurrency, throw exception |
| FC returns `{"success":false}` with no retry | Runtime treats invocation as success | Throw exception per target contract |
| HTTP API 401/403 | Target auth/connection secret | Review Basic/OAuth/API Key config |
| HTTP API 400 | Payload mapping/schema | Quarantine/repair; do not increase retries |
| HTTP API 429/503 | Downstream overload | Backoff/jitter, concurrency limits |
| Network timed out | VPC endpoint, SG, DNS, Internet route | Inspect network path, endpoint type, logs |
| EventStream task `Ready` | Fault tolerance prohibited, retries exhausted | Fix cause, resume per docs |
| EventStream `Start Failed` | Invalid resource/config | Repair target settings; no blind retry |
| Event lost after retries | Allowed without DLQ | Incident data-gap assessment, add DLQ |
| DLQ empty despite delivery failures | DLQ disabled, different error layer | Inspect task policy, trace |
| DLQ backlog ↑ | Target still down or replay stopped | Owner triage, restore/repair |
| Queue ACK but business incomplete | Consumer logic, premature Delete | Move ACK after durable processing |
| Duplicate grade/email | Retry after commit before ACK | DB ledger, outbox, provider dedup |
| CloudFlow Catch does not trigger | Retry rule still active / Errors mismatch | Workflow execution logs, rule order |
| CloudFlow fails after compensation | Compensation itself failed | Saga runbook and manual repair |
| Target bill/traffic spike | Retry amplification/fan-out | Event count, replay cap, billing |

### 14.3. Incident Severity Levels

**P0**: Risk of losing submission/grading data, duplicate charges/permissions, or permanent events dropped without a DLQ. Prioritize halting risky writers/flows, preserving logs and source data, and notifying business owners.

**P1**: Target is down or lag is rising, but DLQ and outbox remain durable; traffic can be throttled and recovered within RTO.

**P2**: Notifications/analytics delayed within acceptable thresholds with a recovery plan in place.

Never downgrade severity merely because EventBridge `Input Event Count` looks normal.

### 14.4. Short-Term Mitigation

- Throttle sources or **pause non-critical batch jobs**.
- Check target health and IAM/secrets/Connections.
- Ensure the DLQ is functioning with sufficient retention and budget.
- Avoid switching to `fault tolerance allowed` without a DLQ if events must be preserved.
- If the target is rate-limited, reduce concurrency/replay speed.
- Run a canary event end-to-end and verify business state.
- After recovery, replay with a rate cap; do not "drain all now" and knock the target offline again.

### 14.5. Closing an Incident with Reconciliation

For each `submissionId`:

~~~text
Source RDS authoritative submission exists?
Outbox event exists / published?
EventBridge trace and target delivery status?
Grading ledger processed_event exists?
Grade row matches expected state/version?
Notification outbox and final delivery status?
Any related event in DLQ/quarantine?
~~~

An incident closes only when **data correctness and backlog state** are proven. If an upstream event was never emitted due to an outbox publisher failure, an EventBridge DLQ cannot recover an event it never received.

## 15. Security, RAM, and Governance for Error Handling

### 15.1. Least Privilege per Hop

~~~mermaid
flowchart LR
    API["Spring Boot source API"] --> OUT["RDS outbox"]
    PUBLISH["Outbox publisher<br/>RAM role: PutEvents scope"] --> EB[("EventBridge custom bus")]
    OUT --> PUBLISH
    EB --> RULE["Event rule / target"]
    RULE --> FC["FC / API target"]
    FC --> RDS[("RDS grading")]
    RULE --> DLQ[("SMQ DLQ")]
    OPS["Incident/replay operator<br/>special role"] --> DLQ
~~~

| Principal | Minimum Permission | Do Not Grant by Default |
| --- | --- | --- |
| Source publisher | `PutEvents` to the exact custom bus | Full EventBridge admin |
| Rule/target service identity | Invoke the exact FC/API/queue | Access to all queues/targets |
| Grading worker | Read events, write the specific RDS schema | RDS admin / all OSS buckets |
| DLQ incident worker | Read one DLQ, replay to approved bus | Delete any queues/buses |
| Auditor | Read sanitized traces/metrics | Raw student payloads and secrets |
| CI/CD operator | Manage approved rules/versioned configs | Unscoped `DeleteBus` in prod |

**RAM control plane** permissions differ from data-plane access inside RDS/SMQ. Service-linked roles and cross-service permissions must be verified by **region/target**; do not copy one generic RAM JSON policy across all services.

### 15.2. VPC, TLS, and API Destinations

- ECS/ACK/SAE producers should use an EventBridge **VPC endpoint** when available and matching the network path.
- EventBridge API Destination supports Connection Network Type Internet/VPC by feature; VPC mode requires vSwitch/SG/routes.
- HTTP endpoints may need to be public depending on target type; never expose unauthenticated public endpoints for business webhooks.
- Use HTTPS/TLS and validate certificate CA and hostname.
- Store Connection secrets (Basic/API Key/OAuth) via supported managed mechanisms; never log them to SLS.
- Restrict Security Group ingress/egress; avoid `0.0.0.0/0` unless explicitly approved.
- Never construct target URLs from client-controlled event fields to prevent SSRF/credential exfiltration.

### 15.3. Payloads and PII

For `AssignmentSubmitted`, only IDs, version, and timestamps are needed for routing; assignment content should stay in OSS/RDS. Consumers must verify:

- Tenant identity beyond trusting `tenantId` asserted by the publisher alone.
- Event schema/version and payload type.
- Authorization to fetch the OSS object or RDS row.
- Data classification and retention.
- Never write raw PII into a DLQ with broader read access than the production database.
- Restrict replay operators from editing payloads to forge grades.

### 15.4. Replay Auditing Is a Sensitive Operation

Replaying a `GradeComputed` event can alter grades, send emails, or trigger workflows. Require:

~~~yaml
# Audit checklist, not EventBridge API configuration.
replayApproval:
  ticket: "<approved-ticket>"
  owner: "grading-service-owner"
  scope:
    dlq: "learning-grading-dlq"
    eventTypes: ["AssignmentSubmitted"]
    maxEvents: 50
  policy:
    preserveBusinessEventId: true
    targetRatePerSecond: 10
    requireCanary: true
    requireReconciliation: true
  execution:
    requestedBy: "<actor>"
    approvedBy: "<reviewer>"
    startedAtUtc: "<observed>"
    finishedAtUtc: "<observed>"
~~~

Do not let an uncontrolled script pull all DLQ messages and dump them into production. Separate producer and incident/replay operator roles, and review history via ActionTrail and supported logs.

### 15.5. Backup, Retention, and DR

- RDS submissions/outbox: verified backups, PITR, and retention.
- DLQ/SMQ: visibility timeout, max receive count, and finite retention (not infinite by default).
- EventBridge Event Trace has its own retention/availability; do not use it as long-term business storage.
- OSS quarantine artifacts: encryption, lifecycle rules, and least privilege.
- For cross-region DR, consider data residency, EventBridge same-region target constraints, cross-region routing, and transfer fees.
- Restore drills must verify the **dedup ledger and outbox state**; restoring only the submission table can trigger invalid publishes/replays.

## 16. FinOps and Capacity Planning for Event Retries

### 16.1. Accounting for Cost Where It Accrues

| Component | Billable Factors to Measure |
| --- | --- |
| EventBridge custom bus | Published events, delivery targets/fan-out, metering tiers |
| EventStream | Per-event or CU quota, idle resource fee, retry volume |
| EventHouse (if used) | Separate event data storage/analysis billing |
| FC target | Invocations, duration, concurrency, logs |
| HTTP/API Gateway | Requests, egress, gateway plan |
| SMQ/MNS/RocketMQ/Kafka | Queue operations/storage/retention/replicas |
| RDS consumer | Transactions/IOPS/storage, connection pool |
| Private networking | PrivateLink/VPC cross-region/Internet transfer |
| SLS/CloudMonitor/ARMS | Log ingestion/storage, metrics/trace retention |
| Recovery/replay | Extra events, invocations, transfers, engineering time |

According to **EventBridge Billing overview** (06/07/2026), custom buses/EventStream are billable resources, with EventStream supporting pay-by-event or pay-by-CU options by feature. **Do not add or mix `EventStream CU` with `SAE CU` or `Tablestore read/write CU`; they are distinct units.**

### 16.2. Retries Increase Operation Counts

Suppose **1 million events/day**, 1 target, **5%** of delivery attempts hit transient errors, and each failed event needs an average of **2 retries**:

~~~text
Base target deliveries          = 1,000,000
Failed first deliveries         =    50,000
Extra retries (illustrative)    =   100,000
Total attempted target invokes  = 1,100,000/day

Not all attempted invocations are necessarily equal
to billed events; use product-specific metering.
~~~

If an event fans out to 3 targets, attempted invocations multiply further. However, **do not estimate cost by multiplying attempts by one flat unit price** when target and stream billing rules differ.

### 16.3. EventStream Pay-by-Event and Retries

According to **Billing of event streams** (11/03/2026), event volume billing counts each **64 KB** unit; **retries incur additional charges under the event-volume rule**. For example, 1 million events × 2 retries can generate substantially more billable event units than baseline. Event bus target billing and CU-based EventStream billing work differently—always pull pricing for the exact product and region.

### 16.4. Sizing Replay Against Target Capacity

Suppose:

~~~text
Target sustainable throughput: 400 events/s
Live load at peak:             300 events/s
Headroom reserved for jitter:   50 events/s
Allowed replay budget:          50 events/s

DLQ backlog: 90,000 events
Theoretical replay duration: 90,000 / 50 = 1,800 sec = 30 minutes
~~~

In practice, factor in retries, failures, multi-tenancy, and rate limits. With a 90k backlog and only 5 minutes to recover, you need **capacity scaling or business SLA renegotiation**—never blindly crank up replay worker concurrency until the target chokes.

### 16.5. Cost Guardrails

- Configure budget alerts and assign owners for custom buses, EventStream, FC, queues, and logs.
- Keep event bodies compact; never embed PDFs/blobs inside events.
- Write precise rule filters to prevent unneeded fan-out.
- Size max attempts/retry duration to the business value of each event.
- Set DLQ retention long enough for recovery without retaining data forever.
- Reconcile duplicate business effects to prevent repeated charges or rewards.
- Delete lab resources **only after approval**, and verify billing afterward.
- Monitor retry storms from misconfigured integrations as both a **cost and availability risk**.

## 17. Lab A: EventBridge → Function Compute, Retries, and Event Trace

### 17.1. Objective

Build a small pipeline with a **custom event bus**, an `AssignmentSubmitted` rule, and a **Function Compute target** in a lab environment. This lab demonstrates:

- Events can be published yet remain **unmatched**.
- FC success and FC exceptions produce two distinct delivery outcomes.
- EventBridge retries when FC signals failure properly.
- Event Trace/metrics distinguish rule failures from target failures.
- An FC function returning `{"success": false}` without throwing may be treated as a success.
- Idempotency prevents duplicate side effects when the target commits before ACK fails.

### 17.2. Prerequisites and Guardrails

| Item | Requirement |
| --- | --- |
| Account | EventBridge and Function Compute enabled |
| Permissions | Least-privilege RAM, service role for FC target |
| Region | Same supported region |
| Bus | `learning-lab-bus`, custom |
| Source | `learning-lab-source`, custom application |
| Rule | `submission-to-fc-lab` |
| Target | Test FC function with no real side effects |
| Observability | Event Tracking/Event Trace, FC logs, metric monitoring |
| Safety | Budget cap, max test events, no PII, no production |
| Recovery | Test DLQ if supported by rule/target, tracked by owner |

### 17.3. Step A1 — Create a Mock Function Compute Target

Illustrative pseudocode for the FC handler; **not directly runnable code**, as Python/Node runtime handler signatures vary:

~~~text
on_event(event):
    validate event.type == "AssignmentSubmitted"
    event_id = event.data.eventId

    if event.data.simulate == "TRANSIENT_FAIL":
        raise TemporaryError("lab simulated FC exception")

    if event.data.simulate == "AMBIGUOUS_AFTER_COMMIT":
        persist_idempotent(event_id)
        raise TemporaryError("lab after-commit failure")

    persist_idempotent(event_id)
    return {"status":"ok"}
~~~

To observe EventBridge retries, you must **throw an exception** from the FC invocation path as documented in **Route events to Function Compute**. Never trigger retries by flooding production FC with hundreds of requests.

### 17.4. Step A2 — Event Bus, Source, and Rule

1. Open **EventBridge Console → Event Buses** and select the lab region.
2. Create **Custom Event Bus** `learning-lab-bus`.
3. Create custom source `learning-lab-source`.
4. Create rule `submission-to-fc-lab` matching the event type/source.
5. Choose the **Function Compute** target in the same region and configure the proper service role.
6. Select a **supported** retry policy and DLQ/fault tolerance option in the UI.
7. Never point to production targets or real notification channels.
8. Enable metrics/logs for both EventBridge and FC.

### 17.5. Step A3 — Publish a Mock Event

~~~json
{
  "source": "learning-lab-source",
  "type": "AssignmentSubmitted",
  "subject": "submission/lab-101",
  "data": {
    "eventId": "evt-lab-101",
    "submissionId": "lab-101",
    "simulate": "SUCCESS"
  }
}
~~~

Check the exact schema and required fields against your EventBridge console/API; this example is a **domain data fixture**. Publish via the custom event bus console per **Publish an event**, and save the returned event ID.

### 17.6. Step A4 — Positive Test

- With `simulate=SUCCESS`, FC executes and returns success.
- Query EventBridge **Event Tracking → Query By Event ID**.
- Verify Event Trace shows rule matched and target delivery success.
- Check FC logs for the corresponding `eventId` (without printing full payloads).
- Verify one mock business record or counter in the lab store.
- Record publish-to-delivery time and latency.

### 17.7. Step A5 — Transient Failure and Retry

Publish a second event:

~~~json
{
  "source": "learning-lab-source",
  "type": "AssignmentSubmitted",
  "data": {
    "eventId": "evt-lab-102",
    "submissionId": "lab-102",
    "simulate": "TRANSIENT_FAIL"
  }
}
~~~

Observe:

1. FC throws an exception, and EventBridge marks delivery failure/retry according to policy.
2. Record timestamps for each attempt/FC invocation.
3. After toggling the flag/fixing the lab handler, a retry can succeed if still within the retry window.
4. Once retries are exhausted, check the DLQ if configured with valid target permissions.
5. Do not assume there will always be exactly three calls if the UI/backend uses different count semantics or hits non-retryable errors; record **observed actuals**.

### 17.8. Step A6 — Unmatched Events and Ambiguous Outcomes

**Unmatched:** Publish an event with `type=AssignmentSubmittedTypo`. It may still be accepted by the bus, yet **no target delivery** occurs; check the Unmatched metric rather than looking in the target DLQ.

**Ambiguous outcome:** FC commits the event ID and then throws an exception. Retry invokes it again; the idempotent ledger must return no-op. Verify the **mock grade/notification was written only once**.

### 17.9. Lab A Results Table

| Test | Expected | Observed Evidence |
| --- | --- | --- |
| A1 valid event | Publish accepted, rule matched | Event ID + Event Trace |
| A2 FC success | Successful delivery | FC logs, target metric |
| A3 FC exception | Delivery fail/retry | Retry trace |
| A4 Unmatched type | No target attempt | Unmatched metric |
| A5 Retry exhausted | DLQ or task policy outcome | DLQ record/task state |
| A6 After-commit failure | Duplicate delivery possible, single business effect | Dedup ledger |
| A7 Wrong target permission | Configuration/AuthZ failure | Error trace + RAM audit |
| A8 Cleanup | No remaining billable lab resources after approval | Resource/billing review |

**Never mark PASS when you have only written the exercise**; actual experimental evidence is required.

## 18. Lab B: EventStream Retry, Fault Tolerance, and DLQ

### 18.1. Objective

Use a **lab EventStream** with a supported source/target in your region and intentionally make the **target temporarily unavailable**. Observe:

- Backoff Retry vs. Exponential Decay.
- Fault tolerance Allowed/Prohibited.
- DLQ capture vs. event discarded.
- Task transitions to `Ready`/`Start Failed` as applicable.
- Resource misconfiguration cannot be resolved by waiting for retries.

### 18.2. Choosing a Safe Source and Target

A suitable lab layout:

~~~text
Source test queue/topic (SMQ / RocketMQ, when supported)
    → EventBridge EventStream
    → Target test service/queue
    → Optional DLQ in separate test queue
~~~

**Do not assume every source/target combination is supported.** Choose a supported combination from the **EventStream console** and regional docs; never reuse the same queue as source, target, and DLQ to avoid infinite loops.

### 18.3. Step B1 — Configuration

1. Enable EventBridge/SMQ/target services on the test account.
2. Create separate source queue/topic and target queue/service.
3. Create a **test DLQ** with adequate retention and service permissions for EventBridge to write to it.
4. Create an EventStream with valid source and target.
5. Select **Backoff Retry** (or Exponential Decay) as the retry policy.
6. Choose **Fault tolerance Allowed** and enable the DLQ.
7. Set concurrency/flow controls if exposed in the console.
8. Record task state before and after starting.

### 18.4. Step B2 — Transient Target Failure

Use approved fault injection against the **test** target—for example, a test HTTP endpoint returning 503 or temporarily rate-limiting the test target (never impact shared resources). Send 3–5 mock events.

Record:

- Attempt timestamps (do not assume retries fire on exact wall-clock intervals).
- Data-plane error categories.
- DLQ messages after retries are exhausted.
- Whether subsequent events continue processing under **Allowed**.
- EventBridge metrics and log evidence.

### 18.5. Step B3 — Fault Tolerance Prohibited

In a **separate lab task** or after draining the backlog:

1. Select **Prohibited**.
2. Send an event that triggers a persistent failure.
3. Observe the task stop after exhausting retries and potentially return to `Ready`.
4. Verify subsequent events are no longer processed per policy.
5. Fix the target and resume the task per console docs.
6. Reconcile events before and after the pause instead of assuming all events were processed.

**Never toggle policies repeatedly on a task carrying production traffic**; doing so affects ordering and availability.

### 18.6. Step B4 — Configuration Error

In the lab, configure a **non-existent target resource** or an identity lacking permissions using an approved test method:

- The task may enter `Start Failed`/`Startup Failed` instead of cycling through normal retry intervals.
- Fix the resource/ARN/permissions.
- Restart/resume per documentation without blindly raising the retry budget.
- Check for event gaps/backlog and traces.

If safe simulation is not possible, run a **desk exercise** using mock logs and a decision tree instead of disrupting shared tasks.

### 18.7. Step B5 — Inspecting the DLQ and Replaying

- Confirm failed events enter the DLQ under fault tolerance allowed once retries are exhausted.
- The DLQ stores **raw data** per product behavior; enrich metadata from tracing if needed.
- Repair the target first.
- Replay **one canary event**, preserving `data.eventId`.
- Only then replay in small rate-capped batches.
- Verify queue/target output and idempotency.
- Remove DLQ entries according to approved retention/reconciliation policy.

### 18.8. Lab B Results Table

~~~yaml
# Worksheet, not an EventStream API request.
labB:
  region: "<lab-region>"
  eventStreamId: "<redacted-id>"
  source: "<lab-source>"
  target: "<lab-target>"
  retryPolicy: "BACKOFF_RETRY"
  faultTolerance: "ALLOWED"
  dlq:
    configured: true
    testMessageCount: "<measured>"
    rawEventPreserved: "<pass/fail>"
  observations:
    retryAttempts: "<measured>"
    attemptIntervals: "<measured>"
    targetRepairSucceeded: "<pass/fail>"
    allowedModeDidNotBlockSubsequent: "<pass/fail>"
    prohibitedModeBlockedWhenExhausted: "<pass/fail>"
    nonRetryableConfigErrorDetected: "<pass/fail>"
  replay:
    businessEventIdPreserved: "<pass/fail>"
    targetEffectExactlyOnceAtBusinessLevel: "<pass/fail>"
  cleanupApproved: false
~~~

This table defines **expected evidence**. Fill in real results only after running the tests, and do not treat `dlq.configured: true` as proof that DLQ permissions work.

## 19. Lab C: Spring Boot RDS Idempotency + CloudFlow Retry/Catch

### 19.1. Objective

Combine a **Spring Boot consumer** and a **CloudFlow workflow** to test two independent questions:

1. If EventBridge delivers `AssignmentSubmitted` multiple times, does RDS write the grade only once?
2. If a CloudFlow step hits a transient error, does Retry/Catch transition state properly without duplicating business effects?

### 19.2. Step C1 — Prepare Test RDS

Create `processed_event` and `submission_grade` from Section 9. Use mock submission/event IDs only. Configure unique constraints and backup/rollback inside the lab environment.

### 19.3. Step C2 — Positive Test

Invoke the handler with:

~~~json
{
  "eventId": "evt-lab-201",
  "submissionId": "sub-lab-201",
  "grade": 89.50
}
~~~

Verify via SQL:

~~~sql
-- Test RDS only.
SELECT consumer_name, event_id, processed_at
FROM processed_event
WHERE event_id = 'evt-lab-201';

SELECT submission_id, grade, source_event_id
FROM submission_grade
WHERE submission_id = 'sub-lab-201';
~~~

Expect **1 row** in each table with the matching `businessEventId`.

### 19.4. Step C3 — Duplicate Delivery

Resend the **exact same event** with the same ID and unchanged payload:

- The handler detects the `processed_event` unique constraint conflict.
- No second grade row is written.
- No exception is thrown that would cause infinite broker retries for an already-processed event.
- `source_event_id` stays unchanged and the idempotent ledger count remains 1.

**Never invoke a second time with a different grade under the same `eventId`** and treat it as a valid duplicate. Differing payloads indicate an integrity violation requiring a payload hash or ID uniqueness verification policy.

### 19.5. Step C4 — Concurrent Duplicate Test

Launch two lab workers processing the same `eventId` simultaneously. Verify:

- One transaction wins; the other sees the duplicate.
- No partial commit occurs where `processed_event` exists without `submission_grade`.
- The duplicate-catching handler ACKs only when the ledger row exists.
- If a transaction hits deadlock/timeout, bounded retry does not create a duplicate grade.
- Inspect HikariCP pool sizing and RDS indexes.

### 19.6. Step C5 — CloudFlow Task Retry

Create a staging CloudFlow workflow invoking a test FC function, with `Retry` for `FC.ResourceThrottled` or `FnF.TaskTimeout` and `Catch` routing to `ReviewError`:

- Task fails initially then succeeds: Retry attempts and intervals are measured.
- Error outside Retry match: Catch routes to `ReviewError`.
- After `MaxAttempts` is exhausted, Catch is triggered.
- Catch state never reports business success without compensation.
- With `OutputConstructor`, fields pass cleanly to the next state.
- Keep `eventId` stable across workflow execution and DB handling.

### 19.7. Step C6 — Non-Retryable Error

Simulate an invalid assignment schema error rather than an FC throttle. Add a Catch rule for business validation or route to quarantine. Goal: avoid retrying corrupted data 100 times while retaining an audit trail and owner.

### 19.8. Step C7 — Summary Matrix

| Check | Expected |
| --- | --- |
| One event handled once | 1 `processed_event` row, 1 grade row |
| Same event delivered twice | 1 grade row, second attempt no-op |
| Two concurrent deliveries | 1 grade row, no partial commit |
| DB transient error | Bounded retry, event not silently lost |
| Stale aggregate version | No stale overwrite |
| CloudFlow retryable error | Retry first, Catch after exhausted |
| CloudFlow non-retryable error | Catch/incident state |
| Completion metadata | End-to-end trace, event age measured |
| Security | No secrets or student PII in logs |
| Cleanup | Lab-only resources released with approval |

**Never delete production data to demonstrate deduplication.** Always use synthetic data, test databases, and mock event IDs.

## 20. Common Mistakes

**"EventBridge PutEvents success means grading is complete."** Wrong. It only confirms the bus accepted the event; rule matching, target delivery, and business commit remain.

**"If events don't reach the target, increase target retries."** Not necessarily. The event may be **unmatched** due to a wrong `type`/`source`, in which case there is no delivery attempt to retry.

**"At-least-once means delivered once."** Quite the opposite—you must design for at least one delivery and possible duplicates.

**"An EventBridge-assigned event ID is enough to dedup every replay."** Not when republishing/replaying generates a new envelope; use a stable business `eventId`.

**"EventBridge successfully delivered to SMQ, so the worker already processed it."** Wrong. SMQ still involves visibility timeouts, receive/delete, DLQs, and consumer business code.

**"Retries will eventually fix a 400 Invalid JSON error."** Wrong. Poison payloads generally must be quarantined and corrected.

**"HTTP 429 is non-retryable because it is a 4xx code."** Architecturally wrong; 429 indicates throttling, though actual retry behavior depends on the connector.

**"HTTP 503 guarantees the target didn't commit."** Wrong. A response can be lost after commit; idempotency is still required.

**"Returning JSON `success=false` from Function Compute makes EventBridge retry automatically."** Not if the runtime reports invocation success; per FC integration docs, you must throw an exception.

**"176 retries means it will retry 176 times for every error."** Wrong—retry windows, connector conditions, and non-retryable config errors also apply.

**"Longer backoff is always better."** Not for real-time SLAs; consider business event age.

**"Fault tolerance allowed guarantees zero data loss by default."** Not unless a DLQ is configured for when retries are exhausted.

**"Fault tolerance prohibited achieves reliability without disrupting the service."** Wrong—the task can block, hurting backlog and SLAs.

**"EventStream task `Ready` means the HTTP target returned 200 Ready."** Wrong—that is the **task state**.

**"EventStream and CloudFlow share one unified Retry policy."** Wrong. CloudFlow defines per-state Retry/Catch; EventStream has backoff/decay/fault tolerance.

**"CloudFlow Catch runs before Retry."** Wrong—Retry is evaluated first.

**"Put `FnF.ALL` before specific rules for convenience."** Wrong. The wildcard prevents specific rules below it from ever matching.

**"Once we have a DLQ, we don't need a replay runbook."** Wrong. A DLQ stores failed messages; it does not recover them automatically.

**"Draining the entire DLQ as fast as possible shortens outages."** Wrong if live traffic plus replay exceeds target capacity.

**"Moving to a DLQ means global ordering no longer matters."** In many business workflows, replaying an older event after a newer one corrupts state; versioning is needed.

**"Inserting into RDS `processed_event` and committing first, then writing the grade, is enough."** Wrong. Both must be atomic; crashing in between causes the event to be skipped on retry.

**"Transactional outbox prevents all duplicate events."** Wrong. A publisher crash after EventBridge accepts but before marking `PUBLISHED` still causes re-emission.

**"Kafka idempotent producer guarantees emails aren't sent twice."** Wrong. Broker-level idempotence does not cover external email or RDS side effects.

**"HTTP 200 backed by an in-memory queue is durable."** Wrong. Application rollouts can lose pending tasks.

**"CloudFlow automatically rolls back prior RDS/OSS transactions."** Wrong. Compensating actions and idempotent rollback logic must be built explicitly.

**"EventBridge Event Trace replaces business reconciliation."** Wrong. Trace reflects delivery, not business correctness.

**"Queue DLQ retention resets when messages move from the source queue."** Not by default in SMQ; documentation explicitly states retention does not reset.

**"Fix target 403 auth errors by increasing retries."** Wrong. Fix RAM/Connection/roles and assess blast radius.

**"Having a private VPC endpoint removes the need for target authentication."** Wrong. VPC reduces exposure but does not replace identity or payload validation.

**"Costs only apply once per original event."** Wrong. Fan-out, retries, EventStream volume billing, and DLQ/FC/queue processing can multiply costs.

**"Delivery fail count of 0 means everything is healthy."** Not necessarily. Events could be unmatched, unpublished, or ACKed by targets whose consumers still failed.

**"Having a lab YAML with `true` values means the test passed."** Wrong. Worksheets are templates; real timestamps, logs, traces, and outputs are required.

## 21. Design Checklist and Production Go/No-Go

### 21.1. Data and API Contracts

- [ ] Identify the event source of truth, business operation, and expected SLO.
- [ ] Keep `data.eventId` stable across retries/replays without relying solely on envelope ID.
- [ ] Enforce schema/versioning, tenant isolation, validation, and size limits.
- [ ] Exclude unnecessary PII/large OSS blobs from event bodies.
- [ ] Test rule patterns positively and negatively; assign metrics/owners for unmatched events.
- [ ] Ensure event transformations never strip idempotency/correlation fields.
- [ ] Define response contracts on every target API for success, validation errors, timeouts, and throttling.
- [ ] Ensure targets ACK only after durable commit or durable quarantine is confirmed.
- [ ] Ensure FC throws exceptions when EventBridge should treat invocations as failed.
- [ ] Ensure outbox/broker publishers inspect full responses and partial batch failures.

### 21.2. Retry, Fault Tolerance, and DLQ

- [ ] Distinguish retry policies across event rules, EventStream, CloudFlow, and queue consumers.
- [ ] Choose backoff/decay matching recovery windows and business event age.
- [ ] Bound max attempts, concurrency, and deadlines across **all** application-owned retries.
- [ ] Avoid blind retries for configuration, permission, or permanent validation errors.
- [ ] If EventStream fault tolerance is `allowed`, configure a DLQ with proper IAM, retention, and alerts.
- [ ] If fault tolerance is `prohibited`, maintain a runbook to resume blocked tasks.
- [ ] Ensure DLQ targets do not form loops or share queues unsafely.
- [ ] Test DLQ retention, message counts, oldest age, and permissions.
- [ ] Enforce replay ownership, rate caps, approvals, auditing, canary tests, and reconciliation.
- [ ] Route poison/permanent business events to quarantine.
- [ ] Ensure event IDs and aggregate versions block stale replays.
- [ ] Monitor retry storms, poison counts, DLQ depth, and outbox pending age on dashboards.

### 21.3. Consistency, Security, and Operations

- [ ] Enforce RDS `processed_event` ledger uniqueness inside the same transaction as business writes.
- [ ] Verify duplicate deliveries do not produce duplicate grades, emails, or external billing.
- [ ] Commit source submissions and outbox entries atomically.
- [ ] Ensure contention-free multi-worker outbox claiming with leases/recovery.
- [ ] Guard against out-of-order events via state/version transitions.
- [ ] Protect external side effects with outbox, provider dedup, or reconciliation.
- [ ] Test CloudFlow Catch/Retry error matches; configure alerts for compensation failures.
- [ ] Enforce least privilege on RAM/service-linked roles and EventBridge/FC/API Destination permissions.
- [ ] Manage secrets via trusted providers and use TLS/VPC/private API paths as supported.
- [ ] Ensure logs, traces, and DLQs exclude raw student answers, credentials, and unnecessary PII.
- [ ] Monitor Input Event Count, Matched/Unmatched, Success/Failure, and downstream latency.
- [ ] Verify Event Trace/CloudMonitor dimensions match the region and metric generation.
- [ ] Conduct backup/restore drills for RDS/outbox, DLQ retention, and disaster recovery.
- [ ] Maintain an incident runbook covering publish→match→deliver→process→commit.
- [ ] Account for quotas, event sizes, fan-out, and retry/FC/queue/PrivateLink costs.
- [ ] Clean up lab/test resources only after approval per retention and audit policies.

### 21.4. Go/No-Go Worksheet

~~~yaml
# Production approval worksheet, NOT an EventBridge API payload.
goNoGo:
  module: "CLOUD_PROVIDERS_ALIBABA"
  topic: "Event delivery, retry, and failed target handling"
  delivery:
    positiveEventTracePassed: "<evidence>"
    unmatchedEventTestPassed: "<evidence>"
    retryPolicyMeasured: "<evidence>"
    targetFailureDetected: "<evidence>"
  recovery:
    dlqCaptureVerified: "<evidence>"
    permanentErrorQuarantined: "<evidence>"
    replayCanarySuccessful: "<evidence>"
    maxReplayRateApproved: "<number>"
  correctness:
    duplicateBusinessEffectCount: "<measured>"
    eventOrderingGuardVerified: "<evidence>"
    rdsOutboxAtomicityVerified: "<evidence>"
    consumerLedgerAtomicityVerified: "<evidence>"
  operations:
    IAMLeastPrivilegeReviewed: false
    sensitiveDataRedacted: false
    alertRulesConfigured: false
    budgetReviewed: false
    restoreDrillRecorded: false
    ownerApproval: "<required>"
~~~

The `false` values under `operations` are **unverified defaults**, not observed failures. Mark them complete only when evidence is recorded; never treat this lesson itself as production certification.

## 22. Self-Assessment Questions and Exercises

1. What are the five success levels from source RDS commit to business commit?
2. Why does `PutEvents` HTTP 200 not guarantee FC processed the event successfully?
3. When an event is unmatched, do target retries run?
4. Why must learners store `businessEventId` in addition to `event.id`?
5. What risks arise from at-least-once delivery after a timeout following an RDS commit?
6. Distinguish EventStream from event bus/rule regarding source/target handling.
7. Why can EventStream fault tolerance Allowed without a DLQ lose data?
8. What availability trade-off does fault tolerance Prohibited introduce?
9. How should non-retryable configuration errors be resolved?
10. How do EventStream Backoff and Exponential Decay differ?
11. Why does CloudFlow Retry/Catch not share EventStream's default retry counts?
12. If an FC handler catches an exception and returns `success=false`, will EventBridge always retry?
13. Why can an HTTP 202 Accepted webhook still lose work?
14. Which operations must live inside the same transaction in an RDS idempotent consumer?
15. If a unique grade constraint conflicts due to **a different event**, should it ACK as a duplicate?
16. What happens if the outbox publisher crashes after publish success but before marking `PUBLISHED`?
17. Why must replay keep the business ID even if the envelope ID changes?
18. What should be done when a DLQ contains multiple distinct poison events?
19. Why can draining a DLQ at high speed bring the target down again?
20. Does CloudFlow evaluate Retry or Catch first?
21. What is the risk of placing `FnF.ALL` before specific error rules?
22. Why do cross-service workflows not automatically have distributed ACID transactions?
23. What different questions do Matched/Unmatched and Delivery Failure metrics answer?
24. How do you detect that SMQ ACKed an event while the worker still failed to process it?
25. Can DLQ retention and event traces replace RDS backups?
26. During a target 403 incident, why is increasing retries counterproductive?
27. Which RAM permissions should be reviewed for EventBridge → FC/SMQ/API Destination?
28. What steps keep replays from exposing PII or secrets?
29. How do you estimate retry amplification and cost across multiple targets?
30. What evidence is required for a passing Go/No-Go case?

**Brief hints:** (1) Source commit, publish accepted, matched, delivered, business committed. (2) It is only a bus ACK. (3) No. (4) Republishing changes the envelope ID. (5) Duplicate side effects. (6) Bus handles rule-based fan-out; stream is a source→target task. (7) Exhausted retries discard events. (8) Blocks task and grows backlog. (9) Fix resources/permissions and resume. (10) 3 retries at 10–20s vs. 176 up to 24h/512s. (11) Different state-level scope. (12) Not if FC marks invocation success. (13) In-memory jobs disappear on crash. (14) Ledger + business effect. (15) No. (16) Republishes a duplicate. (17) Dedup keys on business ID. (18) Quarantine and classify. (19) Exceeds target capacity. (20) Retry. (21) Wildcard shadows specific rules. (22) Compensation/Saga must be designed explicitly. (23) Rule filtering vs. target transport. (24) Consumer queue metrics/ledger. (25) No. (26) Permanent auth failure. (27) Identity, target resource scope, and service role. (28) Access control, strip sensitive payloads, and audit. (29) Attempts × fan-out × event size/quota. (30) Traces, DLQ, SLOs, dedup, and security/cost/owner approvals.

## 23. Official Reference Documentation

These references were verified against **2026** updates. Before production deployment, verify **region, availability, edition, source/target types, quotas, SDK versions, and the billing console**.

### 23.1. EventBridge Event Bus and Delivery

- [EventBridge: Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — rule matching, target fan-out, region/target limits; updated 11/03/2026.
- [EventBridge: Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview) — FC, SMQ, HTTP(S), RocketMQ, EventBridge targets.
- [EventBridge: Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — Backoff/Exponential Decay, fault tolerance, DLQ; updated 11/03/2026.
- [EventBridge: Retry and DLQ for Message Integration](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues) — 3/176 retries, task blocking, and DLQ; updated 25/08/2026.
- [EventBridge: Route events to Function Compute](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-function-compute) — FC must throw an exception to trigger EventBridge retry.
- [EventBridge: Route events to an API destination](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-api-trigger) — Basic/API Key/OAuth Connection, Internet/VPC, event trace; updated 20/06/2026.
- [EventBridge: Publish an event](https://www.alibabacloud.com/help/en/eventbridge/user-guide/publish-an-event) — custom bus console publish and event ID; updated 11/03/2026.
- [EventBridge: View metric monitoring](https://www.alibabacloud.com/help/en/eventbridge/user-guide/view-metrics) — matched/unmatched, delivery successes/failures, latency; updated 17/07/2026.
- [EventBridge: Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits) — buses, rules/targets, event size, throughput.
- [EventBridge: FAQ](https://www.alibabacloud.com/help/en/eventbridge/support/basic-questions) — HTTP target vs. API destination/network, routing faults.
- [EventBridge: Use Java SDK to publish events](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/use-sdk-for-java-to-publish-events) — `PutEvents` response status/errors.
- [EventBridge: Create a custom event source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge) — source/bus/rule setup, lab.
- [EventBridge: EventBridge billing overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-overview) — custom bus, EventStream, EventHouse, fees; updated 06/07/2026.
- [EventBridge: Billing of event streams](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-of-event-streams) — per-event vs. CU and retries; updated 11/03/2026.

### 23.2. CloudFlow and SMQ/MNS

- [CloudFlow: Error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry/Catch order, MaxAttempts, IntervalSeconds, BackoffRate, `FnF.ALL`; updated 11/03/2026.
- [CloudFlow: EventBridge event scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling) — push retry/DLQ before workflow begins.
- [CloudFlow: Basic concepts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/basic-concepts-new) — workflow states, integration modes, and compensation concepts.
- [SMQ/MNS: Dead-letter queue](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue) — max receive count, retention does not reset; updated 20/06/2026.

### 23.3. CloudMonitor and Application Code

- [CloudMonitor: EventBridge metric updates](https://www.alibabacloud.com/help/en/cms/updates-to-cloud-monitor-metrics-for-eventbridge) — added `region` dimension starting 22/09/2026, alarm impact.
- [Spring Boot: SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource, transactions/JDBC.
- [Spring Framework: Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `TransactionTemplate` and atomic database operations.
- [Spring Cloud Function / Function Compute documentation](https://www.alibabacloud.com/help/en/functioncompute/) — FC runtime handlers/errors, logs, and concurrency by version.

**Conclusion:** In **API and Workflow Orchestration** systems on Alibaba Cloud, reliable event delivery design must clearly separate **publish, match, transport delivery, and business commit**. Configure **retries** appropriate for the error category, a **DLQ** to avoid losing events after retries are exhausted, **fault tolerance** matching progress/ordering requirements, and **CloudFlow Retry/Catch** when multi-step orchestration is involved. On both source and target sides, **transactional outbox, stable business event IDs, RDS idempotency, and version-aware state transitions** prevent data loss and duplicate processing across timeouts and replays. Finally, Event Trace, CloudMonitor, recovery runbooks, RAM/VPC/TLS, cost controls, and intentional failure testing form the foundation for operating event-driven workflows on Alibaba Cloud safely and reliably.
