# Distinguishing Long-Running Services from Run-to-Completion Jobs

In a Kubernetes cluster, some workloads must run continuously to serve requests, while others only need to perform a single task and exit. A backend API, web server, or continuously polling message worker is typically a long-running process. Generating an end-of-day report, processing a batch of data, running a migration, or sending scheduled emails are finite tasks.

These two workload types have different lifecycle goals. Kubernetes typically uses a Deployment (or StatefulSet/DaemonSet depending on application characteristics) to keep long-running processes alive; uses a Job to run one or more Pods until a task completes; and uses a CronJob to create Jobs on a schedule. A Kubernetes Service is a networking resource that provides a stable access address for selected Pods, not a process lifecycle controller.

## 1. Two Workload Types, Two Operational Goals

| Characteristic | Long-Running Service | Finite Job |
| --- | --- | --- |
| Goal | Always have processes ready to serve or process continuously | Complete a defined task |
| Lifecycle | Continues running until updated, scaled, or stopped | Starts, performs work, exits with success or failure |
| Common controllers | Deployment, StatefulSet, DaemonSet | Job, CronJob |
| Evaluation | Ready replicas, availability, latency, error rate, throughput | Completion count, Complete/Failed status, duration, and output |
| When a Pod terminates | Controller creates a replacement Pod to maintain replica count | Job controller decides whether to retry or create another Pod |
| Receiving traffic | Usually via Service, Ingress, or Gateway | Usually needs no Service; can use a queue, object storage, or API to receive/send data |
| Examples | Web API, frontend, database member, continuously running message consumer | Data export, batch processing, migration, cleanup, scheduled tasks |

The key distinction is the **completion condition**. A long-running service is considered healthy when its process continues running and is able to serve traffic. A Job is considered successful when its task has completed according to the Job's completion criteria, including when the container exits with code `0`.

### Do Not Confuse a Kubernetes Service with a Long-Running Service

In Kubernetes, a `Service` is a core/v1 API object that provides a stable endpoint and distributes connections to Pods matching its selector. A Service does not start processes and does not maintain replica counts on its own. A Deployment/StatefulSet manages Pods; a Service provides network access to those Pods.

For example, a long-running API typically has both a Deployment and a Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example.com/shop/catalog-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Deployment maintains three Pods; the Service selects Pods with the label `app: catalog-api` and provides a stable access address. If a Pod is replaced, the Service continues selecting the matching Ready endpoints.

## 2. Deployments Are for Continuously Running Processes

A Deployment describes the desired state of a group of stateless Pods. The controller creates a ReplicaSet, and the ReplicaSet maintains the number of Pods according to `spec.replicas`. When a container exits in a Pod with `restartPolicy: Always`, kubelet restarts the container; when a Pod is deleted, the ReplicaSet can create a new Pod.

A long-running process typically:

- Runs a continuous server or worker loop.
- Exits only when receiving a stop signal, an unrecoverable error, or during replacement in a rollout.
- Has a readiness probe to signal when it is ready to receive requests.
- Has a liveness probe when needed to detect a hung process that can recover via restart.
- Handles `SIGTERM` and graceful shutdown to stop accepting new work, finish in-flight requests, and close resources.

A Deployment typically uses `restartPolicy: Always`; this is the only value accepted for the Pod template of a Deployment, StatefulSet, and DaemonSet. Even if a server application exits successfully with code `0`, kubelet still restarts the container because the controller expects the process to keep running.

If a worker continuously receives and processes messages indefinitely, it can also be a long-running process even without opening an HTTP port. That worker typically runs in a Deployment and may not need a Kubernetes Service if it connects outbound to the message broker.

## 3. Jobs Are for Tasks with an Endpoint

A Job creates and manages Pods to complete a task. When the required number of successful completions is reached, the Job transitions to the Complete state. If failed attempts exceed the limit or execution time exceeds the deadline, the Job may transition to Failed.

Example of a one-off report-generation Job:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: daily-report
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: example.com/analytics/report:2.0
          args: ["--date", "yesterday"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

In this example:

- `completions: 1` requires one successful completion.
- `parallelism: 1` allows at most one Pod running concurrently.
- `backoffLimit: 3` limits the number of allowed failures before the Job is marked Failed under the Job controller's retry mechanism.
- `activeDeadlineSeconds: 900` limits the total time the Job is allowed to stay active; the deadline takes precedence over continuing retries.
- `restartPolicy: Never` lets the Pod terminate after a single run, after which the Job controller can create another Pod if a retry is needed.

When the program completes successfully, the container exits with code `0` and the Job records a completion. There is no need to keep the container running just to prove the task finished.

## 4. Job Completions, Parallelism, and Processing Patterns

A Job has two main fields to describe the amount of work:

- `completions`: the required number of successful completions. If omitted, behavior depends on the Job pattern; for a work queue Job, a fixed completion count is not set.
- `parallelism`: the maximum number of Pods that can run concurrently. The default value is 1.

Common patterns:

| Pattern | `completions` | `parallelism` | Meaning |
| --- | ---: | ---: | --- |
| Single task | 1 | 1 | One Pod performs one task |
| Multiple independent work items | N | P | Requires N successful completions, with at most P Pods running concurrently |
| Work queue | Omitted | P | Workers pull tasks from a queue; the Job completes when the work queue completion condition is met |

### Fixed Completion Count

For example, suppose 100 data shards must be processed, with each Pod processing one shard. You can use `completions: 100` and `parallelism: 10`. The Job controller creates at most 10 active Pods at once, then continues creating Pods until 100 successful completions are reached or the Job fails.

For ordered tasks or tasks that need to know which shard is being processed, you can use `completionMode: Indexed` (`batch/v1` API) so each Pod receives a completion index. The application can use that index to identify the slice of data to process. Writes keyed by index must be idempotent because an index may be retried after a failure.

### Work Queue

In the work queue model, workers pull items from a shared queue and process them until the queue is empty. No fixed `completions` is set; `parallelism` determines the number of concurrent workers. For this type of Job, once one Pod exits successfully, the Job controller considers the Job complete and terminates the remaining Pods. Therefore, the application must ensure a worker exits with code `0` only when the overall completion condition has been met—for example, when the queue is truly drained and no items remain in flight. The application or queue must manage item distribution, acknowledgement, visibility timeout, and handling items abandoned by a worker.

The Job controller does not know which individual business items have been processed. It only observes Pod status and completion conditions. Queue workers must ensure items are not lost and that repeated processing does not cause incorrect side effects.

## 5. Job Restart Policy and Retries

A Job accepts `restartPolicy: Never` or `OnFailure`:

| Policy | Behavior | What to Observe |
| --- | --- | --- |
| `Never` | When the container exits, the Pod terminates; the Job controller can create a new Pod for the next attempt | Easy to keep failed Pods to inspect logs and exit codes; each attempt usually has its own Pod |
| `OnFailure` | Kubelet restarts the container in the same Pod when the container fails | The Pod may remain in Running state while the container restarts; restart count increases |

The Job controller uses exponential backoff between failed attempts. By default, `backoffLimit` is typically 6 if unspecified; wait time increases exponentially up to a cap. When the limit is reached, the Job transitions to Failed. Exact values and failure counting conditions depend on the restart policy and Pod failure type.

Retries are suitable for transient errors such as brief timeouts to an external API or temporary node disconnection. Retries do not fix deterministic errors such as wrong arguments, missing Secrets, missing permissions, or nonexistent images.

### Idempotency and Side Effects

A Job can be re-run after an error, node failure, or timeout. A previous run may have written partial data before failing. Therefore, tasks should be safe to execute repeatedly:

- Use a unique key or idempotency key for each task.
- Write results within a transaction or an explicit commit mechanism.
- Use checkpoints to resume from completed portions.
- Mark item processing status in a database or queue.
- Never issue duplicate payments, emails, or write operations simply because a Pod was retried.

If a task cannot be made idempotent, design a reconciliation and recovery step to determine what work was already completed before re-running.

## 6. Deadlines, Retry Limits, and Cleanup

A production Job typically needs limits on both attempt count and execution time:

| Field | Effect |
| --- | --- |
| `backoffLimit` | Limits the number of allowed failures before the Job is marked Failed |
| `activeDeadlineSeconds` | Limits the overall active duration of the Job; the deadline takes precedence over the retry budget |
| `ttlSecondsAfterFinished` | Instructs the TTL controller to delete the Job after a duration once the Job is Complete or Failed |
| `completions` | Required number of successful completions |
| `parallelism` | Maximum number of Pods running concurrently |

Example of a Job with a deadline and automatic cleanup after completion:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reconcile-inventory
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: example.com/warehouse/reconcile:1.4
```

The TTL controller must be enabled in the cluster to perform cleanup. TTL only controls the lifecycle of the Job object after completion; it is not a backup mechanism for logs or business outputs. Send logs, metrics, and results to appropriate storage/observability systems before the Job is cleaned up.

CronJob also has `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` to limit how many finished Jobs are retained. This is CronJob's history management mechanism, distinct from per-Job TTL-after-finished.

## 7. CronJob: Creating Jobs on a Schedule

CronJob is a controller that creates Jobs based on a cron schedule expression. It is suited for periodic reports, data synchronization, cleanup, backups, or batch tasks running hourly/daily/weekly.

Example running a synchronization task daily at 02:15 Vietnam time:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-sync
  namespace: operations
spec:
  schedule: "15 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example.com/operations/sync:1.2
              args: ["--mode", "nightly"]
```

`timeZone` is stably supported since Kubernetes 1.27. On older clusters, check the API version and the timezone of `kube-controller-manager`; do not use `TZ` or `CRON_TZ` in the `schedule` field to override the timezone. The cron expression in the example runs at 02:15 daily in the `Asia/Ho_Chi_Minh` timezone.

### Key Schedule Fields

| Field | Meaning |
| --- | --- |
| `schedule` | Cron expression defining when to create Jobs |
| `timeZone` | Timezone used to interpret the schedule, if supported by the version |
| `startingDeadlineSeconds` | Maximum allowed delay to create a missed Job |
| `concurrencyPolicy` | How to handle when a previous Job is still running at the next scheduled time |
| `suspend` | Temporarily pauses creating new Jobs from the schedule |
| `successfulJobsHistoryLimit` | Number of finished successful Jobs retained |
| `failedJobsHistoryLimit` | Number of finished failed Jobs retained |

### ConcurrencyPolicy: Allow, Forbid, and Replace

| Value | Behavior When Previous Job Is Still Running | When Appropriate |
| --- | --- | --- |
| `Allow` | Still creates a new Job; multiple runs may overlap | Independent tasks that can safely run in parallel |
| `Forbid` | Skips the new schedule if the previous Job is still active | Tasks that must not run concurrently |
| `Replace` | Terminates the currently running Job and creates a new one | The newer run must replace the old run per business requirements |

`Forbid` does not wait for the old Job to finish and then automatically catch up on all skipped schedules. A skipped schedule counts as a missed schedule; whether it is still created within limits depends on `startingDeadlineSeconds` and how the controller evaluates missed schedules.

`Replace` can interrupt running work. The application must handle termination and checkpointing to avoid losing completed work. Do not use `Replace` if the running task has long transactions or non-rollbackable side effects.

### Missed Schedules and Starting Deadline

The CronJob controller does not guarantee creating a Job at the exact second of the schedule. The control loop can lag when the control plane is busy or the controller is temporarily paused. If a schedule is missed, `startingDeadlineSeconds` determines the time window during which the controller is still allowed to create that Job.

If this field is unset, the controller may look back across a longer span for missed schedules; if there are too many missed schedules (more than 100) since the last scheduled time, the controller does not create the Job and records an event to avoid creating a sudden burst of catch-up work. If `startingDeadlineSeconds` is set, only schedules within that window are counted. Setting a value too small, especially below the controller's check interval, may cause schedules to be skipped.

CronJob may create duplicate Jobs or miss a Job in rare situations, such as controller restarts or untimely API state updates. Therefore, programs launched by a CronJob must be idempotent and never rely on the assumption that "each schedule is guaranteed to run exactly once."

## 8. Suspending and Manually Testing a CronJob

You can pause creating new Jobs with `spec.suspend: true`. This does not automatically delete currently running Jobs; existing Jobs continue according to their configuration.

```bash
# Pause the schedule
kubectl patch cronjob nightly-sync -n operations \
  --type=merge -p '{"spec":{"suspend":true}}'

# Re-enable the schedule
kubectl patch cronjob nightly-sync -n operations \
  --type=merge -p '{"spec":{"suspend":false}}'

# Manually create a Job from the CronJob template for testing
kubectl create job nightly-sync-manual \
  --from=cronjob/nightly-sync -n operations
```

A manually created Job is a separate object and is not counted as an automated scheduled run. Use a distinct name to avoid confusion with Jobs created by the CronJob controller.

## 9. Scheduling and Resources for Background Jobs

Job Pods are scheduled by the scheduler like regular Pods. If CPU/memory requests are too large or if affinity, taints/tolerations, or topology constraints do not match, a Job can stay Pending without the task ever starting.

When designing batch workloads:

- Declare CPU/memory requests so the scheduler places Pods appropriately.
- Set appropriate limits so a single batch task does not consume an entire node.
- Choose `parallelism` according to the capacity of databases, queues, storage, and dependent APIs.
- Use a lower priority than request-serving workloads if the batch task can be deferred.
- Consider `activeDeadlineSeconds` to prevent Pods from hanging indefinitely.
- Monitor image pulls, volume mounts, and scheduler wait time.

Do not set a very high `parallelism` just because there are many shards. A hundred concurrent Pods can overload a database, object storage, or external API. Concurrency must be bounded at both the Kubernetes layer and the application layer.

### Input Data and Outputs

Jobs typically read data from object storage, databases, queues, or PVCs; outputs can be written to databases, object storage, or reporting systems. Do not rely on the container's writable layer to persist results after the Pod terminates.

`emptyDir` is suitable for temporary files within a single Pod. If multiple Pods need to share data, use object storage, a database, a queue, or a volume with an appropriate access mode. If a Job needs to retain data across retries or Pod replacements, use durable storage or external checkpoints outside the Pod.

### Jobs and Service Discovery

A Job Pod can call other Services in the cluster like a regular client. However, a Job itself usually does not need a Service to receive client requests. If a Job needs to be controlled or report progress, it can send status to an API, queue, database, or observability system rather than keeping an HTTP port open just to keep the Pod alive.

## 10. Jobs, CronJobs, and Retryable Errors

Job retries are only useful when a subsequent attempt has a chance of succeeding. Distinguish the root causes:

| Error | Retryable? | Recommended Action |
| --- | --- | --- |
| Brief dependent API timeout | Yes, with backoff and overall timeout | Retry with jitter, cap attempt count, and maintain idempotency |
| Temporary node disconnection | Yes | Let the controller create a replacement Pod; verify intermediate data |
| Registry temporarily unreachable | Yes | Check registry health and let kubelet/controller retry with backoff |
| Invalid command arguments | Usually no | Fix args or manifest before re-running |
| Missing or expired Secret/credential | No until credential changes | Reissue credential and update workload |
| RBAC/IAM denied | No unless permissions change | Grant proper least-privilege permissions or fix identity |
| Invalid input data schema | Usually no | Fix data or validation logic; do not loop indefinitely |
| Overloaded database | Yes, with caution | Use backoff, limit parallelism, and reduce pressure on the dependency |

A Job can be recreated or re-run after fixing the error. However, if the previous run already produced partial results, a checkpoint or cleanup/reconciliation procedure is needed before restarting.

## 11. Observability and Operations

For long-running services, focus on availability and serving quality. For Jobs/CronJobs, focus on completion, duration, retry counts, and business outputs.

| Area | Metrics/States to Monitor |
| --- | --- |
| Deployment/service | Desired/available replicas, Ready Pods, request rate, latency, error rate, restart count |
| Job | Active, Succeeded, Failed, duration, retry count, exit code, and task outcome |
| CronJob | LastScheduleTime, LastSuccessfulTime, missed schedules, active Jobs, and success/failure history |
| Dependencies | Queue backlog, database connections, API error rate, storage latency, and quotas |
| Cluster | Pending Pods, node pressure, image pulls, volume attach/mount, and allocatable resources |

Commonly used commands:

```bash
# Observe a long-running service
kubectl get deployments,pods,services -n commerce
kubectl rollout status deployment/catalog-api -n commerce

# Observe Jobs
kubectl get jobs,pods -n operations
kubectl describe job daily-report -n operations
kubectl logs job/daily-report -n operations

# Observe CronJobs and scheduled runs
kubectl get cronjobs -n operations
kubectl describe cronjob nightly-sync -n operations
kubectl get jobs -n operations --sort-by=.metadata.creationTimestamp

# Inspect namespace events
kubectl get events -n operations --sort-by=.metadata.creationTimestamp
```

Job Pod logs can be lost once the Pod/Job is cleaned up. For critical tasks, ship logs and outputs to centralized storage; do not rely on keeping Pods indefinitely for lookup.

## 12. Common Misconceptions

- **A Kubernetes Service keeps the server running continuously:** False. A Service only provides a network endpoint; a Deployment or another controller manages the Pods.
- **A Job is just a Deployment with one replica:** False. A Job has completion criteria and retries; a Deployment maintains a continuously running replica count.
- **Container exit code `0` always deletes the Pod immediately:** A Job can record completion; Pod/Job objects are still retained for observation according to cleanup policies.
- **A Job always runs exactly once:** False. Retries, node failures, or CronJob scheduling can cause code to run again; applications require idempotency.
- **`backoffLimit` is a maximum duration:** False. It limits the number of failed attempts; `activeDeadlineSeconds` limits overall active duration.
- **`parallelism` is the required completion count:** False. `parallelism` limits how many Pods run concurrently; `completions` is the required number of successful runs.
- **CronJob guarantees exact and unique scheduled execution:** False. The controller may lag, miss, or create duplicate Jobs in certain situations.
- **`Forbid` automatically catches up on all skipped schedules:** False. It skips new schedules while the previous Job is still running; missed schedules are subject to deadline rules and limits.
- **Deleting Jobs is the only way to stop a CronJob:** False. Use `suspend` to stop creating new Jobs; handle currently running Jobs separately.
- **Increasing parallelism always shortens total runtime:** False. Dependencies can overload, the scheduler may lack capacity, or lock contention can increase total duration.
- **Output written to the container filesystem persists after the Job ends:** False. Write outputs to appropriate storage before the Pod is cleaned up.

## Self-Check

**Scenario 1:** An API must always have three replicas ready to serve requests. Should you use a Deployment, Job, or CronJob? Why is a Kubernetes Service also needed?

**Scenario 2:** A task needs to process 50 shards, with at most 5 shards running concurrently. Choose `completions`, `parallelism`, and explain the Job completion condition.

**Scenario 3:** A Job fails three times with the same `Forbidden` error. Why will increasing `backoffLimit` not solve the problem? What should be checked?

**Scenario 4:** A CronJob runs every 10 minutes, but the previous run takes 25 minutes. Compare the behavior of `Allow`, `Forbid`, and `Replace`.

**Scenario 5:** A CronJob sends daily emails. The controller might create a duplicate Job in a rare situation. How can you prevent sending the same email twice?

**Scenario 6:** A Job is Complete, but logs and outputs must be kept for 30 days. Should you rely solely on `ttlSecondsAfterFinished`?

Suggested answers:

1. Use a Deployment with `replicas: 3` to maintain the long-running processes. A Kubernetes Service provides a stable address and selects Ready endpoints for clients.
2. Use `completions: 50`, `parallelism: 5`. The Job must achieve 50 successful completions and run no more than 5 Pods concurrently.
3. `Forbidden` is a deterministic permission error; retrying with the same ServiceAccount will not change the outcome. Check the Pod identity, Role/RoleBinding, namespace, API resource, and required verbs.
4. `Allow` creates overlapping new Jobs; `Forbid` skips the new schedule while the previous Job is still running; `Replace` terminates the old Job and creates a new Job. Choose based on whether the task is safe to overlap or be interrupted.
5. Use an idempotency key or a table recording sends per day/recipient, transaction/outbox, and check status before sending. Do not rely on the assumption that CronJob runs exactly once.
6. No. TTL only cleans up Job/Pod objects; logs and outputs must be shipped to a storage system with 30-day retention before cleanup.

Choose the controller according to the task's completion condition. Long-running services must be kept alive and able to receive traffic; Jobs must exit upon completion; CronJobs create Jobs on a schedule. Combine bounded retries, deadlines, appropriate concurrency, idempotency, and external result storage so background tasks operate safely.
