# Designing Repeatable Workloads Safe Against Retries or Duplicate Execution in Kubernetes

## Learning Objectives

A Kubernetes **Job** runs a finite workload until completion criteria are met; a **CronJob** creates Jobs on a schedule. Both provide orchestration and retries, yet **neither guarantees a business operation executes strictly once**. Pods can be replaced, containers can restart, Jobs can be recreated, and CronJobs can miss or create more than one Job for the same scheduled tick. If a program sends emails, writes reports, or transfers funds without deduplication, a single retry can become a data integrity error.

This lesson belongs to the **Jobs and CronJobs** chapter of the Kubernetes track, bridging Pods, Deployments, scheduling, storage, and RBAC with deploying, monitoring, and troubleshooting workloads under **desired-state and safe-operations** principles.

After this lesson, you will be able to:

1. Explain why Jobs/CronJobs must be designed assuming **reruns or duplicate executions** rather than defaulting to "exactly once."
2. Distinguish Pod runs, Jobs, CronJob schedule ticks, and **business operations**; choose stable idempotency keys.
3. Use unique constraints, transactions, upserts, or fenced claims/leases to limit duplicate side effects.
4. Understand the boundaries of `backoffLimit`, `restartPolicy`, `parallelism`, `completions`, `activeDeadlineSeconds`, and `concurrencyPolicy`.
5. Handle side effects outside the database via API idempotency keys, transactional outbox/inbox, and state reconciliation.
6. Test retries and two Jobs sharing a business key on a lab cluster, inspect logs and conditions, and design safely for production.

## 1. Why Can Kubernetes Run a Task More Than Once?

Suppose a daily Job generates a revenue report: reading data, summing totals, saving the report, and sending emails. Consider these incidents:

| Situation | What Kubernetes Sees | What May Have Happened in Business Logic |
|---|---|---|
| Container exits with non-zero code | Attempt failed; Job may retry | Report was written, but email send did not finish. |
| Node dies after database commit | Pod completion was never observed | Replacement Pod may rerun the write step. |
| Job runs slow and an operator creates another Job | Two differently named Jobs are running | The same data period is processed twice. |
| Controller replaces a Pod while old Pod is still terminating | An overlap window may occur | Two processes may write to the same external resource concurrently. |
| CronJob controller lags or hits errors | Schedule tick may be skipped or duplicated | Report period is missed or processed repeatedly. |
| HTTP timeout after receiver processed request | Program sees a connection error | External transaction committed even though client never got the response. |

**`Job.status.succeeded: 1` does not prove the logic started only once.** Likewise, `Job.status.failed` does not prove zero side effects occurred. Kubernetes orchestrates **attempts**; it does not understand business-system mutations.

### 1.1. Think At-Least-Once, Without Treating Schedules as Guaranteed

To recover from transient failures, systems allow retries: one business operation may undergo multiple attempts. That is the foundation of designing for **at-least-once execution**.

That does **not** mean CronJob promises every scheduled tick will definitely run: ticks can be skipped, Jobs may fail to schedule, or deadlines may expire. Prepare for **0, 1, or many attempts**, ensuring multiple attempts of the same operation produce no unwanted extra effects.

~~~mermaid
flowchart TD
    O["Business operation<br/>report:2026-11-28"]
    A["Job / Pod attempt A"]
    B["Job / Pod attempt B"]
    D[("Shared idempotency store<br/>unique business key")]
    Q{"Operation already committed?"}
    W["Write effect once<br/>inside transaction"]
    S["Skip duplicate write<br/>return prior result"]
    O --> A --> D
    O --> B --> D
    D --> Q
    Q -->|"No"| W
    Q -->|"Yes"| S
~~~

The "No" branch must be protected by **atomic check-and-write**. Two workers running `SELECT` then `INSERT` independently can both observe "not yet present," so this diagram only holds when the datastore enforces true concurrency control.

## 2. What Is Idempotency and How Do You Identify a Task?

An operation `f` is **idempotent** if repeating it with the same intent does not change the final outcome beyond executing it once:

\[
f(f(x)) = f(x)
\]

In business terms, specify **which effect** must not repeat:

- "Transition order status to `PAID`" can be idempotent if only one valid transition is recorded for that operation ID.
- "Add 100,000 VND to balance" is **not idempotent** if every call adds again.
- "Write day-D report via upsert on `(store_id, report_day)`" can be idempotent if computation and constraints are sound.
- "Send email to customer" is not inherently idempotent; retries may send two emails unless the receiver deduplicates.

### 2.1. Distinguishing Five Types of Identity

| Concept | Example | Purpose |
|---|---|---|
| **Pod attempt** | Pod UID, container restart count | Diagnose a specific execution attempt. |
| **Job** | `daily-report-289710` | Track the Kubernetes Job object. |
| **Schedule occurrence** | 02:00 on Nov 29 | Know the nominal schedule that spawned a Job. |
| **Business operation** | Nov 28 revenue report for store X | Identify the unique effect to produce. |
| **Idempotency key** | `report:store-X:2026-11-28` | Prevent multiple attempts from committing the same effect twice. |

### 2.2. Rules for Choosing an Idempotency Key

A good key:

1. **Invariant across retries:** for the same business operation, a new Pod, another Job, or a backfill uses the exact same key.
2. **Distinguishes genuinely distinct business items:** different stores, periods, or processing versions never collide.
3. **Represents the business period**, not necessarily the date when the process happens to run; a Job delayed past midnight still processes its designated period.
4. **Validates payload consistency:** same key with different request content must raise a conflict, not silently claim success.
5. **Stored in durable storage shared across Pods/Jobs**, not local memory, `emptyDir` files, or a process's environment variables.

Examples:

~~~text
invoice:order-4382:issue-v1
daily-report:store-17:2026-11-28:Asia_Ho_Chi_Minh
settlement:merchant-24:period-2026-W48
consumer:payments:event-5bb2a1
~~~

These keys are illustrative. Standardize formats, bound lengths, avoid sensitive PII, and define operation versioning clearly. **Never use Pod UID, Job name, or a fresh UUID generated on each retry as an idempotency key**: those turn every attempt into a new operation and defeat deduplication.

### 2.3. Three Different Protection Layers

| Layer | Tools | What Remains Unprotected |
|---|---|---|
| Kubernetes orchestration | Job retries, CronJob `Forbid`, replicas/`parallelism` | Business effects can still repeat. |
| Uniqueness within one datastore | Unique constraints, transactions, conditional updates | Does not automatically protect side effects in external systems. |
| End-to-end protection | Receiver-side idempotency keys, inbox/outbox, reconciliation | Requires policies for uncertain responses, expired TTLs, or payload mismatches. |

## 3. Deduplicating in the Database: Unique Constraints and Transactions

### 3.1. The "SELECT then INSERT" Fallacy

Two Pods can run simultaneously:

~~~text
Pod A: SELECT WHERE operation_key = X -> none found
Pod B: SELECT WHERE operation_key = X -> none found
Pod A: writes effect X                -> succeeds
Pod B: writes effect X                -> succeeds if unconstrained
~~~

A plain `SELECT` typically does not lock the entire gap between checking and updating. Let the **shared database** decide who gets to commit the operation.

### 3.2. PostgreSQL Example

~~~sql
CREATE TABLE processed_operations (
    operation_key TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE daily_reports (
    store_id TEXT NOT NULL,
    report_day DATE NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (store_id, report_day)
);
~~~

Safer algorithm:

~~~text
BEGIN TRANSACTION
  key := "daily-report:store-17:2026-11-28"
  hash := hash(canonical_input)

  INSERT processed_operations(key, hash)
      ON CONFLICT (operation_key) DO NOTHING

  IF insert affected 0 rows:
      read existing operation
      IF payload_hash differs -> raise KEY_REUSED_WITH_DIFFERENT_PAYLOAD
      ELSE -> return ALREADY_DONE, skip business update
  ELSE:
      compute result
      UPSERT daily_reports by (store_id, report_day)
      check invariants; if invalid then ROLLBACK
      if valid then COMMIT
END TRANSACTION
~~~

This is **pseudocode**. Implement with real transactions and error handling suited to your database/language, verifying isolation level, unique constraints, and commit status.

**Mandatory:** write the dedup marker **and the business effect inside the same transaction** when both live in the same DB. Committing the marker first and failing the report write causes retries to skip unfinished business work. Committing the report first and writing the marker later allows retries to double the effect.

### 3.3. Additive Updates Require Conditions

~~~sql
-- PostgreSQL illustration; affected_rows branch must be checked by code.
BEGIN;
INSERT INTO processed_operations (operation_key, payload_hash)
VALUES ('credit:order-4382', 'canonical-payload-hash')
ON CONFLICT (operation_key) DO NOTHING;

-- ONLY IF INSERT affected_rows = 1, execute:
UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'account-17';

-- If data/invariants invalid: ROLLBACK.
-- If key already existed: read/compare hash and prior result; do NOT UPDATE.
COMMIT;
~~~

Do not run the SQL verbatim: the conditional branch sits in comments to highlight the design. **Always running the UPDATE without checking the insert** still duplicates the effect. Real implementations must verify exactly one account updated, transaction errors, and payload hash matches.

A record marked "processed" yet computed for the wrong report period is still a bug. Idempotency only prevents repetition **per the operation definition**; it does not ensure business logic correctness. To re-run after fixing an algorithm, version the operation and replay intentionally.

## 4. Long Tasks: Claim, Lease, Fencing, and Checkpoints

A Job importing millions of records cannot easily fit inside a single transaction. Split work into chunks, persist state durably, and let workers **claim work atomically**:

~~~text
PENDING -> RUNNING(owner=A, lease_until=T, fence=7)
RUNNING -> SUCCEEDED(result)
RUNNING -> RETRYABLE_FAILED
RETRYABLE_FAILED -> RUNNING(owner=B, fence=8)
~~~

- **Lease** detects when ownership may have expired, **without automatically killing** the old worker. A network-partitioned worker might wake up after B already claimed the chunk.
- **Fencing token** monotonically increases whenever ownership changes; the write target must reject writes carrying stale tokens. Simply incrementing a counter without target-side enforcement is insufficient.
- **Checkpoints** per chunk need clear semantics so chunks are never marked `DONE` before their effects commit.
- **Data partitions** should have keys like `import:batch-88:chunk-0002`, with each chunk using its own transaction and unique key.

For Jobs with `completionMode: Indexed`, a completion index can represent one slice of data. Yet **an index can still run multiple attempts** after retries. Use `batch ID + index` as the business key—never just index `2`, since many batches share index `2`.

## 5. External Side Effects: API Idempotency and Outbox/Inbox

### 5.1. Timeouts Do Not Prove the Receiver Did Not Act

~~~text
Job sends POST /charge (request_id = payment-4382)
Payment provider processes successfully
Connection drops before Job receives response
Job sees timeout and prepares to retry
~~~

If it retries with a new key, the customer can be charged twice. You must:

1. Use a **stable idempotency key** matching the receiver API's contract (if supported).
2. Retry with the **exact same key and payload**.
3. When a response is uncertain, query transaction status by key or reconcile before creating a new effect.
4. Understand key TTLs, provider behavior for key reuse with different payloads, and partial transaction failures.
5. Never print tokens/secrets or sensitive payment data in Job logs.

If an external API lacks idempotency support, design reconciliation, business locks, or compensating actions. Increasing timeouts or setting `concurrencyPolicy: Forbid` cannot provide exactly-once guarantees.

### 5.2. Transactional Outbox and Consumer Inbox

To both update a DB and emit an event, never assume two independent operations will succeed together:

~~~text
COMMIT order update
CRASH before publishing event
~~~

Or:

~~~text
Publish event
CRASH before COMMIT order update
~~~

**Transactional outbox** writes the business change and an `outbox_events` row in the **same database transaction**. A separate publisher relays the event. If the publisher crashes **after sending but before marking sent**, the event may be published again.

~~~mermaid
flowchart LR
    J["Job processes operation X"]
    DB[("DB transaction<br/>business + outbox event")]
    P["Retry-capable publisher"]
    B["Broker / API"]
    I[("Consumer inbox<br/>unique event ID")]
    E["Target effect"]
    J --> DB --> P --> B --> I --> E
    P -.->|"retry same event ID"| B
~~~

**Receiver-side inbox/dedup** ensures duplicate events do not double the effect at the destination. Outbox does not eliminate duplicate messages; paired with safe consumption, it prevents lost events across commits.

### 5.3. Multi-Step Workflows

For steps A → B → C, retries must not assume everything starts from a blank slate. Use per-step checkpoints, short transactions where possible, a `PENDING/IN_PROGRESS/COMPLETED` state machine, and compensation plans when external non-DB side effects cannot roll back atomically.

**Never use `emptyDir` or local files to mark "funds transferred" or "email sent"**: local state vanishes when a Pod is replaced and is not shared with other Jobs.

## 6. Job Parameters Affecting Retries and Parallel Execution

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-worker
  namespace: jobs-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 300
  ttlSecondsAfterFinished: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              echo "Simulate operation report:store-17:2026-11-28"
              echo "No external side effect"
~~~

| Field | Purpose | Guarantees No Duplicates? |
|---|---|---|
| `completions` | Desired number of successful Pod completions | **No**: multiple attempts may pursue one completion. |
| `parallelism` | Target concurrency of Pods inside the Job | **No**: retries and independent Jobs still occur. |
| `backoffLimit` | Retry cap on errors | **No**: fewer attempts cannot undo already-committed effects. |
| `activeDeadlineSeconds` | Active runtime limit of the Job | **No**: effects may have occurred before expiration. |
| `restartPolicy: Never` | Typically spawns a new Pod on failure while retries remain | **No**: new Pods start with fresh ephemeral state. |
| `restartPolicy: OnFailure` | Kubelet may restart failing containers in the same Pod | **No**: the same container still re-executes logic. |
| `ttlSecondsAfterFinished` | Cleans up the Job and owned Pods after finishing | **No**: does not delete external transactions. |

Job Pod templates allow `restartPolicy: Never` or `OnFailure`, never `Always`. The typical default for `backoffLimit` is **6** unless special retry configurations are used. When `activeDeadlineSeconds` is exceeded, the Job can fail even with `backoffLimit` remaining.

With `parallelism: 1`, the Job aims for one active Pod at a time—**it does not promise strictly one execution across history**. A terminating old Pod and a newly created Pod can overlap externally. Manual Jobs can also share the same business key.

### 6.1. Indexed Jobs

~~~yaml
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
~~~

An Indexed Job assigns a completion index per work slice and exposes `JOB_COMPLETION_INDEX` to containers when supported. It **does not guarantee each index runs only a single attempt**. Business operation names must include both batch ID and index—e.g., `import:batch-88:partition-2`—and writes for that slice must remain idempotent.

## 7. CronJob: Schedules, Overlaps, and Non-Guarantees

CronJob creates **Jobs on a schedule**; the Job controller creates Pods. These are separate layers:

~~~mermaid
flowchart LR
    C["CronJob schedule"]
    J1["Job tick A"]
    J2["Job tick B"]
    P1["Pod attempt A1"]
    P2["Pod attempt A2 retry"]
    P3["Pod attempt B1"]
    D[("Shared idempotency store")]
    C --> J1
    C --> J2
    J1 --> P1
    J1 --> P2
    J2 --> P3
    P1 --> D
    P2 --> D
    P3 --> D
~~~

### 7.1. `concurrencyPolicy` Is Not a Distributed Lock

| Value | When a New Schedule Arrives While Prior Job Is Still Active | Limitation |
|---|---|---|
| `Allow` (default) | May create a new overlapping Job | Two periods or Jobs can write data concurrently. |
| `Forbid` | Does not create a new scheduled Job while prior Job of **same CronJob** is active | Does not block manual Jobs, other CronJobs, or in-Job retries. |
| `Replace` | Replaces active Job of same CronJob with a new Job | Deleting/replacing does not prove prior side effects stopped; external overlap possible. |

`Forbid` reduces overlap **between scheduled Jobs of the same CronJob**, not a database lock. A Pod can retry, a manual Job can run alongside, and another CronJob can target the same operation. Especially for stateful tasks, use `Replace` only after understanding cancellation and fencing/idempotency rules.

### 7.2. Key Scheduling Parameters

| Field | Meaning | Risk |
|---|---|---|
| `schedule` | Five-field cron expression, e.g., `"0 2 * * *"` | Indicates tick time only; does not define the report's business period. |
| `timeZone` | IANA timezone, e.g., `"Etc/UTC"` | Check version support and business timezone DST behavior. |
| `startingDeadlineSeconds` | Overdue schedules past this limit may be skipped | Setting too low relative to controller cadence can drop ticks unexpectedly. |
| `suspend` | Stops creating new **scheduled** Jobs | Does not stop active Jobs or block manual Jobs. |
| `jobTemplate` | Template for new Jobs | Updating template does not modify already-created Jobs. |
| `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` | Retains a few old Jobs for inspection | Not a backup for logs or business outcome records. |

The CronJob controller operates on a reconciliation loop; Jobs can be created late, ticks can be missed, or in certain scenarios more than one Job can be created for the same tick. Idempotency remains mandatory for side-effecting tasks.

**Distinguish deadlines:** `startingDeadlineSeconds` decides whether a late tick may still start; `activeDeadlineSeconds` decides how long a Job may stay active; per-request timeouts must be managed in code. With an extremely small `startingDeadlineSeconds` relative to the controller's reconcile interval, Jobs may fail to spawn as expected.

### 7.3. Business Periods and Time Zones

A CronJob generating **yesterday's revenue report in Asia/Ho_Chi_Minh** should not always rely on `date -u +%Y-%m-%d` at container startup to pick the period:

- A Job delayed past midnight can pick the wrong date.
- Backfilling an old period requires the exact key of **the period being reprocessed**.
- Other timezones observe DST: an hour may be skipped or happen twice.
- Manual Jobs created from a template may lack scheduled metadata carried by CronJob-spawned Jobs.

Recent Kubernetes versions attach `batch.kubernetes.io/cronjob-scheduled-timestamp` to scheduled Jobs; if relying on it, check version support and handle its absence. Better practice for business-critical tasks is passing explicit `business_period`/`operation_id` parameters or queuing periods to process in a database; retries preserve the same key.

## 8. Lab CronJob Manifest: Safe Schedule with Zero Side Effects

This example creates a **simulated CronJob** that only writes logs; it sends no emails, connects to no databases, and mutates nothing outside the cluster. `suspend: true` prevents automatic ticks during the lab while still allowing **two manual Jobs from the template** to illustrate duplicate execution.

Save as `cronjob.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: idempotency-demo
  namespace: jobs-lab
  labels:
    app: idempotency-demo
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 120
      ttlSecondsAfterFinished: 900
      template:
        metadata:
          labels:
            app: idempotency-demo
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command:
                - sh
                - -c
                - |
                  set -eu
                  period="$(date -u +%Y-%m-%d)"
                  operation_key="daily-report:lab:$period"
                  echo "SIMULATION operation_key=$operation_key"
                  echo "Real worker would atomically deduplicate this key"
                  sleep 3
                  echo "simulated_attempt_finished"
              resources:
                requests:
                  cpu: 20m
                  memory: 32Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
~~~

**Meaning and limitations:**

- Two Jobs on the **same UTC date** typically print the same `operation_key`, showing that distinct Job/Pod names do not mean distinct business work.
- `date -u` is purely for simulation; it is **unsafe** as a report-period key when backfilling, running late, or using other timezones.
- The script **does not actually perform deduplication**. In production, replace `echo` with transactions/unique constraints or API idempotency from Sections 3–5.
- `suspend: true` does not prevent authorized users from creating manual Jobs. `concurrencyPolicy: Forbid` does not coordinate those two manual Jobs.
- `timeZone` requires supporting Kubernetes versions; if an older API server rejects unknown fields, verify support before adjusting manifests.
- `ttlSecondsAfterFinished` cleans up Jobs/Pods upon completion, so lab logs may vanish after TTL. Production requires independent logging and business audit storage.

## 9. Hands-On: Seeing Retries and Two Jobs Sharing a Business Key

**Prerequisites:** a test cluster (`kind`, `minikube`, or an assigned lab namespace), valid kubeconfig, `kubectl`, and permissions to create Jobs/CronJobs. Never run in production. Work strictly in a `jobs-lab` namespace you own.

### Step 1 — Verify Target and Create Namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace jobs-lab
kubectl auth can-i create jobs.batch -n jobs-lab
kubectl auth can-i create cronjobs.batch -n jobs-lab
~~~

If you lack permission to create namespaces, use your assigned lab namespace and update **all** namespace references in commands and files. Never grant yourself `cluster-admin` RBAC to run tests.

### Step 2 — Create a Job That Fails Intentionally Once, Then Retries Successfully

To see the difference between **container restarts within the same Pod** and Pod replacement, use `restartPolicy: OnFailure` with a temporary `emptyDir`. Save as `retry-once.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-once
  namespace: jobs-lab
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 180
  ttlSecondsAfterFinished: 900
  template:
    spec:
      restartPolicy: OnFailure
      volumes:
        - name: scratch
          emptyDir: {}
      containers:
        - name: worker
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              if [ ! -f /work/attempted ]; then
                echo "first attempt: fail intentionally"
                echo "yes" > /work/attempted
                exit 17
              fi
              echo "next attempt: success"
          volumeMounts:
            - name: scratch
              mountPath: /work
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Apply and observe:

~~~bash
kubectl apply --dry-run=server -f retry-once.yaml
kubectl apply -f retry-once.yaml
kubectl -n jobs-lab get jobs,pods -o wide
kubectl -n jobs-lab wait --for=condition=complete job/retry-once --timeout=180s
kubectl -n jobs-lab describe job retry-once
~~~

On the first run, the script creates a marker in `emptyDir` and exits `17`. With `OnFailure`, kubelet normally restarts the container in the **same Pod**; the next run sees the marker and exits `0`. Retrieve the actual Pod name:

~~~bash
kubectl -n jobs-lab get pods -l batch.kubernetes.io/job-name=retry-once
kubectl -n jobs-lab logs POD_NAME -c worker
kubectl -n jobs-lab logs POD_NAME -c worker --previous
kubectl -n jobs-lab get pod POD_NAME -o yaml
~~~

Replace `POD_NAME` with the name from `get pods`. On older clusters, `batch.kubernetes.io/job-name` may be absent; inspect `--show-labels` and use `job-name=retry-once` if applicable. `--previous` only returns output if the container restarted and the runtime still retains logs.

**Important limitation:** `emptyDir` survives **container restarts inside the same Pod**, but is lost if the Pod is replaced or evicted from the node. If the node dies, the Job can spawn a new Pod and the script hits "first attempt" again. This is a retry demonstration, **not business-grade idempotency**.

### Step 3 — Spawn Two Independent Jobs from a Suspended CronJob

Save the Section 8 manifest into `cronjob.yaml`, then:

~~~bash
kubectl apply --dry-run=server -f cronjob.yaml
kubectl apply -f cronjob.yaml
kubectl -n jobs-lab get cronjob idempotency-demo -o yaml

kubectl -n jobs-lab create job manual-run-a --from=cronjob/idempotency-demo
kubectl -n jobs-lab create job manual-run-b --from=cronjob/idempotency-demo

kubectl -n jobs-lab get jobs,pods -o wide
kubectl -n jobs-lab wait --for=condition=complete job/manual-run-a --timeout=180s
kubectl -n jobs-lab wait --for=condition=complete job/manual-run-b --timeout=180s
kubectl -n jobs-lab logs job/manual-run-a
kubectl -n jobs-lab logs job/manual-run-b
~~~

When run within the same UTC day, both Jobs print the exact same `operation_key=daily-report:lab:YYYY-MM-DD`. Job/Pod names differ, yet the **business operation is identical**. CronJob `concurrencyPolicy: Forbid` did not stop two manual Jobs, even though both came from the same template.

Do not assume a **database duplicate** occurred here: the script only prints logs. In a real Job, two attempts sharing a key contend on a unique constraint/transaction so only one commits the effect.

### Step 4 — Inspect Jobs, Pods, Retries, and Events

~~~bash
kubectl -n jobs-lab get cronjobs,jobs,pods
kubectl -n jobs-lab describe cronjob idempotency-demo
kubectl -n jobs-lab describe job manual-run-a
kubectl -n jobs-lab get events --sort-by=.lastTimestamp
~~~

Compare `Job.status.succeeded`, Pod restart counts, Job conditions, start/completion times, and the **business key** in logs. Job Complete alone is insufficient: you must know how many unique operations the business receiver recorded.

### Step 5 — Cleanup

~~~bash
kubectl config current-context
kubectl -n jobs-lab get cronjobs,jobs,pods
~~~

Only if `jobs-lab` was created solely by you for this lesson and holds no other users' data or workloads:

~~~bash
kubectl delete namespace jobs-lab
~~~

Deleting the namespace deletes all namespaced objects inside it. It **does not undo** effects created by Jobs in real external APIs or databases. This lab intentionally creates zero external side effects.

## 10. Designing Retries by Failure Type and Total Retry Budget

Not all failures should be handled identically:

| Error Type | Example | Handling Strategy |
|---|---|---|
| **Transient** | HTTP 503, broker unavailable, network timeout | Bounded retries with exponential backoff, jitter, and unchanged idempotency key. |
| **Bad data** | Invalid JSON, missing required fields | Report permanent failure, route to error queue; do not retry infinitely on the same input. |
| **Idempotency conflict** | Same key with different payload hash | Raise conflict for investigation; do not treat as a valid duplicate. |
| **Config / RBAC error** | Forbidden, missing Secret | Fix config/permissions; Job retries will not self-heal. |
| **Resource shortfall** | OOMKilled, Pod Pending due to quota/taint | Check requests/limits, batch size, scheduling, and Events. |
| **Uncertain response** | External API times out after processing | Reconcile/query by the same key before issuing a new effect. |
| **Past business deadline** | Report past cutoff time | Mark missed/expired or controlled backfill; do not assume continuation is still valid. |

In-program retries **and** Job retries can multiply. If each container retries 5 times internally and the Job runs 4 attempts, dependencies can receive up to ~20 requests depending on logic and failure points. Define a **total retry budget**, per-request timeouts, and circuit breakers to prevent retry storms.

### 10.1. Shutdown and Cancellation

Jobs can be deleted, hit `activeDeadlineSeconds`, be replaced, or lose nodes abruptly. Workers should:

- Handle `SIGTERM` per runtime conventions; stop accepting new work and finish/abort in-flight steps within the deadline.
- Mark `DONE` only after the corresponding effect has committed.
- When forced to stop mid-way, persist resumable checkpoints rather than treating local state as complete.
- Never bet all safety on cleanup handlers: sudden node power loss may deliver no shutdown signal.

### 10.2. Scaling Parallelism Properly

When running multiple Pods or Jobs:

1. Partition data with explicit business keys.
2. Claim operations atomically, using leases/fencing if ownership can change.
3. Guard effects via DB transactions or target-side API idempotency.
4. Throttle load on databases, brokers, and external APIs.
5. Measure duplicate attempts and unique committed operations.

A mutex or marker file on a local filesystem does not solve concurrency across Pods on different nodes. With shared storage, use file locks only if filesystem semantics, network faults, and fencing genuinely meet application contracts.

## 11. Observing and Troubleshooting Jobs/CronJobs

### 11.1. Commands and Status Fields

~~~bash
kubectl -n jobs-lab get cronjobs,jobs,pods
kubectl -n jobs-lab describe cronjob idempotency-demo
kubectl -n jobs-lab describe job retry-once
kubectl -n jobs-lab get job retry-once -o yaml
kubectl -n jobs-lab get events --sort-by=.lastTimestamp
~~~

| Data | How to Read |
|---|---|
| `CronJob.status.lastScheduleTime` | Timestamp controller recorded scheduling a Job; does not prove business effect completed. |
| `CronJob.status.lastSuccessfulTime` (if present) | Last related Job completion per controller; does not replace business reconciliation. |
| `CronJob.status.active` | Jobs currently active per the CronJob. |
| `Job.status.active`, `succeeded`, `failed` | Pod/completion counters per controller; must read alongside conditions. |
| `Job.status.conditions[type=Complete/Failed]` | Whether the Job was marked complete or failed. |
| Pod `containerStatuses` and `lastState` | Exit code, `OOMKilled`, and restart count. |
| Pod logs and Events | App errors, image pulls, scheduling, quotas, or volumes. |

`kubectl logs job/JOB_NAME` is handy for simple single-Pod Jobs. With multiple Pods/attempts, select each Pod via labels/owner references and read its logs individually; never assume one Pod's logs represent the entire Job.

### 11.2. Business Metrics Matter More Than Complete Job Counts

- `operation_attempts_total`: total attempts broken down by outcome and error type.
- `operations_completed_total`: count of **unique business keys** committed.
- `duplicate_attempts_total`: count of keys already processed earlier.
- `idempotency_conflicts_total`: count of matching keys with differing payloads.
- `operation_age_seconds`: elapsed time from target period to commit.
- Retry counts, backoffs, operations `RUNNING` past lease, and fencing rejections.
- Missed/late schedules, outbox backlog, inbox errors, and reconciliation duration.

Never include sensitive payload contents or keys containing personal data in metric labels, as that leaks data and causes extreme cardinality.

A `Complete` Job where the business operation metric does not increment can mean either a **properly skipped duplicate** or a **silent failure that skipped business logic**. Logs/tracing should distinguish `DONE`, `ALREADY_DONE`, `RETRYABLE_FAILED`, and `PERMANENT_FAILED`.

### 11.3. Quick Triage Table

| Symptom | Hypothesis | Next Check |
|---|---|---|
| Job Failed after multiple Pods | Script error, exhausted backoff, Pod crash | `describe job/pod`, per-attempt logs, error classification. |
| Job hits deadline | Deadlock, slow dependency, infinite retry | Per-step timeouts, `activeDeadlineSeconds`, checkpoints/cancellation. |
| Job Complete yet duplicate invoices written | Key varies per Pod or missing uniqueness | Business key, transaction boundaries, payload hash, external API logs. |
| Two Jobs ran despite CronJob `Forbid` | Manual Job, another CronJob, alternate launch source | Owner references, CI/CD schedules, UIDs, and launch actors. |
| CronJob skips schedules | `suspend`, quota, deadline, timezone, controller lag | `describe cronjob`, Events, `lastScheduleTime`, controller schedule. |
| New Job misses recently edited template | Job created before `jobTemplate` update | Compare current Job spec with CronJob. |
| Pod Pending or `OOMKilled` | Resources/taints/quotas, oversized batch | Node, Pod events, requests/limits, memory profile. |
| External API timed out, commit state unknown | Response lost after receiver processed | Reconcile by idempotency key; do not immediately generate a new key. |
| Operation `RUNNING` after node failure | Lease/owner never renewed | Inspect lease, fencing token, DB state before reclaiming. |
| Old Jobs/logs missing | Cleaned up by TTL/history limits | Centralized logging/metrics, dedicated business audit store. |

## 12. Pre-Production Checklist

- [ ] Every attempt knows the exact **business operation ID** and data period; retries preserve the key.
- [ ] Dedup store is **durable and shared**, enforcing unique constraints or atomic compare-and-swap.
- [ ] Same key with different payload is detected and handled as a **conflict**, not silently treated as success.
- [ ] Dedup marker and business effect in the same DB are **committed atomically**.
- [ ] External non-DB side effects use API idempotency, inbox/outbox, or reconciliation workflows.
- [ ] Retries classify errors and include timeouts, exponential backoff/jitter, and an overall budget.
- [ ] `restartPolicy`, `backoffLimit`, `activeDeadlineSeconds`, `parallelism`, and `completions` are deliberately configured.
- [ ] `concurrencyPolicy`, `startingDeadlineSeconds`, `suspend`, and `timeZone` are clearly understood; `Forbid` is not treated as a distributed lock.
- [ ] Strategies exist for missed schedules, backfills, late runs, DST, and **business periods**.
- [ ] Task handles shutdown/checkpointing yet remains safe even if cleanup handlers never run.
- [ ] RBAC, ServiceAccount, Secrets, image digests, network policies, and resource requests/limits follow least privilege.
- [ ] Metrics/alerts track unique operations, duplicates, key conflicts, retries, and backlogs.
- [ ] Tested two Jobs sharing a key, retry after commit before response, Pod replacement, and external API failures.
- [ ] Runbook covers controlled replays and data reconciliation when outcomes are uncertain.

## 13. Self-Check Questions

1. Why does `Job.status.succeeded: 1` not prove business logic ran strictly once?
2. A CronJob uses `Forbid`, yet an operator creates two manual Jobs from its template. Why can both still process the same report period?
3. How do Pod UID, Job name, and business operation key differ? Which is suitable for deduplicating across retries?
4. Why does checking with `SELECT` and then inserting with `INSERT` in two separate statements still have a race condition?
5. If a dedup marker is committed before the business update, what bug happens if a crash occurs in between?
6. A Payment API times out, yet the receiver may have already processed it. How should you retry without double-charging?
7. Why can a transactional outbox publish the same event multiple times? What does the consumer need?
8. How do `restartPolicy: OnFailure` and `Never` differ regarding retries and `emptyDir` lifespan?
9. Does `activeDeadlineSeconds` replace timeouts on individual HTTP requests and database transactions?
10. Why can deriving a business key from the **execution** date fail during backfill Jobs?
11. Does an Indexed Job guarantee each completion index runs a single attempt?
12. Worker A's lease expired yet it can still write data while Worker B holds a new claim. Why is fencing needed at the write target?
13. A Job reports Complete yet `operations_completed_total` does not increase: what causes must you distinguish?

**Key takeaway:** Kubernetes helps **schedule, retry, and observe** Jobs/CronJobs; it **does not automatically guarantee exactly-once business effects**. Designing tasks resilient to repeated execution starts with stable business keys and datastores enforcing atomic uniqueness, transactions, or outbox/inbox/API idempotency—and only then choosing retries, concurrency, and deadlines. Verify outcomes **at the business layer**, not just by seeing a Pod or Job reach Complete.
