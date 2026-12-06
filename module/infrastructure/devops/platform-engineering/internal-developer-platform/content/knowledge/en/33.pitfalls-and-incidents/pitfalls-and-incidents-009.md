# One Slow Integration Backlogs the Entire Job Queue

An Internal Developer Platform (IDP) receives a request to create a new service. The workflow must create a repository, provision a database, register secrets, create a Kubernetes namespace, deploy the workload, and configure observability. One morning, the cloud provider's API starts responding slowly: database creation time jumps from a few seconds to several minutes. Workers keep holding slots while awaiting the provider, the provisioning queue grows longer, retries fire continuously, and jobs to create repositories or update the catalog also stall because they share the same worker pool. Developers watch the portal spin endlessly, new requests never start, preview cleanup falls behind, and queue age climbs across multiple capabilities.

The problem is not just a slow provider. A high-latency dependency has occupied shared execution resources, causing head-of-line blocking and crippling independent work. When retries fire concurrently, extra load hits the already overloaded dependency. Without deadlines, concurrency limits, queue isolation, and load shedding, a single slow integration can escalate into a platform-wide incident.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP helps developers create services, provision resources, and deploy along standardized paths. The platform orchestrates multiple providers and capabilities such as Git, cloud, Kubernetes, secrets, CI/CD, catalog, and observability. This lesson explains how one slow integration clogs queues, how to diagnose bottlenecks, design queue and worker isolation, bound concurrency/rate, set timeouts/deadlines, control retries, use circuit breakers, apply load shedding, enforce fairness, manage dead-letter queues, surface status to developers, and operate incidents.

Thresholds, configurations, and diagrams in this lesson are design examples. Adjust them to match provider quotas, latency distributions, workflow deadlines, criticality levels, worker capacity, and SLOs. The goal is keeping one dependency's failure domain from spilling into independent capabilities without losing requests or duplicating side effects.

## 1. Why One Slow Integration Can Stall the Entire IDP

An IDP workflow typically calls multiple external systems. Each integration has its own latency, quota, timeout semantics, and failure modes:
- Git provider creates a repository or branch.
- Cloud API provisions a database, network, or object storage.
- Kubernetes API creates a namespace, deployment, or service.
- Secret manager issues credentials and updates bindings.
- CI/CD runner builds and deploys artifacts.
- Catalog/indexer updates metadata.
- Observability backend creates dashboards or alerts.

If every workflow shares one queue, worker pool, connection pool, or semaphore, a slow integration can tie up resources needed by unrelated jobs.

### 1.1. Head-of-Line Blocking

Head-of-line blocking occurs when work at the front of a queue or holding a shared resource stops downstream work from progressing, even though it does not depend on the same integration.

Example:
1. Queue holds 100 jobs.
2. The first 70 jobs need the slowed cloud API.
3. The worker pool has 20 slots, and each worker holds a slot while waiting on the cloud.
4. Repository creation or catalog update jobs sit behind them.
5. Independent jobs never run because zero worker slots remain.

One slow job does not inherently jam the whole system. It turns into a broad incident when shared resources lack partitioning or bounds.

### 1.2. Failure Propagation

A common chain reaction:

~~~mermaid
flowchart TD
    A["Cloud provider latency rises"] --> B["Workers wait longer"]
    B --> C["Worker slots stay occupied"]
    C --> D["Queue age and backlog grow"]
    D --> E["Workflow timeouts"]
    E --> F["Retries surge"]
    F --> G["Provider receives extra load"]
    G --> A
    C --> H["Independent jobs cannot run"]
    H --> I["Developers see multiple capabilities degrade"]
~~~

This is a feedback loop: latency grows backlog; backlog and retries add load; extra load worsens latency. Break the loop with isolation, bounded concurrency, deadlines, and retry budgets.

### 1.3. Queue Depth Alone Cannot Measure Health

Queue depth only shows how many messages wait at an instant. It does not reveal:
- How long the oldest job has waited.
- Whether workers are actually making progress.
- Which integration is blocking workers.
- Whether the backlog is growing or draining.
- How many jobs have missed deadlines.
- Whether queued jobs belong to critical tenants/capabilities.

A queue of 500 fast-draining jobs can be healthier than a queue of 30 jobs whose oldest message already exceeded its deadline. Always inspect queue age, enqueue-to-start latency, processing duration, and throughput together.

## 2. Understanding Queueing, Capacity, and Saturation

To design capacity, distinguish arrival rate, service time, concurrency, and throughput.

- **Arrival rate:** jobs arriving per second.
- **Service time:** time a worker takes to process one job.
- **Concurrency:** jobs being processed simultaneously.
- **Throughput:** jobs completed per second.
- **Queue wait:** time a job waits before a worker picks it up.
- **Utilization:** fraction of processing capacity actively consumed.

### 2.1. Little’s Law

In a stable system:

L = λ × W

Where:
- L is the average number of jobs in the system.
- λ is the average arrival rate.
- W is the average time from job entry to exit.

For example, if the IDP receives 5 jobs per second and a job spends an average of 20 seconds in the system, roughly 100 jobs reside in the system on average. If latency jumps to 60 seconds at the same arrival rate, average jobs climb to around 300.

That comes solely from longer service times, before counting retries or new resubmission load caused by the backlog.

### 2.2. Concurrency Does Not Equal Throughput

If each worker holds a slot while waiting 60 seconds for a provider, 10 workers can finish roughly 10 jobs per minute assuming one call per job and zero overhead. Raising workers to 100 might lift throughput, yet can breach provider quotas and slow the provider down even further.

Never scale concurrency purely from queue depth. Account for:
- Provider rate limits.
- Latency distribution.
- Connection limits.
- Worker CPU/memory.
- Downstream database capacity.
- Retry amplification.
- Fairness across tenants/workloads.

### 2.3. Queue Stability

A system cannot drain a backlog if long-term arrival rate exceeds processing capacity. As utilization nears 100%, queue wait climbs sharply due to latency variance and arrival bursts.

Capacity planning needs headroom for:
- Burst traffic.
- Retry traffic.
- Provider latency variance.
- Worker restarts/rebalances.
- Critical recovery jobs.
- Normal incoming traffic while draining backlogs.

Never design a system to operate continuously right at its theoretical capacity ceiling.

## 3. Identifying Bottlenecks and Blast Radius

Before tuning concurrency, identify precisely which dependency is holding worker slots.

### 3.1. Signals

| Signal | Possible Cause | Next Check |
|---|---|---|
| Queue depth rising | Arrivals exceed throughput or consumers stopped | Queue age, consumer lag |
| Oldest message age rising | Jobs waiting too long | Per-queue/per-tenant age |
| High worker utilization | Slots held or CPU saturated | Thread/async task states |
| Provider latency rising | Slow dependency | p50/p95/p99, `429`/`5xx` |
| Retry count rising | Timeouts/rate limits | Retry reasons and attempts |
| Connection pool exhausted | Requests waiting on connections | Pool wait, leaks, max size |
| Independent queues slow down together | Shared resource contention | Shared worker/semaphore/DB |
| DLQ growing | Poison messages or exhausted retries | Error class, payload version |
| Workflow deadline misses | End-to-end queue wait/processing exceeds budget | Per-step timings |
| Cleanup backlog rising | Cleanup shares provider/worker | Priority, TTL, capacity |

### 3.2. Distinguishing Provider Latency from Worker Saturation

- Rising provider latency with low worker CPU: workers are likely waiting on network/provider calls.
- Rising CPU with steady provider latency: workers are compute-bound or serialization-bound.
- Rising queue wait with steady processing duration: consumer capacity or scheduling bottleneck.
- Rising connection pool wait: pool size cap or connection leaks.
- Multiple providers slowing after one queue grows: likely shared database, thread pool, or broker contention.
- Only one tenant impacted: likely tenant quota or noisy neighbor.

### 3.3. Mapping Blast Radius via Dependency Graph

An integration may serve multiple workflows. Build a dependency map:

~~~mermaid
flowchart LR
    A["Create service"] --> G["Git provider"]
    A --> C["Cloud API"]
    A --> S["Secret manager"]
    A --> K["Kubernetes"]
    B["Catalog update"] --> D["Catalog DB"]
    E["Deploy"] --> K
    E --> R["CI/CD"]
    F["Preview cleanup"] --> C
    F --> K
    H["Dashboard setup"] --> O["Observability"]
~~~

If the cloud API slows down, create-service and preview cleanup suffer; catalog reads/updates and Git-only tasks can continue unaffected if properly isolated. Describe blast radius by capability, queue, tenant, and provider.

## 4. Classifying Workloads Before Partitioning Queues

Not all jobs share the same priority, deadline, or failure semantics.

### 4.1. Workload Classes

| Class | Example | Characteristics |
|---|---|---|
| Interactive | Create service, request resource | User actively waiting for feedback |
| Critical control | Revoke credential, emergency rollback | Needs priority and reserved capacity |
| Standard async | Dashboard setup, catalog enrichment | Can wait within budget |
| Cleanup | Delete preview, expire temp resources | Needs deadlines plus safety |
| Bulk/background | Inventory scans, backfills, reports | Safe to throttle |
| Recovery | Reconcile unknown outcomes, replay approved jobs | Needs isolation and audit |

### 4.2. Priority Is Not Just a Number

A critical job needs:
- Eligibility rules.
- Tenant/resource scope.
- Deadline.
- Retry budget.
- Reserved capacity or priority queue.
- Auditing.
- Fairness guardrails.

If every request is labeled `HIGH`, priority loses meaning. Never let users set arbitrary priorities themselves.

### 4.3. Deadlines Based on Business Outcomes

Examples:
- Interactive requests need acknowledgement in seconds.
- Provisioning may finish in minutes.
- Preview cleanup may tolerate a multi-hour TTL.
- Bulk inventory can run inside maintenance windows.
- Emergency revocation needs a tight deadline and dedicated capacity.

Set an overall workflow deadline and per-step deadlines. A step deadline must never exceed the workflow's remaining budget.

## 5. Queue Isolation and the Bulkhead Pattern

Bulkheads partition the system into independent resource pools so one slow dependency cannot consume all capacity.

### 5.1. Partition Queues by Dependency or Capability

Consider dedicated queues:
- `queue-git`
- `queue-cloud-provision`
- `queue-kubernetes`
- `queue-secrets`
- `queue-catalog`
- `queue-observability`
- `queue-cleanup`
- `queue-recovery`

Each provider does not strictly require a separate broker. You can use separate topics/partitions/consumer groups, provided worker pools, semaphores, and connection pools are also isolated where necessary.

### 5.2. Shared Queues with Controlled Routing

If using a single broker, a dispatcher can route jobs to bounded execution pools. Ensure the dispatcher itself does not become a single bottleneck and that jobs in one class cannot occupy another class's execution slots.

### 5.3. Per-Tenant Bulkheads

One tenant can emit large request bursts. Bound:
- Per-tenant queued jobs.
- Per-tenant concurrent jobs.
- Per-tenant request rate.
- Per-tenant resource quotas.
- Per-tenant retry budgets.

No single tenant should monopolize shared worker pools. Use fair scheduling or weighted shares.

### 5.4. Per-Operation Bulkheads

Even within the same provider, operations have different latencies and quotas:
- Create database.
- Resize database.
- List resources.
- Delete resource.
- Read status.

Separate concurrency/rate limits per operation if the provider enforces distinct quotas or if operations are long-running/risky.

### 5.5. Illustrative Configuration

~~~yaml
workerPools:
  git:
    concurrency: 20
    queue: idp.git
    maxQueuedPerTenant: 100
  cloudProvision:
    concurrency: 8
    queue: idp.cloud.provision
    maxQueuedPerTenant: 20
  kubernetes:
    concurrency: 12
    queue: idp.kubernetes
    maxQueuedPerTenant: 50
  catalog:
    concurrency: 16
    queue: idp.catalog
    maxQueuedPerTenant: 200
  cleanup:
    concurrency: 4
    queue: idp.cleanup
  recovery:
    concurrency: 4
    queue: idp.recovery
    reservedCapacity: true
~~~

These numbers are illustrative. Tune concurrency to provider quotas, worker resources, latency, and SLOs. Reserved capacity must never let recovery traffic exceed safe provider limits.

## 6. Bounded Concurrency and Semaphores

Concurrency limits keep too many simultaneous operations from hitting a dependency.

### 6.1. Per-Provider Semaphores

Examples:
- Cloud account A: max 8 provisioning operations.
- Kubernetes cluster B: max 12 mutations.
- Git organization C: max 20 repository operations.
- Secret manager: max 10 rotation/bind calls.

Limits must apply across total worker instances, not just per process. If each pod permits 8 calls and 10 pods run, total concurrency is 80.

### 6.2. Distributed Limits

Options include:
- Centralized rate/concurrency coordinator.
- Provider adapter service holding a shared semaphore.
- Partition ownership by account/region.
- Token leases with TTLs and fencing.
- Provider-side quota enforcement.

If the distributed limiter is unavailable, pick fail-safe behavior per operation. Never automatically fall back to unlimited concurrency.

### 6.3. Queue Capacity and Admission

Queues must not grow unbounded. Set:
- Max queue depth or bytes.
- Max oldest message age.
- Max queued jobs per tenant.
- Max outstanding operations.
- Admission policy when limits trip.
- Retention/expiry.
- DLQ capacity and alerts.

When full, return explicit responses such as `429`/`503` or `accepted-with-delay` if the contract supports it. Never accept requests and silently drop messages.

## 7. Timeouts, Deadlines, and Cancellation

Timeouts cap a single wait. Deadlines cap total time for an operation. Cancellation expresses a stop request, without guaranteeing side effects were undone.

### 7.1. Per-Dependency Timeouts

Set explicit timeouts for:
- DNS/connect.
- TLS handshake.
- Connection pool acquisition.
- Request/response.
- Provider operation polling.
- Database transactions.
- Queue publish/ack.

Overly short timeouts cause false failures; overly long ones tie up slots and jam queues. Choose values from latency distributions and provider contracts rather than copying one number everywhere.

### 7.2. Deadline Propagation

When a workflow has a total deadline, each step receives the remaining budget. Example:
- Workflow budget: 10 minutes.
- Queue wait consumed: 2 minutes.
- Git step: 1 minute.
- 7 minutes remain for cloud, secrets, and deploy.

Once expired, never initiate a new side effect unless policy mandates cleanup/reconciliation. Propagate deadlines via headers/context and log correlations.

### 7.3. Cancellation Semantics

- Before dispatch: safe to cancel.
- After provider accepts: cancellation may only stop polling while the provider operation continues running.
- After resource creation: requires separate compensation/cleanup.
- On `UNKNOWN` outcome: reconcile before declaring cancelled.

The UI must distinguish `CANCEL_REQUESTED`, `CANCELLING`, and `CANCELLED_VERIFIED`.

## 8. Bounded Retries, Backoff, and Jitter

Retries recover from transient errors, yet uncontrolled retries spark retry storms.

### 8.1. Classify Errors Before Retrying

| Error Class | Retry Behavior |
|---|---|
| Network reset before sending request | Bounded retry |
| Provider `429` | Honor `Retry-After`/quota |
| Transient provider `5xx` | Backoff and jitter |
| Validation `4xx` | Never auto-retry |
| Permission denied | Do not retry until permissions change |
| Quota exhausted | Wait for reset or request change |
| Timeout after possible side effect | `UNKNOWN`, reconcile before retry |
| Invalid/poison payload | DLQ/manual repair |
| Dependency circuit open | Do not send; reschedule |

### 8.2. Exponential Backoff

A common formula:

`delay(n) = min(maxDelay, baseDelay × 2^n) + jitter`

Jitter keeps workers from retrying in lockstep. Full jitter picks a random delay between `0` and the exponential cap.

### 8.3. Retry Budgets

Set limits:
- Max attempts per operation.
- Max retry duration.
- Per-tenant retry budget.
- Per-provider retry budget.
- Global retry ratio.
- Deadline.
- Circuit state.

Never retry indefinitely. When budget expires, transition to `FAILED_RETRY_EXHAUSTED` or `NEEDS_ATTENTION` depending on outcome certainty.

### 8.4. Idempotency

Retrying the same logical operation must preserve the idempotency key. Where providers lack native idempotency, adapters must look up/reconcile via correlation tags or deterministic resource identity. Timeouts do not prove a provider never created the resource.

### 8.5. Retry Amplification

If 100 jobs time out and retry 5 times each, the provider absorbs 500 extra requests. Under overload, retry traffic can surpass original traffic. Track retry-to-original ratios and tighten retry budgets when needed.

## 9. Circuit Breakers

Circuit breakers stop sending repeated calls to a failing dependency.

### 9.1. States

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

- **CLOSED:** requests flow normally within concurrency/rate limits.
- **OPEN:** new requests are blocked or rescheduled without calling the provider.
- **HALF_OPEN:** only limited probes execute to verify recovery.

### 9.2. Circuit Scope

Circuits can be scoped by:
- Provider account/region.
- Endpoint/operation.
- Credential/tenant.
- Resource type.

A provider API might have healthy list endpoints while create is degraded. A provider-wide circuit can over-block; an overly granular circuit creates too many states to operate. Scope to real failure domains.

### 9.3. What Circuit Breakers Do Not Do

Circuit breakers:
- Do not drain existing backlogs.
- Do not prove prior requests left zero side effects.
- Do not replace timeouts.
- Do not replace rate limits.
- Should not trip `OPEN` over a single user validation error.
- Should not close after one probe if the provider remains unstable.

## 10. Rate Limiting and Token Buckets

Concurrency caps in-flight requests; rate limiting caps requests per time window. Both are needed when providers enforce quotas.

### 10.1. Token Bucket

Tokens refill at a steady rate up to capacity. Each request consumes a token. Buckets absorb bounded bursts without exceeding the sustained rate.

Example:
- Refill 5 tokens/second.
- Capacity 20 tokens.
- Max burst 20 calls.
- Post-burst sustained average capped at 5 calls/second.

### 10.2. Multi-Dimensional Limits

Limits can apply per:
- Global provider.
- Account/project.
- Region.
- API endpoint.
- Operation type.
- Tenant.
- User/service principal.

Enforce the narrowest relevant limit. Prevent one tenant from burning a global provider quota and throttling everyone else.

### 10.3. Adaptive Concurrency

You can dial concurrency down when p95/p99 latency, `429`s, or queue age climb, and ease it back up as dependencies stabilize. Enforce min/max bounds and hysteresis to avoid oscillation. Never let adaptive controllers exceed quotas or run without guardrails.

## 11. Load Shedding and Admission Control

When approaching overload, shedding non-critical load protects vital capabilities.

### 11.1. Admission Control

Before admitting a request:
- Check queue capacity.
- Check tenant quota.
- Check dependency circuits.
- Check estimated deadline feasibility.
- Check resource/provider capacity.
- Check workflow concurrency.

If it cannot finish within budget, return a retryable rejection or defer with clear user guidance.

### 11.2. Load Shedding

Prioritize preserving:
- Security/revocation actions.
- Critical recovery/reconciliation.
- Short-deadline user-facing operations when capacity exists.
- In-flight workflow steps needing safe completion.

Throttle or defer:
- Bulk inventory scans.
- Non-critical dashboard refreshes/rebuilds.
- Non-urgent preview creation.
- Background enrichment.
- Low-priority backfills.

Never blindly shed cleanup/revocation; some cleanup is safety-critical.

### 11.3. Degraded Capability Mode

The portal should display per-capability status:
- Repository creation: `AVAILABLE`.
- Database provisioning: `DEGRADED`.
- Catalog read: `AVAILABLE`.
- Preview creation: `PAUSED`.
- Secret revocation: `AVAILABLE`.
- Bulk inventory: `THROTTLED`.

Never throw up a blanket banner making developers think the entire IDP is down.

## 12. Fairness and Priority Scheduling

Queues can get monopolized by a single tenant or job class.

### 12.1. Scheduling Strategies

- FIFO: simple, yet zero tenant fairness.
- Priority queue: serves critical work first, yet risks starving low priority.
- Weighted fair queueing: allocates capacity by weights.
- Per-tenant round-robin: guarantees turns across tenants.
- Aging: boosts priority of long-waiting jobs.
- Deadline-aware: prioritizes jobs nearing deadlines while still feasible.

### 12.2. Avoiding Starvation

If the critical queue stays full, cleanup or standard provisioning may starve indefinitely. Use reserved capacity, aging, or minimum service shares. Restrict priority escalation so users cannot mark every job critical.

### 12.3. Fairness Does Not Replace Quotas

A tenant can stay within its scheduling share while still creating too many resources for its quota. Combine scheduling fairness with tenant resource quotas and admission control.

## 13. Dead-Letter Queues and Poison Messages

Messages with invalid payloads, incompatible schemas, or deterministic crashes can loop endlessly and waste capacity.

### 13.1. DLQ Policy

Track:
- Max delivery attempts.
- Error classification.
- Original message ID.
- First/last failure timestamps.
- Consumer/version.
- Correlation/workflow ID.
- Redacted payload reference.
- Failure reason code.
- Replay authorization.
- Retention.
- Owner.

Never copy secrets/tokens into DLQ payloads or logs.

### 13.2. Poison Messages

Poison messages can:
- Fail validation deterministically.
- Trigger deterministic bugs.
- Crash workers.
- Carry unsupported schema versions.
- Trigger repeated side effects upon redelivery.

Handling:
1. Quarantine the message.
2. Record failure evidence.
3. Determine whether the flaw lies in payload or consumer.
4. Patch/upgrade consumer or migrate payload.
5. Reprocess in sandbox/canary.
6. Replay under rate limits and audit.

### 13.3. A DLQ Is Not a Trash Can

Monitor DLQ age, count, reasons, and owners. DLQs must never be ignored indefinitely; enforce remediation SLAs, retention, and escalation. Bulk DLQ replays require admission/rate controls just like fresh traffic.

## 14. Queue Acknowledgement and Delivery Semantics

Understand ack contracts to prevent lost jobs or duplicate runs.

### 14.1. Persist-Before-Ack

If a worker ACKs a message before persisting a workflow checkpoint, a crash loses the job. If it persists side-effect state and crashes before ACK, the broker redelivers. Consumers therefore need idempotency/inbox stores and proper transaction boundaries.

### 14.2. At-Least-Once

At-least-once delivery can send messages multiple times. Consumers must deduplicate by event/operation identity and enforce state versions. Never assume single delivery.

### 14.3. Ordering

Ordering may hold within a partition yet not across partitions or consumers. For workflows touching the same resource, use keys/sequences/versions to keep stale events from overwriting newer state.

### 14.4. Visibility Timeouts/Leases

If processing outlasts the visibility timeout, the broker redelivers while the first worker is still running. Enforce:
- Heartbeat-driven lease/visibility extensions.
- Fencing tokens.
- Bounded processing time.
- Idempotency.
- Reconciliation for unknown side effects.

## 15. Backpressure Across the Workflow

Backpressure slows producers when consumers or dependencies saturate.

### 15.1. Where to Apply Backpressure

- API admission.
- Workflow scheduler.
- Queue producer.
- Consumer concurrency.
- Provider adapter.
- Connection pools.
- Per-tenant quotas.
- Bulk job scheduler.

Capping consumer concurrency while the API admits unbounded requests merely balloons the queue. Returning `429` at the API while internal workers retry endlessly still hammers the dependency.

### 15.2. Propagating Capacity Signals

Examples:
- Provider adapter reports low remaining quota.
- Queue age crosses warning threshold.
- Worker pool saturated.
- Circuit breaker `OPEN`.
- Catalog database connection pool exhausted.

Schedulers read these signals to throttle admission or defer jobs appropriately. Never propagate one generic `unhealthy` boolean across all capabilities.

### 15.3. Backpressure and User Experience

When rejecting or deferring:
- Explain which capability is constrained.
- Provide `Retry-After` if available.
- Preserve form drafts.
- Return the operation/request ID if durably accepted.
- Instruct users not to resubmit once accepted.
- Provide support paths for critical requests.

## 16. Isolating Worker Pools and Connection Pools

Queue isolation fails if workers still share a single connection pool or executor.

Inspect:
- Thread pools.
- Async executors/event loops.
- HTTP connection pools.
- Database connection pools.
- DNS resolver capacity.
- CPU/memory.
- File descriptors.
- Rate limiter state stores.
- Serialization/deserialization workers.

A slow provider call can hold connections or threads. Async I/O frees OS threads, yet still consumes sockets, memory, and concurrency permits. Async does not grant infinite capacity.

### 16.1. Avoid Unbounded Futures/Tasks

Never spawn an unbounded future/task per queued message in memory. Enforce bounded consumer prefetch, semaphores, and bounded internal queues.

### 16.2. Connection Pool Isolation

Separate pools for:
- Cloud provider.
- Git provider.
- Catalog database.
- Secret manager.
- Kubernetes API.

One slow endpoint must never drain the entire shared connection pool. Configure max connections, idle timeouts, acquisition timeouts, and leak detection.

## 17. Prioritizing Recovery and Cleanup

Under heavy backlogs, processing order affects safety.

Policy-driven priority order:
1. Credential revocation/security containment.
2. Reconciling `UNKNOWN` side effects.
3. Critical rollbacks/mitigations.
4. In-flight production workflows needing safe completion.
5. Standard provisioning/deployments.
6. Preview cleanup per TTL/risk.
7. Non-critical enrichment/bulk jobs.

This order is illustrative. Cleanup of an expiring high-risk resource may be critical while a new deployment waits. Base priority on business impact, data safety, deadlines, and dependencies.

Never let recovery queues breach provider quotas and worsen the incident.

## 18. Observability for Queues and Integrations

Dashboards must cover queues, workers, and dependencies together.

### 18.1. Queue Metrics

- Queue depth.
- Oldest message age.
- Enqueue rate.
- Dequeue/start rate.
- Completion rate.
- Consumer lag.
- Retry count.
- DLQ count/age.
- Expired jobs.
- Queue wait latency p50/p95/p99.

### 18.2. Worker Metrics

- Active workers.
- Busy/idle ratio.
- In-flight operations.
- Slot utilization.
- Processing duration.
- CPU/memory.
- Thread/event-loop saturation.
- Connection pool wait/usage.
- Lease expirations/redeliveries.
- Per-tenant concurrency.

### 18.3. Dependency Metrics

- Request rate.
- Latency p50/p95/p99.
- `429`/`5xx`/timeout rates.
- Circuit state.
- `Retry-After` intervals.
- Remaining quota if exposed by provider.
- Connection errors.
- Operation polling duration.
- Provider status.

### 18.4. Workflow Metrics

- End-to-end duration.
- Step duration.
- Deadline misses.
- Unknown outcomes.
- Partial successes.
- Cancellation requested vs verified.
- Task success rates.
- User-visible status freshness.

### 18.5. Metric Cardinality

Use bounded labels: provider class, operation type, queue, region group, priority, outcome, tenant tier. Never put service name, request ID, resource ID, email, or arbitrary error strings into metric labels. Use trace/log correlation for per-operation detail.

## 19. SLIs/SLOs and Alerting

| SLI | Definition | Signal |
|---|---|---|
| Queue wait latency | Time from enqueue to worker start | p95/p99 |
| Oldest message age | Age of oldest waiting message | Budget/deadline |
| Queue drain rate | Completions vs arrivals | Backlog trend |
| Workflow completion | Percentage of workflows meeting postconditions | By capability |
| Dependency latency | Provider response/operation time | p95/p99 |
| Retry amplification | Retry requests / original requests | Retry storms |
| DLQ rate | DLQ messages / total messages | Poison/failures |
| Deadline success | Workflows finishing within deadline | User experience |
| Isolation effectiveness | Whether independent queues degrade during a provider fault | Fault drills |
| Fairness | Service share across tenants/classes | Starvation/noisy neighbor |

### 19.1. Alert on Symptoms and Causes

- Queue age breaches deadline budget: page queue owner.
- Provider p99 and `429` spike: page integration owner.
- Worker pool saturated while provider latency is normal: inspect worker/runtime.
- Retry amplification surges: trim retry budget or open circuit.
- DLQ spikes on one schema version: investigate poison payload/consumer.
- Multiple independent queues gain age together: inspect shared dependencies.
- One tenant exceeds queue cap: throttle tenant and investigate abuse/noisy neighbor.

Do not page solely because queue depth rises briefly during a burst while age and throughput stay inside budget.

### 19.2. Per-Capability Dashboards

Dashboards should display:
- Service creation.
- Repository creation.
- Database provisioning.
- Kubernetes deployment.
- Secret binding.
- Catalog updates.
- Cleanup.
- Recovery.

Degraded integrations must map clearly to impacted capabilities rather than just showing a raw provider chart.

## 20. Async Status and Developer Messaging

Developers need to know whether their request was accepted, what it is waiting on, and whether they should take action.

| State | Message | User Action |
|---|---|---|
| `ACCEPTED` | Request recorded | Track request ID |
| `QUEUED` | Waiting for service capacity | Wait; do not resubmit |
| `THROTTLED` | Deferred under provider limits | Retry after stated time if not yet accepted |
| `RUNNING` | Executing current step | Monitor |
| `DEPENDENCY_DEGRADED` | Integration responding slowly | Check affected capability |
| `RETRY_WAIT` | Retrying per retry policy | Do not resubmit |
| `CIRCUIT_OPEN` | Temporarily pausing calls to failing dependency | Monitor or use independent capabilities |
| `UNKNOWN` | Side-effect outcome unverified | Do not submit new request |
| `NEEDS_ATTENTION` | Requires operator intervention | Open ticket/status details |
| `SUCCEEDED` | Postconditions verified | Proceed to use |
| `FAILED` | Terminal failure evidence recorded | Fix cause before new request |

### 20.1. Present Queue Wait Honestly

Display estimated wait only if backed by reliable data and label it an estimate. Otherwise show queue state and last updated timestamp. Never show fake percentage progress bars.

### 20.2. Do Not Blame Developers

Messages should explain:
- Which capability is affected.
- Which dependency is degraded (at a safe level of detail).
- Whether the request was accepted.
- Whether user action is needed.
- When the next update will arrive.
- Support owner/correlation ID.

Never expose provider credentials, account IDs, or internal stack traces.

## 21. Incident Response When Slow Integrations Spike Queue Backlogs

### Phase 1 — Triage

1. Identify affected queues/capabilities.
2. Compare queue age, arrival/completion rates, and worker saturation.
3. Measure provider latency, `429`/`5xx`/timeouts.
4. Check shared workers/executors/connection pools.
5. Determine tenant/resource scope and blast radius.
6. Declare an incident and appoint an incident commander.

### Phase 2 — Contain

1. Restrict admission for affected workloads.
2. Dial back concurrency to match provider quotas.
3. Open circuit breakers if failure thresholds trip.
4. Pause bulk/background jobs.
5. Reserve capacity for security/recovery actions.
6. Isolate queues/worker pools if shared contention persists.
7. Prevent bulk retries or replays.

### Phase 3 — Stabilize

1. Confirm provider recovery signals.
2. Run bounded `HALF_OPEN` probes.
3. Ramp concurrency up gradually.
4. Drain backlogs by priority/fairness.
5. Honor `Retry-After`.
6. Watch queue age and deadline misses.
7. Handle DLQ/poison messages separately.

### Phase 4 — Reconcile and Close

1. Locate `UNKNOWN`/partial workflows.
2. Reconcile provider operations/resources.
3. Prevent duplicate side effects.
4. Verify terminal postconditions.
5. Update developer statuses.
6. Confirm queue age and SLO recovery.
7. Record timeline, root cause, and follow-up actions.

## 22. Runbook: One Slow Provider Backs Up Queues

1. Identify provider, operation, account/region, and capability.
2. Compare p50/p95/p99 latency, `429`, `5xx`, and timeouts.
3. Inspect queue depth, oldest age, and enqueue/start/complete rates.
4. Inspect worker slots, connection pools, and semaphores.
5. Check whether other queues share resources.
6. Activate/tune circuit breakers per policy.
7. Lower concurrency and honor provider `Retry-After`.
8. Throttle admission for provider-dependent workloads.
9. Preserve queues/capacity for independent capabilities.
10. Pause bulk jobs and non-critical retries.
11. Reconcile `UNKNOWN` outcomes before retrying.
12. Once the provider recovers, run small probes.
13. Drain queues by cohort/priority and fairness.
14. Monitor retry amplification, DLQ, and deadline misses.
15. Verify workflow/resource postconditions.
16. Update status and announce incident closure.

## 23. Runbook: Draining Backlogs After Dependency Recovery

Never crank concurrency straight to maximum the instant a provider succeeds.

1. Confirm stable provider health across multiple probes.
2. Check quota/rate-limit resets.
3. Segment backlog by queue, tenant, age, and priority.
4. Prune expired/superseded jobs per policy.
5. Reconcile `UNKNOWN` operation outcomes.
6. Handle poison messages/DLQ separately.
7. Pick a canary cohort.
8. Step up worker concurrency incrementally.
9. Monitor provider p99/`429` and queue completion rates.
10. Enforce fairness so one tenant does not grab all capacity.
11. Keep reserved slots for recovery/critical tasks.
12. Halt ramp-up if latency/`429`/queue age degrade.
13. Verify terminal states and side effects.
14. Reopen normal admission only once backlogs fit within budget.

## 24. Testing Queue and Integration Resilience

| Test | Scenario | Expected Outcome |
|---|---|---|
| Slow provider | Latency jumps 10x | Dedicated queue backs up; independent queues keep moving |
| Provider `429` | Quota throttling | Honors `Retry-After`; zero retry storms |
| Provider `5xx` | Transient failures | Bounded backoff/jitter |
| Timeout-before-send | Request never reached provider | Retries same operation per contract |
| Timeout-after-create | Side effect ran, response lost | `UNKNOWN`, then reconciles without duplicates |
| Circuit open | Provider passes failure threshold | Halts normal calls |
| Half-open probe | Dependency partially recovers | Bounded probe concurrency |
| Worker saturation | Worker pool full | Admission/backpressure engages |
| Shared executor | Cloud jobs hold shared threads | Bulkhead prevents blocking Git/catalog queues |
| Connection pool exhaustion | Provider connections held | Pool isolation/acquisition timeouts |
| Queue capacity full | Queue hits max | Requests cleanly deferred/rejected |
| Noisy tenant | One tenant bursts heavily | Tenant caps/fairness shield other tenants |
| Priority starvation | Continuous critical jobs | Aging/minimum share protects standard jobs |
| Poison message | Payload always fails | Moves to DLQ after finite attempts |
| DLQ replay | Many messages replayed | Admission and rate controls enforced |
| Visibility timeout | Job outlasts lease | Heartbeat/fencing prevents concurrent duplicates |
| Worker crash after side effect | Crash before checkpoint | Idempotency/reconciliation catches up |
| Deadline expired | Job expires in queue | Avoids starting unnecessary side effects |
| Cancellation race | Cancel while provider runs | State reflects cancel requested/verified |
| Retry budget exhausted | Prolonged transient failures | `NEEDS_ATTENTION`/terminal per contract |
| Rate limiter outage | Coordinator unreachable | Fail-safe limit; never opens unlimited |
| Recovery capacity | Incident needs revoke/reconcile | Reserved capacity works |
| Queue ordering | Old event arrives late | State version blocks overwrites |
| Multi-region failover | Old consumer still active | Fencing stops split brain |
| Recovery ramp | Large backlog post-recovery | Canary and gradual ramp avoid re-overloading provider |

### 24.1. Testing Isolation Effectiveness

A key test:
1. Flood the cloud queue with cloud jobs.
2. Inject controlled latency into the cloud provider.
3. Simultaneously submit Git repository, catalog read/update, and secret metadata jobs.
4. Measure queue wait, completion, and worker utilization per pool.
5. Verify independent queues meet SLOs or degradation stays contained within the dependency graph.
6. Confirm shared databases/executors do not become a secondary bottleneck.

If all queues still slow down, bulkheads are incomplete; find the remaining shared dependency.

### 24.2. Testing Fairness

- Fire a burst from one tenant.
- Submit normal-priority requests from another tenant.
- Verify per-tenant caps and scheduler shares.
- Keep a high-priority queue continuously busy.
- Verify aging/minimum service shares.
- Verify tenants cannot elevate their own priority.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One queue and worker pool for all integrations | Head-of-line blocking | Queue/worker bulkheads |
| Raising concurrency when provider slows | Exceeds quotas, worsens latency | Bounded/adaptive concurrency |
| Unbounded queues | Unchecked memory/storage and backlog growth | Admission and capacity limits |
| Watching only queue depth | Misses long-waiting jobs | Queue age and wait latency |
| Overly long timeouts | Worker slots stay held | Per-dependency timeouts/deadlines |
| Overly short timeouts | False failures and retries | Calibrate to latency/provider contracts |
| Infinite retries | Retry storms | Retry budgets/backoff/jitter |
| Blind retries after timeouts | Duplicate resources | `UNKNOWN` + reconciliation |
| Overly wide circuit breaker scope | Blocks healthy capabilities | Scope to operation/provider failure domain |
| Circuit breaker lacking half-open | Never detects recovery | Bounded probing |
| Limiting concurrency only per pod | Aggregate concurrency breaches quotas | Distributed/global limits |
| Treating async as infinite | Sockets/memory still exhaust | Bounded tasks/connections |
| Missing tenant fairness | Noisy neighbors | Per-tenant caps/weighted scheduling |
| Priority without aging | Standard jobs starve | Aging/minimum shares |
| Unowned DLQs | Failed messages forgotten | DLQ SLA/owner/runbooks |
| Bulk-replaying entire DLQ | Repeat overload | Batching/rate/admission controls |
| ACKing before checkpoint | Lost work | Persist-before-ack |
| Insufficient visibility timeouts | Two workers process simultaneously | Heartbeats/fencing/idempotency |
| Arbitrary load shedding | Drops critical cleanup/revocation | Workload classification |
| Portal shows only a spinner | Users resubmit | Operation IDs and async status |
| Not measuring retry amplification | Blind to self-inflicted load | Track retry/original ratio |
| Maxing workers upon provider recovery | Recovery storm | Canary/gradual ramp |
| No reserved recovery capacity | Cannot revoke/reconcile in incidents | Dedicated recovery pool |
| Fault-testing only one dependency | Misses shared bottlenecks | End-to-end isolation tests |

## 26. Queue Resilience Design and Operations Checklist

Before onboarding an integration into the IDP, confirm:

1. **Dependency map:** which workflows/capabilities call the integration?
2. **Workload class:** interactive, critical, cleanup, bulk, or recovery?
3. **Queue isolation:** are queues/topics/partitions and worker pools separated?
4. **Bulkheads:** per-provider/account/region/operation limits?
5. **Tenant fairness:** queue caps, concurrency, rates, and quotas?
6. **Capacity:** arrival rate, service time, throughput, and headroom?
7. **Admission:** queue capacity, overload responses, and deadline feasibility?
8. **Timeouts:** connect/request/poll/connection-acquisition timeouts?
9. **Deadlines:** budgets propagated across workflow steps?
10. **Cancellation:** distinguishing cancel requested from side effect cancelled?
11. **Retries:** error classification, max attempts, duration, budgets, backoff/jitter?
12. **Idempotency:** stable keys and reconciliation for unknown outcomes?
13. **Circuit breakers:** scope, thresholds, `OPEN`/`HALF_OPEN`, and probes?
14. **Rate limiting:** token buckets/provider quotas and distributed enforcement?
15. **Load shedding:** prioritizing security/recovery and deferring appropriate workloads?
16. **Fairness:** preventing starvation/noisy neighbors?
17. **DLQs:** poison handling, owners, retention, and replay controls?
18. **Ack/leases:** persist-before-ack, visibility timeouts, heartbeats/fencing?
19. **Shared resources:** executors, connection pools, DBs, and event loops isolated?
20. **Observability:** queue age, worker saturation, provider latency, retries, DLQs?
21. **Developer UX:** `ACCEPTED`/`QUEUED`/`UNKNOWN`/`DEGRADED` and next actions?
22. **Incident runbooks:** contain, stabilize, drain, reconcile, and close?
23. **Resilience tests:** slow provider, `429`, timeout-after-side-effect, noisy tenant?
24. **Recovery:** backlog ramping and reserved capacity rehearsed?

### Applied Exercise: Slow Cloud Provider Jams Provisioning Queue

An IDP serves 40 engineering teams with a service creation workflow:
- Create repository via Git provider.
- Provision PostgreSQL via cloud API.
- Bind credentials via secret manager.
- Deploy workload to Kubernetes.
- Update service catalog and observability.

One morning, cloud API p95 jumps from 2 seconds to 90 seconds, `429`s surge, and some requests time out after the provider may already have created databases. The provisioning queue climbs from 50 to 8,000 jobs in 15 minutes. The worker pool has 40 slots, 35 of which are stuck waiting on the cloud API. Catalog and Git queues also stall due to a shared executor. Retry rates jump 6x. Several developers click Submit repeatedly because the portal shows only a spinner. Preview cleanup and credential revocation wait in the same worker pool.

Design:

**A — Diagnosis:** measure queue age, arrival/completion rates, worker saturation, provider p95/p99/`429`, connection pools, and shared executor bottlenecks.

**B — Blast radius:** build a dependency graph and classify affected capabilities/tenants/workloads.

**C — Isolation:** design queue/worker pools for Git, cloud provisioning, Kubernetes, secrets, catalog, cleanup, and recovery; identify shared resources to separate.

**D — Capacity:** set bounded concurrency per provider/account/region/operation, per-tenant caps, queue capacity, and reserved recovery slots.

**E — Timeouts/deadlines:** choose connect/request/poll timeouts, propagate workflow deadlines, and define cancellation semantics.

**F — Retries/circuits:** classify errors, retry budgets, exponential backoff/jitter, `Retry-After`, circuit breaker thresholds, and half-open probes.

**G — Admission/load shedding:** decide which jobs reject/defer, which take priority, and how to protect security/recovery and critical cleanup.

**H — Fairness/DLQ:** design weighted scheduling/aging, poison message handling, DLQ owners, and replay policies.

**I — Developer UX/observability:** define async states, do-not-resubmit messaging, queue/dependency dashboards, alerts, and SLIs.

**J — Incidents/testing:** write contain/stabilize/drain/reconcile runbooks and at least 20 fault-injection tests covering slow providers, `429`s, timeout-after-create, worker crashes, shared executors, noisy tenants, starvation, circuits, DLQs, and recovery ramps.

Deliverables must include a dependency map, queue topology, worker/concurrency matrix, timeout/deadline policy, retry/circuit/rate-limit config, load-shedding policy, fairness model, DLQ contract, dashboard/alert specs, incident runbook, and resilience test matrix. Success means that even when the cloud provider slows down, **Git/catalog and independent capabilities continue progressing, security/recovery actions retain capacity, backlogs do not grow unbounded, retries do not amplify load, and zero duplicate databases are created**.

**A slow integration should slow down only the workflows that genuinely depend on it.** When an IDP applies queue isolation, bounded concurrency, deadlines, retry budgets, circuit breakers, admission control, fairness, and per-capability observability, the platform absorbs dependency faults without turning a local bottleneck into a system-wide outage.
