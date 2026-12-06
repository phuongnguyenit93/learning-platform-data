# Completions, Parallelism, and Indexed Workloads in Kubernetes Jobs

## 1. The Problem: A Workload with Multiple Independent Parts

A system needs to process 24 data files before generating a report. Running them sequentially in a single Pod is simple but slow; launching 24 Pods simultaneously can exhaust CPU, memory, or database connections. If a Pod fails on the 17th file, the system needs to know which part to rerun, without writing duplicate records for parts that already finished.

Kubernetes provides **Job** to manage finite workloads: running Pods until success or failure criteria are met. Three key settings:

- `spec.completions` — how many **successful completions** are needed, or for an Indexed Job, how many **work indexes** must finish.
- `spec.parallelism` — the maximum number of active Pods the Job controller tries to maintain concurrently, subject to real-world constraints.
- `spec.completionMode` — whether completions are interchangeable (`NonIndexed`) or each index `0..N-1` represents a distinct unit of work (`Indexed`).

**CronJob** adds a **scheduling** layer: at designated times, the CronJob creates Jobs. CronJob does not process data directly and does not replace defining `completions`/`parallelism` on each Job.

This lesson belongs to the **Jobs and CronJobs** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod operations, scheduling, networking, storage, RBAC, resource limits, monitoring, and workload desired state.

After this lesson, you will be able to:

1. Explain the difference between the required number of successes and the concurrency limit.
2. Compare `NonIndexed` Jobs, `Indexed` Jobs, and the work-queue model.
3. Use `JOB_COMPLETION_INDEX` to partition data into deterministic shards.
4. Design **idempotent** processing resilient to retries, Pod replacement, and duplicate index runs.
5. Monitor `active`, `succeeded`, `failed`, `completedIndexes`, Job conditions, and Events.
6. Configure retries/backoff, deadlines, TTL, and resource limits for safe batch execution.
7. Practice standard Jobs, Indexed Jobs, and Jobs spawned by CronJobs in a lab cluster.

> **Scope:** Commands that create, modify, or delete Jobs apply only to a test namespace on a verified cluster context. Do not rerun side-effecting batch jobs on production data without proper idempotency and operational authorization.

## 2. The Job Controller and the Meaning of Desired State

Unlike a Deployment serving long-running applications, a Job aims for **task completion**. The Job controller watches the Job and the Pods it owns, creates additional Pods as needed to meet the completion count, and records results in Job status.

```mermaid
flowchart TB
    User["User / CronJob"] --> API["Job spec: completions, parallelism, completionMode"]
    API --> C["Job controller reconcile"]
    C --> P1["Execution Pod #1"]
    C --> P2["Execution Pod #2"]
    C --> P3["Next Pod when a slot opens"]
    P1 --> S["Pod Succeeded/Failed"]
    P2 --> S
    P3 --> S
    S --> C
    C --> Result["Job status: active, succeeded, failed, indexes, conditions"]
    Result --> Done{"Criteria met?"}
    Done -->|No| C
    Done -->|Yes| Stop["Complete or Failed"]
```

When a Pod fails, the Job may create another Pod or kubelet may restart the container depending on `restartPolicy`, retry configuration, and workload type. **The number of Pods ever created** does not necessarily equal `completions`.

### 2.1. Distinguishing Fields on a Job

| Field | Content | What Not to Assume |
| --- | --- | --- |
| `spec.completions` | Required number of successes, or number of indexes in an Indexed Job | Not the number of Pods running concurrently |
| `spec.parallelism` | Desired concurrency level of the controller | Does not guarantee that exact number of `Running/Ready` Pods at all times |
| `spec.completionMode` | `NonIndexed` (default) or `Indexed` | Does not automatically make a script safe to rerun |
| `status.active` | Number of Pods still considered active by controller status | Not equivalent to processes doing useful data work |
| `status.succeeded` | Number of recorded successful Pods | Not the total records committed in an external system |
| `status.failed` | Number of recorded failed Pods | Not the number of unique failed shards |
| `status.completedIndexes` | Set of completed indexes for an Indexed Job | Not a list of Pod names |
| `status.failedIndexes` | Set of permanently failed indexes when per-index retry is enabled and supported | Does not mean every Failed Pod represents a permanently failed index |
| `status.conditions` | Completion/failure signals or intermediate conditions | Must inspect actual type, status, reason, and message |

These `status` fields are updated **asynchronously** by the controller. Right after a Pod transitions to `Succeeded`, `status.succeeded` on the Job may lag slightly.

### 2.2. Completions and Parallelism by Example

Assume **6 units of work**, each taking roughly 20 seconds, with no errors and no resource constraints:

| `completions` | `parallelism` | Expected Execution | Approximate Ideal Time |
| ---: | ---: | --- | ---: |
| 6 | 1 | Six sequential completions | 120 seconds |
| 6 | 2 | Up to two Pods at once; three waves | 60 seconds |
| 6 | 3 | Up to three Pods at once; two waves | 40 seconds |
| 6 | 6 | Up to six Pods at once; one wave | 20 seconds |
| 6 | 10 | No need to run more than six indexes/completions | ~20 seconds |

These times are for **ideal illustration only**: they exclude scheduling, image pulls, container startup, quotas, I/O, retries, preemption, or skewed shard data.

In the `NonIndexed` case with `completions=6`, six successes may be performed by six different Pods without necessarily processing six distinct "data slices" unless the application is designed to split the work. With `Indexed`, 6 explicitly means indexes `0, 1, 2, 3, 4, 5` must all finish.

**Minimum capacity estimation formula:**

```text
Approx. peak CPU requests = concurrent executing Pods × CPU request per Pod
Approx. peak RAM requests = concurrent executing Pods × RAM request per Pod
```

If `parallelism=3` and each Pod requests `200m CPU`, `128Mi RAM`, the batch alone may require around `600m CPU` and `384Mi RAM`, excluding init containers, sidecars, other rolling workloads, and cluster overhead. A high `parallelism` does not add nodes automatically.

## 3. Job Completion Models to Distinguish

### 3.1. Single Job: One Completion

A Job without explicit `completions`/`parallelism` generally corresponds to one non-parallel successful execution for this lesson's purposes.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: one-shot-demo
  namespace: job-index-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - 'echo "one-time-report"; sleep 2; exit 0'
```

After the Pod finishes successfully, the Job reaches the `Complete` condition. Kubelet does not keep that Pod running indefinitely to serve HTTP like a Deployment. Completed Jobs/Pods may remain in the API for inspection until deleted or cleaned up by TTL.

### 3.2. NonIndexed with Fixed Completions

`NonIndexed` is the default mode. Declare `completions: 6` and `parallelism: 2` to request six **successful** Pods with a concurrency of roughly two Pods.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: NonIndexed
```

**Important limitation:** Kubernetes **does not assign unique indexes** in this mode. If all six Pods run a program that reads and writes the same file without coordination, data can be duplicated or overwritten. `NonIndexed` fits identical tasks, or programs that safely pull units of work from a managed queue.

### 3.3. Indexed: Each Pod Handles a Specific Index

`completionMode: Indexed` requires `completions` to be a positive integer, defining indexes **from 0 to `completions - 1`**.

For example, `completions: 6` and `parallelism: 2`:

- Input should have shards `0, 1, 2, 3, 4, 5`.
- The controller maintains at most roughly two active Pods (subject to failures and actual lifecycle).
- Each Pod is given an index so the script knows its slice of work.
- Once index 0 finishes, that index is recorded as completed. The controller can create a Pod for a remaining index.
- The Job reaches completion only when **all required indexes** succeed, unless a cluster-supported custom success/failure policy is intentionally configured.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
```

**Indexed does not guarantee exactly-once execution:** In scenarios like node communication loss, Pod deletion, or reconciliation races, **more than one Pod may briefly hold the same index**. The controller attempts to record only one success per index and terminate redundant Pods, yet a task that already wrote to an external system can still be executed again. Side effects must be protected at the application layer.

### 3.4. Work-Queue Model Without Fixed Completions

Another pattern has Pods **pull tasks from a queue** and exit once the queue is drained:

```yaml
spec:
  parallelism: 3
  # Omit completions in the work-queue model
```

In a properly designed work-queue pattern, once one Pod exits successfully, the controller stops creating new Pods; the Job is considered complete once the remaining active Pods also exit. Therefore **the application must ensure that a Pod's success genuinely means "the queue has been fully processed"** and that other workers can exit safely.

Do not confuse work queues with Indexed: a work queue decides work items dynamically when pulling from the queue; Indexed uses a fixed set of controller-assigned indexes.

## 4. Indexed Job: Reading the Index and Designing Sharded Data

### 4.1. Where Does the Index Appear?

For an Indexed Job, Kubernetes exposes the index to the container via the `JOB_COMPLETION_INDEX` environment variable. Pods carry the `batch.kubernetes.io/job-completion-index` annotation; modern Kubernetes versions may also expose the index as a Pod label of the same name. For portability, rely on the standard environment variable inside the worker and verify actual Pod metadata.

Example inside the container:

```sh
set -eu
echo "My completion index: $JOB_COMPLETION_INDEX"
```

When a Job has `completions: 6`, valid indexes are `0` through `5`. The script should validate its input and never assume the index is a globally unique transaction ID. Two **separate Job creations** will both have Pods with `JOB_COMPLETION_INDEX=0`.

### 4.2. Static Partitioning via Modulo Arithmetic

Given 24 records with IDs 0 through 23 and six shards, each index `i` processes records satisfying:

\[
\operatorname{recordId} \bmod 6 = i
\]

| Index | Assigned Records |
| ---: | --- |
| 0 | 0, 6, 12, 18 |
| 1 | 1, 7, 13, 19 |
| 2 | 2, 8, 14, 20 |
| 3 | 3, 9, 15, 21 |
| 4 | 4, 10, 16, 22 |
| 5 | 5, 11, 17, 23 |

In this simple model, these sets are **disjoint** and cover all 24 records. That guarantees **partition mapping**, not that a record is written strictly once if a Pod for the same index reruns.

Pros: simple, deterministic, no queue required. Cons: shards can have uneven workloads; changing the shard count from 6 to 8 mid-batch **alters record assignment**. Therefore, lock the shard count and data version for a Job run, and never change `completions` mid-run without a supporting design.

### 4.3. Other Ways to Partition Work

| Partitioning Approach | Suitable When | Caveats |
| --- | --- | --- |
| ID modulo | IDs are evenly distributed and deterministically computed | Prone to skew when IDs/data are uneven |
| ID ranges | Data is ordered and easy to split into intervals | Trailing shard or hot ranges may be heavier |
| Shard list stored in object storage | An index → input files manifest exists | Must version the manifest; control read/write permissions |
| Hash partitioning | Keys are fairly uniform | Must use a stable hash algorithm that does not change across retries |
| Work queue with lease/ack | Work units are unknown ahead of time or heavily skewed | Requires queue, retries, visibility timeouts, and consumer idempotency |

An Indexed Job fits best when you know the **set of indexes to complete** up front and have a clear mapping from index to work. If task counts vary continuously over time, a work queue may be a better fit.

## 5. Why Idempotency Is Necessary Even with Indexed Jobs

Kubernetes Jobs exhibit **at-least-once-like** operational behavior in many real-world scenarios: kubelet/controllers can retry after errors, connection drops, or timeouts. Indexing identifies the shard; it **does not create exactly-once transactions** with databases or object storage.

Suppose index 2:

1. Processes records `2, 8, 14, 20`.
2. Writes results to the database successfully.
3. The Pod loses connection to the API server before `Succeeded` status is recorded.
4. A replacement Pod may run **index 2 again**.
5. If `INSERT` operations are unconditional, records may be duplicated.

Recommended measures to combine:

- **Idempotency key:** such as `run-id + index + record-id`. Tie `run-id` to the input dataset and business batch run, not just the Pod index.
- **Upsert/unique constraint:** write to tables with unique keys and proper transactions so reruns do not duplicate results.
- **Atomic publish:** write staging results to an attempt-specific path; publish final results only via conditional commit/rename/manifest steps, ensuring storage supports the required atomic operation.
- **Checkpointing:** persist progress durably for large shards so reruns can resume from uncommitted records.
- **Lease/fencing token:** if two attempts of the same index could write concurrently, enforce exclusion or fencing at the target system.
- **Immutable input data:** bind `run-id` to a snapshot/version; avoid retries of the same index reading mutated input data.

**Avoid abusing "skip if output file already exists."** A file could be half-written before a process crashed. Only consider a shard complete when there is a **verified commit marker** (such as a completion manifest or database transaction), not merely the presence of a file.

## 6. Retries, Per-Index Failures, and Operational Limits

### 6.1. `restartPolicy` and `backoffLimit`

Job Pod templates commonly use:

- `restartPolicy: Never` — a failing container is not restarted in the same Pod; the Job controller may create another Pod if retries remain.
- `restartPolicy: OnFailure` — kubelet may restart a failing container inside the Pod, and the Job controller tracks Job backoff.

Job templates **do not use** `restartPolicy: Always` for app containers like a Deployment. For Indexed Jobs requiring clear tracking of each attempt, `Never` is usually easier to diagnose.

`spec.backoffLimit` caps failed attempts before the Job is marked failed per controller logic. Do not read it as "each index gets that many retries": by default, it is a **Job-level** retry limit, so concentrated errors on one shard can fail the entire Job.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo index=$JOB_COMPLETION_INDEX"]
```

This snippet illustrates retry configuration; real use requires proper job logic, inputs, and resource constraints.

### 6.2. `backoffLimitPerIndex`: Controlling Failures Per Shard

Kubernetes versions supporting **backoff limit per index** allow bounding retries independently for each index. When configured properly, a Job can continue processing other indexes even if one index fails.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo shard=$JOB_COMPLETION_INDEX"]
```

This is a **syntax illustration**, not a failure-inducing lab; check your cluster version and API features before applying. `backoffLimitPerIndex` requires `restartPolicy: Never`. `maxFailedIndexes` sets a threshold of failed indexes beyond which the controller may terminate remaining active Pods and fail the Job instead of continuing with other indexes.

Key distinctions:

| Situation | Meaning |
| --- | --- |
| A Pod for index 3 fails its first run | Another attempt may be created for index 3 if retries remain |
| Index 3 exhausts its retries | Index 3 may be recorded in `failedIndexes` |
| Indexes 0, 1, 2 already finished | Their successful progress can remain recorded in `completedIndexes` |
| One or more indexes permanently fail | The Job does not achieve "all indexes succeeded" under default settings |
| `maxFailedIndexes` threshold exceeded | Controller may stop remaining Pods early to save resources |

Do not use `backoffLimitPerIndex` if your environment does not support it or you have not defined how to handle failed shards. Data pipelines require a **manifest of completed/failed indexes and a rerun procedure**.

### 6.3. `podFailurePolicy`, Timeouts, and Intentional Retries

Not all failures should be retried equally:

- Transient network errors may be reasonable to retry with backoff.
- Invalid input should typically fail fast and stop the shard.
- OOMs may require raising memory limits or fixing algorithms before retrying.
- Missing RBAC/IAM permissions are not fixed by repeated retries.

Depending on API version, `podFailurePolicy` can trigger actions by exit code/Pod condition, including ignoring certain failures, failing the whole Job, or failing an index when per-index mechanics are supported. Review schema and compatibility—especially rule precedence—before enabling.

Time limits:

| Field | Purpose | Key Points |
| --- | --- | --- |
| `activeDeadlineSeconds` | Job-level active runtime limit | Can terminate the Job even with retries left; not a per-shard timeout |
| `backoffLimit` | Job-level failure retry limit | Does not guarantee enough retries for every index |
| `backoffLimitPerIndex` | Per-index retry limit | API-dependent and requires compatible configuration |
| `ttlSecondsAfterFinished` | Requests the TTL controller to clean up finished/failed Jobs | Deleting the Job may cascade to owned Pods; not long-term log storage |

For critical data processing, design **output/log/audit storage outside the Pod lifecycle**, because cleaned-up Jobs will not retain investigation details forever.

### 6.4. Do Not Assume Exact Pod Count Equals `completions`

Alongside succeeded Pods, you may see Pods that failed, were evicted, are terminating, or were recreated due to controller reconciliation. At a given moment, `Terminating` Pods may overlap with newly started replacement Pods. Thus, the visible Pod count in tables **can exceed `parallelism` during transitions**, and total Pods created over the Job's lifetime can exceed `completions`.

This does not mean the Job controller is ignoring configuration. To evaluate, inspect `active`, `succeeded`, `failed`, Pod status, Events, and the active control policies supported by the cluster.

## 7. Lab A: NonIndexed Job with Multiple Completions

The first experiment demonstrates that `completions` differs from `parallelism` even without indexing.

**Prerequisites:** `kubectl` access to a practice cluster with permissions to create namespaces/Jobs, ability to pull `busybox:1.36`, and enough capacity for a few small Pods. Examples use context `kind-lab-k8s`; replace with your **actual lab context** and verify the API endpoint. Do not run this experiment on a production cluster.

### 7.1. Verify Context and Create Namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace job-index-lab
```

If namespace `job-index-lab` already exists, stop at the creation step and verify ownership/resources before using it. Never delete data in a shared namespace just because a lab name collided.

### 7.2. Create the NonIndexed Job

Save the following to `nonindexed-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: nonindexed-demo
  namespace: job-index-lab
  labels:
    app.kubernetes.io/name: batch-demo
spec:
  completions: 4
  parallelism: 2
  completionMode: NonIndexed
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
              echo "non-indexed attempt started at $(date -u)"
              sleep 5
              echo "completed one interchangeable task"
          resources:
            requests:
              cpu: "20m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

There is no `JOB_COMPLETION_INDEX` in this program; each Pod simply runs an identical simulated task.

Validate and apply in the lab cluster:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f nonindexed-demo.yaml
kubectl --context=kind-lab-k8s apply -f nonindexed-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get job nonindexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=nonindexed-demo -o wide
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/nonindexed-demo --timeout=180s
```

Expect the Job to reach `Complete` after **four successful Pods**; normally at most two Pods are active at once. If images fail to pull or containers error out, the outcome may differ and requires diagnosis before drawing conclusions.

### 7.3. Observe Status and Understand Limits

```bash
kubectl --context=kind-lab-k8s -n job-index-lab get job nonindexed-demo -o yaml
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=nonindexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab \
  logs -l batch.kubernetes.io/job-name=nonindexed-demo --prefix=true --tail=-1
```

Pods will have different names, but **are not assigned deterministic indexes** like an Indexed Job. Never infer "the third Pod processed chunk 3" from Pod name order, log order, or creation time.

## 8. Lab B: Indexed Job Processing 24 Records Across Six Shards

This is the main hands-on lab. We create **6 indexes**, where each index computes and prints records matching `recordId % 6 == index`. The workload writes nothing to a database or object storage, so reruns **produce no side effects**. When applying this pattern to real data, add idempotency as covered in Section 5.

### 8.1. Indexed Job Manifest

Save to `indexed-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-demo
  namespace: job-index-lab
  labels:
    app.kubernetes.io/name: batch-demo
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimit: 3
  template:
    metadata:
      labels:
        app.kubernetes.io/component: shard-worker
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              index="$JOB_COMPLETION_INDEX"
              echo "starting index=$index"
              case "$index" in
                0|1|2|3|4|5) ;;
                *) echo "index invalid: $index" >&2; exit 2 ;;
              esac
              record=0
              total=6
              while [ "$record" -lt 24 ]; do
                if [ $((record % total)) -eq "$index" ]; then
                  echo "index=$index record=$record"
                fi
                record=$((record + 1))
              done
              sleep 12
              echo "finished index=$index"
          resources:
            requests:
              cpu: "25m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Why is this a genuine Indexed Job?**

- `completionMode: Indexed` causes the controller to assign indexes 0–5 to the Pods.
- `parallelism: 2` sets the desired concurrency; as one index completes, the controller can create a Pod for a remaining index.
- The script uses `JOB_COMPLETION_INDEX` **to actually select records**, not just print it.
- `restartPolicy: Never` keeps each attempt in a separate Pod, making logs and retries easy to trace.
- `sleep 12` is purely to make observation easier in the lab; it is **not** a real data-coordination mechanism.

### 8.2. Apply and Watch Progress

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f indexed-demo.yaml
kubectl --context=kind-lab-k8s apply -f indexed-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get job indexed-demo -o wide
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo \
  -L batch.kubernetes.io/job-completion-index
```

On versions supporting the index label, the extra column added by `-L` shows which index each Pod is handling. If the column is missing or empty, check the Pod's `metadata.annotations` and the `JOB_COMPLETION_INDEX` value in logs; avoid manually adding system labels.

Watch progress:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo --watch
```

Stop the watch with Ctrl+C once you have seen enough. From another terminal or after watching, wait for the Job:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/indexed-demo --timeout=180s
kubectl --context=kind-lab-k8s -n job-index-lab get job indexed-demo -o yaml
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo -o wide
```

Note that `kubectl get pods --watch` keeps watching until stopped by the user; do not place it directly before `kubectl wait` in **the same non-interactive terminal session**.

### 8.3. Read Results Across All Shards

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  logs -l batch.kubernetes.io/job-name=indexed-demo \
  --prefix=true --tail=-1 --max-log-requests=10
```

`--prefix` identifies the Pod/container for each log line; `--max-log-requests` permits fetching logs from multiple Pods. Line ordering across Pods is **not guaranteed** to match index order or completion time because streams run concurrently.

Expect to see six index groups, each containing four records matching the table in Section 4.2. Check Job status:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  get job indexed-demo \
  -o jsonpath='{.spec.completions}{"\n"}{.spec.parallelism}{"\n"}{.status.succeeded}{"\n"}{.status.completedIndexes}{"\n"}'
```

Under error-free conditions, `succeeded` typically reaches 6 and `completedIndexes` represents `0..5` in compact notation, such as `0-5`. How the index set is encoded is a status implementation detail; do not write parsers assuming six comma-separated elements.

To inspect each Pod individually, list Pod names with `get pods` and run `kubectl logs pod/POD_NAME -c worker`. Do not run `kubectl logs job/indexed-demo` thinking it dumps logs from **all** six Pods; the Job-targeted command picks one matching Pod.

### 8.4. Changing Parallelism While the Job Is Running

The `sleep 12` gives an observation window. If the Job is **not yet Complete** and capacity allows, you can try raising **parallelism** from 2 to 3:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  patch job indexed-demo --type=merge -p '{"spec":{"parallelism":3}}'
kubectl --context=kind-lab-k8s -n job-index-lab \
  get job indexed-demo -o yaml
```

This may increase active Pods around that moment, though seeing three Pods is not guaranteed if the Job is nearly done or the cluster lacks capacity. This is a **lab write operation**—do not do this on live production data batches without capacity planning.

Do not attempt to mutate `completionMode` on a running Job; it defines the job's execution semantics, not a safe toggle between NonIndexed and Indexed.

### 8.5. Verifying Coverage and Missing Results

Business-level completion verification should include:

1. Expected index set: `{0,1,2,3,4,5}` for `completions=6`.
2. Each index has **committed** results for its record set.
3. No records were processed/written in duplicate outside the idempotent design.
4. No indexes are still pending retry or permanently failed.
5. Total valid records equal 24 and contents pass checksum/business boundary checks.

Kubernetes only knows that Pods `Succeeded` based on exit codes and controller state. If a script writes corrupted data and still exits `0`, the Job **can still report Complete**. Always verify actual results outside Kubernetes.

## 9. CronJob: Scheduling Indexed Jobs Without Confusing Concurrency with Parallelism

A **CronJob** stores a schedule and a `jobTemplate`; at scheduled times, the CronJob controller creates a **new Job**. Each run is an independent Job with its own set of indexes.

```mermaid
flowchart LR
    CR["CronJob: schedule, concurrencyPolicy, jobTemplate"] -->|"Schedule due"| J1["Job run A"]
    CR -->|"Next schedule"| J2["Job run B"]
    J1 --> I1["Indexes 0..N-1 of A"]
    J2 --> I2["Indexes 0..N-1 of B"]
    I1 --> O["Outputs distinguished by run-id"]
    I2 --> O
```

**Two completely distinct concurrency layers:**

- `CronJob.spec.concurrencyPolicy` controls whether **Jobs from the same CronJob can overlap across schedules**.
- `CronJob.spec.jobTemplate.spec.parallelism` controls **how many Pods run concurrently inside each individual Job**.

`concurrencyPolicy: Forbid` does **not** set `parallelism: 1`; a single Job can still run multiple Pods in parallel. It only prevents the CronJob from creating the next scheduled Job while an earlier Job from **that same CronJob** is still active.

### 9.1. `concurrencyPolicy` Options

| Policy | Behavior for Jobs Created by the Same CronJob | Notes |
| --- | --- | --- |
| `Allow` (default) | Multiple Jobs may overlap in time | Two schedules could process the same data region if `run-id` is not separated |
| `Forbid` | Skips the next schedule while the previous Job is still active | Not an unconditional "catch-up queue"; watch missed schedules/deadlines |
| `Replace` | Replaces the currently running Job with a new Job at schedule time | May terminate an unfinished batch; requires checkpoints/idempotency |

These policies only apply within the scope of Jobs managed by **one CronJob**; they do not block manual Jobs or other CronJobs from operating on the same data. That is why idempotency keys and coordination at the data layer remain essential.

### 9.2. Example CronJob Creating an Indexed Job

To avoid unintended automatic batch runs while learning, the configuration defaults to **suspended**. Save `indexed-cronjob-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: indexed-schedule
  namespace: job-index-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      completions: 3
      parallelism: 2
      completionMode: Indexed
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
                  set -eu
                  echo "scheduled batch: index=$JOB_COMPLETION_INDEX"
                  sleep 2
                  echo "index=$JOB_COMPLETION_INDEX done"
              resources:
                requests:
                  cpu: "20m"
                  memory: "16Mi"
                limits:
                  cpu: "100m"
                  memory: "64Mi"
```

`timeZone` requires Kubernetes support for this field; on older clusters that do not support it, check the version and API docs before use. `suspend: true` prevents the CronJob from creating Jobs automatically on schedule. It does **not** mean an already-existing Job will be stopped.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f indexed-cronjob-demo.yaml
kubectl --context=kind-lab-k8s apply -f indexed-cronjob-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get cronjob indexed-schedule
```

Safer than waiting for a real clock tick: **create a manual Job from `jobTemplate`** even while the CronJob is suspended:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  create job manual-from-schedule --from=cronjob/indexed-schedule
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/manual-from-schedule --timeout=180s
kubectl --context=kind-lab-k8s -n job-index-lab \
  get cronjob,jobs,pods
```

Job `manual-from-schedule` gets `completions=3` and `parallelism=2` from the template. It is **not a scheduled automatic run** and is not governed by the CronJob's `concurrencyPolicy` the way CronJob-created Jobs are. Do not rerun `create job` with the same name while that Job still exists.

### 9.3. Schedules Do Not Guarantee Exactly-Once

The CronJob controller can create Jobs late or miss a schedule, and in certain circumstances may create multiple Jobs for a single scheduled time. Therefore, tasks must be **idempotent** and distinguish each `run-id`/processing window.

For daily reports, do not rely solely on "current date when the Pod starts" as the data key if a Job might run late past midnight. Pass the **confirmed data window or scheduled timestamp** into the Job and log/commit under that key. Check missed-schedule behavior, `startingDeadlineSeconds`, `suspend`, and timezone support for each cluster version.

A design pattern:

```text
batch-key = fixed business-date / window-id
shard-key = batch-key + completion-index
record-key = batch-key + record-id

Each result is committed only when shard-key and record-key do not yet exist,
or when the result version permits a conditional update.
```

## 10. Failure Scenarios and Diagnosis

Start with read-only commands:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab get jobs -o wide
kubectl --context=kind-lab-k8s -n job-index-lab get pods -o wide
kubectl --context=kind-lab-k8s -n job-index-lab describe job indexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s -n job-index-lab get cronjobs
```

| Symptom | Likely Cause | How to Verify and Handle |
| --- | --- | --- |
| Job does not reach `Complete` | Incomplete indexes, failing Pods, waiting for retry | `describe job`, `status.completedIndexes`, Pod logs/Events |
| Job reports `Failed` even though some indexes succeeded | `backoffLimit` exhausted or index failed by policy | Check conditions, `failedIndexes` if available, and each Pod's exit code |
| Many `Pending` Pods | Scheduler lacks CPU/RAM, quota, taints, or volumes | `describe pod`, node allocatable, ResourceQuota |
| Pod `ImagePullBackOff` | Wrong image, registry/credential error | Events, imagePullSecrets, registry/network |
| Pod repeatedly `Error` / `CrashLoopBackOff` | Script error, missing dependency, OOM, or Pod retry policy | `logs --previous` where applicable, `lastState`, exit code |
| `completions=6` but more than six Pods appeared | Pod failures/replacements or transient duplicate runs | Group by index, Pod UID, status, and Events |
| Two Pods share the same completion index | Controller recreation during race/node failure | Check commits/idempotency; do not assume exactly-once |
| One shard runs much longer than all others | Data skew, I/O, or slow processing node | Logs per index, execution duration, data distribution |
| Logs from `job/name` show only one Pod | Command selects a single Pod rather than all | Use `logs -l ... --prefix --tail=-1` or query each Pod |
| `parallelism` raised but Pod count does not grow | Job nearly Complete, quota/capacity shortfall, controller lag | Job/Pod status, Events, node resources |
| CronJob creates no Jobs | `suspend: true`, schedule not due, deadline, timeZone, controller issue | `describe cronjob`, schedule, and Events |
| CronJob creates overlapping Jobs | `concurrencyPolicy: Allow` or Jobs created outside CronJob | Check ownerReferences, schedule, business `run-id` |
| Job deleted before logs were read | TTL cleanup or CronJob history retention | Store logs/metrics externally; configure appropriate retention |
| Job `Complete` but data is missing | Script exited 0 despite errors; wrong shard/commit mapping | Check data, checksums, and idempotency keys, not just Job status |

### 10.1. Quick Investigation Workflow

1. **Right target?** Verify context, namespace, Job/CronJob name, and RBAC permissions.
2. **Was the Job created?** For CronJobs, inspect schedule, `suspend`, `startingDeadlineSeconds`, and history.
3. **Were Pods created and scheduled?** Check Events, quotas, requests/limits, and nodes.
4. **Where is each index?** Inspect `completedIndexes`, `failedIndexes` (if present), Pod indexes, and logs.
5. **Why hasn't it finished?** Check exit codes, `backoffLimit`, timeouts, storage/DB/network errors.
6. **Is the output accurate?** Check record counts, checksums/transaction counts, duplicate retries.
7. **Fix at the declarative source:** Update manifests/pipeline/worker logic rather than merely deleting Pods or blindly rerunning the entire Job.

When rerunning a batch that produces real effects, determine **which shards already committed**, which shards can be reprocessed, and which idempotency keys apply. A new Job does not automatically know what an earlier Job accomplished unless the system persisted that state.

## 11. Production Operations: Capacity, Security, and Data Lifecycle

### 11.1. Choosing Parallelism Based on Bottlenecks

`parallelism` should reflect the load and capacity of **downstream systems**, not just node CPU. For example, if each worker opens five DB connections, `parallelism=20` can open roughly 100 concurrent connections, on top of other apps. If the DB only supports 40 batch connections, raising `parallelism` may **slow down** total runtime instead of speeding it up.

Monitor:

- CPU/RAM requests and limits of each worker.
- Scheduler Pending states, node autoscaling, quota, and active Pods.
- IOPS, storage throughput, network egress, and retry frequency.
- DB connection pools, lock contention, and external API rate limits.
- Runtime skew across shards and overall completion latency.
- Failed index counts, attempts per index, and duplicate rate on reruns.

### 11.2. RBAC and Secrets

Teams running Jobs typically need `create/get/list/watch` on Jobs/Pods in the relevant namespace, not full cluster-admin. Workers need Kubernetes API access only if the task actually requires it. When Secrets or object storage credentials are needed:

- Prefer Workload Identity or a least-privilege ServiceAccount; never embed tokens directly in YAML/commands/logs.
- Mount or supply credentials strictly for their intended purpose; audit both RBAC and external service permissions.
- Set `securityContext`, resource constraints, and network policies per security requirements.
- Beware logging sensitive data; shards might log inputs or outputs containing PII.
- Choose TTL and log retention compatible with audit regulations; cleaning up a Job does not erase external data.

### 11.3. Separating Pod Termination from Batch Correctness

A `Complete` Job only proves the controller observed successful Pod results under Job mechanics. For critical data, add a **business reconciliation** step after the Job:

```text
1. Confirm Job Complete and expected index set.
2. Read the committed result manifest for each index.
3. Verify record counts, checksums, and business error counts.
4. Publish the complete result set via an atomic/transactional operation.
5. Record run-id, input version, status, timestamp, and owner.
```

If step 3 fails, raise a **business batch failure** even though the Job reported `Complete`. Conversely, a Pod failing after committing must not be rerun without idempotency checks.

### 11.4. Safe Lab Cleanup

Only once you confirm `job-index-lab` belongs solely to this lab, holds no Jobs serving other purposes, and needs no logs preserved:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n job-index-lab \
  get jobs,cronjobs,pods
kubectl --context=kind-lab-k8s delete namespace job-index-lab
```

Deleting the namespace deletes **all namespaced resources** inside it. In a shared namespace, never delete the entire namespace; delete only the demo Jobs/CronJobs whose ownership you verified. Data written to external databases or object storage **is not deleted** when Kubernetes Jobs are deleted.

## 12. Exercises and Assessment Scenarios

### Exercise 1 — Predicting Pod Counts

A `NonIndexed` Job has `completions=8`, `parallelism=3`. If each run takes 10 seconds with no failures, estimate the ideal runtime; explain why total Pods created in practice can exceed 8.

### Exercise 2 — Mapping Records to Indexes

An Indexed Job has `completions=4` and 20 records `0..19`. Using `recordId % 4` to split, list the records for each index. If `parallelism` changes from 2 to 4 while `completions` stays the same, does the data mapping change?

### Exercise 3 — Retries and Single Execution

Index 1 finishes writing four records to the database, then the Pod is lost before the controller records `Succeeded`. The Job creates a retry Pod for index 1. Propose an idempotency key, database constraint, and commit mechanism so rerunning does not create duplicate data.

### Exercise 4 — When One Index Fails Repeatedly

A Job has `completions=6`, `parallelism=3`; index 4 fails due to invalid input while all other indexes succeed. Compare the effects of Job-level `backoffLimit` versus `backoffLimitPerIndex`. When should the business batch be marked failed, and when can only shard 4 be backfilled?

### Exercise 5 — Two Concurrency Layers

A CronJob runs every 5 minutes, each Job takes 8 minutes, and each Job has `parallelism=4`. Compare `Allow`, `Forbid`, and `Replace`; explain why `Forbid` does not mean "only one Pod running" and why a Job started via `kubectl create job --from=cronjob/...` is not an automatic scheduled run.

### Exercise 6 — Analyzing a Job That Reports Complete with Wrong Results

After the Indexed lab, the Job reports `Complete` with all `completedIndexes`, yet object storage only contains 20/24 records. Propose causes: script exited 0 on write failure, input data changed, wrong partition mapping, non-atomic write, or overwritten output. What checks should run before publishing results?

### Exercise 7 — Production Batch Design

Design an Indexed Job to process 1,200 files across 24 shards. Suppose each worker requests `250m CPU`, `256Mi RAM` and opens two DB connections. Compute resource demand and connection counts at `parallelism=6` and `parallelism=12`. Choose a value based on cluster and DB capacity, and outline a retry/monitoring/TTL plan.

## 13. Key Takeaways

- **`completions` is the completion target; `parallelism` is the desired concurrency.** Do not infer Ready Pod count or real-world throughput directly from these two numbers alone.
- **NonIndexed** counts interchangeable successes; **Indexed** requires completing specific indexes from `0` to `completions-1`.
- **`JOB_COMPLETION_INDEX`** helps scripts select their data slice, but **does not guarantee only one Pod/attempt ever ran that index**.
- **Idempotency is mandatory whenever side effects exist.** Combine `run-id`, index, `record-id`, transactions/unique constraints, and verifiable commits.
- **Retries are controlled at multiple layers:** Pod `restartPolicy`, Job `backoffLimit`, and `backoffLimitPerIndex` when supported by the cluster.
- **CronJob schedules Jobs**; `concurrencyPolicy` applies across Jobs of the same CronJob, distinct from Pod `parallelism` inside each Job.
- **Job Complete does not automatically guarantee correct data.** Always verify index coverage, outputs, and business conditions.
- **Safe operations** require quotas, resource requests, RBAC/Secrets, metrics, TTL/log retention, and controlled rerun procedures.

### References

- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [Kubernetes — Indexed Job for Parallel Processing](https://kubernetes.io/docs/tasks/job/indexed-parallel-processing-static/)
- [Kubernetes — Fine Parallel Processing Using a Work Queue](https://kubernetes.io/docs/tasks/job/fine-parallel-processing-work-queue/)
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- [Kubernetes — Job API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/job-v1/)
- [Kubernetes — TTL Controller for Finished Resources](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/)
- [Kubernetes — Resource Requests and Limits](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
