# `concurrencyPolicy` and the Impact of Overlapping Runs

A Kubernetes CronJob can trigger Jobs on a schedule—for example, running a data-sync task every minute. But what happens if **the task takes 95 seconds** while the schedule repeats every **60 seconds**? Should the next run start even though the previous one has not finished? Should it wait, be skipped, or replace the prior run? That is the exact problem solved by CronJob's **`spec.concurrencyPolicy`** field.

Choosing a policy affects far more than Pod count. It governs CPU/RAM consumption, database/API load, duplicate data risks, batch completion times, schedule accuracy, and incident recovery. A poor choice can leave multiple Jobs writing to the same database table concurrently or continuously abort unfinished work.

This lesson belongs to the **Jobs and CronJobs** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The goal is understanding how controllers, Pods, the scheduler, node resources, RBAC, storage, and monitoring interact to deploy, observe, and troubleshoot workloads under **desired-state and safe-operations** principles.

After this lesson, you will be able to:

- Precisely distinguish the three values `Allow`, `Forbid`, and `Replace`, plus the default.
- Predict the consequences when Job duration exceeds the CronJob interval.
- Explain the **scope boundary** of concurrency policies: strictly Jobs created by **the same CronJob**.
- Distinguish overlap **between Jobs** from parallelism **inside a Job**, retries, deadlines, and missed schedules.
- Run a hands-on lab observing all three policies, inspect Jobs/Pods/Events/logs, and handle skipped or replaced runs.
- Design safe tasks with idempotency, transactions/locks, checkpoints, retries/backoff, resource bounds, and monitoring.

## 1. CronJob Creates Jobs; Jobs Manage Pods

A **CronJob** stores a schedule as a cron expression along with a **Job template**. When the controller processes a scheduled tick, the CronJob controller can create a new **Job** object. The Job controller then manages Pods until the required completions are reached or the Job is marked failed.

```mermaid
flowchart TB
    S["CronJob: schedule + concurrencyPolicy + jobTemplate"] --> C["CronJob controller"]
    C -->|"Schedule time T1"| J1["Job for T1"]
    C -->|"Schedule time T2, if policy permits"| J2["Job for T2"]
    J1 --> JC1["Job controller"]
    J2 --> JC2["Job controller"]
    JC1 --> P1["Pod / container task T1"]
    JC2 --> P2["Pod / container task T2"]
    P1 --> SYS["External systems: DB, queue, API, storage"]
    P2 --> SYS
```

When two separate Jobs coexist in an unfinished state, they both consume node resources and can touch **the same data**. Concurrency policy regulates **creating or replacing Jobs belonging to the same CronJob**; it never directly intervenes in business transactions inside containers.

Timeline example:

```text
12:00  CronJob creates Job #1 ─────── runs 95s ──> finishes 12:01:35
12:01  Schedule requests Job #2 (while Job #1 is still running)
12:02  Schedule requests Job #3
```

The question at `12:01` is: **allow run #2 to start, skip run #2, or stop run #1 to replace it with run #2?**

### 1.1. How Jobs Differ from Deployments in Lifecycle Goals

| Object | Goal | When Process Exits Successfully |
| --- | --- | --- |
| `Deployment` | Maintain long-lived serving Pods | Controller keeps maintaining desired replica count |
| `Job` | Complete a finite amount of work | Recorded complete upon reaching `completions`; Pods do not need to stay alive |
| `CronJob` | Create Jobs on a schedule | Continues waiting for next tick even after old Jobs finish |

A CronJob does not turn into a single Job looping forever. **Each valid scheduled tick can spawn a distinct Job object** with its own Pods, making overlap control and history retention necessary.

## 2. The `concurrencyPolicy` Field and Its Three Values

The field is declared at **`CronJob.spec.concurrencyPolicy`**, not under `jobTemplate.spec`, `Job.spec`, or `Pod.spec`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-scheduler
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args: ["echo 'Run report'; sleep 15"]
```

This manifest **illustrates running every five minutes**; on clusters supporting `spec.timeZone`, the schedule is evaluated in `Etc/UTC`. Without `timeZone`, the schedule uses the CronJob controller's timezone. Specify timezones explicitly to avoid DST/environment drift.

| Policy | Action When a New Tick Arrives While a Job from the **Same CronJob** Is Still Running | Trade-Off |
| --- | --- | --- |
| **`Allow`** | Still permits creating a new Job | Keeps schedule cadence, but can overlap, consume extra resources, and cause contention |
| **`Forbid`** | Does not create a Job for that tick while the prior Job remains active | Prevents same-CronJob overlap, but **skips** ticks; no built-in FIFO catch-up queue |
| **`Replace`** | Requests deleting the active Job owned by this CronJob and creates a Job for the new tick | Prioritizes the latest run; previous task may be cut short, risking data issues |

**Default** is `Allow` if omitted. Values are case-sensitive: use `Allow`, `Forbid`, or `Replace` per schema.

### 2.1. The Controlled Unit Is the Job, Not Requests or Processes

The policy does not mean "at most one container anywhere in the cluster." It inspects **Jobs managed by that specific CronJob**. Each Job itself can spawn multiple Pods, retry, or perform complex work under `parallelism`/`completions`.

An unfinished Job counts as **active** even if its Pod is Pending, retrying, or has not processed a single request yet. "Active Job" therefore does not equate to "a container doing useful work."

## 3. Timeline Illustration: 95-Second Task on a 1-Minute Schedule

Assume:

- CronJob is scheduled every minute: `* * * * *`.
- Each normal Job takes about **95 seconds** to finish.
- No image pull errors, scheduling stalls, retries, or sudden timing variance.
- Timestamps below are **ideal simulations**, not guaranteed controller execution times.

### 3.1. `Allow`: Runs Overlap

```text
Minute     00        01        02        03
Schedule   |         |         |         |
Job A      [================]             (95 seconds)
Job B                [================]
Job C                          [================]

At minute 01: Job A is not done yet; Job B is still created.
```

With `Allow`, active Jobs accumulate whenever runtime exceeds period. If a task takes 10 minutes on a 1-minute schedule, many Jobs can overlap, subject to duration and cluster conditions.

**Appropriate when:** runs are genuinely independent (e.g., non-overlapping data slices or distinct time windows), infrastructure has ample capacity, and the workload is safe for concurrent execution.

**Risk:** if every run executes "read all unprocessed orders and send email," two overlapping Jobs may pick the same orders and send duplicates. Kubernetes does not solve that race condition.

### 3.2. `Forbid`: Skips New Tick While Previous Run Is Active

```text
Minute     00        01        02        03
Schedule   |         |         |         |
Job A      [================]             (finishes after minute 01)
Tick 01              X  SKIPPED
Job B                          [================]
Tick 03                                    X (if Job B is not done)
```

At `12:01`, the `12:00` Job has not completed, so CronJob **does not create a new Job then**. At `12:02`, once no Job is active, the controller can create a new Job on schedule.

**Never interpret `Forbid` as an automatic sequential queue that processes every tick.** Ticks can be dropped. Missed-schedule handling also depends on `startingDeadlineSeconds`, controller state, and when the controller reconciles; do not rely on `Forbid` to ensure 100% schedule coverage.

**Appropriate when:** work must not run concurrently with itself, skipped cycles are acceptable, and the next run simply computes the latest aggregate.

**Risk:** a slow or hung task can cause **many consecutive ticks to be skipped**. Timeouts/deadlines, alerts, and recovery plans are essential.

### 3.3. `Replace`: Replaces Old Job with the New Tick

```text
Minute     00        01        02        03
Schedule   |         |         |         |
Job A      [========X]                     (instructed to stop at minute 01)
Job B                [========X]           (instructed to stop at minute 02)
Job C                          [========X]
```

When the next tick arrives, the controller requests **deletion of active Jobs owned by that CronJob** and creates a new Job. In this 95-second task on a 1-minute schedule, **no run ever gets enough time to finish** unless conditions change.

**Important:** Job/Pod deletion is asynchronous; containers may need `terminationGracePeriodSeconds` to exit, and controller/dataplane latency exists. **`Replace` is not a distributed lock guaranteeing zero overlap between two processes even momentarily.** Never use it instead of locks/transactions when strict mutual exclusion is required.

**Appropriate when:** tasks can be aborted safely without leaving unrecoverable side effects and operators only care about the **freshest** state—for instance, recomputing a cache from scratch.

**Risk:** tasks writing files, processing payments, or running DB migrations cut off mid-flight can corrupt data. Tasks longer than the schedule interval will struggle ever to finish if continually replaced.

## 4. Scope of Concurrency Policy: What It Does NOT Prevent

This is the most frequently overlooked limitation when operating CronJobs:

| Situation | Does CronJob A's `concurrencyPolicy: Forbid` Prevent It? | Explanation |
| --- | --- | --- |
| Two ticks created by CronJob A while old run is unfinished | **Yes, in A's scheduling logic** | Direct scope of the policy |
| CronJob B running the same command against the same DB as CronJob A | **No** | Two CronJobs have independent control loops |
| User creates a manual Job from the CronJob template | **Do not assume it is blocked** | Manual Jobs sit outside the CronJob's schedule/concurrency loop |
| One Job of A with `parallelism: 3` spawning multiple Pods | **No** | That is concurrency **inside a single Job** |
| Running container spawns multiple internal threads | **No** | Kubernetes does not manage business threads inside a process |
| A replica in another cluster running the same schedule | **No** | Concurrency policy applies only within the current cluster/CronJob |
| Two external systems writing to data used by the Job | **No** | Requires transactions, locks, or coordination at the data layer |

If business logic demands **only one system-wide task updates table X**, `Forbid` is merely a schedule-level guard, **insufficient as absolute mutual exclusion**. Consider:

- Database transactions / unique constraints / idempotency keys.
- Distributed leases/locks with expiration and owner fencing if truly needed.
- Work queues with a single consumer group or partitioning to curb contention.
- Batch-window designs with checkpoints and recoverable completion confirmation.

### 4.1. Job `parallelism` and `completions` Are Separate Mechanisms

```yaml
jobTemplate:
  spec:
    parallelism: 3
    completions: 6
    template:
      spec:
        restartPolicy: Never
        containers:
          - name: worker
            image: registry.example.com/team/batch-worker:1.0.0
```

This YAML fragment uses a placeholder image and lacks a real executable. Meaning:

- `parallelism: 3`: the Job may maintain roughly up to three active Pods executing work for **that single Job**, subject to scheduling/resources.
- `completions: 6`: the Job needs six successful completions under Job semantics.
- **CronJob's** `concurrencyPolicy` decides whether to create **the next Job** while this Job is unfinished; it does not replace internal Job parallelism.

**Consequence example:** an `Allow` CronJob every minute where each Job has `parallelism: 3` and three ticks remain active → many Pods can run concurrently across the cluster. Conversely, `Forbid` does not stop three Pods running simultaneously **inside one Job** if the Job template configures it.

## 5. Interactions with Schedules, Deadlines, Retries, and Suspend

`concurrencyPolicy` is only one factor in deciding whether to create/start work.

### 5.1. `schedule`, `timeZone`, and Timing Precision

CronJob uses cron expressions with **minute resolution**, such as:

```yaml
schedule: "*/5 * * * *"
timeZone: "Etc/UTC"
```

This means every five minutes in UTC. `timeZone` is supported on compatible Kubernetes versions; if the API server rejects it, check cluster version/schema and follow environment policies rather than assuming all clusters behave identically.

The CronJob controller reconciles periodically, affected by the API server, control plane, and scheduling latency. Thus **Jobs are not guaranteed to start at second 00**. Ticks can also be missed or rarely trigger more than one Job. **Idempotent task design** with explicit processing windows is mandatory.

### 5.2. `startingDeadlineSeconds`: Bounding Late Starts

When the controller experiences downtime or a tick cannot run on time, `startingDeadlineSeconds` defines **the window during which a delayed Job is still allowed to start**, measured from the scheduled time.

```yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 120
```

Here, a tick delayed more than 120 seconds is no longer eligible under that deadline. Too small a value relative to the controller's check interval can cause ticks to be dropped even when the cluster is healthy; values below ~10 seconds generally clash with the controller's polling cadence.

With `Forbid`, ticks skipped because a prior Job stayed active may be counted as **missed schedules** and evaluated against `startingDeadlineSeconds`. Do not assume the controller queues all missed ticks in order for catch-up; behavior depends on deadlines and reconciliation.

### 5.3. `suspend` Is Not `Forbid`

```yaml
spec:
  suspend: true
```

- `suspend: true` tells CronJob to **pause creating new Jobs for future ticks**, without **terminating already-created running Jobs**.
- `Forbid` does not pause the whole schedule; it only skips ticks while an earlier Job remains active.
- Flipping `suspend` from `true` back to `false` may allow missed ticks to be reconsidered for catch-up per controller/deadline rules; be especially careful when `startingDeadlineSeconds` is unset to avoid unexpected bursts of Jobs.

Therefore, to halt scheduling ahead of maintenance, use `suspend` while checking existing active Jobs; never use `Forbid` as an ad-hoc pause switch.

### 5.4. Retries / `backoffLimit` Are Not New Schedule Ticks

A **Job** can create replacement Pods to retry failures. `backoffLimit` caps retries under Job semantics; `restartPolicy` in the Pod template can be `Never` or `OnFailure` (never `Always` for Job Pods).

```yaml
jobTemplate:
  spec:
    backoffLimit: 2
    activeDeadlineSeconds: 300
    template:
      spec:
        restartPolicy: Never
```

This is a **manifest fragment** with no container specified. It illustrates:

- `backoffLimit: 2`: failure/retry cap managed by the Job controller before marking the Job failed, subject to implementation and Pod failure policies if set.
- `activeDeadlineSeconds: 300`: bounds how long the Job may stay active from start, preventing hung runs.
- `restartPolicy: Never`: failing containers are not restarted in place by kubelet; the Job controller can spawn replacement Pods under backoff.

A retrying Job is still **the same Job**; CronJob continues treating it as unfinished, affecting `Forbid` or `Replace`. Never confuse Job retries with the next CronJob tick.

### 5.5. History Limits and TTL Are Cleanup Policies Only

```yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
```

These two fields cap how many finished/failed Jobs are kept as history. A **finished** Job lingering as an object is not active and **does not block `Forbid`**.

`Job.spec.ttlSecondsAfterFinished` (when included in the Job template) instructs the controller to purge finished Jobs after a delay. History cleanup avoids object bloat, yet **solves nothing for concurrency**, leaves external database side effects untouched, and can purge logs/Events before inspection unless shipped centrally.

## 6. Resource Costs and Impact on Other Workloads

Suppose each batch Pod requests `requests.cpu: 500m`, `requests.memory: 512Mi`, and takes 4 minutes on a 1-minute CronJob.

| Case | Ideal Steady-State Active Jobs | Impact |
| --- | --- | --- |
| `Allow` | Roughly 4 overlapping runs (subject to duration and controller) | CPU/memory requests multiply; DB/API hit concurrently |
| `Forbid` | One Job of that CronJob at a time | Skips incoming ticks while prior is active; higher output latency |
| `Replace` | Controller strives to replace old Job with new Job | 4-minute Jobs may be continually killed before finishing |

Numbers are **illustrative**, not scheduling guarantees. With `Allow`, per-Job `parallelism` compounds pressure further. When capacity runs short:

1. Pods stay `Pending` due to insufficient CPU/RAM or quota.
2. Jobs stretch longer waiting for scheduling, increasing tick overlap.
3. More Jobs spawn more Pending Pods, straining the control plane and muddying visibility.
4. When a node autoscaler adds nodes, queued Pods can schedule all at once, spiking downstream databases or external services.

**`concurrencyPolicy` does not replace quotas, resource requests/limits, capacity planning, or rate limits on external systems.** Even a `Forbid` task running one Pod can fail due to heavy database queries.

### 6.1. Lock Contention, Deadlocks, and Shared Resources

Multiple concurrent Jobs can:

- Write to the same object in object storage and overwrite each other.
- Hit table locks in a database, increasing lock wait and transaction timeouts.
- Send duplicate emails/webhooks by pulling the same pending list.
- Flood external APIs past rate limits.
- Access the same PVC path under unsupported access modes or corrupt data.

If work must happen effectively once, combine run identifiers, transactions, and durable state tracking. Never treat "active Jobs = 1" as proof of exactly-once business completion.

## 7. Hands-On: Observing All Three Policies with a 95-Second Task

This lab runs a CronJob every minute where each Job logs and runs `sleep 95`. That lets you directly witness `Allow` creating overlapping Jobs, `Forbid` skipping ticks, and `Replace` terminating the older Job. This exercise **touches no databases, writes no external data, and requires no elevated node privileges**.

**Prerequisites:** a test cluster, `kubectl` pointed to the right context, rights to create namespaces/CronJobs/Jobs/Pods and read logs/Events, and nodes able to pull `busybox:1.36`. Never run in a production namespace. Because CronJobs run by the minute asynchronously, exact observations depend on start timing and cluster health.

### 7.1. Prepare a Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace cron-concurrency-lab
kubectl auth can-i create cronjobs.batch -n cron-concurrency-lab
kubectl auth can-i list jobs.batch -n cron-concurrency-lab
kubectl auth can-i get pods/log -n cron-concurrency-lab
```

If `cron-concurrency-lab` already exists, verify who owns it; use another isolated namespace if needed and update commands consistently. Never assume permission to delete a shared namespace.

### 7.2. Manifest `cron-overlap.yaml`

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: overlap-demo
  labels:
    app: cron-overlap-demo
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Allow
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    metadata:
      labels:
        app: cron-overlap-demo
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 180
      template:
        metadata:
          labels:
            app: cron-overlap-demo
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: worker
              image: busybox:1.36
              imagePullPolicy: IfNotPresent
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "START pod=$POD_NAME time=$(date -u +%H:%M:%S)"
                  sleep 95
                  echo "DONE pod=$POD_NAME time=$(date -u +%H:%M:%S)"
              env:
                - name: POD_NAME
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.name
              resources:
                requests:
                  cpu: 20m
                  memory: 16Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
              securityContext:
                allowPrivilegeEscalation: false
                capabilities:
                  drop: ["ALL"]
```

**Design choices:**

- `schedule: "* * * * *"` triggers at every minute; `timeZone` sets UTC.
- `concurrencyPolicy: Allow` is the starting state to intentionally observe overlapping Jobs.
- `sleep 95` outlasts the 60-second tick interval; on a healthy cluster, two Jobs will briefly stay unfinished together.
- `backoffLimit: 0` avoids noisy retries on failures in the lab, keeping ticks clear.
- `activeDeadlineSeconds: 180` caps hung Jobs, though it does not turn `Replace` into a completion guarantee.
- `automountServiceAccountToken: false` and restricted container privileges suit scripts needing no Kubernetes API calls.
- `jobTemplate.metadata.labels` filters **Jobs**, while `jobTemplate.spec.template.metadata.labels` filters **Pods** with the same label.
- `successfulJobsHistoryLimit` and `failedJobsHistoryLimit` keep a few Jobs for inspection, though older ones are gradually purged by the controller.

This is a configuration observation lab, not a real data-processing job. `date -u` prints container clock time; both it and CronJob ticks rely on system clocks and must not be used alone for millisecond-level event inference.

### 7.3. Dry-Run and Apply

```bash
kubectl -n cron-concurrency-lab apply --dry-run=server -f cron-overlap.yaml
kubectl -n cron-concurrency-lab apply -f cron-overlap.yaml

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab describe cronjob overlap-demo
```

`--dry-run=server` catches schema/admission errors, yet **does not prove** the scheduler will spawn Jobs on time or apps will succeed. If an older Kubernetes cluster lacks `timeZone` support, check API version and omit that field in the lab manifest if appropriate.

### 7.4. Observe `Allow`

```bash
# View CronJob-created Jobs via jobTemplate labels
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide

# View Pods, nodes, and status; updates over time
kubectl -n cron-concurrency-lab get pods \
  -l app=cron-overlap-demo -o wide

# Watch new Jobs; press Ctrl+C to stop
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo --watch
```

After a couple of ticks, you should see a new Job appear while the prior Job is still active. Stop `--watch` with Ctrl+C, grab a real Job name from `kubectl get jobs`, then inspect:

```bash
# Replace JOB_NAME with an actual name from get jobs
kubectl -n cron-concurrency-lab describe job JOB_NAME
kubectl -n cron-concurrency-lab logs job/JOB_NAME
```

Sample successful log of a similar Job:

```text
START pod=overlap-demo-... time=12:00:01
DONE pod=overlap-demo-... time=12:01:36
```

**This is illustrative output**, not actual logs from your cluster. Job/Pod names, timestamps, and run counts will differ.

### 7.5. Switch to `Forbid` and Observe Skipped Ticks

```bash
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"concurrencyPolicy":"Forbid"}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo \
  -o jsonpath='{.spec.concurrencyPolicy}{" active="}{.status.active[*].name}{" last="}{.status.lastScheduleTime}{"\n"}'

kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab describe cronjob overlap-demo
```

Changing the policy **does not immediately cancel Jobs already created under `Allow`**. If multiple unfinished Jobs existed before patching, `Forbid` continues blocking new runs until all active ones finish. Observe across several ticks for clear evidence.

When a tick arrives while the previous Job is still active, **no new Job appears for that tick**; Events/`lastScheduleTime` and Job counts confirm this. **Do not treat a missing Job at a given minute as a controller bug** without first checking schedule, timezone, policy, and prior active Jobs.

### 7.6. Switch to `Replace` and Observe Job Interruption

```bash
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"concurrencyPolicy":"Replace"}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab get pods \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab get events \
  --sort-by=.metadata.creationTimestamp
```

With a 1-minute schedule and a 95-second script, the older Job gets deleted/replaced when the next tick arrives. Logs may show only `START` with **no `DONE`**, because the process was terminated before finishing.

**Do not treat `Replace` as a guarantee of "atomically canceling and releasing locks/transactions."** While a Pod terminates, external side effects may still be settling; production apps need proper shutdown, cancellation, and idempotency.

### 7.7. Return to `Allow` or Suspend Schedule

Once finished observing, prevent the CronJob from spawning more runs during cleanup:

```bash
# Pause new scheduled runs; does not stop existing Jobs
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo
```

To compare `Allow` again after completing the exercise, you can restore `concurrencyPolicy: Allow` and `suspend: false` intentionally. Note that **unsuspending** can trigger evaluation of missed ticks, especially without `startingDeadlineSeconds`; only re-enable schedules in controlled environments.

### 7.8. Safe Cleanup

First delete only the exercise CronJob:

```bash
kubectl -n cron-concurrency-lab delete cronjob overlap-demo
```

Deleting the CronJob normally deletes child Jobs/Pods via dependency/garbage collection, though cleanup is **asynchronous**. Verify:

```bash
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo
kubectl -n cron-concurrency-lab get pods -l app=cron-overlap-demo
```

Delete the namespace only if **you created it solely** for this lab and confirmed no other resources/data exist:

```bash
kubectl delete namespace cron-concurrency-lab
```

Never run `Replace` or delete namespaces on shared clusters where CronJobs perform critical data work.

## 8. Analyzing a Real System: Report Aggregation and Emailing

Suppose an organization runs a CronJob generating sales reports every 10 minutes. Each run takes 2 to 15 minutes depending on data volume.

### 8.1. Choosing `Allow`

Pros: every tick is permitted to spawn on schedule under normal conditions. Risks:

- Two Jobs read the same report window and generate duplicate outputs.
- Both send emails to the same recipient list, causing duplicates.
- Overlap spikes CPU/DB load, making **every Job run slower** and increasing further overlap.

If `Allow` is necessary, give each run a distinct **processing window** (from–to timestamps), write results under unique keys, and use idempotency keys to stop duplicate sends.

### 8.2. Choosing `Forbid`

A 15-minute run skips the 10-minute tick while active. This is **acceptable** if the subsequent cumulative report covers all remaining data.

However, if each run only handles "data strictly from one 10-minute window" and skipping a tick drops data, plain `Forbid` **fails completeness**. You need a backlog/checkpoint design: each Job run scans all **unprocessed** windows rather than solely the current tick's window.

### 8.3. Choosing `Replace`

A 15-minute run is almost guaranteed to be killed before finishing when the 10-minute tick hits. If the task builds report files and already sent half the emails, output ends up partial, missing, or duplicated on retries.

Use `Replace` only if work can be aborted safely without per-tick persistence—such as refreshing a cache snapshot that can restart cleanly from scratch with no user impact.

### 8.4. A More Reliable Design

Depending on business goals, you can:

1. Use CronJob to emit a **trigger** or sweep for unprocessed windows.
2. Enqueue windows to process in a database/queue with a **unique key**.
3. Have workers process with checkpoints, bounded retries, and idempotency.
4. Decouple **business success** from "Pod exit 0"; verify data committed.
5. Monitor backlog, processing duration, and missed windows—not just Job counts.

That way, even if a schedule tick is delayed, a Job restarts, or the controller duplicates a run, the system retains a single source of truth for recovery.

## 9. Monitoring: What to Measure to Spot Dangerous Overlap?

| Signal | Why It Matters | Action When Abnormal |
| --- | --- | --- |
| Active Jobs per CronJob | Detects overlap accumulation under `Allow` | Compare Job duration, check capacity and concurrency limits |
| CronJob `status.lastScheduleTime` | Shows last tick recorded by controller | Compare with current time, timezone, `suspend`, and Events |
| `status.lastSuccessfulTime` (if available) | Tracks most recent successful completion | Alert if stale past SLA; never rely solely on schedule time |
| Failed Jobs / `backoffLimit` / `activeDeadlineSeconds` | Reveals errors or hung tasks | Check Events, Pod logs, retry behavior |
| Job runtime (p50/p95/p99) | Compare against cron interval to forecast overlap | Adjust cadence, optimize task, or switch concurrency policy |
| CPU/memory requests, throttling, OOMKilled | Shows if overlap degrades the cluster | Size capacity and set proper limits |
| DB errors, lock waits, API 429s, queue lag | Measures pressure outside the Pod | Rate limit, lock/idempotency, backpressure |
| Duplicate or skipped records/windows | Measures business correctness | Checkpoints, unique constraints, reconciliation jobs |
| Business processing success rate | Job `Complete` may not prove business outcome | Add commit verification and business metrics |

### 9.1. Essential Operational Commands

```bash
# CronJob spec, status, and Events
kubectl -n cron-concurrency-lab get cronjob overlap-demo -o yaml
kubectl -n cron-concurrency-lab describe cronjob overlap-demo

# Lab Jobs
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo -o wide

# Job execution Pods and status per node
kubectl -n cron-concurrency-lab get pods -l app=cron-overlap-demo -o wide

# Events sorted by timestamp
kubectl -n cron-concurrency-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Inspecting a specific Job:

```bash
kubectl -n cron-concurrency-lab describe job JOB_NAME
kubectl -n cron-concurrency-lab logs job/JOB_NAME
```

Replace `JOB_NAME` with an actual name from `get jobs`. If Jobs/Pods have already been cleaned up, logs may be gone from the cluster; production relies on centralized logging and historical metrics.

`status.lastScheduleTime` does not mean **business processing completed**; even `Job Complete` does not prove external data committed properly unless verified by the application.

## 10. Common Errors and Triage

| Symptom | Common Cause | Checks / Remediation |
| --- | --- | --- |
| `concurrencyPolicy: Forbid` CronJob misses many runs | Prior Job runs too long; interval shorter than duration | Check active Jobs, runtime, schedule, Events, missed schedules |
| `Allow` creates many Pending Jobs concurrently | Insufficient node capacity, ResourceQuota, taints, image pulls | Check Pod Events, requests/limits, quotas, scheduling |
| `Replace` prevents any Job from finishing | Every run needs longer than the cron interval | Widen interval, change policy, optimize task, or add checkpoints |
| Two tasks still write DB simultaneously despite `Forbid` | Another CronJob/manual Job/external worker exists; `Forbid` is not a global lock | Find all writers; enforce locking/idempotency at the data layer |
| No new Jobs despite zero active Jobs | `suspend: true`, schedule not due, wrong timeZone, RBAC/quota/API controller issue | `describe cronjob`, schedule, timeZone, Events, permissions |
| Jobs delayed past deadline | `startingDeadlineSeconds` too short or busy control plane | Compare schedule with deadline; tune to SLA |
| Job Failed yet CronJob spawns the next tick | `backoffLimit` or Job deadline failed the Job | Read Job conditions/logs; CronJob keeps scheduling |
| New tick created a Job, yet Pod does not run | Scheduling/image/volume/Secret error | `describe job`, `describe pod`, Events |
| One Job has multiple Pods despite `Forbid` | `parallelism` or retries **within the same Job** | Check Job spec, `ownerReferences`, and Pod count |
| Unexpected burst of Jobs right after unsuspending | Missed ticks re-evaluated against deadline | Check `startingDeadlineSeconds`, schedule, Events |
| Replaced run still caused external side effects | `Replace` does not atomically cancel external transactions/requests | Use cancellation and idempotency/transactions |
| Old Job logs missing | History limit/TTL/GC removed Jobs/Pods | Check centralized logs/metrics, release audits |

### 10.1. Ordered Debugging Workflow

1. **Context and namespace:** ensure you are inspecting the right CronJob.
2. **Spec:** confirm `schedule`, `timeZone`, `concurrencyPolicy`, `suspend`, `startingDeadlineSeconds`.
3. **CronJob status/Events:** inspect active Job refs and recent schedules.
4. **Job:** check `active`, `succeeded`, `failed`, conditions, `parallelism`, `completions`, backoff/deadline.
5. **Pod:** Events, scheduling, image pull, Secrets, resources, logs, and container exit codes.
6. **Application/data:** verify commits, check for duplicates or missing data.
7. **Policy and capacity:** adjust concurrency policy, deadlines, or interval only after understanding actual behavior.

### 10.2. Distinguishing Policy-Skipped Runs from Job-Creation Errors

**No new Job appearing** has several causes:

- `Forbid` intentionally skipped a tick while an earlier Job remained unfinished.
- `suspend` paused the controller from scheduling new ticks.
- The tick fell outside `startingDeadlineSeconds`.
- The controller has not reconciled yet or missed schedules.
- Admission/quota/RBAC blocked Job creation.

Check Events and context before acting. If a critical business schedule was missed, never blindly spawn a manual catch-up Job with `kubectl create job` until confirming it is safe to rerun; the task might have already produced side effects even if Kubernetes no longer holds the object.

## 11. Designing for Correctness: At-Least-Once and Idempotency

Kubernetes CronJob is not an **end-to-end exactly-once** mechanism for business data. Under failure conditions, the controller can spawn more than one Job for the same expected time or skip a tick. Additionally, Pods/Jobs can retry, drop connections, or complete side effects before reporting success.

### 11.1. Idempotency Keys per Processing Window

Example daily sales sync:

```text
idempotency_key = "sales-report:2026-11-29"
```

Ideally, the application:

1. Selects a **fixed data-window identifier**, rather than simply using container startup time.
2. Atomically checks/marks status by unique key inside a transaction.
3. If the key already succeeded, treats repeated runs as no-ops without extra side effects.
4. If interrupted mid-way, leaves a recoverable checkpoint rather than marking "processed" prematurely.
5. Emits metrics on pending/failed/completed windows and alerts appropriately.

This design mitigates risks from `Allow`, `Replace`, retries, and manual Job launches.

### 11.2. Handling Stop Signals Under `Replace`

For interruptible workloads:

- Catch termination signals (typically SIGTERM) in the main process and stop picking up new work.
- Commit or roll back transactions cleanly; persist checkpoints if allowed.
- Never ack queue messages before durable side effects finish.
- Set `terminationGracePeriodSeconds` to match expected shutdown duration, remembering Pods can be force-killed after the grace period.
- Test interrupting mid-write, not just happy-path runs.

**Never assume the process will always run its shutdown handler**: nodes can fail abruptly, containers can get `OOMKilled`, or users can force-delete Pods. Checkpoints/idempotency remain vital even with shutdown handlers.

### 11.3. Choosing a Policy by Business Requirement

| Business Requirement | Starting Policy Choice | Additional Conditions |
| --- | --- | --- |
| Multiple independent windows, all must run | `Allow` may fit | Clear partitioning, capacity bounds, idempotency, backlog tracking |
| Only latest snapshot needed; skipping overlap OK | `Forbid` may fit | Sensible deadline, missed-run alerts |
| Only current calculation matters; old runs safe to abort | `Replace` may fit | Cancellation/cleanup, no partial data corruption |
| Work must have strictly one business effect | **No policy alone suffices** | Transactions, unique keys, locks/leases, or queue protocols |
| Jobs routinely take far longer than the interval | Redesign schedule/pipeline | Optimize task, batch, split into queue/workers, checkpoints |

## 12. Production CronJob Operations Checklist

1. **Define each run's objective:** cover every window, keep only latest snapshot, or accept skipped ticks?
2. **Measure task duration:** p50/p95/p99 versus cron interval; never pick a policy by job name alone.
3. **Set concurrency policy intentionally:** explicitly declare `Allow`/`Forbid`/`Replace` in manifests rather than relying on defaults silently.
4. **Lock down timezone and schedule:** configure `timeZone` on supporting clusters, test DST/holidays if relevant, and expect minor controller skew.
5. **Set sensible bounds:** `startingDeadlineSeconds`, `activeDeadlineSeconds`, `backoffLimit`, requests/limits, and queue rates.
6. **Protect data:** idempotency, transactions, checkpoints, unique keys; never treat concurrency policy as a system-wide lock.
7. **Define cancellation semantics:** with `Replace`, test SIGTERM/graceful shutdown and avoid uninterruptible tasks like destructive migrations.
8. **Monitor business metrics too:** active Jobs, last success, missed ticks, backlogs, data outcomes, latency, and dependency errors.
9. **Enforce least-privilege RBAC/Secrets:** Job Pods need scoped ServiceAccounts/Secrets in their namespace; avoid `cluster-admin` for batches.
10. **Clean history carefully:** tune `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` or TTL while archiving logs/metrics externally.
11. **Test under realistic load:** simulate slow Jobs, resource-starved nodes, network faults, retries, unsuspends, and controller outages.
12. **Maintain a late-run runbook:** who is authorized to launch backfill Jobs, what checks prevent duplicate side effects, and when to pause the schedule?

## 13. Self-Check Questions

1. Does `concurrencyPolicy` live under `CronJob.spec` or `Job.spec`? What is its default value?
2. A CronJob runs every minute and each Job takes 95 seconds. Predict the difference among `Allow`, `Forbid`, and `Replace` over several minutes.
3. Why does `Forbid` not guarantee missed ticks are caught up in sequence?
4. Does `Replace` guarantee two processes never coexist even for a brief moment? Why or why not?
5. Two CronJobs write to the same database. Does `Forbid` on the first CronJob block the second CronJob?
6. A `Forbid` CronJob creates a Job with `parallelism: 3`. Can three Pods run concurrently within that single Job?
7. At which control layer do `backoffLimit` and `parallelism` differ from `concurrencyPolicy`?
8. Why does a finished Job still retained under `successfulJobsHistoryLimit` not block `Forbid`?
9. Does `suspend: true` delete running Jobs? What risk exists when re-enabling the schedule?
10. How does changing `startingDeadlineSeconds` affect how the controller handles a late schedule tick?
11. Why is monitoring `Job Complete` alone insufficient to confirm reports/emails ran strictly once?
12. If `Replace` prevents any Job from finishing because runs take 10 minutes on a 1-minute schedule, what design alternatives exist?
13. A Job shows a Pending Pod. Can you conclude the `Forbid` policy is broken? What should you check?

**Answer hints:** (1) `CronJob.spec.concurrencyPolicy`, defaults to `Allow`. (2) `Allow` overlaps; `Forbid` skips ticks while prior Job is active; `Replace` requests deleting the old Job and starting a new one. (3) Ticks can count as missed and are subject to deadlines/reconciliation without a FIFO queue. (4) No; deletion/termination is asynchronous and external side effects remain unlocked. (5) No, policy applies only to Jobs of the same CronJob. (6) Yes, if Job spec and scheduling allow. (7) Backoff/parallelism belong to Job; concurrency policy belongs to CronJob. (8) Finished Jobs are no longer active. (9) No; unsuspending can evaluate missed ticks subject to deadline. (10) Caps how late a Job may still start. (11) Must verify transactions/idempotency and business outputs. (12) Increase interval, change policy, optimize workload, split tasks, or add checkpoints. (13) Not yet; check scheduling/quotas/images/volumes/Events, active Jobs, and CronJob schedule.

**Takeaway:** **`Allow` permits overlap, `Forbid` skips ticks while an older Job remains active, and `Replace` replaces the old Job with a new run.** They control only **Jobs of the same CronJob** and do not guarantee exactly-once data processing. In operations, evaluate **Job duration → schedule interval → retry/parallelism → capacity → data side effects → observability and recovery** together before committing to a policy.
