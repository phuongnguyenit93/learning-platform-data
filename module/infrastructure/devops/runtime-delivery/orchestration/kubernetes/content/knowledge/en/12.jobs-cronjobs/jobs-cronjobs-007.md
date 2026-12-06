# CronJob, Schedule Syntax, and Execution Time Zones

> **Chapter: Jobs and CronJobs.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster under **desired-state** and safe-operations principles. The focus here is **when a CronJob schedules Job creation**, how cron expressions are interpreted, choosing time zones, and controlling late or overlapping runs.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **CronJob → Job → Pod** and explain why CronJob does not directly run commands when a schedule matches.
2. Read and write five-field cron expressions: **minute, hour, day of month, month, day of week**.
3. Configure `spec.timeZone` using IANA timezone names, explaining the difference between the **scheduling** timezone and the timezone **inside the container**, including DST impacts.
4. Predict the behavior of `concurrencyPolicy`, `startingDeadlineSeconds`, `suspend`, and `jobTemplate` when Jobs run long or controllers miss ticks.
5. Configure a hands-on CronJob in YAML, inspect schedules, spawned Jobs/Pods, and troubleshoot issues using `kubectl`.
6. Design periodic tasks resilient against **duplicate runs, missed ticks, shifting data, retries**, and external dependencies.

## 1. CronJob Is a Schedule Controller, Not a Cron Daemon Inside a Container

A **Job** manages a finite task: creating Pods, tracking success/failure, and retrying per configuration. A **CronJob** manages the **schedule for creating Jobs**. Each time a scheduled tick triggers, the CronJob controller can create **a new Job object** from `spec.jobTemplate`; the Job controller then manages Pods for that run.

```mermaid
flowchart LR
    S["CronJob: schedule + timeZone"] -->|"Schedule due, controller reconciles"| J["Job for one run"]
    J -->|"jobTemplate.spec.template"| P["Pod executing task"]
    P -->|"Succeeded / failed"| ST["Job status"]
    ST -->|"History, metrics, events"| OBS["Observability and cleanup"]
```

For example, a daily report aggregation at 09:00 is a CronJob; Monday's report and Tuesday's report are **distinct Jobs**. Each Job's Pods have their own startup time, scheduling, image pull, resources, and status.

| Resource Type | Goal | Key Characteristics |
|---|---|---|
| `Pod` | Run processes/containers. | A standalone Pod cannot represent a recurring schedule. |
| `Job` | Complete a finite unit of work. | Has `backoffLimit`, `completions`, `parallelism`; does not self-schedule daily. |
| `CronJob` | Create Jobs at times matching a schedule. | Has `schedule`, `timeZone`, `concurrencyPolicy`, `startingDeadlineSeconds`, and `jobTemplate`. |
| `Deployment` | Maintain always-on workloads. | Unsuitable for representing a run-to-completion scheduled task. |

### 1.1 Key Property: Approximate, Not "Exactly Once"

The CronJob controller **is not a real-time clock**. It reconciles schedules through the Kubernetes API and can be delayed by the controller, API server, leader election, load, cluster incidents, or Job states. Under certain conditions, a CronJob can create **two Jobs for one scheduled tick** or **none at all**. Therefore, programs triggered by CronJobs must tolerate **duplicate runs**, **late starts**, and **missed ticks**.

Never interpret `schedule: "0 9 * * *"` as a guarantee that the process starts at **09:00:00** sharp and runs strictly once. The schedule marks **when a Job becomes eligible for creation**; Pods may start later due to scheduling and runtime overhead.

**Architectural recommendation:** critical tasks require idempotency keyed by business period, distributed locks or DB unique keys, input validation, controlled transactions, and missed-tick detection. `concurrencyPolicy: Forbid` only prevents some cases of Jobs from the same CronJob overlapping; it **does not guarantee exactly-once** for external side effects.

## 2. Five-Field Cron Syntax

Kubernetes CronJob uses **five-field** cron expressions, with no seconds or year field:

```text
┌───────────── minute (0-59)
│ ┌─────────── hour (0-23)
│ │ ┌───────── day of the month (1-31)
│ │ │ ┌─────── month (1-12)
│ │ │ │ ┌───── day of the week (0-6, 0 = Sunday)
│ │ │ │ │
* * * * *
```

Example:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: sample
spec:
  schedule: "30 9 * * 1-5"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: task
              image: busybox:1.36
              command: ["/bin/sh", "-c", "echo Hello from scheduled Job"]
```

The expression `"30 9 * * 1-5"` means **09:30 Monday through Friday** in the CronJob's effective timezone. This is a minimal structural example; subsequent sections add `timeZone` and operational fields.

### 2.1 Meaning of Characters

| Syntax | Interpretation | Example |
|---|---|---|
| `*` | Every valid value for the field. | `* * * * *`: every minute. |
| `,` | List of values. | `0 9,17 * * *`: 09:00 and 17:00 daily. |
| `-` | Contiguous range. | `0 9 * * 1-5`: 09:00 Monday–Friday. |
| `/` | Step value within a range or set. | `*/15 * * * *`: minutes 00, 15, 30, 45 of every hour. |
| `1-10/2` | Step of 2 from 1 to 10. | `1-10/2 * * * *`: minutes 01, 03, 05, 07, 09. |

In YAML, **always quote `spec.schedule`** because `*` has special meaning in YAML syntax. Never use **six-field expressions with seconds** from other schedulers like Quartz or certain libraries: Kubernetes CronJob requires API-supported syntax.

### 2.2 Common Schedule Examples

| `spec.schedule` | Schedule Meaning | Notes |
|---|---|---|
| `"* * * * *"` | Every minute. | Creates many Jobs quickly; avoid for heavy workloads. |
| `"*/5 * * * *"` | Every 5 minutes. | At minutes 00, 05, 10, ... of each hour. |
| `"0 * * * *"` | Top of every hour. | Minute 00 of every hour. |
| `"30 2 * * *"` | 02:30 every day. | In `spec.timeZone` if specified. |
| `"0 9 * * 1-5"` | 09:00 Monday to Friday. | In local date/time of the schedule timezone. |
| `"0 0 1 * *"` | 00:00 on the 1st of every month. | Not fixed 24-hour intervals in seconds. |
| `"0 8 1,15 * *"` | 08:00 on the 1st and 15th of every month. | Two days per month. |
| `"0 3 * * 0"` | 03:00 every Sunday. | Under this table's numbering, Sunday is `0`. |
| `"0 4 1 1 *"` | 04:00 on January 1st each year. | Annual schedule in local time of selected timezone. |

**Common trap with the two day fields:** when both **day of month** and **day of week** are explicitly constrained, traditional cron syntax used by Kubernetes typically applies an **OR** condition between them, not AND.

For example, `"0 9 1 * 1"` does not mean "09:00 when the 1st falls on a Monday"; it matches **the 1st of every month OR every Monday**. If business logic strictly needs "Monday AND the 1st," check the date inside the Job or use an appropriate scheduler rather than assuming those two fields combine with AND.

### 2.3 Convenient Macros

Beyond five fields, Kubernetes also supports familiar cron macros:

| Macro | Equivalent Meaning |
|---|---|
| `@hourly` | Once an hour, at the start of the hour. |
| `@daily` / `@midnight` | Every day at 00:00. |
| `@weekly` | Weekly at the start of the week per cron convention, typically 00:00 Sunday. |
| `@monthly` | 00:00 on the 1st of every month. |
| `@yearly` / `@annually` | 00:00 on January 1st. |

For instance, `schedule: "@daily"`. For auditable systems, five-field expressions are often clearer to read and review. **Do not assume** syntax like `@every 30s` from other libraries works in Kubernetes CronJob without verifying API support; CronJob is not designed for sub-minute intervals.

## 3. Setting the Time Zone with `spec.timeZone`

### 3.1 Schedules Must Have a Time Zone Anchor

Saying "run at 09:00" **is underspecified** without stating 09:00 where. In modern Kubernetes, CronJob provides `spec.timeZone` (stable since Kubernetes v1.27) to declare the timezone for **schedule evaluation**:

```yaml
spec:
  schedule: "0 9 * * 1-5"
  timeZone: "Asia/Ho_Chi_Minh"
```

This schedules **09:00 Monday through Friday in Vietnam time**, not 09:00 UTC. Under UTC+07:00 rules, that corresponds to **02:00 UTC**. Time conversions should rely on official timezones/tzdata rather than hardcoding fixed offsets across countries or seasons.

For an explicit UTC schedule:

```yaml
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
```

**Use IANA timezone names**, such as `Asia/Ho_Chi_Minh`, `Etc/UTC`, `Europe/Berlin`, `America/New_York`; avoid ambiguous abbreviations like `CST` that refer to multiple regions, and never prepend `TZ=...` or `CRON_TZ=...` directly inside `schedule`. Kubernetes rejects inline timezone variables in the schedule string; use `spec.timeZone`.

### 3.2 What Happens If `spec.timeZone` Is Omitted?

When `spec.timeZone` is omitted, the controller interprets `schedule` using the **local timezone of the `kube-controller-manager` process**. That depends on how the control plane is installed/managed and **must never be assumed to be UTC or the timezone of the machine running `kubectl`**.

Practical risks:

- A self-managed cluster in one timezone and a managed cluster in another will trigger on different hours.
- Moving workloads between clusters or changing control-plane settings can shift execution times.
- Audits cannot easily tell "09:00 in which timezone?" from YAML with only `schedule`.

For new manifests, **set `spec.timeZone` explicitly** when supported by the cluster version. On older clusters lacking support, verify the controller's timezone and plan upgrades or safe alternatives; **never** expect the API to silently understand an unsupported `timeZone`.

### 3.3 Scheduling Time Zone Does Not Change the Container Clock

These are **two separate concerns**:

- **CronJob controller:** reads `spec.schedule` + `spec.timeZone` to decide when to create Jobs.
- **Process inside the container:** reads the image/runtime clock and timezone settings or `TZ` variable if **supported by the application** to display/interpret times.

Hence, a CronJob scheduled at **09:00 Asia/Ho_Chi_Minh** can still print `02:00 UTC` via `date -u` in logs. That is **not** a scheduling bug: `date -u` intentionally prints UTC. Similarly, setting `TZ=Asia/Ho_Chi_Minh` inside the container **does not change the CronJob's schedule**; that requires `spec.timeZone`.

When writing logs/audits, use timestamps with timezone/offset or UTC (e.g., RFC3339), alongside **scheduled time** and **actual start time** to measure lag. Newer Kubernetes versions add the `batch.kubernetes.io/cronjob-scheduled-timestamp` annotation on Jobs recording the calculated schedule time (since v1.32); check cluster version support rather than assuming every Job has it.

### 3.4 DST and the Difference Between "Every Day" and "Every 24 Hours"

Some IANA timezones observe **Daylight Saving Time (DST)**, where clocks jump forward or backward:

- When springing forward, a local hour may **not exist**; a `02:30` schedule on that day may not trigger as on normal days.
- When falling back, a local hour occurs **twice**; scheduling logic, controller version, and missed-schedule/concurrency handling can affect how many runs spawn.
- For business jobs tied to local calendar days, "every day at 02:30" **does not mean** "strictly every 24 hours."

For example, `timeZone: "Europe/Berlin"` with `schedule: "30 2 * * *"` must be tested across DST transitions. Never claim a schedule runs strictly once per local day across clock jumps. When tasks require uniform absolute intervals, prefer UTC scheduling or dedicated timers/queues; when tied to local business calendars, persist **business date** and handle DST edge cases explicitly.

## 4. Three Critical Constraints Alongside `schedule`

### 4.1 `concurrencyPolicy`: Allowing or Preventing Overlapping Jobs

| Value | Behavior | Suitable When |
|---|---|---|
| `Allow` (default) | Allows multiple Jobs of the **same CronJob** to run concurrently if schedules overlap. | Work is independent, idempotent, and resources suffice. |
| `Forbid` | Does not start a new Job run while a prior Job of the CronJob is still active; skipped tick may count as a **missed schedule**. | Avoiding concurrent runs of the same CronJob colliding on a shared data region. |
| `Replace` | Replaces the currently active Job with a new Job for the incoming tick per controller logic. | Only when aborting/interrupting prior work is safe. |

**Limitation:** `concurrencyPolicy` governs only Jobs managed by **that specific CronJob**; it does not lock out Jobs from other CronJobs, external processes, or manual runs. `Forbid` does not replace distributed locks or application idempotency.

Example: 5-minute schedule, each run takes 8 minutes:

- With `Allow`, multiple Jobs can run concurrently.
- With `Forbid`, the new tick arriving while the prior run is active will not launch as a parallel Job.
- With `Replace`, the old run may be terminated by the controller to make way for the new run; if the task performs non-atomic writes, this can be hazardous.

**Never use `Replace`** for backups, transactions, payments, or migrations without consistent cancellation/recovery and data testing. Even `Forbid` cannot guarantee a hung Job will finish: runtime limits and monitoring remain essential.

### 4.2 `startingDeadlineSeconds`: How Late Can a Tick Still Start?

`spec.startingDeadlineSeconds` sets **the window in seconds** during which a due scheduled run can still be started late. Example:

```yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 300
```

If the controller missed a tick due to connectivity/reconciliation issues or a prior job running long, this limit determines which delayed ticks remain **eligible** before expiring. Do not mistake this for a Job runtime timeout: it governs **start eligibility**, not completion time.

Operational notes:

- The CronJob controller checks schedules periodically (typically roughly every **10 seconds**). Setting `startingDeadlineSeconds` **below ~10 seconds** can prevent ticks from spawning Jobs because the controller may miss the narrow window.
- If too many ticks are missed (threshold over **100 missed schedules**), the controller may stop creating Jobs and log warnings. A sensible `startingDeadlineSeconds` bounds the counting window; avoid picking arbitrary values just to hide errors while ignoring root causes.
- Under `concurrencyPolicy: Forbid`, ticks arriving while an earlier Job is active may be counted as missed; interpret together with `startingDeadlineSeconds` and actual runtimes.
- Missed runs are not guaranteed to be "replayed" identically after an incident. Business systems should audit **data periods/batches**, not merely count Job objects.

### 4.3 `suspend`: Pausing New Job Creation

`spec.suspend: true` causes the CronJob to **stop scheduling future Jobs**, without **stopping already-started Jobs**. Ticks skipped while suspended may count as missed schedules.

```yaml
spec:
  suspend: true
```

When switching back from `true` to `false`, if schedules were missed and no tight deadline bounds them, the controller may **immediately create Jobs for missed ticks**. This poses major risk when pausing resource-heavy, email-sending, or external-mutating tasks.

Write-command example **only for authorized environments**:

```bash
kubectl patch cronjob daily-report -n cron-lab --type=merge -p '{"spec":{"suspend":true}}'
kubectl get cronjob daily-report -n cron-lab -o yaml

# Once missed schedules are evaluated and resuming is approved:
kubectl patch cronjob daily-report -n cron-lab --type=merge -p '{"spec":{"suspend":false}}'
```

In GitOps setups, update the manifest in the declarative source of truth; patching the cluster directly may be reverted by reconciliation tools. Before unsuspending, verify concurrency/deadline policies and whether catching up old runs is safe.

## 5. Distinguishing Scheduling Limits from Job Execution Limits

| Field | Where? | Purpose |
|---|---|---|
| `schedule` | `CronJob.spec` | When it is time to create a Job. |
| `timeZone` | `CronJob.spec` | Timezone for interpreting the schedule. |
| `startingDeadlineSeconds` | `CronJob.spec` | Maximum allowed lateness to start a scheduled run. |
| `concurrencyPolicy` | `CronJob.spec` | Handling overlap between Jobs of the same CronJob. |
| `suspend` | `CronJob.spec` | Pausing scheduling of new runs. |
| `backoffLimit` | `CronJob.spec.jobTemplate.spec` | Retry cap managed by the Job controller on failures. |
| `activeDeadlineSeconds` | `CronJob.spec.jobTemplate.spec` | Max active duration of a Job (from when it becomes active), after which it can be failed and Pods stopped. |
| `parallelism` / `completions` | `CronJob.spec.jobTemplate.spec` | Concurrent Pods and completion target of **one Job**, per Job mode. |
| `restartPolicy` | `CronJob.spec.jobTemplate.spec.template.spec` | Pod container restart policy for the Job: `OnFailure` or `Never`. |
| `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` | `CronJob.spec` | How many completed/failed Jobs to retain for inspection. |
| `ttlSecondsAfterFinished` | `CronJob.spec.jobTemplate.spec` | Auto-cleans finished Jobs by TTL if supported. |

**Trap:** `startingDeadlineSeconds: 300` does not limit each run to 300 seconds of execution. To cap **Job execution duration**, use `jobTemplate.spec.activeDeadlineSeconds` plus internal application timeouts.

Likewise, `backoffLimit` does not cause CronJob to reschedule a missed tick for a later minute. It governs retries **inside the Job handling one run**, while CronJob's schedule continues evaluating independently.

## 6. Complete CronJob Manifest with Vietnam Time Zone

This lab illustrates a task that prints a timestamp and exits; **it performs no backups or real data mutations**. Save the following to `daily-report.yaml` in lab namespace `cron-lab`.

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: cron-lab
  labels:
    app.kubernetes.io/name: daily-report
    app.kubernetes.io/part-of: cron-training
spec:
  schedule: "0 9 * * 1-5"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  suspend: false
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    metadata:
      labels:
        app.kubernetes.io/name: daily-report
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 300
      template:
        metadata:
          labels:
            app.kubernetes.io/name: daily-report
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "CronJob demo: started"
                  date -u
                  echo "CronJob demo: finished"
              resources:
                requests:
                  cpu: 10m
                  memory: 16Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
              securityContext:
                allowPrivilegeEscalation: false
                runAsNonRoot: true
                runAsUser: 10001
                capabilities:
                  drop: ["ALL"]
                seccompProfile:
                  type: RuntimeDefault
```

### 6.1 Reading the Example Layer by Layer

1. **CronJob controller:** at 09:00 Monday–Friday in `Asia/Ho_Chi_Minh`, evaluates whether to create a Job; delays of a few seconds can happen.
2. **Concurrency:** `Forbid` avoids spawning a new Job overlapping an active Job from this CronJob, though missed schedules still need monitoring.
3. **Start deadline:** 600 seconds past scheduled time is the window allowing late Job creation, not Job runtime.
4. **Job:** `backoffLimit: 2` governs failure retries; `activeDeadlineSeconds: 300` caps active Job duration.
5. **Pod:** `restartPolicy: Never` means failing containers do not restart in place inside the same Pod; the Job controller can spawn retry Pods per Job rules.
6. **Container command:** `date -u` prints **UTC**, even though the CronJob triggered in Vietnam time. This is deliberate to highlight the difference between scheduler and runtime timezones.
7. **Resources/security:** requests/limits and `securityContext` are sample configs. Successful runs still depend on image registry, architecture, quotas, and cluster Pod Security policies.

**Do not swap the command above for a real database backup** without first designing idempotency, least privilege, Secrets, and recovery procedures. Production operations should track Job/run names, business dates, and success metrics independent of Job status.

### 6.2 What Changes Without Touching `schedule`

To run at 02:30 Vietnam time daily, change:

```yaml
spec:
  schedule: "30 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
```

To run at 02:30 UTC:

```yaml
spec:
  schedule: "30 2 * * *"
  timeZone: "Etc/UTC"
```

Both expressions have **identical five fields**, differing only by `timeZone`. Never manually shift hours to compensate while leaving `timeZone` unset; that easily breaks when switching clusters or crossing DST.

## 7. Verification and Practice on a Lab Cluster

Commands below separate **read-only**, **pre-write validation**, and **cluster mutation**. Run mutating commands only on an authorized lab cluster.

### 7.1 Check Context and Available APIs

```bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=batch
kubectl get namespace cron-lab
kubectl explain cronjob.spec.schedule
kubectl explain cronjob.spec.timeZone
kubectl explain cronjob.spec.concurrencyPolicy
```

If the cluster does not recognize `timeZone`, check your Kubernetes version, provider docs, and API schema. Never blindly delete `timeZone` and assume the system uses the right local timezone.

If the namespace does not exist yet, **only in an authorized lab**:

```bash
kubectl create namespace cron-lab
```

### 7.2 Validate YAML and Create the CronJob

```bash
kubectl apply --dry-run=client -f daily-report.yaml -o yaml
kubectl apply --dry-run=server -f daily-report.yaml
kubectl diff -f daily-report.yaml

# Write to lab cluster after confirming context and namespace:
kubectl apply -f daily-report.yaml

# Observation commands:
kubectl get cronjobs -n cron-lab
kubectl describe cronjob daily-report -n cron-lab
kubectl get cronjob daily-report -n cron-lab -o yaml
```

Server-side dry-run can fail due to missing namespace, RBAC, or admission webhooks; succeeding **does not prove** Jobs will spawn on time or Pods will run healthy. `kubectl diff` may exit `1` when expected diffs exist.

In `kubectl get cronjobs`, columns like `SCHEDULE`, `TIMEZONE`, `SUSPEND`, `ACTIVE`, and `LAST SCHEDULE` are **summary views**. Inspect full YAML to clearly distinguish `spec.schedule`, `spec.timeZone`, `status.lastScheduleTime`, and `status.lastSuccessfulTime` when populated.

### 7.3 Don't Wait for the Clock: Create a Manual Job from the Template

Since the sample CronJob only runs at 09:00 on weekdays, you can immediately test the **Job template** in the lab by creating a manual Job:

```bash
# Write command: creates a new Job from CronJob template, lab only.
kubectl create job manual-report-001 --from=cronjob/daily-report -n cron-lab

# Observe:
kubectl get jobs -n cron-lab --sort-by=.metadata.creationTimestamp
kubectl get pods -n cron-lab -o wide
kubectl describe job manual-report-001 -n cron-lab
kubectl logs -n cron-lab job/manual-report-001
```

`kubectl create job --from=cronjob/...` tests **jobTemplate** contents; it does not prove the CronJob controller evaluates timezone/schedule correctly. A manual Job can run concurrently with a scheduled tick, so **never assume `concurrencyPolicy` protects manual runs**. For critical tasks, enforce locking/idempotency at the application layer.

This task is very brief, so the Job/Pod may finish before you inspect it; use `kubectl get jobs`, `kubectl describe`, and logs while retained. If cleanup policies delete Jobs quickly, rely on centralized logs/metrics rather than expecting Pods to stay forever.

### 7.4 Tracking Automatically Spawned Jobs

```bash
kubectl get cronjob daily-report -n cron-lab -o jsonpath='{.status.lastScheduleTime}'
kubectl get cronjob daily-report -n cron-lab -o jsonpath='{.status.lastSuccessfulTime}'
kubectl get jobs -n cron-lab --sort-by=.metadata.creationTimestamp
kubectl get pods -n cron-lab -o wide
kubectl get events -n cron-lab --sort-by=.metadata.creationTimestamp
```

Identify controller-spawned Jobs and inspect `metadata.ownerReferences`; the CronJob normally owns scheduled Jobs, and each Job owns its Pods. Job names typically carry a timestamp suffix, yet **`ownerReferences` is more trustworthy than names or labels**.

On versions supporting the scheduled-timestamp annotation:

```bash
# Replace <job-name> with an actual auto-created Job.
kubectl get job <job-name> -n cron-lab -o jsonpath='{.metadata.annotations.batch\.kubernetes\.io/cronjob-scheduled-timestamp}'
```

If the annotation is absent, that does not mean the controller failed: support depends on version and how the Job was created. Do not confuse `metadata.creationTimestamp` (when the object was actually created) with the **nominal scheduled time**.

### 7.5 Careful Lab Cleanup

Only after verifying ownership—never wipe a shared namespace wholesale:

```bash
# Pause new scheduled runs before cleanup (write command):
kubectl patch cronjob daily-report -n cron-lab --type=merge -p '{"spec":{"suspend":true}}'

# Delete the demo CronJob once no longer needed (write command):
kubectl delete cronjob daily-report -n cron-lab

# Delete your separate manual Job if it still exists (write command):
kubectl delete job manual-report-001 -n cron-lab --ignore-not-found
```

Deleting a CronJob can cascade to dependent Jobs via garbage collection depending on propagation policy; check manual Jobs' ownership separately. **Deleting Jobs/Pods does not undo data or side effects already produced.** Do not automatically delete the `cron-lab` namespace if it might hold other people's resources.

## 8. Diagnosing Schedule Skew, Missed Ticks, or Overlaps

| Symptom | Common Possibilities | Checks / Actions |
|---|---|---|
| No Job seen at 09:00 local workstation time | CronJob uses a different timezone, `timeZone` unset, or looking at wrong cluster. | Check `spec.timeZone`, controller timezone if unset, compare UTC vs. local offset timestamps. |
| CronJob has never created a Job | Bad schedule, `suspend: true`, namespace/RBAC, API/controller issue, schedule not yet due. | `kubectl describe cronjob`, `schedule`, `timeZone`, events/controller logs per permissions. |
| Valid schedule yet Job created late | Asynchronous controller loop, API load, Job controller/scheduler/image pull delay. | Separate **creation time**, **scheduled time**, and **Pod start time**. |
| CronJob has missed schedules or complains of too many misses | Control-plane downtime, too frequent schedule, `Forbid` with long Job, missing deadline. | Check `startingDeadlineSeconds`, `concurrencyPolicy`, active Jobs, controller events/logs. |
| `Forbid` yet external task ran simultaneously | `concurrencyPolicy` applies only to Jobs of **the same CronJob**, does not lock DB or cluster. | Design distributed locks/idempotency or shared coordination. |
| New Job spawned while old Job still running | `Allow`, manual Job, or Job from another CronJob. | Check `concurrencyPolicy` and `ownerReferences`. |
| Old Job stopped when new schedule arrived | `Replace` replaced the active run. | Evaluate cancellation safety and switch to `Forbid` to avoid interruption. |
| Unsuspending spawns multiple Jobs | Missed ticks evaluated by controller upon resuming. | Check `startingDeadlineSeconds`, schedule, concurrency, and load/side-effect impact. |
| Job created on schedule yet Pod `Pending` | Scheduler lacks capacity, quota, PVC, taints, node affinity. | `kubectl describe pod`, events, requests/limits, Node conditions. |
| Job `Failed` and retrying | Command exited non-zero, `backoffLimit`/`activeDeadlineSeconds`, or app config. | `kubectl describe job`, Pod logs, exit codes, Job conditions. |
| Job finished yet business task lost data | Missing transactions/idempotency/checkpoints, external side-effect failure. | Check business logs/metrics and datastore; Job `Complete` does not verify backup integrity. |
| 02:30 schedule acts oddly on DST transition day | Local hour does not exist or happens twice. | Check IANA tz, DST transition, real timestamps, idempotency, missed-schedule logic. |
| Container prints UTC despite Vietnam CronJob `timeZone` | `date -u` or runtime/container uses UTC. | Read scheduled time and offset separately; `spec.timeZone` does not alter process `TZ`. |
| CronJob stops spawning Jobs after tzdata update | Timezone name invalid/unloadable in controller environment. | Check timezone errors in events/logs, verify IANA name and tzdata version. |

### 8.1 Effective Diagnostic Sequence

1. **Right place:** `kubectl config current-context`, namespace, CronJob name, and Kubernetes version?
2. **Right schedule:** read verbatim `spec.schedule`—five fields valid, and day-of-month/day-of-week OR semantics understood?
3. **Right timezone:** is `spec.timeZone` valid and supported; if empty, what timezone does the controller use?
4. **Right launch conditions:** `suspend`, `concurrencyPolicy`, `startingDeadlineSeconds`, active Jobs, and missed schedules?
5. **Was the Job created:** CronJob status, Job `ownerReferences`, Job creation/scheduled timestamps, controller events?
6. **Did the Job spawn Pods:** quota, image pull, RBAC/ServiceAccount, admission, scheduling, storage, resources?
7. **Did the work succeed:** Pod logs, exit codes, `backoffLimit`, deadline, and data/side-effect status?
8. **Observed and alerted:** schedule-to-start lag metrics, Job failures, long-running active Jobs, processed periods, business dates, RPO/RTO?

Never try fixing missed schedules by cranking up `parallelism` or flipping on `Allow` without analyzing load and data safety. Correct scheduling **does not guarantee a correct application**.

## 9. Designing Safe Periodic Tasks

### 9.1 Idempotency per Business Period

A daily report for 2026-11-28 should use an **idempotency key** like `daily-report:2026-11-28:Asia/Ho_Chi_Minh` in a status store. Before writing output or sending notifications, the Job checks whether that run already finished. If two Jobs run together, unique constraints/transactions ensure only one executes side effects or reruns safely.

Never rely solely on Pod/Job names as business keys: names differ across controller retries or duplicate Jobs. Tasks involving payments, emails, deletions, or imports require proper idempotency and auditing.

### 9.2 Target Data Window Differs from Container Start Time

A CronJob spawning a Job late must not automatically process data for **the day the container happened to start**. Suppose a Job is scheduled for 23:59, yet scheduler delays start it at 00:03. If the code calls `today()` using the container clock instead of the scheduled business date, it processes the wrong period. For daily/monthly jobs, pass or look up the **intended scheduled timestamp** from a reliable source, with explicit cutoffs, watermarks, and catch-up rules.

When catching up multiple missed days, do not expect CronJob to automatically emit every late run in exact order or with exactly-once guarantees. Use a dedicated backfill Job with explicit period parameters, tracking permissions, load, and idempotency.

### 9.3 Bounding Load, Data, and Permissions

- **Requests/limits:** bursty jobs can contend with serving workloads for CPU/memory; configure quotas/capacity and monitor.
- **Backoff/timeouts:** distinguish transient from data errors, bound retries and deadlines, prevent side-effect loops.
- **Durable data:** `Job Complete` does not prove a backup can restore; verify checksums, retention, and perform restore drills.
- **Secrets and ServiceAccounts:** never hardcode credentials in images/manifests; enforce least privilege and rotation; scope Job RBAC strictly to needed APIs/resources.
- **History/TTL:** `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` only cap Job objects; Job/Pod cleanup can lose logs without centralized logging. `ttlSecondsAfterFinished` can also delete Jobs/Pods before inspection.
- **CronJob names:** keep names short and stable; per Kubernetes constraints, CronJob names generally must not exceed **52 characters** because the controller appends a suffix when naming Jobs.
- **Monitoring:** measure scheduled timestamp, actual start, duration, completion, retries, queue/resource usage, processed periods, and business errors.

## 10. Applied Exercises

**Scenario:** An operations team has three distinct requirements in the same lab cluster:

- **A.** Aggregate a report every weekday at 09:00 Vietnam time; if the prior run hasn't finished, do not run concurrently.
- **B.** Sync metrics every 15 minutes; concurrent runs are fine if independent, but duplicates must be controlled.
- **C.** Maintenance Job at 02:30 Berlin time; must process the proper business date across DST changes.

### Task 1 — Reading and Writing Schedules

Propose `schedule`, `timeZone`, and `concurrencyPolicy` for each requirement:

| Requirement | Suggested Configuration | Further Considerations |
|---|---|---|
| A | `"0 9 * * 1-5"`, `Asia/Ho_Chi_Minh`, `Forbid`. | Jobs lasting over a day, missed schedules, and period completion alerts. |
| B | `"*/15 * * * *"`, `Etc/UTC`, `Allow` when safe. | Idempotency, overlapping Job counts, quotas, and execution lag. |
| C | `"30 2 * * *"`, `Europe/Berlin`, app-aligned concurrency policy. | Non-existent/repeated DST hours, catch-up/skip strategy, and business dates. |

### Task 2 — Predicting Behavior

A CronJob `"*/5 * * * *"` with `concurrencyPolicy: Forbid` creates a Job at 10:00 that runs for 12 minutes. Predict the 10:05, 10:10, and 10:15 ticks and the effect of `startingDeadlineSeconds`. Why shouldn't you count spawned Jobs alone to conclude all data periods succeeded?

**Hint:** 10:05 and 10:10 arrive while the prior Job is active so they may be treated as missed; 10:15 can be considered once the prior Job has finished, depending on finish time and controller reconciliation. The deadline sets the window for late starts; exact catch-up depends on controller, state, and settings. Data requires separate auditing.

### Task 3 — YAML Practice

In your lab, create `daily-report.yaml` from Section 6, run server-side dry-run, apply, spawn `manual-report-001` from the template, and read Job logs. State **three things a manual Job does not prove** about a CronJob: actual scheduled trigger timing, controller timezone behavior, and missed-schedule/concurrency handling across real ticks.

### Task 4 — Time Zone Verification

Explain why `date -u` in CronJob A's logs at 09:00 Vietnam time prints 02:00 UTC. Compare what happens if you switch to `timeZone: Etc/UTC` without changing `schedule`. What data must be recorded so operators can reconcile planned vs. actual start times?

### Task 5 — Safe Design

Propose how to prevent duplicate email sends and detect a missed daily report. Describe the roles of idempotency keys, unique constraints, business schedule timestamps, metrics/alerts, and manual backfill Jobs.

## 11. Self-Check Questions

1. How does CronJob differ from Job, and which object actually creates Pods?
2. What are the five fields in `"30 9 * * 1-5"` and when does it trigger?
3. Does `"*/10 * * * *"` mean running every 10 seconds? Why or why not?
4. Does `"0 9 1 * 1"` express AND or OR between day of month and day of week?
5. If `spec.timeZone` is omitted, what determines the applied timezone?
6. Does `spec.timeZone` automatically alter `TZ` or `date -u` inside the container?
7. What can happen to a 02:30 schedule in a region observing DST?
8. What distinguishes `Allow`, `Forbid`, and `Replace`?
9. Why is `Forbid` insufficient to guarantee only one payment job runs system-wide?
10. How does `startingDeadlineSeconds` differ from `jobTemplate.spec.activeDeadlineSeconds`?
11. Does `suspend: true` stop already-started Jobs? What must you watch out for on unsuspending?
12. Why is a `Complete` Job not enough to prove a business report or backup succeeded?
13. What can delay a Job even when the CronJob schedule tick arrived on time?
14. What should you inspect if no Job appears at the expected time?
15. What data should be stored to distinguish scheduled timestamp, Job creation time, and Pod start time?
16. Can you restore data deleted by a faulty task simply by deleting the Job?

**Answer hints:** (1) CronJob schedules Job creation; Job creates/manages Pods. (2) Minute 30, hour 9, any day/month, Monday–Friday in schedule timezone. (3) No, five fields have minimum minute resolution. (4) Under this cron syntax, two constrained day fields combine with OR. (5) Local timezone of the `kube-controller-manager` process. (6) No. (7) Hour may be skipped or repeated; needs a business strategy. (8) Allow overlap, skip new run while prior is active, or replace old run. (9) Applies only to Jobs of the same CronJob and does not block external tasks. (10) Late-start deadline vs. Job runtime limit. (11) No; unsuspending can process missed ticks. (12) Job status does not verify external data/side effects. (13) Controller, API, scheduler, image pull, and resources. (14) Context, schedule, timezone, suspend, policy, deadline, Jobs/events. (15) Offset-aware timestamps, business schedule date, metadata/annotations if present, execution logs. (16) No; requires separate backup/restore or compensation.

## Official References

- [Kubernetes: CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — scheduled Job creation, `timeZone`, deadlines, concurrency, and schedule limits.
- [Kubernetes: Job](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — retries, completion, parallelism/completions, and Job lifecycle.
- [Kubernetes: CronJob API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/cron-job-v1/) — `batch/v1` fields of CronJob.
- [Kubernetes: TTL-after-finished Controller](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — post-completion Job cleanup.
- [Kubernetes: Cron Syntax](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#cron-syntax) — schedule expression parsing and supported macros.

## Conclusion

**CronJob orchestrates Job creation using a five-field schedule and declared timezone; it does not run containers directly and does not promise strictly once-per-tick execution.** Use IANA `spec.timeZone` to eliminate ambiguity, read minute/hour/day rules accurately while accounting for DST, and combine `concurrencyPolicy`, `startingDeadlineSeconds`, and `suspend` with Job limits to handle lateness or overlap. For critical workloads, pair **idempotency, business dates, backups/recovery, scheduled-versus-actual observability**, and real testing to preserve desired state and operate safely.
