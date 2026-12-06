# Avoiding the Assumption That Self-Healing Automatically Fixes Logic Bugs or Recovers Data

Kubernetes has many self-healing mechanisms: kubelet restarts containers, Deployments create replacement Pods, the scheduler places new Pods on suitable nodes, Services remove unready endpoints, and controllers continuously drive resources toward desired state. These mechanisms keep workloads running across certain infrastructure or process failures.

However, **workload self-healing does not mean logic bugs are fixed or lost data is recovered**. If an application miscalculates prices, records wrong order states, accidentally deletes records, or writes corrupted data, restarting a Pod typically reruns the exact same buggy code against the same affected data. If a delete command is replicated across all database replicas, recreating a Pod or reattaching a PVC will not bring back the old data.

For reliable operations, distinguish three goals:

1. **Restoring runnability:** bringing processes, Pods, and endpoints back to a serving state.
2. **Restoring correctness:** fixing code bugs, configurations, or business rules causing incorrect outputs.
3. **Recovering data:** restoring deleted, overwritten, or corrupted data from backups, transaction logs, or authoritative sources.

A system can achieve the first goal while still failing the other two. For example, an API may have three `Ready` Pods after a rollout, yet all three return incorrect results because they all run a buggy version.

## 1. What Does Kubernetes Self-Healing Actually Do?

Kubernetes self-healing consists primarily of control loops observing current state and taking action to approach declared state. Controllers and the kubelet handle resources, process lifecycles, and workload placement. They do not understand the business meaning of orders, balances, or customer data.

| Mechanism | Action It Can Perform | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Kubelet container restart | Restarts container when process exits or liveness/startup probes fail | Fixes bugs causing crashes or recovers lost in-memory data |
| Deployment/ReplicaSet | Creates replacement Pods when actual Pods fall below desired replicas | Fixes broken code or ensures new Pods process business logic correctly |
| StatefulSet | Recreates Pods with stable ordinals and attaches corresponding claims per config | Recreates deleted data, restores database consistency, or elects leaders properly in every scenario |
| Scheduler | Selects a node for an unscheduled Pod | Moves running Pods off overloaded nodes or guarantees the new node holds valid data |
| Service/EndpointSlice | Updates endpoint sets based on Pod and readiness status | Validates business logic of requests or fixes wrong responses |
| Node controller/kubelet | Detects unreachable nodes, updates conditions, and coordinates Pod handling per policy | Guarantees old app instances stopped safely or volumes were fenced |
| HPA/Cluster Autoscaler | Adjusts replica or node counts based on metrics and scaling rules | Fixes algorithms, corrupted data, or failing dependencies |

These actions operate within cluster configuration and conditions. They can be constrained by quotas, resources, affinity, taints, volume topology, PodDisruptionBudgets, node failure detection delays, or control plane state.

### 1.1. Restarting a Container Does Not Fix the Root Cause

When a container exits, the kubelet can restart it per `restartPolicy`. For applications in a Deployment, the policy is typically `Always`. If a process crashes due to a null pointer, data parsing error, or bug in a processing branch, the next run can hit that exact same error.

If the error occurs immediately at startup, the container can repeat the start/crash cycle and enter `CrashLoopBackOff`. Backoff slows down subsequent attempts; it does not fix the buggy code or misconfiguration.

### 1.2. A Replacement Pod Is Not a Patched Version

A ReplicaSet maintains Pod counts from a Pod template. When a Pod is deleted, the controller creates another Pod from that same template. The new Pod typically uses the same image, configuration, and declared dependencies. If the image has a bug or a ConfigMap/Secret holds wrong values, the replacement Pod can repeat the failure.

The new Pod gets a new UID and may land on another node. That changes the execution environment, not automatically the application logic or business data.

### 1.3. Readiness Only Controls Traffic

A failing readiness probe marks a Pod unready; corresponding endpoints are typically excluded from new traffic through the Service. The container is not necessarily restarted.

Readiness can detect when an application has not yet connected to a database or completed bootstrapping if the endpoint checks those conditions. However, an endpoint returning `200` does not prove business calculations are right, transactions are free of duplicates, or data is uncorrupted.

## 2. Failure Types and Scope of Self-Healing

| Failure Type | Examples | Orchestration Mechanism That Can Help | Separate Mechanism Required |
| --- | --- | --- | --- |
| Process crash | Segmentation fault, abnormal process exit | Restart container | Bug fix, error handling, and regression tests |
| Pod deleted | Accidental deletion or node replacement | Controller creates new Pod | Deletion protection, data recovery if affected |
| Node disconnected | Worker node power loss or network partition | Detect node failure, create replacement Pod per policy | Fencing, volume checks, and preventing two writers |
| Probe detects unhealthiness | Deadlock or app not ready | Restart or drop endpoint from traffic depending on probe | Fix root cause and check probes for false positives |
| Resource shortage | Memory pressure, disk pressure | Eviction, rescheduling, autoscaling if configured | Adjust requests/limits, capacity, logs, and storage |
| Configuration error | Wrong endpoint, expired credentials | Can re-roll Pods from template | Fix config/credentials and verify source of truth |
| Business logic bug | Wrong tax calculation, wrong order state transition | Usually no automatic fix | Fix code/rules, roll back, or apply business compensation |
| Data deleted/corrupted | Accidental `DELETE`, overwrite, corruption | Can keep running with existing data | Backups, point-in-time recovery, logs, and restore workflow |
| Structurally valid but wrong data | Wrong values, invalid state | Probes usually stay green | Validation, invariant checks, audits, and controlled data repair |
| External dependency outage | Payment provider or external DNS failure | Readiness/degraded mode can limit blast radius | Bounded retries, circuit breakers, failover, or vendor procedures |

Key point: a mechanism may restore the serving path without restoring altered business state.

## 3. Desired State Is Not Business Correctness

Kubernetes manages the desired state of resources. For instance, a Deployment declares three replicas with image `order-api:v2`. If one Pod vanishes, the ReplicaSet tries to create a replacement Pod to maintain three replicas.

The controller has no idea that version `v2` miscalculates order totals or records wrong statuses. From an orchestration perspective, three `Ready` Pods look like the right state. Business correctness must be verified by the application, testing, and data controls.

### 3.1. Cluster Reconciliation and Business Reconciliation

Two kinds of control loops can coexist:

- **Cluster reconciliation:** controllers watch Deployments, Pods, Services, PVCs, and other resources and adjust them to match declarations.
- **Application reconciliation:** applications or business operators read data state and apply rules to fix deterministic discrepancies, such as reconciling payment statuses or replaying a missing event.

Application reconciliation requires clear business rules, idempotency, audit trails, and blast-radius limits. Without these safeguards, an auto-repair loop can worsen data corruption—for instance, automatically re-recording a transaction without knowing whether the prior one already committed.

### 3.2. Code Rollback Does Not Roll Back Data

A Deployment rollback can revert a Pod template to an earlier image or configuration. It does not undo committed transactions, deleted records, or executed database migrations.

For example, suppose a new version renames a schema column from `amount` to `total_amount` and writes data in the new format. Rolling back the image to the old version can leave the old application unable to read the altered schema. Design backward-compatible migrations, expand/contract strategies, and separate data recovery plans.

## 4. Green Probes Do Not Prove Valid Data

Startup, readiness, and liveness probes serve distinct decisions:

- Startup confirms initialization has finished.
- Readiness confirms the workload can accept traffic.
- Liveness confirms the process is alive by internal criteria.

A database can open its port, answer health endpoints, and still hold corrupted data. An API can return HTTP `200` while applying the wrong discount rule. A worker can consume a message and record `processed` even though a side effect occurred twice.

To verify business quality, add:

- Functional tests for critical flows.
- Business invariants such as order totals, valid state transitions, balances, and referential integrity.
- Idempotency for retryable operations.
- Audit logs for critical data mutations.
- Periodic reconciliation between source and target systems.
- Synthetic monitoring using test data without real side effects.

Do not stuff heavy data checks into liveness probes. An expensive reconciliation query or failing external service can time out the probe, causing the workload to restart nonstop even when the process can still serve partial functionality.

## 5. Replication Is Not a Backup

Replication gives multiple nodes or replicas copies of data to improve availability and support failover. However, replication usually propagates both valid operations and erroneous ones.

Examples:

- An operator accidentally drops a table; the delete replicates to all replicas.
- An application bug updates wrong balances; the wrong values are written and synced.
- Ransomware encrypts files on a volume; the changes sync to replicas.
- A bad migration damages the schema; replicas reflect the new broken state.

Healthy replication status does not mean data can be restored to a point prior to the incident.

| Mechanism | Primary Goal | Limitations |
| --- | --- | --- |
| Replication | Maintain copies and service continuity when one member fails | Can replicate logic errors, accidental deletes, and corruption |
| Snapshot | Capture volume or data state at a point in time | May be application-inconsistent without freeze/quiesce coordination; snapshots on the same backend do not always survive region loss |
| Backup | Retain copies with retention policies to recover after data loss/corruption | Only useful if accessible, decryptable, and successfully restorable |
| Point-in-time recovery (PITR) | Restore to a timestamp prior to a bad operation using base backups and logs/WAL | Depends on unbroken backup/log chains, retention windows, and replay procedures |
| Export/archival | Store data in another format or storage system | May lack metadata, transaction context, or relationships if exports are incomplete |

A sound data strategy typically combines replication for service continuity with backups/PITR to recover historical data.

## 6. PersistentVolumes Do Not Replace Backups

PVCs/PVs allow data to survive container or Pod lifecycles depending on the storage backend and policy. If a Pod is replaced, the volume can be reattached to the new Pod. That does not protect against all risks:

- An operator accidentally deletes the PVC/PV or backend storage.
- The application writes invalid data onto the volume.
- Database corruption spreads into data files.
- The storage backend or storage zone fails.
- Ransomware or a compromised account deletes both accessible volumes and snapshots.
- Reclaim policies or retention policies cause unexpected resource deletion.

Backups should have lifecycles, access controls, and failure domains sufficiently independent from source data. Check retention, encryption, immutable/offline copies where suitable, and perform regular restore tests.

## 7. Building a Backup and Data Recovery Strategy

### 7.1. Define RPO and RTO

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as a time interval.
- **RTO (Recovery Time Objective):** the target time to restore a service or data to a usable state.

RPO/RTO must be set by data type and business criticality. Transactional databases, user files, caches, and reports can have different targets.

For example, a system with a 15-minute RPO needs backups or log recovery sufficient to restore to a point no more than 15 minutes before the incident. A 2-hour RTO means the recovery procedure must return data and service to usable condition within two hours. These are design targets; drills are needed to measure actual recovery times.

### 7.2. Components to Protect

A recovery plan may need to cover:

- Full and incremental/differential database backups depending on technology.
- WAL/binlog/transaction logs for PITR or replay.
- Volume snapshots coordinated with the application for consistency.
- Object storage versioning/retention for files and documents.
- Message broker retention, offsets, and dead-letter queues.
- Application configs, schemas, migrations, and deployment manifests.
- Encryption keys, recovery credentials, and emergency access documentation.
- etcd backups or platform-appropriate cluster-state reconstruction methods.

etcd backups recover Kubernetes cluster state; they do not replace business database backups. Conversely, database backups do not restore Deployments, Services, RBAC, or cluster configuration.

### 7.3. Restores Must Be Tested

A backup file existing does not prove the system can recover. Restore tests must verify:

1. The backup file is readable, decryptable, and has complete metadata.
2. The backup/log chain is continuous up to the desired recovery point.
3. The database can start and complete recovery.
4. Schemas, indexes, sequences, and data relationships restore properly.
5. The application is compatible with the restored schema version.
6. Post-restore business checks and reconciliations pass.
7. Execution time falls within the committed RTO.

Rehearse in isolated environments; avoid overwriting production data during restores before clearly identifying source and scope.

## 8. Logic Bugs Require a Dedicated Fix Workflow

When a logic bug is discovered, the handling process generally includes:

1. Identify affected features, versions, and datasets.
2. Halt or throttle flows causing further corruption if needed, such as disabling a feature flag or pausing consumers.
3. Collect logs, traces, sample requests, and data trails before making changes.
4. Reproduce the bug in tests using safe data.
5. Fix code/rules and add regression tests for the failure case.
6. Deploy via canary or controlled rollout.
7. Reconcile business outcomes post-deployment.
8. Determine whether already-corrupted data requires separate repair or compensation.

Rolling back a version can stop the bug from generating further errors, but does not automatically fix records already written incorrectly. If operations caused external side effects such as payouts, invoices, or notifications, an appropriate compensation workflow and audit are required.

## 9. Designing Applications to Tolerate Restarts and Retries

### 9.1. Idempotency

An idempotent operation can be re-executed without causing unintended extra side effects after the first run. For instance, an order-creation API accepts an idempotency key; if the client retries with the same key, the API returns the result of the prior execution rather than creating a new order.

Idempotency is especially critical when a Pod stops mid-request. The client may not know whether the transaction committed and resend it. The application needs unique keys, transactions, or idempotency tables to distinguish new requests from retries.

### 9.2. Transactions and the Outbox Pattern

If a business action both writes to a database and publishes a message, the two actions might not succeed together. A database commit followed by a publish failure leaves workers unaware of pending work; publishing first followed by a database rollback creates invalid messages.

The outbox pattern records the business change and outgoing event within the same database transaction. A publisher reads the outbox and sends messages; consumers handle them idempotently to tolerate duplicate deliveries. This pattern recovers event flows, though it still requires retention, retries, and backlog monitoring.

### 9.3. Bounded Retries

Retries help overcome transient failures, yet infinite or synchronized retries can overload dependencies. Use timeouts, exponential backoff, jitter, attempt caps, and dead-letter queues where appropriate. For operations with side effects, pair retries with idempotency.

### 9.4. Business Reconciliation

A reconciliation process can detect inconsistent states across systems, such as an order that was paid yet not marked paid. This process must know which source is authoritative, which state transitions are valid, and how to resolve conflicts.

Do not blindly overwrite every discrepancy. Some anomalies belong in a review queue or compensation workflow to avoid corrupting valid transactions.

## 10. Avoid Self-Healing That Amplifies Incidents

Automatic restarts, retries, or scaling can amplify incidents when policies are poorly chosen:

- Liveness checks an external database and restarts the entire API fleet when the database fails.
- Many workers retry concurrently and overload queues or databases.
- Autoscalers add replicas when dependencies are already out of connection capacity.
- Rollouts replace all Pods simultaneously and expose all traffic to a logic bug.
- Controllers recreate Pods endlessly while misconfigurations remain unfixed.

Mitigations:

- Use readiness to stop routing traffic to Pods unable to serve.
- Keep liveness focused on recoverable internal process state.
- Cap retries and use backoff/jitter.
- Use circuit breakers or bulkheads for fragile dependencies.
- Roll out via canary/rolling updates and monitor error rates, latency, and business metrics.
- Use feature flags to turn off buggy features while keeping other features running.
- Set scaling caps and ensure dependencies have matching capacity.
- Pause rollouts automatically or procedurally when technical or business metrics breach thresholds.

## 11. Synthesis Example: API Stays Healthy While Order Data Is Wrong

Suppose a new release has a bug that applies a discount twice. The API process keeps running, liveness returns `200`, readiness succeeds, and all three replicas are Ready. Users create orders with HTTP success, yet order totals are calculated lower than business rules permit.

Kubernetes detects nothing wrong if probes only inspect process liveness and traffic readiness. The ReplicaSet does not replace Pods because the replica count is intact. HPA may scale up replicas under higher load, yet every new Pod runs the same buggy image and keeps generating wrong orders.

Handling requires:

1. Using business metrics or reconciliation to detect incorrect order totals.
2. Disabling the feature or rolling back the version if safe with the current schema.
3. Deploying fixed code with regression tests covering the discount case.
4. Identifying affected orders within the buggy time window.
5. Recalculating values against authoritative data and rules.
6. Executing adjustments/compensation via an audited workflow rather than unverified bulk edits.
7. Monitoring synthetic checkouts and business invariants post-remediation.

This example demonstrates that restoring Pod health does not fix bad business results already written to a database.

## 12. Synthesis Example: Pod Recreated Yet Data Was Deleted

A database runs in a StatefulSet using PVCs. An operator accidentally runs a delete command removing a batch of records; the operation commits and replicates to all replicas. Later, a database Pod fails and the StatefulSet creates a new Pod with the old ordinal, reattaching its PVC.

The new Pod starts normally, the database replays logs, and replicas synchronize. However, the deleted records stay missing because the delete was a valid change that was written and replicated. The PVC still exists and replicas are healthy, yet the needed data is gone from current state.

The procedure must identify the timestamp before the delete, use base backups and WAL/binlog to perform PITR into an isolated recovery environment, inspect the data, and apply a controlled merge/restore plan. Determine whether to restore the whole database, a single table, or a subset of records, and assess impacts on valid transactions created after the backup timestamp.

## 13. Layered Recovery Diagram

```mermaid
flowchart TD
    A[Incident detected] --> B{Incident type?}
    B -->|Process/Pod/Node| C[Kubernetes self-healing]
    C --> D[Restart / replace / reschedule]
    D --> E[Probes and Service confirm serving capability]
    B -->|Logic or config| F[Diagnose and fix code/config]
    F --> G[Test, canary, or rollback]
    G --> H[Verify business correctness]
    B -->|Data lost/corrupted| I[Contain and stop writes if needed]
    I --> J[Backup / snapshot / log / PITR]
    J --> K[Isolated restore and consistency check]
    K --> L[Controlled data recovery]
    E --> M[Monitor SLOs and business invariants]
    H --> M
    L --> M
```

Not every incident fits a single branch. For instance, a node failure can simultaneously lose un-replicated data; a logic bug can require both a code rollback and record repairs. Initial classification helps pick the right workflow, while still evaluating cross-cutting impacts.

## 14. Diagnosis: How Far Has the System Self-Healed?

When a Pod or service fails, check orchestration status and business outcomes separately.

### 14.1. Check Workload Status

```bash
kubectl get nodes
kubectl get deployments,statefulsets,replicasets -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Questions to answer:

- Do desired and actual replica counts match?
- Is the Pod Running, Pending, NotReady, Evicted, or in CrashLoopBackOff?
- How many times did containers restart, and what are the exit codes/reasons?
- Do new Pods run the same image/config revision as failing Pods?
- Do nodes show `MemoryPressure`, `DiskPressure`, `NotReady`, or unexpected taints?
- Are PVCs/PVs mounted properly and is the storage backend healthy?

### 14.2. Check Serving Capability

```bash
kubectl get service,endpointslice -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
```

Verify Ready endpoints, error rates, latency, and reachability from clients. A Running yet NotReady Pod should not be counted as recovered serving capacity.

### 14.3. Check Business Correctness

Cross-check metrics against actual outputs:

- Do HTTP success rates match business transaction completion rates?
- Are there discrepancies in totals, statuses, quantities, or data relationships?
- Are message backlogs or dead-letter queues growing?
- Are retried requests causing duplicate writes?
- Do records carry correlation IDs and audit trails identifying which version processed them?
- Are synthetic transactions and business invariants passing?

### 14.4. Check Data Recoverability

If data loss or corruption is suspected, check backup catalogs, snapshot timestamps, WAL/binlogs, retention, access permissions, and recent restore test results. Never overwrite production data sources with a restore before confirming scope and preserving a snapshot of current state.

## 15. Controlled Automation of Remediation

Some remediation actions can be automated, provided triggers and guardrails are clearly defined:

| Automated Action | Suitable Condition | Required Guardrails |
| --- | --- | --- |
| Container restart | Stuck process where restarting can recover | Focused probes, backoff, restart limits, and alerts |
| Pod replacement | Pod lost or unable to serve | Controllers, PDBs for voluntary disruptions, readiness, and capacity |
| Database failover | Primary inoperable and system confirms safe new leader | Quorum, fencing, replication lag checks, and split-brain prevention |
| Message retry | Transient error likely to clear | Idempotency, backoff, retry limits, and dead-letter queues |
| Release rollback | Post-deploy metrics breach thresholds and previous version is data-compatible | Compatible migrations, rollout controls, and post-rollback checks |
| Data restore | Evidence of data loss/corruption and clear recovery point | Proper approvals, trial restore, source preservation, and business checks |

Data restores typically carry high impact and can overwrite current state. Never trigger them automatically from a single probe or isolated alert. Clear verification, authorization, and audit workflows are mandatory.

## 16. Testing Self-Healing and Data Recovery

A system should only be considered resilient after scenarios have been rehearsed and measured.

### 16.1. Testing Workload Self-Healing

- Stop a container in a lab namespace and confirm kubelet restarts it per policy.
- Delete a Deployment-managed Pod and confirm ReplicaSet creates a replacement Pod.
- Mark a lab node unschedulable and drain it procedurally to observe Pods being rescheduled.
- Fail readiness and confirm the endpoint stops receiving new traffic.
- Fail liveness in a controlled manner and confirm container restart.

### 16.2. Testing Logic Bugs

- Write tests reproducing the bug in a non-production environment without production data.
- Confirm health probes can remain green even while business assertions fail.
- Verify canary/alerts catch business anomalies.
- Test code rollbacks and verify schema compatibility.
- Test data-repair scripts with dry-run and audit logging.

### 16.3. Backup/Restore Drills

- Select a backup and explicit recovery point.
- Restore into an isolated environment.
- Replay logs up to the target timestamp.
- Run integrity checks and business reconciliation.
- Measure RTO and any data loss against RPO.
- Document missing steps, access permissions, and dependencies needing improvement.

Do not induce node failures, OOMs, data deletions, or failovers in production for practice without a controlled test plan.

## 17. Common Misconceptions

- **A new Ready Pod means data has recovered.** Readiness only reflects application-defined serving conditions; it does not prove data returned to its pre-incident state.
- **Restarting fixes bugs.** Restarting runs the same image and usually the same configuration; deterministic bugs recur.
- **Healthy replicas mean valid data.** Replication can propagate deletes or corrupted writes.
- **An existing PVC means a backup exists.** A PVC is live active storage; it does not create an independent recovery copy.
- **Rolling back a Deployment reverses migrations.** Rolling back a Pod template does not undo committed transactions or schema changes.
- **Autoscaling solves all load outages.** Adding Pods can overload databases or dependent services further.
- **PDB prevents any Pod loss.** PDBs mainly regulate voluntary disruptions via the eviction API; they do not prevent node failures or forced deletions.
- **Self-healing guarantees zero data loss.** Workload restartability and data durability are separate properties.
- **Having backups is enough.** Only restore tests prove backups are usable within target recovery windows.

## 18. Self-Check Exercises

1. A Deployment requests three replicas; one Pod crashes and is recreated. What has Kubernetes recovered? What cannot yet be concluded about the correctness of API outputs?
2. A bug miscalculating discounts is deployed to all replicas. Why might liveness/readiness stay green? What signals are needed to detect it?
3. A database has three replicas and a record is accidentally deleted. Why does replication not restore that record?
4. A PVC still exists after a Pod is replaced. What data risks remain?
5. Why does rolling back a Deployment not automatically undo database migrations?
6. Design a PITR procedure after discovering accidental data deletion, covering recovery point, restore environment, and verification steps.
7. A worker retries a message after a timeout. How do you ensure a business side effect does not occur twice?
8. Distinguish container restart, Pod replacement, rescheduling, database failover, and backup restore.
9. What guardrails are needed before automating remediation or data restores?

## 19. Operational Checklist

- [ ] Identified whether the incident involves process, Pod/node, config, logic, or data?
- [ ] Distinguished restart, Pod replacement, rescheduling, and eviction?
- [ ] Workload reached Ready and endpoints serve new requests?
- [ ] Verified business functionality beyond technical probes?
- [ ] Business invariants, audit logs, and reconciliation exist to catch bad data?
- [ ] Application uses idempotency, transactions, and bounded retries?
- [ ] Replication clearly distinguished from backups/PITR?
- [ ] Backups have appropriate retention, access controls, and failure domains?
- [ ] Restore tests proved RPO/RTO?
- [ ] Code rollbacks are compatible with current schema and data?
- [ ] Data repair or recovery workflows include dry-run, verification, and audit?
- [ ] Automated remediation has guardrails, backoff, and blast-radius limits?
- [ ] Practiced node failure, logic bug, and data recovery drills separately?

Learners master this topic when they can accurately explain which parts of a workload Kubernetes self-heals, recognize why logic bugs and corrupted data persist across restarts or replacements, and design separate procedures for code fixes, business reconciliation, backups/PITR, and restores. The goal is restoring service while preserving correctness and data traceability.
