# Executing a Finite Task with Safe Retries and Persisting Results

A Kubernetes Job runs a finite task until it reaches the desired number of completions. When a Job's Pod fails, the Job controller can create another Pod to retry. This helps tasks tolerate transient errors, yet it also means the program may execute multiple times.

A safe batch task must identify work with a stable ID, distinguish retryable errors from unrecoverable ones, cap retry attempts, and persist results somewhere that outlives the Pod. If the first attempt produces a side effect yet the Pod loses connectivity before reporting success, the subsequent attempt must recognize the work was already processed or repeat safely without duplicating side effects.

This hands-on exercise builds a Kubernetes Job processing a fixed task ID. The Job intentionally fails on the first attempt to simulate a transient error, then retries and writes the result to a PersistentVolumeClaim (PVC). Finally, you delete and recreate the Job with the same task ID to confirm the saved result is safely reused.

## 1. Objectives and Prerequisites

After this exercise, learners will be able to:

- Distinguish a Job from a Deployment and CronJob.
- Configure `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds`, and `restartPolicy`.
- Explain why a Job may execute a task multiple times and does not automatically guarantee exactly-once execution.
- Use a stable task ID as an idempotency key.
- Persist results to a PVC to survive across Pod lifecycles.
- Write results in a way that minimizes partial files using temporary files and atomic rename.
- Observe failed Pods, retry Pods, Job conditions, logs, and final outputs.
- Design bounded retries and avoid duplicating business side effects.

### Execution Flow

~~~mermaid
flowchart TD
    A[Job created] --> B[Pod attempt 1]
    B --> C{Task outcome}
    C -->|Transient error| D[Record simulated failure marker]
    D --> E[Pod terminates with failure]
    E --> F[Job controller waits backoff]
    F --> G[Next Pod attempt]
    G --> H{Result already exists?}
    H -->|No| I[Process by task ID]
    I --> J[Write temp file]
    J --> K[Atomic rename to result file]
    K --> L[Job Complete]
    H -->|Yes| M[Skip duplicate side effect]
    M --> L
~~~

## 2. How Jobs, Pods, and Retries Work

A Job is an API object describing one or more completions of a task. The Job controller creates Pods, tracks status, and creates replacement Pods as needed until the target completions are reached or the failure limit is hit.

| Field | Meaning |
| --- | --- |
| `completions` | Number of successful completions required |
| `parallelism` | Maximum Pods running concurrently for the Job |
| `backoffLimit` | Number of failed retries allowed before the Job is marked Failed |
| `activeDeadlineSeconds` | Maximum duration the Job is allowed to run; applies to the entire Job |
| `restartPolicy` | For Jobs, only `Never` or `OnFailure` is allowed |
| `ttlSecondsAfterFinished` | Duration to retain the Job after Complete/Failed before TTL controller cleans up the Job and dependent Pods |

With `restartPolicy: Never`, a failed container/Pod is preserved as a record and the Job controller creates a new Pod. This is convenient for the lab because each attempt has its own Pod and logs. With `restartPolicy: OnFailure`, kubelet can restart containers inside the same Pod; you must inspect both container restart counts and Job status.

The Job controller applies exponential backoff between attempts. Limiting retries prevents persistent faults from creating infinite loops. `activeDeadlineSeconds` acts as an overall time guardrail, useful when a program hangs instead of exiting.

### Jobs Do Not Guarantee Exactly-Once Execution

A `Complete` Job condition means Kubernetes observed the required number of successful completions. It does not prove every line of code ran only once. For example:

1. A task sends a request to create an invoice to an external system.
2. The external system creates the invoice successfully.
3. The connection drops before the Pod receives the response.
4. The Pod exits with an error and the Job spawns a new attempt.
5. If the new attempt creates another invoice without checking, the customer may be billed twice.

Therefore, tasks must be designed for at-least-once semantics: work may be redelivered, yet multiple executions for the same work ID must not produce duplicate business side effects.

## 3. Idempotency Keys and Safe Result Writing

An idempotent operation can be executed repeatedly while the final business outcome remains equivalent to executing it once. A common pattern is binding a stable identifier to the work item.

| Component | Example | Purpose |
| --- | --- | --- |
| Job name | `generate-report` | Identifies the Kubernetes Job object |
| Pod name | `generate-report-xxxxx` | Identifies a single Pod run; changes on retry |
| Task ID | `report-2026-12-02-001` | Identifies the business work item; stays constant across all retries |
| Result key | `/results/report-2026-12-02-001.json` | Storage location keyed by task ID |

Do not use Pod name, current timestamp, or retry count as an idempotency key. Those values change across executions and can produce multiple records for the same unit of work.

### File Writing Pattern in the Lab

The lab uses a PVC to store results. The program:

1. Checks whether the result file for the task ID already exists.
2. If it exists, reads the result and exits successfully without re-executing side effects.
3. If it does not exist, creates a temporary file in the same directory.
4. Writes the complete deterministic result to the temporary file.
5. Uses `mv` to rename the temporary file to the final result file.

Renaming within the same filesystem is generally atomic at the filename level: readers see either the old file or the complete file, avoiding partially written files. This alone does not guarantee data is durably flushed across power loss or storage failure; production applications must adhere to filesystem and backend `fsync`/durability requirements. This example uses deterministic output per task ID, so even duplicate writes produce identical content.

This illustrates the file-output technique in a lab setting. For real business workflows, deduplication and side effects must be protected within the same transaction or by an API accepting an idempotency key. A standalone marker file is not a reliable distributed lock across node partitions or concurrent workers.

### Database Handling Pattern

For databases supporting unique constraints and transactions, `task_id` can serve as a unique key:

~~~sql
BEGIN;

INSERT INTO task_results (task_id, status, result_json)
VALUES ('report-2026-12-02-001', 'completed', '{"total":42}')
ON CONFLICT (task_id) DO NOTHING;

COMMIT;
~~~

This SQL snippet only illustrates saving results with a unique key. In real systems, business data updates and idempotency recording must occur within the same transaction or use an equivalent consistency protocol. When calling external services, pass the same idempotency key if the API supports it.

## 4. Preparing the Cluster and Result Storage

You need:

- A Kubernetes cluster and `kubectl` pointing to the right context.
- Permissions to create Namespaces, PersistentVolumeClaims, Jobs, and read Pod logs.
- A default StorageClass with dynamic provisioning, or knowledge of the StorageClass name provided by the cluster.

Verify context and storage:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
~~~

If the cluster has no default StorageClass, add `storageClassName` matching the StorageClass provided by your environment in the PVC manifest. Do not guess StorageClass names.

Create a working directory and save the PVC manifest as `task-storage.yaml`.

## 5. Creating the Namespace and PersistentVolumeClaim

The PVC stores results independently of Pods and Jobs. When a Pod retries or a Job is deleted, the PVC remains because the Job does not own the PVC via an owner reference.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: finite-task-lab
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: task-results
  namespace: finite-task-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Apply and verify:

~~~bash
kubectl apply -f task-storage.yaml
kubectl get pvc task-results -n finite-task-lab
kubectl describe pvc task-results -n finite-task-lab
~~~

Expected result: the PVC transitions to `Bound`. If it remains `Pending`, check the StorageClass, provisioner, storage quota, and PVC events before creating the Job.

`ReadWriteOnce` allows the volume to be mounted read-write by one node at a time; it does not mean only a single Pod on that node may mount it. The lab runs one Job Pod at a time. When multiple concurrent workers across multiple nodes are needed, select an access mode and storage backend that satisfy the requirement, or use an appropriate database or object storage.

## 6. Creating a Job with a Simulated Transient Error

The sample task generates a report result with a fixed total of 42. `TASK_ID` stays constant across retries. On the first run, the program writes a marker to the PVC and exits with error code 1. On the next run, it sees the marker, processes the task, and writes the result.

Save the following manifest as `finite-task.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
  namespace: finite-task-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 300
  template:
    metadata:
      labels:
        app: finite-task
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36.1
          env:
            - name: TASK_ID
              value: report-2026-12-02-001
          command:
            - /bin/sh
            - -c
          args:
            - |
              set -eu
              mkdir -p /results

              case "$TASK_ID" in
                ""|*[!a-zA-Z0-9._-]*)
                  echo "invalid TASK_ID" >&2
                  exit 2
                  ;;
              esac

              RESULT_FILE="/results/$TASK_ID.json"
              FAIL_MARKER="/results/$TASK_ID.fail-once"

              if [ -s "$RESULT_FILE" ]; then
                echo "result already exists; skipping duplicate work"
                cat "$RESULT_FILE"
                exit 0
              fi

              if [ ! -f "$FAIL_MARKER" ]; then
                MARKER_TMP="$FAIL_MARKER.tmp.$$"
                printf '%s\n' "transient failure simulated" > "$MARKER_TMP"
                mv "$MARKER_TMP" "$FAIL_MARKER"
                echo "simulated transient error; this attempt will fail"
                exit 1
              fi

              RESULT_TMP="$RESULT_FILE.tmp.$$"
              printf '{"task_id":"%s","status":"completed","items_processed":3,"total":42}\n' "$TASK_ID" > "$RESULT_TMP"
              mv "$RESULT_TMP" "$RESULT_FILE"

              echo "result committed:"
              cat "$RESULT_FILE"
          volumeMounts:
            - name: results
              mountPath: /results
      volumes:
        - name: results
          persistentVolumeClaim:
            claimName: task-results
~~~

Key fields:

- `completions: 1`: only one successful completion is required.
- `parallelism: 1`: runs only one Pod concurrently under normal conditions for this Job.
- `backoffLimit: 2`: permits retries when Pods fail.
- `activeDeadlineSeconds: 300`: bounds overall runtime of the Job.
- `restartPolicy: Never`: each failed attempt produces its own Pod, making logs easy to inspect.
- `TASK_ID`: stable business identifier independent of Pod name.
- PVC mounted at `/results`: preserves the marker and results across Pod retries.

The marker only simulates a transient error in the lab. Do not use this marker pattern to coordinate multi-worker production workflows.

## 7. Running the Job and Observing the Retry

Create the Job:

~~~bash
kubectl apply -f finite-task.yaml
kubectl get job generate-report -n finite-task-lab
kubectl get pods -n finite-task-lab -l job-name=generate-report -o wide
~~~

Wait for the Job to complete:

~~~bash
kubectl wait --for=condition=complete job/generate-report \
  -n finite-task-lab --timeout=180s
~~~

The Job should have one simulated failure followed by one success. Inspect the Pods:

~~~bash
kubectl get pods -n finite-task-lab -l job-name=generate-report
kubectl describe job generate-report -n finite-task-lab
kubectl get events -n finite-task-lab --sort-by=.metadata.creationTimestamp
~~~

Read logs across attempts:

~~~bash
kubectl logs -n finite-task-lab -l job-name=generate-report \
  --all-containers=true --prefix=true
~~~

Expected result:

- The first attempt logs `simulated transient error` and exits with failure.
- The Job controller creates a new Pod after a backoff delay.
- The subsequent attempt finds the marker, writes the result file, and exits successfully.
- The Job has condition `Complete` and `status.succeeded` equal to 1.
- The PVC remains `Bound`.

If the Job fails to complete, check Pod events, image pull, PVC mount, quotas, and `activeDeadlineSeconds`. Do not delete the Job immediately on failure; keep logs and events to identify the cause.

## 8. Verifying the Saved Result

The successful run prints the result file contents to its logs:

~~~bash
kubectl logs -n finite-task-lab job/generate-report
~~~

Output looks like:

~~~json
{"task_id":"report-2026-12-02-001","status":"completed","items_processed":3,"total":42}
~~~

The file is stored at:

    /results/report-2026-12-02-001.json

The `/results` directory resides on PVC `task-results`, not inside the container's writable layer. Therefore, the contents survive after the Pod finishes.

You can check the PVC:

~~~bash
kubectl get pvc task-results -n finite-task-lab
kubectl describe pvc task-results -n finite-task-lab
~~~

To read the file directly, you can create a reader Pod mounting the same PVC. With `ReadWriteOnce`, ensure the reader runs on the same node that mounted the volume or wait for storage detach/attach per the CSI driver's capabilities. With a storage backend supporting `ReadWriteMany`, another Pod on a different node can mount it according to backend semantics.

## 9. Rerunning the Same Task ID to Verify Idempotency

A Completed Job does not rerun automatically when reapplying the same manifest. To simulate resubmitting the same work item, delete the Job object while preserving the PVC:

~~~bash
kubectl delete job generate-report -n finite-task-lab --cascade=foreground --wait=true
kubectl apply -f finite-task.yaml
kubectl wait --for=condition=complete job/generate-report \
  -n finite-task-lab --timeout=120s
kubectl logs -n finite-task-lab job/generate-report
~~~

The new run has a new Job UID and Pod name, while `TASK_ID` stays unchanged. The program finds the existing result file and exits successfully without rewriting business results. The logs should show:

    result already exists; skipping duplicate work

This proves the result persisted on the PVC after the old Job was deleted and resubmitting the same task ID did not generate a duplicate result.

If you change `TASK_ID` to a different value and create a new Job, the program treats it as a distinct work item and creates a new result file. In production, task IDs must be derived deterministically from unique business identifiers, never generated randomly on each retry.

## 10. Distinguishing Transient Errors from Non-Retryable Errors

Retries are only helpful when the underlying cause is likely to clear. Repeating an invalid request or a permanently rejected action usually only adds load and prolongs incidents.

| Error Type | Examples | Handling Direction |
| --- | --- | --- |
| Transient | Network timeout, HTTP 503, database failover, rate limit with retry guidance | Retry with backoff, cap attempts, and preserve the same idempotency key |
| Recoverable after waiting | API rate limit, brief dependency overload | Respect `Retry-After` if present; reduce concurrency and retry with bounds |
| Permanent data error | Missing required field, invalid schema, nonexistent customer ID | Mark as business failure, route to dead-letter or manual review queue |
| Permanent auth/config error | Forbidden, wrong credentials, missing image | Stop blind retries; fix permissions or configuration first |
| Ambiguous outcome | External request timed out after sending; unclear if side effect committed | Query by idempotency key or retry with the same key against a deduplicating API |

Within applications, retries should include timeouts, backoff, and jitter so multiple workers do not hammer a dependency simultaneously. Avoid stacking unbounded retry layers, as a single request can trigger far more calls than expected.

Kubernetes Jobs provide a Pod-level retry policy. Error classification logic inside the program still needs deliberate design; not every non-zero exit code carries the same meaning.

## 11. Where Should Results Be Stored?

A PVC is suitable when tasks need durable files inside the cluster. Depending on requirements, results may be stored in several places:

| Storage Location | Best Suited When | Key Considerations |
| --- | --- | --- |
| PVC/CSI volume | Task produces files, reports, artifacts, or checkpoints that must survive Pod restarts | Access mode, attach/detach, backups, reclaim policy, and readability from other workers |
| Database | Structured results requiring queries, unique constraints, and transactions | Schema, transaction boundaries, idempotency keys, and connection management |
| Object storage | Large files, artifacts, or results shared outside the cluster | Stable object keys, versioning, checksums, and access control |
| Message broker | Task emits events for downstream systems | Deduplication, delivery semantics, ordering, and dead-letter queues |

Never store critical results solely in the container filesystem or `emptyDir` if they must survive Pod retries. Those storage areas can vanish when Pods are recreated or rescheduled.

### Protecting Results from Partial Writes

For file outputs:

- Write to a temporary file on the same filesystem.
- Flush/close the file before publishing the result.
- Rename the temporary file to the final name using an appropriate filesystem rename.
- Store metadata or checksums if corruption detection is needed.
- Never mark the Job successful before results are durably committed.

For object storage, typically upload to a temporary or versioned key and then publish a final manifest/metadata record. Do not assume object renames are atomic like filesystem renames.

For databases, use transactions and unique constraints to guarantee two executions of the same task ID do not produce two business records.

## 12. Parallel Jobs and Per-Work-Item Idempotency

A Job can handle multiple completions:

- `completions: 10`: ten completions required.
- `parallelism: 3`: up to three Pods running concurrently.

If work items are independent and need shard indices, you can use an Indexed Job with `completionMode: Indexed`. Each worker receives a completion index and builds an idempotency key combining the base task ID and index, such as `daily-export-2026-12-02-07`.

Never have multiple parallel workers write to the same output file without synchronization. Each shard should write its own key/file; a final aggregation step publishes the complete result only once all shards succeed.

When guaranteeing a single write of an aggregated result, use database transactions, compare-and-set, or a coordinator with leases/fencing. `parallelism: 1` reduces contention in the lab, but it does not prove a production system can never experience two overlapping executions.

## 13. Jobs and CronJobs

Jobs suit one-off finite tasks such as generating a report, processing a batch of data, or controlled migrations. CronJobs create Jobs on a schedule and add schedule-handling policies.

| CronJob Field | Meaning |
| --- | --- |
| `schedule` | Cron expression defining the schedule |
| `concurrencyPolicy: Forbid` | Do not start a new Job if the previous Job is still running |
| `concurrencyPolicy: Replace` | Replace the currently running Job with a new Job per policy |
| `startingDeadlineSeconds` | Window allowed to start a missed schedule |
| `suspend` | Pause scheduled Job creation |

CronJobs do not eliminate the need for idempotency. A schedule can run late or be retried; derive the task ID from the task type and scheduled timestamp so the same scheduled period always shares the same idempotency key.

Example key naming rule:

    monthly-report:2026-12

If the same December period is resubmitted, the worker still looks up the same key and avoids creating a duplicate business report.

## 14. Observation and Diagnostics

The following commands help monitor a Job's lifecycle:

~~~bash
kubectl get jobs -n finite-task-lab
kubectl describe job generate-report -n finite-task-lab
kubectl get pods -n finite-task-lab -l job-name=generate-report -o wide
kubectl get pods -n finite-task-lab -l job-name=generate-report \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName
kubectl get events -n finite-task-lab --sort-by=.metadata.creationTimestamp
kubectl logs -n finite-task-lab -l job-name=generate-report \
  --all-containers=true --prefix=true
kubectl get pvc task-results -n finite-task-lab
~~~

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Job creates no Pods | Quota, admission policy, scheduler, or Job config error | `kubectl describe job`, namespace events, and ResourceQuota |
| Pod Pending | Insufficient CPU/memory, unmatched node selector, or unattached volume | Pod events, node allocatable, PVC/PV, and topology |
| Pod ImagePullBackOff | Invalid image/tag/registry credentials | Pod events and image reference |
| Pod fails repeatedly | App bug, dependency, permissions, or data error | Logs per Pod, exit code, and backoff count |
| Job reaches backoffLimit | Failure count exceeded policy | `kubectl describe job`, failed Pods, and logs |
| Job runs too long | Deadlock, un-timed-out request, or hung dependency | Active deadline, application timeouts, and external dependencies |
| Job Complete yet no result | Program exited success before committing or wrote to wrong path | Logs, PVC mount, result key, and transaction boundaries |
| Retry creates duplicate result | Task ID changed or non-idempotent side effect | Check idempotency key, unique constraints, and API deduplication |
| PVC Pending | Missing StorageClass/provisioner or insufficient capacity | PVC events and StorageClass |
| New Job reports result already exists unexpectedly | Reused task ID or improperly scoped result key | Check task ID generation rules and data namespace |

## 15. Completion Criteria

Mark the exercise complete when you have the following evidence:

- [ ] PVC `task-results` transitions to `Bound`.
- [ ] Job `generate-report` is created with `completions: 1`, `parallelism: 1`, and `backoffLimit: 2`.
- [ ] The first attempt writes the marker and exits with failure per scenario.
- [ ] Job controller creates a retry Pod.
- [ ] The subsequent attempt writes the result and the Job transitions to `Complete`.
- [ ] Logs show the task ID and result contents.
- [ ] Deleting and recreating the Job with the same manifest does not produce duplicate results.
- [ ] The rerun prints the existing-result message and exits successfully.
- [ ] You can explain why Jobs do not guarantee exactly-once execution.
- [ ] You can describe how to handle idempotency when tasks have side effects outside the cluster.

### Evidence to Save

| Evidence | Contents |
| --- | --- |
| Job description | `status.succeeded`, `status.failed`, conditions, and backoff |
| Pod list | Names, phases, and timestamps of each attempt |
| Pod logs | Simulated failure message, retry, and result commit |
| PVC | `Bound` status and volume name |
| Result output | Task ID, status, and result value |
| Rerun | Log line `result already exists` after recreating the Job with the same task ID |

## 16. Cleaning Up the Lab Environment

After saving evidence, delete the Job and PVC:

~~~bash
kubectl delete job generate-report -n finite-task-lab --ignore-not-found
kubectl delete pvc task-results -n finite-task-lab
kubectl delete namespace finite-task-lab
~~~

Delete the PVC only after saving any results you want to retain. When a PVC is deleted, the PersistentVolume and backend data may be deleted or retained depending on the StorageClass/PV reclaim policy. Do not assume namespace deletion is a safe archiving operation.

## 17. Common Misconceptions

- **A Job runs the program exactly once:** incorrect. A Job can spawn retry Pods and a task may run multiple times.
- **Retry Pods always keep the same Pod name:** incorrect. `restartPolicy: Never` creates a new Pod for the next attempt.
- **Job Complete proves side effects occurred only once:** incorrect. It only means Kubernetes observed enough successful completions.
- **Pod logs are durable result storage:** incorrect. Logs are for observability; use PVCs, databases, or object storage for results.
- **Using the current timestamp as a task ID is safe:** incorrect. Retries generate different timestamps and can be treated as brand-new tasks.
- **`parallelism: 1` guarantees two executions never overlap:** incorrect under all failure modes. Node partitions or communication loss can create overlapping executions.
- **Atomic rename solves all side effects:** incorrect. It publishes complete files on the same filesystem; it does not make payments, emails, or database updates exactly-once.
- **Retrying every error is good:** incorrect. Data, permission, or configuration errors require stopping and fixing the root cause.
- **Deleting a Job deletes its PVC:** incorrect with this manifest. A PVC is an independent object; delete it separately when results are no longer needed.
- **CronJobs guarantee no duplicate runs:** incorrect. CronJobs still require stable task IDs and idempotent logic.

## Self-Check

**Scenario 1:** A Pod sends a report-generation request to an external system; the system creates the report successfully, but the response times out. The Job retries. How do you avoid creating the report a second time?

**Scenario 2:** Why must `TASK_ID` remain constant when Pod names change across retries?

**Scenario 3:** The Job is Complete and its Pods have been deleted. Why do results remain if written to a PVC?

**Scenario 4:** When should a Job use `restartPolicy: Never` instead of `OnFailure`?

**Scenario 5:** A Job has `completions: 20` and `parallelism: 5`. How should idempotency keys be designed so each work item can retry independently?

**Scenario 6:** Why should `backoffLimit` and `activeDeadlineSeconds` be used together?

**Scenario 7:** An email-sending task cannot be rolled back. What mechanism prevents duplicate emails on retry?

Suggested answers:

1. Use a stable idempotency key for the report-generation request; the receiving system must atomically look up or record the key and return the prior result when the key has already been processed.
2. Pod name identifies an execution attempt, whereas task ID identifies the business work item. Preserving task ID ensures all retries reference one result and one side effect.
3. PVCs are independent of Pods. Pods mount the volume to write files; when Pods are deleted, data on the volume persists per the storage lifecycle and reclaim policy.
4. `Never` creates a new Pod after a failed attempt, keeping per-attempt logs and exit statuses separate. `OnFailure` restarts containers within the same Pod, which can suit fast kubelet retries in the same Pod environment.
5. Use a key combining the batch ID and completion index, such as `batch-2026-12-02-07`, so each shard has its own result and retries do not duplicate shards.
6. `backoffLimit` caps attempt count; `activeDeadlineSeconds` caps total elapsed time. A task needs both attempt limits and time limits.
7. Persist delivery state by message/email ID using a unique constraint or outbox pattern, and pass an idempotency key to the provider if supported. Mark completion only after confirmed delivery evidence.

A reliable Job accepts the possibility of re-execution, preserves work identity, bounds retries, and durably commits results before reporting success. Kubernetes orchestrates the Pod lifecycle; applications and storage systems must ensure business side effects are not duplicated.
