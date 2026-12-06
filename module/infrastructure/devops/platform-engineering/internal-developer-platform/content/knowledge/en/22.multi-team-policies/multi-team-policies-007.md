# Preventing One Team from Exhausting Resources or Disrupting Other Teams

## 1. The Noisy-Neighbor Problem in an Internal Developer Platform

An **Internal Developer Platform (IDP)** is an internal product helping developer teams self-create services, provision resources, and deploy via **golden paths**. An IDP typically shares many components: API gateway, service catalog, policy engine, workflow workers, build runners, Kubernetes clusters, database platforms, artifact registries, observability backends, and cloud accounts.

Sharing cuts costs and speeds up capability delivery. Yet if one tenant or team can consume unbounded resources, it can slow down or block other teams using the same platform. That is the **noisy neighbor** problem.

Imagine a morning when three teams deploy concurrently:

- Team `checkout` runs a load test, creating hundreds of preview environments and scaling up databases.
- Team `fulfillment` needs to release an urgent production hotfix.
- Team `analytics` launches a heavy data-ingestion pipeline.

If all requests share one queue, one worker pool, and one provider account without limits, `checkout` may saturate all worker slots; `analytics` may fill storage or bandwidth; and `fulfillment` gets stuck waiting despite higher urgency. A team needs no malicious intent to trigger this: retry storms, CI loops, misconfigurations, or sudden traffic spikes suffice.

The lesson **"Preventing One Team from Exhausting Resources or Disrupting Other Teams"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It treats isolation and fairness as architectural requirements spanning control plane, workflows, compute, storage, network, provider APIs, and operations.

After this lesson, readers can:

1. Spot noisy-neighbor patterns in both the control plane and data plane.
2. Distinguish quotas, rate limits, concurrency limits, capacity reservations, and fair scheduling.
3. Design multi-level quotas across organization, product, team, service, and environment.
4. Select admission control, queue isolation, weighted fair sharing, backpressure, and bulkheads.
5. Contain a tenant's blast radius across Kubernetes, CI runners, workflow workers, databases, storage, and cloud APIs.
6. Design priority/preemption without destroying fairness or breaking active workloads.
7. Measure saturation, queue delay, throttling, starvation, and tenant-level SLOs.
8. Test resource contention, retry storms, dependency outages, and post-incident recovery.

> **Principle:** Every tenant must have a defined resource envelope and service level; a tenant may burst within its permitted capacity, yet must never monopolize shared capacity or degrade other tenants beyond committed thresholds.

## 2. Where Do Noisy Neighbors Appear?

Compute CPU and RAM are not the only points of contention. An IDP contains many finite resources, and any component can become a bottleneck even with spare compute.

| Resource | Noisy Behavior | Impact on Other Tenants |
| --- | --- | --- |
| API request capacity | A client retries or polls relentlessly | API latency spikes, valid requests throttled |
| Workflow worker slots | One team queues dozens of provisioning jobs | Other deployments/resource requests stall |
| Build runners | Long pipelines occupy runners | CI feedback and releases slow down |
| Kubernetes CPU/memory | Pod bursts or memory leaks | CPU throttling, evictions, node pressure |
| Pod count/IP addresses | Excessive preview workloads | Cannot schedule pods or allocate IPs |
| Storage/IOPS | Heavy DB or pipeline read/write load | Latency rises, volume/provider throttling |
| Network bandwidth | Large egress, artifact transfers, or replication | Reduced throughput, packet loss, or cost spikes |
| Database connections | A service opens unbounded connections | Pool exhausted, other tenants time out |
| Cloud provider API quotas | Many workers hit provider concurrently | HTTP 429s, slow ops on shared account |
| Queue partitions/visibility | One tenant floods messages | Consumer lag, rising message age |
| Catalog/search backend | Heavy queries or broad scans | Slow search, sluggish portal |
| Observability ingestion | Abnormal log/trace spikes | Ingestion lag, dropped telemetry, higher cost |
| Secrets/KMS API | Rotation or bootstrap storms | Provisioning and pod startup delayed |
| IP, load balancer, DNS quotas | Creating many endpoints at once | Cannot provision endpoints for other services |
| Human on-call capacity | Alert noise from one tenant | Critical incidents in other tenants missed |

### 2.1. Control Plane vs. Data Plane

The **control plane** orchestrates requests, policies, scheduling, provisioning, and state — e.g., API gateway, catalog, workflow engine, controllers, and deployment orchestrators.

The **data plane** handles live traffic and workloads: application pods, database queries, object storage, Kafka topics, network flows, and build artifacts.

A tenant can saturate the control plane without consuming much data-plane CPU: for example, submitting thousands of tiny operations, polling status non-stop, or triggering endless controller reconciliations. Conversely, a data-plane workload can exhaust IOPS while the control plane looks healthy.

Monitor both planes, applying quotas and isolation at the right layers.

### 2.2. Direct Contention vs. Indirect Contention

- **Direct:** two tenants share one CPU pool, queue, or API quota.
- **Indirect:** Tenant A's workload drives garbage collection, lock contention, cache eviction, or retries in a shared service, slowing Tenant B.
- **Dependency-chain:** one tenant exhausts KMS/provider APIs, leaving workflow workers blocked holding slots and congesting the shared queue.
- **Human:** alert noise or incident load occupies platform staff, delaying incident response for other tenants.

Putting quotas solely on final resources misses these cascading effects.

## 3. Fairness Does Not Mean Equal Division

If three teams share a 100-slot worker pool, splitting 33/33/34 is simple yet not always fair. Teams with heavy baseline load, bursty teams, and production-remediation workloads have different needs.

**Fairness** must reflect service contracts and organization-approved priorities, rather than giving every tenant identical numbers.

### 3.1. Concepts to Distinguish

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| Quota | How much may a tenant own/use at most? | Max 10 active previews per team |
| Rate limit | How many requests per time window? | 30 create requests/minute |
| Concurrency limit | How many operations run simultaneously? | Max 4 provisioning jobs |
| Reservation | What capacity is pre-held for a tenant/class? | 20 worker slots held for critical releases |
| Fair share | Under contention, how is available capacity divided? | Weighted share by tier |
| Priority | Which workloads go first when capacity is scarce? | Production incidents ahead of preview builds |
| Backpressure | When nearing saturation, how is ingress slowed? | Return 429/`Retry-After` or queue |
| Bulkhead | How to stop failures in one domain spreading? | Dedicated worker pool for production |
| Burst allowance | How far above baseline may a tenant temporarily burst? | Token bucket for brief spikes |
| Circuit breaker | When a dependency fails, how to stop piling load on it? | Pause provider calls as 5xx rises |

Systems typically combine multiple mechanisms. Quotas do not replace rate limits; rate limits do not stop one long operation from holding a worker slot; priority does not create extra capacity.

### 3.2. Weighted Fairness

Suppose a worker pool has 100 slots with tenant weights:

- `checkout`: 5
- `fulfillment`: 3
- `analytics`: 2

When all three have backlogs, weighted fair sharing targets roughly a 50/30/20 split. If `analytics` underuses its share, idle capacity can be lent out temporarily, provided other tenants retain minimum reservations or reclaim rules.

Weights express **distribution policy**, not a guarantee that a tenant holds exact proportions at every instant. Define minimum guarantees, maximum caps, burst rules, and preemption semantics.

### 3.3. Fairness Must Be Evaluated Over Time

A team may get fewer worker slots over 5 minutes yet balance out over 1 hour. If one workload continuously hogs borrowed capacity, other tenants suffer long-term starvation. Metrics must measure **queue wait, service share, and starvation windows** per tenant, not just cluster-wide average CPU.

## 4. Building Resource Models and Tenant Attribution

To enforce quotas and fairness, the platform must know who owns each resource or operation and which tenant receives usage/cost attribution.

### 4.1. Tenant Context Must Be Verified

Every operation needs a trusted context:

- Organization ID.
- Product tenant ID.
- Team ID.
- Service ID.
- Environment.
- Capability/resource class.
- Action and requested profile.
- Actor/workload identity.
- Logical resource ID and provider binding.

Never trust frontend-supplied `tenantId`. The backend must verify `principal → team → service → tenant` via authoritative sources. CI bots need explicit repo/environment grants.

### 4.2. Attach Ownership at Creation Time

Every resource should carry an immutable logical identity and owner metadata. Example:

~~~json
{
  "logicalResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "tenantId": "tnt-checkout",
  "teamId": "team-checkout-backend",
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "resourceClass": "managed-postgres",
  "costCenterId": "cc-checkout",
  "createdByOperationId": "op-710"
}
~~~

Illustrative metadata. Provider labels should be applied and verified; catalog projections are not sole proof of ownership. If provider resources lack owner tags, maintain trusted registry mappings and reconciliation loops.

### 4.3. Unowned Resources Are Risks

If a resource was manually created without a tenant binding, never guess its tenant from its name or last modifier. Place it in an unowned inventory state and require owner verification before counting quota, deleting, or transferring.

### 4.4. Measure Usage in the Right Units

CPU cores, API calls, and GiB cannot merge into one generic quota. Each resource class needs explicit units and semantics:

- CPU: cores or millicores, requested/used/limit.
- Memory: bytes/GiB, request/working set/limit.
- Storage: provisioned GiB, consumed GiB, IOPS, throughput.
- Network: bytes/s, packets/s, egress bytes.
- API: requests/second, requests/minute, concurrent calls.
- Workflow: active jobs, worker-seconds, queue depth.
- Database: connections, transactions/s, IOPS, storage.
- Preview: active environment count, age, cost estimate.
- Cloud provider: API operations per account/region/service.

Usage aggregation must state **windows**, sampling, delayed billing, and missing-data handling.

## 5. Multi-Level Quotas: Organization, Product, Team, Service, and Environment

Quotas can span multiple scopes. A team cannot exceed its team cap even if product capacity remains; a product cannot exceed the organization cap even if the provider account has headroom.

### 5.1. Quota Hierarchy Example

| Scope | Example Limit | Purpose |
| --- | --- | --- |
| Organization | 500 vCPU, 2 TiB pool storage | Protect total capacity |
| Product `checkout` | 120 vCPU, 500 GiB DB storage | Allocate product budget/capacity |
| Team `checkout-backend` | 40 vCPU, 10 active previews | Prevent one team from hogging the product |
| Service `checkout-api` | 20 vCPU, 5 preview instances | Bound a single service |
| Environment `production` | Max 8 replicas per profile | Bound blast radius |
| Provider account | Cloud API/service quotas | Respect upstream caps |

Requests must pass **all relevant quota scopes**. One scope may use a soft threshold while another uses a hard cap. The policy engine should report which quota ran short and next steps.

### 5.2. Hard Quotas vs. Soft Quotas

- **Hard quota:** rejects additional resources/usage above limit.
- **Soft quota:** triggers warnings, approval requirements, or policy-governed bumps.
- **Reserved quota:** capacity pre-allocated for a tenant or workload class.
- **Burst quota:** bounded temporary overage with reclaim conditions.
- **Provider quota:** upstream cloud/service limit; the IDP cannot raise it by editing a local ledger.

Never present a soft quota as a hard guarantee, nor enforce hard quotas from stale data without clear semantics.

### 5.3. Reservations Must Be Atomic

A common bug is reading usage, checking the limit, and then creating the resource. Two concurrent requests both see one slot free and both proceed.

Use **atomic reserve-if-capacity** in the quota ledger:

~~~sql
-- Illustrative SQL: transaction reserving one unit if capacity exists.
BEGIN;

UPDATE quota_counters
SET reserved_units = reserved_units + 1,
    version = version + 1
WHERE scope_id = :scope_id
  AND resource_class = :resource_class
  AND active_units + reserved_units + 1 <= hard_limit;

-- If affected_rows = 0, this scope has exhausted its quota.
-- Commit only if all required scopes reserve successfully.

COMMIT;
~~~

When reserving across organization, product, and team, use one consistent transaction or an idempotent reservation/compensation protocol. Never hold a reservation in one scope when another fails without cleanup/reconciliation.

### 5.4. Reservation Lifecycle

- **RESERVED:** capacity held for an in-flight operation.
- **ACTIVE:** resource verified to exist and occupying usage.
- **RELEASING:** cleanup requested, provider deletion not yet verified.
- **RELEASED:** resource confirmed absent by evidence.
- **UNCERTAIN:** provider timeout/unknown outcome, side effect unclear.

A `FAILED` operation does not automatically free quota. If the provider may have created the resource before timing out, observe-before-retry and reconcile actual state.

### 5.5. Multi-Dimensional Quotas

A team may have 10 vCPU free yet zero preview slots left; a tiny DB may use little storage yet exhaust connections. Set quotas by **resource class and bottleneck unit** rather than one aggregate number.

## 6. Rate Limits, Concurrency, and Queue Admission

These three protect different resources.

### 6.1. Rate Limits

Rate limits cap request counts per window — e.g., a token bucket allowing bursts of 20 requests refilling at 5 tokens/second.

- Fits create/delete APIs, catalog searches, status polling, and webhook delivery.
- Can scope by principal, tenant, route, and resource class.
- Should return `429` with `Retry-After` or quota metadata.
- Avoid global rate limits where one tenant throttles everyone.

Rate limits protect API ingress, yet one valid request can still spawn a long workflow holding capacity. Pair them with backend concurrency limits.

### 6.2. Concurrency Limits

Cap simultaneously executing operations:

- Max 4 DB provisioning jobs per team.
- Max 20 active builds per product.
- Max 2 concurrent production changes in an account.
- Max 10 in-flight cloud provider calls per service class.

Concurrency slots should be atomically reserved with leases/heartbeats and released upon terminal completion or verified handoff. If a worker crashes, lease timeouts and recovery must prevent both slot leaks and double execution.

### 6.3. Queue Admission

Not every request above concurrency limits must fail immediately. Operations can enter a queue when:

- The queue is bounded and tenant-attributed.
- Estimated wait is visible.
- TTLs/deadlines remain valid.
- The request has not yet caused side effects or locked expensive resources.
- Cancellation and expiry semantics are explicit.

If the queue is full, return `429`/`503` or an overload status with retry guidance. Never accept unbounded queues holding millions of waiting jobs.

### 6.4. Admission Decisions

An admission controller can check:

1. Valid identity/tenant/entitlement.
2. Valid request schema and supported capability.
3. Available hard quota/reservation capacity.
4. Rate/concurrency limits respected.
5. Queue budget available and deadline feasible.
6. Permitted priority class.
7. Dependencies/circuit breakers healthy enough to accept work.
8. Cost/approval/security guardrails met.

Outcomes can be `ACCEPT`, `QUEUE`, `THROTTLE`, or `DENY`, with reason codes and retry timing.

## 7. Fair Scheduling: Preventing One Tenant from Monopolizing the Queue

A single global FIFO queue is simple yet easily blocked at the head by one tenant's huge backlog. Scheduling needs awareness of tenant, class, priority, deadline, and estimated resource cost.

### 7.1. Per-Tenant Queues

A straightforward pattern:

- Each tenant or tenant class gets a bounded logical queue.
- The scheduler picks tenants using weighted round-robin or deficit round-robin.
- Each tenant has max in-flight jobs and backlog caps.
- Jobs may have priority within a tenant's queue without overriding cross-tenant fairness policies.
- A broken tenant queue does not stall consumer loops for other tenants.

### 7.2. Weighted Fair Queuing

Suppose the scheduler has 10 slots and weights `checkout=5`, `fulfillment=3`, `analytics=2`. Under contention across all three, the scheduler targets roughly 5/3/2 slots. Unused shares can be lent out under borrowing policies.

**Deficit round-robin** helps when job costs differ: creating a small namespace should not be equated with provisioning a 20-minute database. The scheduler grants deficit credits per round, dispatching jobs only when accumulated credits cover estimated cost.

### 7.3. Estimating Job Cost

| Job | Illustrative Cost Units |
| --- | ---: |
| Catalog metadata refresh | 1 |
| Create preview namespace | 2 |
| Build container image | 5 |
| Provision managed PostgreSQL | 12 |
| Create production network change | 15 |
| Delete database with retention checks | 10 |

Cost units are heuristics that need calibration against real duration/worker consumption. Poor estimates skew scheduling fairness; track prediction error and tune profiles.

### 7.4. Queue Isolation and Poison Messages

- One tenant's retries must not block shared queues/partitions forever.
- Use retry budgets, exponential backoff, jitter, and dead-letter queues.
- Separate permanent policy denials from transient provider failures.
- One malformed/poison message must not crash-loop consumers.
- Bound message size and payload expansion.
- Preserve correlation/tenant context across retries.

### 7.5. Do Not Let Polling Become the Main Workload

Portal/CLI clients may poll operation status every second for thousands of operations. Use long polling, server-sent events/webhooks, backoff, caching, and tenant rate limits. Isolate status-read capacity from provisioning write paths.

~~~mermaid
flowchart TD
    Ingress[Incoming tenant jobs] --> Admission[Admission and quota checks]
    Admission --> TenantQueues[Bounded per-tenant queues]
    TenantQueues --> Fair[Weighted fair scheduler]
    Fair --> Reserve{Critical capacity needed?}
    Reserve -->|Yes| Critical[Reserved production pool]
    Reserve -->|No| Shared[Shared worker pool]
    Shared --> Limits[Per-provider concurrency limits]
    Critical --> Limits
    Limits --> Execute[Execute and checkpoint]
    Admission -->|Overload| Pressure[Throttle or queue with retry guidance]
    Pressure --> TenantQueues
    Execute --> Observe[Measure service share and queue wait]
    Observe --> Fair
~~~

## 8. Bulkheads: Isolating Failure Domains

The **bulkhead pattern** partitions systems into compartments with dedicated resources or strict caps so failures/bursts stay contained.

### 8.1. Where to Place Bulkheads

- Separate worker pools for production changes vs. preview provisioning.
- Queue partitions or consumer groups by tenant class.
- Separate connection pools by tenant or workload class.
- API thread/connection pools separating interactive portals from background jobs.
- Build runners separating trusted release builds from untrusted PR builds.
- Storage classes and IOPS caps per workload.
- Kubernetes namespaces/node pools/priority classes by criticality.
- Cloud provider adapters with per-account/service semaphores.

### 8.2. Logical Isolation vs. Physical Isolation

| Level | Approach | When Appropriate |
| --- | --- | --- |
| Logical quota | Shared pool, max usage per tenant | Small, low-risk workloads |
| Queue isolation | Dedicated queues/partitions, shared workers | Avoid blocking behind another tenant's backlog |
| Pool isolation | Dedicated worker/connection pools | Workloads with differing execution profiles |
| Node/account isolation | Separate node pools or provider accounts | Critical workloads, security/capacity boundaries |
| Dedicated infrastructure | Dedicated clusters/databases/accounts | High risk or strict SLA/cost isolation |

Physical isolation raises costs and operational complexity. Choose based on blast radius, criticality, utilization, and provider capabilities — not merely because every tenant wants dedicated gear.

### 8.3. Bulkheads Do Not Guarantee Fairness Alone

A tenant with a dedicated worker pool may still share an upstream provider account quota and trigger 429s for others. Place caps on **every shared dependency** and monitor upstream headroom.

## 9. Priority, Preemption, and Workload Classes

Not all operations carry equal urgency. Production rollbacks outrank preview builds — yet if every tenant tags jobs `P0`, priority becomes meaningless.

### 9.1. Illustrative Workload Classes

| Class | Example | Priority | Policy |
| --- | --- | --- | --- |
| P0 Emergency | Authorized production containment/rollback | Highest | Dedicated pool/reserve, audit/break-glass |
| P1 Production delivery | Approved production releases | High | Guaranteed minimum capacity |
| P2 Standard provisioning | Creating staging DBs/services | Normal | Weighted fair share |
| P3 Preview/ephemeral | Preview environments, test resources | Low | Burst when capacity permits, TTL |
| P4 Batch/analytics | Bulk scans, non-urgent rebuilds | Low or deadline-based | Off-peak, throttled |

Priority must be assigned from **trusted policy context**, never freely taken from request bodies. CI bots cannot self-declare `P0`.

### 9.2. Preemption Has a Cost

Under capacity shortage, schedulers may preempt lower-priority work. Yet not every job can safely halt:

- Preview builds can cancel/retry.
- Batch jobs can checkpoint.
- Database migrations may be mid-step where stopping is unsafe.
- Production deploys may need rollbacks rather than killing workers.
- Already-created resources cannot be treated as disposable jobs.

Preemption policies must define **preemptible classes**, checkpoints, grace periods, compensation, and owners. Never delete live resources just to free slots.

### 9.3. Aging Against Starvation

Low-priority jobs waiting too long can gradually gain scheduling weight (aging), without bypassing safety gates or production reserves. Cap aging so priority tiers remain meaningful.

### 9.4. Reservations for Critical Workloads

Reserve a slice of worker capacity for production operations. When the production pool sits idle, other workloads can borrow spare slots; when critical backlogs arrive, the scheduler reclaims capacity from preemptible jobs or stops issuing new non-critical slots.

Specify:
- Reserve size.
- Who can use it.
- Borrowing conditions.
- Reclaim latency.
- Which workloads are preemptible.
- How unused reserved capacity is measured.

## 10. Backpressure and Overload Handling

Near saturation, accepting requests faster only inflates queues and lengthens latency. **Backpressure** throttles ingress so the system can recover.

### 10.1. Overload Signals

- Queue depth/oldest message age exceeding thresholds.
- Worker saturation or active slots near maximum.
- Rising provider 429/5xx responses.
- Exhausted database connection pools.
- API p95/p99 latency breaching SLOs.
- Memory pressure, event-loop lag, CPU throttling.
- Growing reconciliation lag.
- High error-budget burn rates.

### 10.2. Responses

- Return `429` with `Retry-After` to rate-limited tenants.
- Return `503`/overloaded when service-wide capacity is exhausted.
- Bounded queues displaying estimated wait.
- Reduce concurrency toward failing dependencies.
- Pause batch/preview jobs while preserving production capacity.
- Trip circuit breakers on sustained provider failures.
- Throttle status polling and background refreshes.
- Cancel/expire unstarted jobs past deadlines/TTLs.

### 10.3. Retry Storms

When a provider returns 429 and every worker retries 1 second later, load multiplies. Use exponential backoff, full jitter, retry budgets, and honor `Retry-After`. Retry only transient failures; policy denials, invalid inputs, and permission errors need input/authority fixes, not retries.

### 10.4. Never Mask Overload Behind Unbounded Queues

Infinite queues merely delay failures: users get `202` then wait hours while messages consume worker slots and storage. Bound queues by tenant/class, enforce TTLs, support cancellation, and expose estimated waits.

## 11. Quota and Scheduling Architecture Diagram

~~~mermaid
flowchart TD
    Client["Portal / CLI / CI / GitOps"] --> API["IDP API gateway"]
    API --> Identity["Verified identity + tenant context"]
    Identity --> Admission["Admission controller"]
    Admission --> Policy["Entitlement / priority / policy"]
    Admission --> Quota["Atomic quota ledger"]
    Admission --> Rate["Tenant rate + concurrency limits"]
    Admission --> Queue["Bounded per-tenant queues"]
    Queue --> Scheduler["Weighted fair scheduler"]
    Scheduler --> Pools["Bulkhead worker pools"]
    Pools --> Adapter["Scoped provider adapters"]
    Adapter --> Shared["Cloud / Kubernetes / DB / Registry"]
    Shared --> Observer["Usage and health observers"]
    Observer --> Ledger["Usage reconciliation"]
    Ledger --> Quota
    Observer --> Metrics["Tenant-level SLO and saturation"]
    Metrics --> Admission
~~~

This diagram illustrates logical responsibilities. Implementations may separate admission, quotas, and queues into services or keep them as modules inside one control plane. Either way, **quota reservations must be consistent, queues bounded, and provider adapters enforce per-dependency limits**.

## 12. Kubernetes: Resource Requests, Limits, and Isolation

Kubernetes offers primitives to prevent one workload from exhausting node capacity, yet CPU/memory limits alone do not guarantee tenant isolation.

### 12.1. Requests and Limits

- `requests.cpu`/`requests.memory`: amounts used by the scheduler for pod placement.
- `limits.cpu`: caps CPU time; pods face throttling when exceeded.
- `limits.memory`: exceeding causes OOM kills.
- `ephemeral-storage`: caps local ephemeral disk usage if configured.
- Pod count/resource quotas: limit object counts and total requests per namespace.

Requests set too low lead to scheduler overcommit and runtime contention; overly tight limits raise latency or cause OOMs. Size profiles from workload classes and telemetry.

### 12.2. Namespace ResourceQuota

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-checkout-quota
  namespace: checkout-staging
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    persistentvolumeclaims: "12"
    requests.storage: 500Gi
~~~

Illustrative example. `ResourceQuota` bounds a single namespace, not product/organization quotas or provider capacity. Teams spanning multiple namespaces require higher-level aggregation.

### 12.3. LimitRange and Admission

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: checkout-staging
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
      max:
        cpu: "4"
        memory: 8Gi
~~~

`LimitRange` sets default requests/limits and per-container bounds. Admission policies check privileged mode, `hostPath`, image sources, labels, namespace ownership, and resource profiles.

### 12.4. Node Pools and Taints/Tolerations

Separating node pools for production, general workloads, and batch reduces noisy neighbors. Taints/tolerations, node affinity, and topology spread control placement, yet verify actual capacity. If every workload carries tolerations for all nodes, isolation exists only on paper.

### 12.5. PriorityClass and Preemption

`PriorityClass` lets the scheduler prioritize critical pods. Prevent all teams from claiming high priority; admission policies must gate class usage. Preemption can disrupt running workloads, requiring PodDisruptionBudgets, graceful shutdowns, and workload safeguards.

### 12.6. Key Limitations to Remember

- Namespaces are not absolute security boundaries.
- CPU limits do not isolate all kernel, network, or storage contention.
- `ResourceQuota` does not cap external provider APIs or managed service capacities.
- Pod requests do not capture every burst accurately.
- Shared nodes remain vulnerable to noisy neighbors across caches, disk/network I/O, and kernel resources.

## 13. CI Runners and Workflow Workers

IDPs typically provision resources through async workflows and build pipelines. Without tenant attribution on runner/worker pools, one group can monopolize every slot.

### 13.1. Runner Pools

- Separate trusted release runners from untrusted pull-request runners.
- Cap concurrent builds per tenant/repository.
- Enforce max job durations, cancellation, and idle timeouts.
- Bound CPU/memory/disk/network per runner class.
- Apply quotas/retention to caches and artifact storage.
- Isolate secrets/credentials per repository/environment.
- Wipe workspaces post-job and avoid shared mutable caches.

### 13.2. Workflow Workers

Every job carries tenant ID, class, estimated cost, deadline, retry budget, and idempotency key. Schedulers must not dispatch purely FIFO.

Worker concurrency should enforce at least:
- Global cap protecting the worker process.
- Per-provider cap protecting upstream APIs.
- Per-tenant cap protecting fairness.
- Per-action cap for expensive resource classes.
- Reserved slots for critical recovery/production ops.

### 13.3. A Tenant Continuously Submitting Failing Jobs

Use per-tenant or per-capability circuit breakers/quarantines when failure rates cross thresholds. Never pause the entire workflow platform because one tenant sends invalid requests. Before quarantining, however, distinguish **tenant misconfiguration** from a provider outage hurting everyone.

### 13.4. Queue Visibility and Cancellation

Developers need to see:
- Whether a job is queued or running.
- Queue class/priority.
- Estimated wait (if reliable data exists).
- Whether the tenant concurrency limit is reached.
- Whether cancellation is possible.
- If canceled, which resources/quotas were already created.
- When to retry.

Never expose other tenants' backlogs or operation IDs.

## 14. Shared Provider APIs and Capacity Pools

Many cloud APIs enforce quotas per account, region, or service rather than per IDP tenant. The IDP must safely multiplex upstream limits.

### 14.1. Provider Token Buckets and Semaphores

Adapters can enforce:
- Rate token buckets per account/service/region.
- Semaphores capping concurrent provider calls.
- Per-tenant sub-limits.
- Global safety headroom to stay short of hard provider limits.
- Retry budgets and circuit breakers.
- Tiered queues by operation criticality.

If a provider account allows 100 calls/second and the platform spends all 100 on one tenant, other tenants still get throttled upstream. Preserve headroom and ration internally before hitting provider caps.

### 14.2. Capacity Reservations

For scarce resources (IP addresses, load balancers, GPUs, DB instances), pre-reserve pools or quotas by product. Reservations require owners, expirations, release semantics, and reconciliation.

### 14.3. Shared Dependencies Can Bottleneck the Entire Control Plane

If KMS or the secrets manager slows down, workers block holding concurrency slots. Use per-dependency semaphores, timeout budgets, bounded retries, and separate worker pools. Never let all jobs pile behind one shared dependency without bulkheads.

### 14.4. Multi-Account Partitioning

Splitting provider accounts/projects by environment, product, or risk tier shrinks blast radius and gives independent quotas. It adds networking, identity, cost allocation, inventory, and operational overhead — and splitting accounts alone does not create fairness if one global queue/worker pool serves them all.

## 15. Storage, Database, and Network Isolation

### 15.1. Storage

- Separate quotas for provisioned vs. consumed capacity.
- Cap IOPS/throughput where providers support it.
- Snapshot/backup concurrency limits.
- Lifecycles/retention for preview artifacts.
- Match storage classes to workload tiers.
- Monitor capacity fragmentation and volume attach limits.

A team can stay under its GiB cap while firing constant snapshots that saturate API/storage IOPS. Track both **control operations and data throughput**.

### 15.2. Databases

- Per-service/tenant max connection pools.
- Statement/query timeouts and workload groups where supported.
- Per-tenant schemas/roles/quotas per architecture.
- Limits on long-running transactions and connection storms.
- Separate read replicas/analytics workloads where needed.
- Provisioning/migration concurrency limits.

On a shared database, one tenant running massive table scans triggers lock/IO contention. Counting databases alone will not prevent this; add workload isolation and query/resource governance.

### 15.3. Networks

- Network policies and namespace isolation.
- Workload egress budgets/rate limits.
- Per-tenant load balancer/IP quotas.
- DNS query/record limits if shared services need protection.
- Monitoring connection tracking, NAT ports, and bandwidth.
- Separating bulk data transfers from critical control traffic.

Hard network bandwidth slicing per tenant is often impractical without CNI/provider support. Use workload classes, traffic shaping, dedicated endpoints, or capacity headroom instead.

## 16. Per-Tenant Observability: Measuring Saturation and Fairness

A dashboard showing green cluster-average CPU hides a single tenant suffering constant queue delays or throttling. Observe by **tenant, resource class, workload class, and dependency**.

### 16.1. Core Metrics

| Group | Metrics | Question |
| --- | --- | --- |
| Capacity | `allocatable`, `reserved`, `used`, `free`, `headroom` | How much real capacity remains? |
| Queue | `depth`, `oldest_age`, `wait_time`, `dispatch_delay` | How long do tenants wait? |
| Worker | `active_slots`, `saturation`, `duration`, `retries` | How long do jobs hold workers? |
| Quota | `active`, `reserved`, `limit`, `rejections` | Which quotas are tenants nearing or hitting? |
| Rate limit | `allowed`, `throttled`, `retry_after`, `burst_use` | Are requests throttled too often? |
| Fairness | `service_share`, `weighted_share`, `starvation_windows` | Do tenants get fair capacity shares? |
| Provider | `429/5xx`, `latency`, `concurrency`, `account_quota` | Is upstream the bottleneck? |
| Kubernetes | `cpu_throttling`, `memory_pressure`, `evictions`, `pending_pods` | Are workloads fighting on nodes? |
| Storage/DB | `iops`, `latency`, `connections`, `throughput`, `volume_queue` | Is one workload slowing the data plane? |
| Runtime | `readiness`, `error_rate`, `saturation`, `slo_burn` | Are workloads impacting service health? |
| Cost | `spend/forecast` by tenant and resource class | Is usage exceeding budgets or spiking abnormally? |

### 16.2. Measuring Fairness Rather Than Utilization Alone

A cluster running at 90% CPU looks efficient even if one tenant takes 80% and starves everyone else. Track:

- Actual tenant share vs. weighted fair share.
- p50/p95/p99 wait times by tenant and class.
- Preemption/throttling counts.
- Longest continuous intervals without dispatch while backlogged.
- Burst borrowing and reclaim durations.
- Whether minimum reserved capacity is honored.

You can use Jain's fairness index across peers with equal entitlements:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Values near 1 indicate even distribution, yet **do not by themselves prove true fairness** when tenants hold different weights or workload requirements. Normalize by entitlement/weight before comparing.

### 16.3. Tenant Attribution and Cardinality

Tenant IDs belong in logs/traces and dashboards, yet putting `operationId`/`resourceId`/`userId` into metric labels explodes cardinality. Stick to bounded labels like tenant tier, resource class, and workload class; use traces/logs with correlation IDs for deep debugging.

Dashboards and APIs showing tenant usage/cost require server-side authorization — never merely hide series in the frontend.

### 16.4. Freshness and Missing Telemetry

If a usage observer disconnects, never assume usage equals zero. Attach `lastObservedAt`, data source, sampling interval, and confidence. When telemetry is stale, admission can enforce conservative headroom or pause capacity increases based on risk tier.

## 17. SLOs and Error Budgets by Workload Class

An IDP should offer differentiated service levels by operation class. Preview creation can wait minutes; production rollbacks demand rapid response.

### 17.1. SLO Dimensions

- API admission latency.
- Time-to-queue and queue wait.
- Submit-to-start.
- Submit-to-ready per capability.
- Provisioning success rate.
- Recovery time after provider outages.
- Rate of operations throttled by tenant self-limits.
- Cross-tenant impact incidents.
- Runtime service SLOs for deployed workloads.

### 17.2. Illustrative SLO Examples

| Workload Class | Suggested SLO | Notes |
| --- | --- | --- |
| P0 recovery | 99% dispatched within 30s when reserved pool healthy | Does not guarantee provider finishes in 30s |
| P1 production delivery | 95% dispatched within 2m | Counts approved operations only |
| P2 standard provisioning | 90% started within 5m | By capability/resource class |
| P3 preview | 90% started within 10m | Can wait during capacity saturation |
| P4 batch | Completes before declared deadline | Off-peak preferred |

These figures illustrate how to frame SLOs, not universal benchmarks. Separate **dispatch latency** from **provider completion time**; conflating them wrongly blames the IDP for upstream outages.

### 17.3. Error Budgets and Fairness

If a tenant repeatedly exceeds its own quota, throttling that tenant is not necessarily a platform SLO failure. However, if the scheduler or a shared dependency causes another tenant to miss its SLO, that is a platform failure.

SLOs should include:
- Tenant-level views.
- Platform-wide views.
- Workload classes.
- Explicitly defined exclusions.
- Handling of degraded/unknown states.

### 17.4. Do Not Fake SLOs by Excluding Throttled Requests

Measuring SLOs solely on dispatched requests can show great latency even while a tenant is throttled 99% of the time. Track both **admission rejections/throttling** and end-to-end request experience.

## 18. Capacity Planning, Autoscaling, and Headroom

Autoscaling adds capacity under load, yet cannot solve every contention issue. If Tenant A creates unbounded workloads, autoscaling may simply inflate bills without shielding Tenant B.

### 18.1. Capacity Planning by Resource Class

Forecast:
- Baseline usage and peaks/bursts.
- Tenant growth and onboarding pipeline.
- Resource request/limit distributions.
- Queue throughput and job durations.
- Provider quotas and lead times for quota increases.
- Failure/retry amplification.
- Reserved production capacity.
- Maintenance, upgrades, and failure-domain losses.
- Cost budgets and unit economics.

### 18.2. Purposeful Headroom

Never run shared worker pools continuously near 100%. Headroom absorbs:
- Legitimate bursts.
- Production recovery.
- Node/worker failures.
- Rolling upgrades.
- Provider rate-limit fluctuations.
- Post-outage reconciliation backlogs.

Headroom can be allocated by class/tenant rather than left as an unowned shared sliver.

### 18.3. Autoscaling Does Not Replace Quotas

A team can autoscale from 10 to 100 pods without quotas, spiking bills and exhausting nodes/IPs. Enforce hard quotas/admission ahead of autoscalers; autoscalers only scale within granted node pools/accounts.

### 18.4. Scaling Out Can Overload Downstream Dependencies

Adding worker replicas increases concurrent provider API calls, database connections, and KMS requests. Pair autoscaling with **downstream concurrency caps** and per-dependency bulkheads, watching downstream bottlenecks rather than just worker CPU.

### 18.5. Failure-Scenario Capacity

Test what happens when:
- A node pool or availability zone drops.
- Provider API quotas shrink.
- Production worker pools surge.
- A region loses connectivity.
- Queues drain post-outage.
- Observability/KMS/database dependencies slow down.

Never promise every tenant full quota during severe failures if real capacity falls short. Define transparent degraded allocations and recovery priorities.

## 19. API Contracts for Quotas, Throttling, and Operation Status

Developers need to know whether requests were denied, queued, or accepted, how much capacity remains, and when to retry.

### 19.1. Request Example

~~~http
POST /v1/tenants/tnt-checkout/previews HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-pr-482-preview
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "preview",
  "profile": "preview-small",
  "ttlHours": 24
}
~~~

An accepted response may look like:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-820
Content-Type: application/json

{
  "operationId": "op-820",
  "status": "QUEUED",
  "queueClass": "P3_PREVIEW",
  "quotaReservationRef": "reserve-921",
  "estimatedWaitSeconds": 180
}
~~~

Show estimated wait only when backed by reliable forecasting; otherwise return queue state and update asynchronously. `202` confirms durable persistence, not resource readiness.

### 19.2. Throttle Response

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{
  "error": {
    "code": "TENANT_CONCURRENCY_LIMIT",
    "message": "Team has reached its concurrent provisioning limit.",
    "scope": "team-checkout-backend",
    "limit": 4,
    "current": 4,
    "retryAfterSeconds": 30,
    "suggestedAction": "wait-or-cancel-an-existing-operation"
  }
}
~~~

Never expose another tenant's usage or identity. For global overload, use `503` with retry guidance, separating tenant quota exhaustion from platform saturation.

### 19.3. Quota Status API

Expose:
- Current scope and limit.
- Active/reserved units.
- Remaining capacity if telemetry is fresh.
- Rate-limit reset/refill windows.
- Pending operations.
- Resource class and units.
- Freshness timestamp and source.
- How to request quota increases if permitted.

Never allow clients to edit usage counters or release reservations directly; ledger mutations require operation/audit authority.

### 19.4. Polling and Event Delivery

Prefer events/webhooks/long polling with backoff over relentless status polling. For webhooks, enforce retry budgets, signatures, delivery deduplication, and tenant isolation so one tenant's webhook storm never clogs event delivery for others.

## 20. Security: Fairness Must Not Weaken Tenant Isolation

Resource limits do not replace authorization and isolation. A fair scheduler dispatching jobs under global credentials still risks severe cross-tenant breaches.

### 20.1. Core Principles

- Derive tenant context from verified sources.
- Queue messages hold references only; workers load operations from authoritative stores.
- Never trust `tenantId`, priority, provider account, or resource ID from unverified messages.
- Scope workload identities by tenant/account/environment/action.
- Provider adapters verify ownership before destructive operations.
- Partition secrets, caches, and artifacts by access policy.
- Logs/traces never leak tenant payloads.
- Quota APIs never expose another tenant's sensitive usage.
- Scheduler metadata never allows callers to self-elevate priority.

### 20.2. Queue Poisoning and Tenant Spoofing

An attacker may craft messages claiming another tenant or `P0` priority. Consumers must verify signatures/sources, operation references, tenant bindings, and actions. Dead-letter queues also require ACLs and retention so tooling never leaks sensitive payloads.

### 20.3. Intentional Abuse vs. Accidental Bugs

One control plane handles both:
- Deliberate load generation.
- Misconfigured CI loops.
- Old SDK retry storms.
- Legitimate traffic spikes.
- Provider outages backing up queues.

Do not immediately ban a tenant without diagnosing root cause. Use thresholds, scoped quarantines, owner notifications, and appeal/escalation paths.

## 21. Incident Response When One Tenant Disrupts Other Teams

A runbook helps operators contain blast radius while keeping critical operations running.

### 21.1. Response Procedure

1. Identify the shared bottleneck: API, queue, worker, provider, storage, network, DB, or human on-call.
2. Identify tenants/workload classes exhibiting abnormal usage, retries, or latency.
3. Verify telemetry freshness and tenant attribution.
4. Apply rate/concurrency throttles to the offending source once evidence confirms.
5. Protect reserved capacity for production/recovery.
6. Pause or quarantine preemptible jobs caught in retry storms.
7. Open circuit breakers on failing dependencies.
8. Keep authorized cleanup/rollback paths functional.
9. Notify tenant owners and platform on-call via incident channels.
10. Recover gradually, draining queues under fair scheduling.
11. Reconcile post-incident quotas/resource usage.
12. Feed post-incident actions into templates, policies, SDKs, or capacity plans.

### 21.2. Avoid Quarantining the Wrong Tenant

If a provider account returns 429s to everyone, the tenant sending the most requests is not necessarily the root cause; the provider may have lowered quotas or a shared workflow may be retry-storming. Verify the **causal chain** before quarantining a tenant.

### 21.3. Quarantines Must Be Scoped and Time-Bound

Quarantine a specific tenant + action + resource class for a short window, recording reason, owner, start/end, affected ops, permitted recovery actions, and review. Never turn an incident throttle into a permanent denial.

### 21.4. Recovery Must Avoid Thundering Herds

When dependencies recover, never dump the entire backlog at once. Drain by tenant fair share, gradual rate ramp-up, and provider limits — otherwise recovery triggers a second outage.

## 22. Cost Allocation and Chargeback/Showback

Tenants need visibility into usage/costs to self-regulate. Yet inaccurate or lagging showback fuels disputes and bad quota decisions.

### 22.1. Tying Costs to Ownership

Use registry tenant/service/environment/cost-center metadata. When provider billing lacks clean tags, maintain resource ID mappings and transparent allocation rules.

### 22.2. Separating Actuals, Forecasts, and Reservations

- **Actual:** provider-recorded billing data with period and freshness.
- **Forecast:** projections built on usage/pricing assumptions.
- **Reservation:** capacity/projected cost held for operations.
- **Commitment:** contractually committed spend or reserved capacity.

Never mix or label forecasts as actuals. Billing lag needs `lastUpdatedAt`.

### 22.3. Budget Does Not Replace Fairness

A rich tenant cannot buy all shared worker slots under platform fairness policies. Conversely, a low-spend tenant running production recovery outranks batch jobs. **Budgets, priorities, and quotas are distinct policy dimensions.**

### 22.4. Showback Helps Developers Optimize

Break down spend by service, environment, and resource class, surfacing drivers like storage, egress, idle preview age, and database profiles. Suggest cleanup or resizing, yet never auto-delete data-bearing resources.

## 23. Multi-Tenant Data Stores and Observability Backends

Shared databases for catalogs, operations, or telemetry can also become noisy-neighbor hotspots.

### 23.1. Database Isolation

- Per-tenant query budgets or workload groups where DB supports them.
- Per-service connection pool caps.
- Query timeouts and statement resource governance.
- Indexing/partitioning aligned with access patterns.
- Pagination and result-size caps.
- Background maintenance windows.
- Read/write separation when warranted.
- Splitting hot tenant partitions or sharding once supported by evidence.

### 23.2. Queues and Event Stores

- Tenant-aware partitions/keys.
- Bounded retention and payload sizes.
- Isolated consumer groups.
- Backpressure and max in-flight messages.
- DLQ quotas and replay controls.
- Monitoring partition hot-keys.

One tenant can create a hot partition even at modest aggregate throughput. Inspect per-key distributions, not just total message rates.

### 23.3. Observability

Log/trace volumes spike multiples during incidents. Enforce per-tenant ingestion budgets, sampling, retention classes, and emergency telemetry reserves. Never drop mandatory security/audit events because another tenant spammed debug logs.

### 23.4. Cache Isolation

Heavy queries from one tenant can evict another tenant's cache entries. Consider per-tenant cache quotas, partitioned cache keys, TTLs, admission/eviction policies, and protection for hot shared metadata. Caches are never sources of truth for authorization/quotas.

## 24. Testing Fairness and Isolation

Unit-testing a quota check does not prove one tenant cannot disrupt others. Test schedulers, provider adapters, queues, and observed impact.

### 24.1. Test Matrix

| Scenario | Expected |
| --- | --- |
| Tenant A sends burst create requests | A's rate/concurrency limits engage |
| Tenant B holds normal backlog | B still receives minimum fair share |
| A's queue fills | A hits backpressure; B unblocked |
| One tenant emits poison messages | Routed to DLQ/quarantine; other consumers proceed |
| Provider 429 | Adapter backs off, keeps headroom, no retry storm |
| Worker A dies mid-operation | Lease recovery prevents leaks/double consumption |
| Two requests vie for last quota slot | Single atomic reservation |
| Tenant spoofs `tenantId` | AuthZ/ownership check denies |
| Caller self-sets `P0` priority | Admission rejects/normalizes |
| Preview workload bursts | Production reserved pool untouched |
| Shared DB connection storm | Per-tenant pool caps shield others |
| Debug log burst | Audit/security ingestion keeps capacity |
| Autoscaler scales out | Downstream provider concurrency stays capped |
| Tenant quarantined | Recovery actions and other tenants continue |
| Provider outage recovers | Fair queue drain, no thundering herd |
| Usage observer stale | Never shows false remaining quota |
| Unowned resource | Never auto-attributed to quota or deleted |
| Over cost budget | Safe cleanup paths remain open |

### 24.2. Contention Load Testing

Run at least three concurrent workloads:
- Tenant A: brief 10x normal burst.
- Tenant B: steady traffic within normal SLO.
- Tenant C: production-like urgent operations.

Measure queue wait, submit-to-start, throughput, throttles, fair shares, and provider API usage. Verify B/C stay within degradation budgets during A's burst.

### 24.3. Comparing Against Baseline

Go beyond pass/fail: compare:
- p95/p99 latencies before and during bursts.
- Throughput of well-behaved tenants.
- Queue starvation windows.
- Provider 429s and retry amplification.
- CPU/memory/IOPS saturation.
- Autoscaling cost spikes.
- Post-burst recovery duration.

### 24.4. Chaos Scenarios

- Kill worker pools.
- Slow provider APIs.
- Drop queue consumers.
- Saturate one tenant's DLQ.
- Exhaust a storage class.
- Pause usage observers.
- Simulate node-pool loss.
- Trigger SDK retry storms.
- Revoke a tenant workload identity.
- Fail policy/quota authorities.

Every drill requires explicit blast radius, stop criteria, and cleanup; never run destructive chaos in production without approval/runbooks.

## 25. End-to-End Scenario: Checkout Saturates the Queue

### 25.1. Context

An IDP serves three tenants:

- **checkout:** 10 team services, frequent preview deployments.
- **fulfillment:** critical production workloads, fewer operations, tight deadlines.
- **analytics:** batch pipelines and catalog scans.

A shared provisioning pool has 30 workers and a provider account quota of 50 calls/second. Initially, all operations land in one FIFO queue.

A buggy pull-request automation makes `checkout` fire 400 preview requests in 3 minutes. Each request hits the catalog, reserves quota, creates a namespace, builds an image, sets up ingress, and updates status. The queue balloons; parallel workers hit provider 429s. Retries without jitter compound the backlog. `fulfillment` needs a production rollback, yet its operation sits behind hundreds of preview jobs.

### 25.2. Investigation

Metrics reveal:
- `checkout` holds most of the queue depth and active worker slots.
- Provider 429s spiked once concurrency passed the account cap.
- `fulfillment` queue wait breached SLO.
- `analytics` status polling climbed, though it was not the primary cause.
- Several `checkout` preview requests expired past TTL before even dispatching.

### 25.3. Containment Measures

1. Cap `checkout` preview create rates and active concurrency.
2. Cancel unstarted preview jobs already past deadlines/TTLs.
3. Set provider adapter semaphores below upstream quotas to maintain headroom.
4. Enable jittered exponential backoff and retry budgets.
5. Route production recovery into a reserved worker pool.
6. Adopt per-tenant queues and weighted fair scheduling.
7. Reduce status polling in favor of event-driven updates.
8. Quarantine the buggy automation on the offending repo rather than locking all of `checkout`.
9. Drain backlog by fair share once the provider stabilizes.
10. Reconcile quotas and clean up half-created previews.

### 25.4. Post-Incident Design Improvements

- Golden-path previews carry batch/concurrency caps.
- CI bots enforce per-repository rate limits.
- Bounded queues by tenant/workload class.
- Provider adapters enforce per-account rates/semaphores.
- P0/P1 priorities granted strictly via policy/approval.
- Reserved production capacity with explicit reclaim rules.
- Alerts on per-tenant queue wait and starvation.
- Pre-dispatch preview expiry checks.
- Retry-storm protections in SDKs and workers.
- Notifications and automation-fix guidance sent to tenant owners.

### 25.5. Expected Outcome

`checkout` continues creating previews within quotas and fair share; `fulfillment` preserves its production recovery lane; `analytics` polling does not stall the catalog; provider quotas stay within safe margins; post-incident backlogs drain cleanly.

## 26. Architecture Exercise: Multi-Team Fairness in an IDP

**Context:** Northstar Retail has tenants `checkout`, `fulfillment`, and `analytics`. The IDP shares a staging Kubernetes cluster, two production provider accounts, 30 workflow workers, shared CI runners, an artifact registry, and an observability backend. Tenants hold dedicated quotas/budgets. `checkout` runs many previews; `fulfillment` needs fast production deployments; `analytics` runs long batch jobs.

### 26.1. Requirements

1. One tenant must not exceed hard quotas or drain the entire shared worker pool.
2. Production rollbacks receive reserved capacity and priority.
3. Preview workloads can burst when capacity permits, bound by TTL and caps.
4. Provider API rate limits cannot be monopolized by one tenant.
5. One repository's CI jobs cannot saturate the runner pool.
6. Database connection storms must be contained.
7. Queue backlogs are bounded and tenant-attributed.
8. Usage/costs attribute accurately by tenant/service/environment.
9. Unowned resources are inventoried and reconciled.
10. Portal/CLI display throttle reasons, queue status, and next actions.
11. Autoscaling respects downstream caps.
12. Tenant quarantine never blocks authorized cleanup or recovery.

### 26.2. Tasks

1. Map control-plane and data-plane resources.
2. Define a quota hierarchy across organization/product/team/service/environment.
3. Choose rate limits, concurrency limits, and burst allowances per workload class.
4. Design a weighted fair scheduler and minimum reserved capacity.
5. Classify which jobs are preemptible, checkpointable, or unsafe to interrupt.
6. Place bulkheads across workers, CI runners, DB pools, and provider adapters.
7. Define backpressure/`429`/`503` responses and retry budgets.
8. Configure Kubernetes `ResourceQuota`/`LimitRange`/`NodePool`/priority classes.
9. Set downstream caps on autoscaling.
10. Design tenant attribution, quota ledgers, and reconciliation.
11. Establish tenant-level SLOs and fairness metrics.
12. Simulate a `checkout` burst and prove `fulfillment` stays within its degradation budget.
13. Write a runbook for provider 429s and retry storms.
14. Propose a post-outage queue-draining plan avoiding thundering herds.

### 26.3. Solution Guidelines

- Admission verifies actor/tenant and reserves multi-level quotas prior to side effects.
- Per-tenant queues + weighted fair scheduler eliminate FIFO head-of-line blocking.
- Dedicated worker pools/priority reserves shield production recovery.
- Per-provider token buckets/semaphores maintain upstream headroom.
- Preview TTLs and pre-dispatch cancellations drop expired jobs before execution.
- Kubernetes quotas and node pools bound data-plane workloads.
- Connection pools/workload groups contain shared DB contention.
- Usage observers reconcile actual state; unknown never equals zero.
- Quarantines target only offending tenant/action pairs with expiry and recovery paths.
- SLOs measure throttling and queue wait alongside dispatched-job latency.

## 27. Game Day: One Tenant Bursts While the Provider Throttles

### 27.1. Hypothesis

"When Tenant A spikes load, Tenants B/C still receive their minimum fair shares and production recovery meets its SLO; when providers return 429s, the IDP backs off, caps concurrency, and drains backlogs safely."

### 27.2. Preparation

- Staging/test tenants A, B, and C with separate identities.
- Small workload profiles and capped spend.
- Tenant-level queue, worker, provider, and Kubernetes metrics enabled.
- Stop conditions defined if cross-tenant impact exceeds thresholds.
- On-call, rollback, and cleanup plans prepared.
- Zero production customer data.

### 27.3. Steps

1. Run steady baseline load for Tenants B/C.
2. Spike Tenant A preview requests 10x for a bounded interval.
3. Observe admission rates, quota reservations, and queue fairness.
4. Inject provider 429s/latency in the test adapter.
5. Verify retry budgets, exponential backoff, and circuit breakers.
6. Submit a production-like recovery operation for Tenant C.
7. Confirm reserved pool/priority dispatch.
8. Pause a worker and verify lease recovery.
9. Fill Tenant A's dedicated queue/DLQ; verify B/C keep progressing.
10. Sever the usage observer; verify quota displays `stale`/`unknown`.
11. Restore the provider; drain backlogs respecting fair shares and headroom.
12. Reconcile resources/usage, clean up previews, and cross-check costs.
13. Capture post-game-day improvements for limits, schedulers, and golden paths.

### 27.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Atomic quotas | Hard caps hold under concurrent load |
| Tenant fairness | B/C keep minimum shares and SLO queue waits |
| Production recovery | Reserved dispatch meets target latency |
| Provider protection | 429s/retries cause no amplification storms |
| Bulkheads | A's queue/DLQ does not stall B/C |
| Cancellation | Expired previews are not blindly dispatched |
| Recovery | Drains ramp gradually without thundering herds |
| Attribution | Usage/costs map cleanly to tenant/resource |
| Stale data | Observer outages never show fake remaining quota |
| Audit | Admission, scheduling, throttling, provider, and cleanup correlated |

## 28. Anti-Patterns to Avoid

### 28.1. One FIFO Queue for All Tenants

One tenant's large backlog blocks everyone else. **Use tenant-aware queues and fair scheduling.**

### 28.2. Aggregate Quotas Only

Teams retain CPU while exhausting IPs, DB connections, or provider API quotas. **Scope quotas by resource class and bottleneck unit.**

### 28.3. Rate Limiting Only at the API

One valid request spawns a long workflow holding worker slots. **Add concurrency, queue, and provider limits.**

### 28.4. Caller-Supplied Priorities

Every CI job marks itself `P0`. **Assign priority strictly from trusted policy context.**

### 28.5. Preempting Every Low-Priority Workload

Interrupts migrations mid-flight or corrupts state. **Classify preemptible jobs, checkpoints, and compensation.**

### 28.6. Unbounded Autoscaling

Tenant bursts spike bills and drain upstream quotas. **Pair autoscaling with quotas/admission and downstream caps.**

### 28.7. Retrying Immediately After Provider 429s

Triggers retry storms. **Enforce exponential backoff, jitter, and retry budgets.**

### 28.8. Unbounded Queues

Returning `202` for jobs waiting hours. **Bound queues, enforce TTLs, cancellation, and estimated waits.**

### 28.9. Releasing Quota When Operations Mark `FAILED`

The provider resource may still exist. **Use reservation lifecycles and provider reconciliation.**

### 28.10. Treating Namespaces as Complete Isolation

Shared nodes, networks, storage, and provider APIs still contend. **Apply defense in depth across dependencies.**

### 28.11. Dashboards Showing Only Cluster Averages

Tenants starve while average utilization looks green. **Measure fairness and latency per tenant/class.**

### 28.12. Quarantines Without Expiration

Temporary incident throttles become permanent denials. **Attach scope, reason, expiry, and review.**

### 28.13. Cost Budgets Dictating All Priorities

Rich tenants monopolize production slots. **Keep budgets, quotas, priorities, and service classes distinct.**

### 28.14. Treating Observer Outages as Zero Usage

Admission keeps accepting past hard limits. **Use freshness, conservative headroom, and `UNKNOWN`.**

## 29. Anti-Noisy-Neighbor Review Checklist

1. Is tenant/resource ownership verified on the backend?
2. Are control-plane and data-plane bottlenecks inventoried?
3. Do quotas span organization/product/team/service/environment?
4. Are resource classes and units explicitly defined?
5. Do hard/soft/reserved/burst quotas have distinct semantics?
6. Are quota reservations atomic and idempotent?
7. Are actual and reserved usage tracked separately?
8. Are rate limits scoped by tenant/route/resource class?
9. Are concurrency limits scoped by tenant/action/provider?
10. Are queues bounded and tenant-attributed?
11. Does the fair scheduler enforce weights and minimum shares?
12. Are borrowing and reclaim rules explicit?
13. Are priorities assigned strictly from trusted policies?
14. Does preemption support checkpoints, grace periods, and compensation?
15. Does production recovery hold reserved capacity?
16. Are bulkheads placed across workers, runners, DB pools, and adapters?
17. Do provider APIs have headroom, semaphores, and retry budgets?
18. Are Kubernetes `ResourceQuota`/`LimitRange`/`NodePool`/Admission configured?
19. Do storage/IOPS/network/connection pools have isolation?
20. Does autoscaling enforce downstream caps and budgets?
21. Do status polling and webhooks enforce backoff/rate limits?
22. Do usage observers enforce freshness and reconciliation?
23. Do per-tenant metrics capture queue wait, fairness, and starvation?
24. Do SLOs account for throttling and admission experience?
25. Do incident runbooks include scoped quarantines and recovery paths?
26. Does post-outage queue draining avoid thundering herds?
27. Is cost attributed accurately by tenant/resource?
28. Are unowned resources handled safely?
29. Have cross-tenant abuse, retry storms, and dependency outages been tested?
30. Is there proof that Tenant A bursts do not push Tenants B/C past degradation budgets?

## 30. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, preventing one team from exhausting resources or disrupting others demands **isolation, fairness, and capacity governance spanning both control plane and data plane**. Quotas cap total usage; rate limits protect ingress velocity; concurrency limits and bounded queues protect running/pending work; fair schedulers allocate capacity by weight; bulkheads isolate failure domains; backpressure and retry budgets let systems recover under overload.

A pragmatic architecture follows: **verified tenant attribution → atomic quota reservation → rate/concurrency admission → bounded per-tenant queues → weighted fair scheduling → workload-specific bulkheads → scoped provider/Kubernetes limits → usage reconciliation → tenant-level SLOs and incident response**. Autoscaling, priority, and preemption help only when paired with clear bounds, entitlements, and semantics — they never replace quotas or downstream protections.

The goal is neither leaving pools idle nor splitting everything equally. The goal is **maximizing capacity efficiency while honoring committed service levels**, ensuring one tenant's burst or failure stays contained, and helping developers understand why requests queue or throttle and how to recover. When fairness is measured per tenant and validated under contention loads, an IDP can safely serve many teams on shared platforms while preserving reliability and self-service speed.
