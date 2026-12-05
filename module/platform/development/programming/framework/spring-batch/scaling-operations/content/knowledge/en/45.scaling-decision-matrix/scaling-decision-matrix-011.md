# Choosing a Spring Batch Scaling Model by Operational Readiness

## 1. Why Must Operational Readiness Be a Selection Criterion?

When scaling Spring Batch for high-volume workloads, teams commonly ask: "Should we use a **multi-threaded step**, **parallel steps**, **partitioning**, or a distributed model?" Yet the solution with the highest throughput in a one-off benchmark is rarely the best fit for daily production operations. Your team must still be able to **observe, stop, recover, deploy, investigate, and reconcile** when an overnight job hits a failure.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, architectural choices must simultaneously satisfy multiple goals: raising data throughput, targeting the true bottleneck, ensuring thread safety, executing retries/restarts safely, and operating within real resource budgets. This lesson—**"Choosing by Operational Readiness"** in the **Scaling Decision Matrix** chapter—lays out a decision framework grounded in system capabilities and on-call operational maturity.

**First principle:** choose the least complex option that **meets the SLA and verified data-safety requirements**. If a query-tuned single-threaded step already finishes within the batch window, there is no reason to deploy a broker and remote workers. If the workload genuinely demands multi-node distribution, infrastructure, monitoring, and incident-response costs must be factored in from the design phase.

### Setting the Stage with an Example

The exact same requirement—"process 30 million transactions nightly within 3 hours"—can lead to different choices:

- **Team A** operates one JVM application, has a strong database, metrics, and job scheduling, yet has no on-call owner for a broker: **local partitioning** may fit if data splits cleanly by key.
- **Team B** already runs Kubernetes, a broker, distributed tracing, per-worker dashboards, and per-partition recovery procedures: **remote partitioning** is viable when one JVM lacks CPU/RAM.
- **Team C** has not verified reader/writer thread safety or duplicate-write protection: they must **fix correctness before adding concurrency**, regardless of how many machines are available.

The difference lies in **proven operational capability**, not merely CPU cores or how many replicas can be spun up.

## 2. Operational Capabilities You Must Evaluate

Operational readiness is not a vague label like "the team has DevOps." Evaluate concrete, verifiable capabilities.

| Capability | Question you must be able to answer | Concrete evidence |
| --- | --- | --- |
| **Job and step observability** | Can you tell which job execution is slow/failing and which step is stuck? | Dashboards for `JobExecution`, `StepExecution`, read/write/rollback counts, and durations |
| **Worker-level tracing** | Can you link a partition/chunk to its thread, pod, instance, and broker message? | Logs carrying `jobExecutionId`, `stepExecutionId`, partition ID, worker ID, and correlation ID |
| **Controlled recovery** | If a worker dies mid-chunk, who restarts it and how much committed? | Stop/restart runbooks, failure drills, reconciliation checklists, and idempotency |
| **Resource protection** | Who bounds threads, DB connections, in-flight queues, and autoscaling? | Pool budgets, max concurrency, backpressure, capacity benchmarks |
| **Deployment and rollback** | Can you upgrade worker versions without breaking an active job? | Drain/stop procedures, compatibility tests, tested rollbacks |
| **Infrastructure ops** | Who owns the broker, Kubernetes, DB, secrets, and networking? | Owners, SLOs, alert routing, access permissions, on-call rotations |
| **Dependency diagnostics** | Can you separate application bugs from DB, broker, or upstream API faults? | DB wait/lock/latency metrics; consumer lag, DLQs; resource/connection metrics |
| **Incident response** | Who gets paged, how fast, and when must work intake stop? | On-call rota, severities, escalation paths, game-day drills |
| **Business correctness** | Can you detect missing or duplicate records after retries or restarts? | Reconciliation, unique keys, idempotency, audit trails, fault tests |

For instance, simply reading per-pod logs is insufficient to declare "ready for remote partitioning." With 200 partitions across 20 pods, operators must pinpoint **which partitions remain unfinished**, know how much each committed, and recover without duplicating data.

Never score capabilities purely on "monitoring is installed." Passing requires evidence from a **fault drill** and a successful end-to-end recovery.

## 3. Minimum Operational Readiness per Model

Each core Spring Batch scaling model carries a different operational burden:

| Model | When worth considering | Minimum conditions for safe operations | Prominent operational costs |
| --- | --- | --- | --- |
| **Single-threaded step** | Sequential job meets SLA, or strict ordering is mandatory | Job/step logs, retry/restart, metadata backups, output reconciliation | Lowest; single execution path easy to observe |
| **Parallel steps** | Multiple independent steps/flows can run concurrently | Per-step tracking, verified inter-flow dependencies, shared resource budgets | Branch coordination, checking completion/failure across flows |
| **Multi-threaded step** | Items are independent; reader/processor/writer are thread-safe | Multi-threaded state/checkpoint tests, executor and DB pool monitoring | Thread races, ordering drift, harder to isolate failing item/chunk |
| **Local partitioning** | Data splits by range/key/file; one JVM still has enough resources | Stable partition keys, isolated `StepExecution`s, per-partition restart plans, skew metrics | Partition skew, DB contention, higher step-state volume |
| **Remote partitioning** | Local partitioning hits single-host limits or multi-node distribution is needed | Manager/worker observability, broker/RPC, worker lifecycle management, correlation IDs, retry/restart, version compatibility | Network/broker ops, multi-instance deploys, orphan workers, autoscaling |
| **Remote chunking** | Fast central reader, expensive processor/writer needing dynamic chunk distribution | Reliable messaging, backpressure, correlation, ACK/retry/DLQ, idempotent writer | Replay guarantees, in-flight message management, manager bottleneck |
| **Remote step execution** *(version-dependent)* | Need to place an entire step in another environment/host | Request/reply tracking, version compatibility, worker discovery, metadata, and failure recovery | Remote step orchestration and inter-process communication |

**These descriptions are not a fixed priority ranking:** a multi-threaded step using a non-thread-safe reader can be riskier than local partitioning with isolated `@StepScope` readers per partition. Choose based on **actual data characteristics and state design**.

In **remote chunking**, Spring Batch uses a manager to read and dispatch chunks to workers; the manager can bottleneck if read cost is high. In **partitioning**, the manager creates partitioned `StepExecution`s and workers execute those units of work. That model shines when data ranges split cleanly. Both require verifying replay behavior and non-transactional side effects rather than relying on `COMPLETED` status alone.

### A Responsibility Flowchart

```mermaid
flowchart TD
    A["SLA, data, RPO/RTO, resources"] --> B{"Optimized single JVM meets SLA?"}
    B -->|Yes| C["Single-threaded / Parallel steps fit"]
    B -->|No| D{"Data splittable into independent slices?"}
    D -->|Yes| E{"Team can operate multiple nodes?"}
    E -->|No| F["Local partitioning"]
    E -->|Yes| G["Remote partitioning after recovery tests"]
    D -->|No| H{"Central reader, expensive process/write?"}
    H -->|Yes| I{"Broker, backpressure, and idempotency ready?"}
    I -->|Yes| J["Evaluate remote chunking"]
    I -->|No| K["Harden foundation or change splitting approach"]
    H -->|No| L["Re-measure bottlenecks, optimize reader/DB/algorithm"]
```

This diagram guides initial exploration and does not replace the mandatory gate checks below. **Parallel steps** help only when steps are genuinely independent; never run data-dependent steps concurrently.

## 4. Operational Maturity Tiers

Four tiers can structure design discussions. This is a **lesson-proposed reference scale**, not an official Spring Batch classification.

| Tier | Actual capability | Models to explore first | Criteria to advance |
| --- | --- | --- | --- |
| **L0 — Basic operations** | Scheduled runs, manual log/status checks; restarts need hands-on intervention | Single-threaded, SQL/chunk tuning, simple parallel steps with clear dependencies | Job/step dashboards, backups, restart drills |
| **L1 — Single-JVM control** | Metrics, structured logs, thread/pool monitoring, alerts, failure/restart tests | Proven-safe multi-threaded step; local partitioning | Per-partition observability, resource budgets, skew/duplicate handling |
| **L2 — Multi-instance ops** | Central logs, correlation IDs, replica/consumer caps, broker/cluster owners, remote runbooks | Remote partitioning when CPU/RAM distribution is needed | Game days for worker/manager loss, rollouts, broker outages, reconciliation |
| **L3 — Verified distributed recovery** | SLOs, tracing, DLQ/redelivery monitoring, capacity-aware autoscaling, tested audit/idempotency | Remote partitioning, remote chunking, large multi-job/cluster scale | Ongoing chaos drills, cost/capacity reviews, schema/version change policies |

Do not require every team to "hit L3 before using distributed processing"; instead, **satisfy 100% of the minimum requirements for your chosen model**. A small team using a managed broker with solid logging and runbooks can safely run remote partitioning once key failure modes are tested.

Upgrading monitoring tools does not automatically raise maturity: verify that an on-call engineer can genuinely **detect, isolate, decide, and recover**.

## 5. Mandatory Gates Before Scoring Options

Never use a weighted score to justify an option that **violates safety prerequisites**. Clear these gates in order:

1. **Correctness:** can reader/writer run concurrently safely? If a chunk reprocesses, will data be lost or duplicated? Are external side effects non-idempotent?
2. **Work splittability:** does the source have stable partition keys, non-overlapping ranges, and independent readers, or is message-based chunking viable? Is global ordering required?
3. **Resource limits:** do the database, broker, downstream APIs, network, and CPU have headroom? Are concurrency, pool sizes, in-flight caps, and retries bounded?
4. **Recoverability:** have you tested crashes mid-transaction/commit, lost workers, and restarts with existing metadata? Who is authorized to stop jobs and run recovery?
5. **Observability and ownership:** do logs/metrics link job, step, partition, worker, and message? Are owners and incident SLAs assigned?
6. **Deployment compatibility:** do manager/worker, `JobRepository` schema, `ExecutionContext`, serializers, and message protocols align; are rolling/rollback procedures tested?

If a critical gate fails, the result is not a "low score"—the option is **excluded from feasible candidates**. For example, a remote chunking candidate with a broker but zero redelivery tracking or external API idempotency must close those gaps before deployment.

Some criteria are hard business invariants, such as "never emit duplicate financial transactions" or "files must preserve exact row ordering." Bake these into reader, writer, partition, and reconciliation design from day one.

## 6. Operational Readiness Selection Matrix

The table below is a **qualitative** matrix showing added operational responsibility, not benchmark results.

Legend:

- **L** — low, relatively straightforward to deploy and operate.
- **M** — medium, requires dedicated testing and dashboards.
- **H** — high, requires solid infrastructure and procedures.
- **VH** — very high, many cross-component failure surfaces.

| Operational aspect | Single-threaded | Parallel steps | Multi-threaded step | Local partition | Remote partition | Remote chunk |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Concurrency and resource management | L | M | H | M | H | H |
| Pinpointing faults to the unit of work | L | M | H | M | H | VH |
| Guaranteeing checkpoints and restarts | M | M | H | M | H | VH |
| Observing DB/pool/lock contention | M | M | H | H | H | H |
| Operating broker and network | L | L | L | L | H | VH |
| Rollouts and worker version compatibility | L | L | L | L | H | H |
| Handling message retries/redelivery/DLQ | L | L | L | L/H* | H* | VH |
| Scaling worker counts across nodes | — | — | — | — | H | H |

*Remote partitioning can use multiple `PartitionHandler`/transport types. Broker-specific concerns depend on the concrete design; local partitioning does not use a broker. "—" means the model itself does not scale across multiple nodes.*

Ratings reflect **typical operational effort**, not throughput. Remote partitioning can beat local partitioning when multi-host CPU is needed; it can also run slower if DB/queue bottlenecks dominate. Benchmarking on realistic workloads remains mandatory.

### Choosing by Typical Scenario

| Scenario | First option to evaluate | Why |
| --- | --- | --- |
| Job finishes ahead of SLA; failures are easy to handle | Keep single-threaded | Avoids expanding failure surface |
| Multiple independent steps | Parallel steps | Low complexity, clean per-step metrics |
| CPU-heavy per-item work, stateless, provable checkpoints | Multi-threaded step or local partitioning | Utilizes one JVM without a broker |
| Dataset splits by key/time range; per-slice restarts needed | Local partitioning | Separate `StepExecution` per partition |
| Local partitioning hits single-node RAM/CPU limits; DB/broker have headroom | Remote partitioning | Distributes load while keeping partition units |
| Fast central reader, expensive processor/writer, need dynamic chunk balance | Remote chunking | Dynamic chunk dispatch; trades off messaging ops |
| DB already saturated with high query lock waits | Do not raise concurrency first | Adding workers can drop throughput |
| Strict/global ordering required | Sequential or redesigned ordered partitions | Concurrency can scramble order |

## 7. Weighted Scoring After Clearing Gates

When multiple options clear all mandatory gates, a scorecard makes the choice transparent. Formula:

\[
\mathrm{Score}(a)=\frac{\sum_{i=1}^{n} w_i\,s_{i,a}}{\sum_{i=1}^{n} w_i}
\]

Where `w_i` is the weight (in %) and `s_{i,a}` is option `a`'s score on criterion `i` from **1 — poor** to **5 — strong**. A higher score means **a better fit for current conditions**, not universal technological superiority.

### Hypothetical Example

A company runs an ID-range import job on a 16-vCPU JVM with a shared database. SLA is 90 minutes, yet single-threaded takes 150 minutes. Operations has metrics/job dashboards, with no broker on-call yet. Tests confirm ID-range partitioning and writer idempotency. Candidates scored:

| Criterion | Weight | Single-threaded | Multi-threaded | Local partition | Remote partition |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fits DB budget | 20 | 5 | 4 | 4 | 2 |
| Safe restarts | 25 | 5 | 2 | 4 | 4 |
| Observability / debugging | 20 | 5 | 4 | 4 | 2 |
| Existing ops readiness | 20 | 5 | 4 | 4 | 2 |
| Headroom to meet SLA | 15 | 2 | 3 | 4 | 5 |
| **Weighted score / 5** | **100** | **4.55** | **3.35** | **4.00** | **2.95** |

**How to read it:** Single-threaded scores 4.55 yet **fails the SLA gate**, so it is eliminated. Remote partitioning lacks tested broker/worker incident procedures, so it is not ready for deployment either. Between the remaining candidates, **local partitioning** scores 4.00 and moves forward to PoC and benchmarking.

Scores merely illustrate decision structure; project usage requires real measurements, profiling, and failure-test results. Changes in on-call maturity or workload shift the rankings.

Never dismiss a low-scoring row as "minor risk" when it represents a regulatory rule or data loss. Violating non-negotiable constraints remains a **hard gate** that high scores elsewhere cannot offset.

## 8. Resource Budgets Are an Operational Constraint

A safe scaling model controls **actual concurrent work**, not just configured worker counts. Bottlenecks can live in CPU, database, storage, message broker, or partner APIs.

### 8.1. Preliminary DB Connection Ceiling

Let:

- `C_max`: connection limit of a database/endpoint.
- `C_reserve`: reserve for admin, failover, and peaks.
- `C_online`: budget for other services.
- `C_manager`: manager, `JobRepository`, and orchestration services sharing that endpoint.
- `W`: max worker replicas, `P`: max pool size per worker to that endpoint.

Preliminary safety condition:

\[
W \times P + C_{\mathrm{online}} + C_{\mathrm{manager}} + C_{\mathrm{reserve}} \le C_{\mathrm{max}}
\]

For example, a database allows 120 connections; reserve 20 for admin/failover, 55 for online services, and 10 for the manager, leaving **35 connections** for workers. If each pod configures `maximumPoolSize=8`, the connection-based cap is `floor(35/8) = 4` pods, before accounting for CPU, locks, or additional `DataSource`s.

This is only a **slot limit**: multiple pools, concurrent jobs, and other apps sharing the endpoint must be summed together. Even below the connection cap, workers can overwhelm the DB via slow queries, lock contention, or IOPS.

### 8.2. Concurrency Limits Across Layers

```text
Data source -> Manager / Scheduler
                   | max active partitions / in-flight chunks
                   v
               Worker replicas (maxReplicas)
                   | consumerConcurrency / executorSize
                   v
               Connection pools (maxPoolSize)
                   |
                   v
               Database / downstream API (actual capacity)
```

Bound **every layer** and monitor queues and wait latencies. In remote chunking, adding consumers helps only if the manager produces chunks fast enough and downstream handles the writes. In remote partitioning, `gridSize`, partition count, and worker concurrency are distinct knobs.

**Never autoscale solely on queue depth** when queues back up because the database is congested; scaling out can spark retry storms. Pair signals with downstream capacity metrics or benchmark-derived caps. Backpressure and bounded retries slow the system gracefully at saturation.

## 9. Required Observability for the Chosen Model

Never approve a deployment if on-call engineers cannot answer: "Where is work stuck, and since when?"

### 9.1. Common Metric Groups

| Group | Example metrics / questions |
| --- | --- |
| Job outcomes | Succeeded/failed job counts, duration vs. SLA, last run timestamp |
| Step progress | Read/write/filter/skip/commit/rollback counts; throughput over time |
| Concurrency | Active/queued executor threads, active/completed/failed partitions, worker count |
| DB dependencies | Pool active/idle/pending, connection acquire latency, query p95, lock waits, DB CPU/I/O |
| Recoverability | Restart counts, retries, replay backlog size, duplicate/reconciliation discrepancies |
| Distributed ops | Queue age/lag, consumer count, broker ACK/timeout/redelivery/DLQ, worker heartbeats |

No single set of metric names is identical across every Spring Batch, Spring Boot, and Micrometer version. Verify actual emitted metrics and build dashboards and alerts around **what is actually exported**, rather than copying nonexistent Prometheus configs.

### 9.2. Correlation Keys on Every Log Record

```text
timestamp=2026-11-26T02:18:00Z level=ERROR
jobName=nightlySettlement jobExecutionId=171
stepName=settlementWorker:partition05 stepExecutionId=902
workerId=worker-pod-12 messageId=task-48017
event=chunk_failed exception=SQLTransientConnectionException
```

This is an illustrative log format; fields must be populated by application instrumentation. Add thread names for multi-threaded steps, and message/partition IDs plus delivery attempts for remote workers. Never log raw payment payloads, credentials, or sensitive PII.

**Alert thresholds:** base them on SLAs, baselines, and step characteristics. Never treat `LAST_UPDATED` in `JobRepository` as a continuous heartbeat; a step crunching a long chunk may go a while without updating metadata. Detecting dead worker processes requires separate runtime health checks or heartbeats.

## 10. Restart and Consistency: Capabilities That Determine the Model

Scaling options only deliver value when failures recover accurately per business rules.

### Mandatory Questions

1. **Where are checkpoints stored?** `StepExecution`/`ExecutionContext`, file offsets, keyset IDs, or a custom business store? Under partitioning, how do per-partition contexts and `StepExecution`s behave?
2. **How do chunks commit?** Do reader/writer transactions and `JobRepository` share the same transaction boundary? If not, is there a window where outputs commit before metadata updates?
3. **Which side effects could retries repeat?** DB upserts, emails, API calls, published events, file creation? Are idempotency keys and unique constraints in place?
4. **Where can failures originate?** Killed processes, lost broker messages, duplicate messages, network timeouts, DB deadlocks, manager crashes, worker OOMs?
5. **Who triggers restarts?** Using the exact `JobInstance` and identifying parameters? Could an old worker still be writing the same data slice?
6. **How is completion proven?** Reconciling outputs against expected counts, hashes, totals, business checks, and audit records.

In a **multi-threaded step**, shared readers and `ExecutionContext` may not checkpoint in strict order; verify against your concrete implementation. In **partitioning**, each `StepExecution` isolates state for partial restarts, provided data slices stay stable. In **remote chunking**, handle redeliveries/timeouts and keep writers idempotent; end-to-end "exactly-once" never emerges automatically from a broker or framework.

### Minimum Failure Drills

| Scenario | What must be proven |
| --- | --- |
| Worker dies right before commit | Uncommitted slice reprocesses safely |
| Worker dies after calling external non-TX API | Side effects never duplicate beyond business rules |
| Brief DB/broker disconnect | Bounded retries with backoff; no load amplification |
| Manager restarts while partitions run | No two workers write the same data slice unintentionally |
| Heavily skewed partition | Progress is tracked without stalling peer partitions indefinitely |
| Deploying a new release mid-job | Drain/stop policy and metadata/message compatibility work |
| Retries exhausted / messages in DLQ | Replay, triage, and audit procedures are verified |

Until critical drills pass, keep a simpler model or mature recovery capabilities before going live.

## 11. Deployment, Rollback, and Access-Control Readiness

Choosing a distributed model means adopting **a suite of operational changes**:

- **Version compatibility:** manager and workers must agree on partition keys, message payloads, serializers, and `ExecutionContext`. Major Spring Batch upgrades can impact historical metadata and restarts; review version-specific migration guides.
- **Controlled drain/stop:** stop dispatching new work, wait for in-flight chunks/partitions to finish or reach a recoverable state, then deploy workers/managers in sequence.
- **Rollback:** rolling back binaries without compatible schema/metadata handling can prevent older code from reading newer data; maintain tested backup and restore plans.
- **Access controls:** operators can inspect logs/status, stop jobs, and adjust worker caps; direct metadata edits or queue purges must be tightly restricted. Direct SQL updates to `BATCH_*` tables to "unblock" restarts are discouraged.
- **Ownership:** who manages autoscalers, DB pools, broker DLQs, dashboards, and on-call? Cross-team interfaces need explicit escalation paths.

**Often-overlooked operational costs** include production-like staging brokers/DBs, periodic chaos tests, runbooks, log retention, on-call load, data-recovery capability, and operator training. Evaluate total cost of ownership, not just worker compute bills.

## 12. Process for Selecting and Rolling Out to Production

Take candidates through six structured steps with concrete deliverables at each step.

### Step 1 — Measure Baseline and Pinpoint Bottlenecks

Run the current job on representative data; capture wall time, records/s, JVM CPU, GC, SQL latencies, DB pool waits, locks, storage I/O, and errors. Break down read/process/write time, wait time, and commit overhead. Never choose partitioning when the real problem is an N+1 query or an exhausted DB pool.

### Step 2 — Document Hard Requirements

Capture SLA/tolerated drift, RPO/RTO on failure, consistency needs, DB/API limits, ordering rules, growth projections, audit requirements, and batch windows. Clarify whether the job supports stop, retry, skip, and restart.

### Step 3 — Assess Operational Readiness

Gather concrete proof for dashboards, logs, telemetry, owners, restart drills, broker/DB operations, and compatibility/rollbacks. Treat missing capabilities as owned engineering work items rather than stamping "risk accepted" and scaling to production anyway.

### Step 4 — Build a Focused Proof of Concept

Pick 1–2 candidates that pass gates with crisp data independence. Test bounded concurrency levels on the same dataset and business criteria. For partitioning, include a partition noticeably larger than peer slices.

### Step 5 — Benchmark and Run Failure Drills

Measure throughput, p95/p99 latency, resource cost, retries/rollbacks, DB headroom, and impact on co-located services. Deliberately kill a worker and sever downstream connectivity, then recover; compare outputs, verify error detection, and measure recovery duration.

### Step 6 — Roll Out Incrementally

Start with conservative worker/pool/backpressure limits and expand only as metrics confirm stability. Wire alerts and on-call rotations, keeping rollback paths to lower concurrency or pause intake ready. After any incident, update the readiness matrix from lessons learned.

### Production Acceptance Gate

Promote a choice to production only when:

- It meets SLA under representative data and downstream load.
- It never exhausts DB/API/middleware resources or degrades online apps past their SLAs.
- Dashboards, alerts, correlated logs, and explicit owners are active.
- Stop/restart, worker kills, and duplicate/redelivery cases have been tested.
- Deployment, recovery, and rollback plans are verified.
- Output correctness is checked by business reconciliation, not solely `BatchStatus.COMPLETED`.

## 13. Three Decision Scenarios

### Scenario A — Single-JVM Ops Team, I/O-Heavy Job

A job reads 8 million rows from a source DB and writes to a target DB in 2 hours 20 minutes against a 3-hour SLA. The database nearly maxes out connections at peak hours; the team has basic logs and restarts, with no queue or broker.

**Choice:** stay single-threaded and optimize JDBC batching, SQL, indexing, and chunk size first. Remote worker speedups are unnecessary to hit the SLA while the DB is nearly saturated.

**When to re-evaluate:** job duration consistently breaches SLA, volume grows, SQL is already tuned, and benchmarks prove downstream headroom—then pilot local partitioning on a cleanly splittable dataset.

### Scenario B — Stable Partition Key and Strong Step Observability

A fee-calculation job slices by `accountId` ranges and runs 6 hours on a 16-CPU JVM against a 2-hour SLA. The database has headroom, 8–16 indexed ranges execute independently, and the team already runs `StepExecution` dashboards, rollback alerts, and restart runbooks.

**Choice:** pilot **local partitioning** at 4, 6, and 8 concurrent partitions, measuring speedup and skew. Size pools within the DB budget, keep readers/writers appropriately step-scoped, and test killing a partition mid-run.

**When to upgrade to remote:** local hits single-host CPU/RAM limits, workload genuinely keeps scaling with cores, and the team has multi-node worker monitoring and on-call readiness.

### Scenario C — Media Processing via External Service, Slow Messages

The manager reads a file list rapidly; each item calls a slow image/video conversion service. The team already runs a broker with consumer metrics, retry/DLQ, backpressure, and idempotency keys. One JVM is bottlenecked by external service throughput/CPU.

**Choice to evaluate:** **remote chunking**, because processing outweighs reading and dynamic chunking helps. Pin external API quotas, protect outputs on message redelivery, and verify the manager does not bottleneck.

**Do not overlook:** if the API enforces a strict rate limit, scaling from 5 to 30 consumers can trigger sharp `429`/retry spikes. Anchor concurrency to downstream capacity and regulate actual in-flight work.

## 14. Anti-Patterns: Choosing by Tech Instead of Operational Readiness

| Anti-pattern | Risk | Replace with |
| --- | --- | --- |
| "We have Kubernetes, so let's use remote partitioning" | A cluster does not supply checkpoints or recovery automatically | Distribute only when one JVM is insufficient and worker recovery is proven |
| "Scale workers until CPU hits 100%" | DB, I/O, or APIs can saturate long before CPU | End-to-end benchmarks and downstream budgets |
| "The broker guarantees exactly-once" | Duplicates/redeliveries and non-TX side effects still happen | Idempotency, ACK/retry design, and reconciliation |
| "The reader is thread-safe because it's `@StepScope`" | Proper scoping does not substitute for auditing shared state | Test concurrency, state, and checkpoints under the real topology |
| "`COMPLETED` means output is guaranteed right" | Missing or duplicate records may leave batch status green | Business reconciliation |
| "Highest total score wins automatically" | A safety or SLA hard gate may still be unmet | Eliminate non-compliant options before scoring |
| "Scaling out eliminates data skew" | One huge partition or hot key still stalls the whole job | Partition design, skew handling, and distribution profiling |
| "Restarting fixes everything" | Stale workers still running; checkpoints miss side effects | Worker isolation runbooks, idempotency, and restart drills |
| "Having a dashboard means we're production-ready" | No on-call owner or authority to intervene quickly | Game days and real escalation paths |

## 15. Decision Record Template for Architecture Reviews

When locking in a decision, capture a concise reviewable record and update it after operational reviews:

| Field | What to fill in |
| --- | --- |
| Job and workload | Job name, input size, data distribution, growth rate |
| SLO/SLA | Completion deadline, RPO/RTO requirements, acceptable disruption |
| Baseline | Throughput, duration, bottleneck, DB CPU/I/O/lock/pool metrics |
| Hard gates | Idempotency, ordering, checkpoints, data splittability, downstream capacity |
| Candidates | Single-threaded, multi-threaded, parallel steps, local/remote partition, remote chunk |
| Readiness evidence | Log correlation, dashboards, broker/DB owners, restart drills, rollout/rollback |
| Resource budget | Max workers/threads/pools/in-flight; DB/API headroom |
| Test results | Duration, throughput, p95/p99, rollbacks/retries, failure recovery, reconciliation |
| Decision and bounds | Chosen model, initial settings, rationale, concurrency caps |
| Re-evaluation triggers | Volume growth, DB shifts, on-call team changes, new SLA, recurring incidents |
| Owner and review date | Operational owner and next benchmark cadence |

Example of a crisp decision statement: "Adopt **local partitioning with 6 concurrent tasks** because benchmarks on 12 million records finished inside SLA with low DB pool pending, killing a partition restarted cleanly, and on-call has `StepExecution` dashboards. Defer remote partitioning until broker maintenance ownership and multi-version rollout procedures are established."

This beats "pick partitioning because it scales well" by citing **evidence, guardrails, and ownership**.

## 16. Self-Assessment Exercises

### Exercise 1 — Ready to Scale Now?

A job typically takes 75 minutes against a 60-minute SLA. The team wants to scale from 4 to 20 workers. The DB sits at 95% CPU and p95 connection acquisition is climbing; rollbacks and lock waits haven't been measured yet.

**Suggested answer:** not ready to add workers. Next steps are diagnosing high DB CPU, reviewing SQL plans, heavy queries, locks/I/O, and improving throughput at current concurrency. Establish a capacity budget and stepped benchmarks. Adding workers could worsen DB congestion and lengthen the job.

### Exercise 2 — Two Options Both Meet SLA

A job splits into 10 partitions. Local partitioning with 6 threads finishes in 45 minutes; remote partitioning across 12 pods finishes in 40 minutes. SLA is 60 minutes; the team has JVM/DB on-call, while the broker has no owner yet.

**Suggested answer:** local partitioning is the sounder choice provided restarts are tested and headroom is verified. Shaving 5 minutes does not justify taking on unowned broker operations and incident risk. If volume later pushes local past SLA, establish broker ops first and revisit remote at the next review.

### Exercise 3 — Failure When One Worker Crashes

In remote chunking, a worker calls a payment API successfully then dies before the manager gets the reply. The broker redelivers the message and a new worker calls the API again. Does the framework automatically guarantee the payment executes only once?

**Suggested answer:** you cannot rely on Spring Batch or the broker alone to guarantee exactly-once external side effects outside transactions. You need business-transaction idempotency keys, checks for existing outcomes, proper retry/ACK handling, and reconciliation. Only go live once this failure scenario is tested and proven.

## 17. Pre-Signoff Checklist

- [ ] Measured baseline on representative data and isolated bottlenecks.
- [ ] Defined SLA/RPO/RTO, ordering, audit, and business constraints.
- [ ] All shortlisted candidates cleared correctness hard gates.
- [ ] Budgeted connections, pools, CPU, I/O, APIs, and downstream headroom.
- [ ] Dashboards cover job, step, partition, worker, and broker per chosen model.
- [ ] Log correlation traces failures within a single execution end-to-end.
- [ ] Tested retries/restarts across crashes before/after commit, timeouts, and redeliveries.
- [ ] Idempotency and reconciliation exist, especially for external side effects.
- [ ] Tested partition skew, thread safety, and transaction boundaries where relevant.
- [ ] On-call rotation, runbooks, access permissions, rollback, and version compatibility plans are ready.
- [ ] Benchmarks prove SLA compliance without degrading co-located DB services.
- [ ] Decision recorded with owner and re-evaluation triggers.

## References

- [Spring Batch Reference — Scaling and Parallel Processing (6.0)](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): multi-threaded steps, parallel steps, remote chunking, partitioning, and remote step execution.
- [Spring Batch Reference — Scaling and Parallel Processing (5.2)](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): model selection, partitioning, and version-specific notes.
- [Spring Batch Reference — Frequently Asked Questions](https://docs.spring.io/spring-batch/reference/6.0/faq.html): cautions on concurrency and thread-safe reader guidance.
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring.html): transaction boundaries, `JobRepository`, and impact on restarts/idempotency.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html): `JobExecution`, `StepExecution`, and `ExecutionContext`.

**Closing message:** choosing a scaling model means choosing both a **processing mechanism** and **how you will operate it when that mechanism fails**. A sound architecture for high-volume Spring Batch achieves required throughput, keeps data accurate across retries/restarts, stays within infrastructure budgets, and empowers on-call teams to detect, mitigate, and recover within agreed windows. Whenever those conditions shift, update the decision matrix with fresh measurements and real drills.
