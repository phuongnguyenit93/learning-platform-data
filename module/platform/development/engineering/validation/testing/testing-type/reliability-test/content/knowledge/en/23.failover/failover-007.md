# Standby Capacity Under Absorbed Load

An architecture with multiple replicas or availability zones is not guaranteed to survive an incident. When a node, zone, or region stops serving, its traffic and work shift onto what remains. If standby capacity is sized only for normal operation, failover can overload surviving replicas, triggering timeouts, retry storms, queue backlogs, and cascading failures.

Reliability testing must verify **standby capacity under absorbed load** (failover capacity). The core question is: after losing a designed failure domain, does remaining capacity sustain critical user journeys, meet SLI/SLO, and keep processing data safely? This must account for shifted load, recovery costs, autoscaling lag, shared dependencies, and remaining headroom.

This lesson belongs to the **Failover** chapter of the **Reliability Testing** module. It covers estimating post-failover capacity, identifying bottlenecks, designing workloads and test scenarios, and collecting performance, data, and recovery-time evidence against RTO/RPO.

## 1. How Does Failover Alter Load Distribution?

Under normal conditions, traffic spreads across multiple nodes, replicas, zones, or regions. When one portion goes down, the rest must absorb additional requests, connections, messages, and background tasks.

For example, three zones evenly split 900 RPS, about 300 RPS per zone. When one zone goes down, traffic from the lost zone shifts too, leaving each of the two surviving zones handling roughly 450 RPS. Load per zone jumps 50% compared to pre-incident levels.

Failover increases load through multiple channels:

- **Traffic redistribution:** requests from lost nodes or zones route to surviving replicas.
- **Connection redistribution:** clients and connection pools reopen connections to new endpoints, risking connection storms.
- **Retry amplification:** timed-out requests get retried, raising total call volume above original demand.
- **Queue catch-up:** surviving workers process backlogs or redelivered messages.
- **Replication and recovery work:** databases, caches, or services sync data, rebuild indexes, or warm caches.
- **Control-plane activity:** schedulers, service discovery, health checks, and autoscalers add overhead while under load.
- **Dependency concentration:** surviving replicas hit a shared database, cache, DNS, or external API, turning that dependency into a bottleneck.

Therefore, dividing normal traffic by surviving replica count is never enough to prove capacity. Measure the entire request and job execution path post-failover.

## 2. Normal Capacity vs. Failover Capacity

**Normal capacity** is processing capacity under normal topology with all expected components running.

**Failover capacity** is remaining capacity when one or more failure domains stop serving, accounting for shifted traffic, data state, dependencies, recovery overhead, and service objectives.

**Degraded capacity** is capacity while the system still runs after losing certain resources or capabilities. It can sit below normal capacity and must be measured per failure scenario.

**Maximum sustainable throughput** is the highest throughput maintainable over a defined measurement window while still meeting latency, error rate, backlog, data, and SLO criteria. Measure this under the exact workload profile and topology; peak bursts lasting seconds do not represent sustainable capacity.

A system might handle 2,000 RPS across three healthy zones yet sustain only 1,100 RPS after losing one zone. If peak demand is 1,300 RPS, the architecture can still fail during failover despite having ample normal headroom.

### 2.1. Capacity Must Be Tied to SLOs

Capacity is not just raw request count. A system serving 2,000 RPS with breached p99, rising error rates, or inconsistent data does not demonstrate compliant capacity.

When measuring capacity, simultaneously specify:

- Arrival rate and completed throughput.
- Operation mix and payload sizes.
- p50/p95/p99 latency.
- Error, timeout, and rejection rates.
- Queue depth, oldest message age, and consumer lag.
- Compute, connection, storage, and network resource usage.
- Transaction correctness and data invariants.
- Recovery duration and post-failover stability window.

Express capacity as: "the system sustains X RPS for Y minutes under profile Z with p95/p99 and error rates within target, stable backlogs, and valid data on topology T." This phrasing is verifiable and comparable.

## 3. Estimating Load on Surviving Capacity

For a cluster of \(n\) equivalent serving units, total load \(L\), and even distribution, average pre-incident load per unit is:

\[
L_{\text{normal per unit}} = \frac{L}{n}
\]

When one unit is lost and all load shifts to the remaining \(n-1\) units:

\[
L_{\text{after failure per unit}} = \frac{L}{n-1}
\]

The load multiplier per surviving unit is:

\[
F = \frac{n}{n-1}
\]

Example:

| Initial units | Remaining after losing one unit | Load factor per remaining unit |
|---:|---:|---:|
| 2 | 1 | 2.00× |
| 3 | 2 | 1.50× |
| 4 | 3 | 1.33× |
| 5 | 4 | 1.25× |
| 6 | 5 | 1.20× |

This simplified model assumes equivalent unit capacities, even traffic distribution, and zero overhead. In reality, traffic may skew, zones may hold unequal replica counts, request costs vary, and dependencies may be shared.

### 3.1. Calculating Post-Failover Utilization

If each surviving unit has sustainable capacity \(C\), theoretical utilization after uniform redistribution is:

\[
U_{\text{after}} = \frac{L}{(n-1)C}
\]

For instance, three zones each have 500 RPS sustainable capacity and total load is 900 RPS. When one zone fails, each of the two surviving zones absorbs ~450 RPS:

\[
U_{\text{after}} = \frac{900}{2 \times 500} = 90\%
\]

The system retains 10% capacity under this model. Yet if failover adds 10% retry or recovery traffic, actual load can exceed 500 RPS per zone. Always measure actual post-switchover load and factor in overhead.

### 3.2. Generalized Model for Unequal Capacities

If nodes or zones have differing capacities, do not divide evenly. Model load routed to each unit:

\[
L_i^{\text{after}} = \sum_j L_j \times r_{j \rightarrow i} + H_i
\]

Where:
- \(L_j\) is load originating from region or client group j.
- \(r_{j \rightarrow i}\) is the fraction of load from j shifted to unit i.
- \(H_i\) is extra overhead on i, such as retries, replication, or recovery work.

The baseline condition is:

\[
L_i^{\text{after}} \leq C_i^{\text{sustainable}}
\]

for every surviving unit, alongside meeting SLIs and invariants. Total cluster capacity can appear sufficient while one specific zone or shard overloads due to skewed routing.

## 4. N+1, N+2, and Reserve Headroom

An N+1 design means the system has sufficient capacity to continue meeting objectives after losing one redundant unit within defined scope. N+2 aims to survive losing two units when requirements and budgets justify it.

Distinguish replica count from redundant capacity. Three replicas do not automatically provide N+1 if each replica handles a substantial load slice and two surviving replicas lack capacity when one drops.

An N+1 verification approach:
1. Identify peak demand to serve.
2. Identify the failure scenario, such as losing one host or zone.
3. Determine sustainable capacity of surviving units in that topology.
4. Subtract capacity consumed by overhead, recovery, and background load.
5. Verify survivors still satisfy SLOs and invariants.
6. Repeat across non-equivalent failure domains.

### 4.1. Post-Failover Headroom

Post-failover headroom can be expressed as:

\[
Headroom_{\text{failover}} =
\frac{C_{\text{remaining}}-L_{\text{after}}}
{C_{\text{remaining}}}\times100\%
\]

Where \(C_{\text{remaining}}\) is sustainable capacity of remaining resources and \(L_{\text{after}}\) is expected or measured post-failover load. Both must share identical units and workload profiles.

Zero headroom means the system sits at the edge of sustainable capacity. Negative headroom means load exceeds capacity. Positive yet razor-thin headroom leaves SLOs vulnerable to minor spikes, retries, or dependency jitter.

Do not mandate a single universal headroom percentage across every service. Base reserve margins on traffic volatility, scaling speed, capacity uncertainty, criticality, and failure domains to survive.

## 5. Sources of Overhead During Failover

Post-failover load usually exceeds raw shifted traffic alone.

### 5.1. Retries and Timeouts

When clients get no response from a failed node, they may retry. Simultaneous retries produce a burst right as capacity drops.

Check:
- Are retries capped in count?
- Are exponential backoff and jitter used?
- Do retries respect end-to-end deadlines?
- Are only transient errors and idempotent ops retried?
- Do multi-layer retries multiply call counts?
- Do circuit breakers block calls to failing dependencies?

One request may be retried at the client, API gateway, service, and worker. Multi-tier retries rapidly amplify internal call counts. Measure retry amplification rather than external traffic alone.

### 5.2. Connection Storms

When endpoints or leaders change, clients may open fresh connections simultaneously. TLS handshakes, DNS lookups, authentication, and connection-pool warm-up spike CPU and network load.

Mitigations may include:
- Bounded connection pooling.
- Reconnect jitter.
- Connection establishment rate limits.
- Appropriate keepalives and timeouts.
- Staggering reconnects over time.
- Monitoring connection creation rate, handshake latency, and pool wait times.

Tests should observe routing switchover moments, new connection counts, and dependency impact. A database with ample query capacity can still collapse under thousands of simultaneous new connections.

### 5.3. Replication, Cache Warm-Up, and Recovery Work

Post-failover, new replicas or standby zones may need to:
- Catch up on replication logs.
- Transfer snapshots or state.
- Warm caches.
- Rebuild indexes or metadata.
- Rebalance partitions.
- Drain backlogs.
- Inspect and reconcile pending transactions.

These tasks compete for resources with user traffic. Never allocate 100% of CPU or IOPS to live requests while recovery is underway.

### 5.4. Shared Dependencies

Applications distributed across zones may still share a database primary, cache cluster, identity provider, DNS, KMS, or external API. When one zone fails, all traffic funnels into shared dependencies and can overload them.

Build a dependency map and measure capacity at every shared point. Standby capacity is only as strong as the tightest bottleneck on the execution path.

## 6. Capacity by Redundancy Model

| Model | How capacity is supplied | Failover risk | What to verify |
|---|---|---|---|
| Active-active | Multiple zones/regions process traffic together | Survivors take extra load immediately | Capacity after redistribution, consistency, and routing |
| Active-passive cold standby | Standby zone does not run full workload | Provisioning and startup may take long | Quotas, images, secrets, data restore, and RTO |
| Active-passive warm standby | Standby zone runs at reduced scale | Must scale up quickly on switchover | Scaling time, final capacity, and dependencies |
| Hot standby | Standby replica ready at near-full capacity | High cost; may still lack headroom at peak | Readiness, data freshness, and traffic switch |
| Multi-region active-active | Multiple regions serve together | Traffic and writes may distribute unevenly | Regional capacity, conflict handling, and network |

Cold/warm/hot naming varies across organizations. What matters is documenting exactly what is provisioned, what is running, how fresh data is, and how long reaching target capacity takes.

### 6.1. Cold Standby

Cold standby may require creating instances, allocating quotas, loading configuration, restoring data, and starting applications after an incident occurs. Provisioning and dependency startup times become part of RTO.

Testing must verify quotas exist, images/secrets/certificates are accessible, databases restore or promote cleanly, and traffic shifts only when the service is truly ready.

### 6.2. Warm Standby

Warm standby runs partial capacity in the standby zone. Upon failover, autoscaling or operational steps scale capacity to absorb load.

Measure:
- Pre-switch capacity.
- Time from scale command to replica readiness.
- Speed of traffic shifting.
- Capacity during scale-up.
- Backlogs and latency during wait windows.
- Stable capacity once scaling finishes.

If traffic shifts faster than scaling speed, severe temporary degradation occurs. Gradual traffic shifting or larger pre-warmed reserves may be needed.

### 6.3. Hot Standby and Active-Active

Hot standby takes traffic quickly yet still requires verifying data freshness, connections, and caches. Active-active must verify both capacity and consistency under concurrent multi-region writes or processing.

Never treat "replica healthy" as enough. A replica serves safely only with eligible data state, ready dependencies, and workload-matched capacity.

## 7. Capacity Must Be Tested Per Failure Domain

Losing a process, host, rack, zone, or region generates distinct load shifts and overhead. Build a failure scenario matrix:

| Lost failure domain | Where load shifts | Dependencies to watch | Capacity risk |
|---|---|---|---|
| Process/replica | Same-service replicas | Connection pools, queue consumers | Remaining replicas take extra requests |
| Host/node | Other hosts or nodes | Storage, network, scheduler | Multiple workloads reschedule together |
| Rack/cluster | Other racks or clusters | Network switches, storage, quorum | Multiple nodes and volumes recover together |
| Availability zone | Remaining zones | Cross-zone network, databases, NAT, DNS | Sharp load jump per surviving zone |
| Region | Standby region | Replication, DNS, identity, external APIs | Provisioning, data lag, and regional quotas |
| Provider/area | Alternate provider or region | Identity, DNS, KMS, network, SaaS | Shared dependencies and replacement capacity |

Do not test only one representative node if zones or regions differ in configuration, quotas, hardware, and routing. Confirm each failure domain shares equivalent properties before generalizing results.

## 8. Verifying Autoscaling and Capacity Replenishment Speed

Autoscaling can add capacity post-failover, yet is not always fast enough. Latency accumulates across load increase, metric collection, policy evaluation, instance provisioning, app startup, and passing readiness.

A timeline should record:
- Failure detected.
- Scaling decision.
- Provision request.
- Instance/node allocated.
- Container/process started.
- Readiness passed.
- Traffic assigned.
- Capacity stabilized.

During scale-up, existing replicas absorb incoming load. Exceeding capacity before new instances become ready causes timeouts or rejections.

Check:
- Are quotas sufficient for scale-out in the standby zone?
- Is the autoscaler slowed by lagging metrics or misconfigured thresholds?
- Does instance startup depend on an image registry, secret store, or control plane currently impaired?
- Do new replicas warm caches and carry sufficient data?
- Does scale-down trigger too early during traffic oscillation?
- Do multiple services scale simultaneously and compete for quotas?

Pre-provisioned reserve capacity or minimum replica counts reduce replenishment lag. Balance reserve costs against RTO and service criticality.

## 9. Verifying Queue and Worker Capacity Post-Failover

In asynchronous systems, failover can swell queues even while APIs return responses. Insufficient consumer capacity increases message age, slows transaction completion, and prolongs backlogs after traffic stabilizes.

Quantities to measure:
- Message arrival rate.
- Completed/acknowledged rate.
- Queue depth.
- Oldest message age.
- Consumer lag or offset lag.
- Redelivery and retry counts.
- Dead-letter queue counts.
- Backlog drain time after capacity recovers.

If arrival rate is \(\lambda\) and total consumer processing rate is \(\mu\), backlogs shrink only when \(\mu > \lambda\). If \(\mu \leq \lambda\), queues never catch up while new load keeps arriving.

During failover, consumer throughput can drop due to fewer workers or slow dependencies. Enforce retry caps, backpressure, and message priority policies. Do not blindly spin up unlimited workers if databases or dependencies are already bottlenecked; doing so can worsen instability.

## 10. Degraded Mode and Protecting Critical Capabilities

When remaining capacity cannot serve all capabilities normally, the system may need degraded mode: preserving critical journeys while throttling or pausing less vital features.

Examples:
- Preserve order creation and transaction status confirmation.
- Temporarily reduce recommendation or reporting refresh rates.
- Defer asynchronous analytics jobs.
- Throttle non-essential requests.
- Serve bounded-staleness cached reads where acceptable.
- Reject excess requests early via quotas instead of letting every request time out.

Degraded mode must be specified in requirements and tested. Define which features stay active, which are limited, which data may be stale, and how normal service resumes afterward. Never silently drop critical transactions or return success when side effects went unconfirmed.

### 10.1. Load Shedding and Backpressure

Load shedding proactively rejects excess work near or above capacity. Backpressure slows intake or forwarding to protect downstream components.

Testing must verify:
- Rejected requests return clear codes and statuses.
- Clients do not immediately retry and amplify load.
- Priority rules protect critical journeys accurately.
- Queues and connection pools enforce bounds.
- When capacity returns, load ramps gradually without triggering a recovery storm.
- Work is neither lost nor duplicated beyond the delivery contract.

## 11. Designing Workloads for Failover Capacity Tests

Workloads must represent the load shifted onto survivors, not just normal total load.

A profile should specify:
- Total arrival rate and zone/region breakdown.
- Operation mix and cost per request class.
- Concurrency, sessions, and connection counts.
- Payload sizes and data locality.
- Client and worker retry policies.
- Background load such as backups, replication, batch jobs, and monitoring.
- Recovery load such as cache warm-up or queue draining.
- Ramp-up, steady-state, fault, failover, and ramp-down durations.

Test at minimum:
1. Normal load pre-fault.
2. Peak demand pre-fault.
3. Peak demand after losing one failure domain.
4. Bursts during the failover window.
5. Sustained load post-failover.
6. Load during recovery or failback.

If the objective is proving standby capacity for peak demand, testing failover only under normal load is insufficient. Conversely, starting at normal load verifies mechanics before increasing intensity.

## 12. Sequence for Executing a Failover Capacity Test

### Step 1: Lock Hypothesis and Failure Scenario

Example: "When zone A fails at peak demand, the two remaining zones absorb traffic, keep checkout within SLO, prevent unbounded queue growth, and avoid duplicate transactions; the system stabilizes within approved RTO."

### Step 2: Measure Baseline and Capacity

- Record normal/peak load.
- Measure sustainable throughput per zone or node.
- Verify operation mix and SLIs.
- Record dependency capacities and quotas.
- Measure headroom in normal topology.
- Record versions, configuration, and placement.

### Step 3: Verify Safety Conditions

- Use authorized environments and tenants only.
- Target the scoped failure domain.
- Prepare fault removal and rollback.
- Set stop conditions.
- Confirm dashboards, logs, traces, and audits.
- Ensure test data is reconcilable.

### Step 4: Generate Representative Load

Ramp load to the defined profile and hold steady-state long enough. Confirm the generator produces exact arrival rates, operation mixes, and concurrency. Record pre-fault metrics.

### Step 5: Inject Fault and Observe Redistribution

- Fail a replica, host, or zone per scenario.
- Confirm the fault takes effect.
- Record traffic shifted to each survivor.
- Monitor connection storms, retries, queues, dependencies, and autoscaling.
- Verify SLIs and business invariants.

### Step 6: Sustain Load Post-Failover

Do not stop as soon as a new leader or replica is chosen. Hold load post-failover to confirm sustainable capacity, queues, and resources. Capture both immediate post-switchover and steady-state phases.

### Step 7: Recover and Reconcile

- Remove the fault or restore the failure domain.
- Monitor failback if designed.
- Ensure no dual writers or misrouting exist.
- Reconcile transactions, messages, and data.
- Measure RTO/RPO and backlog drain time.
- Confirm SLIs stabilize after load subsides.

## 13. Metrics and Evidence to Collect

| Group | Metrics/evidence | Question |
|---|---|---|
| Traffic | Arrival rate, completed throughput per node/zone | Is traffic distributed properly? |
| Capacity | Sustainable throughput, utilization, headroom | Do survivors have sufficient capacity? |
| Latency | p50/p95/p99, timeouts | Are SLOs breached during switchover? |
| Errors | Error rate, rejected requests, retry amplification | Is the system failing or shedding cleanly? |
| Connections | New connection rate, active/idle pools, handshakes | Are connection storms or pool exhaustion occurring? |
| Queues | Depth, oldest age, consumer lag, redeliveries | Do backlogs grow and drain properly? |
| Dependencies | DB connections, lock waits, cache hits, API quotas | Did bottlenecks move to dependencies? |
| Autoscaling | Decision, provision time, ready time, quotas | Does added capacity arrive in time? |
| Data | Transaction audit, duplicates/missing/conflicts | Is data lost or are side effects duplicated? |
| Recovery | Detection, failover, service restore, reconciliation times | Are RTO/RPO and post-incident stability met? |

Tag metrics with Experiment ID, Run ID, failure domain, version, and timestamp. Collect both aggregate and per-node/zone metrics; aggregates can mask one overloaded zone while another sits idle.

## 14. Capacity Calculation Example: Losing One Zone at Peak

Suppose a service spans three zones, each with 500 RPS sustainable capacity under the same operation mix and SLO.

- Peak demand: 900 RPS.
- Normal distribution: 300 RPS per zone.
- Losing one zone splits traffic evenly across two survivors: 450 RPS per zone.
- Post-failover utilization: 450 / 500 = 90%.
- Nominal headroom: 10%.

If retry and recovery overhead add 8% load onto shifted traffic, each zone must handle:

\[
450 \times 1.08 = 486\ \text{RPS}
\]

Remaining headroom drops to:

\[
\frac{500-486}{500}\times100\%=2.8\%
\]

This reserve margin is razor-thin. A minor traffic fluctuation or dependency slowdown can breach SLOs. The team must check actual distribution, load shedding, retry policies, or add reserve capacity.

If one surviving zone holds only 450 RPS capacity due to asymmetric config, total surviving capacity is 950 RPS pre-overhead yet traffic may skew unevenly. Aggregate capacity alone is insufficient; verify every zone and dependency individually.

## 15. Example Experiment Specification

The YAML template below tests losing one zone at peak load. Values are illustrative and must be replaced with approved profiles, capacities, and thresholds.

~~~yaml
experiment_id: REL-FAILOVER-CAPACITY-007
scenario: peak-load-single-zone-loss
objective: Verify remaining zones sustain peak demand after one zone fails

topology:
  zones: [zone-a, zone-b, zone-c]
  initial_distribution: balanced
  target_failure_domain: zone-a
  remaining_zone_capacity_rps:
    zone-b: 500
    zone-c: 500

workload:
  arrival_rate_rps: 900
  operation_mix: checkout-peak-v3
  duration_minutes: 45
  concurrency_target: recorded-by-generator
  retry_policy: bounded-backoff-with-jitter

preconditions:
  - All zones healthy and ready
  - Sustainable capacity measured with the same workload profile
  - Dependency quotas and database capacity verified
  - Baseline SLI, queue and data invariants recorded
  - Test tenant and fault scope isolated

injection:
  type: zone-unavailable
  target: zone-a
  expected_redistribution:
    zone-b: 450
    zone-c: 450

observations:
  - arrival_rate_by_zone
  - completed_throughput_by_zone
  - latency_p95
  - latency_p99
  - error_rate
  - retry_amplification
  - connection_establishment_rate
  - queue_oldest_message_age
  - database_connection_wait
  - autoscaling_ready_time
  - duplicate_and_missing_transactions

acceptance:
  - Critical journey remains within approved degraded-mode SLO
  - Remaining zones stay below measured sustainable capacity
  - Queue backlog remains bounded and drains within target
  - No duplicate or missing business transaction
  - Dependency quotas are not exceeded
  - Service stabilizes within the approved recovery objective

stop_conditions:
  - Critical SLI exceeds safety threshold
  - Remaining zone reaches unsafe saturation
  - Data invariant is violated
  - Fault affects resources outside the isolated scope

recovery:
  - Restore zone-a connectivity and health
  - Verify routing and capacity rebalance
  - Reconcile transactions and messages
  - Confirm stable SLI window and data consistency

evidence:
  - Per-zone metrics and load-generator output
  - Fault and routing events
  - Autoscaling and dependency logs
  - Transaction reconciliation
  - UTC timeline and run manifest
~~~

Never assume traffic splits strictly 50/50. Use routing metrics to confirm actual ratios and recalculate capacity against that distribution.

## 16. Interpreting Results and Choosing Improvements

A test can yield several outcome patterns:

- **Sufficient capacity:** survivors sustain peak demand, SLIs pass, backlogs stay stable, and data is accurate.
- **Sufficient capacity with thin headroom:** current SLOs pass yet little cushion exists for spikes or surprise overhead.
- **Autoscaling arrives too late:** final capacity is enough, yet scale-up delays breach SLO/RTO.
- **Dependency bottleneck:** compute has slack, yet databases, caches, queues, or external APIs lack capacity.
- **Skewed traffic distribution:** total capacity suffices, yet one zone or shard overloads.
- **Retry amplification:** internal load surges when dependencies fail or clients time out.
- **Prolonged recovery backlog:** new requests stabilize while queued messages miss processing deadlines.
- **Data integrity failure:** throughput and latency pass while transactions drop, duplicate, or corrupt state.

Remediations may include raising reserve capacity, adjusting placement, fixing routing, capping retries, adding backpressure/load shedding, optimizing dependencies, speeding up startup, warming caches, or refining degraded mode. After changes, re-run the identical profile and failure scenario to confirm effectiveness.

Do not simply recommend "scale more instances" when the real bottleneck is a database or quota. Link every recommendation directly to metrics proving the bottleneck.

## 17. Common Mistakes

- **Calculating only aggregate capacity:** misses a zone or shard overloaded by skewed distribution.
- **Using CPU as a proxy for capacity:** databases, queues, networks, or quotas can saturate first.
- **Measuring capacity over seconds:** short-term throughput does not reflect sustainable throughput.
- **Ignoring retries and connection storms:** post-failover load exceeds original traffic.
- **Testing failover only at normal load:** fails to prove peak demand survivability.
- **Ignoring recovery overhead:** replication, cache warm-up, and backlogs compete for resources with live requests.
- **Assuming instantaneous autoscaling:** provisioning, startup, and readiness all consume time.
- **Skipping shared dependency checks:** multi-zone compute can still share one database or API.
- **Checking only healthy replica counts:** replicas may be healthy yet lack capacity or ready data.
- **Ignoring degraded mode:** trying to serve every feature can sink core functions too.
- **Skipping post-failover queue checks:** backlogs can persist long after APIs recover.
- **Skipping data reconciliation:** healthy SLIs do not guarantee accurate transactions.
- **Ending tests right after election:** choosing a leader does not prove stable service recovery.

## 18. Standby Capacity Evaluation Checklist

- [ ] Peak demand and workload profiles have clear data sources.
- [ ] Sustainable capacity is measured under exact operation mixes and SLOs.
- [ ] Target failure domains and remaining unit counts are defined.
- [ ] Capacity is calculated per node/zone/region, not solely in aggregate.
- [ ] Retries, reconnects, replication, cache warm-up, and recovery overhead are accounted for.
- [ ] Dependency, quota, storage, network, and database capacities are verified.
- [ ] Autoscaling decision, provision, and readiness times are measured.
- [ ] Post-failover capacity is tested at peak or target load.
- [ ] Queue depth, oldest age, consumer lag, and backlog drain are tracked.
- [ ] Degraded mode, load shedding, and backpressure have explicit criteria.
- [ ] SLI/SLO, error rates, and latency are measured throughout switchover.
- [ ] Transactions, idempotency, and data invariants are reconciled.
- [ ] RTO/RPO and post-failover stability windows are verified.
- [ ] Stop conditions and environment recovery procedures are prepared.
- [ ] Reports state remaining headroom and experiment limitations.

## 19. Key Takeaways

Standby capacity must be evaluated in the post-incident topology, including all shifted load and generated overhead. Aggregate capacity calculations are insufficient; verify individual nodes or zones, shared dependencies, routing, retries, connections, queues, autoscaling, and recovery work. Capacity is meaningful only when meeting SLI/SLO and preserving data accuracy across a stability window.

Test at peak demand, measure actual post-failover load, calculate remaining headroom, and verify business journeys alongside RTO/RPO. If remaining capacity barely suffices under ideal conditions, evaluate spikes, retries, and dependency jitter before concluding the architecture meets fault-tolerance requirements.