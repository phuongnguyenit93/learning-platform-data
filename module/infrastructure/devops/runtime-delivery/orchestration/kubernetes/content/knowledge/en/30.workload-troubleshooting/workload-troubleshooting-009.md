# Job or CronJob Not Running, Running Twice, or Failing to Complete

A CronJob scheduled to send invoices at 02:00 sometimes fails to create a Job. Another day, two identical emails go out even though the dashboard displays a single execution. A data-processing Job has a Pod `Running` for hours with no output, then Kubernetes unexpectedly spawns a replacement Pod. Operators must distinguish **whether the schedule fired**, **whether the Job was created**, **whether the Pod started**, **whether the process exited**, and **how many times external business side effects actually executed**.

Kubernetes Jobs and CronJobs primarily manage the **desired state of batch workloads**. A CronJob schedules Job creation; a Job manages Pods until completion or failure criteria are met. They **do not guarantee exactly-once execution** for sending emails, transferring money, updating databases, or calling external APIs. Retries, controller reconciliation, Pod termination, network timeouts, and non-idempotent code can all execute a business action more than once.

This lesson belongs to the **Workload Troubleshooting** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Within this module, learners cover Kubernetes across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling—deploying, updating, observing, and troubleshooting workloads by **desired state** and **safe operations**. This section focuses on an **investigation runbook for Jobs/CronJobs not running, running twice, or failing to complete**, paired with harmless exercises in an isolated namespace.

**Learning outcomes:** After this lesson, you will be able to:

1. Trace `CronJob → Job → Pod → container process → external side effects`.
2. Distinguish `spec.schedule`, `timeZone`, `suspend`, `startingDeadlineSeconds`, `concurrencyPolicy`, and missed schedules.
3. Distinguish Job status fields (`active`, `succeeded`, `failed`, `conditions`, `Complete`, `Failed`) from Pod status (`Pending`, `Running`, `Succeeded`, `Failed`).
4. Diagnose a Job without Pods (admission/RBAC/quota), Pending Pods (scheduler/PVC), unstarted Pods (image/volumes), and non-exiting processes (code/dependencies).
5. Analyze `backoffLimit`, `restartPolicy`, `activeDeadlineSeconds`, `parallelism`, `completions`, Indexed Jobs, and Pod failure policies.
6. Explain why `concurrencyPolicy: Forbid` is not a global distributed lock across Job triggers, and why `Replace` does not guarantee the old process stopped before the new one acts.
7. Apply **idempotency keys**, transactional deduplication, leases/fencing, external operation IDs, and checkpointing to mitigate duplicate execution.
8. Use `kubectl get/describe/logs/events` along with owner/selector/timestamp metadata to isolate the exact failing layer.
9. Design monitoring for missed schedules, stuck active Jobs, Job failures, retry storms, queue age, business success, and duplicate side effects.
10. Practice in a test cluster with a **CronJob suspended by default**, manually triggered Jobs from its template, controlled failures, and safe cleanup.

> **Core principle:** **`Job Complete` does not prove a business operation succeeded exactly once**, and **a CronJob creating one Job does not mean the process or side effects executed only once**. Observe Kubernetes layers alongside business outcomes and build retry-safety into the application from the start.

## 1. Control Path Diagram: Who Owns What?

~~~mermaid
flowchart TD
    CLOCK["Instant per cron expression + timezone"] --> CJ["CronJob controller"]
    CJ --> EL{"Create Job per suspend, deadline, concurrency?"}
    EL -->|No| SKIP["No new Job / missed schedule"]
    EL -->|Yes| JOB["Job API object"]
    JOB --> JC["Job controller: Pods / completions / retries"]
    JC --> PC{"Pod creation accepted by API?"}
    PC -->|No| FC["FailedCreate: RBAC/quota/admission"]
    PC -->|Yes| POD["Pod object"]
    POD --> SCH{"Scheduler assigns node?"}
    SCH -->|No| PEND["Pending / FailedScheduling"]
    SCH -->|Yes| KUBE["Kubelet + runtime"]
    KUBE --> PROCESS["Container: script / dependency / I/O"]
    PROCESS --> EXIT{"Process exits?"}
    EXIT -->|Exit 0| SUCC["Pod Succeeded → Job success criteria"]
    EXIT -->|Nonzero / killed| FAIL["Pod Failed / container restart / Job backoff"]
    EXIT -->|Never exits| HANG["Prolonged Running; deadline or intervention"]
    PROCESS --> SIDE["Database / email / payment / queue side effects"]
~~~

**This diagram is a diagnostic model**, not a guarantee that controllers execute strictly once or purely sequentially. Kubernetes relies on reconciliation loops, eventual consistency, deletion/termination grace periods, policies, and provider-specific behavior.

### 1.1. CronJob Not Running vs. Job Not Running Are Different Failures

| Observation | Layer to Check First | Supporting Data |
| --- | --- | --- |
| Scheduled time passed with no Job created | **CronJob controller/schedule** | CronJob YAML, `suspend`, `lastScheduleTime`, Events |
| Job exists yet has no Pods | **Job controller + Pod admission** | Job Events, `FailedCreate`, quota, Pod template |
| Pod exists yet stays `Pending` | **Scheduler/storage/constraints** | Pod Events `FailedScheduling`/`FailedMount` |
| Pod `Waiting`/`ImagePullBackOff` | **Kubelet/runtime/registry** | Pod status/container waiting reason, Events |
| Pod `Running` long without exiting | **Application/timeouts/dependencies** | Logs, traces, progress, network/storage signals |
| Pod failed; Job spawns another Pod | **Job retries/backoff** | `restartPolicy`, `backoffLimit`, Pod history |
| Job Complete yet email sent twice | **Business side-effect semantics** | Idempotency ledger, DB/audit/external API IDs |
| Job finished yet missing from history | **TTL/history cleanup/retention** | CronJob history limits, TTL, central logs |

### 1.2. Desired State vs. Reality Across Layers

~~~text
CronJob:
  spec.schedule = "*/5 * * * *"
  → each scheduled instant may trigger a Job creation request.

Job:
  spec.completions = 1
  spec.parallelism = 1
  → controller works toward one valid completion.

Pod:
  spec.restartPolicy = Never
  → container executes; on failure, Job may create another Pod.

Business:
  "Send email once for order X"
  → NOT guaranteed by Kubernetes merely because completions=1.
~~~

A Job may retry after a Pod failure; a Pod may already commit a database write before getting killed or before reporting completion. Kubernetes has no awareness of business outcomes like "email sent, ACK/response lost".

## 2. Distinguishing CronJob, Job, Pod, and Container Lifecycles

### 2.1. CronJob Holds the Schedule and Job Template

Example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-scheduler
  namespace: reports
spec:
  schedule: "15 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.invalid/reports:1.0
              command: ["/app/report"]
~~~

This is an **illustrative manifest**; `registry.example.invalid` is intentionally unrunnable. `timeZone` requires cluster/Kubernetes version support. A CronJob spawns **Job API objects** from `jobTemplate` on schedule; each Job then manages Pods.

### 2.2. Job Has No Schedule; It Manages Completions

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: one-time-report
  namespace: reports
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: registry.example.invalid/reports:1.0
          command: ["/app/report"]
~~~

With `completions=1`, `parallelism=1`, and no special failure policy, the controller aims for one successful Pod completion; however, **the process may execute more than once** due to retries, lost Pods, deletions, and edge conditions.

### 2.3. Status Fields to Read in Context

~~~bash
kubectl -n <NAMESPACE> get cronjobs
kubectl -n <NAMESPACE> get jobs
kubectl -n <NAMESPACE> get pods

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> -o yaml
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> describe job <JOB_NAME>
~~~

| Object | Fields to Inspect | Do Not Infer |
| --- | --- | --- |
| CronJob | `spec.schedule`, `timeZone`, `suspend`, `concurrencyPolicy` | Having a schedule does not mean a Job was created |
| CronJob status | `lastScheduleTime`, `lastSuccessfulTime` (when supported), `active` | Recent timestamp does not prove business correctness |
| Job spec | `parallelism`, `completions`, `backoffLimit`, `activeDeadlineSeconds` | One completion does not mean only one attempt |
| Job status | `active`, `succeeded`, `failed`, `conditions` | Failed Pod count does not necessarily equal business failures |
| Pod phase | `Pending`, `Running`, `Succeeded`, `Failed` | Running alone does not confirm progress |
| Container status | `waiting`, `running`, `terminated`, exit code, restart count | Pod phase alone cannot reveal root cause |

Modern Kubernetes API versions may expose additional **Job conditions** like `FailureTarget` or `SuccessCriteriaMet` before terminal `Failed`/`Complete` during Pod tracking/termination; do not treat intermediate conditions as finished cleanup.

### 2.4. OwnerReferences Trace Jobs Back to CronJobs

Jobs created by a CronJob usually carry `metadata.ownerReferences` pointing to the CronJob; Job Pods carry `ownerReferences` pointing to the Job alongside labels/selectors so the Job controller tracks its Pods.

~~~bash
kubectl -n <NAMESPACE> get jobs -o wide
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n <NAMESPACE> get pods -l job-name=<JOB_NAME> -o wide
~~~

The `job-name` label is traditional, while `batch.kubernetes.io/job-name` and `controller-uid` prefixes appear in modern versions. Do not rely on one legacy label blindly across plugins/versions. When precision matters, inspect the **Job's actual selector**:

~~~bash
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.spec.selector}{"\n"}'
~~~

Deleting a Job can garbage-collect its dependent Pods depending on propagation policy; never delete production Jobs without verifying data and log retention.

## 3. Start the Runbook Read-Only to Avoid Duplicate Actions

### 3.1. Gather Incident Facts Before Editing

~~~text
Cluster/context:
Namespace:
CronJob/Job name + UID:
Time window (UTC, business timezone):
Expected scheduled instant:
Actual Job creationTimestamp:
Desired completions/parallelism:
Pods, Node, container exit codes:
Did side effects occur? Is there a business operation ID?
Recent rollout/config changes:
Pod/Job/CronJob events, logs, metrics/trace links:
~~~

If outputs contain customer records, tokens, or production secrets, never paste raw values into external tickets/chat; share minimal identifiers and redacted logs only.

### 3.2. Minimum Read-Only Command Set

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get cronjobs,jobs,pods -o wide
kubectl -n <NAMESPACE> describe cronjob <CRONJOB_NAME>
kubectl -n <NAMESPACE> describe job <JOB_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -l job-name=<JOB_NAME> -o wide
~~~

If no Job exists yet, `describe job` cannot run; focus on CronJob/schedule/controller events first. Read `metadata.creationTimestamp` alongside `status.startTime/completionTime` when present to distinguish **when the Job was created** from **when Pods started/finished**.

### 3.3. Read Logs from the Right Container and Attempt

~~~bash
kubectl -n <NAMESPACE> logs job/<JOB_NAME> \
  --all-containers=true --timestamps=true --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --previous --timestamps=true --tail=200
~~~

`kubectl logs job/<JOB_NAME>` conveniently picks a Pod belonging to the Job, yet **does not guarantee pulling all attempts/Pods**; to investigate retries, list Pods via owner/selector and pull logs per Pod/container. `--previous` works only when a container in the same Pod has a retained prior terminated run—it is not an archive across deleted Pods or Jobs.

### 3.4. Avoid Immediate Actions That Can Double Side Effects

Avoid:

- Running `kubectl create job ... --from=cronjob/...` in production just to "test" when the Job sends emails or charges payments.
- Deleting a processing Pod so the Job retries before checking whether side effects already committed.
- Switching `concurrencyPolicy` to `Allow` while an overdue Job is still running.
- Blindly raising `parallelism` or `backoffLimit`.
- Repeatedly tweaking the CronJob schedule to "fire quickly" without accounting for missed schedules.
- Running a manual script outside Kubernetes using the same operation IDs.

**Before manually retrying, verify idempotency and business commit status**, rather than looking solely at whether the Kubernetes Job shows `Failed`.

## 4. When CronJob Does Not Create a Job: Check Schedule, Timezone, and State

### 4.1. Cron Expressions Operate at Minute Granularity, Not Seconds

Five-field schedule format:

~~~text
*     *     *     *     *
│     │     │     │     └── Day of week
│     │     │     └──────── Month
│     │     └────────────── Day of month
│     └──────────────────── Hour
└────────────────────────── Minute

"*/5 * * * *"   → every 5 minutes
"0 * * * *"     → top of every hour
"30 2 * * *"    → 02:30 daily in configured timeZone
"0 0 * * 1"     → 00:00 Mondays in configured timezone
~~~

Kubernetes CronJobs follow standard cron syntax per docs and support certain macros like `@daily`; **do not add a sixth seconds field** or assume every Linux crontab/systemd timer extension works. Quote `spec.schedule` in YAML so parsers do not misinterpret special characters.

### 4.2. Explicit `timeZone` and Daylight Saving Time (DST)

~~~yaml
spec:
  schedule: "30 2 * * *"
  timeZone: "Etc/UTC"
~~~

`spec.timeZone` accepts IANA timezone names on supported Kubernetes versions; `Etc/UTC` makes schedules straightforward in UTC. When `timeZone` is omitted, schedules follow the controller-manager's local timezone per version/config—**not automatically the developer's or user's timezone**.

**Never embed `TZ=...` or `CRON_TZ=...` inside the `schedule` string**: Kubernetes may reject it; use `spec.timeZone` where supported. In regions observing Daylight Saving Time (DST), "02:30 daily" can fall into a skipped or repeated clock hour. Evaluate schedules by UTC instants, timezone databases, and business rules; if strictly once per business day is mandatory, enforce a **business-day idempotency key** rather than relying solely on cron syntax.

### 4.3. `suspend: true` Pauses Creating New Jobs

~~~yaml
spec:
  suspend: true
~~~

When a CronJob is suspended:

- The controller stops creating **new Jobs** for suspended schedule instants.
- **Already-created Jobs** continue running; CronJob `suspend` **does not terminate active Jobs**.
- Schedule ticks during suspension may accumulate as **missed schedules**.
- Upon flipping back to `suspend: false`, without an appropriate `startingDeadlineSeconds`, the controller may catch up **missed instants** rapidly depending on count, window, and controller semantics.

**Never unsuspend a production CronJob just to "see if it runs"** when it triggers side effects. Check missed schedule windows, active Jobs, and idempotency before resuming.

### 4.4. `startingDeadlineSeconds` Is the Allowed Late-Start Window

~~~yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 120
~~~

Conceptually: the controller considers a missed schedule within a **window of up to 120 seconds** past its scheduled instant before marking it expired and skipping Job creation for that tick. This is a **Job creation delay tolerance**, **not a Pod or Job execution timeout**.

Example:

~~~text
Scheduled instant:       10:00:00
Controller recovers:     10:01:10  (70s late)
startingDeadlineSeconds: 120
→ 10:00 tick may still be eligible for Job creation.

Controller recovers:     10:03:30  (210s late)
startingDeadlineSeconds: 120
→ 10:00 tick has normally expired.
~~~

This arithmetic is illustrative; multiple missed schedules or concurrency policies can alter live behavior. The controller sweeps schedules periodically rather than every exact second; **setting `startingDeadlineSeconds` below ~10 seconds can cause CronJobs to miss schedules** in typical controller implementations. Pick thresholds aligned with SLOs/latency and test on your target version.

### 4.5. Too Many Missed Schedules

The CronJob controller caps backlog checks when it counts **too many missed schedules** (commonly documented as over 100 missed schedules). If an every-minute CronJob stays suspended or its controller goes down for hours, missed ticks accumulate; the controller may **halt creating Jobs immediately** and emit a warning about too many missed starts.

When `startingDeadlineSeconds` is set, the missed-schedule window is bounded from `now - startingDeadlineSeconds` rather than from `lastScheduleTime`; that bounds scheduler backlog—**it does not erase the business need to backfill missed periods**. Before changing settings, check controller logs/events, schedule, `lastScheduleTime`, and deadlines.

### 4.6. Controller-Manager Outages Do Not Guarantee 100% Schedule Preservation

Kubernetes CronJob is a **best-effort scheduler**, not a strict guarantee of one Job per scheduled instant. Control-plane outages, clock/timezone shifts, API errors, leader failover, or reconciliation lag can drop schedules or, in edge cases, spawn Jobs closely together or unexpectedly.

If business logic demands "zero missed daily reports", implement **reconciliation over business periods**: each run processes any uncompleted periods recorded in a durable ledger, rather than assuming the controller spawned a Job for every minute/hour.

### 4.7. Timestamp Clues to Cross-Reference

~~~bash
kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.spec.schedule}{"\n"}{.spec.timeZone}{"\n"}'

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.spec.suspend}{"\n"}{.spec.startingDeadlineSeconds}{"\n"}'

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.status.lastScheduleTime}{"\n"}{.status.lastSuccessfulTime}{"\n"}'

kubectl -n <NAMESPACE> get jobs \
  --sort-by=.metadata.creationTimestamp
~~~

`lastScheduleTime` does not prove app success, and `lastSuccessfulTime` (when present) reflects Job success status without knowing external side effects. Some cluster versions attach `batch.kubernetes.io/cronjob-scheduled-timestamp` annotations to CronJob-spawned Jobs to record the intended scheduled instant, helpful for distinguishing intended cadence from `creationTimestamp`; **do not assume this annotation exists on every version or older Job**.

## 5. `concurrencyPolicy`: Prevents CronJob Overlap, Not Duplicates

### 5.1. Three Policies

| Policy | General Behavior When Schedule Fires While Prior Job Is Active | Trade-off |
| --- | --- | --- |
| `Allow` (default) | Permits creating a new Job concurrently | High throughput, though side effects/locks can contend |
| `Forbid` | Skips starting a new Job while the previous one remains active per controller | Prevents overlap, yet **drops runs** with no auto-replay |
| `Replace` | Requests replacing the active Job with a new Job for the current tick | Can interrupt mid-flight work; committed side effects and grace periods add risk |

### 5.2. `Forbid` Only Evaluates Jobs Owned by That Same CronJob

`concurrencyPolicy: Forbid` does not stop:

- A user running `kubectl create job --from=cronjob/...` manually.
- A second CronJob targeting the same script/database.
- An external API trigger or retry outside Kubernetes.
- Multiple Pod attempts within **a single Job** due to retries or Pod replacement.
- A business operation repeating after a Job restart or timeout before ACK.

Thus `Forbid` is **internal schedule coordination for one CronJob**, not a global distributed lock or idempotency guarantee.

### 5.3. `Replace` Can Abort In-Flight Work Mid-Transaction

If an old Job is updating rows or sending notifications when the next tick fires, `Replace` tells the controller to delete the old Job and start a new one. Pod termination takes time under `terminationGracePeriodSeconds`; old processes may have completed partial work. Without checkpoints or idempotency, workflows easily overlap or leave inconsistent state.

**Never pick `Replace` merely to "keep at most one Job active"** on non-cancellable transactions. Prefer `Forbid` plus backlog reconciliation or a durable work queue with explicit concurrency/leases.

### 5.4. `Forbid` Can Skip All Subsequent Runs If One Job Hangs

~~~text
CronJob: every 5 minutes, concurrencyPolicy=Forbid
10:00 Job: Pod Running, script blocked waiting on DB indefinitely.
10:05: controller sees old Job active → skips new Job.
10:10: skipped again.
10:15: skipped again.
~~~

Here the root cause **is not the cron expression**—it is the hung prior Job. Fix it via app timeouts, `activeDeadlineSeconds`, circuit breakers, and instrumentation; **do not** blindly switch to `Allow`, which piles up multiple hung Jobs against the same struggling dependency.

### 5.5. Policy Decision Table

| Task Type | Reasonable Starting Policy to Review | Additional Controls |
| --- | --- | --- |
| Fast, idempotent polling where each tick stands alone | `Allow` if overlap-safe | ResourceQuota/parallelism, deduplication |
| Long data sync where two runs must not overlap | `Forbid` | Deadlines, backlog reconciliation, skipped-run alerts |
| Cache refresh safe to discard and restart | Consider `Replace` | Cancellation-safe, no partial side effects, audit |
| Sending emails, payments, invoicing | Choose per throughput/SLO; **never rely on policy to stop duplicates** | Idempotency keys, durable ledgers, provider idempotency |

These are starting points, not universal rules. Test real side effects, external retry behavior, and termination before approving a policy.

## 6. Job Exists Without Pods: Controller vs. Admission

A CronJob may successfully create a Job while the Job controller creates no Pods or the API server rejects them. **Do not debug the scheduler when no Pod exists.**

### 6.1. Check Job Counts and Status

~~~bash
kubectl -n <NAMESPACE> describe job <JOB_NAME>
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Check:

- Is `spec.suspend` enabled?
- Is `spec.parallelism` set to `0`?
- Have `spec.completions` and `status.succeeded` already been satisfied?
- Do `status.conditions` show `Complete`, `Failed`, or `FailureTarget`?
- Has `backoffLimit` or `activeDeadlineSeconds` stopped the Job from spawning further attempts?
- Did Pod creation fail with `FailedCreate` due to quota, RBAC, Pod Security Admission, policy webhooks, or missing ServiceAccount?
- Did anyone manually corrupt the Job's selector or `ownerReferences`?

### 6.2. `Job.spec.suspend: true` Differs from `CronJob.spec.suspend`

~~~yaml
# Job spec fragment.
spec:
  suspend: true
~~~

A suspended Job **stops creating new Pods** and the controller can terminate active Pods per version semantics. Upon resuming, Pod attempts may start anew; job-wide `activeDeadlineSeconds` and `status.startTime` have version-specific suspend/resume semantics, so verify docs for your cluster before relying on them as timers.

**Distinguish:**

- `CronJob.spec.suspend=true`: pauses **scheduled creation of new Jobs** without killing existing Jobs.
- `Job.spec.suspend=true`: controls **whether the Job creates/manages Pods**, affecting active executions.

Confusing the two can leave operators thinking they "paused the CronJob" while a long-running task continues mutating data, or "resumed a Job" and inadvertently re-ran side effects.

### 6.3. `parallelism: 0` Temporarily Prevents Pod Creation

`spec.parallelism` sets the desired concurrent Pod count per controller semantics; setting `0` prevents the Job from spawning Pods even when unsuspended. This is a valid technique for throttling concurrency.

~~~text
Job:
  completions: 10
  parallelism: 0
  status.succeeded: 0

Observation:
  No new Pods.
Investigation:
  Check spec.parallelism and owner rather than blaming the scheduler.
~~~

### 6.4. `FailedCreate` Due to ResourceQuota and LimitRange

Example warning:

~~~text
Warning  FailedCreate  job-controller
Error creating: pods "batch-..." is forbidden:
exceeded quota: team-budget, requested: requests.cpu=200m,
used: requests.cpu=900m, limited: requests.cpu=1
~~~

This is **admission rejecting Pod creation**. The Job API object exists, yet the Pod object was never persisted—so no Pod-level `FailedScheduling` Event exists.

Other admission denials:

| API Admission Error | Possible Cause | Remediation Direction |
|---|---|---|
| `exceeded quota: pods` | Namespace hit active Pod quota | Account for concurrent Jobs/Pods and headroom |
| `must specify requests.cpu` | Quota enforces resource fields without defaults | Set explicit requests/limits or LimitRange |
| `violates PodSecurity restricted` | Pod template uses privileged/hostPath/non-compliant securityContext | Fix Pod template; never bypass PSA |
| `serviceaccount ... not found` | Pod references missing or deleted SA | Verify SA existence/namespace/ownership |
| Admission webhook denied | Image/identity/runtime/storage policy rejection | Read message and consult policy owner |
| `Forbidden: cannot create pods` | Controller identity/authorization restricted or misconfigured | Platform review; never grant `cluster-admin` casually |

When admission blocks Pod creation, `kubectl apply job ...` can still exit 0 because the Job object itself was accepted. Always read **Job Events**.

### 6.5. A Job Exhausting Backoff or Deadline Will Not Spawn New Attempts

Once a Job holds condition `Failed` due to `backoffLimit` or `activeDeadlineSeconds`, deleting old Pods **will not bring a Failed Job back to Running**. Decide at the business level whether to launch a fresh Job while preserving idempotency keys and handling partial data. Never manually strip conditions or patch status subresources to "resurrect" production Jobs.

### 6.6. Never Arbitrarily Edit Selectors or `ownerReferences`

The Job controller relies on selectors to match its Pods. Hand-editing labels, selectors, or `ownerReferences` can cause the controller to adopt unrelated Pods, lose track of active Pods, or launch extra attempts. Kubernetes generates controller-UID selectors and validates them; `manualSelector` is an advanced edge case only for teams deeply familiar with adoption semantics.

**Never run `kubectl label pod --overwrite` to force an unrelated Pod into a Job**; it corrupts tracking, telemetry, and side effects.

## 7. Pod Created Yet Not Running: Scheduling, Image, Volume, and Policy

### 7.1. A Pending Pod Does Not Mean the Controller Failed

~~~bash
kubectl -n <NAMESPACE> get pods -l batch.kubernetes.io/job-name=<JOB_NAME> -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
~~~

A `Pending` Pod may be awaiting scheduling, kubelet image pull, or volume mount. Pick the debug branch from **Events** and `containerStatuses[*].state.waiting.reason`.

| Pod Symptom | Layer | Cause / Where to Check |
| --- | --- | --- |
| `FailedScheduling: Insufficient cpu/memory` | Scheduler | Requests exceed node allocatable; affinity/taints/topology |
| `untolerated taint` | Scheduler | Node taints and Pod tolerations; avoid wildcard tolerations |
| `unbound immediate PersistentVolumeClaims` | Scheduler/storage | PVC status, StorageClass, CSI provisioning |
| `FailedMount` | Kubelet/CSI/Secret/ConfigMap | Volumes, permissions, missing references |
| `ImagePullBackOff` | Kubelet/runtime/registry | Image name/tag/digest, pull secrets, policy, registry health |
| `CreateContainerConfigError` | Kubelet/container spec | Missing Secret/ConfigMap/env references, invalid config |
| `CreateContainerError` | Runtime | Entrypoint, OS/arch, sandbox/runtime settings |
| `CrashLoopBackOff` | Container retry/backoff | Entry process exiting nonzero; logs/previous runs |
| `OOMKilled` | Runtime memory enforcement | Memory limits/usage, workload input size |
| `Evicted` | Kubelet/node pressure | Disk/memory/inodes/ephemeral storage shortage |

**Never raise Job `backoffLimit` to cure Pending Pods caused by node shortage**: more retries do not create CPU or PVCs.

### 7.2. Quotas Do Not Replace Node Capacity

A Job Pod may pass namespace `ResourceQuota` checks at the API yet stay `Pending` because no node satisfies its CPU/memory requests, architecture, topology, or volume constraints. Conversely, idle nodes cannot help if admission already rejected the Pod for exceeding namespace quota.

~~~text
Job API created ✓
Pod API created ✓
Pod scheduled ✗
Root cause → scheduler/node/storage; NOT CronJob schedule.
~~~

### 7.3. No App Logs Exist Before the Container Starts

When a Pod is in `ImagePullBackOff`, the image never executed, so `kubectl logs` yields no application output. Inspect `describe pod`, Pod Events, and platform-supplied kubelet/runtime logs. Never conclude "the script hung" when the container never started.

### 7.4. Inspect Both Failed and Succeeded Attempts on Multi-Pod Jobs

~~~bash
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> \
  --sort-by=.metadata.creationTimestamp -o wide

kubectl -n <NAMESPACE> describe pod <FAILED_POD_NAME>
kubectl -n <NAMESPACE> logs pod/<FAILED_POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200
~~~

An older `Failed` Pod alongside a newer `Running` Pod can be normal Job retry behavior. Deleting failed Pods too early erases exit codes, node placement, and logs. Rely on centralized logging to retain evidence after cleanup.

## 8. Job Fails to Complete: Process, Exit Codes, Timeouts, and External Dependencies

### 8.1. A Running Pod Does Not Mean the Task Is Progressing

A process can run indefinitely because it is:

- Blocked on a database query or transaction lock.
- Waiting on an HTTP call with no timeout or cancellation handling.
- Stuck in an infinite loop or unbounded polling.
- Waiting forever for a queue/consumer message that never arrives.
- Deadlocked across goroutines, threads, or processes.
- Hung on file/PVC/object-store I/O, DNS/network, or infinite retries.
- Running a server/`sleep` as the main process instead of exiting once batch work finishes.
- Paired with a sidecar that never terminates per lifecycle rules, keeping the Pod non-terminal.

Kubernetes cannot guess "the report finished writing" while the entrypoint process keeps running. **Jobs generally require the main process to exit with code 0 upon completion**—never use an endless server process as the primary container of a batch task.

### 8.2. Exit Code 0 vs. Nonzero

| Observation | Common Meaning | Further Verification |
| --- | --- | --- |
| Container `terminated.exitCode=0` | Process reported success | Did the business commit/ACK actually succeed? |
| Nonzero exit code | Process reported failure | Inspect logs, error classification, retryability |
| `reason=OOMKilled` | Process killed by memory enforcement | Check memory limits, usage, input size |
| `reason=Error` | Nonzero termination | Check entrypoint, dependencies, app logs |
| `reason=Completed` | Container exited cleanly | Were Pod/Job success criteria fully satisfied? |
| Pod `Succeeded` yet Job not Complete | Other completions/indices remain, or sidecar/controller lag | Check Job status, `completionMode`, `parallelism` |
| Pod `Running` for a very long time | Hung, genuinely slow, or expected long batch | Check progress/heartbeats, deadlines, SLOs |

**Exit 0 can still be a business failure** if a script swallows errors and runs `exit 0` or merely enqueues work without finishing it. Likewise, nonzero exit does not prove external side effects did not occur.

### 8.3. Job Deadline vs. CronJob Schedule Deadline

~~~yaml
spec:
  activeDeadlineSeconds: 600
~~~

On a **Job**, `activeDeadlineSeconds` caps how long the Job may remain active per controller semantics; once exceeded, the Job is marked failed and active Pods are terminated. It **differs** from `CronJob.spec.startingDeadlineSeconds` (the allowed delay creating a Job relative to its scheduled instant).

~~~text
CronJob startingDeadlineSeconds=120:
  "Allow creating the Job up to ~120s past its scheduled time."

Job activeDeadlineSeconds=600:
  "Do not let the Job keep running past ~600s after starting."
~~~

Job active deadline enforcement has controller/node/grace-period latency; it is not a hard millisecond wall-clock SLA. **Deadlines also do not roll back already-committed external side effects.**

### 8.4. Timeouts Belong in Both the App and Dependency Clients

A Job making an HTTP call that hangs for 10 minutes should not wait 15 minutes for the Job deadline to kill it. Design client boundaries:

~~~text
Connect timeout:           5s
Per-request timeout:       30s
Retry count:               bounded
Exponential backoff:       bounded + jitter
Overall business timeout:  8m
Job activeDeadlineSeconds:  10m
~~~

These figures are examples; calibrate from real dependency p95/p99 latencies and SLOs. If `activeDeadlineSeconds` kills a Job mid-run, the app should catch `SIGTERM`, release leases, checkpoint where valid, and allow idempotent business retries.

### 8.5. Catching Shutdown Signals and Termination Grace

Kubelet sends termination signals when a Pod is deleted, a Job hits its deadline, or a node drains. Applications should handle shutdown cleanly:

1. Stop picking up new work items.
2. Finish or safely abort in-flight commits per policy.
3. Persist durable checkpoints or progress state.
4. Release leases/locks (also backed by expirations).
5. Exit with a status reflecting the outcome.

`terminationGracePeriodSeconds` sets the shutdown grace window in PodSpec per Kubernetes semantics; it cannot keep processes alive on a failed node. Avoid inflating grace periods indefinitely just to hide missing cancellation logic.

### 8.6. Sidecars Affecting Job Completion

When a sidecar runs as a **regular container** executing `sleep infinity`, the Pod may never reach `Succeeded` even after the main app exits, depending on entrypoints and controller handling. Modern Kubernetes versions support **native sidecars** via restartable init containers with Job-aware lifecycles; verify platform version support and service mesh injection policies.

**Never see the main app container exit 0 and assume the Pod/Job is Complete**; inspect `containerStatuses` across all containers/initContainers plus Job conditions.

## 9. Retries and Backoff: Why Did the Script Run Multiple Times?

### 9.1. `restartPolicy: Never` vs. `OnFailure`

Job Pod templates must set `restartPolicy` to `Never` or `OnFailure` (`Always`, used in Deployments, is invalid).

| Pod `restartPolicy` | On Nonzero Container Exit | What to Inspect |
| --- | --- | --- |
| `Never` | Container does not restart inside the same Pod; Job controller spawns a **new Pod** if retry budget remains | Multiple Pods with distinct UIDs, each with own logs/exit code |
| `OnFailure` | Kubelet restarts the failed container **inside the same Pod**; restarts also count toward Job backoff per semantics | Single Pod with rising `restartCount` and `--previous` logs |

Thus `kubectl get pods` showing **only one Pod** does not prove the code executed once: with `OnFailure`, that container may have restarted many times inside the same Pod.

### 9.2. `backoffLimit` Counts Failures, Not Sent Emails

~~~yaml
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
~~~

`backoffLimit` caps Job retries across failed Pods/container restarts depending on `restartPolicy` and Job features, typically defaulting to **6** for standard Jobs if unset (with feature-specific exceptions like per-index limits). Upon reaching the limit, the Job transitions to `Failed`.

Kubernetes uses **exponential backoff** between retries; never rely on retry spacing as an accurate business scheduler. Controller reconciliation lag and capacity/quota/admission constraints can further shift retry timing.

**A retry can repeat side effects** if an earlier run called a payment API successfully yet crashed before persisting its result. Pair bounded retry budgets with idempotency rather than raising limits until the Job turns "green".

### 9.3. Not Every Error Should Be Retried

Classification:

| Error Category | Examples | Appropriate Handling |
| --- | --- | --- |
| Transient infrastructure | Downstream 503, temporary node preemption | Bounded retry + backoff/jitter, idempotency |
| Rate limit | HTTP 429 or external API quota | Honor `Retry-After` if provided, rate limit and budget |
| Permanent input | Bad JSON/schema, missing business permissions | Fail fast, send to DLQ / manual review |
| Invalid image/config | `ImagePullBackOff`, missing Secret, bad entrypoint | Fix deployment/config; business retries won't help |
| Data already processed | Business operation ID already completed | Return success / no-op per ledger |
| Partial external commit | DB committed yet acknowledgement lost | Reconcile external state via idempotency key |
| Resource exhaustion | `OOMKilled`, out of disk, node pressure | Adjust capacity/limits/input bounds; avoid retry storms |

For high-stakes business side effects, **classify errors explicitly** so controllers and apps do not loop retrying permanent input bugs.

### 9.4. `podFailurePolicy`

On supporting Kubernetes versions, `Job.spec.podFailurePolicy` lets you dictate how Pod failures are handled based on conditions or container exit codes—for example:

- `Ignore` known transient infrastructure disruptions.
- `Count` failures toward backoff.
- `FailJob` immediately on non-retryable errors.
- `FailIndex` where Indexed Jobs / per-index rules are supported.

Using `podFailurePolicy` requires a compatible Pod template (specifically `restartPolicy: Never` per API rules), and version-specific semantics should be verified in docs. It prevents futile retries on permanent errors, though **it does not make external writes idempotent**.

### 9.5. Never Judge Pod Status from One Snapshot

The Job controller spawns replacement Pods when it detects failures or deletions, and API status/Events lag slightly. Under edge conditions, **multiple Pods for the same Job can exist or run concurrently for a moment** even with `parallelism=1`. Kubernetes Job docs explicitly warn a task can start more than once even when `parallelism=1, completions=1`.

This stems from distributed reconciliation, node failures, and termination uncertainty. Kubernetes aims for eventual Job completion—**it does not provide a distributed exactly-once transaction protocol** across external systems.

### 9.6. Tracking Actual Attempt Counts

~~~bash
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.status.active}{" "}{.status.succeeded}{" "}{.status.failed}{"\n"}'

kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> \
  --sort-by=.metadata.creationTimestamp -o wide

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
~~~

Never estimate business executions via `failed + succeeded` when `OnFailure` restarts inside the same Pod or when Pods have been cleaned up. Use application attempt IDs/ledgers and centralized logs for full history.

## 10. Parallelism, Completions, and Indexed Jobs: Multiple Pods Are Not Always a Bug

### 10.1. Distinguishing `parallelism` and `completions`

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-shards
  namespace: batch
spec:
  completions: 12
  parallelism: 3
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.invalid/worker:1.0
          command: ["/app/process-shard"]
~~~

This is an explanatory sample—do not apply with the placeholder image. The Job targets **12 successful completions** with up to roughly **3 active Pods concurrently** per Job controller rules, though transient overlap or retries can vary total process starts. If the app does not coordinate work partitioning, all 12 Pods may **execute the exact same work 12 times**.

### 10.2. NonIndexed Jobs Require a Safe Work Queue

In a NonIndexed Job, Pods receive no unique business shard ID just because `completions=12`. A common pattern:

~~~text
Queue: tasks A, B, C, D, ...
Worker Pod:
  claim one task via transaction/lease
  process idempotently
  commit result and mark completed
  release/retry upon lease timeout
~~~

Never let three workers read the queue head **without atomic claims**. Use database transactions, queue visibility/leases, distributed locks, and idempotency keys, designed for crash recovery.

### 10.3. Indexed Jobs

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-shards
  namespace: batch
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: shard
          image: registry.example.invalid/worker:1.0
          command: ["/app/process-index"]
~~~

With Indexed Jobs, Pods receive a controller-assigned **completion index**, typically exposed via annotation/hostname and the `JOB_COMPLETION_INDEX` environment variable per implementation/version, letting apps map `index → work partition`. `status.completedIndexes` (and `failedIndexes` where supported) tracks which shards finished.

**Having an index does not guarantee that index's code runs only once.** A Pod for index 2 can retry or briefly overlap with another attempt. External writes must still key off `(job_run_id, completion_index, business_item_id)` to deduplicate.

### 10.4. `backoffLimitPerIndex` and `maxFailedIndexes`

Versions supporting Indexed Jobs may allow **per-index retry caps** via `backoffLimitPerIndex` and cap total failed indexes before failing the Job via `maxFailedIndexes`. This helps prevent one bad input shard from failing every healthy partition.

Do not set these fields on unsupported clusters; verify API discovery/version, feature maturity, and status semantics. Never use per-index retries as a substitute for validating business inputs and keeping a durable ledger.

### 10.5. `Job Complete` vs. Business Commit

The Job controller evaluates **Pod exit/success** and completion counts; it does not count database rows or email receipts. If a worker processes 100 records, silently skips 30 errors, and exits 0, the Job still marks `Complete` despite failing business SLAs.

Application design needs:

- Clear success contracts: "100/100 records processed and verified" vs. "enqueued".
- Nonzero exit codes / error metrics whenever the contract is violated.
- A business progress/commit ledger tracking committed work.
- Reconciliation for partial failures, dead-letter queues, and retries.
- Alerts tied to business success, not solely `Job Complete`.

## 11. Duplicate Runs: At Least Three Distinct Patterns

### 11.1. Duplicate CronJob Schedules

Two Job objects created close together can come from distinct schedule ticks (e.g., 10:00 and 10:05), controller catch-up, DST transitions, or manual runs. When seeing two Jobs:

1. Check `metadata.creationTimestamp`, `ownerReferences`, and generated names.
2. Check scheduled timestamp annotations if present on your version.
3. Check `spec.schedule`/`timeZone`, `lastScheduleTime`, and `startingDeadlineSeconds`.
4. Check whether someone/something triggered a manual Job or a second CronJob targets the same data.
5. Check Jobs spawned by GitOps/Helm hooks or external workflow automation.

Two distinct Jobs **are not automatically duplicates** if they represent two separate business periods. Conversely, a single Job can contain multiple attempts.

### 11.2. Duplicate Pod Attempts Within One Job

Example:

~~~text
Job run_id: R
  Pod A: calls email API → API returns 200 → Pod loses its node before exiting 0.
  Job controller: never observes Pod A's success.
  Pod B: retries the same work item → sends email a second time.
~~~

`backoffLimit: 0` cuts down failure retries, yet **cannot promise exactly-once side effects across all reconciliation and termination edge cases**. Once an external operation commits, Kubernetes shares no distributed transaction with that API.

### 11.3. Duplicate Side Effects Inside a Single Process

Even a single Pod can call an external API twice after a timeout:

~~~text
Client sends POST /send-email; server completes action.
ACK times out before reaching client.
Client retries POST.
Two emails are sent if the API lacks idempotency support.
~~~

Here Kubernetes CronJob/Job **never created an extra Pod**. Counting Jobs or Pods will never catch this; application-level idempotency keys and operation-status reconciliation are mandatory.

### 11.4. Distinction Table

| Duplicate Type | Clues | Root Solution |
|---|---|---|
| Two CronJob Jobs for same period | Two Job objects/owners/timestamps | Schedule/catch-up/ownership rules, period deduplication |
| Two Pods running same Job item | Multiple Pod attempts / process starts | Job idempotency + atomic claim/lease |
| One Pod calling external API twice | One Pod, multiple HTTP requests | API idempotency keys + safe retry semantics |
| Two distinct CronJobs doing same task | Different CronJob owners, same external target | Single scheduler ownership or distributed coordination |
| Operator re-running manually | Manual creator/Job name with same business key | Runbook approvals, idempotency ledger, auditing |

## 12. Designing Idempotency and Locking Against Duplicate Side Effects

### 12.1. Define the Business Key Before Execution

Keys should model the **business unit of work**:

~~~text
invoice_key = (customer_id, billing_month)
daily_report_key = (report_name, business_date, tenant_id)
email_key = (notification_type, event_id, recipient_id)
shard_key = (run_id, completion_index, record_id)
~~~

`job.metadata.uid` only identifies one Kubernetes Job object; retrying the same business unit with a new Job yields a different UID and **fails to deduplicate**. `pod.uid` changes on every attempt too. Use a stable **business operation ID** consistent across retries and overlapping schedules, properly scoped by namespace/tenant.

### 12.2. Atomic Claims and Unique Constraints

Conceptual SQL example:

~~~sql
CREATE TABLE job_operations (
    operation_key VARCHAR(200) PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    lease_owner VARCHAR(200),
    lease_expires_at TIMESTAMP,
    completed_at TIMESTAMP
);
~~~

Before acting, a worker executes an **atomic insert/compare-and-set** or transaction claim against the database so at most one active owner holds a key; if the key is already `completed`, the worker performs a no-op or reads the stored result. This schema is purely illustrative and **insufficient alone** for production locking/lease/transaction semantics—you also need proper transaction isolation, lease renewal, error handling, and owner fencing.

### 12.3. Distributed Leases Do Not Prove Single External Execution

If worker A holds a lease and stalls or hits a network partition, its lease may expire; worker B acquires the lease and processes the item. If A wakes up and still writes to the database or email API, both workers modify external state. Add **fencing tokens or version checks at the destination resource** wherever possible alongside external idempotency.

~~~text
Lease generation 17 → worker A
Lease generation 18 → worker B
Downstream write:
  accept only the latest generation or an uncompleted operation_key
~~~

A lease merely **authorizes work over a time window**; it does not roll back committed external effects. Never rely on a lock file inside a Pod's ephemeral filesystem to coordinate across Pods or nodes.

### 12.4. Transactional Outbox and External API Idempotency Keys

With databases and message brokers, the transactional outbox pattern commits business updates and an outbox event in one DB transaction, then a relay publishes messages. Consumers should still be idempotent because brokers/relays can redeliver. For payment/email providers supporting **idempotency keys**, send the same stable key across every retry and query operation status on timeouts rather than inventing a new key.

If a provider **lacks idempotency support**, establish reconciliation/compensation procedures and assess risk; Kubernetes cannot turn a non-idempotent external API into an exactly-once system.

### 12.5. Checkpointing and True Progress

A Job processing 10,000 items should log more than `started` and `finished`. Record progress by business units, committed checkpoints, and timestamps/latency:

~~~json
{"event":"batch_started","run_id":"demo-r1","period":"2026-11-29","attempt":1}
{"event":"batch_progress","run_id":"demo-r1","processed":250,"failed":0}
{"event":"batch_completed","run_id":"demo-r1","processed":1000,"failed":0}
~~~

This is synthetic data with no PII. Checkpoints must reflect **actual commits**, not just items read in memory; if the process crashes after writing a checkpoint yet before external commit, resuming can skip data. Order commits, outbox/inbox tables, and deduplication ledgers around real failure modes.

## 13. History, TTL, and "No Jobs Left to Debug"

### 13.1. `successfulJobsHistoryLimit` / `failedJobsHistoryLimit`

~~~yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
~~~

CronJobs retain a bounded count of finished or failed Job objects for inspection. These **CronJob history** limits commonly default to 3 successful / 1 failed if unset; setting `0` triggers cleanup almost immediately once the controller observes terminal status (not guaranteed to the millisecond).

**Note:** they do not cap concurrent **active Jobs**. If a Job hangs `Running` forever, history limits will never terminate it—even with `successfulJobsHistoryLimit: 0`.

### 13.2. `ttlSecondsAfterFinished` on Jobs

~~~yaml
spec:
  ttlSecondsAfterFinished: 3600
~~~

The TTL-after-finished controller deletes a Job once the specified seconds elapse after it becomes `Complete` or `Failed`, garbage-collecting dependent Pods. This does not replace `activeDeadlineSeconds`: a Job stuck `Running` never enters the TTL countdown.

Because both TTL and CronJob history prune finished Jobs/Pods, **running `kubectl get jobs` today cannot prove a Job never ran yesterday**. Retain centralized logs, metrics, audit records, and execution ledgers independently.

### 13.3. Avoid Retaining All Job/Pod Objects Forever for Debugging

Leaving every historical Job/Pod in etcd indefinitely inflates API object counts, hits `ResourceQuota` limits like `count/jobs.batch` or `pods` (per active/terminal semantics), slows API list calls, and raises operational overhead. Instead of unbounded retention:

- Ship logs tagged with run ID and scheduled instant to centralized storage.
- Export metrics for successes, failures, durations, and missed runs.
- Keep a business execution ledger decoupled from Pod lifecycles.
- Retain Job objects briefly for near-term debugging per retention policy.
- Clean up Jobs/PVCs via owners without deleting critical business data.

### 13.4. Updating a CronJob Does Not Modify Already-Spawned Jobs

Updating `CronJob.spec.jobTemplate` affects only Jobs **created afterward**, leaving existing Jobs/Pods untouched. When debugging a 02:00 failure after the team patched the CronJob at 03:00, read the **YAML of the old Job and Pod**, not today's CronJob, to verify what image/env/config ran at 02:00.

Job Pod templates contain many immutable fields; changing image/command on a running Job usually calls for a **new Job or controlled recreation**, never casual patching of a production Job with side effects.

### 13.5. Evidence Checklist for a Missed Schedule

Collect:

~~~text
CronJob UID + schedule/timeZone/suspend:
Expected scheduled instant:
Controller events or lastScheduleTime:
Job ownerReferences + creationTimestamp:
Scheduled timestamp annotation (if supported):
Job UID, conditions, Pod UIDs:
Application run_id/business_period:
Central logs/metrics/audit retention:
~~~

If CronJob history limit is `0` and log shipping lagged, evidence may be insufficient to tell whether a tick executed. **State uncertainty explicitly** instead of assuming a missing Job object means it never ran.

## 14. Observability and Alerting: From Schedule to Business Success

### 14.1. Signals to Separate by Layer

| Layer | Signal | Question |
| --- | --- | --- |
| CronJob | Last scheduled timestamp, next expected schedule (computed by monitoring) | Was a schedule missed or delayed? |
| CronJob | Suspended / active Jobs / concurrency policy | Was it paused or blocked by an active Job? |
| Job | Active/succeeded/failed Pods and conditions | Were all completions met? |
| Job | Job duration, elapsed time since start | Is a task hung? |
| Job | Retry/backoff count, failure reasons | Transient or permanent failures? |
| Pod | Pending/FailedScheduling/Waiting/ImagePullBackOff | Created by controller yet blocked before start? |
| Pod | OOMKilled/exit code/restart count | Why did the process fail? |
| Dependency | HTTP errors/timeouts/429s, queue age, DB locks | Is the task blocked externally? |
| Business | Processed counts, unique operation keys, period completeness | Was the right data processed once? |
| Cleanup | Retained old Jobs/Pods, TTL behavior | Are API objects piling up or logs vanishing? |

Job/CronJob metrics may come from `kube-state-metrics`, exporters, controller metrics, or provider stacks; **Kubernetes does not install Prometheus/Alertmanager or dashboards by default**. Exact metric/label names vary by tool and version—never treat examples here as mandatory schemas.

### 14.2. Daily CronJobs Need Different Alerts Than Every-Minute Jobs

~~~text
Daily CronJob at 02:00 UTC:
  Alert if no business run_id exists for today by 02:20,
  accounting for schedule, deadlines, and expected completion SLO.

Every-5-minutes CronJob:
  Alert if >3 schedule periods pass without expected output,
  combined with active job age, error rate, and dependency health.
~~~

These are **example alert policies**, not Kubernetes defaults. In timezones with DST, anchor alerts to scheduled UTC instants plus business period IDs to avoid false pages or blind spots on clock-change days.

### 14.3. "Job Success" Stats Do Not Replace Business Metrics

`Job Complete` only confirms Kubernetes completion rules passed. The app might have skipped 10% of rows, sent duplicate alerts, or exited 0 mid-way. Track:

- `batch_run_started_total` / `batch_run_completed_total` per internal metrics standards.
- `batch_records_processed_total`, `batch_records_failed_total`, `batch_duplicate_prevented_total`.
- Duration histograms with bounded-cardinality labels.
- Unique business period markers and ledger states.
- Dashboards linking scheduled instants → Jobs/Pods → business completions.

Avoid using unbounded `job_uid` or `pod_uid` labels across all time series if your metrics backend charges or strains on high cardinality. Keep fine-grained IDs in logs/traces/ledgers, and use stable dimensions (`service`, `namespace`, `job_template`, `result`) in metrics.

### 14.4. Logs and Events Have Independent Lifecycles

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Node-local container logs disappear after Pod/Job cleanup, and Kubernetes Events expire on their own short retention. Production batch workflows need **centralized logs, task result manifests, and business ledgers** aligned with audit and compliance needs.

### 14.5. Alerting Must Detect "Did Not Run"

Alerts watching only failure counters **cannot catch a CronJob that never created a Job**: no Job means no Job failure event. Monitor **expected schedule vs. actual schedule** alongside business period deadlines. Likewise, a hung `Running` Job emits no failure event; add duration and progress-heartbeat alerts.

## 15. Permissions, Quotas, and Security When Troubleshooting Jobs/CronJobs

### 15.1. Typical Read Permissions

To diagnose batch failures, an identity typically needs `get/list/watch` on `cronjobs.batch`, `jobs.batch`, `pods`, `events`, and `get` on `pods/log` within the namespace. **Reading logs is a separate permission** that can expose sensitive data/credentials; do not grant it to everyone who can check Job status.

~~~yaml
# Illustrative Role for a lab namespace only; no RoleBinding included.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: batch-troubleshooting-reader
  namespace: job-cron-troubleshoot-lab
rules:
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

A Role grants nothing until bound by a RoleBinding. Some Kubernetes versions/clients also use `events.events.k8s.io`, so check permissions and API groups if Events appear empty.

### 15.2. Never Grant Deploy/Exec Permissions Just to Read Logs

Permission to `create jobs` or `patch cronjobs` lets a user trigger side-effecting scripts. `pods/exec` grants shell/command access inside containers with access to mounted credentials. Separate **reader, operator, release controller, and break-glass** roles, auditing log access by tenant boundaries.

### 15.3. ResourceQuota Can Block Pod Creation While Allowing Job Objects

Namespaces may cap `requests.cpu`, `pods`, `count/jobs.batch`, or `requests.storage`. A Job API object can be accepted while Pod creation fails at admission. With `count/jobs.batch`, Job creation itself fails before the Job controller even runs.

~~~text
ResourceQuota count/jobs.batch exhausted:
  CronJob fails immediately creating the Job API object.

ResourceQuota requests.cpu or pods exhausted:
  Job object exists;
  Job controller tries creating Pod → Forbidden / FailedCreate.

Nodes out of CPU after Pod is created:
  Pod exists → Pending / FailedScheduling.
~~~

**These are three distinct stages**—never confuse quota errors with scheduling or cron scheduling failures.

### 15.4. NetworkPolicies and Secrets Can Make Processes "Hang"

A `Running` Job Pod failing to connect to a database/queue can be blocked by NetworkPolicies, DNS, Service/EndpointSlices, mTLS, cloud IAM, or bad app credentials. Check app logs/metrics and run **authorized, scoped** network checks rather than disabling all egress policies.

`CreateContainerConfigError` due to a missing Secret/ConfigMap occurs before process launch. An app running yet getting 403 from cloud object storage usually points to **cloud IAM**, not Kubernetes RBAC.

### 15.5. Never Run CronJobs Under Overprivileged ServiceAccounts

A CronJob script can be exploited or process untrusted inputs. If it does not call the Kubernetes API, set `automountServiceAccountToken: false` with a dedicated ServiceAccount. If API access is required, bind least-privilege RBAC with proper token projection; **never use a `cluster-admin` token** to access databases or object stores. Review cloud IAM bindings and Secret management separately.

## 16. Safe Lab: Suspended CronJob, Manual Job, One Success, and One Failure

**Objective:** distinguish a CronJob creating no Jobs due to `suspend: true` from a manually triggered Job; observe a `Complete` Job, a `Failed` Job caused by nonzero exit with `backoffLimit: 0`, Pod attempts, and cleanup. No payment/email simulation, no Secrets, no log flooding, no node stress, and no cluster-wide permissions needed.

### 16.1. Lab Prerequisites

- Run **only in an approved test cluster**, never in namespaces holding other teams' workloads.
- Permissions to create namespaces, ServiceAccounts, CronJobs, Jobs, and read logs/Events in the lab namespace.
- BusyBox image permitted or mirrored internally, with minimal CPU/memory available on nodes.
- If the cluster enforces PSS `Restricted`, the Pod template includes standard Linux security fields; adjust if organizational policies require extras.
- Ensure `job-cron-troubleshoot-lab` does not already belong to someone else. If it exists, **never apply/delete there**—choose a new namespace name and update all references.
- The lab needs zero internet access from containers, databases, queues, cloud APIs, or Kubernetes API tokens.

Preflight:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace job-cron-troubleshoot-lab
kubectl get nodes
~~~

`get namespace` returning `NotFound` beforehand is expected. If you lack namespace creation rights, ask platform owners for a dedicated test namespace rather than using shared admin tokens or altering RBAC.

### 16.2. Create an Isolated Namespace and Low-Privilege ServiceAccount

~~~bash
kubectl create namespace job-cron-troubleshoot-lab

# Run only on a lab namespace you created and where cluster policy permits.
kubectl label namespace job-cron-troubleshoot-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n job-cron-troubleshoot-lab create serviceaccount batch-runner
kubectl -n job-cron-troubleshoot-lab get serviceaccount batch-runner
~~~

The lab creates **no RoleBinding/ClusterRoleBinding** for `batch-runner`; Pods set `automountServiceAccountToken: false` since they only emit harmless logs. In clusters with cluster-wide default grants, lacking a lab RoleBinding **does not prove the ServiceAccount has zero effective permissions**, though it makes zero Kubernetes API calls.

### 16.3. Safe CronJob Suspended by Default

Save `cronjob-suspended.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: safe-scheduled-demo
  namespace: job-cron-troubleshoot-lab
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
      completions: 1
      parallelism: 1
      backoffLimit: 0
      activeDeadlineSeconds: 120
      ttlSecondsAfterFinished: 1800
      template:
        spec:
          restartPolicy: Never
          serviceAccountName: batch-runner
          automountServiceAccountToken: false
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            seccompProfile:
              type: RuntimeDefault
          containers:
            - name: demo
              image: docker.io/library/busybox:1.36
              imagePullPolicy: IfNotPresent
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo '{"event":"demo_started","run":"safe-manual-job"}'
                  i=1
                  while [ "$i" -le 3 ]; do
                    echo "{\"event\":\"demo_progress\",\"step\":$i}"
                    i=$((i+1))
                    sleep 2
                  done
                  echo '{"event":"demo_completed","status":"ok"}'
                  exit 0
              resources:
                requests:
                  cpu: 10m
                  memory: 16Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
              securityContext:
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities:
                  drop: ["ALL"]
~~~

Safety bounds explained:

- `suspend: true`: CronJob does not spawn scheduled Jobs; **this is the default lab state**.
- `schedule: "*/5 * * * *"` is illustrative; no need to wait 5 minutes for the lab.
- `concurrencyPolicy: Forbid` governs Jobs spawned by the CronJob scheduler; **not manual Jobs**.
- `backoffLimit: 0` avoids repeating attempts on normal Pod failures, keeping tests bounded.
- `activeDeadlineSeconds: 120` caps Job active duration per controller semantics.
- `ttlSecondsAfterFinished: 1800` retains logs/status long enough for observation; production requires dedicated retention.
- The container prints only **five harmless JSON log events** then exits `0`; no network, DB, Secret, or volume writes and no infinite loops.

### 16.4. Dry-Run and Create the CronJob

~~~bash
kubectl apply --dry-run=server -f cronjob-suspended.yaml
kubectl apply -f cronjob-suspended.yaml

kubectl -n job-cron-troubleshoot-lab get cronjobs
kubectl -n job-cron-troubleshoot-lab describe cronjob safe-scheduled-demo
kubectl -n job-cron-troubleshoot-lab get jobs
~~~

Expect the CronJob to exist with `SUSPEND=true`; **no automatic Jobs** appear while suspended. If unrelated Jobs exist in a shared namespace, do not touch them. If an unexpected Job appears, check creator/`ownerReferences` and CronJob status before assuming `suspend` failed.

### 16.5. Manually Create a Job from the CronJob Template

~~~bash
kubectl -n job-cron-troubleshoot-lab create job manual-success \
  --from=cronjob/safe-scheduled-demo

kubectl -n job-cron-troubleshoot-lab get jobs,pods -o wide
kubectl -n job-cron-troubleshoot-lab wait \
  --for=condition=complete job/manual-success --timeout=180s
kubectl -n job-cron-troubleshoot-lab describe job manual-success
kubectl -n job-cron-troubleshoot-lab logs job/manual-success \
  --timestamps=true --tail=50
~~~

**Key distinction:** `kubectl create job --from=cronjob/...` **copies the Job template to create an independent manual Job**. It runs **even while the CronJob stays suspended**, because `suspend` only stops the **CronJob controller from scheduling new Jobs**, not an operator holding RBAC `create jobs`. This run is not an automated tick and should not be used to test `concurrencyPolicy: Forbid`.

Expect the Job to reach `Complete`, Pod `Succeeded`, exit code `0`, and logs containing `demo_started`/`demo_progress`/`demo_completed`. If no Pod appears, read Job Events; if the Pod stays Pending, check scheduler/image events; if `wait` times out, do not immediately recreate the Job—diagnose the proper layer.

### 16.6. Read Pod UID, Container Status, and Logs

~~~bash
kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-success -o wide

kubectl -n job-cron-troubleshoot-lab get job manual-success \
  -o jsonpath='{.status.succeeded}{"\n"}{.status.conditions}{"\n"}'

kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-success \
  -o jsonpath='{range .items[*]}{.metadata.name}{" => "}{.status.phase}{"\n"}{end}'
~~~

If that label selector returns no Pods on an older cluster, inspect `Job.spec.selector` and live labels rather than hand-labeling Pods.

### 16.7. Controlled Failing Job to Observe `backoffLimit`

Save `job-failure-demo.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: manual-failure
  namespace: job-cron-troubleshoot-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 1800
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: batch-runner
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: docker.io/library/busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo '{"event":"expected_demo_failure","reason":"test_exit_nonzero"}'
              exit 7
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Run only inside the lab namespace:

~~~bash
kubectl apply --dry-run=server -f job-failure-demo.yaml
kubectl apply -f job-failure-demo.yaml
kubectl -n job-cron-troubleshoot-lab get job manual-failure -w
~~~

Once the Job enters `Failed`, exit watch with Ctrl+C and inspect:

~~~bash
kubectl -n job-cron-troubleshoot-lab describe job manual-failure
kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-failure -o wide
kubectl -n job-cron-troubleshoot-lab logs job/manual-failure \
  --timestamps=true --tail=50
~~~

Expect the Job to become `Failed` after the Pod process exits `7`, with `backoffLimit: 0` preventing further normal retries. If cluster policies or runtime block Pod startup, it may fail differently; inspect Events and status rather than forcing sample expectations.

**This is an intentional failure with zero side effects**: the script makes no external API calls, network calls, or data writes. Never test "intentional failures" against production email/payment/database systems.

### 16.8. Compare Against the Still-Suspended CronJob

~~~bash
kubectl -n job-cron-troubleshoot-lab get cronjob safe-scheduled-demo \
  -o jsonpath='{.spec.suspend}{"\n"}{.status.lastScheduleTime}{"\n"}'
kubectl -n job-cron-troubleshoot-lab get jobs \
  --sort-by=.metadata.creationTimestamp
~~~

`manual-success` and `manual-failure` are **manual Jobs in the namespace**; they are not evidence the CronJob scheduled anything on its own. To validate real automated scheduling, platform teams can run an unsuspended CronJob test in an **isolated cluster**; enabling live cron scheduling is unnecessary for this core lab.

### 16.9. Controlled Cleanup

~~~bash
kubectl -n job-cron-troubleshoot-lab get cronjobs,jobs,pods,serviceaccounts
kubectl delete namespace job-cron-troubleshoot-lab
~~~

**Only delete the namespace if you own it and it contains no data or resources belonging to others.** This lab creates no PVCs or external API calls. Deleting the namespace drops local Pod logs, while centralized backends retain logs per policy. **Never delete production Jobs to "reset" things before checking side effects and capturing evidence.**

## 17. Consolidated Symptom-Based Troubleshooting Table

Never start by changing `backoffLimit` or `concurrencyPolicy` before locating the failing layer. This table is a triage starting map, not a substitute for Events, logs, and runtime metrics.

| Symptom | Possible Cause | Check / Next Step |
| --- | --- | --- |
| Scheduled time passed, no Job | CronJob `suspend: true` | `get cronjob -o yaml`, owner changes/audit |
| CronJob misses expected business hour | Wrong `schedule` or `timeZone`; DST | Cron expression, UTC instants, IANA timezone |
| CronJob misses runs during outage | `startingDeadlineSeconds` too short, controller unavailable | Last schedule, Events, deadline window, controller health |
| Many missed schedules, controller warns too many | Long reconcile gap or suspension | Logs/Events, `startingDeadlineSeconds`, backlog reconciliation |
| `Forbid` skips subsequent ticks | Prior Job still `active` | Job duration, Pod progress, deadlines, dependencies |
| `Replace` aborts prior task mid-way | Previous Job terminated to replace | Job/Pod create/delete timestamps, external commit ledger |
| CronJob `Active` stays >0 after Pod looks done | Sidecar, Job conditions, controller lag | `containerStatuses` for all containers, Job status |
| CronJob fails creating Job due to quota | `count/jobs.batch` hit hard limit | CronJob Events, ResourceQuota used/hard |
| Job object exists without Pods | Job `suspend: true`, `parallelism: 0` | Job spec, conditions, Events |
| Job object exists, Pod `FailedCreate` | ResourceQuota/PSA/LimitRange/webhook | `describe job`, namespace policies |
| Job object exists, SA not found | Wrong or deleted ServiceAccount | Job Pod template `serviceAccountName` |
| Pod `Pending`, `Insufficient cpu` | Nodes lack allocatable CPU per requests | Pod Events, requests vs. node capacity |
| Pod `Pending`, unbound PVC | StorageClass/CSI/provisioning | PVC Events, `volumeBindingMode`/topology |
| `ImagePullBackOff` | Registry auth, image digest/tag, network/policy | Pod Events, `imagePullSecrets`/registry |
| `CreateContainerConfigError` | Missing Secret/ConfigMap or invalid env | Pod spec references, Events |
| Container `CrashLoopBackOff` | Entrypoint nonzero exit, `restartPolicy: OnFailure` | `--previous`, restart count, exit code |
| Many failed Pods despite `parallelism: 1` | Job retries/eviction/reconciliation | `backoffLimit`, Pod UIDs/`ownerReferences` |
| Job `Failed`, spawns no more Pods | Backoff exhausted, deadline, or `podFailurePolicy` | Job conditions, `describe job` |
| Pod stays `Running` indefinitely | Waiting on I/O/lock/queue, or `sleep`/server main process | Logs, heartbeats, threads/traces, external dependencies |
| App logged success yet Job not Complete | Process alive, sidecar running, more completions needed | `containerStatuses` and Job conditions |
| Job `Complete` yet missing output | App exited 0 prematurely or only enqueued uncompleted work | Business ledger/checkpoints/record counts |
| Job `Complete` yet double side effects | Pod or HTTP client retries; duplicate schedules | Business operation keys, external API request IDs |
| Two Jobs close together | Different ticks, catch-up, manual Job, two CronJobs | Owners, create/scheduled instants, audit |
| Job exists while CronJob `suspend: true` | Manual `kubectl create job --from` or another producer | Job `ownerReferences`/audit creator |
| Job `Failed` with `DeadlineExceeded` | Job `activeDeadlineSeconds` | Runtime/timeouts/dependencies, app cancellation |
| Backoff exhausted on permanent input error | No separation of retryable vs. permanent errors | App error classification, `podFailurePolicy` |
| Job runs multiple Pods matching `parallelism` | Parallel or Indexed workload | `completions`/`parallelism`/`completionMode` |
| Indexed Job index re-runs | Retry/replacement or overlapping attempt | `completedIndexes`/`failedIndexes`, index ledger |
| Cannot find old Job/Pod | TTL/history cleanup, Pod GC | Central logs, metrics, audit, business run ledger |
| Job `OOMKilled` on large dataset | Memory limit or node pressure | Container state, memory metrics, input size bounds |
| Job slow from CPU throttling | CPU limit too tight | CPU throttling, SLOs, resource requests/limits |
| Job Pod created yet cannot reach DB | Egress NetworkPolicy, DNS, credentials, DB lock | App logs/metrics, network/service/IAM |
| CronJob runs twice on DST day | Clock transition vs. period semantics | Scheduled UTC instants, business date keys |
| `kubectl logs job/...` misses attempts | Selects single Pod subset, Pod cleanup | List all Pods via owner/selector, central logs |
| Deployment/HPA used instead of a Job | Process exits 0 and Deployment restarts it | Workload kind/`restartPolicy`; use Job for batch |
| Too many lingering Jobs | Unsuitable TTL/history or hung active Jobs | Conditions, cleanup policies, age alerts |

### 17.1. "Does the Object Exist?" Decision Tree

~~~text
Does CronJob object exist?
  No → RBAC/manifest/namespace/object deleted.
  Yes
  ├─ Does Job object exist for that schedule period?
  │   No → CronJob scheduling/suspend/deadline/concurrency,
  │        or Job object quota/admission.
  └─ Yes
      ├─ Does Pod object exist?
      │   No → Job suspend/parallelism/backoff/FailedCreate.
      └─ Yes
          ├─ Did Pod schedule and start container?
          │   No → scheduler/image/volume/SA/runtime.
          └─ Yes
              ├─ Did process exit?
              │   No → script/dependency/timeouts/cancellation.
              └─ Yes
                  ├─ Exit 0 + completions met?
                  │   No → retries/Job conditions/completions.
                  └─ Yes → verify business commit/deduplication.
~~~

At every branch, confirm context/namespace/time window; never rely solely on an old Pod name since Pod UIDs change across retries and cleanup.

### 17.2. Command Patterns to Preserve Evidence

~~~bash
# Read-only with bounded output.
kubectl -n <NAMESPACE> get cronjob <CRONJOB> -o yaml
kubectl -n <NAMESPACE> get job <JOB> -o yaml
kubectl -n <NAMESPACE> describe job <JOB>
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe resourcequota
~~~

During extended outages or high resource churn, API Events may expire. Rely on central logs, audit logs, controller metrics, or the owner's application ledger. Never run mutating commands in production solely to regenerate fresh Events.

## 18. Six Real-World Cases Separating Kubernetes Status from Business Outcomes

### 18.1. Case 1 — CronJob Does Not Backfill After Long Suspension

**Context:** CronJob `billing-sweep` runs every minute and was suspended during extended maintenance. Upon unsuspending, operators see no burst of hundreds of catch-up Jobs; the controller warns of missed schedules.

**Explanation:** The CronJob controller is not a durable business queue; missed-schedule accounting has caps/windows, and `startingDeadlineSeconds` filters stale ticks. Unsuspending does not promise to replay every skipped minute.

**Remediation:**

1. Query the business ledger to find unprocessed business periods rather than counting Jobs.
2. Confirm backfill/replay deadlines, approvals, and data sources.
3. Launch backfill Jobs keyed by **business period idempotency key** with bounded rate and concurrency.
4. Configure CronJob policies intentionally for skipping vs. catching up post-maintenance.
5. Alert on growing business period backlogs, not just `lastScheduleTime`.

**Lesson:** missed schedules are an **orchestration scheduling** concern; data recovery is a **business workflow**.

### 18.2. Case 2 — `Forbid` Skips Every Subsequent Run

**Context:** `report-generation` runs every 10 minutes with `concurrencyPolicy: Forbid`. One run blocks on a DB lock for hours, preventing all later ticks from spawning Jobs.

**Explanation:** `Forbid` properly prevents CronJob overlap, yet cannot detect hung Jobs. Switching to `Allow` would spawn piles of Jobs competing on the same DB lock and multiplying side effects.

**Remediation:** instrument progress heartbeats/DB lock waits, add client + overall timeouts, set a calibrated `activeDeadlineSeconds`, alert on active Job age, and reconcile backlogs via a ledger. Once DB locks clear, retry strictly under idempotency rules.

**Lesson:** concurrency policies cannot replace **timeouts and application liveness**.

### 18.3. Case 3 — Email Sent Twice Despite `Forbid` and `completions=1`

**Context:** Daily CronJob with `Forbid` and Job `completions=1, parallelism=1`. The Pod sends an email cleanly, then loses its node before recording exit `0`; the Job retries.

**Explanation:** `Forbid` governs CronJob tick overlap, not **replacement Pod attempts** within a Job. The external provider already executed the send.

**Solution:** key notifications by `event_id + recipient`, pass provider idempotency keys where supported, persist a durable ledger alongside send transactions/compensation, and check provider state before retrying after uncertain responses. Never use Pod UID as an idempotency key since it changes.

**Lesson:** **exactly-once side effects** require application architecture, not Job controller flags.

### 18.4. Case 4 — Job Created Yet No Pods Spawned Due to Quota

**Context:** CronJob spawns a Job cleanly; UI shows `Active=0`. Namespace `ResourceQuota` is full on `pods` and `requests.cpu`. Job Events report `FailedCreate: exceeded quota`.

**Analysis:** CronJob scheduling worked, the Job controller requested a Pod, and the **API server rejected the Pod**. Neither the cron expression nor the scheduler is at fault. Spawning more CronJobs or retries only adds API traffic.

**Remediation:** sum per-Pod requests (including sidecars/init/overhead), concurrent Jobs, quota used/hard, limits, and scheduler headroom. Clear unnecessary workloads, right-size requests, or raise quota via approved ownership; verify Pod creation and business completions afterward.

**Lesson:** **Job API accepted** is distinct from **Pod API accepted**.

### 18.5. Case 5 — Job Stays `Running` Forever After Script Logs "done"

**Context:** A batch Job app logs `processing_completed` and exits `0`, yet the Job never completes. A traditional sidecar keeps running forever to serve metrics.

**Investigation:** check `status.containerStatuses` across all regular containers and `initContainers`, Pod phase, Job `completions`, and sidecar injection policy. If a sidecar runs as an ordinary live container, the Pod stays non-terminal.

**Remediation:** update sidecar lifecycles to native sidecars on supporting versions or adjust trusted sidecar injection rules; never casually kill production Pods while flushing data. Validate the updated template in staging first.

**Lesson:** the main container logging "done" does not prove **the whole Pod terminated**.

### 18.6. Case 6 — Indexed Shards Re-Run When Controller Loses a Pod

**Context:** Job `completionMode: Indexed, completions=20, parallelism=5` runs sharded analytics. The Pod for index 7 loses its node after writing output to object storage; the Job launches a replacement attempt. Object storage ends up with two outputs because keys embedded the Pod UID.

**Explanation:** Indexed Jobs provide stable index assignment, **not exactly-once execution**. Pod UID changed, so the output path changed and created duplicate objects.

**Solution:** derive keys from `business_run_id + completion_index`, use conditional puts/transactions/fencing or atomic publishing, verify checksums, clean up staging artifacts, and mark an index complete only once external writes commit cleanly. Use per-index backoff policies where supported to bound retries.

**Lesson:** **work-unit identifiers** must remain stable across Pod replacements.

## 19. 12-Step Operational Runbook: Fix the Right Layer Without Duplicating Side Effects

### Step 1 — Confirm Context, Namespace, Owner, and Window

Record cluster context, namespace, CronJob/Job name/UID, schedule, timezone, business period ID, and incident timestamp in UTC. Confirm authorization to read logs/Events and troubleshoot. Never rely on a Job name that might collide across namespaces.

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get cronjobs,jobs,pods -o wide
~~~

### Step 2 — Freeze New Execution Triggers

If the incident risks duplicate payments/emails or data corruption, **do not trigger extra Jobs** before checking side effects. Coordinate scheduling controls with the owner—never arbitrarily suspend or delete production CronJobs without authorization. Align with business stakeholders as skipping a schedule can also carry business impact.

### Step 3 — Verify the CronJob Schedule Layer

Inspect `schedule`, `timeZone`, `suspend`, `startingDeadlineSeconds`, `concurrencyPolicy`, `lastScheduleTime`, and Events. Compute expected UTC instants for target runs. Separate scheduled Jobs (`ownerReferences`/scheduled timestamp) from manual runs.

### Step 4 — Trace CronJob → Job → Pod via UIDs and `ownerReferences`

Distinguish missing Job API objects, Jobs without Pods, and existing Pods. If Jobs spawned by the CronJob have already been pruned, consult central logs, audit logs, and business ledgers—never assume absence of a Kubernetes object means no execution occurred.

### Step 5 — Pick the Branch: Admission, Scheduler, or Runtime

~~~text
No Job → CronJob schedule/suspend/deadline/concurrency or Job creation quota.
Job exists, no Pod → Job spec/controller/admission/quotas.
Pod Pending → scheduler/CSI/affinity/taints.
Container not started → image/Secret/config/runtime.
Pod Running → script/health/dependencies/progress.
Pod Failed → exit code/retries/backoff/deadline.
Job Complete → verify external business outcome.
~~~

### Step 6 — Check Side Effects Before Retrying

Query operation IDs in DB/provider/message ledgers, commit statuses, external request IDs, response/timeout timestamps, and output artifacts. Ask: "Could the prior run have completed the business action before Kubernetes recorded failure?" If uncertain, **never re-run under a different key**.

### Step 7 — Classify Retryable vs. Permanent Errors

Transient network/rate-limit errors can retry with backoff; invalid input/schema/permissions generally call for fail-fast and manual review. Node faults may require rescheduling/replacement; OOMs from undersized footprints need memory profiling rather than extra retries. If using `podFailurePolicy`, verify version compatibility and review changes carefully.

### Step 8 — Fix at the Right Layer

| Layer | Appropriate Fix |
| --- | --- |
| CronJob | Fix schedule/timeZone, suspend policy, starting deadline, missed backlog handling |
| CronJob overlap | Pick suitable `concurrencyPolicy`, pair with business leases/idempotency |
| Job | Tune backoff/deadline/parallelism/completionMode, Pod template, lifecycle |
| Pod admission | Adjust ResourceQuota, LimitRange, PSA/webhooks/ServiceAccounts |
| Scheduler | Node pools, requests, affinity/taints, PVC topology |
| Kubelet/runtime | Image, mounts, permissions, OOM/evictions |
| Application | Exit codes, timeouts, error classification, shutdown/checkpointing |
| External operations | Stable idempotency keys, transactions/outbox/leases/fencing |

Never re-trigger production Jobs merely to test a CronJob schedule without evaluating side effects.

### Step 9 — Estimate Capacity and Cost When Adjusting Retries/Concurrency

Calculate peak footprint:

~~~text
Max concurrently active Jobs × parallel Pods per Job
  × effective requests/limits per Pod
  + sidecars/init/overhead
  + rollout/backfill overlap if any
~~~

For instance, 5 active Jobs at `parallelism=4` can run ~20 Pods concurrently, excluding transient replacements. At 250m CPU request each, that pool requires ~5 CPU of request budget alongside all other workloads. Check both `ResourceQuota` and node capacity. Raising `backoffLimit`/`parallelism` carelessly triggers retry storms and external rate-limit outages.

### Step 10 — Validate in Safe Staging/Lab

Use synthetic inputs, mock external providers, unique business run IDs, and integration tests covering crashes right after commit/ACK timeouts, deadlines, suspend/resume, and duplicate calls. Never test duplicate protection using live irreversible production transactions.

### Step 11 — Roll Out and Verify Both Kubernetes State and Business Results

Monitor CronJob scheduled instants, Jobs created, Pods ready/terminated, durations, backoffs, downstream errors, processed/failed counts, and completed business keys. During recovery, verify missed business periods were reconciled—not just that one new Job turned `Complete`.

### Step 12 — Close the Incident and Prevent Recurrence

Document which layer failed, UTC timeline, attempt counts, commit/duplicate/missing business outcomes, policy edits, quota/node side effects, alert/retention gaps, ownership, and follow-ups. Persist CronJob/Job changes into desired-state source control (GitOps/IaC) rather than leaving temporary live patches for reconciliation to revert.

### 19.1. Incident Report Template

~~~text
Incident: daily-settlement-missed-2026-11-29
Namespace/cluster: <redacted context>
CronJob UID: <recorded>
Expected period: 2026-11-28 (business calendar)
Expected scheduled UTC instant: <recorded>
Actual Job(s): <names / UIDs / create timestamps>
Pod attempts: <names / UIDs / exit codes>
CronJob policy: schedule, timeZone, suspend, startingDeadlineSeconds, concurrency
Job policy: backoffLimit, activeDeadlineSeconds, parallelism, completions
Observed symptom: <no Job / FailedCreate / Pending / hung / duplicate>
External state: <not started / partial / committed / uncertain>
Business idempotency key: <non-secret identifier>
Root cause: <layer + evidence>
Recovery action: <approved steps>
Verification: <Job status + business ledger>
Follow-up: <owner / SLO / alert / tests>
~~~

Keep bearer tokens and raw customer PII out of incident records. An "uncertain" external side-effect state must be investigated as an explicit risk—never force-classified as Failed or Complete from Kubernetes status alone.

## 20. Anti-Patterns That Make Batch Failures Harder to Fix

| Anti-Pattern | Why Dangerous | Replace With |
| --- | --- | --- |
| Treating `concurrencyPolicy: Forbid` as global exactly-once | Does not protect retries, manual Jobs, or other CronJobs | Business idempotency + locks/reconciliation |
| Very high `backoffLimit` "just to be safe" | Retry storms, duplicate external calls, wasted cost | Clear error classification, bounded retries/backoff |
| No `activeDeadlineSeconds` with unbounded I/O waits | Hung Jobs block `Forbid` schedules and pin resources | App timeouts + Job deadlines + progress alerts |
| Tiny `startingDeadlineSeconds` | Controller misses ticks between sweep intervals | Window aligned with SLO and cadence |
| Unsuspending CronJob right after long outage | Unexpected catch-up bursts or dropped periods | Planned business backfill, deadlines, idempotency |
| Using `Replace` on non-cancellable payments | Aborted/duplicate external commits | `Forbid`/queues + idempotent reconciliation |
| Using Pod UID as business idempotency key | Changes across retries | Stable operation/period/index key |
| Storing checkpoints in `emptyDir` | Lost on Pod/node failure | Durable ledger/DB/object store with atomic commits |
| Multiple workers in one Job scanning all records | Every worker re-processes everything | Atomic queue claims or Indexed partitioning |
| Main container exits while regular sidecar sleeps forever | Pod stays non-terminal; Job never completes | Native sidecars / proper lifecycle |
| Running `kubectl delete pod` on hung Jobs | Controller spawns replacement; side effects may repeat | Check dependencies/commits before controlled intervention |
| Deleting all Failed Jobs immediately | Erases exit codes, logs, and Events | Bounded TTL/history + central logs/metrics |
| Alerting only on Job failures | Missed CronJob ticks emit zero failure events | Expected vs. actual schedules + business deadlines |
| Raising quota when Pods are Pending scheduling | Quota does not add node capacity | Scheduler/node constraints/capacity review |
| Adding nodes when API rejected Pods for quota | New nodes do not raise namespace quota | Adjust `ResourceQuota`/requests with owner |
| Running the same schedule in both CI and Kubernetes | Two schedulers race on the same business period | Single schedule owner or distributed coordination |
| Enabling DEBUG payload dumps on Job errors | Leaks Secrets/PII and floods logs | Structured sanitized logs, trace IDs, bounded verbosity |
| Manual retries without approval/audit | Unexplained duplicates or data loss | Runbook approval, business keys, logs, idempotency |

## 21. Self-Check Questions

**1. Does a CronJob create Pods directly or create Jobs?**  
The CronJob controller creates **Jobs**; the Job controller manages Pod creation and completions.

**2. Does `completions=1` on a Job guarantee the script runs only once?**  
No. Pods/containers can retry, restart, or recreate, and side effects may commit before an attempt fails.

**3. Does CronJob `suspend: true` terminate already-running Jobs?**  
No. It stops the CronJob from scheduling new Jobs; existing Jobs follow their own lifecycle.

**4. How does `Job.spec.suspend: true` differ from `CronJob.spec.suspend: true`?**  
Job suspension stops managing/creating new Pods and can terminate active Pods; CronJob suspension pauses scheduled Job creation.

**5. How do `startingDeadlineSeconds` and `activeDeadlineSeconds` differ?**  
CronJob starting deadline caps **delay starting a Job from its schedule**; Job active deadline caps **how long the Job stays active**.

**6. Why can `startingDeadlineSeconds=2` cause missed schedules?**  
The controller sweeps schedules periodically (commonly around every 10 seconds); too narrow a window expires before evaluation.

**7. If an every-minute CronJob is suspended for hours, will unsuspending create every missed Job?**  
No. Missed schedules are bounded by controller caps/windows and policy settings.

**8. Does `30 2 * * *` always trigger once per UTC day?**  
Not when configured with a timezone observing DST; evaluate scheduled UTC instants and business period keys.

**9. Does `concurrencyPolicy: Forbid` block manual Jobs created from the CronJob template?**  
No. It applies only to Jobs managed by **that CronJob's scheduler**, not as a global lock.

**10. Does `Replace` guarantee the old Pod produces no more side effects before the new Job starts?**  
No. Termination grace periods and external commits allow overlap or partial side effects.

**11. Job object exists with no Pods: what do you inspect first?**  
Job spec `suspend/parallelism/backoff/conditions`, `describe job`, and `FailedCreate` Events/quota/admission.

**12. Does a Pod rejected by API quota emit `FailedScheduling`?**  
Not for the rejected request. The scheduler only sees persisted Pod objects.

**13. If Pods stay Pending with `Insufficient cpu`, will raising `ResourceQuota` unblock them?**  
No. Node capacity or scheduling placement constraints are the bottleneck.

**14. Is a Pod in `ImagePullBackOff` a non-exiting script bug?**  
No. The container has not started; inspect image, registry, pull credentials, and network.

**15. Can a Job with `parallelism=0` create zero Pods even before `activeDeadlineSeconds` expires?**  
Yes. Parallelism 0 caps active Pods at zero.

**16. Are Job Pods allowed to use `restartPolicy: Always`?**  
No. Job Pod templates must specify `Never` or `OnFailure`.

**17. With `OnFailure`, how can there be only one Pod yet multiple script executions?**  
Kubelet restarts the failing container inside the same Pod; check `restartCount` and `--previous`.

**18. With `Never`, how do retries normally manifest?**  
The Job controller spawns a new Pod after a failed Pod, each with its own UID, logs, and exit code.

**19. Does `backoffLimit: 0` make external operations exactly-once?**  
No. It limits Job retries, but does not prevent controller races, HTTP retries, manual runs, or prior partial commits.

**20. Why classify permanent vs. transient errors?**  
To avoid futile retries on bad inputs or missing permissions while bounding retries on transient infrastructure faults.

**21. Does `podFailurePolicy` replace application-level idempotency?**  
No. It governs how the Job handles Pod failures, not external commits.

**22. Does a `Running` Pod prove batch data processing is progressing normally?**  
No. The process may be blocked on DB locks, network calls, queues, or `sleep`; check heartbeats/progress metrics.

**23. App logged "done" yet Job stays Active: what do you check?**  
Process exit code, all containers and init sidecars, Pod phase, completions, and Job conditions.

**24. Does `Job Complete` guarantee database transactions committed cleanly?**  
No. Kubernetes tracks Pod exit/completion; verify business state independently.

**25. In an Indexed Job, is index 7 guaranteed to run only once?**  
No. The index provides stable partitioning, yet Pod attempts can retry or temporarily overlap.

**26. Does a NonIndexed Job with `completions=12, parallelism=3` split 12 items automatically across Pods?**  
No. Work partitioning or queue claiming must be implemented by the application.

**27. Why shouldn't Pod UID serve as a business idempotency key?**  
Pod UID changes on retries and replacements, whereas one business unit requires a stable key across attempts.

**28. Does an expired lease automatically stop the old owner from writing externally?**  
Not reliably. Enforce fencing/version checks and idempotency at the target resource.

**29. Does an API timeout after sending an email prove the email was not sent?**  
No. The ACK may have dropped after the provider processed the request; reconcile using the operation key.

**30. To catch a CronJob failing to create Jobs, is monitoring Job failure metrics enough?**  
No. Monitor expected vs. actual schedules and business period deadlines too.

**31. Does `successfulJobsHistoryLimit: 0` stop a hung Job?**  
No. History limits prune terminal Jobs, not active ones.

**32. Is `ttlSecondsAfterFinished` equivalent to `activeDeadlineSeconds`?**  
No. TTL deletes finished Jobs after completion/failure; active deadline caps active execution duration.

**33. Why might yesterday's Job no longer appear?**  
CronJob history limits, Job TTL, or garbage collection pruned the object; inspect central logs, metrics, and business ledgers.

**34. Does editing CronJob `jobTemplate` update existing spawned Jobs?**  
No. Existing Jobs keep their original specs; only newly spawned Jobs pick up the updated template.

**35. If a Job exists while CronJob has `suspend: true`, is the scheduler definitely buggy?**  
No. The Job may predate suspension or have been launched manually or by another tool.

**36. Can you safely run `kubectl create job --from=cronjob` to debug production payments?**  
Not without verifying side effects, idempotency, and approval; it triggers a live execution.

**37. If a Job hits `OOMKilled`, will raising `backoffLimit` fix it?**  
No. Inspect memory profiles, limits, input sizing, and resource policies; more retries risk storms.

**38. Why check `ResourceQuota` `count/jobs.batch` separately from `pods`?**  
Job count quota stops CronJobs from creating Jobs; Pod/resource quota lets Jobs exist while rejecting Pods.

**39. Why normalize all timelines to UTC?**  
To correlate schedules, object creation/termination, timezone/DST shifts, audit logs, and business deadlines consistently.

**40. What confirms a batch incident is truly closed?**  
Not merely `Job Complete`—verify affected business periods/items committed accurately without duplicates, alerts/safeguards are in place, and evidence is retained per policy.

## 22. Final Checklist and References

| Check | Expected Result |
| --- | --- |
| Right context/namespace | Never inspect or mutate the wrong cluster |
| Expected schedule / UTC instants | Clear expected tick and business period |
| `spec.timeZone` and DST | No reliance on implicit local clock |
| CronJob `spec.suspend` | Intentional pause/resume per owner |
| `startingDeadlineSeconds` | Sensible window avoiding surprise drops/catch-ups |
| `concurrencyPolicy` | Chosen for overlap safety, never mistaken for exactly-once |
| `lastScheduleTime` and Job owners | Separates scheduled vs. manual Jobs |
| Job `suspend`/`parallelism` | Explains missing Pods accurately |
| `backoffLimit` and `restartPolicy` | Clear retry/restart mechanics |
| `activeDeadlineSeconds` | Prevents infinitely hung Jobs |
| `completions`/`completionMode` | Safe business work partitioning |
| `podFailurePolicy` (if used) | Separates permanent vs. transient failures |
| Pod admission | Quota, LimitRange, PSA, webhooks, SA |
| Pod scheduling | Requests, nodes, affinity/taints, PVC topology |
| Runtime startup | Image, mounts, config, entrypoint |
| Process progress | Heartbeats, bounded I/O timeouts, logs |
| Sidecar lifecycle | Pod able to reach terminal phase |
| External side effects | Operation keys, deduplication, leases/fencing, outbox |
| API errors/timeouts | Reconciliation for uncertain commits |
| Manual retries | Approved, distinct run ID, zero duplicate side effects |
| Job history/TTL | Adequate retention and central logging |
| "Did not run" observability | Expected vs. actual schedules, not only failures |
| Business success | Processed counts, checkpoints, ledgers |
| Safe cleanup | No casual deletion of production Jobs/Pods/PVCs |
| Testing | Isolated namespace, dummy outputs, no real side effects |
| GitOps/ownership | Changes reviewed and tracked |

Official documentation to verify against your **actual Kubernetes version, admission setup, controller behavior, and runtime**:

- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — schedules, `timeZone`, `concurrencyPolicy`, missed schedules, history.
- [Job](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — completions, parallelism, backoff, deadlines, Indexed Jobs, conditions.
- [Running Automated Tasks with a CronJob](https://kubernetes.io/docs/tasks/job/automated-tasks-with-cron-jobs/) — CronJob hands-on guide.
- [Fine Parallel Processing Using a Work Queue](https://kubernetes.io/docs/tasks/job/fine-parallel-processing-work-queue/) — queue/worker coordination.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phases and container states.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — native sidecar lifecycle and Job behavior.
- [Kubernetes Events](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — Events API and retention considerations.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quotas for Jobs/Pods/CPU/memory.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Pod resource defaulting and validation.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — scheduler constraints.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVCs and provisioning.
- [kubectl logs Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — logs and previous attempts.
- [kubectl create job Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/) — creating Jobs from CronJob templates.
- [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — container logs and retention.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — workload security fields.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Jobs/CronJobs/Pods/logs permissions.
- [TTL-after-finished Controller](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — Job cleanup.

**Conclusion:** When a Job or CronJob fails to run, executes twice, or never completes, trace **CronJob schedule/clock/timeZone/suspend/deadline/concurrency → Job object/controller/backoff/completions → Pod admission/scheduling/runtime → process exit/progress → business side effects**. A Job can be created while its Pod is rejected by quota; a Pod can be Pending on nodes, Running yet hung on dependencies, or Succeeded while business work remains incomplete. **Kubernetes Jobs and CronJobs do not provide exactly-once side effects**: `Forbid` only bounds the same CronJob's schedule, `backoffLimit` cannot eliminate external ACK uncertainty, and Indexed Jobs do not stop index replays. Safe design requires **stable idempotency keys, durable ledgers/transactions/leases where needed, explicit deadlines, and bounded retry policies**, backed by logs, Events, metrics, missed-schedule alerts, and business verification. Retry manually only once commit state is clear and approved, and close incidents only after verifying **both Kubernetes desired state and business outcomes**.
