# Runtime Limits and Pod Failure Policies

A batch import Job is running on Kubernetes. The task may finish in a few minutes, or it could hang because the database stops responding, fail due to malformed input, get evicted by a node issue, or repeat due to retries. A CronJob spawns that Job on a schedule, adding the risk of overlapping runs when an earlier one has not finished. Without runtime limits and failure classification, the system can consume resources indefinitely, overload dependencies, or repeat unintended transactions.

In Kubernetes, **restartPolicy** on the Pod, **backoffLimit**, **activeDeadlineSeconds**, and **podFailurePolicy** on the Job, along with **startingDeadlineSeconds** and **concurrencyPolicy** on the CronJob solve distinct problems. This lesson explains how to combine them so tasks retry when appropriate, stop when unrecoverable, and keep data safe.

This lesson belongs to the **Jobs and CronJobs** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod orchestration with scheduling, resource requests/limits, networking, RBAC, storage, autoscaling, and operating workloads toward **desired state**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **container**, **Pod**, **Job**, and **CronJob** states when work succeeds, fails, or is disrupted.
- Choose **restartPolicy: Never** or **OnFailure** and explain when retries use a new container in the same Pod versus a new Pod.
- Configure **backoffLimit** to prevent prolonged error loops; interpret the **BackoffLimitExceeded** reason.
- Distinguish the **Job-wide** deadline from the **per-Pod** deadline, and recognize that a CronJob's deadline only bounds start time.
- Use **podFailurePolicy** to classify failures by exit code and Pod conditions, within cluster-supported capabilities.
- Understand **Indexed Jobs**, **backoffLimitPerIndex**, **maxFailedIndexes**, and the **FailIndex** action when processing independent work units.
- Choose **Allow**, **Forbid**, or **Replace** for CronJob schedules and prevent overlapping executions.
- Use `kubectl`, Events, Job conditions, Pod status, and logs to verify retry/deadline behavior in a lab without affecting production.
- Design **idempotent** batches with graceful shutdown, resource limits, and appropriate retention.

## 2. Three Reconciliation Levels: CronJob, Job, and Pod

~~~mermaid
flowchart TD
    C["CronJob: schedule, startingDeadlineSeconds, concurrencyPolicy"]
    C -->|"Schedule due and permitted"| J["Job: completions, parallelism, backoffLimit, activeDeadlineSeconds"]
    J --> P1["Pod attempt A: restartPolicy"]
    J -->|"If retries remain"| P2["Pod attempt B"]
    P1 --> A["Container A: Running -> Terminated"]
    P2 --> B["Container B: Running -> Terminated"]
    P1 --> F["Pod outcome / podFailurePolicy"]
    P2 --> F
    F --> J
~~~

- **CronJob controller** tracks the schedule and creates Jobs from **jobTemplate**.
- **Job controller** tracks completed/failed work units and applicable limits to create more Pods or stop.
- **Kubelet** on the node starts containers and handles restarts per the Pod's **restartPolicy**.
- **The application inside the container** determines exit codes, checkpoints, internal timeouts, data consistency, and SIGTERM handling.

Do not confuse "Kubernetes retries" with "Kubernetes guarantees a transaction runs strictly once." A batch can rerun, and external operations require deduplication.

| Level | Typical Configuration | Decision |
| --- | --- | --- |
| CronJob | schedule, timeZone, startingDeadlineSeconds, concurrencyPolicy | Should a Job be created for this schedule? |
| Job | completions, parallelism, backoffLimit, activeDeadlineSeconds | Create another Pod or terminate the Job? |
| Pod template | restartPolicy, activeDeadlineSeconds, container resources | How are Pods/containers allowed to run? |
| podFailurePolicy | rules, onExitCodes, onPodConditions | Should this Failed Pod count as a retryable failure? |
| Process | exit code, transactions, internal backoff | Did the work succeed in business terms? |

## 3. Pod Status Is Not Job Status

**Pod phase** includes values like Pending, Running, Succeeded, Failed, and Unknown. **Job status** carries counters like active, succeeded, failed, and conditions.

| Status / Observation | Meaning | What Not to Infer |
| --- | --- | --- |
| Pod **Pending** | Pod is waiting for conditions to create/start containers | Application has executed business logic |
| Pod **Running** | Pod is bound to a node and containers are running or may be restarting | Job is healthy or about to Complete |
| Pod **Succeeded** | Pod's containers exited successfully per rules | The entire Job met all completions |
| Pod **Failed** | Pod attempt failed | The entire Job immediately Failed |
| Job **Complete=True** | Job completion criteria were satisfied | Side effects occurred strictly once |
| Job **Failed=True** | Job concluded as failed | Every Pod actually ran the app before failing |

**CrashLoopBackOff** is a reason indicating a container waiting to restart, not a Pod phase. With **restartPolicy: OnFailure**, a Pod can accumulate a high **restartCount** while the visible count of Failed Pods stays small.

Inspection example:

~~~bash
kubectl -n batch-lab get jobs,pods
kubectl -n batch-lab describe job <job-name>
kubectl -n batch-lab describe pod <pod-name>
kubectl -n batch-lab get pod <pod-name> -o yaml
~~~

Inspect **status.containerStatuses[*].state**, **lastState**, **restartCount**, and **exitCode**. Exit code 0 normally indicates success; non-zero exit codes indicate failure per the app's contract. **Exit code 137** does not always mean OOMKilled: check **reason**, limits, and Events.

## 4. `restartPolicy` for Job-Managed Pods

For Jobs, **spec.template.spec.restartPolicy** uses **Never** or **OnFailure**. Do not select **Always** for a standard Job's Pod template like a Deployment, because batch work must terminate.

### 4.1. Never: Failures Produce Separate Pod Attempts

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sample-never
  namespace: batch-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo failed; exit 7"]
~~~

When the container exits non-zero, kubelet does not restart that container inside the same Pod. The Pod may transition to **Failed**, and then the Job controller creates another Pod if retries remain. Separate Pod attempts have **different UIDs**, helping isolate logs and exit codes per attempt.

**Never is mandatory when using podFailurePolicy** to classify Pod failures. It is also often convenient for auditing individual attempts.

### 4.2. OnFailure: Container May Restart Inside the Same Pod

~~~yaml
spec:
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo failed; exit 7"]
~~~

Kubelet can create a new container instance **inside the same Pod** when a container fails. The **Pod UID stays unchanged** across this restart, while **containerID** and **restartCount** may change.

The Job controller factors container restarts in associated Pods into **backoffLimit** rules. A Job with one visible Pod in phase Running can still hit the retry threshold because the container failed multiple times.

| Property | Never | OnFailure |
| --- | --- | --- |
| Failing container | Not restarted inside the Pod | Kubelet may restart inside the Pod |
| On retry | Typically creates a new Pod | May restart container in existing Pod |
| Pod UID | New Pod gets a new UID | Restart within Pod preserves UID |
| Log history | Look up per Pod attempt | Check restartCount and previous logs |
| Using podFailurePolicy | **Compatible/required** | Not used together with podFailurePolicy |
| Startup overhead | New Pod incurs scheduler/runtime overhead | May avoid creating a new Pod object |

Whichever option is used, the application must tolerate repeating portions of its work.

## 5. `backoffLimit`: Limiting Failed Attempts

**Job.spec.backoffLimit** caps the failures/retries a Job accepts per controller rules. For regular Jobs, the default is typically **6**, though declaring it explicitly according to needs is good practice. When using **backoffLimitPerIndex**, related defaults may differ.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-limited
  namespace: batch-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo retryable-error; exit 7"]
~~~

The controller applies **increasing backoff** between attempts, preventing rapid creation of failing Pods. Upon reaching the Job's limit, the Job can transition to Failed with **BackoffLimitExceeded**.

**backoffLimit: 2 does not guarantee exactly three business side effects.** Pod counts and restarts can be affected by race conditions, Pod deletions, termination states, policies, or node issues. Idempotency must be implemented in the application and external storage/APIs.

### 5.1. Why Not Increase `backoffLimit` Indefinitely?

Suppose an input CSV is missing a required column. Retrying the same file 50 times will still fail and may fire off bursts of useless requests. Better to have the app return a **dedicated exit code for unrecoverable errors**, and use podFailurePolicy **FailJob**.

For transient connectivity issues, retry with bounded backoff, combining in-app **timeouts** with **activeDeadlineSeconds** on the Job to prevent runaway execution.

### 5.2. Tracking Backoff with `OnFailure`

With OnFailure, inspect:

~~~bash
kubectl -n batch-lab get pods -o wide
kubectl -n batch-lab describe pod <pod-name>
kubectl -n batch-lab logs <pod-name> -c worker --previous
~~~

If a Pod's container restarts continuously, the Job can count those restarts toward the backoff threshold. **Counting Failed Pods alone is not enough** to determine how many retries a Job has left.

## 6. Two Levels of `activeDeadlineSeconds`

This is the easiest setting to misconfigure in this lesson:

| Configuration Location | Limits | Behavior on Expiration |
| --- | --- | --- |
| **Job.spec.activeDeadlineSeconds** | Active duration of the **entire Job**, starting from `startTime` managed by the Job controller | Job controller stops the Job and handles active Pods; Job can fail with **DeadlineExceeded** |
| **Job.spec.template.spec.activeDeadlineSeconds** | Active duration of **each Pod** | Kubelet terminates the overdue Pod; Pod fails, Job may retry |
| **CronJob.spec.startingDeadlineSeconds** | Allowed lateness window to **create/start a scheduled Job** | Overdue schedules may be skipped; does not limit Job runtime |

The first two fields share the same name but operate at different levels with different effects.

### 6.1. Total Deadline at the Job Level

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 300
  backoffLimit: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 900"]
~~~

The Job has an active budget of **300 seconds** tracked by the controller, even though the task attempts to sleep **900 seconds**. When the deadline expires before completion, the controller halts the Job, terminates associated Pods, and marks it failed.

**The total deadline can stop a Job before `backoffLimit` is exhausted.** Retries will not continue just because retry budget remains once the overall time limit expires.

### 6.2. Deadline per Pod Attempt

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-pod-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 1
  template:
    spec:
      activeDeadlineSeconds: 15
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 90"]
~~~

Each Pod attempt gets roughly **15 seconds** active runtime under Pod deadline rules. When a Pod fails with **DeadlineExceeded**, the Job can still create another Pod if backoff and the **120-second** Job-wide deadline have not been exceeded.

**Pod-level `activeDeadlineSeconds` is not a total Job cap.** One Pod terminating after its deadline does not necessarily stop the entire Job.

### 6.3. Deadlines and Scheduling

Scheduling time, image pulls, init containers, startup, and node waiting can cause a Job or Pod to miss a tightly set budget. Never take ideal average processing time and set the deadline right on the edge.

For Jobs that are suspended/resumed, **startTime** and deadline accounting follow specific rules and may reset upon resume depending on controller behavior. Do not use suspend as an ad-hoc deadline extension; verify on your target cluster.

### 6.4. `terminationGracePeriodSeconds` Is a Separate Mechanism

**Pod.spec.terminationGracePeriodSeconds** governs the graceful shutdown window when a Pod/container is instructed to stop under Kubernetes rules. It does **not** replace Job `activeDeadlineSeconds`. When a deadline expires, actual shutdown duration still depends on container termination, volumes, nodes, and status updates.

## 7. `podFailurePolicy`: Intentional Failure Classification

A Job may fail for different reasons:

- **Exit 42:** malformed input data, cannot be fixed by retrying.
- **Exit 7:** transient database connection failure, safe to retry.
- **Pod evicted** due to a disruption recorded by the node/controller.
- **Container OOMKilled:** may require higher memory or code fixes rather than endless retries.

**Job.spec.podFailurePolicy** allows applying **rules** by exit code or Pod condition. Clusters supporting this feature evaluate rules **in order**—the first matching rule determines the action; unmatched failures typically fall back to the default **Count** behavior.

| Action | Effect | When to Use |
| --- | --- | --- |
| **FailJob** | Stops the Job when a failure matches instead of retrying | Unrecoverable errors |
| **Count** | Counts the failure toward backoff | Errors permitted bounded retries |
| **Ignore** | Excludes this failure from backoff; may retry | Recognized infrastructure disruptions |
| **FailIndex** | Stops the failed index while letting other indexes run | Indexed Jobs with per-index backoff |

**Mandatory constraint: `podFailurePolicy` requires `restartPolicy: Never`.** With OnFailure, a container could restart inside the same Pod before producing a Failed Pod suitable for policy evaluation.

### 7.1. `FailJob` by Exit Code

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-data
  namespace: batch-lab
spec:
  backoffLimit: 5
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: importer
          operator: In
          values: [42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo invalid-data; exit 42"]
~~~

When the container named **importer** exits 42 and the Pod fails, the Job controller can apply `FailJob` **without waiting to burn through `backoffLimit=5`**. For other exit codes not matching the rule, the Job applies the default Count behavior.

A real application must define clear exit-code conventions, test them, and avoid reusing the same exit code for errors requiring different handling.

### 7.2. `Ignore` by Pod Condition

Some infrastructure disruptions are signaled via the **DisruptionTarget** Pod condition on supporting clusters:

~~~yaml
podFailurePolicy:
  rules:
    - action: Ignore
      onPodConditions:
        - type: DisruptionTarget
          status: "True"
    - action: FailJob
      onExitCodes:
        containerName: importer
        operator: In
        values: [42]
~~~

This is a **Job.spec** fragment, not a full Job manifest. The goal is to avoid consuming backoff budget when a Pod fails due to recognized disruptions, while still failing fast on fatal data errors.

**Never create a rule that ignores every Failed Pod.** If the program always errors and failures are ignored, the Job can spin indefinitely creating new attempts without hitting backoff. Always pair with an overall deadline or external bounds.

### 7.3. Rule Order, Termination, and Job Conditions

The **first** matching rule wins, so place specific rules for disruptions and fatal errors before broader catch-all rules.

`podFailurePolicy` is generally evaluated once the Pod enters a suitable **Failed** state. A `Terminating` Pod with a **deletionTimestamp** that has not yet fully stopped may not yet have been processed by the policy. On newer versions, a Job may show condition **FailureTarget** prior to **Failed** while the controller terminates remaining Pods.

Do not conclude the policy is broken simply by inspecting the Job too early. Compare the timestamp of Pod Failed, container `exitCode`, Events, and Job conditions.

## 8. Indexed Jobs: Bounding Failures per Work Unit

For batches handling multiple independent shards, use **completionMode: Indexed** so each Pod knows its work index. Features like **backoffLimitPerIndex**, **maxFailedIndexes**, and the **FailIndex** action require corresponding cluster support.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-export
  namespace: batch-lab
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
        - name: exporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "processing index=$JOB_COMPLETION_INDEX"
              exit 0
~~~

Meaning:

- **completions: 4:** four work indexes, typically 0, 1, 2, 3.
- **parallelism: 2:** target at most two Pods processing concurrently.
- **backoffLimitPerIndex: 1:** failure retry limit per index.
- **maxFailedIndexes: 1:** limit on failed indexes before the controller stops the Job per policy.
- **JOB_COMPLETION_INDEX:** environment variable telling the container its work slice when Indexed Jobs are supported.

When combining `podFailurePolicy` with Indexed Jobs and per-index backoff, the **FailIndex** action can fail a broken index without immediately aborting the remaining indexes. Read **completedIndexes/failedIndexes** and Job conditions where exposed by the API.

**A few successful indexes do not prove the whole Job succeeded.** Beyond Kubernetes status, verify batch result consistency and per-index side effects.

## 9. CronJob: Controlling Start Time, Not Runtime

CronJob makes schedule-level decisions; for example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: periodic-report
  namespace: batch-lab
spec:
  schedule: "*/10 * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 300
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c", "echo scheduled-report; sleep 15"]
~~~

Three distinct meanings:

1. **schedule**: nominal time when a Job run is scheduled.
2. **startingDeadlineSeconds**: how late a schedule can be and still remain eligible to spawn a Job; past this limit, it may be skipped.
3. **jobTemplate.spec.activeDeadlineSeconds**: maximum active runtime **of the spawned Job**, not CronJob lateness.

For instance, a schedule due at 10:00 gets created by the controller at 10:01. With `startingDeadlineSeconds` **120**, the run can still be created validly. Thereafter it may run up to the Job's own **300-second** deadline measured from the Job's `startTime`. Do not use `startingDeadlineSeconds` to bound runtime.

### 9.1. Choosing `concurrencyPolicy`

| Value | When a Job from the Same CronJob Is Still Running | Consequence |
| --- | --- | --- |
| **Allow** | Creates scheduled Jobs; they may overlap | Fast, but must tolerate overlap |
| **Forbid** | Skips the new schedule while the prior run is unfinished | Avoids overlap, but may drop schedules |
| **Replace** | Replaces the running Job with a new Job | May lose in-flight work and leave partial side effects |

**`concurrencyPolicy` only limits Jobs from that specific CronJob**; it does not block manually created Jobs or Jobs from other CronJobs running the same logic. **Forbid is not a queue** guaranteeing skipped runs will execute later. **Replace does not roll back DB writes, files, or API calls** that already occurred.

### 9.2. Time Zones, Late Schedules, and Missed Schedules

Declare **timeZone** using a valid IANA name like **Etc/UTC** if supported by the cluster. Do not embed **TZ/CRON_TZ** inside the schedule expression when the API rejects it. CronJob scheduling is not a sub-second precision timer: the controller runs periodically, and Job creation can be delayed or skipped in specific situations.

Setting **startingDeadlineSeconds too short** relative to the controller's check interval can prevent schedules from creating Jobs. If **startingDeadlineSeconds** is unset, CronJob handles missed schedules under its own internal bounds; thus, after a long controller outage, assess the risk of catch-up bursts.

### 9.3. `suspend` Does Not Stop Running Jobs

~~~yaml
spec:
  suspend: true
~~~

**suspend=true** prevents the CronJob from creating new scheduled Jobs, while already-created Jobs continue existing and running per their own specs. On un-suspending, missed schedules may be reconsidered depending on `startingDeadlineSeconds` and controller rules; do not re-enable production CronJobs en masse without evaluating load.

## 10. Job Completed/Failed and Cleanup

The Job controller records **active**, **succeeded**, and **failed** Pod counts along with conditions. Depending on the version, final conditions may only be marked once associated Pods have actually terminated.

| Field / Condition | Meaning |
| --- | --- |
| **status.active** | Number of Pods still counted as active |
| **status.succeeded** | Number of successful Pod completions recorded by controller |
| **status.failed** | Number of failed Pod completions recorded by controller |
| **Complete=True** | Job completed per requirements |
| **Failed=True** | Job concluded as failed |
| **FailureTarget=True** | Controller decided the Job must terminate with failure and is cleaning up remaining Pods, when present |
| **BackoffLimitExceeded** | Retry/failure limit exceeded |
| **DeadlineExceeded** | Deadline expired at the corresponding level; check Pod or Job status |
| **PodFailurePolicy** | Policy matched an error rule; inspect specific message |

### 10.1. `ttlSecondsAfterFinished`

~~~yaml
spec:
  ttlSecondsAfterFinished: 3600
~~~

This TTL only starts counting after the Job is **Complete or Failed** and processed by the TTL-after-finished controller; it is meant to **clean up finished Jobs**, not stop hung Jobs. When the Job is deleted, its owned Pods are normally cleaned up by garbage collection.

If logs/artifacts must be kept long-term for auditing, export them to durable storage before the Job is cleaned up.

### 10.2. CronJob History Limits

~~~yaml
successfulJobsHistoryLimit: 2
failedJobsHistoryLimit: 2
~~~

These fields cap how many finished Jobs owned by the CronJob are retained—not Pod retry limits, runtime deadlines, or data durability policies. **History limits and TTL can both delete resources**; design retention deliberately.

## 11. Idempotency and Retries: Application Responsibility

Kubernetes Jobs manage Pod counts and outcomes, but do not provide out-of-the-box **exactly-once execution** for external side effects. Tasks can retry due to non-zero exits, evictions, or recreation during controller reconciliation.

An email send, invoice creation, or file upload may succeed right before the Pod dies without recording "completed." The next attempt must not blindly replay the task.

Common techniques:

- **Idempotency key**: stable identifier for a logical task or index.
- **Unique constraint/transaction**: ensures only one business record is written.
- **Checkpointing** and resume: continue from durably committed progress.
- **Timeouts** on database queries and HTTP APIs; never wait forever.
- **Retries with backoff/jitter** at the right layer for transient failures.
- **Graceful SIGTERM**: finish or roll back in-flight work within termination grace.
- **Concurrency limits** so dependencies are not overwhelmed.

A Job failing due to timeout may still have written partial data. What matters is protecting **business correctness**, not just turning the Job status to Complete.

## 12. Lab 1: Job Stopped by Total Deadline

Run only on a test cluster. Requires `kubectl`, permissions to create namespaces/Jobs, and ability to pull **busybox:1.36**. The task only runs **sleep** and touches no databases or external resources.

### Step 1 — Verify Context and Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace batch-lab
kubectl auth can-i create jobs -n batch-lab
kubectl auth can-i get pods -n batch-lab
~~~

If the namespace already exists, verify it is reserved solely for this lab. If you lack permission to create namespaces, use an assigned lab namespace and update **metadata.namespace** and **-n** flags consistently.

### Step 2 — Save `job-total-deadline.yaml`

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-total-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 25
  backoffLimit: 4
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "starting a long task"
              sleep 120
              echo "this should not complete within deadline"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-total-deadline.yaml
kubectl apply -f job-total-deadline.yaml
kubectl -n batch-lab get job job-total-deadline -w
~~~

Press **Ctrl+C** to stop the watch once observed; stopping watch does not affect the Job.

Expect the Job to fail after exceeding **25 seconds** from the controller's `startTime`, even though the container attempts to sleep 120 seconds. Verify:

~~~bash
kubectl -n batch-lab describe job job-total-deadline
kubectl -n batch-lab get job job-total-deadline -o yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-total-deadline' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

If a Job fails to schedule or start containers in time, the total deadline can still expire; read Events before concluding the application ran.

## 13. Lab 2: Per-Pod Limit and Controlled Retries

Save **job-pod-deadline.yaml**:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-pod-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 1
  template:
    spec:
      activeDeadlineSeconds: 15
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "attempt started"
              sleep 90
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-pod-deadline.yaml
kubectl apply -f job-pod-deadline.yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-pod-deadline' -w
~~~

The first Pod is expected to hit the **15-second deadline** and be marked Failed. The Job can create a retry Pod under **backoffLimit: 1**. Depending on real conditions and event timing, the Job may end Failed due to **BackoffLimitExceeded** or Job-level **DeadlineExceeded**; check the reason rather than guessing.

~~~bash
kubectl -n batch-lab get job job-pod-deadline -o yaml
kubectl -n batch-lab get pods \
  -l 'batch.kubernetes.io/job-name=job-pod-deadline' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Compare **Pod names, UIDs, and phases** across attempts. With `restartPolicy: Never`, retries typically create **new Pods** rather than incrementing `restartCount` in the same Pod.

## 14. Lab 3: Exit Code 42 Triggers `FailJob`

Save **job-fatal-exit.yaml**:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-fatal-exit
  namespace: batch-lab
spec:
  backoffLimit: 6
  activeDeadlineSeconds: 120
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
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "fatal input error"
              exit 42
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-fatal-exit.yaml
kubectl apply -f job-fatal-exit.yaml
kubectl -n batch-lab describe job job-fatal-exit
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-fatal-exit' -o wide
~~~

On clusters supporting **podFailurePolicy**, the Pod exits **42** and the **FailJob** rule stops the Job without burning through all six retries. Wait until the Pod reaches an appropriate terminal state and the Job controller updates conditions; checking immediately after Apply may not yet show `Failed=True`.

If the API server reports an unsupported field or validation error, do not force past the schema; note the cluster version/feature status and skip this portion of the lab.

### 14.1. Comparing the Three Jobs

~~~bash
kubectl -n batch-lab get jobs -o wide
kubectl -n batch-lab get pods --show-labels
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

| Job | Expected Outcome | Fields to Inspect |
| --- | --- | --- |
| **job-total-deadline** | Job deadline expires | `Job.status.conditions`, reason `DeadlineExceeded` |
| **job-pod-deadline** | Pod hits deadline, Job considers retry | Pod phase/UID, backoff, conditions |
| **job-fatal-exit** | Exit 42 -> `FailJob` | Exit code, policy rule, Job `FailureTarget`/`Failed` |

When multiple Pod attempts exist, **kubectl logs job/<name>** may pick only one Pod. To read everything, list Pods by label **batch.kubernetes.io/job-name** and read each Pod's logs individually.

### 14.2. Clean Up Lab Resources

~~~bash
kubectl -n batch-lab delete job job-total-deadline --ignore-not-found
kubectl -n batch-lab delete job job-pod-deadline --ignore-not-found
kubectl -n batch-lab delete job job-fatal-exit --ignore-not-found
~~~

Do not delete the namespace if others' resources remain. Owned Pods are typically removed by garbage collection with some delay.

## 15. Safe CronJob Lab with `suspend`

To inspect CronJob settings without unintentionally spawning periodic Jobs, use **suspend: true**. Save **cronjob-safe-demo.yaml**:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cron-safe-demo
  namespace: batch-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      activeDeadlineSeconds: 60
      backoffLimit: 1
      ttlSecondsAfterFinished: 300
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "manual run from CronJob template"
                  sleep 5
~~~

~~~bash
kubectl apply --dry-run=server -f cronjob-safe-demo.yaml
kubectl apply -f cronjob-safe-demo.yaml
kubectl -n batch-lab describe cronjob cron-safe-demo
~~~

Because **suspend: true**, the controller does not create new scheduled Jobs. You can **manually** create a test Job from the template without enabling the schedule:

~~~bash
kubectl -n batch-lab create job cron-manual-preview \
  --from=cronjob/cron-safe-demo
kubectl -n batch-lab wait --for=condition=complete job/cron-manual-preview --timeout=120s
kubectl -n batch-lab logs job/cron-manual-preview
~~~

This creates an **independent Job** from the template; `concurrencyPolicy` does not lock it against Jobs from other sources. If the Job name already exists, pick a different test name instead of deleting unfamiliar resources.

~~~bash
kubectl -n batch-lab delete job cron-manual-preview --ignore-not-found
kubectl -n batch-lab delete cronjob cron-safe-demo --ignore-not-found
~~~

Never flip **suspend=false** in production without understanding how the controller evaluates missed schedules and catch-up bursts.

## 16. Diagnosing When a Batch Does Not Complete

| Symptom | Possible Cause | Where to Investigate |
| --- | --- | --- |
| Job runs too long | No deadline, app hung or waiting on dependency | Pod logs, internal timeouts, Job `activeDeadlineSeconds` |
| Job Failed: **DeadlineExceeded** | Job-wide deadline expired | Job `startTime`, `spec.activeDeadlineSeconds`, Events |
| Pod Failed: **DeadlineExceeded**, Job still Active | Per-Pod deadline; may retry | Pod `spec.activeDeadlineSeconds`, Job `backoffLimit` |
| Job Failed: **BackoffLimitExceeded** | Multiple attempt failures or restarts | Pod phases, `restartCount`, exit codes |
| `CrashLoopBackOff` on a single Pod | `restartPolicy: OnFailure` | `lastState`, `--previous` logs, `restartCount` |
| `podFailurePolicy` rejected by API | `restartPolicy` not `Never`, invalid schema, or unsupported cluster | `kubectl dry-run=server`, validation error |
| Exit 42 yet policy hasn't `FailJob` | Pod not yet Failed, rule mismatch, or controller hasn't reconciled | Container name/`exitCode`, Pod phase, Job conditions |
| Job retries endlessly due to `Ignore` | Overly broad rule | Narrow the policy, add an overall deadline |
| CronJob creates no Jobs | `suspend`, schedule not due, `Forbid`, missed deadline | `describe CronJob`, active Jobs, status |
| Multiple duplicate Jobs | `Allow`, overlapping schedules, or manually created Jobs | `ownerReferences`, schedule, idempotency |
| `Replace` loses in-progress work | CronJob replaced the running Job | Choose appropriate `concurrencyPolicy` and checkpoints |
| Pod Pending | Scheduling, quota, PVC, image pull | `describe Pod`, scheduler/runtime Events |
| `OOMKilled` | Memory limit too low or high memory usage | `reason`, resource metrics, logs |
| Job Complete but duplicate output | Non-idempotent retries | Unique keys, transactions, business audit |
| Job/Pod vanished | TTL, history limit, or cleanup | Retention, centralized logs |

### 16.1. Investigating Layer by Layer

1. **CronJob:** desired schedule, `timeZone`, `suspend`, `startingDeadlineSeconds`, `concurrencyPolicy`, and Job `ownerReferences`.
2. **Job:** `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds`, `podFailurePolicy`, conditions, and Events.
3. **Pod:** phase, Pod `activeDeadlineSeconds`, node, restarts, `lastState`, and `deletionTimestamp`.
4. **Application:** exit code, timeouts, logs, dependency errors, checkpoints, and idempotency keys.
5. **Infrastructure:** CPU/memory, OOM, taints, node affinity, PVC/PV, CNI, registry, and quotas.

~~~bash
kubectl config current-context
kubectl -n batch-lab get cronjobs,jobs,pods
kubectl -n batch-lab describe job <job-name>
kubectl -n batch-lab get job <job-name> -o yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=<job-name>' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Strings **<job-name>** and **<pod-name>** in the examples are placeholders; replace them with actual names when running.

## 17. Safe Operations and Observability

**RBAC:** Jobs should only hold a ServiceAccount with necessary permissions. If not calling the Kubernetes API, consider **automountServiceAccountToken: false**. Never grant `cluster-admin` to a routine data-processing batch.

**Storage:** Retry Pods may run on different nodes. Data in an old Pod's ephemeral filesystem does not automatically move to a new Pod. Use object storage/PVC/DB with appropriate semantics and verify access modes and data consistency before retrying or running in parallel.

**Scheduling and resources:** Job Pods can stay Pending due to excessive CPU/memory requests or lacking suitable nodes; raising `backoffLimit` does not fix missing capacity. **parallelism** controls concurrency, **backoffLimit** controls retries, and **activeDeadlineSeconds** controls runtime; they are not interchangeable.

**Autoscaling:** HPA typically scales replicas of workloads exposing a scale subresource, not all retry semantics of a Job. Jobs use `completions`/`parallelism`; CronJobs use schedules.

**Observability:** monitor duration, active/succeeded/failed counters, Pod failures, exit codes, restart counts, missed schedules, failed indexes, CPU/memory, and **business outcomes**. Jobs can be purged by TTL/history limits, so long-term logs must be shipped to an independent storage system.

**Modifying desired state:** when Jobs/CronJobs are managed via GitOps/Helm/operators, edit the declarative source instead of patching manually only for the controller to revert it. Before rolling out, check context, namespace, diff, and server dry-run; enforce least privilege.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`OnFailure` always creates a new Pod" | Kubelet may restart the container inside the same Pod |
| "Jobs use `restartPolicy: Always`" | Standard Job Pod templates use `Never` or `OnFailure` |
| "`backoffLimit=2` means strictly three business executions" | Job retries do not guarantee exactly-once side effects |
| "Pod `activeDeadlineSeconds` terminates the whole Job" | Bounds only one Pod; the Job may spawn another attempt |
| "CronJob `startingDeadlineSeconds` stops the Job after that time" | Bounds only schedule start lateness |
| "`TTLSecondsAfterFinished` stops a hung Job" | Cleans up only after the Job has already finished |
| "`podFailurePolicy` works with `OnFailure`" | Requires `restartPolicy: Never` |
| "`Ignore` on all failures keeps the batch making progress" | Can retry infinitely and escalate load |
| "Exit 42 `FailJob` still exhausts `backoffLimit`" | `FailJob` rule can stop immediately on matching failure |
| "`Forbid` is a queue executing every schedule" | Overlapping schedules may be dropped, not queued |
| "`Replace` rolls back changes in the DB" | Only replaces the running Job; does not roll back side effects |
| "`Complete` means executed strictly once" | Application must enforce idempotency |
| "137 definitely means `OOMKilled`" | Read `terminated.reason` and Events |
| "Job Failed means the container ran" | Deadlines or infrastructure issues can stop a Pod before running |
| "Raising retries fixes Pending Pods" | Inspect scheduling/quotas/capacity |
| "Cleanup does not affect observability" | TTL/history limits can delete logs/Pods needed for investigation |

## 19. Production Deployment Checklist

1. How is task **completion** defined? Is exit code 0 sufficient or must outputs/transactions be verified?
2. Does **Never** vs. **OnFailure** match requirements for tracing individual attempts?
3. Is `backoffLimit` reasonable, and is retry cost acceptable?
4. Which input/config/permission failures must **FailJob** immediately? Which should be **Count** or **Ignore**?
5. Are **Job `activeDeadlineSeconds`** and **Pod/application timeouts** configured?
6. For Indexed Jobs, have **backoffLimitPerIndex**, `failedIndexes`, and per-index idempotency been verified?
7. For CronJobs, are schedule, timezone, **startingDeadlineSeconds**, and **concurrencyPolicy** aligned with requirements?
8. If schedules are missed or overlap, will data be duplicated, missing, or overwritten?
9. Does the task handle SIGTERM and checkpoint/roll back safely before deadlines expire?
10. Do Pods have suitable resource requests/limits, namespace quotas, permissions, and storage?
11. Is Kubernetes API access actually needed? If not, has the ServiceAccount token been restricted?
12. Do TTL and history limits retain objects long enough for investigation and log collection?
13. Have key exit codes, dependency timeouts, and Job deadlines been tested on a staging cluster?
14. Are alerts configured for Job Failed, CronJob missed schedules, and abnormal retry spikes?
15. Is there a rollback plan and update path for the GitOps/Helm source after changes?

## 20. Self-Check Questions

1. Why do Job retries with **Never** typically change Pod UIDs, while container restarts with **OnFailure** can preserve the UID?
2. What is the proper interpretation of **backoffLimit** when a Job uses **OnFailure**?
3. How do **Job.spec.activeDeadlineSeconds** and **spec.template.spec.activeDeadlineSeconds** differ?
4. When a Pod hits its deadline and the Job creates another Pod, is that a Kubernetes bug?
5. A Job has `backoffLimit` 6 yet specifies `FailJob` on exit code 42. Why doesn't it wait for six failures?
6. How do **Count**, **Ignore**, **FailJob**, and **FailIndex** differ?
7. Why must every **Ignore** rule be narrowly scoped and paired with a deadline safeguard?
8. What does an Indexed Job gain from **backoffLimitPerIndex** compared to a Job-wide backoff alone?
9. When a CronJob schedule arrives late, does **startingDeadlineSeconds** affect the runtime of the spawned Job?
10. What distinguishes **Allow**, **Forbid**, and **Replace**? Do they block Jobs from another CronJob?
11. Why does **suspend=true** not stop a Job already created by a CronJob?
12. How does `TTLSecondsAfterFinished` differ from `successfulJobsHistoryLimit`/`failedJobsHistoryLimit`?
13. A Job reports exit code 137; what should you inspect before concluding the root cause?
14. A Job reaches Complete yet sent email notifications twice. What must change to guarantee business correctness?
15. When a Job stays Pending due to insufficient node capacity, why is `backoffLimit` the wrong place to fix first?

**Takeaway:** **restartPolicy** governs container restarts inside a Pod; **backoffLimit** and **podFailurePolicy** govern how a Job counts or halts after failures; **activeDeadlineSeconds** caps runtime at the Job or Pod level; and **startingDeadlineSeconds** and **concurrencyPolicy** control scheduled Job creation on a CronJob. Configure at the right layer, bound retries and runtime, build idempotent workloads, and verify Job conditions, Pod status, Events, and business outputs before promoting to production.
