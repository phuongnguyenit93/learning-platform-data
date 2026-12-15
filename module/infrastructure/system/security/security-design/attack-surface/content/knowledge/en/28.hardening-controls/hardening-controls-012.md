# Resource Quotas: Limiting Resources to Reduce the Attack Surface

## Lesson Objectives

After this lesson, learners can:

- Explain how resource limits reduce risks of denial of service, abuse, and cost exhaustion.
- Distinguish quotas, rate limits, concurrency limits, request limits, and container/runtime resource limits.
- Identify resources requiring limits per user, tenant, API, workload, namespace, and cloud account.
- Design thresholds, bursts, quota calculation windows, responses when limits are exceeded, and exception mechanisms.
- Configure `ResourceQuota`, `LimitRange`, and requests/limits in Kubernetes.
- Test, monitor, and tune quotas based on legitimate load, headroom levels, and abuse indicators.

## 1. What Is a Resource Quota?

A resource quota is a policy setting limits on the amount of resources or usage an entity is permitted to consume within a defined scope and timeframe. The entity can be a user, API key, tenant, application, namespace, workload, cloud account, or service group.

Quotas help systems reserve resources for legitimate operations, prevent one customer or process from exhausting shared capacity, and control costs. Without limits, a software bug, compromised client, or intentional abuser can generate excessive requests, jobs, connections, files, records, or cloud resources.

Resources commonly requiring control:

- CPU, memory, process count, thread count, and disk space.
- Number of Pods, containers, namespaces, volumes, load balancers, public IPs, and cloud resources.
- Request counts, expensive operation counts, returned record counts, and payload sizes.
- Concurrent connections, running jobs, queued messages, and active workers.
- Upload sizes, object storage, backups, logs, exported data, and retention durations.
- Bandwidth, egress, third-party API call counts, and cost budgets.

Quotas are a hardening control. They reduce the ability of an entry point or workload to consume resources beyond intended bounds, thereby narrowing the impact of bugs, excessive automation, and denial-of-service attacks.

## 2. Distinguishing Quotas from Other Limits

Mechanisms can be combined yet solve distinct problems:

| Mechanism | Measurement | Goal | Example |
|---|---|---|---|
| Resource quota | Total consumption in a scope or period | Limit resources allocated or used | Tenant has max 100 GB storage |
| Rate limit | Requests or operations per unit of time | Prevent requests arriving too quickly | Max 60 requests/minute per API key |
| Concurrency limit | Tasks running simultaneously | Prevent concurrent jobs from exhausting workers or connections | Max 5 concurrent exports per tenant |
| Request/payload limit | Size or complexity of a single request | Prevent one request from consuming excessive resources | Max 20 MB upload or max 100 query items |
| Timeout | Maximum processing duration | Release resources held too long | Query must finish within 3 seconds |
| CPU/memory limit | Maximum process/container resources | Prevent workloads from exceeding allocated resources | Container max 1 CPU and 1 GiB RAM |

Rate limits do not replace quotas. A client can send requests slowly yet continuously to accumulate millions of records or exhaust storage. Conversely, a storage quota does not stop a client from sending thousands of requests within seconds. Systems must pick limits matching how resources are consumed.

## 3. Risks When Quotas Are Missing

| Risk | How It Happens | Impact |
|---|---|---|
| Request-based DoS | Client sends many requests or invokes heavy computations | CPU, workers, threads, or connections exhausted |
| Memory exhaustion | Large payloads, unbounded queries, or excessive object creation | OOM, process restarts, and service disruption |
| Storage exhaustion | Unbounded uploads, logs, exports, backups, or temp data | Out of disk space, write failures, and rising costs |
| Queue backlog | Jobs created faster than processing capacity | Increased latency, queue storage exhaustion, downstream impact |
| Connection exhaustion | Uncontrolled DB, HTTP, or socket connections | Pool depleted, legitimate requests rejected |
| Cloud cost exhaustion | Excessive provisioning, paid API calls, or egress | Unexpected bills or hitting account limits |
| Noisy neighbor | One tenant consumes most shared resources | Other tenants suffer slowdowns or outages |
| Feature abuse | Exports, search, reports, or AI inference called excessively | Resource hogging, higher costs, and potential data exposure via large outputs |
| Retry loop | Services retry rapidly on error, multiplying load and messages | Localized issue amplified into widespread outage |

Attacks do not necessarily require massive request volume. Certain operations—like multi-join queries, report generation, file decompression, image processing, or paid API calls—can consume substantial resources from a single request.

## 4. Defining Scope and Quota Subjects

Quotas must bind to a stable, identifiable identity or scope. Common keys include:

- Authenticated user or user ID.
- Tenant, organization, workspace, or project.
- API key, OAuth client, or service account.
- IP address or network group where appropriate.
- Endpoint, feature, task type, or resource group.
- Namespace, workload, node pool, cluster, or cloud account.
- Third-party provider or integration service account.

Do not rely solely on IP when many legitimate users share a NAT or proxy. Likewise, never trust client-supplied identity headers unless a gateway authenticates and overwrites them. For logged-in users, derive tenant and actor from server-verified context.

A quota can span multiple tiers. For example:

1. System-wide quota protecting overall capacity.
2. Per-tenant quota ensuring fairness across customers.
3. Per-user or per-API-key quota preventing one identity from exhausting the tenant's entire quota.
4. Per-feature quota controlling expensive operations like exports or advanced search.
5. Concurrency limits protecting workers and databases when multiple requests are accepted simultaneously.

When a request hits multiple limits, define a consistent evaluation order and response. Never let one quota tier be bypassed simply because another tier allowed it.

## 5. Designing Operable Quotas

### 5.1. Measuring the right resource

Choose metrics reflecting actual cost or capacity. Counting requests alone may fail when requests vary in complexity. For search APIs, limit result count, query duration, field count, or pagination depth. For media processing, limit file size, pixel count, processing time, and concurrent tasks.

Specify exact units: requests, bytes, GiB, CPU cores, CPU-seconds, worker slots, messages, transactions, objects, call counts, or cost units. Avoid vague quotas like "reasonable usage" without measurements and thresholds.

### 5.2. Choosing scope and calculation windows

Quotas can be calculated per minute, hour, day, month, resource lifetime, or total concurrency. Match windows to consumption patterns:

- Request bursts typically need short windows and burst mechanisms.
- Storage capacity typically needs total active storage used plus upload limits.
- Budgets typically need monthly or billing-cycle tracking with pre-threshold alerts.
- Concurrent jobs must count actively running tasks, not just created jobs.
- Cloud resources must reconcile provider quotas against actual usage.

If quotas reset periodically, define timezone, reset timing, and handling of in-flight requests crossing window boundaries. Never let clients shift clocks or send arbitrary timestamps to evade quotas.

### 5.3. Designing burst and headroom

Too tight a quota disrupts legitimate peak activity; too loose a quota fails to protect the system. Use real load data, usage percentiles, seasonality, growth, and reserve capacity to select thresholds.

Consider:

- Normal usage and legitimate peaks.
- Acceptable short bursts without exhausting resources.
- Headroom for errors, retries, operational tasks, and growth.
- Reserve capacity for critical services.
- Separate quotas for production, staging, and development.
- Warning thresholds before hard blocks.

Do not set quotas equal to maximum infrastructure capacity. Keep headroom for system overhead, administrative tasks, and shared components.

### 5.4. Fairness and priority

Per-tenant quotas prevent noisy neighbors, yet tenants with different needs may require tiers or approved limits. Every exception needs an owner, justification, expiration, and review process. Never use shared admin accounts to bypass quotas for a customer.

For critical services, reserve capacity or priority for health checks, recovery operations, and control-plane tasks. Prioritization must be explicit so it does not create an unbounded bypass for untrusted requests.

### 5.5. Responses when quotas are exceeded

Responses should help clients understand the limit and when to retry without disclosing internal details. For HTTP APIs, `429 Too Many Requests` generally suits client rate limits or quotas; include `Retry-After` when a retry time is known. `413 Payload Too Large` suits oversized payloads. Server-side capacity shortages may require `503 Service Unavailable` with controlled retry policies.

Prevent clients from retrying immediately in tight loops. Use exponential backoff, jitter, retry limits, and idempotency for operations with side effects. Error messages must not expose detailed internal thresholds if doing so aids probing.

## 6. Applying Quotas in APIs and Applications

### 6.1. Per-tenant and per-feature quotas

Example limits for a service:

| Feature | Scope | Illustrative Limit Example | Supplementary Controls |
|---|---|---|---|
| Profile read | User | 120 requests/minute | Valid caching, restrict returned fields |
| Advanced search | Tenant | 30 requests/minute | Limit duration, depth, and result count |
| Report export | Tenant | 5 running jobs, 50 jobs/day | Dedicated queue, permission checks, and audit |
| Upload | User and tenant | 20 MB/file, 2 GB/day | Validate file types, counts, and storage |
| Send email | Tenant | 1,000 emails/hour | Verify recipients, anti-spam, and bounce tracking |
| Third-party API calls | Service account | Per vendor quota | Circuit breaker, timeout, and budget |

Numbers are illustrative only. Actual thresholds must reflect capacity, service agreements, business needs, and usage data. For uploads, limit both per-file size and total stored volume; limiting upload count alone will not stop a massive file.

### 6.2. Rate limit algorithms

Common algorithms:

- **Fixed window:** counts requests within a fixed window. Simple to implement yet allows large bursts across two window boundaries.
- **Sliding window:** calculates requests over a rolling interval. Smoother results yet requires finer state tracking.
- **Token bucket:** tokens replenish at a steady rate; requests consume tokens. Allows bounded bursts.
- **Leaky bucket:** processes or emits requests at a steady rate, smoothing bursts.

Choose algorithms based on goals and state storage capabilities. In multi-instance systems, quotas must be shared or synchronized so clients cannot multiply limits by round-robining across nodes. When using distributed caches, handle atomicity, network failures, and expiration properly.

### 6.3. Concurrency and queues

For resource-heavy operations, cap concurrent jobs per tenant and system-wide. Queues need max depth, TTL, retry counts, dead-letter policies, and backpressure. When full, reject or defer safely rather than accepting unboundedly until memory or storage runs out.

Workers must limit concurrent tasks, batch sizes, and processing times. Timed-out jobs must release locks and resources; retries need idempotency to avoid duplicated side effects.

### 6.4. Databases and data stores

Apply connection pool limits, statement timeouts, query timeouts, row return limits, pagination, transaction duration limits, and storage caps. Forbid or restrict unbounded queries on large tables where appropriate. Separate connection pools for admin tasks or critical workloads so one request group cannot exhaust all connections.

For data, track total storage per tenant, object counts, file sizes, export counts, logs, and backups. Enforce retention and temporary data cleanup so quotas control long-term accumulation rather than only ingestion.

## 7. Resource Quotas in Kubernetes

Kubernetes provides `ResourceQuota` to limit total resources or object counts in a namespace; `LimitRange` sets defaults and min/max bounds for containers or Pods. Both complement each other. `ResourceQuota` does not automatically assign CPU/memory requests and limits to individual containers; `LimitRange` does not replace namespace-wide total quotas.

### 7.1. Limiting total namespace resources

Illustrative `ResourceQuota` example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-quota
  namespace: team-a
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "50"
    services: "20"
    services.loadbalancers: "2"
    persistentvolumeclaims: "10"
    requests.storage: 500Gi
```

This quota caps total requested/limited CPU and memory, Pods, Services, LoadBalancers, PVCs, and requested storage in the namespace. Resource fields must align with Kubernetes version, resource types, and cluster storage/network capacity.

### 7.2. Setting container defaults and min/max

`LimitRange` example:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      default:
        cpu: "500m"
        memory: 512Mi
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      min:
        cpu: "50m"
        memory: 64Mi
      max:
        cpu: "2"
        memory: 4Gi
```

`LimitRange` injects default values for containers omitting requests/limits and rejects configs exceeding min/max bounds. Check admission ordering, defaults, and `ResourceQuota` interactions to avoid unexpected Pod rejections.

### 7.3. Declaring workload requests and limits

Example container resource declaration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: team-a
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/catalog-api:1.2.3
          resources:
            requests:
              cpu: "250m"
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

`requests` help the scheduler place Pods onto nodes with sufficient resources; `limits` cap container consumption for supported resources. CPU may be throttled when hitting limits; containers may be OOM-killed when exceeding memory limits. Setting requests too low causes contention and latency; setting them too high reduces schedulability and wastes capacity.

### 7.4. Inspecting quotas in the cluster

Status-reading commands:

```bash
kubectl get resourcequota -A
kubectl describe resourcequota team-quota -n team-a
kubectl get limitrange -A
kubectl describe limitrange container-defaults -n team-a
kubectl get pods -n team-a -o wide
```

When creating or updating workloads, Kubernetes may reject requests if quota is exhausted. Inspect events and admission messages to identify which resource exceeded limits. Do not immediately raise quotas just to make a request pass; verify owner, need, actual usage, and impact on other namespaces.

### 7.5. Additional controls beyond ResourceQuota

`ResourceQuota` and `LimitRange` do not govern every resource or behavior. Pair with:

- Pod requests/limits, node capacity, autoscalers, and priority classes.
- NetworkPolicy, ingress rate limits, and egress limits.
- Application connection, timeout, and concurrency limits.
- Storage, snapshot, backup, and object count limits in storage systems.
- Cloud account/project quotas for IPs, load balancers, disks, VMs, APIs, and managed services.
- Admission policies requiring requests/limits or banning dangerous configurations.
- Monitoring for OOMs, CPU throttling, pending Pods, evictions, and quota rejections.

## 8. Quotas in Cloud and External Services

Cloud providers enforce quotas by account, project, region, or resource type. Some quotas are adjustable upon request, while others are hard limits. Inventories must record current quotas, usage, headroom, increase processes, and owners.

Quotas to review:

- VMs, instances, vCPUs, GPUs, node pools, and disks.
- Public IPs, load balancers, network interfaces, routes, and firewall rules.
- Database instances, storage, connections, IOPS, and backups.
- Object storage, requests, retrievals, egress, and lifecycle operations.
- Serverless concurrency, invocations, execution duration, and memory.
- Message queues, topics, subscriptions, throughput, and retention.
- KMS operations, secret versions, API calls, and request-metered services.

Do not rely on provider quotas as the sole control. An account quota may vastly exceed an application's budget or expected usage. Maintain internal per-tenant/workload quotas, cost alerts, and resource-creation policies.

For third-party integrations, track quotas per API key or merchant account, limit retries, use circuit breakers, and configure fallbacks. When providers return quota errors, avoid tight retries; queue or report status appropriately.

## 9. Quota Monitoring and Alerting

Track consumption, growth rates, and rejection rates. A quota newly hitting 100% can indicate legitimate demand, an attack, or a retry loop bug. Correlate identity, endpoint, tenant, workload, and timestamp data.

Metrics to collect:

- Current usage versus quota and remaining headroom.
- Resource growth rate per minute/hour/day.
- Rate-limited or quota-rejected requests by actor, tenant, and endpoint.
- Running job counts, queue depth, wait time, and retry rates.
- CPU/memory requests versus actual usage, throttling, OOMs, and evictions.
- Storage size, upload rate, log growth, and object counts.
- Database connections, query durations, timeouts, and canceled queries.
- Costs by account, project, tenant, service, and resource type.
- Error rates from quotas and impact on legitimate users.

Set meaningful alert thresholds such as 70%, 85%, and 95%, tuned by growth velocity and lead time to expand capacity. For rapidly growing resources, alert on burn rate rather than percentage alone.

Do not flood a single channel with unclassified alerts. Alerts should identify resource, scope, owner, current usage, trend, related quota, and next actions.

## 10. Handling Triggered Quotas

1. Identify which quota was hit, its scope, and when it started.
2. Identify the actor, tenant, workload, or service driving consumption.
3. Correlate logs, requests, jobs, deployments, storage, and recent changes.
4. Distinguish legitimate demand, sudden spikes, retry bugs, misconfigurations, and abuse.
5. If attack indicators appear, apply temporary limits or isolate the load source per playbook.
6. If legitimate demand, evaluate capacity, cost, headroom, and approve quota increases.
7. If caused by a software bug, fix the loop, query, or job; add timeouts, idempotency, and backpressure.
8. Verify system recovery and ensure quotas still protect other tenants.
9. Record decisions, exceptions, expirations, and accountable owners.

Never automatically raise quotas merely because requests were rejected. Doing so can turn a protective control into an attack or cost amplifier.

## 11. Safe Quota Testing

Testing must occur in authorized environments with gradual load increases and clear stop limits. Never generate massive load on production solely to prove quotas work.

Test cases should include:

- Requests within limits succeed normally.
- Requests exceeding quotas receive consistent responses without unintended side effects.
- Legitimate bursts stay within bounds; excess bursts are throttled.
- Concurrent requests cannot jointly exceed quotas via race conditions.
- Multiple instances do not multiply quotas due to unsynchronized counters.
- Tenant A hitting its quota does not cause Tenant B to be denied out of policy.
- Retries and timeouts do not double-count or spawn duplicate jobs.
- Quotas reset on schedule and cannot be bypassed via timestamp tampering.
- Cache or quota service failures follow the designed fail-safe policy.
- Systems recover cleanly once the quota window resets or resources are freed.

For Kubernetes, test deploying workloads in a test namespace up to quota thresholds and verify admission rejects the right resources. Monitor events, scheduler behavior, node pressure, and existing workloads. Never change production quotas without review and a rollback plan.

## 12. Scenario Example

A SaaS platform offers report exports for multiple tenants. Initially, each tenant could submit unlimited export requests. A misconfigured customer automation spawned thousands of jobs in a short span. Queues backed up, workers exhausted database connections, and other tenants could not export reports. Database and temporary storage costs spiked.

Operations discovered:

- The API rate-limited only by IP, while multiple tenants shared NATs.
- No per-tenant limit existed on concurrent running jobs.
- Timed-out jobs retried without idempotency keys.
- Queues lacked depth limits and expiration policies.
- Temporary export files were not deleted after expiration.

The team remediated in order:

1. Temporarily throttled exports per tenant and lowered global concurrency to protect the database.
2. Stopped duplicate jobs, preserved logs, and identified the load-generating tenant.
3. Added daily job quotas, per-tenant concurrency limits, and processing timeouts.
4. Added idempotency keys, backoff retries, and dead-letter queues.
5. Bounded report sizes, row counts, query durations, and file sizes.
6. Configured retention cleanup for temporary files and monitored queue depth, DB connections, and storage growth.
7. Tested with multiple tenants to confirm one tenant cannot monopolize workers.

After the changes, high-volume tenants can receive higher quotas through an approval workflow with expiration and monitoring. Default limits continue protecting shared capacity.

## 13. Mistakes to Avoid

**Limiting request counts only.** A single request can be resource-intensive or generate huge volumes of data. Measure cost, payload, duration, and side effects as well.

**Applying only global quotas.** One tenant can consume the entire shared pool. Enforce per-tenant, per-actor, and per-feature limits while reserving capacity for essential services.

**Relying on IP as sole identity.** NATs, proxies, and mobile carriers aggregate many users; IPs also change. Prefer verified identities and treat IPs as supplementary signals.

**Ignoring concurrency and queue backlogs.** Requests may be accepted quickly yet spawn queued work that later exhausts memory or storage.

**Setting quotas right at maximum capacity.** Systems need headroom for internal tasks, legitimate retries, operations, and growth.

**Auto-increasing quotas on breach.** This can amplify attacks or costs. Quota increases require owner review, justification, and capacity checks.

**Ignoring race conditions and multi-instance setups.** Concurrent requests can read stale counters and all be allowed. Counters and quota consumption must be appropriately atomic.

**Failing to clean up accumulated data.** Ingestion quotas do not stop long-term storage growth if temporary files, logs, backups, and expired data are left uncleaned.

## 14. Quota Design and Review Checklist

- [ ] Resources and units requiring limits are defined.
- [ ] Quota scope binds to verified tenant, actor, workload, or account.
- [ ] Total quotas, rate limits, concurrency limits, and payload limits are clearly distinguished.
- [ ] Calculation windows, resets, bursts, and retry behaviors are defined.
- [ ] Thresholds reflect legitimate load, headroom, seasonality, and infrastructure capacity.
- [ ] Resource-heavy operations have dedicated limits.
- [ ] Queues, workers, databases, storage, egress, and third-party APIs have controls.
- [ ] Kubernetes `ResourceQuota`, `LimitRange`, requests, and limits are appropriately applied.
- [ ] Cloud quotas and cost budgets have owners and alerts.
- [ ] Over-quota responses do not leak information or trigger retry storms.
- [ ] Shared counters handle atomicity and multi-instance consistency.
- [ ] Usage, growth rate, rejection rates, and tenant impacts are monitored.
- [ ] Processes exist for exceptions, quota increases, expirations, and rollback.
- [ ] Tests verify other tenants continue operating and the system recovers after quota resets.

## 15. Self-Check

1. How does a quota differ from a rate limit and a concurrency limit?
2. Why is limiting requests/minute insufficient to protect an export feature?
3. How can one tenant consuming nearly all of a shared quota impact other tenants?
4. Which two distinct problems do `ResourceQuota` and `LimitRange` solve in Kubernetes?
5. Why keep headroom instead of setting quotas equal to maximum capacity?
6. What issues arise when quota counters are non-atomic across multiple instances?
7. When a quota is hit, what must be verified before raising the limit?

## Conclusion

Resource quotas cap the resources an identity, tenant, workload, or system can consume. Sound design measures the right resource types, enforces across multiple tiers, sets reasonable burst and headroom, handles concurrency and retries safely, and monitors usage alongside legitimate-user impact. Combining quotas with rate limits, concurrency controls, timeouts, backpressure, and storage caps reduces risks of DoS, noisy neighbors, and cost exhaustion.
