# Export request velocity: controlling data export request rates

## 1. Objectives and scope

**Export request velocity** is the rate at which data export requests are generated, evaluated by principal, organization, dataset, and time window. In the **Rate Limit Abuse** chapter, this serves as both a signal and a control point to protect both data and processing resources.

A report export API can be completely valid at the HTTP layer yet still be abused:

- Users repeatedly generate nearly identical reports to occupy workers.
- Compromised accounts use multiple small exports to exfiltrate data incrementally.
- One tenant generates a large workload that starves other tenants.
- Client retries create multiple jobs or unnecessarily re-download the same file.
- Users cancel and recreate jobs to bypass improper quota accounting.
- An already-generated report can still be downloaded after access permissions are revoked.

Therefore, "maximum N requests/minute" is only one layer of defense. A complete design also requires object-level authorization, data limits, state machines, transactions, idempotency, and file lifecycle controls.

After this lesson, you will be able to:

1. Distinguish API call rate from job creation rate and data egress rate.
2. Set budgets for queues, workers, scan volume, file generation volume, and downloads.
3. Accept export requests consistently under retries and concurrent contention.
4. Keep access permissions enforced at job creation time, job execution time, and file download time.
5. Test business-logic abuse scenarios in asynchronous export flows.

The thresholds and volumes in this lesson are hypothetical examples for learning, not universal default configurations.

## 2. Export is a business workflow

A data export flow typically consists of:

```text
Submit request
  -> authenticate and check exportable scope
  -> accept request, reserve budget
  -> persist job and enqueue work
  -> worker queries data, generates file
  -> publish valid artifact
  -> user requests download
  -> check current permissions
  -> stream data
  -> expire and clean up file
```

Each stage has different abuse points.

| Stage | Risk | Corresponding control |
|---|---|---|
| Request intake | Bursts, oversized payloads, parameters causing expensive work | Input bounds and rate limiting before expensive work |
| Job creation | Retries spawning multiple jobs, concurrency bypassing quota | Idempotency, transactions, unique constraints |
| Queued | One tenant filling up the queue | Backlog limits and fair scheduling |
| Execution | Many heavy queries, unexpected output growth | Concurrency, duration, and volume limits |
| Completion | Stale worker publishing wrong or duplicate file | State machine, versioning, and fencing |
| Download | File exposure, repeated downloads, exceeding current permissions | Authorization checks, expiration, and egress limits |
| Cleanup | Files retained too long, incorrect quota release | Retention policies, deletion confirmation, reconciliation |

A rate limiter on the export creation controller does not automatically protect the remaining stages.

## 3. Invariants that must hold independently of rate limits

### 3.1. Authorization and data invariants

- The job's tenant must come from the authenticated server-side context.
- The principal must be authorized to export the corresponding data type, fields, and record scope.
- The caller must not escalate scope by modifying the tenant ID, filters, or column list.
- Workers must enforce the granted scope, rather than running arbitrary queries under a broad service account privilege.
- A job belonging to tenant A must not read or publish artifacts for tenant B.
- Permission to read job metadata does not automatically grant permission to download the full file contents.

Even if users are allowed to view certain fields in the UI, they are not necessarily allowed to export every field of the underlying data table. Export permissions must be explicitly defined.

### 3.2. State and side-effect invariants

- The same request retried within the idempotency contract does not create additional logical jobs.
- A redelivered queue message does not automatically re-execute all side effects.
- Only an active valid attempt may publish a job's result.
- A cancelled job must not be transitioned to ready by a stale worker.
- A reserved budget is released or settled only once per reservation identifier.
- An artifact being ready in storage does not imply it is permitted to be downloaded under all circumstances.

These invariants require dedicated enforcement mechanisms. They cannot be replaced by an alert saying "user is creating many exports."

### 3.3. Rate limiting cannot fix authorization flaws

An endpoint that allows exporting another tenant's data remains vulnerable even if each account can only call it once per day. Even a single unauthorized export can cause severe damage.

Conversely, an authorized user can still abuse resources. Therefore, both authorization checks and usage limits are required.

## 4. Counting the right units: requests, jobs, work, and data

### 4.1. Separating metrics

| Metric | Unit and meaning |
|---|---|
| `export_requests_received` | Number of API calls, including retries and rejected requests |
| `export_jobs_created` | Number of new logical jobs durably persisted |
| `export_attempts_started` | Number of worker attempts actually started |
| `queued_jobs` | Pending work that can build up backlog |
| `executing_attempts` | Attempts actively consuming execution resources |
| `rows_scanned` | Read volume required to build the report, if measurable at the source |
| `rows_exported` | Number of records written to the output |
| `bytes_generated` | Volume generated, explicitly defined as before or after compression |
| `stored_artifact_bytes` | Volume still retained in storage |
| `bytes_transferred` | Volume actually transmitted over the download path |

Do not treat the number of completed jobs as the number of downloads, and do not treat the number of downloads as the number of people who read the data.

A single file downloaded multiple times or across overlapping byte ranges can incur significant network cost even though the logical content is a single artifact.

### 4.2. Velocity formulas

For an observation key `k`, window length `W`, and point in time `t`:

```text
new_job_velocity(k, W, t)
  = number of new logical jobs for k accepted in (t - W, t]
    / W
```

Additional velocities can be tracked:

```text
generation_velocity = bytes_generated / time
egress_velocity     = bytes_transferred / time
scan_velocity       = rows_scanned / time
```

The denominator and measurement method must be explicitly documented. A ten-minute average can mask a massive burst over ten seconds.

### 4.3. Why raw request count is not enough

Suppose each job scans 2 million rows and generates a 75 MiB file. Eight jobs produce:

```text
Scan volume  = 8 × 2,000,000 = 16,000,000 rows
File volume  = 8 × 75        = 600 MiB
```

Eight requests do not look like much, but eight heavy queries running concurrently can severely impact the transactional system.

Conversely, a client might send dozens of retries for the same export intent. If idempotency works properly, the system creates only one logical job, even though the request intake layer still bears the cost of handling those calls.

### 4.4. Compression and byte-based limits

A small compressed file can contain a large amount of data. Limiting only post-compression bytes can miss the true volume of sensitive records being exfiltrated.

Depending on the goal, measure separately:

- Number of rows and fields exported.
- Data bytes before or after format serialization.
- Artifact bytes after compression.
- Actual bytes transferred over the network.

No single metric replaces all the others.

## 5. Multi-dimensional budgets and rate-limit keys

### 5.1. Distinct budget types

| Budget | Protects | Interpretation |
|---|---|---|
| Request rate | API, authentication, metadata lookups | Every call can still be counted |
| New-job rate | Number of new export intents | Retrying the same job does not consume a new slot |
| Backlog | Queues and latency | Limits the number of waiting jobs |
| Concurrency | Workers and databases | Limits work actually executing simultaneously |
| Scan or compute | Data sources and compute resources | Accounts for query cost, not just output |
| Generation quota | Total data produced | Can be reserved upfront and settled later |
| Storage quota | Retained artifact volume | Decreases only when data is deleted per contract |
| Egress quota | Outbound download volume | Counts re-downloads and partial transfers per policy |

A rate limit is a time-windowed cap. Concurrency is the number of jobs simultaneously in an executing state. Storage quota is the amount of data currently retained. Do not label them all generically as "quota" without distinguishing their semantics.

### 5.2. Keys must come from trusted identity and scope

Possible key combinations include:

```text
tenant + principal + export_operation
tenant + dataset
tenant
service
```

For service accounts, the principal must be the identity actually authenticated and authorized by the system. Never use a client-supplied `requestedBy` field as the basis for quota accounting.

If a user can switch between multiple tenants, clearly decide whether budgets apply per tenant, per user, or both. For delegated actions, record both the actor and the represented principal according to the system's authorization model.

IP-based keys can help block raw traffic at the edge, but they do not replace tenant and principal keys for authenticated users.

### 5.3. Illustrative policy

A policy can simultaneously enforce:

- A short-term request limit per principal.
- A new-job limit per tenant over a sliding window.
- A backlog limit per tenant.
- A concurrent worker limit per tenant and across the service.
- Per-job limits on row count, execution duration, and output size.
- Generation and egress budgets over a longer period.

Passing one check does not mean bypassing the others. A tenant with remaining byte quota may still have to wait because all of its allocated workers are busy.

With a token bucket, burst capacity and refill rate must be explicitly specified. Bucket capacity does not equate to an exact limit across every sliding window of the same length.

### 5.4. Privileged access is not unlimited access

Groups authorized to perform bulk exports can have dedicated budgets, scheduled runs, or additional approval steps.

Never exempt all controls simply because a user is an administrator. A compromised admin account can cause greater damage, and admin queries still consume real resources.

## 6. Request canonicalization and idempotency binding

### 6.1. Defining what constitutes "the same request"

An export intent may consist of:

```text
dataset
format
selected_fields
filters
resolved_time_range
sort_definition
scope_reference
snapshot_or_as_of_reference
```

The server must validate and canonicalize fields according to the API contract. Use an unambiguous representation to compute the fingerprint.

Never accept a client-supplied SQL string as an execution plan. Data scope and filters must be constructed using an allowlisted query model.

For relative filters such as "last seven days," resolve and store the concrete time range or appropriate data watermark upon initial intake. Retrying the same intent must not silently turn into a report for a new time range.

An `as_of` timestamp only has snapshot semantics if the underlying data source genuinely supports consistent reads at that point. Never promise report reproducibility simply by storing a timestamp.

### 6.2. Binding the key to principal and payload

The idempotency scope can be:

```text
tenant + principal + operation + idempotency_key
```

Within this scope:

- New key and valid request: may create a new job if budget allows.
- Existing key and matching fingerprint: return the existing job reference after checking authorization.
- Existing key but different fingerprint: return a conflict error per contract.
- Expired key retention: handle according to the published contract; do not assume infinite deduplication.

Never use an idempotency key as proof of job ownership. Never share results across tenants just because two requests have identical filters.

An idempotency hit must not replay an expired signed URL or bypass current authorization checks. Its primary role is identifying the existing logical job.

### 6.3. Idempotency does not waive request cost

Even when no additional job is created, the request still requires authentication, authorization checks, and state lookup. Therefore:

- The request rate-limit layer can count every call.
- The new-job budget counts only new intent creation.
- Actual worker cost is accounted for by executed attempts.
- Download cost is accounted for on the transfer path.

If a client constantly rotates keys, those represent distinct new intents under the contract, not quota-exempt retries.

Equivalent requests may be coalesced for optimization, provided identical authorization scope and data version are guaranteed. Coalescing by a system-wide fingerprint can leak the existence or contents of another tenant's data.

## 7. Job intake with transactions and outbox

### 7.1. Goal of the intake step

When the system reports that a job has been accepted, there must be durable state covering:

- The logical job and requested data scope.
- The idempotency binding.
- The corresponding reservation or budget decision.
- The work item to be delivered to workers.

Never push to a queue first and attempt to save the job afterward, or deduct quota and lose track of which job owns the reservation.

### 7.2. Pseudocode for a single transactional store

Assume the job, idempotency binding, business budget, and outbox reside in the same database with appropriate transactional guarantees:

```text
authenticate_and_authorize_request()
apply_request_rate_limit()

BEGIN TRANSACTION

  acquire_or_insert_idempotency_binding_with_unique_constraint()

  if binding already exists:
      verify_same_fingerprint()
      load_existing_job()
      verify_current_access_to_job()
      COMMIT
      return existing_job_reference

  lock_relevant_budget_and_backlog_records_in_defined_order()

  require_new_job_budget()
  require_pending_job_capacity()
  require_estimated_resource_reservation()

  create_job_in_QUEUED_state()
  create_reservation_bound_to_job()
  attach_job_to_idempotency_binding()
  append_export_requested_to_outbox()

COMMIT

return job_reference
```

Unique constraints and conflict handling must guarantee that two concurrent requests cannot both create a job for the same key. Locking strategy and lock ordering must fit the chosen database.

If budget is insufficient, the transaction must not leave behind an orphaned job or an unowned reservation. Rejection decisions may be recorded separately if required by the design, provided retry behavior for those rejections is clearly defined.

### 7.3. Do not assume transactions span across systems

If quota lives in a separate service while jobs reside in their own database, the pseudocode above does not automatically provide cross-system atomicity.

In that case, use a protocol such as identified reservations with confirmation, controlled expiration, and reconciliation; or redraw data boundaries to enforce the required guarantees.

A timeout after a reservation call may leave it unknown whether the reservation was created. Resending the call with a new identifier can double-deduct. Query or retry using a stable identifier tied to the reservation operation itself.

### 7.4. Outbox does not make queues exactly-once

An outbox ties job persistence to event emission intent. The publisher and queue can still redeliver the same work item.

Consumers must identify the job, version, and attempt. Redelivered messages must not create extra jobs or publish unauthorized duplicate artifacts.

## 8. Worker and artifact state machine

### 8.1. Illustrative states

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: valid claim
    QUEUED --> CANCELLED: cancelled before running
    RUNNING --> READY: valid artifact published
    RUNNING --> FAILED: unrecoverable error
    RUNNING --> CANCEL_REQUESTED: stop request received
    CANCEL_REQUESTED --> CANCELLED: stop confirmed
    READY --> EXPIRED: storage or download expired
    READY --> REVOKED: publication access revoked
```

This is a minimal model. Systems with retries may add retry-wait states and attempt counters, while preserving the original logical job history.

`READY` means the artifact has been technically published as valid. Download authorization must still be checked according to policy at the time of access.

### 8.2. Atomic claiming and fencing

A worker claiming a job must transition state using a conditional operation keyed on the active version or attempt.

Example semantics:

```text
claim succeeds only if:
  job.state == QUEUED
  AND job.version == expected_version

when claim succeeds:
  state = RUNNING
  attempt_id = new_attempt
  fencing_version incremented
```

When publishing results, the worker must prove its attempt and fencing version are still active. A stale worker must not overwrite the result of a newer attempt.

Artifacts can be written to an attempt-specific staging area. Only after validation passes and the conditional state update succeeds is the artifact attached to the job as the published result.

Staging files must not have public URLs. Outputs from invalidated attempts must be cleaned up by an automated process.

### 8.3. Lease expiration does not mean work has stopped

If a worker loses connectivity, its lease may expire while the query is still running. Immediately starting a second worker can cause two attempts to consume resources concurrently.

Fencing at finalization prevents stale results from being published, but it does not automatically stop CPU, I/O, or running queries.

Therefore, you need:

- Timeouts and cancellation mechanisms at the data source where possible.
- Caps on attempt count, backoff, and retry conditions.
- Tracking of actually executing attempts, not just lease state rows.
- Budgeting that includes work done by failed or superseded attempts.
- Reconciliation when it is uncertain whether an old worker has stopped.

Never claim system-wide concurrency is strictly guaranteed solely based on a lease key with a TTL.

### 8.4. Job cancellation is a contended state transition

Cancelling a queued job can be handled inside a transaction if it is guaranteed no worker has claimed it yet.

Cancelling a running job typically needs to go through `CANCEL_REQUESTED`. Release execution resources only once the work has been confirmed stopped through an actual termination mechanism.

A race between finalization and cancellation must be resolved via state and version conditions, not by "whichever request reached the controller first."

If a job is already ready and the user wants to revoke the file, that falls under artifact revocation policy—not pretending the work never ran.

## 9. Reservation, actual metering, and budget settlement

### 9.1. Separating non-refundable quotas from resource budgets

An accepted job creation may still count toward the new-job limit even if the user later cancels it. If slots were always refunded immediately upon cancellation, a create–cancel loop could flood the system without consuming quota.

Resource budgets can follow a different settlement rule:

- Unused portion is returned once there is evidence no further consumption will occur.
- Consumed portion remains charged, even if the job fails or is cancelled.
- A reservation is released at most once.
- Confirmed file deletion reduces stored bytes; merely changing a status flag does not make physical storage disappear.

Budget units must be clearly specified. "Bytes generated" for processing cost differs from "bytes downloaded" for egress and exfiltration analysis.

### 9.2. Balance model

For a resource type within a billing/accounting period:

```text
available = limit - consumed - reserved_remaining
```

Where:

- `consumed` is the portion measured and recorded as used.
- `reserved_remaining` is the portion still held for unconsumed work.
- The two terms must not double-count the same usage under this model.

Example of a job reserving 80 MiB:

```text
At intake:
  consumed increases by 0
  reserved_remaining increases by 80 MiB

30 MiB generated:
  consumed increases by 30 MiB
  reserved_remaining decreases by 30 MiB

Completed with actual total 60 MiB:
  job consumed is 60 MiB
  release remaining 20 MiB
```

Balance transfers must be consistent and idempotent. Each update needs an identifier or checkpoint so redelivered events do not add duplicate charges.

If a failed attempt already consumed 30 MiB and another attempt runs, the spent cost does not vanish. Do not measure only the final artifact size if the budget's purpose is to protect file-generation resources.

### 9.3. Underestimation and reservation expansion

An estimate is a prediction, not a safety ceiling.

Before processing another chunk that could exceed the remaining reservation, the worker must request additional budget or stop according to policy. At the same time, enforce hard per-job limits on:

- Execution duration.
- Row count and exported data volume.
- Query cost or scan volume when measurable and controllable.
- File size.
- Attempt count.

If metering happens only after each chunk, you must know the maximum possible overshoot between checkpoints. Overly large chunks or delayed telemetry render quotas ineffective at the moment protection is needed.

Never allow unbounded execution and only report "quota exceeded" upon completion.

### 9.4. Illustrating budget math in Java

When checking integer limits, addition must not overflow and produce a false positive allowance.

Example using a single unit, such as bytes:

```java
public final class ExportBudgetMath {
    public record BudgetSnapshot(
            long limit,
            long consumed,
            long reservedRemaining) {

        public BudgetSnapshot {
            if (limit < 0 || consumed < 0 || reservedRemaining < 0) {
                throw new IllegalArgumentException("Negative budget value");
            }
        }
    }

    public static boolean canReserve(
            BudgetSnapshot budget,
            long requestedReservation) {

        if (requestedReservation < 0) {
            throw new IllegalArgumentException("Negative reservation");
        }

        if (budget.consumed() > budget.limit()) {
            return false;
        }

        long afterConsumed = budget.limit() - budget.consumed();

        if (budget.reservedRemaining() > afterConsumed) {
            return false;
        }

        long available = afterConsumed - budget.reservedRemaining();
        return requestedReservation <= available;
    }
}
```

Subtraction is performed only after ordering checks, avoiding the need to add three large values for comparison.

Example:

```text
limit              = 500 MiB
consumed           = 300 MiB
reserved_remaining = 120 MiB
available          = 80 MiB

Request 80 MiB more: can reserve
Request 81 MiB more: insufficient
```

This method uses Java 17 record syntax and is purely an arithmetic check on a snapshot. It does not provide atomicity: reading a snapshot, calling the method, and updating separately still allows two concurrent requests to spend the same balance.

Checking and updating the reservation must occur inside a transaction or equivalent atomic mechanism. When converting MiB to bytes, also validate multiplication overflow and input bounds.

A zero reservation does not exempt a job from all controls; new-job budgets, backlog limits, and other caps still apply.

## 10. Queue control and fair allocation

### 10.1. Rate limits and concurrency must work together

Limiting a number of jobs over ten minutes does not guarantee they will not all execute at the same instant.

Conversely, limiting to one worker per tenant while allowing an unbounded backlog causes wait times and metadata storage to grow unchecked.

A complete control set should answer:

- How many new jobs may each principal and tenant create?
- How many jobs may be queued?
- How many attempts may execute simultaneously?
- How long may each attempt hold resources?
- Under overload, are new jobs rejected or rescheduled according to policy?

### 10.2. Prevent one tenant from monopolizing the queue

A shared FIFO queue allows hundreds of jobs from one tenant to block every other tenant behind them.

Consider per-tenant queues or a fair-share scheduler. Large and small jobs should also be balanced so neither class starves indefinitely.

Design choices must be measured in the specific architecture. Scheduling fairly by job count is not necessarily fair by cost if one job is hundreds of times heavier than another.

### 10.3. Cost estimation can also be abused

Never trust client-reported row counts or execution times.

Estimation must rely on server-side plans, metadata, or controlled statistics. Row-counting or preview operations themselves need limits; if an estimate scans an entire table, the preview API becomes another resource-intensive endpoint.

Enforce caps on query complexity, time range, field count, export format, and other cost drivers aligned with business requirements.

## 11. Authorization at runtime and download time

### 11.1. Intake-time permission is insufficient for delayed jobs

A job may wait in a queue for a long time. Meanwhile:

- The user transfers to another department.
- Export permission is revoked.
- A set of records becomes more restricted.
- Field-level policy changes.
- The account is disabled or the tenant is suspended.

Workers must re-verify execution eligibility against established policy. For long-running jobs, checkpoint re-checks or revocation-triggered cancellation may be necessary.

Never reconstruct scope from arbitrary data in a queue message. The message should reference an authoritative job record; the worker fetches and verifies state, tenant, and scope from the job authority.

### 11.2. Choose an explicit authorization contract

Different systems may adopt different contracts: one permits historical reports under previously approved privileges; another requires active permissions throughout the entire lifecycle.

Never implicitly turn creation-time permission into permanent permission.

For designs requiring active permissions, store the scope reference and policy version, then re-verify at execution and download. A policy version is only useful if it covers all relevant changes, including record-level and field-level permissions.

If the scope is no longer compatible, the safest approach may be to reject the entire artifact and require generating a new report. An already-generated CSV will not automatically strip rows whose access was just revoked.

### 11.3. Download permission must be checked against the exact job and artifact

When a download is requested, verify:

```text
caller is still authenticated
AND is authorized to read the job within the correct tenant
AND is authorized to receive the artifact contents per policy
AND the artifact is still published and unexpired
AND the download request satisfies relevant budgets
```

An unguessable job ID does not replace object-level authorization. Permission to view a colleague's job status does not automatically grant permission to download their data.

Check permissions before issuing every download path, and define policy for long-running transfers. When permissions are revoked, the system must know the effective boundary and the amount of data already transferred or in flight; bytes already received by the recipient cannot be recalled.

### 11.4. Signed URLs do not solve everything

A signed URL is typically a time-bounded bearer capability within the signing mechanism's scope. Possessing the URL may suffice to download if the storage backend requires no further authentication.

Determine:

- Can the URL be shared with someone else?
- Can the recipient be constrained using an actually enforced mechanism?
- What is the mechanism for early revocation?
- Who meters and limits transferred bytes?
- Do URLs or query parameters containing tokens leak into logs or public browser history?

Rate limiting only the URL-issuing API does not limit repeated direct downloads from the storage backend.

If online authorization checks or rapid revocation are required by policy, the transfer path must pass through or coordinate with a component capable of enforcing them. Short-lived URLs reduce the exposure window but do not equal instant revocation.

## 12. Download velocity and repeated small exports

### 12.1. One file generation, many transfers

A 75 MiB artifact downloaded four times can generate 300 MiB of traffic if all four transfers complete. The file still occupies only about 75 MiB in storage under a single-copy storage model.

Range requests must be metered by actual bytes transferred, not just file count. Multiple overlapping ranges still incur network cost.

When reserving egress for a download, handle mid-stream disconnects and release unused portions based on reliable measurements. Balance deductions must be idempotent.

HEAD requests, status polls, and link re-issuance may not transfer file contents, yet they still require request quotas to protect the API.

### 12.2. Logical data volume differs from network bytes

Egress bytes reflect cost and transfer speed, not automatically how many distinct records were exposed.

Users may split a large range into multiple small exports. Per-file limits miss the overall extraction if cumulative controls by principal, tenant, and dataset are missing.

Signals to monitor include:

- Frequency of exporting consecutive time ranges or segments.
- Total rows and sensitive fields exported.
- Large deviations from a group's legitimate baseline behavior.
- Sequences of exports immediately following permission changes, anomalous logins, or changes to delivery settings.

These signals aid investigation; not every sequence of consecutive exports should be treated as exfiltration. Legitimate analytics workflows can also generate multiple reports.

### 12.3. Prevent equivalent flows from becoming bypasses

The same data might be extracted via CSV, PDF, paginated APIs, scheduled reports, or mobile app exports.

Identify equivalent paths so authorization and budget policies are not fragmented unintentionally. Not every flow must share the exact same counter, but differences must be justified and evaluated.

Scheduled exports require an owner, active permissions per contract, and an expiration date. A previously created schedule does not grant perpetual export rights.

## 13. Failure policies, reconciliation, and rollout

### 13.1. Do not lose control when dependencies fail

| Failure | Required defined behavior |
|---|---|
| Authorization check unavailable | Do not release data just because the auth service is failing |
| Unknown remaining budget for new job | Reject or defer per policy; do not assume unlimited budget |
| Queue temporarily unable to accept messages | Job and outbox remain durable enough to publish later |
| Worker crashes mid-run | Preserve attempt history, handle lease and consumed cost |
| Uncertain if reservation was recorded | Reconcile via stable identifier; avoid duplicate reservations |
| Artifact deletion fails | Block downloads via state while still tracking retained storage |
| Telemetry arrives late | Do not refund quota just because dashboards show no usage yet |

A technical error response does not mean no job was created or no cost was incurred. Clients should use stable keys and query status rather than blindly creating new intents.

### 13.2. Periodic reconciliation

Detect:

- Reservations without a job, or jobs missing required reservations.
- Terminal jobs with unsettled reservations.
- Orphaned staging artifacts.
- Artifacts marked deleted that still exist.
- Jobs stuck in a running state with no identifiable active attempt.
- Discrepancies between bytes measured at workers, storage, and transfer paths.

Reconciliation must rely on identity and the state machine, rather than blindly refunding all reservations past a certain age if work could still be running.

### 13.3. Versioning and canary rollout

Version rate-limit policies, cost definitions, authorization rules, and settlement logic.

When running in shadow mode, record only the candidate's hypothetical decisions; never reserve real budget twice for the same job.

During canary rollout, select stable cohorts by tenant or an appropriate unit. Monitor:

- New jobs accepted and rejected.
- Queue depth and wait times.
- Database load and actively running attempts.
- Divergence between estimates and actuals.
- Rate of legitimate users hitting limits.
- Data generated, stored, and downloaded.
- Authorization errors, revoked artifacts, and settlement errors.

Rolling back configuration does not automatically cancel running jobs, recall downloaded files, or refund spent costs. Rollback plans must specify how in-flight states are handled.

## 14. Test scenario suite

| Scenario | Expected verification outcome |
|---|---|
| Concurrent requests with same key and payload | Only one logical job, no duplicate reservations |
| Same key with different filters or format | Explicit conflict error, never returns another request's result |
| Different keys with identical payload | Applies new-job policy or controlled coalescing, never exempts quota by default |
| Retry after timeout immediately following commit | Retrieves existing job without spawning a second job |
| Multiple jobs competing for final remaining budget | Cannot overspend balance due to non-atomic check-and-update |
| Very large numeric values | No integer overflow leading to wrong budget decisions |
| Modified tenant ID in payload or URL | Cannot read another tenant's data or jobs |
| Requesting non-exportable fields | Rejected or handled per contract without expanding permissions |
| Queue redelivers the same message | No duplicate processing side effects or unauthorized publication |
| Stale worker finalizes after losing lease | Fencing blocks publication of invalidated results |
| Lease expires while query is still running | Resources are not assumed to be freed |
| Cancellation racing with worker claim | State transition produces a consistent outcome |
| Cancellation after partial file generation | Consumed cost is not refunded and staging is not published |
| Redelivered settlement event | Budget is not charged or released twice |
| Actual usage exceeds estimate | Requests additional reservation or stops before limit per policy |
| Permission revoked while job is queued | Worker does not execute using stale privileges outside contract |
| Permission changed after file is ready | Download is re-checked or artifact is revoked per policy |
| Another user possesses job ID or signed URL | Enforces object authorization model and download-path limits |
| Repeated downloads or overlapping range requests | Network bytes metered by actual transfer, not just one artifact |
| One tenant creates a large backlog | Other tenants continue to be served within design guarantees |
| File expired but deletion fails | Download blocked per policy; storage quota still reflects retained bytes |
| Quota store or auth service fails | Does not open unlimited or unauthorized export path |
| Rapid status polling | Status API is protected without creating extra jobs |
| Repeated create–cancel loops | Does not bypass overall quota or consume free resources |

Integration tests must cover the database, queue, worker, and download path matching the architecture. Mocking a limiter that always returns allow cannot verify transactions, concurrency races, or artifact authorization.

Include an end-to-end scenario: intake, retry, worker message redelivery, permission change, cancellation racing with finalization, and subsequent download attempt.

## 15. Common design mistakes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Counting only export creation requests | Misses per-job cost and repeated downloads | Separate request, job, compute, storage, and egress |
| Using output row count as the sole cost metric | Queries can scan massive data to return few rows | Track or bound source scan cost appropriately |
| Trusting tenant or requester from payload | Misassigns permissions and quotas | Derive context from authenticated identity |
| Deducting quota outside transaction without reconciliation | Lost reservations or double charges | Identify operations and maintain consistency guarantees |
| Refunding all quota on cancellation | Enables free create–cancel loops | Retain spent cost; release unused portion only with evidence |
| Treating lease expiration as stopped work | Duplicate work continues consuming resources | Fencing, actual cancellation, and attempt reconciliation |
| Checking permissions only at creation | Jobs and files outlive permissions | Re-check at usage points per contract |
| Rate limiting only the URL-issuing endpoint | Does not cap direct storage downloads | Enforce and meter egress on the actual transfer path |
| Assuming short-lived URLs revoke immediately | Data remains accessible during validity window | Design revocation mechanisms or explicitly accept the delay |
| Limiting per-file size without cumulative limits | Many small exports still extract large volume | Add long-term budgets and behavioral sequence signals |
| Using snapshot timestamps without source guarantees | Reports are not reproducible as claimed | Define and enforce a real snapshot contract |
| Logging full filters, signed URLs, or exported data | Creates secondary data leakage channels | Store minimal controlled references and metadata |

## 16. Applied exercise

You manage a multi-tenant platform that allows exporting transaction history to CSV. Users include individual users, service accounts running scheduled reports, and groups approved for bulk exports.

Propose a design by answering:

1. Which controls are invariants and which thresholds are tunable?
2. What are the counting units for request rate, new-job rate, backlog, concurrency, and egress?
3. Which keys come from trusted identity, and which involve datasets or permission scopes?
4. How does idempotency bind tenant, principal, payload, and data watermark?
5. What does job intake guarantee if the commit succeeds but the HTTP response is lost?
6. What atomic mechanism resolves two requests competing for the last remaining balance?
7. What damage can a stale worker cause if it keeps running after losing its lease, and what part does fencing solve?
8. How is the budget settled when cancelling a job that has already generated 60% of its file?
9. When permissions are revoked after job completion, what component blocks artifact download?
10. Where are direct downloads, re-downloads, and range requests metered and limited?
11. Do shadow rollouts, canaries, and rollbacks alter existing budgets or in-flight state?
12. Which metrics prove the system protects data while still serving legitimate users?

A sound design accounts for both when a job is accepted and when data leaves the system. Every decision must bind to the right principal, permission scope, valid state, and actual cost of the work.
