# Managing Parallel Executions and Completion Conditions

## Why Do Jobs Need to Manage Execution Count and Parallelism?

Background tasks typically process a finite set of work: generating reports, transforming data, processing images, importing data, running migrations, or performing batch calculations. Unlike services that stay running to accept requests, background tasks need an explicit termination condition: processing a required number of work items, draining a queue, or stopping when a deadline is exceeded.

Kubernetes provides a **Job** to run one or more Pods until a completion condition is reached. The two most important fields are:

- **completions:** the number of successful completions the Job must achieve.
- **parallelism:** the desired number of Pods the Job runs concurrently.

These two fields answer different questions. A Job might need to finish 100 work items while running at most 5 items concurrently. Conversely, a Job processing a queue might not know the total number of items ahead of time; it runs a pool of parallel workers and terminates when a worker confirms the queue is drained.

If these two fields are misconfigured, a Job may terminate too early, spawn too many Pods, consume beyond cluster capacity, or wait indefinitely without reaching its completion condition. You must understand how a Job counts successes, retries on Pod failure, and the limits of execution guarantees to design tasks safely.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners use Jobs to orchestrate background workloads, limit parallelism, define completion counts, select work-partitioning strategies, and diagnose Complete or Failed states.

## What Does a Job Track?

The Job controller observes the state of Pods managed by the Job and adjusts the number of Pods to reach the declared target. A Job does not execute business calculations directly; it creates and monitors Pods, while the containers inside perform the work.

Key fields:

| Field | Meaning |
| --- | --- |
| spec.completions | Number of Pods that must finish successfully for the Job to reach its goal, if specified |
| spec.parallelism | Desired number of Pods running concurrently; defaults to 1 |
| spec.completionMode | How work items are identified: NonIndexed or Indexed |
| spec.backoffLimit | Number of allowed failures before the Job is marked Failed |
| spec.activeDeadlineSeconds | Maximum duration the Job is allowed to stay active before being marked failed |
| spec.template.spec.restartPolicy | Container restart policy inside the Pod; Job only supports Never or OnFailure |
| spec.ttlSecondsAfterFinished | Duration to retain the Job after finishing before the TTL controller cleans it up |

A Job remains active while Pods are still running or before the required completion count is met. Once enough successes are achieved, the Job gets the Complete condition. If failure limits or the deadline are exceeded, the Job gets the Failed condition.

~~~mermaid
flowchart TD
    Job[Job created] --> Controller[Job controller]
    Controller --> Desired[Read completions and parallelism]
    Desired --> Create[Create Pods per parallelism]
    Create --> Work[Container executes work item]
    Work --> Result{How did the Pod exit?}
    Result -->|Success| Count[Count successful completions]
    Result -->|Failure| Retry[Apply retry and backoff]
    Retry -->|Budget remaining| Create
    Retry -->|Limit exhausted| Failed[Job Failed]
    Count --> Enough{Enough completions?}
    Enough -->|Not yet| Create
    Enough -->|Yes| Complete[Job Complete]
~~~

This diagram is a conceptual model. Detailed behavior also depends on the completion mode, failure policies, restart policy, and Kubernetes version.

## Distinguishing completions and parallelism

### completions: How Many Successes Are Needed?

When `completions` is set to an integer N, the Job requires N Pods to finish successfully. A failed Pod does not count toward a successful completion; the Job can create a replacement Pod to retry the work according to its model.

For example, suppose a Job needs to process 20 files. If `completions` is 20, the Job is Complete only after recording 20 successful completions. The total number of attempts may exceed 20 if some Pods fail and are retried.

If `completions` is not declared, Kubernetes defaults the completion target to one successful Pod. In that case, the Job usually ends after a single Pod succeeds.

### parallelism: How Many Pods Run Concurrently?

`parallelism` defines the desired level of concurrency. The default value is 1. If `parallelism` is 4, the Job controller tries to maintain up to roughly 4 Pods actively working concurrently, depending on Pod status, node failures, and control-loop reconciliation.

Parallelism is not a distributed lock and is not an absolute guarantee that at every instant only N business processes are running. In certain failure scenarios or network partitions, an old Pod may not have stopped yet while the controller creates a replacement Pod. Therefore, the application must still remain safe if a work item is reassigned.

Example of a Job processing 20 files with parallelism of 4:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: process-files
  namespace: analytics
spec:
  completions: 20
  parallelism: 4
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: processor
          image: registry.example.com/data/file-processor:v1.0.0
          env:
            - name: INPUT_BUCKET
              value: reports
~~~

The Job requires 20 successful completions and aims to have at most 4 Pods working concurrently. The controller continues creating Pods until `completions` is met or the Job fails according to configured conditions.

### How Do the Two Fields Interact?

| completions | parallelism | Typical Behavior |
| --- | --- | --- |
| 1 | 1 | One successful Pod is enough; sequential single run |
| 10 | 1 | Requires 10 successes, running one Pod at a time |
| 10 | 3 | Requires 10 successes, up to about 3 Pods running concurrently |
| 10 | 10 | Can process all 10 work items simultaneously if the cluster has enough resources |
| Unset | 5 | Work queue pattern; the Job completes once one Pod succeeds |
| 0 | Any | Pauses scheduling new Pods for the Job; inspect running Pods and use suspend if you need to stop the Job procedurally |

For Jobs with a finite `completions` count, the total number of successful completions determines the Complete condition; `parallelism` affects only speed and required resources. Increasing `parallelism` does not reduce the required `completions` count.

## NonIndexed Mode: Pods Process Independent Work Items

By default, Jobs use the **NonIndexed** completion mode. Created Pods do not receive a fixed work-item index from the Job. Each Pod can pull work from a queue, claim unprocessed records, or handle a slice of data according to application logic.

This model fits when:

- Work is dynamically distributed via a queue or data store.
- Each worker pulls an unprocessed unit of work on its own.
- Work items do not need to be tied to a fixed index assigned by the Job.
- The system has mechanisms to mark completion or prevent duplicate processing.

For example, a Job with 5 workers pulls messages from a queue. Once one worker runs out of work and exits successfully, the Job can be considered complete if `completions` is unset. This means the other workers will be terminated when the Job completes; therefore, the queue model must be designed so a worker returns a success code only when the global completion condition has genuinely been reached.

If multiple workers need to keep running together until the queue is drained, each worker must coordinate with the queue system or a coordinator. A worker should not exit successfully just because it temporarily failed to receive a message while other messages are still in flight or about to reappear.

Example of a worker queue Job:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: image-queue-workers
  namespace: media
spec:
  parallelism: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.com/media/queue-worker:v2.0.0
          env:
            - name: QUEUE_NAME
              value: image-transforms
            - name: EMPTY_QUEUE_POLICY
              value: exit-only-when-drained
~~~

This example leaves `completions` unset, so the Job uses the queue model. One successful Pod can cause the Job to be marked complete and terminate the remaining Pods. Worker behavior must coordinate so that the first Pod exiting successfully means the queue has finished draining, not merely that the queue was momentarily empty.

## Indexed Mode: Each Pod Receives a Work-Item Index

With **completionMode: Indexed**, the Job assigns an index from 0 to N-1 to each work item, where N is `completions`. Pods can read the index via the `JOB_COMPLETION_INDEX` environment variable. If a Pod processing an index fails, the Job can create another Pod to retry that same work item.

Indexed Jobs fit well when data can be split into independent partitions, for example:

- Splitting a dataset into 100 shards.
- Processing each partition by index.
- Running the same computation across different data segments.
- Producing a dedicated output per index.

Example of a Job splitting data into 12 shards and running at most 3 shards concurrently:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: aggregate-shards
  namespace: analytics
spec:
  completions: 12
  parallelism: 3
  completionMode: Indexed
  backoffLimit: 4
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: aggregator
          image: registry.example.com/data/shard-aggregator:v1.3.0
          env:
            - name: SHARD_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
~~~

In an Indexed Job, Kubernetes supplies the completion index to the Pod; this example extracts the annotation via the Downward API to set `SHARD_INDEX`. The application uses this index to determine which shard to process. Verify how the driver or image reads the environment variable and handles the case where an index is re-run.

Kubernetes also provides the `JOB_COMPLETION_INDEX` environment variable directly to containers in an Indexed Job. Applications can read this variable directly at startup to determine which shard to process; that approach avoids mapping the annotation via the Downward API.

Indexed mode ensures each index must be completed, but does not guarantee each index is executed only once. If an old Pod is still running while a retry Pod is created, the same index may be processed twice. Output writes must be idempotent or protected by locks/transactions in the data store.

## Retries and Backoff When a Pod Fails

A Job can encounter transient errors such as a lost node, failed image pull, interrupted connection to a dependency, or a process exiting with an error code. The **backoffLimit** field sets the number of allowed failures before the Job is marked Failed.

By default, `backoffLimit` is 6 if unconfigured. Wait times between attempts grow exponentially, typically starting around 10 seconds, 20 seconds, 40 seconds, and increasing up to a cap around 6 minutes. Backoff prevents creating Pods continuously before an underlying issue is resolved.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: nightly-export
  namespace: finance
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: registry.example.com/finance/exporter:v4.1.0
~~~

With `restartPolicy: Never`, each Pod ending in failure counts as a Job failure. Once total failures exceed the limit, the Job transitions to Failed.

Jobs only allow `restartPolicy` to be `Never` or `OnFailure`:

- **Never:** the container is not restarted within the same Pod after exiting; the Job controller creates another Pod when retrying. This makes it easy to inspect each attempt individually via its Pod and logs.
- **OnFailure:** kubelet restarts the container in the same Pod when the process exits with an error. Container restarts also count toward the Job's backoff calculation.

With `OnFailure`, the Pod can stay alive while the container restarts multiple times. When investigating, inspect both the restart count and logs from previous runs, not just the number of failed Pods.

### Classifying Errors to Decide on Retries

Not all errors should be retried. Errors caused by malformed input data or incompatible schemas usually do not resolve themselves upon re-running. Meanwhile, transient connection errors or node disruptions may recover after a retry.

In supported Kubernetes versions, **podFailurePolicy** can be used to classify certain Pod failures—for instance, ignoring specific disruptions or failing the Job immediately when a container returns a particular exit code. This feature requires matching configuration, including `restartPolicy: Never`. Check cluster version compatibility and rule ordering before applying it.

Even with retries, the application must log sufficient details about inputs, work items, attempts, and outcomes. Avoid letting retries produce irreversible side effects.

## activeDeadlineSeconds: Limiting Overall Job Duration

`backoffLimit` controls the allowed failure count. **activeDeadlineSeconds** controls the total duration a Job is allowed to run. When the deadline is exceeded, the Job is marked Failed with reason `DeadlineExceeded` and active Pods are terminated according to Kubernetes lifecycle rules.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: monthly-reconcile
  namespace: finance
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: registry.example.com/finance/reconcile:v1.8.0
~~~

The Job has at most 30 minutes of active time. The deadline applies to the entire Job, not 30 minutes per Pod retry. Once the deadline expires, the time limit takes precedence over continuing retries until `backoffLimit`.

Set the deadline based on normal processing times, data volume, and expected retry time. A deadline that is too short causes the Job to fail under high load; a deadline that is too long lets hanging failures consume resources and delays incident detection.

## Complete and Failed Conditions

Jobs can be monitored via status fields and conditions:

- **active:** number of Pods currently considered active by the Job.
- **succeeded:** number of Pods that finished successfully.
- **failed:** number of Pods recorded as failed.
- **conditions:** overall state such as Complete or Failed, along with reason and message.

For Jobs with finite `completions`, the Complete condition is set once the target number of successful completions is met. For queue Jobs with `completions` unset, a single successful Pod can mark the Job Complete and terminate other Pods.

The Failed condition appears when `backoffLimit`, `activeDeadlineSeconds`, or a failure policy requires the Job to stop. Read the reason/message to identify the cause rather than just checking the Failed status.

~~~bash
kubectl get jobs -n analytics
kubectl describe job process-files -n analytics
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=process-files
kubectl get job process-files -n analytics -o yaml
~~~

When a Job is Complete, it means the controller has recorded the completion condition according to configuration. It does not by itself prove that business outputs are accurate, that data is free of duplicates, or that all external effects were committed properly. Applications need separate output validation and business verification.

## Jobs Do Not Guarantee Exactly-Once Execution

A key principle when designing Jobs is **never assume each work item runs only once**. The Job controller aims to ensure the required number of successful completions and may create replacement Pods when an earlier Pod fails. During a node disconnection, the old Pod might still be running while the control plane lacks visibility into its true state. The controller can spawn a replacement Pod, resulting in concurrent execution of the same work item.

Consequently, a Job is neither an exclusive lock nor an exactly-once transaction system. Work items must be designed to run again safely:

- Use an idempotency key or a stable work-item identifier.
- Store processing state in a database using transactions and unique constraints.
- Use a claim/lease mechanism with fencing tokens if multiple workers contend for work.
- Write results using upserts or controlled commits.
- Separate computation steps from side-effect steps where possible.
- Verify results before marking a work item complete.

For example, when processing invoices, the idempotency key could be the invoice ID combined with the task version. If a Pod re-runs, the database checks this key and prevents issuing a second payment record.

## Resource Limits and Parallelism

Higher `parallelism` allows more Pods to run concurrently, driving up CPU, memory, network, storage, and connection demand on dependencies. Raising `parallelism` beyond cluster capacity leaves Pods Pending due to resource exhaustion or causes workers to contend over databases and queues.

When choosing parallelism, consider:

- CPU and memory requests/limits per Pod.
- Node capacity and namespace quotas.
- Concurrent connections supported by the database or dependent APIs.
- Throughput of storage, queues, and network.
- Size and processing time of each work item.
- Impact of retries when a dependency degrades.
- Deadlines and completion targets.

For example, if each worker requires 1 CPU and 2 GiB of RAM, a `parallelism` of 10 needs at least roughly 10 CPUs and 20 GiB of available RAM for the workload alone, excluding system components and overhead. The scheduler still decides where Pods can run based on requests, taints, affinity, and available capacity.

Do not increase `parallelism` simply to shorten processing time if the bottleneck is in the database or storage. Adding more workers in that scenario can overload the dependency and lengthen overall completion time.

## TTL and Cleaning Up Finished Jobs

Completed or failed Jobs can remain so operators can inspect conditions, events, and Pods. You can use **ttlSecondsAfterFinished** to automatically clean up a Job after a delay:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: cleanup-reports
  namespace: analytics
spec:
  ttlSecondsAfterFinished: 86400
  completions: 1
  parallelism: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: cleanup
          image: registry.example.com/analytics/report-cleanup:v1.0.0
~~~

This example retains the Job for about 24 hours after completion. The TTL controller then deletes the Job and its dependent Pods via garbage collection. If logs, results, or audit trails are needed, export them to a logging/monitoring system or independent storage before the Job is cleaned up.

TTL only manages the lifecycle of Kubernetes objects; it does not delete data that containers wrote to databases or object storage unless the application explicitly does so.

## Diagnosing Jobs That Do Not Meet Completion Conditions

When a Job runs too long, fails to reach `completions`, or transitions to Failed, inspect from the Job status down to individual Pods and attempt logs.

~~~bash
# Check Job progress
kubectl get jobs -n analytics
kubectl describe job process-files -n analytics

# List Pods belonging to the Job
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=process-files -o wide

# Inspect logs of a specific Pod
kubectl logs <pod-name> -n analytics
kubectl logs <pod-name> -n analytics --previous

# Inspect recent events
kubectl get events -n analytics --sort-by=.lastTimestamp
~~~

Common situations:

| Symptom | Possible Causes | What to Check |
| --- | --- | --- |
| Job active for a long time without `succeeded` increasing | Worker hung, queue not draining, or work item not exiting cleanly | Check logs, health, queue, and exit condition |
| Job Failed with `BackoffLimitExceeded` | Pods failed repeatedly or container restarts exceeded the budget | Inspect exit codes, per-attempt logs, `backoffLimit`, and `restartPolicy` |
| Job Failed with `DeadlineExceeded` | Total active time exceeded `activeDeadlineSeconds` | Measure step durations, dependencies, and deadline |
| Pods Pending | Insufficient CPU/memory, quota, mismatched node, or PVC not ready | Describe Pod, scheduler events, quotas, and PVCs |
| `succeeded` lower than `completions` | Some work items have not run or keep failing | Check indexes/queue, failed Pods, and distribution logic |
| Multiple workers processing duplicates | Retries, node partition, or unsafe claim mechanism | Check idempotency, leases, unique keys, and business logs |
| Job Complete but outputs missing | Success exit condition signaled too early or insufficient verification logic | Inspect outputs and worker business criteria |

For Indexed Jobs, identify which index did not complete and inspect logs from the Pod that handled that index. For queue workers, check queue status, in-flight messages, visibility timeouts, and ack behavior. For Jobs generating reports or datasets, verify output record counts rather than relying solely on the Complete condition.

## Practice: Processing 20 Work Items with 4 Workers

Suppose a data team needs to process 20 shards. Each shard is indexed from 0 to 19 and can be processed independently. An Indexed Job with `completions: 20` and `parallelism: 4` is an appropriate choice.

Practice workflow:

1. Split the dataset into 20 shards with stable identifiers.
2. Create an Indexed Job with `completions` equal to 20 and `parallelism` equal to 4.
3. Workers read the completion index to determine which shard to process.
4. Write outputs keyed by shard and task version so re-runs do not create duplicate outputs.
5. Monitor `active`, `succeeded`, `failed`, and individual Pod statuses.
6. When a shard fails, inspect logs and events, fix the root cause, and let the Job retry within limits.
7. Once the Job is Complete, verify that all 20 shards have valid outputs.
8. Save required logs and results before the TTL controller cleans up the Job.

Completion criteria:

- The Job achieves 20 successful completions.
- Concurrency stays within planned resource budgets under normal conditions.
- Each index has recorded and traceable output.
- Retries produce no duplicate side effects.
- The Job does not exceed its deadline or `backoffLimit`.
- Outputs are verified at the business layer.

## Operational Principles

- Use `completions` to represent the required number of successful completions.
- Use `parallelism` to tune concurrent execution according to cluster and dependency capacity.
- Choose NonIndexed for workers pulling work dynamically; choose Indexed when each work item has a stable index.
- Choose `restartPolicy: Never` or `OnFailure` based on observability and retry needs.
- Set `backoffLimit` and `activeDeadlineSeconds` according to recovery capability and realistic processing times.
- Classify retryable errors versus data/configuration errors that cannot self-heal.
- Do not treat Jobs as an exactly-once guarantee; design idempotency and deduplication.
- Monitor Complete/Failed conditions, Pod statuses, events, and per-attempt logs.
- Use TTL to clean up objects after saving necessary logs and outputs.
- Verify business outputs after a Job reaches Complete.

Jobs combine `completions` and `parallelism` to express both required completions and concurrent execution capacity. Completion mode governs how work is partitioned, while retries, deadlines, and restart policies govern error handling. By choosing the right parameters and designing idempotent tasks, operations teams can run batch workloads efficiently while controlling resource usage, progress, and output correctness.
