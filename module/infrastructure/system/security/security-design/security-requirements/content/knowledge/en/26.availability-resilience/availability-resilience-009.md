# Queue protection

## 1. Objectives of queue protection

**Queue protection** is the set of security requirements protecting queues and the entire asynchronous processing path from overload, abuse, message spoofing, or incorrect execution. Objectives include maintaining serviceability, containing cross-tenant damage, protecting data, and recovering without losing or duplicating business side effects outside policy.

Queues decouple submission rates from processing rates, yet do not make resources infinite. When work arrives faster than it finishes, the system accumulates processing debt. Receiving a request successfully at the API does not mean the work finishes on time.

Amazon's backlog article notes that queues can prolong recovery as work continues piling up during outages; results processed too late may also lose value. [Source: Avoiding insurmountable queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/).

In the **Availability and resilience** chapter, this lesson aims to turn those risks into measurable, verifiable requirements. After this lesson, learners can:

- Identify work-accumulation points and resources that must be protected.
- Specify admission control, backpressure, cross-tenant fairness, and recovery capacity.
- Define authentication, authorization, message lifecycles, retries, and poison-message handling.
- Connect requirements to architecture, metrics, and fault testing.

**Numeric thresholds below are specification examples.** When applying them, re-select values based on business needs, measured data, and dependency capacity.

## 2. Threat model for asynchronous processing

### 2.1. Running scenario

A multi-tenant platform uses queues to process large reports alongside a group of higher-priority interactive tasks. Users submit requests via API; the intake service creates jobs; workers pull jobs, read data, and generate outputs.

A tenant is an organizational boundary: one tenant has multiple users, multiple API keys, and can generate load across multiple API replicas.

Scenarios to include in the threat model:

| Scenario | Consequence to prevent |
|---|---|
| One tenant continuously sends valid requests | Other tenants starve for resources or wait too long |
| Producer loops due to bug or is compromised | Backlog, storage costs, and retry volume spike rapidly |
| Consumer or database slows down | Queues grow, workers hold connections, failures spread to other features |
| Message holds invalid data or always fails handler | One message processes repeatedly and blocks work behind it |
| Intake response or processing ack is lost | Producer resends or broker redelivers, causing duplicate execution |
| Stale messages get replayed | Business side effects happen after the request lost validity |
| Client self-declares tenant or priority | Bypasses quotas or hijacks protected capacity |
| User loses permissions while job waits | Worker still accesses data using stale permissions |
| Unbounded DLQ or logs | Incident gets shifted to another storage system rather than controlled |

A **poison message** is a message whose data or characteristics cause repeated processing failures. A **DLQ**, short for dead-letter queue, is a quarantine destination for messages that cannot continue processing per policy.

### 2.2. Sample traceability chain

| Element | Example |
|---|---|
| Risk | Tenant A fills the report queue, impacting high-priority flows |
| Security objective | Limit Tenant A's impact and protect completion of critical tasks |
| Requirement | Cap unfinished jobs per tenant and task type; reserve dedicated budget for high-priority flow |
| Design | Shared admission control, tiered queues, fair scheduler, dedicated worker pool |
| Test criteria | Inject load from Tenant A and measure intake, completion, and latency of protected flow |

Saying "use a message broker to prevent overload" is not an acceptance requirement. Specify resource caps, counting scopes, rejection conditions, and verification under component failures.

## 3. Identifying the right scope to protect

A system often has multiple waiting points beyond the broker:

```text
API buffer
    -> unpublished outbox
    -> broker: ready
    -> consumer: fetched but not yet finished
    -> scheduled retry
    -> DLQ
    -> job state and output storage
```

- **Outbox** stores the intent to emit messages alongside business state via a consistent mechanism; a publisher forwards messages afterward.
- **Ready** is work waiting to be delivered to consumers.
- **In-flight** is work delivered but not yet completed under the system's acknowledgment semantics.
- **Scheduled retry** is work scheduled to re-execute after a specified time.

If the broker has a cap yet the API dumps excess work into an unbounded outbox, storage-exhaustion risks remain. If consumers prefetch too many messages, broker queues look short while backlogs sit in worker RAM.

Two budgets must be separated:

1. **Logical job budget:** each unfinished job counts once, whether in outbox, ready, retry, or in-flight.
2. **Physical storage budget:** counts message copies, data awaiting acks, outbox entries, and auxiliary storage within published scope.

One job may briefly have multiple copies during handoff. Counting one logical job does not mean only one physical record exists. Message body size also does not equal total broker RAM or disk because of metadata, indexes, replicas, and operational overhead.

Publish state-transition and accounting rules to avoid both double-counting and dropping items. Transition a job to a terminal state only after recording success, failure, cancellation, or expiration outcomes per policy.

## 4. Choosing quantities and thresholds

### 4.1. Dimensions to specify

| Quantity | Meaning | Measurement notes |
|---|---|---|
| Intake rate | New jobs accepted per second | Requires tenant, task type, and calculation window scope |
| Unfinished job count | Total work the system remains responsible for | Includes specified waiting and active states |
| Retained bytes | Size of messages and auxiliary data | Clarify whether headers, replicas, compression, and outbox are included |
| Job age | Time since initial acceptance | Never reset age on retry or queue transfer |
| Wait time | Time before starting execution | Separate initial wait from retry wait |
| In-flight job count | Work delivered yet unfinished | Per consumer, tenant, and cluster-wide |
| Useful completion rate | Jobs completing successfully on time | Do not substitute publish success rate |
| Retry volume | Re-execution counts and load from retries | Count across all processing layers |
| DLQ backlog | Count, bytes, age, and entry rate into DLQ | DLQ needs dedicated retention and handling policies |

An alert threshold is a soft limit. Hard limits must genuinely prevent further intake or resource use per published rules. Never rely on delayed sampled metrics as the sole enforcement mechanism for hard caps.

### 4.2. Capacity and recovery time

Let `λ` be job arrival rate and `μ` be sustainable completion rate while resources and dependencies stay in budget. When `λ > μ` over an interval, backlog grows.

A simple estimate for drain time:

```text
T_drain ≈ B / (μ - λ_new), where μ > λ_new

B      = backlog jobs needing processing
λ_new  = intake rate of new jobs during recovery
μ      = sustainable processing capacity under recovery conditions
```

For example, with 1,200 remaining jobs, safe capacity of 40 jobs/second, and continued intake of 30 new jobs/second, estimated time is 120 seconds. If intake stays at 40 jobs/second or higher, this equation shows no ability to drain the backlog.

This is an approximation when jobs carry similar costs. When costs vary widely, partition into classes or use weighted work units. Never use processing speed of lightweight jobs to predict recovery for heavy jobs.

Adding consumers helps only while CPU, databases, external services, and coordinators still have capacity. When dependencies are overloaded, adding consumers can slow recovery down.

## 5. Authentication, authorization, and data protection in messages

### 5.1. Producer and consumer permissions

Each workload needs a service identity and least privilege. Producers may publish only to permitted targets; consumers may read and acknowledge only their own message groups. Permissions to alter topology, edit retention, purge queues, read DLQs, or replay must be separated from normal processing permissions.

Service authentication to the broker does not prove the message content was authorized by a user. Workers still need to check business context. Never directly trust client-supplied `tenantId`, operation type, or priority levels.

At the API, authenticate users and check permission to create jobs on requested data. At workers, re-verify tenant boundaries, resource scopes, and authorization rules at execution time.

If permissions are revoked while a job waits, policy must state whether to check current permissions or honor a time-bounded grant already issued. For sensitive data in this example, workers check current permissions; if unable to verify permissions, do not access the data.

### 5.2. Minimum envelope

Illustrative conceptual structure:

```json
{
  "schemaVersion": 1,
  "jobId": "job-74f2",
  "tenantId": "tenant-12",
  "subjectRef": "user-31",
  "operation": "REPORT_EXPORT",
  "resourceRef": "report-definition-27",
  "acceptedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2026-11-27T08:10:00Z",
  "traceId": "trace-b9c1"
}
```

Identity fields, acceptance timestamps, expirations, and task types must be established or verified by trusted services. A message body carrying these fields does not self-prove authenticity.

Accept only allowlisted schemas and operation types. Never dynamically select arbitrary execution classes, function names, or commands from message data. Resource references must be authorization-checked; never let messages supply arbitrary URLs or paths for privileged worker access.

Do not place user access tokens, passwords, or full report data in messages if controlled references suffice. Encrypt in transit and at rest per data classification; read permissions on DLQs, backups, and observability tools must align with primary queue permissions.

Signed messages also do not by themselves solve replay, authorization, or backlogs. Check expirations, identities, and budgets separately.

## 6. Admission control, backpressure, and fairness

### 6.1. Decide before accepting responsibility

Admission control should run before the system confirms job receipt. Decisions rest on per-tenant, work-class, cluster-wide, byte-count, and relevant dependency-health budgets.

Checking and reserving budgets must avoid cross-replica races. With hard caps, prevent concurrent producers from simultaneously seeing the last slot and all accepting work.

If using an outbox, budget reservation, job-state creation, and outbox writes require verifiable transactions or recovery protocols. The outbox also sits inside the budget, not an unbounded dump when the broker fails.

Confirm acceptance only after durable persistence per contract. If response is lost after recording, clients can retry with an idempotency key; the system must return the prior acceptance outcome instead of creating a new job.

### 6.2. Behavior when capacity runs out

Specifications must choose explicit behavior per business type:

| Policy | When potentially appropriate | What must be guaranteed |
|---|---|---|
| Reject new jobs | Work can retry or back off | Return clear errors; never confirm receipt then silently drop |
| Bounded wait at producer | Internal comms supporting backpressure | Deadlines and capped wait buffers |
| Coalesce updates | Business only needs latest state | Coalescing keys and rules preventing loss of mandatory events |
| Drop low-value work | Data loss permitted by contract | Criteria, counts, and visibility for affected parties |
| Route to another processing tier | Verified reserve capacity exists | Never route into an unbounded queue |

In the reporting example, policy rejects new jobs when budgets run out; never evict old accepted jobs to make room. API contracts must distinguish tenant quota exhaustion from temporary service capacity shortage, with retry guidance where appropriate.

### 6.3. Fairness is more than FIFO ordering

Global FIFO lets one tenant's jobs bury other tenants. Strict priority can cause low-priority work to starve forever.

Combine tenant quotas, work-class partitioning, turn-sharing scheduling, and concurrency caps. Priority levels must be set server-side from authorization-checked policy; clients must not self-promote.

If business logic requires per-key ordering, specify impacts of poison messages and DLQ moves. Skipping a failing message and continuing can break business ordering. The system must choose pausing that key, restoring state, or contract-defined handling rather than assuming skipping is always safe.

## 7. Protecting consumers, deduplication, and cancellation

### 7.1. Never pull the entire backlog into workers

Consumers must cap prefetched and unfinished messages. Cap both counts and actual memory across all channels or consumers of a worker.

For example, if one worker runs at most eight concurrent jobs, prefetching thousands of messages holds work too long and inflates RAM. Prefetch is a delivery-throttling tool, not a replacement for cluster-wide concurrency limits.

When dependencies slow down, reduce or pause prefetch per thresholds; never keep fetching work and holding connections indefinitely. Running jobs need deadlines and cancellation propagated down to queries, network calls, and child processes.

### 7.2. Intake confirmation differs from completion confirmation

Publisher confirmations reflect exchanges between producer and broker. Consumer acknowledgements reflect broker-side delivery and processing mechanics. Neither replaces the other; RabbitMQ documentation also distinguishes these two scopes. [Source: Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

For business requirements, define completion points: side effect committed, or state and forward intent durably stored per recovery protocol. Never acknowledge completion merely because a handler started executing.

An important scenario:

1. Worker commits business outcome.
2. Worker dies before broker receives acknowledgement.
3. Message is redelivered.
4. New worker must recognize the prior outcome and avoid repeating business side effects.

Idempotency must be enforced at the side-effect boundary, typically via stable business keys and unique constraints in state stores. One worker's in-memory cache fails across restarts or replica swaps.

Never reuse one key to collapse genuinely distinct business operations. Key scopes must include tenant and operation type; same key with different payload must be rejected or conflict-handled per policy.

### 7.3. Reclamation after cancellation or worker loss

Processing-lease expiration does not mean the old worker stopped. Combine heartbeats, execution halting, fencing, or commit-time duplicate prevention before effectively granting rights to another worker.

Canceled or expired jobs must stop producing new side effects. Connections, execution grants, and buffers count as reclaimed only when corresponding execution stopped. If a worker is uncooperative, terminate the sandbox or isolate it within specified timeouts.

## 8. Retries, message age, and DLQ

### 8.1. Retries with shared budgets

Retries must fully answer:

- Which errors retry and which terminate immediately?
- Maximum total executions, including the initial attempt?
- Wait intervals, jitter, and remaining deadline rules?
- Which budget are retried jobs charged against?
- When budgets exhaust, where do job state and data go?

Schema errors, unsupported operations, wrong tenants, or missing permissions must not auto-retry with the same content. Transient errors retry only while budget and useful time remain.

Never requeue immediately in an infinite loop. That creates CPU, network, and log storms producing zero results. Where retries exist across broker, worker, and dependency libraries, coordinate so total executions do not multiply unexpectedly.

### 8.2. Expirations must never reset

`acceptedAt` is the initial acceptance timestamp; `expiresAt` is the system-established expiration. Moving to retry, redelivering, or transferring queues must never refresh these two values.

Broker TTLs assist retention management yet do not replace worker-side business expiration checks. Retention expiry and physical deletion timing can also differ by mechanism. Workers must check expiration right before side effects and use deadlines within remaining time.

Never execute an expired request simply because the message remains on disk. If the business needs re-execution, create a newly authorized request charged anew per policy.

### 8.3. DLQ is a bounded quarantine area

DLQs need caps on message count, bytes, retention duration, read permissions, and processing ownership. Record quarantine reasons, execution counts, original age, schema, and handler version; do not duplicate all sensitive data into logs.

DLQ routing paths can also fail. Declaring a dead-letter target does not prove every failing message saved safely. RabbitMQ docs outline dead-letter routing conditions and mechanics; with any concrete broker, verify behavior on the deployed config and version. [Source: Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

If the DLQ is full or unwritable, the system must execute a chosen behavior: persist minimal failure state to a fallback durable store with reserved budget, stop new intake, or pause consumers. Never delete messages and report quarantine success without evidence.

Replaying from DLQs requires separate authorization. Verify root cause fixed, expiration, current permissions, idempotency, and remaining capacity. Replay in small rate-limited batches; never dump the whole DLQ back onto primary queues immediately post-incident.

## 9. Verifiable requirement set

In the following examples, `1 KiB = 1,024 bytes`, `1 MiB = 1,048,576 bytes`. "Cluster-wide" includes all producer, scheduler, and worker replicas belonging to the service.

### QP-001 — Message contract and identity

Each message is at most 8 KiB measured on the UTF-8 serialized envelope, including business metadata fields. Compression is disallowed in this message contract. Schemas and operations must belong to allowlists.

Tenant, subject, and task type must be verified by a trusted producer. Workers re-verify resource access permissions at runtime. Invalid messages terminate with a stable reason, never auto-retry, and never disable other handlers' processing capability.

This byte threshold excludes broker overhead; operations must allocate separate RAM and disk budgets for overhead, replicas, and management data.

### QP-002 — Job and capacity budgets

Cluster-wide holds at most 2,000 unfinished logical jobs, split into:

- Max 1,800 report jobs, max 100 unfinished report jobs per tenant.
- Max 200 high-priority jobs, max 20 jobs per tenant in this class.

The report class must not draw from the 200-job high-priority allocation. Jobs in outbox, ready, retry, and in-flight all count toward their class until reaching a durable terminal state.

Total physical envelope bytes on active processing paths must not exceed 20 MiB: max 18 MiB for reports and 2 MiB for high-priority. Count temporary copies across outbox, broker, and retries per published accounting rules. Hitting either count or byte ceiling first stops further intake in that class.

Scaling replicas must not raise these ceilings. Budget grants must align with hard limits; if the budget granter is unavailable, admit no new jobs without a valid pre-allocated budget slice.

### QP-003 — Durable intake and overload

Return acceptance success only after job state and message or outbox are durably persisted per design.

When capacity exists yet the intake protocol cannot complete within one second, the API returns an error and provides lookup or retry mechanics via idempotency keys. A timeout error response must never be treated as definitely no job created.

When budgets exhaust, reject new jobs within at most one second in the acceptance environment. Never evict old accepted jobs to make room. Never divert rejected work into unbounded buffers.

### QP-004 — Age, deadlines, and retries

Each job has a maximum 10-minute lifetime from initial acceptance. Report jobs not started after 60 seconds must transition to expired per contract and reflect via the status API; never leave waiting indefinitely.

Each execution attempt runs at most 30 seconds and never past `expiresAt`. At most three total executions: initial attempt plus two retries. Base wait intervals are one second and four seconds; add zero to one second jitter to each interval. Retry only on permitted errors and while sufficient deadline remains per policy.

Execution counts reside in trustworthy state rather than relying solely on producer-modifiable fields. Expiration, exhausted attempts, or cancellation generates no further retries.

Workers must stop work and reclaim connections, buffers, and execution grants within five seconds of cancellation or deadline expiration; this interval is strictly for cleanup, not continued business processing.

### QP-005 — Isolation and concurrency

The report pool executes at most 40 jobs concurrently cluster-wide and at most two report jobs per tenant. The high-priority pool runs at most 20 concurrent jobs; reports must not borrow this pool.

Consumer prefetch budgets must be capped per worker across all channels of that worker. Total prefetch limits must not cause breaching job budgets, memory, or concurrency caps. Before scaling workers up, confirm dependency budgets remain intact.

In a test with fixed configurations and datasets, Tenant A submits 200 report jobs per second for ten minutes; other tenants submit 10 valid high-priority jobs per second total. At least 99% of high-priority jobs sent during the measurement window must be accepted and complete successfully within five seconds of submission. Overload-rejected jobs count as failures for this target.

### QP-006 — Duplicates and commits

When acknowledgement is lost post-commit and the message redelivers, the system must not create extra business side effects for the same idempotency key.

Deduplication state must be durable, scoped by tenant and operation; retention must cover any interval where policy still allows redelivery or replay. If cleaning deduplication state earlier, execution paths must reject stale messages instead of re-executing.

For dependency calls lacking idempotency support, establish reconciliation measures or unknown-state handling workflows. Never claim exactly-once side effects based solely on broker delivery guarantees.

### QP-007 — Quarantine and replay

The DLQ holds at most 500 messages and 4 MiB of envelopes within defined scope; retention is at most seven days. Retention-expired messages follow data and incident-evidence policies, never automatically routing back to primary queues.

Minimal job failure state must be durably persisted before removing messages from active processing. If both DLQ and required state fail to write, pause intake and new processing for the affected class per runbook; never create tight requeue loops.

Replays require dedicated permissions and auditing. Replay rate is capped at five jobs per second while obeying class and tenant budgets. Preserve original timestamps; expired jobs must not replay to create side effects. If a new request is needed, authorize and create a fresh job with audit links back to the old job.

### QP-008 — Observability and recovery

Emit alerts within 60 seconds when a class's job or byte budget hits 80%, or when unstarted report job age exceeds 30 seconds. These are alert thresholds, not replacements for hard limits.

In QP-005's load profile, once abusive load stops, unfinished report backlog must drop below 20 jobs within two minutes without causing spikes exceeding dependency budgets. Expired jobs must not count as successful completions; recovery reports must distinguish finished, canceled, and expired.

Capacity under worker or broker node loss must be measured in a dedicated profile. When capacity degrades, reduce intake and execution grants accordingly; never keep old rates by skipping security checks or raising unverified resource caps.

## 10. Reference architecture and intake logic

```mermaid
flowchart TD
    A[Client] --> B[API: authn, authz, schema]
    B --> C[Admission: tenant, work class, jobs and bytes]
    C -->|No budget left| X[Reject with reason]
    C -->|Budget reserved| O[Durable job state and outbox]
    O --> P[Publisher with confirms and reconciliation]
    P --> Q[Tiered, bounded queue]
    Q --> S[Fair scheduler and execution grants]
    S --> W[Worker: current authz, deadline, idempotency]
    W --> D[Budgeted dependencies]
    W -->|Success| K[Commit outcome then ack]
    W -->|Transient error within expiry| R[Bounded retry, keep original age]
    R --> Q
    W -->|Terminal error| L[Failure state and bounded DLQ]
    B -.-> M[Metrics, audit, alerts]
    Q -.-> M
    W -.-> M
```

Conceptual logic at the intake point:

```text
authenticate_and_authorize(request)
validate_schema_and_serialized_size(request)

if idempotency_key_has_matching_job():
    return previous_acceptance
if idempotency_key_conflicts():
    return conflict

begin_consistent_admission()
    reserve_job_and_byte_budgets(tenant, server_selected_class)
    create_job_with_original_times()
    persist_outbox_and_idempotency_record()
commit_consistent_admission()

return accepted(job_id)
```

This describes invariants to uphold, not directly deployable code. If quota, job store, and outbox do not share a transaction, the design must describe compensation protocols, reconciliation, and avoiding budget reuse while jobs can still run.

Monitor unpublished outbox items too. When the broker fails, publishers back off boundedly; admission stops when outbox or class budgets are hit. When the broker recovers, ramp forwarding according to downstream capacity rather than flushing all work at once.

## 11. Logging, testing, and evidence

### 11.1. Lifecycle observability

Require metrics for intake and rejection rates; jobs per state; oldest job age per published definition; held bytes; in-flight jobs; retry counts; DLQ entry rates; publish, commit, and ack failures; and useful completion times.

Do not monitor only ready counts. A short ready queue can coexist with many hung in-flight jobs or scheduled retries. Completion targets must measure from initial submission or acceptance, not from the last retry.

Operational events should include job ID, requirement ID like `QP-004`, task type, rejection or termination reason, policy version, and trace ID. Never log tokens, sensitive payloads, or report contents. DLQs are also subject to data classification and retention policies.

Never put job IDs or arbitrary input values into metric labels. With many tenants, use bounded-dimension aggregated metrics and access-controlled logs for detailed investigation. Rejection logs need budgets and total counts; diagnostic log sampling must never silently drop mandatory audits.

### 11.2. Acceptance matrix

| Test | Requirement | Scenario | Required evidence |
|---|---|---|---|
| T-01 | QP-001 | Messages just below, at, and above 8 KiB; unknown schema; spoofed tenant | Rejected properly pre-effect; zero retries on data errors |
| T-02 | QP-002 | Multiple producers racing last slot across replicas | Jobs and bytes stay within hard caps; zero budget leaks |
| T-03 | QP-002, QP-003 | Broker down while API still takes load | Bounded outbox; intake stops properly; zero hidden unbounded buffers |
| T-04 | QP-003, QP-006 | Response lost after job persisted; retry with same key | One logical job, charged once; returns prior acceptance outcome |
| T-05 | QP-004 | Slow worker; job expires mid-retry; moves between queues | Original age preserved; expired work never runs; timely cleanup |
| T-06 | QP-004, QP-007 | Poison message, permission error, and transient error | Accurate error classification; finite executions; no hot requeue loops |
| T-07 | QP-005 | Tenant A generates load alongside high-priority load | Useful completion target met; pool and dependency budgets intact |
| T-08 | QP-006 | Worker crashes post-commit pre-ack | Redelivery causes zero duplicate side effects; consistent state |
| T-09 | QP-001 | Permissions revoked while job queued; resource permission changes | Worker never accesses data past current permissions |
| T-10 | QP-007 | DLQ full or unavailable; bulk replay | No silent drops; backpressure effective; replay authorized and rate-capped |
| T-11 | QP-005, QP-008 | Worker loss; replica scaling; broker recovery | Caps do not grow with replicas; recovery avoids overloading downstream |
| T-12 | QP-008 | Stop abusive load and observe until steady state | Distinguishes succeeded, failed, expired jobs; recovery targets met |

Tests must use valid identities to reach the exact control points. If all requests stop at authentication, post-auth queue limits remain unverified.

Record configurations, versions, topology, data, load, fault-injection times, job states, resource measurements, and reconciliation results. Inspect post-recovery state, not just under-load state: stuck jobs, unreturned quotas, or orphaned child processes can surface late.

## 12. Common pitfalls and maintaining requirements

| Pitfall | Consequence | What must be added |
|---|---|---|
| Capping only the ready queue | Outbox or in-flight keeps swelling | Inventory entire path and cross-state budgets |
| Counting only message counts | A few huge messages exhaust RAM or disk | Byte caps and per-message size limits |
| Acking immediately upon receipt | Worker crashes lose unfinished work | Durable completion points and deduplication mechanisms |
| Treating publisher confirms as business completion | Reports success before workers process | Job states and useful completion metrics |
| Requeuing all errors | Poison messages consume infinite resources | Error classification, retry caps, bounded DLQs |
| Resetting TTL on retry | Old work lives forever | Immutable original expiration checked at workers |
| All tenants share un-capped FIFO | One tenant monopolizes backlog and turns | Tenant quotas, class tiers, and fair scheduling |
| Adding consumers while DB overloads | Spreads outages and slows recovery | Dependency budgets, backpressure, controlled ramp-up |
| Trusting tenant or priority in body | Crosses data boundaries or hijacks priority capacity | Trusted identity and authorization checks |
| Replaying entire DLQ | Creates waves of old errors and side effects | Replay permissions, expiration checks, idempotency, bounded rate |

During analysis, use business flows and threat models to locate load-amplification points, tenant boundaries, and work losing value after a wait duration.

During design, allocate budgets and document invariants across intake, queue moves, running, retries, and completion. Business owners confirm expiration, coalescing, drop, or re-execution policies; platform teams verify broker mechanics actually satisfy requirements.

During implementation, manage configs with versioning and dedicated change permissions. Never let ordinary producers alter topology, set privileged priorities, or delete audits. Define clearly how new policies apply to pending and running jobs.

During testing and operations, tie every requirement to boundary, contention, fault-injection, and recovery tests. When changing schemas, job types, replica counts, or dependencies, re-evaluate budgets and alert thresholds.

A complete queue protection requirement must link **risk → work and data scope → budgets → intake decision → authorized and time-bounded execution → reconcilable completion → recovery evidence**. Through that linkage, queues become resilience mechanisms with clear bounds and verifiable acceptance.
