# Resource exhaustion scenario

## 1. When legitimate functionality becomes a tool for monopolizing resources

An authenticated user who only reads data belonging to their own organization and sends no malicious payloads can still degrade the system's ability to serve others. They can repeatedly generate heavy reports, keep tasks running for a very long time, or grow queues faster than processing capacity.

This is a **resource exhaustion scenario**: a scenario in which an actor consumes or ties up resources to the point where the system can no longer meet its service objectives.

In the **Abuse Cases** chapter, it is important to describe the behavior sequence and the missing rules. Do not stop at concluding "need to prevent too many requests." One small request can trigger massive work; many inexpensive requests may not cause comparable impact.

This lesson uses a report-export service as a hypothetical example. Numbers serve analysis only and are not universal production configurations.

After this lesson, you should be able to:

- Describe the actor, resources, and abuse goal.
- Identify downstream cost amplification from a single request.
- Write invariants for admission, quotas, and concurrency.
- Distinguish rate limits, active-work limits, and usage budgets.
- Design job lifecycles, cancellation, retries, and resource reclamation.
- Test resource exhaustion scenarios with bounded load in a controlled environment.

## 2. System context and business objective

An analytics platform serves multiple tenants. Members permitted to export their tenant's reports use the API:

```http
POST /reports/exports
Content-Type: application/json

{
  "fromDate": "2026-01-01",
  "toDate": "2026-11-21",
  "includeAttachments": true,
  "format": "archive"
}
```

The initial version works as follows:

1. Verify authentication and data-read permission.
2. Create a new job for every request.
3. Enqueue the job without clear business limits.
4. A worker queries data, downloads attachments, and builds an archive.
5. Save the result and notify the requester.

The system has four report-processing workers. Tenants share this capacity.

The legitimate goal is to help users retrieve permitted reports within the volume and cost allowed by their service tier/policy. Permission to read a dataset does not automatically equate to permission to demand unbounded processing over that dataset.

### 2.1. Abuse case profile

| Component | Description |
| --- | --- |
| Actor | Valid member or a party controlling multiple accounts. |
| Initial permission | Allowed to request report exports within their tenant. |
| Abuse goal | Monopolize shared capacity, slow down other tenants, or generate out-of-policy processing costs. |
| Resources | CPU, RAM, database connections, workers, queues, temp space, storage, and auxiliary service calls. |
| Entry points | Job creation API, retries, scheduled exports, report regeneration tools. |
| Exploited assumption | Every request may create a new job; valid requests are assumed acceptable in cost. |
| Impact | Increased wait times, out-of-resource errors, rising costs, unfairness across tenants. |

The actor does not need to bypass data-read authorization to achieve this goal. The flaw lies in **resource consumption** authorization, job lifecycle, and capacity sharing.

## 3. Step-by-step abuse sequence

### Step 1: Choose high-cost inputs

The user selects a very long date range, includes all attachments, and chooses a format requiring heavy processing stages.

If the server validates only date syntax and supported formats, a request of a few hundred bytes can trigger millions of database rows or large numbers of file reads.

### Step 2: Create multiple independent jobs

The user submits additional requests before earlier jobs finish. Each request receives a new job ID.

If the caller alters a comment or trivial parameter to evade caching, the system performs nearly the entire job again. A client-controlled "regenerate" option can also become a way to bypass result reuse.

### Step 3: Exploit job duration

Suppose each heavy report takes eight minutes and occupies one worker continuously. When four such jobs run concurrently, all four workers are occupied for that duration.

If heavy requests arrive steadily at three jobs per minute, while four workers finish an average of four jobs per eight minutes, completion capacity is roughly 0.5 jobs/minute. When all jobs have that cost and there is no other load, the queue tends to grow by roughly 2.5 jobs/minute after the initial phase.

A requests-per-minute threshold can still admit work far exceeding service capacity.

### Step 4: Retries multiply work instead of retrieving existing results

The client does not receive a response or sees slow status and resends. Without idempotency, retries keep creating additional jobs.

Users clicking repeatedly can be unintentional. Resource-protection invariants must hold whether the cause is network failure, repeated actions, or deliberate abuse.

### Step 5: Shift pressure to other layers

Even if worker count is bounded, the queue can continue growing. Queued jobs occupy metadata and future processing obligations. Running jobs can fill temporary disks or hold database connections too long.

Returning fast API responses because work was offloaded to a queue only shifts where load is borne. It does not prove the system controlled admitted work.

## 4. Resource surface and amplification

| Resource | How it is consumed | Limits to consider |
| --- | --- | --- |
| CPU | Compression, format conversion, aggregations. | Processing time and capacity per job/group. |
| RAM | Loading entire datasets/files into memory. | Peak memory, batch sizes, bounded streaming. |
| Database | Large scans, held connections, fan-out queries. | Query scope, timeouts, query counts, and connections. |
| Workers | Long jobs occupy slots. | Concurrent jobs system-wide and per tenant. |
| Queues | Accepting work faster than processing. | Item count, byte size, job age, and admission policy. |
| Temp/storage | Intermediate files, archives, uncleaned results. | Max bytes, retention lifecycle, and storage budget. |
| Auxiliary services | Downloading many files or calling processing APIs. | Call counts, bytes transferred, and impact budgets. |
| Notification channels | Each retry generates extra emails/events. | Per-operation effects and fan-out caps. |

A useful mental measurement:

```text
Amplification =
    downstream work triggered
    relative to accepted input/requests
```

No single ratio represents every resource. Identify bottlenecks and measure in the right units: requests, rows, bytes, CPU time, or external calls.

A job may be light on CPU yet heavy on storage. Limiting solely by "job count" fails to capture full cost.

## 5. What do conventional checks miss?

### 5.1. Authentication and data authorization

They answer who the caller is and which data they may read. You also need policies governing how much work they may request, over what window, and at what occupancy level.

### 5.2. Rate limiting

Rate limits control request volume over a time window. They help curb rapid repetition yet do not directly bound the total cost of running work.

An eight-minute job differs from a one-second job. The same requests-per-minute rate can create vastly different pressure.

### 5.3. HTTP timeouts

A client timing out does not mean the worker or database query stopped. If the client retries while old work keeps running, consumption increases further.

### 5.4. Moving to asynchronous processing

Queues decouple response time from processing time. Without admission limits and backlog caps, the system can accept obligations it cannot serve within an acceptable timeframe.

### 5.5. Adding more workers

Adding workers reduces queuing wait at one layer while increasing load on databases, memory, or external services. When admitted work is not budget-bounded, scaling capacity can also scale abused costs.

Tie work-admission rights to execution capacity instead of treating symptoms solely at whichever layer is currently full.

## 6. Define policy before choosing counters

An illustrative policy for a four-worker system:

- Each subject may have at most one unfinished job.
- Each tenant may have at most three unfinished jobs.
- Each tenant may use at most two execution slots.
- The entire system has at most four execution slots.
- The queue holds at most 20 waiting jobs.
- Each job has maximum data scope, row count, byte count, and execution duration.
- Period budgets count both consumed usage and usage reserved for admitted jobs.
- Retries of the same operation create no new jobs and do not extend occupancy beyond policy.

These numbers only concretize the lesson. Choose values based on product characteristics and measured capacity.

### 6.1. Defining "unfinished"

A job that is waiting, running, or awaiting verification of whether it has stopped still occupies capacity/admission rights.

Do not count only `RUNNING`. Counting only running jobs lets callers push unlimited jobs into the queue.

### 6.2. Subject and tenant must be server-established

Account-level quotas may fail if one person controls multiple accounts. Tenant limits aggregate load within an organization; system-wide limits protect when many tenants submit simultaneously.

If policy aims to limit a customer spanning multiple accounts or tenants, appropriate identifiers/relationships are needed. Client-declared `tenantId` headers or `quotaOwner` fields must never create new budgets.

Each limit layer addresses a different scope. Do not use an IP-based threshold as a substitute for the entire business-subject model.

## 7. Write invariants by resource type

Let:

- `A_s`: number of unfinished jobs for subject s.
- `A_t`: number of unfinished jobs for tenant t.
- `Q`: number of jobs occupying slots in the queue.
- `E`: number of execution permits currently held system-wide.
- `E_t`: number of execution permits held by tenant t.
- `B_used`, `B_reserved`: used and reserved budget within the same period/resource.

Under the illustrative policy:

```text
I1. For all s: 0 <= A_s <= 1.
I2. For all t: 0 <= A_t <= 3.
I3. 0 <= Q <= 20.
I4. 0 <= E <= 4 and for all t: E_t <= 2.
I5. B_used + B_reserved <= B_limit.
I6. One operation creates at most one business job per contract.
I7. Every permit/budget release is tied to a valid transition.
I8. Do not release an execution slot while old work can still continue
    outside defined control mechanisms.
```

Every counter must have an explicit scope: per subject, tenant, resource type, period, and environment as appropriate.

### 7.1. Cost estimates are not hard limits

An estimate saying "this report costs 100 units" is merely planning data if the actual job can consume 10,000 units.

For I5 to provide real protection, one of the following mechanisms is needed:

- Reserve budget based on an enforceable upper bound.
- Split work into chunks and continue only after reserving additional budget.
- Enforce runtime caps stopping work before exceeding permitted allocation.
- Clearly distinguish forecast, soft, and hard thresholds in policy.

When actual cost exceeds estimates, do not merely record a negative balance after completion and treat the quota as protected.

### 7.2. Budgets are not always refundable

A worker slot can be released when work truly ends. Consumed CPU or already-executed external service calls are not automatically refunded just because a job failed.

If a job pre-reserved 100 units and consumed 40, upon stopping it can convert 40 to consumed and release only the unused 60 per policy. Never erase all cost history merely because the status is `FAILED`.

Output storage also has its own lifecycle: a finished job whose file still exists continues occupying storage. Marking "pending deletion" does not mean bytes have been freed.

## 8. Admission control: decide whether to accept work before doing heavy work

Admission control is the decision of whether the system accepts responsibility for processing new work, based on permissions, limits, and capacity.

A flow should run relatively cheap checks before querying or loading large datasets:

1. Limit request size and structure.
2. Authenticate actor and validate tenant.
3. Check permission to create the report type and data scope.
4. Normalize filters and validate allowed domains.
5. Determine a policy-bounded plan.
6. Claim idempotency and reserve admission budgets.
7. Persist the job alongside intent to enqueue.
8. Only then begin heavy work.

The planning step must not run the entire report just to decide whether the report is admissible. Cheap metadata/estimates can be used, combined with runtime limits during execution.

### 8.1. Commands carry intent; limits come from the server

```java
record ExportCommand(
    LocalDate fromDate,
    LocalDate toDate,
    boolean includeAttachments,
    String format,
    String idempotencyKey
) {}
```

Clients never choose `workerPriority`, `quotaOwner`, `maxMemory`, `bypassLimit`, or allowed budget. Those decisions come from service tiers, roles, and server policy.

If the product offers an "all data" option, that option must still obey row, byte, time, and cost limits. Special values must never become quota-bypass paths.

### 8.2. Job admission sketch

```java
// Architectural illustration; abstractions require matching real guarantees.
ExportAccepted submit(Actor actor, UUID tenantId, ExportCommand command) {
    ReportScope scope = access.requireExportScope(actor, tenantId, command);
    BoundedExportPlan plan = planner.validateAndBound(scope, command);

    return transaction.required(() -> {
        IdempotencyClaim claim = idempotency.claim(
            tenantId, actor.subjectId(), "REPORT_EXPORT",
            command.idempotencyKey(), fingerprints.of(plan)
        );

        if (claim.isCompletedWithSamePayload()) {
            return claim.savedResult();
        }

        ResourcePolicy policy = policies.requireApplicable(scope, plan);
        AdmissionReservation reservation = budgets.reserveAdmission(
            actor, tenantId, plan, policy
        );

        ExportJob job = jobs.create(actor, tenantId, plan, reservation);
        outbox.appendExportRequested(job);

        ExportAccepted result = ExportAccepted.from(job);
        idempotency.complete(claim, result);
        return result;
    });
}
```

Guarantees to implement:

- Claims enforce unique keys and detect same key with differing payload.
- Permission to read cached prior results is checked per policy.
- Plan and policy version are cross-checked at the appropriate acceptance point.
- Reserving subject, tenant, queue, and cost budgets happens atomically with job creation.
- If any threshold fails, no reservations on other thresholds commit.
- Lock/update ordering across counters is consistent.
- All instances share one quota mechanism or partition budgets with a guaranteed total.

An `AtomicInteger` inside each process counts only within that process. Scaling out instances can multiply limits if the policy is truly tenant-wide or system-wide.

### 8.3. Responses must accurately reflect admission

Return "accepted for processing" only after the obligation is persisted per contract with its corresponding budget reserved. Never accept unboundedly and hope workers catch up.

Responses can indicate quota exceeded or temporary capacity exhaustion along with appropriate retry guidance. Exact HTTP codes must stay consistent with the API contract; what matters is leaving no half-committed job/budget after rejection.

An outbox ties committed jobs to enqueue intents. It does not deduplicate messages automatically; workers must recognize the same job and avoid re-running invariant-violating effects.

## 9. Job lifecycle, cancellation, and execution permits

A simplified model:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Admission budget reserved
    QUEUED --> RUNNING: Claim job and execution permit
    QUEUED --> CANCELLED: Cancelled before running
    RUNNING --> SUCCEEDED: Completed and stopped
    RUNNING --> FAILED: Failed and stopped
    RUNNING --> CANCEL_REQUESTED: Stop requested
    CANCEL_REQUESTED --> CANCELLED: Confirmed stopped
    RUNNING --> RECONCILING: Unclear if worker still running
    CANCEL_REQUESTED --> RECONCILING: Stop unconfirmed
    RECONCILING --> RUNNING: Verified safe continuation
    RECONCILING --> FAILED: Verified failed termination
    RECONCILING --> CANCELLED: Verified stopped
    RECONCILING --> SUCCEEDED: Verified completed
```

States reflect what the system knows. Never transition to a terminal state merely to free counters.

### 9.1. Transitioning from queued to running

When a worker claims a job:

- The job must still be in a valid queued state.
- Both system-wide permit and tenant permit must be available.
- Queued count decrements and execution permit count increments in the same decision.
- Actor/tenant unfinished-job budgets remain held.
- A duplicate message does not spawn a second worker for the same job.

Checking slot availability and launching outside a coordinated mechanism lets two workers observe the last slot as free simultaneously.

### 9.2. Cancel requested differs from cancelled

For running jobs, `CANCEL_REQUESTED` indicates only that stopping was requested. The execution slot remains occupied until grounds show the work has ended or is safely contained.

If counters decrement immediately when the user clicks cancel while old work keeps running, they can create new jobs while continuing consumption in the old job.

Cancelling a queued job can be done atomically before a worker claims it. Contention between cancel and claim must yield only one valid decision.

### 9.3. Expired leases do not prove CPU stopped

A worker can lose coordinator connectivity while continuing to query, compress, or call external services.

An expired lease detects a situation requiring handling. It does not by itself prove safety to re-issue the same capacity.

Fencing tokens can prevent stale workers from writing results after losing authority. Yet fencing does not stop an old process from consuming CPU/RAM. Coordinate termination/isolation mechanisms, status checks, and reconciliation before reclaiming permits per guarantee requirements.

Conversely, holding permits forever with no recovery path exhausts capacity. Reconcilers, operational escalation thresholds, and trails are needed for stuck jobs.

### 9.4. Reclaim exactly once

Terminal state transitions and permitted budget releases must be protected together.

Completion retries, repeated cancellations, or re-running cleanup workers must never:

- Decrement counters below zero.
- Add phantom slots.
- Refund costs that were genuinely consumed.
- Delete files belonging to another job.
- Wipe out consumed quota from earlier periods.

Every release must link to a specific reservation/operation and current state.

## 10. Bounding work during execution

Admission protects only what is knowable upfront. Workers must enforce dimensions arising at runtime.

| Limit dimension | Execution enforcement example |
| --- | --- |
| Data scope | Verify accepted tenant, filters, and date range. |
| Row count | Stop/branch per policy when hitting ceiling. |
| Bytes | Cap bytes read, attachments, temp files, and outputs. |
| Memory | Process in bounded batches/streams; avoid loading all into RAM. |
| Time | Meaningful job deadlines and per-step timeouts. |
| Fan-out | Cap subtasks and downstream calls. |
| Budget | Reserve additional budget before exceeding pre-reserved portion. |
| Reprocessing | Bounded retries keeping stable operation IDs and avoiding subtask multiplication. |

Streaming reduces peak memory yet does not bound total bytes or duration. Pagination is also unbounded if a worker keeps fetching the next page forever.

Deadlines must propagate and be honored across relevant steps. An API HTTP timeout does not stop queries or background workers.

When subtasks must be spawned, their combined resources must come from the job/tenant budget. Never let each subtask claim a fresh independent quota.

## 11. Fairness, backpressure, and service policy

A single shared FIFO queue lets one tenant fill the backlog ahead of others. Per-tenant limits and policy-driven schedulers reduce monopolization.

In the example:

- Each tenant has at most three unfinished jobs.
- At most two execution permits belong to the same tenant.
- Eligible items are selected according to server service policy.

If the head of the queue belongs to a tenant at its limit, provide a way to select other eligible items or organize queues appropriately. Never let one unrunnable item block all tenants behind it indefinitely.

**Backpressure** is how the system signals service limits back to work producers: slowing intake, controlled rejection, or halting new generation when capacity is lacking. It must act at admission points, not merely expand a downstream buffer.

If priorities exist, callers must not self-select high priority. Also evaluate whether standard groups suffer starvation under continuous priority traffic.

Isolating pools or budgets for heavy tasks can protect other critical functions, without eliminating the need for quotas and limits inside that pool itself.

## 12. Trails and metrics to identify impact

A resource exhaustion incident can resemble high legitimate traffic or an inefficient query. Do not conclude a malicious actor solely from one slow report.

Collect data correlating requests with cost:

```text
actor / allocation subject
tenantId
operationId, jobId, attemptId
policyVersion, planReference
admissionDecision, reasonCode
admissionReservation, executionPermit
queuedAt, startedAt, stoppedAt
rowsRead, bytesRead, bytesWritten
reservedUnits, consumedUnits, releasedUnits
finalState, cancellationState, reconciliationReference
```

Do not log report contents or tokens to get good evidence. Keep references and quantities sufficient for auditing.

### 12.1. Metrics to read together

| Group | Illustrative metrics | Question |
| --- | --- | --- |
| Admission | Accept/reject rate by reason | Are we hitting quotas, capacity, or permissions? |
| Queue | Length, total bytes, queued job age | Are obligations growing faster than service? |
| Execution | Occupied permits, runtime duration | Are slots held long or skewed by tenant? |
| Cost | CPU, peak memory, rows/bytes, call counts | Which job types amplify resources? |
| Calibration | Estimated vs. actual usage | Does admission consistently underestimate? |
| Cancel/recovery | Age of cancel-pending/reconciling states | Are permits stuck or reclaimed too early? |
| Storage | Temp space, outputs, cleanup backlog | Do finished jobs still occupy resources? |
| Fairness | Wait time and capacity share by tenant | Are eligible groups being starved? |

Low requests per minute do not prove low cost. Conversely, many duplicate requests returning the same job status may be light on business processing yet still require technical load limits at the ingress layer.

### 12.2. Abuse signals and operational bugs can look alike

Patterns worth investigating include:

- Creating many similar reports while consistently avoiding result reuse.
- Repeatedly hitting maximum limits across multiple data dimensions.
- Cancelling and recreating immediately once a new job starts running.
- Spreading work across multiple accounts within the same tenant.
- Retrying with new keys while a prior operation is still processing.
- High ratio of expensive jobs whose outputs are rarely downloaded.
- Traffic concentrated on legacy endpoints or schedules exempt from new quotas.

Individual signals alone do not prove fraud. Limit mechanisms still need to protect the system against that behavior without depending on knowing intent.

## 13. Testing abuse cases with bounded resources

In test environments, use synthetic data, workers with controllable simulated duration/cost, and explicit load ceilings. The goal is reproducing invariant violations, not causing a wide-scale outage.

### 13.1. Test matrix

| Situation | How to execute | Outcome to prove |
| --- | --- | --- |
| Oversized job | Date range, rows, or bytes exceed policy. | Rejected or branched per contract before heavy work. |
| Single subject submits multiple jobs | First job unfinished, submit with new key. | Does not exceed one-unfinished-job limit. |
| Multiple accounts in same tenant | Accounts request jobs concurrently. | Tenant total stays within shared limit. |
| Multiple API instances | Send concurrently across instances. | Limits are not multiplied by process count. |
| Two commands contend for last quota | Synchronize at budget-reservation point. | Only permitted portion commits. |
| Queue full | Fill to threshold then add another job. | Does not accept beyond limit; no half-reserved budget. |
| Retry with same key | Lose response after commit then resend. | Same job; no extra outbox, slot, or usage count. |
| Same key, different payload | Change report scope. | Conflict detected; does not silently create new work. |
| Duplicate queue message | Redeliver same job message. | No two workers execute same operation outside contract. |
| Two workers contend for last slot | Claim concurrently. | Execution permits stay within limit. |
| Cancel queued job while worker claims | Create state race. | Only one valid decision; consistent counters. |
| Cancel running job | Prevent worker from stopping immediately. | Slot remains held; no new job admitted against quota. |
| Lease expires while worker still runs | Controlled coordinator disconnect. | Does not re-issue capacity under false assumption old work stopped. |
| Repeated completion/cancellation | Retry terminal operation. | Does not release slot or budget twice. |
| Actual cost exceeds forecast | Increase generated data during run. | Reserves extra valid budget or halts at cap; no unbounded consumption. |
| Job fails after partial use | Part of budget already consumed. | Releases only unused portion per policy. |
| Output file still exists | Compute job finished. | Storage budget not falsely treated as freed. |
| Tenant A continuously submits work | Tenant B submits eligible work. | B is still considered under service policy. |
| Period rolls over mid-job | Complete/retry across period boundary. | Used/reserved ledger tied to right period; no free budget for same effect. |
| Legacy endpoint or scheduled job | Call alternative report-creation path. | Same limits or controlled exception. |

### 13.2. Observe state, not only responses

After a rejected request, verify:

- No new job outside contract.
- No downstream work message emitted.
- No leftover reserved budget/slot.
- No change to other tenants' counters.
- No large query or task started before rejection.

After a cancel request, observe whether actual work stopped and when the permit was released. A "cancellation accepted" response does not mean all resources have been freed.

### 13.3. Create deliberate contention

Use synchronization points so two requests or workers reach quota/claim contention together. Sending two rapid sequential requests may not reliably trigger the interleaving under test.

Transaction, lock, and unique-constraint guarantees must be tested at the integration level against an appropriate database. Mocking `reserve()` to always succeed or fail does not prove real counters uphold invariants.

### 13.4. Recovery testing

Simulate process stops:

1. After reserving budget but before creating job.
2. After creating job but before writing outbox.
3. After commit but before returning response.
4. After worker claim but before starting work.
5. After creating file but before writing completed status.
6. Mid-way through stopping work or cleaning up resources.

Each point requires a meaningful rollback, retry, or reconciliation path. Never recover by "resetting all counters" while real jobs are still running or real files remain.

## 14. How the same scenario unfolds after protection

Suppose tenant A has four different accounts requesting report exports simultaneously:

1. Two jobs start running if system-wide permits suffice.
2. The third job enters the queue if budget and queue capacity remain.
3. The fourth job is rejected because the tenant already has three unfinished jobs.
4. Tenant B submits a valid job and can be scheduled using remaining capacity per policy.
5. A's retry receives the existing job's status without creating a fifth job.
6. One of A's users requests cancelling a running job; the job moves to cancel-pending without immediately releasing the permit.
7. Once the worker is confirmed stopped, the system settles consumed cost, releases the permitted remainder, and admits new work per quota.

Even admitted jobs are halted if they hit row, byte, or duration ceilings. Successful admission never grants unbounded consumption rights.

If the third job waits a long time because two of A's jobs are running, that can be the expected behavior of per-tenant limits. If B still is not considered despite being eligible with available capacity, investigate the scheduler.

The desired outcome is not that every request succeeds. It is that the system serves within committed limits, rejects with basis, and prevents an actor from turning network errors or repeated actions into extra resource claims.

## 15. Practice exercise

A service allows each account up to 10 export requests per minute. There is no date-range limit. Jobs run in the background, load all results into RAM, and then compress. The queue is uncapped. When a user clicks cancel, the API immediately decrements the running counter while the worker checks for cancellation only after compression completes.

Analyze:

1. Which resources can exhaust first, and which inputs sharply increase cost?
2. Why is a 10 requests/minute limit insufficient?
3. Write invariants for subject, tenant, queue, execution permits, and budgets.
4. Identify which parts must be atomic with job creation.
5. Design idempotency when responses are lost.
6. Fix the cancellation lifecycle so slots are not re-issued while old work continues running.
7. Select limits to enforce inside workers.
8. Write one quota-contention test and one expired-lease-while-worker-continues test.

Self-assessment hints:

- Recognize that data-read permission differs from resource-consumption permission.
- Count queued jobs and unknown-state jobs within the appropriate scope.
- Do not treat offloading to a queue or HTTP timeouts as bounding work.
- Do not refund consumed cost merely because a job failed.
- Require real state evidence before reclaiming permits.
- Balance safety controls with ability to serve other tenants.

## 16. Key takeaways

Resource exhaustion scenarios often start from legitimate features with cost amplification. An actor may not need high request volume if each request spawns long-running work, large datasets, or multiple downstream tasks.

A sound defensive design connects **job-creation rights, admission, quotas, execution slots, runtime limits, and reclamation lifecycles** into a single contract. Rate limits, idempotency, transactions, and scheduling each uphold a different part of that contract.

Invariants hold value only when counters reflect real resources. Requested cancellation, expired leases, or changed statuses do not by themselves prove CPU has stopped, files have been deleted, or external side effects have not occurred.
