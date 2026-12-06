# Classifying Stateless Applications, Stateful Applications, and Background Workloads

> **Chapter:** Selection Criteria  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — choosing between Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observability, data compatibility, and rollbacks on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **stateless applications**, **stateful applications**, and **background workloads** based on where state is stored, processing lifecycle, and safe termination conditions.
2. Recognize that **stateless/stateful** describes how state is managed, while **background** describes how work is received and processed: a background worker can still be stateful.
3. Determine the implications of each workload type for **Recreate, Rolling Update, Blue-Green, and Canary** strategies.
4. Ask the right questions regarding downtime, replica counts, storage, queues, data compatibility, application health, and rollback capability.
5. Plan practical deployments on Kubernetes with safeguards against data loss, duplicate processing, and service disruption.

## 1. Why Classify Workloads Before Choosing a Strategy?

Suppose an operations team needs to release a new version of three components in an ordering system:

- **Shopping cart API** running multiple replicas, storing orders in PostgreSQL and login sessions in Redis.
- **PostgreSQL cluster** holding transactional data on persistent disks.
- **Email confirmation worker** reading messages from a queue and processing them over several seconds.

Replacing all Pods across these three components with the exact same update command can trigger three different failures: the API returns errors during traffic shifting, the database loses write availability, or the worker abandons an in-flight message and reprocesses it. Conversely, picking a strategy from a tech label like "they are all containers" fails to reflect their actual constraints.

**The unit to classify is each individual workload/deployment unit, not the entire product.** One product typically includes stateless APIs, stateful databases, and background jobs. It is also crucial to distinguish **process state** from **system-wide state**: an API may store no persistent data inside its Pod yet still depend on a stateful database.

Typical data flow diagram:

```mermaid
flowchart LR
    U[User] --> I[Ingress / Load Balancer]
    I --> A[API replica A]
    I --> B[API replica B]
    A --> DB[(Database / PVC)]
    B --> DB
    A --> Q[(Queue)]
    B --> Q
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 --> E[Email provider]
    W2 --> E
```

In this diagram, the **API** can deploy via Rolling Update or Canary if old and new versions can access data concurrently; the **database** requires a dedicated plan for storage, replication, and schema; and the **worker** must ensure in-flight messages are completed or safely recovered.

## 2. Three Workload Groups and Identifying Signs

### 2.1. Stateless Applications

A **stateless** instance can be replaced without losing state needed to continue serving subsequent requests. Persistent state—if any—resides in external services like a database, object storage, distributed cache, or session store. Replicas are interchangeable enough that a load balancer can route a new request to a different replica.

**Examples:** static frontends, HTTP APIs storing data in PostgreSQL, gateways with centralized config, services reading from external sources. A "stateless" API may still hold temporary variables or in-memory caches; the key condition is that losing a Pod's RAM **does not break business logic or cause unrecoverable data loss**.

**Checks to perform:**

- Can new requests go to any replica, or must they hit the exact old Pod (sticky sessions)?
- Are tokens/sessions, temporary uploaded files, open transactions, counters, or locks stored exclusively in a Pod's RAM/local disk?
- Do long-lived connections (WebSockets, streaming, gRPC streams) have safe reconnect or draining mechanisms?
- When a Pod receives `SIGTERM`, does it stop accepting new work and finish in-flight requests within the allowed grace period?
- Do all old and new replicas share compatible APIs, caches, and data schemas?

**Deployment implications:** stateless workloads are typically the easiest to use with Rolling Update, Blue-Green, and Canary, yet **stateless does not automatically guarantee zero downtime**. Zero disruption still requires adequate replicas, capacity, readiness probes, timeouts, graceful shutdown, and accurate routing.

### 2.2. Stateful Applications

A **stateful** instance must preserve one or more elements across restarts: persistent data, stable identity/network address, startup ordering, replication state, partition placement, or leader election. Replacing Pods out of order or mounting the wrong volume can cause data corruption, loss of quorum, or split-brain.

**Examples:** PostgreSQL/MySQL, Kafka brokers, Elasticsearch/OpenSearch data nodes, Redis with persistence enabled, systems storing local files, services attaching per-instance storage volumes.

**Checks to perform:**

- Which PVC/volumes hold the data? Are backups and tested restore procedures in place?
- Are replicas **interchangeable copies**, or does each replica hold **distinct data/partitions**?
- Does the system have leaders, quorum, replication lag, upgrade ordering, and version skew rules?
- Does replacing one node break quorum or interrupt writes? Can a single replica accept downtime?
- Does the new version change on-disk data formats, logs, protocols, or schemas in a way the old version cannot read?

**Deployment implications:** do not assume having multiple replicas means you can scale or replace Pods like an API. Stateful workloads usually require **sequential rollouts following the datastore vendor's documentation**, monitoring replication and failover capability. On Kubernetes, `StatefulSet` is often useful because it provides stable Pod identities and per-Pod PVC templates; `StatefulSet` itself **does not** provide backups, replication, quorum, or safe migrations.

### 2.3. Background Workloads

Background workloads **do not necessarily receive direct user requests**. They pull work from queues, schedulers, events, data streams, or execute finite jobs. Therefore, classify along **an additional axis**: whether the worker/job holds recoverable state.

Common forms:

- **Queue workers:** pull a message, compute, and ACK after processing; e.g., sending emails, generating invoices, image processing.
- **Scheduled jobs:** run periodically; e.g., nightly report aggregation, cleaning up old data.
- **Batch/one-off jobs:** run to completion and stop; e.g., data backfill, bulk imports.
- **Stream consumers:** continuously process streams, maintaining checkpoints/offsets, sometimes tied to specific partitions.

**Checks to perform:**

- If the process crashes mid-way, does the work remain in the queue or get lost?
- Can the system **redeliver a message**? Are operations **idempotent** to prevent double-charging or sending duplicate emails?
- Does the worker ACK before or after committing side effects? Are there dead-letter queues and retry/backoff policies?
- How long does a job run—does it need checkpoints, or can it restart from scratch?
- When deploying two versions concurrently, can both pull and process work safely? Are payloads/offsets/locks compatible?
- For CronJobs, are overlapping runs allowed?

**Deployment implications:** replacing worker Pods does not drop HTTP traffic, yet it can still lose work, cause duplicate processing, or delay backlogs. **Graceful draining**, retry mechanisms, and idempotency are essential. Kubernetes `Deployment` fits continuously running workers; `Job` suits run-to-completion tasks; `CronJob` schedules Jobs. Packaging format alone does not guarantee "exactly-once" processing semantics.

### 2.4. Behavior Comparison Table

| Question | Stateless Service | Stateful Service | Background Worker / Job |
|---|---|---|---|
| Primary input | HTTP/gRPC requests, load balancer traffic | Read/write connections, replication, internal messages | Queues, events, schedules, or batches |
| State to preserve | Mostly in external services; instances are replaceable | Data/identity/quorum/checkpoints tied to node or cluster | In-flight work, ACKs, offsets, checkpoints; can be stateless or stateful |
| When a Pod is lost | In-flight requests may drop; new requests route to other Pods if configured properly | May lose leader, quorum, or require volume reattachment/resync | Interrupted work must retry, resume, or be handled safely |
| Safe deployment prerequisites | Readiness, draining, capacity, dependency compatibility | Backups, replication, upgrade order, failover, data compatibility | Stop fetching, finish/ACK, retries, idempotency, backlog handling |
| Common Kubernetes resources | `Deployment` + `Service` | `StatefulSet` + PVC/Operator; sometimes managed services | `Deployment` for consumers, `Job` / `CronJob` for finite tasks |
| Key observability signals | 5xx, latency, request success, Pod Ready | Read/write availability, replication lag, quorum, integrity | Queue depth, oldest message age, retries, duplicate effects, job failures |

**Note:** the "background" column describes **execution model**, an orthogonal axis to the first two columns. For example, a Kafka consumer can be background **and** stateful because it maintains offsets/partition assignments; an email worker can be background **and** nearly stateless if the queue holds state and ACKs are handled properly.

## 3. Process for Classifying a Workload

Classification starts from **behavior when an instance is replaced**, not programming language or container packaging:

1. **Trace the data path:** who calls this component; where do requests, messages, and outputs go?
2. **Simulate terminating one instance:** what state is lost, which requests fail, and what recovery exists?
3. **Identify replacement mechanics:** do new requests route to another instance, does another node take over the replica, or is the message redelivered?
4. **Assess compatibility during parallel runs:** can two versions concurrently read/write schemas, payloads, protocols, and storage formats?
5. **Record max pause limits and safety bounds:** how long is the longest request/job; what are the limits for downtime, backlog, RTO/RPO, and resources?

```mermaid
flowchart TD
    S[Start with a workload] --> A{Receives and serves direct requests?}
    A -->|Yes| B{Can another Pod replace it without losing essential state?}
    B -->|Yes| C[Stateless service]
    B -->|No| D[Stateful service]
    A -->|No / mainly pulls work| E{Receives work via queue, schedule, event, or batch?}
    E -->|Yes| F[Background workload]
    E -->|No| G[Re-examine topology and behavior]
    F --> H{Does it have data, offsets, or identity strictly bound to an instance?}
    H -->|Yes| I[Background + stateful]
    H -->|No; external state is recoverable| J[Background + stateless]
```

**Classification examples:**

| Component | Better Classification | Why It Matters During Release |
|---|---|---|
| Multi-replica REST API, sessions in Redis | Stateless service | Requests can shift, but session/schema compatibility is required |
| API saving unprocessed uploads to `/tmp` inside Pod | Not safely stateless yet | New Pods cannot see local files; move to object storage or add resume flow |
| WebSocket gateway holding open connections in RAM | Stateless for persistent data, **connection-stateful** | Draining/reconnect or affinity may be needed |
| PostgreSQL primary and standby | Stateful service | Quorum/failover, replication, PVCs, and data compatibility |
| Worker pulling orders from queue to send emails | Background, usually stateless with durable queue | ACKs, retries, idempotency, graceful shutdown |
| Kafka consumer storing offsets and processing partitions | Background + processing-progress stateful | Rebalancing, offset commits, replay, and event compatibility |
| CronJob running daily reports | Background job | Overlapping runs, reruns, schedule limits, and output uniqueness |
| Job altering data schema | Background job **affecting shared state** | Requires dedicated deploy ordering, migration, and rollback plan |

## 4. Mapping Workload Types to Deployment Strategies

### 4.1. Four Strategies to Distinguish

- **Recreate:** stops the old version then creates the new version. Leaves a serving gap if no alternative path exists; consumes less concurrent capacity and avoids running two application versions simultaneously.
- **Rolling Update:** gradually replaces subsets of replicas. Old and new run concurrently for a time; disruption depends on health, capacity, replica count, and `maxSurge`/`maxUnavailable` limits.
- **Blue-Green:** prepares a new environment ("green") alongside the live environment ("blue"), verifies it, then shifts traffic or entrypoints. Allows rapid revert **when** data, connections, and contracts are compatible; typically requires more resources.
- **Canary:** directs a small percentage of requests, users, or jobs to the new version, observes, and ramps up gradually. Requires strong telemetry and controlled routing/shedding; adds operational complexity and a multi-version coexistence window.

### 4.2. Guidance Matrix

| Workload Type | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| **Stateless API** | Suitable when downtime is acceptable or overlap is impossible | **Usually sensible default** with multiple replicas, capacity, and solid readiness | Suitable when full environment testing and controlled cutover are needed; resource-heavy | Suitable for risky changes when metrics and traffic router exist |
| **Stateful database/service** | May be needed for upgrades disallowing overlap; budget downtime and backups | **Only if product supports** node-by-node upgrades preserving quorum, volumes, version compatibility | Complex data duplication/sync; must not accidentally create split-brain writers | On **customer subset/read paths** or supported replicas; never arbitrarily canary a subset of writer nodes |
| **Continuous queue worker** | Can create a processing gap; queue must retain work | Usually suitable with draining and retries; check for duplicate processing | Must prevent both consumer sets from causing unwanted side effects | Can canary a separate worker/partition/queue group, though % Pods **does not automatically equal % work** |
| **Job/CronJob** | Run new job per schedule/plan; avoid killing old jobs mid-flight | Does not apply mechanically like web Deployments; create new Job version | Test run against isolated data/outputs | Test run on a controlled subset of data/events with reconciliation |

This matrix is a **starting point**. Final choices still depend on RTO/RPO, data contracts, concurrency tolerance, error observability, and resource budgets.

### 4.3. Common Misconceptions

**Single stateless Pod:** Rolling Update does not magically yield zero downtime. If the cluster lacks capacity to start a new Pod before removing the old one, rollouts can stall or cause outages; faulty readiness checks can also send traffic too early.

**Three database Pods:** increasing replica counts does not guarantee independent replaceability. Replication/quorum mechanics and each Pod's role are what decide.

**Two worker Pods:** both can pull jobs and finish at different speeds; adding a Pod does not create an exact 50% message canary. To test 5% of data, you need proper data/event routing.

**Blue-Green with a shared database:** fast API traffic cutover does not mean fast data rollback. If green writes data in a format blue cannot understand, switching routes back is insufficient to recover.

## 5. Technical Criteria to Lock In Before Deploying

### 5.1. Downtime, Serving Capacity, and Risk Level

Specify measurable targets rather than vague phrases like "no downtime allowed":

| Criterion | Check Question | Impact on Strategy |
|---|---|---|
| Downtime/SLO | How many failed requests or outage minutes are permitted? | Recreate may violate strict serving paths |
| Replicas & capacity | Is there enough CPU/RAM/quota for concurrent Pods? | Rolling needs surge resources; Blue-Green nearly doubles application footprint |
| Processing duration | How long is the longest request/job? | Determines draining and `terminationGracePeriodSeconds` |
| Blast radius | How many users/jobs may a bug in the new version affect? | Canary limits exposure if routing is accurate |
| Observability | Are error rates, latency, saturation, queue lag, and business checks sufficient? | Do not expand Canary without fault detection |
| Compatibility | Do old/new share compatible data, APIs, and message schemas? | Rolling/Blue-Green/Canary usually require an overlap phase |
| Recovery | Is image rollback tested? Does data remain backward-readable? | Code rollback is easier than rolling back schemas or emitted events |

**Resources must be sized for rollout peak**, not steady state: a Deployment with `replicas: 3` and `maxSurge: 1` can require capacity for **4 Pods** during replacement. With Blue-Green, calculate capacity for both colors and related dependencies.

### 5.2. Health Checks Are Not Business Verification

In Kubernetes:

- **`startupProbe`:** gives slow-starting apps enough time before other checks take effect.
- **`readinessProbe`:** determines whether a Pod should receive traffic via a Service; must reflect true serving readiness.
- **`livenessProbe`:** detects deadlocked processes so Kubernetes can restart them. Avoid making liveness mechanically depend on a transiently failing external system, as this can trigger cascading restart loops.

A passing HTTP probe is only **one signal**. During rollouts, also monitor user journeys, error rates, p95/p99 latency, database queries, queue lag, retries, and Kubernetes events. Design observation windows long enough for load-dependent bugs to surface.

### 5.3. Data Compatibility When Multiple Versions Run Concurrently

Rolling/Canary/Blue-Green strategies typically involve **a window where old and new versions coexist**. Verify both directions:

- **Backward compatibility:** the new version can read and process data/messages created by the old version.
- **Forward compatibility:** the old version can still read data/messages created by the new version, at least through the expected rollout and rollback window.
- **API/protocol compatibility:** contracts across clients, workers, producers/consumers, DB drivers, and cache keys remain unbroken.

A safe migration pattern usually uses **expand → migrate → contract**:

1. **Expand:** add new schema elements so the old version continues running, e.g., adding nullable columns or new tables; avoid dropping or repurposing active columns.
2. **Deploy compatible code:** the new version supports reading both old and new formats; if dual-writing, clearly design error handling and reconciliation.
3. **Backfill/verify:** migrate data in batches, monitor discrepancies, and verify integrity.
4. **Switch:** shift read/write flows as planned while monitoring both versions.
5. **Contract:** remove old schemas/behaviors only after no dependent consumers remain and the rollback window has passed.

If the new version writes formats the old version cannot parse, **application rollback may be unsafe** even if `kubectl rollout undo` succeeds. A separate data plan (backup/PITR/restore, reverse conversion, or forward fix) must be reviewed prior to release.

## 6. Hands-On Examples on Kubernetes

The following examples illustrate principles. Replace image names, resources, probes, quotas, and settings with your system's actual values before use.

### 6.1. Stateless API: Safe Rolling Updates Need Readiness and Capacity

Example three-replica Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  progressDeadlineSeconds: 300
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example.registry/orders-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

**Explanation:** `maxSurge: 1` permits creating one extra Pod; `maxUnavailable: 0` requires maintaining available replicas per rollout rules; readiness keeps new Pods out of the Service until ready. These are **necessary conditions**, not absolute zero-downtime guarantees: the app must also handle SIGTERM, in-flight requests, long-lived connections, load balancers, propagation delays, and real resource limits.

Sample observation commands:

```bash
kubectl apply -f orders-api.yaml
kubectl rollout status deployment/orders-api --timeout=5m
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe deployment orders-api
```

In an environment where data compatibility is verified, you can revert to a previous Deployment revision:

```bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=5m
```

**Note:** `rollout undo` swaps the Deployment revision; it does not undo written data or side effects from the new version.

### 6.2. Stateful: Node-by-Node Upgrades Must Respect Cluster Properties

A Kubernetes `StatefulSet` typically includes elements like:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: example-db
spec:
  serviceName: example-db-headless
  replicas: 3
  selector:
    matchLabels:
      app: example-db
  updateStrategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: example-db
    spec:
      containers:
        - name: db
          image: example.registry/example-db:v2
          volumeMounts:
            - name: data
              mountPath: /var/lib/example-db
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
```

This is **strictly an illustrative structure**, not a production-ready PostgreSQL/Kafka manifest: it omits the headless Service, replication config, secrets, security, backups, leader election, and product-specific health checks. Never apply this manifest directly to a real database.

The strategy selection workflow for stateful workloads should follow datastore guidance:

1. Verify backups and test restores, replica/leader/quorum health, disk space, and replication lag.
2. Confirm version upgrade paths and protocol/data format compatibility rules.
3. Determine node upgrade order, failover rules, and when to pause writes if necessary.
4. Monitor read/write availability, lag, catch-up, failover, and data integrity after each step.
5. Proceed to the next node only once the cluster stabilizes; prepare data recovery if the new version introduces an incompatible format.

```bash
kubectl get statefulset example-db
kubectl get pods -l app=example-db -o wide
kubectl get pvc
kubectl rollout status statefulset/example-db --timeout=10m
```

**Never assume** "StatefulSet RollingUpdate = zero-downtime database upgrade." Kubernetes manages Pods; only the application or operator knows when leaders can step down, quorum stays intact, and data can recover.

### 6.3. Queue Workers: Draining and Idempotency

Suppose a worker processes `order.created`:

```text
receive(message)
  -> check whether idempotency_key has already completed
  -> execute side effects with appropriate deduplication mechanism
  -> persist the result durably
  -> ACK message

upon receiving SIGTERM
  -> stop fetching new messages
  -> finish or safely hand off in-flight work
  -> ACK only completed work
  -> exit before grace period expires if possible
```

If the worker ACKs **before** saving results, a crash can lose work. If it ACKs **after**, crashing between sending an email/recording a charge and ACKing can cause the queue to redeliver; hence idempotency must be designed via **unique business keys**, transactional outbox patterns, or destination reconciliation. Never assume queues provide end-to-end exactly-once delivery.

Example Pod spec for a continuously running worker:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: example.registry/email-worker:v2
          # Application catches SIGTERM, stops pulling new jobs,
          # and completes or checkpoints in-flight work.
```

A 120-second limit is only valid if maximum processing duration and shutdown behavior have been measured. For multi-hour jobs, use **checkpoint/resume or durable retry mechanisms**, not just longer grace periods. When rolling out or canarying workers, monitor queue depth, oldest message age, retry errors, dead-letter queues, and duplicate side effects.

### 6.4. Jobs and CronJobs: Ensuring Bounded Runs and Preventing Overlaps

For a nightly aggregation task, a `CronJob` can use:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.registry/report-job:v2
```

`concurrencyPolicy: Forbid` prevents two Jobs from **the same CronJob** from running concurrently if the previous run has not finished; it may skip a scheduled run if the next trigger arrives while the old Job is still active. It **does not** guarantee system-wide single business execution: schedulers, retries, or other job triggers still require idempotency and output checks. To canary a batch job, partition input datasets or run dry-runs/reconciliations against isolated outputs rather than immediately swapping the image across the entire production schedule.

## 7. Practicing Strategy Selection Across Three Scenarios

### Scenario A — Payment API with a Shared Database

**Current state:** Three-replica API, sessions stored outside Pods; billing logic changes; shared database across both versions. Goal is minimizing failed requests and detecting billing bugs early.

**Classification:** API is stateless regarding Pod data, yet business-critical; the database is a stateful dependency.

**Suggested choice:** Canary for a controlled user group or request percentage, provided real traffic routing and business metrics exist; Rolling Update can also work for small, thoroughly tested fixes. Prepare backward-compatible migrations prior to canarying.

**Verification:** payment success rate, order totals/reconciliation, 5xx, p95 latency, duplicate write counts. If thresholds are breached, stop ramping the canary and revert traffic to stable; reconcile transactions processed by the canary. Never treat reverting traffic as undoing completed transactions.

### Scenario B — Three-Node Database Cluster

**Current state:** each node holds distinct data/roles; replication and vendor-defined version upgrade rules exist. Goal is preserving read/write availability during version upgrades.

**Classification:** stateful; must preserve identity, PVCs, quorum/replication, and format compatibility.

**Suggested choice:** follow the node-by-node upgrade procedure **if** the product/operator confirms support and the cluster has sufficient redundancy. If the upgrade does not support concurrent versions, consider a maintenance window/Recreate or a vendor-supported cutover solution.

**Verification:** restorable backups, healthy replicas before each step, replication lag, failover tests per documentation, read/write checks after each step, and data integrity. Never spin up a "green database" and switch write traffic without a data consistency and writer-role solution.

### Scenario C — Queue-Driven Image Processing Worker

**Current state:** each job takes 2–4 minutes, queue storage is durable, workers handle multiple jobs concurrently; the new version swaps the image compression library.

**Classification:** background; nearly stateless processes, yet carrying **in-flight jobs** and output state.

**Suggested choice:** Rolling Update with workers that stop pulling jobs, support checkpointing/retries, and are idempotent; if the change risks producing corrupted files, test Canary on an isolated queue/partition/job subset first.

**Verification:** queue backlog and job age, corrupted output count, retries and duplicate files, completion rate, drain duration. For work exceeding the grace period, safely return jobs to the queue or checkpoint; never kill mid-flight and treat it as a clean exit.

## 8. Deployment and Rollback Checklist by Workload Type

Use this checklist when planning releases:

| Stage | Stateless API | Stateful Service | Background Workload |
|---|---|---|---|
| **Pre-rollout** | Verify replicas, request routing, probes, surge capacity, API/schema compatibility | Check backups, replication, quorum, PVCs, version skew, failover plan | Check ACK/retries, idempotency, job duration, queue retention, checkpoints |
| **During rollout** | Monitor Pod Ready, 5xx, latency, saturation, traffic shift | Watch role/leader, catch-up, lag, reads/writes, pause at safety gates | Watch backlog, job latency, retries, dead-letter, in-flight jobs |
| **Proceed decision** | Error budget healthy, business metrics stable | Cluster consistent and redundancy meets requirements | Outputs accurate, no lost/duplicated work, backlog not growing abnormally |
| **Rollback** | Revert traffic/revision to old version if data compatible | Follow app/operator runbook; may need restore/forward fix | Stop faulty version, preserve in-flight work, verify retries and reconcile side effects |

A minimal **runbook** must answer: who is authorized to halt a rollout, which metrics are stop thresholds, how long to observe, how to revert traffic or swap images, what data needs reconciliation, and how to confirm system stability.

**Common pitfalls:**

1. **Equating "no database inside Pod" with fully stateless.** Local sessions, WebSockets, or temp files can still bind state to an instance.
2. **Making liveness probes overly sensitive to external dependencies.** A brief database hiccup can send every application Pod into a restart loop.
3. **Assuming adding replicas solves all downtime.** Quorum, storage, capacity, and startup remain potential bottlenecks.
4. **Treating Deployment pod ratios as exact Canary percentages.** Pod counts rarely match traffic ratios or job shares; use a router and measurable splitting.
5. **Rolling back only the container image.** Altered schemas, messages, payments, emails, files, and caches need independent data/side-effect plans.
6. **Killing workers and relying on retries without deduplication.** Retries prevent data loss, yet can repeat side effects multiple times.

## 9. Self-Check Questions

**Question 1.** An API has three replicas and stores orders in PostgreSQL, but stores login sessions in each Pod's RAM. Can you declare the API fully stateless and roll out with zero downtime?

*Suggested answer:* No. Sessions are tied to Pods; externalize sessions or adopt an appropriate session mechanism, then verify readiness, capacity, and draining before choosing Rolling Update.

**Question 2.** A queue worker completes a transaction on an external system but crashes before ACKing. On restart, the queue redelivers the message. Which mechanism takes priority?

*Suggested answer:* Idempotency keys/reconciliation or an appropriate transactional outbox; prevent repeated side effects. Changing images or extending grace periods will not close this failure window.

**Question 3.** A Blue-Green API sharing a database cuts over to green, and green writes a new record type blue cannot parse. Is pointing traffic back to blue a safe rollback?

*Suggested answer:* No. Data compatibility and migrations must be designed upfront; rolling back code does not reverse data changes.

**Question 4.** When is a Rolling Update permitted on a three-node database cluster?

*Suggested answer:* When the datastore supports ordered node-by-node upgrades, sufficient quorum/replication remains, version/data compatibility holds, and reliable backups, monitoring, and failover/rollback runbooks exist. "Three replicas" alone is insufficient.

**Question 5.** Does setting `concurrencyPolicy: Forbid` on a CronJob guarantee a report is generated only once per day?

*Suggested answer:* No. That policy only stops overlapping Jobs from the same CronJob; retries, missed schedules, and other execution triggers still require business keys, idempotency, or output checks.

## Conclusion

When choosing a deployment strategy, **classify each component by where it keeps state and how it receives work**, then evaluate concrete operational conditions:

- **Stateless** workloads are easier to replace and reroute, yet still require capacity, health checks, draining, and compatible contracts.
- **Stateful** workloads prioritize data preservation, identity, quorum, and upgrade ordering before optimizing rollout speed.
- **Background workloads** prioritize zero lost work, zero duplicate side effects, checkpoint/retry logic, and backlog control; they can simultaneously be stateful or stateless.

Only after understanding those traits should you use **downtime, resource, and risk** requirements to select Recreate, Rolling Update, Blue-Green, or Canary—paired with plans for observability, traffic shifting, and rolling back **both application and data**.
