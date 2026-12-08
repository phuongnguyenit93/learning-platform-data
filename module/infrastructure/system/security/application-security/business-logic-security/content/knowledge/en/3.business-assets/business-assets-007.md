# Operational Capacity and Quotas

A user does not need unauthorized access or malformed input to cause harm. They can repeatedly generate huge reports, book slots and leave them unused, flood requests requiring human review, or keep hundreds of tasks in a pending state. Each request may be valid individually, yet their aggregate impact exhausts resources, inflates costs, or consumes capacity other users need.

In the **Business Assets** chapter, **operational capacity** is treated as a business asset: the ability to execute work over a time period using finite resources. A **quota** is an allowance specifying who may use how much of a resource or entitlement, within what scope and duration.

This lesson focuses on protecting that asset from logic abuse: choosing the right measurement units, identifying the quota-bearing subject, atomic reservations, concurrency handling, retries, cancellations, and expiration. The running example is a multi-tenant export file generation service.

## 1. How Operational Capacity Carries Business Value

Operational capacity can be technical resources, human labor, or the throughput of a workflow:

| Capacity Type | Examples | Harm When Exhausted |
| --- | --- | --- |
| Compute processing | Report-generation workers, document conversion, data analysis | Other users wait; costs rise |
| Data access | Database connections, heavy queries, file store read throughput | Critical transactions slow down or starve |
| Queues | Unfinished job count, message backlog volume | Backlog grows and new work cannot be admitted |
| Paid integrations | Sending SMS, identity verification, partner API calls | Bills spike or contract limits exhaust |
| Human processing | Application approvals, support, manual reviews | Staff overloaded; turnaround times degrade |
| Reserved capacity | Appointments, service shifts, consultation slots | Others cannot book even though slots go unused |

Quotas can stem from multiple goals: fair allocation, availability protection, cost containment, service-tier enforcement, or risk mitigation. These goals overlap but are not identical.

For example, a plan allowing an organization 100 reports per month does not mean that organization may run all 100 simultaneously. Conversely, capping concurrency at two reports can still produce tens of thousands of sequential reports in a month.

Capacity dedicated to sensitive workflows must also be guarded by business meaning. An organization repeatedly submitting and withdrawing applications can trigger heavy manual review work even if finalized applications remain few.

## 2. Distinguishing Quota, Rate Limit, Concurrency Limit, and Budget

These mechanisms measure different dimensions of resource consumption.

| Mechanism | Primary Question | Example |
| --- | --- | --- |
| Periodic quota | Over a period, how much total may the subject consume? | Up to 20 admitted jobs per UTC day |
| Rate limit | Over a short window, how fast may requests or starts arrive? | Accept no more than N requests per time window |
| Concurrency limit | At a single instant, how many tasks are actively running? | At most two executing workers per organization |
| In-flight work limit | How many tasks are pending or running? | At most three unfinished jobs per organization |
| Per-operation limit | How large may one task be? | At most 100,000 rows per export |
| Work-unit budget | What is the total work volume consumed or reserved? | Up to 500,000 processing units for a batch of jobs |
| Timeout or deadline | How long may a task hold resources? | Stop or transition handling when exceeding defined duration |
| Queue limit | How many waiting tasks may the system hold? | Prevent unbounded backlog growth |

Rate limits do not replace quotas. A user sending requests slowly and steadily can still exhaust a budget. Quotas do not replace concurrency limits: a single oversized run can monopolize resources immediately.

Concurrency limits alone also do not guarantee fairness. If one organization always grabs newly freed slots, other organizations can still starve. Scheduling and shared-capacity partitioning must match service objectives.

Limits often need to coordinate across multiple dimensions:

```text
A request is admitted when:
  subject is authorized for the function and data
  and operation is within size limits
  and sufficient quota or budget remains
  and capacity to accept new work remains.

A job starts running when:
  job remains valid
  and an organization run slot is free
  and a system-wide run slot is free.
```

## 3. Running Example: Multi-Tenant Export Service

Suppose a platform lets users export orders to files. Each job goes through queuing, querying data, building output, and saving a downloadable file.

Illustrative policy:

- Each organization may admit up to 20 jobs per UTC day. An admitted job counts once even if execution later fails; retries of the same operation do not consume another admission.
- Each organization may have at most three unfinished jobs, counting `QUEUED`, `RUNNING`, and `CANCEL_REQUESTED`.
- Each organization may have at most two running jobs; the whole system has at most eight running jobs.
- Each export is capped at 100,000 rows per functional contract.
- Jobs admitted on the same day share a budget of 500,000 conventional processing units for that organization.

In the example, one processing unit is one source row fed through export generation. This is a chosen logical metric, not a complete measure of CPU, memory, or database rows scanned. Query limits, file size caps, timeouts, and corresponding technical resource guards are still required.

The batch budget binds to the **job admission date**, not total work executed per calendar day. A job admitted before midnight continues drawing from its assigned bucket when running past midnight.

If the product wants to cap work actually occurring on each calendar day, units must be allocated and metered per execution period, even as a job crosses midnight. These two contracts differ and must not be loosely lumped together as “daily quota”.

The numbers above illustrate policy phrasing. Real operational numbers must be chosen according to system capacity, service tiers, and product goals.

## 4. Choosing the Right Quota-Bearing Subject and Scope

A quota makes sense when **who**, **which resource**, **which unit**, **which period**, and **under what policy** are defined.

Think of a periodic counter key as:

```text
quota key = organization + resource type + calculation period
```

Depending on the domain, user, project, plan, or operation type may also appear. However, slicing scope too narrowly in the wrong dimension can open quota-bypass paths.

### 4.1. The Request Sender Is Not Always the Quota-Bearing Subject

If entitlements belong to an organization, scoping quotas solely per user lets an organization create extra accounts to stack allowances unexpectedly. Scoping solely by IP mistakenly bundles people behind one network while missing a user rotating networks.

A design may simultaneously enforce per-account, per-organization, and system-wide limits. Each layer protects a distinct goal; do not treat one layer as a complete substitute for the others.

`tenantId` and service tier must come from server-verified context. Clients must never switch quota-bearing organizations, claim a higher plan, or pick an unused bucket.

### 4.2. Scope Must Cover Equivalent Execution Paths

If the same capability is reachable via API, UI, batch jobs, and integrations, all paths must apply matching quota policies. One legacy endpoint omitting quota checks can nullify limits on the new endpoint.

Splitting one large command into many small commands must not evade business-defined totals. Conversely, a batch API must not cost one cheap unit if it performs thousands of work units that single API calls pay for.

Quotas for internal tasks must also be defined. Maintenance tasks may use dedicated capacity, yet an “internal” label does not justify exempting user-triggered work from all limits.

### 4.3. Do Not Let Resources Be Consumed Before the Control Boundary

If the system runs an expensive query to estimate cost before checking quotas, users can burn resources even when requests are ultimately rejected.

Perform cheap checks early: authentication, functional permissions, parameter sizes, and admission limits. Subsequent estimation also needs resource caps or appropriate calculation methods. A `COUNT(*)` over huge datasets is not automatically cheap.

## 5. Writing Business Invariants for Capacity and Quotas

| Code | Invariant in Example | Possible Violation |
| --- | --- | --- |
| Q1 | Subject draws only from quotas of organizations it is authorized to represent | Swapping `tenantId` to charge another organization's budget |
| Q2 | Admitted jobs in a bucket never exceed the bucket's limit | Two requests both read one slot left and both get admitted |
| Q3 | Total consumed plus reserved units never exceed effective contract budget | Multiple jobs granted based on the same remaining budget slice |
| Q4 | Unfinished job count spans calendar boundaries and stays within limit | Past midnight, counter resets to 0 while old jobs still run |
| Q5 | Retries of the same operation create no extra jobs or double reservations | Lost response followed by retry consumes two slots |
| Q6 | Only capacity and reservations genuinely recoverable are released | Submitting cancel immediately frees slot while worker still runs |
| Q7 | Execution never exceeds granted limits without additional checks | Worker processes beyond estimate and only records overage afterward |
| Q8 | Every execution path uses the same policy source and compatible counter protocol | Admin API or background job bypasses controls |
| Q9 | Changing or waiving quotas requires authorized subjects and audit trails | Client sends `priority=admin` to bypass limits |

In these invariants, “unfinished job”, “running”, and “consumed” require consistent definitions. If different services interpret them differently, individual counters may look healthy while system totals fail.

A quota limiting service invocation counts does not prevent unauthorized object access. A user with remaining budget must still hold permission to read the orders included in the export.

## 6. Measuring Cost: Counting Requests Is Not Always Enough

A request exporting 10 rows and one exporting 100,000 rows can differ dramatically in duration, data volume, and cost. Counting requests alone lets users pick the heaviest operations on every turn.

Multiple metrics can be chosen:

| Metric | Suitable When | Caveat |
| --- | --- | --- |
| Admitted job count | Entitlements are sold per run | Single runs still need size caps |
| Rows or documents processed | Work units are reasonably clear | Small output does not imply cheap queries or inputs |
| Bytes read, written, or exported | Cost tracks data volume | Compression and transforms consume varying CPU |
| Execution duration | Controlling resource hold time | Must define whether wait time is counted |
| External provider calls | Downstream charges per call | Technical retries can still incur charges |
| Business weights | Different task types carry different costs | Weights must be server-selected and policy-versioned |
| Cases requiring review | Human capacity is the bottleneck | One case can vary widely in complexity |

No single metric captures every cost accurately. Combine logical quotas for plan entitlements, budgets for variable costs, and technical limits for memory, duration, and storage.

Client-sent cost estimates are untrusted data. The server must compute or reconcile them from authoritative sources. If weights depend on operation type, renaming the operation type in payloads must not lower quota charges.

Using integers with well-defined units avoids rounding errors in counters. Types must be wide enough; validate against negative values, overflows, and out-of-range inputs. `units=-100` must never become a way to increase remaining budget.

## 7. Reserving Budget Before Doing Work

If usage is added only after job completion, multiple jobs can launch against the same remaining budget slice. Reservations represent commitments already granted but not yet settled.

Let:

- `L` be the bucket's budget limit.
- `C` be units already consumed under the metering contract.
- `R` be total units currently reserved for jobs.
- `E` be the additional reservation needed for a job.

Granting conditions:

```text
C >= 0
R >= 0
C + R <= L

Grantable budget = L - C - R.
Reserve E only when E > 0 and E <= L - C - R.
```

For example, if `L = 500,000`, `C = 300,000`, and `R = 150,000`, only 50,000 units remain grantable. Two jobs each requesting 40,000 units cannot both be granted without a valid budget change decision.

### 7.1. Converting Reservations to Consumption

When a job consumes 10,000 units out of its granted reservation:

```text
C := C + 10,000
R := R - 10,000
```

Total `C + R` does not increase during this transition. Track per-job reservations and usage so one job cannot deduct from another job's commitment or settle twice.

Upon completion, unused reservation portions can be released. Consumed portions remain charged per policy. A failed job does not mean already-spent resources return as if it never ran.

### 7.2. Estimates Are Not Hard Caps

If you estimate `E = 10,000` while actual work needs 80,000 units, the initial reservation alone does not guarantee safety. Choose among contract-aligned options:

- Pre-reserve the maximum allowed for the job, then return the unused portion.
- Allocate in bounded batches and request more before processing the next batch.
- Stop, truncate, or escalate for approval when budget runs out.
- Allow controlled overages if the product genuinely offers that, with explicit caps and permissions.

Detecting usage only after side effects occurred mainly measures and alerts on overages; it does not provide a hard guarantee against exceeding limits.

For interruptible work, define how usage is recorded when workers fail. A conservative choice bills consumption upon starting a granted batch, refunding only with reliable evidence that the slice went unused. That unit must be accurately described as billed or recorded work under this rule, without claiming it is always an exact physical measurement.

### 7.3. Retries Can Still Consume Real Resources

Idempotency stops creating two logical jobs, yet a retrying worker still burns CPU, queries, or provider calls. Policies must separate customer entitlements from real operational costs.

Internal retries might not cost the customer another export allowance, yet still require retry budgets and limits to protect infrastructure. Never treat “same job” as an excuse for unbounded execution loops.

## 8. Putting Checks and Updates in the Same Atomic Mechanism

Independent read-then-write has a race flaw:

```text
T1 reads: one admission remaining.
T2 reads: one admission remaining.
T1 creates job and increments counter.
T2 creates job and increments counter.
Result: two jobs admitted into one remaining slot.
```

A formula-correct `if (used < limit)` check still fails under concurrent requests.

### 8.1. Conditional Update Illustration

In the example, unfinished jobs reside on an organization capacity record, independent of the daily bucket:

```sql
UPDATE tenant_capacity
SET inflight_jobs = inflight_jobs + 1
WHERE tenant_id = :trustedTenantId
  AND inflight_jobs < inflight_limit;
```

Budget and admissions live in the identified bucket:

```sql
UPDATE quota_bucket
SET admitted_jobs = admitted_jobs + 1,
    reserved_units = reserved_units + :requestedUnits
WHERE tenant_id = :trustedTenantId
  AND bucket_key = :serverSelectedBucket
  AND admitted_jobs < admitted_limit
  AND :requestedUnits > 0
  AND :requestedUnits <= limit_units - consumed_units - reserved_units;
```

Check affected row counts. Zero updated rows may mean exhausted capacity or uninitialized bucket data; the application must handle the exact cause and not proceed to create the job.

These updates assume valid counters, wide enough numeric types, and appropriate database concurrency semantics. Add non-negativity constraints, scope-unique keys, and appropriate consistency guards.

Bucket initialization must be server-performed with a unique key per organization and period. Never spawn an arbitrary new bucket for the same period whenever a request hits an exhausted quota.

### 8.2. One Transaction for the Admission Decision

An admission flow can be structured as:

```text
BEGIN
  Authenticate subject and verify permissions on data requested for export.
  Identify idempotent operation within exact scope.
  If already admitted: return existing result, do not reserve again.
  If same key with different payload: handle per conflict contract.
  Determine policy, bucket, and reservation units server-side.
  Conditionally increment inflight; roll back on failure.
  Conditionally reserve budget and increment admission; roll back on failure.
  Create job and linked reservation record.
  Write outbox message to enqueue job.
COMMIT
```

Idempotency detection must withstand concurrent key contention, e.g., via unique constraints and proper conflict handling. Reading “key absent” and then inserting concurrently still creates duplicates.

If reserving an in-flight slot succeeds while reserving budget fails, the transaction must roll back the slot reservation. Do not half-commit and hope an independent compensating step always runs.

Creating the job, reservation, and outbox in one transaction prevents admitting work without durable forwarding data. Publishers may redeliver messages; consumers still need idempotent job claiming per status and identifiers.

### 8.3. Transactions Do Not Automatically Cover All Limits

A local transaction protects only data and operations inside its boundary. If counters live in one system, jobs in another, and queueing in a third, design matching coordination and recovery protocols.

Similarly, reserving an organization budget does not enforce the system-wide eight-worker limit. Schedulers or run-slot allocators must guard relevant execution limits.

An in-memory lock within one instance is insufficient when multiple instances admit or run jobs. Decision sources must coordinate across the full deployment scope.

## 9. Job Lifecycle Dictates When Capacity Returns

Part of a state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Admit and reserve
    QUEUED --> RUNNING: Grant run slot and claim work
    QUEUED --> CANCELLED: Cancel before worker claims
    RUNNING --> SUCCEEDED: Complete and settle
    RUNNING --> FAILED: Stop execution and settle
    RUNNING --> CANCEL_REQUESTED: Request stop
    CANCEL_REQUESTED --> CANCELLED: Confirm stopped and settle
```

The diagram illustrates branches needed to analyze capacity. Real systems must also specify retries, timeouts, unknown error handling, and completion racing with cancellation requests.

### 9.1. A Cancel Request Is Not Proof Resources Are Freed

If a worker is running, the API accepting cancellation does not mean CPU, connections, or external calls have halted. Freeing slots immediately lets a new job start while the old job keeps executing.

`CANCEL_REQUESTED` should express intent to stop. Only upon confirmed termination or sufficiently strong revocation mechanisms should settlement run and release corresponding resources.

For queued jobs, cancellation must safely contend with workers claiming jobs. Conditional state transitions ensure only one side wins; a worker must not proceed normally if the job was validly canceled.

### 9.2. Return Slots or Reservations Exactly Once per State Transition

Two completion callbacks or two cleanup processes must not both decrement `inflight_jobs`. Use conditional state transitions and run settlement only when transitioning from an allowed state to a terminal state successfully.

Maintain consistency among job state, reservation records, and counters within the same transaction or protocol. Negative counters indicate bugs, not favorable states to accept more work.

The example policy does not refund daily admission counts upon failure, yet returns unfinished slots when a job truly ends and returns unused reservation slices. Those three actions are distinct.

### 9.3. Lease Expiration Does Not Always Mean the Worker Stopped

Leases help detect probable loss of worker ownership, yet an old worker may keep running after losing connectivity or stalling partially. Reassigning the slot upon TTL expiration alone risks two concurrent executions.

Depending on the resource, you may need execution instance IDs, fencing tokens checked at effect targets, worker termination mechanisms, or status confirmation before re-granting. Fencing works only if the effect-performing component genuinely rejects stale owners.

If resource release cannot be proven, represent an unknown state and recover under policy rather than zeroing out counters to make numbers look tidy.

### 9.4. Reconciliation to Detect State Skew

Reconciliation jobs can check long-stuck jobs, orphaned reservations lacking jobs, finished jobs still holding capacity, or counters mismatching reservation ledgers.

Repairing skew must coordinate with active mutations and retain audit trails. Recomputing totals at one instant and overwriting counters amid incoming requests can itself introduce another race condition.

## 10. Periods, Plan Changes, and Privileged Exceptions

### 10.1. Periods Must Be Server-Determined

Define whether UTC or a business time zone applies, and fixed windows or another mechanism. Never trust client-sent timestamps to select authoritative buckets.

Fixed windows allow a subject to exhaust quota near the end of one period and immediately spend the next period's quota. That may satisfy the contract while creating steep bursts. If capacity cannot absorb bursts, add rate limits, concurrency caps, or sliding-window controls; do not label valid usage across consecutive periods as quota bypass.

Unfinished or running job counters must not reset daily. Old jobs still consume capacity even after a new day's admission bucket opens.

### 10.2. Do Not Create Quota Reset Paths via Account or Plan Changes

Define how upgrades, downgrades, project moves, ownership transfers, or account recreations affect consumed usage.

If every plan switch spawns an empty independent counter, users can toggle plans repeatedly to regain quotas. If quotas belong to organizations, changing the acting user must not erase costs or holds of existing work.

When lowering limits below existing commitments, do not wipe usage or pretend running jobs vanished. You can honor existing commitments, block new grants until load drops, or apply clear transition policies. Reports should distinguish new thresholds from honored prior commitments.

### 10.3. Waiving or Raising Quotas Is a Sensitive Action

Fields like `priority`, `plan`, `costWeight`, or `skipQuota` must not become client-controlled switches. Exceptions for admins, support, or budget-increase approvals require object-level authorization and specific scope.

An exception may require maximum units, expiration time, target organization, approver, and reason. Reusing an expired quota increase or applying one to another organization must be blocked.

Priority lanes also need their own caps. If every request can self-declare “urgent”, reserved capacity ceases to protect critical workloads.

## 11. Logic Abuse Scenarios to Model

| Scenario | How Invariants Are Challenged | Protection Direction |
| --- | --- | --- |
| Concurrent requests near low remaining quota | Multiple requests read stale remaining counts | Conditional reserve/increment; verify write result |
| Retry after lost response | One operation spawns multiple jobs and holds | Scoped idempotency with payload binding |
| Rotate keys for the same target | Key deduplication mistaken for quota | Every new job still consumes quota; apply business rules for duplicates if needed |
| Create multiple accounts | Per-user quotas multiply organization benefits | Choose proper entitlement scope and layered limits |
| Switch endpoints or use batch | Alternative path bypasses capacity metering | Cover all equivalent execution paths |
| Hold queued jobs indefinitely | Low consumption while clogging backlog | Cap unfinished jobs, job age, and queue depth |
| Cancel and recreate continuously | Refunds quota despite resource consumption | Separate unused holds, consumed usage, and admissions |
| Underreport cost | Use client-supplied estimates to grant capacity | Server-side calculation; enforce limits on actual work |
| Fake plan or period switch | Spawns empty buckets to re-grant allowance | Trusted policy sources and continuous usage history |
| Self-label internal task | Bypasses all controls via self-declared label | Authenticate service subjects and cap internal capacity |
| Infinite internal retries | One logical job still incurs unbounded cost | Bound retry attempts, duration, and execution budget |
| Valid yet maximally heavy tasks | Request rate limits fail to reflect work cost | Cap size, work units, and technical resources |

Not every identical request is illegal duplication. A user may validly export the same data twice at two different times. The system must define logical operations and metered entitlements rather than guessing from matching payloads.

Similarly, hitting a quota does not prove malicious intent. Quotas are allocation and protection controls; abuse detection requires broader context and must preserve contracts for legitimate users.

## 12. Testing by Real Capacity Impact

A test asserting only that the API errors at zero quota is insufficient. Verify job counts, reservations, counters, execution effects, and recovery.

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| Valid admission | Quota and capacity available | One job, one admission, matching reservation |
| Periodic runs exhausted | Bucket at limit | No dangling job or reservation created |
| Unfinished capacity full | Three jobs exist under example policy | New job rejected; counters stay within limit |
| Two requests vie for last slot | Synchronize two threads racing for quota | Only permitted number of operations succeed |
| Multiple instances | Requests hit different instances | Limits hold beyond single-process memory |
| Wrong organization | Client sends another org as quota bearer | No budget consumed outside permitted scope |
| Retry same operation | Commit completes then resend | No duplicate jobs, admissions, or reservations |
| Same key, different data | Change meaningful parameters | Conflict detected; old commitment not reused for new work |
| Underestimated work | Job needs more than initial reservation | Requests more or stops before exceeding per contract |
| Failure after slot hold | Inject failure in budget reservation or job creation | Slot and same-transaction mutations roll back |
| Queue temporarily down | Outbox commits while publishing fails | Forwards upon recovery; does not spawn new jobs |
| Duplicate messages | Deliver same job to worker multiple times | Claiming and execution permissions block off-policy runs |
| Cancel while running | Worker has not confirmed stop | Does not prematurely free execution capacity or unclear commitments |
| Duplicate completion or cleanup | Two processes settle concurrently | Never decrement counters or refund holds twice |
| Cross midnight | Old job unfinished when new period opens | Correct contract bucket; active capacity not reset |
| Worker loses lease | Old worker might still emit effects | Stale owner blocked or handled per chosen recovery mechanism |
| Plan change | Upgrade, downgrade, or switch after using quota | No off-policy budget regain; existing commitments honored |
| Job fails after doing work | Consumed partial resources | Does not refund all usage as if it never ran |

Concurrency tests should create genuine contention rather than running two sequential calls. Transaction, locking, and conditional-update guarantees must be tested at integration level against the real database; mock counters rarely reproduce race conditions.

For asynchronous work, wait for explicit bounded states or observable conditions before asserting. Beyond responses, verify actual worker start counts, provider call counts, and total granted or consumed units.

Timeout and worker-crash tests must reconcile “unknown” states as well. Never let tests assume every failure means zero resources were consumed.

## 13. Monitoring and Tuning Without Losing Control

Useful operational signals include:

- Queued, running, and cancel-requested job counts per organization.
- Oldest queued job age, execution duration, and capacity release lag.
- Consumed, reserved, and remaining grantable units per bucket.
- Ratio of estimated versus recorded work.
- Rejection counts by reason: quota, capacity, authorization, or size limits.
- Retries, overdue holds, counter skew, and unverified execution effects.
- Shared capacity utilization to spot single groups monopolizing throughput.

Monitoring data should support root-cause diagnosis rather than a single “quota exceeded” label. However, client responses must never disclose usage levels or activity of other organizations.

Policy changes, exception grants, reservations, settlements, and critical recoveries require linked identifiers. Use `tenantId`, `jobId`, `operationId`, `reservationId`, bucket, and policy version to reconstruct why a unit was granted or refunded.

When optimizing performance via policy caches or distributed counters, preserve published guarantees. Approximate counters may suit alerts or soft limits; never present them as strict hard quotas if the design allows concurrency overruns.

## 14. Designing a Business-Meaningful Limit

For a feature consuming finite capacity, follow this sequence:

1. **Identify the asset:** compute resources, partner cost, queue backlog, or staff time needing protection?
2. **Choose units and subjects:** runs, rows, bytes, time, or weights; belonging to which user, organization, or project?
3. **Define periods and metering points:** admission, start, incremental consumption, or completion; boundary-crossing rules.
4. **State invariants:** maximums, capacity-occupying states, reservation conditions, and refund conditions.
5. **Cover execution paths:** APIs, batches, admin tools, background tasks, and equivalent workflows.
6. **Pick coordination mechanisms:** transactions, conditional updates, reservation ledgers, idempotency, outboxes, and execution guards.
7. **Design recovery:** retries, cancellations, timeouts, lost worker ownership, and unknown effects.
8. **Test boundaries:** last-slot contention, multiple instances, scope swapping, request replays, and double releases.

A concrete contract might read:

> Each organization may have at most three unfinished exports. Admitting a new job must simultaneously record an admission on the admission date, reserve budget, and persist a durable job. Retries of the same operation reserve no extra capacity. Cancel requests do not free slots until the job is confirmed no longer executing; already-consumed work remains billed per policy.

Protecting operational capacity requires accounting for total volume, concurrency, occupancy duration, and recoverability. Quotas truly protect assets only when units, entitlement scope, and every counter mutation obey one clear business contract.
