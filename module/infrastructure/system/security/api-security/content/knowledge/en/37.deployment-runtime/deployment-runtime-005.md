# Autoscaling Does Not Bypass Quota

Autoscaling allows a service to increase or decrease the number of instances based on load. When traffic spikes, the system can spin up additional pods, VMs, or workers to expand processing capacity. However, increasing the number of instances does not mean quotas for tenants, API keys, databases, message brokers, or external providers increase along with them.

A common design mistake is placing quota counters inside each individual process. If each pod allows a client to send 100 requests/minute, a deployment with 5 pods can inadvertently allow roughly 500 requests/minute when traffic is distributed evenly. Scaling out effectively raises the limit without any decision to grant extra quota. Conversely, if multiple pods call a third-party API capped at 100 requests/second across the whole account, adding workers can exceed the provider quota, trigger widespread `429` responses, and amplify retries.

**Quotas must be defined by business scope and the protected resource, independent of replica count.** Autoscaling changes system capacity; quotas govern how much resource an actor/tenant/service is allowed to consume. Both mechanisms must coordinate so the system scales capacity while preserving limits, fairness, costs, and security policies.

## 1. Distinguishing Capacity, Rate Limit, Quota, and Concurrency

These concepts are related but cannot substitute for one another:

| Concept | Question | Example |
|---|---|---|
| Capacity | How much load can the system handle right now? | One pod steadily handles 300 requests/second |
| Autoscaling | When and by how many instances should we scale up/down? | HPA scales from 3 to 8 pods when CPU is high |
| Rate limit | What request rate is permitted within a window or token bucket? | One tenant capped at 60 requests/second |
| Usage quota | What is the total allowed consumption over a period? | 100,000 reports/month |
| Concurrency limit | How many simultaneous tasks may run? | At most 20 exports processing concurrently |
| Resource budget | How much resource may a single operation consume? | Up to 500 MB or 30 seconds of processing |
| Provider quota | How much consumption does an external service permit? | Email sending account capped at 50 messages/second |

Autoscaling adjusts capacity only. It does not automatically upgrade a tenant's plan, API key quota, database limits, cloud account quotas, or provider limits.

A single endpoint may require multiple controls simultaneously: a per-user rate limit, a per-tenant usage quota, a concurrency limit per job type, and a global limit per provider. Relying on a single requests/second number leaves the system vulnerable to abuse via resource-intensive requests.

## 2. Why Per-Instance Quotas Multiply on Scale-Out

Suppose each instance maintains an independent counter:

~~~text
Limit per pod: 100 requests/minute
Current pod count: 2
Total requests potentially accepted: ~200 requests/minute

Scale-out to 6 pods:
Total requests potentially accepted: ~600 requests/minute
~~~

If a load balancer distributes requests across pods, the same caller can hit different counters. Sticky sessions do not fully solve this because pods can change, clients can open multiple connections, and the autoscaler can create new replicas.

For periodic quotas, the problem is even clearer:

~~~text
Each pod allows 1,000 tasks/day
3 pods can accept ~3,000 tasks/day
8 pods can accept ~8,000 tasks/day
~~~

The configured limit is 1,000, yet the effective limit depends on pod count. This makes the quota unstable and exploitable by driving up traffic to trigger scale-out.

Local limiters remain useful for protecting individual processes from bursts or local overload. However, they should serve only as a supplementary protection layer. Quotas enforced across an entire tenant/client/service must use shared state or controlled budget allocation.

## 3. Scoping Quotas Correctly

Before implementing, determine who or what resource is being limited:

| Scope | Suggested identifier key | Purpose |
|---|---|---|
| Global service | service + environment + operation | Protect overall capacity and downstreams |
| Tenant | verified tenant ID + operation | Maintain fairness across customers |
| User | authenticated subject + operation | Prevent one user from exhausting tenant quota |
| API client/key | client ID or key reference | Constrain specific integrations |
| Endpoint | route template + method | Protect sensitive or expensive endpoints |
| Resource/object | tenant + object + action | Limit operations on a single resource |
| Provider credential | provider account/key reference | Stay within third-party provider quotas |
| Queue/worker pool | queue + job type | Bound backlog and running jobs |

Never use raw API keys or access tokens as Redis keys, metric labels, or log fields. Use verified principal IDs/client IDs or controlled fingerprints. Tenant IDs must come from server-side tenant context, never trusted directly from request headers/bodies.

A single request may require checking multiple buckets at once: user bucket, tenant bucket, endpoint bucket, and global provider bucket. Allow the request only if all mandatory buckets have sufficient budget. Consuming multiple buckets must be atomic or use reservation/compensation to avoid deducting from one bucket without deducting from the rest.

## 4. System-Wide Rate Limits Must Be Independent of Pod Count

A common implementation uses distributed counters or a shared quota service:

~~~mermaid
flowchart TD
    C[Client] --> G[API Gateway / Application]
    G --> I[Resolve authenticated identity and tenant]
    I --> L[Shared quota / rate-limit service]
    L -->|Allowed| A[Application handler]
    L -->|Exceeded| R[429 response]
    A --> D[Downstream services]
    H[Autoscaler] --> P[More or fewer application pods]
    P --> G
    L --> S[(Shared atomic quota state)]
~~~

When pods scale from 2 to 10, all pods continue referencing the same quota state. Every request consumes budget against the resolved tenant/client/global key. Replica count does not alter granted quotas.

Common implementation options:

- Redis or datastores supporting atomic operations/scripts.
- Dedicated rate-limit/quota services.
- API gateways with global/distributed rate-limit backends.
- Distributed lease/token allocation with budgets pre-partitioned to instances.
- Database transactions for long-term quotas or reconcilable usage.

Choose based on latency, throughput, consistency, availability, and accuracy requirements. Local in-memory counters are simple and fast, but insufficient as the source of truth for system-wide quotas across multiple replicas.

## 5. Distributed Limiters and Atomic Operations

If multiple pods read and then write a counter using read-modify-write, they can simultaneously observe remaining budget and accept requests past the limit. Checking and consuming quota must be atomic.

Token bucket logic example:

~~~text
atomic consume(key, now, cost):
    state = load(key)
    elapsed = max(0, now - state.updatedAt)
    tokens = min(capacity, state.tokens + elapsed * refillRate)

    if tokens < cost:
        save(key, tokens, now)
        return DENY with retryAfter

    save(key, tokens - cost, now)
    return ALLOW
~~~

In Redis, the entire logic can execute inside a Lua script or appropriate atomic primitives. Never split into separate `GET` and `SET` commands when requests run concurrently. Keys need appropriate TTLs so state does not persist indefinitely; TTLs must not discard active remaining quotas prematurely.

Across multiple buckets, check and consume in a single atomic transaction/script if all state lives in the same supporting store. If buckets span separate systems, use reservations with IDs, timeouts, and compensation; never return `ALLOW` before mandatory limits have been reserved.

Clocks across nodes can drift. Prefer timestamps determined by the quota store or algorithms resilient to clock skew; never allow backward clock jumps to over-refill tokens.

## 6. Choosing Algorithms by Quota Type

| Algorithm | Behavior | Best fit |
|---|---|---|
| Fixed window | Counts requests inside fixed intervals | Simple per-minute/hour/day quotas; can burst at window boundaries |
| Sliding log | Stores timestamps of each request in a sliding window | High accuracy but higher storage/operation cost |
| Sliding window counter | Combines current and previous windows | Smoother approximation with moderate cost |
| Token bucket | Supports burst capacity and steady refill | Common API rate limiting |
| Leaky bucket | Processes at a steady drain rate | Smoothing load to downstream dependencies |
| Semaphore/concurrency counter | Bounds actively running tasks | Exports, reports, payments, or provider calls |
| Usage ledger | Accumulates periodic usage and reconciles | Monthly quotas, credits, job counts, or storage capacity |

Do not use token buckets for every quota type. A quota of 100,000 tasks/month requires a periodic usage ledger; a limit of 10 concurrent exports requires a semaphore; a provider limit of 50 requests/second may need a token bucket or leaky bucket at egress.

## 7. Combining Per-Tenant, Per-User, and Global Quotas

Tenant quotas protect fairness among customers, yet a single user or API key within a tenant could consume the entire budget. Conversely, per-user limits alone allow multiple users in the same tenant to collectively exceed the plan limit.

Example policy:

~~~text
POST /reports
  global service: 2.000 requests/min
  tenant: 120 requests/min
  user: 20 requests/min
  endpoint: 500 requests/min
  active report jobs per tenant: 5
  provider export concurrency: 30
~~~

A request is accepted only if all mandatory limits have remaining budget. Values above are illustrative; calibrate against load tests and actual plan agreements.

To prevent one tenant from exhausting global capacity, use fair scheduling, per-tenant reservations, weighted fair queueing, or per-tenant concurrency caps. Global quotas must still maintain a ceiling to protect the service, without letting one tenant consume everything solely by arriving first.

## 8. Autoscaling Can Amplify Downstream Load

Scaling out increases the number of consumers calling databases, payment providers, email APIs, search services, or internal APIs. If each pod maintains its own pools/workers, total concurrency scales with replicas.

Example:

~~~text
Each pod has 20 workers calling provider
Pod count: 3
Total concurrency: up to 60

Scale-out to 10 pods
Total concurrency: up to 200

Provider only permits 50 concurrent requests
~~~

The system can overload its own dependency even though application CPU has been relieved. When the provider returns `429`/`503`, uncontrolled retries can trigger a retry storm.

Enforce limits at the egress/downstream boundary:

- Global request rate per provider account/credential.
- Global concurrency per provider or endpoint.
- Per-tenant sub-limits if one tenant can drive provider load.
- Timeouts, circuit breakers, and retries with backoff/jitter.
- Retry budgets so retries never dominate total traffic.
- Queues to smooth bursts and enforce fairness.

Do not set provider quotas per pod if the vendor enforces quotas at the account level. Replicas must coordinate via a shared limiter or explicitly allocated budget leases.

## 9. Quotas for Workers and Message Queues

Autoscaling workers by queue depth can spin up hundreds of consumers simultaneously. If each worker calls downstreams without a global cap, the backlog drains quickly while databases or providers get overwhelmed.

A safer pattern:

1. The API validates and records jobs against the tenant quota.
2. The queue stores jobs with tenant, job type, cost estimate, and idempotency reference.
3. The scheduler selects jobs via fair queueing/weighted policies.
4. Workers pull jobs only while global and per-tenant concurrency slots remain available.
5. Before calling a provider, the worker consumes downstream rate budget.
6. If provider quota is exhausted, the job is deferred with backoff instead of tight retries.
7. Upon completion/cancellation, concurrency slots are released.

Do not limit solely by message count in a queue. A queue of 10,000 tiny jobs and a queue of 10,000 heavy report jobs carry vastly different costs. Use weighted costs, job classes, estimated durations, or resource budgets.

If a worker crashes while holding a semaphore, leases need TTLs/heartbeats so slots can be reclaimed. If the TTL is too short, a long-running job may get its slot re-allocated; if too long, slots stay stuck after crashes. Choose leases with appropriate timeouts, heartbeats, and fencing tokens.

## 10. Long-Term Usage Quotas and Reservations

Monthly or periodic quotas typically cannot be managed with rate limiters alone. For example, a tenant may create 10,000 reports/month or store 500 GB.

A usage ledger can track:

| Field | Meaning |
|---|---|
| Tenant/plan | Subject and quota tier |
| Meter | Usage type: reports, storage, exports, API credits |
| Period | Quota window and timezone/reset rules |
| Limit | Granted allowance |
| Consumed | Completed usage |
| Reserved | Held allowance for in-flight jobs |
| Adjustment | Audited adjustments/refunds |
| Version | Policy/quota version |

When starting a resource-intensive job, reserve budget upfront:

~~~text
reserve(tenant, meter, estimatedCost, idempotencyKey)
  -> reservationId

process job

on success:
  settle(reservationId, actualCost)

on cancel/failure:
  release(reservationId)
~~~

Reservations prevent concurrent requests from simultaneously seeing enough remaining usage and exceeding the quota upon commit. Reservations must be idempotent, stateful, and expiring; they must never be released twice or settled multiple times. Define a policy for overages when actual cost exceeds the estimate.

Clarify whether quota is counted at request acceptance, job completion, or actual resource consumed. For long-running tasks, handle plan changes, period resets, and jobs spanning reset boundaries.

## 11. Preventing Autoscaling from Creating Quota Bypasses

Common anti-patterns:

| Anti-pattern | Why it fails | Remediation |
|---|---|---|
| Per-pod in-memory counters | Total quota scales with replicas | Shared atomic state or budget leases |
| Static quota divided by current pod count | Scale-out/in changes totals or wastes quota | Issue leases with controlled total budgets and reclamation |
| Resetting counters on pod restart | Restarts/rollouts wipe usage | Durable state external to the process |
| Sticky sessions to hold quota | Pods change, clients open connections, or bypass via other nodes | Identity-based shared limiters |
| Treating HPA `maxReplicas` as quota | Bounds pod count only, not tenant usage | Independent application quotas |
| Treating Kubernetes `ResourceQuota` as API quota | Bounds namespace resources, not tenant requests | Separate infrastructure quotas from business quotas |
| One flat limit for all endpoints | Cheap and expensive requests consume equally | Weighted costs/per-endpoint policies |
| Unbounded retries on provider `429` | Amplifies load and prolongs outages | Backoff, `Retry-After`, retry budgets, and shared limiters |

Local limiters can protect individual pod CPU/connections, but must never serve as the global quota authority. If local pre-filtering is used, the global limiter must still make the final quota decision.

## 12. Kubernetes HPA Does Not Manage Business Quotas

The Horizontal Pod Autoscaler adjusts replica counts based on metrics such as CPU, memory, or custom/external metrics. HPA has no knowledge of how many API calls a tenant has made, how many credits remain on a customer plan, or how much quota remains on a provider account.

Distinguish Kubernetes mechanisms clearly:

| Mechanism | Limits/adjusts | Does not replace |
|---|---|---|
| HPA | Replica count based on metrics | Tenant/API-key quotas |
| Resource requests/limits | CPU/memory per container | Business usage limits |
| ResourceQuota | Total resources/objects in a namespace | API rate limiting |
| LimitRange | Default/min/max resource requests/limits for objects | User/tenant quotas |
| PodDisruptionBudget | Minimum available pods during voluntary disruptions | Concurrency or request quotas |
| NetworkPolicy | Permitted network flows | API quotas and authorization |

For instance, a namespace `ResourceQuota` prevents a team from requesting excessive CPU/memory. Yet a tenant making 1 million API calls still requires application/gateway limiters.

## 13. Example HPA with Scale Limits

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

This is an illustrative `autoscaling/v2` HPA example. `maxReplicas` and `behavior` cap the rate and ceiling of replica changes per policy, but they are not tenant quotas and do not guarantee downstreams can absorb the load. Resource requests must be configured for CPU utilization to be meaningful; if using custom metrics, an appropriate adapter/metrics pipeline is required.

`min`/`max` values and scaling policies must be derived from capacity tests, budgets, and dependency limits. HPA may fail to scale if metrics are missing or the scheduler runs out of cluster capacity; quotas must operate independently under those conditions.

## 14. Kubernetes ResourceQuota and LimitRange for Capacity

`ResourceQuota` example:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: production-budget
  namespace: production
spec:
  hard:
    requests.cpu: "40"
    requests.memory: 80Gi
    limits.cpu: "80"
    limits.memory: 160Gi
    pods: "50"
~~~

`LimitRange` example:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: production
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 512Mi
      max:
        cpu: "4"
        memory: 4Gi
~~~

These configurations cap Kubernetes resource consumption within a namespace. They prevent autoscalers from creating too many pods or pods from declaring oversized resource requests, but they do not replace limiters at the API, service, or provider egress layers.

When HPA attempts to scale replicas past `ResourceQuota` or cluster capacity, pods can remain in `Pending` state. Monitor unschedulable pods, quota usage, and scaling events; never rely on the cluster rejecting pods as an API quota protection mechanism.

## 15. Connection Pools and Database Limits Under Scaling

Each pod typically maintains its own connection pool. With a fixed pool size, total maximum connections grow with pod count:

~~~text
Total max connections
  = max pods × pool size per pod
    + worker/admin/migration connections
~~~

For example, 12 pods × 20 connections = 240 connections, excluding background workers and operational tools. If the database allows only 200 connections, autoscaling can cause the database to reject connections even while individual pods look healthy.

Size pool budgets against `maxReplicas` and reserve headroom for:

- Migrations, monitoring, and backups.
- Admin/incident response.
- Background workers and scheduled jobs.
- Replica/read pools if using a database cluster.
- Connections from other services sharing the database.

Use a connection pooler/proxy, cap per-pod pool sizes, and apply bulkheads and admission control. Never increase pool sizes merely because pod counts increase. For heavy queries, bound concurrency and statement timeouts; requests/second quotas alone do not ensure the database will not overload.

## 16. Global Concurrency and Provider Quotas

Rate limits and concurrency limits protect two different dimensions. A provider might allow 100 requests/second but only tolerate 20 concurrent requests; requests taking 10 seconds can exhaust concurrency even at low request rates.

An egress controller can enforce:

~~~text
Provider account: mail-service-prod
  global rate: 40 calls/second
  global concurrency: 20
  per-tenant rate: 5 calls/second
  timeout: 3 seconds
  retry: max 2 attempts with exponential backoff + jitter
~~~

Each worker must acquire a concurrency slot/lease and rate token from the shared limiter before calling the provider. Slots are released upon request completion or reclaimed via heartbeat expiry. When a provider returns `429` with `Retry-After`, respect the retry window; never let individual pods retry immediately.

Provider quotas typically bind to an account, project, region, endpoint, or credential. Read the quota contract and classify scope accurately. Different API keys may still share the same account quota; splitting keys does not necessarily increase the real limit.

## 17. Cost-Based Quotas Instead of Simple Request Counting

A metadata `GET` request is far cheaper than generating a report, exporting a file, or fanning out across multiple downstream services. Counting every request equally prevents quotas from reflecting actual cost.

Assign cost weights:

| Operation | Illustrative cost |
|---|---:|
| `GET` summary | 1 |
| `GET` detail with relations | 2 |
| Search over large dataset | 5 |
| Generate background report | 10 |
| Export many records | 20 |

Limiters consume tokens according to cost rather than raw request counts. Cost should reflect actual complexity, record counts, payload sizes, fan-out, and resource consumption. When exact cost is known only after execution, estimate/reserve first and settle against actual usage.

Never allow clients to supply their own cost weight. The server determines cost from the validated route, plan, request shape, and resource estimates.

## 18. Scale-to-Zero and Quota State

When a service scales to zero or pods are replaced, local in-memory state disappears. If quota counters live inside processes, clients can regain their budgets after cold starts or rollouts.

Quota state must outlive pod lifecycles:

- Redis/shared datastores with appropriate persistence and replication.
- Database usage ledgers for long-term quotas.
- Dedicated services with durable state.
- Expiring lease/token allocations with centrally managed total budgets.

Never reset quotas based on pod startup time. Periodic resets must follow defined period boundaries, timezones, and idempotent schedulers. If multiple pods run reset jobs, use distributed locks/transactions or idempotent operations.

For daily/monthly quotas, store the explicit period (such as UTC calendar periods or tenant billing periods). Never derive resets from a pod's local clock.

## 19. Autoscaling and Cost-Based Denial of Service

Autoscaling can convert malicious requests directly into infrastructure cost:

- Attackers send CPU-intensive requests to trigger scale-out.
- Flooding background jobs inflates queue backlogs.
- Triggering extra pods, connections, and log volumes.
- Calling paid dependencies or exhausting provider quotas.
- Creating bursts that force the cluster to pull images, warm caches, and open connections.

Rate limits are one layer; additionally enforce:

- `maxReplicas`, scale-up rates, and namespace/service budgets.
- Per-tenant request/job/compute quotas.
- Endpoint cost limits and concurrency caps.
- Queue admission control and backlog caps.
- Circuit breakers and global downstream quotas.
- Alerts on anomalous spikes in replicas, cost, queue depth, or provider usage.
- Early authentication before expensive operations; separately limit pre-auth endpoints.

Never rely on the autoscaler to absorb abuse on its own. Autoscalers react to load and do not distinguish legitimate traffic from attackers. Without admission control, the system can auto-expand to serve abusive traffic.

## 20. Fail-Open or Fail-Closed When the Quota Store Fails?

If Redis or the quota service becomes unreachable, the system needs an explicit policy per operation class:

| Case | Potentially appropriate behavior |
|---|---|
| Low-risk public reads with global capacity guards | May use a defined local emergency limit |
| Creating resource/cost-intensive jobs | Fail closed or restrict queue admission |
| Payments, transfers, usage billing | Reject if required idempotency/quota policies cannot be guaranteed |
| Authentication/pre-auth endpoints | Enforce strict fallback limits and abuse protections |
| Provider egress | Halt or throttle down when global budget cannot be determined |

Fail-open preserves availability but risks quota bypasses. Fail-closed protects quotas but can reduce availability. Do not apply a single choice across all endpoints; classify by security impact, cost, and risk tolerance.

If using local fallbacks, the total fallback budget must have a cap independent of pod count or use pre-allocated leases. If each pod opens its own independent fallback limit when Redis fails, a quota-store outage causes total allowed quota to scale with replicas again.

## 21. Preventing Double Charging During Retries and Scaling

Requests can be re-sent due to timeouts, gateway retries, client retries, or worker redeliveries. If every attempt deducts quota, usage can be charged multiple times even though only one business operation occurred.

Design to:

- Use idempotency keys scoped by principal/tenant and operation.
- Attach unique reservation IDs/usage event IDs.
- Separate request attempt counts from completed business usage.
- Avoid re-consuming quota on replays with the same idempotency key and request fingerprint.
- For internal retries, preserve the same operation ID and retry budget.
- Audit adjustments/refunds instead of mutating counters without a trail.
- Deduplicate messages/jobs by ID in consumers.

Clearly define what counts toward quota: request received, job created, job completed, or actual resource consumed. If a quota acts as a billing meter, maintain a reconcilable usage ledger; short-lived rate-limit counters are insufficient as billing proof.

## 22. Implementation in Spring / API Gateway

A request flow should resolve identity before selecting quota keys:

~~~java
public RateLimitDecision checkRequest(
        AuthenticatedPrincipal principal,
        TenantContext tenant,
        String routeId,
        int cost) {

    List<QuotaBucket> buckets = List.of(
        QuotaBucket.global(routeId),
        QuotaBucket.tenant(tenant.id(), routeId),
        QuotaBucket.user(principal.subject(), routeId)
    );

    return quotaService.consumeAtomically(buckets, cost);
}
~~~

This example is pseudocode; `QuotaBucket` and `consumeAtomically` are abstractions to be backed by a shared atomic store or quota service. Never build tenant buckets from a raw `X-Tenant-ID` header. `TenantContext` must be derived after authentication and membership verification.

In Spring, limiters can sit at the gateway/filter/interceptor to reject early, while services still enforce controls for internal paths bypassing the gateway. Business usage quotas should be checked at the application service/transaction boundary tied to the business operation.

A rate-limit exceeded response can look like:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "message": "The request rate limit has been reached."
}
~~~

Do not expose internal quotas or keys of other tenants. If the API advertises remaining quota, return only information belonging to the current principal with clear semantics. For exhausted billing-period quotas, use a distinct error code such as `QUOTA_EXCEEDED` rather than misreporting it as a short-term rate limit.

## 23. Metrics and Alerts for Autoscaling Alongside Quotas

Monitor both scaling state and quota enforcement:

**Autoscaling/capacity**

- Desired/current/ready/pending replicas.
- Scale-up/down events and time from trigger to pod ready.
- CPU, memory, request concurrency, and saturation.
- Pod restarts, OOMs, unschedulable pods, and rollout overlaps.

**Quota/rate limiting**

- `ALLOW`/`DENY` by bucket scope, route, and reason code.
- Usage/limit/reserved per tenant and meter.
- Quota store timeouts/errors and local fallback activations.
- Expired reservations, duplicate consumes, and adjustments.
- Top tenants by usage/cost while avoiding leaking raw IDs on shared dashboards.

**Downstream**

- Provider `429`/`5xx`, `Retry-After`, and retry counts.
- Active concurrency, queue wait times, and circuit breaker states.
- Database connection usage, pool wait times, and rejected connections.
- Queue depth, oldest message age, and worker throughput.

Alert when rapid scale-out coincides with rising provider `429`s, database connection saturation, or quota-store errors. Alert when a single tenant spawns excessive resource-heavy jobs or anomalous usage despite low request rates.

Avoid high-cardinality metric labels using raw user IDs or API keys. Use bounded labels like service, route template, operation, bucket type, decision, and reason; store detailed identifiers in access-controlled audit logs.

## 24. Testing Quotas Under Autoscaling

Single-pod tests do not prove quotas hold across multiple replicas. Test scaling, race conditions, restarts, and dependencies:

| Test group | Scenario | Expected outcome |
|---|---|---|
| Replica multiplication | Send requests for one tenant across multiple pods | Total usage does not exceed global/tenant quota |
| Scale-out | Scale from 2 to many replicas under high traffic | Quota does not change with pod count |
| Scale-in | Terminate a pod while it holds a lease | Budget is released/reclaimed cleanly with no double allocation |
| Restart | Restart pods after consuming quota | Usage persists |
| Concurrent race | Multiple requests consume the same bucket simultaneously | Atomic limit is respected within burst policy |
| Multi-bucket | Tenant/user/global buckets applied together | No partial consumes corrupting usage |
| Redis outage | Shared limiter unavailable | Policy-compliant fallback; quota does not multiply per pod |
| Provider quota | Workers scale out and call provider | Egress rate/concurrency stays within quota |
| Queue backlog | Sudden spike in job backlog | Worker scaling is capped and scheduler maintains fairness |
| DB connections | Scale replicas up to `maxReplicas` | Total pools stay within database budget |
| Idempotency | Retry identical requests/messages | No double charge or duplicate jobs |
| Period reset | Multiple pods running across reset boundary | Quota resets exactly once per period |
| Tenant fairness | One tenant creates a massive burst | Other tenants retain policy-allocated capacity |
| Cost abuse | High-cost requests/jobs | Cost budgets and concurrency caps enforced |
| HPA limit | HPA hits `maxReplicas` or cluster quota | API quotas keep operating independently |
| Metrics/alerts | Scaling and provider throttling rise together | Dashboards/alerts surface the correlation |

Run load tests with multiple clients/tenants, multiple pods, and a real shared quota backend or equivalent test environment. Also check p95/p99 latency of the limiter itself, as an overly slow global service can become a new bottleneck.

## 25. Checklist: Autoscaling Without Bypassing Quotas

- [ ] Capacity, rate limits, usage quotas, concurrency, and provider quotas are clearly separated.
- [ ] Quota scopes are defined: global, tenant, user, client, endpoint, resource, and provider.
- [ ] In-memory per-pod counters are never used as the system-wide quota source.
- [ ] Shared limiters consume atomically and withstand concurrent requests.
- [ ] Multiple buckets are checked/consumed consistently; reservations have timeouts and compensation.
- [ ] Quota state outlives pods and does not reset on restart or scale-to-zero.
- [ ] Autoscaling does not increase tenant/client or provider quotas.
- [ ] Global egress rate/concurrency limits protect dependencies and provider accounts.
- [ ] Worker autoscaling enforces queue admission, fairness, concurrency caps, and retry budgets.
- [ ] Database connection pools are sized against `maxReplicas` plus operational headroom.
- [ ] HPA `maxReplicas`/scaling behavior and Kubernetes `ResourceQuota` align with capacity/cost.
- [ ] HPA, `ResourceQuota`, and `LimitRange` are never confused with business quotas.
- [ ] Cost-based limits apply to resource-intensive endpoints/jobs.
- [ ] Fail-open/fail-closed policies and emergency fallbacks do not multiply by pod count.
- [ ] Idempotency/reservations prevent double charging on retries or redeliveries.
- [ ] Metrics correlate replicas, quota denials, provider `429`s, DB saturation, and queue backlogs.
- [ ] Tests cover multiple replicas, scale-out/in, restarts, races, backend outages, and provider throttling.
- [ ] Exceptions or quota overrides have owners, scopes, expirations, and audits.

## Conclusion

Autoscaling adds instances to meet load, but it does not grant extra quota to tenants, users, API keys, databases, or providers. System-wide quotas must rely on verified identities and resource scopes, consumed via shared atomic state, usage ledgers, or centrally budgeted leases. At the same time, scale-out designs must account for downstream rates/concurrency, queue workers, database connection pools, and operational costs. HPA and Kubernetes `ResourceQuota` constrain infrastructure capacity; application quotas must continue operating independently. By testing across multiple replicas, restarts, retries, and backend outages, systems can scale without opening quota bypasses or turning autoscaling into a denial-of-service amplifier.
