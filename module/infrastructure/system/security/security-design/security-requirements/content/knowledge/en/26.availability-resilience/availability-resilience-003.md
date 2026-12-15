# Resource limit

## 1. Objective of resource limit requirements

A **resource limit** is an enforced cap on the amount of resources that a request, task, identity, or customer group is allowed to consume. Resources may include CPU, memory, connections, processing threads, storage capacity, bandwidth, or calls to billable services.

In the **Availability and resilience** chapter, resource limits help the system maintain serviceability when load increases, a component slows down, or abuse occurs. An authenticated and properly authorized request can still consume excessive resources. Therefore, authentication and authorization requirements must be paired with requirements for acceptable resource usage.

After this lesson, learners can:

- Identify resources at risk of exhaustion from data flows and threat models.
- Write limits specifying units, scope, enforcement points, and behavior when thresholds are exceeded.
- Link requirements to load isolation, logging, recovery, and test criteria.
- Distinguish per-request limits from service-wide limits.

Saying "the system must prevent overload" is insufficient for implementation or acceptance. The specification must answer: **who is limited, which resource is limited, where it is measured, over what interval, what happens when exceeded, and what evidence proves the requirement is met**.

## 2. Turning risks into requirements

### 2.1. Running scenario: multi-tenant report export

Suppose a platform allows customers to generate reports from their organization's data. Each organization is a **tenant**; a tenant can have multiple users and multiple API keys. Report export tasks read the database, build the content, and write output files.

A tenant sending many valid export requests can trigger a cascade of impacts:

1. Queues grow faster than processing speed.
2. Workers hold large amounts of memory and database connections.
3. Normal data-read requests must wait for shared resources.
4. Clients time out and resend requests.
5. Task counts keep climbing, making recovery difficult.

Overload sources may be attackers, retry bugs in integrations, an oversized report, or a misscheduled background job. Security requirements must control impact without depending on determining the sender's intent.

OWASP classifies uncontrolled resource consumption as risk API4:2023; impacts may include denial of service and increased operational costs. [Source: OWASP API4:2023](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

### 2.2. Traceability chain

| Component | Example in the report export service |
| --- | --- |
| Asset | Interactive API availability, tenant data, and infrastructure budget |
| Risk | One tenant occupies most workers and database connections |
| Objective | Limit the impact of the load-generating tenant and maintain service for other tenants |
| Requirement | Each tenant has at most two running export tasks cluster-wide |
| Architectural control | Per-tenant admission control, dedicated worker pool, shared execution-grant mechanism |
| Evidence | Concurrency tests across multiple replicas and measurements of actual running tasks |

Admission control is the step that decides whether the system can accept or start additional work based on remaining budget.

Product names or configuration snippets do not replace requirements. For example, "use a gateway" does not tell us which resources the gateway must protect, whether internal call paths are subject to limits, or whether limits hold when scaling replicas.

## 3. Dimensions to limit

| Limit type | Question answered | Example |
| --- | --- | --- |
| Per-request | How large or complex can a single request be? | Maximum 1 MiB decompressed payload |
| Rate limit | How many operations may start within a time interval? | Limit the submission rate of report creation requests |
| Concurrency limit | How many operations may run simultaneously? | Two running export tasks per tenant |
| Cumulative quota | How much total usage is allowed in a period? | 1,000 processing starts per tenant per UTC day |
| Queue | How much unprocessed work may be held? | Maximum 200 pending tasks cluster-wide |
| Timeout or deadline | How long may an operation hold resources? | Maximum 120 seconds execution time |
| Execution resources | How many resources may one processing sandbox occupy? | 128 MiB memory accounted for one task sandbox |
| Cost budget | How much monetary cost may be incurred at most? | Stop calling the provider after exhausting the allocated budget |

Rate limits alone do not protect against a single very expensive request. Per-request size limits also do not prevent thousands of small requests running concurrently. HTTP request counts do not always equal business operation counts: a batch request can trigger many sub-operations.

Client timeouts only end the client's wait. Server-side tasks may continue running without cancellation and resource reclamation mechanisms. Increasing replica counts can also raise total connections to a database with finite capacity.

A **hard limit** is a level that must be enforced; a **soft limit** is a warning level or throttling trigger. An alert sent after exceeding a budget does not constitute a hard cost cap.

### 3.1. Inventory along the processing path

| Resource | Exhaustion risk | What must be specified |
| --- | --- | --- |
| CPU | Expensive searches, image processing, report generation | Complexity, sub-operation count, execution time, isolation level |
| Memory | Loading entire files, large result sets, decompression bombs | Actual bytes read, decompressed data, per-job state, and concurrent job count |
| Threads, processes, file descriptors | Holding many connections or spawning child processes | Total open count, hold duration, and reclamation lifecycle |
| Database connections | Workers holding slow queries or long transactions | Connection budget, pool wait time, query and transaction timeouts |
| Queues | Producers faster than consumers | Item count, total byte capacity, task age, and full-queue behavior |
| Disk and storage | Unbounded growth of temporary files, reports, or logs | Per-task capacity, total capacity, retention, and cleanup |
| Bandwidth | Prolonged uploads, downloads, or streams | Size, stream count, connection hold time, and appropriate transfer rate requirements |
| External services | Excessive email, SMS, or billable calls | Per-principal and system-wide budgets, retries, and exhaustion behavior |
| Observability systems | Huge logs or uncontrolled metric label growth | Log budgets, length limits, and label cardinality caps |

With compressed data, compressed file size does not reflect memory needed after decompression. With images, byte counts do not fully reflect decoded pixels. Specifications must cap both input representation and actual generated work.

## 4. Scopes and identities used to calculate limits

### 4.1. Combining multiple limit layers

For report export tasks, a policy may simultaneously require:

- Each user has at most one running task.
- Each tenant has at most two running tasks across all users and API keys.
- The entire cluster has at most 20 running tasks.
- Each worker still obeys local memory and connection budgets.

A task may start only when all relevant limits are satisfied. Tenant limits support fairness; cluster-wide limits protect total capacity; local limits protect each execution point.

The tenant key must come from an authenticated and authorization-checked context. Do not directly use a client-declared header to determine which tenant is charged quota. Creating extra API keys or switching devices must not increase tenant limits.

Public endpoints need pre-authentication protection. Relying solely on IP easily impacts users behind shared NAT and fails to cover distributed sources. Source-address headers may only be trusted when coming from properly configured trusted proxies.

Internal call paths, scheduled tasks, and admin APIs must also fall within appropriate budgets. If admin exceptions are needed, define scope, expiration, and granting authority; overall system limits must still protect the system.

### 4.2. Distributed limits

If each replica permits two tasks per tenant, four replicas can let a tenant run eight tasks. That is a local limit and does not satisfy "two tasks cluster-wide."

For cluster-wide caps, checking and reserving execution rights must avoid races across replicas. Coordination may be centralized or pre-partitioned into budget slices whose sum does not exceed the cap. Requirements must describe behavior when the coordinator loses connectivity.

For example: stop granting new execution rights for export tasks when shared budgets cannot be verified; already-authorized work continues subject to deadlines. Read APIs may continue on an independent pool if architecture allows.

When using time-bounded leases, lease expiration does not prove an old worker stopped consuming resources. Renewal coordination and stopping old workers are needed before reallocating those resource slots. Do not simply clear a counter and assume resources were freed.

If a distributed mechanism permits temporary overshoot, the specification must publish the overshoot bound and test that bound. Do not describe an approximate counter as an absolute limit.

## 5. Choosing grounded thresholds

Thresholds must be grounded in business needs, measurements, and resource budgets. Normal data, worst-case valid inputs, peak load, and capacity under component failure must all be considered.

**Numbers in this lesson are examples for learning how to write specifications, not defaults for every system.**

### 5.1. Memory-based estimation

A rough calculation for an execution sandbox:

```text
C_memory <= floor((M_total - M_base - M_reserve) / M_job)

M_total   = total usable memory
M_base    = baseline memory of runtime and shared components
M_reserve = reserve for fluctuations and essential operations
M_job     = incremental memory budget per concurrent task
```

For example, with 4,096 MiB total memory, 1,024 MiB baseline, 512 MiB reserve, and 128 MiB per task:

```text
C_memory <= floor((4096 - 1024 - 512) / 128) = 20
```

This is only a memory constraint. Permitted concurrent tasks also depend on CPU, database connections, I/O, and other shared resources. Native memory, child processes, buffers, and runtime overhead must be accounted for per execution model; looking only at heap does not reflect total usage.

Suppose the database grants the service a budget of 120 connections. If at least 24 connections must be reserved for interactive APIs, the remaining pools combined must not occupy more than 96 connections. Increasing replicas must still stay within this total budget or receive a new budget after capacity verification.

Dedicated pools do not automatically isolate database CPU, data locks, or I/O. Those shared resources still require load testing.

### 5.2. Queues and wait times

In steady state, Little's Law describes the average relationship `L = λ × W`, where `L` is the number of items in the system, `λ` is the completion rate, and `W` is the time work spends in the system. This relationship helps identify impacts when processing time rises; it does not by itself determine safe thresholds for bursts or tail latency.

When arrival rates persistently exceed completion rates, lengthening queues only delays resource exhaustion. Bounded queues, maximum wait times, and **backpressure**—rejecting or signaling senders to slow down when capacity is exhausted—are required.

## 6. Verifiable specification framework

| Item | Details to clarify |
| --- | --- |
| Requirement ID | Stable identifier linking risk, design, and testing |
| Risk, objective | Exhaustible resources and capabilities to protect |
| Target, scope | User, tenant, endpoint, job, replica, or cluster-wide |
| Quantity, unit | Bytes, MiB, task count, seconds, or budget units |
| Threshold, period | Maximum value, time window, time zone, and rounding rules |
| Enforcement point | Before allocation, while reading streams, or before calling dependencies |
| Exceedance behavior | Reject, cancel, or queue with bounded rules clearly defined |
| Failure behavior | Counter loss, worker crash, cluster scaling, or slow dependencies |
| Observability | Metrics, events, and permitted logged data |
| Acceptance | Load, environment conditions, pass outcomes, and evidence |
| Owner | Team deciding policy and team operating the enforcement point |

You can use this structure:

> Under [conditions], the system must limit [quantity] of [target] to [threshold and scope], enforced at [control point]. When exceeded, the system must [behavior] and reclaim [resources] within [duration]. Compliance is verified by [tests and measurements].

The enforcement point must sit before the corresponding resource-intensive operation. Checking record counts after loading the entire result set does not protect memory. Checking storage capacity after filling the disk does not protect storage.

## 7. Sample requirement set for the report export service

In this example, `1 MiB = 1,048,576 bytes`. "Cluster-wide" includes all replicas and workers belonging to the service. Limits apply after data-access authorization checks; they do not grant extra permissions to senders.

### RL-001 — Input and complexity

The report creation API must simultaneously satisfy:

- HTTP payload before decompression does not exceed 512 KiB; payload after decompression does not exceed 1 MiB.
- Accept only uncompressed or gzip content per API contract; unsupported encodings are rejected before business processing.
- JSON nesting depth is at most 32; `record_ids` array has at most 1,000 elements; `page_size` is between 1 and 200.
- Byte counts are checked while reading and decompressing, even when `Content-Length` is absent. Do not buffer the entire oversized payload before checking.
- When size is exceeded, stop reading or processing as supported by the protocol, release buffers, and return `413`. Field-range or depth contract violations return `400` with a stable application error code.

Limits are inclusive of the threshold: exactly 1 MiB after decompression may still be accepted if other conditions pass. Do not silently truncate input lists as that can produce wrong reports. JSON depth counting rules must align between validators and test profiles.

### RL-002 — Concurrent tasks

Each user has at most one running export task; each tenant has at most two; the cluster has at most 20. Tasks transition to running only after acquiring all required execution grants and confirming the worker has sufficient local budget.

Counters include tasks being canceled that still consume resources. When workers are lost, grant execution only up to actual remaining capacity; a cap of 20 does not mean 20 tasks must always run.

Multiple API keys, multiple replicas, or replica restarts must not raise the cap. If shared budgets cannot be verified, stop granting new execution rights for this task class and emit an operational event.

### RL-003 — Bounded queues

When unable to run immediately, enqueue only if space remains per tenant and cluster-wide:

- At most 20 pending tasks per tenant; at most 200 pending tasks cluster-wide.
- Each message is at most 10 KiB, containing references and validated parameters; do not embed large data files.
- Maximum wait time is 30 seconds from system acceptance confirmation.
- Expired tasks must transition to a terminal state. Workers must not execute expired messages even if still present in the broker.

If the queue is full, reject immediately per the error contract. Return `202` only after the task is genuinely persisted to a durable intake store per service contract.

Capacity checks and task persistence must be coordinated so concurrent producers racing for the last slot cannot exceed the cap. Scheduling must prevent one tenant from monopolizing dispatch turns while still honoring resource limits.

### RL-004 — Time, memory, and cancellation

Each task has at most 120 seconds of execution time from starting execution. Total duration from acceptance to business processing completion must not exceed 150 seconds, including up to 30 seconds of waiting.

Deadlines propagate down to sub-operations. Database queries have an individual timeout of at most 15 seconds and must not exceed the task's remaining time.

The isolated execution sandbox for a task has a 128 MiB memory limit under the published accounting method, including off-heap memory and child processes belonging to the task. If the platform only enforces per-process limits, isolate accordingly or explicitly state the task-group budget; do not call a process-wide limit an individual per-job limit.

When the deadline expires, memory is exceeded, or cancellation is received:

1. Stop spawning new work and send cancellation signals within two seconds.
2. Stop remaining execution and reclaim connections, buffers, and execution grants within five seconds of the cancellation event, including terminating the sandbox if necessary.
3. Roll back incomplete transactions; leave no orphaned child processes running.
4. Record the appropriate terminal state, preventing publication of incomplete files.

The post-deadline reclamation window is for cleanup, not continued business processing. Only decrement running counters when the corresponding work has genuinely stopped.

### RL-005 — Output and storage

A report has at most 100,000 data rows and 100 MiB of output content. If generating more data would exceed either threshold, the task terminates with code `EXPORT_RESULT_TOO_LARGE`; do not publish truncated reports without notice.

Temporary storage has a hard budget of 2 GiB across the defined shared storage scope. Reserve budget before writing more, counting files in progress and files awaiting cleanup. If temporary data spans multiple nodes, add local caps and allocation rules so the total does not exceed the shared budget.

Temporary files of failed or canceled tasks must be cleaned up within ten minutes. Uncleaned files still count against the budget; cleanup failures must be monitored.

Completed outputs have a 24-hour access lifetime. After expiration, deny access; physical deletion completes within the following hour. Result storage requires a dedicated budget and must not be assumed protected by temporary-area caps.

### RL-006 — Cumulative quota, retries, and idempotency

Each tenant has at most 1,000 export task starts per UTC day. The system reserves one quota unit when accepting a new job. If the job is canceled or expires before starting, refund the reservation; once started, the unit is consumed even if the task fails.

Upon re-execution, each new start must reserve and consume a new unit. In this example, each task is retried automatically at most once, only for allowlisted transient errors and only while deadline, quota, and execution grants remain. Oversize errors, quota exhaustion, or invalid inputs must not be retried automatically.

Reservations bind to the UTC period at reservation time and reconcile against that same period. Crossing midnight must not double-charge or refund into the new period by mistake.

Idempotency keys are valid within the defined tenant, user, and operation scope. Same key and same payload within a 24-hour window must return the prior acceptance result without creating a new job or reserving new quota. Reusing a key with a different payload is rejected. The idempotency store has its own expiration and budget; new key creation must also be capped to avoid turning that store into an exhaustion point.

Task-count quotas do not guarantee monetary cost ceilings. If jobs call billable providers, add cost budgets, pre-reserve estimated costs, and reconcile. Cost alerts must be distinguished from mechanisms that actually block incurring new costs.

### RL-007 — Protecting core services and recovery

Export tasks use a separate worker pool and connection budget. Of the 120 connections allocated to the service, at least 24 are reserved exclusively for interactive APIs; other workloads must not borrow this allocation.

Illustrative acceptance conditions:

- Lock configurations, versions, and datasets in the test profile.
- Tenant A sends 200 report creation requests per second for ten minutes, using valid inputs and heavy report-generation datasets per profile.
- Other tenants send a combined 50 valid read requests per second to protected endpoints; dependencies operate normally.
- During those ten minutes, at least 99% of valid read requests complete successfully; p95 latency of successful read requests does not exceed 500 ms.
- After stopping abusive load, the export queue returns to at most five pending tasks and active connections return to baseline plus at most 10% within two minutes. Baseline is measured over five minutes prior to the test.

Success rate is computed across all valid read requests sent during the measurement window; do not exclude requests rejected due to overload. Latency of failed requests must be recorded separately to avoid masking impact through the p95 of successful requests.

Worker-loss tests need a separate degraded-capacity profile. During worker loss, verify no grants exceed remaining capacity, no duplicate work is accepted, and authorization checks are not relaxed to reduce processing cost.

## 8. Mapping to architecture and task lifecycle

```mermaid
flowchart TD
    A[Client] --> B[Gateway: connections and input bytes]
    B --> C[API: authn, authz, parameters]
    C --> D[Admission: quota and queue capacity]
    D -->|Budget available| E[Bounded queue with expiration]
    D -->|Budget exhausted| R[Reject per API contract]
    E --> S[Scheduler: per-user, tenant, cluster grants]
    S --> F[Worker: memory, deadline, cancel, output]
    F --> G[DB: dedicated pool, query timeout and cancel]
    F --> H[Storage: quota, retention, cleanup]
    B -.-> M[Budgeted metrics and events]
    D -.-> M
    F -.-> M
```

The gateway helps bound data before entering the application. The application checks tenant, record counts, and business complexity. Workers re-check expiration and budgets at execution time because jobs may have queued long or been redelivered.

Reserving quota and persisting jobs require transactions or recoverable protocols. If a process dies between steps, the system must reconcile reserved budgets and job states. Never refund quota while leaving the job able to start running.

Minimum lifecycle states to distinguish: accepted, pending, running, canceling, and terminal. Terminal states must indicate success, failure, expiration, or cancellation. Every state transition needs corresponding resource reservation or release rules.

When using brokers capable of redelivering messages, workers must prevent two effective executions of the same job. Business locks or fencing mechanisms must integrate with the execution-grant lifecycle; a redelivered message must not automatically count as a fresh execution grant.

## 9. Error contracts and client behavior

| Situation | Illustrative HTTP contract | Client behavior |
| --- | --- | --- |
| Request body exceeds byte threshold | `413 Content Too Large` | Reduce size or change submission method |
| Rate or quota exceeded per principal | `429 Too Many Requests` | Wait per policy and reduce frequency |
| Service temporarily out of intake capacity | `503 Service Unavailable` | Bounded retry if operation permits |
| Parameters out of specified range | `400 Bad Request` | Fix request before resending |

The meanings of `413` and `503` are described in [RFC 9110, Section 15.5.14](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14) and [Section 15.6.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4). For per-tenant exhaustion or concurrency caps, APIs must publish error mappings; do not assume all resource shortages share the same cause.

`429` is defined for sending too many requests in a given amount of time; responses may include `Retry-After`. For daily quotas, include wait times only when the reset time is deterministic. [Source: RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Example when a tenant exhausts daily quota with 60 seconds remaining until the new period:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 60
Cache-Control: no-store

{
  "code": "EXPORT_DAILY_QUOTA_EXCEEDED",
  "message": "Daily report export quota for the current period has been exceeded.",
  "requestId": "req-7d2f"
}
```

The value 60 is accurate only under the example conditions, not as a fixed wait time for all quota errors.

Clients need backoff, jitter, and finite total attempt counts. For report creation, use idempotency to avoid spawning duplicate tasks when acceptance responses are lost. Retries across multiple layers must share budgets to avoid exponential execution growth.

Responses must not leak other tenants' states, pool sizes, internal queries, or counter internals. Authentication and authorization checks remain mandatory during overload.

## 10. Budgeted logging and monitoring

To prove requirements are enforced, observe admission decisions and actual usage:

| Measurement group | Information required |
| --- | --- |
| Admission | Accepted, rejected counts, and reasons per policy group |
| Execution | Actual running, pending, expired, canceled, and retried jobs |
| Resources | Memory, CPU, connections, temporary and output bytes |
| Reclamation | Time from cancel request to actual resource release |
| Core service | Success rates and latencies of protected endpoints |
| Coordination | Counter errors, expired leases, mismatches between grants and actual jobs |

Rejection events may include timestamp, request ID, requirement ID like `RL-003`, policy version, limit type, and policy-compliant target identifier. Do not log access tokens, full payloads, or sensitive report data merely to explain rejections.

Do not use request IDs, arbitrary input strings, or millions of tenant IDs directly as metric labels. Uncontrolled label cardinality can exhaust monitoring system resources. Choose bounded aggregation dimensions; place controlled details in appropriate logs.

During floods, enforce rejection-log budgets and aggregated counting. If sampling diagnostic logs, preserve total counts and dropped-event counts. Events required for retention under audit policy need dedicated pipelines and capacity, never silently lost to general sampling.

Alerts must distinguish increased valid load, a single tenant exceeding limits, slow dependencies, and limit-mechanism failures so operators choose appropriate actions.

## 11. Testing and acceptance evidence

Checking HTTP statuses alone does not prove availability goals. Observe consumption levels, cross-tenant impact, and subsequent reclamation.

| ID | Requirement | Scenario | Outcome to prove |
| --- | --- | --- | --- |
| T-01 | RL-001 | Bytes just below, at, and above threshold; gzip expansion bomb; missing `Content-Length` | Correct boundary decisions; stop reading; bounded memory |
| T-02 | RL-001 | 1,000- and 1,001-element arrays; depth 32 and 33; negative or huge params | Matches contract; no silent data truncation |
| T-03 | RL-002 | Same tenant across multiple replicas and API keys | Actual jobs do not exceed user, tenant, cluster, or worker caps |
| T-04 | RL-003 | Full queue; multiple producers racing last slot; delivering expired messages | Count and size caps respected; expired jobs do not execute |
| T-05 | RL-004 | Slow DB; client disconnect; uncooperative or memory-exceeding job | Server-side deadline enforced; reclamation finishes on time |
| T-06 | RL-005 | Output exceeding rows or bytes; disk near full; cleanup failure | Partial files unpublished; budget respected; lingering files still accounted |
| T-07 | RL-006 | Resend key; lost response; internal retry; UTC midnight boundary | No duplicate jobs; accurate accounting of executions and periods |
| T-08 | RL-002, RL-007 | Coordinator loss, worker death, scaling replicas | No over-granting beyond budget; no duplicate execution; isolation preserved |
| T-09 | RL-007 | Tenant A generates load alongside other tenants' read load | Success rate, latency, and recovery time targets met |
| T-10 | Logging | High rejection volume; inputs containing arbitrary strings | Logs and metrics stay within budget; no data leaks; total counts remain accurate |

Contention tests must use valid identities and tenants to reach admission. If all requests are blocked at authentication, post-authentication limits remain untested.

Evidence must include environment configuration, policy version, data, injected load, resource metrics, decision logs, cancellation times, and post-test state. Reconcile actual job counts with admission counters because lifecycle bugs can cause those two numbers to diverge.

### Misleading specifications

| Incomplete specification | Consequence | How to clarify |
| --- | --- | --- |
| "Limit 100 requests" | Target, period, and burst behavior unknown | State key, window, counting rule, and exceedance behavior |
| "1 MiB per request" | Unclear if pre- or post-decompression | Specify both quantities and inspection point |
| "Two jobs per instance" while aiming for cluster-wide | Adding replicas raises the limit | State cluster-wide scope and budget coordination method |
| Only reverse-proxy timeout configured | Workers keep holding resources | Propagate deadlines, cancel, and measure reclamation |
| Unbounded queue | Increases latency and stale work | Cap item count, byte size, age, and rejection policy |
| Only container RAM limit set | One tenant can still OOM the container | Admission, workload isolation, and impact tests |
| Only autoscaling enabled | Dependencies and costs can still exceed capacity | Constrain total budget and verify under scaling |
| Refund quota on all errors | Failed tasks still consume resources without spending quota | Attach reserve, consume, and refund rules to execution states |
| Log every blocked payload | Logs fill disks and leak data | Bound logs, redact sensitive data, retain total counts |

## 12. Maintaining requirements across the development lifecycle

**Analysis:** use business flows and threat models to identify work-amplification points and shared resources. Business owners confirm limits still allow critical valid tasks to complete.

**Design:** allocate budgets across gateway, API, workers, database, and storage. Document decisions on distributed counters, cancellation mechanisms, coordinator failure behavior, and policy-change permissions. Every threshold and enforcement point needs an owning team.

**Implementation:** manage limits via versioned configurations with validity checks. Reject negative, overflowing, or unintended infinite values. When updating configurations, specify whether running jobs keep old budgets or adjust to the new policy.

**Testing:** map requirement IDs to boundary, contention, and recovery tests. When changing data shapes, scaling replicas, or adding external calls, re-evaluate related budgets.

**Operations:** monitor usage, rejections, and false-positive blocking signs. Before raising thresholds, verify capacity and impact on other tenants. Emergency exceptions require scope, expiration, and revocability; never silently become permanent policy.

A requirement set is verifiable when it connects **risk → protected resource → scoped threshold → enforcement point → exceedance behavior → reclamation and recovery evidence**. This linkage turns resource limits into an operational, acceptance-ready part of security design.
