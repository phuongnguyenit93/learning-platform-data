# Distinguishing Local Failures from System-Wide Failures

When an API starts returning errors, the on-call team needs to know whether the incident is confined to a single pod, an availability zone (AZ), a region, or already impacting the entire system. This scope determines the response: isolating a group of instances, shifting traffic to a backup region, protecting data and quorum, or coordinating a wide-scale incident. Treating a local failure as system-wide can lead operations to shift traffic unnecessarily and overload healthy regions. Treating a system-wide failure as local leaves users across multiple regions impacted while responders address only a fraction of the symptoms.

In DEVOPS_ALERTING_STRATEGY, alerting must combine service health signals, SLOs, and user impact with a multi-region perspective and shared dependencies. Distinguishing local from system-wide is not just counting how many regions have alerts. It requires identifying the failure domain, measuring error rates per region and globally, inspecting request paths, dependencies, routing, control planes, and telemetry quality, and confirming scope via independent sources before failing over or escalating the incident.

## 1. Defining failure scope and failure domains

A failure domain is a boundary within which an incident can impact a group of components without necessarily spreading to other groups. In multi-region architectures, common boundaries include:

| Level | Example | Typical blast radius |
|---|---|---|
| Process/container | A single process, pod, or worker | A subset of requests handled by that instance |
| Node | A VM or physical machine | Workloads scheduled on that node |
| AZ/failure zone | An independent infrastructure zone within a region | Part of the capacity or replicas in the region |
| Region | A geographic/cloud region | Users routed to that region and workloads running there |
| Global service | API gateway, DNS, identity, control plane, or shared service | Multiple regions can be affected simultaneously |
| External dependency | Payment provider, CDN, identity provider, or upstream API | Requests depending on that provider, potentially across multiple regions |
| Client/network path | ISP, device, corporate network, or access route | A specific group of users or access path |

A **local failure** is a fault confined to one failure domain or an isolatable group of users/access paths while other independent domains continue serving normally. For example, one AZ experiences packet loss, or a database replica pool in one region exhausts connections.

A **system-wide failure** is a condition that degrades or removes serving capability across multiple independent failure domains, typically caused by a shared component, a global change, or multiple regions losing responsiveness together. "System-wide" must be defined per service: some services are global, some operate in a single country, and some cover a business journey spanning multiple services.

Do not equate "many alerts" with "system-wide." A fault in a single AZ can trigger hundreds of pod alerts; a global DNS fault may trigger only a few alerts yet impact all users.

## 2. Starting from user experience and SLIs

Before looking at CPU or the count of failing instances, identify where users are experiencing issues:

- Has the API or transaction success rate dropped?
- Have p95/p99 latencies increased in one region or multiple regions?
- Did the request rate drop due to lower demand, faulty routing, or users being unable to reach the service?
- Have timeouts, connection errors, or business failures changed by region, client type, or route?
- Which SLIs/SLOs are being violated, and at what scope is the error budget burn rate rising?
- Do synthetic probes from independent locations confirm the same symptoms?

Segment at minimum by `service`, `environment`, and `region`, and often add `route` or `dependency`. If the system has multiple tenant tiers or client platforms, use those dimensions when they help bound the blast radius and maintain controlled cardinality.

For example, an API has a global error ratio of 2%, while `region-a` alone is at 18%, and `region-b` and `region-c` are below 0.2%. This points toward a local incident. If all three regions jump to 15% simultaneously, check shared components such as DNS, identity, global gateway, shared databases, or a concurrently deployed release.

## 3. Determining blast radius across multiple dimensions

Blast radius is the set of users, requests, services, and resources actually impacted. Measure across multiple dimensions rather than merely counting regions:

- **Geography:** country, region, AZ, edge point, or CDN point of presence.
- **User journey:** login, checkout, search, upload, API read/write, or background jobs.
- **Audience:** all users, a tenant tier, a cohort, a client version, or a customer group.
- **Access path:** public ingress, private link, VPN, service-to-service, or partner network.
- **Dependency:** database, cache, message broker, identity provider, payment gateway, or DNS.
- **Time:** start time, spread time, failover time, and recovery time.

An incident can be geographically local yet functionally global. For instance, a shared identity provider hosted in one region can break logins across every region. Conversely, an ISP outage in one country can cause errors for users there even while services in every region remain healthy.

Display both absolute counts and ratios. 100 errors out of 200 requests is 50%; 100 errors out of 1 million requests is 0.01%. A ratio without a denominator is also misleading: a low-traffic region can show a high error ratio while affecting few users, whereas a large region can generate a huge volume of failed transactions even at a lower percentage.

## 4. Comparing each region against the global baseline

A multi-region dashboard should display simultaneously:

1. Error ratio per region.
2. Request volume per region to understand denominators and load.
3. Latency percentiles per region.
4. Success rate or business completion per region.
5. Global error ratio calculated from total good/bad events.
6. SLO burn rate per region and globally for the service.
7. Synthetic probes from independent locations.

Do not take a simple average of per-region error ratios to calculate the system-wide error ratio. The true global ratio must be computed from total failed requests divided by total eligible requests:

\[
\text{Global error ratio} = \frac{\sum_r \text{failed requests}_r}{\sum_r \text{eligible requests}_r}
\]

If region A has 100 errors out of 200 requests (50%) and region B has 100 errors out of 100,000 requests (0.1%), the unweighted average of the two ratios is 25.05%, whereas the pooled ratio is only about 0.2%. An unweighted average distorts the global impact.

Conversely, looking only at the global ratio can hide complete disruption in a smaller region. Both regional and aggregate views must be preserved.

## 5. PromQL examples for comparing failure scope

Suppose the application emits `http_requests_total` with labels `region`, `service`, `environment`, and `code`. The HTTP 5xx ratio per region can be computed as:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout",
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_requests_total{
      service="checkout",
      environment="production"
    }[5m])
  ),
  1e-9
)
```

The global ratio must omit the `region` dimension from the aggregation:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout",
      environment="production"
    }[5m])
  ),
  1e-9
)
```

These queries are examples; verify label names and how eligible requests are defined. If the metric also counts health checks or internal requests, exclude them per SLI conventions. If status codes use a different label, adjust the matcher accordingly.

To inspect request rate by region:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Do not interpret an error ratio when the denominator is 0 as zero errors. A region with no requests may have no traffic, be bypassed by routing, or have lost telemetry; check target availability and independent synthetic probes.

## 6. Indicators pointing toward a local failure

The following signs usually suggest a single affected failure domain:

- Error ratio or latency increases noticeably in only one region/AZ/cluster.
- Remaining regions still maintain traffic, success rates, and latencies near baseline.
- A specific group of nodes/pods shows distinct restarts, throttling, memory pressure, or network errors.
- Synthetic probes from one location fail while probes from other locations succeed.
- A region-specific route or dependency connection pool fails.
- The incident began after a change rolled out to only one region.
- Traffic shifted to another region can be served normally with sufficient capacity.

Example: `region-a` has packet loss between application and database; `region-b` and `region-c` still access the database normally. If the database is a shared cluster, verify whether network paths from the other regions are truly independent or using a shared endpoint/route.

A single indicator is not conclusive. Traffic in a healthy region might look low because the global load balancer has already drained traffic; therefore, inspect request counts, routing decisions, and synthetic probes together.

## 7. Indicators pointing toward a system-wide failure

The following signs suggest a widespread fault or shared component failure:

- Multiple independent regions show elevated error ratios and degraded latency in the same timeframe.
- Public synthetic probes from multiple locations fail with the same symptom.
- A shared dependency, DNS, identity, global gateway, certificate chain, or control plane is failing.
- A configuration change or release was applied simultaneously across regions and symptoms started afterward.
- Traffic from multiple regions times out reaching a common endpoint or provider.
- Failover to another region does not improve recovery because the backup region depends on the same failing component.
- Multiple different services are impacted while sharing a common platform layer.

System-wide does not necessarily mean every request everywhere fails. Only one critical journey or one shared dependency may be disrupted. State clearly "entire login flow affected" or "multiple regions unable to reach payment provider" rather than using a vague "system-wide" label.

## 8. Inspecting shared dependencies vs. regional dependencies

One common source of confusion is a dependency having a different topology from the service calling it. Map out:

| Dependency | Questions to verify |
|---|---|
| Database | Does each region have its own database, a read replica, or a single shared primary? Does failover involve quorum/replication lag? |
| Cache | Is the cache regional/local or a shared cluster? Will a cache outage shift load onto the database? |
| Message broker | Are clusters and partitions distributed by region? Do producers/consumers use a global endpoint? |
| Identity provider | Does token issuance/validation have local caching or depend on a global endpoint? |
| DNS | Do resolvers, authoritative nameservers, and records share a single point of dependency? |
| CDN/global load balancer | Does a control plane failure affect the serving data plane? Could health checks mistakenly drain a healthy region? |
| External API | Does the provider have separate regional endpoints? Do rate limits or outages apply account-wide? |
| Secrets/configuration | Is the secret store or configuration distribution control plane a shared point of failure? |

Diagram both the data path and the control path. An unavailable control plane does not mean the data plane stops immediately; some services keep serving with existing config but cannot update routes or scale. Conversely, a shared control plane can prevent multiple regions from updating credentials, certificates, or routes together.

## 9. Separating data-plane failures from control-plane failures

The **data plane** handles live traffic: receiving requests, executing business logic, calling dependencies, and returning responses. The **control plane** manages configuration, scheduling, provisioning, routing policies, or resource orchestration.

Examples:

- The API gateway continues handling requests under current config, but the control plane cannot update routes. This is a control-plane incident; immediate user impact may be low, but change/failover capability is constrained.
- The Kubernetes control plane is unreachable while running pods still serve traffic. Assess sustainability, rescheduling, rollouts, and autoscaling before concluding the data plane has failed.
- The DNS control plane cannot update new records, while resolver caches still return old records. Impact may appear gradually as cache TTLs expire.
- The global load balancer data plane fails to shift traffic even though the control-plane API is reachable. Users can still be impacted.

Alerts should specify which layer failed and which capabilities are affected. Do not classify every control-plane failure as SEV1 if live workloads still serve; however, assess the risk of prolonged incidents or inability to recover while the control plane is absent.

## 10. Checking routing and traffic distribution

A region with zero requests may be healthy yet receiving no traffic, or it may be disconnected from the global entry point. Verify:

- DNS resolution and TTLs from multiple resolvers/regions.
- Global load balancer/CDN routing decisions, health check results, and backend pool membership.
- Recent traffic shifts, failover events, weights, and policies.
- Ingress/gateway request counts versus application request counts.
- Whether client retries, connection reuse, and caching cause traffic distribution to differ from expectations.
- Whether a specific cohort or ISP is being routed to a faulty endpoint.

Compare request counts at the edge, gateway, and application. If the edge receives traffic while the application does not, the fault may be at the gateway/network or routing layer. If the application has no traffic while internal synthetic probes succeed, inspect global routing and the client path.

Do not shift traffic based on a single failing probe. Health checks must be sufficiently stable, representative of user journeys, and insulated from non-essential dependencies. Overly sensitive health checks can cause load balancers to drain a healthy region, pushing load onto remaining regions and triggering a broad outage via failover storm.

## 11. Quorum, replication, and failover risks

Cross-region failover is not always safe or instantaneous. For databases, brokers, or quorum-based systems, verify:

- How many replicas/voters are required to continue writes or elect a leader?
- What is the current replication lag and amount of unsynchronized data?
- Does the backup region have enough capacity to absorb shifted traffic?
- Does promoting a primary risk split-brain or two concurrent writers?
- Do clients retry non-idempotent requests, causing duplicate transactions?
- What conditions and approvals are required to fail back to the original region?

A network-isolated region may be unable to reach quorum while still having running processes. Never promote a replica or force quorum arbitrarily without understanding data-loss/split-brain risks. Follow runbooks and approval authorities for data operations.

When a failure is purely local, you can isolate an AZ or drain traffic in a controlled manner. When a failure is system-wide due to a shared dependency, failing over to another region may not help and can increase load on that dependency. Shift regions only after confirming the target region is sufficiently independent, healthy, and has capacity headroom.

## 12. How telemetry gaps can lead to false conclusions

A region with missing metrics is not necessarily error-free; its scraper, remote write, network, or collector may be broken. A global dashboard may display only regions still reporting telemetry, making an incident appear smaller than it is.

Check independent sources:

- Application and gateway metrics.
- Blackbox/synthetic probes running from outside the monitored region.
- Logs/traces stored in an independent system or remote collector.
- Cloud/provider status and routing events.
- DNS queries from different resolvers.
- Client-side telemetry or business transaction outcomes where available.
- Scrape health, target counts, remote-write lag, and ingestion delay.

Create dedicated alerts for telemetry gaps: expected targets missing, scrape failures, stale metrics, or abnormal drops in series counts. When telemetry is missing, the accurate state is `unknown`; never automatically interpret it as `healthy` or `0 errors`.

## 13. Decision matrix: local vs. system-wide

The following matrix helps standardize classification during an incident:

| Evidence | Provisional classification | Initial action |
|---|---|---|
| One pod fails, other replicas healthy, service SLI unchanged | Component-local | Isolate/restart per runbook, inspect node and rollout |
| One AZ fails, other AZs in same region healthy | AZ-local | Verify remaining capacity, reduce/drain AZ traffic in controlled fashion |
| One region breaches SLI, other regions stable | Region-local | Page region owner, check dependencies and failover readiness |
| Multiple regions fail on the same API/dependency | Cross-region/shared dependency | Open multi-region incident, engage dependency owner and coordinate jointly |
| Multiple services/regions fail after a global config change | Potential system-wide change | Halt rollout/rollback per authority, verify scope and coordinate incident |
| Metrics from one region disappear while external probes succeed | Observability-local | Fix telemetry pipeline; keep service status unknown until evidence arrives |
| External probes fail across regions while internal app metrics are normal | Edge/network/routing candidate | Check DNS, CDN, global LB, and client paths |
| A shared provider fails from every region | Shared external dependency | Trigger dependency runbook, circuit breakers/fallbacks if designed |

Initial classification can change as new evidence arrives. Record `suspected_local`, `suspected_global`, or `scope_unknown` early on; confirm only after cross-checking relevant regions and dependencies.

## 14. Designing regional and global alerts

Complementary alert layers should be established:

1. **Regional symptom alert:** a single region's SLI breaches threshold; route to the region/service owner.
2. **Global symptom alert:** aggregate system-wide SLI violates threshold; route to service on-call or incident commander.
3. **Dependency alert:** shared or regional dependency has faults; route to dependency owner.
4. **Telemetry/coverage alert:** unable to collect data in a region or probes lose connectivity; route to monitoring/platform owner.
5. **Routing/failover alert:** abnormal changes in traffic shift, health checks, or backend membership.

Do not use `region` alone as the grouping label for all alerts. Grouping should preserve actionable dimensions such as `service`, `environment`, `region`, `alertname`, and `urgency`. Group multiple alerts in the same region that share a cause; if two regions have different owners or mitigations, keep them distinct. Inhibition can suppress child alerts once a regional outage alert is confirmed, but it must not mask an independent symptom in another region.

### Example regional Prometheus rules

```yaml
groups:
  - name: multi-region-service-health
    rules:
      - alert: CheckoutRegionalErrorRateHigh
        expr: |
          (
            sum by (region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                code=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              ), 1e-9
            )
          ) > 0.05
        for: 5m
        labels:
          severity: high
          scope: regional
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout error rate high in {{ $labels.region }}"
          description: "Compare request volume, SLIs, dependencies, and probes across other regions."

      - alert: CheckoutGlobalErrorRateHigh
        expr: |
          (
            sum(
              rate(http_requests_total{
                service="checkout",
                environment="production",
                code=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum(
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              ), 1e-9
            )
          ) > 0.05
        for: 5m
        labels:
          severity: critical
          scope: global
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout error rate high system-wide"
          description: "Inspect each region, global routing, and shared dependencies."
```

The 5% thresholds are illustrative only; replace them with the service's SLIs/SLOs, minimum traffic thresholds, and burn-rate policy. The global alert measures the request-weighted pooled ratio, not an unweighted average of regional ratios. Add a minimum sample-volume condition to avoid alerting on a few rare requests during low-traffic periods.

## 15. Choosing a response: isolate, fail over, or coordinate globally

Responses should be based on the failure domain type and the independence of the target region:

**Isolate an instance/AZ:** appropriate when evidence shows a bounded fault, other replicas are healthy, and remaining capacity can handle the load. Monitor the impact of draining instances to avoid overloading the remainder.

**Fail over a region:** execute only when the target region is healthy, has sufficient capacity, required dependencies are reachable, replication/quorum are safe, and routing has been tested. Account for retries/idempotency and the risk of increasing load on shared dependencies.

**System-wide incident:** open a bridge/incident command when multiple regions or critical journeys are impacted; engage dependency, global routing, security, and platform owners; align messaging and stakeholder updates per policy.

**Insufficient evidence:** keep scope as unknown, expand independent checks, and engage telemetry/routing owners if visibility is missing. Avoid blind failover when you do not know whether the target region is healthy.

Any action involving data risk, primary changes, DNS, global routing, or disabling dependencies must follow runbooks and approval authorities. Record timestamps, actors, rationale, and outcomes in the incident timeline.

## 16. Runbook for diagnosing local failures

A regional/local runbook should guide the responder to:

1. Identify the affected service, region, AZ, cluster, version, and endpoints.
2. Compare SLIs, request volume, and synthetic probes against remaining regions.
3. Inspect nodes/pods, network paths, connection pools, and local dependencies.
4. Check deployments, configuration, or traffic changes applied only in that region.
5. Verify headroom in remaining AZs/regions before draining traffic.
6. Execute isolation or traffic shift per approved policy.
7. Monitor error ratio, latency, saturation, queues, and replication lag after the change.
8. Verify the faulty region is stable before returning traffic.
9. Document root cause, blast radius, and required follow-ups.

The runbook must specify stop conditions. If after isolation the remaining regions begin showing rising errors or hitting capacity limits, stop shifting further traffic and escalate to broader incident coordination.

## 17. Runbook for diagnosing system-wide failures

When multiple regions are affected together:

1. Confirm the incident via SLIs and probes from multiple independent vantage points.
2. List affected services, regions, journeys, and dependencies.
3. Locate shared components: DNS, identity, gateway, certificates, config, control plane, or external providers.
4. Check recent global changes and halt rollouts if evidence links them.
5. Protect data and quorum; avoid repeated failovers or creating split-brain.
6. Engage the incident commander and dependency owners; assign a single timeline coordinator.
7. Select tested workarounds/fallbacks; communicate limitations and risks.
8. Update scope, SLIs, and status on the defined communication cadence.
9. Verify recovery in every region, not just at a single global endpoint.
10. After stabilization, review inhibited/grouped alerts, detection time, and failover decisions.

A system-wide incident needs one unified timeline. Teams can still work separate workstreams, but owners, hypotheses, actions, and evidence must be recorded clearly to avoid conflicting changes.

## 18. Common pitfalls in scope classification

- **Counting alerts instead of measuring impact:** hundreds of pod alerts can still be just a single AZ-local failure.
- **Looking only at the global average:** a small region can suffer a total outage hidden by a large region's traffic.
- **Unweighted averaging of error ratios:** distorts the overall system error rate.
- **Treating a region without metrics as healthy:** scraping or remote-write may have failed.
- **Assuming multiple regions with the same alert name share one root cause:** they may be independent incidents.
- **Ignoring shared dependencies:** application instances in each region may appear normal while all waiting on one identity/payment provider.
- **Failing over too early:** shifting traffic overloads the target region or shared dependencies.
- **Overly sensitive health checks:** load balancers drain healthy backends and cause a failover storm.
- **Ignoring replication lag/quorum:** promoting a primary causes data loss or split-brain.
- **Confusing the control plane with the data plane:** management APIs are down while live requests keep serving, or vice versa.
- **Failing to segment by client/ISP:** an issue affecting only one access network gets labeled global.
- **Overly broad inhibition:** alerts in other regions get suppressed despite independent symptoms.

## 19. Testing local vs. system-wide discrimination

Testing should simulate incidents with varying blast radii and verify alerts, dashboards, routing, and runbooks respond accurately:

1. **Single pod failure:** confirm component-local alert fires, overall service SLI is evaluated accurately, and no global incident is opened.
2. **Single AZ connectivity loss:** verify AZ segmentation, check headroom, and route only to relevant owners.
3. **Single region failure:** fail regional synthetic probes and SLIs; confirm regional alert fires while global ratio remains accurately calculated.
4. **Multi-region failure:** simulate a shared dependency or global config failure; confirm global incident opens and dependency owners are engaged.
5. **Telemetry loss in one region:** stop scraper/remote write; verify scope transitions to unknown and telemetry alert detects missing data.
6. **DNS fault:** test resolver/authoritative paths separately; confirm separation between DNS control/data paths and client-region impact.
7. **External provider outage:** simulate provider failure across regions; confirm no futile failover to another region if the dependency remains shared.
8. **Misconfigured routing:** alter weights/health checks in a test environment; verify dashboards reveal the traffic shift and catch mistaken backend draining.
9. **Failover capacity:** simulate losing one region and shifting load; confirm target region has enough headroom and queues/latency stay within thresholds.
10. **Quorum/replication lag:** verify the runbook prevents promoting replicas when safety conditions are unmet.
11. **Global ratio weighting:** use two regions with significantly different request volumes; verify the pooled ratio equals total errors divided by total requests.
12. **Inhibition/grouping:** generate global and regional alerts together; verify only related secondary alerts are inhibited while regions with independent symptoms still surface.
13. **Client network fault:** simulate failure from a single ISP/edge; verify it is not labeled system-wide while backends are healthy.
14. **Recovery/failback:** recover the region and shift traffic back per criteria; confirm no oscillation or repeated failover.

After drills, measure time to determine blast radius, classification accuracy, unnecessary failover count, missed global incidents, telemetry-gap detection time, and per-region SLO compliance. Review false positives/false negatives with the on-call team and update thresholds, matchers, routing, and runbooks.

## 20. Template for recording multi-region incident scope

```text
Incident ID / service / environment:
Impact start and alert fired time:
Affected journeys / SLIs / SLOs:
Global error ratio and request volume:
Regional error ratio and request volume:
p95/p99 latency by region:
Synthetic probe locations and results:
Affected region / AZ / cluster / instances:
Healthy regions / AZs and capacity headroom:
Relevant client / ISP / network paths:
Shared dependencies and regional dependencies:
Data plane / control plane status:
DNS / global routing / health check changes:
Replication lag / quorum / data risk:
Telemetry freshness and missing regions:
Current classification: local / regional / cross-region / global / unknown:
Supporting evidence and counter-evidence:
Isolation / failover actions taken:
Approver and owner:
Post-change result and failback criteria:
Related dashboards / runbooks / queries:
Follow-ups and review date:
```

Before concluding whether a fault is local or system-wide, compare per-region SLIs against the request-weighted pooled ratio; verify request volumes, routing, synthetic probes, and telemetry; inspect dependencies and control planes; evaluate capacity, quorum, and replication prior to failover; and record the confidence level of your classification. When blast radius is established with evidence, the on-call team can choose the right coordination scope and reduce the risk of turning a small fault into a major outage through the wrong response.
