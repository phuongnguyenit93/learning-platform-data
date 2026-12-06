# Handling Network Partitions and Conflicting Observations Across Regions

In multi-region systems, the same service may be observed from multiple locations with differing results. Region A reports API timeouts while Region B continues serving normally; internal health checks in one region are green while external probes turn red; one cluster believes the primary database has lost connectivity while another cluster still reads data. These signals may look contradictory, yet they often reflect a reality of distributed systems: networks can fail partially, asymmetrically, or only between specific component pairs.

A network partition occurs when some components cannot exchange information with one another while other parts continue operating. The system does not necessarily stop completely. One region may keep serving local requests while being unable to synchronize with another region; the control plane may lose connectivity while the data plane keeps serving; or clients on one ISP may simply be unable to reach one region.

When observations conflict, the responder's job is to identify the affected connectivity scope, separate service faults from observation-path faults, protect data consistency, and fail over only with sufficient evidence. Do not pick one dashboard as the single source of truth or automatically shift traffic just because a single probe turns red.

After this lesson, you will be able to:

- Recognize symmetric, asymmetric, and partial network partitions.
- Distinguish failures of the data plane, control plane, health checks, and telemetry pipeline.
- Interpret differing signals across regions, availability zones, network paths, and vantage points.
- Understand how partitions affect quorum, leader election, replication, and split-brain.
- Design alerts scoped by region, dependency, and observation quality.
- Make controlled failover decisions while avoiding dual-writes or consistency loss.
- Coordinate investigation when regions report conflicting states and verify post-partition recovery.

## 1. A network partition is a partial connectivity failure

In a simple model, an application may span multiple regions:

~~~mermaid
flowchart LR
    U["Users"] --> G["Global traffic manager"]
    G --> A["Region A"]
    G --> B["Region B"]
    A <--> D["Replication / shared dependency"]
    B <--> D
    A <--> B
~~~

When all links are healthy, regions exchange health, replication, and metadata. When a partition occurs, one or more connectivity paths are interrupted:

~~~mermaid
flowchart LR
    U["Users"] --> G["Global traffic manager"]
    G --> A["Region A"]
    G --> B["Region B"]
    A -. "partition" .- D["Replication / shared dependency"]
    B <--> D
    A -. "partition" .- B
~~~

Region A may still receive requests from local users while losing connectivity to the database or Region B. Region B may keep operating and see A as unreachable. If the system observes only from B, it may conclude A is dead; if observing only from A, it may think the dependency is dead. Both perspectives can be true for the specific network paths they traverse.

### Common failure forms

- **Two-way partition:** two groups of components cannot exchange traffic with each other.
- **One-way partition:** A can reach B, but responses from B cannot return to A, or vice versa.
- **Packet loss:** connectivity exists, yet a percentage of packets drop, causing retries and timeouts.
- **High latency or jitter:** requests reach the destination, but later than timeouts or leases allow.
- **Routing blackhole:** a network route sends packets down a path with no destination.
- **DNS or service discovery skew:** one region resolves to an old endpoint or cannot discover new endpoints.
- **Firewall or policy change:** only a specific protocol, port, or source is blocked.
- **Congestion:** saturated links force control messages, replication, and user requests to compete for bandwidth.
- **Dependency partition:** applications remain connected internally but lose access to a shared service such as a database, broker, or identity provider.

A partition does not mean an entire region lost power. It may affect only a subnet, an availability zone, a carrier, or an inter-region link.

## 2. Why can regions observe conflicting states?

Observations depend on measurement location, network path, probe type, and the dependencies each probe exercises. Two probes do not necessarily measure the same thing.

Example:

| Observation | Region A | Region B | Initial interpretation |
|---|---|---|---|
| Internal health endpoint | Healthy | Healthy | Processes and some local dependencies may still be working. |
| Probe from the Internet | Timeout | Healthy | Possible route, ISP, or edge path issue toward A. |
| Replication lag | Metric unavailable | 45 seconds | Observation path or replication to A may be disrupted. |
| Database write | Timeout | Succeeded | A may have lost connectivity to the writer or is being fenced. |
| DNS resolution | Old IP | New IP | Possible caching or uneven propagation. |

These results do not contradict themselves. They can describe different slices of the system.

### Sources of divergence

1. **Vantage point:** probes running inside the same region, from another region, from the Internet, or from user devices.
2. **Network path:** two sources traversing different carriers, peering, firewalls, NATs, or load balancers.
3. **Probe semantics:** a `/health` endpoint may check only the process; a synthetic transaction may test both the database and business flow.
4. **Caches:** DNS, service discovery, CDNs, or client caches holding stale state.
5. **Replication delay:** data or configuration not yet synchronized across all regions.
6. **Clock skew:** drifted timestamps making event ordering look wrong.
7. **Telemetry pipeline:** scraping, remote write, or collectors losing data even while the service runs.
8. **Partial degradation:** a region still responds, yet only certain APIs, tenants, or dependencies fail.

Record the measurement source and path for every signal. "Region A unhealthy" is too broad a conclusion if the data actually only shows a probe from one ISP failing to reach one endpoint.

## 3. Distinguishing the data plane from the control plane

The data plane handles user traffic or data. The control plane orchestrates configuration, routing, membership, leader election, or resource management. The two planes can fail independently.

| Component | Data plane | Control plane |
|---|---|---|
| API service | Current requests may still be processed. | Config, routes, or membership may fail to update. |
| Load balancer | Existing traffic may still pass through. | May not receive health updates or new config. |
| Database | Replicas may keep serving reads. | Leader election, membership, or replication control may be disrupted. |
| Kubernetes | Running pods may keep serving. | API server or controllers cannot schedule new workloads. |
| DNS/service discovery | Client caches may keep using old endpoints. | Records or registry fail to update. |

If the control plane loses connectivity while the data plane keeps working, mass restarts or forced failovers can make things worse. Before acting, identify which operations require the control plane and which can directly affect serving workloads.

## 4. Building a reachability matrix instead of concluding from one probe

When signals conflict, construct a matrix of measurement sources and tested targets. Each check should record source region, target, protocol, timestamp, and check type.

Example:

| Source | Target | Result | What to verify |
|---|---|---|---|
| Region A | Internal API A | Succeeded | Local service still responds. |
| Region B | API A | Timeout | Inter-region link or edge path to A has issues. |
| Region A | API B | Succeeded | Partial inter-region connectivity may still work. |
| Region B | Internal API B | Succeeded | B may still serve locally. |
| External probe 1 | API A | Timeout | Possible route/ISP issue to A. |
| External probe 2 | API A | Succeeded | Not all sources have lost connectivity to A. |

The matrix helps detect asymmetric partitions and isolate broken paths. It also prevents confusing "region dead" with "one source cannot reach the region."

### Separating probes by purpose

- **Liveness:** is the process still running and the event loop responsive?
- **Readiness:** is the instance eligible to receive traffic?
- **Dependency health:** does connectivity to required databases, brokers, or services work?
- **Synthetic user journey:** can users complete critical transactions?
- **Network reachability:** can a source connect to a target over a specific protocol?
- **Replication health:** is data transferred and applied within allowed limits?

Do not collapse all probe types into a single health bit. A service can be live yet not ready; locally ready yet missing cross-region dependencies; or serving reads while writes are blocked due to lost quorum.

## 5. Quorum, leader election, and split-brain risk

Many distributed systems use quorum to decide whether an operation or membership change has enough valid votes. For a group of N members using majority quorum, the required votes are typically:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

For example, a 3-node group needs 2 votes; a 5-node group needs 3 votes. When a network splits into two groups, only the group with quorum can continue operations requiring quorum in that system. Exact implementation depends on the database, consensus protocol, and topology.

### Example: 3-node group

~~~text
Normal:
  Region A: Node 1
  Region B: Node 2
  Region C: Node 3
  Quorum = 2

Partition:
  Side X: Node 1
  Side Y: Node 2 + Node 3

Side X: 1 vote, lacks quorum
Side Y: 2 votes, has quorum
~~~

In this model, side Y can continue operations requiring quorum; side X must reject or restrict operations needing quorum. This is only an example of majority voting. Do not assume all read/write requests are handled identically; review the semantics and policies of the specific datastore.

### What is split-brain?

Split-brain happens when two sides of a system both believe they hold authority to act as primary or accept writes independently. If both accept writes and later reconnect, data can conflict or fail to merge automatically.

Common causes relate to:

- Timeout-based failover without fencing mechanisms.
- Two regions both configured to allow writes.
- Leases or membership not verified consistently.
- A network partition cutting communication with the primary without revoking the old primary's write authority.
- Operators manually forcing replica promotion without verifying current writer state.

Never promote a replica simply because the primary does not respond from one region's perspective. Identify the consensus system, quorum, fencing tokens, leases, and supported failover procedure.

### Fencing and single-writer safety

Fencing prevents an old writer from continuing writes after ownership moves. Some systems use monotonically increasing generations, epochs, or fencing tokens; storage or dependencies reject operations from writers holding old tokens. Specific mechanisms depend on the platform.

Before transferring writer ownership:

- Verify the current writer is isolated or fenced.
- Verify the target replica is sufficiently up to date within allowed RPO.
- Verify system quorum or promotion criteria.
- Ensure only one side holds write authority.
- Record the new epoch/term or ownership proof if provided by the platform.

## 6. Data consistency and behavior during inter-region loss

Some systems prioritize local availability and tolerate delayed replication; others reject writes when quorum cannot be guaranteed. On-call responders must know each dependency's semantics rather than assuming every region can keep handling all operations.

| Operation type | Possible behavior during partition | Operational question |
|---|---|---|
| Local read from replica | May continue, though data may be stale. | What is the maximum acceptable read staleness? |
| Quorum-required write | May be rejected on the side lacking quorum. | Where is quorum located and how many members remain reachable? |
| Asynchronous replication | Write-accepting region continues, while other replicas lag. | What are the RPO and data-loss risk on failover? |
| Synchronous replication | Writes may slow or fail when peers stop responding. | How are timeouts and peer-loss policies configured? |
| Eventual consistency | Two regions may temporarily observe different values. | Are conflict resolution and staleness bounds defined? |
| Single-writer | Only one region holds write authority. | Does fencing prevent the old writer from operating? |

Do not impose a blanket "always prioritize availability" or "always prioritize consistency" policy across every dependency. The choice depends on business requirements, data-loss tolerance, transaction type, and actual architecture.

### Defining RPO and RTO for failover

- **RPO (Recovery Point Objective):** maximum amount of data loss acceptable, expressed in time or data points.
- **RTO (Recovery Time Objective):** target time to restore service.

Faster failover is not better if the target replica lacks recent data and causes transaction loss beyond RPO. Runbooks must specify promotion acceptance criteria, maximum replication lag, and post-failover data verification steps.

## 7. Separating service faults from telemetry faults

A region without fresh metrics could indicate a downed service, a downed exporter, a partitioned scrape path, a broken remote write, or a dashboard query failing to retrieve data. Treating "no data" as "value equals 0" can cause alerts to report false health.

| Signal | Possibility | How to verify |
|---|---|---|
| Request probes fail, metrics still update | Service or request path fault. | Compare endpoints, logs, traces, and dependencies. |
| Probes succeed, metrics stale | Scrape/exporter/remote-write may be broken. | Check target health, scrape timestamps, and collectors. |
| Region A cannot see Region B, external probes still reach B | Partition or internal cross-region route fault. | Check paths from multiple vantage points and network telemetry. |
| Global dashboard empty while local Prometheus has data | Failure in federation, remote write, or query layer. | Compare local and global data sources. |
| All probes from one ISP fail, others succeed | ISP, peering, DNS, or edge path. | Use independent probes and check routes. |
| Health endpoint green, synthetic transaction red | Process alive, but business flow or dependency broken. | Inspect each step of the synthetic journey. |

### No data is not zero

When a series disappears, Prometheus may return no result for an expression. An alert based on comparing a metric may stop firing if the series no longer exists. Therefore:

- Maintain separate alerts for scrape failures, downed exporters, and telemetry pipelines.
- Track freshness of critical metrics.
- Use `absent()` or `absent_over_time()` appropriately for the schema to detect missing series.
- Do not default missing values to 0 if 0 means "no errors" when the state is actually unobserved.
- Display unknown/degraded telemetry states separately from healthy/unhealthy.

Example checking for a metric missing for 10 minutes:

~~~promql
absent_over_time(
  service_request_errors_total{service="checkout", region="region-a"}[10m]
)
~~~

This expression works only if the series is expected to exist continuously under normal conditions and the selector uniquely identifies the series. If the metric is only created upon errors or has dynamically changing labels, use a heartbeat signal or separate inventory metric to detect missing telemetry.

## 8. Designing alerts by region and vantage point

Alerts should preserve information separating where a fault was detected from where it is occurring:

- `source_region`: region running the probe or collector.
- `target_region`: region being checked.
- `service`: observed service.
- `dependency`: dependency being tested.
- `probe_type`: internal, external, synthetic, or network.
- `network_path` or `provider`: use only if bounded in cardinality.
- `severity`, `team`, `environment`.

Do not collapse all regions into one global value before determining scope. An aggregate alert can mask an issue affecting only one region or one network path.

### Example: probe by region pair

Suppose synthetic probe metrics carry labels `source_region`, `target_region`, and `result`. Probe failure ratio by source and target can be computed as:

~~~promql
sum by (source_region, target_region, service) (
  rate(synthetic_probe_failures_total[5m])
)
/
sum by (source_region, target_region, service) (
  rate(synthetic_probe_attempts_total[5m])
)
~~~

A high failure rate from multiple sources to the same target suggests an issue at the target or the target's edge. If only one source fails to reach multiple targets, check the source's network or collector. If only one source-target pair fails, it may be a route or peering issue between the two regions.

This expression requires both counters to share compatible labels and the same definition of an attempt. Handle zero denominators or missing metric data; never interpret absence as 0% error.

### Comparing multiple vantage points

A major failover decision should rest on multiple independent pieces of evidence:

- Internal probes from each region.
- External probes from multiple networks or geographic areas.
- Synthetic transactions along business flows.
- Application SLIs by region.
- Network telemetry such as packet loss, latency, and route changes.
- Dependency health and replication state.

Not every source needs to agree 100%. Understand what each measures, how reliable it is, and what evidence suffices for a given action.

## 9. Step-by-step handling of conflicting observations

When Region A reports B unreachable while B reports healthy, investigate in order:

1. **Clarify the exact question:** is A unable to call B's API, is A missing B's metrics, or can users not reach B?
2. **Verify timestamps:** compare event times, scrape times, and clock skew.
3. **Build a reachability matrix:** test A to B, B to A, and external sources to both.
4. **Separate probes:** liveness, readiness, dependency, synthetic, and network probes.
5. **Check control/data planes:** is live traffic still processed, or are only control and updates failing?
6. **Check quorum and ownership:** what are the states of the leader, writer, replica lag, leases, and fencing?
7. **Assess user impact:** request success, latency, business transactions, and tenant/region scope.
8. **Assess telemetry:** are scrapes, remote write, collectors, and dashboards receiving complete data?
9. **Form competing hypotheses:** inter-region partition, edge fault, dependency fault, telemetry gap, or service degradation.
10. **Pick reversible actions:** reduce traffic, pause writes, shift a read path, or open an incident bridge per runbook.
11. **Fail over only when criteria pass:** verify single-writer, quorum, replication lag, and RPO.
12. **Monitor post-action:** verify both the old region, new region, data, and user flows.

### Record evidence instead of vague conclusions

Incident note template:

~~~text
Observed:
- Probe from region-a to region-b API timed out for 5 minutes.
- Probe from external-vantage-2 to region-b API succeeded.
- region-b API local health and request success remain normal.
- Replication link A-B has stopped updating heartbeats.

Hypotheses:
- Inter-region path A-B is partitioned or experiencing packet loss.
- Collector in A cannot scrape target B.
- A network policy recently changed.

Not yet established:
- Whether Region B has actually lost ability to serve users.
- Whether writer ownership and replication safety have changed.

Actions:
- Keep current writer unchanged per runbook.
- Check routes and packet loss from multiple vantage points.
- Pause topology-changing operations until quorum is verified.
~~~

Explicitly documenting unknowns keeps other teams from mistaking hypotheses for facts.

## 10. Safe traffic failover decisions

Traffic failover and data failover are two distinct actions. Shifting stateless or read requests to another region can carry far less risk than transferring database write authority. Classify flows before shifting.

| Traffic type | Considerations during partition | Critical conditions |
|---|---|---|
| Static content/CDN | Can route to another edge or origin. | Cache freshness and origin availability. |
| Stateless read | Can shift to a healthy region if dependencies and data are fresh enough. | Read staleness within business limits. |
| Replica read | May continue, though data may lag. | Replication lag and read semantics. |
| Idempotent write | Shift only when writer ownership and deduplication are safe. | Idempotency keys, single-writer, or consistency protocol. |
| Non-idempotent transaction | High risk on retries or region shifts. | No duplicate execution; explicit transaction state. |
| Background jobs/consumers | Risk duplicate execution if both regions run active. | Leases, partition ownership, and fencing. |

### Before shifting traffic

- Confirm the target region has capacity for additional load.
- Verify required dependencies in the target region.
- Check whether caches, sessions, and data are accessible.
- Identify which requests are idempotent and which carry side effects.
- Check DNS/traffic manager propagation and TTLs.
- Assess user-path health to the target region from multiple vantage points.
- Have a plan to return once the partition heals.

Do not route all traffic to a region simply because its dashboard is green. It may not have faced real production load, may lack up-to-date data, or may not hold write authority.

## 11. Managing write ownership and avoiding split-brain

For single-writer systems, a mechanism must uniquely identify which region holds write authority. During loss of contact, one region failing to see the primary is not enough to conclude the primary is dead.

Before promoting:

1. Identify the quorum or consensus mechanism in use.
2. Verify leader/primary state from multiple supported sources.
3. Confirm the old writer is fenced or cannot continue accepting writes.
4. Measure replication lag and determine potential data loss.
5. Check RPO and required approvals.
6. Promote according to the datastore runbook.
7. Record the new epoch/term/ownership if provided by the system.
8. Inspect the old writer when connectivity returns; never allow it to resume primary status automatically.

If the system uses multi-writer or conflict resolution, understand merge rules, idempotency, and conflict handling before enabling writes on multiple sides. Do not assume safety simply because a datastore supports multi-region mode.

### For queues and background workers

A partition can cause two regions to both believe a consumer or scheduler lost its heartbeat. If both process the same job, side effects can be duplicated.

- Use leases with fencing tokens or broker ownership guarantees.
- Design idempotent consumers.
- Track job IDs and durable processing states.
- Avoid relying solely on timeouts to conclude an old worker stopped.
- Monitor dead-letter queues and retry storms when connectivity returns.

## 12. DNS, routing, and caching during cross-region incidents

DNS or global traffic managers often participate in failover, yet DNS changes do not move all clients immediately.

Factors to check:

- DNS record TTLs.
- Resolver, runtime, and application caches.
- Traffic manager health checks and where those checks run from.
- Connection pooling and keep-alive connections to old endpoints.
- CDN caching and origin failover.
- Anycast, BGP routes, and ISP peering.
- Firewalls, NAT, security groups, and network policies.

A health check running from a provider control plane may pass while users on one ISP cannot reach the endpoint. Conversely, probes from one impaired network may turn red while most users still have access.

Verify results across multiple networks and watch live traffic after route changes. Never treat TTL as a guarantee that every client has updated.

## 13. Designing alerts to reduce noise during partitions

Partitions generate many simultaneous symptoms: timeouts, retries, replication lag, missing metrics, and failed health checks. Separate root-cause signals, symptoms, and telemetry failures.

### Alerting by failure domain

Labels should aid localization:

- `source_region` and `target_region`.
- `service` and `dependency`.
- `cluster` or `availability_zone`.
- `probe_type` and `network_provider` when values are bounded.
- `severity`, `team`, and `environment`.

Do not put dynamic IPs, request IDs, or trace IDs into metric labels if they inflate cardinality. Use logs/traces to debug individual connections.

### Grouping and inhibition

Probe alerts can be grouped by `target_region` and `dependency` so a partition does not fire a storm of notifications. Still retain `source_region` inside the alert so responders see which vantage points are impacted.

A root alert like `InterRegionConnectivityDegraded` can inhibit certain downstream alerts for the same region pair once the relationship is verified. Do not use an overly broad "network down" source to inhibit every alert in a region; independent database or application issues must still be surfaced.

### Distinguishing unhealthy from unknown

Maintain distinct states:

- **Healthy:** fresh data present and probes pass criteria.
- **Unhealthy:** evidence of request or dependency failures.
- **Unknown:** missing data, disconnected collector, or probe did not run.
- **Degraded:** still serving, though latency, loss, or errors exceed threshold.

Unknown must not be treated as healthy. At the same time, unknown does not automatically prove the service is down; alert on observability health.

## 14. PromQL examples for cross-region observation

Suppose synthetic probe metrics have labels `source_region`, `target_region`, and `service`. Failure rate can be computed as:

~~~promql
sum by (source_region, target_region, service) (
  rate(synthetic_probe_failures_total[5m])
)
/
sum by (source_region, target_region, service) (
  rate(synthetic_probe_attempts_total[5m])
)
~~~

This ratio helps isolate failing source-target pairs. Verify:

- Both counters share the same definition of an attempt.
- Labels match and no duplicate series exist.
- Denominator is greater than 0.
- Metrics are not missing due to scrape failures.
- Probes do not test only one protocol while the application uses another.

This expression requires both counters to have compatible labels and the same attempt definition. Handle zero denominators or missing metric data; never interpret absence as 0% error.

### Detecting missing probe data

If an inventory or heartbeat metric is expected to exist for each region pair, use it to detect disappearing series:

~~~promql
absent_over_time(
  synthetic_probe_success{source_region="region-a",target_region="region-b"}[10m]
)
~~~

This example holds only if the success metric is emitted continuously even when probes fail. If the metric appears only on success, missing series could mean either probe failure or collector failure. Keep a dedicated heartbeat to distinguish them.

## 15. When a partition begins healing

Network reconnection does not mean all state is immediately synchronized and safe.

Verify in sequence:

1. Have packet loss, latency, and routes stabilized from multiple vantage points?
2. Have DNS, service discovery, and connection pools updated?
3. Has replication lag returned within allowed limits?
4. Are there conflicts, duplicate events, or backlogs to handle?
5. Are writer ownership and leader election unique?
6. Are any old workers or schedulers still running and duplicating jobs?
7. Do caches and read replicas hold sufficiently fresh data?
8. Have synthetic transactions and business SLIs recovered in each region?
9. Can traffic shift back to normal topology without causing load spikes?
10. Have alerts and inhibitions returned to normal?

### Avoiding a recovery storm

When connectivity returns, bursts of retries, backlogs, cache misses, and replication catch-up can create sudden load spikes:

- Throttle retries with exponential backoff and jitter.
- Rate-limit queue replays.
- Monitor replication and database load.
- Restore traffic incrementally.
- Avoid unnecessary mass restarts.
- Preserve idempotency for operations with side effects.

## 16. Rehearsing and testing network partitions

Do not wait for a real outage to discover how the system handles a partition. Tests need explicit scope and rollback plans.

| Scenario | What to observe | Expected outcome |
|---|---|---|
| Loss of connectivity A to B | Two-way probes, replication, routes. | Alert clearly identifies affected source-target. |
| One-way partition | Request and response paths. | Do not assume two-way fault; isolate broken direction. |
| Rising packet loss | Retries, latency, errors, and saturation. | Detect degradation before mass timeouts. |
| DNS returning old endpoint | Resolvers, caches, and client connections. | Can pinpoint source of wrong or stale records. |
| Control plane lost, data plane intact | Live requests and config update capability. | Avoid unnecessary restarts or failovers. |
| Quorum loss | Leader, write behavior, and fencing. | Side without quorum does not illegally spawn a new writer. |
| Telemetry remote write failure | Local metrics and global dashboards. | Unknown state distinguished from healthy. |
| Regional failover | RPO, RTO, capacity, and ownership. | Only one valid writer; user flows served properly. |
| Partition recovery | Backlogs, retries, replication, and duplicate jobs. | Controlled catch-up without triggering a recovery storm. |

Execute in staging or approved game days. Use bounded fault injection with predefined scope and stop criteria. Never block production networking arbitrarily for testing.

## 17. Short runbook template for conflicting observations

**Trigger:** One region reports another dependency or region unreachable while another observation source stays healthy.

**Step 1 — Determine scope**

- Record `source_region`, `target_region`, `service`, `dependency`, and timestamp.
- Identify whether the probe is internal, external, synthetic, or telemetry.
- Check how many vantage points report errors.

**Step 2 — Protect data state**

- Determine whether the datastore has quorum.
- Verify primary/leader, replica lag, and fencing.
- Do not promote a new writer without proving the old writer is isolated.
- If necessary, pause writes or restrict risky flows per runbook.

**Step 3 — Assess users**

- Compare request success, latency, and business transactions by region.
- Inspect reads and writes separately.
- Identify affected cohorts or ISPs.

**Step 4 — Choose mitigation**

- Drain traffic off the broken path if the target region has capacity.
- Stay read-only or reject writes if consistency cannot be guaranteed.
- Fail over only per RPO/RTO conditions and datastore procedures.

**Step 5 — Verify recovery**

- Check two-way reachability, replication, and ownership.
- Monitor retries/backlogs.
- Shift traffic incrementally and confirm business SLIs.
- Record timeline, decisions, and evidence.

## 18. Common mistakes

- Concluding an entire region is down from a single probe in one location.
- Treating a green health endpoint as proof that the entire business flow is healthy.
- Treating missing metrics as zero or healthy.
- Failing to separate data-plane faults from control-plane faults.
- Failing over solely because the primary stopped responding from one region.
- Allowing two regions to accept writes concurrently without fencing or a conflict strategy.
- Forgetting that DNS, caches, and connection pools retain old endpoints.
- Using an overly broad source alert to inhibit every alert in a region.
- Grouping alerts by region in a way that loses `source_region` and `target_region`.
- Shifting all traffic to a region lacking capacity.
- Skipping checks on replication lag, RPO, and RTO prior to promotion.
- Restoring all traffic or backlogs too quickly, causing a recovery storm.
- Failing to distinguish a provider outage from a collector or remote-write outage.

## 19. Pre- and mid-incident checklist

- [ ] Every probe records source, target, protocol, vantage point, and timestamp.
- [ ] Internal, external, and synthetic probes exist for critical flows.
- [ ] Bidirectional reachability matrix exists across regions.
- [ ] Health, readiness, dependency, and telemetry health are separated.
- [ ] An `unknown` state exists for missing or stale data.
- [ ] Alerts preserve required `source_region`, `target_region`, and `dependency` labels.
- [ ] Dashboards cover latency, packet loss, errors, replication, and business SLIs.
- [ ] Quorum, leader, writer ownership, and fencing behaviors are defined.
- [ ] Runbooks explicitly state RPO, RTO, and promotion criteria.
- [ ] Capacity check exists prior to shifting traffic.
- [ ] No two writers operate concurrently outside design.
- [ ] Retries, queue replays, and recovery have rate limits/backoff.
- [ ] Inhibition applies only to symptoms in the same failure domain.
- [ ] Approved partition and recovery rehearsal procedures exist.
- [ ] Incident notes record evidence, hypotheses, and unknowns separately.

## Conclusion

Network partitions create partial failures and differing observations across regions; each perspective may be accurate for the network path and dependency it measures. Build a reachability matrix from multiple vantage points, separate the data plane from the control plane, distinguish service failures from telemetry gaps, and verify quorum, replication, and writer ownership before failing over. Keep status `unknown` when evidence is missing, protect single-writer safety, and restore traffic incrementally. This approach reduces bad decisions when a distributed system no longer presents a single unified health picture.
