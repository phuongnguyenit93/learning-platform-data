# Combining Observations from Multiple Vantage Points to Avoid Single-Point False Alarms

A check from a single monitoring host only reveals what happens along the path between that host and the service at the time of measurement. If a probe in one region loses DNS, hits a routing fault, or is blocked by a firewall, it may report the service unreachable even though users in other regions operate normally. Conversely, a probe placed close to the service may succeed while distant users experience failures due to CDN, DNS, peering, or an inter-region network link.

For alerts to accurately reflect user experience, you must combine observations from multiple independent vantage points, understand how representative each location is, and separate probe-side faults from service faults. Do not turn multiple probes into mechanical majority voting: a region with heavy user volume or a critical business flow may need higher weight, while probes sharing an ISP, DNS resolver, or underlying infrastructure can fail together from a single cause.

This lesson belongs to the **Multi-Region and Dependencies** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module teaches how to design actionable operational alerts grounded in service health, SLOs, and user impact; set thresholds, reduce noise with grouping and inhibition, route to on-call teams, build runbooks, and test alerting pipelines. Combining multi-vantage observations helps an alerting system separate global incidents, regional incidents, and isolated probe failures.

## 1. Why a single vantage point is insufficient

Each probe sees only one slice of the system. Results depend on probe location, DNS resolver, ISP, Internet routing, cloud region, caches, and how the probe executes requests.

For instance, a website has backends running in three regions. A single probe placed in region A loses connectivity to its DNS resolver. The probe times out and pages on-call, while users in regions B and C access the site normally. If the on-call team immediately rolls back the backend, that action adds risk while the real cause sits in region A's observation path.

The opposite scenario is also common: an internal probe inside the same VPC reaches the service via a private endpoint, yet users in another region cannot reach the public endpoint due to a CDN or BGP routing failure. A green internal probe does not prove the external service is healthy.

Common blind spots include:

- **Local network path faults:** an ISP, peering link, NAT gateway, or route affecting only one area.
- **Resolver-specific DNS faults:** one resolver returning stale records, SERVFAIL, or failing to resolve the domain.
- **Deployment region faults:** one region losing serving capacity while other regions keep running.
- **Geographic dependency faults:** a CDN edge, payment gateway, identity provider, or database endpoint failing only from certain regions.
- **Monitoring system faults:** probe agents losing connectivity, running out of resources, drifting clocks, or reporting results late.
- **Path divergence:** probes using IPv4 while users use IPv6, or probes calling internal endpoints instead of real public endpoints.

Therefore, the question to answer is not simply "did the probe fail?" but "which users may be encountering errors, from where, on which journey, and through which dependency?"

## 2. Designing the set of vantage points

### 2.1. Choosing representative locations

Select locations based on where users are, serving architecture, and network risk. A set may include:

- Geographic regions with significant traffic or revenue.
- Cloud regions where the service is deployed.
- Different ISPs or access networks if the product relies on the public Internet.
- One or more vantage points outside the organization's infrastructure.
- Internal probes to check paths between components separately.
- Locations close to critical dependencies such as CDN, DNS, identity providers, or payment gateways.

Not every country needs a probe. Choose locations to cover distinct network paths and meaningful user cohorts. For a service with users concentrated in a single market, ensure sufficient vantage points in that market before expanding to low-traffic regions.

Distinguish geographic location from independence. Two probes placed in two cities but running inside the same cloud provider, using the same DNS resolver, and sharing an egress gateway may still share a single point of failure. Location diversity only helps when there is sufficient diversity in networks, resolvers, providers, or paths.

### 2.2. Combining multiple observation types

Different measurements answer different questions:

| Observation type | What it measures | Limitations to understand |
|---|---|---|
| External synthetic check | Simulated user journey from specific locations | May differ from real users' browsers, devices, accounts, and behavior |
| Blackbox HTTP/TCP/DNS probe | Connectivity, name resolution, TLS, and endpoint response | Often tests only a single step or single request |
| Real User Monitoring (RUM) | Actual user experience by region, device, and network | Data arrives with delay, needs sufficient sample size, and can be constrained by privacy |
| Server-side telemetry | Backend health, error rate, latency, and saturation | Does not fully reflect the path from users to the edge |
| Internal service-to-service probe | Connectivity and behavior of dependencies on private networks | Does not prove public ingress or Internet experience is healthy |
| Telemetry from CDN/DNS/provider | Status of edges, resolvers, and provider-managed dependencies | May have reporting lag, different scope, or different metric definitions |

No single signal represents the full experience. Combine multi-location synthetic checks with RUM, server-side SLIs, and dependency telemetry for cross-verification.

### 2.3. Placing probes on critical user journeys

Probes should execute the steps real users must complete. For example, a login journey might include DNS lookup, TLS handshake, calling the auth endpoint, receiving a token, and accessing an authenticated API. Checking only whether the homepage returns HTTP 200 may stay green while login is broken.

For each journey, define:

- Endpoints and protocols to test.
- Dependent steps and execution order.
- Business success criteria, not just HTTP status codes.
- Reasonable timeouts and retries.
- Test accounts, test data, and safe rate limits.
- Locations, schedule, and collection frequency.
- Journey owner and runbook upon failure.

Separate probes for public paths and private paths when the two paths carry different risks. Label clearly so dashboards do not accidentally aggregate results across both check types.

## 3. Aggregating results from multiple locations

### 3.1. Determining per-location state

Before aggregating, normalize each probe's outcome into comparable states:

- **Healthy:** the check completed and met success criteria.
- **Unhealthy:** the probe executed and confirmed an error, such as DNS failure, TLS error, timeout, or invalid business result.
- **Unknown:** no reliable result is available, the agent lost connectivity, data is too stale, or the check did not complete.

Unknown does not mean Healthy. If an agent fails to report data, never count it as a passing vote. At the same time, a disconnected agent alone is not definitive proof that the application is broken.

Each result should carry timestamp, location, probe type, endpoint, configuration version, response time, error code, and the health status of the probe agent itself. Data must be sufficiently fresh before entering aggregation.

### 3.2. Distinguishing single-point, single-region, and multi-region failures

An initial classification table can be used:

| Observation pattern | Likely interpretation | Verification action |
|---|---|---|
| One probe Unhealthy, other independent probes Healthy | Local fault in probe, resolver, or network path; could also affect a narrow user group | Check agent, ISP, DNS, RUM, and a second probe in the same region |
| Multiple probes in one region Unhealthy, other regions Healthy | Regional incident, ISP, CDN edge, or local dependency | Compare networks in the region, inspect region/edge and user impact |
| Multiple independent regions Unhealthy together | Broad incident, shared dependency fault, or global change | Inspect backend, authoritative DNS, CDN, identity, and overall SLIs |
| Probes Unhealthy while RUM and server-side SLIs are normal | Possible observation-path fault or mismatch between synthetic path and real users | Inspect scripts, credentials, endpoints, and agents; do not ignore automatically |
| Probes Healthy while RUM or user SLIs degrade | Probes do not adequately represent the affected journey or user cohort | Add missing segments, devices, ISPs, regions, and business steps |
| Many probes Unknown | Observability system may be experiencing an incident | Check ingestion pipeline, agent fleet, and independent telemetry sources |

This table guides investigation rather than establishing root cause. A fault affecting only customers of a single ISP is still a real user incident even if only one cluster of probes turns red. Factor in user count, traffic, and journey criticality before downgrading an alert.

### 3.3. Choosing an appropriate quorum policy

Quorum is a condition requiring a minimum count or percentage of probes to agree before triggering an alert. Examples:

- N-of-M: at least 2 of 3 independent probes fail.
- Percentage: at least 60% of valid probes in a group fail.
- Regional: at least 2 locations in the same geographic region fail.
- Weighted: total weight of failing locations exceeds a configured threshold.

Quorum reduces single-point false alarms, though there is no universal number for every service. Base the policy on:

1. Number of truly independent probes and correlation among them.
2. How representative each location is of users.
3. Severity if a single region or user cohort loses service.
4. Sampling frequency and desired detection latency.
5. Reliability of agents and the ingestion pipeline.
6. Journey SLO targets and error budgets.

Do not use simple majority when traffic distribution is skewed. If 70% of users are in region A and 30% in region B, a failure in region A may require immediate paging even while probes in region B stay healthy. Conversely, a single probe representing a small market with a critical payment journey may still warrant a dedicated alert.

A solid policy often uses multiple tiers: fast alerting for high-impact regional failures, broad alerting when multiple regions fail together, and investigative alerts for an anomalous single vantage point. Quorum is a noise-reduction tool, not an excuse to ignore local incidents.

### 3.4. Accounting for data freshness and reliability

Before computing quorum, exclude samples that are too stale or invalid under defined rules. Distinguish:

- Probe ran successfully and returned Healthy.
- Probe ran successfully and returned Unhealthy.
- Probe failed to run or failed to report results.
- Result exceeded its freshness window.

If a group has three probes but only one still has fresh data, do not state "1/3 probes failing" as if all three executed. Display valid sample count, Unknown count, and last observation timestamp.

Set freshness thresholds based on probe interval. A probe running every minute may treat data older than a few cycles as stale; an hourly probe requires a different threshold. Do not apply one fixed expiration across all systems.

## 4. Avoiding double-counting and false correlation

Multiple probes reporting failure do not guarantee multiple independent pieces of evidence. If all probes share a DNS resolver or cloud provider, an outage at that provider can fail the entire group. Quorum then creates a false sense of certainty.

To evaluate independence, examine:

- Cloud provider and region hosting the probes.
- ISP, ASN, egress route, and NAT gateway.
- DNS resolver and authoritative DNS path.
- Script version, container image, and probe configuration.
- Time source, telemetry pipeline, and message broker.
- Dependencies or endpoints shared across all probes.

Attach metadata on location, provider, network, resolver, and probe type to every result. Where possible, use at least two independent observation paths for critical journeys.

Avoid aggressive retries from the same agent and counting each retry as an independent vote. Consecutive retries can help confirm repeatability at one location, but they do not substitute for a second independent location.

## 5. Designing thresholds and evaluation windows

### 5.1. Combining failure count with time

A single failed check can stem from random packet loss or transient latency. Base conditions on consecutive failures or failure rate over an evaluation window to avoid paging on a single outlier sample.

Illustrative policy example:

- Probes run every 30 seconds.
- A location is considered Unhealthy after two consecutive failures.
- Regional alert fires when at least two independent locations in the region are Unhealthy for two minutes.
- Broad alert fires when at least two regions are Unhealthy together and the overall SLI degrades.
- If one region carries the majority of traffic or hosts a critical journey, use a regional threshold directly rather than waiting for global quorum.

These numbers are illustrative. Tune them based on detection delay, false alarm rate, recovery speed, and actual SLOs.

### 5.2. Combining with SLIs and RUM

Probe failures are technical signals. SLIs and RUM show user impact. Combine:

- Synthetic journey success rate by region.
- Transaction success rate or availability by area.
- Real-user p50/p95/p99 latencies.
- Affected user or session counts.
- Error rates by ISP, device, app version, and endpoint.
- Overall SLI and error budget burn rate.

Do not require RUM to degrade before firing an alert. RUM may have sparse samples in newer regions or arrive with reporting delay. For a critical flow, a strong synthetic quorum may warrant paging immediately while RUM confirms scope and impact.

### 5.3. Separating measurement latency from service latency

A probe may time out due to a slow network path, slow server processing, or an overly tight configured timeout. Record separate timings for DNS lookup, TCP connect, TLS handshake, time to first byte, and total request duration if tooling supports them.

Latency breakdown helps isolate the failing layer. For example, sharp increases in DNS lookup in one region while TLS and backend latencies remain normal point toward the resolver or DNS path. If backend wait time rises simultaneously across many locations, an application or server-side dependency fault is more likely.

## 6. Implementation example with Prometheus and Alertmanager

Suppose each probe records a status metric with labels `region`, `location`, `provider`, and `probe`. The illustrative metric is named `synthetic_probe_success`, with value `1` when the journey succeeds and `0` when it fails. Production setups must standardize labels and ensure each probe emits only one latest sample per cycle.

### 6.1. Counting failing locations by region

The example PromQL query below counts how many locations have their latest sample reporting failure within the last 2 minutes:

~~~promql
count by (region) (
  max by (region, location) (
    last_over_time(synthetic_probe_success[2m])
  ) == 0
)
~~~

This condition is an example assuming fresh samples and the described label schema. In real systems, handle stale samples, probes failing to emit data, and multiple series per location. Never allow an old series to keep counting as a current result.

A separate way to track probes with no recent data is:

~~~promql
absent_over_time(synthetic_probe_success[2m])
~~~

This `absent` expression indicates the metric did not appear across the entire query range; it does not identify which specific agent disconnected. To detect losses per agent, use a dedicated heartbeat or `up` metric carrying agent/location labels.

### 6.2. Separating service failure alerts from observability system alerts

Do not merge these two alert types:

- **Probe failure:** the agent delivered valid results indicating the journey failed.
- **Probe telemetry missing:** the agent or pipeline failed to deliver sufficiently fresh results.

The first alert investigates the path and service. The second investigates the agent, network to collector, or telemetry pipeline. They can be grouped by region and service, yet runbooks and receiving teams may differ.

If multiple agents lose heartbeats together, inspect the collector or monitoring platform before concluding the entire service is down. If agents maintain healthy heartbeats and report consistent failures, evidence of a path or service fault is much stronger.

### 6.3. Adding context to alerts

An alert should carry descriptive labels and annotations:

~~~yaml
labels:
  service: checkout
  region: ap-southeast
  severity: page
  signal: multi_location_probe_failure

annotations:
  summary: "Checkout failing from multiple locations in a region"
  description: "At least two independent locations reported errors in the evaluation window. Check DNS, CDN, public ingress, and regional checkout SLIs."
  runbook_url: "https://runbooks.example.invalid/checkout/multi-location"
~~~

The URL in this example is a placeholder. In production, replace it with an actual runbook URL and ensure the alert links to a dashboard showing individual locations, latest results, data freshness, RUM, and regional SLIs.

Alertmanager can group by `service`, `region`, and `alertname` to consolidate multiple probes for one incident. Inhibition rules can suppress detailed probe alerts once a regional or global alert triggers, while preserving independent alerts such as missing telemetry, probe agent OOM, or an isolated market impact.

## 7. Routing by incident scope

The same signal may require different receiving teams depending on scope:

| Scope | Example | Typically appropriate receiving team |
|---|---|---|
| Single agent | Agent missing heartbeat, metric delivery error | Observability or monitoring platform team |
| Single location/ISP | One path or resolver anomalous | Network/edge team and probe owner |
| Single region | Multiple locations in region fail, other regions healthy | Regional on-call, cloud/network, and service owner |
| Multiple regions | Multiple independent regions fail, global SLI drops | Service on-call, incident commander, and relevant dependency teams |
| Single dependency | DNS, CDN, identity, or payment provider fails from multiple regions | Integration owner and affected service on-call teams |

Routing should reflect service ownership, region, signal type, and severity. Every alert needs an owner, runbook, dashboard, and escalation path. Avoid sending every probe alert to one generic team if that team cannot act on every failure type.

## 8. Grouping, inhibition, and handling concurrent incidents

### 8.1. Grouping

Group alerts by service, region, and journey type to avoid one notification per probe. For example, ten checkout probes failing together in region A can generate one region-A alert group listing the failing locations and valid probe count.

Do not group too broadly by service alone if failing regions require different receiving teams. A separate fault in region B could get buried inside a global group and delay that region owner's response.

### 8.2. Inhibition

Use inhibition when a higher-level alert fully explains lower-level alerts. For instance, once a region is confirmed to have lost connectivity broadly, child endpoint alerts in that same region can be suppressed to cut duplication.

Do not inhibit:

- Probe agent telemetry-missing alerts if it is a separate monitoring fault.
- Alerts in other regions where the cause may be independent.
- Alerts for a critical journey showing distinct impact.
- Dependency alerts if they help identify root cause not visible in the aggregate alert.

### 8.3. Silences

Silencing a probe during maintenance must be scoped to the specific agent/location and have an expiration time. Meanwhile, remaining probes in the same region continue monitoring. If maintenance drops the valid probe count below the threshold needed for quorum, dashboards and alerts must surface the reduced confidence level.

Do not silence all alerts for a region merely because one agent is being upgraded. Record the change ID, responsible owner, expiration timestamp, and re-verify after maintenance.

## 9. Example: distinguishing a probe fault from a regional incident

A checkout service runs in three regions: Singapore, Tokyo, and Frankfurt. Each region has three independent probes spanning two network providers. Synthetic checks run every 30 seconds.

**Scenario A: one Singapore probe fails**

The other two Singapore probes succeed; Tokyo and Frankfurt are normal; RUM shows no error increase. The failing agent still sends heartbeats but reports DNS timeouts. The system sends a low-severity alert to observability/network to check the resolver and ISP. The checkout team is not paged because there is no evidence of broad service impact.

**Scenario B: two Singapore probes fail**

Two probes on different networks both report TLS timeouts; the third succeeds. RUM starts showing elevated latency for a subset of Singapore users. This points to a regional or edge incident. A regional alert routes to regional on-call and the checkout owner; the dashboard shows each location, TLS timings, and regional SLIs.

**Scenario C: all three regions fail simultaneously**

Independent probes in Singapore, Tokyo, and Frankfurt all report business errors after TLS succeeds. RUM and server-side error rates also degrade. This is strong evidence of a widespread fault or shared dependency. A global alert pages checkout on-call and the incident commander; repetitive endpoint alerts are grouped, while probe telemetry alerts remain separate.

**Scenario D: all probes lose data**

No fresh results arrive, and no agent heartbeats arrive either. Do not conclude the checkout service is down. Fire a missing-telemetry alert to observability while checking independent sources such as RUM and server-side SLIs to determine if the service is affected.

This example shows how a multi-location policy preserves the distinction between service faults, network path faults, probe faults, and monitoring pipeline faults.

## 10. Runbook when a multi-location alert fires

On-call responders can follow this sequence:

1. **Check data freshness:** verify timestamps, valid probe count, Unknown probe count, and agent heartbeats.
2. **Determine scope:** identify which locations, regions, providers, ISPs, resolvers, and endpoints are failing.
3. **Check independence:** verify whether failing probes share a network, resolver, cloud, or pipeline.
4. **Compare paths:** inspect DNS, TCP, TLS, CDN/edge, ingress, backend, and dependencies per location.
5. **Cross-check user experience:** inspect RUM, traffic, error rate, latency, and transaction success rate by region.
6. **Classify incident type:** single probe, network/ISP, region, shared dependency, global, or telemetry pipeline.
7. **Route and mitigate:** engage the right team, apply regional or dependency runbooks, and shift traffic if architecture and processes allow.
8. **Verify recovery:** wait for probes in affected locations to pass again, verify SLIs/RUM, and ensure no region is overlooked.
9. **Document:** record timeline, locations, providers, error patterns, quorum decisions, and alert/silence changes.

Operational checklist:

- [ ] Fresh results exist from the required number of probes.
- [ ] Healthy, Unhealthy, and Unknown are clearly distinguished.
- [ ] Independence of failing probes across networks and resolvers is known.
- [ ] Location/region/endpoint scope is identified.
- [ ] Cross-checked against RUM, SLIs, and affected user counts.
- [ ] Quorum and weights match user distribution and business criticality.
- [ ] Alerts are grouped and routed to the right owners.
- [ ] Inhibition does not hide independent faults; silences are scoped and expiring.
- [ ] Runbooks, dashboards, and escalation paths are accessible.
- [ ] Recovery verified on both probes and real user experience.

## 11. Common pitfalls

**Using majority voting without considering independence.** Multiple probes sharing a resolver or cloud can fail together from a single cause. Evaluate providers, ISPs, DNS, and egress paths before setting quorum.

**Treating Unknown as Healthy.** An agent not reporting data does not prove the service works. Display valid probe counts and missing-data probe counts separately.

**Waiting for global quorum before alerting.** One region can lose service completely while other regions are healthy. Configure separate alert criteria for critical regions and journeys.

**Paging on a single probe failure without context.** Check the agent, resolver, route, and independent telemetry sources. However, if that probe represents a critical user cohort, an appropriately scoped alert is still warranted.

**Testing only simple endpoints.** HTTP 200 on the homepage does not prove checkout, login, or payments work. Probe along journeys and verify business outcomes.

**Silencing an entire region during maintenance.** Keep remaining probes active and surface reduced coverage clearly. Never let a maintenance window mask SLOs or independent faults.

**Not measuring quorum policy quality.** Track suppressed alerts, detection delay, false positives, false negatives, and incidents affecting only one user group. Adjust the policy as traffic distribution or architecture evolves.

## 12. Principles to remember

Combine observations from multiple vantage points to understand the scope and path of a fault. Normalize results into Healthy, Unhealthy, and Unknown; use only fresh data and separate telemetry loss from service failure. Choose quorum based on independence, user distribution, business criticality, and detection targets. Combine synthetic probes with RUM, backend SLIs, and dependency telemetry to confirm impact.

Alerting must preserve three levels: vantage-point fault, regional fault, and broad fault. Grouping cuts duplicate notifications; inhibition suppresses only alerts already explained; silences must have scope, owner, and expiration. When a single location fails, investigate that observation path and the user group it represents rather than assuming the entire service is down or ignoring the signal.
