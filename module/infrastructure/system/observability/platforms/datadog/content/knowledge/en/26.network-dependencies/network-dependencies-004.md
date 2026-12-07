# Analyzing Traffic by Service, Pod, Host, and Availability Zone

An overall traffic chart can indicate that the system is transferring more data, yet fails to pinpoint which service generates the traffic, which pod group is overloaded, or how much data crosses availability zones. Analyzing across the service, pod, host, and zone dimensions narrows the scope from a broad symptom down to a testable communication group.

This lesson belongs to the **Network and Dependencies** chapter, using Datadog Cloud Network Monitoring (CNM) to filter, group, and cross-check traffic. The focus is on how to read the data, preserve client/server direction, and link metadata. Workload names, zones, queries, and figures in this lesson are constructed examples, not data collected from a real system.

## 1. Four dimensions answering four questions

| Analysis dimension | Primary question | When to use |
|---|---|---|
| Service | Which function is communicating with which dependency? | Narrow down business relationships and owners |
| Pod | Which specific replica is generating or receiving abnormal traffic? | Investigate rollouts, load skew, and ephemeral pods |
| Host/node | Is the anomaly concentrated on a single machine? | Check platform, resources, and node scope |
| Availability zone | Is communication intra-zone or cross-AZ? | Distribution, locality, fault tolerance, and cost |

There is no need to group by all four dimensions from the start. A table with too many combinations becomes hard to read and spawns many tiny buckets. Pick the dimension answering the current hypothesis, keeping the remaining dimensions as filters or follow-up drilldowns.

A reproducible workflow is: identify the service pair, find skewed pods, check which hosts those pods run on, and then examine zone distribution. The order can change if the initial symptom already points clearly to a node or zone.

## 2. Check observation prerequisites before reading numbers

CNM must be enabled on supported hosts/platforms along with relevant metadata. Having the Agent installed for infrastructure metrics does not prove the network collector component is active. Kernel, Agent, container platform, and managed environment requirements vary. [Datadog: CNM Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Write a short scope checklist:

```text
Workloads/hosts with network collection enabled:
Cluster, account, region, and environment:
Which critical traffic is observed from which side:
Which service/pod/host/zone tags have real data:
Time range and known gaps:
```

A side without the Agent installed can still be seen from the observed side, though metadata resolution may differ. Do not assume an IP-only row means external traffic or unimportant traffic.

Use a known healthy communication path to test the pipeline. If nothing shows up, distinguish between no traffic generated, wrong filters, data latency, missing collector privileges, or missing tags. Do not start with the conclusion "the services are not calling each other."

## 3. Client/server differs from byte transmission direction

In CNM, client/server roles bind to the connection initiator and responder. A connection opened by A to B can still transfer the majority of bytes from B back to A. Flipping the filter to make B the client is not equivalent to viewing responses of the connection A opened. [Datadog: Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

For example, an API calls a data store: the request is 2KB, the response is 800KB. The client remains the API. When reading Volume Sent/Received or Throughput Sent/Received, verify the source's perspective in the UI and record the selected metric explicitly.

Every result table should answer three things: who initiated the connection, what the target group is, and in which direction bytes are measured. Do not write "A→B traffic is 20GB" without clarifying whether that is sent, received, or bidirectional total for that connection set.

For proxies, streaming, or protocols unlike a simple request–response, keep semantics at the connection layer. The client role does not automatically mean end user, and connection count does not automatically equal application request count.

## 4. Distinguish application service from Kubernetes Service

`service` describes a service identifier in tagging/observability. A Kubernetes Service is a resource providing access to a group of endpoints. Two names may look identical by organizational convention yet are not by default the same object.

An app can use multiple Kubernetes Services; a pod can contain both an app and a sidecar; a workload can communicate directly to an IP or via a proxy. Thus, confirm where the `service` tag originates and whether it represents the app, container, or another group.

CNM has client/server tags for service, pod, namespace, cluster, and other infrastructure dimensions. Use actual facets instead of guessing field names from another product. [Datadog: CNM Tags Reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

Do not treat a pod name with a rollout suffix as a stable long-term service. Consistent service naming lets you track trends across pod recreations; when investigating a faulty instance, drill down to the specific pod and timestamp.

## 5. Prepare a metadata mapping table

Hypothetical example used in this lesson:

| Service | Pod | Host/node | Zone |
|---|---|---|---|
| orders-api | orders-a1 | node-a1 | zone-a |
| orders-api | orders-b1 | node-b1 | zone-b |
| orders-api | orders-b2 | node-b2 | zone-b |
| inventory-api | inventory-a1 | node-a2 | zone-a |
| inventory-api | inventory-b1 | node-b3 | zone-b |

The table is simply a snapshot of relationships at one point in time. A pod may be recreated, rescheduled to another node, or have its IP reused. When investigating history, reconcile metadata from that period, not just current cluster state.

Host in CNM data must be matched against the real node or instance. Display names do not always match node names Kubernetes operators are used to. Record needed identities during handoff so others find the right resources.

If an endpoint's service or zone is unresolved, keep it in a separate unidentified group. Do not assign the collector's zone to every endpoint it observes, nor assign a shared IP to a single app without evidence.

## 6. Lock an absolute window and baseline filters

Choose an absolute time range when investigating an incident. Record timezone, deploy/autoscale timestamps, and account/region/cluster scope. Do not compare a 30-minute service table against a 5-minute pod table and infer a percentage distribution.

A baseline filter should include the environment and scope to distinguish. However, every condition can drop untagged data. For instance, requiring both `client_env:staging` and `server_env:staging` drops target endpoints lacking an env tag, even though the staging client truly called them.

Therefore, run two passes when needed: one keeping the certain client scope, then inspect both resolved and unresolved server groups. Only filter the server side when that matches the question's intent.

Save the query, Group By, metric, byte direction, time range, and traffic show/hide options. A dashboard link is only useful if it preserves enough context for the recipient to reproduce the exact dataset.

## 7. Start by service to select dependencies

In Network Analytics, choose to view client and server by service. Filter a specific client to inspect target groups; then lock a pair if deep analysis is needed. Illustrative CNM query example:

```text
client_service:orders-api server_service:inventory-api
```

This is CNM search syntax, not a metric query used verbatim across every widget or monitor. Services must actually exist in the data. Select values from facets to avoid typos.

A hypothetical table over the same 15 minutes, by **volume sent from client**:

| Client | Server | Observed volume | Next question |
|---|---|---|---|
| orders-api | inventory-api | 12GiB | Did call count, payload, or retries increase? |
| orders-api | orders-db | 3GiB | Did load or query mix change? |
| orders-api | external endpoint | 1GiB | What are target metadata and owner? |

Also inspect received volume if responses may dominate. A low-volume dependency can still be critical for latency or correctness. Prioritize investigation by impact, not byte ranking alone.

## 8. Separate volume, throughput, and link utilization

Volume is total bytes over a period, throughput is rate over time. Two windows of different lengths can have different volumes simply from observation duration, even at equivalent rates.

If 600MB transfers evenly over 60 seconds in decimal units, average speed is 10MB/s, equal to 80Mb/s. This math example does not tell how busy a link is percentage-wise: you still need true capacity and the scope of traffic actually traversing the link.

Do not equate a service's CNM volume with total physical interface traffic. Overlays, proxies, observation points, protocols, and other traffic can make scopes differ. Assessing link utilization requires appropriate interface/circuit data.

Decreased traffic volume also does not prove optimization. Requests could be failing early, jobs stopped, or collectors losing data. Cross-check requests, errors, business throughput, and collector health to interpret.

## 9. Normalize by workload when comparing

A service rising from 10GiB to 20GiB over equal windows may reflect doubled demand. To evaluate efficiency, examine bytes per appropriate unit of work within the same scope.

```text
Before: 10GiB / 100,000 operations = baseline bytes/operation
After:  20GiB / 200,000 operations = equivalent bytes/operation
```

If "After" still had 100,000 operations, you have grounds to hypothesize that payload size, call count, retries, or path changed. Do not use requests from the entire API as the denominator for traffic belonging to one small endpoint without noting it.

With mixed operation types, separate meaningful groups such as batch processing and synchronous calls. An overall average ratio can shift due to workload mix. If joinable data is unavailable, report the limitation instead of guessing per-pod ratios.

Bytes/operation from aggregated data is an analytical indicator, not an exact mapping of packets to individual requests. Understanding a specific request requires traces/logs or supported correlated data.

## 10. Drill down by pod to find load skew

Keep the service pair filter and time window, and switch the client dimension to pod. Fields like `client_pod_name` or `server_pod_name` must be picked from live data; use namespace/cluster to disambiguate duplicate names.

Example volume sent by `orders` to `inventory`:

| Client pod | Volume | Hypothetical operations in same scope |
|---|---|---|
| orders-a1 | 2GiB | 20,000 |
| orders-b1 | 2GiB | 20,000 |
| orders-b2 | 8GiB | 80,000 |

Pod `b2` has more bytes yet bytes/operation is not necessarily higher; it is receiving more work. Inspect traffic distribution, sharding, leader election, queue partitions, or routing before blaming the application.

If `b2` had 8GiB for only 20,000 equivalent operations, look for large payloads, retries, different connections, or misassigned metadata. Check received volume and connections to form hypotheses; do not conclude a data leak or network bug from a single volume column.

Do not open pod-level grouping across the entire infrastructure and a full month upfront. Scope service, time, and cluster first so results stay readable and reproducible.

## 11. Pod lifecycle changes require preserving timestamps and owners

After a rollout, new pod names do not prove new dependencies. The same service may simply continue calling the same targets under new ephemeral identities. Compare service/deployment to read long-term trends, and pods to investigate specific cases.

Record when a pod started serving, restarts, node, and version if available. If a pod existed for only a few minutes in a 30-minute window, do not directly compare its total bytes against a pod alive the full window and call it underloaded.

A pod with a sidecar can exhibit multiple communication segments. The same request crossing `app→proxy` and `proxy→server` can be observed as separate segments. Do not sum them all as independent business transactions.

If traffic is attributed to a container/proxy rather than the intended app service, inspect metadata and topology first. Creating a custom facet only helps search/group an existing tag; it does not collect missing metadata or fix attribution.

## 12. Pivot to host/node to find shared scope

Keep the notable pod or service group and inspect its corresponding host. For example, multiple distinct pods on `node-b2` show elevated retransmits, while the same workloads on other nodes look normal. That points toward a host-level or node-linked network path hypothesis.

Supplement with CPU, memory, network interface, DNS, connection tracking, or environment-appropriate platform data. That list represents inspection paths, not a conclusion that the node exhausted resources. Upstream changes can also affect pods co-receiving a specific workload type.

Distinguish two statements: "a host transmits many bytes" and "a host has poor communication quality." A host running many pods or holding a large shard can legitimately send many bytes. When comparing errors/retransmits, read alongside traffic volume and metric semantics, without turning counts into packet loss % using an incompatible denominator.

If suspecting a server host, switch accurately to the server side to scope. Switching from client host to server host without noting it can mislead readers about which side exhibits the symptom.

## 13. Analyze by availability zone with a directed matrix

After locking scope, group client and server by zone. Constructed matrix example, using the same **volume sent from client** metric and same window:

| Client zone / Server zone | zone-a | zone-b | Unknown |
|---|---|---|---|
| zone-a | 300GiB | 180GiB | 20GiB |
| zone-b | 320GiB | 300GiB | 30GiB |

Cells `a→b` and `b→a` represent connection sets by the chosen role; do not assume they are symmetric request and response pairs of each other. Responses have corresponding received metrics within the connection scope that must be read separately.

The matrix highlights concentration: `client zone-b` sends heavily to `zone-a`, yet you need to know which services and why. Drill down by filtering the zone pair and grouping by service, or keeping client service and grouping by server zone.

An example query where real zone names must be substituted from data:

```text
client_availability-zone:zone-a server_availability-zone:zone-b
```

Do not treat `zone-a` in the example as a provider's default value. It is merely a synthetic label keeping the lesson independent of any specific account.

## 14. Calculate cross-AZ share alongside unknown traffic

Do not omit endpoints lacking zone tags from the denominator without annotation. Example using the same byte direction and scope:

```text
Within the same identified zone: 300GiB
Between two identified zones:    500GiB
Unidentified zone:               200GiB
Total observed:                 1000GiB
```

The cross-AZ share among known traffic is `500/800 = 62.5%`. Relative to all observed volume, confirmed cross-AZ traffic is `50%`. The two figures answer different questions; also report the `20%` unclassified portion.

If the `200GiB` unknown gradually resolves after metadata improvements, displayed ratios can shift even while actual traffic stays unchanged. Track metadata quality alongside locality metrics to avoid misinterpreting an operational change.

Where supported, CNM provides the neutral tag `intra_availability_zone` distinguishing same-zone, cross-zone, or unknown; applicability has provider-specific exceptions. Verify before filtering on it, especially on Azure. [Datadog: neutral tags](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/#neutral-tags).

## 15. Zones must be read alongside provider, account, and region

Zone names are not global identifiers. If the same short label appears in two regions/providers, they cannot be treated as the same location. Across multiple accounts, check the provider's mapping rules.

On AWS, AZ IDs provide consistent identifiers for matching locations across accounts. Some AZ name mappings can vary by account or historical conditions; do not rely solely on name suffixes to infer cross-account locality. [AWS: AZ IDs](https://docs.aws.amazon.com/global-infrastructure/latest/regions/az-ids.html).

Record account, region, and required zone identity in documentation. If a managed endpoint's zone tag is absent or only describes a load balancer/gateway, do not assume that is the zone where the backend actually processes requests.

Cross-AZ is not inherently a bad design. Replication, quorum, load balancing, and fault tolerance may require inter-zone communication. The goal is explaining and optimizing unnecessary portions while preserving availability and correctness.

## 16. From cross-AZ volume to a cost hypothesis

CNM helps pinpoint services/zones generating high traffic to prioritize cost investigations. Cross-checking by region, zone, and dependencies can surface communication paths worth reviewing. [Datadog: Manage Cloud Traffic Costs with CNM](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/manage_traffic_costs_with_cnm/).

However, observed volume does not automatically equal billable units. Bills also depend on service type, billing direction, path type, gateways/load balancers, pricing tiers, exemptions, and how the metering source counts. Billing data and corresponding source definitions are needed before quoting dollar amounts.

A suitable summary note:

```text
Confirmed increased traffic from orders-api to data in another zone
within the observed scope. Need to reconcile billing and path
to quantify cost, then test reducing bytes/operation or improving locality.
```

Do not consolidate every service into a single zone just to cut traffic. Locality changes must weigh failover, load distribution, consistency, and per-zone capacity. You can reduce payloads, batch, cache, or tune retries before re-architecting workload placement, depending on real evidence.

## 17. Preserve meaning when using Network Map

After reading tables, use Network Map to view relationship clusters. Pick nodes by service, pod, host, or zone per hypothesis; pick a clear edge metric such as throughput, and keep filters and windows consistent.

Maps can use grouping/clustering and display filters to manage many nodes/edges. A missing edge in the current view does not prove no communication exists; it could lie outside the time range, be filtered, grouped, or unobserved. [Datadog: Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

Conceptual diagram example, not physical hops:

```mermaid
flowchart LR
    A[orders-api in zone-a] --> C[inventory in zone-a]
    B[orders-api in zone-b] --> C
    B --> D[inventory in zone-b]
```

The diagram shows relationships to inspect. It does not depict switches/routers packets traverse. Use topology/Network Path sources or device telemetry when investigating physical hops or ports.

When attaching map screenshots, document the edge metric, what nodes represent, and whether unresolved traffic is hidden. Pretty diagrams lacking that context are hard to use as evidence.

## 18. Handling unresolved traffic and shared addresses

An `N/A`, untagged, or IP-only row may result from endpoints outside Agent scope, missing metadata, managed services, or proxy/NAT structures. Do not label every such group as Internet egress.

Narrow down by IP/port/domain if supported by the source, then cross-check authorized inventories and configurations. DNS resolution or cloud metadata can help identify targets, though not every IP/domain maps uniquely to one service.

For overlapping private IPs across isolated networks, proper network/account/cluster context is required. A `10.x.x.x` address is insufficient as a durable organization-wide identifier.

Track the proportion of unresolved traffic as an analysis quality constraint. If grouping only by known services, the table may omit most of the volume from the story. Keep a view of the unresolved share before concluding "these are the top dependencies."

## 19. NAT, proxies, and load balancers must be read segment by segment

A request path can span multiple connections:

```text
App pod -> sidecar or proxy -> load balancer -> backend
```

At each segment, client/server, addresses, and tags can differ. A load balancer endpoint in one zone does not prove backends process in the same zone. A shared NAT IP also does not identify the source service without sufficient attribution.

When zone results look surprising, check whether you are grouping by the zone of the app, node, gateway, or resolved endpoint. Write out the exact field name rather than collapsing everything into the word "zone."

Do not sum volumes across segments into business byte volume. The same payload may cross multiple connections, plus protocol framing and retries. Quantifying overhead requires comparisons designed along consistent observation boundaries.

If pre/post-NAT visibility exists in your source, treat it as supplementary data to check mappings, not proof the system sees every NAT type across all environments. Validate a controlled sample flow before generalizing.

## 20. Reading communication quality alongside traffic volume

Separate two questions: who transfers the most, and which communication group is abnormal. A low-byte service may be failing connections; a high-byte service may be operating normally under demand.

After narrowing a group, inspect actual TCP and connection metrics in the source. RTT reflects TCP round-trip characteristics as measured, not handler execution time. Retransmits do not directly equal an exact port packet loss rate. For non-TCP protocols, do not apply those interpretations verbatim.

Cross-check request errors/latency in APM or application signals to establish business impact. A long-lived connection can carry many requests; a spike in new connections may relate to pooling, keepalive, or churn, yet requires application data to confirm.

Do not divide total retransmits by bytes to label it "packet loss %." Numerator and denominator must have compatible units/semantics per source-supported metrics. If you only have counts and volume, report them as two separate quantities.

## 21. Scenario: cross-AZ traffic jumps after rollout

Suppose total volume from `orders` to `inventory` rises after a rollout, alongside a jump in cross-AZ share. A layered investigation workflow:

1. Confirm equal before/after windows, same byte direction, and complete collector coverage.
2. By service, check whether only one dependency grew or all targets grew.
3. By workload, compare operation counts and bytes/operation if a suitable denominator exists.
4. By pod, check whether the rollout altered load distribution or replicas.
5. By host/zone, locate where new pods landed and where serving targets reside.
6. Inspect retries, payloads, routing, and metadata changes in the same timeframe.

Total workload might legitimately be higher with new pods concentrated in `zone-b` while `inventory` sits mostly in `zone-a`. Volume could also rise due to retries rather than placement alone. Separate hypotheses using attempt counts, errors, and real configs.

If subsequently testing routing/locality changes in an authorized lab or canary, measure latency, errors, and failover capability alongside volume. Lower cross-AZ traffic paired with lower success rate is not an acceptable outcome based on network metrics alone.

## 22. Practice across all four dimensions in the lab

Prepare workload A calling B on supported hosts/platforms, verified tags, and a bounded test window. If multiple real zones are unavailable, use illustrative data for the matrix portion; never apply fake zone tags in production just to produce desired charts.

### Step 1: Frame the question

Record the communicating pair, environment, cluster, and sent/received metrics to measure. Identify which workloads are observed and where coverage is missing. Pick an absolute window and record start/end timestamps.

### Step 2: Generate small activity

Send a limited number of requests with synthetic data. Record operation counts and representative payload sizes. Do not generate congestion-inducing bursts, packet loss, or routing changes on shared networks just to make graphs stand out.

### Step 3: Inspect by service

Filter the client service, viewing all targets including unresolved groups. Then lock the service pair. Record volume, throughput, and available quality metrics; capture/save the query and settings for reporting.

### Step 4: Inspect by pod and host

Keep the same scope, switching the investigated grouping dimension to pod and then host. Confirm mappings within the same timeframe. If there are no pods in a pure host environment, mark N/A and complete the host portion thoroughly.

### Step 5: Inspect by zone

Group by zone pairs or the appropriate `service→zone` perspective. Separate intra-zone, cross-zone, and unknown. Compute a ratio with an annotated denominator; do not convert directly into currency cost.

### Step 6: Write a bounded conclusion

State confirmed findings, remaining hypotheses, and additional sources needed. Stop load generation, revert unneeded debug/test configs, and verify collection scope did not expand unexpectedly. Insufficient metadata is a finding to address, not a reason to fill cells with guesses.

## 23. Saving views and monitors with sensible scope

A useful operational view can include key service pairs, anomalous pods/hosts over a short window, and a zone matrix showing unknown shares. Separate exploratory drilldown views from long-term dashboards needing stable identities.

When creating monitors, pick actionable conditions: abnormal traffic relative to workload, failures on critical communication pairs, or loss of collection quality. Check metric type, grouping, and monitor syntax; queries in CNM Analytics cannot necessarily be pasted verbatim into all monitor types.

Account for pod lifecycles and group counts. A monitor grouped by ephemeral pods handles `no data` differently than a service-grouped view. Do not let retiring pods continuously trigger alerts lacking an owner. Alert on a stable dimension if the remediation applies to the whole deployment/service.

For locality metrics, track unknown shares and completeness before automating on percentages. A missing server zone does not count as intra-zone, and fixing metadata should not be mistaken for a routing change.

## 24. Handoff template for a traffic analysis

```text
Question and time range:
  Impact, absolute window, and timezone:

Scope:
  Provider/account/region/cluster/environment:
  Covered hosts/workloads and unobserved portions:

Query:
  Client filters / server filters / neutral filters:
  Client grouping / server grouping:
  Sent/received metric, unit, and aggregation:
  Map filters, unresolved traffic, and display limits:

Layered findings:
  Primary service pair:
  Outlier pods or hosts:
  Zones, same/cross/unknown ratios, and denominators:
  Workload normalization if available:

Supplementary evidence:
  APM/logs, deployments, topology, devices, or billing:

Conclusion:
  Confirmed findings, hypotheses, and limitations:
  Next verification steps, owner, and authorized scope:
```

An analysis meets requirements when someone else can reproduce the exact dataset and understand which direction, group, and timeframe each figure represents. Service narrows dependencies, pod and host locate where anomalies concentrate, and zone checks distribution and locality. Keep unknown metadata and observation boundaries in the conclusion so operational decisions rest on clear evidence.
