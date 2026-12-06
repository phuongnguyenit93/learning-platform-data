# Identifying Stateless, Stateful, and Run-to-Completion Workloads

> **Learning Context:** In the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, you will deploy and operate workloads on a Kubernetes cluster following the **desired state** model. Before choosing Deployment, StatefulSet, Job, or CronJob, answer two questions: **Does the application depend on state specific to a single running instance?** and **Must the application run continuously or complete a unit of work and exit?** This lays the foundation for safely designing networking, storage, scheduling, RBAC, autoscaling, updates, monitoring, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **stateless**, **stateful**, and **run-to-completion (batch)** workloads using observable criteria.
- Explain why **stateless/stateful** and **long-running/run-to-completion** are **two independent classification axes**.
- Choose **Deployment**, **StatefulSet**, **Job**, or **CronJob** based on lifecycle, identity, storage, and real operational requirements.
- Identify whether state lives in memory, an ephemeral filesystem, persistent volumes, or external systems.
- Read sample manifests; observe Pods, PVCs, Jobs, and execution outcomes; and assess risks during restarts, Pod replacement, scaling, and retries.

## 1. Start with Two Questions, Not Controller Names

Kubernetes provides multiple workload management objects because applications have different requirements. Two independent characteristics must be evaluated:

**Axis A — State:** If a Pod is deleted and replaced with a new Pod, can the system continue serving requests accurately **without recovering private data or identity from the old Pod**? Does required state reside in that instance's memory/disk, or in a shared external store?

**Axis B — Lifecycle:** Does the process need to **run and serve continuously**, or perform a bounded unit of work with a clear completion criterion and exit with a success/failure code?

| State | Long-running | Run-to-completion |
| --- | --- | --- |
| **Stateless at the running-instance level** | HTTP API reading/writing a shared database; web frontend | Job generating a report and uploading to object storage; data validation task |
| **Stateful across runs/instances** | Databases, message brokers, consensus systems with per-instance data/identity | Data migration Job with checkpoints; large batch Job needing resumption after failure |

Therefore, **Job does not imply stateless**, and **StatefulSet does not mean every application that reads/writes data**. A web API can manipulate customer records in a database while the **API Pod itself remains stateless** as long as any Pod can replace another without needing private state recovered.

### 1.1. Quick mental model

~~~text
Web application
  └─ API Pod can be replaced at any moment
       └─ User data lives in PostgreSQL outside the API Pod
     → API Pod is stateless; the overall system still maintains durable data.

PostgreSQL running inside the cluster
  └─ Database Pod needs to mount its persisted data and may need stable identity
     → Database workload is stateful; typically consider StatefulSet and PVC.

Month-end billing calculation task
  └─ Start → process data → write results → exit 0
     → Run-to-completion; use Job, or CronJob if scheduled periodically.
~~~

### 1.2. Distinguishing Kubernetes “desired state” from “application state”

Kubernetes always tracks **object desired state**: for instance, a Deployment asks for three replicas; controllers observe and strive to keep three running Pods. This is the **orchestration system's desired state**.

In this lesson, **application state** refers to data the application needs to behave properly: login sessions, shopping carts, user files, transaction logs, processed offsets, leader identity, checkpoints, or disk files. Both uses of “state” relate yet **are not identical**. Controllers can recreate Pods from a template, yet that **does not restore** data stored solely in the old Pod's RAM or ephemeral filesystem.

## 2. What Does “Stateless Application” Mean Precisely?

A **stateless application instance** does not need to keep private data across requests or across Pod replacements to behave correctly. Any healthy replica can serve an equivalent request given proper inputs, configuration, and access to shared backing services.

Example: Pods of an HTTP API receive JWTs, read product catalogs from an external database, and return JSON. Subsequent requests can hit a different Pod without that new Pod knowing what lived in the previous Pod's memory.

**Identifying traits:**

1. **Interchangeability:** if Pod A is deleted, Pod B from the same image version can serve traffic without “migrating” A's memory or local directory.
2. **No fixed replica identity:** the app does not need to distinguish `api-0` from `api-1` to know who owns which data.
3. **Durable data externalized:** databases, object storage, message brokers, or distributed caches handle persistence.
4. **Independent replica scaling:** replicas can scale up/down relatively freely, subject to shared service limits and resource capacity.
5. **Uniform Pod templates:** Pods generally share identical images, environment variables, Secrets/ConfigMaps, and settings.

**Stateless does not mean the application never uses RAM or caches.** A Pod can hold performance caches, connection pools, or temporary buffers, provided losing them **never breaks correctness** and the system can recompute them. Losing a local cache may raise latency briefly, but must never lose orders.

### 2.1. Common trap: sessions kept inside the Pod

Suppose an API stores user sessions in an in-memory `Map`. A login hits Pod A, and the follow-up request hits Pod B, which has no session record. Enabling **sticky sessions** at the load balancer masks the issue partially without removing the state: if Pod A dies, the session still vanishes.

The usual fix is moving sessions to a shared store (e.g., properly operated Redis), using independently verifiable tokens, or designing recoverable session mechanisms. That keeps the **API Pod** stateless even though the **session store** is stateful.

### 2.2. When to use Deployment?

For stateless processes that run continuously, **Deployment** is normally the default choice:

- Deployment manages ReplicaSets, keeps Pod counts at `replicas`, and supports rolling updates/rollbacks of the Pod template.
- **Service** creates a stable DNS name and virtual endpoint across matching Pods instead of coupling callers to Pod IPs.
- **Readiness probes** signal when a Pod can accept traffic; **liveness probes** restart containers wedged in unrecoverable states.
- **HPA** can adjust replicas via metrics if configured; replica count does not automatically equal node count.
- **Topology spread/anti-affinity** distributes replicas to reduce the blast radius of single-node failures.

Deployments can also run workloads interacting with durable data **external to the Pod**. What matters is **each replica's dependency on private state**, not whether the broader system persists data.

### 2.3. Stateless web Deployment and Service example

~~~yaml
# web-stateless.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-stateless
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-stateless
  template:
    metadata:
      labels:
        app: web-stateless
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-stateless
spec:
  type: ClusterIP
  selector:
    app: web-stateless
  ports:
    - port: 80
      targetPort: 80
~~~

**Interpretation:** Both nginx Pods are interchangeable and serve identical content baked into the image. Service matches Pods via `app: web-stateless`. This illustrates **continuous HTTP serving without needing PVCs or stable per-replica identity**. The image tag is for lab use; production should pin tested versions/digests and govern rollouts.

If one Pod is lost, the ReplicaSet creates another to preserve two replicas. The replacement may have a new name, IP, and node; clients should target the **Service**, never hardcode Pod IPs.

## 3. What Must a “Stateful Application” Preserve?

A **stateful** workload holds state such that launching an arbitrary Pod from the same image **is insufficient** to resume accurately. It may need **per-replica persistent data**, **stable identity**, **ordered startup/updates**, **leader/follower roles**, or coordinated recovery.

Examples:

- **Databases:** data files, transaction logs, indexes, and crash recovery.
- **Message brokers:** message logs, consumer offsets, or broker cluster membership state.
- **Quorum-based distributed systems:** nodes needing stable identities and roles to maintain consensus.
- **Disk-backed file services:** files must survive Pod replacement; concurrent multi-replica writes require explicit synchronization and appropriate access modes.

Do not equate **“has state”** with **“must use StatefulSet.”** If state resides in a managed external database and app Pods remain interchangeable, the app Pods still belong in a Deployment. StatefulSet solves a slice of **Pod identity and storage binding**; it does not design your data persistence layer for you.

### 3.1. Storage tiers have different lifecycles

| Where data lives | On container restart | On Pod replacement | Purpose |
| --- | --- | --- | --- |
| **In-process RAM** | RAM state lost | Lost | Execution memory, recomputable caches |
| **Container ephemeral writable layer** | Do not rely on data surviving | Lost | Temporary files scoped to container lifetime |
| **`emptyDir`** | Usually survives restarts within the same Pod | Deleted when Pod leaves the node | Sharing scratch files across containers in one Pod |
| **PVC/PV** with supporting backend | Volume remains usable | Can reattach to replacement Pod if bind, attach, topology, and access mode constraints allow | Data needing durability across Pod lifecycles |
| **External store**: database/object storage | Independent of container filesystem | Independent of app Pods | Shared data, long-term persistence, compute/storage decoupling |

A **PersistentVolumeClaim (PVC)** requests storage for a Pod; a **PersistentVolume (PV)** is the provisioned or bound storage resource fulfilling that claim. A **StorageClass** defines dynamic provisioning when supported by the cluster. PVCs do not automatically guarantee backups, replication, zone-loss recovery, or adequate performance under load.

In particular, `ReadWriteOnce` allows read-write mounting by **a single node** at a time per access-mode semantics; it **does not always limit usage to strictly one Pod**. If exclusive single-Pod attachment is required, look into `ReadWriteOncePod` and CSI driver support. Never assume multiple database replicas can safely write concurrently to the same directory on a shared PVC.

### 3.2. When is StatefulSet appropriate?

**StatefulSet** targets Pods requiring **stable identities**:

- Pods receive sequential ordinal names, e.g., `ledger-0`, `ledger-1`.
- Paired with `serviceName` and a **headless Service**, Pods get predictable DNS names like `ledger-0.ledger-peer.default.svc.cluster.local` (assuming `default` namespace and standard cluster DNS).
- **`volumeClaimTemplates`** provision a dedicated PVC per ordinal Pod, e.g., `data-ledger-0`, `data-ledger-1`, instead of sharing one unsafe write volume.
- StatefulSet supports ordered creation/deletion/update policies; application-level data recovery and synchronization still require explicit design.

When `ledger-0` is deleted and recreated by its StatefulSet, the replacement keeps the `ledger-0` name/ordinal and reuses the matching PVC. The Pod IP can still change; **stable DNS identity does not mean a static IP**.

**Important:** StatefulSet **does not automatically provide leader election, data replication, failover, backups, or distributed consistency**. Production-grade PostgreSQL, Redis, or Kafka requires specialized architectures/operators, recovery testing, and backup/restore strategies.

### 3.3. StatefulSet example illustrating identity and PVCs

The example below runs **a single Redis instance** to illustrate persistent volume attachment for a stably named Pod. **Use only in an isolated lab cluster**: authentication, TLS, replication, backups, NetworkPolicy, and production HA are omitted.

~~~yaml
# redis-stateful-demo.yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - port: 6379
      targetPort: 6379
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-peer
  replicas: 1
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: redis
          image: redis:7-alpine
          args: ["--appendonly", "yes", "--dir", "/data"]
          ports:
            - containerPort: 6379
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
          readinessProbe:
            tcpSocket:
              port: 6379
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
~~~

**What appears when preconditions are met?**

- Pod `ledger-0` managed by StatefulSet, running container `redis` from the image.
- PVC `data-ledger-0` (named from claim template + Pod ordinal), mounted at `/data`.
- Headless Service `ledger-peer` for discovery/DNS; it does not allocate a virtual ClusterIP like a standard Service.
- If the cluster lacks a **default StorageClass** or matching PV, the PVC may stay `Pending` and prevent the Pod from starting. Depending on the backend, volumes may also carry zone/topology constraints during rescheduling.

This example uses **one replica** because proper Redis replication requires extra configuration; **bumping `replicas` does not turn independent Redis instances into a consistent cluster**. AOF improves durability, yet you still must understand fsync policies, backups, and data-loss failure modes.

### 3.4. Stateful is no excuse for a single Pod

Stateful systems may require multiple Pods for availability, yet you must design **data partitioning**, **replication**, **quorum**, **concurrent reads/writes**, **replica recovery**, **zone-aware storage**, and **upgrade workflows**. Conversely, having more than one replica **does not create HA** if Pods share a single failure point or sit on the same node.

For many architectures, a safer path is using a **managed database** while running stateless APIs in Deployments. Deciding to self-host databases inside the cluster depends on operational expertise, data requirements, cost, and required control.

## 4. “Run-to-Completion” Is a Lifecycle Pattern, Not a Storage Type

A **run-to-completion task** has a clear start and completion condition: generating reports, converting a batch of files, syncing catalogs, migrating schemas, computing payroll, running checks, or loading datasets. Upon completion, the process **exits 0**; on failure, it normally **exits non-zero**.

This differs from HTTP services or loop-based queue consumers: for long-running services, an unexpected exit usually triggers recovery to resume serving; for finite tasks, **finishing and exiting is the expected outcome**.

### 4.1. Job: a task with a target number of completions

**Job** creates and manages Pods executing discrete work. Jobs can retry failed Pods/containers per configuration; a Job reaches `Complete` once the required number of completions succeed.

Key fields:

| Field | Meaning |
| --- | --- |
| `completions` | Total successful completions desired; defaults to 1 for non-parallel Jobs |
| `parallelism` | Maximum Pods allowed to run concurrently by the Job, subject to resources and controller |
| `backoffLimit` | Failure retry threshold before marking the Job failed per policy |
| `activeDeadlineSeconds` | Max duration the Job may remain active; exceeding it can mark the Job failed |
| `ttlSecondsAfterFinished` | Delay before finished Jobs and dependent Pods become eligible for automatic cleanup |
| `restartPolicy` | Job Pod templates typically use `Never` or `OnFailure`, never `Always` |

For parallel Jobs, **number of Pods executed** and **business items processed** do not inherently correspond one-to-one: tasks may retry, overlap, or fail mid-run. Use job keys, idempotency, and safe commit patterns.

### 4.2. One-off Job example

~~~yaml
# report-once.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-once
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Bat dau xu ly bao cao"
              sleep 3
              echo "Bao cao hoan tat"
              exit 0
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 64Mi
~~~

This sample task only prints to stdout logs. **In real systems**, reports must be persisted to an appropriate store like object storage or a database: Pod logs are not durable report archives. Job `Complete` proves the process exited cleanly per application contract; it **does not validate output data accuracy**.

To re-run a finished Job, you cannot simply re-run `kubectl apply` on an already `Complete` Job name to trigger another run. Typically you create a **new Job with a distinct name** or use appropriate orchestration tooling; know which fields are immutable and how re-runs impact data.

### 4.3. CronJob: creating Jobs on a schedule

**CronJob** manages a **schedule for creating Jobs**; each Job creates Pods and runs to `Complete` or `Failed`. A CronJob is not a long-running container sleeping on a timer.

~~~text
CronJob: schedule "0 2 * * *" (02:00 daily)
  ├── Day 1 Job ── Worker Pod ── Complete/Failed
  ├── Day 2 Job ── Worker Pod ── Complete/Failed
  └── Day 3 Job ── Worker Pod ── Complete/Failed
~~~

~~~yaml
# daily-check.yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-check
spec:
  schedule: "0 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: check
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args: ["echo Kiem tra dinh ky luc $(date)"]
              resources:
                requests:
                  cpu: 25m
                  memory: 32Mi
                limits:
                  memory: 64Mi
~~~

Here `timeZone` uses IANA syntax to schedule at 02:00 Vietnam time on Kubernetes versions supporting this field. `concurrencyPolicy: Forbid` **skips** a new run if the previous Job is still active; it does not queue missed runs automatically. Alternatives are `Allow` (permit concurrent runs) and `Replace` (replace the active Job with the new run).

**CronJob does not guarantee exactly-once execution.** Schedules can be missed, delayed, or occasionally produce multiple Jobs for a single scheduled time. Critical tasks must be **idempotent**, using business/transaction locks or state checks before writing so retries or duplicates never double-charge, resend emails, or duplicate records.

### 4.4. When should you NOT use Job?

A continuous **queue consumer** polling every second for new messages is fundamentally a **long-running service**, even though each message finishes quickly. It usually fits a Deployment autoscaled by queue depth; spawning a separate Kubernetes Job for every single message incurs Pod startup overhead, latency, and excessive Job object churn.

One-time migrations, ad-hoc reports, or scheduled batch runs fit **Job/CronJob**. Separate the **lifecycle of the overall process** from the lifecycle of **a single work item inside that process**.

## 5. Choosing a Controller Based on Real Requirements

| Question | If the answer is… | Common choice |
| --- | --- | --- |
| Does the process run continuously and are Pods interchangeable? | Yes, equivalent replicas | **Deployment** |
| Does a long-running process need ordinals, per-Pod DNS, or per-replica volumes? | Yes | **StatefulSet** |
| Does the process finish a task and exit? | Yes, on-demand / one-off | **Job** |
| Should a finite task repeat on a cron schedule? | Yes | **CronJob** creating Jobs |
| Does every node need an agent Pod (logs, monitoring, networking)? | Yes | **DaemonSet**; driven by node placement rather than stateless/stateful |
| Just a brief ad-hoc test accepting manual lifecycle management? | Yes | A standalone Pod works, though real workloads belong under a controller |

~~~mermaid
flowchart TD
    A{"Does the process finish work and exit?"}
    A -->|Yes| B{"Needs to run automatically on a schedule?"}
    B -->|Yes| CJ["CronJob creates Jobs"]
    B -->|No| J["Job"]
    A -->|No| C{"Needs stable per-replica identity or volumes?"}
    C -->|Yes| SS["Consider StatefulSet"]
    C -->|No| D{"Must run one Pod per node?"}
    D -->|Yes| DS["Consider DaemonSet"]
    D -->|No| DEP["Usually Deployment"]
~~~

This flowchart is a **starting guide**, not a rigid rule. For instance, a data-processing Job can mount a PVC; a Deployment Pod can read external data; a StatefulSet can use init containers that exit. Final choices must weigh **data consistency, failure modes, cluster limits, and operational workflows**.

### 5.1. Examples classifying real-world requirements

| Requirement | Where state lives | Lifecycle | Recommendation and rationale |
| --- | --- | --- | --- |
| Corporate marketing website | Image/config, static assets | Continuous | **Deployment + Service**; Pods are interchangeable |
| Order API backed by managed PostgreSQL | Database outside API Pods | Continuous | **Deployment** for API; database is a separate stateful tier |
| API storing unique sessions in each Pod's RAM | Per-Pod RAM | Continuous | Current design **depends on local state**; externalize sessions before scaling |
| PostgreSQL inside cluster needing data/Pod identity | Volumes, transaction logs, cluster membership | Continuous | **StatefulSet or specialized operator**; needs replication/backup/restore |
| Rebuildable Redis cache | Recomputable cache | Continuous | Depends on data-loss tolerance: simple setup, or stateful solution if persistence/HA needed |
| Worker continuously pulling messages from queue | External queue/offsets or checkpoints | Continuous | Usually **Deployment**; needs ack/retry and deduplication |
| One-time schema migration per release | External database outside Job Pod | Finite | **Job**, paired with locking, idempotency, and rollout ordering |
| Nightly report generation | DB/object storage | Finite, scheduled | **CronJob**; account for runtime duration and overlap |
| Importing 1,000 independent data partitions | Object storage/checkpoints | Finite, parallelizable | **Job** with appropriate parallelism/indexing and per-partition tracking |
| Log collection agent on every node | Node host files | Continuous per node | **DaemonSet**; governed by per-node placement |

## 6. Operational Impact: Failures, Scaling, and Updates

### 6.1. When a Pod or node fails

- **Stateless Deployment:** controller can create a replacement Pod; if other Ready replicas exist, Service routes requests to them. RAM state in the lost Pod is not recovered.
- **StatefulSet:** ordinal Pods can be recreated and reattached to PVCs, yet **attach/mount latency, volume topology, data safety, and application recovery** dictate actual downtime. Stable identity does not guarantee uncorrupted data or ability to start on a different node.
- **Job:** Pod failure can trigger a retry or replacement Pod; earlier business steps may already have executed before failure. Design to handle duplicate runs.
- **CronJob:** beyond Job errors, account for missed schedules, overlap, and delayed Job creation.

### 6.2. When scaling replicas

**Deployment:** increasing replicas adds app Pods; Service distributes traffic to Ready endpoints. Metric-based HPA can scale replicas. However, databases, rate limits, connection limits, and external caches may bottleneck.

**StatefulSet:** scaling up adds **new members with distinct ordinals/PVCs**; the application must handle joining, replicating, and rebalancing. `replicas: 3` does not automatically form a healthy three-node database cluster.

**Job:** `parallelism` increases concurrent worker Pods; to reduce wall-clock runtime, **work must be partitionable**, and data sources/sinks must tolerate concurrency. Never misuse `completions` to scale HTTP replicas.

**CronJob:** raising schedule frequency merely spawns more Jobs over time. It **is not** a service autoscaling mechanism; weigh execution duration against `concurrencyPolicy`.

### 6.3. During rolling updates

Deployments roll out Pods gradually per `strategy`, `maxSurge`, `maxUnavailable`, and readiness, minimizing disruption when old and new versions are mutually compatible during transition.

StatefulSets follow ordered updates with dedicated strategies. Upgrading a database image may require backward-compatible migrations, protocol checks, or pre-upgrade backups; overly strict liveness probes can trigger restart loops and prolong recovery.

A started Job remains bound to the Pod template and task from creation time. For CronJobs, updating `jobTemplate` typically affects **future Jobs**, leaving previously created Jobs untouched.

### 6.4. Networking, scheduling, RBAC, and autoscaling

| Concern | Stateless / Deployment | Stateful / StatefulSet | Job / CronJob |
| --- | --- | --- | --- |
| **Networking** | Standard Service DNS; Pod endpoints may shift | Can use headless Service for per-ordinal DNS lookup; still requires client network design | Usually needs no inbound Service; Jobs can call external APIs/DBs |
| **Storage** | Prefer external durable stores; ephemeral files may vanish | Per-Pod PVCs or dedicated storage/replication mechanisms | Persist results/checkpoints externally if retries occur |
| **Scheduling** | Evaluate requests, limits, and replica spread | Also evaluate storage zones, volume attachment, and topology | Account for peak capacity when multiple Jobs run concurrently |
| **RBAC** | Least-privilege ServiceAccount | Least-privilege ServiceAccount, especially for operators | Jobs/CronJobs also need least privilege; grant API access only when necessary |
| **Autoscaling** | HPA can scale replicas up/down | Scaling requires data-topology awareness; never scale blindly | Adjust parallelism, schedules, or task orchestration |
| **Observability** | Readiness, latency, error rate, throughput | Plus replication lag, disk usage, quorum, recovery | Runtime duration, `Complete`/`Failed`, retries, missed runs, output integrity |

**Safe operations note:** RBAC governs permissions on the **Kubernetes API**; it does not replace NetworkPolicy, database credentials, Secret encryption, image policies, or resource caps. A Job Pod writing data needs the same privilege hygiene and resource bounds as a long-running service Pod.

## 7. Hands-On: Observing the Differences on a Cluster

Examples below assume a working kubeconfig, permissions in your active namespace, and saved manifests. **Never run experiments by creating test resources inside a production cluster.**

### 7.1. Observe a Deployment

~~~bash
kubectl apply -f web-stateless.yaml
kubectl rollout status deployment/web-stateless
kubectl get deploy web-stateless
kubectl get pods -l app=web-stateless -o wide
kubectl get service web-stateless
~~~

Note the two Pod names and `NODE` column. When a Pod is replaced, its IP/name can change while the **Service** continues fronting the workload. If practicing Pod replacement, confirm replica count returns to target before and after.

### 7.2. Observe StatefulSet/PVC

~~~bash
kubectl apply -f redis-stateful-demo.yaml
kubectl get statefulset ledger
kubectl get pods -l app=ledger -o wide
kubectl get pvc
kubectl get service ledger-peer
kubectl describe pod ledger-0
~~~

Once Pod `ledger-0` is Ready in an isolated lab cluster, try:

~~~bash
# Write a sample key to Redis
kubectl exec ledger-0 -- redis-cli SET demo:key "hello"

# Verify the value
kubectl exec ledger-0 -- redis-cli GET demo:key

# If authorized and aware of impact, delete Pod so StatefulSet recreates it
kubectl delete pod ledger-0
kubectl wait --for=condition=Ready pod/ledger-0 --timeout=180s

# Read back after Pod recreates with the matching PVC
kubectl exec ledger-0 -- redis-cli GET demo:key
~~~

Whether the key survives depends on Redis flushing cleanly, volume availability, and error-free recovery. **Having a PVC does not guarantee zero data loss**; here AOF illustrates durable writes, not backups.

When finished, note: deleting a StatefulSet **usually does not automatically delete PVCs by default**; deleting PVCs can destroy data. Clean up volumes only when certain you are in a lab cluster and no longer need the data.

### 7.3. Observe a Job

~~~bash
kubectl apply -f report-once.yaml
kubectl get job report-once
kubectl get pods -l job-name=report-once
kubectl logs job/report-once
kubectl describe job report-once
~~~

You expect the Job to reach `Complete` when the container exits `0`. `kubectl get pods` may no longer list the Pod after the TTL controller cleans up the finished Job and its Pods; inspect before `ttlSecondsAfterFinished` expires. For failed Jobs, inspect `kubectl describe job`, Events, and logs of each attempt Pod.

### 7.4. Observe a CronJob

~~~bash
kubectl apply -f daily-check.yaml
kubectl get cronjob daily-check
kubectl describe cronjob daily-check
kubectl get jobs
~~~

You do not need to wait until 02:00 to inspect the structure: **CronJob owns the schedule**, **Job tracks completion state**, and **Pod runs the container**. A new Job appears only on a valid schedule trigger or when you manually trigger a test Job from the CronJob:

~~~bash
# Trigger a manual test run from the CronJob template
kubectl create job daily-check-manual --from=cronjob/daily-check
kubectl get job daily-check-manual
kubectl logs job/daily-check-manual
~~~

Do not rely on deleting old Jobs or running manual tests to prove scheduled runs succeed; monitor both Job status and **actual business output** (such as expected report files or valid database rows).

## 8. Workflow to Classify an Unknown Workload

When asked to deploy a new application, answer these questions with concrete evidence:

1. **Does the startup command exit?** If it succeeds and exits `0`, consider Job; if recurring on a schedule, consider CronJob. If serving HTTP/messages continuously, evaluate Deployment/StatefulSet.
2. **Does deleting one Pod lose required state for correctness?** List every write target: RAM, `/tmp`, `emptyDir`, PVC, database, object storage, broker.
3. **Are replicas fully interchangeable?** If per-replica hostnames/ordinals or dedicated storage are needed, check StatefulSet and matching application protocols.
4. **On retry, can work execute twice?** Define idempotency keys, transactions, checkpoints, deduplication, and safe commit logic.
5. **When scaling replicas, will instances contend over data?** Check volume access modes, connection limits, database locks/partitions, queue depth, and distribution rules.
6. **What must recover during a node or zone outage?** Separate process restarts from data recovery; plan backup/restore and RPO/RTO targets.
7. **How is “success” observed?** Long-running services require availability/latency; Jobs require `Complete` **and** business output; stateful workloads require durability/data consistency.

For instance, an invoicing system might pair a **stateless API Deployment** receiving requests, **stateful PostgreSQL** persisting invoices, a **worker Deployment** draining a queue continuously, and a **CronJob** running nightly reconciliation. One system mixes multiple workload types; never force everything into one controller.

## 9. Common Mistakes and Consequences

**“My API queries a database, so it must use StatefulSet.”** Incorrect. If data and consistency live in an external database outside API Pods, API replicas stay stateless and belong in a Deployment.

**“Stateless means zero data.”** Incorrect. Stateless refers to the independence of **execution instances**; durable data still exists in external services.

**“Attaching a PVC gives the app HA.”** Incorrect. PVCs solve part of storage persistence; HA still demands replicas/replication, failover, failure-domain spread, backups, and recovery.

**“StatefulSet automatically syncs data across Pods.”** Incorrect. Each ordinal can have its own PVC, yet databases/brokers still require replication, leader election, and failure handling protocols.

**“Scaling a single Redis StatefulSet to 3 creates a Redis cluster.”** Incorrect. Three unclustered Redis instances remain three independent stores, easily causing inconsistent client reads/writes.

**“Once a Job is Complete, it keeps running like a service.”** Incorrect. Exiting cleanly is a Job's goal; continuous request serving requires a long-running controller.

**“CronJob always executes exactly once at the scheduled minute.”** Incorrect. Plan for delays, missed schedules, retries, and duplicate runs; enforce idempotency in business logic.

**“If a Job retries, the failed attempt had no side effects.”** Incorrect. The prior run might have written to a database right before crashing prior to returning `0`. Retries can double-write unless protected against duplicates.

**“Pod Ready means stateful data is safe.”** Incorrect. Readiness verifies probe conditions for traffic; it does not prove valid backups, zero data loss, or healthy replication.

**“Anything written to container disk survives rescheduling.”** Incorrect. Ephemeral filesystems and `emptyDir` do not replace PVCs or durable storage systems.

## 10. Self-Check Exercises

### Exercise 1 — Choose the controller

A product-lookup service handles HTTP requests. Two replicas read from the same managed database. Deleting one Pod leaves the other serving accurately; the service runs 24/7. Which controller do you choose and why?

**Suggested answer:** **Deployment** paired with Service, readiness probes, and proper resource specs. Individual lookup Pods are stateless; the database manages state externally.

### Exercise 2 — Classify along both axes

An import pipeline processes 500,000 rows in roughly 40 minutes and exits. It saves checkpoints and results to object storage. Is the workload “stateful”? Should it use StatefulSet?

**Suggested answer:** This is a **finite** job, so prefer **Job**; it maintains **durable business/checkpoint state externally** without requiring Pod ordinals or per-Pod PVCs, so it **does not automatically need StatefulSet**. The Job must support resuming safely and avoid duplicate writes on retry.

### Exercise 3 — Diagnose post-scale failures

An API works cleanly with one Pod. When scaled to four Pods, users randomly get logged out despite HTTP requests returning `200`. Each Pod stores sessions in RAM. Where is the issue?

**Suggested answer:** Login session state is coupled to individual Pods, violating the interchangeable-replica assumption. Move sessions to a shared store or adopt stateless/token-based authentication. Scaling replicas or enabling sticky sessions will not permanently prevent session loss when Pods terminate.

### Exercise 4 — StatefulSet case

Three Pods write independent data to three PVCs. Application requirements demand identifying each cluster member distinctly rather than replacing arbitrary Pods interchangeably. Which controller do you consider? What must the application still implement?

**Suggested answer:** Consider **StatefulSet** with a headless Service and `volumeClaimTemplates`. The application must still implement replication, membership, leader/quorum protocols if needed, plus backup/restore, upgrade policies, and data health monitoring.

### Exercise 5 — Email-reporting CronJob

A Job emails daily reports at 02:00. One run fails after the mail server accepted the message but before the Pod exited `0`. What will the Job retry do, and how should you design against it?

**Suggested answer:** Retrying can **send duplicate emails**. Use a per-day/recipient idempotency key, a sent-status tracking table, or mail-provider deduplication; monitor both Job status and actual delivery results.

## 11. Summary Checklist

| What are you asking? | Answer to uncover |
| --- | --- |
| **Does the workload carry state?** | What must survive restarts/Pod replacements, and where is it persisted? |
| **Are Pods interchangeable?** | Do you need ordinals, stable hostnames, dedicated volumes, or startup ordering? |
| **How long does the process run?** | Continuously serving, finishing once, or repeating on a schedule? |
| **What happens on failure/retry?** | Lost state, duplicate writes, missed schedules, or resync needs? |
| **What should manage it in Kubernetes?** | Typically Deployment, StatefulSet, Job, or CronJob based on the traits above |

The core distinction is: **stateless/stateful describes whether execution instances depend on private state; run-to-completion describes task lifecycle**. Once you classify both axes accurately, you have a sound basis for choosing controllers, Services, PVCs, scheduling strategies, RBAC permissions, autoscaling, and monitoring criteria. Kubernetes maintains **workload desired state**, whereas **business data correctness and durability** must still be engineered, tested, and operated deliberately.
