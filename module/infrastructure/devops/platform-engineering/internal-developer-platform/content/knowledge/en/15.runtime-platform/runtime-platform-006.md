# Providing Scaling Options and Capacity Limits by Environment

## 1. Problem: Same Workload, Different Scaling Needs by Environment

In an **Internal Developer Platform (IDP)**, development teams want to scaffold services, provision resources, and deploy via golden paths without building orchestration, load-testing, or quota governance from scratch. A core capability of the **runtime platform** is providing **scaling options** alongside **capacity limits** tailored to each environment.

Suppose the Checkout team operates three workloads:

- `orders-api` is an HTTP API handling peak-hour requests; response time and error rates matter more than pod count.
- `payment-events-worker` consumes queue events that sometimes surge to thousands of messages; scaling consumers must go hand-in-hand with database load limits and duplicate-message handling.
- `daily-reconciliation` runs once daily, processes a data period, and exits; "keep three replicas running 24/7" makes no sense for a scheduled job.

In **development**, app teams need fast feedback and low cost, sometimes allowing scale-to-zero. In **staging**, the goal is testing production-compatible behavior within finite load and budget. In **production**, scaling must follow SLOs, protect data integrity, safeguard dependencies, and preserve resilience during node or zone failures.

If an IDP lets every workload freely set `replicas: 1000`, a single request can consume shared capacity and starve other teams. If the IDP caps every service at two replicas, a critical API cannot weather traffic peaks. **The platform must offer tested scaling mechanisms inside a contract featuring quotas, bounds, operational evidence, and clear exception paths.**

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **scaling policy**, **sizing**, **provisioned capacity**, **quota**, and **actual load capacity**.
2. Choose between horizontal scaling, vertical scaling, event/schedule-based scaling, and scale-to-zero.
3. Design distinct configurations for online services, queue workers, and scheduled jobs.
4. Set resource limits, namespace/team quotas, max concurrency, capacity reservations, and guardrails for dev/staging/production.
5. Understand relationships among HPA, event scalers, vertical tuning, node autoscaling, managed runtimes, and downstream capacity.
6. Build self-service APIs, versioned runtime profiles, previews/diffs, audits, and apply-time authorization checks.
7. Test scaling, failover, cost, and reliability before publishing golden paths.

## 2. Five Concepts That Must Not Be Collapsed Into One

| Concept | Definition | Example | What it does NOT prove |
| --- | --- | --- | --- |
| **Sizing** | Resources requested/allocated per instance | Request 250m CPU, 512Mi RAM | Does not guarantee the app meets its SLO |
| **Scaling** | Changing instance count or size per signal/policy | Scale API from 2 to 6 replicas | Does not guarantee dependencies survive the load |
| **Quota** | Resource or object budget permitted to a scope | Team gets 12 CPU requests in namespace | Not physically pre-reserved CPU |
| **Capacity** | Actual deliverable capacity of cluster/provider/downstream | Node pool has room for 4 pods | Does not guarantee request latency |
| **Concurrency/backpressure** | Parallel work limit and shedding when overloaded | Worker caps at 40 in-flight tasks | Does not create extra CPU or DB throughput |

A **`maxReplicas`** value is an upper ceiling the scaler may target, **not a promise** that nodes, quotas, IPs, pod slots, storage, or database connections will be available to reach it. A **CPU limit** caps container CPU consumption per runtime mechanics, not "the cluster may only run X pods." A **ResourceQuota** caps total resource usage in a namespace per API semantics; it is not an autoscaler and does not capture total cloud cost.

### Scaling spans multiple layers

~~~mermaid
flowchart TD
    W[Workload demand: traffic, queue, schedule] --> S[Workload scaling policy]
    S --> R[Desired replicas / per-instance sizing]
    R --> Q[Team, environment quota]
    Q --> N[Scheduler, node/VM/provider capacity]
    N --> D[Actual running instances]
    D --> B[Downstream: DB, broker, external API]
    D --> O[SLI: latency, lag, deadlines, errors]
    O -.->|Controlled signal| S
    P[Identity, budget, admission policy] -.-> Q
    P -.-> S
~~~

If HPA targets 10 replicas while quota allows only 2 more, observed state shows 2 additional running replicas or Pending pods—**not 10 ready replicas**. The portal must display desired and observed separately.

## 3. Start with the Workload Contract Instead of Generic CPU Thresholds

Each workload type has distinct signals and success criteria:

| Type | Primary signals | Scaling goal | Specific constraints |
| --- | --- | --- | --- |
| **HTTP/gRPC online service** | Traffic, concurrent requests, CPU, and latency/saturation | Serve requests within SLO | Startup, load balancers, connection pooling, sticky/session state |
| **Background queue worker** | Backlog, oldest message age, partition lag, throughput | Reduce wait time and process accurately | Idempotency, broker partitions, acks, downstream limits |
| **Scheduled/batch job** | Active jobs, work volume, deadlines, period backlog | Finish periods on time | Concurrency policy, checkpoints, data, and replays |
| **Stateful service** | Requests/IOPS, storage, replication/leader state | Add capacity while preserving consistency | Sharding, replication, data migration, durability |
| **Specialized workload** | GPU utilization, memory footprint, job queue | Utilize scarce accelerators/capacity | Node pools, images/drivers, licensing, scheduling |

Never force a job running once a day at 02:00 to maintain `minReplicas=2`. Nor should you apply "scale workers on CPU" to a message backlog when CPU stays low because workers are I/O-bound while the queue keeps growing.

### Mandatory questions before enabling a scaling mechanism

- Is the workload **stateless** and safe for parallel multi-instance execution?
- Does higher concurrency introduce duplicate side effects or break message ordering?
- How many connections does each instance open to databases/brokers?
- When stopped mid-request/message/job, does the app drain gracefully and retry/deduplicate properly?
- Are scaling signals accurate, fresh, and tamper-resistant?
- Are SLOs measured at the application level or only infrastructure?
- Does the environment have matching quotas, placement zones, capacity, and approvals?

**An application must be behaviorally scalable before scaling process counts.**

## 4. Scaling Options an IDP Can Provide

| Option | Principle | Best fit | Trade-offs |
| --- | --- | --- | --- |
| **Horizontal scaling** | Add/remove instances/pods/VMs | Stateless APIs, independent workers | Connection churn, scheduling, coordination |
| **Vertical scaling** | Change CPU/RAM/resources per instance | Workloads bottlenecked on single instance | May require restart/recreate, hardware ceilings |
| **Event-driven scaling** | Scale by queue depth/lag or event sources | Queue workers, certain jobs | Metrics/triggers, cold starts, backlog delay |
| **Scheduled/predictive scaling** | Pre-provision minimums or capacity before peaks | Predictable cyclical traffic | Risks overprovisioning on bad forecasts |
| **Scale-to-zero** | Allow zero active instances while idle | Dev/preview, eligible managed services/workers | Cold starts, waking from events/requests |
| **Node/cluster autoscaling** | Adjust node/compute count to fit pods | Multi-workload clusters | Node boot delay, provider quotas |
| **Managed-service scaling** | Provider-supported concurrency/instance tiers | PaaS, functions, managed DB/queues | Provider limits, cost, and lock-in |

These approaches **can be combined**. HPA scales pods while cluster autoscaler adds nodes for unschedulable pods; a workload can pair an appropriate resource profile with an event scaler. Integration must avoid **multiple controllers fighting over the same field**.

### There is no single "smartest" mechanism for every app

Simple CPU autoscaling is easy to explain when CPU correlates with load. Queue-based scaling often suits workers better. Scheduled pre-warming helps APIs with predictable spikes and slow cold starts. Vertical tuning relieves memory pressure without fixing a slow SQL query. The platform should **publish validated profiles** rather than exposing every mode to every developer.

## 5. Tiering Capacity by Environment: Dev, Staging, and Production

**Environment** is part of the policy context, not just a prefix on namespace names. The same logical runtime profile may enforce different bounds and checks across environments.

| Criterion | Development | Staging / pre-production | Production |
| --- | --- | --- | --- |
| Goal | Fast feedback loop, bounded cost | Test prod-like behavior | SLOs, availability, data safety |
| Min replicas | May be 0–1 if workload permits | Per acceptance/load tests | Per SLOs and failure domains |
| Max replicas | Capped to protect shared clusters | Sufficient for approved tests | Based on peak/forecast, quotas, downstreams |
| Scale-to-zero | Can enable for preview/dev | Only when tests require it | Off by default for latency-sensitive services |
| Vertical overrides | Small range or sandbox profile | Near-prod within quota | Validated range with rollout policy |
| Dedicated GPUs/VMs | Per trial quota | When testing compatibility | Approval/capacity reservation if scarce |
| Scheduled capacity | Can restrict active hours | Aligns with test schedules | Follows business deadlines |
| Burst quota | May be low and auto-reclaimed | May require test windows | Planned capacity and priority |
| Approval | Automated for low risk | Reviewed if tests affect shared resources | Scoped by change level and blast radius |
| Cost | Prioritizes idle/ephemeral cleanup | Budgeted per test cycle | Optimizes TCO alongside SLOs and resilience |

**Concrete min/max values must come from real organizational capacity.** There is no universal rule that "production always uses min=3" or "dev always scales to zero." A non-idempotent worker might require concurrency=1 in every environment until the app is fixed.

### Warning regarding staging

If staging uses overly tight quotas and a single instance, tests may miss rebalancing bugs, rolling update failures, connection storms, or production autoscaling issues. Offer a **production-like test profile** or dedicated load-testing windows with suitable capacity/reservations without necessarily paying full production run-rate 24/7.

## 6. Defining Boundaries by Owner, Environment, and Failure Domain

Setting only a per-workload `maxReplicas` is not enough. If 50 services hit their max simultaneously, total demand can blow past cluster capacity or team budgets.

### Governance scopes

1. **Per container/process:** CPU, memory, ephemeral storage, and process/connection limits.
2. **Per workload:** min/max replicas, max concurrent tasks, deadlines, scale-to-zero.
3. **Per owner/team:** CPU/RAM requests, workload counts, connections, broker quotas, budgets.
4. **Per environment:** dev/staging/prod have separate pools, quotas, policies, and priorities.
5. **Per cluster/region:** node quotas, IP addresses, zones, network/GPU/storage capacity.
6. **Per downstream:** DB max connections, API rate limits, broker throughput, external quotas.
7. **Per organization:** total cost, data residency, approved regions, security controls.

A workload can look valid at one tier and still fail overall. For instance, `orders-api` asks for `maxReplicas=8` at 500m CPU request each—4 CPU in requests **excluding sidecars and rollout surge**. If remaining team quota is 2 CPU, the scaler cannot reach 8 replicas.

### Quotas do not automatically reserve future capacity

Most Kubernetes resource quotas cap current API-level usage and **do not pre-reserve hardware for `maxReplicas`**. An IDP can implement dedicated capacity planning or reservations for critical production services, yet it must clarify that this is a **platform mechanism**, not an automatic effect of HPA or ResourceQuota.

## 7. Horizontal Scaling for Online Services

APIs typically scale by increasing instances behind a Service/Gateway/load balancer. For this to work, the application must be designed for concurrent multi-instance request handling.

### Conditions for meaningful horizontal scaling

- Instances do not rely on single-pod in-memory state; sessions/state are handled properly.
- Every instance has working readiness, startup, and graceful shutdown.
- Retries use timeouts/backoff/idempotency when operations have side effects.
- Load balancers route only to ready backends under tested semantics.
- Connections/worker threads to databases and external APIs are bounded.
- Metrics/SLIs verify scaling actually improves latency, throughput, or error rates.

If the app serializes requests behind a global database lock, adding replicas will not raise throughput. If each replica opens 100 DB connections, scaling from 2 to 20 replicas can trigger connection exhaustion.

### Do not measure scaling success by pod count alone

A successful scale-out requires at least four pieces of evidence:

1. The scaler calculates a reasonable desired replica count from sufficiently fresh signals.
2. The runtime has enough quota/node capacity to schedule pods.
3. New replicas start up, pass readiness, and receive traffic.
4. Application SLIs improve or stay within target without overloading downstreams.

`HPA currentReplicas=10` with only three ready instances or climbing p99 latency still warrants investigation.

## 8. HPA: Autoscaling Based on Metrics and Requests

In Kubernetes, **HorizontalPodAutoscaler (HPA)** adjusts replica counts on scale-subresource workloads using resource, custom, or external metrics depending on installed metrics systems.

### HPA example for an API

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 50
          periodSeconds: 60
~~~

This is an **illustrative config**, not a production-ready prescription. HPA requires a working metrics API, target Deployment, and proper resource requests. `averageUtilization: 65` measures **CPU usage relative to CPU requests per HPA semantics**, not 65% of node CPU capacity. `behavior` bounds scale velocity and stabilization per controller version capabilities; test under real load.

### Interaction with CPU requests

If an app requests 100m yet routinely consumes 250m, HPA sees high utilization and scales even when nodes have spare CPU. Conversely, oversized requests depress utilization and blunt scaling signals while wasting quota/scheduling headroom. Treat requests, targets, workload concurrency, and SLIs **as one system**.

### HPA cannot fix everything

- Low CPU does not prove an app is idle: it may be I/O-bound or blocked on a connection pool.
- High memory usage may reflect legitimate caching or leaks; evaluate memory-based HPA carefully.
- Missing or stale metrics prevent controllers from scaling as expected.
- Scaling from 2 to 8 takes time for image pulls, startup, readiness, and node provisioning.
- Scaling down too aggressively drops active connections if draining is misconfigured.

Never treat a valid HPA config as proof of **capacity headroom** for traffic peaks.

## 9. Vertical Scaling and Sizing: Growing Single-Instance Capacity

**Vertical scaling** changes CPU, memory, or per-instance resources instead of adding instances. It becomes necessary when workloads require large RAM footprints, resist sharding, or need dedicated hardware.

### When is it useful?

- A JVM/ML process needs a minimum memory footprint to run.
- A batch task has high peak RAM with low parallelism.
- A worker constrained to low concurrency by business rules speeds up with more CPU/RAM.
- A legacy service on a VM cannot scale horizontally easily.

### Limitations

- Instances/VMs face size ceilings and availability limits by region/node pool.
- Raising memory requests makes pods **harder to schedule**, even when memory limits rise.
- Lowering memory limits does not fix memory leaks and causes OOMs.
- Changing requests/limits often triggers rollouts/restarts or updates depending on runtime/controller support; do not assume in-place updates are always available.
- Resizing a VM may require a restart/downtime; verify provider and OS/driver behavior.
- Stateful services may need backup/restore or data migration, not just "change VM size."

### VPA and runtime recommendations

Some Kubernetes setups use **Vertical Pod Autoscaler (VPA)** or sizing recommenders to suggest CPU/memory. VPA is an optional add-on; how recommendations apply and whether in-place updates work depend on versions, controllers, and policies. **Never let VPA automatically mutate the same resource fields managed by another deployment tool without explicit coordination.**

Starting in **recommendation-only** mode is often safer: gather metrics over time, compare against peaks/SLOs, open a PR to update the profile, and roll out cleanly—giving sensitive services a clean audit trail.

## 10. Event-Driven Scaling for Queue Workers

For workers, more meaningful signals than CPU are **queue backlog, oldest message age, partition lag, or pending task counts**. Some ecosystems use KEDA or equivalent event-driven scalers to feed external metrics into HPA/runtimes.

### Reasoning about message throughput

Suppose one worker handles 5 messages/second on average under measured conditions and 1,000 messages are queued. Ideally, 5 parallel workers deliver roughly 25 messages/second, yet clearing time depends on arrival rate, task-size skew, broker partitions, and downstream limits. This **is not a guaranteed formula**; measure in practice and check ceilings.

A reference equation in stable queuing systems is:

\[
L = \lambda W
\]

Where `L` is average items in the system over the measurement window, `λ` is average arrival rate, and `W` is average time spent in the system. This is **Little's Law** under steady-state assumptions; it does not directly output desired replicas during sudden load spikes. Queue scaling must weigh backlog, target wait time, service time, arrival rate, and how many parallel consumers can actually help.

### Worker scaling profile fields

| Field | Example | Notes |
| --- | --- | --- |
| `eventBindingRef` | Authorized queue | Never let callers bind another team's broker |
| `backlogMetric` | Visible messages or lag | Metric semantics depend on broker |
| `targetBacklogPerReplica` | Tuning target | Requires calibration against processing duration |
| `minReplicas` | 0 or 1 where fitting | Scale-to-zero requires triggers and cold-start tolerance |
| `maxReplicas` | Quota/capacity bound | Must not exceed downstream connections |
| `maxInFlightPerReplica` | Concurrent task cap | Protects correctness and memory |
| `retryPolicy` | Bounded retries/backoff | Prevents poison messages from driving infinite scale |
| `drainPolicy` | Stop polling + graceful completion | Prevents losing or duplicating side effects |

### Do not scale blindly just because lag climbs

High lag can stem from downstream outages, poison messages, lock contention, or partition imbalance. Adding workers in those cases crushes the database and inflates cost. Combine **backpressure and circuit breakers**, consumer group/partition caps, retry budgets, and root-cause alerting.

### KEDA and adapters

KEDA is a common choice for event-driven scaling on Kubernetes, yet you must verify actual **controller versions, scaler types, authentication, trigger semantics, and broker permissions**. Do not hand out unrestricted `ScaledObject` manifests to every team assuming quotas are covered; scale targets, namespace policies, and provider permissions must still stay governed by the IDP.

## 11. Scale-to-Zero: Saving Idle Cost at the Expense of Latency

Scale-to-zero lets a workload drop to zero instances when idle. It works well for dev/preview environments, certain event-driven workers, and managed runtimes supporting request/queue wakeups.

### Prerequisites

- A **valid wakeup mechanism**: gateway, event trigger, or queue scaler operating even at zero instances.
- Startup time/latency budgets accepted by consumers.
- No pod-local RAM state that must persist across idle periods.
- Reliable metrics/triggers distinguishing "genuinely idle" from "missing metrics."
- Workers honoring at-least-once or actual broker semantics against duplicate messages.
- Guardrails capping thundering-herd startups and quotas when load returns.

**Not every standard HPA supports `minReplicas=0` in all circumstances**; support depends on versions, feature gates, external metrics, or specialized controllers. Publish a **verified capability profile** rather than assuming flipping `minReplicas: 0` just works.

### Fit by environment

| Workload | Dev/preview | Staging | Production |
| --- | --- | --- | --- |
| Normal HTTP service | Viable if startup acceptable | Depends on test goals | Weigh cold start vs. SLO |
| Latency-sensitive HTTP | Conditional testing | Usually needs warm capacity for tests | Not scale-to-zero by default |
| Queue worker | Viable if broker trigger supports | Test redelivery/cold start | Viable if lag SLO/retention allow |
| Scheduled job | Runs on schedule; no idle pods needed | Same | Same, while ensuring deadlines |
| Stateful singleton | Usually unsuitable | Evaluate separately | Strict data-safety assessment |

Saving money while idle can slow first requests or lengthen backlog clearance. **Cost and SLOs must be evaluated together**, not in isolation.

## 12. Scheduled/Predictive Scaling and Pre-Warming

When traffic follows predictable cycles, capacity can be staged ahead of peaks rather than waiting for HPA to react to rising CPU—for instance, predictable retail peaks or reporting APIs called right after batch jobs finish.

### A controlled workflow

1. Use historical data and product schedules to map peak timing and shape.
2. Pick pre-warming levels within approved quotas/scopes.
3. Scale up ahead of peak with enough lead time for image pulls, startup, and readiness.
4. During peak, keep dynamic autoscaling active within bounds and watch SLOs.
5. Post-peak, scale down with stabilization/draining without dropping live requests.
6. Compare outcomes against forecasts and costs to recalibrate.

### Risks

- Inaccurate forecasts waste idle capacity or leave peaks under-resourced.
- Daylight saving time (DST), time zones, and business calendars shift.
- Scheduled scalers and HPA can fight over replica counts without a single source of truth.
- Adding warm replicas without node headroom still leaves pods Pending.
- If peaks hit a DB/query bottleneck, pre-warming API pods misses the root cause.

**A scheduled scaling profile must declare schedule owner, time zone, precedence with dynamic autoscaling, and fallback behavior when schedules fail.**

## 13. Batch Jobs: Scale via Parallelism, Not Just Replica Counts

Scheduled/batch workloads can split into parallel tasks or run as single jobs depending on data and business contracts.

| Setting | Meaning | Risk |
| --- | --- | --- |
| `parallelism` | Concurrent pods/tasks processing work | Higher DB/storage/network pressure |
| `completions` | Work units required per job semantics | Duplicate tasks or bad sharding |
| `concurrencyPolicy` | Allow overlapping scheduled runs or not | Double writes, overlaps |
| `activeDeadlineSeconds` | Execution time budget for the job | Run killed mid-commit |
| `backoffLimit` | Job-level retry count | Can repeat side effects |
| `priorityClass` or pool | Scheduler priority per policy | Starving other workloads |
| `nodePool/profile` | Batch/GPU-specialized compute | Quotas, cost, availability |

A CronJob with `concurrencyPolicy: Forbid` can skip new schedules while an older run remains active—it **does not queue every missed period**. If every logical period must run, applications or workflow coordinators must track uncompleted periods and support controlled backfills.

### Business deadlines vs. controller deadlines

Suppose reconciliation must finish before 06:00 UTC. `activeDeadlineSeconds=1800` only bounds how long each Job runs; it does not ensure the scheduler starts on time, nodes exist immediately, or data is clean. Measure **scheduled time → actual start → completion** and bind runs to business period keys to avoid duplicate output.

## 14. Node/Cluster Autoscaling and Capacity Provisioning

Workload autoscalers ask for more pods without deciding whether the cluster actually has capacity to run them. **Cluster/node autoscaling** adjusts node or compute capacity based on scheduling signals and provider policies.

### Three control loops working together

~~~mermaid
flowchart TD
    M[HPA / Event scaler] -->|Desired replicas| D[Deployment/Job pods]
    D --> S[Scheduler]
    S -->|Room available| R[Running + Ready workloads]
    S -->|Pod unschedulable| N[Node/cluster autoscaler]
    N --> P[Cloud/VM/node pool provisioning]
    P --> S
    Q[ResourceQuota / limit / policy] -.-> D
    C[Provider quotas / regional stock] -.-> P
    O[SLI + saturation + costs] -.-> M
~~~

Adding nodes takes time and can be blocked by **cloud quotas, exhausted IPs, regional VM stockouts, topology, taints/tolerations, affinity, storage topology, or provider permissions**. Adding nodes also cannot rescue a pod requesting more RAM than the largest node size.

### Production capacity planning

A capacity strategy should account for:

- Evidence-backed peaks and growth, not just daily averages.
- Headroom for `maxSurge` rollouts, node replacements, and zone disruptions.
- Cross-zone failover headroom aligned with SLOs and data residency.
- Pod scheduling constraints, GPU/storage, and network/IP capacity.
- Node boot latency, image pulls, warm dependencies, and readiness delays.
- Budgets, reserved/spot capacity, and criticality-based eviction policies.

If a cluster runs at 100% resource request utilization under normal traffic, it can **run out of room immediately during rollouts or node failures**. Conversely, excessive headroom drives costs up. Explain and measure the trade-off.

## 15. Fairness Across Teams: Quotas, LimitRange, and Priority

A multi-tenant IDP must protect **multi-tenancy**: one runaway scaling workload must not starve everyone else.

### Protection layers

| Layer | Role | Examples |
| --- | --- | --- |
| **Quota per namespace/team** | Caps aggregate requests/limits/counts | `requests.cpu`, `requests.memory`, `pods` |
| **LimitRange** | Default/min/max per container/pod | Enforces sensible requests/limits |
| **Admission policy** | Enforces schemas/identity, security, approved profiles | No privileged mode, no quota bypasses |
| **Priority/preemption policy** | Handles shortages by criticality | Critical prod workloads prioritized under controls |
| **Disruption budgets** | Limits certain voluntary evictions | Helps protect deploys/maintenance |
| **Workload max settings** | Caps replicas/concurrency | Prevents runaway scaling |
| **Budget/cost controls** | Org governance and alerts | Budgets per owner/environment |

Arbitrarily high `PriorityClass` values can let one app repeatedly preempt neighbors. Tie priority to **owned service classes and policies** rather than letting callers pick arbitrary values.

### PDBs and the reality of availability

**PodDisruptionBudget (PDB)** governs certain voluntary evictions under Kubernetes rules; it does not prevent node crashes, OOMs, or all controller updates. Availability must be engineered across topology, replicas, readiness, capacity reserves, traffic draining, and application behavior. Never cite a PDB as proof of "zero downtime."

## 16. Kubernetes ResourceQuota and LimitRange Example

This is a **structural example for a test namespace**, not quotas to copy onto every cluster.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-dev-budget
  namespace: checkout-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.memory: 32Gi
    pods: "40"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: checkout-container-bounds
  namespace: checkout-dev
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 4Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
~~~

### Key points to understand

- Namespace `ResourceQuota` governs object creation/updates per quota semantics. It **does not share CPU fairly at runtime**, does not provision nodes, and does not guarantee workloads reach `maxReplicas`.
- `LimitRange` applies container/pod defaults and bounds; outcomes also depend on active admission controllers and policies.
- If a namespace enforces a quota on `limits.memory` and workloads omit limits, creation can be rejected per config/admission. Use profiles to supply explicit values.
- Total CPU requests count all relevant containers per Kubernetes pod-resource accounting; init containers and pod overhead follow runtime version/semantics.
- HPA may try adding replicas while new pods are blocked by quota; observe events to separate quota blocks from app crashes.
- `pods: "40"` does not cap cloud resources or database/queue spending; those need separate quotas/provider controls.

**Never adopt these numbers as production defaults without capacity planning and benchmarks.**

## 17. Concurrency, Connection Budgets, and Downstream Protection

Often overlooked: even with plenty of CPU/RAM, the system may fail under concurrent requests or tasks due to downstream databases, queues, or APIs.

### Connection budget example

Suppose each `orders-api` instance keeps up to 30 database connections. Scaling from 3 to 12 instances raises the configured cap to 360 connections—excluding jobs and other consumers. If the database only supports 200 usable connections system-wide, scaling the API can **increase connection errors** rather than improving latency.

### Protective measures

- Size per-instance pools against total connection budgets and `maxReplicas`.
- Use connection proxies/pooling where suitable while retaining downstream caps.
- Apply request concurrency limits, queue depths, and overload responses with retry hints.
- For workers, cap max in-flight tasks and rate-limit external API calls.
- For batch jobs, cap parallelism and partitioning to avoid I/O bursts.
- Monitor dependency saturation, not only the scaled workload.
- Test apps under peak load paired with degraded dependencies.

### Backpressure must belong to the contract

When capacity runs out, the system must **reject or defer work cleanly** instead of accepting unbounded traffic until everything times out. HTTP services can return contracted overload errors and guard against retry storms. Queue workers can throttle polling/concurrency and let brokers retain backlog within valid retention windows. Scheduled jobs can defer/backfill per business deadlines.

**Responsible scaling raises useful throughput while preserving resilience**, not just inflating replica counts on a dashboard.

## 18. Compute Limits Do Not Replace Cost Guardrails

Scaling costs come from compute, storage, networking, observability, and downstreams. Adding replicas also drives higher log/trace ingestion, egress, DB connections, or metered API calls.

### Cost map

| Source | Scaling impact | What to measure |
| --- | --- | --- |
| Compute containers/VMs | Replicas × resources × duration | Idle, typical, peak, and node overhead |
| Serverless/managed execution | Invocations, CPU/memory-seconds, warm instances | Cold-start trade-offs and pricing tiers |
| Storage | Queue backlog, logs, temp files, snapshots | Retention, IOPS, and data lifecycle |
| Networking | Cross-zone/region, LBs, egress, NAT | Traffic paths and data transfer |
| Downstreams | Database tiers, external API usage, brokers | Permissions, capacity, and unit cost |
| Observability | Log/trace/metric ingestion | Sampling/retention and cardinality |
| GPUs/accelerators | Reserved capacity and time-to-start | Utilization, quotas, licensing |

**Quotas do not equal budget caps.** In some compute models, cloud bills climb from networking, managed databases, or request counts even when CPU requests stay flat. Pair quotas with budget alerts, forecasts, and team/environment FinOps reporting.

### Scaling policies should state cost assumptions

For instance, a preview might state: "holding 8 replicas for one hour requests 4 CPU total, excluding sidecars, node overhead, and egress." This is a **conditional estimate**, not a fixed price quote.

## 19. Managed Runtimes, Functions, and VMs Need Equivalent Bounds

Not every IDP runs all workloads on Kubernetes. The goal is preserving **contract semantics** across runtimes while publishing real differences in capability.

| Aspect | Kubernetes/container orchestrator | Managed execution | VM/scale group |
| --- | --- | --- | --- |
| Horizontal scale | Deployment/HPA, event scalers | Provider min/max instances or concurrency | VM autoscaling groups/instance pools |
| Vertical scale | CPU/memory profiles, VPA/rollouts | Instance sizes/tiers where offered | VM resizing/image migration |
| Triggers | Resource/custom/external metrics | Requests/events/queues per service | Metrics or custom orchestration |
| Scale-to-zero | Requires supporting controllers/capabilities | Varies by service and workload | Often needs custom start/stop automation |
| Quotas | Namespace/team + cloud quotas | Account/service/concurrency quotas | VM counts, vCPU quotas, resource groups |
| Startup latency | Pod scheduling/image pulls/node provisioning | Cold starts/warm instances | VM boot/agents/app startup |
| Drain | Pod termination + app behavior | Provider termination semantics | LB drain + process supervisors |

### Questions to verify on managed services

- Does the service support min/max instances and scale-to-zero in target regions and pricing tiers?
- What are request/job/worker timeouts and startup budgets?
- Is maximum concurrency strictly guaranteed or merely a target?
- Do private networking, identity, secret managers, and DNS endpoints comply with policy?
- When quotas are hit, are tasks rejected, queued, or throttled? Could retry storms occur?
- Are instance types, memory/CPU tiers, availability, and capacity guaranteed per region?

Never list "supports autoscaling" in the catalog solely because a vendor uses the word serverless. **Support profiles must be versioned with tested capabilities and limits.**

## 20. Designing Environment-Aware Scaling Profile Packages

The platform team should publish a **ScalingProfile** or equivalent capability. Below is an illustrative internal schema, not a built-in Kubernetes CRD or standard API.

~~~yaml
apiVersion: idp.example/v1
kind: ScalingProfile
metadata:
  id: http-balanced
  version: 2.1.0
  ownerRef: group:default/platform-team
spec:
  supportedKinds: [onlineService]
  policies:
    development:
      minReplicasDefault: 1
      maxReplicasDefault: 2
      maxReplicasHard: 4
      allowedSignals: [cpu]
      allowScaleToZero: false
    staging:
      minReplicasDefault: 2
      maxReplicasDefault: 4
      maxReplicasHard: 8
      allowedSignals: [cpu, requestRate]
      allowScaleToZero: false
    production:
      minReplicasDefault: 2
      maxReplicasDefault: 8
      maxReplicasHard: 16
      allowedSignals: [cpu, requestRate]
      allowScaleToZero: false
  resourceBounds:
    cpuRequestMin: 100m
    cpuRequestMax: 2000m
    memoryRequestMin: 128Mi
    memoryLimitMax: 4Gi
  guardrails:
    quotaPolicyRef: owner-environment-budget
    requireReadiness: true
    requireGracefulTermination: true
    prohibitUnapprovedPublicExposure: true
  observability:
    scalingDashboardProfile: http-scaling-standard
~~~

Numbers serve strictly as **design examples**. Implementation must enforce `minReplicas <= maxReplicas`, owner quotas/capacity, SLOs, provider capabilities, and compatibility tests. Even a profile with `maxReplicasHard=16` cannot exceed namespace/cloud quotas or guarantee 16 replicas of live capacity.

### Separate profiles from caller authority

- **Profile** defines options/limits tested by the platform team.
- **Owner quota** sets the specific team and environment budget.
- **Caller authorization** determines who may alter workload settings.
- **Policy/security** protects environments, data, and priorities.
- **Provider** dictates real execution capabilities.
- **Observed runtime** reports actual post-apply state.

Apply is permitted only when all layers align.

## 21. WorkloadIntent: Developers Pick Targets Without Knowing Underlying Infrastructure

A self-service interface may only ask for workload type, environment, profile, and allowed overrides.

~~~yaml
# Illustrative IDP schema; do not copy verbatim as a Kubernetes manifest
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  kind: onlineService
  environment: production
  artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
  runtimeProfileRef: http-standard@3.2.0
  scaling:
    profileRef: http-balanced@2.1.0
    minReplicas: 3
    maxReplicas: 8
    signal:
      type: cpuUtilization
      targetPercentOfRequest: 65
  resources:
    cpuRequest: 500m
    memoryRequest: 512Mi
    memoryLimit: 1Gi
  dependencies:
    - bindingRef: database:checkout-prod/orders
  availability:
    serviceClass: business-critical
~~~

**This is an illustrative contract, not fields supported out-of-the-box by every IDP.** `business-critical` must not automatically elevate priority or grant reserved capacity without approval. Payload `ownerRef` is also not proof the caller belongs to that team.

### Cross-field validation

- `minReplicas <= maxReplicas`.
- Min/max fit profile, quota, environment, provider, and service class.
- CPU targets are valid only with working metric sources and valid CPU requests.
- Memory requests/limits and CPU requests comply with policies.
- Workload type supports the chosen signal; workers cannot default to HTTP `requestRate`.
- Dependencies/bindings are authorized and downstream budgets support max concurrency/replicas.
- Changes triggering rolling updates or capacity shifts include an appropriate plan.

## 22. Preview: Distinguishing Requested, Allowed, Planned, and Available

Before scaling, developers should see **what they requested** vs. **what the system can actually deliver**.

| Field | Example | Meaning |
| --- | --- | --- |
| Requested replicas | Min=3, max=8 | App owner's intent |
| Profile ceiling | Hard max=16 in production | Platform-supported range |
| Team quota | 5 CPU requests remaining | Scoped resource authority |
| Estimated peak requests | 8 × 500m = 4 CPU (excluding overhead) | Evaluates budget fit |
| Capacity headroom | Available node/zone resources at snapshot | Signal, not a guarantee |
| Dependency limits | Database connections/quotas | Practical concurrency cap |
| Rollout effect | HPA target updates; resource edits trigger pod rollout | Predicts disruption |
| Cost impact | Estimated idle/typical/peak range | Informs TCO |
| Policy decision | ALLOW, DENY, or APPROVAL_REQUIRED | Authority to apply |
| Validation evidence | Load test/SLO/capability revision | Why the config is supported |

**Never present point-in-time provider capacity snapshots as immutable promises.** If reserved capacity is required, build an explicit reservation/expiry contract and confirm enforcement with the provider or allocator.

### Illustrative JSON plan

~~~json
{
  "operationId": "op-scale-8127",
  "workloadRef": "component:default/orders-api",
  "environment": "production",
  "scalingProfile": "http-balanced@2.1.0",
  "requested": {"minReplicas": 3, "maxReplicas": 8},
  "resourceSizing": {"cpuRequest": "500m", "memoryRequest": "512Mi"},
  "estimatedMaxCpuRequests": "4",
  "quota": {"status": "WITHIN_DECLARED_BUDGET"},
  "capacity": {"status": "NOT_RESERVED", "observedAt": "2026-12-01T09:00:00Z"},
  "decision": "ALLOW",
  "policyVersion": "runtime-capacity-policy-v5",
  "status": "PREVIEW_ONLY"
}
~~~

This example **is not real data**; if a plan has not checked downstreams, policy should not return `ALLOW` for production apply. Real systems record `ALLOW` scopes and conditions, unverified assumptions, plan expiration, and desired workload revisions.

## 23. Self-Service APIs, Quota Reservations, and Concurrent Contention

Letting multiple teams scale concurrently introduces **race conditions**. Two requests both seeing "4 CPU left" and booking 4 CPU each can oversubscribe promised capacity.

### Reference APIs

~~~text
POST /v1/runtime-scaling/validate
POST /v1/runtime-scaling/plan
POST /v1/runtime-scaling/apply
GET  /v1/runtime-operations/{operationId}
GET  /v1/workloads/{workloadId}/capacity
~~~

These paths are **internal examples**, not pre-built APIs. A clean sequence:

1. Authenticate caller and permissions on owner/environment workload.
2. Resolve workload/profile/schema versions and current desired/observed revisions.
3. Validate signals, bounds, quotas, policies, and provider capabilities.
4. Generate a plan showing before/after, expected revision, cost, and impact.
5. At Apply, **re-evaluate** permissions and quotas to avoid stale previews.
6. Where real reservations apply, create atomic holds with expirations and scopes.
7. Record operation state and update desired state via scoped controllers/providers.
8. Read back HPA/Deployment/VM pools and observe ready instances, backlog, and SLIs.
9. Complete, block, retry, or enter partial failure with clear reason codes.

### Idempotency and revision control

Retries using the same idempotency key and payload must return the same operation rather than creating new resources/scale plans. Reusing a key with a modified payload must be rejected. With optimistic concurrency, a plan targeting revision R10 must not overwrite R11; return a conflict requiring re-planning.

### Quota approvals should not be permanent grants

A special traffic event may warrant raising `maxReplicas` or quotas for 48 hours. Approvals must bind **resource, environment, diff, expiry, owner, policy version, and rollback conditions**. Upon expiration, evaluate live state and scale back **safely**, never killing pods mid-business-transaction without draining.

## 24. Field Ownership Across HPA, GitOps, Schedulers, and Other Controllers

With multiple controllers active, fields like `spec.replicas` face contention.

| Field | Typical owner | Rule |
| --- | --- | --- |
| Deployment pod template resources | GitOps/manifest owner | Change via PR/controller with rollout |
| Deployment replica count when HPA runs | HPA via scale subresource | Configure GitOps to avoid continuous overwrites |
| HPA min/max and metric targets | Approved scaling intent/controller | Developers tune within bounds and policies |
| Node pool size | Cluster autoscaler/provider controls | No arbitrary direct edits from apps |
| KEDA ScaledObject/triggers | Event scaling control plane | Avoid conflicting controllers on same target |
| CronJob concurrency/parallelism | Batch runtime profile | Workflow owners verify side effects |
| Capacity reservations | Platform allocator if present | Dedicated TTL, scope, and atomicity |

**Recommendation:** one field, one source of truth, one authoritative reconciliation path. If the portal patches Deployment replicas directly while HPA manages them, the entered value vanishes on the next reconcile—a self-service UX design flaw, not "developer error."

### Legitimate drift vs. violation

HPA scaling a workload to 6 replicas instead of min=2 **is not drift**. Desired scalable state comprises min/max/targets, while current replicas reflect dynamic control. Real drift occurs when HPA settings, quotas, workload identity, or runtime profiles are altered outside approved paths or observed state diverges from desired config.

## 25. Preventing Oscillation, Scaling Loops, and Stability Limits

Load can fluctuate rapidly. A scaler reacting immediately to every blip thrashes instances up and down, driving cache misses, connection churn, and costs.

### Common stabilization techniques

- **Sampling windows:** aggregate metrics over representative intervals.
- **Stabilization/hysteresis:** scale down more slowly than scaling up where SLOs dictate.
- **Step limits:** cap replica counts or percentage changes per interval.
- **Cooldowns:** prevent repeated scaling during choppy load or long cold starts.
- **Readiness-aware control:** account for startup duration and ready instances.
- **Downstream-aware ceilings:** cap concurrency/pool sizes around dependencies.
- **Rate limiting:** protect applications when bursts outpace deliverable capacity.

No single cooldown fits every runtime. Too long misses traffic spikes; too short oscillates. Test against bursts, step changes, sharp drops, and metric/provider faults.

### A key metric to watch

**Time to effective capacity** = elapsed time from a trigger condition until new capacity is **actually ready to serve work**, not just when HPA desired rises. This includes metric delay, controller reconciliation, node provisioning, image pulls, startup, and readiness—often far longer than one scaler loop.

## 26. Capacity, SLOs, and Resilience: Never Trade Reliability for Replica Counts

Critical production workloads need capacity to survive failure domains and rollouts, not just average traffic.

### Designing around SLOs and failures

| Scenario | Capacity question |
| --- | --- |
| Loss of one instance | Can remaining instances carry load within SLO? |
| Loss of one zone | Do remaining zones/regions hold capacity and permitted routes? |
| Rollout needing extra pods | Do quotas/node headroom support `maxSurge`? |
| Slow scale-up | Do buffers/backpressure or warm capacity protect SLOs? |
| Broker outage | Do workers have appropriate retries/backoff and queue retention? |
| DB degraded | Does scaling the app further make DB state worse? |
| Managed provider quota hit | How does the system handle throttling/denials? |
| Metric pipeline outage | What value does the scaler use, and do alerts/safe fallbacks trigger? |

**Adding replicas does not automatically deliver HA** if all replicas sit on one node/zone, share one single database, or share a logic bug. Combine topology placement, readiness, routing, durable storage, and runbooks.

### Limited role of PDBs

A PDB limits certain voluntary disruptions, yet **cannot guarantee** clusters hold spare capacity. If policies forbid evicting any replica while clusters lack node headroom, maintenance stalls. Coordinate SLOs, disruption policies, and capacity plans together.

## 27. Explainable Quota Contracts, Denied Requests, and Exceptions

A developer getting `403 Forbidden` when bumping `maxReplicas` does not know why. APIs/portals should return **reason codes and remediation paths**.

| Illustrative reason code | Cause | Developer action |
| --- | --- | --- |
| `PROFILE_MAX_EXCEEDED` | Exceeds supported profile range | Pick another profile or request review |
| `TEAM_QUOTA_INSUFFICIENT` | Insufficient owner/environment quota | Reduce sizing/replicas or request quota |
| `PROVIDER_CAPACITY_UNAVAILABLE` | Runtime lacks capacity under constraints | Switch approved pool/region or wait/assess |
| `UNSUPPORTED_SCALING_SIGNAL` | Metrics/controller unsupported | Select an approved signal |
| `DEPENDENCY_CAPACITY_RISK` | DB/broker/API limits threatened | Lower concurrency or adjust capacity plan |
| `MIN_MAX_CONFLICT` | Min exceeds max | Fix intent |
| `SCALE_TO_ZERO_NOT_SUPPORTED` | Runtime/workload lacks wakeup trigger | Pick another profile |
| `PRODUCTION_APPROVAL_REQUIRED` | High blast-radius change | Submit plan/evidence |
| `OWNER_NOT_AUTHORIZED` | Caller lacks workload authority | Request proper permissions |
| `STALE_PLAN_REVISION` | Desired revision changed | Re-plan before apply |

Never let developers "work around" blocks using admin tokens to edit HPAs, node pools, or quotas. The golden path must offer a **formal capacity-expansion workflow** preserving auditing and permissions.

## 28. Observing Autoscaling: Watch Decisions, Resources, and Outcomes

A dashboard plotting only `currentReplicas` is not enough for diagnostics. Track signals across both control plane and data plane.

| Metric group | Examples | Analysis questions |
| --- | --- | --- |
| Scaler decisions | Current/desired replicas, target metric, decision reason | Why did it scale or stay flat? |
| Readiness | Ready replicas, startup duration, Pending pods | Did scaling take effect? |
| Utilization | CPU/memory working set, throttling, OOMs | Do sizing and limits fit? |
| Queue workers | Backlog, oldest message age, processing rate, retries/DLQ | Is work clearing on time? |
| Scheduled jobs | Queue wait, active jobs, run duration, missed deadlines | Are business periods finishing? |
| Downstreams | DB connections, 429s, broker throttles, external quotas | Is scaling pushing failures downstream? |
| Capacity | Node allocatable/requests, unschedulable, IP/GPU stock | Are resources exhausted? |
| Cost | Compute hours, network/egress, managed-service units | Cost of the scaling choice |
| Policy | Quota denials, approval lead times, out-of-range requests | Are DX friction or fairness issues emerging? |

With Kubernetes metrics, separate **requests/limits**, **actual utilization**, and **allocatable node capacity**. With cloud managed runtimes, capacity and concurrency metrics carry different semantics; standardize before mixing on one dashboard.

### Data freshness matters

If a scaler acts on 5-minute-old metrics while UI renders them as real-time, developers draw bad conclusions. Telemetry needs observed timestamps and missing/stale indicators. Never put user emails, random operation IDs, message IDs, or secrets into high-cardinality metric labels.

## 29. Testing Scaling: Normal Load Is Not Enough

Testing a scale-up from 1 to 2 replicas under calm conditions does not validate production readiness.

### Scenario-based test suite

| Test | Objective |
| --- | --- |
| Baseline load | Establish per-instance throughput/latency/saturation |
| Sudden burst | Measure time-to-effective-capacity and error behavior |
| Prolonged peak | Validate `maxReplicas`, resource limits, and cost |
| Downstream saturation | Verify backpressure without retry storms |
| Scale-down under load | Verify graceful shutdown and connection draining |
| Queue redelivery | Prove worker idempotency on commit-then-crash before ack |
| Poison messages | Verify bounded retries and alerted DLQ |
| Scheduler overlap | Confirm jobs never duplicate logical periods |
| Quota exhaustion | API/scaler returns reasons without affecting other tenants |
| Node shortage / slow provision | Pending pods trigger alerts and fallbacks |
| Metrics outage | Avoid dangerous scaling on broken data |
| Wrong signal | Catch inappropriate CPU-based HPA via SLIs |
| Neighboring tenant burst | Verify fairness and contention isolation |
| Scale-to-zero wakeup | Verify triggers, cold-start latency, and business contracts |
| Multi-zone failure | Verify topology/capacity/failover and data integrity |
| Managed provider throttling | Verify sensible concurrency/retry caps |

### BDD: HTTP peak

~~~text
Given: orders-api uses an approved http-balanced scaling profile
And:   each instance has resource requests, readiness, and graceful draining
And:   team-checkout holds sufficient quota for the test level
When:  HTTP traffic rises to measured thresholds
Then:  the scaler increases desired replicas within approved bounds
And:   the runtime routes only to ready instances
And:   latency/errors, DB connections, and capacity metrics are recorded
And:   any quota/capacity shortage surfaces its real cause in operation status
~~~

### BDD: worker redelivery

~~~text
Given: payment-events-worker scales on queue backlog with bounded concurrency
And:   message E carries business idempotency key K
When:  the worker commits side effects and crashes before ack
Then:  the broker may redeliver E under published semantics
And:   reprocessing creates no duplicate side effects for K
And:   the scaler respects downstream and quota guardrails
~~~

### BDD: environment quotas

~~~text
Given: a developer can manage orders-api in dev
And:   the dev profile enforces a narrow replica range
When:  the developer submits a request exceeding the profile's hard max
Then:  the API denies before creating out-of-quota resources
And:   returns PROFILE_MAX_EXCEEDED with valid alternatives
And:   no fallback admin privileges are used to raise quotas or node pools
~~~

Run tests in **scoped sandboxes/tenants with sanitized data**. Production fault injection requires its own reviewed program, never an implicit expectation of a project template.

## 30. Operating Profiles as Requirements Evolve

A runtime scaling profile is a **product with a lifecycle**. It needs owners, versions, support windows, changelogs, migration paths, and feedback telemetry.

### A safe release cycle

1. Gather metrics: quota denials, saturation, cold starts, OOMs, cost, and developer feedback.
2. Propose changes: new signals, `maxReplicas`, per-env quotas, or stabilization windows.
3. Verify compatibility with HPA/event scalers, runtime providers, node pools, and representative apps.
4. Run load/failure tests for dev/staging/production-like scenarios.
5. Canary by approved cohort, measuring time-to-ready, error budget, and cost.
6. Publish the new version with supported ranges, overrides, and change rationale.
7. Inventory consumers on older versions and plan migrations/exceptions.
8. Verify observed revisions on workloads reflect the updates.

**Upgrading a project template does not automatically update scaling profiles on previously scaffolded services.** Some settings live in repositories, others in GitOps/control planes; clarify the source of truth and roll out changes via PRs, controller updates, or authoritative workflows.

### Handling breaking changes carefully

Suppose an old profile allowed `maxReplicas=20` while the new one lowers it to 8 to protect databases. Never silently rewrite production workloads at arbitrary times assuming SLOs stay safe. Understand active traffic, notify owners, offer capacity/connection alternatives, canary, and schedule transitions. Security-critical changes may demand urgent enforcement under incident/policy authority, still backed by audits and mitigation.

## 31. Comprehensive Scenario: Checkout Scales Properly per Environment

**Context:** the IDP runs container runtimes for APIs and workers alongside a scheduler for reconciliation jobs. The platform supports three environments and approved profiles.

### A. `orders-api` in development

Developers choose `http-balanced` in dev with min=1/max=2 and profile CPU requests. Given light test load, fast feedback outweighs peak handling. If scale-to-zero is desired for previews, the portal restricts choices to profiles with tested triggers/wakeups—never setting min to 0 on unsupported controllers.

**During load testing:** if CPU spikes while DB connections saturate, developers inspect combined API and DB dashboards instead of blindly adding replicas.

### B. `orders-api` in production

Application owners provide SLOs, peak traffic, load tests, and dependency budgets. The platform sets min replicas aligned with topology/failure domains and a benchmarked max. HPA uses verified CPU or request metrics alongside stabilization and rollout node headroom. If `maxReplicas` hits its cap, alerts pinpoint the bottleneck and paths to expand quotas/connections.

**Never promise "scaling to 8 solves everything"**: test zone loss, backend readiness, DB saturation, and p95/p99 under load.

### C. `payment-events-worker` in staging and production

The worker uses a backlog/lag scaling profile; `maxReplicas` is bounded by total in-flight tasks and database throughput. In staging, fault tests inject duplicate messages and worker crashes; the system remains idempotent. In production, the scaler reads authorized external broker metrics without permission to alter other teams' queues.

When lag climbs because of a database outage, policies/backpressure throttle processing rather than spinning up 100 consumers.

### D. `daily-reconciliation` meeting deadlines

The job runs daily under a profile specifying concurrency, parallelism, timeouts, and retries. Normal days use one worker; during multi-period backfills, the team requests higher parallelism after checking DB IOPS, idempotency, and quotas. If deadlines slip waiting on nodes, the platform tunes capacity/priority and schedules instead of stretching `activeDeadlineSeconds` to hide delays.

### E. Illustrative environment matrix

| Workload | Dev | Staging | Production | Key evidence |
| --- | --- | --- | --- | --- |
| `orders-api` | Small min, cost-bounded | Trial load + rollouts | SLO-based min/max, HA, headroom | Latency/errors and ready replicas |
| `payment-events-worker` | Limited consumers | Duplicate/rebalance tests | Queue lag scaling + downstream caps | Oldest age, DLQ, idempotency |
| `daily-reconciliation` | Manual/test runs | Schedule/overlap tests | Deadlines + logical periods + capacity | Last success, missed periods |

**These are not actual company quotas.** Fill choices from approved capability profiles, owner quotas, and real environment benchmarks.

### When a request exceeds capabilities

A developer tries raising worker `maxReplicas` from 8 to 40. The API detects the request exceeds profile bounds and threatens downstreams; the portal returns `PROFILE_MAX_EXCEEDED` and `DEPENDENCY_CAPACITY_RISK`, offering a specialized profile or an assessment with a load-test plan. This is **self-service with supported boundaries**, not a failure of platform engineering.

## 32. Acceptance Checklist for Scaling Options and Capacity Limits

### Workload and scaling contract

- [ ] Workloads classified as online API, queue worker, batch/scheduled, stateful, or specialized.
- [ ] Horizontal/vertical/event/scheduled/scale-to-zero modes supported and tested by the **runtime provider**.
- [ ] Scaling signals define units, freshness, and real correlation to load/SLIs.
- [ ] Min/max, stabilization, cooldowns, startup, and draining explicitly specified.
- [ ] Workers enforce retry/idempotency, max in-flight, and downstream backpressure.
- [ ] Jobs specify deadlines, parallelism, concurrency, logical periods, and retry semantics.

### Environment policies

- [ ] Each environment has separate quotas, supported profiles, approvals, and budgets.
- [ ] Quotas across workload/team/environment/cluster do not conflict.
- [ ] Sensitive environments never share cloud/secret permissions with sandboxes.
- [ ] Profiles cover only regions, providers, node pools, and capabilities backed by evidence.
- [ ] Priorities and capacity reservations are never granted solely from caller-supplied inputs.
- [ ] Production plans cover zone/node failures and rollout headroom.

### Self-service and verification

- [ ] API authenticates callers and owners, validating schemas/semantics/quotas at apply.
- [ ] Previews show requested, policy-allowed, capacity headroom, cost assumptions, and provider limits.
- [ ] Idempotency, optimistic concurrency, operation states, and provider readback implemented.
- [ ] GitOps/HPA/event scalers/node autoscalers enforce clear field ownership without replica fights.
- [ ] Catalog displays profile versions, scaling bounds, owners, desired/ready counts, and observability links.
- [ ] Tests cover burst loads, queue lag, metric outages, node shortages, quota denials, and scale-down.
- [ ] Track time-to-effective-capacity, errors/latency, backlogs, deadlines, and costs.
- [ ] Profile upgrades provide tests, migrations, consumer inventories, and support windows.

### Self-study questions

1. Why does HPA `maxReplicas=20` not prove a cluster has capacity for 20 pods?
2. When worker CPU is low while backlog climbs, which signals should you use and how should downstreams be checked?
3. When does scale-to-zero cut costs yet violate latency SLOs?
4. How do `ResourceQuota` and `LimitRange` differ, and do they replace a node autoscaler?
5. Why can changing CPU requests alter HPA CPU utilization even with unchanged traffic?
6. If an API scales replicas and exceeds database connection caps, at which layers should you fix it?
7. Why separate a job's business deadline from the controller's `activeDeadlineSeconds`?
8. What happens when HPA and GitOps both manage `spec.replicas`?
9. Should an expired production quota exception automatically kill all excess pods?
10. When staging is much smaller than production, which scaling failures might escape detection?

**Conclusion:** providing scaling options and capacity limits by environment is how an Internal Developer Platform turns autoscaling, quotas, and capacity planning into **a verifiable self-service contract**. Developers select profiles and parameters matching application load; the platform governs permissions, shared resources, environments, and costs; the service catalog and observability expose both desired configurations and real outcomes. Golden-path success is not measured by how many replicas can be spun up, but by **finishing work on time, holding SLOs, protecting downstreams, and staying within organizationally supported bounds**.
