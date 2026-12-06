# Choosing Resource Scope and Aggregation Level for Cloud Services

A cloud service can span multiple accounts, projects, regions, zones, clusters, namespaces, and individual resources. Looking only at account-level totals can let healthy regions mask a failing region. Alerting on every individual virtual machine or pod can flood on-call responders with hundreds of notifications for a single shared issue. Selecting the right resource scope and aggregation level ensures signals show where users are affected, which team can act, and how much detail is needed to investigate.

Within the DEVOPS_ALERTING_STRATEGY module, Grafana Cloud can centralize metrics, logs, traces, and cloud platform data to observe services across layers. However, collecting many data dimensions does not mean every dashboard or alert should preserve all of them. This lesson shows how to model resource scopes, standardize metadata, pick aggregations that match metric semantics, retain enough alert granularity, and control cardinality in multi-account or multi-region cloud environments.

## 1. Resource Scope Determines the Question a Signal Answers

Every metric describes an entity or set of entities over a time interval. Before writing a query, clarify the operational question:

- Is the cloud account collecting data completely?
- Is a project or subscription exceeding quota?
- Is a region experiencing degraded serving capacity?
- Is a cluster short on capacity?
- Is a namespace or workload failing?
- Does a specific resource need to be replaced, scaled, or isolated?
- Is the overall service breaching its SLO regardless of how many resources it runs on?

Each question requires a different scope. Quota alerts may fit the account/project level; loss of serving capability usually needs `service`/`region`; a full volume may need resource or volume-group scope; product SLOs generally aggregate by service and user journey.

Do not pick a scope just because a metric happens to carry that label. Start from the alert recipient and the action they can take, then decide which data dimensions to keep.

## 2. Hierarchical Model of Cloud Resources

Cloud platforms use different terminology and hierarchies, which can be normalized into a conceptual model:

~~~text
Organization / Folder
        |
        +-- Account / Subscription / Project
                |
                +-- Region
                      |
                      +-- Availability Zone
                            |
                            +-- Cluster / Managed service
                                  |
                                  +-- Namespace / Workload / Service
                                        |
                                        +-- Resource instance
~~~

For example, AWS typically organizes resources by account and region; Azure uses subscriptions, resource groups, and regions; Google Cloud uses organizations, folders, projects, and regions/zones. These concepts are not identical in permissions or lifecycle, so do not force them into one rigid physical hierarchy. Map them into standard dimensions such as `cloud_account`, `cloud_project`, `region`, and `zone`, while retaining provider-native IDs for investigation.

A provider-neutral telemetry model can use these labels:

| Label | Meaning | Example |
|---|---|---|
| `cloud_provider` | Cloud provider | `aws`, `azure`, `gcp` |
| `cloud_account` | Normalized account or subscription | `prod-commerce` |
| `cloud_project` | Project or resource grouping | `checkout-prod` |
| `environment` | Deployment environment | `production` |
| `region` | Serving or deployment region | `ap-southeast-1` |
| `zone` | Availability zone | `ap-southeast-1a` |
| `cluster` | Cluster or managed compute group | `prod-asia-01` |
| `namespace` | Logical namespace | `checkout` |
| `service` | Service owning the SLI/SLO | `checkout` |
| `workload` | Deployed workload | `checkout-api` |
| `resource_type` | Resource category | `vm`, `database`, `volume` |
| `resource_id` | Source resource ID | `i-...` or resource URI |
| `owner_team` | Responsible team | `payments` |

These names are a reference schema. Choose a consistent convention, maintain a mapping between standard names and native IDs, and specify which labels are mandatory per metric type.

## 3. Distinguishing Administrative, Deployment, and User Scopes

One resource can belong to an account yet serve multiple services; one service can span multiple clusters and regions; a request can enter a gateway in one region and execute in another. Distinguish three scope types:

- **Administrative scope:** account, subscription, project, folder, or resource group. Used for permissions, quotas, billing, and cloud governance.
- **Deployment scope:** region, zone, cluster, namespace, workload, and resource instance. Used for capacity, health, and infrastructure investigation.
- **Service/user scope:** service, route group, tenant cohort, or user-facing serving region. Used for SLIs, SLOs, and impact.

Do not assume a server's hosting region is always the region perceived by users. When traffic routes through CDNs, global load balancers, or active-active services, use dimensions that reflect the failure domain or where requests are served according to the SLI definition.

A good alert usually retains both `service` and one actionable scope dimension—for instance `service`/`region` for user-facing errors, `cluster` for capacity, or `resource_id` for a specific volume needing expansion. Administrative scope may belong on quota dashboards or alerts, but it does not need to appear on every page.

## 4. Choosing Aggregation Levels by Owner and Action

A practical rule is to choose the smallest scope at which the recipient can act, while remaining broad enough to avoid noise:

| Level | When Appropriate | Example Action |
|---|---|---|
| Organization | Governance or integration failure spanning multiple accounts | Check permissions and cloud connectivity status |
| Account / Subscription / Project | Quota, billing, API access, or telemetry interruption | Check quotas, IAM, budgets, or integrations |
| Region | Regional service degradation or capacity shortfall | Shift traffic, inspect regional dependencies |
| Zone | Independent failure domain that can be drained or failed over | Cordon, drain, or rebalance workloads |
| Cluster | Control plane, node pool, or cluster capacity | Scale node pools, inspect scheduler |
| Service / Namespace | Service SLI/SLO and impact | Roll back, scale workloads, or address dependencies |
| Workload / Resource | Individual instance, volume, or managed resource failure | Replace instance, expand disk, or fix configuration |

If 200 resources in one region simultaneously emit high CPU from a workload traffic surge, paging per resource does not help responders decide faster. Page at `service`/`region` and surface top resources on the dashboard. Conversely, if a single disk volume is nearly full and that exact volume needs expanding, alerting by `resource` or volume group is appropriate.

Not every metric must be rolled up to the service level. Preserve detailed data for investigation, but pick alert granularity based on action and ownership.

## 5. Establishing a Metadata and Tagging Contract

Cloud tags and telemetry labels form the foundation for cross-account aggregation. If the same service is tagged `checkout-api` in one account and `checkout` in another, service-level dashboards split into two groups or routing fails to locate the owner.

Define a minimum metadata contract:

- `service`: stable logical service identifier.
- `owner_team`: responsible team identifier.
- `environment`: `production`, `staging`, `development`.
- `cost_center` or `business_unit`: if needed for cost analysis.
- `region` and `zone`: following provider conventions.
- `managed_by` or `platform`: tool/team managing the resource.
- `resource_type`: standardized resource category.

A registry or inventory can map native resource IDs to `service`, `owner_team`, and `environment`. When a cloud provider does not support tags on certain resource types, supplement mappings from deployment metadata or the service catalog. Mappings need an owner and update cadence.

Never expose free-form user-entered tags directly as uncontrolled labels. Non-standard values, inconsistent casing, or missing tags fragment groupings and destabilize alert routing. Before aggregating, measure metadata completeness across resources and alert separately on untagged/unclassified resources.

## 6. Choosing Aggregations Matching Metric Semantics

PromQL aggregations must respect data semantics. No single default aggregation fits every cloud metric.

| Metric | Common Aggregation | Question |
|---|---|---|
| Request count / bytes counter | `rate` or `increase`, then `sum` | Total traffic or throughput |
| CPU usage cores | `sum` | Total cores consumed |
| CPU utilization ratio | `max` or weighted average | Is there a hotspot, or what is capacity-weighted utilization? |
| Memory working set | `sum` | Total memory in use |
| Memory utilization ratio | `max` or weighted average | Is any resource nearing its limit? |
| Disk free bytes | `min` | Which resource has the least space left? |
| Disk used bytes | `sum` | Total used capacity |
| Queue age | `max` | How long has the oldest item been waiting? |
| Error ratio | `sum(errors) / sum(requests)` | Request-weighted error rate |
| Histogram latency | `sum` buckets keeping dimensions and `le`, then `histogram_quantile` | Group-wide percentile |
| Cloud cost | `sum` by consistent currency and billing dimension | Total cost over period |

For counters, apply `rate` or `increase` before summing. For ratios, aggregate numerator and denominator separately before dividing. For histograms, keep the `le` label until quantile calculation. For gauges, choose `sum`, `avg`, `min`, or `max` based on the question and unit.

An average can hide hotspots. A `max` can highlight one faulty instance without showing how much of the service is impacted. Dashboards often benefit from showing both aggregate and extreme views.

## 7. Aggregating CPU by Service and Region

Suppose a normalization pipeline exports two gauges:

- `cloud_resource_cpu_usage_cores`: CPU cores actively used per resource.
- `cloud_resource_cpu_capacity_cores`: total CPU core capacity of that resource.

Capacity-weighted CPU utilization at the `service`/`region` level:

~~~promql
sum by (service, region) (
  cloud_resource_cpu_usage_cores{
    environment="production"
  }
)
/
clamp_min(
  sum by (service, region) (
    cloud_resource_cpu_capacity_cores{
      environment="production"
    }
  ),
  0.001
)
~~~

This division sums active cores over total capacity cores, weighting larger resources proportionally. It differs from taking a simple `avg` of per-instance CPU utilization ratios, which weights a 2-vCPU instance and a 64-vCPU instance equally.

To detect hotspots, use `max`:

~~~promql
max by (service, region) (
  cloud_resource_cpu_utilization_ratio{
    environment="production"
  }
)
~~~

You can display both weighted utilization and max utilization. If weighted utilization is low while max is very high, a subset of resources may have load imbalance. If both are high, the entire pool may lack capacity.

The metric names above are illustrative standardized names, not default names across all Grafana Cloud integrations or cloud providers. Check the actual metrics in your data source before deploying queries.

## 8. Aggregating Memory and Storage

For memory, compute capacity-weighted utilization by `service`/`region` from total working set and total capacity:

~~~promql
sum by (service, region) (
  cloud_resource_memory_working_set_bytes{
    environment="production"
  }
)
/
clamp_min(
  sum by (service, region) (
    cloud_resource_memory_capacity_bytes{
      environment="production"
    }
  ),
  1
)
~~~

This reflects utilization against total capacity. To spot resources nearing memory exhaustion, use max utilization:

~~~promql
max by (service, region) (
  cloud_resource_memory_utilization_ratio{
    environment="production"
  }
)
~~~

For storage, total used space and minimum free space answer two distinct questions:

~~~promql
sum by (service, region) (
  cloud_resource_disk_used_bytes{
    environment="production"
  }
)
~~~

~~~promql
min by (service, region) (
  cloud_resource_disk_free_bytes{
    environment="production"
  }
)
~~~

Total disk used helps capacity planning or cost allocation; minimum free bytes identifies the most endangered volume. When volumes vary widely in size, per-volume utilization percentage may be more informative than raw free bytes. When an alert requires responders to expand a specific volume, retain `resource_id` or `volume_id` in the alert; when alerting on overall service storage capacity, aggregate by `service`/`region` and list volumes on the dashboard.

## 9. Aggregating Network and Request Metrics

Network bytes are typically counters. Compute rates first before summing by `service` and `region`:

~~~promql
sum by (service, region) (
  rate(cloud_network_transmit_bytes_total{
    environment="production"
  }[5m])
)
~~~

If you need visibility by zone, preserve `zone` in the aggregation. Do not retain `resource_id` in a service-level alert unless each interface or instance genuinely needs a separate page.

For requests, calculate the request-weighted error ratio by `service`/`region`:

~~~promql
sum by (service, region) (
  rate(service_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(service_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

This is a service/region-level SLI weighted by request volume. Never average per-pod or per-zone error ratios to compute an overall ratio; sum errors and total requests first before dividing.

If a service has `route_group` dimensions with different SLOs, preserve `route_group` in both numerator and denominator. If the target is a whole-service SLO, omit `route_group` from both sides. Scope must stay consistent between numerator and denominator.

## 10. Preserving Histogram Labels When Computing Latency

Cloud managed services and applications can expose latency histograms. When aggregating histograms across instances, preserve the `le` label until calling `histogram_quantile`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, le) (
    rate(service_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

To calculate service-wide p95 across all regions, omit `region` from `sum by` and the output. To catch one degraded region while others remain healthy, preserve `region`. Never average per-instance p95 values to produce a group p95; always sum buckets first, then calculate the quantile.

Verify bucket boundaries have adequate resolution around your SLO threshold. Coarse histogram buckets can degrade quantile estimates. For summary metrics whose quantiles cannot be summed across resources, understand their limitations before attempting cross-resource aggregation.

## 11. Choosing Different Scopes for Alerts and Dashboards

Dashboards often need deep drill-down, whereas alerts need fewer dimensions and clear actions.

| Purpose | Suitable Scope | Dimensions to Keep |
|---|---|---|
| Product availability SLO | Service | `service`, `environment` |
| Regional SLO | Service/region | `service`, `region`, `environment` |
| Node pool capacity | Cluster/node pool | `cluster`, `node_pool`, `region` |
| Nearly full volume | Resource/volume | `service`, `region`, `volume_id` |
| Cloud API quota | Account/project/service API | `cloud_account`, `cloud_project`, `api` |
| Missing cloud integration data | Account/region/integration | `cloud_provider`, `cloud_account`, `integration` |
| Cost by owner | Account/service/cost center | `cloud_account`, `service`, `owner_team`, `currency` |
| Investigating a hot instance | Resource | `resource_id`, `resource_type`, `cluster` |

A dashboard can display a table of top resources by CPU or disk for drill-down. Pages should fire at the `service`/`region` level when responders act on the group; retain `resource_id` only when individual resource action is required.

Do not create a paging rule per individual resource expecting Alertmanager grouping to solve everything. Grouping only consolidates notifications; it does not reduce the series Prometheus must store and evaluate, nor does it fix an over-cardinality metric schema.

## 12. Controlling Cardinality When Monitoring Many Resources

Cardinality multiplies across label combinations. A metric with 10,000 `resource_id`s, 8 regions, 5 environments, and additional dimensions can produce huge series counts. Adding unstable labels such as `request_id` or `container_id` causes cardinality to grow rapidly over time.

Guidelines:

- Never put user IDs, request IDs, emails, dynamic URLs, or tokens into metric labels.
- Use stable `service` and `workload` names instead of random instance names for service-level alerts.
- Keep `resource_id` in detailed metrics when needed for investigation, but do not propagate it by default into recording rules and alert outputs.
- Constrain `route_group`, `owner_team`, and `environment` to controlled vocabularies.
- Offload high-cardinality details to logs/traces or inventory lookups.
- Track active series, series churn, and ingestion costs.
- Review new labels before rolling them out across all cloud accounts.

A useful pattern is a two-tier data model: raw/high-detail telemetry for investigation under appropriate retention and sampling policies; recording rules or derived metrics at `service`/`region` scope for routine dashboards and alerts. Do not strip away details teams still need to trace specific resources; manage them intentionally within storage limits.

## 13. Normalizing Multiple Cloud Providers Without Losing Origin

An environment may span AWS, Azure, Google Cloud, and Kubernetes. Metric names, units, collection intervals, and provider semantics can vary. Before aggregating across providers, normalize:

- Metric names and measurement semantics.
- Units: bytes, seconds, ratios, cores, or currency.
- Metric types: counter, gauge, histogram, or cumulative distribution.
- Resource types and identifiers.
- Region/zone mappings.
- Environment, service, and owner mappings.
- Timestamps, scrape intervals, and data lag.
- Missing, stale, or delayed values.

Never sum metrics with different units. Never compare CPU percentages if one provider reports against host capacity and another against container limits without normalizing semantics. Retain `cloud_provider` and `native_resource_id` to trace back to the source when needed.

A normalization layer can produce standardized metrics, but it should not strip the `provider` label if remediation differs across clouds. When a service-level alert spans multiple clouds, responders need to know which provider's resources are affected.

## 14. Handling Sampling Intervals and Missing Data

Cloud provider metrics may be polled via APIs on schedules different from Prometheus scrapes. Some integrations update every minute, while billing metrics update in batches with much longer lag. Aggregating series of different freshness can make dashboards appear as though every resource reflects the exact same moment.

Before writing an alert:

- Verify metric timestamps and update intervals.
- Pick `rate` windows aligned with collection cadence.
- Distinguish true zero from missing data.
- Monitor stale series and API/scrape errors.
- Never treat absent series as 0% utilization.
- Use inventory or expected-resource metrics to catch disappearing resources.
- Mark cost/billing data explicitly as delayed and never use it as a real-time availability signal.

For instance, a resource may stop sending CPU metrics because it was deleted, lost API permissions, or its integration failed. An aggregate CPU alert could silently drop because that resource vanished from the sum. Therefore, maintain an independent signal tracking inventory/coverage and expected resource counts.

## 15. Separating Resource Alerts from User-Impact Alerts

High CPU does not automatically equal user impact. A workload can run at 90% CPU while meeting its SLO; conversely, a service's error ratio can spike due to an external dependency even while CPU sits near zero.

Design two signal layers:

- **Resource health:** CPU, memory, disk, network, quotas, throttling, and instance status. These reveal emerging risks or guide investigation.
- **User/service impact:** availability, error ratio, latency, throughput, queue delay, and SLO burn rate. These show whether the service is failing user objectives.

Use resource alerts as warnings or diagnostics, and use SLO/user-impact alerts to drive paging. Still, some resource conditions justify standalone pages—such as a critical database disk nearly full or quota exhaustion ahead of a scheduled traffic surge. Base severity on consequences and remaining time to act, not raw percentage thresholds alone.

## 16. Recording Rules for Aggregation Layers

Recording rules standardize shared calculations. For example, record CPU usage and capacity at `service`/`region` scope:

~~~yaml
groups:
  - name: cloud-service-capacity
    interval: 1m
    rules:
      - record: service_region:cloud_cpu_usage_cores:sum
        expr: |
          sum by (service, region) (
            cloud_resource_cpu_usage_cores{
              environment="production"
            }
          )

      - record: service_region:cloud_cpu_capacity_cores:sum
        expr: |
          sum by (service, region) (
            cloud_resource_cpu_capacity_cores{
              environment="production"
            }
          )

      - record: service_region:cloud_cpu_utilization:ratio
        expr: |
          service_region:cloud_cpu_usage_cores:sum
          /
          clamp_min(
            service_region:cloud_cpu_capacity_cores:sum,
            0.001
          )
~~~

Metric names in the example are custom standardized names. Ensure recording rule names and label sets follow repository conventions. If a `service`/`region` could be missing from one side, check vector matching and missing data rather than letting the ratio disappear silently.

You can add cluster-level or workload-level recording rules when dashboards or alerts genuinely consume them. Do not precompute every `account × region × cluster × namespace × resource` combination just in case; series counts and query overhead can grow substantially.

When changing label schemas, update recording rules and alert rules in a compatible order. An aggregation rule that drops `region` cannot recover `region` in downstream alert rules.

## 17. Choosing Alert Level and Alertmanager Grouping

Alert instance scope and Alertmanager `group_by` are two separate choices. PromQL or rule labels decide which labels an alert instance carries; Alertmanager uses `group_by` to bundle alerts into notification groups.

Example `service`/`region` alert:

~~~yaml
groups:
  - name: cloud-service-alerts
    rules:
      - alert: CloudServiceCpuSaturation
        expr: service_region:cloud_cpu_utilization:ratio > 0.9
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "High CPU capacity in {{ $labels.service }} / {{ $labels.region }}"
          description: "CPU usage exceeded 90% continuously for 10m; inspect regional workload and capacity."
~~~

Alertmanager can group by:

~~~yaml
route:
  receiver: platform-oncall
  group_by: ["alertname", "service", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

If the rule already aggregates by `service`/`region`, each alert instance represents one `service`/`region` pair. Grouping bundles alerts of the same kind within that scope. If you omit `region` from `group_by`, a notification may contain multiple regions; templates must iterate over alert members rather than assuming `region` is a common label.

Do not include `resource_id` in `group_by` unless each resource needs an independent notification. If resource-level detail is solely for investigation, keep it in dashboards or controlled annotations.

## 18. Managing Cost and Usage by Scope

Billing/cloud cost data is typically analyzed by `account`, `project`, `service`, `region`, `owner_team`, and `cost_center`. Total cost can be summed across time and dimensions when currency and allocation rules are consistent.

Example standardized cost metric:

~~~promql
sum by (cloud_account, service, region, currency) (
  cloud_cost_amount{
    billing_period="current"
  }
)
~~~

The metric name and `billing_period` label here are an illustrative schema. Cost data can arrive delayed, receive retroactive adjustments, or be allocated after a billing period closes. Never use delayed cost metrics in place of near-real-time availability or capacity alerts.

Before summing costs across accounts/providers, normalize currency or keep `currency` in the grouping. Never add USD and EUR into one meaningless number. Separate direct resource costs from shared costs allocated to services; document the allocation method and tag confidence.

Cost anomalies can be alerted at `account`/`project`/`cost_center` level; resource utilization should be alerted at `deployment`/`service`/`resource` level depending on the required action. Both signals can appear together on dashboards without mixing units.

## 19. Example: Selecting Scope in a Multi-Region Scenario

Suppose checkout runs in two regions, each with three clusters. A managed database service is shared by workloads within each region.

Reasonable scope choices:

| Signal | Scope | Why |
|---|---|---|
| Checkout error ratio | `service`/`region` | Detects users affected in a specific region |
| Checkout p95 latency | `service`/`region`/`route_group` if SLO is per-flow | Separates checkout from read traffic |
| Node pool CPU | `cluster`/`node_pool` | Platform team can scale or rebalance workloads |
| Database disk free | `database resource`/`volume` | Must act on the exact resource |
| Cloud provider API quota | `account`/`project`/`API` | Quotas are governed at administrative scope |
| Cloud cost | `account`/`service`/`cost_center` | Supports cost allocation |
| Missing cloud metrics | `account`/`region`/`integration` | Catches revoked permissions or stopped collection |

If region A experiences a database issue, checkout's error ratio in region A spikes while region B stays healthy. A `service`/`region` alert routes to the right team and informs failover. A resource-level database alert provides investigative evidence. An account-level alert should not replace those two signals when the account hosts multiple independent services.

## 20. Testing Scope and Aggregations

Before deploying, build test cases covering both normal data and edge cases:

| Scenario | Expected Result |
|---|---|
| One resource at high CPU, others low | Max utilization catches the hotspot; weighted average reflects overall load |
| One region fails, another stays healthy | `service`/`region` alert fires only for the failing region |
| Two providers use different units | Never summed prior to unit normalization |
| Resource vanishes from inventory | Missing-resource/telemetry check flags it; total does not silently dip |
| A `service` label is missing | Alert routes to metadata fallback or is caught by data-quality check |
| Low or zero traffic | Ratio is not misinterpreted as healthy |
| Multi-instance histogram | Buckets are summed before quantile calculation, preserving `le` |
| Costs in different currencies | Not summed together without currency conversion |
| Adding `resource_id` to a rule | Cardinality and alert instance count evaluated prior to rollout |
| One resource mapped to multiple services | Ownership clearly resolved without unintended double counting |

Use `promtool check rules` and `promtool test rules` to verify Prometheus expressions. Use Grafana Explore to inspect real labels and samples; dashboards should support drilling down from `service`/`region` to `cluster`/`resource`. Test firing, resolved, missing data, and routing to the right owner.

Do not inspect only final numeric values. Check the output label set as well; an accurate CPU ratio missing `region` can still produce an unactionable alert.

## 21. Process for Choosing Resource Scope and Aggregation Level

A repeatable process for every metric or alert:

1. State the operational question and required action.
2. Identify the service owner and failure domain.
3. Pick the appropriate administrative, deployment, or user scope.
4. Confirm metric type, units, and sampling interval.
5. Normalize cloud provider, account, project, region, and owner metadata.
6. Choose the right aggregation: `sum`, `max`, `min`, weighted ratio, or histogram quantile.
7. Keep identical label sets on numerator/denominator and retain `le` for histograms.
8. Select the lowest actionable alert level that does not introduce noise.
9. Control cardinality and separate detailed metrics from derived metrics.
10. Verify missing-telemetry checks and inventory coverage.
11. Confirm grouping, routing, and dashboard drill-down.
12. Test multi-region, multi-account, and multi-provider cases prior to rollout.

Document why each scope and aggregation was chosen. When a service expands to new regions, adds accounts, or changes owners, revisit schemas and recording rules so results keep reflecting the live topology.

## 22. Cloud Dashboard and Alert Review Checklist

**Scope and ownership**

- Is scope tied to a concrete action and owner?
- Are account/project, region/zone, cluster/workload, and service/user impact clearly separated?
- Do `service`, `owner_team`, `environment`, and `region` use a stable vocabulary?
- Does inventory detect untagged or missing resources?

**Aggregation**

- Are counters passed through `rate`/`increase` before `sum`?
- Are ratios computed from summed numerator and denominator?
- Do gauges use `sum`/`avg`/`min`/`max` meaningfully?
- Should CPU/memory utilization use a capacity-weighted average?
- Do histograms keep `le` until quantile calculation?
- Is cost normalized by currency and billing period?

**Cardinality and data**

- Are there unnecessary high-cardinality labels?
- Is `resource_id` kept only where needed for action/investigation?
- Are cloud metric sampling intervals and delays understood?
- Are missing series distinguished from zeros?
- Are metric names and units normalized across providers?

**Alerts and dashboards**

- Do alerts page at user/service level, or at resource level only when individual handling is required?
- Are `region`/`cluster` preserved when regional isolation matters?
- Does grouping preserve context?
- Do dashboards offer drill-down from service to resource?
- Have firing, resolved, missing data, and routing been tested?

Choosing resource scope and aggregation level is a semantic operational decision, not merely adding or dropping labels. When scope mirrors ownership and failure domains, aggregations preserve metric semantics, cloud metadata is standardized, and cardinality stays bounded, Grafana Cloud provides both service-level views to protect SLOs and resource-level detail for root-cause investigation. Responders receive actionable alerts while retaining a clear path back to underlying evidence.
