# Choosing Leader Election vs. Other Task Coordination Mechanisms

## Goal and Context

A Spring application has three replicas, each containing the same `@Scheduled` method. The development team wants to "run the task only once", so they consider adding leader election. That decision is only right when the real requirement is having one replica hold an active role. If the requirement is not missing individual orders, distributing work across multiple workers, or resuming a batch after a failure, a more explicit work-management mechanism is needed.

In the **SPRING_CLOUD_KUBERNETES** module, leader election is an optional capability alongside discovery, configuration, load balancing, and Pod health monitoring. This lesson helps choose the right capability to deploy, rather than using one shared leader for every background task.

After this lesson, you will be able to:

- Distinguish leadership, ownership of processing a unit of work, and uniqueness of business side effects.
- Choose among leader election, Job/CronJob, per-run locking, queues, and database work-claiming mechanisms.
- Recognize the need for stateful schedulers, batch checkpoints, or workflows.
- Evaluate load, recovery, permissions, and operational cost.
- Write an architecture decision with verifiable criteria and evidence.

## 1. Turn "Run Once" Into Concrete Requirements

"Run once" can mean several different things:

| Intent | Example | What must be controlled |
| --- | --- | --- |
| One active coordinator | Only one replica maintains a polling session against an external source | Active/standby role |
| One run per scheduled time | Daily report at 02:00 | Trigger, execution period, and missed schedules |
| One worker holds one item at a time | Processing each pending order | Item ownership and lease expiration |
| No duplicate business side effects | Sending the same reconciliation request multiple times still writes one result | Idempotency, transactions, or fencing |
| Resume from saved progress | Batch reading millions of records | Checkpoints, step state, and input data |
| Per-entity ordering | Operations on the same account never reorder | Partition/key and version control |

These intents can coexist. A leader can coordinate multiple workers; a CronJob can launch a Spring Batch job; workers pulling from a queue still need idempotency.

Before choosing a technology, answer:

1. Does a unit of work have a stable identifier?
2. Does work arrive from a schedule, events, a database table, or a continuous polling loop?
3. Can each item be processed independently? Over what scope is ordering required?
4. When a worker dies, who knows which items are unfinished and who reclaims them?
5. To what extent are retries, skipping a scheduled run, or duplicate processing tolerable?
6. Do external side effects outside the database support idempotency or version checks?
7. What are the maximum takeover time and maximum backlog age?
8. Which databases, brokers, or schedulers does the system already operate?
9. Does ownership need single-namespace, single-cluster, or multi-cluster scope?

Do not use replica count as the answer to those questions.

## 2. Three Guarantee Boundaries That Must Be Distinguished

### 2.1. Leader election selects an active role

In an active/standby model, multiple candidates coordinate so one candidate holds the leader role. The application must use leadership events or state to start and stop the corresponding workload.

The traditional Fabric8 mechanism described in Spring Cloud Kubernetes 3.3 documentation uses a ConfigMap and `OnGrantedEvent`, `OnRevokedEvent` events. See [Leader Election 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Having a leader dependency does not automatically make every `@Scheduled`, HTTP endpoint, or consumer "run only on the leader". Execution logic must be wired to the leadership lifecycle.

### 2.2. Work claiming identifies which worker owns an item

A queue or work table can attach state to each item:

~~~text
READY → RUNNING → DONE
           ↓
       RETRY / FAILED
~~~

This mechanism answers a different question: which items are unfinished, who is working on them, and when can they be reclaimed?

Leader election alone does not create a business READY/RUNNING/DONE list. If cursors, dispatched item lists, or progress live only in the old leader's RAM, a new leader will not automatically recover them.

### 2.3. Unique side effects must be protected at the target resource

For example, a worker calls an external API successfully and crashes before recording DONE. The next worker does not know that call succeeded and may call it again.

You cannot infer from a lock record that an external side effect happened only once. Kubernetes leader election documentation also distinguishes election from fencing guarantees; see [client-go fencing notes](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection). This is a principle to evaluate, not a claim that the Spring application in this lesson uses client-go.

You must specify the boundary of an "exactly once" promise: writes within one database transaction, message processing within one system, or side effects against an external API. Those boundaries do not automatically join into one global transaction.

## 3. The Scenario Where an Old Leader Keeps Working

A scenario that must be tested:

~~~text
t0: Pod A holds leadership and starts a unit of work
t1: A loses contact with the coordination store or suffers a long pause
t2: Under the rules of the active mechanism, Pod B acquires leadership
t3: A continues executing old work or a previously sent request still completes
~~~

You must not assume Pod A was halted by the OS at t2. Even after A learns it lost leadership, an in-flight network operation sent earlier can still complete.

There are three different layers of mitigation:

| Measure | What it helps with | Limitation |
| --- | --- | --- |
| Stop accepting new work on leadership loss | Reduces new work originating from the old leader | Does not recall already-sent side effects |
| Stable business idempotency key | Retries produce no extra side effects if the target honors the contract | Must define the key and result retention window |
| Fencing token or version checked by target | Target rejects operations from an old owner | Target must actually check the token on write operations |

Example of a suitable key: `reconcile:order-42:period-17`. Individual attempt request IDs may differ, yet the idempotency key for the same side effect must remain stable.

A token merely written to logs does not provide fencing. A counter incremented locally inside each Pod also does not establish global ordering. With Lease/ConfigMap, do not automatically treat `resourceVersion` as a monotonically increasing global number usable for business fencing.

If the target resource supports neither idempotency nor fencing, you need an appropriate result-checking, reconciliation, or side-effect-limiting design; shortening election timeouts does not solve this boundary.

## 4. Selection Table by Primary Requirement

| Mechanism | Fits when | Where is work/progress stored? | What else is needed |
| --- | --- | --- | --- |
| Spring Cloud Kubernetes leader election | A continuous coordinator role needs active/standby | Application must persist outside election | Stop/takeover, checkpoints, deduplication |
| Kubernetes Job | A finite run must execute to completion | Job tracks workload status; business progress stored by app | Idempotency and task restart/resume |
| Kubernetes CronJob | Finite scheduled work accepting chosen schedule semantics | CronJob/Job and business result store | Execution periods, missed runs, deduplication, and backfill |
| Per-run lock for `@Scheduled` | Keeping in-app scheduler, only preventing overlapping runs | Lock store; no per-item history by default | TTL, skip/retry, and idempotency |
| Queue with multiple workers | Work arrives per item/event, needing backlog absorption and worker scaling | Broker plus required state/result store | Ack, redelivery, retry, and deduplication |
| Work table with atomic claiming | Work already lives in database, needing per-item state and queries | Work table | Leases, versions, retries, indexes, and cleanup |
| Distributed scheduler with persistent store | Many triggers, dynamic schedules, centralized misfire/recovery management | Scheduler's job store | Execution contract and idempotency |
| Stateful batch/workflow | Multi-step, checkpoints, waits, or complex recovery | Appropriate repository/execution history | Step design, external interactions, and governance |

An existing database can serve as a suitable work-claiming option early on; that does not mean a database always replaces a broker better. Similarly, having Kubernetes does not mean every task needs an in-app leader.

Decision flow diagram:

~~~mermaid
flowchart TD
    A[Define unit of work and recovery requirements] --> B{Dominant characteristic?}
    B -->|Continuous active role| C[Consider leader election]
    B -->|Finite scheduled run| D[Job/CronJob or persistent scheduler]
    B -->|Many independent items| E[Queue or work table]
    B -->|Multi-step and resumable| F[Stateful batch or workflow]
    C --> G[Protect side effects and persist progress]
    D --> G
    E --> G
    F --> G
~~~

These branches do not preclude combining mechanisms, yet each added component must have a clear responsibility.

## 5. When to Use Spring Cloud Kubernetes Leader Election

### 5.1. Suitable scenario

For example, an external system only allows one active file-scanning session. The application has multiple standby replicas and needs:

- Only one replica opens a scanning session at a time per the coordination design.
- When that replica becomes unavailable, another replica can take over.
- Cursors or the list of received files are persisted durably.
- Files have identifiers so retries do not generate duplicate work.
- Actions exist to stop accepting new work when leadership is revoked.

Here, the leader holds a **long-lived role**. It can dispatch items to a queue or work table; processing each item does not have to run on the leader.

~~~text
One leader scans the source
        → creates tasks with unique business keys
        → multiple workers claim tasks
        → persist results and progress
~~~

This separation works well when the constraint applies only to scanning the source, while processing individual items can run in parallel.

### 5.2. Lock down implementation by version

Do not use one generic configuration set across all versions:

| Documentation baseline | Described mechanism | What to lock down |
| --- | --- | --- |
| 3.3 branch, traditional Fabric8 | ConfigMap, Spring Integration Granted/Revoked events | ConfigMap name, namespace, role, candidate, and Pod/ConfigMap permissions |
| Shown 5.1.0 docs, native option | Lease or ConfigMap; StartLeading/StopLeading/NewLeader | Supported features, property group, lock type, and corresponding events |

See [Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html) for the native option. Do not assume that because a new option exists, the old implementation was immediately removed in every version.

Example property group for the traditional ConfigMap mechanism:

~~~yaml
spring:
  cloud:
    kubernetes:
      leader:
        enabled: true
        namespace: tasks-lab
        config-map-name: source-scanner-leaders
        role: source-scanner
~~~

This expresses a decision about the contention group, not a complete deployment manifest. You still need the right dependencies, client, RBAC, and lifecycle handling for your version.

Using the same role in a different namespace or with a different lock creates separate coordination groups. Two clusters with independent API servers also do not form a single global leader group merely by naming a ConfigMap identically.

### 5.3. The lifecycle must control the work

Design pseudocode, not an out-of-the-box API:

~~~text
on leadership granted:
    allow accepting new units of work

on leadership revoked:
    stop accepting new units of work
    cancel what can be canceled safely
    finish or reconcile in-flight work per contract

on each processing attempt:
    verify work is still allowed to be accepted
    claim item ownership if the system uses claims
    execute with a stable idempotency key
    persist progress/result conditioned on current ownership
~~~

Spring Integration provides events and a Context so applications can react to leadership; see [Leadership Event Handling](https://docs.spring.io/spring-integration/reference/leadership-event-handling.html).

Do not place a long-running task inside a listener and assume the framework will automatically cancel it on leadership loss. A killed process also gets no chance to handle a revocation event. Design recovery without relying solely on graceful stop callbacks.

### 5.4. When leader election is insufficient or unnecessary

Consider another mechanism if:

- There are thousands of independent items yet only the leader processes all of them.
- There is no place to store in-progress work outside RAM.
- The primary need is finite scheduled reporting.
- Per-execution history, missed schedules, or backfills are needed.
- Exclusivity spans multiple clusters while the lock exists only inside each cluster.
- Side effects demand guarantees at the target resource that the design lacks.

Adding followers does not increase throughput of a single sequential stream running on the leader.

## 6. When to Choose Job or CronJob

### 6.1. Finite task with a clear completion point

For example, a nightly reconciliation report reads data for one period, emits results, and exits. A Kubernetes CronJob suits creating Jobs on a schedule; there is no need to keep three JVMs running all day just waiting for one run.

Illustrative manifest for an existing lab namespace:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-reconciliation-report
  namespace: tasks-lab
spec:
  schedule: "0 2 * * *"
  timeZone: Asia/Ho_Chi_Minh
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          automountServiceAccountToken: false
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.com/team/report-runner:1.0.0
              args:
                - "--task.mode=nightly-report"
              resources:
                requests:
                  cpu: 100m
                  memory: 256Mi
                limits:
                  cpu: "1"
                  memory: 512Mi
~~~

Replace the image with your real application. The process must execute one finite pass and exit with an appropriate status code; a web app that simply starts a server will not complete the Job on its own.

`timeZone` must be supported by the cluster; this field is stable since Kubernetes 1.27. Job history is not a complete business audit store. See [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/).

### 6.2. Understand the scope of schedule policies

`Forbid` prevents concurrent overlap between Jobs created by **the same CronJob**. It does not lock out manual Jobs, other CronJobs, or other applications touching the same data.

`startingDeadlineSeconds` is the tolerance window for delayed starts, not maximum runtime. Job runtime is controlled separately; see [CronJob API](https://kubernetes.io/docs/reference/kubernetes-api/batch/cron-job-v1/).

Business decisions needed:

- Must a missed period be caught up?
- From which parameter does a catch-up run receive its data period?
- If two runs target the same period, by what key does the system recognize it?
- Does a retry reprocess from scratch or from a checkpoint?

Do not use Pod start time as the sole identifier of a reporting period, because a delayed run or retry may process an earlier period's data.

### 6.3. A Job does not automatically produce exactly-once side effects

Job documentation notes that even when both parallelism and completions equal one, the program can still be started twice in certain situations. See [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Therefore, periodic reports still need an identifier like `report:tenant-7:period-17`, an overwrite/publication policy, and retry handling. CronJob chooses when to create work; result uniqueness is an application contract.

## 7. When Keeping @Scheduled and Locking Per Run

### 7.1. Per-task locking differs from long-lived leader election

If the system already has a few short scheduled tasks and each run is independent, you can lock by task name:

~~~text
Each replica has a local schedule
        → tries to acquire the task lock
        → the replica acquiring the lock executes that run
        → other replicas skip or handle per chosen policy
~~~

The replica executing the next run is not necessarily the replica that executed the previous one. This mechanism can be simpler than maintaining a shared leader role across all tasks.

Spring `@Scheduled` schedules execution for the corresponding beans; it does not coordinate across JVMs by itself. See [Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

### 7.2. Understand how the library handles runs that fail to acquire the lock

For example, ShedLock documents that runs on other nodes are skipped while a task lock is held; it is not a full distributed scheduler. See [official ShedLock documentation](https://github.com/lukas-krecan/ShedLock).

This works well for polling tasks that can run again on the next tick, yet does not automatically meet a requirement that "every trigger firing must be recorded and processed".

Decisions to lock down:

- Is losing a scheduled tick acceptable?
- Can the lock lease expire before the task finishes?
- Is lock renewal used, and how does the task react if renewal fails?
- Which clock or time source does the provider use?
- Does a lock key cover the exact business scope?
- When a process dies, what work does the next run pick up?

Setting a huge lock duration only increases wait time after a crash; setting it too small can allow an old run to keep executing when a new run begins. You must verify both stopping work and protecting side effects.

### 7.3. When not to stop at a locking solution

Locking a method is insufficient if you need per-item history, per-item retries, backpressure, key-based partitioning, or multi-step state.

Do not use one global lock across all tasks just to avoid designing the unit of work. Doing so can serialize inherently independent work and create unnecessary backlog.

## 8. When to Choose a Queue and Multiple Workers

### 8.1. The unit of work is clear

For example, each `OrderReadyForReconciliation` event corresponds to one independently processable item. A queue lets multiple workers consume concurrently rather than having only a leader do all the work:

~~~text
Producer → durable queue → worker A
                        → worker B
                        → worker C
~~~

The work-queue pattern distributing tasks across multiple workers is illustrated in [RabbitMQ Work Queues with Spring AMQP](https://www.rabbitmq.com/tutorials/tutorial-two-spring-amqp). That is a foundational example and does not require projects to choose RabbitMQ if a suitable broker already exists.

Usually there is no need to wrap the entire consumer group in leader election. Doing so could neutralize the broker's own work-distribution capability.

### 8.2. Ack does not eliminate the duplicate-processing window

Typical processing flow:

1. Worker receives an item with a stable business key.
2. Checks or establishes processing ownership per contract.
3. Executes and persists the result.
4. Acks/commits offset after an appropriate durability milestone.

If a worker crashes after step 3 and before step 4, the item can be redelivered. If it acks too early, a crash can lose unsaved work.

RabbitMQ distinguishes consumer acknowledgements from publisher confirms; confirming a message reached the broker does not mean the business task completed. See [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

Consequently, coordinate:

- Idempotency by business key.
- Bounded retry policy with backoff.
- A destination for items failing after repeated attempts.
- Limits on in-flight work so one worker does not hoard too many items.
- Visibility into backlog, oldest item age, and redelivery counts.

If both writing to a database and publishing an event, account for the window between the two operations. You can use an outbox or an appropriate transactional design; leader election does not commit two systems together.

### 8.3. Choose parallelism scope and ordering

Not all items are independent. If operations on the same order must preserve order, pick a partition key or per-entity coordination mechanism genuinely supported by both broker and application.

A system-wide lock can preserve order by removing all concurrency, yet is usually broader than the scope needing protection. Distinguish:

- Global ordering.
- Ordering within a tenant/account/order.
- Requiring only that the final state satisfies version checks, without strict execution ordering.

Multiple consumers and multiple replicas do not by themselves guarantee FIFO at the business-outcome level.

## 9. When to Choose a Database Work Table

### 9.1. Leverage where work already lives

If items already reside in a database and the team does not operate a broker yet, transactional work claiming may fit. Instead of electing a global leader, each worker claims a disjoint set of items.

The section below illustrates with **PostgreSQL**, not verbatim SQL for every database. Parameters such as `:worker_id` are bound by the application layer, for example via NamedParameterJdbcTemplate.

Simplified schema:

~~~sql
CREATE TABLE task_work (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_key   text NOT NULL UNIQUE,
    status         text NOT NULL DEFAULT 'READY'
                   CHECK (status IN ('READY', 'RUNNING', 'DONE', 'FAILED')),
    available_at   timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    owner_id       text,
    lease_until    timestamptz,
    claim_version  bigint NOT NULL DEFAULT 0,
    attempts       integer NOT NULL DEFAULT 0,
    completed_at   timestamptz
);
~~~

A unique `business_key` prevents creating two rows for the same unit of work under the defined contract. It does not protect an external API from being called twice.

### 9.2. Atomic work claiming

~~~sql
WITH picked AS (
    SELECT id
    FROM task_work
    WHERE available_at <= CURRENT_TIMESTAMP
      AND (
          status = 'READY'
          OR (
              status = 'RUNNING'
              AND lease_until < CURRENT_TIMESTAMP
          )
      )
    ORDER BY id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE task_work AS task
SET status = 'RUNNING',
    owner_id = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds',
    claim_version = task.claim_version + 1,
    attempts = task.attempts + 1
FROM picked
WHERE task.id = picked.id
RETURNING task.id,
          task.business_key,
          task.owner_id,
          task.claim_version,
          task.lease_until;
~~~

Run work claiming in a short transaction and commit ownership before doing long work. Never hold a row lock in an open transaction across network calls.

`SKIP LOCKED` skips currently locked rows, fitting some queue-like tables yet not providing a consistent snapshot for general queries. See [PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html).

`ORDER BY id` assists item selection in the example; it does not guarantee completion order when multiple workers run concurrently.

### 9.3. Renew and complete conditioned on the exact claim

If a task takes longer than the lease window, a conditional heartbeat can be used:

~~~sql
UPDATE task_work
SET lease_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds'
WHERE id = :task_id
  AND owner_id = :worker_id
  AND claim_version = :claim_version
  AND status = 'RUNNING'
  AND lease_until > CURRENT_TIMESTAMP;
~~~

If the updated row count is zero, the worker must not assume it still owns the item. Stop accepting further work and handle in-flight work per contract.

Completion must also verify the claim version:

~~~sql
UPDATE task_work
SET status = 'DONE',
    completed_at = CURRENT_TIMESTAMP,
    lease_until = NULL
WHERE id = :task_id
  AND owner_id = :worker_id
  AND claim_version = :claim_version
  AND status = 'RUNNING'
  AND lease_until > CURRENT_TIMESTAMP;
~~~

The updated row count must be checked. The version condition prevents a stale worker from marking DONE on a newer claim that superseded it.

However, this query only guards updating the task row. It does not cancel an HTTP request sent earlier. If the external resource does not check versions, you still need idempotency or an appropriate reconciliation mechanism.

If business results live in the same database, verifying ownership, writing results, and updating status should be designed in the same short transaction with appropriate locks/constraints. Do not write results in one transaction and check ownership only in another while assuming the entire side effect is protected.

### 9.4. This is not yet a complete task engine

The example still needs completion per real requirements:

- Indexes and query plans for target load.
- Backoff, attempt limits, and terminal failure states.
- Handling stuck items, overdue renewals, or repeatedly reclaimed items.
- Fairness monitoring, starvation, and item age.
- Retention/archiving so the table does not grow unboundedly.
- Handling database failover or transactions with ambiguous outcomes.
- Testing an old worker continuing after lease expiration.

Using database time centralizes the clock source in the example, yet does not eliminate pauses, latency, and external-operation issues. Renewal/completion transactions must be short; never rely on a long-open transaction to infer current time.

## 10. When Stateful Schedulers, Batch, or Workflows Are Needed

### 10.1. Distributed schedulers manage schedules more cleanly

If requirements include many dynamic schedules, durable triggers, misfire policies, and execution governance, a persistent-store scheduler can fit better than building a leader loop plus multiple `@Scheduled` methods yourself.

Quartz clustering with JDBC JobStore uses a shared database to coordinate nodes and provides recovery behavior based on job configuration. Not every JobStore or Quartz setup forms a cluster. See [Quartz JDBC JobStore Clustering](https://www.quartz-scheduler.org/documentation/quartz-2.3.0/configuration/ConfigJDBCJobStoreClustering.html).

What the scheduler manages is schedules and execution firings under its contract. It does not make external side effects non-repeatable.

Compare operational costs too: schema/job store, node configuration, upgrades, misfire observability, and handling rerun jobs.

### 10.2. Batch needs progress and run identity

A batch can have multiple steps, chunked reads/writes, and saved checkpoints. Spring Batch provides a Job/Step model and JobRepository to store execution metadata. See [The Domain Language of Batch, 5.2 branch](https://docs.spring.io/spring-batch/reference/5.2/domain.html).

Distinguish:

- Kubernetes Job manages a finite workload.
- Spring Batch Job models the batch workflow inside the application.
- A scheduler or CronJob can be the component that launches the Spring Batch Job.

All three concepts can combine; choosing one does not require discarding the other two.

When needing to rerun the same data period, JobInstance identity and parameters must match restart intent. Generating a brand-new identifier for every retry can cause the system to start over instead of resuming prior state.

### 10.3. Workflows for long-running processes with multiple wait stages

If a process spans multiple days, waits for signals, calls multiple services, and includes compensation branches, evaluate a workflow engine that persists state/history appropriately.

A leader holding a state machine in RAM does not guarantee the process resumes cleanly after Pod replacement. An event listener also does not inherently maintain sufficient history to explain the entire process.

Even when choosing a workflow, every step with side effects still needs retry and deduplication policies. "Compensation" must be an explicitly designed business action; it does not automatically undo external side effects.

## 11. Evaluating Throughput and Recovery Time

### 11.1. Do not confuse replica count with execution slot count

Suppose work arrives at an average of 100 items/second and each item occupies one processing slot for 50 ms. If the leader processes items sequentially one by one, theoretical throughput is only around:

~~~text
1 / 0.05 seconds = 20 items/second
~~~

Adding five followers does not turn that sequential stream into 120 items/second.

If there are eight independent execution slots, the theoretical ceiling under simplified assumptions is:

~~~text
8 / 0.05 seconds = 160 items/second
~~~

This is an illustrative calculation, excluding shared I/O, databases, rate limits, waits, retries, and peak load. It demonstrates why you must measure actual execution paths, not just Pod counts.

A leader can still fit if the strictly single-threaded portion is only pulling from the source, and items are then fanned out to workers. You must prove the coordinator is fast enough and item dispatch suffers neither loss nor duplicate creation outside the contract.

### 11.2. Completing takeover does not mean the backlog has recovered

Separate the timeline:

~~~text
Pause new work
    → detect condition
    → new owner/worker takes over
    → restore checkpoint or reclaim items
    → first unit of work resumes
    → drain accumulated backlog
~~~

Each mechanism has different milestones. Never use a "new leader" log line as proof that the entire business workload has recovered.

Simplified example: the source keeps producing 100 items/second during a 30-second disruption, so the backlog grows by 3,000 items. When the system recovers with capacity of 160 items/second while the source still adds 100 items/second, net backlog-draining capacity is only 60 items/second. Theoretical time to drain the backlog is 50 seconds after processing resumes.

Therefore, architectural criteria should include both takeover time and item age or completion latency.

### 11.3. Identify dependency points when coordination is unreachable

| Coordination point | What to check during disruption |
| --- | --- |
| Kubernetes API | Ability to retain/acquire leadership per implementation; permissions and candidate states |
| Database | Work-claiming transactions, heartbeats, result commits, and running items |
| Broker | Delivery, ack/confirm, redelivery after reconnect, and backlog |
| Persistent scheduler | New schedules, running jobs, failed-node detection, and recovery |
| Target system | Ambiguous request outcomes, idempotency, and reconciliation |

With leader election, behavior when losing API access depends on implementation and configuration; do not apply a Lease rule blindly to the traditional ConfigMap mechanism. With queues or databases, also examine under what conditions workers already holding work continue or stop.

If the Kubernetes control plane temporarily cannot create new Jobs, an already-running Pod can still keep processing if its dependencies remain healthy. Separate the ability to initiate/coordinate new work from the ability to execute existing work.

## 12. Decisions Across Three Realistic Scenarios

### 12.1. Scanning a source limited to one active session

**Requirement:** A file source permits only one scanning session. Frequent checks, multiple standby replicas, and ability to recover files after failure are needed.

**Well-founded approach:** Leader election for the scanner role; shared cursor or safe rescan mechanism; files turned into items with unique business keys. File processing can run across multiple workers.

**What must be proved:** After a pause or leader switch, files are not skipped; retries create no duplicate results; the old leader stops dispatching work per contract.

**Revisit condition:** The external source supports partitioning or multiple independent sessions. At that point a global leader may no longer be needed.

### 12.2. Reconciling many independent orders already in a database

**Requirement:** Each order has a record to process; per-item status visibility and scaling throughput across multiple workers are required. No broker currently exists in the system.

**Well-founded approach:** Atomic work claiming in the database with version/lease, per-item retries, and side-effect protection. Do not restrict processing to a single system-wide leader.

**What must be proved:** Two workers cannot illegally complete the same claim; expired items are reclaimed; old workers cannot corrupt new results; backlog clears within target.

**Revisit condition:** Polling load grows too large, event fan-out or multiple consumers are needed, or the database becomes a bottleneck. At that point evaluate a queue and a reliable event-publishing strategy.

### 12.3. Periodic report requiring reruns and multiple steps

**Requirement:** A nightly report has a specific data period, supports catch-up runs, and can resume from saved progress.

**Well-founded approach:** CronJob or scheduler initiates runs; batch application manages steps and checkpoints. The data period participates in the business run identifier.

**What must be proved:** Retries and backfills target the right period; results are not published twice outside policy; restarts reuse valid state.

**Revisit condition:** Schedules become highly dynamic, misfires get complex, or long cross-service signal waits appear. Evaluate a stateful scheduler/workflow instead of continually adding conditions into a leader loop.

## 13. Verifiable Architecture Decision Template

The example below is a **proposal for the per-order reconciliation scenario**, not a decision applicable to every task in the module.

~~~text
ADR: Coordinating order reconciliation items

Status:
  Proposed for pilot testing.

Context:
  Items are already stored in the database.
  Many items process independently.
  Per-item history and retries are needed.
  No broker exists in the current environment.

Proposed decision:
  Use atomic work claiming in the database.
  Each claim carries an owner and claim_version.
  Store a unique business key and protect side effects on retry.
  Do not use a global leader to serialize all workers.

Considered options:
  Leader election:
    Fits if a single active coordinator is needed,
    but does not provide per-item state for this requirement.
  Queue:
    Can fit item and backlog models,
    needs further assessment of operational cost and reliable event publishing.
  CronJob:
    Fits launching finite scheduled runs,
    does not replace ownership of individual in-flight items.

Accepted consequences:
  Database must absorb work-claiming and heartbeat load.
  Requires indexes, retention, retries, and stuck-item handling.
  Version in the task table does not automatically protect external APIs.

Required evidence:
  Test multiple concurrent workers.
  Test lease expiration followed by old worker resuming.
  Test side effect succeeding while status update is lost.
  Measure throughput, backlog age, and item reclaim time.

Revisit conditions:
  Load or consumption pattern exceeds measured capacity.
  Multi-cluster coordination becomes required.
  Multi-step processes with long waits emerge.
~~~

A sufficiently useful ADR must include conditions for changing the decision. Do not use a vague composite score to mask untested deduplication or recovery boundaries.

If the requirement "produce no extra external side effects" lacks a supporting mechanism, that is an unresolved gap in the design. Do not mark it satisfied merely because the chosen technology contains the word "distributed" or "HA".

## 14. Permissions, Configuration, and Health in Spring Cloud Kubernetes

### 14.1. Add only capabilities required for the decision

| Module capability | Possible role | Does not automatically provide |
| --- | --- | --- |
| DiscoveryClient | Locate service instances | Ownership of a work item |
| Spring Cloud LoadBalancer | Choose where to send a request | Deduplicating side effects of retries |
| ConfigMap/Secret | Provide configuration and credentials | Task history or business work queue |
| Configuration Watcher | Detect/notify config updates per design | Coordinating all background tasks in the app |
| Health/probe | Observe readiness and liveness conditions | Certifying all work completed uniquely |
| Leader election | Select an active role | Checkpoints, backlog, and target fencing |

Do not use a ConfigMap as a makeshift queue merely because you already have ConfigMap update permissions. The Kubernetes API serves resource state and coordination; work claiming, retries, and result storage still must be designed.

### 14.2. Coordination permissions and scope

With leader election, identify the exact lock type and operations the client actually needs in the selected namespace. Lease-based and ConfigMap-based mechanisms use different API groups; do not grant broad permissions and assume everything is right.

For a CronJob that does not call the Kubernetes API from inside the app, the container may not need a ServiceAccount token. For queues or databases, work-source access is governed by the broker/database; do not grant Kubernetes permissions to workers unnecessarily.

Do not share one leader lock across unrelated tasks just to reduce resource count. Conversely, if the same task accidentally uses two lock names or two namespaces, it can form two independent coordination groups.

### 14.3. Coordination configuration is part of rollout

Changing role, lock name, namespace, lease duration, queue name, or claiming strategy can alter the work-owning group.

During rollout, determine:

- Do old and new replicas still share the same coordination protocol?
- Is there a period where two different groups act on the same dataset?
- Does old code understand the new version's schema or tokens?
- Does rolling back the image require restoring config or state?

A ConfigMap refresh does not automatically recreate every client, scheduler, or initiator. Changes affecting lifecycle must use mechanisms supported and verified in that version.

### 14.4. Health must reflect the actual role

Do not use "is currently leader" as general readiness for standby replicas without checking implementation requirements. A follower can be ready to take over even while not actively holding the leader role.

Separate three observation signals:

1. Is the process/Pod capable of running?
2. Is the replica permitted to accept new work in its current role?
3. Is business work completing within target?

A group of Pods all reporting Ready while the backlog grows endlessly is still an operational failure.

## 15. Test Plan Before Accepting the Decision

### 15.1. Test meaningful failure windows

| Lab scenario | What to observe | Passing evidence per design |
| --- | --- | --- |
| Worker dies after claiming, before side effect | Time until item is reclaimed | Item is not stranded indefinitely |
| Old worker pauses past lease then resumes | Version/ownership at write target | Stale updates are rejected within scope |
| External side effect succeeds, DONE or ack not yet written | Retry attempt and outcome at target | No extra side effects outside contract |
| Coordination store lost while worker still runs | Continue/stop behavior and accepting new work | Matches documented policy for implementation |
| Two triggers with the same business key | Constraints/idempotency and outcome | No duplicate results published outside policy |
| Multiple clusters active | Lock scope or ownership partitioning | No two unintended owners |
| One item fails repeatedly | Retry/backoff and terminal state | Does not block other items; clear handling path |
| Image/config changes with work in flight | Protocol compatibility and handover | Transition states are explainable and recoverable |

Do not stop at testing normal Pod deletion. Graceful termination can run cleanup, whereas abrupt process death or ambiguous request outcomes expose different boundaries.

With leader election, counting granted/revoked events aids diagnostics yet does not replace counting business side effects. With queues, ack counts must also correlate with durable contract outcomes.

### 15.2. Log appropriate identifiers

Logs should correlate:

~~~text
work key
    → attempt or execution ID
    → owner/Pod and coordination group
    → claim version or relevant leadership session
    → idempotency key of the side effect
    → result and checkpoint
~~~

Use non-sensitive identifiers or representations suited to your system's data. Per-attempt request IDs must be kept distinct from the work item's business key.

Metrics should show completions, retries, backlog age, reclaim latency, and leader churn if using election. Avoid putting unbounded work keys into metric labels; per-item detail belongs in logs or a state store.

### 15.3. Define acceptance criteria before running

Example criteria to populate with real measurements and contracts:

- Maximum time without accepting new work after an incident?
- Maximum time the oldest READY item is allowed to wait?
- How many times may an item be retried and where does it go past the threshold?
- What outcome does retrying the same business key produce?
- After an old owner resumes, which operations are blocked and where?
- How do operators detect, reconcile, and recover ambiguous outcomes?

If the target does not support a required mechanism, fix the contract or architecture. Do not lower the bar to "only one leader log line appeared" just to pass the test.

## 16. Decision Exercise and Completion Criteria

Choose a real background task or use these three tasks:

1. Scanning a file source that permits only one active session.
2. Processing many independent items already stored in a database.
3. Generating periodic reports requiring reruns.

For each task:

- Write down the unit of work, trigger, ordering scope, and retry policy.
- Choose at least two options to compare.
- State explicitly where state is persisted and where business side effects are protected.
- Describe a failure window that the initial choice does not yet resolve.
- Design a test for that scenario.
- Record the provisional decision, acceptance criteria, and revisit criteria.

You complete the exercise when you can explain why a mechanism fits a specific requirement while stating its exact limitations. Leader election is a sound choice for an active role needing failover; work with schedules, backlogs, per-item state, or checkpoints must be assigned to mechanisms that actually manage those parts. Business side effects still require deduplication and recovery contracts at the right boundaries.
