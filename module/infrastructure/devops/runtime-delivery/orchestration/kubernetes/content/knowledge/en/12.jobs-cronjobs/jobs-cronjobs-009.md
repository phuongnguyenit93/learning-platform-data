# startingDeadlineSeconds, Missed Schedules, and Suspending CronJobs

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, we study how Kubernetes orchestrates workloads from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing deploying, updating, monitoring, and troubleshooting toward **desired state** and **safe-operations** principles.

In the **Jobs and CronJobs** chapter, this lesson explains how a CronJob decides **whether to create a Job for a scheduled time** when the controller lags, the cluster hits issues, or the CronJob is suspended. Three topics must be understood together:

- `spec.startingDeadlineSeconds`: maximum lateness allowed to **start a scheduled run**.
- **Missed schedules**: scheduled times that should have triggered a run, yet the controller did not create the corresponding Job.
- `spec.suspend`: pausing **creation of new scheduled Jobs** without automatically stopping already-running Jobs.

After this lesson, you will be able to:

1. Distinguish Jobs, CronJobs, cron schedules, nominal scheduled times, and actual controller Job creation times.
2. Explain why `startingDeadlineSeconds` is **not** a container execution time limit.
3. Analyze the combined effects of `startingDeadlineSeconds`, `concurrencyPolicy`, and `suspend` on missed schedules.
4. Anticipate **catch-up** risks after resuming a CronJob, including the missed-schedule count limit.
5. Write manifests, inspect Events/Jobs/Pods, diagnose failed Jobs, and operate periodic schedules safely.

> **Lab context:** Commands use `kubectl` in a Bash-like shell against a lab cluster with active controllers, kubeconfig pointed to the right cluster, and permissions to create CronJobs, Jobs, and Pods in a dedicated namespace. Schedules in this lesson use **UTC** for clarity; actual Job names, timestamps, and controller creation counts vary with cluster state.

## 1. Where Do CronJob, Job, and Pod Differ?

A CronJob does not launch containers directly. It stores a **schedule and a Job template**. When a scheduled timestamp arrives and conditions are met, the **CronJob controller** creates a **Job** object. The Job controller then creates and tracks **Pods** until the work completes or fails.

```mermaid
flowchart TD
    CJ["CronJob\nschedule, timeZone, startingDeadlineSeconds,\nconcurrencyPolicy, suspend"]
    T["A scheduled cron timestamp"]
    C{"CronJob controller:\neligible to create Job?"}
    J["Job created"]
    P["Pod runs task"]
    S["Job status: Complete / Failed"]
    T --> C
    CJ --> C
    C -->|"Yes"| J
    C -->|"Past deadline / suspended / skipped by policy"| M["Missed or skipped schedule"]
    J --> P --> S
```

Focus on these distinctions:

| Object or Concept | Role | What It Does Not Guarantee |
| --- | --- | --- |
| **CronJob** | Calculates scheduled timestamps and decides whether to create Jobs | Does not guarantee second-level punctuality or exactly-once execution |
| **Job** | Tracks Pods executing work until completion or failure | Not a recurring timer |
| **Pod** | Runs the workload image/command | Pod `Running` does not mean Job `Complete` |
| **Scheduled run** | A valid timestamp matching the cron expression/timezone | Does not guarantee a Job is always created at that exact moment |
| **Missed schedule** | A scheduled time that did not produce a Job promptly | Not guaranteed to be caught up or replayed completely |

A CronJob can be completely healthy in the API yet produce no new Jobs because it is `suspend`ed, blocked by `concurrencyPolicy: Forbid` while a prior Job runs, not yet due, or past `startingDeadlineSeconds`.

### 1.1. Per-Minute Cron Example

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-demo
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  date -u
                  echo "scheduled task executed"
                  sleep 5
```

This manifest specifies a CronJob scheduled **every minute** in UTC; it can spawn a Job up to **120 seconds** late relative to its scheduled time if nothing else prevents it. Because of `Forbid`, it will not run a new Job from the same CronJob concurrently with a still-active prior Job. Pods complete once the command exits; final Job status also depends on retries/backoff and Job policies.

Note the exact YAML field name is **`startingDeadlineSeconds`** (lowercase initial `s`). Article titles follow title casing and never replace Kubernetes API keys.

## 2. Scheduled Time vs. Actual Time

A standard cron expression has five fields:

```text
┌──────────── minute       (0–59)
│ ┌────────── hour         (0–23)
│ │ ┌──────── day of month (1–31)
│ │ │ ┌────── month        (1–12)
│ │ │ │ ┌──── day of week  (0–6, depending on notation)
│ │ │ │ │
* * * * *              # Every minute
0 * * * *              # Top of every hour
30 2 * * *             # 02:30 every day in configured timezone
0 0 * * 1              # 00:00 Monday
```

The CronJob controller **checks and reconciles schedules periodically**, not like a sub-second real-time clock. In practice, the polling loop typically operates at roughly **10-second** granularity. The API server, controller-manager, scheduler, kubelet, quotas, image pulls, and the Pod itself add further latency.

Therefore, distinguish:

1. **Scheduled time:** e.g., 10:01:00 UTC per `schedule`.
2. **Job creation time:** e.g., controller creates the Job at 10:01:08 UTC.
3. **Pod start time:** e.g., Pod begins running at 10:01:17 UTC.
4. **Application completion time:** e.g., work exits at 10:01:24 UTC.

`startingDeadlineSeconds` measures lateness from **scheduled time to when the controller gets a chance to start the scheduled Job**; it **excludes** time spent waiting for Pod scheduling or image pulls after the Job exists.

### 2.1. Time Zones and DST

In modern Kubernetes versions supporting `spec.timeZone` (stable since v1.27), you can declare:

```yaml
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
```

Choose a timezone aligned with business requirements and document it in runbooks. `Etc/UTC` avoids **DST** transition days when local clocks skip or repeat an hour. In DST-observing timezones, a schedule like `02:30` can be skipped or behave differently from normal days.

Never embed `TZ=...` or `CRON_TZ=...` directly inside `schedule` as a substitute for `timeZone`; modern CronJob APIs provide a dedicated `timeZone` field. If `timeZone` is omitted, schedule interpretation depends on the controller-manager's timezone; never assume it matches your laptop or operator local time.

### 2.2. Job Name Is Not a Perfect Timestamp

The CronJob controller typically names Jobs using the CronJob name plus a suffix; **never infer actual run times solely from the name suffix**. On supporting Kubernetes versions (v1.32+), CronJob-created Jobs may carry the annotation:

```text
batch.kubernetes.io/cronjob-scheduled-timestamp
```

This annotation records the **nominal time the Job was scheduled** in RFC3339 format. Combine it with Job `creationTimestamp` and application logs to measure lag; do not assume it exists on older clusters or manual Jobs.

## 3. How Does `startingDeadlineSeconds` Work?

`spec.startingDeadlineSeconds` specifies how many seconds **late** a Job may still start relative to its scheduled time. If the CronJob controller missed a tick due to downtime, overload, or other delays, it can still consider that run while inside this deadline window.

### 3.1. Timeline: Distinguishing Eligible vs. Expired Runs

Suppose:

```yaml
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 90
```

The controller was unable to process schedules from 10:00 until 10:02:20 UTC:

| Scheduled Time | Controller Recovery Time | Delay | Deadline Assessment |
| --- | --- | --- | --- |
| 10:00:00 | 10:02:20 | 140 seconds | **Past** 90-second deadline |
| 10:01:00 | 10:02:20 | 80 seconds | **Within** 90-second deadline |
| 10:02:00 | 10:02:20 | 20 seconds | **Within** 90-second deadline |

The two "within deadline" rows mean only that **they are not disqualified by the deadline**. Whether the controller creates Jobs for them still depends on `suspend`, `concurrencyPolicy`, the missed-schedule limit, API availability, reconciliation behavior, and other active runs. **Never read this table as a promise that the controller will spawn two catch-up Jobs.**

```mermaid
flowchart LR
    A["Scheduled time"] --> B["Controller processes late"]
    B --> C{"Delay > startingDeadlineSeconds?"}
    C -->|"Yes"| D["Skip expired run"]
    C -->|"No"| E{"CronJob suspended?\nActive Job blocked by Forbid?\nOther conditions?"}
    E -->|"Eligible"| F["Controller may create Job"]
    E -->|"Not eligible"| G["Missed / no Job created this tick"]
```

### 3.2. When `startingDeadlineSeconds` Is Unset

If omitted or set to `null`, CronJob **imposes no explicit lateness cutoff** via this field. That **does not guarantee Kubernetes will catch up every historical tick**:

- The CronJob controller caps evaluating overly large numbers of missed ticks.
- `concurrencyPolicy` may skip a tick because a prior Job is still active.
- The CronJob may be suspended.
- The cluster may hit temporary API, quota, or controller-manager errors.
- Fewer or later runs than expected may actually be spawned.

Thus, "omitting the deadline" is not a way to guarantee batch transactions execute **strictly once for every timestamp**.

### 3.3. Too Short a Deadline Can Drop Normal Runs

The CronJob controller does not wake up on exact second boundaries. Setting `startingDeadlineSeconds` too low—especially **below ~10 seconds**—can prevent Jobs from being created even when the cluster is relatively healthy.

Example to avoid for normal reliability:

```yaml
spec:
  schedule: "* * * * *"
  startingDeadlineSeconds: 5
```

Base your deadline on:

- Interval between schedules.
- Acceptable business lateness.
- Risk of catching up stale work after an outage.
- How long a controller/API outage the organization expects to absorb.

The deadline is **not** a "make cron accurate to 5 seconds" toggle.

### 3.4. Start Deadline vs. Execution Deadline

Within the same CronJob, two completely different fields can appear:

```yaml
spec:
  startingDeadlineSeconds: 120         # CronJob: how late can Job creation start?
  jobTemplate:
    spec:
      activeDeadlineSeconds: 300       # Job: how long at most can the Job run?
      backoffLimit: 1                  # Job: retry limit if the task fails
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command: ["/bin/sh", "-c", "sleep 30; echo done"]
```

| Field | Which Level? | Question Answered | Effect When Exceeded |
| --- | --- | --- | --- |
| `CronJob.spec.startingDeadlineSeconds` | CronJob | Is the scheduled run too late to **create the Job**? | Controller may skip that run |
| `CronJob.spec.jobTemplate.spec.activeDeadlineSeconds` | Job template | Has a started Job been running too long? | Job controller stops Pods and marks Job failed per rules |
| `backoffLimit` | Job template | How many failure retries are allowed? | Job may go `Failed` once limit reached |
| `terminationGracePeriodSeconds` | Pod template | How long does the container get for controlled shutdown? | Process may be force-killed after grace expires |

Never raise `startingDeadlineSeconds` to fix a Pod stuck `Pending` due to lack of CPU or `ImagePullBackOff`. Once **the Job exists**, troubleshoot the Job/Pod, scheduling, CNI, CSI, and runtime.

## 4. Missed Schedules: Primary Scenarios

A missed schedule is a scheduled time when a Job should have been created, yet the CronJob controller did not create it at the expected time. Typical causes:

1. **CronJob is suspended:** schedules keep passing without creating new Jobs.
2. **`concurrencyPolicy: Forbid`:** a new run is not created because a prior run of **the same CronJob** is unfinished.
3. **Controller-manager or API server unavailable:** controller recalculates missed ticks on recovery.
4. **Deadline expired:** older runs are no longer eligible to start.
5. **Clock and timezone mismatch:** schedule interpreted differently from expectations or affected by DST.
6. **Schedule/object edits:** an operator alters `schedule`, `timeZone`, `suspend`, or replaces the CronJob while runs are in progress.

Never confuse a missed schedule with a **Job that was created but failed**. If a Job appeared and its Pod exited non-zero, that is a **Job execution/retry** issue, not CronJob failing to schedule.

### 4.1. Limit When Too Many Schedules Are Missed

The CronJob controller includes a safeguard: if it counts **more than 100 missed scheduled times** across the evaluated interval, it stops creating Jobs on that reconciliation pass and logs diagnostic warnings. For example, a per-minute schedule with the controller down for over two hours can trigger this condition if **`startingDeadlineSeconds` is unset**.

This is not a user quota you can raise in CronJob spec, nor a promise that "Kubernetes will catch up at most 100 Jobs." It is a **safety circuit breaker when evaluating missed schedules**.

When `startingDeadlineSeconds` is set, the window for counting missed schedules is bounded by that deadline rather than always scanning all the way back to the last run. For example, a 200-second deadline on a per-minute schedule only inspects recent ticks within that window rather than hours of missed runs.

Thus choosing a deadline is an **operational trade-off**: short deadlines curb backlogs yet drop work; long or unset deadlines risk surprise catch-ups or hitting the missed-schedule safeguard.

### 4.2. Controller Recovery Does Not Mean Immediate Execution

A CronJob may create a Job after controller recovery, yet the Job still depends on:

- ResourceQuota and admission.
- Scheduler assigning a node matching requests, affinity, taints, and topology.
- Kubelet pulling the image and setting up networking/volumes.
- `backoffLimit`, `parallelism`, `completions`, and application errors.

Always inspect **CronJob, Job, and Pod together**—never just the `LAST SCHEDULE` column in `kubectl get cronjobs`.

## 5. How `concurrencyPolicy` Affects Missed Schedules

`spec.concurrencyPolicy` decides how CronJob behaves when a new tick arrives while a previous Job **from the same CronJob** is still running.

| Value | Behavior | Risks / Considerations |
| --- | --- | --- |
| `Allow` (default) | Allows Jobs from the same CronJob to overlap | Tasks may write duplicate data, contend on locks, or spike load |
| `Forbid` | Does not start a new Job while prior Job is active; tick counts as missed | Long tasks can cause many consecutive ticks to be skipped |
| `Replace` | On new tick, controller replaces active prior Job with a new Job | Prior Job may be terminated mid-flight; requires checkpoints/idempotency |

Example with a 90-second task on a per-minute schedule:

```text
10:00:00  Job A created, running
10:01:00  Tick B arrives while Job A is still active
10:01:30  Job A completes
10:02:00  Tick C arrives
```

- Under `Allow`, Job B can start while A runs.
- Under `Forbid`, tick B is counted as missed. If still within `startingDeadlineSeconds` and conditions fit, the controller may reconsider it; **do not assume B will always be caught up**.
- Under `Replace`, running Job A may be terminated to start Job B. If task A handles long transactions, this can be dangerous.

**Policy scope is per CronJob.** It does **not** establish a cluster-wide mutex between two different CronJobs, lock databases, or restrain manual Jobs launched by users from the same template. If two jobs must not update the same system simultaneously, implement locking/business identifiers at the application or data layer.

### 5.1. `Forbid` Does Not Equal Exactly-Once

`Forbid` prevents one form of overlap from the same CronJob, but does not turn periodic schedules into an exactly-once transaction queue. CronJob scheduling can still produce **two Jobs or zero Jobs** under certain asynchronous controller conditions.

Applications still require:

- **Idempotent** processing when rerunning the same time window.
- Distributed locks or unique keys if multiple processes can touch the same data.
- Checkpoints and retries per work unit.
- Avoiding reliance on "different Job name" as proof two tasks are not doing duplicate business work.

## 6. `suspend`: What Does Suspending a CronJob Actually Mean?

`spec.suspend` is a boolean:

```yaml
spec:
  suspend: true
```

When set to `true`, the CronJob controller **stops creating new Jobs for schedules occurring** while suspended. Ticks skipped due to suspension **count as missed schedules**.

Key facts:

- **Does not stop** Jobs that were already created and running.
- **Does not delete** existing Pods or Job history.
- **Does not alter** the Job template, max runtime, or already-written data.
- **Does not freeze** other components like the Job controller, kubelet, or in-Pod processes.
- **Does not block** authorized users from creating a **manual** Job from the CronJob template.

### 6.1. Suspend and Resume Commands

```bash
# Pause creating new scheduled Jobs
kubectl patch cronjob report-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

# Confirm status
kubectl get cronjob report-demo -n cronjob-lab \
  -o jsonpath='{.spec.suspend}{"\n"}'

# Resume scheduling/Job creation when eligible
kubectl patch cronjob report-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":false}}'
```

Resume only after reviewing **how many schedules were missed**, backlog impact, deadlines, and any still-active Jobs.

### 6.2. What Happens When You Unsuspend?

Resuming is **not simply** "start at the next future tick":

1. The controller reads CronJob status, schedule, and ticks that may have been missed.
2. If **`startingDeadlineSeconds` is unset**, ticks missed during suspension may be eligible for **immediate catch-up** upon resuming, subject to controller logic and the missed-schedule cap.
3. If **a deadline is set**, ticks older than that window are disqualified; recent ticks inside the window **may still** be evaluated for Job creation.
4. `concurrencyPolicy` governs whether runs execute concurrently or a run is skipped.
5. The **more-than-100 missed schedules** cap can block Job creation in a reconcile pass if the evaluated span is too wide.

Therefore, **`suspend` is not a "forget all old schedules" switch**. If a job sending emails, charging accounts, or generating invoices was suspended for two days, simply flipping `suspend: false` can be inappropriate for the business.

### 6.3. Timeline Example: Suspend and Resume

Suppose a per-minute schedule with `startingDeadlineSeconds: 120`:

```text
10:00  Last Job created
10:01  CronJob suspended
10:02  Missed tick
10:03  Missed tick
10:04  Missed tick
10:04:40  CronJob resumed
```

At 10:04:40, the 10:02 tick is 160 seconds late (**past 120**); 10:03 is 100 seconds late and 10:04 is 40 seconds late (**within window**). Yet **creating two catch-up Jobs is not guaranteed**. Actual results depend on how the controller selects eligible timestamps, `concurrencyPolicy`, active Jobs, missed-schedule limits, and cluster conditions.

### 6.4. What If You Want Zero Catch-Up?

For sensitive workloads, **do not simply set `suspend: true` and assume old ticks disappear**. Better procedure:

1. Decide whether old ticks hold business value: **backfill**, skip, or approve per period?
2. Record `lastScheduleTime` and Jobs already created before suspending.
3. Configure a business-appropriate deadline before resuming, knowing it bounds the old-tick window rather than guaranteeing zero catch-up Jobs.
4. If you need **strictly no backlog replay** and want independence from the old CronJob's history, consider deploying a **new CronJob with a fresh name and start state** after suspending/retiring the old CronJob, or adjusting schedules per tested procedure—always ensuring two CronJobs do not fire the same business task simultaneously.
5. To backfill missed periods safely, run backfill Jobs with idempotency keys, concurrency caps, quota controls, and per-period verification rather than expecting the controller to recreate every missed tick accurately.

No single YAML setting replaces the business decision of "which ticks need rerunning and how many times."

## 7. Job History and Status Fields to Inspect

### 7.1. Inspecting the CronJob

```bash
kubectl get cronjobs -n cronjob-lab
kubectl get cronjob report-demo -n cronjob-lab -o wide
kubectl describe cronjob report-demo -n cronjob-lab
kubectl get cronjob report-demo -n cronjob-lab -o yaml
```

Key fields:

| Field | Meaning |
| --- | --- |
| `spec.schedule` | Schedule expression |
| `spec.timeZone` | Timezone used for schedule calculation if supported/configured |
| `spec.suspend` | Whether new scheduled Job creation is paused |
| `spec.startingDeadlineSeconds` | Allowed lateness window for starting |
| `spec.concurrencyPolicy` | Handling when a Job from the same CronJob is active |
| `status.lastScheduleTime` | Last timestamp the controller recorded scheduling a Job; not Job finish time |
| `status.lastSuccessfulTime` | Last recorded successful Job completion |
| `status.active` | References to currently active Jobs known to the controller |

`status` updates **asynchronously**. Never rely on a single status snapshot as proof of every Job created/skipped during a long incident; combine Events, Job objects, audits/metrics, and external history.

### 7.2. Inspecting Jobs and Pods

```bash
kubectl get jobs -n cronjob-lab -o wide
kubectl get pods -n cronjob-lab -o wide
kubectl get events -n cronjob-lab \
  --sort-by=.metadata.creationTimestamp

# Replace JOB_NAME with an actual Job from output
kubectl describe job JOB_NAME -n cronjob-lab
kubectl logs -n cronjob-lab job/JOB_NAME
```

If a Job has multiple Pods/retries, `kubectl logs job/JOB_NAME` may display only one selected Pod's logs. For full visibility, list Pods by Job label (e.g., `batch.kubernetes.io/job-name=JOB_NAME` on supporting clusters) and inspect each Pod, adding `--previous` if containers restarted and logs remain.

Never assume Job `Complete` proves the task did not **execute repeatedly**: Pod/container retries and CronJob spawning another Job are independent layers.

### 7.3. History Limits Do Not Fix Missed Schedules

These two fields:

```yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
```

cap **how many finished Jobs** are kept for inspection; they do not cap how many Jobs the CronJob controller may create, are not runtime limits, and do not clear any business backlog of missed schedules. You can add `ttlSecondsAfterFinished` in the Job template for TTL-based cleanup, though overly short TTLs will rapidly erase API diagnostic data.

## 8. Hands-On: Observing Missed Schedules While Suspended

This lab uses a per-minute CronJob in an isolated namespace that prints UTC time and exits. It uses no databases, Secrets, or production endpoints.

### 8.1. Prerequisites and Scope

Verify kubeconfig context and nodes:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create cronjobs.batch -n default
```

Create namespace `cronjob-lab` **only if that name does not belong to anyone else's environment**:

```bash
kubectl create namespace cronjob-lab
```

Do not create the namespace if you lack permission or the shared cluster already uses that name; pick an authorized lab namespace and substitute it consistently across all commands.

### 8.2. Write the Manifest

Create `cronjob-deadline-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: deadline-demo
  namespace: cronjob-lab
  labels:
    lesson: cronjob-deadline
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 4
  failedJobsHistoryLimit: 3
  jobTemplate:
    metadata:
      labels:
        lesson: cronjob-deadline
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 90
      template:
        metadata:
          labels:
            lesson: cronjob-deadline
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "Job started at UTC:"
                  date -u
                  echo "Work begins"
                  sleep 5
                  echo "Work completed"
              resources:
                requests:
                  cpu: "20m"
                  memory: "24Mi"
                limits:
                  cpu: "100m"
                  memory: "64Mi"
```

**Design choices:**

- `timeZone: Etc/UTC` avoids converting from the operator's workstation timezone.
- `startingDeadlineSeconds: 120` creates roughly a two-minute window to observe skip/catch-up behavior, though exact outcomes are not guaranteed.
- `Forbid` prevents Jobs of the same CronJob from overlapping while a prior run is active.
- `activeDeadlineSeconds: 90` bounds **Job** runtime, not schedule lateness.
- Printing UTC and sleeping five seconds yields clear output with **zero business side effects**.

Avoid pinning critical pipeline images to `latest`; in production, use reviewed images and consider pinning digests.

### 8.3. Start and Observe Baseline

```bash
kubectl apply -f cronjob-deadline-demo.yaml
kubectl get cronjob deadline-demo -n cronjob-lab
kubectl describe cronjob deadline-demo -n cronjob-lab
```

Because the schedule runs per minute, no Job may exist immediately after `apply`. Do not assume the CronJob is broken when `kubectl get jobs` returns nothing before the next minute tick.

Open one terminal:

```bash
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -w
```

In another terminal, once a scheduled tick passes:

```bash
kubectl get cronjob deadline-demo -n cronjob-lab -o yaml
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline
kubectl get pods -n cronjob-lab -l lesson=cronjob-deadline
```

Stop watch with **Ctrl+C** after seeing a Job created. Once the Job completes, inspect logs:

```bash
kubectl logs -n cronjob-lab job/JOB_NAME
```

**Replace `JOB_NAME` with the actual Job name** observed; Kubernetes generates suffixes per controller logic. Never assume the Job is named `deadline-demo-1` or uses a fixed timestamp suffix.

### 8.4. Suspend and Accumulate Missed Schedules

Switch to suspended:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl get cronjob deadline-demo -n cronjob-lab \
  -o jsonpath='{.spec.suspend}{"\n"}'
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline
```

Keep it suspended across **several minute ticks** to produce missed schedules. Meanwhile, check `kubectl get jobs`: **existing** Jobs still finish or remain listed per history limits, while no new scheduled Jobs spawn while `suspend=true`.

Note the real UTC time of suspension and prior Job names. Do not alter node clocks or stop `controller-manager` to simulate outages—**never touch the control plane** for this lab.

### 8.5. Resume and Observe the Deadline Window

After several ticks have been missed:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":false}}'

kubectl describe cronjob deadline-demo -n cronjob-lab
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -w
```

Stop watch once observed. Compare resume time, `lastScheduleTime`, new Jobs, and logs. You may see a Job tied to a recent tick or have to wait for the next tick. **Never expect that suspending 3 minutes yields strictly 3 catch-up Jobs on resume**: the 120-second deadline, `Forbid`, and controller reconciliation govern what spawns.

If your cluster supports the scheduled-timestamp annotation, inspect a newly created Job:

```bash
kubectl get job JOB_NAME -n cronjob-lab \
  -o jsonpath='{.metadata.annotations.batch\.kubernetes\.io/cronjob-scheduled-timestamp}{"\n"}'

kubectl get job JOB_NAME -n cronjob-lab \
  -o jsonpath='{.metadata.creationTimestamp}{"\n"}'
```

If that annotation is absent on your cluster, do not treat it as a CronJob bug. Reason from `describe cronjob`, Events, Job creation timestamps, and logs, noting any uncertainty.

### 8.6. Observing Why a Created Job Has Not Completed

Suppose a new Job appears yet its Pod does not run:

```bash
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -o wide
kubectl get pods -n cronjob-lab -l lesson=cronjob-deadline -o wide
kubectl get events -n cronjob-lab \
  --sort-by=.metadata.creationTimestamp

kubectl describe job JOB_NAME -n cronjob-lab
kubectl describe pod POD_NAME -n cronjob-lab
```

Check image pulls, resource quotas, `FailedScheduling`, PVCs, networking, and container exit codes. `startingDeadlineSeconds` **plays no role** in Pod creation once the Job already exists.

### 8.7. Safe Lab Cleanup

Before cleaning up, suspend so no new Jobs spawn mid-cleanup:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl delete cronjob deadline-demo -n cronjob-lab
kubectl get jobs,pods -n cronjob-lab
```

Depending on propagation policy and garbage collection state, child Jobs/Pods may be removed with the CronJob or require verification. **Never run `kubectl delete jobs --all` in a shared namespace.**

Only if `cronjob-lab` was created solely by you and certainly holds no data to keep:

```bash
kubectl delete namespace cronjob-lab
```

Deleting a namespace removes **all namespaced resources inside it**; never run this on another team's namespace.

## 9. Operational Commands and Reading Signals

### 9.1. Checking Whether a Schedule Was Missed or a Job Failed

```bash
kubectl get cronjob NAME -n NAMESPACE -o yaml
kubectl describe cronjob NAME -n NAMESPACE
kubectl get jobs -n NAMESPACE --sort-by=.metadata.creationTimestamp
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If **no new Job exists**:

- Is `suspend=true`?
- Is `startingDeadlineSeconds` too short?
- Is a prior Job still active under `Forbid`?
- Are the cron expression and `timeZone` right?
- Is `controller-manager` reconciling schedules and is the API available?
- Are there signs of exceeding 100 missed schedules?

If **a Job exists but did not finish**:

- Is `Job.status.conditions` showing `Complete` or `Failed`?
- Are `backoffLimit` and `activeDeadlineSeconds` taking effect?
- Is the Pod `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, or missing permissions?
- Are there ResourceQuota, node scheduling, volume mount, CNI, or Secret errors?

These are **two separate failure classes**; changing `startingDeadlineSeconds` to fix the second group is futile.

### 9.2. Manually Spawning a Job to Test the Template

To test the template independently without waiting for a cron tick, create a manual Job:

```bash
kubectl create job template-check-001 \
  --from=cronjob/deadline-demo -n cronjob-lab

kubectl wait --for=condition=Complete job/template-check-001 \
  -n cronjob-lab --timeout=120s
kubectl logs -n cronjob-lab job/template-check-001
```

This creates **a new Job from the template**—it does not prove the scheduler fires properly on past schedules, nor is it **blocked merely because the CronJob is suspended**. Never run this to test a CronJob making real payments or sending live notifications unless dry-run/isolated data guards exist. Use a unique Job name and delete that exact lab Job afterwards:

```bash
kubectl delete job template-check-001 -n cronjob-lab
```

If the manual Job succeeds while the CronJob creates no scheduled Jobs, focus debugging on schedule, timezone, suspend, deadline, concurrency, and the controller. If the manual Job also fails, debug the application template/Pod first.

### 9.3. Interpreting Events Cautiously

Events can show a rejected Job creation, missed schedule, or Job/Pod error. However, Events **are not permanent audit logs**: they have short TTLs, get coalesced, or are purged. For high-compliance CronJobs, emit durable metrics/logs tracking:

- Scheduled timestamp and actual start time.
- Business identifier for the processed period.
- Job result, retries, and processed record count.
- Alerts for "no successful run on time," not solely Pod crashes.

## 10. Incident-Causing Misconceptions

| Misconception | Reality | How to Verify |
| --- | --- | --- |
| "`startingDeadlineSeconds: 120` means the Job runs at most 2 minutes." | It is the **late-start** limit for schedules; runtime limit is `activeDeadlineSeconds` on the Job. | Read both CronJob and Job specs |
| "Suspending a CronJob stops currently running Jobs." | `suspend` only stops creating new scheduled Jobs. | `kubectl get jobs,pods` after suspending |
| "Resuming always starts at the next future tick, ignoring old ones." | Old ticks may be evaluated and spawn catch-up Jobs, especially without a deadline. | Observe timestamps of new Jobs, deadline, and Events |
| "Without a deadline, every missed schedule is guaranteed to run." | There is a 100-missed-schedule cap and no exactly-once guarantee. | Controller status/Events, Job counts, app logs |
| "`Forbid` guarantees a task runs uniquely system-wide." | Restricts overlap only among Jobs of **the same CronJob**; does not block other CronJobs. | Inspect other CronJobs and business locks |
| "`Replace` merely skips the old schedule." | It can **terminate a running Job** to spawn the new Job. | Inspect active Jobs, termination, and data effects |
| "`kubectl get cronjob` showing a recent `LAST SCHEDULE` means the task succeeded." | Scheduling time differs from Job success. | Check `status.lastSuccessfulTime` and Job conditions |
| "History limit deletes unexecuted schedules." | History limits only cap how many completed/failed Jobs are kept. | Inspect `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` |
| "Manual Job succeeded, so the CronJob will run on time." | Manual Jobs only test the template, not the schedule/controller. | Inspect scheduled timestamps, scheduled Jobs, and Events |
| "Increasing the deadline fixes Pending Pods." | Already-created Jobs stay Pending due to scheduler/CSI/CNI/quotas. | `kubectl describe job/pod` and Events |

## 11. Safe Strategies by Workload Type

### 11.1. Reporting Tasks Where Old Ticks Can Be Skipped

For dashboards aggregating recent data where stale runs lose value: pick a moderate deadline to prevent replaying many old ticks after an outage. Ensure the app knows its target window and alerts if the current reporting period goes unhandled.

Avoid deriving the period solely from Job names or Pod start times; compute it from the **scheduled time**, then check which data needs processing.

### 11.2. Financial Workloads That Must Never Double-Process

No combination of `concurrencyPolicy` and `startingDeadlineSeconds` suffices to ensure a transaction writes only once. Implement:

1. Locks or unique constraints on **billing period / task ID**.
2. Persistent idempotency keys in the database or destination system.
3. Retryable Jobs capable of resuming from checkpoints.
4. Reconciliation workflows to detect missing periods.
5. Approved, rate-limited, audited backfills.

If suspended for maintenance, decide before resuming whether each missed tick should be **skipped**, **rerun once**, or **compensated via other business logic**.

### 11.3. ETL or Backups Exceeding the Schedule Interval

For hourly ETL or backups that can take over an hour:

- `Allow` causes overlaps and storage/lock contention.
- `Forbid` skips ticks while the earlier Job remains unfinished.
- `Replace` can abort backups/syncs mid-flight, corrupting data consistency.

The fix is not necessarily changing `concurrencyPolicy`: adjust the schedule, optimize performance, split batches, or route work through a queue with a dedicated coordinator. If a backup cannot be aborted safely, build checkpoints and data integrity independent of CronJob.

### 11.4. Suspending for Cluster Maintenance

During a maintenance window:

1. List affected CronJobs, owners, schedules, deadlines, and active Jobs.
2. Suspend CronJobs **ahead** of the maintenance window once authorized.
3. Monitor already-running Jobs until completion, or stop them deliberately per **separate** runbook.
4. Confirm control plane, storage, network, and image registries are healthy after maintenance.
5. Decide whether to skip or backfill backlogs; adjust deadlines/CronJob versions per policy.
6. Resume carefully and verify new Jobs to prevent sudden load spikes.

## 12. Checklist Before Editing Deadlines, Suspending, or Resuming

- [ ] Verified `kubectl config current-context` and namespace; never touch production CronJobs by mistake.
- [ ] Understood schedule, timezone, and DST shifts if using local timezones.
- [ ] Know typical Job runtime, whether it is idempotent, and any critical side effects.
- [ ] Distinguished `startingDeadlineSeconds` from `activeDeadlineSeconds` and `backoffLimit`.
- [ ] Checked `concurrencyPolicy`; aware `Forbid` creates missed schedules and `Replace` can terminate Jobs.
- [ ] Before suspending, inspected active Jobs; never expect running Jobs to stop automatically.
- [ ] Before resuming, evaluated missed ticks, deadline window, catch-up risk, and the >100-missed-schedule cap.
- [ ] Have a rate-limiting/load plan if multiple Jobs could spawn after an outage.
- [ ] Enforced idempotency keys, transaction boundaries, locks, or checkpoints for sensitive data.
- [ ] Checked resource quotas, node capacity, registry, RBAC, CNI/CSI, and Pod dependencies.
- [ ] Configured metrics/alerts for missed runs and failed Jobs rather than relying on short-lived Events.
- [ ] Synced changes back to the GitOps/Helm source of truth to prevent overwrites.

## 13. Self-Check Questions

1. Does CronJob create Pods directly? What is the CronJob–Job–Pod relationship?
2. A run is scheduled for 10:00, the Job is created at 10:01:20, and `startingDeadlineSeconds=90`. Based purely on the deadline, is this run still eligible?
3. A Job already exists, yet its Pod is `Pending` due to insufficient CPU. Will changing `startingDeadlineSeconds` resolve it?
4. Why can setting `startingDeadlineSeconds=5` drop schedules even when the controller is healthy?
5. How does `concurrencyPolicy: Forbid` behave when the previous Job runs longer than the interval between two ticks?
6. Is `Replace` suitable for uninterruptible backup Jobs? Why or why not?
7. When `suspend=true`, are previously started Jobs deleted or terminated?
8. Why can resuming a CronJob with no deadline after several hours trigger surprise catch-ups or hit the missed-schedule cap?
9. Why is the 100-missed-schedule limit not a "catch up 100 Jobs" policy?
10. How do `status.lastScheduleTime` and `status.lastSuccessfulTime` answer different questions?
11. To ensure an invoice period is never processed twice, what must you add beyond CronJob settings?
12. What does the `batch.kubernetes.io/cronjob-scheduled-timestamp` annotation help investigate, and is it guaranteed on all versions?
13. Why can a manual Job created from the template complete while the CronJob is suspended?
14. Does `successfulJobsHistoryLimit` change missed-schedule counts or deadline windows?

**Answer hints:** (1) CronJob creates Jobs; Job creates/manages Pods; (2) yes, 80s late within the 90s limit; (3) no, investigate scheduling/Pods; (4) controller reconciliation is not accurate to the exact second; (5) new ticks arriving while prior Job is active count as missed; (6) generally no without checkpoints/safe cancellation; (7) no; (8) backlog may be reconsidered or hit the >100 cap; (9) safety threshold when counting missed schedules; (10) scheduled time vs. successful completion; (11) idempotency keys, unique constraints, checkpoints/reconciliation; (12) compares expected time vs. creation, not present on all versions; (13) suspend only blocks automatic scheduling; (14) no, only caps retained Job history.

## Summary

CronJob does not guarantee exact-second Job creation times and **does not guarantee exactly-once**. `startingDeadlineSeconds` limits **allowed lateness to create a scheduled Job**, while `activeDeadlineSeconds` limits **Job execution runtime**. When controllers are busy or disconnected, `concurrencyPolicy: Forbid` blocks a run, or `suspend=true`, scheduled timestamps become **missed schedules**.

Resuming from suspend can cause the controller to evaluate eligible missed ticks; with long or unset deadlines, this risks large backlogs or hitting the **over-100-missed-schedules** cap. Therefore, never treat `suspend/resume` as a way to "erase all old ticks" or "replay all old ticks reliably." Before every change, decide which periods truly need processing, pick deadlines/concurrency to fit requirements, build idempotent workloads, inspect CronJob–Job–Pod via `kubectl`, and maintain controlled backfill/recovery runbooks.
