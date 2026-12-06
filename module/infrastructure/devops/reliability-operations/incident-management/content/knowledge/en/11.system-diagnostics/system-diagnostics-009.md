# Inspect Resource Limits, Queues, and Bottlenecks

## Learning Objectives

After this lesson, learners will be able to:

- Explain the relationships among **inbound load**, **processing capacity**, **utilization**, **saturation**, **useful throughput**, **queue depth/age**, and **user-journey completion time**.
- Distinguish a highly utilized resource from **the bottleneck limiting throughput**; locate the step where arrivals exceed service capacity or work is held longest.
- Systematically inspect limits across **CPU, memory, I/O, network, file descriptors, connection/thread pools, databases, queues/brokers, worker concurrency, and autoscaling** without degrading production further.
- Use metrics, logs, traces, and business metrics to build testable hypotheses; properly interpret signals like **CPU throttling, OOM/restarts, lock waits, pool acquire, consumer lag, queue age, retries/requeues, and DLQ**.
- Select mitigations by impact and risk under **Incident Command**, control capacity scaling, throttle load, and verify recovery once backlogs drain safely.
- Turn resource-limit evidence into improvements in **runbooks, alerts, capacity planning, blameless postmortems, and game days**.

## 1. A Slow System Is Not Necessarily Short on CPU

When users report delayed orders, invoices, or notifications, the usual reflex is opening the CPU dashboard, seeing 90%, and scaling pods. Yet high CPU utilization **does not prove CPU is the bottleneck**, and low CPU **does not prove the system has sufficient capacity**.

For instance, a worker at 30% CPU may process only 50 jobs/minute because every thread is waiting for a database connection. Conversely, a PDF-compression worker at 95% CPU completing 500 jobs/minute when only 200 jobs/minute arrive may still meet demand smoothly. Accurate diagnostics connects **resources**, **work queues**, and **user impact**.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson focuses on the system-diagnostics phase of the lifecycle: detecting impact, classifying severity, organizing Incident Command, investigating, mitigating, verifying recovery, and updating stakeholders. Technical charts are **evidence for decisions**, never a substitute for business success criteria.

> **Principle:** Start from what users cannot complete, trace queues and wait points step by step, and verify which limit actually depresses **useful completed throughput**. Never scale capacity or replay work solely because a queue looks long.

### 1.1. Distinguish Key Terms

| Term | Operational Meaning | Question to Ask |
| --- | --- | --- |
| **Offered load / arrival rate** | Rate at which new work enters the system | How many new **logical operations** arrive per minute? |
| **Service capacity** | Sustainable processing rate under defined conditions | At current load/job mix, what is the maximum completion rate? |
| **Useful throughput** | Work **successfully completed** per unit time | How many orders/invoices reach a valid final state? |
| **Utilization** | Fraction of resource capacity currently in use | How many CPU cores or pool connections are actively used? |
| **Saturation** | Pressure at or beyond limits, often shown as waits/rejections/throttling | Are there queue waits, throttles, rejections, OOMs, or lock waits? |
| **Queue depth** | Number of queued work units per queue definition | Does it include in-flight, retries, scheduled, or DLQ? |
| **Queue age** | How long work has waited; may track the oldest item | How long has the oldest waiting user been delayed? |
| **Concurrency / in-flight** | Units of work currently held unfinished simultaneously | Are they executing or waiting on I/O/locks/pools? |
| **Bottleneck** | The stage limiting throughput/latency along the path under review | If that stage improved, would business outcomes improve? |
| **Backpressure** | Signal or mechanism causing upstream to slow down when downstream falls behind | Are requests rejected, rate-limited, or queues bounded? |

A **configured limit** does not equal an **active bottleneck**. An HPA setting of `maxReplicas=8` becomes a capacity issue only when the workload demands more than eight instances and no other stage is already capping throughput.

### 1.2. Distinguish Symptoms from Mechanisms

| Observation | Possible Symptom Role | What to Verify |
| --- | --- | --- |
| Users wait 8 minutes for invoices | Business impact | Did jobs enter the queue, get picked up, finish, or error? |
| Queue backlog = 2,000 | Work accumulating | Enqueue faster than completion, consumer drop, or metric counting retries? |
| High CPU throttled periods | CPU capped by quota during measurement intervals | Does impact on service time/throughput match timeline? |
| Database connections at max | Pool/DB limit reached | Running queries, or connections held idle without doing useful work? |
| Consumer lag rising | Consumer offset falling behind producer | Stuck partition, slow processing, rebalance, or timestamp lag? |
| 503/rejections rising | Protective mechanism or resource exhaustion | Is this the trigger or a fail-fast reaction after downstream slowed? |

A metric can be a *symptom of stage A* while simultaneously serving as the *direct cause slowing stage B*. Always specify **which outcome is being explained**.

## 2. Workflow and Queueing Models

### 2.1. Map the True Path of a Logical Operation

Before diagnosing, visualize every stage capable of holding work:

```mermaid
flowchart LR
    U[User requests invoice] --> A[Billing API]
    A --> B[(Job store / outbox)]
    B --> Q[[Invoice jobs queue]]
    Q --> W[Invoice worker]
    W --> R[PDF renderer]
    R --> S[(Object storage)]
    W --> D[(Invoice status DB)]
    D --> N[Completion notification]
    N --> U
```

The API may return `202 Accepted` once the job is persisted; **business success** occurs only when a valid PDF is rendered, stored, status-recorded, and available to the user as requested. If the queue is where delays happen, the HTTP API can stay completely green while business completion time breaches limits.

At each edge, track:

- Arrival rate, successful completion rate, and error rate.
- Waiting items and actively processing items (in-flight).
- Wait time, execution time, and end-to-end completion time.
- Retries, requeues, DLQ, and ack policies.
- Cohort info (version, region, task type) and a join key for logical operations.

### 2.2. Backlogs Grow When Arrivals Exceed Departures

For a queue where each job is counted **once** without special requeue paths, over a time interval:

```text
backlog_end ≈ backlog_start
              + logical_jobs_arrived
              - logical_jobs_completed
              - logical_jobs_removed_by_other_terminal_paths
```

If 400 new jobs arrive per minute while only 250 complete, backlog tends to grow roughly **150 jobs/min**, or around **1,500 jobs** after 10 minutes, assuming metrics share scope and units. With at-least-once brokers, `messages_published` metrics may count retries/requeues, and acks do not necessarily mean business success. **Never subtract two arbitrary counters and call it backlog.**

For example, a job is read by a consumer, fails, requeues, and is read again. The broker records two deliveries while the business still has **one** uncompleted logical job. For effective diagnostics, separate:

1. **New jobs** — new business work.
2. **Attempts/deliveries** — total processing tries.
3. **Successes** — jobs reaching valid final state, counted once.
4. **Failures and terminal dispositions** — rejections, intentional cancellations, DLQ.
5. **Ready/in-flight/scheduled/retry/DLQ** — distinct backlog buckets per broker/app.

### 2.3. Queue Depth and Queue Age Answer Different Questions

High queue depth can be a **short burst** that workers drain quickly; it need not breach targets if job age stays low. Conversely, a queue with only dozens of items can hold a job blocked for hours due to **head-of-line blocking** or an unassigned partition.

Measure:

| Metric | Question | Trap |
| --- | --- | --- |
| Ready jobs | How much work is waiting to be picked up? | Excludes in-flight in many brokers |
| Oldest ready job age | Has any job waited too long? | Looks artificially low once old items move to in-flight/DLQ |
| End-to-end completion time | How long does the user wait from request to final state? | Must include queue wait, retries, and post-worker steps |
| Active consumers / assigned partitions | Are workers actually receiving work? | Many pods do not guarantee many active consumers |
| Enqueue rate vs. successful completion rate | Is the queue growing or draining? | Retries or delayed messages skew ratios |
| DLQ and retry backlog | Is work shifting into failure paths? | Ready queue shrinking because items moved to DLQ is not recovery |

### 2.4. Little's Law: When Does It Apply?

In a steady-state system with consistent flow and residence-time boundaries, **Little's Law** relates average work in the system (`L`), average arrival/throughput rate (`λ`), and average time in the system (`W`):

```text
L = λ × W

Steady-state example:
  10 jobs/sec × 3 sec in system ≈ 30 jobs on average
```

If queues are growing continuously, the system is **not in steady state**; do not use the formula to forecast instantaneous backlog or wait times. Boundaries must also match: time from HTTP request to final business state differs from broker residence time.

A critical property is that as utilization nears limits, **wait times can climb nonlinearly** due to processing variance, burstiness, resource contention, and scheduling. Never assume a 10% load bump yields only a 10% latency increase.

## 3. Resource-Limit Categories and Signals to Inspect

### 3.1. CPU: Utilization, Throttling, and Processing Time

A pod using high CPU can be completely normal for compression or rendering. To verify whether CPU is limiting throughput, inspect together:

- CPU usage in **cores** per pod/container compared against **requests/limits** in Kubernetes.
- **CFS throttled periods** or equivalent metrics per cgroup/runtime version.
- Job processing duration, run queues, latency, and successful jobs/sec.
- Current pod/replica count, HPA targets, max replicas, resource requests, and version history.
- Actual node CPU and scheduling capacity; clicking "scale replicas" creates zero capacity if the cluster has no room.

A container with average CPU below its `limit` can still suffer throttling during short bursts; 5-minute averages hide peaks. Conversely, a high CFS throttled-period ratio **does not directly equal** the percentage of CPU time lost or throughput lost. Correlate against workload, processing time, and throughput.

### 3.2. Memory, GC, and OOM

Signals:

- Working set/RSS relative to memory limits, growth trend, and variation by job size.
- Heap usage, GC pauses, allocation rate, major page faults, and swap pressure if present.
- OOMKilled events, restarts, container exit reasons, readiness transitions.
- Concurrent jobs or oversized buffers/batches, memory retained post-job.

**Low CPU + rising processing time** can indicate GC pauses, memory reclaim, or I/O waits. **High memory** alone does not prove a memory leak: it can be legitimate caching. Inspect trends over time, post-GC baselines, version/job-size correlation, and workload. Never capture massive heap dumps on memory-starved production pods without assessing impact and sensitive data.

### 3.3. I/O and Network

For disk, object storage, and network, measure **latency and queues** rather than throughput alone:

| Resource | Useful Metrics | Why % Utilization Alone Is Insufficient |
| --- | --- | --- |
| Disk | p95/p99 I/O latency, IOPS, queue depth, throttling, errors | Busy disks may still serve fast; or I/O stalls on contention/cloud quotas |
| Object storage | Request duration, 429/5xx, time-to-first-byte, retries | Low bandwidth can still hit request-rate limits |
| Network | RTT, retransmissions/loss, connect/TLS latency, timeouts, bandwidth | Packet loss slows connections while CPU stays low |
| File descriptors | FD usage, `EMFILE`, socket states, connection churn | FD exhaustion blocks new sockets despite idle CPU |
| DNS/TLS | Errors, lookup/connect time, cert expiry, handshake failures | Pre-downstream timeouts differ from server-processing timeouts |

If blaming "network," pinpoint the exact edge and phase (resolve, connect, TLS, read, write), rather than using a ping from an operator's laptop to represent the entire user path.

### 3.4. Databases, Connection Pools, and Locks

A DB can show low CPU while many requests stall because:

- Application-side pools run out of slots; callers wait to **acquire connections**.
- Queries wait on locks; transactions hold locks too long.
- Storage I/O or WAL/log flushes stall.
- Connections hit DB limits, or excessive connections cause context-switching overhead.
- Query plans regress, indexes are missing, hot rows/partitions contend, or replication lag affects reads.

Separate **pool wait before acquiring a connection** from **query execution after acquisition**. Increasing pool size can worsen DB overload if queries are already slow; scaling worker replicas also multiplies total connections (`pods × pool_size_per_pod`) beyond database max connections.

| Observation | Hypothesis to Test |
| --- | --- |
| Pool acquire p95 up, active at pool max | Low pool limit or connections held long; inspect query/transaction durations |
| Active connections low, lock wait high | Certain transactions block others; enlarging pool will not fix locks |
| Query p95 up while pool wait stays flat | Slow queries, DB I/O, locks, or changed query mix |
| Connection errors rise when scaling pods | Total connections likely exceeded DB ceiling |
| Replica lag rising | Read paths may serve stale data; unsafe for strict-consistency reconciliation |

### 3.5. Brokers, Worker Concurrency, and True Parallelism Limits

With message brokers/streams, adding pods does not guarantee more parallel execution. Common limits include:

- **Partition count:** within one consumer group of a partitioned stream, partition count caps how many consumers actively receive data.
- **Prefetch / per-worker concurrency:** prefetch sizes, thread counts, in-flight caps, and per-key ordering.
- **Ack/retry semantics:** repeated failures, requeues, nacks, DLQs, or visibility timeouts causing reprocessing.
- **Message size and duration:** a few huge items can block a partition while aggregate queue depth looks small.
- **Downstream capacity:** adding consumers saturates databases, external APIs, or object storage.

For Kafka-like systems, **consumer lag** typically reflects the gap between committed/processed offsets and latest partition offsets, though exact meaning depends on metrics and commit timing. Dropping lag does not guarantee business state completed if commits occur before side effects. Queue-style brokers expose distinct ready, unacked, delayed, and DLQ counts; never treat them as a single number.

### 3.6. Autoscaling: Does Scaling Actually Create Throughput?

A chart showing "desired replicas increasing" does not prove new workers are **ready and completing work**. Check:

1. **Scale trigger:** is CPU/memory, queue depth/age, or a custom metric driving the autoscaler?
2. **Ceiling:** `maxReplicas`, resource quotas, namespaces, cluster/node capacity.
3. **Ready time:** pod scheduling, image pull, init containers, readiness probes, warmup, connection setup.
4. **Useful concurrency:** partitions, consumer-group assignment, resources per replica.
5. **Downstream headroom:** storage, DB, providers, rate limits.
6. **Feedback behavior:** CPU-based scaling fails to react when workers are **I/O-bound**, while queue-based scaling can overshoot if lag/age metrics lag.

Change HPA limits only when you understand the trigger, true bottleneck, cost impact, and side effects. Autoscaling expands capacity under specific conditions; it is not a cure-all for diagnostic gaps.

## 4. Find Bottlenecks with Evidence, Not the Reddest Chart

### 4.1. Start from User Outcomes and Bound Scope

Ask: "Are orders accepted while invoices fail to appear?"; "Do errors happen only on huge PDFs?"; "All regions or only region A?"; "Where is the business completion SLI and when did it shift?"

Track separately:

- `T0`: when the user journey began degrading.
- `T_detect`: when alerts fired or staff noticed.
- `T_change`: deploy, config, traffic, or dependency changes.
- `T_mitigate` and `T_recover`: when actions took effect and business outcomes recovered.

Never take alert time as T0 when telemetry shows impact started earlier. Classify severity by impact and organizational policy, not an arbitrary 90% CPU threshold.

### 4.2. Locate the Stage Limiting Throughput

A fast method is finding **where work piles up**:

```mermaid
flowchart TD
    A[Business completion SLI drops] --> B[Compare new jobs, successes, queue age]
    B --> C{Arrivals exceed successful completions?}
    C -- No --> D[Check deadlines, final states, measurement bugs, or stuck jobs]
    C -- Yes --> E[Locate queue/consumer building backlog]
    E --> F{Consumers active and processing?}
    F -- No --> G[Readiness, crashes, partition assignment, config]
    F -- Yes --> H[Compare service time, in-flight, and wait time]
    H --> I{Which stage hits a limit?}
    I --> J[CPU/memory/IO/pool/locks/downstream]
    J --> K[Test hypotheses and guardrails]
    K --> L[IC picks safe mitigation]
    L --> M[Measure business success, backlog, and stuck work]
    D --> K
    G --> K
```

**The bottleneck is not always the stage with the highest latency**: a slow step with ample parallelism may not cap system throughput, whereas a concurrency-capped resource builds long queues. Inspect both **time spent in stage** and **useful processing capacity**.

### 4.3. Hypothesis Testing Table

| Hypothesis | Predicted If True | Weakening Evidence |
| --- | --- | --- |
| **H1: producer load surge** | New logical jobs/min rise before queue depth; worker throughput does not scale proportionally | New jobs flat while service time grows |
| **H2: CPU quota limits workers** | Throttled periods/processing time rise, CPU limit low; completion drops with workload | Throttling unchanged; waits are mostly DB pool/I/O |
| **H3: database pool bottleneck** | Pool acquire wait/in-flight at max, DB time or connection hold time long | Pool wait low; renderer CPU dominates critical path |
| **H4: consumer partition limit** | Ready pods grow while active assignments/throughput stay flat | Enough partitions; all consumers busy at max |
| **H5: retry amplification** | Attempts/job climb while new jobs stay flat; downstream load climbs | Attempts/logical job steady; negligible requeues |
| **H6: measurement error** | Only metrics shifted; job states and business completions remain normal | Completion SLI and transaction states both degraded |

Multiple hypotheses can hold at once: a heavier renderer release (trigger), pod CPU caps (bottleneck), HPA ceiling (contributing factor), and backoff-free retries (amplifier). Never stop at "high CPU" as a complete explanation.

## 5. Illustrative PromQL Queries and Dashboards

**Metric names, labels, and dashboards below are hypothetical.** Adapt to your actual instrumentation, metric types, units, and exporter/runtime variants. Never run queries assuming they exist verbatim in production.

### 5.1. Job Creation vs. Successful Completion Rates

```promql
# New business jobs enqueued per minute
60 * sum by (region) (
  rate(invoice_jobs_enqueued_total{
    kind="new_invoice"
  }[5m])
)
```

```promql
# Jobs reaching final successful state per minute
60 * sum by (region) (
  rate(invoice_jobs_completed_total{
    outcome="success"
  }[5m])
)
```

If the `completed` counter can increment **multiple times per job** due to retries or duplicate runs, it does not measure unique completed operations. Likewise, message acks can happen before commits; verify counter semantics before comparing numbers.

### 5.2. Ready Backlog, In-Flight, and Oldest Job Age

```promql
# Ready jobs waiting in queue, assuming gauge
sum by (region) (
  invoice_queue_ready_jobs{queue="invoice-jobs"}
)
```

```promql
# Age of oldest waiting job, assuming gauge in seconds
max by (region) (
  invoice_queue_oldest_age_seconds{queue="invoice-jobs"}
)
```

Read alongside `in_flight`, retry delays, DLQ, and completion SLIs. Brokers often remove in-flight jobs from ready queues, so falling ready counts do not guarantee users are served. If oldest ready age drops to 0 after a consumer claims an old item and stalls, end-to-end business age still climbs.

### 5.3. CPU Usage and Throttled Periods per Pod

```promql
# Average CPU usage in cores per pod
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="billing",
    container="invoice-worker"
  }[5m])
)
```

```promql
# Fraction of CFS periods throttled (when supported by exporter/runtime)
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="billing",
    container="invoice-worker"
  }[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="billing",
      container="invoice-worker"
    }[5m])
  ),
  1e-6
)
```

**Do not interpret throttled-period ratio as "CPU slowed by X%."** Correlate against job processing time, CPU quota, resource requests/limits, and CFS/cgroup config. Some environments omit these metrics or name them differently.

### 5.4. HPA Ceiling and Current Replicas

```promql
# Example if kube-state-metrics exports these metrics
kube_horizontalpodautoscaler_status_current_replicas{
  namespace="billing", horizontalpodautoscaler="invoice-worker"
}
```

```promql
kube_horizontalpodautoscaler_spec_max_replicas{
  namespace="billing", horizontalpodautoscaler="invoice-worker"
}
```

Compare desired/current/available/ready replicas, scheduling failures, and worker throughput. HPA reporting `current = max` does not mean every pod is ready, every pod received partitions, or downstream can tolerate more load.

### 5.5. Worker Processing Time p95

```promql
# Classic histogram; buckets observing job processing duration (seconds)
histogram_quantile(
  0.95,
  sum by (le, region, version) (
    rate(invoice_job_processing_seconds_bucket[5m])
  )
)
```

Worker processing time **excludes queue wait time** if instrumentation wraps only the handler. Add an end-to-end metric **from job creation to final state**, ensuring adequate buckets and sample counts. Never average regional p95s to obtain an overall p95.

### 5.6. Pool Wait and Resource Errors

For DB pools, monitor active/idle/pending gauges and acquire-time histograms if available; for memory, track working set, OOMKills, and restarts; for object storage, watch request errors/throttling and RTT. Never assume metrics like `db_pool_wait_seconds` or `worker_gc_pause` exist without verifying instrumentation.

**Never use correlation IDs or job IDs as Prometheus metric labels**: each job creates a new label value, exploding cardinality. Use bounded labels like queue, region, service, version, `job_type`/`outcome`; trace individual jobs via structured logs, traces, or exemplars where supported.

## 6. Diagnostic Tests and Capacity Changes Must Be Safe

### 6.1. Prefer Zero-Impact Observations First

Illustrative sequence:

| Check | Information Value | Common Risk |
| --- | --- | --- |
| Compare business SLI, enqueue, successful throughput, and queue age on existing dashboards | Confirms impact and backlog location | Metric lag or mismatched definitions |
| Check ready/max replicas, pod restarts, and throttling | Separates capacity shortage, crashes, and limits | Usually low if read-only |
| Sample traces for matching job type and version | Locates renderer/DB/storage holding critical path | Non-representative sampling |
| Filter structured logs by correlation/job ID in short window | Inspects retries, exact errors, and final states | Broad queries can add load or expose data |
| Inspect config diff, worker concurrency, HPA, and quotas | Finds related changes | Read-only, relatively safe |
| Adjust production concurrency/replicas | Can drain backlog | Can saturate downstream, DB, or nodes |
| Replay full DLQ / production load test | Not a minimal check | High risk of duplicate data and severe overload |

Read-only is **not always zero-risk**: full-scanning huge tables or turning on global debug logging can worsen incidents. Bound scope, sample sizes, and permissions.

### 6.2. When to Scale Workers vs. Throttle Load?

**Consider scaling workers** when:

- Backlog and queue age breach targets because completed throughput trails new jobs.
- Existing workers are busy, stable, and bottlenecked on a replica-scalable resource.
- Broker parallelism and downstream headroom exist.
- Cluster quotas allow scheduling, startup is reasonably fast, and metrics track impact.
- Operations are idempotent/data-safe and authorized by runbook/owner.

**Consider throttling load or controlling work** when:

- Downstream is hitting rate limits or DB connection/pool caps; adding workers just piles on requests.
- Retry storms generate most offered load rather than new business operations.
- Heavy job types, schema errors, or poison messages repeatedly stall partitions.
- Unbounded broker queues risk exhausting storage/memory.
- Non-critical work can fail fast or defer to protect critical journeys under clear business policy.

These two paths are not mutually exclusive. In an incident, the IC may **combine** rolling back a CPU-heavy release, bounded scaling, and upstream throttling—recording exact order and timestamps so effects stay intelligible.

### 6.3. Guardrails for Production Changes

Before altering HPA, concurrency, pools, rate limits, circuit breakers, or routing, verify:

- **Owner and authority:** who executes, who approves per severity, who logs the timeline?
- **Blast radius:** one worker/canary/cohort or an entire region?
- **Data and idempotency:** could in-flight jobs rerun or write duplicate results?
- **Downstream headroom:** connection counts, rate limits, storage capacity, DB contention.
- **Signals to watch:** business completion, queue age/depth, errors/DLQ, CPU/memory/pools, throughput.
- **Stop conditions:** e.g., queue age climbs, downstream 5xx rises, OOMs, duplicate jobs appear.
- **Rollback:** can we revert config cleanly, and do in-flight jobs need draining?
- **Communications:** state impact and expected outcomes without promising recovery prior to measuring.

Raising concurrency or pod counts is **never a harmless test** in production. Riskier ideas belong in sandbox/staging or post-incident game days.

## 7. Hypothetical Case Study: Invoice Workers Hit CPU Limits

> **All service names, timestamps, limits, and numbers in this section are hypothetical for analytical practice, not production configuration recommendations.**

### 7.1. Symptoms and Initial Hypotheses

A billing platform processes invoices asynchronously via a queue. Billing API returns HTTP `202` immediately upon intake; the system must render a PDF, store the object, and record `READY` status within the business SLA.

At **09:12**, multiple users report long waits for invoices. HTTP API alerts stay green, yet **on-time job completion** dropped from **99.0% to 73%** starting around **09:04**. Investigators open with three hypotheses:

- **H1 – Legitimate load spike:** new invoice jobs/min jumped sharply.
- **H2 – Worker CPU capped post-rollout:** new renderer version consumes much more CPU, while HPA cannot scale further.
- **H3 – Object storage or database slow:** workers wait mostly on I/O, so adding CPU/replicas won't help.

The team resists blindly adding pods or replaying jobs. The IC assigns one investigator to SLIs and queues, one to resources/HPA, and one to traces/logs and config timeline.

### 7.2. Timeline

| Hypothetical Time | Observed / Hypothetical Facts |
| --- | --- |
| 08:50–09:00 | Baseline: completion SLI near 99%, low queue age |
| 09:01 | Renderer v4.2 rollout takes effect on workers |
| 09:04 | Worker processing duration rises; queue oldest age starts climbing |
| 09:12 | Business alert and user reports arrive; Incident Commander classifies by impact |
| 09:15 | HPA observed at ceiling of 8 replicas; CPU throttled periods climb sharply |
| 09:19 | Traces show longer CPU render step; object storage RTT and DB pool wait near baseline |
| 09:21 | IC decides to roll back renderer to known-safe compatible version |
| 09:23 | Verify downstream headroom; perform bounded worker scale-up to drain backlog per runbook |
| 09:33 | Queue age/backlog falling, though overdue jobs remain |
| 09:50 | After reconciliation, stuck jobs resolved or given owned remediation plans; business SLI stable |

Timestamps use one consistent timezone; real incidents must log event time, ingest lag, change effective time, and sources per finding. Rollback is a **mitigation action**, not automatic proof of a single root cause.

### 7.3. Why Did the Backlog Form?

The numbers below are **hypothetical average rates and snapshots**, not exact transaction-level reconciliation:

| Metric | Baseline 08:50–09:00 | Incident 09:05–09:15 | Post-Mitigation 09:23–09:33 |
| --- | ---: | ---: | ---: |
| New invoice jobs/min | 240 | 245 | 242 |
| Unique jobs completed/min | 245 | 90 | 355 |
| End-of-window backlog (est.) | 80 | 1,630 | 1,430 |
| p95 worker processing time | 1.6 s | 6.0 s | 1.8 s |
| p95 end-to-end invoice ready time | 12 s | 8 min | 3 min |
| CPU throttled periods ratio (8 pods, hypothetical) | 4% | 42% | Dropped sharply post-rollback |
| HPA current / max replicas | 8 / 8 | 8 / 8 | 12 / 12 (controlled adjustment) |
| Object storage request p95 | 90 ms | 95 ms | 92 ms |
| DB pool acquire p95 | 8 ms | 9 ms | 8 ms |

Assuming backlog at 09:05 was roughly **80 jobs** and new/completed jobs are counted without duplicates, from 09:05 to 09:15:

```text
Approximate backlog growth over 10 minutes
= (245 - 90) jobs/min × 10 min
= 1,550 jobs

Ending backlog ≈ 80 + 1,550 = 1,630 jobs
```

Assuming from **09:15 to 09:21** workload stayed near incident levels, backlog grew roughly another **6 × 155 = 930 jobs**, from 1,630 to around **2,560 jobs**. During **09:21–09:23**, rollback took effect while scaled capacity wasn't ready yet; assuming completions temporarily matched arrivals, backlog entering the 09:23 window remained around 2,560. Once mitigation finished, throughput of **355 jobs/min** exceeded **242 new jobs/min**, yielding a net drain of roughly **113 jobs/min**—shrinking by roughly 1,130 jobs over 10 minutes from 2,560 down to **1,430 jobs** as shown, assuming no major secondary flows. Assumptions are stated for consistency checking; this is **not** event-level reconciliation.

**Important:** end-of-window end-to-end p95 can stay high post-mitigation because previously queued jobs are still finishing. Even once worker processing p95 normalizes, draining backlog takes time; never close incidents just because CPU and service time look green.

### 7.4. From Signals to Mechanism

The team compared equivalent invoice jobs by size and template type:

- New jobs/min changed only from 240 to 245; **H1 traffic spike** weakens.
- Renderer v4.2 processed higher-resolution images; traces showed longer CPU render spans. CPU throttling climbed alongside duration while HPA hit its ceiling.
- Object storage RTT and DB pool acquire stayed near baseline; **H3 I/O bottleneck** is unsupported, without ruling out rare edge errors.
- Higher processing time pushed unique throughput down from 245 to 90; completions trailing arrivals explains the backlog.
- After rolling back the renderer, processing time and throttling dropped; bounded worker scaling after checking storage/DB headroom helped **drain the backlog**.

The team distinguishes the two actions: **rollback reduced per-job CPU cost** and **scaling added aggregate capacity**, though running them close together prevents isolating exact shares without further testing.

### 7.5. Misleading Assumptions to Avoid

**"42% CPU throttling means the system lost 42% CPU."** False. That is the ratio of throttled periods in a hypothetical metric, not percentage of CPU time stripped or throughput lost. Check quota settings and measure service time/throughput directly.

**"HPA 8/8 means we just set maxReplicas=16."** Insufficient. Nodes may lack room, brokers may only have 8 partitions, or downstream may reject extra calls. Here, the team checked partition/concurrency, DB capacity, and object storage before bounded scaling.

**"Queue depth dropped, so we recovered."** Insufficient. Ready queues can fall because items moved to in-flight or DLQ; overdue jobs still require reconciliation and user follow-up.

### 7.6. Situational Status Updates

**09:17 – Investigating and mitigating (illustrative):**

> Some invoices were accepted but not made ready on time since around 09:04. New job creation rates are nearly unchanged while successful processing throughput dropped and queues are backing up. The team is inspecting CPU throttling and worker scaling limits following a recent renderer release; no single root cause is concluded yet. The Incident Commander is coordinating safe mitigation and tracking backlog clearance.

**09:35 – Verifying recovery (illustrative):**

> Following renderer rollback and controlled capacity adjustments, completion rate now exceeds new job arrivals and the backlog is shrinking. Overdue invoices remain, however; the team continues reconciling jobs, watching DLQs, and verifying actual download outcomes before declaring full recovery.

This separates **symptoms**, **findings**, **actions**, **confidence**, and **remaining work**. Never say "all clear" simply because throttling cleared.

## 8. Incident Command Coordination in Capacity Diagnostics

| Role | Responsibility |
| --- | --- |
| **Incident Commander (IC)** | Assess user impact and severity, prioritize mitigation, assign investigations, coordinate non-conflicting changes |
| **Investigator/SME** | Formulate load vs. capacity vs. dependency hypotheses, gather metric/trace/log evidence, note telemetry limits |
| **Operations/Remediation lead** | Verify worker/HPA/quota/downstream headroom, execute guardrailed changes, monitor rollback |
| **Communications lead** | Communicate affected journey, backlog status, and verified recovery level |
| **Scribe** | Log T0, data sources, limits hit, deferred checks, intervention timestamps, and outcomes |

Independent read-only observations can run in parallel; **scaling replicas, changing concurrency, resizing pools, shifting traffic, or rolling back** should route through the IC so actions do not mask each other or compound load.

### 8.1. Rules Against "Fixing the Reddest Chart"

If a chart is red yet answers no incident question, defer it. Measurements should drive concrete decisions:

- "If adding consumers yields no extra partitions, check partition assignment first."
- "If DB pool wait is low while worker CPU rendering is long, do not enlarge the DB pool."
- "If new jobs are steady while retry attempts surge, inspect retry amplification instead of blaming marketing traffic."
- "If oldest age falls while business completion stays low, check DLQ and final states."

Read-only checks can still add load via full table scans or broad log queries. Before every check, specify **question, scope, timeframe, risk, owner, and stop point**.

## 9. From Diagnostics to a Blameless Postmortem

Postmortems should capture **layered causes** rather than "insufficient CPU" or "forgot to raise HPA":

| Category | System Questions |
| --- | --- |
| **Trigger** | Which new release, job size, traffic pattern, or dependency changed before T0? |
| **Direct bottleneck** | Which resource/limit depressed useful throughput? |
| **Contributing factors** | Were HPA max, quotas, partitions, retries, resource limits, and pool sizing fit for workload? |
| **Detection gap** | Why did alerts rely on HTTP 202 instead of invoice completion or queue age? |
| **Mitigation** | Why did rollback/scaling succeed, and were there secondary risks? |
| **Recovery** | How was the backlog drained, and were any jobs duplicated or dropped? |
| **Prevention** | Which capacity tests, rollout guardrails, autoscaler metrics, and runbooks need updating? |

Documentation template:

```text
Incident / user journey / business SLI:
T0, T_detect, T_mitigate, T_recover (timestamps and uncertainty):
Observed resource limits (metrics, units, timestamps):
Logical arrivals / successful completions / backlog / queue age:
Cohorts by region, version, job type; comparison baseline:
Critical path from queue wait to service time and final state:
Trigger, bottleneck, contributing factors, counter-evidence:
Production changes, owners, guardrails:
Retry, in-flight, DLQ, and reconciliation data:
Detection / communication / recovery gaps:
Action items with owners, verification criteria, and drill plans:
```

Never stop at "engineer deployed heavy renderer" or "on-call didn't add workers." Ask why **capacity tests, canary rollouts, resource limits, telemetry, and business alerting** did not prevent or detect it sooner.

### 9.1. Turning Evidence into Measurable Improvements

| Evidence | Improvement | Verification |
| --- | --- | --- |
| Processing time jumped after renderer release | Benchmark by job type and size; canary rollout gated on business SLI | Regression tests for p95 service time and completion |
| CPU throttling + HPA ceiling | Review resource requests/limits, scaling policy, cluster capacity | Drill higher job cost; verify scaling does not overwhelm downstream |
| High queue age detected late | Alerts on completion age, oldest job age, backlog growth, DLQ | Game day confirming detection well before major SLA breach |
| Slow backlog drain | Load-throttling runbook, concurrency controls, DLQ/idempotency handling | Drill on test data measuring drain time |
| Scaling pods overloaded DB connections | Total connection budget, concurrency caps, bulkheads | Scale test with guardrails on DB connections and storage errors |
| Metrics conflated unique jobs and attempts | Add logical job ID and outcome instrumentation | Sample-reconcile metrics against DB state safely |

## 10. On-Call Checklist

- [ ] Identified the **business outcome** and completion time impacting users.
- [ ] Separated **new logical jobs**, **attempts/deliveries**, and **unique jobs completed**.
- [ ] Compared **arrival rate vs. successful throughput** and checked backlog trend.
- [ ] Checked **queue depth, oldest age, in-flight, retries, and DLQ**.
- [ ] Pinpointed which queue/step accumulates work; compared **wait** time vs. **execution** time.
- [ ] Checked CPU usage, CPU throttling, memory/OOM/GC, disk/network, and metric sources.
- [ ] Checked DB pool acquire, query/lock waits, and downstream rate limits where relevant.
- [ ] Checked autoscaler current/desired/max, pod readiness, partitions/concurrency, and cluster quotas.
- [ ] Compared failing jobs against healthy jobs matching version, job size, region, and time.
- [ ] Wrote hypotheses with predictions and weakening evidence; did not equate high utilization with root cause.
- [ ] Reviewed risk/idempotency/downstream headroom before scaling workers, replaying, or shifting traffic.
- [ ] Every production change has owner, authority, guardrails, stop points, rollback, and IC coordination.
- [ ] Post-mitigation, verified **business completion**, backlog drain, final states, and remaining jobs.
- [ ] Recorded timeline, evidence, observability limits, and action items for runbooks/postmortems/game days.

## 11. Practice Exercises and Hints

**Exercise 1 – Low CPU yet growing queue.** Workers sit at 28% CPU while queue depth climbs and pool acquire p95 jumps from 8 ms to 2.5 s. Which bottleneck should you inspect first?

**Hint:** Connection pool and downstream DB: check active/idle/pending connections, transaction length, query/lock waits, and DB max connections. Low CPU never rules out I/O-bound stalls. Do not blindly raise pods/pools and overload the DB.

**Exercise 2 – Calculating backlog growth.** A queue receives 400 new jobs/min and completes 250 jobs/min for 10 minutes; starting backlog is 300 with no other terminal paths. Roughly what is the ending backlog?

**Hint:** Growth is `(400 − 250) × 10 = 1,500`; ending backlog is roughly **1,800 jobs**. Verify counters measure the same logical jobs and exclude requeues.

**Exercise 3 – Small queue yet SLA breached.** The queue holds only 25 messages with oldest ready age 5 s, yet users wait 15 minutes. What should you inspect?

**Hint:** In-flight jobs, long-running jobs, delayed retries, DLQ, post-queue steps, and end-to-end business completion. Low ready age does not prove the entire journey is fast.

**Exercise 4 – HPA hit max.** Autoscaler shows 8/8 replicas while worker throughput drops. Is there enough basis to raise max to 16?

**Hint:** Not yet. Check worker service time, CPU limits/throttling, readiness, partition counts, resource quotas, and downstream headroom. Scale only when you know it raises useful throughput without triggering cascading failures.

**Exercise 5 – 35% CPU throttled ratio.** Can we say throughput fell by exactly 35% because of CPU?

**Hint:** No. Throttled-period ratio is the fraction of cgroup periods throttled per the metric, not percentage of lost CPU time or throughput drop factor. Compare durations, completions, quotas, and baselines under matching workloads.

**Exercise 6 – Draining backlog.** Post-mitigation, new jobs arrive at 240/min and completions run at 360/min. Backlog is 1,200 jobs. Holding conditions constant with no other flows, how many minutes to reach 0?

**Hint:** Net drain rate is roughly 120 jobs/min, so about **10 minutes** under the simple model. In practice, rates and job mixes shift—monitor age, final states, requeues, and DLQ before declaring recovery.

**Exercise 7 – Ready metric plunges.** Ready queue drops near 0 while DLQ grows by 900 and business completion stays low. Is this recovery or shifting stuck work?

**Hint:** Likely just shifting work into DLQ. Reconcile jobs lacking final states and recover via safe runbooks rather than bulk-replaying just to empty the DLQ.

**Exercise 8 – Writing a blameless postmortem.** An incident involved CPU throttling, a CPU-heavy renderer release, HPA hitting max, and HTTP-202-only alerting. Classify trigger, bottleneck, contributing factors, and detection gap.

**Hint:** The release increasing render cost is the candidate trigger; CPU quota/throttling fits the bottleneck; HPA ceiling or partition/capacity caps are contributing factors once verified; alerting without completion/queue-age signals is the detection gap. Produce owned actions with effectiveness checks rather than blaming individuals.

---

**Remember:** **Resource limits** become problems only when they impede useful work; **queues** reflect arrival rate outpacing completion capacity; **bottlenecks** are the stage governing throughput/latency for the journey at hand. Measure from user outcomes through queue waits, processing time, and CPU/memory/I/O/DB/broker limits; test hypotheses with data; mitigate with guardrails inside Incident Command; and verify recovery through final business states. Post-incident lessons must feed capacity planning, autoscaling, alerts, runbooks, and blameless postmortems.
