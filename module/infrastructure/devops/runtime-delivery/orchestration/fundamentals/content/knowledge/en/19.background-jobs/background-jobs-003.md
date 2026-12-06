# Handling Failures, Retries, and Runtime Limits

## 1. Why Do Background Tasks Need Retry and Timeout Policies?

Background tasks typically process work outside direct user requests: generating reports, syncing data, sending notifications, processing files, running migrations, or consuming messages from queues. These tasks can be long-running, execute in parallel, and fail due to network issues, dependencies, input data, or node resources.

When a task fails, the system must decide whether to retry or stop. When a task runs too long, the system must enforce a time limit to free resources and prevent a single run from occupying a worker indefinitely. Retries and timeouts must be designed together:

- Retries help overcome transient errors.
- Backoff avoids generating too many attempts in a short window.
- Timeouts bound the duration of a single attempt or the entire task.
- Idempotency ensures re-runs do not cause duplicate side effects.
- Monitoring and logging help determine which errors should be fixed, retried, or routed to a separate handling queue.

Kubernetes provides Jobs and CronJobs to orchestrate finite or scheduled tasks. The controller manages Pods, completion counts, and certain retry policies. Business logic—such as retrying an API call, acknowledging messages, preventing duplicate writes, and handling malformed data—still belongs to the application or queue system.

## 2. Classify Errors Before Deciding to Retry

Not every error should be retried. An effective policy classifies errors by their likelihood of self-recovery:

| Error Category | Examples | Typically Appropriate Action |
| --- | --- | --- |
| Transient error | Short network timeout, HTTP 503, database failover, temporary rate limit | Bounded retry with backoff and jitter |
| Configuration error | Missing environment variable, wrong endpoint, expired credential | Stop and fix configuration; continuous retries rarely help |
| Data error | Corrupted file, invalid schema, record missing required fields | Mark data error, route to quarantine queue or require manual handling |
| Resource error | OOM, insufficient CPU, disk full, Pod unschedulable | Investigate capacity/requests/limits; retry only if root cause can resolve |
| Logic error | Unhandled exception, invariant violation, code bug | Stop or cap retries; fix application before re-running |
| Prolonged outage | Extended dependency disconnect, target service down | Longer backoff, circuit breaker, or pause consumer |

Retrying a permanent error only increases load and cost. For example, a malformed file will not become valid after five retries. Conversely, a brief 503 error may succeed if retried after a short wait.

Identify retryable errors using explicit error codes or exception types. Avoid a blanket "retry all errors" rule when the application can distinguish data, authentication, and infrastructure errors.

## 3. Job: Orchestrating a Finite Task

A Job is a `batch/v1` API resource that creates one or more Pods to complete a specified number of successful runs. Once enough completions are achieved, the Job transitions to a complete state. If a Pod fails, the Job controller can create another Pod according to its retry policy.

Key fields:

- `completions`: required number of successful completions.
- `parallelism`: maximum number of Pods allowed to run concurrently.
- `backoffLimit`: number of allowed failures before the Job is marked Failed.
- `activeDeadlineSeconds`: limit on total time the Job is allowed to remain active.
- `restartPolicy`: how kubelet handles exited containers in a Job Pod; typically `Never` or `OnFailure`.
- `ttlSecondsAfterFinished`: duration to retain the Job after completion before the TTL controller cleans it up.

A Job can run a single Pod or multiple Pods. For example, `completions: 5` and `parallelism: 2` requires five successful completions, with at most two Pods active simultaneously. If one Pod fails, the controller can create another Pod to reach the desired completion count.

### 3.1. Simple Job Example

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
  namespace: production
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 4
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: registry.example.com/report-worker:2.1.0
          args: ["--date", "2026-12-01"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

This Job requires one successful run, permits up to four failures under the backoff policy, and caps active duration at 30 minutes. After the Job ends, the TTL controller can delete the Job after 24 hours. This retention gives operators a window to inspect status and events; logs must be shipped to centralized storage if longer retention is needed.

`backoffLimit` does not mean the Job is guaranteed to run exactly five times. It is the failure threshold the controller uses to decide when to stop. Scheduling errors, image pull delays, Pod states, and deadlines can all influence the actual number of executions.

## 4. Job Retries vs. Container Restarts

Jobs have two common failure-handling layers:

- Kubelet restarts the container in the same Pod under `restartPolicy: OnFailure`.
- The Job controller creates a new Pod after a Pod fails according to the Job policy.

These two mechanisms differ in observable behavior and how failures are counted.

| `restartPolicy` | Behavior on Non-Zero Container Exit | Typical Observations |
| --- | --- | --- |
| `Never` | Pod ends in Failed; Job controller can create a new Pod | Multiple Pods with different UIDs across attempts |
| `OnFailure` | Kubelet restarts the container in the same Pod | Pod may keep its UID; restart count increments |
| `Always` | Invalid for Job Pod templates | Job requires `Never` or `OnFailure` |

With `OnFailure`, a container can restart multiple times inside the same Pod; these restarts count toward the Job's backoff calculation. With `Never`, each failed Pod is a separate object that the Job controller can replace. `Never` generally makes individual attempts easier to inspect and is also required when configuring `podFailurePolicy`.

The choice depends on diagnostic needs and application behavior. If keeping the same Pod to inspect previous container logs is convenient, `OnFailure` can work, though you must track restart counts and backoff. If you want each attempt to have its own Pod, use `Never`.

## 5. Backoff: Increasing Wait Times Between Attempts

If a Job fails repeatedly and the controller creates new Pods immediately, the cluster can suffer a retry storm. Each new attempt hits the failing dependency again, worsening overload and prolonging the outage.

The Job controller uses exponential backoff for retries. The wait typically starts around 10 seconds, doubles across attempts, and caps around 6 minutes. This is the controller's delay; do not treat it as an exact timing guarantee for every run, as scheduling latency, cluster state, and other conditions still apply.

Illustrative example:

| Failure Attempt | Estimated Wait Before Next Attempt |
| ---: | ---: |
| 1 | 10 seconds |
| 2 | 20 seconds |
| 3 | 40 seconds |
| 4 | 80 seconds |
| 5 | 160 seconds |
| Subsequent attempts | Grows up to a cap of ~6 minutes |

Backoff reduces pressure but does not replace an application-level retry policy. When multiple independent workers retry the same dependency, add jitter (random variance) at the application or queue layer so clients do not retry at the exact same instant.

## 6. Limiting Attempts with `backoffLimit`

`backoffLimit` sets the number of failures a Job tolerates before transitioning to Failed. The default is 6 if unspecified. Set `backoffLimit: 0` when you do not want the Job controller to retry after a Pod failure; larger values suit tasks prone to transient errors that still need an upper bound on attempts.

Base the threshold on:

- Observed transient error rate.
- Duration per attempt and total deadline.
- Cost of a re-run.
- Side effects if a previous attempt completed partial work.
- Load the dependency can tolerate when multiple Jobs retry.

Do not set a massive `backoffLimit` to "ensure it eventually succeeds." If the error is a misconfiguration or invalid data, the Job will waste resources for a long time without ever being able to complete.

### 6.1. Distinguishing Pod Failures from Task Failures

A Pod can fail due to node loss, image pull errors, OOM, or a process exiting with a non-zero code. These causes do not carry the same business meaning. For example, a Pod disrupted by node maintenance may be retried; a process returning exit code 42 due to rejected input data may need to stop the Job immediately.

`podFailurePolicy` lets a Job classify specific Pod failure conditions to decide `FailJob`, `Ignore`, or `Count`. This feature requires `restartPolicy: Never`; availability depends on the cluster's Kubernetes version.

Illustrative example: exit code 42 is a non-retryable data error, while a Pod marked with a disruption condition can be ignored when counting backoff:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-records
spec:
  backoffLimit: 5
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: importer
          operator: In
          values: [42]
      - action: Ignore
        onPodConditions:
          - type: DisruptionTarget
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: registry.example.com/importer:1.0.0
```

Rules are evaluated in order; when a rule matches, its action is applied. If no rule matches, the failure is counted using default behavior. `FailJob` terminates the Job immediately; `Ignore` does not increment the backoff counter for matching failures; `Count` counts the failure toward the limit. Align exit codes consistently with the application and verify cluster API support before deploying.

## 7. `activeDeadlineSeconds`: Limiting Active Job Duration

`activeDeadlineSeconds` sets an overall time limit during which a Job is allowed to stay active. Once exceeded, the Job controller marks the Job failed with a deadline-related reason and terminates running Pods according to Kubernetes procedures.

Key points to remember:

- The deadline applies to the Job's active duration, including wait times and retries across the Job's lifecycle.
- `activeDeadlineSeconds` takes precedence over `backoffLimit`: if the deadline expires before the failure limit is reached, the Job is still terminated.
- This is a Job-level limit, not a timeout for individual HTTP requests or statements inside the application.
- A Job hitting its deadline does not guarantee external processes stop instantaneously; Pods must go through termination and the application must handle stop signals.

For example, a Job has `activeDeadlineSeconds: 900` and `backoffLimit: 10`. If total active time exceeds 15 minutes, the Job terminates even if the retry budget has not been exhausted.

### 7.1. Job Timeouts vs. Application Timeouts

A task can have multiple timeout layers:

| Layer | Mechanism | Purpose |
| --- | --- | --- |
| Client request | HTTP/gRPC client timeout | Limits how long a client waits for a response |
| Application | Operation deadline or context deadline | Limits execution time for a single business operation |
| Dependency | Database query timeout, API timeout, socket timeout | Prevents a dependency call from waiting indefinitely |
| Entire Job | `activeDeadlineSeconds` | Limits the overall Job lifecycle, including retries |
| CronJob | `startingDeadlineSeconds` | Limits allowed delay when starting a missed schedule |
| Pod termination | `terminationGracePeriodSeconds` | Time a process has to exit after receiving a termination signal |

Timeouts must be designed in relation to one another. For instance, if a Job has a 20-minute deadline, each external API call should have a shorter timeout and the overall processing budget must leave room for cleanup. A dependency timeout should never exceed the remaining business operation budget.

A timeout only limits wait time or requests cancellation. It does not automatically roll back transactions already committed in external systems. When a client times out after the server already executed the operation, a retry can cause duplicate writes unless an idempotency key is used.

## 8. Applications Must Handle Termination Signals Gracefully

When a Job is deleted or exceeds its deadline, Kubernetes sends a termination signal to containers via the runtime. Typically, the process receives `SIGTERM` and has `terminationGracePeriodSeconds` to wrap up before being forcibly killed.

The application should:

1. Stop accepting new work.
2. Finish or checkpoint in-flight work if possible.
3. Commit state or acknowledge messages in the proper order.
4. Close connections, files, and resources.
5. Exit before the grace period expires.

If a process ignores `SIGTERM`, deadlocks, or takes too long cleaning up, kubelet can forcibly kill the container once the grace period ends. Thus, Job timeouts must coordinate with shutdown duration and checkpoint recovery capabilities.

## 9. CronJob: Running Jobs on a Schedule

CronJob creates Jobs according to a cron schedule. Each scheduled run creates a separate Job; that Job then applies `backoffLimit`, `activeDeadlineSeconds`, and `restartPolicy` like any standard Job.

Key fields:

- `schedule`: cron expression defining run times.
- `timeZone`: timezone applied to the schedule if specified and supported by the cluster.
- `startingDeadlineSeconds`: window allowing late Job creation if a schedule was missed.
- `concurrencyPolicy`: how to handle when the previous run is still active.
- `suspend`: pauses creating new scheduled Jobs.
- `successfulJobsHistoryLimit` and `failedJobsHistoryLimit`: number of successful/failed Jobs retained in history.

### 9.1. CronJob Example

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
  namespace: production
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 600
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 3600
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.com/reconciler:1.2.0
              args: ["--mode", "daily"]
```

This CronJob is scheduled to run daily at 02:00 UTC. If the controller misses the trigger time, it will only create the Job late within a 600-second window. `Forbid` prevents creating a new Job if the previous Job from the same CronJob is still running; skipped triggers count as missed schedules. Each Job allows up to three failures and a one-hour deadline.

`startingDeadlineSeconds` is not an execution duration limit. It governs how late a missed schedule is still allowed to start. `activeDeadlineSeconds` is what bounds the active duration of each Job.

The controller counts missed schedules within an evaluation window: from the last scheduled time if `startingDeadlineSeconds` is unset, or within the configured deadline window. If missed schedules exceed 100, the CronJob controller will not create a Job for that cycle and logs an error about too many missed schedules. Adjust deadlines, schedules, or Job runtimes to prevent accumulating missed schedules.

### 9.2. `concurrencyPolicy`

| Value | Behavior | Appropriate Use Case |
| --- | --- | --- |
| `Allow` | Allows Jobs from the same CronJob to overlap; this is the default | Independent runs, partitioned data, or tasks safe to run in parallel |
| `Forbid` | Skips the new run if the previous Job from the same CronJob is still active | Tasks that must not run concurrently or must avoid contention |
| `Replace` | Terminates the running Job from the same CronJob and replaces it with a new Job | Newer run supersedes the old one and the application supports safe stopping |

`concurrencyPolicy` applies only to Jobs created by the same CronJob; it does not lock other Jobs or manually created processes. `Replace` can interrupt in-flight work, so use it only when the task can stop safely and re-run.

Setting `suspend: true` prevents the CronJob from creating future Jobs; it does not automatically stop Jobs already created and running. To stop an active Job, handle that Job separately. When unsuspending, missed schedules may be created immediately if `startingDeadlineSeconds` is unset, or created only if they still fall within the configured deadline window.

### 9.3. CronJob Is Not an Exact Real-Time Scheduler

The CronJob controller tries to create Jobs close to the scheduled time, but Job creation is not an exact-once guarantee per trigger. In some situations, it may fail to create a Job or create more than one Job for the same scheduled time. Tasks must be designed to be idempotent and never assume each schedule runs only once.

If the controller counts too many missed schedules within its check interval, it may refrain from creating new Jobs and emit a warning about missed schedules. `startingDeadlineSeconds`, controller downtime, and `concurrencyPolicy` all affect the outcome.

## 10. Application and Queue Retries vs. Kubernetes Job Retries

Three retry layers are often confused:

| Retry Layer | Performed By | What Is Retried |
| --- | --- | --- |
| Container restart | Kubelet | Container within the same Pod |
| Job retry | Job controller | Pod or Job completion |
| Message retry | Queue/broker and consumer | Unprocessed or unacknowledged message |

If a worker consumes a message and is killed before acknowledging it, the broker may redeliver the message. The Job controller does not manage individual message lifecycles. Conversely, a Job might exit successfully even though an internal message was routed to a dead-letter queue, depending on how the application reports status.

For queue workers, define:

- When is a message acknowledged?
- Which errors are retried, and up to how many attempts?
- What delay and jitter are applied between redeliveries?
- How are permanently failed messages routed to a dead-letter queue (DLQ)?
- Who monitors message age, queue depth, and the DLQ?
- When a worker is terminated, are in-flight messages returned safely?

A DLQ isolates messages that cannot be processed after repeated attempts. It does not fix the data automatically; you need a process to inspect, fix the payload or logic, and replay in a controlled manner.

## 11. Idempotency: Prerequisite for Safe Retries

A run may complete a side effect, only for the Pod to be lost before Kubernetes records the Job as finished. When the Job controller creates a new Pod, the task can run again. Therefore, you cannot assume a Job executes only once from a business standpoint.

An idempotent operation can be executed multiple times without duplicating the final state or business effect. Examples:

- Writing report outputs keyed by `report_date` using upsert instead of inserting a new record each run.
- Sending payment requests with a unique business-issued idempotency key.
- Marking processed messages via a transaction or deduplication table.
- Saving checkpoints by partition or completed data range.
- Using unique constraints to prevent two runs from creating the same business record.

Example processing flow:

```mermaid
flowchart TD
    A[Receive task with job key] --> B[Check processed status]
    B --> C{Already completed?}
    C -- Yes --> D[Return previous result / skip]
    C -- No --> E[Execute side effect with idempotency key]
    E --> F[Commit result and state]
    F --> G[Mark complete]
    E --> H{Error?}
    H -- Transient --> I[Retry with backoff]
    I --> B
    H -- Permanent --> J[Send to DLQ / requires handling]
```

If the side effect occurs in an external system, pass the idempotency key to that system if supported. Otherwise, design a reconciliation mechanism to detect whether the outcome already occurred. Retries alone cannot provide an exactly-once guarantee for a distributed transaction.

## 12. Avoiding Retry Storms and Controlling Load on Dependencies

When a dependency experiences an outage, hundreds of Jobs may fail and retry simultaneously. If every attempt immediately calls the dependency again, the overload worsens. A safe retry policy should combine:

- Bounded attempt counts (`backoffLimit` or application retry limits).
- Exponential backoff to widen wait intervals.
- Jitter to spread retry timestamps across workers.
- Per-call timeouts for dependencies.
- Circuit breakers or pausing consumers when error rates cross a threshold.
- Concurrency limits and rate limits matched to dependency capacity.
- DLQs or quarantine queues for non-retryable erroneous data.
- Alerts on queue age, retry counts, failure rates, and completion duration.

Do not blindly increase `parallelism` to drain a backlog. If the bottleneck is a database or external API, adding Pods can bring the dependency down faster. Scale concurrency based on measured throughput and dependent system resource limits.

## 13. Parallel Jobs and Per-Index Retries

A Job can process multiple data slices using `completions` and `parallelism`. For workloads splittable into independent indexes, Jobs support `completionMode: Indexed`. Each Pod receives a completion index identifying which slice of data to process.

Example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: partitioned-export
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 4
  backoffLimitPerIndex: 2
  maxFailedIndexes: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: registry.example.com/exporter:1.0.0
          command: ["/app/export"]
```

This example illustrates an Indexed Job with 12 work slices, up to four concurrent Pods, and per-index retry limits. `backoffLimitPerIndex` and `maxFailedIndexes` depend on the Kubernetes version supporting those fields; verify cluster API version/feature support. The application must use the index to process a stable partition and ensure re-runs of the same index are idempotent.

Splitting work by index prevents a single failing partition from necessarily discarding results from all other partitions. However, the overall outcome is still governed by Job completion conditions and how the application aggregates successful and failed slices.

## 14. Retaining History and Cleaning Up Jobs

Finished Jobs can remain to support inspecting statuses, Pod conditions, and events. Without cleanup, a cluster can accumulate many terminated Jobs and Pods.

Two common mechanisms:

- `ttlSecondsAfterFinished` on a Job: the TTL-after-finished controller deletes the Job and dependent Pods after a set duration once the Job finishes.
- `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` on a CronJob: limits how many historical Jobs are kept for each outcome.

Choose a retention window long enough for operations teams to investigate errors and reconcile results. Deleting a Job does not guarantee logs were saved; ship logs, metrics, and traces to centralized systems before resources are cleaned up.

## 15. Diagnosing Jobs and CronJobs

Useful commands:

```bash
# View Jobs and completion status
kubectl get jobs -n production
kubectl describe job generate-report -n production

# View Pods created by a Job
kubectl get pods -n production -l job-name=generate-report

# View Pod logs
kubectl logs <pod-name> -n production

# View logs from the previous run if the container restarted in the same Pod
kubectl logs <pod-name> -n production --previous

# View CronJobs and recent Jobs
kubectl get cronjobs -n production
kubectl describe cronjob daily-reconciliation -n production

# Pause scheduled creation of new Jobs
kubectl patch cronjob daily-reconciliation -n production \
  --type merge -p '{"spec":{"suspend":true}}'

# View events sorted by timestamp
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

The `kubectl logs --previous` command is helpful when a container has restarted inside the same Pod, especially with `restartPolicy: OnFailure`. With `restartPolicy: Never`, each attempt typically creates a different Pod, so inspect logs of each Pod belonging to the Job. Once TTL deletes a Pod, only centralized logs retain the data.

### 15.1. Symptoms and Investigation Guide

| Symptom | Possible Causes | What to Check |
| --- | --- | --- |
| Job in Failed state | Exceeded `backoffLimit`, `activeDeadlineSeconds` expired, or `podFailurePolicy` failed the Job | `describe job`, Job conditions, Pod status, and exit codes |
| Job creates no Pods | Quotas, admission, invalid template, or controller/API issue | Events, namespace quotas, Job conditions |
| Pod stuck Pending | Insufficient CPU/memory, unbound PVC, mismatched taint/affinity | `describe pod`, scheduler events, PVCs, and node capacity |
| Pod ImagePullBackOff | Wrong image/tag, registry credentials, or network | Pod events, image reference, and pull secrets |
| Pod OOMKilled | Low memory limit or application memory growth | Container state, memory metrics, requests/limits, and logs |
| Job retries repeatedly with same exit code | Non-retryable config, data, or logic error | Exit code, logs, and error classification; reduce retries or use `podFailurePolicy` |
| Job runs too long | Missing application timeout, hung dependency, or overly generous deadline | Operation timeouts, query timeouts, `activeDeadlineSeconds` |
| CronJob misses schedules | Controller outage, `startingDeadlineSeconds` too short, or prior Job running long with `Forbid` | `describe cronjob`, missed schedules, concurrency policy |
| Overlapping Jobs running | `concurrencyPolicy: Allow` or separate manual Job | Check active Jobs and idempotency |
| Duplicate messages processed | Worker retried before ack or non-idempotent side effects | Consumer logs, ack ordering, idempotency keys, and DLQ |

## 16. Real-World Scenario: Data Sync Job Times Out

Suppose Job `daily-reconciliation` reads 100,000 records from a source system and writes results to a destination database. A run normally takes 20 minutes. During a database failover, several queries time out and the Pod exits with a non-zero code.

A controlled design might look like this:

1. Set per-query timeouts and bound the total duration for processing a single partition.
2. Split data into checkpointed partitions so all 100,000 records do not have to be reprocessed from scratch.
3. Use idempotency keys or record-key upserts so re-runs do not create duplicate records.
4. Configure a finite Job `backoffLimit` and an `activeDeadlineSeconds` larger than expected maximum runtime yet still bounded.
5. Use backoff to give the database time to recover; add jitter if multiple partitions retry independently.
6. Classify invalid data errors as non-retryable and route those records to quarantine.
7. Monitor processing time, partition retry counts, error record rates, and database latency.
8. After the Job completes, ship logs centrally and retain the Job long enough for post-run auditing.

If a Pod is lost after writing partial data but before the Job records completion, a new Pod may re-run the partition. Idempotency and checkpoints ensure the re-run proceeds safely. `backoffLimit` only bounds Job attempt count; it does not prevent duplicate business results.

## 17. Workflow for Designing Retries and Timeouts

When designing a background task, follow this sequence:

1. **Define the unit of work:** a Job, a completion, a partition, or a message.
2. **Classify errors:** transient, data, configuration, resource, and logic errors.
3. **Define retries:** maximum attempts, backoff, jitter, and stopping conditions.
4. **Set layered timeouts:** request, dependency, operation, Job deadline, and shutdown grace period.
5. **Design idempotency:** business keys, deduplication, checkpoints, or transactions.
6. **Bound concurrency:** ensure dependencies can sustain load when multiple Jobs run concurrently.
7. **Define terminal failure handling:** Failed status, DLQ, alerts, or manual intervention workflows.
8. **Define retention:** keep Jobs, Pods, logs, and evidence long enough for investigation.
9. **Test failures:** drop networks, slow down dependencies, kill Pods, send malformed data, and verify re-runs.
10. **Monitor:** retry counts, retry delays, Job duration, deadline exceeded events, failure rates, queue age, and DLQ depth.

## 18. Self-Check Questions

1. How does a Job differ from a Deployment in lifecycle goals?
2. How does `restartPolicy: Never` differ from `OnFailure` in Pod recreation and observing attempts?
3. What does `backoffLimit` limit, and why is it not a timeout?
4. How does exponential backoff help prevent retry storms?
5. How does `activeDeadlineSeconds` interact with `backoffLimit`?
6. How does a CronJob's `startingDeadlineSeconds` differ from a Job's `activeDeadlineSeconds`?
7. How can `Forbid` and `Replace` affect a schedule?
8. Why does CronJob not guarantee creating exactly one Job per scheduled timestamp?
9. How does idempotency handle the scenario where a side effect occurred before the Pod recorded completion?
10. How do Job retries differ from message queue retries?
11. When should data be routed to a DLQ instead of continuing retries?
12. Why must logs be centralized before the TTL controller deletes Jobs and Pods?

Jobs and CronJobs provide orchestration for finite tasks, schedules, retries, and workload-level time limits. Applications must complement this with error classification, per-dependency timeouts, idempotency, checkpoints, and handling for non-retryable results. When these layers are designed together, background tasks can recover from transient errors without causing retry storms, running indefinitely, or recording duplicate side effects.
