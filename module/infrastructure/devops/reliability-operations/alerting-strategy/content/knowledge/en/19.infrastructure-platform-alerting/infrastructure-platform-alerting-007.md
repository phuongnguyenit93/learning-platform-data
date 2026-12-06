# Detecting Cloud Quota Exhaustion and Resource Limits

A workload can continue operating normally while CPU, memory, and disk usage are still low, yet suddenly fail to provision new resources because it has hit a quota limit on the cloud account, project, region, or specific service. For example, an autoscaler tries to launch a new VM but runs out of vCPU quota; Kubernetes needs another load balancer but the account hits its limit; an application receives HTTP 429 because it exceeded its request quota; or a subnet runs out of IP addresses for new pods. Monitoring only currently consumed resources can blind operations to this bottleneck.

In `DEVOPS_ALERTING_STRATEGY`, detecting quota exhaustion requires combining current usage, granted limits, growth rate, lead time needed to request increases, and service impact. This lesson covers building a quota inventory, collecting usage and limits, forecasting exhaustion, designing alerts with actionable lead time, and preparing runbooks when cloud or platform limits are approached.

## 1. Distinguishing Quota, Capacity, Rate Limit, and Budget

These concepts are related but distinct. Using one generic metric for all of them can point alerts to the wrong cause and trigger inappropriate actions.

| Concept | Meaning | Examples | Signals to Monitor |
| --- | --- | --- | --- |
| Quota/service limit | Resource or count ceiling granted by a cloud provider to an account, project, region, or service | vCPU quota, load balancer count, public IPs, disk count | Usage vs. quota, remaining headroom, quota increase approval lead time |
| Capacity | Actual capability of a running cluster or component | Node CPU, memory, disk IOPS, connection pool, pod capacity | Headroom, saturation, queues, latency, and scaling ability |
| Rate limit | Ceiling on request or operation speed within a time window | 1,000 API calls/minute, 100 write requests/second | Request rate, 429/throttling, bursts, and quota resets |
| Budget | Allowed financial spend ceiling | Monthly cloud budget | Spend, forecast cost, financial burn rate |

Exhausted quotas can block capacity expansion; capacity exhaustion can happen even with plenty of quota left; rate limits can be breached within seconds even when monthly totals are small; exceeding budgets does not automatically cause providers to reject provisioning. Keep these signal types separate and link them in dashboards and runbooks.

## 2. Building a Properly Scoped Quota Inventory

Quotas are enforced at multiple levels, and each service accounts for them differently. Before creating alerts, document which quota constrains which action and at what scope.

| Quota Category | Examples | Common Scope | Impact When Exhausted |
| --- | --- | --- | --- |
| Compute | vCPUs by machine family, VM count, GPUs, instance groups | Account/project and region | Cannot create instances or scale workloads |
| Network | Public IPs, NAT gateways, subnet IPs, load balancers, forwarding rules | Region, VPC, subnet, or account | Cannot allocate new endpoints, pods, or network paths |
| Storage | Volume count, total capacity, snapshots, throughput/IOPS | Account, region, or storage service | Cannot create/expand volumes or suffer degraded I/O performance |
| Managed services | Database instances, read replicas, clusters, nodes, queues, topics | Account/project, region, service tier | Cannot expand or create managed service resources |
| API/service requests | Request quotas, operation quotas, concurrent operations | API, project, user, account, or time window | HTTP 429, operations rejected or delayed |
| Kubernetes/platform | Pod density, node pool max, PVCs, IPAM, namespace resource quotas | Cluster, node pool, namespace, or subnet | Pods pending, unschedulable, or unable to obtain IPs |
| Identity/security | Secrets, certificates, keys, policies, or token issuance limits | Tenant/account, region, service | Cannot issue credentials or authenticate new workloads |

Each inventory entry should capture at minimum: quota name, provider/service, account or project, region, dimension or resource family, unit, current limit, how usage is collected, whether it is adjustable, owner, approval lead time, and a link to the increase request process.

Never assume quotas share the same limit across regions or accounts. A quota may be global, regional, per-resource-family, per-project, or per-user. If a metric carries only a `service` label without quota dimensions, aggregated figures can hide a single region running near exhaustion.

## 3. Understanding Limit Types and Breach Behavior

Before alerting, identify whether the limit is:

- **Hard limit:** provider rejects operations once reached.
- **Soft/adjustable quota:** can be increased or changed per policy, though increases may require review.
- **Fixed limit:** cannot be raised directly; requires changing architecture, tier, region, or usage patterns.
- **Burst limit:** allows briefly exceeding the base rate or consuming accumulated tokens.
- **Sustained rate limit:** long-term speed ceiling over a time window.
- **Concurrent limit:** ceiling on simultaneous operations or connections.

A requests-per-minute quota and a total VM count quota need different measurement approaches. Resource-count quotas can be evaluated as `usage/limit` at a point in time. Rate limits require tracking request rate over windows, bursts, and throttling counts. Concurrent limits require tracking active operations, slot hold times, and queues.

Do not rely on percentage usage for every limit type. For small quotas, absolute remaining units matter more than percentages. For example, 2 remaining public IPs out of a quota of 10 is high risk if each deployment needs 3 IPs; conversely, 90% of a huge storage quota could still leave years of runway.

## 4. Computing Usage, Remaining, and Headroom

For count-based quotas, the core quantities are:

\[
UsageRatio = \frac{Usage}{Limit}
\]

\[
Remaining = Limit - Usage
\]

\[
HeadroomRatio = \frac{Limit - Usage}{Limit}
\]

For example, an account has a 200-vCPU quota for an instance family and currently uses 150 vCPUs:

- Usage ratio = 150/200 = 75%.
- Remaining = 50 vCPUs.
- Headroom ratio = 25%.

If a scaling event requires 60 additional vCPUs, the operation will fail even though the dashboard shows 25% headroom. Therefore, combine usage ratio, absolute remaining units, planned scaling demand, and growth rate.

For multi-dimensional quotas, calculate per key such as `provider`, `account`, `project`, `service`, `quota`, `region`, and `resource_family`. Only aggregate dimensions when the limit actually applies jointly. Never sum quotas from two independent regions and divide total usage by total limit if the provider enforces each region separately.

If `Limit` equals 0, is unset, or cannot be retrieved, the ratio is invalid. Treat that as a configuration/telemetry state to investigate; never replace the denominator with 1 just to produce a plausible-looking percentage.

## 5. Collecting Usage and Limits from Cloud Providers

Data sources can include quota APIs, service quota APIs, cloud monitoring metrics, resource inventories, or internal exporters. API and metric names vary across providers, services, and versions.

A collection pipeline should:

1. List critical quotas from the service catalog and cloud inventory.
2. Fetch granted limits and matching dimensions from official APIs or governance sources.
3. Collect current usage from metrics, usage APIs, or sufficiently reliable inventories.
4. Normalize units, quota names, accounts/projects, and regions.
5. Attach source timestamps and scrape timestamps to verify freshness.
6. Emit metrics into observability storage with bounded labels.
7. Monitor the quota collection pipeline itself for API errors, rate limits, stale data, and missing dimensions.

Major ecosystems offer dedicated quota tooling such as AWS Service Quotas/CloudWatch, Google Cloud Quotas/Cloud Monitoring, and Azure Quotas/Azure Monitor. Not every quota has continuous usage metrics; some are only available via API polling or periodic reports. Confirm latency, accuracy, API polling quotas, and request limits of the quota API itself.

Do not poll quota APIs too aggressively. Over-polling can consume your own request quota and trigger throttling-induced blind spots. For slow-changing quotas, polling every few minutes or longer may suffice; for short-window rate limits, rely on real request metrics or near-real-time telemetry.

## 6. Standardizing Metrics for Alerting

An internal exporter can normalize disparate sources into a unified schema. Example:

| Metric | Type | Meaning |
| --- | --- | --- |
| `cloud_quota_usage` | Gauge | Quota amount currently in use |
| `cloud_quota_limit` | Gauge | Currently granted quota limit |
| `cloud_quota_remaining` | Gauge | Remaining amount if provided directly by source |
| `cloud_quota_last_success_timestamp_seconds` | Gauge | Timestamp of last successful quota fetch |
| `cloud_quota_collection_errors_total` | Counter | Errors encountered fetching usage/limits |
| `cloud_api_requests_total` | Counter | API requests by outcome/status |
| `cloud_api_throttled_requests_total` | Counter | Throttled API requests |
| `cloud_resource_capacity` | Gauge | Actual capacity or ceiling of a resource pool |

Bounded labels can include `provider`, `account`, `project`, `service`, `quota`, `region`, `resource_family`, and `environment` where meaningful. Never put resource IDs, request IDs, user IDs, operation IDs, or arbitrary instance names into labels if they inflate cardinality. Keep per-resource details in inventories/logs and link to them from dashboards.

Usage and limit metrics must share the same unit and label scope so division matches cleanly. If the limit is 200 vCPUs while usage is recorded as instance count, the ratio is meaningless. For quotas segmented by machine family, do not sum vCPUs across families if the provider enforces limits separately.

## 7. Threshold- and Remainder-Based Alerting

A straightforward baseline is alerting as usage ratio crosses escalating tiers. Illustrative example:

| Tier | Suggested Condition | Response |
| --- | --- | --- |
| Info | Above 60% with steady growth trend | Display on dashboard, monitor forecast |
| Warning | Above 75% or remaining falls below planned scaling need | Open ticket to review quota and increase plan |
| High | Above 85–90%, time to exhaustion approaches increase lead time | Notify platform/service owner, initiate increase or reduce consumption |
| Critical | Near hard limit, provisioning calls rejected, or service impacted | Page per impact and execute mitigation runbook |

These percentages are starting points only. Proper thresholds depend on quota approval lead time, growth rate, load-shedding flexibility, and criticality. One quota might grow 20% in days; another might take weeks to raise or be non-adjustable. Anchor thresholds to the time needed to act, not a one-size-fits-all percentage.

Combine percentage thresholds with absolute remaining counts. For example, `remaining < 10` makes sense for public IPs, whereas it makes no sense for storage quotas measured in TiB. Every quota type needs units and floors aligned with operational need.

## 8. Forecasting Quota Exhaustion Time

Alerting at 90% is already too late if getting a quota increase takes two weeks. Forecast when usage will hit the limit and compare that against increase lead time.

When usage grows roughly linearly over a period, estimate:

\[
TimeToExhaustion = \frac{Limit - Usage}{GrowthRate}
\]

Here `GrowthRate` is in quota units per unit time. For instance, if usage grows by 4 vCPUs per day with 40 vCPUs remaining, time to exhaustion is roughly 10 days at the current pace.

A planning rule should initiate a quota increase request when:

\[
TimeToExhaustion \le ApprovalLeadTime + SafetyBuffer
\]

Approval lead time covers preparation, review, provider processing, rollout, and verification of the raised quota. The safety buffer covers unexpected growth, peak seasons, or incidents requiring rapid scale-out.

For example, if vCPU quota is at 75%, growing 3 percentage points per day, and a quota increase takes 7 days, usage could reach roughly 96% before approval arrives if nothing changes. Initiate the request early, before hitting an 85% static threshold.

Linear forecasting does not fit every quota. Seasonal, campaign, batch, or bursty usage can grow non-linearly. Supplement with deploy schedules, capacity plans, campaign calendars, and historical baselines. Forecasts are decision-support signals, not guarantees of exact exhaustion timestamps.

## 9. Example Prometheus Rule for High Quota Usage

Assuming the exporter normalizes `cloud_quota_usage` and `cloud_quota_limit` with matching labels, an illustrative rule:

```yaml
groups:
  - name: cloud-quota-alerts
    rules:
      - alert: CloudQuotaUsageHigh
        expr: |
          (
            100 *
            sum by (provider, account, project, service, quota, region) (
              cloud_quota_usage
            )
            /
            sum by (provider, account, project, service, quota, region) (
              cloud_quota_limit
            )
          ) > 85
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Cloud quota usage exceeds 85%"
          description: "{{ $labels.quota }} in {{ $labels.region }} has high usage. Check headroom and quota increase lead time."
```

Metric and label names in this example represent a hypothetical internal schema. If a quota has multiple series by `resource_family`, decide whether that dimension belongs in `sum by`. Never sum independent quota limits into a single denominator.

For small quotas, add an absolute remaining condition. For example, a dedicated IP quota alert can fire when remaining IPs fall below what one deployment requires. Never apply `remaining < 10` across every quota type.

## 10. Quota Exhaustion Forecast Alerts

For stable gauges with sufficient history, PromQL `predict_linear()` can assist with trend forecasting. Example:

```promql
predict_linear(cloud_quota_usage[6h], 4 * 3600)
  >= on (provider, account, project, service, quota, region)
cloud_quota_limit
```

This expression predicts usage 4 hours ahead based on the linear trend over the last 6 hours and compares against the limit for the same dimensions. Ensure sufficient samples, filter stale series, and inspect abrupt jumps or drops. Do not apply linear forecasting to counter metrics or rate limits without converting to appropriate quantities first.

You can use `deriv()` on gauges to estimate growth rate, provided you filter out slopes `<= 0` and avoid invalid divisions. If quota data updates every 15 minutes, the observation window must span many collection intervals so you are not forecasting from just a few data points.

Forecast alerts should report current usage, limit, growth rate, projected exhaustion time, increase lead time, and data freshness. If those details are unavailable, route the alert as an investigation signal rather than claiming certain exhaustion.

## 11. Monitoring Rate Limits and Throttling

Rate-based quotas require monitoring request rates and throttling responses. For example, if a provider allows 1,000 API operations per minute, the usage ratio should compare request rate in a matching window against that ceiling.

Key signals:

- Current request rate and short-window peak rate.
- Count of HTTP 429 or provider-specific throttling codes.
- Client/SDK retry counts and retry delays.
- Queue depth and age of queued requests.
- Burst capacity or token bucket balance if exposed by the provider.
- Quota reset time or `Retry-After` headers when present.

Example query for throttled request ratio:

```promql
sum by (provider, account, service, api) (
  rate(cloud_api_throttled_requests_total[5m])
)
/
clamp_min(
  sum by (provider, account, service, api) (
    rate(cloud_api_requests_total[5m])
  ),
  1e-9
)
```

This is the ratio of throttled requests to total requests along the same dimensions. `clamp_min` here only guards division in the error-ratio query when traffic is near zero; never use it to mask invalid quota usage/limit states or replace no-data alerts. When request rate is zero, this ratio provides no proof that the quota is healthy; check no-traffic and telemetry alerts separately.

Upon receiving 429 responses, applications should honor `Retry-After` headers if supplied, apply exponential backoff with jitter, enforce retry budgets, and prevent retry storms. Throttling alerts should include API, account, region, client, and impact on critical requests.

## 12. Detecting Missing or Stale Quota Telemetry

Missing usage metrics do not mean usage is zero. The quota API may be failing, the exporter may have stopped, read permissions may have been revoked, a new dimension may not be onboarded, or the provider may have changed its schema.

Monitor:

- Timestamp of the last successful quota fetch.
- Age of usage and limit metrics.
- API errors, HTTP 429/5xx, and retry durations.
- Expected quota/dimension count vs. actively scraped count.
- IAM/service account permissions for reading quotas.
- Changes in quota names, regions, or resource families.

For example, `cloud_quota_last_success_timestamp_seconds` can detect stale data:

```promql
time() - cloud_quota_last_success_timestamp_seconds > 900
```

The 15-minute threshold is an example and should match your polling interval. Maintain alerts for missing exporter/targets and collection errors. If a timestamp series never existed in the first place, check target health or compare against an expected quota catalog to detect missing metrics; subtracting from a nonexistent series yields nothing.

Distinguish three states on dashboards: low quota usage, unknown quota usage due to stale/missing data, and unconfigured/unreadable quota limit. Only the first state confirms available headroom.

## 13. Linking Quotas to Capacity and Autoscaling

Quotas and capacity often form a dependency chain. For example, HPA wants more pods, the cluster autoscaler needs more nodes, and the cloud provider must launch VMs—but vCPU quota is exhausted. HPA can show high desired replicas while pods stay pending.

Observe the full chain:

1. Workload demand: desired replicas, queue depth, request rate, or CPU/memory pressure.
2. Scheduler: pending pods, unschedulable reasons, and resource requests.
3. Node pool: current/max nodes, autoscaler events, and node capacity.
4. Cloud quota: remaining vCPUs, instance families, IPs, disks, or load balancers.
5. Service impact: latency, error rate, SLO burn, and rejected requests.

An 80% quota alert may be a warning if workloads have headroom; if the node pool is maxed out and pods are pending on vCPU quota, severity is higher because scaling is blocked. Conversely, a nearly full quota when load has dropped and scaling is unneeded may cause no immediate impact.

Never infer scaling headroom from low CPU alone. Scale-out requires cloud quotas, subnet IPs, node pool capacity, disks, load balancers, and downstream dependencies. Check the tightest bottleneck across the entire provisioning chain.

## 14. Forecasting Headroom and Preparing Quota Increases

Quota increase requests can take days and are not always approved. Platform teams should collaborate with service owners to forecast:

- Normal and peak workload growth rates.
- Upcoming releases, campaigns, batch runs, or migrations.
- Resources needed for a single scale-out or failover event.
- Internal approval and provider processing lead times.
- Headroom reserved for incidents, rolling deployments, and spare capacity.
- Whether alternate regions or accounts have sufficient quota and capacity.

A quota plan should define request trigger thresholds, an owner, usage/forecast evidence, proposed increase size, and a fallback if rejected. Never wait until the provider rejects provisioning calls to submit an increase request.

Requesting higher quotas is not the only lever. Teams can optimize resource requests/limits, reclaim unused resources, clean up old snapshots/volumes/IPs, switch resource types, rebalance traffic, or shift batch schedules. Evaluate cost, performance, and risk for every change.

## 15. Runbook When Quota Nears Exhaustion or Hits Limit

When an alert fires, follow this sequence to avoid actions that worsen impact:

1. Verify quota name, provider, account/project, region, resource family, usage, limit, and data timestamp.
2. Determine whether the limit is hard/soft, adjustable/fixed, burst/rate/concurrent, or total count.
3. Check for provisioning failures, HTTP 429s, API errors, pending pods, autoscaler events, or rejected operations.
4. Compare against workload demand and real headroom; identify which resources are needed for core services.
5. Check upcoming deployments, failovers, batch runs, and recent changes that could raise usage.
6. If adjustable, submit a provider increase request per procedure with exact dimensions and proposed limit.
7. While waiting, trim non-essential consumption, clean up orphaned resources, or throttle background tasks per approved runbook.
8. If shifting traffic, verify the destination region has enough quota and capacity before failing over.
9. Monitor SLIs/SLOs and confirm load reduction or quota increases restore provisioning ability.
10. Update the incident, owner, ETA, and residual risk; tune thresholds and forecasts post-incident.

Never delete production resources arbitrarily, scale replicas below safe levels, or shift traffic to an unverified region. Recklessly freeing quota can cause data loss or break other workloads. Follow approved authorizations and change procedures.

## 16. Example Prometheus Rules for Forecasts and Throttling

The examples below assume the exporter standardizes metrics with matching labels:

```yaml
groups:
  - name: cloud-quota-forecast
    rules:
      - alert: CloudQuotaLikelyToExhaustSoon
        expr: |
          predict_linear(cloud_quota_usage[6h], 24 * 3600)
          >= on (provider, account, project, service, quota, region)
          cloud_quota_limit
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Quota likely to exhaust within 24 hours at current trend"
          description: "Inspect growth rate, source data, and quota increase request lead time."

      - alert: CloudApiThrottlingHigh
        expr: |
          sum by (provider, account, service, api, region) (
            rate(cloud_api_throttled_requests_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: high
          team: platform
        annotations:
          summary: "Cloud API experiencing sustained throttling"
          description: "Inspect request quotas, retries, and impact on provisioning operations."
```

The forecast rule projects usage 24 hours out from a 6-hour trend. It catches steady climbs early, though it can mispredict batchy or spiky usage. Pair it with current usage thresholds, data freshness checks, and capacity plans. The throttling rule tracks rejected request rates; `> 1` request/second is illustrative only and must be tuned per API and impact.

In production, add `for` durations, minimum sample guards, production scoping, and dedicated routes for critical quotas. Avoid lumping every API into one alert when different teams own them or APIs have independent quotas.

## 17. Scenarios to Test

Before enabling production alerts, test both quota telemetry and limit-breach behavior:

| Scenario | Expected Outcome | Alert/Check |
| --- | --- | --- |
| Usage climbs steadily past warning threshold | Alert fires before increase request deadline | Usage ratio, forecast, and lead time |
| Small quota has few absolute units left | Remainder alert fires even if percentage is moderate | Absolute headroom and single-scale need |
| One region runs out while another has spare quota | Alert identifies the constrained region accurately | Label scope does not aggregate away regions |
| Provider returns quota exceeded on VM creation | Hard-limit failure signal fires | API error and service impact |
| API returns 429 | Rate-limit alert and retry policy engage | Throttling rate, `Retry-After`, and queue |
| Quota API returns 403 or expired credentials | Collection error and stale-data alerts fire | Missing usage never treated as 0 |
| Quota API returns 429 due to excessive polling | Collector slows down and backs off | Quota pipeline does not self-throttle |
| Limit updates after provider approves increase | Limit metric updates and alert re-evaluates | Confirm timestamp/approval and new headroom |
| Exporter stops running | Missing-target/collection alert fires | Independent telemetry pipeline check |
| Scale-out during failover | Destination quota/capacity verified beforehand | Avoid shifting load to a near-full region |
| Batch usage spikes then drops | Forecast does not cause sustained false pages | Periodic baseline and condition persistence |
| Low capacity despite ample quota | Capacity alert identifies actual bottleneck | CPU/memory/disk/connection/queue metrics |

Drill using simulated data or sandbox environments. Never intentionally exhaust production quotas, spin up mass resources, or trigger provider throttling just to test alerts.

## 18. Key Principles to Remember

- Separate quota, capacity, rate limit, and budget; each requires distinct metrics and runbooks.
- Record quota scope, units, dimensions, owner, adjustability, and lead time.
- Monitor usage ratio, absolute remaining units, growth rate, and data freshness together.
- Never sum quotas across independent accounts, regions, or dimensions into a fake global limit.
- Compare exhaustion forecasts against increase lead time plus a safety buffer, not just one percentage.
- Monitor the quota collector/API so missing or stale data is never misread as zero usage.
- Track 429s/throttling, bursts, concurrency, retries, and `Retry-After` for rate-based quotas.
- Connect cloud quotas to autoscaling, node pools, IPs, storage, load balancers, and service SLIs/SLOs.
- Maintain runbooks for requesting increases, trimming consumption, cleaning up resources, and verifying failover capacity.
- Test forecasting, hard limits, rate limits, stale telemetry, regional exhaustion, and recovery in sandboxes or via simulated data.
