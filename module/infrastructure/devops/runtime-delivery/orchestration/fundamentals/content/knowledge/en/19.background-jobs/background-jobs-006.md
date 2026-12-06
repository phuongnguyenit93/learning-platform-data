# Handling Missed Schedules, Latency, and Overlapping Runs

Background tasks typically run on a schedule to compile reports, sync data, clean up expired data, or process batches. In Kubernetes, a CronJob creates Jobs based on a schedule expression; the Job controller manages Pods until the work completes or fails. However, a cron schedule is not a guarantee that a process starts at the exact scheduled second.

A run may start late because the controller is busy, a Pod cannot be scheduled yet, a node must be provisioned, image pulls are slow, or the prior run has not finished. A schedule may be skipped when it exceeds the allowed deadline or when the concurrency policy disallows creating a new Job. Two runs can also overlap if a task runs longer than its interval, is triggered from multiple sources, or is created in duplicate.

To operate background tasks reliably in a cluster, explicitly design run times, delay bounds, policies for handling prior runs, retry capabilities, idempotency, and execution observability. CronJob handles scheduling and Job creation; logic ensuring a task is not misprocessed or duplicated in impact still belongs to the application.

## 1. CronJob, Job, and Pod Have Distinct Responsibilities

The three resources typically collaborate as follows:

| Resource | Responsibility | Lifecycle |
| --- | --- | --- |
| `CronJob` | Defines the schedule and creates Jobs at expected times | Long-lived; controller monitors the schedule and status of related Jobs |
| `Job` | Tracks a single execution until the desired completion count is met or it fails | Created per scheduled run; can retry Pods according to policy |
| `Pod` | Runs the container performing the work | Created and managed by the Job controller; can be replaced on failure |

CronJob does not execute application code directly. When a schedule comes due, the CronJob controller creates a Job from `jobTemplate`; the Job controller creates a Pod; the scheduler places the Pod on a node; kubelet starts the container. Therefore, when the CronJob intends to create a Job and when the code actually starts running are two distinct timestamps.

```mermaid
flowchart TD
    A[CronJob schedule due] --> B[CronJob controller evaluates schedule]
    B --> C{Allowed to create Job?}
    C -->|No: Forbid or past deadline| D[Skip this run]
    C -->|Yes| E[Create Job]
    E --> F[Job controller creates Pod]
    F --> G[Scheduler selects node]
    G --> H[Container executes task]
    H --> I{Outcome?}
    I -->|Met required completions| J[Job Complete]
    I -->|Failed| K[Retry per backoffLimit]
    K --> H
    K -->|Retries exhausted or deadline hit| L[Job Failed]
```

## 2. Reading Schedules and Determining Execution Times

CronJob uses a five-field cron expression:

```text
minute hour day-of-month month day-of-week
```

Examples:

| Expression | Schedule |
| --- | --- |
| `*/5 * * * *` | Every 5 minutes |
| `0 * * * *` | Top of every hour |
| `30 2 * * *` | 02:30 daily |
| `0 3 * * 1` | 03:00 every Monday |
| `0 0 1 * *` | 00:00 on the first day of every month |

A cron expression specifies the intended trigger time, not the maximum duration a Job has to finish. If a task runs for 40 minutes while the schedule repeats every 15 minutes, subsequent triggers arrive while the prior run is still active. In that case, `concurrencyPolicy` governs how the CronJob handles the new schedule.

### 2.1. Specify Timezones Explicitly

The `.spec.timeZone` field lets you specify the schedule's timezone. If omitted, the schedule is interpreted in the local timezone of `kube-controller-manager`; that timezone does not necessarily match the timezone of containers, nodes, or operators.

Example using UTC:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
  namespace: operations
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: example/reconcile:1.0
```

`timeZone` has been stably supported since Kubernetes 1.27. On older clusters, check the API version and controller behavior before using it. Do not embed `TZ` or `CRON_TZ` in the `schedule` field; use the API-supported `timeZone` field.

For schedules in local time with Daylight Saving Time (DST) transitions, a wall-clock timestamp may be skipped or occur twice depending on clock-shift rules. If a task needs a steady, predictable schedule that is easy to reconcile, UTC is usually simpler. If business rules require local time, define how DST transition days are handled.

### 2.2. A Schedule Is Not an Exact Start Time

The CronJob controller checks schedules periodically rather than launching processes down to the exact second. Once a Job is created, the Pod still goes through admission, scheduling, image pull, volume mount, and startup. Do not use CronJob for tasks requiring millisecond precision or strict real-time deadlines.

If work must run at exact business timestamps, design a system with a queue, dedicated scheduler, or suitable orchestration service; Kubernetes CronJob can serve as a periodic trigger but does not replace a real-time scheduler.

## 3. What Is a Missed Schedule?

A missed schedule is an expected trigger timestamp for which the CronJob controller did not create a corresponding Job. This can happen because:

- The CronJob is `suspend`ed.
- `concurrencyPolicy: Forbid` is set and the prior Job is still active.
- The controller manager or API server was temporarily unavailable.
- The controller could not create the Job due to API, quota, or admission errors.
- The schedule was delayed beyond `startingDeadlineSeconds`.
- Too many missed schedules accumulated for the controller to process within its safety limit.

A missed schedule does not mean Kubernetes will automatically queue all past runs to catch up. You must understand `startingDeadlineSeconds`, `suspend`, and the missed-schedule limit to choose the right behavior.

### 3.1. `startingDeadlineSeconds` Limits Acceptable Delay

`startingDeadlineSeconds` is the maximum duration after the scheduled timestamp during which the CronJob is still permitted to start the Job. If the controller discovers a schedule is overdue beyond this value, that run is treated as missed and no Job is created.

Example:

```yaml
spec:
  schedule: "*/10 * * * *"
  startingDeadlineSeconds: 120
```

With a schedule every 10 minutes and a 120-second deadline, if the controller detects the run 30 seconds after the scheduled time, it can still create the Job late. If it detects it after 3 minutes, that schedule is past the deadline and skipped.

The deadline is a tolerance limit for starting late, not a guarantee the Job will begin running within 120 seconds. A Pod can still sit Pending or wait for a new node to provision after the Job is created.

The CronJob controller normally checks schedules roughly every 10 seconds. Therefore, avoid setting `startingDeadlineSeconds` below 10 seconds; too small a value can prevent the controller from ever observing the schedule inside the allowed window. Actual intervals depend on Kubernetes version and control plane state.

### 3.2. The 100 Missed-Schedules Limit

When `startingDeadlineSeconds` is unset, the controller counts missed schedules since the last run. When a deadline is set, the controller considers only schedules within that window. If missed schedules exceed 100, the controller does not create a Job and logs an error about too many missed schedules.

For example, suppose a CronJob runs every minute and the controller is down for several hours. Upon recovery, missed expected runs can exceed 100. The controller will not spawn hundreds of Jobs at once. Handle the backlog through a dedicated procedure if business requirements demand replaying every missed interval.

Do not use CronJob as a durable queue storing every event. If every period must be processed exactly once or all missing periods must be replayed, persist periods to process in a database/queue with status tracking, unique keys, and dedicated retry mechanisms.

## 4. Handling Suspended CronJobs and Catch-Up

`spec.suspend: true` prevents the CronJob from creating new Jobs while suspended. Already-running Jobs are not stopped merely because the CronJob transitions to suspended.

When unsuspending:

- Schedules that occurred while suspended count as missed schedules.
- If `startingDeadlineSeconds` is unset, the controller may create one Job for the most recent missed schedule if missed schedules have not exceeded the limit.
- If a deadline is set, the controller considers only schedules still within the deadline window.
- The controller does not create a separate Job for every missed schedule like a full replay queue.

Example pausing a CronJob during maintenance:

```bash
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":true}}'

# After maintenance and system verification
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":false}}'
```

Before unsuspending, decide whether catch-up runs are needed. An invoicing or billing task may not be safe to run late for every elapsed period. A report aggregation task might need to run only the latest period. That decision belongs to business logic and cannot be inferred solely from CronJob state.

If missed periods must be processed, build an explicit backfill workflow with start/end time bounds, concurrency limits, idempotency keys, and progress state. Avoid manually launching hundreds of Jobs without throttling load on databases and dependencies.

## 5. Preventing Overlapping Runs with `concurrencyPolicy`

CronJob supports three policies:

| Policy | Behavior When Previous Job Is Still Active | Appropriate When |
| --- | --- | --- |
| `Allow` | Allows creating a new Job; multiple Jobs may run concurrently | Each run is independent and the application tolerates concurrency |
| `Forbid` | Skips the new schedule while the previous Job has not finished | Only one run of the CronJob should be active at a time |
| `Replace` | Requests replacing the active Job with a Job for the new schedule | Newer run is more important than the old run and work can be safely stopped |

The default is `Allow` if unspecified. `concurrencyPolicy` applies only to Jobs created by the same CronJob. It does not prevent manually created Jobs, Jobs from another CronJob, or external systems from running concurrently with the current Job.

### 5.1. `Allow`: Use Only When Runs Are Independent

`Allow` fits when each Job processes a distinct partition or data slice, or when the application is designed for multiple workers to run without contention.

If every Job scans and updates the same table, `Allow` can cause:

- Two runs processing the same record.
- Duplicate writes or duplicate notifications.
- Lock contention and elevated database load.
- One run reading data not yet committed by the prior run.
- Nondeterministic outcomes when runs update the same entity.

Partition data, use claims/leases or unique keys, and ensure operations are idempotent before allowing concurrency.

### 5.2. `Forbid`: Skips New Runs, Does Not Queue Every Run

With `Forbid`, if the previous Job is still active when a new schedule arrives, the CronJob does not create a new Job for that timestamp. The skipped schedule counts as a missed schedule.

For instance, a task runs every 15 minutes, yet one run takes 40 minutes. Schedules arriving while the old Job remains active may be skipped. Once the old Job finishes, the controller might create a Job for a missed schedule still valid within its deadline; it does not mean every skipped schedule will run sequentially afterward.

`Forbid` is useful when two runs of the same CronJob must not overlap. However, it does not guarantee a system-wide mutex because an operator can still create a manual Job or another CronJob can invoke the same logic.

### 5.3. `Replace`: Replacement Is Not Instant Cancellation

`Replace` instructs the controller to replace the active Job with a Job for the new schedule. The old Job's Pods still need time to terminate through their grace period; the process may be mid-side effect or may not yet have rolled back transactions.

Do not pick `Replace` simply to "always run the latest schedule." If the old work does not support safe cancellation, the new Job may start before the old Job's external effects finish or are confirmed stopped. Use checkpoints, cancellation handling, idempotency, and fencing if selecting this policy.

### 5.4. Example `Forbid` Configuration

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-report
  namespace: analytics
spec:
  schedule: "0 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/report:2.1
```

In this example, the CronJob expects to create a Job every hour. If the previous Job is still active, the new schedule can be skipped; the 300-second deadline bounds acceptable trigger delay. The Job allows up to two retries under `backoffLimit` and a 30-minute active duration limit.

## 6. `backoffLimit` and `activeDeadlineSeconds` Solve Different Problems

A Job can fail due to transient issues such as network timeouts, node Pod evictions, or unresponsive dependencies. The Job controller can create retry Pods according to `backoffLimit`.

- `backoffLimit` limits the number of allowed failures before the Job is marked Failed.
- `activeDeadlineSeconds` limits the total duration the Job is allowed to stay active from when the Job begins; once exceeded, the Job is marked failed and associated Pods are terminated.

`activeDeadlineSeconds` takes precedence over `backoffLimit`: if the deadline expires before the retry limit is reached, the Job still terminates. This duration is not `startingDeadlineSeconds`; one bounds how late a Job may start after its schedule, while the other bounds how long a Job may stay active after starting.

Example:

```yaml
jobTemplate:
  spec:
    backoffLimit: 4
    activeDeadlineSeconds: 3600
    template:
      spec:
        restartPolicy: Never
        containers:
          - name: importer
            image: example/importer:1.0
```

Job retry backoff grows over time, typically following a sequence of 10 seconds, 20 seconds, 40 seconds, increasing up to a 6-minute cap. Do not treat retries as a fix for logic errors; deterministic data errors or bugs will repeat on every attempt.

### 6.1. Choosing Deadlines Based on Business Goals

Deadlines must be long enough for a normal run, including queueing, processing, reasonable retries, and shutdown. If too short, healthy Jobs may be killed during high load. If too long, a hung Job can hold `Forbid` and cause many subsequent schedules to be skipped.

Determine:

- Task p50/p95/p99 runtimes.
- Maximum retry and backoff time.
- Dependency wait times and per-request timeouts.
- Time needed to checkpoint or shut down safely.
- Interval between schedules and acceptable business delay.

## 7. Job `completions`, `parallelism`, and Long-Running Tasks

Jobs support controlling desired completions and concurrent Pods:

- `completions`: required number of successful completions.
- `parallelism`: maximum number of Pods allowed to run concurrently to complete the Job.
- `completionMode: Indexed`: assigns an index to each work item when splitting a Job into indexed tasks.

Example of a Job processing 100 partitions with at most 10 concurrent workers:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reindex-catalog
  namespace: maintenance
spec:
  completions: 100
  parallelism: 10
  completionMode: Indexed
  backoffLimit: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reindex
          image: example/reindex:1.0
          env:
            - name: JOB_COMPLETION_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
```

This example illustrates indexed task splitting; the application must derive the partition from the index and store completion status idempotently. If an index re-runs, the worker must not produce duplicate side effects.

For tasks lasting longer than the cron interval, consider:

- Increasing the schedule interval if each run must finish before the next.
- Using `Forbid` if new periods may be skipped while an old run continues.
- Using `Allow` only if runs are independent and concurrency is bounded.
- Using a queue/long-running worker if the work is inherently continuous processing.
- Splitting the task into partitions/checkpoints to resume after Pod replacement.

CronJob is not a workflow engine for long chains with complex dependencies, fan-out/fan-in, approvals, or per-step retries. For those needs, consider a dedicated workflow engine or queue.

## 8. Preventing Duplicate Processing with Idempotency and Distributed Locks

CronJob provides approximate scheduling, not an exact-once guarantee. In certain situations, two Jobs can be created for the same timestamp or no Job at all. Therefore, programs running in Jobs must tolerate repeated execution.

### 8.1. Idempotency Keys per Business Period

Create a unique key for each logical business unit to process, for example:

```text
daily-invoice:customer-481:2026-12-02
```

A database can enforce a unique constraint on this key so a period is recorded only once. When a Job re-runs, the application reads the processed status and returns the old outcome or resumes unfinished portions.

An idempotency key must represent the business period, not merely the Job UID. If a Job is recreated for the same period, the UID differs while the business key must stay identical.

### 8.2. Claiming Work via Transactions or Leases

If multiple workers can pick up the same partition, use an atomic claim mechanism. For example, a database transaction can insert a row with a unique key; only one worker succeeds. With a lease, a worker receives processing ownership for a bounded time and renews it while working.

A lease needs:

- An owner or token identifying the execution run.
- Expiration timestamp and renewal rules.
- Takeover mechanism when a worker dies.
- Monotonically increasing fencing tokens so the target system rejects stale writers after a lease is granted to a new writer.
- Durably persisted checkpoints and completion state.

A file lock inside a Pod's local filesystem cannot protect multiple Pods across different nodes. Locks must reside in a shared system with appropriate consistency guarantees.

### 8.3. Never Hold Locks Indefinitely

If a Pod is killed or a node disconnects, a lock without expiration can leave work permanently stuck. Use lease timeouts, heartbeats, and fencing so a new worker can safely take over. Also handle the case where an old worker wakes up after its lease expired.

### 8.4. Transactions and External Side Effects

A Job might commit to the database and lose connectivity before reporting success. The Job controller sees the Pod fail and re-runs it; the new run does not know whether the prior transaction committed.

For operations with side effects such as sending emails, creating invoices, or calling payment APIs:

- Use idempotency keys supported by the target service.
- Store request and response state in the database.
- Use the outbox pattern when writing to a database and emitting events.
- Do not mark complete before side effects are confirmed.
- Maintain a reconciliation workflow for undetermined states.

## 9. Handle Missed Schedules According to Business Semantics

Not every missed schedule should be caught up.

| Task Type | How to Handle Missed Schedules |
| --- | --- |
| Current-state snapshot aggregation | May only need to run the latest run if outputs cover current data |
| Daily report calculations | Must identify each missing day and backfill by date range |
| Periodic invoicing or payments | Must check whether the period already triggered side effects; use unique keys and reconcile before catch-up |
| Expiring stale data cleanup | Can re-run if operations are idempotent and batch-limited |
| Incremental synchronization | Requires checkpoints/offsets to resume from confirmed positions |
| Cache refresh | Can skip older runs if the latest run builds a full snapshot and swaps safely |

For backfills, pass the target time window as explicit parameters rather than relying on `now()` inside the container. Store `period_start`, `period_end`, source watermark, and completion status so retries target the exact scope.

## 10. Observing Latency and Per-Run Status

For diagnostics, separate the timestamps:

| Milestone | Meaning |
| --- | --- |
| Scheduled time | Intended cron trigger time |
| Job creation time | When the API server recorded the Job |
| Pod creation time | When the Job controller created the Pod |
| Pod scheduled time | When the scheduler assigned a node |
| Container start time | When the container started executing |
| Completion time | When the Job finished or failed |

Metrics to monitor:

- Schedule lateness: Job creation time minus scheduled time.
- Queue/scheduling delay: Pod scheduled time minus Pod creation time.
- Startup delay: container start or Ready minus scheduled time.
- Runtime duration: completion time minus container start time.
- Job success/failure rate and retry count.
- Active Jobs, missed schedules, and Jobs skipped due to concurrency.
- Overlap counts, lease conflicts, and idempotency duplicate counts.
- Backlog/backfill age and per-period processing time.

CronJob exposes status fields such as `lastScheduleTime` and `lastSuccessfulTime`. They are useful to check the latest Job creation and success timestamps, yet do not replace detailed metrics per Pod or business period.

Add labels or annotations for `cronjob`, `job`, `schedule-period`, `application-version`, and correlation ID. Avoid using Job UID as a business idempotency key since each recreation receives a new UID.

## 11. Job Cleanup and Retaining History

CronJob retains finished Job history via:

- `successfulJobsHistoryLimit`: number of recent successful Jobs retained.
- `failedJobsHistoryLimit`: number of recent failed Jobs retained.

Defaults are typically 3 successful Jobs and 1 failed Job. Setting 0 means the controller retains no corresponding finished Jobs under history cleanup. When error investigation is needed, avoid deleting history too early.

Jobs also support `ttlSecondsAfterFinished` so the TTL-after-finished controller deletes Jobs after a delay upon completion. Example:

```yaml
spec:
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: cleanup
              image: example/cleanup:1.0
```

CronJob history retention and Job TTL must be coordinated. A short TTL can delete Jobs before operations teams collect logs or audit records. Ship logs and metrics to a centralized observability system with independent retention.

## 12. Common Causes of Delayed or Missing Scheduled Runs

| Symptom | Possible Causes | How to Check |
| --- | --- | --- |
| No Job at expected time | CronJob suspended, wrong timezone, controller error, or invalid schedule | `kubectl describe cronjob`, check `suspend`, `schedule`, `timeZone`, and controller events |
| No Job created after long outage | Over 100 missed schedules or deadline expired | Check controller events/logs and `startingDeadlineSeconds` |
| Job skipped while prior run active | `concurrencyPolicy: Forbid` | Check active Jobs and missed schedules |
| New Job replaced old Job yet side effects persist | `Replace` does not stop immediately or app lacks cancellation support | Check termination, external requests, and idempotency |
| Job created on time yet Pod Pending | Insufficient CPU/memory, quota, taints, affinity, or PVC | `kubectl describe pod`, node allocatable, ResourceQuotas, and events |
| Pod starts slowly | Image pull, init container, volume mount, or node provisioning | Pod events, container state, and node autoscaler |
| Job runs too long and blocks next schedule | Missing deadline, deadlock, or slow dependency | Runtime metrics, logs, `activeDeadlineSeconds`, timeouts, and leases |
| Job fails and retries repeatedly with same error | Logic bug, bad data, or unrecoverable dependency | Pod logs, backoff, `backoffLimit`, dependency health |
| Two Jobs process the same period | `Allow`, manual Job, another CronJob, or controller duplicate | Job owner references, idempotency keys, locks/leases, and audit trails |
| Job deleted before investigation | History limit or TTL too short | CronJob spec, Job TTL, and centralized logs |

## 13. Inspection and Operations Commands

```bash
# Check CronJob schedule and status
kubectl get cronjobs -n operations
kubectl describe cronjob daily-reconciliation -n operations

# Check created Jobs and statuses
kubectl get jobs -n operations --sort-by=.metadata.creationTimestamp
kubectl describe job <job-name> -n operations

# Check Pods, events, and logs
kubectl get pods -n operations -l job-name=<job-name>
kubectl describe pod <pod-name> -n operations
kubectl logs job/<job-name> -n operations

# Pause or resume a schedule
kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":true}}'

kubectl patch cronjob daily-reconciliation -n operations \
  --type merge -p '{"spec":{"suspend":false}}'

# Manually create a Job from a CronJob for testing
kubectl create job manual-reconciliation \
  --from=cronjob/daily-reconciliation -n operations
```

A Job created manually from a CronJob falls outside the CronJob's concurrency control scope. Before running a manual command, verify whether a scheduled run is already active and ensure the application has idempotency/locking if concurrent execution could cause duplicate effects.

## 14. Process for Designing a Reliable CronJob

1. **Define the business period:** which time window does the task cover, and must each period be caught up individually?
2. **Choose schedule and timezone:** prefer UTC when appropriate; define DST handling if using local time.
3. **Set delay bounds:** choose `startingDeadlineSeconds` matching acceptable lateness.
4. **Choose concurrency policy:** `Allow`, `Forbid`, or `Replace` based on parallel safety and task cancellation.
5. **Set runtime deadlines and retries:** configure `activeDeadlineSeconds`, `backoffLimit`, timeouts, and appropriate backoff.
6. **Design idempotency:** use per-period unique keys, transactions, leases, or fencing tokens if multiple workers may contend.
7. **Design checkpoints:** persist progress durably to resume after restarts or timeouts.
8. **Bound resources:** set requests/limits, concurrency, and batch sizes to avoid overloading dependencies.
9. **Design observability:** record scheduled time, actual start, completion, lateness, retries, and business outputs.
10. **Design cleanup:** retain enough Job history for debugging and ship logs centrally.
11. **Define a missed-schedule runbook:** decide whether to skip, run the latest, or backfill each period.
12. **Rehearse overlaps and failures:** test runs exceeding the interval, Pod kills, controller outages, and recreated Jobs.

## 15. Complete Example: Hourly Data Sync CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: partner-sync
  namespace: integrations
spec:
  schedule: "5 * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 180
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 2400
      ttlSecondsAfterFinished: 86400
      template:
        metadata:
          labels:
            app: partner-sync
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example/partner-sync:3.2.0
              args:
                - "--period=previous-hour"
              env:
                - name: IDEMPOTENCY_SCOPE
                  value: partner-sync
              resources:
                requests:
                  cpu: "250m"
                  memory: "256Mi"
                limits:
                  cpu: "1"
                  memory: "1Gi"
```

In this example:

- The Job is scheduled to run at minute 5 of every hour in UTC.
- If the controller detects a delay exceeding 180 seconds, that run is no longer started.
- `Forbid` skips new schedules when the prior Job has not exited.
- The Job allows up to three failures and a 40-minute active limit.
- Job history retains several recent runs; TTL cleans up Jobs after one day.
- The application must determine the prior hour window itself, store per-period idempotency keys, and support safe retries.

Values in this example are starting points for discussion, not optimal settings for every workload. Tune them based on runtimes, source data latency, quotas, downstream rate limits, and acceptable business delay.

## 16. Hands-On Labs

### Lab 1: Observing Missed Schedules

Create a lab CronJob running every minute with a `startingDeadlineSeconds` short enough for testing. Suspend the CronJob for several minutes, then unsuspend it. Observe which Jobs are created, events, and `lastScheduleTime`.

Answer: Does Kubernetes recreate a separate Job for every missed minute? How does the deadline affect which runs are considered?

### Lab 2: Comparing `concurrencyPolicy`

Create a CronJob running every minute whose program sleeps for 90 seconds. Test `Allow`, `Forbid`, and `Replace` sequentially in a lab namespace. Observe active Job counts, terminating Pods, missed schedules, and log impact.

Answer: Which policy permits overlap? Why does `Replace` not mean the old process stops instantaneously?

### Lab 3: Handling Duplicate Jobs Idempotently

Write a lab task that records one result keyed by `task-name + period`. Create two Jobs for the same period, then ensure the database records only one business outcome. Try stopping the Pod after commit but before the Job reports Complete, and let the Job retry.

Answer: Why is Job UID unsuitable as an idempotency key for a business period?

### Lab 4: Retries and Active Deadlines

Create a Job that experiences transient failures before self-recovering, configured with `backoffLimit` and `activeDeadlineSeconds`. Observe retry timing and final status. Next, introduce a deterministic failure to see whether retries help.

### Lab 5: Backfilling a Time Range

Create a list of missing data periods in the lab. Write a command or Job parameterized by `period_start`/`period_end` that processes each period with bounded concurrency and idempotency keys. Reconcile results after re-running.

## 17. Operations Checklist

- [ ] Are schedule and timezone explicitly defined?
- [ ] Are CronJob controller precision limits and Pod startup delays understood?
- [ ] Does `startingDeadlineSeconds` align with acceptable lateness?
- [ ] Have the 100+ missed-schedules limit and suspend/unsuspend behavior been accounted for?
- [ ] Is there a runbook deciding whether to skip, run latest, or backfill each period?
- [ ] Does `concurrencyPolicy` fit the runtime and overlap tolerance?
- [ ] Is it understood that `Forbid` skips schedules rather than queuing all runs?
- [ ] Is Job cancellation handled safely if using `Replace`?
- [ ] Are `backoffLimit`, `activeDeadlineSeconds`, and timeouts appropriate?
- [ ] Does the Job use per-period idempotency keys and duplicate-prevention mechanisms?
- [ ] Do leases/locks have expiries, heartbeats, and fencing where needed?
- [ ] Are checkpoints in place to resume after restarts or retries?
- [ ] Do resource requests/limits and parallelism protect dependencies?
- [ ] Are schedule lateness, start delay, runtime, failures, and overlaps observed?
- [ ] Do Job history/TTL retain sufficient diagnostic data and are logs shipped centrally?
- [ ] Have controller outages, Pod failures, missed schedules, and duplicate executions been rehearsed in a lab?

Learners master this topic when they can explain why a CronJob may run late or miss schedules, select appropriate `startingDeadlineSeconds` and `concurrencyPolicy`, and design Jobs resilient to retries and duplicate execution. The goal is ensuring every business period is processed under control, remains observable, catches up safely, and generates no duplicate side effects during cluster or process failures.
