# Running Jobs with CronJobs and Checking Retries or Overlapping Runs

## 1. Context and Target Outcomes

In Kubernetes, **Deployments** maintain long-running serving processes, whereas **Jobs** are for tasks that run to completion a set number of times and exit. **CronJobs** create Jobs on a schedule, such as hourly report aggregation, nightly data exports, or cleaning up expired records. In practice, two common risks arise when migrating periodic tasks from traditional servers onto a cluster:

- A task fails midway, Kubernetes retries it, and because it already wrote partial data, the next attempt produces **duplicate records**.
- One run has not finished before the next scheduled tick arrives, causing two Jobs to concurrently modify the same database table or upload the same file to object storage, resulting in **overlapping runs**.

This hands-on lab **"Running Jobs with CronJobs and Checking Retries or Overlapping Runs"** belongs to the **Hands-on Lab** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The module covers Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, requiring learners to deploy, update, monitor, and troubleshoot workloads on a cluster following **desired state** and safe operational principles. Here, we apply those principles to **batch workloads**.

After completing this lab, you should be able to demonstrate:

1. A Job completes upon reaching `completions`; `parallelism` sets the controller's target concurrent Pod count.
2. Failed Jobs retry per `backoffLimit`, `restartPolicy`, and other constraints; understand the difference between **restarting a container** and **creating a new Pod**.
3. A CronJob creates Jobs according to its `schedule` and configuration scope; each created Job has its own lifecycle afterward.
4. The three `concurrencyPolicy` values — `Allow`, `Forbid`, `Replace` — behave differently when the next schedule fires while a prior Job is still running.
5. You can verify evidence via `kubectl get`, `describe`, `logs`, Events, Job/CronJob `status`, and owner labels.
6. You know how to design **idempotent** tasks with checkpoints or business locks across retries/overlaps, and how to clean up test resources safely.

> **Safety Scope:** The manifests below target an isolated lab namespace and use `busybox` containers to simulate tasks. Never run data-deletion jobs, real email senders, or production database writes in this lab. Specific Kubernetes versions, images, RBAC permissions, and admission policies must be verified on your cluster.

## 2. Core Concepts Before Running Commands

### 2.1. How Does a Job Differ from a Deployment?

| Criterion | Deployment | Job | CronJob |
| --- | --- | --- | --- |
| Goal | Keep replicas running long-term | Reach a target number of successful completions | Create Jobs at scheduled times |
| Normal process exit | Usually triggers container restart per workload policy | Exit code `0` means success | Depends on child Jobs created |
| Retries | Restarts/recreates containers to hold desired replicas | Job controller orchestrates retries of failed Pods/containers | Inherits retry behavior from `jobTemplate` |
| Key configuration | `replicas`, rollout strategy, readiness | `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds` | `schedule`, `concurrencyPolicy`, `startingDeadlineSeconds`, `suspend` |
| Primary observations | Available replicas, rollout, endpoints | `succeeded`, `failed`, `active`, Complete/Failed conditions | `lastScheduleTime`, `status.active`, list of child Jobs |

**Jobs** do not guarantee every unit of work executes strictly once. Kubernetes may recreate Pods after node failures, container exits, or controller observation gaps; in some transitions, multiple Pods may run close together. **Applications must tolerate re-execution.**

### 2.2. Key Job Fields to Understand

| Field | Meaning | Example value |
| --- | --- | --- |
| `spec.completions` | Number of successful Pod completions required for a standard Job | `4` |
| `spec.parallelism` | Target number of Pods allowed to run concurrently | `2` |
| `spec.template.spec.restartPolicy` | Only `Never` or `OnFailure` for Job Pods | `Never` so each failure creates a new Pod |
| `spec.backoffLimit` | Retry budget as counted by the Job controller for failures | `2` |
| `spec.activeDeadlineSeconds` | Total active runtime limit for the Job; exceeding fails the Job even if retries remain | `300` |
| `spec.ttlSecondsAfterFinished` | Retention duration after Complete/Failed before the TTL controller deletes the Job | `3600` |
| `spec.completionMode` | `NonIndexed` or `Indexed` depending on work identification | `NonIndexed` for simple tests |

With `parallelism: 2` and `completions: 4`, a standard Job can run two Pods concurrently and create additional Pods until four completions succeed. **Never assume total created Pods always equals `completions`**, since retries and operational failures increase Pod count.

### 2.3. CronJob – Job – Pod Relationship Diagram

~~~mermaid
flowchart TD
    CJ["CronJob: schedule and concurrencyPolicy"]
    J1["Job for schedule tick 1"]
    J2["Job for schedule tick 2"]
    P11["Pod attempt 1"]
    P12["Pod retry / next attempt"]
    P21["Pod for schedule tick 2"]
    CJ -->|"Schedule fires"| J1
    CJ -->|"Next tick, per policy"| J2
    J1 --> P11
    J1 --> P12
    J2 --> P21
~~~

`CronJob` is the schedule coordinator; **Job** is the controller managing Pod creation and retries. Therefore `concurrencyPolicy: Forbid` does not replace `backoffLimit`, and `backoffLimit` does not stop a CronJob from creating a new Job at the next tick.

## 3. Environment Setup and Lab Boundaries

You need a Kubernetes cluster where your account has permissions to **create, view, and delete** Jobs and CronJobs in a test namespace, a compatible `kubectl`, and nodes able to pull `busybox:1.36` or a cluster-approved equivalent.

Throughout all examples, the namespace is `batch-lab`. Use a fresh namespace you own; if that name already holds another team's data, switch to a unique name across **every manifest and command**.

~~~bash
# Check cluster and permissions before creating resources.
kubectl config current-context
kubectl cluster-info
kubectl version --client
kubectl auth can-i create jobs.batch -n batch-lab
kubectl auth can-i create cronjobs.batch -n batch-lab

# Create the namespace only after verifying it does not exist
# and you are permitted to create namespaces on the test cluster.
kubectl create namespace batch-lab

# Verify namespace and check effective permissions.
kubectl get namespace batch-lab
kubectl auth can-i create jobs.batch -n batch-lab
kubectl auth can-i create cronjobs.batch -n batch-lab
kubectl -n batch-lab get jobs,cronjobs,pods
~~~

The two `auth can-i` commands before namespace creation may return `no` because the namespace does not exist yet or permissions are missing; evaluate based on results **after** the namespace is ready. If the namespace already exists, **do not re-run the create command**; confirm it genuinely belongs to your lab. If you lack namespace creation permissions, ask an admin to prepare a lab namespace with a scoped Role/RoleBinding.

Some clusters enforce admission policies, quotas, registry rules, or `runAsNonRoot` policies; adapt Pod specs to your environment without escalating to production privileges just to complete the exercise.

### Lab Management Rules

- Create YAML files on your workstation using the guided names; **never store tokens/Secrets** in exercise files.
- Each Job run requires a new name or deleting the old Job after confirming it is a lab resource: patching `spec.template` on an existing Job is normally blocked because the field is immutable.
- Record UTC timestamps, context, Job/CronJob names, statuses, and observation commands in your log.
- Do not delete the entire namespace if it holds resources outside this lab.

## 4. Lab A — Running a Multi-Completion Job

Create `job-success.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-success
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 4
  parallelism: 2
  backoffLimit: 2
  template:
    metadata:
      labels:
        training.example.com/lesson: batch-lab-007
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Starting work on $(hostname) at $(date -u)"
              sleep 8
              echo "Completed on $(hostname)"
~~~

Pods in this example simulate identical work units; when processing real data, partition inputs by partition/index so four completions do not accidentally repeat the exact same work. `parallelism` is the Job controller's concurrency target, not a guarantee that exactly two Pods are Running at every instant.

Deploy and observe:

~~~bash
kubectl apply -f job-success.yaml

# Watch the Job and its Pods.
kubectl -n batch-lab get job job-success -w

# In another terminal:
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-success -o wide

# Wait for Complete condition; only a successful completion counts as PASS.
kubectl -n batch-lab wait \
  --for=condition=complete job/job-success --timeout=180s

kubectl -n batch-lab describe job job-success
kubectl -n batch-lab logs job/job-success
~~~

`kubectl logs job/job-success` may print logs from only a single selected Pod. If you need evidence across **all four runs**, list Pods using selector `batch.kubernetes.io/job-name=job-success` and read logs per Pod or check centralized logging; do not infer all four attempts from a single log output.

Expected results:

- `Job.status.succeeded` reaches `4`; the Job shows condition `Complete=True`.
- During execution, up to roughly two Pods appear active per `parallelism`, though transitions occur quickly.
- Each successful Pod exits with code `0`.
- The Job does not launch a fifth run just because earlier Pods terminated cleanly.

If the Job is `Pending` due to quota/scheduling, `ImagePullBackOff` due to image issues, or `Forbidden` due to policy, fix environmental conditions rather than raising `backoffLimit`.

## 5. Lab B — Comparing Retries with New Pods vs. Restarting the Same Pod

Two practical Job retry patterns are commonly compared:

| `restartPolicy` | When container fails | What you will observe |
| --- | --- | --- |
| `Never` | Container exits, Pod is marked Failed; Job can create a **new Pod** for the retry | Multiple Pods sharing `batch.kubernetes.io/job-name`, often with Failed Pods |
| `OnFailure` | Kubelet can restart the container **inside the same Pod**; Job controller still tracks retries/backoff | One Pod with incrementing `RESTARTS`; prior run logs readable via `--previous` |

`OnFailure` does not guarantee all failures stay inside one Pod forever: if the Pod is evicted or lost, the Job controller may still create a replacement Pod. Always inspect **Job status** and **Pod/container status** together.

### 5.1. Persistent Failure Test, `restartPolicy: Never`

Create `job-fail-never.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-fail-never
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 300
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Simulating failure at $(date -u)"
              exit 23
~~~

Execute:

~~~bash
kubectl apply -f job-fail-never.yaml
kubectl -n batch-lab get job job-fail-never -w

# In another terminal, watch Pods created across retries:
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never -w
~~~

Wait for the controller to exhaust its retry budget, then inspect:

~~~bash
kubectl -n batch-lab describe job job-fail-never
kubectl -n batch-lab get job job-fail-never -o yaml
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never
~~~

**Expected outcome is `Failed`**, not `Complete`. With `backoffLimit: 2`, a normal Job runs an initial attempt plus up to two retries before stopping, absent other failure policies or limits. The controller backs off exponentially between retries; observed Pod counts and timing may vary under races or node errors. `activeDeadlineSeconds` can also terminate the Job before the retry budget is exhausted if it runs too long.

`kubectl wait --for=condition=complete` cannot PASS on an intentionally failing Job. Capture `Failed=True`, `status.failed`, the reason such as `BackoffLimitExceeded`, and exit code 23 to prove the retry mechanism worked.

### 5.2. Fail Once Then Succeed Test, `restartPolicy: OnFailure`

Create `job-retry-onfailure.yaml`. On its first run, the container writes a marker into `emptyDir` and exits with code 1; kubelet restarts the container inside the same Pod, the marker remains, and the retry succeeds.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-retry-onfailure
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: OnFailure
      volumes:
        - name: attempt-state
          emptyDir: {}
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /attempt/failed-once ]; then
                echo "First attempt intentionally exits 1"
                touch /attempt/failed-once
                exit 1
              fi
              echo "Retry succeeded"
              exit 0
          volumeMounts:
            - name: attempt-state
              mountPath: /attempt
~~~

Execute:

~~~bash
kubectl apply -f job-retry-onfailure.yaml

kubectl -n batch-lab wait \
  --for=condition=complete job/job-retry-onfailure --timeout=180s

kubectl -n batch-lab get job job-retry-onfailure
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-retry-onfailure
~~~

Identify the Pod name and inspect both container runs:

~~~bash
kubectl -n batch-lab describe pod POD_NAME
kubectl -n batch-lab logs POD_NAME
kubectl -n batch-lab logs POD_NAME --previous
~~~

Replace `POD_NAME` with the actual name. Expect the Job to complete with `succeeded: 1`; the Pod shows at least one `RESTARTS`, `--previous` logs show "First attempt intentionally exits 1", and current logs show "Retry succeeded".

**Exercise limitation:** `emptyDir` survives **container restarts inside the same Pod**, but disappears if the Pod is deleted or replaced. This marker merely demonstrates `OnFailure`; it **does not** provide business idempotency across Pods, nodes, or clusters. Safe processing requires transactions, durable checkpoints, unique keys, or work-tracking in real data stores.

## 6. Inspecting Job Status and Retry History Properly

In `kubectl get jobs`, `COMPLETIONS` or `DURATION` show only part of the picture. To explain outcomes accurately, combine at least four sources:

~~~bash
kubectl -n batch-lab get jobs -o wide

kubectl -n batch-lab get job job-fail-never \
  -o jsonpath='{.status.active}{" active; "}{.status.succeeded}{" succeeded; "}{.status.failed}{" failed\n"}'

kubectl -n batch-lab describe job job-fail-never

kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never -o wide

kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

Some `status` fields may remain unset initially, so `jsonpath` occasionally prints blank rather than `0`. The Job controller may wait for related Pods to terminate before recording terminal conditions. Wait for status stabilization and check both Job conditions and Pod terminal states before drawing conclusions.

| Signal | What to analyze |
| --- | --- |
| `status.active` rising | Which Pods are actually Running vs. Pending? Are resources sufficient? |
| `status.failed` rising | Exit codes, Pod evictions, node errors, or admission/volume errors? |
| Job `Failed` with `BackoffLimitExceeded` | App failed repeatedly; raising retries helps only for transient, idempotent errors |
| Job `Failed` with `DeadlineExceeded` | `activeDeadlineSeconds` elapsed; remaining retries are disallowed |
| Pod `CrashLoopBackOff` with `OnFailure` | Container restarting repeatedly; read `--previous` logs and `restartCount` |
| Job `Complete` yet bad/duplicate data | Kubernetes verified process exit code, not business correctness |
| Pods gone after completion | TTL controller or cleanup policy removed Job/Pods; rely on external logging for postmortems |

### `backoffLimit` Is Not the Application's Business Call Count

`backoffLimit` bounds Kubernetes-managed retries, unaware of how many times a command called an API, wrote to a database, or uploaded files internally. When commands also perform internal retries (HTTP client retries, Spring Retry, queue redeliveries), total side effects can exceed Pod/Job retry counts. Account for both retry layers and total execution bounds.

## 7. Lab C — Creating a CronJob That Can Overlap Schedules

So far we saw how a Job retries **within a single run**. Next, create a CronJob whose task runs longer than its schedule period so we can observe **multiple scheduled Jobs**.

With a once-per-minute schedule and a 100-second sleep, the prior Job is still active when the next minute arrives—ideal for observing differences among the three concurrency policies.

Create `cron-overlap-allow.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cron-overlap-allow
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Allow
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 180
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: task
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "START $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
                  sleep 100
                  echo "END $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
~~~

Quick explanation:

- `schedule: "* * * * *"` schedules a Job **every minute**; the CronJob controller is not a sub-second precision timer.
- `timeZone: "Etc/UTC"` specifies the schedule timezone. Supported on modern Kubernetes releases; if using an older cluster, check version docs and cluster policies.
- `concurrencyPolicy: Allow` permits multiple Jobs from the **same CronJob** to coexist when schedule ticks overlap.
- `startingDeadlineSeconds: 180` limits how late a missed schedule may still start; it does **not** cap Job runtime. Runtime limits go in `jobTemplate.spec.activeDeadlineSeconds`.
- `backoffLimit: 0` prevents failed tasks from auto-retrying during the overlap test so observations stay clean.
- `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` cap **finished/failed Job history**, not active running Jobs.
- `sleep 100` exceeds the one-minute period, inducing overlaps when the cluster schedules on time.

### 7.1. Run the `Allow` Policy

~~~bash
kubectl apply -f cron-overlap-allow.yaml

kubectl -n batch-lab get cronjob cron-overlap-allow
kubectl -n batch-lab describe cronjob cron-overlap-allow

# Watch over several schedule ticks; exit watch with Ctrl+C.
kubectl -n batch-lab get jobs -w
~~~

In another terminal:

~~~bash
kubectl -n batch-lab get cronjob cron-overlap-allow -o yaml
kubectl -n batch-lab get jobs -o wide
kubectl -n batch-lab get pods -o wide
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

To confirm which Jobs belong to which CronJob, check Job `metadata.ownerReferences` rather than guessing from name prefixes:

~~~bash
kubectl -n batch-lab get job JOB_NAME \
  -o jsonpath='{.metadata.ownerReferences[*].name}{"\n"}'

kubectl -n batch-lab logs job/JOB_NAME
~~~

Replace `JOB_NAME` with an actual generated Job name. With a 100-second task and one-minute schedule, **at least two Jobs from the same CronJob** are typically active concurrently for a window. To prove overlap, capture two Jobs active at the **same timestamp** whose `ownerReferences` point to `cron-overlap-allow`; avoid concluding overlap solely from seeing multiple Completed Jobs in history.

> **Do not leave running indefinitely:** A per-minute CronJob continuously creates new Jobs. Once you have sufficient evidence, pause scheduling with `kubectl -n batch-lab patch cronjob cron-overlap-allow --type=merge -p '{"spec":{"suspend":true}}'` in a shell with proper JSON quoting, or set `spec.suspend: true` via `kubectl edit cronjob cron-overlap-allow`. Suspending **does not cancel already-running Jobs**; wait for them to finish or clean up the exact lab resources.

## 8. Lab D — Comparing `Forbid` and `Replace`

For a fair comparison, run **one CronJob per test pass**, keeping the schedule and task duration identical while changing only `metadata.name` and `spec.concurrencyPolicy`. Avoid running all three CronJobs at once so Jobs are never confused across policies.

| Pass | CronJob name | `concurrencyPolicy` | Expected behavior while prior run is active |
| --- | --- | --- | --- |
| C | `cron-overlap-allow` | `Allow` | Can create a new Job even though the prior Job has not finished |
| D1 | `cron-overlap-forbid` | `Forbid` | Skips the new tick if a Job from this same CronJob is active; skipped ticks may count as missed schedules |
| D2 | `cron-overlap-replace` | `Replace` | Requests replacing the prior active Job with the new scheduled Job; old Job is marked for deletion and Pods may take time to terminate |

### 8.1. Test `Forbid`

Copy `cron-overlap-allow.yaml` to `cron-overlap-forbid.yaml`, changing only:

~~~yaml
metadata:
  name: cron-overlap-forbid
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
~~~

This is an **excerpt**, not a complete manifest; keep `jobTemplate`, history limits, and deadlines identical to Lab C. After pausing/cleaning up the `Allow` CronJob and verifying no active Jobs remain from the prior pass:

~~~bash
kubectl apply -f cron-overlap-forbid.yaml
kubectl -n batch-lab get cronjob cron-overlap-forbid
kubectl -n batch-lab describe cronjob cron-overlap-forbid

# Watch across at least 2-3 schedule ticks.
kubectl -n batch-lab get jobs -w
~~~

Expected:

- While a Job created by `cron-overlap-forbid` **has not finished**, the CronJob does not create another concurrent Job for the next tick.
- After the prior Job finishes, the CronJob can create a Job at the following tick. Do not assume skipped ticks will automatically be made up later.
- Ticks skipped due to `Forbid` may still be counted as **missed schedules** depending on `startingDeadlineSeconds`, controller behavior, and evaluation timing.

If multiple Jobs from the same CronJob appear in `kubectl get jobs`, distinguish **Completed Jobs** from **active Jobs**. `Forbid` does not mean the cluster retains only one historical Job.

### 8.2. Test `Replace`

Create `cron-overlap-replace.yaml` by copying the Lab C manifest and updating the name and policy:

~~~yaml
metadata:
  name: cron-overlap-replace
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Replace
~~~

Keep `jobTemplate` with `sleep 100`, `activeDeadlineSeconds: 180`, and `backoffLimit: 0`.

~~~bash
kubectl apply -f cron-overlap-replace.yaml

kubectl -n batch-lab get cronjob cron-overlap-replace -o yaml
kubectl -n batch-lab get jobs -w
kubectl -n batch-lab get pods -w
~~~

When a new tick arrives while the old Job is still running, `Replace` requests replacing the old Job with a new one. Because Kubernetes resource deletion is **asynchronous**, the old Pod may still be in `Terminating` while the new Pod starts. Never rely on `Replace` as an **absolute distributed lock** preventing concurrent side effects. If the task generates invoices, updates a database, or transfers funds, add synchronization/deduplication in the **data layer** alongside CronJob policy.

### 8.3. Required Observation Matrix

| Observation | Allow | Forbid | Replace |
| --- | --- | --- | --- |
| At next tick while prior Job is active | New Job can be created | New tick creates no parallel Job for this CronJob | Old Job requested for deletion/replacement, new Job created |
| Old Pod status | Continues until done/deadline | Continues until done/deadline | May transition to `Terminating` and be stopped |
| Business impact | Potential overlapping writes | Reduces schedule-induced overlaps within same CronJob | May interrupt work mid-flight and briefly overlap during termination |
| Missed schedules | Not blocked by policy, though controller delays can still miss ticks | Can miss ticks while prior Job is active | Work can be cut short before completion |
| Guarantees exactly-once? | No | No | No |

**Scope of `concurrencyPolicy`:** it governs only **Jobs created by the same CronJob**. Two separate CronJobs writing to the same table, or a Job launched manually from the same template, are **not** mutually excluded by this policy.

## 9. Manually Triggering a Job from a CronJob for Debugging

When you want to test commands, images, RBAC, quotas, and environment without waiting for the schedule, create a manual Job from the CronJob's `jobTemplate`:

~~~bash
kubectl -n batch-lab create job cron-debug-001 \
  --from=cronjob/cron-overlap-forbid

kubectl -n batch-lab get job cron-debug-001 -o wide
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=cron-debug-001
kubectl -n batch-lab logs job/cron-debug-001
~~~

A Job created via `kubectl create job --from=cronjob/...` is a **manual** Job, not a scheduled run managed by the CronJob controller. Thus it only tests the job template and execution environment; it **does not** prove `Forbid` or `Replace` works on that manual Job. To verify concurrency policies, inspect Jobs created by the CronJob scheduler and their actual `ownerReferences`.

Do not reuse an existing manual Job name; Job templates generally cannot be edited in place after creation. To rerun, pick a new name or delete the verified lab Job first.

## 10. What Is a Missed CronJob Schedule?

A CronJob schedule is not a guaranteed queue ensuring every tick runs once. A schedule tick may be missed because:

- The CronJob controller was down or unable to reconcile during that window.
- `spec.suspend: true` paused Job creation.
- `Forbid` blocked starting a new tick while the previous Job remained active.
- Cluster capacity shortages, API server errors, or RBAC/policies prevented Job creation.
- `startingDeadlineSeconds` expired, making an overdue tick ineligible to start.

**`startingDeadlineSeconds` is not a Pod runtime timeout.** For example, suppose a tick was due at 10:00 and the controller could only process it at 10:05: with a 180-second deadline, that tick has already expired. Once a Job starts, runtime caps come from the Job's `activeDeadlineSeconds` (if set).

Key production design considerations:

- The CronJob controller checks schedules periodically; setting `startingDeadlineSeconds` too short (especially shorter than the controller reconciliation interval) can cause ticks to be skipped.
- The controller inspects only a bounded number of missed schedules; if too many accumulate, the CronJob may stop creating Jobs for missed ticks and emit logs/events.
- Switching `suspend` from `true` back to `false` without proper deadline bounds can cause the controller to backfill eligible missed schedules. Never assume resuming runs strictly once at the current time.
- Timezone behavior relies on `spec.timeZone` where supported. Watch out for DST in local timezones; for deterministic batch windows, `Etc/UTC` is usually easier to audit.
- On supported Kubernetes versions, CronJob-created Jobs carry annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` recording the intended schedule time; availability depends on version. Distinguish **scheduled time**, **`creationTimestamp`**, and actual application start time.

For business tasks that cannot afford skipped windows, model expected processing checkpoints (such as `2026-11-29T10:00Z`) in a database or queue to support safe backfill, rather than treating CronJob scheduling as proof every batch completed.

## 11. Designing Idempotent Retries and Overlap Handling

Kubernetes can **retry Jobs** and **schedule new Jobs**, but cannot know what writes already succeeded before a container died. A Job that executes an `INSERT` and times out before logging "Done" may be retried—producing duplicate records unless business constraints prevent it.

### 11.1. Idempotency Keys and Checkpoints

Choose a deterministic identifier for each unit of work, such as:

`(job_type, scheduled_time_utc, tenant_id, input_partition)`

In the database, enforce a unique key/transaction so work commits **at most once per identifier**. Every retry uses the same idempotency key; never generate a fresh key just because a Pod UID changed. For multi-step long jobs, persist durable checkpoints so retries resume from a valid stage.

Illustrative pseudocode:

~~~text
run_batch(batch_key):
    if result_exists_and_complete(batch_key):
        return success

    acquire_transaction_or_lease_for(batch_key)
    try:
        if result_exists_and_complete(batch_key):
            return success

        result = compute_deterministically(batch_key)
        persist_result_and_mark_complete_atomically(batch_key, result)
        return success
    finally:
        release_transaction_or_lease(batch_key)
~~~

This is a logical pattern, **not an executable script**. `persist_result_and_mark_complete_atomically` must rely on real database primitives; local container marker files or unfenced Redis locks are not fully safe under network partitions or Pod loss.

### 11.2. Design Decisions Matrix

| Scenario | Design approach |
| --- | --- |
| Duplicate writes on Job retry | Unique constraints, idempotency keys, upserts/transactions |
| Two scheduled Jobs writing simultaneously | `Forbid` reduces overlaps within one CronJob; add business locks or data partitioning |
| `Replace` terminates an old Job mid-flight | Checkpoints, transaction rollbacks, SIGTERM handling, resumable state |
| Calling external APIs | API idempotency keys, deduplication/outbox, and unknown-outcome timeout handling |
| Parallel batch `parallelism > 1` | Assign distinct partitions/indexes per Pod with non-overlapping inputs |
| Job finishes Complete yet data is missing | Verify business counts, checksums, and checkpoints; Kubernetes checks only exit codes |
| Must process every scheduled tick reliably | Persist schedule ticks in a work table; reconcile missed ticks and backfill safely |

### 11.3. Graceful Termination and Resources

When CronJob `Replace` or an operator deletes a Job, Pods receive termination signals. Applications should handle SIGTERM, size `terminationGracePeriodSeconds` appropriately, and flush/checkpoint state before exiting. Never assume processes get unlimited shutdown time; once the grace period expires, kubelet forces termination.

For Java/Spring Boot batch apps, account for database connections, transaction timeouts, thread pools, HTTP clients, and shutdown consistency. Declare Pod resource requests/limits so the scheduler places batch Pods on nodes with capacity; CPU/memory starvation can turn short jobs into slow runs that trigger CronJob overlaps.

## 12. Bounding Runtime and Job Lifecycles

Batch operations require clarity on when Jobs may run, retry, and be garbage-collected:

~~~yaml
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      terminationGracePeriodSeconds: 30
~~~

This is a **Job field snippet**, not a complete manifest.

- `backoffLimit` bounds Job-controller retries.
- `activeDeadlineSeconds` caps total active Job lifetime; exceeding it can fail the Job even if retries remain. It applies across the entire Job, not just a single Pod.
- `ttlSecondsAfterFinished` lets the TTL controller clean up finished/failed Jobs and cascade-delete dependent resources. If you need time to inspect Pods/logs, pick a sufficiently long TTL or ship logs off-cluster.
- `terminationGracePeriodSeconds` sets how long a Pod has to shut down cleanly when terminated.

**Setting a TTL does not replace log/audit retention policies.** In production, Jobs/Pods may be cleaned up while business outcomes, timestamps, checksums, and run IDs must survive beyond Pod lifecycles.

### Should You Increase Retries When a Job Keeps Failing?

Increase retries only for transient, recoverable failures with safe re-execution—such as brief network blips, short upstream unavailability, or rate limits with backoff. If failures stem from invalid schemas, missing images, expired Secrets, or logic bugs, extra retries waste cluster capacity and amplify error traffic.

To diagnose properly, read `exitCode`, termination reason, Events, logs, metrics, and dependency status. Never bump `backoffLimit` blindly simply because a Job shows `Failed`.

## 13. Inspecting CronJob and Job Status After Schedule Ticks

After running each pass, gather read-only evidence:

~~~bash
kubectl -n batch-lab get cronjobs
kubectl -n batch-lab describe cronjob cron-overlap-forbid

kubectl -n batch-lab get jobs --sort-by=.metadata.creationTimestamp
kubectl -n batch-lab get pods --sort-by=.metadata.creationTimestamp

kubectl -n batch-lab get cronjob cron-overlap-forbid \
  -o jsonpath='{.status.lastScheduleTime}{"\n"}'

kubectl -n batch-lab get jobs -o yaml
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

In `Job.status`, watch `active`/`succeeded`/`failed` and `Complete`/`Failed` conditions. In `CronJob.status`, check `active` (list of object references), `lastScheduleTime`, and `lastSuccessfulTime` if present. Never mistake `lastScheduleTime` for proof of success: it marks when a run was scheduled, whereas success lives in the Job and application output.

### Observation Log Template

| Time (UTC) | CronJob and policy | Child Job / `ownerReference` | Pod state | Conclusion |
| --- | --- | --- | --- | --- |
| Tick 1 | `cron-overlap-allow` / Allow | Job A | Running | First run in progress |
| Tick 2 | `cron-overlap-allow` / Allow | Job A + Job B | Both active | Overlap observed |
| Tick 1 | `cron-overlap-forbid` / Forbid | Job C | Running | In progress |
| Tick 2 | `cron-overlap-forbid` / Forbid | Only Job C active | No parallel Job created | Tick prevented by Forbid |
| Tick 1 | `cron-overlap-replace` / Replace | Job D | Running | In progress |
| Tick 2 | `cron-overlap-replace` / Replace | Job D requested deleted, Job E created | D may be Terminating | Replace is not an exactly-once lock |

*This table shows target expectations for the exercise; fill in actual timestamps, names, and states observed on your cluster. Never copy the sample as "executed evidence" without running it.*

## 14. End-to-End Lab Workflow and Grading Rubric

To complete the lab with verifiable evidence, follow this sequence:

1. **Prepare:** record `kubectl config current-context`, dedicated namespace, RBAC permissions, images, and baseline cluster state.
2. **Successful Job:** apply `job-success.yaml`, observe up to two active Pods per target, four completions, and `Complete` condition.
3. **Retry with new Pods:** apply `job-fail-never.yaml`, verify Job fails per `backoffLimit: 2`, and summarize Failed Pods and exit codes.
4. **Retry in same Pod:** apply `job-retry-onfailure.yaml`, record `restartCount` and `--previous` logs; explain why `emptyDir` is only a temporary marker.
5. **CronJob Allow:** create `cron-overlap-allow`, observe at least two Jobs from the same CronJob concurrently active, recording `ownerReference` and timestamps.
6. **CronJob Forbid:** suspend/clean up `Allow`, run `Forbid`, record a tick arriving while the prior Job is active without spawning a concurrent Job for that CronJob.
7. **CronJob Replace:** suspend/clean up `Forbid`, run `Replace`, observe the old Job being terminated and a new Job created; note old Pods may remain `Terminating`.
8. **Risk mitigation:** explain how idempotency keys/checkpoints prevent duplicate records across retries, overlaps, or `Replace`.
9. **Compile report:** include commands, outputs, timestamps, owner checks, PASS/FAIL status, and any open issues.
10. **Clean up:** suspend schedules and delete only lab-created objects; verify the namespace holds no unintended leftovers.

### Evaluation Rubric

| Criterion | Required evidence |
| --- | --- |
| Job completions/parallelism | Job `Complete`, `succeeded=4`, logs or Pod list |
| Retry with `Never` | Job `Failed`, exit code, Pod retries, and `backoffLimit` |
| Retry with `OnFailure` | Incremented restart count, `--previous` log, and Job `Complete` |
| Allow | Two child Jobs from the same CronJob concurrently active |
| Forbid | No concurrent new Job from the same CronJob while prior Job is active |
| Replace | Old Job requested for deletion when new scheduled Job appears |
| Business reliability | Clear explanation of idempotency/checkpoints and CronJob policy limits |
| Safe operations | Correct context/namespace, scoped names, no stray active schedules, scoped cleanup |

**PASS** requires demonstrating all three Job behaviors and all three CronJob policies, explaining how retries differ from overlapping schedules, and explaining how to prevent duplicate side effects. If the cluster does not run CronJob schedules or lacks quota, mark **BLOCKED/UNCLEAR** with the reason rather than guessing from YAML.

## 15. Post-Lab Cleanup

With per-minute CronJobs, **stop scheduling first** so new Jobs are not spawned during cleanup. Run the commands below only after verifying you are in the lab namespace targeting the exact resource names you created. Deleting a CronJob normally deletes child Jobs via `ownerReferences`/garbage collection depending on propagation policy; it does **not** automatically remove manually created Jobs.

~~~bash
kubectl config current-context
kubectl -n batch-lab get cronjobs,jobs,pods

# Stop lab-created CronJobs; "not found" is expected for passes you skipped.
kubectl -n batch-lab delete cronjob cron-overlap-allow
kubectl -n batch-lab delete cronjob cron-overlap-forbid
kubectl -n batch-lab delete cronjob cron-overlap-replace

# Delete manually created Jobs by exact name.
kubectl -n batch-lab delete job job-success
kubectl -n batch-lab delete job job-fail-never
kubectl -n batch-lab delete job job-retry-onfailure
kubectl -n batch-lab delete job cron-debug-001

# Inspect remaining objects, waiting for garbage collection to finish if needed.
kubectl -n batch-lab get cronjobs,jobs,pods
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

To clean up after each pass before starting the next policy, delete the prior pass's CronJob and wait for its owned Jobs/Pods to terminate. Always **verify `ownerReference` and labels** rather than deleting every Job in the namespace. Never run `kubectl delete jobs --all -A` or delete an entire namespace containing resources outside this lab.

If you were assigned a completely dedicated namespace and confirmed no data needs to remain, ask your admin to clean up the namespace per organizational procedures. This lab does not require deleting the namespace.

## 16. Common Errors and Remediation

| Symptom | Likely cause | Verification and action |
| --- | --- | --- |
| Job creates no Pods | Missing permissions, quota, admission policy, invalid Job spec | `describe job`, Events, RBAC; check namespace |
| Pod `Pending` | Insufficient CPU/RAM, affinity/taints, quota | `describe pod`, scheduler Events |
| Pod `ImagePullBackOff` | Cannot pull image or registry policy | Check image, pull secret, and network/registry |
| Job fails sooner than expected | `activeDeadlineSeconds`, `podFailurePolicy`, or infra error | Check Job conditions and terminal reason |
| `OnFailure` shows many container restarts | Repeated failures inside the same Pod | `--previous` logs, `restartCount`, `backoffLimit` |
| CronJob creates no Jobs | Tick not reached yet, `suspend=true`, missed schedule, RBAC/controller error | `describe cronjob`, `lastScheduleTime`, Events, timezone |
| `Forbid` still shows many Jobs in list | Completed Jobs retained in history or Jobs from another CronJob | Compare `active` status and `ownerReferences` |
| `Replace` leaves old Job Pods visible | Asynchronous garbage collection / termination | Check `Terminating` status and grace periods |
| Overlap not observed | Job finishes faster than schedule interval or slow scheduler | Keep `sleep 100`, watch at least two ticks; inspect actual Jobs |
| Job Complete yet duplicate report rows written | Task lacks idempotency; data written multiple times | Add batch keys, transactions/unique constraints, checkpoints |
| `kubectl logs job/...` misses attempts | Command picks one Pod | List Pods by `job-name` or inspect central logs |
| Cannot delete Job/Pod | Finalizers, policies, resources still terminating | Check owner/cleanup state; never strip finalizers recklessly |

## 17. Self-Assessment Questions

1. With `completions: 4` and `parallelism: 2`, why can more than four Pods be created if the app errors out?
2. How do `restartPolicy: Never` and `OnFailure` change where retries appear across Pods vs. containers?
3. With `backoffLimit: 2`, why might a Job fail before exhausting all retries?
4. A CronJob has `schedule: "* * * * *"` and its Job runs for 100 seconds. What happens under `Allow`, `Forbid`, and `Replace`?
5. Why does `Forbid` prevent overlaps only within the same CronJob, without protecting against manual Jobs or another CronJob?
6. Does `Replace` guarantee two Pods never run simultaneously during termination/handover? Why or why not?
7. How does `startingDeadlineSeconds` differ from `activeDeadlineSeconds`?
8. When a Job commits a database write and the Pod dies before finishing, how do you prevent duplicate records?
9. Why does `Job.status.succeeded=1` still not prove the exported output is accurate and complete?
10. What evidence distinguishes a CronJob missing a schedule tick from `Forbid` skipping a tick while a prior Job is active?

## 18. References

- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): Job model, completions, parallelism, retries, and completion conditions.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): schedules, `concurrencyPolicy`, suspend, missed runs, and Job history.
- [Kubernetes — TTL-after-finished](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/): when finished or failed Jobs are cleaned up by TTL.
- [Kubernetes — Job Pod Failure Policy](https://kubernetes.io/docs/concepts/workloads/controllers/job/#pod-failure-policy): fine-grained handling of exit codes and Pod failures on supported versions.
- [Kubernetes — kubectl create job](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/): creating manual Jobs from a CronJob template for debugging.
- [Kubernetes — Resource Management for Pods](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, and scheduling/capacity impact on batch workloads.

Timings, schedules, and retry counts in this lab are illustrative values. On real clusters, consult docs for your exact Kubernetes version and verify task runtimes, data semantics, RPO/RTO, workload quotas, and side-effect safety before putting batch jobs into production.

**Remember:** **Job** controls completion and retries for a single batch execution; **CronJob** coordinates when Jobs are spawned and manages schedule overlaps for **that CronJob alone**. Business reliability also depends on idempotency, checkpoints, time bounds, access control, and verified recovery evidence. A batch reported `Complete` by Kubernetes is truly successful only when **both the output data and downstream consumers** are verified.
