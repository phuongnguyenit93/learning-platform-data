# Cleaning Up Finished Jobs with TTL and Managing Output Data

Suppose an e-commerce application runs a nightly **Job** to export order reports. The Job succeeds, prints a few log lines, and generates a report file. After several months, thousands of completed Jobs and Pods still linger in the Kubernetes API; the operations team wants to clean them up automatically. An engineer adds `ttlSecondsAfterFinished: 3600` to the manifest, only to discover the next day that logs and the report file can no longer be retrieved from the old Pod. Did TTL work properly, or did the system lose data?

**Job TTL is a Kubernetes resource cleanup policy after a Job finishes, not an output data retention policy.** A sound design separates **execution resources** (Jobs, Pods), **operational logs**, **business outputs**, and **completion evidence**. Each requires its own lifecycle.

This lesson belongs to the **Jobs and CronJobs** chapter, building on Pods, Deployments, Services, networking, storage, scheduling, RBAC, and workload monitoring. The focus is operating finite workloads toward **desired state**, cleaning up resources safely without accidentally deleting needed outputs or losing diagnostic visibility.

After this lesson, you will be able to:

- Explain how `spec.ttlSecondsAfterFinished` behaves for **Complete** and **Failed** Jobs.
- Identify which resources are deleted when a Job is removed and why Pod logs are not long-term storage.
- Distinguish Job TTL from CronJob `successfulJobsHistoryLimit` and `failedJobsHistoryLimit`.
- Design storage for files, reports, transaction outcomes, and audit trails independent of the Pod/Job lifecycle.
- Deploy a Job with TTL, capture logs before cleanup, observe Job/Pod disappearance, and troubleshoot cases where Jobs are not deleted.
- Assess the impact of retries, repeated runs, mid-flight failures, RBAC, PVCs, and security policies on output data.

## 1. Jobs, Pods, and Task Outputs Are Three Distinct Concepts

A **Job** expresses finite work that runs until enough successful completions are achieved, typically a batch task like exporting reports, syncing data, or running migrations. The Job controller creates and monitors execution Pods. When the work finishes, Job status updates; Kubernetes does not automatically delete every finished Job immediately by default.

A **CronJob**, by contrast, defines a schedule for creating Jobs. For example, schedule `0 2 * * *` spawns a Job each day at the appropriate time in the configured timezone. A CronJob does not run containers directly; it creates a **Job**, which in turn creates **Pods**.

~~~mermaid
flowchart TD
    CR["CronJob<br/>Schedule"] -->|Schedule due| J["Job<br/>Finite workload"]
    J --> P["Execution Pod<br/>Container running program"]
    P --> L["stdout/stderr<br/>Container logs"]
    P --> F["Temporary files on Pod filesystem"]
    P --> E["Durable outputs<br/>PVC, object storage, database..."]
    J --> T["TTL-after-finished controller"]
    T -->|TTL expired| X["Delete Job and clean up owned Pods"]
    X -.->|"Not an output retention mechanism"| E
~~~

In this diagram, the path from the Pod to durable storage **only exists if the program actually writes data there**. Kubernetes does not automatically copy container files to object storage or PVCs.

### 1.1. What Can a Successful Task Leave Behind?

| Category | Example | Where Data Typically Lives | How Should It Be Protected? |
| --- | --- | --- | --- |
| **Control state** | Job `Complete`, success/failure counts, Pod `ownerReferences` | Kubernetes API/etcd | Monitor metrics, events, and audit if long retention is required |
| **Execution logs** | `stdout`/`stderr` lines, stack traces, runtime duration | Node logging system and/or centralized logging platform | Centralized log collection with controlled retention |
| **Temporary files** | `/tmp/report.csv`, `emptyDir`, scratch data | Container filesystem or ephemeral Pod volume | Never treat as durable data; export before the Pod vanishes |
| **Business output** | CSV reports, synced data, imported records | Object storage, database, PVC where appropriate | Commit/validate, persist, back up, enforce permissions, test restores |
| **Evidence / audit** | Job ID, data type, version, checksum, completion timestamp | Governance database or dedicated audit store | Structured metadata, traceability, tamper resistance per needs |

A `Complete` Job **only proves that the completion criteria observed by the controller were met**. If a data-processing script hits an error yet still exits with `0`, Kubernetes treats the Job as successful even if the report is empty or the upload was incomplete. Conversely, the program might upload successfully and crash before recording completion, causing a retry to create duplicate output.

## 2. Job Lifecycle: Active, Complete, Failed

A Job may have Pods that are running, finished, or failed. The controller uses Pod states, Job conditions, and parameters like `completions`, `parallelism`, `backoffLimit`, and `activeDeadlineSeconds` to drive progress.

Example for a standard Job:

~~~text
Job created
    |
    v
Job Active → Pod Pending/Running
    |
    +-- Container exits 0 ------------------> success
    |                                         |
    |                                         v
    |                                    Job Complete
    |
    +-- Container exits non-zero → retry if permitted
                                              |
                                              v
                                         Job Failed

Job reaches terminal condition (Complete or Failed)
    |
    +-- No TTL: typically stays in API until deleted otherwise
    |
    +-- With TTL: begins counting time until eligible for cleanup
~~~

### 2.1. Do Not Confuse Job Failed with Pod Failed

A Pod running the task may fail while the Job is **still retrying**. At that point, the Job does not yet necessarily hold the terminal `Failed` condition. `ttlSecondsAfterFinished` **does not count from the first Pod failure**; it relates to when the Job reaches its terminal state.

Key fields to know:

| Field | Scope | Meaning |
| --- | --- | --- |
| `spec.completions` | Job | Desired number of successful completions in the corresponding Job mode |
| `spec.parallelism` | Job | Maximum Pods the Job tries to run concurrently under normal conditions |
| `spec.backoffLimit` | Job | Retry limit before the Job is considered failed per controller rules |
| `spec.activeDeadlineSeconds` | Job | Active runtime limit for the Job; distinct from post-finish retention |
| `spec.ttlSecondsAfterFinished` | Job | Seconds to keep the Job **after reaching a terminal condition** before becoming eligible for cleanup |
| `status.conditions` | Job status | Conditions such as `Complete`, `Failed` with timestamps/messages |

Notably, `activeDeadlineSeconds: 300` and `ttlSecondsAfterFinished: 3600` run on **different clocks**. The first limits active work duration; the second governs when a finished Job becomes eligible for deletion.

### 2.2. Completion Does Not Mean Data Is Safe

The `Complete` condition normally appears once the controller confirms the required number of successful Pods has been reached. Kubernetes does not verify:

- Whether the report has all expected rows and a valid checksum.
- Whether the file reached external storage outside the cluster.
- Whether the business transaction committed and can be queried.
- Whether data is encrypted, backed up, or meets retention rules.
- Whether downstream consumers read/acknowledged the report.

These checks must live in application logic, output publishing workflows, and monitoring. **Never use `Succeeded=1` on a Job as the sole proof of business success.**

## 3. How Does TTL-After-Finished Work?

Kubernetes includes a **TTL-after-finished controller** that watches finished Jobs carrying `spec.ttlSecondsAfterFinished`. This field is a **non-negative** integer of seconds measured from when the Job reaches `Complete` or `Failed`.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-once
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo report-finished"]
~~~

With this manifest, once the Job reaches a terminal state, **roughly one hour later** it becomes eligible for deletion by the controller. Deletion **is not guaranteed down to the exact second**, as the controller must reconcile, the API experiences load, and finalizers or control-plane/network glitches may occur.

### 3.1. Timeline of a Successful Job

Suppose `ttlSecondsAfterFinished: 600`:

~~~text
10:00  Job is created
10:01  Pod starts running
10:04  Container finishes and Job transitions to Complete
10:04  600-second TTL countdown begins
10:14  Job becomes eligible for deletion
10:14+ Controller processes Job deletion and garbage-collects owned Pods
~~~

If at 10:10 you ask "why is the Completed Pod still here?", the answer is **TTL has not expired**. If at 10:14:01 the Job is still there, do not immediately assume the controller is broken: cleanup can lag slightly.

**TTL applies to both `Complete` and `Failed` Jobs.** This is crucial: failed Jobs can also be cleaned up quickly, causing logs and diagnostic evidence to disappear unless collected beforehand.

### 3.2. Common Configuration Cases

| Configuration | Behavior |
| --- | --- |
| No `ttlSecondsAfterFinished` | TTL controller does not auto-delete the Job under this policy; CronJob history, users, or other controllers may still delete it |
| `ttlSecondsAfterFinished: 0` | Job is eligible for deletion **immediately upon finishing**; very hard to inspect logs manually |
| `ttlSecondsAfterFinished: 600` | Job eligible for cleanup 10 minutes after completion/failure |
| `ttlSecondsAfterFinished: 86400` | Job eligible for cleanup after 24 hours |
| TTL added to an **already finished** Job | Deadline is evaluated from when the Job finished; if already past due, the Job may be cleaned up almost immediately |
| TTL adjusted after Job finished | May shift eligibility time, but cannot rescue a Job the controller already started deleting |

**Do not confuse TTL with a running Pod's lifetime limit.** A Job with `ttlSecondsAfterFinished: 30` that runs for 2 hours **is not stopped after 30 seconds**; the TTL clock only starts after the Job finishes.

### 3.3. Why Be Careful Adding TTL to Existing Jobs?

If a Job reached `Complete` yesterday and you now patch `ttlSecondsAfterFinished: 300`, the elapsed time since finishing already exceeds 300 seconds. The Job may **become immediately eligible for deletion** upon update, rather than staying around for another five minutes.

When applying policies in bulk:

1. Inventory finished/failed Jobs still needed for audits or investigations.
2. Collect logs and outputs beforehand.
3. Determine proper retention and data ownership.
4. Apply TTL deliberately and observe garbage collection.
5. Never rely on editing TTL as a "storage lock" once deletion has already begun.

## 4. What Does TTL Actually Delete?

When the TTL controller decides to clean up a Job, it deletes the **Job** object. **Dependent Pods** created by the Job normally have an `ownerReference` pointing to the Job, so Kubernetes garbage collection cleans them up via the appropriate deletion flow.

~~~mermaid
flowchart TD
    A["Job Complete / Failed"] --> B["ttlSecondsAfterFinished expires"]
    B --> C["TTL controller requests Job deletion"]
    C --> D["Garbage collector cleans up dependent Pods"]
    D --> E["Pod logs no longer accessible via API as before"]
    C -.->|"Not deleted by default ownership"| F["Object storage / Database / Standalone PVC"]
    C -.->|"Not stored automatically"| G["Centralized logs / Reports / Audit"]
~~~

### 4.1. Default Cleanup Scope

| Component | When Job Is Deleted by TTL | Notes |
| --- | --- | --- |
| Job object | Deleted when processed by controller per API deletion flow | Conditions/status are no longer queryable in the API |
| Pods owned by the Job | Normally deleted by garbage collector via `ownerReferences` | Subject to delay, finalizers, or propagation rules |
| Pod logs inside Kubernetes | No longer reliably accessible via `kubectl logs` once Pod is deleted | Dedicated logging systems retain logs independently if already shipped |
| Files in container writable layer | Not durable storage once container/Pod is cleaned up | Never use for reports that must be kept |
| `emptyDir` | Data is bound to Pod lifecycle and lost when Pod is removed | Container restart in same Pod differs from Pod deletion |
| Standalone PVC | **Not automatically deleted by Job TTL merely because a Pod mounted it** | May be deleted by other operations/policies; verify ownership and reclaim policy |
| External object storage / database | Not automatically deleted by Job TTL | Retention, lifecycle, backups, and access are managed by those systems |
| Standalone ConfigMap/Secret | Not deleted with the Job merely because the Job read them | Resources carrying actual `ownerReferences` may be garbage-collected with their owner |

**Important:** this describes standalone resources and Job-owned Pods under normal configuration. If an `ownerReference` was manually attached from another resource to the Job, or a custom controller/operator cleans it up, its lifecycle may differ. Inspect `metadata.ownerReferences` and active policies—never assume "the Job used this resource" means TTL keeps or deletes it.

### 4.2. Cleaning Up a Job Is Not Cleaning Up Business Data

Report-generation Job example:

~~~text
Job report-2026-11-29
  ├── Computing Pod
  │    ├── stdout: "rows=1425"
  │    └── /tmp/report.csv
  └── May export to:
       s3://example-bucket/reports/2026-11-29/report.csv
       or PVC: /reports/2026-11-29/report.csv
       or Database: report_exports(id, path, checksum, status)
~~~

These addresses are **illustrative examples**, not real storage locations. If the program only writes `/tmp/report.csv`, the report risks being lost when the Pod is cleaned up. If the program uploads the file and confirms success before exiting `0`, TTL can delete the Job without affecting the exported report.

The converse also holds: deleting the Job **does not clean up old reports in object storage**, so separate retention/lifecycle rules are needed if outputs should expire over time.

## 5. Placing TTL Correctly in Job YAML

The TTL field belongs under `Job.spec`, **not** under `Pod.spec` or `Job.spec.template.spec`.

A complete runnable Job using BusyBox:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: export-demo
  labels:
    app: export-demo
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  ttlSecondsAfterFinished: 900
  template:
    metadata:
      labels:
        app: export-demo
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "export-start $(date -u)"
              sleep 3
              echo "export-success rows=42"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Meaning:

- `completions: 1`: requires one successful completion.
- `parallelism: 1`: target concurrent Pods is one under normal conditions, **not an absolute exactly-once guarantee** across all failure/recovery modes.
- `backoffLimit: 2`: retry limit tracked by the controller.
- `ttlSecondsAfterFinished: 900`: Job becomes eligible for cleanup 15 minutes after finishing.
- `restartPolicy: Never`: Job Pods allow `Never` or `OnFailure`; `Never` normally creates a new Pod per retry, making observation easier.
- `resources`: CPU/memory requests and limits help scheduling and resource governance; tune for real workloads.

Verify before applying:

~~~bash
kubectl config current-context
kubectl -n YOUR_NAMESPACE auth can-i create jobs
kubectl -n YOUR_NAMESPACE apply --dry-run=client -f export-demo.yaml
~~~

In these commands, `YOUR_NAMESPACE` is your actual test namespace and `export-demo.yaml` is the saved filename. Client dry-run catches basic formatting issues, but does not replace API server admission and permission checks.

### 5.1. Is TTL a Tool to Stop Long-Running Jobs?

No. To bound runtime, use `activeDeadlineSeconds`:

~~~yaml
spec:
  activeDeadlineSeconds: 1200
  ttlSecondsAfterFinished: 900
~~~

If the Job runs active beyond 1,200 seconds, the Job controller can terminate running Pods and mark the Job failed under the deadline condition. **Only after that** does the 900-second TTL begin counting toward cleaning up the finished Job. Deadline failures are important operational signals; capture logs before TTL deletes the evidence.

## 6. CronJob: TTL and History Limits Are Two Separate Mechanisms

CronJob controls **when Jobs are created**, while Jobs manage work to completion. Two configuration groups are often confused:

1. `CronJob.spec.successfulJobsHistoryLimit` and `failedJobsHistoryLimit`: limit **how many past Jobs** per outcome the CronJob keeps.
2. `CronJob.spec.jobTemplate.spec.ttlSecondsAfterFinished`: applies TTL to **each Job created from the template**.

CronJob example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 86400
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reporter
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "scheduled-report $(date -u)"
                  echo "example-output-only"
~~~

This example schedules **02:00 UTC daily**, not 02:00 Vietnam time. `timeZone` is supported on compatible Kubernetes versions; if an older cluster rejects this field, check cluster support and scheduling conventions. In practice, pick an explicit timezone and check daylight saving time effects for the target region.

### 6.1. Comparison Table

| Mechanism | Measured By | Configured At | Example |
| --- | --- | --- | --- |
| Job TTL | Seconds since Job finished | `Job.spec.ttlSecondsAfterFinished` | Complete Job becomes eligible for deletion after 24 hours |
| CronJob success history | Count of old successful Jobs kept | `CronJob.spec.successfulJobsHistoryLimit` | Retain history of three recent successful Jobs per controller |
| CronJob failure history | Count of old failed Jobs kept | `CronJob.spec.failedJobsHistoryLimit` | Retain two recent failed Jobs |
| `activeDeadlineSeconds` | Job execution duration limit | `Job.spec.activeDeadlineSeconds` | Job exceeding 20 minutes may be terminated |
| `concurrencyPolicy` | Relationship across Jobs from the same CronJob | `CronJob.spec.concurrencyPolicy` | `Forbid` avoids starting a new tick while prior Job still runs |
| `startingDeadlineSeconds` | Lateness limit for scheduled runs | `CronJob.spec.startingDeadlineSeconds` | Skip a schedule missed past the allowed window |

**History limits count quantity; TTL measures elapsed time.** When both are configured, whichever triggers first can delete the Job. For instance, a Job that finished 30 minutes ago may be purged by the history controller before its 24-hour TTL expires if many newer CronJob runs occur.

### 6.2. History Limit Defaults

In typical Kubernetes CronJob configurations, if omitted:

- `successfulJobsHistoryLimit` defaults to **3**.
- `failedJobsHistoryLimit` defaults to **1**.

Setting `0` tells the CronJob to clean up Jobs of that outcome category instead of keeping finished copies. This is not "long-term log storage"; deleting historical Jobs makes reading old Pods/logs through Kubernetes difficult.

**CronJob history limits do not guarantee strictly N Jobs exist at every instant**: the controller acts asynchronously, active Jobs may exist, and permissions/finalizers or other control events apply. Nor do they replace business output storage.

### 6.3. `Forbid` Does Not Guarantee Single Execution

`concurrencyPolicy: Forbid` instructs CronJob not to create a new scheduled run while a previous Job belonging to that CronJob is still active. Yet missed schedules, controller restarts, connection faults, operator-created manual Jobs, or Job retries mean idempotency challenges still remain.

A CronJob can spawn more or fewer Jobs than expected under edge conditions. Applications must handle **late runs, retries, or duplicate runs**. For payments or database writes, never rely on `Forbid` as a business-level exactly-once guarantee.

## 7. Job Logs: Short-Term Observation vs. Long-Term Storage

Container `stdout`/`stderr` streams are convenient operational output readable via `kubectl logs` while the Pod exists and kubelet/runtime retain the logs.

Example:

~~~bash
kubectl -n YOUR_NAMESPACE get jobs
kubectl -n YOUR_NAMESPACE get pods -l job-name=export-demo
kubectl -n YOUR_NAMESPACE logs job/export-demo
kubectl -n YOUR_NAMESPACE describe job export-demo
~~~

In Jobs spawning multiple Pods via `parallelism`, `completions`, or retries, `kubectl logs job/JOB_NAME` may not cover logs from **every Pod**. Identify specific Pods and fetch each Pod's logs:

~~~bash
kubectl -n YOUR_NAMESPACE get pods --show-labels
kubectl -n YOUR_NAMESPACE logs POD_NAME -c CONTAINER_NAME
~~~

Job-applied selectors/labels can vary across versions and controller mechanics; check `kubectl describe job`/`get pods --show-labels` instead of assuming every cluster relies solely on `job-name`.

### 7.1. Why Not Rely on `kubectl logs` for Auditing?

`kubectl logs` accesses container logs through kubelet/runtime and the Kubernetes API. Availability depends on the **Pod still existing**, access permissions, and node/runtime log retention. Pod deletion, node replacement, log rotation, or cluster rebuilds can make logs unreachable.

If 30-day/90-day log retention or production incident forensics are required:

- Collect `stdout`/`stderr` via an agent or centralized logging platform while Pods are running.
- Attach metadata such as namespace, Job name, Pod UID, execution ID, version, and timestamps.
- Define retention, access controls, encryption, and searchability.
- Use metrics/alerts for Job Complete/Failed counts and runtimes so you do not have to "dig up" an already-deleted Job.

TTL deleting Kubernetes objects does not delete logs already shipped to a centralized logging platform, though that platform's own retention must be configured separately.

### 7.2. Exporting Logs Manually Before TTL Expires

In test environments or when permitted to export logs:

~~~bash
# Bash/POSIX shell: save logs to a file on the machine running kubectl
kubectl -n YOUR_NAMESPACE logs job/export-demo > export-demo.log
~~~

The `>` redirect writes a file **on your terminal machine**, not inside a cluster PVC. Log files may contain sensitive data; enforce file permissions and never commit them to a repository.

If a Job has multiple Pods, extract logs from each Pod or use centralized logging so retry Pods are not missed. For CronJobs, print execution ID/data date and status on log lines to distinguish runs.

## 8. Where Should Output Data Live After the Job Is Cleaned Up?

The choice depends on **size, durability, number of readers, security, and queryability**.

| Destination | When Suitable | Pros | Limitations / Risks |
| --- | --- | --- | --- |
| `stdout/stderr` | Debug info, record counts, execution errors | Easy logging integration | Avoid large files/secrets; requires log collector and retention |
| Writable layer / `emptyDir` | Scratch files, data staging, cache | Fast, no storage provisioning needed | Lost on Pod removal; not durable past TTL |
| **PVC/PV** | Files needing retention and re-access within the cluster or supported storage | Decouples data lifespan from Pods if managed properly | Access modes, node attach/topology, backups, cost, reclaim policy |
| **Object storage** | Reports, images, artifacts, archives, large files | Lifecycle/versioning, URLs/keys, scalable storage | Must verify uploads, manage permissions, ensure business consistency |
| **Database** | Structured results, transaction state, checkpoints, execution metadata | Querying and transactions | Requires schema design, idempotency keys, retention, backups |
| **Message queue/stream** | Handing off events to downstream systems | Decouples producers and consumers, retries | Acks, ordering, duplicates, broker TTL must be handled explicitly |

**Rule of thumb:** scratch files belong in `emptyDir`; data that must outlive the Pod must be exported to a system with an independent lifecycle. Always verify storage, integrity, and readability afterwards.

### 8.1. Using a PVC: Same Namespace and Proper Permissions

A Job can mount an existing PVC:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: write-report-to-pvc
spec:
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              printf 'id,total\n1,100\n2,200\n' > /reports/report.csv.tmp
              mv /reports/report.csv.tmp /reports/report.csv
              echo "report saved to PVC"
          volumeMounts:
            - name: reports
              mountPath: /reports
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: report-data
~~~

This is a **structurally complete Job example**, yet requires PVC `report-data` to already exist in **the same namespace** and bind/mount cleanly. A PVC is not automatically created just because `claimName` appears. When another Job mounts the same PVC after the first Job is deleted, the file remains if the backend/PVC still exists and access modes/topology permit.

Specifically:

- `ReadWriteOnce` is not a file lock; multiple processes writing concurrently can collide if permitted to mount.
- A `Bound` PVC does not prove the backend has backups or survives zone loss.
- Do not assume deleting the Job deletes the PVC; equally, do not assume deleting a PVC is harmless. Reclaim policy `Delete` can destroy the backing volume.
- If multiple Jobs write to the same `report.csv` path, newer runs overwrite older outputs. Name outputs by execution/date or use versioning and atomic publishing.

### 8.2. Using Object Storage: A Safer Pattern for Outputs

For long-lived reports, structure the workflow as follows:

~~~text
Job receives execution_id and logical_date
    |
    v
Generate report into temporary file
    |
    v
Validate schema, row count, checksum
    |
    v
Upload to object storage using least-privilege credentials
    |
    v
Confirm upload succeeded; record key + checksum + metadata
    |
    v
Mark business state COMPLETED, exit 0
    |
    v
Kubernetes Job Complete → TTL cleans up Job/Pod
~~~

Example object keys:

~~~text
reports/orders/date=2026-11-29/execution=run-123/report.csv
reports/orders/date=2026-11-29/execution=run-123/manifest.json
~~~

These paths are **illustrative only**. Never embed access keys in images or Git manifests. Use secret management, workload identity/ServiceAccounts, and least-privilege object-storage permissions. Mark business `Complete` only after outputs are verified; never treat an "upload started" log line as proof the upload succeeded.

### 8.3. Data Updates Must Tolerate Retries

Jobs can recreate Pods, CronJobs can spawn new Jobs on schedule, and operators can trigger manual reruns. Therefore design **idempotency**:

- Key tasks by **business operation / logical date / input version**, not just Pod name.
- Write staging files keyed by execution ID, validate, then publish the final key/record using concurrency controls.
- Use transactions, unique-constrained upserts, or compare-and-swap in the datastore where appropriate.
- Persist states `STARTED`, `COMMITTED`, `FAILED` alongside row counts, checksums, and causes.
- If a retry occurs after upload succeeded but before metadata updated, the rerun must recognize the existing artifact rather than duplicating data or sending duplicate notifications.

**`completions: 1`, `parallelism: 1`, and `concurrencyPolicy: Forbid` do not replace idempotent design.** They govern Pods/Jobs in Kubernetes, not exactly-once transactions across databases, object storage, and notification systems.

## 9. Lab 1: Job Completes and Is Cleaned Up by TTL

This lab intentionally generates output on **stdout and a temporary file**, then watches TTL delete the Job/Pod to illustrate why logs/outputs must be captured beforehand. Run strictly on a **test cluster** and namespace you own.

### 9.1. Prerequisites

- Permissions to create/delete Namespaces and Jobs, and read Jobs/Pods/logs in the lab namespace.
- Cluster can pull `busybox:1.36` or an approved mirror image.
- Do not run in a production namespace or one holding important batches.
- Do not include sensitive data in commands/example logs.

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespace job-ttl-lab
~~~

The last command may return `NotFound` when the namespace does not exist yet. If it already exists and is not yours, **do not reuse or delete it**. Choose another lab name per team policy.

~~~bash
kubectl create namespace job-ttl-lab
kubectl auth can-i create jobs -n job-ttl-lab
kubectl auth can-i get pods -n job-ttl-lab
kubectl auth can-i get pods/log -n job-ttl-lab
kubectl auth can-i delete jobs -n job-ttl-lab
~~~

### 9.2. Job Manifest with TTL

Create `ttl-report.yaml` on a machine with `kubectl`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: ttl-report
  labels:
    app: ttl-report
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  ttlSecondsAfterFinished: 180
  template:
    metadata:
      labels:
        app: ttl-report
    spec:
      restartPolicy: Never
      containers:
        - name: reporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              echo "START $(date -u)"
              printf 'order_id,total\nA001,120\nA002,200\n' > /tmp/report.csv
              echo "ROWS=2"
              echo "REPORT_PATH=/tmp/report.csv"
              cat /tmp/report.csv
              echo "SUCCESS $(date -u)"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

`set -eu` causes the script to stop on failed commands or unset variables (in BusyBox shell), reducing silent errors that exit `0`. `/tmp/report.csv` exists solely inside the container filesystem; no PVC or object storage is configured in this lab.

### 9.3. Deploy and Observe

~~~bash
kubectl -n job-ttl-lab apply -f ttl-report.yaml
kubectl -n job-ttl-lab get jobs,pods -o wide
kubectl -n job-ttl-lab wait --for=condition=complete job/ttl-report --timeout=120s
kubectl -n job-ttl-lab get job ttl-report -o yaml
kubectl -n job-ttl-lab logs job/ttl-report
~~~

**Initial expectation:** the Job reaches `Complete`, `status.succeeded` is typically `1`, and logs contain `ROWS=2` plus the report rows. Real status may differ if image pulls or scheduling fail.

If the Job fails, `kubectl wait --for=condition=complete` will time out because the Job never completes. Run `kubectl describe job`, `get pods`, and check Pod logs to diagnose.

### 9.4. Inspect Timestamps and TTL Window

~~~bash
kubectl -n job-ttl-lab get job ttl-report \
  -o jsonpath='{.status.conditions[?(@.type=="Complete")].lastTransitionTime}{"\n"}'
kubectl -n job-ttl-lab get job ttl-report \
  -o jsonpath='{.spec.ttlSecondsAfterFinished}{"\n"}'
kubectl -n job-ttl-lab get pods --show-labels
~~~

In Bash, trailing `\` continues lines; in PowerShell, write each `kubectl` command on **one line**. `lastTransitionTime` is a status timestamp for reference; actual deletion by the TTL controller may lag slightly.

### 9.5. Export Logs Before Cleanup

~~~bash
# Run in Bash/PowerShell on your local machine: redirect stdout to a local file
kubectl -n job-ttl-lab logs job/ttl-report > ttl-report.log
~~~

`ttl-report.log` is created **on the client machine**, not inside the Pod, and is not a production centralized logging solution. Saving the file here simply proves an **extracted copy** survives after TTL cleans up the Job/Pod.

### 9.6. Watch Resources Get Cleaned Up

~~~bash
kubectl -n job-ttl-lab get jobs,pods -w
~~~

To avoid waiting continuously in a terminal, you can also re-check with `kubectl -n job-ttl-lab get job ttl-report` and `kubectl -n job-ttl-lab get pods` once enough time has elapsed.

**Expectation:** roughly 180 seconds after the Job finishes, the TTL controller becomes eligible to delete the Job; owned Pods are garbage-collected accordingly. Delays are possible. Press `Ctrl+C` to exit `-w`.

After the Job/Pod have disappeared:

~~~bash
kubectl -n job-ttl-lab get job ttl-report
kubectl -n job-ttl-lab get pods
kubectl -n job-ttl-lab logs job/ttl-report
~~~

`get job` normally returns `NotFound`; `logs job` can no longer fetch logs via the deleted Job. That is the **expected result**, not a TTL bug. Meanwhile, your previously extracted `ttl-report.log` still sits on your machine, and a centralized logging platform (if present) maintains its own retention.

**PASS lab:** observed Job completion, captured logs before cleanup, Job deleted via TTL, and dependent Pod removed. **NOT TESTED** if you did not wait long enough; **BLOCKED** if the cluster disallowed Job creation or the controller was non-functional and unresolved.

## 10. Lab 2 (Optional): PVC Data Persists After the Job Disappears

This lab is **optional** because it requires storage capable of provisioning PVCs; on clusters lacking a suitable StorageClass/PV, stop after reading the explanation. Its goal is proving Job TTL **does not automatically delete a standalone PVC**.

### 10.1. Create a Dedicated PVC in the Lab Namespace

Check first:

~~~bash
kubectl get storageclass
kubectl auth can-i create persistentvolumeclaims -n job-ttl-lab
~~~

Create `report-pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: report-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

This manifest assumes a **default StorageClass** or compatible PV exists; otherwise specify a valid `storageClassName` or mark the lab `BLOCKED: storage provisioning`. Never install a new CSI driver just to run a lab.

~~~bash
kubectl -n job-ttl-lab apply -f report-pvc.yaml
kubectl -n job-ttl-lab get pvc report-data
~~~

If the StorageClass uses `WaitForFirstConsumer`, the PVC stays `Pending` until a Pod mounts it and the scheduler selects a node. Do not immediately treat `Pending` right after creation as an error.

### 10.2. Run a Job That Writes to the PVC

Save `report-pvc-job.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-on-pvc
spec:
  ttlSecondsAfterFinished: 120
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              printf 'saved-outside-pod\n' > /reports/marker.txt
              sync
              cat /reports/marker.txt
          volumeMounts:
            - name: output
              mountPath: /reports
      volumes:
        - name: output
          persistentVolumeClaim:
            claimName: report-data
~~~

Apply:

~~~bash
kubectl -n job-ttl-lab apply -f report-pvc-job.yaml
kubectl -n job-ttl-lab wait --for=condition=complete job/report-on-pvc --timeout=180s
kubectl -n job-ttl-lab logs job/report-on-pvc
kubectl -n job-ttl-lab get pvc report-data
~~~

Once the Job is cleaned up after TTL, **PVC `report-data` remains Bound** because it has no default dependent ownership pointing to the Job. To verify the file persists, **another** Pod in the same namespace mounts the PVC after the old Job has stopped and the volume is detached.

Example short-lived verification Pod `pvc-reader.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pvc-reader
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /reports/marker.txt
          sleep 30
      volumeMounts:
        - name: output
          mountPath: /reports
          readOnly: true
  volumes:
    - name: output
      persistentVolumeClaim:
        claimName: report-data
~~~

After the writer Job/Pod have been cleaned up:

~~~bash
kubectl -n job-ttl-lab apply -f pvc-reader.yaml
kubectl -n job-ttl-lab logs pod/pvc-reader
kubectl -n job-ttl-lab get pvc report-data
~~~

**Expectation:** reader logs print `saved-outside-pod`. If `pvc-reader` remains `Pending` or `ContainerCreating`, check Events, access mode, node affinity, and CSI mounts. Never force-delete Pods/volumes just to pass a lab. Because the reader sleeps 30 seconds, you can still read logs even once the Pod transitions to `Succeeded`, as long as the Pod object remains.

**Limitation:** this proves PVC data can outlive the Job in the test cluster. It **does not prove** backups exist, storage is replicated, recovery works after node/zone loss, or multi-writer concurrency is safe.

## 11. A Job Can Fail After Already Producing Output

This is a common cause of business data bugs:

~~~text
Job attempt 1:
  1. Successfully uploads report.csv
  2. Process crashes before updating status to COMPLETED
  3. Job controller sees Failed Pod
  4. Retries by creating another Pod

Job attempt 2:
  1. Recomputes the same report
  2. Uploads or sends notifications a second time

Without idempotency → duplicate records/notifications possible.
~~~

### 11.1. Using a Business Key

Example key:

~~~text
task_type = "daily-orders-export"
logical_date = "2026-11-29"
input_version = "snapshot-42"
idempotency_key = "daily-orders-export/2026-11-29/snapshot-42"
~~~

Before writing final output, the application checks whether this key is already `COMMITTED`. If already complete with a matching checksum, the retry reuses the result/marks success rather than overwriting or emitting duplicate events. If two executors could run concurrently, enforce real unique keys/transactions/conditional writes in the datastore; **unsynchronized check-then-write introduces race conditions**.

### 11.2. Never Treat a Partially Written File as a Finished Report

Safer pattern:

~~~text
1. Write to temp name: report.csv.partial.<execution_id>
2. Write completely and validate row count, schema, checksum.
3. Upload/write to durable storage.
4. Publish a "ready" record/manifest via controlled operation.
5. Exit 0 only once all above steps succeed.
~~~

On filesystems supporting atomic rename within the same volume, temp write + rename reduces the chance readers see partial files. On object storage, leverage metadata/manifests, conditional puts, versioning, or target-side transactions; **do not assume filesystem rename semantics apply identically to object storage**.

### 11.3. Handling Output When a Job Fails

Never assume "Job Failed means zero output was created." The task may have exported partial data or triggered external mutations. When handling:

1. Identify what data was already committed.
2. Use the execution ID to look up outputs/transactions.
3. Decide between rollback, resume, retry, or business compensation.
4. Record findings in audit/incident logs.
5. Capture logs before TTL or history policy purges evidence.

In payment, import, or migration systems, **rerunning a Job lacking idempotency** can be worse than the original error.

## 12. Diagnosing Jobs Not Deleted or Deleted Too Early

TTL problems fall into two categories: Jobs **lingering longer than expected**, or Jobs **vanishing before operators collect logs**.

### 12.1. Triage Commands

~~~bash
kubectl -n YOUR_NAMESPACE get jobs -o wide
kubectl -n YOUR_NAMESPACE describe job YOUR_JOB
kubectl -n YOUR_NAMESPACE get job YOUR_JOB -o yaml
kubectl -n YOUR_NAMESPACE get pods --show-labels
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Inspect further while the Job still exists:

~~~bash
kubectl -n YOUR_NAMESPACE get job YOUR_JOB \
  -o jsonpath='{.spec.ttlSecondsAfterFinished}{"\n"}{.status.conditions}{"\n"}{.metadata.deletionTimestamp}{"\n"}{.metadata.finalizers}{"\n"}'
~~~

Do not overlook `status.conditions`. A Job with a high `status.failed` count that has not reached terminal condition `Failed` may still be retrying or awaiting controller reconciliation; TTL does not start until terminal completion/failure.

### 12.2. Symptom Matrix

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| Job still present hours later | No TTL set; CronJob history retains it | `spec.ttlSecondsAfterFinished` and CronJob config |
| Job not cleaned up though Pod Failed | Job not yet terminal; still retrying | `status.conditions`, `backoffLimit`, Pod Events |
| Job Complete, but elapsed time too short | TTL starts at finish time, not creation time | Condition timestamp and TTL value |
| Job past TTL yet still exists | Controller lag, finalizer, API/control-plane error | `metadata.finalizers`, `deletionTimestamp`, Events/controller health |
| Job vanished before expected TTL | CronJob history limits, manual delete, external automation, or TTL already expired | CronJob spec, audit logs, `ownerReferences` |
| Pods remain briefly after Job deleted | Asynchronous garbage collection, finalizers, or propagation policy | Pod `ownerReferences`, `deletionTimestamp`, Events |
| `kubectl logs job/...` returns NotFound | Job/Pods already deleted | Check centralized logging / previously exported output |
| Pod still Running so TTL never runs | TTL applies only to finished Jobs | Job conditions, process state, `activeDeadlineSeconds` |
| New rerun Job produces duplicate files | Retries/cron ticks lacking idempotency | Execution ID, logical date, storage locks |
| PVC remains after TTL | PVC is independent of the Job | PVC/PV, reclaim policy, `ownerReferences` |
| CronJob spawns no new Jobs | Suspend, concurrency policy, missed schedule, starting deadline | `describe cronjob`, schedule/timezone, Events |

### 12.3. Avoid Removing Finalizers Recklessly

If a Job carries `metadata.deletionTimestamp` yet stays present, a controller finalizer or dependent cleanup mechanism may be active. In modern Kubernetes versions, Job tracking may place finalizers on Pods while reconciling completion.

**Never remove finalizers manually just to "force TTL deletion"** without understanding what the controller is waiting for. Doing so can mask tracking bugs, leak resources, or break completion accounting. Gather Job/Pod statuses, Events, and controller logs with administrators to resolve the root cause.

### 12.4. Which Layer Failed?

~~~mermaid
flowchart TD
    A["Job not in expected state"] --> B{"Is Job terminal?<br/>Complete or Failed"}
    B -->|No| C["Pod/Job execution:<br/>image, scheduling, retries, deadline"]
    B -->|Yes| D{"Is ttlSecondsAfterFinished set?"}
    D -->|No| E["Kept until another mechanism deletes it"]
    D -->|Yes| F{"Has TTL expired?"}
    F -->|No| G["Continue observing / collect logs"]
    F -->|Yes| H["Inspect TTL controller,<br/>finalizers, API, and garbage collector"]
~~~

This flowchart only diagnoses the **Job resource lifecycle**. If report outputs are missing, follow the data branch as well: did the Job actually write to durable storage, is the checksum valid, and can it still be read after the Job is deleted?

## 13. Safe Operations: Permissions, Cost, and Retention

### 13.1. Separating Data Processing from Kubernetes Cleanup

A solid operational architecture splits responsibilities into:

- **Job workload:** read input, compute, validate, store outputs and metadata, exit `0` only on business commit.
- **CronJob scheduler:** manage schedule, concurrency, missed schedules; never hold long-term outputs.
- **TTL/history controllers:** purge old Jobs/Pods per policy.
- **Logging/monitoring:** capture logs, metrics, traces, and alerts independently of Pods.
- **Storage retention:** govern retention of files, DB rows, snapshots, and data versions.

For permissions, a Job's ServiceAccount needs only minimal API rights if it calls the Kubernetes API; object-storage/database write credentials should be granted separately and scoped to prefixes/schemas/operations. Never run a reporting Job as `cluster-admin`.

### 13.2. How Long Should TTL Be?

No single value fits every Job. Considerations:

| Workload Characteristic | Guidance |
| --- | --- |
| Test Jobs with automated log collection | Reasonably short TTL to limit object clutter, yet long enough for quick debugging |
| Error-prone production Jobs without centralized logging | Prioritize logging/alerting first; avoid overly short TTLs |
| Jobs logging sensitive information | Avoid logging secrets in the first place; align retention and access with policy |
| Jobs requiring multi-month audits | Persist metadata/outputs/audits **outside Job objects** per compliance rules |
| High-frequency CronJobs | Balance TTL and history limits across API load, debuggability, and retention |
| Failed Jobs needing forensics | Alert and capture logs before cleanup; consider distinct policies if required |

Job TTL is set per Job; there is no simple YAML field to retain `Failed` Jobs longer than `Complete` Jobs dynamically within a single static Job definition. If differentiated retention is needed, rely on trusted automation/controllers to patch TTL post-completion or separate workflows—bearing in mind the risks of modifying TTL on already-expired Jobs.

### 13.3. Cost and Resource Limits

Keeping tens of thousands of finished Jobs/Pods inflates API/etcd object counts and degrades `kubectl get`, controllers, and dashboards. TTL and CronJob history limits clean up unneeded metadata.

However, deleting Jobs/Pods **does not reduce object storage or PVC costs**. If each Job uploads 2 GiB/day without a lifecycle policy, storage keeps growing. Conversely, if files fall under legal retention mandates, ensure storage lifecycle rules do not purge them prematurely.

### 13.4. Check the Source of Truth Before Editing CronJobs

With Helm, GitOps, or CI/CD, editing a CronJob directly with `kubectl edit` can be overwritten by configuration reconciliation. Edits to `jobTemplate` generally apply to **subsequently created Jobs**, not existing Jobs retroactively.

When changing TTL policies:

1. Locate the managed manifest/Helm values/GitOps source.
2. Update the Job template at the source.
3. Verify newly created Jobs carry the expected `spec.ttlSecondsAfterFinished`.
4. Decide whether older Jobs need handling; if so, migrate retention carefully—**never apply TTL blindly in a way that wipes investigative data**.

## 14. Self-Assessment Exercises

1. A Job runs for 90 minutes and specifies `ttlSecondsAfterFinished: 600`. When does TTL start counting? Does it force the Job to stop after 10 minutes?
2. A Job reaches `Failed` after exhausting `backoffLimit`. Does TTL clean it up? Does it behave differently from `Complete`?
3. A CronJob sets `successfulJobsHistoryLimit: 1` and `jobTemplate.spec.ttlSecondsAfterFinished: 86400`. Why might a Job finished just 30 minutes ago already be deleted?
4. Name at least four distinct data categories to separate when a batch job ends, along with appropriate retention strategies.
5. Why can `kubectl logs job/JOB_NAME` miss logs if a Job retried or ran multiple Pods?
6. A Job writes `/tmp/report.csv` and exits `0`. When the Pod is deleted by TTL, what happens to the file? How would you redesign to retain it for 90 days?
7. A Job uploads a report successfully, then crashes before updating completion status. Why can a retry create a duplicate despite `parallelism: 1`?
8. A PVC remains `Bound` after the Job is cleaned up by TTL. Is this a cleanup bug? What metadata/policies should be checked before deleting the PVC?
9. When a Job stays around past its TTL, what checks distinguish terminal conditions, controller health, finalizers, and API issues?
10. Why does deleting a Job not auto-delete object storage, and why is this both a benefit and an operational responsibility?
11. You want to keep error logs for seven days while keeping Job objects for one hour. What components are needed besides TTL?
12. A CronJob uses `concurrencyPolicy: Forbid`. Why is an idempotency key still required when updating the database?

### Reference Hints

- **Q1:** Counts from when the Job reaches terminal Complete/Failed; does not bound runtime. `activeDeadlineSeconds` is the separate mechanism.
- **Q2:** Yes, TTL applies to terminal Jobs whether succeeded or failed.
- **Q3:** History limits count old Jobs; a newer completion can trigger cleanup before TTL expires.
- **Q4:** Job/Pod status, container logs, temporary files, durable output data, and audit metadata have separate lifecycles.
- **Q5:** Each retry can spawn a separate Pod; Job-level logs do not guarantee aggregating all attempts.
- **Q6:** Files in the container writable layer do not survive Pod deletion; export to object storage, suitable PVCs, or databases with explicit retention.
- **Q7:** Retry occurred after side effects succeeded; requires transactions/unique keys or conditional writes at the destination.
- **Q8:** Normal for standalone PVCs; inspect `ownerReferences`, reclaim policy, storage backend, backups, and ownership.
- **Q9:** Check whether the Job is terminal, whether TTL is set/expired, whether the controller is reconciling, and whether finalizers or deletion errors exist.
- **Q10:** External outputs have an independent lifecycle, keeping them safe during Pod cleanup; however, separate lifecycle policies are needed to control cost or prevent premature deletion.
- **Q11:** Log collector, centralized log store, retention policies, access controls, and alerts/metadata keyed by execution ID.
- **Q12:** CronJobs/Jobs can still retry or be launched manually; `Forbid` does not guarantee an exactly-once business transaction.

## 15. Acceptance Checklist for Jobs/CronJobs with TTL

| Item | How to Verify | Criteria |
| --- | --- | --- |
| Context and namespace | `kubectl config current-context`; explicit `-n` | No accidental changes in the wrong cluster |
| Accurate Job terminal state | `get job -o yaml`, `describe job` | Complete/Failed reflects exit codes and app logic |
| TTL in the right place | Job `spec.ttlSecondsAfterFinished` | Appropriate duration, not misplaced under Pod template |
| CronJob history | `successfulJobsHistoryLimit`, `failedJobsHistoryLimit` | Accounted for deletion ahead of TTL on frequent schedules |
| Runtime limits | `activeDeadlineSeconds` and resource limits | Not confused with post-finish TTL |
| Logs collected | Query log store by Job/Pod/execution ID | Still readable after Pods are deleted |
| Durable files/outputs | Read back from PVC/object storage/database | Independent of Job/Pod remaining in API |
| Idempotency/retries | Rerun with same logical key in staging | No duplicate transactions or bad overwrites |
| Outputs verified with checksum/manifest | Compare row count, hash, schema, commit state | Never accept partial files as valid outputs |
| Decoupled business retention | Object/PVC/database policies | Output retention independent of Job TTL |
| Least privilege | ServiceAccount, RBAC, storage credentials | No leaked Secrets in logs; scoped write permissions |
| Scoped cleanup | Job/Pods gone; PVCs and outputs match design | No accidental deletion of external data/resources |
| Clear error handling | Alerts for Failed/missed runs, runbook | Investigable even after the Job object is purged |

## 16. Cleaning Up the Lab

Once finished, confirm `job-ttl-lab` is a namespace **created by you** holding only test resources:

~~~bash
kubectl -n job-ttl-lab get jobs,pods
kubectl -n job-ttl-lab get pvc
kubectl -n job-ttl-lab get configmaps,secrets
~~~

If you ran the PVC lab, inspect resources and policies before deleting:

~~~bash
kubectl -n job-ttl-lab delete pod pvc-reader --ignore-not-found
kubectl -n job-ttl-lab delete job ttl-report report-on-pvc --ignore-not-found
kubectl -n job-ttl-lab get pvc report-data
~~~

**Only if `marker.txt` no longer needs to be kept and deleting test data is acceptable**, delete the PVC:

~~~bash
# MAY DELETE BACKEND DATA if PV uses reclaimPolicy Delete
kubectl -n job-ttl-lab delete pvc report-data --ignore-not-found
kubectl delete namespace job-ttl-lab
~~~

Deleting a namespace can remove many namespaced resources, including types omitted from `kubectl get all`. If you do not own the namespace, **never run namespace deletion**; ask the owner or administrator to clean up authorized resources.

## Key Takeaways

**`ttlSecondsAfterFinished` deletes `Complete` or `Failed` Jobs after the configured duration and normally cascades to owned Pods; it does not preserve output data, guarantee log availability, or automatically delete standalone PVCs or object storage.** On CronJobs, `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` govern **historical Job counts** and may delete Jobs before TTL expires. Therefore, before allowing controllers to clean up, applications must **persist outputs durably, verify success, enforce retry/idempotency safety, and ship logs/metadata to independent storage**. Separating the Pod/Job lifecycle from reports, databases, and audit records keeps batch workloads tidy while preserving observability, traceability, and safe recovery.
