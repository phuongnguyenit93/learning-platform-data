# Jobs for Run-to-Completion Workloads and Success Conditions

## Lesson Objectives

Not every Kubernetes application needs to run forever. A data import task, report generation, automated testing, or processing a batch of records has a clear endpoint: **start, process, confirm the result, and exit**. If you use a Deployment, an exited process may be restarted by the service-keeping mechanism. **Job** solves a different need: Kubernetes creates and tracks Pods performing the work until the completion criteria are met, or determines that the Job has failed.

This lesson belongs to the **Jobs and CronJobs** chapter of the Kubernetes orchestration module, connecting Pods, container lifecycle, scheduling, networking, storage, RBAC, autoscaling, and desired-state operations.

After this lesson, you will be able to:

- Distinguish a Job from a standalone Pod, Deployment, and CronJob.
- Separate **container exit code**, **Pod phase Succeeded/Failed**, and **Job condition Complete/Failed**.
- Design `completions`, `parallelism`, and `completionMode` to specify the number of completions and concurrency level.
- Understand `restartPolicy: Never`/`OnFailure`, `backoffLimit`, `activeDeadlineSeconds`, and retry causes.
- Read `status.active`, `succeeded`, `failed`, `conditions`, and logs of Pods belonging to a Job.
- Distinguish regular Jobs from **Indexed Jobs**, and understand several advanced policies and technical limits.
- Design tasks that are safe against repeated execution using idempotency, checkpoints, and output verification.
- Practice on an isolated kind cluster, verify success/failure, and troubleshoot errors.

**Prerequisites:** familiarity with Pods, namespaces, `kubectl`, YAML, and container exit codes. Mutating commands apply only to lab clusters/namespaces you own; do not re-run production data tasks to test Job features.

## 1. What Problem Does a Job Solve?

Suppose an e-commerce system needs to import a transaction file:

1. Read and validate the input.
2. Process the records.
3. Write the result and confirm the commit.
4. Exit with a code reflecting success or failure.

The program does not need to keep an HTTP server running indefinitely after finishing. A Job declares the desired state of **how many successful executions are required**; the Job controller creates Pods to fulfill the requirement, retries within limits, and records when it finishes.

| Problem | Typically Suitable Workload | Why? |
|---|---|---|
| An API must always serve requests | Deployment | Maintains running and Ready replicas |
| One-time data file import | Job | Finite task that requires result tracking |
| Processing 20 independent partitions | Indexed Job or Job with a work queue | Splits work and tracks completions |
| Nightly report generation | CronJob creating Jobs | Scheduling and individual execution are two separate responsibilities |
| Log collector running on every Node | DaemonSet | Distributed per Node |
| Simple local script | May not need a Job | Not every command needs a controller |

A standalone Pod with `restartPolicy: Never` can also finish successfully, but **there is no Job controller** to create a replacement Pod when retries are needed or to manage the total number of completions. CronJob manages the **schedule**, creating new Jobs at appropriate times; a `Complete` Job does not automatically run again tomorrow.

## 2. How Kubernetes Reconciles Jobs Toward Desired State

The Job is stored by the API server; the **Job controller** creates Pods based on `spec.template`. The scheduler selects a Node, and kubelet and the runtime run the container. When a Pod finishes, the controller evaluates whether a new Pod is needed, a retry should happen, or a terminal condition should be set.

```mermaid
flowchart TD
    A["Job spec<br/>completions=3, parallelism=2"] --> B["Job controller creates Pod"]
    B --> C["Scheduler assigns Node"]
    C --> D["kubelet runs container"]
    D --> E{"Pod outcome?"}
    E -->|Succeeded| F["Record successful completion"]
    E -->|Failed| G["Check retry, deadline, and policy"]
    G --> H{"Retries remaining?"}
    H -->|Yes| B
    H -->|No| I["Job Failed"]
    F --> J{"Enough successful outcomes?"}
    J -->|Not yet| B
    J -->|Enough and Pods terminated| K["Job Complete"]
```

This is a logical diagram. The control plane and Nodes operate **asynchronously**; a Pod may be Pending due to insufficient resources, waiting for an image, volume, or policy, and counters may update after the Pod has already changed state.

## 3. Three Different Layers of "Success"

| Layer | Indicator | Meaning | Does It Mean the Whole Job Is Complete? |
|---|---|---|---|
| Process inside container | `exitCode: 0` | The process returned a success code by convention | **Not sufficient** |
| Pod | `status.phase: Succeeded` | Application containers terminated successfully and will not be restarted | **Not necessarily** |
| Job | `status.conditions` has `Complete=True` | Controller confirmed the Job completion criteria | **Yes in Kubernetes terms** |

For example, a Job requires five successes: three Pods have `Succeeded`, but two more remain unfinished. In that case, **the Job is not yet Complete**.

### 3.1. Exit Code 0 Does Not Automatically Prove Business Success

A script could ignore a file-write error and still `exit 0`; Kubernetes still considers the process to have finished successfully. The application must validate input, transaction commit, checksum, or output data and **exit 0 only when business conditions are met**. Conversely, if input is invalid, return non-zero so the controller records a failure.

### 3.2. Jobs with Multiple Containers

If a Job Pod has one main processing container and a **regular** sidecar running indefinitely, the Pod may never reach `Succeeded` even after the main container finishes. Native sidecar containers (init-style with `restartPolicy: Always`) in supported Kubernetes versions have distinct semantics, but should not be equated with an endlessly running auxiliary container in `spec.containers`.

### 3.3. Job Conditions in Status

Example **status excerpt**, not a manifest for creation:

```yaml
status:
  active: 0
  succeeded: 3
  failed: 0
  conditions:
    - type: Complete
      status: "True"
```

When failed:

```yaml
status:
  conditions:
    - type: Failed
      status: "True"
      reason: BackoffLimitExceeded
```

In modern Kubernetes, the `Complete`/`Failed` condition may be recorded **after the associated Pods have terminated**. Intermediate conditions such as `SuccessCriteriaMet` and `FailureTarget` may appear beforehand. Do not draw conclusions from a single `succeeded` count while Pods are still terminating.

**The `STATUS` column of `kubectl get pods` is not synonymous with `status.phase`.** Strings such as `Completed` or `CrashLoopBackOff` are convenient display summaries; when investigating, inspect `state`, `lastState`, `reason`, `exitCode`, and Events.

## 4. Minimal Job Manifest

Example of a Job that prints a report and exits:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hello-job
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: hello-job
    example.com/purpose: learning
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    metadata:
      labels:
        app.kubernetes.io/name: hello-job
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Starting"
              sleep 2
              echo "Completed successfully"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Explanation:

| Field | Meaning |
|---|---|
| `batch/v1` and `kind: Job` | Defines the Job controller resource |
| `metadata.name` | Job name, distinct from the names of Pods created by the Job |
| `completions: 1` | Requires one successful completion |
| `parallelism: 1` | Targets at most one active Pod |
| `backoffLimit: 2` | Failure/retry limit enforced by the controller mechanism |
| `template` | Template for creating Pods |
| `restartPolicy: Never` | Terminated containers are not restarted in place inside the Pod; the Job may create a replacement Pod |
| `automountServiceAccountToken: false` | Does not mount the API token since the script does not need to call the Kubernetes API |
| `requests/limits` | Aids scheduling and constrains resource usage |

A standard Job template allows `restartPolicy: Never` or `OnFailure`, **not `Always`**. For a batch script, the main process must exit when finished; keeping an infinite loop prevents the Job from reaching Complete.

## 5. `completions` vs. `parallelism`

**`completions`** answers "how many successes are needed?" **`parallelism`** answers "how many Pods should run in parallel according to the controller's target?"

| Configuration | Expectation |
|---|---|
| `completions: 1`, `parallelism: 1` | One successful execution |
| `completions: 4`, `parallelism: 1` | Four sequential successes |
| `completions: 4`, `parallelism: 2` | Four successes; roughly two active Pods concurrently |
| `completions: 10`, `parallelism: 3` | Ten completions, running in parallel up to a target of three Pods |
| `parallelism: 0` | Temporarily pauses creating active Pods under the concurrency target |

Pods may be terminating, or the controller may reconcile asynchronously or create replacement Pods, so the Pod count can temporarily exceed the target. **Parallelism is not a distributed lock** guaranteeing a hard limit across all external transactions; if an API requires strict concurrency limits, enforce semaphores/rate limiting in the application.

Example with four completions, parallelism two:

```text
T0: Pod A Running;   Pod B Running
T1: Pod A Succeeded; Pod B Running; Pod C Running
T2: Pod B Succeeded; Pod C Running; Pod D Running
T3: Pod C Succeeded; Pod D Succeeded
Job: succeeded=4, active=0, Complete=True
```

If a Pod fails, the Job still lacks a successful outcome and may need another Pod. **The total number of Pods created does not always equal `completions`.**

### 5.1. Omitting `completions`

A simple Job without `completions` specified usually needs a single success. However, when `parallelism > 1` and `completions` is omitted, the Job follows work-queue semantics: multiple Pods can run, and once one Pod succeeds, no additional Pods are created while remaining active Pods are handled according to the rules.

Do not treat this as an automatic way to split N files. If you want N successful finishes, declare `completions: N`. If you want N **individually indexed** partitions, use an Indexed Job.

### 5.2. NonIndexed Does Not Automatically Partition Data

If every Pod runs `process-all-records`, setting `completions: 4` can repeat the exact same work four times. You need a work queue/lease or input-splitting mechanism so each run receives the appropriate slice of work.

## 6. Indexed Job: Giving Each Completion Its Own Index

When data has five partitions numbered 0 through 4, an **Indexed Job** can assign a completion index to each unit of work:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: shard-job
  namespace: batch-lab
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 3
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "partition=$JOB_COMPLETION_INDEX"
              sleep 2
              exit 0
```

Kubernetes provides the `JOB_COMPLETION_INDEX` environment variable inside the Pods of an Indexed Job. The application uses the index to read the corresponding partition; data partitioning **still has to be designed by the application**.

With `completions: 5`, indexes `0, 1, 2, 3, 4` must be recorded as successful according to the rules. Execution/completion order is not required to be 0 before 1.

### 6.1. Index Status

A status may contain:

```yaml
status:
  succeeded: 4
  completedIndexes: "0,1,3-4"
```

This is an **illustrative excerpt** before index 2 finishes. The Job has not yet met the default success condition because index 2 is still missing. When inspecting progress, you can check `status.completedIndexes` and the index label/annotation attached to the Pod by the controller, such as `batch.kubernetes.io/job-completion-index` on supported versions.

### 6.2. A Stable Index Does Not Guarantee Exactly-Once

The controller may recreate a Pod for index 2 after a failure. In asynchronous situations, there may even briefly be more than one Pod with the same index performing work before the controller converges.

If Pod A wrote 80% of `partition-2.csv` and then lost connectivity, Pod B for index 2 may be created again. You must use **idempotency keys**, transactions, checkpoints, and safe output publishing mechanisms; do not treat having an index as a distributed lock against duplicates.

## 7. `restartPolicy`, `backoffLimit`, and Retries

### 7.1. Restarting the Container or Creating a New Pod?

| `restartPolicy` | When Container Exits Non-Zero | Typical Observation |
|---|---|---|
| `Never` | Container does not restart inside the Pod; Job controller may create another Pod if retries remain | Multiple Pods with distinct UIDs; failed Pods remain in `Failed` phase |
| `OnFailure` | Kubelet may restart the container inside the same Pod | `restartCount` increases; `lastState.terminated` holds details of the previous failure |
| `Always` | Invalid for standard Job Pod templates | Unsuitable for finite batch jobs |

For debugging, `Never` is often easier to trace because each attempt is a separate Pod with its own exit code and logs. With `OnFailure`, inspect previous container logs via `kubectl logs --previous` while data is still available.

### 7.2. Backoff Limit

`spec.backoffLimit` specifies the failure/retry limit under the Job mechanism. Regular Jobs have a common default of **6** if no special policy is declared.

```yaml
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
```

When the limit is exceeded according to the controller's counting rules, the Job may enter `Failed=True` with `reason: BackoffLimitExceeded`. **Do not interpret `backoffLimit: 2` as an absolute guarantee that exactly three processes ever ran**: Pod status, restarts, asynchronous replacements, and per-index policies can affect the actual number of runs.

### 7.3. Job Backoff vs. Application-Level Retries

A Job making 10,000 API calls might encounter an error on request 7,000:

- **Application-layer retry:** retries only the failed request, with backoff/rate limiting.
- **Job retry:** may relaunch the entire program in another Pod.

Without checkpoints/idempotency, a Pod retry risks re-executing the 6,999 requests that already succeeded.

### 7.4. Pending and ImagePullBackOff Are Not Necessarily Code Bugs

A Pod may fail to start because the scheduler cannot find a Node, quota limits, an unbound PVC, an incorrect image, an unreachable registry, or an admission policy. Those errors must be fixed at the scheduling/storage/registry layer, not merely by increasing `backoffLimit`.

## 8. `activeDeadlineSeconds` and Timeouts

A Job can specify a time budget:

```yaml
spec:
  activeDeadlineSeconds: 600
```

When the active deadline is exceeded, the controller can terminate the Job with `Failed=True` and reason `DeadlineExceeded`; associated Pods are instructed to stop according to the corresponding lifecycle mechanism.

| Parameter | Scope of Limit |
|---|---|
| `backoffLimit` | Failure/retry attempts under the Job mechanism |
| `activeDeadlineSeconds` | Total active runtime of the **Job** |
| `terminationGracePeriodSeconds` | Grace period when a Pod/container needs to terminate |
| Transaction/HTTP timeout in application | Duration of a single business operation |
| `kubectl wait --timeout=120s` | Only the **client wait timeout**, not the Job's deadline |

If the deadline arrives before retries are exhausted, the Job can still be terminated. When a Job is suspended/resumed, active deadline calculation has specific semantics, so do not rely solely on wall-clock elapsed time as proof.

### 8.1. Termination Signals Do Not Undo Side Effects

For Linux containers, kubelet/runtime may send SIGTERM so the process can perform a graceful shutdown before forced termination. The Job should save checkpoints or roll back unfinished work appropriately. However, a Pod dying **does not automatically cancel a request already sent to an external system**; a payment API may still commit after the Pod loses connectivity.

## 9. Advanced Policies for Failure and Success

### 9.1. `podFailurePolicy`: Distinguishing Retryable Errors from Immediate Failures

Not every error should be retried. For instance, "server temporarily unreachable" can be retried, whereas "invalid input schema" should stop early.

Kubernetes supports `podFailurePolicy` in compatible API versions, allowing actions to be selected based on exit codes or Pod conditions. Example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: validate-input
  namespace: batch-lab
spec:
  backoffLimit: 4
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: task
          operator: In
          values: [42]
      - action: Count
        onExitCodes:
          containerName: task
          operator: NotIn
          values: [0, 42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'invalid input' >&2; exit 42"]
```

In this example, exit `42` represents a non-retryable input error by an **author-defined convention**, so the `FailJob` rule can move the Job to Failed; other failure codes are counted toward backoff. The policy requires a compatible `restartPolicy` (typically `Never`). Do not treat `42` as an official Kubernetes error code.

**Note:** advanced fields depend on the cluster API server capabilities. Verify schema, validation, and review procedures before using in production.

### 9.2. `backoffLimitPerIndex` and `maxFailedIndexes`

With an Indexed Job, you may want index 3 to retry at most once while index 1, which already succeeded, retains its result. On supported versions, these fields are available:

```yaml
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 2
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
```

This is an **illustrative configuration excerpt**, not a complete manifest. The controller can record failed indexes in `status.failedIndexes` and evaluate the Job's failure condition against the declared limits. When using per-index retries, default values and interactions with the Job-wide `backoffLimit` may differ from standard Jobs; check the target cluster's documentation/schema.

### 9.3. `successPolicy` on Indexed Jobs

Some workloads only require a specific set of indexes or a minimum number of successful indexes, such as quorum-based data aggregation. On modern Kubernetes versions with appropriate support, `successPolicy` for Indexed Jobs allows expressing advanced success criteria.

**Do not use `successPolicy` to treat missing data as valid** if the actual problem requires every partition. Beginners should master the baseline rules first: NonIndexed requires enough completions, Indexed Jobs typically require all configured indexes, and then the controller writes the terminal condition.

## 10. Why Jobs Do Not Guarantee Single Execution of Side Effects

A Job with `completions: 1` only sets the target of **one recorded completion**, not a promise that the command will never run a second time.

In a distributed system:

- Pod A may finish writing data, but the Node loses connectivity before `Succeeded` status is recorded.
- The controller may create Pod B to retry.
- Someone might create a new Job with the same input after mistakenly believing the old Job failed.
- The application may receive retries at the queue or HTTP layer.

```text
Pod A:
  sends request to create invoice #123
  external system writes the invoice
  Node loses connectivity before Job learns of success

Job controller:
  has no proof of completion
  may schedule a rerun

Pod B:
  resends invoice #123 creation
  if not idempotent -> creates duplicate invoice
```

Therefore, **at-least-once execution** and duplicate side effects must be treated as risks to defend against even when the Job requests a single completion.

### 10.1. Idempotency Keys

Design a stable business identifier, for example:

```text
business_task_id = report-2026-11-29
job_run_id       = report-2026-11-29-v1
completion_index = 3
idempotency_key  = report-2026-11-29-v1:3
```

This is a sample string. Key by **run + unit of work**, not by Pod name, because a new Pod gets a different name/UID during a retry.

### 10.2. Designing Idempotency by Operation Type

| Operation | Risk on Retry | Protection |
|---|---|---|
| Insert without a unique key | Duplicate records | Unique constraint + upsert/transaction |
| Sending email | Multiple identical emails | Send-status table + idempotency key |
| Creating a payment transaction | Double charge | Idempotency key supported by the payment API |
| Processing CSV | Duplicate output / partial write | Checkpoint, temp write, and atomic publish |
| Publishing message to queue | Duplicate messages | Deduplication and idempotent consumer processing |
| Deleting data | Deleting wrong version/scope | Strict deletion conditions, audit, backup |

No `kubectl` flag can automatically guarantee exactly-once behavior with an external database or API. Limiting Job retries reduces some repeat scenarios but does not solve post-commit connection loss.

### 10.3. Checkpoints and Output Verification

A safe design pattern for long-running tasks:

1. Split data into retryable units.
2. Before processing, check whether the unit is already committed.
3. Write to a staging area/transaction with a stable key.
4. Confirm commit and verify correctness.
5. Record a checkpoint, then return exit 0 for the completed unit.
6. On retry, resume from the checkpoint instead of reapplying committed effects.

Business success criteria must reside in the application and storage system, not solely in `Job.status.conditions`.

## 11. Post-Completion Lifecycle: TTL, Cleanup, and Suspend

### 11.1. Completed Jobs Are Normally Retained

A `Complete` Job typically stays around along with its terminal Pods so engineers can inspect status/logs. This is helpful for debugging, but if thousands of scheduled Jobs are created, object counts can grow rapidly.

### 11.2. `ttlSecondsAfterFinished`

```yaml
spec:
  ttlSecondsAfterFinished: 3600
```

When the cluster has an appropriate TTL-after-finished controller, the Job becomes eligible for cleanup **3,600 seconds after finishing**. Pods owned by the Job are typically cleaned up via garbage collection.

**TTL does not delete database records, object storage outputs, standalone PVCs, or already-sent messages.** Too short a TTL can eliminate the window to read logs/status; for critical Jobs, collect logs, metrics, and audits before cleanup.

A TTL of `0` may cause the Job to be cleaned up very soon after reaching terminal state. Do not use it by default for labs or workflows requiring incident investigation.

### 11.3. Suspend

A Job can be paused with:

```yaml
spec:
  suspend: true
```

Suspend is **not** Complete or Failed. When a Job is suspended, active Pods may be terminated, and resuming may cause the controller to resume creating Pods according to the rules. For work with side effects, account for checkpoints and retries; do not treat suspend as a "freeze process in memory with all state intact" button.

### 11.4. Deleting and Recreating a Job

A `Complete` Job does not rerun when you apply a manifest with the same name without changing the spec. Many fields in the Pod template are immutable, so updating the image/command of an existing Job may be rejected.

To rerun, you need a **new Job with an appropriate run ID/name** and a procedure to inspect prior inputs/outputs. Deleting a Job usually triggers deletion of dependent Pods, but does not delete data outside Kubernetes.

## 12. Observing with `kubectl` at the Right Layer

### 12.1. Viewing Jobs and Terminal Conditions

```bash
# Always add the right --context in multi-cluster environments
kubectl -n batch-lab get jobs
kubectl -n batch-lab describe job hello-job
kubectl -n batch-lab get job hello-job -o yaml
```

When reading, cross-check `spec.completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds`, and status:

| Field | How to Interpret |
|---|---|
| `status.active` | Number of active Pods recorded by the controller |
| `status.succeeded` | Number of Pods that finished successfully |
| `status.failed` | Number of failed Pods recorded |
| `status.startTime` | Timestamp when the Job started according to status |
| `status.completionTime` | Completion timestamp when the Job succeeded |
| `status.conditions` | Conditions such as `Complete`/`Failed` |
| `status.completedIndexes` | Set of completed indexes for an Indexed Job |
| `status.failedIndexes` | Indexes that failed permanently under per-index policy |

### 12.2. Finding All Pods Owned by a Job

The Job controller typically attaches the `batch.kubernetes.io/job-name` label to Pods:

```bash
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job -o wide

kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job --show-labels
```

To verify exact ownership, match `metadata.ownerReferences` against the Job UID, as labels can be modified by authorized subjects. Some older clusters also carry the legacy `job-name` label.

### 12.3. Viewing Logs

For a single-Pod Job, you can try:

```bash
kubectl -n batch-lab logs job/hello-job
```

For Jobs with multiple Pods, **do not assume `logs job/<name>` aggregates all attempts**. List Pods and read each Pod individually:

```bash
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job -o name

# Replace pod-name with the actual Pod name
kubectl -n batch-lab logs pod/<pod-name> -c task --tail=100
```

If a container restarted under `OnFailure`, you can use `--previous` to view the prior attempt's logs if still available. With `restartPolicy: Never`, each failed Pod holds the logs for its own attempt. Once Pods are deleted/garbage-collected, local logs may be gone; important workloads require centralized logging.

### 12.4. Reading Pod Exit Codes

```bash
kubectl -n batch-lab get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\n"}{end}'

kubectl -n batch-lab describe pod <pod-name>
```

For restarted containers, `lastState.terminated` may contain details from the previous failure. Exit code `137` does not by itself prove OOM; also check `reason: OOMKilled`, Node pressure, and memory metrics.

### 12.5. Waiting for Complete/Failed Conditions

```bash
kubectl -n batch-lab \
  wait --for=condition=complete job/hello-job --timeout=120s

# Use when expecting an intentional failure in a lab:
kubectl -n batch-lab \
  wait --for=condition=failed job/retry-fail --timeout=180s
```

**The timeout on `kubectl wait` is strictly a client timeout**; it does not set `activeDeadlineSeconds` and does not make the Job fail. If wait fails, inspect `get/describe job` and the Pods to see if work is still Running, already Failed, or experiencing connectivity issues.

## 13. Hands-On on kind: Four Job Cases

This lab runs **four independent Jobs** without creating any external data:

1. `basic-once`: one successful Pod.
2. `retry-fail`: process intentionally exits non-zero to observe retry/backoff.
3. `count-four`: four completions, two Pods in parallel.
4. `indexed-five`: five partitions by completion index.

All use BusyBox and require no Secrets, PVCs, or Kubernetes API permissions from inside the container.

### 13.1. Lab Prerequisites and Target Verification

Requires `kubectl`, `kind`, a compatible container engine, Nodes with sufficient CPU/RAM, and the ability to pull `busybox:1.36`. Only create/delete your own local cluster. If using an existing dedicated lab cluster, adjust all contexts/namespaces in the examples accordingly.

```bash
# Read-only tool status commands
kubectl version --client
kind version
kind get clusters

# Create only if this name is not already used by someone else
kind create cluster --name job-lab

kubectl config get-contexts
kubectl --context kind-job-lab cluster-info
kubectl --context kind-job-lab get nodes -o wide
```

Before creating the namespace:

```bash
kubectl --context kind-job-lab get namespace batch-lab
```

If it returns `NotFound` as expected and you own the cluster:

```bash
kubectl --context kind-job-lab create namespace batch-lab
```

If the namespace already holds someone else's resources, **stop**, choose a separate namespace name, and update all manifests/commands. Never overwrite a running Job just to "make the lab work."

### 13.2. `basic-job.yaml`: Single Success

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: basic-once
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: success
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[basic-once] started"
              sleep 2
              echo "[basic-once] completed successfully"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

When the cluster is healthy and the image is available, the Job will produce one `Succeeded` Pod, `status.succeeded=1`, and condition `Complete=True`.

### 13.3. `retry-job.yaml`: Intentional Failure and Retry

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-fail
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: retry
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[retry-fail] simulated invalid input" >&2
              exit 23
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Code `23` is simply an error code chosen by the demo script, not a Kubernetes error code. With `restartPolicy: Never`, failed attempts can appear as multiple `Failed` Pods. The Job typically reaches `Failed=True` due to `BackoffLimitExceeded` once retries are exhausted; if the cluster is very slow and exceeds the time limit, it may be `DeadlineExceeded`.

### 13.4. `count-job.yaml`: Four Completions, Parallelism Two

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: count-four
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: parallel
spec:
  completions: 4
  parallelism: 2
  backoffLimit: 2
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[count-four] pod started"
              hostname
              sleep 4
              echo "[count-four] pod succeeded"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Result: four successful Pod completions in total; the controller targets two active Pods simultaneously. `hostname` helps distinguish runs, but **is not a partition ID** assigned by Kubernetes for a NonIndexed Job.

### 13.5. `indexed-job.yaml`: Five Partitions

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-five
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: indexed
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 2
  backoffLimit: 2
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[indexed-five] index=$JOB_COMPLETION_INDEX"
              hostname
              sleep 3
              echo "[indexed-five] completed index=$JOB_COMPLETION_INDEX"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Pods receive indexes 0–4; execution order does not have to match completion order. Each index should be used to **select a partition in a real application**; the simple lab merely prints the index.

### 13.6. Preflight: dry-run and diff

After saving all four YAML files:

```bash
kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f basic-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f retry-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f count-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f indexed-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab diff -f basic-job.yaml
```

With `kubectl diff`, exit code **1** normally indicates differences exist, not necessarily an error; codes greater than 1 indicate errors. If server-side dry-run reports `Forbidden`, invalid schema, or missing Namespace, **stop and resolve it**; do not drop `--context` and rerun against the default cluster.

### 13.7. Apply and Observe

Only once you have confirmed the cluster/namespace and manifests:

```bash
kubectl --context kind-job-lab -n batch-lab apply -f basic-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f retry-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f count-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f indexed-job.yaml

kubectl --context kind-job-lab -n batch-lab get jobs -w
```

Stop `-w` with `Ctrl+C` after observing. In another terminal:

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l app.kubernetes.io/name=batch-training -o wide

kubectl --context kind-job-lab -n batch-lab describe job basic-once
kubectl --context kind-job-lab -n batch-lab describe job retry-fail
kubectl --context kind-job-lab -n batch-lab get job indexed-five -o yaml
```

Expected outcomes when the environment operates normally:

| Job | Desired Completions | Final Condition |
|---|---:|---|
| `basic-once` | 1 | `Complete=True` |
| `retry-fail` | 1, but script always errors | `Failed=True` |
| `count-four` | 4 | `Complete=True` |
| `indexed-five` | 5 indexes | `Complete=True` |

If image pulls fail or Pods remain Pending too long, the 180-second deadline may cause the Jobs to fail; that is a real failure to diagnose rather than a sign that the Job mechanism itself always behaves incorrectly.

### 13.8. Wait for Job Complete or Failed

```bash
kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/basic-once --timeout=180s

kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/count-four --timeout=180s

kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/indexed-five --timeout=180s

# Intentionally failing Job:
kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=failed job/retry-fail --timeout=180s
```

Read counters:

```bash
kubectl --context kind-job-lab -n batch-lab get job count-four \
  -o jsonpath='{.status.active}{" active, "}{.status.succeeded}{" succeeded, "}{.status.failed}{" failed\n"}'

kubectl --context kind-job-lab -n batch-lab get job indexed-five \
  -o jsonpath='{.status.completedIndexes}{"\n"}'
```

For a completed `count-four` Job, `succeeded` normally reaches 4. For the Indexed Job, `completedIndexes` indicates which indexes succeeded. Do not look at a single `Succeeded` Pod and conclude the whole Job is done.

### 13.9. Inspect Every Failed Attempt

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=retry-fail -o wide

kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=retry-fail -o name
```

For each Pod name actually returned, run:

```bash
kubectl --context kind-job-lab -n batch-lab \
  logs pod/<pod-name> -c task

kubectl --context kind-job-lab -n batch-lab \
  get pod <pod-name> \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Expect the failed Pods to show exit code `23`. This proves the runs failed due to the **program exiting on its own**, rather than a liveness probe or Node memory pressure.

For the Indexed Job:

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-five --show-labels

kubectl --context kind-job-lab -n batch-lab \
  get job indexed-five \
  -o jsonpath='{.status.completedIndexes}{"\n"}'
```

Inspect each Pod's logs and verify the printed index. The order in which logs are collected does not need to match index order.

### 13.10. Safe Cleanup

Only clean up if the `job-lab` cluster, namespace, and all four Jobs were created solely by you for this lesson:

```bash
kubectl --context kind-job-lab cluster-info
kubectl --context kind-job-lab -n batch-lab \
  get jobs,pods -l app.kubernetes.io/name=batch-training

kubectl --context kind-job-lab -n batch-lab delete -f basic-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f retry-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f count-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f indexed-job.yaml

# Delete namespace only if no one else's resources remain
kubectl --context kind-job-lab delete namespace batch-lab

# Delete local cluster only if certain no workload/data needs to be kept
kind delete cluster --name job-lab
```

Deleting a Job may trigger garbage collection of its owned Pods, but **does not delete** outputs in databases, object storage, standalone PVCs, or sent messages. In production, verify retention/backups and ownership before deleting.

## 14. Troubleshooting When a Job Does Not Complete

### 14.1. Layer-by-Layer Root Cause Flow

```mermaid
flowchart TD
    A["Job not Complete"] --> B["Verify context/namespace,<br/>spec.completions, conditions"]
    B --> C{"Did Job create Pods?"}
    C -->|No| D["Job Events, suspend,<br/>quota, admission, policy"]
    C -->|Yes| E{"What state is Pod in?"}
    E -->|Pending/Waiting| F["Scheduling, image, PVC,<br/>Secret, Node, network"]
    E -->|Running too long| G["Process not exiting,<br/>I/O, timeout, sidecar"]
    E -->|Failed| H["Exit code/reason,<br/>logs and retry/backoff"]
    E -->|Succeeded| I["Enough completions/indexes?<br/>Other Pods still active?"]
    D --> J["Fix root cause, verify again"]
    F --> J
    G --> J
    H --> J
    I --> J
```

Do not restart kubelet, delete Pods, or raise resource limits merely because the `COMPLETIONS` column has not reached the target yet. The workload may be progressing normally or waiting on a dependency.

### 14.2. Symptom Matrix

| Symptom | Possibilities to Check | Verification Steps |
|---|---|---|
| Job 0/1 with no Pods | `suspend`, quota, admission, controller unable to create Pods | `describe job`, Events |
| Pod Pending | Insufficient Node CPU/RAM, affinity/taint, Pending PVC | `describe pod`, Node/PVC |
| `ImagePullBackOff` | Wrong image, registry/DNS, pull credentials | Pod Events and image |
| Pod Running forever | Code not exiting, stuck I/O, looping sidecar | Logs, command/args, process/PID 1 |
| `CrashLoopBackOff` | `OnFailure` restarting failing container | `lastState.terminated`, `logs --previous` |
| Job Failed/BackoffLimitExceeded | Multiple failed attempts | Failed Pods, exit code, logs |
| Job Failed/DeadlineExceeded | Job exceeded time budget | activeDeadline, Events, bottleneck |
| One Pod Succeeded but Job not Complete | Not enough completions/indexes yet or another Pod still terminating | status counters and conditions |
| Indexed Job `succeeded=4` out of 5 indexes | Missing index or Job not yet terminal | `completedIndexes`, Pods by index |
| Job Complete but wrong output | Script wrongly returned 0 or wrote duplicate data | Validate output, transaction, idempotency |
| `kubectl wait` timeout | Client wait timed out | `get job`, `describe job` |
| Re-applying a Complete Job does not run | Resource/Job name is unchanged | Create a new Job with an intentional run ID |
| Job disappeared | TTL, CronJob history, or manual cleanup | Audit, TTL, logging |
| Two Pods wrote the same shard | Retry/concurrency or queue lacking idempotency | Application locking and checkpoints |

### 14.3. No Pods Created: Quota, Permissions, and Admission

The Job controller must create Pods through the API. ResourceQuota, LimitRange, security policies, or admission webhooks can block Pod creation. Inspect with read-only commands:

```bash
kubectl --context kind-job-lab -n batch-lab describe job basic-once
kubectl --context kind-job-lab -n batch-lab \
  get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-job-lab -n batch-lab \
  get resourcequota,limitrange
```

These commands require corresponding RBAC permissions; if access is denied, contact your administrator rather than searching for a cluster-admin kubeconfig.

### 14.4. Pod Keeps Running Even After Script Prints "done"

A script might print `Done` and then keep a loop running or wait on another process. A Job requires the **main process to terminate** according to Pod rules, not just print a log line. If the Pod has multiple containers, check which container is still Running. If using a shell entrypoint, check the final command and PID 1 signal handling.

### 14.5. OOMKilled and Exit Code 137

If container status shows `reason: OOMKilled`, inspect memory requests/limits, runtime metrics, and Node pressure. However, **exit code 137 alone does not prove OOM**; it can also result from SIGKILL due to other causes.

Increasing `backoffLimit` does not fix a memory leak; you need profiling, chunking, concurrency limits, or appropriate heap/resource sizing.

## 15. Running Production Jobs Safely

A Job can leave permanent side effects even if its Pod only lived for a few seconds. For ETL, migrations, cleanups, or external transactions, you need stronger planning and evidence than just seeing the Complete condition.

### 15.1. Pre-Run Checklist

1. **Define objective:** input, time scope, run ID, output, business success criteria.
2. **Verify target:** kubeconfig/context, namespace, RBAC permissions, Service/Storage dependencies.
3. **Pick the right controller:** Job for one-time finite work, CronJob if scheduled, Deployment for long-running services.
4. **Design retries:** `restartPolicy`, backoff/deadline, classification of retryable vs. non-retryable errors.
5. **Protect data:** idempotency keys, checkpoints, transactions, backups, rollback/compensation.
6. **Declare resources:** requests/limits, ephemeral storage, Node placement if needed.
7. **Security:** least-privilege ServiceAccount, scoped Secrets, appropriate network policies.
8. **Review manifest:** image version/digest, command/args, environment variables, volumes, and target.
9. **Preview:** dry-run/diff, evaluate admission and any cluster-scoped resources.
10. **Reconcile:** Job conditions, Pod logs, Events, output data, metrics, and audits.

### 15.2. RBAC and Secrets

A Job that only processes data via external APIs **does not necessarily need** a token to call the Kubernetes API. You can use:

```yaml
spec:
  template:
    spec:
      automountServiceAccountToken: false
```

If the Job genuinely needs to read the Kubernetes API, attach a ServiceAccount and Role/RoleBinding with minimal permissions. Never put tokens/passwords in labels, annotations, or plain-text manifest files committed to a repo; follow Secret/secret-manager and logging policies.

### 15.3. Scheduling, Autoscaling, and Throughput

`parallelism: 20` does not mean 20 Pods will start immediately. If Nodes lack capacity or affinity/taints/volumes are unmet, many Pods may stay Pending. Cluster Autoscaler, if installed and configured, can add Nodes, but **does not guarantee every Job finishes before its deadline**.

HPA is not a standard tool for autoscaling Jobs based on queue message count. Add-ons like KEDA can support event-driven batch patterns, but those are supplementary mechanisms requiring configuration and understanding, not built-in Job controller features.

### 15.4. Three Types of Evidence Needed After a Job Completes

```text
1. Kubernetes: Job condition Complete=True
2. Business: output matches expected counts, checksum, transaction state
3. Operations: logs, metrics, alerts, audit, and retention
```

If (1) holds but (2) is missing, the batch can still be a **business incident**. If TTL has already deleted the Job/Pods, missing objects do not prove the task executed properly either; you need evidence outside the Pod lifecycle.

## 16. Comprehensive Scenario: Importing 12 CSV Partitions

A team wants to import 12 CSV files numbered 0–11 into a data warehouse. Each file must be processed effectively once in terms of **business outcome**, even though Pods may retry.

### 16.1. Designing with an Indexed Job

```yaml
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 3
```

The application reads `JOB_COMPLETION_INDEX` to pick its file. Each file uses an idempotency key such as `import-2026-11-29:<index>` alongside appropriate transactions/checkpoints.

### 16.2. Index 7 Fails Schema Validation

The Pod for index 7 reads its file and detects a missing required column. It logs the root cause, returns a dedicated exit code, and avoids publishing partial output. With an appropriate `podFailurePolicy`, this can be treated as a **non-retryable** error.

Do not raise `backoffLimit` indefinitely when input itself is invalid. Other indexes may have completed, but **do not treat all 12 files as successful** while index 7 remains failed.

### 16.3. Index 5 Wrote Data Then Lost Connectivity

The Pod for index 5 commits its output successfully, but the Node disappears before the controller records completion. The retry Pod must:

- Check whether the idempotency key/index 5 has already committed.
- If valid output already exists, avoid writing duplicates.
- If only staging data exists, roll back or resume in a controlled manner.
- Exit 0 only after the outcome is verified.

**The Job manages completion counts; the application and storage layer determine data integrity.**

## 17. Self-Check Exercises

### 17.1. Foundational Questions

1. Why does a non-terminating HTTP server typically use a Deployment instead of a Job?
2. How does a standalone Pod with `restartPolicy: Never` differ from a Pod managed by a Job?
3. Is a single container with `exitCode: 0` enough to conclude a Job is Complete?
4. Why does a Job with `completions: 4` not split data into four parts by default?
5. What two quantities do `completions` and `parallelism` control?
6. Can a Job use `restartPolicy: Always` like a Deployment?
7. With `OnFailure`, why should you inspect `lastState.terminated` and `logs --previous`?
8. How does `BackoffLimitExceeded` differ from `DeadlineExceeded`?
9. Does `kubectl wait --timeout=120s` cause a Job to fail after 120 seconds?
10. What does an Indexed Job provide `JOB_COMPLETION_INDEX` for?
11. Why can the same index be rerun and produce duplicate data?
12. Will a Complete Job automatically run again tomorrow? Which object manages scheduling?
13. Does `ttlSecondsAfterFinished` delete database data?
14. A Job is Complete, yet its output is wrong: what additional business contracts need checking?

### 17.2. Completion Calculation Exercise

Given:

```yaml
spec:
  completions: 6
  parallelism: 2
  backoffLimit: 3
```

At a given point, `succeeded=4`, `active=2`, `failed=1`. Answer:

- Is the Job Complete yet?
- How many more successes are needed if no special success policy is configured?
- Must the total number of created Pods equal 6?
- If you increase `parallelism`, are Pending Pods guaranteed to be scheduled immediately?

**Hint:** six successes are required; failed Pods can push total Pod creations above `completions`.

### 17.3. Failure Analysis Exercise

```text
Pod A: Failed, exitCode=23
Pod B: Failed, exitCode=23
Job: Failed=True, reason=BackoffLimitExceeded
```

Before increasing `backoffLimit` or creating a new Job, inspect logs, inputs, retryability, committed output state, permissions, image, and networking. If an unrecoverable schema error occurred, will retrying more solve it?

### 17.4. Idempotency Exercise

A Job sends emails to 1,000 recipients. After sending 700 emails, the Node loses connectivity and the Job restarts from the beginning. Design:

- An idempotency key per campaign + recipient.
- A table recording send status.
- Checkpoints and a resume strategy.
- How to distinguish "called the send API" from "confirmed accepted by the email service."

If the email provider does not support idempotency, can absolute **exactly-once delivery** be guaranteed?

### 17.5. Indexed Job Exercise

An Indexed Job has `completions: 5` and `completedIndexes: "0,1,3-4"`. Which index is still missing? Why is `succeeded=4` not enough? How could two Pods for index 2 cause duplicate side effects?

### 17.6. Hands-On Lab Exercises

In the lab namespace:

1. Read `status.succeeded` of `count-four` using JSONPath.
2. List all Pods of `retry-fail` and read each Pod's exit code.
3. Use `kubectl wait` to wait for the Complete condition of `basic-once`.
4. Check `completedIndexes` of `indexed-five`.
5. Explain why re-applying `basic-job.yaml` does not run the batch a second time.
6. Propose a safe identifier for a new run that avoids writing duplicate outputs.
7. Explain why you must verify context/namespace before deleting a Job.

## 18. Summary

**Job** is the Kubernetes controller for **finite tasks**. A process returning `exitCode: 0` may make a Pod `Succeeded`, but **a Job only becomes `Complete` when Job-level success criteria are met**. With multiple completions there may be multiple Pods; with Indexed Jobs individual indexes must be tracked according to configuration.

`completions` defines the **number of successes**, `parallelism` defines the **target concurrency**, while `restartPolicy`, `backoffLimit`, and `activeDeadlineSeconds` govern behavior on errors or timeouts. Use `Job.status.conditions`, Pod status, exit codes, Events, and logs to distinguish successful execution, retries, and failures.

Most importantly: **Jobs do not guarantee side effects happen exactly once**. Connection drops, retries, and Pod replacements can cause an operation to repeat. Therefore, batch applications require **idempotency, checkpoints, transactions/atomic publishing, and output verification**, alongside appropriate resources, RBAC, Secrets, and observability.

Understanding the three status layers—**process – Pod – Job**—helps you deploy, observe, and troubleshoot Kubernetes batch workloads with solid evidence, clear completion criteria, and safety aligned with desired-state principles.
