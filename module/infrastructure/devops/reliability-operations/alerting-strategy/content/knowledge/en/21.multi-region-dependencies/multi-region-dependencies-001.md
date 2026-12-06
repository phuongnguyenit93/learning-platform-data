# Evaluating Alerts by Region, Data Center, and Provider

A service may continue serving requests in one region while another region has lost availability. A data center may lose connectivity while remaining regions keep running. A cloud provider or SaaS dependency may experience an outage that degrades multiple services simultaneously. If you only monitor a single aggregate health check, signals from a small failure domain can be masked by healthy traffic elsewhere; if you alert on every component without understanding dependencies, the on-call team receives a flood of duplicate pages.

In `DEVOPS_ALERTING_STRATEGY`, multi-region alerting must clearly reflect the blast radius, failure domain, and relevant dependencies. On-call responders must be able to distinguish local failures from service-wide failures, failures in self-operated infrastructure from provider failures, and root-cause signals from user-facing impact. This lesson covers mapping dependencies, measuring per-region and global SLIs, detecting data center/provider outages, designing routing, and testing failover.

## 1. Why evaluate by failure domain

A failure domain is the boundary within which a single fault can cause simultaneous impact. Depending on the architecture, common scopes include:

| Failure domain | Example | Potential blast radius |
| --- | --- | --- |
| Instance/process | A process or pod crashes | A single replica or a subset of requests |
| Node/rack | Node, host, rack, or top-of-rack switch | A group of workloads sharing the same physical infrastructure |
| Availability zone/data center | A zone or data center loses power, network, or storage | Part or all of the workloads in that location |
| Region | Control plane, network, or regional service outage | Multiple zones and services within the region |
| Provider/service | Cloud API, DNS, CDN, payment gateway, or identity provider fails | Multiple regions or multiple services sharing the dependency |
| Global control plane | Shared identity, configuration, routing, or deployment control plane | Can impact the entire multi-region system even while regional data planes are still running |

Not all providers use the same terminology. An availability zone may correspond to one or more data centers; customers often do not know the exact physical boundaries. Therefore, use the failure domain names provided by the platform and do not infer physical location from zone names.

The goal of this hierarchy is to help alerts answer three questions: where the fault is located, which components are affected, and at what scope the recipient needs to act.

## 2. Mapping dependencies across services, regions, and providers

Before designing rules, you need to know which components a request traverses and which dependencies are shared across regions. A simple diagram might look like this:

```mermaid
flowchart TD
    U["Users"] --> G["Global DNS / CDN"]
    G --> R1["Region A"]
    G --> R2["Region B"]
    subgraph A["Region A"]
      R1 --> A1["API / App A"]
      A1 --> ADB["Database replica A"]
      A1 --> AP["Payment provider"]
    end
    subgraph B["Region B"]
      R2 --> B1["API / App B"]
      B1 --> BDB["Database replica B"]
      B1 --> BP["Payment provider"]
    end
    ADB <--> BDB
    AP --> P["External provider"]
    BP --> P
```

This diagram is illustrative only. When building an actual dependency map, document clearly:

- The services and responsible owners in each region.
- Shared global components such as DNS, CDN, identity, secrets, control planes, and message buses.
- Regional dependencies such as databases, caches, queues, NAT, load balancers, and storage.
- External providers such as payment gateways, email, SMS, SaaS identity, DNS, or observability backends.
- Replication paths, failover mechanisms, health checks, and traffic-shifting conditions.
- Which points are single points of failure even when the application runs across multiple regions.

A dependency deployed in two regions that shares a single account, credential, control plane, or vendor endpoint can still be a common point of failure. Do not assess independence based solely on the number of regions.

## 3. Standardizing labels to represent scope

Alerts need a stable set of labels that help recipients identify the failure domain and route appropriately. A suggested schema:

| Label | Meaning | Example |
| --- | --- | --- |
| `service` | Business service or managed component | `checkout`, `identity` |
| `environment` | Deployment environment | `production`, `staging` |
| `provider` | Provider or platform owning the dependency | `cloud-a`, `payment-vendor` |
| `region` | Standardized cloud region or serving region | `ap-southeast-1` |
| `zone` | Availability zone by provider code | `ap-southeast-1a` |
| `datacenter` | Internal data center code if available and permitted | `dc-sg-02` |
| `dependency` | Dependent component being checked | `orders-db`, `payment-api` |
| `failure_domain` | Failure scope level | `zone`, `region`, `provider`, `global` |
| `team` | Alert receiving team | `platform`, `payments`, `network` |
| `severity` | Response level | `critical`, `high`, `warning` |

Not every alert needs all labels. Only attach `datacenter` if the data source actually provides that information and operations can act at the data center level. If the provider does not expose physical locations, keep `zone`/`region` according to official definitions.

Do not put resource IDs, request IDs, trace IDs, or random instance names into labels just to represent scope; those fields can cause high cardinality spikes. Put instance details into annotations, logs, or dashboards for investigation.

## 4. Measuring per-region and global SLIs

An aggregate SLI can mask a local incident. For example, region A receives 90% of traffic and is healthy, while region B receives 10% of traffic and is completely failing. The global success rate may still be 90%, while all users routed to region B cannot use the service.

Monitor simultaneously:

- **Per-region SLI:** availability, error ratio, latency, and saturation for each region.
- **Per-zone/datacenter SLI:** when data and operational actions exist at the zone/DC level.
- **Global user SLI:** outcomes reflecting user experience across the whole system, properly weighted by real requests.
- **Dependency SLI:** availability, latency, and errors of providers/dependencies.
- **Failover SLI:** ability to shift traffic and serve load in the remaining regions.

Do not take a simple average of per-region success percentages if traffic volumes differ. For request-based SLIs, the overall ratio normally must be calculated as total successful requests divided by total valid requests; at the same time, keep each region separate to detect local failures.

Example query for error ratio by region:

```promql
sum by (service, environment, region) (
  rate(http_requests_total{outcome="error"}[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)
```

The global ratio can be computed from the sum of numerators and the sum of denominators:

```promql
sum(rate(http_requests_total{outcome="error"}[5m]))
/
sum(rate(http_requests_total[5m]))
```

The two queries answer two different questions. The global SLI shows the overall picture, while the per-region SLI shows where a problem is occurring. If a region has no traffic, division may yield no result; distinguish no-traffic from healthy using synthetic probes and availability telemetry.

## 5. Distinguishing a single-region failure from a global failure

A failure should only be called global when evidence shows multiple independent failure domains are affected together or a global dependency has failed. Do not infer a global outage solely from an alert in a single region.

| Evidence | Initial interpretation | Next check |
| --- | --- | --- |
| One region has elevated error ratio, other regions normal | Regional degradation | Check ingress, dependencies, quotas, and traffic in the failing region |
| Multiple zones in one region lose connectivity together | Region-level or shared regional dependency | Check regional network/control plane/provider |
| Multiple regions fail on the same external API | Shared provider or dependency may have an incident | Check independent probes, provider status, request errors, and credentials/quotas |
| Global DNS fails, regional endpoints still healthy when accessed directly | Global routing/DNS issue | Check resolvers, authoritative DNS, CDN, and cache propagation |
| A synthetic probe fails while RUM and real traffic are normal | Probe path/account/test data may be faulty | Check runner, secrets, network vantage, and fixtures |
| Multiple independent sources show user journeys failing | Strong evidence of global impact | Confirm SLO, user scope, and incident severity |

A provider status page is one reference source, not the sole proof. Status pages can lag behind reality or fail to reflect a specific tenant/region. Combine your own telemetry, synthetic probes from multiple networks, and provider information.

## 6. Detecting incidents at a data center or zone

When zone/DC data is available, monitor signals that help separate physical infrastructure failures from application bugs:

- Nodes/hosts lose heartbeats or become NotReady simultaneously.
- Network packet loss, connection resets, route flaps, or east-west connectivity loss.
- Increases in storage latency, IOPS, volume attachment failures, or replication lag.
- Load balancer/backend health drops concentrated in a single zone.
- Multiple independent services in the same failure domain generate errors simultaneously.
- External synthetic probes targeting that zone's endpoint fail while other zones succeed.

A single NotReady node is not enough to conclude an entire DC has failed. Conversely, multiple distinct workloads failing together in one zone can indicate a shared infrastructure fault. Cross-check against topology, timing, and independent observability sources.

If the provider hides physical data center locations, do not create synthetic DC-based alerts by guesswork. Use the zones or regions published by the provider and keep `failure_domain` aligned with the evidenced scope.

## 7. Evaluating provider and SaaS dependency failures

External dependencies can fail in many ways: unreachable endpoints, increased latency, quota/throttling, authentication failures, expired certificates, API changes, or incorrect returned data. A single provider may serve multiple services and regions, so its failure creates broad correlation.

For each critical provider, identify:

1. Which APIs/operations the service uses and their criticality.
2. Timeouts, retries, backoff, circuit breakers, and concurrency limits.
3. SLIs for availability/latency and error rate per operation.
4. Provider scope: global, regional, tenant-specific, or endpoint-specific.
5. Fallbacks or degraded modes that can be used without corrupting business data.
6. Contact/escalation paths and how to open a support case.
7. How to verify the provider has recovered and queued/backlogged requests are processed.

Do not page solely because a provider status page reports degraded if your service has no impact and requires no immediate action. At the same time, do not wait for status page confirmation if internal telemetry shows user transactions are failing.

## 8. Correlation: finding a common cause without masking symptoms

When multiple alerts fire together, look for shared dimensions:

- Same provider/dependency across different services.
- Same region/zone/DC across different dependencies.
- Same deployment time or configuration change.
- Same identity, DNS, certificate, network, or control plane.
- Same error code, timeout pattern, or latency distribution.

Correlation helps on-call responders recognize that a single root incident may produce multiple symptoms. However, correlation does not automatically prove causation. For example, multiple services timing out together may be due to a shared provider, or due to an internal network path or shared credential.

Keep alerts that reflect user impact, SLO burn, and critical dependencies. Grouping can consolidate notifications by `provider`, `region`, or `failure_domain`, but you should not merge services with different owners and different required actions into one hard-to-handle notification.

Inhibition can suppress secondary alerts once a root-cause alert is confirmed, but it must be scoped appropriately by `service`, `environment`, `region`, or `provider`. A global provider outage may inhibit known dependent warnings; it must not hide an independent alert in an unaffected region or a critical SLO alert that needs to show user impact.

## 9. Designing alert rules by region and provider

A regional rule should retain `region` in its aggregation so the failure domain is not collapsed. For example:

```yaml
groups:
  - name: regional-service-alerts
    rules:
      - alert: ServiceRegionalErrorRateHigh
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{outcome="error"}[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: high
          team: service-oncall
          failure_domain: region
        annotations:
          summary: "Service error rate increased in {{ $labels.region }}"
          description: "Check traffic, dependencies, and failover for the affected region."

      - alert: ExternalProviderErrorRateHigh
        expr: |
          (
            sum by (provider, dependency, region) (
              rate(dependency_requests_total{result="error"}[5m])
            )
            /
            sum by (provider, dependency, region) (
              rate(dependency_requests_total[5m])
            )
          ) > 0.10
        for: 5m
        labels:
          severity: high
          team: platform
          failure_domain: provider
        annotations:
          summary: "External dependency has high error rate"
          description: "Check provider, operation, and impact on dependent services."
```

These metrics and thresholds are illustrative. You must define `result` accurately, ensure numerator and denominator share the same label scope, handle zero-traffic cases, and calibrate `for` to match the SLO. If a provider has separate quotas per account or operation, keep that dimension in the metric and alert when needed for disambiguation.

To detect multiple regions degrading simultaneously, you can build an aggregate rule from regional alerts/recording rules. However, define what "multiple" means in region count and whether it is weighted by traffic; do not use a naive expression to declare a global outage if one region accounts for nearly all traffic.

## 10. Grouping and routing by failure domain

An Alertmanager route tree can route by team, severity, provider, or region:

```yaml
route:
  receiver: platform-default
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - failure_domain="provider"
      receiver: platform-oncall

    - matchers:
        - failure_domain="region"
        - severity=~"high|critical"
      receiver: regional-oncall
```

This is a simplified configuration; receivers must be declared in the full config and route ordering must be verified. If a provider alert affects multiple services, you can route to the platform/provider owner and attach the list of affected services. If each region has its own on-call rotation, keep `region` in grouping and routing.

Do not group by `provider` if alerts from different dependencies require different actions and have no shared owner. Conversely, if a provider incident is the root cause and central platform is responsible for coordination, a provider-level group can help reduce duplicate notifications.

Ensure the default receiver remains monitored. Alerts missing `region`, `team`, or `provider` must not disappear because they fail to match child routes; maintain a fallback route and monitor label quality.

## 11. Checking quorum, replication, and failover

For databases, message brokers, or distributed systems, losing a region is not just an endpoint failure. It can impact quorum, replication lag, write availability, or split-brain risk.

Monitor:

- Number of healthy members/quorum voters and ability to achieve quorum.
- Replication lag, replication queue, and catch-up time.
- Current leader/primary, election count, and failover status.
- Read/write availability by region and consistency mode.
- Fencing/lease mechanisms that prevent two primaries from writing concurrently.
- Capacity to serve load after failover, including quotas and capacity in the target region.

Do not fail over automatically just because a single health check fails. A network partition can prevent two sides from seeing each other while both are still running; transferring write authority without fencing can cause split-brain or data loss. Use quorum, independent health signals, and tested runbooks.

A surviving region is not guaranteed to have enough capacity to absorb all traffic. Before failover, verify compute/network quotas, database connections, caches, queues, provider limits, and dependency scaling capability in the target region.

## 12. Distinguishing the global control plane from regional data planes

A multi-region system typically has a control plane and a data plane with different failure modes:

- **Control plane:** manages configuration, deployment, identity, orchestration, routing, or provisioning.
- **Data plane:** handles live requests, accesses data, and communicates with runtime dependencies.

A control plane failure does not necessarily stop live requests immediately. Running workloads may continue serving, though you cannot deploy, scale, change routes, or issue new credentials. Conversely, one region's data plane may break while the global control plane continues operating.

Create separate alerts for the control plane and data plane. For example:

- Unable to deploy while live traffic is normal: control-plane degradation.
- Checkout requests failing in one region: regional data-plane impact.
- Unable to issue new tokens for any region: global identity/control dependency.
- Slow DNS updates while existing caches still serve: control-plane propagation risk.

Severity depends on sustainability and tolerance window. If a control plane failure leaves the system unable to recover from a subsequent fault, risk may be high even while current SLIs remain good.

## 13. Using synthetic probes from multiple vantage points

Independent synthetic probes help verify external access paths and distinguish application bugs from network/edge issues. Probes can run:

- From each region serving users.
- From a network outside the primary cloud provider.
- From an internal/cluster network to check east-west dependencies.
- Against public endpoints, regional endpoints, and critical dependencies.
- Along user journeys such as login, data reads, or sandbox transactions.

If all probes in the same cloud account share a resolver or egress gateway, they are not fully independent. When investigating a provider outage, understand which dependencies the probes share. A probe from outside the provider can help verify DNS/public endpoints, but it still does not replace RUM and request telemetry.

Record `probe_location`, `region`, `target`, and `journey` with bounded labels. Do not use dynamic IPs, run IDs, or URLs containing tokens as labels. When a probe fails, cross-check against other probes and real traffic before concluding the scope.

## 14. Handling provider incidents without triggering a retry storm

When an external dependency fails, synchronized client retries can overload the provider further and increase latency for requests that could still succeed. Check:

- Timeouts and error codes by operation.
- Retry policy, exponential backoff, and jitter.
- `Retry-After` headers or quota resets when the provider is throttling.
- Circuit breakers and bulkheads per dependency.
- Queue depth, queued request age, and business deadlines.
- Fallback/degraded modes and the conditions under which stale/fallback data is permitted.
- Idempotency so transaction retries do not create duplicate side effects.

Do not retry indefinitely. If a provider outage persists, shed load or open the circuit according to policy, route the alert to the provider owner, and notify service teams. Fallbacks are only safe when semantics are clear; for example, cached read data may tolerate some staleness, but you must never simulate payment success or confirm a transaction without a real result.

## 15. Runbook when receiving a multi-region/provider alert

On-call responders can follow this sequence:

1. Identify the alert name, service, environment, provider, region/zone/DC, and failure domain.
2. Check per-region and global SLIs; identify which regions are losing traffic or showing elevated errors/latency.
3. Compare synthetic probes from independent vantage points against RUM and request telemetry.
4. Check the dependency map to find global components or providers shared by multiple services.
5. Inspect recent deployments, configuration changes, certificates, DNS, networking, quotas, and provider status around the start time.
6. For databases/brokers, verify quorum, leader, replication lag, and fencing before failover.
7. Evaluate capacity/quotas in the target region before shifting traffic.
8. Decide on safe mitigation: shed load, trip circuit breakers, shift routes, enable degraded mode, or open a provider support case per runbook.
9. Keep SLO/user-impact alerts active to confirm impact and recovery.
10. Record the timeline, affected regions, provider case ID, incident coordinator, and exit criteria.

Do not mute regional alerts simply because the global SLI still looks good. Do not shift traffic solely because a provider status page reports an incident without first confirming the target region has sufficient capacity and consistent data.

## 16. End-to-end example: payment provider failing in a single region

An active-active checkout system in two regions shares a payment provider. Probes in `ap-southeast-1` show increasing payment authorization timeouts; `ap-northeast-1` remains healthy. The checkout error ratio in the first region rises, while the global ratio increases only slightly because traffic in the remaining region is healthy.

The on-call team executes:

1. Check the `ExternalProviderErrorRateHigh` alert by provider and region.
2. Confirm with payment journey probes from two vantage points and check request telemetry.
3. Determine whether errors are concentrated in the authorization operation or across the entire provider API.
4. Cross-check the status page/support case, without relying solely on that information.
5. Check retries, circuit breakers, and queues to prevent a retry storm.
6. Assess whether traffic can be shifted to a backup endpoint/provider without violating transaction consistency.
7. If only region A is affected, keep routing and alerting scoped to the region; do not suppress that region's checkout SLO signal.
8. Once the provider recovers, verify queued requests, transaction states, and SLIs have returned to normal before closing the incident.

The global SLI shows overall impact; the regional SLI shows where users are encountering errors; the provider alert identifies the likely root-cause dependency. All three signals must be preserved together so the on-call team makes the right decision.

## 17. Scenarios to test

| Scenario | Expected outcome | Verification |
| --- | --- | --- |
| A single zone loses connectivity | Zone/DC alert fires; other zones are not marked faulty if healthy | Scope labels, probes, and node/network telemetry |
| One region fails while global SLI stays good | Regional alert still fires | Ensure aggregates do not mask local faults |
| Multiple regions fail on the same provider | Correlated provider/dependency alert fires | Dependency labels, provider scope, and routing |
| Global DNS fails, direct regional endpoints healthy | Separate DNS/control-plane alert fires | DNS-based probes vs direct endpoint probes |
| A probe fails due to runner/secret | Separate probe health alert fires; do not declare global service outage | Runner, credentials, and vantage points |
| Provider throttling | 429 alert, backoff, and circuit breaker activate | Retry rate, Retry-After, queue age |
| Database loses one voter | Quorum and replication alerts accurately reflect state | Do not fail over if criteria are not met |
| Two-way network partition | Partition/quorum alert fires; split-brain prevented | Fencing, leases, and write availability |
| Failover to another region | Traffic shifts cleanly and target region has enough capacity/quota | Synthetic journeys, SLIs, and capacity headroom |
| Provider status page lags behind | Internal telemetry still detects impact | Do not depend on a single status source |
| Provider root-cause inhibition | Only properly scoped symptom warnings are suppressed | Critical SLO and independent faults still delivered |
| Region recovery | Alerts resolve after signals stabilize | Replication catch-up, SLIs, and synthetic probes |

Practice via staging, game days, or approved fault injection. Do not sever production DC/provider connectivity to test alerts without a plan, blast-radius limits, and a designated coordinator.

## 18. Key principles to remember

- Analyze by failure domain: instance, zone/DC, region, provider, and global control plane.
- Build a dependency map to identify components shared across regions.
- Keep per-region SLIs alongside global SLIs; never let healthy traffic mask local faults.
- Standardize provider/region/zone/failure_domain labels for accurate grouping and routing.
- Distinguish provider outages, regional infrastructure failures, control-plane issues, and isolated probe failures.
- Combine multiple sources of evidence: metrics, logs, traces, synthetic probes, RUM, and provider status.
- Preserve critical SLO/user-impact alerts; inhibit symptoms only when root cause and scope are confirmed.
- Check quorum, replication, fencing, and target capacity before failover.
- Monitor rate limits, retries, circuit breakers, and fallbacks when external dependencies degrade.
- Rehearse zone, region, DNS, provider, partition, and failover faults in controlled environments.
