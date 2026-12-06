# Assessing Batch Workloads with Schedules, Deadlines, and Re-Runnability

Batch jobs typically process large data volumes on a schedule or trigger: end-of-day settlement, report aggregation, data synchronization, billing calculation, notification delivery, transaction reconciliation, or purging expired data. A job can succeed technically yet still cause an operational incident if it runs late, drops data, double-processes records, produces partial outputs, or cannot be safely re-run after failure.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, evaluating batch workloads requires examining schedules, business deadlines, dependencies, processing capacity, data correctness, and recoverability. Teams must prove a job starts on time, finishes within its allowed window, processes the exact intended data scope, supports retries/replays/backfills under clear rules, and avoids duplicate side effects. An Operational Readiness Review (ORR) must inspect evidence from representative runs, failure exercises, output reconciliation, and operational runbooks.

A batch job is more than a command invoked by a scheduler. It is a workflow with inputs, state, checkpoints, dependencies, deadlines, outputs, and accountable owners. Readiness assessments must cover that entire lifecycle, including delayed schedules, late-arriving data, mid-run failures, and overlapping executions.

## 1. Distinguishing Batches, Scheduled Jobs, and Workflows

These terms are often used interchangeably but have distinct scopes:

| Concept | Meaning | Example |
|---|---|---|
| Batch | Processing a dataset or set of tasks in groups | Calculating fees for all daily transactions |
| Scheduled job | Work triggered by time or a calendar schedule | Running at 02:00 every day |
| Event-triggered job | Work starting when a condition/event occurs | Running when a reconciliation file is uploaded |
| Workflow/DAG | Chain of steps with dependency relationships and completion criteria | Extract → validate → transform → load → reconcile |
| Backfill | Catching up on a prior time period or partition | Recomputing data for a missed day |
| Replay | Reprocessing existing events/messages | Re-handling events after a consumer bug fix |

A workflow may be both scheduled and event-triggered. A batch may span multiple jobs and partitions. During assessment, identify the operational unit: job run, workflow run, partition, batch window, or business cycle.

### Components of a Batch Workflow

- Trigger: schedule, event, API, or manual action.
- Scheduler/orchestrator: decides execution timing and order.
- Input: files, database snapshots, events, partitions, or APIs.
- Processing: compute, transform, validate, and apply business rules.
- Dependencies: databases, object storage, brokers, vendors, and identity.
- State/checkpoints: tracks progress and per-step outcomes.
- Output: records, reports, files, events, or side effects.
- Validation/reconciliation: verifies results.
- Notification: reports completion, delays, or failures.
- Recovery: retry, resume, replay, backfill, or rollback.

## 2. Defining Business Purpose and Deadlines

A schedule is not a deadline. A job scheduled at 01:00 might have a completion deadline of 05:00; a job running at 04:30 might need to finish before downstream systems open at 06:00.

For each batch, record:

- Required business outcome.
- Data period or input scope processed.
- Scheduled start or trigger condition.
- Earliest and latest start times if applicable.
- Completion deadline.
- When consumers/downstream need the output.
- Time needed for validation and sign-off.
- Consequences of late or missing data.
- Permitted workarounds.
- Business owner and technical owner.

### Distinguishing Time Milestones

| Milestone | Meaning |
|---|---|
| Scheduled time | Planned scheduler trigger time |
| Actual start | When processing actually begins |
| Input-ready time | When input data meets readiness criteria |
| Processing end | When technical processing completes |
| Validation end | When result checks complete |
| Business completion | When output is accepted by downstream/business |
| Deadline | Final time by which business outcome must be met |

Measuring only job processing duration without input wait or validation times can make a job look fast even when business outputs arrive late.

### Deadline Types

- Hard deadline: missing it breaches obligations or causes severe impact.
- Soft deadline: slight delay is acceptable within a tolerance.
- Freshness target: data must be newer than a point in time or watermark.
- Processing window: time range when the job is allowed to consume resources.
- Completion dependency: downstream runs only after output is confirmed.

Do not apply one severity across all jobs. Internal report jobs can tolerate delays better than payments, settlements, or access updates.

## 3. Building a Batch Workload Inventory

Operational capability cannot be assessed without knowing which jobs exist, what schedules run, and how they depend on one another.

The inventory should include:

- Job/workflow ID and clear name.
- Business purpose.
- Service, team, and business owner.
- Trigger and schedule/timezone.
- Input sources, partitions, and data periods.
- Expected volume and growth.
- Runtime/throughput baseline.
- Deadlines and freshness objectives.
- Upstream/downstream dependencies.
- Resource profile and concurrency.
- Retry, checkpoint, and idempotency behavior.
- Outputs and side effects.
- Alerts, dashboards, and runbooks.
- Data classification and retention.
- Criticality, RTO/RPO, or recovery expectations where applicable.
- Last review date and readiness status.

### Workload Types

- Periodic: runs by minute, hour, day, week, or month.
- Windowed: runs within a defined time window.
- Event-triggered: runs upon receiving an event or file.
- Ad hoc: runs on controlled demand.
- Backfill/reprocessing: reruns historical data.
- Continuous micro-batch: processes small batches continuously.

### Finding Unowned Jobs

Jobs can remain in schedulers without an active owner after projects end. Unowned jobs are risky because nobody validates changes, handles alerts, or authorizes replays. Every production job in the inventory needs an accountable owner and escalation path.

## 4. Designing Schedules and Timezones

Schedules must reflect business calendars, dependency availability, maintenance windows, and capacity. A syntactically valid cron expression does not prove the schedule is business-correct.

### Scheduling Factors

- Timezone used.
- Business days, weekends, and holidays.
- Month-end, quarter-end, year-end, or fiscal periods.
- Upstream data readiness times.
- Maintenance and backup windows.
- Peak traffic and resource contention.
- Downstream cutoffs.
- Vendor/API availability.
- Schedules of other jobs sharing resources.

### Timezones and Daylight Saving Time

If a job ties to a local timezone, daylight saving time (DST) can skip or repeat an hour. A 02:30 schedule in a DST region may not exist on spring-forward day or may occur twice on fall-back day depending on timezone rules.

Rules to define:

- Whether schedules use UTC or a business timezone.
- How nonexistent or repeated hours are handled.
- Whether the scheduler stores timezone database versions.
- Whether triggers use UTC timestamps or local calendar dates.
- Whether a job can execute twice during clock or leader transitions.

For settlement, billing, or payroll, business dates must be explicitly defined. Never infer the business date solely from process start time.

### Avoid Hard-Coded Default Timezones

Do not rely on host/container default timezones. Declare timezones explicitly in schedule configurations and verify across regions. Keep timezone databases updated and test clock transitions.

### Schedule Collisions

Many jobs starting at the top of the hour create bursts against databases, object storage, or vendor APIs. Stagger schedules, cap concurrency, or use queues where appropriate. Assess collisions between batch jobs, backups, reporting, deployments, and peak user traffic.

## 5. Designing Dependency Graphs and Launch Gates

A batch should start only when prerequisites are satisfied. Starting too early risks processing incomplete data; starting too late risks missing deadlines.

### Dependencies to Represent

- Upstream jobs and input datasets.
- File arrivals or completion markers.
- Database snapshots/watermarks.
- Schema/version compatibility.
- External APIs or vendor data feeds.
- Secrets, identities, and permissions.
- Downstream consumers and cutoffs.
- Calendar/business-day dependencies.

### DAGs and Dependency Gates

~~~mermaid
flowchart TD
    A[Input arrives] --> B[Validate manifest and completeness]
    B --> C[Extract or snapshot]
    C --> D[Transform partitions]
    D --> E[Load results]
    E --> F[Reconcile totals and records]
    F --> G{Validation passed?}
    G -->|Yes| H[Publish completion marker]
    G -->|No| I[Quarantine and alert]
    H --> J[Downstream consumer]
~~~

Publish completion markers only after outputs and validations pass. Emitting markers prematurely lets downstream consume incomplete data.

### Input Readiness Gates

- Do files match naming conventions and schemas?
- Are all partitions/batch sequences present?
- Do checksums or manifests match?
- Have watermarks reached the cutoff?
- Are there duplicate records or data gaps?
- Has the data producer confirmed completion?
- Is late-arriving data permitted?

Do not treat file appearance as proof of completion. Use atomic renames, manifests, checksums, or completion protocols.

## 6. Measuring Batch Timing and Throughput

Execution time must be measured across stages rather than as a single total duration.

Metrics to track:

- Schedule-to-start delay.
- Input wait time.
- Queue wait time.
- Processing duration.
- Validation/reconciliation duration.
- End-to-end business completion time.
- Records/bytes/events processed.
- Throughput per partition and overall batch.
- Retry/restart duration.
- Backlog and oldest input age.
- Deadline slack or lateness.

### Deadline Slack

Deadline slack is the time remaining before the deadline given estimated completion time:

~~~text
deadline_slack =
    business_deadline
    - current_time
    - estimated_remaining_work
    - validation_and_handoff_buffer
~~~

Negative slack means the job cannot hit its deadline at current rates without changing execution or scope. Small slack signals a condition to monitor and potentially escalate.

### Throughput Is Not Always Linear

Adding workers or partitions does not guarantee faster runs. Bottlenecks may be database locks, networking, vendor quotas, storage IOPS, or sequential steps. Measure per-stage throughput and watch saturation.

### Distinguish Processing Duration from End-to-End Duration

If a job waits two hours for input and runs in ten minutes, processing duration looks great while data is still late. Dashboards should display scheduled time, input-ready time, actual start, validation end, and business completion.

## 7. Estimating Capacity and Handling Peaks

Capacity planning must account for data size, growth rate, window length, and shared resources.

### Factors

- Records/bytes per partition.
- Daily/monthly input growth.
- Processing cost per record.
- Parallelism and partition counts.
- CPU/memory/network/IOPS.
- Database connections/queries/locks.
- Object storage throughput.
- Broker quotas and consumer capacity.
- Vendor rate limits.
- Concurrent jobs and interactive workloads.
- Recovery/replay workloads after failures.

### Capacity Scenarios

| Scenario | Description | Objective |
|---|---|---|
| Normal | Routine daily volume | Confirm baseline |
| Peak | Month-end, campaigns, or growth | Verify deadlines and headroom |
| Burst | Multiple inputs arriving simultaneously | Verify admission control and queues |
| Degraded | Slow dependency or lost worker | Check deadline slack and fallbacks |
| Recovery | Accumulated backlog requiring catch-up | Measure catch-up capacity |

### Catch-Up Capacity

After an outage, the system may need to process backlogs alongside new batches. If capacity barely covers daily volume, backlogs grow into a chronic lateness spiral. Calculate catch-up rates and cap load to protect interactive traffic.

### Do Not Oversubscribe Resources

High concurrency can exhaust connection pools, memory, or vendor quotas. Set limits by job class, priority, and shared resources. The scheduler/orchestrator must limit aggregate concurrency, not just per-job concurrency.

## 8. Deadline Misses and Lateness Policies

Deadlines can be missed due to missed starts, late inputs, slow processing, failed validation, or downstream rejection.

### Root Cause Categories

- Scheduler failed to trigger or double-triggered.
- Upstream data arrived late or incomplete.
- Queue/scheduler backlog.
- Insufficient capacity or quotas.
- Dependency outage/latency.
- Data skew or abnormal partitions.
- Lock contention or storage bottlenecks.
- Retry storms.
- Slow manual approvals or sign-offs.
- Validation/reconciliation failures.

### Lateness Policy

Each job must define:

- When early-warning alerts fire.
- When a deadline is flagged at risk.
- Who decides to proceed, skip, or cancel.
- Whether partial results are allowed.
- Whether downstream may use stale data.
- Whether business/customers need notification.
- Whether degraded mode applies.
- When an incident must be opened.

Do not automatically publish partial outputs just to hit the clock if data is unverified. For some workflows, late accurate results are safer than on-time wrong results.

### Business Dates and Late Data

When inputs arrive after cutoff, define late-arrival rules:

- Accept within a grace period.
- Route into the next partition/period.
- Run a separate adjustment/correction.
- Reopen a closed period with approval.
- Reject and request producer resubmission.

Rules must be approved by the business owner because they impact reporting, billing, settlement, or legal obligations.

## 9. Designing Retries, Resumes, and Re-Runnability

Safe re-runnability is a core requirement of batch readiness. A job can fail after processing part of the data or producing side effects. Blindly retrying the whole job risks duplicates or corruption.

### Distinguishing Mechanisms

| Mechanism | Meaning | When appropriate |
|---|---|---|
| Retry | Re-attempt the same operation after transient failure | Timeouts, transient network errors, throttling |
| Resume | Continue from a saved checkpoint | Long workflows, already-completed partitions |
| Replay | Re-emit stored events/messages or inputs | Consumer bug fixed, events need reprocessing |
| Backfill | Recompute missed time ranges/partitions | Missed schedules or late data |
| Rerun | Re-execute the entire job or batch | When outputs can be safely regenerated |
| Rollback/compensation | Reverse or offset committed side effects | Workflows with external transactions |

Do not use "rerun" generically for all cases. Runbooks must specify which operation executes and which data is affected.

### Idempotency

An idempotent operation can be repeated without altering the final state beyond the first execution per contract. Batches need idempotency at the right granularity:

- Job run.
- Business date/period.
- Input file or batch ID.
- Partition.
- Record/business key.
- External operation ID.

For example, an idempotency key may combine job name, business date, tenant, and partition. Never generate a fresh timestamp key per retry if that permits duplicate side effects.

### Checkpoints

Checkpoints should store:

- Input offset/partition/watermark.
- Processed record ranges.
- Output commit/version.
- Step status and attempt number.
- Job run ID and idempotency key.
- Schema/code version.
- Checkpoint timestamp and integrity marker.

Checkpoints must persist consistently with outputs. If a checkpoint commits before output, records can be skipped; if output commits before the checkpoint, retries can double-process. Use transactions, atomic commits, or deduplication.

### Retry Policy

Define:

- Which errors are retryable vs. permanent.
- Max attempts.
- Exponential backoff and jitter.
- Time-based retry budgets.
- Honoring provider retry-after headers.
- Dead-letter/quarantine for poison inputs.
- Escalation upon retry exhaustion.
- Preventing retry storms.

Never retry indefinitely. Retries can overwhelm an already struggling dependency.

## 10. Controlling Duplicates and Side Effects

Batches often produce side effects such as charging payments, sending emails, provisioning access, publishing events, or generating downstream files. Re-running requires extra care here.

### Safeguards

- Business keys and unique constraints.
- Idempotency keys stable across retries.
- Outbox/inbox patterns where suitable.
- Deduplication stores with sufficient retention.
- External operation references.
- Atomic output publishing.
- Transactional state transitions.
- Post-rerun/replay reconciliation.

### Interpret "Exactly-Once" Carefully

Distributed systems usually cannot guarantee end-to-end "exactly-once" via a single config flag. Effectively-once business behavior can be achieved using idempotency, deduplication, transactional boundaries, and reconciliation. Describe actual guarantees at each boundary.

### Irreversible Side Effects

If a job disburses funds, issues invoices, or sends notifications, do not assume deletion rolls them back. Business-owner-approved compensation or correction workflows are needed. Before re-running, identify which side effects finished and which are pending/unknown.

## 11. Handling Partial Failures and Invalid Data

Batches can finish partially: some partitions succeed while others fail; files mix valid and malformed records; or one downstream gets output while another does not.

### Partial Success Policies

- All-or-nothing: publish only if the entire batch passes.
- Partition-level success: passing partitions publish individually per contract.
- Record-level quarantine: bad records are isolated while the rest proceed.
- Staged output: write to staging, promote upon passing validation.
- Compensating actions: repair or offset side effects per procedure.

Choose policies based on business semantics. Never default to partial success if downstream treats the batch as an atomic unit.

### Quarantine and Poison Records

Invalid records require:

- Error category and reason.
- Source file/batch/partition.
- Record key or location.
- Schema/code version.
- Timestamp and attempt number.
- Data classification and access controls.
- Owner and remediation path.

Do not write raw sensitive data into logs or DLQs unnecessarily. Use references or redaction.

### Data Reconciliation

After execution:

- Compare input vs. output counts.
- Compare amounts/quantities/control totals.
- Check for missing/duplicate keys.
- Check partition completeness.
- Verify checksums/file manifests.
- Check referential integrity.
- Reconcile external provider references.
- Check watermarks and data freshness.

An exit code 0 does not replace reconciliation.

## 12. Controlled Backfills and Replays

Backfills can create heavy load and touch historical data. Replays can re-trigger side effects if consumers lack idempotency. Treat both as changes with scope, owners, and approvals.

### Before Backfilling

- Define time ranges/partitions.
- Verify input completeness and schema compatibility.
- Confirm whether outputs overwrite, append, or version.
- Check side effects and idempotency.
- Size capacity alongside live batches.
- Set throttling/concurrency.
- Confirm whether downstream accepts historical data.
- Ensure backups/snapshots or rollback plans exist.
- Obtain business approval when altering closed periods.

### Before Replaying

- Define event ranges/offsets and consumer groups.
- Confirm fixed consumer versions are deployed.
- Check event retention and ordering.
- Verify deduplication windows.
- Check external side effects.
- Run a dry-run or sample replay.
- Enforce rate limits and stop conditions.
- Reconcile results post-replay.

### Avoiding Catch-Up Storms

Replaying large backlogs alongside fresh traffic can exhaust databases or quotas. Compute catch-up rates, throttle traffic, and prioritize business-critical partitions. Reserve headroom for interactive workloads and tighter-deadline batches.

## 13. Managing Concurrency and Overlapping Runs

Two runs of the same job can overlap if the prior run has not finished or the scheduler fires twice, causing double processing, lock contention, and output races.

### Overlap Policies

- Forbid: disallow two concurrent runs.
- Replace/cancel: new run supersedes old run per rules.
- Queue: new run waits for old run.
- Allow partitioned concurrency: parallelize only across independent partitions.
- Bounded concurrency: cap concurrent runs/partitions.

### Locks and Leases

Distributed locks or leases prevent multiple workers from processing the same scope. Define:

- Lock scope: job, business date, partition, or resource.
- Lease expiry and renewal.
- Fencing tokens to stop stale workers from writing after lease expiry.
- Behavior upon scheduler/worker restarts.
- Detecting stale locks.
- Authority to manually clear locks.

Never delete a lock solely because a job appears hung before verifying worker and output state; two workers could write concurrently.

### Job Run Identity

Each execution needs a unique run ID and a stable business key. Run IDs trace individual attempts; business keys link the same processing period across retries and reruns.

## 14. Batch Observability and Alerting

Batches need dedicated metrics because standard web request metrics fail to capture data timeliness and completeness.

### Per-Run Metrics

- Scheduled time and actual start.
- Start delay and input wait.
- Run duration and stage durations.
- Status: success, failed, partial, cancelled, skipped.
- Attempt/retry counts.
- Records/bytes processed.
- Throughput and processing rates.
- Checkpoint/partition progress.
- Validation/reconciliation status.
- Output publish time.
- Deadline slack/lateness.

### Backlog Metrics

- Pending run count.
- Queue depth and oldest item age.
- Late/missing input counts.
- Unprocessed partition count.
- DLQ/quarantine size.
- Catch-up rate and estimated drain time.
- Overlapping run count.

### Essential Alerts

- Job fails to start after grace period.
- Inputs not ready before cutoff.
- Forecast predicts deadline miss.
- Runtime exceeds baseline/maximum duration.
- Retries exceed budget.
- Partial failures or validation mismatches.
- Backlog/oldest age climbing rapidly.
- Duplicate runs or policy-violating overlaps.
- Scheduler heartbeat/leader lost.
- Completion marker not emitted.
- Downstream has not received output.

### Business Context in Alerts

Alerts must state business date/period, batch ID, record counts, gap magnitude, and deadline. "Job failed" does not tell on-call which data period is impacted.

### Avoiding Alert Noise

Distinguish a failed attempt that auto-retries cleanly from a failed business batch. Still, repeated retries warrant warnings if they erode deadline slack. Never suppress deadline alerts just because a job might eventually finish.

## 15. Capacity, Priority, and Fairness Across Batches

When multiple batches share resources, clear priority policies are required; otherwise, a large backfill can delay settlement jobs or degrade interactive services.

### Mechanisms

- Priority/class-of-service queues.
- Per-job-group concurrency caps.
- Resource quotas and isolation.
- Throttling by database/vendor.
- Staggered schedules.
- Dedicated worker pools for critical jobs.
- Admission control when backlogs exceed thresholds.
- Pause/resume for deferrable workloads.

### Prioritizing by Deadline and Impact

Priority is not just first-come, first-served. Consider:

- Remaining time to deadline.
- Business criticality.
- Data freshness.
- Downstream dependencies.
- Cost of delay.
- Resource demand.
- Whether catch-up later is possible.

Do not let low-priority jobs consume all workers just because their datasets are large. Equally, avoid starving background jobs indefinitely; ensure fairness or minimum quotas.

### Protecting Interactive Workloads

Batches may run off-hours, yet production traffic is rarely zero. Cap CPU/IO, database query concurrency, and network bandwidth; automatically throttle batch rates if interactive latency or saturation breaches thresholds.

## 16. Security and Data Governance for Batches

Batches often hold broad read/write permissions over large datasets. One permission error can impact multiple tenants or entire data periods.

Verify:

- Dedicated service identity per job/workflow.
- Least privilege scoped by input/output and environment.
- Secrets fetched from secrets managers with rotation.
- Encryption in transit and at rest.
- Data classification and masking.
- Tenant boundaries and partition authorization.
- Auditing for reads/writes/exports.
- Access controls on DLQs/quarantines.
- Retention and deletion policies.
- Artifact/code provenance and dependency scans.
- Approvals for ad hoc reruns/backfills.

### Avoid Shared Credentials

Sharing credentials across jobs obscures audit trails and complicates revocation. Prefer distinct identities or narrow scopes. If a shared identity is unavoidable, maintain clear mappings of jobs, permissions, and audits.

### Protecting Intermediate Data

Temp files, staging tables, checkpoints, and quarantines may hold sensitive data. Apply the same access controls, encryption, retention, and cleanup policies as primary data.

## 17. Runbook for Batch Failures

Runbooks must guide operators to identify which run failed, what data was processed, how much deadline remains, and which recovery action is safe.

### Runbook Header Details

- Job/workflow name and owners.
- Business purpose and criticality.
- Schedule/timezone and deadline.
- Input/output locations.
- Dashboards and log/trace queries.
- Upstream/downstream contacts.
- Dependency/vendor contacts.
- Execution permissions and approvals.
- Retry/resume/replay/backfill policies.
- Reconciliation queries/reports.

### Triage Procedure

1. Identify job ID, run ID, business date, and attempt.
2. Verify scheduler trigger and actual start.
3. Check input readiness, manifests, checksums, and watermarks.
4. Inspect completed stages/partitions/checkpoints.
5. Check dependencies, quotas, resources, and locks.
6. Determine how far outputs/side effects have committed.
7. Calculate deadline slack and business impact.
8. Choose retry, resume, quarantine, replay, or backfill per policy.
9. Reconcile results and notify downstream.
10. Record incident/action items if needed.

### Stop Conditions

- Committed output/side-effect state cannot be determined.
- Idempotency or deduplication is unproven.
- Inputs are missing or checksums mismatch.
- Rerunning risks duplicate transactions/notifications.
- Data corruption or schema mismatch exists.
- Quotas/resources are impacting other services.
- Deadline or business policy requires approval.

In these cases, halt automated retries and escalate to the appropriate owner. Never rerun an entire batch just to clear a failed status.

## 18. Example: End-of-Day Settlement Batch

A service processes daily transaction settlements. The workflow receives transaction files, validates manifests, normalizes records, reconciles against the payment provider, totals amounts, writes settlement results, and emits completion events to finance systems.

**Schedule and deadline:** Inputs must arrive before cutoff in the business timezone. The workflow starts once files are complete and must finish validation before the finance system ingests results. The business date binds to the settlement period, not container startup time.

**Dependencies:** The job depends on object storage, payment provider APIs, a database, secrets manager, and downstream finance consumers. Each dependency has timeout/quota assumptions and owners. Inputs are accepted only when manifests, checksums, and partition counts validate.

**Processing:** Files partition by business key. Each partition saves checkpoints and control totals. Outputs write to staging; completion markers publish only after all partitions and reconciliation pass.

**Failure:** If a worker restarts after the provider processed some operations, the runbook checks external operation references and idempotency keys before retrying. Committed partitions resume; failed partitions retry within bounds. Malformed records are quarantined and reported to the data owner.

**Backfill:** If a partition is missing for a closed business date, backfilling requires finance owner approval. The team verifies output versioning, downstream corrections, capacity, and duplicate-settlement prevention. Never overwrite closed periods without an audit trail.

**Monitoring:** Dashboards track input arrival, scheduled/actual start, record counts, partition progress, provider latency, retries, reconciliation variance, deadline slack, and completion events. Alerts fire on late inputs, low slack, non-zero variance, or unacknowledged downstream deliveries.

This example shows batch readiness must combine schedules, business deadlines, data completeness, idempotency, reconciliation, and backfill approvals. Technical exit success means nothing if settlement totals or downstream acknowledgements fail.

## 19. Sample Batch Job Specification

~~~yaml
batch_job:
  id: "daily-settlement"
  service: "payments-platform"
  owner: "[accountable owner]"
  business_owner: "[business owner]"
  criticality: "critical"
  trigger:
    type: "scheduled-after-input-ready"
    timezone: "[business timezone]"
    schedule: "[approved schedule]"
    input_cutoff: "[cutoff]"
  deadline:
    business_completion: "[deadline with timezone]"
    downstream_cutoff: "[downstream cutoff]"
    late_data_policy: "[approved policy]"
  input:
    source: "[source reference]"
    manifest_required: true
    checksum_required: true
    expected_partitions: "[expected scope]"
  processing:
    partition_key: "[business key]"
    max_concurrency: "[approved limit]"
    checkpoint: "enabled"
    idempotency_scope: "business-date-and-partition"
    overlap_policy: "forbid"
  output:
    staging_location: "[controlled reference]"
    publish_condition: "validation-passed"
    completion_marker: "[marker reference]"
  recovery:
    retry_policy: "[policy reference]"
    resume_supported: true
    replay_approval: "[approval policy]"
    backfill_approval: "[business owner]"
  observability:
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
    alert_policy: "[alert policy reference]"
~~~

## 20. Sample Run Record and Checkpoint

~~~yaml
batch_run:
  job_id: "daily-settlement"
  run_id: "[unique run ID]"
  business_key: "[business date/period]"
  attempt: 1
  schedule:
    scheduled_at: "[timestamp]"
    actual_started_at: "[timestamp]"
    input_ready_at: "[timestamp]"
    deadline_at: "[timestamp]"
  execution:
    code_version: "[artifact digest]"
    schema_version: "[schema version]"
    status: "running"
    stage: "transform"
    partitions:
      completed: "[count]"
      failed: "[count]"
      pending: "[count]"
  checkpoint:
    last_committed_partition: "[partition key]"
    input_watermark: "[watermark]"
    output_version: "[staging version]"
    committed_at: "[timestamp]"
  recovery:
    retry_count: 0
    idempotency_reference: "[stable key reference]"
    side_effect_status: "[known/unknown/none]"
  validation:
    input_count: "[count]"
    output_count: "[count]"
    control_total: "[value/reference]"
    reconciliation_status: "pending"
~~~

## 21. Sample Backfill/Replay Approval

~~~yaml
batch_reprocessing_request:
  request_id: "[request ID]"
  job_id: "[job ID]"
  original_run_id: "[run ID]"
  operation: "backfill"
  scope:
    business_period: "[start/end]"
    partitions: "[partition list/reference]"
    input_version: "[input manifest/version]"
  reason: "[evidence-based reason]"
  impact:
    downstream_consumers: "[consumer list]"
    side_effects: "[side effect assessment]"
    duplicate_risk: "[assessment]"
    capacity_impact: "[assessment]"
  controls:
    dry_run: true
    idempotency: "[mechanism]"
    throttle: "[approved limit]"
    stop_condition: "[condition]"
    reconciliation: "[validation plan]"
  approvals:
    technical_owner: "[approver]"
    business_owner: "[approver]"
    data_owner: "[approver if required]"
  execution:
    planned_at: "[timestamp]"
    operator: "[operator]"
    status: "pending"
~~~

These templates show reference structures. Use timezone-aware timestamps, access-controlled references, and actual measured values. Never put credentials, customer data, or secrets in manifests or run records.

## 22. Evidence Needed for Operational Readiness Reviews

The ORR must verify batches run per schedule and business deadlines, process accurate data, provide progress visibility, and recover safely from failures.

| Topic | Evidence to review | Assessment question |
|---|---|---|
| Job inventory | Job specifications, owners, and criticality | Are all production batches and accountable owners known? |
| Schedule/timezone | Schedule definitions, business calendars, and DST tests | Do jobs run on exact business dates without double triggers? |
| Deadlines | Scheduled/actual/input-ready/completion timestamps | Is end-to-end business completion measured? |
| Dependencies/DAGs | Dependency graphs and input-ready gates | Do jobs start only when inputs are truly complete? |
| Capacity | Load tests, throughput, concurrency, and catch-up tests | Is capacity sufficient for peak and recovery? |
| Data correctness | Manifests, checksums, control totals, and reconciliation | Are outputs complete, accurate, and non-duplicated? |
| Retry/resume | Retry policies, checkpoints, and idempotency tests | Can jobs resume post-failure without duplicate side effects? |
| Backfill/replay | Approval workflows, dry-runs, and scope controls | Is data reprocessing controlled? |
| Overlap/concurrency | Lock/lease policies and overlapping-run tests | Are two runs prevented from processing the same business scope? |
| Observability | Run dashboards, backlogs, deadline slack, and alerts | Will on-call spot late jobs or missing data? |
| Security/data | Service identities, secrets, access, and retention | Do batches use least privilege and protect data? |
| Runbooks | Triage, recovery, reconciliation, and escalation | Does on-call know how to handle each failure state? |
| Downstream | Completion markers, acknowledgements, and consumer contracts | Do downstream systems ingest only validated outputs? |
| Governance | Business owners, approvals, and exceptions | Who decides on partial results, late data, or backfills? |
| Exercises | Failure, restart, replay, and deadline tests | Have procedures been rehearsed practically? |

### Minimum Readiness Criteria

Before moving a batch into production, prove:

- Jobs have technical owners, business owners, and criticality tiers.
- Schedules, timezones, business dates, and deadlines are defined.
- Input readiness and dependency gates are verified.
- Peak volume, throughput, and recovery capacity are tested.
- Jobs record run IDs, checkpoints, and per-stage/partition state.
- Retry/resume/replay/backfill have clear policies and owners.
- Idempotency, duplicate prevention, and side effects are tested.
- Outputs publish only after validation/reconciliation passes.
- Overlapping runs and concurrency are controlled.
- Missed deadlines, late data, and partial success have business policies.
- Dashboards/alerts track start delays, durations, backlogs, and deadline slack.
- Runbooks include triage steps, stop conditions, and recovery.
- Ad hoc reruns/backfills require approval and auditing.
- Security identities, secrets, and intermediate data are protected.
- Failure exercises and handoffs have recorded evidence.

If side-effect state or idempotency cannot be proven, never automatically rerun a financially or operationally critical batch. Stop, reconcile, and escalate before re-running.

## 23. Common Mistakes

**Treating schedules as deadlines.** Jobs starting on time can still finish too late. Measure business completion and deadline slack.

**Measuring only processing duration.** Input waits and validations can drag on. Track the full timeline.

**Using host default timezones.** Can shift business dates or double-run during DST. Declare timezones explicitly and test clock shifts.

**Allowing uncontrolled overlaps.** Two runs can double-write or contend on locks. Enforce overlap policies and fencing.

**Retrying entire batches on any error.** Can create duplicate side effects. Check commit state and idempotency before retrying.

**Checkpoints inconsistent with outputs.** Can skip or double-process records. Align checkpoints with commits.

**Assuming end-to-end exactly-once.** Guarantees usually hold only inside one boundary. Document practical idempotency and deduplication.

**Publishing partial outputs early.** Downstream may consume incomplete data. Use staging and completion gates.

**Backfilling without sizing load.** Can trigger catch-up storms degrading interactive services. Throttle and share capacity.

**Skipping post-rerun reconciliation.** Jobs can exit 0 with wrong monetary totals or record counts. Verify control totals and external references.

**Alerting only "job failed".** On-call does not know which business date, deadline, or partition is affected. Add operational context.

**Leaving legacy jobs unowned.** Jobs keep running while nobody responds. Maintain inventory and ownership reviews.

## 24. Final Assessment Checklist

Before the ORR confirms batch workloads are ready, check:

- Job inventory has owners, business purposes, and criticality.
- Schedules/timezones, business dates, and deadlines are defined.
- Input manifests, checksums, watermarks, and late-data policies are clear.
- Dependency DAGs and completion markers are verified.
- Peak, burst, overlap, and catch-up capacities are measured.
- Runtime, throughput, queue waits, and deadline slack have metrics.
- Run IDs, attempts, checkpoints, and partition states are persisted.
- Retry/resume/replay/backfill are distinguished and backed by policy.
- Idempotency and duplicate prevention are tested against real side effects.
- Partial success, quarantine, and reconciliation have rules.
- Overlap policies, locks/leases, and fencing are tested.
- Downstream receives only validated outputs.
- Alerts include business dates, deadlines, owners, and runbooks.
- Reruns/backfills require approvals, throttling, and audits.
- Security identities, secrets, and intermediate data are protected.
- Runbooks include stop conditions and recovery verification.
- Failure exercises prove deadlines, recovery, and data correctness.
- Residual risks and exceptions have owners/approvers.

Evaluating batches alongside schedules, deadlines, and re-runnability ensures organizations process data in the right period, on time, and safely recover from failures. When schedules bind to business timezones, deadlines measure through downstream acceptance, and retries/checkpoints/idempotency and reconciliation are verified, teams can operate batches with controlled risk. A job is truly ready only when on-call knows what data it is processing, how far it has committed, how much time remains, and how to continue without creating duplicate or erroneous results.
