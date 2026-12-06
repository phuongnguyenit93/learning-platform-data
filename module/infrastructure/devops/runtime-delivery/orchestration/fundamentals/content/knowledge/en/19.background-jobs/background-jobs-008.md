# Persisting Task Outputs, Logs, and Cleanup Policies

## Why Do Background Tasks Need Storage and Cleanup Policies?

Jobs and CronJobs typically run for a finite duration: generating reports, importing data, syncing systems, processing batches, or running scheduled tasks. When a task finishes, Kubernetes records the status of the Job and Pod, yet task success alone does not guarantee that outputs were saved where users can access them, that logs persist long enough, or that resources are cleaned up at the right time.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners must understand the lifecycle of background workloads from creation, execution, retries, and output persistence through retention or resource deletion. A solid operational design must answer:

- Where are output results stored and how long do they persist?
- How are logs collected before Pods or nodes are cleaned up?
- How long are succeeded or failed Jobs kept for investigation?
- How many recent runs does a CronJob retain?
- When a Job is deleted, which child Pods and related resources are deleted with it?
- How do you avoid deleting data needed for auditing, retries, or rollbacks?

Separate three categories of data:

| Data Category | Examples | Appropriate Storage |
|---|---|---|
| Orchestration state | Job Complete/Failed, attempt count, start/completion times | Kubernetes API, Job status, and events |
| Operational logs | stdout/stderr, errors, progress, request/run IDs | Centralized logging system |
| Business outputs | Reports, exported files, processed data, output manifests | Object storage, database, or PersistentVolume as required |

Job status tells whether the controller met its completion or failure condition. Logs explain the execution trace. Artifacts or output data are the actual deliverables downstream systems consume. These three complement one another and have different retention lifecycles.

## 1. Job Completion Does Not Mean Outputs Are Durably Stored

For Jobs with fixed `completions`, Kubernetes marks a Job Complete when the number of Pods finishing successfully matches the configured `completions`. For work-queue Jobs without `completions`, a single Pod exiting successfully can complete the Job under that workload's semantics. A Job is marked Failed when failure conditions per Job policy are reached, such as exceeding `backoffLimit` or `activeDeadlineSeconds`.

These statuses describe Kubernetes orchestration outcomes. They do not confirm that:

- Output files finished uploading completely.
- Data committed to the database.
- A downstream system received and processed the output.
- Logs were shipped to the centralized system.
- Users can download the artifact.

For instance, a report-generating Job might write a file into `emptyDir` and then exit with code 0. Kubernetes marks the Job Complete, yet when the Pod is deleted, `emptyDir` disappears as well. The task succeeded at the process level without leaving any durable report.

A workflow should let a process exit with code 0 only after outputs are written and confirmed per application requirements. If results must be sent to another system, explicitly define the completion criterion: file saved, transaction committed, manifest written, or acknowledgement received from the target service.

## 2. Distinguishing Logs, Status, and Artifacts

| Component | Question Answered | Examples |
|---|---|---|
| Job status | Did the task finish per orchestration conditions? | Complete, Failed, `startTime`, `completionTime`, `succeeded`, `failed` |
| Pod status and Events | At which step was the Pod scheduled, run, restarted, or errored? | `Pending`, `ImagePullBackOff`, `OOMKilled`, `FailedMount` |
| Container logs | What did the process do and what error occurred? | Import step, records processed, stack trace |
| Artifact | What output do users or downstream systems consume? | `report.csv`, `export.json`, checksum, manifest |
| Metrics | How did the task consume resources and progress? | duration, `rows_processed`, retries, memory usage |

Do not use logs as the primary storage format for business outputs. Logs can be truncated, rotated, filtered, or purged per node and logging system policies. Artifacts should have explicit schemas, names, versions, and access controls.

## 3. Storing Outputs Beyond the Pod Lifecycle

Outputs must be written to a system whose lifecycle is independent of the Pod if they must survive after Job completion or Pod deletion.

Common options:

| Storage Option | Suitable When | Considerations |
|---|---|---|
| Object storage | Report files, exports, archives, large artifacts | Bucket/path keyed by run ID; manage permissions and lifecycle |
| Database | Structured outputs needing queries or transactions | Manage schema, idempotency, and transactions |
| PersistentVolumeClaim | Tasks requiring a filesystem or sharing files with other workloads | Manage PVC lifecycle independently from the Job; define access mode and cleanup |
| Pipeline artifact system | Build outputs, packages, test results | Retention depends on pipeline policies |
| External service/API | Outputs pushed directly to a business system | Implement retries, timeouts, confirmations, and duplicate prevention |

`emptyDir` exists only for the lifetime of the Pod. Once the Pod is deleted, data in `emptyDir` is lost. A container's writable filesystem is likewise not durable storage: data vanishes when the container is recreated or the Pod is deleted.

A PVC has a lifecycle independent of Pods when created and managed separately. Deleting a Job normally deletes dependent Pods, but does not automatically delete a PVC declared as an independent resource in the namespace. Manage PVC deletion with a dedicated policy to avoid data loss or accumulating unused volumes.

## 4. Organizing Artifacts by Execution Run

A Job may retry or run multiple Pods in parallel. If every run overwrites the same `result.csv` file, a retry could overwrite a completed result or multiple Pods could contend over data.

Identify outputs by:

- Workload name or task type.
- Unique Run ID.
- Completion index or shard ID if the Job runs in parallel.
- Schema version or output format.

Example object storage layout:

~~~text
reports/
  daily-sales/
    run-2026-12-02T010000Z-8f31/
      shard-000.csv
      shard-001.csv
      manifest.json
~~~

The run ID above is illustrative. Run ID generation must guarantee uniqueness and be recorded in logs, Job annotations, or output metadata. Never include credentials, sensitive personal data, or secrets in object names.

For multi-completion Jobs, each Pod should write its own output per shard/index. After all shards succeed, an aggregation step can verify file completeness, checksums, and schemas, then write a manifest marking the output set complete.

### Writing Outputs Recoverably

An artifact-saving flow typically includes:

1. Write data to a temporary file or temporary object key under the run ID.
2. Flush and close the file; verify size, schema, or checksum.
3. Upload or commit data to durable storage.
4. Write an output manifest containing run ID, schema version, record count, checksum, and status.
5. Mark the task successful only after all mandatory steps finish.

For object storage, do not assume every provider supports atomic renames like a local filesystem. You can upload the complete object to its final key or write a completion marker/manifest once all artifacts exist and are verified. Implementation must follow your storage provider's semantics.

## 5. Retries and Output Idempotency

The Job controller may create replacement Pods when Pods fail, depending on `restartPolicy`, `backoffLimit`, and Job conditions. A task can be re-executed after node failures, process crashes, or disconnects. Thus, never assume a business operation executes only once.

If a run is interrupted after writing data yet before Kubernetes receives success status, a retry may re-execute the work. Outputs require one of these mechanisms:

- Idempotency keys per business operation.
- Upserts or transactions with unique keys.
- Checkpoints to resume from committed positions.
- Writing per-attempt outputs and selecting the valid result once the Job finishes.
- Writing manifests only after verifying complete data.

Never overwrite an already-verified complete artifact with data from an unverified attempt. For parallel work, avoid having two Pods write the same key or update the same record without locking.

### Example Job Writing Output to a PVC

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-export
  namespace: analytics
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: example/report-exporter:v1
          env:
            - name: RUN_ID
              value: "run-20261202-8f31"
          command:
            - /app/export
            - --output
            - /data/$(RUN_ID)/report.csv
          volumeMounts:
            - name: report-data
              mountPath: /data
      volumes:
        - name: report-data
          persistentVolumeClaim:
            claimName: report-output
~~~

This example assumes PVC `report-output` already exists in the `analytics` namespace and supports the mount mode required by the workload. The application must create the output directory, handle cases where the run ID already exists, and return exit code 0 only after the file is completely written. The PVC is not deleted automatically by the Job simply because the Job ends; a separate volume cleanup policy is needed.

## 6. Collecting Logs from Jobs and Pods

Container runtimes typically write stdout/stderr to log files on the node. `kubectl logs` reads logs via kubelet/runtime while the Pod and log files still exist. This is convenient for debugging, not a long-term archive.

Logs can be lost or become inaccessible when:

- Pods are deleted after Job/CronJob cleanup.
- Nodes are replaced or node filesystems are lost.
- The runtime rotates and deletes older logs due to disk limits.
- Containers restart repeatedly and prior logs are no longer retained.
- The log collector fails to ship data before the Pod or node is cleaned up.

For critical workloads, collect logs via node-level agents or appropriate sidecars and ship them to a centralized logging system. A DaemonSet node-level collector can generally harvest stdout/stderr across many Pods without modifying individual apps. A sidecar collector helps with specialized formats or log files, yet increases Pod container count and resource footprint.

### Fields to Include in Logs

- Timestamp with timezone or UTC.
- Workload name, namespace, Job name, and Pod name.
- Run ID and shard/partition ID if applicable.
- Environment, image version, or release ID.
- Log severity level and stable error code.
- Processed record count, checkpoint, and stage durations.
- Artifact URI or output ID once outputs are saved.

Avoid logging passwords, access tokens, private keys, personal data, or full business payloads unnecessarily. Centralized logs are often accessed by multiple teams and retained long-term; apply redaction, RBAC, and appropriate retention.

## 7. Reading Logs and Status While Running or Finished

Basic commands:

~~~bash
# View Jobs and overall status
kubectl get jobs -n analytics
kubectl describe job report-export -n analytics

# Find Pods created by a Job
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=report-export -o wide

# Read Pod logs
kubectl logs <pod-name> -n analytics -c exporter

# Read logs from the prior container run if the container restarted
kubectl logs <pod-name> -n analytics -c exporter --previous

# View Pod events and termination reason
kubectl describe pod <pod-name> -n analytics

# View completion time and Job conditions
kubectl get job report-export -n analytics -o yaml
~~~

The `batch.kubernetes.io/job-name` label is the standard label on Job-created Pods in modern Kubernetes versions. On older clusters or custom workloads, verify actual Pod labels before filtering.

`kubectl logs job/<job-name>` can conveniently view logs of one Pod belonging to a Job. For multi-Pod or multi-container Jobs, it does not replace inspecting individual Pods; list the Pods and specify the container. If the Job/Pod was deleted or node logs rotated, `kubectl logs` cannot recover lost data; rely on the centralized logging system instead.

## 8. Job Status and Metadata for Investigation

Job status provides fields to understand orchestration outcomes:

| Field/Condition | Meaning |
|---|---|
| `startTime` | Timestamp when the Job began processing |
| `completionTime` | Timestamp when the Job finished successfully; unset for Jobs ending in Failed |
| `succeeded` | Number of Pods recorded as finishing successfully |
| `failed` | Number of Pods recorded as failed |
| `active` | Number of currently active Pods per controller status |
| `Complete` | Job met its completion condition |
| `Failed` | Job met a failure condition |
| `conditions[].lastTransitionTime` | Timestamp when the Complete or Failed condition transitioned |
| `conditions[].reason/message` | Reason and description recorded by the controller |

Job metadata can also carry non-sensitive labels/annotations such as owner team, run ID, source commit, batch type, and runbook URL. Metadata aids searching and correlating logs. Never store credentials or sensitive business data in annotations/labels.

Events are valuable diagnostics for scheduling, image pull, volume mount, and retry issues. However, events typically have short retention and get garbage-collected; do not use Events as a long-term audit log.

## 9. Cleaning Up Jobs with TTL-after-Finished

Kubernetes provides the TTL-after-finished controller to automatically delete finished or failed Jobs after a delay. The `ttlSecondsAfterFinished` field sits in the Job's `spec` and measures time starting when the Job transitions to Complete or Failed.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: compact-index
  namespace: search
spec:
  ttlSecondsAfterFinished: 86400
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: compact
          image: example/index-tool:v1
          command: ["/app/compact"]
~~~

`86400` equals 24 hours. The Job is retained for roughly this duration after finishing so operators can inspect status, events, and logs still on nodes. Afterward, the TTL controller triggers Job deletion; the garbage collector removes dependent objects such as Pods via owner references.

The TTL controller runs asynchronously. Setting `ttlSecondsAfterFinished` to `0` makes a Job eligible for immediate deletion upon finishing, though it does not mean the API object vanishes at that exact instant. If TTL is omitted, a Job is not automatically deleted simply for becoming Complete or Failed; another cleanup mechanism is required.

TTL-after-finished applies to Jobs. For CronJobs, place this field in `spec.jobTemplate.spec` so CronJob-created Jobs get individual TTLs.

### Example TTL in a CronJob

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: analytics
spec:
  schedule: "0 1 * * *"
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 172800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/report:v1
              command: ["/app/create-report"]
~~~

Jobs created by this CronJob become eligible for cleanup roughly 48 hours after finishing. This keeps Jobs available for an investigation window before the TTL controller removes them.

Do not set a TTL shorter than the time logging/artifact systems need to finish collecting outputs. TTL deletes only Kubernetes Jobs and dependent objects; it does not delete object storage, databases, or independent PVCs unless a separate controller/lifecycle policy exists.

## 10. CronJob History Limits

CronJob provides two fields limiting how many finished Jobs the controller retains:

- `successfulJobsHistoryLimit`: number of recent successful Jobs kept.
- `failedJobsHistoryLimit`: number of recent failed Jobs kept.

Defaults are commonly 3 successful Jobs and 1 failed Job. Setting `0` means none of the finished Jobs in that category are retained after the controller performs cleanup.

Example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-sync
  namespace: integration
spec:
  schedule: "15 * * * *"
  successfulJobsHistoryLimit: 5
  failedJobsHistoryLimit: 3
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: sync
              image: example/sync:v1
              command: ["/app/sync"]
~~~

This example retains up to the 5 most recent successful Jobs and 3 most recent failed Jobs. This limits the count of CronJob-managed finished Jobs, not log or artifact retention duration. On frequent schedules, 5 Jobs may span only a short window.

### History Limits and TTL Are Distinct Mechanisms

| Mechanism | Unit Controlled | Cleanup Criterion |
|---|---|---|
| CronJob history limits | Count of recent successful/failed Jobs | Keeps the N most recent Jobs per category |
| Job TTL-after-finished | Age of each finished Job | Deletes after N seconds from Job Complete/Failed |
| Log retention | Log age or storage size | Managed by centralized logging / node logging policy |
| Artifact lifecycle | Age, prefix, tags, or data policy | Managed by object storage, database, or artifact system |
| PVC cleanup | Volume resource and reclaim policy | Managed by operators or separate controllers |

Both history limits and TTL can be used together. When both are set, a Job may be deleted by whichever mechanism triggers first; do not assume a Job stays alive for its entire TTL if history limits keep fewer Jobs. Choose retention based on investigative needs and cluster capacity.

## 11. CronJob Scheduling, Overlap, and Missed Runs

CronJob creates Jobs on a schedule. Its concurrency policy governs whether multiple runs can overlap:

| `concurrencyPolicy` | Behavior |
|---|---|
| `Allow` | Allows multiple Jobs from the same CronJob to run concurrently |
| `Forbid` | Does not create a new Job if the prior Job of the same CronJob is still running; skipped schedules may count as missed |
| `Replace` | Requests replacing the running Job with a new Job when a new schedule arrives |

`Forbid` and `Replace` apply only among Jobs created by the same CronJob. They do not coordinate independent Jobs or other CronJobs. For tasks exceeding the schedule interval, choose an appropriate policy and design outputs to avoid overwrites.

`startingDeadlineSeconds` bounds how late the CronJob controller is allowed to start a delayed Job. `suspend: true` pauses creating new scheduled Jobs; it does not stop Jobs already created and running. `timeZone` specifies the schedule's timezone in supported Kubernetes versions; if omitted, the schedule follows `kube-controller-manager`'s timezone.

CronJob is not an exact real-time scheduler. The controller can lag or skip runs due to control-plane disruptions, `suspend`, `startingDeadlineSeconds`, or missed-schedule processing caps. Runs can be recreated or skipped depending on state and configuration. Therefore, tasks must be idempotent and compute run windows from timestamps rather than assuming a once-per-minute execution guarantee.

## 12. Cleaning Up Pods, Jobs, and Dependent Resources

Jobs create Pods and attach owner references so the Kubernetes garbage collector understands ownership. When a Job is deleted using cascading deletion, dependent Pods are typically deleted as well. You can specify a propagation policy to control deletion ordering:

- **Foreground:** the parent API object remains until dependent objects are deleted.
- **Background:** deletes the parent object first, and the garbage collector deletes dependents afterward.
- **Orphan:** deletes the parent object while leaving dependent objects behind; use only with an explicit takeover plan.

Example deleting a Job in foreground mode:

```bash
kubectl delete job report-export -n analytics --cascade=foreground
```

Do not use orphan deletion merely to preserve logs without a plan to manage remaining Pods. Orphaned Pods can keep running or become unmanaged resources. To keep logs long-term, ship them externally before cleanup.

Resources not automatically governed by the Job lifecycle include:

- Separately created PVCs referenced by the Pod.
- Independently managed ConfigMaps/Secrets.
- Object storage and artifacts.
- Database records or emitted messages.
- External resources provisioned by the application.

Deleting a Job does not delete these resources. Implement explicit ownership, labels, run IDs, and dedicated cleanup workflows to avoid orphaned data or accidentally deleting shared data.

## 13. Ensuring Logs Are Shipped Before Pod Cleanup

If TTL or history limits delete Jobs too soon, Pod logs may vanish before operators can run `kubectl logs`. Centralized logging should collect continuously rather than waiting for Jobs to finish.

An operational design can look like:

1. The application emits structured logs to stdout/stderr.
2. A node-level agent or sidecar collects logs and attaches namespace, Pod, Job, and run ID metadata.
3. The agent ships logs to a centralized backend with appropriate retries and buffering.
4. The backend confirms receipt and applies retention based on criticality.
5. TTL/history policies clean up Kubernetes objects only after the cluster-level debugging window passes.

Not every log collector guarantees zero data loss on sudden node termination. When logs serve as critical audit evidence, select suitable agents, buffers, delivery semantics, and backends; also monitor metrics for dropped events, retries, and ingestion lag.

### Sidecar Collectors and Shutdown

If a sidecar reads log files, the application must flush and close files before the sidecar terminates. For sidecar proxies or log agents, container termination timing must coordinate with the termination grace period. Native sidecar behavior depends on Kubernetes version and specification; never assume legacy sidecars always terminate after application containers.

For stdout/stderr, node-level agents are usually simpler because each Job does not need its own shipper. Regardless of model, log collectors need enough time to flush buffers before Pods/nodes are removed.

## 14. Retention Policies for Outputs and Logs

Retention should reflect usage purpose, audit requirements, cost, and data sensitivity. No single TTL fits every task.

| Workload Type | Job History | Centralized Logs | Artifacts |
|---|---|---|---|
| Short experimental tasks | Keep very short or low TTL | A few days for debugging | Can delete after verification |
| Daily operational reports | Keep several recent runs | Aligned with ops and investigation cycles | Keep for as long as users need access |
| Financial/audit batches | Retain metadata per audit policy and access controls | Per storage/audit policy | Per regulatory/business retention period |
| Periodic data syncs | Keep enough runs to analyze errors | Keep logs for reconciliation | Keep manifests/checkpoints per recovery needs |
| Sensitive-data Jobs | Keep minimal necessary metadata | Redact and restrict access | Encrypt, restrict access, and enforce explicit lifecycle |

Distinguish:

- **Short in-cluster retention:** keep Jobs/Pods for quick status and log checks.
- **Centralized log retention:** serves search, alerting, and long-term investigations.
- **Artifact retention:** serves downloads, reprocessing, or audits.
- **Backup/archival:** protects critical data against corruption or accidental deletion.

If outputs must be kept for months while Job objects are needed in-cluster for only a day, use a short Job TTL and store artifacts/logs in independent systems with longer retention policies.

## 15. Safe Cleanup Workflow

Before deleting a Job or related resources, determine which data must be preserved:

1. Confirm the Job is in Complete or Failed status.
2. Record run ID, Job name, start/completion times, conditions, and image reference in tracking systems if needed.
3. Confirm artifacts were completely written with manifests/checksums.
4. Confirm logs were shipped or accept a short debug window.
5. Verify the Job/Pod is no longer needed for investigation or retries.
6. Apply appropriate TTL or CronJob history limits.
7. Clean up PVCs, object storage, or auxiliary data under separate policies after checking ownership and retention.
8. Log cleanup actions to prevent repeats or accidental deletions.

For failed Jobs, keep them longer than succeeded Jobs when logs and states aid troubleshooting. However, avoid retaining every failed Pod forever; recurring failures can accumulate large volumes of objects and logs. Combine alerts, centralized logs, and per-workload retention.

## 16. Diagnosing Missing Logs or Missing Outputs

Start by checking whether the Job still exists, whether Pods remain, and where outputs were written:

~~~bash
# Check Jobs and CronJob history
kubectl get jobs -n analytics
kubectl get cronjobs -n analytics

# Inspect Job details and termination conditions
kubectl describe job <job-name> -n analytics

# Find Pods by Job name
kubectl get pods -n analytics -l batch.kubernetes.io/job-name=<job-name> -o wide

# View logs if the Pod still exists
kubectl logs <pod-name> -n analytics

# Check PVC and mount status
kubectl get pvc -n analytics
kubectl describe pvc <claim-name> -n analytics

# Inspect the CronJob's Job template, including TTL/history policies
kubectl describe cronjob <cronjob-name> -n analytics
~~~

Common indicators:

| Indicator | Possible Causes | What to Check |
|---|---|---|
| Job Complete yet no output file | Written only to `emptyDir`/container filesystem, or upload incomplete | Check volumes, object URI, exit path, and manifest |
| Job deleted before debugging | Low TTL or small CronJob history limit | Check cleanup settings and log backend |
| `kubectl logs` cannot find Pod | Pod garbage-collected or Job deleted | Search centralized logs by Job/run ID |
| Logs missing trailing lines | Process hit `SIGKILL`, buffers unflushed, or collector failed to ship | Check termination reason, grace period, and ingestion lag |
| PVC remains after Job deleted | PVC managed independently from the Job | Check claim owner, labels, and cleanup policy |
| Artifacts overwritten | Retries/shards reused the same key | Use run IDs, attempt IDs, or idempotency keys |
| CronJob has no older Jobs | History limits or TTL cleaned them up | Check history limits, TTL, and run schedule |
| Many Jobs/Pods accumulating | No TTL/history policy or cleanup controller error | Check TTL controller, CronJob spec, and quotas |
| Centralized logs have no entries | Agent error, wrong filter, full buffer, or backend rejecting | Check agent status, dropped events, and ingestion lag |

Once a Job is deleted and logs were not shipped, Kubernetes cannot recover lost stdout/stderr. If artifacts were not written to durable storage, the task may need to re-run from source data. Protect outputs and logs in the Job design itself rather than waiting until cleanup.

## 17. Example CronJob with Retention and Per-Run Output

The example below keeps several recent runs, sets a per-Job TTL, and saves outputs to a PVC:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-export
  namespace: analytics
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 604800
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: exporter
              image: example/exporter:v2
              env:
                - name: OUTPUT_ROOT
                  value: /exports
              command:
                - /app/export
                - --output-root
                - /exports
              volumeMounts:
                - name: export-data
                  mountPath: /exports
          volumes:
            - name: export-data
              persistentVolumeClaim:
                claimName: nightly-export-data
~~~

PVC `nightly-export-data` is assumed to exist in the `analytics` namespace with adequate capacity. The application must create a dedicated directory per run ID so prior days' outputs are not overwritten. The one-week TTL and history limits are illustrative; Jobs may be deleted by the history controller before TTL expires if run counts exceed retention limits. Data on the PVC persists after Jobs/Pods are deleted, so a separate policy is needed to prune old export directories.

`timeZone` requires a Kubernetes version supporting that field. If the cluster lacks support, configure the schedule in the controller's timezone and document the time convention clearly. Do not treat this example as a default production configuration without verifying StorageClass, PVC, resource, and retention requirements.

## 18. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Writing outputs only to `emptyDir` | Outputs vanish when Pod is deleted | Use object storage, database, or appropriate PVC |
| Treating stdout as an artifact | Logs lack schemas/retention guarantees for consumers | Store artifacts separately; log only progress and references |
| Setting TTL to 0 for all Jobs | Quickly loses ability to inspect in-cluster status/logs | Pick TTLs for debugging needs; ship logs first |
| Setting CronJob history limits to 0 | No in-cluster Job history remains after cleanup | Use only when status/logs are persisted elsewhere |
| Reusing the same object key across retries | Outputs may overwrite or mix together | Scope by run/attempt/shard and enforce idempotency |
| Expecting Job cleanup to delete PVCs | Volumes linger unexpectedly or risk accidental deletion | Manage PVCs independently from Jobs with clear ownership |
| Relying solely on Events for audits | Events expire or get garbage-collected | Ship audits/logs to a backend with suitable retention |
| Log collector shipping after Pod deletion | Tail logs or entire logs lost | Collect continuously, buffer, and monitor ingestion lag |
| Retaining Jobs indefinitely | Accumulates API objects and complicates operations | Use TTL/history limits and external observability |

## 19. Self-Check

1. Does Job Complete prove output files were durably saved? **No.** Job status reflects only controller completion criteria; the application must confirm outputs committed to proper storage.
2. Does data in `emptyDir` survive Pod deletion? **No.** `emptyDir` is bound to the Pod lifecycle.
3. When does `ttlSecondsAfterFinished` begin counting? **When the Job transitions to Complete or Failed.**
4. Does TTL-after-finished automatically delete independent PVCs? **No.** It cleans up the Job and dependent objects; independent PVCs need separate policies.
5. What do CronJob history limits control? **The number of recent successful and failed Jobs retained, not log/artifact retention duration.**
6. Why is a run ID needed for outputs of retried or parallel Jobs? **To avoid overwriting/mixing outputs across runs, attempts, or shards.**
7. Is `kubectl logs` a long-term log archive? **No.** Logs depend on Pods, nodes, and runtimes; centralized logging is required for long retention.
8. If both history limits and TTL are configured, which controls Job retention? **The Job can be deleted by whichever cleanup mechanism triggers first; design retention accounting for both.**

Managing outputs, logs, and cleanup are three distinct parts of the background task lifecycle. Persist artifacts in durable storage keyed by run ID, ship logs continuously to a centralized backend, and use Job TTL/CronJob history limits to bound Kubernetes objects. Job Complete confirms only orchestration criteria; applications must verify outputs were completely written. Before cleaning up Jobs, Pods, or PVCs, check ownership and retention to preserve investigation evidence without accumulating unnecessary resources.
