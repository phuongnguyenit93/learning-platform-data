# Restart Policy, backoffLimit, and Handling Failed Runs

> **Chapter:** Jobs and CronJobs  
> **Context:** In Kubernetes, Deployments keep Pods running continuously, whereas a **Job** targets finite work with a clear end—such as exporting reports, processing a data batch, or running maintenance tasks. **CronJob** creates Jobs on a schedule. When a task fails, Kubernetes can restart the container or create a new Pod, but it has no automatic knowledge of how far business operations progressed. Therefore, understanding `restartPolicy`, `backoffLimit`, and **idempotency** is essential for operating batch workloads safely.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **CronJob → Job → Pod → container** lifecycle, success/failure states, and each controller's responsibility boundaries.
2. Distinguish `restartPolicy: Never` from `restartPolicy: OnFailure`; explain why `Always` is invalid for a Job's Pod template.
3. Understand `backoffLimit`, backoff-paced retries, how failed Pods and container restarts are counted, and their effect on `Job.status`.
4. Distinguish `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`, completion count `completions`, and concurrency `parallelism`.
5. Use `podFailurePolicy` to classify retryable errors, non-retryable errors, and infrastructure disruptions.
6. Combine Job retries with `CronJob.schedule`, `concurrencyPolicy`, `startingDeadlineSeconds`, Job history, and `timeZone`.
7. Deploy examples of a succeeding Job, a failing Job with `Never`, a failing Job with `OnFailure`, and a scheduled CronJob; inspect Logs, Events, and individual Pod statuses.
8. Design workloads tolerant of **at-least-once execution**, preventing duplicate transactions/emails/writes when Pods retry or CronJobs spawn multiple Jobs.
9. Build a runbook to diagnose scheduling, image, resource, exit code, OOM, deadline, policy, quota, and rerun issues.

---

## 1. A Job Is Work to Be Completed, Not a Forever-Running Service

A **Job** describes the goal of running a task until completion criteria are met or it is determined to have failed according to configuration. Typically, the job runs and exits with code `0` upon finishing.

Example:

```text
Job export-report
  └── Pod export-report-xxxxx
       └── container export
            ├── read data
            ├── generate report file
            ├── write durable output
            └── exit 0
```

The Job controller watches the status of Pods it manages. If they terminate successfully per configuration, the Job receives condition `Complete`. If failure counts or deadlines exceed thresholds, the Job may receive condition `Failed`.

**Contrast with Deployment:** When a Deployment Pod's container exits completely, kubelet/the container controller strives to bring the application back to a continuous running state. A Job wants to **finish**, not keep containers alive indefinitely.

### 1.1. CronJob Creates New Jobs Over Time

```mermaid
flowchart TD
    CRON["CronJob: schedule, concurrencyPolicy, jobTemplate"] -->|"Schedule due"| J1["Job run-A"]
    CRON -->|"Next schedule"| J2["Job run-B"]
    J1 --> P1["Pod attempt A1"]
    J1 --> P2["Pod attempt A2 if retry needed"]
    J2 --> P3["Pod attempt B1"]
    P1 --> DONE1["Succeeded or Failed"]
    P2 --> DONE1
    P3 --> DONE2["Succeeded or Failed"]
```

**A CronJob is not a single Pod running repeatedly forever.** Each scheduled tick normally creates a new Job object, and that Job manages the Pods needed to finish the work.

Distinguish three layers:

| Layer | Object | When the Task Errors |
| --- | --- | --- |
| Schedule | `CronJob` | Decides the next schedule, whether to create a new Job, and concurrency policy |
| Execution run | `Job` | Tracks Pods/attempts, retries, and `Complete`/`Failed` conditions |
| Process | `Pod` and container | Runtime executes, records exit code, restarts container if policy permits |

If one Job fails, **it does not mean the CronJob itself is permanently broken**. The CronJob can continue creating Jobs on subsequent schedules; failures of each individual run must be monitored separately.

### 1.2. When Is a Task Counted as Successful?

By default, a Job without complex `completions` settings typically needs **one Pod to complete successfully**. With a main container running and exiting `0`, the Pod can transition to phase `Succeeded`; the Job controller then records completion when criteria are satisfied.

However:

- `exit 0` only proves **the process ended in a way the application reported as success**.
- Kubernetes does not know whether the report file was completely written or an email reached the right recipient.
- If the application returns `0` even though a transaction failed, the Job may still be treated as successful.
- If the application writes data successfully but crashes **before returning exit 0**, Kubernetes may retry and execute the same work again.

Hence, **the success/failure contract must be properly designed in application code**, not just in manifests.

---

## 2. Pod Lifecycle and Exit Codes for Batch Workloads

A container can be in one of the following states:

- **Waiting:** not yet running, waiting for image pull, config, restart after crash, etc.
- **Running:** process is executing.
- **Terminated:** process has ended, showing `exitCode`, `reason`, `startedAt`, `finishedAt`.

Example container status representation:

```yaml
status:
  containerStatuses:
    - name: worker
      state:
        terminated:
          exitCode: 42
          reason: Error
```

This is an **illustrative API status excerpt**, not a manifest to apply. Kubelet updates this information based on runtime observation.

| Exit Code / Condition | Initial Interpretation | Appropriate Action |
| --- | --- | --- |
| `0` | Process reported normal termination | Job may count a successful completion |
| Non-zero | Process reported failure | Read logs and check the meaning of the app error code |
| `OOMKilled` | Container terminated for exceeding memory limit as recorded by runtime | Inspect memory limit/peak usage, not just retry |
| `Error`, `CrashLoopBackOff` | Process failed or in restart backoff | Distinguish code, config, dependency, and policy bugs |
| `ImagePullBackOff` | Unable to pull image to start | Check registry, image reference, and credentials |
| `Pending`/`FailedScheduling` | Pod could not be scheduled yet | Inspect requests, quota, affinity, taints, and nodes |
| `Evicted`/`DisruptionTarget` | Pod affected by node condition/disruption depending on context | Read Events and Pod conditions; may classify separately from business bugs |

**A Pod that cannot start and a Pod that ran and returned `exit 42` are two distinct failure modes.** Increasing `backoffLimit` will not fix a bad image, an unmountable PVC, or resource requests exceeding cluster capacity.

### 2.1. `CrashLoopBackOff` Is Not a Job Phase

`CrashLoopBackOff` is a waiting reason indicating the container is waiting to restart under backoff, commonly shown in the `STATUS` column of `kubectl get pods`. It is not a separate phase in `Pod.status.phase`; the phase may remain `Running` while kubelet manages and restarts the container.

Inspect them together:

```bash
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab describe pod POD_NAME
kubectl -n job-retry-lab get pod POD_NAME -o yaml
```

Replace `POD_NAME` with the actual Pod name; check `containerStatuses[].state`, `lastState`, `restartCount`, `ready`, and Events.

---

## 3. `restartPolicy`: Restart the Container or Create Another Pod?

For **Job-managed Pod templates**, the typically valid values are:

```yaml
spec:
  template:
    spec:
      restartPolicy: Never
```

or:

```yaml
spec:
  template:
    spec:
      restartPolicy: OnFailure
```

Do not use `restartPolicy: Always` for a Job. CronJobs embed a Job template, so Pods of CronJob-spawned Jobs also require `Never` or `OnFailure`.

### 3.1. `Never`: Container Fails, Pod Ends, Job May Create a New Pod

With `restartPolicy: Never`, kubelet **does not restart a terminated container** merely because the process exited non-zero. The Pod may transition to phase `Failed`. If the Job has not exceeded its failure threshold and still needs completions, **the Job controller may create a new Pod** to retry.

Example:

```text
Job retry-never
  ├── Pod retry-never-a1 → worker exit 17 → Pod Failed
  ├── Pod retry-never-a2 → worker exit 17 → Pod Failed
  └── Pod retry-never-a3 → worker exit 0  → Pod Succeeded
```

Pods have **different UIDs/names** and may be scheduled onto different nodes. Data in `emptyDir`/container filesystem of the old Pod **does not carry over** to the new Pod; durable data must be stored outside the Pod or in an appropriate volume.

**Benefit of `Never`:** Separate failed Pods are generally easier to investigate because they retain terminal status and respective logs (until cleaned up). It is also required for certain Job failure-classification features such as `podFailurePolicy`.

### 3.2. `OnFailure`: May Restart Container Inside the Same Pod

With `restartPolicy: OnFailure`, if the process exits non-zero, kubelet may **restart the container inside the same Pod** using its retry/backoff mechanism. `restartCount` increases while the Pod name does not necessarily change.

```text
Job retry-onfailure
  └── Pod retry-onfailure-p1
       └── worker
            ├── run 1 → exit 17
            ├── kubelet restart, backoff
            ├── run 2 → exit 17
            ├── kubelet restart, backoff
            └── run 3 → exit 0
```

A Pod can still be replaced if the node fails, the Pod is deleted/evicted, or the controller needs to replace it for other reasons. `OnFailure` **does not** guarantee every attempt always runs in the same Pod.

**Benefit:** For operations needing local process retries, it avoids creating excessive Pods in some cases. **Limitation:** Previous run logs may require `kubectl logs --previous`; debugging a continuously restarting process is often harder than keeping separate failed Pods.

### 3.3. Comparison Table

| Criterion | `Never` | `OnFailure` |
| --- | --- | --- |
| Container exits non-zero | Does not restart that container solely for exit code | Kubelet may restart inside the Pod |
| Next attempt | Job normally creates a new Pod if retryable | May be a container restart inside the same Pod |
| Failed Pod count | May increase across attempts | May stay lower because retries occur inside the Pod |
| `restartCount` | Typically does not increase from simple process errors | Typically increases on container restarts |
| Per-attempt logs | Easy to trace by remaining failed Pod names | Read current logs and `--previous` if retained |
| Pod-local data | New Pod lacks old Pod's `emptyDir` | `emptyDir` generally persists across container restarts |
| New Pod placed on another node | Possible | Possible if a new Pod must be created |
| `podFailurePolicy` | Supported when other conditions hold | Not used with `podFailurePolicy` per Job contract |
| Best suited for | Clear per-Pod retries, exit code classification | Simple local process retries |

**Warning:** Whether retrying in the same Pod or a new Pod, **the application can still execute business logic more than once**. `OnFailure` cannot be used to guarantee exactly-once.

### 3.4. `restartPolicy` Is Not "How Many Times to Retry"

`restartPolicy` answers **how a failed container is restarted**. `backoffLimit` answers **how many failures/retries the Job permits before considering the task failed**.

The two fields work together but are not synonymous:

```yaml
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
```

Do not read this snippet as "the container is guaranteed to run exactly 3 times." How the controller counts failures, evaluation timing, and infrastructure errors depend on Pod status and applicable policies.

---

## 4. `backoffLimit`: The Job Retry Limit

### 4.1. Purpose and Default Value

In the Job spec:

```yaml
spec:
  backoffLimit: 4
```

`backoffLimit` limits the number of failures/retries before the Job is marked failed by the Job controller algorithm. Unless overridden by related mechanisms, **the default is commonly 6** for regular Jobs.

Keep in mind:

- Value is a **non-negative integer**.
- `backoffLimit: 0` means no extra retries under the standard Job failure threshold.
- It does not specify minutes; timing is governed by backoff delays, `activeDeadlineSeconds`, and per-attempt duration.
- The controller may count failures from **Failed Pods** or from **container restart counts** in active Pods with `OnFailure`.
- Distinguish cases using `podFailurePolicy` or `backoffLimitPerIndex`: counting logic can change under their respective rules.

### 4.2. Backoff Is Not an Instant Loop

Kubernetes does not immediately spin up infinite new Pods. For Job retries, the Job controller applies **exponential backoff** in relevant scenarios, generally increasing the delay between attempts up to an upper cap. With `OnFailure`, kubelet also applies backoff to container restarts.

Conceptual timeline:

```text
Attempt 1: error
    ↓ wait backoff
Attempt 2: error
    ↓ wait longer
Attempt 3: error
    ↓ wait / check threshold
Job marked Failed when failure condition is reached
```

**Do not rely on exact fixed wait intervals** in runbooks: actual timings, counting details, and sync cadence depend on the Kubernetes version and system state. Observe actual Events/attempts.

### 4.3. Two Common Failure-Counting Approaches

The Job controller examines information such as:

1. Number of Pods belonging to the Job that entered phase `Failed`.
2. With `restartPolicy: OnFailure`, the number of container restarts in the Job's `Pending`/`Running` Pods, per controller rules.

Thus, `Never` typically shows **multiple Failed Pods**; `OnFailure` may show **one Pod with increasing `RESTARTS`**, yet the Job still ultimately reaches `Failed` per `backoffLimit`.

Do not build monitoring tools that only count `Failed` Pods and conclude an `OnFailure` Job has not retried.

### 4.4. A Failed Job Does Not Fix Misconfiguration

If the program has a bug and every attempt returns `exit 1`, retries only repeat the bug. If the image does not exist, Pods hit image pull errors. If API credentials are wrong, the Job may repeatedly fail with `403`.

`backoffLimit` prevents infinite looping, but **does not replace**:

- Validation and unit/integration tests.
- Internal retries with timeouts/backoff suited to dependencies.
- Accurate credential/config management.
- Resource requests/limits.
- Idempotency/transaction semantics.
- Monitoring and alerting for Failed Jobs.

---

## 5. Three Other Parameters Often Confused with Retries

### 5.1. `completions`: How Many Successful Finishes Are Needed?

```yaml
spec:
  completions: 5
  parallelism: 2
```

This Job targets **5 successful completions**, with up to roughly **2 Pods executing in parallel** per controller logic, barring lifecycle/termination edge cases or special settings.

Distinguish:

| Field | Meaning |
| --- | --- |
| `completions` | Target number of successful completions |
| `parallelism` | Maximum desired concurrency of unfinished Pods under Job logic |
| `backoffLimit` | Failure/retry threshold before the Job cannot continue under general policy |
| `activeDeadlineSeconds` | Active runtime limit of the **Job**, including retry time |
| `ttlSecondsAfterFinished` | Duration to keep the Job after finishing before TTL cleanup |
| `suspend` | Pauses or resumes Job scheduling per Job semantics |

`completions: 5` does not mean "retry a failing job five times." It means **five successful completion units**, which may require explicit input partitioning to prevent duplicate work.

### 5.2. `activeDeadlineSeconds`: Time Limit from When the Job Starts Running

```yaml
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 6
```

The Job can hit the ~120-second deadline **before** exhausting its retry budget. When the deadline takes effect, the controller terminates related Pods and the Job fails with the corresponding reason.

**Practical precedence:** once the deadline is exceeded, having remaining `backoffLimit` does not allow retrying forever. Conversely, hitting `backoffLimit` before the deadline can also fail the Job.

Example:

```text
00:00 Job starts
00:30 Attempt 1 fails
00:50 Attempt 2 starts
01:40 Attempt 2 still running
02:00 activeDeadlineSeconds=120 threshold reached
      → Job fails due to deadline without waiting for attempt 2 to finish
```

This is an illustrative timeline. Actual timing depends on the controller and Pod states. On CronJobs, `startingDeadlineSeconds` belongs to the **CronJob schedule**, not the execution deadline of each spawned Job.

### 5.3. `ttlSecondsAfterFinished`: Cleanup After Completion/Failure

```yaml
spec:
  ttlSecondsAfterFinished: 3600
```

Once a Job reaches terminal state (`Complete` or `Failed`), the TTL controller may delete the Job and dependent objects via garbage collection.

**Do not treat TTL as log deletion in centralized logging**, nor mistake it for a task runtime deadline. TTL takes effect only after the Job terminates; it is not used to stop a long-running Job.

When learning or investigating failures, retain Jobs/Pods long enough to inspect `describe` and logs. If TTL is too short, local evidence may be cleaned up before operators can review it.

### 5.4. Summary of Three Time Questions

| Question | Field to Use |
| --- | --- |
| "How far should retries be allowed?" | `backoffLimit`, `podFailurePolicy`, sometimes `backoffLimitPerIndex` |
| "How long at most may a single Job run last?" | Job's `activeDeadlineSeconds` |
| "How long should the Job record remain after finishing?" | `ttlSecondsAfterFinished` or CronJob history policy |

---

## 6. Lab A: A Job Finishing Successfully

> Practice uses a dedicated namespace `job-retry-lab`, BusyBox, and commands that only print logs. Do not create or mutate business data. Run only on an authorized test cluster. Verify context before creating/deleting resources.

### 6.1. Prepare the Namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create jobs.batch -n job-retry-lab
kubectl auth can-i get pods -n job-retry-lab

kubectl create namespace job-retry-lab
```

If the namespace already exists and belongs to someone else, do not delete or overwrite it. Choose another authorized test namespace and substitute it consistently across commands.

### 6.2. Create `job-once-ok.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: once-ok
  namespace: job-retry-lab
  labels:
    app: job-retry-training
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    metadata:
      labels:
        purpose: once-ok
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "starting task"
              sleep 3
              echo "task completed"
              exit 0
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Notice `restartPolicy` lives inside `spec.template.spec`, not alongside Job `spec.backoffLimit`.

### 6.3. Apply and Verify

```bash
kubectl apply --dry-run=client -f job-once-ok.yaml
kubectl apply -f job-once-ok.yaml

kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=once-ok

kubectl -n job-retry-lab wait \
  --for=condition=complete job/once-ok --timeout=120s

kubectl -n job-retry-lab logs job/once-ok -c worker
kubectl -n job-retry-lab describe job once-ok
```

With sufficient cluster resources and an available image, the Job should reach `Complete`, `succeeded: 1`, and logs showing `task completed`.

If `wait` times out, check Pod Events and Job status rather than repeatedly running `apply` to "rerun" a finished Job. **`kubectl apply` is not a state-reset or rerun operation for a Complete Job.**

### 6.4. Why Might a Succeeded Pod Still Exist?

Kubernetes typically retains terminated Job Pods so operators can inspect outcomes until a cleanup policy or Job deletion occurs. A `Succeeded` Pod **consumes no application CPU**, though the API object persists and logs depend on node retention.

For long-term storage, ship logs/artifacts to dedicated systems rather than relying on terminal Pod lifespan.

---

## 7. Lab B: `Never` Creates Separate Failed Pods

### 7.1. Create `job-fail-never.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-never
  namespace: job-retry-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "simulated permanent failure"
              exit 17
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

The container intentionally returns code 17 to simulate an **unrecoverable error in the lab**. This is not a broken image; the shell command deliberately reports failure.

### 7.2. Observe Retries

```bash
kubectl apply -f job-fail-never.yaml
kubectl -n job-retry-lab get jobs -w
```

In another terminal:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never -o wide

kubectl -n job-retry-lab describe job fail-never
kubectl -n job-retry-lab get events --sort-by=.lastTimestamp
```

You will typically observe:

- Each failed attempt terminates as a **Failed Pod**.
- The Job controller may create additional Pods up to the retry threshold.
- After reaching failure criteria, the Job gets condition `Failed` (usually reason `BackoffLimitExceeded`).
- Intervals between attempts grow under backoff.
- No Pod reaches `Succeeded` because the code always runs `exit 17`.

Do not assume the observed Pod count at any moment is strictly `backoffLimit + 1`: how the Job controller counts retries, terminating Pods, and timing can produce different snapshots.

### 7.3. Read Logs of Each Attempt

Fetch the list of specific Pods:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never
```

Then:

```bash
kubectl -n job-retry-lab logs FAIL_NEVER_POD_NAME -c worker
kubectl -n job-retry-lab describe pod FAIL_NEVER_POD_NAME
```

`kubectl logs job/fail-never` may pick a single Pod per client behavior; **it does not aggregate logs across all attempts**. When investigating batches, correlate logs by `Job UID`, `Pod UID`, attempt, and correlation ID.

### 7.4. What If You Change the Manifest to `exit 0`?

Once a Job is `Failed`, modifying the command in `spec.template` and running `kubectl apply -f` is generally not a valid rerun method: most of a Job's Pod template is **immutable**, and terminal Jobs do not reset like fresh workflows.

The proper operational approach is to **create a new Job** with a new name/identity or spawn one from a CronJob template per procedure; in production, ensure the failed run left no unrecorded side effects. Never delete a failed Job and immediately rerun if the business logic is not idempotent.

---

## 8. Lab C: `OnFailure` and Container Restart Count

### 8.1. Create `job-fail-onfailure.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-onfailure
  namespace: job-retry-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "worker starts; failing on purpose"
              exit 17
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

### 8.2. Observe

```bash
kubectl apply -f job-fail-onfailure.yaml
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure -w
```

In another terminal:

```bash
kubectl -n job-retry-lab describe job fail-onfailure
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure -o wide
```

Points of comparison with `Never`:

- You may see **a single Pod** whose `RESTARTS` column increments.
- Container state may alternate between `Terminated`, `Waiting` with a backoff reason, and `Running`.
- The Job can still conclude as Failed once errors exceed `backoffLimit`.
- If the Pod is deleted/evicted or the node fails, the Job may still need to create a new Pod despite choosing `OnFailure`.

Do not equate "only one Pod" with "executed only once."

### 8.3. Fetch Logs from the Previous Run

After the Pod restarts, get the actual Pod name:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure
```

Try:

```bash
kubectl -n job-retry-lab logs FAIL_ONFAILURE_POD_NAME \
  -c worker --previous --timestamps
```

`--previous` only returns data if the runtime still retains logs from the previous container instance. Local logs may not always remain; centralized logging is required for production batch workloads.

### 8.4. Compare Real Observations

| Check | `fail-never` | `fail-onfailure` |
| --- | --- | --- |
| Pod name across retries | Typically changes | May remain unchanged |
| Failed Pod count | Typically increases | Does not necessarily increase per container crash |
| Container `restartCount` | Typically does not increase because each attempt is a new Pod | May increase within the current Pod |
| Final Job condition | Failed when threshold reached | Failed when threshold reached |
| Idempotency needed | Yes | Yes |
| Key investigation commands | `get pods -l ...`, per-Pod logs | `describe pod`, `--previous`, `restartCount` |

---

## 9. `podFailurePolicy`: Distinguishing Retryable Errors from Fatal Ones

Not all failures should be retried. A task may fail due to:

- **Transient errors:** dependency returns 503, brief network blip, leader election switch.
- **Permanent errors:** malformed input format, missing required parameter, incompatible schema.
- **Infrastructure disruptions:** node drain, Pod eviction, or recorded disruption conditions.
- **Resource errors:** OOM, disk full, prolonged timeouts.

Using `backoffLimit` alone treats all failure types identically. `podFailurePolicy` lets the Job controller apply rules based on **exit codes** or **Pod conditions**.

### 9.1. Key Actions

| `action` | Conceptual Meaning | Scenario |
| --- | --- | --- |
| `FailJob` | Treat matching failure as reason to terminate the Job early | Invalid data, non-retryable schema bug |
| `Ignore` | Do not count this failure toward backoff per policy | Recognized infrastructure disruptions |
| `Count` | Count the failure toward backoff policy | Standard application errors |
| `FailIndex` | Mark the index failed under Indexed Job support | Sharded work where one index has an isolated error |

Available actions and rules depend on the cluster's supported API/version/features. Do not assign `FailIndex` to Jobs not using corresponding indexed completion mechanics.

### 9.2. Fail-Fast Example with Exit Code 42

Create `job-fail-fast.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-fast
  namespace: job-retry-lab
spec:
  backoffLimit: 4
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: worker
          operator: In
          values: [42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "invalid input; this failure should not be retried"
              exit 42
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

The application convention here is:

```text
exit 0    → success
exit 42   → permanent input error, stop Job
other     → handled by remaining rules or default backoff
```

With `podFailurePolicy`, the Job uses `restartPolicy: Never`. The controller needs to observe terminal Pods to evaluate failures and apply the policy. `FailJob` avoids wasting retry budget on data that clearly cannot fix itself.

### 9.3. Verify Policy on the Lab Cluster

```bash
kubectl apply --dry-run=server -f job-fail-fast.yaml
kubectl apply -f job-fail-fast.yaml

kubectl -n job-retry-lab get job fail-fast -o yaml
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-fast

kubectl -n job-retry-lab describe job fail-fast
```

If the API server rejects `podFailurePolicy`, check supported version, schema, and permissions. Do not change `restartPolicy` to `OnFailure`, as that violates the precondition for using the policy.

### 9.4. `Ignore` and Pod Disruption

An illustrative rule for a Pod carrying condition `DisruptionTarget=True`:

```yaml
podFailurePolicy:
  rules:
    - action: Ignore
      onPodConditions:
        - type: DisruptionTarget
          status: "True"
```

This is a **partial Job snippet**, not a complete manifest. It is useful in architectures that want to avoid consuming retry budget on recognized disruptions. Apply only if the cluster genuinely emits the condition and semantics, and after confirming the application is safe to rerun.

**Do not infer:** an infrastructure disruption does not mean the attempt did nothing. A Pod may have committed a transaction before being terminated. `Ignore` affects **how the Job counts failures**, not rolling back side effects.

### 9.5. Rule Order and Application Responsibility

`podFailurePolicy.rules` are evaluated in appropriate rule order; place specific, well-defined cases ahead of broader rules. Avoid classifying every non-zero exit as "permanent" unless the application guarantees stable exit codes.

Serious batch designs should document:

- Which exit codes are retryable and why.
- Which exit codes must trigger immediate alerts.
- Whether retries can produce duplicate side effects.
- Which states require DLQ/quarantine or manual review.
- Recovery procedures after a Job becomes Failed.

---

## 10. Indexed Jobs and Per-Index Retries

A Job can execute independent work slices by **index**. With `completionMode: Indexed`, Kubernetes supplies the completion index to each Pod/attempt so the application knows which shard it is processing.

Partial configuration example:

```yaml
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "index=$JOB_COMPLETION_INDEX"
              # Process corresponding shard; here we only print for illustration
              exit 0
```

This is a **Job spec fragment**, not a standalone manifest. `JOB_COMPLETION_INDEX` is provided to Indexed Job Pods on supporting clusters. If using per-index retry mechanics, verify required version/feature availability via server-side dry-run and cluster API reference.

### 10.1. Why Is `backoffLimitPerIndex` Useful?

A batch with four shards:

```text
index 0 → succeeded
index 1 → permanent data error
index 2 → succeeded
index 3 → succeeded
```

You do not always want one bad shard to immediately abort all others. Per-index retries track failures per shard; `maxFailedIndexes` (if used and supported) limits how many failed indexes are tolerated before terminating per policy.

However, **overall Job success** still depends on the completion/success/failure criteria of the Job mode. Marking an index failed does not turn business metrics into successes.

### 10.2. Per-Index Idempotency Is Still Required

If index 2 wrote 90% of its data and crashed, a fresh attempt for index 2 may repeat the part already written. Each shard should use a **unique work key**, checkpoints, or upsert/transaction mechanics so reruns do not duplicate records.

Never use the Job ordinal/index as an exactly-once guarantee; it is merely a work-slice identifier, **not a transaction protocol**.

---

## 11. CronJob: Scheduling Does Not Replace Job Retries

A CronJob defines a schedule to create **separate Jobs**:

```text
CronJob hourly-report
  ├── Job hourly-report-001 (Complete)
  ├── Job hourly-report-002 (Failed)
  └── Job hourly-report-003 (Running)
```

Each scheduled Job applies the `backoffLimit` and `restartPolicy` from `jobTemplate`. CronJob focuses on **when to create Jobs**, whether concurrency is allowed, and whether missed schedules are skipped.

### 11.1. `schedule` and `timeZone`

CronJob uses five-field cron syntax:

```text
minute  hour  day-of-month  month  day-of-week
```

Example:

```yaml
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
```

This means running around 02:00 daily in `Etc/UTC` (assuming the controller is operating and no policy blocks that schedule). The `timeZone` field requires cluster support; if omitted, timezone interpretation depends on the controller manager's setup.

To prevent skew from DST or organizational timezone changes, declare the timezone intentionally and verify the schedule matches business requirements.

### 11.2. `concurrencyPolicy`: Handling a New Schedule While an Old Job Still Runs

| Value | Behavior | Risks / Considerations |
| --- | --- | --- |
| `Allow` | Multiple Jobs from the same CronJob may run concurrently | Two runs may contend over data or touch the same resource |
| `Forbid` | Skips starting a new schedule if the prior Job from the **same CronJob** is still active | May skip runs; does not automatically make up every schedule |
| `Replace` | Replaces the running Job with a new run per CronJob rules | May interrupt prior work; requires duplicate side-effect protection |

**Critical boundary:** `concurrencyPolicy` only governs Jobs of **the same CronJob** within the controller's scope; it does not enforce mutual exclusion against other CronJobs, manually created Jobs, or external applications. Do not use `Forbid` in place of a database lock when preventing duplicate transactions from multiple sources.

### 11.3. `startingDeadlineSeconds`: Schedule Lateness Limit

```yaml
spec:
  startingDeadlineSeconds: 120
```

Limits how far past a scheduled time the CronJob controller is still permitted to start a missed Job under its scheduling rules. If the controller was down too long or `Forbid` held off schedules because an earlier Job ran long, some schedules may be skipped.

**Do not confuse:**

- `startingDeadlineSeconds` = how late a **CronJob** schedule can still be started.
- `activeDeadlineSeconds` = how long an already-started **Job** may run.

On schedules triggering every few seconds/minutes, setting too short a starting deadline (especially shorter than the controller's sync interval) can prevent Jobs from being created as expected. Verify behavior on your target cluster version.

### 11.4. Schedules and Retries Are Two Orthogonal Axes

Suppose a CronJob runs every 5 minutes; each Job has `backoffLimit: 3`.

```text
10:00 → Job A created, attempt 1 fails, Job A retries
10:05 → next schedule
        Allow   → may create Job B alongside Job A
        Forbid  → may skip 10:05 schedule if Job A is still active
        Replace → requests replacing Job A with Job B
10:10 → next new schedule, depending on state and policy
```

**`backoffLimit` does not decide whether the CronJob spawns the 10:05 schedule.** Conversely, `concurrencyPolicy: Forbid` does not stop Job A from retrying; it primarily affects creating a Job for the next schedule.

---

## 12. Lab D: Periodic CronJob and Retry Limits

Create `cron-heartbeat.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: heartbeat
  namespace: job-retry-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 90
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: task
              image: busybox:1.36
              command: ["sh", "-c"]
              args:
                - |
                  echo "heartbeat started at $(date -u)"
                  sleep 2
                  echo "heartbeat succeeded"
                  exit 0
              resources:
                requests:
                  cpu: 25m
                  memory: 32Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
```

The expression `*/5 * * * *` in `schedule` means running **every five minutes** in the declared `timeZone`. Testing requires permissions to create CronJobs/Jobs, image availability, and a cluster version supporting `timeZone`.

### 12.1. Deploy

```bash
kubectl apply --dry-run=server -f cron-heartbeat.yaml
kubectl apply -f cron-heartbeat.yaml

kubectl -n job-retry-lab get cronjob heartbeat
kubectl -n job-retry-lab describe cronjob heartbeat

kubectl -n job-retry-lab get jobs --watch
```

You may have to wait until the next scheduled tick to see a new Job. Cron scheduling is **time-driven**, without guarantees that a Job will be created down to the exact millisecond or run strictly once under all conditions.

### 12.2. Manually Run Once from the CronJob Template

To test immediately without waiting for the clock:

```bash
kubectl -n job-retry-lab create job heartbeat-manual \
  --from=cronjob/heartbeat

kubectl -n job-retry-lab wait \
  --for=condition=complete job/heartbeat-manual --timeout=120s

kubectl -n job-retry-lab logs job/heartbeat-manual -c task
```

`kubectl create job ... --from=cronjob/...` creates **an independent Job from `jobTemplate`**, not a "trigger one scheduled tick" within the CronJob's concurrency logic. Thus it can run concurrently with CronJob-created Jobs and **is not protected by `concurrencyPolicy: Forbid` the way scheduled Jobs are**.

This is a crucial detail if `jobTemplate` performs transactions or writes data.

### 12.3. Inspect Outcomes per Job

```bash
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab get events --sort-by=.lastTimestamp
```

To inspect logs for **a specific named run**, fetch the Job name and corresponding Pod name; do not treat CronJob logs as if it were a single Pod.

### 12.4. Suspending a CronJob for Safe Changes

```bash
kubectl -n job-retry-lab patch cronjob heartbeat \
  --type=merge -p '{"spec":{"suspend":true}}'
```

Or update the manifest:

```yaml
spec:
  suspend: true
```

`spec.suspend: true` stops the CronJob from scheduling new Jobs via the controller, **without stopping currently running Jobs**. When re-enabled, missed schedules may be evaluated according to `startingDeadlineSeconds` and related policies; assess the risk of a burst of Jobs after unsuspending if no proper limit is set.

### 12.5. History and TTL

CronJob specifies:

```yaml
successfulJobsHistoryLimit: 2
failedJobsHistoryLimit: 2
```

These values control **how many finished Jobs** the CronJob keeps per its history policy. They do not cap running Pods, guarantee long-term log retention, or delete business results.

`ttlSecondsAfterFinished` in `jobTemplate.spec` is another post-terminal Job cleanup mechanism; if both are used, establish clear retention/observability practices so failure evidence is not lost before collection.

---

## 13. Why Must You Design for At-Least-Once and Idempotency?

The Job controller and CronJob controller reconcile across a distributed cluster. Under circumstances like node failure, API disruption, or a process killed after writing data, a **logical unit of work may execute multiple times**.

For CronJobs, Kubernetes likewise cautions designing tasks to be **idempotent** because under certain conditions more than one Job—or no Job—may be created for a given schedule.

### 13.1. Duplicate Task Scenario

Suppose a Job sends invoices:

```text
Attempt 1:
  ├── reads invoice #123
  ├── calls API to send invoice → succeeds
  └── container crashes before recording "sent"

Job controller:
  └── retries

Attempt 2:
  ├── reads invoice #123
  └── calls API to send invoice → invoice sent a second time
```

From Kubernetes' perspective, attempt 1 **failed** because the process did not return success. From a business perspective, the side effect already happened.

Merely tuning `backoffLimit` **cannot eliminate** this scenario.

### 13.2. Protection Mechanisms

| Mechanism | Meaning | Example |
| --- | --- | --- |
| Idempotency key | Same logical work uses one stable key | `invoice:123:send:v1` |
| Unique constraint | Database rejects duplicate writes for the same identity | `UNIQUE(invoice_id, operation)` |
| Conditional upsert | Reruns do not insert duplicate rows | `INSERT ... ON CONFLICT ...` |
| Transaction | Atomically records state and data within DB scope | Update status only upon commit |
| Outbox/inbox pattern | Ties messages to transaction state and deduplicates | Consumer records processed message IDs |
| Lease/lock | Prevents multiple workers from contending on the same target | Distributed lock with TTL/fencing token |
| Checkpoint | Resumes from completed progress | Persist offset or processed shard |
| Compensation | Recovers when side effects cannot be rolled back atomically | Business-level payment reversal |
| Dead-letter queue | Isolates tasks that cannot auto-retry | Error queue for human inspection |

**Storing "in progress" only in container memory is insufficient**, since a new Pod lacks the old Pod's memory/`emptyDir`. Keys and state must live in durable storage with proper concurrency semantics.

### 13.3. Illustrative Idempotency Key Pattern

```text
logical_job_id = "report:2026-11-29:region-HCM"

First attempt:
  claim(logical_job_id)
  process and store results
  mark_complete(logical_job_id)
  exit 0

Retry attempt:
  read status of logical_job_id
  if already complete → skip side effect → exit 0
  if not → resume with lock/transaction/checkpoint
```

This is **design pseudocode**. If two attempts run concurrently, `claim` must use atomic compare-and-set, unique constraints, leases, and proper fencing; separate read-then-write operations have a race condition.

If side effects occur in external systems that do not share a transaction with your database, you need external API idempotency or outbox/compensation; you cannot simply claim exactly-once from Kubernetes.

### 13.4. Retries Can Exist at Multiple Layers

```mermaid
flowchart TD
    CR["CronJob creates run"] --> JOB["Job controller"]
    JOB --> POD["Pod / container"]
    POD --> APP["Application"]
    APP --> CLIENT["HTTP/DB client with internal retries"]
    CLIENT --> DEP["Dependency"]
    DEP -->|"Transient error"| CLIENT
    APP -->|"exit non-zero"| POD
    POD -->|"Pod/container retry"| JOB
    JOB -->|"Next schedule by CronJob"| CR
```

If each layer retries 5 times, total requests to a dependency can multiply rapidly during an outage. Define an **end-to-end retry budget**, exponential backoff with jitter, timeouts, circuit breakers, and appropriate idempotency. Avoid CronJobs spawning a new Job every minute while old Jobs retry for hours if the task cannot tolerate concurrency.

---

## 14. Failure Modes: When to Retry and When to Stop?

### 14.1. Transient Infrastructure Failures

Examples:

- A Pod is evicted due to node pressure.
- A node loses connectivity and the workload is recreated.
- DNS or a Service is temporarily unavailable.
- A backend returns 503 during a brief failover.

Safe to retry with backoff if the task is **safe to rerun**. If failures stem from quotas or prolonged lack of node capacity, Job retries will not create capacity; address the scheduler/autoscaler.

### 14.2. Permanent Application Errors

Examples:

- CSV input violates schema.
- Migration script is incompatible with version.
- API permissions are missing and cannot self-heal.
- Target object does not exist due to an invalid name.
- Code always throws an exception on the same input.

These errors should produce clear exit codes/conditions, fail fast with `podFailurePolicy` where appropriate, and alert owners. Raising `backoffLimit` just repeats the failure.

### 14.3. Resource Errors

| Condition | Evidence | Action |
| --- | --- | --- |
| `OOMKilled` | `lastState.terminated.reason` | Check peak memory, heap, limits, and sizing |
| CPU throttling | Node/container metrics, rising runtime | Adjust requests/limits, optimize code |
| `FailedScheduling` | Pod Events | Taints, affinity, requests, quota, and capacity |
| `FailedMount` | Pod Events | PVC, CSI, topology, and volume permissions |
| `ImagePullBackOff` | Pod Events | Registry/digest/secret/network |
| Disk full | App logs, node conditions, volume metrics | Capacity, proper cleanup, storage |
| `DeadlineExceeded` | Job condition/reason | Inspect workload latency, backoff, and active deadline |

Do not turn `backoffLimit` into a "fix-all button." Each layer has its own recovery mechanism.

### 14.4. Errors from Signals or Termination

When a Pod terminates, the process may receive SIGTERM and need time to finish/flush/checkpoint. If it does not exit before `terminationGracePeriodSeconds`, kubelet may force-kill it. If the Job subsequently retries, uncheckpointed work may repeat.

Good design should:

- Handle SIGTERM and stop picking up new tasks.
- Save checkpoints or return items to the queue per semantics.
- Grant workers adequate—but not infinite—grace periods.
- Guard side effects with idempotency.
- Check Pod `deletionTimestamp` and Events when investigating duplicates.

---

## 15. Observing Jobs at the Right Layer: Job Status, Pods, and Logs

### 15.1. Job Fields to Read

```bash
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab describe job fail-never
kubectl -n job-retry-lab get job fail-never -o yaml
```

Common status fields:

```yaml
status:
  active: 0
  succeeded: 0
  failed: 3
  startTime: "..."
  conditions:
    - type: Failed
      status: "True"
      reason: BackoffLimitExceeded
```

This is an **illustrative example**, not a guarantee that `failed: 3` or all fields appear at all times. Numbers also depend on the controller, `restartPolicy`, `podFailurePolicy`, TTL, and how Pods terminated.

- `active`: Pods currently active per Job observation.
- `succeeded`: Pods counted as completed successfully.
- `failed`: recorded failed Pods.
- `conditions`: Job `Complete` or `Failed` along with meaningful `reason`/`message`.
- `startTime`: timestamp when the Job started; `completionTime` is recorded on successful completion where applicable. Do not rely on these two fields instead of a business job-tracing system.

### 15.2. Linking Pods to the Exact Job

In modern Kubernetes, Jobs typically attach labels such as:

```text
batch.kubernetes.io/job-name=<job-name>
batch.kubernetes.io/controller-uid=<job-uid>
```

Inspect:

```bash
kubectl -n job-retry-lab get pods --show-labels
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never
```

Remember legacy labels and specific behaviors may vary by version. **Job UID** is more reliable than name if an old Job is deleted and a new Job is created later with the same name.

### 15.3. Inspect All Attempts Instead of an Arbitrary Pod

Investigation flow:

1. `get jobs` to find the Failed Job.
2. `describe job` for backoff, deadline, and controller Events.
3. `get pods -l ...` to locate **all related Pod attempts**.
4. `describe pod` for Node, image, exit code, `restartCount`, Eviction/OOM.
5. `logs POD -c worker --timestamps`, adding `--previous` for `OnFailure`.
6. Cross-reference correlation IDs and external business outputs.
7. Once root cause is known, fix the source and trigger a new run per runbook.

Centralize logs to preserve evidence beyond TTL/history cleanup; Kubernetes is not a default long-term log archive.

### 15.4. Do Not Look Only at `kubectl get cronjob`

A CronJob may display `ACTIVE=0`, `LAST SCHEDULE`, `SUSPEND`, yet that **does not mean all prior scheduled Jobs succeeded**. You must list child Jobs and terminal conditions, or rely on metrics/alerts:

```bash
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab describe cronjob heartbeat
```

New scheduled CronJob runs may keep firing after a failed Job; monitor at both the CronJob level **and each individual Job**.

---

## 16. Symptom-Based Troubleshooting

| Symptom | Check First | Remediation Direction |
| --- | --- | --- |
| Job `0/1`, Pod `Pending` | Scheduler/Events | Requests, quota, node selector, taints, affinity |
| `ImagePullBackOff` | Image/registry | Tag, digest, `imagePullSecrets`, node network |
| `CreateContainerConfigError` | Config/Secret/volume | Keys, EnvFrom, Secret existence, admission |
| Pod repeatedly `CrashLoopBackOff` with `OnFailure` | Current and `--previous` logs | Exit code, code bug, config, backoff |
| Multiple `Failed` Pods with `Never` | Pod attempts | Compare exit codes, nodes, input data |
| Job `Failed` with `BackoffLimitExceeded` | `spec.backoffLimit`, Pod statuses | Classify transient/permanent, fix root cause |
| Job `Failed` with `DeadlineExceeded` | `activeDeadlineSeconds`, duration | Reduce runtime or raise deadline with justification |
| Pod `OOMKilled` | Peak memory/limits | Optimize workload, sizing, heap |
| Job `Complete` but empty report | App logic/artifacts | Semantic exit code bug, output path, storage |
| Job rerun creates duplicate data | Idempotency/transactions | Unique key, outbox, checkpoint, dedup |
| CronJob has no new schedule | `schedule`, `timeZone`, `suspend`, starting deadline | `describe cronjob`, controller, policies |
| Multiple concurrent Jobs | `concurrencyPolicy`, manual Jobs, multiple CronJobs | Identify launch sources, add business lock if needed |
| `Forbid` skips schedules | Prior Job ran long | Review cadence, deadline, capacity, queue |
| Unsuspending CronJob spawns many Jobs | Unsuspend, missed schedules | Planned pause/suspend, starting deadline |
| Job disappears before debugging | TTL/history cleanup | Set reasonable retention, centralize logs/metrics |
| `podFailurePolicy` rejected by API | Version/schema/`restartPolicy` | Verify `Never`, rule syntax, API support |
| Job `Failed` while Pod still `Terminating` | Controller evaluation timing and finalization | Wait for terminal/cleanup state, check version and events |

### 16.1. Brief Diagnostic Flow

```mermaid
flowchart TD
    A["Job not Complete?"] --> B{"Pods created/running?"}
    B -->|No| C["API/Quota/Scheduler/Admission/Pod Events"]
    B -->|Yes| D{"Container started?"}
    D -->|No| E["Image, Config, Volume, Node"]
    D -->|Yes| F{"Exit code 0?"}
    F -->|Yes| G["Verify completions and business output"]
    F -->|No| H["Read logs, lastState, reason"]
    H --> I{"Transient error and safe to retry?"}
    I -->|Yes| J["Retry with budget, backoff, deadline, idempotency"]
    I -->|No| K["Fail fast/alert/fix data or code"]
    J --> L["Verify backoffLimit and activeDeadlineSeconds"]
    K --> L
```

### 16.2. Scenario: `OnFailure` Restarting Repeatedly

Symptom:

```text
Pod job-abc  STATUS=CrashLoopBackOff  RESTARTS=5
```

There do not have to be five Failed Pods. Check `restartCount`, `--previous`, and Job conditions. If the error always stems from the same input, fix the root cause and apply a fail-fast policy rather than extending restart loops by blindly raising thresholds.

### 16.3. Scenario: CronJob Has `Forbid` Yet Two Runs Overlapped

Check whether:

- The second Job was created by a **different CronJob**?
- Someone ran `kubectl create job --from=cronjob/...` manually?
- A Pod retry of the old Job reprocessed the same data?
- The Job reported Complete before an external side effect finished?
- Two external schedulers outside Kubernetes are running the same task?

`Forbid` does not provide a system-wide distributed lock. Data must be protected by idempotency/locking where business operations execute.

---

## 17. Operational Strategies by Workload Type

### 17.1. Read-Only or Pure-Computation Batches

For example, computing checksums or generating reports written to uniquely named artifacts. You can choose `restartPolicy: Never` to keep Pod attempts clear, a moderate `backoffLimit` for transient errors, and an SLA-aligned deadline.

If output writes are incomplete, retries may produce duplicate artifacts; write to a temporary location then **atomically publish** where supported, or enforce a unique constraint on the report identity.

### 17.2. Data-Mutating Tasks

For example, updating order statuses, purging expired data, or sending notifications:

- Application code must deduplicate by logical task ID.
- Bound concurrency since two Jobs can run concurrently.
- Maintain audit logs for modified records.
- Unrecoverable errors must enter dedicated handling states.
- Use `podFailurePolicy` by exit code if appropriate.
- Do not treat Job `Complete` as proof every record succeeded without application verification.

### 17.3. Database Migrations

Database migrations typically require:

- A workflow with reliable **locking/leader election** or serialization.
- Schema version checks and old/new app compatibility.
- Backups and tested restores.
- Deadlines, retries, logs, and rollback/fail-forward plans.
- Caution against CronJobs running a fresh migration daily or two environments pointing to the same DB.

Avoid putting non-idempotent migrations in the init container of every Deployment Pod; each replica may re-run the migration when recreated.

### 17.4. Very Long-Running Jobs

For batches taking hours:

- `activeDeadlineSeconds` must align with SLAs and actual data volume.
- Implement checkpoint/resume to avoid restarting from scratch on node failures.
- Track progress explicitly; a `Running` Pod does not guarantee forward progress.
- Consider `parallelism`, Indexed Jobs, or queue-based workers if shardable.
- Do not add Pods to "go faster" if the dependency faces rate limits or transactional contention.

### 17.5. CronJobs with Tight Schedules

If a task sometimes takes 20 minutes on a 5-minute schedule:

- `Allow`: multiple overlapping Jobs, high risk of duplicate data.
- `Forbid`: skipped schedules; determine if business accepts gaps.
- `Replace`: interrupting old jobs can leave partial/duplicate work.

Solutions include adjusting cadence, optimizing the task, sharding, moving to a queue-and-worker architecture, or using locks/checkpoints. No single `concurrencyPolicy` fits every scenario.

---

## 18. Production Release and Observability Checklist

### 18.1. Before Applying a Job/CronJob

| Item | What to Verify |
| --- | --- |
| **Context/namespace** | Right cluster, never apply accidentally to production |
| **Job scope** | One-time or scheduled—does Job/CronJob fit? |
| **Exit codes** | `0` only when business logic succeeds; error codes clearly classified |
| **Restart policy** | `Never` or `OnFailure` based on debugging/retry needs |
| **Retry budget** | Reasonable `backoffLimit`, avoiding retry storms |
| **Deadlines** | Job `activeDeadlineSeconds`; CronJob `startingDeadlineSeconds` |
| **Idempotency** | Logical key/transaction/unique constraint/checkpoint |
| **Concurrency** | CronJob `Allow`/`Forbid`/`Replace` plus external locks if needed |
| **Resources** | Adequate CPU/memory/storage to avoid OOM/eviction |
| **Scheduling** | Quotas, taints, nodes/pools, volume topology |
| **Security** | ServiceAccount/RBAC, Secrets, image digest, security context |
| **Monitoring** | Job Failed, missed schedules, duration, retry count, output checks |
| **Cleanup** | TTL/history aligned with log retention and audits |
| **Recovery** | Rerun with new Job identity without repeating side effects |
| **Time zone** | `schedule`, `timeZone`, DST, and holidays if business-dependent |

### 18.2. Alert on the Right Signals

Alerting only on "Pod restart" may be insufficient or noisy. Track:

- Count of `Failed` or deadline-exceeded Jobs.
- Jobs running beyond normal duration.
- CronJobs **failing to create a Job** within expected schedule windows.
- CronJobs staying active too long or missing schedules.
- Failures classified by exit code.
- Retry counts, failed Pod counts, OOMs, and scheduling failures.
- Business outcomes: processed record counts, exported files, reconciliation, and data freshness.

Metrics depend on your observability stack, such as `kube-state-metrics` and application metrics where present. Do not assume `kubectl top` or Prometheus is always installed in every cluster.

### 18.3. Safe Modification Practices

Updating a CronJob's `jobTemplate` affects **subsequently created Jobs**, not the Pod templates of already-existing Jobs. If a current Job is failing, you may need to suspend the CronJob, inspect active Jobs, classify side effects, and fix/retry per runbook.

A finished/failed Job is not a Deployment whose image can be rolled out in place. To run new logic, create a new run with a clear identity, checking idempotency and access to prior outputs.

---

## 19. Cleaning Up the Lab

First suspend the CronJob to stop spawning new Jobs during inspection:

```bash
kubectl -n job-retry-lab patch cronjob heartbeat \
  --type=merge -p '{"spec":{"suspend":true}}'
```

Inspect everything in the namespace:

```bash
kubectl config current-context
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab get persistentvolumeclaims
```

If deleting only the known demo resources:

```bash
kubectl -n job-retry-lab delete cronjob heartbeat
kubectl -n job-retry-lab delete job \
  once-ok fail-never fail-onfailure fail-fast heartbeat-manual
```

Some scheduled Jobs have **dynamically generated names** and may still exist. Do not use globs or delete all Jobs in a shared namespace without confirming scope. Deleting a Job usually triggers garbage collection of dependent Pods with some delay depending on the deletion propagation policy.

If `job-retry-lab` is **solely for this lesson**, with no other users or data to preserve:

```bash
kubectl delete namespace job-retry-lab
```

This deletes all namespaced resources in the namespace, including types omitted from `kubectl get all`. Never run this in production or shared namespaces. Data in external storage, object stores, or databases **is not rolled back** simply because Jobs/Pods were deleted.

---

## 20. Common Misconceptions

**"`restartPolicy: Never` means Kubernetes never retries the work."**  
False. It means kubelet does not restart terminated containers in the **same Pod** solely due to process errors; the Job controller can still create new Pod attempts if allowed by configuration.

**"`OnFailure` guarantees only a single Pod across the Job's entire lifetime."**  
False. Containers can restart inside the Pod, yet node failures, evictions, or other events can still result in new Pods.

**"`backoffLimit: 3` always creates exactly three Pods."**  
False. `backoffLimit` is a controller retry/failure threshold, not a fixed Pod count. `OnFailure` can count container restarts instead of one terminal Pod per attempt.

**"Increasing `backoffLimit` fixes `ImagePullBackOff`."**  
False. Unpullable images require fixing the image reference, registry, credentials, or node networking.

**"Job `Complete` means business output is guaranteed correct."**  
False. Kubernetes relies on exit codes and completion criteria; the application must verify actual transactions/artifacts.

**"CronJob `Forbid` guarantees there will never be two concurrent business runs."**  
False. It applies strictly across Jobs managed by the same CronJob; manual Jobs, other CronJobs, and retries still require idempotency or locks.

**"`startingDeadlineSeconds` is the maximum duration a Job can run."**  
False. That is the CronJob schedule start-lateness threshold; `activeDeadlineSeconds` limits how long a Job runs.

**"Transient errors can be retried without worrying about side effects."**  
False. An attempt may have committed side effects before failing. Idempotency is a business-system responsibility.

**"You can edit a Failed Job's command and run `apply` to rerun it."**  
Not under the standard model. A Job's Pod template is largely immutable and terminal state does not reset; create a new run per procedure.

**"With TTL cleanup enabled, centralized logging is unnecessary."**  
False. TTL removes Kubernetes objects; local logs and failure evidence can vanish before investigation.

**"A per-minute CronJob always runs strictly once per minute."**  
False. Scheduling is best-effort by a distributed controller; schedules may be missed or trigger more than one Job under certain conditions. Idempotency and monitoring are required.

---

## 21. Self-Check Questions

**1. How does a Job differ from a Deployment in lifecycle goals?**  
A Job aims to complete finite work; a Deployment maintains continuously serving Pods according to replica count and template.

**2. For a Job, is `restartPolicy: Always` valid?**  
No. Job Pod templates require `Never` or `OnFailure` per schema.

**3. Does `Never` mean code never reruns?**  
No. The Job controller can create new Pods to retry after a prior Pod fails.

**4. Does `OnFailure` let you see every attempt as a separate Failed Pod?**  
No. Kubelet may restart the container inside the same Pod, incrementing `restartCount`.

**5. How does `backoffLimit` differ from `parallelism`?**  
`backoffLimit` caps failures/retries; `parallelism` controls the desired number of concurrent Pods.

**6. A Job has `backoffLimit: 6` but `activeDeadlineSeconds: 30`. Why can the Job still fail after 30 seconds?**  
The deadline operates independently and can expire before the retry budget is spent.

**7. When a Job fails with exit 42 indicating permanently invalid data, what mechanism should you use?**  
Design stable exit codes and consider `podFailurePolicy` with `FailJob`, using `restartPolicy: Never`, paired with alerts/quarantine.

**8. Is `kubectl logs job/...` guaranteed to display all Pod attempts?**  
No. List Pods by the Job's label/UID and fetch logs per attempt, or use a centralized logging system.

**9. Does CronJob `Forbid` stop a manual Job created from the template from running concurrently?**  
Not guaranteed. A manual Job is not a scheduled run managed by the CronJob controller like its own spawned Jobs.

**10. How do `startingDeadlineSeconds` and `activeDeadlineSeconds` differ?**  
One limits how late a CronJob schedule may start; the other limits how long a Job runs.

**11. A Job sends an email successfully then crashes before `exit 0`; what can a retry cause?**  
It may send the email again. Idempotency keys/transactions/outbox or API dedup are needed.

**12. For an Indexed Job, how does `backoffLimitPerIndex` help?**  
It allows evaluating retries/failures per completion index instead of solely using traditional Job-wide limits.

**13. When a CronJob is suspended, do already-running Jobs automatically stop?**  
No. Suspend only stops the controller from scheduling new Jobs; active Jobs must be managed separately.

**14. A Pod is `Pending` due to `Insufficient memory`; will increasing backoff help?**  
No. Capacity/resources/quotas/scheduling must be fixed; retrying does not resolve an unschedulable Pod.

**15. Why should you not rely solely on `Job.status.failed` to measure retries under `OnFailure`?**  
Because retries can occur as container restarts inside an active Pod; inspect `restartCount` and conditions.

**16. When can `ttlSecondsAfterFinished` hurt troubleshooting?**  
When TTL cleans up Jobs/Pods before logs and statuses are collected/investigated.

**17. If a CronJob creates two Jobs for the same time window, what protects the data?**  
Idempotency keys, unique constraints, transactions/locking, or application-layer dedup—not the CronJob scheduler.

**18. Why does editing `jobTemplate` not upgrade the image of an existing Job?**  
CronJob templates apply to **future Jobs**; existing Jobs have their own Pod templates and lifecycles.

---

## 22. Summary and Recommended Operational Workflow

| Question | Concept / Mechanism | Evidence to Check |
| --- | --- | --- |
| Did the task finish? | Job conditions `Complete`/`Failed` | `get/describe job`, business output |
| Where will a failed container retry? | `restartPolicy: Never` or `OnFailure` | Failed Pod count and container `restartCount` |
| How far will it retry? | `backoffLimit`, `podFailurePolicy` | Errors, Events, Job conditions |
| How to prevent running too long? | `activeDeadlineSeconds` | Job duration and `DeadlineExceeded` reason |
| How many results does a Job need? | `completions`, `parallelism` | Succeeded/active counts and per-shard output |
| How many times is one shard retried? | Indexed Job, `backoffLimitPerIndex` | Failed/completed indexes, version support |
| When is the next run created? | CronJob `schedule`, `timeZone` | CronJob describe, Job creation timestamps |
| What if the prior run is still active? | `concurrencyPolicy` | Active Jobs and policy |
| Will missed runs still execute? | `startingDeadlineSeconds` | Missed schedule/Events |
| How long are records retained? | Job TTL, CronJob history limits | Remaining Job/Pod objects, log retention |
| How to prevent duplicate writes? | Idempotency, transactions, locks, checkpoints | Audit logs and logical job IDs |
| When is retrying wrong? | Permanent errors, bugs, OOM, quota, image failure | Exit code, Pod status, dependencies |
| How to fix and rerun? | Create a controlled new run | New identity, processed data state, rollback plan |

**Core principle:** `restartPolicy` determines how failing containers are handled **inside a Pod**; `backoffLimit` sets the retry/failure threshold **at the Job level**; `CronJob` determines **the schedule for creating new Jobs**. None of these three mechanisms automatically guarantees exactly-once execution or data safety. When running batches on Kubernetes, design **clear exit codes → idempotency → retry/deadline limits → failure classification → per-attempt observability → business outcome verification → safe cleanup**.

### References

- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Jobs, retries/backoff, completions, deadlines.
- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Schedules, concurrency policy, and missed schedules.
- [Job API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/job-v1/) — `backoffLimit`, `podFailurePolicy`, Job conditions, and spec.
- [CronJob API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/cron-job-v1/) — Schedule, `jobTemplate`, `timeZone`, and history limits.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container states and restart semantics.
- [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — TTL-after-finished controller.
- [Indexed Job for Parallel Processing](https://kubernetes.io/docs/tasks/job/indexed-parallel-processing-static/) — Completion indexes and work partitioning.
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Logs, describe, and container diagnosis.
- [kubectl create job](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/) — Creating a Job from a CronJob template.
